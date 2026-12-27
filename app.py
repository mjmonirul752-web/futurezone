"""
Future Zone - a multi-user earning/work website (Flask + SQLite).
Owner: Sanny Leone. Audience: Bangladesh. All UI text in Bengali.
Sections: config -> db helpers -> auth -> home -> tasks -> wallet -> network
          -> leaderboard -> profile -> admin -> run.
"""
import os
import sqlite3
import secrets
import datetime
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, g)
from werkzeug.security import generate_password_hash, check_password_hash

# ------------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "futurezone.db")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
MIN_DEPOSIT = 100     # minimum deposit in Taka
MIN_WITHDRAW = 200    # minimum withdrawal in Taka
REFERRAL_BONUS = 10   # bonus for referrer when someone signs up with a code

app = Flask(__name__)
app.secret_key = SECRET_KEY


# ------------------------------------------------------------------
# DATABASE HELPERS
# ------------------------------------------------------------------
def get_db():
    """Open one SQLite connection per request, rows as dicts."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    """Run a SELECT (or other) with parameterized args."""
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def run(sql, args=()):
    """Run INSERT/UPDATE/DELETE and commit."""
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def setting(name, default=""):
    """Read a value from the settings table."""
    row = query("SELECT value FROM settings WHERE key=?", (name,), one=True)
    return row["value"] if row else default


def csrf_token():
    """Hidden-token CSRF-lite: one random token per session."""
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


@app.context_processor
def inject_globals():
    """Make these available in every template."""
    return {
        "csrf_token": csrf_token(),
        "site_name": setting("site_name", "Future Zone"),
        "bkash": setting("bkash_number", "01XXXXXXXXX"),
        "nagad": setting("nagad_number", "01XXXXXXXXX"),
        "rocket": setting("rocket_number", "01XXXXXXXXX"),
        "telegram": setting("telegram_link", "#"),
        "facebook": setting("facebook_link", "#"),
        "youtube": setting("youtube_link", "#"),
    }


def csrf_protect():
    """Reject POST requests whose token does not match the session token."""
    if request.method == "POST":
        token = request.form.get("_csrf", "")
        if not token or token != session.get("_csrf"):
            flash("সেশন এক্সপায়ার্ড হয়েছে, আবার চেষ্টা করুন।", "error")
            return False
    return True


# ------------------------------------------------------------------
# AUTH DECORATORS
# ------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            flash("আগে লগইন করুন।", "error")
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        u = query("SELECT * FROM users WHERE id=?", (session["user_id"],), one=True)
        if not u or not u["is_admin"]:
            flash("শুধুমাত্র অ্যাডমিনের জন্য।", "error")
            return redirect(url_for("home"))
        return f(*a, **kw)
    return wrapper


def current_user():
    return query("SELECT * FROM users WHERE id=?",
                 (session["user_id"],), one=True)


def new_referral_code():
    """Unique FZ-XXXXXX code per user."""
    while True:
        code = "FZ-" + secrets.token_hex(3).upper()
        if not query("SELECT id FROM users WHERE referral_code=?",
                     (code,), one=True):
            return code


# ------------------------------------------------------------------
# AUTH ROUTES
# ------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not csrf_protect():
            return redirect(url_for("register"))
        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        password = request.form.get("password", "").strip()
        ref_code = request.form.get("referral_code", "").strip().upper()
        if not (name and mobile and password):
            flash("সব ঘর পূরণ করুন।", "error")
            return redirect(url_for("register"))
        if query("SELECT id FROM users WHERE mobile=?", (mobile,), one=True):
            flash("এই মোবাইল নম্বর আগেই ব্যবহার হয়েছে।", "error")
            return redirect(url_for("register"))
        # optional referral bonus
        referrer = None
        if ref_code:
            referrer = query("SELECT * FROM users WHERE referral_code=?",
                             (ref_code,), one=True)
        uid = run("INSERT INTO users (name, mobile, password, referral_code,"
                  " referred_by, balance) VALUES (?,?,?,?,?,?)",
                  (name, mobile, generate_password_hash(password),
                   new_referral_code(),
                   referrer["id"] if referrer else None, 0))
        if referrer:
            run("UPDATE users SET balance = balance + ?, "
                "total_earned = total_earned + ? WHERE id=?",
                (REFERRAL_BONUS, REFERRAL_BONUS, referrer["id"]))
            run("INSERT INTO transactions (user_id, type, amount, note) "
                "VALUES (?,?,?,?)",
                (referrer["id"], "bonus", REFERRAL_BONUS,
                 "রেফারেল বোনাস"))
        # very first registered user becomes admin automatically
        total = query("SELECT COUNT(*) AS c FROM users", one=True)["c"]
        if total == 1:
            run("UPDATE users SET is_admin=1 WHERE id=?", (uid,))
        session["user_id"] = uid
        flash("স্বাগতম! একাউন্ট তৈরি হয়েছে।", "success")
        return redirect(url_for("home"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not csrf_protect():
            return redirect(url_for("login"))
        mobile = request.form.get("mobile", "").strip()
        password = request.form.get("password", "").strip()
        u = query("SELECT * FROM users WHERE mobile=?", (mobile,), one=True)
        if u and check_password_hash(u["password"], password):
            if not u["active"]:
                flash("আপনার একাউন্ট বন্ধ করা হয়েছে।", "error")
                return redirect(url_for("login"))
            session["user_id"] = u["id"]
            return redirect(url_for("admin_dashboard" if u["is_admin"]
                                    else "home"))
        flash("মোবাইল নম্বর বা পাসওয়ার্ড ভুল।", "error")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------
# HOME
# ------------------------------------------------------------------
@app.route("/")
@login_required
def home():
    u = current_user()
    today = datetime.date.today().isoformat()
    tasks = query("SELECT * FROM tasks WHERE active=1 ORDER BY id")
    done = {r["task_id"] for r in query(
        "SELECT task_id FROM completed_tasks WHERE user_id=? AND date=?",
        (u["id"], today))}
    referral_count = query("SELECT COUNT(*) AS c FROM users "
                          "WHERE referred_by=?", (u["id"],),
                          one=True)["c"]
    return render_template("home.html", user=u, tasks=tasks,
                           done=done, referral_count=referral_count)


@app.route("/task/<int:task_id>/complete", methods=["POST"])
@login_required
def complete_task(task_id):
    if not csrf_protect():
        return redirect(url_for("home"))
    u = current_user()
    task = query("SELECT * FROM tasks WHERE id=? AND active=1",
                 (task_id,), one=True)
    today = datetime.date.today().isoformat()
    if not task:
        flash("টাস্কটি পাওয়া যায়নি।", "error")
    elif query("SELECT id FROM completed_tasks WHERE user_id=? AND task_id=?"
               " AND date=?", (u["id"], task_id, today), one=True):
        flash("এই টাস্কটি আজ ইতিমধ্যে সম্পন্ন করেছেন।", "error")
    else:
        run("INSERT INTO completed_tasks (user_id, task_id, date) "
            "VALUES (?,?,?)", (u["id"], task_id, today))
        run("UPDATE users SET balance=balance+?, total_earned=total_earned+? "
            "WHERE id=?", (task["reward"], task["reward"], u["id"]))
        run("INSERT INTO transactions (user_id, type, amount, note) "
            "VALUES (?,?,?,?)", (u["id"], "task", task["reward"],
                                 "টাস্ক: " + task["title"]))
        flash(f"🎉 অভিনন্দন! +৳{task['reward']} যোগ হয়েছে।", "success")
    return redirect(url_for("home"))


# ------------------------------------------------------------------
# WALLET
# ------------------------------------------------------------------
@app.route("/wallet")
@login_required
def wallet():
    u = current_user()
    txs = query("SELECT * FROM transactions WHERE user_id=? "
                "ORDER BY id DESC LIMIT 50", (u["id"],))
    reqs = query("SELECT * FROM requests WHERE user_id=? "
                 "ORDER BY id DESC LIMIT 30", (u["id"],))
    return render_template("wallet.html", user=u, txs=txs, reqs=reqs,
                           min_deposit=MIN_DEPOSIT,
                           min_withdraw=MIN_WITHDRAW)


@app.route("/wallet/deposit", methods=["POST"])
@login_required
def deposit():
    if not csrf_protect():
        return redirect(url_for("wallet"))
    try:
        amount = float(request.form.get("amount", 0))
    except ValueError:
        amount = 0
    method = request.form.get("method", "").strip()
    txid = request.form.get("txid", "").strip()
    if amount < MIN_DEPOSIT or not method or not txid:
        flash(f"সঠিক তথ্য দিন। সর্বনিম্ন ডিপোজিট ৳{MIN_DEPOSIT}।", "error")
    else:
        run("INSERT INTO requests (user_id, type, amount, method, detail, "
            "status) VALUES (?,?,?,?,?,?)",
            (session["user_id"], "deposit", amount, method, txid, "pending"))
        flash("ডিপোজিট রিকোয়েস্ট পাঠানো হয়েছে। অ্যাডমিন অনুমোদনের "
              "অপেক্ষায় থাকুন।", "success")
    return redirect(url_for("wallet"))


@app.route("/wallet/withdraw", methods=["POST"])
@login_required
def withdraw():
    if not csrf_protect():
        return redirect(url_for("wallet"))
    u = current_user()
    try:
        amount = float(request.form.get("amount", 0))
    except ValueError:
        amount = 0
    method = request.form.get("method", "").strip()
    account = request.form.get("account", "").strip()
    if amount < MIN_WITHDRAW:
        flash(f"সর্বনিম্ন উইথড্র ৳{MIN_WITHDRAW}।", "error")
    elif amount > u["balance"]:
        flash("আপনার ব্যালেন্স যথেষ্ট নয়।", "error")
    elif not method or not account:
        flash("পেমেন্ট মেথড ও একাউন্ট নম্বর দিন।", "error")
    else:
        run("INSERT INTO requests (user_id, type, amount, method, detail, "
            "status) VALUES (?,?,?,?,?,?)",
            (session["user_id"], "withdraw", amount, method, account,
             "pending"))
        flash("উইথড্র রিকোয়েস্ট পাঠানো হয়েছে।", "success")
    return redirect(url_for("wallet"))


# ------------------------------------------------------------------
# NETWORK (referral)
# ------------------------------------------------------------------
@app.route("/network")
@login_required
def network():
    u = current_user()
    referral_count = query("SELECT COUNT(*) AS c FROM users "
                          "WHERE referred_by=?", (u["id"],),
                          one=True)["c"]
    team = query("SELECT id, name, created_at FROM users WHERE referred_by=?"
                 " ORDER BY id DESC", (u["id"],))
    return render_template("network.html", user=u, team=team,
                           referral_count=referral_count,
                           bonus=REFERRAL_BONUS)


# ------------------------------------------------------------------
# LEADERBOARD
# ------------------------------------------------------------------
@app.route("/leaderboard")
@login_required
def leaderboard():
    top = query("SELECT id, name, total_earned FROM users "
                "WHERE active=1 ORDER BY total_earned DESC LIMIT 10")
    return render_template("leaderboard.html", top=top)


# ------------------------------------------------------------------
# PROFILE
# ------------------------------------------------------------------
@app.route("/profile")
@login_required
def profile():
    u = current_user()
    referral_count = query("SELECT COUNT(*) AS c FROM users "
                          "WHERE referred_by=?", (u["id"],),
                          one=True)["c"]
    return render_template("profile.html", user=u,
                           referral_count=referral_count)


@app.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    if not csrf_protect():
        return redirect(url_for("profile"))
    u = current_user()
    old = request.form.get("old_password", "")
    new = request.form.get("new_password", "")
    if not check_password_hash(u["password"], old):
        flash("পুরোনো পাসওয়ার্ড ভুল।", "error")
    elif len(new) < 5:
        flash("নতুন পাসওয়ার্ড কমপক্ষে ৫ অক্ষরের হতে হবে।", "error")
    else:
        run("UPDATE users SET password=? WHERE id=?",
            (generate_password_hash(new), u["id"]))
        flash("পাসওয়ার্ড বদলানো হয়েছে।", "success")
    return redirect(url_for("profile"))


# ------------------------------------------------------------------
# ADMIN: DASHBOARD + TASKS
# ------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    stats = query("SELECT COUNT(*) AS users, "
                  "COALESCE(SUM(balance),0) AS held FROM users",
                  one=True)
    pend_d = query("SELECT COUNT(*) AS c, COALESCE(SUM(amount),0) AS t FROM "
                   "requests WHERE type='deposit' AND status='pending'",
                   one=True)
    pend_w = query("SELECT COUNT(*) AS c, COALESCE(SUM(amount),0) AS t FROM "
                   "requests WHERE type='withdraw' AND status='pending'",
                   one=True)
    return render_template("admin/dashboard.html", stats=stats,
                           pend_d=pend_d, pend_w=pend_w)


@app.route("/admin/tasks")
@admin_required
def admin_tasks():
    tasks = query("SELECT * FROM tasks ORDER BY id")
    return render_template("admin/tasks.html", tasks=tasks)


@app.route("/admin/tasks/save", methods=["POST"])
@admin_required
def admin_task_save():
    if not csrf_protect():
        return redirect(url_for("admin_tasks"))
    tid = request.form.get("id", "").strip()
    title = request.form.get("title", "").strip()
    desc = request.form.get("description", "").strip()
    try:
        reward = float(request.form.get("reward", 0))
    except ValueError:
        reward = 0
    active = 1 if request.form.get("active") else 0
    if not title or reward <= 0:
        flash("টাইটেল ও সঠিক রিওয়ার্ড দিন।", "error")
    elif tid:  # update existing
        run("UPDATE tasks SET title=?, description=?, reward=?, active=? "
            "WHERE id=?", (title, desc, reward, active, tid))
        flash("টাস্ক আপডেট হয়েছে।", "success")
    else:
        run("INSERT INTO tasks (title, description, reward, active) "
            "VALUES (?,?,?,?)", (title, desc, reward, active))
        flash("নতুন টাস্ক যোগ হয়েছে।", "success")
    return redirect(url_for("admin_tasks"))


@app.route("/admin/tasks/<int:tid>/delete", methods=["POST"])
@admin_required
def admin_task_delete(tid):
    if not csrf_protect():
        return redirect(url_for("admin_tasks"))
    run("DELETE FROM tasks WHERE id=?", (tid,))
    flash("টাস্ক মুছে ফেলা হয়েছে।", "success")
    return redirect(url_for("admin_tasks"))


# ------------------------------------------------------------------
# ADMIN: REQUESTS (deposits / withdrawals)
# ------------------------------------------------------------------
@app.route("/admin/requests")
@admin_required
def admin_requests():
    reqs = query("SELECT r.*, u.name, u.mobile FROM requests r "
                 "JOIN users u ON u.id = r.user_id "
                 "ORDER BY CASE r.status WHEN 'pending' THEN 0 ELSE 1 END, "
                 "r.id DESC")
    return render_template("admin/requests.html", reqs=reqs)


@app.route("/admin/requests/<int:rid>/<string:action>", methods=["POST"])
@admin_required
def admin_request_action(rid, action):
    if not csrf_protect():
        return redirect(url_for("admin_requests"))
    r = query("SELECT * FROM requests WHERE id=?", (rid,), one=True)
    if not r or r["status"] != "pending" or action not in ("approve",
                                                           "reject"):
        flash("রিকোয়েস্টটি আর পেন্ডিং নয়।", "error")
        return redirect(url_for("admin_requests"))
    if action == "approve":
        if r["type"] == "deposit":
            run("UPDATE users SET balance=balance+? WHERE id=?",
                (r["amount"], r["user_id"]))
            run("INSERT INTO transactions (user_id,type,amount,note) "
                "VALUES (?,?,?,?)", (r["user_id"], "deposit", r["amount"],
                                     "ডিপোজিট অনুমোদিত"))
        else:  # withdraw: deduct balance
            u = query("SELECT * FROM users WHERE id=?",
                      (r["user_id"],), one=True)
            if u and u["balance"] >= r["amount"]:
                run("UPDATE users SET balance=balance-? WHERE id=?",
                    (r["amount"], r["user_id"]))
                run("INSERT INTO transactions (user_id,type,amount,note) "
                    "VALUES (?,?,?,?)", (r["user_id"], "withdraw",
                                         -r["amount"], "উইথড্র অনুমোদিত"))
            else:
                flash("ইউজারের ব্যালেন্স যথেষ্ট নয়।", "error")
                return redirect(url_for("admin_requests"))
        run("UPDATE requests SET status='approved' WHERE id=?", (rid,))
        flash("অনুমোদিত হয়েছে।", "success")
    else:
        run("UPDATE requests SET status='rejected' WHERE id=?", (rid,))
        flash("বাতিল করা হয়েছে।", "success")
    return redirect(url_for("admin_requests"))


# ------------------------------------------------------------------
# ADMIN: USERS
# ------------------------------------------------------------------
@app.route("/admin/users")
@admin_required
def admin_users():
    users = query("SELECT u.*, (SELECT COUNT(*) FROM users t "
                  "WHERE t.referred_by = u.id) AS refs FROM users u "
                  "ORDER BY u.id")
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/<int:uid>/toggle", methods=["POST"])
@admin_required
def admin_user_toggle(uid):
    if not csrf_protect():
        return redirect(url_for("admin_users"))
    if uid == session["user_id"]:
        flash("নিজেকে বন্ধ করা যাবে না।", "error")
    else:
        run("UPDATE users SET active = 1 - active WHERE id=?", (uid,))
        flash("ইউজারের স্ট্যাটাস বদলানো হয়েছে।", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:uid>/adjust", methods=["POST"])
@admin_required
def admin_user_adjust(uid):
    if not csrf_protect():
        return redirect(url_for("admin_users"))
    try:
        amount = float(request.form.get("amount", 0))
    except ValueError:
        amount = 0
    run("UPDATE users SET balance = balance + ? WHERE id=?", (amount, uid))
    run("INSERT INTO transactions (user_id,type,amount,note) "
        "VALUES (?,?,?,?)", (uid, "adjust", amount, "অ্যাডমিন অ্যাডজাস্টমেন্ট"))
    flash("ব্যালেন্স পরিবর্তন হয়েছে।", "success")
    return redirect(url_for("admin_users"))


# ------------------------------------------------------------------
# ADMIN: SETTINGS
# ------------------------------------------------------------------
@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def admin_settings():
    if request.method == "POST":
        if not csrf_protect():
            return redirect(url_for("admin_settings"))
        keys = ["site_name", "bkash_number", "nagad_number",
                "rocket_number", "telegram_link", "facebook_link",
                "youtube_link"]
        for k in keys:
            v = request.form.get(k, "").strip()
            run("INSERT INTO settings (key, value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (k, v))
        flash("সেটিংস সেভ হয়েছে।", "success")
        return redirect(url_for("admin_settings"))
    values = {r["key"]: r["value"]
              for r in query("SELECT key, value FROM settings")}
    return render_template("admin/settings.html", values=values)


# ------------------------------------------------------------------
# RUN
# ------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT",
                                                                 5000)))
