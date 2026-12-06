# Separating Client, Intermediary, and Server Time to Pinpoint Bottlenecks

When a user reports "the API takes over a second," server-side measurements might show only a few hundred milliseconds. The two numbers do not necessarily contradict each other: an HTTP request can pass through the browser, DNS, network links, CDN, reverse proxy, API gateway, application, and downstream dependencies before the response returns. Each point observes a **different time interval**.

This lesson belongs to the **Observability and Diagnostics** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to use accurate HTTP request–response semantics and measurement points to isolate where latency originates, rather than assuming every slow request is caused by server-side code.

## 1. Identify Which Interval "Slow" Actually Refers To

An interaction can involve three distinct time intervals:

1. **Before the HTTP request:** the user clicks a button, JavaScript handles the event, waits for another task, or waits for its turn to send the request.
2. **During the HTTP request–response:** domain name resolution, establishing or reusing a connection, sending the request, waiting for the first byte of the response, and downloading the body.
3. **After the HTTP response:** parsing JSON, updating state, and rendering the UI. This interval affects user experience but is not request–response transfer time.

For a sequential request with no overlapping phases, you can form an approximate budget:

```text
User-perceived time
  ≈ pre-HTTP wait
  + client-observed HTTP time
  + post-HTTP processing and rendering

Client-observed HTTP time
  ≈ DNS + connection setup + request send
  + waiting for first byte + receiving body
```

This is a **diagnostic model**, not a fixed additive formula across all protocols. DNS and TCP/TLS can be 0 when reusing connections; HTTP/2 multiplexes multiple streams over one connection; HTTP/3 uses QUIC; and proxies, caches, redirects, and parallel requests cause phases to differ or overlap.

### Multi-hop Journey

```mermaid
flowchart LR
    C["Client / Browser"] --> N["DNS, network, connection"]
    N --> E["CDN / reverse proxy / gateway"]
    E -->|"cache MISS / forward"| S["Server application"]
    S --> D["DB / downstream APIs"]
    D --> S
    S --> E
    E --> N
    N --> C
    E -.->|"cache HIT: return response immediately"| N
```

The client measures the total journey it observes. The gateway only sees the request from the moment it arrives at the gateway; the application only sees the processing covered by its instrumentation. Therefore, **"the server processed in 150 ms" does not prove "the client must receive the response in 150 ms."**

## 2. Reading the Client-Side Waterfall

In a browser, open **Developer Tools → Network**, select the relevant request, and inspect the **Timing** tab. Phase names may vary across browsers or tools, but their meanings are typically:

| Phase | What is it measuring? | What does unusual slowness suggest? |
|---|---|---|
| Queueing / Stalled | Waiting before being sent or waiting for a suitable connection resource | Request priority/limits, main thread contention, connection pool, client proxy |
| DNS lookup | Resolving the hostname to an IP address | DNS resolver, DNS cache, access network |
| Initial connection | Establishing the connection, typically TCP for HTTP/1.1 or HTTP/2 over TLS/TCP | High RTT, packet loss, frequent new connections |
| SSL / TLS | Security negotiation; for HTTP/3, the mechanism differs from traditional TCP/TLS | Handshake cost, RTT, lack of connection reuse |
| Request sent | Sending request headers and body to the receiver | Large upload, low uplink bandwidth, unstable network |
| Waiting (TTFB) | Waiting for the first byte of the response after sending the request | Network, intermediary queues, cache MISS, application time, downstream dependencies |
| Content download | Receiving the response body | Large body, download speed, streaming, or slow data emission by sender |

**TTFB (Time to First Byte)** is a key signal, but it cannot pinpoint the fault by itself. On the client, TTFB typically includes the outbound request path, time spent in proxies/gateways, server processing, and the return path of the first response byte. Saying "800 ms TTFB means server code ran for 800 ms" is a false conclusion.

Several cases require extra care before comparing numbers:

- **Redirects (301/302/307/308):** a single user action can trigger multiple HTTP requests; each hop incurs its own timing.
- **Caching:** responses from memory cache, disk cache, service worker, CDN, or `304 Not Modified` take a different path than a freshly generated application response. A `304` may still require a round-trip with the server.
- **CORS preflight:** an `OPTIONS` request may run before the main request and add delay to the operation; inspect both requests.
- **Keep-alive, HTTP/2, HTTP/3:** reused connections do not redo DNS/TCP/TLS on every request; zero connection timings are normal.
- **Streaming transfers:** the first byte may arrive early while the response body continues streaming for a long time; examine both TTFB and total duration.

## 3. Measuring Empirically with `curl`

The command below records cumulative milestones from the start of a single transfer. Replace the URL with an endpoint you are authorized to test, and run it multiple times under the same conditions to observe variance.

```bash
curl -sS -o /dev/null -w \
'status=%{http_code}\nremote_ip=%{remote_ip}\ndns=%{time_namelookup}\ntcp=%{time_connect}\ntls=%{time_appconnect}\nready=%{time_pretransfer}\nfirst_byte=%{time_starttransfer}\ntotal=%{time_total}\nsize_bytes=%{size_download}\n' \
https://api.example.com/products
```

Example output (time unit: **seconds**, hypothetical numbers):

```text
status=200
remote_ip=203.0.113.10
dns=0.040000
tcp=0.120000
tls=0.220000
ready=0.220000
first_byte=1.000000
total=1.080000
size_bytes=8192
```

The `time_*` milestones in `curl` are measured from the start of the transfer; **do not add them directly together**. In the example:

| Time segment | Calculation | Result |
|---|---|---:|
| DNS | `time_namelookup` | 40 ms |
| TCP connect after DNS | `time_connect - time_namelookup` | 80 ms |
| TLS after TCP | `time_appconnect - time_connect` | 100 ms |
| From ready-to-transfer to first byte | `time_starttransfer - time_pretransfer` | 780 ms |
| Body download after first byte | `time_total - time_starttransfer` | 80 ms |
| **Total time** | `time_total` | **1,080 ms** |

The **780 ms** interval from `ready` to `first_byte` includes both sending the request and waiting for the response. From these milestones alone, you cannot determine how many milliseconds were spent in upload, proxies, or the application. If a connection was reused, DNS/connect milestones may coincide; if proxies or redirects are involved, interpretation must account for those extra hops. `time_appconnect` may be 0 when no applicable security handshake occurs.

To reduce noise, record at the same time the method (`GET`, `POST`, etc.), URL/path, status code, protocol, body size, test timestamp, network region, cache state, whether redirects (`-L`) were enabled, and whether the request used a fresh connection. Only compare equivalent measurements.

## 4. Separating the Three Observation Layers

| Observation layer | Typical start/end | What to record | Cannot determine on its own |
|---|---|---|---|
| **Client** | From when the client initiates the request to when the full response is received; may also measure rendering | URL, method, status, protocol, DNS/connect, TTFB, download, retries, total duration | Exactly how long each proxy and server spent |
| **Intermediary** (CDN, ingress, gateway, load balancer) | From when the hop receives the request to when it forwards/returns the response | Time at hop, cache HIT/MISS, queueing, upstream call duration, upstream status, retries | Internal application/DB logic without upstream traces |
| **Server** | From when instrumentation receives the request to when the measured work finishes | Handler time, middleware, queues, DB, downstream APIs, serialization, status, trace ID | Client-side DNS, full network path, and browser render time |

A system can have **multiple intermediary layers**. A `200 OK` response only tells you the HTTP result at the receiver; it does not say whether the request was processed by the origin or served immediately from cache. The `Age` header can indicate the age of a cached response; `Via` may reveal some proxies. Headers such as `X-Cache` are system-specific conventions, may be absent, or may have different meanings.

### Using IDs to Correlate the Same Request

Attach a **correlation ID** or use distributed tracing context via `traceparent` (W3C Trace Context). Log the ID across the gateway, service, and downstream dependencies to link the corresponding records. With retries, each attempt should have its own span/request ID linked to the same user operation so cumulative time is not missed.

Example useful milestones and log fields:

```text
client:  trace_id=7a... method=GET path=/products status=200 total_ms=1080
edge:    trace_id=7a... cache=MISS duration_ms=650 upstream_ms=590
service: trace_id=7a... route=/products status=200 duration_ms=540
db:      trace_id=7a... operation=SELECT duration_ms=390
```

These are measurements **at different scopes**. `edge.duration_ms` cannot simply be added to `service.duration_ms`, because edge duration already includes waiting for the service. Inspect span parent–child relationships and the **critical path** to avoid double-counting.

### Measuring Inside the Application with a Monotonic Clock

Measure durations inside each process using a **monotonic** clock (such as `System.nanoTime()` in Java), rather than subtracting two system wall-clock values that may be adjusted:

```java
long started = System.nanoTime();
try {
    // Handle HTTP request and call dependencies.
    handleRequest();
} finally {
    long elapsedMs = java.util.concurrent.TimeUnit.NANOSECONDS
            .toMillis(System.nanoTime() - started);
    // Record route, method, status, traceId, elapsedMs in telemetry.
}
```

Measure major operations separately, such as waiting on a connection pool, querying a database, calling another API, and encoding/serializing the body. Name metrics clearly by scope: `handler_ms`, `db_ms`, `upstream_ms`, `response_write_ms`; generic "server time" is misleading. When streaming responses, clarify whether server duration ends at **flushing headers**, **writing the last byte**, or **closing the stream**.

### Exposing Part of Server Timing to the Client

The server can return the standard `Server-Timing` header:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Server-Timing: app;dur=540, db;dur=390
```

`dur` is in milliseconds, allowing the browser to display part of the application and database processing time. In this example, `db` runs **inside** `app`, so do not add `540 + 390`. Only expose safe information; proxy/CDN configurations may modify or strip the header. For cross-origin resources, the Performance/Resource Timing API only exposes full timing fields when a policy such as `Timing-Allow-Origin` permits it; otherwise many fields may be hidden or zero.

You can quickly inspect a same-origin resource in the browser:

```javascript
const entry = performance.getEntriesByType('resource')
  .find((r) => r.name.includes('/products'));

if (entry) {
  console.table({
    dnsMs: entry.domainLookupEnd - entry.domainLookupStart,
    connectMs: entry.connectEnd - entry.connectStart,
    requestToFirstByteMs: entry.responseStart - entry.requestStart,
    downloadMs: entry.responseEnd - entry.responseStart,
    totalMs: entry.responseEnd - entry.startTime,
  });
}
```

`requestToFirstByteMs` here **includes request send time**, because the start milestone is `requestStart`; do not equate it strictly with the "Waiting (TTFB)" phase in the DevTools UI. This API does not directly measure post-response rendering time.

## 5. Investigation Example: 1,080 ms Response, 540 ms Service

Suppose a `GET /products` request has a total client-side duration of **1,080 ms**. The waterfall and trace show:

| Observation area | Component | Duration |
|---|---|---:|
| Client | DNS | 40 ms |
| Client | TCP | 80 ms |
| Client | TLS | 100 ms |
| Client | Request sent | 20 ms |
| Client | Waiting for first byte after send | 760 ms |
| Client | Response body download | 80 ms |
| **Client** | **Total** | **1,080 ms** |
| Server trace | Total handler time | 540 ms |
| Inside handler | Database query | 390 ms |
| Inside handler | Downstream API | 70 ms |
| Inside handler | Other logic (illustrative, non-overlapping) | 80 ms |

Assuming the three operations inside the handler run sequentially, `390 + 70 + 80 = 540 ms`. Meanwhile, the **760 ms waiting for the first byte at the client** also includes the request traversing the network/intermediaries and the response headers returning. The difference cannot be labeled "network = 220 ms" without corresponding intermediary measurements.

These measurements are enough to prioritize investigating the database, since the query accounts for most of the handler's duration. Next, inspect the query trace, connection pool wait time, execution plan, and p95 distribution of the query. If optimizing the query reduces it from 390 ms to 90 ms under the same conditions with other parts unchanged, handler time can drop by roughly **300 ms**; re-measure from the client to verify the actual impact. Also inspect intermediary hops to account for the time spent outside the handler.

## 6. Identifying Bottlenecks from Combined Signals

| Measured signal | Priority hypothesis | How to verify next |
|---|---|---|
| DNS/connect/TLS increases, handler stays fast | Network path or connection setup | Compare by network/region, new vs reused connections, RTT, and handshake errors |
| High TTFB; gateway also logs high upstream time | Slow service or waiting on dependencies | Trace handler, DB, downstream APIs, queues, and connection pools |
| High TTFB; fast service but gateway takes long | Queueing, retries, proxy, upstream path, or response delivery to client | Read per-hop logs, cache status, retry count, and forwarding times |
| Fast TTFB; slow content download | Large body, slow download network, or streaming | Check `Content-Length`/actual size, compression, bandwidth, and server write duration |
| Network finishes fast; UI still renders slowly | Parsing, JavaScript, or rendering | Browser Performance profiler, Long Tasks, post-response processing time |
| Only p95/p99 spikes, median stable | Load-dependent issues, resource contention, retries, or specific network regions | Break down by instance, route, region, load, cache HIT/MISS, status, and retries |

**Status code** is an additional diagnostic dimension: `429` may accompany rate limiting; `502/503/504` may accompany errors/timeouts at the gateway or upstream; `408` reflects an HTTP-layer timeout. Do not infer root cause solely from status code, and do not exclude failed or timed-out requests from latency statistics.

## 7. A Repeatable Investigation Workflow

1. **Define the symptom:** which operation is slow, from which start point to which end point, on which route/method/status, and how often; inspect p50, p95, p99, and error rate.
2. **Measure at the client:** capture a reliable waterfall or Resource Timing; record TTFB, total request time, body size, redirects, cache state, CORS preflight, retry count, and post-response render time.
3. **Obtain the request/trace ID:** use the ID to look up the exact request at the CDN, gateway, application, and dependencies. For retries, look up each attempt.
4. **Measure per hop:** inspect total hop duration and upstream call duration; separate cache HIT from MISS, check queues and timeouts. Do not subtract absolute timestamps across machines unless clocks are synchronized.
5. **Drill into the server:** inspect spans for the handler, DB, downstream APIs, and resource waits; follow the critical path so parallel spans are not double-counted.
6. **Change one variable and re-measure:** compare under the same method, body size, route, connection/cache state, and load conditions; verify both client latency and server telemetry.

### Common Pitfalls

- **Treating `client_total - server_duration` as "network latency":** the remainder also includes DNS/connection setup, proxies, caches, queues, transfer, and differing measurement scopes. Only draw firm conclusions when boundaries and spans align.
- **Subtracting timestamps from two different machine clocks:** clock skew, NTP adjustments, or timezones can shift timestamps. Use a monotonic clock to measure duration within a process; distributed traces need shared context and skew handling.
- **Summing all spans or `Server-Timing` entries:** parent spans enclose child spans, and parallel calls overlap. Compare the critical path instead of taking a raw sum.
- **Analyzing only successful requests:** timed-out, canceled, retried, or failed requests may be the slowest group and must be analyzed separately.
- **Comparing cache HIT with MISS or cold with warm connections:** the two cases traverse different paths; segment them before concluding.
- **Optimizing only p50:** users typically complain about the p95/p99 tail; slice by route, region, client network, instance, and peak load windows.

## 8. Self-Check

**Scenario A.** The client reports 900 ms TTFB, while the application logs a 120 ms handler. Can we conclude the network took 780 ms?

No. The remainder may include network traversal, proxy/gateway time, queueing, retries, measurement scope differences, and request upload time. You need telemetry from intermediate hops and traces for the same attempt.

**Scenario B.** `curl` outputs `time_namelookup=0.030`, `time_connect=0.100`, `time_appconnect=0.190`, `time_starttransfer=0.680`, `time_total=0.730`. How long did TCP and TLS take?

Assuming a measurement without special hops: TCP after DNS is roughly `0.100 - 0.030 = 0.070 s` (70 ms), TLS after TCP is roughly `0.190 - 0.100 = 0.090 s` (90 ms), and body download after the first byte is roughly 50 ms. Do not add cumulative milestones directly.

**Scenario C.** Does `Server-Timing: app;dur=400, db;dur=300` mean total server time is 700 ms?

No. If the database query ran inside the `app` scope, the 300 ms is already included in the 400 ms; understand the relationship between spans before summing durations.

**Key takeaway:** To pinpoint where an HTTP request–response is slow, always state **who is measuring, from which milestone to which milestone, for which exact request, and across which intermediate hops**. A waterfall points out suspects; per-hop traces and metrics verify the cause.
