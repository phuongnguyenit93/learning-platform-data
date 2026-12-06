# Measuring Throughput, Error Rate, Saturation, and p95/p99 Latency

## 1. What Questions Must REST API Observability Answer?

A `GET /api/orders/{id}` endpoint still answers most requests, yet users complain it is "occasionally very slow." The dashboard shows **95 ms average latency** and ~35% CPU, so the ops team concludes the service is healthy. In reality, 1% of requests may stall for seconds waiting on a database pool connection—the system is approaching saturation during peak hours.

To spot and explain this behavior, observe at least four signals:

1. **Throughput**: how many requests/second is the system serving?
2. **Error rate**: what share of requests fail against the API contract and service objectives?
3. **Saturation**: which resource is full or nearing exhaustion, forcing requests to queue or fail?
4. **Latency p95/p99**: is the tail of the response-time distribution unusually slow?

This applies the *four golden signals* (latency, traffic, errors, saturation), closely aligned with **RED** (*Rate, Errors, Duration*) at the request layer and **USE** (*Utilization, Saturation, Errors*) at the resource layer. No single number proves an API is healthy: high throughput can coincide with surging errors; low error rates can mask a circuit breaker shedding traffic early; low CPU can accompany an exhausted DB connection pool.

This lesson belongs to the **Observability** chapter of module **INTEGRATION_API_REST**: designing REST APIs around resources, URIs, HTTP methods/status codes, data contracts, pagination, caching, idempotency, OpenAPI, authN/authZ, error handling, and Java/Spring testing. Observability exists to **verify user HTTP experience and system health**, never to "fix" metrics by arbitrarily changing REST semantics.

**After this lesson, you can:** distinguish definitions and denominators across signals; design tags and control cardinality; record histograms and compute p95/p99; implement Micrometer + Spring Boot Actuator/Prometheus; write PromQL queries and SLO/saturation alerts; test instrumentation, secure metrics endpoints, and diagnose incidents under load.

### 1.1. Where a Request Can Stall Along Its Path

```mermaid
flowchart LR
    U[API consumer] --> G[Gateway]
    G --> A[Spring REST API]
    A --> P[Thread / connection pool]
    P --> D[(Database)]
    A --> E[External HTTP client]
    E --> X[Inventory API]
    A --> R[HTTP response]
    R --> U
```

A request can queue at the gateway, wait for a worker thread, wait for a DB connection, execute SQL, call an upstream service, serialize JSON, and stream the body. Consequently, **server-side latency**, **outbound-call latency**, and **user-perceived latency** are distinct measurements. Never add per-step p99s linearly to estimate end-to-end p99, because percentiles do not add linearly.

## 2. The Four Signals: Definitions, Units, and Limits

| Signal | Example Metric or Measurement | Direct Question |
| --- | --- | --- |
| **Throughput / traffic** | Requests/s on `GET /api/orders/{id}` | How much traffic is the API receiving/handling, and on which routes? |
| **Error rate** | Failed requests / all eligible requests | How many requests failed the API's commitments? |
| **Saturation** | Active connections / max, pending requests, rejected calls | Is a resource full or forming a queue? |
| **Latency** | Duration histogram, p50/p95/p99, SLO buckets | What share of requests finish within target thresholds? |

**Align conventions before reading dashboards:** specify measurement point, units, time window, included routes, HTTP methods, excluded traffic, which status codes count as errors, and how canceled/timed-out requests are handled. Two dashboards labeled "error rate"—one counting all `4xx` and one counting only `5xx`—cannot be compared directly.

### 2.1. Throughput: Completion Rate Is Not Total Demand

A **counter** increments whenever an HTTP request is recorded. Throughput is usually calculated as the **rate of change of that counter over time**:

\[
\text{request rate (req/s)} \approx \frac{\Delta \text{completed requests}}{\Delta t}.
\]

For instance, 12,000 requests recorded over 5 minutes equals `12000 / 300 = 40 req/s` average throughput. That figure **does not reveal** how many requests are queued or how many clients timed out and gave up. Measuring only at the app misses requests rejected earlier at the gateway; tracking both ingress and app exposes the gap.

Counters are **monotonic within a process lifetime** and reset to 0 on restarts. In Prometheus, use `rate()` or `increase()` rather than subtracting `sum(counter)` manually across restarts. Slice throughput by route/operation as well as cluster total; a surge on one expensive route matters far more than a flat cluster average.

### 2.2. Error Rate: "Error" Must Be a Deliberate Definition

A common operational formula is:

\[
\text{5xx rate}=\frac{\text{HTTP responses 5xx}}{\text{all eligible HTTP responses}}.
\]

However, **5xx rate does not always equal business failure rate**. On `GET /api/orders/{id}`, `404` can be valid for a nonexistent ID; on order creation, `409 Conflict` can reflect legitimate concurrency. Conversely, returning `200` with `{"success":false}` on a system error keeps 5xx metrics green while users fail—fix that contract too.

Track separately:

- **HTTP 5xx**: server- or gateway-side failures within the measured boundary.
- **HTTP 429**: quota throttling; not automatically "broken server," yet degrades client success and signals saturation.
- **HTTP 401/403**: authN/authZ rejections; typically excluded from availability SLIs for invalid traffic, yet monitored separately for security anomalies.
- **Business outcomes**: failed payments, rejected reservations, or accepted orders that later fail; measure per **business intent** when SLOs govern operation success beyond one HTTP hop.

Your choice of **denominator** is critical: excluding valid `404`s from the denominator while keeping `5xx` in the numerator changes the metric's meaning—document it in the SLI spec. Above all, never compute `100% - 5xx rate` and call it user availability if gateway timeouts, client cancellations, and async jobs are outside what you measure.

### 2.3. Saturation: Signals of Queueing and Rejection

**Utilization** measures what percentage of a resource is busy; **saturation** indicates **demand exceeds capacity**, manifesting as backlogs, pool acquisition waits, or rejected work. 40% CPU does not rule out **100% DB pool saturation**, outbound client pool exhaustion, full executor queues, file descriptor limits, or rate-limiter saturation.

Useful paired signals:

| Resource | Utilization | Saturation / Consequence |
| --- | --- | --- |
| HikariCP | Active connections / max connections | Pending connections, acquire latency, timeouts |
| Servlet executor | Busy threads / max threads | Pending queue, rejected tasks, request wait |
| HTTP client pool | Leased connections / limit | Pending acquire, timeouts, retries |
| Circuit breaker / bulkhead | In-flight calls / permits | Rejected calls, not-permitted calls |
| Database | CPU/I/O, active sessions | Lock waits, slow queries, deadlocks |
| Streaming / SSE | Active subscriptions | Pending send buffers, disconnects, exhaustion |

**No universal 80% threshold fits every system.** A pool at 90% with zero queueing and stable latency may still have headroom; a dependency at 50% busy behind a single-threaded lock can already be severely saturated. Combine utilization, queue/rejection counts, and tail latency before changing capacity.

### 2.4. Latency: Measured Where, Starting and Ending When?

An HTTP server timer typically measures from when instrumentation starts handling the request until the framework considers the response complete. Verify exact behavior for **Servlet async, streaming, exceptions, and client disconnects** on your stack and version. Proxy/CDN, server request, and database metrics do **not** share identical boundaries.

For REST APIs, track at least:

- **Inbound**: caller-facing latency at the gateway or API layer.
- **Outbound**: `RestClient`/`WebClient` latency to dependencies.
- **Internal**: DB acquire/query/transaction time, executor queueing, and serialization when observable.

Do not add a manual timer around every HTTP endpoint if Spring Boot already records `http.server.requests`: you risk creating **two conflicting definitions**. Reserve custom timers for **specific business segments or dependencies** with clear names and documentation.

## 3. p95 and p99 Latency: Seeing the Distribution, Not Just the Mean

### 3.1. Reading a Percentile Properly

Sort 100 request durations from fastest to slowest:

- 95 requests complete in **100 ms or less**.
- 4 requests take **700 ms**.
- 1 request takes **3,000 ms**.

Under *nearest-rank* on 100 samples, **p95 is the 95th value** (≤100 ms), **p99 is the 99th value** (700 ms), and **max is 3,000 ms**. The mean can look comfortable while users in the tail suffer multi-second waits.

Libraries may use interpolation or estimation algorithms, so exact numbers can differ slightly from raw ranks. The essence: p95 is the threshold roughly 95% of observations do not exceed; p99 is the threshold for roughly 99%. **p99 is not the speed of the slowest 99% of requests**, nor is it the maximum.

| Metric | Interpretation | Limitation |
| --- | --- | --- |
| Mean | Total duration / request count | Skewed by outliers; hides distribution shape |
| p50 | Half of requests are no slower than this | Conceals tail latency |
| p95 | Roughly 5% of requests are slower | Requires sufficient samples and clear scope |
| p99 | Roughly 1% of requests are slower | Very noisy when a window has few requests |
| Max | Slowest single observed call | Does not reflect frequency |

If a route sees only **20 requests in 5 minutes**, p99 effectively tracks the slowest single request with huge variance; never wire rigid p99 alerts without considering **sample count**, volume, and window length. Conversely, at 10,000 req/s, the slowest 1% still affects ~100 req/s—huge user impact.

### 3.2. Histograms, Buckets, and Aggregation

A Micrometer **Timer** tracks `count`, `totalTime`, and optionally exports histograms. In Prometheus **classic histograms**, cumulative series appear as `_bucket{le="..."}`, `_sum`, and `_count`:

```text
http_server_requests_seconds_bucket{uri="/api/orders/{id}",le="0.1"}  8500
http_server_requests_seconds_bucket{uri="/api/orders/{id}",le="0.3"}  9400
http_server_requests_seconds_bucket{uri="/api/orders/{id}",le="1.0"}  9900
http_server_requests_seconds_bucket{uri="/api/orders/{id}",le="+Inf"} 10000
http_server_requests_seconds_count{uri="/api/orders/{id}"}           10000
```

These numbers are **illustrative** for a compatible snapshot/window, not a full Prometheus label set. Bucket `le="0.3"` counts **every** observation ≤ 0.3 seconds; buckets are cumulative, so never sum them to get total requests. `+Inf` covers all observations and normally equals `_count`.

Prometheus estimates p95/p99 using `histogram_quantile(...)` over **bucket increase rates**, returning values in **seconds**. Accuracy depends on bucket placement and linear interpolation, so choose SLO/histogram buckets suited to your real latency profile.

**Major mistake:** computing p99 per pod and averaging across pods. Quantiles **do not add or average linearly**: if Pod A serves 100,000 requests and Pod B serves 20, weighting their p99s equally is meaningless. To compute service-wide p99, **sum histogram buckets by `le` first**, then compute the quantile. Client-side Prometheus Summary quantiles lack that aggregatability; histograms aggregate cleanly across request counts.

### 3.3. Fast Successes Must Not Mask Slow Errors—Or Fast Failures

Slice p95/p99 by **route template, method, and status/outcome group** once traffic is sufficient. If 98% of `200` requests are fast while 2% fail fast with `503` after a circuit breaker opens, aggregate p99 can actually **drop**—latency looks better while availability gets worse. Always read tail latency **alongside error rate, throughput, and rejected calls**.

Never use dynamic URIs like `/api/orders/ord-123` as labels; group by route template `/api/orders/{id}`. Distinct routes (`GET` lookup vs. `POST` export) need separate SLOs rather than one global p99.

## 4. Building the Pipeline with Spring Boot Actuator + Micrometer + Prometheus

With **Java 17+ and Spring Boot 3.x**, `spring-boot-starter-actuator` and `micrometer-registry-prometheus` instrument HTTP server traffic. In Spring MVC, standard instrumentation typically records a timer logically named **`http.server.requests`** with labels such as `method`, `uri` (route template), `status`, `outcome`, and `exception`. In the Prometheus registry, names commonly normalize to `http_server_requests_seconds_count`, `_sum`, and `_bucket` when histograms are enabled.

**Never hardcode version assumptions:** Spring Framework/Boot, Micrometer, Prometheus registry, and OpenTelemetry bridges can alter naming, attributes, or export formats. Inspect `/actuator/metrics` and `/actuator/prometheus` in your actual running build before writing durable alerts.

### 4.1. Dependencies and Configuration

Maven example for a project using Spring Web MVC and Spring Security:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Use Spring Boot's BOM/dependency management to align versions. Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,1s,3s
```

This enables histograms and defines target latency boundaries; it **does not** force the server to "always finish in 300 ms." Enabling histograms across many metrics and labels expands time series and storage, so monitor cardinality and retention. Some versions/exporters use native histograms or expose buckets differently; the queries in Section 5 assume **classic `_bucket` series** exist.

Exposing `health` and `prometheus` over web **does not mean opening them to the Internet**. Restrict network access, authentication, and authorization as designed in Section 8. This snippet is an **illustrative fragment** to combine with management ports, security filters, and your infrastructure's ServiceMonitor/scrape config.

### 4.2. Checking HTTP and Raw Metrics

Sample business call:

```http
GET /api/orders/ord-42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <synthetic-valid-token>
Accept: application/json
```

Valid response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord-42","status":"CREATED"}
```

After traffic runs, scrape the monitoring endpoint using an **authorized channel/identity**:

```bash
curl --fail --header "Authorization: Bearer ${METRICS_TEST_TOKEN}" \
  https://orders-metrics.example.test/actuator/prometheus
```

`METRICS_TEST_TOKEN` belongs to a monitoring test identity—never reuse a customer bearer token to scrape metrics. The URL is illustrative. Expected output shape (exact counts will vary):

```text
# HELP http_server_requests_seconds ...
http_server_requests_seconds_bucket{application="orders-api",
  method="GET",uri="/api/orders/{id}",status="200",le="0.3"} 42
http_server_requests_seconds_count{application="orders-api",
  method="GET",uri="/api/orders/{id}",status="200"} 44
```

Lines above are **wrapped for readability**; real Prometheus exposition places each metric sample on **one line** with all its labels, alongside additional labels and buckets.

### 4.3. Inbound, Outbound, and Tracing Are Distinct

When the server slows down, inspect outbound HTTP client timings to Inventory/Payment plus DB connection acquire and query durations. Spring Boot/Micrometer Observation instruments `RestClient`/`WebClient` when built from **auto-configured builders**; manually instantiated clients (`new`) are not guaranteed to carry observations, tracing, or context propagation.

Traces (`traceparent`, span trees) show where **one specific request** spent time; metrics quantify **how many requests** are affected; logs with correlation IDs explain failures. Never use sampled traces alone to compute exact request rates or SLOs without sampling correction; full-coverage counters/timers are suited for that.

## 5. PromQL: Turning Raw Metrics into Operational Answers

Examples below assume **classic Prometheus histograms** and exact labels `application="orders-api"`, `uri="/api/orders/{id}"`, `method="GET"` verified in your output. A `[5m]` window suits short-term dashboards, though you must tune windows to scrape interval, traffic rate, and desired detection speed—5 minutes is not mandatory.

### 5.1. Throughput by Endpoint

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",
    uri="/api/orders/{id}",
    method="GET"
  }[5m])
)
```

Result units are **requests/second**, summed across pods/instances and statuses. When computing total API throughput without filtering `uri`, **exclude health and metrics endpoints** so scrape probes aren't counted as business requests.

To compare multiple routes on one chart, preserve the route template label:

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    application="orders-api",
    uri=~"/api/.*"
  }[5m])
)
```

Spring server counts reflect only requests reaching the app and observed by instrumentation. When a gateway returns `429/502/504` **before forwarding**, those requests never enter Orders' `http.server.requests`; include ingress/gateway metrics for end-user SLIs.

### 5.2. 5xx Error Rate

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",
    uri=~"/api/.*",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      application="orders-api",
      uri=~"/api/.*"
    }[5m])
  ),
  1e-9
)
```

This yields a **ratio between 0 and 1** (multiply by 100 for percentage on dashboards). Numerator and denominator must share **the exact same route, method, environment, and population filters**. `clamp_min` prevents division by zero, yet **no traffic does not mean 100% quality**; explicitly display `no traffic` or require a minimum sample rate so alerts don't misfire.

Track `429` separately:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",
    status="429"
  }[5m])
)
```

If policy defines an error SLI as *good events / eligible events*, encode that exact logic in **recording rules** shared across dashboards, alerts, and SLO reports. Never label every `404/409` a system outage without consulting your REST contract.

### 5.3. Multi-Instance p95/p99

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      uri="/api/orders/{id}",
      method="GET"
    }[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      uri="/api/orders/{id}",
      method="GET"
    }[5m])
  )
)
```

Results are in **seconds** (e.g., `0.42` means 420 ms). `sum by (le)` preserves bucket boundaries while summing across instances and statuses for that route and method. To compare multiple routes simultaneously, use `sum by (le, uri, method)`; for a status-specific SLO, filter status **on the bucket selector too**.

Never query `_bucket` unless histograms are actually enabled, and never compute `avg(http_server_requests_seconds{quantile="0.99"})` across pods. For **Prometheus native histograms**, syntax and storage differ from classic buckets; adjust queries to your deployed registry and server.

### 5.4. Ratio Under the 300 ms Threshold: Often More Stable Than p99

Provided the histogram emits `le="0.3"`:

```promql
sum(rate(http_server_requests_seconds_bucket{
  application="orders-api",
  uri="/api/orders/{id}",
  method="GET",
  le="0.3"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",
    uri="/api/orders/{id}",
    method="GET"
  }[5m])),
  1e-9
)
```

A result of `0.98` means roughly **98% of measured requests finished within 300 ms** across unfiltered statuses. If the objective specifies "98% of **successful** requests under 300 ms," enforce **both status and duration** in the numerator and align the denominator rather than just relabeling the chart. An exact 300 ms SLO bucket must **actually be exported**; if only `le="0.25"` and `le="0.5"` exist, this query cannot directly measure ≤300 ms.

### 5.5. HikariCP Saturation and Waiting Signals

When using HikariCP with Micrometer gauges enabled:

```promql
hikaricp_connections_active{pool="HikariPool-1"}
/
clamp_min(hikaricp_connections_max{pool="HikariPool-1"}, 1)
```

```promql
hikaricp_connections_pending{pool="HikariPool-1"}
```

Both queries are **per instance/pool**—never sum `active` across pods and divide by a single pod's `max`. Actual pool names vary and include labels like `application` and `instance`. High `active/max` combined with rising `pending` and elevated SQL latency signals connection exhaustion. You can also track `hikaricp_connections_timeout_total` if exported by your registry version; **always verify real metric names and labels**.

Good alerts rarely fire on `active/max > 0.8` alone; combine **pending > 0 sustained over minutes**, **rising p95 latency**, and **5xx/timeouts** with a minimum-traffic floor. Evaluate Hikari pools alongside the database itself: raising max pool size in the app can worsen DB contention.

## 6. Java/Spring: Measuring Dependencies and Bulkhead Usage Safely

Spring Boot already tracks inbound HTTP; when an endpoint stalls on `Inventory API` and you want visibility into **outbound calls** and **in-flight/rejection counts**, add a small instrumentation wrapper at the integration boundary. The example uses Java 17, Micrometer, and Spring Framework 6.1+/Boot 3.2+ without faking success when downstreams fail.

### 6.1. A Component Tracking Duration, In-Flight Calls, and Rejections

```java
package example.orders.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

class InventoryCapacityExceeded extends RuntimeException {
    InventoryCapacityExceeded() {
        super("Inventory capacity exhausted");
    }
}

@Component
public final class InventoryCallMeter {
    private final MeterRegistry registry;
    private final Semaphore slots;
    private final AtomicInteger inFlight = new AtomicInteger();
    private final Counter rejected;
    private final int capacity;

    public InventoryCallMeter(
            MeterRegistry registry,
            @Value("${integrations.inventory.max-concurrent:16}")
            int capacity) {
        if (capacity < 1) throw new IllegalArgumentException("capacity");
        this.registry = registry;
        this.capacity = capacity;
        this.slots = new Semaphore(capacity);

        Gauge.builder("integration.inventory.inflight",
                inFlight, AtomicInteger::get)
            .description("Accepted Inventory calls currently running")
            .register(registry);
        Gauge.builder("integration.inventory.capacity",
                this, value -> value.capacity)
            .register(registry);
        rejected = Counter.builder("integration.inventory.rejected")
            .description("Inventory calls rejected before outbound I/O")
            .register(registry);
    }

    public <T> T call(Supplier<T> action) {
        if (!slots.tryAcquire()) {
            rejected.increment();
            throw new InventoryCapacityExceeded();
        }

        inFlight.incrementAndGet();
        Timer.Sample start = Timer.start(registry);
        String outcome = "internal_error";
        try {
            T result = action.get();
            outcome = "ok";
            return result;
        } catch (RestClientResponseException e) {
            // 4xx from downstream is not necessarily a public API business failure.
            outcome = e.getStatusCode().is5xxServerError()
                ? "upstream_5xx" : "upstream_4xx";
            throw e;
        } catch (ResourceAccessException e) {
            outcome = "network_error";
            throw e;
        } finally {
            start.stop(Timer.builder("integration.inventory.duration")
                .description("Duration of accepted Inventory calls")
                .tag("outcome", outcome)
                .register(registry));
            inFlight.decrementAndGet();
            slots.release();
        }
    }
}
```

These measurements have a **clear scope**:

- `integration.inventory.inflight`: **gauge** of currently executing accepted calls; tracks saturation closely though not HTTP client socket queues.
- `integration.inventory.capacity`: **gauge** of configured permits for comparing in-flight vs. capacity alongside rejections.
- `integration.inventory.rejected`: **counter** of calls shed before outbound I/O; **excluded** from the accepted-call duration timer.
- `integration.inventory.duration`: **timer** for accepted calls tagged with a bounded `outcome` (`ok`, `upstream_4xx`, `upstream_5xx`, `network_error`, `internal_error`).

`Semaphore.tryAcquire()` illustrates a fail-fast bulkhead. HTTP policy can map `InventoryCapacityExceeded` to `503 Service Unavailable` with `application/problem+json`—do **not** default to user-quota `429`. If Resilience4j bulkheads are already used, **prefer the bulkhead's built-in metrics** instead of wrapping another semaphore around it or duplicating framework meters.

Example mapping internal overload to HTTP **without exposing pool names or stack traces**:

```java
@RestControllerAdvice
class InventoryCapacityAdvice {
    @ExceptionHandler(InventoryCapacityExceeded.class)
    ResponseEntity<ProblemDetail> overloaded() {
        ProblemDetail error = ProblemDetail.forStatus(503);
        error.setTitle("Temporarily unavailable");
        error.setProperty("code", "DEPENDENCY_CAPACITY_EXHAUSTED");
        return ResponseEntity.status(503)
            .header("Retry-After", "2")
            .header("Cache-Control", "no-store")
            .body(error);
    }
}
```

This snippet assumes Spring Web imports (`@RestControllerAdvice`, `@ExceptionHandler`, `ResponseEntity`, `ProblemDetail`). `Retry-After` is a policy hint, not a guarantee that a retry will succeed. The failure increments both `integration.inventory.rejected` **and** server HTTP `503` when triggered by a public request; those are **two views of one incident**, not two separate user failures to add together.

Every accepted call updates the gauge symmetrically, and `finally` decrements in-flight and releases the permit even on exception. For streaming or async `Mono`/`CompletableFuture`, **do not** copy this synchronous pattern directly: timers and permits must remain active until *complete/error/cancel* signals rather than releasing when the publisher/future is constructed.

### 6.2. Using the Meter in a Spring HTTP Gateway

```java
package example.orders.integration;

import example.orders.observability.InventoryCallMeter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record InventoryView(String sku, int available) {}

@Service
public class InventoryGateway {
    private final RestClient client;
    private final InventoryCallMeter measurements;

    public InventoryGateway(
            RestClient.Builder builder,
            InventoryCallMeter measurements,
            @Value("${integrations.inventory.base-url}") String baseUrl) {
        this.client = builder.baseUrl(baseUrl).build();
        this.measurements = measurements;
    }

    public InventoryView find(String sku) {
        return measurements.call(() -> {
            InventoryView view = client.get()
                .uri("/api/inventory/{sku}", sku)
                .retrieve().body(InventoryView.class);
            if (view == null) throw new IllegalStateException(
                "Inventory returned no body");
            return view;
        });
    }
}
```

Injecting Spring Boot's `RestClient.Builder` allows customizers and observations to apply; `baseUrl` must come from **trusted configuration**, never user-controlled URLs. Configure **connect/read/total timeouts** on the transport and workflow—timers do not enforce deadlines. Enforce service-to-service auth (OAuth scopes/mTLS) per integration policy rather than blindly forwarding user bearer tokens to unauthorized hosts.

**Example boundary:** `InventoryCallMeter` measures **outbound work invoked**, not inbound HTTP requests. If the endpoint is also instrumented by Spring Actuator, the two meters have distinct meanings—**never add their counts** into one traffic total. Never put `sku`, `orderId`, raw URLs, exception messages, or bearer tokens in metric tags. With retries, distinguish per-**attempt** metrics from **logical operation** metrics with separate names; attempt rates can exceed request rates due to retries.

## 7. From Dashboards to SLIs, SLOs, and Actionable Alerts

### 7.1. SLI Is the Measurement; SLO Is the Committed Target

An SLI (*service level indicator*) must define its **population and good events** clearly. Example:

> Over 30 days, at least **99.9%** of valid requests to `GET /api/orders/{id}` do not suffer a service/gateway 5xx; and at least **99% of successful requests** finish within 300 ms measured at ingress.

This is **one illustrative example**, not a default SLO for every API. It pairs two separate targets—availability and latency—each requiring:

- **Measurement point:** ingress or application? Are gateway errors before the app included?
- **Population:** valid traffic only? Are `401/403`, health endpoints, batch jobs, probes, or retries included?
- **Good event:** `2xx`, `3xx`, valid `404`, or approved business outcomes?
- **Window:** rolling 30 days, calendar month, or policy-excluded maintenance?
- **Input integrity:** counters/histograms across all instances, handling scrape gaps and resets?

With a **99.9% good-request** availability SLO, the error budget is **0.1% of eligible requests** in the window. Do not blindly translate that to "43.2 minutes of downtime/month": converting to minutes holds only under time-based uptime definitions or uniform traffic assumptions.

Define **burn rate** as:

\[
\text{burn rate} =
\frac{\text{observed bad-event rate}}{\text{SLO-allowed bad-event rate}}.
\]

For a 99.9% SLO, if 2% of current requests fail, burn rate is `0.02 / 0.001 = 20`: error budget is draining **20 times** faster than sustainable if sustained. Effective alerts use **multiple windows** (short for fast detection, longer to suppress noise), minimum sample floors, and separate alerts for "no traffic / scrape failure."

### 7.2. p95/p99 Are Diagnostic Indicators, Not Always Direct SLOs

An SLO like "99% successful under 300 ms" maps cleanly to a **good-request ratio** from defined buckets/counters. p99 remains vital for spotting tail degradation, yet you should not swap a clearly defined numerator/denominator for an un-sampled p99 number. At low traffic, single-window p99 alerts are noisy; under fail-fast 5xx outages, p99 can drop while availability collapses.

A practical alert suite:

| Alert | Combined Signals | Investigation Action |
| --- | --- | --- |
| **High error-budget burn** | Elevated bad-event ratio across two windows with sufficient volume | Inspect ingress, status codes, recent deploys, dependencies |
| **Tail latency regression** | p95/p99 up, sufficient RPS, slow-event ratio rising | Isolate DB/queries, HTTP clients, queues |
| **Pool saturation** | Active near capacity, pending/timeouts rising | Check slow SQL, connection leaks, long transactions |
| **Overload shedding** | Rising `429/503` and rejected calls | Check per-tenant quotas, bulkheads, circuit breakers |
| **Telemetry gap** | Scrape target down, counters frozen despite ingress traffic | Repair monitoring before declaring the service healthy |

Never create alerts like "page on-call immediately whenever p99 > 500 ms once" without checking cause, duration, and user impact. Attach a **runbook** with owner, route, dashboards, traces, and safe rollback/shedding steps, prioritizing user-facing symptoms over noisy internal metrics.

### 7.3. Throughput Shifts Can Mask Cascading Failures

Distinguish four operational patterns:

1. **RPS up, errors up, saturation up:** traffic surge or overloaded dependency.
2. **RPS down, pending up:** server is stalling and failing to complete requests even as ingress keeps accepting them.
3. **RPS flat, p99 up, CPU low:** inspect DB locks/pools, DNS, downstream I/O, and non-CPU queues.
4. **p99 down, 503/rejections up:** fail-fast circuit breakers or bulkheads are protecting worker threads while API availability degrades.

Align these on a single timeline: ingress attempted RPS, app completed RPS, status breakdown, in-flight calls, pending/active pools, outbound durations, `429/503`, deployments, and retry rates. Never infer causality from mere coincidence; verify with traces, logs, and fault tests.

## 8. Security, Cardinality, and Telemetry Quality

### 8.1. Metrics Endpoints Are Internal Assets

`/actuator/prometheus` reveals route names, service names, error profiles, library stacks, and load patterns; other Actuator endpoints are even more sensitive. Never expose `/actuator/**` publicly just so Prometheus can scrape. Restrict via network policies, TLS/mTLS, or scoped bearer auth for a monitoring identity, exposing only strictly required endpoints.

Illustrative Spring Security chain **dedicated to Prometheus**, assuming OAuth2 Resource Server and another chain guarding business APIs:

```java
package example.orders.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MetricsSecurityConfiguration {
    @Bean
    @Order(1)
    SecurityFilterChain prometheusSecurity(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher(EndpointRequest.to("prometheus"))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("SCOPE_metrics:read"))
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

This is **not** a complete security configuration. Remaining routes need their own **deny-by-default** `SecurityFilterChain`; if management runs on a separate port or context, confirm the security chain and network policy genuinely apply to the management listener. Restrict the monitoring principal's scopes and store its credentials securely; mTLS or sidecar scraping uses different auth mechanisms yet still requires access control.

Security tests to run: anonymous callers cannot read raw metrics (`401/403` per config), a monitoring identity with the proper scope succeeds, ordinary API callers fail, and the public gateway never exposes the endpoint. Never rely on "obscure URLs" to protect Actuator.

### 8.2. Metric Labels: Useful Yet Must Exclude Sensitive Identifiers

**Good low-cardinality labels:** `application`, `environment`, `route template`, `method`, `status`, `outcome`, `dependency`, `region`, and `version` from controlled value sets.

**Dangerous labels:** raw URIs `/orders/ord-<unique>`, `userId`, arbitrary `tenantId`, emails, user IPs, `Authorization`, JWT claims, `Idempotency-Key`, trace IDs, request IDs, SQL text, and exception messages. Even 1,000 users × 100 routes × 5 statuses generates huge series counts before multiplying by pods, methods, and histogram buckets—memory and cost can spiral out of control.

To debug a specific request, use **trace IDs inside traces/logs** with retention and redaction policies; never add trace IDs to Prometheus labels. Multi-tenant telemetry requires datasource-level authorization so unauthorized viewers cannot inspect another tenant's data or traffic. Even generic route names and aggregate counts can be sensitive in financial or healthcare systems; classify and restrict access per organizational policy.

### 8.3. Metrics Need Clear Boundaries and Trustworthy Data

Document these edge conditions in dashboard notes and quality checks:

- **Process restarts / pod replacements:** counters reset; use `rate()`/`increase()` over appropriate time series.
- **Scrape failures:** missing data must never be interpreted as "0 errors."
- **High-cardinality caps:** dropping/coalescing labels can inflate `UNKNOWN` routes—investigate immediately.
- **Client-canceled / streaming requests:** completion-only metrics miss long-running in-flight streams; add gauges or long-task timers where needed.
- **Retries / fan-out:** one inbound request can trigger many downstream attempts; do not treat both counters as the same population.
- **Clock / sampling mismatches:** traces may be sampled and histogram buckets approximate quantiles; avoid comparing figures with incompatible scopes.

W3C `traceparent` is a **correlation signal**, not a credential. Never trust caller-supplied `traceId` or `baggage` for tenant or role identity, and never place sensitive personal data in propagated baggage.

## 9. Testing Measurements: Don't Just Assert HTTP 200

### 9.1. JUnit 5 + `SimpleMeterRegistry`: Success, Error, and In-Flight

Unit-testing instrumentation is easy **without a Prometheus server**. `SimpleMeterRegistry` records counters, gauges, and timers in memory, letting tests assert increments, decrements, and tags across critical paths:

```java
package example.orders.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class InventoryCallMeterTest {
    @Test
    void recordsSuccessfulAndFailedCalls() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            InventoryCallMeter meter = new InventoryCallMeter(registry, 2);

            assertEquals("ok", meter.call(() -> "ok"));
            assertThrows(IllegalStateException.class,
                () -> meter.call(() -> {
                    throw new IllegalStateException("synthetic error");
                }));

            assertEquals(1L, registry.get("integration.inventory.duration")
                .tag("outcome", "ok").timer().count());
            assertEquals(1L, registry.get("integration.inventory.duration")
                .tag("outcome", "internal_error").timer().count());
            assertEquals(0.0, registry.get("integration.inventory.inflight")
                .gauge().value());
        } finally {
            registry.close();
        }
    }

    @Test
    void rejectsAtCapacityAndReleasesPermit() throws Exception {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        try {
            InventoryCallMeter meter = new InventoryCallMeter(registry, 1);
            Future<String> first = executor.submit(() -> meter.call(() -> {
                entered.countDown();
                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test deadline");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return "first-done";
            }));

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertEquals(1.0, registry.get("integration.inventory.inflight")
                .gauge().value());
            assertThrows(InventoryCapacityExceeded.class,
                () -> meter.call(() -> "should-not-run"));
            assertEquals(1.0, registry.get("integration.inventory.rejected")
                .counter().count());

            release.countDown();
            assertEquals("first-done", first.get(2, TimeUnit.SECONDS));
            assertEquals(0.0, registry.get("integration.inventory.inflight")
                .gauge().value());
        } finally {
            release.countDown();
            executor.shutdownNow();
            registry.close();
        }
    }
}
```

The test uses `CountDownLatch` to deterministically hold **one call inside the bulkhead** instead of flaky `Thread.sleep(...)` calls. It verifies the gauge and rejection counter behavior of this component; it does **not** verify HTTP transport, Prometheus histogram buckets, or Spring inbound instrumentation.

### 9.2. Testing HTTP Metrics at the Right Layer

An end-to-end test should:

1. Start Spring Boot on a **real HTTP port** (e.g., `@SpringBootTest(webEnvironment = RANDOM_PORT)`) with test resource-server and metrics exporter config; `MockMvc` does not always exercise the exact same socket lifecycle as a real HTTP server.
2. Send `GET /api/orders/{id}` with a valid test principal to produce `200`, `404`, and a controlled `503`, asserting REST contract status and bodies.
3. Scrape `GET /actuator/prometheus` using the authorized **monitoring identity**; assert counters/buckets carry the route template `uri`, `method`, and `status`, with **no user IDs or order IDs** in labels.
4. Send requests spanning multiple latency buckets and verify buckets are **cumulative, monotonic**, and match `_count`; avoid asserting exact p99 from small samples because quantile interpolation varies by registry.
5. Verify anonymous callers cannot read `/actuator/prometheus` and sensitive endpoints like `/actuator/env` remain unexposed per policy.

Note: a test `MeterRegistry` may already include **framework, management, health-probe, or earlier test traffic**. Isolate contexts, filter by `method`/`uri`/`status`, or assert **count deltas** rather than assuming `count == 1` when traffic is shared.

### 9.3. Load and Fault Tests Linking the Four Signals

Use WireMock/MockWebServer or a dependency stub with controllable delays and timeouts:

| Experiment | Mandatory Verification |
| --- | --- |
| Step up RPS | Throughput, p95/p99, in-flight, and pending gauges move explainably |
| Stub Inventory slower than timeout | Outbound duration/error rate rise; public HTTP returns policy error |
| Small Hikari pool / slow SQL locks | Pending connections rise before CPU saturates; p99 spikes |
| Concurrency exceeds bulkhead | `integration.inventory.rejected` climbs without extra outbound calls |
| 1% of requests delayed by 2 s | Tail latency/histograms expose the tail rather than hiding behind the mean |
| Gateway returns 429 before service | Ingress counter increases while app server count stays flat |
| Dependency 503 trips circuit breaker OPEN | Public HTTP fails fast; falling latency does not mean rising success |
| Pod restarts under load | PromQL `rate()` handles counter resets; targets/instances stay visible |
| Canceled streaming responses | In-flight/long-task gauges clean up per async design |

Never run unauthorized overload tests in production. Use synthetic data, approved workloads, bounded fault durations/traffic, and rollback controls. Good load tests validate **HTTP status, business side effects, and saturation** together—clean metrics must never mask wrong inventory counts or bypassed authorization.

## 10. Incident Analysis: Rising p99 with Low CPU

5-minute incident snapshot:

| Metric | Baseline | During Incident |
| --- | ---: | ---: |
| Ingress traffic | 180 req/s | 320 req/s |
| Orders completed throughput | 178 req/s | 240 req/s |
| HTTP 5xx | 0.2% | 3% |
| GET order p95 | 130 ms | 650 ms |
| GET order p99 | 300 ms | 2,500 ms |
| JVM CPU | 32% | 39% |
| Hikari active / max | 10 / 30 | 30 / 30 |
| Hikari pending | 0 | 85 |
| Inventory call p95 | 90 ms | 100 ms |

**Initial assessment:** the gap between ingress and completed throughput widened, Hikari maxed out with 85 pending waiters, while Inventory p95 barely budged. DB connection acquisition and transaction duration are much stronger suspects than CPU or Inventory. **You cannot confirm the root cause from this table alone**: it could be slow SQL, transactions holding connections too long, lock contention, connection leaks, or a pool config change.

Verification workflow:

1. **Isolate scope:** inspect p99 and errors by route/method/status to distinguish one heavy route from the whole app; correlate against deploy times and traffic spikes.
2. **Find the wait point:** check Hikari pending/acquire times, active/max, DB sessions/locks/slow-query logs, and trace spans of slow requests.
3. **Assess side effects:** confirm write endpoints enforce idempotency and proper transactions; avoid unbounded POST retries when timeouts happen after commit.
4. **Mitigate impact:** cap concurrency, shed non-essential work, roll back regressions, or optimize SQL; raise pool size **only if the DB has spare capacity** and load testing confirms it.
5. **Verify recovery:** pending returns toward 0, p95/p99 and 5xx return within SLO, ingress and completed throughput converge, and keep monitoring post-rollout.

**Never** downgrade an incident merely because response p99 dropped once the server began shedding requests. If 503s climb, keep reporting bad-event counts and error-budget burn.

## 11. Practice Exercises and Suggested Solutions

### 11.1. Exercise 1 — Computing the Four Signals from Raw Data

Over an exact **5-minute** window, an API completes 24,000 valid requests on `GET /api/orders/{id}`. There are 600 `5xx` responses; 120 `429` responses are tracked separately. The latency histogram (seconds) for the **same population** shows:

| Bucket `le` | Cumulative Request Count |
| --- | ---: |
| `0.1` | 5,800 |
| `0.3` | 22,800 |
| `1.0` | 23,760 |
| `+Inf` | 24,000 |

The Hikari pool shows `active=20`, `max=20`, `pending=45` for a significant period. The availability SLO is **99.9% non-5xx requests**.

Calculate: throughput (req/s), 5xx rate, share of requests ≤ 300 ms, share > 1 second, error-budget burn rate at this error rate, and explain why exact p99 cannot be read from the coarse bucket table without knowing the intra-bucket distribution.

**Suggested solution:**

- Throughput = `24,000 / 300 = 80 req/s` average over the window.
- 5xx rate = `600 / 24,000 = 2.5%`; `429` is `0.5%` and is not automatically added to the 5xx SLI.
- Completion within 300 ms = `22,800 / 24,000 = 95%`.
- Share over 1 second = `(24,000 - 23,760) / 24,000 = 1%`.
- Error-budget fraction for 99.9% SLO is `0.1%`; current burn rate = `2.5 / 0.1 = 25×`.
- The buckets indicate p95 lies near **300 ms** and p99 near **1 second** under histogram interpolation, yet cannot confirm exact per-request latencies; configure denser buckets near targets and ensure sufficient samples. Hikari `active/max` at `100%` **plus `pending`** signals saturation needing investigation.

### 11.2. Exercise 2 — Designing Dashboards and Alerts for Three REST Operations

Design a dashboard for:

```text
GET  /api/orders/{id}
POST /api/orders
POST /api/orders/{id}/approve
```

Here `GET` has a 300 ms p95 latency SLO per team convention; order creation POST is idempotent via key; `POST approve` requires functional permissions and an `If-Match` precondition. Decide:

1. Which **throughput/error/latency/saturation** charts does each route need? Should all routes share one combined p99 chart?
2. Which SLIs should include `404`, `409`, `412`, `428`, `429`, `503`; which indicate abuse, conflicts, or outages?
3. When a POST times out after commit and the client retries with the same key, which metrics measure **attempts** vs. **logical operations** without inflating business throughput?
4. Which labels are safe vs. unbounded or leaky? How will you protect `/actuator/prometheus`?
5. Write a PromQL query for GET p99 across all pods and one for Hikari pending; explain why you must verify `_bucket` exists first.

**Solution guidance:** split by route and method rather than mixing read and write latencies. Track HTTP status distributions separately and classify good/bad events per contract: `409/412` can be valid conflicts, `428` missing precondition, `429` quota, `503` unavailable. Use `orders.operations.created_total` for logical commits and `http.server.requests` for attempts instead of assuming every POST creates an order. Labels stay bounded to route template, method, status, and bounded outcome—zero raw IDs, tokens, or keys. Protect metrics via monitoring identity/network policies. p99 uses `histogram_quantile(0.99, sum by (le)(rate(..._bucket[5m])))`; saturation uses `hikaricp_connections_pending` by pool and instance.

### 11.3. Exercise 3 — Testing an Outage Without 5xx Errors

A new release receives 200 req/s with `5xx=0%`, yet returns `200` with `{"status":"PENDING"}` on every payment call while 30% never complete. Explain why HTTP 5xx stays green; design a **business SLI** tracking unique `payment operation` intents reaching terminal states within deadline, paired with outbox backlog and reconciliation lag metrics. Measure over **unique operation IDs** without double-counting retries, and add alerts when `PENDING` past deadline or aged pending counts rise.

## 12. Implementation Checklist and Conclusion

**Pre-release practice checklist:**

- [ ] Measurement point, units, route population, outcomes, denominators, and time windows are documented for all four signals.
- [ ] `http.server.requests` and HTTP client metrics use bounded tags and leak no secrets or PII.
- [ ] Histograms/buckets are configured; p95/p99 **sum buckets before computing quantiles**, never averaging per-pod percentiles.
- [ ] Latency is read alongside throughput, 5xx/429, in-flight calls, and pending/rejected resources.
- [ ] Error SLIs distinguish valid HTTP client/conflict statuses from system failures; async operations add business SLIs.
- [ ] SLO/burn-rate alerts account for minimum traffic, multi-window confirmation, and scrape gaps, with owners and runbooks.
- [ ] `/actuator/prometheus` is scraped only via authorized identities and networks.
- [ ] Unit, integration, load, and fault tests prove metrics increment, decrement, and label properly across success, error, timeout, and rejection paths.
- [ ] Whenever metrics look green while users report errors, inspect gateways, traces, business state, and uninstrumented gaps.

**Conclusion:** throughput shows volume, error rate tracks failures against **explicit definitions**, saturation reveals resource bottlenecks, and p95/p99 expose tail experiences hidden by averages. In Java/Spring REST APIs, measure them with clearly scoped instrumentation, properly aggregated histograms, safe labels, and reliable tests—then tie them to SLOs and business invariants so teams prioritize the right incidents.

### References

- [Spring Boot Actuator – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) – HTTP meters, distribution config, and management endpoints.
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) and [Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) – timers, buckets, and quantile estimation.
- [Prometheus – Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) and [PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) – `rate()`, `histogram_quantile()`, and aggregation.
- [Google SRE Book – Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) – traffic, errors, saturation, and latency.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) and [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457) – HTTP statuses and error representations.
