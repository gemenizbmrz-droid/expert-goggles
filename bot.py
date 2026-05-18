import asyncio
import json
import os
import random
import time
from datetime import datetime, timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ─────────────────────────────────────────────
#  НАСТРОЙКИ
# ─────────────────────────────────────────────
TOKEN = "8305188157:AAFjCZGT6-I3fpysNrdZBvRy6p-1kuHQp3c"
OWNER_ID = 8547898258
DB_FILE = "data.json"

DAILY_BONUS = 2500
BONUS_COOLDOWN = 86400  # 24 часа в секундах

# ─────────────────────────────────────────────
#  БАЗА ДАННЫХ (JSON-файл)
# ─────────────────────────────────────────────
def load_db() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def get_user(db: dict, user_id: int, username: str) -> dict:
    uid = str(user_id)
    if uid not in db:
        db[uid] = {
            "username": username or f"user_{user_id}",
            "balance": 0,
            "last_bonus": 0,
        }
    else:
        db[uid]["username"] = username or db[uid]["username"]
    return db[uid]

# ─────────────────────────────────────────────
#  УТИЛИТЫ
# ─────────────────────────────────────────────
def fmt(n: int) -> str:
    """Форматирует число с разделителями: 12500 → 12 500"""
    return f"{n:,}".replace(",", " ")

def can_get_bonus(user: dict) -> bool:
    return time.time() - user["last_bonus"] >= BONUS_COOLDOWN

def time_until_bonus(user: dict) -> str:
    remaining = BONUS_COOLDOWN - (time.time() - user["last_bonus"])
    if remaining <= 0:
        return "0ч 0м"
    h = int(remaining // 3600)
    m = int((remaining % 3600) // 60)
    return f"{h}ч {m}м"

# ─────────────────────────────────────────────
#  /start
# ─────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = load_db()
    get_user(db, user.id, user.username or user.first_name)
    save_db(db)

    text = (
        "💎 *Добро пожаловать в InterCasino!*\n\n"
        "Здесь крутятся Inter — внутренняя валюта чата.\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "📌 *Команды:*\n"
        "• `б` — баланс\n"
        "• `бонус` — забрать ежедневный бонус\n"
        "• `слоты <сумма>` — игра Слоты\n"
        "• `краш <сумма>` — игра Краш\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "Удачи! 🍀"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

# ─────────────────────────────────────────────
#  БАЛАНС  (команда "б")
# ─────────────────────────────────────────────
async def cmd_balance(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = load_db()
    u = get_user(db, user.id, user.username or user.first_name)
    save_db(db)

    name = u["username"]
    bal = u["balance"]

    bonus_text = ""
    keyboard = None
    if can_get_bonus(u):
        bonus_text = "\n\n🎁 *Доступен ежедневный бонус!*"
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🎁 Забрать 2 500 Inter", callback_data="claim_bonus")]
        ])

    text = (
        f"👤 *{name}*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"💰 Баланс: `{fmt(bal)} Inter`"
        f"{bonus_text}"
    )

    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=keyboard,
    )

# ─────────────────────────────────────────────
#  БОНУС  (команда "бонус")
# ─────────────────────────────────────────────
async def cmd_bonus(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = load_db()
    u = get_user(db, user.id, user.username or user.first_name)

    if not can_get_bonus(u):
        left = time_until_bonus(u)
        await update.message.reply_text(
            f"⏳ *Бонус уже забран!*\n\n"
            f"Следующий через: `{left}`",
            parse_mode="Markdown",
        )
        save_db(db)
        return

    u["balance"] += DAILY_BONUS
    u["last_bonus"] = time.time()
    save_db(db)

    await update.message.reply_text(
        f"🎁 *Бонус получен!*\n\n"
        f"💸 +`{fmt(DAILY_BONUS)} Inter`\n"
        f"💰 Баланс: `{fmt(u['balance'])} Inter`",
        parse_mode="Markdown",
    )

# ─────────────────────────────────────────────
#  CALLBACK — кнопка «Забрать бонус»
# ─────────────────────────────────────────────
async def callback_bonus(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    db = load_db()
    u = get_user(db, user.id, user.username or user.first_name)

    if not can_get_bonus(u):
        left = time_until_bonus(u)
        await query.edit_message_text(
            f"⏳ *Бонус уже забран!*\n\nСледующий через: `{left}`",
            parse_mode="Markdown",
        )
        save_db(db)
        return

    u["balance"] += DAILY_BONUS
    u["last_bonus"] = time.time()
    save_db(db)

    await query.edit_message_text(
        f"🎁 *Бонус получен!*\n\n"
        f"💸 +`{fmt(DAILY_BONUS)} Inter`\n"
        f"💰 Баланс: `{fmt(u['balance'])} Inter`",
        parse_mode="Markdown",
    )

# ─────────────────────────────────────────────
#  СЛОТЫ
# ─────────────────────────────────────────────
SLOT_SYMBOLS = ["💎", "🍒", "🍋", "🔔", "⭐", "💀"]
SLOT_WEIGHTS = [5, 20, 20, 20, 20, 15]   # вес каждого символа

SLOT_PAYOUTS = {
    "💎": 20,   # x20 от ставки
    "🍒": 5,
    "🍋": 4,
    "🔔": 4,
    "⭐": 6,
    "💀": 0,    # проигрыш всегда
}

def spin_slots():
    return random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)

async def cmd_slots(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = ctx.args

    if not args or not args[0].isdigit():
        await update.message.reply_text(
            "🎰 Укажи ставку: `слоты 500`",
            parse_mode="Markdown",
        )
        return

    bet = int(args[0])
    if bet < 1:
        await update.message.reply_text("❌ Минимальная ставка: 1 Inter.")
        return

    db = load_db()
    u = get_user(db, user.id, user.username or user.first_name)

    if u["balance"] < bet:
        await update.message.reply_text(
            f"❌ Недостаточно Inter!\n💰 Баланс: `{fmt(u['balance'])} Inter`",
            parse_mode="Markdown",
        )
        save_db(db)
        return

    reels = spin_slots()
    r1, r2, r3 = reels

    if r1 == r2 == r3:
        if r1 == "💀":
            # Три черепа — особый проигрыш
            win = 0
            u["balance"] -= bet
            result_emoji = "💀💀💀"
            result_text = f"*СЛИВ!* Три черепа — теряешь всё!\n💸 -{fmt(bet)} Inter"
        else:
            mult = SLOT_PAYOUTS[r1]
            win = bet * mult
            u["balance"] += win - bet
            result_emoji = "🎉"
            result_text = f"*ДЖЕКПОТ x{mult}!*\n💸 +{fmt(win - bet)} Inter"
    elif r1 == r2 or r2 == r3 or r1 == r3:
        win = int(bet * 1.5)
        u["balance"] += win - bet
        result_emoji = "✨"
        result_text = f"*Пара! x1.5*\n💸 +{fmt(win - bet)} Inter"
    else:
        win = 0
        u["balance"] -= bet
        result_emoji = "❌"
        result_text = f"*Проигрыш*\n💸 -{fmt(bet)} Inter"

    save_db(db)

    text = (
        f"🎰 *СЛОТЫ*\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"┃  {r1}  {r2}  {r3}  ┃\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"{result_emoji} {result_text}\n\n"
        f"💰 Баланс: `{fmt(u['balance'])} Inter`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

# ─────────────────────────────────────────────
#  КРАШ  (упрощённая версия без real-time)
#  Пользователь делает ставку и указывает
#  коэффициент, при котором хочет забрать.
#  Если краш случится ДО его коэф — проигрыш.
# ─────────────────────────────────────────────
def generate_crash_point() -> float:
    """Генерирует точку краша. ~15% шанс краша до 1.5x"""
    r = random.random()
    if r < 0.15:
        return round(random.uniform(1.0, 1.49), 2)
    return round(random.uniform(1.5, 20.0), 2)

async def cmd_crash(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = ctx.args

    # формат: краш <ставка> <коэф>   например: краш 500 2.5
    if len(args) < 2:
        await update.message.reply_text(
            "📈 Укажи ставку и коэффициент:\n`краш 500 2.5`\n\n"
            "Если краш случится ДО твоего коэффициента — проигрыш.",
            parse_mode="Markdown",
        )
        return

    if not args[0].isdigit():
        await update.message.reply_text("❌ Ставка должна быть числом.")
        return

    bet = int(args[0])
    try:
        target = float(args[1].replace(",", "."))
    except ValueError:
        await update.message.reply_text("❌ Коэффициент должен быть числом, например `2.5`.")
        return

    if target < 1.01:
        await update.message.reply_text("❌ Минимальный коэффициент: 1.01")
        return
    if bet < 1:
        await update.message.reply_text("❌ Минимальная ставка: 1 Inter.")
        return

    db = load_db()
    u = get_user(db, user.id, user.username or user.first_name)

    if u["balance"] < bet:
        await update.message.reply_text(
            f"❌ Недостаточно Inter!\n💰 Баланс: `{fmt(u['balance'])} Inter`",
            parse_mode="Markdown",
        )
        save_db(db)
        return

    crash_at = generate_crash_point()

    # Анимируем "рост" коэффициента
    msg = await update.message.reply_text(
        "📈 *КРАШ*\n━━━━━━━━━━━━━━━━\n🚀 Запуск...",
        parse_mode="Markdown",
    )

    await asyncio.sleep(1.0)

    steps = []
    cur = 1.0
    step_size = 0.2
    while cur < min(crash_at, target) + 0.01:
        steps.append(round(cur, 2))
        cur += step_size
        step_size *= 1.1  # ускорение

    # Показываем рост
    for val in steps[1:min(6, len(steps))]:
        bar = "▓" * min(int(val * 2), 20)
        await msg.edit_text(
            f"📈 *КРАШ*\n━━━━━━━━━━━━━━━━\n"
            f"🚀 `{val:.2f}x` {bar}",
            parse_mode="Markdown",
        )
        await asyncio.sleep(0.5)

    await asyncio.sleep(0.4)

    if crash_at >= target:
        # Победа
        win = int(bet * target)
        profit = win - bet
        u["balance"] += profit
        save_db(db)

        result = (
            f"📈 *КРАШ*\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💥 Краш на: `{crash_at:.2f}x`\n"
            f"✅ Ты забрал на `{target:.2f}x` — вовремя!\n\n"
            f"🎉 *Выигрыш x{target:.2f}!*\n"
            f"💸 +`{fmt(profit)} Inter`\n\n"
            f"💰 Баланс: `{fmt(u['balance'])} Inter`"
        )
    else:
        # Краш раньше
        u["balance"] -= bet
        save_db(db)

        result = (
            f"📈 *КРАШ*\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💥 Краш на: `{crash_at:.2f}x`\n"
            f"❌ Ты хотел `{target:.2f}x` — не успел!\n\n"
            f"*Проигрыш*\n"
            f"💸 -`{fmt(bet)} Inter`\n\n"
            f"💰 Баланс: `{fmt(u['balance'])} Inter`"
        )

    await msg.edit_text(result, parse_mode="Markdown")

# ─────────────────────────────────────────────
#  РОУТЕР ТЕКСТОВЫХ СООБЩЕНИЙ
# ─────────────────────────────────────────────
async def text_router(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text.strip().lower()

    if text == "б":
        await cmd_balance(update, ctx)
    elif text == "бонус":
        await cmd_bonus(update, ctx)
    elif text.startswith("слоты "):
        ctx.args = text.split()[1:]
        await cmd_slots(update, ctx)
    elif text.startswith("краш "):
        ctx.args = text.split()[1:]
        await cmd_crash(update, ctx)

# ─────────────────────────────────────────────
#  ЗАПУСК
# ─────────────────────────────────────────────
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("b", cmd_balance))
    app.add_handler(CommandHandler("bonus", cmd_bonus))
    app.add_handler(CommandHandler("slots", cmd_slots))
    app.add_handler(CommandHandler("crash", cmd_crash))
    app.add_handler(CallbackQueryHandler(callback_bonus, pattern="^claim_bonus$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))

    print("✅ InterBot запущен!")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
