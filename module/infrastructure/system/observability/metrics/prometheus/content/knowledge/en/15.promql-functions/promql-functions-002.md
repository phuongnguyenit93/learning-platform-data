# irate and how it differs from rate on rapidly fluctuating data

## Lesson Objectives

This lesson belongs to the **PromQL Functions** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. When Prometheus continuously scrapes Counters from exporters, Spring Boot services, or infrastructure components, we often want to answer two similar-sounding yet **different** questions:

- *Over the past few minutes, what was the average processing rate?*
- *Between the two most recent samples, how sharply is the rate increasing or dropping?*

The `rate()` function fits the first question. The `irate()` function helps observe the second, especially on graphs of rapidly fluctuating Counters. Choosing the wrong function can cause charts to miss spikes, make alerts flap continuously, or make Counter reset investigation confusing.

After this lesson, you will be able to:

1. Accurately describe the **input/output types** and conceptual formulas of `rate(v range-vector)` and `irate(v range-vector)`.
2. Explain why `irate(metric[5m])` **uses only the two most recent samples** in the window rather than averaging over 5 minutes.
3. Analyze differences in spike sensitivity, smoothness, scrape gaps, missing samples, intervals, and query steps.
4. Understand how both handle **Counter resets** and why `rate/irate` must be applied **before aggregating** multiple series.
5. Know when to use `irate` in Grafana and when to prefer `rate` for recording rules, alerting rules, and SLO decisions.
6. Interpret cases involving infrequently changing Counters, Counters after restarts, native histograms, and input vectors with fewer than two samples.
7. Practice with sample data, ready-to-use PromQL queries, API verification methods, and a troubleshooting runbook.

**Focus:** This lesson covers **Counter rates over time**, not measuring Gauge changes, calculating absolute request totals, or covering every range-vector function in PromQL.

## 1. From Counter to per-second rate

A Counter is a cumulative metric: within a source's lifecycle, its value generally only increases; it can decrease when the source **resets**, typically due to an application restart. Example:

```text
# HELP http_requests_total Total processed HTTP requests.
# TYPE http_requests_total counter
http_requests_total{job="api",instance="api-a:8080",code="200"} 1350
http_requests_total{job="api",instance="api-b:8080",code="200"} 2960
```

The value 1,350 does not mean the application is currently handling 1,350 requests/s. It is the cumulative request count of one Counter. To obtain a rate, you must compare values at different timestamps.

Simple example:

| Timestamp | Counter `http_requests_total` |
| --- | ---: |
| 10:00:00 | 100 |
| 10:00:15 | 130 |
| 10:00:30 | 160 |

In each 15-second interval, the Counter increases by 30. The observed rate is:

\[
\frac{130-100}{15}=2\ \text{requests/second}
\]

In practice, Prometheus uses the `rate()` and `irate()` algorithms to calculate rates while accounting for sample timestamps and resets, instead of operators manually subtracting two values at two timestamps.

### Related collection model

```mermaid
flowchart LR
    A["Application / Exporter<br/>Cumulative Counter"] --> B["Prometheus scrape<br/>every 15s"]
    B --> C[("TSDB<br/>samples over time")]
    C --> D["rate(counter[5m])<br/>window average"]
    C --> E["irate(counter[5m])<br/>two most recent samples"]
    D --> F["Recording / alerting<br/>Grafana trends"]
    E --> G["Grafana<br/>instant rate graphs"]
```

A Counter is only useful when its **metric name, labels, and semantics** are stable. If an application exposes a current rate as a Gauge but names it `*_total`, both `rate` and `irate` can misinterpret the data. Before choosing a function, confirm the source is truly a Counter.

## 2. Syntax and result types

Both functions take a **range vector** and return an **instant vector**:

```promql
rate(v range-vector)
irate(v range-vector)
```

Example with an application Counter:

```promql
rate(http_requests_total{job="api"}[5m])
irate(http_requests_total{job="api"}[5m])
```

| Expression part | Meaning |
| --- | --- |
| `http_requests_total` | Counter metric name |
| `{job="api"}` | Selects the job's series |
| `[5m]` | Window to look up samples within 5 minutes before the evaluation timestamp |
| `rate(...)` | Average increase rate per **second**, with reset handling and window boundary extrapolation |
| `irate(...)` | Increase rate per **second** based on the **two most recent samples** in the window, with reset handling |
| Result | Instant vector; each matching series returns one float rate at query time |

With inputs containing `job`, `instance`, and `code` labels, both functions generally preserve those labels to distinguish each series in the output.

A value of `2.5` from either function means **2.5 events/second** under that function's estimation semantics, not 2.5 events occurring across the entire 5-minute window.

### 2.1. `[5m]` is not the chart plotting step

The **range selector** `[5m]` specifies the historical interval within which the function looks for samples. For `irate()`, it only sets the *search range for the two most recent samples*, not an instruction to average over 5 minutes.

The **query step**, such as 15s, 30s, or 1m when Grafana calls `query_range`, sets the **spacing between evaluation timestamps**. At each step, Prometheus reads a dedicated window looking back from that step.

The **scrape interval**, such as 15s, sets the schedule on which the exporter is scraped for metrics. It is distinct from both the range selector and the query step.

### 2.2. A range vector needs at least two samples

`rate` and `irate` cannot estimate a rate for a series if the window contains only **0 or 1 matching sample**. That series normally **produces no result element**, rather than returning a rate of 0.

Example:

```promql
irate(http_requests_total[1s])
```

For a job scraped every 15 seconds, a 1-second window almost never contains two samples, so the result is usually empty. Do not solve this unconditionally with `or vector(0)`: an absent series and a zero rate have different meanings.

## 3. `rate()`: average rate across a window

According to Prometheus documentation, `rate(v)` computes the **per-second average rate of increase** of a Counter in the window, adjusts for resets, and **extrapolates to both ends of the window** to handle scrapes that do not match the boundaries or were missed.

Example:

```promql
rate(http_requests_total{job="api"}[5m])
```

Approximate intuition when a Counter increases steadily without resets and scrapes occur on schedule:

\[
\text{rate}\approx
\frac{\text{Counter increase in window}}{\text{observed time}}
\]

**This is only intuition, not the full algorithm.** Prometheus does not simply take `(last-first)/5m` in all cases: it accounts for resets and applies extrapolation depending on actual spacing between samples and window boundaries. When checking exact values, compare against an actual query at the same evaluation timestamp.

### Why is `rate` usually smoother?

A 5-minute window contains many samples from a steadily growing Counter interspersed with a short spike. `rate` calculates the speed from the variation over **the whole interval**, spreading a brief spike across a larger timespan. The chart reveals load trends instead of overreacting to every small scrape interval.

This works well for:

- Recording rules providing per-minute rates shared across multiple dashboards.
- Alerting rules with stable thresholds and `for` clauses to minimize intermittent firing.
- Traffic or error Counters that change infrequently and have flat periods.
- SLI/SLO analysis, error budget burn rates, or capacity over an appropriately chosen window.

**Trade-off:** A very short spike can be flattened out; `rate` over an overly long window can hide transient changes. This is an intentional trade-off when stable signals are needed.

### How is `increase` related?

`increase(counter[5m])` represents the estimated increase within the window. Per Prometheus, it is semantically equivalent to `rate(counter[5m])` multiplied by the number of seconds in the window. `rate` is generally recommended in recording rules so results stay in consistent **per-second** units; `increase` is suited when expressing how many events grew within a period for reporting purposes.

```promql
rate(http_requests_total[5m])
increase(http_requests_total[5m])
```

Do not expect `increase` to always be an integer: boundary extrapolation can produce fractional values even when the underlying Counter increments by integers.

## 4. `irate()`: rate based on the two most recent samples

`irate(v)` computes the **per-second instant rate of increase** based on the **two most recent samples** in the window. It also detects Counter resets between those two samples.

Example:

```promql
irate(http_requests_total{job="api"}[5m])
```

In the case of two float samples with no reset:

\[
\text{irate}=\frac{c_{\text{latest}}-c_{\text{previous}}}
{t_{\text{latest}}-t_{\text{previous}}}
\]

Time is calculated in **seconds** from the actual timestamps of the two samples, not necessarily equal to the configured `scrape_interval` if a scrape was delayed or missed.

### Single-timestamp example

Suppose a Counter has:

| Time | Value |
| --- | ---: |
| 10:04:00 | 1,000 |
| 10:04:15 | 1,015 |
| 10:04:30 | 1,030 |
| 10:04:45 | 1,045 |
| 10:05:00 | 1,120 |

At 10:05:00, the two newest samples are 1,045 and 1,120, 15 seconds apart:

\[
\text{irate}=\frac{1120-1045}{15}=\boxed{5\ \text{requests/second}}
\]

`irate(metric[5m])` returns a rate of **5/s** at this timestamp, provided all five samples belong to the same series and no reset requires adjustment. Even though `[5m]` is written, the 5/s value comes from **the last 15 seconds**.

### Why is `irate` sensitive to rapid fluctuations?

If load is 1 request/s most of the time, but jumps to 5 requests/s in the last 15 seconds, `irate` immediately reflects the newest interval. `rate[5m]` is still influenced by earlier intervals, producing a lower average result.

`irate` is well suited for **observing fluctuations** of fast-moving Counters in Grafana, especially when inspecting brief spikes, post-rollout changes, or burst distributions in network/HTTP systems.

**Do not confuse "instant" with continuous measurement:** multiple ups and downs can occur between two scrapes, yet `irate` only knows **the Counter increase between the two samples**. If scraping every 30 seconds, `irate` does not know exactly which second within those 30 seconds events happened.

### Increasing `[5m]` to `[30m]` does not smooth `irate`

```promql
irate(http_requests_total[5m])
irate(http_requests_total[30m])
```

When the **last two samples** lie inside both windows, both expressions use **the exact same two samples** and usually return the same rate. A larger window only helps find two samples when scrapes are sparse or missing, and risks basing the calculation on **two stale samples**.

This is a fundamental difference from:

```promql
rate(http_requests_total[5m])
rate(http_requests_total[30m])
```

With `rate`, changing the window changes the data used to compute the average rate, smoothness, and reaction delay.

## 5. Comparison table of `rate` and `irate`

| Criterion | `rate(counter[5m])` | `irate(counter[5m])` |
| --- | --- | --- |
| Purpose | Average rate of increase/second | Increase rate from the two newest samples/second |
| Data used | Suitable samples in the window | **Last two samples** in the window |
| Counter reset | Automatically adjusted | Automatically adjusted for the two samples used |
| Boundary extrapolation | Yes, per Prometheus rules | Does not extrapolate over the whole window like `rate` |
| Bursty traffic | Smoother, spikes usually lower | More sensitive, shows spikes between two scrapes |
| Low/sparse traffic | Usually more stable | Prone to 0 alternating with narrow spikes |
| Effect of widening window | Changes average level and smoothness | Does not smooth; mainly widens search range for two samples |
| Alerts with `for` | **Usually preferred** | Prone to flapping/resetting `for` due to fast swings |
| Recording rules for long-term metrics | **Usually preferred** | Choose only when latest-pair rate semantics are specifically required |
| Detailed chart during volatile load | May smooth over brief spikes | **Useful**, if query step is fine enough |
| Data requirement | At least two samples in window | At least two samples in window |
| Output unit | Counter units/second | Counter units/second |
| Suitable input | Counter (float/native histogram) | Counter (float/native histogram) |

Neither function is universally "more accurate". They measure **two different concepts of rate** and answer different operational questions.

## 6. Illustrating a spike on a sequence of samples

Suppose scrapes occur every 15 seconds, the Counter rises steadily by 15 requests/scrape (1/s), then surges by 75 requests in one interval (5/s), then returns to 15 requests/scrape:

| Time offset | Counter | Increase since previous sample | Latest sample-pair rate |
| --- | ---: | ---: | ---: |
| 0s | 100 | — | — |
| 15s | 115 | +15 | 1/s |
| 30s | 130 | +15 | 1/s |
| 45s | 145 | +15 | 1/s |
| 60s | 220 | **+75** | **5/s** |
| 75s | 235 | +15 | 1/s |
| 90s | 250 | +15 | 1/s |

```mermaid
flowchart LR
  A["0–45s<br/>rate ≈ 1/s"] --> B["45–60s<br/>burst ≈ 5/s"]
  B --> C["60–90s<br/>rate ≈ 1/s"]
  A -.-> D["rate [1m]<br/>combines multiple samples"]
  B -.-> D
  C -.-> D
  B --> E["irate at t=60s<br/>5/s"]
  C --> F["irate at t=90s<br/>1/s"]
```

**At t = 60s:** `irate` uses the pair (45s,60s), returning 5/s.

**At t = 90s:** `irate` uses the pair (75s,90s), returning 1/s. However, the 1-minute window ending at 90s still contains samples around the spike, so `rate(counter[1m])` can still be above 1/s. The exact `rate` value also depends on sample selection rules and boundary extrapolation; do not compute it rigidly as `(last-first)/60`.

**Important boundary detail:** For a range selector, the interval is **open on the left and closed on the right**: at time t, the `[1m]` window corresponds to (t−60s, t]. A sample exactly on the left boundary is excluded. For example, at t=90s, the t=30s sample is not in the window; only samples after 30s through 90s are considered.

For very brief spikes occurring *between two scrapes*, neither function can distinguish internal sub-interval behavior. `irate` is more sensitive to **the increase between two samples**, not a measurement of every continuous fluctuation in the system.

## 7. Scrape interval, range selector, and query step

To interpret graphs accurately, separate three "clocks":

| Parameter | Example | What it changes |
| --- | --- | --- |
| `scrape_interval` | 15s | How often Prometheus collects the Counter from the target |
| Range selector | `[5m]` | Historical span of samples passed to the function |
| Query step | 30s | Spacing between timestamps at which the expression is evaluated when plotting a range query |
| `evaluation_interval` | 30s | How often Prometheus evaluates recording/alerting rules |
| Grafana refresh | 10s | Schedule on which the dashboard reloads data; **does not create extra scrape samples** |

### 7.1. If scraping every 15s but query step is 1m

Suppose the `irate` speed hits 5/s at t=60s and returns to 1/s at t=75s. If Grafana evaluates the expression every 1 minute and evaluation points miss the spike segment, the chart **can miss the spike completely**, even though raw data was scraped.

This is a form of **aliasing**: variation occurs faster than graph resolution. Choose an appropriate `min interval`/step if you want to observe short-term rates. Still, increasing points on a chart does not invent data between scrapes; time granularity remains bounded by the scrape interval.

### 7.2. If scrapes are delayed or samples are missed

Suppose the newest sample is at t=75s and the prior sample is at t=45s (t=60s was missed). `irate` uses the **actual 30 seconds** between the two timestamps. It does not assume a 15s spacing.

Counter increase = 60, interval 30 seconds:

\[
\text{irate} = 60/30 = 2\ \text{requests/second}
\]

This does not prove real traffic stayed steady at 2/s throughout the 30 seconds. It is solely the net increase between the two collections.

### 7.3. Choosing a window sufficient for two samples with room for jitter

If `scrape_interval=15s`, `[15s]` can easily hold only one sample or none due to window boundaries and jitter. Choose a range of **several times the scrape interval** to reduce the chance of lacking two samples, such as `[1m]` or `[5m]` depending on the goal.

There is no fixed optimal window for every job. With a 60s scrape, a 1m window is generally unreliable for `rate/irate` due to missing-two-samples risk. Conversely, using `irate[30m]` just to guarantee two samples can mask the fact that a target actually stopped scraping minutes ago.

### 7.4. Grafana and `$__rate_interval`

In dashboards using Prometheus, Grafana often provides the `$__rate_interval` variable derived from panel resolution and scrape interval. It helps pick a **range selector long enough for rate computation** in many cases.

Example:

```promql
rate(http_requests_total{job="api"}[$__rate_interval])
irate(http_requests_total{job="api"}[$__rate_interval])
```

This is a **Grafana variable syntax**, not pure PromQL understood directly by the Prometheus expression browser. When used with `irate`, even if `$__rate_interval` expands the range, the function still uses only the two newest samples. Thus `$__rate_interval` helps avoid "fewer than two samples" but **does not smooth irate**.

If you need a stable 5-minute average for alerting, explicitly write `rate(counter[5m])` in the rule instead of relying on dashboard variables.

## 8. Counter reset: both functions handle it, but with different scope

A Counter can drop when a process restarts. This is a **valid** situation, not evidence of a broken Counter:

| Timestamp | Counter Value | Interpretation |
| --- | ---: | --- |
| t = 0s | 890 | Running normally |
| t = 15s | 910 | Increased by 20 |
| t = 30s | 4 | Process restarted, Counter returned to 0 then increased to 4 |
| t = 45s | 20 | Increased by another 16 |

Calculating `(20-890)/45` would yield a negative rate, meaningless for a Counter. Prometheus interprets a decrease as a **counter reset signal** and adjusts the rate accordingly.

### 8.1. `irate` when the newest pair contains a reset

At t = 30s, the newest pair is (910, 4). Since the Counter decreased, `irate()` treats it as a reset and uses the observed post-reset increase. In this example, the estimated rate is:

\[
\frac{4}{15}\approx 0.267\ \text{events/second}
\]

**Observability caveat:** If a process resets and increments multiple times **between two scrapes**, Prometheus cannot know every event lost in the unobserved gap. Reset correction relies strictly on collected samples; `irate` cannot reconstruct history that occurred between scrapes.

At t = 45s, the pair (4,20) has no reset and `irate=(20-4)/15≈1.067/s`.

### 8.2. `rate` checks for resets across the entire window

`rate(counter[5m])` reads multiple samples in the window; it calculates the increase adjusted for observed reset drops and applies boundary extrapolation when needed.

Consequently, `rate` is usually more stable for tracking Counters across unsynchronized restarts of multiple instances. However, if a job restarts frequently due to crashes, `rate` must not be used to **hide restarts**. Monitor uptime/start-time metrics, `up`, and `resets(counter[...])` alongside it where appropriate.

Example:

```promql
resets(http_requests_total{job="api"}[1h])
```

`resets` counts the number of counter resets **detected across the samples** in a 1-hour window. It is not guaranteed to count every real restart, especially if the application restarts multiple times between two scrapes.

### 8.3. When a decrease is not a real reset

For example, a system exposes "pending jobs count" as a Gauge but names it `jobs_total`, or an exporter inconsistently sums Counters from multiple backends. When the value drops, `rate/irate` can interpret it as a reset and produce false spikes.

**Fix at the source:** use a Gauge for queue depth, a Counter for cumulative events with clear resets, and maintain a stable label set. Choose between `irate` and `rate` only after **Counter semantics** are sound.

## 9. Always compute `rate/irate` before `sum`

A classic mistake is aggregating Counters across multiple instances before computing the rate. If instances restart at different times, the summed Counter can fluctuate inconsistently with individual source resets.

**Correct:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)

sum by (job) (
  irate(http_requests_total{job="api"}[5m])
)
```

Each Counter is reset-adjusted **on its original series** before rates across instances are summed.

**Conceptually wrong:**

```promql
rate(
  sum by (job) (http_requests_total{job="api"})[5m]
)
```

The syntax above is **not directly valid in PromQL** because a range selector `[5m]` after an aggregation expression is not a range selector on a vector selector; turning an expression into a range vector requires a **subquery**. Yet even when rewritten validly with a subquery, it remains the **wrong order regarding reset semantics**.

Example of syntactically valid PromQL that you should usually **not use** for multi-instance Counters:

```promql
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:15s]
)
```

Here the Counters of the instances are summed first before running `rate` on the summed sequence, meaning one instance's reset can be masked by growth in others, and an instance appearing or disappearing can be misread as a group-wide reset.

Therefore, keep the rule:

```text
rate(each Counter)  → sum(rates)
irate(each Counter) → sum(rates)
```

This rule also applies when grouping by `service`, `code`, `route`, `namespace`, `cluster`, or other labels. Example:

```promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)

sum by (service, route) (
  irate(http_requests_total{job="checkout"}[5m])
)
```

**Investigation cost:** When a service-wide aggregation shows a rate spike, inspect **per-instance** graphs before concluding the entire system is overloaded. Labels like `instance`, `pod`, or `route` retained in the function output help pinpoint the source of the spike.

## 10. Why is `irate` unsuitable for most alerts with `for`?

Suppose a team wants to alert when the HTTP error rate exceeds 10 requests/s continuously for 5 minutes. A hasty choice:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiErrorsFast
        expr: |
          sum(irate(http_requests_total{
            job="api",code=~"5.."
          }[5m])) > 10
        for: 5m
```

Because `irate` relies only on the two most recent scrapes, the result can jump from 15/s to 2/s and back to 20/s, even when the sustained average error rate is severe.

Whenever a single rule evaluation drops below the threshold, the alert condition stops holding continuously, causing `for: 5m` to reset its timer. The alert threshold flaps and fires late or fails to fire as expected.

**Recommended approach for stable alerts:**

```yaml
groups:
  - name: api-alerts
    interval: 30s
    rules:
      - alert: ApiErrorRateHigh
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="api",code=~"5.."
            }[5m])
          ) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx rate for {{ $labels.service }}"
```

**Conditions:** This example assumes the metric has `service` and `code` labels. If your exporter/Spring Boot uses `status` or different labels, adjust the selector based on actual metrics. Here `10` means 10 errors/second **averaged over a 5-minute window**, not 10 errors total.

### 10.1. `for` is not the window of `rate()`

The two durations play different roles:

- `rate(metric[5m])`: uses samples from **5 minutes of history** to calculate the average rate at each evaluation.
- `for: 5m`: requires the alert expression to remain continuously true for **at least 5 minutes** according to the rule evaluation schedule.

Thus, an alert with `rate[5m]` and `for: 5m` is not simply "summarizing the exact prior 10 minutes". It evaluates a condition over a **sequence of overlapping windows** across time.

### 10.2. When you still want to detect very fast spikes

If the goal is to detect an error burst within one minute, you can design an alert using `rate(...[1m])` or `increase(...[1m])` with suitable thresholds and evaluation timing, paired with a steadier alert on a longer window. This makes the alert more sensitive, so validate over time to keep false positives in check.

Illustrative fast-signal example:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[1m])
) > 30
```

However, if the scrape interval is 60s, a `[1m]` window lacks enough reliable samples. Choose a range matched to your scrape schedule and detection-latency goal.

**Operational conclusion:** `irate` is useful for graphs investigating rapid changes; **`rate` is generally better for alerts, recording rules, and critical thresholds**. This is a practical recommendation from the official Prometheus documentation, not a parser constraint.

## 11. Recording rules and dashboards: defining the semantic contract

### 11.1. Recording rules should prefer `rate` for long-term reuse

```yaml
groups:
  - name: api-traffic-recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="api",code=~"5.."
            }[5m])
          )
```

Per-second rates become time series with consistent names and labels, convenient for dashboards, alerting, and analytical queries. Recording rules also increase the number of series in TSDB; create them only when they genuinely reduce repeated query cost or provide a shared metric contract.

If a team wants to create a recording rule named `service:http_requests:irate5m`, document clearly that **`5m` is only the search window for the two newest samples**. That suffix can easily be misread as a 5-minute average; consider naming it to indicate *last-pair rate* or using `irate` directly in panels.

### 11.2. Comparing two charts in Grafana

For the same Counter and filter:

**Panel A — stable average:**

```promql
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

**Panel B — rate between the two newest samples:**

```promql
sum by (service) (
  irate(http_requests_total{job="api"}[$__rate_interval])
)
```

Configure both panels with the same time range and `requests/second` axis. To see brief spikes, lower the Grafana query step to match the scrape interval; do not expect a 10-minute step to capture 15-second peaks.

**Do not apply the same threshold to both panels and claim one panel is "wrong":** they measure different things. Panel A staying at 2/s while Panel B peaks at 25/s in one scrape interval is completely expected when traffic is bursty.

### 11.3. Infrequently changing Counters and the "spikiness" of irate

Suppose a job records 1 error every few minutes and is scraped every 15 seconds:

- Across many consecutive intervals, the Counter does not increase: `irate≈0`.
- In the interval right after an error, the Counter increments by 1: `irate≈1/15 ≈0.067 errors/s`.
- In the subsequent interval with no errors: `irate≈0`.

The chart typically shows thin spikes. `rate(metric[5m])` distributes the event over the window, producing a low, steadier trend, such as roughly **one error per several minutes**. It is better suited for thresholding long-term error rates. If you need to display the **total number of errors**, use `increase(metric[...])` rather than treating `irate` values as event counts.

## 12. Sparse scrapes, missing samples, and stale data

`irate` **requires two samples in the range**, yet that alone does not guarantee those two samples are recent enough to represent **current** load.

### 12.1. Two old samples still sitting in a large window

Suppose Prometheus scraped a Counter at 10:00:00 and 10:00:15, then the exporter lost connectivity. If queried at 10:04:30 with a `[5m]` window and those two samples still sit in the window, `irate` may estimate a rate from **two old samples** depending on how series/staleness are represented and stored.

This does not mean the exporter was active at 10:04:30. When a target remains active and scrapes fail, `up` is usually 0. If the target was removed from discovery, `up` may not exist in an instant query. Therefore, check **freshness** separately rather than relying solely on the `irate` line.

An investigative expression:

```promql
time() - timestamp(http_requests_total{job="api"})
```

For an active Counter sample, it yields the **age of the selected sample** in seconds; if the series has disappeared/gone stale from the instant vector, the expression may also be empty. To inspect historical data inside a range selector, `timestamp(last_over_time(metric[5m]))` can be considered in versions supporting those functions, though its result does not replace scrape status.

### 12.2. Distinguishing zero from No data

| Symptom | Possible explanation |
| --- | --- |
| `irate=0` | Last two Counter samples are equal; no increase recorded between those two scrapes |
| `rate=0` | No Counter increase observed across the samples used in the window |
| No result from `irate` | Fewer than two samples, missing/invalid series, or unsupported mixed sample types |
| `up=0` | Prometheus knows the target, but scrape failed |
| No `up` for target | Target removed from discovery, stale, or job never created |
| `resets(counter[1h])>0` | Observed reset in Counter data |

A single failed scrape does not mean **every** series in `rate[5m]` or `irate[5m]` immediately vanishes: historical samples can still remain within the window.

### 12.3. Checking sample completeness

When results look unexpected, run:

```promql
count_over_time(http_requests_total{job="api"}[5m])
```

It returns the count of float samples per series over 5 minutes. For native histograms, check sample types and histogram-specific functions; `count_over_time` counts both float and histogram samples per current documentation.

To check whether at least two samples exist:

```promql
count_over_time(http_requests_total{job="api"}[5m]) >= 2
```

Note that the default `>=2` comparison **filters out** series that fail the condition rather than generating a 0 sample for them. Having no input series also yields an empty vector; inspect the target source separately when needed.

Check `scrape_duration_seconds`, `scrape_samples_scraped`, and `up` to verify data is collected evenly. In multi-instance setups, keep `job`/`instance` labels when investigating before aggregating across the whole service.

## 13. `rate` and `irate` on classic histograms and native histograms

This lesson focuses mainly on float Counters, though modern Prometheus setups can use **classic histograms** and **native histograms**.

### 13.1. Classic histogram: `_bucket`, `_count`, and `_sum` are float series

A classic histogram has multiple Counter components:

```text
http_request_duration_seconds_bucket{le="0.1",route="/api"} 400
http_request_duration_seconds_bucket{le="0.5",route="/api"} 920
http_request_duration_seconds_bucket{le="+Inf",route="/api"} 1000
http_request_duration_seconds_count{route="/api"} 1000
http_request_duration_seconds_sum{route="/api"} 187.5
```

Each `_bucket` and `_count` is a float Counter suitable for `rate`/`irate`. For stable p95 latency, normally use:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

For charts inspecting instantaneous shifts in distribution, you **can** try:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    irate(http_request_duration_seconds_bucket[5m])
  )
)
```

However, the second query is prone to jitter when few observations occur in the last two scrapes; quantiles over sparse data are usually unreliable for SLO thresholds. For classic histograms, retain the `le` label during aggregation so `histogram_quantile` can identify bucket boundaries.

**Note:** `_sum` in a histogram has Counter semantics only when observed values are non-negative, such as request duration. If a histogram records quantities that can be negative, `_sum` can decrease and should not be treated as a standard Counter.

### 13.2. Native histogram: functions operate on histogram components

For a **native histogram Counter**, `rate` computes the increase rate of the histogram components over the window, while `irate` uses the **two most recent histogram samples** to compute the corresponding rate.

Example extracting the observation rate from a native histogram:

```promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
```

Or a chart sensitive to the latest scrape interval:

```promql
histogram_count(
  irate(http_request_duration_seconds[5m])
)
```

The output of `histogram_count(...)` is a float instant vector in **observations/second**, if the input metric is genuinely a native histogram Counter. Do not pass classic `*_bucket` float series directly into this function expecting a histogram object.

### 13.3. Mixing float and native histogram samples

A situation that arises when upgrading instrumentation or changing exposition protocols:

- With `rate()`, if a range element contains **both float and native histogram samples** in the window, that element may be dropped along with a **warn-level annotation**.
- With `irate()`, only the **last two samples** must share the same type (both float or both histogram). If one is float and one is histogram, the element is dropped with a warn-level annotation.
- When histogram schemas are incompatible, conversion or reset rules may trigger warnings or cause data not to be processed as expected; check versions and documentation.

If series vanish right after rolling out a Micrometer/Prometheus upgrade to native histograms, inspect the query API for **warnings/infos** and compare sample types rather than only adjusting `[5m]`.

## 14. When to use `irate` vs `rate`: decision matrix

| Need | Recommended choice | Why |
| --- | --- | --- |
| Detailed traffic graph within minutes | `irate`, cross-checked with `rate` | Sensitive to rises/drops between two scrapes |
| Stable service-wide request rate chart | `rate` | Smooths brief fluctuations |
| HTTP error alerts over 5–15 minutes | **`rate`** | Limits flapping, works well with `for` |
| Shared recording rules for Grafana/alerts | **`rate`** | Stable unit/semantics, easy to share |
| SLO error budget burn rate | **`rate`** over designed windows | Measures error rate over meaningful intervals |
| Counter incrementing once every few minutes | `rate` or `increase` | `irate` produces sparse isolated spikes |
| Analyzing short post-rollout bursts | `irate` alongside `rate` | Compares newest swings against average baseline |
| Total events increased over 1 hour | `increase` | Avoids mislabeling per-second rate as "event count" |
| Increase/decrease of a Gauge | `delta`, `deriv`, or direct Gauge | Do not use `irate` as if it were a Counter |
| Verifying exporter is still alive | `up`, health/freshness | Do not rely solely on rate lines |
| Stable native histogram p95 | `histogram_quantile` after `rate` | Avoids two-sample jitter |
| Alert very sensitive to multi-scrape spikes | Usually short-window validated `rate` | Still requires a noise/false-alert strategy |

This matrix offers default guidance; depending on Counter type, scrape cadence, and specific SLO goals, teams may tune window lengths, thresholds, and rule intervals after measuring actual results.

## 15. Lab: generating synthetic burst traffic to compare in Prometheus

This lab simulates a service whose Counter increases slowly most of the time but **increments very rapidly during short bursts**. We use the **Python client library** to expose Prometheus metrics, configure scraping for a target, and directly compare the two functions' outputs.

**Prerequisites:** Python 3, ability to install `prometheus-client`, and a Prometheus instance for testing. All commands are **hands-on instructions**; this documentation does not assume the lab has already been executed.

### 15.1. Create the HTTP metrics endpoint

Install the library in a virtual environment or lab Python setup:

```bash
python -m pip install prometheus-client
```

Create `burst_lab.py`:

```python
import time
from prometheus_client import Counter, Gauge, start_http_server

BURST_REQUESTS = Counter(
    "demo_burst_requests_total",
    "Synthetic requests processed since process start.",
    ["traffic"],
)
BURST_PHASE = Gauge(
    "demo_burst_active",
    "Whether the synthetic workload is in the burst phase.",
)

def main():
    start_http_server(8002, addr="127.0.0.1")
    started = time.monotonic()

    print("Metrics: http://127.0.0.1:8002/metrics")
    print("Workload: base ~1 event/s, burst ~20 events/s for 8s each 60s")

    while True:
        phase = int(time.monotonic() - started) % 60
        in_burst = phase < 8
        BURST_PHASE.set(1 if in_burst else 0)

        # Synthetic simulated event count only; does not generate real HTTP requests.
        increment = 20 if in_burst else 1
        BURST_REQUESTS.labels(traffic="synthetic").inc(increment)

        time.sleep(1)

if __name__ == "__main__":
    main()
```

Key points to understand:

- `demo_burst_requests_total` is a cumulative Counter. It only increases until process restart/reset.
- During the first ~8 seconds of each 60-second cycle, the code increments the Counter by ~20 units per second; the rest of the time it increments by ~1 unit per second.
- `demo_burst_active` is a 0/1 Gauge serving only as a **simulation phase verification signal**; do not feed it into `rate`/`irate` to measure speed.
- `time.monotonic()` tracks elapsed runtime to avoid direct dependence on system clock adjustments during phase control.
- `sleep(1)` and OS scheduling can drift; actual values may not be exact 1/s and 20/s. Prometheus measures the Counter between scrapes, not each internal increment.

Start it:

```bash
python burst_lab.py
```

In another terminal:

```bash
curl -i http://127.0.0.1:8002/metrics
```

Look for lines similar to:

```text
# HELP demo_burst_requests_total Synthetic requests processed since process start.
# TYPE demo_burst_requests_total counter
demo_burst_requests_total{traffic="synthetic"} 240.0

# HELP demo_burst_active Whether the synthetic workload is in the burst phase.
# TYPE demo_burst_active gauge
demo_burst_active 0.0
```

The numbers 240 and 0 are illustrative. The client library may also expose Python, process, and `_created` metrics depending on version.

### 15.2. Add the target to Prometheus

If Prometheus runs on the same **host**, a minimal `prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 4s
  evaluation_interval: 10s

scrape_configs:
  - job_name: irate-lab
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8002"]
        labels:
          env: lab
```

If Prometheus already has a configuration file, **append the job** to the existing `scrape_configs` list rather than creating a second `scrape_configs` key.

Validate the configuration when `promtool` is available:

```bash
promtool check config prometheus.yml
```

Reload/start Prometheus per your lab setup; check the **Targets** page and wait for job `irate-lab` to become `UP`.

**Networking note:** `127.0.0.1:8002` in config works only if Prometheus runs on the **same host/network namespace** as Python. If Prometheus runs inside a Docker container, the container's `localhost` does not point to the host Python server. Use an appropriate lab network topology, such as a shared Docker Compose network or allowed host gateway; do not expose lab endpoints publicly just to fix connectivity.

### 15.3. Plot two charts on the same axis and time range

First query:

```promql
rate(demo_burst_requests_total{job="irate-lab"}[1m])
```

Second query:

```promql
irate(demo_burst_requests_total{job="irate-lab"}[1m])
```

Set the view range to **Last 10 minutes**, query step to 5s or 10s if the tool allows, and the same **requests/second** unit.

Expectations:

- `irate` shows sharp peaks when a burst is captured between two scrapes; after the burst it returns near 1/s.
- `rate` rises while the window contains the burst, but rises **more gently** and decays slower as the burst leaves the window.
- Neither may produce output initially at startup before two samples exist in the window.
- Actual peaks may fall below 20/s because 5s scrapes do not align exactly with the start/end of the 8s burst cycle.
- If you change query step from 5s to 1m, many short `irate` peaks may disappear from the graph due to sparse evaluation steps.

Try changing the window:

```promql
irate(demo_burst_requests_total{job="irate-lab"}[1m])
irate(demo_burst_requests_total{job="irate-lab"}[5m])

rate(demo_burst_requests_total{job="irate-lab"}[1m])
rate(demo_burst_requests_total{job="irate-lab"}[5m])
```

When the last two samples lie in both windows, both `irate` expressions at the same evaluation timestamp will generally match. The two `rate` expressions show different averages because they average over longer vs shorter intervals.

### 15.4. Verify sample counts and Counter resets

Query the raw Counter:

```promql
demo_burst_requests_total{job="irate-lab"}
```

And the sample count within one minute:

```promql
count_over_time(demo_burst_requests_total{job="irate-lab"}[1m])
```

Once data is flowing steadily, stop the Python process with `Ctrl+C`, then restart `python burst_lab.py`. The Counter restarts at a smaller value; when enough samples exist around the restart in the window, the following query can detect the reset:

```promql
resets(demo_burst_requests_total{job="irate-lab"}[5m])
```

Observe `rate` and `irate` after the restart. They attempt to adjust for the reset, though they cannot measure events unscraped while the process was down. While stopped, `up{job="irate-lab"}` can drop to 0 if the target remains in static configuration.

### 15.5. Using the HTTP API instead of Grafana

Example instant query request:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=irate(demo_burst_requests_total{job="irate-lab"}[1m])'
```

Inspect `data.resultType`, `data.result[].metric`, and `data.result[].value`. For this query, the normal output is an instant vector containing float per-second rate samples.

You can use `/api/v1/query_range` to compare over a span using valid `start`/`end`/`step`, though you do not need to enter timestamps manually when expression browser/Grafana already offers time pickers.

### 15.6. Extension experiment: sparse traffic

Modify the lab script so it normally **does not increment the Counter**, incrementing by 1 only every 45 seconds; keep the 5s scrape. Then:

- `irate` stays mostly 0, spiking only during one or a few evaluation steps near Counter increments.
- `rate[5m]` shows a smaller, smoother average.
- If using `irate > 0` with `for: 1m`, the condition breaks repeatedly so the alert never fires even as events keep recurring.

You do not need to edit code for this section if you already understand the principle; it is an optional exercise. Only modify code in an isolated lab environment.

## 16. Runbook when `rate` and `irate` return surprising results

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `irate` has sharp spikes, `rate` is smooth | Traffic has short bursts | Inspect raw Counter and last two samples |
| `irate` near 0 while `rate` > 0 | Prior burst still inside averaging window | Check samples in `[5m]`; do not randomly change intervals |
| `irate(metric[5m])` matches `irate(metric[30m])` | Same last two samples | Normal behavior |
| `irate` misses spikes in Grafana | Query step too sparse or scrape interval too long | Adjust step and check sample timestamps |
| `rate` too insensitive to 30s incidents | Window too long | Add panel/window `[1m]` if samples suffice; verify alert noise |
| Both return empty vector | Fewer than two samples, wrong selector, missing series, or type mix | `count_over_time`, `up`, sample types, warnings |
| `irate` jumps high after restart | Counter reset, non-monotonic exporter, or label change | Inspect raw Counter, `resets`, logs, and labels |
| `rate/irate` negative on metric that shouldn't be | Metric may be a Gauge or invalid Counter | Check HELP/TYPE, instrumentation, and sample formats |
| Alert using `irate` stuck in pending | Swings between scrapes break `for` continuity | Use `rate` on a stable window, evaluate threshold |
| `sum(irate(...))` differs from `irate(sum(...))` | Summing Counters first loses per-series reset handling | Compute `irate` per series then `sum` |
| Metric missing for minutes still shows rate in range query | Historical samples still in window; may become stale per query mechanics | Check timestamps, `up`, discovery, and query step |
| Series vanish after native histogram upgrade | Range mixes float/native histogram or incompatible sample types | Check warnings/infos and histogram functions |
| Dashboard conversion from req/s to req/min wrong | Inconsistent scaling/units | `rate(...)*60` or `irate(...)*60` for per-minute rates |
| Error rate % jumps to 100% on low traffic | Few events in denominator and noisy `irate` | Check sample/request counts, consider longer `rate` |
| Negative or strange `rate` on custom exporter | Counter exported with wrong type, erratic timestamps, merged sources | Check raw exposition, Counter source, labels, scrape lifecycle |

### Recommended investigation sequence

1. **Verify the source metric:** True Counter or Gauge? Are `_total` semantics, post-restart resets, and labels stable?
2. **Inspect raw series:** Query `counter{...}` per `instance`, not starting with `sum`; verify Counter growth, resets, and timestamps.
3. **Check scrapes:** Targets page, `up`, `scrape_interval`, `scrape_duration_seconds`, and formatting/timeout errors.
4. **Count samples:** Use `count_over_time(counter[5m])` to see if the window has at least two samples.
5. **Check query step:** Is the `irate` graph undersampled? Compare at identical evaluation timestamps.
6. **Compare both functions:** Run `rate` and `irate` on the same metric/range; avoid changing multiple parameters at once.
7. **Inspect resets and sample types:** `resets(counter[...])`, native histograms, mixed float/histogram, warnings.
8. **Review alerting:** Check `for`, evaluation interval, condition stability, and whether metrics disappear when targets fail.
9. **Check cardinality:** Do dynamic `path`/`user` labels leave many series with only 1 sample, causing rate to be empty?
10. **Assess business requirement:** Do you need a 5-minute trend, 15-second peak, or total event count? Pick the function for the question, not the chart look.

## 17. Exercises and scenarios with answers

### Exercise 1 — Last two samples

A Counter's two newest samples are 700 at 12:00:45 and 775 at 12:01:00. Assume both are inside `[5m]` with no reset.

**Question:** approximately what is `irate(counter[5m])` at 12:01:00?

**Answer:**

\[
(775-700)/15=5\ \text{events/s}
\]

Older samples in `[5m]` do not affect this result.

### Exercise 2 — Widening the range for smoothing?

A dashboard uses `irate(counter[1m])` and the chart is noisy. The operator changes it to `irate(counter[1h])` expecting a smoother line.

**Answer:** No. If the same last two samples belong to both windows, the output barely changes. A 1h window only increases the chance of picking up two stale samples; it does not compute a 1h average. To smooth, consider `rate(counter[5m])` or an appropriately long `rate` window.

### Exercise 3 — Two aggregation expressions

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

and:

```promql
rate(
  (sum by (job) (http_requests_total))[5m:15s]
)
```

**Question:** Which should be used when multiple JVMs can restart independently?

**Answer:** The first expression. It handles Counter resets per series before aggregating. The second uses syntactically valid subquery syntax but sums Counters first, causing semantic errors when instances reset or scale.

### Exercise 4 — Pending alert never firing

An error Counter increments on irregular scrape intervals. A rule uses `sum(irate(errors_total[5m]))>5` with `for:5m`; it repeatedly enters pending and returns to inactive.

**Answer:** Likely because `irate` swings sharply between sample pairs, breaking continuity. Evaluate `rate(errors_total[5m])`, threshold, rule interval, low-request effects, and whether `for` matches requirements. Do not simply delete `for` to make the alert fire faster.

### Exercise 5 — Counter reset

Samples 15s apart: 980 → 5. This is a confirmed restart.

**Question:** Why is `irate` not `(5-980)/15`?

**Answer:** A Counter reset is detected; Prometheus compensates for the decrease between the two samples. When resetting to 0 and rising to 5 before the next scrape, the observed post-reset increase is 5; the estimated rate is approximately 5/15 events/s. However, events occurring between the two scrapes that Prometheus did not observe cannot be recovered exactly.

### Exercise 6 — Sparse traffic

A Counter increments by 1 every two minutes, scraped every 15s.

**Question:** Which chart readily shows 1/15 events/s spikes alternating with zero? Which better shows the multi-minute average?

**Answer:** `irate` shows very brief spikes around the interval with the increment; `rate[5m]` shows a small, smoother average. If you want total events over two minutes, use `increase(counter[2m])` while keeping extrapolation in mind.

### Exercise 7 — Histogram after rollout

A native histogram metric switched format within a 10-minute period. `rate(native_histogram[10m])` returns empty, while `irate(native_histogram[10m])` sometimes still produces a result.

**Answer:** `rate` may drop the series if float and histogram samples are mixed anywhere in the window. `irate` only requires the **last two samples to have the same type**; once two consecutive histogram samples arrive, it can work even while older float samples remain in the window. Inspect warning annotations and verify matching versions/schemas.

### Exercise 8 — Decision matching

Choose a formula for each task:

| Task | Reference formula |
| --- | --- |
| Graph traffic bursts between scrapes | `irate(http_requests_total[2m])` |
| Recording rule for service total requests/s | `sum by(service)(rate(http_requests_total[5m]))` |
| Alert on 5-minute average HTTP 5xx errors | `sum(rate(http_requests_total{code=~"5.."}[5m])) > threshold` |
| Total events increased over 1 hour | `increase(http_requests_total[1h])` |
| Gauge queue depth rising or falling | Check `delta(queue_depth[5m])` or `deriv(queue_depth[5m])` |
| Check target scrape status | `up{job="api"}` |
| Check counter resets over 1 hour | `resets(http_requests_total[1h])` |

These examples use illustrative metric names and labels. Verify your actual dataset before deploying in rules.

## 18. Operational checklist for choosing the function

- [ ] Input metric is a true **Counter**, not a pseudo-Gauge named `_total`.
- [ ] You chose the question: **window average** (`rate`) or **rate between last two samples** (`irate`).
- [ ] You understand `irate(x[5m])` is **not** a 5-minute average.
- [ ] Range selector is long enough to hold at least two samples, accounting for scrape interval and jitter.
- [ ] Query step is granular enough if short `irate` spikes must be visible.
- [ ] You know `rate` extrapolates window boundaries and `irate` uses the last two samples; avoid rigid manual formulas for all cases.
- [ ] Counter resets have been verified, knowing events between two scrapes cannot be fully recovered.
- [ ] **Compute rate/irate first, sum second** to preserve per-instance reset semantics.
- [ ] For `for` alerts, prefer steady `rate` over volatile `irate`; confirm threshold and window suitability.
- [ ] For recording rules, select units/metric names that accurately convey average rate and measurement span.
- [ ] For sparse traffic, consider `increase` or `rate` rather than relying solely on spiky `irate` graphs.
- [ ] Distinguish **zero** from **empty vector**, and verify `up`, `count_over_time`, and freshness.
- [ ] Do not assume Grafana refreshing a dashboard means the exporter scraped a new sample.
- [ ] For classic histograms, retain `le` when aggregating bucket rates for quantiles.
- [ ] For native histograms, verify function support and warnings when float/histogram samples mix.
- [ ] Tested burst, scrape gap, restart, target down, and target removed from discovery scenarios.
- [ ] Avoided high-cardinality labels leaving series with too few samples for computation.
- [ ] Have a runbook explaining why `irate` panels can differ markedly from `rate` and when each signal warrants action.

## References

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): definitions of `rate()`, `irate()`, `increase()`, `resets()`, `count_over_time()`, and native histogram handling.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, window boundaries, query steps, and staleness.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregations, `sum by`, and operator precedence.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): rate/irate on native histograms, mixed sample types, and resets.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` semantics and condition evaluation schedules.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): series written by rules and evaluation cost.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, result types, and warning annotations.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` and its relationship with scrape interval.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): designing Counters and metrics suitable for rate calculations.
