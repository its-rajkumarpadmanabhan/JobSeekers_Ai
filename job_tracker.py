import requests
from bs4 import BeautifulSoup
import sqlite3
import webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import threading
import time
import urllib.parse

DB = "jobs.db"

def init_db():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS jobs(
        id TEXT PRIMARY KEY, title TEXT, link TEXT,
        visited INTEGER DEFAULT 0, first_seen TEXT)""")
    conn.commit()
    conn.close()

def fetch_jobs(query, location=""):
    search_query = f"{query} {location} jobs site:indeed.com OR site:linkedin.com/jobs OR site:naukri.com"
    url = "https://www.google.com/search?q=" + urllib.parse.quote(search_query)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

    try:
        r = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        print("Fetch error:", e)
        return []

    jobs = []
    for g in soup.select("div.g, div.tF2Cxc"):
        a_tag = g.select_one("a")
        h3_tag = g.select_one("h3")
        if not a_tag or not h3_tag:
            continue
        link = a_tag.get("href", "")
        title = h3_tag.get_text(strip=True)
        if not link.startswith("http"):
            continue
        job_id = link
        jobs.append({"id": job_id, "title": title, "link": link})
    return jobs

def update_db(jobs):
    conn = sqlite3.connect(DB)
    new_jobs = []
    for j in jobs:
        cur = conn.execute("SELECT id FROM jobs WHERE id=?", (j["id"],))
        if cur.fetchone() is None:
            conn.execute(
                "INSERT INTO jobs(id,title,link,visited,first_seen) VALUES (?,?,?,0,?)",
                (j["id"], j["title"], j["link"], datetime.now().isoformat())
            )
            new_jobs.append(j)
    conn.commit()
    conn.close()
    return new_jobs

def get_all_jobs():
    conn = sqlite3.connect(DB)
    cur = conn.execute("SELECT id,title,link,visited FROM jobs ORDER BY first_seen DESC")
    rows = cur.fetchall()
    conn.close()
    return rows

def mark_visited(job_id):
    conn = sqlite3.connect(DB)
    conn.execute("UPDATE jobs SET visited=1 WHERE id=?", (job_id,))
    conn.commit()
    conn.close()


class JobApp:
    def __init__(self, root, query, location):
        self.root = root
        self.query = query
        self.location = location
        self.root.title("Job Vacancy Tracker (Google Search)")
        self.root.geometry("900x500")

        self.tree = ttk.Treeview(root, columns=("title", "link"), show="headings")
        self.tree.heading("title", text="Job Title")
        self.tree.heading("link", text="Link")
        self.tree.column("title", width=400)
        self.tree.column("link", width=450)
        self.tree.pack(fill="both", expand=True)

        self.tree.tag_configure("visited", foreground="purple")
        self.tree.tag_configure("new", foreground="green")

        self.links = {}
        self.tree.bind("<Double-1>", self.on_click)

        self.refresh_button = tk.Button(root, text="Refresh Now", command=self.refresh)
        self.refresh_button.pack(pady=5)

        self.status = tk.Label(root, text="Starting...")
        self.status.pack()

        self.refresh()
        self.start_auto_refresh()

    def refresh(self):
        jobs = fetch_jobs(self.query, self.location)
        new_jobs = update_db(jobs)
        self.load_table()
        self.status.config(text=f"Last updated: {datetime.now().strftime('%H:%M:%S')} | Found: {len(jobs)} | New: {len(new_jobs)}")

    def load_table(self):
        self.tree.delete(*self.tree.get_children())
        self.links.clear()
        rows = get_all_jobs()
        for r in rows:
            job_id, title, link, visited = r
            tag = "visited" if visited else "new"
            item = self.tree.insert("", "end", values=(title, link), tags=(tag,))
            self.links[item] = (job_id, link)

    def on_click(self, event):
        item = self.tree.selection()
        if not item:
            return
        item = item[0]
        if item in self.links:
            job_id, link = self.links[item]
            webbrowser.open(link)
            mark_visited(job_id)
            self.tree.item(item, tags=("visited",))

    def start_auto_refresh(self, interval=300):
        def loop():
            while True:
                time.sleep(interval)
                self.refresh()
        threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    init_db()
    query = input("Enter job position (e.g. python developer): ").strip()
    location = input("Enter location (optional, press enter to skip): ").strip()
    root = tk.Tk()
    app = JobApp(root, query, location)
    root.mainloop()
    