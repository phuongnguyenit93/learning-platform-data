# window() and aggregateWindow(): Boundaries, Timestamps, and Empty Windows

> **Chapter:** Advanced Flux (2.x)  
> **Scope:** Understand how Flux partitions data over time using `window()`, how `aggregateWindow()` combines windowing with aggregates/selectors, and how to control boundaries, timestamp labels, overlapping/gapped windows, and periods with no data in InfluxDB 2.x.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish between **partitioning records into time windows** and **computing a single result per window**.
2. Accurately explain the `every`, `period`, `offset`, and `location` parameters.
3. Read the `_start`, `_stop`, and `_time` columns and understand window boundaries.
4. Predict when a point belongs to one window, multiple windows, or no window at all.
5. Use `window()` to keep the points inside each window and `aggregateWindow()` to downsample.
6. Control the output timestamp using `timeSrc` and `timeDst`.
7. Distinguish between an empty table, a null value, a selector returning no rows, and a time interval with truly no data.
8. Choose an empty-window handling approach that matches business semantics, avoiding turning missing data into fake zeros.

## 2. Two Distinct Operations: Windowing and Aggregation

In time-series analysis, there are typically two steps:

- **Windowing:** determining which records belong to the same time interval.
- **Aggregation/selection:** computing or selecting a representative record for each interval.

`window()` performs the first step: it splits the stream into tables by time. The original records are preserved; one table corresponds to one window. Afterward, you can run `mean()`, `sum()`, `count()`, `max()`, or another transformation on each table.

`aggregateWindow()` combines both steps: it partitions the data into fixed windows and applies an aggregate or selector to each window. This function is usually more concise when the goal is downsampling, such as taking the average temperature every five minutes.

| Function | Primary Responsibility | Output Shape |
|---|---|---|
| `window()` | Splits the stream into time windows | Multiple tables, each preserving the original rows within the window |
| `aggregateWindow()` | Window + aggregate/selector | One aggregate/selector result per window and per matching group |

Diagram:

~~~mermaid
flowchart TD
    A["Original data by _time"] --> B["range(): sets _start / _stop"]
    B --> C{"Choose processing approach"}
    C --> D["window()"]
    D --> E["One table per window"]
    E --> F["mean / sum / count / map / selector"]
    C --> G["aggregateWindow()"]
    G --> H["every + period + offset"]
    H --> I["Aggregate or selector"]
    I --> J["One representative result per window"]
~~~

## 3. Data Preparation and Query Bounds

Line protocol example for three sensors:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
factory_sensor,site=hcm,device=s17 temperature_c=29.0 1735689660000000000
factory_sensor,site=hcm,device=s17 temperature_c=29.4 1735689720000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.1 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.5 1735689660000000000
~~~

In Flux, start with `from()` and `range()`:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
~~~

`range()` adds two columns, `_start` and `_stop`, to the data and includes them in the group key. `_start` is the requested start boundary; `_stop` is the stop boundary. `range()` includes points whose `_time` equals start and excludes points whose `_time` equals stop. You can think of the time interval as half-open:

\[
[start,\ stop)
\]

For example, `range(start: 2026-12-01T10:00:00Z, stop: 2026-12-01T11:00:00Z)` includes a point at 10:00:00 but excludes a point at exactly 11:00:00. This rule prevents adjacent queries from double-counting points at the boundary.

**Important habit:** always bound the time range before windowing. InfluxDB 2.x requires time-series queries to specify a time range; unbounded queries are both resource-intensive and make it hard to control the number of windows to generate.

## 4. How Boundaries Are Computed: every, period, and offset

These three parameters determine the geometry of the windows.

### 4.1. every — interval between window starts

`every` is the duration between two consecutive window start times. It defines the cadence of the window.

For example, `every: 5m` creates start boundaries five minutes apart:

| Window | Start | Stop with default period |
|---|---|---|
| 1 | 10:00 | 10:05 |
| 2 | 10:05 | 10:10 |
| 3 | 10:10 | 10:15 |
| 4 | 10:15 | 10:20 |

When `period` is not specified, the window duration defaults to `every`. Therefore, windows are contiguous, non-overlapping, and have no gaps.

### 4.2. period — actual duration of each window

`period` specifies how long each window lasts. Its default value equals `every`, but it can differ:

| Configuration | Shape | Consequence |
|---|---|---|
| `every: 5m, period: 5m` | Contiguous windows | No overlap, no gap |
| `every: 1m, period: 5m` | Window longer than start cadence | Overlap; a point can appear in multiple windows |
| `every: 5m, period: 1m` | Window shorter than start cadence | Gap; some points belong to no window |

Example with `every: 20s, period: 40s`:

~~~flux
data
    |> window(every: 20s, period: 40s)
~~~

The windows take the following intervals:

| Window | Time Interval |
|---|---|
| A | [00:00:00, 00:00:40) |
| B | [00:00:20, 00:01:00) |
| C | [00:00:40, 00:01:20) |

A point at 00:00:30 belongs to both A and B. This is the expected behavior of sliding windows, not a duplicate caused by InfluxDB writing data twice. However, if you sum the results of windows as though they were independent, points may be double-counted.

Conversely, `every: 40s, period: 20s` creates short, spaced-out windows:

| Window | Time Interval |
|---|---|
| A | [00:00:00, 00:00:20) |
| B | [00:00:40, 00:01:00) |
| C | [00:01:20, 00:01:40) |

Points from 00:00:20 up to just before 00:00:40 belong to no window. Use this configuration only when gaps are intentional.

`period` can also be a negative duration to reverse the start/stop boundary direction. This is a specialized windowing technique; most downsampling and dashboards should use a positive period to avoid confusion over time ordering.

### 4.3. offset — shifting the alignment anchor

`offset` shifts all window boundaries forward or backward. It does not change the spacing between windows.

Example:

~~~flux
data
    |> window(every: 1h, offset: 15m)
~~~

Windows are aligned to boundaries with a 15-minute offset added. This is useful when a business system closes out hours on a custom schedule, such as a production shift starting at 06:00 instead of 00:00 UTC.

Negative offsets are also valid; they shift the alignment backward in time. Do not use offset as a timezone substitute for local calendar days or months. For calendar schedules, choose `location` to specify the timezone.

## 5. Default Alignment Anchor and Weeks Starting on Thursday

For fixed durations, windows are aligned by default to the UTC Unix epoch (1970-01-01T00:00:00Z), then offset is applied if specified. Because the Unix epoch fell on a Thursday, `every: 1w` creates weeks starting on Thursday by default.

If a weekly report needs to start on Monday:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: mean,
        createEmpty: false,
    )
~~~

| Week Start Day | Offset |
|---|---|
| Monday | `-3d` |
| Tuesday | `-2d` |
| Wednesday | `-1d` |
| Thursday | `0d` |
| Friday | `1d` |
| Saturday | `2d` |
| Sunday | `3d` |

If weekly results are off by a day compared to the business calendar, check the offset before altering data timestamps.

## 6. location — Calendar Windows in Local Time

Fixed intervals like 5 minutes or 1 hour can be aligned to UTC. However, months, years, and local days depend on the calendar and timezone. Flux uses `location` to determine the timezone when computing calendar window boundaries.

Example setting the Vietnam timezone:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "sensor_lab")
    |> range(start: -90d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1d,
        fn: mean,
        createEmpty: false,
    )
~~~

In timezones with daylight saving time (DST), a calendar day can be 23 or 25 hours long. Therefore:

- `every: 24h` is a fixed 24-hour duration.
- `every: 1d` with a timezone location is one calendar day in that timezone.
- `every: 1mo` is a calendar month, not a fixed 30 days.
- `every: 1y` is a calendar year, not a fixed 365 days.

`location` only affects window boundaries according to the timezone; timestamps in the `_time` column remain in UTC. If reporting by local day, configure the timezone from the start to avoid splitting a day at UTC midnight.

## 7. window(): Partitioning Tables by Time While Keeping Original Points

Example:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 5m)
~~~

After `window()`, each window is output as a separate table. The `_start` and `_stop` columns record the window boundaries; the `_time` of each row remains the original timestamp of the point. The data has not been averaged or summed yet.

Example input:

| _time | _value |
|---|---:|
| 10:00:00 | 28.0 |
| 10:01:00 | 29.0 |
| 10:02:00 | 30.0 |
| 10:05:00 | 31.0 |

With `window(every: 5m)`:

| _start | _stop | _time | _value |
|---|---|---|---:|
| 10:00 | 10:05 | 10:00 | 28.0 |
| 10:00 | 10:05 | 10:01 | 29.0 |
| 10:00 | 10:05 | 10:02 | 30.0 |
| 10:05 | 10:10 | 10:05 | 31.0 |

The point at exactly 10:05 belongs to the window starting at 10:05, not the window ending at 10:05. This matches the half-open interval `[start, stop)`.

### 7.1. Combining window() with an aggregate

If you want manual control over each step:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 5m)
    |> mean()
    |> map(fn: (r) => ({r with _time: r._stop}))
~~~

`mean()` computes the average for each window table. Aggregate functions typically drop columns that are not in the group key and not the aggregated column; therefore, the original `_time` is no longer present as the representative timestamp. The `map()` step here explicitly sets `_time` to `_stop` so each result carries the window end timestamp label.

If you want to use the window start time, map `_time` to `_start`. This is a data representation choice and does not change the set of points included in the window.

### 7.2. When should you use window()?

- You need to keep all records in each interval for further processing.
- You need to compute multiple statistics or run multiple transformations on the same window.
- You need overlapping windows or windows whose duration differs from the cadence.
- You need manual control over timestamps, group keys, and output table shape.

If you only need a single aggregate/selector result per window, `aggregateWindow()` is usually shorter and easier to read.

## 8. aggregateWindow(): Window and Aggregate in One Step

Example computing the mean temperature every five minutes:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

`aggregateWindow()` requires the `_start` and `_stop` columns; `range()` is usually the step that creates these columns. The function takes an aggregate or selector function and applies it to each window.

| Parameter | Meaning | Default |
|---|---|---|
| `every` | Interval between windows | Required |
| `period` | Duration of each window | Equals `every` |
| `offset` | Shifts window boundaries | `0s` |
| `location` | Timezone for calendar boundaries | `option location` |
| `fn` | Aggregate/selector applied to each window | Required |
| `column` | Column to compute | `_value` |
| `timeSrc` | Source column used to generate the result timestamp | `_stop` |
| `timeDst` | Destination column storing the result timestamp | `_time` |
| `createEmpty` | Whether to create empty tables for windows with no data | `true` |

### 8.1. Which columns remain after aggregateWindow?

`aggregateWindow()` drops columns not in the group key, except for the aggregated column. This includes the original `_time`. The function uses `timeSrc` and `timeDst` to recreate the time column for the aggregate value.

Example where the group key contains `site` and `device`, and the function computes `mean(_value)`:

| Column Before | Role | After aggregateWindow |
|---|---|---|
| `site` | Group key | Retained |
| `device` | Group key | Retained |
| `_start`, `_stop` | Query/window bounds | Used for computation and determining time |
| `_time` | Per-point timestamp | Dropped; aggregate timestamp created via timeSrc/timeDst |
| `_value` | Value to compute | Stores the aggregate result in this column |
| Extra non-group-key column | Other metadata | Typically dropped |

If you need to keep a data dimension such as `site` or `device`, make sure it is in the group key before aggregating. Do not include `_time` in the group key when the goal is to group multiple timestamps into a window; doing so puts every timestamp into its own group and usually yields meaningless results.

### 8.2. timeSrc and timeDst — timestamp of the result

Defaults:

- `timeSrc: "_stop"`: uses the window stop boundary as the representative time.
- `timeDst: "_time"`: stores that time in the `_time` column.

Default example:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Window `[10:00, 10:05)` produces a mean value with `_time = 10:05`. This timestamp is the **window label**; it does not mean the sensor measured at exactly 10:05, nor is it the midpoint of the window.

If a dashboard wants to place results at the start of the window:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        timeDst: "_time",
        createEmpty: false,
    )
~~~

You can store the timestamp in another column using `timeDst`, such as `timeDst: "window_end"`. This is useful when you need to keep both the result timestamp and other time columns for downstream transformations. Choose a consistent convention across dashboards, tasks, and downsampled data.

## 9. Group Key: Determining Whether Windows Are Computed Per Series or Combined

By default, InfluxDB data is typically partitioned into tables by measurement, field, and tag set. If you keep the default group key, `aggregateWindow()` usually computes separately per series.

For example, to compute the mean per device:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

To compute an overall average across all devices per site, drop `device` from the group key:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

The two queries answer two different questions:

- By device: each sensor has one average value in each window.
- By site: points from all devices in the same site are grouped together before computing the mean.

Do not remove a tag from the group key just to reduce the number of tables if that tag is an analytical dimension you need to preserve. Conversely, keeping too many tags can create many small tables and fragment the results unintentionally.

## 10. Empty Windows: createEmpty and the Difference Between Aggregates and Selectors

An empty window occurs when there are no points matching the query criteria within a time interval. For example, a sensor sends data every minute but loses connectivity from 10:10 to 10:25.

### 10.1. The two functions have different defaults

| Function | Default createEmpty | Behavior |
|---|---:|---|
| `window()` | `false` | Does not create empty tables if there is no data in the window |
| `aggregateWindow()` | `true` | Creates empty tables for windows with no data |

With `aggregateWindow(createEmpty: true)`:

- Aggregate functions can return empty tables for empty windows.
- Selector functions such as `last()` or `max()` drop empty tables by design.

This is an important distinction. Example:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true,
    )
~~~

With an aggregate, windows without points may still appear as empty tables/results with no numeric value; this must not be interpreted as a mean of 0.

Conversely:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: last,
        createEmpty: true,
    )
~~~

`last()` is a selector. Windows without points are not turned into empty rows by selectors; therefore, the result may not have timestamps for the data-loss period.

### 10.2. No row, null, and zero are three distinct states

| State | Meaning | Example |
|---|---|---|
| No table/row | No matching data or selector dropped empty windows | No points in the 10:10–10:15 interval |
| Row with `null` | Record/table exists, but the aggregate has no valid value | Empty input table or column with only nulls |
| Row with `0` | Value is actually 0 or explicitly replaced with 0 | Measured power is 0 kW |

Do not automatically replace missing intervals with zero. An unmeasured temperature does not mean 0°C; a flow rate with no samples does not prove the flow rate is 0.

### 10.3. fill() does not create missing windows

`fill()` replaces null values in existing rows:

~~~flux
data
    |> fill(value: 0.0)
~~~

Or carries forward the previous non-null value:

~~~flux
data
    |> fill(usePrevious: true)
~~~

`fill()` **does not create non-existent windows**. If you need a regular time series for charting, you must design a separate time-grid/interpolation step and define the data-filling rules. Do not use `fill(value: 0.0)` as a blanket fix for every gap.

## 11. Choosing an Aggregate or Selector for Each Window

`aggregateWindow()` accepts both aggregate and selector functions.

| Function | Type | Meaning in Each Window |
|---|---|---|
| `mean` | Aggregate | Average of values |
| `sum` | Aggregate | Sum of values |
| `count` | Aggregate | Count of values |
| `min` / `max` | Selector | Record with the minimum/maximum value |
| `median` / `quantile` | Aggregate | Median or percentile |
| `first` / `last` | Selector | First/last record in chronological order |
| `top` / `bottom` | Selector | Records with the highest/lowest values |

Example:

~~~flux
base =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "temperature_c"
        )

average =
    base
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

peak =
    base
        |> aggregateWindow(every: 5m, fn: max, createEmpty: false)

latest =
    base
        |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
~~~

Note: `last()` returns the chronologically last record in the window, not the maximum value. `max()` selects the largest value. When monitoring temperature, the two metrics answer two different questions: "what was the reading at the end of the window?" versus "what peak was reached during the window?".

## 12. Query Optimization and Avoiding Bias

### 12.1. Filter before windowing

A pipeline should narrow down the bucket, time range, measurement, field, and tags before creating windows:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
    )
~~~

This reduces the number of series and points entering the windowing step.

### 12.2. Keep only necessary group dimensions

If results are only needed per site, do not keep `device` in the group key. If the dashboard needs each device, keep `device`. The group key determines both the business result and the number of tables that must be processed.

### 12.3. Consider createEmpty carefully

- Use `createEmpty: false` for most dashboards and downsampling when you only need windows with data; this usually reduces the work of creating empty tables.
- Use `createEmpty: true` when you need to explicitly represent periods with no data and the aggregate function can preserve empty tables.
- With selectors, do not expect `createEmpty: true` to produce an empty row; selectors drop empty tables.

### 12.4. Choose an appropriate window resolution

Too small a window produces many results and little data reduction. Too large a window smooths out short-term fluctuations and can hide spikes. Choose based on:

- Original sampling frequency.
- Ingest latency and late-arriving data.
- Dashboard/alerting goals.
- Resolution and latency SLOs.
- Retention of raw data and downsampled data.

Do not use a single window size for every dashboard. Real-time operational dashboards may need 10–30 seconds; hourly/daily reports typically require larger windows.

### 12.5. Be careful when using overlapping windows

If `period > every`, a point can appear in multiple windows. This is useful for rolling averages, but unsuitable if downstream logic sums window results to calculate a period total. When independent buckets are needed, keep `period = every`.

## 13. Hands-On Exercises: Comparing window and aggregateWindow

### Exercise 1 — Keep raw points per window

Goal: inspect temperature points within each five-minute interval.

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> window(every: 5m)
~~~

Expected result: multiple tables, each containing the raw points, with `_start`/`_stop` columns indicating the window containing each point.

### Exercise 2 — Downsample to 5-minute mean

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

Expected result: each window has one mean value; `_time` defaults to the window stop time.

### Exercise 3 — Set timestamp to window start

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

Compare `_time` with Exercise 2. The mean values do not change; only the result's time label switches from stop to start.

### Exercise 4 — Overlapping windows

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 1m, period: 5m)
~~~

A point can appear in five consecutive windows. Count the occurrences of a single timestamp to observe overlap before using this data in summary reports.

### Exercise 5 — Vietnam calendar day

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1d,
        fn: mean,
        createEmpty: false,
    )
~~~

Verify that report days start and end according to Vietnam time. Output timestamps are still represented in UTC; the UI can display them in the client's timezone.

## 14. Self-Assessment Questions

1. Does `window(every: 1m)` compute an average or only partition data?  
   **Answer:** It only partitions the stream into one-minute tables; you must add an aggregate such as `mean()` if you want to compute an average.

2. What characterizes `every: 1m, period: 5m`?  
   **Answer:** Windows open every minute but last five minutes; they overlap, and a point can appear in multiple windows.

3. What characterizes `every: 5m, period: 1m`?  
   **Answer:** Windows last one minute and open every five minutes; there are gaps between windows.

4. Why does `aggregateWindow()` create empty tables by default while `window()` does not?  
   **Answer:** The two functions have different `createEmpty` defaults; `aggregateWindow()` targets a series of aggregate results per window, whereas `window()` outputs only windows with data by default.

5. Does `aggregateWindow(fn: last, createEmpty: true)` create a row for an interval with no points?  
   **Answer:** No. `last()` is a selector; selectors drop empty tables by design.

6. Does `fill(value: 0.0)` generate all missing timestamps?  
   **Answer:** No. `fill()` only replaces nulls in existing rows; it does not generate empty windows or new records.

7. Why does an `aggregateWindow()` result have `_time` equal to the end of the window?  
   **Answer:** By default, `timeSrc` is `_stop` and `timeDst` is `_time`.

8. Why does `every: 1w` start on Thursday?  
   **Answer:** Weeks are aligned to the UTC Unix epoch, which fell on a Thursday; use `offset: -3d` if you need weeks to start on Monday.

## 15. Production Checklist for Window Queries

- [ ] Explicit `range(start:, stop:)` is present and the time range is sufficiently narrow.
- [ ] Measurement, field, and tags are filtered before windowing.
- [ ] Decided whether to aggregate per series or across multiple series via the group key.
- [ ] `every` and `period` match requirements; any overlap/gap is intentional if they differ.
- [ ] `offset` aligns with the reporting calendar; weekly start day has been verified.
- [ ] Calendar days/months/years use a `location` matching business requirements.
- [ ] `timeSrc`/`timeDst` are chosen and timestamp labels are consistent across dashboards and tasks.
- [ ] `createEmpty` and aggregate vs. selector differences are understood.
- [ ] Missing data is not confused with zero; `fill()` is not expected to generate windows.
- [ ] Start/stop boundaries and points falling exactly on boundary times have been tested.
- [ ] Number of windows, number of tables, and execution time have been measured on near-production data.

## 16. Official References

1. [Flux window() function](https://docs.influxdata.com/flux/v0/stdlib/universe/window/).
2. [Flux aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
3. [Window and aggregate data with Flux — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/).
4. [Flux range() function and time boundaries](https://docs.influxdata.com/flux/v0/stdlib/universe/range/).
5. [Flux timezone.location() function](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/).
6. [Flux timezone package and location option](https://docs.influxdata.com/flux/v0/stdlib/timezone/).
7. [Flux fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).
8. [Fill null values and empty windows in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).
9. [Flux function types: aggregates and selectors](https://docs.influxdata.com/flux/v0/function-types/).
10. [Get started with Flux query time ranges](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/).

**Key Takeaway:** `window()` returns tables containing the original points per time interval; `aggregateWindow()` returns an aggregate/selector result per window. `every`, `period`, and `offset` govern window geometry and alignment; `timeSrc`/`timeDst` govern the result timestamp; `createEmpty` and the function type govern how intervals without data are represented. Explicitly controlling these factors helps prevent double-counting, dropping boundary points, and turning missing data into incorrect values.