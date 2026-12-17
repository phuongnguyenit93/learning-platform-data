# Aggregating by Time Windows and Multiple Tag Dimensions

> **Chapter:** Time-Series SQL (3.x). **Scope:** Using SQL in InfluxDB 3 to group time-series points into time windows, compute aggregate metrics for each window, and break down results across one or more tag dimensions. Examples use the **telemetry** database, **env_sensor** table, **site**/**device_id** tags, and **temperature_c**/**humidity_pct** fields.

Time-series data often arrives at high and irregular frequencies: sensors may report every few seconds, servers send metrics every minute, and events only appear when changes occur. Dashboards and reports rarely need to display every raw point. Instead, data is aggregated into 5-minute, 1-hour, or 1-day intervals, calculating averages, minimums, maximums, sums, or sample counts per site, device, or resource group.

In InfluxDB 3 SQL, **DATE_BIN()** determines the start timestamp of each window; **GROUP BY** combines that timestamp with the tags to analyze; and aggregate functions in **SELECT** compute values for each group. This structure produces one row per **time window + grouping dimension** combination.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between raw data points, time windows, and tag groups.
2. Use **DATE_BIN()** to map timestamps into fixed intervals.
3. Write queries combining **DATE_BIN()**, **GROUP BY**, and **AVG()**, **MIN()**, **MAX()**, **SUM()**, **COUNT()**.
4. Break down results by one or multiple tags such as **site**, **device_id**, and **host**.
5. Choose group granularity suited to the business question and understand the impact of cardinality.
6. Distinguish pre-aggregation filtering in **WHERE** from post-aggregation group filtering in **HAVING**.
7. Understand window alignment, origin timestamps, and time range boundaries.
8. Handle intervals without samples using **DATE_BIN_GAPFILL()**, **INTERPOLATE()**, or **LOCF()** when appropriate.
9. Choose UTC windows or local wall-clock windows with **DATE_BIN_WALLCLOCK()** as needed.
10. Distinguish grouped aggregation from window functions using **OVER()**, and optimize queries for time-series workloads.

## 2. From Raw Points to Windowed Metrics

Suppose the **env_sensor** table stores sensor readings:

| time (UTC) | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 10:00:00 | hcm | s-01 | 28.4 | 65.2 |
| 10:02:00 | hcm | s-01 | 28.6 | 65.0 |
| 10:04:50 | hcm | s-01 | 28.8 | 64.8 |
| 10:01:00 | hcm | s-02 | 29.0 | 61.0 |
| 10:06:00 | hcm | s-01 | 29.1 | 64.5 |
| 10:06:30 | hn | s-03 | 27.8 | 58.4 |

Each row is one sample at a single timestamp. If a dashboard needs 5-minute average temperature per device, you do not want those six raw rows back. You want results like:

| window_start (UTC) | site | device_id | avg_temperature_c | sample_count |
|---|---|---|---:|---:|
| 10:00:00 | hcm | s-01 | 28.6 | 3 |
| 10:00:00 | hcm | s-02 | 29.0 | 1 |
| 10:05:00 | hcm | s-01 | 29.1 | 1 |
| 10:05:00 | hn | s-03 | 27.8 | 1 |

Rows are grouped by two criteria:

- 5-minute windows starting at 10:00, 10:05, 10:10, ...
- Tags **site** and **device_id** identifying the device group within each window.

Each output row represents one **window + site + device_id** combination. Changing the tags in **GROUP BY** changes both the granularity and the number of returned rows.

## 3. Basic Aggregate Functions

InfluxDB 3 SQL supports standard aggregate functions:

| Function | Meaning | Usage Example |
|---|---|---|
| **AVG(column)** | Average of non-NULL values | Average temperature |
| **MIN(column)** | Minimum value | Lowest temperature |
| **MAX(column)** | Maximum value | Highest temperature |
| **SUM(column)** | Sum of values | Total bytes or normalized counters |
| **COUNT(*)** | Row count | Number of records in the group |
| **COUNT(column)** | Count of non-NULL values in column | Number of samples with valid temperature |

Example aggregating all data over a selected range:

```sql
SELECT
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS valid_samples
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z';
```

This query returns one row for the entire filtered dataset. When **GROUP BY** is added, aggregate functions are computed separately per group. **COUNT(*)** counts rows; **COUNT(temperature_c)** skips rows where temperature is NULL. Do not interpret the valid sample count as the number of device transmissions if a single row can hold multiple fields or if data was normalized differently.

For cumulative counters such as total bytes transmitted since process startup, **SUM()** across counter readings is usually not the total traffic during the period. Compute deltas between readings or ingest a dedicated delta field before summing. Choose aggregates based on metric semantics, not merely column numeric type.

## 4. DATE_BIN(): Splitting Timestamps into Fixed Windows

### 4.1 Syntax and Meaning

In InfluxDB 3 SQL, **DATE_BIN()** calculates the start timestamp of the window containing the input timestamp:

```sql
DATE_BIN(interval, time_expression[, origin_timestamp])
```

- **interval**: window length, such as **INTERVAL '5 minutes'** or **INTERVAL '1 hour'**.
- **time_expression**: usually the table's **time** column.
- **origin_timestamp**: anchor timestamp to align window boundaries; if omitted, defaults to the Unix epoch.

Example:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:10:00Z';
```

Timestamp `10:02:00` maps to `10:00:00`; timestamp `10:06:00` maps to `10:05:00`. **DATE_BIN()** only generates a window label for each row. To compute one value for the whole window, combine it with aggregate functions and **GROUP BY**.

### 4.2 Commonly Used Intervals

| Interval | Common Purpose |
|---|---|
| **INTERVAL '10 seconds'** | High-frequency metrics |
| **INTERVAL '1 minute'** | Near-real-time operational dashboards |
| **INTERVAL '5 minutes'** | Sensor and infrastructure monitoring |
| **INTERVAL '1 hour'** | Hourly reports |
| **INTERVAL '1 day'** | Daily reports |
| **INTERVAL '1 week'** | Weekly trend analysis |
| **INTERVAL '1 month'** | Monthly reports aligned to calendar boundaries |

**DATE_BIN()** supports units from nanosecond, microsecond, millisecond, second, minute, hour, day, and week through month, year, and century per InfluxDB 3 documentation. Choose a length suited to data cadence and analysis goals. Too small a window produces many rows; too large a window masks short-term fluctuations.

### 4.3 Origin Timestamp and Boundary Alignment

By default, **DATE_BIN()** aligns windows to the Unix epoch. You can pass an origin to shift boundaries:

```sql
SELECT
  DATE_BIN(
    INTERVAL '15 minutes',
    time,
    TIMESTAMP '1970-01-01T00:05:00Z'
  ) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
GROUP BY 1;
```

The origin in this example offsets the 15-minute boundaries by 5 minutes from the default. Standardize origins across dashboards, reports, and aggregation jobs; if different places use different origins, the same timestamp can fall into different windows.

Do not pick arbitrary origins just to make display labels look nice. Derive boundaries from business requirements, such as whether windows start at minute 0 or minute 5 of each hour.

## 5. Aggregating by Time Windows with GROUP BY

### 5.1 First Query: 5-Minute Average

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1
ORDER BY 1;
```

**GROUP BY 1** refers to the first expression in the **SELECT** list—here, the window value generated by **DATE_BIN()**. Each window gets one row with the average temperature. Using an ordinal avoids colliding aliases with the source column and is demonstrated in InfluxDB 3 SQL documentation.

### 5.2 Adding Multiple Metrics in the Same Window

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  AVG(humidity_pct) AS avg_humidity_pct,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1
ORDER BY 1;
```

A single scan can return multiple metrics for the same window. Aggregates are calculated over rows belonging to that window. Select metrics that belong together meaningfully; if fields have different types or sampling rates, inspect each field's interpretation and completeness separately.

### 5.3 Understanding Ordinal GROUP BY

In the example:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
GROUP BY 1, site;
```

- **1** is the window expression in the first SELECT column.
- **site** is an additional tag dimension.
- **AVG(temperature_c)** is an aggregate, so this field does not belong in GROUP BY.

In SQL, any non-aggregated column in SELECT must appear in **GROUP BY**. Do not include a raw measurement field in SELECT unless you aggregate it or group by it.

## 6. Aggregating Across Multiple Tag Dimensions

### 6.1 One Tag Dimension: By Site

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(*) AS row_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

The result has one row per **5-minute window + site** combination. All devices at the same site are aggregated together in that window. This is suitable when a dashboard compares locations without drilling down to individual devices.

### 6.2 Two Tag Dimensions: By Site and Device

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

Each window, site, and device combination gets its own row. Results are finer-grained than grouping solely by site. Use this form to spot a specific sensor whose temperature deviates from peers at the same location.

### 6.3 Three or More Tag Dimensions

Additional tags can be added when deeper breakdown is needed, such as **region**, **rack**, **host**, **service**, or **firmware_version**:

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  device_id,
  firmware_version,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '48 hours'
GROUP BY 1, site, device_id, firmware_version
ORDER BY window_start, site, device_id, firmware_version;
```

Each added dimension can multiply group counts rapidly. With 10 sites, 100 devices per site, and 4 firmware versions per device in the query range, potential combinations can reach thousands. Add tag dimensions only when they answer a concrete analytical question.

### 6.4 Choosing Granularity by Question

| Question | GROUP BY |
|---|---|
| System-wide average temperature every 5 minutes | **1** |
| Comparison across locations | **1, site** |
| Monitoring each sensor within a site | **1, site, device_id** |
| Checking by region and host | **1, region, host** |
| Analyzing by service and version | **1, service, version** |

## 7. WHERE and HAVING: Filter Before or After Aggregation?

### 7.1 WHERE Filters Data Points Before Grouping

Use **WHERE** to restrict the time range, site, device, or raw value conditions:

```sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
  AND site = 'hcm'
  AND temperature_c IS NOT NULL
GROUP BY 1, site;
```

`WHERE` predicates decide which points enter the aggregation. Any devices or timestamps excluded here do not contribute to `AVG`/`MIN`/`MAX`/`COUNT`.

### 7.2 HAVING Filters Groups After Aggregation

Use **HAVING** when conditions depend on aggregate results:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site
HAVING AVG(temperature_c) >= 30
   AND COUNT(temperature_c) >= 3
ORDER BY window_start, site;
```

This example retains only groups with an average temperature of at least 30°C and at least three valid samples. Groups failing the check are discarded after aggregation is calculated.

### 7.3 Do Not Replace HAVING with WHERE

You cannot evaluate conditions on `AVG` before groups are formed. Practical rule:

- **WHERE**: filters individual input rows, e.g. `time`, `site`, `temperature_c`.
- **GROUP BY**: defines groups by window and tags.
- **HAVING**: filters groups based on `AVG`, `COUNT`, `MAX`, or aggregate expressions.

To detect raw samples exceeding a threshold, use `WHERE`. To find windows whose group average exceeds a threshold, use `HAVING`.

## 8. Time Boundaries and Window Timestamps

### 8.1 Windows Align Independently of WHERE

**DATE_BIN()** aligns window boundaries using the interval and origin, independent of the `WHERE` start timestamp. For example:

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:30:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:30:00Z'
GROUP BY 1
ORDER BY 1;
```

Results can carry window labels `10:00` and `11:00`, even though `WHERE` starts at `10:30`. Aggregate values use only rows within the filtered time range; the `10:00` label merely denotes the `10:00–11:00` window. Do not mistake the window label as evidence that the query read data prior to `10:30`.

### 8.2 Use Half-Open Intervals When Batching

When running consecutive batches, use an inclusive lower bound and an exclusive upper bound:

```sql
-- Batch 1
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'

-- Batch 2
WHERE time >= TIMESTAMP '2026-12-07T11:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T12:00:00Z'
```

A point exactly at `11:00` belongs only to the second batch. This avoids double-counting boundary points in hourly/daily reports.

### 8.3 Synchronize Time Ranges with Reporting Windows

If all report windows should be full windows, align `WHERE` start/end bounds to exact interval and origin boundaries. When alignment is not possible, treat leading or trailing windows as partial and annotate them clearly on dashboards/reports. Avoid comparing a full window against one containing only a few minutes of data without notation.

## 9. UTC Windows vs. Local Wall-Clock Time

### 9.1 DATE_BIN Defaults to Epoch Alignment

By default, **DATE_BIN()** uses the Unix epoch as its origin. With a 1-hour interval, boundaries are UTC hours. With a 1-day interval, boundaries are UTC midnight. If business reports require local days, UTC boundaries will not match local midnight at the operating site.

For example, a UTC day begins at 07:00 in the Vietnam `UTC+7` time zone. Thus, a "Vietnam business day" report may need local-time alignment.

### 9.2 DATE_BIN_WALLCLOCK for Local Wall-Clock Time

**DATE_BIN_WALLCLOCK()** divides windows by the wall-clock time of a timezone-aware time expression:

```sql
SELECT
  DATE_BIN_WALLCLOCK(
    INTERVAL '1 day',
    TZ(time, 'Asia/Ho_Chi_Minh')
  ) AS local_day,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-12-03T00:00:00Z'
GROUP BY 1, site
ORDER BY local_day, site;
```

This example uses the **Asia/Ho_Chi_Minh** time zone to set boundaries by local day. Choose **DATE_BIN_WALLCLOCK()** when the requirement is "each day on the local site's clock"; if the requirement is uniform absolute intervals in UTC, use **DATE_BIN()**.

In time zones with daylight saving time (DST), wall-clock boundaries can skip or repeat. Verify DST rules and origins; do not assume every local day is always 24 hours long.

**DATE_BIN_WALLCLOCK()** supports intervals from nanosecond to week; it does not support month, year, or century. When monthly calendar aggregation is required, determine time zone and month-boundary handling separately, then verify against your running version's documentation.

## 10. Handling Intervals Without Data

### 10.1 Why Can Windows Be Missing?

If no points arrive during a window, a standard **DATE_BIN()** query produces no row for that window. For instance, if a sensor stops reporting for 15 minutes, results jump from `10:00` to `10:20` without rows for `10:05`, `10:10`, and `10:15`.

This differs from a measured value of `0`. Missing rows mean no matching points existed in the window; you cannot infer that the sensor measured `0°C`.

### 10.2 DATE_BIN_GAPFILL Generates Rows for Empty Windows

Use **DATE_BIN_GAPFILL()** when rows are needed for windows without samples:

```sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1, site
ORDER BY window_start, site;
```

The gapfill function requires time bounds in `WHERE`. For windows with no samples, the query inserts rows with the window-start timestamp and `NULL` aggregate values. Group columns in `GROUP BY` are populated for the corresponding group.

According to InfluxDB 3 Core documentation, `DATE_BIN_GAPFILL` supports intervals from nanosecond to week; month, year, and century intervals are currently unsupported. Check version limitations before deploying to production.

### 10.3 INTERPOLATE and LOCF

You can pair it with **INTERPOLATE()** or **LOCF()** to fill `NULL` values produced by gapfill:

```sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
  site,
  INTERPOLATE(AVG(temperature_c)) AS interpolated_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1, site
ORDER BY window_start, site;
```

- **INTERPOLATE()** estimates values between preceding and following non-null values.
- **LOCF()** (last observation carried forward) carries the most recent valid preceding value into empty windows.

Do not treat interpolated or LOCF values as actual measurements. Use them to smooth charts or preserve display state when business rules permit. For alerts, audits, counters, and safety-critical data, keep a clear distinction between real measurements, filled values, and periods with no data.

## 11. Multi-Level Aggregation

A dashboard might need both a site-level view and a per-device view. You can run two queries or issue two separate result sets via the client; what matters is keeping the right grouping level in each result.

### 11.1 By Site

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

### 11.2 Per Device

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

These two queries return different levels of granularity. Do not simply average per-device averages to derive the site average if devices have unequal sample counts. To calculate an accurate site average, aggregate directly over points belonging to the site or retain sums and counts to compute a weighted average.

### 11.3 Averaging Averages Can Be Wrong

Example:

- Device A has 100 samples with an average temperature of 20°C.
- Device B has 10 samples with an average temperature of 30°C.

The simple mean of the two averages is 25°C, whereas the true average across all 110 samples is:

```text
(100 × 20 + 10 × 30) / 110 = 20.91°C
```

When performing multi-level rollups, preserve **SUM** and **COUNT** (or necessary statistics) to recompute weighted averages. Never take the `AVG` of `AVG`s when group sample sizes differ.

## 12. GROUP BY Aggregation vs. OVER() Window Functions

Both mention "windows" yet produce different outputs.

### 12.1 GROUP BY Reduces Row Count

```sql
SELECT
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY site;
```

Each site has only one aggregated row. Individual point timestamps no longer appear as separate rows.

### 12.2 Window Functions Retain Every Row

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c,
  AVG(temperature_c) OVER (PARTITION BY site) AS site_avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY site, time;
```

**OVER (PARTITION BY site)** computes the average per site group while keeping every original row in the result. This is an SQL window function, distinct from grouping points into time windows with **DATE_BIN()** and **GROUP BY**.

Use **GROUP BY** when downsampling to return one row per group. Use **OVER()** when keeping each point while attaching a group reference statistic.

## 13. Practice: 5-Minute Temperature Aggregation per Device

**Context:** **telemetry** database, **env_sensor** table. Each point has a timestamp, **site**/**device_id** tags, and **temperature_c**/**humidity_pct** fields. Goal: inspect average, min, and max temperature and valid sample count per device over the last 6 hours.

### Step 1 — Inspect Input Data

```sql
SELECT time, site, device_id, temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
ORDER BY time DESC
LIMIT 20;
```

Confirm the table has data, timestamps lie within the expected range, and device tags hold valid values.

### Step 2 — Aggregate by 5 Minutes and Two Tag Dimensions

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

Reading the output:

- **window_start** is the start timestamp of the 5-minute window.
- **site** and **device_id** identify the aggregated series.
- **avg_temperature_c**, **min_temperature_c**, and **max_temperature_c** describe the temperature distribution in the window.
- **sample_count** shows the number of non-NULL temperature values included in the statistics.

### Step 3 — Keep Only Groups with High Average Temperature

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
HAVING AVG(temperature_c) >= 30
ORDER BY window_start, site, device_id;
```

`HAVING` filters groups after computing the average. The query does not return every point above 30°C; it returns windows where the group's average temperature meets the threshold.

### Step 4 — Aggregate by Site for Comparison

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

This is a higher-level aggregation merging all devices at the same site. Do not directly compare `sample_count` from a 5-minute query against a 1-hour query without accounting for the different window lengths.

### Step 5 — Check Data Gaps

If a dashboard needs to display windows without samples, try **DATE_BIN_GAPFILL()** with explicit time bounds. Keep `NULL` values to recognize gaps before deciding whether to apply interpolation or LOCF.

## 14. Performance and Query Design

### 14.1 Bound the Time Range Before Aggregating

Place a **time** condition in `WHERE` to restrict the input data read. A 5-minute query over one day of data is completely different from a 5-minute query over years of history. Explicit time ranges bound execution work and make reports reproducible.

InfluxDB 3 Core currently enforces a query time range limit of roughly 72 hours. When longer reports are needed, verify the limits of your running version/configuration and consider splitting history into smaller non-overlapping batches. Do not assume a multi-day query behaves identically across all InfluxDB 3 products.

### 14.2 Filter Tags Early

If only the HCM site is needed, add **site = 'hcm'** in `WHERE`. Do not read all sites and filter them out in the application layer when SQL can evaluate the predicate directly.

### 14.3 Avoid Unnecessary Tags in GROUP BY

Each added tag increases group count. Grouping by **site** suits overview dashboards; grouping by **site, device_id, firmware_version, rack** is only appropriate when drilling down to that exact level is truly required.

### 14.4 Choose an Interval Balancing Resolution and Cost

- Interval too small: many rows, many groups, large responses.
- Interval too large: obscures spikes and short-term fluctuations.
- Appropriate interval: matches collection cadence, dashboard refresh rate, and operational questions.

A system-wide dashboard might use 5- or 15-minute windows; daily reports might use 1-hour or 1-day windows. These are starting baselines to benchmark, not rigid rules.

### 14.5 Select Only Needed Aggregates

If only the mean is needed, do not compute extra unused selectors or statistics. Conversely, when evaluating volatility, looking solely at `AVG` can mask spikes; include `MIN`/`MAX` or percentiles as required.

### 14.6 Use HAVING for Thresholds on Aggregated Results

Do not push aggregate conditions down into `WHERE`. `WHERE` narrows the point set before calculation; `HAVING` filters groups after calculation. Misplacing them alters statistical meaning.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Query returns more rows than expected | Extra tags in `GROUP BY` or missing `DATE_BIN` | Inspect every expression in `GROUP BY` |
| Each device gets its own row despite wanting site totals | `device_id` present in `GROUP BY` | Remove `device_id` from `GROUP BY` and `SELECT` |
| Site average mismatches device averages | Unweighted `AVG` of `AVG`s | Compute directly from points or use `SUM`/`COUNT` |
| Window label precedes `WHERE` start | `DATE_BIN` aligns to origin, not `WHERE` | Check window start timestamp and input data |
| Missing rows at gaps | Using `DATE_BIN` instead of `DATE_BIN_GAPFILL` | Decide whether empty windows need generated rows |
| Empty values interpreted as 0 | Client replaces `NULL` with `0` | Keep `NULL` or deliberately fill with interpolate/locf |
| Query fails with `GROUP BY` error | Non-aggregated column missing from `GROUP BY` | Add tag/expression to `GROUP BY` or aggregate it |
| Daily report offset from local time | `DATE_BIN` aligned to UTC/epoch | Consider `DATE_BIN_WALLCLOCK` and time zones |
| Group count explodes | Grouping by high-cardinality tags | Drop unneeded dimensions, bound time range |
| `HAVING` does not filter groups as expected | Using raw-data condition or unsuitable alias | Rewrite explicit aggregate condition in `HAVING` |

## 16. Self-Check Exercises

### Exercise A — 5-Minute Aggregation

Requirement: compute average temperature every 5 minutes over the last hour.

**Answer:**

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1
ORDER BY 1;
```

### Exercise B — Grouping by Multiple Tags

Requirement: compute average temperature every 10 minutes by `site` and `device_id`.

**Answer:**

```sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '12 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

### Exercise C — Post-Aggregation Filtering

Requirement: return only 15-minute windows with average temperature above 32°C.

**Answer:**

```sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 day'
GROUP BY 1, site
HAVING AVG(temperature_c) > 32;
```

### Exercise D — Empty Windows

Requirement: why does a 5-minute interval with no points not appear in standard `DATE_BIN` output?

**Answer:** `DATE_BIN` only labels existing rows; it does not synthesize rows for empty windows. Use `DATE_BIN_GAPFILL` with time bounds when rows with `NULL` aggregates are needed.

### Exercise E — Choosing Tag Dimensions

Requirement: a dashboard only compares average temperature across sites. Should you `GROUP BY device_id`?

**Answer:** No. `GROUP BY 1, site` yields one row per window/site; adding `device_id` splits results by individual device and changes the analytical question.

### Exercise F — Weighted Average

Device A has 100 samples averaging 20°C; Device B has 10 samples averaging 30°C. Why is the `AVG` of those two averages not the overall average across all samples?

**Answer:** The two groups have different sample counts. The sample-weighted average is `(100 × 20 + 10 × 30) / 110 ≈ 20.91°C`, not 25°C.

## 17. Pre-Dashboard Query Checklist

- [ ] Identified which time and tag dimensions the question requires aggregating over.
- [ ] Chosen an interval suited to ingest frequency and dashboard resolution.
- [ ] Used `DATE_BIN` with a consistent origin.
- [ ] Bounded the time range in `WHERE`.
- [ ] Included required grouping tags in `GROUP BY`.
- [ ] Excluded unnecessary high-cardinality tags from grouping.
- [ ] Chosen the right aggregate and understood `NULL` handling.
- [ ] Distinguished `WHERE` from `HAVING`.
- [ ] Checked whether leading/trailing window labels can fall outside time bounds.
- [ ] Decided how to handle windows with no data: leave missing, gapfill, interpolate, or LOCF.
- [ ] Selected UTC or wall-clock time zone appropriate for the report.
- [ ] Avoided taking the `AVG` of `AVG`s when a weighted average is needed.

## 18. Conclusion

Time-series aggregation in InfluxDB 3 SQL combines three pieces: **DATE_BIN()** maps timestamps to windows, **GROUP BY** defines time and tag dimensions, and functions such as **AVG()**, **MIN()**, **MAX()**, **SUM()**, and **COUNT()** calculate metrics per group. `WHERE` restricts points before aggregation; `HAVING` filters grouped results afterward. When empty windows are needed, use `DATE_BIN_GAPFILL` and only fill values with `INTERPOLATE`/`LOCF` when business rules allow it. Choosing the right interval, origin, time zone, and tag dimensions ensures dashboards reflect data at the proper granularity while controlling group counts and query cost.

### Official Documentation

- [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/).
- [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
