# Dashboard POC - Monitoring Air & Meteo (Afrique de l'Ouest)

## Lancer en local

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Contenu du dashboard

- Carte choropleth des pays d'Afrique de l'Ouest
- KPI (AQI moyen, stress thermique, population exposee, PEI)
- Heatmap chronologique par pays
- Evolution temporelle pour un pays
- Top 10 des zones les plus exposees (PEI)

## Donnees

Cette version est un POC avec donnees simulees pour demontrer la logique de calcul et de visualisation.
Le pipeline reel pourra etre branche ensuite sur CAMS, ERA5/C3S et WorldPop.
