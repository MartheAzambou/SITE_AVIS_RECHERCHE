from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'cameroun_recherche_secret_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 Mo max

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ADMIN_PASSWORD = "admin1234"  # ← Changez ce mot de passe !

db = SQLAlchemy(app)

# ─────────────────────────────────────────────
# MODÈLES DE LA BASE DE DONNÉES
# ─────────────────────────────────────────────

class PersonneDisparue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # Infos personne
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(100), nullable=False)
    sexe = db.Column(db.String(10), nullable=False)
    age = db.Column(db.Integer)
    taille = db.Column(db.String(20))
    habillement = db.Column(db.Text)
    quartier = db.Column(db.String(100))
    ville = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    photo = db.Column(db.String(200))
    date_disparition = db.Column(db.String(20))
    # Infos contact
    contact_nom = db.Column(db.String(100))
    contact_telephone = db.Column(db.String(20))
    contact_email = db.Column(db.String(100))
    # Statut
    statut = db.Column(db.String(20), default='recherche')
    date_declaration = db.Column(db.DateTime, default=datetime.utcnow)
    # Relation avec les signalements
    signalements = db.relationship('Signalement', backref='personne',
                                   lazy=True, cascade='all, delete-orphan')


class Signalement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    personne_id = db.Column(db.Integer, db.ForeignKey('personne_disparue.id'),
                            nullable=False)
    # Lieu de l'aperçu
    ville_vu = db.Column(db.String(100), nullable=False)
    quartier_vu = db.Column(db.String(100))
    date_vu = db.Column(db.String(20))
    description_vu = db.Column(db.Text)
    # Coordonnées du témoin
    temoin_nom = db.Column(db.String(100))
    temoin_telephone = db.Column(db.String(20))
    # Date du signalement
    date_signalement = db.Column(db.DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────
# FONCTIONS UTILITAIRES
# ─────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

@app.route('/')
def index():
    total = PersonneDisparue.query.count()
    en_recherche = PersonneDisparue.query.filter_by(statut='recherche').count()
    retrouves = PersonneDisparue.query.filter_by(statut='retrouve').count()

    # Données pour diagramme par ville
    villes = db.session.query(
        PersonneDisparue.ville,
        db.func.count(PersonneDisparue.id)
    ).group_by(PersonneDisparue.ville).all()

    # Données pour diagramme par quartier
    quartiers = db.session.query(
        PersonneDisparue.quartier,
        db.func.count(PersonneDisparue.id)
    ).filter(PersonneDisparue.quartier != None,
             PersonneDisparue.quartier != '').group_by(
             PersonneDisparue.quartier).all()

    # Données signalements par ville (zones où la personne a été aperçue)
    signalements_villes = db.session.query(
        Signalement.ville_vu,
        db.func.count(Signalement.id)
    ).group_by(Signalement.ville_vu).all()

    return render_template('index.html',
        total=total,
        en_recherche=en_recherche,
        retrouves=retrouves,
        villes=villes,
        quartiers=quartiers,
        signalements_villes=signalements_villes
    )


@app.route('/declarer', methods=['GET', 'POST'])
def declarer():
    if request.method == 'POST':
        photo_filename = None
        if 'photo' in request.files:
            photo = request.files['photo']
            if photo and allowed_file(photo.filename):
                filename = secure_filename(photo.filename)
                unique_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{filename}"
                photo.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                photo_filename = unique_name

        personne = PersonneDisparue(
            nom=request.form['nom'],
            prenom=request.form['prenom'],
            sexe=request.form['sexe'],
            age=request.form.get('age') or None,
            taille=request.form.get('taille'),
            habillement=request.form.get('habillement'),
            quartier=request.form.get('quartier'),
            ville=request.form['ville'],
            description=request.form.get('description'),
            photo=photo_filename,
            date_disparition=request.form.get('date_disparition'),
            contact_nom=request.form.get('contact_nom'),
            contact_telephone=request.form.get('contact_telephone'),
            contact_email=request.form.get('contact_email'),
        )
        db.session.add(personne)
        db.session.commit()
        flash('Déclaration soumise avec succès !', 'success')
        return redirect(url_for('fiches'))

    return render_template('declarer.html')


@app.route('/fiches')
def fiches():
    statut_filtre = request.args.get('statut', 'tous')
    ville_filtre = request.args.get('ville', '')

    query = PersonneDisparue.query
    if statut_filtre == 'recherche':
        query = query.filter_by(statut='recherche')
    elif statut_filtre == 'retrouve':
        query = query.filter_by(statut='retrouve')
    if ville_filtre:
        query = query.filter(
            PersonneDisparue.ville.ilike(f'%{ville_filtre}%'))

    personnes = query.order_by(
        PersonneDisparue.date_declaration.desc()).all()

    return render_template('fiches.html',
        personnes=personnes,
        statut_filtre=statut_filtre,
        ville_filtre=ville_filtre
    )


@app.route('/fiche/<int:id>')
def detail(id):
    personne = PersonneDisparue.query.get_or_404(id)
    signalements = Signalement.query.filter_by(personne_id=id)\
                   .order_by(Signalement.date_signalement.desc()).all()
    return render_template('detail.html',
                           personne=personne,
                           signalements=signalements)


@app.route('/fiche/<int:id>/signaler', methods=['POST'])
def signaler(id):
    PersonneDisparue.query.get_or_404(id)  # vérifie que la personne existe
    signalement = Signalement(
        personne_id=id,
        ville_vu=request.form['ville_vu'],
        quartier_vu=request.form.get('quartier_vu'),
        date_vu=request.form.get('date_vu'),
        description_vu=request.form.get('description_vu'),
        temoin_nom=request.form.get('temoin_nom'),
        temoin_telephone=request.form.get('temoin_telephone'),
    )
    db.session.add(signalement)
    db.session.commit()
    flash('Merci pour votre signalement ! Il est maintenant visible sur la fiche.', 'success')
    return redirect(url_for('detail', id=id))


# ── ADMIN ──

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST' and 'password' in request.form:
        if request.form['password'] == ADMIN_PASSWORD:
            session['admin'] = True
        else:
            flash('Mot de passe incorrect.', 'error')

    if session.get('admin'):
        personnes = PersonneDisparue.query.order_by(
            PersonneDisparue.date_declaration.desc()).all()
        return render_template('admin.html', personnes=personnes, connecte=True)

    return render_template('admin.html', connecte=False)


@app.route('/admin/changer_statut/<int:id>', methods=['POST'])
def changer_statut(id):
    if not session.get('admin'):
        return redirect(url_for('admin'))
    personne = PersonneDisparue.query.get_or_404(id)
    personne.statut = 'retrouve' if personne.statut == 'recherche' else 'recherche'
    db.session.commit()
    flash(f'Statut de {personne.prenom} {personne.nom} mis à jour.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/supprimer/<int:id>', methods=['POST'])
def supprimer(id):
    if not session.get('admin'):
        return redirect(url_for('admin'))
    personne = PersonneDisparue.query.get_or_404(id)
    if personne.photo:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], personne.photo))
        except:
            pass
    db.session.delete(personne)
    db.session.commit()
    flash('Déclaration supprimée.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/supprimer_signalement/<int:id>', methods=['POST'])
def supprimer_signalement(id):
    if not session.get('admin'):
        return redirect(url_for('admin'))
    signalement = Signalement.query.get_or_404(id)
    personne_id = signalement.personne_id
    db.session.delete(signalement)
    db.session.commit()
    flash('Signalement supprimé.', 'success')
    return redirect(url_for('detail', id=personne_id))


@app.route('/admin/deconnexion')
def deconnexion():
    session.pop('admin', None)
    return redirect(url_for('index'))

@app.route('/analyse')
def analyse():
    # Zones avec le plus de disparitions
    villes = db.session.query(
        PersonneDisparue.ville,
        db.func.count(PersonneDisparue.id)
    ).group_by(PersonneDisparue.ville)\
     .order_by(db.func.count(PersonneDisparue.id).desc()).all()

    quartiers = db.session.query(
        PersonneDisparue.quartier,
        db.func.count(PersonneDisparue.id)
    ).filter(PersonneDisparue.quartier != None,
             PersonneDisparue.quartier != '')\
     .group_by(PersonneDisparue.quartier)\
     .order_by(db.func.count(PersonneDisparue.id).desc()).all()

    # Zones où des personnes ont été aperçues (signalements)
    sig_villes = db.session.query(
        Signalement.ville_vu,
        db.func.count(Signalement.id)
    ).group_by(Signalement.ville_vu)\
     .order_by(db.func.count(Signalement.id).desc()).all()

    sig_quartiers = db.session.query(
        Signalement.quartier_vu,
        db.func.count(Signalement.id)
    ).filter(Signalement.quartier_vu != None,
             Signalement.quartier_vu != '')\
     .group_by(Signalement.quartier_vu)\
     .order_by(db.func.count(Signalement.id).desc()).all()

    total = PersonneDisparue.query.count()
    en_recherche = PersonneDisparue.query.filter_by(statut='recherche').count()
    retrouves = PersonneDisparue.query.filter_by(statut='retrouve').count()

    return render_template('analyse.html',
        villes=villes,
        quartiers=quartiers,
        sig_villes=sig_villes,
        sig_quartiers=sig_quartiers,
        total=total,
        en_recherche=en_recherche,
        retrouves=retrouves
    )


# ─────────────────────────────────────────────
# LANCEMENT
# ─────────────────────────────────────────────



if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        os.makedirs('static/uploads', exist_ok=True)
    app.run(debug=True)