import telebot
import requests
import time
import sqlite3
import re
import threading
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, InlineQueryResultArticle, InputTextMessageContent

BOT_TOKEN = "8603545111:AAEzEkr-BYGyrWe5H6slycIqSm_7JIcl6Z0"
bot = telebot.TeleBot(BOT_TOKEN)
BOT_USERNAME = bot.get_me().username

# Configurations
SHORTENER_API_URL = "https://indianshortner.com/api"
SHORTENER_API_KEY = "d3a6c313d893910a1b4860b284826b8a2b56bab1"

ADMIN_USERNAME = "JatharPatil"
# Force Subscribe Config
CHANNEL_USERNAME = "@Shreyash940"

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('database.db', check_same_thread=False)
    c = conn.cursor()
    # Movies table
    c.execute('''CREATE TABLE IF NOT EXISTS movies
                 (safe_key TEXT PRIMARY KEY, original_name TEXT, file_id TEXT)''')
    # Users table for broadcast
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, last_verified REAL, pending_movie TEXT)''')
    conn.commit()
    return conn

conn = init_db()

def db_add_user(user_id):
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, last_verified, pending_movie) VALUES (?, 0, NULL)", (user_id,))
    conn.commit()

def db_get_users():
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    return [row[0] for row in c.fetchall()]

def db_get_users_count():
    c = conn.cursor()
    c.execute("SELECT COUNT(user_id) FROM users")
    return c.fetchone()[0]

def db_update_verification(user_id, pending_movie=None):
    c = conn.cursor()
    if pending_movie:
        c.execute("UPDATE users SET pending_movie = ? WHERE user_id = ?", (pending_movie, user_id))
    else:
        c.execute("UPDATE users SET last_verified = ? WHERE user_id = ?", (time.time(), user_id))
    conn.commit()

def db_get_user(user_id):
    c = conn.cursor()
    c.execute("SELECT last_verified, pending_movie FROM users WHERE user_id = ?", (user_id,))
    return c.fetchone()

def db_clear_pending(user_id):
    c = conn.cursor()
    c.execute("UPDATE users SET pending_movie = NULL WHERE user_id = ?", (user_id,))
    conn.commit()

def db_add_movie(safe_key, original_name, file_id):
    c = conn.cursor()
    c.execute("REPLACE INTO movies (safe_key, original_name, file_id) VALUES (?, ?, ?)", (safe_key, original_name, file_id))
    conn.commit()

def db_get_movie(safe_key):
    c = conn.cursor()
    c.execute("SELECT original_name, file_id FROM movies WHERE safe_key = ?", (safe_key,))
    return c.fetchone()

def db_get_all_movies():
    c = conn.cursor()
    c.execute("SELECT safe_key, original_name FROM movies")
    return c.fetchall()

def db_delete_movie(safe_key):
    c = conn.cursor()
    c.execute("DELETE FROM movies WHERE safe_key = ?", (safe_key,))
    conn.commit()

def db_search_movies(query):
    c = conn.cursor()
    words = query.lower().split()
    if not words:
        return []
    
    query_parts = []
    params = []
    for word in words:
        query_parts.append("LOWER(original_name) LIKE ?")
        params.append(f"%{word}%")
        
    sql = "SELECT safe_key, original_name FROM movies WHERE " + " AND ".join(query_parts)
    c.execute(sql, tuple(params))
    return c.fetchall()


# --- UTILS ---
def check_membership(user_id):
    """Check if user is subscribed to the channel"""
    if CHANNEL_USERNAME == "":
        return True # Skip checking if user hasn't configured it yet
    try:
        member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        if member.status in ['member', 'administrator', 'creator']:
            return True
        return False
    except Exception as e:
        # If bot is not admin in channel, or channel doesn't exist, allow pass
        return True 

def is_admin(user):
    clean_admin = ADMIN_USERNAME.replace("@", "").lower()
    return user.username and user.username.lower() == clean_admin

def delete_message_delayed(chat_id, message_id, delay=600):
    """Deletes a message after a specified delay in seconds."""
    def delete():
        try:
            bot.delete_message(chat_id, message_id)
        except Exception as e:
            print(f"Failed to delete message: {e}")
    threading.Timer(delay, delete).start()

# --- HANDLERS ---

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    user_id = message.from_user.id
    db_add_user(user_id)
    
    if not check_membership(user_id):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{CHANNEL_USERNAME[1:]}"))
        bot.reply_to(message, "🛑 *Wait!* You must join our channel to use this bot.\n\nJoin and then send /start again.", parse_mode='Markdown', reply_markup=markup)
        return

    text_parts = message.text.split()
    if len(text_parts) > 1:
        if text_parts[1].startswith("verify"):
            user_data = db_get_user(user_id)
            if user_data:
                pending_movie_key = user_data[1]
                db_update_verification(user_id) # Set verified time
                
                if pending_movie_key:
                    movie_data = db_get_movie(pending_movie_key)
                    if movie_data:
                        bot.reply_to(message, f"✅ Verification complete! Sending `{movie_data[0]}`...\n\n_⚠️ This file will be deleted automatically in 10 minutes._", parse_mode="Markdown")
                        msg = bot.send_document(message.chat.id, movie_data[1], caption="*Provide by SHREYASH JATHAR.*", parse_mode="Markdown")
                        delete_message_delayed(message.chat.id, msg.message_id, 600)
                    else:
                        bot.reply_to(message, "✅ Verification complete! However, the movie link expired or was deleted. Please search again.", parse_mode="Markdown")
                    db_clear_pending(user_id)
                else:
                    bot.reply_to(message, "✅ Verification complete! You can now search for your movie again to get it directly.", parse_mode="Markdown")
            return

    # Normal Welcome Message
    welcome_text = (
        "🎬 *Welcome to the Movie world Bot! By Shreyash Jathar* 🎬\n\n"
        "Just type the movie or web series name, then you will get the movie!\n\n"
        "First you have to verify then you get the movie.\n\n"
        "Example: \n"
        "`Dhurander 2026 1080p`\n"
        "`Mirzapur S01 E01`\n\n"
        "📺 [Watch How to Verify](https://t.me/c/3981306919/2)"
    )
    bot.reply_to(message, welcome_text, parse_mode="Markdown", disable_web_page_preview=True)


@bot.message_handler(commands=['broadcast'])
def broadcast_message(message):
    if not is_admin(message.from_user):
        bot.reply_to(message, "❌ You are not authorized.")
        return
    
    text = message.text.replace('/broadcast', '').strip()
    if not text:
        bot.reply_to(message, "Please provide a message. Example: `/broadcast Hello everyone!`")
        return
        
    users = db_get_users()
    success = 0
    msg = bot.reply_to(message, f"Broadcasting to {len(users)} users...")
    for uid in users:
        try:
            bot.send_message(uid, f"📢 *Announcement*\n\n{text}", parse_mode='Markdown')
            success += 1
        except Exception:
            pass
    bot.edit_message_text(f"✅ Broadcast finished. Sent to {success}/{len(users)} users.", message.chat.id, msg.message_id)


@bot.message_handler(commands=['stats', 'users'])
def show_stats(message):
    if not is_admin(message.from_user):
        bot.reply_to(message, "❌ Sorry, only the admin can view bot statistics.")
        return
    
    total_users = db_get_users_count()
    total_movies = len(db_get_all_movies())
    
    stats_text = (
        "📊 *Bot Statistics*\n\n"
        f"👥 *Total Users:* {total_users}\n"
        f"🎬 *Total Movies:* {total_movies}\n"
    )
    bot.reply_to(message, stats_text, parse_mode="Markdown")


@bot.message_handler(commands=['list'])
def list_movies(message):
    if not is_admin(message.from_user):
        return
    movies = db_get_all_movies()
    if not movies:
        bot.reply_to(message, "No movies in database.")
        return
    
    text = "📂 *All Movies:*\n\n"
    for m in movies:
        text += f"- `{m[1]}` (/del_{m[0]})\n"
    
    if len(text) > 4000:
        bot.reply_to(message, f"Total movies: {len(movies)}. Too many to list in one message.")
    else:
        bot.reply_to(message, text, parse_mode="Markdown")

@bot.message_handler(func=lambda message: message.text and message.text.startswith('/del_'))
def delete_movie(message):
    if not is_admin(message.from_user):
        bot.reply_to(message, "❌ Sorry, only the admin can delete movies from the database.")
        return
    safe_key = message.text.replace('/del_', '').strip()
    db_delete_movie(safe_key)
    bot.reply_to(message, f"✅ Movie `{safe_key}` deleted.")


@bot.message_handler(content_types=['document', 'video'])
def handle_docs_videos(message):
    if not is_admin(message.from_user):
        bot.reply_to(message, "❌ Sorry, only the admin can add movies.")
        return

    file_name = ""
    file_id = ""
    if message.document:
        file_name = message.document.file_name or "document_file"
        file_id = message.document.file_id
    elif message.video:
        file_name = message.video.file_name or "video_file"
        file_id = message.video.file_id

    original_name = file_name.rsplit('.', 1)[0] if '.' in file_name else file_name
    safe_key = re.sub(r'[^a-zA-Z0-9]', '', original_name.lower())
    
    db_add_movie(safe_key, original_name, file_id)
    bot.reply_to(message, f"✅ Movie `{original_name}` saved to database.\n\nYou can search for it by typing:\n`{original_name}`", parse_mode="Markdown")


@bot.message_handler(content_types=['text'])
def search_movie(message):
    if message.text.startswith('/'):
        return
        
    user_id = message.from_user.id
    db_add_user(user_id)
    
    if not check_membership(user_id):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{CHANNEL_USERNAME[1:]}"))
        bot.reply_to(message, "🛑 *Wait!* You must join our channel to use this bot.", parse_mode='Markdown', reply_markup=markup)
        return

    query = message.text.strip()
    results = db_search_movies(query)
    
    if results:
        found_safe_key = results[0][0]
        found_original_name = results[0][1]
        
        user_data = db_get_user(user_id)
        last_verified = user_data[0] if user_data else 0
        current_time = time.time()
        
        if current_time - last_verified < 43200: # 12 hours
            bot.reply_to(message, f"✅ Verified! Sending `{found_original_name}`...\n\n_⚠️ This file will be deleted automatically in 10 minutes._", parse_mode="Markdown")
            movie_data = db_get_movie(found_safe_key)
            msg = bot.send_document(message.chat.id, movie_data[1], caption="*Provide by SHREYASH JATHAR.*", parse_mode="Markdown")
            delete_message_delayed(message.chat.id, msg.message_id, 600)
            return

        db_update_verification(user_id, pending_movie=found_safe_key)

        target_url = f"https://t.me/{BOT_USERNAME}?start=verify"
        try:
            response = requests.get(SHORTENER_API_URL, params={"api": SHORTENER_API_KEY, "url": target_url}).json()
            if response.get("status") == "success":
                short_link = response["shortenedUrl"]
            else:
                short_link = target_url
        except Exception:
            short_link = target_url
            
        reply_text = (
            f"🍿 *Movie Found:* `{found_original_name}`\n\n"
            f"⚠️ *Verification Required*\n"
            f"Please click the button below to verify.\n\n"
            f"🔗 Link: {short_link}"
        )
        
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Verify 📥", url=short_link))
        bot.send_message(message.chat.id, reply_text, parse_mode="Markdown", reply_markup=markup)
    else:
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🙋‍♂️ Request this Movie", callback_data=f"req_{query[:20]}"))
        bot.reply_to(message, f"❌ Sorry, I couldn't find a movie matching `{query}`.", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("req_"))
def handle_request(call):
    movie_name = call.data.replace("req_", "")
    user_info = f"{call.from_user.first_name} (@{call.from_user.username if call.from_user.username else call.from_user.id})"
    
    bot.answer_callback_query(call.id, "✅ Request sent to Admin!")
    bot.edit_message_text(f"✅ Your request for *{movie_name}* has been sent to the admin.", call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    
    # Notify Admin
    users = db_get_users()
    for uid in users:
        try:
            user = bot.get_chat(uid)
            clean_admin = ADMIN_USERNAME.replace("@", "").lower()
            if user.username and user.username.lower() == clean_admin:
                bot.send_message(uid, f"🆕 *New Movie Request*\n\nMovie: `{movie_name}`\nFrom: {user_info}", parse_mode='Markdown')
                break
        except Exception:
            pass

@bot.inline_handler(func=lambda query: len(query.query) > 0)
def query_text(query):
    results = db_search_movies(query.query)
    inline_results = []
    
    for idx, (safe_key, original_name) in enumerate(results[:10]):
        content = InputTextMessageContent(f"I found the movie: `{original_name}`\n\nSearch for it in the bot: @{BOT_USERNAME}", parse_mode="Markdown")
        item = InlineQueryResultArticle(
            id=str(idx),
            title=original_name,
            input_message_content=content,
            description="Click to share movie info"
        )
        inline_results.append(item)
        
    try:
        bot.answer_inline_query(query.id, inline_results)
    except Exception:
        pass

def daily_report():
    """Sends a daily summary to the admin."""
    while True:
        time.sleep(86400) # Sleep for 24 hours (86400 seconds)
        try:
            total_users = db_get_users_count()
            total_movies = len(db_get_all_movies())
            report_text = (
                "📈 *Daily Bot Report*\n\n"
                f"👥 *Total Users:* {total_users}\n"
                f"🎬 *Total Movies:* {total_movies}\n"
            )
            users = db_get_users()
            for uid in users:
                try:
                    user = bot.get_chat(uid)
                    clean_admin = ADMIN_USERNAME.replace("@", "").lower()
                    if user.username and user.username.lower() == clean_admin:
                        bot.send_message(uid, report_text, parse_mode='Markdown')
                        break
                except Exception:
                    pass
        except Exception as e:
            print(f"Daily report error: {e}")

if __name__ == "__main__":
    from keep_alive import keep_alive
    keep_alive()
    
    # Start the daily report background thread
    threading.Thread(target=daily_report, daemon=True).start()
    
    print("Bot is running...")
    bot.infinity_polling()
