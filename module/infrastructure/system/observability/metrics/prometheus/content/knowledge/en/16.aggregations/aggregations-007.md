# Computing rate Before Aggregating Counters That Can Reset Independently

## 1. The Problem: Summing Counters Before Computing Rates Can Be Severely Wrong

In **OBSERVABILITY_METRICS_PROMETHEUS**, every application instance, exporter, or process typically maintains its own Counters: HTTP request counts, error counts, bytes transferred, or jobs processed. Prometheus scrapes these Counters into **multiple time series**, stores them in TSDB, and queries them via PromQL to render Grafana charts and evaluate recording/alerting rules.

A Counter follows one primary rule: **it only increases or stays flat during the lifetime of the same counter; when a process restarts or a new counter is created, it can reset to 0**. Instances can restart **independently**. Therefore, if you sum cumulative Counter values across multiple instances into a single summed series before detecting resets, that sum **is no longer a single Counter with a clear lifecycle**.

The most important practical rule of this lesson:

```promql
# CORRECT: compute rate and handle resets per series before summing.
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Never replace it by taking the rate of an already-summed Counter:

```promql
# TYPE ERROR: sum() returns an instant vector; rate() expects a range vector.
rate(sum by (job) (http_requests_total{job="api"}))

# SYNTACTICALLY VALID via subquery, yet semantically WRONG:
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:30s]
)
```

The second expression uses a subquery to turn a sequence of **raw Counter sums across timestamps** into a range vector. Although the parser accepts it, per-instance reset information is destroyed. Furthermore, subqueries are usually heavier to evaluate across many steps.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain why Counters must have `rate()` applied **before** `sum()` when multiple sources can reset independently.
2. Work through a two-replica example by hand to spot **false spikes** or **masked resets**.
3. Use `sum by (...)` and `sum without (...)` without stripping source-identifying labels too early.
4. Distinguish `rate()`, `irate()`, `increase()`, and `resets()` in aggregated queries.
5. Apply the correct order to request rates, error ratios, network/disk metrics, and classic/native histograms.
6. Build recording/alerting rules, dashboards, and post-rolling-restart verification workflows.

## 2. Counters, Time Series, and Aggregations Are Not the Same

Suppose an API service has two replicas:

```text
http_requests_total{job="api",instance="api-1:8080"} 100
http_requests_total{job="api",instance="api-2:8080"} 200
```

These are **two independent Counters** because their label sets differ. They can grow at different speeds or restart at different times.

| Concept | Question answered | Example |
| --- | --- | --- |
| Raw Counter value | How much has the current counter accumulated since creation? | `http_requests_total{instance="api-1"}` |
| Rate of one Counter | Average increments per second in the window? | `rate(http_requests_total{instance="api-1"}[5m])` |
| Sum of rates | How many increments per second is the whole group handling? | `sum by(job)(rate(http_requests_total[5m]))` |
| Sum of Counter values | Total cumulative values of counters **at the queried timestamp**? | `sum by(job)(http_requests_total)` |

`sum(http_requests_total)` **runs and returns a number**, yet that does not mean it creates a reliable combined Counter for `rate`, especially when replicas restart at different times. A raw Counter sum is merely a snapshot of cumulative values, retaining no per-series reset history.

**Formula to remember:**

\[
\text{Group rate}(t)
= \sum_{i \in \text{series in group}}
\operatorname{rate}(C_i[t-W,t])
\]

Here `C_i` is instance `i`'s independent Counter and `W` is a window such as 5 minutes. In practice, Prometheus `rate()` **extrapolates to window boundaries** and compensates for resets, so it is not simply subtracting two endpoints and dividing strictly by `W`. The formula illustrates **operation order**, not pseudocode for Prometheus internals.

## 3. Why Must Resets Be Handled Per Instance?

```mermaid
flowchart TD
    A["Counter A<br/>100 → 110 → 4 → 14<br/>restarts at step 3"] --> RA["rate(A[5m])<br/>detects A's reset"]
    B["Counter B<br/>200 → 215 → 230 → 245"] --> RB["rate(B[5m])<br/>no reset"]
    RA --> GOOD["sum(rate(A), rate(B))<br/>semantically valid group rate"]
    RB --> GOOD
    A --> SUMBAD["sum(raw Counters)<br/>300 → 325 → 234 → 259"]
    B --> SUMBAD
    SUMBAD --> BAD["rate(sum)<br/>loses A's reset identity;<br/>can create false spikes"]
```

To compute rate, Prometheus inspects samples of **a single series** over time. For float Counters, a **drop from one sample to the next** is interpreted as a reset and adjusted when computing growth. Because A and B have independent lifecycles, Prometheus must see A and B **separately across the full range vector**.

### Hypothetical Data for Two Instances

Suppose each step below is **1 minute** apart; the table shows raw Counter values:

| Timestamp | A (restarts between t1 and t2) | B (no restart) | A + B |
| --- | ---: | ---: | ---: |
| t0 | 100 | 200 | 300 |
| t1 | 110 | 215 | 325 |
| t2 | 4 | 230 | 234 |
| t3 | 14 | 245 | 259 |

Step-by-step analysis:

| Interval | Change in A (accounting for reset) | Change in B | Semantically valid total increase | Raw sum change |
| --- | ---: | ---: | ---: | ---: |
| t0 → t1 | +10 | +15 | +25 | +25 |
| t1 → t2 | +4 after reset | +15 | **+19** | **-91** |
| t2 → t3 | +10 | +15 | +25 | +25 |
| **All three intervals** | **+24** | **+45** | **+69** | Last sum - first sum = -41 |

Assumption in this example: after resetting, A starts again from 0, and the first measurement after reset is 4. **We do not know the exact events between scrapes around the restart**, so "+4" is the inferable increase from observed samples, not absolute truth for every request.

### What Happens If `rate` Runs on the Summed Series?

The summed series drops from **325 down to 234**, so `rate()`'s reset detector on the summed series interprets **the entire sum as having reset**. Under Counter reset compensation, that step easily appears as contributing **234** instead of **19**. In this simplified trace, the reset-adjusted total increase of the summed series becomes close to **25 + 234 + 25 = 284**, whereas the per-series increase sum is only **69**.

**The numbers 284 and 69 illustrate reset adjustment between consecutive samples**, not a claim that running `rate(...[5m])` in Prometheus returns exactly `284/180` or `69/180`: `rate()` also extrapolates to window edges and depends on scrape timestamps. The key lesson is that **summing first loses independent resets**, causing false spikes.

## 4. An Even More Dangerous Case: A Reset Masked by Another Series's Growth

Not every reset pulls the sum downward. Suppose instance A resets while instance B grows rapidly:

| Timestamp | A | B | Sum |
| --- | ---: | ---: | ---: |
| t1 | 50 | 220 | 270 |
| t2 | 2 (after reset) | 280 | 282 |

During t1 → t2:

- A drops from 50 to 2: the Counter algorithm detects A's reset and computes post-reset observed growth of **+2**.
- B grows 220 → 280: growth **+60**.
- Semantically valid total increase per Counter: **2 + 60 = 62**.
- Raw sum increases 270 → 282: only **+12**, showing **zero sign of a reset**.

If `rate()` runs on the summed series, Prometheus sees a sequence growing **270 → 282**, with no drop to trigger reset detection for A. Group rate gets **underestimated**, and responders may miss that process A restarted.

Thus, the error of "aggregate first, rate second" cuts **both ways**:

1. Sum drops when one source resets → **false spike** because the whole sum appears to reset.
2. Sum still rises thanks to other sources → **masked reset**, underestimating the true rate.

**It cannot be fully repaired from an already-recorded summed series**, because per-source identity was discarded. To compute accurately, preserve per-instance Counters until `rate()` finishes.

## 5. Right and Wrong PromQL Syntax: From the Type System Perspective

### Right: `rate` Each Series, Then `sum` by Group

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Type trace from inside out:

| Expression | Type | What is preserved? |
| --- | --- | --- |
| `http_requests_total{job="api"}` | Instant vector | One current sample per series |
| `http_requests_total{job="api"}[5m]` | **Range vector** | Sample sequence for **each** label set/instance |
| `rate(...[5m])` | **Instant vector** | One rate/sec value per **individual series** |
| `sum by (job)(rate(...))` | **Instant vector** | One total rate per `job` |

### Type Error: `rate` Does Not Accept an Instant Vector

```promql
# Deliberately INVALID example:
rate(sum by (job) (http_requests_total{job="api"}))
```

`sum` takes an instant vector and returns an instant vector, whereas `rate` requires a **range vector**. Prometheus rejects the expression with a **type mismatch**.

### Runnable Yet Semantically Broken: Subquery After Sum

```promql
# Syntactically valid, yet loses individual resets.
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:30s]
)
```

The `[5m:30s]` subquery evaluates the raw Counter sum at every step, producing a range vector of sums. When `rate` runs, it sees only **one sum per job**, blind to individual instance resets. Worse, different steps may pick up samples from staggered scrapes, exposing the sum to lookback, staleness, and replica churn artifacts.

**Once you write `sum(rate(...))` properly, you do not need a subquery just to get Graph history.** HTTP `query_range` or Grafana evaluates the proper expression across timestamps.

## 6. `sum by` and `sum without`: Choosing Groups After Rate

Suppose Counters carry labels:

```text
http_requests_total{
  cluster="hcm-prod",
  job="api",
  service="orders",
  instance="10.0.1.1:8080",
  method="GET",
  status="200"
}
```

For rate by **cluster and service**, ignoring replicas:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

To keep `method` and `status` split out as well:

```promql
sum by (cluster, service, method, status) (
  rate(http_requests_total{job="api"}[5m])
)
```

To keep all labels except `instance`:

```promql
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

### How Do They Differ?

- `sum by (cluster, service)` **keeps only** those two labels in the output, dropping all other dimensions from the grouping key.
- `sum without (instance)` **drops** `instance` yet **keeps every remaining label**. If `pod`, `container`, `version`, or `region` exists, they still split groups. An author may think replicas are collapsed when they are not.
- When a rollout adds a new label to a metric, `without(instance)` silently alters group counts; `by(...)` usually creates a clearer contract for dashboards and recording rules.

**Pick grouping labels based on the operational question.** Never merge `cluster` when two clusters share `job="api"` yet are completely separate; never attach `user_id` or `request_id` to metric labels thinking you can "sum them away" at query time, because cardinality already hits TSDB.

## 7. Rate Functions Following the Same Ordering Rule

| Function | Input / output | Primary use | Reset note |
| --- | --- | --- | --- |
| `rate(v[5m])` | Range vector → instant vector | Counter rate/sec; steady charts and alerts | Adjusts resets per series |
| `irate(v[5m])` | Range vector → instant vector | Instant rate from **last two samples**; fast spikes | Must run per-series before aggregation |
| `increase(v[1h])` | Range vector → instant vector | Estimated increase over the window | Semantically `rate(v[1h])*3600`, extrapolated |
| `resets(v[1h])` | Range vector → instant vector | **Observed** Counter reset count | Must be applied to original series |

### `rate` for Alerts and Core Dashboards

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

`rate()` uses all samples in the window, compensates for Counter resets, and extrapolates to window boundaries. It is generally recommended for alerts, recording rules, and smooth rate charts.

### `irate` for Fast Fluctuations

```promql
sum by (job) (
  irate(http_requests_total[5m])
)
```

`irate()` relies mainly on the **last two samples** in the range vector. It swings wildly on request bursts, scrape jitter, or recent resets; avoid using it directly in alerts with `for`, because a single low point can reset pending state. **Order is still `irate` first, `sum` second.**

### `increase` for Estimated Count Growth

```promql
sum by (job) (
  increase(http_requests_total[1h])
)
```

Over a one-hour window, this estimates the Counter increase per job. Because of boundary extrapolation, `increase()` can return **fractional numbers** even for integer Counters. Do not call it an "exact per-request count" when scrapes are missed or exporters reset between scrapes.

### `resets` to Confirm Hypotheses

```promql
# How many Counter decreases were detected per series?
resets(http_requests_total{job="api"}[1h])

# Total observed resets across instances
sum by (job) (
  resets(http_requests_total{job="api"}[1h])
)
```

One process restart causes **many Counters in that same process** to reset; never sum across all metric names and call that unique restart count. `resets()` also has a limit: a reset followed by rapid growth past the previous value before the next scrape may go **undetected** in observed samples.

## 8. Operation Pitfall: `rate(sum(...))` and `sum(rate(...))` Do Not Commute

Mathematically, the derivative of a sum of smooth functions equals the sum of derivatives. Why can't you swap `rate` and `sum` in Prometheus?

Because **Counters are discrete quantities with independent resets**, and Prometheus `rate()` is a **sample-sequence algorithm** involving reset compensation and extrapolation. It is **not** simply taking a linear derivative of ideal continuous functions.

\[
\sum_i \operatorname{rate}(C_i)
\;\neq\;
\operatorname{rate}\!\left(\sum_i C_i\right)
\quad\text{when independent resets occur.}
\]

Reasons beyond resets include:

- **Staggered scrape times**: one replica is scraped at 10:00:01, another at 10:00:08.
- **Missing samples**: series do not always have identical point counts in the window.
- **Series appearing/disappearing** during rolling deployments or autoscaling.
- **Staleness/lookback**: the sum's membership can shift from step to step.
- **Extrapolation**: per-series `rate` extrapolates to window edges from different sample timestamps.

Even without resets, the two approaches can differ due to how samples and timestamps align. **Never generalize from one "under steady state they looked equal" example that swapping them is always safe.**

## 9. Rolling Restarts and Autoscaling: Why This Rule Matters in Production

In Kubernetes, a deployment replaces pod `api-7f84...` with `api-9a11...`. Each new process starts its Counter from 0. When scaling from 2 to 4 replicas, two fresh Counters appear alongside existing ones.

```mermaid
sequenceDiagram
    participant K as Kubernetes / orchestrator
    participant A as Replica A
    participant B as Replica B
    participant P as Prometheus
    K->>A: Restart A
    Note over A: Counter A resets to 0
    B->>B: B keeps serving requests
    P->>A: Scrape A
    P->>B: Scrape B
    Note over P: rate(A) sees A's reset;<br/>rate(B) sees normal increase
    P->>P: sum(rate(A),rate(B))
```

### Series Identity Must Distinguish Every Source

Prometheus normally attaches `job`, `instance`, and sometimes `pod`, `namespace`, and `cluster`. The final label set must ensure Counters **never collide**.

A severe mistake is using `metric_relabel_configs` to drop `instance` and `pod` **before writing to TSDB** in order to "merge replicas":

```yaml
# NOT RECOMMENDED example: can merge independent Counters
# into the same series identity.
metric_relabel_configs:
  - action: labeldrop
    regex: "instance|pod"
```

If metric names and remaining labels match, multiple targets emit samples under one identity, causing duplicates, out-of-order errors, or a corrupted pseudo-Counter whose resets cannot be resolved.

**Aggregation is a query-time operation**, not pre-ingest label stripping. Preserve source series so `rate` detects resets, then use `sum by(...)` to drop `instance`/`pod` from **the result**.

### Changing Instance Names on Deploy

With a new pod name, Prometheus sees a **brand-new series** rather than a drop inside the old series. `rate()` produces output only once the new series has at least two samples in the window; total rate may dip briefly during handoff. **Rate before sum is semantically correct, though it does not guarantee gap-free charts during a rollout.**

## 10. The `rate[5m]` Window: Enough Samples and Stability

`rate()` requires a range vector with **at least two valid samples** per series to compute a rate. Suppose a job is scraped every 15 seconds:

```promql
rate(http_requests_total{job="api"}[5m])
```

A 5-minute window usually contains enough samples to smooth short jitter and tolerate occasional missed scrapes. However, 5 minutes **is not mandatory**; choose it based on scrape frequency, incident duration to detect, and acceptable noise.

| Scenario | Window too short | Window too long |
| --- | --- | --- |
| Newly started target | Lacks two samples → empty rate | Includes earlier load regimes |
| Occasional scrape failure | Can produce gaps | Can mask brief outages |
| Short request bursts | More visible variation, noisier | Smooths out and slows reaction |
| Multi-day/week dashboard | Step vs. range mismatch causes confusion | Must balance query cost |

### Graph Step Is Not the Rate Window

In Grafana:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

`$__rate_interval` is a macro **substituted by Grafana before sending PromQL**, not valid raw PromQL in the Prometheus expression browser. Grafana picks a range safely larger than the scrape interval to avoid under-sampled windows, though data source settings and scrape interval must still be configured accurately.

`query_range.step` controls **spacing between evaluations**. `[5m]` controls **raw samples read for each evaluation**. Lowering step to 5 seconds does not make Prometheus scrape extra samples between actual HTTP GETs.

## 11. Total Service Requests/Sec and 5xx Error Ratio

Suppose an application exports the Counter:

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}
http_requests_total{job="api",instance="a",method="GET",status="500"}
http_requests_total{job="api",instance="b",method="GET",status="200"}
http_requests_total{job="api",instance="b",method="GET",status="500"}
```

### Total HTTP Requests/Second

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

### 5xx Requests/Second

```promql
sum by (job) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

### 5xx Error Ratio

```promql
sum by (job) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Both numerator and denominator compute per-series `rate` before aggregating.** Both sides retain the same `job` label so vector matching pairs them cleanly. When monitoring multiple clusters sharing `job`, use `sum by (cluster, job)` on **both sides**.

**At zero traffic:** the denominator can be 0 or absent, yielding `NaN` or empty results. Never unconditionally display "0% errors" when scrapes may be missing. For SLOs and error budgets, require **sufficient traffic and data**.

### Breakdown by Route Template

```promql
sum by (job, route) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

The `route` label should be a **route template** like `/orders/{id}`, not a URL containing order IDs. Running `rate` before `sum` **does not solve cardinality** if instrumentation injects `request_id` or dynamic URLs.

## 12. Classic Histograms: Bucket Counters Also Reset Independently

A classic histogram emits float series:

```text
http_request_duration_seconds_bucket{job="api",instance="a",le="0.1"}  200
http_request_duration_seconds_bucket{job="api",instance="a",le="0.5"}  450
http_request_duration_seconds_bucket{job="api",instance="a",le="+Inf"} 500
http_request_duration_seconds_count{job="api",instance="a"} 500
http_request_duration_seconds_sum{job="api",instance="a"} 70.2
```

Each `_bucket` is a **cumulative Counter up to `le`**, `_count` counts observations, and `_sum` sums observation values. For non-negative durations, `_sum` also behaves like a Counter; if **negative observations** occur, `_sum` can legitimately decrease and `rate()` on classic `_sum` may misinterpret it as a reset. That is a known design caveat, not a reason to skip `rate`-before-`sum` on bucket and count Counters.

### Correct p95: Rate Each Bucket, Then Sum by `le`

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Order:

1. `_bucket{instance="a",le="0.1"}[5m]`, `_bucket{instance="b",le="0.1"}[5m]` ... keep each instance's Counter isolated.
2. `rate()` detects resets and returns bucket increments/sec per series.
3. `sum by (job,le)` sums rates across instances **sharing the same bucket boundary**.
4. `histogram_quantile(0.95, ...)` interpolates p95 on the **pooled** distribution.

**Preserve `le`** when aggregating classic histograms before `histogram_quantile`. Dropping `le` removes bucket boundaries required to estimate quantiles.

### Wrong: Sum Raw Bucket Counters Before Rate

```promql
# Evaluates via subquery yet fails to handle independent resets.
histogram_quantile(
  0.95,
  rate(
    (sum by (job, le) (
      http_request_duration_seconds_bucket{job="api"}
    ))[5m:30s]
  )
)
```

Besides masking resets, summed buckets suffer from staggered scrapes and replica churn changing group membership.

### Average Latency from `_sum` and `_count`

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

This is **mean latency** as total duration divided by total requests, **not p95**. Never take `avg` of per-instance mean latencies if instances receive unequal traffic. For non-negative observations, the classic `_sum/_count` ratio above is standard and far more accurate than unweighted averages across replicas.

## 13. Native Histograms: Rate the Whole Histogram Before Aggregating

Prometheus supports **native histograms**, where a single time series stores **histogram samples** instead of many separate `le` float bucket series. A Counter histogram tracks count, sum, and bucket populations, and each replica's histogram series can still reset **independently**.

```promql
# Native histogram, valid only when the metric is genuinely native.
sum by (job) (
  rate(http_request_duration_seconds{job="api"}[5m])
)
```

`rate()` handles **histogram Counter resets per series**, and `sum` merges the resulting rate histograms. Never sum raw **Counter histograms across replicas** before applying `rate()` via a subquery.

### Fleet-Wide Native Histogram Quantile

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Unlike classic histograms, native histograms **do not require keeping `le`** when aggregating. Ensure the metric name matches the actual emitted native histogram rather than blindly appending `_bucket`.

### Average from Native Histograms

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Or:

```promql
sum by (job) (
  histogram_sum(rate(http_request_duration_seconds{job="api"}[5m]))
)
/
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

Both follow the rule: **rate each Counter histogram before aggregating across replicas**.

**Limitations:** If a range mixes float and native histogram samples, `rate` may drop the series with a warning. If native histograms have incompatible bucket layouts or `sum` mixes floats and histograms, PromQL may also drop groups with annotations. During histogram migrations, check query API warnings/infos, compatibility, and cardinality.

## 14. Node Exporter: CPU, Disk, and Network Follow the Same Rule

### CPU Seconds Counter per Logical CPU

`node_cpu_seconds_total{cpu="0",mode="idle"}` is a cumulative time Counter. For non-idle fraction on each machine:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

`rate` runs before `avg by(instance)` aggregates across logical CPUs. Each CPU/mode has its own Counter. **Never take `rate` of a raw `sum` of CPU seconds and call it CPU %**; you must also account for CPU count and `mode` semantics.

### Network Bytes/Sec Across Interfaces

```promql
# Total receive bytes/sec across selected interfaces, per host
sum by (instance) (
  rate(node_network_receive_bytes_total{
    job="node",device!~"lo|veth.*"
  }[5m])
)
```

Rate-before-sum handles per-interface Counter resets on driver resets or host reboots. Still, select interfaces carefully: bridges, overlays, VLANs, and physical NICs can count **the same traffic at multiple layers**; doing `rate` properly does not guarantee the sum matches physical wire traffic if virtual interfaces are included.

### Disk Bytes/s per Host

```promql
sum by (instance) (
  rate(node_disk_read_bytes_total{job="node",device!~"loop.*"}[5m])
)
```

With RAID/LVM/device mapper, multiple devices sit atop the same I/O. Pick the right device layer and keep `instance` to spot which host is bottlenecked.

## 15. Recording Rules: Record the Proper Rate, Not a Raw Counter Sum for Later Use

Recording rules save CPU when Grafana and alerts share expensive aggregations. Always record **reset-adjusted rates**, never a summed raw Counter intended to be `rate()`d later.

```yaml
groups:
  - name: api-rate-recordings
    interval: 30s
    rules:
      - record: job_cluster:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: job_cluster:http_errors_5xx:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
```

Once loaded via `rule_files`, Prometheus provides:

```promql
job_cluster:http_requests:rate5m
job_cluster:http_errors_5xx:rate5m
```

These are **Gauge-like derived series** (precomputed rates at each rule evaluation), **not cumulative Counters**. Never run:

```promql
# SEMANTIC ERROR: taking rate of an already-computed rate.
rate(job_cluster:http_requests:rate5m[5m])
```

To smooth further, widen the source `rate` window or use Gauge-appropriate functions on the recorded series—never call Counter `rate` a second time.

### Recording Rule Anti-Pattern to Avoid

```yaml
groups:
  - name: unsafe-counter-rollup
    rules:
      - record: job:http_requests_total
        expr: |
          sum by (job) (http_requests_total)
```

If someone later runs `rate(job:http_requests_total[5m])`, they are computing rate **over a raw Counter sum that already lost reset information**. Naming it with `_total` also tricks readers into thinking it is a single-lifecycle Counter. A raw Counter sum is fine only for a very specific snapshot need, **never as the default input for throughput/SLO calculations**.

## 16. Alerting: Rate Thresholds, Error Rates, and Resets

### Low Total Request Rate Alert

```yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - alert: ApiTrafficRateLow
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api"}[5m])
          ) < 1
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Low API request rate on {{ $labels.cluster }}"
```

**This alert makes sense only if the system genuinely requires at least 1 req/sec.** An API with valid zero traffic off-hours will false-alarm on a static threshold. Furthermore, if all series disappear, `sum(rate(...))` returns an **empty vector** instead of 0; `< 1` will not catch missing data.

### Error Ratio Alert with Traffic Guard

```promql
(
  sum by (cluster, job) (
    rate(http_requests_total{job="api",status=~"5.."}[5m])
  )
  /
  sum by (cluster, job) (
    rate(http_requests_total{job="api"}[5m])
  )
) > 0.05
and on (cluster, job)
(
  sum by (cluster, job) (
    rate(http_requests_total{job="api"}[5m])
  ) > 1
)
```

Detects **error ratio > 5%** in groups with traffic > 1 req/sec. This is an example; tune thresholds per SLO. **Scrape failure and missing-target alerts must still exist separately**, because this expression becomes empty when metrics vanish.

### Alerting on Frequent Counter Resets

```promql
resets(http_requests_total{job="api"}[30m]) > 2
```

Instead of aggregating rates, this locates **instances/series** with repeated Counter drops. Use it only as a supporting signal: not every Counter reset means a process crash, as instrumentation or exporters may reinitialize counters intentionally.

## 17. Missing Data, Staleness, and Summing Over Surviving Series

`sum(rate(...))` is **accurate over the selected series that have data**, yet it cannot guarantee all expected replicas are alive.

Suppose a deployment requires four replicas, and one disappears from discovery. The total query still returns the rate of the three survivors. Immediately after disappearance, **old raw samples** may remain inside `[5m]` and contribute to `rate` briefly depending on timestamps and staleness.

### Check Scrape Status Separately from Throughput

```promql
# Target still tracked, but scrape failed
up{job="api"} == 0

# Whole job selector has zero targets
absent(up{job="api"})

# Present target count below fixed 4 (only if 4 is an actual contract)
(count(up{job="api"}) or vector(0)) < 4
```

In autoscaling setups, never hardcode 4 if desired replicas vary; pull desired count from the orchestrator or expected discovery sources.

### Why `or vector(0)` Does Not Cure All Gaps

```promql
sum(rate(http_requests_total{job="api"}[5m])) or vector(0)
```

This emits 0 when the query returns no series. Yet **No data differs from traffic = 0**: during scrape/TSDB outages, fake zeros make dashboards look clean while misleading SLO investigations. Only use zero fallbacks under an **explicit contract** alongside independent health alerts.

## 18. Why Can a Sum of `rate`s Jump During a Rollout Even When Ordered Correctly?

When a new pod starts at `t0` with just one Counter sample, `rate(new_pod[5m])` lacks two samples and produces nothing. Once a second sample arrives, that pod's rate joins the sum.

Meanwhile, the old pod's series can still hold samples inside the range selector briefly after dropping out of instant selectors. Consequently:

- Total rate can shift due to **group membership changes**.
- Some chart points reflect the **lookback window** rather than strictly instantaneous state.
- Ingestion timestamps, query `step`, and `scrape_interval` all influence rollout shapes.

**Rate before sum protects against independent resets, not against every sampling artifact.** To smooth transitions: pick wide enough windows, scrape steadily, keep unique labels, and monitor target health and replica counts alongside throughput.

### Diagnosing a Spike in the Sum

```promql
# 1. Per-instance rate
rate(http_requests_total{job="api"}[5m])

# 2. Properly computed total rate
sum by (job) (rate(http_requests_total{job="api"}[5m]))

# 3. Observed resets
resets(http_requests_total{job="api"}[30m])

# 4. Are samples present in the window?
count_over_time(http_requests_total{job="api"}[5m])

# 5. Are targets scraping cleanly?
up{job="api"}
```

If the total spikes right when a replica resets, confirm the query uses `sum(rate(...))` rather than a raw Counter sum recording rule. If order is already right, inspect real causes: traffic surge, new routes, scrape gaps, label changes, or duplicate series.

## 19. Comparing Prometheus Against Hand Calculation from Samples

A three-step verification:

1. Fetch **per-instance raw samples** over the desired interval using an instant query with a range selector:

   `http_requests_total{job="api"}[5m]`
2. Note every **decrease** between consecutive samples **within each instance**.
3. Compare per-series `rate(http_requests_total[5m])` against `sum(rate(...))`. Sum the **computed rates**, never the raw Counter values first.

**Caution:** Do not demand `rate` equal `(last_sample - first_sample) / 300` in every case. Prometheus adjusts for Counter resets and **extrapolates to window edges**, so results differ from naive endpoint subtraction.

### Why Inspect Both Raw Counters and Rates?

- Raw Counters reveal process restarts/resets, though cumulative numbers do not directly show throughput.
- `rate()` yields throughput/sec; returns empty when samples are insufficient.
- `resets()` reports **observed** resets.
- `up` reflects scrape success, not whether Counters are incrementing.
- `scrape_samples_scraped` and `scrape_duration_seconds` help verify collection quality.

## 20. Hands-On Lab in the Prometheus UI

Assume the environment has a job `api` with at least two instances exposing `http_requests_total`. If the real metric has another name (such as `http_server_requests_seconds_count` in Spring Boot/Micrometer), substitute the exact name everywhere; never assume every exporter shares the same name.

### Step 1 — Verify Series Identity

```promql
http_requests_total{job="api"}
```

In Table view, inspect `job`, `instance`, `pod`, `status`, and `method`. If series from two replicas share **the exact same full label set**, fix instrumentation or relabeling before continuing.

### Step 2 — Plot Raw Counters per Replica

```promql
http_requests_total{job="api"}
```

In Graph view, filter by `instance` to see monotonically rising lines and drops near 0 on restart. Notice two lines can reset at **different times**.

### Step 3 — Compare Per-Series Rates

```promql
rate(http_requests_total{job="api"}[5m])
```

Each source labelset gets its own rate. With `status/method` labels, every combination is a distinct series.

### Step 4 — Aggregate Rates

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Verify that the sum matches the individual rate series shown in Table view at **the same evaluation time**.

### Step 5 — Compare Against Raw Counter Sum

```promql
sum by (job) (
  http_requests_total{job="api"}
)
```

At a single timestamp, this is merely a **sum of cumulative values**; over time it jumps up and down as replicas restart. **Do not interpret it as throughput**.

### Step 6 — Inspect Resets

```promql
resets(http_requests_total{job="api"}[1h])
```

Compare instance labels and reset counts against deployment/restart logs. If no reset shows up despite a suspected restart, labels may have changed or the reset occurred too fast between scrapes; check `process_start_time_seconds` if available.

### Step 7 — Use `increase`

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

Instead of rate/sec, this returns estimated growth over one hour. Compare it with `sum(rate(...[1h])) * 3600` at the same timestamp.

### Step 8 — Observe Around a Controlled Rollout

Only in an **authorized test environment**, restart one replica or observe an existing rollout. Compare `sum(rate(...))` with per-instance rates and `resets`. Never restart production just to demonstrate a PromQL lesson.

## 21. Scenarios That Commonly Produce Wrong Results

| Error | Symptom | How to fix |
| --- | --- | --- |
| `rate(sum(counter))` | Parser/type checker raises type error | `sum(rate(counter[5m]))` |
| Subquery over raw Counter sum | False spikes or masked resets | Rate each Counter before aggregating |
| Recording rule storing raw Counter sum then taking rate | Wrong chart during rolling restarts | Record `sum(rate(...))` instead |
| `sum by(job)` merges multiple clusters | Cluster throughputs summed together | Keep `cluster`, `service` in grouping key |
| `sum without(instance)` still keeps `pod` | More groups than expected | Use explicit `sum by(...)` contract |
| Dropping `instance` in metric relabeling pre-ingest | Collisions or duplicate samples | Keep original Counter identity until after `rate` |
| Using `irate` for long-term alerts | Noisy paging or broken `for` duration | Use `rate` with an appropriate window |
| Using `rate` on a RAM Gauge | Semantically nonsensical output | Query Gauge directly with Gauge functions |
| Treating `increase` as exact integer request count | Decimal values due to extrapolation | Treat as estimated growth; use logs for exact counts |
| Classic histogram bucket sum drops `le` | `histogram_quantile` lacks bucket boundaries | `sum by(le,job)(rate(..._bucket[5m]))` |
| Averaging per-replica mean latencies | High- and low-traffic replicas weighted equally | Sum `rate(_sum)` divided by sum `rate(_count)` |
| No rate for a brand-new pod | Window lacks two samples | Wait for scrapes; do not fake 0 |
| Total rate stays non-zero when a pod dies | Surviving pods/historical samples still contribute | Monitor `up` and replica counts separately |
| Unbounded `user_id` label on Counter | High cardinality, slow queries | Keep instrumentation labels bounded |

## 22. Case-Study Exercises with Answers

### Exercise 1 — Choose the Correct Expression

**Prompt:** Five API replicas emit Counter `http_requests_total`, which resets independently when each replica restarts. Write the expression for total requests/sec.

**Answer:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Because `rate()` resolves resets per series prior to aggregation.

### Exercise 2 — Hand-Calculate a Reset

**Prompt:** A: 110 → 4 (restarts, resets to 0), B: 215 → 230. What is the reset-adjusted observed increase?

**Answer:** A contributes about **4** post-reset, B contributes **15**; total **19**. The raw sum drops 325 → 234 (by 91), which cannot be used for request rate.

### Exercise 3 — Masked Reset

**Prompt:** A: 50 → 2 (reset), B: 220 → 280. Raw sum 270 → 282. Why is `rate` on the raw sum lower than reality?

**Answer:** The raw sum only grew by 12 so no reset is visible, whereas per source the observed increase is **2 + 60 = 62**. A's reset information was lost.

### Exercise 4 — Goal Is Request Count in 1 Hour

**Prompt:** You want estimated request increase, not requests/sec.

**Answer:**

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

`increase` also handles per-series resets and extrapolation, so it may return decimals.

### Exercise 5 — Why Didn't `sum without(instance)` Merge Everything?

**Prompt:** Series carry both `instance` and `pod`. `sum without(instance)(rate(...))` returns many rows for the same job.

**Answer:** `without(instance)` still keeps `pod`. Use `sum by(job,cluster)(rate(...))` if you want one group per cluster/job, or drop the extra label intentionally after inspecting the full labelset.

### Exercise 6 — Should Error Ratios Use `rate` Before Aggregation?

**Answer:** Yes. Both the 5xx numerator and total denominator must run per-series `rate(counter[5m])`, then `sum by(job)` before dividing. Never divide cumulative raw Counter sums; the result would not be the recent-window error ratio.

### Exercise 7 — Native Histogram

**Prompt:** Need job-wide p95 from native histogram `http_request_duration_seconds` across replicas.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

`rate` processes Counter histograms per replica, then `sum` merges distributions prior to estimating p95.

### Exercise 8 — Classic Histogram

**Prompt:** Need job-wide p95 from classic `http_request_duration_seconds_bucket`.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Must retain `le` in classic bucket aggregation.

### Exercise 9 — Alert When Traffic Suddenly Drops to 0

**Prompt:** After all targets leave discovery, is `sum(rate(counter[5m])) < 1` guaranteed to fire?

**Answer:** No. The result may become empty and stop alerting, or retain stale historical contributions briefly. Pair it with `absent(up{job=...})`, expected target checks, and `up==0` alerts for scraped targets.

### Exercise 10 — Can You Use `rate` When Summing RAM?

**Prompt:** Want total available RAM across hosts from `node_memory_MemAvailable_bytes`.

**Answer:** That is a Gauge; use `sum(node_memory_MemAvailable_bytes{job="node"})` if fleet-wide free RAM is truly the question; **never use `sum(rate(...))`**.

### Exercise 11 — CPU %

**Prompt:** Why does non-idle CPU % per host use `avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))` rather than `sum(node_cpu_seconds_total)`?

**Answer:** CPU seconds Counters accumulate per logical CPU/mode. You need the idle time rate per CPU, then **average** across CPUs to get a 0–1 host fraction; summing raw cumulative Counters is not utilization %.

### Exercise 12 — Recording Rule Named `_total`

**Prompt:** A team saves `record: job:http_requests_total` with `expr: sum by(job)(http_requests_total)` and later runs `rate(job:http_requests_total[5m])`. What is the flaw?

**Answer:** The summed Counter drops or fails to drop arbitrarily across independent resets. A better recording rule stores **`sum by(job)(rate(http_requests_total[5m]))`** with a rate name like `job:http_requests:rate5m`.

## 23. Pre-Production Query Review Checklist

1. Is the source metric actually a **Counter** (or counter histogram), not a Gauge?
2. Is the Counter maintained independently per **process/instance/CPU/device** and able to reset separately?
3. Are `rate()`/`irate()`/`increase()` run **per series before `sum`/`avg`**?
4. Is a subquery being used to run `rate` over raw Counter sums? If so, redesign it.
5. Are source-identifying labels (`instance`/`pod`, etc.) kept intact long enough for reset detection before aggregation?
6. Is there any risk of two source series **colliding** because relabeling dropped labels pre-TSDB?
7. Does `sum by(...)` preserve distinguishing keys like `cluster`, `service`, and `route` per the real question?
8. Does `[5m]` contain enough samples relative to `scrape_interval` and required stability?
9. When replica counts change, are **series appearance/disappearance** effects accounted for alongside resets?
10. Does the dashboard distinguish `No data` from genuine zero throughput?
11. For error ratios, do numerator and denominator share grouping labels and both apply **rate before sum**?
12. For classic histograms, is `le` preserved when aggregating before `histogram_quantile()`?
13. For native histograms, is `rate(histogram[...])` run before `sum`, and are mixed-sample warnings checked?
14. Have you avoided unweighted averaging of per-replica latency means in favor of count-weighted `_sum/_count`?
15. Do recording rules use `:rate5m` naming instead of creating fake summed `_total` Counters?
16. Do traffic/error alerts account for **missing targets, failed scrapes, zero traffic, and low sample counts**?
17. Are `resets()` and restart logs used when verifying anomalies, keeping reset-detection limits in mind?
18. Is cardinality bounded without dynamic IDs in labels?
19. Were PromQL Table and Graph views inspected at **matching timestamps**, along with scraped sample counts?
20. Was the **one-replica-resets while another surges** scenario tested to confirm no false spikes or missed resets?

**Summary:** To compute reliable throughput across multiple Counters that restart independently, **always run `rate()` on each time series first, then `sum()` the per-series rates in each group**. This is not merely a syntax requirement: it lets Prometheus **detect resets on the exact source Counter**. The exact same principle holds for `irate()`, `increase()`, classic histogram buckets, and native counter histograms. Combining proper ordering with stable source labels, well-sized windows, and `up`/inventory monitoring keeps Grafana dashboards, recording rules, and alerts free from both **false spikes** and **silent undercounts**.

### Official References

- [Prometheus – Query functions: rate, irate, increase, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators: sum, by, without, and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Histograms and summaries: rate before aggregation](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms: counter resets and aggregation](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Querying basics: range selectors, subqueries, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
