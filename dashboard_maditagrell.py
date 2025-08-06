import streamlit as st
import pandas as pd
import altair as alt
import plotly.express as px
import pydeck as pdk
import plotly.graph_objects as go

# Page title
st.set_page_config(page_title='Flight Operations Dashboard', page_icon='🛫', layout="wide")

# 
st.markdown("""
    <style>
    /* Colorize multiselect tags */
    [data-testid="stMultiSelect"] span[data-baseweb="tag"] {
        background-color: #e6007e;  
        color: white;
        border-radius: 0.5rem;
        padding: 4px 10px;
    }

    /* X button inside the tags */
    [data-testid="stMultiSelect"] span[data-baseweb="tag"] svg {
        color: white;
    }
    </style>
""", unsafe_allow_html=True)

st.title('🛫 Flight Operations Dashboard: Departures from New York Area Airports')


# Load data
@st.cache_data
def load_data():
    aircrafts = pd.read_csv('aircrafts.csv')
    airports = pd.read_csv('airports.csv')
    airlines = pd.read_csv('airlines.csv')
    flights = pd.read_csv('flights.csv')
    return aircrafts, airports, airlines, flights

aircrafts, airports, airlines, flights = load_data()


@st.cache_data
def prepare_data(flights, aircrafts, airlines, airports):
    # Merge with Aircrafts
    flights_merged = flights.merge(aircrafts, on="aircraft_id", how="left")

    # Merge with Airlines
    flights_merged = flights_merged.merge(airlines, on="airline_id", how="left")

    # Merge with Airports (origin)
    flights_merged = flights_merged.merge(
        airports.add_prefix("origin_"), 
        left_on="origin", right_on="origin_airport_code", how="left"
    )

    # Merge with Airports (destination)
    flights_merged = flights_merged.merge(
        airports.add_prefix("destination_"), 
        left_on="destination", right_on="destination_airport_code", how="left"
    )

    #create time columns
    flights_merged["scheduled_departure"] = pd.to_datetime(flights_merged["scheduled_departure"])
    flights_merged["date"] = flights_merged["scheduled_departure"].dt.date
    flights_merged["hour"] = flights_merged["scheduled_departure"].dt.hour
    flights_merged["weekday"] = flights_merged["scheduled_departure"].dt.strftime("%a")

    # create column flightstatus
    flights_merged["delayed_departure"] = flights_merged["departure_delay"] > 0
    flights_merged["delayed_arrival"] = flights_merged["arrival_delay"] > 0
    flights_merged["cancelled"] = flights_merged["departure"].isna() | flights_merged["arrival"].isna()

    def flightstatus(row):
        if row["cancelled"]:
            return "cancelled"
        elif row["departure_delay"] > 0:
            return "delayed"
        else:
            return "punctual"

    flights_merged["flightstatus"] = flights_merged.apply(flightstatus, axis=1)

    return flights_merged

flights_merged = prepare_data(flights, aircrafts, airlines, airports)



# ----------------------------------- SIDEBAR --------------------------------------------------

#sidebar header text
st.sidebar.header("Please Filter Here:")
#multiselect widget to filter by airline
selected_airlines = st.sidebar.multiselect(
    'Select an airline:',
     options=flights_merged.airline.unique(),
     default=flights_merged.airline.unique()) # all airlines selected by default

# filter the dataframe based on selected airlines
filtered_df = flights_merged[flights_merged["airline"].isin(selected_airlines)]


# ----------------------------------- define columns --------------------------------------------------
col1, col2 = st.columns(2)

# ----------------------------------- Airline vs. Status --------------------------------------------------
with col1:
    # Ø delay per airport
    avg_delay_airlines = (
        flights_merged.groupby("airline")["departure_delay"]
        .mean()
        .reset_index()
        .sort_values("departure_delay", ascending=False)  # sort by highest average delay
    )

    # create horizontal bar chart
    fig_avg_delay_airlines = px.bar(
        avg_delay_airlines,
        x="departure_delay",
        y="airline",
        title="Airlines by departure delays",
        labels={"airline": "Airline", "departure_delay": "Average delay (min)"},
        text="airline",  # Text in die Balken
    )

    #layout adjustments
    fig_avg_delay_airlines.update_layout(
        bargap =0.1, #Hide Y-axis labels
        yaxis=dict(showticklabels=False, autorange="reversed")  # Reverse Y-axis so longest bar is on top
    )

    fig_avg_delay_airlines.update_traces(
        textposition="inside",           # Place text inside the bar
        insidetextanchor="start",       # Align text to the start (left)
        textfont=dict(color="white")    # Set text color to white
    )

    #Display the chart in Streamlit
    st.plotly_chart(fig_avg_delay_airlines, use_container_width=True)



# ----------------------------------- operational KPIs --------------------------------------------------
with col2:

    # Define a reusable function to create a donut chart
    def donut_chart(value, color, label):
        fig_donut_chart = go.Figure(data=[
            go.Pie(
                values=[value, 100 - value],  # Value vs. remaining to reach 100%
                hole=0.7,                     # Create donut hole
                marker_colors=[color, "#E8E8E8"],
                textinfo='none'                 # No default labels inside chart
            )
        ])
        fig_donut_chart.update_layout(
            annotations=[dict(text=f"{value}%", x=0.5, y=0.5, font_size=20, showarrow=False)],
            showlegend=False,
            margin=dict(l=10, r=10, t=30, b=10),
            width=180,
            height=180
        )
        return fig_donut_chart

    # Calculate percentages
    pct_ontime_departure = round((~filtered_df["delayed_departure"]).mean() * 100, 0)
    pct_cancelled = round(filtered_df["cancelled"].mean() * 100, 0)
    pct_ontime_arrival = round((~filtered_df["delayed_arrival"]).mean() * 100, 0)

    # Donut chart configurations
    donut_charts = [
        {"value": pct_ontime_departure, "color": "#0070D9", "label": "In time departure"},
        {"value": pct_cancelled, "color": "#0070D9", "label": "Cancelled flights"},
        {"value": pct_ontime_arrival, "color": "#0070D9", "label": "In time arrival"},
    ]

    # show in streamlit in three columns
    col1, col2, col3 = st.columns(3)

    for col, chart in zip([col1, col2, col3], donut_charts):
        with col:
            # Custom label above each donut chart
            st.markdown(
                f"<div style='text-align: center; margin-left: 20px; font-weight: bold; font-size: 20px;'>{chart['label']}</div>",
                unsafe_allow_html=True
            )
            st.plotly_chart(
                donut_chart(chart["value"], chart["color"], chart["label"]),
                use_container_width=True,
                key=f"donut_{chart['label']}"
            )


    # Calculate average delay in minutes
    mean_delay_departure = round(filtered_df.departure_delay.mean(), 2)
    mean_delay_arrival = round(filtered_df.arrival_delay.mean(), 2)

    # Display average delays in a styled box
    st.markdown(f"""
        <div style="padding: 1.5rem; background-color: #f8f9fa; border-radius: 12px; text-align: center;">
            <div style="font-size: 1rem; color: #6c757d;">Average delay departure</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(mean_delay_departure):,} minutes</div>
            <div style="font-size: 1rem; color: #6c757d;">Average delay arrival</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(mean_delay_arrival):,} minutes</div>
        </div>
    """, unsafe_allow_html=True)

# ----------------------------------- define columns --------------------------------------------------

col1, col2, col3 = st.columns(3)

# ----------------------------------- Ø delay per airport --------------------------------------------------
with col1:

    # Ø delay per airport
    avg_delay_airport = (
        filtered_df.groupby("origin")["departure_delay"]
        .mean()
        .reset_index()
        .sort_values("departure_delay", ascending=False)  
    )

    # Create bar chart for average delay per airport
    fig_avg_delay_airport = px.bar(
        avg_delay_airport,
        x="origin",
        y="departure_delay",
        title="Average delay per airport",
        labels={"origin": "Airport", "departure_delay": "Average Delay (Min)"},
    )

    # Show chart in Streamlit
    st.plotly_chart(fig_avg_delay_airport, use_container_width=True)


# ----------------------------------- Ø delay per weekday --------------------------------------------------
with col2:

    # # Define weekday order
    weekday_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    # Calculate average delay per weekday
    avg_delay = (
        filtered_df.groupby("weekday")["departure_delay"]
        .mean()
        .reindex(weekday_order)
        .reset_index()
    )

    # Create bar chart for average delay per weekday
    fig_avg_delay_weekday = px.bar(
        avg_delay,
        x="weekday",
        y="departure_delay",
        title="Average departure delay per weekday",
        labels={"weekday": "Weekday", "departure_delay": "Average delay (min)"},
    )

    # Show chart in Streamlit
    st.plotly_chart(fig_avg_delay_weekday)


# ----------------------------------- Heatmap: delay per hour and weekday --------------------------------------------------

with col3:

    # prepare Data
    df = filtered_df.copy()

    # Define weekday order and set as ordered category
    weekday_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    df["weekday"] = pd.Categorical(df["weekday"], categories=weekday_order, ordered=True)

    #Calculate average delay by weekday and hour
    heat_data = df.groupby(["weekday", "hour"])["departure_delay"].mean().reset_index()

    # Create heatmap
    fig_heatmap = px.density_heatmap(
        heat_data,
        x="weekday",
        y="hour",
        z="departure_delay",
        color_continuous_scale="Blues",
        title="Average Departure delay per hour and weekday",
        labels={"departure_delay": "Ø Delay in minutes", "hour": "Hour", "weekday": "Weekday"},
    )

    # Adjust colorbar and layout
    fig_heatmap.update_layout(
        coloraxis_colorbar=dict(
            title="Ø Delay (minutes)",
            orientation="h",           
            x=0.5,                     
            xanchor="center",
            y=-0.25,                    
            yanchor="top",
            thickness=20,
            len=0.75,
            tickfont=dict(size=10)
        )
    )

    # Show chart in Streamlit
    st.plotly_chart(fig_heatmap, use_container_width=True)



# ----------------------------------- Flightstatus --------------------------------------------------

# Dropdown to choose flight status filter
status_option = st.selectbox(
    "Choose the flightstatus",
    options=["All flights", "Delayed flights", "Cancelled flights"]
)

#Filter data based on selected status
df_flight_status = filtered_df.copy()

if status_option == "Delayed flights":
    df_flight_status = df_flight_status[df_flight_status["delayed_departure"] == True]
elif status_option == "Cancelled flights":
    df_flight_status = df_flight_status[df_flight_status["cancelled"] == True]


# count flights per day
daily_counts = df_flight_status.groupby("date").size().reset_index(name="flights")

# Create line chart
fig_flightstatus = px.line(
    daily_counts,
    x="date",
    y="flights",
    markers=True,
    title=f"Flightstatus: {status_option}"
)

# Update layout
fig_flightstatus.update_layout(
    xaxis_title="Date",
    yaxis_title="Number of flights",
    showlegend=False
)

# Show chart
st.plotly_chart(fig_flightstatus, use_container_width=True)

with st.expander("Show detailed airport insights"):

    # ----------------------------------- choose time period --------------------------------------------------

    # Get min and max dates from filtered data
    min_date = filtered_df["date"].min()
    max_date = filtered_df["date"].max()

    # Slider to choose time period
    selected_dates = st.slider(
        "Choose the time period",
        min_value=min_date,
        max_value=max_date,
        value=(min_date, max_date),
        format="DD.MM.YYYY"
    )

    # Dropdown to choose origin airport
    selected_origin = st.selectbox("Choose the depature airport", filtered_df["origin_name"].unique())

    # find IATA-Code for selected origin airport
    selected_origin_code = flights_merged[flights_merged["origin_name"] == selected_origin]["origin"].iloc[0]


    # ----------------------------------- create columns --------------------------------------------------

    col1, col2 = st.columns([2, 1])

    # ----------------------------------- Map with traffic streams --------------------------------------------------

    with col1:

        # Prepare grouped route data with coordinates
        top_routes = (
            filtered_df.groupby([
                "origin", "destination",
                "origin_latitude", "origin_longitude",
                "destination_latitude", "destination_longitude"
            ])
            .size()
            .reset_index(name="number_flights")
        )

        # choose top 15
        top10_routes_per_origin = top_routes.groupby("origin", group_keys=False).apply(
            lambda x: x.sort_values("number_flights", ascending=False).head(15)
        )
        top10_routes_per_origin = top10_routes_per_origin[top10_routes_per_origin["origin"] == selected_origin_code]

        # prepare plotly traffic stream map
        fig_traffic_streams = go.Figure()

        for _, row in top10_routes_per_origin.iterrows():
            fig_traffic_streams.add_trace(go.Scattermapbox(
            mode="lines",
            lon=[row["origin_longitude"], row["destination_longitude"]],
            lat=[row["origin_latitude"], row["destination_latitude"]],
            line=dict(width=3, color='#0070D9'),
            opacity=0.4,
            hoverinfo="text",
            text=f"{row['origin']} → {row['destination']}<br>{row['number_flights']} flights",
        ))

        # define layout
        fig_traffic_streams.update_layout(
            mapbox=dict(
                style="carto-positron",
                zoom=3,
                center=dict(lat=35.7, lon=-94.0)
            ),
            margin={"r":0,"t":40,"l":0,"b":0},
            title=(f" Flight streams from {selected_origin} to the top 15 destinations"),
            showlegend=False
        )

        # show map in streamlit
        st.plotly_chart(fig_traffic_streams)

        # ----------------------------------- bubble map --------------------------------------------------

        # filter data by selected time period and origin
        filtered_df = filtered_df[
            (filtered_df["date"] >= selected_dates[0]) &
            (filtered_df["date"] <= selected_dates[1])
        ]
        filtered_df = filtered_df[filtered_df["origin_airport_code"] == selected_origin_code]
        

        # Calculate number of flights per destination
        destination_frequency = (
            filtered_df.groupby(["destination", "destination_name", "destination_latitude", "destination_longitude"])
            .size()
            .reset_index(name="number_flights")
            .dropna(subset=["destination_latitude", "destination_longitude"])
        )

        # create bubble map of destinations
        fig_bubble_map = px.scatter_mapbox(
            destination_frequency,
            lat="destination_latitude",
            lon="destination_longitude",
            size="number_flights",
            color="number_flights",
            size_max=40,
            zoom=3,
            hover_name="destination_name",
            mapbox_style="carto-positron",
            title=(f"Destinations from {selected_origin}"),
            labels={"number_flights": "Number of flights"}
        )

        #update layout
        fig_bubble_map.update_layout(margin={"r":0,"t":40,"l":0,"b":0},
        height=500,  
        width=900,
        )

        #show map in streamlit
        st.plotly_chart(fig_bubble_map)


    # ----------------------------------- Top 15 airport destinations --------------------------------------------------
    with col2:

        # Get top 15 destination airports by flight count
        top_dests = (
            filtered_df["destination_name"]
            .value_counts()                 # count number of flights per destination name
            .head(15)                       # keep only the top 15 destinations
            .reset_index()                  # convert Series to DataFrame
        )
        top_dests.columns = ["destination_name", "number_flights"]

        # Create a horizontal bar chart for the top 15 destinations
        fig_top15_airport_destinations = px.bar(
            top_dests,
            x="number_flights",
            y="destination_name",
            orientation="h",
            text="destination_name",  # display airport names inside bars
            title=(f"Top 15 airport destinations from {selected_origin}")
        )

        # Customize layout of the chart
        fig_top15_airport_destinations.update_layout(
            xaxis_title="Number of flights",
            yaxis_title="Destination airports",
            bargap =0.1,    # spacing between bars
            height=500,
            yaxis=dict(showticklabels=False, autorange="reversed") # hide y-axis labels & order top-down
        )

        fig_top15_airport_destinations.update_traces(
            textposition="inside",     # place text inside bars       
            insidetextanchor="start",     # align text to start of bar   
            textfont=dict(color="white")    # make text white for visibility
        )

        # Show the plot in Streamlit
        st.plotly_chart(fig_top15_airport_destinations, use_container_width=True)
        
    # ----------------------------------- KPIs  --------------------------------------------------

        # Ø number of flights per day (in chosen time period)
        num_days = (selected_dates[1] - selected_dates[0]).days + 1
        total_flights = len(filtered_df)
        no_flights_per_day = round(total_flights / num_days, 0)

        # number of destinatin airports (in chosen time period)
        no_dest_airports = filtered_df["destination"].nunique()

        # Ø distance
        avg_distance = filtered_df.distance.mean()

        # Ø delay
        df_avg_delay = (filtered_df.departure_delay.mean() + filtered_df.arrival_delay.mean())/2

        # Display KPIs in styled container
        st.markdown(f"""
        <div style="padding: 2rem; background-color: #f8f9fa; border-radius: 12px; text-align: center;">
            <div style="font-size: 1rem; color: #6c757d;">Flights in chosen time period</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 0.5rem;">{int(total_flights):,}</div>
            <div style="font-size: 1rem; color: #6c757d;">Destination airports in chosen time period</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 0.5rem;">{int(no_dest_airports):,}</div>
            <div style="font-size: 1rem; color: #6c757d;">Ø distance</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529; margin-bottom: 0.5rem;">{int(avg_distance):,} km</div>
            <div style="font-size: 1rem; color: #6c757d;">Ø delay</div>
            <div style="font-size: 2.5rem; font-weight: bold; color: #212529;">{int(df_avg_delay):,} minutes</div>
        </div>
    """, unsafe_allow_html=True)
