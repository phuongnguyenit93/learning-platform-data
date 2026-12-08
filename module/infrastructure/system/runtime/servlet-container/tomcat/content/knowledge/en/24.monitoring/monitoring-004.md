# Request Throughput, Latency, and Error Rate

An Apache Tomcat instance can still start successfully, `/health` can return HTTP 200, and the JVM may not be out of memory, yet users are waiting a long time to log in or repeatedly hitting HTTP 503. Conversely, rising CPU is not necessarily an incident: it may simply reflect a legitimate high-traffic campaign. To know whether a Java web service is truly performing well, you must observe at least **request throughput, latency distribution, and error rate**, and correlate them against the capacity of the Connector, thread pool, downstream systems, and proxy hops.

This lesson belongs to the **Monitoring** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. The focus is how to define, measure, aggregate, visualize, and alert on these three metrics in a system running Apache Tomcat, rather than merely reading a number off the Server Status screen. We will combine **JMX MBeans**, **AccessLogValve**, application metrics (Prometheus/OpenTelemetry or equivalent), logs/traces, and the load balancer's perspective. Examples target Tomcat 11.0.x; on other branches, attribute names, units, and counting scopes must be re-verified.

**Core principle:** metrics must have an explicit measurement contract: **where measurement happens, which requests are counted, when timing starts and ends, what units apply, what time window is used, and which labels are permitted**. Without this, dashboards look polished while the numbers are incomparable and easily lead to bad operational decisions.

## 1. Three metrics answer three different questions

### 1.1. Request throughput

**Throughput** is the number of requests completed or received per unit of time, typically expressed as **requests/second (RPS)**. Two definitions must be separated:

- **Arrival rate / offered load:** requests reaching the system boundary, e.g., CDN/LB.
- **Completion rate / served throughput:** requests completed at a given layer, e.g., Tomcat Connector.

When the system is healthy and stable, the two quantities are close. When queues grow, requests are rejected, or clients time out, they can diverge sharply.

### 1.2. Latency

**Latency** is the duration from a start timestamp to an end timestamp—for instance, from when the edge receives an HTTP request until the edge finishes sending the response. Distinguish:

- Client-perceived time (**end-to-end user-perceived latency**).
- Proxy wait/communication time with upstream.
- Request processing time in Tomcat.
- Business logic time calling databases, caches, and services.
- Time to first byte (**TTFB**) vs. time to full response completion.

The same request can legitimately have several different numbers if each measures a different segment.

### 1.3. Error rate

**Error rate** is the proportion of requests failing success criteria out of total eligible requests in the SLI scope. Examples: 5xx ratio, edge timeout rate, or failed payment transaction rate. Not every HTTP 4xx is a system error, and not every HTTP 200 is a successful transaction.

### 1.4. The three metrics must be read together

| Phenomenon | RPS | Latency | Error rate | Investigation hint |
|---|---|---|---|---|
| Traffic grows, service stays healthy | Rising | Near baseline | Stable | Check headroom |
| Queue congestion | Arrivals rise, completions plateau | Rising, especially p95/p99 | May rise later | Thread/executor/DB pool |
| Backend down | Completions drop | May artificially drop due to fewer samples | 502/503 rise at LB | Health and upstream |
| One slow endpoint | Service total barely changes | Endpoint p99 rises | May stay 0 | Group by route |
| Retry storm | Backend RPS rises | Rising | 5xx/timeouts rise | Retries/backoff and downstream |
| Auth errors from bots | RPS rises | May stay low | 401/403 rise | Security, not necessarily an outage |

Never judge a service by a single cluster-wide average.

## 2. Defining measurement scope: client → edge → Tomcat → application

### 2.1. Different measurement checkpoints

```mermaid
flowchart LR
    C[Client] --> E[CDN / WAF]
    E --> L[Load balancer]
    L --> P[Reverse proxy]
    P --> T[Tomcat Connector]
    T --> F[Filter / Servlet]
    F --> D[DB / cache / API]
    D --> F
    F --> T
    T --> P
    P --> L
    L --> C
```

When a client sees a 504 from the gateway, Tomcat may **have never received the request**. When Tomcat returns 500 yet the proxy replaces the response, the public status code may differ from what the application saw. When a client disconnects and retries, the backend may have performed the work even though the client never received the result.

### 2.2. Three viewpoints to deploy

| Measurement point | Counting scope | Strengths | Blind spots |
|---|---|---|---|
| **CDN/LB/edge** | Requests and outcomes closest to users | 502/504, pre-Tomcat rejections, edge end-to-end | Java method/SQL details |
| **Tomcat Connector/AccessLog** | Requests reaching the instance | Connector config, response codes, processing time | Requests blocked at edge, network time before Connector |
| **Application/trace** | Instrumented routes/transactions | Routes, business outcomes, downstream spans | Pre-application failures, TCP/TLS outside Tomcat |

Place **customer-experience SLIs** as close to users as possible (usually the edge), and use Tomcat and application telemetry to diagnose root causes.

### 2.3. Same word “request”, different denominators

A dashboard might count:

- HTTP 200s at the edge in one minute.
- Requests completed on Connector 8080.
- Calls to Controller `GET /orders/{id}`.
- HTTP requests resent by client retries.
- Internal health probes and synthetic checks.
- WebSocket HTTP Upgrade 101.
- HTTP/2 streams over a single TCP connection.

Never divide counts from different sources to form a ratio without aligning the **population**.

### 2.4. Documenting the SLI contract

Example SLI contract:

```text
Service: orders-api
Source: public HTTPS load balancer
Request population: customer HTTP API requests
Exclude: /health/live, /health/ready, internal metrics endpoints
Window: rolling 5m for operations; 28d for SLO
Latency: edge request start -> edge response completion
Availability failure: HTTP 5xx + gateway timeout + selected network failures
Route label: normalized route template, not raw URI
Unit: requests/second, seconds, fraction (0..1)
```

These lines are **illustrative design choices**, not Tomcat defaults. Each organization must decide explicitly whether 429, 499/client aborts, timeouts, cancelled requests, and business 4xx count toward the SLO.

## 3. The math of throughput

### 3.1. From counter to RPS

Suppose a monotonically increasing metric `requests_total` records **completed** requests. Over a time interval:

\[
\mathrm{RPS}=\frac{N(t_2)-N(t_1)}{t_2-t_1}
\]

Example:

```text
12:00:00  requests_total = 120000
12:01:00  requests_total = 126000

Delta       = 6000 completed requests
Time window = 60 seconds
RPS         = 100 requests/second
```

Distinguish **counters** from **gauges**: `requestCount`/`requests_total` is a cumulative counter; `currentThreadsBusy` is a point-in-time gauge. Never apply `rate()` to a thread gauge.

### 3.2. Prometheus `rate()` and `increase()`

Once an exporter exposes a counter:

```promql
# Example metric provided by application/collector:
rate(http_requests_total[5m])

# Requests/second across multiple instances of a service:
sum(rate(http_requests_total{service="orders"}[5m]))

# Request growth over 5 minutes (estimated, handling missing scrapes):
sum(increase(http_requests_total{service="orders"}[5m]))
```

**`http_requests_total` is an illustrative metric name**, not a built-in Tomcat MBean or default metric. Always inspect the actual exporter/instrumentation output.

`rate()` handles counter resets common on process restarts. Per Prometheus documentation, apply `rate()` to **each individual series first**, then `sum()`, so per-instance reset information is not lost.

### 3.3. Average RPS hides spikes

If the first minute sees 20 RPS, the next 10 seconds spike to 3,000 RPS, and traffic then drops, a 15-minute average can mask the burst that caused congestion.

Inspect:

- RPS over short (1–5 minute) and longer (30–60 minute) windows.
- Max arrival rate at appropriate bucket granularity.
- Per node/zone and per route.
- Concurrency, connection backlogs, and rejections during bursts.
- Hourly/daily traffic patterns and special events.

Too short a window can be noisy; too long a window detects incidents too late.

### 3.4. Counting requests or counting users?

`100 RPS` might come from 100 people sending 1 request/second each, or one bot sending 100 requests/second. RPS **does not** equal active users, logins, orders, or business transactions.

Create dedicated business metrics like `orders_created_total` if you need to track completed transactions. Retries can raise RPS without increasing actual orders.

### 3.5. Little's Law — relationship with concurrency

In a stable system with consistent units and measurement boundaries:

\[
L \approx \lambda W
\]

Where:

- `L`: average number of requests inside the system.
- `λ`: completion throughput (requests/second) in steady state.
- `W`: time a request spends in the system (seconds).

For example, serving 200 RPS with a mean time of 0.05 seconds yields average concurrency of roughly **10 requests**. If latency climbs to 0.5 seconds at the same throughput, concurrency rises to roughly **100 requests**.

**Do not apply mechanically** to a congested/unstable system, queues outside the measurement boundary, or WebSocket connections lasting hours. For multi-stage systems, match the scopes of `L` and `W`.

## 4. Latency: choosing the right start and end points

### 4.1. A single request has multiple intervals

```text
t0  Client begins sending request
    |
    +---- DNS/TCP/TLS (if needed)
    |
t1  Edge receives request
    |
    +---- Edge queue, WAF, routing
    |
t2  Tomcat starts processing request
    |
    +---- Filter, Servlet, DB/service calls, response writing
    |
t3  Tomcat commits response / first byte ready
    |
t4  Tomcat finishes processing/response
    |
t5  Edge finishes sending response
    |
t6  Client finishes receiving response
```

Different tools may call a different span in this diagram “latency”:

- Client end-to-end: `t6 - t0`.
- Edge request duration: roughly `t5 - t1`.
- Tomcat processing time: the interval Tomcat measures across request lifecycle.
- Time until response commit: roughly `t3 - t2`.
- A business span: e.g., duration of `OrderService.placeOrder()`.

Never compare a 20 ms JVM method duration directly with a 400 ms 95th percentile client measurement and conclude “the rest is network error”; there are proxy queues, SSL, payload sizes, backpressure, and uninstrumented stages.

### 4.2. TTFB and total latency

**Time to first byte (TTFB)** is useful for rendering/streaming workloads: users may see the first byte quickly yet wait much longer to download the full response.

Example:

```text
Response A: TTFB  20 ms, full response 2500 ms
Response B: TTFB 300 ms, full response  350 ms
```

Response A is fast to the first byte yet much slower to finish. Dashboards covering streaming/downloads need both.

### 4.3. Duration data should use standard units

When building Prometheus histograms, prefer **seconds**:

```text
0.005  = 5 ms
0.050  = 50 ms
0.300  = 300 ms
1.000  = 1 s
```

Tomcat `AccessLogValve`, however, has tokens in **microseconds, milliseconds, and seconds**. When parsing logs into metrics, convert units accurately—for example, `125000 µs = 0.125 s`.

### 4.4. Measuring with a monotonic clock in Java

When instrumenting duration inside a synchronous Servlet, use `System.nanoTime()` rather than wall-clock differences:

```java
long startNanos = System.nanoTime();
try {
    executeRequestWork();
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    double seconds = elapsedNanos / 1_000_000_000.0;

    // Record histogram via a standardized metrics library.
    // Example: requestDuration.record(seconds);
}
```

This **measures a specific code block**, not automatically full HTTP request latency. With async Servlets, this block may finish **before the response actually completes**; instrument the async completion lifecycle or use instrumentation with proper async support.

## 5. Why mean is not enough: p50, p95, and p99

### 5.1. How averages mislead

Suppose 100 requests:

- 99 requests finish in 50 ms.
- 1 request finishes in 5,000 ms.

Mean:

\[
\frac{99\times50 + 1\times5000}{100}=99.5\text{ ms}
\]

A mean near 100 ms sounds fine, yet one user waited **5 seconds**. Latency distributions, especially tail latency, expose this.

### 5.2. What are percentiles?

| Metric | Interpretation |
|---|---|
| p50 | 50% of requests have duration at or below this threshold |
| p90 | 90% of requests have duration at or below this threshold |
| p95 | 95% of requests have duration at or below this threshold |
| p99 | 99% of requests have duration at or below this threshold |
| max | Slowest request in the measured set |
| mean | Total duration / request count |

Percentiles describe a **population of requests in a window**, not a single request. At very low traffic volume, p99 becomes unstable; dashboards should show sample count alongside it.

### 5.3. Never average per-node p95s

Suppose nodes A and B carry different loads. Computing:

```text
(p95_node_A + p95_node_B) / 2
```

**does not** produce the service-wide p95. Percentiles are not linearly additive, because each node has its own distribution and request count.

To obtain service-wide p95, aggregate histogram buckets (or a mergeable statistical distribution structure) first, then compute the percentile after merging.

### 5.4. Histogram vs. Summary

| Measurement method | Strengths | Limitations |
|---|---|---|
| **Classic histogram** | Merge buckets across nodes/routes; compute quantiles in PromQL | Bucket-width approximation error, more time series |
| **Native histogram** | Flexible distribution merging and configurable resolution | Depends on client/collector/backend support |
| **Client-side quantile Summary** | Quantiles over a local window | Cannot merge p95 across multiple instances |
| **Per-request access log** | Exact raw durations for offline analysis | Storage/ingest cost, parsing and PII controls |
| **JMX processingTime/requestCount** | Simple low-overhead mean | Cannot provide p95/p99 |

Verify whether your metrics tooling uses classic or native histograms; PromQL examples in this lesson **explicitly state which type**.

### 5.5. Choosing buckets around SLOs

If the latency SLO is 99% of requests under 300 ms, a classic histogram needs buckets close to `0.300` seconds. Illustrative example:

```text
le=0.010
le=0.025
le=0.050
le=0.100
le=0.200
le=0.300
le=0.500
le=1.000
le=2.500
le=5.000
le=+Inf
```

More buckets increase cardinality and metric storage cost. Pick a range covering actual routes and SLO targets without adding hundreds of unused buckets for tiny precision gains.

## 6. Defining error rate from the user's perspective

### 6.1. HTTP status classes

| Status | General meaning | Counts as service failure? |
|---|---|---|
| 2xx | HTTP success | Usually not, unless payload reports a business failure |
| 3xx | Redirect | Usually not an outage, though redirect loops break UX |
| 400 | Malformed request per contract | Usually excluded from 5xx availability |
| 401 / 403 | Unauthenticated/unauthorized | Usually expected behavior; can be an auth incident if spiking |
| 404 | Resource not found | Can be normal or a routing/deployment error |
| 408 / proxy 499 equivalents | Timeout/client closed | Must be defined by observation point, not treated uniformly |
| 429 | Rate limited | May be working policy or an overloaded service |
| 500 | Unexpected server error | Usually counted as failure |
| 502 / 503 / 504 | Gateway failure, unavailable, timeout | Usually counted as failure at the edge |

`499` is not a standard status emitted by Tomcat; some proxies (such as Nginx) use it in access logs to record client-closed connections. Do not arbitrarily lump 499 into 5xx.

### 6.2. Error rate formula

Using the same request population and same window:

\[
\mathrm{ErrorRate}=\frac{N_{\mathrm{bad}}}{N_{\mathrm{eligible}}}
\]

Example over 5 minutes:

```text
Eligible requests  = 50,000
5xx at public edge = 200
Error rate          = 200 / 50,000 = 0.004 = 0.4%
Success fraction    = 99.6%
```

Never divide 200 CDN errors by 48,000 Tomcat-completed requests and call it a valid ratio: the two counts can differ in scope, retries, and observation points.

### 6.3. 4xx is not automatically a server failure

An authenticated API may legitimately return many 401s to clients lacking tokens. Counting all 4xx toward outage metrics can trigger false pages from bot scans rather than production failures.

Conversely, a spike in 404s right after deployment can indicate broken route mappings or a failed WAR. Track **4xx broken down by status** as operational signals, even if the primary availability SLI only counts selected 5xx errors.

### 6.4. HTTP 200 can still be a business failure

An API returning 200 with payload:

```json
{"ok": false, "errorCode": "PAYMENT_PROVIDER_TIMEOUT"}
```

is HTTP 2xx, yet the transaction failed. For critical flows like ordering/checkout, maintain **business-outcome SLIs**: transaction completion rate, end-to-end flow duration, timeouts, and duplicates.

Do not let an HTTP-status SLI completely replace correctness monitoring.

### 6.5. “Error in Tomcat” differs from “error seen by users”

Example:

```text
Client -> CDN -> Nginx -> Tomcat
          |
          +-> Nginx cannot connect to Tomcat
              -> Client sees 502
              -> Tomcat requestCount does not increase
```

Here `GlobalRequestProcessor.errorCount / requestCount` can be **0** during a severe public outage. Therefore, measure both edge-facing error rates and backend diagnostics.

## 7. Tomcat JMX metrics: understanding GlobalRequestProcessor properly

### 7.1. What numbers does Tomcat expose out of the box?

Tomcat registers JMX MBeans; under the `Catalina` domain, a key group is `GlobalRequestProcessor` per Connector. Names typically resemble:

```text
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
```

This is an **illustrative ObjectName**. Exact names can vary by protocol, port, bind address, version, or configuration. Query existing ObjectNames rather than hardcoding an unverified one.

### 7.2. Key attributes

| JMX Attribute | Data type | Interpretation |
|---|---|---|
| `requestCount` | Counter | Total requests counted by the processor |
| `errorCount` | Counter | Total error responses per Tomcat rules, **not only 5xx** |
| `processingTime` | Duration counter | Cumulative request processing time, used to compute windowed means |
| `maxTime` | Maximum | Highest single request processing time since stats started/reset |
| `bytesReceived` | Counter | Total bytes received |
| `bytesSent` | Counter | Total bytes sent |

Per Tomcat's `org.apache.coyote.RequestInfo` implementation, `errorCount` increments when HTTP response status is **400 or higher**; this is crucial when selecting metrics for availability SLOs.

`RequestGroupInfo` aggregates stats from request processors. Counters can be reset, so rate calculations must handle both restarts and administrative resets.

### 7.3. Using counters to calculate throughput

Suppose on a Connector:

```text
t1: requestCount = 150000
t2: requestCount = 156000
t2 - t1 = 60 seconds
RPS = 6000 / 60 = 100
```

With multiple Connectors, check whether the same traffic can pass through multiple Connectors within the same service. When aggregating, avoid **double counting** (e.g., AJP and HTTP both counting hops of the same path) and separate public-traffic Connectors from admin/health Connectors.

### 7.4. Using processingTime to calculate weighted mean

If `processingTime` accumulates processing duration in **milliseconds** and `requestCount` tracks completed requests:

\[
\mathrm{MeanLatency}_{\mathrm{window}} =
\frac{\Delta\,\mathrm{processingTime}}{\Delta\,\mathrm{requestCount}}
\]

Example:

```text
processingTime delta = 300,000 ms
requestCount delta   = 6,000 requests
mean processing time = 50 ms/request
```

This is the **mean over requests counted by Tomcat in that interval**, not a percentile or client end-to-end duration. When delta count is 0, division is undefined; dashboards should show no-data rather than a fake 0 ms.

If an exporter converts units to seconds, apply the matching formula. Never look at an exporter metric name and multiply/divide by 1,000 without verifying units.

### 7.5. Do not substitute maxTime for p99

`maxTime` is the cumulative maximum since the counter last reset, not the 5-minute p99. One outlier three days ago can keep `maxTime` elevated even though the system is healthy today.

Windowed p95/p99 requires histograms, traces, per-request access logs, or distribution aggregators—you cannot derive quantiles from sum, count, and max.

### 7.6. Do not use errorCount as a 5xx SLO

Because `RequestInfo.errorCount` increments for statuses `>=400`, the ratio:

```text
GlobalRequestProcessor.errorCount / requestCount
```

is the **4xx + 5xx response ratio** in Tomcat's scope and semantics, not the public 5xx ratio. Use status-specific counts from edge/access logs or application metrics for accurate 5xx/availability tracking.

## 8. ThreadPool, Executor, and saturation: related signals

### 8.1. ThreadPool MBeans

Tomcat exposes `ThreadPool` MBeans and Connector data on the Server Status page, which may include:

- `currentThreadCount`.
- `currentThreadsBusy`.
- `maxThreads`.
- `connectionCount` (depending on endpoint and counting method).
- Other NIO/NIO2 or executor metrics.

An example ObjectName might be:

```text
Catalina:type=ThreadPool,name="http-nio-8080"
```

Inspect the live instance to confirm exact names and available attributes.

### 8.2. Why busy threads affect latency

For synchronous requests, a thread can stay busy for the entire Servlet execution. When busy threads hit the ceiling, subsequent requests must wait or be rejected by connection/queue/OS mechanisms.

The Tomcat HTTP Connector Reference documents how `maxThreads`, `maxConnections`, and `acceptCount` relate to request threads, connection limits, and the OS listen queue. Do not treat a single thread metric as proof of where a queue resides.

### 8.3. Executors and virtual threads need separate inspection

If a Connector uses a shared Executor, the Connector's `maxThreads` attribute no longer directly governs the pool as it does with an internal pool; Tomcat may report `-1` over JMX for unused attributes. Some environments use virtual threads.

In those cases, monitor the **actual Executor** and corresponding resource limits rather than concluding `maxThreads=-1` means unlimited or a broken metric.

### 8.4. Saturation does not equal 100% CPU

An instance can saturate when:

- The database connection pool runs out of slots.
- Downstream services time out.
- Executor queues grow long.
- Heavy disk I/O or long GC pauses occur.
- Lock contention occurs.
- LB/Ingress queues fill up.

CPU can stay low while p99 spikes. Combine OS, JVM/GC, JDBC pool, outbound HTTP client, and distributed trace metrics.

## 9. AccessLogValve: measuring per-request status and duration

### 9.1. Exact pattern tokens in Tomcat 11

Apache Tomcat 11 `AccessLogValve` supports:

| Token | Data | Unit |
|---|---|---|
| `%s` | HTTP status code | Integer |
| `%m` | HTTP method | String |
| `%U` | URL path (excluding query) | String |
| `%a` | Remote address per request/trust config | String |
| `%D` | Request processing time | **microseconds (µs)** |
| `%T` | Request processing time | **seconds** |
| `%{ms}T` | Processing time in selectable unit | **milliseconds** |
| `%F` | Time until response is committed | **milliseconds** |
| `%B` | Bytes sent, excluding HTTP headers | Bytes |
| `%{begin:...}t` | Request start timestamp in specified format | Time |
| `%X` | Connection status when response completes | X / + / - |

**Version trap:** Tomcat 9 used milliseconds for `%D`; starting with Tomcat 10, `%D` switched to **microseconds**. If a log parser still assumes `%D` is ms after upgrading, latency dashboards will be off by **1,000x**.

### 9.2. Configuring AccessLogValve for latency

Example snippet inside `<Host>` in `$CATALINA_BASE/conf/server.xml`:

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           rotatable="true"
           requestAttributesEnabled="true"
           pattern="%{begin:yyyy-MM-dd'T'HH:mm:ss.SSSXXX}t %a %m %U %s %{ms}T %F %B %X" />
</Host>
```

This is an **illustrative fragment**, not a complete `Host` meant to replace your existing file. Timestamp patterns follow Tomcat-supported formats; verify at runtime because timezone/config may differ. If an `AccessLogValve` is already present, edit that Valve instead of adding a second one that duplicates logs.

If an upstream `RemoteIpValve` is configured, `requestAttributesEnabled=true` allows `AccessLogValve` to use the processed client attributes recorded by `RemoteIpValve`, within a proper trust boundary. Never blindly take the first element of raw `X-Forwarded-For` as security data.

### 9.3. Example reading a log line

If the output (illustrative) is:

```text
2026-11-28T13:22:00.200+07:00 203.0.113.42 GET /orders/123 200 125 35 2048 +
```

With the pattern above:

- `status=200`.
- `duration=125 ms` (because `%{ms}T` was used).
- `time_to_commit=35 ms` (`%F`).
- `body_bytes_sent=2048` (`%B`).
- `connection_status=+` indicates keep-alive can continue.

Do not take `125` and label it **µs** when `%{ms}T` was explicitly chosen. Field names in the log pipeline should include units or normalize to standard seconds before generating metrics.

### 9.4. If using `%D` instead of `%{ms}T`

Example:

```text
%D = 125000
```

in Tomcat 11 equals **125,000 microseconds = 125 milliseconds = 0.125 seconds**.

When sub-millisecond granularity is needed, use `%D` and convert. In mixed Tomcat 9/10/11 environments, normalize units in the parser per version or use the verified `%{ms}T` pattern on supported branches.

### 9.5. `%F` is commit time, not guaranteed browser TTFB

Tomcat defines `%F` as the **time taken to commit the response** at the container layer. It helps show when headers/first bytes begin leaving Tomcat, yet buffering, proxies, network hops, and client behavior sit outside it. Do not advertise `%F` as “user-perceived TTFB” without external measurements.

### 9.6. When to use `JsonAccessLogValve`?

Tomcat supports `JsonAccessLogValve` to write selected fields as JSON, reducing whitespace parsing bugs and supporting structured ingestion.

Pros: clearly named duration/status fields that map cleanly to metrics. Cons: requires verifying keys/types for your version and avoiding logging raw URLs, headers, and session cookies unnecessarily.

Never run both text `AccessLogValve` and `JsonAccessLogValve` on the same traffic if your collector will double-count both without deduplication.

## 10. Prometheus or OpenTelemetry: creating request metrics by status and route

### 10.1. Tomcat JMX lacks built-in full request histograms

JMX `GlobalRequestProcessor` gives request/error counters, total processing time, and max; it is **not** a latency histogram broken down by status and route.

To compute per-endpoint p95/p99 and exact 5xx rates, you typically need:

- Application/framework instrumentation via Micrometer, OpenTelemetry Metrics, or equivalent.
- Metrics already exposed by reverse proxies/ingress if they provide histograms/request counters.
- Parsing access logs into metrics, with clear sampling rules and ingest latency awareness.
- Combining with tracing to inspect individual requests.

Prometheus is not mandatory for every environment. Counters, histograms, SLIs, and cardinality principles apply equally across other telemetry stacks.

### 10.2. Illustrative custom-designed metric set

```text
http_requests_total{
    service="orders",
    method="GET",
    route="/orders/{id}",
    status="200",
    instance="tomcat-a"
}

http_request_duration_seconds_bucket{
    service="orders",
    route="/orders/{id}",
    method="GET",
    le="0.3",
    instance="tomcat-a"
}

http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

**These are example names and schemas**, not claims that Tomcat or an off-the-shelf exporter automatically emits these exact metrics. Custom framework instrumentation may use different names; inspect actual `/metrics` or exporter output before copying PromQL.

### 10.3. Route labels must be templates, not raw paths

Wrong:

```text
route="/orders/123"
route="/orders/124"
route="/users/987/profile"
```

Every ID creates a new time series; the metrics system can suffer cardinality explosion and accidentally store personal data.

Right:

```text
route="/orders/{id}"
route="/users/{id}/profile"
```

Ideally obtain route templates from the router/framework rather than writing ad-hoc regexes over raw URLs. Unmatched routes can collapse into a stable value like `"UNKNOWN"`/`"NOT_FOUND"` per contract. Never use query strings, session IDs, emails, client IPs, or exception messages as labels.

### 10.4. Counter vs. histogram vs. gauge

| Type | Examples | How to query |
|---|---|---|
| Counter | `http_requests_total`, `http_5xx_total` | `rate()`, `increase()` |
| Histogram (classic) | `http_request_duration_seconds_bucket` | `rate(bucket)` then `histogram_quantile()` |
| Histogram (native) | `http_request_duration_seconds` | `rate(histogram)` then aggregate/quantile |
| Gauge | `tomcat_threads_busy`, `inflight_requests` | Current value, `avg_over_time()` when needed |
| Event log/trace | Individual request exception | Query/trace, cannot replace histograms directly |

Do not use `rate()` on gauges, and do not compute service means by averaging per-node quantiles.

## 11. Practical PromQL: RPS, 5xx, mean, and p95

### 11.1. Example metrics emitted by instrumentation

For simplicity, assume we have:

```text
http_requests_total{service, instance, method, route, status}
http_request_duration_seconds_bucket{service, instance, method, route, le}
http_request_duration_seconds_sum{service, instance, method, route}
http_request_duration_seconds_count{service, instance, method, route}
```

The queries below only work if **these exact names/labels exist** and metrics are updated upon request completion.

### 11.2. Service-wide throughput

```promql
sum(
  rate(http_requests_total{service="orders"}[5m])
)
```

This is **completed RPS per instrumentation**. To measure requests arriving at the edge, substitute the ingress counter under the same measurement contract.

### 11.3. Throughput by route

```promql
sum by (method, route) (
  rate(http_requests_total{service="orders"}[5m])
)
```

This helps locate hot routes under load. Never group by raw URLs/path IDs.

### 11.4. 5xx RPS and 5xx ratio

```promql
# 5xx responses per second:
sum(
  rate(http_requests_total{
    service="orders",
    status=~"5.."
  }[5m])
)

# 5xx fraction among requests with status:
sum(rate(http_requests_total{service="orders",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="orders"}[5m]))
```

With zero traffic in the window, the denominator may be 0 or absent. Dashboards/alerts must handle **no traffic and no metrics** separately; do not treat NaN/no-data as 0% errors.

### 11.5. Mean latency from histogram sum/count

```promql
sum(rate(http_request_duration_seconds_sum{service="orders"}[5m]))
/
sum(rate(http_request_duration_seconds_count{service="orders"}[5m]))
```

Result is **seconds/request**. This weights properly by each instance's request count, unlike averaging per-node means when traffic is uneven.

### 11.6. Service-wide p95 from classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
```

Because classic histograms rely on the `le` label to identify bucket boundaries, you must preserve `le` when aggregating. The estimated percentile depends on bucket widths.

### 11.7. Per-route p99 from classic histogram

```promql
histogram_quantile(
  0.99,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
```

When breaking down by route, inspect sample counts. If a route receives only a few requests in 5 minutes, p99 fluctuates wildly and is unsuitable for standalone alerting.

### 11.8. Native histograms use a different query

If instrumentation and Prometheus genuinely use a **native histogram** named `http_request_duration_seconds`, syntax may look like:

```promql
histogram_quantile(
  0.95,
  sum(
    rate(http_request_duration_seconds{service="orders"}[5m])
  )
)
```

Do not apply native queries to classic `_bucket` series (or vice versa) and expect matching results. Verify backend/client versions and representations before use.

### 11.9. Fraction under 300 ms threshold (latency SLI)

If a classic histogram has bucket `le="0.3"`:

```promql
sum(rate(http_request_duration_seconds_bucket{
    service="orders",le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
    service="orders"
}[5m]))
```

This is the fraction of measured requests finishing in at most 300 ms. In production, you may need to exclude health probes and handle error classification per the latency SLO contract; numerator and denominator must share the same population.

## 12. SLI, SLO, and error budget

### 12.1. SLI is the measurement, SLO is the target

- **SLI (Service Level Indicator):** measured quantity, e.g., fraction of HTTP requests completing without 5xx.
- **SLO (Service Level Objective):** target over a time window, e.g., at least 99.9% of eligible requests succeed over 28 days.
- **Error budget:** permitted failures under the target, e.g., 0.1% of requests for a 99.9% SLO.

Never label a chart value an “SLO” without defining population, window, and pass/fail criteria.

### 12.2. Availability SLO example

Suppose:

```text
SLO target:           99.9% eligible HTTP requests
SLO window:           rolling 28 days
Eligible requests:    1,000,000
Allowed bad requests: 0.1% x 1,000,000 = 1,000
Actual bad requests:  1,300
Budget overspend:     300 requests
```

This is a calculation example, not a universal target for every Tomcat service. At very low traffic, you may need SLOs combining synthetic checks or suitable request populations so outages are not hidden.

### 12.3. Threshold-based latency SLO

Example:

```text
98% of eligible GET /orders/{id} requests complete within 300 ms
Measurement point: public ingress
Evaluation window: rolling 28 days
Exclude: health checks and internal probes
```

The advantage of a threshold SLI is directly expressing the target user experience. p95/p99 remain useful for **diagnosing trends**, though “p95 ≤ 300 ms” and “98% ≤ 300 ms” are not identical objectives.

### 12.4. Burn rate

If the long-term error budget is `0.1%`, yet the bad fraction over the past 5 minutes is `2%`:

\[
\mathrm{BurnRate}=\frac{0.02}{0.001}=20
\]

Burn rate 20 means the error budget is being consumed at **20 times** the sustainable average rate. Multi-window/multi-burn-rate alerting can pair a short window for fast detection with a longer window to cut noise, using thresholds matched to the service's actual SLO.

### 12.5. SLOs should not rely solely on a health endpoint

A health check returning 200 while checkout times out means the system is **healthy per health probe yet broken for users**. SLOs should track value-creating flows like login, product search, ordering, and payment when those are core functions.

## 13. “Golden Signals” dashboard for Tomcat

### 13.1. The four signals

Four common operational signals:

1. **Traffic:** RPS, bytes/s, requests per route.
2. **Latency:** mean, p50/p95/p99, threshold compliance, upstream/client breakdown.
3. **Errors:** 5xx ratio, timeout rate, business errors, diagnostic 4xx.
4. **Saturation:** busy threads, connection pools, queues, CPU/GC, disk/network.

Tomcat operators need all four because saturation often shows up in threads/queues before 5xx spikes.

### 13.2. Recommended dashboard layers

| Dashboard | Focus | Audience |
|---|---|---|
| Service overview | RPS, p95/p99, 5xx, SLO burn, availability | On-call/product operations |
| Tomcat per-node | Connector requestCount/errorCount, busy threads, maxConnections, JVM/GC | Platform engineer |
| Route/API | RPS and latency/status by normalized route | Backend engineer |
| Proxy/edge | Incoming RPS, 502/504, upstream timing, retries, TLS | Infra/network engineer |
| Dependencies | JDBC pool, DB queries, outbound calls, queue/broker | App + SRE |
| Releases | Traffic/error/latency by release, node, canary | Release owner |

Smaller organizations do not need many separate dashboards; the principle is being able to **drill down from public symptoms to node/route/downstream**.

### 13.3. Useful vs. dangerous labels

Generally useful labels (with managed cardinality):

```text
service, environment, region, zone,
instance, connector, route_template,
method, status_class, release
```

Dangerous labels if values are unbounded:

```text
userId, sessionId, rawUri, fullQuery,
clientIp, requestId, exceptionMessage,
SQL, JWT, productId, UUID
```

Raw request data can be kept in protected traces/logs if genuinely needed—never push it into per-request Prometheus labels.

### 13.4. “Before/after deploy” comparison

Attach `release`/`build version` as bounded metadata; inspect:

- p95 before and after canary.
- New 5xx appearing on a specific release.
- RPS redistribution as nodes are added/removed.
- GC pauses and busy threads by version.
- Whether the traffic mix (heavier routes) shifted.

Do not blame every latency increase on new code if upstream/network behavior or request mix changed simultaneously.

## 14. Alerting: actionable signals instead of noise

### 14.1. Edge availability alerts

Valid alerts generally check **5xx ratio plus minimum volume**, often combined with burn rate. For example, trigger when 5xx rises above a meaningful threshold over 5 minutes and persists over a longer window.

Never copy a fixed threshold like “5xx > 1%” for every service. At 10 RPS vs. 50,000 RPS, impact differs drastically; base rules on SLOs, volume, and low-traffic handling.

### 14.2. Latency alerts

How to alert:

- Threshold latency SLI drops too far.
- p95/p99 increases **with sufficient sample size**.
- Edge upstream latency rises concurrently with Tomcat processing time.
- A critical route exceeds its latency budget continuously.

Do not alert on 1-minute p99 for a route with 2 requests—the result is too noisy.

### 14.3. Saturation alerts

Typical signals:

- Busy thread ratio stays near the ceiling continuously.
- Executor queue backlog persists.
- Connection count nears `maxConnections`.
- JDBC pool acquisition wait and pending requests rise.
- Long JVM GC pauses or heap pressure.
- Disk/network saturation.
- Proxy upstream queues/retries rise.

Pair these with impact on request latency/error rate. High CPU with zero errors or latency degradation usually does not require paging on-call.

### 14.4. Alerting on “no data”

A dead exporter or failed scrape does not mean “RPS equals 0”. Monitoring design needs **target up/down**, missing metrics, stale series, and ingestion lag indicators.

If traffic exists at the edge while Connector RPS suddenly reads 0, that points to a routing outage or lost exporter, not vanished users.

### 14.5. Avoid alert loops during monitoring outages

The monitoring stack itself can fail; distinguish:

- Real application failure.
- Metrics exporter failure.
- Collector scrape failure.
- Broken dashboard query.
- Alerting delivery failure.

Synthetic probes from outside the failure domain and edge status checks verify real impact.

## 15. JMX, Server Status, and safe collection

### 15.1. Built-in Tomcat data sources

The Tomcat Monitoring and Managing How-To describes JMX MBeans and remote JMX; Manager Server Status can show:

- Thread count and busy threads.
- Request count and error count.
- Processing time and maximum processing time.
- Bytes received/sent.
- Certain process/JVM details.

These are great for **diagnostics and capacity**, while route-level p95/p99 and service 5xx ratios require supplemental telemetry.

### 15.2. Local inspection via JConsole/JMX

With host access under the same OS user as Tomcat, local JMX works without opening a remote JMX port. Steps:

1. Identify the exact Tomcat Java process.
2. Connect using an approved JMX tool.
3. Locate MBeans in the `Catalina` domain.
4. Filter `type=GlobalRequestProcessor` and `type=ThreadPool`.
5. Inspect actual names/attributes, verifying units and counter behavior.
6. Record samples before/after an interval to compute deltas.

**Do not accidentally invoke `resetCounters` during monitoring**; it breaks statistical continuity in dashboards.

### 15.3. Remote JMX is a sensitive administrative surface

Never expose remote JMX ports to the public Internet. If remote JMX is necessary:

- Bind only to a management interface or via restricted network/agent.
- Enable proper authentication and TLS.
- Restrict via firewall/security groups.
- Protect JMX password/access files with least privilege.
- Consider fixed RMI ports to control firewall traversal.
- Grant read-only permissions to collectors.

Tomcat documentation shows disabling auth/SSL in test examples to demonstrate enabling JMX; **never copy that unprotected setup into production**.

### 15.4. Manager Server Status

Tomcat Manager supports status pages at paths such as:

```text
/manager/status
/manager/status?XML=true
/manager/status?JSON=true
```

These endpoints require `manager-status` or an equivalent role and must be restricted by network and identity. Never expose Manager to the Internet just so Prometheus can read stats. The JSON endpoint is convenient for ad-hoc checks/monitoring, though its schema and scope differ from metric histograms and it does not natively emit Prometheus format.

### 15.5. JMX exporter / Java agent

A JMX exporter reads MBeans and translates attributes into metrics. Note:

- Exported metric names depend on rule configuration and exporter version.
- Counters may need renaming/conversion to proper semantics.
- Labels must come from low-cardinality attributes.
- The exporter HTTP metrics endpoint must be access-controlled.
- JMX counters reset on restarts or `resetCounters` operations.

Never assume a metric named `tomcat_globalrequestprocessor_requestcount_total` exists on every Tomcat; it exists only if your exporter mapping creates that exact name.

## 16. Aggregating across nodes: avoiding double counting and skewed samples

### 16.1. Rate first, sum second

Correct:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Do not sum per-node counters into one series and run `rate` afterward if nodes restart at different times: counter resets can be masked.

### 16.2. Never add edge and backend request counts

If a request passes through Nginx then Tomcat, the edge records it once and the Connector records it once. Summing both layers gives **2 request metric events** for **one user request**.

Use clear source labels or separate metric names. Aggregate only instances at the same measurement point into that source's RPS.

### 16.3. Excluding health checks from business SLIs

Health probes can dominate volume during low real traffic. If every probe returns 200, they inflate availability ratios while customer-facing APIs fail.

Example system:

```text
Customer requests:  100 / minute, 20 failures
Health probes:      900 / minute, 0 failures
Raw global error:    20 / 1000 = 2%
Customer error:      20 / 100  = 20%
```

A customer availability SLO must specify whether health probes are excluded. JMX `GlobalRequestProcessor` alone struggles to separate them; use per-route/edge metrics or access logs.

### 16.4. Retries inflate backend RPS

A timed-out client request may be retried 3 times by a proxy/client:

```text
1 user operation -> 3 backend HTTP attempts
```

Backend throughput rises while business operations stay flat. During retry storms, monitor original user operations, retry counts, request attempts, HTTP errors, and downstream load.

### 16.5. Dead nodes cause survivorship bias

When a Tomcat node is killed, it stops emitting metrics. Cluster-average p95 across surviving nodes may **look better** because the slow node vanished, even as edge 502s climb.

Check target health and LB traffic distribution rather than looking only at nodes still exporting data.

## 17. HTTP/2, Servlet async, streaming, and WebSocket

### 17.1. HTTP/2 multiplexing

HTTP/2 carries multiple request streams on one connection:

```text
connections != requests != concurrent streams
```

Do not treat current connection count as throughput. Measure request rates, active processing, streams/queues, and appropriate Connector/proxy limits.

### 17.2. Servlet async

With Servlet async, requests can suspend/resume. An interceptor measuring until the Servlet method returns misses time spent waiting for async completion.

Instrument the full request completion lifecycle (e.g., Servlet async listener, framework instrumentation) and watch error/timeout callbacks. If a request triggers multiple async dispatches, avoid recording duplicate duration events for the same logical HTTP request.

### 17.3. Streaming and Server-Sent Events (SSE)

An SSE response may stay open for minutes or hours. Including full stream lifetime in the p95 latency of short REST endpoints skews p95 uselessly.

Track separate metrics:

- Time-to-first-event/first-byte.
- Stream duration.
- Messages/events per second.
- Active streams.
- Disconnect/error rate.

Separate streaming route classes from standard request/response latency SLOs.

### 17.4. WebSocket

WebSockets start with an HTTP 101 Upgrade. Afterward, WebSocket messages **do not** become new HTTP requests incrementing JMX `requestCount` per message.

For WebSockets, monitor:

- Handshake success/failure.
- Active connections and connection age.
- Message throughput.
- Per-message latency, send queues, slow consumers.
- Reconnect counts, abnormal closes, event replay gaps.

Do not compare a 30-minute WebSocket connection with a 50 ms HTTP GET as if they shared the same latency metric.

### 17.5. Client disconnects and proxy aborts

A client may cancel a request before the server finishes; the backend may either run to completion or notice the closed socket only when writing the response. When defining SLIs, specify how to classify:

- Client aborted at the edge.
- Tomcat response status and connection status.
- Application cancellations/timeouts.
- Whether the business operation already committed.

Neither automatically count all client cancellations as 500, nor silently erase them from user-experience data.

## 18. Example dashboard combining Tomcat, proxy, and application

### 18.1. Context

Service `orders-api`:

```text
Internet clients
   |
HTTPS Load Balancer
   |
Nginx reverse proxy
   |
   +---- Tomcat A :8080 ----> orders.war
   |
   +---- Tomcat B :8080 ----> orders.war
                          |
                          +---- JDBC pool -> PostgreSQL
                          +---- HTTP client -> payment service
```

Goal: diagnose why p99 jumped from 300 ms to 2,500 ms before significant 5xx appeared.

### 18.2. Metrics to place side by side

| Layer | Metrics | Meaning |
|---|---|---|
| LB | Incoming RPS, 5xx/502/504 ratio, request duration | What users actually experience |
| Nginx | Upstream response time, connect time, retries | Slow before or after connecting to backend |
| Tomcat JMX | `requestCount` delta, `processingTime` delta, busy threads | Container load and saturation |
| WAR | p50/p95/p99 by route, in-flight, exception count | Which route is slow |
| JDBC pool | Active/idle/waiting, acquisition time | Waiting on connections or not |
| DB | Query duration, locks, CPU | Whether database is the bottleneck |
| JVM | GC pauses, heap/CPU | Pause/CPU pressure |
| External services | Timeouts/latency/5xx | Degraded dependencies |

### 18.3. Example interpretation

Before incident:

```text
RPS at LB:        300
Tomcat p95:       180 ms
Tomcat threads:   45/200 busy
DB pool waiting:  0
5xx at edge:      0.1%
```

During incident:

```text
RPS at LB:        300
Tomcat p95:       1200 ms
Tomcat threads:   180/200 busy
DB pool waiting:  120
5xx at edge:      0.5%
```

A reasonable hypothesis is a bottleneck around **DB pool acquisition**, rather than rising request volume. Still confirm with traces/query timing: pool waits could stem from a slow DB, connection leaks, lock contention, or downstream changes. Do not unconditionally raise `maxThreads`, as that puts even more requests into the DB wait queue.

## 19. Hands-on testing: measuring RPS, latency, and 5xx on staging

### 19.1. Objective

On an organization-managed staging environment:

1. Have a Tomcat Connector and test application.
2. Collect `GlobalRequestProcessor` metrics via secured JMX/Manager.
3. Enable `AccessLogValve` with status and duration.
4. Collect per-route/status metrics from the application or proxy.
5. Run bounded load and observe all three indicators.

Never run stress tests outside approved staging scope or against unauthorized third-party systems.

### 19.2. Step 1 — Normalize access logs

Pattern:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       pattern="%t %m %U %s %{ms}T %F %B" />
```

This enables parsing by status and latency. Do **not** add query string `%q` or full headers by default, as they may contain tokens/PII.

### 19.3. Step 2 — Verify a single request

Send a normal request:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}s\n' \
  'https://staging.orders.example.test/api/orders/health'
```

`curl time_total` measures from the client perspective, including connection phases not measured by Tomcat access logs. Run multiple samples and compare trends rather than drawing false conclusions from a single request affected by connection reuse/TLS/DNS.

### 19.4. Step 3 — Generate valid traffic

Use an approved load generator and a representative set of URLs/methods:

```text
GET /api/catalog                60% traffic
GET /api/orders/{id}           25% traffic
POST /api/orders               10% traffic
GET /api/profile                5% traffic
```

These ratios are a **sample workload**. Synthetic test data must use appropriate read/write permissions without creating real orders or payments accidentally. Include ramp-up, concurrency caps, and abort conditions if latency/errors exceed limits.

### 19.5. Step 4 — Compare requestCount with the load tool

Example:

```text
Load generator sent:            12,000 attempts
LB completed:                  11,800 responses
Tomcat A requestCount delta:    5,900
Tomcat B requestCount delta:    5,850
Tomcat cluster total:          11,750
```

Do not immediately label the 250-request difference “lost requests”: causes can include LB timeouts, retries, health probes, misaligned measurement windows, aborted requests, or counter semantics. Align time windows and analyze each source.

### 19.6. Step 5 — Compare latency

- From `AccessLogValve`, read per-request durations or ingested histograms.
- From app metrics, read per-route p50/p95/p99.
- From LB, read end-to-end proxy perspective.
- Verify units: `%D` µs, `%{ms}T` ms, Prometheus seconds.
- Check corresponding sample counts before trusting p99.

### 19.7. Step 6 — Inject controlled errors

In **isolated staging**, create a protected test endpoint returning HTTP 500 at a controlled rate, or simulate a bounded dependency timeout. Verify:

- App metrics count statuses/exceptions accurately.
- Access logs record the status.
- Tomcat `errorCount` increments on 500, and also on 4xx.
- LB may log 502/504 when backend is unavailable even though Tomcat never counts those requests.
- 5xx alerts distinguish app 500s from gateway 502/504s.

### 19.8. Step 7 — Test resets and missing metrics

Restart one staging Tomcat instance:

- JMX counters may reset with the process.
- Prometheus `rate()` must handle per-series resets.
- Dashboards must not sum raw counters before applying `rate()`.
- Do not treat a missing target as 0 RPS.
- Ensure edge SLOs remain observable during rollouts.

## 20. Production runbook when latency and errors climb

### 20.1. Scenario: p99 climbs, RPS flat

1. Confirm the incident from public edge and synthetic checks.
2. Check which route has elevated latency and whether sample counts are sufficient.
3. Compare p50 vs. p95/p99 to determine if only the tail or everything slowed down.
4. Check Tomcat busy threads, Executor queue, and JDBC acquisition wait.
5. Inspect JVM GC pauses, CPU, and thread dumps if authorized.
6. Inspect slow distributed traces to pinpoint DB/API/locks.
7. Review releases/changes near onset time.
8. Remediate at the bottleneck; do not blindly raise thread pools.
9. Verify latency SLI and error rate recover.

### 20.2. Scenario: Tomcat RPS drops, edge 502s rise

1. Confirm LB/edge still receives client traffic.
2. Check upstream health, connection failures, and pool member availability.
3. Check Tomcat process liveness/readiness and Connector ports.
4. Check startup/stop/deployment logs and CPU/memory/disk.
5. Check firewalls, backend TLS, and DNS service discovery.
6. Verify whether the exporter died or Tomcat genuinely stopped receiving requests.
7. Update LB membership or roll back the release per procedure.
8. Check whether retry storms are overloading remaining nodes.

### 20.3. Scenario: RPS climbs, 429s climb

1. Distinguish legitimate traffic from bots/abuse or marketing bursts.
2. Identify the rate-limit source: edge, gateway, or application.
3. Verify whether 429s reflect intended policy or insufficient capacity.
4. Inspect retry behavior and `Retry-After` if used.
5. Do not raise limits unconditionally without verifying downstream headroom.
6. Monitor business success and latency for legitimate customers.

### 20.4. Scenario: Tomcat 5xx low, public 5xx high

1. Verify metric sources and whether denominators share the same population.
2. Inspect LB/ingress 502/504/503s, timeouts, and TLS handshake failures.
3. Check whether requests are reaching Tomcat.
4. Check proxy access logs and upstream timings.
5. Check recently drained nodes, terminating pods, and readiness.
6. Use distributed tracing/edge request IDs to correlate the event.
7. Keep public SLIs at the edge so outages are not hidden.

### 20.5. Scenario: 4xx rises without an outage

1. Break down 400, 401, 403, 404, 429.
2. Compare against deployments/authentication changes.
3. Inspect sanitized logs for security scanning and user agents.
4. Check new endpoints for missing permissions or broken routes.
5. Page on-call only if UX/SLO/security policy is impacted.
6. Do not remove 4xx from all dashboards; simply separate them appropriately from availability definitions.

## 21. Common mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Treating `requestCount` as RPS | It is a cumulative counter | Compute time delta or `rate()` |
| Treating `errorCount` as 5xx count | Tomcat `RequestInfo` increments for status >= 400 | Use metrics with status breakdown |
| Dividing edge 5xx by Tomcat `requestCount` | Mismatched boundaries | Use matching source and population |
| Using `maxTime` instead of p99 | Cumulative max is not a percentile | Histograms/per-request access logs |
| Averaging per-node p95s | Percentiles are not linearly additive | Merge buckets then compute percentile |
| Calling `%D` ms in Tomcat 11 | Unit is microseconds | Convert properly |
| Calling `%F` browser TTFB | Only response commit time inside Tomcat | Measure from client/edge separately |
| Counting HTTP/2 connections as requests | Many streams share one connection | Use request counters |
| Counting WebSocket frames as HTTP requests | Post-Upgrade frames are not new HTTP requests | Use WS message metrics |
| Including health probes in user SLOs | Artificially inflates success ratio | Define eligibility explicitly |
| Treating all 401/404 as outages | Often normal client/route errors | Track statuses individually |
| Treating HTTP 200 as business success | Payload may report business failure | Dedicated business SLI |
| Using raw URLs as Prometheus labels | High cardinality, possible PII leak | Route templates |
| Confusing retries with user operations | One operation produces multiple attempts | Track attempts and outcomes |
| Using `rate(sum(counters))` | Masks per-node resets | `sum(rate(counter))` |
| Treating no-data as 0 errors | Hides monitoring outages | Alert on missing targets |
| Watching only CPU/heap | DB pools/queues can saturate first | Combine Golden Signals |
| Enabling unauthenticated remote JMX | Dangerous admin attack surface | TLS, auth, network ACLs |
| Running unbounded load tests | Can break staging/shared services | Ramp-up and abort criteria |
| Omitting release labels | Hard to correlate regressions | Stable, low-cardinality metadata |

## 22. Production checklist

### Metric definitions

- [ ] Throughput is clearly defined as arrival or completion rate.
- [ ] RPS source and measurement point are documented.
- [ ] Latency defines explicit start/end points and units.
- [ ] Mean is paired with p50/p95/p99 or threshold latency SLIs.
- [ ] Sample counts accompany percentiles.
- [ ] Error rate numerator and denominator share the same population.
- [ ] 4xx, 5xx, timeouts, aborted requests, and retry semantics are defined.
- [ ] Inclusion/exclusion rules exist for health probes/internal traffic.
- [ ] Business success SLIs are not replaced by HTTP 200 alone.

### Tomcat and instrumentation

- [ ] JMX `GlobalRequestProcessor` actually exposes the expected attributes.
- [ ] `requestCount/errorCount/processingTime/maxTime` are interpreted accurately.
- [ ] JMX `errorCount` is not assumed to be 5xx only.
- [ ] Access logs record status and duration with exact units for the Tomcat version.
- [ ] `%D` in Tomcat 11 is understood as microseconds.
- [ ] Histograms/traces exist for per-route p95/p99.
- [ ] ThreadPool/Executor gauges and JDBC pool metrics are monitored.
- [ ] Async, streaming, and WebSocket traffic have appropriate separate metric classes.
- [ ] Remote JMX is not exposed to the Internet; TLS/auth/ACLs apply if used.
- [ ] Tokens, raw URIs, and PII are never exported as metric labels.

### Dashboards and alerting

- [ ] Service overview dashboard shows RPS, p95/p99, 5xx, and saturation.
- [ ] Public edge metrics supplement Tomcat metrics.
- [ ] Per-node, per-Connector, and per-route breakdowns exist.
- [ ] Release metadata supports before/after rollout comparisons.
- [ ] Queries apply `rate` before `sum` on counters.
- [ ] Histogram quantiles are aggregated properly.
- [ ] SLOs/error budgets and sensible burn-rate/threshold alerts exist.
- [ ] Alerts exist for missing metrics/target down and scrape failures.
- [ ] Cardinality, retention, and access controls are enforced.
- [ ] Runbooks exist for investigating latency, error, and traffic anomalies.

### Testing and operations

- [ ] Verified a single request's status and units in access logs.
- [ ] Compared client, edge, and Tomcat timings for sample requests.
- [ ] Tested ramp-up, peak, burst, and failover loads in staging.
- [ ] Tested counter resets across node restarts.
- [ ] Tested backend unavailability and observed edge 502/504s.
- [ ] Verified 4xx and 5xx classification accuracy.
- [ ] Tested retry storms/concurrency/backpressure.
- [ ] Rollback/mitigation steps exist when p99 and error budgets degrade.
- [ ] Logs/traces accompany metrics for root-cause investigation.

## 23. Key takeaways

- **RPS** is request rate over a time window, not total `requestCount`; distinguish arriving requests from completed requests.
- **Latency** must state whether it is measured at client, proxy, Tomcat, or application; mean does not replace p95/p99.
- **Error rate** requires explicit population and status/timeout policies; edge errors may never reach Tomcat.
- `GlobalRequestProcessor.requestCount` and `errorCount` are useful, but **Tomcat `errorCount` increments on HTTP status >= 400**, not just 5xx.
- Windowed JMX `processingTime / requestCount` gives the mean; p95 cannot be derived from `maxTime`.
- Tomcat 11 `AccessLogValve` uses `%D` in **microseconds**, `%F` in **milliseconds** to response commit, and `%{ms}T` for duration in milliseconds.
- Histograms allow merging distributions across nodes; **never average individually computed p95/p99s**.
- With Prometheus, `rate()` handles counter resets and must be applied before `sum()`.
- Prometheus metrics shown in examples must be produced by your app/exporter; Tomcat does not emit those exact names by default.
- Never use raw URIs, user IDs, IPs, or request IDs as unbounded-cardinality labels.
- If public 502s climb while Tomcat `errorCount` stays flat, inspect the proxy/LB and requests not reaching the backend.
- HTTP/2, async, streaming, and WebSockets require matching measurement semantics; connection count is not request throughput.
- Customer-experience SLOs should rely on proper sources with an error budget; health probes do not replace business SLIs.
- Combine **traffic, latency, errors, and saturation** with logs/traces to isolate root causes.
- Monitoring requires access controls, self-monitoring of the metrics stack itself, and post-rollout verification.

## Official references

This lesson was verified against **Apache Tomcat 11.0.29 (2026-11-09)** and Prometheus/Google SRE documentation, accessed **2026-11-28**. When using another Tomcat branch or monitoring exporter, re-verify metric names, units, labels, and collector behavior before applying dashboards or alerts.

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App / Server Status](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — HTTP Connector Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — RequestGroupInfo Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/coyote/RequestGroupInfo.html)
- [Apache Tomcat 11 — RequestInfo Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/coyote/RequestInfo.html)
- [Apache Tomcat 11 — AbstractEndpoint Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/tomcat/util/net/AbstractEndpoint.html)
- [Apache Tomcat 11 — Proxy Support](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Query Functions: rate and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Instrumentation Best Practices](https://prometheus.io/docs/practices/instrumentation/)
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Google SRE Workbook — Error Budget Policy](https://sre.google/workbook/error-budget-policy/)
- [OpenTelemetry — Semantic Conventions for HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)
