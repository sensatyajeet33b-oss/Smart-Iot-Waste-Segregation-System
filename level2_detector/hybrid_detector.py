import cv2
import numpy as np
import tensorflow as tf
from ultralytics import YOLO
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# ==============================
# Load Models
# ==============================

yolo_model = YOLO("yolov8s.pt")

waste_model = tf.keras.models.load_model(
    "../level1_classifier/model/waste_model_v2.keras"
)

IMG_SIZE = 224
CONF_THRESHOLD = 0.25
PADDING_RATIO = 0.15  # 15% padding

# ==============================
# RULE-BASED MAPPING
# ==============================

WET_CLASSES = {
    "banana", "apple", "orange", "sandwich",
    "broccoli", "carrot", "hot dog",
    "pizza", "donut", "cake"
}

DRY_CLASSES = {
    "bottle", "cup", "wine glass", "fork",
    "knife", "spoon", "bowl", "chair",
    "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "refrigerator"
}

# ==============================
# Helper: Add Padding
# ==============================

def add_padding(x1, y1, x2, y2, img_shape):
    h, w = img_shape[:2]

    box_width = x2 - x1
    box_height = y2 - y1

    pad_x = int(box_width * PADDING_RATIO)
    pad_y = int(box_height * PADDING_RATIO)

    x1 = max(0, x1 - pad_x)
    y1 = max(0, y1 - pad_y)
    x2 = min(w, x2 + pad_x)
    y2 = min(h, y2 + pad_y)

    return x1, y1, x2, y2


# ==============================
# Hybrid Detection
# ==============================

def detect_and_classify(image_path):

    image = cv2.imread(image_path)

    if image is None:
        raise ValueError("Image not found or invalid path.")

    original = image.copy()
    h, w = original.shape[:2]

    results = yolo_model(image, conf=0.2, iou=0.5, imgsz=800)

    output_objects = []

    for box in results[0].boxes:

        confidence = float(box.conf[0])
        if confidence < CONF_THRESHOLD:
            continue

        cls_id = int(box.cls[0])
        label = yolo_model.names[cls_id]

        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())

        # Add padding safely
        x1, y1, x2, y2 = add_padding(x1, y1, x2, y2, original.shape)

        # Compute center (after padding)
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)

        waste_type = None
        waste_conf = None

        # ======================
        # RULE-BASED DECISION
        # ======================

        if label in WET_CLASSES:
            waste_type = "WET"
            waste_conf = 95.0

        elif label in DRY_CLASSES:
            waste_type = "DRY"
            waste_conf = 95.0

        else:
            # ======================
            # Level-1 Classifier
            # ======================

            crop = original[y1:y2, x1:x2]

            if crop.size == 0:
                continue

            crop_resized = cv2.resize(crop, (IMG_SIZE, IMG_SIZE))
            crop_processed = preprocess_input(crop_resized)
            crop_processed = np.expand_dims(crop_processed, axis=0)

            pred = waste_model.predict(crop_processed, verbose=0)[0][0]

            if pred > 0.5:
                waste_type = "WET"
                waste_conf = float(pred * 100)
            else:
                waste_type = "DRY"
                waste_conf = float((1 - pred) * 100)

        output_objects.append({
            "object": label,
            "waste_type": waste_type,
            "confidence": round(waste_conf, 2),
            "center": [center_x, center_y]
        })

    # ==============================
    # FULL IMAGE FALLBACK
    # ==============================

    if len(output_objects) == 0:

        img_resized = cv2.resize(original, (IMG_SIZE, IMG_SIZE))
        img_processed = preprocess_input(img_resized)
        img_processed = np.expand_dims(img_processed, axis=0)

        pred = waste_model.predict(img_processed, verbose=0)[0][0]

        if pred > 0.5:
            waste_type = "WET"
            waste_conf = float(pred * 100)
        else:
            waste_type = "DRY"
            waste_conf = float((1 - pred) * 100)

        output_objects.append({
            "object": "Full Image",
            "waste_type": waste_type,
            "confidence": round(waste_conf, 2),
            "center": [w // 2, h // 2]  # image center
        })

    return output_objects