# 🔍 CodeLens — AI Code Explainer
### Built 100% with Python (Flask)

## Setup & Run

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API Key**:
   - Rename `.env.example` to `.env`.
   - Open `.env` and paste your Groq API key: `GROQ_API_KEY=gsk_your_key_here`.
   - Get a key at [console.groq.com](https://console.groq.com/keys).

3. **Run the App**:
   ```bash
   python app.py
   ```

## GitHub Instructions

To upload this code to GitHub securely:

1. **Create a new repository** on GitHub.
2. **Initialize local repository**:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   ```
3. **Link and Push**:
   ```bash
   git remote add origin https://github.com/your-username/codelens.git
   git branch -M main
   git push -u origin main
   ```

> [!IMPORTANT]
> Your `.env` file is hidden by `.gitignore` to keep your API keys private. Never share your `.env` file on GitHub!

## Project Structure
```
codelens/
├── app.py              # Flask backend (Python)
├── requirements.txt    # Dependencies
├── templates/
│   └── index.html      # Full UI (Jinja2 template)
└── README.md
```

## Features
- 📌 Code summary
- 📖 Line-by-line explanation
- 🐛 Bug detection
- ⏱️ Time & Space complexity
- 💡 Improvement suggestions
- ✨ Refactor suggestion
- 🧒 Explain Like I'm 5
- 📂 Session history
- 🌙 Dark / Light mode
- 🔗 Share via URL
- 13+ languages supported
