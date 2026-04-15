"""
WhatsApp Bulk Sender - FINAL FIXED VERSION
==========================================
Based on actual WhatsApp Web HTML structure
"""

import os
import random
import threading
import time
from datetime import datetime

import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.font import Font

from selenium import webdriver
from selenium.common.exceptions import (
    ElementNotInteractableException,
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

# ─────────────────────────────────────────────
#  RUNTIME STATE
# ─────────────────────────────────────────────
_stop_flag       = False
_failed_contacts = []
_start_time      = None
_driver          = None

# ─────────────────────────────────────────────
#  COLOURS
# ─────────────────────────────────────────────
BG       = "#0F1117"
SURFACE  = "#16181F"
CARD     = "#1C1F2B"
BORDER   = "#252836"
ACCENT   = "#25D366"
ACCENT2  = "#128C7E"
TEXT     = "#DDE1EC"
DIM      = "#5C6070"
RED      = "#EF4444"
ORANGE   = "#F59E0B"
BLUE     = "#60A5FA"
YELLOW   = "#FBBF24"
INPUT_BG = "#11131A"

# ─────────────────────────────────────────────
#  SELECTORS - Based on actual HTML structure
# ─────────────────────────────────────────────
# New chat button
NEW_CHAT_BUTTON = 'button[data-tab="2"][aria-label="New chat"]'

# Search input
SEARCH_INPUT = 'input[data-tab="3"][aria-label="Search name or number"]'

# Search results container
SEARCH_RESULTS = 'div[aria-label="Search results."]'

# Contact row in search results - find by aria-selected="true" for the selected one
SELECTED_CONTACT = 'div[aria-selected="true"]'

# Contact name/title in selected result
SELECTED_CONTACT_NAME = 'span[dir="auto"][title]'

# Message input box - the actual contenteditable div
MESSAGE_INPUT = 'div[contenteditable="true"][data-tab="10"]'

# Send button
SEND_BUTTON = 'button[aria-label="Send"][data-tab="11"]'

# Message text paragraph inside the input
MESSAGE_PARAGRAPH = 'p._aupe.copyable-text'

# ─────────────────────────────────────────────
#  BROWSER HELPERS
# ─────────────────────────────────────────────
def _position_browser(drv):
    try:
        sw = drv.execute_script("return window.screen.availWidth;")
        # Make Chrome window smaller - 400px width, 600px height
        w = 400  # Fixed smaller width
        h = 600  # Fixed smaller height
        drv.set_window_size(w, h)
        drv.set_window_position(sw - w, 0)
    except Exception:
        drv.set_window_size(400, 600)  # Smaller default size
        drv.set_window_position(1000, 0)

def _init_driver():
    global _driver
    profile = os.path.join(os.getcwd(), "chrome_profile")
    opts = webdriver.ChromeOptions()
    opts.add_argument(f"--user-data-dir={profile}")
    opts.add_argument("--profile-directory=Default")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--disable-infobars")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_experimental_option("detach", True)
    opts.add_experimental_option("excludeSwitches", ["enable-logging"])
    _driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()), options=opts
    )
    _position_browser(_driver)
    _driver.get("https://web.whatsapp.com")


# ─────────────────────────────────────────────
#  SEND: URL-RELOAD MODE (FALLBACK)
# ─────────────────────────────────────────────
def _send_url(phone, message, wait):
    try:
        encoded = message.replace("\n", "%0A").replace(" ", "%20")
        _driver.get(
            f"https://web.whatsapp.com/send?phone={phone}"
            f"&text={encoded}&app_absent=0"
        )
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, MESSAGE_INPUT)
        ))
        time.sleep(1.0)
        btn = wait.until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, SEND_BUTTON)
        ))
        _driver.execute_script("arguments[0].click();", btn)
        time.sleep(0.8)
        return True
    except Exception as e:
        print(f"URL mode error: {e}")
        return False


# ─────────────────────────────────────────────
#  SEND: SAME-WINDOW SEARCH MODE (FIXED)
# ─────────────────────────────────────────────
def _click_new_chat():
    """Click the New Chat button"""
    try:
        new_chat_btn = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, NEW_CHAT_BUTTON))
        )
        _driver.execute_script("arguments[0].click();", new_chat_btn)
        time.sleep(1)
        return True
    except Exception as e:
        print(f"Error clicking new chat: {e}")
        return False

def _type_in_search(phone):
    """Type phone number in search input"""
    try:
        search_input = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, SEARCH_INPUT))
        )
        
        # Clear any existing text
        search_input.click()
        time.sleep(0.5)
        search_input.clear()
        time.sleep(0.3)
        
        # Select all and delete (more thorough clearing)
        search_input.send_keys(Keys.CONTROL + "a")
        search_input.send_keys(Keys.DELETE)
        time.sleep(0.3)
        
        clean_phone = ''.join(c for c in phone if c.isdigit() or c == '+')
        
        # Type the phone number
        for char in clean_phone:
            search_input.send_keys(char)
            time.sleep(0.05)
        
        print(f"Typed: {clean_phone} in search")
        time.sleep(2.5)  # Wait for search results to populate
        
        return True
    except Exception as e:
        print(f"Error typing in search: {e}")
        return False

def _select_top_result():
    """Click on the first search result (gridcell is clickable)"""
    try:
        # Wait for search results to appear
        time.sleep(1.5)
        
        # Find the first gridcell and click it
        first_result = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'div[role="gridcell"]'))
        )
        
        # Click the gridcell
        _driver.execute_script("arguments[0].click();", first_result)
        time.sleep(1.5)
        
        return True
        
    except Exception as e:
        print(f"Error selecting top result: {e}")
        return False

# def _send_message(message):
#     """Type and send message"""
#     try:
#         # Find message input box
#         msg_input = WebDriverWait(_driver, 10).until(
#             EC.element_to_be_clickable((By.CSS_SELECTOR, MESSAGE_INPUT))
#         )
        
#         # Click and clear
#         msg_input.click()
#         time.sleep(0.3)
        
#         # Clear existing text
#         msg_input.clear()
#         time.sleep(0.2)
        
#         # Type message line by line
#         lines = message.split('\n')
#         for i, line in enumerate(lines):
#             msg_input.send_keys(line)
#             if i < len(lines) - 1:
#                 msg_input.send_keys(Keys.SHIFT + Keys.ENTER)
#             time.sleep(0.1)
        
#         time.sleep(0.5)
        
#         # Find and click send button
#         send_btn = WebDriverWait(_driver, 5).until(
#             EC.element_to_be_clickable((By.CSS_SELECTOR, SEND_BUTTON))
#         )
#         _driver.execute_script("arguments[0].click();", send_btn)
#         time.sleep(0.8)
        
#         return True
#     except Exception as e:
#         print(f"Error sending message: {e}")
#         return False

# updated.
def _send_message(message):
    """Type and send message (FIXED for WhatsApp Web)"""
    try:
        # Wait for message box
        msg_input = WebDriverWait(_driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, MESSAGE_INPUT))
        )

        # Force focus using JS (IMPORTANT)
        _driver.execute_script("arguments[0].focus();", msg_input)
        time.sleep(0.5)

        # Clear using CTRL+A (clear() does NOT work)
        msg_input.send_keys(Keys.CONTROL + "a")
        time.sleep(0.2)
        msg_input.send_keys(Keys.DELETE)
        time.sleep(0.3)

        # Paste message using clipboard (MOST RELIABLE)
        import pyperclip
        pyperclip.copy(message)

        msg_input.send_keys(Keys.CONTROL + "v")
        time.sleep(0.5)

        # Send using ENTER (more reliable than button)
        msg_input.send_keys(Keys.ENTER)
        time.sleep(0.8)

        return True

    except Exception as e:
        print(f"Error sending message: {e}")
        return False


def _send_search(phone, message, wait):
    """
    Send message using search mode with correct selectors.
    """
    try:
        # Step 1: Click New Chat button
        if not _click_new_chat():
            print("Failed to click New Chat button")
            return False
        
        # Step 2: Type phone number in search
        if not _type_in_search(phone):
            print("Failed to type in search")
            return False
        
        # Step 3: Click on the top search result
        if not _select_top_result():
            print(f"Failed to select contact for: {phone}")
            return False
        
        # Step 4: Send message
        if not _send_message(message):
            print(f"Failed to send message to: {phone}")
            return False
        
        # Step 5: Clear for next contact (press Escape to close chat)
        try:
            _driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            time.sleep(0.3)
        except:
            pass
        
        return True
        
    except Exception as e:
        print(f"Error in _send_search: {e}")
        return False


def _send_search_with_fallback(phone, message, wait, use_search):
    """
    Try search mode first, fallback to URL mode if search fails.
    """
    if use_search:
        try:
            result = _send_search(phone, message, wait)
            if result:
                return True
            print(f"Search mode failed for {phone}, falling back to URL mode")
            return _send_url(phone, message, wait)
        except Exception as e:
            print(f"Search mode error: {e}, falling back to URL mode")
            return _send_url(phone, message, wait)
    else:
        return _send_url(phone, message, wait)


# ─────────────────────────────────────────────
#  MAIN SENDING THREAD
# ─────────────────────────────────────────────
def _do_send(df, message_text, log_fn, status_var,
             progress_var, counter_var, break_min,
             batch_size, min_delay, max_delay,
             use_search, timer_label):
    global _stop_flag, _failed_contacts, _start_time

    _stop_flag       = False
    _failed_contacts = []
    _start_time      = time.time()

    _update_timer(timer_label)
    _init_driver()

    mode = "Same-window search" if use_search else "URL reload"
    log_fn(f"Mode: {mode}", "info")
    log_fn("Checking WhatsApp login...", "info")
    time.sleep(5)

    if "qr" in _driver.page_source.lower():
        log_fn("Scan the QR code in the browser to continue.", "warn")
        try:
            WebDriverWait(_driver, 300).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "#pane-side"))
            )
            log_fn("Logged in.", "ok")
        except TimeoutException:
            log_fn("Login timed out. Aborting.", "fail")
            status_var.set("Login failed")
            return
    else:
        log_fn("Already logged in.", "ok")

    wait    = WebDriverWait(_driver, 25)
    ok_cnt  = 0
    fail_cnt = 0
    total   = len(df)
    report  = []

    for idx, (_, row) in enumerate(df.iterrows()):
        if _stop_flag:
            log_fn("Stopped by user.", "warn")
            break

        name  = str(row.get("name", "")).strip()
        phone = str(row.get("phone", "")).strip()

        if not phone:
            log_fn(f"Row {idx+1}: no phone — skipped.", "warn")
            continue

        status_var.set(f"Sending to {name} ({phone})")
        msg = message_text.replace("{name}", name)

        result = _send_search_with_fallback(phone, msg, wait, use_search)

        count = idx + 1
        if result:
            log_fn(f"OK     {name:<18} {phone}", "ok")
            ok_cnt += 1
            state = "Success"
        else:
            log_fn(f"FAIL   {name:<18} {phone}", "fail")
            _failed_contacts.append(row)
            fail_cnt += 1
            state = "Failed"

        report.append({
            "Name":   name,
            "Phone":  phone,
            "Status": state,
            "Time":   datetime.now().strftime("%H:%M:%S"),
        })

        progress_var.set(int(count / total * 100))
        counter_var.set(f"{count}/{total}   OK {ok_cnt}   Fail {fail_cnt}")

        time.sleep(random.uniform(min_delay, max_delay))

        if count % batch_size == 0 and count < total:
            log_fn(f"Batch of {batch_size} done — pausing {break_min} min.", "warn")
            status_var.set(f"Pausing {break_min} min...")
            time.sleep(break_min * 60)

    elapsed    = int(time.time() - _start_time)
    m, s       = elapsed // 60, elapsed % 60
    status_var.set(f"Done — {m}m {s}s")
    log_fn(f"Finished: {ok_cnt} sent, {fail_cnt} failed, {m}m {s}s", "info")

    fname = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    pd.DataFrame(report).to_excel(fname, index=False)
    log_fn(f"Report saved: {fname}", "info")


# ─────────────────────────────────────────────
#  PUBLIC ENTRY POINTS
# ─────────────────────────────────────────────
def launch(file_path, msg, log_fn, status_var,
           progress_var, counter_var, break_min,
           batch_size, min_delay, max_delay,
           use_search, timer_label):
    """Validate inputs then spin up the sender thread."""
    if isinstance(file_path, str):
        if not file_path.strip():
            messagebox.showerror("Missing File", "Please select an Excel file.")
            return
        try:
            df = pd.read_excel(file_path.strip())
        except Exception as e:
            messagebox.showerror("File Error", f"Cannot read file:\n{e}")
            return
    else:
        df = file_path

    if "phone" not in [c.lower() for c in df.columns]:
        messagebox.showerror("Column Error",
                             "Excel must contain a 'phone' column.")
        return

    df.columns = [c.lower() for c in df.columns]

    threading.Thread(
        target=_do_send,
        args=(df, msg, log_fn, status_var, progress_var, counter_var,
              break_min, batch_size, min_delay, max_delay,
              use_search, timer_label),
        daemon=True,
    ).start()


def retry(msg, log_fn, status_var, progress_var, counter_var,
          break_min, batch_size, min_delay, max_delay,
          use_search, timer_label):
    global _failed_contacts
    if not _failed_contacts:
        messagebox.showinfo("Nothing to Retry",
                            "No failed contacts to retry.")
        return
    df = pd.DataFrame(_failed_contacts)
    _failed_contacts = []
    launch(df, msg, log_fn, status_var, progress_var, counter_var,
           break_min, batch_size, min_delay, max_delay,
           use_search, timer_label)


def _update_timer(label):
    if _start_time:
        e = int(time.time() - _start_time)
        label.config(text=f"{e//60:02}:{e%60:02}")
        label.after(1000, lambda: _update_timer(label))


# ══════════════════════════════════════════════════════════════
#  GUI
# ══════════════════════════════════════════════════════════════

root = tk.Tk()
root.title("OTP Classes WhatsApp Bulk Sender")
root.configure(bg=BG)
root.resizable(True, True)

_sw = root.winfo_screenwidth()
_sh = root.winfo_screenheight()
_win_w = min(550, int(_sw * 0.5))  # Changed from 800 to 550
_win_h = min(650, max(450, int(_sh * 0.6)))  # Changed from 820/560 to 650/450
root.geometry(f"{_win_w}x{_win_h}")
root.minsize(500, 400)  # Changed from 620,500 to 500,400

F_TITLE = Font(family="Helvetica", size=15, weight="bold")
F_LABEL = Font(family="Helvetica", size=10)
F_SMALL = Font(family="Helvetica", size=8)
F_MONO  = Font(family="Courier",   size=9)
F_BTN   = Font(family="Helvetica", size=10, weight="bold")
F_SECT  = Font(family="Helvetica", size=8,  weight="bold")


class ToggleSwitch(tk.Frame):
    _W, _H = 46, 24

    def __init__(self, parent, variable, on_text="On", off_text="Off",
                 on_change=None, bg=CARD, **kw):
        super().__init__(parent, bg=bg, **kw)
        self._var    = variable
        self._on_txt = on_text
        self._off_txt = off_text
        self._cb     = on_change

        self._cv = tk.Canvas(self, width=self._W, height=self._H,
                             bd=0, highlightthickness=0,
                             bg=bg, cursor="hand2")
        self._cv.pack(side="left")
        self._cv.bind("<Button-1>", self._click)

        self._lbl = tk.Label(self, text="", bg=bg, fg=DIM, font=F_LABEL)
        self._lbl.pack(side="left", padx=(10, 0))
        self._lbl.bind("<Button-1>", self._click)

        self._redraw()

    def _click(self, _=None):
        self._var.set(not self._var.get())
        self._redraw()
        if self._cb:
            self._cb(self._var.get())

    def _redraw(self):
        on   = self._var.get()
        W, H = self._W, self._H
        c    = self._cv
        c.delete("all")
        fill = ACCENT if on else "#2A2D3A"
        c.create_oval(0, 0, H, H, fill=fill, outline="")
        c.create_oval(W-H, 0, W, H, fill=fill, outline="")
        c.create_rectangle(H//2, 0, W-H//2, H, fill=fill, outline="")
        p = 3
        kx = (W-H+p) if on else p
        c.create_oval(kx, p, kx+H-2*p, H-p, fill="white", outline="")
        self._lbl.config(
            text=self._on_txt if on else self._off_txt,
            fg=ACCENT if on else DIM
        )


_hdr = tk.Frame(root, bg=SURFACE,
                highlightthickness=1, highlightbackground=BORDER)
_hdr.pack(fill="x", side="top")

_hi = tk.Frame(_hdr, bg=SURFACE)
_hi.pack(fill="x", padx=20, pady=12)

tk.Label(_hi, text="●", bg=SURFACE, fg=ACCENT,
         font=Font(family="Helvetica", size=17, weight="bold")
         ).pack(side="left", padx=(0, 8))
tk.Label(_hi, text="Hari Bol",
         bg=SURFACE, fg=TEXT, font=F_TITLE).pack(side="left")

timer_label = tk.Label(_hi, text="00:00", bg=SURFACE, fg=DIM,
                        font=Font(family="Courier", size=12))
timer_label.pack(side="right")
tk.Label(_hi, text="elapsed  ", bg=SURFACE, fg=DIM,
         font=F_SMALL).pack(side="right")


_body = tk.Frame(root, bg=BG)
_body.pack(fill="both", expand=True)
_body.columnconfigure(0, weight=1)
_body.rowconfigure(0, weight=1)

_cv = tk.Canvas(_body, bg=BG, bd=0, highlightthickness=0)
_sb = tk.Scrollbar(_body, orient="vertical", command=_cv.yview,
                   bg=BORDER, troughcolor=SURFACE,
                   bd=0, relief="flat", width=9)
_cv.configure(yscrollcommand=_sb.set)
_cv.grid(row=0, column=0, sticky="nsew")
_sb.grid(row=0, column=1, sticky="ns")

_inner = tk.Frame(_cv, bg=BG)
_iwin  = _cv.create_window((0, 0), window=_inner, anchor="nw")

_inner.bind("<Configure>",
            lambda e: _cv.configure(scrollregion=_cv.bbox("all")))
_cv.bind("<Configure>",
         lambda e: _cv.itemconfig(_iwin, width=e.width))

root.bind_all("<MouseWheel>",
              lambda e: _cv.yview_scroll(int(-1*(e.delta/120)), "units"))
root.bind_all("<Button-4>",
              lambda e: _cv.yview_scroll(-1, "units"))
root.bind_all("<Button-5>",
              lambda e: _cv.yview_scroll(1,  "units"))


def _section(title, top=16):
    f = tk.Frame(_inner, bg=BG)
    f.pack(fill="x", padx=20, pady=(top, 0))
    tk.Label(f, text=title.upper(), bg=BG, fg=DIM,
             font=F_SECT).pack(anchor="w")
    tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=(3, 0))


def _card(bot=2):
    f = tk.Frame(_inner, bg=CARD,
                 highlightthickness=1, highlightbackground=BORDER)
    f.pack(fill="x", padx=20, pady=(4, bot))
    return f


def _hdiv(parent):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=14)


def _spin_row(parent, label, var, lo, hi, hint=""):
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x", padx=14, pady=8)
    tk.Label(row, text=label, bg=CARD, fg=TEXT,
             font=F_LABEL, anchor="w"
             ).pack(side="left", fill="x", expand=True)
    sp = tk.Spinbox(row, from_=lo, to=hi, textvariable=var,
                    width=6, bg=INPUT_BG, fg=TEXT,
                    buttonbackground=BORDER, insertbackground=TEXT,
                    font=F_LABEL, bd=0, highlightthickness=0, relief="flat")
    sp.pack(side="left", ipady=4, padx=(6, 6))
    tk.Label(row, text=hint, bg=CARD, fg=DIM,
             font=F_SMALL, width=14, anchor="w").pack(side="left")
    return sp


def _btn(parent, text, color, cmd, w=12):
    b = tk.Button(parent, text=text, bg=color, fg="white",
                  font=F_BTN, bd=0, relief="flat",
                  activebackground=color, activeforeground="white",
                  cursor="hand2", width=w, padx=10, pady=8, command=cmd)
    b.pack(side="left", padx=(0, 8))
    return b


_section("Contact List", top=12)
c1 = _card()

_frow = tk.Frame(c1, bg=CARD)
_frow.pack(fill="x", padx=14, pady=(12, 4))

file_var = tk.StringVar()
tk.Entry(_frow, textvariable=file_var,
         bg=INPUT_BG, fg=TEXT, insertbackground=TEXT,
         font=F_LABEL, bd=0, highlightthickness=0, relief="flat"
         ).pack(side="left", fill="x", expand=True, ipady=6, padx=(4, 8))


def _browse():
    p = filedialog.askopenfilename(
        filetypes=[("Excel files", "*.xlsx *.xls")])
    if p:
        file_var.set(p)


tk.Button(_frow, text="Browse", bg=ACCENT2, fg="white", font=F_BTN,
          bd=0, relief="flat", cursor="hand2",
          activebackground=ACCENT, activeforeground="white",
          padx=12, pady=5, command=_browse).pack(side="right")

tk.Label(c1, text="File must have  'name'  and  'phone'  columns.",
         bg=CARD, fg=DIM, font=F_SMALL
         ).pack(anchor="w", padx=16, pady=(0, 10))


_section("Message Template")
c2 = _card()

_mf = tk.Frame(c2, bg=CARD)
_mf.pack(fill="x", padx=14, pady=(12, 4))

msg_box = tk.Text(_mf, height=6, bg=INPUT_BG, fg=TEXT,
                  insertbackground=TEXT, font=F_LABEL,
                  bd=0, highlightthickness=0, relief="flat",
                  wrap="word", selectbackground=ACCENT2,
                  selectforeground="white")
msg_box.pack(fill="x", expand=True, ipady=5, padx=4)

tk.Label(c2,
         text="Use {name} as placeholder — it will be replaced with each contact's name.",
         bg=CARD, fg=DIM, font=F_SMALL
         ).pack(anchor="w", padx=16, pady=(2, 10))


_section("Send Mode")
c3 = _card()

search_var = tk.BooleanVar(value=True)

_tr = tk.Frame(c3, bg=CARD)
_tr.pack(fill="x", padx=14, pady=(14, 8))

_mode_hint = tk.StringVar()
_mode_hint_lbl = None


def _on_toggle(is_on):
    if is_on:
        _mode_hint.set(
            "Uses the New Chat button and search box. Faster but requires WhatsApp to be logged in."
        )
        _mode_hint_lbl.config(fg="#4ADE80")
    else:
        _mode_hint.set(
            "Opens a fresh WhatsApp URL for every contact. Slower but very reliable."
        )
        _mode_hint_lbl.config(fg=DIM)


_tog = ToggleSwitch(
    _tr, variable=search_var,
    on_text="Search Mode (faster, recommended)",
    off_text="URL Mode (slower, fallback)",
    on_change=_on_toggle,
    bg=CARD,
)
_tog.pack(side="left")

_mode_hint_lbl = tk.Label(c3, textvariable=_mode_hint,
                            bg=CARD, fg=DIM, font=F_SMALL,
                            justify="left", anchor="w", wraplength=700)
_mode_hint_lbl.pack(anchor="w", padx=16, pady=(0, 12))
_on_toggle(True)


_section("Settings")
c4 = _card()

break_var = tk.StringVar(value="5")
batch_var = tk.StringVar(value="25")
min_var   = tk.StringVar(value="4")
max_var   = tk.StringVar(value="8")

_spin_row(c4, "Break between batches",   break_var, 3,  60,  "3-60 min")
_hdiv(c4)
_spin_row(c4, "Batch size",              batch_var, 5, 200,  "5-200 msgs")
_hdiv(c4)
_spin_row(c4, "Min delay per message",   min_var,   1,  30,  "1-30 sec")
_hdiv(c4)
_spin_row(c4, "Max delay per message",   max_var,   1,  60,  "1-60 sec")
tk.Frame(c4, bg=CARD, height=4).pack()


_section("Status")
c5 = _card()

_sr = tk.Frame(c5, bg=CARD)
_sr.pack(fill="x", padx=14, pady=(10, 5))

status_var = tk.StringVar(value="Idle")
tk.Label(_sr, textvariable=status_var, bg=CARD, fg=ACCENT,
         font=Font(family="Helvetica", size=10, weight="bold"),
         anchor="w").pack(side="left", fill="x", expand=True)

counter_var = tk.StringVar(value="—")
tk.Label(_sr, textvariable=counter_var, bg=CARD, fg=DIM,
         font=Font(family="Courier", size=10)).pack(side="right")

_ps = ttk.Style()
_ps.theme_use("clam")
_ps.configure("WA.Horizontal.TProgressbar",
              troughcolor=BORDER, background=ACCENT,
              darkcolor=ACCENT, lightcolor=ACCENT, bordercolor=CARD)

progress_var = tk.IntVar(value=0)
ttk.Progressbar(c5, variable=progress_var,
                style="WA.Horizontal.TProgressbar"
                ).pack(fill="x", padx=14, pady=(0, 12))


_section("Activity Log")
c6 = _card(bot=8)

_lw = tk.Frame(c6, bg=CARD)
_lw.pack(fill="both", expand=True, padx=14, pady=10)

log_box = tk.Text(_lw, height=10, bg="#0C0E16", fg=DIM,
                  font=F_MONO, bd=0, highlightthickness=0,
                  relief="flat", state="disabled",
                  selectbackground=ACCENT2)
_lsb = tk.Scrollbar(_lw, command=log_box.yview,
                     bg=BORDER, troughcolor=CARD,
                     bd=0, relief="flat", width=8)
log_box.configure(yscrollcommand=_lsb.set)
log_box.pack(side="left", fill="both", expand=True)
_lsb.pack(side="right", fill="y")

log_box.tag_config("ok",   foreground=ACCENT)
log_box.tag_config("fail", foreground=RED)
log_box.tag_config("warn", foreground=YELLOW)
log_box.tag_config("info", foreground=BLUE)


def _log(msg, tag=None):
    log_box.configure(state="normal")
    ts = datetime.now().strftime("%H:%M:%S")
    log_box.insert(tk.END, f"[{ts}]  {msg}\n", tag)
    log_box.see(tk.END)
    log_box.configure(state="disabled")


_section("Actions")
c7 = _card(bot=20)

_br = tk.Frame(c7, bg=CARD)
_br.pack(padx=14, pady=14, anchor="w")


def _start():
    try:
        bt  = int(break_var.get())
        bsz = int(batch_var.get())
        mn  = int(min_var.get())
        mx  = int(max_var.get())
    except ValueError:
        messagebox.showerror("Invalid Settings",
                             "All settings must be whole numbers.")
        return

    errs = []
    if not (3 <= bt <= 60):
        errs.append("Break time must be 3-60 min.")
    if not (5 <= bsz <= 200):
        errs.append("Batch size must be 5-200.")
    if mn < 1:
        errs.append("Min delay must be at least 1 sec.")
    if mx < mn:
        errs.append("Max delay must be >= Min delay.")
    if errs:
        messagebox.showerror("Invalid Settings", "\n".join(errs))
        return

    msg = msg_box.get("1.0", tk.END).strip()
    if not msg:
        messagebox.showerror("Empty Message",
                             "Please enter a message template.")
        return

    progress_var.set(0)
    counter_var.set("—")
    status_var.set("Starting...")

    launch(
        file_var.get(), msg, _log, status_var,
        progress_var, counter_var,
        bt, bsz, mn, mx,
        search_var.get(), timer_label,
    )
    _update_timer(timer_label)


def _stop():
    global _stop_flag
    _stop_flag = True
    status_var.set("Stopping...")


def _retry():
    try:
        bt  = int(break_var.get())
        bsz = int(batch_var.get())
        mn  = int(min_var.get())
        mx  = int(max_var.get())
    except ValueError:
        bt, bsz, mn, mx = 5, 25, 4, 8

    retry(
        msg_box.get("1.0", tk.END).strip(),
        _log, status_var, progress_var, counter_var,
        bt, bsz, mn, mx,
        search_var.get(), timer_label,
    )


_btn(_br, "Start",        ACCENT,  _start, w=12)
_btn(_br, "Stop",         RED,     _stop,  w=10)
_btn(_br, "Retry Failed", ORANGE,  _retry, w=14)


root.mainloop()