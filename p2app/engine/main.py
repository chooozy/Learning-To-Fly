# p2app/engine/main.py
#
# ICS 33 Fall 2025
# Project 2: Learning to Fly
#
# An object that represents the engine of the application.
#
# This is the outermost layer of the part of the program that you'll need to build,
# which means that YOU WILL DEFINITELY NEED TO MAKE CHANGES TO THIS FILE.

import sqlite3
from pathlib import Path
from p2app.events import database as db_events
from p2app.events import continents as cont_events
from p2app.events import countries as country_events
from p2app.events import regions as region_events
from p2app.events import app as app_events


class Engine:
    """An object that represents the application's engine, whose main role is to
    process events sent to it by the user interface, then generate events that are
    sent back to the user interface in response, allowing the user interface to be
    unaware of any details of how the engine is implemented.
    """

    def __init__(self):
        """Initializes the engine"""
        self._connection = None
        self._cursor = None

    def open_database(self, path: Path):
        if self._connection is not None:
            raise RuntimeError('Database already open')
        if not path.exists():
            raise FileNotFoundError(f"Database file not found: {path.resolve()}")

        try:
            self._connection = sqlite3.connect(str(path))
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON;")
            self._cursor = self._connection.cursor()
        except sqlite3.Error as e:
            self._connection = None
            self._cursor = None
            raise sqlite3.Error(f"Failed to load database: {e}")

    def close_database(self):
        if self._connection is None:
            raise RuntimeError('Database not open')

        self._connection.close()
        self._connection = None
        self._cursor = None

    def gui_to_db_text_null(self, val, nullable = True):
        return None if (val == "" and nullable) else val

    def execute_query(self, query: str):
        if self._connection is None:
            raise RuntimeError('No Database open')

        return self._cursor.execute(query)

    def _row_to_continent(self, row):
        return cont_events.Continent(
            continent_id=row["continent_id"],
            continent_code=row["continent_code"],
            name=row["name"]
        )

    def _row_to_country(self, row):
        return country_events.Country(
            country_id = row["country_id"],
            country_code = row["country_code"],
            name = row["name"],
            continent_id = row["continent_id"],
            wikipedia_link = row["wikipedia_link"],
            keywords = row["keywords"]
        )

    def _row_to_region(self, row):
        return region_events.Region(
            region_id = row["region_id"],
            region_code = row["region_code"],
            local_code = row["local_code"],
            name = row["name"],
            continent_id = row["continent_id"],
            country_id = row["country_id"],
            wikipedia_link = row["wikipedia_link"],
            keywords = row["keywords"]
        )

    def process_event(self, event):
        """A generator function that processes one event sent from the user interface,
        yielding zero or more events in response."""

        # This is a way to write a generator function that always yields zero values.
        # You'll want to remove this and replace it with your own code, once you start
        # writing your engine, but this at least allows the program to run.

        if isinstance(event, db_events.OpenDatabaseEvent):
            try:
                self.open_database(event.path())
                yield db_events.DatabaseOpenedEvent(event.path())
            except Exception as e:
                yield db_events.DatabaseOpenFailedEvent(str(e))

        elif isinstance(event, db_events.CloseDatabaseEvent):
            try:
                self.close_database()
                yield db_events.DatabaseClosedEvent()
            except Exception as e:
                print(f'Failed to close database: {e}')

        elif isinstance(event, cont_events.StartContinentSearchEvent):
            try:
                code = event.continent_code()
                name = event.name()
                clauses = []
                params = []

                if code:
                    clauses.append("UPPER(continent_code) = UPPER(?)")
                    params.append(code)
                if name:
                    clauses.append("UPPER(name) = UPPER(?)")
                    params.append(name)

                if clauses:
                    sql = "SELECT continent_id, continent_code, name FROM continent WHERE " + " AND ".join(clauses)
                else:
                    sql = "SELECT continent_id, continent_code, name FROM continent"

                cur = self._connection.execute(sql, params)

                for row in cur.fetchall():
                    yield cont_events.ContinentSearchResultEvent(self._row_to_continent(row))

            except Exception as e:
                yield app_events.ErrorEvent(f"Continent search failed: {e}")

        elif isinstance(event, country_events.StartCountrySearchEvent):
            try:
                code = event.country_code()
                name = event.name()
                clauses = []
                params = []

                if code:
                    clauses.append("country_code = ?")
                    params.append(code)
                if name:
                    clauses.append("UPPER(name) = UPPER(?)")
                    params.append(name)

                if clauses:
                    sql = ("SELECT country_id, country_code, name, continent_id, wikipedia_link, keywords FROM country WHERE "
                           + " AND ".join(clauses))
                else:
                    sql = "SELECT country_id, country_code, name, continent_id, wikipedia_link, keywords FROM country"

                cur = self._connection.execute(sql, params)

                for row in cur.fetchall():
                    yield country_events.CountrySearchResultEvent(self._row_to_country(row))

            except Exception as e:
                yield app_events.ErrorEvent(f"Country search failed: {e}")

        elif isinstance(event, region_events.StartRegionSearchEvent):
            try:
                code = event.region_code()
                name = event.name()
                clauses = []
                params = []

                if code:
                    clauses.append("region_code = ?")
                    params.append(code)
                if name:
                    clauses.append("UPPER(name) = UPPER(?)")
                    params.append(name)

                if clauses:
                    sql = ("SELECT region_id, region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords FROM region"
                           " WHERE ") + " AND ".join(clauses)
                else:
                    sql = "SELECT region_id, region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords FROM region"

                cur = self._connection.execute(sql, params)

                for row in cur.fetchall():
                    yield region_events.RegionSearchResultEvent(self._row_to_region(row))

            except Exception as e:
                yield app_events.ErrorEvent(f"Region search failed: {e}")

        elif isinstance(event, cont_events.LoadContinentEvent):
            try:
                cur = self._connection.execute(
                    "SELECT continent_id, continent_code, name "
                    "FROM continent WHERE continent_id = ?",
                    (event.continent_id(),)
                )
                row = cur.fetchone()
                if row is None:
                    yield app_events.ErrorEvent(f"Continent id: {event.continent_id()} not found.")
                else:
                    yield cont_events.ContinentLoadedEvent(self._row_to_continent(row))
            except sqlite3.Error as e:
                yield app_events.ErrorEvent(f"Failed to load continent: {e}")

        elif isinstance(event, country_events.LoadCountryEvent):
            try:
                cur = self._connection.execute(
                    "SELECT country_id, country_code, name, continent_id, wikipedia_link, keywords "
                    "FROM country WHERE country_id = ?",
                    (event.country_id(),)
                )
                row = cur.fetchone()
                if row is None:
                    yield app_events.ErrorEvent(f"Country id: {event.country_id()} not found.")
                else:
                    yield country_events.CountryLoadedEvent(self._row_to_country(row))
            except sqlite3.Error as e:
                yield app_events.ErrorEvent(f"Failed to load country: {e}")

        elif isinstance(event, region_events.LoadRegionEvent):
            try:
                cur = self._connection.execute(
                    "SELECT region_id, region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords "
                    "FROM region WHERE region_id = ?",
                    (event.region_id(),)
                )
                row = cur.fetchone()
                if row is None:
                    yield app_events.ErrorEvent(f"Region id: {event.region_id()} not found.")
                else:
                    yield region_events.RegionLoadedEvent(self._row_to_region(row))
            except sqlite3.Error as e:
                yield app_events.ErrorEvent(f"Failed to load region: {e}")

        elif isinstance(event, cont_events.SaveNewContinentEvent):
            try:
                c = event.continent()
                continent_code = self.gui_to_db_text_null(c.continent_code, nullable = False)
                name = self.gui_to_db_text_null(c.name, nullable = False)
                cur = self._connection.cursor()
                cur.execute(
                    "INSERT INTO continent (continent_code, name) VALUES (?, ?)",
                    (continent_code, name)
                )
                self._connection.commit()
                new_id = cur.lastrowid

                row = self._connection.execute(
                    "SELECT continent_id, continent_code, name FROM continent WHERE continent_id = ?",
                    (new_id,)
                ).fetchone()

                yield cont_events.ContinentSavedEvent(self._row_to_continent(row))

            except sqlite3.IntegrityError as e:
                yield cont_events.SaveContinentFailedEvent(f"Unable to save continent: {e}")
            except Exception as e:
                yield cont_events.SaveContinentFailedEvent(f"Unexpected error saving continent: {e}")

        elif isinstance(event, country_events.SaveNewCountryEvent):
            try:
                c = event.country()
                country_code = self.gui_to_db_text_null(c.country_code, nullable = False)
                name = self.gui_to_db_text_null(c.name, nullable = False)
                continent_id = c.continent_id if c.continent_id is not None else None
                wikipedia = self.gui_to_db_text_null(c.wikipedia_link)
                keywords = self.gui_to_db_text_null(c.keywords)

                cur = self._connection.cursor()
                cur.execute(
                    "INSERT INTO country (country_code, name, continent_id, wikipedia_link, keywords) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (country_code, name, continent_id, wikipedia, keywords)
                )
                self._connection.commit()
                new_id = cur.lastrowid

                row = self._connection.execute(
                    "SELECT country_id, country_code, name, continent_id, wikipedia_link, keywords "
                    "FROM country WHERE country_id = ?",
                    (new_id,)
                ).fetchone()

                yield country_events.CountrySavedEvent(self._row_to_country(row))

            except sqlite3.IntegrityError as e:
                yield country_events.SaveCountryFailedEvent(f"Unable to save country: {e}")
            except Exception as e:
                yield country_events.SaveCountryFailedEvent(f"Unexpected error saving country: {e}")

        elif isinstance(event, region_events.SaveNewRegionEvent):
            try:
                r = event.region()
                region_code = self.gui_to_db_text_null(r.region_code, nullable = False)
                local_code = self.gui_to_db_text_null(r.local_code)
                name = self.gui_to_db_text_null(r.name, nullable = False)
                continent_id = r.continent_id if r.continent_id is not None else None
                country_id = r.country_id if r.country_id is not None else None
                wikipedia = self.gui_to_db_text_null(r.wikipedia_link)
                keywords = self.gui_to_db_text_null(r.keywords)

                cur = self._connection.cursor()
                cur.execute(
                    "INSERT INTO region (region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (region_code, local_code, name, continent_id, country_id, wikipedia, keywords)
                )
                self._connection.commit()
                new_id = cur.lastrowid

                row = self._connection.execute(
                    "SELECT region_id, region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords "
                    "FROM region WHERE region_id = ?",
                    (new_id,)
                ).fetchone()

                yield region_events.RegionSavedEvent(self._row_to_region(row))

            except sqlite3.IntegrityError as e:
                yield region_events.SaveRegionFailedEvent(f"Unable to save region: {e}")
            except Exception as e:
                yield region_events.SaveRegionFailedEvent(f"Unexpected error saving region: {e}")

        elif isinstance(event, cont_events.SaveContinentEvent):
            try:
                c = event.continent()
                if c.continent_id is None:
                    yield cont_events.SaveContinentFailedEvent("Missing continent id")
                    return

                code = self.gui_to_db_text_null(c.continent_code, nullable = False)
                name = self.gui_to_db_text_null(c.name, nullable = False)

                cur = self._connection.cursor()
                cur.execute(
                    "UPDATE continent SET continent_code = ?, name = ? WHERE continent_id = ?",
                    (code, name, c.continent_id)
                )
                if cur.rowcount == 0:
                    yield cont_events.SaveContinentFailedEvent(f"No continent with id {c.continent_id}")
                    return

                self._connection.commit()
                row = self._connection.execute(
                    "SELECT continent_id, continent_code, name FROM continent WHERE continent_id = ?",
                    (c.continent_id,)
                ).fetchone()
                yield cont_events.ContinentSavedEvent(self._row_to_continent(row))

            except sqlite3.IntegrityError as e:
                yield cont_events.SaveContinentFailedEvent(str(e))
            except Exception as e:
                yield cont_events.SaveContinentFailedEvent(f"Unexpected error saving continent: {e}")

        elif isinstance(event, country_events.SaveCountryEvent):
            try:
                c = event.country()
                if c.country_id is None:
                    yield country_events.SaveCountryFailedEvent("Missing country id")
                    return

                country_code = self.gui_to_db_text_null(c.country_code, nullable = False)
                name = self.gui_to_db_text_null(c.name, nullable = False)
                continent_id = c.continent_id if c.continent_id is not None else None
                wikipedia = self.gui_to_db_text_null(c.wikipedia_link)
                keywords = self.gui_to_db_text_null(c.keywords)

                cur = self._connection.cursor()
                cur.execute(
                    "UPDATE country SET country_code = ?, name = ?, continent_id = ?, wikipedia_link = ?, keywords = ? "
                    "WHERE country_id = ?",
                    (country_code, name, continent_id, wikipedia, keywords, c.country_id)
                )
                if cur.rowcount == 0:
                    yield country_events.SaveCountryFailedEvent(f"No country with id {c.country_id}")
                    return

                self._connection.commit()
                row = self._connection.execute(
                    "SELECT country_id, country_code, name, continent_id, wikipedia_link, keywords FROM country WHERE country_id = ?",
                    (c.country_id,)
                ).fetchone()
                yield country_events.CountrySavedEvent(self._row_to_country(row))

            except sqlite3.IntegrityError as e:
                yield country_events.SaveCountryFailedEvent(str(e))
            except Exception as e:
                yield country_events.SaveCountryFailedEvent(f"Unexpected error saving country: {e}")

        elif isinstance(event, region_events.SaveRegionEvent):
            try:
                r = event.region()
                if r.region_id is None:
                    yield region_events.SaveRegionFailedEvent("Missing region id")
                    return

                region_code = self.gui_to_db_text_null(r.region_code, nullable = False)
                local_code = self.gui_to_db_text_null(r.local_code)
                name = self.gui_to_db_text_null(r.name, nullable = False)
                continent_id = r.continent_id if r.continent_id is not None else None
                country_id = r.country_id if r.country_id is not None else None
                wikipedia = self.gui_to_db_text_null(r.wikipedia_link)
                keywords = self.gui_to_db_text_null(r.keywords)

                cur = self._connection.cursor()
                cur.execute(
                    "UPDATE region SET region_code = ?, local_code = ?, name = ?, continent_id = ?, country_id = ?, wikipedia_link = ?, keywords = ? "
                    "WHERE region_id = ?",
                    (region_code, local_code, name, continent_id, country_id, wikipedia, keywords, r.region_id)
                )
                if cur.rowcount == 0:
                    yield region_events.SaveRegionFailedEvent(f"No region with id {r.region_id}")
                    return

                self._connection.commit()
                row = self._connection.execute(
                    "SELECT region_id, region_code, local_code, name, continent_id, country_id, wikipedia_link, keywords FROM region WHERE region_id = ?",
                    (r.region_id,)
                ).fetchone()
                yield region_events.RegionSavedEvent(self._row_to_region(row))

            except sqlite3.IntegrityError as e:
                yield region_events.SaveRegionFailedEvent(str(e))
            except Exception as e:
                yield region_events.SaveRegionFailedEvent(f"Unexpected error saving region: {e}")

if __name__ == "__main__":
    engine = Engine()
