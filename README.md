# SafeRoute AI — Enhanced Arduino + AI Accident Response Prototype

A polished Flask dashboard for demonstrating **post-accident detection**. It supports manual simulation and optional Arduino Uno + MPU6050 serial input, a Gaussian Naive Bayes classifier, browser GPS capture, incident history, and a fixed India emergency number display (112).

## Quick start (Windows)
1. Extract the ZIP.
2. Install Python 3.10+.
3. Open PowerShell in `SafeRoute_AI_Enhanced`.
4. Run:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python app.py
   ```
5. Open `http://127.0.0.1:5000`.

## Demonstrate without hardware
On the Overview page, keep **Simulation mode** selected.
- Normal driving: low acceleration/vibration/tilt.
- Impact scenario: elevated acceleration, vibration, tilt and sudden stop.
- Rollover scenario: larger tilt and angular rate.
Click **Analyse with AI**. The result shows the class, model confidence, both class scores, signal explanation and response workflow. Use **Get GPS location** to request browser location permission, or enter coordinates manually.

## Arduino Uno connection (optional)
### Hardware
- Arduino Uno R3
- MPU6050 module
- USB cable
- Optional GPS module (not required for the basic demo)

### MPU6050 wiring
- VCC -> module-appropriate supply (check breakout board specification)
- GND -> GND
- SDA -> A4 on Uno R3
- SCL -> A5 on Uno R3

### Upload sketch
1. Install Arduino IDE.
2. Install libraries **Adafruit MPU6050** and **Adafruit Unified Sensor** from Library Manager.
3. Open `arduino/SafeRoute_MPU6050.ino`.
4. Select Arduino Uno and the correct port; upload.
5. Close Arduino IDE Serial Monitor (only one app can own the port).
6. Start Flask. On Overview choose **Arduino mode**.
7. Enter the port (e.g. `COM3`, `COM4`, `/dev/ttyACM0` or `/dev/ttyUSB0`) and click Connect.
8. Wait for incoming readings, then click Analyse with AI.

The included sketch sends JSON telemetry over USB serial at 9600 baud. The Python app reads it through pyserial. The website uses the most recent received packet when Analyse is clicked. For a real GPS module, extend the sketch to parse NMEA data and emit `latitude` and `longitude` fields; alternatively use browser GPS on the dashboard.

## AI role (explain this to the evaluator)
The AI layer is the **Gaussian Naive Bayes classifier** in `app.py`:
- Input features: acceleration magnitude (g), vibration score, vehicle tilt (degrees), sudden-stop flag and angular rate (degrees/second).
- Training: included labelled example records are synthetic educational samples.
- Prediction: computes class likelihoods and selects `Normal Movement` or `Possible Accident`.
- Explainability: the dashboard lists threshold-based signal descriptions alongside the model result. These descriptions are supporting indicators, not proof of a collision.
- K-means is discussed as a separate unsupervised-learning extension for grouping verified GPS incident records. This build does not invent real accident hotspots.

## Data and limitations
- Incident records are stored in `saferoute.db` (SQLite) and persist across restarts.
- Browser geolocation works on localhost or HTTPS and requires user permission.
- Serial connection is optional; the app can run fully in simulation mode.
- Model training data is small and synthetic. Confidence is a model score, **not** a calibrated real-world accident probability. False positives and false negatives are possible.
- Arduino example sensor features are demonstration approximations and are not calibrated for vehicle crash detection.
- This project does not automatically dial 112, send SMS, or connect to India's emergency response control room. The `tel:112` link only opens a dialler after a human taps it. Do not test-call 112.
- This is a classroom prototype and must never be relied upon for real emergency protection.

## Project structure
```
SafeRoute_AI_Enhanced/
├── app.py
├── requirements.txt
├── README.md
├── saferoute.db          # created automatically at first run
├── arduino/
│   └── SafeRoute_MPU6050.ino
├── static/
│   ├── app.js
│   └── style.css
└── templates/
    ├── base.html
    ├── index.html
    ├── history.html
    ├── hotspots.html
    └── learn.html
```
