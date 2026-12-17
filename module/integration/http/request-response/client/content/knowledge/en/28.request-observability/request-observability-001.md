# Measuring Request Count, Error Rate, and p50, p95, p99 Latency by Target System

An OrderService application calls three external systems: **Inventory** to retrieve stock, **Pricing** to calculate prices, and **Payment** to collect charges. An aggregated dashboard shows outbound requests with p95 = 150 ms and an error rate of 1%. However, when split by target system, **Inventory** has p95 = 70 ms, **Pricing** has p95 = 400 ms, while **Payment** has p99 = 5 seconds and many timeouts. The initial combined numbers obscured which downstream actually caused checkout latency.

Another issue: One logical call to Pricing is retried three times (503, 503, 200). HTTP metrics record **3 attempts and 2 failures**, but the application receives **one final successful result**. Without distinguishing between an attempt and a logical operation, the dashboard might report a 66.7% error rate while the actual operation failure rate is 0% in that example.

This lesson belongs to the **Request Observability** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module: designing a reliable HTTP client for service integration, from URIs, headers, HTTP methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing. The practical examples use **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient**, **Micrometer/Observation**, **Prometheus**, and **Grafana**.

**Learning goal:** Know how to define the **denominator** before calculating error rate, the **time boundary** before measuring latency, and the **target system dimension** before grouping data. Measure request count, request rate, HTTP/transport/business failures, p50/p95/p99, and retry count, while avoiding leaking credentials or creating an unbounded number of time series due to high-cardinality labels.

## 1. Three Core Signals of Outbound HTTP

A client integration dashboard usually starts with the **RED** model: **Rate**, **Errors**, **Duration**.

| Signal | Question | Quantity |
|---|---|---|
| Request count | How many outbound HTTP exchanges have been recorded? | Counter/timer count |
| Request rate | How many outbound exchanges occur per second? | req/s |
| Error rate | Out of the exchanges/operations, how many failed by definition? | % or errors/s |
| Latency p50 | Half of the measurements take no longer than what threshold? | ms or s |
| Latency p95 | 95% of the measurements take no longer than what threshold? | ms or s |
| Latency p99 | 99% of the measurements take no longer than what threshold? | ms or s |

**The three metrics do not replace each other.** A good p50 with a bad p99 signals a long tail. A low error rate with a sudden spike in request volume can exhaust the connection pool. A high request count does not necessarily mean many users; it may be due to retries or pagination.

### 1.1. What Does “By Target System” Mean?

An HTTP client may send requests to:

```text
orders-app
  ├── inventory.partner.example → /v1/stock/{sku}
  ├── pricing.partner.example   → /v1/quotes
  └── payment.partner.example   → /v1/charges
```

Each endpoint has different SLOs, quotas, retries, credential scopes, and failure modes. Therefore, metrics should include a stable **logical downstream** such as `inventory`, `pricing`, `payment` — rather than only aggregating `http.client.requests` across all hosts.

An allowlisted operation can be added: `get-stock`, `create-quote`, `charge-payment`. Actual hostnames from HTTP observations are still useful, but you need to account for DNS aliases, load balancers, multiple hosts for the same logical service, and host changes during rollouts.

### 1.2. Do Not Confuse Client Metrics with Server Metrics

- **Server-side inbound:** a request arriving at OrderService, e.g., `GET /checkout`.
- **Client-side outbound:** OrderService calling Pricing, Inventory, or Payment.
- One inbound request can trigger multiple outbound attempts; the total request counts on the two sides **are not equal**.
- Server metrics measure from OrderService's perspective receiving requests; client metrics measure from OrderService's perspective calling dependencies.
- Downstreams have their own server metrics; comparing both sides requires the same time window, correlation, and semantics—do not expect counts to match strictly.

### 1.3. Measurement Flow Diagram

```mermaid
flowchart TD
    U["Checkout inbound request"] --> A["OrderService logical operation"]
    A --> I["Inventory HTTP attempt"]
    A --> P["Pricing logical call"]
    P --> P1["Attempt 1 → HTTP 503"]
    P --> P2["Attempt 2 → HTTP 503"]
    P --> P3["Attempt 3 → HTTP 200"]
    A --> M["Payment HTTP attempt"]
    I --> H["http.client.requests observations"]
    P1 --> H
    P2 --> H
    P3 --> H
    M --> H
    P --> L["integration outbound logical metric"]
    H --> O["Meters by downstream/status/operation"]
    L --> O
    O --> D["Rates + error ratios + p50/p95/p99"]
```

In the diagram, **HTTP attempts** and the **logical call** are measured at different layers. You must establish clear measurement boundaries before attaching labels.

## 2. Two Units of Measurement to Separate: HTTP Attempt and Logical Operation

| Unit | What does it count? | Used to evaluate |
|---|---|---|
| HTTP attempt | One actual pass through the HTTP client exchange/instrumentation boundary | Load on downstream, HTTP errors, retry amplification, connection pool |
| Logical outbound operation | One business request asking an adapter to complete a task, which may include multiple attempts | Final success rate, dependency SLO from the application perspective, business deadline |
| Inbound business operation | One user request or application job | Customer-visible availability/latency |
| Transport-level attempt | May include connect/DNS/proxy retries before an exchange completes | When detailed network stack analysis is needed |

### 2.1. Retry Amplification Example

```text
Pricing.quote() logical call #A
  attempt 1: HTTP 503, 120 ms
  retry backoff: 100 ms
  attempt 2: HTTP 503, 170 ms
  retry backoff: 200 ms
  attempt 3: HTTP 200, 90 ms
  decode + validation: 20 ms
  final outcome: SUCCESS
```

Assuming other overhead is not included:

- **Logical operations:** 1.
- **HTTP attempts:** 3.
- **HTTP failure attempts:** 2.
- **HTTP attempt failure rate in the sequence:** `2/3 = 66.7%`.
- **Logical failure rate in the sequence:** `0/1 = 0%`.
- **Total logical duration:** approximately `120+100+170+200+90+20=700 ms`.
- **Latency per attempt:** 120 ms, 170 ms, 90 ms, excluding backoff between attempts.

Do not conclude “Pricing is 100% available” from **a single sample**; the example only shows how to choose the denominator. If the system measures HTTP attempts at a lower layer and retries occur **inside the transport** without creating a new observation per attempt, the numbers may differ — you should test with a mock server and check whether the interceptor/Observation sits outside or inside the retry decorator.

### 2.2. Operation Outcome Can Differ from Final HTTP Status

For example, an HTTP 200 contains a business envelope `{"code":"PAYMENT_REJECTED"}`. The HTTP attempt ended in 2xx, yet the business operation failed according to Payment's rules. Conversely, an HTTP 404 from Inventory may represent “SKU does not exist” — sometimes a **normal domain result**, not a dependency outage.

**Do not use a single error rate for all purposes.** Name `http_attempt_failure_ratio`, `logical_failure_ratio`, and `business_rejection_ratio` clearly. Each ratio has a different numerator and denominator.

## 3. Request Count and Request Rate: Counter vs. Gauge

A **monotonic counter** increases with the number of completed events, such as `http_client_requests_seconds_count` exported by a Timer to Prometheus, and usually resets when the process restarts. To measure the rate within a time window, use `rate()` or `increase()` appropriately.

### 3.1. Formula

Let \(N(t)\) be the total count since process startup:

\[
\text{request rate}_{[t_1,t_2]}
\approx \frac{\Delta N}{t_2-t_1}
\]

In Prometheus, `rate(counter[5m])` handles counter resets and estimates the rate over a 5-minute window; do not manually subtract two scrape samples while ignoring process restarts.

For example, if a downstream receives 12,000 attempts in 10 minutes:

\[
\bar{r}=\frac{12{,}000}{10\times60}=20\ \text{requests/second}
\]

The 20 req/s figure is an average; it does not show whether there was a burst up to 500 req/s during the first few seconds.

### 3.2. Counters Do Not Measure In-Flight Requests

| Meter | Use case |
|---|---|
| Counter/Timer count | How many operations/attempts have completed |
| Gauge | How many requests are in-flight at scrape time |
| LongTaskTimer | How many long operations are currently running and total active time |
| Histogram buckets | Distribution of durations to calculate quantiles/SLO thresholds |
| Timer totalTime | Total recorded duration, used with count to compute average |
| Pool lease/pending Gauge | Number of connections leased/waiting to be acquired from the pool |

**Do not calculate request rate using a Gauge.** A Gauge can go up and down, whereas a Counter of completed calls only increases. To understand saturation, track `inflight`, pool acquisition wait, and queue depth as well.

### 3.3. Started Requests vs. Completed Requests

Counters recorded at **finish** time may miss hanging operations until they complete. If the goal is to track actual traffic entering the client, you can have two metrics:

- `outbound.started` incremented right before the exchange.
- `outbound.completed` incremented when the exchange ends with success/failure/cancel.

The cumulative difference started − completed approximates in-flight count, but it is not a perfect substitute for a Gauge: restarts, timeouts/cancellations, asynchronous contexts, and missing `finally` blocks all affect it. Use a dedicated in-flight Gauge/LongTaskTimer when needed.

### 3.4. Counting Responses Is Not the Same as Counting Calls

An HTTP 429 response with no business data still counts as one HTTP attempt. A DNS failure with no HTTP status also counts as one attempt executed across the client instrumentation boundary. An operation rejected by a circuit breaker **before sending a request** is not counted as an HTTP attempt, but should be counted as a rejected logical operation.

If metrics only increment after JSON parsing succeeds, they **miss decode errors, HTTP 5xx, and transport exceptions**, causing an artificially low error rate.

## 4. Define Error Rate Before Calculating

A useful “error rate” needs a **clear mathematical definition**:

\[
\text{error rate}=\frac{\text{errors in window}}{\text{eligible requests in the same window}}\times 100\%
\]

**Numerator and denominator must be at the same measurement level**, for the same downstream, the same operation, the same time window, and the same event type. Do not divide the number of failed logical operations by the number of HTTP attempts.

### 4.1. There Are at Least Four Error Categories

| Category | Examples | Has HTTP status? | How to view |
|---|---|---|---|
| HTTP 5xx | 500/502/503/504 | Yes | Usually upstream/gateway failure |
| HTTP 4xx | 400/401/403/404/409/422/429 | Yes | Often caller/business error; 429 is rate limit; policy depends on API |
| Network/transport | DNS, connect timeout, reset, TLS handshake | **Not necessarily** | HTTP attempt failed before response |
| Business/contract | HTTP 200 but code=FAILED or invalid JSON schema | Possibly 200 | Integration/domain failure, does not automatically become HTTP 5xx |
| Cancellation | Caller cancels, deadline expires, WebClient cancel | Possibly not | Must set separate policy: user cancel vs. timeout |
| Circuit breaker/bulkhead reject | Rejected before HTTP network | Usually not | Logical failed/rejected, not an HTTP attempt |
| Decode/response-body error | Malformed, truncated, oversized body | Possibly status 200 | Depends on measurement boundary |

### 4.2. “5xx Error Ratio” Does Not Equal “Dependency Failure Ratio”

Narrow definition:

\[
E_{5xx}=
\frac{\#(\text{HTTP 5xx responses})}
{\#(\text{all outbound HTTP attempts})}
\]

It **does not capture** DNS/SSL/socket timeouts or connection resets. An API suffering a total DNS outage will have 0 HTTP 5xx responses yet a 100% outage.

A broader technical definition can be used:

\[
E_{\text{technical}}=
\frac{\#(5xx\ \text{or selected}\ 429\ \text{or transport failures})}
{\#(\text{eligible HTTP attempts})}
\]

The set of selected HTTP statuses must be **documented**. Do not default to counting all 4xx as dependency errors; a 400 from an invalid request is usually an application bug or caller error. 429 can be an important capacity/quota signal and needs its own dashboard even when included in the technical numerator.

### 4.3. Separate Business Failure Ratio from Technical Failure Ratio

A Payment API may return 200 for a processed request with `paymentStatus=DECLINED`. This is a normal business outcome for a card decline, even though the transaction did not succeed; it is not “Payment service unavailable”. There should be a separate `payment.declined` metric.

If Pricing returns `code=TOKEN_EXPIRED` inside a 200, that is an integration auth/session failure. It can be included in the logical failure ratio, but it does not automatically become HTTP status 401 in logs/metrics.

### 4.4. Ratio Calculation Example with a Clear Denominator

Suppose in 5 minutes, Inventory receives **10,000 HTTP attempts**:

| Outcome | Number of attempts |
|---|---:|
| 2xx | 9,600 |
| 4xx other than 429 | 200 |
| 429 | 50 |
| 5xx | 120 |
| Transport failure before HTTP response | 30 |
| **Total** | **10,000** |

From this:

- HTTP 5xx ratio: `120/10000 = 1.20%`.
- Transport failure ratio: `30/10000 = 0.30%`.
- Throttling (429): `50/10000 = 0.50%`.
- Technical failure under policy "5xx + transport + 429": `(120+30+50)/10000 = 2.00%`.
- If all 4xx are treated as errors, the numerator increases by 200; **that is a different metric**, and must not be called by the same name without explanation.

For an inventory GET, 404 may be interpreted as “SKU not found”, yet for queries with valid SKUs that must exist in the catalog, a rising 404 frequency is still worth monitoring. **Classification preserves both the HTTP status and the operation semantics.**

### 4.5. Avoid Choosing the Wrong Denominator When Retrying

If 100 logical Pricing calls each allow up to 3 attempts, totaling 150 HTTP attempts, of which 20 attempts are 503s but only 5 logical calls fail finally:

- Attempt error ratio: `20/150 ≈ 13.33%`.
- Logical failure ratio: `5/100 = 5.00%`.

Use both ratios on the same dashboard to distinguish network/downstream quality from the probability that a customer or application experiences a final failure.

## 5. Latency: Measured from Where to Where?

A “200 ms latency” must specify its boundaries. There are multiple stages:

```mermaid
flowchart LR
    A["Begin logical call"] --> B["Pool acquire/queue"]
    B --> C["DNS + TCP connect"]
    C --> D["Proxy/TLS handshake"]
    D --> E["Write request"]
    E --> F["Wait for response headers"]
    F --> G["Read body"]
    G --> H["Decode + validate"]
    H --> I["Business result"]
    F -.-> R["Retry backoff if failed"]
    R -.-> B
```

### 5.1. Common Types of Duration

| Duration | Time span | Includes retry/backoff? |
|---|---|---|
| Connect time | Connect start → socket established | No, per connection attempt |
| Pool acquire wait | Waiting for lease/stream capacity | Depends on HTTP library |
| TLS handshake | Negotiation/cert verification | No, per handshake |
| Time to first byte (TTFB) | Request sent → first response byte | Does not mean full response |
| HTTP client exchange duration | Observation boundary around request/response exchange | **Depends** on framework/BodyHandler/lifecycle |
| Body download duration | Headers/body start → full body consumed | Depends on streaming/aggregation |
| Decode/validate duration | Bytes → DTO + business invariant | May sit outside HTTP observation |
| Logical operation duration | Adapter call → final result/error | Usually includes all attempts, backoffs, decode/fallback |
| User-facing request latency | Inbound → HTTP response to user | Adds database, CPU, application orchestration |

Do not assume the `http.client.requests` metric of every client or mode measures **the full streamed body**; verify the observation stop point using tests with a slow body. With WebClient returning `Flux<DataBuffer>` or JDK `BodyHandlers.ofInputStream()`, response headers can arrive before the body finishes being consumed. An operation-level timer should be added if the goal is measuring time **until data processing is complete**.

### 5.2. Monotonic Clock for Duration

Measure elapsed time with `System.nanoTime()` or a Micrometer Timer; do not use `System.currentTimeMillis()` except for log timestamps. Wall-clock time can jump due to NTP or time adjustments, causing negative or inaccurate durations.

```java
long startedAt = System.nanoTime();
try {
    return doWork();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    // Record nonnegative duration with a Timer.
}
```

Do not log `elapsedNanos` as milliseconds without converting units; Prometheus Timers normally export durations in **seconds**, even though Java measures in nanoseconds.

### 5.3. Should Failure Latency Be Included?

If you only record successful requests, p95 looks very fast whenever all slow requests time out. Usually you should:

- Measure the duration of **all completed HTTP attempts**, including HTTP 5xx, network errors, and cancellations.
- Separate success/error using low-cardinality labels for analysis.
- Measure operation latency up to the **final outcome**, even when retries fail.
- If there is a 2 s timeout cap, the histogram may cluster many failures near 2 s; document that the tail is truncated by the deadline.

Requests cancelled before starting network I/O should not appear in the HTTP attempt Timer, but should appear in the logical timer.

## 6. p50, p95, p99: Percentiles Are Not Averages

Given a list of \(N\) latencies sorted in ascending order:

\[
d_{(1)}\le d_{(2)}\le\cdots\le d_{(N)}
\]

Using the simple **nearest rank** method, the position of the p-quantile is:

\[
k=\lceil pN\rceil,\qquad q_p=d_{(k)}
\]

Different libraries and systems may use **interpolation or histogram estimation**, so results can differ from nearest-rank on the same data.

### 6.1. 20-Request Example

Suppose the latencies in ms of 20 requests are:

- 18 requests: 80 ms.
- 19th request: 400 ms.
- 20th request: 3,000 ms.

Already sorted in ascending order. We have:

| Metric | Calculation | Result |
|---|---|---:|
| p50 | ceil(0.50 × 20) = rank 10 | 80 ms |
| p95 | ceil(0.95 × 20) = rank 19 | 400 ms |
| p99 | ceil(0.99 × 20) = rank 20 | 3,000 ms |
| Average | (18×80 + 400 + 3,000)/20 | 242 ms |
| Maximum | Rank 20 | 3,000 ms |

Although **p50 is only 80 ms**, the slowest 5% of requests are very slow. Relying solely on the 242 ms average or p50 misses the situation where users experience 3 s delays.

### 6.2. Practical Meaning

- **p50**: median experience; insensitive to outliers.
- **p95**: latency tail of roughly the slowest 5% of requests; suitable for many SLOs.
- **p99**: slowest 1% of requests; helps reveal tails caused by pool saturation, GC, TLS/connect, or retries.
- **Average**: useful for total time/capacity, but can be heavily skewed by outliers.
- **Max**: sensitive to a few anomalous samples; not representative of total volume.

**p95 = 400 ms does not mean 95% of requests took exactly 400 ms**; it means the time threshold at or below which approximately 95% of requests fall under the definition or estimator used.

### 6.3. p99 Requires Sufficient Sample Size and Window

If a downstream only has **10 requests in 5 minutes**, a 5-minute p99 may nearly reflect the maximum of a single sample, fluctuating wildly between scrapes. At 100 requests, the top 1% corresponds to very few observations; inferring root cause from p99 alone is unreliable.

When displaying p95/p99, place alongside it:

- Sample count and request rate for the same window.
- Error rate, timeout counts, retry counts.
- Histogram bucket density/coverage.
- Error bars/uncertainty or a “low traffic” warning where appropriate.
- Matching aggregation windows (e.g., 5 minutes for rapid status, 30 minutes/1 hour for trends).

Do not treat `p99(5m)` of a service receiving 2 req/min as having the same statistical confidence as a service receiving 20,000 req/min.

### 6.4. Percentiles Cannot Be Added or Averaged Like Counts

Suppose:

- Inventory has 10,000 attempts with p95 = 70 ms.
- Payment has 100 attempts with p95 = 2,000 ms.

You cannot compute the overall p95 as `(70+2000)/2`, nor can you add two p95 values. The percentile of a combined dataset must be **recomputed from raw observations or summed histogram buckets**, not from pre-computed per-system percentiles.

A “system-wide p95” chart can hide slow Payment calls beneath high Inventory traffic. By default, display **p50/p95/p99 per downstream**, using an overall dashboard only as a supplementary view.

## 7. Histograms and Summaries: How to Compute Aggregatable Percentiles

A Micrometer Timer can record:

- Count and total duration.
- Histogram buckets suitable for Prometheus.
- Client-side percentile estimates per meter ID.

Two different ways of computing quantiles:

| Approach | Pros | Cons |
|---|---|---|
| Client-side percentiles, e.g., `publishPercentiles(0.5,0.95,0.99)` | Convenient when backend does not support histogram quantiles | **Not aggregatable** across hosts/instances/tags |
| Percentile histogram, e.g., `publishPercentileHistogram()` | Sum buckets across instances/destinations then use `histogram_quantile` | Estimate depends on buckets, time-series cost |
| SLO boundary buckets | Counts calls below critical latency thresholds | Resolution outside SLO thresholds may be coarse |
| Raw events/traces | Detailed analysis per sampled request | High data volume, sampling bias, does not replace full RED metrics |

### 7.1. Classic Histograms in Prometheus

When exported as a Prometheus classic histogram, a timer `http.client.requests` typically has series (with normalized names):

```text
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.1",...}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.5",...}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="+Inf",...}
http_client_requests_seconds_count{client_name="pricing.partner.example",...}
http_client_requests_seconds_sum{client_name="pricing.partner.example",...}
```

- `le` is the **upper bound in seconds**, inclusive; buckets are **cumulative**.
- `_count` is the number of completed measurements.
- `_sum` is the total duration in seconds.
- `histogram_quantile(0.95, ...)` estimates p95 from cumulative bucket counts.
- Final metric/tag names depend on the Prometheus registry, Micrometer version, and conventions. **Inspect the actual scrape endpoint** before copying queries.

### 7.2. You Must Preserve the `le` Label When Summing Classic Buckets

PromQL example:

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Dropping `le` when grouping loses the bucket boundaries needed to compute quantiles. Summing by `client_name` aggregates across multiple instances of the **same downstream**. If using native histograms, the metric structure and query syntax differ; this lesson illustrates **classic histograms** commonly used by Micrometer/Prometheus.

### 7.3. Histogram Quantiles Are Estimates

Buckets limit precision; the p95 value is interpolated from observation counts in each bucket rather than re-reading exact sorted samples. If buckets are too sparse around a 300 ms SLO, the quantile may not be accurate enough for threshold alerting. Choose `serviceLevelObjectives(Duration.ofMillis(...))` and min/max expected durations appropriate to your needs.

Micrometer can emit many buckets per tag combination; **enabling histograms for every meter and dynamic URI** can trigger a time-series explosion. Select critical metrics, bound cardinality, and monitor memory/network cost.

## 8. Designing Metric Labels by Target System Without Cardinality Explosion

Metric names and **low-cardinality labels** should be sufficient to separate meaningful dimensions without creating a new series for every request.

### 8.1. Recommended Label Set

| Label | Example | Should you use it? | Reason |
|---|---|---|---|
| `downstream` | inventory, pricing, payment | **Yes** | Stable logical destination |
| `operation` | get-stock, quote, charge | Yes if allowlisted | Separates API semantics/SLO |
| `method` | GET, POST | Yes | HTTP semantics |
| `status` | 200, 429, 503, IO_ERROR | Yes, bounded | HTTP/transport classification |
| `outcome` | SUCCESS, SERVER_ERROR | Yes, bounded | Technical grouping |
| `result` | success, timeout, contract_error | Yes if taxonomy is fixed | Operation result |
| `error_kind` | io, http_5xx, rejected, none | Yes if bounded | Failure category |
| `attempt_kind` | initial, retry | Yes if needed | Retry analysis |
| `service.instance.id` | deployment instance | Yes in resource metadata | Roll-up across replicas |
| `region/zone` | ap-southeast-1 | Yes if finite set | Separates network path |
| `client.name` | pricing.partner.example | Yes if host scope is bounded | Spring default HTTP client convention |
| `uri` | /v1/orders/{id} | Yes if URI template | Does not contain dynamic path values |

### 8.2. Avoid High-Cardinality Labels

**Do not use** the following values as metric labels:

- Raw URL or query string: `/v1/orders?cursor=eyJ...`.
- `orderId`, `sku` with millions of values, user ID, tenant ID in systems with many tenants.
- Tracing span ID, request ID, correlation ID.
- Access tokens, API keys, Cookie/Set-Cookie, session ID, cursor.
- Detailed error messages, exception messages containing dynamic data.
- Arbitrary HTTP header values or full body snippets.
- Full exception stack traces or serialized objects.

The number of label combinations generates time series. If you have 10 downstreams × 20 operations × 6 outcomes × 10 status classes/buckets × 70 histogram boundaries, the theoretical bucket count reaches **840,000 series** even before multiplying by replicas — even though not every combination occurs in practice. Therefore, only add purposeful labels, pre-normalize `status` or operation if needed, and keep measurement counts reasonable without trading away operability.

### 8.3. Actual Hostname Differs from Logical Service

Spring HTTP client observation populates the `client.name` label from the **request URI host**. However, the same logical upstream may go through:

```text
inventory-a.partner.example
inventory-b.partner.example
inventory-int.partner.example
```

If you want a dashboard grouped by "inventory" instead of 3 hosts, you need explicit mapping:

- Adapter-level logical operation metric using the `downstream=inventory` tag.
- Or a custom `ClientRequestObservationConvention` adding low-cardinality labels from trusted configuration/request context.
- Or dashboard mapping from **a fixed, verifiable set of hosts**, not arbitrary regex on untrusted URLs.
- Or service discovery/OTel resource metadata managed by the system.

**Do not infer logical upstream from unvalidated user-input URLs.** Request-generated dynamic hostnames can make `client.name` high cardinality; this also signals a need for SSRF checks.

### 8.4. URI Template vs. Raw URI

Use `uri="/v1/orders/{id}"` instead of `uri="/v1/orders/938417"`. When building `RestClient/WebClient` calls with template expansion, the framework can usually preserve the template; however, if you pass a pre-built absolute `URI`, some observation implementations may fall back to `uri="none"` when no template is present, or custom logic might expose the raw path. Inspect actual exported tags.

Do not “fix” `uri=none` by stuffing the full URL into metrics. You can add `operation=get-order` (allowlisted) on the logical metric instead.

### 8.5. High-Cardinality Trace Attributes Differ from Metric Dimensions

A sanitized URL can live in a span attribute to debug a specific request, but that is **not** a reason to put it directly into metric labels. Trace attributes can still contain secrets and must be redacted, sampled, and retained according to policy. “High cardinality in traces” does not mean “collecting PII is allowed”.

## 9. Metric Model Suite: From HTTP Attempt to Logical Operation

A pragmatic design consists of two metric layers:

| Internal / Micrometer Metric | Scope | When recorded? |
|---|---|---|
| `http.client.requests` | Spring-instrumented HTTP exchange | Framework observation when the exchange ends |
| `integration.outbound.operation.duration` | Adapter logical call, retries, and validation | When the operation returns a final result or failure |
| `integration.outbound.attempt.duration` | Manually instrumented HTTP attempt (if auto HTTP metrics are absent) | Each exchange through a custom JDK wrapper |
| `integration.outbound.retry.attempts` | Number of **additional** retries | Before or after a retry attempt by definition |
| `integration.outbound.rejected` | Circuit breaker/bulkhead rejection before network | Upon rejection |
| `integration.outbound.inflight` | Currently running operations | Gauge incremented/decremented properly |
| `integration.outbound.deadline.exceeded` | Overall deadline hit | When the deadline terminates the operation |
| `integration.outbound.response.bytes` | Bytes read (if needed) | When body is consumed/closed |
| `integration.outbound.pool.pending` | Resource saturation | From pool-specific instrumentation |

**You do not have to create all of these.** First check what Spring Boot/Micrometer/connectors already export automatically. If `http.client.requests` already provides both Timer count and duration, do not register a second Counter with the same name for the same HTTP exchanges. The logical metric should have a **different name** and different semantics.

### 9.1. Naming and Source of Truth

Each metric must document:

- **Name, unit:** seconds, bytes, calls.
- **Measurement boundary:** from where to where; does it include retries/body decode?
- **Event type:** HTTP attempt, logical call, retry/rejection.
- **Result taxonomy:** HTTP 5xx, IO_ERROR, business decline, cancellation.
- **Tag allowlist:** downstream, operation, status/outcome.
- **Who instruments:** Spring Observation, custom JDK wrapper, or adapter.
- **Which code path:** RestClient/WebClient/JDK, proxy, fallback.
- **Whether sampling applies:** metrics aim to record all traffic; traces may be sampled.

If two teams use the same name with different scopes, aggregating metrics will produce numbers worse than having no dashboard at all.

### 9.2. A Timer Already Includes Count and Total Time

With a Micrometer Timer, Prometheus typically exports:

```text
integration_outbound_operation_duration_seconds_count
integration_outbound_operation_duration_seconds_sum
integration_outbound_operation_duration_seconds_bucket
```

The Timer count can already provide the logical operation count. You do not need an extra `operation.count` Counter for the same events unless specifically required and checked for double-counting/correlation. Histogram buckets are only emitted when explicitly configured.

## 10. Spring Boot 3.3: Built-in HTTP Client Instrumentation

According to the **Spring Boot 3.3 Actuator** documentation, Spring Boot instruments `RestTemplate`, `RestClient`, and `WebClient` through **auto-configured builders**:

- `RestTemplateBuilder` for RestTemplate.
- `RestClient.Builder` for RestClient.
- `WebClient.Builder` for WebClient.

The default metric is **`http.client.requests`**. If you construct a client or builder manually without applying `ObservationRegistry`/customizers, you may not get auto-observation. In Spring Framework, the builder's `observationRegistry(...)` method enables explicit configuration; without a valid registry, observations can be a no-op.

### 10.1. Dependencies and Monitoring Backend

In a Spring Boot 3.3 application, you typically need:

```xml
<!-- dependency fragment, versions managed by Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

You do not need to hardcode Micrometer versions when using proper Boot dependency management. The Prometheus scrape endpoint is only available if the dependency/exporter and Actuator exposure are configured. Do not confuse having a `MeterRegistry` with having configured a Prometheus scrape endpoint/job.

### 10.2. Using the Auto-Configured `RestClient.Builder`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class DownstreamClientsConfig {

    @Bean("inventoryClient")
    RestClient inventoryClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://inventory.partner.example")
                .build();
    }

    @Bean("pricingClient")
    RestClient pricingClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }

    @Bean("paymentClient")
    RestClient paymentClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://payment.partner.example")
                .build();
    }
}
```

In Spring Boot, the builder is auto-customized and Observations are applied as configured when you inject the managed builder. `clone()` helps isolate builder mutations; at the same time, inspect Spring Boot customizers, request factories, and actual metrics in your project—do not assume every manual `RestClient.create()` is instrumented.

**Important:** The beans above only set the base URL. TLS, credentials, timeouts, retries, request factories, pools, custom URI tags, and histogram configuration are separate policies that must be designed additionally. Use the RestClient beans in the right places; never attach user A's fixed Bearer token into shared default headers.

### 10.3. Using the Auto-Configured `WebClient.Builder`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveClientsConfig {

    @Bean("pricingWebClient")
    WebClient pricingWebClient(WebClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
```

Without an auto-configured builder, the explicit way is:

```java
import io.micrometer.observation.ObservationRegistry;

WebClient client = WebClient.builder()
        .baseUrl("https://pricing.partner.example")
        .observationRegistry(observationRegistry)
        .build();
```

The `observationRegistry` variable must be provided by the Spring container/application; the latter snippet is a fragment inside a configuration method, not a standalone class. Do not register an `ObservationRegistry` completely detached from the Actuator `MeterRegistry` and expect metrics to appear without connecting observation handlers.

### 10.4. Verify Rather Than Guess Auto-Metrics

- Start the application with the appropriate dependencies and actuator exposure.
- Send at least one outbound call with a successful response, one HTTP 503, and one IO failure test.
- Inspect the logical meter name at `/actuator/metrics/http.client.requests`.
- Inspect the Prometheus endpoint once exposed to confirm `http_client_requests_seconds_count` and actual tags.
- If the metric is missing: check whether the builder came from Spring or `RestClient.create()`, check `observationRegistry` wiring, sampling filters, and exporter/scrape setup.
- Verify that one request is recorded **once** at the intended HTTP observation layer.
- Test request templates/host tagging: `uri` must not contain dynamic identifiers.

### 10.5. Default HTTP Client Tags in Spring Framework 6.1

Per the Spring Framework Observability reference, low-cardinality keys typically include:

| Tag | Value |
|---|---|
| `method` | GET/POST/... |
| `uri` | Expanded URI template, or `none` if unavailable |
| `client.name` | Host of the request URI |
| `status` | Raw status code, or a value such as `IO_ERROR`/`CLIENT_ERROR` when there is no response |
| `outcome` | HTTP outcome |
| `error` | Exception class or `none` |
| `exception` | Deprecated in some conventions |

There may be a high-cardinality `http.url` key **in observations/traces**, which must not be promoted directly into a metric label. Tag configuration can vary across Spring/Micrometer versions; always inspect actual exported metrics rather than hardcoding a tag set as permanent.

## 11. Enabling Histograms for p50/p95/p99 in Spring Boot 3.3

Example `application.yml` configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.client.requests: true
      minimum-expected-value:
        http.client.requests: 1ms
      maximum-expected-value:
        http.client.requests: 10s
      slo:
        http.client.requests: 100ms,300ms,1s,3s
```

This is an **example setup** for Spring Boot 3.3 when Actuator/Prometheus dependencies are present. You do not necessarily apply it to all outbound HTTP traffic:

- Histogram bucket cost multiplies by label combinations.
- The 1 ms–10 s expected range must match real responses/timeouts; do not confuse it with multi-minute streaming.
- The SLO boundaries 100 ms, 300 ms, 1 s, and 3 s help count calls below thresholds. Choose boundaries matching each downstream's SLO.
- Do not enable both histograms and client-side percentile emission for every meter if the backend only uses histograms, as it adds extra series while client-side percentiles are not aggregatable.
- With Spring Boot property binding, check startup logs/config to ensure Duration values parse properly and inspect actual buckets.
- Production should restrict Actuator management endpoints via network/RBAC/TLS. Do not expose `/actuator/prometheus` to the public Internet just to enable monitoring.

### 11.1. Instrument Histograms Only for Critical Logical Operations

If only Payment needs detailed p99, you can configure it on a dedicated custom metric instead of enabling histograms by default for all HTTP URIs:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer chargeTimer = Timer.builder(
                "integration.outbound.operation.duration")
        .description("End-to-end outbound operation duration")
        .tags(
                "downstream", "payment",
                "operation", "charge")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofMillis(500),
                Duration.ofSeconds(1),
                Duration.ofSeconds(3))
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);
```

The `registry` variable is a Spring-managed `MeterRegistry`. The snippet above only creates a Timer with low-cardinality tags; to separate success/error, select a meter with fixed `result` tags or an explicit approach. **Do not use raw request URI, userId, or exception message as tags.**

### 11.2. Actuator Metrics Endpoint Names Differ from Prometheus Names

In Spring Boot Actuator:

```text
GET /actuator/metrics/http.client.requests
GET /actuator/metrics/http.client.requests?tag=client.name:pricing.partner.example
```

In Prometheus:

```text
http_client_requests_seconds_count{client_name="pricing.partner.example"}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.3"}
```

Actual queries in Actuator use the dotted **Micrometer meter name**; Prometheus typically normalizes to snake_case and appends `_seconds_*` suffixes for Timers. Do not copy Prometheus names into the `/actuator/metrics/<name>` selector.

## 12. Attaching a Logical-Operation Metric with a Micrometer Timer

Auto HTTP observations are very useful for **attempt-level transport metrics**. However, to measure logical latency including retries/backoff/decode, place a Timer at the **adapter/application boundary**, avoiding overriding the `http.client.requests` name.

### 12.1. Synchronous, Typed, Label-Bounded Wrapper

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.function.Supplier;

public final class OperationMetrics {
    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T measure(
            Downstream downstream,
            Operation operation,
            Supplier<T> action) {

        // Enum values cannot be arbitrarily chosen by users.
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            return action.get();

        } catch (UpstreamUnavailable ex) {
            result = "dependency_error";
            throw ex;

        } catch (ContractViolation ex) {
            result = "contract_error";
            throw ex;

        } catch (RuntimeException ex) {
            result = "unexpected_error";
            throw ex;

        } finally {
            Timer timer = Timer.builder(
                            "integration.outbound.operation.duration")
                    .tags(
                            "downstream", downstream.metricName(),
                            "operation", operation.metricName(),
                            "result", result)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

`Downstream`, `Operation`, `UpstreamUnavailable`, and `ContractViolation` are **application-defined** types; they can be implemented as enums:

```java
public enum Downstream {
    INVENTORY("inventory"),
    PRICING("pricing"),
    PAYMENT("payment");

    private final String value;

    Downstream(String value) { this.value = value; }
    public String metricName() { return value; }
}

public enum Operation {
    GET_STOCK("get-stock"),
    QUOTE("quote"),
    CHARGE("charge");

    private final String value;

    Operation(String value) { this.value = value; }
    public String metricName() { return value; }
}
```

The `measure` method is only suitable for **synchronous methods** with `Supplier<T>`. If the wrapped action returns a `Mono<T>` or `CompletionStage<T>`, it will measure **publisher/future construction time** instead of actual operation completion time. Measure on the completion/cancellation signal (see the reactive section).

### 12.2. Refinements Before Production

- Do not catch `Throwable` and collapse every JVM error into one label; catch exceptions according to your failure taxonomy.
- If code throws checked exceptions, use a custom functional interface supporting checked exceptions; do not mask an `IOException` as "success" due to missing catch/finally logic.
- With dynamic measurement, every call to `Timer.builder(...).register(registry)` still performs a registry lookup; Micrometer reuses the meter by name/tags. On ultra-hot paths, you can cache meters by **bounded combinations** to reduce overhead.
- If the action is cancelled or rejected at another layer, record a distinct `result` instead of treating it as success.
- If business failures are represented by a **return value** without throwing an exception, the wrapper above will record `success`. You can extend the API to take a `ResultClassifier<T>` to measure business outcomes — without adding reflection or global status rules that turn it into a God helper.
- Keep the logical metric separate from the HTTP attempt Timer; both can coexist without miscounting total requests.

## 13. Reactive WebClient: Measure After Subscription, Not at Mono Creation

In Reactor, methods typically build a **lazy** publisher:

```java
Mono<Quote> mono = pricingGateway.quote(request);
// The HTTP call has likely not started yet.
```

If you put `long start = System.nanoTime()` right when the method returns the `Mono` and stop it upon return, the metric only measures **construction**, not network execution.

### 13.1. Using `Timer.Sample` on Subscription/Final Signal

Logic-oriented instrumentation example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;
import java.util.Objects;

public final class ReactiveOperationMetrics {
    private final MeterRegistry registry;

    public ReactiveOperationMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> Mono<T> measureQuote(Mono<T> source) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            return source
                    .materialize()
                    .flatMap(signal -> {
                        // A Mono terminal signal is success, empty or error.
                        String result = signal.isOnError()
                                ? "error"
                                : (signal.isOnComplete()
                                        ? "empty"
                                        : "success");

                        Timer timer = Timer.builder(
                                "integration.outbound.operation.duration")
                                .tags("downstream", "pricing",
                                      "operation", "quote",
                                      "result", result)
                                .register(registry);

                        sample.stop(timer);
                        return Mono.just(signal);
                    })
                    .dematerialize()
                    .doFinally(st -> {
                        // Cancellation handling needs separate guard
                        // if it should be measured exactly once.
                    });
        });
    }
}
```

**This is an example illustrating boundaries and semantics to consider**, not a complete reactive measurement utility: the snippet above records when a terminal signal materializes but **does not record cancellation** and requires proper `Signal<T>` typing when compiled with specific operator chains. In real implementations, use a simple state machine guaranteeing **exactly-once recording** on complete/error/cancel, avoiding double-recording across `doOnError`, `doOnSuccess`, and `doFinally`. You can use `Mono.defer` + `doOnEach`/`doFinally` with a per-subscription `AtomicBoolean`, or Reactor-integrated Micrometer Observation.

### 13.2. Simpler Pattern for Measuring Duration Without Outcome Split

```java
public <T> Mono<T> timeAllOutcomes(
        Mono<T> source,
        MeterRegistry registry) {

    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);

        Timer timer = Timer.builder(
                "integration.outbound.operation.duration")
                .tags(
                        "downstream", "pricing",
                        "operation", "quote")
                .register(registry);

        return source.doFinally(
                ignoredSignal -> sample.stop(timer));
    });
}
```

This measures from subscription to final signal, including cancellation; it **does not split results**, so pair it with an error/outcome taxonomy or a richer wrapper when error ratios are needed. `Mono.defer` creates a fresh `Timer.Sample` per subscriber, avoiding two user subscriptions sharing one mutable `Timer.Sample`.

**Do not** write `timer.record(() -> webClientCall())` if the lambda merely returns an unsubscribed `Mono`; it will only measure `Mono` construction time.

### 13.3. WebClient HTTP Observation and App Timer Have Different Durations

`http.client.requests` usually measures the framework-defined HTTP client exchange; `integration.outbound.operation.duration` may include:

- Access token/session checks.
- Retry/filtering/circuit-breaker handling.
- Network call.
- Body decode and contract validation.
- Backoff, fallback, or cached retrieval if the action source includes those steps.

Do not mix both series into the same p95 panel under the shared title "HTTP latency". Create separate panels: **HTTP attempt p95** and **logical quote p95**.

### 13.4. Reactor Context and Security Tags

One call can execute across multiple threads; do not read `tenantId` from a `ThreadLocal` inside a metric listener where it may be stale. Use an immutable request context or Reactor Context properly; and never attach `userId`, `requestId`, or tokens as metric labels.

## 14. Java 21 JDK HttpClient: Manual Measurement Without Auto-Instrumentation

A plain JDK `java.net.http.HttpClient` **does not automatically emit Spring Boot `http.client.requests`** merely by being created in the application, unless a dedicated wrapper, agent, or instrumentation is present. When using JDK `HttpClient` directly, one approach is wrapping `send()` and measuring the attempt:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class MeasuredInventoryHttp {
    private final HttpClient client;
    private final MeterRegistry registry;

    public MeasuredInventoryHttp(
            HttpClient client, MeterRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws IOException, InterruptedException {

        Timer.Sample sample = Timer.start(registry);
        String result = "unexpected_error";
        String status = "NO_RESPONSE";

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int httpStatus = response.statusCode();
            status = Integer.toString(httpStatus);
            result = httpStatus >= 500 ? "http_5xx"
                    : httpStatus == 429 ? "rate_limited"
                    : httpStatus >= 400 ? "http_4xx"
                    : "http_response";

            return response;

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            result = "interrupted";
            throw ex;

        } catch (IOException ex) {
            result = "io_error";
            status = "IO_ERROR";
            throw ex;

        } finally {
            Timer timer = Timer.builder(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", result,
                            "status", status)
                    .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Important:**

- `request` must already be validated as targeting a trusted Inventory origin. Do not accept an arbitrary URL from a user and attach credentials automatically.
- `send()` measures until `BodyHandlers.ofString()` finishes reading the body string; if switched to `ofInputStream()`, elapsed time may stop before the stream is consumed.
- `InterruptedException` must re-interrupt the thread so upstream callers observe cancellation rather than swallowing it and retrying endlessly.
- `IOException` can cover TLS/connect/read errors; classify further if needed using bounded `error_kind` labels, never exception messages.
- If Jackson decoding/validation occurs **after** `send()`, the attempt timer excludes decoding; a logical timer can wrap both.
- The Timer only records when the method exits. To measure concurrent/in-flight calls, add a suitable Gauge or `LongTaskTimer`.
- Do not add another interceptor measuring the same attempt and sum it with this metric, to avoid double instrumentation.
- The `downstream`/`operation` tags are static and bounded. `status` is a finite HTTP integer or `IO_ERROR`/`NO_RESPONSE`.
- With `sendAsync`, **do not** stop the Timer right after the future is created; stop it when the future completes or is cancelled.

### 14.1. Async CompletableFuture: True Completion Point

```java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, error) -> {
    String result = error != null
            ? "error"
            : (response.statusCode() >= 500
                    ? "http_5xx" : "http_response");

    Timer timer = Timer.builder(
            "integration.outbound.attempt.duration")
            .tags(
                    "downstream", "inventory",
                    "operation", "get-stock",
                    "result", result)
            .register(registry);
    sample.stop(timer);
});
```

This is a **snippet inside a method** assuming `java.util.concurrent.CompletableFuture` imports and initialized variables, not a complete class. In production code, consider when `sample.stop` runs if cancellation happens before network completion and how cancellation propagates from the returned future to the underlying HTTP operation. If the future is cancelled while underlying work has not yet aborted, metric completion/cancellation semantics must be clearly documented.

### 14.2. Using an OpenTelemetry/HTTP Agent Does Not Exempt You from Double-Count Tests

If JDK `HttpClient` is already instrumented by the OpenTelemetry Java agent or another wrapper, the manual timer measures an additional metric under a **different name**; that is not necessarily wrong if it serves as an extra logical dimension, but do not treat both as the same HTTP attempt count. Review exported metrics/trace spans and verify mock server request counts.

## 15. Prometheus/PromQL: Request Rate by Target System

The following queries target **Spring Boot 3.3 + Micrometer Timer** exported as a Prometheus classic histogram. The `client_name` label is the common normalized form of `client.name`. If you rename metrics or change observation conventions, inspect the actual `/actuator/prometheus` output to adjust.

### 15.1. Requests/Second by Target Host

```promql
sum by (client_name) (
  rate(http_client_requests_seconds_count[5m])
)
```

Returns the average number of **completed HTTP observations/second** over 5 minutes, aggregating statuses/methods/URIs/instances for the same host. Not necessarily equal to business operations due to retries and fan-out.

### 15.2. Estimated Calls in One Hour

```promql
sum by (client_name) (
  increase(http_client_requests_seconds_count[1h])
)
```

`rate` returns req/s, while `increase` estimates event count over the window. Both handle counter resets and Prometheus extrapolation; do not compute “1-hour request count” by subtracting an arbitrary pre-restart counter value from the current counter value.

### 15.3. One Specific Upstream

```promql
sum(
  rate(
    http_client_requests_seconds_count{
      client_name="pricing.partner.example"
    }[5m]
  )
)
```

If the system uses DNS aliases or multiple hosts for one logical service, a logical metric with `downstream="pricing"` can be a more reliable roll-up source. Do not normalize hosts by accepting arbitrary hostnames from user input.

### 15.4. Requests by Method and URI Template

```promql
sum by (client_name, method, uri) (
  rate(http_client_requests_seconds_count[5m])
)
```

The `uri` label must be a route template, e.g., `/v1/orders/{id}`, not `/v1/orders/139284` or a raw cursor/token. If the framework emits `uri="none"` because the request builder did not preserve a template, **do not** stuff the raw full URL in to fill the gap; add a bounded `operation` label on a separate metric or use a controlled custom convention.

### 15.5. Count by HTTP Status

```promql
sum by (client_name, status) (
  rate(http_client_requests_seconds_count[5m])
)
```

Do not filter only `status=~"[1-5].."` and call that all calls: DNS/TLS/connect failures can be tagged `IO_ERROR`/`CLIENT_ERROR` under Spring observation conventions. To measure dependency error rate accurately, include attempts that received no HTTP response.

## 16. PromQL: Technical Error Rate and Logical Failure Rate

Suppose the technical error policy includes HTTP 5xx, HTTP 429, and transport failures before a response. This is **one measurement choice**, not a universal default across all organizations.

### 16.1. Technical Errors/Second

```promql
sum by (client_name) (
  rate(
    http_client_requests_seconds_count{
      status=~"5..|429|IO_ERROR|CLIENT_ERROR"
    }[5m]
  )
)
```

`status="CLIENT_ERROR"` here is a sentinel for missing HTTP responses in certain observation conventions — distinct from `outcome="CLIENT_ERROR"` for HTTP 4xx. Read the actual labels carefully and do not confuse the two fields.

### 16.2. Percentage Error Rate

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_count{
    status=~"5..|429|IO_ERROR|CLIENT_ERROR"
  }[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

**Denominator:** all HTTP attempts recorded by the same timer over 5 minutes. Not total logical calls.

Notes:

- `clamp_min` avoids division by zero for existing series, but **does not turn a missing series into “healthy”**.
- Zero-traffic scenarios need a separate check or alert.
- If the framework or HTTP transport retries sit inside a different instrumentation boundary, verify observation counts with a mock server.
- If 401/403/409 should be treated as failures for a specific operation, include them in an operation-specific query per contract rather than silently altering the meaning of the general metric.
- Do not add `RestClientResponseException` separately on top of HTTP 503 errors and double-count one HTTP exchange.

### 16.3. 5xx Only

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_count{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

This is the 5xx response ratio; it **does not capture** DNS failures, socket resets, or TLS handshake errors. A partner suffering complete DNS loss may generate zero additional 5xx responses.

### 16.4. Logical Operation Errors

If the custom timer `integration.outbound.operation.duration` is recorded once per operation with a `result` label in `success/dependency_error/contract_error/unexpected_error`:

```promql
100 *
sum by (downstream, operation) (
  rate(
    integration_outbound_operation_duration_seconds_count{
      result=~"dependency_error|contract_error|unexpected_error"
    }[5m]
  )
)
/
clamp_min(
  sum by (downstream, operation) (
    rate(integration_outbound_operation_duration_seconds_count[5m])
  ),
  1e-9
)
```

This is closer to the rate at which **the adapter call ultimately fails**. If Payment returns DECLINED as a valid business result, do not automatically include it in the technical failure numerator; record a separate business decline metric. Adjust the matcher to match your code's actual taxonomy.

## 17. PromQL: p50, p95, p99 of HTTP Client Latency

Enable histograms first, then compute quantiles over `_bucket`. With **classic histograms**, retain the `le` label to preserve bucket boundaries.

### 17.1. p50

```promql
histogram_quantile(
  0.50,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

### 17.2. p95

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

### 17.3. p99

```promql
histogram_quantile(
  0.99,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

The result is in **seconds** if the Timer is normalized to seconds by the Prometheus exporter. If a Grafana panel expects milliseconds, multiply by 1000:

```promql
1000 *
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Do not multiply by 1000 twice if the panel unit conversion already scales seconds to ms.

### 17.4. Success-Only p95 and All-Attempts p95 Can Differ

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket{
      status=~"2.."
    }[5m])
  )
)
```

Computing only success-only p95 can **make a dashboard look artificially good** if slow requests regularly time out and drop out of the sample. View all-attempts p95, success-only p95, and error/timeout rate side by side.

### 17.5. Logical Operation p99

If the custom logical timer has a histogram:

```promql
histogram_quantile(
  0.99,
  sum by (downstream, operation, le) (
    rate(
      integration_outbound_operation_duration_seconds_bucket[5m]
    )
  )
)
```

This may include retry backoff, decode, and fallback depending on timer placement. **Do not mix it into the same panel as HTTP attempt p99 without clarifying the measurement boundary.**

### 17.6. Average Seconds/Attempt

```promql
sum by (client_name) (
  rate(http_client_requests_seconds_sum[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

Average is neither p50 nor p95. Sum/count is useful for total capacity, but hides the distribution tail.

### 17.7. When Histogram Buckets Are Missing

Common reasons:

1. `percentiles-histogram` or SLO buckets have not been enabled for the meter.
2. No Prometheus registry/scrape is configured.
3. Metric names have changed.
4. No calls have occurred yet or the meter is filtered out.
5. The backend uses native histograms instead of classic buckets.
6. Time series were dropped due to limits or exporter config.
7. Tags or Registry do not match the query.
8. The application built the client without an `ObservationRegistry`.

Do not run `histogram_quantile` on `_sum` or `_count`; classic histograms require the `_bucket` series with `le`.

## 18. Latency SLO: Percentage of Requests Meeting a Threshold

An SLO such as “99% of Inventory lookups complete within 300 ms” can be measured directly from the threshold bucket, provided the histogram includes boundary `le="0.3"`.

### 18.1. Percentage of HTTP Attempts ≤300 ms

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_bucket{le="0.3"}[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

Verify that bucket `0.3` exists in the exporter; Micrometer `serviceLevelObjectives(Duration.ofMillis(300))` can add this boundary. This is an **attempt latency** SLI; it does not directly measure logical operations when retries occur.

### 18.2. Request-Based SLO at the Right Measurement Layer

Example commitment:

> Over 30 days, at least 99.5% of logical `InventoryPort.checkAvailability` operations complete validly within 500 ms.

A good event has a **final valid outcome** and duration ≤500 ms. Bad events are the remaining eligible operations under policy. You must measure operation-level results and durations; a fast HTTP GET 200 after two retries can still push the logical operation past 500 ms.

### 18.3. Error Budget

\[
1-0.995=0.005=0.5\%
\]

With 1,000,000 eligible calls in 30 days, the arithmetically allowed bad operations is 5,000. Do not count every retried 503 attempt as a separate user call. When setting burn-rate alerts, use **the exact same good/bad definition and denominator**.

### 18.4. Alerting on Low Traffic

One failed request in 5 minutes on a downstream with only 2 calls yields a 50% error rate, yet concluding “there is an outage” has far lower confidence than on a service receiving 20,000 requests. Alerts need:

- Fast/slow windows (e.g., 5m and 1h) with appropriate thresholds.
- Minimum traffic/sample-count gates or repeated confirmation.
- Separate no-traffic detection.
- Alerts on circuit-breaker rejections, pool acquire waits, and timeout rate.
- Separation between critical payment calls and background reporting.

Do not use `clamp_min` to assume “no traffic = 0 errors = healthy”; sometimes zero traffic means the circuit breaker blocked everything or the service has not received a single request.

## 19. Retries, Circuit Breakers, and Pool Saturation: Knowing Why p99 Rose

HTTP request count, error rate, and p99 are the first observation layer. To find root cause, you also need metrics on retries, circuit breakers, queues, and connection pools.

### 19.1. Retry Metrics

- `retry.attempts.total`: number of additional attempts, **excluding** the initial attempt if defined as “retries”.
- `retry.exhausted.total`: number of logical calls that exhausted their retry budget.
- `retry.backoff.duration`: wait time between attempts.
- `retry.reason`: bounded class such as `http_503`, `http_429`, `connection_reset`.
- `retry.after.honored`: number of times `Retry-After` was honored when allowed by contract.
- `logical.final_outcome`: success/fail/rejected after all attempts.
- `attempt.http.status`: status per HTTP exchange.

Be careful: `HTTP attempts - logical calls` is not always the retry count. A logical call can fan out, be rejected before the network, use batch requests, or undergo transport-internal retries that are not instrumented as separate exchanges. Place a retry counter right where retries are executed to know the exact count of extra attempts.

### 19.2. Circuit Breakers Can Artificially Lower HTTP Error Rate

If the Payment circuit breaker is OPEN, many logical `charge` calls are rejected before hitting the network:

```text
10 logical payment operations
10 rejected by circuit breaker
0 actual payment HTTP attempts
```

HTTP attempts drop to 0; HTTP error rate may have no samples. Yet the **logical failure/rejection rate is 100%** in this example. Measure named breaker state, rejected calls, permitted calls, and logical outcome. An OPEN breaker must never be interpreted by a dashboard as "dependency recovered".

### 19.3. Connection Pool and Bulkhead

| Signal | Suggested cause |
|---|---|
| Pool in-use/leased | Connections currently in use |
| Pool pending acquire | Waiting for a connection/stream slot |
| Pool acquire latency p95/p99 | Client-side queue before network |
| Active operations | Currently executing load |
| Bulkhead available permits | Remaining capacity |
| Bulkhead rejected | Load shed before HTTP |
| 429 ratio | Quota or rate pressure |
| Connect timeout | DNS/TCP/TLS/proxy path |
| Response timeout | Slow server or network |
| Body throughput / bytes | Large payload, streaming |
| GC/direct memory pressure | Decoder/Netty buffers causing stalls |

**Do not assume** Apache HttpClient 5, JDK HttpClient, and Reactor Netty expose the same meter names. Use the instrumentation/pool APIs of the specific transport and document their semantics. A single HTTP/2 connection can carry many streams, so socket count does not equal concurrent call count.

### 19.4. Combining Metrics for Diagnosis

Simulated data example:

```text
Pricing HTTP p99:           200 ms → 2.4 s
Pricing logical p99:        300 ms → 6.1 s
HTTP 5xx ratio:           0.2% → 0.4%
Retries per logical call:  0.1 → 0.8
Pool acquire pending:      0 → 70
Connect timeouts:          unchanged
Response timeouts:         increasing
```

Plausible hypothesis: slow downstream leads to retries, causing queue/pool wait to rise; the logical tail also includes backoff. You cannot conclude with certainty from these 7 numbers alone: check traces, request factory timings, slow-body tests, and pool utilization to verify.

## 20. Pagination, Fan-Out, and Streaming Have Different Measurement Boundaries

### 20.1. Pagination

A `syncAllOrders` job may fetch 200 pages:

- The job/application sees **1 logical sync operation**.
- HTTP metrics see **200+ page attempts**, including retries.
- If page 199 fails, the job is **partial/failed**, incomplete even though the previous 198 pages returned HTTP 200.
- Job latency can be minutes; do not mix job p95 with single-page GET p95.

You can measure `pagination.pages_fetched`, `pagination.empty_pages`, `pagination.items_received`, `pagination.stop_reason`, and `pagination.complete`. Only contract-defined EOF sets `complete=true`; `maxPages`/deadline/cancel are incomplete. Never put raw cursors in metrics.

### 20.2. Fan-Out

Checkout fires 10 Inventory GET requests in parallel:

- 1 inbound checkout operation.
- 10 Inventory calls.
- 10+ attempts if retries happen.
- Checkout latency may depend on the slowest call, not the sum of all 10 call durations.

Consequently, client request rate can multiply far beyond the inbound checkout rate. If each Inventory call has p99 = 500 ms, the probability that **at least one** call hits the tail out of 10 can be substantial; do not compare HTTP p99 against checkout p99 as if they share the same sample population.

### 20.3. Large Bodies and Streaming

A 2 GB download may receive headers in 50 ms yet take 8 minutes to write to disk. If HTTP observation stops when headers arrive, `http.client.requests` p95 does not reflect how long the user waits for the file to finish.

Measure additionally:

- Time to headers / TTFB.
- Full body consumption duration.
- Bytes received, throughput, checksum.
- Time to durable file commit.
- Cancellation, timeouts, partial-file cleanup.
- Disk quota, temp file cleanup, backpressure.

JDK `BodyHandlers.ofInputStream()` must close the stream; WebClient `DataBuffer` must manage buffer lifecycle. Do not call `collectList()` on the entire Flux of bytes and call it safe streaming.

### 20.4. POST Side Effects and Unknown Outcomes

A Payment POST can time out after the server has already charged the card. A metric `http.client.requests{status="IO_ERROR"}` proves the client did not receive a response, **not that the remote transaction failed**. The operation outcome may be `UNKNOWN_REQUIRES_RECONCILIATION`; do not automatically fold it into card DECLINED or retriable 503. Track reconciliation status and idempotency-key reuse policy separately without logging raw keys.

## 21. Metrics, Traces, and Logs Complement Each Other

| Telemetry type | Answers best | Limitations |
|---|---|---|
| Metrics | Which downstream has anomalous p95/p99/error ratio? | Aggregated; tags must be bounded |
| Traces | Which retries, calls, and spans did a slow request go through? | Sampling, context propagation |
| Logs | What failure occurred, with which safe error code and correlation? | Retention, privacy, cost |

### 21.1. Distributed Tracing and HTTP Context

An outbound client can create a client span, inject W3C `traceparent`/`tracestate`, and nest the span under the inbound checkout span when instrumentation is properly configured.

```mermaid
sequenceDiagram
    participant U as Checkout caller
    participant O as OrderService
    participant P as Pricing API
    U->>O: Inbound request (trace)
    Note over O: Logical pricing operation
    O->>P: HTTP attempt 1
    P-->>O: HTTP 503
    Note over O: Retry backoff 100 ms
    O->>P: HTTP attempt 2
    P-->>O: HTTP 200
    O-->>U: Checkout response
```

A trace shows 2 attempts and the backoff between them, while metrics aggregate the health of all attempts. If traces are sampled at 10%, **do not use span counts as exact request counts** for SLOs.

**Do not blindly inject a `traceparent` header from an unchecked user-supplied string.** Propagation must respect trust boundaries and privacy policies with external partners; do not forward arbitrary inbound headers or cookies downstream.

### 21.2. Safe Structured Logs

```text
event=outbound_http_finished
downstream=pricing
operation=quote
uri_template=/v1/quotes
method=POST
http_status=503
error_kind=http_5xx
attempt_number=2
elapsed_ms=187
correlation_ref=approved-opaque-value
```

Do not log:

```text
Authorization: Bearer ...
Cookie: SESSION=...
Set-Cookie: SESSION=...
/v1/orders?cursor=opaque-secret
request.body={"cardNumber":...}
response.body={"userEmail":...}
```

Log `elapsed_ms` and Prometheus seconds must convert units explicitly. Timestamps/correlation IDs in logs are not duration metrics.

### 21.3. High-Cardinality Tracing Attributes Must Also Be Redacted

A span attribute `http.url` may contain a full URL/query; even though it is not a metric label, it can still leak tokens or PII. Redact userinfo, query secrets, headers, and bodies, and apply proper sampling, retention, and RBAC. Never turn request IDs or exception messages into metric labels just for easier debugging.

## 22. Privacy, Auth Scope, and Cardinality Budget

### 22.1. Labels Should Come from Trusted Sources

- `downstream` from an enum or trusted client configuration.
- `operation` from an allowlisted method/operation name.
- `status` as an actual HTTP integer or bounded sentinel.
- `error_kind` from an enum, not from exception messages.
- `uri` from a URI template, not raw paths containing IDs.
- `tenant_tier` may stay low-cardinality if justified by business need; **do not default** to `tenantId` in multi-tenant SaaS with thousands of tenants.
- `region/zone` from deployment metadata with a finite set.

### 22.2. SSRF and Cardinality Spikes Can Be Related

A generic client accepting arbitrary URLs can be abused to call countless hosts. If metrics derive `client.name` from the request hostname, each host creates new time series while the network call itself poses SSRF and credential exfiltration risks.

Validate scheme/host/port/redirects against an allowlist; use logical downstream names from trusted configuration. **Metrics do not replace egress policies**, though a cardinality spike is a strong signal worth investigating.

### 22.3. Never Log Accounts, Cookies, or Tokens by Default

Do not record raw `Authorization`, `Cookie`, `Set-Cookie`, idempotency keys, request bodies containing PII, session tokens, cursors, user IPs, or card details in metric tags, traces, or logs. If forensic correlation is needed, use an approved opaque reference with restricted access and retention.

### 22.4. Protect Observability Endpoints

The Prometheus scrape endpoint can reveal downstream names, URI templates, errors, and traffic patterns. Place `/actuator/prometheus` behind a trusted network, TLS, auth, or platform controls—never expose it openly on the Internet. Do not enable all Actuator endpoints without reviewing exposure and security settings.

### 22.5. Estimating Histogram Cost

Time series count grows roughly as:

\[
\text{series}\sim
\text{metric dimensions}
\times\text{histogram buckets}
\times\text{replicas}
\]

For example, 10 downstreams × 15 operations × 5 result categories × 60 buckets × 8 replicas yields **360,000 bucket series** if every combination occurs. That is just an estimate, before counting `_count`/`_sum`, `status`/`method`, or additional labels. Therefore:

- Enable histograms selectively for SLO-critical metrics.
- Limit `operation`/`result`/`status` labels to genuine needs.
- Monitor active series count, scrape size, and registry memory.
- Set sensible min/max expected durations and SLO boundaries.
- Do not enable `publishPercentiles` and histograms broadly inside shared libraries when applications do not need them.

## 23. JUnit: Testing Timer Count and Outcome Partitioning

`SimpleMeterRegistry` allows unit testing recording counts, total duration, and tags without a real Prometheus server.

### 23.1. JUnit 5 Verifying Timer Count

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class HttpClientMetricsTest {

    @Test
    void countsEveryAttemptExactlyOnce() {
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry()) {

            Timer timer = Timer.builder(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_response",
                            "status", "200")
                    .register(registry);

            timer.record(Duration.ofMillis(80));
            timer.record(Duration.ofMillis(120));

            assertEquals(2L, timer.count());
            assertEquals(
                    200.0,
                    timer.totalTime(TimeUnit.MILLISECONDS),
                    0.001);
        }
    }

    @Test
    void successAndFailureAreSeparateSeries() {
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry()) {

            Timer success = Timer.builder(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "success")
                    .register(registry);

            Timer failed = Timer.builder(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "dependency_error")
                    .register(registry);

            success.record(100, TimeUnit.MILLISECONDS);
            failed.record(500, TimeUnit.MILLISECONDS);

            assertEquals(1L, success.count());
            assertEquals(1L, failed.count());

            assertNotNull(registry.find(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "dependency_error")
                    .timer());
        }
    }
}
```

These unit tests only prove that **Micrometer accepts the recorded events**. They do not prove that `RestClient`/`WebClient` auto-instruments properly, avoids double counting, measures full streaming bodies, or exports the right Prometheus histogram buckets. You need tests at the HTTP and exporter boundaries.

### 23.2. Percentiles Should Not Be Asserted with Nearest-Rank Across Every Backend

When computing p95/p99 from histogram buckets, the backend uses interpolation; it does not re-read exact sorted latencies. A good test:

1. Records known durations.
2. Verifies Timer `count`/`totalTime`.
3. Uses a Prometheus test registry/exporter to check buckets if needed.
4. Queries `histogram_quantile` with appropriate tolerance, not insisting on exact nearest-rank values.
5. Checks sample count and bucket boundaries around the SLO.
6. Checks properly normalized metric names (seconds) and presence of the `le` label.

Without Prometheus in the test, do not claim you verified the p99 dashboard solely with `SimpleMeterRegistry`.

## 24. HTTP Mock Tests: Retries, Errors, Cancellation, and Measurement Boundaries

Suppose a logical Pricing call encounters:

```text
HTTP attempt 1: 503
Retry backoff: 100ms
HTTP attempt 2: 200
JSON envelope validation: success
```

Expected:

- Actual HTTP requests reaching the mock server = 2.
- Recorded HTTP attempts = 2.
- 503 responses = 1; 200 responses = 1.
- Logical operations = 1; logical success = 1.
- **Additional** retries = 1.
- Logical duration ≥ attempt1 duration + backoff + attempt2 + decode.
- Do not confuse the 50% attempt error rate with the 0% logical error rate in this test.

### 24.1. JDK HttpClient with Loopback `HttpServer`

The example below uses `MeasuredInventoryHttp` from Section 14, a local HTTP test server on `127.0.0.1`, requiring no real credentials:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class MeasuredInventoryHttpTest {

    @Test
    void countsHttp503And200AsTwoAttempts()
            throws Exception {

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger requests = new AtomicInteger();

        server.createContext("/stock", exchange -> {
            int n = requests.incrementAndGet();
            int status = n == 1 ? 503 : 200;
            byte[] body = "{}".getBytes(
                    StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(
                    status, body.length);

            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();

        try (SimpleMeterRegistry registry =
                    new SimpleMeterRegistry();
             HttpClient client = HttpClient.newHttpClient()) {

            MeasuredInventoryHttp measured =
                    new MeasuredInventoryHttp(client, registry);

            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/stock");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .GET()
                    .build();

            HttpResponse<String> first =
                    measured.send(request);
            HttpResponse<String> second =
                    measured.send(request);

            assertEquals(503, first.statusCode());
            assertEquals(200, second.statusCode());
            assertEquals(2, requests.get());

            Timer failure = registry.find(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_5xx",
                            "status", "503")
                    .timer();

            Timer success = registry.find(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_response",
                            "status", "200")
                    .timer();

            assertNotNull(failure);
            assertNotNull(success);
            assertEquals(1L, failure.count());
            assertEquals(1L, success.count());

        } finally {
            server.stop(0);
        }
    }
}
```

This tests the JDK metric wrapper and actual HTTP attempt count; it is **not** a production TLS test (the server uses loopback HTTP). Other tests must cover 429, Retry-After, 503 retries, DNS/SSL failures, slow headers/body, response cancellation, and HTTP/2/proxies. For WebClient, use `StepVerifier` and a mock server to verify completion, error, cancellation, and measurement boundaries rather than just publisher construction counts.

### 24.2. Testing WebClient at the Right Measurement Time

A WebClient `Mono<Quote>` is a lazy publisher. Tests should verify:

- Creating a Mono **without subscribing** → no logical completion event.
- Subscribing when server returns 200 → one duration event.
- Subscribing when server returns 503 → one HTTP attempt error, and a logical error if not retried.
- Retry 503 then 200 → two attempts, one logical success.
- Cancelling subscription mid-slow-response → cancellation metric per policy, without re-recording on cleanup.
- Two concurrent subscribers → two separate `Timer.Sample` instances, no shared mutable state.
- Response body decode failure → HTTP 200 still accurate while logical contract fails.
- In streaming mode, verify which Timer stops at headers and which Timer stops at full body consumption.

For asynchronous errors/cancellations, use fake schedulers/virtual time where supported and barrier-controlled mock servers; avoid relying purely on `Thread.sleep(100)`.

### 24.3. Testing That Breakers Do Not Create Phantom HTTP Requests

If an OPEN breaker rejects 10 logical operations:

- Mock HTTP server receives 0 requests.
- HTTP attempt metrics do not increment.
- Logical rejected count increments by 10.
- Logical operation metric records `result=rejected` if policy defines it.
- Monitoring does not treat “0 HTTP request errors = healthy”.

### 24.4. Testing That Transport Errors Do Not Fabricate HTTP Statuses

For DNS failures or socket resets before a response, assert:

- No 503/504 status is fabricated.
- `status=IO_ERROR`/`error_kind=io` or the corresponding convention is recorded.
- Operation-level failure is recorded accurately.
- If retried, attempts and deadline remain bounded.
- Exception messages do not contain raw credentials or URI queries.

## 25. Grafana Dashboard: Compare by Downstream, Then Drill Down

A dashboard should allocate **one row per logical downstream** with panels sharing the same time range.

| Panel | Source / query | Question |
|---|---|---|
| Attempts/second | `rate(http_client_requests_seconds_count[5m])` | Which downstream is seeing a traffic surge? |
| Attempts 1h | `increase(..._count[1h])` | Actual volume |
| HTTP statuses | `sum by (client_name,status)` | Where are 429/5xx/IO errors occurring? |
| Technical error % | Technical numerator / HTTP attempts | Dependency/network errors |
| Logical error % | Custom operation Timer result | Final failures after retries |
| HTTP attempt p50 | `histogram_quantile(0.50,...)` | Typical RTT/exchange |
| HTTP attempt p95 | `histogram_quantile(0.95,...)` | 5% tail |
| HTTP attempt p99 | `histogram_quantile(0.99,...)` | Extreme 1% tail |
| Logical p95/p99 | Logical operation histogram | Backoff/validation overhead |
| Retry rate | Retry meter | Amplification |
| Breaker state/rejections | Resilience4j/event metrics | Fail-fast behavior |
| Pool in-use/pending | Client connector metrics | Saturation |
| Count per window | Counter increase | Does p99 have enough samples? |

### 25.1. Format Units Correctly

Prometheus Timers usually export seconds. If the query multiplies by 1000, set the Grafana panel unit to milliseconds; if not multiplied, choose seconds. Never label an average as `p99`. Synchronize the 5m/30m/1h window across panels when comparing.

### 25.2. No Data Does Not Equal Healthy

If a breaker is OPEN, HTTP requests may drop sharply and p95 may show no data. Place dedicated panels for logical failure/rejected counts and a no-traffic alert; never render missing series as green zero by habit.

### 25.3. Viewing by Host and by Logical Service

Host-level `client.name` is useful for comparing two hosts of the same partner, whereas system-level SLOs may need to aggregate multiple hosts. To aggregate histogram quantiles, **sum buckets by `le` and logical downstream first**—never average per-hostname p95 values. Without a logical downstream tag, use a trusted static mapping or custom convention instead of dynamic labels.

## 26. OrderService: Analyzing Simulated Inventory/Pricing/Payment Data

Over 5 minutes, the system records:

| Downstream | Attempts | 5xx | Transport errors | 429 | Technical failure % | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Inventory | 30,000 | 90 | 30 | 0 | **0.4%** | 35 ms | 95 ms | 280 ms |
| Pricing | 4,000 | 100 | 40 | 60 | **5.0%** | 120 ms | 850 ms | 2,500 ms |
| Payment | 300 | 6 | 3 | 0 | **3.0%** | 250 ms | 2,100 ms | 4,900 ms |

Rates computed under `(5xx + transport + 429)/attempts`:

\[
E_I=\frac{90+30}{30000}=0.4\%
\]

\[
E_P=\frac{100+40+60}{4000}=5.0\%
\]

\[
E_{\text{Pay}}=\frac{6+3}{300}=3.0\%
\]

### 26.1. Inventory

Traffic is high and p95 is low, yet 120 failed attempts in 5 minutes is still real impact. If errors are concentrated on a single node or data center, host-level metrics and bounded regional tags help pinpoint it.

### 26.2. Pricing

5% technical failures and p99 at 2.5 seconds. Check 429 quotas, `Retry-After`, 503s, retry amplification, pool pending, and logical p99. If Pricing uses POST to create quote state, do not blindly increase retries just to lower attempt error visibility.

### 26.3. Payment

High p95/p99 and transport timeouts likely leave **unknown remote outcomes**. Do not interpret them as card declines. At 300 attempts/5m, p99 represents very few tail observations; examine 30m/1h windows and individual operations. Investigate Payment according to idempotency and reconciliation policy.

### 26.4. Why Aggregated p95 Can Mask Payment

Inventory has 30,000 attempts while Payment has only 300. Overall p95 is dominated by Inventory traffic, even though a checkout may still require Payment and suffer a >4-second tail. Keep per-downstream p50/p95/p99 and end-to-end checkout latency separate.

### 26.5. A Slow Checkout Trace

```text
Checkout total: 6.2s
  Inventory GET: 55ms (200)
  Pricing POST: 180ms (503)
  Backoff: 200ms
  Pricing POST: 900ms (200)
  Payment POST: 3.5s (read timeout)
  Remaining: decode/orchestration/persistence
  Payment result: UNKNOWN, reconciliation required
```

A trace only shows the path of a single request; metrics tell you whether the pattern repeats across many requests. Never issue a second charge POST with a new idempotency key merely because of a local timeout.

### 26.6. Triage Priorities

1. Pricing 429/retries: review quota, backoff/jitter, retry budget, and concurrency cap.
2. Pricing pool pending: inspect pool acquisition time and HTTP exchange duration boundary.
3. Payment timeout: inspect response/body/network/transaction state; trigger reconciliation.
4. Inventory error count: inspect how the 120 failed attempts distribute across hosts and time.
5. Compare logical failure rate against HTTP attempt error rate to see whether retries rescue operations at the cost of inflating p99.
6. Confirm no OPEN breaker is making HTTP metrics look “artificially clean”.
7. After mitigation, compare p50/p95/p99, logical success, errors, rate, and pool pressure together.

## 27. Investigation Runbook When Outbound p99 or Error Rate Spikes

A runbook can be followed in order:

1. **Data freshness:** Is Prometheus scraping still working, or are metrics stale/dropped?
2. **Right target:** Is the dashboard grouping by `client_name`, `downstream`, or system-wide?
3. **Right scope:** Are you looking at HTTP attempts, logical operations, or inbound checkout?
4. **Right unit:** Are Timer values in seconds or already multiplied by 1000 into ms?
5. **Right window:** How many samples are in 5m p99, and is there enough data compared to 30m?
6. **Counts/rate:** Did actual traffic increase, decrease, or drop to zero due to a breaker?
7. **HTTP status breakdown:** 429, 5xx, 401, 403, `IO_ERROR`, `CLIENT_ERROR` sentinels?
8. **Error taxonomy:** Are HTTP 404/409 valid domain results for this operation?
9. **Logical vs. attempt errors:** Are retries succeeding logically while stretching the latency tail?
10. **Latency distribution:** Did p50/p95/p99 all rise together, or only p99?
11. **Compare success-only vs. all attempts:** Are slow timeouts filtered out of the latency chart?
12. **Pool acquire/bulkhead:** Are pending queues, leased connections, concurrency, or rejections rising?
13. **Network phases:** Did DNS/connect/TLS/proxy/read timeouts change?
14. **Body size/streaming:** Does the HTTP timer stop before the client finishes reading the body?
15. **Circuit breaker:** Is OPEN/HALF_OPEN reducing outbound counts?
16. **Changes:** Recent release, URL/DNS/proxy/cert change, client library upgrade, credentials/quota?
17. **Trace/log correlation:** Inspect a redacted trace timeline of an outlier; never log secrets.
18. **Mock/fault test:** Reproduce 429/503/slow body/pool saturation/cancel.
19. **Mitigation:** Reduce concurrency/retry amplification, fail fast when needed; avoid unsafe POST retries.
20. **Verify:** Check both logical SLO and HTTP metrics after changes; do not optimize one panel at the expense of breaking another.
21. **Document:** Record root cause, definitions, dashboard queries, thresholds, and regression tests.

### 27.1. Signals When p50 Rises vs. When Only p99 Rises

| Observed pattern | Possible cause (hypotheses only) |
|---|---|
| p50/p95/p99 all rise | Entire downstream slow, new network issue, shared rate queuing |
| p50 stable, p99 jumps sharply | Hot shard, pool starvation, timeouts, connection creation spikes |
| HTTP p95 stable, logical p95 rises | Retry/backoff, decode/validation, cache miss, application queue |
| Error rate rises, success p95 drops | Slow calls time out and drop out of successful samples |
| HTTP traffic drops, logical rejects rise | Circuit breaker/bulkhead blocking calls |
| Pool pending rises, connect times stable | Local pool capacity/bulkhead bottleneck |
| 429 rises, retries rise | Client exceeding partner quota, retry storm |
| HTTP status 200 but business failures rise | Upstream contract/business code issue |
| One hostname p99 rises, siblings stable | Different node/AZ/route behavior |

Never infer “root cause” from a single metric. Compare over the same time range and operation/snapshot, and check instrumentation or delayed scrapes before changing production settings.

## 28. Observability Correctness Test Matrix

| Case | Scenario | Expected metrics / behavior |
|---|---|---|
| Request 200 | One GET without retry | HTTP attempt=1, status=200 |
| Request 503 | One GET 503 | Attempt=1, technical error=1 |
| 503 then 200 | One retry | Attempts=2, logical=1 success |
| 503 x3 exhausted | maxAttempts=3 | Attempts=3, logical failure=1 |
| 429 + Retry-After | Wait then retry | 429 count + retry/backoff timing |
| HTTP 400 | Invalid request | Exact HTTP status, classified per policy |
| HTTP 404 Inventory | SKU does not exist | Not automatically treated as server outage |
| HTTP 404 Payment | Charge does not exist | Payment-specific mapping |
| TLS PKIX failure | Invalid certificate | IO/TLS failure; no fake 503 status |
| DNS failure | Unknown hostname | `IO_ERROR`, no HTTP response |
| Pool acquire timeout | All leases busy | Distinguished as queue error |
| Response read timeout | Slow body | Latency duration/failure at right boundary |
| Slow streaming body | Fast headers, slow body | Distinguish TTFB/full transfer |
| Cancellation | Caller aborts | Logical cancellation, no phantom HTTP status |
| Breaker OPEN | Ten rejected calls | Logical rejected=10, HTTP attempts=0 |
| Bulkhead reject | Concurrency cap hit | Rejected operation tracked separately |
| Pagination empty middle | Empty page + next | HTTP page count increases, not EOF |
| Pagination maxPages | Guard abort | Logical incomplete, no extra attempt |
| Fan-out 10 calls | Checkout → 10 GETs | 10 attempts, 1 checkout |
| Retry layering | 3x in multiple layers | Test actual request count cap |
| Multiple WebClient subscriptions | 2 independent subscribers | 2 calls, no shared `Timer.Sample` |
| Mono created not subscribed | No HTTP yet | No completed operation metric |
| 200 + business error | code=TOKEN_EXPIRED | HTTP 200, logical business/auth error |
| 200 + invalid JSON | Decoder throws | HTTP exchange vs. logical decode failure |
| 204 / empty body | No content | Contract specific, not fake timeout |
| Huge response entity | Body > size cap | Error with bounded memory |
| Retry after user logout | Session expired mid-job | No cross-user token fallback |
| High-cardinality URLs | 10k dynamic orderIds | Tags stay route-templated |
| Dynamic hostname SSRF | Attacker-controlled next URL | Outbound request blocked, labels bounded |
| Raw secret redaction | Authorization/Cookie/cursor present | No metric/log/trace exposure |
| Metrics process restart | Counter resets | `rate`/`increase` handles reset |
| Histogram no samples | No traffic | No misleading healthy p99 |
| Two application replicas | Summed histogram buckets | Aggregate p95 correctly |
| Client-side quantiles only | p95 per instance | Never average quantiles |
| Prometheus absent | Exporter disabled | Alert/diagnose no data |
| Scrape stale | Instance gone | No fabricated zero results |
| HTTP/2 multiplex | Multiple streams one connection | In-flight/request counters stay meaningful |

### 28.1. Testing “Exactly Once” Matters More Than Pretty Metric Names

A custom interceptor might increment a Counter before the request and an error handler might increment it again on 503. If a query sums “requests” from both, the failure branch is double-counted. Test against **actual network request counts** from a mock server and check that the sum of mutually exclusive result series equals total events.

### 28.2. Testing Histogram Aggregation

If two instances export classic histograms, sum `_bucket` by `le` before computing quantiles. Never average each instance's p95. Test with skewed sample populations to catch errors; e.g., instance A has 10,000 fast calls and instance B has 10 slow calls — the arithmetic mean of the two p95 values is not the overall p95.

### 28.3. Testing with Spring Auto-Configured Builders

Spring Boot 3.3 instrumentation relies on using the auto-customized builder. An integration test should confirm:

- The client is built via the Spring-injected `RestClient.Builder`/`WebClient.Builder`.
- The `http.client.requests` meter appears after a request.
- `client.name`, `uri` template, `status`, and `outcome` are accurate.
- No-response errors receive the appropriate sentinel.
- Histogram buckets are generated when properly configured.
- No manual duplicate meters exist for the same attempt.
- Dynamic URI paths do not create 10,000 distinct series.

## 29. Operational Checklist Before Publishing Outbound Metrics to Dashboards

- [ ] Distinguished inbound, HTTP attempt, logical outbound operation, and batch job.
- [ ] Documented the measurement boundary of every Timer.
- [ ] Tracked request count and req/s per downstream.
- [ ] Did not use a Gauge instead of a Counter to compute request rate.
- [ ] Distinguished 5xx, 429, `IO_ERROR`, and 4xx according to contract.
- [ ] Did not double-add exceptions and HTTP statuses into the numerator.
- [ ] Technical failure ratio and logical failure ratio use consistent denominators.
- [ ] Business declines and HTTP 200 errors have dedicated appropriate metrics.
- [ ] p50/p95/p99 are computed from histograms with verified buckets.
- [ ] Did not average p95/p99 across instances or downstreams.
- [ ] Histogram quantile results have consistent seconds/ms units.
- [ ] Sample count and time window are displayed alongside p99.
- [ ] Did not assume “no data = 0 latency / 0% error”.
- [ ] URI is a route template or allowlisted operation name.
- [ ] Downstream label is a logical service from trusted configuration.
- [ ] No `userId`/`orderId`/`tenantId`/cursor/session in metric labels.
- [ ] Did not log Authorization, Cookie, Set-Cookie, private keys, or PII.
- [ ] Prometheus/Actuator endpoints are secured via network/auth/TLS.
- [ ] Histograms are enabled selectively with appropriate min/max/SLO buckets.
- [ ] Estimated cost/cardinality and monitored scrape size.
- [ ] RestClient/WebClient use auto-configured builders or proper `ObservationRegistry`.
- [ ] Direct JDK HttpClient calls have explicit manual/agent instrumentation.
- [ ] Connection pool pending/leased and bulkhead/retry metrics exist where needed.
- [ ] Circuit-breaker rejections are not miscounted as HTTP attempts.
- [ ] Cancellations/deadline errors are clearly classified.
- [ ] Streaming body duration is separated from time-to-headers when needed.
- [ ] Pagination/fan-out have separate operation-level and attempt-level metrics.
- [ ] POST Payment unknown outcomes are not recorded as declines or blindly retried.
- [ ] Test 503→200 measures two attempts and one logical success.
- [ ] Test OPEN breaker measures zero HTTP requests while logical rejects increase.
- [ ] Test JSON 200 business error and no-response transport error.
- [ ] Tested PromQL queries against actual exporter names/labels.
- [ ] Per-downstream dashboard shows volume, errors, and p50/p95/p99 over the same window.
- [ ] Alerts/SLOs have burn-rate policies and low-traffic handling.
- [ ] Runbook exists for investigating p99, timeouts, retries, and pool saturation.
- [ ] Re-verify measurement boundaries when upgrading Spring/Micrometer/HTTP engines.

## 30. Anti-Patterns and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Watching only “All HTTP client p95” | Hides downstream disparities | Group by destination/operation |
| Equating attempts with logical calls | Retries distort rate/error | Separate metrics/semantics |
| Counting only HTTP 5xx as errors | Misses DNS/TLS/reset failures | Full technical error taxonomy |
| Counting all HTTP 4xx as upstream outage | Mixes in caller errors | Policy per operation |
| Treating HTTP 200 as always business success | Misses error envelopes | Logical result validation |
| Incrementing Counter on 503 retry and also on caught exception | Double-counting | Exactly-once completion record |
| Measuring Mono at construction time | Fake microsecond latency | Measure subscription→terminal |
| Not measuring cancellations | Misses slow/aborted events | `doFinally` / cancellation policy |
| Measuring request without measuring body stream | Artificially low p99 on downloads | Full consumption timer |
| Deriving p99 from average duration | No tail visibility | Histogram buckets |
| Averaging p95 across services | Mathematically invalid | Sum histogram buckets then quantile |
| Dropping `le` during aggregation | Incorrect `histogram_quantile` | Group by `le` |
| Enabling histograms on all labels | High cardinality/cost | Budget histograms on SLO-critical meters |
| Using raw URL/orderId as label | Massive time-series count, data leak | URI templates, low-cardinality tags |
| Using exception message as label | High cardinality + PII | Enum `error_kind` |
| Confusing seconds vs. ms units | SLO alerts off by 1000x | Explicit naming/units/tests |
| Treating 0 attempts as healthy | Breaker may be OPEN | Logical rejects/no-traffic alerts |
| Omitting retry attempt counts | Hard to explain p99 | Retry count/backoff metric |
| Omitting pool pending counts | Blind to local queueing | Connector-specific pool metrics |
| Turning timeouts into fake HTTP 504 | Misclassifies layer | `IO_ERROR` vs. HTTP status 504 |
| Measuring only successful requests | Tail looks “clean” during timeout spikes | Measure all attempts and split errors |
| Tracking 503 count without denominator | Error count lacks context | Ratio over same window |
| Using sampled spans as SLO counts | Sampling bias | Counter/Timer over all eligible events |
| Putting auth token in trace tags | Credential leakage | Redaction and scoped metadata |
| Exposing Prometheus endpoint publicly | Leaks topology/traffic | Network/auth/TLS protection |
| Skipping tests after changing request factory | Lost instrumentation | Contract/metrics integration tests |
| Reusing same metric name for different durations | Queries sum apples and oranges | Distinct names/boundary definitions |
| Dashboarding p99 over 3 samples | Unreliable conclusions | Sample count, longer window |

## 31. Self-Check Questions

1. What are the three RED signals for outbound HTTP?
2. Why does the inbound checkout request count not equal outbound calls?
3. How many attempts does a logical call retrying 503, 503, 200 make?
4. In that example, how do attempt error rate and logical error rate differ?
5. Why can a Timer count serve as a request count without adding another Counter?
6. How do counter resets after a process restart affect req/s calculations?
7. How do `rate(counter[5m])` and `increase(counter[1h])` differ?
8. Why should you not use a Gauge to compute request rate?
9. Which network failure types does HTTP 5xx ratio miss?
10. Should HTTP 429 be included in the technical failure numerator?
11. Is an HTTP 404 from Inventory always a dependency outage?
12. Can HTTP 200 contain a business failure? Give an example.
13. Should a failure occurring before an HTTP response fabricate status 503?
14. If a circuit breaker is OPEN, does a drop in HTTP request rate mean the system is healthier?
15. How does the measurement boundary of an HTTP client Timer differ from a logical operation Timer?
16. What are p50, p95, and p99 under nearest-rank?
17. Why does a low p50 with a high p99 still degrade user experience?
18. Why should p99 be displayed alongside sample count and time window?
19. Can the p95 values of two services be arithmetically averaged?
20. How does a percentile histogram differ from client-side percentiles?
21. What role does the `le` label play in a classic Prometheus histogram?
22. Why must buckets be summed across instances before computing a quantile?
23. Do Prometheus Timer durations typically export in seconds or ms?
24. What Prometheus series does the Micrometer name `http.client.requests` usually produce?
25. Where does Spring HTTP client observation typically derive `client.name` from?
26. Why should you maintain a logical downstream label in addition to the actual hostname?
27. Which labels cause cardinality explosion or leak secrets?
28. What is the cost of enabling histograms across all HTTP clients?
29. Through which builders does Spring Boot 3.3 instrument `RestClient`/`WebClient`?
30. What can happen if you manually call `RestClient.create()` without an observation registry?
31. With direct JDK `HttpClient`, how do you measure attempts?
32. With `Mono<T>`, is measuring with `Timer.Sample` at method return accurate?
33. How must `doFinally` handle cancellation to avoid double counting?
34. Why can success-only p95 look artificially low when timeouts spike?
35. When streaming, does time-to-headers reflect full transfer duration?
36. How many logical job operations correspond to 200 paginated pages?
37. Is retry count always equal to HTTP attempts minus logical count?
38. What kind of latency does rising pool acquire pending explain?
39. How does HTTP/2 multiplexing affect interpreting socket counts?
40. Why should sampled tracing spans not replace exact SLO request counts?
41. Why must `http.url` in traces be redacted when query tokens are present?
42. Does `clamp_min` automatically solve no-traffic or missing-series conditions?
43. What is the drawback of alerting on 5m p99 for a service with 2 requests/minute?
44. Why must a Payment timeout be reported as an unknown outcome?
45. What panels does a good per-downstream dashboard need?

## 32. Official Documentation and Related Standards

The resources below apply when working with **Java 21, Spring Framework 6.1, Spring Boot 3.3, and Micrometer**. They describe library mechanisms; metric naming, labels, SLOs, and timeouts in production applications must be verified at runtime.

- **Spring Boot 3.3 — Metrics:** [Spring Boot 3.3 Actuator Metrics](https://docs.spring.io/spring-boot/3.3/reference/actuator/metrics.html). HTTP client observations for RestTemplate, RestClient, WebClient; builder auto-configuration, the `http.client.requests` metric, and distribution settings.
- **Spring Boot 3.3 — Application Properties:** [Common Application Properties](https://docs.spring.io/spring-boot/3.3/appendix/application-properties/). Keys for `management.metrics.distribution.percentiles-histogram`, `minimum/maximum-expected-value`, `slo`, and endpoint controls.
- **Spring Framework — Observability Support:** [Spring Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html). Low-cardinality labels `method`, `uri`, `client.name`, `status`, `outcome`, `error`.
- **Spring Framework 6.1 — RestClient.Builder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html). `observationRegistry`, `observationConvention`, `clone`.
- **Spring Framework 6.1 — WebClient.Builder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html). Configuring `ObservationRegistry` and conventions.
- **Micrometer — Histograms and Percentiles:** [Micrometer reference](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html). `publishPercentileHistogram`, `publishPercentiles`, `serviceLevelObjectives`, histogram aggregation.
- **Micrometer — Timers:** [Micrometer Timer reference](https://docs.micrometer.io/micrometer/reference/concepts/timers.html). `Timer.Sample`, `count`, `totalTime`, and duration recording.
- **Prometheus — Querying Functions:** [Prometheus histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile). Classic vs. native histograms, `le`, aggregation, and bucket interpolation.
- **Prometheus — Histograms and Summaries:** [Prometheus practices](https://prometheus.io/docs/practices/histograms/). Limitations of quantile aggregation.
- **Grafana — Prometheus query editor:** [Grafana docs](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/). Queries, panels, rates, and histogram p95.
- **Java SE 21 HTTP client:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html). HTTP `send`/`sendAsync`, body lifecycle, and request timeout semantics.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110). HTTP status codes, method semantics, 429/503, and `Retry-After` in context.
- **W3C Trace Context:** [W3C Trace Context](https://www.w3.org/TR/trace-context/). `traceparent`/`tracestate` propagation requiring trust-boundary and privacy review.

**Application note:** The metrics/PromQL examples use Prometheus classic histograms and Spring 6.1/Boot 3.3 conventions. No Gradle/test commands or STEP 6 specialist QA were executed during the writing of this lesson. Before copying code into production, verify the request factory, `ObservationRegistry`, classifiers, actual labels, histogram buckets, exporter, auth/TLS/pool policies, and measurement boundaries of the HTTP client in use.

**Key takeaway:** **To measure request count, error rate, and p50/p95/p99 by target system, you must define the measurement layer and denominator accurately.** HTTP attempts differ from logical calls; 503→200 after a retry generates two attempts yet can be a single logical success. Monitor Spring Boot 3.3's `http.client.requests` and add logical-operation metrics where needed, attaching low-cardinality `downstream`/`operation` tags without raw URLs, `userId`, cursors, or tokens. To aggregate p50/p95/p99 across instances, export **histogram buckets**, run `sum by (le, client_name)`, and apply `histogram_quantile` rather than averaging individual percentiles. Examine latency alongside sample counts, errors, retries, circuit-breaker rejections, pool pressure, and redacted traces/logs; always distinguish zero HTTP traffic from a healthy dependency. That way, dashboards do not merely look clean—they **pinpoint the exact target system causing errors or latency and identify the root cause for safe remediation**.
