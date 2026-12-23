import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, colorchooser
from pathlib import Path
from datetime import datetime
from html import escape
import json
import os
import re
import shutil
import uuid
import zipfile
import webbrowser


# ==========================================
# BISCUIT HOUSE 8.2 - IN-APP VIDEO PLAYER
# ==========================================

APP_FOLDER = Path(__file__).resolve().parent

DATA_FILE = APP_FOLDER / "projects.json"
SETTINGS_FILE = APP_FOLDER / "settings.json"

# YOUR BISCUIT HOUSE IMAGE
ICON_FILE = (
    APP_FOLDER
    / "images"
    / "e6b41c26-61fe-4733-8acc-1c7389b44afb.png"
)

IMAGE_DIR = APP_FOLDER / "images"
VIDEO_DIR = APP_FOLDER / "videos"
AUDIO_DIR = APP_FOLDER / "audio"
BACKUP_DIR = APP_FOLDER / "backups"
REVISION_DIR = APP_FOLDER / "revisions"
EXPORT_DIR = APP_FOLDER / "exports"
TEMPLATE_DIR = APP_FOLDER / "templates"
RECOVERY_DIR = APP_FOLDER / "recovery"

for folder in [
    IMAGE_DIR,
    VIDEO_DIR,
    AUDIO_DIR,
    BACKUP_DIR,
    REVISION_DIR,
    EXPORT_DIR,
    TEMPLATE_DIR,
    RECOVERY_DIR
]:
    folder.mkdir(parents=True, exist_ok=True)


IMAGE_MARKER = re.compile(r"\[\[IMAGE:([^\]]+)\]\]")
VIDEO_MARKER = re.compile(r"\[\[VIDEO:([^\]]+)\]\]")
AUDIO_MARKER = re.compile(r"\[\[AUDIO:([^\]]+)\]\]")

def find_media_file(folder, name):
    """Find a media file in the app folder or the user Downloads folder."""
    name = os.path.basename(str(name))
    candidates = [Path(folder) / name, Path.home() / "Downloads" / name]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None



DEFAULT_SETTINGS = {
    "theme": "dark",
    "profile": "Default",
    "profiles": ["Default"],
    "autosave_seconds": 3
}


TEMPLATES = {
    "Blank Blog": "",
    "Story": "Chapter 1\n\nStart your story here...",
    "Journal": "Date:\n\nToday's thoughts:\n\nWhat I learned:\n\nTomorrow's goals:",
    "Article": "Introduction\n\nMain Point 1\n\nMain Point 2\n\nConclusion",
    "School Report": "Title:\n\nIntroduction:\n\nMain Content:\n\nConclusion:\n\nReferences:",
    "Book Review": "Book Title:\nAuthor:\n\nSummary:\n\nFavourite Part:\n\nMy Opinion:\n\nRating:"
}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def now_text():
    return datetime.now().strftime("%d %b %Y, %I:%M %p")


def safe_filename(name):
    name = re.sub(r'[<>:"/\\|?*]+', "_", name)
    return name.strip(" .")[:70] or "project"


def word_count(text):
    return len(re.findall(r"\b[\w'-]+\b", text))


def read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")

    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    os.replace(temporary, path)


# ==========================================
# LOAD DATA
# ==========================================

saved_data = read_json(
    DATA_FILE,
    {"projects": [], "trash": []}
)

if isinstance(saved_data, list):
    projects = saved_data
    trash = []
else:
    projects = saved_data.get("projects", [])
    trash = saved_data.get("trash", [])

settings = read_json(
    SETTINGS_FILE,
    DEFAULT_SETTINGS.copy()
)

for key, value in DEFAULT_SETTINGS.items():
    settings.setdefault(key, value)

if "Default" not in settings["profiles"]:
    settings["profiles"].append("Default")

for project in projects + trash:
    project.setdefault("id", str(uuid.uuid4()))
    project.setdefault("title", "Untitled Blog")
    project.setdefault("content", "")
    project.setdefault("category", "General")
    project.setdefault("created", now_text())
    project.setdefault("last_edited", now_text())
    project.setdefault("images", [])
    project.setdefault("videos", [])
    project.setdefault("formatting", [])
    project.setdefault("tags", [])
    project.setdefault("word_goal", 500)
    project.setdefault("revisions", [])
    project.setdefault("favourite", False)
    project.setdefault("owner", "Default")
    project.setdefault("status", "Draft")


def save_data():
    write_json(DATA_FILE, {
        "projects": projects,
        "trash": trash
    })


def save_settings():
    write_json(SETTINGS_FILE, settings)


def find_project(project_id):
    for project in projects:
        if project["id"] == project_id:
            return project

    return None


# ==========================================
# MAIN APPLICATION
# ==========================================

class BlogApp:

    def __init__(self, root):

        self.root = root

        self.root.title("Biscuit House")
        self.root.geometry("1250x790")
        self.root.minsize(900, 600)

        # ==================================
        # APPLICATION ICON
        # ==================================

        self.app_icon = None
        self.header_icon = None

        if ICON_FILE.exists():

            try:

                self.app_icon = tk.PhotoImage(
                    file=str(ICON_FILE)
                )

                # Windows title-bar icon
                self.root.iconphoto(
                    True,
                    self.app_icon
                )

                # Smaller dashboard logo
                scale = max(
                    1,
                    round(
                        max(
                            self.app_icon.width(),
                            self.app_icon.height()
                        ) / 48
                    )
                )

                self.header_icon = self.app_icon.subsample(
                    scale,
                    scale
                )

            except tk.TclError as error:

                self.app_icon = None
                self.header_icon = None

                messagebox.showwarning(
                    "Icon Error",
                    "Could not load the Biscuit House image:\n"
                    + str(error)
                )

        else:

            messagebox.showwarning(
                "Icon Missing",
                "Biscuit House image was not found:\n"
                + str(ICON_FILE)
            )

        # ==================================
        # SETTINGS
        # ==================================
        self.profile = settings.get("profile", "Default")

        # Load the selected theme
        self.dark_mode = settings.get("theme", "light") == "light"

        # Get the colours for the selected theme
        self.current_colors = self.colors()

        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="All Projects")
        self.sort_var = tk.StringVar(value="Recently Edited")

        self.setup_style()
        self.dashboard()
        self.refresh_projects()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

    # ======================================
    # THEME
    # ======================================

    def colors(self):

        if self.dark_mode:

            return {
                "bg": "#151923",
                "panel": "#202737",
                "card": "#293449",
                "text": "#F3F5F9",
                "muted": "#AAB4C5",
                "accent": "#6688FF",
                "entry": "#101722",
                "danger": "#B91C1C",
                "green": "#0F766E"
            }

        return {
            "bg": "#F1F4F9",
            "panel": "#FFFFFF",
            "card": "#E3EAF5",
            "text": "#1D2738",
            "muted": "#64748B",
            "accent": "#4169E1",
            "entry": "#FFFFFF",
            "danger": "#B91C1C",
            "green": "#0F766E"
        }

    def setup_style(self):

        c = self.colors()

        self.root.configure(bg=c["bg"])

        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background=c["panel"],
            foreground=c["text"],
            fieldbackground=c["panel"],
            rowheight=34,
            font=("Arial", 10)
        )

        style.configure(
            "Treeview.Heading",
            background=c["card"],
            foreground=c["text"],
            font=("Arial", 10, "bold")
        )

        style.map(
            "Treeview",
            background=[("selected", c["accent"])],
            foreground=[("selected", "white")]
        )

        style.configure(
            "TCombobox",
            fieldbackground=c["entry"],
            background=c["card"],
            foreground=c["text"]
        )

    def make_button(self, parent, text, command, color=None):

        c = self.colors()

        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=color or c["accent"],
            fg="white",
            activebackground=color or c["accent"],
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            cursor="hand2",
            font=("Arial", 9, "bold")
        )

    # ======================================
    # DASHBOARD
    # ======================================

    def dashboard(self):

        for widget in self.root.winfo_children():
            widget.destroy()

        c = self.colors()

        self.root.configure(bg=c["bg"])

        header = tk.Frame(
            self.root,
            bg=c["panel"],
            padx=22,
            pady=15
        )

        header.pack(fill="x")

        # SHOW THE BISCUIT HOUSE IMAGE

        if self.header_icon:

            tk.Label(
                header,
                image=self.header_icon,
                bg=c["panel"]
            ).pack(side="left", padx=(0, 8))

        else:

            tk.Label(
                header,
                text="🍪",
                bg=c["panel"],
                fg=c["text"],
                font=("Arial", 25)
            ).pack(side="left", padx=(0, 8))

        tk.Label(
            header,
            text="Biscuit House",
            bg=c["panel"],
            fg=c["text"],
            font=("Arial", 23, "bold")
        ).pack(side="left")

        self.make_button(
            header,
            "Settings",
            self.open_settings,
            "#475569"
        ).pack(side="right")

        self.make_button(
            header,
            "Theme",
            self.toggle_theme,
            "#475569"
        ).pack(side="right", padx=5)

        # INTRODUCTION

        intro = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=24,
            pady=17
        )

        intro.pack(fill="x")

        tk.Label(
            intro,
            text="Your creative workspace",
            bg=c["bg"],
            fg=c["text"],
            font=("Arial", 21, "bold")
        ).pack(anchor="w")

        tk.Label(
            intro,
            text=f"Welcome, {self.profile}! Write, organise and manage your projects.",
            bg=c["bg"],
            fg=c["muted"]
        ).pack(anchor="w", pady=5)

        # STATISTICS

        stats = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=20
        )

        stats.pack(fill="x", pady=(0, 14))

        owned = [
            p for p in projects
            if p.get("owner", "Default") == self.profile
        ]

        total_words = sum(
            word_count(p.get("content", ""))
            for p in owned
        )

        favourites = sum(
            1 for p in owned if p.get("favourite")
        )

        values = [
            ("PROJECTS", len(owned)),
            ("TOTAL WORDS", total_words),
            ("FAVOURITES", favourites),
            ("IN TRASH", len([
                p for p in trash
                if p.get("owner", "Default") == self.profile
            ]))
        ]

        for title, value in values:

            card = tk.Frame(
                stats,
                bg=c["card"],
                padx=18,
                pady=12
            )

            card.pack(
                side="left",
                fill="x",
                expand=True,
                padx=5
            )

            tk.Label(
                card,
                text=title,
                bg=c["card"],
                fg=c["muted"],
                font=("Arial", 9, "bold")
            ).pack(anchor="w")

            tk.Label(
                card,
                text=str(value),
                bg=c["card"],
                fg=c["text"],
                font=("Arial", 20, "bold")
            ).pack(anchor="w")

        # MAIN BUTTONS

        toolbar = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=24
        )

        toolbar.pack(fill="x", pady=7)

        self.make_button(
            toolbar,
            "+ New Project",
            self.create_project
        ).pack(side="left")

        self.make_button(
            toolbar,
            "Import ZIP",
            self.import_zip,
            c["green"]
        ).pack(side="left", padx=5)

        self.make_button(
            toolbar,
            "Full Backup",
            self.create_backup,
            "#64748B"
        ).pack(side="left")

        self.make_button(
            toolbar,
            "Trash",
            self.open_trash,
            "#B45309"
        ).pack(side="left", padx=5)

        # SEARCH AND FILTERS

        filters = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=24
        )

        filters.pack(fill="x", pady=12)

        tk.Label(
            filters,
            text="Search projects:",
            bg=c["bg"],
            fg=c["text"]
        ).pack(side="left")

        search = tk.Entry(
            filters,
            textvariable=self.search_var,
            width=28,
            bg=c["entry"],
            fg=c["text"],
            insertbackground=c["text"],
            relief="flat"
        )

        search.pack(side="left", padx=7, ipady=7)

        search.bind(
            "<KeyRelease>",
            lambda event: self.refresh_projects()
        )

        self.filter_box = ttk.Combobox(
            filters,
            textvariable=self.filter_var,
            values=[
                "All Projects",
                "Favourites",
                "Draft",
                "Published"
            ],
            state="readonly",
            width=15
        )

        self.filter_box.pack(side="left", padx=5)

        self.filter_box.bind(
            "<<ComboboxSelected>>",
            lambda event: self.refresh_projects()
        )

        self.sort_box = ttk.Combobox(
            filters,
            textvariable=self.sort_var,
            values=[
                "Recently Edited",
                "Title A-Z",
                "Title Z-A",
                "Most Words",
                "Oldest First"
            ],
            state="readonly",
            width=18
        )

        self.sort_box.pack(side="left", padx=5)

        self.sort_box.bind(
            "<<ComboboxSelected>>",
            lambda event: self.refresh_projects()
        )

        # PROJECT TABLE

        table_frame = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=24
        )

        table_frame.pack(
            fill="both",
            expand=True
        )

        columns = (
            "title",
            "category",
            "words",
            "status",
            "edited",
            "favourite"
        )

        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        headings = {
            "title": "PROJECT",
            "category": "CATEGORY",
            "words": "WORDS",
            "status": "STATUS",
            "edited": "LAST EDITED",
            "favourite": "★"
        }

        for key, value in headings.items():
            self.table.heading(key, text=value)

        self.table.column("title", width=280)
        self.table.column("category", width=140)
        self.table.column("words", width=85, anchor="center")
        self.table.column("status", width=100, anchor="center")
        self.table.column("edited", width=190)
        self.table.column("favourite", width=55, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.table.yview
        )

        self.table.configure(
            yscrollcommand=scrollbar.set
        )

        self.table.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.table.bind(
            "<Double-1>",
            lambda event: self.open_selected()
        )

        # BOTTOM BUTTONS

        actions = tk.Frame(
            self.root,
            bg=c["bg"],
            padx=20,
            pady=12
        )

        actions.pack(fill="x")

        buttons = [
            ("Open", self.open_selected, None),
            ("Favourite", self.toggle_favourite, "#B45309"),
            ("Rename", self.rename_selected, "#475569"),
            ("Duplicate", self.duplicate_selected, "#475569"),
            ("Export ZIP", self.export_selected_zip, c["green"]),
            ("Delete", self.delete_selected, c["danger"])
        ]

        for label, command, color in buttons:

            self.make_button(
                actions,
                label,
                command,
                color
            ).pack(side="left", padx=3)

        self.status = tk.Label(
            self.root,
            text="Ready",
            bg=c["panel"],
            fg=c["muted"],
            anchor="w",
            padx=16,
            pady=7
        )

        self.status.pack(
            fill="x",
            side="bottom"
        )

    # ======================================
    # REFRESH PROJECTS
    # ======================================

    def refresh_projects(self):

        if not hasattr(self, "table"):
            return

        for item in self.table.get_children():
            self.table.delete(item)

        visible = [
            p for p in projects
            if p.get("owner", "Default") == self.profile
        ]

        filter_value = self.filter_var.get()

        if filter_value == "Favourites":
            visible = [
                p for p in visible if p.get("favourite")
            ]

        elif filter_value in ("Draft", "Published"):
            visible = [
                p for p in visible
                if p.get("status", "Draft") == filter_value
            ]

        sort_value = self.sort_var.get()

        if sort_value == "Title A-Z":
            visible.sort(
                key=lambda p: p.get("title", "").lower()
            )

        elif sort_value == "Title Z-A":
            visible.sort(
                key=lambda p: p.get("title", "").lower(),
                reverse=True
            )

        elif sort_value == "Most Words":
            visible.sort(
                key=lambda p: word_count(p.get("content", "")),
                reverse=True
            )

        elif sort_value == "Oldest First":
            visible.sort(
                key=lambda p: p.get("created", "")
            )

        else:
            visible.sort(
                key=lambda p: p.get("last_edited", ""),
                reverse=True
            )

        search = self.search_var.get().lower().strip()
        shown = 0

        for project in visible:

            searchable = " ".join([
                project.get("title", ""),
                project.get("category", ""),
                project.get("content", ""),
                " ".join(project.get("tags", []))
            ]).lower()

            if search and search not in searchable:
                continue

            self.table.insert(
                "",
                "end",
                iid=project["id"],
                values=(
                    project["title"],
                    project.get("category", "General"),
                    word_count(project.get("content", "")),
                    project.get("status", "Draft"),
                    project.get("last_edited", ""),
                    "★" if project.get("favourite") else ""
                )
            )

            shown += 1

        self.status.config(
            text=f"{shown} project(s) • Profile: {self.profile}"
        )

    def selected_project(self):

        selected = self.table.selection()

        if not selected:

            messagebox.showinfo(
                "Select a Project",
                "Please select a project first."
            )

            return None

        return find_project(selected[0])

    # ======================================
    # CREATE PROJECT
    # ======================================

    def create_project(self):

        win = tk.Toplevel(self.root)
        win.title("Create Project")
        win.geometry("420x360")
        win.configure(bg=self.colors()["bg"])
        win.transient(self.root)
        win.grab_set()

        c = self.colors()

        tk.Label(
            win,
            text="Create a New Project",
            bg=c["bg"],
            fg=c["text"],
            font=("Arial", 17, "bold")
        ).pack(pady=15)

        tk.Label(
            win,
            text="Project title",
            bg=c["bg"],
            fg=c["text"]
        ).pack()

        title_entry = tk.Entry(win, width=35)
        title_entry.pack(pady=6, ipady=5)

        tk.Label(
            win,
            text="Category",
            bg=c["bg"],
            fg=c["text"]
        ).pack()

        category_entry = tk.Entry(win, width=35)
        category_entry.insert(0, "General")
        category_entry.pack(pady=6, ipady=5)

        tk.Label(
            win,
            text="Choose a template",
            bg=c["bg"],
            fg=c["text"]
        ).pack()

        template_var = tk.StringVar(value="Blank Blog")

        template_box = ttk.Combobox(
            win,
            textvariable=template_var,
            values=list(TEMPLATES.keys()),
            state="readonly",
            width=30
        )

        template_box.pack(pady=6)

        def create():

            title = title_entry.get().strip()

            if not title:

                messagebox.showwarning(
                    "Missing Title",
                    "Enter a project title."
                )

                return

            project = {
                "id": str(uuid.uuid4()),
                "title": title,
                "content": TEMPLATES[template_var.get()],
                "category": category_entry.get().strip() or "General",
                "created": now_text(),
                "last_edited": now_text(),
                "images": [],
                "videos": [],
                "formatting": [],
                "tags": [],
                "word_goal": 500,
                "revisions": [],
                "favourite": False,
                "owner": self.profile,
                "status": "Draft"
            }

            projects.append(project)

            save_data()
            self.refresh_projects()

            win.destroy()
            self.open_editor(project)

        self.make_button(
            win,
            "Create Project",
            create
        ).pack(pady=15)

        title_entry.focus_set()

    def open_selected(self):

        project = self.selected_project()

        if project:
            self.open_editor(project)

    def open_editor(self, project):
        EditorWindow(self, project)

    def rename_selected(self):

        project = self.selected_project()

        if not project:
            return

        title = simpledialog.askstring(
            "Rename Project",
            "Enter the new title:",
            initialvalue=project["title"],
            parent=self.root
        )

        if title and title.strip():

            project["title"] = title.strip()
            project["last_edited"] = now_text()

            save_data()
            self.refresh_projects()

    def duplicate_selected(self):

        project = self.selected_project()

        if not project:
            return

        duplicate = json.loads(json.dumps(project))

        duplicate["id"] = str(uuid.uuid4())
        duplicate["title"] += " (Copy)"
        duplicate["created"] = now_text()
        duplicate["last_edited"] = now_text()
        duplicate["revisions"] = []
        duplicate["owner"] = self.profile

        projects.append(duplicate)

        save_data()
        self.refresh_projects()

        messagebox.showinfo(
            "Duplicated",
            "Project duplicated successfully."
        )

    def toggle_favourite(self):

        project = self.selected_project()

        if not project:
            return

        project["favourite"] = not project.get("favourite", False)

        save_data()
        self.refresh_projects()

    def delete_selected(self):

        project = self.selected_project()

        if not project:
            return

        if messagebox.askyesno(
            "Move to Trash",
            f"Move '{project['title']}' to Trash?"
        ):

            projects.remove(project)

            project["deleted_at"] = now_text()

            trash.append(project)

            save_data()
            self.refresh_projects()

    # ======================================
    # TRASH
    # ======================================

    def open_trash(self):

        win = tk.Toplevel(self.root)
        win.title("Project Trash")
        win.geometry("700x450")

        c = self.colors()
        win.configure(bg=c["bg"])

        tk.Label(
            win,
            text="Recently Deleted Projects",
            bg=c["bg"],
            fg=c["text"],
            font=("Arial", 18, "bold")
        ).pack(pady=15)

        listing = tk.Listbox(
            win,
            height=14,
            font=("Arial", 10)
        )

        listing.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=8
        )

        def refresh():

            listing.delete(0, "end")

            for project in trash:

                if project.get("owner", "Default") == self.profile:

                    listing.insert(
                        "end",
                        project["title"] + " | " +
                        project.get("deleted_at", "Unknown")
                    )

        refresh()

        def selected_trash():

            selection = listing.curselection()

            if not selection:

                messagebox.showinfo(
                    "Select",
                    "Select a project first."
                )

                return None

            owned = [
                p for p in trash
                if p.get("owner", "Default") == self.profile
            ]

            return owned[selection[0]]

        def restore():

            project = selected_trash()

            if not project:
                return

            trash.remove(project)

            project.pop("deleted_at", None)

            projects.append(project)

            save_data()
            refresh()
            self.refresh_projects()

            messagebox.showinfo(
                "Restored",
                "Your project has been restored."
            )

        def delete_forever():

            project = selected_trash()

            if not project:
                return

            if messagebox.askyesno(
                "Delete Permanently",
                "This project cannot be recovered. Continue?"
            ):

                trash.remove(project)

                save_data()
                refresh()

        buttons = tk.Frame(win, bg=c["bg"])
        buttons.pack(pady=10)

        self.make_button(
            buttons,
            "Restore",
            restore,
            c["green"]
        ).pack(side="left", padx=5)

        self.make_button(
            buttons,
            "Delete Forever",
            delete_forever,
            c["danger"]
        ).pack(side="left", padx=5)

    # ======================================
    # READING MODE
    # ======================================

    def read_selected(self):

        project = self.selected_project()

        if not project:
            return

        win = tk.Toplevel(self.root)
        win.title("Reading Mode - " + project["title"])
        win.geometry("850x700")
        win.configure(bg="#FFFFFF")

        if getattr(self, "app_icon", None):
            try:
                win.iconphoto(True, self.app_icon)
            except tk.TclError:
                pass

        tk.Label(
            win,
            text=project["title"],
            bg="#FFFFFF",
            fg="#243B63",
            font=("Georgia", 24, "bold"),
            wraplength=760
        ).pack(pady=(30, 12))

        reader = tk.Text(
            win,
            wrap="word",
            font=("Georgia", 13),
            bg="#FFFFFF",
            fg="#263244",
            padx=45,
            pady=25,
            relief="flat",
            spacing1=5,
            spacing3=7
        )
        reader.pack(fill="both", expand=True, padx=20, pady=10)

        content = project.get("content", "")
        media_pattern = re.compile(
            r"\[\[(IMAGE|VIDEO|AUDIO):([^\]]+)\]\]"
        )

        image_references = []
        media_players = []

        # Reuse the VLC setup already used by the editor's Preview/Media tools.
        vlc_helper = EditorWindow.__new__(EditorWindow)
        vlc_helper.vlc_dll_handles = []

        def create_player(media_path):
            instance = vlc_helper._create_vlc_instance()
            player = instance.media_player_new()
            player.set_media(instance.media_new(str(Path(media_path).resolve())))
            record = {"instance": instance, "player": player}
            media_players.append(record)
            return record

        def insert_video(video_path, media_name):
            holder = tk.Frame(
                reader,
                bg="#F1F5F9",
                padx=8,
                pady=8,
                highlightthickness=1,
                highlightbackground="#CBD5E1"
            )
            tk.Label(
                holder,
                text=f"VIDEO • {media_name}",
                bg="#F1F5F9",
                fg="#263244",
                anchor="w",
                font=("Arial", 9, "bold")
            ).pack(fill="x", pady=(0, 5))

            video_area = tk.Frame(holder, bg="black", height=270)
            video_area.pack(fill="x", expand=True)
            video_area.pack_propagate(False)

            controls = tk.Frame(holder, bg="#F1F5F9")
            controls.pack(fill="x", pady=(6, 0))

            try:
                record = create_player(video_path)

                def play_video(item=record, area=video_area):
                    try:
                        win.update_idletasks()
                        item["player"].set_hwnd(area.winfo_id())
                        item["player"].play()
                    except Exception as error:
                        messagebox.showerror(
                            "Video Playback Error", str(error), parent=win
                        )

                tk.Button(
                    controls, text="▶ Play", command=play_video,
                    bg="#2563EB", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=(0, 5))
                tk.Button(
                    controls, text="Ⅱ Pause",
                    command=record["player"].pause,
                    bg="#475569", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=5)
                tk.Button(
                    controls, text="■ Stop",
                    command=record["player"].stop,
                    bg="#475569", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=5)

            except Exception as error:
                tk.Label(
                    holder,
                    text="The video file is available, but the in-app player "
                         "could not start. Check that VLC Media Player is installed.\\n"
                         + str(error),
                    bg="#F1F5F9",
                    fg="#263244",
                    justify="left",
                    wraplength=650,
                    padx=10,
                    pady=8
                ).pack(fill="x")

            reader.window_create("end-1c", window=holder, align="center", stretch=True)
            reader.insert("end-1c", "\n\n")

        def insert_audio(audio_path, media_name):
            holder = tk.Frame(
                reader,
                bg="#F1F5F9",
                padx=10,
                pady=8,
                highlightthickness=1,
                highlightbackground="#CBD5E1"
            )
            tk.Label(
                holder,
                text=f"MP3 AUDIO • {media_name}",
                bg="#F1F5F9",
                fg="#263244",
                anchor="w",
                font=("Arial", 9, "bold")
            ).pack(fill="x", pady=(0, 5))

            controls = tk.Frame(holder, bg="#F1F5F9")
            controls.pack(fill="x")

            try:
                record = create_player(audio_path)
                tk.Button(
                    controls, text="▶ Play",
                    command=record["player"].play,
                    bg="#2563EB", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=(0, 5))
                tk.Button(
                    controls, text="Ⅱ Pause",
                    command=record["player"].pause,
                    bg="#475569", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=5)
                tk.Button(
                    controls, text="■ Stop",
                    command=record["player"].stop,
                    bg="#475569", fg="white", relief="flat",
                    padx=12, pady=5
                ).pack(side="left", padx=5)
            except Exception as error:
                tk.Label(
                    holder,
                    text="The MP3 player could not start. Check that VLC is installed.\\n"
                         + str(error),
                    bg="#F1F5F9",
                    fg="#263244",
                    wraplength=650
                ).pack(fill="x")

            reader.window_create("end-1c", window=holder, align="center", stretch=True)
            reader.insert("end-1c", "\n\n")

        last_position = 0

        for match in media_pattern.finditer(content):
            reader.insert("end-1c", content[last_position:match.start()])

            media_type = match.group(1)
            media_name = os.path.basename(match.group(2))

            if media_type == "IMAGE":
                image_path = find_media_file(IMAGE_DIR, media_name)

                if image_path and image_path.exists():
                    try:
                        try:
                            photo = tk.PhotoImage(file=str(image_path))
                            width, height = photo.width(), photo.height()
                            if width > 680 or height > 520:
                                factor = max(
                                    (width + 679) // 680,
                                    (height + 519) // 520
                                )
                                photo = photo.subsample(factor, factor)
                        except tk.TclError:
                            from PIL import Image, ImageTk
                            with Image.open(image_path) as source_image:
                                source_image = source_image.convert("RGBA")
                                source_image.thumbnail((680, 520))
                                photo = ImageTk.PhotoImage(source_image)

                        image_references.append(photo)
                        reader.image_create("end-1c", image=photo, align="center")
                        reader.insert("end-1c", "\n")
                    except Exception as error:
                        reader.insert(
                            "end",
                            f"[Image preview unavailable: {media_name} - {error}]"
                        )
                else:
                    reader.insert("end", f"[Image file not found: {media_name}]")

            elif media_type == "VIDEO":
                video_path = find_media_file(VIDEO_DIR, media_name)
                if video_path:
                    insert_video(video_path, media_name)
                else:
                    reader.insert("end", f"[Video file not found: {media_name}]")

            else:
                audio_path = find_media_file(AUDIO_DIR, media_name)
                if audio_path:
                    insert_audio(audio_path, media_name)
                else:
                    reader.insert("end", f"[Audio file not found: {media_name}]")

            last_position = match.end()

        reader.insert("end-1c", content[last_position:])

        def close_reader():
            for record in media_players:
                try:
                    record["player"].stop()
                    record["player"].release()
                except Exception:
                    pass
                try:
                    record["instance"].release()
                except Exception:
                    pass
            media_players.clear()
            for handle in getattr(vlc_helper, "vlc_dll_handles", []):
                try:
                    handle.close()
                except Exception:
                    pass
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", close_reader)
        reader.config(state="disabled")

    # ======================================
    # SETTINGS AND PROFILES
    # ======================================

    def open_settings(self):

        win = tk.Toplevel(self.root)
        win.title("Biscuit House Settings")
        win.geometry("480x650")
        win.configure(bg=self.colors()["bg"])
        win.transient(self.root)
        win.grab_set()

        c = self.colors()

        tk.Label(
            win,
            text="Application Settings",
            bg=c["bg"],
            fg=c["text"],
            font=("Arial", 19, "bold")
        ).pack(pady=16)

        tk.Label(
            win,
            text="Current profile",
            bg=c["bg"],
            fg=c["text"]
        ).pack()

        profile_var = tk.StringVar(value=self.profile)

        profile_box = ttk.Combobox(
            win,
            textvariable=profile_var,
            values=settings["profiles"],
            state="readonly",
            width=30
        )
        profile_box.pack(pady=7)

        def update_profile_list(selected=None):

            profile_box["values"] = settings["profiles"]

            if selected in settings["profiles"]:
                profile_var.set(selected)
            else:
                profile_var.set(self.profile)

        def switch_profile():

            selected = profile_var.get()

            if selected not in settings["profiles"]:
                return

            self.profile = selected
            settings["profile"] = selected

            save_settings()

            win.destroy()
            self.dashboard()
            self.refresh_projects()

        self.make_button(
            win,
            "Switch Profile",
            switch_profile
        ).pack(pady=5)

        def create_profile():

            name = simpledialog.askstring(
                "Create Profile",
                "Enter a profile name:",
                parent=win
            )

            if name is None:
                return

            name = name.strip()

            if not name:
                messagebox.showwarning(
                    "Invalid Name",
                    "Profile name cannot be empty.",
                    parent=win
                )
                return

            if any(name.casefold() == item.casefold()
                   for item in settings["profiles"]):
                messagebox.showwarning(
                    "Already Exists",
                    "A profile with that name already exists.",
                    parent=win
                )
                return

            settings["profiles"].append(name)
            save_settings()
            update_profile_list(name)

        self.make_button(
            win,
            "Create Profile",
            create_profile,
            c["green"]
        ).pack(pady=5)

        def rename_profile():

            old_name = profile_var.get()

            if not old_name:
                return

            if old_name == "Default":
                messagebox.showwarning(
                    "Protected Profile",
                    "The Default profile cannot be renamed.",
                    parent=win
                )
                return

            new_name = simpledialog.askstring(
                "Rename Profile",
                f"Enter a new name for '{old_name}':",
                initialvalue=old_name,
                parent=win
            )

            if new_name is None:
                return

            new_name = new_name.strip()

            if not new_name:
                messagebox.showwarning(
                    "Invalid Name",
                    "Profile name cannot be empty.",
                    parent=win
                )
                return

            if any(
                new_name.casefold() == item.casefold()
                and item != old_name
                for item in settings["profiles"]
            ):
                messagebox.showwarning(
                    "Already Exists",
                    "A profile with that name already exists.",
                    parent=win
                )
                return

            index = settings["profiles"].index(old_name)
            settings["profiles"][index] = new_name

            for project in projects + trash:
                if project.get("owner", "Default") == old_name:
                    project["owner"] = new_name

            if self.profile == old_name:
                self.profile = new_name
                settings["profile"] = new_name

            save_data()
            save_settings()
            update_profile_list(new_name)

            messagebox.showinfo(
                "Profile Renamed",
                "The profile and its projects have been renamed.",
                parent=win
            )

        self.make_button(
            win,
            "Rename Profile",
            rename_profile,
            "#475569"
        ).pack(pady=5)

        def delete_profile():

            name = profile_var.get()

            if not name:
                return

            if name == "Default":
                messagebox.showwarning(
                    "Protected Profile",
                    "The Default profile cannot be deleted.",
                    parent=win
                )
                return

            owned_count = sum(
                1 for project in projects + trash
                if project.get("owner", "Default") == name
            )

            confirmed = messagebox.askyesno(
                "Delete Profile",
                f"Delete profile '{name}'?\\n\\n"
                f"{owned_count} project(s) will be moved to Default. "
                "Their content will not be deleted.",
                parent=win
            )

            if not confirmed:
                return

            for project in projects + trash:
                if project.get("owner", "Default") == name:
                    project["owner"] = "Default"

            settings["profiles"].remove(name)

            if self.profile == name:
                self.profile = "Default"
                settings["profile"] = "Default"

            save_data()
            save_settings()
            update_profile_list(self.profile)

            messagebox.showinfo(
                "Profile Deleted",
                "The profile was deleted. Its projects were moved to Default.",
                parent=win
            )

        self.make_button(
            win,
            "Delete Profile",
            delete_profile,
            "#B91C1C"
        ).pack(pady=5)

        tk.Label(
            win,
            text="Autosave interval (seconds)",
            bg=c["bg"],
            fg=c["text"]
        ).pack(pady=(15, 3))

        autosave_var = tk.StringVar(
            value=str(settings.get("autosave_seconds", 3))
        )

        autosave_entry = tk.Entry(
            win,
            textvariable=autosave_var,
            width=10,
            justify="center"
        )
        autosave_entry.pack(pady=5)

        def save_autosave():

            try:
                value = int(autosave_var.get())

                if value < 1 or value > 60:
                    raise ValueError

                settings["autosave_seconds"] = value
                save_settings()

                messagebox.showinfo(
                    "Saved",
                    "Autosave setting updated.",
                    parent=win
                )

            except ValueError:
                messagebox.showerror(
                    "Invalid Value",
                    "Enter a number between 1 and 60.",
                    parent=win
                )

        self.make_button(
            win,
            "Save Autosave Setting",
            save_autosave,
            "#475569"
        ).pack(pady=8)

        tk.Label(
            win,
            text="Profiles and projects are stored locally on this computer.",
            bg=c["bg"],
            fg=c["muted"],
            wraplength=400
        ).pack(pady=12)

    def toggle_theme(self):

        self.dark_mode = not self.dark_mode

        settings["theme"] = (
            "dark" if self.dark_mode else "light"
        )

        save_settings()

        self.setup_style()
        self.dashboard()
        self.refresh_projects()

    # ======================================
    # FULL BACKUP
    # ======================================

    def create_backup(self):

        save_data()
        save_settings()

        filename = (
            "BiscuitHouse_Backup_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".zip"
        )

        destination = BACKUP_DIR / filename

        try:

            with zipfile.ZipFile(
                destination,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                for path in [DATA_FILE, SETTINGS_FILE]:

                    if path.exists():
                        archive.write(path, path.name)

                for folder in [
                    IMAGE_DIR,
                    VIDEO_DIR,
                    REVISION_DIR,
                    TEMPLATE_DIR
                ]:

                    for file in folder.rglob("*"):

                        if file.is_file() and file != destination:

                            archive.write(
                                file,
                                str(file.relative_to(APP_FOLDER))
                            )

            messagebox.showinfo(
                "Backup Complete",
                f"Complete backup created:\n{destination}"
            )

        except Exception as error:

            messagebox.showerror(
                "Backup Error",
                str(error)
            )

    # ======================================
    # PROJECT ZIP EXPORT
    # ======================================

    def export_project_zip(self, project):

        filename = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Project",
            defaultextension=".zip",
            initialfile=safe_filename(project["title"]) + ".zip",
            filetypes=[("ZIP Files", "*.zip")]
        )

        if not filename:
            return

        try:

            with zipfile.ZipFile(
                filename,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                archive.writestr(
                    "project.json",
                    json.dumps(
                        {"project": project},
                        indent=4,
                        ensure_ascii=False
                    )
                )

                for match in IMAGE_MARKER.finditer(
                    project.get("content", "")
                ):

                    name = os.path.basename(match.group(1))
                    image_path = IMAGE_DIR / name

                    if image_path.exists():

                        archive.write(
                            image_path,
                            "images/" + name
                        )

                for match in VIDEO_MARKER.finditer(
                    project.get("content", "")
                ):

                    name = os.path.basename(match.group(1))
                    video_path = VIDEO_DIR / name

                    if video_path.exists():

                        archive.write(
                            video_path,
                            "videos/" + name
                        )

            messagebox.showinfo(
                "Export Complete",
                "Project and its images exported successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Export Error",
                str(error)
            )

    def export_selected_zip(self):

        project = self.selected_project()

        if project:
            self.export_project_zip(project)

    # ======================================
    # ZIP IMPORT
    # ======================================

    def import_zip(self):

        filename = filedialog.askopenfilename(
            title="Import Project",
            filetypes=[("ZIP Files", "*.zip")]
        )

        if not filename:
            return

        try:

            with zipfile.ZipFile(filename, "r") as archive:

                names = archive.namelist()

                if "project.json" not in names:
                    raise ValueError("Project file not found in ZIP.")

                manifest = json.loads(
                    archive.read("project.json").decode("utf-8")
                )

                project = manifest.get("project", {})

                if not project.get("title"):
                    raise ValueError("Invalid project.")

                for member in names:

                    if member.startswith("images/"):
                        destination_folder = IMAGE_DIR
                    elif member.startswith("videos/"):
                        destination_folder = VIDEO_DIR
                    else:
                        continue

                    name = os.path.basename(member)

                    if not name:
                        continue

                    destination = destination_folder / name

                    with archive.open(member) as source:

                        with open(destination, "wb") as target:
                            shutil.copyfileobj(source, target)

                project["id"] = str(uuid.uuid4())
                project["title"] += " (Imported)"
                project["owner"] = self.profile

                project.setdefault("tags", [])
                project.setdefault("formatting", [])
                project.setdefault("revisions", [])
                project.setdefault("word_goal", 500)
                project.setdefault("status", "Draft")

                projects.append(project)

                save_data()
                self.refresh_projects()

            messagebox.showinfo(
                "Import Complete",
                "Project imported successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Import Failed",
                str(error)
            )

    # ======================================
    # CLOSE APPLICATION
    # ======================================

    def close_app(self):

        save_data()
        save_settings()

        self.root.destroy()


# ==========================================
# EDITOR WINDOW
# ==========================================

class EditorWindow:

    def __init__(self, app, project):

        self.app = app
        self.project = project

        self.window = tk.Toplevel(app.root)

        self.window.title(
            project["title"] + " - Biscuit House 8.2"
        )

        if app.app_icon:

            self.window.iconphoto(
                True,
                app.app_icon
            )

        self.window.geometry("1100x760")
        self.window.minsize(750, 500)

        self.c = app.colors()

        self.save_job = None
        self.image_references = []
        self.media_objects = {}
        self.video_players = {}
        self.vlc_dll_handles = []
        self.dirty = False

        self.build()
        self.load_content()

        self.window.protocol(
            "WM_DELETE_WINDOW",
            self.close
        )

    # ======================================
    # EDITOR LAYOUT
    # ======================================

    def build(self):

        c = self.c

        top = tk.Frame(
            self.window,
            bg=c["panel"],
            padx=12,
            pady=10
        )

        top.pack(fill="x")

        self.title_entry = tk.Entry(
            top,
            font=("Arial", 16, "bold"),
            bg=c["entry"],
            fg=c["text"],
            insertbackground=c["text"],
            relief="flat"
        )

        self.title_entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=7
        )

        self.title_entry.insert(
            0,
            self.project["title"]
        )

        self.title_entry.bind(
            "<KeyRelease>",
            self.schedule_save
        )

        self.category_entry = tk.Entry(
            top,
            width=15,
            bg=c["entry"],
            fg=c["text"],
            insertbackground=c["text"],
            relief="flat"
        )

        self.category_entry.pack(
            side="left",
            padx=8,
            ipady=7
        )

        self.category_entry.insert(
            0,
            self.project.get("category", "General")
        )

        self.category_entry.bind(
            "<KeyRelease>",
            self.schedule_save
        )

        # FORMATTING TOOLBAR

        toolbar = tk.Frame(
            self.window,
            bg=c["bg"],
            padx=8,
            pady=8
        )

        toolbar.pack(fill="x")

        buttons = [
            ("B", lambda: self.apply_tag("bold")),
            ("I", lambda: self.apply_tag("italic")),
            ("U", lambda: self.apply_tag("underline")),
            ("Strike", lambda: self.apply_tag("strike")),
            ("Heading", lambda: self.apply_tag("heading")),
            ("Highlight", self.highlight_text),
            ("Text Colour", self.text_colour),
            ("Bullet", self.insert_bullet),
            ("Image", self.insert_image),
            ("Video", self.insert_video),
            ("Play Video", self.choose_and_play_video),
            ("Audio", self.insert_audio),
            ("Save", self.save)
        ]

        for label, command in buttons:

            self.app.make_button(
                toolbar,
                label,
                command,
                "#475569"
            ).pack(side="left", padx=2)

        # SECOND TOOLBAR

        toolbar2 = tk.Frame(
            self.window,
            bg=c["bg"],
            padx=8,
            pady=5
        )

        toolbar2.pack(fill="x")

        buttons2 = [
            ("Word Goal", self.set_goal),
            ("Tags", self.edit_tags),
            ("Save Revision", self.save_revision),
            ("History", self.show_history),
            ("Preview", self.preview),
            ("Export HTML", self.export_html),
            ("Export PDF", self.export_pdf),
            ("Export ZIP", self.export_zip)
        ]

        for label, command in buttons2:

            self.app.make_button(
                toolbar2,
                label,
                command,
                "#475569"
            ).pack(side="left", padx=2)

        # WRITING AREA

        frame = tk.Frame(
            self.window,
            bg=c["bg"],
            padx=12,
            pady=8
        )

        frame.pack(
            fill="both",
            expand=True
        )

        self.text = tk.Text(
            frame,
            wrap="word",
            undo=True,
            font=("Arial", 12),
            padx=18,
            pady=16,
            bg=c["entry"],
            fg=c["text"],
            insertbackground=c["text"],
            relief="flat",
            spacing1=3,
            spacing3=5
        )

        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=self.text.yview
        )

        self.text.configure(
            yscrollcommand=scrollbar.set
        )

        self.text.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.text.bind(
            "<KeyRelease>",
            self.schedule_save
        )

        self.text.bind(
            "<Control-s>",
            lambda event: self.save()
        )

        self.text.bind(
            "<Control-b>",
            lambda event: self.apply_tag("bold")
        )

        self.text.bind(
            "<Control-i>",
            lambda event: self.apply_tag("italic")
        )

        self.text.bind(
            "<Control-u>",
            lambda event: self.apply_tag("underline")
        )

        self.configure_tags()

        self.stats = tk.Label(
            self.window,
            text="",
            bg=c["panel"],
            fg=c["muted"],
            anchor="w",
            padx=15,
            pady=9
        )

        self.stats.pack(fill="x")

    # ======================================
    # FORMATTING
    # ======================================

    def configure_tags(self):

        self.text.tag_configure(
            "bold",
            font=("Arial", 12, "bold")
        )

        self.text.tag_configure(
            "italic",
            font=("Arial", 12, "italic")
        )

        self.text.tag_configure(
            "underline",
            underline=True
        )

        self.text.tag_configure(
            "strike",
            overstrike=True
        )

        self.text.tag_configure(
            "heading",
            font=("Arial", 19, "bold"),
            spacing1=10,
            spacing3=8
        )

        self.text.tag_configure(
            "highlight",
            background="#FDE68A",
            foreground="#111827"
        )

    def apply_tag(self, tag):

        try:

            start = self.text.index("sel.first")
            end = self.text.index("sel.last")

        except tk.TclError:

            messagebox.showinfo(
                "Select Text",
                "Select some text first."
            )

            return

        if tag in self.text.tag_names(start):

            self.text.tag_remove(tag, start, end)

        else:

            self.text.tag_add(tag, start, end)

        self.schedule_save()

    def highlight_text(self):
        self.apply_tag("highlight")

    def text_colour(self):

        selected = colorchooser.askcolor(
            parent=self.window,
            title="Choose Text Colour"
        )

        if not selected or not selected[1]:
            return

        try:

            start = self.text.index("sel.first")
            end = self.text.index("sel.last")

        except tk.TclError:

            messagebox.showinfo(
                "Select Text",
                "Select text first."
            )

            return

        tag = "colour_" + selected[1].replace("#", "")

        self.text.tag_configure(
            tag,
            foreground=selected[1]
        )

        self.text.tag_add(tag, start, end)

        self.schedule_save()

    def insert_bullet(self):

        self.text.insert("insert", "• ")
        self.schedule_save()

    # ======================================
    # SAVE FORMATTING
    # ======================================

    def get_formatting(self):

        result = []

        tag_names = [
            tag for tag in self.text.tag_names()
            if tag in [
                "bold",
                "italic",
                "underline",
                "strike",
                "heading",
                "highlight"
            ] or tag.startswith("colour_")
        ]

        for tag in tag_names:

            ranges = self.text.tag_ranges(tag)

            for i in range(0, len(ranges), 2):

                start = self.text.count(
                    "1.0",
                    ranges[i],
                    "chars"
                )[0]

                end = self.text.count(
                    "1.0",
                    ranges[i + 1],
                    "chars"
                )[0]

                result.append({
                    "tag": tag,
                    "start": start,
                    "end": end
                })

        return result

    def restore_formatting(self):

        for item in self.project.get("formatting", []):

            try:

                tag = item["tag"]
                start = int(item["start"])
                end = int(item["end"])

                if tag.startswith("colour_"):

                    colour = "#" + tag.replace("colour_", "")

                    self.text.tag_configure(
                        tag,
                        foreground=colour
                    )

                self.text.tag_add(
                    tag,
                    f"1.0 + {start} chars",
                    f"1.0 + {end} chars"
                )

            except (KeyError, ValueError, tk.TclError):
                pass

    def load_content(self):

        self.text.delete("1.0", "end")
        self.image_references.clear()
        self.media_objects.clear()
        self.close_video_players()

        content = self.project.get("content", "")
        media_pattern = re.compile(r"\[\[(IMAGE|VIDEO|AUDIO):([^\]]+)\]\]")
        last_position = 0

        for match in media_pattern.finditer(content):
            self.text.insert("end-1c", content[last_position:match.start()])
            media_type = match.group(1)
            name = os.path.basename(match.group(2))

            if media_type == "IMAGE":
                media_path = find_media_file(IMAGE_DIR, name)
                self._insert_image_widget(media_path or (IMAGE_DIR / name), name, "end-1c")
            elif media_type == "VIDEO":
                media_path = find_media_file(VIDEO_DIR, name)
                self._insert_video_widget(media_path or (VIDEO_DIR / name), name, "end-1c")
            else:
                self._insert_audio_widget(find_media_file(AUDIO_DIR, name) or (AUDIO_DIR / name), name, "end-1c")

            last_position = match.end()

        self.text.insert("end-1c", content[last_position:])
        self.restore_formatting()
        self.update_stats()

    def _insert_image_widget(self, image_path, image_name=None, index="insert"):

        image_path = Path(image_path)
        image_name = image_name or image_path.name

        if not image_path.exists():
            self.text.insert(index, f"[Image missing: {image_name}]")
            return

        try:
            try:
                photo = tk.PhotoImage(file=str(image_path))
            except tk.TclError:
                from PIL import Image, ImageTk

                with Image.open(image_path) as source_image:
                    source_image = source_image.convert("RGBA")
                    source_image.thumbnail((680, 520))
                    photo = ImageTk.PhotoImage(source_image)

            self.image_references.append(photo)
            self.media_objects[str(photo)] = ("IMAGE", image_name)
            self.text.image_create(index, image=photo, align="center")
            self.text.insert(f"{index} +1 chars", "\n")

        except Exception as error:
            self.text.insert(index, f"[Image preview unavailable: {image_name}]")
            self.media_objects[f"missing-image-{uuid.uuid4()}"] = ("IMAGE", image_name)
            print("Image display error:", error)

    def _create_vlc_instance(self):

        possible_dirs = []
        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(variable)
            if base:
                possible_dirs.append(Path(base) / "VideoLAN" / "VLC")
                possible_dirs.append(Path(base) / "Programs" / "VideoLAN" / "VLC")

        possible_dirs.extend([
            Path(r"C:\Program Files\VideoLAN\VLC"),
            Path(r"C:\Program Files (x86)\VideoLAN\VLC")
        ])

        vlc_dir = next(
            (folder for folder in possible_dirs
             if (folder / "libvlc.dll").is_file()),
            None
        )

        if vlc_dir is None:
            raise FileNotFoundError(
                "VLC Media Player was not found. Install the 64-bit VLC "
                "desktop application, then restart Biscuit House."
            )

        if hasattr(os, "add_dll_directory"):
            self.vlc_dll_handles.append(os.add_dll_directory(str(vlc_dir)))

        # python-vlc exits the entire program if PYTHON_VLC_LIB_PATH
        # points to a DLL that Windows cannot load. Remove any stale value
        # inherited from Windows/PyCharm and let python-vlc locate libvlc.dll
        # through the Windows DLL search path instead.
        os.environ.pop("PYTHON_VLC_LIB_PATH", None)

        # Keep the VLC installation folder available to Windows so that
        # libvlc.dll can also find its dependent DLL files.
        os.environ["PATH"] = (
            str(vlc_dir) + os.pathsep + os.environ.get("PATH", "")
        )

        # Do not set PYTHON_VLC_MODULE_PATH here: python-vlc can treat it
        # as the DLL search folder on some versions. Tell VLC about plugins
        # using VLC_PLUGIN_PATH instead.
        os.environ.pop("PYTHON_VLC_MODULE_PATH", None)
        plugin_dir = vlc_dir / "plugins"
        if plugin_dir.is_dir():
            os.environ["VLC_PLUGIN_PATH"] = str(plugin_dir)

        import vlc
        instance = vlc.Instance("--no-video-title-show")

        if instance is None:
            raise RuntimeError("VLC could not create a media instance.")

        return instance

    def _insert_video_widget(self, video_path, video_name=None, index="insert"):

        video_path = Path(video_path)
        video_name = video_name or video_path.name

        holder = tk.Frame(
            self.text,
            bg=self.c["panel"],
            padx=8,
            pady=8,
            highlightthickness=1,
            highlightbackground=self.c["muted"]
        )

        tk.Label(
            holder,
            text=f"VIDEO • {video_name}",
            bg=self.c["panel"],
            fg=self.c["text"],
            anchor="w",
            font=("Arial", 9, "bold")
        ).pack(fill="x", pady=(0, 5))

        video_area = tk.Frame(holder, bg="black", height=270)
        video_area.pack(fill="x", expand=True)
        video_area.pack_propagate(False)

        controls = tk.Frame(holder, bg=self.c["panel"])
        controls.pack(fill="x", pady=(6, 0))

        if video_path.exists():
            try:
                instance = self._create_vlc_instance()
                player = instance.media_player_new()
                media = instance.media_new(str(video_path.resolve()))
                player.set_media(media)

                record = {
                    "instance": instance,
                    "player": player,
                    "frame": holder,
                    "video_area": video_area,
                    "path": video_path
                }
                self.video_players[holder._w] = record

                def play_video(item=record):
                    try:
                        self.window.update_idletasks()
                        item["player"].set_hwnd(item["video_area"].winfo_id())
                        item["player"].play()
                    except Exception as error:
                        messagebox.showerror(
                            "Playback Error", str(error), parent=self.window
                        )

                def pause_video(item=record):
                    item["player"].pause()

                def stop_video(item=record):
                    item["player"].stop()

                tk.Button(
                    controls, text="▶ Play", command=play_video,
                    bg="#2563eb", fg="white", relief="flat", padx=12, pady=5
                ).pack(side="left", padx=(0, 5))
                tk.Button(
                    controls, text="Ⅱ Pause", command=pause_video,
                    bg="#475569", fg="white", relief="flat", padx=12, pady=5
                ).pack(side="left", padx=5)
                tk.Button(
                    controls, text="■ Stop", command=stop_video,
                    bg="#475569", fg="white", relief="flat", padx=12, pady=5
                ).pack(side="left", padx=5)

                self.window.after(350, play_video)

            except Exception as error:
                tk.Label(
                    holder,
                    text=(
                        "Video saved, but the in-app player is not ready.\n"
                        + str(error)
                        + "\nInstall the 64-bit VLC desktop app and restart Biscuit House."
                    ),
                    bg=self.c["panel"],
                    fg=self.c["text"],
                    justify="left",
                    wraplength=620,
                    padx=10,
                    pady=8
                ).pack(fill="x")
        else:
            tk.Label(
                holder,
                text=f"Video file not found: {video_name}",
                bg=self.c["panel"],
                fg=self.c["text"],
                padx=10,
                pady=8
            ).pack(fill="x")

        self.media_objects[holder._w] = ("VIDEO", video_name)
        self.text.insert(index, "\n")
        widget_index = self.text.index(f"{index} +1 chars")
        self.text.window_create(widget_index, window=holder, align="center", stretch=True)
        self.text.insert(f"{widget_index} +1 chars", "\n")

    def get_editor_content(self):

        parts = []
        for kind, value, index in self.text.dump(
            "1.0", "end-1c", text=True, image=True, window=True
        ):
            if kind == "text":
                parts.append(value)
            elif kind in ("image", "window"):
                media = self.media_objects.get(value)
                if media:
                    media_type, media_name = media
                    parts.append(f"[[{media_type}:{media_name}]]")

        return "".join(parts)

    def close_video_players(self):

        for record in list(self.video_players.values()):
            try:
                record["player"].stop()
                record["player"].release()
            except Exception:
                pass
            try:
                record["instance"].release()
            except Exception:
                pass

        self.video_players.clear()

        for handle in self.vlc_dll_handles:
            try:
                handle.close()
            except Exception:
                pass
        self.vlc_dll_handles.clear()

    # AUTOSAVE
    # ======================================

    def schedule_save(self, event=None):

        self.dirty = True

        if self.save_job:

            try:
                self.window.after_cancel(self.save_job)

            except tk.TclError:
                pass

        seconds = settings.get("autosave_seconds", 3)

        self.save_job = self.window.after(
            seconds * 1000,
            self.save
        )

        self.update_stats()

    def save(self):

        if not self.window.winfo_exists():
            return

        if self.save_job:

            try:
                self.window.after_cancel(self.save_job)

            except tk.TclError:
                pass

            self.save_job = None

        self.project["title"] = (
            self.title_entry.get().strip() or "Untitled Blog"
        )

        self.project["category"] = (
            self.category_entry.get().strip() or "General"
        )

        self.project["content"] = self.get_editor_content()

        self.project["formatting"] = self.get_formatting()
        self.project["last_edited"] = now_text()

        save_data()

        self.app.refresh_projects()

        self.dirty = False

        self.update_stats()

    # ======================================
    # STATISTICS
    # ======================================

    def update_stats(self):

        if not hasattr(self, "text"):
            return

        content = self.get_editor_content()

        words = word_count(content)
        characters = len(content)
        reading_time = max(1, round(words / 200))

        goal = max(
            1,
            int(self.project.get("word_goal", 500))
        )

        percent = min(
            100,
            int(words / goal * 100)
        )

        self.stats.config(
            text=(
                f"{words} words  •  "
                f"{characters} characters  •  "
                f"Reading time: {reading_time} min  •  "
                f"Goal: {words}/{goal} ({percent}%)  •  "
                f"{'Unsaved changes' if self.dirty else 'Saved'}"
            )
        )

    def set_goal(self):

        value = simpledialog.askinteger(
            "Writing Goal",
            "Enter your target word count:",
            initialvalue=self.project.get("word_goal", 500),
            minvalue=1,
            parent=self.window
        )

        if value:

            self.project["word_goal"] = value
            self.save()

    # ======================================
    # TAGS
    # ======================================

    def edit_tags(self):

        current = ", ".join(
            self.project.get("tags", [])
        )

        result = simpledialog.askstring(
            "Project Tags",
            "Enter tags separated by commas:",
            initialvalue=current,
            parent=self.window
        )

        if result is None:
            return

        self.project["tags"] = [
            tag.strip()
            for tag in result.split(",")
            if tag.strip()
        ]

        self.save()

    # ======================================
    # INSERT IMAGES
    # ======================================

    def insert_image(self):

        filename = filedialog.askopenfilename(
            parent=self.window,
            title="Choose an Image",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp")
            ]
        )

        if not filename:
            return

        try:
            source = Path(filename)
            extension = source.suffix.lower() or ".png"
            name = str(uuid.uuid4()) + extension

            IMAGE_DIR.mkdir(parents=True, exist_ok=True)
            destination = IMAGE_DIR / name
            shutil.copy2(source, destination)

            self._insert_image_widget(destination, name, "insert")
            self.schedule_save()
            self.save()

            messagebox.showinfo(
                "Image Added",
                "Image has been added and displayed inside your blog.",
                parent=self.window
            )

        except Exception as error:
            messagebox.showerror("Image Error", str(error), parent=self.window)

    # INSERT VIDEOS
    # ======================================

    def insert_video(self):

        filename = filedialog.askopenfilename(
            parent=self.window,
            title="Upload a Video to This Blog",
            filetypes=[
                ("Supported Videos", "*.mp4 *.webm *.ogg *.mov *.m4v"),
                ("All Files", "*.*")
            ]
        )

        if not filename:
            return

        try:
            source = Path(filename)
            extension = source.suffix.lower()
            supported_formats = [".mp4", ".webm", ".ogg", ".mov", ".m4v"]

            if extension not in supported_formats:
                messagebox.showwarning(
                    "Unsupported Video",
                    "Please choose an MP4, WEBM, OGG, MOV or M4V video.",
                    parent=self.window
                )
                return

            VIDEO_DIR.mkdir(parents=True, exist_ok=True)
            name = str(uuid.uuid4()) + extension
            destination = VIDEO_DIR / name
            shutil.copy2(source, destination)

            video_list = self.project.setdefault("videos", [])
            if name not in video_list:
                video_list.append(name)

            # Upload and save even when VLC needs installation or repair.
            self._insert_video_widget(destination, name, "insert")
            self.schedule_save()
            self.save()

            messagebox.showinfo(
                "Video Uploaded",
                "Your video has been saved and placed inside this blog. "
                "Use the Play button in its video panel to watch it.",
                parent=self.window
            )

        except Exception as error:
            messagebox.showerror(
                "Video Upload Error",
                f"The video could not be added.\n\n{error}",
                parent=self.window
            )

    def choose_and_play_video(self):

        filename = filedialog.askopenfilename(
            parent=self.window,
            title="Choose a Video to Insert into This Blog",
            initialdir=str(VIDEO_DIR),
            filetypes=[
                ("Video files", "*.mp4 *.webm *.ogg *.mov *.m4v"),
                ("All files", "*.*")
            ]
        )

        if not filename:
            return

        source = Path(filename)

        try:
            VIDEO_DIR.mkdir(parents=True, exist_ok=True)

            if source.parent.resolve() != VIDEO_DIR.resolve():
                name = str(uuid.uuid4()) + source.suffix.lower()
                destination = VIDEO_DIR / name
                shutil.copy2(source, destination)
            else:
                destination = source
                name = source.name

            video_list = self.project.setdefault("videos", [])
            if name not in video_list:
                video_list.append(name)

            self._insert_video_widget(destination, name, "insert")
            self.schedule_save()
            self.save()

        except Exception as error:
            messagebox.showerror(
                "Video Insert Error",
                str(error),
                parent=self.window
            )

    def insert_audio(self):

        filename = filedialog.askopenfilename(
            parent=self.window,
            title="Choose an MP3 Audio File",
            filetypes=[("MP3 Audio", "*.mp3"), ("All Files", "*.*")]
        )
        if not filename:
            return
        try:
            source = Path(filename)
            if source.suffix.lower() != ".mp3":
                messagebox.showwarning("Unsupported Audio", "Please choose an MP3 file.", parent=self.window)
                return
            AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            name = str(uuid.uuid4()) + ".mp3"
            destination = AUDIO_DIR / name
            shutil.copy2(source, destination)
            self._insert_audio_widget(destination, name, "insert")
            self.schedule_save()
            self.save()
            messagebox.showinfo("Audio Added", "MP3 audio has been added to this project.", parent=self.window)
        except Exception as error:
            messagebox.showerror("Audio Error", str(error), parent=self.window)

    def _insert_audio_widget(self, audio_path, audio_name=None, index="insert"):
        audio_path = Path(audio_path)
        audio_name = audio_name or audio_path.name
        holder = tk.Frame(self.text, bg=self.c["panel"], padx=10, pady=8)
        tk.Label(holder, text=f"AUDIO • {audio_name}", bg=self.c["panel"], fg=self.c["text"], anchor="w").pack(fill="x")
        controls = tk.Frame(holder, bg=self.c["panel"])
        controls.pack(fill="x", pady=(5, 0))
        if not audio_path.exists():
            tk.Label(holder, text="Audio file not found.", bg=self.c["panel"], fg=self.c["text"]).pack()
        else:
            try:
                instance = self._create_vlc_instance()
                player = instance.media_player_new()
                player.set_media(instance.media_new(str(audio_path.resolve())))
                record = {"instance": instance, "player": player}
                self.video_players[str(uuid.uuid4())] = record
                tk.Button(controls, text="▶ Play", command=player.play).pack(side="left", padx=3)
                tk.Button(controls, text="Ⅱ Pause", command=player.pause).pack(side="left", padx=3)
                tk.Button(controls, text="■ Stop", command=player.stop).pack(side="left", padx=3)
            except Exception as error:
                tk.Label(holder, text="MP3 saved, but VLC could not start: " + str(error), bg=self.c["panel"], fg=self.c["text"], wraplength=500).pack()
        self.media_objects[holder._w] = ("AUDIO", audio_name)
        self.text.insert(index, "\n")
        widget_index = self.text.index(f"{index} +1 chars")
        self.text.window_create(widget_index, window=holder, align="center", stretch=True)
        self.text.insert(f"{widget_index} +1 chars", "\n")

    # REVISION HISTORY
    # ======================================

    def save_revision(self):

        self.save()

        revision = {
            "saved_at": now_text(),
            "title": self.project["title"],
            "category": self.project["category"],
            "content": self.project["content"],
            "formatting": self.project.get("formatting", []),
            "tags": self.project.get("tags", [])
        }

        revisions = self.project.setdefault(
            "revisions",
            []
        )

        revisions.append(revision)

        self.project["revisions"] = revisions[-50:]

        revision_file = (
            REVISION_DIR / f"{self.project['id']}.json"
        )

        write_json(revision_file, self.project["revisions"])

        save_data()

        messagebox.showinfo(
            "Revision Saved",
            "A new revision has been saved."
        )

    def show_history(self):

        revisions = self.project.get("revisions", [])

        if not revisions:

            messagebox.showinfo(
                "History",
                "No saved revisions yet."
            )

            return

        win = tk.Toplevel(self.window)
        win.title("Revision History")
        win.geometry("650x430")

        listing = tk.Listbox(
            win,
            height=15,
            width=75
        )

        listing.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        for revision in reversed(revisions):

            listing.insert(
                "end",
                revision.get("saved_at", "Unknown")
                + " - "
                + revision.get("title", "Untitled")
            )

        def restore():

            selected = listing.curselection()

            if not selected:

                messagebox.showinfo(
                    "Select",
                    "Choose a revision first."
                )

                return

            revision = list(reversed(revisions))[selected[0]]

            if not messagebox.askyesno(
                "Restore Revision",
                "Replace your current writing with this revision?"
            ):
                return

            self.project["title"] = revision.get(
                "title",
                self.project["title"]
            )

            self.project["category"] = revision.get(
                "category",
                self.project["category"]
            )

            self.project["content"] = revision.get(
                "content",
                ""
            )

            self.project["formatting"] = revision.get(
                "formatting",
                []
            )

            self.project["tags"] = revision.get(
                "tags",
                []
            )

            self.title_entry.delete(0, "end")

            self.title_entry.insert(
                0,
                self.project["title"]
            )

            self.category_entry.delete(0, "end")

            self.category_entry.insert(
                0,
                self.project["category"]
            )

            self.load_content()
            self.save()

            win.destroy()

        self.app.make_button(
            win,
            "Restore Selected Revision",
            restore
        ).pack(pady=8)

    # ======================================
    # HTML EXPORT
    # ======================================

    def make_html(self):

        title = escape(
            self.title_entry.get().strip() or "Untitled Blog"
        )

        content = self.get_editor_content()

        # Find image and video markers in the order they appear.
        media_pattern = re.compile(
            r"\[\[(IMAGE|VIDEO|AUDIO):([^\]]+)\]\]"
        )

        parts = []
        position = 0

        for match in media_pattern.finditer(content):

            before = content[position:match.start()]

            for line in before.splitlines():

                if line.strip():

                    parts.append(
                        "<p>" + escape(line) + "</p>"
                    )

            media_type = match.group(1)
            name = os.path.basename(match.group(2))

            if media_type == "IMAGE":

                image_path = find_media_file(IMAGE_DIR, name)

                if image_path.exists():

                    parts.append(
                        f'<p><img src="images/{escape(name)}" '
                        f'alt="Blog image"></p>'
                    )

                else:

                    parts.append("<p>[Image unavailable]</p>")

            elif media_type == "VIDEO":

                video_path = find_media_file(VIDEO_DIR, name)

                if video_path and video_path.exists():

                    extension = Path(name).suffix.lower()

                    mime_types = {
                        ".mp4": "video/mp4",
                        ".webm": "video/webm",
                        ".ogg": "video/ogg",
                        ".mov": "video/quicktime",
                        ".m4v": "video/mp4"
                    }

                    mime = mime_types.get(extension, "video/mp4")

                    parts.append(
                        '<div class="video-container">'
                        f'<video controls preload="metadata">'
                        f'<source src="videos/{escape(name)}" type="{mime}">'
                        'Your browser does not support this video.'
                        '</video></div>'
                    )

                else:

                    parts.append("<p>[Video unavailable]</p>")

            else:
                audio_path = find_media_file(AUDIO_DIR, name)
                if audio_path and audio_path.exists():
                    parts.append(f'<p><audio controls preload="metadata" src="audio/{escape(name)}"></audio></p>')
                else:
                    parts.append("<p>[Audio unavailable]</p>")

            position = match.end()

        remaining = content[position:]

        for line in remaining.splitlines():

            if line.strip():

                parts.append(
                    "<p>" + escape(line) + "</p>"
                )

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/png" href="images/biscuit-house-icon.png">
<title>{title}</title>
<style>
body {{
    font-family: Arial, sans-serif;
    max-width: 850px;
    margin: 40px auto;
    padding: 0 22px;
    line-height: 1.8;
    color: #263244;
    background: #ffffff;
}}
h1 {{
    color: #3659bd;
    border-bottom: 2px solid #dce5f5;
    padding-bottom: 15px;
}}
img, video {{
    max-width: 100%;
    height: auto;
    border-radius: 10px;
}}
video {{
    width: 100%;
    background: #000000;
}}
.video-container {{
    margin: 20px 0;
}}
p {{
    margin-bottom: 15px;
}}
</style>
</head>
<body>
<h1>{title}</h1>
{''.join(parts)}
</body>
</html>"""

    def preview(self):

        self.save()

        preview_dir = EXPORT_DIR / "preview"

        preview_dir.mkdir(exist_ok=True)

        image_folder = preview_dir / "images"

        image_folder.mkdir(exist_ok=True)

        for match in IMAGE_MARKER.finditer(
            self.project.get("content", "")
        ):

            name = os.path.basename(match.group(1))

            source = IMAGE_DIR / name

            if source.exists():

                shutil.copy2(
                    source,
                    image_folder / name
                )

        video_folder = preview_dir / "videos"
        video_folder.mkdir(exist_ok=True)

        for match in VIDEO_MARKER.finditer(
            self.project.get("content", "")
        ):

            name = os.path.basename(match.group(1))
            source = find_media_file(VIDEO_DIR, name)

            if source and source.exists():

                shutil.copy2(
                    source,
                    video_folder / name
                )

        # Copy the Biscuit House logo so the browser tab can display it.
        if ICON_FILE.exists():
            shutil.copy2(ICON_FILE, image_folder / "biscuit-house-icon.png")

        audio_folder = preview_dir / "audio"
        audio_folder.mkdir(exist_ok=True)
        for match in AUDIO_MARKER.finditer(self.project.get("content", "")):
            name = os.path.basename(match.group(1))
            source = find_media_file(AUDIO_DIR, name)
            if source and source.exists():
                shutil.copy2(source, audio_folder / name)

        preview_file = preview_dir / "preview.html"

        with open(
            preview_file,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(self.make_html())

        webbrowser.open(preview_file.as_uri())

    def export_html(self):

        self.save()

        filename = filedialog.asksaveasfilename(
            parent=self.window,
            defaultextension=".html",
            initialfile=safe_filename(
                self.title_entry.get()
            ) + ".html",
            filetypes=[("HTML Files", "*.html")]
        )

        if not filename:
            return

        target = Path(filename)

        image_folder = target.parent / "images"

        image_folder.mkdir(exist_ok=True)

        for match in IMAGE_MARKER.finditer(
            self.project.get("content", "")
        ):

            name = os.path.basename(match.group(1))

            source = IMAGE_DIR / name

            if source.exists():

                shutil.copy2(
                    source,
                    image_folder / name
                )

        video_folder = target.parent / "videos"
        video_folder.mkdir(exist_ok=True)

        for match in VIDEO_MARKER.finditer(
            self.project.get("content", "")
        ):

            name = os.path.basename(match.group(1))
            source = find_media_file(VIDEO_DIR, name)

            if source and source.exists():

                shutil.copy2(
                    source,
                    video_folder / name
                )

        with open(
            target,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(self.make_html())

        messagebox.showinfo(
            "Export Complete",
            "HTML file, images and videos exported successfully."
        )

    # ======================================
    # PDF EXPORT
    # ======================================

    def export_pdf(self):

        try:

            from reportlab.lib.pagesizes import A4

            from reportlab.platypus import (
                SimpleDocTemplate,
                Paragraph,
                Spacer,
                Image
            )

            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import cm

        except ImportError:

            messagebox.showerror(
                "Missing Package",
                "Install ReportLab first:\n\nuv pip install reportlab"
            )

            return

        filename = filedialog.asksaveasfilename(
            parent=self.window,
            defaultextension=".pdf",
            initialfile=safe_filename(
                self.title_entry.get()
            ) + ".pdf",
            filetypes=[("PDF Files", "*.pdf")]
        )

        if not filename:
            return

        try:

            self.save()

            document = SimpleDocTemplate(
                filename,
                pagesize=A4,
                rightMargin=2 * cm,
                leftMargin=2 * cm,
                topMargin=2 * cm,
                bottomMargin=2 * cm
            )

            styles = getSampleStyleSheet()

            story = []

            story.append(
                Paragraph(
                    escape(self.project["title"]),
                    styles["Title"]
                )
            )

            story.append(Spacer(1, 20))

            content = VIDEO_MARKER.sub(
                "[Video attached - use HTML export to play]",
                self.project.get("content", "")
            )

            position = 0

            for match in IMAGE_MARKER.finditer(content):

                before = content[position:match.start()]

                for line in before.splitlines():

                    if line.strip():

                        story.append(
                            Paragraph(
                                escape(line),
                                styles["BodyText"]
                            )
                        )

                        story.append(Spacer(1, 8))

                name = os.path.basename(match.group(1))

                image_path = IMAGE_DIR / name

                if image_path.exists():

                    picture = Image(str(image_path))

                    picture._restrictSize(
                        15 * cm,
                        10 * cm
                    )

                    story.append(picture)
                    story.append(Spacer(1, 10))

                position = match.end()

            for line in content[position:].splitlines():

                if line.strip():

                    story.append(
                        Paragraph(
                            escape(line),
                            styles["BodyText"]
                        )
                    )

                    story.append(Spacer(1, 8))

            document.build(story)

            messagebox.showinfo(
                "PDF Exported",
                "Your PDF has been created successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "PDF Error",
                str(error)
            )

    # ======================================
    # ZIP EXPORT
    # ======================================

    def export_zip(self):

        self.save()

        self.app.export_project_zip(self.project)

    # ======================================
    # READING MODE
    # ======================================

    def open_reading_mode(self):

        self.save()

        win = tk.Toplevel(self.window)
        win.title("Reading Mode")
        win.geometry("850x700")
        win.configure(bg="#FFFFFF")

        if self.app.app_icon:
            win.iconphoto(True, self.app.app_icon)

        tk.Label(
            win,
            text=self.project["title"],
            bg="#FFFFFF",
            fg="#243B63",
            font=("Georgia", 24, "bold"),
            wraplength=750
        ).pack(pady=25)

        reader = tk.Text(
            win,
            wrap="word",
            font=("Georgia", 13),
            bg="#FFFFFF",
            fg="#263244",
            padx=45,
            pady=25,
            relief="flat",
            spacing1=5,
            spacing3=7
        )
        reader.pack(fill="both", expand=True, padx=20, pady=10)

        # Keep media references alive for as long as the reading window is open.
        reader_image_references = []
        reader_video_players = []
        media_pattern = re.compile(r"\[\[(IMAGE|VIDEO|AUDIO):([^\]]+)\]\]")
        content = self.project.get("content", "")
        last_position = 0

        def insert_video(video_path, video_name):
            holder = tk.Frame(
                reader,
                bg="#F1F5F9",
                padx=8,
                pady=8,
                highlightthickness=1,
                highlightbackground="#CBD5E1"
            )
            tk.Label(
                holder,
                text=f"VIDEO • {video_name}",
                bg="#F1F5F9",
                fg="#263244",
                anchor="w",
                font=("Arial", 9, "bold")
            ).pack(fill="x", pady=(0, 5))

            video_area = tk.Frame(holder, bg="black", height=270)
            video_area.pack(fill="x", expand=True)
            video_area.pack_propagate(False)

            controls = tk.Frame(holder, bg="#F1F5F9")
            controls.pack(fill="x", pady=(6, 0))

            video_path = Path(video_path)
            if not video_path.exists():
                tk.Label(
                    holder,
                    text=f"Video file not found: {video_name}",
                    bg="#F1F5F9",
                    fg="#263244",
                    padx=10,
                    pady=8
                ).pack(fill="x")
            else:
                try:
                    instance = self._create_vlc_instance()
                    player = instance.media_player_new()
                    player.set_media(instance.media_new(str(video_path.resolve())))
                    record = {
                        "instance": instance,
                        "player": player,
                        "area": video_area
                    }
                    reader_video_players.append(record)

                    def play_video(item=record):
                        try:
                            win.update_idletasks()
                            item["player"].set_hwnd(item["area"].winfo_id())
                            item["player"].play()
                        except Exception as error:
                            messagebox.showerror(
                                "Playback Error", str(error), parent=win
                            )

                    def pause_video(item=record):
                        item["player"].pause()

                    def stop_video(item=record):
                        item["player"].stop()

                    tk.Button(
                        controls, text="▶ Play", command=play_video,
                        bg="#2563eb", fg="white", relief="flat",
                        padx=12, pady=5
                    ).pack(side="left", padx=(0, 5))
                    tk.Button(
                        controls, text="Ⅱ Pause", command=pause_video,
                        bg="#475569", fg="white", relief="flat",
                        padx=12, pady=5
                    ).pack(side="left", padx=5)
                    tk.Button(
                        controls, text="■ Stop", command=stop_video,
                        bg="#475569", fg="white", relief="flat",
                        padx=12, pady=5
                    ).pack(side="left", padx=5)
                except Exception as error:
                    tk.Label(
                        holder,
                        text=(
                            "The video is saved, but the in-app player could "
                            "not start.\\n" + str(error)
                        ),
                        bg="#F1F5F9",
                        fg="#263244",
                        justify="left",
                        wraplength=620,
                        padx=10,
                        pady=8
                    ).pack(fill="x")

            reader.window_create("end-1c", window=holder, align="center", stretch=True)
            reader.insert("end-1c", "\\n\\n")

        for match in media_pattern.finditer(content):
            reader.insert("end-1c", content[last_position:match.start()])
            media_type = match.group(1)
            media_name = os.path.basename(match.group(2))

            if media_type == "IMAGE":
                image_path = IMAGE_DIR / media_name
                if image_path.exists():
                    try:
                        try:
                            photo = tk.PhotoImage(file=str(image_path))
                            width, height = photo.width(), photo.height()
                            if width > 680 or height > 520:
                                factor = max(
                                    (width + 679) // 680,
                                    (height + 519) // 520
                                )
                                photo = photo.subsample(factor, factor)
                        except tk.TclError:
                            from PIL import Image, ImageTk
                            with Image.open(image_path) as source_image:
                                source_image = source_image.convert("RGBA")
                                source_image.thumbnail((680, 520))
                                photo = ImageTk.PhotoImage(source_image)

                        reader_image_references.append(photo)
                        reader.image_create("end-1c", image=photo, align="center")
                        reader.insert("end-1c", "\\n")
                    except Exception:
                        reader.insert("end-1c", f"[Image preview unavailable: {media_name}]")
                else:
                    reader.insert("end-1c", f"[Image missing: {media_name}]")
            elif media_type == "VIDEO":
                insert_video(find_media_file(VIDEO_DIR, media_name) or (VIDEO_DIR / media_name), media_name)
            else:
                audio_path = find_media_file(AUDIO_DIR, media_name)
                audio_frame = tk.Frame(reader, bg="#F1F5F9", padx=10, pady=8)
                tk.Label(audio_frame, text=f"AUDIO • {media_name}", bg="#F1F5F9", fg="#263244").pack(anchor="w")
                if audio_path:
                    try:
                        audio_instance = self._create_vlc_instance()
                        audio_player = audio_instance.media_player_new()
                        audio_player.set_media(audio_instance.media_new(str(audio_path.resolve())))
                        audio_record = {"instance": audio_instance, "player": audio_player}
                        reader_video_players.append(audio_record)
                        tk.Button(audio_frame, text="▶ Play", command=audio_player.play).pack(side="left", padx=3)
                        tk.Button(audio_frame, text="Ⅱ Pause", command=audio_player.pause).pack(side="left", padx=3)
                        tk.Button(audio_frame, text="■ Stop", command=audio_player.stop).pack(side="left", padx=3)
                    except Exception as error:
                        tk.Label(audio_frame, text=f"MP3 player unavailable: {error}", bg="#F1F5F9", fg="#263244", wraplength=600).pack()
                else:
                    tk.Label(audio_frame, text="Audio file not found.", bg="#F1F5F9", fg="#263244").pack()
                reader.window_create("end-1c", window=audio_frame, align="center", stretch=True)
                reader.insert("end-1c", "\n\n")

            last_position = match.end()

        reader.insert("end-1c", content[last_position:])

        def close_reader():
            for record in reader_video_players:
                try:
                    record["player"].stop()
                    record["player"].release()
                except Exception:
                    pass
                try:
                    record["instance"].release()
                except Exception:
                    pass
            reader_video_players.clear()
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", close_reader)

    # ======================================
    # CLOSE EDITOR
    # ======================================

    def close(self):

        if self.save_job:

            try:
                self.window.after_cancel(self.save_job)

            except tk.TclError:
                pass

        self.save()
        self.close_video_players()

        self.window.destroy()


# ==========================================
# START BISCUIT HOUSE
# ==========================================

if __name__ == "__main__":

    root = tk.Tk()

    app = BlogApp(root)

    # Automatically maximise the application
    root.state("zoomed")

    root.mainloop()