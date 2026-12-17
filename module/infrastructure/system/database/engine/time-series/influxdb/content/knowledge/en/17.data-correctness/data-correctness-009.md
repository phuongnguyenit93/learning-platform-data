# Cross-Checking InfluxQL, Flux, and SQL Queries on the Same Dataset

> **Chapter:** Data Correctness  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Designing a fair cross-check among InfluxQL, Flux, and SQL on the same set of measurement points; identifying differences in result models, time ranges, grouping, aggregates, data gaps, and retrieving latest values.

## 1. Why Cross-Check on the Same Dataset?

A dashboard displays the 10-minute average temperature of each pump. The operations team migrates the system from InfluxDB 1.x to InfluxDB 2.x, and then trials InfluxDB 3.x. The same business query is rewritten in InfluxQL, Flux, and SQL. Yet the three results diverge by several rows or a few percent.

You cannot conclude one language is wrong simply by eyeballing two result tables. First verify that all three queries read the exact same set of points, the same time range, the same tags/fields, the same windowing rules, and the same gap-handling policy.

The three languages use different representation models:

- **InfluxQL:** an SQL-like language for measurements, tags, and fields; results are typically split by series and tag sets.
- **Flux:** a pipeline language; queries produce a stream of tables, where group keys dictate table splitting and `_field`/`_value` represent fields in long form.
- **InfluxDB 3 SQL:** a tabular model; measurements are queried like tables, with tags, fields, and timestamps appearing as columns.

Because of model differences, "the same dataset" means the same logical points with matching measurement/table, tag set, field values, and timestamps. It does not mean every InfluxDB version runs all three languages on the same backend:

| InfluxDB System | Commonly Used Language | Notes |
| --- | --- | --- |
| InfluxDB OSS 1.x | InfluxQL | Measurement, series, tag, field model |
| InfluxDB OSS 2.x | Flux; InfluxQL via compatibility API | Flux uses buckets; InfluxQL uses database/retention policy compatibility |
| InfluxDB 3 Core | SQL and InfluxQL | SQL queries tables; InfluxQL has v1 compatibility API; Flux is not an InfluxDB 3 query language |

Accordingly, this lesson compares the semantics of the same logical dataset across three query approaches. When testing on separate servers, load/migrate identical data and verify retention, schema, and timestamps before comparing results.

## 2. Standardizing the Test Dataset

### 2.1. Business Schema Used Throughout

Use a pump sensor measurement/table:

| Component | Name | Role | Example |
| --- | --- | --- | --- |
| Measurement / table | `sensor_readings` | Sensor data group | `sensor_readings` |
| Tag | `site` | Plant | `plant-a` |
| Tag | `device_id` | Device | `pump-07` |
| Field | `temperature_c` | Temperature °C | 38.4 |
| Field | `pressure_bar` | Pressure bar | 2.1 |
| Timestamp | `time` | Measurement time | `2026-12-07T08:00:00Z` |

Tags are string identifying dimensions; fields are typed measured values. In InfluxDB 3 SQL, both tags and fields are accessed as columns, though their data types and schema roles remain distinct.

### 2.2. A Sample Point Set

The rows below represent logical points written into the same measurement with the same tag schema:

| time (UTC) | site | device_id | temperature_c | pressure_bar |
| --- | --- | --- | ---: | ---: |
| 08:00:00Z | plant-a | pump-07 | 38.4 | 2.1 |
| 08:10:00Z | plant-a | pump-07 | 39.2 | 2.0 |
| 08:20:00Z | plant-a | pump-07 | 41.0 | 1.9 |
| 08:00:00Z | plant-a | pump-08 | 36.5 | 2.4 |
| 08:10:00Z | plant-a | pump-08 | 37.1 | 2.3 |
| 08:20:00Z | plant-a | pump-08 | 37.8 | 2.2 |
| 08:00:00Z | plant-b | pump-11 | 35.0 | 2.8 |
| 08:10:00Z | plant-b | pump-11 | 35.5 | 2.7 |

To make cross-checks repeatable, use the exact same fixed timestamps in your test environment; avoid `now()` if the three systems run at different times. In subsequent examples, the shared window is:

```text
start = 2026-12-07T08:00:00Z  (inclusive)
stop  = 2026-12-07T08:30:00Z  (exclusive)
site  = plant-a
```

The query scope comprises 6 points, 2 devices, and 3 timestamps. Points exactly at `start` are included; points exactly at `stop` are excluded. Using half-open `[start, stop)` prevents adjacent windows from double-counting boundary points.

### 2.3. Conditions for Two Data Copies to Be Considered Equivalent

Before running queries, confirm:

1. Same measurement/table and same tag set (`site`, `device_id`).
2. Same field keys and data types; do not convert integer to float or string during import.
3. Same absolute UTC timestamps, without timezone drift or precision rounding.
4. Same points missing fields; do not fill 0 into one copy.
5. Same duplicate-point handling and retention policies.
6. Same time range and start/stop boundary rules.

If one copy has extra points, missing fields, or different retention, comparing query results ceases to be a test of language semantics.

## 3. How the Same Point Is Represented in Three Models

### 3.1. InfluxQL: Measurement, Tag Set, and Field Set

A logical InfluxDB point consists of measurement, tag set, field set, and timestamp. InfluxQL queries a measurement using tags in predicates or `GROUP BY`; fields are selected in `SELECT` and passed to aggregate functions.

```sql
SELECT "temperature_c", "pressure_bar"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
```

InfluxQL results are typically partitioned by series/tag set. Tags may appear as series metadata rather than columns repeated on every row in the display. When exporting JSON/CSV for comparison, preserve series tags so the `site + device_id` key can be reconstructed.

### 3.2. Flux: One Field Value per Row in a Stream

When reading a bucket, Flux represents fields using two system columns:

- `_field`: field name, e.g., `temperature_c`.
- `_value`: field value at `_time`.

Tags such as `site` and `device_id` appear as tag columns in records. Queries usually start with `from()` and `range()`:

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r.device_id == "pump-07"
    )
```

When querying multiple fields, each field typically produces separate rows/tables by group key. To build a wide table matching the SQL example, use `pivot()` with `_field` as column names and `_value` as values.

### 3.3. InfluxDB 3 SQL: Measurements Queried as Tables

In InfluxDB 3 SQL, table `sensor_readings` has columns `time`, `site`, `device_id`, `temperature_c`, `pressure_bar`. Querying with the same filter:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    pressure_bar
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'pump-07'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
ORDER BY time;
```

SQL returns a row set with the columns listed in `SELECT`. No `pivot()` is needed because fields are already columns in the table model.

### 3.4. Result Mapping Table

| Meaning | InfluxQL | Flux | InfluxDB 3 SQL |
| --- | --- | --- | --- |
| Measurement | `FROM "sensor_readings"` | `r._measurement` | `FROM sensor_readings` |
| Timestamp | `time` | `_time` | `time` |
| Tag `site` | Tag in series/predicate | `r.site` | `site` |
| Tag `device_id` | Tag in series/predicate | `r.device_id` | `device_id` |
| Field name | Field key in `SELECT` | `_field` | Field column name |
| Field value | Field name in output | `_value` | Field column value |
| Source | Database/retention policy + measurement | Bucket + measurement | Database + table |

Do not compare output column names literally without applying this mapping. For instance, `temperature_c` in SQL corresponds to the `_field = "temperature_c"` and `_value` pair in Flux.

## 4. Cross-Checking Raw Queries Over the Same Time Range

### 4.1. InfluxQL

```sql
SELECT "temperature_c", "pressure_bar"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY "device_id"
```

`GROUP BY "device_id"` splits results by device tag set. There is no need to group by field; InfluxQL does not support `GROUP BY` on fields.

### 4.2. Flux

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a"
    )
    |> filter(fn: (r) =>
        r._field == "temperature_c" or
        r._field == "pressure_bar"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> keep(columns: [
        "_time", "site", "device_id",
        "temperature_c", "pressure_bar",
    ])
    |> sort(columns: ["_time", "device_id"])
```

`range()` includes `start` and excludes `stop`. `pivot()` transforms long form to wide form so both fields compare directly against SQL columns. The tag set remains crucial for identifying rows; never drop `site` or `device_id` if timestamps can match across devices.

### 4.3. InfluxDB 3 SQL

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    pressure_bar
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
ORDER BY time, device_id;
```

### 4.4. Expected Logical Result

After normalizing series/tables to a common schema, all three approaches must represent these six rows:

| time | device_id | temperature_c | pressure_bar |
| --- | --- | ---: | ---: |
| 08:00:00Z | pump-07 | 38.4 | 2.1 |
| 08:10:00Z | pump-07 | 39.2 | 2.0 |
| 08:20:00Z | pump-07 | 41.0 | 1.9 |
| 08:00:00Z | pump-08 | 36.5 | 2.4 |
| 08:10:00Z | pump-08 | 37.1 | 2.3 |
| 08:20:00Z | pump-08 | 37.8 | 2.2 |

Display ordering may vary if queries omit `ORDER BY`/`sort()`. For exact comparison, sort by stable key `site`, `device_id`, `time`, then compare each value after normalizing data types and timestamps.

## 5. Cross-Checking Aggregates by Tag and Time Window

A common requirement is computing the 10-minute average temperature for each device at `plant-a`. All three queries must share the exact same:

- Numeric field `temperature_c`.
- Tag filter `site = plant-a`.
- Device group key `device_id`.
- 10-minute windows aligned to UTC/Unix epoch.
- Input range `[08:00, 08:30)`.
- Policy of not generating rows for empty windows.

### 5.1. InfluxQL: GROUP BY time() and Tag

```sql
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY time(10m), "device_id"
fill(none)
```

`GROUP BY time(10m)` bins points into 10-minute buckets; `device_id` splits results by tag. InfluxQL does not support `GROUP BY` on fields. Returned timestamps mark bucket starts, not individual raw point timestamps.

### 5.2. Flux: aggregateWindow with Explicit timeSrc

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 10m,
        offset: 0s,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
        timeDst: "_time",
    )
    |> keep(columns: ["_time", "site", "device_id", "_value"])
    |> sort(columns: ["_time", "device_id"])
```

`aggregateWindow()` requires `_start` and `_stop` created by `range()`. By default `timeSrc` is `_stop`; this comparison sets `timeSrc: "_start"` so output timestamps match the bucket-start labels of InfluxQL and `DATE_BIN`. `createEmpty: false` drops empty windows, matching `fill(none)` in the InfluxQL example.

### 5.3. InfluxDB 3 SQL: DATE_BIN and GROUP BY

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01 00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temp
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
```

`DATE_BIN()` maps each timestamp to the nearest bucket start relative to the specified origin. Here the origin is UTC Unix epoch, matching the bucket alignment of the previous two examples. `GROUP BY` produces one row per `window_start`, `device_id` pair.

### 5.4. Expected Logical Result

On the sample point set, the aggregated result is:

| window_start | device_id | mean_temp |
| --- | --- | ---: |
| 08:00:00Z | pump-07 | 38.4 |
| 08:10:00Z | pump-07 | 39.2 |
| 08:20:00Z | pump-07 | 41.0 |
| 08:00:00Z | pump-08 | 36.5 |
| 08:10:00Z | pump-08 | 37.1 |
| 08:20:00Z | pump-08 | 37.8 |

In this fixture each device has one point per bucket, so the average equals the point value. When multiple points share a bucket, `MEAN`, `mean()`, and `AVG` must evaluate over the exact same non-null values. To verify sample counts, also run `COUNT(field)`, `count()` after field filtering, and `COUNT(field)` respectively; do not compare `COUNT(*)` against field counts if data contains nulls/absent fields.

### 5.5. Bucket Alignment Is Part of Semantics

Not only the `WHERE` span determines results. Bucket boundaries matter too:

- InfluxQL `time(10m)` aligns to preset time boundaries, with optional offset if shifts start off-epoch.
- Flux `aggregateWindow()` takes `every`, `period`, `offset`, `timeSrc`, `timeDst`; default `timeSrc` is `_stop`.
- SQL `DATE_BIN()` uses origin to anchor buckets; if omitted, the default origin may not match the business anchor intended.

If one query uses 08:00–08:10 buckets and another uses 08:05–08:15, averages differ even when reading identical data and identical `WHERE`. When cross-checking, document `every`, offset/origin, timezone, and representative bucket timestamps.

## 6. Post-Aggregate Filtering: HAVING, filter, and Subqueries

Next business requirement: show only buckets with average temperature above 38 °C.

### 6.1. InfluxQL: Use a Subquery Instead of HAVING

InfluxQL lacks a `HAVING` clause. Aggregate inside a subquery, then filter the aggregated field in the outer query:

```sql
SELECT "mean_temp"
FROM (
    SELECT MEAN("temperature_c") AS "mean_temp"
    FROM "sensor_readings"
    WHERE "site" = 'plant-a'
      AND time >= '2026-12-07T08:00:00Z'
      AND time <  '2026-12-07T08:30:00Z'
    GROUP BY time(10m), "device_id"
    fill(none)
)
WHERE "mean_temp" > 38.0
```

The subquery executes first; the outer query filters aggregated results. Tag `device_id` remains a series dimension of the output. When extracting device IDs, preserve/read series tags in the response rather than assuming they are ordinary fields.

### 6.2. Flux: filter After aggregateWindow

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 10m,
        offset: 0s,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> filter(fn: (r) => r._value > 38.0)
```

The predicate applies after `aggregateWindow()`, so `r._value` is now the bucket's average rather than individual point temperatures. Placing the filter before aggregation would exclude points below 38 °C before averaging, answering a different business question.

### 6.3. SQL: HAVING on Aggregates

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01 00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temp
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
GROUP BY window_start, device_id
HAVING AVG(temperature_c) > 38.0
ORDER BY window_start, device_id;
```

`WHERE` filters input measurement points; `HAVING` filters groups after `AVG()` has been calculated. To match semantics in Flux, the `_value` filter must come after aggregation; to match in InfluxQL, the outer query must filter the aggregated alias, not the raw field.

### 6.4. Trap: Filtering Before vs. After Aggregation

Suppose a bucket has three temperature points: `36`, `40`, `42`. The true average is `39.33`. Filtering individual points `temperature_c > 38` before aggregating changes the average to `41`. These two results answer two distinct questions:

- **Did the average of all points in the bucket exceed 38?** Aggregate first, filter after.
- **What is the average of points that individually exceeded 38?** Filter first, aggregate after.

When cross-checking all three languages, filter placement must match at the exact same logical stage.

## 7. Data Gaps, NULL, and Fill

Having no points in a window does not mean the measured value is 0. The three engines have different ways of representing and filling gaps; if unaligned, dashboards can show discrepancies even when underlying points match.

### 7.1. InfluxQL fill()

In `GROUP BY time()`, InfluxQL defaults to returning empty bucket timestamps with null values. Options include:

| Syntax | Behavior |
| --- | --- |
| Omit `fill()` or `fill(null)` | Returns bucket timestamp and null value |
| `fill(none)` | Drops empty buckets from results |
| `fill(0)` | Assigns 0 to empty buckets |
| `fill(previous)` | Carries the previous bucket's value |
| `fill(linear)` | Linearly interpolates between neighboring points |

Never choose `fill(0)` just to eliminate nulls from a table. For temperature or pressure, 0 is a meaningful measurement, not a symbol for "no data".

### 7.2. Flux fill() and Empty Windows

Flux separates two concepts:

- `aggregateWindow(createEmpty: ...)` controls whether empty tables are retained for windows without data.
- `fill()` replaces null values in existing rows; it does not automatically create rows for windows that have zero records.

Example replacing existing nulls with the previous value:

```flux
data
    |> fill(usePrevious: true)
```

Example replacing nulls with 0:

```flux
data
    |> fill(value: 0.0)
```

Replacement values must match column types. For a fair baseline comparison with InfluxQL `fill(none)` and SQL grouping only populated buckets, set `createEmpty: false` in `aggregateWindow()` and omit fill steps.

### 7.3. SQL: Empty Buckets Do Not Generate Rows Automatically

SQL with `GROUP BY DATE_BIN(...)` creates groups only from rows present in the input. A bucket without any points normally produces no output row. SQL does not fabricate a bucket sequence merely because a query specifies a time range.

If one row per bucket is required including empty buckets, build a time spine/calendar and `LEFT JOIN` aggregated data, or handle gap-filling at the application layer (or use gap-fill functions). When doing so, define UTC anchor generation, half-open intervals, and null/zero/previous handling explicitly.

### 7.4. Default Cross-Check Rule

To avoid mixing gap-filling logic into baseline parity checks:

1. InfluxQL uses `fill(none)`.
2. Flux uses `aggregateWindow(createEmpty: false)`.
3. SQL uses `DATE_BIN` + `GROUP BY` on existing points, without generating a time spine.

Once baseline results match, test a specific fill policy and compare results under that policy. Never compare `fill(0)` against unfilled Flux/SQL and conclude engines disagree on data.

## 8. Cross-Checking Latest Value of a Field

This is an easily misunderstood comparison. In this example, consider only `temperature_c` and only points with values inside the same time range. The question is "what is the latest recorded temperature for each device and at what timestamp?".

### 8.1. InfluxQL: LAST(field) by Tag

```sql
SELECT LAST("temperature_c")
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY "device_id"
```

`LAST("temperature_c")` returns the field value with the newest timestamp in each series. The output carries the selected timestamp; `device_id` remains the series-splitting tag.

### 8.2. Flux: Filter One Field Then last() per Table

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device_id"])
    |> sort(columns: ["_time"])
    |> last()
    |> keep(columns: ["_time", "site", "device_id", "_value"])
```

`last()` returns the final non-null row of each input table. Here the query filters to one field first and groups by site/device, so each table represents one device's temperature series. `sort()` ensures clear ordering before selecting the last row.

### 8.3. InfluxDB 3 SQL: selector_last()

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_time,
    selector_last(temperature_c, time)['value'] AS latest_temperature
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site, device_id
ORDER BY site, device_id;
```

The selector returns a struct containing the timestamp and value of the selected row. Use bracket notation to extract both fields. `temperature_c IS NOT NULL` ensures the comparison inspects only rows carrying a value for that field.

### 8.4. Expected Logical Result

| site | device_id | latest_time | latest_temperature |
| --- | --- | --- | ---: |
| plant-a | pump-07 | 08:20:00Z | 41.0 |
| plant-a | pump-08 | 08:20:00Z | 37.8 |

If a device has no temperature points in the range, that device does not appear in any of the three results above. Never fabricate a 0 value for an absent device.

### 8.5. Latest Field Does Not Mean Latest Complete Point

Suppose temperature was recorded at 08:20 while pressure was updated only at 08:10. `LAST(temperature_c)` and `LAST(pressure_bar)` can return different timestamps; Flux `last()` after single-field filtering also picks per-series; `selector_last()` likewise picks the timestamp of the passed field.

If the question is "the last value of each field", separate timestamps are right. If the question is "all fields from the single newest point", check how data is written:

- If all fields are always written at the same timestamp, you can inspect the newest row/point.
- If fields update independently, do not stitch different latest fields into a synthetic point sharing a single timestamp.
- If a consistent state snapshot is needed, design ingestion to write complete snapshots or attach a shared snapshot key/version.

## 9. Timestamps, Precision, and Timezones

### 9.1. Compare Instants, Not Display Strings

InfluxDB stores timestamps at nanosecond precision. InfluxDB 3 SQL represents `TIMESTAMP` in nanoseconds; InfluxQL accepts RFC3339 or Unix timestamps and the API allows choosing output epoch precision; Flux uses the `time` type and usually formats as RFC3339 UTC.

These two strings refer to the exact same instant with different formatting:

```text
2026-12-07T08:00:00Z
2026-12-07T15:00:00+07:00
```

When cross-checking, normalize everything to UTC or Unix nanoseconds before comparing. Do not treat string differences as different instants if only timezone offsets differ.

### 9.2. Write Precision and Display Precision

InfluxDB can ingest integer timestamps with `s`, `ms`, `us`, or `ns` precision depending on the write API. Data is normalized on storage; InfluxDB 1.x stores timestamps in nanoseconds and outputs may trim trailing zeros, so original write precision cannot be reverse-engineered purely from returned timestamp strings.

For comparison:

1. Use the exact same absolute instants when writing data.
2. If using integer timestamps, document units explicitly in the API call and fixture.
3. Do not round one engine's timestamps to milliseconds and compare against another engine at nanoseconds.
4. Normalize outputs to the same precision before diffing.

### 9.3. UTC vs. Local Time

InfluxDB stores instants in UTC. Local offsets are a display/interpretation convention and should not alter the queried instant. Use `Z` or explicit offsets in timestamp literals. If dashboards display Vietnam time (UTC+7), convert at the presentation layer or use appropriate timezone functions while keeping identical instants in filter predicates.

### 9.4. Half-Open Intervals and Bucket Boundaries

Standardize time ranges to `[start, stop)`:

```text
time >= start AND time < stop
```

Flux `range()` includes start and excludes stop. SQL uses the same operators. InfluxQL can also use `< stop`; avoid using `<= stop` in one query and `< stop` in another because boundary points will appear in only one result.

For aggregates, output timestamps are usually bucket labels rather than raw point timestamps. Compare both aggregate values and bucket labels; do not confuse `window_start` with the timestamp of the last point inside the window.

## 10. Data Differences That Can Invalidate a Cross-Check

### 10.1. Tags and Fields Are Not the Same Kind of Dimension

| Topic | InfluxQL | Flux | InfluxDB 3 SQL |
| --- | --- | --- | --- |
| Tag | String, usually series dimension; filtered in `WHERE`, grouped via `GROUP BY` | Tag column, usually in group key; filtered via `filter()`, regrouped via `group()` | String tag column; filtered and `GROUP BY` like columns |
| Field | Typed measured value; used in `SELECT` and aggregates | Unrolled into `_field` + `_value`; each field usually forms its own table/group | Typed field column; used directly in `SELECT`, `WHERE`, aggregates |
| Group by tag | `GROUP BY tag` | Group key / `group()` | `GROUP BY tag` |
| Group by field | `GROUP BY` does not support fields | Can include `_field` in group key | Can `GROUP BY` field column if type and purpose allow |

If a Flux query filters `temperature_c` while a SQL query fails to filter on the corresponding field column, the two queries process different datasets. If InfluxQL runs `GROUP BY device_id` while Flux groups by both `device_id` and `_field`, differing table counts are normal; align grouping granularity before comparing results.

### 10.2. Tags in InfluxQL Results Can Appear as Series Metadata

InfluxQL returns results grouped by series. In CLI output, tags often appear in series headers/metadata. Flux and SQL usually present tags as columns in records/rows. A comparison script that reads rows while ignoring series tag metadata can accidentally merge points from different devices sharing timestamps.

Before diffing, construct a canonical key:

```text
(measurement, site, device_id, time, field)
```

For wide-format results, the row key is typically:

```text
(measurement, site, device_id, time)
```

### 10.3. Absent Fields Are Not Zero Fields

A point may omit `pressure_bar`. When it does:

- InfluxQL has no field value to return at that point; queries for that field may omit the row altogether.
- Flux has no `_field = "pressure_bar"` record at that timestamp; `fill()` does not generate records for non-existent fields.
- SQL may represent that field column as `NULL` on the row carrying other fields, depending on how the table is populated and queried.

Never automatically replace absent values with 0 when importing to another engine. If business rules require "not measured" to be explicit, keep null/missing or add a data quality column; use 0 only when 0 is actually measured.

### 10.4. Field Types Must Be Preserved

Numeric fields can be sent as integers or floats. Line protocol marks integers with the `i` suffix; omitting the suffix parses numeric values as floats. When importing/migrating:

- Do not cast all numbers to strings for export convenience.
- Do not cast integers to floats if exact comparison or downstream logic depends on type.
- Do not allow the same field to have differing types across shards/copies.
- In SQL, inspect column types via schema metadata rather than eyeballing formatted values.

If one engine outputs `38` and another outputs `38.0`, numeric values may compare equal while schemas/types differ. Verification checks must separate value comparison from type comparison.

### 10.5. Duplicate Points and Rewrites at the Same Timestamp

A point is identified by measurement/table, tag set, and timestamp. If the same key is ingested multiple times, merge/overwrite behavior can vary by generation:

- InfluxDB 1.x documents that field sets of duplicate points merge; when the same field is rewritten, the new value overwrites the old value.
- InfluxDB 3 Core warns that duplicate-point overwrites are non-deterministic; when multiple writes with the same measurement, tag set, and timestamp are flushed/compacted, queries may observe any of those versions.

Therefore, never construct a test fixture by rewriting the same point with different values and expecting all three engines to pick the same value. Use unique timestamps per measurement or an append-only model with version/change timestamps. Eliminate non-deterministic duplicates before running parity checks.

### 10.6. Retention and Storage Duration

InfluxQL 1.x has databases/retention policies; InfluxDB 2.x uses buckets with retention; InfluxDB 3 uses databases/tables with dedicated retention settings. On the exact same query, an environment that already purged old data returns fewer rows. Document:

- source retention;
- requested time range;
- actual surviving time range;
- whether downsampling/continuous queries/tasks have replaced raw data.

Never compare a "24-hour" query if one source no longer retains 24 hours of data.

## 11. Matrix of Semantic Differences to Control

| Item | InfluxQL | Flux | InfluxDB 3 SQL | Comparison Rule |
| --- | --- | --- | --- | --- |
| Time bounds | `WHERE time ...` | `range(start, stop)` | `WHERE time ...` | Use identical UTC instants and `[start, stop)` |
| Measurement/table | `FROM measurement` | `r._measurement` | `FROM table` | Map to the exact same measurement |
| Tag filter | `WHERE tag='x'` | `filter(r.tag == "x")` | `WHERE tag='x'` | Same tag key/value |
| Field filter | Field key in SELECT/WHERE | `_field` and `_value` | Field column | Filter same field and same type |
| Group by tag | `GROUP BY tag` | Group key / `group()` | `GROUP BY tag` | Same grouping granularity |
| Group by field | Not supported | Can group by `_field` | Can group by field column | Do not include field in one engine's grouping and omit in another |
| Time bucket | `GROUP BY time(10m)` | `aggregateWindow(every: 10m)` | `DATE_BIN(INTERVAL '10 minutes', time, origin)` | Same length, offset/origin, and bucket label |
| Aggregate time label | Bucket start in `GROUP BY time()` | Defaults to `_stop`; set `timeSrc: "_start"` to match | `DATE_BIN` returns bucket start | Compare identical representative timestamp |
| Post-aggregate filter | Subquery in FROM (no HAVING) | `filter()` after aggregate | `HAVING` | Place condition at the same stage |
| Empty windows | `fill()` | `createEmpty` and/or null handling | Requires time spine (or gapfill) to generate empty rows | Pick identical gap policy |
| Latest field | `LAST(field)` | `last()` after filtering field | `selector_last(field, time)` | Same field, time range, null policy |
| Result order | Unspecified without ORDER BY | `sort()` when needed | `ORDER BY` | Sort by stable key before diffing |
| Output timestamp | RFC3339 or epoch precision per API | Time value, typically UTC | Nanosecond TIMESTAMP | Normalize to UTC/ns |

## 12. Repeatable Cross-Check Workflow

### 12.1. Before Execution

1. Record the InfluxDB version and query language for each environment.
2. Specify sources: database/retention policy, bucket, or database/table.
3. Lock schema: measurement, tag keys, field keys, and field types.
4. Prepare an immutable fixture or point-in-time snapshot.
5. Lock UTC time range with inclusive start and exclusive stop.
6. Lock window interval, offset/origin, fill policy, and latest selection rules.

### 12.2. When Running Each Query

1. Run raw queries first, without aggregation.
2. Export both tag/series metadata and field values.
3. Normalize outputs to the same wide schema or long-format tuples.
4. Run aggregates with identical fields, group dimensions, and time buckets.
5. Run queries with post-aggregate filters.
6. Run selector/latest queries on identical fields and time ranges.
7. Save query text, execution duration, row counts, and result payloads.

### 12.3. When Diffing Results

Normalize before comparing:

- Timestamps to UTC nanoseconds.
- Tag/field keys to consistent logical names.
- Tag strings preserving case sensitivity.
- Numbers using a uniform tolerance rule; do not round prior to comparing.
- Null/missing distinguished from zero and empty string.
- Rows sorted by measurement, tag set, time, and field.

Classify discrepancies into:

1. **Missing/extra rows:** differing point sets or time ranges.
2. **Tag/series mismatch:** dropped tag metadata or wrong group keys.
3. **Timestamp mismatch:** timezone, precision, range boundary, or bucket alignment.
4. **Value mismatch:** field type, fill, filter stage, aggregate, or duplicate points.
5. **Ordering mismatch:** missing sort/order, though row sets and values still match.

## 13. Lab Exercise: Cross-Checking Three Queries on a Sensor Fixture

The lab uses the fixture from Section 2. Run on the corresponding three environments or verified data copies. All queries are read-only.

### Step 1 — Cross-Check Raw Queries

Run the three queries in Section 4. Normalize results into the six rows for `plant-a`. Verify:

- Exactly two devices exist.
- Each device has three timestamps.
- Start timestamp is included and stop is excluded.
- Temperature and pressure fields are not swapped.

### Step 2 — Cross-Check 10-Minute Aggregates

Run the three queries in Section 5. Set InfluxQL `fill(none)`, Flux `createEmpty: false`, and SQL without a time spine. Confirm all bucket labels are UTC window starts and average values match.

### Step 3 — Cross-Check Post-Aggregate Filtering

Run the queries in Section 6 to keep buckets with mean temperature above 38 °C. Verify the filter applies after computing mean across all three engines. Intentionally move the filter before aggregation to observe how results change and explain why.

### Step 4 — Cross-Check Latest Field

Run the queries in Section 8 for `temperature_c`. Compare timestamps and values per `device_id`. Then try `pressure_bar`; if fields were written with staggered timestamps, explain why latest timestamps can differ.

### Step 5 — Simulate Missing Data

Create a separate test fixture in your lab environment, omitting the `pressure_bar` field at one timestamp. Observe the difference between missing records in Flux/InfluxQL and null in SQL. Do not fill 0 automatically. Re-run under each fill policy and document expected results.

### Step 6 — Parity Report

Build a table for each query:

| Query | InfluxQL Row Count | Flux Row Count | SQL Row Count | Values Match? | Discrepancy/Explanation |
| --- | ---: | ---: | ---: | --- | --- |
| Raw points |  |  |  |  |  |
| Mean per 10m |  |  |  |  |  |
| Mean > 38 |  |  |  |  |  |
| Latest temperature |  |  |  |  |  |
| Missing pressure |  |  |  |  |  |

Do not mark `PASS` merely because row counts match. Compare keys, timestamps, values, nulls, and data types.

## 14. Version Differences and Compatibility Limits

### 14.1. InfluxQL 1.x and Compatibility APIs

InfluxQL is designed around measurements, tags, fields, and series. InfluxDB 2.x supports InfluxQL via a v1 compatibility API using database/retention policy mapping configuration. InfluxDB 3 also offers a v1-compatible InfluxQL API, though one should not assume every OSS 1.x behavior or feature exists identically across every 3.x product.

### 14.2. Flux on InfluxDB 2.x

Flux uses buckets and table-stream pipelines. `group()` alters group keys, while `aggregateWindow()` creates windows and exposes parameters controlling output timestamps. Flux is not an officially supported query language for InfluxDB 3; when migrating to 3.x, translate logic into SQL or InfluxQL according to product capabilities.

### 14.3. SQL on InfluxDB 3

InfluxDB 3 SQL is built on Apache Arrow DataFusion. Measurements are queried as tables; tags, fields, and timestamps appear as columns. SQL supports `GROUP BY`, `HAVING`, `DATE_BIN`, selectors, and relational operations. An InfluxDB 3 SQL query cannot be copied verbatim to InfluxDB 1.x.

### 14.4. Do Not Conflate Products and Versions

Before declaring parity, document OSS/Enterprise/Cloud edition, server version, and API used. Certain limits on time ranges, retention, functions, and compatibility APIs are product-specific. If a query fails syntax validation, verify feature support for that version before treating it as a data discrepancy.

## 15. Official References for Verification

1. [InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): measurements, tags, fields, WHERE, GROUP BY tag/time, and fill.
2. [InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/): aggregates/selectors, LAST(), returned timestamps, and fill behavior.
3. [Flux aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/): windows, createEmpty, timeSrc/timeDst, and _start/_stop requirements.
4. [Flux group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/): group keys and the fact that group() does not guarantee sort order.
5. [Flux last()](https://docs.influxdata.com/flux/v0/stdlib/universe/last/): final non-null row in each input table.
6. [Flux fill()](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): filling existing nulls and the limitation of not generating empty time windows.
7. [InfluxDB 3 SQL WHERE](https://docs.influxdata.com/influxdb3/core/reference/sql/where/): filtering tags, fields, and time ranges in SQL.
8. [InfluxDB 3 SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): data types and nanosecond timestamps.
9. [InfluxDB 3 DATE_BIN/time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): bucket alignment and origin.
10. [InfluxDB 3 SQL selectors](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/): selectors returning both timestamp and value.
11. [InfluxDB line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, tag set, field set, and duplicate point behavior.
12. [InfluxDB 3 query languages](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL and the status of Flux across product generations.

**Key Takeaway:** You can conclude that InfluxQL, Flux, and SQL produce equivalent results only after aligning identical data points, tag sets, field types, timestamps, time ranges, bucket alignment, filter stages, and gap policies. InfluxQL splits results by series; Flux splits streams by group keys; SQL returns column-based tables. Compare semantics and data keys before comparing row counts or display formatting.
