import streamlit as st
import pandas as pd
import altair as alt

st.title('Interactive Dashboard')

# Load data
@st.cache_data
def load_data():
    aircrafts = pd.read_csv('aircrafts.csv')
    airports = pd.read_csv('airports.csv')
    airlines = pd.read_csv('airlines.csv')
    flights = pd.read_csv('flights.csv')
    return aircrafts, airports, airlines, flights

aircrafts, airports, airlines, flights = load_data()


# Als gestrichen interpretieren:
flights['cancelled'] = flights['departure'].isna() & flights['scheduled_departure'].notna()

# Join mit Airline-Tabelle
flights_airlines = flights.merge(airlines, on='airline_id', how='left')
flights_airlines.rename(columns={'airline_y': 'airline'}, inplace=True)

flight_count = (
    flights_airlines.groupby('airline')
    .size()
    .reset_index(name='flight_count')
    .sort_values('flight_count', ascending=False)
)

chart = (
    alt.Chart(flight_count)
    .mark_bar()
    .encode(
        x=alt.X('flight_count:Q', title='Anzahl Flüge'),
        y=alt.Y('airline:N', sort='-x', title='Airline'),
        color=alt.Color('airline:N', legend=None)
    )
)
st.title("Flüge pro Airline")
st.altair_chart(chart, use_container_width=True)

# Schritt 3: Anzahl gestrichener Flüge pro Airline zählen
cancelled_counts = (
    flights_airlines[flights_airlines['cancelled']]
    .groupby('airline')
    .size()
    .reset_index(name='cancelled_flights')
)

# Schritt 4: Balkendiagramm
chart = (
    alt.Chart(cancelled_counts)
    .mark_bar()
    .encode(
        x=alt.X('cancelled_flights:Q', title='Gestrichene Flüge'),
        y=alt.Y('airline:N', sort='-x', title='Airline')
    )
    .properties(title='Anzahl gestrichener Flüge pro Airline')
)

# Ausgabe in Streamlit
st.title("Gestrichene Flüge pro Airline")
st.altair_chart(chart, use_container_width=True)


# Nur gültige Verspätungen betrachten
flights_delay = flights[flights['departure_delay'].notna()].copy()
flights_delay['scheduled_departure'] = pd.to_datetime(flights_delay['scheduled_departure'], errors='coerce')

# Datum extrahieren (nur Tag)
flights_delay['date'] = flights_delay['scheduled_departure'].dt.date

# Ø Verspätung pro Tag berechnen
delay_per_day = (
    flights_delay.groupby('date')['departure_delay']
    .mean()
    .reset_index(name='avg_departure_delay')
)

# Liniendiagramm erstellen
chart = (
    alt.Chart(delay_per_day)
    .mark_line()
    .encode(
        x=alt.X('date:T', title='Datum'),
        y=alt.Y('avg_departure_delay:Q', title='Ø Abflugverspätung (Minuten)')
    )
    .properties(title='Durchschnittliche Abflugverspätung über die Zeit')
)

st.title("Verspätungen über die Zeit")
st.altair_chart(chart, use_container_width=True)




# Flüge pro Ziel + Airline zählen
dest_counts = (
    flights_airlines.groupby(['destination', 'airline'])
    .size()
    .reset_index(name='flight_count')
)

# Flughafendaten hinzufügen
dest_counts = dest_counts.merge(airports, left_on='destination', right_on='airport_code', how='left')
dest_counts = dest_counts.dropna(subset=['latitude', 'longitude'])

# Projektion: Nur USA
background = alt.Chart(
    alt.Data(url='https://vega.github.io/vega-datasets/data/world-110m.json',
             format={'type': 'topojson', 'feature': 'countries'})
).mark_geoshape(
    fill='lightgray',
    stroke='white'
).project(type='albersUsa')


airline_list = dest_counts['airline'].dropna().unique().tolist()
selected_airlines = st.multiselect("Wähle Airline(s)", airline_list, default=airline_list[:1])

filtered_dest = dest_counts[dest_counts['airline'].isin(selected_airlines)]

# Punkte mit Farbe nach Airline
points = alt.Chart(filtered_dest).mark_circle().encode(
    longitude='longitude:Q',
    latitude='latitude:Q',
    tooltip=['name:N', 'airline:N', 'flight_count:Q'],
    color=alt.Color('airline:N', title='Airline'),
    size=alt.Size('flight_count:Q', legend=None)
)

st.title("Zielflughäfen farblich nach Airline")
st.altair_chart(background + points, use_container_width=True)


dest_counts = (
    flights_airlines.groupby('destination')
    .size()
    .reset_index(name='flight_count')
)
# Merge mit Flughafendaten
dest_counts = dest_counts.merge(airports, left_on='destination', right_on='airport_code', how='left')

# Nur Flughäfen mit Koordinaten (ohne NaN)
dest_counts = dest_counts.dropna(subset=['latitude', 'longitude'])

# Top-Ziele auswählen (z. B. Top 20)
top_n = st.slider("Wie viele Ziele anzeigen?", 1, 50, 20)
top_dest = dest_counts.sort_values('flight_count', ascending=False).head(top_n)

# Weltkarte (leerer Hintergrund mit Zoom auf USA)
background = alt.Chart(alt.Data(url='https://vega.github.io/vega-datasets/data/world-110m.json', format={'type': 'topojson', 'feature': 'countries'})).mark_geoshape(
    fill='lightgray',
    stroke='white'
).project(
    type='albersUsa'
)

# Punkte auf Karte
points = alt.Chart(top_dest).mark_circle(size=100).encode(
    longitude='longitude:Q',
    latitude='latitude:Q',
    tooltip=['name:N', 'flight_count:Q'],
    color=alt.value('steelblue'),
    size='flight_count:Q'
)
# Kombiniert anzeigen
st.title("Karte der beliebtesten Zielflughäfen")
st.altair_chart(background + points, use_container_width=True)




st.header("3. Now make it interactive")

# Using st.selectbox
#selected_year = st.selectbox("Select a year",
#                             list(aircrafts.year.unique())[::-1])

# Using st.slider
#selected_year = st.slider("Select a year",1992, 2023)

# Using st.number_input
selected_year = st.number_input("Enter a year",
                                placeholder="Enter a year from 1992 to 2023",
                                value = 2023)

if selected_year:
    aircrafts_selected_year = aircrafts[aircrafts.year == selected_year]

    # Display chart
    st.bar_chart(aircrafts_selected_year,
                 x ='manufacturer',
                 y='seats')
    
st.header("4. How about a line chart?")
st.write("Track changes over time")
aircrafts_line_chart = aircrafts.copy()
aircrafts_line_chart['year'] = aircrafts_line_chart['year'].astype(str)
c = (
    alt.Chart(aircrafts_line_chart)
     .mark_line()
     .encode(x=alt.X('year'),
             y=alt.Y('seats'),
             color = 'manufacturer')
)
st.altair_chart(c, use_container_width=True)

st.header("5. Sprinkle in more interactivity")
st.write("Use `st.multiseect` and `st.slider` for data filter before chart creation")
manufacturer = st.multiselect("Pick your manufacturer",
                              list(aircrafts.manufacturer.unique())[::-1],
                              "AIRBUS")
date_range = st.slider("Pick you date range",
                       1992, 2023,
                       (1992, 2023))

if manufacturer:
    chart_data = aircrafts[aircrafts['manufacturer'].isin(manufacturer)]
    chart_data = chart_data[chart_data['year'].between(date_range[0], date_range[1])]
    chart_data['year'] = chart_data['year'].astype(str)

    c = (
        alt.Chart(chart_data)
         .mark_line()
         .encode(x=alt.X('year'),
                 y=alt.Y('seats'),
                 color = 'manufacturer')
    )

    st.altair_chart(c, use_container_width=True)