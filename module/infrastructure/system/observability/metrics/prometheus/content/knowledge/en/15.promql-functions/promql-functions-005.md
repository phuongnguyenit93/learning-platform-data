# delta, idelta, and deriv for data with gauge semantics

## Lesson Objectives

A Gauge in Prometheus describes a quantity **that can go up or down**: CPU temperature, free disk space, available memory, open connections, pending jobs, or queue depth. When viewing graphs of such metrics, operators typically ask three different questions:

1. **"Over a time interval, how much did the value change?"** → `delta()`.
2. **"Between the two most recent measurements, how much did the value change?"** → `idelta()`.
3. **"What is the average per-second rate of trend change across multiple measurements?"** → `deriv()`.

These three functions appear similar because all analyze changes in a time series, yet they **do not return the same units**, **do not use the same number of samples**, and **are not interchangeable**. Picking the wrong one easily leads to unreliable disk-exhaustion or temperature-trend alerts.

This lesson belongs to the **PromQL Functions** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module, continuing from scraping, discovery/relabeling, metric types, PromQL querying, recording/alerting rules, TSDB storage, Grafana, query cost, and cardinality.

After this lesson, you will be able to:

- Understand the `range-vector` input, `instant-vector` output, and evaluation timestamps of all three functions.
- Distinguish **extrapolated start-to-end difference**, **last-two-sample difference**, and **linear regression slope**.
- Compute and verify the sign and **units** of results on real-world Gauges.
- Explain the impact of scrape interval, missing samples, overly short windows, query `step`, noise, step jumps, and staleness.
- Avoid using `delta`/`idelta`/`deriv` as substitutes for Counter `rate`/`increase`.
- Design practical alerts and hands-on checks for CPU temperature, free disk, memory, and queue depth.

## 1. How do Gauge semantics differ from Counter semantics?

### 1.1. Gauge: state value at each point in time

A Gauge represents the **current level** of a phenomenon. Example:

```text
# HELP node_memory_MemAvailable_bytes Memory information field MemAvailable_bytes.
# TYPE node_memory_MemAvailable_bytes gauge
node_memory_MemAvailable_bytes 8589934592

# HELP example_queue_depth Number of jobs currently waiting.
# TYPE example_queue_depth gauge
example_queue_depth{queue="orders"} 37
```

This is illustrative data, not live host output. A Gauge can go up, go down, or stay flat:

| Timestamp | `example_queue_depth` | Interpretation |
|---|---:|---|
| 12:00 | 10 | 10 jobs waiting |
| 12:01 | 18 | Queue grew |
| 12:02 | 12 | Workers processed some backlog |
| 12:03 | 25 | Queue grew again |
| 12:04 | 20 | Queue shrank |

Drops from 18 to 12 or 25 to 20 are **not Counter resets**. They are normal state fluctuations.

### 1.2. Counter: cumulative growth, resets on restart

A Counter such as `http_requests_total` typically climbs over time and can reset to 0 when the application restarts:

```text
12:00   100
12:01   120
12:02   135
12:03     3   # After restart/reset
12:04    17
```

Taking a plain difference yields a large negative number even though requests **increased**. Therefore:

```promql
# Counter: intended purpose, handles resets.
rate(http_requests_total[5m])
increase(http_requests_total[5m])

# Do not use for calculating request rate/volume from Counters.
delta(http_requests_total[5m])
idelta(http_requests_total[5m])
deriv(http_requests_total[5m])
```

Syntactically, PromQL accepts those Gauge calls on float samples; however, **the business semantics are wrong**. Prometheus does not automatically fix a Counter/Gauge mismatch on float time series based on function name.

### 1.3. Choosing a function by question

| Question | Data type | Suggested function | Result |
|---|---|---|---|
| How much did temperature change in 30 minutes? | Gauge | `delta(temp_celsius[30m])` | °C |
| How much did the last two temperature readings differ? | Gauge | `idelta(temp_celsius[2m])` | °C |
| At what trend rate in °C/second is temperature rising? | Gauge | `deriv(temp_celsius[30m])` | °C/s |
| By how many bytes did available memory change in 1 hour? | Gauge | `delta(node_memory_MemAvailable_bytes[1h])` | bytes |
| Average requests/second over 5 minutes? | Counter | `rate(http_requests_total[5m])` | requests/s |
| Request increase in 5 minutes, handling resets? | Counter | `increase(http_requests_total[5m])` | requests (extrapolated) |

`delta`, `idelta`, and `deriv` do not replace statistical functions like `avg_over_time`, `min_over_time`, and `max_over_time`. If you need the peak reached, **do not** infer it from sample differences.

## 2. General syntax and PromQL data types

All three functions take a **range vector**:

```promql
delta(metric_gauge{job="node-exporter"}[30m])
idelta(metric_gauge{job="node-exporter"}[2m])
deriv(metric_gauge{job="node-exporter"}[1h])
```

`metric[30m]` tells PromQL to retrieve **raw samples for each time series** in the 30-minute window preceding the evaluation timestamp. A standalone instant vector like `metric` is **not** a valid input type for any of the three functions:

```promql
# TYPE ERROR: metric is an instant vector, not a range vector.
delta(node_memory_MemAvailable_bytes)

# CORRECT: range vector.
delta(node_memory_MemAvailable_bytes[30m])
```

The output is an **instant vector**: at a given evaluation timestamp, each input series can contribute **one change/trend value** (or no element if valid samples are insufficient).

### 2.1. Time windows and the latest sample

At evaluation timestamp `t`, the selector `metric[5m]` normally evaluates samples within:

```text
(t - 5 minutes, t]
```

The left boundary is **open** and the right boundary is **closed**. A sample at exact `t−5m` is excluded, while a sample at exact `t` is included.

**Key distinction:** `[5m]` is the historical span of data used by the function. It is **not** the `step` of an HTTP `query_range`. A chart can evaluate `delta(metric[5m])` **every 1 minute**, meaning consecutive 5-minute windows overlap heavily.

### 2.2. Real scrapes need not align with window ticks

If Prometheus scrapes every 15 seconds with jitter or timeouts, raw samples may land at:

```text
12:00:08, 12:00:23, 12:00:38, 12:01:09, ...
```

Never assume `[1m]` always contains exactly four samples. Raw sample count depends on actual scrape timing, exporter issues, ingestion timing, retention, and staleness.

## 3. `delta()`: extrapolated start-to-end difference in a window

### 3.1. Meaning

`delta(v range-vector)` estimates the **change in Gauge value across the entire window**. For float samples, Prometheus uses the **first and last values** in the range vector, then **extrapolates** the difference to cover the full duration of the selector.

```promql
delta(node_memory_MemAvailable_bytes{job="node-exporter"}[1h])
```

Read as: "Over the one hour up to the query timestamp, roughly how many bytes did available memory change?".

- **Positive** result: state at the end is higher than at the start (after extrapolation).
- **Negative** result: state at the end is lower than at the start.
- **Zero or near-zero** result: start and end levels are similar; **does not** prove there were no large swings inside the window.

If the metric unit is bytes, `delta` returns **bytes**. If the metric unit is °C, the result remains **°C**, **not °C/second**.

### 3.2. What does extrapolation mean?

Consider a Gauge with raw samples inside `(11:55,12:00]`:

| Sample timestamp | Value |
|---|---:|
| 11:55:30 | 10 |
| 11:57:00 | 13 |
| 11:58:30 | 16 |
| 12:00:00 | 19 |

The **raw start-to-end difference** is:

```text
19 - 10 = +9 units
```

However, the first raw sample appears **30 seconds after** the left window boundary. `delta()` applies rules to extrapolate toward the selector boundaries, so the result **may be closer to +10**, rather than simply `+9`. The exact value is determined by Prometheus's algorithm and sample timestamps.

Extrapolation explains why `delta()` **can return decimal numbers** even when all raw samples are integers. This is not a rounding bug or data loss.

> **Do not define `delta()` as a fixed subtraction "last sample − first sample" ignoring extrapolation.** Subtraction captures the core change, while the function returns a value adjusted to the window duration.

### 3.3. Examples of rising and falling Gauges

CPU temperature rising:

```promql
delta(cpu_temperature_celsius{instance="host-a:9100"}[30m])
```

A result of `2.4` means temperature rose by an **estimated ~2.4°C over 30 minutes**. It does not mean the current temperature is 2.4°C.

Available space decreasing:

```promql
delta(node_filesystem_avail_bytes{
  job="node-exporter",
  mountpoint="/var"
}[1h])
```

A result of `-2147483648` (if observed) represents an estimated drop of **2 GiB**. This is not automatically an error: available memory/disk can drop during normal workloads; compare against thresholds and context.

Converting to GiB for a dashboard:

```promql
delta(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[1h]) / 1024^3
```

**Note:** `node_filesystem_avail_bytes` is a filesystem-scoped Gauge. If a host has multiple `device`, `fstype`, or duplicate mount entries, inspect the label set and filter to the intended series; never blindly sum series pointing to the same volume.

### 3.4. When can `delta()` be misleading?

Suppose queue depth over 5 minutes is:

```text
10 → 50 → 120 → 40 → 10
```

Start and end are both 10, so `delta()` can be near **0**, even though the queue hit **120** and experienced overload. If you need the peak level, use:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
```

If you need the widest swing amplitude, consider:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
-
min_over_time(example_queue_depth{queue="orders"}[5m])
```

This extremum range measures **amplitude inside the window**, different from start-to-end change. Also do not infer total throughput through the queue from Gauge depth; measure throughput with a dedicated Counter.

## 4. `idelta()`: instantaneous difference between the **last two raw samples**

### 4.1. Meaning

`idelta(v range-vector)` returns **last value − immediately preceding value** in the window, **without extrapolating** to the full `[5m]` duration. Older samples in the window are **not directly used** to compute the difference.

```promql
idelta(cpu_temperature_celsius{instance="host-a:9100"}[2m])
```

Read as: "Between the two most recent temperature samples inside the past 2 minutes, how many °C did temperature change?".

### 4.2. Exact manual calculation example

Suppose at evaluation timestamp 12:00:00, `example_queue_depth` samples are:

| Sample timestamp | Value |
|---|---:|
| 11:56:00 | 10 |
| 11:58:00 | 25 |
| 11:59:00 | 22 |
| 12:00:00 | 27 |

With `idelta(example_queue_depth[5m])`:

```text
Last two samples: 22 at 11:59 and 27 at 12:00
idelta = 27 - 22 = +5 jobs
```

It does not take `27 - 10 = 17`, nor does it average prior changes.

This helps when operators want to catch the **latest fluctuation** or an unexpected state jump. However, results are very sensitive to noise in the final two samples.

### 4.3. `idelta` does not have a "per-second" unit

For temperature:

```promql
idelta(cpu_temperature_celsius[2m])
```

The result is in **°C**, not °C/s. For a bytes Gauge, the result is in bytes. If the last two raw samples are 15 seconds apart, a +5 difference means a different speed than the same +5 difference across 60 seconds.

Do not mechanically divide `idelta(metric[2m]) / 15` and call it a rate if actual scrape intervals can vary or scrapes are missed. When you need an **average per-second slope**, `deriv` over multiple raw samples is usually more suitable for reasonably linear Gauge trends; if a problem genuinely requires the speed between the last two samples, account carefully for the **actual time delta between the two sample timestamps**.

### 4.4. Why does the window still matter if only two samples are read?

`idelta()` inspects only the last two raw samples **within the requested window**. If only one sample lands in `[1m]`, it lacks two values to subtract and may **return no series**. Widening to `[5m]` can capture two raw samples, though those samples may be far apart if scrape gaps occurred.

```promql
# When scrape interval ~15s and data is fairly complete
idelta(node_load1{job="node-exporter"}[2m])
```

Choose a range large enough to capture at least two samples under normal scrapes, without assuming "wide range → reflects real-time instant change" if the metric stopped updating: verify freshness and scrape health alongside it.

### 4.5. Pitfall with noisy final samples

A temperature sensor reports three consecutive readings:

```text
40.0 → 40.1 → 45.0
```

`idelta()` returns **+4.9°C**. That may be a real spike or a faulty reading. `deriv()` over 30 minutes evaluates the trend across **more samples**, though it is not an outlier filter; inspect raw samples, operational thresholds, and instrumentation quality.

## 5. `deriv()`: per-second linear regression slope

### 5.1. Core difference

`deriv(v range-vector)` estimates the **per-second time derivative** of Gauge **float samples** in a range vector using **simple linear regression** (least squares).

```promql
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])
```

The result is in **bytes/second**. If negative, available disk space trends downward; if positive, it trends upward. A slope near 0 means the **overall linear trend** is roughly flat, not that every sample stayed identical.

Unit comparison:

| Function | What is computed | Unit for `node_filesystem_avail_bytes` | Meaning of negative value |
|---|---|---|---|
| `delta(...[1h])` | Extrapolated start-to-end difference over the hour | bytes | Final available space lower than start |
| `idelta(...[1h])` | Difference of **last two raw samples** in the hour | bytes | Latest measurement smaller than previous |
| `deriv(...[1h])` | Regression slope across multiple points in the hour | bytes/second | Downward trend in available space |

### 5.2. Regression example with linear data

Suppose a Gauge `example_queue_depth` has:

| Timestamp | Seconds since 12:00 | Value |
|---|---:|---:|
| 12:00 | 0 | 10 |
| 12:01 | 60 | 12 |
| 12:02 | 120 | 14 |
| 12:03 | 180 | 16 |

The points lie exactly on the line `value = 10 + (2/60) × seconds`. Therefore:

```text
deriv(...) = +2/60 = +0.033333... jobs/second
```

To read it per **minute** on a dashboard:

```promql
deriv(example_queue_depth{queue="orders"}[5m]) * 60
```

With ideal data like this and a window containing only those four points, the result is roughly **+2 jobs/minute**. This is solely the **slope of queue depth**, not job processing throughput per minute. To measure arriving/processed job counts, use Counters `jobs_enqueued_total` / `jobs_processed_total`.

### 5.3. How regression uses **all** valid samples

Given pairs of timestamps `t_i` and Gauge values `y_i`, the ideal linear regression slope is:

```text
slope = Σ[(t_i - mean(t)) × (y_i - mean(y))]
        ------------------------------------
               Σ[(t_i - mean(t))²]
```

Prometheus uses the actual timestamps of raw samples, so off-grid scrapes still account for exact spacing between points. The slope carries units of **metric unit / second**, regardless of any outer `step`.

Key properties:

- Uses **all float samples** in the window, not just the two endpoints.
- Captures roughly linear trends when data contains noise.
- Smooths out brief oscillations, though **not immune to outliers** or abrupt structural shifts.
- **Does not handle Counter resets like `rate()`**; therefore use only with Gauges.
- Requires at least **two valid float samples** to estimate a slope.

### 5.4. Example of a non-linear sequence

```text
Queue depth: 10 → 60 → 10 → 70 → 10
```

Start-to-end change is near 0, so `delta()` can be near 0. The final two points differ by `10−70 = −60`, so `idelta()` can be strongly negative. Linear regression over the whole window can yield a slope near 0 if swings are balanced, even though queue depth repeatedly spiked high.

Hence, when monitoring **dangerous peaks**, use:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
```

Do not use `deriv()` in place of a current-overload alert when the intent is catching queue depth threshold breaches.

### 5.5. Comparing `deriv` and `predict_linear`

`deriv()` returns the **slope** (units/second). `predict_linear(gauge[window], seconds_ahead)` uses linear regression to **forecast a future value** from the trend rather than returning the slope:

```promql
# Disk space decline trend (bytes/second).
deriv(node_filesystem_avail_bytes{mountpoint="/var"}[6h])

# Predicted available space 4 hours ahead.
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/var"}[6h],
  4 * 3600
)
```

Do not interpret `deriv(...) < 0` as "the disk will definitely fill up in an hour". Predicting exhaustion requires **current available space**, slope, bounds, and assuming the trend holds; linear forecasts are unreliable with scheduled batch workloads, step jumps in usage, or sudden file cleanups.

## 6. Comparison table of the three functions

| Criterion | `delta(range)` | `idelta(range)` | `deriv(range)` |
|---|---|---|---|
| Intended data | Gauge | Gauge | Gauge |
| Question | Change over the **full interval**? | Change **between last two samples**? | **Trend rate** of change? |
| Primary samples used (float) | First and last samples | Last two samples | All float samples |
| Method | Difference with **extrapolation to full window** | Direct subtraction, **no full-window extrapolation** | Linear regression |
| Output unit | Same as Gauge | Same as Gauge | Gauge unit **per second** |
| Minimum | Two suitable samples | Two suitable samples | Two float samples |
| Sensitive to last two samples | Yes (last sample affects result) | Very high | Usually less with many points, still sensitive to noise/outliers |
| Ignores mid-window swings | Yes, for the core start-to-end delta | Yes, uses last two samples | No, regression uses all points |
| Handles Counter resets | **No** | **No** | **No** |
| Negative value | End level dropped | Latest sample smaller than prior | Downward trend over time |

Do not rank the three functions by generic "accuracy". **Each answers a different question**. For instance, `idelta()` excels at catching an immediate state step, whereas `deriv()` suits describing multi-point trends. When all you need is the Gauge's current value, **you need none of the three**:

```promql
node_filesystem_avail_bytes{mountpoint="/var"}
```

## 7. Operational examples: memory, disk, temperature, and queues

### 7.1. Available memory change over 30 minutes

```promql
delta(node_memory_MemAvailable_bytes{
  job="node-exporter",instance="host-a:9100"
}[30m]) / 1024^3
```

The output unit is **GiB**, not GiB/second. A value of `-1.5` means available memory dropped by an estimated 1.5 GiB compared to the start of the window. This may stem from page cache, workload shifts, or other factors, and **is insufficient to diagnose a memory leak**.

To understand **current** usage or memory pressure, inspect relevant companion metrics and application behavior.

### 7.2. At what rate is free disk shrinking?

```promql
# Bytes/second
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])

# GiB/hour
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h]) * 3600 / 1024^3
```

A result of `-0.7 GiB/hour` means within the **six-hour window**, linear regression suggests free space declined by roughly 0.7 GiB per hour. This is **a trend**, not a guarantee the next hour will drop by exactly 0.7 GiB.

Never substitute `rate(node_filesystem_avail_bytes[6h])`: this metric is a Gauge, not a Counter, and `rate` can treat decreases as resets.

### 7.3. Did the queue just jump up or down?

```promql
idelta(example_queue_depth{queue="orders"}[2m])
```

If +12, the last two samples differed by 12 jobs; it does **not** mean "12 jobs/second", nor does it tell you total jobs arriving at the queue. When you need total enqueued jobs in 5 minutes:

```promql
increase(example_jobs_enqueued_total{queue="orders"}[5m])
```

**Gauge depth** and **Counter enqueued_total** describe two distinct phenomena.

### 7.4. Is temperature trending up?

```promql
deriv(cpu_temperature_celsius{job="sensors"}[20m]) * 60
```

Result unit is **°C/minute**. To alert on overheating risk, do not inspect slope alone: temperature might **already be dangerously high and steady**, making `deriv≈0`. Combine **current temperature** and **slope**, or maintain a separate absolute temperature threshold alert.

### 7.5. Do not work around fake Counters with Gauge functions

If an exporter exposes `failed_jobs_total` yet resets it to 0 every minute outside Counter lifecycle semantics, the metric name and semantics are inconsistent. Do not blindly "patch" it with `delta()`. Fix instrumentation/metric definition at the source. PromQL cannot substitute for properly classifying the underlying measurement.

## 8. Evaluation windows, `step`, and valid sample counts

### 8.1. All three functions re-evaluate at every query timestamp

An API range query:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=deriv(node_filesystem_avail_bytes{mountpoint="/var"}[1h])' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T13:00:00Z' \
  --data-urlencode 'step=5m'
```

asks Prometheus to **re-evaluate** `deriv(...[1h])` at 12:00, 12:05, 12:10, ..., 13:00. At each timestamp `t`, the expression reads raw samples from `(t-1h, t]`; consecutive windows **overlap by 55 minutes**.

Setting `step=5m` does **not** make Prometheus scrape every 5 minutes. With `scrape_interval=15s` and healthy scrapes, each 1-hour window holds hundreds of raw samples. The result is a **slope evaluated every 5 minutes**, not "a slope between two scrapes 5 minutes apart".

### 8.2. When a window holds fewer than two samples

| Data in window | `delta` | `idelta` | `deriv` |
|---|---|---|---|
| No samples | Returns nothing for that series | Returns nothing | Returns nothing |
| One float sample | Fewer than two points | Fewer than two points | Fewer than two points |
| Two float samples | Can return extrapolated change | Difference of the two samples | Slope between the two points |
| Many float samples | Uses first/last and extrapolates | Last two samples only | Regression over all samples |

**No result** is not the same as **0**. To detect targets missing data, inspect `up`, metric presence, discovery status, and sample spans separately.

A window shorter than or near the scrape interval may hold only one sample. Example:

```promql
# Likely returns empty vector when scraped every 60 seconds.
deriv(node_memory_MemAvailable_bytes[30s])
```

With a 60-second scrape, `[30s]` routinely fails to capture two points. Choose a longer window (such as `[5m]` or `[15m]` depending on the use case) and verify scrape success rate.

### 8.3. Missing samples and their impact on conclusions

Suppose scrapes normally run every 15 seconds, but an exporter disconnects for five minutes. Upon recovery, `idelta(gauge[10m])` can pick two final samples **over five minutes apart** because both still sit inside the window. The result is the difference between **the last two measurements**, not the change over the last 15 seconds.

`deriv(gauge[10m])` can also fit over very few samples and yield an unreliable slope. `delta(gauge[10m])` can extrapolate toward boundaries when points sit far from window edges.

Therefore:

1. Check `up{job="..."}` and scrape errors; `up=1` only tells you the last scrape succeeded, not that historical windows are complete.
2. Observe **raw sample count** with `count_over_time(gauge[window])`.
3. If data stopped due to staleness or target removal, distinguish "series absent" from "Gauge steady".
4. For critical alerts, consider requiring minimum raw sample counts and sustained observation periods.

Example:

```promql
count_over_time(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])
```

`count_over_time` counts raw samples in the window, **not** how many times Prometheus evaluated `deriv` across `step`s. If 6 hours hold very few samples despite a 15-second scrape config, investigate collection health.

### 8.4. Label changes create distinct series

A recreated Pod, changed IP address, or relabeling generating a new `instance` makes Prometheus store data under a **new label set**. `delta`, `idelta`, and `deriv` operate **per individual series** and do not stitch two Pods together just because they share an app name.

For instance, `deriv(node_filesystem_avail_bytes[6h])` on a persistent Node Exporter versus two alternating containers means completely different things. If you need a logical application-wide trend across replicas, design **Gauge aggregation** and replica-churn handling carefully; never casually `sum` before/after these functions assuming equivalence.

## 9. Histogram semantics and newer sample types

Most common Gauge examples such as temperature, free bytes, and available memory are **float samples**. However, modern Prometheus can store **native histogram samples**, including histograms with **gauge** semantics.

Function support differs:

| Function | Float Gauges | Gauge native histograms | Mixed float/hist samples |
|---|---|---|---|
| `delta` | Yes, extrapolated difference | Yes, applies difference to histogram components | A range mixing both types is typically **dropped from output**, with warning. |
| `idelta` | Yes, difference of last two samples | Yes, difference of last two histogram samples | If **last two samples** differ in type, series is typically dropped, with warning. |
| `deriv` | Yes, regression on float samples | **Does not** compute slope directly for histogram-only series | On mixed ranges, only float samples are used with potential info annotation; histogram-only omitted. |

This is an **advanced detail** for Prometheus environments with native histograms and does not change the core principle: choose functions based on **Gauge vs Counter semantics**. Where native histograms are supported, histogram metadata can indicate "counter histogram" or "gauge histogram", so mismatched operations can trigger warnings.

Do not run `delta` on a **Counter native histogram** simply because it has buckets; when components carry Counter semantics, use `rate`/`increase` appropriately. When debugging missing series, inspect **warnings/infos** in the API response, not only `data.result`.

## 10. Comparing with related functions

| Function | Intended for | Meaning | Key difference |
|---|---|---|---|
| `rate(counter[5m])` | Counter | Average per-second increase, handles resets | Unlike `deriv`, Counter resets are not treated as downward trends. |
| `irate(counter[5m])` | Counter | Increase rate from last two samples with reset handling | Differs from `idelta` in **per-second unit** and Counter semantics. |
| `increase(counter[5m])` | Counter | Total increase with reset handling and extrapolation in window | Differs from `delta` because Counter resets are handled. |
| `delta(gauge[5m])` | Gauge | Gauge change across the full window | Native unit, uses first/last with extrapolation. |
| `idelta(gauge[5m])` | Gauge | Difference of last two Gauge samples | Native unit, no extrapolation. |
| `deriv(gauge[5m])` | Float Gauge | Linear regression trend/second | Uses many points, per-second unit. |
| `max_over_time(gauge[5m])` | Gauge | Highest value measured in window | Does not measure change; catches peaks. |
| `min_over_time(gauge[5m])` | Gauge | Lowest value measured in window | Does not measure change. |
| `avg_over_time(gauge[5m])` | Gauge | Average of samples in window | Does not directly return slope or delta. |
| `changes(gauge[5m])` | Suitable float/hist | Count of value changes across consecutive samples | Does not report magnitude of change. |
| `predict_linear(gauge[6h], 3600)` | Float Gauge | Estimated value 1 hour ahead | Uses regression to **forecast level**, not return slope. |

**Note on `irate`:** the result from the last two Counter samples is calculated as a **per-second** rate with Counter reset logic; it is not a renamed `idelta`. Never write `irate(cpu_temp_celsius[5m])` for a temperature metric.

### 10.1. Counterexample with Counter resets

A Counter has three raw samples:

```text
t0:  200
t1:  240
t2:   15  # Reset after restart
```

`idelta(counter[5m])` on the last two samples returns **15−240 = −225** (count units). This can easily be misread as "negative requests". Meanwhile, `irate(counter[5m])` detects the Counter reset under its rules and estimates the increase rate from the newest samples using their actual time span.

`delta(counter[5m])` can likewise turn negative from start/end difference, and `deriv(counter[5m])` can yield a negative slope due to resets. Thus **never use these three Gauge functions** to calculate request growth.

## 11. Designing alerting rules from Gauge fluctuations

A good alert addresses a **business/operational problem** and considers **current level**, **rate/trend**, and **data quality**.

### 11.1. Alert on rapidly shrinking disk space

Example detecting a decline faster than **1 GiB/hour** over a six-hour window:

```promql
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h]) < -(1024^3 / 3600)
```

The right-hand side is in bytes/second (approx. `−298,262 bytes/s`). This condition only states the trend is **consuming space rapidly**, not that the volume is nearly full. A huge volume can shrink fast without immediate danger; a nearly full volume can shrink slowly and still be urgent.

Combine with an absolute level condition:

```promql
(
  node_filesystem_avail_bytes{
    job="node-exporter",mountpoint="/var"
  } < 5 * 1024^3
)
and on (job, instance, device, mountpoint, fstype)
(
  deriv(node_filesystem_avail_bytes{
    job="node-exporter",mountpoint="/var"
  }[6h]) < -(1024^3 / 3600)
)
```

`and on(...)` requires a matching series on the right sharing those labels. In real datasets, verify `node_filesystem_avail_bytes` labels and pick the exact filesystem key labels. Avoid overlapping mounts/container volumes and align alerts with real SLAs.

### 11.2. Alert on an unexpected sudden jump

Suppose a sensor reports CPU temperature jumping from 55°C to 67°C in one scrape:

```promql
idelta(cpu_temperature_celsius{job="sensors"}[2m]) > 10
```

This detects a jump over 10°C between the last two raw samples. **Do not** interpret it as "temperature rising >10°C per minute" unless the actual time between the two samples is exactly one minute.

Because `idelta` uses only **the last two samples**, its value can drop right back on the next sample. A `for: 5m` clause may fail to catch a brief step jump; consider no `for` or pair with event/log counters and absolute temperature thresholds. If sensors are noisy, filter noise and validate thresholds before production rollout.

### 11.3. Alert on available memory swings

```promql
delta(node_memory_MemAvailable_bytes{
  job="node-exporter"
}[30m]) < -2 * 1024^3
```

This rule asks "did available memory drop by an estimated >2 GiB over 30 minutes?", **not** "is available memory under 2 GiB?". To alert on low current memory, compare the Gauge directly:

```promql
node_memory_MemAvailable_bytes{job="node-exporter"} < 2 * 1024^3
```

In practice, total RAM, memory pressure, page cache, and application behavior affect threshold choice. Evaluate each expression against its own objective.

### 11.4. Example rules file with clear names and comments

```yaml
groups:
  - name: gauge-trends.rules
    interval: 1m
    rules:
      - alert: FilesystemFreeSpaceDecliningRapidly
        expr: |
          deriv(node_filesystem_avail_bytes{
            job="node-exporter",mountpoint="/var"
          }[6h]) < -(1024^3 / 3600)
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Available space declining rapidly on {{ $labels.instance }}"
          description: "Check current level, scheduled file cleanups, and raw samples before forecasting."

      - alert: GaugeSamplesMissing
        expr: |
          up{job="node-exporter"} == 1
          unless on(job, instance)
          count_over_time(node_memory_MemAvailable_bytes{
            job="node-exporter"
          }[10m]) >= 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Memory Gauge samples missing on {{ $labels.instance }}"
```

`GaugeSamplesMissing` illustrates using **successfully scraped Node Exporters as the expected target set** to catch missing or overly sparse Gauge samples. If an exporter intentionally omits that metric, **filter the expected target set**; otherwise false positives will fire.

Validate rules syntax:

```bash
promtool check rules /etc/prometheus/rules/gauge-trends.yml
```

These commands and examples are architectural templates: save the rules file, configure `rule_files`, reload Prometheus, and verify in a lab before applying to production. Not every machine has a separate `/var` mount; match label sets to your actual targets.

## 12. Common errors and diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| `delta()` returns non-integer despite integer raw samples | Function **extrapolates to full range** | Check first/last sample timestamps and window boundaries. |
| `idelta()` returns +5 while `delta()` returns +20 | `idelta` checks last two samples; `delta` checks window start/end | Inspect raw samples and separate the questions. |
| `deriv()` returns a tiny negative number | Unit is **per second**, not per hour | Multiply by `3600` for per-hour units. |
| `deriv()` returns no result | Fewer than two **float samples**, or histogram-only | Run `count_over_time`, check sample type. |
| `idelta()` returns empty on short range | Only 0–1 sample in window | Widen range appropriately, check scrape interval. |
| `idelta()` fluctuates wildly across Grafana points | Sensitive to last two samples and noise | Use `deriv`/`avg_over_time` for smoother trends. |
| `delta()` near 0 despite spikes | Start and end levels match closely | Check `max_over_time`/`min_over_time` and raw data. |
| `delta(counter[5m])` turns negative | Counter reset not handled | Use `increase`/`rate`. |
| `deriv(counter[5m])` shows strange slope | Regressing across Counter resets | Use `rate` for Counters. |
| Dashboard missing points at some steps | Stale series, sparse raw samples in range, or wrong selector | Compare evaluation timestamps and `up`. |
| Results change when graph `step` changes | Windows evaluated at different timestamps | Compare at identical timestamps and range. |
| Gauge stops updating yet trend looks steady | Stale/missing sample mistaken for steady value | Check `timestamp()`, `up`, target, and inventory. |
| Histograms omitted from `deriv` | `deriv` processes float samples only | Check API warnings/infos and sample types. |
| Alert triggers across too many targets | Missing `job`/`instance`/`mountpoint` filters or high cardinality | Inspect labels in TSDB and tighten selector. |

### 12.1. An effective debugging sequence

1. **Confirm the metric is a Gauge semantically**, not just by name and HELP/TYPE header.
2. Query the **raw metric** at the target timestamp: `metric{labels...}`.
3. Check **variation across raw samples** and sample count: `count_over_time(metric[window])`.
4. Run `delta`, `idelta`, and `deriv` over the same window and verify their **different units** before comparing.
5. On `NaN`, empty vector, or warnings, check for at least two samples, ±Inf values, mixed float/native histogram samples, scrape gaps, and staleness.
6. On graphs, inspect **start/end/step** and Grafana's actual window; `[1h]` does not mean one calculation per hour.
7. When authoring alerts, separate **current state**, **step jumps**, **trends**, and **missing data**.

## 13. Practice exercises with solutions

### 13.1. Exercise 1 — difference of last two samples

A Gauge has raw samples in order:

```text
t=12:00, value=10
t=12:01, value=18
t=12:02, value=12
t=12:03, value=21
```

Assume all samples fall within the window when evaluated at 12:03. What is `idelta(metric[5m])`?

**Answer:** `21−12 = +9` Gauge units. Do not compute `21−10=11`, as that is start-to-end difference rather than the last two samples.

### 13.2. Exercise 2 — direction of delta

Available disk space is 80 GiB at window start and 76 GiB at window end; samples lie close to boundaries. Predict the **sign** and **unit** of `delta(node_filesystem_avail_bytes[1h])`.

**Answer:** **negative** result, unit **bytes** (or GiB after dividing by `1024^3`). Exact estimated magnitude depends on extrapolation and need not be exactly 4 GiB if samples do not sit precisely on boundaries.

### 13.3. Exercise 3 — linear regression slope

Sample Gauge:

```text
t=0s    y=10
t=60s   y=12
t=120s  y=14
t=180s  y=16
```

Assume all samples belong to the range. What is `deriv(metric[4m])`?

**Answer:** `+2/60 ≈ +0.03333` units/second because the data lies on a straight line rising two units per minute. Multiply by `60` to display **+2 units/minute**.

### 13.4. Exercise 4 — delta vs idelta

In a window, raw samples are:

```text
10, 50, 20, 100, 11
```

**Task:** without computing exact extrapolation, explain what `delta` and `idelta` see, and which function catches the 100 peak.

**Answer:** `delta` compares start 10 and end 11, so overall change is small, near 0 or slightly positive after extrapolation. `idelta` = `11−100 = −89`, reflecting the latest drop. To catch the 100 peak, use `max_over_time(metric[window])`; `deriv` is not designed to catch single peaks.

### 13.5. Exercise 5 — Counter reset

Counter `http_requests_total` moves `100 → 120 → 3` due to a restart.

**Question:** should you use `delta()` or `deriv()` to compute requests/second?

**Answer:** no. Choose `rate(http_requests_total[5m])` because the Counter has resets and you need a per-second rate; to measure request growth over the interval, use `increase(http_requests_total[5m])`.

### 13.6. Exercise 6 — missing samples

A target scrapes every 60 seconds, yet you query `idelta(metric[20s])` at an arbitrary timestamp.

**Answer:** most of the time there are fewer than two raw samples inside a 20-second window, yielding no result. Widen the window appropriately for the scrape interval and inspect actual data. **Do not** turn an empty result into `0` before finding the cause.

### 13.7. Exercise 7 — units and conversions

`deriv(node_filesystem_avail_bytes[6h])` returns `−500000`. What does that mean in units? What is the value in GiB/hour?

**Answer:** `−500000 bytes/second`. Converted to GiB/hour:

```text
(-500000 bytes/s) × 3600 s/h ÷ 1024³ bytes/GiB
≈ -1.68 GiB/h
```

Meaning free space trends downward by roughly 1.68 GiB per hour over the selected window.

### 13.8. Exercise 8 — evaluation step and data range

A client calls `query_range step=1m` with:

```promql
deriv(node_memory_MemAvailable_bytes[30m])
```

**Answer:** Prometheus computes one slope value at **each timestamp spaced 1 minute apart**, using raw samples from the **30-minute window preceding that timestamp**. It does not subtract two samples 1 minute apart; that is not how `deriv` works.

### 13.9. Exercise 9 — alert condition

Host A has 100 GiB free disk declining at `−2 GiB/hour`; host B has 2 GiB left and is steady. If an alert uses only:

```promql
deriv(node_filesystem_avail_bytes[6h]) < -(1024^3/3600)
```

which host triggers?

**Answer:** host A may trigger because its decline rate exceeds 1 GiB/hour; host B may **not** trigger because slope≈0, despite critically low space. Combine trend alerts with **absolute capacity threshold alerts**.

### 13.10. Exercise 10 — matching the right function to the question

Match each question to the proper function:

| Question | Answer |
|---|---|
| How much did temperature rise in one hour? | `delta(cpu_temp_celsius[1h])` |
| By how many jobs did the last two queue measurements change? | `idelta(example_queue_depth[2m])` |
| At how many bytes per second is disk space trending down? | `deriv(node_filesystem_avail_bytes[6h])` |
| How much did total requests rise in 5 minutes with Counter resets? | `increase(http_requests_total[5m])` |
| Maximum queue value in 10 minutes? | `max_over_time(example_queue_depth[10m])` |
| Predicted free space in 4 hours under linear trend? | `predict_linear(node_filesystem_avail_bytes[6h],4*3600)` |

Metric names in the table are illustrative. Across Node Exporter and different exporters, verify real metric names and label sets in TSDB.

### 13.11. Lab in Prometheus and Grafana

1. Find a **real Gauge** such as `node_memory_MemAvailable_bytes` or `node_filesystem_avail_bytes`; inspect `instance`/`device`/`mountpoint` labels.
2. Select a single series and timestamp; run `metric`, `delta(metric[30m])`, `idelta(metric[30m])`, and `deriv(metric[30m])`.
3. Record the **units**, **signs**, and **raw sample counts** via `count_over_time(metric[30m])`.
4. Change the window from 30 minutes to 2 hours: note why `delta` changes, `idelta` may stay identical if the last two samples didn't change, and `deriv` reflects the longer trend.
5. Switch the dashboard to a range query with `step=1m` then `step=5m`: compare **timestamps** and avoid comparing values at different timestamps as the same observation.
6. In a test environment, simulate a steadily rising Gauge, a spiky Gauge, and a resetting Counter; verify each function behaves per data semantics.
7. Test missing data by stopping an exporter **in the lab** without disrupting real systems; observe `up` and empty-vector behavior.

**Completion criteria:** the learner can explain the **unit** and **data span** of each measurement, never confuses Counters with Gauges, handles sparse windows, and picks state/trend alerts aligned with operational goals.

## 14. Summary checklist

- `delta(gauge[window])`: **start-to-end Gauge change extrapolated to the full window**; output unit matches Gauge unit, not per-second.
- `idelta(gauge[window])`: **difference between the last two raw samples** in the window; no extrapolation, never blindly divided by sample spacing.
- `deriv(gauge[window])`: **linear regression slope per second** over multiple float samples; not start/end difference and not an outlier filter.
- All three need **at least two suitable samples**; an empty vector due to missing data does not mean 0.
- Use **Gauges** for all three; for **Counters** with resets, use `rate`/`irate`/`increase` depending on the question instead of estimating speed via `delta` or `deriv`.
- `[5m]` is the sample lookup window at each evaluation time; `step` in a range query is how often the expression is **re-evaluated** and does not alter scrape schedule.
- `delta≈0` or `deriv≈0` **does not** guarantee no spikes occurred; use `max_over_time`/`min_over_time` for extrema and separate alerts for current levels.
- For native histograms, `delta` and `idelta` have rules for **gauge histograms**; `deriv` handles float samples only. Check API warnings/infos when sample types are mixed.
- When building dashboards/alerts, verify **labels, units, raw sample counts, scrape cadence, staleness, cardinality, and business semantics** before acting on a trend number.

## References

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): official documentation for `delta()`, `idelta()`, `deriv()`, `rate()`, `increase()`, `predict_linear()`, and `*_over_time()`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range-vector selectors, evaluation time, lookback, sample types, and native histograms.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): units/arithmetic expressions, comparison operators, aggregations, and vector matching.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): Gauge vs Counter histogram samples, effects of mixed sample types on `delta`/`idelta`/`deriv`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `step`, timestamps, and response warnings/infos.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, annotations, and rule evaluation.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming Gauges/Counters, units, and controlling cardinality.
