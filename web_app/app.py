from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import os
import sys

sys.path.append("../level2_detector")
from hybrid_detector import detect_and_classify

app = Flask(__name__)
app.secret_key = "supersecretkey"

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/predict", methods=["POST"])
def predict():
    file = request.files["image"]
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    results = detect_and_classify(filepath)

    session["detections"] = results  # store for simulation

    return jsonify({
        "detections": results,
        "redirect_url": url_for("simulation")
    })

@app.route("/simulation")
def simulation():
    detections = session.get("detections", [])
    return render_template("simulation.html", detections=detections)

if __name__ == "__main__":
    app.run(debug=True)