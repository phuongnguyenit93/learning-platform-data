# Selector Functions for First, Last, and Associated Timestamps

> **Chapter: Time-Series SQL (3.x).** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module and focuses on querying time-series data in InfluxDB 3 Core using SQL. It explains the two selectors `selector_first()` and `selector_last()`, how they pick rows by timestamp, how to retrieve both the value and timestamp of the selected row, and how to combine them with `WHERE`, `GROUP BY`, and `DATE_BIN()`.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish selectors from standard aggregates such as `MIN()`, `MAX()`, and `AVG()`.
2. Use `selector_first(expression, timestamp)` to retrieve the value from the row with the earliest timestamp.
3. Use `selector_last(expression, timestamp)` to retrieve the value from the row with the latest timestamp.
4. Extract the `time` and `value` attributes from the struct returned by a selector.
5. Understand how selectors operate on filtered row sets and per `GROUP BY` group.
6. Retrieve first/last points per device, site, or sensor type.
7. Distinguish the selected point's timestamp from the `DATE_BIN()` window time label.
8. Avoid confusing SQL selectors with InfluxQL's `FIRST()`/`LAST()` and SQL's `first_value()`/`last_value()`.
9. Design queries with explicit time ranges, suitable group keys, and dashboard/API-friendly outputs.

## 2. What Is a Selector in InfluxDB 3 Core SQL?

A selector is a function that picks one representative row from a dataset according to a criterion. For time-series data, the key feature is that a selector returns **both the timestamp and the value of the selected row**.

InfluxDB 3 Core provides:

| Function | Selection Criterion | Return Value |
|---|---|---|
| `selector_first(expression, timestamp)` | First row when sorted by timestamp ascending | Struct containing timestamp and expression value |
| `selector_last(expression, timestamp)` | Last row when sorted by timestamp ascending | Struct containing timestamp and expression value |

Both functions take two arguments:

- `expression`: column or expression whose value is retrieved.
- `timestamp`: timestamp column or expression used to determine order.

For example, if a device records temperatures at 08:00, 08:05, and 08:10:

- `selector_first(temperature_c, time)` selects the value at 08:00.
- `selector_last(temperature_c, time)` selects the value at 08:10.

Selectors do not pick the lowest or highest temperature. They select by **time**. If you need the extreme value and its corresponding timestamp, that is a job for `selector_min()` or `selector_max()`.

## 3. Result Struct with Two Attributes: time and value

Each selector returns an Arrow struct, which can be visualized like an object:

```text
{
  time: 2026-12-07T08:00:00Z,
  value: 27.2
}
```

Because the result is a struct, do not treat the selector like an ordinary numeric column if the application needs the timestamp. Use bracket notation to access each attribute:

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
```

In this example:

- `['time']` extracts the timestamp of the selected row.
- `['value']` extracts the `temperature_c` column value from that same row.
- `AS first_time` and the other aliases give readable column names to the result set.
- There is no `GROUP BY`, so all rows matching `WHERE` are treated as a single group and each selector returns one result for that set.

Selecting only `['value']` omits the associated timestamp from the output. Selecting only `['time']` gives you the timestamp without the measurement. When inspecting sensor data, you typically want both.

## 4. Sample Sensor Dataset

Suppose the `sensor_environment` table has the following columns:

| time (UTC) | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 2026-12-07 08:00 | hcm | s01 | 27.2 | 68.0 |
| 2026-12-07 08:05 | hcm | s01 | 27.8 | 67.5 |
| 2026-12-07 08:10 | hcm | s01 | 28.1 | 66.9 |
| 2026-12-07 08:00 | hcm | s02 | 23.4 | 71.2 |
| 2026-12-07 08:05 | hcm | s02 | 23.7 | 70.8 |
| 2026-12-07 08:10 | hcm | s02 | 23.5 | 70.6 |
| 2026-12-07 08:00 | hn | s03 | 19.8 | 74.0 |
| 2026-12-07 08:05 | hn | s03 | 20.1 | 73.4 |
| 2026-12-07 08:10 | hn | s03 | 20.4 | 72.9 |

Subsequent queries use this table and these fields for illustration:

- `time` is the point's timestamp.
- `site` and `device_id` are grouping dimensions.
- `temperature_c` and `humidity_pct` are the values to select.

## 5. Retrieving First and Last Points of a Filtered Set

To get the first and last temperature readings in a time range across the filtered rows without grouping, omit `GROUP BY`:

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_sample_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "site" = 'hcm'
  AND "device_id" = 's01'
```

With the sample data, the logical output is:

| first_sample_time | first_temperature_c | last_sample_time | last_temperature_c |
|---|---:|---|---:|
| 2026-12-07T08:00:00Z | 27.2 | 2026-12-07T08:10:00Z | 28.1 |

Note: this dataset demonstrates multiple devices sharing the same timestamps. When omitting `GROUP BY`, the selector picks across all matching rows. If multiple devices have points at the exact earliest timestamp, do not assume the selector will pick a specific device without grouping criteria or a defined tie-break. To obtain distinct, deterministic results per device, group by the identifying tags.

## 6. Retrieving FIRST and LAST Separately per Device

This is a common IoT dashboard pattern: each sensor needs its own first/last values within the time range.

```sql
SELECT
    "site",
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY "site", "device_id"
ORDER BY "site", "device_id"
```

Expected output for the sample data:

| site | device_id | first_time | first_temperature_c | last_time | last_temperature_c |
|---|---|---|---:|---|---:|
| hcm | s01 | 08:00 | 27.2 | 08:10 | 28.1 |
| hcm | s02 | 08:00 | 23.4 | 08:10 | 23.5 |
| hn | s03 | 08:00 | 19.8 | 08:10 | 20.4 |

Each `site` and `device_id` combination forms one group. Selectors run independently on each group and return one result row per group that has data.

If you only `GROUP BY "site"`, devices at the same site are merged. The result then reflects the first/last point across the entire site, not per individual device. Choosing the right group dimensions is essential for interpreting results accurately.

## 7. WHERE Restricts the Row Set Before Selector Evaluation

Selectors only see the rows remaining after `WHERE` predicates are applied. Therefore, FIRST/LAST always mean first/last **within the filtered set**, not necessarily first/last across all recorded history.

### 7.1. Filtering by Time

```sql
SELECT
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '1 hour'
```

This query only retrieves the last point within the last hour. If a device's latest point was three hours ago, that point is absent from the input set and the selector will not return it.

Specify both lower and upper bounds when a fixed window is needed:

```sql
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
```

The half-open interval `[start, stop)` prevents adjacent queries from both counting a point lying exactly on the boundary.

### 7.2. Filtering by Tag

```sql
SELECT
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE "site" = 'hcm'
  AND time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

Results only include devices at site `hcm`. Tag filtering does not alter selection rules; it narrows the dataset processed by the selector.

### 7.3. Filtering by Field Value Before Selection

To find the first time a sensor recorded a temperature of 30°C or higher:

```sql
SELECT
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_hot_time,
    selector_first("temperature_c", time)['value'] AS first_hot_temperature
FROM "sensor_environment"
WHERE "temperature_c" >= 30.0
  AND time >= now() - INTERVAL '7 days'
GROUP BY "device_id"
```

This is the first occurrence among points that met the threshold. It differs from taking the very first point and checking whether it exceeded 30°C. Placing the predicate in `WHERE` determines the row set visible to the selector.

If you only want to ignore null values, add `"temperature_c" IS NOT NULL`. Do not substitute `0` for missing data prior to a selector when `0` is a valid physical reading.

## 8. Each Field Has Its Own Selector Timestamp

A selector is invoked on one expression and one time column. When querying multiple fields, each call selects a row based on the data of its corresponding field expression.

Example:

```sql
SELECT
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_temperature_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_first("humidity_pct", time)['time'] AS first_humidity_time,
    selector_first("humidity_pct", time)['value'] AS first_humidity_pct,
    selector_last("temperature_c", time)['time'] AS last_temperature_time,
    selector_last("humidity_pct", time)['time'] AS last_humidity_time
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

If temperature and humidity are recorded at different times, their first/last timestamps may differ. Do not use `first_temperature_time` as the update timestamp for humidity unless you have verified that the ingest source always writes both fields at identical timestamps.

When business logic demands a "latest record" containing multiple synchronized fields, confirm synchronization in the source data. Two independent selectors for two fields do not guarantee they come from the same row.

## 9. Selectors per Time Window with DATE_BIN

InfluxDB 3 Core SQL uses `DATE_BIN()` to split timestamps into uniform intervals. It can be combined with selectors to retrieve the first/last point within each window.

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    "site",
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_sample_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY 1, "site", "device_id"
ORDER BY "site", "device_id", 1
```

In this example:

- `DATE_BIN(...)` produces `window_start`, the start label of the 15-minute window.
- `GROUP BY 1` groups by the first column in `SELECT`, i.e., the window.
- `"site"` and `"device_id"` keep results separated by device.
- `selector_first(...)` and `selector_last(...)` still return the actual timestamp of the selected point inside the window.

Consequently, a single result row can hold different timestamps:

| window_start | first_sample_time | last_sample_time |
|---|---|---|
| 08:00 | 08:02:14 | 08:13:58 |
| 08:15 | 08:17:02 | 08:29:41 |

Do not confuse `window_start` with `first_sample_time`. One is the bucket label computed by `DATE_BIN()`, while the other is the original timestamp of the row picked by the selector.

### 9.1. The time Alias and GROUP BY

If you alias `DATE_BIN()` as `time`, `GROUP BY time` can be resolved as the source table's `time` column rather than the binned value. To avoid confusion:

- Use a distinct alias like `window_start` or `_window` and group by that alias.
- Or use ordinal `GROUP BY 1` as shown in the example.

This is a critical detail when charting data by time buckets.

## 10. Distinguishing Selectors from MIN/MAX and AVG

Standard aggregates return an aggregated number; selectors return a value together with its associated timestamp.

| Function | Result | Includes Selected Row's Timestamp? |
|---|---|---|
| `MIN(temperature_c)` | Minimum value | No |
| `MAX(temperature_c)` | Maximum value | No |
| `AVG(temperature_c)` | Average value | No single source row exists |
| `selector_first(temperature_c, time)` | Struct for the first point | Yes, in the `time` attribute |
| `selector_last(temperature_c, time)` | Struct for the last point | Yes, in the `time` attribute |

If you only need the numeric min or max, `MIN()`/`MAX()` is sufficient. If you also need to know when that reading occurred, use `selector_min()`/`selector_max()` or the appropriate selector.

Do not pair `MIN(value)` with `MIN(time)` to find when the minimum occurred. Those two `MIN` calls can pull from different rows. Selectors preserve the relationship between the value and timestamp of the same row.

## 11. Do Not Confuse selector_first/last with first_value/last_value

InfluxDB 3 Core supports the SQL functions `first_value()` and `last_value()`. Their syntax and purpose differ from selectors.

| Function | How Row Is Determined | Returns Timestamp with Value? |
|---|---|---|
| `selector_first(value, time)` | Ascending order of timestamp passed as argument | Yes, returns struct |
| `selector_last(value, time)` | Ascending order of timestamp passed as argument | Yes, returns struct |
| `first_value(value ORDER BY time)` | Order declared in `ORDER BY` | Returns expression value |
| `last_value(value ORDER BY time)` | Order declared in `ORDER BY` | Returns expression value |

Example of the `first_value()` aggregate:

```sql
SELECT
    "device_id",
    first_value("temperature_c" ORDER BY time) AS first_temperature_c
FROM "sensor_environment"
GROUP BY "device_id"
```

If `ORDER BY` is omitted in `first_value()`/`last_value()`, SQL documentation notes that an arbitrary element from the group is returned. When you need to tie a value to its original timestamp, `selector_first()`/`selector_last()` is more direct because the struct contains both `time` and `value`.

## 12. Distinguishing SQL Selectors from InfluxQL FIRST/LAST

InfluxDB 3 Core supports both SQL and InfluxQL, but their syntaxes and outputs differ.

| Aspect | InfluxDB 3 Core SQL | InfluxQL |
|---|---|---|
| First function | `selector_first(expression, time)` | `FIRST(field)` |
| Last function | `selector_last(expression, time)` | `LAST(field)` |
| Accessing timestamp | Access `['time']` in struct | Use result `time` column |
| Accessing value | Access `['value']` | Selector column in result |
| Grouping | `GROUP BY` SQL columns or `DATE_BIN()` | `GROUP BY time(duration)` and tag keys |

In particular, InfluxQL `FIRST()`/`LAST()` have specific timestamp rules when paired with `GROUP BY time()`. Do not apply InfluxQL window-timestamp rules to SQL selectors. In SQL, `selector_first()`/`selector_last()` return a struct containing the selected row's timestamp; if the query uses `DATE_BIN()`, the window label is a separate column.

## 13. Using Selectors to Detect Stale Devices

An operational use case is finding the most recent submission from each device:

```sql
SELECT
    "site",
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '7 days'
GROUP BY "site", "device_id"
ORDER BY "site", "device_id"
```

The application can compare `last_sample_time` against current time to compute update lag. For example:

- Last point 2 minutes ago: device appears to be reporting normally.
- Last point 45 minutes ago: inspect per sensor SLA.
- Last point past stale threshold: flag device for inspection.

There is an important limitation: `WHERE time >= now() - INTERVAL '7 days'` excludes any device with zero points in the past seven days. That device will not appear in the output for the application to evaluate. To report devices that have never sent data or stopped reporting for too long, join against a device list/inventory source and handle absent rows accordingly.

Selectors only describe data present in the queried set; they do not by themselves prove a device is online.

## 14. Missing Data, Duplicate Timestamps, and Determinism

### 14.1. No Matching Rows

If a group has no rows satisfying `WHERE`, the selector has nothing to pick and that group produces no normal selector row. Do not interpret "no result" as `0`, and do not assume a device reads `0°C`.

When an application must distinguish:
- Device has no data in the range.
- Device has data, but the specific field is missing.
- Device has valid data.

inspect the schema, field nulls, and inventory independently. You can add `field IS NOT NULL` if business logic requires selecting only points with non-null values.

### 14.2. Multiple Rows with the Same Timestamp

A selector takes one timestamp expression for ordering. If multiple rows in the same group share the same timestamp with different values, documentation does not guarantee any secondary tie-break rule. Do not rely on physical storage order, ingest order, or return order to pick a specific row.

Ways to reduce ambiguity:

1. Keep identifying tags in `GROUP BY`, such as `device_id`, so multiple devices sharing timestamps are not merged.
2. Review your data design if distinct events need identical timestamps within a single group.
3. If business logic requires tie-breaking by sequence/event ID, use an ordered query with an appropriate secondary key and test it on your running Core version.
4. Do not claim `selector_first()` supports multiple sort keys when the API accepts only one timestamp expression.

### 14.3. Asynchronous Field Updates

If a device reports `temperature_c` every minute but `battery_pct` only once an hour, the timestamps of `selector_last(temperature_c, time)` and `selector_last(battery_pct, time)` will differ. Keep separate timestamps for each field to evaluate freshness accurately.

## 15. Performance and Query Scope

1. **Specify an explicit time range:** use `WHERE time >= ...` and an upper bound when querying a fixed interval.
2. **Filter tags before grouping:** reduce the devices/sites scanned when a dashboard targets a specific area.
3. **Choose the right grouping:** group by `device_id` if one result per device is needed; omit it for site-level results.
4. **Select specific expressions:** only invoke selectors on needed fields, avoiding unrelated columns.
5. **Retrieve both time and value when freshness matters:** the timestamp reveals how old the reading is.
6. **Avoid overly broad groups:** merging many devices causes the selector to pick a point from whichever device happened to report first/last in the group.
7. **Avoid unbounded queries:** scanning deep history increases cost and latency; size the time range to actual needs.
8. **Check windows:** if using `DATE_BIN()`, keep the bucket column separate from selector timestamps so actual measurement times are preserved.
9. **Measure on real data:** inspect group count, row count, latency, and response size on the target database.
10. **Do not replace selectors with separate MIN/MAX calls:** doing so can pair a timestamp with a value from a different row.

## 16. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot run `selector_first` | Confusing InfluxQL syntax or unsupported SQL version | Verify you are querying InfluxDB 3 Core's SQL endpoint with the exact function name. |
| Result is a struct instead of a number | Selected selector without extracting attributes | Use `['value']` for the value and `['time']` for the timestamp. |
| Timestamp is missing | Selected only `['value']` | Add a selector with the same arguments and `['time']`. |
| Only one result across many devices | Missing appropriate `GROUP BY` | Group by the `site`/`device` tags to distinguish them. |
| More rows than expected | Grouping by more dimensions than required | Inspect columns in `GROUP BY`. |
| `LAST` returns an old point | `WHERE` excluded newer points or ingested data is genuinely stale | Check time range and raw timestamps. |
| Device disappears from output | No rows exist inside the `WHERE` range | Join with an inventory table to show devices with no data. |
| First and last timestamps differ from expectations | Looking at the window label instead of selector timestamp, or vice versa | Separate `window_start` from `first_sample_time`/`last_sample_time`. |
| `FIRST` and `LAST` of two fields have different times | Fields are written asynchronously | Keep separate timestamps per field. |
| Unstable results on identical timestamps | Multiple rows share the same timestamp in one group | Keep identifying tags or implement tie-breaking at query/application level. |
| Confusing `first_value()` with selectors | The two functions return different data types and semantics | Use selectors when a struct with timestamp is needed. |
| `MIN(time)` and `MIN(value)` do not match one point | Two aggregates computed independently | Use a selector to keep the `time`/`value` pair from the same row. |

## 17. Practice Exercises with Solutions

### Exercise 1 — Retrieve the First Measurement

Table `sensor_environment` has field `temperature_c`. Write a query to get the first value and timestamp in a single day.

**Solution:**

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
```

### Exercise 2 — Retrieve the Last Measurement per Device

**Solution:**

```sql
SELECT
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

### Exercise 3 — Why Does a Selector Take Two Arguments?

**Question:** Why can't you just call `selector_first("temperature_c")`?

**Answer:** An SQL selector needs both the value column/expression and the time column used to determine ordering. Hence the syntax takes two arguments: `expression` and `timestamp`. The function returns a struct with `time` and `value`.

### Exercise 4 — Distinguish Raw Timestamp and Bucket

A query uses `DATE_BIN(INTERVAL '10 minutes', time)` to produce `window_start`, then calls `selector_first`.

**Answer:** `window_start` is the start of the 10-minute window. `selector_first(...)['time']` is the actual timestamp of the first row inside that window. These two timestamps usually differ.

### Exercise 5 — One Site-Wide Result or Per Device?

A query has `GROUP BY "site"`, but the dashboard wants one result per `device_id`.

**Answer:** Add `"device_id"` to `SELECT` and `GROUP BY`. Otherwise, devices at the same site are collapsed into a single group.

### Exercise 6 — How Do MIN and selector_first Differ?

**Answer:** `MIN(temperature_c)` returns the smallest value by magnitude, whereas `selector_first(temperature_c, time)` returns the value at the earliest timestamp. The selector also retains the selected row's timestamp.

### Exercise 7 — Missing Device

A device sends no data for 7 days, and the query has `WHERE time >= now() - INTERVAL '7 days'`.

**Answer:** The device has no rows in the queried set, so there is no group for the selector to return. Use a separate inventory/device list to display a "no data" status.

## 18. Pre-Deployment Checklist

- [ ] Confirmed query executes as SQL on InfluxDB 3 Core.
- [ ] Used exact names `selector_first(expression, timestamp)` or `selector_last(expression, timestamp)`.
- [ ] Passed the correct time column as the second argument.
- [ ] Extracted `['time']` and `['value']` as needed.
- [ ] Specified explicit time bounds in `WHERE`.
- [ ] Determined whether one overall result or one result per group is needed.
- [ ] `GROUP BY` includes sufficient identifying tags such as site/device.
- [ ] Checked field presence and null handling requirements.
- [ ] Distinguished selector timestamps from `DATE_BIN` window labels.
- [ ] Checked separate timestamps per field when ingest is asynchronous.
- [ ] Did not assume tie-break behavior when multiple rows share a timestamp.
- [ ] Did not confuse selectors with `MIN`/`MAX`, `first_value`/`last_value`, or InfluxQL `FIRST`/`LAST`.
- [ ] Provided a way to show devices with no data in the time range.
- [ ] Verified CSV/JSON output and UTC timestamps on the client.
- [ ] Tested the query on the target InfluxDB 3 Core version.

## 19. Version Scope

This lesson uses the SQL selector functions of **InfluxDB 3 Core**. Function names, timestamp arguments, and struct results are specific to SQL selectors in InfluxDB 3.

Do not apply this syntax verbatim to InfluxDB 1.x/2.x InfluxQL or Flux:

- InfluxQL uses `FIRST(field)` and `LAST(field)` with separate result rules.
- Flux uses `first()` and `last()` over stream tables.
- InfluxDB 3 Core SQL uses `selector_first(expression, timestamp)` and `selector_last(expression, timestamp)`, returning a struct with `time` and `value`.

When upgrading or migrating queries between generations, rewrite queries in the target language and cross-check timestamps and values on the same test dataset.

## 20. Conclusion

`selector_first()` and `selector_last()` retrieve the earliest or latest value by time while preserving the selected row's timestamp. Each function accepts an expression and a time column, returning a struct with two attributes: `time` and `value`. Extracting both lets dashboards display not only the measurement, but also when it occurred.

Results always depend on the filtered row set and grouping. `WHERE` determines which points are considered; `GROUP BY` determines the scope of each selector; `DATE_BIN()` creates a window label separate from the selector's original timestamp. When retrieving first/last readings per sensor, group by device identifiers, extract both time and value, and handle silent devices or duplicate timestamps explicitly.

## Official InfluxData References

1. InfluxDB 3 Core — *SQL selector functions*, `selector_first`/`selector_last`, arguments, and `time`/`value` struct: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/
2. InfluxDB 3 Core — *Aggregate data with SQL*, selectors in groups and struct access: https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/
3. InfluxDB 3 Core — *SQL aggregate functions*, distinguishing `first_value`/`last_value` from selectors: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/
4. InfluxDB 3 Core — *Perform a basic SQL query*, time ranges and `WHERE`: https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/
5. InfluxDB 3 Core — *SQL time and date functions*, `DATE_BIN` and timestamps: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
6. InfluxDB 3 Core — *Query data with SQL*, SQL overview, selectors, and time-based grouping: https://docs.influxdata.com/influxdb3/core/query-data/sql/
