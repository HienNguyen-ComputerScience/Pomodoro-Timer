import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime, timedelta
import sqlite3
from theme import *
import matplotlib

matplotlib.use("TkAgg")  # Fix 14: Better backend for tkinter
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import json  # Fix 2: Add missing import


# ============================================================
# DATABASE MANAGER
# ============================================================
class DatabaseManager:
    def __init__(self, db_name="pomodoro_data.db"):
        self.db_name = db_name
        self.init_database()

    def init_database(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            mode TEXT NOT NULL,
            duration INTEGER NOT NULL,
            task TEXT,
            completed INTEGER DEFAULT 1,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )''')

        # Fix 2: Add settings table
        cursor.execute('''CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )''')

        conn.commit()
        conn.close()

    def save_session(self, mode, duration, task=""):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        date = datetime.now().strftime("%Y-%m-%d")
        cursor.execute(
            "INSERT INTO sessions (date, mode, duration, task) VALUES (?, ?, ?, ?)",
            (date, mode, duration, task),
        )
        conn.commit()
        conn.close()

    def get_today_sessions(self):
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        today = datetime.now().strftime("%Y-%m-%d")
        cursor.execute("SELECT * FROM sessions WHERE date = ?", (today,))
        sessions = cursor.fetchall()
        conn.close()
        return sessions

    # Fix 4: Add missing methods
    def get_week_sessions(self):
        """Get sessions from the past 7 days"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        dates = []
        for i in range(6, -1, -1):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            dates.append(date)

        week_data = {}
        for date in dates:
            cursor.execute('''
                SELECT COUNT(*), SUM(duration)
                FROM sessions
                WHERE date = ? AND mode = 'Pomodoro'
            ''', (date,))

            result = cursor.fetchone()
            count = result[0] if result[0] else 0
            total_time = result[1] if result[1] else 0

            week_data[date] = {
                'count': count,
                'time': total_time
            }

        conn.close()
        return week_data

    def save_setting(self, key, value):
        """Save a setting to database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO settings (key, value)
            VALUES (?, ?)
        ''', (key, json.dumps(value)))
        conn.commit()
        conn.close()

    def get_setting(self, key, default=None):
        """Get a setting from database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
        result = cursor.fetchone()
        conn.close()

        if result:
            return json.loads(result[0])
        return default


# ============================================================
# MAIN APPLICATION
# ============================================================
class PomodoroApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Pomodoro Timer")
        self.geometry("1100x700")
        self.minsize(900, 650)

        apply_theme(self)

        self.db = DatabaseManager()
        self.current_mode = "Pomodoro"

        # Fix 17: Load saved settings or use defaults
        saved_duration = self.db.get_setting("pomodoro_duration", 25)
        self.modes = {
            "Pomodoro": saved_duration * 60,
            "Short Break": max(3, int(saved_duration * 0.2)) * 60,
            "Long Break": max(10, int(saved_duration * 0.6)) * 60,
        }

        self.time_left = self.modes[self.current_mode]
        self.total_time = self.time_left  # Fix 11: Track original total time
        self.is_running = False
        self.completed_pomodoros = 0
        self.auto_cycle = True

        self.current_task = ""

        self.create_ui()
        self.update_today_stats()  # Fix 6: Show stats on startup

    # =======================================================
    # UI LAYOUT
    # =======================================================
    def create_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        root = ctk.CTkFrame(self, fg_color="transparent")
        root.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        root.grid_columnconfigure((0, 1), weight=1)
        root.grid_rowconfigure(0, weight=1)

        # =============== LEFT PANEL ===============
        left = ctk.CTkFrame(root, corner_radius=20)
        style_card(left)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure((0, 1, 2, 3, 4, 5), weight=1)

        # Title
        ctk.CTkLabel(
            left,
            text="⏱ Pomodoro Timer",
            font=FONT_TITLE,
            text_color=COLORS["text_primary"]
        ).grid(row=0, column=0, pady=(20, 10))

        # Mode Buttons
        mode_frame = ctk.CTkFrame(left, fg_color="transparent")
        mode_frame.grid(row=1, column=0, pady=(10, 10), padx=25, sticky="ew")
        mode_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.mode_buttons = {}
        for i, (mode, color) in enumerate([
            ("Pomodoro", "accent_pomodoro"),
            ("Short Break", "accent_break"),
            ("Long Break", "accent_long"),
        ]):
            btn = ctk.CTkButton(
                mode_frame,
                text=mode,
                command=lambda m=mode: self.switch_mode(m),
            )
            style_button(btn, color)
            btn.grid(row=0, column=i, padx=6, sticky="ew")
            self.mode_buttons[mode] = btn

        # =============== TIME SLIDER ===============
        slider_frame = ctk.CTkFrame(left, fg_color="transparent")
        slider_frame.grid(row=2, column=0, pady=(10, 15), padx=50, sticky="ew")
        slider_frame.grid_columnconfigure(0, weight=1)

        self.time_label = ctk.CTkLabel(
            slider_frame,
            text=f"⏱ Work Duration: {self.modes['Pomodoro'] // 60} min",
            font=FONT_UI_BOLD,
            text_color=COLORS["text_secondary"]
        )
        self.time_label.grid(row=0, column=0, pady=(0, 8))

        self.time_slider = ctk.CTkSlider(
            slider_frame,
            from_=10,
            to=60,
            number_of_steps=50,  # Fix 5: Better granularity
            command=self.update_time_slider,
            progress_color=COLORS["accent_pomodoro"],
            button_color=COLORS["accent_pomodoro"]
        )
        # Fix 17: Set to saved value
        saved_duration = self.db.get_setting("pomodoro_duration", 25)
        self.time_slider.set(saved_duration)
        self.time_slider.grid(row=1, column=0, sticky="ew")

        # =============== TIMER DISPLAY ===============
        timer_frame = ctk.CTkFrame(left, corner_radius=25)
        style_card(timer_frame)
        timer_frame.grid(row=3, column=0, padx=25, pady=(10, 15), sticky="nsew")
        timer_frame.grid_columnconfigure(0, weight=1)
        timer_frame.grid_rowconfigure((0, 1, 2, 3), weight=1)

        self.timer_label = ctk.CTkLabel(
            timer_frame, text="25:00", font=FONT_TIMER, text_color=COLORS["text_primary"]
        )
        self.timer_label.grid(row=0, column=0, sticky="s", pady=(40, 5))

        self.mode_label = ctk.CTkLabel(
            timer_frame, text="FOCUS TIME", font=FONT_UI_BOLD, text_color=COLORS["text_secondary"]
        )
        self.mode_label.grid(row=1, column=0, sticky="n")

        self.progress_bar = ctk.CTkProgressBar(
            timer_frame,
            height=16,
            corner_radius=10,
            fg_color=COLORS["progress_bg"],
            progress_color=COLORS["accent_pomodoro"]
        )
        self.progress_bar.set(1.0)
        self.progress_bar.grid(row=2, column=0, sticky="ew", padx=80, pady=(10, 5))

        self.progress_label = ctk.CTkLabel(
            timer_frame, text="100%", font=FONT_UI_BOLD, text_color=COLORS["text_secondary"]
        )
        self.progress_label.grid(row=3, column=0, sticky="n", pady=(0, 40))

        # Task Input
        task_frame = ctk.CTkFrame(left, fg_color="transparent")
        task_frame.grid(row=4, column=0, sticky="ew", padx=25, pady=(10, 5))
        task_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(task_frame, text="✏️", font=FONT_UI).grid(row=0, column=0, padx=(0, 10))
        self.task_entry = ctk.CTkEntry(
            task_frame,
            placeholder_text="What are you working on?",
            font=FONT_UI,
            height=40,
            corner_radius=10,
        )
        self.task_entry.grid(row=0, column=1, sticky="ew")

        # Control Buttons
        controls = ctk.CTkFrame(left, fg_color="transparent")
        controls.grid(row=5, column=0, pady=(10, 25), sticky="ew")
        controls.grid_columnconfigure((0, 1), weight=1)

        self.start_button = ctk.CTkButton(
            controls, text="▶ START", command=self.toggle_timer, height=50
        )
        style_button(self.start_button, "accent_break")
        self.start_button.grid(row=0, column=0, padx=(10, 8), sticky="ew")

        self.reset_button = ctk.CTkButton(
            controls,
            text="↻ RESET",
            command=self.reset_timer,
            height=50,
            fg_color="transparent",
            border_width=2,
            text_color=COLORS["text_primary"],
            font=FONT_UI_BOLD,
        )
        self.reset_button.grid(row=0, column=1, padx=(8, 10), sticky="ew")

        # =============== RIGHT PANEL (Stats) ===============
        right = ctk.CTkFrame(root, corner_radius=20)
        style_card(right)
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            right, text="📊 Today's Stats", font=FONT_TITLE, text_color=COLORS["text_primary"]
        ).grid(row=0, column=0, pady=(25, 10))

        stats_frame = ctk.CTkFrame(right, fg_color="transparent")
        stats_frame.grid(row=1, column=0, sticky="nsew", padx=25)
        stats_frame.grid_columnconfigure((0, 1), weight=1)

        self.sessions_label = ctk.CTkLabel(stats_frame, text="0", font=FONT_TITLE)
        self.time_label_card = ctk.CTkLabel(stats_frame, text="0h 0m", font=FONT_TITLE)

        sessions_card = ctk.CTkFrame(stats_frame, corner_radius=15)
        style_card(sessions_card)
        sessions_card.grid(row=0, column=0, padx=8, pady=10, sticky="nsew")
        ctk.CTkLabel(sessions_card, text="🔥", font=FONT_TITLE).pack(pady=(15, 5))
        self.sessions_label.pack(in_=sessions_card)
        ctk.CTkLabel(
            sessions_card, text="Sessions Completed", font=FONT_LABEL, text_color=COLORS["text_secondary"]
        ).pack(pady=(5, 15))

        time_card = ctk.CTkFrame(stats_frame, corner_radius=15)
        style_card(time_card)
        time_card.grid(row=0, column=1, padx=8, pady=10, sticky="nsew")
        ctk.CTkLabel(time_card, text="⏱️", font=FONT_TITLE).pack(pady=(15, 5))
        self.time_label_card.pack(in_=time_card)
        ctk.CTkLabel(
            time_card, text="Focus Time", font=FONT_LABEL, text_color=COLORS["text_secondary"]
        ).pack(pady=(5, 15))

        detail_btn = ctk.CTkButton(
            right,
            text="📈 View Detailed Statistics",
            command=self.open_stats_window,
        )
        style_button(detail_btn, "accent_long")
        detail_btn.grid(row=2, column=0, padx=40, pady=(10, 30), sticky="sew")

        # Fix 1: Add keyboard shortcuts
        self.bind("<space>", lambda e: self.toggle_timer())
        self.bind("<r>", lambda e: self.reset_timer())
        self.bind("<R>", lambda e: self.reset_timer())

    # =======================================================
    # TIMER LOGIC
    # =======================================================
    def update_time_slider(self, value):
        """Adjust Pomodoro and break durations dynamically from the slider."""
        if self.is_running:  # Fix 10: Prevent changes during active timer
            return

        value = int(value)
        # Fix 7: Better break ratios
        self.modes["Pomodoro"] = value * 60
        self.modes["Short Break"] = max(3, int(value * 0.2)) * 60
        self.modes["Long Break"] = max(10, int(value * 0.6)) * 60

        self.time_label.configure(text=f"⏱ Work Duration: {value} min")
        self.time_left = self.modes[self.current_mode]
        self.total_time = self.time_left  # Fix 11: Update total_time
        self.update_display()

        # Fix 17: Save setting to database
        self.db.save_setting("pomodoro_duration", value)

    def toggle_timer(self):
        self.is_running = not self.is_running
        self.start_button.configure(text="⏸ PAUSE" if self.is_running else "▶ START")

        # Fix 10: Disable slider during timer
        self.time_slider.configure(state="disabled" if self.is_running else "normal")

        if self.is_running:
            self.current_task = self.task_entry.get()  # Fix 3: Capture task
            if not hasattr(self, 'total_time') or self.time_left == self.modes[self.current_mode]:
                self.total_time = self.modes[self.current_mode]  # Fix 11: Set total_time
            self.countdown()

    def countdown(self):
        if self.is_running and self.time_left > 0:
            self.time_left -= 1
            self.update_display()
            self.after(1000, self.countdown)
        elif self.time_left == 0:
            self.timer_complete()

    def reset_timer(self):
        self.is_running = False
        self.time_left = self.modes[self.current_mode]
        self.total_time = self.time_left  # Fix 11: Reset total_time
        self.update_display()
        self.progress_bar.set(1.0)
        self.progress_label.configure(text="100%")
        self.start_button.configure(text="▶ START")
        self.time_slider.configure(state="normal")  # Fix 10: Re-enable slider

    def update_display(self):
        minutes = self.time_left // 60
        seconds = self.time_left % 60
        self.timer_label.configure(text=f"{minutes:02}:{seconds:02}")

        # Fix 11: Use total_time for accurate progress
        if hasattr(self, 'total_time') and self.total_time > 0:
            progress = self.time_left / self.total_time
        else:
            progress = self.time_left / self.modes[self.current_mode]

        self.progress_bar.set(progress)
        self.progress_label.configure(text=f"{int(progress * 100)}%")

    def timer_complete(self):
        self.is_running = False

        # Fix 16: Sound notification
        try:
            self.bell()  # System beep
        except:
            pass

        self.db.save_session(self.current_mode, self.modes[self.current_mode], self.current_task)
        self.update_today_stats()

        # Fix 9: Clear task after Pomodoro
        if self.current_mode == "Pomodoro":
            self.task_entry.delete(0, 'end')
            self.completed_pomodoros += 1
            if self.completed_pomodoros % 4 == 0:
                next_mode = "Long Break"
            else:
                next_mode = "Short Break"
        else:
            next_mode = "Pomodoro"

        messagebox.showinfo(
            "Session Complete",
            f"🎉 {self.current_mode} finished!\nStarting {next_mode} next."
        )

        self.switch_mode(next_mode)

        if self.auto_cycle:
            self.is_running = True
            self.start_button.configure(text="⏸ PAUSE")
            self.time_slider.configure(state="disabled")  # Fix 10: Keep disabled
            self.countdown()
        else:
            self.reset_timer()

    def update_today_stats(self):
        """Refresh the Today's Stats section."""
        sessions = self.db.get_today_sessions()
        total_sessions = len(sessions)
        total_minutes = sum(s[3] for s in sessions) // 60

        self.sessions_label.configure(text=str(total_sessions))
        self.time_label_card.configure(text=f"{total_minutes // 60}h {total_minutes % 60}m")

    def switch_mode(self, mode):
        self.current_mode = mode
        self.time_left = self.modes[mode]
        self.total_time = self.time_left  # Fix 11: Reset total_time
        self.update_display()
        style_button(self.start_button, self._get_mode_color(mode))
        self.time_slider.configure(
            progress_color=COLORS[self._get_mode_color(mode)],
            button_color=COLORS[self._get_mode_color(mode)]
        )

    def _get_mode_color(self, mode):
        if mode == "Pomodoro":
            return "accent_pomodoro"
        elif mode == "Short Break":
            return "accent_break"
        return "accent_long"

    def open_stats_window(self):
        # Fix 15: Pass current_mode to stats window
        stats = StatsWindow(self, self.db, self.current_mode)
        stats.lift()
        stats.focus_force()
        stats.attributes("-topmost", True)
        stats.after(500, lambda: stats.attributes("-topmost", False))


# ============================================================
# DETAILED STATS WINDOW
# ============================================================
class StatsWindow(ctk.CTkToplevel):
    def __init__(self, parent, db, current_mode="Pomodoro"):  # Fix 15: Accept current_mode
        super().__init__(parent)
        self.db = db
        self.current_mode = current_mode  # Fix 15: Store current_mode
        self.title("Detailed Statistics")
        self.geometry("900x600")
        self.minsize(700, 500)
        apply_theme(self)
        self.create_ui()

    def create_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self,
            text="📈 Productivity Overview",
            font=FONT_TITLE,
            text_color=COLORS["text_primary"]
        ).grid(row=0, column=0, pady=(25, 10))

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.grid(row=1, column=0, sticky="nsew", padx=25, pady=(10, 15))
        container.grid_columnconfigure((0, 1), weight=1)
        container.grid_rowconfigure((0, 1), weight=1)

        today = datetime.now().strftime("%Y-%m-%d")
        sessions = self.db.get_today_sessions()
        total_sessions = len(sessions)
        total_minutes = sum(s[3] for s in sessions) // 60

        sessions_card = ctk.CTkFrame(container, corner_radius=15)
        style_card(sessions_card)
        sessions_card.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        ctk.CTkLabel(sessions_card, text="🔥 Sessions Completed", font=FONT_UI_BOLD).pack(pady=(15, 5))
        ctk.CTkLabel(sessions_card, text=str(total_sessions), font=("Montserrat", 48, "bold")).pack(pady=10)
        ctk.CTkLabel(
            sessions_card, text=f"on {today}", font=FONT_LABEL, text_color=COLORS["text_secondary"]
        ).pack(pady=(0, 10))

        time_card = ctk.CTkFrame(container, corner_radius=15)
        style_card(time_card)
        time_card.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        ctk.CTkLabel(time_card, text="⏱ Focus Time", font=FONT_UI_BOLD).pack(pady=(15, 5))
        ctk.CTkLabel(
            time_card,
            text=f"{total_minutes // 60}h {total_minutes % 60}m",
            font=("Montserrat", 48, "bold")
        ).pack(pady=10)
        ctk.CTkLabel(
            time_card, text="Total focused today", font=FONT_LABEL, text_color=COLORS["text_secondary"]
        ).pack(pady=(0, 10))

        chart_frame = ctk.CTkFrame(container, corner_radius=15)
        style_card(chart_frame)
        chart_frame.grid(row=1, column=0, columnspan=2, padx=10, pady=(10, 0), sticky="nsew")

        ctk.CTkLabel(
            chart_frame, text="📅 Past Week Overview", font=FONT_UI_BOLD, text_color=COLORS["text_primary"]
        ).pack(pady=(10, 0))

        # Fix 13: Use database method instead of direct SQL
        weekly_data = self.get_weekly_data()
        days = [d["date"].strftime("%a") for d in weekly_data]
        minutes = [d["minutes"] for d in weekly_data]

        fig, ax = plt.subplots(figsize=(6, 2.8), dpi=100)
        fig.patch.set_facecolor(COLORS["surface"])

        # Fix 15: Match chart color to current mode
        color_map = {
            "Pomodoro": COLORS["accent_pomodoro"],
            "Short Break": COLORS["accent_break"],
            "Long Break": COLORS["accent_long"]
        }
        chart_color = color_map.get(self.current_mode, COLORS["accent_break"])

        ax.bar(days, minutes, color=chart_color, edgecolor=COLORS["border"])
        ax.set_facecolor(COLORS["surface"])
        ax.spines[:].set_visible(False)
        ax.tick_params(colors=COLORS["text_secondary"])
        ax.set_ylabel("Minutes", color=COLORS["text_secondary"])
        ax.set_xlabel("", color=COLORS["text_secondary"])
        plt.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(expand=True, fill="both", pady=(0, 15))

        ctk.CTkButton(
            self,
            text="Close",
            command=self.destroy,
            height=40,
            font=FONT_UI_BOLD,
            corner_radius=10,
            fg_color=COLORS["accent_long"],
        ).grid(row=2, column=0, pady=(10, 20), padx=20, sticky="e")

    def get_weekly_data(self):
        """Fix 13: Use database method for consistency"""
        week_sessions = self.db.get_week_sessions()
        week = []

        for i in range(6, -1, -1):
            day = datetime.now().date() - timedelta(days=i)
            date_str = day.strftime("%Y-%m-%d")
            minutes = week_sessions.get(date_str, {}).get('time', 0) // 60
            week.append({"date": day, "minutes": minutes})

        return week


# ============================================================
# RUN APP
# ============================================================
if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()