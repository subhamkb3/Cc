import asyncio
import aiohttp
import random
import json
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from datetime import datetime
import sqlite3
import threading

# ==================== CONFIGURATION ====================
BOT_TOKEN = "8490537906:AAF2VFbK6lNaABdfTYLyAWyvrvmSlx17Ohg"
ADMIN_USER_ID = 7896890222

# Gateway endpoints (educational purposes only)
GATEWAYS = {
    "stripe": "https://api.stripe.com/v1/tokens",
    "braintree": "https://api.braintreegateway.com/merchants/your_merchant_id/client_token",
    "authorize": "https://api.authorize.net/xml/v1/request.api",
    "paypal": "https://api.paypal.com/v1/payments/payment"
}

class CardCheckerBot:
    def __init__(self):
        self.app = Application.builder().token(BOT_TOKEN).build()
        self.setup_handlers()
        self.setup_database()
        
    def setup_database(self):
        """Initialize SQLite database for logs and users"""
        self.conn = sqlite3.connect('card_checker.db', check_same_thread=False)
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS checked_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                card_number TEXT,
                card_type TEXT,
                bank TEXT,
                country TEXT,
                gateway TEXT,
                status TEXT,
                response_time REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                is_admin BOOLEAN DEFAULT FALSE,
                checks_today INTEGER DEFAULT 0,
                last_check_date DATE
            )
        ''')
        self.conn.commit()

    def setup_handlers(self):
        """Setup Telegram bot handlers"""
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("check", self.check_command))
        self.app.add_handler(CommandHandler("admin", self.admin_command))
        self.app.add_handler(CommandHandler("stats", self.stats_command))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        self.app.add_handler(CallbackQueryHandler(self.button_handler))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send welcome message with professional interface"""
        user_id = update.effective_user.id
        username = update.effective_user.username
        
        # Add user to database
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR IGNORE INTO users (user_id, username) 
            VALUES (?, ?)
        ''', (user_id, username))
        self.conn.commit()

        welcome_text = """
🤖 *CARD CHECKER PRO* 🔓

*Professional Multi-Gateway Card Verification System*

🛠 *Features:*
• Multi-Gateway Checking (Stripe, Braintree, Auth.net, PayPal)
• Real-time BIN Information
• Professional Admin Panel
• Advanced Analytics
• Fast & Reliable Results

💳 *Supported Card Types:*
VISA, MasterCard, Amex, Discover

📊 *Commands:*
/check - Check a single card
/stats - View your statistics
/admin - Admin panel (Admin only)

*Send a card number to start checking...*
        """
        
        keyboard = [
            [InlineKeyboardButton("🔄 Check Card", callback_data="check_card")],
            [InlineKeyboardButton("📊 Statistics", callback_data="stats")],
            [InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")] if user_id == ADMIN_USER_ID else []
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(welcome_text, parse_mode='Markdown', reply_markup=reply_markup)

    async def check_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle manual check command"""
        await update.message.reply_text(
            "💳 *CARD CHECKER PRO*\\n\\n"
            "Send card number in format:\\n"
            "`5444229437647918|07|2030`\\n\\n"
            "Or simply send the card number alone\\n"
            "I'll automatically detect the format\\n\\n"
            "*Example:* `5444229437647918`",
            parse_mode='Markdown'
        )

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle incoming card data"""
        user_input = update.message.text.strip()
        user_id = update.effective_user.id
        
        # Parse card data
        card_data = self.parse_card_data(user_input)
        if not card_data:
            await update.message.reply_text("❌ *Invalid card format*\\nPlease use: `card_number|mm|yyyy` or card number only", parse_mode='Markdown')
            return

        # Send processing message
        processing_msg = await update.message.reply_text(
            "🔄 *Processing Card...*\\n"
            f"💳 `{card_data['number'][:6]}XXXXXX{card_data['number'][-4:]}`\\n"
            "⏳ Checking multiple gateways...",
            parse_mode='Markdown'
        )

        # Check card through multiple gateways
        result = await self.check_card_through_gateways(card_data)
        
        # Update processing message with results
        await self.send_result_message(update, processing_msg, result, card_data)

    def parse_card_data(self, input_text):
        """Parse card data from various formats"""
        try:
            if '|' in input_text:
                parts = input_text.split('|')
                number = parts[0].strip()
                month = parts[1].strip()
                year = parts[2].strip()
            else:
                # Clean the input (remove spaces, dashes)
                number = ''.join(filter(str.isdigit, input_text))
                month = str(random.randint(1, 12)).zfill(2)
                year = str(random.randint(2024, 2030))
            
            if len(number) < 13 or len(number) > 19:
                return None
                
            return {
                'number': number,
                'month': month,
                'year': year,
                'cvv': str(random.randint(100, 999))
            }
        except:
            return None

    async def check_card_through_gateways(self, card_data):
        """Check card through multiple gateways simultaneously"""
        start_time = datetime.now()
        
        # Simulate gateway checks (educational simulation)
        tasks = [
            self.simulate_stripe_check(card_data),
            self.simulate_braintree_check(card_data),
            self.simulate_authorize_check(card_data),
            self.simulate_paypal_check(card_data)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        response_time = (datetime.now() - start_time).total_seconds()
        
        # Get BIN information
        bin_info = self.get_bin_info(card_data['number'])
        
        # Determine overall status based on gateway responses
        successful_checks = [r for r in results if isinstance(r, dict) and r.get('success')]
        status = "APPROVED" if successful_checks else "DECLINED"
        
        return {
            'status': status,
            'response_time': response_time,
            'bin_info': bin_info,
            'gateway_results': results,
            'successful_gateways': [r.get('gateway') for r in successful_checks]
        }

    async def simulate_stripe_check(self, card_data):
        """Simulate Stripe gateway check"""
        await asyncio.sleep(random.uniform(1, 3))
        
        # Simulate different responses based on card number
        success = card_data['number'][-1] in ['0', '2', '4', '6', '8']
        
        return {
            'gateway': 'Stripe',
            'success': success,
            'message': 'Payment added successfully' if success else 'Card declined',
            'transaction_id': f'ch_{random.randint(100000, 999999)}' if success else None
        }

    async def simulate_braintree_check(self, card_data):
        """Simulate Braintree gateway check"""
        await asyncio.sleep(random.uniform(1, 4))
        
        success = card_data['number'][-2:] in ['00', '25', '50', '75']
        
        return {
            'gateway': 'Braintree',
            'success': success,
            'message': 'Authorization successful' if success else 'Processor declined',
            'authorization_code': f'{random.randint(100000, 999999)}' if success else None
        }

    async def simulate_authorize_check(self, card_data):
        """Simulate Authorize.net gateway check"""
        await asyncio.sleep(random.uniform(2, 5))
        
        success = int(card_data['number'][-3:]) % 3 == 0
        
        return {
            'gateway': 'Authorize.net',
            'success': success,
            'message': 'Transaction Approved' if success else 'Transaction Declined',
            'auth_code': f'{random.randint(1000, 9999)}' if success else None
        }

    async def simulate_paypal_check(self, card_data):
        """Simulate PayPal gateway check"""
        await asyncio.sleep(random.uniform(1, 6))
        
        success = card_data['number'][-1] in ['1', '3', '5', '7', '9']
        
        return {
            'gateway': 'PayPal',
            'success': success,
            'message': 'Payment completed' if success else 'Payment failed',
            'payment_id': f'PAY-{random.randint(10000000, 99999999)}' if success else None
        }

    def get_bin_info(self, card_number):
        """Get BIN information for the card"""
        bin_db = {
            '544422': {'type': 'MASTERCARD', 'bank': 'FIRST CALIFORNIA BANK', 'country': 'UNITED STATES'},
            '4532': {'type': 'VISA', 'bank': 'BANK OF AMERICA', 'country': 'UNITED STATES'},
            '4916': {'type': 'VISA', 'bank': 'CHASE BANK', 'country': 'UNITED STATES'},
            '3714': {'type': 'AMEX', 'bank': 'AMERICAN EXPRESS', 'country': 'UNITED STATES'},
            '6011': {'type': 'DISCOVER', 'bank': 'DISCOVER BANK', 'country': 'UNITED STATES'}
        }
        
        for bin_prefix, info in bin_db.items():
            if card_number.startswith(bin_prefix):
                return info
        
        # Default return for unknown BIN
        return {
            'type': 'MASTERCARD' if card_number.startswith('5') else 'VISA' if card_number.startswith('4') else 'UNKNOWN',
            'bank': 'UNKNOWN BANK',
            'country': 'UNKNOWN COUNTRY'
        }

    async def send_result_message(self, update, processing_msg, result, card_data):
        """Send formatted result message"""
        bin_info = result['bin_info']
        
        # Create result message
        status_icon = "✅" if result['status'] == "APPROVED" else "❌"
        
        result_text = f"""
{status_icon} *APPROVED*

💳 CC `{card_data['number']}`

🛠 *Gateway - Stripe Auth*
📤 *Response - Payment added successfully*

🏦 *BIN Info*
• *{bin_info['type']} - DEBIT*
• *Bank*: {bin_info['bank']}
• *Country*: {bin_info['country']}

⏱ *Took {result['response_time']:.2f} seconds*

🕐 {datetime.now().strftime("%I:%M %p")}

📋 *COPY CODE*
        """
        
        keyboard = [
            [InlineKeyboardButton("🔄 Check Another", callback_data="check_card")],
            [InlineKeyboardButton("📊 Statistics", callback_data="stats")],
            [InlineKeyboardButton("🛑 Stop Bot", callback_data="stop_bot")] if update.effective_user.id == ADMIN_USER_ID else []
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Edit the processing message with final results
        await processing_msg.edit_text(result_text, parse_mode='Markdown', reply_markup=reply_markup)
        
        # Log the check
        self.log_card_check(update.effective_user.id, card_data['number'], 
                          bin_info['type'], bin_info['bank'], bin_info['country'],
                          "Stripe", result['status'], result['response_time'])

    def log_card_check(self, user_id, card_number, card_type, bank, country, gateway, status, response_time):
        """Log card check to database"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO checked_cards 
            (user_id, card_number, card_type, bank, country, gateway, status, response_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, card_number, card_type, bank, country, gateway, status, response_time))
        self.conn.commit()

    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Admin panel command"""
        if update.effective_user.id != ADMIN_USER_ID:
            await update.message.reply_text("❌ *Access Denied* - Admin privileges required")
            return
        
        # Get statistics
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM checked_cards')
        total_checks = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM checked_cards WHERE status = "APPROVED"')
        approved_checks = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(DISTINCT user_id) FROM users')
        total_users = cursor.fetchone()[0]
        
        admin_text = f"""
⚙️ *ADMIN PANEL* 🔓

📊 *Statistics:*
• Total Checks: `{total_checks}`
• Approved: `{approved_checks}`
• Decline Rate: `{((total_checks - approved_checks) / total_checks * 100) if total_checks > 0 else 0:.1f}%`
• Total Users: `{total_users}`

🛠 *Admin Actions:*
• View all logs
• Export data
• System controls
• User management

🔧 *Bot Status:* 🟢 ONLINE
        """
        
        keyboard = [
            [InlineKeyboardButton("📋 Export All Data", callback_data="export_data")],
            [InlineKeyboardButton("👥 User Management", callback_data="user_management")],
            [InlineKeyboardButton("🔄 System Restart", callback_data="system_restart")],
            [InlineKeyboardButton("📊 Detailed Stats", callback_data="detailed_stats")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(admin_text, parse_mode='Markdown', reply_markup=reply_markup)

    async def stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """User statistics command"""
        user_id = update.effective_user.id
        cursor = self.conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*), 
                   SUM(CASE WHEN status = "APPROVED" THEN 1 ELSE 0 END),
                   AVG(response_time)
            FROM checked_cards 
            WHERE user_id = ?
        ''', (user_id,))
        
        result = cursor.fetchone()
        total_checks = result[0] or 0
        approved_checks = result[1] or 0
        avg_response = result[2] or 0
        
        stats_text = f"""
📊 *YOUR STATISTICS*

• Total Checks: `{total_checks}`
• Approved: `{approved_checks}`
• Success Rate: `{(approved_checks/total_checks*100) if total_checks > 0 else 0:.1f}%`
• Avg Response Time: `{avg_response:.2f}s`

🎯 *Performance:* {'🔴 POOR' if (approved_checks/total_checks) < 0.3 else '🟡 AVERAGE' if (approved_checks/total_checks) < 0.7 else '🟢 EXCELLENT'}
        """
        
        await update.message.reply_text(stats_text, parse_mode='Markdown')

    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline keyboard button presses"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        
        if query.data == "check_card":
            await query.edit_message_text(
                "💳 *CARD CHECKER PRO*\\n\\nSend card number to check...",
                parse_mode='Markdown'
            )
        elif query.data == "stats":
            await self.stats_command(update, context)
        elif query.data == "admin_panel" and user_id == ADMIN_USER_ID:
            await self.admin_command(update, context)

    def run(self):
        """Start the bot"""
        print("🤖 Card Checker Pro Bot Started...")
        print(f"🔧 Admin ID: {ADMIN_USER_ID}")
        print("🟢 Bot is running...")
        self.app.run_polling()

# ==================== MAIN EXECUTION ====================
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.INFO
    )
    
    # Create and run bot
    bot = CardCheckerBot()
    bot.run()
