# JOIN and UNION by Product and Version Support

> **Chapter:** SQL Basics (3.x)  
> **Scope:** Distinguishing JOIN and UNION in InfluxDB 3 SQL; choosing the right way to combine time-series data; understanding join conditions, nulls, duplicates, column types, and product/dialect limits.  
> **Principle:** InfluxDB 3 SQL supports JOIN and UNION. InfluxQL is a different language and lacks JOIN. Flux has its own join/union functions in InfluxDB 2.x; Flux syntax is not SQL.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how JOIN combines data horizontally based on key conditions, while UNION stacks result sets vertically.
2. Choose INNER, LEFT, RIGHT, or FULL OUTER JOIN according to row-retention requirements.
3. Write JOIN conditions for sensor data, metrics, and events using timestamps together with device-identifying tags.
4. Recognize that JOIN on timestamps performs exact matching rather than nearest-neighbor lookup.
5. Prevent unintended row multiplication when join keys are not unique on one or both sides.
6. Use UNION and UNION ALL appropriately; align column counts, column order, and data types.
7. Distinguish SQL support from InfluxQL and Flux.
8. Verify feature support for the running product and release before deploying queries.

## 2. JOIN and UNION Solve Two Different Problems

InfluxDB 3 stores data in databases and tables (measurements). A system may store temperature, pressure, machine states, and alert events in separate tables. When querying, two common needs arise:

- Combining related columns from two tables into the same row—for example, a device's temperature alongside an event that occurred at that exact time. That is **JOIN**.
- Stacking rows from multiple tables with compatible output schemas into one result set—for example, putting temperature and pressure readings into one unified measurement event list. That is **UNION**.

| Criterion | JOIN | UNION / UNION ALL |
|---|---|---|
| Combination direction | Horizontal: adds columns from the other side | Vertical: appends rows into the same result |
| Condition | `ON` specifies key columns used to match | No `ON`; both SELECTs must have compatible schemas |
| Output column count | Usually more columns than either input | Column count must match each branch's column count |
| Unmatched records | Depends on INNER/LEFT/RIGHT/FULL | Still included if the branch's SELECT returns the row |
| Duplicates | Can multiply rows when keys are non-unique | `UNION` removes duplicate rows; `UNION ALL` keeps all rows |
| Use when | Enriching a record with attributes or events | Merging multiple sources sharing the same row shape |

Visual example:

~~~text
JOIN

sensor_metrics                 sensor_events
time       device temp         time       device severity
10:00:00   s17    28.6         10:00:00   s17    warn
10:01:00   s17    29.1         10:02:00   s17    crit

LEFT JOIN on time + device
time       device temp  severity
10:00:00   s17    28.6  warn
10:01:00   s17    29.1  NULL

UNION ALL

temperature_readings          pressure_readings
time       device value       time       device value
10:00:00   s17    28.6        10:00:00   s17    101.2

Stack rows into a normalized result
metric       time       device value
temperature  10:00:00   s17    28.6
pressure     10:00:00   s17    101.2
~~~

Do not use UNION to try placing two measurements into two columns on the same row. Do not use JOIN if you only need to stack records that share a schema.

## 3. Support Boundaries: SQL, InfluxQL, and Flux

InfluxDB 3 offers SQL and InfluxQL. SQL is the primary query language of the v3 generation; InfluxQL is retained for InfluxDB v1-compatible workloads. The two languages differ in syntax surface and feature level.

| Product / Dialect | SQL JOIN | SQL UNION | Notes |
|---|---|---|---|
| InfluxDB 3 Core — SQL | Yes | Yes | Core SQL docs describe JOIN and UNION; Core currently has its own query time-range limit |
| InfluxDB 3 Enterprise — SQL | Yes | Yes | SQL based on Apache DataFusion; docs describe JOIN, UNION, and complex queries |
| InfluxDB 3 Cloud — SQL | Yes | Yes | Cloud-hosted service based on Enterprise; refer to corresponding Cloud docs |
| InfluxDB Cloud Serverless — SQL | Yes | Yes | API surface differs from Core/Enterprise, yet SQL docs cover JOIN and UNION |
| InfluxDB Cloud Dedicated — SQL | Yes | Yes | Dedicated SQL docs cover JOIN and UNION |
| InfluxDB Clustered — SQL | Yes | Yes | Clustered SQL docs cover JOIN and UNION |
| InfluxDB 3 — InfluxQL | No JOIN | No SQL UNION clause | InfluxQL does not offer full SQL capabilities |
| InfluxDB 1.x/2.x — InfluxQL | No JOIN | No SQL UNION clause | Not the InfluxDB 3 SQL engine |
| InfluxDB 2.x — Flux | Has `join` function | Has `union()` function | Flux pipeline functions, not SQL clauses |

**Version note:** current JOIN/UNION reference pages document syntax per product, without stating a single minimum version across every product and deployment. Therefore, do not infer a feature floor from another product's documentation page. Record your server product/version, check release notes, and run test queries on the target instance before moving to production.

### 3.1. SQL in InfluxDB 3

InfluxDB 3 SQL uses a query engine based on Apache DataFusion and adds capabilities for time-series data. InfluxData documentation states explicitly that SQL supports complex queries including JOIN, UNION, window functions, and more.

CLI on InfluxDB 3 Core/Enterprise can specify the database and query language:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "SELECT time, device_id FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'"
~~~

SQL is the default language in the CLI example. To run InfluxQL, pass `--language influxql`. For Cloud products, use the query interface/API supported by that product; do not assume all services share identical endpoints or authentication methods.

### 3.2. InfluxQL Is Not Simplified SQL

InfluxQL has SQL-like syntax in parts such as SELECT, WHERE, and GROUP BY, yet lacks full SQL capabilities. InfluxData documentation explicitly states that InfluxQL does not support JOIN. InfluxQL syntax also lacks SQL's UNION clause.

Therefore:

- Do not copy `SELECT ... JOIN ...` into an InfluxQL query.
- Do not assume `UNION ALL` works just because InfluxQL accepts SELECT.
- If a workload needs JOIN/UNION in InfluxDB 3, choose SQL and verify the product's SQL endpoint/API.
- If maintaining legacy InfluxQL applications, you can keep using supported InfluxQL queries; data combination must happen in the application tier or via a deliberate migration to SQL.

### 3.3. Flux in InfluxDB 2.x Has Its Own Join/Union

Flux provides the `join` package/function to join streams and `union()` to merge streams. This uses a stream-of-tables model and pipeline functions, distinct from SQL JOIN/UNION syntax. Do not send a Flux script to an InfluxDB 3 SQL query endpoint expecting the engine to translate it automatically.

## 4. JOIN in InfluxDB 3 SQL

JOIN combines rows from the left table and right table where values in the `ON` condition match. JOIN is commonly used to pair:

- Metrics with device states or events.
- Production counts with error records on the same line.
- Sensor data with device metadata stored in another table.
- Measurement tables sharing `time`, `device_id`, `site`, or another business key.

### 4.1. Supported JOIN Types

| Type | Retained Rows | When to Use |
|---|---|---|
| `INNER JOIN` | Only rows with matching pairs on both sides | Analyze only timestamps that have both metric and event |
| `LEFT JOIN` / `LEFT OUTER JOIN` | All left rows; right columns are NULL when unmatched | Keep all metrics and attach events if present |
| `RIGHT JOIN` / `RIGHT OUTER JOIN` | All right rows; left columns are NULL when unmatched | Keep all events and attach metrics if present |
| `FULL JOIN` / `FULL OUTER JOIN` | All rows from both sides; unmatched side has NULLs | Reconcile two independent sources and find data present on one side only |

Example using production table `prod_line` and `errors` table:

~~~sql
SELECT
    prod_line.time,
    prod_line.station,
    prod_line.produced,
    errors.level,
    errors.message
FROM prod_line
LEFT JOIN errors
    ON prod_line.time = errors.time
   AND prod_line.station = errors.station
ORDER BY prod_line.time;
~~~

LEFT JOIN retains every production point, even when no error occurred at that timestamp. When no matching row exists in `errors`, `level` and `message` return NULL.

### 4.2. The ON Condition: Equality Matching

InfluxDB 3 JOIN documentation describes `ON` using the equality operator `=` to match columns from both sides. Multiple conditions can be combined with `AND`, e.g.:

~~~sql
ON metrics.time = events.time
AND metrics.device_id = events.device_id
AND metrics.site = events.site
~~~

Never JOIN solely on `time` if multiple devices write at the same timestamp. Joining on time alone can cross-match one device's metric with another device's event.

**Timestamp JOIN performs exact matching.** If a metric is written at `10:00:00.000` and an event at `10:00:00.200`, timestamp equality will not match. JOIN does not automatically find the nearest event or match within ± a few seconds.

When sources have different sampling intervals:

1. Determine the business resolution, e.g., one minute.
2. Use `date_bin()` or an appropriate aggregate to align both sources to the same time buckets.
3. Reduce each side to at most one row per bucket/device key if you want to avoid row multiplication.
4. JOIN on bucket timestamp and device identifier.

### 4.3. Example JOINing Metrics with Events on Exact Time

Suppose:

- `sensor_metrics` has `time`, `device_id`, `temperature_c`.
- `sensor_events` has `time`, `device_id`, `severity`, `event_type`.

The following query retains all metrics and attaches events with the same device and exact timestamp:

~~~sql
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity,
    e.event_type
FROM sensor_metrics AS m
LEFT JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
WHERE m.time >= now() - INTERVAL '1 hour'
ORDER BY m.time, m.device_id;
~~~

If you only want measurements with matching events, change `LEFT JOIN` to `INNER JOIN`. If you want to keep all events, swap left/right sides or use `RIGHT JOIN`.

### 4.4. JOIN After Aligning by Time Bucket

If metrics are written every second while event timestamps do not align exactly, bucket data into minutes before joining:

~~~sql
WITH metric_1m AS (
    SELECT
        date_bin(
            INTERVAL '1 minute',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS bucket_time,
        device_id,
        avg(temperature_c) AS avg_temperature_c
    FROM sensor_metrics
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, device_id
),
event_1m AS (
    SELECT
        date_bin(
            INTERVAL '1 minute',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS bucket_time,
        device_id,
        count(*) AS event_count
    FROM sensor_events
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, device_id
)
SELECT
    m.bucket_time,
    m.device_id,
    m.avg_temperature_c,
    COALESCE(e.event_count, 0) AS event_count
FROM metric_1m AS m
LEFT JOIN event_1m AS e
    ON m.bucket_time = e.bucket_time
   AND m.device_id = e.device_id
ORDER BY m.bucket_time, m.device_id;
~~~

Both CTEs filter to the same time span and collapse to one row per minute/device before joining. `COALESCE(..., 0)` is appropriate here because `event_count` means number of events; do not use this pattern to turn missing measured fields into 0.

`date_bin()` produces aligned time buckets with a shared origin. This is business-bucket matching, not a nearest-neighbor join. If a device has multiple events in the same minute, the CTE collapses them into `event_count`; if individual events must be preserved, handle the one-to-many relationship deliberately.

## 5. Common JOIN Mistakes

### 5.1. Missing Device-Identifying Key

Joining solely on `time` can cross-join data across different devices sharing a timestamp. Add `device_id`, `site`, `station`, or other needed keys to `ON`.

### 5.2. Non-Unique Keys Multiplying Row Counts

Suppose the left side has two metrics with the same `time/device_id`, and the right side has three events with the same `time/device_id`. Joining on those two columns produces up to six rows for that key. This is valid SQL many-to-many behavior, yet it can inflate sums, counts, or charts.

Before joining:

- Check row counts per key.
- Aggregate or deduplicate each side if the goal is one row per key.
- If a single event is needed, define a selection rule (e.g., highest severity or latest event) before joining.
- Never apply `DISTINCT` after JOIN to mask an improper join key.

### 5.3. Duplicate Column Names

If both tables share `time`, `device_id`, or `site`, unqualified references can cause ambiguous column errors. Use table aliases and fully qualified columns:

~~~sql
SELECT
    m.time AS metric_time,
    e.time AS event_time,
    m.device_id,
    m.temperature_c,
    e.severity
FROM sensor_metrics AS m
FULL OUTER JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id;
~~~

Give clear aliases to both time columns to distinguish them in output. With FULL OUTER JOIN, one side may be NULL; if a single unified timestamp is needed in the output, you can use `COALESCE(m.time, e.time) AS time`.

### 5.4. NULL Does Not Equal NULL

In SQL, `NULL = NULL` does not evaluate to TRUE. If join keys contain NULLs, those rows will not match under standard equality. Design join keys around populated identifier columns; if business logic must match missing keys, define an explicit rule and test thoroughly.

### 5.5. Joining Incompatible Time Resolutions

Never join 1-second timestamps directly with 1-minute timestamps expecting the server to align them automatically. To correlate by minute, bucket both sides and join on the shared bucket key; if nearest-in-time matching is required, design an appropriate handling mechanism beyond documented equality JOINs.

## 6. UNION and UNION ALL in InfluxDB 3 SQL

UNION combines the results of two or more SELECTs into one result set. Each SELECT can read a different table/measurement, provided output schemas are compatible.

### 6.1. Schema Compatibility Rules

Each SELECT branch must have:

- The same number of columns.
- Columns in the same order.
- Identical or compatible data types.

Output column names are taken from the first SELECT in the UNION expression. Use consistent aliases so consumers do not have to guess which source a column came from.

### 6.2. UNION Deduplicates Rows, UNION ALL Keeps Everything

| Syntax | Duplicates | When to Use |
|---|---|---|
| `UNION` | Removes completely duplicate rows in the output | When you want unique rows across all projected columns |
| `UNION ALL` | Keeps all rows, including identical ones | When merging raw data, events, or measurements without losing records |

`UNION` compares the full projected row; it does not deduplicate solely by `device_id + time` if your projection includes a `metric` or `source` column. To deduplicate by a business key, write explicit GROUP BY/window/selector logic.

For telemetry, `UNION ALL` is usually the safer choice when every row represents a meaningful observation. Use `UNION` only when removing exact duplicate rows is a genuine business requirement.

### 6.3. Normalizing Two Measurements with Different Schemas

Suppose:

- `temperature_readings`: `time`, `device_id`, `temperature_c`.
- `pressure_readings`: `time`, `device_id`, `pressure_kpa`.

The two tables lack identical field keys, yet can be projected into one common schema:

~~~sql
SELECT
    'temperature' AS metric,
    time,
    device_id,
    CAST(temperature_c AS DOUBLE) AS value
FROM temperature_readings
WHERE time >= now() - INTERVAL '1 hour'

UNION ALL

SELECT
    'pressure' AS metric,
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value
FROM pressure_readings
WHERE time >= now() - INTERVAL '1 hour'

ORDER BY time, device_id, metric;
~~~

Both branches return four columns in the order `metric`, `time`, `device_id`, `value`. The `metric` column identifies the source/meaning of the value; `CAST` aligns both numeric types to `DOUBLE`. `UNION ALL` keeps all readings.

Do not merge temperature and pressure into a single `value` column unless downstream consumers can distinguish units. A `metric` or `unit` column is critical metadata to avoid misreading 28.6°C as 28.6 kPa.

### 6.4. UNION of Two Queries on the Same Schema

UNION is also useful when splitting queries on the same measurement into groups, such as critical and warning alert records:

~~~sql
SELECT
    time,
    device_id,
    severity,
    event_type
FROM sensor_events
WHERE severity = 'critical'
  AND time >= now() - INTERVAL '24 hours'

UNION ALL

SELECT
    time,
    device_id,
    severity,
    event_type
FROM sensor_events
WHERE severity = 'warning'
  AND time >= now() - INTERVAL '24 hours'

ORDER BY time DESC;
~~~

If the two filters are mutually exclusive, UNION and UNION ALL return the same rows. However, UNION ALL expresses intent clearly and avoids unnecessary deduplication overhead.

### 6.5. Handling Schema Mismatches

If one branch returns INTEGER while the other returns DOUBLE, cast to a common type. If one branch lacks a corresponding column, supply a typed placeholder:

~~~sql
SELECT
    time,
    device_id,
    temperature_c AS value,
    'temperature' AS metric
FROM temperature_readings

UNION ALL

SELECT
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value,
    'pressure' AS metric
FROM pressure_readings;
~~~

When a column is absent in one source, you can use `CAST(NULL AS DOUBLE) AS value` or an explicitly typed NULL. Do not rely on implicit type coercion across branches with differing data types.

## 7. Choosing JOIN vs. UNION in Real Problems

| Problem | Suitable Approach | Reason |
|---|---|---|
| Attach event severity to metric with same device/timestamp | JOIN | Need to add event columns onto metric row |
| Retain all metrics even without events | LEFT JOIN | Preserve the metrics side |
| Find events without matching metrics | RIGHT JOIN or swap sides with LEFT JOIN | Preserve the events side |
| Reconcile all rows from two sources | FULL OUTER JOIN | Keep both sides and spot unmatched rows |
| Combine temperature and pressure into one readings list | UNION ALL | Two reading types become rows sharing a schema |
| Merge alerts from two source systems | UNION ALL | Stack event rows into a standardized schema |
| Remove exact duplicate rows after merging | UNION | Deduplicate across full projection |
| Put two measured fields into two columns at same timestamp | JOIN or appropriate aggregate/pivot logic | Need key-based column alignment, not row stacking |

A helpful question before writing SQL: **does the output need more columns per record, or more records in a list?** The answer usually dictates JOIN vs. UNION.

## 8. Product Scope and Limits

### 8.1. What Current SQL Documentation Confirms

Current per-product InfluxDB 3 SQL reference pages document JOIN and UNION:

| Product Docs | Listed JOIN Types | UNION / UNION ALL |
|---|---|---|
| Core | INNER, LEFT, RIGHT, FULL | Yes |
| Enterprise | INNER, LEFT, RIGHT, FULL | Yes |
| Cloud | INNER, LEFT, RIGHT, FULL | Yes |
| Cloud Serverless | INNER, LEFT, RIGHT, FULL | Yes |
| Cloud Dedicated | INNER, LEFT, RIGHT, FULL | Yes |
| Clustered | INNER, LEFT, RIGHT, FULL | Yes |

This reflects current SQL reference scope. API surfaces, authentication, deployment models, and query limits still vary across products. A query running on Core does not automatically imply identical operational limits or APIs on Cloud Serverless, Cloud Dedicated, or Clustered.

### 8.2. Core-Specific Query Limits

Current InfluxDB 3 Core documentation specifies a query time-range limit of roughly **72 hours**, applying to both recent and historical data. This limit is a documented characteristic of Core; do not extrapolate it to Enterprise or every Cloud product.

When joining two tables in Core:

- Keep the time range of both branches within product limits.
- Push time filters into each source CTE/SELECT before joining.
- If longer historical analysis is required, evaluate the appropriate product/edition or slice queries into supported windows.

### 8.3. No Universal Minimum Version Stated on Syntax Pages

Current JOIN/UNION pages document syntax and capabilities per product without publishing a single unified version floor across all products. Therefore:

1. Identify the exact product running: Core, Enterprise, Cloud, Serverless, Dedicated, or Clustered.
2. Record the server release/version from instance admin info/logs.
3. Read the documentation matching that exact product—do not mix Cloud Serverless docs with Core.
4. Check release notes if you need to know when a feature was added or modified.
5. Run small feature probes for JOIN and UNION on staging or a test database.
6. Only promote queries to production applications after verification succeeds.

CLI version and server version are two separate things; never treat client `influxdb3 --version` alone as proof of the server's feature set.

## 9. How to Verify JOIN and UNION on Your Instance

### 9.1. Inspect Tables and Columns First

In InfluxDB 3 SQL:

~~~sql
SHOW TABLES;
~~~

~~~sql
SHOW COLUMNS IN sensor_metrics;
~~~

Verify column names, data types, and table names before writing JOINs. Confirm specifically that time, device tags, and measured fields exist on both sides.

### 9.2. JOIN Feature Probe

Run a small query with an explicit time range:

~~~sql
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity
FROM sensor_metrics AS m
LEFT JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
WHERE m.time >= now() - INTERVAL '5 minutes'
LIMIT 20;
~~~

If an error occurs:

- Verify the query language is SQL, not InfluxQL.
- Verify the product/release supports SQL JOIN.
- Check exact table/column names and casing.
- Qualify duplicate column names using aliases.
- Check that ON uses equality and compared columns have compatible types.
- Check time range against product limits.

### 9.3. UNION ALL Feature Probe

~~~sql
SELECT
    time,
    device_id,
    CAST(temperature_c AS DOUBLE) AS value,
    'temperature' AS metric
FROM temperature_readings
WHERE time >= now() - INTERVAL '5 minutes'

UNION ALL

SELECT
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value,
    'pressure' AS metric
FROM pressure_readings
WHERE time >= now() - INTERVAL '5 minutes'
LIMIT 20;
~~~

If a schema error occurs:

- Count columns in each branch.
- Compare column order.
- Compare data types; cast to a common type.
- Use consistent aliases.
- Verify each branch emits compatible timestamp and identifier types.

### 9.4. Test Boundary Cases

A query running without error does not prove its results are right. Create or select a small dataset covering these scenarios:

- A metric with an exact matching event.
- A metric without an event.
- An event without a metric.
- Two events sharing the same device/time.
- Two devices sharing the same timestamp.
- Two sources with timestamps offset by a few milliseconds.
- Two UNION branches containing an exact duplicate row.
- Two UNION branches with different numeric field types.

Inspect row counts, NULLs, duplicates, and output columns to confirm semantics.

## 10. Optimizing JOIN and UNION

### 10.1. Filter Each Side Before JOIN

Push time ranges and tag filters into each branch prior to joining. Avoid reading full history when only one hour is needed:

~~~sql
WITH recent_metrics AS (
    SELECT time, device_id, temperature_c
    FROM sensor_metrics
    WHERE time >= now() - INTERVAL '1 hour'
      AND site = 'hcm'
),
recent_events AS (
    SELECT time, device_id, severity, event_type
    FROM sensor_events
    WHERE time >= now() - INTERVAL '1 hour'
      AND site = 'hcm'
)
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity,
    e.event_type
FROM recent_metrics AS m
LEFT JOIN recent_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
ORDER BY m.time;
~~~

### 10.2. Select Only Needed Columns

Avoid `SELECT *` when two tables share many column names or have large payloads. List needed columns, add aliases, and do not pull unneeded fields.

### 10.3. Control Row Counts Before JOIN

If both sides have multiple rows per key, output can grow as the product of matching rows. Aggregate/deduplicate before joining when business logic expects one row per key. Do not aggregate carelessly if individual events must be preserved.

### 10.4. Prefer UNION ALL When Deduplication Is Unneeded

`UNION` must remove duplicates from the result; that step can consume extra resources. If every reading/event is meaningful and should be preserved, use `UNION ALL`.

### 10.5. Put ORDER BY on the Final Result

UNION does not guarantee row ordering across branches. If consumers expect chronological order, place `ORDER BY` at the end of the UNION expression. For JOINs as well, specify ordering explicitly when outputs feed reports or APIs.

## 11. Comprehensive Practice Exercises

### Exercise 1 — Retain All Metrics

Requirement: display all device temperatures, even when no event occurred.

**Answer:** Use `LEFT JOIN` with metrics on the left; match on both time and device_id. Rows without events remain, with NULL event columns.

### Exercise 2 — Keep Only Measurements with Alerts

Requirement: view only metrics that have a corresponding event.

**Answer:** Use `INNER JOIN`; ensure join keys include both time and device_id. If events and metrics do not share exact timestamps, align via time buckets first.

### Exercise 3 — Reconcile Events Missing Metrics

Requirement: keep all events to find devices emitting alerts without a metric at the same timestamp.

**Answer:** Use `RIGHT JOIN` with metrics on the left and events on the right, or swap sides with `LEFT JOIN`. Filter where metric columns are NULL to locate unmatched events.

### Exercise 4 — Merge Two Sensor Types

Requirement: produce one readings list with columns metric, time, device_id, and value.

**Answer:** Align both SELECTs to the same column count, order, and types; use `UNION ALL` to retain every measurement. Add a metric label to distinguish units/meanings.

### Exercise 5 — Does UNION Drop Data?

Requirement: two sources contain an identical time/device/value row; both must be kept for auditing.

**Answer:** Use `UNION ALL`. Using `UNION` can drop exact duplicates. You can also add a source label to distinguish origins, yet still choose UNION ALL when preserving every record.

### Exercise 6 — Why Does JOIN Return More Rows Than Expected?

Requirement: one metric joins against three events with the same device/time, yielding three rows.

**Answer:** This is a one-to-many relationship: one key on the metrics side matches three rows on the events side. If one row is desired, aggregate or select a representative event before joining.

### Exercise 7 — Why Don't Nearby Timestamps Join?

Requirement: metric at 10:00:00.000 and event at 10:00:00.200, yet INNER JOIN on time returns no rows.

**Answer:** Equality matches exact timestamps. Align both sources into a shared bucket or handle time tolerance in an appropriate layer; JOIN does not automatically match nearest timestamps.

### Exercise 8 — Can InfluxQL Run JOIN?

Requirement: translate a SQL JOIN verbatim to InfluxQL.

**Answer:** No. InfluxQL does not support JOIN. Use SQL on InfluxDB 3 or move combination logic to the application or another processing pipeline.

## 12. Pre-Release Query Checklist

- [ ] Verified exact product and server version.
- [ ] Running SQL, not confusing with InfluxQL or Flux.
- [ ] Chosen JOIN type matches row-retention needs.
- [ ] ON condition includes required device/site keys and timestamps.
- [ ] Clear whether timestamps match exactly or are aligned via time buckets.
- [ ] Checked for non-unique keys and row-multiplication risk.
- [ ] Duplicate column names qualified with aliases.
- [ ] Defined how NULLs from unmatched sides are handled.
- [ ] UNION branches have identical column counts, order, and compatible types.
- [ ] Chosen UNION vs. UNION ALL per duplicate requirements.
- [ ] Added metric/source labels when merging fields of differing meaning or units.
- [ ] Each branch has appropriate time ranges and filters.
- [ ] Checked product limits, including Core's query time-range limit if applicable.
- [ ] Tested with matched, unmatched, duplicate, and offset-timestamp data.

## 13. Official Reference Documentation

1. [InfluxDB 3 Core — JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/).
2. [InfluxDB 3 Core — UNION clause](https://docs.influxdata.com/influxdb3/core/reference/sql/union/).
3. [InfluxDB 3 Enterprise — JOIN clause](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/join/).
4. [InfluxDB 3 Enterprise — UNION clause](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/union/).
5. [InfluxDB 3 Cloud — JOIN clause](https://docs.influxdata.com/influxdb3/cloud/reference/sql/join/).
6. [InfluxDB 3 Cloud — UNION clause](https://docs.influxdata.com/influxdb3/cloud/reference/sql/union/).
7. [InfluxDB Cloud Serverless — JOIN clause](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/sql/join/).
8. [InfluxDB Cloud Serverless — UNION clause](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/sql/union/).
9. [InfluxDB Cloud Dedicated — SQL reference](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/).
10. [InfluxDB Cloud Dedicated — JOIN clause](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/join/).
11. [InfluxDB Cloud Dedicated — UNION clause](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/union/).
12. [InfluxDB Clustered — SQL reference](https://docs.influxdata.com/influxdb3/clustered/reference/sql/).
13. [InfluxDB Clustered — JOIN clause](https://docs.influxdata.com/influxdb3/clustered/reference/sql/join/).
14. [InfluxDB Clustered — UNION clause](https://docs.influxdata.com/influxdb3/clustered/reference/sql/union/).
15. [Which InfluxDB 3 should I use? — product and query language support](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
16. [InfluxDB 3 Core — query data and 72-hour time range limitation](https://docs.influxdata.com/influxdb3/core/get-started/query/).
17. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/).
18. [InfluxDB 3 Enterprise — query data, SQL vs InfluxQL](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/).
19. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
20. [Flux join and InfluxQL comparison](https://docs.influxdata.com/influxdb/v1/flux/flux-vs-influxql/).

**Key takeaway:** JOIN adds columns by matching rows on keys; UNION adds rows by aligning SELECTs to a common schema. In InfluxDB 3, both belong to SQL and are documented across v3 products; InfluxQL has no JOIN and is not the place for SQL UNION syntax. Always verify product/version, join keys, timestamps, nulls, duplicates, and column types before promoting queries to production.
