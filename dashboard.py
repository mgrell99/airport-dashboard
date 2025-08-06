import streamlit as st
import pandas as pd
import altair as alt
import plotly.express as px
import pydeck as pdk
import plotly.graph_objects as go

# Page title
st.set_page_config(page_title='Interactive Dashboard', page_icon='🎫', layout="wide")

st.markdown("""
    <style>
    /* Multiselect-Tags (auch in Sidebar!) einfärben */
    [data-testid="stMultiSelect"] span[data-baseweb="tag"] {
        background-color: #e6007e 
        color: white !important;
        border-radius: 0.5rem;
        padding: 4px 10px;
    }

    /* X-Button innerhalb der Tags */
    [data-testid="stMultiSelect"] span[data-baseweb="tag"] svg {
        color: white !important;
    }
    </style>
""", unsafe_allow_html=True)


st.title(':bar_chart: Interactive Dashboard')
st.info('Blablabla')


# Load data
@st.cache_data
def load_data():
    aircrafts = pd.read_csv('aircrafts.csv')
    airports = pd.read_csv('airports.csv')
    airlines = pd.read_csv('airlines.csv')
    flights = pd.read_csv('flights.csv')
    return aircrafts, airports, airlines, flights

aircrafts, airports, airlines, flights = load_data()

# Merge mit Aircrafts
flights_merged = flights.merge(aircrafts, on="aircraft_id", how="left")

# Merge mit Airlines
flights_merged = flights_merged.merge(airlines, on="airline_id", how="left")

# Merge mit Airports (Start)
flights_merged = flights_merged.merge(airports.add_prefix("origin_"), left_on="origin", right_on="origin_airport_code", how="left")

# Merge mit Airports (Ziel)
flights_merged = flights_merged.merge(airports.add_prefix("destination_"), left_on="destination", right_on="destination_airport_code", how="left")


flights_merged["scheduled_departure"] = pd.to_datetime(flights_merged["scheduled_departure"])
flights_merged["delayed_departure"] = flights_merged["departure_delay"] > 0
flights_merged["delayed_arrival"] = flights_merged["arrival_delay"] > 0
flights_merged["cancelled"] = flights_merged["departure"].isna() | flights_merged["arrival"].isna()

flights_merged["date"] = flights_merged["scheduled_departure"].dt.date
flights_merged["hour"] = flights_merged["scheduled_departure"].dt.hour
flights_merged["weekday"] = pd.to_datetime(flights_merged["scheduled_departure"]).dt.day_name()

def flugstatus(row):
    if row["cancelled"] == 1:
        return "Gecancelt"
    elif row["arrival_delay"] > 0:
        return "Verspätet"
    else:
        return "Pünktlich"

flights_merged["flugstatus"] = flights_merged.apply(flugstatus, axis=1)
flights_merged

# ----------------------------------- SIDEBAR --------------------------------------------------

st.sidebar.header("Please Filter Here:")
selected_airlines = st.sidebar.multiselect(
    'Select an airline:',
     options=flights_merged.airline.unique(),
     default=flights_merged.airline.unique())

filtered_df = flights_merged[flights_merged["airline"].isin(selected_airlines)]


# ----------------------------------- Anzahl Spalten erstellen --------------------------------------------------

col1, col2 = st.columns((2))


# ----------------------------------- Abflugverspätung nach Stunde --------------------------------------------------

with col1:

    # Gruppieren
    model_status_counts = (
        filtered_df.groupby(["model", "flugstatus"])
        .size()
        .reset_index(name="anzahl")
    )

    # Gesamtzahl Flüge je Modell berechnen
    total_counts = model_status_counts.groupby("model")["anzahl"].sum().reset_index(name="gesamt")

    # Mergen zur Sortierung
    model_status_counts = model_status_counts.merge(total_counts, on="model")

    # Top N Modelle nach Gesamt
    top_models = total_counts.sort_values("gesamt", ascending=False).head(15)["model"]

    # Nur Top-Modelle
    model_status_counts = model_status_counts[model_status_counts["model"].isin(top_models)]

    # Reihenfolge setzen (für Plotly)
    model_order = top_models.tolist()
    model_status_counts["model"] = pd.Categorical(model_status_counts["model"], categories=model_order, ordered=True)


    fig = px.bar(
        model_status_counts.sort_values("model"),
        x="model",
        y="anzahl",
        color="flugstatus",
        category_orders={"flugstatus": ["Pünktlich", "Verspätet", "Gecancelt"]},
        color_discrete_map={
            "Pünktlich": "#0070D9",
            "Verspätet": "#ffb3d9",
            "Gecancelt": "#e6007e"
        },
        title="✈️ Häufigkeit und Flugstatus je Flugzeugmodell (pünktlich, verspätet, gecancelt)",
        labels={"model": "Flugzeugmodell", "anzahl": "Anzahl Flüge", "flugstatus": "Status"},
    )

    fig.update_layout(
        barmode="stack",
        xaxis_tickangle=-45
    )

    st.plotly_chart(fig, use_container_width=True)


# ----------------------------------- Flugstatus --------------------------------------------------

# Flugstatus auswählen
status_option = st.selectbox(
    "Flugstatus auswählen",
    options=["Alle Flüge", "Verspätete Flüge", "Ausgefallene Flüge"]
)

df_flight_status = filtered_df.copy()

if status_option == "Verspätete Flüge":
    df_flight_status = df_flight_status[df_flight_status["delayed_departure"] == True]
elif status_option == "Ausgefallene Flüge":
    df_flight_status = df_flight_status[df_flight_status["cancelled"] == True]

# Flugstatus filtern (wenn nötig)
df = df_flight_status.copy()  # filtered_df kommt von Airline + Zeitraum, bereits gefiltert

if status_option == "Verspätete Flüge":
    df = df[df["delayed_departure"]]
elif status_option == "Ausgefallene Flüge":
    df = df[df["cancelled"]]

# Flüge pro Tag zählen
daily_counts = df.groupby("date").size().reset_index(name="flights")

# Plot
fig = px.line(
    daily_counts,
    x="date",
    y="flights",
    markers=True,
    title=f"Flugstatus: {status_option}"
)

fig.update_layout(
    xaxis_title="Datum",
    yaxis_title="Anzahl Flüge",
    showlegend=False
)

st.plotly_chart(fig, use_container_width=True)


# ----------------------------------- Donut Diagramme --------------------------------------------------


with col2:
    def donut_chart(value, color, label):
        fig = go.Figure(data=[
            go.Pie(
                values=[value, 100 - value],
                hole=0.7,
                marker_colors=[color, "#E8E8E8"],
                textinfo='none'
            )
        ])
        fig.update_layout(
            annotations=[dict(text=f"{value}%", x=0.5, y=0.5, font_size=20, showarrow=False)],
            showlegend=False,
            margin=dict(l=10, r=10, t=30, b=10),
            width=180,
            height=180
        )
        return fig

    pct_ontime_departure = round((~filtered_df["delayed_departure"]).mean() * 100, 0)
    pct_cancelled = round(filtered_df["cancelled"].mean() * 100, 0)
    pct_ontime_arrival = round((~filtered_df["delayed_arrival"]).mean() * 100, 0)


    charts = [
        {"value": pct_ontime_departure, "color": "#0070D9", "label": "Pünktliche Abflüge"},
        {"value": pct_cancelled, "color": "#0070D9", "label": "Gestrichene Flüge"},
        {"value": pct_ontime_arrival, "color": "#0070D9", "label": "Pünktliche Ankünfte"},
    ]

    # In Streamlit anzeigen
    col1, col2, col3 = st.columns(3)

    for col, chart in zip([col1, col2, col3], charts):
        with col:
            st.markdown(
                f"<div style='text-align: center; margin-left: 20px; font-weight: bold; font-size: 20px;'>{chart['label']}</div>",
                unsafe_allow_html=True
            )
            st.plotly_chart(donut_chart(chart["value"], chart["color"], chart["label"]), use_container_width=True)
    
    mean_delay_departure = round(filtered_df.departure_delay.mean(), 2)
    mean_delay_arrival = round(filtered_df.arrival_delay.mean(), 2)

    

    st.markdown(f"""
        <div style="padding: 1.5rem; background-color: #f8f9fa; border-radius: 12px; text-align: center;">
            <div style="font-size: 1rem; color: #6c757d;">Durchschnittliche Verspätung Abflug</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(mean_delay_departure):,} Minuten</div>
            <div style="font-size: 1rem; color: #6c757d;">Durchschnittliche Verspätung Ankunft</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(mean_delay_arrival):,} Minuten</div>
        </div>
    """, unsafe_allow_html=True)


# ----------------------------------- Anzahl Spalten erstellen --------------------------------------------------

col1, col2, col3 = st.columns((3))

# ----------------------------------- erste Spalte --------------------------------------------------

with col1:

    
    # Ø Abflugverspätung pro Flughafen berechnen
    avg_delay_airport = (
        filtered_df.groupby("origin")["departure_delay"]
        .mean()
        .reset_index()
        .sort_values("departure_delay", ascending=False)  
    )

    # Balkendiagramm erstellen
    fig = px.bar(
        avg_delay_airport,
        x="origin",
        y="departure_delay",
        title="🛫 Durchschnittliche Abflugverspätung nach Flughafen",
        labels={"origin": "Flughafen", "departure_delay": "Ø Verspätung (Min)"},
    )

    st.plotly_chart(fig, use_container_width=True)


# ----------------------------------- zweite Spalte --------------------------------------------------

with col2:

    # Ø Verspätung pro Wochentag als Balkendiagramm
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    avg_delay = (
        filtered_df.groupby("weekday")["departure_delay"]
        .mean()
        .reindex(weekday_order)
        .reset_index()
    )

    fig = px.bar(
        avg_delay,
        x="weekday",
        y="departure_delay",
        title="📊 Durchschnittliche Abflugverspätung nach Wochentag",
        labels={"weekday": "Wochentag", "departure_delay": "Ø Verspätung (Min)"},
    )
    st.plotly_chart(fig)
    
# ----------------------------------- dritte Spalte --------------------------------------------------

with col3:    
    # Daten vorbereiten
    df = filtered_df.copy()

    # Gruppieren: Ø Verspätung je Wochentag & Stunde
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    df["weekday"] = pd.Categorical(df["weekday"], categories=weekday_order, ordered=True)

    heat_data = df.groupby(["weekday", "hour"])["departure_delay"].mean().reset_index()

    # Heatmap plotten
    fig = px.density_heatmap(
        heat_data,
        x="weekday",
        y="hour",
        z="departure_delay",
        color_continuous_scale="Blues",
        title="🛫 Ø Abflugverspätung nach Stunde & Wochentag",
        labels={"departure_delay": "Ø Verspätung (Minuten)", "hour": "Stunde", "weekday": "Wochentag"},
    )

    fig.update_layout(
        coloraxis_colorbar=dict(
            title="Ø Verspätung (Minuten)",
            orientation="h",           # Horizontal ausrichten
            x=0.5,                     # Zentriert auf X-Achse
            xanchor="center",
            y=-0.25,                    # Unterhalb der X-Achse
            yanchor="top",
            thickness=20,
            len=0.75,
            tickfont=dict(size=10)
        )
    )

    st.plotly_chart(fig, use_container_width=True)


# ----------------------------------- Zeitraum auswählen --------------------------------------------------

min_date = filtered_df["date"].min()
max_date = filtered_df["date"].max()
selected_dates = st.slider(
    "Zeitraum auswählen",
    min_value=min_date,
    max_value=max_date,
    value=(min_date, max_date),
    format="DD.MM.YYYY"
)

selected_origin = st.selectbox("Abflugflughafen wählen", filtered_df["origin_name"].unique())
# IATA-Code zum ausgewählten Airport finden
selected_origin_code = flights_merged[flights_merged["origin_name"] == selected_origin]["origin"].iloc[0]

# ----------------------------------- Anzahl Spalten erstellen --------------------------------------------------

col1, col2 = st.columns([2, 1])

# ----------------------------------- erste Spalte: Map --------------------------------------------------



with col1:


    # Daten vorbereiten
    top_routes = (
        filtered_df.groupby([
            "origin", "destination",
            "origin_latitude", "origin_longitude",
            "destination_latitude", "destination_longitude"
        ])
        .size()
        .reset_index(name="anzahl_fluege")
    )

    # Top 15 Auswählen
    top10_routes_per_origin = top_routes.groupby("origin", group_keys=False).apply(
        lambda x: x.sort_values("anzahl_fluege", ascending=False).head(15)
    )
    top10_routes_per_origin = top10_routes_per_origin[top10_routes_per_origin["origin"] == selected_origin_code]

    # Plotly-Map vorbereiten
    fig = go.Figure()

    # Linien einzeichnen
    for _, row in top10_routes_per_origin.iterrows():
        fig.add_trace(go.Scattermapbox(
        mode="lines",
        lon=[row["origin_longitude"], row["destination_longitude"]],
        lat=[row["origin_latitude"], row["destination_latitude"]],
        line=dict(width=3, color='#0070D9'),
        opacity=0.4,
        hoverinfo="text",
        text=f"{row['origin']} → {row['destination']}<br>{row['anzahl_fluege']} Flüge",
    ))

    # Layout definieren
    fig.update_layout(
        mapbox=dict(
            style="carto-positron",  # funktioniert ohne Token
            zoom=3,
            center=dict(lat=35.7, lon=-94.0)
        ),
        margin={"r":0,"t":40,"l":0,"b":0},
        title=(f" Verkehrsströme von {selected_origin} zu Top 15 Zielen"),
        showlegend=False
    )

    # Zeigen
    st.plotly_chart(fig)

    # ----------------------------------- zweite Map --------------------------------------------------

    # Daten im ausgewählten Zeitraum filtern
    filtered_df = filtered_df[
        (filtered_df["date"] >= selected_dates[0]) &
        (filtered_df["date"] <= selected_dates[1])
    ]
    filtered_df = filtered_df[filtered_df["origin_airport_code"] == selected_origin_code]
    

    # Zielhäufigkeit berechnen
    ziel_haeufigkeit = (
        filtered_df.groupby(["destination", "destination_name", "destination_latitude", "destination_longitude"])
        .size()
        .reset_index(name="anzahl_fluege")
        .dropna(subset=["destination_latitude", "destination_longitude"])
    )

    # Bubble Map
    fig = px.scatter_mapbox(
        ziel_haeufigkeit,
        lat="destination_latitude",
        lon="destination_longitude",
        size="anzahl_fluege",
        color="anzahl_fluege",
        size_max=40,
        zoom=3,
        hover_name="destination_name",
        mapbox_style="carto-positron",
        title=(f"🌍 Ziel-Flughäfen von {selected_origin} aus"),
        labels={"anzahl_fluege": "Anzahl Flüge"}
    )

    fig.update_layout(margin={"r":0,"t":40,"l":0,"b":0},
    height=400,  
    width=900,
    )
    st.plotly_chart(fig)



with col2:

# ----------------------------------- Top 15 Ziel-Flughäfen --------------------------------------------------


    top_dests = (
        filtered_df["destination_name"]
        .value_counts()
        .head(15)
        .reset_index()
    )
    top_dests["destination_name"] = top_dests["destination_name"].str.replace(" International Airport", "", regex=False)
    top_dests.columns = ["destination_name", "anzahl_fluege"]

    fig = px.bar(
        top_dests,
        x="anzahl_fluege",
        y="destination_name",
        orientation="h",
        text="destination_name",  # Text in die Balken
        title=(f"Top 15 Ziel-Flughäfen von {selected_origin}")
    )

    fig.update_layout(
        xaxis_title="Anzahl Flüge",
        yaxis_title="Ziel Flughafen",
        bargap =0.1,
        height=500,
        yaxis=dict(showticklabels=False, autorange="reversed")  # Damit die größten oben stehen
    )

    fig.update_traces(
        textposition="inside",           # Text im Balken
        insidetextanchor="start",       # Linksbündig
        textfont=dict(color="white")    # Textfarbe z. B. weiß
    )

    st.plotly_chart(fig, use_container_width=True)
    
# ----------------------------------- KPIs  --------------------------------------------------

    # Ø Anzahl Flüge pro Tag (im gewählten Zeitraum)
    num_days = (selected_dates[1] - selected_dates[0]).days + 1
    total_flights = len(filtered_df)
    no_flights_per_day = round(total_flights / num_days, 0)

    # Anzahl Ziel-Flughäfen im Zeitraum
    no_dest_airports = filtered_df["destination"].nunique()

    # Ø geflogene Entfernung
    avg_distance = filtered_df.distance.mean()

    # Ø Verspätung
    df_avg_delay = (filtered_df.departure_delay.mean() + filtered_df.arrival_delay.mean())/2

    st.markdown(f"""
    <div style="padding: 2rem; background-color: #f8f9fa; border-radius: 12px; text-align: center;">
        <div style="font-size: 1rem; color: #6c757d;">Anzahl Flüge im gewählten Zeitraum</div>
        <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 1rem;">{int(total_flights):,}</div>
        <div style="font-size: 1rem; color: #6c757d;">Anzahl Ziel-Flughäfen im gewählten Zeitraum</div>
        <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 1rem;">{int(no_dest_airports):,}</div>
        <div style="font-size: 1rem; color: #6c757d;">Ø geflogene Entfernung</div>
        <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 1rem;">{int(avg_distance):,} km</div>
        <div style="font-size: 1rem; color: #6c757d;">Ø Verspätung</div>
        <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(df_avg_delay):,} Minuten</div>
    </div>
""", unsafe_allow_html=True)