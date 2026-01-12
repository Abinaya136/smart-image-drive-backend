from flask import Flask, request, jsonify
from flask_cors import CORS
import os, json, requests, base64, hashlib, io
from datetime import datetime
from PIL import Image

UPLOAD_FOLDER = "uploads"
DATA_FILE = "images.json"

app = Flask(__name__)
CORS(app)

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# ---------------- Helper Functions ----------------
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return []

def save_image_data(filename):
    data = load_data()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data.append({"name": filename, "time": timestamp})
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)
    return timestamp

def image_to_base64(image_bytes):
    return base64.b64encode(image_bytes).decode("utf-8")

def hash_bytes(image_bytes):
    return hashlib.sha256(image_bytes).hexdigest()

# ---------------- Upload from Device ----------------
@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return {"error": "No file part"}, 400

    file = request.files["file"]
    if file.filename == "":
        return {"error": "No selected file"}, 400

    filename = file.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    timestamp = save_image_data(filename)

    with open(filepath, "rb") as f:
        image_bytes = f.read()
        image_base64 = image_to_base64(image_bytes)

    return jsonify({
        "message": "File uploaded",
        "name": filename,
        "time": timestamp,
        "image_base64": image_base64
    })

# ---------------- Upload from Drive Link (Fixed) ----------------
@app.route("/upload-link", methods=["POST"])
def upload_from_link():
    data = request.json
    link = data.get("link")
    if not link:
        return {"error": "No link provided"}, 400

    try:
        # Handle Google Drive links
        file_id = None
        if "drive.google.com" in link:
            if "/d/" in link:
                file_id = link.split("/d/")[1].split("/")[0]
            elif "id=" in link:
                file_id = link.split("id=")[1].split("&")[0]

            if file_id:
                direct_link = f"https://drive.google.com/uc?export=download&id={file_id}"
            else:
                direct_link = link
        else:
            direct_link = link

        # Download image
        response = requests.get(direct_link)
        if response.status_code != 200:
            return {"error": f"Failed to download image, status: {response.status_code}"}, 400

        image_bytes = response.content

        # Verify image
        try:
            img = Image.open(io.BytesIO(image_bytes))
            img.verify()
        except Exception:
            return {"error": "Downloaded file is not a valid image"}, 400

        # Save image
        filename = f"drive_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        with open(filepath, "wb") as f:
            f.write(image_bytes)

        timestamp = save_image_data(filename)
        image_base64 = image_to_base64(image_bytes)

        return jsonify({
            "message": "Image uploaded from link",
            "name": filename,
            "time": timestamp,
            "image_base64": image_base64
        })

    except Exception as e:
        return {"error": str(e)}, 400

# ---------------- Search Image by Content ----------------
@app.route("/search", methods=["POST"])
def search():
    if "file" not in request.files:
        return {"error": "No file part"}, 400

    search_file = request.files["file"]
    search_bytes = search_file.read()
    search_hash = hash_bytes(search_bytes)

    matches = []
    data = load_data()
    for img in data:
        path = os.path.join(UPLOAD_FOLDER, img["name"])
        if os.path.exists(path):
            with open(path, "rb") as f:
                file_bytes = f.read()
                if hash_bytes(file_bytes) == search_hash:
                    matches.append({
                        "name": img["name"],
                        "time": img["time"],
                        "image_base64": image_to_base64(file_bytes)
                    })

    return jsonify(matches)

# ---------------- List All Images ----------------
@app.route("/images")
def all_images():
    all_data = load_data()
    for img in all_data:
        path = os.path.join(UPLOAD_FOLDER, img["name"])
        if os.path.exists(path):
            with open(path, "rb") as f:
                img["image_base64"] = image_to_base64(f.read())
    return jsonify(all_data)

# ---------------- Run Server ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
