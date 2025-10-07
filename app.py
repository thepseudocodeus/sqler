import streamlit as st
import sqlite3
import polars as pl
import pandas as pd
import os
from datetime import datetime

WORKING_DB = "temp_db.db"
MONTHS_CONV = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June", 
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
}


def connect_to_db(db_file):
    conn = sqlite3.connect(db_file)
    return conn


def close_db(conn):
    try:
        conn.close()
        print("DB successfully closed.")
    except Exception as e:
        print(f"Error closing database: {e}")


def get_table_names(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    return [table[0] for table in tables]


def get_column_names(conn, table_name):
    cursor = conn.cursor()
    # Quote the table name in case it contains special chars; return cleaned column names
    cursor.execute(f'PRAGMA table_info("{table_name}")')
    columns = cursor.fetchall()
    # column[1] is the name; strip whitespace to avoid mismatch like 'year '
    return [column[1].strip() for column in columns]



def main():
    global WORKING_DB, MONTHS_CONV

    st.title("SQLite Database Explorer")

    uploaded_file = st.file_uploader("Choose a Sqlite databasea file", type="db")

    if uploaded_file is not None:

        with open(WORKING_DB, "wb") as f:
            f.write(uploaded_file.getbuffer())

        conn = connect_to_db(WORKING_DB)

        tables = get_table_names(conn)
        selected_tables = st.multiselect("Select Tables", tables)

        if selected_tables:
            
            years = set()
            for table in selected_tables:
                # check for a 'year' column case-insensitively
                cols = get_column_names(conn, table)
                if any(c.lower() == 'year' for c in cols):
                    cursor = conn.cursor()
                    # quote identifiers to be safe
                    cursor.execute(f'SELECT DISTINCT "year" FROM "{table}"')
                    for row in cursor.fetchall():
                        val = row[0]
                        # skip nulls
                        if val is None:
                            continue
                        # coerce numeric-looking values to int for nicer sorting
                        try:
                            years.add(int(val))
                        except Exception:
                            years.add(val)

            # Sort years for display; convert to strings for a stable sort if mixed types
            selected_years = st.multiselect("Select years", sorted(years, key=lambda y: str(y)))

            months_nums = set(range(1, 13))
            months = [MONTHS_CONV[n] for n in months_nums]

            selected_months = st.multiselect("Select months", sorted(months), default=list(months))
            
            all_columns = {}
            for table in selected_tables:
                all_columns[table] = get_column_names(conn, table)

            selected_columns = {}
            count = 0
            for table in selected_tables:
                selected_columns[table] = st.multiselect(f"Select columns for {table}", all_columns[table])

                button_key = f"report_button{table}-{count}"

                if st.button("Generate Report", key=button_key):
                    data_frames = []
                    for table in selected_tables:
                        # If the user didn't pick any columns for this table, fall back to all columns
                        sel_cols = selected_columns.get(table)
                        if not sel_cols:
                            sel_cols = all_columns.get(table, [])

                        # If still no columns, skip this table
                        if not sel_cols:
                            continue

                        columns = ', '.join([f'"{col}"' for col in sel_cols])
                        query = f"SELECT {columns} FROM {table}"
                        conditions = []
                        if selected_years:
                            # Build a safe IN clause; quote strings where needed
                            def _fmt(v):
                                return f"'{v}'" if isinstance(v, str) else str(v)

                            years_list = ','.join(_fmt(y) for y in selected_years)
                            conditions.append(f"year IN({years_list})")
                        if conditions:
                            conditions_query = ' AND '.join(conditions)
                            query += f" WHERE {conditions_query}"
                        df = pd.read_sql_query(query, conn)
                        data_frames.append(df)

                    # concat the data frames (handle case where no frames were produced)
                    if data_frames:
                        final_df = pd.concat(data_frames, axis=0, ignore_index=True)
                    else:
                        final_df = pd.DataFrame()

                    st.write(final_df)

                    csv = final_df.to_csv(index=False)
                    st.download_button(
                        label="Download data as CSV",
                        data=csv,
                        file_name="database_report.csv",
                        mime="text/csv",
                    )

        conn.close()
        os.remove(WORKING_DB)

if __name__=="__main__":
    main()