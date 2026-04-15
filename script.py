"""
WhatsApp Bulk Sender - UPGRADED with Saved Messages & Multi‑Session
===================================================================
Uses the EXACT same sending logic as your old working script.
All selectors are configurable via selectors.json (gear button).
"""

import os
import json
import random
import threading
import time
import shutil
from datetime import datetime

import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
from tkinter.font import Font

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager
import pyperclip

# ======================= CONFIGURATION FILES =======================
SELECTORS_FILE = "selectors.json"
SESSIONS_FILE = "sessions.json"
TEMPLATES_FILE = "templates.json"

# Default selectors – exactly the ones that work in your old code
DEFAULT_SELECTORS = {
    "new_chat_button": 'button[data-tab="2"][aria-label="New chat"]',
    "search_input": 'input[data-tab="3"][aria-label="Search name or number"]',
    "first_result": 'div[role="gridcell"]',   # <-- top result selector
    "message_input": 'div[contenteditable="true"][data-tab="10"]',
    "send_button": 'button[aria-label="Send"][data-tab="11"]'
}

DEFAULT_TEMPLATES = {
    "Default": "Hello {name},\nThis is a test message."
}

# ======================= LOAD / SAVE CONFIGS =======================
def load_json_file(filename, default_data):
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default_data

def save_json_file(filename, data):
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False

# Global configs
SELECTORS = {}
SESSIONS = {}
TEMPLATES = {}

def load_all_configs():
    global SELECTORS, SESSIONS, TEMPLATES
    SELECTORS = load_json_file(SELECTORS_FILE, DEFAULT_SELECTORS)
    SESSIONS = load_json_file(SESSIONS_FILE, {"sessions": ["default"]})
    TEMPLATES = load_json_file(TEMPLATES_FILE, DEFAULT_TEMPLATES)
    if "sessions" not in SESSIONS:
        SESSIONS["sessions"] = ["default"]
    # Ensure default session profile exists
    default_profile_path = os.path.join(os.getcwd(), "chrome_profiles", "default")
    os.makedirs(default_profile_path, exist_ok=True)

def save_sessions():
    save_json_file(SESSIONS_FILE, SESSIONS)

def save_templates():
    save_json_file(TEMPLATES_FILE, TEMPLATES)

# ======================= MULTI-SESSION MANAGEMENT =======================
def get_profile_path(session_name):
    return os.path.join(os.getcwd(), "chrome_profiles", session_name)

def create_session(session_name):
    path = get_profile_path(session_name)
    os.makedirs(path, exist_ok=True)
    if session_name not in SESSIONS["sessions"]:
        SESSIONS["sessions"].append(session_name)
        save_sessions()
    return path

def delete_session(session_name):
    if session_name == "default":
        messagebox.showerror("Cannot Delete", "Default session cannot be deleted.")
        return False
    path = get_profile_path(session_name)
    if os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)
    if session_name in SESSIONS["sessions"]:
        SESSIONS["sessions"].remove(session_name)
        save_sessions()
    return True

# ======================= BROWSER INIT (with session) =======================
_driver = None
_stop_flag = False
_failed_contacts = []
_start_time = None

def _init_driver(session_name="default"):
    global _driver
    profile_dir = create_session(session_name)
    opts = webdriver.ChromeOptions()
    opts.add_argument(f"--user-data-dir={profile_dir}")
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
    # Position browser (small, top-right)
    try:
        sw = _driver.execute_script("return window.screen.availWidth;")
        _driver.set_window_size(400, 600)
        _driver.set_window_position(sw - 400, 0)
    except Exception:
        _driver.set_window_size(400, 600)
        _driver.set_window_position(1000, 0)
    _driver.get("https://web.whatsapp.com")

# ======================= YOUR ORIGINAL WORKING SENDING FUNCTIONS =======================
def _click_new_chat():
    try:
        btn_sel = SELECTORS.get("new_chat_button", DEFAULT_SELECTORS["new_chat_button"])
        new_chat_btn = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, btn_sel))
        )
        _driver.execute_script("arguments[0].click();", new_chat_btn)
        time.sleep(1)
        return True
    except Exception as e:
        print(f"Error clicking new chat: {e}")
        return False

def _type_in_search(phone):
    try:
        inp_sel = SELECTORS.get("search_input", DEFAULT_SELECTORS["search_input"])
        search_input = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, inp_sel))
        )
        search_input.click()
        time.sleep(0.5)
        search_input.clear()
        time.sleep(0.3)
        search_input.send_keys(Keys.CONTROL + "a")
        search_input.send_keys(Keys.DELETE)
        time.sleep(0.3)
        clean_phone = ''.join(c for c in phone if c.isdigit() or c == '+')
        for char in clean_phone:
            search_input.send_keys(char)
            time.sleep(0.05)
        print(f"Typed: {clean_phone} in search")
        time.sleep(2.5)
        return True
    except Exception as e:
        print(f"Error typing in search: {e}")
        return False

def _select_top_result():
    """Click on the first search result using selector from config"""
    try:
        time.sleep(1.5)
        first_sel = SELECTORS.get("first_result", DEFAULT_SELECTORS["first_result"])
        first_result = WebDriverWait(_driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, first_sel))
        )
        _driver.execute_script("arguments[0].click();", first_result)
        time.sleep(1.5)
        return True
    except Exception as e:
        print(f"Error selecting top result: {e}")
        return False

def _send_message(message):
    try:
        msg_sel = SELECTORS.get("message_input", DEFAULT_SELECTORS["message_input"])
        msg_input = WebDriverWait(_driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, msg_sel))
        )
        _driver.execute_script("arguments[0].focus();", msg_input)
        time.sleep(0.5)
        msg_input.send_keys(Keys.CONTROL + "a")
        time.sleep(0.2)
        msg_input.send_keys(Keys.DELETE)
        time.sleep(0.3)
        pyperclip.copy(message)
        msg_input.send_keys(Keys.CONTROL + "v")
        time.sleep(0.5)
        msg_input.send_keys(Keys.ENTER)
        time.sleep(0.8)
        return True
    except Exception as e:
        print(f"Error sending message: {e}")
        return False

def _send_search(phone, message, wait):
    try:
        if not _click_new_chat():
            return False
        if not _type_in_search(phone):
            return False
        if not _select_top_result():
            return False
        if not _send_message(message):
            return False
        # Press Escape to close chat
        try:
            _driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            time.sleep(0.3)
        except:
            pass
        return True
    except Exception as e:
        print(f"Error in _send_search: {e}")
        return False

def _send_url(phone, message, wait):
    try:
        encoded = message.replace("\n", "%0A").replace(" ", "%20")
        _driver.get(f"https://web.whatsapp.com/send?phone={phone}&text={encoded}&app_absent=0")
        msg_sel = SELECTORS.get("message_input", DEFAULT_SELECTORS["message_input"])
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, msg_sel)))
        time.sleep(1.0)
        send_sel = SELECTORS.get("send_button", DEFAULT_SELECTORS["send_button"])
        btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, send_sel)))
        _driver.execute_script("arguments[0].click();", btn)
        time.sleep(0.8)
        return True
    except Exception as e:
        print(f"URL mode error: {e}")
        return False

def _send_search_with_fallback(phone, message, wait, use_search):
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

# ======================= MAIN SENDING THREAD =======================
def _do_send(df, message_text, log_fn, status_var, progress_var, counter_var,
             break_min, batch_size, min_delay, max_delay, use_search, timer_label, session_name):
    global _stop_flag, _failed_contacts, _start_time

    _stop_flag = False
    _failed_contacts = []
    _start_time = time.time()

    def update_timer():
        if _start_time:
            elapsed = int(time.time() - _start_time)
            timer_label.config(text=f"{elapsed//60:02}:{elapsed%60:02}")
            timer_label.after(1000, update_timer)
    update_timer()

    _init_driver(session_name)

    mode = "Search mode" if use_search else "URL mode"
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

    wait = WebDriverWait(_driver, 25)
    ok_cnt = 0
    fail_cnt = 0
    total = len(df)
    report = []

    for idx, (_, row) in enumerate(df.iterrows()):
        if _stop_flag:
            log_fn("Stopped by user.", "warn")
            break

        name = str(row.get("name", "")).strip()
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
            "Name": name,
            "Phone": phone,
            "Status": state,
            "Time": datetime.now().strftime("%H:%M:%S"),
        })

        progress_var.set(int(count / total * 100))
        counter_var.set(f"{count}/{total}   OK {ok_cnt}   Fail {fail_cnt}")

        time.sleep(random.uniform(min_delay, max_delay))

        if count % batch_size == 0 and count < total:
            log_fn(f"Batch of {batch_size} done — pausing {break_min} min.", "warn")
            status_var.set(f"Pausing {break_min} min...")
            time.sleep(break_min * 60)

    elapsed = int(time.time() - _start_time)
    m, s = elapsed // 60, elapsed % 60
    status_var.set(f"Done — {m}m {s}s")
    log_fn(f"Finished: {ok_cnt} sent, {fail_cnt} failed, {m}m {s}s", "info")

    fname = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    pd.DataFrame(report).to_excel(fname, index=False)
    log_fn(f"Report saved: {fname}", "info")

def launch(file_path, msg, log_fn, status_var, progress_var, counter_var,
           break_min, batch_size, min_delay, max_delay, use_search, timer_label, session_name):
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
        messagebox.showerror("Column Error", "Excel must contain a 'phone' column.")
        return

    df.columns = [c.lower() for c in df.columns]

    threading.Thread(
        target=_do_send,
        args=(df, msg, log_fn, status_var, progress_var, counter_var,
              break_min, batch_size, min_delay, max_delay, use_search, timer_label, session_name),
        daemon=True,
    ).start()

def retry(msg, log_fn, status_var, progress_var, counter_var,
          break_min, batch_size, min_delay, max_delay, use_search, timer_label, session_name):
    global _failed_contacts
    if not _failed_contacts:
        messagebox.showinfo("Nothing to Retry", "No failed contacts to retry.")
        return
    df = pd.DataFrame(_failed_contacts)
    _failed_contacts = []
    launch(df, msg, log_fn, status_var, progress_var, counter_var,
           break_min, batch_size, min_delay, max_delay, use_search, timer_label, session_name)

# ======================= GUI (with saved templates, session selector, selector editor) =======================
root = tk.Tk()
root.title("OTP Classes WhatsApp Bulk Sender")
root.configure(bg="#0F1117")
root.resizable(True, True)

load_all_configs()

# Colors
BG = "#0F1117"
SURFACE = "#16181F"
CARD = "#1C1F2B"
BORDER = "#252836"
ACCENT = "#25D366"
ACCENT2 = "#128C7E"
TEXT = "#DDE1EC"
DIM = "#5C6070"
RED = "#EF4444"
ORANGE = "#F59E0B"
BLUE = "#60A5FA"
YELLOW = "#FBBF24"
INPUT_BG = "#11131A"

F_TITLE = Font(family="Helvetica", size=15, weight="bold")
F_LABEL = Font(family="Helvetica", size=10)
F_SMALL = Font(family="Helvetica", size=8)
F_MONO = Font(family="Courier", size=9)
F_BTN = Font(family="Helvetica", size=10, weight="bold")
F_SECT = Font(family="Helvetica", size=8, weight="bold")

class ToggleSwitch(tk.Frame):
    _W, _H = 46, 24
    def __init__(self, parent, variable, on_text="On", off_text="Off", on_change=None, bg=CARD, **kw):
        super().__init__(parent, bg=bg, **kw)
        self._var = variable
        self._on_txt = on_text
        self._off_txt = off_text
        self._cb = on_change
        self._cv = tk.Canvas(self, width=self._W, height=self._H, bd=0, highlightthickness=0, bg=bg, cursor="hand2")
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
        on = self._var.get()
        W, H = self._W, self._H
        c = self._cv
        c.delete("all")
        fill = ACCENT if on else "#2A2D3A"
        c.create_oval(0, 0, H, H, fill=fill, outline="")
        c.create_oval(W-H, 0, W, H, fill=fill, outline="")
        c.create_rectangle(H//2, 0, W-H//2, H, fill=fill, outline="")
        p = 3
        kx = (W-H+p) if on else p
        c.create_oval(kx, p, kx+H-2*p, H-p, fill="white", outline="")
        self._lbl.config(text=self._on_txt if on else self._off_txt, fg=ACCENT if on else DIM)

# Header
_hdr = tk.Frame(root, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER)
_hdr.pack(fill="x", side="top")
_hi = tk.Frame(_hdr, bg=SURFACE)
_hi.pack(fill="x", padx=20, pady=12)

tk.Label(_hi, text="●", bg=SURFACE, fg=ACCENT, font=Font(family="Helvetica", size=17, weight="bold")).pack(side="left", padx=(0, 8))
tk.Label(_hi, text="Hari Bol", bg=SURFACE, fg=TEXT, font=F_TITLE).pack(side="left")

def open_settings():
    win = tk.Toplevel(root)
    win.title("Settings - Edit Selectors")
    win.geometry("600x500")
    win.configure(bg=BG)
    tk.Label(win, text="Selectors (key : CSS selector string)", bg=BG, fg=TEXT, font=F_LABEL).pack(anchor="w", padx=10, pady=5)
    sel_text = tk.Text(win, height=20, bg=INPUT_BG, fg=TEXT, font=F_MONO)
    sel_text.pack(fill="both", expand=True, padx=10, pady=5)
    sel_text.insert("1.0", json.dumps(SELECTORS, indent=2))
    def save_settings():
        global SELECTORS
        try:
            new_selectors = json.loads(sel_text.get("1.0", tk.END))
            if not isinstance(new_selectors, dict):
                raise ValueError("Must be a JSON object")
            SELECTORS = new_selectors
            save_json_file(SELECTORS_FILE, SELECTORS)
            messagebox.showinfo("Saved", "Selectors saved. Restart sending to apply.")
            win.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Invalid JSON: {e}")
    tk.Button(win, text="Save", bg=ACCENT, fg="white", command=save_settings, font=F_BTN).pack(pady=10)

tk.Button(_hi, text="⚙️", bg=SURFACE, fg=TEXT, font=("Helvetica", 14), bd=0, cursor="hand2", command=open_settings).pack(side="right", padx=5)

timer_label = tk.Label(_hi, text="00:00", bg=SURFACE, fg=DIM, font=Font(family="Courier", size=12))
timer_label.pack(side="right")
tk.Label(_hi, text="elapsed  ", bg=SURFACE, fg=DIM, font=F_SMALL).pack(side="right")

# Scrollable body
_body = tk.Frame(root, bg=BG)
_body.pack(fill="both", expand=True)
_body.columnconfigure(0, weight=1)
_body.rowconfigure(0, weight=1)

_cv = tk.Canvas(_body, bg=BG, bd=0, highlightthickness=0)
_sb = tk.Scrollbar(_body, orient="vertical", command=_cv.yview, bg=BORDER, troughcolor=SURFACE, bd=0, relief="flat", width=9)
_cv.configure(yscrollcommand=_sb.set)
_cv.grid(row=0, column=0, sticky="nsew")
_sb.grid(row=0, column=1, sticky="ns")
_inner = tk.Frame(_cv, bg=BG)
_iwin = _cv.create_window((0, 0), window=_inner, anchor="nw")
_inner.bind("<Configure>", lambda e: _cv.configure(scrollregion=_cv.bbox("all")))
_cv.bind("<Configure>", lambda e: _cv.itemconfig(_iwin, width=e.width))
root.bind_all("<MouseWheel>", lambda e: _cv.yview_scroll(int(-1*(e.delta/120)), "units"))
root.bind_all("<Button-4>", lambda e: _cv.yview_scroll(-1, "units"))
root.bind_all("<Button-5>", lambda e: _cv.yview_scroll(1, "units"))

def _section(title, top=16):
    f = tk.Frame(_inner, bg=BG)
    f.pack(fill="x", padx=20, pady=(top, 0))
    tk.Label(f, text=title.upper(), bg=BG, fg=DIM, font=F_SECT).pack(anchor="w")
    tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=(3, 0))

def _card(bot=2):
    f = tk.Frame(_inner, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
    f.pack(fill="x", padx=20, pady=(4, bot))
    return f

def _hdiv(parent):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=14)

def _spin_row(parent, label, var, lo, hi, hint=""):
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x", padx=14, pady=8)
    tk.Label(row, text=label, bg=CARD, fg=TEXT, font=F_LABEL, anchor="w").pack(side="left", fill="x", expand=True)
    sp = tk.Spinbox(row, from_=lo, to=hi, textvariable=var, width=6, bg=INPUT_BG, fg=TEXT, buttonbackground=BORDER, insertbackground=TEXT, font=F_LABEL, bd=0, highlightthickness=0, relief="flat")
    sp.pack(side="left", ipady=4, padx=(6, 6))
    tk.Label(row, text=hint, bg=CARD, fg=DIM, font=F_SMALL, width=14, anchor="w").pack(side="left")
    return sp

def _btn(parent, text, color, cmd, w=12):
    b = tk.Button(parent, text=text, bg=color, fg="white", font=F_BTN, bd=0, relief="flat", activebackground=color, activeforeground="white", cursor="hand2", width=w, padx=10, pady=8, command=cmd)
    b.pack(side="left", padx=(0, 8))
    return b

# Session selector
_section("Session", top=12)
session_frame = _card()
session_var = tk.StringVar(value="default")
session_dropdown = ttk.Combobox(session_frame, textvariable=session_var, values=SESSIONS["sessions"], state="readonly", width=20)
session_dropdown.pack(side="left", padx=14, pady=8)

def add_session():
    new_name = simpledialog.askstring("New Session", "Enter session name:")
    if new_name and new_name.strip():
        new_name = new_name.strip()
        if new_name not in SESSIONS["sessions"]:
            create_session(new_name)
            session_dropdown['values'] = SESSIONS["sessions"]
            session_var.set(new_name)
        else:
            messagebox.showwarning("Exists", "Session already exists.")
tk.Button(session_frame, text="+", bg=ACCENT2, fg="white", command=add_session, width=3, font=F_BTN).pack(side="left", padx=5)

def delete_current_session():
    current = session_var.get()
    if delete_session(current):
        session_dropdown['values'] = SESSIONS["sessions"]
        if current == session_var.get():
            session_var.set("default")
tk.Button(session_frame, text="🗑", bg=RED, fg="white", command=delete_current_session, width=3, font=F_BTN).pack(side="left", padx=5)

# Contact List
_section("Contact List", top=12)
c1 = _card()
_frow = tk.Frame(c1, bg=CARD)
_frow.pack(fill="x", padx=14, pady=(12, 4))
file_var = tk.StringVar()
tk.Entry(_frow, textvariable=file_var, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, font=F_LABEL, bd=0, highlightthickness=0, relief="flat").pack(side="left", fill="x", expand=True, ipady=6, padx=(4, 8))
def _browse():
    p = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx *.xls")])
    if p:
        file_var.set(p)
tk.Button(_frow, text="Browse", bg=ACCENT2, fg="white", font=F_BTN, bd=0, relief="flat", cursor="hand2", activebackground=ACCENT, activeforeground="white", padx=12, pady=5, command=_browse).pack(side="right")
tk.Label(c1, text="File must have  'name'  and  'phone'  columns.", bg=CARD, fg=DIM, font=F_SMALL).pack(anchor="w", padx=16, pady=(0, 10))

# Message Template with saved messages
_section("Message Template")
c2 = _card()
template_row = tk.Frame(c2, bg=CARD)
template_row.pack(fill="x", padx=14, pady=(12, 4))
template_var = tk.StringVar()
template_dropdown = ttk.Combobox(template_row, textvariable=template_var, values=list(TEMPLATES.keys()), state="readonly", width=30)
template_dropdown.pack(side="left", padx=(0, 8))

def load_template():
    selected = template_var.get()
    if selected and selected in TEMPLATES:
        msg_box.delete("1.0", tk.END)
        msg_box.insert("1.0", TEMPLATES[selected])
        _log(f"Loaded template: {selected}", "info")
template_dropdown.bind("<<ComboboxSelected>>", lambda e: load_template())

def save_current_as_template():
    current_text = msg_box.get("1.0", tk.END).strip()
    if not current_text:
        messagebox.showwarning("Empty", "Cannot save empty message.")
        return
    name = simpledialog.askstring("Save Template", "Enter template name:")
    if name and name.strip():
        name = name.strip()
        TEMPLATES[name] = current_text
        save_templates()
        template_dropdown['values'] = list(TEMPLATES.keys())
        template_var.set(name)
        _log(f"Template '{name}' saved.", "info")

def delete_current_template():
    selected = template_var.get()
    if not selected:
        messagebox.showwarning("No Selection", "Select a template to delete.")
        return
    if selected == "Default":
        messagebox.showerror("Cannot Delete", "Default template cannot be deleted.")
        return
    if messagebox.askyesno("Confirm Delete", f"Delete template '{selected}'?"):
        del TEMPLATES[selected]
        save_templates()
        template_dropdown['values'] = list(TEMPLATES.keys())
        if list(TEMPLATES.keys()):
            template_var.set(list(TEMPLATES.keys())[0])
            load_template()
        else:
            msg_box.delete("1.0", tk.END)
        _log(f"Template '{selected}' deleted.", "warn")

tk.Button(template_row, text="Save as Template", bg=ACCENT2, fg="white", command=save_current_as_template, font=F_SMALL, padx=8, pady=3).pack(side="left", padx=5)
tk.Button(template_row, text="Delete Template", bg=RED, fg="white", command=delete_current_template, font=F_SMALL, padx=8, pady=3).pack(side="left")

_mf = tk.Frame(c2, bg=CARD)
_mf.pack(fill="x", padx=14, pady=(12, 4))
msg_box = tk.Text(_mf, height=6, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, font=F_LABEL, bd=0, highlightthickness=0, relief="flat", wrap="word", selectbackground=ACCENT2, selectforeground="white")
msg_box.pack(fill="x", expand=True, ipady=5, padx=4)
tk.Label(c2, text="Use {name} as placeholder — it will be replaced with each contact's name.", bg=CARD, fg=DIM, font=F_SMALL).pack(anchor="w", padx=16, pady=(2, 10))

# Send Mode
_section("Send Mode")
c3 = _card()
search_var = tk.BooleanVar(value=True)
_tr = tk.Frame(c3, bg=CARD)
_tr.pack(fill="x", padx=14, pady=(14, 8))
_mode_hint = tk.StringVar()
_mode_hint_lbl = None
def _on_toggle(is_on):
    if is_on:
        _mode_hint.set("Uses the New Chat button and search box. Faster but requires WhatsApp to be logged in.")
        _mode_hint_lbl.config(fg="#4ADE80")
    else:
        _mode_hint.set("Opens a fresh WhatsApp URL for every contact. Slower but very reliable.")
        _mode_hint_lbl.config(fg=DIM)
_tog = ToggleSwitch(_tr, variable=search_var, on_text="Search Mode (faster, recommended)", off_text="URL Mode (slower, fallback)", on_change=_on_toggle, bg=CARD)
_tog.pack(side="left")
_mode_hint_lbl = tk.Label(c3, textvariable=_mode_hint, bg=CARD, fg=DIM, font=F_SMALL, justify="left", anchor="w", wraplength=700)
_mode_hint_lbl.pack(anchor="w", padx=16, pady=(0, 12))
_on_toggle(True)

# Settings (break, batch, delays)
_section("Settings")
c4 = _card()
break_var = tk.StringVar(value="5")
batch_var = tk.StringVar(value="25")
min_var = tk.StringVar(value="4")
max_var = tk.StringVar(value="8")
_spin_row(c4, "Break between batches", break_var, 3, 60, "3-60 min")
_hdiv(c4)
_spin_row(c4, "Batch size", batch_var, 5, 200, "5-200 msgs")
_hdiv(c4)
_spin_row(c4, "Min delay per message", min_var, 1, 30, "1-30 sec")
_hdiv(c4)
_spin_row(c4, "Max delay per message", max_var, 1, 60, "1-60 sec")
tk.Frame(c4, bg=CARD, height=4).pack()

# Status
_section("Status")
c5 = _card()
_sr = tk.Frame(c5, bg=CARD)
_sr.pack(fill="x", padx=14, pady=(10, 5))
status_var = tk.StringVar(value="Idle")
tk.Label(_sr, textvariable=status_var, bg=CARD, fg=ACCENT, font=Font(family="Helvetica", size=10, weight="bold"), anchor="w").pack(side="left", fill="x", expand=True)
counter_var = tk.StringVar(value="—")
tk.Label(_sr, textvariable=counter_var, bg=CARD, fg=DIM, font=Font(family="Courier", size=10)).pack(side="right")
_ps = ttk.Style()
_ps.theme_use("clam")
_ps.configure("WA.Horizontal.TProgressbar", troughcolor=BORDER, background=ACCENT, darkcolor=ACCENT, lightcolor=ACCENT, bordercolor=CARD)
progress_var = tk.IntVar(value=0)
ttk.Progressbar(c5, variable=progress_var, style="WA.Horizontal.TProgressbar").pack(fill="x", padx=14, pady=(0, 12))

# Activity Log
_section("Activity Log")
c6 = _card(bot=8)
_lw = tk.Frame(c6, bg=CARD)
_lw.pack(fill="both", expand=True, padx=14, pady=10)
log_box = tk.Text(_lw, height=10, bg="#0C0E16", fg=DIM, font=F_MONO, bd=0, highlightthickness=0, relief="flat", state="disabled", selectbackground=ACCENT2)
_lsb = tk.Scrollbar(_lw, command=log_box.yview, bg=BORDER, troughcolor=CARD, bd=0, relief="flat", width=8)
log_box.configure(yscrollcommand=_lsb.set)
log_box.pack(side="left", fill="both", expand=True)
_lsb.pack(side="right", fill="y")
log_box.tag_config("ok", foreground=ACCENT)
log_box.tag_config("fail", foreground=RED)
log_box.tag_config("warn", foreground=YELLOW)
log_box.tag_config("info", foreground=BLUE)

def _log(msg, tag=None):
    log_box.configure(state="normal")
    ts = datetime.now().strftime("%H:%M:%S")
    log_box.insert(tk.END, f"[{ts}]  {msg}\n", tag)
    log_box.see(tk.END)
    log_box.configure(state="disabled")

# Actions
_section("Actions")
c7 = _card(bot=20)
_br = tk.Frame(c7, bg=CARD)
_br.pack(padx=14, pady=14, anchor="w")

def _start():
    try:
        bt = int(break_var.get())
        bsz = int(batch_var.get())
        mn = int(min_var.get())
        mx = int(max_var.get())
    except ValueError:
        messagebox.showerror("Invalid Settings", "All settings must be whole numbers.")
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
        messagebox.showerror("Empty Message", "Please enter a message template.")
        return
    progress_var.set(0)
    counter_var.set("—")
    status_var.set("Starting...")
    launch(file_var.get(), msg, _log, status_var, progress_var, counter_var,
           bt, bsz, mn, mx, search_var.get(), timer_label, session_var.get())

def _stop():
    global _stop_flag
    _stop_flag = True
    status_var.set("Stopping...")

def _retry():
    try:
        bt = int(break_var.get())
        bsz = int(batch_var.get())
        mn = int(min_var.get())
        mx = int(max_var.get())
    except ValueError:
        bt, bsz, mn, mx = 5, 25, 4, 8
    retry(msg_box.get("1.0", tk.END).strip(), _log, status_var, progress_var, counter_var,
          bt, bsz, mn, mx, search_var.get(), timer_label, session_var.get())

_btn(_br, "Start", ACCENT, _start, w=12)
_btn(_br, "Stop", RED, _stop, w=10)
_btn(_br, "Retry Failed", ORANGE, _retry, w=14)

root.mainloop()