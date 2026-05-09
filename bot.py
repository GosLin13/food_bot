import json
import re
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from config import BOT_TOKEN, PRODUCTS_FILE
from db import init_db, add_user, add_meal, get_today_stats, get_last_meals, delete_last_meal

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
    PRODUCTS = json.load(f)

def normalize_name(text: str) -> str:
    return text.lower().strip()

def find_product(name: str):
    name = normalize_name(name)
    if name in PRODUCTS:
        return name, PRODUCTS[name]
    for k in PRODUCTS:
        if k in name or name in k:
            return k, PRODUCTS[k]
    return None, None

def parse_quantity_and_name(item: str):
    item = item.strip().lower()
    m = re.match(r"^(\d+(?:[.,]\d+)?)\s+(.+)$", item)
    if m:
        qty = float(m.group(1).replace(",", "."))
        name = m.group(2).strip()
    else:
        qty = 1.0
        name = item
    return qty, name

def calc_item(qty: float, name: str):
    key, product = find_product(name)
    if not product:
        return None, None
    unit = product.get("unit", "100g")
    if unit == "100g":
        factor = qty / 100.0
    else:
        factor = qty
    return key, {
        "kcal": product["kcal"] * factor,
        "p": product["p"] * factor,
        "f": product["f"] * factor,
        "c": product["c"] * factor
    }

def parse_food_text(text: str):
    text = text.strip()
    if "-" in text:
        meal_time, items_text = text.split("-", 1)
        meal_time = meal_time.strip()
        items_text = items_text.strip()
    else:
        meal_time = "приём пищи"
        items_text = text

    items = [x.strip() for x in items_text.split(",") if x.strip()]
    total = {"kcal": 0.0, "p": 0.0, "f": 0.0, "c": 0.0}
    unknown = []

    for item in items:
        qty, name = parse_quantity_and_name(item)
        key, vals = calc_item(qty, name)
        if not vals:
            unknown.append(item)
            continue
        total["kcal"] += vals["kcal"]
        total["p"] += vals["p"]
        total["f"] += vals["f"]
        total["c"] += vals["c"]

    return meal_time, items_text, total, unknown

@dp.message(Command("start"))
async def start(message: Message):
    await add_user(message.from_user.id, message.from_user.username)
    await message.answer(
        "Привет. Я бот для учёта еды.\n\n"
        "Команды:\n"
        "/add\n"
        "/today\n"
        "/history\n"
        "/delete\n"
        "/help"
    )

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "Формат добавления:\n"
        "<code>/add утро - 2 яйца, кофе, хлеб</code>\n\n"
        "Если продукт указан без числа, бот считает 1 порцию.\n"
        "Для продуктов из базы можно расширять products.json."
    )

@dp.message(Command("add"))
async def add_cmd(message: Message):
    await add_user(message.from_user.id, message.from_user.username)
    text = message.text or ""
    payload = text[len("/add"):].strip()
    if not payload:
        await message.answer("Напиши так:\n<code>/add утро - 2 яйца, кофе, хлеб</code>")
        return

    meal_time, items_text, total, unknown = parse_food_text(payload)
    await add_meal(
        message.from_user.id,
        meal_time,
        items_text,
        total["kcal"],
        total["p"],
        total["f"],
        total["c"]
    )

    reply = (
        f"Добавлено: <b>{meal_time}</b>\n"
        f"{items_text}\n\n"
        f"КБЖУ: {total['kcal']:.0f} ккал, "
        f"Б {total['p']:.1f}, Ж {total['f']:.1f}, У {total['c']:.1f}"
    )
    if unknown:
        reply += "\n\nНе распознано: " + ", ".join(unknown)
    await message.answer(reply)

@dp.message(Command("today"))
async def today_cmd(message: Message):
    await add_user(message.from_user.id, message.from_user.username)
    kcal, p, f, c = await get_today_stats(message.from_user.id)
    await message.answer(
        f"Статистика за сегодня:\n"
        f"Калории: {kcal:.0f}\n"
        f"Белки: {p:.1f}\n"
        f"Жиры: {f:.1f}\n"
        f"Углеводы: {c:.1f}"
    )

@dp.message(Command("history"))
async def history_cmd(message: Message):
    rows = await get_last_meals(message.from_user.id, limit=10)
    if not rows:
        await message.answer("Пока нет записей.")
        return

    lines = []
    for meal_time, text, kcal, p, f, c, created_at in rows:
        lines.append(
            f"<b>{meal_time}</b>: {text}\n"
            f"{kcal:.0f} ккал | Б {p:.1f} Ж {f:.1f} У {c:.1f}"
        )
    await message.answer("\n\n".join(lines))

@dp.message(Command("delete"))
async def delete_cmd(message: Message):
    ok = await delete_last_meal(message.from_user.id)
    await message.answer("Последняя запись удалена." if ok else "Удалять нечего.")

@dp.message(F.text)
async def fallback(message: Message):
    await message.answer("Используй /add, /today, /history, /delete или /help.")

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())