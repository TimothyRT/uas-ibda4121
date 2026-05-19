import city2graph as c2g
import duckdb as ddb
import geopandas as gpd
import networkx as nx
import pandas as pd

from pathlib import Path


calendar_start: str = "20250101"
calendar_end: str = "20250101"


def load_data(file_path: str) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, nx.DiGraph]:
    sample_gtfs_path = Path(file_path)
    gtfs_con = c2g.load_gtfs(sample_gtfs_path)
    
    nodes_gdf, edges_gdf = c2g.travel_summary_graph(
        gtfs_con,
        calendar_start=calendar_start,
        calendar_end=calendar_end,
        use_frequencies=False,
        directed=True
    )
    
    G_nx: nx.DiGraph = c2g.travel_summary_graph(
        gtfs_con,
        calendar_start=calendar_start,
        calendar_end=calendar_end,
        use_frequencies=False,
        directed=True,
        as_nx=True
    )
    
    # Add column for travel time in minutes
    edges_gdf["travel_time_min"] = edges_gdf["travel_time_sec"] / 60.0
    
    # Turn index columns into regular columns
    edges_gdf.reset_index(inplace=True)
    
    # Sort based on frequency, DESCENDING
    edges_gdf.sort_values("frequency", ascending=False, inplace=True)
    
    return nodes_gdf, edges_gdf, G_nx


def load_data_v2(file_path: str) -> tuple[ddb.DuckDBPyConnection, pd.DataFrame, pd.DataFrame, pd.DataFrame, nx.DiGraph]:
    # Connect ke DuckDB
    zip_path = Path(file_path)
    gtfs_con = c2g.load_gtfs(zip_path)
    
    # Get semua tabel dari DB
    tables = get_tables(gtfs_con)
    
    # Get dataframe halte bus (node)
    nodes_df = gtfs_con.execute("""
        SELECT stop_id, stop_name, stop_lat, stop_lon
        FROM stops
    """).fetchdf()

    # Get dataframe rute antara 2 halte (edge)
    edges_df = gtfs_con.execute("""
        SELECT
            a.stop_id  AS source,
            b.stop_id  AS target,
            a.trip_id
        FROM stop_times a
        JOIN stop_times b
            ON a.trip_id = b.trip_id
            AND CAST(a.stop_sequence AS INTEGER) + 1 = CAST(b.stop_sequence AS INTEGER)
    """).fetchdf()
    
    # Bangun graf
    G = nx.DiGraph()
    for _, row in nodes_df.iterrows():
        G.add_node(row['stop_id'],
                stop_name=row['stop_name'],
                lat=row['stop_lat'],
                lon=row['stop_lon'])
    for _, row in edges_df.iterrows():
        src, tgt = row['source'], row['target']
        if G.has_edge(src, tgt):
            G[src][tgt]['weight'] += 1
        else:
            G.add_edge(src, tgt, weight=1)
    
    return gtfs_con, tables, nodes_df, edges_df, G


def get_tables(conn: ddb.DuckDBPyConnection):
    # Get all tables from DB
    tables = conn.execute("SHOW TABLES").fetchdf()
    return tables


def describe_db(conn: ddb.DuckDBPyConnection):
    tables = get_tables(conn)
    for tbl in tables['name']:
        print(f"=== {tbl} ===", end="\n")
        print(conn.execute(f"SELECT * FROM {tbl} LIMIT 3").fetchdf())
