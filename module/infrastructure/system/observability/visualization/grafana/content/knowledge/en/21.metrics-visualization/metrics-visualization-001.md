# Choosing Metrics Based on Operational Questions and Measurement Contracts

## 1. Lesson Objectives

In the **Metrics Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize metrics from Prometheus or compatible sources, then connect the results with Loki logs and Tempo traces for incident analysis. Dashboard quality starts with a decision made before even choosing Stat, Time series, or Heatmap: **which metric actually answers the operational question?**

A dashboard can have dozens of chart lines and still fail to help the on-call engineer answer "is the service serving requests successfully?", "when did user latency start increasing?", or "which resource is bottlenecking the system?". The reason is often that metrics are chosen by familiar names, by whatever an exporter happens to provide, or by what Grafana can plot, rather than by a **verifiable measurement definition**.

After this lesson, learners can:

1. Translate an operational question into one or more quantities to measure.
2. Define a **measurement contract**: entity, event, population, unit, metric type, labels, time window, aggregation, and freshness.
3. Distinguish Counter, Gauge, Histogram, and Summary in the Prometheus metric model.
4. Select metrics according to **RED** (Rate, Errors, Duration) and **USE** (Utilization, Saturation, Errors) questions, while understanding the limits of each framework.
5. Choose the right counter rate, error ratio, histogram buckets, quantile, gauge, and aggregation in PromQL.
6. Avoid pitfalls such as summing p95s, taking the rate of a gauge, mixing multiple tenants, comparing two metrics with different populations, or turning No data into 0.
7. Inspect metrics and labels in Grafana Explore, choose appropriate visualizations/Units, and verify results with logs/traces.
8. Design a small, clear, maintainable catalog of metrics sufficient to answer operational questions.

> **Example scope:** Metric names, labels, and values in this lesson are illustrative and do not assert their existence in the learner's environment. Queries only return results if the application/exporter has instrumented them and Prometheus or a compatible source has scraped/ingested the data. Replace names with actual metrics before use.

## 2. Start with an Operational Question, Not a Metric Name

Before opening Grafana, write down the question the user needs to answer. A good question identifies the **entity**, **quantity**, **scope**, and **decision** to be made.

| Operational question | Quantity to measure | Appropriate metric or calculation |
|---|---|---|
| How many requests are being processed? | Traffic over time | Request counter → rate |
| How many requests are failing? | Error count or error rate/ratio | Counter by status code |
| How long are users waiting? | Processing time distribution | Duration histogram |
| Is the service overloaded? | CPU, memory, queue, connection pool | Gauge and saturation metrics |
| Has any instance stopped being scraped? | Collection status | `up` metric or corresponding health metric |
| Is the queue backing up? | Queue depth and processing rate | Queue depth gauge, enqueue/dequeue counters |
| Did the new deployment degrade the experience? | Latency, errors, traffic by version | Histograms/counters with controlled release labels |
| Which dependency is causing slowness? | Duration by downstream/span | Histogram by dependency or trace spans |

**Example:** The question "is checkout slow?" is too broad. It can be broken down into:

- Does HTTP request p95 latency in production exceed the target?
- Which route has increased p95, and in which window?
- Did traffic increase at the same time?
- Did HTTP 5xx increase?
- Do CPU, queues, or downstream latency show signs of saturation?

These questions require **multiple clearly related metrics**, not a generic "performance" metric.

### 2.1. From Question to Dashboard

~~~mermaid
flowchart TD
    Q[Operational question] --> O[Entity and population]
    O --> M[Select quantity and metric type]
    M --> C[Measurement contract<br/>unit, labels, window, aggregation]
    C --> P[PromQL / source query]
    P --> V[Grafana visualization + Unit]
    V --> X[Verify with Explore, logs, traces]
    X --> D[Evidence-based operational decision]
~~~

If you cannot explain **what** a metric counts, **who/what** it measures, over **what interval**, and in what unit, you should not make it a prominent KPI on a dashboard yet.

## 3. Measurement Contract

Two metrics with similar names are not necessarily comparable or divisible by each other. Before using a metric, record a minimal measurement contract.

### 3.1. Components to Define

| Component | Question to answer | Example |
|---|---|---|
| **Entity / Scope** | Which application, service, instance, route, or dependency is being measured? | `service=checkout, environment=prod` |
| **Event / State** | Counting events or measuring state at a point in time? | Completed requests / currently open connections |
| **Population** | Which items are included in the denominator? | HTTP requests received at the middleware |
| **Unit** | What is the physical/counting unit? | requests, requests/s, seconds, bytes, cores |
| **Metric type** | Counter, Gauge, Histogram, or Summary? | Request counter; Duration histogram |
| **Temporality** | Cumulative, delta, or snapshot value? | Counter increasing since process start |
| **Labels / Dimensions** | Which dimensions can be used for grouping? | service, environment, route |
| **Aggregation** | Can you sum, avg, max, or do you need a histogram merge? | Sum request rate by service |
| **Time window / Step** | What window and evaluation step does the calculation use? | `rate(...[5m])`, 1m step |
| **Freshness** | How delayed is the data, and is scraping regular? | 15s scrape interval |
| **Missing data** | Does no series mean 0, uninstrumented, or scrape failure? | No data requires checking `up` |
| **Owner / Source** | Who creates the metric and which source provides it? | Application team / Prometheus |

### 3.2. Example Contract for HTTP Requests

| Attribute | Illustrative definition |
|---|---|
| Name | `http_requests_total` |
| Description | Total completed HTTP requests recorded by the application |
| Type | Counter |
| Unit | requests |
| Population | Requests passing through middleware; excludes requests rejected before middleware |
| Labels | service, environment, method, route, code |
| Excluded labels | user_id, raw URL, request ID, token |
| Rate query | `rate(...[5m])` |
| Error definition | `code` belonging to HTTP 5xx group |
| Error ratio denominator | All HTTP requests in the same population and window |
| Owner | Application team |

This contract helps dashboard authors understand why **request count at the gateway** can differ from **request count at the application**. A single request retried across multiple services may be counted at multiple layers; summing those metrics into "total system requests" can double-count.

### 3.3. Metric Name and Unit

Prometheus generally recommends metric names with suffixes describing the unit or meaning:

- `http_requests_total` — counter counting requests.
- `http_request_duration_seconds` — duration histogram in seconds.
- `process_resident_memory_bytes` — memory in bytes.
- `node_cpu_seconds_total` — CPU time counter in seconds.

The metric name is part of the contract, but **does not replace documentation**. Do not infer a metric is a counter just because its name ends in `_total` without checking its type and how the exporter generates data. With OpenTelemetry, names and Prometheus conversion conventions may depend on the SDK/collector/exporter; read the actual metadata and schema.

## 4. Choosing Metrics According to RED and USE

RED and USE are two frameworks that help review important questions. They are not mandatory metric checklists, nor do they replace a measurement contract.

### 4.1. RED for Request-Handling Services

| Component | Question | Quantity | Illustrative metric |
|---|---|---|---|
| **Rate** | How many requests pass through per second? | Request rate | `rate(http_requests_total[5m])` |
| **Errors** | How many requests fail? | Error count/rate/ratio | Counter with status label |
| **Duration** | How long do requests take? | Latency distribution/quantile | `http_request_duration_seconds_bucket` |

RED fits APIs, web services, and request-handling components. However, "request" must be clearly defined: incoming request, completed request, retry request, or successfully served request.

### 4.2. USE for Resources and Queues

| Component | Question | Quantity | Illustrative metric |
|---|---|---|---|
| **Utilization** | How much of the resource is being used? | CPU utilization, memory usage, pool usage | Gauge or calculated ratio |
| **Saturation** | Does demand exceed capacity or is work waiting? | Queue depth, throttling, pending work | Gauge/counter |
| **Errors** | Does the resource or operation have errors? | Disk errors, connection failures | Counter/Gauge by definition |

USE fits nodes, disks, networks, thread pools, connection pools, and queues. Low CPU utilization does not prove a service is not bottlenecked: threads may be waiting on a database, lock, or connection limit.

### 4.3. Combining RED and USE

- RED shows **what users are experiencing**.
- USE helps find **which resource or queue might explain the symptoms**.

For example, p95 and error rate increase simultaneously, yet CPU is only 20%. In that case, check queue depth, downstream duration, connection pools, and logs; do not conclude the system is normal just because CPU is low.

## 5. Choosing the Right Metric Type

Prometheus has four common metric types in its instrumentation model: **Counter, Gauge, Histogram, and Summary**. The metric type determines which PromQL operations are valid.

### 5.1. Counter — Monotonically Increasing Cumulative Count

A counter represents a cumulative total that only increases, except when reset upon process restart or counter re-initialization.

~~~promql
http_requests_total
process_cpu_seconds_total
http_errors_total
~~~

**Appropriate questions:** how many events have occurred, and how fast is the event rate growing?

With counters, commonly use:

~~~promql
rate(http_requests_total[5m])
~~~

to estimate **events per second** over a 5-minute window, or:

~~~promql
increase(http_requests_total[1h])
~~~

to estimate **additional events over one hour**. `rate()` and `increase()` handle counter resets more appropriately than taking the raw difference between two points.

**Do not use** `rate()` on a Gauge like current active connections. Also do not use a raw cumulative counter directly as "requests in 5 minutes": the counter may have been increasing since process startup and retain a large value.

### 5.2. Gauge — Value That Can Go Up and Down

A gauge is a value at the time of observation that can increase or decrease:

~~~promql
process_resident_memory_bytes
node_memory_MemAvailable_bytes
http_active_requests
queue_depth
~~~

**Appropriate questions:** how many connections are open right now, how much memory is left, how long is the queue currently?

You can use:

~~~promql
max_over_time(queue_depth[15m])
~~~

to find the maximum queue depth over 15 minutes, or:

~~~promql
avg_over_time(process_resident_memory_bytes[5m])
~~~

to view the average value over a window. Choose the aggregation according to the question; do not take `rate(queue_depth[5m])` and call the result queue depth.

### 5.3. Histogram — Distribution of Observations

A histogram records observations into buckets and typically includes a total observation count (`_count`) and total value sum (`_sum`). Classic Prometheus histograms usually expose `_bucket` series with label `le`, where the buckets are **cumulative**.

Example metric:

~~~text
http_request_duration_seconds_bucket{le="0.1"}
http_request_duration_seconds_bucket{le="0.3"}
http_request_duration_seconds_bucket{le="1"}
http_request_duration_seconds_bucket{le="+Inf"}
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

A histogram is appropriate when you need:

- p50/p90/p95/p99 over an aggregatable population.
- Latency distribution over time via a Heatmap.
- Fraction of observations below an SLO threshold.
- Comparison of distributions across services/versions, if bucket schemas are compatible.

With a classic histogram, estimate p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

`rate()` is applied to the bucket counters; keep `le` in the aggregation so `histogram_quantile()` receives the bucket boundaries. The result has the same unit as the base metric—in this example, **seconds**.

### 5.4. Summary — Quantiles Computed at Instrumentation

A Summary typically exports client/instrumentation-computed quantiles alongside `_sum` and `_count`. For example, it may provide quantiles 0.5, 0.9, and 0.99. Summary quantiles **cannot be validly summed or merged across multiple instances** like histogram buckets.

If you want a service-wide p95 across multiple pods, classic/native histograms are generally more flexible. If the source only provides Summary quantiles, understand the scope of each series and do not average pod p95 values.

### 5.5. Type Selection Table

| Question | Type to consider | Common calculation | Avoid |
|---|---|---|---|
| Total requests processed | Counter | Counter value or `increase()` | Calling raw counter req/s |
| Requests/second | Counter | `rate()` | `rate()` on a Gauge |
| Open connections | Gauge | Current value, max/avg over time | `increase()` as if it were a counter |
| How long is the queue | Gauge | Current/max/avg | Looking only at CPU |
| p95 latency across multiple pods | Histogram | `histogram_quantile()` on properly summed buckets | Averaging p95s |
| Per-instance pre-instrumented p95 | Summary/Histogram | Read quantile within exact scope | Summing quantiles |

## 6. Defining the Population: Who/What Is Included in the Metric?

A metric is only meaningful when the **measurement sample** is known. A system may emit multiple metrics named "requests", each measured at a different point.

| Recording point | Possible measured population | Comparison pitfall |
|---|---|---|
| Load balancer | Requests reaching ingress, including requests that never reach the app | Comparing directly with app requests that passed middleware |
| API gateway | Requests after auth/routing | Ignoring requests rejected before the gateway |
| Application handler | Requests entering the handler | Excluding proxy or connection errors |
| Database client | Query/retry invocations | Treating one query as one user request |
| Trace spans | Created and sampled spans | Treating sampled traces as the entire request population |

### 6.1. Error Ratio Denominator Must Match Numerator

HTTP 5xx error ratio is calculated as:

\[
\text{5xx ratio} = \frac{\text{5xx requests}}{\text{all requests in the same population}}
\]

If the numerator is 5xx at the application but the denominator is total requests at the gateway, the ratio is no longer the error ratio of the same population. If a layer retries requests multiple times, summing metrics across layers can double-count.

**Rule:** Numerator and denominator must share the same scope, the same key filters, and the same time window; they should differ only in the error-defining condition.

### 6.2. Route Labels Must Be Stable

The route label should be a route template like `/orders/{order_id}`, not a raw URL like `/orders/948372`. URLs containing dynamic IDs generate vast numbers of series and cause metric cardinality to grow rapidly.

Avoid labels containing user ID, email, session ID, request ID, raw URL/query string, trace ID, or tokens. Per-request searchable details generally belong in logs/traces, not high-cardinality metric labels.

## 7. Labels: Analytical Dimensions Must Be Useful and Bounded

Labels allow grouping and filtering series. However, each label combination creates a separate time series; adding unbounded dimensions can cause cardinality to explode.

### 7.1. Practical Label Set

| Label | Purpose | Rule |
|---|---|---|
| `service` | Distinguish services | Stable name, does not change per request |
| `environment` | Separate prod/staging/dev | Finite, standardized values |
| `method` | GET/POST/... | Finite set |
| `route` | Endpoint template | Never use raw URL |
| `code` | HTTP status or status class | Choose needed granularity |
| `region`/`cluster` | Deployment scope | Controlled count |
| `version` | Compare releases | Keep clear label convention and lifecycle |

Not every metric needs every label. For example, a process memory metric may need `service`/`instance` but not `method`/`route`/`code`.

### 7.2. Cardinality Grows as the Product of Values

If a metric has 10 services, 3 environments, 5 methods, 80 route templates, and 6 code groups, theoretical combinations can reach:

\[
10 \times 3 \times 5 \times 80 \times 6 = 72{,}000
\]

series for **a single metric family** before accounting for instances/regions/replicas. This is an illustrative multiplication; actual series count depends on observed combinations.

If `route` is replaced with raw URLs or `user_id` is added, series count can grow with request volume. High cardinality consumes memory, index space, ingest capacity, query resources, and slows dashboards.

### 7.3. Use Labels to Group, Logs/Traces to Drill Down

Metrics should answer "which service/route has a high error rate?". Once the route or service is identified, use Loki to search logs and Tempo to find traces by context/ID. Do not try to stuff every detailed attribute into labels just to filter a dashboard.

## 8. Choosing Aggregations by Metric Semantics

`sum`, `avg`, `max`, `min`, and `count` are not interchangeable. They answer different questions.

| Aggregation | Appropriate question | Example | Risk |
|---|---|---|---|
| `sum` | Total traffic/errors/bytes across instances | Total requests/s of a service | Double-counting if multiple layers measure the same event |
| `avg` | Mean value across instances | Average CPU | Hides a single overloaded instance |
| `max` | Worst instance/bucket | Highest queue depth | Does not describe most of the system |
| `min` | Lowest remaining resource | Lowest available memory | Must understand `min` meaning in scope |
| `count` | How many series/objects | Number of instances emitting a metric | Not the number of events |

### 8.1. Rate by Service

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

First apply `rate()` to each counter series, then sum by service. This is the standard pattern for aggregating request rate across instances of a service.

### 8.2. Error Ratio by Service

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{environment="prod",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

The result unit is **percent 0–100** because the expression multiplies by 100. If you want a 0–1 fraction, omit `100 *` and select the corresponding unit. When the denominator is 0 or no series exist, the result may be No data/NaN; do not automatically interpret this as 0%.

### 8.3. Do Not Average Ratios If You Want the Population-Wide Ratio

Suppose:

| Service | Requests | 5xx | Error ratio |
|---|---:|---:|---:|
| A | 9,900 | 99 | 1% |
| B | 100 | 10 | 10% |

The arithmetic mean of the two ratios is **5.5%**, whereas the combined ratio across all requests is:

\[
\frac{99 + 10}{9{,}900 + 100} \times 100 \approx 1.10\%
\]

If the dashboard needs the population-wide error ratio, you must **divide total errors by total requests**, not average per-service percentages. If the question is comparing the quality of each individual service, keep each ratio separate.

## 9. Choosing Histograms and Quantiles for Latency Questions

### 9.1. Mean Does Not Replace p95

Mean latency can be skewed by a few very slow requests, or hide a slow tail when most requests are fast. p95 answers "95% of observations fall below this estimated threshold", while p99 focuses deeper on the tail.

| Metric | Answers | Limitation |
|---|---|---|
| Mean/average | Average level | Does not show distribution/tail |
| p50 | Median | May ignore a group of slow requests |
| p95 | High tail of most requests | Accuracy depends on buckets/samples |
| p99 | Very high tail | Noisy when sample count is low |
| Histogram | Distribution shape and frequency | Requires proper bucket design and query |

No single quantile is always right. Interactive APIs may need p95/p99; batch jobs may need duration by job class and completion time; systems with very low request volume require caution when interpreting p99.

### 9.2. Classic Histogram: Computing Quantiles

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

This is the estimated p95 of the **entire checkout population within the query scope**, merging series before computing the quantile. The unit is seconds if the histogram records seconds.

To keep p95 separate per route:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Only keep `route` if cardinality is controlled and the question requires per-route breakdown.

### 9.3. Fraction of Requests Below a Threshold

If the classic histogram has a 0.3-second bucket boundary:

~~~promql
sum(
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
~~~

The expression returns the **fraction of requests with duration ≤ 0.3 seconds** in the same scope, assuming the corresponding bucket/count metrics exist. Multiply by 100 for a percentage. This can be an appropriate SLI if the service objective defines a 300 ms threshold; the threshold must come from the SLO/user need, not an arbitrary pick.

### 9.4. Bucket Boundaries Affect Accuracy

A histogram only knows how many observations fall within each range. With a classic histogram, p95 is interpolated between bucket boundaries; overly wide buckets in the critical region reduce quantile accuracy.

For example, a system with a 300 ms SLO should have useful bucket boundaries around that region rather than only 0.1 s and 1 s. Individual request durations inside a bucket cannot be recovered exactly from aggregated data.

### 9.5. Native Histograms and Summaries

Prometheus native histograms have a different bucket structure from classic histograms and support corresponding PromQL functions. Ingestion/query/rendering support depends on Prometheus, Grafana, and exporter versions. **Do not mechanically apply** classic `_bucket{le=...}` queries to native histograms.

Summary quantiles are computed at instrumentation time and typically cannot be merged across replicas. If service-wide quantiles are needed, consider histograms and verify the schema before deploying.

## 10. Choosing Metrics for Resources and Saturation

### 10.1. CPU: Utilization Requires the Right Scope

`process_cpu_seconds_total` is a cumulative CPU time counter, not a direct CPU percentage. A rate query can represent average CPU cores consumed per process:

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{service="checkout"}[5m])
)
~~~

The result can be interpreted as **CPU-seconds per second**, equivalent to the average number of CPU cores used in the aggregated scope. To express it as a percentage, you must identify the denominator (allocated cores/capacity) and scale/divide appropriately.

With node exporter, CPU utilization formulas typically rely on rates of `node_cpu_seconds_total` by `mode`; `idle` and other modes must be handled according to exporter documentation. Do not treat a process CPU metric as total node CPU.

### 10.2. Memory: Usage, Available, and Limit

Memory can be viewed as process resident memory, container working set/usage, node available memory, or allocated memory limit.

A chart showing only resident bytes does not answer whether a container is approaching its limit. If a ratio is needed, divide usage by the **limit in the same scope** and define how missing or zero limits are handled.

### 10.3. Queues and Connection Pools

Queue depth is a Gauge and usually requires viewing **current value**, **window max**, and **processing rate**. A continuously growing queue while throughput remains flat can indicate saturation. A single snapshot of `queue=0` does not prove there was no bottleneck earlier.

For connection pools, track connections in use, available/idle, max connections, waiters, and wait duration/timeouts. Pool utilization should use numerator and denominator from the same pool, timestamp, and unit. If max connections changes via configuration, the dashboard should reflect the updated limit rather than hard-coding a constant.

## 11. Choosing Metrics by SLI/SLO and User Impact

A metric can be technically accurate yet fail to represent user experience. An SLI must clearly define the "good event" condition and total population.

\[
\text{Availability} =
\frac{\text{eligible successful requests}}{\text{all eligible requests}}
\]

\[
\text{Latency SLI} =
\frac{\text{eligible requests under threshold}}{\text{all eligible requests}}
\]

**Eligible** must be defined: are health checks, internal traffic, retries, or cancelled requests included? If environments or routes have different policies, document them explicitly.

### 11.1. Do Not Confuse Technical Metrics with SLIs

| Technical metric | Possible SLI needed | Why |
|---|---|---|
| CPU utilization | Successful request ratio | Low CPU does not prove user requests succeed |
| Pod Ready | Good-outcome request ratio | Pod Ready does not guarantee healthy dependencies |
| HTTP 5xx count | Error ratio over eligible population | Raw counts are not normalized by traffic |
| p95 duration | Fraction of requests below latency threshold | p95 is only one quantile |
| Queue depth | Wait time or on-time job completion ratio | Queue length is not directly user latency |

### 11.2. Error Budget and Burn Rate

When an SLO exists, you can observe **error budget burn rate** to see how fast the error budget is being consumed. The exact formula depends on the SLI, SLO target, compliance window, and handling of ineligible requests. Do not take an arbitrary error ratio and call it burn rate without dividing by the error budget allowance.

Dashboards should distinguish **SLO target**, **Observed SLI**, and **Error budget remaining/burn rate**. Alert thresholds must follow a dedicated alerting process; panel threshold colors do not automatically create alerts.

## 12. Choosing Metrics and Visualizations in Grafana

Only after defining the measurement contract should you choose a panel.

| Data shape / question | Often suitable visualization | What to configure |
|---|---|---|
| Current value: targets UP, queue depth | Stat | Unit, thresholds, No data behavior |
| Values changing over time: req/s, CPU | Time series | Unit, legend, time range, query step |
| Latency distribution over time | Heatmap | Bucket interpretation, Y unit, color scale |
| Top services/routes by errors | Table or Bar chart | Sort, filter, limit, labels |
| Single current SLI number | Stat/Gauge | Unit, target, population, window |
| Correlation between two quantities | XY chart | Numeric X/Y, same scope/time window |

### 12.1. Unit Must Come from the Metric Contract

| Metric/query | Unit to set | Do not set |
|---|---|---|
| `rate(http_requests_total[5m])` | requests/sec | requests |
| `increase(http_requests_total[1h])` | requests | requests/sec |
| `process_resident_memory_bytes` | bytes | percent if not divided by limit |
| Histogram duration seconds | seconds | milliseconds if not multiplied by 1000 |
| Error ratio multiplied by 100 | Percent (0–100) | Percent (0–1) |
| Fraction from 0 to 1 | Fraction or Percent (0–1) | Percent (0–100) if not multiplied by 100 |

Grafana's Unit setting **does not automatically transform query values**. Changing the display label from seconds to milliseconds without changing the data misleads readers by a factor of 1,000.

### 12.2. Title and Description Should State Scope Clearly

A good panel tells viewers the entity, metric, window, unit, environment/tenant scope, and population.

Example title: **Checkout — HTTP 5xx ratio (%) · rolling 5m · prod**. A title like "Errors" is too vague without additional description.

## 13. Discovering and Verifying Metrics in Grafana Explore

### 13.1. Metric Lookup Workflow

1. Open **Explore** and select the Prometheus data source for the right environment/tenant.
2. Check the query builder or metric browser to find metrics relevant to the question.
3. Read metric name, labels, type, and help/metadata if provided by the data source.
4. Run the raw query in Table or Time series mode to understand values and labels.
5. Check time range, scrape freshness, and target status.
6. Write PromQL calculations matching the type; compare against raw series.
7. Open Query inspector to inspect the request, response, step, and query duration.
8. Only add understood queries to a dashboard; set Unit and description.

### 13.2. Checking Target and Metric Availability

~~~promql
up{job="checkout"}
~~~

`up` typically indicates whether Prometheus scraped the target successfully (1) or failed (0) on the most recent scrape. The selector `job="checkout"` only fits if the `job` label actually has that value. Missing series may result from unconfigured targets, different labels, or permissions/tenant scope.

Check whether the metric has series:

~~~promql
count by (service) (
  http_requests_total{environment="prod"}
)
~~~

This returns the number of **time series** per service in the result, not the number of requests. Do not title a panel "Request count" for this `count(...)` expression.

### 13.3. Checking Freshness

~~~promql
time() - timestamp(up{job="checkout"})
~~~

The result is the offset in seconds between evaluation time and sample timestamp, if the series exists. This is a freshness indicator for the `up` sample, not a measure of end-to-end latency across the entire metrics/logs/traces pipeline.

## 14. Combining Metrics with Logs and Traces

Metrics show **trends and magnitude**; logs/traces help locate **specific events and execution paths**.

~~~mermaid
flowchart TD
    M[Metric: p95 rising / 5xx rising] --> Q[Lock down service, environment,<br/>time range, and metric contract]
    Q --> L[Loki: filter ERROR/timeout<br/>in same scope and time]
    L --> T{Trace ID or trace context available?}
    T -->|Yes| X[Tempo: open trace and spans]
    T -->|No| S[Search by service/time<br/>if supported]
    S --> X
    X --> R[Correlate dependencies, span duration,<br/>errors, and root-cause hypothesis]
~~~

Example LogQL if Loki has corresponding labels:

~~~logql
{environment="prod",service_name="checkout"} |= "timeout"
~~~

If a log contains `trace_id`, you can open the corresponding trace in Tempo via a configured data link/correlation. Metrics and logs may use different label names (`service` vs `service_name`); traces often use resource attributes such as `service.name`. You must verify mappings, data source UIDs, tenants, and permissions.

**Do not use sampled traces to replace a request counter** when total request count or population-wide error ratio is required. A sampled trace represents only a subset of data according to the sampling policy.

## 15. Common Mistakes When Choosing Metrics

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Choosing a metric because its name sounds like the question | Name does not fully describe population/type/unit | Read metadata and measurement contract |
| Using a raw counter as req/s | Counter is a cumulative total | Use `rate()` |
| Using `rate()` on a Gauge | Gauge can go up and down | Read value, `avg_over_time`, or `max_over_time` as appropriate |
| Averaging pod p95 values | Quantiles do not combine linearly | Aggregate histogram buckets first, then compute quantile |
| Dividing app 5xx by gateway total requests | Numerator/denominator have different populations | Use the same scope and filters |
| Using series `count()` as event count | `count()` counts series | Read `_count`/counter or the right event metric |
| Treating No data as 0 | Could be failed scrape, missing label, retention, or permissions | Check `up`, freshness, and query |
| Adding `user_id`/`request_id` as labels | Cardinality explosion | Keep details in logs/traces |
| Using average CPU across all instances | One bottlenecked instance can be hidden | Inspect max/distribution per instance |
| Calling error count an error ratio | Not normalized by traffic | Divide errors by requests in the same population |
| Changing Grafana Unit without changing query | Display label does not change underlying numbers | Convert data properly or set matching Unit |
| Comparing p95 of two services with different bucket schemas | Differences may come from instrumentation | Standardize buckets/contract or note limitations |
| Comparing prod metrics with staging logs | Different tenant/environment | Keep scope aligned via variables and links |
| Packing too many metric panels | Increases load and dilutes key questions | Choose minimal metric set aligned to goals |

## 16. Checklist for Designing a Dashboard Metric Catalog

Before adding a metric to a dashboard, answer:

- [ ] What specific operational question does this metric answer?
- [ ] Is it measuring an event or a state? Is the metric type Counter, Gauge, Histogram, or Summary?
- [ ] Is the measured population clearly described? Which requests are excluded?
- [ ] What are the units of the raw metric and the query output?
- [ ] Are labels stable, useful, and cardinality-bounded?
- [ ] Does the aggregation preserve the right scope? Is there a risk of double-counting?
- [ ] Are time window, query step, and scrape interval reasonable?
- [ ] Are No data, zero, stale, and target down distinguished?
- [ ] For latency, are appropriate histogram/buckets and quantile calculations used?
- [ ] Do the dashboard title, description, legend, and Unit state the meaning accurately?
- [ ] Has the query been verified in Explore and Query inspector?
- [ ] Can you drill down to logs/traces with the same environment/service/time range?
- [ ] Is there an owner responsible for the metric and measurement contract documentation?

## 17. Hands-On Exercise: From Questions to Metrics and Panels

### 17.1. Scenario

The on-call team needs a dashboard for the production `checkout` service. They want to know:

1. Is traffic spiking?
2. Is the HTTP 5xx ratio exceeding the internal threshold?
3. Are users waiting longer?
4. If latency increases, are there signs of saturation?
5. Can related logs and traces be found?

### 17.2. Write the Measurement Contract

| Question | Metric type | Illustrative metric | Query output | Unit |
|---|---|---|---|---|
| Traffic | Counter | `http_requests_total` | `rate(...[5m])` | requests/sec |
| 5xx ratio | Counter with `code` label | `http_requests_total` | `rate(5xx) / rate(all) × 100` | Percent 0–100 |
| Latency p95 | Histogram | `http_request_duration_seconds_bucket` | `histogram_quantile(0.95, ...)` | seconds |
| CPU | CPU time counter | `process_cpu_seconds_total` | `rate()` by service | average CPU cores |
| Queue depth | Gauge | `queue_depth` | Current/max value | items |
| Target health | Gauge generated by Prometheus | `up` | Value 0/1 | none |

Metric names are hypothetical; if the system does not instrument them, locate equivalent metrics or add instrumentation following the team's process.

### 17.3. Write Sample Queries

**Traffic:**

~~~promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

**HTTP 5xx ratio:**

~~~promql
100 *
sum(rate(http_requests_total{
  environment="prod",
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="prod",
  service="checkout"
}[5m]))
~~~

**p95 latency:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
~~~

**Current queue depth:**

~~~promql
queue_depth{
  environment="prod",
  service="checkout"
}
~~~

**Target scrape health:**

~~~promql
up{
  environment="prod",
  job="checkout"
}
~~~

If `queue_depth` or label `job="checkout"` does not exist, the corresponding query returns no data; cross-check with the actual exporter/schema.

### 17.4. Select Panels and Verify

| Panel | Visualization | Key settings |
|---|---|---|
| Traffic | Time series | requests/sec, legend by service |
| 5xx ratio | Stat + Time series | Percent 0–100, SLO-aligned thresholds |
| p95 | Time series | Seconds, describe histogram and window |
| Queue depth | Time series/Stat | Items, current and max if needed |
| Target health | Stat/Table | Values 0/1, distinguish No data |

In Grafana:

1. Run each query in **Explore** first.
2. Check labels and data over the same time range.
3. Create appropriate panels and set the correct Unit.
4. Open Query inspector to inspect the expression, step, and execution time.
5. Test switching environment/service if the dashboard uses variables.
6. When p95/5xx is abnormal, open Loki and Tempo with the same scope/time.

### 17.5. Analysis Exercise

Suppose the dashboard shows illustrative results:

| Window | Traffic | 5xx ratio | p95 | Queue depth |
|---|---:|---:|---:|---:|
| 03:00–03:05 | 100 req/s | 0.2% | 180 ms | 3 |
| 03:05–03:10 | 160 req/s | 0.3% | 210 ms | 4 |
| 03:10–03:15 | 280 req/s | 2.8% | 850 ms | 42 |
| 03:15–03:20 | 250 req/s | 2.1% | 720 ms | 35 |

**Questions:**

1. Which metrics changed together during 03:10–03:15?
2. Can you conclude that increased traffic is the direct cause of the errors?
3. Which metrics should be expanded to check saturation?
4. How should you search logs/traces to verify?

**Suggested answers:** Traffic, 5xx ratio, p95, and queue depth all increased together; this is temporal correlation, not proof of causation. Check CPU, connection pools, downstream latency, queue throughput, and deployment events; filter Loki for timeouts/errors in the same window, then open Tempo traces if trace ID/context is present.

## 18. Self-Check Exercises

### Exercise A — Counter or Gauge?

Choose the appropriate type and calculation for:

1. Total requests since process startup.
2. Currently running concurrent requests.
3. Total CPU seconds consumed by the process.
4. Messages waiting in a queue.

**Answer:** (1) Counter, use `rate()`/`increase()` for rate/increase in a window; (2) Gauge; (3) Counter, use `rate()` to see average CPU cores; (4) Gauge.

### Exercise B — Error Ratio

Service A has 9,000 requests and 90 errors; service B has 100 requests and 10 errors. Calculate per-service error ratio, the arithmetic mean of the two ratios, and the combined ratio.

**Answer:** A = 1%; B = 10%; arithmetic mean = 5.5%; combined ratio = 100/9,100 ≈ 1.10%. If the question is the ratio across all requests, use the combined ratio.

### Exercise C — Why Not Average p95?

Two pods have p95 values of 100 ms and 900 ms, respectively. A dashboard author averages them to 500 ms as the service p95.

**Answer:** Wrong. Quantiles do not combine linearly; you must aggregate compatible histogram buckets first and then compute `histogram_quantile()`, or use appropriate distribution data.

### Exercise D — No Data or Zero?

The queue depth metric does not appear on one instance. Can you set its value to 0?

**Suggested answer:** Not yet. Check target scrape, instrumentation, label selectors, permissions, and freshness. Only record 0 if the contract confirms the queue is being observed and is actually empty.

### Exercise E — Which Labels Should Be Avoided?

A request metric has labels `service`, `environment`, `route`, `user_id`, `request_id`. Suggest which labels to keep and where to store the remaining details.

**Answer:** Typically keep `service`/`environment`/cardinality-controlled `route` templates; drop `user_id`/`request_id` from metric labels and move those details to logs/traces with appropriate access policies.

### Exercise F — Choosing Metrics for "Slow API"

A dashboard shows only average CPU. Why is this insufficient to conclude the API is not slow? List at least three metrics to add.

**Suggested answer:** Low CPU does not rule out queues, locks, network, or dependency latency. Add request duration histogram/p95, request rate, error ratio, queue depth, connection pool, and downstream latency.

### Exercise G — Unit

The query `rate(http_requests_total[5m])` returns 42. The author sets Unit to requests. What is wrong?

**Answer:** The output is requests/second, so Unit must be requests/sec. Unit only formats the number; it does not change the calculation.

### Exercise H — Scope of Numerator and Denominator

The numerator counts 5xx at the application; the denominator counts all requests at the gateway. Why does the ratio no longer reflect the error ratio of the same population?

**Answer:** The two metrics measure at different points, which may differ in retries, blocked requests, and population. Choose numerator/denominator in the same scope, or explicitly label it as a cross-layer ratio rather than calling it a standard error ratio.

### Completion Checklist

- [ ] Can translate an operational question into quantities to measure.
- [ ] Can write a measurement contract with population, unit, type, labels, window, and owner.
- [ ] Can distinguish Counter, Gauge, Histogram, and Summary.
- [ ] Can apply RED/USE according to the right question.
- [ ] Uses `rate()`/`increase()` properly on counters and does not apply them to gauges.
- [ ] Aggregates histograms properly before computing quantiles.
- [ ] Keeps numerator/denominator in the same population when computing ratios.
- [ ] Controls label cardinality and avoids dynamic IDs.
- [ ] Distinguishes zero, No data, stale, and target down.
- [ ] Verifies metrics in Explore and Units in Grafana panels.
- [ ] Knows how to drill down metrics → logs → traces with the same scope.

## 19. Official References

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus — Query functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Naming metrics](https://prometheus.io/docs/practices/naming/).
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Configure standard options and units](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Takeaway:** Good metric selection starts from **operational questions and a measurement contract**, not from a metric name or a chart type. You must know **who/what the metric measures, where, in what unit, with what population, and over what time**; only then choose the aggregation, PromQL, Unit, and visualization. The right metric ensures the dashboard answers the right question; metrics, logs, and traces linked within the same scope allow operators to verify root causes.
