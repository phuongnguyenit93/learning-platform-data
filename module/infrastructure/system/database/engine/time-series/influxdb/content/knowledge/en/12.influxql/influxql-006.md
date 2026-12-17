# Selector Functions: FIRST, LAST, TOP, BOTTOM, and Timestamp Semantics

> **Chapter: InfluxQL.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, helping you organize and query time-series data for metrics, sensors, and events. It focuses on four InfluxQL **selector functions**: `FIRST()`, `LAST()`, `TOP()`, and `BOTTOM()`. The goal is to select the right points by time or by value, understand how the functions group data and return timestamps, and avoid confusing an aggregation window timestamp with the original measurement time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish selector functions from aggregate functions like `MEAN()`, `MIN()`, and `MAX()`.
2. Use `FIRST()` to find the earliest value by timestamp and `LAST()` to find the latest value.
3. Use `TOP()` and `BOTTOM()` to select the N largest/smallest values, and understand data-type limits and grouping.
4. Distinguish the syntax forms `TOP(field, N)`, `TOP(field, tag, N)`, and `TOP(field, N), tag`.
5. Explain the difference between original point timestamps and window-start timestamps when using `GROUP BY time()`.
6. Use `WHERE time`, `GROUP BY`, and `ORDER BY time` for their proper purposes.
7. Avoid misinterpreting results when points are missing, values tie, wildcards are used, or results are written via `INTO`.
8. Check selector support by InfluxDB version, especially when running InfluxQL on InfluxDB 3 Core.

## 2. What Is a Selector Function?

A selector function chooses one or more **existing field values** based on a selection criterion. Unlike an aggregate function that computes a derived value from multiple points, a selector returns the value of a selected point and typically provides a timestamp related to that point.

| Group | Function | Question answered |
|---|---|---|
| Time-based selector | `FIRST(field)` | What is the earliest value by timestamp? |
| Time-based selector | `LAST(field)` | What is the most recent value by timestamp? |
| Rank-based selector | `TOP(field, N)` | What are the N largest values? |
| Rank-based selector | `BOTTOM(field, N)` | What are the N smallest values? |
| Aggregate | `MEAN(field)` | What is the average of the values? |
| Aggregate | `MIN(field)` / `MAX(field)` | What is the minimum/maximum value? |

For example, sensor temperature data might be:

| UTC Timestamp | device_id | temperature_c |
|---|---|---:|
| 2026-12-07T09:00:00Z | s01 | 27.2 |
| 2026-12-07T09:05:00Z | s01 | 28.4 |
| 2026-12-07T09:10:00Z | s01 | 27.9 |
| 2026-12-07T09:15:00Z | s01 | 30.1 |
| 2026-12-07T09:20:00Z | s01 | 29.0 |
| 2026-12-07T09:25:00Z | s01 | 26.8 |

- `FIRST("temperature_c")` selects 27.2 at 09:00.
- `LAST("temperature_c")` selects 26.8 at 09:25.
- `TOP("temperature_c", 2)` selects 30.1 and 29.0.
- `BOTTOM("temperature_c", 2)` selects 26.8 and 27.2.

Key point: **FIRST/LAST select by time; TOP/BOTTOM select by field value**. The largest value is not necessarily the newest value.

## 3. Sample Data and How InfluxQL Groups Data

Examples in this lesson use measurement `sensor_temperature` with tags `site`, `device_id`, and field `temperature_c`.

```text
sensor_temperature,site=hcm,device_id=s01 temperature_c=27.2 1796634000000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=28.4 1796634300000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=27.9 1796634600000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=30.1 1796634900000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=29.0 1796635200000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=26.8 1796635500000000000

sensor_temperature,site=hcm,device_id=s02 temperature_c=22.4 1796634000000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.9 1796634300000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=23.1 1796634600000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.6 1796634900000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=23.5 1796635200000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.7 1796635500000000000
```

Each combination of measurement and tag set identifies a series. When querying without `GROUP BY` on tags, InfluxQL may select across matching points in the query scope. When you need separate results per device, group by the identifying tags:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "site", "device_id"
```

Here each `site, device_id` group gets its own LAST result. If you group by an incomplete tag set, series sharing values on the chosen tags can be merged; pick tag groups matching your analysis. `GROUP BY *` groups by all tag keys in the measurement.

## 4. FIRST(): Retrieving the Earliest Value by Timestamp

### 4.1. Syntax and Data Types

Basic syntax:

```sql
SELECT FIRST("field_key")
FROM "measurement"
WHERE ...
```

Common valid forms:

| Form | Meaning |
|---|---|
| `FIRST("temperature_c")` | Earliest value of one field. |
| `FIRST(/temp/)` | Earliest value for each field key matching the regex. |
| `FIRST(*)` | First value for each field in the measurement. |
| `FIRST("temperature_c"), "device_id"` | Selects the first field value and returns the associated tag. |

`FIRST()` supports **all field value types** supported by InfluxDB, including numbers, booleans, and strings. This is useful when you need the initial state or string status code, not only numeric readings.

### 4.2. Example Finding the First Sample of a Sensor

```sql
SELECT FIRST("temperature_c"), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
```

Expected result:

| time | first | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:00:00Z | 27.2 | hcm | s01 |

The function picks the value with the earliest timestamp **among points matching WHERE**. If you omit the time condition, it finds the earliest point still retained and queryable in current data, not necessarily "the first point ever" if retention has purged older history.

### 4.3. FIRST per Device

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "device_id"
```

Illustrative result:

| time | first | device_id |
|---|---:|---|
| 2026-12-07T09:00:00Z | 27.2 | s01 |
| 2026-12-07T09:00:00Z | 22.4 | s02 |

If you need to compare by site and device, group by both tags:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= now() - 24h
GROUP BY "site", "device_id"
```

### 4.4. FIRST with Wildcards and Regex

```sql
-- Select the first value for each field in the measurement.
SELECT FIRST(*) FROM "sensor_temperature"

-- Select only fields whose names contain "temp".
SELECT FIRST(/temp/) FROM "sensor_temperature"
```

When selecting multiple fields with wildcards or regex, do not assume the `time` column is a shared original timestamp for all values. Different fields can have their first points at different times. InfluxDB documentation illustrates `FIRST(*)` returning epoch `1970-01-01T00:00:00Z`; this is a special placeholder timestamp, not when the sensor actually measured every field. If you need the timestamp of a specific field, query `FIRST(field)` individually.

## 5. LAST(): Retrieving the Latest Value by Timestamp

### 5.1. Syntax and Data Types

```sql
SELECT LAST("field_key")
FROM "measurement"
WHERE ...
```

Forms mirror `FIRST()`:

- `LAST("temperature_c")`: latest value of the field.
- `LAST(/status/)`: latest value for each field key matching the regex.
- `LAST(*)`: latest value of each field.
- `LAST("status"), "device_id"`: returns the associated tag of the selected point.

`LAST()` supports **all field value types**, including numbers, booleans, and strings.

### 5.2. Example Reading the Latest Value

```sql
SELECT LAST("temperature_c"), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY "device_id"
```

This query finds the latest value **within the last hour** for each device. If a sensor stopped reporting 2 hours ago, it yields no result in the 1-hour window; that can be desirable when showing only recently active devices.

If you want the latest point still stored without a 1-hour bound, omit the corresponding time condition while considering query cost and retention. `LAST()` does not check whether a device is online; to detect stale devices, compare the returned timestamp against the current time and your system's freshness threshold.

### 5.3. LAST Is Not Equivalent to ORDER BY time DESC

The two queries serve different goals:

```sql
-- Select the latest field value.
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE "device_id" = 's01'
```

```sql
-- Fetch points ordered by descending timestamp.
SELECT "temperature_c"
FROM "sensor_temperature"
WHERE "device_id" = 's01'
ORDER BY time DESC
LIMIT 5
```

- `LAST()` selects one value by timestamp in each group.
- `ORDER BY time DESC LIMIT 5` returns up to five points ordered by time.
- `ORDER BY time DESC` does not pick the largest field value.
- `LAST()` is not a substitute for retrieving a recent history list of N points.

### 5.4. LAST with Wildcards and Multiple Fields

```sql
SELECT LAST(*) FROM "sensor_environment"
```

Just like `FIRST(*)`, each field can have its own latest timestamp. The combined multi-field output may display epoch `1970-01-01T00:00:00Z` in documentation examples. Do not treat the wildcard result's `time` column as the timestamp of each individual field. If you need the individual update times of `temperature_c` and `humidity_pct`, run separate `LAST()` queries for each field.

## 6. TOP(): Selecting the N Largest Values

### 6.1. Syntax and Data Types

```sql
SELECT TOP("field_key", N)
FROM "measurement"
WHERE ...
```

`TOP()` supports only **int64** or **float64** fields. String and boolean fields are unsuitable for ranking with this function.

There are three syntax forms to distinguish:

| Syntax | Meaning |
|---|---|
| `TOP("temperature_c", 3)` | Selects the three largest values in each InfluxQL group. |
| `TOP("temperature_c", "device_id", 3)` | Selects the largest value for up to three distinct values of tag `device_id` (one result per selected tag value). |
| `TOP("temperature_c", 3), "device_id"` | Selects the three largest points and returns the `device_id` tag of those points. |

The second and third forms are **not the same**. If you want the overall top 3 points along with each point's tag, use the third form. If you want the top value per device across up to three device values, use the second form.

### 6.2. Top 3 Highest Temperatures

```sql
SELECT TOP("temperature_c", 3), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
```

Illustrative result:

| time | top | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:15:00Z | 30.1 | hcm | s01 |
| 2026-12-07T09:20:00Z | 29.0 | hcm | s01 |
| 2026-12-07T09:05:00Z | 28.4 | hcm | s01 |

Exact results depend on the InfluxQL groups processed by the query. To rank separately per device, specify `GROUP BY "device_id"`:

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "device_id"
```

Each device group then returns at most its two largest results.

### 6.3. TOP by Tag Key: One Value per Tag Value

```sql
SELECT TOP("temperature_c", "device_id", 3)
FROM "sensor_temperature"
WHERE time >= now() - 24h
```

Read the meaning carefully:

- `device_id` is the tag key used to partition results.
- `3` is the maximum number of tag values to return.
- Each selected tag value gets its single highest `temperature_c`.
- If the measurement has only two distinct `device_id` values, the query returns at most two results without fabricating a third.

This form is useful when you want the peak temperature per device across up to a handful of devices by tag key. To get the top N points per device, use `GROUP BY "device_id"` with `TOP(field, N)`.

### 6.4. TOP and Ties

If two or more points tie for a top position, `TOP()` prefers the point with the **earlier timestamp**. Example:

| Timestamp | temperature_c |
|---|---:|
| 09:10 | 31.0 |
| 09:15 | 31.0 |
| 09:20 | 30.8 |

If asked to pick only the single highest point in the group, the 09:10 point is preferred when the two 31.0 points tie. Do not assume the function picks the newest point on ties.

## 7. BOTTOM(): Selecting the N Smallest Values

### 7.1. Syntax and Data Types

```sql
SELECT BOTTOM("field_key", N)
FROM "measurement"
WHERE ...
```

`BOTTOM()` shares the same data-type support as `TOP()`: only **int64** and **float64**.

Corresponding three syntax forms:

| Syntax | Meaning |
|---|---|
| `BOTTOM("pressure_kpa", 3)` | Three smallest values in each group. |
| `BOTTOM("pressure_kpa", "device_id", 3)` | One smallest value for up to three tag values of `device_id`. |
| `BOTTOM("pressure_kpa", 3), "device_id"` | Three smallest points and their corresponding `device_id` tags. |

### 7.2. Finding the Three Lowest Pressure Values

```sql
SELECT BOTTOM("pressure_kpa", 3), "site", "device_id"
FROM "sensor_pressure"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
```

Example result:

| time | bottom | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:25:00Z | 98.1 | hcm | p02 |
| 2026-12-07T09:10:00Z | 98.4 | hcm | p01 |
| 2026-12-07T09:20:00Z | 98.6 | hcm | p02 |

To retrieve the three lowest values per device:

```sql
SELECT BOTTOM("pressure_kpa", 3)
FROM "sensor_pressure"
WHERE time >= now() - 24h
GROUP BY "device_id"
```

### 7.3. Ties and Fewer Than N Points

If multiple points tie for the lowest value, `BOTTOM()` prefers the point with the **earlier** timestamp. The function can also return fewer than `N` results:

- A group has only two valid points and `BOTTOM(field, 5)` is requested: returns two points.
- A tag key has only two distinct tag values and you query `BOTTOM(field, tag_key, 5)`: returns at most two results.
- No points match `WHERE`: no real results exist to rank.

Do not treat "returning fewer than N" as a query error when input points/tag values are genuinely fewer than N.

## 8. Timestamp Semantics: The Most Important Difference

The `time` column in selector results is not always the original timestamp of the selected point. Behavior changes when `GROUP BY time()` is used.

### 8.1. FIRST and LAST with GROUP BY time()

For queries using `FIRST()` or `LAST()` with `GROUP BY time()`, the result timestamp is set to the **start time of the time window**. The field value is still the value selected inside that window, but `time` is the window label.

Example:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Illustrative result:

| time (window start) | first |
|---|---:|
| 2026-12-07T09:00:00Z | 27.2 |
| 2026-12-07T09:15:00Z | 30.1 |

The value `30.1` in the window starting at 09:15 might have been measured at a timestamp after 09:15. The returned `time` column is the window start, not the original measurement timestamp.

`LAST()` behaves the same way:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Each row gives the last value in the 15-minute window, while the displayed timestamp is the window start.

### 8.2. TOP and BOTTOM with GROUP BY time()

Conversely, `TOP()` and `BOTTOM()` with `GROUP BY time()` **preserve the original timestamp of each selected point**.

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Illustrative result:

| time (original point timestamp) | top |
|---|---:|
| 2026-12-07T09:05:00Z | 28.4 |
| 2026-12-07T09:15:00Z | 30.1 |
| 2026-12-07T09:20:00Z | 29.0 |

These timestamps are the actual measurement times of each selected point. They are not replaced by window starts 09:00 or 09:15.

`BOTTOM()` preserves original timestamps by the same rule.

### 8.3. Timestamp Reference Table

| Selector | Without GROUP BY time | With GROUP BY time |
|---|---|---|
| `FIRST()` | Timestamp of point with earliest field value | Window start timestamp |
| `LAST()` | Timestamp of point with latest field value | Window start timestamp |
| `TOP()` | Original timestamps of points with largest values | Preserves original timestamp of each point |
| `BOTTOM()` | Original timestamps of points with smallest values | Preserves original timestamp of each point |

This difference directly affects charts and data written using `INTO`. If a dashboard needs to show **when an event actually occurred**, choose the selector and grouping accordingly; do not treat a window label as an event timestamp.

### 8.4. Empty Windows and fill()

When using `GROUP BY time()`, some intervals have no points. `fill()` can instruct InfluxQL to replace null values with a specified value:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY time(5m) fill(0)
```

A window filled with `0` does not mean the sensor measured 0°C. It is a query-generated fill value. When processing results, distinguish:

- Values selected by the selector from real points.
- Values generated by `fill()` for intervals without data.
- Intervals with no results at all because no series/points matched.

If 0 is a valid measurement, `fill(0)` can cause dashboards to mistake missing data for zero. Pick `fill(none)` or another display rule as needed and verify against your version.

## 9. How WHERE, GROUP BY, and ORDER BY Work with Selectors

### 9.1. WHERE Limits the Point Set Before Selection

Example:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY "device_id"
```

`LAST()` only searches for the latest point in the dataset remaining after `WHERE` filters. If a device's last point occurred two hours ago, a 1-hour query will not return it. If the goal is detecting stale devices, query a wider range and compare the returned timestamp with `now()`.

### 9.2. GROUP BY Tag Separates Results

- `GROUP BY "device_id"`: computes the selector separately per device.
- `GROUP BY "site", "device_id"`: computes separately per site/device pair.
- `GROUP BY *`: groups by all tag keys.
- `GROUP BY time(15m)`: partitions into 15-minute windows.
- `GROUP BY time(15m), "device_id"`: partitions into time windows per device.

Group only by the dimensions needed. Omitting a distinguishing tag merges points into a wider group and causes the selector to pick across a broader set than intended.

### 9.3. ORDER BY time Does Not Change Selector Criteria

```sql
SELECT TOP("temperature_c", 3)
FROM "sensor_temperature"
WHERE time >= now() - 24h
ORDER BY time DESC
```

Here `TOP()` picks the three largest values. `ORDER BY time DESC` sorts the selected results by descending timestamp; it does not turn TOP into "the three newest points."

Similarly, `BOTTOM()` still selects the smallest values even with `ORDER BY time ASC`. Selection by value and sorting by time are independent operations.

### 9.4. LIMIT and SLIMIT Differ from N in TOP/BOTTOM

- `N` in `TOP(field, N)`/`BOTTOM(field, N)` specifies how many points the selector picks per group.
- `LIMIT` caps points returned per series.
- `SLIMIT` caps series returned.
- `OFFSET` and `SOFFSET` skip leading results/series.

Do not use `LIMIT 3` in place of `TOP(field, 3)`: LIMIT does not rank by field value. Support for `SLIMIT`/`SOFFSET` also differs by version, especially in InfluxDB 3 Core.

## 10. Which Function Fits Which Real-World Problem?

| Need | Suitable function | Reason |
|---|---|---|
| Get the first measurement after device startup | `FIRST()` | Selects by earliest timestamp in time range. |
| Get the latest reading for each device | `LAST()` + `GROUP BY tag` | One latest result per group. |
| Get the 10 highest CPU spikes in an hour | `TOP(field, 10)` | Selects by value, not by time. |
| Find the device with the lowest pressure | `BOTTOM(field, tag, N)` or group by tag | Partitions by tag to find lowest values. |
| Get the top 3 points in every 5-minute window | `TOP(field, 3)` + `GROUP BY time(5m)` | Ranks independently inside each time window. |
| Find when the maximum occurred | `TOP(field, 1)` | Returns value with the selected point's original timestamp. |
| Compute average per window | `MEAN()` + `GROUP BY time()` | This is an aggregate, not a selector. |
| Pick first/last string status | `FIRST()` or `LAST()` | Supports string fields; TOP/BOTTOM do not. |

### 10.1. Example: Monitoring Device Health

**Latest values and recent timestamps:**

```sql
SELECT LAST("temperature_c"), LAST("battery_pct")
FROM "sensor_status"
WHERE time >= now() - 24h
GROUP BY "site", "device_id"
```

If two fields are updated at different times, do not assume they share the same measurement timestamp. When you need the freshness of each field individually, query LAST separately per field or write updates under a consistent timestamp rule.

**Lowest battery values:**

```sql
SELECT BOTTOM("battery_pct", 5), "device_id"
FROM "sensor_status"
WHERE time >= now() - 7d
```

This query selects the five points with the lowest battery across the filtered set and returns their corresponding device tags. If you want the five devices with the lowest battery (one point per device), use the tag-key form:

```sql
SELECT BOTTOM("battery_pct", "device_id", 5)
FROM "sensor_status"
WHERE time >= now() - 7d
```

## 11. Writing Selector Results with INTO

InfluxQL can write query results to another measurement using `INTO`. This is useful when persisting top/bottom or first/last values for an analytical workflow.

Example:

```sql
SELECT TOP("temperature_c", 3), "device_id"
INTO "temperature_peaks"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY time(15m)
```

Two things must be verified:

1. **Written timestamps:** `FIRST()`/`LAST()` with `GROUP BY time()` write the window-start timestamp; `TOP()`/`BOTTOM()` preserve the original timestamp of the selected point.
2. **Tags and fields in the destination measurement:** when using `INTO` without grouping by tags, InfluxQL can turn source tags into fields at the destination. With `TOP(field, tag_key, N)` or `BOTTOM(field, tag_key, N)`, the tag key passed inside the function is preserved as a tag in the destination data per documented behavior.

Before running `INTO` in production, test on a small time range, inspect destination schema with `SHOW TAG KEYS`/`SHOW FIELD KEYS`, and query back the timestamps. Do not assume the destination measurement preserves all tags merely because the SELECT query displays tags.

## 12. Performance and Accuracy When Using Selectors

1. **Bound the time range:** include appropriate `WHERE time >= ...` and `time < ...` predicates to reduce scanned data.
2. **Filter selectively by tag:** use tags such as `site` or `device_id` to narrow series when applicable.
3. **Select specific fields:** avoid `FIRST(*)`/`LAST(*)` when only one field is needed; wildcards can make time outputs hard to interpret.
4. **Keep N reasonable:** `TOP()`/`BOTTOM()` should request only what is needed, not thousands of points when a dashboard displays a few.
5. **Group by the right dimensions:** group by tags sufficient to separate devices; over-grouping increases group counts and output volume.
6. **Do not confuse timestamps:** if original point timestamps are needed, do not treat window labels from `FIRST()`/`LAST()` with time grouping as event times.
7. **Cross-check source data:** if a field has missing points, `FIRST()`/`LAST()` choose only among existing points; they do not interpolate.
8. **Check tie behavior:** TOP/BOTTOM pick the earlier timestamp on ties; if business logic requires another tie-breaker, handle it in the application layer.
9. **Check field types:** TOP/BOTTOM work only on int64/float64 numeric fields; FIRST/LAST work on strings and booleans as well.
10. **Measure on real data:** inspect p95 latency, series count, time span, and returned point count; never extrapolate performance from tiny sample queries.

## 13. InfluxDB Version Differences

### 13.1. InfluxDB 1.x OSS

This is the traditional InfluxQL environment. `FIRST()`, `LAST()`, `TOP()`, `BOTTOM()`, `GROUP BY time()`, `WHERE`, and `INTO` are documented in InfluxQL 1.x references.

Key constraints:

- FIRST/LAST support all field value types.
- TOP/BOTTOM support int64 and float64.
- FIRST/LAST replace original timestamps with window starts when using `GROUP BY time()`.
- TOP/BOTTOM preserve original timestamps when using `GROUP BY time()`.
- TOP/BOTTOM prefer earlier timestamps on ties.

### 13.2. InfluxDB 2.x OSS

InfluxDB 2.x OSS still provides InfluxQL compatibility queries to support legacy workloads. Selector functions have dedicated documentation for InfluxQL on 2.x. If dashboards or clients use InfluxQL, verify the compatibility endpoint, bucket/DBRP mapping, read permissions, and selector behavior on the exact deployed version.

Do not confuse InfluxQL compatibility with Flux:

- InfluxQL uses `FIRST()`, `LAST()`, `TOP()`, `BOTTOM()`.
- Flux uses different functions and pipelines; do not copy InfluxQL syntax verbatim into Flux.
- DBRP mappings route legacy database/RP names to buckets without altering selector semantics.

### 13.3. InfluxDB 3 Core

InfluxDB 3 Core documents InfluxQL selector functions, including FIRST, LAST, TOP, and BOTTOM. However, InfluxQL on the 3 storage engine is being re-architected; some features are still under development and support levels can change across releases.

Before migrating selector queries to Core:

1. Check the **InfluxQL feature support** page for your exact Core version.
2. Test queries on sample data including both timestamps and tag grouping.
3. Verify returned timestamps when using `GROUP BY time()`.
4. Test TOP/BOTTOM syntax and field types.
5. If your requirements need SQL or different selector semantics, evaluate the SQL query engine and corresponding functions rather than assuming InfluxQL parity.

## 14. Common Errors and Troubleshooting

| Symptom | Cause | How to check |
|---|---|---|
| `LAST()` returns stale data | WHERE spans an interval with no new points | Expand time range and check source freshness. |
| `FIRST()` does not return the earliest value in history | Query has WHERE time or tag filters | Check points after WHERE; FIRST selects only within that set. |
| TOP returns a data-type error | Field is string/boolean | Use a numeric field or convert types in pipeline. |
| TOP/BOTTOM returns fewer than N | Group has few points or tag key has few distinct values | Count points/tag values in scope. |
| TOP does not return the newest point | TOP ranks by field value | Use LAST if the goal is the newest timestamp. |
| FIRST/LAST with GROUP BY time shows an earlier time than the sample | Result timestamp is the window start | Interpret as a window label, not event time. |
| TOP/BOTTOM with GROUP BY time has timestamps not equal to window start | Both functions preserve original point timestamps | This is expected behavior. |
| FIRST(*)/LAST(*) shows 1970 | One result row combines multiple fields with distinct timestamps | Query each field individually if specific timestamps are needed. |
| TOP/BOTTOM tie picks a different point than expected | On ties, the function prefers the earlier timestamp | Handle tie-breaking in the application layer if another rule is needed. |
| INTO turns tags into fields | Rule for writing selector output into destination measurement | Check tag keys/field keys; pass tag key into TOP/BOTTOM when tags must be preserved. |
| Query per device returns only one result | Missing required GROUP BY tag | Add `GROUP BY "device_id"` or appropriate tag keys. |
| Query with GROUP BY time misses windows | No points or unsuitable fill option | Check time range, source data, and fill option. |

## 15. Practice Exercises with Solutions

### Exercise 1 — Choosing FIRST and LAST

Sensor s01 data:

| Time UTC | value |
|---|---:|
| 08:00 | 20.1 |
| 08:05 | 21.4 |
| 08:10 | 20.8 |
| 08:15 | 22.0 |

**Question:** What do FIRST and LAST return?

**Answer:**
- `FIRST("value")` returns 20.1 at 08:00.
- `LAST("value")` returns 22.0 at 08:15.

### Exercise 2 — TOP or LAST?

You need to find the highest temperature in the past 24 hours and know when it occurred.

**Answer:** use `TOP("temperature_c", 1)`. It selects by value and preserves the selected point's original timestamp. If you need the latest value regardless of high/low, use `LAST("temperature_c")`.

### Exercise 3 — Distinguishing the Two TOP Forms

Given query:

```sql
SELECT TOP("temperature_c", "device_id", 5)
FROM "sensor_temperature"
```

**Question:** Does the query return up to 5 largest points overall, or one point per tag value?

**Answer:** one largest value per `device_id` tag value for up to 5 tag values. For the top five points overall, use `TOP("temperature_c", 5)` and add tag keys to SELECT if you want to see the corresponding devices.

### Exercise 4 — Why Does TOP Return 2 Rows Instead of 5?

Tag `device_id` in scope has only two values `s01` and `s02`. Query is `TOP("temperature_c", "device_id", 5)`.

**Answer:** there are only two tag values, so the tag-based form can return at most two rows. N caps the number of tag values; it does not fabricate extra devices.

### Exercise 5 — Which Timestamp Is the Measurement Time?

Query:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
GROUP BY time(10m)
```

**Answer:** the `time` column represents the start of each 10-minute window. The field value is the first point in the window, but the returned timestamp is not necessarily the exact measurement time. If original timestamps are needed, query FIRST without time grouping or fetch raw data appropriately.

### Exercise 6 — TOP with GROUP BY time

Query:

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
GROUP BY time(10m)
```

**Question:** Is the returned timestamp the window start or the original measurement time?

**Answer:** TOP preserves the original timestamp of each selected point. Each window returns up to two points with the highest values in that window.

### Exercise 7 — String Fields

Measurement `service_health` has fields `status="green"` and `status="red"`.

**Question:** Can you use TOP to pick the highest-ranked status?

**Answer:** no. TOP/BOTTOM support only int64/float64. Use FIRST/LAST to pick status by time; if statuses must be ranked, map them to numeric codes per business rules before querying.

## 16. Checklist Before Putting Selectors into Dashboards

- [ ] Determined whether selection is by time or by value.
- [ ] Selected the right function: FIRST, LAST, TOP, or BOTTOM.
- [ ] Confirmed TOP/BOTTOM field is int64 or float64.
- [ ] Defined grouping: entire dataset, per tag value, or per time window.
- [ ] Included an appropriate WHERE time clause that does not accidentally exclude target points.
- [ ] Distinguished TOP(field, N) from TOP(field, tag, N).
- [ ] Accounted for TOP/BOTTOM tie-breaking preferring earlier timestamps.
- [ ] Accounted for TOP/BOTTOM possibly returning fewer than N rows.
- [ ] Verified window-start timestamps for FIRST/LAST with GROUP BY time.
- [ ] Verified original timestamps for TOP/BOTTOM with GROUP BY time.
- [ ] Did not interpret 1970 timestamps from FIRST(*)/LAST(*) as event times.
- [ ] Checked fill behavior and synthetic values generated for empty windows.
- [ ] If using INTO, verified destination measurement schema/tags/fields.
- [ ] Verified selector behavior on the exact target InfluxDB version.
- [ ] Tested the query against real data and reconciled the results.

## 17. Conclusion

`FIRST()` and `LAST()` return values ordered by timestamp; `TOP()` and `BOTTOM()` rank by field value. FIRST/LAST support all field types, whereas TOP/BOTTOM support only 64-bit integers and 64-bit floats. Tag-based syntax and grouping govern what each function selects across.

The crucial thing to keep in mind when reading output is that **timestamps can be original point timestamps or window labels**. FIRST/LAST with `GROUP BY time()` return window-start timestamps; TOP/BOTTOM preserve the original timestamps of selected points. Pick functions to match your business question, specify groups and time ranges, and verify actual timestamps before using results in dashboards, alerts, or `INTO`.

## Official InfluxData References

1. InfluxDB 1.x OSS — *InfluxQL functions*, overview of selector and aggregate functions: https://docs.influxdata.com/influxdb/v1/query_language/functions/
2. InfluxDB 1.x OSS — *BOTTOM()*, syntax, data types, ties, GROUP BY time, and INTO: https://docs.influxdata.com/influxdb/v1/query_language/functions/#bottom
3. InfluxDB 1.x OSS — *FIRST()*, syntax and timestamps in time grouping: https://docs.influxdata.com/influxdb/v1/query_language/functions/#first
4. InfluxDB 1.x OSS — *LAST()*, syntax and timestamps in time grouping: https://docs.influxdata.com/influxdb/v1/query_language/functions/#last
5. InfluxDB 1.x OSS — *TOP()*, syntax, data types, ties, and GROUP BY time: https://docs.influxdata.com/influxdb/v1/query_language/functions/#top
6. InfluxDB 2.x OSS — *InfluxQL selector functions*: https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/selectors/
7. InfluxDB 3 Core — *InfluxQL selector functions*: https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/
8. InfluxDB 3 Core — *InfluxQL feature support*, checking per-version feature availability: https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/
