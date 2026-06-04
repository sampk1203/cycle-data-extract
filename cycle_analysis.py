"""
cycle_analysis.py — Battery Cycle Rate Analysis
Run on Pop!_OS: python cycle_analysis.py
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import os

SHEET_DEFAULT = "cycle"

DEFAULT_DATA_COLS    = [("D", ""), ("E", "")]          # chg, dchg defaults
DEFAULT_RETAIN_COLS  = [("G", "")]                     # cap retention default

def col_letter_to_index(letter):
    letter = letter.strip().upper()
    idx = 0
    for ch in letter:
        idx = idx * 26 + (ord(ch) - ord('A') + 1)
    return idx - 1


def run_analysis(df, data_col_rows, retain_col_rows, schedule_raw, print_every, output_widget):
    """
    data_col_rows   : list of (letter_var, header_var) — printed as-is
    retain_col_rows : list of (letter_var, header_var) — printed normalised to 1st of each C-rate
    schedule_raw    : list of (label, count_str)
    """
    output_widget.config(state="normal")
    output_widget.delete("1.0", tk.END)

    def emit(text):
        output_widget.insert(tk.END, text + "\n")
        output_widget.see(tk.END)

    total_sheet = len(df)

    # ── resolve data columns ──────────────────────────────────────────────────
    data_cols = []    # list of (header_str, Series)
    for lv, hv in data_col_rows:
        letter = lv.get().strip()
        if not letter:
            continue
        try:
            idx    = col_letter_to_index(letter)
            series = df.iloc[:, idx].astype(float)
            header = str(df.columns[idx])
        except Exception:
            messagebox.showerror("Column Error", f"Cannot resolve column '{letter.upper()}'.")
            output_widget.config(state="disabled")
            return
        data_cols.append((header, series))

    # ── resolve retention columns ─────────────────────────────────────────────
    retain_cols = []  # list of (header_str, Series)
    for lv, hv in retain_col_rows:
        letter = lv.get().strip()
        if not letter:
            continue
        try:
            idx    = col_letter_to_index(letter)
            series = df.iloc[:, idx].astype(float)
            header = str(df.columns[idx])
        except Exception:
            messagebox.showerror("Retention Column Error", f"Cannot resolve column '{letter.upper()}'.")
            output_widget.config(state="disabled")
            return
        retain_cols.append((header, series))

    if not data_cols and not retain_cols:
        messagebox.showerror("Error", "Add at least one column.")
        output_widget.config(state="disabled")
        return

    # ── resolve schedule ──────────────────────────────────────────────────────
    schedule = []
    fixed_total = 0
    rest_idx = None
    for i, (label, count_str) in enumerate(schedule_raw):
        if count_str.strip().lower() == "rest":
            if rest_idx is not None:
                messagebox.showerror("Schedule Error", "Only one row can use 'rest'.")
                output_widget.config(state="disabled")
                return
            rest_idx = i
            schedule.append((label, None))
        else:
            try:
                n = int(count_str)
            except ValueError:
                messagebox.showerror("Schedule Error",
                    f"Count for '{label}' must be an integer or 'rest'.")
                output_widget.config(state="disabled")
                return
            fixed_total += n
            schedule.append((label, n))

    if rest_idx is not None:
        rest_count = total_sheet - fixed_total
        if rest_count <= 0:
            messagebox.showerror("Schedule Error",
                f"Fixed counts sum to {fixed_total}, nothing left for 'rest' "
                f"(sheet has {total_sheet} rows).")
            output_widget.config(state="disabled")
            return
        schedule[rest_idx] = (schedule[rest_idx][0], rest_count)
    else:
        if fixed_total > total_sheet:
            messagebox.showerror("Schedule Error",
                f"Schedule totals {fixed_total} but sheet has {total_sheet}.")
            output_widget.config(state="disabled")
            return

    # ── layout ────────────────────────────────────────────────────────────────
    TAG_W = 16
    NUM_W = 16
    ret_headers = [h for h, _ in retain_cols]
    all_headers = [h for h, _ in data_cols] + ret_headers
    if all_headers:
        NUM_W = max(NUM_W, max(len(h) for h in all_headers) + 1)

    n_cols    = len(data_cols) + len(retain_cols)
    total_w   = 2 + TAG_W + 2 + n_cols * (NUM_W + 2)
    SEP       = "─" * total_w
    SEP2      = "═" * total_w

    def hdr_line():
        h = f"  {'Cycle':<{TAG_W}}"
        for hdr, _ in data_cols:
            h += f"  {hdr:>{NUM_W}}"
        for hdr in ret_headers:
            h += f"  {hdr:>{NUM_W}}"
        return h

    def data_row(tag, d_vals, r_vals):
        row = f"  {'Cycle ' + tag:<{TAG_W}}"
        for v in d_vals:
            row += f"  {v:>{NUM_W}.2f}"
        for v in r_vals:
            row += f"  {v:>{NUM_W-1}.2f}%"
        return row

    # ── emit ──────────────────────────────────────────────────────────────────
    cursor = 0
    for label, n_cycles in schedule:
        g_data   = [s.iloc[cursor:cursor+n_cycles].reset_index(drop=True) for _, s in data_cols]
        g_retain = [s.iloc[cursor:cursor+n_cycles].reset_index(drop=True) for _, s in retain_cols]

        # normalise each retention series to its own first value
        g_ret_pct = []
        for s in g_retain:
            first = s.iloc[0]
            g_ret_pct.append(s / first * 100.0 if first != 0 else pd.Series([0.0]*n_cycles))

        emit(SEP2)
        emit(f"  C-RATE : {label}    |    Total cycles: {n_cycles}")
        emit(SEP2)
        emit(hdr_line())
        emit(SEP)

        rows = sorted({0, n_cycles - 1} | set(range(print_every - 1, n_cycles, print_every)))
        for i in rows:
            if i == 0 and n_cycles == 1:
                tag = "1st/Last"
            elif i == 0:
                tag = "1st"
            elif i == n_cycles - 1:
                tag = f"Last ({i+1})"
            else:
                tag = str(i + 1)
            emit(data_row(tag,
                          [s.iloc[i] for s in g_data],
                          [s.iloc[i] for s in g_ret_pct]))

        emit("")
        cursor += n_cycles

    emit(SEP2)
    emit("  Analysis complete.")
    emit(SEP2)
    output_widget.config(state="disabled")


# ── GUI ───────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Battery Cycle Rate Analyser")
        self.resizable(True, True)
        self.minsize(960, 720)

        self._xlsx_path    = tk.StringVar()
        self._sheet_var    = tk.StringVar(value=SHEET_DEFAULT)
        self._sheet_combo  = None
        self._df_cols      = []
        self._cached_df    = None   # full df, avoids re-read on every Run

        self._interval_var = tk.IntVar(value=50)
        self._data_rows    = []   # (letter_var, header_var, frame)
        self._retain_rows  = []   # (letter_var, header_var, frame)
        self._schedule_rows = []  # (label_var, count_var, frame)

        self._out_font_size = 11
        self._build_ui()

    BG    = "#f5f5f2"
    PANEL = "#eae8e3"
    ENTRY = "#ffffff"
    ACC   = "#2d6a4f"
    WARN  = "#b5451b"
    WARN2 = "#8b3414"
    TEXT  = "#1a1a1a"
    MUTED = "#666660"
    BASE  = 13

    def _fonts(self):
        return {
            "label": ("Liberation Sans", self.BASE),
            "head":  ("Liberation Sans", self.BASE, "bold"),
            "muted": ("Liberation Sans", self.BASE - 1),
        }

    def _build_ui(self):
        f = self._fonts()
        self.configure(bg=self.BG)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame",       background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL)
        style.configure("TLabel",       background=self.BG,    foreground=self.TEXT,  font=f["label"])
        style.configure("P.TLabel",     background=self.PANEL, foreground=self.TEXT,  font=f["label"])
        style.configure("H.TLabel",     background=self.PANEL, foreground=self.ACC,   font=f["head"])
        style.configure("M.TLabel",     background=self.PANEL, foreground=self.MUTED, font=f["muted"])
        style.configure("TEntry",       fieldbackground=self.ENTRY, foreground=self.TEXT,
                        insertcolor=self.TEXT, font=f["label"])
        style.configure("TCombobox",    fieldbackground=self.ENTRY, foreground=self.TEXT,
                        selectbackground=self.ENTRY, selectforeground=self.TEXT, font=f["label"])
        style.map("TCombobox",
                  fieldbackground=[("readonly", self.ENTRY)],
                  foreground=[("readonly", self.TEXT)])
        style.configure("Run.TButton",  background=self.WARN, foreground="#fff",
                        font=f["head"], relief="flat", padding=7)
        style.map("Run.TButton", background=[("active", self.WARN2)])
        style.configure("Sm.TButton",  background=self.PANEL, foreground=self.ACC,
                        font=f["label"], relief="flat", padding=3)
        style.map("Sm.TButton",  background=[("active", "#d4e8de")])
        style.configure("Out.TButton", background=self.PANEL, foreground=self.MUTED,
                        font=f["label"], relief="flat", padding=3)
        style.map("Out.TButton", background=[("active", "#dddbd6")])

        root_pad = ttk.Frame(self, style="TFrame", padding=12)
        root_pad.pack(fill="both", expand=True)

        # ── LEFT scrollable ───────────────────────────────────────────────────
        left_outer = ttk.Frame(root_pad, style="Panel.TFrame")
        left_outer.grid(row=0, column=0, sticky="nsew", padx=(0,10))

        lcanvas = tk.Canvas(left_outer, bg=self.PANEL, highlightthickness=0, width=340)
        lscroll = ttk.Scrollbar(left_outer, orient="vertical", command=lcanvas.yview)
        lcanvas.configure(yscrollcommand=lscroll.set)
        lscroll.pack(side="right", fill="y")
        lcanvas.pack(side="left", fill="both", expand=True)

        left = ttk.Frame(lcanvas, style="Panel.TFrame", padding=14)
        win  = lcanvas.create_window((0,0), window=left, anchor="nw")

        left.bind("<Configure>",  lambda e: lcanvas.configure(scrollregion=lcanvas.bbox("all")))
        lcanvas.bind("<Configure>", lambda e: lcanvas.itemconfig(win, width=e.width))
        lcanvas.bind_all("<MouseWheel>", lambda e: lcanvas.yview_scroll(-1*(e.delta//120), "units"))
        lcanvas.bind_all("<Button-4>",   lambda e: lcanvas.yview_scroll(-1, "units"))
        lcanvas.bind_all("<Button-5>",   lambda e: lcanvas.yview_scroll( 1, "units"))

        r = 0

        # FILE
        ttk.Label(left, text="FILE", style="H.TLabel").grid(
            row=r, column=0, columnspan=3, sticky="w"); r+=1
        ttk.Entry(left, textvariable=self._xlsx_path, width=26).grid(
            row=r, column=0, columnspan=2, sticky="ew", pady=(2,4))
        ttk.Button(left, text="Browse", style="Sm.TButton",
                   command=self._browse).grid(row=r, column=2, padx=(6,0)); r+=1
        ttk.Label(left, text="Sheet:", style="P.TLabel").grid(row=r, column=0, sticky="w", pady=(4,2))
        self._sheet_combo = ttk.Combobox(left, textvariable=self._sheet_var,
                                         values=[], width=18, state="normal")
        self._sheet_combo.grid(row=r, column=1, columnspan=2, sticky="w", pady=(4,2)); r+=1
        self._sheet_combo.bind("<<ComboboxSelected>>", self._on_sheet_change)

        interval_row = ttk.Frame(left, style="Panel.TFrame")
        interval_row.grid(row=r, column=0, columnspan=3, sticky="ew", pady=(6,2)); r+=1
        ttk.Label(interval_row, text="Print every", style="P.TLabel").pack(side="left")
        ttk.Spinbox(interval_row, from_=1, to=500, textvariable=self._interval_var,
                    width=5, font=self._fonts()["label"]).pack(side="left", padx=(6,6))
        ttk.Label(interval_row, text="cycles", style="P.TLabel").pack(side="left")

        # DATA COLUMNS
        r = self._section(left, r, "DATA COLUMNS",
                          "Printed as raw values (1st, last, every N cycles).")
        r = self._col_section(left, r, self._data_rows,
                              "_data_container", "_add_data_row", "_remove_data_row")
        for letter, _ in DEFAULT_DATA_COLS:
            self._add_data_row(letter)

        # RETENTION COLUMNS
        r = self._section(left, r, "NORMALISED COLUMNS",
                          "Normalised to 1st cycle of each C-rate block (shown as %).")
        r = self._col_section(left, r, self._retain_rows,
                              "_retain_container", "_add_retain_row", "_remove_retain_row")
        for letter, _ in DEFAULT_RETAIN_COLS:
            self._add_retain_row(letter)

        # C-RATE SCHEDULE
        r = self._section(left, r, "C-RATE SCHEDULE", "Use 'rest' for all remaining cycles.")
        shdr = ttk.Frame(left, style="Panel.TFrame")
        shdr.grid(row=r, column=0, columnspan=3, sticky="ew"); r+=1
        ttk.Label(shdr, text="Label",    style="P.TLabel", width=10).pack(side="left")
        ttk.Label(shdr, text="# Cycles", style="P.TLabel", width=10).pack(side="left", padx=(6,0))

        self._sched_container = ttk.Frame(left, style="Panel.TFrame")
        self._sched_container.grid(row=r, column=0, columnspan=3, sticky="ew"); r+=1
        sbtn = ttk.Frame(left, style="Panel.TFrame")
        sbtn.grid(row=r, column=0, columnspan=3, sticky="w", pady=(4,0)); r+=1
        ttk.Button(sbtn, text="+ row", style="Sm.TButton",
                   command=self._add_schedule_row).pack(side="left")
        ttk.Button(sbtn, text="− row", style="Sm.TButton",
                   command=self._remove_schedule_row).pack(side="left", padx=(6,0))

        for lbl, cnt in [("0.05C","3"), ("0.1C","12"), ("1C","rest")]:
            self._add_schedule_row(lbl, cnt)

        ttk.Button(left, text="RUN ANALYSIS", style="Run.TButton",
                   command=self._run).grid(
                   row=r, column=0, columnspan=3, sticky="ew", pady=(14,0)); r+=1

        left.columnconfigure(1, weight=1)

        # ── RIGHT OUTPUT ──────────────────────────────────────────────────────
        right = ttk.Frame(root_pad, style="Panel.TFrame", padding=12)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        top_bar = ttk.Frame(right, style="Panel.TFrame")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0,6))
        ttk.Label(top_bar, text="OUTPUT", style="H.TLabel").pack(side="left")
        ttk.Label(top_bar, text="  Font:", style="P.TLabel").pack(side="left")
        ttk.Button(top_bar, text="−", style="Sm.TButton", width=2,
                   command=self._font_dec).pack(side="left", padx=(4,2))
        self._font_lbl = ttk.Label(top_bar, text=str(self._out_font_size),
                                   style="P.TLabel", width=3)
        self._font_lbl.pack(side="left")
        ttk.Button(top_bar, text="+", style="Sm.TButton", width=2,
                   command=self._font_inc).pack(side="left", padx=(2,0))

        txt_frame = ttk.Frame(right, style="Panel.TFrame")
        txt_frame.grid(row=1, column=0, sticky="nsew")
        txt_frame.rowconfigure(0, weight=1)
        txt_frame.columnconfigure(0, weight=1)

        self._out = tk.Text(
            txt_frame, wrap="none", state="disabled",
            bg="#fafaf8", fg="#1a1a1a", insertbackground="#1a1a1a",
            font=("Monospace", self._out_font_size), relief="flat", borderwidth=1,
            selectbackground="#c8e6c9", selectforeground="#1a1a1a")
        vbar = ttk.Scrollbar(txt_frame, orient="vertical",   command=self._out.yview)
        hbar = ttk.Scrollbar(txt_frame, orient="horizontal", command=self._out.xview)
        self._out.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        self._out.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")

        bot_bar = ttk.Frame(right, style="Panel.TFrame")
        bot_bar.grid(row=2, column=0, sticky="ew", pady=(6,0))
        ttk.Button(bot_bar, text="Copy",      style="Out.TButton",
                   command=self._copy_output).pack(side="left")
        ttk.Button(bot_bar, text="Save .txt", style="Out.TButton",
                   command=self._save_output).pack(side="left", padx=(6,0))

        root_pad.columnconfigure(0, weight=1)
        root_pad.columnconfigure(1, weight=2)
        root_pad.rowconfigure(0, weight=1)

    # ── layout helpers ────────────────────────────────────────────────────────

    def _section(self, parent, r, title, subtitle=None):
        ttk.Separator(parent, orient="horizontal").grid(
            row=r, column=0, columnspan=3, sticky="ew", pady=10); r+=1
        ttk.Label(parent, text=title, style="H.TLabel").grid(
            row=r, column=0, columnspan=3, sticky="w"); r+=1
        if subtitle:
            ttk.Label(parent, text=subtitle, style="M.TLabel",
                      wraplength=290, justify="left").grid(
                row=r, column=0, columnspan=3, sticky="w", pady=(1,6)); r+=1
        # column header
        chdr = ttk.Frame(parent, style="Panel.TFrame")
        chdr.grid(row=r, column=0, columnspan=3, sticky="ew"); r+=1
        ttk.Label(chdr, text="Col",  style="P.TLabel", width=4).pack(side="left")
        ttk.Label(chdr, text="Header (from sheet)", style="P.TLabel").pack(side="left", padx=(8,0))
        return r

    def _col_section(self, parent, r, row_list, container_attr, add_cmd, rem_cmd):
        container = ttk.Frame(parent, style="Panel.TFrame")
        container.grid(row=r, column=0, columnspan=3, sticky="ew")
        setattr(self, container_attr, container)
        r += 1
        btn_frame = ttk.Frame(parent, style="Panel.TFrame")
        btn_frame.grid(row=r, column=0, columnspan=3, sticky="w", pady=(4,0)); r+=1
        ttk.Button(btn_frame, text="+ col", style="Sm.TButton",
                   command=getattr(self, add_cmd)).pack(side="left")
        ttk.Button(btn_frame, text="− col", style="Sm.TButton",
                   command=getattr(self, rem_cmd)).pack(side="left", padx=(6,0))
        return r

    # ── generic col-row factory ───────────────────────────────────────────────

    def _make_col_row(self, container, row_list, letter=""):
        lv = tk.StringVar(value=letter.upper())
        hv = tk.StringVar(value="")

        f = ttk.Frame(container, style="Panel.TFrame")
        f.pack(fill="x", pady=2)

        ent = ttk.Entry(f, textvariable=lv, width=4, style="TEntry")
        ent.pack(side="left")

        hdr_lbl = ttk.Label(f, textvariable=hv, style="M.TLabel", width=26)
        hdr_lbl.pack(side="left", padx=(8,0))

        def resolve(*_):
            ls = lv.get().strip()
            if not ls or not self._df_cols:
                hv.set("")
                return
            try:
                hv.set(self._df_cols[col_letter_to_index(ls)])
            except Exception:
                hv.set("?")

        ent.bind("<FocusOut>", resolve)
        ent.bind("<Return>",   resolve)
        if letter and self._df_cols:
            resolve()

        row_list.append((lv, hv, f))

    def _remove_col_row(self, row_list):
        if row_list:
            *_, f = row_list.pop()
            f.destroy()

    # ── data col rows ─────────────────────────────────────────────────────────

    def _add_data_row(self, letter=""):
        self._make_col_row(self._data_container, self._data_rows, letter)

    def _remove_data_row(self):
        self._remove_col_row(self._data_rows)

    # ── retain col rows ───────────────────────────────────────────────────────

    def _add_retain_row(self, letter=""):
        self._make_col_row(self._retain_container, self._retain_rows, letter)

    def _remove_retain_row(self):
        self._remove_col_row(self._retain_rows)

    # ── schedule rows ─────────────────────────────────────────────────────────

    def _add_schedule_row(self, label="", count=""):
        lv = tk.StringVar(value=label)
        cv = tk.StringVar(value=count)
        f  = ttk.Frame(self._sched_container, style="Panel.TFrame")
        f.pack(fill="x", pady=2)
        ttk.Entry(f, textvariable=lv, width=10, style="TEntry").pack(side="left")
        ttk.Entry(f, textvariable=cv, width=10, style="TEntry").pack(side="left", padx=(6,0))
        self._schedule_rows.append((lv, cv, f))

    def _remove_schedule_row(self):
        if self._schedule_rows:
            *_, f = self._schedule_rows.pop()
            f.destroy()

    # ── sheet/file ────────────────────────────────────────────────────────────

    def _refresh_headers(self):
        for row_list in (self._data_rows, self._retain_rows):
            for lv, hv, _ in row_list:
                ls = lv.get().strip()
                if not ls:
                    hv.set("")
                    continue
                try:
                    hv.set(self._df_cols[col_letter_to_index(ls)])
                except Exception:
                    hv.set("?")

    def _load_sheet_cols(self, path, sheet):
        try:
            df = pd.read_excel(path, sheet_name=sheet)
            self._cached_df = df.reset_index(drop=True)
            self._df_cols   = list(df.columns)
        except Exception:
            self._df_cols  = []
            self._cached_df = None
            return
        self._refresh_headers()

    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select Excel file",
            filetypes=[("Excel files","*.xlsx *.xlsm *.xls"),("All files","*.*")])
        if not path:
            return
        self._xlsx_path.set(path)
        try:
            xl     = pd.ExcelFile(path)
            sheets = xl.sheet_names
            self._sheet_combo["values"] = sheets
            chosen = SHEET_DEFAULT if SHEET_DEFAULT in sheets else sheets[0]
            self._sheet_var.set(chosen)
            self._load_sheet_cols(path, chosen)
        except Exception as e:
            messagebox.showwarning("Load failed", str(e))

    def _on_sheet_change(self, *_):
        path  = self._xlsx_path.get().strip()
        sheet = self._sheet_var.get().strip()
        if path and os.path.isfile(path):
            self._load_sheet_cols(path, sheet)

    # ── font ──────────────────────────────────────────────────────────────────

    def _font_inc(self):
        self._out_font_size = min(self._out_font_size + 1, 24)
        self._out.configure(font=("Monospace", self._out_font_size))
        self._font_lbl.config(text=str(self._out_font_size))

    def _font_dec(self):
        self._out_font_size = max(self._out_font_size - 1, 7)
        self._out.configure(font=("Monospace", self._out_font_size))
        self._font_lbl.config(text=str(self._out_font_size))

    # ── run ───────────────────────────────────────────────────────────────────

    def _run(self):
        xlsx = self._xlsx_path.get().strip()
        if not xlsx or not os.path.isfile(xlsx):
            messagebox.showerror("Error", "Select a valid Excel file first.")
            return
        if self._cached_df is None:
            messagebox.showerror("Error", "No sheet loaded. Browse and select a file first.")
            return

        sheet = self._sheet_var.get().strip() or SHEET_DEFAULT

        data_col_rows   = [(lv, hv) for lv, hv, _ in self._data_rows]
        retain_col_rows = [(lv, hv) for lv, hv, _ in self._retain_rows]

        schedule_raw = []
        rest_seen = False
        for lv, cv, _ in self._schedule_rows:
            label     = lv.get().strip()
            count_str = cv.get().strip()
            if not label or not count_str:
                continue
            if count_str.lower() == "rest":
                if rest_seen:
                    messagebox.showerror("Schedule Error", "Only one row can use 'rest'.")
                    return
                rest_seen = True
            elif not count_str.isdigit() or int(count_str) <= 0:
                messagebox.showerror("Input Error",
                    f"Count for '{label}' must be a positive integer or 'rest'.")
                return
            schedule_raw.append((label, count_str))

        if not schedule_raw:
            messagebox.showerror("Error", "Add at least one C-rate row.")
            return

        run_analysis(self._cached_df, data_col_rows, retain_col_rows, schedule_raw,
                     self._interval_var.get(), self._out)

    # ── output ────────────────────────────────────────────────────────────────

    def _copy_output(self):
        self.clipboard_clear()
        self.clipboard_append(self._out.get("1.0", tk.END))

    def _save_output(self):
        xlsx  = self._xlsx_path.get().strip()
        sheet = self._sheet_var.get().strip()
        suffix = ""
        if xlsx:
            base = os.path.splitext(os.path.basename(xlsx))[0]
            suffix = f"_{base}_{sheet}" if sheet else f"_{base}"

        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=f"analysis{suffix}",
            filetypes=[("Text files","*.txt"),("All files","*.*")])
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self._out.get("1.0", tk.END))


if __name__ == "__main__":
    app = App()
    app.mainloop()
