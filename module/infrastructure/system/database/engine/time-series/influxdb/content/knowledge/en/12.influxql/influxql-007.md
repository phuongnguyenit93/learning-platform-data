# GROUP BY Tag, GROUP BY time, and Window Alignment

## Goal: Aggregating Time-Series Data by Data Dimensions and Time Intervals

A factory monitoring system may record temperature every minute from hundreds of sensors across multiple production lines. Operators need to answer different questions:

- What was the average temperature of **each plant** during the morning shift?
- What is each **line's** maximum temperature in every 15-minute interval?
- Which 15-minute intervals **have no data**? Should gaps remain visible or be replaced by the previous value?
- Why does a query from 08:06 to 08:18 return a row with timestamp 08:00?
- How do you make a daily window start at midnight local time instead of 00:00 UTC?

In InfluxQL, `GROUP BY` addresses two primary aggregation dimensions: **grouping by tag** and **grouping by time interval**. They can be combined to produce one result series per device/site group across each window. Window partitioning and time filtering are two independent mechanisms; understanding their relationship prevents misleading time labels and avoids missing or double-counting boundary data.

This lesson belongs to the **InfluxQL** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. The focus is on `GROUP BY` syntax, `time()` window boundaries, offsets, `fill()`, and timezones. Examples use InfluxQL on InfluxDB 1.x/2.x with InfluxQL support and InfluxDB 3 Core; API/database access syntax varies by product, and grouping semantics should always be verified on the exact engine in operation.

After this lesson, you will be able to:

1. Group data by one tag, multiple tags, all tags, or tags matching a regex.
2. Use `GROUP BY time()` to aggregate over fixed windows.
3. Explain why returned timestamps may precede the `WHERE` start time.
4. Use `time(interval, offset)` to align windows with business shifts/days.
5. Choose `fill(null)`, `fill(none)`, `fill(0)`, `fill(previous)`, or `fill(linear)` appropriately for data semantics.
6. Distinguish UTC storage time, window timestamps, and display formatting with `tz()`.

## 1. Which Elements Does GROUP BY Operate On?

An InfluxDB point typically consists of a measurement/table, tag set, field set, and timestamp. `GROUP BY` partitions points into groups based on **tag keys** and/or **time windows**; aggregate/selector functions in `SELECT` compute results per group.

Example data:

```text
environment,site=plant-a,line=assembly-1,device=s-01 temperature_c=26.4,humidity_pct=61.2 1796630520000000000
environment,site=plant-a,line=assembly-1,device=s-02 temperature_c=27.1,humidity_pct=60.8 1796630820000000000
environment,site=plant-a,line=assembly-2,device=s-03 temperature_c=25.8,humidity_pct=58.1 1796631120000000000
environment,site=plant-b,line=assembly-1,device=s-04 temperature_c=29.2,humidity_pct=55.4 1796631480000000000
```

In the example:

- `environment` is the measurement (InfluxDB 3 represents data as tables).
- `site`, `line`, `device` are tag keys; values like `plant-a`, `assembly-1`, `s-01` are tag values.
- `temperature_c`, `humidity_pct` are field keys.
- The number at the end of each line is a nanosecond timestamp.

Grouping by `site` puts points sharing the same `site` into one group. Grouping by `site, line` further separates each line within the same site. Grouping by `time(15m)` gathers points whose timestamps fall in the same 15-minute window.

| Grouping type | Used to answer | Output |
|---|---|---|
| `GROUP BY "site"` | Average per plant/site | One group per site value |
| `GROUP BY "site", "line"` | Compare lines within each site | One group per site-line pair |
| `GROUP BY time(15m)` | Average trend over time | One result per 15-minute window |
| `GROUP BY time(15m), "site"` | Trend over time per site | One window series per site |
| `GROUP BY *, time(15m)` | Group by all tags and time | Many series across all tag combinations |

**Limitation to remember:** InfluxQL supports grouping by **tags**, not `GROUP BY` on fields. If you need to group by field values such as `temperature_c`, adjust the data model or perform classification/aggregation at another layer; do not write `GROUP BY "temperature_c"` expecting InfluxQL to group by a field.

`GROUP BY` does not modify stored data. It only computes aggregated query results; persisting downsampled data into another measurement/table requires a separate write process.

## 2. Grouping by One Tag or Multiple Tags

### 2.1. One Tag: Each Site Is a Group

Compute average and maximum temperature per site over a time range:

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY "site";
```

Logically, the result has one group for `plant-a` and one for `plant-b`. Each group contains two aggregates: `mean` and `max`. In the InfluxDB CLI, tag values typically appear in each series header; in tabular/API outputs, tag keys may appear as group key columns.

`WHERE "site" = 'plant-a'` filters data before computing aggregates. If you filter and also `GROUP BY "site"`, only one site group remains; in that case grouping by that tag is usually unnecessary unless the query serves another purpose.

### 2.2. Multiple Tags: Each Combination Is a Group

To compare individual lines within each site:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY "site", "line";
```

Example groups:

| site | line | Aggregate |
|---|---|---|
| plant-a | assembly-1 | Mean of all points in this pair |
| plant-a | assembly-2 | Mean of all points in this pair |
| plant-b | assembly-1 | Mean of all points in this pair |

Tag key order in `GROUP BY` does not change grouping results. `GROUP BY "site", "line"` and `GROUP BY "line", "site"` form the same combinations; choose an order readable to operations teams.

### 2.3. Grouping by All Tags: `GROUP BY *`

When you want each tag-set series separate:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY *;
```

`*` means **all tag keys** of the measurement/table, not all fields. If data has `site`, `line`, `device`, `firmware`, `rack`, `zone`, and more tags, all of them participate in forming groups. Group count can explode multiplicatively across tag values.

Only use `GROUP BY *` when you genuinely need every series separated. If a dashboard only compares sites, explicitly write `GROUP BY "site"` to avoid returning thousands of unnecessary series.

### 2.4. Grouping by Tag Keys Matching a Regex

InfluxQL supports regular expressions to select tag keys in some versions/engines:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY /^site$|^line$/;
```

This regex selects tag keys `site` or `line`; it does not filter tag values. Regex in `GROUP BY` selects **tag columns used for grouping**. To filter values, put conditions in `WHERE`, such as `"site" =~ /^plant-/`.

When writing queries intended to work across multiple versions, prefer explicit tag names. Check engine docs before relying on regex or advanced grouping syntax.

### 2.5. Cannot Group Directly by Field

The following is not a valid field-grouping query:

```sql
-- Do not use:
SELECT MEAN("humidity_pct")
FROM "environment"
GROUP BY "temperature_c";
```

`temperature_c` is a field, not a tag. If business logic requires grouping into temperature bands like `normal`, `warning`, `critical`, classify in the producer/processor and write a low-cardinality tag such as `temperature_band`. Do not turn an unbounded continuous measurement into a tag solely for `GROUP BY`, as that creates very high cardinality.

### 2.6. Timestamp of Tag-Only Grouped Queries

When grouping only by tags without `time()`, the output may still include a `time` column representing an aggregate mark or default time range, not a real measurement time. In some InfluxDB 1.x CLI outputs, the timestamp shows `1970-01-01T00:00:00Z`; InfluxDB 3 Core may use the start of the default time range. Always specify an explicit time range in `WHERE` and do not interpret that aggregate timestamp as when the sensor emitted a point.

## 3. Grouping by Time Windows with GROUP BY time()

`time(interval)` divides the time axis into fixed-length windows. Aggregates or selectors in `SELECT` are computed separately for each window.

### 3.1. Basic Syntax

```sql
SELECT <AGGREGATE_OR_SELECTOR>("field_key")
FROM "measurement"
WHERE
  time >= '<start-time>'
  AND time <  '<end-time>'
GROUP BY time(<interval>);
```

Example computing average temperature every 15 minutes:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(15m);
```

Common intervals:

| Interval | Meaning |
|---|---|
| `10s` | 10-second windows |
| `1m` | 1-minute windows |
| `15m` | 15-minute windows |
| `1h` | 1-hour windows |
| `1d` | Fixed 24-hour windows |
| `1w` | Fixed 7-day windows |

These are fixed durations, not calendar months with varying day counts. Do not assume `1d` automatically understands local days or `1w` automatically starts on Monday.

### 3.2. Aggregate and Selector Functions

`GROUP BY time()` requires an aggregate or selector function in `SELECT`. Common functions:

| Function | Question answered | Example |
|---|---|---|
| `MEAN(field)` | Mean within window | 15-minute average temperature |
| `MIN(field)` / `MAX(field)` | Minimum/maximum | Lowest/highest temperature |
| `SUM(field)` | Sum | Total energy within the hour |
| `COUNT(field)` | Number of field values present | Write count within the window |
| `FIRST(field)` / `LAST(field)` | Earliest/latest value by time | Status/value near end of window |
| `MEDIAN(field)` | Median | Reduces impact of outliers |
| `PERCENTILE(field, n)` | Percentile | p95 latency if engine supports this function |

Verify function support in your exact version/engine, especially with InfluxDB 3 InfluxQL compatibility. Do not mix raw fields with aggregates in the same `SELECT` unless syntax/engine allows it.

### 3.3. A Window Can Have Multiple Aggregates

```sql
SELECT
  MEAN("temperature_c"),
  MIN("temperature_c"),
  MAX("temperature_c"),
  COUNT("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(15m);
```

Each output row represents one 15-minute window; aggregate columns describe the points falling in that window. `COUNT("temperature_c")` counts recorded field values, not seconds in the window, and does not prove the sensor reported evenly.

### 3.4. Choosing Intervals Based on Source Cadence and Goal

| Source data | Question | Possible starting interval |
|---|---|---|
| CPU every 10 seconds | Per-minute trend | `1m` or `5m` |
| Temperature every minute | Shift variation | `5m` or `15m` |
| Discrete events | Hourly event count | `1h` |
| Energy/counter every 30 seconds | Daily summary | `1h` or `1d`, depending on counter semantics |

Too large an interval hides fluctuations; too small an interval produces many empty rows and higher query cost. Pick the interval matching the resolution your dashboard or alert actually needs, not out of habit.

## 4. Combining GROUP BY Tag and Time

This is the most common pattern for multi-device metrics: each tag group gets an aggregated time series.

### 4.1. One 15-Minute Series per Site

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(15m), "site";
```

Logical output:

| time (UTC, window start) | site | mean |
|---|---|---:|
| 08:00 | plant-a | 26.7 |
| 08:15 | plant-a | 27.1 |
| 08:30 | plant-a | 26.9 |
| 08:00 | plant-b | 29.0 |
| 08:15 | plant-b | 29.4 |
| 08:30 | plant-b | 29.2 |

In the v1/v2 CLI, output is usually split into series blocks with `tags: site=...`; in tabular/API outputs, tag keys may appear as group key columns. The key point is that each site group has its own window series.

### 4.2. Grouping by Multiple Dimensions and Time

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(15m), "site", "line"
fill(null);
```

Each output series corresponds to a `site + line` pair. If each site has 10 lines and each line has 20 devices, adding `device` to the grouping could jump series count from about 20 to about 400. Group only as finely as the analytical question requires.

### 4.3. Filtering Tags First, Then Grouping the Rest

To view lines inside `plant-a` every 5 minutes:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(5m), "line";
```

The tag condition in `WHERE` narrows the input dataset. `GROUP BY "line"` keeps individual lines separate within the selected site. This pattern is useful when a dashboard has a site filter and a panel needs one series per line.

## 5. Window Alignment: Why Can Timestamps Fall Outside WHERE?

This is the most easily misunderstood aspect of `GROUP BY time()`.

**Window boundaries are aligned to preset time boundaries**, independently of `WHERE`. `WHERE` filters the raw points allowed into the aggregate; `time()` determines which window a point belongs to, and the returned timestamp is the **window start**. Consequently, the output timestamp can precede the `WHERE` start time, even though the aggregate only includes points satisfying `WHERE`.

### 5.1. 12-Minute Window Example

Suppose a sensor has points at:

| Timestamp | water_level |
|---|---:|
| 00:00 UTC | 8.120 |
| 00:06 UTC | 8.005 |
| 00:12 UTC | 7.887 |
| 00:18 UTC | 7.762 |

Run:

```sql
SELECT COUNT("water_level")
FROM "h2o_feet"
WHERE
  "location" = 'coyote_creek'
  AND time >= '2015-08-18T00:06:00Z'
  AND time <  '2015-08-18T00:18:00Z'
GROUP BY time(12m);
```

The fixed windows remain:

| Window | Points matching WHERE inside window | Output timestamp |
|---|---|---|
| `[00:00, 00:12)` | 00:06 (8.005) | 00:00 |
| `[00:12, 00:24)` | 00:12 (7.887) | 00:12 |

Result:

```text
time                   count
2015-08-18T00:00:00Z   1
2015-08-18T00:12:00Z   1
```

The `00:00` timestamp does not mean the query included the 00:00 point. It is solely the **window-start label**; the 00:00 point was excluded by `WHERE time >= 00:06`.

### 5.2. Windows Are Half-Open

A time window is half-open `[start, end)`: it includes points exactly at the window start and excludes points exactly at the window end. For example:

- `time(12m)` at 00:00 forms window `[00:00, 00:12)`.
- A point at exactly 00:12 belongs to the next window `[00:12, 00:24)`.

To split a query span into contiguous segments without double-counting boundary points, prefer:

```sql
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
```

If you use `<= end` across consecutive queries, points on the end boundary can appear in both outputs. Half-open intervals make consecutive windows easy to stitch and reconcile.

### 5.3. First/Last Windows May Contain Only Partial Data

If `WHERE` starts mid-window, the first row still carries the window-start timestamp while aggregating only points from the query start onward. Likewise, the last window may hold only points up to the query end time.

When charting results, do not assume every row represents a full 15-minute span if query bounds do not align with window boundaries. To compare full intervals, align `WHERE` to window boundaries or use an appropriate offset.

## 6. Shifting Boundaries with time(interval, offset)

By default, InfluxDB uses round boundaries aligned to epoch/preset boundaries. `offset` shifts those boundaries forward or backward by a duration. Offsets can be positive or negative.

### 6.1. Syntax and Example

```sql
SELECT COUNT("water_level")
FROM "h2o_feet"
WHERE
  "location" = 'coyote_creek'
  AND time >= '2015-08-18T00:06:00Z'
  AND time <  '2015-08-18T00:18:00Z'
GROUP BY time(12m, 6m);
```

`time(12m, 6m)` shifts 12-minute boundaries forward by 6 minutes. The active window becomes `[00:06, 00:18)`, matching `WHERE` exactly, so both 00:06 and 00:12 points are aggregated together with returned timestamp 00:06.

| Configuration | Relevant boundary | Points counted | Timestamp |
|---|---|---|---|
| `time(12m)` | 00:00–00:12 | 00:06 | 00:00 |
| `time(12m, 6m)` | 00:06–00:18 | 00:06 and 00:12 | 00:06 |

### 6.2. Positive and Negative Offsets

Example shifting 1-hour windows by 15 minutes:

```sql
-- Boundaries shifted forward by 15 minutes
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T04:00:00Z'
GROUP BY time(1h, 15m);

-- Boundaries shifted backward by 15 minutes
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T04:00:00Z'
GROUP BY time(1h, -15m);
```

Both positive and negative offsets are valid; pick the sign so window starts align with business boundaries. An offset can cause the first window to start before `WHERE` or the last window to extend beyond the range. Windows without valid points do not produce data aggregates; empty/null rows depend on `fill()` and the engine.

### 6.3. Aligning Days to Vietnam Time

InfluxDB stores timestamps in UTC. Vietnam time (Asia/Ho_Chi_Minh) is UTC+7. If you want a 24-hour daily window starting at **00:00 Vietnam time**, the corresponding boundary is 17:00 UTC of the previous day. You can shift the daily window backward by 7 hours:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-06T17:00:00Z'
  AND time <  '2026-12-07T17:00:00Z'
GROUP BY time(1d, -7h)
tz('Asia/Ho_Chi_Minh');
```

Here:

- `time(1d, -7h)` starts the 24-hour window at 17:00 UTC, which is 00:00 the next day in Vietnam time.
- `tz('Asia/Ho_Chi_Minh')` formats returned timestamps with the local `+07:00` offset.
- `WHERE` still uses UTC timestamps with `Z`, keeping query bounds unambiguous.

Offsets are fixed durations. In timezones with DST, a fixed offset does not shift seasonally; account for local calendars and inspect DST transition days. Vietnam currently does not observe DST, yet storing UTC timestamps and converting timezones only at the query/display layer remains best practice.

## 7. Handling Gaps with fill()

A window with no points may appear as a gap in the output series. `fill()` changes how empty windows are represented; it **does not write real points** to the database and does not prove a sensor measured any value.

### 7.1. Fill Modes

| Syntax | Behavior on empty window | Window timestamp | When to consider |
|---|---|---|---|
| Default / `fill(null)` | Keeps window timestamp, aggregate value is null | Present | Want missing data clearly distinguished from 0 |
| `fill(none)` | Drops empty row, returns no timestamp for that window | Omitted | Only care about intervals with observations |
| `fill(0)` or `fill(100)` | Replaces null aggregate with specified number | Present | Only when missing genuinely means that number in domain logic |
| `fill(previous)` | Uses most recent non-null aggregate value | Present | State holds until next update, if domain permits |
| `fill(linear)` | Linearly interpolates between two populated values | Present | Continuous quantities like temperature/humidity where interpolation is reasonable |

Example preserving gaps:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m)
fill(null);
```

Example replacing gaps with 0:

```sql
SELECT SUM("event_count")
FROM "device_events"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m)
fill(0);
```

`fill(0)` is only appropriate if having no events in a window means **zero events occurred**. For a temperature sensor, having no points usually means no readings arrived; filling 0°C creates false information.

### 7.2. fill(previous) Does Not Pull Data Outside the Query Range

Suppose the 08:00 window has 26.5, 08:05 is empty, and 08:10 has 27.0. `fill(previous)` can fill 08:05 with 26.5:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:15:00Z'
GROUP BY time(5m)
fill(previous);
```

However, if you shorten `WHERE` to start at 08:05, the 08:00 value lies outside the query range. InfluxDB 1.x does not use prior results outside the queried span to fill 08:05; the first window can remain null. To carry state from before the query start, widen the time range or implement carry-forward in the application layer.

### 7.3. fill(linear) Requires Two Boundary Points

Linear interpolation requires a populated value before and a populated value after the gap, both within the query range. If either endpoint lies outside the range, InfluxDB 1.x lacks data to interpolate those windows.

Do not use `fill(linear)` for:

- Cumulative counters or event counts.
- Discrete boolean states such as online/offline.
- Alert events where linear change between timestamps has no meaning.

Interpolation is a **mathematical assumption**, not a new measurement. If displaying interpolated values on dashboards, distinguish them from observed data.

### 7.4. Fill Generates Nothing When the Entire Query Range Is Empty

In InfluxDB 1.x, if zero points fall within the entire `WHERE` time range, `fill()` does not force the query to output a row of numbers. `fill()` fills empty windows within a series that has matching data, and does not replace checking ingestion or device health. Exact behavior can differ across engines/versions; verify with a test query on your target product.

## 8. Timezones and Result Timestamps

### 8.1. Data Is Stored in UTC

InfluxDB stores timestamps in UTC. InfluxQL `tz()` adds the timezone offset to returned timestamps, including DST if the timezone observes it. Example:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
GROUP BY time(15m)
tz('Asia/Ho_Chi_Minh');
```

The 00:00 UTC window-start timestamp will display as 07:00+07:00. `tz()` changes how returned timestamps are formatted; it does not alter stored timestamps.

### 8.2. tz() Does Not Replace Window-Alignment Offsets

Two distinct responsibilities:

- `time(interval, offset)` determines **window boundaries**.
- `tz('Asia/Ho_Chi_Minh')` determines **timezone offset in returned timestamps**.

If you only add `tz()` without adjusting the offset, `time(1d)` windows remain aligned to UTC/preset boundaries. To start local days at 00:00, align windows with an appropriate offset like `time(1d, -7h)` and then apply `tz()` for display.

### 8.3. Weeks and Months Are Not Local Calendars

`time(1w)` is a fixed 7-day duration aligned to epoch; Unix epoch started on a Thursday, so weekly windows may start on Thursday UTC. It does not automatically follow Monday–Sunday work weeks.

Similarly, `1d` is a fixed 24 hours, not a calendar day that can be 23 or 25 hours in DST timezones. If reports require calendar weeks/months, pick explicit offsets and query bounds or handle calendar logic in the application/BI layer; do not assume fixed durations equal calendar months.

## 9. Practical Query Patterns

### 9.1. Average Temperature per Line, Every 15 Minutes

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T16:00:00Z'
GROUP BY time(15m), "line"
fill(null);
```

### 9.2. Error Events per Site, Every Hour

```sql
SELECT SUM("event_count")
FROM "device_events"
WHERE
  "severity" = 'error'
  AND time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY time(1h), "site"
fill(0);
```

Only use `fill(0)` if the pipeline guarantees each event is written with `event_count` and an empty interval truly means zero events. If a source can disconnect, having no points could mean **not collected**; null is safer than zero in that case.

### 9.3. Latest Value in Each Window

```sql
SELECT LAST("motor_rpm")
FROM "motor"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(5m), "device_id";
```

`LAST()` selects the value with the newest timestamp in each group. It is useful for summarizing near the end of a window; it does not prove the device emitted a reading right at the window boundary. If a window has no samples, evaluate `fill()` semantics.

### 9.4. Comparing Mean and Max per Site Across an Entire Shift

```sql
SELECT
  MEAN("temperature_c"),
  MAX("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY "site";
```

This query does not split into time windows. Each site gets one aggregate result for the entire shift in `WHERE`. If you want a time-series chart, add `time(15m)` to `GROUP BY`.

### 9.5. Using Wildcard When Analyzing Every Series

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY *, time(5m);
```

This query groups by all tag keys and every 5-minute window. Run it only when you truly need per-series breakdowns; if `device_id` spans thousands of sensors, output can be huge. Prefer explicit tags and add `WHERE` filters to cap the device set.

## 10. Key Differences Across InfluxDB Generations

| Product | Data and query model | Things to verify with GROUP BY |
|---|---|---|
| InfluxDB 1.x | Database, retention policy, measurement; InfluxQL is primary query language | Traditional `GROUP BY tag`/`time()` syntax; time grouping requires a time range in `WHERE` |
| InfluxDB 2.x | Bucket; Flux is default query experience, with InfluxQL compatibility via API/DBRP mapping | Ensure bucket has proper DBRP mapping and InfluxQL compatibility endpoint is enabled |
| InfluxDB 3 Core/Enterprise | Database/table; supports InfluxQL compatibility alongside SQL | `GROUP BY` tag/time and `fill()` are documented in Core; outputs may include `iox::measurement` and group key columns |

Do not assume every InfluxDB Cloud/Clustered/Enterprise edition supports the exact same InfluxQL subset just because the syntax looks identical. Identify the exact product, version, query endpoint, and supported features. In particular, do not confuse InfluxQL `GROUP BY` with SQL `GROUP BY` or Flux `group()`/`aggregateWindow()`; the three languages have distinct syntax and semantics.

### 10.1. InfluxDB 3 Core Result Set Notes

When a query includes `GROUP BY`, InfluxDB 3 Core may return:

- Columns listed in `SELECT`.
- A `time` column holding the record/window timestamp.
- An `iox::measurement` column holding the measurement/table name.
- Group key columns specified in `GROUP BY`.

When integrating APIs or dashboards, inspect the actual result schema rather than assuming output matches the InfluxDB 1.x CLI. For instance, the v1 CLI may split series into `tags: site=...` blocks, whereas v3 APIs return group keys as columns.

## 11. Optimization and Result Quality Control

### 11.1. Explicit Time Bounds

Always add `WHERE time >= ... AND time < ...` for operational queries. It limits data read and clarifies which raw points feed the aggregate. In InfluxDB 1.x/2.x, `GROUP BY time()` requires a time range in `WHERE`; InfluxDB 3 Core has a default time range, yet specifying bounds explicitly keeps results predictable.

### 11.2. Selecting the Right Tag Keys

- Group only by the tags needed to answer the question.
- Use `WHERE` to filter site, line, or device before grouping.
- Avoid `GROUP BY *` on measurements with many tags/high cardinality.
- Do not group by fields; if continuous fields need bucketing, consider writing a low-cardinality band tag in the pipeline.

### 11.3. Choosing a Sensible Interval

- Small intervals increase row counts and can produce many empty windows.
- Large intervals mask brief spikes or rapid fluctuations.
- Align `WHERE` to window boundaries when comparing full buckets.
- On sparse data, inspect sample counts per bucket and `fill()` behavior before interpreting.

### 11.4. Never Use fill to Mask Ingestion Failures

If consecutive temperature windows turn null, inspect Telegraf, MQTT/Kafka lag, APIs, timestamps, and device health. `fill(0)` or `fill(previous)` can make dashboards look healthy while the source is dropping data. Use null when missing means unknown; fill numbers only when domain semantics justify it.

### 11.5. Distinguishing Aggregates from Real Samples

`MEAN`, `MAX`, `COUNT`, `FIRST`, and `LAST` generate per-group aggregate values. The output timestamp is typically the window start, not the chosen point's timestamp. If you need the exact time of the largest/smallest sample, verify selector behavior and the engine's result schema; do not read a window-start timestamp as the exact spike occurrence time.

## 12. Practice Exercises and Answers

### Exercise A — Grouping by Tag

Measurement `environment` has tags `site`, `line`, `device` and field `temperature_c`. Write a query computing average temperature per site over an 8-hour shift.

**Answer:**

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY "site";
```

### Exercise B — Grouping by Tag and Time

Compute maximum temperature per line every 10 minutes, only inside `plant-a`.

**Answer:**

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE
  "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
GROUP BY time(10m), "line"
fill(null);
```

### Exercise C — Explaining Timestamps

A query has `WHERE time >= 08:06 AND time < 08:18` and `GROUP BY time(12m)`, returning two timestamps `08:00` and `08:12`. Why?

**Answer:** the preset windows are `[08:00, 08:12)` and `[08:12, 08:24)`. `WHERE` keeps only points from 08:06 up to before 08:18. Output timestamps are window starts, so the first row is labeled 08:00 even though no points before 08:06 were included.

### Exercise D — Aligning a Shift Starting at 06:00 Vietnam Time

A shift starts at 06:00 Asia/Ho_Chi_Minh, corresponding to 23:00 UTC the previous day. Choose an offset to create 8-hour windows starting at that boundary.

**Suggested answer:** try `time(8h, -1h)` since 23:00 UTC is shifted one hour before 00:00 UTC. Combine with `tz('Asia/Ho_Chi_Minh')` to display local offsets and test the first/last windows against real data.

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE
  time >= '2026-12-06T23:00:00Z'
  AND time <  '2026-12-07T07:00:00Z'
GROUP BY time(8h, -1h)
tz('Asia/Ho_Chi_Minh');
```

### Exercise E — Choosing the Right fill

| Scenario | Suitable choice | Why |
|---|---|---|
| Counting events; no points means zero events occurred | Can use `fill(0)` | Zero has clear business meaning |
| Sensor disconnected, temperature unknown | `fill(null)` | Does not turn missing data into readings |
| Device state only emitted on change | Can use `fill(previous)` | If state is understood to hold until the next event |
| Continuous temperature requiring a trend line | Can use `fill(linear)` | Only if interpolation is acceptable and labeled as an estimate |
| Need only buckets with data | `fill(none)` | Drops empty rows |

## 13. Common Error Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| `GROUP BY "temperature_c"` errors or does not group as expected | `temperature_c` is a field | Group by tag key; bucket field values in pipeline if needed |
| Unexpected extra rows per site | Grouping by extra tags or `GROUP BY *` | List explicit tag keys |
| Output timestamp earlier than `WHERE` | Timestamp is a preset window start | Align query range or use offset; do not treat as pre-range point |
| First/last windows have few points | `WHERE` slices across a bucket | Align `WHERE` to boundaries or accept partial buckets |
| Daily results start at 07:00 instead of 00:00 local | `tz()` only formats display; windows remain UTC-aligned | Apply appropriate offset then `tz()` |
| Many null rows | Empty buckets or silent source | Inspect ingest; choose fill matching semantics |
| `fill(previous)` does not carry values from before query range | Prior value lies outside `WHERE` | Expand time range or carry-forward in another layer |
| `fill(linear)` skips start/end | Missing a bounding value inside query range | Expand range or keep null |
| `fill(0)` makes chart look like device read 0 | Missing values interpreted as zero | Use null for sensors when no reading arrived |
| Slow query or too many series | Interval too small, grouping by many/high-cardinality tags | Narrow time range, filter tags, reduce grouping dimensions |
| InfluxDB 2 cannot find measurement | Bucket lacks DBRP mapping for InfluxQL | Check DBRP and compatibility endpoint |
| v3 output includes `iox::measurement` column | InfluxDB 3 result schema | Handle metadata column per v3 API/result format |

## 14. Checklist Before Putting Queries into Dashboards

- [ ] Verified tag keys used for grouping; did not confuse tags with fields.
- [ ] Aggregate/selector in `SELECT` fits the business question.
- [ ] `WHERE` has explicit time range, preferably using `>= start` and `< end`.
- [ ] Confirmed fixed window boundaries and that output timestamp is the window start.
- [ ] Computed `offset` relative to UTC and verified boundary start/end behavior.
- [ ] If local days/shifts are needed, separated window-alignment logic from timezone display.
- [ ] Chose `fill()` per data semantics; did not arbitrarily replace missing sensor readings with zero.
- [ ] Checked `fill(previous)`/`fill(linear)` behavior at query range edges.
- [ ] Tag combinations and bucket counts fit within query budget.
- [ ] Tested the query on the exact target InfluxDB product/version and InfluxQL endpoint.

## Official References

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `GROUP BY` tags, time intervals, offsets, fill, and timezones.
2. [InfluxDB 2 OSS — GROUP BY clause](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/) — InfluxQL compatibility for buckets/DBRP and grouping by tags/time.
3. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/) — group expressions, time windows, offsets, fill, and result sets.
4. [InfluxDB 3 Core — InfluxQL date and time functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/date-time/) — `time()` and `tz()`.
5. [InfluxDB 3 Core — InfluxQL functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/) — supported aggregates, selectors, and InfluxQL functions.

**Key takeaway:** `GROUP BY tag` creates groups by data dimension; `GROUP BY time()` creates groups by time window; combine both to produce aggregated series per group. `WHERE` filters raw points, while `time()` aligns windows and sets output timestamps. Offsets shift boundaries; `fill()` only alters empty-window representation; `tz()` formats displayed timestamps. Separating these roles makes InfluxQL results easy to verify and avoids mistaking gaps for real measurements.
