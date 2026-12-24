from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
import sqlite3, os
from datetime import date, datetime, timedelta
from werkzeug.utils import secure_filename

BASE=os.path.dirname(__file__)
DB=os.path.join(BASE,"maintenance.db")
UPLOAD=os.path.join(BASE,"static","uploads")
os.makedirs(UPLOAD,exist_ok=True)
app=Flask(__name__)
app.secret_key="change-this-secret-key"
app.config["MAX_CONTENT_LENGTH"]=8*1024*1024
ALLOWED={"png","jpg","jpeg","webp"}

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c

def init_db():
    c=conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS equipment(
      id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
      category TEXT, location TEXT, criticality TEXT DEFAULT 'Normale',
      status TEXT DEFAULT 'En service', commissioned_on TEXT, notes TEXT);
    CREATE TABLE IF NOT EXISTS work_orders(
      id INTEGER PRIMARY KEY, equipment_id INTEGER NOT NULL REFERENCES equipment(id),
      title TEXT NOT NULL, description TEXT, urgency TEXT NOT NULL,
      status TEXT DEFAULT 'Ouvert', reported_at TEXT NOT NULL, started_at TEXT,
      closed_at TEXT, downtime_hours REAL DEFAULT 0, photo TEXT, resolution TEXT);
    CREATE TABLE IF NOT EXISTS parts(
      id INTEGER PRIMARY KEY, sku TEXT UNIQUE, name TEXT NOT NULL, unit TEXT DEFAULT 'u');
    CREATE TABLE IF NOT EXISTS work_order_parts(
      id INTEGER PRIMARY KEY, work_order_id INTEGER REFERENCES work_orders(id) ON DELETE CASCADE,
      part_id INTEGER REFERENCES parts(id), quantity REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS preventive_tasks(
      id INTEGER PRIMARY KEY, equipment_id INTEGER NOT NULL REFERENCES equipment(id),
      title TEXT NOT NULL, frequency_days INTEGER NOT NULL, last_done TEXT, next_due TEXT,
      responsible TEXT, active INTEGER DEFAULT 1);
    """)
    if c.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]==0:
        today=date.today()
        eq=[
        ("PMP-001","Pompe centrifuge P-01","Pompage","Salle des pompes","Critique","En service","2022-03-14","Alimentation eau process"),
        ("CMP-002","Compresseur d'air C-02","Air comprimé","Atelier mécanique","Élevée","En service","2021-08-02","Pression nominale 8 bar"),
        ("MTR-003","Moteur électrique M-03","Électrique","Ligne de production 1","Normale","En service","2023-01-18","Moteur 15 kW"),
        ("GEN-004","Groupe électrogène GE-04","Énergie","Local énergie","Critique","En service","2020-11-09","Groupe de secours")]
        c.executemany("INSERT INTO equipment(code,name,category,location,criticality,status,commissioned_on,notes) VALUES(?,?,?,?,?,?,?,?)",eq)
        parts=[("BRG-6205","Roulement 6205","u"),("FIL-001","Filtre à air","u"),("OIL-15W40","Huile moteur 15W40","L"),("SEA-025","Joint mécanique 25 mm","u")]
        c.executemany("INSERT INTO parts(sku,name,unit) VALUES(?,?,?)",parts)
        now=datetime.now()
        orders=[
        (1,"Fuite sur garniture mécanique","Fuite détectée au niveau de la pompe.","Critique","Ouvert",(now-timedelta(hours=3)).isoformat(timespec="minutes"),None,None,0,None,None),
        (2,"Baisse de pression réseau air","Pression instable, contrôle du filtre requis.","Haute","En cours",(now-timedelta(days=1)).isoformat(timespec="minutes"),(now-timedelta(hours=20)).isoformat(timespec="minutes"),None,2.5,None,None),
        (3,"Vibration anormale moteur","Vérifier alignement et roulements.","Moyenne","Résolu",(now-timedelta(days=5)).isoformat(timespec="minutes"),(now-timedelta(days=5,hours=-1)).isoformat(timespec="minutes"),(now-timedelta(days=5,hours=-3)).isoformat(timespec="minutes"),2,"","Alignement corrigé et essai satisfaisant."),
        (4,"Contrôle batterie démarrage","Inspection préventive après alerte tension.","Haute","Résolu",(now-timedelta(days=12)).isoformat(timespec="minutes"),(now-timedelta(days=12)).isoformat(timespec="minutes"),(now-timedelta(days=12,hours=-2)).isoformat(timespec="minutes"),1.5,None,"Cosses nettoyées, tension conforme.")]
        c.executemany("""INSERT INTO work_orders(equipment_id,title,description,urgency,status,reported_at,started_at,closed_at,downtime_hours,photo,resolution)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",orders)
        c.executemany("INSERT INTO work_order_parts(work_order_id,part_id,quantity) VALUES(?,?,?)",[(3,1,2),(4,3,4)])
        for eid,title,freq,last,responsible in [
          (1,"Inspection pompe et recherche de fuite",30,(today-timedelta(days=24)).isoformat(),"Technicien mécanique"),
          (2,"Vidange et contrôle filtre compresseur",90,(today-timedelta(days=86)).isoformat(),"Technicien utilités"),
          (3,"Contrôle serrage connexions moteur",60,(today-timedelta(days=40)).isoformat(),"Électricien"),
          (4,"Essai à vide et contrôle batterie",30,(today-timedelta(days=32)).isoformat(),"Technicien énergie")]:
            ld=date.fromisoformat(last)
            c.execute("INSERT INTO preventive_tasks(equipment_id,title,frequency_days,last_done,next_due,responsible) VALUES(?,?,?,?,?,?)",
                      (eid,title,freq,last,(ld+timedelta(days=freq)).isoformat(),responsible))
    c.commit(); c.close()

@app.route("/")
def dashboard():
    c=conn()
    opened=c.execute("SELECT COUNT(*) FROM work_orders WHERE status IN ('Ouvert','En cours')").fetchone()[0]
    critical=c.execute("SELECT COUNT(*) FROM work_orders WHERE urgency='Critique' AND status!='Résolu'").fetchone()[0]
    total=c.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0]
    resolved=c.execute("SELECT COUNT(*) FROM work_orders WHERE status='Résolu'").fetchone()[0]
    rate=round(resolved*100/total) if total else 0
    downtime=c.execute("SELECT COALESCE(SUM(downtime_hours),0) FROM work_orders WHERE reported_at>=?",(date.today().replace(day=1).isoformat(),)).fetchone()[0]
    recent=c.execute("""SELECT w.*,e.name equipment FROM work_orders w JOIN equipment e ON e.id=w.equipment_id ORDER BY w.id DESC LIMIT 6""").fetchall()
    due=c.execute("""SELECT p.*,e.name equipment,e.code FROM preventive_tasks p JOIN equipment e ON e.id=p.equipment_id
      WHERE p.active=1 AND p.next_due<=? ORDER BY p.next_due LIMIT 5""",( (date.today()+timedelta(days=7)).isoformat(),)).fetchall()
    c.close()
    return render_template("dashboard.html",opened=opened,critical=critical,rate=rate,downtime=round(downtime,1),recent=recent,due=due)

@app.route("/declare",methods=["GET","POST"])
def declare():
    c=conn()
    if request.method=="POST":
        eid=request.form.get("equipment_id"); title=request.form.get("title","").strip()
        if not eid or not title:
            flash("Choisissez un équipement et renseignez le problème."); return redirect(url_for("declare"))
        photo=request.files.get("photo"); filename=None
        if photo and photo.filename and "." in photo.filename and photo.filename.rsplit(".",1)[1].lower() in ALLOWED:
            filename=datetime.now().strftime("%Y%m%d%H%M%S_")+secure_filename(photo.filename)
            photo.save(os.path.join(UPLOAD,filename))
        c.execute("""INSERT INTO work_orders(equipment_id,title,description,urgency,status,reported_at,photo)
          VALUES(?,?,?,?,'Ouvert',?,?)""",(eid,title,request.form.get("description"),request.form.get("urgency","Moyenne"),datetime.now().isoformat(timespec="minutes"),filename))
        c.commit(); c.close(); flash("Ordre de travail déclaré avec succès."); return redirect(url_for("dashboard"))
    equipment=c.execute("SELECT * FROM equipment ORDER BY name").fetchall(); c.close()
    return render_template("declare.html",equipment=equipment)

@app.route("/equipment")
def equipment_list():
    c=conn(); rows=c.execute("SELECT e.*,COUNT(w.id) interventions FROM equipment e LEFT JOIN work_orders w ON w.equipment_id=e.id GROUP BY e.id ORDER BY e.name").fetchall(); c.close()
    return render_template("equipment.html",equipment=rows)

@app.route("/equipment/<int:eid>")
def equipment_detail(eid):
    c=conn(); e=c.execute("SELECT * FROM equipment WHERE id=?",(eid,)).fetchone()
    if not e: c.close(); return "Équipement introuvable",404
    orders=c.execute("SELECT * FROM work_orders WHERE equipment_id=? ORDER BY reported_at DESC",(eid,)).fetchall()
    tasks=c.execute("SELECT * FROM preventive_tasks WHERE equipment_id=? ORDER BY next_due",(eid,)).fetchall()
    parts=c.execute("""SELECT w.title,p.name,wp.quantity,p.unit,w.reported_at FROM work_order_parts wp
      JOIN parts p ON p.id=wp.part_id JOIN work_orders w ON w.id=wp.work_order_id
      WHERE w.equipment_id=? ORDER BY w.reported_at DESC""",(eid,)).fetchall()
    c.close(); return render_template("equipment_detail.html",e=e,orders=orders,tasks=tasks,parts=parts)

@app.route("/calendar",methods=["GET","POST"])
def calendar():
    c=conn()
    if request.method=="POST":
        c.execute("UPDATE preventive_tasks SET last_done=?,next_due=? WHERE id=?",
          (date.today().isoformat(),(date.today()+timedelta(days=int(request.form["frequency_days"]))).isoformat(),request.form["task_id"]))
        c.commit(); flash("Maintenance enregistrée et prochaine échéance recalculée.")
    tasks=c.execute("""SELECT p.*,e.name equipment,e.code FROM preventive_tasks p JOIN equipment e ON e.id=p.equipment_id
      WHERE p.active=1 ORDER BY p.next_due""").fetchall()
    equipment=c.execute("SELECT * FROM equipment ORDER BY name").fetchall()
    c.close(); return render_template("calendar.html",tasks=tasks,equipment=equipment,today=date.today().isoformat())

@app.route("/orders/<int:wid>/status",methods=["POST"])
def update_status(wid):
    status=request.form.get("status")
    if status not in ["Ouvert","En cours","Résolu"]: return "Statut invalide",400
    c=conn()
    if status=="Résolu":
        c.execute("UPDATE work_orders SET status=?,closed_at=?,resolution=? WHERE id=?",(status,datetime.now().isoformat(timespec="minutes"),request.form.get("resolution","Intervention terminée."),wid))
    elif status=="En cours":
        c.execute("UPDATE work_orders SET status=?,started_at=? WHERE id=?",(status,datetime.now().isoformat(timespec="minutes"),wid))
    else: c.execute("UPDATE work_orders SET status=? WHERE id=?",(status,wid))
    c.commit(); c.close(); flash("Ordre de travail mis à jour."); return redirect(request.referrer or url_for("dashboard"))

if __name__=="__main__":
    init_db()
    app.run(debug=True)
