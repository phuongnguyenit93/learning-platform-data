# Identifiers, Quoting, Tags, Fields, and Filter Expressions

> **Chapter:** InfluxQL  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Reading and writing semantically accurate InfluxQL expressions: distinguishing identifiers from literals, using single/double quotes in the right places, selecting tags and fields, and filtering by data type, time, and regular expressions. Examples focus on InfluxDB 1.x/2.x and note points to verify when using InfluxDB 3 Core.

## 1. Why Can One Wrong Quote Produce an Empty Query?

A factory system stores data in measurement `sensor_readings`. Each point has tags `site` and `device_id`, fields `temperature_c` and `state`, and a timestamp. An operator wants to find pumps at plant A with a temperature of 38 °C or higher during the last hour.

A correct query must clearly state **which column is an identifier** and **which value is data**:

```sql
SELECT "temperature_c", "state", "site"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND "temperature_c" >= 38.0
  AND "state" = 'running'
  AND time >= now() - 1h
  AND time < now()
```

In this query:

- `"temperature_c"`, `"state"`, `"site"`, `"sensor_readings"`, and `"device_id"` are **identifiers**: field, tag, and measurement names.
- `'plant-a'`, `'pump-07'`, and `'running'` are **string literals**: values used for comparison.
- `38.0` is a **numeric literal**: threshold for the numeric field.
- `time` is the special time column; `now() - 1h` and `now()` define the query window.

A common mistake is writing `"plant-a"` instead of `'plant-a'`. InfluxQL may then interpret `plant-a` as a **column name** to compare against, rather than a tag value. Some queries still execute and return empty results, leading users to suspect ingestion bugs.

After this lesson, you will be able to:

1. Identify identifiers and literals in `SELECT`, `FROM`, and `WHERE`.
2. Quote measurements, tag keys, field keys, and string values with the correct syntax.
3. Write conditions for string tags, string fields, numbers, booleans, and timestamps.
4. Combine `AND`/`OR`, time ranges, and regex without accidentally widening the result set.
5. Debug queries with type mismatches, bad quotes, wrong column names, or wrong time ranges.

## 2. Query Reading Model: Column Names Differ from Column Values

InfluxQL is a SQL-like query language designed for time-series data. Basic read statement:

```sql
SELECT <field_expression>[, <tag_expression>...]
FROM <measurement_expression>
WHERE <conditional_expression>
```

Within a measurement, InfluxQL operates on the following elements:

| Element | Meaning in query | Example |
| --- | --- | --- |
| Measurement | Dataset being queried; equivalent to a table in InfluxDB 3 terminology | `sensor_readings` |
| Tag key | String-typed attribute name used as metadata/label | `site`, `device_id` |
| Tag value | String value of the tag | `'plant-a'`, `'pump-07'` |
| Field key | Name of the measured quantity or property | `temperature_c`, `state` |
| Field value | Typed value: float, integer, unsigned integer, boolean, or string | `38.4`, `true`, `'running'` |
| Timestamp | Point in time of the data point; accessed in InfluxQL via the `time` column | `'2026-12-07T08:00:00Z'` |

`time` is a special time column name. Do not use `time` as a tag key or field key; InfluxDB rejects points carrying a tag or field with that name. In `WHERE`, `time` can be used directly to bound time.

An **identifier** answers "which column/measurement to read?". A **literal** answers "which value to compare against?". Quotes are part of the syntax distinguishing these two categories, not string decoration.

An illustrative data point:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4,state="running" 1796630400000000000
```

When querying:

- `site` and `device_id` are tag keys; their values are always strings.
- `temperature_c` is a numeric field key.
- `state` is a string field key.
- `time` is the point's timestamp, neither a tag nor a field.

Line protocol escaping rules are defined at a different layer; here you only need to understand that **InfluxQL reads the stored name**. Line protocol escape backslashes are not copied verbatim into queries. If the stored name is `device-id`, InfluxQL quotes the identifier as `"device-id"`.

## 3. Identifiers and Literals: Using Quotes in Their Proper Roles

### 3.1. Double Quotes for Identifiers

Use double quotes `"..."` to quote identifiers, especially when names:

- Contain characters outside ASCII letters, digits, and underscores, e.g., `"level description"`, `"temp-c"`.
- Start with a digit, e.g., `"1h"`.
- Are case-sensitive, e.g., `"pH"`.
- Collide with InfluxQL keywords, e.g., `"group"` or `"select"`.

Example:

```sql
SELECT "level description", "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
```

Simple names like `cpu` or `temperature_c` often do not require quotes, but **consistent identifier quoting** reduces errors when schemas change or names collide with keywords.

Identifiers may contain Unicode, and internal double quotes are escaped per InfluxQL identifier rules; never use single quotes to quote column names. For instance, an identifier containing a double quote escapes `"` with `\"`.

### 3.2. Single Quotes for String Literals and Timestamp Literals

Use single quotes `'...'` for:

- Tag values: `"site" = 'plant-a'`.
- String field values: `"state" = 'running'`.
- RFC3339 or date/time timestamp strings: `time >= '2026-12-07T08:00:00Z'`.

Do not put quotes around numeric or boolean values:

```sql
WHERE "temperature_c" >= 38.0
  AND "online" = true
```

If a string literal contains a single quote in its content, escape it per InfluxQL string syntax. For example, if the source state is `operator's mode`:

```sql
WHERE "state" = 'operator\'s mode'
```

### 3.3. Same Quote Characters, Different Semantics

| Syntax | InfluxQL interprets as | Right/wrong in condition |
| --- | --- | --- |
| `"location"` | Identifier named `location` | Right when naming a tag/field |
| `'santa_monica'` | String literal | Right when comparing tag/string field values |
| `"santa_monica"` | Identifier named `santa_monica` | Not a tag value |
| `38.4` | Numeric literal | Right when comparing numeric fields |
| `'38.4'` | String literal | Wrong type if the actual field is float |
| `true` | Boolean literal | Right when comparing boolean fields |
| `'true'` | String literal | Not equivalent to boolean `true` |
| `'2026-12-07T08:00:00Z'` | Timestamp literal | Right when filtering the `time` column |
| `"2026-12-07T08:00:00Z"` | Identifier | Not a timestamp literal |

A particularly dangerous bug is `"location" = "London"`. The left side is identifier `location`; the right side is also identifier `London`. To compare against the string value London, write `"location" = 'London'`. This error can produce an empty query without necessarily raising a syntax error.

### 3.4. Quoting Measurement Names and Fully Qualified Names

In InfluxDB 1.x, a measurement can be specified together with its database and retention policy:

```sql
SELECT "water_level"
FROM "NOAA_water_database"."autogen"."h2o_feet"
WHERE "location" = 'santa_monica'
```

Each name component is quoted individually. Do not wrap the entire string `"database.rp.measurement"` if you intend to specify the three hierarchical components.

When querying within the default database of the session/API, you can simply write:

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
```

In InfluxDB 2.x, InfluxQL is exposed via the v1 API compatibility layer; buckets and organizations are mapped via the corresponding configuration/request. InfluxDB 3 Core uses databases and tables; do not apply the InfluxDB 1.x retention policy model directly to 3 Core's data structure.

## 4. Tags and Fields in `SELECT` and `WHERE`

### 4.1. Selecting Fields and Tags

`SELECT` requires at least one field expression. You can add tag expressions to include labels in the output:

```sql
SELECT "temperature_c", "site", "device_id"
FROM "sensor_readings"
```

Here `temperature_c` is a field; `site` and `device_id` are tags. Use `SELECT *` to inspect all fields and tags:

```sql
SELECT *
FROM "sensor_readings"
WHERE time >= now() - 15m
```

When only a subset of columns is needed, explicitly select the required fields/tags instead of `*` to keep results readable and shrink payloads. InfluxQL does not use `GROUP BY` to group by fields; `GROUP BY` operates on tags and time intervals.

### 4.2. Tags Are Always Strings

Tag values are always strings, even when they look like numbers or booleans. Example:

```text
device_metrics,site=plant-a,device_id=pump-07 rack_number=7i,online=true
```

In the data above:

- `site` has tag value `'plant-a'`.
- `device_id` has tag value `'pump-07'`.
- `rack_number` is an integer field `7`.
- `online` is a boolean field `true`.

A tag condition uses a string literal:

```sql
WHERE "rack_number" = '7'
```

which is not equivalent to an integer field condition:

```sql
WHERE "rack_number" = 7
```

If `rack_number` is a **tag key**, use `'7'`; if it is an **integer field key**, use `7`. Never infer types solely from column names or how a dashboard displays them.

### 4.3. Fields Have Data Types

Fields can be float, integer, unsigned integer (engine-dependent), boolean, or string. Literal values in `WHERE` must match the field type; unsigned integer representation should be verified against the engine/version:

| Field type | Comparison literal | Example |
| --- | --- | --- |
| Float | Decimal number | `"temperature_c" >= 38.0` |
| Integer | Integer | `"packet_count" > 100` |
| Boolean | `true` / `false` | `"online" = true` |
| String | Single-quoted string | `"state" = 'running'` |

Do not write `"temperature_c" = '38.0'` if the field is a float; that compares against a string. Similarly, `"online" = 'true'` is not a boolean comparison. If a query returns no results, inspect the written field types and actual data before changing the filter condition.

### 4.4. Colliding Tag Key and Field Key Names

In InfluxDB, the same name can accidentally exist as both a tag and a field in legacy schemas or multi-source data. Queries then become ambiguous because the identifier could refer to either kind.

In InfluxDB 1.x/2.x, `SELECT` supports `::tag` and `::field` syntax to disambiguate the identifier kind in certain expressions:

```sql
SELECT "status"::tag, "status"::field
FROM "device_metrics"
```

Only use this syntax when the running version/engine supports it. For new schemas, it is simpler to use distinct names, e.g., tag `device_state` and field `status_message`. Avoid reusing the same key for both roles unless there is a clear compatibility requirement.

## 5. Writing `WHERE` Filter Expressions

`WHERE` accepts one or more comparison predicates. Each predicate evaluates to true or false; `AND` and `OR` combine them.

### 5.1. Comparison Operators

| Operator | Meaning | Example |
| --- | --- | --- |
| `=` | Equal | `"site" = 'plant-a'` |
| `<>` | Not equal | `"state" <> 'stopped'` |
| `!=` | Not equal, equivalent to `<>` | `"state" != 'stopped'` |
| `>` | Greater than (numeric field or time) | `"temperature_c" > 40.0` |
| `>=` | Greater than or equal | `"temperature_c" >= 38.0` |
| `<` | Less than | `"pressure_bar" < 2.0` |
| `<=` | Less than or equal | `time <= now()` |
| `=~` | Matches regular expression on string | `"device_id" =~ /^pump-/` |
| `!~` | Does not match regular expression on string | `"site" !~ /-test$/` |

Numeric comparisons `>`/`<` apply to numeric fields and timestamps; do not use them to order tag strings. Regex only applies to string values. For exact tag filtering, prefer `=` or `!=`.

### 5.2. Combining `AND`, `OR`, and Parentheses

`AND` requires all conditions to hold; `OR` requires only one condition to hold. When mixing both, **use parentheses to make your intent explicit**, rather than relying on memory of operator precedence:

```sql
SELECT "temperature_c", "state", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND ("state" = 'warning' OR "state" = 'critical')
  AND time >= now() - 1h
  AND time < now()
```

This condition selects points from plant A with state warning **or** critical in the last hour. Without parentheses:

```sql
WHERE "site" = 'plant-a'
  AND "state" = 'warning'
  OR "state" = 'critical'
```

the meaning changes: the `OR` branch is no longer scoped to the same site/time conditions as the author intended. Group predicates according to business logic and add explicit parentheses.

### 5.3. Combining Tags and Fields in the Same Expression

A practical query commonly uses tags to identify devices/locations and fields to filter measurements:

```sql
SELECT "temperature_c", "pressure_bar", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND "temperature_c" >= 38.0
  AND "pressure_bar" < 2.5
  AND time >= now() - 30m
  AND time < now()
```

Reading the predicates from top to bottom:

1. `site` and `device_id` narrow by device labels.
2. `temperature_c` and `pressure_bar` filter by measurement values.
3. `time` bounds the time span.

Predicate order does not alter logical meaning, but clear grouping lets readers quickly verify each filtering layer.

## 6. Filtering by Time

InfluxQL timestamps are accessed using the special identifier `time`. You should bound the time range in almost every query so only the needed data span is read.

### 6.1. Using RFC3339 Timestamps

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= '2015-08-18T00:00:00Z'
  AND time < '2015-08-19T00:00:00Z'
```

String timestamps must use single quotes. `Z` denotes UTC; if using another offset, write the offset explicitly to avoid timezone misunderstandings.

### 6.2. Using Unix Timestamps or Relative Time

InfluxQL supports integer Unix timestamps in nanoseconds as well as relative time expressions:

```sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time >= 1796630400000000000
  AND time < 1796634000000000000
```

Or:

```sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time >= now() - 1h
  AND time < now()
```

Duration literals consist of a number and unit written without spaces, e.g., `10s`, `5m`, `1h`, `7d`. Do not add whitespace between the number and unit. When using epoch integers, remember InfluxQL interprets integer timestamps as nanoseconds; confusing seconds with nanoseconds can push the time range far away from the actual data.

### 6.3. Using Half-Open Intervals `[start, end)`

The `time >= start AND time < end` pattern makes consecutive windows easy to stitch together:

```sql
-- Morning shift
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'

-- Afternoon shift starts right when the morning shift ends
WHERE time >= '2026-12-07T14:00:00Z'
  AND time <  '2026-12-07T22:00:00Z'
```

A point on the 14:00 boundary belongs only to the second window; it is never double-counted. This style is useful when reconciling by hour, shift, or day.

### 6.4. Do Not Use `OR` to Query Two Disjoint Time Ranges

InfluxQL does not support combining two disjoint time ranges with `OR` in the same `WHERE` clause:

```sql
-- Unsupported for fetching two disjoint ranges
WHERE
  (time >= '2026-12-07T06:00:00Z' AND time < '2026-12-07T07:00:00Z')
  OR
  (time >= '2026-12-07T18:00:00Z' AND time < '2026-12-07T19:00:00Z')
```

Instead, send **two separate queries** and merge results on the client, or use another query language that supports this query pattern. You can still use `OR` to combine tag/field predicates within a single time range.

## 7. Regular Expressions for String Tags and Fields

InfluxQL supports regex literals enclosed in forward slashes `/.../`. Use:

- `=~` to select string values matching the regex.
- `!~` to select string values not matching the regex.

Example filtering devices whose codes begin with `pump-`:

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "device_id" =~ /^pump-/
  AND time >= now() - 1h
```

Or selecting only devices pump-01 through pump-04:

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "device_id" =~ /^pump-0[1-4]$/
  AND time >= now() - 1h
```

### 7.1. Anchor Start/End to Avoid Overly Broad Matches

The regex `/pump/` matches any value containing `pump`, such as `pump-01`, `backup-pump`, or `pump-room`. If you want codes starting with pump, use `/^pump/`; if you want the exact two-digit format, use `/^pump-[0-9]{2}$/`.

Example excluding test sites:

```sql
SELECT "temperature_c", "site"
FROM "sensor_readings"
WHERE "site" !~ /-test$/
  AND time >= now() - 30m
```

InfluxQL uses Go regular expression syntax. Regexes apply to string values; do not use regex to filter numeric fields like `temperature_c` or boolean fields like `online`.

### 7.2. Regex in `SELECT` and `FROM`

In InfluxQL, regexes can also select groups of field/tag keys in `SELECT` or measurements in `FROM`:

```sql
SELECT /temperature_.*/
FROM /sensor_.*/
WHERE time >= now() - 15m
```

When using regex in `SELECT`, at least one field key must match for the query to return results; the regex can match both field and tag keys. Regex support in `SELECT`/`FROM` and metaqueries varies by engine; check the running version's support matrix before relying on it in critical dashboards.

### 7.3. Regex Is More Expensive Than Exact Comparison

Regexes are flexible but generally more expensive to evaluate than equality checks. If you already know the exact device or site, prefer:

```sql
WHERE "device_id" = 'pump-07'
```

instead of:

```sql
WHERE "device_id" =~ /^pump-07$/
```

Use regex only when pattern matching is genuinely needed, and bound the time range. With complex regexes or large datasets, measure actual latency before placing them in continuously refreshing dashboards.

## 8. Sample Queries from Sensors to Events

The examples below assume measurement `sensor_readings` has tags `site`, `device_id` and fields `temperature_c`, `pressure_bar`, `state`, `online`. Substitute names and values per your real schema.

### 8.1. Selecting Fields and Tags to Inspect

```sql
SELECT "temperature_c", "pressure_bar", "site", "device_id"
FROM "sensor_readings"
WHERE time >= now() - 15m
  AND time < now()
ORDER BY time DESC
LIMIT 100
```

The query fetches two numeric fields and two tags over the last 15 minutes, ordered newest first and capped at 100 rows.

### 8.2. Filtering Temperature Threshold for One Site

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "temperature_c" >= 38.0
  AND time >= now() - 1h
  AND time < now()
ORDER BY time DESC
```

Tag `site` narrows by location; field `temperature_c` applies the numeric threshold. If `temperature_c` was stored as a string, numeric comparisons are inappropriate; fix the ingest type or query according to the actual data type.

### 8.3. Finding Offline Devices or Abnormal Statuses

```sql
SELECT "online", "state", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND ("online" = false OR "state" = 'fault')
  AND time >= now() - 30m
  AND time < now()
ORDER BY time DESC
```

`online` is a boolean field and is compared to unquoted `false`. `state` is a string field and uses `'fault'`. If `state` is actually a tag, it still uses a string literal, but confirm the column's role before interpreting results.

### 8.4. Finding Events by Type and Severity

Suppose measurement `machine_events` has tags `site`, `machine_id`, string fields `event_type`, `severity`, and boolean field `acknowledged`:

```sql
SELECT "event_type", "severity", "acknowledged", "machine_id"
FROM "machine_events"
WHERE "site" = 'plant-a'
  AND ("severity" = 'critical' OR "severity" = 'high')
  AND "acknowledged" = false
  AND time >= now() - 24h
  AND time < now()
ORDER BY time DESC
LIMIT 500
```

Here `severity` and `event_type` are string fields, `acknowledged` is a boolean field, and `machine_id` is a tag. Conditions are explicitly grouped to fetch only unacknowledged events with high/critical severity.

### 8.5. Reading Sample NOAA Data to Practice Quoting

The sample dataset `h2o_feet` has field `water_level` and tag `location`. Query selecting water levels above 5 feet at Santa Monica:

```sql
SELECT "water_level", "location", "level description"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND "water_level" > 5.0
  AND time >= '2015-08-18T00:00:00Z'
  AND time < '2015-08-19T00:00:00Z'
```

`level description` contains a space, so the identifier must be double-quoted. `santa_monica` is a tag value, so it must be single-quoted. This is a good example for practicing both quoting roles in one query.

## 9. Common Mistakes and Fixes

| Bad query or symptom | Why it is wrong | How to fix |
| --- | --- | --- |
| `WHERE "site" = "plant-a"` returns empty | `"plant-a"` is parsed as an identifier | Write `WHERE "site" = 'plant-a'` |
| `WHERE "temperature_c" = '38.4'` returns empty | Field is float but literal is string | Write `WHERE "temperature_c" = 38.4` |
| `WHERE "online" = 'false'` does not match | `'false'` is a string, not a boolean | Write `WHERE "online" = false` |
| `WHERE site = plant-a` errors or returns empty | Unquoted tag value; hyphen may parse as minus operator | Write `WHERE "site" = 'plant-a'` |
| `SELECT 'temperature_c' FROM 'sensor_readings'` fails to select column/measurement | String literals used instead of identifiers | Write `SELECT "temperature_c" FROM "sensor_readings"` |
| `SELECT level description` syntax error | Unquoted identifier containing a space | Write `SELECT "level description"` |
| `WHERE time > "2026-12-07T08:00:00Z"` invalid | Timestamp literal requires single quotes | Write `WHERE time > '2026-12-07T08:00:00Z'` |
| Regex does not match expected data | Missing anchors or pattern does not match full string | Use `^`/`$` appropriately and test against sample values |
| Query returns too much data | Missing time range or unnecessary `SELECT *` | Bound `time`, select only required fields/tags |
| Query over two disjoint shifts returns empty | InfluxQL does not support multiple time ranges with `OR` | Send two separate queries and merge client-side |

### 9.1. Step-by-Step Debugging of an Empty Query

1. **Confirm database/measurement:** are you querying the right database, bucket/retention policy, and measurement/table?
2. **Check identifier spelling:** do field/tag/measurement names match exact casing, underscores, spaces, and punctuation?
3. **Check quotes:** double quotes for identifiers; single quotes for string/time literals.
4. **Check data types:** do string tags, string fields, numbers, and booleans use matching literals?
5. **Expand the time range carefully:** try a wider range or pick a date known to contain data; do not drop the time filter entirely in production.
6. **Remove predicates incrementally:** isolate one predicate at a time to identify which filter eliminates all results.
7. **Check regexes:** replace regex with exact match to tell whether the issue is the pattern or the data.
8. **Check version/feature support:** especially when a query runs on InfluxDB 1.x/2.x but fails on InfluxDB 3 Core.

## 10. Hands-On Practice: From Simple Queries to Combined Expressions

This lab uses InfluxDB 1.x/2.x with InfluxQL compatibility and the sample measurement `h2o_feet` or a test measurement with a similar schema. Do not write new data; run read queries only.

### Step 1 — Select All Recent Data

```sql
SELECT *
FROM "h2o_feet"
WHERE time >= now() - 1h
  AND time < now()
LIMIT 20
```

Inspect column names in the output and distinguish tags from fields. `SELECT *` is useful for initial exploration; avoid keeping it in production dashboards if only a few columns are needed.

### Step 2 — Select Field, Tag, and Filter String

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND time >= now() - 24h
  AND time < now()
```

Try changing `'santa_monica'` to `"santa_monica"` and observe the difference. Note why double quotes do not denote a string literal.

### Step 3 — Add a Numeric Condition

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND "water_level" > 5.0
  AND time >= now() - 24h
  AND time < now()
```

Compare the output when using `'5.0'` instead of `5.0`. If the field is a float, only the numeric literal matches the type.

### Step 4 — Try Regex on a Tag Value

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" =~ /^santa/
  AND time >= now() - 24h
  AND time < now()
```

Then change the regex to `/^santa_monica$/` to match the full tag value exactly. Compare with exact match `= 'santa_monica'` in terms of clarity and performance.

### Step 5 — Build Your Own Test Matrix

| Experiment | Change | Outcome to explain |
| --- | --- | --- |
| Identifier quote | Remove double quotes from `"level description"` | Why do identifiers with spaces need quotes? |
| Literal quote | Change `'santa_monica'` to `"santa_monica"` | Why is the right-hand side no longer a string literal? |
| Field type | Change `5.0` to `'5.0'` | Why cannot numeric fields be compared to strings? |
| Boolean | Compare `false` and `'false'` | How do the literal types differ? |
| Time | Try single quotes vs. double quotes on RFC3339 | Which quote style is a timestamp literal? |
| Regex | Compare `/^santa/` with `/^santa_monica$/` | Which regex matches more broadly? |
| Time range | Remove one time condition | Why does the result scope change? |

## 11. Differences Across InfluxDB Generations and Performance Notes

### 11.1. InfluxDB 1.x

InfluxDB 1.x uses the database, retention policy, and measurement model. InfluxQL is the primary query language. Identifiers, quotes, tags/fields, and `WHERE` follow the rules presented above. When querying a measurement outside the default database/retention policy, write the fully qualified path:

```sql
SELECT "water_level"
FROM "NOAA_water_database"."autogen"."h2o_feet"
WHERE "location" = 'santa_monica'
```

### 11.2. InfluxDB 2.x

InfluxDB OSS 2.x uses buckets and organizations while supporting Flux as the primary query language across many workflows. InfluxQL can still be used via the **v1 compatibility API** for legacy applications; queries are mapped to the corresponding bucket/DB and retention policy. Thus the same InfluxQL query may require bucket/organization context in the request/session.

If a dashboard or client runs InfluxQL via the compatibility API, it must still distinguish identifiers/literals and tag/field types as described above. Do not confuse InfluxQL with Flux syntax; the two languages access columns and express filters differently.

### 11.3. InfluxDB 3 Core

InfluxDB 3 Core supports both SQL and InfluxQL. InfluxQL was redesigned to work with the 3 storage engine; feature implementation is still ongoing. The data model also changed: v1-style databases and retention policies are merged into a database entity, and measurements correspond to tables. Consequently:

- Identifier and literal quoting syntax must still be written accurately.
- Some legacy metaqueries or clauses may not yet be supported.
- Do not assume every v1/v2 InfluxQL query runs identically across all Core releases.
- Check [InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) before depending on a clause, function, or metaquery in an application.

### 11.4. Habits for Clear and Efficient Queries

- **Bound time ranges:** use `time >= start AND time < end` instead of querying full history.
- **Prefer exact match:** `"site" = 'plant-a'` is clearer and generally faster than regex when the value is known.
- **Select only required columns:** replace `SELECT *` with explicit field/tag lists in dashboards and applications.
- **Quote identifiers consistently:** avoids confusion with keywords, spaces, hyphens, and casing.
- **Use matching literal types:** strings for tags/string fields; numbers for numeric fields; `true`/`false` for booleans.
- **Parenthesize OR:** makes logic explicit and prevents predicates from applying to the wrong scope.
- **Measure on the actual engine:** InfluxDB 1.x/2.x TSM and InfluxDB 3 Core differ in query engine and support level; benchmark critical queries on the exact target version.

### 11.5. Checking Schema When Unsure About Tag vs. Field

On InfluxDB 1.x/2.x, you can use metaqueries to inspect keys:

```sql
SHOW TAG KEYS FROM "sensor_readings"
SHOW FIELD KEYS FROM "sensor_readings"
```

If a name does not appear in tag keys, do not assume it is a tag; inspect field keys and actual data. On InfluxDB 3 Core, metaquery support is still evolving; check the current release's feature support before relying on these `SHOW` commands in runbooks.

## 12. Official Documentation for Verification

1. [InfluxDB 3 Core — InfluxQL quotation](https://docs.influxdata.com/influxdb3/core/reference/influxql/quoting/): distinguishes single quotes for string/timestamp literals and double quotes for identifiers.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/where/): operators, data types, time ranges, regex, and multiple-interval limitations.
3. [InfluxDB 3 Core — SELECT statement](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/): selecting fields/tags and measurement expressions.
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): support status for clauses, functions, and metaqueries by version.
5. [InfluxDB 3 Core — InfluxQL reference](https://docs.influxdata.com/influxdb3/core/reference/influxql/): identifier, literal, and language syntax model.
6. [InfluxDB OSS 2.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/spec/): identifier rules, keywords, literals, regex, and 2.x syntax.
7. [InfluxDB OSS 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): practical examples for SELECT, WHERE, tags, fields, regex, and time.
8. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): common mistakes when quoting identifiers, strings, and timestamps.

**Key takeaway:** Double quotes identify **names**; single quotes identify **string or timestamp values**. Tag values are strings, field values are typed; literals must match those types. Filter expressions should combine tags, fields, and explicit time ranges, use parentheses around `OR`, and use regex only when truly needed. When moving from InfluxDB 1.x/2.x to 3 Core, verify feature support instead of assuming all legacy syntax is available.
