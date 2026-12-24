# MaintiPilot — MVP de gestion de maintenance

## Démarrage local
1. Installer Python 3.10 ou supérieur.
2. Dans un terminal, ouvrir ce dossier.
3. Installer les dépendances : `pip install -r requirements.txt`
4. Lancer : `python app.py`
5. Ouvrir `http://127.0.0.1:5000`

La base relationnelle SQLite `maintenance.db` est créée automatiquement au premier lancement avec des données de démonstration réalistes.

## Fonctionnalités incluses
- Tableau de bord : OT ouverts/en cours, pannes critiques non résolues, taux de résolution et temps d'arrêt du mois.
- Déclaration rapide : équipement, titre, urgence, commentaire et photo.
- Parc équipements : fiche détaillée, historique des OT, préventif associé et pièces consommées.
- Préventif : échéances triées, indicateurs de retard et validation d'une tâche qui recalcule la prochaine échéance.
- Mise à jour du statut des OT depuis le tableau de bord.

## Modèle relationnel
- `equipment` : référentiel des équipements.
- `work_orders` : ordres de travail, reliés à un équipement.
- `parts` : catalogue des pièces.
- `work_order_parts` : table de liaison OT/pièces avec quantités consommées.
- `preventive_tasks` : gammes et échéances préventives.

## À savoir
Ceci est un MVP de démonstration, pas encore une application prête pour la production. Avant déploiement : authentification et rôles, sauvegardes, journal d'audit, validation renforcée des fichiers, stockage sécurisé des photos, notifications planifiées et hébergement HTTPS. Modifier `app.secret_key` avant toute mise en ligne.
