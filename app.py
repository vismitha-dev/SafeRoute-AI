from flask import Flask, render_template, request, jsonify
from datetime import datetime, timezone
import math, os, sqlite3, threading, time, json

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "saferoute-local-demo")
DB_PATH = os.path.join(os.path.dirname(__file__), "saferoute.db")
EMERGENCY_NUMBER = "112"
latest_reading = {"connected": False, "source": "Simulation", "updated_at": None}
serial_state = {"running": False, "port": "", "message": "Hardware not connected"}
serial_lock = threading.Lock()

# Synthetic educational training examples. Replace with labelled, calibrated data
# before making any safety claims. Features: acceleration g, vibration 0-10,
# tilt degrees, sudden-stop flag, angular-rate deg/s.
TRAINING = []
normal = [
    (0.3,0.4,2,0,8),(0.7,0.6,4,0,12),(1.1,0.8,7,0,18),
    (1.5,1.0,9,0,22),(0.5,0.3,1,0,5),(2.0,1.2,12,0,25),
    (1.8,0.9,6,0,15),(0.9,1.1,10,0,20),(2.3,1.5,14,0,28),
    (1.2,0.7,5,0,10),(2.6,1.8,16,0,32),(0.8,0.5,3,0,9),
]
accident = [
    (4.8,7.5,38,1,110),(6.2,8.1,52,1,145),(5.5,6.8,44,1,125),
    (7.1,9.0,61,1,170),(4.2,7.0,35,1,100),(8.0,9.5,70,1,190),
    (5.0,8.7,48,1,155),(6.8,7.8,57,1,160),(3.9,6.5,32,1,95),
    (7.5,8.8,66,1,180),(4.5,8.0,42,1,130),(6.0,7.2,50,1,140),
]
for row in normal: TRAINING.append((*row, "Normal Movement"))
for row in accident: TRAINING.append((*row, "Possible Accident"))

def train_gaussian_nb(rows):
    labels = sorted({r[-1] for r in rows})
    model = {}
    for label in labels:
        subset = [r for r in rows if r[-1] == label]
        stats = []
        for col in zip(*[r[:5] for r in subset]):
            mean = sum(col)/len(col)
            var = sum((x-mean)**2 for x in col)/max(1,len(col)-1)
            stats.append((mean, max(var, 0.05)))
        model[label] = {"prior": len(subset)/len(rows), "stats": stats}
    return model

MODEL = train_gaussian_nb(TRAINING)

def predict(values):
    logs = {}
    for label, info in MODEL.items():
        score = math.log(info["prior"])
        for value, (mean, var) in zip(values, info["stats"]):
            score += -0.5*math.log(2*math.pi*var) - ((value-mean)**2)/(2*var)
        logs[label] = score
    mx = max(logs.values())
    probs = {k: math.exp(v-mx) for k,v in logs.items()}
    total = sum(probs.values())
    probs = {k:v/total for k,v in probs.items()}
    label = max(probs, key=probs.get)
    return label, round(probs[label]*100, 1), {k:round(v*100,1) for k,v in probs.items()}

def explanation(v):
    a, vib, tilt, stop, gyro = v
    reasons=[]
    if a >= 3.5: reasons.append("high acceleration magnitude")
    if vib >= 6: reasons.append("strong vibration / impact signature")
    if tilt >= 30: reasons.append("large vehicle tilt")
    if stop == 1: reasons.append("sudden-stop indicator")
    if gyro >= 85: reasons.append("rapid angular rotation")
    return reasons or ["readings remain within the demo model's normal range"]

def db():
    con=sqlite3.connect(DB_PATH)
    con.row_factory=sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS incidents(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, label TEXT,
        confidence REAL, acceleration REAL, vibration REAL, tilt REAL,
        sudden_stop INTEGER, gyro REAL, latitude REAL, longitude REAL,
        source TEXT, status TEXT)""")
    con.commit()
    return con

def save_incident(d):
    con=db()
    cur=con.execute("""INSERT INTO incidents(created_at,label,confidence,acceleration,vibration,tilt,
        sudden_stop,gyro,latitude,longitude,source,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
        (datetime.now().astimezone().isoformat(timespec="seconds"),d["label"],d["confidence"],
         d["acceleration"],d["vibration"],d["tilt"],d["sudden_stop"],d["gyro"],
         d.get("latitude"),d.get("longitude"),d.get("source","Simulation"),
         "Alert prepared" if d["label"]=="Possible Accident" else "Normal"))
    con.commit(); d["id"]=cur.lastrowid; con.close()
    return d

def get_incidents(limit=30):
    con=db()
    rows=[dict(r) for r in con.execute("SELECT * FROM incidents ORDER BY id DESC LIMIT ?",(limit,))]
    con.close()
    return rows

@app.route("/")
def index():
    incidents=get_incidents(6)
    all_rows=get_incidents(1000)
    accidents=sum(1 for r in all_rows if r["label"]=="Possible Accident")
    return render_template("index.html", incidents=incidents, total=len(all_rows), accidents=accidents,
                           latest=latest_reading, serial=serial_state, emergency=EMERGENCY_NUMBER)

@app.route("/api/detect", methods=["POST"])
def detect():
    data=request.get_json(silent=True) or request.form
    try:
        vals=[float(data.get("acceleration",0)),float(data.get("vibration",0)),
              float(data.get("tilt",0)),int(data.get("sudden_stop",0)),float(data.get("gyro",0))]
        a,vib,tilt,stop,gyro=vals
        if not (0<=a<=20 and 0<=vib<=10 and 0<=tilt<=180 and stop in (0,1) and 0<=gyro<=1000):
            raise ValueError()
        lat=data.get("latitude"); lon=data.get("longitude")
        lat=float(lat) if lat not in (None,"") else None
        lon=float(lon) if lon not in (None,"") else None
        if (lat is None)!=(lon is None): raise ValueError()
        if lat is not None and not (-90<=lat<=90 and -180<=lon<=180): raise ValueError()
    except (ValueError,TypeError):
        return jsonify(error="Invalid sensor values or GPS coordinates."),400
    label,conf,probs=predict(vals)
    source=str(data.get("source","Simulation"))[:40]
    event={"label":label,"confidence":conf,"probabilities":probs,
           "acceleration":a,"vibration":vib,"tilt":tilt,"sudden_stop":stop,"gyro":gyro,
           "latitude":lat,"longitude":lon,"source":source,"reasons":explanation(vals),
           "alert_prepared":label=="Possible Accident","helpline":EMERGENCY_NUMBER,
           "map_url":f"https://www.google.com/maps?q={lat},{lon}" if lat is not None else None,
           "timestamp":datetime.now().astimezone().strftime("%d %b %Y, %I:%M:%S %p")}
    save_incident(event)
    latest_reading.update({"connected":source=="Arduino","source":source,"updated_at":event["timestamp"],"values":vals})
    return jsonify(event)

@app.route("/api/status")
def status():
    return jsonify({"hardware":serial_state,"latest":latest_reading,"emergency_number":EMERGENCY_NUMBER})

@app.route("/api/incidents")
def incidents_api():
    return jsonify(get_incidents(100))

@app.route("/api/serial/start", methods=["POST"])
def serial_start():
    payload=request.get_json(silent=True) or {}
    port=str(payload.get("port","")).strip()
    if not port: return jsonify(error="Enter a serial port such as COM3 or /dev/ttyACM0."),400
    try:
        import serial
    except ImportError:
        return jsonify(error="pyserial is not installed. Run: pip install -r requirements.txt"),400
    with serial_lock:
        if serial_state["running"]: return jsonify(error="Serial reader is already running."),400
        serial_state.update({"running":True,"port":port,"message":"Connecting..."})
    def reader():
        try:
            with serial.Serial(port,9600,timeout=1) as ser:
                time.sleep(2)
                serial_state["message"]="Connected — receiving Arduino JSON"
                while serial_state["running"]:
                    line=ser.readline().decode("utf-8","ignore").strip()
                    if not line: continue
                    try:
                        item=json.loads(line)
                        required=("acceleration","vibration","tilt","sudden_stop")
                        if not all(k in item for k in required): continue
                        latest_reading.update({"connected":True,"source":"Arduino","updated_at":datetime.now().astimezone().strftime("%H:%M:%S"),"values":item})
                        # Optional GPS fields may be sent by a GPS module/parser.
                        item["source"]="Arduino"
                        # Keep latest sample visible; operator presses Analyse to classify.
                        latest_reading["sample"]=item
                    except (json.JSONDecodeError,TypeError): continue
        except Exception as exc:
            serial_state["message"]="Connection error: "+str(exc)
        finally:
            serial_state["running"]=False
            latest_reading["connected"]=False
    threading.Thread(target=reader,daemon=True).start()
    return jsonify(ok=True,message="Serial connection requested.")

@app.route("/api/serial/stop", methods=["POST"])
def serial_stop():
    serial_state["running"]=False
    serial_state["message"]="Disconnected"
    latest_reading["connected"]=False
    return jsonify(ok=True)

@app.route("/learn")
def learn():
    return render_template("learn.html")

@app.route("/history")
def history():
    return render_template("history.html", incidents=get_incidents(100))

@app.route("/hotspots")
def hotspots():
    # No real accident dataset is bundled; this page explicitly labels demo clustering.
    return render_template("hotspots.html")

if __name__=="__main__":
    db()
    app.run(host="127.0.0.1",port=5000,debug=False)
