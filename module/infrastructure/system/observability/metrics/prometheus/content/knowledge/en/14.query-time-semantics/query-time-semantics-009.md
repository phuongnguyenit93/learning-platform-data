# Relationship Between Scrape Interval, Function Window, and Chart Resolution

## 1. Why can a metric have data yet the chart still be empty or choppy?

You verified the Prometheus target is **UP** and `/metrics` exposes a Counter, yet a Grafana dashboard plotting `rate(http_requests_total[30s])` turns into gaps. Changing the query to `rate(http_requests_total[5m])` makes the chart appear, though a brief traffic peak is no longer sharp. Moreover, zooming out from 15 minutes to 24 hours makes the line look smoother even though Prometheus's scrape config has not changed.

This is not necessarily a Prometheus bug. There are **three independent time cadences** to understand:

1. **Scrape interval (`S`):** how often Prometheus fetches new samples from the target.
2. **Function window (`W`):** at each evaluation timestamp, how far back PromQL looks to compute `rate()`, `increase()`, or `max_over_time()`.
3. **Chart resolution / query step (`Δ`):** how often the expression is re-evaluated when drawing a chart over time.

In addition, there are **evaluation interval** for recording/alerting rules, **lookback delta** for instant-vector selectors, and Grafana's **refresh interval**. Each has its own effect and they do not automatically synchronize with one another.

This lesson belongs to the **Query Time Semantics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The goal is to properly connect sample generation/scrape timing, the TSDB model, PromQL, recording/alerting rules, and Grafana so queries are accurate, clear, and sensible in performance and cardinality.

After this lesson, you can:

- Distinguish `scrape_interval`, `[5m]`, `step`, `evaluation_interval`, `lookback_delta`, and panel refresh.
- Estimate the number of samples inside a range vector and the number of points returned by a range query.
- Explain why `rate()` needs enough samples, why short windows return empty, and why long windows smooth signals.
- Understand how `step` changes chart shape yet **does not create extra scraped data**.
- Use Grafana's `$__interval` and `$__rate_interval` in their proper roles.
- Choose sensible windows/steps for Counters, Gauges, Histograms, recording rules, and alerts.
- Investigate issues: missing points, missed load spikes, stair-step charts, slow-reacting values, and resource-heavy queries.

## 2. Map of time cadences

| Symbol | Parameter | Where it lives | Primary effect |
| --- | --- | --- | --- |
| **S** | `scrape_interval` | `global` or per `scrape_config` | Expected interval between Prometheus sample fetches from target |
| **W** | Range selector `[5m]`, `[1h]` | Inside PromQL expression | Length of historical data used to compute at **each** evaluation timestamp |
| **Δ** | `step` of `/api/v1/query_range` | HTTP API, Prometheus Graph, Grafana query | Spacing between **evaluation timestamps** of the query on a chart |
| **E** | `evaluation_interval` / rule group `interval` | Prometheus/rule groups config | Execution cadence of recording and alerting rules |
| **L** | `lookback delta` | Config/query engine | Searches for nearest sample when using an **instant selector** |
| **R** | Dashboard time range | Grafana/Prometheus Graph | Span from start time to end time the user wants to view |
| **F** | Panel/dashboard refresh | Grafana UI | When the client requests **re-running queries** |

In this lesson, consider the example:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "prometheus"
    scrape_interval: 15s
    static_configs:
      - targets: ["localhost:9090"]
~~~

And the query:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

If the chart displays **1 hour** with a **30-second step**, Prometheus may collect roughly 4 samples/minute, `rate()` looks back 5 minutes at each evaluation, while the chart gets one result point every 30 seconds. Setting a 30-second Grafana step does not change the scraper from 15 seconds to 30 seconds.

~~~mermaid
flowchart TD
    SC["Exporter /metrics"] -->|"Scrape every S=15s"| TS[("Prometheus TSDB: samples at many timestamps")]
    TS --> Q["PromQL at timestamp t: rate(counter[W=5m])"]
    Q --> API["query_range: repeats at t0, t0+Δ, ... with Δ=30s"]
    API --> GF["Grafana: 1h time range, pixel width, and refresh F"]
    TS -->|"Reads data on cadence E"| RULE["Recording/alerting rule evaluator"]
    RULE -->|"Recording output"| TS
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    GF -.->|"Refresh: issues new query; does not scrape"| API
~~~

The diagram shows that recording/alerting rules **read TSDB and evaluate PromQL on their own cadence**. Recording rules write new results back to TSDB, while alerting rules transition alert states and notify via Alertmanager per configuration. Do not conflate rule execution paths with dashboard query paths.

## 3. Scrape interval: when Prometheus actually gets samples

### 3.1. Scrape interval is not an exact mathematical spacing

With `S=15s`, a target may be scraped near timestamps:

~~~text
12:00:00   12:00:15   12:00:30   12:00:45   12:01:00   12:01:15
    ●           ●           ●           ●           ●           ●
         S=15s       S=15s       S=15s       S=15s
~~~

Those timestamps are an **idealized** example. Real times can drift due to per-target scrape scheduling, HTTP request latency, network, timeouts, restarts, and server load. Two targets sharing the same `scrape_interval` are not necessarily scraped at the exact same instant.

Additionally, metric sources may supply explicit timestamps and `honor_timestamps` affects how Prometheus handles them. In most basic examples, treating scrape timestamps as close to when Prometheus polls is appropriate, yet **never claim all samples are strictly spaced exactly 15 seconds apart**.

### 3.2. Estimating sample counts per window

With `W` as window length and `S` as scrape interval, estimate:

\[
N_{\text{samples}} \approx \frac{W}{S}
\]

For example, if scrapes are regular and error-free:

| S | W | Estimated samples per window |
| --- | --- | ---: |
| 15s | 15s | About 1 |
| 15s | 30s | About 2 |
| 15s | 1m | About 4 |
| 15s | 5m | About 20 |
| 30s | 2m | About 4 |
| 1m | 5m | About 5 |

This is only an **estimate**, because window boundaries, missed scrapes, staleness, and scrape schedules can alter actual sample counts.

**Important:** each target can configure a different `scrape_interval`. A global `15s` **does not guarantee** a job with a `1m` override also has 20 samples in a 5-minute window.

### 3.3. Scrape success, failure, and vanished targets

Prometheus creates the `up` metric for each managed target: `1` when the scrape succeeds, `0` when it fails. An unresponsive endpoint does not mean Prometheus keeps generating new samples for application metrics; those series can go stale.

If a target **vanishes from discovery** or the job is deleted, the `up` series may stop appearing in instant queries once staleness takes effect, rather than remaining 0 forever. Therefore, when `rate()` returns empty, inspect separately:

~~~promql
up{job="api"}

count_over_time(up{job="api"}[5m])

avg_over_time(up{job="api"}[5m])
~~~

`count_over_time(up[5m])` counts `up` samples (including 0). `avg_over_time(up[5m])` represents the success ratio **among present samples** when `up` only takes 0/1. It cannot measure the presence of targets already lost from inventory.

## 4. PromQL window: which samples does `[5m]` grab?

### 4.1. Range selector has a left-open, right-closed boundary

At evaluation timestamp `t`, the expression:

~~~promql
http_requests_total[1m]
~~~

selects samples in the interval:

\[
(t - 1\text{ minute},\ t]
\]

Meaning **a sample right on the left boundary is excluded**, while **a sample right on the right boundary is included**.

Counter example:

| Timestamp | Counter |
| --- | ---: |
| 12:00:00 | 100 |
| 12:00:15 | 105 |
| 12:00:30 | 111 |
| 12:00:45 | 115 |
| 12:01:00 | 120 |

If queried at `t=12:01:00` with `[1m]`, the range is `(12:00:00, 12:01:00]`. It contains **four samples** at `12:00:15`, `12:00:30`, `12:00:45`, and `12:01:00`; the `12:00:00` sample is outside the range.

With `[15s]`, the range holds only `12:01:00` under an ideal scrape schedule; with `[30s]`, it holds two samples `12:00:45` and `12:01:00`. Window boundary behavior explains why very short `rate()` queries return empty even though the target was just scraped.

### 4.2. The `rate()` function requires at least two valid samples

~~~promql
rate(http_requests_total[15s])
~~~

With 15-second scrapes, most 15-second windows will contain only **one sample**, insufficient to estimate a Counter rate. `rate()` typically returns an **empty vector for that series**, not `0`.

When widened:

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])
~~~

each evaluation has a chance to use more samples, reducing empty results from a missed scrape or phase shift. Around **at least 4× the scrape interval** is a practical starting heuristic for `rate()` graphs, not a law guaranteeing four samples during network/scrape errors.

**At least two samples** are required for `rate()`/`irate()` to compute, yet having barely two samples makes estimates noisy. A 4×S window builds a safety margin against scrape jitter and missed scrapes.

### 4.3. `rate()` is not simply "last sample minus first sample divided by W"

`rate(counter[W])` returns the **average per-second rate** estimated from samples in the range. For Counters, Prometheus:

- Detects and adjusts for Counter resets caused by process restarts.
- Extrapolates results toward window boundaries where needed to handle unaligned scrapes and missed scrapes.
- Computes per series before aggregation so resets across instances are not mixed.

Example:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

More accurate than computing:

~~~promql
# Avoid summing Counters across multiple replicas before computing rate.
rate((sum by (service) (http_requests_total))[5m:])
~~~

The second example uses subquery syntax to show the hazard: if a raw sum masks one replica's reset, the result can be wrong. The rule is **rate each Counter series first, sum afterward**.

### 4.4. `increase()`, `irate()`, and gauge range functions

| Function | Appropriate data type | Time meaning |
| --- | --- | --- |
| `rate(counter[W])` | Counter / supported native histogram | Average rate/second over window `W` |
| `increase(counter[W])` | Counter | Estimated increase in `W`; roughly `rate * W` and may be non-integer |
| `irate(counter[W])` | Counter with regular samples | Near-instantaneous rate based on the **last two samples** of the range |
| `avg_over_time(gauge[W])` | Gauge | Average of sample values present in window `W` |
| `max_over_time(gauge[W])` | Gauge | Highest value among scraped samples in `W` |
| `min_over_time(gauge[W])` | Gauge | Lowest value among samples in `W` |
| `count_over_time(metric[W])` | Various types | Counts samples in the window |
| `changes(metric[W])` | Usually to inspect value churn | Counts value changes between samples |
| `resets(counter[W])` | Counter | Counts observed Counter resets |

Example:

~~~promql
# Counter traffic: requests/second over 5 minutes.
rate(http_requests_total[5m])

# Estimated request increase over 10 minutes.
increase(http_requests_total[10m])

# Faster reaction to the latest change, yet very noisy.
irate(http_requests_total[2m])

# Average and peak queue depth over 5 minutes.
avg_over_time(queue_messages_ready[5m])
max_over_time(queue_messages_ready[5m])
~~~

`irate()` looks only at the last two samples, so **changing `W` from 2 minutes to 10 minutes does not automatically smooth an `irate` curve** when the last two samples have not changed. A wider window only increases the chance of finding two samples after an outage. For alerting/Counter trend lines, `rate()` is generally more stable.

`avg_over_time()` is the **mean over present samples**, not automatically a true time-weighted continuous mean when scrapes are uneven. For rapidly fluctuating Gauges, a spike falling entirely between two scrapes **cannot be recovered by PromQL** merely by extending `W`.

## 5. Query step: chart resolution is not scrape interval

### 5.1. Range query is multiple instant queries at scheduled timestamps

Endpoint `/api/v1/query_range` accepts `start`, `end`, and `step`. With:

~~~text
start = 12:00
end   = 13:00
step  = 1m
~~~

Prometheus evaluates the expression at timestamps:

~~~text
12:00, 12:01, 12:02, ... , 12:59, 13:00
~~~

That is **61 timestamps** if the span and step align cleanly. At each timestamp, `rate(http_requests_total[5m])` uses a **5-minute window ending right at that timestamp**.

~~~text
query_range step = 1m:
     |------ W=5m ------|             @ t=12:05
           |------ W=5m ------|       @ t=12:06
                 |------ W=5m ------| @ t=12:07
       (consecutive windows overlap)
~~~

**Key point:** `step=1m` does not say "fetch one scrape sample per minute". It says "evaluate the expression every minute"; each `rate(...[5m])` call can still read **all required samples** in the 5-minute window from TSDB.

### 5.2. Evaluation point count formula

Given display span `R = end - start` and step `Δ`:

\[
N_{\text{evaluation points}} = \left\lfloor \frac{R}{\Delta} \right\rfloor + 1
\]

when both `start` and `end` align with the range and `Δ` is positive.

| Dashboard range R | Step Δ | Approximate evaluation timestamps |
| --- | --- | ---: |
| 1 hour | 15s | 241 |
| 1 hour | 30s | 121 |
| 1 hour | 1m | 61 |
| 6 hours | 1m | 361 |
| 24 hours | 1m | 1,441 |
| 24 hours | 5m | 289 |
| 7 days | 15m | 673 |

Each timestamp can return **multiple series**, so elements transferred to Grafana are roughly `timestamps × output series` before accounting for empty spans. A dashboard with 1,000 series and 1,441 timestamps can return up to roughly 1.44 million points — costly in network, memory, and browser rendering time.

### 5.3. Shrinking step does not make Prometheus sample more densely

Suppose a Gauge is scraped every 15 seconds, meaning one hour holds only about 240 stored samples per target.

- `step=15s`: query creates about 241 evaluation points, close to scrape density.
- `step=5s`: query creates about 721 evaluation points. For an instant selector, many points may **repeat the value of the latest sample** within lookback; they do not become 721 independent measurements.
- `step=1m`: query creates 61 evaluation points. Some Gauge peaks scraped between two evaluation timestamps may **not appear** on an instant-value Graph.

Choosing too small a step creates no physical information; choosing too large can miss fluctuations. Whether Prometheus optimizes data reads depends on query type and version; **do not assume cost drops linearly just because step increases**.

### 5.4. Same step, changing window changes curve shape

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])

rate(http_requests_total[30m])
~~~

When plotting the same hour at a 30-second step:

- `[1m]` is sensitive to brief shifts, prone to noise or gaps if scrapes lag.
- `[5m]` usually balances smoothness and visibility of multi-minute spikes.
- `[30m]` reflects long trends, dampens amplitude, and spreads a brief spike's effect across many evaluation timestamps.

**Step does not control `rate()`'s smoothing duration; `W` controls how far back the function looks.** Step only determines how densely that function's output is evaluated.

## 6. Two types of "missed peaks": unscraped vs undisplayed

### 6.1. Peak occurring between two scrapes

Example queue depth Gauge:

~~~text
12:00:00  scrape: 0
12:00:05  queue depth: 120 (peak occurs)
12:00:10  queue depth: 0
12:00:15  scrape: 0
~~~

Prometheus has only two samples with value `0`. Neither `max_over_time(queue_depth[5m])` nor an instant selector chart **can see the peak of 120**, because the source was never measured at that instant.

Mitigations:

- Use Counters for event counts or Histograms for duration/size distributions where applicable.
- Use logs/traces with suitable sampling and retention if per-request event tracking is required.
- Evaluate lowering scrape interval for critical metric groups while weighing performance and series count.

### 6.2. Peak scraped yet skipped by chart step

Suppose Prometheus has samples:

~~~text
12:00:00   0
12:00:15  80   ← peak scraped and stored in TSDB
12:00:30   0
12:00:45   0
12:01:00   0
~~~

If Graph only evaluates at `12:00:00` and `12:01:00` (1-minute step), the instant query `queue_depth` may show **0 at both timestamps**.

However, querying:

```promql
max_over_time(queue_depth[1m])
```

evaluated at `12:01:00` can see **80**, because the peak was among samples in the preceding window. That explains when to use range functions on Gauges to observe peaks or variation within a time span.

**Do not equate `max_over_time()` with scrape resolution:** the function only finds the max among **already collected samples**. If a peak sat between scrapes, it remains invisible.

## 7. Lookback delta and staleness: why do charts seem to stretch old data?

### 7.1. Instant selector picks the latest sample

~~~promql
process_resident_memory_bytes{job="prometheus"}
~~~

At evaluation timestamp `t`, an instant selector usually picks the latest sample with timestamp `≤ t` within lookback, **unless invalidated by a staleness marker**. Default lookback is typically **5 minutes**, unless configured otherwise on the query/server.

~~~text
Scraped timestamps:
12:00:00  250 MB
12:00:15  253 MB
12:00:30  255 MB

Graph step 5s:
12:00:20  → may read 253 MB from the 12:00:15 sample
12:00:25  → may also read 253 MB from the 12:00:15 sample
12:00:30  → reads 255 MB from the new sample
~~~

Thus a 5-second evaluation step can create a **stair-step** line even when scraping every 15 seconds. Do not infer that the exporter emitted 3 distinct samples at `12:00:15`, `12:00:20`, and `12:00:25`.

### 7.2. Staleness differs from lookback

When a target vanishes from discovery or a series stops being emitted by an exporter, Prometheus marks it stale. **A series with a stale marker is not kept alive with old values** until lookback expires, unlike a merely slow scrape.

- If a scrape fails, the managed target's `up` metric can still get sample `0`; many application series from that target may go stale.
- If the target is removed completely from the list, `up` can also go stale and vanish from instant queries.
- Range vector selectors/`*_over_time` functions can still use old samples inside the window before they age out of range; **staleness markers themselves are not ordinary NaN values included in calculations**.

A dashboard showing an empty line after a target disappears does not prove TSDB deleted old samples; historical data can still remain until retention cleans it up.

### 7.3. Checking sample age at evaluation time

~~~promql
# Unix seconds timestamp of the currently selected up sample.
timestamp(up{job="prometheus"})

# Sample age in seconds at query evaluation time.
time() - timestamp(up{job="prometheus"})
~~~

`time()` is the PromQL evaluation timestamp, not necessarily the viewer's local wall clock (especially for historical `query_range`). With 15-second scrapes, sample age is usually under roughly one cycle under steady conditions, though there is no hard bound due to jitter, query timing, failed scrapes, and source-supplied timestamps.

`lookback_delta` cannot manufacture missed samples. Raising it too high can keep stale values visible longer when a source fails to emit proper stale markers; do not adjust it merely to "fill in" charts.

## 8. Grafana: `$__interval` and `$__rate_interval`

### 8.1. `$__interval` depends on time range and panel width

Grafana computes `$__interval` based on **dashboard range R**, panel resolution (desired pixels/points), and Min interval bounds. Its value can change when you:

- Zoom from 24 hours down to 15 minutes.
- Resize a panel wider/narrower or enter panel edit mode.
- Change Max data points, Query options, or Min interval.

An illustrative example:

~~~text
Dashboard range: 24h
Panel width: roughly 800 points
$__interval: may be around 2m, depending on settings and rounding.

Dashboard range: 15m
Panel width: roughly 800 points
$__interval: may drop to a few seconds, if limits allow.
~~~

There is no single fixed `$__interval` across all dashboards. It relates to **output resolution**; it is **not** Prometheus's scrape interval.

### 8.2. Why shouldn't you use `rate(metric[$__interval])` unconditionally?

If Prometheus scrapes every **60 seconds**, yet Grafana's `$__interval` on a very wide panel is only **15 seconds**:

~~~promql
rate(http_requests_total[$__interval])
~~~

then the range is shorter than one scrape interval, typically containing at most one sample per window → `rate()` returns empty, causing **No data**. Merely raising Graph step or changing panel width without understanding the window causes errors to appear/vanish depending on zoom.

### 8.3. Grafana provides `$__rate_interval` for selecting rate windows

For Grafana's Prometheus data source, `$__rate_interval` is conceptually calculated as:

\[
\texttt{\$__rate\_interval}
=
\max\left(\texttt{\$__interval} + S,\ 4S\right)
\]

where `S` is **the scrape interval Grafana knows**: preferring per-query **Min step** if set, otherwise using the **data source Scrape interval**. Grafana **does not reliably auto-detect the actual scrape interval of every job**.

| S configured in Grafana | `$__interval` | `$__rate_interval` |
| ---: | ---: | ---: |
| 15s | 10s | max(25s, 60s) = **60s** |
| 15s | 1m | max(75s, 60s) = **75s** |
| 30s | 10s | max(40s, 120s) = **120s** |
| 1m | 15s | max(75s, 240s) = **240s** |
| 1m | 5m | max(6m, 4m) = **6m** |

Therefore, in Grafana use:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
~~~

instead of defaulting to:

~~~promql
# Can be too small at certain zoom levels.
rate(http_requests_total[$__interval])
~~~

**Note:** `$__rate_interval` is a **Grafana variable**, not PromQL syntax that Prometheus understands natively. Do not write `[$__rate_interval]` directly inside `prometheus.yml` recording/alerting rules or in the Prometheus UI without Grafana variable interpolation.

### 8.4. Wrong scrape interval in Grafana breaks the rate window

Suppose the real target scrapes every `1m`, yet the Grafana data source still assumes `15s`. When zooming in closely, `$__rate_interval` may drop to ~`1m`, which is generally too short to get enough samples for steady `rate()` on a 1m target.

Fix:

1. Verify the job's actual `scrape_interval` in Prometheus config.
2. Set **Scrape interval** in Grafana's Prometheus data source to match the data.
3. If certain jobs use different intervals, set appropriate per-query **Min step** on panels or separate dashboards/data sources as needed.
4. Open **Query inspector** to see which duration `$__rate_interval` expanded into in the actual PromQL request.

Per Grafana docs, **panel Min interval and query Min step are not completely identical**. In the `$__rate_interval` formula, query Min step can determine `S`; panel Min interval only affects the resolution computing `$__interval` and does not override the scrape interval declaration.

### 8.5. Do not use `$__rate_interval` in recording/alerting rules

Rules execute **inside Prometheus**, with no knowledge of how wide a Grafana panel is. Write fixed windows:

~~~yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Here `[5m]` is a meaningful business/SLO window, and `interval: 30s` is the schedule for **evaluating and storing the recording rule**, not the scrape interval. This rule can still read raw samples scraped every `15s`.

## 9. Rule evaluation interval and resolution of recorded series

### 9.1. Recording rules generate new series on their own schedule

Suppose:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
~~~

And:

~~~yaml
groups:
  - name: api-traffic
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Raw `http_requests_total` samples may arrive every `15s`, yet the series written by recording rule `service:http_requests:rate5m` is only **evaluated and recorded roughly every 1 minute**, barring delayed/failed evaluations.

If Grafana queries the recorded series with `step=10s`, instant selectors may reuse the latest sample within lookback, producing a **stair-step** line; small step **does not create extra historical evaluations**.

### 9.2. Alerting rules and `for`

~~~yaml
groups:
  - name: scrape-alerts
    interval: 30s
    rules:
      - alert: ApiTargetDown
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
~~~

The rule is evaluated roughly every `30s`. `for: 2m` requires the condition to remain present through a long enough pending duration, not that Prometheus continuously evaluates every millisecond. When the alert transitions to firing depends on **evaluation schedule, condition onset, scrape timing, and evaluation errors**.

If `scrape_interval=1m` while `evaluation_interval=5s`, multiple rule evaluations can inspect the exact same sample. This yields no extra information and can burn CPU/query budget. Conversely, evaluating rules too sparsely delays reactions to new conditions even when scraping frequently.

**Practice:** choose a rule cadence fast enough for detection goals while balancing cost; consider **scrape interval, PromQL window, `for` duration**, and Alertmanager notification latency together.

### 9.3. Rule window and evaluation cadence are independent

~~~text
Scrape S = 15s:
  00s, 15s, 30s, 45s, 60s, ...

Recording evaluation E = 60s:
  00s, 60s, 120s, ...

Each evaluation uses rate(counter[5m]).
W=5m stays constant, even though E=60s.

Grafana step Δ=10s when viewing recorded series:
  Simply picks the latest recorded sample at each timestamp;
  does not recompute raw rate with a new window.
~~~

## 10. Subquery: inside a query can have its own resolution

For multi-layered time problems, PromQL supports subqueries of the form:

~~~promql
# Capture rate fluctuations over an hour;
# compute 5-minute rate at each 1-minute subquery timestamp.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
~~~

Read from inside out:

1. `rate(http_requests_total[5m])` produces an instant vector at each inner timestamp.
2. `[1h:1m]` instructs the **subquery** to evaluate `rate()` at 1-minute steps over a 1-hour span.
3. `max_over_time(...)` picks the highest rate among the computed subquery results.
4. The entire expression can still be evaluated by an outer range query at its own Graph `step`.

**There are three time levels** in a single expression:

| Level | Example | Controls |
| --- | --- | --- |
| Window for rate | `[5m]` | Raw Counter samples required for each rate |
| Subquery resolution | `[1h:1m]` | Density of rate evaluations inside the one-hour window |
| Outer `query_range` step | e.g., `step=5m` | Density of final points sent to Grafana |

If subquery resolution is omitted, Prometheus uses **global evaluation interval** as the default subquery resolution, **not automatically using the outer query's Graph step**. For consistent query meaning and cost control, specify resolution explicitly on important subqueries.

### 10.1. Risk of overly expensive nested queries

If you query 10,000 series over 30 days with a 5-second outer step and a subquery evaluating hundreds of inner timestamps per point, total operations can be massive. Although Prometheus may optimize certain cases, do not rely on that to build unbounded dashboards.

Instead of complex nested subqueries for the same calculation across many panels:

- Scope with sensible labels and aggregate along genuinely needed dimensions.
- Choose windows and step/subquery resolutions suited to the analytical time scale.
- Use recording rules for widely viewed queries, remembering they add new series and run on their own schedule.
- Measure query latency, series count, and query budget limits; do not inspect returned point count alone.

## 11. Designing dashboards by metric type

| Goal | Recommended metric/function | Suggested starting window W | Step Δ considerations |
| --- | --- | --- | --- |
| HTTP request rate | `sum(rate(http_requests_total[5m]))` | ≥ ~4×S; typically 1–5m for 15s scrape | Dense enough to see multi-minute traffic shifts |
| HTTP 5xx errors | `sum(rate(http_requests_total{status=~"5.."}[5m]))` | Matched to SLO/error budget; avoid too short at low traffic | Avoid huge step skipping error bursts |
| Latency p95 (classic histogram) | `histogram_quantile(0.95, sum by (le, service) (rate(..._bucket[5m])))` | Window with enough observations, especially at low traffic | Do not plot dense points from sparse bucket windows |
| Current memory usage | `process_resident_memory_bytes` | No range selector needed | Step near S or wider depending on time range |
| Peak queue depth | `max_over_time(queue_messages_ready[5m])` | Long enough to cover scraped peaks | Step can be coarser if windows overlap adequately |
| DB pool pending | `hikaricp_connections_pending` and `max_over_time(...[5m])` | 1–5m for scraped peaks | Step needs to be fine enough to show bursts |
| Scrape success | `up`, `avg_over_time(up[5m])` | A few scrape cycles to a few minutes | Do not check current `up` alone when investigating sample loss |
| Counter resets | `resets(process_cpu_seconds_total[1h])` | Long enough to span restarts | Step aligned with incident timeline |

These are **starting points**, not universal rules for every SLO. In ultra-low-traffic systems, a 5-minute window may lack enough events for a statistically meaningful p95; for incidents needing 30-second reaction, a 30-minute window is too smooth and alerts late.

### 11.1. 15-minute and 30-day dashboards should answer different questions

| Viewing span | Goal | Suggestion |
| --- | --- | --- |
| **15 minutes** | Inspect short-term changes and recent deployments | Moderate step, balanced W, cautious with `irate()` |
| **6 hours** | Investigate an extended incident | W 5–15m, step scaled to panel width |
| **24 hours** | Daily cycles, peak/off-peak comparisons | W from a few minutes upward per SLO, step perhaps 1–5m |
| **30 days** | Capacity planning, long-term trends | Appropriate recording rules/downsampling, larger step, query limits |

When a backend applies downsampling (such as a Prometheus-compatible remote storage system), long-term data may have a different source resolution than raw Prometheus. **Query step does not mean local TSDB is automatically downsampled**; that is a storage/query backend mechanism to understand separately.

## 12. Lab: distinguishing S, W, Δ with Prometheus self-scrape

The lab needs no new exporter. You only need a running Prometheus configured for **self-scrape**; if none exists, create files **in a dedicated lab directory** rather than adding files to lesson modules.

### 12.1. Self-scrape configuration

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
~~~

Verify target `prometheus` is UP and has accumulated a few minutes of data before starting exercises. If Prometheus runs inside a container, `localhost:9090` is the address of the Prometheus container itself, not the host machine.

### 12.2. Step 1 — Observe actual scrape interval

Run:

~~~promql
up{job="prometheus"}

timestamp(up{job="prometheus"})

time() - timestamp(up{job="prometheus"})

count_over_time(up{job="prometheus"}[5m])
~~~

Record the number of `up` samples in 5 minutes. With 15-second scrapes, this is usually near **20 samples**, though not always exactly 20. If you count 3–5 samples, check scrape config, startup time, dropped scrapes, and timestamp range rather than assuming the metric is broken.

### 12.3. Step 2 — Keep step fixed, vary window

Open Graph with a 1-hour time range and keep query step near 30 seconds. Compare:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[30s])

rate(process_cpu_seconds_total{job="prometheus"}[1m])

rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Observe:

1. The `30s` window may have few samples, noise, or gaps when scrapes lag.
2. The `1m` window has more points to compute yet still reacts fairly quickly.
3. The `5m` window is usually steadier, smoothing out brief fluctuations.

Do not compare values at **different timestamps** to draw conclusions; use the same timestamp/step and inspect raw Counters first.

### 12.4. Step 3 — Keep window fixed, vary step

Keep the same expression:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

And pick a 1-hour time range, sequentially trying Graph steps `15s`, `30s`, `1m`, or passing `step` via the HTTP API. Predict corresponding timestamp counts **241, 121, 61**.

Verify: **raw samples do not change**, only the number of evaluations and chart points changes. With too large a step, a brief peak on the rate curve may no longer be clearly visible.

### 12.5. Step 4 — Compare instant Gauge vs `max_over_time`

~~~promql
process_resident_memory_bytes{job="prometheus"}

max_over_time(process_resident_memory_bytes{job="prometheus"}[5m])

avg_over_time(process_resident_memory_bytes{job="prometheus"}[5m])
~~~

Read:

- The first query gives the latest memory sample within lookback.
- `max_over_time` picks **the peak among scraped samples** in the past 5 minutes.
- `avg_over_time` gives the average of present samples in the past 5 minutes.

Try a larger step (1–5m): the instant curve may skip scraped fluctuations, while `max_over_time` preserves peaks falling within each range. Peaks occurring entirely between scrapes remain invisible.

### 12.6. Step 5 — Use HTTP API to inspect actual steps

On Linux/macOS with Bash and `curl`, fetching roughly **the past 1 hour**:

~~~bash
END="$(date +%s)"
START="$((END - 3600))"

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(process_cpu_seconds_total{job="prometheus"}[5m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s'
~~~

The `data.resultType="matrix"` response contains series with `values` arrays of timestamp/value pairs (steps lacking data may produce no sample). Switch to `step=60s` and compare returned timestamp counts.

In PowerShell 5.1, you can calculate Unix timestamps and use `Invoke-RestMethod`:

~~~powershell
$end = [int][double]::Parse((Get-Date -UFormat %s))
$start = $end - 3600
$query = [uri]::EscapeDataString('rate(process_cpu_seconds_total{job="prometheus"}[5m])')
$uri = "http://127.0.0.1:9090/api/v1/query_range?query=$query&start=$start&end=$end&step=30s"
Invoke-RestMethod -Uri $uri
~~~

This example runs **on a host able to reach the Prometheus HTTP API** and requires no production write access. Do not pass tokens/API credentials in URLs or public logs if Prometheus uses auth.

### 12.7. Step 6 — If Grafana is available, inspect actual variables

In Grafana's panel Query editor, try:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[$__rate_interval])
~~~

Open **Inspect → Query**, verify the variable expanded to `[60s]`, `[75s]`, or another duration depending on panel/scrape interval. Try zooming 15 minutes and 24 hours, observing changes to `$__interval`, `$__rate_interval`, and step.

Do not copy `$__rate_interval` verbatim into Prometheus UI or recording rules: it is a Grafana template.

### 12.8. Summary of changes to record

| Action | What you changed | What did NOT change directly |
| --- | --- | --- |
| Change `scrape_interval` 15s → 30s and reload | Collection frequency of new samples for the job | Selected Graph step unless edited |
| Change `rate(...[1m])` → `rate(...[5m])` | Data window per rate calculation | HTTP scrape schedule |
| Change Graph `step=15s` → `step=1m` | Evaluation/result density on chart | Samples already stored in TSDB |
| Change rule group `interval=30s` → `interval=1m` | Density of new recording rule samples / alert evaluations | Source scrape interval |
| Change Grafana panel refresh 10s → 1m | When client re-runs queries | Scrape schedule and query window unless dashboard logic changes |

## 13. Troubleshooting: reading the right failure stage

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| `rate(...[15s])` empty despite target UP | `W` too short relative to `S`, lacks two samples | Raise `W`, check `count_over_time` |
| Grafana shows no rate when zoomed in closely | `$__interval` too small, `$__rate_interval` calculated from wrong scrape interval | Check Query inspector, data source Scrape interval/Min step |
| Chart repeats values in stair steps | Graph step smaller than sample/recording rule cadence | Check `timestamp(metric)` and actual frequency |
| Chart misses spike yet raw TSDB has peak | Chart step too coarse, instant Gauge query | Lower step or use `max_over_time` appropriately |
| Spike occurred yet raw TSDB lacks it | Spike shorter than scrape cycle, sampling miss | Add Counter/Histogram or suitable instrumentation |
| `rate[30m]` overly smooth | Window too long for the event to detect | Pick W based on question/SLO |
| `irate[10m]` still very spiky | `irate` uses last two samples, does not average 10 minutes | Use `rate()` or change analysis goal |
| Instant metric vanishes after a while | Staleness, lookback, target deleted, or metric no longer emitted | `up`, `timestamp()`, discovery, raw range |
| `count_over_time(up[5m])` high yet `up` had 0s | Failed scrapes still produce `up=0` samples | Check `avg_over_time(up[5m])` and `lastError` |
| 7-day dashboard query very slow | Small step, too many series, large W/subquery | Reduce dimensions/step, use appropriate recording rules |
| Recorded metric appears every minute despite 15s scrape | Rule group `interval=1m` | Do not treat Grafana step as increasing evaluation cadence |
| Alert fires later than expected | Combination of S, W, E, `for`, jitter, notification | Check rule evaluation interval/last evaluation, scrapes |
| Counter rises yet `rate()` misses immediate spike | Long W or spike sits between evaluation timestamps | Check raw Counter, adjust W/Δ reasonably |
| `increase()` produces decimals | Function extrapolates to window bounds, handles resets | Do not treat this as a Counter bug |
| Panel No data yet raw metric exists | W too short, selector mismatch, stale, panel time range | Query raw, sample/label count, Query inspector |

### 13.1. Eight-step investigation workflow

1. **Confirm source data:** is the exporter emitting the metric; target `up` and `lastError`?
2. **Record actual S:** in the active scrape job, not inferred from Grafana defaults.
3. **Check timestamps/raw Counter:** `timestamp(metric)`, `count_over_time(metric[W])`, and restart times.
4. **Check W:** are there at least two samples for `rate`, or is it smoothing too long?
5. **Check Δ:** actual Graph/`query_range` step, returned timestamp count, missed spikes from evaluation timing?
6. **Check E and recording rules:** is the panel querying raw metrics or recorded series, and at which cadence?
7. **Check L/staleness:** is an instant selector reusing old samples or has the series disappeared?
8. **Check Grafana/query budget:** `$__rate_interval` expansion, labels/cardinality, panel width, range, refresh, and query timeout.

Investigate **from source data through visualization**, not just tweaking step or refresh until the chart displays colors.

## 14. Performance and cardinality when choosing time parameters

Suppose 5,000 series are scraped every 15 seconds:

\[
\text{samples per minute} \approx 5{,}000 \times \frac{60}{15} = 20{,}000
\]

That is the assumed **ingested** sample volume when series emit continuously, before overhead, scrape failures, and other metrics.

If a dashboard returns 5,000 series over 24 hours with `step=1m`, theoretical output point count is near:

\[
5{,}000 \times 1{,}441 = 7{,}205{,}000 \text{ points}
\]

Changing `step=5m` cuts output points down to roughly `5,000 × 289 ≈ 1.445 million`. Yet if each point still evaluates `rate(metric[30m])` across many series, CPU and TSDB reads can remain substantial. Do not use a coarse step to mask poorly designed query cost.

To keep under control:

- Choose only needed labels; avoid creating series per `request_id`, `user_id`, email, raw URL, or pod UUID unnecessarily.
- Use `sum by (service) (rate(counter[5m]))` instead of returning every per-route/per-pod series if the goal is service totals.
- Keep `W` statistically meaningful and matched to S; do not use 24 hours on a Counter rate to check a 2-minute incident.
- Pick Grafana Max data points and step sensibly for pixel width/readable resolution.
- When using recording rules, weigh cadence E, storage, output cardinality, and rule evaluation cost.
- If long-term/remote storage uses downsampling, check the resolution tier of queried data and metric semantics post-downsampling.
- Never expose Prometheus APIs publicly for debugging. Metrics and labels can reveal sensitive infrastructure details; enforce access control, TLS/auth, and query limits.

**Operational rule:** reduce series count and optimize PromQL first; tune step and windows afterward, rather than letting queries scan millions of series and relying on Grafana to draw a few hundred pixels.

## 15. Self-check exercises

1. Distinguish `S=15s`, `W=5m`, `Δ=30s`, and `E=1m` when querying a Counter.
2. A target scrapes every 15 seconds. How many samples does `[15s]` contain at an ideal scrape timestamp? Why is `rate()` usually empty?
3. With samples at `12:00:00`, `:15`, `:30`, `:45`, and `12:01:00`, which samples does `(12:00:00,12:01:00]` select?
4. A 1-hour chart using `step=30s` has how many evaluation timestamps when both ends are included?
5. Why does changing `step` from 30 seconds to 5 seconds not cause the exporter to generate extra samples?
6. Keeping `step=30s`, changing `rate[1m]` to `rate[30m]` shifts the chart in what direction and why?
7. A Gauge peak occurs between two scrapes and disappears. Can `max_over_time()` recover that peak?
8. A Gauge peak was scraped yet skipped by a 1-minute Graph step. Which PromQL pattern preserves the peak?
9. Which samples do `rate()` and `irate()` use, and why can `irate[10m]` still look very spiky?
10. With `S=1m` and Grafana misconfigured as `S=15s`, what error can `$__rate_interval` cause when zoomed in closely?
11. Calculate `$__rate_interval` when `$__interval=30s` and `S=15s`. What is the result?
12. Why shouldn't you write `rate(metric[$__rate_interval])` directly in a Prometheus recording rule?
13. A recording rule runs every 1 minute, yet Grafana uses a 5-second step. How can the line look?
14. Does `count_over_time(up[5m])` near 20 prove all 20 scrapes succeeded?
15. When an instant metric disappears, how do you distinguish lookback from staleness?
16. Why are a PromQL `[5m]` range selector and a `5m` Graph time range not the same setting?
17. Read `max_over_time(rate(counter[5m])[1h:1m])` across its three time layers.
18. Must an alert `for: 2m` evaluated every 30 seconds fire after strictly 120,000 ms? Why?
19. A 24-hour dashboard with 5,000 series and 1-minute step returns roughly how many points?
20. Outline a runbook separating "not scraped", "window lacks samples", and "Graph step skipped existing data".

**Guided answers:**

1. S is raw sample collection schedule; W is function window; Δ is graph evaluation timestamps; E is rule cadence.
2. Roughly one sample due to the left-open boundary; `rate` needs at least two samples.
3. Timestamps `12:00:15`, `:30`, `:45`, and `12:01:00`.
4. `(60×60)/30 + 1 = 121` points.
5. Step only evaluates the query more often, without altering the scrape schedule.
6. Longer W makes `rate` steadier yet smoother, hiding brief fluctuations.
7. No; it only finds the maximum among actually collected samples.
8. `max_over_time(gauge[1m])`, with W covering the peak sample.
9. `rate` inspects the whole window and extrapolates; `irate` inspects only the last two samples.
10. Calculated W is too short relative to real S, so `rate` can return empty.
11. `max(30+15, 4×15) = 60s`.
12. Because it is a Grafana-specific variable that Prometheus does not substitute.
13. Stair-stepped line repeating the same recorded sample within lookback.
14. No; `up=0` on failed scrapes still counts as a sample.
15. Lookback picks the latest sample; stale markers can make the series vanish before the lookback limit.
16. One is data window W at each evaluation; the other is R, the span in hours/minutes of the whole chart.
17. `rate` looks at 5m of raw samples, subquery runs every 1m over 1h, max picks the largest value.
18. No; evaluation schedule, scrapes, pending timing, and real load introduce variance.
19. Roughly `5,000 × 1,441 = 7,205,000` points.
20. Check `up`/targets; `count_over_time`/W; finally Graph step and instant vs range functions.

## 16. Checklist and official references

Checklist before finalizing a dashboard or alert:

- [ ] Know the **actual scrape interval of the target** and any job overrides.
- [ ] `rate()/increase()` queries have windows with enough samples, neither too short nor too long for the goal.
- [ ] Counter resets are handled via `rate` before aggregation; Gauges never use `rate` arbitrarily.
- [ ] Graph step matches display range/pixel width; never mistake step for scrape interval.
- [ ] Reconciled raw data, timestamps, staleness, and lookback when gaps appear.
- [ ] Grafana data source Scrape interval, per-query Min step, and `$__rate_interval` are configured appropriately.
- [ ] Recording/alerting rules use **fixed windows**, with evaluation interval and `for` suited to targets.
- [ ] If queries use subqueries, specify inner resolution explicitly to avoid unexpected heavy load.
- [ ] Never conclude "no spikes occurred" when scrapes could have missed brief events.
- [ ] Accounted for series count, samples, output points, storage/CPU, and query access controls.

Official documentation to verify Prometheus/Grafana behavior for your running version:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, time boundaries, offset, subqueries, and lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `irate`, `increase`, `_over_time` functions, and extrapolation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query_range` with `start`, `end`, and `step`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule evaluation schedule and recorded series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — semantics of `for` and evaluation.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — `$__interval`, `$__rate_interval`, and window selection formulas.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/) — scrape interval mismatch errors and query inspector.

**Learning takeaway:** **scrape interval determines when raw samples arrive; the `[W]` window determines how much history a function uses per evaluation; query step determines at which timestamps the chart evaluates results**. Recording rules, lookback, and Grafana refresh follow their own schedules. When a chart "loses data", inspect all three cadences **S → W → Δ** before changing configs or concluding the application has an outage.
