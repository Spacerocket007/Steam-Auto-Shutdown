#!/usr/bin/env python3
"""Steam Auto Shutdown - turns your computer off once Steam downloads finish.

Works on Windows and Linux (and should work on macOS). Only needs Python 3.8+
with tkinter (on Debian/Ubuntu: sudo apt install python3-tk).

How it works: while Steam downloads a game, it keeps the files in
steamapps/downloading. When that folder has stayed empty for a few checks in a
row, the app starts a visible countdown that you can cancel, and then shuts
the computer down.
"""

import os
import re
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog
from tkinter import font as tkfont

APP_NAME = "Steam Auto Shutdown"
APP_VERSION = "3.0"

CHECK_INTERVAL_MS = 5000      # how often the download folder is checked
EMPTY_CHECKS_REQUIRED = 3     # folder must be empty this many checks in a row
COUNTDOWN_SECONDS = 60        # time to cancel before the computer shuts down
MAX_LISTED_DOWNLOADS = 5

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

# Steam-like dark palette
BG = "#171a21"
CARD = "#1b2838"
CARD_BORDER = "#2a475e"
TEXT = "#c7d5e0"
MUTED = "#8f98a0"
ACCENT = "#66c0f4"
BUTTON = "#2a475e"
BUTTON_HOVER = "#3d6c8d"
PRIMARY = "#5c7e10"
PRIMARY_HOVER = "#75a014"
DANGER = "#a8322d"
DANGER_HOVER = "#c43c36"

STATUS_COLORS = {
    "off": "#5c6670",
    "waiting": ACCENT,
    "watching": "#a4d007",
    "confirming": "#e5a50a",
    "countdown": "#e0433b",
    "error": "#e0433b",
}


# --------------------------------------------------------------------------
# Finding Steam and reading what it is downloading
# --------------------------------------------------------------------------

def _windows_steam_path():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            return winreg.QueryValueEx(key, "SteamPath")[0]
    except (ImportError, OSError):
        return None


def steam_roots():
    """Likely Steam install folders on this computer."""
    home = os.path.expanduser("~")
    candidates = []
    if IS_WINDOWS:
        candidates.append(_windows_steam_path())
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(env)
            if base:
                candidates.append(os.path.join(base, "Steam"))
    elif IS_MAC:
        candidates.append(os.path.join(home, "Library", "Application Support", "Steam"))
    else:
        candidates += [
            os.path.join(home, ".steam", "steam"),
            os.path.join(home, ".local", "share", "Steam"),
            os.path.join(home, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
            os.path.join(home, "snap", "steam", "common", ".local", "share", "Steam"),
        ]
    return [c for c in candidates if c and os.path.isdir(c)]


def library_paths(root):
    """The Steam install itself plus any extra libraries (other drives)."""
    paths = [root]
    vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
    try:
        with open(vdf, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return paths
    for match in re.finditer(r'"path"\s+"([^"]+)"', text):
        paths.append(match.group(1).replace("\\\\", "\\"))
    return paths


def find_download_folders():
    """Every steamapps/downloading folder that exists, without duplicates."""
    found = []
    seen = set()
    for root in steam_roots():
        for lib in library_paths(root):
            folder = os.path.join(lib, "steamapps", "downloading")
            if not os.path.isdir(folder):
                continue
            key = os.path.normcase(os.path.realpath(folder))
            if key not in seen:
                seen.add(key)
                found.append(folder)
    return found


_APPID_DIR = re.compile(r"^(\d+)$")
_STATE_FILE = re.compile(r"^state_(\d+)_")
_name_cache = {}


def game_name(steamapps, appid):
    """Look up a game's name in its appmanifest file, if Steam has written one."""
    key = (steamapps, appid)
    if key not in _name_cache:
        name = None
        manifest = os.path.join(steamapps, "appmanifest_%s.acf" % appid)
        try:
            with open(manifest, encoding="utf-8", errors="replace") as f:
                match = re.search(r'"name"\s+"([^"]+)"', f.read())
            if match:
                name = match.group(1)
        except OSError:
            pass
        if name is None:
            return "App %s" % appid  # not cached: the manifest may appear later
        _name_cache[key] = name
    return _name_cache[key]


def scan(folders):
    """Return (downloads, entry_count) for the given downloading folders.

    downloads is a sorted list of game names. entry_count counts every item in
    the folders, so a file this app does not recognise still counts as
    "something is downloading", like in earlier versions.
    """
    names = set()
    entries = 0
    for folder in folders:
        items = os.listdir(folder)  # OSError is handled by the caller
        entries += len(items)
        steamapps = os.path.dirname(os.path.normpath(folder))
        for item in items:
            match = _APPID_DIR.match(item) or _STATE_FILE.match(item)
            if match:
                names.add(game_name(steamapps, match.group(1)))
    return sorted(names, key=str.lower), entries


def shut_down_computer():
    """Ask the OS to power off now. Returns an error message, or None."""
    if IS_WINDOWS:
        commands = [["shutdown", "/s", "/t", "0"]]
    elif IS_MAC:
        commands = [["osascript", "-e", 'tell application "System Events" to shut down']]
    else:
        commands = [["systemctl", "poweroff"], ["shutdown", "-h", "now"]]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    last_error = "no shutdown command available"
    for cmd in commands:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)
        except OSError as exc:
            last_error = str(exc)
            continue
        if result.returncode == 0:
            return None
        last_error = (result.stderr or result.stdout).strip() or "exit code %d" % result.returncode
    return last_error


# --------------------------------------------------------------------------
# Window
# --------------------------------------------------------------------------

class FlatButton(tk.Label):
    """A flat, coloured button that looks the same on every platform."""

    def __init__(self, master, text, command, color, hover, **kw):
        super().__init__(master, text=text, bg=color, fg="white", cursor="hand2",
                         padx=16, pady=10, **kw)
        self._command = command
        self._enabled = True
        self.set_colors(color, hover)
        self.bind("<Enter>", lambda e: self._enabled and self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._color if self._enabled else BUTTON))
        self.bind("<ButtonRelease-1>", self._click)

    def set_colors(self, color, hover):
        self._color, self._hover = color, hover
        self.config(bg=color if self._enabled else BUTTON)

    def set_enabled(self, enabled):
        self._enabled = enabled
        self.config(bg=self._color if enabled else BUTTON,
                    fg="white" if enabled else MUTED,
                    cursor="hand2" if enabled else "arrow")

    def _click(self, _event):
        if self._enabled:
            self._command()


class App:
    def __init__(self, root):
        self.root = root
        self.folders = find_download_folders()
        self.armed = False
        self.seen_download = False
        self.empty_streak = 0
        self.seconds_left = 0
        self._check_job = None
        self._countdown_job = None

        self._build_ui()
        self._show_folders()
        self.check_now()

    # ---- layout ---------------------------------------------------------

    def _build_ui(self):
        root = self.root
        root.title(APP_NAME)
        root.configure(bg=BG)
        root.minsize(480, 430)

        family = tkfont.nametofont("TkDefaultFont").actual()["family"]
        if IS_WINDOWS:
            family = "Segoe UI"
        self.f_title = tkfont.Font(family=family, size=15, weight="bold")
        self.f_status = tkfont.Font(family=family, size=13, weight="bold")
        self.f_body = tkfont.Font(family=family, size=10)
        self.f_small = tkfont.Font(family=family, size=9)
        self.f_button = tkfont.Font(family=family, size=11, weight="bold")
        self.f_big = tkfont.Font(family=family, size=30, weight="bold")

        outer = tk.Frame(root, bg=BG, padx=18, pady=16)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x")
        tk.Label(header, text=APP_NAME, font=self.f_title, bg=BG, fg="white").pack(side="left")
        tk.Label(header, text="v" + APP_VERSION, font=self.f_small, bg=BG, fg=MUTED).pack(side="right", anchor="s")

        # status card
        status = self._card(outer)
        status.pack(fill="x", pady=(14, 10))
        row = tk.Frame(status, bg=CARD)
        row.pack(fill="x")
        self.dot = tk.Canvas(row, width=16, height=16, bg=CARD, highlightthickness=0)
        self.dot_item = self.dot.create_oval(2, 2, 14, 14, fill=STATUS_COLORS["off"], outline="")
        self.dot.pack(side="left", padx=(0, 10))
        self.status_title = tk.Label(row, text="", font=self.f_status, bg=CARD, fg="white", anchor="w")
        self.status_title.pack(side="left", fill="x", expand=True)
        self.checked_label = tk.Label(row, text="", font=self.f_small, bg=CARD, fg=MUTED)
        self.checked_label.pack(side="right")
        self.status_detail = tk.Label(status, text="", font=self.f_body, bg=CARD, fg=MUTED,
                                      anchor="w", justify="left", wraplength=400)
        self.status_detail.pack(fill="x", padx=(26, 0), pady=(4, 0))
        self.countdown_label = tk.Label(status, text="", font=self.f_big, bg=CARD, fg=STATUS_COLORS["countdown"])

        # downloads card
        downloads = self._card(outer)
        downloads.pack(fill="both", expand=True)
        tk.Label(downloads, text="DOWNLOADS", font=self.f_small, bg=CARD, fg=ACCENT, anchor="w").pack(fill="x")
        self.downloads_list = tk.Label(downloads, text="", font=self.f_body, bg=CARD, fg=TEXT,
                                       anchor="nw", justify="left")
        self.downloads_list.pack(fill="both", expand=True, pady=(6, 0))

        # folder row
        folder_row = tk.Frame(outer, bg=BG)
        folder_row.pack(fill="x", pady=(10, 12))
        self.folder_label = tk.Label(folder_row, text="", font=self.f_small, bg=BG, fg=MUTED,
                                     anchor="w", justify="left")
        self.folder_label.pack(side="left", fill="x", expand=True)
        change = tk.Label(folder_row, text="Change folder…", font=self.f_small, bg=BG, fg=ACCENT, cursor="hand2")
        change.pack(side="right")
        change.bind("<ButtonRelease-1>", lambda e: self.choose_folder())

        self.main_button = FlatButton(outer, "", self.on_main_button, PRIMARY, PRIMARY_HOVER, font=self.f_button)
        self.main_button.pack(fill="x")

        root.bind("<Configure>", self._on_resize)

    def _card(self, parent):
        return tk.Frame(parent, bg=CARD, padx=14, pady=12,
                        highlightthickness=1, highlightbackground=CARD_BORDER)

    def _on_resize(self, event):
        if event.widget is self.root:
            self.status_detail.config(wraplength=max(200, event.width - 110))

    # ---- folder handling ----------------------------------------------

    def _show_folders(self):
        if not self.folders:
            text = "Steam's download folder wasn't found. Choose steamapps/downloading."
        elif len(self.folders) == 1:
            text = "Watching: " + self._shorten(self.folders[0])
        else:
            text = "Watching %d Steam libraries" % len(self.folders)
        self.folder_label.config(text=text)

    @staticmethod
    def _shorten(path, limit=52):
        return path if len(path) <= limit else "…" + path[-(limit - 1):]

    def choose_folder(self):
        start = self.folders[0] if self.folders else os.path.expanduser("~")
        path = filedialog.askdirectory(title="Choose Steam's steamapps/downloading folder",
                                       initialdir=start, mustexist=True)
        if not path:
            return
        # Accept the Steam folder or steamapps too, and go to downloading inside it.
        for sub in (("steamapps", "downloading"), ("downloading",)):
            candidate = os.path.join(path, *sub)
            if os.path.basename(os.path.normpath(path)).lower() != "downloading" and os.path.isdir(candidate):
                path = candidate
                break
        self.folders = [path]
        self.seen_download = False
        self.empty_streak = 0
        self._show_folders()
        self.check_now()

    # ---- main button ----------------------------------------------------

    def on_main_button(self):
        if self._countdown_job is not None:
            self.cancel_countdown()
        elif self.armed:
            self.armed = False
            self.check_now()
        else:
            self.armed = True
            self.seen_download = False
            self.empty_streak = 0
            self.check_now()

    # ---- checking (exactly one timer is ever scheduled) ----------------

    def check_now(self):
        if self._check_job is not None:
            self.root.after_cancel(self._check_job)
            self._check_job = None
        self._check()

    def _check(self):
        self._check_job = None
        if self._countdown_job is not None:
            return

        error = None
        downloads, entries = [], 0
        if not self.folders:
            error = "Choose Steam's download folder to start."
        else:
            try:
                downloads, entries = scan(self.folders)
            except OSError as exc:
                error = "Can't read the download folder: %s" % (exc.strerror or exc)

        self.checked_label.config(text="Checked " + time.strftime("%H:%M:%S"))
        self._show_downloads(downloads, entries, error)

        if error:
            self.empty_streak = 0
            self._set_status("error", "Folder problem", error)
        elif entries:
            self.seen_download = True
            self.empty_streak = 0
            if self.armed:
                self._set_status("watching", "Shutdown armed",
                                 "The computer will shut down when these downloads finish.")
            else:
                self._set_status("off", "Auto shutdown is off",
                                 "Turn it on to shut down when downloads finish.")
        elif not self.armed:
            self.empty_streak = 0
            self._set_status("off", "Auto shutdown is off", "Nothing is downloading right now.")
        elif not self.seen_download:
            self._set_status("waiting", "Waiting for a download",
                             "Nothing is downloading yet. Start or resume a download in Steam.")
        else:
            self.empty_streak += 1
            if self.empty_streak >= EMPTY_CHECKS_REQUIRED:
                self.start_countdown()
                return
            self._set_status("confirming", "Downloads look finished",
                             "Making sure the queue is done (%d/%d)…"
                             % (self.empty_streak, EMPTY_CHECKS_REQUIRED))

        self._check_job = self.root.after(CHECK_INTERVAL_MS, self._check)

    def _show_downloads(self, downloads, entries, error):
        if error:
            text = "—"
        elif not entries:
            text = "Nothing downloading"
        elif not downloads:
            text = "Steam is downloading (%d item%s in the folder)" % (entries, "" if entries == 1 else "s")
        else:
            shown = downloads[:MAX_LISTED_DOWNLOADS]
            lines = ["•  " + name for name in shown]
            if len(downloads) > len(shown):
                lines.append("   + %d more" % (len(downloads) - len(shown)))
            text = "\n".join(lines)
        self.downloads_list.config(text=text, fg=TEXT if entries else MUTED)

    def _set_status(self, state, title, detail):
        self.dot.itemconfig(self.dot_item, fill=STATUS_COLORS[state])
        self.status_title.config(text=title)
        self.status_detail.config(text=detail)
        if state == "countdown":
            self.main_button.config(text="Cancel shutdown")
            self.main_button.set_colors(DANGER, DANGER_HOVER)
            self.main_button.set_enabled(True)
        elif self.armed:
            self.main_button.config(text="Turn off auto shutdown")
            self.main_button.set_colors(BUTTON, BUTTON_HOVER)
            self.main_button.set_enabled(True)
        else:
            self.main_button.config(text="Shut down when downloads finish")
            self.main_button.set_colors(PRIMARY, PRIMARY_HOVER)
            self.main_button.set_enabled(bool(self.folders))

    # ---- countdown ------------------------------------------------------

    def start_countdown(self):
        self.seconds_left = COUNTDOWN_SECONDS
        self._set_status("countdown", "Downloads finished",
                         "The computer will shut down. Cancel if you're still using it.")
        self.countdown_label.pack(pady=(8, 0))
        self._bring_to_front()
        self._tick()

    def _tick(self):
        if self.seconds_left <= 0:
            self._countdown_job = None
            self.countdown_label.config(text="Shutting down…")
            self.root.update_idletasks()
            error = shut_down_computer()
            if error:
                self.countdown_label.pack_forget()
                self.armed = False
                self._set_status("error", "Couldn't shut down", error)
                self._check_job = self.root.after(CHECK_INTERVAL_MS, self._check)
            return
        self.countdown_label.config(text="%d s" % self.seconds_left)
        self.seconds_left -= 1
        self._countdown_job = self.root.after(1000, self._tick)

    def cancel_countdown(self):
        if self._countdown_job is not None:
            self.root.after_cancel(self._countdown_job)
            self._countdown_job = None
        self.countdown_label.pack_forget()
        self.armed = False
        self.empty_streak = 0
        self.check_now()

    def _bring_to_front(self):
        root = self.root
        root.deiconify()
        root.lift()
        root.attributes("-topmost", True)
        root.after(1500, lambda: root.attributes("-topmost", False))
        root.bell()


def main():
    if IS_WINDOWS:
        try:  # sharp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
