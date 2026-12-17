# aggregateWindow() and Choosing Aggregation Intervals

> **Chapter:** Flux Basics (2.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Use `aggregateWindow()` in InfluxDB OSS 2.x Flux to aggregate data by time windows, pick appropriate aggregate functions, align boundaries, and control output timestamps. The focus is on choosing aggregation intervals for metrics, sensors, and events.

## 1. Why Is aggregateWindow() Needed?

A temperature sensor sends one sample every 10 seconds. Over one day, a single device produces 8,640 samples. A month-long overview dashboard does not need to plot every raw sample; it may only need 5-minute averages or hourly peak temperatures. Another API records per-request latency, while operators care about 5-minute p95. A power meter records incremental consumption each minute, while reporting requires hourly totals.

**aggregateWindow()** solves this problem by:

1. Partitioning data into time windows.
2. Applying an aggregate or selector function to each window.
3. Returning one representative result per window and per data group.
4. Assigning a timestamp to the result for dashboards or downstream pipelines.

Choosing an aggregation interval is not merely picking "1 minute or 5 minutes." You must consider source frequency, the business question being answered, whether spikes must be preserved, which local timezone windows align to, and how missing data should be represented.

After this lesson, learners will be able to:

- Explain `every`, `period`, `offset`, `location`, `fn`, `column`, `createEmpty`, `timeSrc`, and `timeDst`.
- Write pipelines with `range()`, `filter()`, and `aggregateWindow()` in proper order.
- Choose `mean`, `sum`, `min`, `max`, `count`, `last`, or `quantile` based on field semantics.
- Keep data separated by device/site/service via group keys.
- Understand why `aggregateWindow()` requires `_start` and `_stop`, and why `_time` must not be in the group key.
- Align windows by minute, hour, day, week, month, and business timezone.
- Handle empty windows and distinguish `createEmpty` from `fill()`.
- Verify output timestamps, resolution, and the impact of aggregation intervals on dashboards.

## 2. Data Model Before Aggregation

InfluxDB OSS 2.x stores points in buckets. When queried with Flux, `from()` produces a stream of tables; each table has a group key identifying rows belonging to the same group. Data typically has columns:

| Column | Role |
| --- | --- |
| _time | Timestamp of the point |
| _measurement | Source measurement |
| _field | Field name |
| _value | Field value |
| _start, _stop | Time boundaries assigned by `range()` |
| Tag columns | Labels such as device, site, service, host |

Example line protocol illustrating sensor data:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=20.0 1796630400000000000
sensor_readings,device=s-17,site=plant-a temperature_c=22.0 1796630460000000000
sensor_readings,device=s-17,site=plant-a temperature_c=24.0 1796630520000000000
sensor_readings,device=s-17,site=plant-a temperature_c=27.0 1796630580000000000
sensor_readings,device=s-17,site=plant-a temperature_c=25.0 1796630640000000000
sensor_readings,device=s-17,site=plant-a temperature_c=23.0 1796630700000000000
~~~

The timestamps above are UTC nanoseconds from `2026-12-07T08:00:00Z` to `08:05:00Z`, spaced one minute apart. When writing this payload, the endpoint must be configured for nanosecond precision.

| Timestamp UTC | device | site | temperature_c |
| --- | --- | --- | ---: |
| 08:00 | s-17 | plant-a | 20.0 |
| 08:01 | s-17 | plant-a | 22.0 |
| 08:02 | s-17 | plant-a | 24.0 |
| 08:03 | s-17 | plant-a | 27.0 |
| 08:04 | s-17 | plant-a | 25.0 |
| 08:05 | s-17 | plant-a | 23.0 |

Flux typically represents each group key combination as a table. For Telegraf data, group keys normally keep measurement, field, and tags. Thus, when calling `aggregateWindow()`, each device or service is aggregated independently without writing separate queries per tag value.

## 3. Basic Structure of aggregateWindow()

Common syntax:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Reading the pipeline from top to bottom:

1. `from()` selects the bucket.
2. `range()` bounds the time span and adds `_start` and `_stop` columns.
3. `filter()` retains the measurement and field to analyze.
4. `aggregateWindow()` groups `_value` into 5-minute windows and computes the average.
5. Output contains one mean value per window and per input table.

`range()` is an important prerequisite: `aggregateWindow()` requires `_start` and `_stop` columns. If a pipeline feeds a stream lacking those two columns, call `range()` or ensure the data already carries time bounds meeting the function contract.

### 3.1. every: Interval Between Windows

`every` is a required parameter. It specifies the duration between the start times of consecutive windows.

Examples:

- `every: 10s`: a new window every 10 seconds.
- `every: 1m`: a new window every minute.
- `every: 5m`: a new window every 5 minutes.
- `every: 1h`: a new window every hour.
- `every: 1d`: daily windows.
- `every: 1w`: weekly windows.
- `every: 1mo`: calendar-month windows.
- `every: 1y`: calendar-year windows.

In the common configuration without `period`, window duration defaults to `every`. Therefore, `every: 5m` creates consecutive, non-overlapping 5-minute windows.

### 3.2. period: Duration of Each Window

`period` defaults to `every`, but can differ to create overlapping windows or windows with gaps.

| every | period | Meaning |
| --- | --- | --- |
| 5m | Default 5m | Contiguous, non-overlapping windows |
| 5m | 10m | 10-minute windows starting every 5 minutes; windows overlap by 5 minutes |
| 10m | 5m | 5-minute windows starting every 10 minutes; 5-minute gaps between windows |
| 1h | 1h | Aggregation by consecutive hours |

Example overlapping windows:

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        period: 10m,
        fn: mean
    )
~~~

A single point can belong to multiple windows when intervals overlap. Therefore, the result is not a conventional point-reducing downsample; it is suited for intentional rolling-window analytics.

Example with gaps:

~~~flux
data
    |> aggregateWindow(
        every: 10m,
        period: 5m,
        fn: mean
    )
~~~

Only the first 5 minutes of each 10-minute cycle fall inside a window. Points outside that window portion are excluded. Do not set `period` shorter than `every` merely to reduce data unless you intentionally want to ignore intervals.

### 3.3. offset: Shifting Window Boundaries

`offset` shifts window boundaries by a duration; the default is `0s`. Negative or positive offsets can be used.

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1h,
        offset: 15m,
        fn: sum
    )
~~~

Windows are shifted 15 minutes from default alignment. `offset` is useful when production shifts start at 06:15 rather than top-of-hour, or when reports need custom boundary alignment.

`offset` does not alter original point timestamps. It only changes which window each point falls into. When combining with `period`, verify both the start and end time of each window.

### 3.4. fn: Function Applied Within Each Window

`fn` is the aggregate or selector function run on each window. Common choices:

| fn | Result | When to Use |
| --- | --- | --- |
| mean | Average | Temperature, CPU, humidity, utilization |
| sum | Sum | Incremental consumption, incremental transaction counts |
| min | Minimum value | Minimum pressure, minimum temperature |
| max | Maximum value | CPU peak, maximum temperature |
| count | Record count | Number of events or samples in the window |
| first | First record | First sample in the window |
| last | Last record | Final state or value in the window |

`mean`, `sum`, and `count` are commonly used aggregates. `first`, `last`, `min`, and `max` act as selectors, returning the chosen record. This distinction affects how empty windows are handled.

`aggregateWindow()` operates on `_value` by default; this can be changed via `column:` if the pipeline uses another numeric column.

### 3.5. column: Selecting the Column to Aggregate

Default example:

~~~flux
data
    |> aggregateWindow(every: 1m, fn: mean)
~~~

Equivalent to specifying explicitly:

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        column: "_value",
        fn: mean
    )
~~~

In a `from() |> filter(_field == "temperature_c")` flow, temperature values live in `_value`, so no `column` change is needed. If an earlier `pivot()` turned fields into columns like `temperature_c` and `humidity_pct`, specify the target column and confirm the function accepts its data type.

## 4. Group Keys Determine Which Data Are Aggregated Together

`aggregateWindow()` runs independently on each input table. The group key decides which rows belong to the same table and thus which groups are aggregated together.

### 4.1. Keeping Each Device Separate

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

If the input group key retains the `device` tag, each device has its own table and is averaged independently. No manual `group()` is needed when the default group key already reflects the desired split.

### 4.2. Merging Devices by Site

If the goal is an overall average across all devices at a site, explicitly group by `site` before aggregating:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Now devices at the same site are merged into one table prior to computing `mean`. This answers a different question than per-device averages.

Do not drop tags arbitrarily. Omitting `device` from the group key aggregates devices at the same site together. If separate results per site and device are needed, retain both in the group key:

~~~flux
|> group(columns: ["site", "device"])
|> aggregateWindow(every: 5m, fn: mean)
~~~

### 4.3. Do Not Include _time in the Group Key

`aggregateWindow()` is designed to run when `_time` is not in the group key. If every timestamp becomes its own group, the function cannot combine samples from different times into a meaningful window.

Before calling the function, check whether an earlier `pivot` or `group()` placed `_time` in the group key. Keep tags that distinguish series; leave `_time` as a data column so `aggregateWindow()` can window over it.

### 4.4. Which Columns Remain After Aggregation?

`aggregateWindow()` drops non-group-key columns from the output, except for the column being aggregated. `_time` is also replaced by the window result timestamp via `timeSrc` and `timeDst`.

Therefore, if `site`, `device`, or `service` must remain in the output:
- Keep them in the group key.
- Or explicitly group by the required tags before `aggregateWindow()`.
- Do not expect arbitrary preceding columns to be retained automatically.

## 5. Output Timestamps: timeSrc and timeDst

### 5.1. Default Uses _stop as the Result Timestamp

`timeSrc` specifies the source time column for the aggregated value; it defaults to `_stop`. `timeDst` specifies the destination column name receiving the new timestamp; it defaults to `_time`.

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_stop",
        timeDst: "_time"
    )
~~~

For window `[08:00, 08:05)`, the output usually carries `_time = 08:05:00Z`. This is a label at the window end boundary, not an indication that the sensor actually reported at 08:05.

### 5.2. Using the Window Start Time

If a dashboard or reporting system prefers associating results with the start of the window:

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        timeDst: "_time"
    )
~~~

Window `[08:00, 08:05)` will carry `_time = 08:00:00Z`. Adopt a consistent convention across dashboards, downsampling tasks, and reconciliation systems; otherwise plotted lines can appear shifted by one bucket even when aggregate values are right.

### 5.3. Naming a Different Time Column

`timeDst` can be changed if a downstream step expects a different time column:

~~~flux
data
    |> aggregateWindow(
        every: 1h,
        fn: max,
        timeSrc: "_stop",
        timeDst: "window_end"
    )
~~~

The output then has a `window_end` column instead of an aggregated `_time`. Charting tools normally expect `_time`; rename it only when downstream pipelines are designed for the new column.

## 6. Aligning Windows by Day, Week, Month, and Timezone

### 6.1. Daily Windows and Timezone

Operational reports often require aggregation by calendar day at the plant rather than UTC day. Flux accepts `location` to set the timezone used when computing windows.

~~~flux
import "timezone"

from(bucket: "plant_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1d,
        fn: sum,
        location: timezone.location(name: "Asia/Ho_Chi_Minh")
    )
~~~

`Asia/Ho_Chi_Minh` is an IANA timezone name. Specify the business timezone whenever daily or shift reports must match local schedules. Without `location`, the function uses the active location option; do not assume every query is already aligned to the dashboard viewer's timezone.

### 6.2. Weekly Windows Default to Starting on Thursday

Flux anchors weeks to the Unix epoch `1970-01-01T00:00:00Z`, which fell on a Thursday. Thus `every: 1w` defaults to weeks starting on Thursday UTC.

If reports require weeks starting on Monday, shift the window back by three days:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -90d)
    |> filter(fn: (r) => r._measurement == "energy_meter")
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: sum
    )
~~~

| Desired Start Day | offset |
| --- | --- |
| Monday | -3d |
| Tuesday | -2d |
| Wednesday | -1d |
| Thursday | 0d |
| Friday | 1d |
| Saturday | 2d |
| Sunday | 3d |

Combine with `location` if weeks must follow a business timezone; test around day/week boundaries, especially in regions observing daylight saving time.

### 6.3. Months and Years Are Calendar Units

You can use `every: 1mo` or `every: 1y` to create calendar month/year windows:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -2y)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1mo,
        fn: sum,
        createEmpty: false
    )
~~~

Do not approximate one calendar month as a fixed 30 days. Months have varying lengths and leap years occur. Use calendar durations when reporting by accounting period, production month, or operational year.

## 7. Choosing Aggregation Intervals by Goal and Data Rate

### 7.1. Start from the Business Question

| Goal | Input Data | Starting Interval to Try | Suitable Function |
| --- | --- | --- | --- |
| Live sensor dashboard | Samples every 1–10 seconds | 10–30 seconds | mean, min, max |
| Shift temperature trend | Samples every 10 seconds–1 minute | 5 minutes | mean; max if peaks needed |
| Host fleet CPU | Samples every 10 seconds | 1–5 minutes | mean and max |
| API tail latency | One point per request | 1–5 minutes depending on traffic | quantile p95/p99 |
| Event counting | One point per event | 1–15 minutes | count |
| Incremental energy | Incremental consumption per minute | 1 hour or 1 day | sum |
| Monthly production report | Incremental production output | 1 day or 1 month | sum |

These are starting points for experimentation, not universal defaults for every system. Pick intervals based on sample rate, alerting requirements, chart resolution, and how many points users need to compare.

### 7.2. Relationship Between Input Interval and every

Suppose Telegraf collects every 10 seconds:

- `every: 10s`: nearly one output per sample; minimal data reduction.
- `every: 1m`: roughly six samples per bucket when input is steady.
- `every: 5m`: roughly thirty samples per bucket.
- `every: 1h`: roughly 360 samples per bucket.

If the source experiences jitter, disconnects, or irregular sampling, sample counts per bucket vary. Never assume `every: 1m` guarantees exactly six records.

### 7.3. Output Resolution and Query Cost

Shortening the output series helps dashboards load faster and reduces returned payload size, at the cost of losing short-term detail. For example:
- 1 minute over 24 hours yields up to roughly 1,440 buckets per series.
- 5 minutes over 24 hours yields roughly 288 buckets per series.
- 1 hour over 30 days yields roughly 720 buckets per series.

Actual counts also depend on time range, group count, missing data, and window alignment. With thousands of devices, total output rows can still be large even when each series has only a few hundred buckets.

Do not pick an overly large bucket for fast alerting: a 20-second spike can disappear inside a 5-minute `mean`. You can run `max` alongside `mean` to preserve peak visibility.

### 7.4. Avoid Aggregating the Wrong Data Type

- **Gauges** like temperature, CPU utilization, humidity: `mean`/`min`/`max` are typically meaningful.
- **Deltas/counter increments** like new request counts or kWh consumed in an interval: `sum` is meaningful.
- **Cumulative counters** like total bytes since boot: do not sum counter readings; convert to delta/rate first or use appropriate counter logic.
- **States** like running/offline: `last` or a selector is usually more suitable than `mean`.
- **Events**: `count` typically answers event counts per bucket; for p95 duration, use `quantile` instead of `mean`.

Choose the function according to field semantics, not familiarity with a function name.

## 8. Using Common Aggregates and Selectors

### 8.1. Mean for Gauges

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Each bucket returns the average temperature. Use for overall trends; do not use it to find maximum temperature within a window.

### 8.2. Max to Preserve Peaks

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "host_metrics" and
        r._field == "cpu_usage"
    )
    |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
~~~

Each bucket returns peak CPU. You can run separate `mean` and `max` queries and plot both lines on a dashboard to see both typical load and spikes.

### 8.3. Sum for Increments

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
~~~

The field must represent incremental consumption per point. If the source records a cumulative register, summing readings double-counts past totals.

### 8.4. Count for Event Rate per Bucket

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "api_events" and
        r._field == "event_marker"
    )
    |> aggregateWindow(every: 5m, fn: count, createEmpty: true)
~~~

Each bucket returns the count of matching records. If a single event is written with multiple fields, filter to a single marker field or dedicated measurement so the same event is not counted multiple times.

### 8.5. Last for End-of-Window State

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_state" and
        r._field == "state_code"
    )
    |> aggregateWindow(every: 5m, fn: last, createEmpty: true)
~~~

`last` returns the last record with data in each window. For selectors, empty windows are dropped by design even with `createEmpty: true`; do not assume this option forces a null row for every empty window.

### 8.6. Percentiles with a Custom Function

Some functions such as `quantile()` require extra parameters. In that case, pass an anonymous function accepting `column` and `tables`:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "api_requests" and
        r._field == "latency_ms"
    )
    |> aggregateWindow(
        every: 5m,
        column: "_value",
        fn: (column, tables=<-) =>
            tables |> quantile(q: 0.95, column: column),
        createEmpty: false
    )
~~~

The query computes p95 latency separately per 5-minute window. Not every function with required arguments can be passed directly by name; use an anonymous function to supply the remaining arguments per the function signature.

## 9. Empty Windows: createEmpty and fill() Are Not the Same

### 9.1. createEmpty Defaults to true

`createEmpty` determines whether `aggregateWindow()` emits empty tables for windows containing no data. It defaults to `true`.

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: true
    )
~~~

For aggregate functions, empty windows can be preserved as empty tables. For selector functions like `last`, empty tables are dropped by design because there is no record for the selector to return.

When empty tables are unnecessary, set:

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

This is generally appropriate for charts needing only buckets with data and avoids carrying empty tables downstream.

### 9.2. fill() Only Replaces Nulls in Existing Rows

~~~flux
data
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: true)
    |> fill(value: 0.0)
~~~

`fill()` replaces null values in the chosen column (default `_value`) with the specified value. `fill(usePrevious: true)` replaces null with the preceding non-null value in the same table.

However, `fill()` **does not synthesize missing time windows**. If a minute has no row/window in the stream, `fill` will not invent a row for that minute. Generating entries for actual gaps requires a dedicated windowing/interpolation step and an explicit business policy.

### 9.3. Do Not Default Empty Buckets to 0

An empty bucket can mean:
- The device lost connectivity.
- No events occurred.
- The collector failed.
- Data arrived late.
- Filters dropped all records.

These meanings differ. For event counts, 0 may be valid once you prove the source was healthy and emitted no events. For temperature, 0 can be a misleading physical reading. For energy, missing records do not automatically prove zero consumption.

Use `fill(value: 0.0)` or `fill(usePrevious: true)` only when data rules validate that interpretation.

## 10. Choosing Aggregation Intervals by Scenario

### 10.1. Sensor Reporting Every 10 Seconds

Suppose a temperature sensor sends six samples per minute. Operations dashboards need a 24-hour trend:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

If alerts must catch threshold breaches lasting only tens of seconds, use `max` with a smaller bucket or raw queries; a 1-minute `mean` can smooth out spikes.

### 10.2. Host Fleet CPU

A 7-day dashboard needs both average CPU load and peaks:

~~~flux
base =
    from(bucket: "system_metrics")
        |> range(start: -7d)
        |> filter(fn: (r) =>
            r._measurement == "cpu" and
            r._field == "usage_system"
        )

base
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
    |> yield(name: "mean_5m")

base
    |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
    |> yield(name: "max_5m")
~~~

Both outputs share the 5-minute interval while answering different questions. Keep the `host` tag in the group key so each host gets its own series.

### 10.3. API Latency and p95

~~~flux
from(bucket: "api_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> aggregateWindow(
        every: 5m,
        fn: (column, tables=<-) =>
            tables |> quantile(q: 0.95, column: column),
        createEmpty: false
    )
~~~

During low traffic, 5-minute p95 may rely on very few requests and fluctuate sharply. You can widen the bucket to 15 minutes or show `count` alongside it so viewers see sample size.

### 10.4. Energy in Local Time

~~~flux
import "timezone"

from(bucket: "plant_metrics")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1h,
        fn: sum,
        location: timezone.location(name: "Asia/Ho_Chi_Minh"),
        createEmpty: false
    )
~~~

Each output point is the sum of incremental consumption during one hour in the chosen timezone. Verify reporting timezone and how the source system timestamps readings; never sum registers that are already cumulative totals.

## 11. Choosing Intervals for Dashboards and Downsampling Tasks

### 11.1. Use Multiple Resolutions for Different Purposes

| Data Tier | Retained Resolution | Example Use |
| --- | --- | --- |
| Raw | 1–10 seconds | Short incident investigation, inspecting spikes |
| Operational | 1 minute | Dashboards spanning hours to one day |
| Trend | 5–15 minutes | Weekly/monthly dashboards |
| Report | 1 hour or 1 day | Shift, daily, monthly reports |

These intervals are design examples. Creating buckets or downsampling tasks to store aggregated data is a separate administrative topic; here `aggregateWindow()` describes only the transformation inside a query pipeline.

### 11.2. Do Not Use One `every` for Every Screen

- Troubleshooting views need raw or 10–30 second granularity.
- Shift dashboards can use 1–5 minutes.
- Monthly reports can use 1 hour or 1 day.
- Fast threshold alerts should not rely solely on large buckets.

Querying 30 days of raw data across thousands of series yields huge payloads. Yet making `every` too large hides brief incidents. Match the interval to both display span and detection goals.

### 11.3. Aggregation Intervals and Latency

With `every: 5m`, a window can only finalize after the 5-minute span completes if users wait for final values. Real-time queries can return the current partial bucket; `mean`/`sum` will shift as new points arrive.

If a dashboard requires 10-second updates, a 5-minute bucket is not always suitable. You can pair a short-window live query with a longer-window trend query across two separate panels.

## 12. Verifying Results and Optimizing Pipelines

### 12.1. Always Filter Early

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Filter time range, measurement, field, and required tags before aggregating to shrink the volume processed by the pipeline. Avoid aggregating every field only to discard most results at the end.

### 12.2. Keep Just Enough Columns in the Group Key

Each tag in the group key can yield another output series. Keep `device` if dashboards require one line per device; drop `device` if the goal is site-level aggregation. Never group by a unique per-event tag ID unless event-level output is needed.

### 12.3. Inspecting Output

Use `yield()` to label aggregations clearly:

~~~flux
data
    |> aggregateWindow(every: 5m, fn: mean)
    |> yield(name: "mean_5m")
~~~

When a query has multiple aggregation branches, `yield(name:)` distinguishes result tables. Verify:
- Whether `_time` represents window start or stop.
- Which tags remain in the group key.
- Whether each window has enough samples.
- Whether empty buckets or nulls exist.
- Whether the function operates on the right field and numeric type.

### 12.4. Troubleshooting Unexpected Results

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No results | Range missing `_start`/`_stop`, overly strict filter, empty bucket | Check `range()` and run raw query |
| Devices no longer have separate series | `group()` merged the `device` tag | Inspect group key |
| `_time` shifted by 5 minutes | Default `timeSrc` is `_stop` | Pick `_start` if window start labels are needed |
| Empty windows disappeared | `createEmpty:false` or selector dropped empty tables | Check function and `createEmpty` |
| `fill()` does not create missing minutes | `fill` only replaces nulls in existing rows | Add explicit window generation/interpolation if truly required |
| Average hides spikes | Bucket too wide or using `mean` | Compare `mean` with `max`/raw |
| Total grows way too fast | Summing an absolute counter field | Convert counter to delta/rate first |
| p95 fluctuates wildly | Too few samples per bucket | Inspect `count` or increase `every` |
| Week starts on wrong day | Default week anchors to Thursday epoch | Use appropriate `offset` and `timezone` |
| Month has wrong boundaries | Treating a month as fixed 30 days | Use `1mo` and calendar `location` |

## 13. Practice Exercises with Answers

**Exercise 1 — Choosing every.** A sensor sends one sample every 10 seconds. Which `every` gives one-minute averages?

**Answer:** `every: 1m`. With steady data, each bucket holds roughly six samples. If the collector drops samples, actual record counts may be lower.

**Exercise 2 — Distinguishing every and period.** What kind of windows do `every: 5m, period: 15m` produce?

**Answer:** 15-minute windows starting every 5 minutes; windows overlap by 10 minutes. A single point can participate in multiple windows.

**Exercise 3 — Production hour starts at 06:15.** To shift one-hour windows to this boundary, which parameter should be adjusted?

**Answer:** `offset: 15m` in `aggregateWindow()` to shift window boundaries. Verify both timezone and start/stop bounds in the output.

**Exercise 4 — Weekly report starting on Monday.** Why might default `every: 1w` misalign with your calendar?

**Answer:** Flux anchors weeks to Unix epoch Thursday. Use `offset: -3d` to start weeks on Monday UTC; for local time, also pass an appropriate `location`.

**Exercise 5 — Window with no events.** Does `createEmpty: true` always generate a row with `_value = 0`?

**Answer:** No. For aggregate functions, it preserves empty tables; selector functions drop empty tables. `fill()` only replaces nulls in existing rows and does not synthesize missing time windows.

**Exercise 6 — Choosing functions for CPU.** A dashboard needs both typical CPU and peak CPU every 5 minutes. What should be used?

**Answer:** Run two `aggregateWindow()` branches both with `every: 5m`, one with `fn: mean` and one with `fn: max`. `mean` describes typical load while `max` preserves spikes.

**Exercise 7 — Counting requests.** Each request is written as one record. To count requests every 1 minute, which function is used?

**Answer:** `fn: count` with `every: 1m`, after filtering the right measurement/field so each request is counted only once.

**Exercise 8 — Power meter counter.** A field records cumulative meter readings, e.g., 100.2, 100.7, 101.0 kWh. Should `fn: sum` be used directly?

**Answer:** No. That is an absolute register; `sum` would repeatedly add past totals. Convert to deltas between readings first, then sum per window.

**Exercise 9 — Output carries window end timestamp.** To label aggregates with window start instead, what should change?

**Answer:** Set `timeSrc: "_start"` while keeping `timeDst: "_time"`. `timeSrc` defaults to `_stop`.

## 14. Pre-Dashboard Interval Selection Checklist

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Sampling | How often does the source report and is it steady? | Known expected samples per bucket |
| Business question | Need average, peak, total, count, or last? | Function matches field semantics |
| every | Does window spacing match desired resolution? | Neither too coarse nor too granular |
| period | Should windows overlap or have gaps? | Any overlap/gap is intentional |
| offset | Need alignment to shift, hour, or day? | Window boundaries match business schedule |
| location | Which timezone governs reporting? | Days/weeks/months match calendar |
| group key | Which tags split results? | No accidental merging of devices/services |
| createEmpty | Should empty tables be kept? | Aggregate vs. selector behavior understood |
| fill | Null value vs. missing window? | Never use `fill` to fabricate nonexistent windows |
| timestamp | Should `_time` reflect start or stop? | Dashboard plots accurate boundaries |
| version | Running Flux on OSS 2.x? | Not calling native Flux on InfluxDB 3 Core |
| validation | Compared raw against aggregate? | Values and sample counts are reasonable |

## 15. Official References

1. [InfluxDB OSS 2.x — aggregateWindow() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — `every`, `period`, `offset`, `fn`, `location`, `timeSrc`, `timeDst`, and `createEmpty` parameters.
2. [Flux — aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — function signature, aggregate/selector examples, and custom functions.
3. [InfluxDB OSS 2.x — Window and aggregate data](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/) — windowing, group keys, and downsampling.
4. [Flux — window() function](https://docs.influxdata.com/flux/v0/stdlib/universe/window/) — `every`, `period`, `offset`, `location`, and Unix epoch week anchoring.
5. [Flux — fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/) — replacing nulls in existing rows.
6. [InfluxDB OSS 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — distinguishing nulls from empty time windows.
7. [InfluxDB OSS 2.x — Process data](https://docs.influxdata.com/influxdb/v2/get-started/process/) — downsampling and choosing data resolution.
8. [Flux — count() function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/) — counting records and preserving empty tables.

> **Interval Selection Principle:** `every` sets window cadence; `period` sets window length; `offset` and `location` align boundaries; `fn` defines statistical semantics; `group key` decides which series are aggregated together. Always reconcile aggregates against raw data and verify output timestamps before using them in dashboards or reports.
