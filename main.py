import customtkinter as ctk
from tkinter import messagebox, ttk
import sqlite3
import requests
import re

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class AIService:
    def __init__(self, model="llama3.2:1b"):
        self.url = "http://localhost:11434/api/generate"
        self.model = model

    def _query_ollama(self, prompt):
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": 50, "temperature": 0.0}
            }
            response = requests.post(self.url, json=payload, timeout=7)
            if response.status_code == 200:
                return response.json().get("response", "").strip().lower()
            return None
        except:
            return None

    def get_category(self, title):
        text = title.lower()
        knowledge_cats = {
            "обучение": ["война и мир", "сказка", "таблица умножения", "учебник", "дз", "математика", "прочесть"],
            "работа": ["сайт", "яндекс", "windows", "git", "код", "программирование", "отчет", "установить"],
            "здоровье": ["врач", "спорт", "бег", "зал", "тренировка"],
            "быт": ["купить", "магазин", "уборка", "еда", "помыть", "прибраться"]
        }
        for category, keywords in knowledge_cats.items():
            if any(word in text for word in keywords):
                return category
        res = self._query_ollama(f"Category (работа, личное, здоровье, обучение, быт) for: '{title}'. One word.")
        for cat in ["работа", "личное", "здоровье", "обучение", "быт"]:
            if res and cat in res: return cat
        return "личное"

    def estimate_time(self, title):
        text = title.lower()
        kb_time = {
            "война и мир": 3600, "сайт": 1440, "windows": 120,
            "git": 30, "таблица умножения": 60, "курсовая": 3000
        }
        for key, val in kb_time.items():
            if key in text: return val
        res = self._query_ollama(f"Estimate minutes for: '{title}'. Return ONLY number.")
        time = 30
        if res:
            numbers = re.findall(r'\d+', res)
            if numbers: time = int(numbers[0])
        multipliers = {"прочитать": 15, "изучить": 10, "разработать": 20, "книга": 12}
        for word, mult in multipliers.items():
            if word in text and time < 150: time *= mult
        return time if (time > 10 or len(title) <= 15) else 60

class Database:
    def __init__(self, db_name="desktop_tasks.db"):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS tasks 
                              (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, category TEXT, time_min INTEGER)''')
        self.conn.commit()

    def add_task(self, title, cat, time):
        self.cursor.execute("INSERT INTO tasks (title, category, time_min) VALUES (?, ?, ?)", (title, cat, time))
        self.conn.commit()

    def get_all(self):
        self.cursor.execute("SELECT * FROM tasks ORDER BY id DESC")
        return self.cursor.fetchall()

    def delete(self, tid):
        self.cursor.execute("DELETE FROM tasks WHERE id = ?", (tid,))
        self.conn.commit()

class DesktopApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Smart Task Planner AI")
        self.geometry("1050x700")
        
        self.db = Database()
        self.ai = AIService()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.label = ctk.CTkLabel(self, text="Планировщик задач", font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"))
        self.label.grid(row=0, column=0, padx=20, pady=(40, 20))

        self.input_frame = ctk.CTkFrame(self, corner_radius=15)
        self.input_frame.grid(row=1, column=0, padx=30, pady=10, sticky="ew")
        self.input_frame.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(self.input_frame, placeholder_text="Что планируем сделать?", height=50, corner_radius=10)
        self.entry.grid(row=0, column=0, padx=(20, 15), pady=25, sticky="ew")

        self.btn_add = ctk.CTkButton(self.input_frame, text="Добавить", width=160, height=50, corner_radius=10, command=self.add_task)
        self.btn_add.grid(row=0, column=1, padx=(0, 20), pady=25)

        self.table_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#2B2B2B")
        self.table_frame.grid(row=2, column=0, padx=30, pady=20, sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)

        self.setup_styles()

        # Добавлен столбец "Сложность"
        self.tree = ttk.Treeview(self.table_frame, columns=("id", "title", "cat", "difficulty", "time"), show="headings", style="Win11.Treeview")
        self.tree.heading("id", text="ID")
        self.tree.heading("title", text="Название задачи")
        self.tree.heading("cat", text="Категория")
        self.tree.heading("difficulty", text="Сложность")
        self.tree.heading("time", text="Длительность")
        
        self.tree.column("id", width=50, anchor="center")
        self.tree.column("title", width=400, anchor="w")
        self.tree.column("cat", width=120, anchor="center")
        self.tree.column("difficulty", width=120, anchor="center")
        self.tree.column("time", width=120, anchor="center")
        self.tree.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        self.scrollbar = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview, style="Flat.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 5), pady=10)

        self.btn_del = ctk.CTkButton(self, text="Удалить задачу", fg_color="#E74C3C", hover_color="#C0392B", height=40, corner_radius=10, command=self.delete_selected)
        self.btn_del.grid(row=3, column=0, padx=20, pady=(10, 30))

        self.load_tasks()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Win11.Treeview", background="#2B2B2B", foreground="white", fieldbackground="#2B2B2B", rowheight=45, font=("Segoe UI", 11), borderwidth=0)
        style.configure("Win11.Treeview.Heading", background="#383838", foreground="white", relief="flat", font=("Segoe UI", 12, "bold"))
        style.map("Win11.Treeview", background=[('selected', '#3A3A3A')], foreground=[('selected', "#3498DB")])
        style.configure("Flat.Vertical.TScrollbar", gripcount=0, background="#404040", darkcolor="#2B2B2B", lightcolor="#2B2B2B", troughcolor="#2B2B2B", bordercolor="#2B2B2B", arrowsize=1)

    def get_difficulty(self, minutes):
        """Определение сложности на основе времени"""
        if minutes <= 45:
            return "Легкая"
        elif minutes <= 180:
            return "Средняя"
        else:
            return "Тяжелая"

    def format_time(self, minutes):
        if minutes >= 60:
            hours = minutes / 60
            return f"{hours:.1f} ч"
        return f"{minutes} мин"

    def add_task(self):
        title = self.entry.get().strip()
        if not title: return
        self.btn_add.configure(state="disabled", text="Анализ...")
        self.update()
        try:
            cat = self.ai.get_category(title)
            time = self.ai.estimate_time(title)
            self.db.add_task(title, cat, time)
            self.load_tasks()
            self.entry.delete(0, 'end')
        finally:
            self.btn_add.configure(state="normal", text="Добавить")

    def load_tasks(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        for row in self.db.get_all():
            tid, title, cat, time_min = row
            diff = self.get_difficulty(time_min)
            formatted_time = self.format_time(time_min)
            # Вставляем данные в правильном порядке столбцов
            self.tree.insert("", "end", values=(tid, title, cat, diff, formatted_time))

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel: return
        tid = self.tree.item(sel[0])['values'][0]
        self.db.delete(tid)
        self.load_tasks()

if __name__ == "__main__":
    app = DesktopApp()
    app.mainloop()