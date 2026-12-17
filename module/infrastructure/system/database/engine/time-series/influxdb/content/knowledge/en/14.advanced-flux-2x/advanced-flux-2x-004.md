# difference(), derivative(), increase(), and Counter Resets

> **Chapter:** Advanced Flux (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Compute differences between consecutive measurements, rates of change over time, and total counter increments using Flux in InfluxDB 2.x. Focuses on distinguishing gauges from counters, handling counter resets, preserving per-series boundaries, and avoiding boundary errors when the query window cuts off the preceding sample.

## 1. Why Can't You Use the Final Counter Value as the Generated Amount?

A web service records the metric `http_requests_total`. The counter rises from 4,302 to 5,091 while the service is running. After a restart, the process comes back up and the counter resets to 13. If a dashboard shows only the latest value, operators see 13 requests and might conclude traffic is near zero. If they take the difference between two consecutive samples, `13 - 5091 = -5078` also fails to reflect the actual requests served.

Three distinct questions must be separated:

1. **What is the change between two samples?** Use `difference()`.
2. **How fast is the value changing over time?** Use `derivative()`.
3. **How much has the counter increased in total, including across resets?** Use `increase()`.

All three functions transform data across consecutive records, but their semantics differ. Picking the wrong function can produce negative spikes, drop increments, or turn a gauge into a meaningless cumulative sum.

## 2. Distinguish Gauges from Counters Before Computing

### 2.1. Gauge: values that can go up or down

A gauge represents state at a point in time. Values can move in either direction:

- Sensor temperature: 28.5°C, 29.1°C, 27.8°C.
- RAM in use: 4.2 GiB, 5.0 GiB, 4.6 GiB.
- Requests waiting in queue: 15, 22, 18.
- Active connections: 80, 91, 73.

For a gauge, a negative difference is usually meaningful information. For example, a queue dropping from 22 to 18 means 4 fewer requests are waiting.

### 2.2. Counter: cumulative values that normally only increase

A counter represents the total count of events since startup or since the last reset:

- Total requests processed.
- Total bytes sent/received.
- Total packets or errors.
- Total completed jobs.

Counters normally increase monotonically, but can return to 0 or a small value when a process restarts, a device reboots, or a hardware counter wraps around its limit. Thus, a decrease must be treated as a potential reset/wrap, not automatically as negative activity.

| Characteristic | Gauge | Counter |
|---|---|---|
| Can increase | Yes | Yes |
| Can decrease normally | Yes | Usually no |
| Reset/restart | New state value | May restart from 0 |
| Examples | RAM used, temperature, queue depth | requests_total, bytes_total |
| Common functions | `difference`, `derivative` | `increase`, followed by `difference`/`derivative` if needed |

**Rule:** do not apply `increase()` to a gauge. It discards decreases and accumulates non-negative increments, so a fluctuating gauge will be misinterpreted as a growing total.

## 3. Flux Processes Per Table, Not Across All Series

Before applying transformation functions, understand how data is grouped. In InfluxDB 2.x, `from()` and `range()` normally return a stream of tables; the group key holds series-identifying columns such as measurement, tags, and field.

Example data:

```text
http,host=api-01,service=checkout requests_total=4302i 1760000000000000000
http,host=api-01,service=checkout requests_total=4844i 1760000010000000000
http,host=api-01,service=checkout requests_total=5091i 1760000020000000000
http,host=api-01,service=checkout requests_total=13i   1760000030000000000
http,host=api-01,service=checkout requests_total=215i  1760000040000000000
http,host=api-02,service=checkout requests_total=800i  1760000000000000000
http,host=api-02,service=checkout requests_total=910i  1760000010000000000
```

The two hosts form two separate series. `difference()`, `derivative()`, and `increase()` execute independently on each input table. With default InfluxDB data, the group key already separates series by measurement, tag set, and field.

This matters because you must never compute differences between `api-01`'s counter and `api-02`'s counter. If you use `group(columns: [])` or alter the group key to merge multiple hosts into one table before computing, the calculation can subtract values from two different machines.

**Preserve counter identity:** each counter must be computed separately per host, service, device, or entity-identifying tag. If a `group()` step is present, retain the required identity columns and check the group key before computing.

## 4. difference(): Difference Between Two Consecutive Values

### 4.1. Formula

`difference()` returns the difference between the current value and the immediately preceding value in the same table:

\[
\Delta_i = value_i - value_{i-1}
\]

By default, the function operates on `_value`. If a table has \(n\) records, the default output has \(n-1\) records because the first record has no preceding value to compare against.

Example:

| Time | Input `_value` | `difference()` |
|---|---:|---:|
| 10:00:00 | 100 | — |
| 10:00:10 | 115 | 15 |
| 10:00:20 | 111 | -4 |
| 10:00:30 | 120 | 9 |

Negative results are not errors if the data is a gauge. For queue depth, a drop of 4 is useful signal.

### 4.2. Syntax and parameters

```flux
data
    |> difference()
```

Key parameters:

| Parameter | Default | Meaning |
|---|---|---|
| `columns` | `["_value"]` | Numeric columns for which to compute differences |
| `nonNegative` | `false` | If true, do not output negative differences; decreases return `null` |
| `keepFirst` | `false` | If true, retain the first record with a `null` difference value |
| `initialZero` | `false` | When combined with `nonNegative: true`, use `0` as the baseline if the next value is smaller than the previous |

Example specifying a column:

```flux
data
    |> difference(columns: ["requests_total"])
```

In standard InfluxDB long format, the field value lives in `_value`, so specifying `columns` is usually unnecessary.

### 4.3. Keeping or dropping the first record

Default:

```flux
data
    |> difference()
```

The first record of each table is dropped because it has no predecessor. If you need to keep the initial timestamp slot for alignment with other data:

```flux
data
    |> difference(keepFirst: true)
```

With `keepFirst: true`, the first record remains present, but its difference value is `null`. This is not zero; it means the difference could not be computed due to a missing prior sample.

If you later apply `fill(value: 0)` or replace `null` with `0`, do so intentionally: the first record does not prove the increment was zero.

### 4.4. Non-negative and initialZero

For counters, negative differences usually indicate a reset or wrap. You can suppress negative differences:

```flux
data
    |> difference(nonNegative: true)
```

If a counter drops from 5,091 to 13, the output at the drop sample is `null`. The function does not assume 13 is the post-reset increment.

If you want to assume the counter reset to 0 and the current value is the increase since the reset, use:

```flux
data
    |> difference(
        nonNegative: true,
        initialZero: true,
    )
```

When the new value is less than the previous value, the calculation uses 0 as the prior value. For example, 5,091 → 13 produces a difference of 13 instead of -5,078 or `null`.

This approach returns only **per-interval differences**. It does not produce a cumulative total across multiple resets; if you need total increase across a window, see `increase()`.

Comparison of the three modes when a counter drops from 5,091 to 13:

| Mode | Result for 5,091 → 13 transition | Meaning |
|---|---:|---|
| `difference()` | -5,078 | Keeps the raw algebraic delta, showing the drop |
| `difference(nonNegative: true)` | null | Suppresses negative deltas |
| `difference(nonNegative: true, initialZero: true)` | 13 | Assumes the counter restarted from 0 |

### 4.5. Handling nulls

`difference()` handles nulls according to Flux rules:

- If the current value is `null`, the difference is `null`.
- If the previous value is `null`, Flux uses the most recent preceding non-null value to compute the difference with the current value.
- If there was no preceding non-null value, the result is `null`.

Consequently, the time span between two input records used in a difference may exceed one scrape interval if null samples sit in between. Do not assume `difference()` always subtracts two adjacent raw timestamps; inspect output timestamps and source data.

## 5. derivative(): Rate of Change Over Time

### 5.1. Formula

`derivative()` computes the rate of change between two consecutive records:

\[
rate_i = \frac{value_i - value_{i-1}}{time_i - time_{i-1}} \times unit
\]

`unit` is the time duration used to express the rate. By default `unit: 1s`, so results are change per second.

Queue depth example:

| Time | Queue depth | Change | Elapsed time | `derivative` (per second) |
|---|---:|---:|---:|---:|
| 10:00:00 | 10 | — | — | — |
| 10:00:10 | 30 | +20 | 10 seconds | +2.0 |
| 10:00:20 | 20 | -10 | 10 seconds | -1.0 |
| 10:00:40 | 40 | +20 | 20 seconds | +1.0 |

Here the last record is 20 seconds after the previous one, so the rate is 20/20 = 1 unit/second, not 2. When scrape intervals are irregular, `derivative()` uses the actual elapsed time between record timestamps.

### 5.2. Syntax and parameters

```flux
data
    |> derivative()
```

| Parameter | Default | Meaning |
|---|---|---|
| `columns` | `["_value"]` | Columns for which to compute rate |
| `unit` | `1s` | Time unit of the rate |
| `timeColumn` | `"_time"` | Timestamp column used to compute elapsed time |
| `nonNegative` | `false` | Return `null` for negative rates |
| `initialZero` | `false` | With `nonNegative`, use 0 as baseline if the new value decreases |

Example converting to requests per minute:

```flux
data
    |> derivative(unit: 1m)
```

If a counter increases by 120 requests over 30 seconds, the default derivative is 4 requests/second; with `unit: 1m`, the result is 240 requests/minute. Note that `unit` only changes rate normalization, not the sampling interval.

### 5.3. Time ordering

`derivative()` assumes records are ordered by `_time`. Data from InfluxDB is typically already time-ordered within each table, but an intermediate transformation or `group()` can alter the order.

With `n` records in a table, `derivative()` normally also returns `n-1` records because the first record lacks a preceding value/time pair to compute a rate.

If the pipeline may have altered ordering, sort before computing:

```flux
data
    |> sort(columns: ["_time"])
    |> derivative(unit: 1s)
```

`difference()` also requires records in chronological order for subtraction to be meaningful. Sorting has a cost, so add it only when needed; first inspect input ordering and group keys.

### 5.4. Gauges can have negative rates

For gauges, keep `nonNegative: false` to observe both increases and decreases:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> derivative(unit: 1m)
```

If the queue drops by 60 requests in 2 minutes, the result is -30 requests/minute. This signals the queue is draining, not bad data. If `nonNegative: true` is set, decreases become `null` and that signal disappears.

### 5.5. Irregular scrape intervals and missing samples

`derivative()` averages the change across the elapsed time between two consecutive non-null records. If the collector misses three scrapes and the next sample arrives 40 seconds later, the rate is divided by 40 seconds. It does not interpolate missing values and cannot know which exact second within that span events occurred.

When using rates for alerting, monitor scrape intervals, ingest latency, and missing samples. A low rate could indicate low system activity or collector data loss; cross-check collection health.

## 6. increase(): Normalizing Counters Across Resets and Wraps

### 6.1. Meaning

`increase()` returns the cumulative sum of non-negative differences between consecutive values. It is designed for counters that can reset or wrap.

Unlike `difference()`, `increase()` output remains cumulative over the query range. The first record is set to 0 as a baseline; subsequent records add non-negative increments.

Input example:

| Timestamp | Raw counter |
|---|---:|
| 00:00:00 | 4,302 |
| 00:00:10 | 4,844 |
| 00:00:20 | 5,091 |
| 00:00:30 | 13 |
| 00:00:40 | 215 |
| 00:00:50 | 762 |
| 00:01:00 | 1,108 |

At 00:00:30, the counter drops from 5,091 to 13 due to a process reset. The raw delta is -5,078, but the observed increase after the reset is 13. `increase()` normalizes the series to:

| Timestamp | Counter normalized with `increase()` |
|---|---:|
| 00:00:00 | 0 |
| 00:00:10 | 542 |
| 00:00:20 | 789 |
| 00:00:30 | 802 |
| 00:00:40 | 1,004 |
| 00:00:50 | 1,551 |
| 00:01:00 | 1,897 |

The total normalized increase observed after the initial baseline is 1,897 requests. The initial absolute value of 4,302 is not added to the total; the function measures the increase starting from the table's first sample in the input range.

### 6.2. Syntax

```flux
data
    |> increase()
```

The function accepts a `columns` parameter, defaulting to `["_value"]`. It returns the cumulative sum of non-negative differences. Unlike `difference()` and `derivative()`, `increase()` has no `unit` parameter because the output is a cumulative increase, not a rate.

### 6.3. How are resets handled?

When a new value is smaller than the previous value, `increase()` treats it as a reset/wrap and assumes the increase since the previous reading is at least the new non-negative value. For instance, 5,091 → 13 adds 13.

This is useful, though it cannot recover information lost between two scrapes. If a counter rose by 500 requests after the last scrape, then the process restarted and the collector read 13 after restart, there is no way to infer those 500 pre-reset requests from those two samples. The function can only use observed data.

For hardware counters that wrap at a known modulus, `increase()` does not automatically know the modulus or how many wraps occurred. If a device can wrap multiple times between scrapes, increase collection frequency or add logic based on known counter limits.

### 6.4. Why does the output start at 0?

The first sample in each table has no predecessor in the input, so no prior increment can be calculated. `increase()` sets the cumulative baseline at 0. Therefore:

- The output is not the absolute counter value.
- The output is the total increase computed since the first sample in the window.
- If an accurate delta is required at the start of the window, you must query at least one sample prior to the start boundary and handle boundaries appropriately.

Do not interpret the leading 0 as meaning the source counter was actually 0.

## 7. Choosing the Function Based on the Question

| Question | Function | Result | Notes |
|---|---|---|---|
| How much did the metric rise/fall between two samples? | `difference()` | Positive or negative delta | Drops first record by default |
| Want only non-negative deltas, ignoring decreases? | `difference(nonNegative: true)` | Negative deltas become `null` | Does not automatically recalculate post-reset |
| If counter drops, assume reset to 0? | `difference(nonNegative: true, initialZero: true)` | Per-interval delta; resets use current value | Not cumulative across the whole window |
| How fast is a gauge changing per second/minute? | `derivative()` | Rate (can be negative) | Default unit is `1s` |
| How much total did a counter increase across resets? | `increase()` | Cumulative non-negative increase | Table start baseline is 0 |
| How fast is a counter increasing per second across resets? | `increase() \|> derivative()` | Normalized rate | Needs a predecessor in range to avoid losing boundary delta |

A quick mnemonic:

- **difference = delta.**
- **derivative = delta / elapsed time.**
- **increase = cumulative sum of non-negative deltas, handling resets.**

## 8. Standard Pipeline for Processing Counters

### 8.1. Step 1 — Select the right counter and keep series separate

For example, measurement `http` with field `requests_total` and tags `host`, `service`:

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
```

Filter early to avoid applying counter functions to gauges or unrelated fields. Do not merge different hosts/services into the same table before computing.

### 8.2. Step 2 — Normalize resets with increase()

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
```

The output is the normalized total increase per series over the range. This forms the foundation for computing per-scrape deltas or rates.

### 8.3. Step 3A — Compute per-scrape delta

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> difference()
```

The output is the increment between consecutive scrapes, accounting for resets according to `increase()` assumptions. The first record is dropped because `difference()` has no predecessor in the normalized output.

### 8.4. Step 3B — Compute requests per second

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1s)
```

This is the standard pattern for computing the rate of a normalized counter. If two samples are 10 seconds apart and the counter rises by 542 requests, the rate is 54.2 requests/second. With varying scrape intervals, `derivative()` uses the actual elapsed time between timestamps.

### 8.5. Compute per minute

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1m)
```

The result is in requests/minute. Label units clearly on charts and alerts to avoid confusing requests/s with requests/min.

## 9. Query Windows and the First Sample: Avoiding Lost Boundary Deltas

A subtle bug occurs when a query starts exactly at the time a dashboard wants to display. Suppose a counter is scraped every 10 seconds, and the query uses `range(start: -5m)`. `increase()` sees only samples inside those five minutes. The first sample becomes the 0 baseline, so the increment from the sample right before the window to the first sample inside the window is not counted.

Example:

| Time | Counter | Role |
|---|---:|---|
| 09:59:50 | 10,000 | Sample before window |
| 10:00:00 | 10,120 | First sample in window |
| 10:00:10 | 10,170 | Next sample |

If the range starts at 10:00:00, `increase()` produces:

| Time | increase |
|---|---:|
| 10:00:00 | 0 |
| 10:00:10 | 50 |

The increase of 120 from 09:59:50 to 10:00:00 is missing from the output because sample 09:59:50 was not in the input. To compute the change at the boundary, query at least one sample before the start time, then display only the output within the target interval.

Example in a dashboard using time variables:

```flux
windowStart = v.timeRangeStart
lookbackStart = windowStart - 1m

from(bucket: "service_metrics")
    |> range(
        start: lookbackStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1s)
    |> filter(fn: (r) => r._time >= windowStart)
```

`1m` is just an example; choose a lookback long enough to include at least one sample before the window given the actual scrape interval, even with jitter or missed scrapes. Place the time filter after the calculation so the predecessor sample still participates in the delta. This avoids losing the leading rate, though it cannot reconstruct events occurring between two scrapes.

## 10. Group Keys, Sorting, and Data Quality

### 10.1. Do not compute across different hosts

If two hosts have independent counters, keep them in separate tables or group by identifying columns:

```flux
data
    |> group(columns: ["host", "service", "_measurement", "_field"])
    |> sort(columns: ["_time"])
    |> increase()
```

This illustrates a case where an earlier pipeline step altered the group key. If the default InfluxDB group key already isolates series properly, no regrouping is needed. Do not call `group(columns: [])` before `increase`/`difference`/`derivative` when the goal is per-host or per-device calculation.

### 10.2. Chronological order must be right

`difference()` and `derivative()` compare consecutive records; if the order is reversed, results will be wrong. `derivative()` assumes records are sorted by the time column. After any step that alters grouping or sorting, use `sort(columns: ["_time"])` when needed.

### 10.3. Missing samples and resets between scrapes

If the collector stops running, an interval may have no samples. When samples resume:

- `difference()` computes the difference between the two nearest non-null values in the table.
- `derivative()` divides the difference by the actual time span between the two timestamps.
- `increase()` sums observed non-negative increases; it cannot determine the exact number of resets or lost increments between two samples.

Therefore, the rate may represent an average over an unusually long span. Monitor scrape health and timestamp gaps alongside counter rates.

### 10.4. Fields must have compatible numeric types

All three functions operate on `_value` by default. Filter to the proper field before applying them. If a field is string or boolean, subtraction or rate has no meaning and may cause a type error. Do not select every field in a measurement and apply numeric functions indiscriminately.

## 11. Hands-On Exercise: Handling an HTTP Counter with Restarts

### 11.1. Sample data

Suppose bucket `service_metrics` has measurement `http`, tags `host=api-01`, `service=checkout`, and integer field `requests_total`:

```text
http,host=api-01,service=checkout requests_total=4302i 1760000000000000000
http,host=api-01,service=checkout requests_total=4844i 1760000010000000000
http,host=api-01,service=checkout requests_total=5091i 1760000020000000000
http,host=api-01,service=checkout requests_total=13i   1760000030000000000
http,host=api-01,service=checkout requests_total=215i  1760000040000000000
http,host=api-01,service=checkout requests_total=762i  1760000050000000000
http,host=api-01,service=checkout requests_total=1108i 1760000060000000000
```

Timestamps are 10 seconds apart. The fourth sample reflects a process restart where the counter resumed from 13.

### 11.2. Normalize query

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
```

The time range must cover the actual timestamps in the bucket; if sample timestamps fall outside the range, the query returns empty even if the Flux syntax is valid.

### 11.3. Per-10-second delta query

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
    |> difference()
```

Delta results: 542, 247, 13, 202, 547, 346. All values are non-negative; the counter drop caused by the restart is handled as an increment of 13 since the reset.

### 11.4. Requests-per-second query

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
    |> derivative(unit: 1s)
```

Because samples are 10 seconds apart, the rates are:

| Interval | Normalized delta | Rate |
|---|---:|---:|
| 00:00:00 → 00:00:10 | 542 | 54.2 requests/s |
| 00:00:10 → 00:00:20 | 247 | 24.7 requests/s |
| 00:00:20 → 00:00:30 | 13 | 1.3 requests/s |
| 00:00:30 → 00:00:40 | 202 | 20.2 requests/s |
| 00:00:40 → 00:00:50 | 547 | 54.7 requests/s |
| 00:00:50 → 00:01:00 | 346 | 34.6 requests/s |

The first sample has no rate because there is no prior sample in the input. This is expected behavior, not a query bug.

### 11.5. Comparison with raw counter

If you run:

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> derivative(unit: 1s)
```

without normalizing resets, a restart creates a massive negative rate. Do not alert on this negative rate as a traffic drop; it is an artifact of the counter reset, not the actual request rate.

## 12. Hands-On Exercise: Gauge Queue Depth Rising and Falling

Suppose a service's queue depth is recorded every minute:

| Timestamp | `queue_depth` |
|---|---:|
| 10:00 | 10 |
| 10:01 | 22 |
| 10:02 | 18 |
| 10:03 | 30 |

Compute differences:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> difference()
```

Results: +12, -4, +12. The value -4 indicates the queue shrank.

Compute rate per minute:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> derivative(unit: 1m)
```

Results: +12, -4, +12 items/minute if samples are exactly one minute apart. Do not use `increase()` for `queue_depth`, as it accumulates increases and discards decreases, distorting the question "is the queue currently growing or shrinking?".

## 13. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| First difference does not appear | `difference()` drops the first record of each table by default | Use `keepFirst: true` to keep a `null` row; ensure a predecessor exists if a delta is needed |
| Huge negative delta | Counter reset while using raw `difference`/`derivative` | Normalize with `increase()` first |
| `difference(nonNegative: true)` returns `null` at reset | Negative delta is discarded as configured | Use `initialZero: true` if assuming reset to 0 is acceptable, or use `increase()` |
| Negative counter rate | `derivative` ran on an unnormalized counter | Run `increase()` before `derivative()` |
| Wrong rate unit | Wrong `unit` or timestamp interval | Explicitly set `unit: 1s`/`1m` and check scrape interval |
| `increase()` starts at 0 despite large raw counter | First sample in table is the baseline | Do not treat the output as an absolute counter value |
| Missing total increase at start of time range | No predecessor sample within range | Extend range to fetch a prior sample, then filter output |
| One host's counter affects another host | Group key merged multiple series | Keep identifying tags or group separately by host/service |
| `derivative` spikes after scrape outage | Delta divided over an unusually long interval | Monitor sample gaps; do not treat the rate as instantaneous |
| `increase()` lower than reality after multiple resets | Increments between scrapes cannot be recovered | Increase scrape frequency; monitor resets and wrap limits |
| Function raises a data type error | Applied to a non-numeric field | Filter to the proper numeric `_field` before computing |
| Output timestamps are out of order | Upstream transform changed record order | Sort by `_time` within each table before computing |

## 14. Selecting Parameters and Flux Versions

These functions belong to the Flux standard library and were introduced in different versions:

| Function | Minimum Flux Version per Docs | Notes |
|---|---|---|
| `derivative()` | 0.7.0+ | Rate over time; defaults to `1s` |
| `difference()` | 0.7.1+ | Delta between adjacent records |
| `increase()` | 0.71.0+ | Cumulative non-negative difference, handling resets/wraps |

The bundled Flux version varies across InfluxDB OSS 2.x releases. Check the Flux/InfluxDB version matrix for your deployment if a function or parameter is unrecognized. Do not infer Flux version solely from query syntax or Telegraf version.

This lesson covers Flux on InfluxDB 2.x. Do not assume Flux functions share the same API in InfluxDB 3 Core or SQL/InfluxQL. For InfluxDB 3, use the languages and APIs supported by that product; this lesson does not replace SQL-based counter calculations.

## 15. Exercises and Solutions

### Exercise 1 — Choosing a function for RAM used

The field `memory_used_bytes` changes 4 GiB → 5 GiB → 4.5 GiB. You need to know how much RAM rises/falls per minute.

**Answer:** use `difference()` for deltas or `derivative(unit: 1m)` for rate. Keep negative values because RAM decreasing is a valid change. Do not use `increase()`.

### Exercise 2 — Counter reset

Counter `requests_total` has values 100, 130, 170, 5, 25. Calculate the increment in each interval after the reset.

**Answer:** the increments are 30, 40, 5, 20. You can use `difference(nonNegative: true, initialZero: true)` to assume a reset to 0, or `increase()` followed by `difference()` to get normalized deltas.

### Exercise 3 — Computing rate per second

A counter increases from 1,000 to 1,900 over 30 seconds without resets.

**Answer:** average rate is \((1900-1000)/30 = 30\) units/second. In Flux, use `derivative(unit: 1s)` on the normalized series if the counter can reset.

### Exercise 4 — Why does increase() start at 0?

A table's first counter value is 50,000, then increases to 50,020.

**Answer:** `increase()` sets the first sample as a 0 baseline and outputs 20 for the next sample. The function measures the increase from the first sample in the input range rather than returning the absolute counter value 50,000.

### Exercise 5 — Why is a sample before the window needed?

You want to calculate the request rate starting at 10:00, and the query range also starts at exactly 10:00. The closest prior sample is at 09:59:50.

**Answer:** extend the range to fetch the 09:59:50 sample, run `increase()`/`derivative()`, and then filter output from 10:00 onward. Without a predecessor, the leading window rate cannot be calculated from a single sample.

### Self-check questions

1. **What does `difference()` return?** The difference between the current value and the preceding value in the same table.
2. **Does `difference()` keep the first record by default?** No; the default output has \(n-1\) records.
3. **What does `keepFirst: true` do?** Keeps the first record with a `null` difference value.
4. **How does `nonNegative: true` handle negative deltas?** Returns `null` for negative differences.
5. **What does `initialZero: true` do?** When combined with `nonNegative`, uses 0 as the baseline if the new value is smaller than the prior value.
6. **How does `derivative()` differ from `difference()`?** It divides the delta by elapsed time and normalizes to `unit`.
7. **What is the default `unit` of `derivative()`?** 1 second.
8. **What ordering does `derivative()` assume?** Ascending timestamp order within the table.
9. **Does `increase()` return a total or a rate?** The cumulative total of normalized non-negative deltas.
10. **Why is `increase()` suitable for counters?** It handles decreases caused by resets/wraps under the assumption of resetting to 0.
11. **Can `increase()` recover increments occurring between two scrapes during a process restart?** No; unobserved data cannot be inferred.
12. **Should `increase()` be used for temperature or queue depth?** No; those are gauges that can legitimately decrease.
13. **Why must the group key be preserved by host/device?** To avoid computing differences across independent counters.
14. **Why is a sample before the time range needed?** Difference functions require a predecessor; without it, the leading window delta is lost.
15. **What is the standard pipeline for requests/s across resets?** Filter counter → `increase()` → `derivative(unit: 1s)`.

## 16. Official References

- [Flux — difference() function](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/).
- [Flux — derivative() function](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/).
- [Flux — increase() function](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/).
- [InfluxDB OSS 2.x — Calculate the increase](https://docs.influxdata.com/influxdb/v2/query-data/flux/increase/).
- [Flux — Work with Prometheus counters](https://docs.influxdata.com/flux/v0/prometheus/metric-types/counter/).
- [Flux — Flux versions in InfluxDB](https://docs.influxdata.com/influxdb/v2/reference/flux/versions/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).

**Key Takeaway:** `difference()` returns deltas; `derivative()` returns deltas over time; `increase()` accumulates non-negative deltas to normalize counters across resets. Gauges must preserve decreases; counters must handle resets before computing rates. Always filter to the right field, keep series separated, ensure timestamp ordering, and fetch a predecessor sample when the query window starts mid-stream.