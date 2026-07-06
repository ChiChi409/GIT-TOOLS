import os
import subprocess
import ctypes
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "Git 备份小工具"

BG = "#faf9f6"
SURFACE = "#faf9f6"
BORDER = "#cccccc"
TEXT = "#1a1a1a"
MUTED = "#888888"
LINE_SOFT = "#e6e1d8"
UI_FONT_FALLBACKS = ("等线 Light", "Noto Sans SC", "等线", "Microsoft YaHei UI Light", "Segoe UI Light")
MONO_FONT = ("Consolas", 10)


STATUS_LABELS = {
    "A": "新增",
    "M": "修改",
    "D": "删除",
    "R": "重命名",
    "C": "复制",
    "U": "冲突",
    "?": "未跟踪",
    "!": "已忽略",
}


class GitError(Exception):
    pass


class GitMissingError(GitError):
    pass


def enable_high_dpi():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class GitBackupApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1120x720")
        self.minsize(980, 700)

        self.folder_var = tk.StringVar()
        self.message_var = tk.StringVar(value="备份：")
        self.repo_ready_var = tk.StringVar(value="请选择一个要备份的文件夹")
        self.selected_commit = None
        self.current_files = []

        self.configure(bg=BG)
        self.apply_tk_scaling()
        self.ui_font = self.pick_font(UI_FONT_FALLBACKS)
        self.mono_font = self.pick_font(("Cascadia Mono Light", "Cascadia Mono", "Consolas"))
        self._setup_style()
        self._build_ui()
        self._set_controls_state(False)

    def apply_tk_scaling(self):
        try:
            dpi = self.winfo_fpixels("1i")
            self.tk.call("tk", "scaling", max(1.0, dpi / 72.0))
        except tk.TclError:
            pass

    def pick_font(self, candidates):
        available = {name.lower(): name for name in tkfont.families(self)}
        for candidate in candidates:
            found = available.get(candidate.lower())
            if found:
                return found
        return candidates[-1]

    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        base_font = (self.ui_font, 10)
        title_font = (self.ui_font, 22)
        section_font = (self.ui_font, 11)

        style.configure(".", font=base_font)
        style.configure("App.TFrame", background=BG)
        style.configure("Surface.TFrame", background=SURFACE)
        style.configure("App.TLabel", background=BG, foreground=TEXT)
        style.configure("Muted.TLabel", background=BG, foreground=MUTED)
        style.configure("Surface.TLabel", background=SURFACE, foreground=TEXT)
        style.configure("SurfaceMuted.TLabel", background=SURFACE, foreground=MUTED)
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=title_font)
        style.configure("Section.TLabel", background=SURFACE, foreground=TEXT, font=section_font)

        style.configure(
            "TEntry",
            fieldbackground=BG,
            foreground=TEXT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            insertcolor=TEXT,
            padding=(11, 8),
            relief="flat",
        )
        style.configure(
            "TCombobox",
            fieldbackground=BG,
            foreground=TEXT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            arrowcolor=TEXT,
            padding=(9, 7),
        )
        style.configure(
            "TButton",
            background=BG,
            foreground=TEXT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            focusthickness=0,
            padding=(18, 10),
            relief="flat",
        )
        style.map(
            "TButton",
            background=[("active", TEXT), ("disabled", BG)],
            foreground=[("active", BG), ("disabled", "#b6b6b6")],
            bordercolor=[("active", TEXT), ("disabled", LINE_SOFT)],
        )
        style.configure(
            "Primary.TButton",
            background=BG,
            foreground=TEXT,
            bordercolor=TEXT,
            lightcolor=TEXT,
            darkcolor=TEXT,
            padding=(20, 10),
            relief="flat",
        )
        style.map(
            "Primary.TButton",
            background=[("active", TEXT), ("disabled", BG)],
            foreground=[("active", BG), ("disabled", "#b6b6b6")],
            bordercolor=[("active", TEXT), ("disabled", LINE_SOFT)],
        )
        style.configure(
            "Danger.TButton",
            background=BG,
            foreground=TEXT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=(18, 10),
            relief="flat",
        )
        style.map(
            "Danger.TButton",
            background=[("active", TEXT), ("disabled", BG)],
            foreground=[("active", BG), ("disabled", "#b6b6b6")],
            bordercolor=[("active", TEXT), ("disabled", LINE_SOFT)],
        )

        style.configure(
            "Treeview",
            background=SURFACE,
            fieldbackground=SURFACE,
            foreground=TEXT,
            rowheight=36,
            bordercolor=SURFACE,
            lightcolor=SURFACE,
            darkcolor=SURFACE,
        )
        style.configure(
            "Treeview.Heading",
            background=BG,
            foreground=MUTED,
            relief="flat",
            padding=(8, 10),
            font=(self.ui_font, 9),
        )
        style.map(
            "Treeview",
            background=[("selected", TEXT)],
            foreground=[("selected", BG)],
        )

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self, style="App.TFrame", padding=(34, 32, 34, 20))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="把常用 Git 备份操作变成几个必要按钮",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(12, 0))

        top = ttk.Frame(self, style="Surface.TFrame", padding=(0, 0, 0, 22))
        top.grid(row=1, column=0, sticky="ew", padx=34, pady=(0, 20))
        top.columnconfigure(1, weight=1)

        self.choose_button = ttk.Button(top, text="选择文件夹", command=self.choose_folder, style="Primary.TButton")
        self.choose_button.grid(row=0, column=0, padx=(0, 12))
        folder_entry = ttk.Entry(top, textvariable=self.folder_var)
        folder_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        self.open_button = ttk.Button(top, text="打开文件夹", command=self.open_folder)
        self.open_button.grid(row=0, column=2, padx=(0, 12))
        self.init_button = ttk.Button(top, text="初始化仓库", command=self.init_repo)
        self.init_button.grid(row=0, column=3)

        ttk.Label(top, textvariable=self.repo_ready_var, style="SurfaceMuted.TLabel").grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(14, 0)
        )

        main = ttk.Frame(self, style="App.TFrame")
        main.grid(row=2, column=0, sticky="nsew", padx=34, pady=(0, 18))
        main.columnconfigure(0, weight=1, uniform="columns")
        main.columnconfigure(1, weight=1, uniform="columns")
        main.rowconfigure(0, weight=1)

        left = ttk.Frame(main, style="Surface.TFrame", padding=(0, 0, 28, 0))
        right = ttk.Frame(main, style="Surface.TFrame", padding=(28, 0, 0, 0))
        left.grid(row=0, column=0, sticky="nsew")
        right.grid(row=0, column=1, sticky="nsew")

        divider = tk.Frame(main, bg=LINE_SOFT, width=1)
        divider.place(relx=0.5, rely=0, relheight=1, anchor="n")

        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=3)
        right.rowconfigure(2, weight=1)
        right.rowconfigure(3, weight=1)

        changes_header = ttk.Frame(left, style="Surface.TFrame")
        changes_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        changes_header.columnconfigure(0, weight=1)
        ttk.Label(changes_header, text="当前文件变化", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(changes_header, text="刷新变化", command=self.refresh_status).grid(row=0, column=1)

        self.changes = tk.Listbox(
            left,
            activestyle="none",
            bg=SURFACE,
            fg=TEXT,
            selectbackground=TEXT,
            selectforeground=BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=TEXT,
            borderwidth=0,
            font=(self.ui_font, 10),
            relief="flat",
            selectborderwidth=0,
        )
        self.changes.grid(row=1, column=0, sticky="nsew")
        changes_scroll = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.changes.yview)
        changes_scroll.grid(row=1, column=1, sticky="ns")
        self.changes.configure(yscrollcommand=changes_scroll.set)

        backup_box = ttk.Frame(left, style="Surface.TFrame", padding=(0, 24, 0, 0))
        backup_box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        backup_box.columnconfigure(0, weight=1)
        ttk.Label(backup_box, text="创建备份", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 14))
        backup_controls = ttk.Frame(backup_box, style="Surface.TFrame")
        backup_controls.grid(row=1, column=0, sticky="ew")
        backup_controls.columnconfigure(0, weight=1)
        ttk.Entry(backup_controls, textvariable=self.message_var).grid(row=0, column=0, sticky="ew", padx=(0, 12))
        ttk.Button(backup_controls, text="创建备份", command=self.create_backup, style="Primary.TButton").grid(row=0, column=1)

        history_header = ttk.Frame(right, style="Surface.TFrame")
        history_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        history_header.columnconfigure(0, weight=1)
        ttk.Label(history_header, text="备份历史", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(history_header, text="刷新历史", command=self.refresh_history).grid(row=0, column=1)

        self.history = ttk.Treeview(right, columns=("hash", "date", "message"), show="headings", height=7)
        self.history.heading("hash", text="版本")
        self.history.heading("date", text="时间")
        self.history.heading("message", text="说明")
        self.history.column("hash", width=90, stretch=False)
        self.history.column("date", width=210, stretch=False)
        self.history.column("message", width=320, stretch=True)
        self.history.grid(row=1, column=0, sticky="nsew")
        history_scroll = ttk.Scrollbar(right, orient=tk.VERTICAL, command=self.history.yview)
        history_scroll.grid(row=1, column=1, sticky="ns")
        self.history.configure(yscrollcommand=history_scroll.set)
        self.history.bind("<<TreeviewSelect>>", self.on_history_select)

        restore_box = ttk.Frame(right, style="Surface.TFrame", padding=(0, 16, 0, 0))
        restore_box.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(8, 14))
        restore_box.columnconfigure(0, weight=1)
        restore_box.rowconfigure(1, weight=1)
        ttk.Label(restore_box, text="从选中的备份恢复文件", style="Section.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 14)
        )
        self.restore_files = tk.Listbox(
            restore_box,
            activestyle="none",
            bg=SURFACE,
            fg=TEXT,
            selectbackground=TEXT,
            selectforeground=BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=TEXT,
            borderwidth=0,
            font=(self.ui_font, 10),
            relief="flat",
            selectborderwidth=0,
            selectmode=tk.EXTENDED,
            height=4,
        )
        self.restore_files.grid(row=1, column=0, columnspan=3, sticky="nsew")
        restore_scroll = ttk.Scrollbar(restore_box, orient=tk.VERTICAL, command=self.restore_files.yview)
        restore_scroll.grid(row=1, column=3, sticky="ns")
        self.restore_files.configure(yscrollcommand=restore_scroll.set)

        restore_actions = ttk.Frame(restore_box, style="Surface.TFrame")
        restore_actions.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        restore_actions.columnconfigure(0, weight=1)
        ttk.Button(
            restore_actions,
            text="恢复选中文件",
            command=self.restore_selected_files,
            style="Danger.TButton",
        ).grid(row=0, column=1, padx=(0, 12))
        ttk.Button(
            restore_actions,
            text="恢复这次备份的全部文件",
            command=self.restore_all_files,
            style="Danger.TButton",
        ).grid(row=0, column=2)

        detail_box = ttk.Frame(right, style="Surface.TFrame")
        detail_box.grid(row=3, column=0, columnspan=2, sticky="nsew")
        detail_box.columnconfigure(0, weight=1)
        detail_box.rowconfigure(1, weight=1)
        ttk.Label(detail_box, text="备份详情", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 14))
        self.details = tk.Text(
            detail_box,
            wrap="none",
            height=6,
            state="disabled",
            bg=SURFACE,
            fg=TEXT,
            insertbackground=TEXT,
            selectbackground=TEXT,
            selectforeground=BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=TEXT,
            borderwidth=0,
            relief="flat",
            font=(self.mono_font, 10),
            padx=14,
            pady=14,
        )
        self.details.grid(row=1, column=0, sticky="nsew")
        detail_y = ttk.Scrollbar(detail_box, orient=tk.VERTICAL, command=self.details.yview)
        detail_y.grid(row=1, column=1, sticky="ns")
        detail_x = ttk.Scrollbar(detail_box, orient=tk.HORIZONTAL, command=self.details.xview)
        detail_x.grid(row=2, column=0, sticky="ew")
        self.details.configure(yscrollcommand=detail_y.set, xscrollcommand=detail_x.set)

        bottom = ttk.Frame(self, style="App.TFrame", padding=(34, 0, 34, 26))
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)
        self.output_var = tk.StringVar(value="准备就绪")
        ttk.Label(bottom, textvariable=self.output_var, style="Muted.TLabel").grid(row=0, column=0, sticky="w")

    def choose_folder(self):
        folder = filedialog.askdirectory(title="选择要备份的文件夹")
        if not folder:
            return
        self.folder_var.set(folder)
        self.load_folder()

    def open_folder(self):
        folder = self.folder
        if not folder:
            messagebox.showinfo(APP_TITLE, "请先选择一个文件夹。")
            return
        os.startfile(folder)

    def load_folder(self):
        if not self.folder:
            self._set_controls_state(False)
            return
        if not os.path.isdir(self.folder):
            self.repo_ready_var.set("文件夹不存在")
            self._set_controls_state(False)
            return

        if self.is_git_repo():
            self.repo_ready_var.set("这个文件夹已经可以用 Git 备份")
            self._set_controls_state(True)
            self.refresh_status()
            self.refresh_history()
        else:
            self.repo_ready_var.set("这个文件夹还不是 Git 仓库，请先初始化")
            self._set_controls_state(False)
            self.init_button.configure(state=tk.NORMAL)
            self.clear_lists()

    @property
    def folder(self):
        return self.folder_var.get().strip()

    def _set_controls_state(self, ready):
        state = tk.NORMAL if ready else tk.DISABLED
        self.choose_button.configure(state=tk.NORMAL)
        self.open_button.configure(state=tk.NORMAL if self.folder else tk.DISABLED)
        self.init_button.configure(state=tk.NORMAL if self.folder and not ready else tk.DISABLED)
        for child in self.winfo_children():
            self._set_child_state(child, state)
        self.choose_button.configure(state=tk.NORMAL)
        self.open_button.configure(state=tk.NORMAL if self.folder else tk.DISABLED)
        self.init_button.configure(state=tk.NORMAL if self.folder and not ready else tk.DISABLED)

    def _set_child_state(self, widget, state):
        for child in widget.winfo_children():
            if child in (self.choose_button, self.open_button, self.init_button):
                continue
            if isinstance(child, ttk.Combobox):
                try:
                    child.configure(state="readonly" if state == tk.NORMAL else tk.DISABLED)
                except tk.TclError:
                    pass
            elif isinstance(child, (ttk.Button, ttk.Entry, tk.Listbox, tk.Text, ttk.Treeview)):
                try:
                    child.configure(state=state)
                except tk.TclError:
                    pass
            self._set_child_state(child, state)

    def run_git(self, args, check=True):
        if not self.folder:
            raise GitError("请先选择文件夹。")
        try:
            process = subprocess.run(
                ["git", "-C", self.folder, *args],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except FileNotFoundError as exc:
            raise GitMissingError("没有找到 Git。请先安装 Git，或用“启动 Git 备份小工具.vbs”让工具自动检测安装。") from exc
        output = (process.stdout + process.stderr).strip()
        if check and process.returncode != 0:
            raise GitError(output or "Git 命令执行失败。")
        return output

    def is_git_repo(self):
        try:
            output = self.run_git(["rev-parse", "--is-inside-work-tree"], check=True)
            return output.splitlines()[0].strip() == "true"
        except GitMissingError as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return False
        except GitError:
            return False

    def init_repo(self):
        if not self.folder:
            messagebox.showinfo(APP_TITLE, "请先选择一个文件夹。")
            return
        try:
            self.run_git(["init"])
            self.ensure_git_identity()
            self.output_var.set("初始化成功，现在可以创建备份了。")
            self.load_folder()
        except GitError as exc:
            messagebox.showerror(APP_TITLE, str(exc))

    def ensure_git_identity(self):
        name = self.run_git(["config", "user.name"], check=False).strip()
        email = self.run_git(["config", "user.email"], check=False).strip()
        if not name:
            self.run_git(["config", "user.name", "Git Backup Tool"])
        if not email:
            self.run_git(["config", "user.email", "git-backup-tool@example.local"])

    def refresh_status(self):
        if not self.is_git_repo():
            self.load_folder()
            return
        self.changes.delete(0, tk.END)
        output = self.run_git(["status", "--porcelain=v1"], check=False)
        lines = [line for line in output.splitlines() if line.strip()]
        if not lines:
            self.changes.insert(tk.END, "当前没有文件变化")
            self.output_var.set("当前没有需要备份的内容。")
            return
        for line in lines:
            status = line[:2]
            path = line[3:] if len(line) > 3 else ""
            label = self.describe_status(status)
            self.changes.insert(tk.END, f"{label}  {path}")
        self.output_var.set(f"发现 {len(lines)} 个文件变化。")

    def describe_status(self, status):
        marks = [mark for mark in status if mark.strip()]
        if not marks:
            return "变化"
        labels = [STATUS_LABELS.get(mark, mark) for mark in marks]
        return "/".join(dict.fromkeys(labels))

    def create_backup(self):
        if not self.is_git_repo():
            messagebox.showinfo(APP_TITLE, "请先初始化仓库。")
            return
        message = self.message_var.get().strip()
        if not message or message == "备份：":
            message = "备份"
        status = self.run_git(["status", "--porcelain=v1"], check=False)
        if not status.strip():
            messagebox.showinfo(APP_TITLE, "当前没有需要备份的内容。")
            return
        try:
            self.ensure_git_identity()
            self.run_git(["add", "-A"])
            output = self.run_git(["commit", "-m", message])
            self.output_var.set("备份创建成功。")
            self.message_var.set("备份：")
            self.refresh_status()
            self.refresh_history()
            messagebox.showinfo(APP_TITLE, f"备份创建成功，历史已刷新。\n\n{self.short_output(output)}")
        except GitError as exc:
            messagebox.showerror(APP_TITLE, str(exc))

    def refresh_history(self):
        for item in self.history.get_children():
            self.history.delete(item)
        self.selected_commit = None
        self.current_files = []
        self.restore_files.delete(0, tk.END)
        self.set_details("")

        output = self.run_git(
            ["log", "--date=format:%Y-%m-%d %H:%M:%S", "--pretty=format:%h%x09%ad%x09%s", "-n", "100"],
            check=False,
        )
        if not output.strip():
            self.output_var.set("还没有备份历史。")
            return
        inserted = []
        for line in output.splitlines():
            parts = line.split("\t", 2)
            if len(parts) == 3:
                inserted.append(self.history.insert("", tk.END, values=parts))
        if inserted:
            first = inserted[0]
            self.history.selection_set(first)
            self.history.focus(first)
            self.history.see(first)
            self.on_history_select()
            self.output_var.set(f"已刷新备份历史，共 {len(inserted)} 条。")
        else:
            self.output_var.set("没有解析到备份历史，请检查仓库状态。")

    def on_history_select(self, _event=None):
        selection = self.history.selection()
        if not selection:
            return
        values = self.history.item(selection[0], "values")
        if not values:
            return
        self.selected_commit = values[0]
        self.load_commit_details(self.selected_commit)
        self.load_commit_files(self.selected_commit)

    def load_commit_details(self, commit_hash):
        output = self.run_git(
            ["show", "--stat", "--name-status", "--format=medium", "--date=local", commit_hash],
            check=False,
        )
        self.set_details(output)

    def load_commit_files(self, commit_hash):
        output = self.run_git(["show", "--name-only", "--pretty=format:", commit_hash], check=False)
        files = []
        for line in output.splitlines():
            path = line.strip()
            if path and path not in files:
                files.append(path)
        self.current_files = files
        self.restore_files.delete(0, tk.END)
        for path in files:
            self.restore_files.insert(tk.END, path)
        if files:
            self.restore_files.selection_set(0)

    def restore_selected_files(self):
        if not self.selected_commit:
            messagebox.showinfo(APP_TITLE, "请先在右侧选择一条备份历史。")
            return
        selected = [self.restore_files.get(index) for index in self.restore_files.curselection()]
        if not selected:
            messagebox.showinfo(APP_TITLE, "请先在文件列表里选择要恢复的文件。")
            return
        self.restore_files_from_commit(selected, "选中的文件")

    def restore_all_files(self):
        if not self.selected_commit:
            messagebox.showinfo(APP_TITLE, "请先在右侧选择一条备份历史。")
            return
        if not self.current_files:
            messagebox.showinfo(APP_TITLE, "这条备份里没有可恢复的文件。")
            return
        self.restore_files_from_commit(self.current_files, "这次备份的全部文件")

    def restore_files_from_commit(self, files, label):
        file_count = len(files)
        preview = "\n".join(files[:8])
        if file_count > 8:
            preview += f"\n……还有 {file_count - 8} 个文件"
        confirmed = messagebox.askyesno(
            APP_TITLE,
            f"确定要把{label}恢复到选中备份里的状态吗？\n\n版本：{self.selected_commit}\n数量：{file_count} 个文件\n\n{preview}",
        )
        if not confirmed:
            return
        try:
            self.run_git(["checkout", self.selected_commit, "--", *files])
            self.refresh_status()
            self.output_var.set(f"已恢复 {file_count} 个文件。")
            messagebox.showinfo(APP_TITLE, "文件已恢复。恢复本身也会变成一次新的文件变化，如需保存请再创建备份。")
        except GitError as exc:
            messagebox.showerror(APP_TITLE, str(exc))

    def clear_lists(self):
        self.changes.delete(0, tk.END)
        for item in self.history.get_children():
            self.history.delete(item)
        self.set_details("")
        self.current_files = []
        self.restore_files.delete(0, tk.END)

    def set_details(self, text):
        self.details.configure(state=tk.NORMAL)
        self.details.delete("1.0", tk.END)
        if text:
            self.details.insert("1.0", text)
        self.details.configure(state=tk.DISABLED)

    def short_output(self, text):
        lines = [line for line in text.splitlines() if line.strip()]
        return "\n".join(lines[-8:]) if lines else "操作成功。"


if __name__ == "__main__":
    enable_high_dpi()
    app = GitBackupApp()
    app.mainloop()
