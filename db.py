import aiosqlite
from datetime import datetime, date
from config import DB_PATH

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY,
            username TEXT,
            created_at TEXT NOT NULL
        )
        """)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER NOT NULL,
            meal_time TEXT NOT NULL,
            text TEXT NOT NULL,
            calories REAL NOT NULL,
            protein REAL NOT NULL,
            fat REAL NOT NULL,
            carbs REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (telegram_id) REFERENCES users (telegram_id)
        )
        """)
        await db.commit()

async def add_user(telegram_id: int, username: str | None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (telegram_id, username, created_at) VALUES (?, ?, ?)",
            (telegram_id, username or "", datetime.now().isoformat())
        )
        await db.commit()

async def add_meal(telegram_id: int, meal_time: str, text: str, kcal: float, p: float, f: float, c: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO meals (telegram_id, meal_time, text, calories, protein, fat, carbs, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (telegram_id, meal_time, text, kcal, p, f, c, datetime.now().isoformat()))
        await db.commit()

async def get_today_stats(telegram_id: int):
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT COALESCE(SUM(calories),0), COALESCE(SUM(protein),0),
                   COALESCE(SUM(fat),0), COALESCE(SUM(carbs),0)
            FROM meals
            WHERE telegram_id = ? AND date(created_at) = ?
        """, (telegram_id, today))
        row = await cur.fetchone()
        return row

async def get_last_meals(telegram_id: int, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT meal_time, text, calories, protein, fat, carbs, created_at
            FROM meals
            WHERE telegram_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (telegram_id, limit))
        return await cur.fetchall()

async def delete_last_meal(telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT id FROM meals
            WHERE telegram_id = ?
            ORDER BY id DESC
            LIMIT 1
        """, (telegram_id,))
        row = await cur.fetchone()
        if not row:
            return False
        await db.execute("DELETE FROM meals WHERE id = ?", (row[0],))
        await db.commit()
        return True