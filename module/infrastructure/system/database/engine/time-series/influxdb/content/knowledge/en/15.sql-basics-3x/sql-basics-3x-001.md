# The Role of SQL and DataFusion Dialect Scope in InfluxDB 3

> **Chapter:** SQL Basics (3.x). **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains why InfluxDB 3 makes SQL a native query language, what role Apache Arrow DataFusion plays in parsing and executing SQL, and the practical syntax scope that InfluxDB documents as supported. Learners will distinguish InfluxDB 3 SQL from InfluxQL and Flux, understand InfluxDB 3's database/table/column model, recognize key statement and function groups, and avoid assuming that all syntax from PostgreSQL, MySQL, or every DataFusion release runs as-is.

## 1. Objectives and Scope

InfluxDB is designed for time-series data such as server metrics, sensor telemetry, device events, and operational numbers. Across generations, how data is queried has changed:

- InfluxDB 1.x primarily used InfluxQL.
- InfluxDB 2.x introduced Flux, while maintaining partial InfluxQL compatibility.
- InfluxDB 3 supports native SQL and InfluxQL; SQL is built on Apache Arrow DataFusion.

SQL in InfluxDB 3 enables analysis close to the familiar SQL ecosystem: column filtering, aggregation, multi-table joins, unions, CTEs, and window functions. However, when using SQL in InfluxDB, learners must still understand the time-series data model, the time column, tags, fields, databases, and product limitations.

After this lesson, learners can:

1. Explain the role of SQL in InfluxDB 3 and the role of DataFusion in the query engine.
2. Distinguish between query language, SQL dialect, and query engine.
3. Describe the database → table → column model of InfluxDB 3 and its relationship to legacy bucket/measurement concepts.
4. Identify the SQL syntax groups documented as supported by InfluxDB 3: SELECT, WHERE, GROUP BY, HAVING, JOIN, UNION, WITH, OVER, ORDER BY, and LIMIT.
5. Apply proper quoting rules for identifiers, strings, timestamps, intervals, and data types.
6. Understand time-series extensions such as time, DATE_BIN, NOW(), and selector functions.
7. Choose between SQL or InfluxQL depending on requirements; avoid confusing InfluxDB 2.x Flux with a native language of InfluxDB 3.
8. Choose how to invoke queries via CLI, HTTP API, or client library and read results appropriately.

**Version scope:** the syntax and examples in this lesson are based on current InfluxDB 3 Core SQL documentation. InfluxDB 3 Enterprise, Cloud, and other releases may add configurations, permissions, or features; check the documentation for the exact edition and release before putting queries into production. This lesson is not a general SQL reference for all relational database management systems.

## 2. SQL, DataFusion, and InfluxDB: Three Distinct Concepts

### 2.1. SQL Is the Query Language

SQL (Structured Query Language) describes the data to read and how to process it. A SQL statement can specify:

- Columns to return with SELECT.
- Source table with FROM.
- Filter conditions with WHERE.
- Data grouping with GROUP BY.
- Table joining with JOIN.
- Ordering and row count with ORDER BY, LIMIT.

Sensor query example:

~~~sql
SELECT
  time,
  room,
  temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 100;
~~~

SQL describes the desired result; the syntax itself does not specify which files store the data or how the engine reads Parquet.

### 2.2. Apache Arrow DataFusion Is the Query Engine

InfluxDB 3 Core uses **Apache Arrow DataFusion** as the foundation for implementing SQL. DataFusion handles parsing, building, and executing query plans using Apache Arrow's columnar data model. Therefore, DataFusion is the engine behind the SQL statement, not a separate database that users must deploy alongside InfluxDB.

Arrow provides the type system and columnar data representation during processing. DataFusion uses Arrow types when evaluating expressions and generating results. This explains why column data types and query result types have clear semantics when integrating with Arrow/Parquet clients.

### 2.3. InfluxDB Adds Time-Series Semantics

InfluxDB integrates DataFusion with its data model and time-series capabilities:

- An InfluxDB database contains tables (measurements).
- The time column holds timestamps.
- Tags and fields are represented as columns in a table.
- Time-series functions such as DATE_BIN, selector functions SELECTOR_FIRST/SELECTOR_LAST, and documented statistical functions are available.
- Query APIs, CLI, and clients connect to an InfluxDB database.

Thus, the actual SQL is **SQL based on DataFusion, extended by InfluxDB for time-series**. Learners should use the InfluxDB 3 SQL reference as the definitive feature contract.

### 2.4. DataFusion Dialect Is Not Synonymous with PostgreSQL/MySQL

SQL has many dialects. Database systems may all support SELECT yet differ in:

- Identifier rules, data types, and literals.
- Built-in functions and how functions are called.
- JOIN, window, interval, and timestamp syntax.
- Administrative statements, DDL, DML, and transactions.
- Product-specific extensions.

Do not take a SQL statement from PostgreSQL, MySQL, SQL Server, or BigQuery and assume it will run on InfluxDB 3. DataFusion has its own syntax and function set; InfluxDB further restricts or extends them by version/edition. For example, InfluxDB 3 has the time column, Core's query time-range limit, selector functions, and dedicated native APIs.

Practical rule: **write against the InfluxDB 3 SQL reference, then test on the target server version**. If a syntax is not documented as supported by InfluxDB, do not infer that it will work just because another SQL system has a similar feature.

## 3. Where Does SQL in InfluxDB 3 Stand Compared to InfluxQL and Flux?

### 3.1. Comparison by Generation

| Generation | Primary Query Language | Context |
| --- | --- | --- |
| InfluxDB 1.x | InfluxQL | SQL-like language purpose-built for time-series |
| InfluxDB 2.x | Flux | Stream/table processing pipeline; InfluxQL has compatibility for some clients |
| InfluxDB 3.x | SQL and InfluxQL | Native SQL based on DataFusion; InfluxQL continues serving compatibility queries |

Flux was introduced in InfluxDB 2.x. According to current InfluxDB 3 documentation, Flux is not officially supported in InfluxDB 3. When migrating from 2.x to 3.x, Flux queries must be rewritten to SQL or InfluxQL rather than assuming legacy Flux queries run unmodified.

### 3.2. SQL and InfluxQL Serve Different Goals

InfluxQL is a SQL-like language designed specifically for InfluxDB 1.x and time-series queries. It includes keywords such as SHOW MEASUREMENTS, SHOW TAG KEYS, GROUP BY time(), and functions like MEAN, LAST, DERIVATIVE depending on support level.

SQL in InfluxDB 3 provides broader relational querying capabilities:

- JOIN two tables on an ON condition.
- UNION results of multiple SELECTs.
- CTEs via WITH.
- Window functions via OVER.
- Standardized SQL functions and documented time-series functions.

InfluxQL can be a suitable choice for preserving legacy queries during migration. When you need to join data across multiple tables, perform SQL window analysis, use CTEs, or evaluate complex relational expressions, SQL is usually more appropriate.

### 3.3. Language Selection Table

| Requirement | Usually Suitable Choice | Reason |
| --- | --- | --- |
| Continue using existing InfluxQL v1 queries | InfluxQL on InfluxDB 3 | Reduces changes during transition, within feature support scope |
| New queries requiring JOIN on time/device | SQL | Supports JOIN syntax and ON conditions |
| Combine results from multiple SELECTs | SQL | Supports UNION/UNION ALL |
| Compute moving average or rank per row | SQL | Supports window functions and OVER |
| Simple queries by measurement, tag, time | SQL or InfluxQL | Choose based on client ecosystem and team syntax conventions |
| Use existing Flux tasks on InfluxDB 2 | Flux on 2.x | Flux belongs to the 2.x generation; requires conversion if moving to 3.x |

Not every SQL query is faster than every InfluxQL query. Measure queries on actual data and workloads; choose a language based on required capabilities, compatibility, and benchmark results.

## 4. The InfluxDB 3 Data Model Seen Through SQL

### 4.1. Database, Table, and Column

In InfluxDB 3 Core:

| InfluxDB 3 Concept | Closest Equivalent in Previous Generations |
| --- | --- |
| Database | InfluxDB 2 bucket; InfluxDB 1 database + retention policy |
| Table | Measurement |
| Column | Time, tag key, or field key |

Example of a factory database with an environment table:

| time | site | sensor | temperature_c | humidity_pct |
| --- | --- | --- | ---: | ---: |
| 2026-12-07T05:00:00Z | hn-01 | th-07 | 26.7 | 74.2 |
| 2026-12-07T05:00:10Z | hn-01 | th-07 | 26.8 | 74.0 |
| 2026-12-07T05:00:00Z | hn-01 | th-08 | 27.1 | 70.5 |

SQL queries the table via FROM environment; both tags and fields are referenced as columns:

~~~sql
SELECT
  time,
  site,
  sensor,
  temperature_c,
  humidity_pct
FROM environment
WHERE site = 'hn-01';
~~~

Key difference from the traditional SQL model: the table still has a time-series structure. The time column holds the measurement timestamp; tags identify/group the source; fields hold measured values.

### 4.2. Column Types and Arrow

Common InfluxDB 3 Core column types:

| Role | Common SQL/Arrow Type | Example |
| --- | --- | --- |
| Timestamp | TIMESTAMP / Arrow Timestamp nanosecond | time |
| Tag | STRING or dictionary-encoded string | site, sensor, host |
| Signed integer field | BIGINT / INT64 | retry_count |
| Unsigned integer field | BIGINT UNSIGNED / UINT64 | bytes_total |
| Floating-point field | DOUBLE / FLOAT64; FLOAT / FLOAT32 | temperature_c, usage_pct |
| Boolean field | BOOLEAN | sensor_ok |
| String field | STRING | state, message |

Data types affect arithmetic, comparisons, casts, and the returned result type. For instance, you should not add a string to a number, or compare a timestamp with seconds without casting to the proper type.

### 4.3. Tag, Field, and Time in the Data Key

In InfluxDB 3 Core, each table has a primary key consisting of an ordered set of tags and the time column. Tags typically hold identifiers such as sensor_id, building_id, host; fields hold measured values. Tag columns have a fixed schema definition in the table once created.

This matters when using SQL:

- Tags can be used in WHERE, GROUP BY, JOIN, and ORDER BY.
- Fields are used in calculations and aggregates.
- time serves as the time axis and a common join key when combining data at the same timestamp.
- Two tables with the same tag name do not necessarily share the same business meaning; verify schema and units.

Do not treat a tag as an unimportant auxiliary column. A tag can be part of the primary key and affects how InfluxDB identifies data points.

## 5. Documented SQL Syntax Scope in InfluxDB 3

The InfluxDB 3 Core SQL reference documents a basic query structure consisting of the following clauses:

| Clause | Role |
| --- | --- |
| WITH | Declares named CTEs/subqueries for reuse within a query |
| SELECT | Selects columns, expressions, and calculations |
| FROM | Selects the source table/measurement |
| JOIN | Combines sources on an ON condition |
| WHERE | Filters rows by time, tag, field, or expression |
| GROUP BY | Groups rows for aggregation |
| HAVING | Filters groups after aggregation |
| UNION / UNION ALL | Combines results from multiple SELECTs |
| ORDER BY | Sorts results |
| LIMIT | Limits the number of returned rows |
| OVER | Defines a window for window functions |

This is the SQL scope listed in InfluxDB documentation; it is not a claim that every syntax feature of every SQL product is present. The following sections cover how to understand and use these clauses in a time-series context.

### 5.1. SELECT and FROM

SELECT specifies the columns to read; FROM specifies the table:

~~~sql
SELECT
  time,
  room,
  temp,
  hum
FROM home;
~~~

Use an asterisk when you need all tags, fields, and time:

~~~sql
SELECT *
FROM home
LIMIT 20;
~~~

In production dashboards or APIs, list only the columns actually needed. SELECT * may return more tags/fields than expected as the schema evolves.

### 5.2. WHERE Filtering Time, Tag, and Field

~~~sql
SELECT time, sensor, temperature_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn-01'
  AND temperature_c >= 25.0;
~~~

SQL treats time, tags, and fields as table columns and allows predicates on them in WHERE. Conditions must compare compatible types; strings use single quotes, while identifiers follow their own quoting rules.

### 5.3. GROUP BY and HAVING

GROUP BY groups rows by tag values or expressions; aggregate functions compute over each group:

~~~sql
SELECT
  sensor,
  AVG(temperature_c) AS mean_c,
  MAX(temperature_c) AS max_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY sensor
HAVING AVG(temperature_c) > 25.0
ORDER BY mean_c DESC;
~~~

HAVING filters grouped results after aggregation. Use WHERE to discard rows before grouping; use HAVING to filter groups based on aggregate values.

### 5.4. ORDER BY and LIMIT

~~~sql
SELECT time, host, usage_active
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 100;
~~~

ORDER BY time DESC retrieves the newest points first; LIMIT caps the number of rows. If a query needs deterministic ordering when multiple points share the same time, add an appropriate tie-breaker column such as a tag or business key.

### 5.5. JOIN

InfluxDB 3 SQL supports INNER, LEFT, RIGHT, and FULL OUTER JOIN according to the Core documentation:

~~~sql
SELECT
  t.time,
  t.sensor,
  t.temperature_c,
  a.severity,
  a.message
FROM temperature AS t
LEFT JOIN alarm_events AS a
  ON t.sensor = a.sensor
 AND t.time = a.time
WHERE t.time >= now() - INTERVAL '1 hour';
~~~

ON defines the join key. In this example, a temperature row is joined with an event from the same sensor at the exact same timestamp; LEFT JOIN preserves the temperature row even when no matching event exists.

Do not assume joining on timestamp will always yield one result. If either side has multiple rows with the same sensor + time, the join can multiply row counts. If collection intervals differ, timestamps may not match exactly; time bucketing, aggregation, or alignment rules are required before joining.

### 5.6. UNION and UNION ALL

UNION combines rows from multiple SELECTs and removes duplicates; UNION ALL keeps duplicate rows as well:

~~~sql
SELECT time, 'temperature' AS metric, temperature_c AS value
FROM environment
WHERE time >= now() - INTERVAL '1 hour'

UNION ALL

SELECT time, 'humidity' AS metric, humidity_pct AS value
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
~~~

UNION branches must have the same number of columns and compatible types. Use consistent aliases so clients receive a predictable result schema. UNION ALL avoids the deduplication step; use UNION only when business semantics actually require removing duplicate rows.

### 5.7. WITH and CTE

CTEs assign names to subqueries to separate logical steps:

~~~sql
WITH recent AS (
  SELECT time, sensor, temperature_c
  FROM environment
  WHERE time >= now() - INTERVAL '1 hour'
)
SELECT
  sensor,
  AVG(temperature_c) AS mean_c
FROM recent
GROUP BY sensor;
~~~

CTEs make queries easier to read and verify. Do not assume a CTE is always materialized into a temporary table or always makes a query faster; performance depends on the optimizer and execution plan.

### 5.8. OVER and Window Functions

Window functions compute over a set of related rows while preserving each row's identity:

~~~sql
SELECT
  time,
  room,
  temp,
  AVG(temp) OVER (PARTITION BY room) AS room_mean
FROM home
WHERE time >= '2026-12-07T04:00:00Z'
  AND time <  '2026-12-07T05:00:00Z'
ORDER BY room, time;
~~~

PARTITION BY room splits rows into room groups for window evaluation. Unlike GROUP BY aggregation, a window function can return every original row alongside the computed value.

## 6. Rules for Identifiers, Literals, and Data Types

### 6.1. Identifiers and String Literals Use Different Quotes

In InfluxDB 3 SQL:

- Use double quotes for identifiers (table, column, tag, field names) that need case sensitivity or contain spaces/special characters.
- Use single quotes for string literals.
- Unquoted identifiers are matched case-insensitively.
- The documentation recommends always wrapping identifiers in double quotes to avoid ambiguity when a schema has names differing only by case.

Example:

~~~sql
SELECT
  "time",
  "pH",
  "water temperature",
  "buoy location"
FROM "h2o-temperature"
WHERE "buoy location" = 'santa_monica';
~~~

If a table has two fields named ph and pH, an unquoted identifier may match both under case-insensitive resolution. Explicit quoting ensures the query selects the intended column.

### 6.2. String, Number, and Boolean Literals

~~~sql
SELECT *
FROM home
WHERE room = 'Kitchen'
  AND temp >= 25.5
  AND sensor_ok = TRUE;
~~~

String literals are enclosed in single quotes; integers and floating-point numbers are written directly; booleans use TRUE/FALSE. Do not wrap string literals in double quotes, as double quotes are reserved for identifiers.

### 6.3. Timestamp Literals

Points in time can be written in RFC3339 or RFC3339-like formats:

~~~sql
SELECT time, temp
FROM home
WHERE time >= '2026-12-07T05:00:00Z'
  AND time <  '2026-12-07T06:00:00Z';
~~~

Integer Unix epochs must be cast to TIMESTAMP if used as a timestamp:

~~~sql
SELECT *
FROM home
WHERE time >= 1796619600000000000::TIMESTAMP;
~~~

Do not quote an epoch number and expect the server to treat it as a timestamp automatically. An uncast epoch integer may be interpreted as a number rather than a point in time.

### 6.4. INTERVAL and Duration

SQL uses interval literals to represent durations:

~~~sql
SELECT *
FROM home
WHERE time >= now() - INTERVAL '4 minutes';
~~~

Units listed in the SQL documentation include nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks, months, years, and century. Writing explicit units makes queries readable and reduces confusion between timestamps and durations.

### 6.5. CAST and Data Types

DataFusion uses the Arrow type system to execute SQL. InfluxDB SQL supports string, signed/unsigned integer, floating-point, boolean, timestamp, and other types listed in the SQL data types reference.

You can cast using CAST syntax:

~~~sql
SELECT CAST(1234.5 AS BIGINT) AS whole_value;
~~~

Or the double-colon shorthand syntax:

~~~sql
SELECT
  '99'::BIGINT AS count_value,
  '2026-12-07T05:00:00Z'::TIMESTAMP AS event_time;
~~~

Type conversions should be deliberate. Casting a float to an integer may truncate the fractional part; casting an improperly formatted string can raise an error. For fields ingested from multiple producers, check the schema and types before writing expressions.

### 6.6. NULL and Conditional Expressions

SQL uses NULL to denote a missing/unknown value. Do not compare NULL with an equals sign; use IS NULL or IS NOT NULL:

~~~sql
SELECT time, sensor, battery_v
FROM environment
WHERE battery_v IS NOT NULL;
~~~

Documented conditional expressions include CASE, COALESCE, and NULLIF:

~~~sql
SELECT
  sensor,
  COALESCE(state, 'unknown') AS normalized_state,
  NULLIF(retry_count, 0) AS retry_nonzero
FROM device_status;
~~~

COALESCE picks the first non-NULL expression. NULLIF returns NULL when both arguments are equal. Use them to handle missing values or special denominators; do not replace NULL with 0 if 0 has a measurement meaning distinct from "no data".

## 7. SQL Functions and Time-Series Extensions

DataFusion provides many SQL function groups; InfluxDB 3 documents the supported function set and adds functions tailored to time-series. You do not need to memorize the entire list upfront. Choose functions according to the question at hand and check the SQL function reference for your deployed version.

### 7.1. Aggregate Functions

Common aggregates:

| Function | Meaning | Example |
| --- | --- | --- |
| COUNT | Counts rows/values | Number of samples in range |
| AVG / MEAN | Arithmetic mean | Average temperature |
| SUM | Total | Total bytes or event count |
| MIN | Minimum value | Lowest temperature |
| MAX | Maximum value | Highest temperature |

Example:

~~~sql
SELECT
  room,
  COUNT(temp) AS sample_count,
  AVG(temp) AS avg_temp,
  MIN(temp) AS min_temp,
  MAX(temp) AS max_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
ORDER BY room;
~~~

Aggregates usually reduce row count: many measurement points become one result per group. When you need to keep individual rows and add a statistic alongside them, see window functions in Section 5.8.

### 7.2. InfluxDB-Specific Selector Functions

Selector functions return a selected value together with its timestamp. Documented functions include:

- SELECTOR_FIRST: first value in the range.
- SELECTOR_LAST: last value in the range.
- SELECTOR_MIN: minimum value together with its timestamp.
- SELECTOR_MAX: maximum value together with its timestamp.

Example retrieving the value and timestamp of the latest reading:

~~~sql
SELECT
  SELECTOR_LAST(temperature_c, time)['value'] AS last_temperature,
  SELECTOR_LAST(temperature_c, time)['time'] AS last_time
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
~~~

Selectors differ from standard AVG/MIN/MAX in that they can return the timestamp of the selected record. This is useful when you need to know "when was the latest value measured" or "at what timestamp did the temperature peak occur".

### 7.3. Date/Time and Windowing Functions

Key time functions:

| Function | Role |
| --- | --- |
| NOW() | Current time in UTC |
| DATE_BIN() | Places timestamps into fixed-size bins |
| DATE_TRUNC() | Truncates timestamp to the start of a unit such as hour/day/month |
| DATE_PART() | Extracts components such as year, month, hour, minute |

Example computing average temperature over one-hour windows:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-12-07T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'
GROUP BY window_start, room
ORDER BY room, window_start;
~~~

DATE_BIN groups timestamps into uniform intervals; the origin timestamp determines bin boundaries. For time-series data, choose the origin and timezone deliberately so dashboards/reports align on the same boundaries.

### 7.4. Math, Approximate, and Regular-Expression Functions

The SQL reference also lists these function groups:

- Math: ABS, CEIL, FLOOR, ROUND, POWER, SQRT, LOG10, and trigonometric functions.
- Approximate: APPROX_MEDIAN, APPROX_DISTINCT, APPROX_PERCENTILE_CONT, and weighted variants.
- Regular expression: REGEXP_MATCH and REGEXP_REPLACE.
- Conditional: COALESCE and NULLIF.
- Window/ranking: ROW_NUMBER, RANK, DENSE_RANK, NTILE, CUME_DIST, PERCENT_RANK.

Approximate functions may trade accuracy for computational efficiency; do not substitute them for exact counts/percentiles when business logic requires exact results. APPROX_DISTINCT in the current Core documentation is explicitly noted as implemented for strings.

## 8. Schema Discovery with SQL

InfluxDB 3 SQL uses DataFusion's metadata commands and schema views.

### 8.1. SHOW TABLES

List tables (measurements) in a database:

~~~sql
SHOW TABLES;
~~~

Results include columns such as catalog, schema, table name, and table type. InfluxDB data tables typically belong to the iox schema; there are also system and information_schema schemas for internal metadata.

### 8.2. SHOW COLUMNS

Inspect a table's schema:

~~~sql
SHOW COLUMNS IN environment;
~~~

Results report column names, data types, and nullability. This is a necessary step before writing calculations or JOINs with another table.

### 8.3. information_schema

DataFusion provides SQL-style metadata views:

~~~sql
SELECT
  table_schema,
  table_name,
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_name = 'environment'
ORDER BY column_name;
~~~

You can query information_schema.tables to list tables/views or information_schema.columns to inspect columns. Use metadata views when you need to filter or sort schema information with SQL rather than simply reading SHOW output.

### 8.4. SHOW ALL and Session Configuration

SHOW ALL returns DataFusion session configuration options. The same information can be viewed via information_schema.df_settings:

~~~sql
SELECT *
FROM information_schema.df_settings
ORDER BY name;
~~~

Displayed settings help explain the query environment, though you should not alter server settings arbitrarily just to make a single query run. Operational configuration and limits must follow the edition's administration guide.

## 9. Running SQL Queries via CLI, HTTP API, and Clients

### 9.1. The influxdb3 CLI

The CLI command requires a database; the default language is SQL. You can explicitly specify the language to avoid confusion in environments using both SQL and InfluxQL:

~~~bash
influxdb3 query \
  --database iot_raw \
  --language sql \
  "SELECT time, sensor, temperature_c
   FROM environment
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC
   LIMIT 20"
~~~

To run InfluxQL, pass --language influxql. Do not rely on SQL syntax and forget to specify the language when calling an API/client that accepts multiple query languages.

### 9.2. Native v3 HTTP API

The native SQL endpoint is /api/v3/query_sql. Requests require the database and query:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM environment WHERE time >= now() - INTERVAL '1 hour' LIMIT 20"
~~~

Long queries can be sent via POST JSON. The API supports result formats such as json, jsonl, csv, parquet, and pretty depending on invocation/version. Clients must inspect Content-Type and parse the format properly; Parquet is binary, while JSONL contains one JSON object per line.

### 9.3. Python Client and Arrow Results

The InfluxDB 3 Python client can execute SQL and return an Arrow table:

~~~python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
    host="http://localhost:8181",
    database="iot_raw",
)

table = client.query(
    query="""
        SELECT time, host, usage_active
        FROM cpu
        WHERE time >= now() - INTERVAL '30 minutes'
        LIMIT 100
    """,
    language="sql",
)

print(table.schema)
print(table.select(["time", "host", "usage_active"]))
~~~

The Arrow table preserves schema and column types so the application can continue processing with PyArrow or compatible libraries. Keep tokens in environment variables or a secret manager; never commit tokens to source code or write them to logs.

### 9.4. Flight SQL and BI Tools

InfluxDB 3 supports various query connection methods, including HTTP and Flight (gRPC). Flight SQL is useful when analytics tools already support Arrow Flight SQL. However, not all Flight SQL clients support every InfluxDB-specific feature; for instance, parameterized queries and prepared statements have limitations noted in the API documentation. Check both client and server capabilities before choosing a protocol.

## 10. Time-Series Limits and Execution Scope

### 10.1. InfluxDB 3 Core Time-Range Limit

Current InfluxDB 3 Core documentation notes a query time-range limit of approximately **72 hours**, applying to both recent and historical data. This is a query limit to ensure performance, not a retention policy.

For example, a database may retain data for longer than 72 hours, yet a single Core query is not necessarily allowed to scan a span exceeding that limit. When 30-day analysis is needed, split into smaller windows—such as 24-hour slices—and combine results in the application tier, or use an edition/solution with appropriate capabilities.

### 10.2. Splitting Time Ranges Across Multiple Queries

Single-day query example:

~~~sql
SELECT
  sensor,
  COUNT(*) AS sample_count,
  SUM(energy_wh) AS total_energy_wh
FROM power
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
GROUP BY sensor;
~~~

Repeat for each day and record the start/end bounds alongside results. When combining aggregates:

- Sums and counts can be added across windows.
- Overall mean must be computed from total value divided by total count, not an unweighted average of daily means if sample counts differ by day.
- Overall min is the min of window mins; overall max is the max of window maxes.
- Multi-window percentiles cannot be computed by averaging individual window percentiles.

### 10.3. Queries Without a Time Predicate

SQL permits queries without a time condition:

~~~sql
SELECT *
FROM environment;
~~~

However, an unbounded query can return massive amounts of data, take a long time, or have results limited/truncated by the server, API, or client. For time-series data, specify a time range first, select only needed columns, and use LIMIT when inspecting samples.

### 10.4. UTC and Timezone Display

Timestamps in InfluxDB are represented in UTC. You can use AT TIME ZONE in timestamp expressions to interpret a point in time in a given timezone; this does not alter the underlying timestamp stored in the database. If a dashboard needs local time display, handle the timezone explicitly in the query or client—never modify raw timestamp data to match a viewer's timezone.

### 10.5. Distinguishing SQL Functionality from Write APIs

SQL in this lesson is a query language. Ingesting data into InfluxDB still goes through write mechanisms such as line protocol and the corresponding write APIs/clients. Do not treat SELECT/CTE/JOIN as a way to insert new points into the database. When derived results need to be stored, use an appropriate write/processing pipeline and track data lineage.

## 11. Lab: Identifying the Dialect and Running SQL Queries on InfluxDB 3 Core

This lab is read-only. Use a test database containing a home table with columns time, room, temp, and hum. If sample data is not present yet, load the Home sensor dataset following the InfluxDB 3 Core Get Started guide before starting the lab. Do not run write steps against a production database.

### 11.1. Environment Setup

Set host, database, and token in your environment:

~~~bash
export INFLUXDB3_HOST="http://localhost:8181"
export INFLUXDB3_DATABASE="iot_lab"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_LAB_TOKEN"
~~~

The token needs query permission on the lab database. If using a server with TLS or a different host, update the URL accordingly.

### 11.2. Running Default Native SQL

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT time, room, temp, hum
   FROM home
   WHERE time >= now() - INTERVAL '1 day'
   ORDER BY time DESC
   LIMIT 20"
~~~

Without passing a language flag, the CLI defaults to SQL. Note the returned columns and data types; if no rows appear, check the database, table, token, and time range.

### 11.3. Schema Exploration

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW TABLES"
~~~

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW COLUMNS IN home"
~~~

Cross-check the time column, room tag, and temp/hum fields against the data model. Record the SQL/Arrow type and nullability of each column.

### 11.4. Aggregating by Room

~~~sql
SELECT
  room,
  COUNT(temp) AS samples,
  AVG(temp) AS mean_temp,
  MAX(temp) AS max_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
ORDER BY room;
~~~

Identify what each result row represents. Compare the number of returned rows with the number of rooms that have data in the time range.

### 11.5. Computing Over Time Windows

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-12-07T00:00:00Z'::TIMESTAMP
  ) AS hour_start,
  room,
  AVG(temp) AS mean_temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'
GROUP BY hour_start, room
ORDER BY room, hour_start;
~~~

If sample data does not fall on December 7, 2026, replace the two bounds with an interval containing data. The goal is to understand DATE_BIN, origin, GROUP BY, and time range, not to obtain a fixed set of numbers.

### 11.6. Trying SQL JOIN

If the lab database has environment and alarm_events tables with sensor/time columns:

~~~sql
SELECT
  e.time,
  e.sensor,
  e.temperature_c,
  a.severity
FROM environment AS e
LEFT JOIN alarm_events AS a
  ON e.sensor = a.sensor
 AND e.time = a.time
WHERE e.time >= now() - INTERVAL '1 day'
LIMIT 100;
~~~

Observe rows without events: the right-side severity column can be NULL due to LEFT JOIN. If keys do not match on timestamp, no rows join; this is a data/key issue, not necessarily a syntax error.

### 11.7. Comparing SQL and InfluxQL

Same simple query in SQL:

~~~sql
SELECT AVG(temp) AS mean_temp
FROM home
WHERE room = 'Kitchen';
~~~

And InfluxQL:

~~~sql
SELECT MEAN(temp) AS mean_temp
FROM home
WHERE room = 'Kitchen';
~~~

To run InfluxQL, pass the language explicitly:

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --language influxql \
  "SELECT MEAN(temp) AS mean_temp FROM home WHERE room = 'Kitchen'"
~~~

Both queries share an equivalent goal, but their syntax and feature scope are not identical. Try adding JOIN/CTE/window functions in SQL to see the difference in language capabilities.

### 11.8. Completion Criteria

- Identify that the CLI defaults to SQL and how to select InfluxQL.
- Read schemas via SHOW TABLES and SHOW COLUMNS.
- Write SELECT statements with time predicates, tag filters, ORDER BY, and LIMIT.
- Compute aggregates grouped by tag.
- Understand DATE_BIN and window-based GROUP BY.
- Explain why JOIN requires an ON key and why NULLs may appear.
- Distinguish native DataFusion SQL from InfluxQL compatibility.

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Query cannot find table | Wrong database selected or wrong table name | Verify database context and SHOW TABLES |
| Identifier with spaces/case does not match | Identifier not properly quoted | Use double quotes for exact column/table names |
| String predicate does not match | Double quotes used for string literal or wrong value | Use single quotes for strings |
| Timestamp filters wrong range | Literal has wrong timezone/format or missing epoch cast | Use RFC3339 UTC or cast epoch explicitly |
| Interval fails to parse | Interval syntax does not follow SQL reference | Use INTERVAL '5 minutes', '1 hour', or supported units |
| Query returns too much data | Missing time predicate, SELECT *, or missing LIMIT | Narrow time range, select columns, and limit rows |
| Long historical query rejected on Core | Exceeds ~72-hour time-range limit | Split query into smaller windows |
| JOIN produces more rows than expected | Join key is not unique on one or both sides | Check duplicate keys; aggregate/deduplicate before joining |
| JOIN produces no matched rows | Timestamp/tag keys do not match or types differ | Check schema, time alignment, and ON condition |
| GROUP BY error | SELECT contains non-aggregated column missing from grouping | Add column to GROUP BY or use window function if keeping rows |
| Cast fails | Source data cannot be converted to target type | Inspect types and anomalous values before casting |
| SQL function does not exist | Function not in InfluxDB's documented supported set or version mismatch | Check SQL functions reference for exact edition/release |
| Query works in PostgreSQL but fails in InfluxDB | Dialect or feature differences | Write against InfluxDB SQL reference; do not assume compatibility |
| Flux query does not run on InfluxDB 3 | Flux is not officially supported on InfluxDB 3 | Convert query to SQL or InfluxQL |

### 12.1. Layered Troubleshooting Workflow

1. **Connectivity and permissions:** verify host, token, database, and query privileges.
2. **Dialect:** confirm whether the client is sending SQL or InfluxQL.
3. **Schema:** check table, column, and data type.
4. **Syntax:** check identifier quoting, literals, intervals, aliases, and clauses.
5. **Time range:** verify UTC timestamps and edition query limits.
6. **Semantics:** verify JOIN keys, GROUP BY, NULLs, and aggregate types.
7. **Response:** check status, Content-Type, format, and client parsing.

Do not modify queries randomly before knowing which layer the error belongs to. Keep a minimal reproducing query to isolate syntax from data and workload issues.

## 13. Best Practices for Writing SQL in InfluxDB 3

1. **Start from the time-series question:** identify metrics, tags, time range, and required resolution.
2. **Choose the right database/table:** database is a required context when calling CLI/API; measurements are queried as tables.
3. **Quote identifiers deliberately:** prefer double quotes for column/table names; use single quotes for strings.
4. **Filter time early:** place time predicates in WHERE to bound the data scanned.
5. **Select needed columns:** avoid SELECT * in recurring dashboards/queries if only a few fields are required.
6. **Use proper data types:** check SHOW COLUMNS, use CAST when needed, and avoid comparing incompatible types.
7. **Choose GROUP BY or OVER based on desired output:** GROUP BY reduces rows; window functions keep rows and add computed values.
8. **Define clear JOIN keys:** combine tag/device/time on meaningful keys; check for duplicates and unaligned timestamps.
9. **Choose functions by accuracy needs:** exact and approximate aggregates serve different purposes; do not substitute arbitrarily.
10. **Limit results:** use LIMIT for exploratory queries; slice windows if historical span exceeds Core limits.
11. **Use the right query interface:** CLI, HTTP API, Python client, or Flight SQL must pass the right language/database and parse the right format.
12. **Check release and edition:** supported syntax, functions, permissions, and limits may vary; the SQL reference for your deployed version is authoritative.

## 14. Pre-Production Query Checklist

- [ ] Verified exact InfluxDB 3 edition and version.
- [ ] Confirmed whether SQL or InfluxQL is the intended query language.
- [ ] Database context and token have query permission on the target database.
- [ ] Table/columns exist per SHOW TABLES/SHOW COLUMNS.
- [ ] Identifiers, string literals, timestamps, and intervals are properly quoted.
- [ ] Data types in expressions and casts are compatible.
- [ ] Query has a time predicate and time range within Core limits.
- [ ] SELECT returns only needed columns; LIMIT is present for inspection queries.
- [ ] GROUP BY, HAVING, or OVER chosen according to desired semantics.
- [ ] JOIN has a clear ON condition and duplicate keys have been checked.
- [ ] Aggregate/selector/approximate functions match accuracy requirements.
- [ ] Client parses Content-Type and response format correctly.
- [ ] Tokens are not placed in source code or logs.
- [ ] Tested query on a lab database and measured execution time and result size.

## 15. Self-Check Questions

1. **How do SQL and DataFusion differ?** SQL is the language describing the query; DataFusion is the query engine implementing and executing SQL inside InfluxDB 3.
2. **Is DataFusion a separate database that must be installed independently?** No; it is the engine InfluxDB 3 uses internally in its query path.
3. **Why shouldn't InfluxDB 3 SQL be called the PostgreSQL dialect?** Because syntax rules, data types, and function sets are determined by DataFusion along with InfluxDB's extensions and restrictions.
4. **Which query languages does InfluxDB 3 support?** Native SQL and InfluxQL; Flux is not officially supported on InfluxDB 3.
5. **What concept in InfluxDB 3 corresponds to a measurement?** A table.
6. **How are tags and fields represented in SQL?** Both are columns; tags typically identify/group sources, while fields hold measured values.
7. **What are double quotes and single quotes used for?** Double quotes for identifiers; single quotes for string literals.
8. **How does GROUP BY differ from window functions?** GROUP BY collapses multiple rows into group results; OVER computes over row groups while keeping each row's identity.
9. **What does JOIN need to combine two tables?** An ON condition specifying key columns; timestamps and key uniqueness must be checked.
10. **What is DATE_BIN used for?** Placing timestamps into fixed-length time windows anchored to an origin.
11. **What does SHOW COLUMNS help with?** Inspecting column names, data types, and nullability before writing queries.
12. **Where does the ~72-hour time-range limit apply?** Current InfluxDB 3 Core documentation states this limit for query range, not retention.
13. **Does a SQL query write points into the database?** No; writing data uses line protocol/write APIs/corresponding write clients.
14. **If a query runs in PostgreSQL but errors in InfluxDB 3, how do you handle it?** Consult the InfluxDB 3 SQL reference and verify dialect, functions, types, and syntax for the exact version.

## 16. Official Reference Documentation

- [InfluxDB 3 Core — SQL reference documentation](https://docs.influxdata.com/influxdb3/core/reference/sql/): SQL syntax, identifiers, literals, operators, clauses, JOIN, UNION, windows, and functions.
- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): SELECT/FROM/WHERE and time boundaries.
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): SQL types, Arrow mapping, casts, and numeric types.
- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/): SHOW TABLES, SHOW COLUMNS, and information_schema.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): choosing SQL/InfluxQL, CLI, HTTP API, clients, and query time-range limits.
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): SQL guides, aggregates, casting, comparisons, gap filling, and parameterized queries.
- [InfluxDB 3 Core — SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/): list of aggregate, selector, time/date, math, string, conditional, and window functions.
- [InfluxDB 3 Core — SQL JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): syntax and JOIN types.
- [InfluxDB 3 Core — Get started/data model](https://docs.influxdata.com/influxdb3/core/get-started/): database/table/column and InfluxDB 3 access tools.
- [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): differences across InfluxDB 3 products and supported query languages.
- [Apache Arrow DataFusion SQL reference](https://datafusion.apache.org/user-guide/sql/index.html): DataFusion's SQL foundation; cross-reference with InfluxDB docs for product scope.

**Key takeaway:** DataFusion is InfluxDB 3's SQL query engine; InfluxDB extends this engine with a database/table/time-series model and functions suited for time-series data. SQL offers broader relational capabilities than InfluxQL via JOIN, UNION, CTEs, and window functions, while InfluxQL remains useful for legacy query compatibility. The actual dialect is governed by the InfluxDB 3 SQL reference and the running version/edition, not by assuming every SQL query from another database system is compatible.
