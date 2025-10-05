import asyncio
import re
import logging
import time
from telethon import TelegramClient, events
from telethon.tl.types import KeyboardButtonCallback
from telethon.errors import FloodWaitError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

API_ID = '1747534'
API_HASH = '5a2684512006853f2e48aca9652d83ea'
SESSION_NAME = 'user'

BOT_USERNAME = '@HeXamonbot'

MAX_POKEBALLS = 3
MAX_HUNT_RETRIES = 3
MAX_GENERAL_RETRIES = 3
HUNT_TIMEOUT = 5
WAIT_TIME = 2

class HexaPokemonBot:
    def __init__(self):
        self.client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
        self.hunt_retries = 0
        self.pokeball_count = 0
        self.current_pokemon_level = None
        self.last_hunt_time = 0
        self.hunt_response_received = False
        self.is_running = False
        
    async def start(self):
        await self.client.start()
        logger.info("Bot started successfully!")
        
        self.client.add_event_handler(self.handle_new_message, events.NewMessage)
        self.client.add_event_handler(self.handle_edited_message, events.MessageEdited)
        self.client.add_event_handler(self.handle_callback_query, events.CallbackQuery)
        
        await self.start_command_loop()
        await self.client.run_until_disconnected()
    
    async def handle_new_message(self, event):
        try:
            if event.message and event.message.message:
                message_text = event.message.message
                if message_text.startswith('.'):
                    await self.handle_user_command(event)
                    return
            
            if event.chat and hasattr(event.chat, 'username') and event.chat.username == 'HeXamonbot':
                message_text = event.message.message if event.message else ""
                logger.info(f"New message: {message_text}")
                
                if 'cannot hunt while battling' in message_text.lower():
                    logger.error("🚫 CANNOT HUNT WHILE BATTLING - PAUSING BOT")
                    print("\n" + "="*60)
                    print("🚫 BOT PAUSED - BATTLE IN PROGRESS")
                    print("="*60)
                    print("PLEASE STOP THE PREVIOUS BATTLE TO PROCEED RUNNING")
                    print("="*60)
                    print("The bot has been paused because there's an ongoing battle.")
                    print("Please manually end the battle in Telegram, then restart the bot.")
                    print("="*60 + "\n")
                    
                    while True:
                        await asyncio.sleep(60)
                        logger.info("Bot is paused - waiting for manual intervention...")
                
                if 'an expert trainer has challenged you to a battle' in message_text.lower():
                    logger.info("⚔️ Expert trainer battle detected, waiting 2 seconds then continuing hunt...")
                    print("⚔️ Expert trainer battle detected!")
                    print("Waiting 2 seconds then continuing hunt...")
                    await asyncio.sleep(2)
                    await self.send_hunt_command()
                
                self.hunt_response_received = True
                
                if 'shiny' in message_text.lower():
                    logger.info("🌟 SHINY POKÉMON DETECTED! STOPPING BOT...")
                    print("\n" + "="*60)
                    print("🌟 SHINY POKÉMON FOUND!")
                    print("="*60)
                    print("A SHINY POKÉMON HAS BEEN DETECTED!")
                    print("The bot has been stopped for manual intervention.")
                    print("Please check your Telegram chat immediately!")
                    print("="*60 + "\n")
                    
                    shiny_message = f"""🌟 SHINY POKÉMON DETECTED! 🌟

🛑 Bot stopped for manual intervention!
📊 Current Stats:
   • Pokéballs used: {self.pokeball_count}
   • Hunt retries: {self.hunt_retries}
   • Status: Stopped for shiny

⚠️ Please check your Telegram chat immediately!"""
                    
                    await self.send_message_to_user(shiny_message)
                    self.is_running = False
                    return
                
                pokemon_match = re.search(r'A wild (.+?) \(Lv\. (\d+)\) has appeared!', message_text)
                if pokemon_match:
                    pokemon_name = pokemon_match.group(1)
                    level = int(pokemon_match.group(2))
                    self.current_pokemon_level = level
                    self.pokeball_count = 0
                    
                    logger.info(f"Wild {pokemon_name} (Level {level}) appeared!")
                    
                    if level < 15:
                        logger.info(f"Pokémon level {level} is under 15, starting battle...")
                        await self.start_battle()
                    else:
                        logger.info(f"Pokémon level {level} is 15 or above, skipping...")
                        await asyncio.sleep(2)
                        await self.send_hunt_command()
        except Exception as e:
            logger.error(f"Error handling new message: {e}")
    
    async def handle_edited_message(self, event):
        try:
            if event.chat and hasattr(event.chat, 'username') and event.chat.username == 'HeXamonbot':
                message_text = event.message.message if event.message else ""
                logger.info(f"Edited message: {message_text}")
                
                if any(keyword in message_text.lower() for keyword in ['caught', 'fled', 'fainted']):
                    logger.info("Battle ended, waiting 2 seconds before next hunt...")
                    
                    outcome_message = f"""⚔️ Battle Outcome: {message_text}

📊 Current Stats:
   • Pokéballs used: {self.pokeball_count}
   • Hunt retries: {self.hunt_retries}
   • Status: Continuing hunt"""
                    
                    await self.send_message_to_user(outcome_message)
                    await asyncio.sleep(2)
                    await self.send_hunt_command()
                elif 'ball failed' in message_text.lower() or 'attacking' in message_text.lower():
                    logger.info("Ball failed or attacking, waiting 2 seconds...")
                    await asyncio.sleep(2)
                    await self.handle_battle_retry()
                elif any(keyword in message_text.lower() for keyword in ['dealt', 'dodge']):
                    logger.info("Dealt damage or dodged, continuing battle...")
                    await asyncio.sleep(2)
                    await self.use_pokeball()
        except Exception as e:
            logger.error(f"Error handling edited message: {e}")
    
    async def handle_callback_query(self, event):
        try:
            callback_data = event.data.decode() if hasattr(event.data, 'decode') else str(event.data)
            logger.info(f"🔔 CALLBACK RECEIVED: {callback_data}")
            
            if callback_data and 'Please' in callback_data:
                logger.info("Received 'Please' response, waiting 2 seconds and retrying...")
                await asyncio.sleep(2)
                await self.retry_last_action()
            else:
                logger.info(f"✅ Callback query processed: {callback_data}")
        except Exception as e:
            logger.error(f"❌ Error handling callback query: {e}")
    
    async def start_battle(self):
        try:
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                logger.info(f"Found keyboard with {len(messages[0].reply_markup.rows)} rows")
                buttons = messages[0].reply_markup.rows[0].buttons
                if buttons:
                    battle_button = buttons[0]
                    logger.info(f"Battle button text: {battle_button.text}")
                    if hasattr(battle_button, 'data'):
                        logger.info(f"Battle button data: {battle_button.data}")
                        from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                        result = await self.client(GetBotCallbackAnswerRequest(
                            peer=BOT_USERNAME,
                            msg_id=messages[0].id,
                            data=battle_button.data
                        ))
                        logger.info(f"🎯 BATTLE CALLBACK RESULT: {result}")
                        logger.info("✅ Clicked Battle button")
                        
                        await self.wait_for_bot_response("Battle", result)
                        await self.wait_for_battle_to_start()
                        await self.use_pokeball()
                    else:
                        await self.client.send_message(BOT_USERNAME, battle_button.text)
                        logger.info("Clicked Battle button")
                        await self.wait_for_bot_response("Battle")
                        await self.use_pokeball()
        except Exception as e:
            logger.error(f"Error starting battle: {e}")
    
    async def use_pokeball(self):
        try:
            if self.pokeball_count >= MAX_POKEBALLS:
                logger.info("Max pokeballs used, ending battle...")
                await self.end_battle()
                return
            
            max_retries = 5
            for attempt in range(max_retries):
                messages = await self.client.get_messages(BOT_USERNAME, limit=1)
                if messages and messages[0].reply_markup:
                    logger.info(f"Attempt {attempt + 1}: Found keyboard with {len(messages[0].reply_markup.rows)} rows for pokeball")
                    
                    if len(messages[0].reply_markup.rows) >= 3:
                        pokeball_button = messages[0].reply_markup.rows[2].buttons[0]
                        logger.info(f"Pokeball button text: {pokeball_button.text}")
                        if hasattr(pokeball_button, 'data'):
                            logger.info(f"Pokeball button data: {pokeball_button.data}")
                            from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                            result = await self.client(GetBotCallbackAnswerRequest(
                                peer=BOT_USERNAME,
                                msg_id=messages[0].id,
                                data=pokeball_button.data
                            ))
                            logger.info(f"🎯 POKEBALL CALLBACK RESULT: {result}")
                            self.pokeball_count += 1
                            logger.info(f"✅ Used pokeball {self.pokeball_count}/{MAX_POKEBALLS}")
                            
                            await self.wait_for_bot_response("Pokeball", result)
                            await self.select_ball()
                            return
                        else:
                            await self.client.send_message(BOT_USERNAME, pokeball_button.text)
                            self.pokeball_count += 1
                            logger.info(f"✅ Used pokeball {self.pokeball_count}/{MAX_POKEBALLS}")
                            await self.wait_for_bot_response("Pokeball")
                            await self.select_ball()
                            return
                    else:
                        logger.warning(f"Attempt {attempt + 1}: Not enough rows ({len(messages[0].reply_markup.rows)}) for pokeball button, waiting 2 seconds...")
                        if attempt < max_retries - 1:
                            await asyncio.sleep(2)
                        else:
                            logger.error("Max retries reached, pokeball button not found")
                            await self.find_any_ball_button()
                else:
                    logger.warning(f"Attempt {attempt + 1}: No keyboard found, waiting 2 seconds...")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"Error using pokeball: {e}")
    
    async def find_any_ball_button(self):
        try:
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                logger.info("Searching for any ball button...")
                for row_idx, row in enumerate(messages[0].reply_markup.rows):
                    for col_idx, button in enumerate(row.buttons):
                        logger.info(f"Row {row_idx}, Col {col_idx}: {button.text}")
                        if 'ball' in button.text.lower():
                            logger.info(f"Found ball button: {button.text}")
                            if hasattr(button, 'data'):
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 BALL CALLBACK RESULT: {result}")
                                self.pokeball_count += 1
                                logger.info(f"✅ Used ball {self.pokeball_count}/{MAX_POKEBALLS}")
                                await self.wait_for_bot_response("Ball", result)
                                await self.click_repeat()
                                return
        except Exception as e:
            logger.error(f"Error finding ball button: {e}")
    
    async def select_ball(self):
        try:
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                logger.info(f"Looking for ball selection in {len(messages[0].reply_markup.rows)} rows")
                
                for row_idx, row in enumerate(messages[0].reply_markup.rows):
                    for col_idx, button in enumerate(row.buttons):
                        logger.info(f"Row {row_idx}, Col {col_idx}: {button.text}")
                        
                        if 'regular' in button.text.lower():
                            logger.info(f"Found Regular ball button: {button.text}")
                            if hasattr(button, 'data'):
                                logger.info(f"Regular ball button data: {button.data}")
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 REGULAR BALL CALLBACK RESULT: {result}")
                                logger.info("✅ Clicked Regular ball")
                                
                                await self.wait_for_bot_response("Regular Ball", result)
                                return
                            else:
                                await self.client.send_message(BOT_USERNAME, button.text)
                                logger.info("✅ Clicked Regular ball")
                                await self.wait_for_bot_response("Regular Ball")
                                return
                
                logger.warning("Regular ball button not found")
        except Exception as e:
            logger.error(f"Error selecting ball: {e}")
    
    async def click_repeat(self):
        try:
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                logger.info(f"Looking for buttons in {len(messages[0].reply_markup.rows)} rows")
                
                for row_idx, row in enumerate(messages[0].reply_markup.rows):
                    for col_idx, button in enumerate(row.buttons):
                        logger.info(f"Row {row_idx}, Col {col_idx}: {button.text}")
                        
                        if 'poke balls' in button.text.lower() or 'pokeball' in button.text.lower():
                            logger.info(f"Found Poke Balls button: {button.text}")
                            if hasattr(button, 'data'):
                                logger.info(f"Poke Balls button data: {button.data}")
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 POKE BALLS CALLBACK RESULT: {result}")
                                logger.info("✅ Clicked Poke Balls button")
                                
                                await self.wait_for_bot_response("Poke Balls", result)
                                return
                            else:
                                await self.client.send_message(BOT_USERNAME, button.text)
                                logger.info("✅ Clicked Poke Balls button")
                                await self.wait_for_bot_response("Poke Balls")
                                return
                
                logger.info("No Poke Balls button found, looking for Repeat button...")
                for row_idx, row in enumerate(messages[0].reply_markup.rows):
                    for col_idx, button in enumerate(row.buttons):
                        if 'repeat' in button.text.lower():
                            logger.info(f"Found Repeat button: {button.text}")
                            if hasattr(button, 'data'):
                                logger.info(f"Repeat button data: {button.data}")
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 REPEAT CALLBACK RESULT: {result}")
                                logger.info("✅ Clicked Repeat button")
                                
                                await self.wait_for_bot_response("Repeat", result)
                                return
                            else:
                                await self.client.send_message(BOT_USERNAME, button.text)
                                logger.info("✅ Clicked Repeat button")
                                await self.wait_for_bot_response("Repeat")
                                return
                
                logger.warning("Neither Poke Balls nor Repeat button found")
        except Exception as e:
            logger.error(f"Error clicking repeat: {e}")
    
    async def handle_battle_retry(self):
        if self.pokeball_count < MAX_POKEBALLS:
            await self.use_pokeball()
        else:
            logger.info("Max pokeballs used, ending battle...")
            await self.end_battle()
    
    async def end_battle(self):
        try:
            logger.info("Max pokeballs used, waiting 2 seconds before ending battle...")
            await asyncio.sleep(2)
            
            logger.info("🏃 Looking for Run button to end battle...")
            max_retries = 3
            
            for attempt in range(max_retries):
                messages = await self.client.get_messages(BOT_USERNAME, limit=1)
                if messages and messages[0].reply_markup:
                    logger.info(f"Attempt {attempt + 1}: Looking for Run button in {len(messages[0].reply_markup.rows)} rows")
                    
                    for row_idx, row in enumerate(messages[0].reply_markup.rows):
                        for col_idx, button in enumerate(row.buttons):
                            logger.info(f"Row {row_idx}, Col {col_idx}: {button.text}")
                            
                            if 'run' in button.text.lower():
                                logger.info(f"Found Run button: {button.text}")
                                if hasattr(button, 'data'):
                                    logger.info(f"Run button data: {button.data}")
                                    from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                    result = await self.client(GetBotCallbackAnswerRequest(
                                        peer=BOT_USERNAME,
                                        msg_id=messages[0].id,
                                        data=button.data
                                    ))
                                    logger.info(f"🎯 RUN CALLBACK RESULT: {result}")
                                    logger.info("✅ Clicked Run button")
                                    
                                    await self.wait_for_bot_response("Run", result)
                                    
                                    logger.info("Waiting 5 seconds before sending hunt command...")
                                    await asyncio.sleep(5)
                                    await self.send_hunt_command()
                                    return
                                else:
                                    await self.client.send_message(BOT_USERNAME, button.text)
                                    logger.info("✅ Clicked Run button")
                                    await self.wait_for_bot_response("Run")
                                    
                                    logger.info("Waiting 5 seconds before sending hunt command...")
                                    await asyncio.sleep(5)
                                    await self.send_hunt_command()
                                    return
                    
                    logger.warning(f"Attempt {attempt + 1}: Run button not found, waiting 2 seconds...")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
                    else:
                        logger.error("Max retries reached, Run button not found")
                        logger.info("Waiting 5 seconds before sending hunt command...")
                        await asyncio.sleep(5)
                        await self.send_hunt_command()
                else:
                    logger.warning(f"Attempt {attempt + 1}: No keyboard found, waiting 2 seconds...")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
                    else:
                        logger.error("Max retries reached, no keyboard found")
                        logger.info("Waiting 5 seconds before sending hunt command...")
                        await asyncio.sleep(5)
                        await self.send_hunt_command()
        except Exception as e:
            logger.error(f"Error ending battle: {e}")
            logger.info("Waiting 5 seconds before sending hunt command...")
            await asyncio.sleep(5)
            await self.send_hunt_command()
    
    async def retry_last_action(self):
        await asyncio.sleep(2)
    
    async def wait_for_response(self, timeout=5):
        try:
            await asyncio.sleep(timeout)
        except Exception as e:
            logger.error(f"Error waiting for response: {e}")
    
    async def wait_for_bot_response(self, action_name="action", callback_result=None):
        wait_time = 3
        
        if callback_result and hasattr(callback_result, 'message') and callback_result.message:
            message = callback_result.message
            logger.info(f"Bot response: {message}")
            
            if "Wait" in message and "second" in message:
                import re
                time_match = re.search(r'Wait (\d+) second', message)
                if time_match:
                    wait_time = int(time_match.group(1)) + 2
                    logger.info(f"Bot wants us to wait {time_match.group(1)} seconds, waiting {wait_time} seconds")
            elif "Please try again" in message or "Please" in message:
                wait_time = 2
                logger.info("Bot said 'Please', waiting 2 seconds")
        elif callback_result and hasattr(callback_result, 'message'):
            logger.info("Bot response: None (no message)")
        
        logger.info(f"Waiting for bot to process {action_name}...")
        await asyncio.sleep(wait_time)
        logger.info(f"Finished waiting for {action_name}")
    
    async def wait_for_battle_to_start(self):
        logger.info("🔍 Waiting for battle to start...")
        max_attempts = 10
        for attempt in range(max_attempts):
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                keyboard_rows = len(messages[0].reply_markup.rows)
                logger.info(f"Attempt {attempt + 1}: Keyboard has {keyboard_rows} rows")
                
                if keyboard_rows > 1:
                    logger.info("✅ Battle started! Keyboard updated with battle interface")
                    return
                else:
                    for row in messages[0].reply_markup.rows:
                        for button in row.buttons:
                            if any(keyword in button.text.lower() for keyword in ['ball', 'pokeball', 'attack', 'run', 'item']):
                                logger.info(f"✅ Battle started! Found battle button: {button.text}")
                                return
                    
                    if keyboard_rows == 1:
                        logger.info("Still showing 1 row, checking if we need to click Battle again...")
                        await self.handle_single_row_keyboard()
                        return
                    
                    logger.info(f"Battle not ready yet, waiting 2 seconds... (attempt {attempt + 1}/{max_attempts})")
                    await asyncio.sleep(2)
            else:
                logger.info(f"No keyboard found, waiting 2 seconds... (attempt {attempt + 1}/{max_attempts})")
                await asyncio.sleep(2)
        
        logger.warning("⚠️ Battle didn't start after maximum attempts, proceeding anyway...")
    
    async def handle_single_row_keyboard(self):
        try:
            messages = await self.client.get_messages(BOT_USERNAME, limit=1)
            if messages and messages[0].reply_markup:
                logger.info("🔍 Analyzing single row keyboard...")
                for row_idx, row in enumerate(messages[0].reply_markup.rows):
                    for col_idx, button in enumerate(row.buttons):
                        logger.info(f"Row {row_idx}, Col {col_idx}: {button.text}")
                        
                        if 'battle' in button.text.lower():
                            logger.info(f"Found Battle button again, clicking it...")
                            if hasattr(button, 'data'):
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 BATTLE RETRY CALLBACK RESULT: {result}")
                                await self.wait_for_bot_response("Battle Retry", result)
                                return
                        
                        elif 'repeat' in button.text.lower():
                            logger.info(f"Found Repeat button, using it...")
                            if hasattr(button, 'data'):
                                from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
                                result = await self.client(GetBotCallbackAnswerRequest(
                                    peer=BOT_USERNAME,
                                    msg_id=messages[0].id,
                                    data=button.data
                                ))
                                logger.info(f"🎯 REPEAT CALLBACK RESULT: {result}")
                                await self.wait_for_bot_response("Repeat", result)
                                return
        except Exception as e:
            logger.error(f"Error handling single row keyboard: {e}")
    
    async def check_hunt_timeout(self):
        if self.hunt_retries < MAX_HUNT_RETRIES:
            self.hunt_retries += 1
            logger.info(f"Hunt timeout, retrying ({self.hunt_retries}/{MAX_HUNT_RETRIES})...")
            await self.send_hunt_command()
        else:
            logger.error("Max hunt retries reached, stopping...")
    
    async def check_hunt_response_timeout(self):
        logger.info(f"⏰ Waiting for hunt response (timeout: {HUNT_TIMEOUT}s)...")
        await asyncio.sleep(HUNT_TIMEOUT)
        
        if not self.hunt_response_received:
            logger.warning("⚠️ No hunt response received, retrying...")
            await self.check_hunt_timeout()
        else:
            logger.info("✅ Hunt response received, continuing...")
    
    async def send_hunt_command(self):
        try:
            if not self.is_running:
                return
                
            await self.client.send_message(BOT_USERNAME, '/hunt')
            logger.info("Sent /hunt command")
            self.last_hunt_time = time.time()
            self.hunt_response_received = False
            
            await self.check_hunt_response_timeout()
        except Exception as e:
            logger.error(f"Error sending /hunt: {e}")
    
    async def send_message_to_user(self, message):
        try:
            await self.client.send_message('me', message)
            logger.info(f"Sent message to user: {message[:50]}...")
        except Exception as e:
            logger.error(f"Error sending message to user: {e}")
    
    async def start_command_loop(self):
        print("\n" + "="*60)
        print("🌟 HEXA POKÉMON AUTO-CATCH BOT 🌟")
        print("="*60)
        print("Developer: @l1xky")
        print("GitHub: https://github.com/l1xky/hexa-auto-catch-rate")
        print("="*60)
        print("Send .help for available commands")
        print("Send .start to begin hunting")
        print("="*60)
    
    async def handle_user_command(self, event):
        try:
            command = event.message.message
            message_id = event.message.id
            
            if command == '.start':
                await self.start_bot_command(event, message_id)
            elif command == '.stop':
                await self.stop_bot_command(event, message_id)
            elif command == '.help':
                await self.show_help_command(event, message_id)
            elif command == '.status':
                await self.show_status_command(event, message_id)
            else:
                await self.edit_message(event, message_id, f"❌ Unknown command: {command}\nType .help for available commands")
        except Exception as e:
            logger.error(f"Error handling user command: {e}")
    
    async def edit_message(self, event, message_id, text):
        try:
            await event.client.edit_message(event.chat_id, message_id, text)
        except Exception as e:
            logger.error(f"Error editing message: {e}")
    
    async def start_bot_command(self, event, message_id):
        if self.is_running:
            await self.edit_message(event, message_id, "✅ Bot is already running!")
            return
        
        self.is_running = True
        await self.edit_message(event, message_id, "🚀 Bot started! Beginning hunt...\n🎯 Hunting Pokémon under level 15...")
        await self.send_hunt_command()
    
    async def stop_bot_command(self, event, message_id):
        if not self.is_running:
            await self.edit_message(event, message_id, "❌ Bot is not running!")
            return
        
        self.is_running = False
        stats_message = f"""🛑 Bot stopped!

📊 Final Stats:
   • Pokéballs used: {self.pokeball_count}
   • Hunt retries: {self.hunt_retries}
   • Current Pokémon level: {self.current_pokemon_level or 'None'}
   • Status: Stopped"""
        
        await self.edit_message(event, message_id, stats_message)
    
    async def show_help_command(self, event, message_id):
        help_message = """🌟 HEXA POKÉMON AUTO-CATCH BOT HELP 🌟

📋 Available Commands:
   .start  - Start the hunting bot
   .stop   - Stop the hunting bot
   .help   - Show this help message
   .status - Show current bot status

🎯 Bot Features:
   • Auto-hunts Pokémon under level 15
   • Uses up to 3 Pokéballs per Pokémon
   • Stops automatically for shiny Pokémon
   • Handles battle conflicts gracefully
   • Smart retry logic for failed actions

⚙️  How it works:
   1. Sends /hunt command to @HeXamonbot
   2. Detects wild Pokémon appearances
   3. Battles only Pokémon under level 15
   4. Uses Pokéballs with smart timing
   5. Ends battle when max Pokéballs used

🛡️  Safety Features:
   • Stops for shiny Pokémon detection
   • Handles 'Cannot hunt while battling'
   • Pauses on battle conflicts
   • Smart timeout and retry logic

Developer: @l1xky
GitHub: https://github.com/l1xky/hexa-auto-catch-rate"""
        
        await self.edit_message(event, message_id, help_message)
    
    async def show_status_command(self, event, message_id):
        status = "🟢 Running" if self.is_running else "🔴 Stopped"
        status_message = f"""📊 Bot Status: {status}

🎯 Pokéballs used: {self.pokeball_count}
🔄 Hunt retries: {self.hunt_retries}
⚔️  Current Pokémon level: {self.current_pokemon_level or 'None'}
🕐 Last hunt time: {self.last_hunt_time if self.last_hunt_time else 'Never'}"""
        
        await self.edit_message(event, message_id, status_message)

async def main():
    bot = HexaPokemonBot()
    await bot.start()

if __name__ == "__main__":
    print("🌟 Hexa Pokémon Auto-Catch Bot")
    print("Developer: @l1xky")
    print("GitHub: https://github.com/l1xky/hexa-auto-catch-rate")
    print("=" * 50)
    print("⚠️  Make sure to update your API credentials in main.py!")
    print("=" * 50)
    asyncio.run(main())