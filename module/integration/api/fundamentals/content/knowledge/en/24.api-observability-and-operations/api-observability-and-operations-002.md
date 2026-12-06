# Tracking Success Rate, Error Rate, Latency, and Resource Utilization

An API returning `200 OK` for most requests can still deliver a poor experience: 5% of requests take over 8 seconds, some order-creation transactions are only **accepted** with `202 Accepted` yet never complete, or database connections hit their limit causing errors to spike during peak hours. Conversely, a high `404` rate on a scanned endpoint can turn an "error" chart bright red even while legitimate users access the system normally.

To operate an API reliably, one cannot monitor only total request counts or exception counts. One must define **how success is understood**, classify errors by responsibility, measure **latency distributions** instead of only averages, and observe **resources being used or saturated**. Those signals must connect back to a request, a business operation, a deployment version, and dependent systems to support diagnosis, alerting, and design improvements.

This lesson belongs to the **API Observability and Operations** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. With the goal of building a foundation for designing APIs as **communication contracts between systems**, we connect request-response, HTTP statuses, retries, security, performance, caching, and asynchronous jobs to a measurement system reflecting **the commitments clients actually observe**.

After this lesson, learners can:

- Distinguish **HTTP success rate**, **business success**, **error rate**, and **availability SLI**.
- Define the denominator, eligible request set, classification of `4xx`/`5xx`/timeouts, and verifiable SLOs.
- Measure latency via percentiles/histograms and understand differences among gateway, origin, and client latency.
- Monitor throughput, CPU, memory, connection pools, queues, and saturation to locate bottlenecks.
- Design dashboards, alerts, metric labels, and trace/log correlation while controlling cardinality and sensitive data.
- Build investigation workflows when error rate or p99 rises, test observability, and avoid operational misconceptions.

## 1. Four Fundamental Questions When Observing an API

The four questions are:

1. **How many requests arrived?** — Traffic, request rate, and operation mix.
2. **How many requests achieved the committed outcome?** — Success, errors, and availability.
3. **How long did clients wait?** — Latency, tail latency, and timeouts.
4. **How much processing capacity remains?** — Resources, saturation, queuing, concurrency, and dependency health.

A dashboard answering only one question is rarely sufficient. For instance, falling traffic can make CPU drop, yet it could also happen because **the gateway has started rejecting requests**. Low CPU does not mean the API is healthy if the database connection pool is blocked and every worker is waiting.

| Signal | Data to collect | What it answers | Easy to misinterpret |
|---|---|---|---|
| **Traffic** | Requests/sec, operation, method | Incoming volume and load shifts | Low RPS may mean the system lost the ability to receive requests |
| **Success/error** | Status, outcome, timeout, rejection | Are clients getting appropriate results? | 202 does not mean business completion |
| **Latency** | Duration/histogram, timeouts, percentiles | How long clients wait, how bad the tail is | A good mean can hide a terrible p99 |
| **Resource/saturation** | CPU, memory, DB pool, queue, in-flight | Does the system have spare capacity? | CPU is low yet the connection pool may be full |
| **Dependency** | Upstream calls, errors/latency, queue lag | Are errors propagating from other services? | Lumping provider errors into client business errors |
| **Business outcome** | Order completed, payment reconciled | Was the business goal completed? | HTTP 200/202 only describes one communication step |

No single value such as `success_rate` suffices to describe overall API quality. A **set of clearly and consistently defined indicators** is needed.

## 2. Separating Four Result Layers: Transport, HTTP, Application, Business

Consider a report-generation command:

```http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"month":"2026-11"}
```

The server responds:

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_810
Content-Type: application/json

{"jobId":"job_810","status":"queued"}
```

Over the wire, HTTP succeeded. Yet the report may fail later due to out-of-memory, an unavailable data source, revoked data-read permissions, or a hung worker. Therefore, distinguish:

| Layer | Success state | Failure examples |
|---|---|---|
| **Transport** | TCP/TLS/HTTP exchange completes | Connection reset, TLS error, client timeout before response |
| **HTTP** | Endpoint returns a response matching the request per contract | 5xx, 429 from overload, status/headers violating contract |
| **Application** | Server executes the corresponding application step | Job accepted yet not durably written to queue |
| **Business** | Actual end-to-end outcome achieved | Job fails to produce a file; payment is not reconciled |

**`202` is success of the intake step, not proof of business success.** Similarly, some legacy APIs return `200` with a body `{"success": false}`; this may express a business failure while distorting HTTP SLIs if only status codes are measured.

### 2.1. Two Rates That Should Be Shown Separately on Dashboards

- **HTTP request success rate**: proportion of responses classified as successful per endpoint/organization definition.
- **Business operation completion rate**: proportion of **unique business intents** reaching a successful terminal state within a defined window or cohort.

Do not add these two rates together. One HTTP request might be a poll or retry, while one business operation may traverse multiple requests, queues, and webhooks.

Order example:

```text
Checkout intent op_810
  POST /orders             → 202 Accepted
  GET /operations/op_810   → 200 pending
  GET /operations/op_810   → 200 pending
  Webhook payment          → delivered
  GET /operations/op_810   → 200 completed
```

Counting five HTTP exchanges as five business operations corrupts the denominator. If clients poll frequently, HTTP RPS rises while **the number of orders created does not necessarily increase**.

## 3. Defining Success Rate from the Denominator Before Plotting Charts

A basic formula:

\[
\text{HTTP success rate}
=\frac{\text{requests classified as successful}}
       {\text{requests in the measurement population}}\times100\%.
\]

The hardest problem is not division, but defining **the measurement population** and **"success"**.

### 3.1. Example with Illustrative Data

Over 10 minutes, an endpoint sees:

| Observed outcome | Count |
|---|---:|
| `200` | 8,500 |
| `201` | 200 |
| `304` | 400 |
| `400` from invalid input | 300 |
| `401/403` from missing permissions | 200 |
| `429` from client quota | 100 |
| `500/503` | 200 |
| Timeout with no HTTP response | 100 |
| **Total attempts from client view** | **10,000** |

If simply defined as "all `2xx/3xx` succeed, everything else fails," the rate is `9,100/10,000 = 91%`. Yet that is **not necessarily** the availability the API is responsible for: input/auth errors may be contract-compliant rejections.

If measuring "server-side availability" under a policy that **excludes client-error `400/401/403` and self-inflicted quota `429` from the denominator**, while treating 500/503 and timeouts as serving failures, the rate in the example differs. Every calculation must explicitly document exclusions; never pick a convenient denominator just to keep dashboards green.

### 3.2. Classifying 4xx by Responsibility

| Group | Always a system error? | Recommended measurement |
|---|---|---|
| `400/422` invalid data | Usually not | Track client/validation errors separately |
| `401/403` permissions | Usually not | Track auth anomalies and user impact |
| `404` resource missing | Business-dependent | Can be a normal condition or an SDK bug |
| `409/412` conflict/concurrency | Depends | Track conflicts and retry loops |
| `429` | **Depends on cause** | Separate normal quota policy from overload/capacity |
| `5xx` | Usually reflects serving error | Core input to availability/error SLIs |
| Timeout/reset | May lack HTTP status | Must be measured at gateway/client, cannot rely only on origin status |

A login API repeatedly hit by bots sending wrong passwords will have many `401`s. One should not conclude low availability merely because the `non-2xx` ratio is high. Conversely, if an SDK update causes valid users' requests to fail with `422` en masse, business impact is still severe even if server-side SLI rules exclude `422`.

**Organizations should publish classification policies per SLI**, rather than using "2xx good, 4xx client error, 5xx server error" as an absolute rule.

## 4. Distinguishing HTTP Error Rate, Failure Rate, and Rejection Rate

Different charts answer different questions:

- **HTTP 5xx rate**: fraction of requests returning 5xx from origin/gateway.
- **Client-visible failure rate**: failures actually observed by clients, including timeouts/resets and defined application errors.
- **Validation rejection rate**: fraction of requests rejected by input/schema/business rules.
- **Authorization rejection rate**: requests blocked by permission policies.
- **Throttling rate**: requests receiving `429`, separating designed quotas from overload.
- **Business failure rate**: fraction of terminal `FAILED` operations among observed completed operations.
- **Unknown outcome rate**: fraction of operations whose success/failure cannot be determined within the defined deadline.

For instance, a gateway resets a connection before sending a response: **there is no status to count in the origin's `5xx`**. Looking only at `http_requests_total{status="500"}`, the dashboard may miss the failure. Proxy/client metrics and deadlines/timeouts are also required.

### 4.1. A 5xx Response Does Not Always Mean Side Effects Did Not Happen

With `POST /payments`, a request may have committed a charge at the provider yet timed out returning the response. Request SLIs may record failure/unknown from the client's perspective, while the business outcome may still be successful.

Never automatically retry a request with a **new idempotency key** just because metrics show `5xx`/timeouts. The system needs operation IDs, deduplication, and state reconciliation as specified in the API contract.

## 5. From Metrics to SLI, SLO, and Error Budget

Three concepts to separate:

- **Metric**: measured data, e.g., request count, duration histogram, CPU usage.
- **SLI** (*Service Level Indicator*): a precisely defined quality measurement with a clear request population and semantics.
- **SLO** (*Service Level Objective*): a target for an SLI over a defined window, e.g., "99.9% of valid read requests served successfully over a rolling 30 days."

A request-based SLI formula can be:

\[
\text{Availability SLI}
=\frac{\text{good eligible requests}}
       {\text{eligible requests}}.
\]

Illustrative SLO example:

> Over a rolling 30-day window, at least 99.9% of GET requests from valid clients on the order-lookup operation receive outcomes classified as good. Schema-invalid requests, unauthorized requests, and client-exceeded quotas are measured separately. Server overload, timeouts, or 5xx on the eligible set count as bad.

The phrasing above still needs policies for *cancellations*, client timeouts, and lost telemetry data, yet it is far better than an undefined "99.9% uptime."

### 5.1. Error Budget

If an SLI target is 99.9%, the corresponding **request-based error budget** is **0.1% of eligible requests** in the SLO window. With 1,000,000 eligible requests, that is 1,000 bad requests.

Do not equate this with "43.2 minutes of downtime" in all cases: converting to minutes only fits **time-based availability** in a 30-day window under a specific definition, not every request-based SLI when traffic fluctuates.

Operational value of an error budget:

- Balances release velocity with reliability.
- Tracks remaining budget, consumption rate, and incident impact.
- Alerts based on **burn rate**, not merely absolute error counts.
- Supports decisions to slow rollouts or prioritize reliability when the budget is consumed too quickly.

SLOs must reflect what clients perceive, not simply the metric most convenient for the server.

## 6. Golden Signals, RED, and USE Are Complementary Perspectives

Common observability frameworks:

| Framework | Components | Suited for |
|---|---|---|
| **Four golden signals** | Latency, traffic, errors, saturation | Service health and root-cause investigation |
| **RED** | Rate, Errors, Duration | Request-driven services like HTTP APIs |
| **USE** | Utilization, Saturation, Errors | CPU, memory, disk, network, connection pools |

### 6.1. RED for HTTP APIs

- **Rate**: requests/second per operation.
- **Errors**: failed requests per the chosen definition, typically splitting 5xx/4xx/timeouts.
- **Duration**: latency distribution of requests.

RED is very useful for endpoint dashboards. However, if a request returns `202` quickly while the backend job fails 30 minutes later, RED at the HTTP handler **is not enough**. RED/SLIs are needed at job processing or business operation stages too.

### 6.2. USE for Resources

- **Utilization**: fraction of resource capacity in use, e.g., CPU utilization or DB pool connections in-use.
- **Saturation**: amount of work having to **wait** because a resource is constrained, e.g., queue wait time, blocked tasks, pending acquires.
- **Errors**: resource or dependency errors, e.g., connection acquisition timeouts, OOMs, disk I/O errors.

CPU at 95% may still process cleanly if queues are not growing and latency is stable. Conversely, a DB pool at 100% with rising pending waiters indicates saturation even when CPU is only 20%.

**Do not infer bottlenecks from a single metric.** Observe correlations across traffic, resource utilization, wait times, latency, and errors.

## 7. Measuring Request Rate and Traffic in the Right Units

Request rate is typically measured in `requests/second` (RPS), broken down by operation, method, status class, and environment.

Example custom-named counter metric:

```text
api_http_requests_total{
  service="orders-api",
  route="/v1/orders/{orderId}",
  method="GET",
  status_class="2xx",
  region="ap-southeast-1"
} 932174
```

The counter increments on each completed request at the measurement point. The absolute value `932174` is less useful than **its rate of increase over a time interval**.

PromQL example, assuming the system actually exposes the illustrated metric and labels:

```promql
sum by (route, method) (
  rate(api_http_requests_total{service="orders-api"}[5m])
)
```

This is average RPS over a 5-minute window, not the exact request count at a given nanosecond.

### 7.1. Measuring From Which Layer?

A request may traverse:

```mermaid
flowchart LR
  C["Client"] --> G["Gateway"]
  G --> A["API origin"]
  A --> D["Database / upstream"]
```

Numbers may differ:

- The gateway sees requests blocked at WAF/rate limit; the origin **does not see them**.
- A proxy retries internally: the origin may see multiple attempts for a single client request.
- A CDN serves cache hits: the origin sees fewer GETs than the client sends.
- Clients may retry the same request, making gateway RPS higher than unique business operations.

Therefore, naming and dashboards should distinguish **client requests**, **gateway requests**, **origin attempts**, **upstream attempts**, and **business operations**.

### 7.2. Choosing Route Templates to Keep Cardinality Low

Right:

```text
route="/v1/orders/{orderId}"
```

Avoid:

```text
route="/v1/orders/ord_810"
route="/v1/orders/ord_811"
route="/v1/orders/ord_812"
```

Metric labels by resource ID generate unbounded time series, increasing costs and data-exposure risks. Stable route templates are the right choice for endpoint-level observability.

## 8. Measuring Error Rate with Counters

A request counter with a `status_class` label can help measure the 5xx ratio:

```promql
sum(
  rate(api_http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(api_http_requests_total{
    service="orders-api"
  }[5m])
)
```

**Caveat:** This query divides 5xx by **all** requests, including 4xx. It is an *operational 5xx ratio*, **not automatically an availability SLI** that excludes invalid requests, quotas, and timeouts per policy. If a dashboard is labeled "SLO availability," the numerator and denominator must be instrumented for the exact eligible population.

### 8.1. Zero Traffic Is Not "100% Success"

If the denominator is 0, division is undefined. A Prometheus query may return no data/NaN depending on data and expression; never coerce this into 0% error and display "100% availability" when the API is receiving no requests at all.

Add:

- No-traffic alerts when an endpoint **is expected** to have traffic.
- Synthetic probes/health checks if measuring when real requests are absent.
- SLI undefined or "insufficient data" when samples are missing.
- Handling for metric ingestion/scraping gaps.

Scheduled APIs (monthly batches) should not have the same "5-minute no-traffic" alert as a continuous login endpoint.

### 8.2. Per-Operation Error Rate Matters More Than Overall Rate

Example:

| Operation | RPS | 5xx |
|---|---:|---:|
| `GET /health` | 1000 | 0% |
| `GET /orders/{id}` | 80 | 1% |
| `POST /payments` | 5 | 15% |

When aggregated, 1,000 RPS of health checks can make the overall error rate look low even while payments are suffering a severe outage. Separate by operation/user journey; health/metrics endpoints generally **do not belong** in business SLIs.

## 9. API Latency: Start and End Boundaries Must Be Defined

**Latency** is the duration between two measurement points, which vary by metric.

| Measurement point | Includes | May miss |
|---|---|---|
| **Client-perceived latency** | DNS/TLS/network, retries, wait time, response transfer per measurement tool | Client/network-dependent; hard to collect completely |
| **Gateway latency** | Request receipt to response return through gateway | Network before gateway, some client rendering time |
| **Origin handler latency** | Request entering app to response handler completion | Gateway queue, external network |
| **DB query latency** | Driver-measured query wait and execution | Remaining application steps |
| **Upstream call latency** | RPC/HTTP to dependency | Rest of the workflow |
| **Business completion latency** | From intent acceptance to terminal outcome | Not the duration of a single HTTP exchange |

A `POST /reports` request has an HTTP latency of 40 ms yet a **job completion latency** of 8 minutes. Both metrics are needed; do not report "reports are generated in 40 ms" merely because the server returns 202 quickly.

### 9.1. Defining Measured Latency

For a GET endpoint, one can define:

> Request duration is the interval from when the gateway receives enough metadata to route until it finishes sending the response downstream, measured in seconds, segmented by method and route template.

For the backend, specify whether it includes request body upload, response streaming, middleware queuing, and timeouts. If two environments measure different boundaries, their p95 values cannot be compared directly.

## 10. Mean, p50, p95, p99, and Tail Latency

An API has 100 requests:

- 95 requests complete in 100 ms.
- 5 requests take 8,000 ms.

The mean is approximately:

\[
\frac{95\times100+5\times8000}{100}
=495\ \text{ms}.
\]

Looking only at the 495 ms mean hides the fact that **5 users waited 8 seconds**.

| Metric | Simple interpretation | When useful |
|---|---|---|
| Mean | Total duration / request count | Load estimation, average cost |
| p50 | About 50% of requests are faster than or equal to this | Typical experience |
| p90/p95 | Significant slow tail | SLOs, regressions |
| p99 | Slowest 1% of requests start from this threshold | Tail latency, contention |
| Max | Longest observed request | Outlier diagnosis, sensitive to small samples |

**Percentiles cannot be arbitrarily added or averaged.** The p95 across two instances cannot be averaged to get the service-wide p95 if traffic differs.

### 10.1. Latency Must Accompany Traffic and Errors

If after a deploy:

- p95 drops from 400 ms to 120 ms.
- Yet 30% of requests time out and are excluded from the histogram.
- Only 70% of requests have recorded durations.

"Improved p95" may be **the metric missing failed samples**, not a real optimization. Check histogram observation counts against request counters/attempts, errors, and timeouts.

For long polling, SSE, streaming, or large uploads, separate endpoints/boundaries because duration may be governed by connection hold time rather than business processing quality.

## 11. Histograms for Computing Percentiles and Latency SLIs

Histograms store observation counts falling within duration bounds. An illustrative classic Prometheus histogram:

```text
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.1"} 12500
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.25"} 18000
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.5"} 19400
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="1"} 19800
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="+Inf"} 20000
api_http_request_duration_seconds_sum{route="/v1/orders/{orderId}"} 3100
api_http_request_duration_seconds_count{route="/v1/orders/{orderId}"} 20000
```

`le` buckets are **cumulative**: the 0.5-second bucket already includes requests under 0.1/0.25 seconds. Total `_count` must match the `+Inf` bucket for the same population.

### 11.1. Computing p95 with PromQL

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_http_request_duration_seconds_bucket{
      service="orders-api",
      route="/v1/orders/{orderId}"
    }[5m])
  )
)
```

This approximates percentiles from **classic histogram buckets**, assuming proper metric instrumentation. Do not apply the same syntax blindly to native histograms or client summaries without checking metric structure.

Notes:

- `histogram_quantile` **estimates** using bucket boundaries; overly coarse buckets create large errors.
- Aggregating by `le` is required when using classic histograms.
- Do not average p95 across pods/regions to produce a total p95.
- A 5-minute window can be noisy at low traffic; choose based on SLO and alerting needs.
- Histogram count/sum can compute the mean, but mean does not replace p95/p99.

### 11.2. Threshold-Based Latency SLIs Are Often More Reliable Than p95 Alone

Example SLO: "99% of eligible GETs complete within 500 ms." This can be measured directly:

\[
\text{Latency SLI}
=\frac{\text{eligible requests with duration}\leq0.5\text{ s}}
       {\text{measured eligible requests}}.
\]

If a histogram is recorded specifically for eligible successful GETs with matching labels/population:

```promql
sum(
  rate(api_http_request_duration_seconds_bucket{
    service="orders-api",
    route="/v1/orders/{orderId}",
    method="GET",
    outcome="good",
    le="0.5"
  }[5m])
)
/
sum(
  rate(api_http_request_duration_seconds_count{
    service="orders-api",
    route="/v1/orders/{orderId}",
    method="GET",
    outcome="good"
  }[5m])
)
```

This example measures **within the `outcome=good` population**. If the SLO requires counting errors/timeouts as "bad," the denominator must include all eligible attempts and define how durations are assigned on timeouts; never accidentally exclude them and report a prettier number.

**Bucket selection should be based on SLO thresholds**, e.g., 0.1 / 0.25 / 0.5 / 1 / 2 / 5 seconds. Do not apply arbitrary buckets when needing accurate measurement around a 300 ms threshold.

## 12. Retries, Timeouts, and Coordinated Omission Distort Latency

### 12.1. One Client Request Can Generate Multiple Attempts

Example:

```text
Client operation op_810
  attempt 1 → origin, timeout 2 s
  attempt 2 → origin, 503 after 300 ms
  attempt 3 → origin, 200 after 250 ms
Total client-observed time > 2.5 s + backoff
```

Origin metrics may show one fast 200 request and two failed attempts. Measuring only the successful attempt's duration underestimates client-perceived latency.

Distinguish:

- `attempt_duration`, `attempts_total` at origin/upstream.
- `operation_end_to_end_duration` at client/gateway if available.
- Retry count and retry reason.
- Deadline expired and cancellation counts.

Do not conflate attempts into "three completed operations"; business outcome metrics must key on intent identity.

### 12.2. Coordinated Omission

When a load generator sends a new request **only after the previous request finishes**, a server stall of 5 seconds can stop the generator from **issuing requests that would have arrived during those 5 seconds**. Histograms from load tests can miss significant wait time—a phenomenon called *coordinated omission*.

Therefore, when load testing:

- Identify the traffic generation model: closed-loop or open-loop.
- Compare offered load against completed requests.
- Record wait time starting from the intended send time if the tool supports it.
- Measure queue length/time, deadlines, and dropped requests.
- Do not report a good p99 if rejected or unissued requests increased.

## 13. Breaking Down Latency by Path and Dependency

A total 900 ms request might consist of:

```text
Gateway parsing/auth      15 ms
Worker queue wait        180 ms
Database                 520 ms
Upstream shipping        120 ms
Serialization/response    65 ms
Total                    900 ms
```

These numbers are **illustrative**; actual segments may overlap due to concurrency and cannot always be summed linearly when parallel calls occur.

A distributed trace helps identify which step took time, while metrics show **frequency** and impact across total traffic. Tracing does not replace latency histograms because sampling can miss important requests.

### 13.1. Branches to Separate

- Cache hit vs. miss.
- Read vs. write endpoints.
- Authentication/authorization.
- Small vs. large pagination.
- 200 vs. 304 responses.
- Successful requests vs. timeouts/5xx.
- With vs. without dependency calls.
- An important tenant/cohort, while controlling metric cardinality/privacy.

Failing to separate these groups can mislead analysis. For instance, an increasing cache hit rate lowers overall p95 even as the cache miss branch gets slower.

## 14. Resources: CPU Utilization, Load, and Throttling

Measuring CPU requires knowing the **capacity units** allocated to the pod/VM/container:

- CPU usage in cores or percentage of quota.
- CPU throttling time/events when containers hit limits.
- Run queue / runnable threads under contention.
- System/user CPU time.
- Garbage collection CPU share if using a managed-memory runtime.

Examples:

| Observation | Possible indication | Further checks needed |
|---|---|---|
| CPU 90%, RPS up, p95 up | CPU-bound/saturation | Run queue, profiler, serialization |
| CPU 25%, p95 spikes sharply | Waiting on I/O, pools, locks, network | DB waits, tracing, queues |
| CPU throttling up, reported usage moderate | cgroup/quota limits | Throttling timestamps, pod limits |
| CPU high, RPS flat | Regression/loop/retry storm | Deploy version, error rate |
| CPU drops alongside sudden traffic drop | Possible ingress/gateway failure | Edge requests, network errors |

High CPU utilization **does not automatically mean scaling is needed** if latency/SLOs remain fine, yet combined with saturation and tail latency it can signal a need for optimization or added capacity.

## 15. Memory: Usage, Pressure, Leaks, and GC

Important metrics depending on runtime:

| Metric | Interpretation |
|---|---|
| Process RSS / container memory usage | Resident memory / memory billed to container |
| Heap used / committed | Application heap, especially JVM/managed runtimes |
| GC pause duration/count | Application pauses from GC and tail latency impact |
| Allocation rate | Object creation rate, predictive of GC pressure |
| Page faults / swap | System memory pressure |
| OOM kills / restart count | Signs of exceeding limits or process termination |
| Memory pool saturation | Buffer/connection objects tying up resources |

**High memory usage is not always a memory leak**: caches or runtimes may intentionally use RAM to improve performance. Look at trends relative to traffic, post-GC baselines, across multiple cycles, and against container limits.

For example, an endpoint returning 100,000 items that serializes everything into a single JSON string before streaming can cause memory spikes. Solutions include pagination, controlled streaming, response limits, or optimizing the serializer—not just adding RAM.

### 15.1. Logs and Metrics Also Have Overhead

If every request emits multiple large-payload JSON logs, the system can see increased CPU, disk I/O, and storage bills. Measure the observability pipeline's overhead, especially during retry storms; do not emit logs with raw PII/tokens to "debug more easily."

## 16. Connection Pools, Databases, and Thread/Worker Saturation

A common source of latency is **waiting for a connection**, rather than slow query execution.

Recommended metrics:

- Database connections active/idle/max.
- Requests waiting to acquire a connection.
- Connection acquisition wait time.
- Connection acquisition timeouts.
- Query duration by query/operation type.
- Lock wait duration, deadlocks, transaction duration.
- Slow query count, database throughput, and error rate.
- Worker/thread pool active, queued, and rejected tasks.

### 16.1. Scenario: Low CPU Yet Slow API

```text
DB pool max connections: 20
DB connections in use:   20
Pending acquire:         120
p95 connection wait:     2.5 s
CPU origin:              18%
HTTP p95:                3.1 s
```

Here low CPU does not prove the application has spare capacity. Threads/async tasks are waiting on the DB pool. Increasing API replicas could **subject the database to even more connections** without checking system-wide capacity.

Identify:

1. Which queries hold connections for long durations?
2. Are there long-running transactions or locks?
3. Are N+1 queries multiplying DB round trips?
4. Do pool sizes and database max connections align with replica count?
5. Does the acquire timeout match the request deadline?
6. Can queries be cached/batched/optimized, or does database capacity need scaling?

## 17. Queues, Concurrency, and Asynchronous Jobs

A `POST /reports` API returns 202 in 50 ms, while workers process reports from a queue. Metrics only at the HTTP handler will miss the backlog.

Track at minimum:

| Metric | Meaning |
|---|---|
| Queue depth | How many jobs are waiting |
| Oldest message age | How long the oldest job has been waiting |
| Enqueue rate / dequeue rate | Arrival and consumption rates |
| Worker concurrency | How many jobs are actively processing |
| Processing duration | Time to run one job |
| Retry attempts / DLQ count | Failures and backlog needing handling |
| Job terminal success/failure | Business outcome |
| End-to-end completion latency | From accepted to completed/failed |
| Reconciliation lag | Delay in resolving uncertain states |
| Cancellation/timeout count | Cancelled or expired jobs |

**Low queue depth is not guaranteed good**: workers may have stopped accepting, metrics may have stopped updating, or jobs may be dropped before entering the queue. Cross-check enqueue/dequeue rates, lag, and outcomes.

### 17.1. Little's Law for Reasoning About In-Flight Work

For a stable system with consistent definitions:

\[
L=\lambda W
\]

Where:

- `L`: average number of jobs in the system.
- `\lambda`: average throughput of completed jobs over time.
- `W`: average time a job stays in the system.

For example, throughput of 100 requests/second with an average latency of 0.2 seconds corresponds to about 20 in-flight requests on average, **in a stable system**.

This relationship shows that if traffic rises and latency rises, in-flight work and queues generally grow as well. Do not use it to derive p99 or maximum capacity from a single snapshot while the system is overloaded, dropping requests, or unstable.

## 18. Network, Disk, and Infrastructure Limits

Besides CPU/DB:

- Inbound/outbound bytes, bandwidth, and network errors.
- Active TCP connections, connection establishment failures, TLS handshake errors.
- Proxy/gateway in-flight and rejected connections.
- Disk utilization, queue depth, I/O latency, fsync/flush delays.
- Storage capacity, inode/volume usage, write failures.
- Cache hit/miss ratio, eviction rate, and cache memory usage.
- Upstream API concurrency, quota/rate-limits, and open circuit counts.

For example, an API serving large files can be **network-bound** despite low CPU. A system writing events/outbox rows on every request can suffer **disk fsync latency** even when average DB query time looks fast.

Measure resources at the **right layer**: pod, node, service, database, broker, proxy; collapsing everything into "API resource usage" obscures root causes.

## 19. Designing Metric Labels: Rich Analysis Without Cardinality Explosion

Every combination of label values is a time series. If a metric has 100 routes × 5 methods × 6 status classes × 10 regions × 100,000 user IDs, the theoretical series count becomes enormous. Storage and query costs can break the observability system itself.

### 19.1. Generally Reasonable Labels

| Consider | Why |
|---|---|
| `service` | Distinguish services |
| `environment` | Prod/staging |
| `route` as template | Analyze operations |
| `method` | GET/POST/PATCH... |
| `status_class` or status code | Classify errors |
| `region`/`zone` | Isolate affected regions |
| `deployment_version` with bounded scope | Compare rollouts/canaries |
| Bounded `outcome` | Separate good/bad/unknown |
| Stable `dependency` service name | Evaluate upstreams |

### 19.2. Labels Generally Not to Use in Metrics

- `requestId`, `traceId`, `sessionId`.
- `userId`, email, phone number, or token.
- `orderId`, `paymentId`, idempotency key.
- Full URL containing dynamic paths or queries.
- Client IP, raw User-Agent, error messages.
- SQL queries containing input values.
- Request/response bodies or webhook signatures.

To investigate a specific request, put correlation IDs into **protected logs/traces** instead of metric labels. If analysis by major customers or tenants is needed, consider authorized aggregation, bounded cohorts, and privacy policies; do not blindly attach tenant IDs to every histogram.

### 19.3. Guarding Against Cardinality from Unmatched Routes

If the routing framework reports an "unmatched route," use a bounded label like `route="unmatched"` rather than the raw path. Bots scanning millions of distinct URLs must not create millions of new time series.

## 20. Logs, Metrics, and Distributed Traces Complement One Another

An operational situation:

> "`POST /v1/orders` 5xx jumped from 0.2% to 4%, p95 rose from 300 ms to 2 seconds, mostly after the new deploy."

Metrics show **magnitude and timing**, logs show **error messages/branches**, and traces show **which processing step or dependency is slow**.

```mermaid
flowchart TD
  A["Metrics: error rate/p95 rises"] --> B["Slice by route, region, version"]
  B --> C["Pick relevant trace, inspect critical path"]
  C --> D["Find logs by authorized traceId/requestId"]
  D --> E["Identify dependency/state/lock"]
  E --> F["Rollback/shed load/remediate"]
  F --> G["Verify SLI, backlog, side effects recover"]
```

### 20.1. Correlation ID and Trace Context

An API can return a safe request ID:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-ID: req_810_abc
Retry-After: 15

{
  "type": "https://api.example.test/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "UPSTREAM_UNAVAILABLE",
  "requestId": "req_810_abc"
}
```

Using `X-Request-ID` is an **API convention**, not a mandatory HTTP header. Internally, W3C/OTel trace context can be used and propagated downstream, while preserving trust boundaries and never using client-supplied IDs to grant permissions.

### 20.2. Trace Sampling Requires Policy

If only 1% of requests are sampled randomly, rare incidents may have no traces. Consider:

- Controlled head sampling to manage overhead.
- Tail sampling prioritizing error or high-latency traces if infrastructure supports it.
- Exemplars from histograms to specific traces when tools support it.
- Recording/sampling based on privacy and cost.
- Never treating sampled trace counts as system-wide request counts without calibration.

**Success/error rate SLIs should rely on fully representative counters**, not percentages taken from a few sampled traces that form a biased subset.

## 21. Security and Privacy of Observability Data

Metrics/logs/traces can inadvertently expose:

- URLs with tokens in query strings.
- Emails or user IDs in routes.
- Authorization bearer tokens.
- Request/response JSON containing financial data.
- Account/tenant names, IPs, cookies, and location data.
- Stack traces or internal hostnames useful to attackers.

Principles:

1. **Never put PII/secrets into metric labels.**
2. Redact/sanitize log fields before storage; by default do not log raw sensitive payloads.
3. Restrict viewing permissions for dashboards, traces, and logs by need-to-know groups.
4. Apply different retention and data minimization rules to aggregated metrics, detailed logs, and traces.
5. Encrypt in transit and at rest per organizational standards, and audit access.
6. Never treat trace IDs or request IDs as bearer tokens.
7. Prevent external callers from injecting headers to manipulate route/tenant metrics.
8. Verify whether exporting to third-party observability services complies with policy.
9. When cross-tenant correlation is needed, do not expose full cross-tenant traces to callers.
10. Test logs/traces on error paths too, since exception middleware easily dumps whole request bodies.

**Higher detail does not mean better observability** if the monitoring system is overloaded, unqueryable, or violates privacy.

## 22. Multi-Layer Dashboard Design

A useful operational dashboard can include:

### 22.1. Service Overview Layer

- Ingress/gateway and origin RPS compared to baseline.
- Availability/error SLI over 5 minutes, 1 hour, and the SLO window.
- p50/p95/p99 latency and fraction of requests under threshold.
- 429, 5xx, timeouts/resets by observation source.
- Total active in-flight work, queue backlog, and saturation.
- Deployment version, rollout time, and affected regions.

### 22.2. Operation Layer

- Routes with the highest error rates **by percentage and volume**.
- Latency by route/method, cache hit/miss.
- POST write success vs. pending vs. terminal failure.
- Conflict/precondition failure counts by rule/code.
- Upstream latency, DB wait, and queue time for that operation.
- Retry/idempotency replay rates.

### 22.3. Resource/Dependency Layer

- CPU, throttling, memory, GC, restarts/OOMs.
- DB connections/locks/query duration.
- Worker pool/queue lag/dead-letter queue.
- Network/disk/cache saturation.
- Dependency availability and quotas.

A dashboard with hundreds of charts that cannot connect symptoms to causes remains unhelpful. Provide navigation from **SLI anomaly → operation/region/version → dependency/trace/log**.

## 23. Alerting on User Symptoms and Severity

A good alert indicates:

- **Condition:** which SLI is violated, on which request set?
- **Duration:** evaluation window and persistence duration?
- **Scope:** service/route/region/cohort?
- **Impact:** how many users or critical operations?
- **Action:** runbook, owner, and investigation path?

Illustrative policy table:

| Alert | Suggested trigger | Goal |
|---|---|---|
| Severe availability drop | Error budget burn rate exceeds threshold over short and long windows | Detect user-impacting outages |
| Tail latency spike | Fraction of eligible requests exceeding SLO threshold increases | Catch p95/p99 regressions |
| Unexpected zero traffic | Ingress requests drop to 0 on an endpoint expected to have traffic | Detect routing/edge outages |
| Unexpected 429 spike | Throttling of legitimate clients jumps sharply | Distinguish abuse from capacity shortfall |
| DB pool saturation | Pending acquires and wait time climb persistently | Predict timeouts |
| Queue oldest age over limit | Queued jobs exceed acceptable wait time | Async completion SLO |
| DLQ growth | Workers fail to process events | Prevent lost business outcomes |
| OOM/restart spike | Processes crashing/looping | Protect reliability |
| Missing observability | Scrape/ingestion gaps, disappearing metrics | Avoid false-green dashboards |

### 23.1. Rate Alerts Require Sufficient Traffic

For example, 1 failed request out of 2 total requests in 5 minutes yields a 50% error rate, yet does not necessarily warrant paging on-call immediately. Combine:

- **Error rate** to see quality level.
- **Absolute error count** or minimum traffic to avoid noise.
- **Long/short windows** to reduce alerts from transient spikes.
- **Business criticality** to decide severity even at low traffic.
- **Synthetic probes** for low-traffic yet critical endpoints.

Do not set one fixed threshold for every operation.

### 23.2. Burn Rate Instead of Only "5xx > 1%"

With a 99.9% SLO, the allowed error ratio on eligible requests is 0.1%. **Burn rate** is defined as:

\[
\text{burn rate}
=\frac{\text{observed bad request ratio}}
       {\text{allowed bad request ratio}}.
\]

If in a given period the bad ratio is 1% over the same eligible population, the burn rate is `1% / 0.1% = 10`. That means error budget is being consumed 10 times faster than the sustainable rate if this level persists.

A practical alerting policy typically uses **multi-window, multi-burn-rate**: a short window catches incidents quickly, a long window confirms impact; a lower threshold over a longer window catches prolonged degradation. Specific values must tie to the SLO window, volume, on-call capacity, and false-alert tolerance.

## 24. Scenario Analysis: 5xx Rises and p99 Degrades After Deploy

Suppose 15 minutes after deploying a new server version:

| Indicator | Before deploy | After deploy |
|---|---:|---:|
| Origin RPS | 800 | 820 |
| 5xx ratio | 0.2% | 3.5% |
| p50 latency | 90 ms | 110 ms |
| p95 latency | 350 ms | 1.4 s |
| p99 latency | 900 ms | 5.2 s |
| CPU usage | 45% | 48% |
| DB pool active/max | 30/100 | 100/100 |
| p95 DB acquire wait | 20 ms | 1.9 s |

Concluding "CPU is only 48%, add replicas" may be wrong. A stronger signal is **the DB pool being full and connection wait time spiking**.

Investigation procedure:

1. Verify the numbers come from the same route/cohort/version, not a shift in traffic mix.
2. Check whether the gateway returned errors or resets before the origin.
3. Break down 5xx by operation, region, and deployment version.
4. Inspect slow request traces: which DB acquire/lock/query durations increased.
5. Inspect SQL changes, transaction scopes, or dependency pool configs in the deploy.
6. If appropriate, reduce rollout or safely roll back.
7. Monitor 5xx, p95/p99, DB wait, and queue backlog returning to baseline.
8. Check operations with UNKNOWN side effects; avoid retries multiplying transactions.
9. Write a post-incident analysis, updating capacity tests and relevant alerts.

**Metrics only suggest hypotheses.** Logs/traces, query plans, or runtime evidence are needed to conclude cause; do not infer solely from correlation.

## 25. Read APIs with Caching: Origin and Client Metrics Can Differ Greatly

A CDN caches 90% of catalog GET requests. Customers send 10,000 RPS to the edge; the origin receives only 1,000 RPS. Looking only at origin latency or origin success rate misses **cache miss/hit/edge response** failures.

Track:

- Edge request rate and status.
- Cache hits, misses, revalidations, and stale serves.
- Origin requests, origin 304 ratio, and origin latency.
- Body bytes/egress by response type.
- Errors caching the wrong variant or unauthorized data.
- Fraction of expired responses / responses failing freshness SLOs if applicable.
- Changes to `Vary`/ETag across deployments.

`304 Not Modified` is **revalidation success**, not an error just because it is in the 3xx range. Conversely, a cache hit serving private data without authorization is a **critical security failure** even with status 200 and very low latency.

## 26. Long-Running Jobs: Measure HTTP Acceptance and Business Completion Separately

Example of a report-generation API:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as HTTP API
  participant Q as Queue
  participant W as Worker
  C->>A: POST /reports
  A->>Q: Enqueue job_810
  A-->>C: 202 + Location
  W->>Q: Pick up job_810
  W->>W: Process report
  W-->>A: Record completed/failed
  C->>A: GET /jobs/job_810
  A-->>C: 200 + current status
```

Measure at least three groups:

1. **Acceptance SLI**: Are valid POSTs durably accepted with timely responses?
2. **Completion SLI**: Do jobs reach successful completion before the deadline? Denominator by **job/operation IDs**, not by polling count.
3. **Reconciliation/unknown SLI**: How many jobs are overdue with unknown outcomes, stuck, or needing intervention?

A worker failing after 202 must not turn into an HTTP 500 on an already-finished request; it must be observed via job state, outbox/webhook events, and separate metrics.

### 26.1. One Operation Can Receive Multiple Deliveries

Webhooks can be re-delivered. If `jobs_completed_total` increments every time a handler receives `job.completed`, dashboards will report more completions than actual jobs.

**Increment business terminal outcome counters only on finalized, idempotent business transitions/events**, not on duplicate delivery attempts. Separate metrics like `webhook_deliveries_total` and `webhook_duplicates_total` can observe retries.

## 27. Controlled Metric Naming and Instrumentation Design

A **self-defined** metric suite might include:

| Illustrative metric | Type | Unit/semantics |
|---|---|---|
| `api_http_requests_total` | Counter | HTTP requests/attempts completed at origin |
| `api_http_request_duration_seconds` | Histogram | Seconds, duration by route/method |
| `api_http_in_flight_requests` | Gauge | Requests currently processing at origin |
| `api_http_timeouts_total` | Counter | Timeouts detected at an explicitly named layer |
| `api_http_retries_total` | Counter | Number of retry attempts |
| `api_business_operations_total` | Counter | Terminal outcomes deduplicated by business key |
| `api_db_pool_in_use` | Gauge | Connections currently in use |
| `api_db_pool_pending_acquire` | Gauge | Requests waiting for a connection |
| `api_db_acquire_duration_seconds` | Histogram | Time waiting to acquire DB connection |
| `api_queue_oldest_age_seconds` | Gauge | Age of oldest waiting message |
| `api_jobs_completion_duration_seconds` | Histogram | Seconds from accepted to terminal outcome |
| `api_dependency_requests_total` | Counter | Outbound attempts by dependency/outcome |

These are **hypothetical illustrative names**, not mandatory OpenTelemetry/Prometheus metric names. When using a specific instrumentation library, follow the semantic conventions of the deployed library version to avoid double counting or mismatched units.

### 27.1. Recording Metrics at a Well-Defined Point

For request counters and duration histograms:

- Finalize when the request **terminates per instrumentation criteria**, including errors/cancellations where possible.
- Use a monotonic timer to measure duration, not the difference of two wall-clock timestamps if clocks can jump.
- Do not increment request counts in both middleware and controller and treat them as one request.
- Treat retry attempts and business operations as two distinct sets.
- Normalize route names via templates.
- If metric labels change across deploys, manage corresponding dashboard/alert migrations.

For metrics lost due to process crashes, recognize measurement limits: killed processes may **not finish recording origin observations**. Edge/client and restart metrics help fill that view.

## 28. Testing Observability Correctness

An instrumented API also needs **contract tests for metrics**, not just functional tests.

| Test case | Scenario | Expectation |
|---|---|---|
| 200 request | Successful GET | Counter increments by exactly 1 and duration is observed |
| 304 request | Conditional GET match | Increments 3xx/success policy branch, not recorded as error |
| 400 request | Malformed JSON | Separate 4xx, does not increment 5xx |
| 401/403 request | Missing permissions | Auth rejection counter, no token leak |
| 429 request | Rate limit | Reason label separates quota vs. overload if policy requires |
| 500 request | Exception | Server error metric increments, matching trace/log |
| Gateway timeout | Origin may not see it | Gateway/client timeout still counted |
| Client cancel | Disconnect | Explicit cancellation policy; do not fake as 200 |
| CDN request | Cache hit | Edge count rises; origin count may stay unchanged |
| HTTP retry | One user intent has two attempts | Request attempt count 2, business operation count 1 |
| ETag revalidation | GET → 304 | Correct method/route/status, body not sent |
| Report job 202 → completed | Async workflow | Separate acceptance and completion metrics |
| Duplicate webhook | Redelivery of same event | Delivery count increases; terminal outcome not doubled |
| DB pool saturation | Intentionally hold connections | Pending acquire/wait increases |
| High-cardinality URL | Many distinct order IDs | Only one route template label |
| Security | Payload contains PII/tokens | Metric labels and logs contain no secrets |
| Deploy version | Canary vs. stable | Version/region separated properly |
| Lost scrape | Stop metrics exporter | No-data/ingestion-gap alert if required |
| Low traffic | 0 eligible requests in window | SLI undefined, do not auto-report 100% |
| Histogram consistency | Multiple durations | Cumulative buckets, `+Inf`/count consistent |
| Histogram bucket threshold | Durations around 500 ms | SLI accurate at threshold |
| Alert | Burn rate exceeds threshold | Fires at right severity with runbook |
| Recovery | Shed load/rollback | Dashboard confirms errors/latency/backlog drop |
| Multi-instance | Pod restart/counter reset | Use rate/increase properly for counter type |
| Query sample bias | Varying trace sampling | SLI does not take raw sampled trace counts directly |

### 28.1. Choosing Tests Across Three Levels

**Unit/instrumentation tests:** verify metric emitters increment counters once, check names, units, route templates, monotonic duration measurement, and absence of high-cardinality labels.

**Integration/load tests:** generate a workload with known RPS, 4xx/5xx, timeouts, and latency distributions; compare aggregate metrics with attempt/operation counts and check for coordinated omission.

**End-to-end/production-like tests:** run through CDN/gateway, retries, and proxy timeouts; check client-visible failures, caching, auth, trace propagation, and dashboards.

Merely testing that a metrics endpoint scrapes successfully **does not prove the metrics are semantically accurate**.

## 29. Common Anti-Patterns

**"The 2xx rate is the business success rate."** 202 may only be acceptance; the job can still fail later.

**"Every 4xx is a system error."** 400/401/403 may be valid rejections; 429 may relate to quotas or overload.

**"Always exclude all 4xx from SLOs."** A new SDK rejected en masse with 422 still causes severe user impact; policies must follow user journeys.

**"Low 5xx proves all clients are healthy."** Client timeouts/resets may generate no origin 5xx.

**"0% error rate when there are no requests."** Zero traffic is missing data, not 100% success.

**"Low CPU means no bottleneck."** DB pools/queues/network/locks may be saturated.

**"System-wide p95 equals the mean of per-pod p95s."** Percentiles cannot be combined that way.

**"Mean latency is enough to prove performance."** A small group of users may suffer terrible p99.

**"Having a histogram means p99 is never wrong."** Sparse buckets, dropped failed requests, sampling, or flawed load tests still distort results.

**"Request count equals business operations."** Retries, polling, 304s, and webhook duplicates make one intent produce many requests.

**"1% trace sampling perfectly represents error rate."** Sampling can be biased; use appropriate counters for SLIs.

**"Adding user ID/order ID to metrics makes debugging easier."** Causes high cardinality, cost, and PII exposure risks.

**"A 200 health endpoint can mask payment failures."** Health checks do not replace business SLIs.

**"A green dashboard means the incident is over."** Backlogs, unknown outcomes, and unreconciled customers may still exist.

**"`Retry-After` handles every timeout."** Operations with side effects need idempotency and status lookups.

**"Just add replicas when latency is high."** Can push extra load onto an already saturated database pool.

## 30. Case Exercise: Green Dashboard While Customers Report Errors

An API service reports:

- 99.95% of requests return `2xx` over 15 minutes.
- p95 HTTP handler latency = 120 ms.
- Origin CPU = 30%.
- Customers report that generating reports takes hours and often no file appears.

Additional data:

```text
POST /v1/reports:
  202 Accepted: 99.9%
  HTTP p95:      70 ms

Queue:
  oldest_message_age: 2 h
  enqueue_rate:       120 jobs/min
  completion_rate:    70 jobs/min

Jobs:
  terminal_success_ratio: 82% (among terminal jobs)
  operations_pending_over_deadline: rising
```

**Questions:**

1. Why do the HTTP success rate and handler latency look good?
2. Which two SLIs are missing from the main dashboard?
3. Why is looking only at `terminal_success_ratio` on terminal jobs insufficient?
4. Which resources/saturation signals should be investigated?
5. When a worker fails, should the client automatically recreate the report using a new idempotency key?

**Suggested Answers:**

1. HTTP only measures the 202 intake step, not the report-generation result.
2. Job **end-to-end completion within deadline** and queue/job age/overdue rate (or equivalent SLIs), alongside tracking unresolved outcomes.
3. Pending/overdue jobs are excluded from the "terminal" denominator; an 82% ratio can mask a massive backlog.
4. Worker concurrency, DB connections, queue lag, retries/DLQ, dependency latency, and throttling.
5. Do not resend as a new intent without knowing the prior status; use the operation ID/status endpoint and idempotency/reconciliation.

This exercise shows that **request-response quality and business operation quality are two separate layers**. A good system needs to measure both.

## 31. API Measurement Implementation Checklist

- [ ] Defined request attempts, client requests, and business operations as distinct counted entities.
- [ ] Traffic rates broken down by service, route template, method, region, and ingress/origin source.
- [ ] Clear good/bad/eligible classification per SLI, not just "2xx good."
- [ ] 4xx split across validation, authentication, authorization, conflict, and throttling.
- [ ] 429 separated between quota policy and overload where needed.
- [ ] Timeouts/resets/cancellations measured at appropriate layers, even without an origin HTTP status.
- [ ] Separate metrics for business success, terminal failures, and overdue unknown/pending operations.
- [ ] SLOs have defined populations, conditions, windows, and error budgets.
- [ ] Zero traffic is not treated as 100% availability.
- [ ] Latency measured with clear units and boundaries; p50/p95/p99 or threshold SLIs in place.
- [ ] Histograms have buckets matching thresholds; percentiles are not averaged across instances.
- [ ] Failed, timed-out, and retried requests accounted for in the right population; latency not beautified by dropping samples.
- [ ] Visibility into gateway latency, origin latency, and business completion latency when needed.
- [ ] Resources include CPU/throttling, memory/GC, DB pool/locks, network/disk, queues, and dependencies.
- [ ] Saturation metrics such as pending acquires, queue age, and in-flight count included, not just utilization.
- [ ] Metric labels use route templates with bounded cardinality; no PII/dynamic IDs attached.
- [ ] Traces/logs linked via correlation IDs under security and retention policies.
- [ ] Sampling policy understood; SLIs not taken directly from biased trace subsets.
- [ ] Dashboards separate operations/cohorts, including critical low-volume operations.
- [ ] Alerts based on user impact, error budget/burn rate, or saturation conditions with runbooks.
- [ ] Monitoring for metric ingestion gaps, no-data, and measurement errors.
- [ ] CI/load tests verify counts, histograms, labels, and retry/dedup behavior.
- [ ] End-to-end tests traverse gateway/cache/queue to uncover measurement blind spots.
- [ ] Post-incident, verify not only that 5xx fell, but also backlogs and business outcomes.
- [ ] All metric name/label/unit changes managed alongside dashboard/alert migrations.

**Conclusion:** Proper API observability means measuring **what clients and the business actually receive**, rather than just counting 200 responses or watching CPU. Success/error rates require well-defined measurement sets; latency requires looking at **distribution tails and end-to-end paths**; resources must be observed through **utilization, saturation, and errors**. When metrics connect with logs, traces, SLIs/SLOs, and operational actions, measurements become a tool for ensuring reliability, performance, and integration contract quality.

### References

- **Google SRE Book — Monitoring Distributed Systems**: four golden signals, system monitoring, and alert design. https://sre.google/sre-book/monitoring-distributed-systems/
- **Google SRE Workbook — Alerting on SLOs**: error budgets, burn rates, and window-based alerting strategies. https://sre.google/workbook/alerting-on-slos/
- **OpenTelemetry — Concepts/Signals**: metrics, logs, traces, and observability instrumentation. https://opentelemetry.io/docs/concepts/signals/
- **OpenTelemetry — Semantic Conventions**: reference naming conventions for protocol and service telemetry. https://opentelemetry.io/docs/specs/semconv/
- **Prometheus — Histograms and Summaries**: histograms, quantiles, aggregation, and bucket selection. https://prometheus.io/docs/practices/histograms/
- **Prometheus — Query functions**: `rate`, `histogram_quantile`, and counter functions. https://prometheus.io/docs/prometheus/latest/querying/functions/
- **RFC 9110 — HTTP Semantics**: status codes, methods, caching validators, and semantics of 202/304/4xx/5xx. https://www.rfc-editor.org/rfc/rfc9110
- **W3C Trace Context**: context propagation across components in distributed tracing. https://www.w3.org/TR/trace-context/
- **OWASP Logging Cheat Sheet**: protecting sensitive data and building secure application logging. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
