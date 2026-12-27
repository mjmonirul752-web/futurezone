"""
seed.py - one-time setup for Future Zone.
Creates the SQLite DB (futurezone.db) with all tables, 3 sample tasks,
default settings, and the admin account (mobile 01700000000, password admin123).
Run once:  python seed.py   (re-running skips if DB already exists)
"""
import os
import sys
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "futurezone.db")

if os.path.exists(DB_PATH):
    print("futurezone.db already exists - nothing to do. "
          "Delete it first if you want a fresh start.")
    sys.exit(0)

db = sqlite3.connect(DB_PATH)
c = db.cursor()

c.executescript("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    mobile TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    is_admin INTEGER DEFAULT 0,
    active INTEGER DEFAULT 1,
    balance REAL DEFAULT 0,
    total_earned REAL DEFAULT 0,
    referral_code TEXT UNIQUE,
    referred_by INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    reward REAL NOT NULL,
    active INTEGER DEFAULT 1
);
CREATE TABLE completed_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    task_id INTEGER REFERENCES tasks(id),
    date TEXT,
    UNIQUE(user_id, task_id, date)
);
CREATE TABLE requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    type TEXT,              -- deposit / withdraw
    amount REAL,
    method TEXT,            -- bkash / nagad / rocket
    detail TEXT,            -- trx id for deposit, account no for withdraw
    status TEXT DEFAULT 'pending',  -- pending / approved / rejected
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    type TEXT,              -- task / bonus / deposit / withdraw / adjust
    amount REAL,
    note TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
""")

# 3 sample tasks
c.executemany("INSERT INTO tasks (title, description, reward) "
              "VALUES (?,?,?)", [
    ("দৈনিক চেক-ইন", "প্রতিদিন অ্যাপে লগইন করে এই টাস্কটি সম্পন্ন করুন।", 2),
    ("টেলিগ্রাম চ্যানেল জয়েন", "আমাদের অফিসিয়াল টেলিগ্রাম চ্যানেলে জয়েন "
     "হয়ে স্ক্রিনশট অ্যাডমিনকে পাঠান।", 5),
    ("ভিডিও দেখুন", "দেওয়া ভিডিওটি সম্পূর্ণ দেখে টাস্ক সম্পন্ন করুন।", 3),
])

# default settings (placeholder payment numbers - change in Admin Settings)
c.executemany("INSERT INTO settings (key, value) VALUES (?,?)", [
    ("site_name", "Future Zone"),
    ("bkash_number", "01XXXXXXXXX"),   # আপনার বিকাশ নম্বর বসান
    ("nagad_number", "01XXXXXXXXX"),   # আপনার নগদ নম্বর বসান
    ("rocket_number", "01XXXXXXXXX"),  # আপনার রকেট নম্বর বসান
    ("telegram_link", "https://t.me/"),
    ("facebook_link", "https://facebook.com/"),
    ("youtube_link", "https://youtube.com/"),
])

# admin account: mobile 01700000000, password admin123
c.execute("INSERT INTO users (name, mobile, password, is_admin, "
          "referral_code) VALUES (?,?,?,1,?)",
          ("Sanny Leone", "01700000000",
           generate_password_hash("admin123"), "FZ-ADMIN"))
db.commit()
db.close()
print("futurezone.db created with sample tasks, settings and admin "
      "(01700000000 / admin123).")
