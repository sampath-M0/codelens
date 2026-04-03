"""
CodeLens - AI Code Explainer
Full-stack Python/Flask application
"""

from flask import Flask, render_template, request, jsonify, session, send_from_directory
import json
import re
import urllib.request
import urllib.error
import os
import time
import zipfile
import io
import shutil
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(override=True)

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ── Language detection ───────────────────────────────────────────
LANG_PATTERNS = {
    "Python":     [r"def ", r"import ", r"print\(", r"elif ", r"#.*python", r"__name__"],
    "JavaScript": [r"function ", r"const ", r"let ", r"var ", r"=>", r"console\.log"],
    "TypeScript": [r"interface ", r": string", r": number", r": boolean", r"<T>"],
    "Java":       [r"public class", r"System\.out", r"void main", r"@Override"],
    "C++":        [r"#include", r"cout<<", r"int main\(\)", r"std::"],
    "Rust":       [r"fn ", r"let mut", r"println!", r"impl "],
    "Go":         [r"func ", r"package main", r"fmt\."],
    "PHP":        [r"<\?php", r"\$[a-z]"],
    "SQL":        [r"SELECT", r"INSERT", r"UPDATE", r"FROM", r"WHERE"],
    "HTML":       [r"<html", r"<div", r"<p>", r"<!DOCTYPE"],
    "Bash":       [r"#!/bin/bash", r"\$\{", r"echo "],
}

def detect_language(code: str, selected: str = "auto") -> str:
    if selected != "auto":
        return selected
    for lang, patterns in LANG_PATTERNS.items():
        for pat in patterns:
            if re.search(pat, code, re.IGNORECASE):
                return lang
    return "Unknown"


# ── Configuration ────────────────────────────────────────────────
# Groq API key (loaded from .env file)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# ── Groq API call ──────────────────────────────────────────
def call_groq(prompt: str, api_key: str) -> str:
    # Using Llama 3.3 70B via Groq
    model = "llama-3.3-70b-versatile"
    url = "https://api.groq.com/openai/v1/chat/completions"

    payload = json.dumps({
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are an expert code explainer. Always respond with valid JSON only. No markdown fences, no extra text."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "CodeLens/1.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"].strip()
            # Robustly extract JSON if AI included markdown blocks
            if "```" in text:
                # Look for JSON block
                match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
                if match:
                    text = match.group(1)
                else:
                    # Last resort: just strip fences
                    text = re.sub(r"```(?:json)?|```", "", text).strip()
            return text
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        print(f"!!! Groq API Error ({e.code}): {error_body}")
        raise Exception(f"Groq API returned {e.code}: {error_body}")
    except Exception as e:
        print(f"!!! Request Error: {str(e)}")
        raise e


def build_prompt(code: str, lang: str, opts: dict) -> str:
    detail_map = {
        "concise":  "Be very brief — 1-2 sentences per point.",
        "balanced": "Be clear and moderately detailed.",
        "detailed": "Be thorough and educational.",
    }
    detail_instr = detail_map.get(opts.get("detail", "balanced"), "")

    # Construct sections based on options
    sections = []
    if opts.get("summary"): sections.append('"summary": "Brief overview (1-2 sentences)"')
    if opts.get("lines"): sections.append('"lines": [{"lineNum": 1, "code": "...", "explanation": "..."}]')
    if opts.get("suggest"): sections.append('"suggestions": ["Tip 1", "Tip 2"]')
    if opts.get("complex"): sections.append('"complexity": {"time": "O(n)", "space": "O(1)", "timeNote": "...", "spaceNote": "..."}')
    if opts.get("bugs"): sections.append('"bugs": [{"line": 3, "description": "..."}]')
    if opts.get("refactor"): sections.append('"refactored": "cleaner version here"')
    if opts.get("eli5"): sections.append('"eli5": "simple explanation"')

    # Join sections with commas and newlines
    json_template = ",\n  ".join(sections) if sections else '"summary": "No options selected"'

    prompt = f"""Analyze this {lang} code. {detail_instr}

Code:
```{lang}
{code}
```

Return ONLY this JSON (include only requested fields):
{{
  {json_template}
}}

Rules:
- lines: max 15 most important lines only
- suggestions: exactly 2-3 actionable tips
- bugs: real issues only, empty array [] if code is clean
- refactored: complete rewrite as escaped string
- Return ONLY valid JSON. No markdown. No text outside JSON."""
    return prompt


# ── Routes ───────────────────────────────────────────────────────

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/explain", methods=["POST"])
def explain():
    data = request.json
    api_key = GROQ_API_KEY
    code = data.get("code")
    lang_sel = data.get("lang", "auto")
    opts = data.get("opts", {
        "summary": True, "lines": True, "suggest": True,
        "complex": True, "bugs": True, "refactor": False, "eli5": False
    })

    if not code:
        return jsonify({"error": "No code provided"}), 400
    if not api_key:
        return jsonify({"error": "Missing API Key. Please configure GROQ_API_KEY in your .env file."}), 400

    lang = detect_language(code, lang_sel)
    prompt = build_prompt(code, lang, opts)

    try:
        raw = call_groq(prompt, api_key)
        result = json.loads(raw)
        result["_lang"] = lang
        result["_lines_count"] = len(code.splitlines())
        return jsonify({"ok": True, "result": result, "lang": lang})
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        try:
            msg = json.loads(body).get("error", {}).get("message", str(e))
        except Exception:
            msg = str(e)
        return jsonify({"error": msg}), e.code
    except json.JSONDecodeError as e:
        return jsonify({"error": f"Failed to parse AI response: {e}"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/detect", methods=["POST"])
def detect():
    data = request.get_json()
    code = data.get("code", "")
    lang = detect_language(code)
    return jsonify({"lang": lang})


# ── File Upload ──────────────────────────────────────────────────

ALLOWED_EXTENSIONS = {
    'py', 'js', 'java', 'cpp', 'cc', 'h', 'hpp', 
    'ts', 'go', 'rs', 'php', 'rb', 'sql', 'html', 
    'css', 'sh', 'txt'
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    
    filename = file.filename
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    
    try:
        # Handle ZIP files
        if ext == 'zip':
            zip_buffer = io.BytesIO(file.read())
            with zipfile.ZipFile(zip_buffer, 'r') as zf:
                # Filter for code files only
                file_list = []
                for name in zf.namelist():
                    if any(name.lower().endswith(f".{e}") for e in ALLOWED_EXTENSIONS if e != 'zip'):
                        # Skip directories
                        if not name.endswith('/'):
                            file_list.append(name)
                
                if not file_list:
                    return jsonify({"error": "No supported code files found in the ZIP archive."}), 400
                
                # If there's only one file, return its content immediately
                if len(file_list) == 1:
                    content = zf.read(file_list[0]).decode('utf-8', errors='ignore')
                    return jsonify({
                        "ok": True, 
                        "type": "single", 
                        "filename": file_list[0], 
                        "content": content
                    })
                
                # Otherwise return the list of files for the user to choose
                return jsonify({
                    "ok": True, 
                    "type": "zip", 
                    "filename": filename, 
                    "files": file_list
                })
        
        # Handle direct code files
        if allowed_file(filename):
            content = file.read().decode('utf-8', errors='ignore')
            return jsonify({
                "ok": True, 
                "type": "single", 
                "filename": filename, 
                "content": content
            })
        else:
            return jsonify({"error": f"File type .{ext} not supported for analysis."}), 400
            
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500


@app.route("/api/upload/content", methods=["POST"])
def upload_zipped_content():
    # This route helps fetch specific file content from a recently uploaded zip
    # Since we don't persist, we'll ask the client to re-send the zip or 
    # we can just have the client send the zip and the target filename.
    # For simplicity, let's just make the /api/upload route smart.
    # Actually, the best way for a stateless API is:
    # Client sends: Zip file + Target filename
    
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    target = request.form.get('target')
    if not target:
        return jsonify({"error": "No target file specified"}), 400
        
    file = request.files['file']
    try:
        zip_buffer = io.BytesIO(file.read())
        with zipfile.ZipFile(zip_buffer, 'r') as zf:
            if target in zf.namelist():
                content = zf.read(target).decode('utf-8', errors='ignore')
                return jsonify({"ok": True, "content": content})
            else:
                return jsonify({"error": "File not found in archive"}), 404
    except Exception as e:
        return jsonify({"error": f"Extraction failed: {str(e)}"}), 500


if __name__ == "__main__":
    # host='0.0.0.0' allows access from other devices on the same network
    app.run(debug=True, host='0.0.0.0', port=5000)
