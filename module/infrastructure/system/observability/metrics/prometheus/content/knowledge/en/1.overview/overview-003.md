# Distinguishing Metrics, Logs, Traces, and the Scope of Prometheus

## 1. Why Do We Need Multiple Observability Signals?

A service may still respond to requests while becoming steadily slower, occasionally throwing errors, or consuming excessive memory. To know **what is going wrong in the system**, **what specific event happened**, and **where a particular request is slow**, engineers typically combine three observability signals: **metrics**, **logs**, and **traces**.

Prometheus focuses on **time-series metrics**: collecting periodic numeric measurements, attaching labels for multi-dimensional analysis, querying with PromQL, and defining alerting rules. Understanding the boundaries between metrics, logs, and traces helps you choose the right tool, reduce storage costs, and avoid expecting Prometheus to solve problems outside its scope.

After this lesson, you will be able to:

- Identify the signal type from a real-world example and determine which question that signal answers best.
- Explain how Prometheus collects, stores, and queries metrics, as well as why Prometheus does not replace logging or distributed tracing systems.
- Use metric examples and PromQL to localize an incident at the service level, and know when to switch to logs or traces.
- Point out fundamental limits regarding granularity, cardinality, retention, and system-wide visibility.

## 2. How Do Metrics, Logs, and Traces Differ?

| Criterion | Metric | Log | Trace |
| --- | --- | --- | --- |
| Nature | Quantitative value tied to a timestamp and a set of labels | Record of a discrete event at a point in time | Sequence of *spans* describing the path and duration of steps in a task or request |
| Strongest Question | **How many, how fast/slow, and what is the trend?** | **What specifically happened and what detailed context exists?** | **Where did the request go, and which step caused latency or failure?** |
| Example | Requests/sec, 5xx ratio, CPU, p95 latency | `payment failed: database timeout`, with timestamp and context | Request flowing gateway → checkout → payment → database, with duration per span |
| Unit of Observation | A time series identified by a metric name and a label set | A single event/record | A trace composed of multiple parent–child or linked spans |
| Strengths | Trend analysis, multi-instance aggregation, dashboards, alerting | Investigating specific errors, reading messages/stack traces, supporting audits when properly designed | Analyzing distributed flows, locating bottlenecks across services and dependency calls |
| Typical Limitations | Does not retain full per-request context; high-cardinality labels cause series explosion | Large-scale search and aggregation can be resource-intensive; structure and completeness depend on logging practices | Cost depends on span count, size, and sampling policy; missing traces can skew the picture |

The three signals **complement each other**. A rising error-rate graph does not pinpoint which exact request failed; a single error log line does not tell you how widespread the failure is; one slow trace does not prove the entire service is slow.

### 2.1. Metric: Measurements Over Time

Example of a `checkout` API exposing a set of metrics:

```text
http_requests_total{service="checkout",method="POST",route="/orders",code="200"} 1542
http_requests_total{service="checkout",method="POST",route="/orders",code="500"} 18
process_resident_memory_bytes{service="checkout"} 73400320
```

Each sample contains a **metric name**, a **label set**, and a **value**; when Prometheus scrapes it, the sample receives a timestamp and is stored as a time series. The two `http_requests_total` lines are **two separate series** because their `code` labels differ. Timestamps and values change continuously across scrapes, while the label set identifying a series remains constant until the labels themselves change.

Common metric types used when instrumenting applications:

| Type | Meaning | Example | How to Read Appropriately |
| --- | --- | --- | --- |
| **Counter** | Value that normally increases, and may reset to 0 when the process restarts | `http_requests_total` | Use `rate()`/`increase()` to derive rate or growth over a window; avoid treating the cumulative number as requests/second |
| **Gauge** | Value that can increase or decrease | `process_resident_memory_bytes`, in-flight requests | Read current value, trends, or compute sums/averages when meaningful |
| **Histogram** | Records distribution of observations, usually durations or sizes; classic histograms expose cumulative buckets along with `_sum` and `_count` | `http_request_duration_seconds_bucket` | Apply `rate()` on buckets and then `histogram_quantile()` to estimate quantiles; native histograms also exist with corresponding representations/queries |
| **Summary** | Tracks observation count, sum of values, and optionally client-computed quantiles | `rpc_duration_seconds` | Use `_sum`/`_count` to compute averages; client-side quantiles generally cannot be directly aggregated across multiple instances |

A metric is a **sequence of numeric samples**, not a record of every API call. If you need the payload of a failed request or a stack trace, switch to logs; if you need to see how much of the end-to-end time a database call consumed, you need a trace.

### 2.2. Log: Event Records

Example structured log using illustrative data:

```json
{
  "timestamp": "2026-11-10T10:15:02Z",
  "level": "ERROR",
  "service": "checkout",
  "route": "/orders",
  "trace_id": "a71c9e02",
  "message": "payment authorization failed",
  "error_type": "UPSTREAM_TIMEOUT"
}
```

Logs can capture **error types, messages, processing context, and correlation IDs**. Including `trace_id` or `request_id` in logs connects events to traces. However, a single `ERROR` line does not tell you the system-wide failed request ratio; aggregating ratios over time is what metrics do better.

Logs are usually shipped to systems such as Loki, Elasticsearch/OpenSearch, or an equivalent logging platform where users search specific records. Avoid putting sensitive payloads, tokens, or personal data indiscriminately into logs.

### 2.3. Trace: The Journey of a Request

For a single order placement, a distributed trace might look like this:

```text
Trace: POST /orders (total 890 ms)
├── gateway: route request           12 ms
└── checkout: create order          872 ms
    ├── inventory: reserve stock     65 ms
    ├── payment: authorize          730 ms
    │   └── payment → bank API       690 ms
    └── database: save order         34 ms
```

Spans describe the start time, duration, attributes, status, and relationships of units of work. Child spans can overlap, so **do not simply add all span durations together** and assume the total equals the request duration. The trace shows that the bank API call dominated this request's path. To confirm whether this is a broader trend, check latency and error-rate metrics across many requests.

Traces are typically collected, sampled, and searched with systems such as Tempo or Jaeger. You cannot assume every request has a trace: sampling rates, instrumentation gaps, and data loss all affect coverage.

## 3. Where Does Prometheus Fit in an Observability System?

Prometheus is a **time-series monitoring and alerting system**, notable for HTTP metric scraping, target discovery via service discovery, label-based series organization, and querying via **PromQL**. It excels at answering questions about aggregated behavior over time.

```mermaid
flowchart LR
    A[Application / exporter<br/>/metrics endpoint] -->|Periodic HTTP scrape| P[Prometheus<br/>TSDB and PromQL]
    D[Service discovery<br/>and relabeling] -->|determine targets / labels| P
    P -->|query| G[Grafana / dashboards]
    P -->|alerting rules| AM[Alertmanager]
    AM --> N[Notification channels]
    A -.->|logs| L[Logging system]
    A -.->|spans / traces| T[Tracing system]
```

Basic flow:

1. **Instrument:** applications emit metrics, or exporters convert metrics from external systems (such as OS or databases) into Prometheus format.
2. **Discover and scrape:** Prometheus locates targets via static configuration or service discovery; relabeling can filter, select, and transform labels/targets. Prometheus typically **actively pulls** data from the `/metrics` endpoint on an interval such as 15 seconds; this is a configuration example, not a fixed interval across all systems.
3. **Store:** samples are stored in the local TSDB and queried by time and labels; retention and remote storage integration can be configured as needed.
4. **Analyze:** PromQL computes growth rates, per-service totals, resource utilization, and latency. Recording rules can save periodically evaluated expression results for reuse.
5. **Alert and visualize:** alerting rules evaluate conditions; Alertmanager handles grouping, routing, and notification delivery. Grafana can query Prometheus to build dashboards, while Prometheus also provides its own query UI.

An important distinction: **Prometheus collects and stores metrics**, whereas logs and traces flow through dedicated pipelines and storage systems. They can be displayed side by side in Grafana or another observability UI, but that does not turn logs/traces into data stored inside Prometheus.

### 3.1. Example: Reading a Metrics Endpoint

Suppose an exporter exposes:

```text
# HELP http_requests_total Total number of HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders",method="POST",code="200"} 1542
http_requests_total{service="checkout",route="/orders",method="POST",code="500"} 18

# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="0.1"} 80
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="0.5"} 112
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="+Inf"} 120
http_request_duration_seconds_sum{service="checkout",route="/orders"} 12.3
http_request_duration_seconds_count{service="checkout",route="/orders"} 120
```

This is an **illustrative snapshot** of the counters at one point in time, not a historical log or real production data. Classic histogram buckets are **cumulative**: `le="0.5"` also includes observations counted in `le="0.1"`; `le="+Inf"` equals the total observation count. The `sum` value measures the total observed seconds. After a restart, a counter can be smaller than in the previous sample, so queries measuring increases must account for counter resets.

Simply returning these numbers from the endpoint is enough for Prometheus to store and process them; Prometheus does not receive individual request bodies or lists of execution steps.

## 4. Questions Prometheus Answers Well

| Operational Question | Metric/Prometheus Approach | When Additional Signals Are Needed |
| --- | --- | --- |
| Did API 5xx errors rise over the last 5 minutes? | Compute error rate/ratio from request counters, grouped by `job`, `service`, or `route` | Logs show the specific error; traces help find the failing dependency call |
| Did API p95 latency breach the threshold? | Compute quantile from instrumented histogram; compare against SLO target | Traces pinpoint the slow step in representative requests |
| Which pod or instance is using the most memory? | Query memory gauge by `instance`, `pod`, or workload | Runtime logs, profiling, or other tools to identify allocations |
| Is Prometheus successfully scraping the target? | Check `up`, target count on the Targets page, and scrape metrics | Application/exporter logs or network checks to diagnose the failure |
| Did traffic, errors, or latency change after a deploy? | Compare trends on dashboards and metrics with stable deployment labels | Logs/traces help explain the root cause of a regression |
| Which services did request `abc123` pass through? | Metrics do not store per-request paths | Look up the trace by trace ID; use correlated logs to inspect events |

The PromQL queries below assume the service **actually exposes** `http_requests_total`, `http_request_duration_seconds_bucket`, and labels `job`, `code` as shown. Metric and label names must match your actual instrumentation; there is no single universal naming scheme across all frameworks.

**Request rate per second over 5 minutes, summed across API instances:**

```promql
sum(rate(http_requests_total{job="api"}[5m]))
```

`rate()` estimates the per-second increase of a counter while handling counter resets within the query window. `sum()` sums rates across series matching the filter. Querying `http_requests_total` directly only returns the cumulative total since the counter was created or reset, not the current rate.

**HTTP 5xx error ratio:**

```promql
sum(rate(http_requests_total{job="api",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m]))
```

This expression returns a ratio (`0.02` means roughly 2%). If the window has no traffic or no 5xx series, interpret the result carefully: division may not produce a useful result when the denominator is 0, and a missing series is not equivalent to a sample with value 0. Dashboards and rules should explicitly define how missing data is handled.

**p95 latency from a classic histogram, aggregated across instances:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

The result is an **estimate** of p95 in seconds from bucket boundaries; it is not the exact duration of an individual request, nor does it mean 95% of requests took that exact duration. Only aggregate histograms with the same meaning and unit; with classic histograms, preserve the `le` label in the aggregation. Native histograms have a different representation and query syntax.

**Target scrape health:**

```promql
up{job="api"}
```

`up=1` means the target's latest scrape succeeded; `up=0` means the scrape failed. If a target disappears from service discovery, its series may stop appearing altogether. Therefore, **seeing no `up` series** is different from **seeing `up=0`**.

## 5. Workflow for Combining the Three Signals During an Incident

Suppose users report that placing an order became slow after a deployment:

1. **Metrics confirm scope:** dashboards show requests/second remained nearly flat while p95 latency jumped from around 200 ms to 900 ms and the 5xx ratio rose. Engineers group series by `service`, `route`, and `instance` to see where the impact lies.
2. **Logs identify the event:** filtering `checkout` logs during the anomalous window reveals `UPSTREAM_TIMEOUT` records in the payment step. Logs distinguish timeouts from validation or authentication errors.
3. **Traces pinpoint the bottleneck:** opening a trace for a slow request (via `trace_id` from logs or a correlation link) shows the span calling the payment system taking most of the time. Compare several representative traces to avoid generalizing from a single request.
4. **Metrics verify recovery:** after fixing the dependency, observe p95, error rate, and traffic returning to acceptable bounds over a sufficient duration, and confirm alerts clear.

With tools supporting **exemplars**, an observation point in a metric or histogram can carry a reference such as a trace ID to jump straight to a related trace. Exemplars require compatible application instrumentation, storage pipelines, and UI support; **they do not mean every metric sample carries a trace**.

This is also why you should not attach `trace_id` or `request_id` as a **label** on regular metrics to look up individual requests. Every new ID value creates another series, causing collection and storage costs to grow rapidly. Per-request IDs belong in logs, spans/traces, or properly designed exemplars.

## 6. Boundaries of Using Prometheus

### 6.1. Problems Prometheus Fits Well

- Monitoring service and infrastructure health: throughput, error ratio, latency, CPU, memory, queues, and system resilience indicators.
- Operational dashboards and SLI/SLO tracking via PromQL expressions with stable definitions.
- Alerting on quantitative conditions, such as sustained error-rate spikes over several minutes, low disk space, or failed target scrapes.
- Tracking many instances/workloads using service discovery, labels, and aggregation; recording frequently used expressions via recording rules.
- Integrating with Grafana, exporters, alerting systems, and long-term storage systems through appropriate integration components.

### 6.2. Problems Requiring Other Tools or Complementary Solutions

| Need | Why Prometheus Alone Is Not Enough | Complementary Approach |
| --- | --- | --- |
| Reading stack traces, payloads, or specific error records | Metrics do not store detailed event contents | Centralized logging and log search |
| Viewing a request's end-to-end journey across microservices | Metric series are aggregated numbers, not span trees | Distributed tracing and trace context propagation |
| Investigating individual transactions or immutable audit trails | Periodic scrapes and metric retention do not guarantee every event is stored | Event/audit store designed for that purpose |
| Retaining granular data for months/years at massive scale | Local TSDB has disk, retention, and management limits | Retention design, downsampling/remote storage, or suitable scalable platforms |
| Analyzing performance inside a function or memory allocations | Aggregated metrics do not reveal call stacks or heap structure | Profiling and runtime diagnostic tools |

By default, Prometheus runs with a local TSDB. Multiple independent Prometheus servers can be deployed for redundancy or sharding; **a single Prometheus instance does not automatically become an infinitely horizontally scalable distributed storage system**. Cross-cluster aggregation or long-term storage typically requires additional architecture, such as remote write and compatible components. Metric retention should never be treated as a guarantee of complete historical event retention.

Some short-lived workloads are hard to scrape before the process exits. Pushgateway can be appropriate for **certain properly designed short-lived batch jobs**, but it should not be used as a default push mechanism for all services; series lifecycle and `instance`/`job` labels must be managed carefully.

### 6.3. Cardinality: A Critical Metric Limit

Each combination of label values is a series. For instance, an `http_requests_total` metric with 40 `route` values, 4 `method` values, 6 `code` values, and 20 `instance` values can produce **up to 40 × 4 × 6 × 20 = 19,200 series** if every combination occurs. With a classic histogram, each bucket (along with `_sum` and `_count`) also creates corresponding series, increasing the total series count significantly.

Practical guidelines:

- Use labels with controlled value sets such as `service`, `method`, `code`, and `route` using **route templates** (`/orders/{id}`), rather than raw URLs containing IDs like `/orders/93822`.
- Avoid per-user, session, UUID, request ID, trace ID, or continuously changing labels.
- Design histogram bucket counts and label dimensions around the questions you actually need to answer; do not add dimensions just because data is available.
- Use relabeling and collection limits deliberately, monitoring series growth rate and TSDB resource usage as targets scale.

**Resolution is also a trade-off:** when scraping every 15 seconds, Prometheus observes points at that cadence; it does not automatically preserve every fluctuation between two scrapes. Counters can capture the total event increase over the interval, but they do not preserve individual timestamps and per-event context. Rare errors or very brief spikes require appropriate metric/alert-window design combined with logs/traces.

## 7. Choose the Signal Before Choosing the Tool

When approaching an operational question, you can follow this guide:

| Question to Answer | Primary Signal | Examples |
| --- | --- | --- |
| **Is there a problem? How many users or requests are affected?** | Metric | Error rate, traffic, p95 latency, resource utilization |
| **What specific error occurred and what did the system record?** | Log | Exceptions, error codes, execution context, access events |
| **At which dependency step did the request slow down or fail?** | Trace | Span durations from gateway to database |
| **Did the fix resolve the issue system-wide?** | Metric, cross-checked with logs/traces when needed | Compare pre/post-deploy SLIs and investigate remaining errors |

### Practice Exercise

A ticketing system exhibits three symptoms: (a) a dashboard shows the 5xx rate climbing from 0.2% to 4%; (b) a customer sends a request ID asking why their booking failed; (c) a request takes 2 seconds, and engineers do not yet know which service is slow. Choose the primary signal for each and explain why.

**Suggested answers:** (a) use metrics and PromQL to inspect the trend, group by service, and build alerts; (b) use logs filtered by request ID, plus traces if available, to identify the specific error; (c) use traces to examine individual span durations, then cross-check metrics to see whether the slowdown is widespread.

**Key takeaway:** metrics provide the quantitative picture over time; logs provide event context; traces show the execution path. Prometheus handles the metrics branch—excelling at scraping, labels, PromQL, rules, and its TSDB—while a strong observability system links all three signals around the operational questions you need to solve.
