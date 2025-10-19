import asyncio
import json
import os
import re
from typing import Optional

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

# load env
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN не найден в .env")

# import google helper (см. предыдущие инструкции)
import google_api

# init bot & dispatcher
bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

# load buildings
BUILDINGS_FILE = "buildings.json"
if not os.path.exists(BUILDINGS_FILE):
    raise RuntimeError(f"{BUILDINGS_FILE} не найден. Создай файл с корпусами (buildings.json).")

with open(BUILDINGS_FILE, "r", encoding="utf-8") as f:
    BUILDINGS = json.load(f)


# ------------------ utilities ------------------
def get_building_by_id(bid: int) -> Optional[dict]:
    for b in BUILDINGS:
        try:
            if int(b.get("id")) == int(bid):
                return b
        except Exception:
            continue
    return None


def find_nearest_building(user_lat: float, user_lon: float) -> Optional[dict]:
    best = None
    nearest = None
    for b in BUILDINGS:
        try:
            lat = float(b.get("lat"))
            lon = float(b.get("lon"))
        except Exception:
            continue
        d2 = (user_lat - lat) ** 2 + (user_lon - lon) ** 2
        if best is None or d2 < best:
            best = d2
            nearest = b
    return nearest


def strip_html_tags(s: str) -> str:
    if not s:
        return ""
    text = re.sub(r"<[^>]+>", "", s)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return text.strip()


# ------------------ handlers ------------------
@dp.message(Command(commands=["start", "help"]))
async def cmd_start(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Отправить локацию", request_location=True)],
            [KeyboardButton(text="/buildings")],
        ],
        resize_keyboard=True,
    )
    await message.answer(
        "Привет! Пришли свою локацию (кнопка «Отправить локацию») — я предложу ближайший корпус и построю маршрут.",
        reply_markup=kb,
    )


@dp.message(Command(commands=["buildings"]))
async def cmd_buildings(message: Message):
    lines = []
    for b in BUILDINGS:
        lines.append(f"{b.get('id')}. {b.get('name')}")
    await message.answer("Список корпусов:\n" + "\n".join(lines))


@dp.message(F.location)
async def handle_location(message: Message):
    if not message.location:
        await message.reply("Локация не найдена. Пожалуйста, отправь свою геопозицию через кнопку 'Отправить локацию'.")
        return
    
    # Обработка пришедшей локации
    user_lat = message.location.latitude
    user_lon = message.location.longitude

    nearest = find_nearest_building(user_lat, user_lon)
    if not nearest:
        await message.reply("Координаты корпусов не заполнены в buildings.json.")
        return

    # Запрос маршрута у Google Directions
    try:
        resp = google_api.get_directions(
            origin_lat=user_lat,
            origin_lon=user_lon,
            dest_lat=float(nearest["lat"]),
            dest_lon=float(nearest["lon"]),
            mode="walking",
        )
    except Exception as e:
        await message.reply(f"Ошибка при запросе маршрута: {e}")
        return

    status = resp.get("status")
    if status != "OK":
        await message.reply(f"Directions API вернул: {status}")
        return

    route = resp["routes"][0]
    overview_polyline = route.get("overview_polyline", {}).get("points")
    leg = route.get("legs", [])[0]
    distance_text = leg.get("distance", {}).get("text", "—")
    duration_text = leg.get("duration", {}).get("text", "—")

    # формируем краткие шаги (макс 8)
    steps_texts = []
    for step in leg.get("steps", [])[:8]:
        instr = strip_html_tags(step.get("html_instructions", ""))
        dist = step.get("distance", {}).get("text", "")
        if instr:
            steps_texts.append(f"{instr} ({dist})")

    caption = f"Маршрут до {nearest.get('name')}\nРасстояние: {distance_text}, время: {duration_text}\n\nКраткие шаги:\n"
    caption += "\n".join(steps_texts) if steps_texts else "Инструкции недоступны."

    # Формируем static map URL, если available
    map_url = None
    if overview_polyline:
        try:
            map_url = google_api.build_static_map_url(
                polyline_enc=overview_polyline,
                origin=(user_lat, user_lon),
                dest=(float(nearest["lat"]), float(nearest["lon"])),
            )
        except Exception:
            map_url = None

    if map_url:
        await message.answer_photo(photo=map_url, caption=caption)
    else:
        await message.answer(caption)


@dp.message(F.text)
async def generic_text_handler(message: Message):
    text = (message.text or "").strip().lower()

    if text in ("ближайший", "nearest", "найти ближайший"):
        kb = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Отправить локацию", request_location=True)],
            ],
            resize_keyboard=True,
        )
        await message.answer("Пришли свою локацию, чтобы найти ближайший корпус.", reply_markup=kb)
        return

    if text.isdigit():
        b = get_building_by_id(int(text))
        if not b:
            await message.answer("Корпус с таким номером не найден.")
            return
        await message.answer(f"Вы выбрали: {b.get('name')}. Пришлите свою локацию, чтобы построить маршрут.")
        return

    # простая подсказка
    await message.answer("Используй /buildings или пришли локацию (кнопка 'Отправить локацию').")


# ------------------ run ------------------
async def main():
    try:
        print("Bot starting (aiogram 3.x)...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
