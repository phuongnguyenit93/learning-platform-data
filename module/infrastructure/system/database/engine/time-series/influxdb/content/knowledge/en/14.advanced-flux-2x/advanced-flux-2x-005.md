# movingAverage(), cumulativeSum(), and Trend Analysis

## Goal: Smoothing Signals and Tracking Running Totals with Flux

Metrics from servers, sensors, and production lines often fluctuate from reading to reading. A temperature sensor may jitter due to noise; completed unit counts rise steadily over time; a power meter may report a total energy counter running since startup. These series call for different analytical techniques:

- **Moving average** smooths out short-term fluctuations to reveal the underlying trend.
- **Cumulative sum** accumulates incremental values record by record to observe cumulative progress.
- **Counter increase** handles cumulative counters from devices, even when counters reset or wrap.

Flux provides `movingAverage()` and `cumulativeSum()` for the first two transformations. The key thing to understand before using them is that they operate **per table** in the stream, following the current row order and the table's group key. If data is grouped incorrectly or ordered improperly in time, results can still be syntactically valid while being semantically wrong for the business logic.

This lesson belongs to the **Advanced Flux (2.x)** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. It focuses on how both functions work, how to prepare data, and how to combine them with `aggregateWindow()`, `timedMovingAverage()`, `derivative()`, and `increase()` for trend analysis.

After this lesson, you will be able to:

1. Use `movingAverage(n:)` to smooth a series by sample count.
2. Distinguish record-count windows from duration-based windows.
3. Use `cumulativeSum()` on delta values such as units produced per minute or energy consumed per interval.
4. Control accumulation scope via group keys, `group()`, and `window()`.
5. Identify when `increase()` must be used instead of summing raw counters directly.
6. Handle ordering, nulls, warm-up data spans, and reset points before publishing results to dashboards.

## 1. Foundation: Flux Transforms Each Table in a Stream

`from()` returns a stream consisting of one or more tables. Each table has a group key, schema, and rows. In InfluxDB data, the group key typically includes `_measurement`, `_field`, and tags such as `site`, `device`, and `line`.

For example, measurement `environment` with two sensors:

| _time | site | device | _field | _value |
|---|---|---|---|---:|
| 08:00 | plant-a | sensor-01 | temperature_c | 26.1 |
| 08:01 | plant-a | sensor-01 | temperature_c | 26.4 |
| 08:02 | plant-a | sensor-01 | temperature_c | 26.2 |
| 08:00 | plant-a | sensor-02 | temperature_c | 27.0 |
| 08:01 | plant-a | sensor-02 | temperature_c | 27.3 |
| 08:02 | plant-a | sensor-02 | temperature_c | 27.1 |

Flux typically represents these as two tables:

```text
Table A: site=plant-a, device=sensor-01, _field=temperature_c
08:00  26.1
08:01  26.4
08:02  26.2

Table B: site=plant-a, device=sensor-02, _field=temperature_c
08:00  27.0
08:01  27.3
08:02  27.1
```

`movingAverage()` and `cumulativeSum()` run independently on each table. Consequently:

- Keeping the default group key gives each sensor its own moving average and cumulative sum.
- `group(columns: ["site"])` merges tables across devices within the same site into per-site tables.
- `group()` with no arguments merges all data into one table; devices can then get mixed together.

`group()` does not guarantee row order. After changing the group key, if the calculation depends on time, call `sort(columns: ["_time"])` before invoking the function.

## 2. movingAverage(): Sample-Count Moving Average

### 2.1. How it works

`movingAverage(n: N)` computes the average of the current value and the `N - 1` preceding values in the same table. `n` is a **record count**, not a number of minutes or seconds.

With `n: 3`, the windows are:

| Result Row | Values Used in Calculation |
|---|---|
| Row 1 | Fewer than 3 rows; no output yet |
| Row 2 | Fewer than 3 rows; no output yet |
| Row 3 | `(v1 + v2 + v3) / 3` |
| Row 4 | `(v2 + v3 + v4) / 3` |
| Row 5 | `(v3 + v4 + v5) / 3` |

Example:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> sort(columns: ["_time"])
    |> movingAverage(n: 3)
```

The function uses the `_value` column by default and returns `_value` as a float. For standard InfluxDB data, `_value` is the column to process.

### 2.2. Hand-calculated example

Suppose a sensor records:

| Time | Raw Temperature |
|---|---:|
| 08:00 | 10 |
| 08:01 | 12 |
| 08:02 | 14 |
| 08:03 | 20 |
| 08:04 | 18 |
| 08:05 | 16 |

Using `movingAverage(n: 3)`:

| Time of Window's Last Row | Calculation | Moving Average |
|---|---|---:|
| 08:02 | `(10 + 12 + 14) / 3` | 12.00 |
| 08:03 | `(12 + 14 + 20) / 3` | 15.33 |
| 08:04 | `(14 + 20 + 18) / 3` | 17.33 |
| 08:05 | `(20 + 18 + 16) / 3` | 18.00 |

The first two rows do not appear in the result because there are not yet three rows for a full window. The timestamp of each result is the timestamp of the current row—that is, the end of the window; the function does not place the timestamp at the midpoint of the window.

### 2.3. How are nulls handled?

`movingAverage()` ignores `null` values within the calculation window:

- If a window contains both numeric values and nulls, only non-null values participate in the calculation.
- If all values in the window are null, the result is `null`.
- The function still spans `n` input rows; nulls do not stretch a three-row window to reach three non-null values further back.

Example with `n: 3`:

| Row | _value | Rows in Window | Result |
|---|---:|---|---:|
| 1 | -2 | Fewer than 3 rows | None |
| 2 | null | Fewer than 3 rows | None |
| 3 | 7 | `-2, null, 7` | 2.5 |
| 4 | null | `null, 7, null` | 7 |
| 5 | null | `7, null, null` | 7 |
| 6 | 4 | `null, null, 4` | 4 |

Do not automatically replace `null` with `0` before smoothing. A missing temperature sample does not mean 0°C; replacing `null` with `0` pulls the average down artificially. Only use `fill()` or `map()` to substitute missing values when business rules confirm the replacement value is meaningful.

### 2.4. Choosing n by sample count

A larger `n` yields a smoother curve but reacts more slowly to real changes:

| n | Effect | Suitable Use Cases |
|---:|---|---|
| 3 | Light smoothing, fast reaction | Low-noise sensor signals |
| 5 | Balance between noise and lag | Temperature, CPU, vibration |
| 15 | Strong smoothing, greater lag | Slow trends, overview dashboards |
| 60 | Represents a longer trend if each row is one minute | Hourly observations |

Do not pick `n` solely on the number itself. Consider sampling frequency and acceptable lag. If a sensor emits every 10 seconds, `n: 6` covers six consecutive records; if the sensor emits irregularly, six records may span minutes or hours.

### 2.5. movingAverage() is not a time-based window

Suppose data arrives at 08:00, 08:01, 08:02, 08:10, and 08:11. At row 08:11, `movingAverage(n: 3)` uses records 08:02, 08:10, and 08:11. It does not know the spacing between samples is uneven.

If the requirement is "average of the last 5 minutes", consider `timedMovingAverage()` instead of `movingAverage(n:)`. The time-based function uses:

- `period`: duration over which to compute the average.
- `every`: frequency at which to emit an average value.

Example:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> timedMovingAverage(every: 1m, period: 5m)
```

`timedMovingAverage()` was introduced in Flux 0.36.0. Check the server's Flux runtime before using it on older systems. `movingAverage()` was introduced in Flux 0.35.0.

## 3. Normalizing Frequency Before Smoothing

If devices send samples at irregular cadences, you can normalize into one-minute windows before computing the moving average. `aggregateWindow()` groups data by time intervals and applies an aggregate per window.

Example computing a 1-minute mean, then a 5-sample moving average of those minute values:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> filter(fn: (r) => r._time >= now() - 1h)
```

Explanation:

1. `range(start: -65m)` fetches a 5-minute buffer so there is enough input data for the five-sample moving average window.
2. `aggregateWindow(every: 1m, fn: mean)` produces one mean value for each minute that has data.
3. `sort()` guarantees chronological order after transformations.
4. `movingAverage(n: 5)` smooths five 1-minute mean values.
5. The final filter restricts display to the last hour without cutting off warm-up data before computing the moving average.

`aggregateWindow()` typically sets `_time` to the window boundary (`_stop` by default). This timestamp represents the aggregated window, not the timestamp of a single raw measurement. `createEmpty: false` drops windows with no data; if `true` is chosen, check how aggregates and nulls affect the moving average.

**Warm-up rule:** if you need to display a moving average starting at time T, you must fetch enough data prior to T to populate the window's rows. With `n: 5` and 1-minute data, fetch at least four samples prior to T (usually with extra margin to tolerate missing samples). Do not place the display filter before `movingAverage()` if it drops samples needed for the first window.

## 4. cumulativeSum(): Running Total Per Table

### 4.1. How it works

`cumulativeSum()` computes a running sum of non-null values in a table. By default it operates on `_value`; you can pass a `columns` list to select other columns. The output schema preserves the input table structure.

Example:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

If each record represents the additional units produced in the preceding interval, `cumulativeSum()` turns those delta counts into a running production total over the query range.

### 4.2. Hand-calculated example

A production line records units completed each minute:

| Time | units_delta | cumulative sum |
|---|---:|---:|
| 08:00 | 3 | 3 |
| 08:01 | 4 | 7 |
| 08:02 | 2 | 9 |
| 08:03 | 5 | 14 |
| 08:04 | 1 | 15 |

Flux:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum(columns: ["_value"])
```

The resulting `_value` is the sum from the first record in the table within the query range up to the current record. The function has no inherent awareness of production days, shifts, or counter start times; that scope is governed by `range()`, group key, and `window()`.

### 4.3. Separate cumulative totals per device

If `device` remains in the group key, each sensor gets its own running total:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site", "line", "device"])
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

This pattern is suitable when viewing each device's progress. Each table starts summing from its own first record.

### 4.4. Combined cumulative total per site

If you need total production across all devices at each site, combine devices into tables per `site`, sum deltas within the same time window, and then accumulate:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 1m,
        fn: sum,
        createEmpty: false,
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

`group(columns: ["site"])` removes `line` and `device` from the group key so devices within the same site are grouped together. `aggregateWindow(fn: sum)` sums deltas within each minute. Then `cumulativeSum()` produces one running total per site.

If you omit `aggregateWindow()` and multiple devices emit points at the same timestamp, the result can have multiple rows with the same timestamp and the running total increments row by row in processing order. Aggregating by window yields one site value per minute, which is easier to read on dashboards.

### 4.5. Selecting columns

Default:

```flux
data
    |> cumulativeSum()
```

Equivalent to:

```flux
data
    |> cumulativeSum(columns: ["_value"])
```

If a table has multiple independent numeric columns, you can specify the list of columns to accumulate:

```flux
data
    |> cumulativeSum(columns: ["_value", "energy_wh"])
```

Columns are accumulated independently. Select only numeric columns whose semantics are additive; do not accumulate timestamps, string tags, boolean states, or fields with incompatible units.

## 5. Accumulation Boundaries and Group Keys

### 5.1. cumulativeSum() restarts for each table

The function does not maintain a single global accumulator across the entire bucket. It runs per input table. For example:

```text
Table device=A
delta: 2, 3, 1
sum:   2, 5, 6

Table device=B
delta: 4, 2, 5
sum:   4, 6, 11
```

If you remove the `device` tag from the group key, rows from A and B can be placed in the same table, producing one shared running series. This is a business decision, not a syntax optimization:

| Group Key | Accumulation Scope |
|---|---|
| `["site", "line", "device"]` | Per device within each line/site |
| `["site", "line"]` | Combined total per line |
| `["site"]` | Combined total per site |
| `[]` or `group()` | One total for the entire stream |

Do not call `group()` mechanically. If data spans multiple units, measurements, or fields with different meanings, merging everything can corrupt calculations or trigger type errors.

### 5.2. group() can disrupt ordering

Flux does not guarantee row order after `group()`. Always re-sort before computing rolling averages or running totals:

```flux
data
    |> group(columns: ["site"])
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

If data contains multiple points with the same `_time`, row order among tied timestamps does not necessarily reflect event order. If a deterministic total per timestamp is required, aggregate deltas by time bucket before calling `cumulativeSum()`.

### 5.3. Resetting totals per day or per shift

A `range(start: -30d)` query produces a running total starting 30 days ago; it does not automatically reset at midnight. To reset at daily boundaries, partition the data into time windows first:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> window(every: 1d)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

`window(every: 1d)` creates a separate table for each day within each group key. `cumulativeSum()` starts fresh for each table, so the running total resets on every daily window. `_start` and `_stop` represent window boundaries; `_time` keeps each record's timestamp.

If the business day or shift does not start at 00:00 UTC, choose an `offset` for `window()` matching the desired boundary and verify results around shift handovers. Example:

```flux
data
    |> window(every: 1d, offset: -7h)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Offset `-7h` illustrates aligning a UTC+7 day window; use it only when operations actually start at that boundary. For multi-hour production shifts or site-specific schedules, design windows accordingly.

## 6. Distinguishing Delta Values from Device Cumulative Counters

This is a very common analytical mistake.

### 6.1. Delta data: use cumulativeSum()

If each point is the increment since the previous reading, for example:

| Time | units_delta |
|---|---:|
| 08:00 | 3 |
| 08:01 | 4 |
| 08:02 | 2 |
| 08:03 | 5 |

Then total production in the interval is `3 + 4 + 2 + 5 = 14`. `cumulativeSum()` is appropriate.

### 6.2. Total counter from a device: do not sum snapshots directly

A power meter might emit an accumulated total `energy_total_kwh`:

| Time | energy_total_kwh |
|---|---:|
| 08:00 | 1200 |
| 08:01 | 1204 |
| 08:02 | 1209 |
| 08:03 | 1211 |

This is a pre-accumulated reading. Calling `cumulativeSum()` directly produces `1200, 2404, 3613, 4824`, which is completely wrong for actual energy consumed. For monotonically increasing counters, use `difference()` to get per-interval increments; if the counter can reset or wrap, use `increase()` to compute the running sum of non-negative differences:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "power_meter" and
        r._field == "energy_total_kwh" and
        r.device == "meter-01"
    )
    |> sort(columns: ["_time"])
    |> increase()
```

`increase()` treats negative differences as resets/wraps and accumulates non-negative increments. When a counter resets between two scrapes, the exact amount consumed during the reset interval cannot be known without additional data; `increase()` assumes the unobserved increment is unknown and accuracy may be lost. Check the function reference and device counter behavior.

### 6.3. How do difference() and increase() differ?

| Function | Output | When to Use |
|---|---|---|
| `difference()` | Difference between two consecutive rows | Want to inspect up/down changes between measurements |
| `difference(nonNegative: true)` | Negative differences become `null` | Only want increases, without accumulating across resets |
| `increase()` | Running total of non-negative differences | Counter can reset/wrap and estimated total increase is needed |
| `cumulativeSum()` | Running total of the input values themselves | Input values are already deltas/increments |

Do not stack `increase()` followed by `cumulativeSum()` without verifying semantics: `increase()` already returns the cumulative increase of the counter. Usually only one transformation matching the data type is needed.

## 7. Combining movingAverage() and cumulativeSum() in Trend Analysis

### 7.1. Smoothing per-minute production

If each minute reports `units_delta`, you can normalize by per-minute sum first, then compute a moving average:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
```

The output answers: "Over the last few minutes, what is the average production rate per minute?" It reveals trends rather than reacting to single-minute noise.

### 7.2. Tracking total production in a shift

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

The result is a rising cumulative production curve across the 8-hour query span. To reset at the actual shift start, set `range()` to start at the shift start or use `window()` along shift boundaries.

### 7.3. Using derivative to observe rate of change

A moving average can reduce noise before calculating the rate of change:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> derivative(unit: 1m, nonNegative: false)
```

`derivative(unit: 1m)` computes the rate of change of `_value` per minute. For temperature, the output unit is °C/minute. `nonNegative: false` preserves both upward and downward trends; if only increases are kept, decreases will be dropped or converted to `null` per function configuration.

A trend series can be read in three layers:

1. **Raw:** individual measurements showing true fluctuations and spikes.
2. **Moving average:** smoothed baseline making upward/downward direction clear.
3. **Derivative:** rate of change of the smoothed curve, highlighting whether a trend is accelerating or slowing down.

Do not delete or overwrite raw data with a moving average. The smoothed curve is an analytical view; brief spikes are attenuated and real-time alerts often should not rely solely on smoothed curves.

### 7.4. Combining running total and moving average

A production dashboard can display two panels:

- `cumulativeSum()` shows total units produced up to the current moment.
- `movingAverage()` on `units_delta` shows recent production pace.

These two curves answer two different questions. The running total normally rises over time; the moving average can rise or fall. Never use the cumulative curve to judge current instantaneous pace.

## 8. Effects of range, Group Key, and Missing Data

### 8.1. range() defines the starting point of the sum

`cumulativeSum()` sees only the rows fed into the table. If a query uses `range(start: -1h)`, the running total starts from data one hour ago—not from the start of the day or device boot time.

If the dashboard needs a total since shift start, set `range()` to start at shift start. If you need daily totals over multiple weeks, use `window(every: 1d)` before `cumulativeSum()` to establish reset boundaries.

### 8.2. Group key changes the scope of movingAverage

`movingAverage()` also runs per table. Keeping `device` smooths each sensor separately. Merging all devices before computing can interleave samples from multiple devices inside the same `n`-row window; the average then no longer represents a single sensor's trend.

Clarify your goal:

- Per-device trend: keep `site`, `line`, and `device` in the group key.
- Per-line trend: combine devices in the line and aggregate by time bucket first.
- Site-wide trend: group by `site`, aggregate each time window, and then apply moving average.

### 8.3. Irregular data and gaps

`movingAverage(n:)` is row-count based, so the actual time span covered varies with data cadence. When true time-duration windows are required, use `timedMovingAverage()` or `aggregateWindow()` beforehand.

Having no row in a minute is different from having a row with `_value = 0`. `aggregateWindow(createEmpty: false)` drops empty windows; `createEmpty: true` can produce empty tables/windows, though aggregates and selectors handle them differently. Inspect actual output before feeding it into `movingAverage()` or `cumulativeSum()`.

### 8.4. Do not arbitrarily convert missing data into 0

If a sensor stops sending data, the running total of deltas may flatten out because no new increments arrive. That does not prove actual production is 0; the collector might be down. Monitor ingest/heartbeat status alongside business metrics.

## 9. Comparison Table of Transformations

| Function | Scope | Meaning | Example |
|---|---|---|---|
| `movingAverage(n:)` | Last `n` rows in each table | Smoothing by sample count | Average temperature of the last 5 samples |
| `timedMovingAverage(every:, period:)` | Defined duration | Smoothing by duration | 5-minute average emitted every minute |
| `cumulativeSum()` | From the first row in the current table | Running total of deltas | Total units since shift start |
| `sum()` | All rows in each table | Single total | Total production in the query range |
| `difference()` | Two consecutive rows | Change between rows | Increment between two counter snapshots |
| `increase()` | Accumulated non-negative differences | Total increase of a counter with resets/wraps | Process request counter |
| `derivative()` | Two consecutive rows over time | Rate of change | °C/minute, bytes/second |

## 10. Hands-On Exercise: Tracking Line Temperature and Production

### Scenario

Bucket `factory_metrics` contains:

- Measurement `environment`, field `temperature_c`, tags `site`, `line`, `device`.
- Measurement `production`, field `units_delta`, tags `site`, `line`, `device`.
- Measurement `power_meter`, field `energy_total_kwh`, tag `device`.

The dashboard needs:

1. Raw temperature and 5-sample moving average per sensor.
2. Cumulative production per line since shift start.
3. Cumulative production per site, summing all devices per minute.
4. Energy increase from a counter that can reset.
5. Temperature rate of change in °C/minute.

### A. Per-sensor temperature moving average

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
```

Keep the per-device group key so samples from different sensors are not mixed.

### B. Cumulative production per line

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site", "line"])
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Devices in the same line are summed per minute, then accumulated per line.

### C. Energy counter with resets

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "power_meter" and
        r._field == "energy_total_kwh"
    )
    |> group(columns: ["device"])
    |> sort(columns: ["_time"])
    |> increase()
```

`increase()` is more appropriate than `cumulativeSum()` when input values are counter snapshots. Verify whether devices wrap/reset and understand accuracy limitations between scrapes.

### D. Temperature rate of change

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> derivative(unit: 1m, nonNegative: false)
```

### Self-assessment questions

1. Does `movingAverage(n: 5)` average five minutes or five rows?
2. Why does moving average produce no output for the leading rows?
3. Does `cumulativeSum()` automatically reset at midnight?
4. What can happen if you group all devices together before `movingAverage()`?
5. When the input is a total meter counter, should you use `cumulativeSum()` or `increase()`?
6. Why do you need to fetch extra data prior to the display range for a moving average?

**Answers:**

1. Five rows in each table; the actual time span depends on the sampling cadence.
2. Fewer than `n` rows are available to form a full window.
3. No. You must bound `range()` or partition tables per day/shift with `window()`.
4. Samples from multiple devices can be mixed inside the same window.
5. `increase()` for counters that can reset/wrap; `cumulativeSum()` is for values that are already deltas.
6. Preceding samples are required so the first window at the display start time has enough data.

## 11. Common Error Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| Moving average lags or is over-smoothed | `n` is too large | Reduce `n`, compare raw vs. smoothed |
| Moving average covers inconsistent time spans | Irregular point cadence | Use `timedMovingAverage()` or `aggregateWindow()` |
| Missing leading rows in output | Fewer than `n` rows available | Fetch warm-up data prior to display range |
| Moving average mixes devices | Group key dropped `device` tag | Group by device or aggregate by time first |
| Moving average dragged down by zeros | Missing values replaced with `0` | Keep nulls or apply a justified imputation rule |
| Running total starts low when dashboard range changes | `range()` started later | Set start to shift/day start or window by cycle |
| Running totals of devices add together | Group key grouped too broadly | Set group key to device/line/site per goal |
| Running total grows abnormally over time | Counter snapshots fed into `cumulativeSum()` | Use `difference()`/`increase()` per counter semantics |
| Running total does not reset daily | No window boundary created | Use `window(every: 1d)` before `cumulativeSum()` |
| Results not chronologically ordered after `group()` | `group()` does not guarantee sort | Add `sort(columns: ["_time"])` |
| Site total has multiple rows at the same timestamp | Accumulated per device before per-minute aggregation | Aggregate deltas by time bucket after grouping by site |
| Counter reset loses increments | Scrape interval around reset lacks resolution | Increase scrape rate; cross-check reset logs and `increase()` limits |
| Large spike in `derivative` | Abnormal timestamp gap or outlier data | Normalize cadence, filter bad data, inspect timestamps |

## 12. Pre-Dashboard Checklist for Transformations

- [ ] Confirmed whether the field is a measurement gauge, delta, or cumulative counter.
- [ ] Defined the group key and table scope for each calculation.
- [ ] Data is sorted by `_time` after changing group keys.
- [ ] `movingAverage(n:)` is chosen based on sample count and acceptable lag.
- [ ] Considered `timedMovingAverage()` or `aggregateWindow()` if duration-based windows are required.
- [ ] Fetched extra warm-up data prior to the display time range.
- [ ] Nulls and missing data are not arbitrarily turned into zeros.
- [ ] `cumulativeSum()` is applied only to additive delta values.
- [ ] Counters with resets/wraps use `increase()` and its assumptions are understood.
- [ ] Decided whether running totals reset by query range, day, or shift.
- [ ] Verified results per device, per site, and when no data is present.
- [ ] Dashboard keeps the raw series available for comparison against smoothed lines.

## Official References

1. [Flux — movingAverage()](https://docs.influxdata.com/flux/v0/stdlib/universe/movingaverage/) — sample-count windows, null handling, and per-table results.
2. [Flux — cumulativeSum()](https://docs.influxdata.com/flux/v0/stdlib/universe/cumulativesum/) — running sums, default column, and per-table processing.
3. [InfluxDB OSS v2 — Calculate the moving average](https://docs.influxdata.com/influxdb/v2/query-data/flux/moving-average/) — comparing sample-based moving average with duration-based timed moving average.
4. [Flux — timedMovingAverage()](https://docs.influxdata.com/flux/v0/stdlib/universe/timedmovingaverage/) — `every`, `period`, and duration windows.
5. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — normalizing data into time windows.
6. [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — altering group keys; ordering not guaranteed after grouping.
7. [Flux — increase()](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/) — cumulative non-negative increase and handling counter resets/wraps.
8. [Flux — difference()](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/) — differences between consecutive values.
9. [Flux — derivative()](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/) — rate of change per time unit.
10. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/) — stream of tables and group keys.

**Key Takeaway:** `movingAverage()` smooths by row count; `timedMovingAverage()` smooths by duration. `cumulativeSum()` sums deltas within each table and resets at each new table boundary. Group keys, chronological order, and `range()` govern calculation scope. If the source emits cumulative device counters, compute increments with `increase()` rather than directly summing counter snapshots.