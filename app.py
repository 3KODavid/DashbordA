import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="POC Air & Meteo Afrique de l'Ouest", layout="wide")

COUNTRIES = [
    {"name": "Benin", "iso3": "BEN", "population": 13_400_000},
    {"name": "Burkina Faso", "iso3": "BFA", "population": 23_300_000},
    {"name": "Cabo Verde", "iso3": "CPV", "population": 600_000},
    {"name": "Cote d'Ivoire", "iso3": "CIV", "population": 29_400_000},
    {"name": "Gambie", "iso3": "GMB", "population": 2_800_000},
    {"name": "Ghana", "iso3": "GHA", "population": 34_700_000},
    {"name": "Guinee", "iso3": "GIN", "population": 14_200_000},
    {"name": "Liberia", "iso3": "LBR", "population": 5_600_000},
    {"name": "Mali", "iso3": "MLI", "population": 24_000_000},
    {"name": "Mauritanie", "iso3": "MRT", "population": 5_000_000},
    {"name": "Niger", "iso3": "NER", "population": 28_000_000},
    {"name": "Nigeria", "iso3": "NGA", "population": 232_000_000},
    {"name": "Senegal", "iso3": "SEN", "population": 18_800_000},
    {"name": "Sierra Leone", "iso3": "SLE", "population": 8_900_000},
    {"name": "Togo", "iso3": "TGO", "population": 9_500_000},
]


def risk_class_from_aqi(aqi: pd.Series) -> pd.Series:
    bins = [-np.inf, 50, 100, 150, 200, np.inf]
    labels = [1, 2, 3, 4, 5]
    return pd.cut(aqi, bins=bins, labels=labels).astype(int)


@st.cache_data(show_spinner=False)
def build_demo_data(seed: int = 42, years: int = 2) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    end_date = pd.Timestamp.today().normalize()
    start_date = end_date - pd.Timedelta(days=365 * years - 1)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")

    rows = []
    for c in COUNTRIES:
        pop = c["population"]
        country_factor = rng.uniform(0.85, 1.2)
        urban_pressure = rng.uniform(0.8, 1.4)

        for i, d in enumerate(dates):
            day_of_year = d.timetuple().tm_yday
            season = np.sin((2 * np.pi * day_of_year) / 365)

            pm25 = max(5, 25 + 18 * season + rng.normal(0, 8) * urban_pressure)
            pm10 = max(10, 45 + 22 * season + rng.normal(0, 10) * urban_pressure)
            no2 = max(3, 18 + 10 * urban_pressure + rng.normal(0, 4))
            o3 = max(10, 55 + 12 * (1 - season) + rng.normal(0, 6))

            # Proxy AQI simplifie pour POC
            aqi = (
                0.45 * pm25
                + 0.20 * pm10
                + 0.20 * no2
                + 0.15 * o3
            ) * country_factor

            temp_c = 29 + 7 * season + rng.normal(0, 1.8)
            humidity = np.clip(68 - 12 * season + rng.normal(0, 4), 25, 98)
            wind_ms = np.clip(3.2 + rng.normal(0, 1.1), 0.1, 12)

            # Proxy stress thermique (UTCI approx)
            heat_stress = temp_c + 0.08 * humidity - 0.55 * wind_ms

            rows.append(
                {
                    "date": d,
                    "country": c["name"],
                    "iso3": c["iso3"],
                    "population": pop,
                    "pm25": pm25,
                    "pm10": pm10,
                    "no2": no2,
                    "o3": o3,
                    "aqi": float(np.clip(aqi, 10, 320)),
                    "temp_c": temp_c,
                    "humidity": humidity,
                    "wind_ms": wind_ms,
                    "heat_stress": heat_stress,
                }
            )

    df = pd.DataFrame(rows)
    df["risk_class"] = risk_class_from_aqi(df["aqi"])

    pop_norm = (df["population"] - df["population"].min()) / (
        df["population"].max() - df["population"].min()
    )
    df["population_norm"] = pop_norm
    df["pei"] = df["risk_class"] * df["population_norm"]

    df["multi_risk"] = (
        0.55 * ((df["aqi"] - df["aqi"].min()) / (df["aqi"].max() - df["aqi"].min()))
        + 0.45
        * ((df["heat_stress"] - df["heat_stress"].min()) / (df["heat_stress"].max() - df["heat_stress"].min()))
    )

    df["exposed_population"] = np.where(df["aqi"] > 100, df["population"], 0)
    return df


def format_millions(value: float) -> str:
    return f"{value / 1_000_000:.2f} M"


def main() -> None:
    st.title("Dashboard POC - Air, Meteo, Risques et Population")
    st.caption(
        "POC de demonstration pour l'Afrique de l'Ouest (donnees simulees, logique compatible CAMS/ERA5/WorldPop)."
    )

    df = build_demo_data()

    st.sidebar.header("Filtres")
    country_options = ["Tous"] + sorted(df["country"].unique().tolist())
    selected_country = st.sidebar.selectbox("Pays", country_options, index=0)

    days = st.sidebar.slider("Periode (jours)", min_value=30, max_value=730, value=180, step=30)
    metric_label = st.sidebar.selectbox(
        "Indicateur cartographique",
        ["AQI", "Stress thermique", "PEI", "Risque multi-facteurs"],
        index=2,
    )

    latest_date = df["date"].max()
    min_date = latest_date - pd.Timedelta(days=days - 1)
    filtered = df[df["date"] >= min_date].copy()

    if selected_country != "Tous":
        filtered = filtered[filtered["country"] == selected_country]

    if filtered.empty:
        st.warning("Aucune donnee pour les filtres selectionnes.")
        return

    latest = filtered[filtered["date"] == filtered["date"].max()]

    avg_aqi = latest["aqi"].mean()
    avg_heat = latest["heat_stress"].mean()
    total_exposed = filtered.groupby("date", as_index=False)["exposed_population"].sum()[
        "exposed_population"
    ].mean()
    avg_pei = latest["pei"].mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("AQI moyen (dernier jour)", f"{avg_aqi:.1f}")
    c2.metric("Stress thermique (proxy UTCI)", f"{avg_heat:.1f} C")
    c3.metric("Population exposee (AQI > 100)", format_millions(total_exposed))
    c4.metric("PEI moyen", f"{avg_pei:.2f}")

    metric_map = {
        "AQI": "aqi",
        "Stress thermique": "heat_stress",
        "PEI": "pei",
        "Risque multi-facteurs": "multi_risk",
    }
    metric_col = metric_map[metric_label]

    st.subheader("Carte des risques - Derniere date disponible")
    map_df = latest.groupby(["country", "iso3"], as_index=False)[metric_col].mean()
    fig_map = px.choropleth(
        map_df,
        locations="iso3",
        color=metric_col,
        hover_name="country",
        color_continuous_scale="YlOrRd",
        projection="mercator",
        title=f"{metric_label} au {latest['date'].max().date()}",
    )
    fig_map.update_geos(fitbounds="locations", visible=False)
    fig_map.update_layout(margin={"r": 10, "t": 55, "l": 10, "b": 10})
    st.plotly_chart(fig_map, use_container_width=True)

    st.subheader("Heatmap chronologique - AQI moyen par pays")
    heat = (
        filtered.groupby(["country", "date"], as_index=False)["aqi"].mean()
        .pivot(index="country", columns="date", values="aqi")
        .sort_index()
    )
    fig_heat = px.imshow(
        heat,
        aspect="auto",
        color_continuous_scale="YlOrRd",
        labels={"x": "Date", "y": "Pays", "color": "AQI"},
    )
    fig_heat.update_layout(margin={"r": 10, "t": 20, "l": 10, "b": 10})
    st.plotly_chart(fig_heat, use_container_width=True)

    st.subheader("Evolution temporelle")
    trend_country = selected_country if selected_country != "Tous" else "Nigeria"
    trend_df = filtered[filtered["country"] == trend_country].copy()

    fig_trend = px.line(
        trend_df,
        x="date",
        y=["aqi", "heat_stress", "pei"],
        labels={"value": "Indice", "variable": "Metrique", "date": "Date"},
        title=f"Tendance des indices - {trend_country}",
    )
    fig_trend.update_layout(margin={"r": 10, "t": 55, "l": 10, "b": 10})
    st.plotly_chart(fig_trend, use_container_width=True)

    st.subheader("Top 10 des zones les plus exposees (PEI moyen)")
    top10 = (
        filtered.groupby("country", as_index=False)["pei"].mean().sort_values("pei", ascending=False).head(10)
    )
    fig_top = px.bar(
        top10,
        x="pei",
        y="country",
        orientation="h",
        color="pei",
        color_continuous_scale="Reds",
        labels={"pei": "PEI moyen", "country": "Pays"},
    )
    fig_top.update_layout(margin={"r": 10, "t": 10, "l": 10, "b": 10}, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_top, use_container_width=True)

    with st.expander("Hypotheses et formule PEI"):
        st.markdown(
            """
- `Classe de risque AQI` : 1 a 5 selon des seuils simples (`<=50`, `<=100`, `<=150`, `<=200`, `>200`).
- `Population normalisee` : min-max sur les pays du perimetre.
- `PEI` : `Classe_Risque * Population_Normalisee`.
- `Population exposee` : population du pays lorsque `AQI > 100`.
            """
        )


if __name__ == "__main__":
    main()
