# Filtering Tags, Fields, and Bounded Time Ranges

> **Chapter:** SQL Basics (3.x). **Scope:** Writing WHERE conditions in InfluxDB 3 SQL to filter data by identifying tags, measured fields, and bounded time ranges. This lesson focuses on identifying columns, combining conditions, selecting proper timestamps, limiting returned data volume, and passing parameters safely. Examples use InfluxDB 3 Core; check documentation for your deployed edition if using Enterprise or Cloud services.

## 1. Why Must You Filter by Tag, Field, and Time?

A sensor system can record millions of data points per day. A dashboard might only need the temperature of one area, from one device, over the last hour. If you query the entire table and filter in the application, the server has to read and transfer large amounts of unnecessary data, and the application wastes memory and processing time.

In InfluxDB 3, SQL treats a measurement as a **table**. Columns of the table represent:

- **Time:** timestamp when the point was recorded, usually named time.
- **Tag:** string metadata used to identify or categorize the data source, e.g., site, room, device.
- **Field:** measured value or status, e.g., temperature_c, humidity_pct, is_open.

A bounded query typically combines all three condition types:

```sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND site = 'hcm'
    AND device = 'ahu-01'
    AND temperature_c >= 30.0
ORDER BY time DESC
LIMIT 100
```

Read the query in order:

1. FROM selects the hvac_metrics table.
2. WHERE keeps only data from the past hour, at site hcm, from device ahu-01, with temperature 30 °C or higher.
3. SELECT returns only the needed columns.
4. ORDER BY puts the newest points first.
5. LIMIT caps the number of rows returned for the dashboard or inspection step.

**The three conditions in WHERE have distinct meanings:** tags answer where the data comes from/which entity it belongs to; fields answer whether the measured value meets a threshold; time bounds the period to analyze. LIMIT only caps the number of output rows and does not replace a time filter.

### Learning Objectives

After this lesson, you can:

- Identify tags, fields, and time in an InfluxDB 3 SQL schema.
- Use SHOW COLUMNS to inspect column types before writing conditions.
- Filter tags using string values, and filter fields using appropriate data types.
- Combine multiple conditions with AND, OR, and parentheses.
- Use absolute or relative time ranges, preferring half-open intervals [start, end).
- Avoid unbounded queries and understand InfluxDB 3 Core's query limit.
- Use query parameters to pass tags, field values, and timestamps safely from applications.

## 2. Identifying Tags, Fields, and Time in InfluxDB 3

### 2.1. The Data Model Exposed as SQL Columns

InfluxDB 3 organizes data as database → table → columns. A table corresponds to a measurement in InfluxDB 1.x/2.x; table columns represent time, tags, and fields. In InfluxDB 3 Core:

| Column Type | Role | Common Data Types | Example |
|---|---|---|---|
| Time | Point timestamp | Timestamp with nanosecond precision | time |
| Tag | String identifier/metadata | Dictionary string | site, room, device |
| Numeric field | Numeric measured value | Int64, UInt64, Float64 | temperature_c, rpm, energy_wh |
| Boolean field | True/false state | Boolean | door_open |
| String field | Text value | Utf8/string | status, message |

Tags and fields both appear as columns in SQL, so both can be referenced in SELECT and WHERE. The difference lies in their role in the data model and storage representation. Not every string column is a tag: fields can also hold string values.

In InfluxDB 3 Core, tag columns belong to the table schema and tag definitions are immutable after the table is created. Design tags for stable identifiers such as sensor_id, building_id, site; place measured values and business statuses into fields.

### 2.2. Inspecting Tables and Columns Before Querying

List tables in a database:

```sql
SHOW TABLES
```

Inspect a table's schema:

```sql
SHOW COLUMNS FROM hvac_metrics
```

The output might report:

| column_name | data_type | Expected Role |
|---|---|---|
| time | Timestamp(Nanosecond, None) | Time |
| site | Dictionary(Int32, Utf8) | Tag |
| device | Dictionary(Int32, Utf8) | Tag |
| temperature_c | Float64 | Field |
| humidity_pct | Float64 | Field |
| door_open | Boolean | Field |
| status | Utf8 | String field |

This is an illustrative schema; actual column names and types depend on written data. A common pattern is that tags are displayed as dictionary strings while string fields have UTF-8 type. Rely on the actual schema rather than inferring tag vs. field purely from column names.

You can query metadata via information_schema.columns:

```sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'hvac_metrics'
ORDER BY column_name
```

This command is useful for automated schema checks or verifying that a column was created with the expected data type.

### 2.3. Choosing the Right Literal Type

In SQL:

- Use single quotes for string values: site = 'hcm'.
- Use unquoted numbers for numeric fields: temperature_c >= 30.0.
- Use TRUE/FALSE for boolean fields: door_open = TRUE.
- Use timestamp literals or time expressions for the time column.
- Use double quotes for column names with spaces, special characters, or case sensitivity: "level description".

Example:

```sql
SELECT time, "level description", location, water_level
FROM h2o_feet
WHERE
    time >= now() - INTERVAL '30 minutes'
    AND location = 'santa_monica'
    AND water_level >= 9.78
    AND "level description" = 'below 3 feet'
```

Do not use double quotes for string values. location = "santa_monica" may be interpreted by SQL as an identifier reference rather than a literal; write location = 'santa_monica'.

## 3. Filtering by Tag

### 3.1. Tags Typically Select the Source or Device Scope

Suppose an hvac_metrics table has tags:

- site: deployment location.
- building: building name.
- floor: floor level.
- device: device ID.
- sensor_id: sensor ID.

Filter a single site:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE site = 'hcm'
```

Filter a specific device in a building:

```sql
SELECT time, building, floor, device, temperature_c
FROM hvac_metrics
WHERE
    building = 'tower-a'
    AND floor = '08'
    AND device = 'ahu-01'
```

Tags are string metadata; even when a value looks numeric such as floor = '08', compare it with a string literal. Do not drop leading zeros by writing floor = 8.

### 3.2. Filtering Multiple Tag Values

Use OR with parentheses when selecting multiple sites:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND time < now()
    AND (site = 'hcm' OR site = 'danang')
```

For multiple values on the same column, SQL IN improves readability:

```sql
SELECT time, site, device
FROM hvac_metrics
WHERE site IN ('hcm', 'danang', 'cantho')
```

Do not omit parentheses in mixed conditions. AND has higher precedence than OR; site = 'hcm' OR site = 'danang' AND device = 'ahu-01' means something different from (site = 'hcm' OR site = 'danang') AND device = 'ahu-01'.

### 3.3. Filtering Tags by String Pattern

When matching tags by prefix or pattern, InfluxDB 3 SQL supports regular expression operators:

```sql
SELECT time, device, site
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND device ~ '^ahu-'
```

The ~ operator matches a case-sensitive regex; ~* is case-insensitive. Use equality = when you know the exact tag value; use regex only when business logic truly requires pattern matching.

### 3.4. Tags with Missing Values

If a tag column can be missing on some rows, check with IS NULL:

```sql
SELECT time, site, device
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND device IS NULL
```

Do not write device = NULL; standard comparisons against NULL do not return TRUE like string comparisons. Use IS NULL or IS NOT NULL.

## 4. Filtering by Field

### 4.1. Numeric Fields

Numeric fields use numeric comparison operators:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c >= 30.0
```

Another example:

```sql
SELECT time, device, rpm, vibration_mm_s
FROM motor_metrics
WHERE
    time >= now() - INTERVAL '10 minutes'
    AND rpm BETWEEN 1200 AND 1800
    AND vibration_mm_s > 4.5
```

BETWEEN works well for expressing an inclusive numeric range on both ends. For consecutive time intervals, prefer >= and < pairs to avoid boundary overlap between batches.

### 4.2. Boolean Fields

Boolean fields use TRUE or FALSE literals:

```sql
SELECT time, device, door_open
FROM access_events
WHERE
    time >= now() - INTERVAL '24 hours'
    AND door_open = TRUE
```

To find door-closed events:

```sql
SELECT time, device
FROM access_events
WHERE
    time >= now() - INTERVAL '24 hours'
    AND door_open = FALSE
```

### 4.3. String Fields

String fields can be filtered with string comparisons:

```sql
SELECT time, device, status, error_code
FROM service_events
WHERE
    time >= now() - INTERVAL '1 day'
    AND status = 'warning'
    AND error_code = 'E_TEMP_HIGH'
```

status is a string field in this example. It still uses single quotes like a string tag, though its schema role differs from a tag. To distinguish the two, inspect SHOW COLUMNS or metadata rather than looking only at WHERE syntax.

### 4.4. Combining Tags and Fields

This is a common monitoring query pattern:

```sql
SELECT
    time,
    site,
    device,
    temperature_c,
    humidity_pct
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '2 hours'
    AND time < now()
    AND site = 'hcm'
    AND device = 'ahu-01'
    AND temperature_c >= 30.0
    AND humidity_pct >= 75.0
ORDER BY time DESC
LIMIT 500
```

Results contain only points that:

- Fall within the past two hours.
- Come from the selected site and device.
- Satisfy both temperature and humidity thresholds.

To find points meeting either threshold, wrap them in parentheses:

```sql
WHERE
    time >= now() - INTERVAL '2 hours'
    AND time < now()
    AND site = 'hcm'
    AND (temperature_c >= 30.0 OR humidity_pct >= 75.0)
```

InfluxDB 3 SQL supports OR in WHERE. This is a significant difference when porting queries from legacy InfluxQL; do not apply InfluxQL syntax restrictions to SQL.

## 5. Bounding Time Ranges

### 5.1. Using the time Column in WHERE

Timestamps in InfluxDB 3 live in the time column. You can compare it against:

- A timestamp literal.
- An integer Unix timestamp in nanoseconds.
- A time expression, such as now() - INTERVAL '1 hour'.

Relative time range example:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
```

Absolute time range example:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= '2026-12-07T00:00:00Z'
    AND time < '2026-12-08T00:00:00Z'
```

Timestamp strings ending in Z indicate UTC. InfluxDB timestamps are stored in UTC; if application inputs are in local time, explicitly convert them to UTC before building queries or use AT TIME ZONE expressions per the SQL docs. Never append Z to an unconverted local-time value.

### 5.2. Prefer Half-Open Intervals [start, end)

For daily, hourly, or batched queries, use:

```sql
time >= '2026-12-07T10:00:00Z'
AND time < '2026-12-07T11:00:00Z'
```

This is a half-open interval: inclusive of start, exclusive of end. If the next batch uses:

```sql
time >= '2026-12-07T11:00:00Z'
AND time < '2026-12-07T12:00:00Z'
```

then a point at exactly 11:00 belongs only to the second batch. There is no overlap and no missed boundary point.

Using <= end in the first batch and >= start in the next can duplicate boundary points. This is a frequent bug in data exports, reconciliation, or window-based pagination.

### 5.3. Relative Time Ranges

Use now() and INTERVAL when querying windows relative to execution time:

| Requirement | Time Condition |
|---|---|
| Last 15 minutes | time >= now() - INTERVAL '15 minutes' AND time < now() |
| Last 1 hour | time >= now() - INTERVAL '1 hour' AND time < now() |
| Last 7 days | time >= now() - INTERVAL '7 days' AND time < now() |
| One-day slice, from 7 to 6 days ago | time >= now() - INTERVAL '7 days' AND time < now() - INTERVAL '6 days' |

now() returns the current UTC timestamp. In scheduled reports that need a consistent anchor across multiple queries, compute start_time and end_time in the application and pass the same timestamps to all queries.

### 5.4. Never Omit Time Bounds in Production Queries

If WHERE lacks a time condition, InfluxDB 3 Core defaults to querying from Unix epoch (1970-01-01 UTC) to the present. Such queries can:

- Scan far more data than needed.
- Run slowly or consume excessive resources.
- Return results limited/truncated by server configuration or the calling interface.
- Cause unstable dashboard load when users open wide data tables.

InfluxDB 3 Core currently limits query time ranges to approximately 72 hours for both recent and historical data. This is a Core-specific limit; Enterprise offers extended historical analysis capabilities. Check the edition and release documentation you are deploying before designing multi-day historical reports.

If you need to process longer history in Core, split it into non-overlapping time windows—each within the supported limit—and merge results in the application. Batching does not remove the product limit and requires checkpoints to resume if a batch fails.

## 6. Combining Conditions and Handling NULL

### 6.1. AND, OR, and Parentheses

AND requires all conditions to hold; OR requires at least one condition to hold. When mixing them, use parentheses to express the logic:

```sql
SELECT time, site, device, temperature_c, status
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '30 minutes'
    AND time < now()
    AND site = 'hcm'
    AND (
        temperature_c >= 30.0
        OR status = 'critical'
    )
```

This query gets data for site hcm in the last 30 minutes where temperature is high or status is critical. Without parentheses, AND/OR precedence could pull rows outside the intended site or time range.

### 6.2. NULL Is Not Equal to 0 or Empty String

In SQL, a column may lack a value on a row. NULL means missing/unknown value; it is distinct from:

- Number 0: a valid numeric value.
- FALSE: a valid boolean state.
- Empty string: a zero-length string value.

Find rows missing a field:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NULL
```

Keep only rows with values:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL
    AND temperature_c >= 0
```

Do not write temperature_c = NULL; use IS NULL or IS NOT NULL. Comparisons with NULL do not yield TRUE like normal numeric/string comparisons.

### 6.3. Data Type Considerations When Filtering

A field recorded as a numeric type must be compared with numeric values:

```sql
temperature_c >= 30.0
```

If the field is designed as a string, compare with a string literal:

```sql
status = 'warning'
```

Do not coerce strings containing numbers into numbers in every query if the schema is inconsistent. Fix how data is written at the ingest source or use deliberate CAST after verifying the data. Schema-on-write keeps column types clear; writing the same field with incompatible types can cause write errors or produce unexpected schemas.

## 7. Selecting Columns and Limiting Results

### 7.1. Return Only Needed Columns

SELECT * is convenient during schema exploration, but usually unsuitable for production queries. Select only what you need:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND site = 'hcm'
```

Specifying columns keeps results compact, reduces API transfer size, and clarifies the contract between database and application. When using Grafana or time-series tools, include the time column so clients can plot points at the right timestamps.

### 7.2. ORDER BY and LIMIT

For views showing the latest points:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
    AND site = 'hcm'
ORDER BY time DESC
LIMIT 200
```

ORDER BY time DESC puts newest points first; LIMIT 200 caps output at 200 rows. When exporting all data in a range, do not attach a small LIMIT and assume you retrieved everything. Use time-window pagination with checkpoints as designed by your application.

### 7.3. Time Bounds and LIMIT Solve Different Problems

| Mechanism | What Does It Limit? | Does It Replace a Time Bound? |
|---|---|---|
| WHERE time ... | Data scope by time | No replacement needed; this is the time condition |
| WHERE tag/field ... | Points matching dimension/value | No |
| LIMIT n | Maximum rows returned | No |
| ORDER BY | Row order in result | No |

A query SELECT * FROM hvac_metrics LIMIT 100 still expresses no business time scope. It simply returns up to 100 rows according to the engine's execution order; it is not guaranteed to be the 100 most recent points without ORDER BY time DESC.

## 8. Query Parameters: Passing Values Safely from Applications

### 8.1. Why Parameterize?

If an application accepts site, temperature threshold, or timestamps from users, never concatenate user input directly into SQL:

```text
query = "SELECT ... WHERE site = '" + userInput + "'"
```

When input contains quotes or SQL syntax, string concatenation can alter query structure and open up SQL injection.

InfluxDB 3 supports named parameters with `$parameter` syntax. Parameterization lets the server treat input values as data, not SQL code. In InfluxDB 3 SQL, parameters are supported only in WHERE condition expressions.

### 8.2. Parameterized Query

```sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM hvac_metrics
WHERE
    time >= $start_time
    AND time < $end_time
    AND site = $site
    AND temperature_c >= $min_temperature
```

The application passes name/value pairs:

```json
{
  "start_time": "2026-12-07T00:00:00Z",
  "end_time": "2026-12-07T01:00:00Z",
  "site": "hcm",
  "min_temperature": 30.0
}
```

Timestamps are passed as timestamp strings; tags as strings; field thresholds as floats. Parameter types must match the compared column types.

### 8.3. Sending Parameters via HTTP API

InfluxDB 3 Core provides the POST /api/v3/query_sql endpoint. The JSON body includes db, q, and params:

```json
{
  "db": "telemetry",
  "q": "SELECT time, site, device, temperature_c FROM hvac_metrics WHERE time >= $start_time AND time < $end_time AND site = $site AND temperature_c >= $min_temperature",
  "params": {
    "start_time": "2026-12-07T00:00:00Z",
    "end_time": "2026-12-07T01:00:00Z",
    "site": "hcm",
    "min_temperature": 30.0
  }
}
```

Requests require authentication per server configuration, typically a Bearer token. Never put tokens into query text, log files, or committed examples. When using a client library, prefer its parameterized query API instead of hand-building JSON or concatenating strings.

### 8.4. What Cannot Be Parameterized

Parameters cannot substitute table names, column names, or SQL syntax:

- Do not use FROM $table to pass a table name.
- Do not use SELECT $column to pass a column name.
- Do not use INTERVAL $hours to pass a duration.
- Do not use parameters in SELECT, GROUP BY, or function arguments such as avg($value).

If an application must select tables or columns dynamically, use an application-tier allowlist to pick approved identifiers while keeping WHERE values parameterized. Never pass arbitrary user-supplied identifiers into a SQL query.

## 9. Lab: Filtering Tags, Fields, and Time on Sensor Data

**Prerequisites:** An InfluxDB 3 Core instance and a lab database containing the home table from InfluxData's sample sensor dataset. This table has tag room and fields such as temp, hum, co. If using your own table, substitute column names based on SHOW COLUMNS output.

### 9.1. Explore the Schema

```sql
SHOW TABLES
```

```sql
SHOW COLUMNS FROM home
```

Identify:

- time: timestamp.
- room: string tag, e.g., Kitchen.
- temp: temperature field.
- hum: humidity field.
- co: CO concentration field.

### 9.2. Filter Tag and Time Range

Retrieve Kitchen data in the last hour:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 100
```

Verify only rows with tag room equal to Kitchen and inside the selected time window are returned.

### 9.3. Add a Field Condition

Keep only points with temperature 22 °C or higher:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND room = 'Kitchen'
    AND temp >= 22.0
ORDER BY time DESC
LIMIT 100
```

Replace AND temp >= 22.0 with:

```sql
AND (temp >= 22.0 OR hum >= 40.0)
```

to get points with high temperature or high humidity. Observe the row count difference between AND and OR.

### 9.4. Test Absolute Time Ranges and Two Consecutive Batches

First batch:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= '2022-01-01T08:00:00Z'
    AND time < '2022-01-01T09:00:00Z'
    AND room = 'Kitchen'
```

Second batch:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= '2022-01-01T09:00:00Z'
    AND time < '2022-01-01T10:00:00Z'
    AND room = 'Kitchen'
```

Verify no timestamp belongs to both batches. Even if sample data has no point exactly on the boundary, you can still verify the condition logic on known timestamps or use lab data with controlled timestamps.

### 9.5. Test a Parameterized Query

Query:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= $start_time
    AND time < $end_time
    AND room = $room
    AND temp >= $min_temp
```

Parameters:

```json
{
  "start_time": "2022-01-01T08:00:00Z",
  "end_time": "2022-01-01T09:00:00Z",
  "room": "Kitchen",
  "min_temp": 22.0
}
```

Send via POST /api/v3/query_sql with database, query, and params object. Change room and min_temp in the params object without modifying the SQL structure.

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Tag filter returns no data | Wrong tag value, casing, spaces, or tag key | Check SHOW COLUMNS, sample values, and exact written values |
| Field filter raises type error | Comparing numeric field to string or wrong boolean type | Check schema and use literals of matching type |
| Query returns too many rows | Missing time bound or overly wide time range | Add time >= start AND time < end; batch if needed |
| Query returns no data | Wrong UTC/local time range, overly tight tag filter, or mismatched threshold | Test predicates individually then combine |
| Export files have duplicate boundary timestamps | Batch used <= end in previous step and >= start in next step | Use half-open intervals [start, end) |
| Query reports missing column | Wrong field/tag name or table schema differs from expected | SHOW COLUMNS FROM table |
| NULL comparison does not work | Using = NULL or != NULL | Use IS NULL/IS NOT NULL |
| OR condition returns extra data | Missing parentheses altering logical precedence | Wrap OR conditions in parentheses |
| Query parameter reports missing value | Placeholder lacks matching key/value pair | Pass all parameters with exact names |
| Parameter cannot replace table/column | Parameters are only supported in WHERE expressions | Use an identifier allowlist in application, parameterize values |
| Core rejects long historical span | Query exceeds InfluxDB 3 Core time limit | Batch within limits or pick an edition supporting longer history |

## 11. Practice Exercises

### Exercise 1 — Distinguish Tag and Field

Table machine_metrics has columns time, plant, machine_id, rpm, vibration, running. Classify their expected roles and write a query for machine m-01 with vibration above 5 mm/s over the last 15 minutes.

**Suggested answer:** plant and machine_id are identifying tags; rpm, vibration, running are fields; time is the timestamp.

```sql
SELECT time, plant, machine_id, rpm, vibration
FROM machine_metrics
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND time < now()
    AND machine_id = 'm-01'
    AND vibration > 5.0
```

### Exercise 2 — Fix Time Conditions

Two consecutive batches are written as:

```sql
-- Batch A
WHERE time >= '2022-01-01T08:00:00Z'
  AND time <= '2022-01-01T09:00:00Z'

-- Batch B
WHERE time >= '2022-01-01T09:00:00Z'
  AND time <= '2022-01-01T10:00:00Z'
```

Fix them to avoid duplicating points at the 11:00 boundary.

**Answer:**

```sql
-- Batch A
WHERE time >= '2022-01-01T08:00:00Z'
  AND time < '2022-01-01T09:00:00Z'

-- Batch B
WHERE time >= '2022-01-01T09:00:00Z'
  AND time < '2022-01-01T10:00:00Z'
```

### Exercise 3 — Analyze AND and OR

Could the following query return data from another site?

```sql
WHERE site = 'hcm'
  AND temperature_c >= 30
  OR status = 'critical'
```

**Answer:** It can return rows from other sites if status = 'critical', because AND has higher precedence than OR. If site must always be hcm, rewrite as site = 'hcm' AND (temperature_c >= 30 OR status = 'critical').

### Exercise 4 — Handling NULL

To find points missing humidity, which condition is right: humidity_pct = NULL, humidity_pct = 0, or humidity_pct IS NULL?

**Answer:** humidity_pct IS NULL. 0 is a measured value; NULL indicates a missing value.

### Exercise 5 — Query Parameters

An application lets users choose site, start_time, end_time, and temperature threshold. Which values should be parameterized? Can the table name be parameterized?

**Answer:** Parameterize site, both timestamps, and the temperature threshold in WHERE. Parameters cannot replace table/column names or duration literals; dynamic identifiers must be chosen from an allowlist.

### Exercise 6 — Unbounded Queries

Why is SELECT * FROM hvac_metrics LIMIT 100 insufficient to guarantee a safe dashboard query?

**Answer:** LIMIT only caps the number of rows returned; it does not bound the time span scanned or specify the business data scope. You need a time bound, appropriate tag/field filters, ORDER BY if ordering matters, and LIMIT as an additional result cap.

## 12. Pre-Query Checklist for SQL

- [ ] Verified database, table, and schema using SHOW TABLES/SHOW COLUMNS.
- [ ] Identified which columns are tags, fields, and time; did not classify by name alone.
- [ ] String tags use single-quoted literals; fields use matching-type literals.
- [ ] AND/OR conditions are grouped with parentheses per desired logic.
- [ ] Explicit start and end time bounds are present.
- [ ] Half-open intervals [start, end) are used for consecutive batches.
- [ ] Input timestamps are normalized to UTC.
- [ ] Only needed columns are selected, including time if clients plot time series.
- [ ] LIMIT and ORDER BY are used for their intended purpose, not as substitutes for time bounds.
- [ ] User inputs are parameterized in WHERE.
- [ ] Parameters are not used for table/column names or durations; dynamic identifiers are controlled via allowlists.
- [ ] Query stays within the deployed edition's time limits.

## 13. Key Takeaways and Official References

- In InfluxDB 3, a measurement is a table; time, tags, and fields all appear as SQL columns.
- Tags are typically string metadata identifying sources/entities; fields hold measured values or states and may be numeric, boolean, or string.
- WHERE can combine tag, field, and time predicates with AND/OR; use parentheses when mixing logic.
- Use time >= start AND time < end for half-open intervals, preventing duplicate boundary points when batching.
- Unbounded time queries may scan from epoch to present; large queries can be slow or truncated. InfluxDB 3 Core has an approximate 72-hour query range limit.
- Select only needed columns; LIMIT caps returned rows but does not replace a time predicate.
- Use named parameters in WHERE for tags, field values, and timestamps; do not use parameters for identifiers or durations.

Official documentation:

1. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT/FROM/WHERE, tag/field filters, time boundaries, and unbounded queries.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — field, tag, and time filter conditions and logical operators.
3. [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/) — databases, tables, tag/field column types, time precision, and tag schemas.
4. [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/) — SHOW TABLES, SHOW COLUMNS, and information_schema.columns.
5. [InfluxDB 3 Core — Use parameterized queries with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/) — named parameters, parameter types, time parameters, HTTP API, and parameter placement limits.
6. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — CLI, query time range, and Core's ~72-hour limit.
