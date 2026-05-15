import telebot
import requests
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = "8603545111:AAEzEkr-BYGyrWe5H6slycIqSm_7JIcl6Z0"
bot = telebot.TeleBot(BOT_TOKEN)

# Shortener Configuration
SHORTENER_API_URL = "https://indianshortner.in/api"
# Using the key you provided in our previous project, feel free to update it if it has changed!
SHORTENER_API_KEY = "d3a6c313d893910a1b4860b284826b8a2b56bab1"

# Admin Configuration
ADMIN_USERNAME = "jatharpatil"

# Temporary dictionary to store file_ids. 
movies_db = {}
# Another dictionary to store the original names
movies_names = {}
# Dictionary to store when users last verified (user_id : timestamp)
verified_users = {}

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    # Check if the user is coming back from a shortener link
    text_parts = message.text.split()
    if len(text_parts) > 1 and text_parts[1].startswith("get_"):
        # The user has clicked the shortener link and returned to the bot
        movie_key = text_parts[1].replace("get_", "")
        
        # Check if the movie exists
        file_id = movies_db.get(movie_key)
        movie_name = movies_names.get(movie_key, "your movie")
        
        if file_id:
            # Mark user as verified
            user_id = message.from_user.id
            verified_users[user_id] = time.time()
            
            bot.reply_to(message, f"✅ Verification complete! Sending `{movie_name}`...", parse_mode="Markdown")
            bot.send_document(message.chat.id, file_id)
        else:
            bot.reply_to(message, "❌ Movie link has expired or the movie was removed.")
        return

    # Normal Welcome Message
    welcome_text = (
        "🎬 *Welcome to the Movie world Bot! By Shreyash Jathar* 🎬\n\n"
        "Just type the movie or web series name, then you will get the movie!\n\n"
        "First you have to verify then you get the movie"
    )
    bot.reply_to(message, welcome_text, parse_mode="Markdown")

@bot.message_handler(content_types=['document', 'video'])
def handle_docs_videos(message):
    """
    When you forward or upload a movie file,
    we capture the file_id to send it later without re-uploading.
    """
    # Check if the user is the admin
    if not message.from_user.username or message.from_user.username.lower() != ADMIN_USERNAME:
        bot.reply_to(message, "❌ Sorry, only the admin can add movies so fuck your self.")
        return

    file_name = ""
    file_id = ""
    
    if message.document:
        file_name = message.document.file_name or "document_file"
        file_id = message.document.file_id
    elif message.video:
        file_name = message.video.file_name or "video_file"
        file_id = message.video.file_id

    # Store in our temporary database
    original_name = file_name.rsplit('.', 1)[0] if '.' in file_name else file_name
    
    # Create a safe key without spaces or special characters for the Deep Link
    import re
    safe_key = re.sub(r'[^a-zA-Z0-9]', '', original_name.lower())
    
    # Save the file_id and original name
    movies_db[safe_key] = file_id
    movies_names[safe_key] = original_name
    
    bot.reply_to(message, f"✅ Movie `{original_name}` saved to database.\n\nYou can search for it by typing:\n`{original_name}`", parse_mode="Markdown")

@bot.message_handler(content_types=['text'])
def search_movie(message):
    query = message.text.strip().lower()
    
    # Ignore commands like /start or /help just in case
    if query.startswith('/'):
        return
        
    found_safe_key = None
    found_original_name = ""
    
    # Search logic
    for safe_key, original_name in movies_names.items():
        if query in original_name.lower() or original_name.lower() in query:
            found_safe_key = safe_key
            found_original_name = original_name
            break
            
    if found_safe_key:
        user_id = message.from_user.id
        last_verified = verified_users.get(user_id, 0)
        current_time = time.time()
        
        # 12 hours = 12 * 60 * 60 = 43200 seconds
        if current_time - last_verified < 43200:
            # User is already verified, send movie directly
            bot.reply_to(message, f"✅ Verified! Sending `{found_original_name}`...", parse_mode="Markdown")
            bot.send_document(message.chat.id, movies_db[found_safe_key])
            return

        bot.reply_to(message, "⏳ Generating secure link...")
        
        # Get Bot Username dynamically
        bot_info = bot.get_me()
        bot_username = bot_info.username
        
        # 1. Create the deep link to redirect to the bot
        deep_link = f"https://t.me/{bot_username}?start=get_{found_safe_key}"
        
        # 2. Shorten the deep link using IndianShortner
        try:
            api_url = f"{SHORTENER_API_URL}?api={SHORTENER_API_KEY}&url={deep_link}"
            response = requests.get(api_url).json()
            if response.get("status") == "success":
                short_link = response.get("shortenedUrl")
            else:
                short_link = deep_link # fallback if API fails
        except Exception as e:
            short_link = deep_link # fallback if API request fails
            
        # 3. Send the short link to the user
        reply_text = (
            f"🍿 *Movie Found:* `{found_original_name}`\n\n"
            f"⚠️ *Verification Required*\n"
            f"Please click the button below to verify. After verification, you will get the movie file directly here.\n\n"
            f"🔗 Link: {short_link}"
        )
        
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("Verify & Get Movie 📥", url=short_link))
        
        bot.send_message(message.chat.id, reply_text, parse_mode="Markdown", reply_markup=markup)
    else:
        bot.reply_to(message, f"❌ Sorry, I couldn't find a movie matching `{query}`.\nPlease make sure it has been uploaded first.", parse_mode="Markdown")

if __name__ == "__main__":
    from keep_alive import keep_alive
    keep_alive()
    
    print("Bot is running...")
    bot.infinity_polling()
