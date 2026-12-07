# The Role of Metrics in System Observability

## 1. Why Do We Need Metrics When Operating Systems?

A system can still be responding to requests while moving dangerously close to overload: response times climb, queues grow longer, memory nears exhaustion, or error rates creep upward. If an operations team only checks whether a service is alive, they will miss these signals. **Metrics** turn system behavior into timestamped sequences of numeric values, allowing us to spot changes, compare against normal baselines, and assess user impact.

**Observability** is the ability to infer a system's internal state from the signals it produces. Among the three commonly used signal types:

| Signal | Questions It Answers Best | Examples | Limitations |
| --- | --- | --- | --- |
| **Metrics** | How many? How fast or slow? What is the trend? | Requests/sec, HTTP 5xx ratio, p95 latency, memory usage | Usually aggregated, so they retain little detail about individual requests |
| **Logs** | What specific event occurred? | Timeout message when calling the database | Hard to evaluate system-wide trends without processing and indexing |
| **Traces** | Which components did a request pass through, and where was time spent? | API → worker → database flow and duration of each span | Depends on instrumentation coverage, sampling, and trace context propagation |

These three signals complement one another. Metrics excel at revealing **when** an incident is happening and its **magnitude**; logs and traces usually help clarify **why** it is happening. A spike in p95 alone does not prove the database is the root cause. You need to correlate it with deployment timestamps, errors in logs, or latency in related spans.

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus serves as the engine for collecting, storing, and querying time series. This foundation prepares you for studying scraping, service discovery, relabeling, PromQL, recording/alerting rules, TSDB internals, Grafana, performance, and cardinality.

## 2. What Is a Metric, Really?

In the Prometheus model, a time series is identified by a **metric name and a set of labels**. Each data sample consists of a numeric value and a corresponding timestamp. Example text format exposed by a `/metrics` endpoint:

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_code="200"} 128302
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_code="500"} 318
```

The name `http_requests_total` states that the metric counts processed requests; the labels describe the context. The two label sets above represent **two distinct time series**. Prometheus normally attaches the timestamp at scrape time if the target does not supply an explicit timestamp.

An essential distinction: `128302` is the **cumulative value since the counter started**, not the request count for the current second. To calculate the rate over an interval, use PromQL's `rate()` or `increase()` functions. Counters can reset to 0 when a process restarts; these functions are designed to handle normal counter resets.

Prometheus collects primarily using a **pull** mechanism: the Prometheus server discovers targets, sends periodic HTTP requests to their metrics endpoints, and writes samples into its TSDB (time-series database). Discovery identifies targets; relabeling can modify or drop labels/targets before or during collection depending on configuration. Every step directly affects metric correctness, coverage, and cost.

```mermaid
flowchart LR
    A[Application / Exporter] -->|Exposes /metrics| B[Prometheus scrape]
    D[Service discovery] -->|Target list| B
    B --> C[(TSDB)]
    C --> E[PromQL]
    E --> F[Grafana / Dashboard]
    E --> G[Evaluate alerting rules]
    G --> H[Alertmanager / Notification channel]
    F --> I[Investigate with logs and traces]
```

> **Signal scope:** a successful scrape only confirms that Prometheus retrieved metrics from the target at that moment. The metric `up = 1` **does not mean** business logic is functioning properly or that users have a good experience. To evaluate a service, you must also measure request outcomes or real user journeys.

## 3. Choosing the Right Metric Type for the Question

| Type | Nature | Practical Examples | Common Usage |
| --- | --- | --- | --- |
| **Counter** | Cumulative count that normally increases; can reset on restart | `http_requests_total`, `jobs_failed_total` | `rate()`, `increase()` to calculate rate or increase over an interval |
| **Gauge** | Instantaneous value that can go up and down | `queue_depth`, `inflight_requests`, `node_memory_MemAvailable_bytes` | Current value, `avg_over_time()`, `max_over_time()` |
| **Histogram** | Observes distribution of values; classic histograms expose `_bucket`, `_sum`, `_count` | `http_request_duration_seconds` | Compute throughput, averages, and estimate quantiles from buckets |
| **Summary** | Counts and sums; can compute quantiles on the application side | `rpc_duration_seconds` | Track count/sum; quantiles have limitations when aggregating across instances |

Prometheus also supports **native histograms** in compatible systems and configurations. Their query syntax and sample structure differ from classic histograms; the examples below use classic histograms so bucket boundaries (`le`) are easy to inspect.

For latency, **averages are not enough**: an API with an 80 ms average latency can still force a subset of users to wait several seconds. Histograms show the distribution, such as p95 (an estimate of the latency threshold below or at which roughly 95% of observations fall). Calculating p95 from buckets is only an **estimate**, depending on how bucket boundaries are chosen. With classic histograms, you can sum buckets across multiple instances **before** calculating the quantile; never average individual per-instance p95 values.

Example distinguishing cumulative data from instantaneous data:

```promql
# Average request rate per second over the last 5 minutes
sum(rate(http_requests_total{job="checkout"}[5m]))

# Estimated number of requests over the last 30 minutes
sum(increase(http_requests_total{job="checkout"}[30m]))

# Number of jobs remaining in the queue per instance
worker_queue_depth{job="checkout"}
```

In this example, `rate()` returns the average per-second rate over the query window; it does not tell you the exact rate of each individual second. A window that is too short relative to the scrape interval can produce noisy results or lack enough samples; a window that is too long smooths over brief spikes.

## 4. From What Perspectives Do Metrics Reveal Problems?

### 4.1. The Four Golden Signals of a Service

A service dashboard typically needs four groups of indicators:

1. **Latency:** how long requests take to complete, especially p95/p99; where appropriate, separate successful and failed requests because fast failures can artificially lower observed latency.
2. **Traffic:** how many requests/second or events/second are arriving; serves as the denominator when computing error ratios.
3. **Errors:** the proportion of failed requests as defined by the product—do not assume every HTTP 4xx is a server error.
4. **Saturation:** how close resources or queues are to capacity; for example, CPU, connection pools, busy workers, or free space.

For request-serving services, the **RED** method focuses on **Rate, Errors, Duration**. For infrastructure, the **USE** method focuses on **Utilization, Saturation, Errors**. The two models complement each other: RED reflects service consumer experience, while USE helps pinpoint resource pressure.

### 4.2. Example: Reading a Checkout API Dashboard

Suppose `checkout` exposes `http_requests_total`, `http_request_duration_seconds_bucket`, and `worker_queue_depth`. The following queries use `job="checkout"`; in real deployments, verify against the actual labels produced by your scrape configuration and relabeling.

**Throughput per route (requests/second):**

```promql
sum by (route) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

**HTTP 5xx error ratio over total requests:**

```promql
sum(rate(http_requests_total{job="checkout",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{job="checkout"}[5m])), 1e-9)
```

Here `clamp_min()` only avoids division by zero; **zero traffic must still be interpreted as insufficient data to draw conclusions about the error ratio**. Dashboards should also display throughput rather than error ratio alone. If business rules treat certain HTTP 4xx responses as failures, adjust the numerator/denominator definitions accordingly.

**Estimated service-wide p95 latency (seconds):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

For classic histograms, the `le` label is the bucket boundary that must be preserved when aggregating. To see p95 per route, replace `sum by (le)` with `sum by (route, le)`; the route must be a stable path pattern such as `/orders/{id}`.

**Queue depth by instance:**

```promql
max by (instance) (worker_queue_depth{job="checkout"})
```

If traffic stays nearly flat while p95 rises alongside a growing queue, that is a strong clue to investigate processing capacity or downstream dependencies. Metrics reveal correlations and blast radius; confirming the root cause requires inspecting traces, logs, resource states, and recent configuration or version changes.

## 5. Metrics Turn Quality Goals into SLIs, SLOs, and Alerts

A dashboard is only meaningful when measurements tie back to operational objectives. An **SLI (Service Level Indicator)** is a metric representing service quality; an **SLO (Service Level Objective)** is the target set for an SLI over a time window; an **error budget** is the allowed margin of deviation during that window.

For example, a product defines a *successful request* as one that does not return HTTP 5xx and sets an SLO of **99.9% successful requests over a 30-day window**. Then:

```text
Success SLI  = successful requests / total valid requests
Error SLI    = failed requests / total valid requests
Error budget = 0.1% of total valid requests over 30 days
```

Note: the definition of "valid request" should exclude probes that do not reflect customer experience if required by the product, such as internal health checks. For request-based SLOs, the error budget is measured in **requests**, not automatically converted into minutes of downtime.

Metrics are especially valuable because Prometheus can evaluate rules periodically and trigger alerts when an expression holds true long enough. The following example illustrates a threshold of >2% error ratio with at least 1 request/sec, sustained for 10 minutes:

```yaml
groups:
  - name: checkout.rules
    rules:
      - record: checkout:request_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{job="checkout",status_code=~"5.."}[5m]))
          /
          clamp_min(sum(rate(http_requests_total{job="checkout"}[5m])), 1e-9)

      - alert: CheckoutHighErrorRate
        expr: |
          (checkout:request_error_ratio:rate5m > 0.02)
          and
          (sum(rate(http_requests_total{job="checkout"}[5m])) > 1)
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Checkout HTTP 5xx rate exceeded 2%"
          description: "Inspect throughput, latency, logs, and traces for checkout."
```

This is an educational example; the 2% threshold, 5-minute window, and `for: 10m` must be calibrated against real traffic, SLOs, and response capabilities. For services with strict SLOs, alerting on **error budget burn rate** across multiple windows is often more appropriate than a fixed error-rate threshold. Recording rules precompute expensive or frequently used queries; alerting rules evaluate conditions based on the results.

Beyond application error alerts, you must monitor collection quality. `up{job="checkout"} == 0` detects a recognized target whose scrape is failing; `absent(up{job="checkout"})` checks for **no matching `up` series at all**. The latter may result from discovery or configuration changes, so verify the target list before concluding the service is down. Missing data is never proof of a healthy system.

## 6. Label Design Determines Both the Value and Cost of Metrics

Prometheus allows filtering, grouping, and aggregating by labels. This is powerful, but it introduces **cardinality** risk: each distinct combination of labels produces its own time series. Rapidly growing series counts put pressure on memory, TSDB, scrape speed, and query latency.

| Good Practice | Avoid | Reason |
| --- | --- | --- |
| `service="checkout"` | `user_id="839128..."` | Every user creates many extra series and risks exposing sensitive data |
| `route="/orders/{id}"` | `path="/orders/184726"` | Normalized routes have a bounded value set; concrete URLs are nearly unbounded |
| `method="GET"`, `status_code="500"` | `request_id`, `trace_id` as labels | HTTP methods/status codes are small finite sets; per-request IDs cause cardinality explosion |
| Discovery-managed `instance` | Arbitrary timestamp-based labels | Labels changing on every sample break aggregation |

Imagine a classic histogram with 20 instances, 40 routes, 4 methods, 5 status codes, and 12 buckets. Just the `_bucket` metric alone could generate **20 × 40 × 4 × 5 × 12 = 192,000 series** if every combination occurs. On top of that are `_sum`, `_count`, and other metrics. This calculation illustrates potential combinations, not a claim that the TSDB always holds that exact number of series.

Therefore, choose labels based on **the decisions you need to make**: do you need to break down by route to locate failing endpoints? Do you need region to isolate regional incidents? If you only need details for a single request, put the ID in logs or traces and link via exemplars where supported, rather than turning IDs into labels on every metric.

## 7. Limitations to Remember Before Trusting a Graph

- **Limited resolution:** with a 15-second scrape interval, faster oscillations may not be fully represented; counters and histograms still aggregate events between scrapes, though data can be lost if a process terminates before the next scrape.
- **Missing data is not zero:** broken exporters, misconfigured discovery, vanished targets, changed labels, or wrong query filters can all leave a chart blank. Check `up`, target status, and sample timestamps.
- **Query windows change conclusions:** `rate(...[1m])` is more sensitive to spikes than `rate(...[30m])` but is usually noisier; balance the window against scrape interval and traffic volume.
- **Histograms depend on bucket design:** coarse bucket boundaries can make p95 estimates inaccurate. Quantiles from summaries across instances cannot be aggregated by simple averaging.
- **Co-occurring values do not prove causality:** high CPU and high latency occurring together do not prove CPU caused the latency. Verify with additional data.
- **Security and cost are part of the design:** never put tokens, emails, user IDs, or private data into labels; avoid exposing metrics endpoints publicly without proper protection.

Metrics also have a storage lifecycle: Prometheus TSDB retains data within configured retention, disk capacity, and operational architecture limits. For long-term storage or multi-cluster querying, systems typically need additional components; simply extending retention directly always increases storage and operational costs. Dashboard design should consider series counts, refresh rates, and PromQL complexity.

## 8. Hands-On Scenario: From an Anomalous Chart to an Incident Hypothesis

Suppose the operations team receives user reports that checkout is slow. You can use metrics to walk through the following reasoning chain:

1. **Confirm impact:** check p95 and p99 latency, error rate, and traffic for `checkout` over the same timeframe. Break down by route if needed to see which operation is affected.
2. **Check blast radius:** compare by instance, deployment zone, or version if stable labels exist. A single anomalous instance suggests a local issue; all instances slowing down together points toward a shared resource or dependency.
3. **Locate the bottleneck:** inspect queue depth, in-flight requests, CPU, memory, database connections, and dependency metrics. Look for changes aligned with the onset of latency.
4. **Corroborate with evidence:** open traces of slow requests to find the time-consuming span; read corresponding logs and check deployments near the incident start time.
5. **Verify after remediation:** confirm latency and error rates return to expected levels under comparable traffic, alerts resolve, and no new pressure appears.

A starter dashboard layout can include a **user experience** row (RPS, error ratio, p95/p99), a **serving capacity** row (CPU, memory, queues, connections), and a **monitoring health** row (scrape status, target count, data freshness). This ordering lets on-call engineers see user impact first before drilling down into infrastructure.

## 9. Principles for Applying Metrics in Projects

When adding a new metric, clearly define the operational question it answers; choose Counter/Gauge/Histogram to match its semantics; enforce consistent naming, units, and labels; estimate cardinality; validate data under real traffic; write PromQL and dashboards with explicit denominators and time windows; and finally configure alerts aligned with service objectives and verify that they are actionable when triggered.

The greatest value of metrics is turning the distributed, continuously shifting state of a system into **measurable signals to detect, quantify, prioritize, and verify**. Prometheus delivers this through its time-series model, scraping, and PromQL. The quality of the outcome still depends on how you instrument applications, define labels, choose aggregations, and combine signals with logs and traces during investigations.
