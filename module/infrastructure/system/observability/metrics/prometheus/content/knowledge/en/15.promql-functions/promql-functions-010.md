# Clamping, rounding, and forecasting functions and when to apply them

## 1. Why clamp, round, and forecast in PromQL?

In the **PromQL Functions** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, operators often need to turn raw data into actionable signals: keeping a ratio inside a valid display range, rounding resource counts to allocate, or estimating when disk space will run out along a trend. Prometheus provides function groups designed for these tasks:

- **Clamping values**: `clamp(v, min, max)`, `clamp_min(v, min)`, and `clamp_max(v, max)`.
- **Rounding**: `ceil(v)`, `floor(v)`, and `round(v, to_nearest)`.
- **Linear trend forecasting**: `predict_linear(v[W], t)`; `deriv(v[W])` lets you inspect the modeled slope.
- **Smoothing trended data**: `double_exponential_smoothing(v[W], sf, tf)` in supported versions, currently an **experimental function** requiring a feature flag.

All of these functions run **after** metrics have passed through discovery, scraping, relabeling, and TSDB. They do not control exporters, do not alter series stored in TSDB, and do not turn a forecast into an event that already happened.

Memorable examples:

```promql
# Keep a ratio within [0, 1] for a validated display chart.
clamp(demo_cpu_ratio{job="demo-functions"}, 0, 1)
```

```promql
# Minimum integer resource count for a fractional capacity result.
ceil(demo_desired_replicas{job="demo-functions"})
```

```promql
# Forecast remaining bytes 1 hour ahead based on the past 30 minutes' trend.
predict_linear(demo_free_bytes{job="demo-functions"}[30m], 3600)
```

These three queries look short, yet they are valid only when you know **units**, **metric types**, **label sets**, **sample quality**, **valid bounds**, and **forecast reliability**.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish clamping from `>`/`<` condition filtering and understand clamping does not remove underlying errors.
2. Use `ceil`, `floor`, and `round` meaningfully on Gauges and derived metrics.
3. Compute `predict_linear` forecasts on **Gauges** with sufficient samples, correct second units, and horizons.
4. Know when `deriv` helps, when `rate` is required for Counters, and why cumulative Counters shouldn't be forecasted directly.
5. Handle no-data, NaN, Infinity, native histograms, label matching, alerts, and tie-rounding rules.
6. Build a Docker Compose lab with a custom exporter, Prometheus, and verifiable queries.
7. Design recording/alerting rules, Grafana dashboards, and runbooks responsibly around these functions.

## 2. Check input and output types before writing queries

PromQL distinguishes **scalar**, **instant vector**, **range vector**, and **histogram samples**. Most clamping and rounding functions accept an **instant vector of float samples**, while `predict_linear` takes a **range vector of a float-sampled Gauge** plus a scalar forecast horizon.

| Function | Primary arguments | Result | Purpose |
| --- | --- | --- | --- |
| `clamp(v, min, max)` | Instant vector; two scalar bounds | Clamped float instant vector | Keep inside bounds |
| `clamp_min(v, min)` | Instant vector; lower scalar bound | Float instant vector | Not below threshold |
| `clamp_max(v, max)` | Instant vector; upper scalar bound | Float instant vector | Not above threshold |
| `ceil(v)` | Instant vector | Float instant vector representing integers | Round up |
| `floor(v)` | Instant vector | Float instant vector representing integers | Round down |
| `round(v, to_nearest)` | Instant vector; optional rounding step scalar | Float instant vector | To nearest multiple |
| `deriv(v[W])` | Gauge range vector | Float instant vector, per-second slope | Measure linear trend |
| `predict_linear(v[W], t)` | Gauge range vector; horizon scalar seconds | Float instant vector, estimated future value | Linear regression forecast |
| `double_exponential_smoothing(v[W], sf, tf)` | Gauge range vector; two 0–1 scalars | Smoothed value per series | Level and trend smoothing; experimental |

**PromQL does not automatically protect units.** `node_filesystem_avail_bytes` is in bytes, while `container_cpu_usage_seconds_total` is a cumulative Counter of CPU seconds. After `rate(Counter[5m])` the unit becomes CPU seconds per wall-clock second (cores); however, `predict_linear` on the raw Counter is not the right way to forecast CPU usage.

### Are labels preserved?

Per-series functions generally retain **matching identifying labels from the input**, rather than turning per-instance metrics into a service-wide sum. Example:

```promql
clamp_min(node_filesystem_avail_bytes{mountpoint="/data"}, 0)
```

still returns series split by the label combinations of `node_filesystem_avail_bytes` (aside from any metric-name stripping rules during PromQL evaluation). To combine multiple devices, add an explicit `sum by(...)` aggregation and confirm series are not double-counted.

### Note on native histograms

Current Prometheus documentation states that `clamp`, `clamp_min`, `clamp_max`, `ceil`, `floor`, and `round` **ignore histogram samples** in their inputs. `predict_linear` and `deriv` process **float samples only**; histogram-only series are omitted, and mixed float/histogram series use only float samples with a possible informational annotation. Hence, getting an empty vector is not necessarily a syntax error.

When measuring latency with **classic histograms**, use `histogram_quantile` on rated `_bucket` series. With **native histograms**, run the appropriate native-histogram functions first, then apply clamp/round **to the resulting float scalars** if needed for display. Never clamp a native histogram directly expecting its distribution to be adjusted.

## 3. `clamp`: keeping a number within a defined range

Syntax:

```promql
clamp(v, min, max)
```

For a float value `x` and valid bounds `min ≤ max`, the function yields:

\[
\operatorname{clamp}(x,a,b)=
\begin{cases}
a & x<a\\
x & a\le x\le b\\
b & x>b
\end{cases}
\]

| Original value | `clamp(x, 0, 1)` | Interpretation |
| ---: | ---: | --- |
| -0.25 | 0 | Below lower bound |
| 0 | 0 | Equal to lower bound |
| 0.37 | 0.37 | Within bounds, preserved |
| 1 | 1 | Equal to upper bound |
| 1.18 | 1 | Exceeds upper bound |

**Important note:** clamping alters **only the query result value**, not raw data. If a ratio expected to be ≤ 1 actually reads 1.18, clamping returns 1 and hides the source defect if operators inspect only the clamped query.

### Three useful scenarios for clamp

**A. Presenting ratios in panels:** after ensuring separate checks exist for out-of-range ratios:

```promql
clamp(
  demo_cpu_ratio{job="demo-functions"},
  0,
  1
)
```

**B. Avoiding negative numbers on a modeled capacity chart:** a forecast can cross 0; a chart may display `clamp_min(predicted_bytes, 0)` while **alerts must evaluate the unclamped forecast** to catch threshold crossings.

**C. Normalizing display scores with a fixed range contract:** for a quality-score Gauge defined in `[0,100]`, clamping prevents a panel from breaking its color scale. Yet a source emitting 150 still violates the metric contract and needs separate alerting/investigation.

### Edge cases

- If `min > max`, `clamp` **returns an empty vector**, rather than swapping bounds automatically.
- If either bound is `NaN`, float outputs become `NaN` per function semantics.
- With `min=-Inf` and `max=+Inf`, float samples remain unchanged.
- Histogram samples are ignored; **No data** here does not prove the metric stopped scraping.

**Do not treat `clamp(v, 100, 0)` as asking "does v exceed 100?"** It returns empty because bounds are inverted. To test threshold breaches, use comparisons:

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

Comparisons filter to series matching the condition, unlike clamping which alters values.

## 4. `clamp_min` and `clamp_max`: one-sided limits

### `clamp_min(v, min)`

`clamp_min` leaves every float sample ≥ threshold untouched and raises smaller values up to the threshold:

```promql
clamp_min(demo_signed_offset{job="demo-functions"}, 0)
```

If the raw Gauge is `-2.6`, the output is `0`. Use this only when you **intentionally want a non-negative representation**. It does not mean the real offset became 0.

### `clamp_max(v, max)`

`clamp_max` leaves every float sample ≤ threshold untouched and caps larger values down to the threshold:

```promql
clamp_max(demo_cpu_ratio{job="demo-functions"}, 1)
```

If the raw Gauge is `1.12`, the output is `1`. **Alerts for >100% must inspect the raw metric**:

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

### Distinguishing clamping from filtering series

| Question | Expression | Result |
|---|---|---|
| Display values capped at 1? | `clamp_max(v, 1)` | Series stays, value modified |
| Find series exceeding 1? | `v > 1` | Keeps only matching series, raw value preserved |
| Return 0/1 boolean per series? | `v > bool 1` | Keeps matching results as 0/1 per comparison semantics |
| Drop bad data from ingestion? | Validation/instrumentation/`metric_relabel_configs` | Changes data pipeline; clamping does not do this |

With `bool`, **non-existent** series still do not materialize as 0. This matters whenever clamping or boolean expressions appear in alerting: **an empty vector is not 0**.

### Do not "patch" broken data with clamp

An instrumentation bug making `available_memory_bytes` report -500 MB must not simply be hidden behind `clamp_min(...,0)` and reported as empty memory. Check units, time sources, subtractions, overflows, and providers. Likewise, a CPU ratio can legitimately exceed 1 when **the unit is CPU cores** rather than a fraction; clamping to 1 breaks semantics outright.

## 5. `ceil`: rounding up and resource-allocation meaning

Syntax:

```promql
ceil(v)
```

`ceil` returns the **smallest integer greater than or equal to the original value**. PromQL represents the output as a float even though its value is integral.

| Value | `ceil` |
| ---: | ---: |
| 2.01 | 3 |
| 2.00 | 2 |
| 0.01 | 1 |
| -2.60 | -2 |
| -2.00 | -2 |

### When is `ceil` sensible?

If a validated capacity formula requires **2.2 worker units** and workers are indivisible, rounding up gives **3 workers**:

```promql
ceil(demo_desired_replicas{job="demo-functions"})
```

In production, compute this from **well-founded demand**, such as sustainable load per replica. Getting a clean integer never proves scaling is needed. Autoscalers also have policies for stabilization, minimum replicas, cooldowns, and resource limits; do not hook a `ceil` recording rule directly to Kubernetes scaling without a tested controller.

### Conditional capacity formula

Suppose a Gauge `work_queue_pending` measures pending tasks and each worker safely handles **80 tasks** within the defined unit/cycle; an **estimate**:

```promql
ceil(
  work_queue_pending{job="checkout"} / 80
)
```

Condition: both quantities must share semantics (total **pending** work vs capacity **at a point in time**). If "80 tasks" is actually **80 tasks/minute**, dividing queue depth by throughput lacks a **time horizon** and does not directly yield worker count. Model queueing with consistent units and test under load.

**Edge pitfall:** `ceil(0.01)=1`. If a system intends to scale to zero when nearly idle, naive ceiling rounding can keep a worker spinning prematurely. Decide whether you want *minimum safe capacity* or *stable autoscale control*.

## 6. `floor`: rounding down, not to be confused with physical bounds

Syntax:

```promql
floor(v)
```

`floor` returns the **largest integer less than or equal to the original value**:

| Value | `floor` |
| ---: | ---: |
| 2.99 | 2 |
| 2.00 | 2 |
| 0.99 | 0 |
| -2.60 | -3 |
| -2.00 | -2 |

Example dashboard showing **whole remaining GiB** on disk:

```promql
floor(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  } / (1024 * 1024 * 1024)
)
```

With 2.99 GiB left, the query displays **2** whole GiB. Yet this is purely for **display**, not a claim that exactly 2 GiB remain; use raw bytes for alerting and capacity forecasts.

### `floor` on negative numbers

`floor(-2.6) = -3`, not -2. Many people mistake floor for "truncating decimals toward zero"; that is a different operation. This distinction matters for Gauges that go negative, such as temperatures, speed deltas, errors, or forecasts crossing below zero.

### Caution when used for SLOs

If an availability ratio is 0.9996, `floor(ratio*100)` displays 99%, hiding the decimal precision needed to evaluate SLOs. Conversely, `ceil(ratio*100)` displays 100%, misleading viewers into thinking a 100% target was achieved. **Never make SLO decisions from rounded values.**

## 7. `round`: rounding to the nearest multiple

Full syntax:

```promql
round(v, to_nearest)
```

`to_nearest` is an optional scalar defaulting to **1**. Passing `0.1` rounds to the nearest tenth; passing `5` rounds to the nearest multiple of 5.

```promql
round(demo_signed_offset{job="demo-functions"})
```

```promql
round(demo_signed_offset{job="demo-functions"}, 0.1)
```

```promql
round(demo_desired_replicas{job="demo-functions"}, 0.5)
```

**Per official documentation, ties (midpoints) round up.** Thus:

| `x` | `round(x)` | `round(x, 0.5)` |
| ---: | ---: | ---: |
| 2.49 | 2 | 2.5 |
| 2.50 | 3 | 2.5 |
| 2.75 | 3 | 3 |
| -1.50 | -1 | -1.5 |
| -1.75 | -2 | -1.5 |

With floating-point numbers, a value seeming "exactly halfway" may shift slightly due to binary float representation. Never use `round` for financial pricing or accounting requiring exact decimal arithmetic.

### Comparing the three functions on floats

| Input | `floor` | `round` | `ceil` |
| ---: | ---: | ---: | ---: |
| 2.2 | 2 | 2 | 3 |
| 2.8 | 2 | 3 | 3 |
| -2.2 | -3 | -2 | -2 |
| -2.8 | -3 | -3 | -2 |
| 0.5 | 0 | 1 | 1 |

### Round for table display, not before computing ratios

A dashboard might need:

```promql
round(
  100 * (
    sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
    /
    sum by (service) (rate(http_requests_total[5m]))
  ),
  0.1
)
```

This **rounds the percentage error ratio** after computing rates and dividing. It still requires protection against **zero/missing denominators** and matching labels. Never round each `rate` before dividing: errors accumulate, especially at low request volumes.

**For alerting**, evaluate the **unrounded** ratio. A true error ratio of 0.0499 must not turn into 0.05 and unexpectedly breach a 5% alert simply because of display rounding.

## 8. Quick operational decision table

| What you want | Suitable function | Pitfall to avoid |
| --- | --- | --- |
| Keep panel inside [0, 100] | `clamp(v, 0, 100)` | Do not mask raw >100 alerts |
| Detect ratios exceeding 100% | `v > 1`, not clamp | Still verify metric is a fraction |
| Minimum integer count to provision | `ceil(v)` | Check capacity units and autoscale policies |
| Whole remaining units | `floor(v)` | On negatives, floor moves toward negative infinity |
| Present one decimal place | `round(v, 0.1)` | Do not threshold SLOs on rounded outputs |
| Gauge change/sec via regression | `deriv(G[W])` | Do not use `deriv` instead of `rate` for Counters |
| Forecast Gauge t seconds ahead | `predict_linear(G[W], t)` | Linear projection, not a guarantee |
| Smooth Gauge level/trend | `double_exponential_smoothing` when experimental enabled | No forecast horizon parameter |
| Predict disk-full date | `predict_linear(avail_bytes[W], horizon) < 0` | Pick window, filter mounts, check trend stability |
| Handle absent metrics | `absent`, check `up` and inventory | Clamping does not recreate missing series |

Keep a **raw** query alongside any transformed display query in Grafana. When a panel is clamped or rounded, on-call engineers struggle to tell an anomaly from a normal value hitting the ceiling/floor.

## 9. `predict_linear`: linear forecast from Gauge samples

Syntax:

```promql
predict_linear(v[W], t)
```

Where:

- `v[W]` is a **range vector** holding historical data over window `W`, e.g., `[6h]`.
- `t` is a **scalar in seconds from current evaluation time to the target future time**, e.g., `4 * 3600` for **4 hours ahead**.
- The function uses **simple linear regression** over float samples of each series to estimate the value at the chosen horizon.
- Requires **at least two valid float samples** in range. With one sample, no slope can be fitted.
- If the window contains `+Inf` or `-Inf`, per docs the forecast can become `NaN`.

**Never assume `t=4` means 4 hours.** It means **4 seconds**. Write `4*3600` or `14400`.

### Essential math intuition

The function fits a line:

\[
\hat y(s)=a+b\,s
\]

where `a` is the intercept, `b` is per-second slope, and `s` is the time axis. The forecast evaluates the line **t seconds into the future** from evaluation time.

Available space example:

```text
Current time: 12:00
1 hour ago: 70 GiB
Now:        60 GiB
Approx trend: shrinking 10 GiB/hour

If the linear trend holds:
In 2 hours: ~40 GiB
In 6 hours: ~0 GiB
```

In practice, `predict_linear` regresses across **all samples** in the window, not merely the first and last points. Outliers, log cleanups, or batch writes can skew the fitted line markedly.

### Example with node_exporter

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data",
    fstype!~"tmpfs|overlay"
  }[6h],
  4 * 3600
)
```

**Meaning:** given the past 6 hours' trend, estimate **bytes still allocatable** 4 hours from now. Never silently read bytes as GiB: to show GiB, divide by `1024^3` (written `1024 * 1024 * 1024` in PromQL).

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data",
    fstype!~"tmpfs|overlay"
  }[6h],
  4 * 3600
)
/ (1024 * 1024 * 1024)
```

### Why can forecasts turn negative?

Linear regression **does not know** physical disk space cannot drop below 0 in normal terms. When the trendline crosses zero before the horizon, it keeps extrapolating negatively. That signals **potential exhaustion before the horizon**, not a claim of "-3 GiB physical storage".

To **alert on risk**, preserve negative values:

```promql
predict_linear(node_filesystem_avail_bytes{
  job="node",mountpoint="/data"
}[6h], 4 * 3600) < 0
```

To **display only** non-negative values on a panel, wrap with:

```promql
clamp_min(
  predict_linear(node_filesystem_avail_bytes{
    job="node",mountpoint="/data"
  }[6h], 4 * 3600),
  0
)
```

The two queries serve **different purposes**. Using the clamped version in a `<0` alert causes the alert to **never fire**, because all negative predictions were clamped to 0.

## 10. When `predict_linear` is reliable vs unsuitable

### Use only for Gauges

A Gauge like `node_filesystem_avail_bytes` or `work_queue_depth` can rise and fall. Linear regression over an appropriate window helps forecast **future levels**.

A Counter like `http_requests_total` rises cumulatively and resets on process restarts. Using:

```promql
predict_linear(http_requests_total[6h], 3600)
```

is **inappropriate**: resets, shifting traffic rates, and cumulative semantics make forecasting **cumulative values** unhelpful and error-prone. To understand traffic, use:

```promql
rate(http_requests_total[5m])
```

or model trends on an appropriately windowed rate-derived Gauge/recording metric. Do not substitute `deriv(Counter[6h])` for `rate`.

### Pick historical windows based on the phenomenon measured

| Window | Helpful when | Risk |
| --- | --- | --- |
| `[5m]` | Slow-moving signal, dense scrapes, very short forecast | Sensitive to noise and outliers |
| `[1h]` | Disk or queue changing on hourly scales | Sensitive to single cleanups or traffic bursts |
| `[6h]` | Modeling growth trend over an operational shift | Can span multiple operating regimes |
| `[24h]` | Longer trend with ample samples | Influenced by diurnal day/night cycles |
| `[7d]` | Weekly observation, if retention and samples fit | Multiple regimes, seasonality, deployments |

There is no single "best window" for every workload. Verify slope stability, adequate samples, and absence of restarts, rollouts, or cleanups that break linearity.

### Scenarios that break forecasts

1. **Regime shifts**: a batch job writes heavily, making disk drop fast, then finishes; the next 4 hours will not follow that drop.
2. **Cleanups/compactions**: free space jumps up suddenly, so regression spanning pre/post cleanup misrepresents the current trend.
3. **Seasonality**: hourly or day-of-week traffic cycles are missed by simple linear models.
4. **Capacity changes**: expanding volumes, adding nodes, or shifting workloads alter intercept/slope immediately.
5. **Missing data and staleness**: two widely separated points can still fit a line while being statistically unreliable.
6. **Label/identity churn**: Pod, mountpoint, or device relabel changes create brand-new series lacking history.
7. **Outliers and Infinity**: extremes can yield nonsensical numbers or NaN.
8. **No physical bounds in the model**: predictions can go negative or exceed total capacity.

### A forecast is not a guarantee

`predict_linear` outputs only a **point forecast**, without confidence intervals, error bounds, autocorrelation, or workload regime shifts. In alerts, add `for`, negative-slope gating, expected inventory, and pair with raw usage/available thresholds at the same time. High-stakes capacity planning calls for dedicated forecasting tools validated outside PromQL.

## 11. `deriv`, `delta`, and `predict_linear`: how do they differ?

`deriv(v[W])` also performs linear regression on **Gauge float samples**, yet returns the **per-second slope**, not a future projected value.

```promql
# Bytes/s change rate over a 6h trend.
deriv(node_filesystem_avail_bytes{
  job="node",mountpoint="/data"
}[6h])
```

Returning `-1000000` means fitted free space declined around **1 MB/second** across the window—not that every current second loses 1 MB.

`delta(v[W])` inspects start-to-end window change with extrapolation rather than fitting a slope across all samples like `deriv`. `rate(Counter[W])` handles counter resets and boundary extrapolation to estimate Counter speed for cumulative quantities.

| Function | Recommended input type | Output | Question |
| --- | --- | --- | --- |
| `deriv(G[6h])` | Gauge | Per-second Gauge slope | "Is the trend rising or falling?" |
| `predict_linear(G[6h], 3600)` | Gauge | Predicted Gauge value 1 hour ahead | "What level might this reach in an hour?" |
| `delta(G[6h])` | Gauge | Extrapolated change over the window | "How much did it change recently?" |
| `rate(C[5m])` | Counter | Average Counter/s rate accounting for resets | "What is the event rate per second?" |
| `increase(C[5m])` | Counter | Extrapolated Counter increase in window | "Roughly how much did it grow in 5m?" |

### Gating with a downward trend

For **disk exhaustion** alerts, you can require a negative slope to avoid alerting on an anomalous below-zero fit when space is no longer falling:

```promql
(
  predict_linear(
    node_filesystem_avail_bytes{
      job="node",mountpoint="/data"
    }[6h], 4 * 3600
  ) < 0
)
and on (job, instance, device, mountpoint, fstype)
(
  deriv(
    node_filesystem_avail_bytes{
      job="node",mountpoint="/data"
    }[6h]
  ) < 0
)
```

**Precondition:** both sides must share **identical label conventions** and uniquely identify each device/mountpoint. If either side lacks `device` or `fstype`, `on(...)` fails to match. Inspect raw vectors and simplify matching keys to fit your live environment before deploying.

`deriv<0` only confirms negative slope, **not forecast accuracy**. When a drive is nearly full and stops shrinking temporarily, you still need a **low raw available space** alert so critical risk isn't missed.

## 12. `double_exponential_smoothing`: smoothing is not future forecasting

In current Prometheus documentation, the function:

```promql
double_exponential_smoothing(v[W], sf, tf)
```

is available when Prometheus enables **`--enable-feature=promql-experimental-functions`**. It computes smoothed values for float Gauge series using factors:

- `sf` (**smoothing factor**) in **0–1**: smaller values weight older observations more heavily.
- `tf` (**trend factor**) in **0–1**: larger values give greater weight to the trend component.

Example that runs **only if** the version/server enables experimental functions:

```promql
double_exponential_smoothing(
  node_filesystem_avail_bytes{
    job="node",mountpoint="/data"
  }[6h],
  0.2,
  0.1
)
```

Key distinction:

| Function | Second parameter | Picks a future point t seconds ahead? |
| --- | --- | --- |
| `predict_linear(G[6h], 3600)` | **3600-second** horizon | **Yes** |
| `double_exponential_smoothing(G[6h], 0.2, 0.1)` | Smoothing factor 0.2 | **No**; 0.1 is trend factor, not hours/seconds |

`double_exponential_smoothing` performs level-and-trend smoothing (*Holt linear*), not triple exponential smoothing with seasonality. Prometheus docs note the Prometheus v2 predecessor was named **`holt_winters`**; the new name clarifies it does not model seasonal components.

**Do not use `holt_winters` in newer PromQL** if your server only recognizes `double_exponential_smoothing`. Check version, enabled flags, and validate syntax with `promtool`/PromQL API before deploying.

### When should it be used?

- Panels displaying noisy Gauges where operators want to see **general trend**.
- Experimental exploration of a metric alongside raw values and alternate windows.
- When you do not need an **explicit future horizon** or confidence interval.

### When should it not be used?

- When evaluating exact per-scrape SLO thresholds; smoothing hides spikes.
- When the metric is a cumulative Counter, native histogram, or has very few samples.
- When needing seasonality models, prediction bounds, or high-stakes financial/business alerts.
- When production policy prohibits enabling experimental flags merely for a chart.

**Input restrictions:** it processes float Gauge samples; histogram samples are ignored. Feature flags and behavior can evolve across releases, so this lesson does not require turning on experimental flags in production.

## 13. Order of transformations: filter → rate/aggregate → clamp/round

PromQL computes over labeled time series. An error in **operation order** can be worse than picking the wrong function.

### Case A — Counters: calculate rate first, then aggregate

Suppose multiple instances expose:

```text
http_requests_total{service="checkout",instance="a"} 1000
http_requests_total{service="checkout",instance="b"} 2000
```

To get total requests/second:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

To display to 0.1 requests/second:

```promql
round(
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  ),
  0.1
)
```

**Never round each instance's rate before summing**. If every instance serves 0.04 req/s, rounding to 0.1 gives 0; summing 100 such instances would yield **0** instead of 4 req/s.

### Case B — Compute ratio properly, then clamp/round

Given error numerator and total-requests denominator:

```promql
100 * (
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
```

This calculates **error percentage**. You may wrap the outside with `round(..., 0.1)` for presentation **after verifying a positive denominator**. With zero requests, the ratio can turn NaN/Inf or empty; never wrap with `clamp(...,0,100)` to force invalid data into normal ranges.

For alerts, use the raw ratio and sample/traffic preconditions if needed, grouped by `service`:

```promql
(
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
```

**Verify:** service labels match on both sides with no duplicate scrape streams. If the numerator lacks a series because the exporter creates error labels lazily on first error, division returns empty; expressing "0 errors" requires **metric initialization/data contracts**, not bogus fallbacks.

### Case C — Aggregate Gauges before forecasting

To forecast total queue depth across multiple instances as **one service-level Gauge**, safely sum at each historical timestamp using a **subquery**:

```promql
predict_linear(
  (
    sum by (service) (
      work_queue_depth{job="checkout"}
    )
  )[30m:30s],
  600
)
```

This uses **subquery** syntax `[30m:30s]`: every 30 seconds across 30 minutes, Prometheus computes summed queue depth, producing a range vector to forecast 600 seconds ahead. Unlike invalid syntax:

```promql
# INVALID: range selector cannot directly follow aggregation without subquery.
predict_linear(sum by(service)(work_queue_depth)[30m], 600)
```

However, subqueries can be **CPU- and memory-intensive**, especially with long windows, tiny steps, and many series. A recording rule for service-level total queue depth reduces query load, though the rule itself runs on an evaluation schedule and faces no-data gaps if components disappear.

### Labels and matching

`clamp`, `round`, and `predict_linear` do not verify your input series truly belong to the intended service. If the source is skewed because:

- Multiple Prometheus replicas write identical metrics to remote storage without deduplication.
- Two jobs scrape the same exporter under different `job` labels.
- A query merges both parent and child cgroups.
- `instance`/`service` labels shift during rollouts.

the math functions will **execute cleanly without errors** while returning operationally meaningless numbers. Fix series identity and aggregation before relying on forecasts.

## 14. Self-contained lab: Gauges, Counters, and out-of-bounds values

To test hands-on, let's build a small Python exporter emitting:

- `demo_free_bytes`: Gauge declining linearly over time to test forecasting.
- `demo_cpu_ratio`: Gauge intentionally set to 1.12 to see how clamping can mask breaches.
- `demo_desired_replicas`: Gauge equal to 2.2 to compare `ceil/floor/round`.
- `demo_signed_offset`: Gauge equal to -2.6 to practice rounding negative numbers.
- `demo_queue_depth`: Gauge trending up gently with mild oscillation to see trend/noise.
- `demo_requests_total`: Counter increasing with uptime to remind us Counters shouldn't go directly into `predict_linear`.

These are **lab-created synthetic metrics**, not built into Prometheus and not representative of any real checkout system's performance.

### 14.1. Create directory structure

On Linux/macOS or a POSIX shell:

```bash
mkdir -p prometheus-functions-lab/config
mkdir -p prometheus-functions-lab/exporter
cd prometheus-functions-lab
```

Resulting file tree:

```text
prometheus-functions-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

On Windows/PowerShell, create the same directory tree with PowerShell tools; ensure Docker Desktop has permission to share that host path.

### 14.2. Standard-library Python exporter

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import sin
from time import monotonic

START = monotonic()
SERVICE = 'service="checkout",env="lab"'


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        elapsed = monotonic() - START
        free_bytes = max(0.0, 5_000_000_000 - elapsed * 1_500_000)
        queue = max(0.0, 8.0 + elapsed / 90 + sin(elapsed / 15))
        lines = [
            "# HELP demo_free_bytes Simulated remaining free capacity.",
            "# TYPE demo_free_bytes gauge",
            f"demo_free_bytes{{{SERVICE}}} {free_bytes:.0f}",
            "# HELP demo_cpu_ratio Simulated ratio for clamp lessons.",
            "# TYPE demo_cpu_ratio gauge",
            f"demo_cpu_ratio{{{SERVICE}}} 1.12",
            "# HELP demo_desired_replicas Simulated fractional demand.",
            "# TYPE demo_desired_replicas gauge",
            f"demo_desired_replicas{{{SERVICE}}} 2.2",
            "# HELP demo_signed_offset Simulated signed deviation.",
            "# TYPE demo_signed_offset gauge",
            f"demo_signed_offset{{{SERVICE}}} -2.6",
            "# HELP demo_queue_depth Simulated queue depth.",
            "# TYPE demo_queue_depth gauge",
            f"demo_queue_depth{{{SERVICE}}} {queue:.3f}",
            "# HELP demo_requests_total Simulated cumulative requests.",
            "# TYPE demo_requests_total counter",
            f"demo_requests_total{{{SERVICE}}} {int(elapsed * 2)}",
            "",
        ]
        body = "\n".join(lines).encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

In the code:

- `free_bytes` drops **1,500,000 bytes/second** from 5,000,000,000 bytes, clamped at 0 at the **lab source** so it never reports negative physical capacity. Consequently, linear forecasts from windows **before hitting 0** can turn negative even though the raw Gauge isn't negative.
- `queue` includes a mild sine oscillation; linear regression cannot predict rapid nonlinear swings or real transaction cadences.
- The Counter grows with uptime and resets on exporter restart. It is a valid demo Counter for testing `rate`, not real business traffic.
- `service` and `env` labels stay fixed to avoid high cardinality. Never put `request_id` or timestamps into labels.

**Never** use this lab data to make CPU, replica, or disk capacity decisions on production systems.

### 14.3. Prometheus configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-functions
    metrics_path: /metrics
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          team: platform
```

Here `job`, `instance`, and `team` attach at scrape time, while `service`/`env` come from the exporter exposition. `up` carries target labels, **not** `service`/`env` labels defined solely in metric exposition.

### 14.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Image tags are **version-pinned examples** for lab reproducibility, not necessarily the latest or permanently maintained releases. Before production use, review registries, release notes, security advisories, and consider digest pinning. The Prometheus port binds only to host loopback; the exporter publishes no host port because Prometheus reaches it via service name on the Docker network.

`depends_on` orders container startup **without guaranteeing readiness**. If the initial scrape reports DOWN, inspect logs/Targets and wait for the exporter to initialize.

### 14.5. Starting up and checking the target

From the lab directory:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Open `http://127.0.0.1:9090`, go to **Status → Targets**, and confirm `demo-functions` reaches UP. After a few scrapes:

```promql
up{job="demo-functions"}
```

```promql
demo_free_bytes{job="demo-functions"}
```

```promql
demo_cpu_ratio{job="demo-functions"}
```

```promql
demo_desired_replicas{job="demo-functions"}
```

Expect `up=1` and one series per demo Gauge. If raw queries return empty, verify target/endpoint health rather than using clamp or round to "generate" data.

## 15. Hands-on clamp: raw values vs clamped values

The lab exposes `demo_cpu_ratio=1.12`. Run each expression:

```promql
demo_cpu_ratio{job="demo-functions"}
```

```promql
clamp_max(demo_cpu_ratio{job="demo-functions"}, 1)
```

```promql
clamp(demo_cpu_ratio{job="demo-functions"}, 0, 1)
```

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

Expectations:

| Query | Value | What do you learn? |
| --- | ---: | --- |
| Raw | 1.12 | Value **exceeds 1** |
| `clamp_max(...,1)` | 1 | Presentation value has been capped |
| `clamp(...,0,1)` | 1 | Display range fixed |
| `raw > 1` | 1.12 (series kept) | Threshold breach detected with raw value intact |

Try an expression that eliminates results:

```promql
clamp(demo_cpu_ratio{job="demo-functions"}, 1, 0)
```

Expect an **empty vector** because min > max, not 0. Whenever queries unexpectedly turn empty, check bound order too.

### Clamp does not backfill no-data

A nonexistent metric:

```promql
clamp_min(nonexistent_metric{job="demo-functions"}, 0)
```

still returns an empty vector. `clamp_min` transforms **existing samples**, not acting as `or vector(0)` or creating metrics. Investigate blank panels via `up`, metric presence, label selectors, and staleness.

## 16. Hands-on ceil, floor, and round on positive/negative numbers

Raw:

```promql
demo_desired_replicas{job="demo-functions"}
```

```promql
demo_signed_offset{job="demo-functions"}
```

Functions:

```promql
ceil(demo_desired_replicas{job="demo-functions"})
```

```promql
floor(demo_desired_replicas{job="demo-functions"})
```

```promql
round(demo_desired_replicas{job="demo-functions"})
```

```promql
round(demo_desired_replicas{job="demo-functions"}, 0.5)
```

```promql
ceil(demo_signed_offset{job="demo-functions"})
```

```promql
floor(demo_signed_offset{job="demo-functions"})
```

```promql
round(demo_signed_offset{job="demo-functions"})
```

Expectations:

| Raw | `ceil` | `floor` | `round` | `round(v,0.5)` |
| ---: | ---: | ---: | ---: | ---: |
| `2.2` | 3 | 2 | 2 | 2.0 |
| `-2.6` | -2 | -3 | -3 | -2.5 |

**Explanation:** -2.6 is closer to -2.5 than to -3.0, so `round(-2.6,0.5)=-2.5`. On exact midpoint ties, tie-rounding-up chooses the larger multiple.

### When should you divide/multiply before rounding?

To show percentages to one decimal place from a 0–1 ratio:

```promql
round(100 * demo_cpu_ratio{job="demo-functions"}, 0.1)
```

Raw `1.12` renders as **112.0%**, revealing the metric breached its expected range. If instead you run:

```promql
round(100 * clamp(demo_cpu_ratio{
  job="demo-functions"
}, 0, 1), 0.1)
```

the result is **100.0%** and the violation disappears. Label such panels differently or retain an unclamped raw panel for diagnostics.

## 17. Hands-on forecasting: two samples, slope, and horizon

Once Prometheus collects **at least two samples** of `demo_free_bytes`, run:

```promql
demo_free_bytes{job="demo-functions"}
```

```promql
deriv(demo_free_bytes{job="demo-functions"}[2m])
```

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
)
```

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  600
)
```

Early in the lab, the synthetic source shrinks by nearly **1.5 million bytes/second**. Thus `deriv(...[2m])` reads near `-1500000` when the window holds enough steady samples. Horizon `3600` is 1 hour; the forecast can turn **negative** right at the start because 5 billion bytes runs out in ~55.6 minutes at this synthetic rate. Horizon `600` (10 minutes) stays positive initially.

Do not expect byte-exact predictions: the exporter rounds the Gauge to whole bytes, and scraping, regression sampling, and evaluation time shift continuously. Once `free_bytes` reaches 0 and gets clamped at the **source**, the curve ceases to be linear; longer windows then yield different forecasts.

### Checking forecasts crossing below 0

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
) < 0
```

Returns series whose forecast is **below 0**; values remain **raw forecast values**, not boolean 1 unless you add `bool`:

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
) < bool 0
```

With `bool`, present series yield 0 or 1; **missing series still do not appear**. In alerts, prefer `<0` without `bool` so failing series are filtered out rather than emitting 0 elements that can trigger vector-presence alert logic.

### Comparing forecast before and after clamping

```promql
clamp_min(
  predict_linear(
    demo_free_bytes{job="demo-functions"}[2m],
    3600
  ),
  0
)
```

If raw forecast is -400,000,000, the clamped value is 0. This gives a "predicted capacity **not shown below zero**" graph, not an alert pinpointing exhaustion.

### Testing smoothing if permitted in an isolated lab

On a Prometheus server **with experimental functions enabled** and permitted in a private lab:

```promql
double_exponential_smoothing(
  demo_queue_depth{job="demo-functions"}[5m],
  0.2,
  0.1
)
```

In the Compose lab above, **that flag is not enabled**, so an unknown-function error is **expected configuration behavior**, not an exporter bug. Do not enable production feature flags just for an exercise; skip it and compare raw queue against `avg_over_time` in standard builds.

```promql
avg_over_time(demo_queue_depth{job="demo-functions"}[5m])
```

`avg_over_time` is a **window mean**, without level/trend modeling like double exponential smoothing. Both smooth noise, yet neither replaces a validated forecasting system.

## 18. Designing capacity alerts: evaluate the unclamped forecast

A capacity-exhaustion forecast alert typically has three layers:

1. **Base metric** must be a Gauge measuring **allocatable** space on the target filesystem.
2. **Trend window and horizon** must match real response lead time, e.g., forecasting 4 hours out from a 6-hour trend.
3. **Alert condition** must evaluate the raw forecast, include `for`, and be backed by independent alerts for low current space or lost telemetry.

### 18.1. Example alert for a filesystem filling up

Illustrative `filesystem.rules.yml`:

```yaml
groups:
  - name: node-filesystem-capacity
    interval: 1m
    rules:
      - alert: FilesystemPredictedToFillWithinFourHours
        expr: |
          (
            predict_linear(
              node_filesystem_avail_bytes{
                job="node",
                mountpoint="/data",
                fstype!~"tmpfs|overlay"
              }[6h],
              4 * 3600
            ) < 0
          )
          and on (job, instance, device, mountpoint, fstype)
          (
            deriv(
              node_filesystem_avail_bytes{
                job="node",
                mountpoint="/data",
                fstype!~"tmpfs|overlay"
              }[6h]
            ) < 0
          )
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem /data predicted to fill within 4 hours"
          description: "Check avail bytes, 6-hour trend, and writing/cleanup processes."
```

This is a **reference skeleton rule**, not a universal default policy:

- `for: 30m` fires only when the forecast holds across evaluations, filtering brief noise.
- The negative-slope gate keeps focus on declining space without proving forecast precision.
- Labels `job, instance, device, mountpoint, fstype` in `on(...)` assume **both sides pull the same source metric with matching keys**. Update matching labels if your environment differs.
- Ephemeral, overlay, or tmpfs mounts may need different filters or policies; do not copy `fstype!~"tmpfs|overlay"` assuming every valid Linux filesystem is covered.
- Forecasting requires solid 6-hour sample coverage and continuity. A node booted 10 minutes ago may hold two samples while lacking data representative of an operational shift.

### 18.2. Complement with an absolute available-space alert

If a workload suddenly fills disk with a massive write burst, historical regression reacts too slowly. Add an "already low" alert:

```yaml
groups:
  - name: node-filesystem-absolute-level
    interval: 1m
    rules:
      - alert: FilesystemLowAvailableBytes
        expr: |
          node_filesystem_avail_bytes{
            job="node",
            mountpoint="/data",
            fstype!~"tmpfs|overlay"
          } < 5 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem /data has under 5 GiB available"
```

The **5 GiB** threshold is illustrative; 20 GiB and 20 TiB disks need different policies. Add percentage availability using `node_filesystem_size_bytes` where appropriate, and account separately for quota-less filesystems, read-only mounts, inode exhaustion, missing mounts, and device changes.

### 18.3. Measure response lead time

A 4-hour forecast may not leave enough time to act. If expanding a volume takes 8 hours of approval and execution, increase the horizon or tier alerts:

| Signal | Expected response timing | Example action |
| --- | --- | --- |
| Forecast risks exhaustion in 24 hours | Planning | Verify trend, clean up, file expansion request |
| Forecast risks exhaustion in 4 hours | On-call response | Check writing workloads, escalate priority |
| Available space under absolute threshold | Urgent per policy | Rotate/clean logs per runbook, expand storage |
| Node exporter `up` empty/DOWN | Missing data | Fix collector/discovery before trusting forecasts |

Never fold everything into `clamp_min(forecast,0)` and threshold `< 0`; that disables the rule permanently.

## 19. Recording rules for Gauges and forecasts

Recording rules prevent repeating heavy queries across dashboards, at the cost of extra TSDB series and their own evaluation cadence. Lab example for `demo-functions`:

```yaml
groups:
  - name: demo-functions-recording
    interval: 30s
    rules:
      - record: demo:free_bytes:forecast1h
        expr: |
          predict_linear(
            demo_free_bytes{job="demo-functions"}[2m],
            3600
          )

      - record: demo:free_bytes:trend_per_second
        expr: |
          deriv(
            demo_free_bytes{job="demo-functions"}[2m]
          )

      - record: demo:cpu_ratio:display
        expr: |
          clamp(
            demo_cpu_ratio{job="demo-functions"},
            0,
            1
          )

      - record: demo:desired_replicas:rounded_up
        expr: |
          ceil(demo_desired_replicas{job="demo-functions"})
```

**Data interpretation:**

- `demo:free_bytes:forecast1h` stores the **forecast computed at each evaluation**, not actual bytes that will exist in one hour.
- `demo:free_bytes:trend_per_second` is in **bytes/second**, so do not share a Y-axis with `demo_free_bytes` without converting units.
- `demo:cpu_ratio:display` and `demo:desired_replicas:rounded_up` are **derived display/decision-support metrics**, not replacements for raw metrics.

### Why retain raw metrics?

If you keep only `demo:cpu_ratio:display`, raw 1.12 and raw 3.50 both collapse to 1. You lose all visibility into threshold breach severity. Clamped or rounded recording rules always cause **information loss**. Ensure raw metrics stay collected, enforce label conventions, and avoid letting derived metrics blind anomaly detection.

### Why might a forecast recording rule omit a series?

If `predict_linear` lacks two float samples, it emits no element. At rule evaluation time, no new forecast series is written for that target; older forecast series may go stale per recording-rule semantics. A panel showing No data is a critical symptom of **missing source data**, never to be masked as "forecast 0".

### Validating and loading rules properly

To apply these to the lab from section 14, create a `rules` folder inside the lab directory and save the snippet above as `rules/demo.rules.yml`. Add to the **top level** of `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

and add the mount below to the `prometheus` service in `compose.yaml`:

```yaml
volumes:
  - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
  - ./rules:/etc/prometheus/rules:ro
  - prometheus-data:/prometheus
```

**This final snippet replaces the `volumes` block on the Prometheus service**; do not place two duplicate `volumes` keys inside one YAML service. Create the rules file before starting the container with the new mount.

Verify:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

Once validated, recreate the Prometheus service per lab workflow after adding mounts/config; on live systems, account for restarts and configuration rollouts. Editing a rules file **does not automatically** reload Prometheus without triggering reload/restart.

`promtool check config` and `check rules` validate syntax and structure, **not whether forecast thresholds fit business needs**. Testing logic requires representative data, checking raw trends alongside alert output across multiple windows, positive/negative cases, and no-data scenarios.

## 20. Lab alert examples: forecasts, contract violations, and missing data

Create `rules/demo.alerts.yml` in the lab directory if `rule_files` is enabled:

```yaml
groups:
  - name: demo-functions-alerts
    interval: 15s
    rules:
      - alert: DemoForecastBelowZeroWithinHour
        expr: |
          (
            predict_linear(
              demo_free_bytes{job="demo-functions"}[2m],
              3600
            ) < 0
          )
          and on (job, instance, service, env)
          (
            deriv(
              demo_free_bytes{job="demo-functions"}[2m]
            ) < 0
          )
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Demo capacity forecast drops below 0 within 1 hour"

      - alert: DemoRatioExceedsOne
        expr: |
          demo_cpu_ratio{job="demo-functions"} > 1
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Gauge demo_cpu_ratio exceeded 1 before clamp"

      - alert: DemoExporterScrapeDown
        expr: |
          up{job="demo-functions"} == 0
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape demo exporter"

      - alert: DemoFreeMetricMissingWhileUp
        expr: |
          (up{job="demo-functions"} == 1)
          unless on (job, instance)
          demo_free_bytes{job="demo-functions"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter UP but demo_free_bytes missing"
```

Thresholds and `for` durations here are intentionally short for quick lab testing, **not production policies**. `demo_cpu_ratio=1.12` triggers **DemoRatioExceedsOne**, illustrating that clamping to 1 must never obscure raw anomalies.

### What goes undetected here?

If the entire `demo-functions` job leaves discovery, neither `up` nor `demo_free_bytes` series exist. `up==0` and `(up==1) unless ...` **do not** detect a target removed from discovery. Add expected-inventory checks—for instance, in a lab with one mandatory target:

```promql
absent(up{job="demo-functions"})
```

In multi-target and autoscaled environments, compare **each expected target** or desired target count rather than treating job-level `absent(up)` as per-target monitoring.

### Forecasts with insufficient samples stay silent too

Several conditions leave a forecast without output:

- Just started, with only one Gauge sample in `[2m]`.
- Sporadic metric emission, missed scrapes, or staleness.
- Relabeling dropped the metric or altered labels so selectors miss.
- Input contains only histogram samples.
- Counter accidentally passed to the query, yielding numbers with broken semantics (no syntax error).

An alert `predict_linear(M[W],t)<0` with **no output** will **not fire**. Therefore maintain independent **metric presence/scrape health** alerting rather than treating "no forecast alert" as proof of healthy capacity.

### Do not pass `bool` directly into alert rules as an unchecked 0/1 flag

The expression:

```promql
predict_linear(demo_free_bytes{job="demo-functions"}[2m],3600) < bool 0
```

returns 0 or 1 for every series with samples. Used **directly as an alert `expr`**, a vector element **valued at 0 is still a present element**, causing Prometheus alerting rules to evaluate firing under vector-presence semantics. In alert rules, prefer comparisons **without `bool`**, which drop non-matching elements. This is a crucial PromQL alerting pitfall.

## 21. Forecasting capacity across services, mountpoints, and TSDB

### 21.1. Each filesystem independently

Forecast filesystems using actual device-identifying labels. Example:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint=~"/data|/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }[6h],
  8 * 3600
)
```

Outputs stay separated by `instance,device,mountpoint,fstype` when exposed by the metric source. Never run `sum(avail_bytes)` across two separate volumes and assume both are safe: one volume can fill completely while another holds surplus space that cannot be shared.

### 21.2. TSDB retention does not fix immediate disk exhaustion

Prometheus stores time series in TSDB blocks, WAL segments, and internal files. If a disk approaches full, check:

- `node_filesystem_avail_bytes` on the filesystem holding the actual `--storage.tsdb.path`.
- `prometheus_tsdb_head_series`, sample ingest rate, cardinality, WAL, compaction, and retention.
- Storage throughput, remote-write queue, disk I/O, permissions, and cleanup activity.
- Impacts of changing retention, backups, or expanding filesystems on data safety.

Never delete WAL/TSDB directories or slash retention abruptly because of a negative forecast. Deleting storage data carries high risk and must follow runbooks and backups.

### 21.3. Queue depth and CPU rarely follow long-term linear growth

A queue can climb with traffic until batch consumers drain it; `predict_linear(queue_depth[30m],3600)` can overshoot reality or go negative. For CPU, `process_cpu_usage` or `container_cpu_usage_seconds_total` reflects bursts, quotas, and workload schedules; multi-hour linear forecasts require proof of workload steadiness. Use forecasts as **supporting signals** alongside queue backlog SLOs and load testing.

### 21.4. Estimating time to disk exhaustion

When free space is falling with a steady slope, a **first-order estimate**:

\[
\mathrm{time\ to\ zero\ (seconds)} \approx
\frac{\mathrm{available\ bytes}}{-\mathrm{slope\ (bytes/second)}}
\]

For example, with 6 GiB remaining and a downward trend of 1 MiB/second:

\[
\mathrm{time\ to\ zero}\approx\frac{6\times1024\ \mathrm{MiB}}{1\ \mathrm{MiB/s}}
=6144\ \mathrm{s}\approx1.71\ \mathrm{hours}.
\]

This is a simplified estimate. `predict_linear` regresses across **all** samples and projects from the fitted line at evaluation time, which differs from dividing raw current available space by slope. On noisy data, the fitted intercept differs from the raw current reading.

To avoid division by zero or positive slopes, a more robust alert pattern **compares a fixed-horizon forecast against 0**, gates on `deriv<0`, and pairs with a raw available-space threshold. Avoid building an infinite "ETA" and hiding invalid slopes with `clamp_max(ETA,86400)`.

### 21.5. Effects of downsampling and query step

When Grafana queries remote storage or long-term backends, downsampling, rollups, and timestamp/series alignment differences may occur. A forecast computed from downsampled points can differ from raw Prometheus data. Document datasource, resolution, and retention before comparing alerts against dashboards, especially across multi-day forecast windows.

## 22. Grafana: clearly separate raw, transformed, and forecasted views

A clear dashboard helps on-call engineers tell **what was actually measured**, **what was transformed**, and **what is only projected**:

| Panel | Expression | Unit | Notes |
| --- | --- | --- | --- |
| Actual free space | `node_filesystem_avail_bytes{mountpoint="/data"}` | bytes/GiB | Raw Gauge |
| Decline rate per second | `deriv(node_filesystem_avail_bytes{mountpoint="/data"}[6h])` | bytes/s | Estimated slope |
| 4-hour forecast | `predict_linear(node_filesystem_avail_bytes{mountpoint="/data"}[6h],14400)` | bytes/GiB | Point forecast, may go negative |
| Non-negative display forecast | `clamp_min(predict_linear(...),0)` | bytes/GiB | **Clamped value**, never use for `<0` alert |
| Whole recommended workers | `ceil(estimated_worker_need)` | count | Only if demand formula is valid |
| Rounded error ratio | `round(error_ratio*100,0.1)` | % | Applied after computing ratio |
| Raw error ratio | `error_ratio` | fraction | Used for alerts/SLOs |
| Telemetry health | `up{job="node"}` | 0/1 or No data | Distinct from missing metrics |

For forecast panels, specify both **lookback window** and **forecast horizon** in the title, e.g., *"Predicted /data free space in 4h (6h linear fit)"*. Plotting a forecast into the future requires specialized rendering/transforms: `predict_linear(M[6h],14400)` **returns a value at the current evaluation timestamp** estimating 4 hours ahead, without shifting sample timestamps into the future. Plotting it over time shows **how that 4-hour forecast evolved historically**, not a self-drawing future curve.

### Do not round at ingestion time

If a table needs one decimal place, format decimals in Grafana while keeping raw PromQL values intact. Use `round`/`clamp` in recording rules only when **intentionally sharing that derived metric** across consumers and accepting information loss. Panels like SLO/error-budget views need fuller precision than UI formatting displays.

### Do not turn missing forecasts into "0 hours remaining"

If `predict_linear` emits nothing due to missing metrics, Grafana should display **No data / telemetry unavailable**. Never use `or vector(0)` arbitrarily to display 0 as "disk full". Conversely, a metric actually reporting 0 bytes is a live emergency. Keep these two states clearly separated for on-call response.

### Color scales and thresholds

A panel with a 0–100 Y-axis can still display clearly without clamping input data. If a raw metric reads 112%, let it exceed the axis or surface an out-of-range badge. Clamping to 100% and coloring green hides anomalies. Dashboard design must prioritize **truthful data**.

## 23. Diagnostic runbook: unexpected results after clamp, round, or predict

### 23.1. Root-cause lookup table

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `clamp(v,100,0)` returns empty | `min > max` | Swap bounds, verify parameter sources |
| `clamp_min(v,0)` returns empty | `v` has no series, is stale, or is a histogram | Run raw `v`, check `up` and sample types |
| Raw ratio is 1.25 yet panel stays 1 | `clamp_max(...,1)` hides anomaly | Add raw panel and `v>1` alert |
| Valid >1 value clipped by clamp | Metric is CPU cores, not fraction | Check HELP/TYPE, units, and core counts |
| `ceil(2.01)` requests 3 workers, autoscaler flaps | Rounding too jumpy; lacks stabilization | Check horizon, cooldown, queueing model |
| `floor(-2.6)=-3` instead of -2 | Floor moves toward negative infinity | Distinguish from truncation toward zero |
| `round(0.05,0.1)` edge unpredictability | Tie-up behavior + floating-point precision | Inspect raw doubles and precision needs |
| `round(error_ratio,0.01)` flips alert state | Alert evaluates rounded output | Use raw ratio for thresholds |
| `predict_linear` returns no series | Fewer than two float samples, bad labels, stale target | `count_over_time`, `up`, raw Gauge |
| Forecast negative despite positive raw avail | Regression line crosses 0 before horizon | Inspect slope, fit window, forecast, and raw |
| Forecast always 0 | Wrapped in `clamp_min` or clamped at exporter | Query raw forecast, inspect instrumentation |
| Forecast `NaN` | Window contains Infinity; invalid inputs | Inspect samples/labels, filter bad sources |
| Forecast jumps wildly after log cleanup | Cleanup broke linear trend | Compare pre/post cleanup windows, check events |
| Forecast lingers right after exporter stops | Range still holds historical samples | Check raw instant value, `up`, metric presence |
| Forecast climbs forever on Counter | Wrong metric type used for regression | Switch to Gauge or suitable `rate(Counter)` |
| `double_exponential_smoothing` throws unknown function | Experimental flag off or different version | Check version docs; do not toggle lightly |
| Histograms passed to clamp vanish | Function processes float samples only | Use histogram-specific functions first |
| Two forecast panels disagree | Differing datasource, resolution, step, or offset | Compare query, time range, raw samples, downsampling |
| Forecast alert stays silent when exporter dies | Empty input vector skips comparison | Separate `up`, expected inventory, missing-metric alerts |
| Real disk fills despite clean forecast | Missed spike, wrong mountpoint, non-linear trend | Check raw low-space threshold, kernel/host, device |

### 23.2. Incident verification workflow

**Step 1 — Verify inputs:** does the raw metric expression return data, and is `up` 1, 0, or empty? Inspect endpoint source, metric type, and labels before rewriting queries.

**Step 2 — Verify units:** bytes, GiB, seconds, seconds/second, cores, fraction, or percentage? Using `t=4` instead of `4*3600` is a unit bug.

**Step 3 — Strip transformations:** temporarily remove `clamp`, `ceil`, `floor`, and `round` to compare raw values. Never accept a "pretty" number when raw data violates its contract.

**Step 4 — Check time span:** `predict_linear(G[6h],t)` needs 6 hours of coverage; check retention, series continuity, restarts, scrape failures, outages, cleanups, and evaluation time.

**Step 5 — Inspect slope:** compare `deriv(G[6h])` against the raw Gauge. If the slope is unstable or meaningless, linear forecasting causes false alerts.

**Step 6 — Check series identity:** are multiple mounts, instances, or jobs merged, HA streams un-deduplicated, or `device/mountpoint/service/cluster` labels mismatched?

**Step 7 — Compare horizons:** test 1-hour, 4-hour, and 24-hour forecasts over the same window, and compare 1h vs 6h windows; sharp divergence signals **non-linear** data.

**Step 8 — Align with operations:** who acts when storage runs out, is alert lead time sufficient, and is an independent raw low-space threshold in place?

**Step 9 — Test alerts and No data:** run `promtool check rules`, test rule evaluation, and validate downward trends, upward trends, empty metrics, target DOWN, and deployment label changes.

**Step 10 — Close the incident:** document root cause, raw and derived queries, intervals, Prometheus version, instrumentation/rule fixes, and regression cases—never stop at changing panel colors or units.

### 23.3. Querying PromQL via HTTP API

Once lab Prometheus is running, query safely from the host:

```bash
curl -fsSG \
  --data-urlencode 'query=clamp(demo_cpu_ratio{job="demo-functions"},0,1)' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=predict_linear(demo_free_bytes{job="demo-functions"}[2m],3600)' \
  'http://127.0.0.1:9090/api/v1/query'
```

Check `status` in the JSON response; if `success`, inspect `data.resultType`, `data.result`, labels, and sample values. A JSON response with `status="error"` is still JSON, not a successful evaluation. On empty results, distinguish **valid query matching no series** from **parse errors** caused by syntax or version mismatches.

For historical spans, `/api/v1/query_range` evaluates the expression across timestamps spaced by `step`. It **does not create extra scrape samples**; at each step, forecasting uses history up to that step, producing a timeline of the forecasts the system would have emitted at each timestamp.

### 23.4. Cleaning up the lab

When finished testing queries:

```bash
docker compose down
```

This stops and removes project containers without deleting named volumes unless `--volumes` is added. Never delete production TSDB data to work around bad forecasts; forecasting lives in the query layer, so fix metric types, labels, models, or data sources accordingly.

## 24. Practice exercises and answers

### Exercise 1 — Using clamp

A ratio Gauge emits `x=-0.1`, `x=0.3`, `x=1.4`. Compute `clamp(x,0,1)`.

**Answer:** **0**, **0.3**, and **1** respectively. Original values -0.1 and 1.4 remain evidence of contract violations if the metric is defined over [0,1]. Clamping does not repair source data.

### Exercise 2 — Min greater than max

What does `clamp(cpu_ratio, 1, 0)` return in current Prometheus?

**Answer:** an **empty vector** because lower bound exceeds upper bound. Prometheus does not swap bounds or default everything to 0.

### Exercise 3 — Comparing clamp against alerts

Why can't `clamp_max(cpu_ratio,1) > 1` detect `cpu_ratio=1.2`?

**Answer:** `clamp_max` lowers any value >1 to 1 before the comparison runs. Alerts must query raw `cpu_ratio>1`, reserving clamped expressions for justifiable display needs.

### Exercise 4 — Negatives and floor/ceil

Compute `floor(-1.3)` and `ceil(-1.3)`.

**Answer:** `floor(-1.3)=-2`, `ceil(-1.3)=-1`. Floor moves toward negative infinity; ceil moves toward positive infinity.

### Exercise 5 — Integer capacity

A validated capacity formula returns `2.01` workers, and fractional workers cannot run. Should you use `ceil` or `round` if the goal is **never provisioning less than estimated demand**?

**Answer:** `ceil(2.01)=3`. `round(2.01)=2` under-provisions under that assumption. Real autoscalers still require stabilization and resource bounds.

### Exercise 6 — Midpoint ties

What do `round(2.5)` and `round(-1.5)` return?

**Answer:** `round(2.5)=3` and `round(-1.5)=-1` under Prometheus's **tie rounds up** rule. Do not assume banker's rounding from other libraries.

### Exercise 7 — Multiples of 0.5

What are `round(2.2,0.5)` and `round(-2.6,0.5)`?

**Answer:** `2.0` and `-2.5`. The step argument sets the **nearest multiple**, not decimal places.

### Exercise 8 — Window and horizon

Is `predict_linear(node_filesystem_avail_bytes[6h], 4)` forecasting 4 hours or 4 seconds ahead? Fix it for 4 hours.

**Answer:** **4 seconds**. Fix:

```promql
predict_linear(node_filesystem_avail_bytes[6h], 4 * 3600)
```

`[6h]` is historical lookback; `4*3600` is the forecast horizon. Neither replaces the other.

### Exercise 9 — Reading negative forecasts

Predicted available space in 4 hours is `-3 GiB`. Will a "negative disk" exist?

**Answer:** no. Linear extrapolation crosses 0, so a negative value signals **risk of running out before the horizon** if the trend persists. Check current level, slope, and workload; never apply `<0` alerts to forecasts already clamped to 0.

### Exercise 10 — Counter vs Gauge

An engineer uses `predict_linear(http_requests_total[1h],3600)` to forecast traffic an hour ahead. What is wrong?

**Answer:** Counters accumulate monotonically and reset; forecasting cumulative totals does not produce an operationally meaningful **traffic rate** forecast. Use `rate(Counter[5m])` for requests/second and pick an appropriate model/metric for rate forecasting, verifying window behavior and noise on derived Gauges.

### Exercise 11 — Why are two samples required?

A new Pod has only one sample `queue_depth=100` in `[10m]`. Does `predict_linear(queue_depth[10m],600)` give a reliable result?

**Answer:** insufficient data to fit a line; the function cannot forecast from one float sample. Never replace empty outputs with 0; inspect scrape availability, sample age, and wait for enough samples.

### Exercise 12 — Forecasting across broken linearity

A volume gets log-cleaned nightly, so `avail_bytes` drops all day then jumps up at 23:00. Is a `[24h]` linear forecast reliable?

**Answer:** likely wrong because **periodic cleanups** break single-line linearity. Pick a window covering the active growth segment, pair with raw low-threshold alerts, and account for cleanup schedules; for seasonal forecasts, use dedicated forecasting outside PromQL.

### Exercise 13 — Gating to avoid noisy forecasts

Why should an alert combine `predict_linear(avail[6h],14400)<0` with `deriv(avail[6h])<0`?

**Answer:** it restricts firing to series whose forecast is below 0 **and** whose slope points downward. Still, both evaluate **the exact same history**, not two independent validations of model accuracy. Pair with raw available thresholds and matching labels.

### Exercise 14 — Smoothing function

Someone replaces `predict_linear(avail[6h],3600)` with `double_exponential_smoothing(avail[6h],0.2,0.1)` claiming it still forecasts 1 hour ahead. Is that right?

**Answer:** **no**. 0.2 is the smoothing factor and 0.1 is the trend factor, not a horizon. The function returns a smoothed value and furthermore requires the **experimental feature flag** per current docs.

### Exercise 15 — "No data" from native histograms

A native histogram metric is passed directly to `round(metric)` and returns empty. Can you conclude the target is DOWN?

**Answer:** no. `round` ignores histogram samples, leaving no float input. Check raw metric/histogram type, `up`, and extract float statistics first if display rounding is needed.

### Exercise 16 — False alerts from rounding

The error threshold is 5%. Raw error ratio is 4.96%. A dashboard rounds to one decimal place and shows 5.0%. Should an alert fire because >=5.0%?

**Answer:** not on the **rounded** figure alone. Under a raw error ratio ≥ 5% policy, 4.96% remains below threshold. Keep raw expressions in alerts and reserve rounded ratios for presentation.

### Exercise 17 — Forecast with missing series

A target disappears from discovery, so `predict_linear(avail[6h],3600)` stops producing output once window samples age out. The `<0` forecast alert does not fire. Is disk capacity safe?

**Answer:** **no**. Without series, the comparison gets no input and triggers nothing. Maintain `up`, expected inventory, and metric-presence alerts to distinguish lost telemetry from positive forecasts.

### Exercise 18 — Different metrics have different units

A chart plots `round(rate(container_cpu_usage_seconds_total[5m]),0.1)` labeled "CPU percent". What is wrong?

**Answer:** `rate` on a CPU-time Counter gives **CPU cores** (CPU-seconds/second), not percent. It might show `0.8 cores`; computing % requires dividing by a valid denominator like CPU quota cores or capacity with verified labels, rather than rounding/scaling blindly.

### Exercise 19 — Forecasting a service total across Gauges

Someone writes `predict_linear(sum by(service)(queue_depth)[30m], 600)`. Is this valid PromQL?

**Answer:** invalid placement of a range selector on an aggregation. To forecast the historical **service sum**, use a subquery:

```promql
predict_linear(
  (
    sum by (service) (queue_depth)
  )[30m:30s],
  600
)
```

Verify query cost, service labels, duplicate targets, and data-gap handling.

### Exercise 20 — Designing the most critical panels

You need to display "predicted capacity 4 hours ahead" in Grafana. Which two or three panels prevent misinterpretation?

**Suggested answer:** (1) **raw available bytes** by mountpoint; (2) **unclamped 4-hour forecast** so crossings below 0 stay visible; (3) **telemetry health** `up` and/or a no-data check. Optionally include `deriv` slope so engineers can judge the trend. State units and lookback windows clearly in panel titles.

## 25. Deployment checklist and references

### Pre-production checklist for clamp, round, and forecasting

- [ ] Metric name, **Counter/Gauge/Histogram type**, and unit verified from the exporter.
- [ ] Confirmed whether the function needs an **instant vector** or **range vector**, and scalar bounds/horizons match expected types.
- [ ] `clamp*` and `ceil/floor/round` handle **float samples** only and do not act on native histograms.
- [ ] Raw metrics remain stored/visible to distinguish abnormal readings from clamped outputs.
- [ ] `clamp(v,min,max)` always satisfies `min ≤ max`; checked `min>max` and NaN/Infinity edge cases.
- [ ] Never used clamp to cover unit mistakes (fraction vs cores, bytes vs GiB, seconds vs hours).
- [ ] Used `ceil` only when **rounding up** is genuinely required, not as a substitute for autoscaler stabilization/cooldown.
- [ ] Handled `floor` properly on **negative numbers**, distinct from truncation.
- [ ] Verified `round(v,to_nearest)` step size, tie-up rules, and required precision.
- [ ] Rounded only **after** computing ratios/aggregations; kept alerts and SLOs on unrounded expressions.
- [ ] Used `predict_linear` on **Gauges with at least two float samples**, never directly on Counters.
- [ ] Specified horizon `t` in **seconds**; `W` is historical lookback, not future duration.
- [ ] Tested multiple windows/horizons and assessed linearity, seasonality, outliers, cleanups, and rolling deploys.
- [ ] Checked `job/instance/device/mountpoint/service` labels to avoid double-summing or forecasting mismatched sources.
- [ ] Understood negative forecasts as **extrapolation past 0**, not negative physical measurements.
- [ ] Forecast alerts evaluate **raw forecasts** with `for`/slope gates, paired with independent low-available alerts.
- [ ] Maintained separate alerts for `up=0`, **missing required metrics while UP**, lost expected targets, and empty forecast inputs.
- [ ] Never used `or vector(0)` to hide telemetry No data or sparse forecasts.
- [ ] For `double_exponential_smoothing`, verified **Prometheus version + experimental feature flag** and avoided confusing smoothing factors with horizons.
- [ ] Validated recording rules with `promtool check rules` and tested logic on representative datasets beyond syntax PASS.
- [ ] Grafana distinguishes raw/derived/forecast clearly via titles, units, legends, and instant/range selection.
- [ ] Runbooks and regression tests cover threshold breaches, negatives, zero traffic, missing series, histograms, counter resets, and infra changes.

### Official documentation

- **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Query basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Operators and vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Prometheus — Native histogram semantics:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus — Metric types:** https://prometheus.io/docs/concepts/metric_types/

PromQL behavior evolves across releases, especially around native histograms and experimental functions. Before deploying queries to production, check the docs for your running Prometheus version and verify against `/api/v1/query` and raw time series. A function existing in **latest** docs does not guarantee your running server supports it.

**Conclusion:** `clamp` bounds how values are presented, `ceil`/`floor`/`round` adjust numerical granularity, and `predict_linear` extrapolates a **Gauge** from history out to a horizon in seconds. None of them validates bad inputs, restores missing labels, refreshes stale samples, or guarantees the future follows a straight line. When combined with **clean metric contracts → type- and unit-safe PromQL → accurate labels → no-data checks → raw alerting → clearly annotated Grafana panels**, clamping, rounding, and forecasting become reliable operational tools for capacity management, rules, and cardinality/performance tuning rather than sources of misleading dashboards.
