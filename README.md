# Hexa Pokémon Auto-Catch Bot

A Telegram bot that automatically hunts and catches Pokémon under level 15 in the HeXamonbot game.

## Features

- Auto-hunts Pokémon under level 15
- Uses up to 3 Pokéballs per Pokémon
- Stops automatically for shiny Pokémon
- Handles battle conflicts gracefully
- Smart retry logic for failed actions
- Telegram command interface

## Setup

1. Install Python 3.7+
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Get your API credentials from https://my.telegram.org
4. Update the credentials in `main.py`:
   ```python
   API_ID = 'your_api_id'
   API_HASH = 'your_api_hash'
   ```
5. Run the bot:
   ```bash
   python main.py
   ```

## Commands

Send these commands to your own Telegram chat:

- `.start` - Start the hunting bot
- `.stop` - Stop the hunting bot
- `.help` - Show help message
- `.status` - Show current bot status

## How it works

1. Sends `/hunt` command to @HeXamonbot
2. Detects wild Pokémon appearances
3. Battles only Pokémon under level 15
4. Uses Pokéballs with smart timing
5. Ends battle when max Pokéballs used

## Safety Features

- Stops for shiny Pokémon detection
- Handles 'Cannot hunt while battling'
- Pauses on battle conflicts
- Smart timeout and retry logic

## Developer

- Telegram: @l1xky
- GitHub: https://github.com/l1xky/hexa-auto-catch-rate

## License

MIT License - see LICENSE file for details.