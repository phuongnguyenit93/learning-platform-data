# InfluxDB 3: Databases, Tables, SQL, and InfluxQL

> **Scope:** This lesson uses **InfluxDB 3 Core** as the baseline for CLI syntax, HTTP APIs, and hands-on examples. The concepts of databases, tables, SQL, and InfluxQL also apply across other InfluxDB 3 deployments, though limits and administrative features may differ in Enterprise, Cloud, and earlier InfluxDB generations. Examples assume the server runs at `http://localhost:8181` and you have a token with appropriate permissions.

In server monitoring, factory sensors, or application event collection, we frequently ask: *what was each device's temperature over the past hour, which devices exceeded thresholds, and how do trends evolve?* InfluxDB 3 organizes timestamped records into **database → table → time, tags, fields columns**; users query using **SQL** or **InfluxQL**. Understanding how to structure data and select the query language determines downstream readability, aggregation, alerting, and operations.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Explain `database` and `table` in InfluxDB 3; compare them against `bucket`, `measurement`, and `retention policy` in prior generations.
2. Distinguish tags, fields, and timestamps, read a line protocol record, and predict the resulting table schema.
3. Use InfluxDB 3 Core to create a database, write data, inspect schema, and query the same dataset with both SQL and InfluxQL.
4. Choose between SQL and InfluxQL based on analytical needs while recognizing key syntax and compatibility differences.
5. Identify schema design risks, data retention behavior, and query limits specific to InfluxDB 3 Core.

## 2. Placing InfluxDB 3 in the right generation

Do not infer the query language solely from the name "InfluxDB": the deployed edition and active API dictate which statements are valid.

| Concept | InfluxDB 1.x | InfluxDB 2.x (OSS/TSM) | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Top-level data unit | Database combined with retention policy (RP) | Bucket | Database, with retention period attached to the database |
| Homogeneous dataset | Measurement | Measurement | Table; conceptually equivalent to measurement |
| Single-point model | Measurement, tags, fields, timestamp | Measurement, tags, fields, timestamp | Table, tags, fields, timestamp |
| Common query languages | InfluxQL | Flux; some InfluxQL compatibility paths | SQL and InfluxQL |
| Flux | Not native | Primary query language in many 2.x deployments | **Not supported** |
| Advanced SQL querying | Not a standard query interface | Not a standard query interface in OSS 2.x | DataFusion SQL: `JOIN`, `UNION`, window functions, etc. |

**Scope note:** This table covers common self-managed distributions and does not imply every "InfluxDB Cloud" offering exposes identical APIs. InfluxDB 3 Core, Enterprise, and cloud products can differ in quotas, query windows, retention, and operations. Do not apply Core administrative commands blindly to other services.

In InfluxDB 1.x, a logical address could be `database + retention policy + measurement`. In InfluxDB 2.x, a `bucket` combines data and retention policy. In InfluxDB 3 Core, a `database` is a named storage namespace containing multiple `tables`; there is no separate v1-style retention policy entity in the storage model. However, InfluxQL/v1 compatibility includes a **DBRP** (database/retention-policy) convention, covered in Section 7.

## 3. InfluxDB 3 data model: database, table, tags, fields, time

Suppose a factory system `plant-a` collects sensor temperature, humidity, and health status. A suitable layout is:

~~~text
Database: plantmetrics
  |
  +-- Table: env_sensor
  |     time | site (tag) | device (tag) | temp_c (field)
  |          |            |              | humidity_pct (field)
  |          |            |              | healthy (field)
  |
  +-- Table: equipment_event
        time | site (tag) | device (tag) | status (field) | alarm_code (field)
~~~

- **Database** `plantmetrics` is the namespace specified by clients when writing or querying. One database holds multiple tables.
- **Table** `env_sensor` groups points sharing semantics and a similar schema. In line protocol, the leading name on each line was called *measurement* in v1/v2, and maps to a *table* in InfluxDB 3.
- **Tags** such as `site=plant-a`, `device=s01` are contextual/identifying attributes; tag values are **strings**. Tags suit filtering, grouping, and distinguishing devices or metric sources.
- **Fields** such as `temp_c=25.3`, `healthy=true` hold measured values or event payloads. Fields support float, integer, unsigned integer, string, and boolean types.
- **Timestamp** is the point's time, always present; in SQL the column is named `time`. Timestamps are processed in UTC and support up to nanosecond precision.

One point written in **line protocol**:

~~~text
env_sensor,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0,healthy=true 1735689600000000000
~~~

Broken into four parts:

| Segment | Meaning |
| --- | --- |
| `env_sensor` | Table name |
| `site=plant-a,device=s01` | Tag set, separated from table name by a comma |
| `temp_c=25.3,humidity_pct=62.0,healthy=true` | Field set, separated from tags by a space |
| `1735689600000000000` | Unix timestamp in **nanoseconds**, i.e., 2025-01-01 00:00:00 UTC |

General syntax:

~~~text
<table>[,<tag>=<value>...] <field>=<value>[,<field>=<value>...] [<timestamp>]
~~~

The trailing timestamp can be **omitted**; the server assigns receipt time. At least one field is required. String field values must be double-quoted (e.g., `status="warning"`); signed integers carry an `i` suffix (e.g., `alarm_code=17i`), floats look like `25.3`, booleans `true`. Do not wrap tag values in double quotes in line protocol. When supplying explicit timestamps, match the write API's `precision` unit: `1735689600000000000` above is nanoseconds, not seconds.

**From line protocol to SQL table:** after writing that line, table `env_sensor` contains a row with columns `time`, `site`, `device`, `temp_c`, `humidity_pct`, `healthy`. Both tag and field columns appear as SQL columns, though the tag/field distinction still matters for InfluxQL, series organization, and schema design. A record missing a field receives `NULL` in that column.

**Point identity:** within a table, the combination **timestamp + entire tag set** identifies the same point. Do not treat repeated writes with identical timestamps and tags as a reliable `UPDATE`: InfluxDB 3 Core warns that overwriting a field on the same point **does not guarantee which value will be retained**. For changing state or events, prefer append-only writes with new timestamps.

### How to choose tags and fields?

| Data | Recommended | Reason |
| --- | --- | --- |
| Site, device, host, region | Tag | Used to filter or group series |
| Temperature, CPU percentage, voltage | Numeric field | Aggregatable with `AVG`, `MAX`, trend calculations |
| Operational state that changes per reading | Boolean/string field | Observed value at each timestamp |
| Event code identifying an event source/type | Tag or field depending on queries | Tag if frequently filtered/grouped by code; field if part of event payload |
| Measurement time | Timestamp | Uses the `time` column; avoid duplicating it as a tag |

InfluxDB 3 differs architecturally from TSM generations and handles higher tag cardinality better, yet that does **not** mean adding unlimited tags or columns is free. Overly wide tables, sparse columns with many nulls, and complex tag sets still affect cost, query speed, and writes. Keep column names consistent; the same key cannot act as both a tag and a field in the same table.

## 4. Lab: creating a database and writing three points in InfluxDB 3 Core

This lab uses a Bash-style shell and a **running InfluxDB 3 Core** instance at `http://localhost:8181`. The client needs `influxdb3`, `curl`, and a token with suitable permissions. In the commands below, `$INFLUX_TOKEN` is an environment variable holding **your** token, not a literal string to copy verbatim; avoid storing real tokens in docs or repositories.

### Step 1: create a database

~~~bash
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --retention-period 7d \
  plantmetrics
~~~

This creates database `plantmetrics` with a 7-day retention period. **In InfluxDB 3 Core**, `retention-period` is set at database creation and **cannot be modified** afterward; changing it requires creating another database and migrating data. If omitted, data does not expire by default. Core uses `implicit` schema mode: tables and columns are created automatically from line protocol writes; no SQL `CREATE TABLE` is needed for this example.

### Step 2: write data at the current time

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=plantmetrics" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0,healthy=true
env_sensor,site=plant-a,device=s02 temp_c=28.1,humidity_pct=58.2,healthy=false
equipment_event,site=plant-a,device=s02 status="warning",alarm_code=17i'
~~~

Here **timestamps are omitted**, so the server uses receipt time. Consequently, subsequent examples filtering with `now() - 1 hour` will see the data if you just ran the command and writes succeeded. **Two tables** are created automatically: `env_sensor` (two rows) and `equipment_event` (one row). Events and sensor metrics are split into separate tables so field semantics remain stable.

Core's native write API is `POST /api/v3/write_lp?db=...`. Note carefully: with `/api/v3/write_lp`, the default timestamp unit is inferred from magnitude (`precision=auto`); to prevent misguessing in real applications, explicitly set `precision=second`, `millisecond`, or `nanosecond` when providing timestamps.

### Step 3: inspect table and column names

~~~bash
influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  "SHOW TABLES"

influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  "SHOW COLUMNS IN env_sensor"
~~~

`SHOW TABLES` may also return system tables and `information_schema`; look for rows under the `iox` schema to locate the two data tables you just wrote. `SHOW COLUMNS IN env_sensor` displays column names, data types, and nullability. `time` is a timestamp; `site` and `device` are string/tag columns; `temp_c` and `humidity_pct` are floats, and `healthy` is boolean.

If database creation reports it already exists, do not blindly recreate it; use another database for the exercise or inspect existing permissions/schema. If you receive `401` or `403`, check your token and permissions. If you receive `404`, verify the database name and server URL. If writes are rejected due to type errors, check string quoting, integer suffixes, and column type consistency across points.

## 5. Querying with SQL: filtering, aggregating, and analyzing

InfluxDB 3 uses **Apache Arrow DataFusion** for SQL. This is an SQL dialect for querying time-series data; do not assume MySQL/PostgreSQL DML/DDL statements (`INSERT INTO`, `UPDATE`, `CREATE TABLE`) replace InfluxDB 3's line protocol and management APIs.

### 5.1. Finding sensors and latest readings

~~~sql
SELECT time, site, device, temp_c, humidity_pct, healthy
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 20;
~~~

- `SELECT` picks columns to return; in SQL, both tags and fields can be selected as columns.
- `FROM env_sensor` specifies the table.
- `WHERE` selects a relative **UTC** time window and filters tag `site`.
- `ORDER BY time DESC` is required when you want descending chronological order; never assume returned rows are pre-sorted as desired.

Finding sensors exceeding 27 °C:

~~~sql
SELECT time, device, temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND temp_c > 27
ORDER BY time DESC;
~~~

With the three practice lines above, assuming successful writes, the threshold query will include `s02` at temperature `28.1`. This is a **condition-detection** query and does not automatically generate or send alerts; periodic alerting requires a scheduler, rule, or appropriate Processing Engine/notification mechanism.

### 5.2. Grouping by time windows

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
  site,
  AVG(temp_c) AS avg_temp_c,
  MAX(temp_c) AS max_temp_c,
  COUNT(*) AS points
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

`DATE_BIN` aligns each timestamp to the start of its 5-minute interval. `GROUP BY 1` refers to the first `DATE_BIN` expression in `SELECT`; adding `site` breaks results out per factory. This is how you *downsample* many raw points into dashboard-ready summaries. The 5-minute bins align to fixed clock boundaries, not "5 minutes from the first data point".

To compute statistics **per device**, include `device` in both `SELECT` and `GROUP BY`; otherwise, the result averages across all devices at the same `site`:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
  site,
  device,
  AVG(temp_c) AS avg_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site, device
ORDER BY bucket_start, device;
~~~

### 5.3. Comparing a reading with the previous reading

SQL supports window functions to compute differences along a series:

~~~sql
SELECT
  time,
  device,
  temp_c,
  temp_c - LAG(temp_c) OVER (
    PARTITION BY device
    ORDER BY time
  ) AS delta_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY device, time;
~~~

`PARTITION BY device` keeps comparisons from mixing across devices; `LAG` fetches the preceding temperature reading. The first row for each device yields `delta_temp_c = NULL` because there is no prior row within the filtered range. If a `device` appears across multiple `sites`, partition by **both** `site, device`. SQL in InfluxDB 3 also supports `JOIN`, `UNION`, CTEs, and advanced analytics; when joining on timestamps, remember two sensor streams rarely share identical timestamps.

### 5.4. Inspecting schema when data is unfamiliar

~~~sql
SHOW TABLES;
SHOW COLUMNS IN env_sensor;

SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor';
~~~

`SHOW TABLES` and `SHOW COLUMNS` are shown separately to run one at a time; many API tools accept a single query per request. When using the API, do not concatenate all three statements into one `q` string expecting automatic splitting.

## 6. Querying the same data with InfluxQL

**InfluxQL** is an SQL-like query language originally designed for InfluxDB 1.x, centered on measurements, series, tags, and time windows. InfluxDB 3 Core supports InfluxQL alongside SQL to serve time-series queries and existing tooling, though InfluxQL is **not equivalent to DataFusion SQL** in syntax or feature set.

### 6.1. Listing measurements and distinguishing tags/fields

~~~sql
SHOW MEASUREMENTS;
SHOW TAG KEYS FROM "env_sensor";
SHOW FIELD KEYS FROM "env_sensor";
~~~

`SHOW MEASUREMENTS` in InfluxQL corresponds to listing tables; `SHOW TAG KEYS` and `SHOW FIELD KEYS` expose schema by **InfluxDB role**, whereas SQL `SHOW COLUMNS` shows everything uniformly as columns.

### 6.2. Filtering points over the past hour

~~~sql
SELECT "temp_c", "humidity_pct", "device"
FROM "env_sensor"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
ORDER BY time DESC
LIMIT 20;
~~~

Compared to SQL:

- SQL uses `now() - INTERVAL '1 hour'`; InfluxQL uses duration literal `now() - 1h`.
- InfluxQL uses `FROM "env_sensor"` for the measurement; tag/field identifiers in statements are typically double-quoted; string tag **values** use single quotes.
- `SELECT` and `WHERE` look similar to SQL, but functions, grouping, series semantics, and feature support differ.

### 6.3. Averaging by time window and tag

~~~sql
SELECT MEAN("temp_c") AS "avg_temp_c"
FROM "env_sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "site";
~~~

`GROUP BY time(5m)` splits the interval into fixed windows; `GROUP BY "site"` further splits by tag. **InfluxQL only allows grouping by tags and time, not directly by fields like SQL.** When you need to group by a field attribute or perform complex joins/window functions, SQL is usually the better fit.

When comparing SQL and InfluxQL results, note that InfluxQL can return data grouped into separate series per tag set, while SQL returns a flat row/column table. The timestamp on an aggregated row is the **window start**; it may fall earlier than the `WHERE` boundary if the query starts mid-window.

### 6.4. Invoking InfluxQL via CLI

~~~bash
influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  --language influxql \
  'SELECT MEAN("temp_c") FROM "env_sensor" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
~~~

In `influxdb3 query`, SQL is the default language; add `--language influxql` to run InfluxQL. Omitting that flag while sending `GROUP BY time(5m)` will fail because SQL does not recognize that InfluxQL syntax.

## 7. Query APIs and compatibility considerations

InfluxDB 3 Core exposes distinct HTTP endpoints; **each language goes to its corresponding endpoint**:

| Purpose | InfluxDB 3 Core HTTP API | Key requirements |
| --- | --- | --- |
| Write line protocol | `POST /api/v3/write_lp?db=plantmetrics` | Body is line protocol |
| Query SQL | `GET/POST /api/v3/query_sql` | `db` and `q` (SQL) |
| Query InfluxQL | `GET/POST /api/v3/query_influxql` | `db` and `q` (InfluxQL) |
| InfluxDB v1 query compatibility | `/query` | v1-style syntax and parameters, InfluxQL queries only |
| v2 client write compatibility | `/api/v2/write` | `bucket` parameter indicates target database |

The following two calls perform equivalent filtering; each request specifies the database and its own query string:

~~~bash
# SQL
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"plantmetrics","q":"SELECT time, device, temp_c FROM env_sensor WHERE time >= now() - INTERVAL '\''1 hour'\'' ORDER BY time DESC LIMIT 10","format":"json"}'

# InfluxQL
curl --request POST "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"plantmetrics","q":"SELECT \"temp_c\", \"device\" FROM \"env_sensor\" WHERE time >= now() - 1h ORDER BY time DESC LIMIT 10","format":"json"}'
~~~

The SQL command runs in a Bash shell, hence the single-quote escape `'\''` inside `--data`. When building requests programmatically, let a JSON library handle escaping; avoid manual string concatenation with user parameters. These APIs support parameterized queries to reduce escaping bugs and prevent SQL injection.

**DBRP when using v1-style clients:** Traditional InfluxQL operates on a *database + retention policy* pair. In the InfluxDB 3 Core model, retention periods are no longer standalone RPs, yet database names formatted as `database_name/retention_policy_name` (such as `telegraf/autogen`) are used for DBRP mapping in v1-compatible workflows. When migrating legacy dashboards or InfluxQL clients, verify how `db` and `rp` resolve rather than assuming old bucket/DBRP names match automatically. In this lab, querying directly via the **v3 InfluxQL API** targets `db=plantmetrics` as shown above.

## 8. SQL vs. InfluxQL: choosing by task

| Scenario | Language choice | Rationale |
| --- | --- | --- |
| Time-series dashboards with existing InfluxQL queries | InfluxQL | Preserves `MEAN`, `GROUP BY time(...)`, `SHOW MEASUREMENTS`; check feature compatibility |
| Complex analytics needing `JOIN`, `UNION`, window functions | SQL | DataFusion SQL provides these capabilities |
| Grouping or analyzing by a field value | SQL | SQL can `GROUP BY` expressions/columns; InfluxQL `GROUP BY` supports tags/time |
| Viewing data as standard tables and BI integration | SQL | Columns, functions, and semantics align closely with the SQL ecosystem |
| Migrating from Flux on InfluxDB 2.x to InfluxDB 3 | Rewrite in SQL or InfluxQL | **InfluxDB 3 does not run Flux**; migrating is not just changing endpoints |
| Simple per-device temperature queries | Either | Choose based on existing tools and team familiarity |

Do not assume 100% of 1.x InfluxQL features behave identically in 3 Core. According to Core feature documentation, some items remain unsupported or in development, such as `SLIMIT` and `SOFFSET`. When porting legacy queries, consult the feature support matrix and test directly against the target version.

## 9. Connecting Telegraf, data retention, and alerting

### Telegraf ingesting metrics into the database

Telegraf reads data from input plugins (CPU, OS, HTTP, sensors...) and writes to outputs. Starting with **Telegraf 1.38**, InfluxDB 3 Core supports the native `outputs.influxdb_v3` plugin, which uses `/api/v3/write_lp`:

~~~toml
# Illustrative telegraf.conf snippet
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_DB_TOKEN"
  database = "plantmetrics"
~~~

In real environments, load the token from an environment variable or secret manager rather than committing live tokens. For older Telegraf releases, `outputs.influxdb_v2` can still write to Core's `/api/v2/write` compatibility API; in that case `bucket` carries the **InfluxDB 3 database name** and `organization = ""`. Do not configure `outputs.influxdb_v3` on Telegraf versions that do not support it.

### Retention, query window, and alerting are three separate concerns

- **Retention** governs how old queryable data can be. Core lets you set retention at database creation; over time, expired points are hidden from query results and later cleaned from storage. Default is no expiration; changing retention in Core requires a new database. Enterprise offers more flexible retention management, including configurable table-level retention.
- **Query window** is the time span covered by a single query. According to InfluxDB 3 **Core** docs, a query's range is bounded to roughly **72 hours**, even when querying an older historical slice. This is **not** a 72-hour retention limit and does not mean Core only keeps 72 hours of data. When you need long-range historical analytics, evaluate an appropriate solution/edition (such as Enterprise) rather than just extending retention.
- **Alerting** requires a condition evaluator (schedule or trigger), a notification channel, and duplicate/delay controls. `SELECT ... WHERE temp_c > 27` only returns breaching points. InfluxDB 3 includes a Processing Engine and Python plugins/triggers for certain alerting workflows; specific alert configuration belongs to a dedicated operations lesson.

### Query and schema optimization practices

1. Always bound the `time` range and project only needed columns instead of `SELECT *` on large tables.
2. Design tags around dimensions actually used for filtering/grouping; keep schemas stable and avoid creating a tag and a field with the same name.
3. Write all fields of a measurement event in **the same point**; if each field arrives with a different timestamp, the table accumulates `NULL` cells that make queries costlier.
4. Keep each field's data type consistent across writes; avoid writing an integer in one batch and a string in another to the same column.
5. Choose retention based on cost and requirements; design dedicated downsampled/aggregated tables for long-term history when needed.
6. For events representing new state transitions, write new points with new timestamps instead of relying on overwrites at identical timestamps and tags.

## 10. Self-check exercises

**Exercise 1 — Design:** A company measures `vibration_mm_s` and `pressure_bar` across multiple machines in two plants. Specify the database name, table, 2 tags, 2 fields, and timestamp. *Hint:* database `plantmetrics`, table `machine_sensor`, tags `site` and `device`; numeric fields for the two measured quantities.

**Exercise 2 — Write two queries:** Compute each device's average temperature over the last 15 minutes. SQL can use `AVG(temp_c)` with `GROUP BY device`; InfluxQL can use `MEAN("temp_c")` with `GROUP BY "device"`. To break down by 5-minute windows, add `DATE_BIN(INTERVAL '5 minutes', time)` in SQL or `time(5m)` in InfluxQL.

~~~sql
-- SQL
SELECT device, AVG(temp_c) AS avg_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY device;

-- InfluxQL (run separately against the InfluxQL endpoint)
SELECT MEAN("temp_c") AS "avg_temp_c"
FROM "env_sensor"
WHERE time >= now() - 15m
GROUP BY "device";
~~~

**Exercise 3 — Spot the bug:** Why is `SELECT MEAN("temp_c") FROM "env_sensor" WHERE time >= now() - 1h GROUP BY "temp_c"` not a valid way to "group by temperature" in InfluxQL? **Answer:** `temp_c` is a **field**, whereas InfluxQL's `GROUP BY` supports tags or time. To group by field values or ranges, use SQL with an appropriate grouping expression.

## 11. Key takeaways

- InfluxDB 3 Core: **databases contain tables; tables contain `time`, tags, and fields**. In v1/v2 terms, a table corresponds to a measurement and a database plays a role similar to a v2 bucket.
- **SQL** excels at tabular queries and advanced analytics; **InfluxQL** suits time-series queries and v1 compatibility. Do not mix SQL's `INTERVAL '1 hour'` with InfluxQL's `1h`/`time(5m)`.
- **Flux is not supported in InfluxDB 3**. Upgrading from v2 requires rewriting queries and checking InfluxQL feature support on the target edition.
- **Retention, query window, and event timestamp** are three distinct concepts; InfluxDB 3 Core has an ~72-hour query range limit and immutable retention set at database creation.

## Official references

1. [InfluxDB 3 Core — Data model and schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
2. [InfluxDB 3 Core — Line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
3. [InfluxDB 3 Core — Create databases, retention, and DBRP](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
4. [InfluxDB 3 Core — SQL and InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/)
5. [InfluxDB 3 Core — Querying via the v3 HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/)
6. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
7. [InfluxDB 3 Core — Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)

*Syntax, endpoints, and Core limits in this lesson were verified against InfluxData documentation; before production deployment, verify documentation for your exact running version and edition.*
