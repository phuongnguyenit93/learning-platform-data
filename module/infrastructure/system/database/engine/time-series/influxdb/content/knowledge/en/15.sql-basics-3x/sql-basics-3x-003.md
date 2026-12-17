# SELECT, WHERE, ORDER BY, and LIMIT

> **Chapter:** SQL Basics (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Writing basic SQL queries in InfluxDB 3.x: selecting columns and tables with `SELECT`/`FROM`, filtering rows with `WHERE`, sorting with `ORDER BY`, and capping row counts with `LIMIT`. This lesson uses the InfluxDB 3 table model and clarifies key differences from InfluxQL/Flux in earlier generations.

## 1. What Is SQL Used for in InfluxDB 3?

A sensor system continuously records room temperature, humidity, and status. Operators need to know the Kitchen temperature over the past hour, readings exceeding a threshold, the five hottest records, or the ten newest points. SQL lets you express these requests in a concise query.

The InfluxDB 3 Core SQL engine is based on **Apache Arrow DataFusion**, offering syntax close to familiar relational SQL. A basic query typically looks like:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 10;
```

Read the query in order:

1. `SELECT` chooses the columns to output.
2. `FROM` selects the table to read.
3. `WHERE` keeps rows matching the conditions.
4. `ORDER BY` sorts the matching rows.
5. `LIMIT` caps the number of returned rows.

In this lesson, examples use InfluxDB 3 Core SQL. InfluxDB 3 Enterprise and Cloud services have their own endpoints, connection configurations, or access controls; verify against the exact product you are deploying.

## 2. Data Model: Database, Table, and Column

### 2.1. Measurement Becomes Table

In InfluxDB 3, you can think of it as:

- A database contains tables.
- A table corresponds to a measurement in InfluxDB 1.x/2.x terminology.
- Table columns represent timestamps, tags, and fields.

For example, the `home` measurement can be queried like a SQL table:

```sql
SELECT *
FROM home;
```

Common columns:

| Data Group | Example Column | Common Type | Role |
|---|---|---|---|
| Timestamp | `time` | time | Point recording time, nanosecond precision |
| Tag | `room`, `site`, `device_id` | string | Identifying, grouping, or filtering label |
| Field | `temp`, `hum`, `pressure` | float/int/bool/string | Measured value or event attribute |

In SQL, both tags and fields appear as columns. You can filter both in the same `WHERE` clause, though you still need to understand their data roles to design ingest properly and choose appropriate conditions.

### 2.2. Example Sensor Table

Suppose the `home` table has illustrative data:

| time | room | temp | hum |
|---|---|---:|---:|
| 2026-12-07T06:00:00Z | Kitchen | 21.0 | 35.9 |
| 2026-12-07T06:05:00Z | Kitchen | 22.0 | 36.2 |
| 2026-12-07T06:10:00Z | Living Room | 21.5 | 34.8 |
| 2026-12-07T06:15:00Z | Kitchen | 23.1 | 37.0 |

Each row represents a point; `room` is a tag, while `temp` and `hum` are fields. Actual table names, columns, and data types depend on the schema written to the database.

### 2.3. Database Selected at the Connection Layer

In InfluxDB 3, applications, CLI, or APIs typically select the database in connection configuration or a request parameter. The `FROM` clause in the examples selects a **table** such as `home`; do not assume the database name is also the table name.

Before running a query, verify:

- The selected database matches the target environment, e.g., `factory` or `telemetry_prod`.
- The table/measurement exists in that database.
- The token has read permission on the database.
- Column names match the schema and have the expected data types.

If a query reports table not found, check the selected database and table name before modifying `WHERE` conditions.

## 3. SELECT: Choosing Which Columns to Return

### 3.1. Selecting One or More Columns

`SELECT` specifies the data to output in the result set:

```sql
SELECT temp
FROM home;
```

If both time and room name are needed:

```sql
SELECT time, room, temp
FROM home;
```

Listing columns makes results easier to read, reduces data transferred to the client, and clarifies what data the application actually needs.

### 3.2. Selecting All Columns with *

```sql
SELECT *
FROM home;
```

`*` selects all columns of the table, including time, tags, and fields. This is handy when exploring schemas or doing initial data checks. In production applications, select columns explicitly because fields or tags may be added later; `SELECT *` would then return unexpected data and increase transfer overhead.

### 3.3. Aliasing Columns

Use `AS` to give result columns readable names:

```sql
SELECT
  time,
  room,
  temp AS temperature_c,
  hum AS humidity_percent
FROM home;
```

An alias only renames a column in the query result; it does not alter the schema or field name stored in InfluxDB. Aliases can be used to standardize output names across data sources.

### 3.4. Computing Expressions in SELECT

SQL lets you compute values from columns:

```sql
SELECT
  time,
  room,
  temp,
  temp * 1.8 + 32 AS temperature_f
FROM home
WHERE time >= now() - INTERVAL '1 hour';
```

`temperature_f` is a computed column in the result set, not a new field written back to InfluxDB. Storing converted values requires a separate processing and write step.

### 3.5. Distinguishing Column Names from String Literals

SQL uses different quotes:

- `'Kitchen'` is a string literal, used to compare string values.
- `"room"` is a quoted identifier, used to reference a column name.
- `time`, `temp` are simple column names that can be written unquoted.
- Column names containing spaces, special characters, or colliding with keywords should be double-quoted.

Example:

```sql
SELECT
  "time",
  "room",
  "level description"
FROM "h2o_feet"
WHERE "location" = 'santa_monica';
```

Do not write `room = "Kitchen"` when comparing to a string literal; double quotes are for identifiers. Using consistent quoting prevents errors when tables have special column names.

## 4. WHERE: Filtering Rows by Time, Tag, and Field

### 4.1. Filtering by Time

In InfluxDB 3, a point's timestamp is represented by the `time` column. Use comparison operators to select a data range.

Get the last hour:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour';
```

`now()` returns the current time in UTC. `INTERVAL '1 hour'` represents a one-hour duration. You can use durations such as `INTERVAL '15 minutes'`, `INTERVAL '1 day'`, or `INTERVAL '7 days'` per SQL interval syntax.

Get an absolute range:

```sql
SELECT time, room, temp
FROM home
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T07:00:00Z';
```

Here `time >= start` includes the start timestamp, while `time < stop` excludes the end timestamp. The half-open interval `[start, stop)` splits data into contiguous windows without duplicating points on boundaries. For example, 06:00–07:00 and 07:00–08:00 do not both include a point at exactly 07:00.

### 4.2. Using Relative Time

Some useful patterns:

```sql
-- Last 15 minutes
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '15 minutes';

-- Last 1 day
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '1 day';

-- Window from 7 days ago to 6 days ago
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '7 days'
  AND time < now() - INTERVAL '6 days';
```

Relative time suits continuously refreshing dashboards. Absolute ranges suit reports with fixed timestamps, re-runs, or historical data reconciliation.

### 4.3. Filtering by Tag

Tags appear as string columns. For example, querying Kitchen data:

```sql
SELECT time, room, temp
FROM home
WHERE room = 'Kitchen';
```

Filtering multiple tags:

```sql
SELECT time, site, device_id, temp
FROM environment
WHERE site = 'hn_plant'
  AND device_id = 's07';
```

Tags typically identify devices, locations, or resource groups. Compare strings using single quotes. If a tag value contains spaces or special characters, place the entire value inside the string literal.

### 4.4. Filtering by Field Value

Fields are also SQL columns. For example, getting measurements with temperature at or above 28°C:

```sql
SELECT time, room, temp
FROM home
WHERE temp >= 28.0;
```

You can combine fields and tags:

```sql
SELECT time, room, temp, hum
FROM home
WHERE room = 'Kitchen'
  AND temp >= 28.0;
```

Numeric columns should be compared with numeric literals, not wrapped in quotes like strings. Depending on whether a field is integer, float, boolean, or string, expressions must be compatible with the written type. A schema/type conflict can cause a query error or require an appropriate cast.

### 4.5. Combining AND, OR, and NOT

`WHERE` supports logical expressions. Use `AND` when all conditions must hold:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
  AND temp >= 22.0;
```

Use `OR` when only one of the conditions needs to hold:

```sql
SELECT time, room, temp
FROM home
WHERE room = 'Kitchen'
   OR room = 'Living Room';
```

When mixing `AND` and `OR`, use parentheses to express the logic:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND (room = 'Kitchen' OR room = 'Living Room');
```

Without parentheses, operator precedence can cause the time condition to apply only to one branch, leading to unintended results. Explicit parentheses help both readers and maintainers verify the exact filter scope.

InfluxDB 3 SQL supports `OR` in `WHERE`. Do not mechanically carry over syntax restrictions from InfluxQL or Flux into SQL.

### 4.6. Filtering Multiple Conditions by Data Type

Sensor alert query example:

```sql
SELECT time, site, device_id, temp_c, status
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hn_plant'
  AND temp_c >= 30.0
  AND status = 'warning';
```

Here `time` bounds the time range, `site` filters the location tag, `temp_c` filters a numeric field, and `status` may be a tag or a string field depending on the actual schema. Column names alone do not tell you for sure whether a column is a tag or a field; inspect the schema.

### 4.7. NULL and Unknown Conditions

In SQL, a condition evaluating to `NULL` is not treated as `TRUE`. `WHERE` retains only rows where the condition evaluates to `TRUE`; rows evaluating to `FALSE` or `NULL` are excluded.

Example:

```sql
SELECT time, room, temp
FROM home
WHERE temp IS NOT NULL;
```

Use `IS NULL` or `IS NOT NULL` to check for null values; do not write `temp = NULL`. If comparing against a default value is needed, define the business rule explicitly rather than automatically replacing null with 0.

## 5. ORDER BY: Sorting Result Rows

### 5.1. Default ASC and Using DESC

`ORDER BY` sorts the result set by one or more expressions. If no direction is specified, the default order is `ASC` (ascending).

```sql
-- Oldest timestamps first, newest later
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time ASC;

-- Newest timestamps first
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC;
```

`ASC` fits reading a time series chronologically to draw continuous lines or process events from oldest to newest. `DESC` fits displaying the most recent records first.

Do not rely on physical storage order. If an application requires deterministic ordering, write an explicit `ORDER BY`.

### 5.2. Sorting by Field or Tag

This is an important difference from classic InfluxQL: SQL in InfluxDB 3 allows sorting by supported columns, including fields, tags, and timestamps.

Get the five measurements with the highest temperature:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC
LIMIT 5;
```

The result is the five **measurement rows** with the largest `temp` values in the matching dataset. It does not mean the five hottest rooms by average temperature; computing averages per room requires a separate aggregate/grouping query.

You can also sort by tag:

```sql
SELECT time, room, temp
FROM home
ORDER BY room ASC;
```

If total ordering is needed, add a secondary sort key such as `time`.

### 5.3. Sorting by Multiple Columns

You can specify multiple expressions, each with its own direction:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY room ASC, time DESC;
```

How to read it: sort room names ascending; within each room group, sort timestamps descending. If two rows share the exact same values across all ORDER BY columns, their relative order is not guaranteed. For applications requiring repeatable deterministic results, add an appropriate tie-breaker column if available in the schema.

### 5.4. ORDER BY Must Be in the Right Position

Common structure:

```sql
SELECT ...
FROM ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...
LIMIT ...;
```

This lesson focuses on `SELECT`, `WHERE`, `ORDER BY`, and `LIMIT`; `GROUP BY`/`HAVING` belong to aggregate queries. If a query includes `GROUP BY`, `ORDER BY` must appear after `GROUP BY` and after `HAVING` if present.

## 6. LIMIT: Capping Returned Rows

### 6.1. Syntax and Meaning

`LIMIT N` caps the maximum number of rows in the **entire result set**:

```sql
SELECT time, room, temp
FROM home
LIMIT 10;
```

`N` must be a non-negative integer. If the query matches 10,000 rows, `LIMIT 10` returns at most 10 rows. If only 4 rows satisfy the conditions, the result contains only 4 rows.

Remember this difference: `LIMIT` in InfluxDB 3 SQL caps the total row count of the result set, not a per-series cap as `LIMIT` was interpreted in traditional InfluxQL.

### 6.2. LIMIT Does Not Automatically Pick the Newest Data

The query:

```sql
SELECT time, room, temp
FROM home
LIMIT 10;
```

only caps row count; it does not mean those ten rows have the ten newest timestamps. To get newest data first, combine:

```sql
SELECT time, room, temp
FROM home
ORDER BY time DESC
LIMIT 10;
```

Easy rule to remember: `ORDER BY time DESC` determines which rows come first by timestamp; `LIMIT 10` keeps at most the top ten rows after sorting.

### 6.3. LIMIT Applies After Filtering and Sorting

Example retrieving the five hottest temperature readings in one day:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND temp IS NOT NULL
ORDER BY temp DESC
LIMIT 5;
```

The query finds rows matching WHERE, sorts them by temp descending, and then limits output to at most five rows. If you omit `ORDER BY temp DESC`, the result no longer represents the top-5 temperatures.

### 6.4. LIMIT Is an Output Cap, Not a Substitute for a Time Range

You can run `SELECT * FROM home LIMIT 10` to quickly inspect data. However, on large tables, add a time predicate and necessary filters. Having no time bound can cause queries to run slowly, read large volumes of data, or have results capped/truncated by system limits.

Example with a time range:

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
```

`LIMIT` controls how many rows are returned; `WHERE time` defines the business data span to examine. The two serve different purposes and should usually be used together.

## 7. Combining SELECT, WHERE, ORDER BY, and LIMIT

### 7.1. Ten Latest Points for a Device

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn_plant'
  AND device_id = 's07'
ORDER BY time DESC
LIMIT 10;
```

The query selects needed columns, limits to one hour, filters the exact site and device, puts newest points first, and returns at most ten rows.

### 7.2. Five Most Recent Readings Exceeding a Threshold

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '24 hours'
  AND temp >= 28.0
ORDER BY time DESC
LIMIT 5;
```

These are the five most recent readings within 24 hours with a temperature of at least 28°C. They are not necessarily the five highest values; if you want the highest values, change `ORDER BY time DESC` to `ORDER BY temp DESC`.

### 7.3. Five Records with the Highest Values

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

Sorts temperature descending; if two rows share the same temperature, `time DESC` places the newer timestamp first among equal values. This is a simple top-N row query pattern.

### 7.4. Selecting Specific Rooms

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '6 hours'
  AND (room = 'Kitchen' OR room = 'Living Room')
ORDER BY time DESC
LIMIT 50;
```

Use parentheses to group the two room choices and ensure the time predicate applies to both. `LIMIT 50` caps total rows across both rooms, not 50 rows per room.

### 7.5. Selecting Columns with Special Names

```sql
SELECT
  time,
  "level description",
  location,
  water_level
FROM h2o_feet
WHERE "level description" = 'below 3 feet'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 20;
```

Use double quotes for identifiers with spaces; use single quotes for string values. This is a common pitfall when migrating from query builders or other languages to SQL.

## 8. Workflow for Writing and Verifying a Query

When creating a new query, follow this sequence:

1. **Select the database** in the client/API/CLI and confirm read permissions.
2. **Identify the table** corresponding to the measurement to query.
3. **Choose columns** to return with SELECT; use `*` only during exploration.
4. **Set a time range** in WHERE to avoid scanning unneeded data.
5. **Add tag predicates** to restrict site/device/room.
6. **Add field predicates** for thresholds or states.
7. **Use parentheses** when combining AND/OR.
8. **ORDER BY** timestamp or field/tag according to your goal.
9. **LIMIT** to bound result set size.
10. Run the query and verify columns, data types, timestamps, row count, and execution time.

### 8.1. Start with a Small Query

If a query returns no results, check step by step:

```sql
-- 1. Does the table have data?
SELECT *
FROM home
LIMIT 5;

-- 2. Is there data in the time range?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
LIMIT 5;

-- 3. Does the tag filter match?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
LIMIT 5;

-- 4. Does the field filter match?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
  AND temp >= 20.0
LIMIT 5;
```

If step 1 already has no data, check the selected database/table and access permissions. If the query becomes empty only after adding a condition, verify tag/field values, data types, and the time span.

### 8.2. Reading the Result Set

A SQL result is a set of rows with the columns listed in `SELECT`. Example:

```sql
SELECT time, room, temp AS temperature_c
FROM home
WHERE room = 'Kitchen'
ORDER BY time DESC
LIMIT 3;
```

Clients can render this as a table:

| time | room | temperature_c |
|---|---|---:|
| 2026-12-07T06:15:00Z | Kitchen | 23.1 |
| 2026-12-07T06:05:00Z | Kitchen | 22.0 |
| 2026-12-07T06:00:00Z | Kitchen | 21.0 |

This is illustrative output to show ordering; actual results depend on existing data. If no rows satisfy WHERE, an empty result set is not necessarily a syntax error.

## 9. Time, UTC, and Precision

### 9.1. Timestamps in InfluxDB 3

The `time` column represents UTC time with nanosecond precision. When filtering by time, use ISO 8601 with an explicit timezone indicator, typically the `Z` suffix:

```sql
SELECT time, temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time < '2026-12-08T00:00:00Z';
```

Using timestamps with `Z` avoids local-time ambiguity. If business logic uses Vietnam time (UTC+7), explicitly convert local timestamps to UTC in the application or use an engine-supported timezone expression; do not omit the timezone and assume the server infers the user's timezone.

### 9.2. Integer Unix Timestamps

InfluxDB 3 SQL can compare the time column with integer Unix timestamps in **nanoseconds**:

```sql
SELECT time, temp
FROM home
WHERE time >= 1796601600000000000
  AND time < 1796688000000000000;
```

When using integers, confirm the unit is nanoseconds. Do not confuse them with second/millisecond timestamps from JavaScript, Telegraf, or other systems. ISO 8601 strings are generally easier to read and less prone to unit mistakes.

### 9.3. Relative Time and Boundaries

`now()` returns the current time in UTC. Combine with `INTERVAL` to build relative windows:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND time < now()
ORDER BY time DESC
LIMIT 100;
```

When re-running the query at a different time, the window shifts. To reproduce a report, store specific start/stop timestamps and re-run with the same absolute bounds.

## 10. How SQL 3.x Differs from InfluxQL and Flux

InfluxDB generations have different query languages and semantics. Do not migrate queries across generations simply by changing the endpoint name.

| Topic | Traditional InfluxQL (1.x / v1 compat) | Flux (InfluxDB 2.x) | SQL in InfluxDB 3 |
|---|---|---|---|
| Selecting data | `SELECT ... FROM measurement` | `from(bucket: ...)` | `SELECT ... FROM table` |
| Time filter | `WHERE time ...` | `range(start:, stop:)` | `WHERE time ...` |
| Tag/field filter | `WHERE` | `filter(fn: ...)` | `WHERE` |
| Sorting | Primarily `ORDER BY time` | Pipeline sort functions | `ORDER BY` on supported columns, including time/tag/field |
| Limiting | `LIMIT` has per-series semantics; `SLIMIT` limits series | Pipeline sampling/limiting functions | `LIMIT` caps total rows of the result set |
| Processing model | Time-series query | Stream of tables | Row/column SQL result set |

Example difference in LIMIT:

- In traditional InfluxQL, `LIMIT 5` can return up to five points **per series**.
- In InfluxDB 3 SQL, `LIMIT 5` caps the result at **five rows for the entire query**.

Example difference in ORDER BY:

- Traditional InfluxQL only supports sorting by `time`.
- InfluxDB 3 SQL can sort by fields or tags, e.g., `ORDER BY temp DESC` or `ORDER BY room ASC`.

Therefore, do not use InfluxQL documentation to infer SQL 3.x semantics. If a system uses InfluxDB 2.x, Flux and v1-compatible InfluxQL endpoints follow their own rules; this lesson is for SQL on InfluxDB 3.x.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Table does not exist | Wrong database selected or measurement/table name mismatch | Check connected database and table name |
| Column does not exist | Wrong field/tag name or schema differs across environments | Check schema with SHOW COLUMNS or information_schema |
| String filter does not match | Wrong casing or wrong quotes | Verify tag value, use single quotes |
| Error on identifier with spaces | Unquoted column name | Use double quotes, e.g., `"level description"` |
| WHERE returns empty | Time range outside data or tag/field predicates too strict | Remove conditions one by one to isolate |
| OR returns more data than expected | Missing parentheses when mixing AND and OR | Group conditions with parentheses |
| Numeric comparison type error | Field has string or boolean type instead of numeric | Inspect schema and cast deliberately |
| Wanted newest data but oldest appears first | Missing `ORDER BY time DESC` | Add explicit ORDER BY |
| LIMIT returns fewer rows than expected | Fewer rows match WHERE | Widen time range or conditions if appropriate |
| LIMIT returns unexpected rows | No ORDER BY defining order | Add ORDER BY matching the goal |
| LIMIT 5 returns 5 rows total instead of 5 per host | Using SQL 3.x, not per-series InfluxQL | Understand global LIMIT or use appropriate grouping logic |
| Slow query or truncated output | Unbounded time range, selecting `*`, large result set | Select needed columns, time bound, and appropriate LIMIT |
| Shifted timestamps | Local time without timezone or wrong Unix unit | Use ISO 8601 UTC/`Z`, verify nanoseconds for integers |

## 12. Hands-On Exercise: Querying Sensor Data

### 12.1. Goal

On InfluxDB 3 Core, use a database containing the `home` table with columns `time`, `room`, `temp`, and `hum`. Complete four tasks:

1. Inspect a few rows to explore the data.
2. Retrieve Kitchen measurements for one day.
3. Filter measurements exceeding 22°C.
4. Return the five rows with the highest temperature in one day.

### 12.2. Step 1 — Explore the Table

```sql
SELECT *
FROM home
LIMIT 5;
```

Confirm the table has data and the expected columns. If a table error occurs, check the selected database and schema.

### 12.3. Step 2 — Filter by Room and Time

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 20;
```

Expected: at most 20 Kitchen rows in the last 24 hours, newest first.

### 12.4. Step 3 — Filter by Threshold

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND temp >= 22.0
ORDER BY time DESC
LIMIT 20;
```

Expected: only rows with temperature at least 22°C within one day.

### 12.5. Step 4 — Find the Five Hottest Readings

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

Expected: at most five rows with the highest temperature. If multiple rows tie on temperature, `time DESC` puts newer rows first among tied values.

### 12.6. Step 5 — Self-Verification

Record the selected database, actual table and columns, time range, returned row count, first/last rows per ORDER BY, highest temp value, and its timestamp. Do not fabricate expected outputs; sample data may vary in timestamps, row counts, and temperatures across environments.

## 13. Exercises and Solutions

### Exercise 1 — Select the Right Columns

Need to read time, site, device, and pressure from the `environment` table.

**Answer:**

```sql
SELECT time, site, device_id, pressure
FROM environment;
```

### Exercise 2 — Filter a Sensor Over 30 Minutes

Retrieve only device `s07` at `hn_plant` in the last 30 minutes.

**Answer:**

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hn_plant'
  AND device_id = 's07';
```

### Exercise 3 — Combining OR and AND

Retrieve data from Kitchen or Living Room, but only within the last 6 hours.

**Answer:**

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '6 hours'
  AND (room = 'Kitchen' OR room = 'Living Room');
```

### Exercise 4 — Five Highest Temperature Values

Get the five rows with the largest temp in one day, preferring newer timestamps on ties.

**Answer:**

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

### Exercise 5 — Why Doesn't LIMIT Return Five Rows per Room?

A query has `LIMIT 5` and data contains Kitchen, Living Room, and Bedroom, yet the result only has five rows total.

**Answer:** InfluxDB 3 SQL applies LIMIT to the entire result set. This is not the per-series semantics of traditional InfluxQL. Limiting per group requires a query with appropriate grouping/window logic; global LIMIT cannot be interpreted as LIMIT per tag set.

### Exercise 6 — Wrong Timestamp Unit

An application passes integer Unix timestamps in milliseconds into a comparison with `time`, whereas InfluxDB 3 SQL interprets integer timestamps as nanoseconds.

**Answer:** convert timestamps to nanoseconds or use ISO 8601 timestamps with timezone. Do not drop digits or multiply/divide by guesswork; verify the unit at the producer.

### Self-Check Questions

1. **In InfluxDB 3, how is a measurement queried?** As a SQL table.
2. **What does the time column represent?** UTC timestamp with nanosecond precision.
3. **What does SELECT * do?** Selects all columns of the table.
4. **Does AS change the stored schema?** No, it only renames columns in the result set.
5. **What is WHERE used for?** Filtering rows by timestamp, tag, and field.
6. **Which quotes are used for string literals?** Single quotes.
7. **Which quotes are used for identifiers with spaces?** Double quotes.
8. **How do you combine AND and OR clearly?** Use parentheses to group conditions.
9. **What is the default direction of ORDER BY?** ASC.
10. **Want newest records first?** `ORDER BY time DESC`.
11. **Can InfluxDB 3 SQL sort by field/tag?** Yes, by supported columns.
12. **What does LIMIT 10 mean?** At most 10 rows for the entire result set.
13. **Does LIMIT automatically pick the newest data?** No; you need ORDER BY time DESC.
14. **Can WHERE time use relative ranges?** Yes, e.g., `now() - INTERVAL '1 day'`.
15. **Why should you bound the time range?** To avoid querying large amounts of unneeded data and reduce the risk of slow queries or truncated results.
16. **How do SQL 3.x and InfluxQL differ on LIMIT?** SQL 3.x limits the entire result set; traditional InfluxQL has per-series limit semantics.

## 14. Official Reference Documentation

- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/).
- [InfluxDB 3 Core — ORDER BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/order-by/).
- [InfluxDB 3 Core — LIMIT clause](https://docs.influxdata.com/influxdb3/core/reference/sql/limit/).
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/).
- [InfluxDB 3 Core — Information schema and table columns](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Get started and understand the data model](https://docs.influxdata.com/influxdb3/core/get-started/).

**Remember:** in InfluxDB 3, `SELECT` chooses columns, `FROM` chooses the table, `WHERE` filters rows by time/tag/field, `ORDER BY` sorts by columns, and `LIMIT` caps the total number of rows in the result set. Use explicit time ranges, single quotes for string literals, double quotes for special identifiers, parentheses when mixing AND/OR, and explicit ORDER BY before LIMIT. In particular, do not carry InfluxQL's per-series semantics into SQL 3.x.
