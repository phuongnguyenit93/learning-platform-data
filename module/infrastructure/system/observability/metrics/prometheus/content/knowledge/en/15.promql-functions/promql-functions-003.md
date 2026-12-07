# increase and its relationship to per-second rate over a window

When on call for an API service, operators often ask two different questions: **"Roughly how many requests occurred in the past 5 minutes?"** and **"On average, how many requests per second are happening right now?"**. PromQL provides two closely related functions to answer them: <code>increase()</code> and <code>rate()</code>. Both rely on **Counter** changes within a time window, but one expresses the **increase across the entire window**, while the other expresses the **average rate per second**.

The two functions share a simple semantic relationship:

~~~text
increase(counter[window]) = rate(counter[window]) × seconds_in_window

Example: window = 5m = 300 seconds
rate     ≈ 2 requests/second
increase ≈ 600 requests in 5 minutes
~~~

However, you must **not** treat <code>increase()</code> as simply "subtracting the oldest counter value from the newest counter value". Prometheus also handles **counter resets**, scrape timestamps that do not align with window boundaries, and **extrapolation** toward both ends of the interval. Consequently, the result can be a **decimal number**, even when the underlying counter counts only integer events.

Within the **PromQL Functions** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson connects sample collection per scrape interval, PromQL window semantics, label design, recording/alerting rules, Grafana, and TSDB/cardinality cost. The goal is to pick the right query for traffic, event counts, SLOs, and incident investigation—without mistaking a **metrics estimate** for an **exact transaction ledger**.

## 1. Learning objectives

After this lesson, you will be able to:

- State the signature <code>increase(v range-vector)</code>, input/output types, suitable metric types, and unit semantics.
- Convert between two views of the same window: **total increase** and **per-second rate**.
- Explain a quantitative example with scrape timestamps, start/end marks, and extrapolated values.
- Understand how <code>increase()</code> detects Counter resets, along with limitations when samples are missed.
- Distinguish <code>increase()</code>, <code>rate()</code>, <code>irate()</code>, <code>delta()</code>, and <code>resets()</code>.
- Compute multi-instance increases by **calculating increase/rate per series before aggregating**.
- Choose windows according to scrape interval/sensitivity and understand the difference between <code>[5m]</code> and an HTTP range query.
- Write PromQL queries, alert examples, recording rules, HTTP API checks, and Grafana panels with proper verification.

## 2. Counter as a prerequisite

A **Counter** is a cumulative metric that can increase over time and is typically reset to its initial value when the process restarts. Example:

~~~text
http_requests_total{job="api",instance="api-1",status="200"} 10240
checkout_orders_created_total{service="checkout",instance="pod-a"} 580
process_cpu_seconds_total{job="api",instance="api-1"} 125.7
~~~

The first two counters count **events**; the third measures **cumulative CPU seconds**. Both are Counters, yet **the output unit of increase differs**.

| Metric | Source value | <code>rate(metric[5m])</code> | <code>increase(metric[5m])</code> |
|---|---|---|---|
| <code>http_requests_total</code> | Cumulative request count | requests/second | requests increased over 5 minutes |
| <code>checkout_orders_created_total</code> | Cumulative order-commit events | orders/second | orders increased over 5 minutes |
| <code>process_cpu_seconds_total</code> | Cumulative CPU seconds | CPU seconds/real second (approx. CPU cores) | CPU seconds consumed in 5 minutes |
| <code>node_network_receive_bytes_total</code> | Cumulative bytes received | bytes/second | bytes received in 5 minutes |

**A Counter is not a Gauge.** For instance, <code>memory_usage_bytes</code>, <code>queue_depth</code>, and <code>temperature_celsius</code> can increase **and decrease** during normal operation; they are unsuitable for <code>increase()</code>. To compare start/end values of a Gauge, consider <code>delta()</code> or <code>idelta()</code> depending on the specific question.

### A Counter reset does not mean "negative events" occurred

Suppose:

~~~text
12:01  http_requests_total = 900
12:02  http_requests_total = 915
12:03  JVM restart, new counter = 4
12:04  http_requests_total = 17
~~~

Subtracting <code>17 - 900 = -883</code> is clearly not the number of requests that occurred. <code>increase()</code> and <code>rate()</code> are designed to handle **decreases treated as resets**, rather than interpreting them as negative traffic.

## 3. Exact definition of <code>increase()</code>

Syntax:

~~~promql
increase(v range-vector)
~~~

<code>v</code> must be a **range vector**—a collection of historical samples for one or more series, selected using <code>metric[window]</code>. Examples:

~~~promql
increase(http_requests_total{job="api"}[5m])
increase(checkout_orders_created_total{environment="prod"}[1h])
increase(node_network_receive_bytes_total{device="eth0"}[15m])
~~~

At **each evaluation timestamp** <code>t</code>, the expression <code>metric[5m]</code> retrieves raw samples within the 5-minute window ending at <code>t</code>. Prometheus computes the increase **per series**, automatically adjusts for detected resets, and **extrapolates** to the full window boundaries.

The output of <code>increase()</code> on standard counters is an **instant vector**: one increase value per label set (if sufficient data exists). If the input is a native histogram with counter semantics, the function can return an increased histogram across its components, not solely a float scalar.

**Important condition:** sufficient samples must exist to compute change. For a float Counter, a series with fewer than two suitable samples in the window cannot produce a meaningful increase value and typically yields no result for that series. Do not automatically substitute missing data with 0.

### Relationship to <code>rate()</code>

Per the official Prometheus documentation, <code>increase()</code> is semantically equivalent to <code>rate()</code> **multiplied by the number of seconds in the window**:

~~~promql
# Counter increase over 5 minutes.
increase(http_requests_total{job="api"}[5m])

# Same unit and semantics; usually produces matching results.
rate(http_requests_total{job="api"}[5m]) * 300

# Per-second average rate; unit is requests/second.
rate(http_requests_total{job="api"}[5m])
~~~

Do not write <code>rate(metric[5m]) * 5</code> when aiming for **events over 5 minutes**: a 5-minute window has **300 seconds**, not 5 seconds.

## 4. Diagram: from samples to two answers

~~~mermaid
flowchart TD
    A["Counter samples<br/>per scrape, possibly uneven"] --> B["Range selector [5m]<br/>raw samples in window"]
    B --> C["Detect resets<br/>and extrapolate boundaries"]
    C --> D["rate(counter[5m])<br/>unit: events/second"]
    D --> E["Multiply by 300 seconds"]
    E --> F["increase(counter[5m])<br/>estimated increase / 5 minutes"]
    D --> G["Rate charts / rate alerts"]
    F --> H["Total change stats / window reports"]
~~~

This is a **semantic** diagram explaining how the two functions relate; it does not necessarily depict every internal execution and optimization step of the PromQL engine. The key point: <code>increase()</code> does not merely inspect the last two timestamps; it uses **multiple samples in the range vector** and Counter-aware logic.

## 5. Numerical example: why last minus first can differ from increase

Assume Prometheus scrapes <code>demo_requests_total</code> **every 60 seconds** and values increase steadily. Querying at **12:05:00** with a **5-minute** window:

~~~promql
increase(demo_requests_total{instance="api-1"}[5m])
rate(demo_requests_total{instance="api-1"}[5m])
~~~

Illustrative sample table:

| Sample timestamp | Value |
|---|---:|
| 12:00:30 | 100 |
| 12:01:30 | 112 |
| 12:02:30 | 124 |
| 12:03:30 | 136 |
| 12:04:30 | 148 |

There is no sample at exactly **12:00:00** or **12:05:00**, even though the query window is <code>(12:00, 12:05]</code> under Prometheus 3.x semantics.

### Taking the raw difference

~~~text
last - first = 148 - 100 = 48 requests
span between the two samples = 4 minutes = 240 seconds
observed rate = 48 / 240 = 0.2 requests/second
~~~

48 is the increase **between the two collected samples**, not necessarily the increase across the **entire 300 seconds of the window**.

### When Prometheus extrapolates to the boundaries

In this uniform example, samples are 60 seconds apart, with the first point 30 seconds after the left boundary and the last point 30 seconds before the right boundary. This is a clean case for extrapolating to both boundaries:

~~~text
rate(demo_requests_total[5m])     ≈ 0.2 requests/second
increase(demo_requests_total[5m]) ≈ 0.2 × 300
                                  ≈ 60 requests
~~~

**The result 60 does not contradict the raw difference 48**: they measure different spans. In this steady-growth example, extrapolation matches the rate outside the two scrape timestamps. In reality, requests may arrive in bursts, scrapes may drift off schedule, or samples may be missed; <code>increase()</code> is an **estimate from observed data**, not a transaction audit.

### Visualizing the timestamps

~~~text
12:00            12:01          12:02          12:03          12:04          12:05
|-----------------|--------------|--------------|--------------|--------------|
    12:00:30        12:01:30       12:02:30       12:03:30       12:04:30
       100             112            124            136            148
       ^------------------- 240 seconds, increase 48 ---------------^
|-------------------------- 300-second query window --------------------------|
   extrapolate ~30s at start                                      ~30s at end
~~~

Do not apply the formula <code>48 / 240 × 300</code> to **every** dataset as a complete specification of Prometheus. The engine also applies limits for gaps at the start/end, spacing between samples, resets, and edge cases; this example is chosen to illustrate the relationship in a simple scenario.

## 6. Boundary extrapolation: why decimals appear

A Counter typically increments by whole numbers:

~~~text
0, 1, 2, 3, 4, ...
~~~

Yet the expression:

~~~promql
increase(checkout_orders_created_total[5m])
~~~

can return <code>3.2</code> or <code>7.7</code> when estimated from samples not aligned with window boundaries. Why?

1. Prometheus needs to estimate the **Counter rate over the window** rather than merely counting jumps between two observed timestamps.
2. Scrape timestamps do not necessarily land at exact <code>t-5m</code> and <code>t</code>.
3. <code>rate()</code>/<code>increase()</code> includes **extrapolation** rules to boundaries to reduce distortion from sample spacing and missed scrapes.
4. The extrapolated time slice can correspond to **a fraction** of the average increment, yielding a decimal number.

**Do not round prematurely** just to make a transaction counter on a dashboard "look cleaner". Rounding only changes visual presentation and does not turn an estimate into an exact transaction count. If you need exact reconciled order counts for accounting, query the database/event store with clear transaction semantics; metrics are operational signals.

### When is extrapolation not extended across the whole window?

If the first sample is very far from the left boundary or the last sample is very far from the right boundary relative to the average scrape spacing, Prometheus limits extrapolation rather than assuming steady growth across long unobserved minutes. Furthermore, for Counters, backward extrapolation toward the start is constrained so it does not imply a negative cumulative starting value when appropriate.

Hence, there is no universal formula "always take last minus first and multiply by <code>window/(last_time-first_time)</code>" that holds in every case. To analyze an unusual result accurately, inspect real sample timestamps, actual scrape intervals, and resets.

## 7. Counter reset: what is handled and what is missing?

Suppose a container restarts between scrapes:

| Timestamp | Counter |
|---|---:|
| 12:00:30 | 100 |
| 12:01:30 | 112 |
| 12:02:30 | 4 *(just restarted)* |
| 12:03:30 | 16 |
| 12:04:30 | 28 |

Assuming this tracks cumulative requests for the same instance across process lifetimes, the drop **112 → 4** indicates a reset. Prometheus handles this drop under Counter rules and still extrapolates for the window if enough data is present.

~~~promql
increase(demo_requests_total{instance="api-1"}[5m])

# Detect reset-like drops in the window when data is sufficient.
resets(demo_requests_total{instance="api-1"}[5m])
~~~

### Meaning of reset compensation

Computing <code>28 - 100</code> directly produces an **absurd** negative request count. <code>increase()</code> detects the drop and adjusts to reflect the observed post-reset growth.

However, if additional requests arrived between the last scrape before restart and the restart itself, some events may **go undetected** from sparse samples. Prometheus cannot reconstruct every individual transaction from lost data. Likewise, multiple restarts between two scrapes may not be observable enough to count resets accurately.

A Counter decrease can also stem from an **instrumentation bug**, such as a developer using a Gauge named <code>_total</code>, or resetting manually without a restart. <code>increase()</code> will interpret that decrease under Counter semantics. This is why picking the right metric type is a prerequisite.

### Do not sum before handling resets

Two instances can restart at different times. If raw counters are summed before computing increase/rate, instance A's growth can mask instance B's reset, producing wrong results. The aggregation section below shows the right order.

## 8. <code>increase</code>, <code>rate</code>, <code>irate</code>, <code>delta</code>, and <code>resets</code>

| Function | Primary input | Output and goal | Operational notes |
|---|---|---|---|
| <code>increase(v[5m])</code> | Counter range vector | Increase over **5 minutes** | Reset-aware, extrapolated; can be fractional |
| <code>rate(v[5m])</code> | Counter range vector | Average **per-second** rate | Suitable for recording/alerting and Counter charts |
| <code>irate(v[5m])</code> | Counter range vector | Latest rate from **last two samples** | Sensitive to short swings, usually noisier |
| <code>delta(g[5m])</code> | Gauge range vector | Gauge difference over 5 minutes | Does not treat decreases as Counter resets; also extrapolates |
| <code>idelta(g[5m])</code> | Gauge range vector | Difference between last two Gauge samples | Good for inspecting very recent change |
| <code>resets(v[5m])</code> | Counter range vector | Detected resets in window | Only sees drops inferable from samples |
| <code>changes(v[5m])</code> | Range vector | Number of value changes between consecutive samples | Not request count or Counter increments |

Comparison examples:

~~~promql
# Requests/second averaged over a 5-minute window.
rate(http_requests_total{job="api"}[5m])

# Estimated total requests in 5 minutes.
increase(http_requests_total{job="api"}[5m])

# Short-term rate from the last 2 points; can fluctuate sharply.
irate(http_requests_total{job="api"}[5m])

# Gauge difference in queue depth over 5 minutes.
delta(checkout_queue_depth{job="checkout"}[5m])

# Number of counter decreases treated as resets in 1 hour.
resets(http_requests_total{job="api"}[1h])
~~~

**Do not** use <code>increase(checkout_queue_depth[5m])</code> on a Gauge representing a queue length that can drop. Prometheus will treat drops as Counter resets, distorting business interpretation.

### <code>irate()</code> does not replace <code>increase()</code>

<code>irate()</code> uses only the last two samples and can therefore catch rapid spikes smoothed over by a 5-minute <code>rate()</code>. Yet on sparse-event Counters, irate easily bounces between 0 and high rates. Avoid irate in long-running alert conditions when a steady signal is needed; use rate with an appropriate window and <code>for</code>.

## 9. What does the <code>[5m]</code> window control?

The syntax:

~~~promql
increase(http_requests_total{job="api"}[5m])
~~~

does **not** mean "evaluate PromQL every 5 minutes". It means **at the current evaluation timestamp**, gather samples from the **preceding 5 minutes**. In an HTTP <code>query_range</code>, this window **slides** with each chart timestamp.

Example:

~~~text
Range query: start=12:00, end=12:10, step=1m
PromQL:      increase(http_requests_total[5m])

Evaluation at 12:08 → data from (12:03, 12:08]
Evaluation at 12:09 → data from (12:04, 12:09]
Evaluation at 12:10 → data from (12:05, 12:10]
~~~

In current Prometheus 3.x documentation, range selectors use an **open left boundary and closed right boundary**; a sample lying directly on the left boundary is excluded. When matching historical behavior on older Prometheus versions, verify the semantics of the running version.

**Distinguish three clocks:**

| Duration | Where configured | Meaning |
|---|---|---|
| <code>scrape_interval: 15s</code> | Prometheus scrape job | Intended to collect a new sample every 15 seconds |
| <code>[5m]</code> | PromQL range selector | Each evaluation looks back over 5 minutes of samples |
| <code>step=60s</code> | HTTP range query or Grafana | Evaluates the expression once every 60 seconds across the graph |

Changing <code>step</code> from 1 minute to 30 seconds **does not turn [5m] into [30s]**. Conversely, changing <code>[5m]</code> to <code>[30m]</code> **does not increase or decrease the number of graph points**; it makes each point represent a longer window.

## 10. Choosing a window aligned with scrape frequency and sensitivity

A very short window yields a volatile chart and risks lacking samples; a longer window gives steadier results but masks brief rises or dips.

| Scrape interval | Illustrative window | Notes |
|---|---|---|
| <code>15s</code> | <code>[1m]</code> | Usually captures ~4 samples if scrapes are regular; sensitive to load |
| <code>15s</code> | <code>[5m]</code> | About 20 samples if none missed; suitable for many dashboards |
| <code>30s</code> | <code>[1m]</code> | Only ~2 samples; easily empty when one scrape is missed |
| <code>30s</code> | <code>[5m]</code> | About 10 samples; generally more resilient |
| <code>60s</code> | <code>[1m]</code> | May hold only one sample due to window boundaries; <code>rate/increase</code> often empty |
| <code>60s</code> | <code>[5m]</code> | About 5 samples; leaves room for missed scrapes |

These numbers are **estimates**: actual spacing between samples is affected by jitter, target timeouts, scrape scheduling, staleness, and timestamps. In practice, start with a window of **at least several scrape intervals** and tune for data characteristics and SLOs. Do not treat a 4x multiplier as an exact universal rule for every job.

### Low-traffic counters require special care

If a service creates only a few orders per hour:

~~~promql
increase(checkout_orders_created_total[1m])
~~~

it may read 0 or fractional values for many points and then jump suddenly. This is not a Prometheus bug. To ask "estimated orders over one hour", use <code>[1h]</code>; to ask "what is the current per-second rate", use <code>rate(...[1h])</code> and expect a very small number.

Do not turn <code>increase(...[1m])</code> into integer Counters by rounding and summing points on a chart: sliding windows overlap, causing **double-counting of events**.

## 11. Aggregation: always compute per-series before <code>sum</code>

Suppose the <code>checkout</code> service has 4 pods, each exposing:

~~~text
http_requests_total{service="checkout",instance="pod-1",code="200"}
http_requests_total{service="checkout",instance="pod-2",code="200"}
http_requests_total{service="checkout",instance="pod-3",code="200"}
http_requests_total{service="checkout",instance="pod-4",code="200"}
~~~

To get the **estimated total successful requests** over 5 minutes across all pods:

~~~promql
sum by (service) (
  increase(http_requests_total{
    service="checkout",code="200"
  }[5m])
)
~~~

To get the **average per-second request rate** across the whole service:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",code="200"
  }[5m])
)
~~~

With identical selectors and windows, the two results relate by the factor of 300 seconds. Only the **unit of interpretation** differs.

### Why not sum raw Counters before rate/increase?

An intuitive yet semantically broken attempt:

~~~promql
# INVALID as a normal range selector:
# [5m] cannot be attached directly to the result of sum(...).
increase(sum by (service) (http_requests_total)[5m])
~~~

You could use subquery syntax to evaluate an aggregated expression over time, yet for Counters this remains dangerous: after summing multiple instances, one pod's reset can be hidden by another pod's increase. The result has no way to detect resets **per source series**.

**Correct order:** <code>rate()</code> or <code>increase()</code> on each Counter series **first**, then <code>sum by(...)</code> over the labels answering your question. This rule is vital when working with service discovery, pod churn, and restarting exporters.

### Be careful with labels

When summing by <code>service</code>, verify the Counters measure **the same event** and do not accidentally merge <code>prod</code> with <code>staging</code>. Example:

~~~promql
sum by (service,environment,region) (
  increase(http_requests_total{
    service="checkout",environment="prod"
  }[15m])
)
~~~

This uses labels to control calculation scope, not just to decorate output tables. Dynamic labels with high cardinality can also make queries/TSDB expensive even if ultimately aggregated down to a single series.

## 12. <code>increase()</code> is not an absolute transaction ledger

The difference between a **time-series estimate** and an **auditable transaction count** matters greatly in commercial systems:

| Need | Prefer |
|---|---|
| Viewing approximate request rates and total change in 5 minutes | <code>rate()</code>, <code>increase()</code> |
| Estimating messages processed in 15 minutes for operational monitoring | <code>increase(message_processed_total[15m])</code> |
| Billing based on unique successful transactions | Database, ledger, or idempotent event log |
| Exact daily order reconciliation | Business data with clear transaction boundaries |
| Alerting on error spikes | <code>rate()</code> or <code>increase()</code> with suitable window and threshold |

### Know exactly what the Counter counts

Examples:

~~~text
checkout_payment_attempts_total  = number of calls to payment provider
checkout_orders_committed_total  = number of orders committed successfully
checkout_messages_handled_total  = number of messages handled by consumer
~~~

One order can trigger **multiple payment attempts** due to retries, and a message can be redelivered. <code>increase(...[1h])</code> cannot fix a metric measuring the wrong event; define and record Counters at the **correct business boundary**.

After a pod restart, pre- and post-restart Counter samples come from different processes. Prometheus compensates for resets in the calculation, yet still cannot guarantee observing every event occurring **between scrapes**, especially when an exporter disconnects for long stretches or a service crashes abruptly.

## 13. Practical PromQL by scenario

### Scenario A — How many requests in 10 minutes?

~~~promql
sum by (service,environment) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

The result is in **requests over 10 minutes**, after extrapolation. To break down by HTTP status:

~~~promql
sum by (service,code) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

Label names like <code>code</code> or <code>status</code> depend on the client library/exporter; do not assume every service's Counter shares identical labels.

### Scenario B — Average requests per second?

~~~promql
sum by (service,environment) (
  rate(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

If query A returns 1200, query B normally returns near **2 req/s**, since 10 minutes = 600 seconds. These are two representations of **one estimated increase**; choose according to the unit needed by dashboard consumers.

### Scenario C — How many HTTP 5xx in 15 minutes?

~~~promql
sum by (service) (
  increase(http_requests_total{
    job="api",code=~"5..",environment="prod"
  }[15m])
)
~~~

Here the regex <code>5..</code> matches three-character codes starting with 5; verify the code label actually stores HTTP codes rather than grouped status strings.

### Scenario D — 5xx ratio over the same window

~~~promql
sum by (service) (
  increase(http_requests_total{
    job="api",code=~"5..",environment="prod"
  }[15m])
)
/
sum by (service) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[15m])
)
~~~

If both numerator and denominator use **the same window and the same Counter semantics**, this ratio normally aligns with the ratio built using <code>rate(...[15m])</code>. In operations, handle **zero traffic** and missing series explicitly; do not silently turn <code>NaN</code>/<code>+Inf</code> or "no series" into a valid ratio.

### Scenario E — Message increase by bounded topic

~~~promql
sum by (topic,environment) (
  increase(message_processed_total{
    service="event-consumer",environment="prod"
  }[1h])
)
~~~

Keep <code>topic</code> as a label only when topics form a bounded, meaningful set; never put message ID, customer ID, or payload into labels. A message-processing Counter counts **processing attempts**, not necessarily unique messages if the consumer reprocesses deliveries.

### Scenario F — CPU data in the proper unit

~~~promql
# Cumulative CPU seconds consumed in a 5-minute window.
sum by (instance) (
  increase(process_cpu_seconds_total{job="api"}[5m])
)

# CPU consumption rate: CPU seconds per real second.
sum by (instance) (
  rate(process_cpu_seconds_total{job="api"}[5m])
)
~~~

Do not call the result of <code>increase(process_cpu_seconds_total[5m])</code> "number of requests" merely because it is an increase; the Counter's base unit dictates the unit of the result.

## 14. Histogram Counters: where does <code>increase()</code> fit?

### Classic histogram

A Prometheus classic histogram for HTTP request duration typically emits series:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.5",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_count{...}
http_request_duration_seconds_sum{...}
~~~

With **non-negative** durations, count, sum, and cumulative buckets have Counter semantics. Examples:

~~~promql
# Approximate observations in 5 minutes.
sum by (service) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)

# Approximate observations with duration <= 0.5 seconds in 5 minutes.
sum by (service) (
  increase(http_request_duration_seconds_bucket{
    environment="prod",le="0.5"
  }[5m])
)

# Total duration seconds recorded in 5 minutes.
sum by (service) (
  increase(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
~~~

If you only need **p95 latency**, the more common pattern uses <code>rate</code> on buckets followed by <code>histogram_quantile</code>:

~~~promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

**Retain the <code>le</code> label** when aggregating classic histogram buckets. Do not use <code>increase()</code> on a Gauge histogram or non-cumulative duration metric, and do not assume a histogram contains every bucket without checking the endpoint.

### Native histogram

For a **native histogram Counter** exported by the system and stored by Prometheus as native histogram samples, <code>increase()</code>/<code>rate()</code> operates on histogram components consistent with Counter semantics.

Examples when <code>http_request_duration_seconds</code> **is genuinely a native histogram**:

~~~promql
# Observation count increase over 5 minutes from a native histogram.
histogram_count(
  increase(http_request_duration_seconds[5m])
)

# p95 from native histogram counter rates, if supported by data and features.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Do not apply native histogram examples if your environment only has classic histogram families. When a range vector mixes float samples and native histogram samples, Prometheus may **drop that series from <code>rate/increase</code> output and emit a warning annotation**. After upgrading clients/exporters or switching storage formats, verify warnings and actual output.

## 15. Grafana: total change across the dashboard or sliding increase line?

Consider a Grafana dashboard with time picker **Last 6 hours**. Two panel types answer very different questions.

### Time series panel: rate of change across 6 hours

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
~~~

<code>$__rate_interval</code> is a **Grafana Prometheus datasource variable**, not valid PromQL when pasted directly into the Prometheus expression browser. Grafana substitutes a sufficiently long window based on scrape interval and display resolution. Configure the datasource's **actual scrape interval**; leaving 15s when a job scrapes every 60s can make Grafana pick too short a window.

In a time-series panel, <code>increase(metric[5m])</code> typically draws a line of **increases over a sliding 5-minute window** at each point. If step is under 5 minutes, windows overlap: **do not sum all points on that line** and call it total requests over 6 hours.

### Stat panel: increase over the entire dashboard time range

~~~promql
# Grafana interpolates $__range into 6h, 24h, ... based on the time picker.
sum(
  increase(http_requests_total{
    environment="prod"
  }[$__range])
)
~~~

For a panel showing **a single number across the selected range**, use a query evaluated at the **end time** of the dashboard (an Instant query or verified last-point calculation), rather than summing hundreds of sliding-window values.

<code>$__range</code> is the dashboard duration interpolated into a PromQL literal like <code>6h</code>. If used on a **time-series panel** running multiple evaluation timestamps, each point looks back <code>6h</code> from its own timestamp; it does **not** partition the dashboard into non-overlapping buckets.

## 16. HTTP query and query_range: when to use which?

### Instant query: how much increase in the window ending now?

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))'
~~~

The HTTP endpoint <code>/api/v1/query</code> evaluates the expression **once**, defaulting to the current server time if <code>time</code> is omitted. Here <code>[5m]</code> is simply the raw sample lookup window for that single evaluation.

### Range query: plotting sliding 5-minute increases over time

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))' --data-urlencode 'start=2026-12-06T12:00:00Z' --data-urlencode 'end=2026-12-06T13:00:00Z' --data-urlencode 'step=60s'
~~~

At each timestamp <code>t</code> spaced one minute apart, query_range re-evaluates **the entire expression**, shifting <code>[5m]</code> with <code>t</code>. You can receive 61 points if grid alignment and data are present. Timestamps are **illustrative**; in practice pick a range actually inside your running Prometheus retention.

**Do not** replace <code>increase(metric[5m])</code> with <code>increase(metric)</code>: <code>increase</code> requires a range vector input and does not accept a bare instant-vector selector.

## 17. Recording rules: store per-second rates instead of coupling to increase windows

Per Prometheus recommendations, **recording rules** should prefer <code>rate</code> because the stored value has **per-second** units, allowing consumers to interpret and convert consistently.

Example:

~~~yaml
groups:
  - name: api-request-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service,environment) (
            rate(http_requests_total{
              environment="prod"
            }[5m])
          )
~~~

This recorded metric has unit **requests/second** computed over a 5-minute window. To display the corresponding 5-minute increase:

~~~promql
service:http_requests:rate5m{environment="prod"} * 300
~~~

This is **converting back to the increase of the original 5-minute window** at the rule's evaluation time, **not** the actual increase of the recording rule metric itself over 5 minutes. Do not call <code>increase(service:http_requests:rate5m[5m])</code>: the recorded series is already a Gauge representing **rate**, which can decrease and is not a Counter.

### Why shouldn't recording rules default to <code>increase(...[5m])</code>?

Because increases depend on window length: <code>increase(...[1h])</code> and <code>increase(...[5m])</code> have different value scales. Recording rules in rate/second give consumers clear, consistent units that are easy to compare across services. You can still use increase when a business question explicitly requires an increase over a specific window, without making it the default "rate standard" across dashboards.

## 18. Alerting rules: threshold units and low traffic

### Alert A — High error rate

~~~yaml
groups:
  - name: api-errors
    rules:
      - alert: ApiErrorRateHigh
        expr: |
          sum by (service,environment) (
            rate(http_requests_total{
              environment="prod",code=~"5.."
            }[5m])
          ) > 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx rate on {{ $labels.service }}"
          description: "Errors > 2 requests/second for 10 minutes; inspect dependencies."
~~~

The threshold is 2 **requests/second**, not 2 errors **in 5 minutes**. To express the equivalent threshold with increase over 5 minutes, convert the unit:

~~~promql
# Equivalent to roughly > 600 errors / 5 minutes (2 req/s × 300s).
sum by (service,environment) (
  increase(http_requests_total{
    environment="prod",code=~"5.."
  }[5m])
) > 600
~~~

Different scale, same alerting direction for identical window and selector, with minor arithmetic and extrapolation differences possible from the engine. Numbers are **illustrative**, not default production SLOs.

### Alert B — No new orders when orders are expected

~~~yaml
groups:
  - name: checkout-orders
    rules:
      - alert: CheckoutOrdersUnexpectedlyStopped
        expr: |
          sum by (service,environment) (
            increase(checkout_orders_created_total{
              environment="prod"
            }[15m])
          ) < 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Unusually low new orders on {{ $labels.service }}"
          description: "Check traffic, business hours, scrape health, and order flow."
~~~

This alert is **valid only when the business confirms the system must receive steady orders**. Late at night, on holidays, or on uneven-traffic systems, 0 orders in 15 minutes may be completely normal. With multiple instances, aggregate before thresholding to avoid firing when a single pod receives no orders.

Notably, <code>sum(increase(...)) < 1</code> **does not fire automatically when all series are absent**. The result is an empty vector, not 0. Add target availability/absence monitoring or an expectation signal, such as:

~~~promql
# Target is being scraped but scrape failed.
up{job="checkout"} == 0

# No up series at all for job checkout in current query.
absent(up{job="checkout"})
~~~

<code>absent(up{job="checkout"})</code> only detects **an entire job having no up targets**, not a single disappearing replica while other targets stay up. To detect partial replica loss, you need an inventory/expected replica count.

## 19. Diagnosing "strange" <code>increase()</code> results

| Symptom | Common cause | Check and remediation |
|---|---|---|
| <code>increase()</code> returns 3.4 for event count | Boundary extrapolation | Keep the estimate; inspect raw samples/timestamps; don't round for reconciliation |
| <code>increase()</code> returns empty | Fewer than 2 valid samples, series not yet created, bad labels, or stale target | Check range selector, <code>up</code>, scrape interval, target |
| <code>increase()</code> smaller than DB count | Missed scrapes/restarts/metric counts different event/extrapolation limits | Compare semantics, samples, logs/exporter, and transaction boundaries |
| High value after pod restart | Counter reset or buggy instrumentation | Inspect <code>resets()</code>, raw Counter, per-instance rate |
| Low value during zero traffic | Counter not incrementing, no events in window | Confirm traffic, raw counter, zero vs absent |
| Window <code>[1m]</code> yields no data | 60s scrape interval or missed scrapes | Use a longer window, check Last Error |
| Using <code>increase(gauge[5m])</code> for active jobs | Gauge drops misinterpreted as Counter resets | Switch to <code>delta()</code> or read Gauge directly |
| Grafana 5-minute increase chart sum is way too high when adding points | Overlapping sliding windows | Do not sum datapoints; use an instant query across the whole dashboard range |
| <code>sum(increase())</code> differs from BI report | Time-series extrapolation vs exact transaction records | Use BI/ledger as source of truth for reconciliation |
| Metric appears under multiple names after instrumentation change | Label/name/metric type or registry version change | Inspect raw endpoint, TSDB labels, recording rule migration |
| Error ratio <code>NaN</code> or empty | Denominator is 0 or absent | Distinguish zero traffic from absent; handle via explicit policy |
| Increasing step makes graph look different | Fewer evaluation timestamps, sliding windows evaluated at different points | Compare at identical timestamps, window, and selector |

### 8-step workflow

1. **Confirm metric type.** Is it truly a Counter/Counter histogram? If it can decrease naturally, stop and switch functions.
2. **Verify job, instance, and labels.** Inspect the raw metric in expression browser or exporter endpoint; do not use a selector merging staging and prod.
3. **Read raw samples over time.** Use <code>metric[window]</code> in an instant query to inspect timestamps, or query_range raw Counter with an appropriate step (distinguishing raw samples from evaluated points).
4. **Check scrape health.** <code>up</code>, <code>scrape_duration_seconds</code>, Last Error, missed scrapes, and staleness.
5. **Compare increase with rate over the same window.** Convert by seconds, e.g. 5m → 300s; large differences may mean comparing queries at different timestamps/selectors.
6. **Check resets.** Query <code>resets(counter[window])</code>, inspect pod lifecycle, exporter restarts, and instance labels.
7. **Check aggregation.** Ensure per-series rate/increase happens **before** sum, and service/environment/region labels follow the same contract.
8. **Verify units and business goal.** When exact auditable transaction counts are required, use transactional storage instead of extrapolated metrics.

## 20. Lab: verifying <code>increase</code> and <code>rate</code> on live Prometheus

This lab assumes Prometheus is reachable at <code>http://localhost:9090</code>. Pick a Counter with live data in your environment, such as <code>http_requests_total{job="api"}</code>. If that job/metric does not exist, substitute another Counter from an exporter you manage; do not draw conclusions from empty queries.

### Part A — Find a reliable Counter source

~~~bash
# Check Prometheus readiness.
curl -fsS 'http://localhost:9090/-/ready'

# Check active targets.
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

In the Prometheus UI, locate a Counter with the <code>_total</code> suffix exposed on <code>/metrics</code>; verify <code>TYPE ... counter</code> if the exporter exposes TYPE metadata, and do not infer from name alone. Some metrics are represented as native histogram Counters with different names/types.

### Part B — Compare expressions at the same timestamp

~~~promql
# 1. Current raw Counter, for observing trends and resets.
http_requests_total{job="api"}

# 2. Per-second increase rate over 5 minutes.
rate(http_requests_total{job="api"}[5m])

# 3. Increase across the full 5 minutes.
increase(http_requests_total{job="api"}[5m])

# 4. Rate converted back to increase.
rate(http_requests_total{job="api"}[5m]) * 300
~~~

Evaluate at the **exact same evaluation timestamp** (for example using a fixed timestamp in the UI, or the API <code>time</code> parameter). Compare each series by identical <code>job/instance/labels</code>. Expect values 3 and 4 to align, while value 2 is smaller by the time factor.

### Part C — Use the HTTP API to avoid timestamp drift

~~~bash
# Replace timestamp with a point that actually has data in your TSDB.
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' --data-urlencode 'time=2026-12-06T12:05:00Z'

curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=increase(http_requests_total{job="api"}[5m])' --data-urlencode 'time=2026-12-06T12:05:00Z'
~~~

You do not have to use these exact fixed timestamps if your environment was not running then; this simply illustrates that **both requests must evaluate at the same <code>time</code>**.

### Part D — Plot a sliding increase chart

~~~bash
# Example 30-minute chart where each point is increase over a 5-minute window.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))' --data-urlencode 'start=2026-12-06T12:00:00Z' --data-urlencode 'end=2026-12-06T12:30:00Z' --data-urlencode 'step=60s'
~~~

With full data, the chart contains **31 evaluation timestamps**. Each point is the 5-minute increase **recomputed** at that timestamp; never sum the 31 values to claim total requests across 30 minutes because windows overlap.

### Part E — Change only one factor at a time

1. Keep timestamp and selector fixed, change <code>[5m]</code> to <code>[15m]</code>; observe smoother results and verify <code>rate * 900</code>.
2. Keep <code>[5m]</code>, change HTTP <code>step=60s</code> to <code>step=120s</code>; graph points halve, yet each window stays 5 minutes long.
3. Run <code>resets(http_requests_total[1h])</code> to detect an instance restart within 1 hour.
4. Pick a low-traffic Counter; see how <code>increase(...[1m])</code> can be empty or erratic, then compare with <code>[30m]</code>.
5. With multiple instances, compare <code>sum(increase(...[5m]))</code> against <code>sum(rate(...[5m])) * 300</code> at the same <code>t</code>.

**PASS criteria:** the learner can explain the units of both queries, seconds in the window, why decimals appear, and why sliding increase points must not be summed. This lab performs **read-only queries**; no production configuration edits are needed.

## 21. Query performance and cardinality

<code>increase()</code> reads raw samples inside the range vector for all series matching the selector. Cost depends on:

- **Number of series** matched by query labels; high label cardinality raises load.
- **Window length** and scrape interval; longer windows generally span more samples.
- **Number of evaluation points** when the expression runs via <code>query_range</code>.
- **Aggregation/subquery depth**, TSDB/remote-read chunk distribution, and query limits.

For example, a job with 50,000 Counter series, 15-second scrapes, queried over 30 days with <code>step=15s</code> and <code>[1h]</code> is an extremely heavy query. Simply raising Prometheus timeouts is not the right fix. Narrow label scope, match resolution to screen granularity, consider recording rules or pre-aggregation, and address cardinality at instrumentation time.

### Is <code>increase()</code> heavier than <code>rate()</code>?

Both share near-identical semantics and process the same raw samples for Counter calculation. **There is no default performance reason to prefer increase thinking it is lighter than rate**, or rate thinking it reads fewer samples. Base the choice on **unit, question, and reusability**; actual runtime depends on query shape, TSDB, and engine.

### Recording rules and downsampling

If a rate expression across tens of thousands of Counter series is queried frequently, a recording rule can store aggregated results by <code>service,environment</code> every 30–60 seconds. Dashboards read recorded series much faster, trading off ingest/storage cost and loss of dropped label detail. Weigh incident-debugging needs before stripping labels in recording rules.

## 22. Self-assessment exercises with answers

### Exercise 1 — Unit conversion

<code>rate(requests_total[5m]) = 3.5</code>. Roughly what is <code>increase(requests_total[5m])</code> and its unit?

**Answer:** <code>3.5 × 300 = 1050</code>, i.e., an estimated **1050 requests over 5 minutes**.

### Exercise 2 — 1-hour window

<code>rate(bytes_total[1h]) = 2048</code>. Corresponding increase?

**Answer:** <code>2048 × 3600 = 7,372,800 bytes</code> over one hour, not 2048 requests.

### Exercise 3 — Decimal output

Does <code>increase(orders_total[5m]) = 2.7</code> prove the exporter emitted fractional order counts?

**Answer:** No. A Counter may increment only by integers, yet <code>increase</code> **extrapolates** across the full window, yielding non-integer results. This is an estimate, not a ledger.

### Exercise 4 — Pod restart

Counter values 100, 110, 5, 20. Should you take <code>20-100</code>?

**Answer:** No. The drop 110→5 indicates a reset; use <code>increase/rate</code> on a range vector to compensate. Events between two scrapes during restart may still remain unobserved.

### Exercise 5 — Aggregation

Calculate request counts across 10 pods over 15 minutes; what is the right order?

~~~promql
sum by (service) (
  increase(http_requests_total[15m])
)
~~~

**Answer:** calculate increase per series before summing so per-instance reset detection is preserved.

### Exercise 6 — Gauge

<code>queue_depth</code> rises from 20 to 50 then drops to 10 within one window. Is <code>increase(queue_depth[5m])</code> correct?

**Answer:** No. Queue depth is a Gauge where drops are normal; use <code>delta</code> if asking for change, or Gauge/over-time functions if asking for state/average/peak.

### Exercise 7 — No data

<code>increase(new_counter_total[1m])</code> returns empty while <code>up=1</code>. Can you be sure zero events occurred?

**Answer:** No. The metric might be new with only 1 sample, uninitialized, or lack enough data points in the window. Inspect raw metrics, scrape health, and pick a window with enough samples.

### Exercise 8 — Grafana

A Last 6h dashboard plots <code>increase(requests_total[5m])</code> every minute; can you sum the datapoints for the 6h total?

**Answer:** No, because the 5-minute windows overlap. Use an instant query at the end with <code>increase(requests_total[6h])</code> to get the estimated total increase for the entire range.

### Exercise 9 — Recording rule

Between <code>record: ...:increase5m</code> and <code>record: ...:rate5m</code>, which is preferred for reusable recording rules?

**Answer:** Prefer per-second rate per Prometheus recommendations; multiply by <code>* 300</code> if a 5-minute window increase is needed.

### Exercise 10 — Alert threshold

What does <code>rate(errors_total[5m]) > 1</code> mean? Rewrite it using increase over the same window.

**Answer:** more than **1 error/second on average over 5 minutes**, equivalent to roughly <code>increase(errors_total[5m]) > 300</code> errors/5 minutes.

### Exercise 11 — HTTP range query

An HTTP range query spans 1 hour, step 1 minute, expression <code>increase(requests_total[10m])</code>. Does each point represent total requests for the whole 1 hour?

**Answer:** No. Each point represents only the **increase over the 10 minutes ending at that point's timestamp**. The range query controls evaluation timestamps; the <code>[10m]</code> selector controls each window.

### Exercise 12 — Native histogram

A histogram series switches from float samples to native histogram samples mid-window; can you assume <code>increase</code> automatically merges them into one histogram sample?

**Answer:** No. When a range element contains both float and histogram samples, the function may drop the element from results with a warning. Check migration steps, warnings, and histogram emission config.

## 23. Deployment checklist and references

Before deploying <code>increase()</code> in production dashboards or alerts, verify:

| Question | Passing criterion |
|---|---|
| Does the metric truly have Counter semantics? | Only increases except on reset or restart; not a Gauge |
| Is the event/counter unit clearly specified? | Requests, orders, bytes, CPU seconds... unambiguous |
| Does the window hold enough samples? | At least two raw samples, ideally with headroom for missed scrapes |
| Have resets and pod lifecycles been checked? | <code>resets()</code>, per-instance series, and deployment history |
| Is extrapolation understood? | Fractional outputs accepted; metrics not treated as ledgers |
| Do you need increase or rate? | <code>increase</code> for window total; <code>rate</code> for /second |
| Is aggregation in the right order? | <code>sum(increase(...))</code> or <code>sum(rate(...))</code> |
| Is label scope appropriate? | Not merging prod/staging/tenants unintentionally |
| Does the dashboard use sliding windows? | Not summing overlapping <code>increase[window]</code> points |
| Are missing data and low traffic handled? | Distinguishing 0 from absent/no samples |
| Do recording rules use stable units? | Prefer <code>rate</code>, named clearly like <code>:rate5m</code> |
| Is query cost controlled? | Filtered labels, sensible step/window, bounded cardinality |

### Official documentation

- [Prometheus — Query functions: increase, rate, irate, delta, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/): describes reset compensation, extrapolation, <code>increase</code>/<code>rate</code> relationship, native histograms, and recommending rate in recording rules.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, evaluation timestamps, lookback, and modifiers.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code>, start/end/step.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing expressions per evaluation interval.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, labels, and annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): count/sum/bucket and quantile estimation.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): choosing base units, Counter names, and cardinality.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): meaning of <code>$__rate_interval</code>, <code>$__range</code>, and datasource scrape interval.

**Conclusion:** <code>increase(counter[window])</code> returns the **estimated increase of a Counter across the full window**, whereas <code>rate(counter[window])</code> returns the **average per-second rate of increase**. They are linked by the **number of seconds in the window**, both handle resets and extrapolate at boundaries—which is why increase can return decimals. Choose the right metric type, pick a window with enough data, compute per series **before aggregating**, and separate PromQL windows from chart ranges. For recording/alerting rules, prefer per-second rates when appropriate; for transaction counts requiring exact financial reconciliation, use transactional business systems rather than turning TSDB estimates into accounting figures.
