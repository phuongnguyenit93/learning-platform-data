# Choosing Aggregation Windows Based on Chart Width and Sampling Interval

> **Chapter:** Dashboards and Alerts. **Scope:** Selecting the time interval per displayed point (aggregation window/downsampling step) based on time range, plot area width, and actual sampling interval. This lesson uses InfluxDB OSS 2.x with Flux while contrasting InfluxQL and InfluxDB 3 SQL syntaxes to avoid using the wrong variables across products. The focus is on chart resolution and the statistical meaning of aggregations; it does not cover building full dashboards or configuring notification endpoints in depth.

## 1. Why Must You Choose an Aggregation Window?

A sensor might send data every 5 seconds, equivalent to 17,280 points/day per series. When displaying 30 days on a panel 1,200 pixels wide, plotting all half-million-plus points per series does not help viewers discern additional detail at that screen resolution. Querying and transferring too many points increases InfluxDB load, response time, dashboard memory usage, and chart clutter.

Time-based downsampling groups multiple source points into a window and computes a representative value for that window. For example, `mean` produces the average, `max` preserves peaks, and `last` takes the final value. The result typically has fewer points, matching the chart width.

The key is choosing a window wide enough to avoid returning too many points, yet not so wide that it erases the signal you need to observe. The same measurement may need different aggregation steps when users view 15 minutes, 24 hours, or 30 days.

### Distinguishing Four Time Intervals

| Concept | Meaning | Example |
|---|---|---|
| Sampling interval | Interval between two source emissions | Sensor sends every 10 seconds |
| Aggregation window | Time span over which samples are grouped into one result | Average every 90 seconds |
| Dashboard refresh interval | Frequency at which the dashboard re-runs queries | Refreshes every 30 seconds |
| Retention period | Duration data is retained in the bucket | Raw data kept for 30 days |

These four values serve different purposes. Refreshing every 10 seconds does not give a sensor more new samples if it only emits once per minute. A 30-day retention also does not mean a 30-day chart must return raw points.

### Learning Objectives

After this lesson, you will be able to:

- Calculate an aggregation interval from the time range and plot area width.
- Factor the sampling interval into decisions to avoid generating many empty windows.
- Choose `mean`, `max`, `min`, `last`, `count`, or `sum` based on metric semantics.
- Use `v.windowPeriod` in InfluxDB 2.x dashboards.
- Use the right Grafana interval macros for Flux, InfluxQL, and SQL.
- Understand how `aggregateWindow()` handles group keys, timestamps, and empty windows.
- Distinguish display resolution from alert evaluation cadence.
- Recognize when pre-aggregating data is necessary instead of recomputing on every dashboard load.

## 2. Formula for Choosing an Aggregation Step from Chart Width

### 2.1. Identify the Inputs

Let:

- `T`: time range being viewed, in seconds (`stop - start`).
- `W`: actual width of the plot area inside the panel, in pixels.
- `r`: target number of points per pixel. For typical trend lines, start with `r = 1`; if more detail is needed, try `r = 1.5` or `2`.
- `S`: typical sampling interval of the data source, in seconds.
- `E`: aggregation step to choose.

Target number of points per series:

\[
N_{\text{target}} = W \times r
\]

Minimum step per screen resolution:

\[
E_{\text{pixel}} = \frac{T}{N_{\text{target}}}
                 = \frac{T}{W \times r}
\]

If aggregation is needed, do not choose a window smaller than the typical sampling interval. Starting step:

\[
E_{\text{candidate}} = \max(E_{\text{pixel}}, S)
\]

Then round **up** to a human-readable interval, such as 10 seconds, 30 seconds, 1 minute, 5 minutes, or 1 hour. Rounding down can cause the point count to exceed the display budget.

This is a practical design rule, not a hard limit of InfluxDB. If data is sampled irregularly, use the median interval between recent samples as the initial `S`; also inspect packet-loss rates and actual timestamp distributions.

### 2.2. When Is Aggregation Unnecessary?

If:

\[
E_{\text{pixel}} < S
\]

then the estimated number of raw points in the time range already does not exceed the target point count:

\[
N_{\text{raw}} \approx \frac{T}{S} < W \times r
\]

In this case, reading raw points usually preserves detail better. There is no need to create 1-second windows for a sensor that only emits every 10 seconds; most windows would be empty or contain at most one sample.

If you want to smooth the signal, you may intentionally pick a window larger than `S`, but that is a data analysis choice rather than a pixel budget requirement.

### 2.3. Rounding Up to Readable Intervals

A commonly used set of intervals:

| Magnitude | Suggested Steps |
|---|---|
| Seconds | 1s, 2s, 5s, 10s, 15s, 30s |
| Minutes | 1m, 2m, 5m, 10m, 15m, 30m |
| Hours | 1h, 2h, 3h, 6h, 12h |
| Days | 1d, 2d, 7d |
| Calendar | 1w, 1mo, 1y |

You are not forced to use this exact set. Pick steps compatible with source cadence, how users read charts, and business boundaries. Intervals like 90 seconds or 20 minutes are equally valid if they fit the point budget cleanly.

### 2.4. Calculation Example

Suppose a panel has a plot area 1,200 pixels wide, displays one sensor series emitting a sample every 10 seconds, and uses `r = 1`.

| Time Range | `T` (seconds) | `E_pixel = T/1200` | Compared to `S = 10s` | Step to Try |
|---|---:|---:|---|---|
| 15 minutes | 900 | 0.75s | Smaller than sampling interval | Raw points |
| 24 hours | 86,400 | 72s | Larger than sampling interval | 90s |
| 7 days | 604,800 | 504s = 8.4m | Larger than sampling interval | 10m |
| 30 days | 2,592,000 | 2,160s = 36m | Larger than sampling interval | 1h |

For 24 hours and a 90-second step:

\[
\frac{86{,}400}{90} = 960
\]

The chart receives roughly 960 points per series, less than 1,200 pixels. Choosing 1 minute produces around 1,440 points, slightly above the one-point-per-pixel budget; choosing 2 minutes drops to 720 points, yielding a smoother trend line with slightly less detail.

### 2.5. Account for Series Count, Not Just One Line

The pixel budget typically applies per displayed series. Total returned values are approximately:

\[
N_{\text{total}} \approx
N_{\text{series}} \times N_{\text{windows per series}}
\]

For example, 40 hosts at 960 points each produce about 38,400 values before dashboard processing. If a panel plots hundreds or thousands of series, filter tags, reduce series count, enlarge the window, or split panels by group. Increasing the window does not substitute for controlling cardinality and series count.

## 3. Sampling Interval Determines Observable Detail

### 3.1. Fixed Sampling Cadence

For a source emitting regularly every 10 seconds:

- A 2-second window adds no extra information; most windows have no samples.
- A 10-second window typically has around one sample per window.
- A 1-minute window groups roughly six samples.
- A 5-minute window groups roughly thirty samples.

If the goal is a steady trend, 1–5 minutes may work well. If you need to detect short spikes, a wide window with `mean` can make spikes vanish; consider `max` or keeping raw data in a detail panel.

### 3.2. Irregular Sampling Cadence

Some systems emit data on events, experience jitter, or drop connectivity. Do not infer `S` from a theoretical setting if actual data differs significantly.

Inspect:

1. Gaps between consecutive `_time` values in the same series.
2. Median and high percentiles of inter-sample gaps.
3. Number of missing intervals or disconnect durations.
4. Differences across sensor/host types.

If one sensor emits every 5 seconds and another emits every minute, do not force both into the same cadence merely because they share a measurement. You can keep the same dashboard while grouping queries or panels by cadence.

### 3.3. Be Careful with `mean` on Irregular Data

`mean` in `aggregateWindow()` averages the samples present in the window, with every sample contributing equally. If a sensor emits more frequently while values are high and less frequently while values are low, the sample mean may not equal the time-weighted average.

For irregular data:

- Check the distribution of sampling intervals before interpreting `mean`.
- Use intentional resampling/interpolation if the business requires a time-weighted average.
- Show gaps during data loss; do not auto-fill 0 if 0 is not a real measurement.
- Use `count` to see how many samples a window contains if data completeness matters.

## 4. Choosing Aggregation Functions by Metric Semantics

Choosing the right window with the wrong aggregation function still yields a misleading chart.

| Data Type | Usually Appropriate Function | Caveats |
|---|---|---|
| Continuous gauge: temperature, CPU utilization, humidity | `mean` | Smooths trends; may hide short spikes |
| Gauge needing peak thresholds preserved | `max` | Preserves peaks in the window, does not tell how long the peak lasted |
| Gauge needing lower bounds | `min` | Preserves the lowest value |
| Current state or latest value | `last` | Shows the last sample, not an average |
| Events occurring in the window | `count` | Counts present records |
| Per-sample increments, e.g., transactions per batch | `sum` | Only sum when each record represents an independent delta |
| Cumulative counter: `bytes_total`, `requests_total` | `last` to view cumulative total; compute delta/rate before aggregating | Do not sum cumulative counter values |
| Long-tail distribution, latency | `quantile` such as p95/p99 | Requires enough samples; mean can hide tail latency |

### 4.1. Gauge: `mean` and `max` Tell Two Different Stories

Suppose CPU utilization in one minute has 6 samples:

```text
20, 22, 21, 95, 23, 20
```

- `mean` is about 33.5%: describes the average load over the minute.
- `max` is 95%: preserves the highest spike.

If the dashboard only uses `mean`, operators may miss a brief overload burst. For critical metrics, you can show two series/panels (mean and max) or pick `max` for peak-monitoring views.

### 4.2. Counter: Do Not Take `mean`/`sum` Directly on Cumulative Values

A `requests_total` counter increases from 1000 to 1600. Summing 1000 and 1600 does not represent requests in the interval; averaging them is not a rate either.

To display rate, compute the rate between samples first and then aggregate the rate by window. Flux `derivative(unit: 1s)` calculates the per-second rate of change between consecutive records and assumes records are sorted by `_time`. If a counter can reset or wrap, use `increase()` first to normalize the series into the sum of non-negative differences; then compute rate if needed. `increase()` handles resets by assuming the true increase is at least the observed non-negative difference, so some accuracy around reset times may be lost depending on scrape cadence. Never sum raw counter values with `sum`.

### 4.3. Event: `count` Differs from `sum`

If each record is a login event, `count` returns the number of logins in the window. If each record carries a `bytes_sent_delta` field indicating bytes added in a batch, `sum` returns total bytes in the window. The two aggregations have different meanings even though both return a number.

### 4.4. Percentiles for Latency

Latency often has a skewed distribution: most requests are fast while a small tail is very slow. Mean can mask tail latency. In Flux, `aggregateWindow()` supports parameterized custom functions, such as p95:

```flux
|> aggregateWindow(
    every: v.windowPeriod,
    column: "_value",
    fn: (column, tables=<-) =>
        tables |> quantile(q: 0.95, column: column),
    createEmpty: false
)
```

Do not compare p95 values across windows with too few samples as if they had equal statistical reliability. When windows are small, also show `count` or enlarge the window for sufficient sample size.

## 5. Using `aggregateWindow()` in InfluxDB 2.x Dashboards

### 5.1. Automatic Dashboard Variables

Dashboard cells in InfluxDB OSS 2.x provide built-in variables:

| Variable | Meaning |
|---|---|
| `v.timeRangeStart` | Start timestamp selected by the time range selector |
| `v.timeRangeStop` | End timestamp selected by the time range selector |
| `v.windowPeriod` | Window interval computed from cell pixel width aiming for one point per pixel |

Thus, queries automatically adjust resolution when users change the time range or resize cells without manually editing `every`.

### 5.2. Flux Example Using Automatic Window

Suppose bucket `telemetry` has measurement `environment`, field `temperature_c`, tag `sensor_id`:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean")
```

This query:

1. Uses the dashboard time range.
2. Filters the exact measurement and field to reduce data processed.
3. Uses `v.windowPeriod` to choose the window based on cell width.
4. Computes the mean in each window.
5. Drops empty windows so tables with no samples are not created.

Tags like `sensor_id` still distinguish series if they remain in the input data's group key. If you want to merge or split groups differently, adjust the group key intentionally before aggregating.

### 5.3. Fixed 90-Second Step Example

When comparing against automatic results or when a dashboard requires a fixed resolution:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 90s,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean_90s")
```

A fixed step is useful when comparing reports across views. In exchange, when the time range or panel width changes drastically, the number of returned points no longer scales automatically with pixels.

### 5.4. Keeping Each Sensor Separate

If you want one line per sensor, keep the `sensor_id` tag in the group key. Explicit example:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> group(columns: ["sensor_id"])
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
    |> sort(columns: ["_time"])
```

Only include tags needed to distinguish series in `group()`. Grouping by high-cardinality tags creates many series and increases total point count. Do not group by `_time` before `aggregateWindow()`, because having `_time` in the group key prevents windows from grouping timestamps as intended.

### 5.5. Group Key and Output Column Caveats

`aggregateWindow()` requires `_start` and `_stop`, usually produced by `range()`. It is designed for data where `_time` is not in the group key.

After aggregation:

- The aggregated value is written to `_value`.
- `_time` is reassigned from `timeSrc`; default is `_stop`.
- `timeDst` defaults to `_time`.
- Columns outside the group key, other than the aggregated column, may be dropped from the output.

If charts or downstream transformations need a specific tag/column, keep it in the group key or structure the pipeline to preserve the required metadata. Do not assume all input columns remain intact after `aggregateWindow()`.

### 5.6. Empty Windows and Missing Data

`aggregateWindow()` defaults to `createEmpty: true`. For dashboards of sparse sensors or disconnect gaps, you should usually set `createEmpty: false` explicitly to avoid generating unnecessary empty windows.

Notes:

- Aggregate functions can produce empty tables when `createEmpty: true`.
- Selector functions such as `last` are designed to drop empty tables.
- A window without samples does not mean the value is 0.
- If disconnects need to be represented, build separate freshness/gap-detection logic; do not fill 0 to pretend the sensor measured zero.

### 5.7. Representative Timestamp for a Window

By default, `timeSrc: "_stop"` assigns `_time` to the end boundary of the window. You can choose `_start` if you want points anchored at the start of the window:

```flux
|> aggregateWindow(
    every: v.windowPeriod,
    fn: mean,
    timeSrc: "_start",
    timeDst: "_time",
    createEmpty: false
)
```

This affects where points appear on the time axis and how viewers interpret the aggregation interval. Keep a consistent convention across panels of the same type.

### 5.8. Calendar Windows and Timezones

A `1d` interval is typically interpreted as a 24-hour duration. Reports aligned to local calendar days require attention to timezones and day boundaries. Flux `aggregateWindow()` supports `location` for calendar windows and `offset` to shift boundaries.

A common pitfall: Flux calculates weeks by default starting from the Unix epoch 1970-01-01, which was a Thursday, so `every: 1w` starts weeks on Thursday by default. If weekly reports should start on Monday, Flux documentation instructs using `offset: -3d`.

Do not use `offset` to fix inaccurate source timestamps. Offset only shifts aggregation window boundaries.

## 6. Automatic Interval Selection in Grafana

### 6.1. Grafana Computes Interval from Range and Panel Width

Grafana calculates `$__interval` based on the time range and the maximum number of data points a panel can display; panel width influences resolution. Approximate formula:

\[
\text{\$__interval} \approx
\frac{\text{time range}}{\text{panel resolution}}
\]

When a panel is wider, Grafana can choose a smaller interval. When users inspect longer history, the interval typically grows to keep point counts within bounds.

### 6.2. Flux in Grafana

With an InfluxDB data source configured for Flux, use the Flux variable `v.windowPeriod`:

```flux
from(bucket: "telemetry")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false
    )
```

Grafana substitutes time range/window macros with values from the current dashboard. Check the query inspector when you need to see the actual substituted interval.

### 6.3. Setting Min Time Interval to Match Source Cadence

In Grafana's InfluxDB data source settings, `Min time interval` sets a floor for the auto group-by interval. Grafana recommends matching this value to the data write frequency.

Examples:

| Write Cadence | Min Time Interval to Try |
|---|---|
| 1 second | 1s |
| 10 seconds | 10s |
| 30 seconds | 30s |
| 1 minute | 1m |
| 5 minutes | 5m |

If a sensor only writes every minute while a panel creates 10-second windows, many windows will be empty or have only one point; raising min interval to 1m prevents the query from requesting resolution that does not exist in the data. You can override min interval at the panel level when a specific panel needs a different resolution.

`Min time interval` is a floor for auto group-by, not a command that alters the sampling interval or resamples data inside InfluxDB.

### 6.4. InfluxQL in Grafana

With InfluxQL, the `$__interval` macro is used inside `GROUP BY time()`:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE $timeFilter
GROUP BY time($__interval), "sensor_id"
fill(null)
```

If a fixed interval is needed to compare metrics across views, replace `$__interval` with a specific duration such as `time(1m)`. Note that `GROUP BY time()` requires an aggregate/selector function and a time range in `WHERE`.

### 6.5. InfluxDB 3 SQL

InfluxDB 3 does not support Flux. With InfluxDB 3, use SQL and `DATE_BIN()` to group timestamps into time bins:

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS time,
    sensor_id,
    AVG(temperature_c) AS mean_temperature
FROM environment
WHERE
    time >= NOW() - INTERVAL '24 hours'
GROUP BY 1, sensor_id
ORDER BY time
```

In Grafana, the `$__dateBin(time)` macro can be used to choose the bin interval automatically per panel:

```sql
SELECT
    $__dateBin(time),
    sensor_id,
    AVG(temperature_c) AS mean_temperature
FROM environment
WHERE $__timeFilter(time)
GROUP BY 1, sensor_id
ORDER BY 1
```

Confirm the query editor and InfluxDB/Grafana versions in use support the exact macro. Do not paste `v.windowPeriod` into SQL or `$__interval` into Flux as though they were the same syntax.

## 7. Comparing the Same Data at Multiple Resolutions

Suppose a sensor sends every 10 seconds over 24 hours, and the panel is 1,200 pixels wide:

| Query | Window | Est. Max Points/Series | Visual Result |
|---|---|---|---|
| Raw | None | 8,640 | More points than pixels; costly to query and render |
| Mean | 30s | 2,880 | Still well above budget |
| Mean | 90s | 960 | Fits roughly one point per pixel |
| Mean | 5m | 288 | Very clean trend, reduced detail |
| Max | 90s | 960 | Preserves spikes within each window |
| Last | 90s | 960 | Displays final state/sample of each window |

There is no single right window for every panel. An operational dashboard might use:

- 7-day overview panel: mean every 10 minutes.
- 1-hour detail panel: raw or mean every 10 seconds.
- Over-temperature threshold panel: max every 1 minute.
- Sensor status panel: last every 30 seconds.

Name panels/legends to reflect the aggregation, e.g., `CPU mean / 5m` or `CPU max / 1m`. Otherwise, viewers might mistake a `max` value for sustained load across the whole window.

## 8. Dashboard Resolution Is Not Alert Resolution

Dashboards are optimized for humans viewing trends across finite pixel widths. Alerts are optimized for detecting business conditions in a timely manner. Do not mechanically reuse an overview panel's window for an alert.

For example:

- Sensor sends every 10 seconds.
- 24-hour dashboard uses mean every 90 seconds to show trends.
- An over-temperature alert needs to catch fast spikes: it may evaluate `max` over a 30–60 second window and run evaluation every 10–30 seconds, depending on SLA and system load capacity.
- Pending period is chosen according to how long a violation must persist, not pixel width.

In Grafana, alert rules have `evaluation interval`, `pending period`, and an optional `keep firing for`. The evaluation interval dictates how often the rule runs; the pending period dictates how long the condition must hold before firing. These parameters are separate from dashboard panel intervals.

If an alert needs to catch a 5-second spike but the query uses a 5-minute mean, the spike may vanish before the condition is evaluated. Use `max`, an appropriate percentile, or query raw data at a resolution meeting detection requirements.

## 9. Optimizing Query Count and Data Volume

### 9.1. Every Panel Refresh Generates Queries

In Grafana, each panel sends queries to InfluxDB on dashboard refresh. Query load scales as:

\[
Q_{\text{minute}} =
N_{\text{panels}} \times
N_{\text{queries per panel}} \times
\frac{60}{\text{refresh seconds}} \times
N_{\text{viewers}}
\]

For example, 20 panels with 1 query each refreshing every 10 seconds generates at least 120 queries/minute per viewer. Multiple concurrent viewers multiply the load accordingly.

Ways to reduce load:

- Increase refresh intervals or disable auto-refresh on dashboards that do not need real-time updates.
- Eliminate duplicate panels/queries.
- Filter measurement, field, and tags before aggregating.
- Set min interval to match sampling cadence.
- Use larger windows for long time ranges.
- Enable query caching if supported by your Grafana platform.

### 9.2. Limiting Series and Group Keys

A query returning 1,000 series with 1,000 windows each still produces about one million values. The pixel budget does not automatically bound series count.

- Show only the necessary hosts/sensors.
- Use variables so users select groups instead of plotting all series.
- Avoid grouping by tags with excessive cardinality.
- Check Max series settings on the Grafana data source if dashboards have too many series.
- Split panels by purpose instead of putting every metric into one panel.

### 9.3. When Should You Pre-Aggregate?

`aggregateWindow()` or `DATE_BIN()` computes results at query time. With long time ranges, many dashboards, and multiple viewers, the same aggregation may be recomputed repeatedly.

Consider storing rollup/pre-aggregated data when:

- Dashboards routinely inspect long historical spans.
- Many panels share the same window and aggregation function.
- Raw queries remain slow despite bounded ranges and series.
- Retention policies keep raw data short-term while long-term aggregated metrics are required.

In InfluxDB 2.x, Tasks can write aggregated results to another bucket/measurement on a schedule. Rollup design must define the window, aggregation function, group key, late-data handling, and how backfills fix data. Do not maintain rollups if a dashboard has few viewers and raw queries are already fast enough.

## 10. Common Window Selection Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Many empty points | Window is smaller than sampling interval | Enlarge window or use raw points |
| Spikes disappear | Using `mean` over too wide a window | Use `max`/percentile or shrink the window |
| Chart has too many points | Window is too small for the time range and panel width | Recalculate `T / (W × r)` |
| Chart changes when resizing panel | Auto interval recomputes from pixel width | Expected behavior; set a fixed interval if reproducibility is needed |
| Values differ between edit mode and view mode | Panel width differs so Grafana chooses a different interval | Set fixed Min interval or Max data points |
| Counter shows nonsensical values | `sum`/`mean` applied directly to cumulative counters | Compute delta/rate before aggregating |
| Event totals are too low | Using `mean` instead of `count` | Use `count` or `sum` of deltas with proper semantics |
| Dashboard fails to show disconnects | Filling 0 for windows with no samples | Use null/gaps and dedicated freshness logic |
| Query remains slow despite fewer points | Too many series or weak filters | Filter tags/series, reduce panels and query range |
| Grafana query syntax error | Mixing macros across Flux, InfluxQL, and SQL | Flux: `v.windowPeriod`; InfluxQL: `$__interval`; SQL: `$__dateBin(...)` |
| Using Flux on InfluxDB 3 | Flux is unsupported on InfluxDB 3 | Use SQL/`DATE_BIN()` or a supported query language |
| Alert misses short spikes | Reusing overview interval and long `mean` for alerts | Design dedicated windows/evaluations for detection SLA |

## 11. Lab: Choosing Windows for a Temperature Sensor

### Context

Bucket `telemetry` has measurement `environment`, field `temperature_c`, tag `sensor_id`. Telegraf or a gateway writes one sample every 10 seconds. The dashboard cell is about 1,200 pixels wide.

### Step 1 — Run a Raw Query for 15 Minutes

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.sensor_id == "sensor-17"
    )
    |> sort(columns: ["_time"])
```

Estimated raw point count: `900 / 10 = 90`. Because 90 points is fewer than 1,200 pixels, keeping raw data is appropriate.

### Step 2 — Calculate Window for 24 Hours

\[
E_{\text{pixel}} = \frac{24 \times 60 \times 60}{1200}
                  = 72\text{ seconds}
\]

Since the sampling interval is 10 seconds, choose the next readable window: 90 seconds. Estimated result count: `86,400 / 90 = 960`.

### Step 3 — Run Fixed `aggregateWindow`

```flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.sensor_id == "sensor-17"
    )
    |> aggregateWindow(
        every: 90s,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "mean_90s")
```

Compare the raw curve and the 90-second mean curve. Identify brief spikes smoothed out by the mean.

### Step 4 — Compare `mean` and `max`

Change `fn: mean` to `fn: max`, rerun, and compare. Mean shows average level; max preserves the highest peak in each window. Pick the chart according to the operational question to answer.

### Step 5 — Test Automatic Dashboard Variables

In an InfluxDB OSS 2.x dashboard cell, replace `every: 90s` with:

```flux
every: v.windowPeriod
```

Change the time range from 15 minutes to 24 hours and 7 days. Observe how the window and point count adapt to cell width.

### Step 6 — Test a Different Cadence

Suppose the sensor only writes once per minute. If Grafana uses an auto interval smaller than one minute, set `Min time interval` on the InfluxDB data source to `1m`, then observe empty windows and returned point counts.

### Step 7 — Verify Alert Independence

Create a temperature monitoring query with a window suited to detection time, e.g., `max` every 30 seconds. Set evaluation interval and pending period per business requirements. Compare with the 90-second overview panel to see that the two resolutions serve different goals.

## 12. Pre-Save Dashboard Checklist

- [ ] Identified the default time range and common ranges users select.
- [ ] Measured actual plot area width rather than full-screen width.
- [ ] Know the actual sampling interval of each metric group.
- [ ] Calculated `T / (W × r)` and rounded the window up.
- [ ] If `E_pixel < S`, considered keeping raw points.
- [ ] Selected aggregation functions matching semantics: mean, max, min, last, count, sum, or percentile.
- [ ] Did not sum cumulative counters directly.
- [ ] For irregular data, evaluated the impact of `mean` and sample count per window.
- [ ] Flux queries place `range()` before `aggregateWindow()`.
- [ ] Flux queries use `v.windowPeriod` in InfluxDB UI dashboards.
- [ ] Grafana Flux uses proper Flux macros; InfluxQL uses `$__interval`; SQL uses `DATE_BIN`/corresponding macros.
- [ ] Grafana Min time interval matches write cadence.
- [ ] Checked group keys, series counts, and total returned points.
- [ ] Empty windows are not filled with 0 if 0 is not measured data.
- [ ] Aggregate timestamps are properly interpreted according to `_start`/`_stop`.
- [ ] Tested behavior when resizing panels and changing time ranges.
- [ ] Alerts have independent evaluation intervals/windows matching detection requirements.
- [ ] Refresh interval, panel count, query count, and viewer count stay within InfluxDB capacity.
- [ ] Considered rollups if the same aggregation query runs frequently over long histories.

## 13. Key Takeaways and References

- Aggregation step is driven by time range, pixel width, and sampling cadence; the starting formula is `E = max(T / (W × r), S)`, rounded up.
- If the raw point count is already below the pixel budget, do not downsample just because you can.
- Choose aggregate functions according to metric semantics; `mean`, `max`, `last`, `count`, and `sum` are not interchangeable.
- InfluxDB OSS 2 dashboard cells provide `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod`; `v.windowPeriod` targets one point per pixel.
- Flux `aggregateWindow()` requires `_start`/`_stop` from `range()`, defaults aggregate timestamps to `_stop`, and defaults to `createEmpty: true`.
- Grafana `$__interval` depends on time range and panel width; `Min time interval` should match write frequency.
- InfluxQL uses `GROUP BY time(interval)`; InfluxDB 3 SQL uses `DATE_BIN()`. Flux is not supported on InfluxDB 3.
- Chart resolution is not alert evaluation cadence; alerts require windows, evaluation intervals, and pending periods tailored to detection targets.
- When queries repeat frequently over long histories, consider rollups/tasks to avoid recomputing the same aggregation.

Official Documentation:

1. [InfluxDB OSS 2 — Visualize data](https://docs.influxdata.com/influxdb/v2/get-started/visualize/) — dashboard variables and `v.windowPeriod` calculated from cell pixel width.
2. [InfluxDB OSS 2 — Use and manage dashboard variables](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/) — `v.timeRangeStart`, `v.timeRangeStop`, `v.windowPeriod`.
3. [Flux — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — `every`, `period`, `offset`, `fn`, `timeSrc`, `timeDst`, `createEmpty`, and group key.
4. [InfluxDB OSS 2 — Window and aggregate data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/) — windowing, aggregate output, and timestamps.
5. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — query languages, Min time interval, and Flux/InfluxQL/SQL configuration.
6. [Grafana — InfluxDB query editor](https://grafana.com/docs/grafana/latest/datasources/influxdb/query-editor/) — Flux macros and query editor.
7. [Grafana — Troubleshoot InfluxDB data source issues](https://grafana.com/docs/grafana/latest/datasources/influxdb/troubleshooting/) — panel width, auto interval, query load, and downsampling.
8. [InfluxDB OSS 2 — InfluxQL GROUP BY](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/) — `GROUP BY time()` and `fill()`.
9. [InfluxDB 3 Core — SQL date and time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN()` and bin boundaries.
10. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — aggregating over time-based intervals.
11. [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/) — evaluation group interval, pending period, and keep firing for.
12. [Flux — increase()](https://docs.influxdata.com/influxdb/v2/query-data/flux/increase/) — sum of non-negative differences and counter reset/wrap handling.
13. [Flux — derivative()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/derivative/) — computing rate of change per unit time.