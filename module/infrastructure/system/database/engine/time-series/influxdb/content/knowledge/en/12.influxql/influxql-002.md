# SELECT, FROM, WHERE, and Query Time Bounds

> **Chapter:** InfluxQL. **Scope:** writing InfluxQL read queries for time-series data, focusing on the three clauses **SELECT**, **FROM**, **WHERE**, and how to bound time ranges. Examples use InfluxDB OSS 1.x with database **telemetry**, retention policy **autogen**, and measurement **env_sensor**. This lesson helps you read the right fields, choose the right measurement/RP, filter tags and fields, define time windows, and avoid overly broad data scans.

A good InfluxQL query must answer four questions: **which values** to retrieve, **which measurement** holds the data, **which filter conditions** apply, and **what time range** is sufficient. SELECT picks the data or computation; FROM identifies the source; WHERE filters points by tag, field, and timestamp. Together, these three parts query the right data, control the volume of data read, and keep dashboards responsive.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write InfluxQL queries with complete SELECT, FROM, and WHERE clauses.
2. Distinguish field keys, tag keys, measurements, retention policies, and databases in a query.
3. Select a single field, multiple fields, all fields, aggregate functions, or arithmetic expressions in SELECT.
4. Specify measurements and retention policies in FROM, and understand database context from the CLI or HTTP API.
5. Write WHERE conditions for tags, fields, and timestamps; use quotes, operators, and regex correctly.
6. Use relative time with now() and durations, or absolute RFC3339/epoch timestamps.
7. Create non-overlapping time windows using an inclusive lower bound and an exclusive upper bound.
8. Distinguish time filters from LIMIT, SLIMIT, and ORDER BY.
9. Read query results, recognize empty-data queries, and optimize queries for production workloads.

## 2. The Data Model That InfluxQL Queries

In InfluxDB 1.x, a point is written to a **measurement**, belonging to a **retention policy**, inside a **database**. A point has a timestamp, a tag set, and a field set.

Example sensor data:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1796601600000000000
env_sensor,site=hcm,device_id=s-02 temperature_c=31.1,humidity_pct=61.0,battery_pct=87i 1796601610000000000
env_sensor,site=hn,device_id=s-03 temperature_c=27.8,humidity_pct=58.4,battery_pct=91i 1796601620000000000
```

| Component | Example | Role when querying |
|---|---|---|
| Database | telemetry | Data namespace; selected via USE telemetry or the HTTP API's db parameter |
| Retention policy | autogen | Governs how long data is retained; can be specified in FROM |
| Measurement | env_sensor | Groups points of the same kind |
| Tag keys | site, device_id | String labels, commonly used for filtering and grouping |
| Field keys | temperature_c, humidity_pct, battery_pct | Measured values, selected or computed in SELECT |
| Timestamp | Epoch nanoseconds at end of line | Time axis used in WHERE time and results |

In the example, site and device_id are tags; temperature_c, humidity_pct, and battery_pct are fields. temperature_c is a float, and battery_pct is an integer. Queries must use the exact names and data types: site = 'hcm' is a string tag condition; temperature_c > 30 is a numeric field condition.

## 3. InfluxQL Query Skeleton

A basic read query:

```sql
SELECT <field-or-expression>
FROM <measurement>
WHERE <condition>
```

Example:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

Meaning:

- SELECT temperature_c: returns the temperature field values.
- FROM autogen.env_sensor: reads measurement env_sensor in retention policy autogen.
- WHERE time > now() - 1h: retrieves only points with timestamps within the last hour.

In native InfluxQL 1.x, the database context is typically selected outside the query statement:

- CLI: run USE telemetry, then run the InfluxQL statement.
- HTTP API: pass db=telemetry alongside the q parameter to /query.
- If you need to qualify the source explicitly, InfluxQL supports measurement paths qualified by database, retention policy, and measurement; in the HTTP example where the database is already selected via db, FROM autogen.env_sensor is sufficient.

Do not confuse FROM with an InfluxDB 2.x bucket name. In InfluxDB 1.x, the storage hierarchy is database/retention policy/measurement.

## 4. SELECT: Choosing Fields and Expressions to Read

### 4.1 Selecting a Single Field

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 30m
```

The result includes the timestamp and temperature_c value of each matching point. Field names are placed in double quotes to indicate identifiers. Keeping consistent quoting helps when names contain special characters or match keywords.

### 4.2 Selecting Multiple Fields

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "autogen"."env_sensor"
WHERE time > now() - 15m
  AND "site" = 'hcm'
```

Each field becomes a column in the result. Explicitly selecting fields ensures dashboards only fetch what they need, shrinks response payloads, and makes the schema in use clear to readers.

### 4.3 Selecting All Fields with a Wildcard

```sql
SELECT *
FROM "autogen"."env_sensor"
WHERE time > now() - 5m
```

SELECT * retrieves all field keys in the measurement. This is convenient for exploring data in a lab. In production applications, select specific fields because the schema may grow over time and responses may become larger than expected. A wildcard does not mean omitting the time condition; you should still bound the query window.

### 4.4 Using Aggregate Functions in SELECT

InfluxQL supports aggregate functions such as mean(), min(), max(), sum(), count(), and last(). Example computing the average temperature over all points in one hour:

```sql
SELECT mean("temperature_c") AS "mean_temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

AS assigns an alias to the output column. mean() returns a single aggregated value for the selected dataset; if you need multiple time windows, you can combine it with GROUP BY time(...). Windowed grouping is the next step after selecting the right source and time range.

Example retrieving the latest value per series:

```sql
SELECT last("temperature_c")
FROM "autogen"."env_sensor"
WHERE time > now() - 24h
```

last() picks the field value with the most recent timestamp within the query range. If a device sent no data in 24 hours, it yields no result; do not interpret an empty result as a temperature of 0.

### 4.5 Arithmetic Expressions

You can perform calculations on fields inside SELECT:

```sql
SELECT ("temperature_c" * 1.8) + 32 AS "temperature_f"
FROM "autogen"."env_sensor"
WHERE time > now() - 10m
```

This example converts Celsius to Fahrenheit. The expression is evaluated only on matching points; the alias makes the column name reflect the meaning of the result. When an expression uses fields with incompatible types or missing values, the query may error or produce unexpected output; verify field types and actual data.

### 4.6 SELECT Does Not Turn Tags into Fields

Tags and fields serve different roles. Fields are measured values commonly passed into arithmetic operations or aggregate functions. Tags are string labels used for identification, filtering, or grouping. Example:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
```

Here site is only a tag filter condition, not a temperature field. If you need analysis broken down by tag, put the tag in GROUP BY in the appropriate query section. Do not convert a high-cardinality tag into a field just to make a query run; keep the schema aligned with ingestion goals.

## 5. FROM: Specifying Measurements and Retention Policies

### 5.1 Selecting a Measurement

```sql
SELECT *
FROM "env_sensor"
WHERE time > now() - 10m
```

FROM specifies the source measurement. Measurement names can be placed in double quotes; this is safe when names contain special characters or match keywords.

A measurement is not a database. If you use the HTTP API and send db=telemetry, then FROM env_sensor selects the measurement inside that database (using the default RP or the specified context).

### 5.2 Specifying a Retention Policy

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

The syntax autogen.env_sensor explicitly specifies retention policy autogen and measurement env_sensor. If you omit the retention policy, InfluxDB uses the database's default RP. Specifying the RP is useful when the same measurement is stored across multiple RPs, such as raw data and aggregated data.

### 5.3 Database Context in CLI and HTTP

In the CLI:

```sql
USE telemetry
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

In the native 1.x HTTP API, select the database with a query parameter:

```bash
curl --get "http://localhost:8086/query" --user "$INFLUX_READ_USER" --data-urlencode "db=telemetry" --data-urlencode 'q=SELECT "temperature_c" FROM "autogen"."env_sensor" WHERE time > now() - 1h'
```

Both methods supply the telemetry database context. The InfluxQL statement in the q parameter still uses SELECT, FROM, and WHERE; do not put db=... inside the SQL syntax itself.

### 5.4 Missing Source or Wrong RP

If a query returns a measurement/RP/database not found error, check in order:

1. Is the database context selected correctly (USE or db)?
2. Is the measurement name spelled with the exact casing?
3. Does the retention policy exist; if omitted, does the database have a default RP?
4. Does the measurement have points within the time range?
5. Does the name require quoting because it contains spaces, hyphens, or special characters?

A valid query with no matching points can return an empty result; that is different from a database or syntax error.

## 6. WHERE: Filtering Points by Tag, Field, and Time

WHERE restricts the set of points read. You can combine conditions on tags, fields, and time.

### 6.1 Filtering Tags by String Value

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time > now() - 1h
```

Tag values are strings and therefore enclosed in single quotes. Identifiers such as tag keys are enclosed in double quotes. Common tag conditions:

| Operator | Example | Meaning |
|---|---|---|
| = | "site" = 'hcm' | Equal |
| != or <> | "site" != 'hn' | Not equal |
| =~ | "device_id" =~ /^s-0/ | Matches regex |
| !~ | "device_id" !~ /^test/ | Does not match regex |

Regex patterns are written between /.../ slashes; anchor start/end (^, $) when matching specific prefixes/suffixes. Regex is suitable when filtering multiple tag values matching a pattern, but overly broad expressions can make a query more expensive than a clear equality condition.

Example selecting devices whose IDs start with s-0:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "device_id" =~ /^s-0/
  AND time > now() - 30m
```

### 6.2 Filtering Fields by Value

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" >= 30
  AND "site" = 'hcm'
  AND time > now() - 1h
```

temperature_c is a numeric field, so it is compared to the number 30 without quotes. Fields can be filtered with comparison operators =, !=, <>, >, >=, <, <=.

For string fields, use a single-quoted string literal, such as state = 'running'. For booleans, use true or false. Do not compare a string field to a number or a numeric field to a string without appropriate type conversion.

Field filtering and tag filtering have different implications: tags are metadata typically indexed to locate series; fields are measured values. When designing frequent queries along a stable classification dimension, consider modeling that dimension as a tag if cardinality is appropriate. Do not turn continuous values or unique IDs with very high cardinality into tags just for filtering convenience.

### 6.3 Combining AND, OR, and Parentheses

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
  AND "site" = 'hcm'
  AND ("device_id" = 's-01' OR "device_id" = 's-02')
```

AND requires all connected conditions to hold; OR allows either branch to hold. Use parentheses to clearly express logical grouping, especially when mixing AND and OR. Avoid writing long unparenthesized conditions and relying on guesses about operator precedence.

### 6.4 Filtering String Fields vs. String Tags

The two conditions below look similar but target different data types:

```sql
-- state is a string field
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "state" = 'running'
  AND time > now() - 1h
```

```sql
-- site is a tag
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time > now() - 1h
```

Both string values are single-quoted, yet state is a field and site is a tag. When optimizing, confirm the actual schema to know whether a key is a tag or a field; InfluxQL does not automatically convert types just because names look similar.

## 7. Bounding Time with time

In a time-series database, the time condition is usually the most critical predicate. A query without a time filter may read the entire history retained in the retention policy. Determine the time span sufficient for your business question and include the time condition in WHERE.

### 7.1 Relative Time with now()

now() returns the current time according to the server clock. You can subtract a duration:

| Expression | Time span |
|---|---|
| now() - 5m | Last 5 minutes |
| now() - 1h | Last 1 hour |
| now() - 24h | Last 24 hours |
| now() - 7d | Last 7 days |
| now() - 4w | Last 4 weeks |

Example dashboard displaying temperature over the last hour:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
  AND time <= now()
```

You can use durations ns, u, ms, s, m, h, d, w per InfluxQL syntax. now() is evaluated according to server time; if the server clock drifts, relative query bounds shift accordingly.

### 7.2 Absolute RFC3339 Time Ranges

Use absolute timestamps when reproducing reports or querying a specific operational shift:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
```

Z denotes UTC. RFC3339 makes date, time, and timezone explicit to readers, reducing confusion when systems run across multiple regions. If you need to query by local time, explicitly convert the boundaries to UTC before sending the query.

### 7.3 Epoch Timestamps in WHERE

InfluxQL also accepts numeric epoch timestamps; the default unit is nanoseconds:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= 1796601600000000000
  AND time <  1796605200000000000
```

This is the same absolute time representation, though harder to read than RFC3339. Only use epochs when the client has standardized units clearly. The HTTP query parameter epoch=s only changes the **returned timestamp format**; it does not automatically turn numeric literals in WHERE time into seconds.

### 7.4 Half-Open Windows: >= start and < end

When running hourly reports or splitting queries into batches, use an inclusive lower bound and an exclusive upper bound:

```sql
-- First window: 00:00:00 up to before 01:00:00
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z';

-- Next window: 01:00:00 up to before 02:00:00
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T01:00:00Z'
  AND time <  '2026-12-07T02:00:00Z'
```

This partitioning guarantees that a point at exactly 01:00:00Z belongs only to the second window and is not double-counted. If you use >= start AND <= end for two adjacent windows, boundary points can be duplicated in reports.

### 7.5 Queries Without a Time Filter

The following query has no time restriction:

```sql
SELECT mean("temperature_c")
FROM "autogen"."env_sensor"
```

It may aggregate all data still present in the retention policy. The result may be valid, but it can be slow and resource-intensive on large measurements. Use this in labs or when full history is genuinely needed; user-facing dashboards and APIs should generally require explicit time ranges.

## 8. Combining SELECT, FROM, WHERE in Practical Scenarios

### 8.1 Per-Site Temperature Dashboard

Fetch temperature readings in HCM over the last 30 minutes:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time >= now() - 30m
  AND time <= now()
```

### 8.2 Finding Sensors Exceeding a Threshold

Fetch samples with temperature 30°C or higher over one hour:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" >= 30
  AND time >= now() - 1h
  AND time <= now()
```

If you need to know which device emitted the sample, select the tag or group by the tag in the appropriate query section. Do not assume that merely having a tag in the schema automatically turns it into a field value in every result.

### 8.3 Checking Device Status

Suppose measurement device_status has string field state and tag device_id:

```sql
SELECT "state"
FROM "autogen"."device_status"
WHERE "state" != 'online'
  AND time >= now() - 15m
```

The query returns states other than online within 15 minutes. If there are no results, all observed states may be online, or devices may have stopped sending data. A separate query/alert is needed for heartbeat freshness.

### 8.4 Fetching the Most Recent Points

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time >= now() - 24h
ORDER BY time DESC
LIMIT 20
```

ORDER BY time DESC sorts newest points first; LIMIT 20 caps the number of points returned per series. The time >= now() - 24h condition is still necessary to bound the read scope. LIMIT does not replace a time filter: it caps returned rows rather than specifying how old the considered data may be.

## 9. LIMIT, SLIMIT, and Time Range Are Three Distinct Concepts

These keywords are frequently confused:

| Syntax | What does it limit? | Example |
|---|---|---|
| WHERE time ... | Timestamp scope of data considered | time > now() - 1h |
| LIMIT N | Number of points returned per series | LIMIT 100 |
| SLIMIT N | Number of series returned | SLIMIT 10 |
| ORDER BY time DESC | Point order by timestamp | Newest points first |

Example bounding both time range and point count:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= now() - 1d
ORDER BY time DESC
LIMIT 100
```

The query considers data from the past 1 day and returns at most 100 points per series, newest first. If the measurement has thousands of series, LIMIT 100 does not mean the total response is capped at 100 points; consider SLIMIT, tag filters, and the required series scope.

## 10. Quoting Rules for Identifiers and Literals

InfluxQL has two easily confused quote styles:

| Element | Syntax | Example |
|---|---|---|
| Identifier (measurement, RP, field/tag key) | Double quotes | "env_sensor", "temperature_c" |
| String literal (string tag/field value) | Single quotes | 'hcm', 'running' |
| Number | Unquoted | 30, 28.4 |
| Boolean | Unquoted | true, false |
| Regex | /.../ delimiters | /^s-0/ |

Correct example:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "temperature_c" >= 30
  AND "maintenance_mode" = false
```

Avoid these mistakes:

- Using "hcm" as a string literal instead of 'hcm'.
- Using 'temperature_c' as an identifier instead of "temperature_c".
- Writing the number 30 as '30' when the field is numeric.
- Omitting quotes from names containing spaces or special characters.
- Concatenating raw user input directly into queries without validation/escaping; query injection can alter conditions or broaden the data read.

## 11. Performance and Query Time Limits

### 11.1 Always Start with a Time Range

On large measurements, the time predicate helps InfluxDB identify which shards/time ranges to read. A query without WHERE time may scan more shards and increase response time. Choose a window sized for the question:

- Live dashboards: a few minutes to a few hours.
- Incident investigation: around the failure timestamp.
- Periodic reports: a day/week/month, often split into smaller windows.
- Historical audits: intentional, with resource and runtime limits.

### 11.2 Filter Tags to Narrow Series

If you know the site or device, add tag predicates:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= now() - 1h
```

Tag equality is usually an efficient condition to select series. Avoid broad regexes or unnecessary tag conditions. However, do not turn every field value into a tag; excessive cardinality increases index and operational costs.

### 11.3 Select Only Needed Fields

Replace SELECT * with specific fields when you know what the dashboard needs. Selecting fewer fields reduces returned payload size, client memory usage, and serialization work. With aggregate functions, pick only necessary computations and avoid querying raw points when only a summary metric is needed.

### 11.4 Distinguish Query Limits from Response Limits

Time filters narrow the timestamp span examined; LIMIT and SLIMIT control how many points/series are returned; chunked in the HTTP API splits large responses into multiple chunks. Chunking helps clients consume large results more reliably, but it does not turn a full-history query into a cheap one. You must control the time span, series count, field count, and point count.

### 11.5 Avoid Overly Wide Windows on Dashboards

Do not let dashboards automatically run multi-year queries on every refresh when only the last 15 minutes are needed. Use a time picker with sensible defaults, pass explicit time bounds, and use retention policies matched to data resolution. If long-term reports need lower resolution, query pre-computed rollup data instead of repeatedly scanning raw data.

## 12. Diagnosing Query Results

| Symptom | Possible cause | How to check |
|---|---|---|
| Query fails with measurement not found | Wrong database, RP, or measurement | Check USE/db, RP name, and measurement name |
| HTTP 200 but empty series | No points in time range or filter | Expand range in a controlled manner; check tags/fields |
| Latest points missing | Time filter in the past, clock skew, or device stopped sending | Check now(), timestamps, and heartbeat |
| Query returns too many series | Missing tag filter, overly broad site/device scope | Add tag predicates, consider SLIMIT |
| Query returns too many columns | Using SELECT * | Select only required fields |
| Values have wrong time units | Confusing epoch seconds with nanoseconds in time literal | Use RFC3339 or convert units accurately |
| Aggregate query has no values | Field missing/wrong type or empty range | Run SHOW FIELD KEYS, check series and time range |
| Adjacent reports duplicate boundary points | Using <= end for both windows | Use >= start AND < end |

Note: SHOW FIELD KEYS and other schema exploration commands are also InfluxQL, but they do not replace testing the actual read query. When a query returns empty, distinguish syntax errors, source errors, and valid conditions with no data.

## 13. Hands-On Practice: Querying Sensor Data

**Context:** database telemetry has RP autogen and measurement env_sensor; tags are site, device_id; fields are temperature_c, humidity_pct, battery_pct.

### Step 1 — Select the Database

In the CLI:

```sql
USE telemetry
```

Or when calling the HTTP API, pass db=telemetry.

### Step 2 — Read Two Fields Over One Hour

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE time >= now() - 1h
  AND time <= now()
```

Verify that the result includes timestamps and both fields as expected.

### Step 3 — Filter a Single Site and Device

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= now() - 30m
```

Cross-check tags against device inventory. If empty, verify the device has points in that span and the tag values are spelled correctly.

### Step 4 — Find Samples Exceeding a Threshold

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" > 30
  AND "site" = 'hcm'
  AND time >= now() - 2h
```

The result lists points where temperature exceeded 30°C in HCM over 2 hours. This query only finds threshold-exceeding samples; it does not create alerts or notifications by itself.

### Step 5 — Read the Latest 20 Points

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "device_id" = 's-01'
  AND time >= now() - 24h
ORDER BY time DESC
LIMIT 20
```

Confirm the newest point appears first and all timestamps fall within 24 hours.

### Step 6 — Call via the HTTP API

```bash
curl --get "http://localhost:8086/query" --user "$INFLUX_READ_USER" --data-urlencode "db=telemetry" --data-urlencode "q=SELECT temperature_c FROM autogen.env_sensor WHERE site = 'hcm' AND time >= now() - 1h AND time <= now()"
```

cURL --data-urlencode encodes the q parameter; if only a username is passed with --user, cURL prompts interactively for the password. In automated applications, retrieve credentials from a secret store or a permission-restricted netrc file.

## 14. Self-Check Exercises

### Exercise A — Selecting Fields

Requirement: read temperature and humidity from measurement env_sensor over the last 15 minutes.

**Answer:**

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE time >= now() - 15m
```

### Exercise B — Filtering Tags and Fields

Requirement: retrieve only samples at site HCM with temperature greater than 32°C over the last 2 hours.

**Answer:**

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "temperature_c" > 32
  AND time >= now() - 2h
```

### Exercise C — Selecting an Absolute Time Range

Requirement: query from 08:00 UTC to before 09:00 UTC on 2026-12-07.

**Answer:**

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
```

### Exercise D — Identifying Quoting Errors

A query uses WHERE "site" = "hcm", where site is a string tag. How should you fix it?

**Answer:** WHERE "site" = 'hcm'; double quotes are for identifiers, single quotes are for string literals.

### Exercise E — Time Range vs. LIMIT?

A dashboard uses LIMIT 100 without a WHERE time clause. Why is that insufficient?

**Answer:** LIMIT caps the number of points returned per series, without specifying how far back data may be scanned. You must add an appropriate time range to bound query scope.

### Exercise F — Adjacent Windows

Two reports run sequentially for 00:00–01:00 and 01:00–02:00. Why use >= start AND < end?

**Answer:** A point at exactly 01:00 belongs only to the second window, avoiding double-counting at the boundary.

## 15. Checklist Before Putting Queries into Applications

- [ ] SELECT retrieves only the fields or expressions actually needed.
- [ ] FROM points to the right measurement and retention policy.
- [ ] Database context is correct via USE or the HTTP API's db parameter.
- [ ] WHERE distinguishes tags and fields; string literals use single quotes.
- [ ] Time conditions are explicitly declared and use accurate UTC/epoch values.
- [ ] The time range is narrow enough for the goal; adjacent windows use an exclusive upper bound.
- [ ] LIMIT/SLIMIT are used only to cap output size, not as a substitute for a time filter.
- [ ] SELECT * is avoided in production dashboards unless all fields are required.
- [ ] Empty-data queries are distinguished from wrong-database/RP/measurement errors.
- [ ] User input is validated/escaped; never concatenated directly into InfluxQL.

## 16. Conclusion

SELECT, FROM, and WHERE form the core skeleton of an InfluxQL query. SELECT determines the fields or calculations, FROM identifies the measurement and retention policy within the database context, and WHERE filters points by tag, field, and timestamp. A clear time range keeps queries well-bounded, reduces data read, and prevents dashboards from accidentally scanning the entire history. When you properly distinguish tags from fields, quote identifiers/literals accurately, and use half-open time bounds, queries become easy to verify and reproduce.

### Official Documentation

- [InfluxDB OSS 1.x — InfluxQL SELECT statement](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/).
- [InfluxDB OSS 1.x — Explore data with SELECT](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
- [InfluxDB OSS 1.x — InfluxQL syntax](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB OSS 1.x — Regular expressions](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#regular-expressions).
- [InfluxDB OSS 1.x — Time syntax and duration literals](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-time-syntax).
- [InfluxDB OSS 1.x — HTTP Query API](https://docs.influxdata.com/influxdb/v1/api/query/).
