# Separating DNS, Connect, TLS, Pool Wait, and Body Receive Times

## 1. Why Can't You Just Look at One Number: “HTTP Request Took 2 Seconds”?

In the **Request Observability** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, we design reliable HTTP clients for service-integration applications: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions.

A system calls the Catalog API and sees:

~~~text
GET https://catalog.partner.example/v1/items/SKU-17
HTTP 200
elapsed = 2,430 ms
~~~

The 2,430 ms figure **does not tell you the cause**. DNS might be slow, the connection might fail to establish, TLS negotiation might take time, the request might queue waiting for a connection pool slot, the origin might take long to process, or the response body might download too slowly. Simply raising `readTimeout` or `connectTimeout` to 10 seconds can mask the problem instead of solving it.

Example of two calls that both take roughly 2.4 seconds:

| Call | DNS | TCP connect | TLS | Pool wait | Send + wait headers | Read body | Interpretation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A: creates new connection | 900 ms | 600 ms | 400 ms | 0 ms | 300 ms | 200 ms | Suspect DNS/network/TLS |
| B: reuses connection | 0 ms | 0 ms | 0 ms | 1,500 ms | 600 ms | 300 ms | Suspect pool saturation |

*The table shows illustrative figures, with intervals constructed sequentially and non-overlappingly.* In real operations, you must know **which milestone** each metric measures and whether it overlaps with another metric before summing.

### 1.1. Learning Objectives

After this lesson, you can:

1. Draw the timeline of an outbound HTTP exchange from the moment the application requests sending until the body is consumed.
2. Distinguish DNS, pool wait, TCP connect, TLS handshake, request upload, TTFB/headers, and body download.
3. Understand why keep-alive/HTTP/2 connections, DNS caching, proxies, and redirects alter the timeline.
4. Separate time spent at the application layer, HTTP transport, and upstream server; avoid attributing unmeasured client time to “server latency”.
5. Use JDK `HttpClient` to measure header-ready and body-read durations honestly, along with phase-measurement limitations.
6. Enable and read per-phase Reactor Netty metrics when using Spring `WebClient`.
7. Understand what Spring `RestClient`, Micrometer Observation, and Apache HttpClient 5 do or do not provide automatically.
8. Design histograms, trace spans/events, sampling, low-cardinality labels, and error classifications.
9. Test DNS delay, pool starvation, TLS failure, slow headers, slow body, and cancellation with a local test setup.
10. Decide whether to resize pools, reduce fan-out, tune deadlines, or fix upstream issues based on measured signals.

### 1.2. Terminology to Distinguish

- **Logical operation**: a business action such as `getCatalogPage()`; may consist of multiple outbound calls or retries.
- **HTTP attempt/exchange**: one actual request sent over the transport; may reuse an existing connection.
- **Pool acquire**: obtaining permission to use a connection or stream for an exchange.
- **DNS resolution**: turning a hostname into an address to connect to; may hit a cache.
- **TCP connect**: the TCP handshake or corresponding transport connection setup; not synonymous with full TLS setup.
- **TLS handshake**: security negotiation and endpoint verification over TLS.
- **TTFB (time to first byte)**: time until the first byte of the response arrives at the defined observation point.
- **Headers-ready**: the moment the client library has finished reading/parsing response headers.
- **Body read/receive**: time spent consuming the response body; may include network, buffers, decompression, and application processing if measured broadly.
- **End-to-end duration**: total duration perceived by the caller for the entire operation, usually larger than a single attempt.

## 2. Basic HTTP Client Timeline

For an HTTPS request using a **new** connection, a simple illustrative model is:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Pool as Connection pool
    participant DNS as Resolver
    participant TCP as TCP layer
    participant TLS as TLS layer
    participant Origin as Upstream
    App->>Pool: Request exchange / acquire
    Note over Pool: Wait if no suitable capacity
    Pool->>DNS: Resolve hostname (if needed)
    DNS-->>Pool: Address
    Pool->>TCP: Connect (if new connection)
    TCP-->>Pool: Connected
    Pool->>TLS: TLS handshake (for HTTPS)
    TLS-->>Pool: Secure connection
    App->>Origin: Write request headers/body
    Origin-->>App: First response bytes
    Origin-->>App: Complete response headers
    Origin-->>App: Stream response body
    App-->>App: Decode, validate and close
~~~

Note: **the ordering of pool acquire and DNS is not identical across all implementations**. Some stacks resolve the hostname before selecting a route/pool, while others look up a pooled connection first and only resolve when opening a new socket. The diagram is a conceptual model, not a standard state machine specification for every JDK/Apache/Netty version.

### 2.1. Milestones to Record

~~~text
t0   Application starts logical call
t1   HTTP exchange is scheduled/subscribed
t2   Pool wait ends or connection creation begins
t3   DNS resolution completes (if executed)
t4   TCP connect completes (if executed)
t5   TLS handshake completes (if executed)
t6   Request headers/body finish writing
t7   First response byte observed
t8   Response headers finish parsing
t9   Response body reaches EOF / consumed
t10  Deserialize, validate, business adapter completes
~~~

**Do not assert that every milestone exists on every request.** On a keep-alive connection, there may be no new t3/t4/t5. On an error before headers or a cancellation while waiting in the pool, there may be no t8/t9. Callbacks in client libraries may also fail to expose all milestones at the same precision.

### 2.2. Defining the Durations

Along **one sequential exchange path** with complete timestamps:

\[
T_{\text{dns}} = t_{\text{dns-end}} - t_{\text{dns-start}}
\]

\[
T_{\text{tcp}} = t_{\text{connect-end}} - t_{\text{connect-start}}
\]

\[
T_{\text{tls}} = t_{\text{tls-end}} - t_{\text{tls-start}}
\]

\[
T_{\text{pool}} = t_{\text{acquired}} - t_{\text{acquire-start}}
\]

\[
T_{\text{headers}} = t_{\text{headers-ready}} - t_{\text{request-start}}
\]

\[
T_{\text{body}} = t_{\text{body-consumed}} - t_{\text{headers-ready}}
\]

These quantities **are not additive by default**: `T_headers` may already include pool/DNS/TCP/TLS/upload, and `T_pool` may include connect/TLS if the library defines “acquire” as “connection ready to use”. Only sum spans designed to be **non-overlapping** on the same attempt; represent parent/child relationships when overlap exists.

## 3. Two Different Paths: Fresh Connection vs. Reused Connection

### 3.1. First Call or No Suitable Connection in Pool

~~~text
Application queue / scheduler
  -> DNS (may hit/miss cache)
  -> TCP connect
  -> TLS handshake
  -> write request
  -> wait response headers
  -> consume response body
  -> decode/validate
~~~

Depending on the stack, waiting for a pool/permit can happen before DNS; TCP connect and TLS are **setup** steps to produce a usable channel and do not occur every time.

### 3.2. Reused Connection

~~~text
Application queue / scheduler
  -> acquire existing connection/HTTP2 stream
  -> write request
  -> wait response headers
  -> consume body
  -> decode/validate
~~~

On the reused connection path:

- DNS may **not be executed** for this exchange.
- TCP connect and TLS handshake may **not occur** on this exchange.
- Pool wait time can still be high if all connections/streams are busy.
- Latency can still be affected by network RTT/packet loss even without new connect/TLS.
- A reused connection can be stale and fail, leading to a new attempt or reconnect depending on library/policy.

Do not assign `dns_ms=0` to a call without evidence that DNS was **skipped**. When instrumentation does not support it, report `not_observed`; when a reliable reuse marker exists, you can report `skipped_reused_connection`.

### 3.3. Connection Reuse Differs from HTTP Response Caching

Reusing a socket/TLS connection does not mean returning a cached HTTP body. Conversely, a response cache hit may make no network call at all. Distinguish:

| Path | Network request? | New DNS/TCP/TLS? | Body source? |
| --- | --- | --- | --- |
| Fresh HTTPS connection | Yes | May have all three | Origin |
| Keep-alive connection reused | Yes | Usually no | Origin |
| New HTTP/2 stream on old connection | Yes | Usually no | Origin |
| Fresh local response cache hit | No | No | Cache |
| Cache revalidation receiving 304 | Yes | Depends on connection | Stored body + 304 metadata |
| Proxy cache hit | Client may still call proxy | Client→proxy depends on connection | Proxy cache |

That is why a latency table showing only `total_ms` without `cache_outcome` and `connection_reuse` easily leads to wrong conclusions.

## 4. DNS: Measuring Resolution, Understanding Cache, and Separating Delay Sources

DNS latency is the time the resolver needs to resolve/select a hostname into an endpoint address, not the time for the request to reach the server. It can be affected by:

- DNS caching in the JVM, native resolver, or OS.
- Slow DNS server responses, timeouts, retries, or network packet loss.
- Search domains, IPv4/IPv6 preferences, multiple records, and fallbacks.
- DNS-over-HTTPS or custom resolver configurations.
- Kubernetes/CoreDNS, service discovery, and local stub resolvers.
- DNS TTL and clients keeping pooled connections to old addresses.
- Proxies: the client might only resolve the **proxy** hostname while the proxy resolves the origin.

### 4.1. Do Not Time the Whole Request and Call It “DNS Time”

Wrong:

~~~java
long start = System.nanoTime();
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
long dnsMs = (System.nanoTime() - start) / 1_000_000;
~~~

This number includes many phases, even body download and decoding. The public JDK `HttpClient` API does not directly expose a per-request DNS/TCP/TLS/pool breakdown on each `HttpResponse`.

### 4.2. DNS Caching and Why 0 Does Not Mean the Same Thing

If the resolver cache already holds the address, a logical DNS lookup may be very fast or not hit the network. Distinguish:

- `dns_attempts_total`: count of instrumented resolver activity, if the stack emits data.
- `dns_resolution_duration`: duration observed by the recorder, not total network DNS packets.
- `dns_cache_hit`: attach only when the real resolver provides a signal; never infer it from low duration.
- `dns_failure`: NXDOMAIN, timeout, or other resolver error categories if classifiable.
- `dns_phase_absent`: no new DNS phase occurred, not `0 ms measured`.

### 4.3. DNS Does Not Necessarily Precede the Pool on Every Attempt

If the client selects an existing channel before re-resolving the hostname, DNS only appears when opening a new connection. However, a DNS IP change also **does not immediately** move old connections to the new address. Connection TTL, idle eviction, and endpoint draining determine when the client begins using the new IP.

### 4.4. Warning on Manual `InetAddress` Measurement

Running `InetAddress.getAllByName(host)` before an HTTP call and treating that as the `HttpClient`'s DNS time is methodologically flawed: it can warm the JVM DNS cache, and the HTTP transport may use a different resolver or a proxy. It is only a **synthetic probe**, not representative of a real request unless proven to share the exact same resolver path.

## 5. Pool Wait: Distinguishing Pending Acquire from Creating a New Connection

Connection pooling reuses sockets/HTTP/2 streams to avoid frequent setup overhead. When a request arrives without an eligible available connection/stream and policy prevents creating another, it may **wait in a pending queue**.

### 5.1. Causes of Increasing Pending Count

1. Pool `maxConnections` is low relative to concurrent load.
2. Upstream processing is slow, so connections stay held by long requests.
3. Response bodies are not read/closed, leaving socket/stream leases unreturned.
4. Large downloads share the same pool as small JSON calls.
5. Retry storms increase attempt counts and queueing.
6. HTTP/2 hits `max concurrent streams` or experiences flow-control throttling.
7. A global bulkhead/connection provider is saturated.
8. A dependency shares the pool with aggressive background tasks.

### 5.2. Pool Wait Does Not Mean Slow TCP Connect

| Observation | Possible explanation |
| --- | --- |
| Pending connections high, connect time low | Demand exceeds capacity; sockets themselves may be healthy |
| Pending near 0, connect time high | No queueing, but opening sockets is slow |
| Pending high, active connections near max | Pool saturation / slow downstream |
| Idle connections high, pending also high | Likely different routes/keys/pool partitions or instrumentation mismatch |
| High p99 pool wait after rollout | Changes in connection limits, load pattern, or body cleanup |
| High pending streams on HTTP/2 | Stream capacity bottleneck despite few TCP connections |

### 5.3. Optimize Before Increasing the Pool Size

Do not immediately bump `maxConnections` to 10,000. Check:

- Are bodies being consumed/released?
- Are there N+1 calls, fan-out, or retry amplification?
- Is the pool shared between streaming calls and fast API calls?
- What is the upstream limit on concurrent connections/streams?
- Are rate limiters and bulkheads configured properly?
- Did rising upstream service time increase the number of in-flight requests via Little's Law?

Estimate using Little's Law:

\[
L = \lambda W
\]

With an arrival rate of 200 requests/s and an average connection hold time of 0.25 s per exchange, steady state requires roughly 50 concurrent in-flight exchanges before accounting for headroom, bursts, HTTP/2 multiplexing, and queueing.

### 5.4. Pool Acquire Timeout Differs from Connect Timeout

`pendingAcquireTimeout` bounds waiting for capacity from the pool. `connectTimeout` bounds establishing a new connection. When a request queues for 800 ms in the pool and then spends 200 ms connecting, looking only at `connectTimeout` cannot explain the 1-second delay.

## 6. TCP Connect: Measuring Channel Establishment Separately

On a new connection, TCP connect involves SYN/SYN-ACK/ACK plus routing, firewall, load balancer, and NAT factors. Connect time can rise due to:

- Packet loss or retransmissions.
- IPv6/IPv4 failover, unreachable IP addresses.
- Network security rules or firewalls dropping packets.
- Overloaded proxy or load balancer near the client.
- Route changes or origin connection limits.
- Socket resource exhaustion, ephemeral ports, or SYN backlog.
- Process scheduling delay before the connect callback executes.

### 6.1. Do Not Divide Connect Time Across All Requests

If 95% of calls reuse connections, the connect timer only collects samples from the **5% of calls opening a new connection**. Comparing connect p99 against overall traffic-wide end-to-end p99 does not tell you how much of a typical request is spent connecting.

You should also record:

- `connections_opened_total` or equivalent from the stack.
- Reused vs. new connection ratio if instrumentable.
- A `tcp_connect_duration` histogram only for **new connection samples**.
- Connect failures by dependency/route/address family with low-cardinality labels.
- Connection lifetime, idle/active counts, and pool wait.

### 6.2. Proxies, Tunnels, and Connect Targets

With HTTPS over an HTTP CONNECT proxy, the client TCP socket may connect **to the proxy**, then establish a tunnel and perform TLS to the origin. The `connect_duration` measured by a socket recorder may only cover client→proxy, excluding tunnel establishment or origin TLS. In some deployments, SOCKS/forward proxies resolve hostnames differently from the client. Express `connect_target=proxy/origin` when evidence supports it; do not measure proxy connect and label it “TCP to upstream”.

### 6.3. TCP vs. HTTP/3

HTTP/3 runs over QUIC/UDP and **has no TCP handshake** like HTTP/1.1 or H2 over TCP. If a module/transport later adopts HTTP/3, replace timelines and metric names with QUIC/handshake semantics; never fabricate `tcp_connect_ms` for HTTP/3.

## 7. TLS Handshake: Only on Securing a New Connection

With HTTPS over TCP, the TLS handshake typically occurs after connect and before HTTP application data is sent (aside from protocol/version mechanisms like TLS 1.3 early data with their own constraints). The handshake may involve:

- Selecting protocol/cipher suite and ALPN (HTTP/1.1 vs. HTTP/2).
- Verifying certificate chain, trust, hostname, and expiry.
- mTLS client certificates in systems that require them.
- Key exchange and cryptographic cost.
- OCSP/CRL/revocation checking depending on stack/policy.
- TLS session resumption when a valid session exists.
- Proxy tunnels and intermediate configurations.

### 7.1. TLS Time Is Not Total HTTPS Request Time

A reused TLS connection can carry hundreds of HTTP requests without **re-handshaking**. If the TLS timer p95 is high, first inspect the new-connection ratio, rotation, connection churn, TLS resumption, and CPU/trust validation.

### 7.2. Do Not “Fix” Slow TLS by Disabling Verification

Disabling hostname verification or installing a trust-all manager is a security vulnerability. If TLS failures rise, diagnose certificate chains, SNI/ALPN, expiry, clocks, truststores, mTLS credentials, and protocol compatibility instead of disabling protections.

### 7.3. TLS Failures Before an HTTP Status

If the handshake fails, **there is no HTTP response status** from the origin. Metrics and tracing need `outcome=TLS_FAILURE` or an equivalent error class; never fabricate `http.status=500`.

### 7.4. Resumption and Certificate Rotation

TLS resumption can speed up handshakes, though caching/session policies depend on JDK/Netty/provider. Certificate rotation can cause fresh connections to hit handshake failures while reused connections continue working; comparing fresh vs. reused samples helps isolate the cause.

## 8. From Request Upload to TTFB, Headers-Ready, and Body EOF

Once a usable connection/stream is obtained:

~~~text
request write start
  -> request headers sent
  -> request body upload (if POST/PUT)
  -> server/proxy receives & processes
  -> first response byte (TTFB)
  -> complete response headers available
  -> response body bytes/stream consumed
  -> JSON parsing/validation/business mapping
~~~

### 8.1. TTFB Is Not Always Equivalent to Server Compute Time

TTFB can include request upload, network RTT, proxy/CDN queues, upstream work, response scheduling, and client read/event-loop delays. If measured from request start, TTFB can also include **pool/DNS/connect/TLS**. Therefore, always publish the **start marker** of TTFB.

For example:

- `ttfb_from_request_start`: from when the app starts the HTTP exchange to the first response byte.
- `ttfb_after_upload`: from when the request body finishes writing to the first response byte.
- `headers_ready_after_send`: time until the library returns headers.

These numbers are not interchangeable. Many APIs only expose `headers_ready`, without exposing exact first-byte timing.

### 8.2. Body Bytes vs. Body Processing

`body_receive_time` ideally measures receiving bytes over the network. However, client apps commonly measure from headers-ready until reading EOF, which includes:

- Network delivery, TCP/HTTP/2 flow control.
- Pooled buffer scheduling and backpressure.
- Decompression if the library enables gzip.
- Consumer read speed and inline parsing if performed together.
- Disk I/O if writing a file in the same loop.

Thus `body_consume_duration` is a more honest label than `pure_network_download_ms` when independent transport events are absent.

### 8.3. Small Bodies Can Still Be Slow

A 2 KiB JSON payload can still take 2 seconds after headers if the server drips bytes or the client event loop is blocked. Conversely, a 100 MiB body can download quickly on a local network while JSON parsing/mapping is slow. Dashboards should include bytes, body time, parse time, and CPU/resource pressure.

### 8.4. Status 204/304 or HEAD

Valid responses may **carry no body**. 304 belongs to cache revalidation, not a “failed download”. 204 also has no content. Body duration does not occur or is negligible; do not infer a timeout from zero body bytes.

### 8.5. Infinite or Long-Lived Streaming

Server-Sent Events, streaming downloads, and long polling do not share the same “completion” definition as a JSON request. A 30-minute request span can be completely normal. Measure setup/headers-ready, byte intervals, idle gaps, time-to-first-event, and cancel/EOF separately instead of forcing them into a 300 ms JSON SLO.

## 9. Do Not Double-Count Timers: Parent Duration vs. Phase Spans

A common dashboard mistake is summing all timers:

~~~text
http_client_duration         900 ms
dns_resolution_time           50 ms
pool_acquire_time            100 ms
tcp_connect_time              80 ms
tls_handshake_time            70 ms
http_response_time           650 ms
body_consume_time            150 ms
~~~

And concluding the total duration was 2,000 ms. That is wrong: HTTP total and response timers may already **encompass** several of the other phases.

### 9.1. Hierarchical Trace

~~~text
Logical operation: getCatalogPage            1020 ms
  └─ outbound attempt                          900 ms
       ├─ pending pool capacity                100 ms
       ├─ new connection creation              200 ms
       │    ├─ DNS resolution                   50 ms
       │    ├─ TCP connect                      80 ms
       │    └─ TLS handshake                    70 ms
       ├─ write request / wait for headers     420 ms
       └─ consume response body                180 ms
  + application mapping/business validation   120 ms
~~~

**This is an illustrative timeline**, constructed so the intervals have clear meanings. In a given client implementation, pool acquire may enclose connection creation, in which case the connection-creation span must sit **inside** acquire rather than summing both.

### 9.2. Measurement Contract for Every Timer

Before naming a timer, define:

1. Exact library start event and end event.
2. Unit of measurement (nanos, milliseconds, seconds).
3. Scope: logical operation, physical HTTP attempt, pool acquire, or new connection.
4. Whether queue/event-loop scheduling is included.
5. Whether request upload, response body, and parse/IO are included.
6. Whether it overlaps with or encloses another metric.
7. Whether it is emitted on connection reuse, cache hit, DNS failure, or cancellation.
8. Whether the metric is collected on the client, proxy, or upstream server.
9. Whether error/cancelled samples are recorded in the histogram.
10. Whether labels protect sensitive data and bound cardinality.

Without a measurement contract, a dashboard full of metric names can still lead to wrong diagnoses.

### 9.3. Absent Duration Differs from Zero Duration

- A reused connection may have no new DNS/TCP/TLS phase.
- An attempt failing on DNS has no HTTP response status or body duration.
- A request cancelled while waiting in the pool may have no TCP connect sample.
- A client-side HTTP cache hit may have no network attempt.
- A new HTTP/2 stream usually performs no new TLS handshake.

For “not observed” data, use `not_observed` or schema-level absence; **do not emit 0 values** that drag down averages.

## 10. JDK HttpClient: What the Public API Can Measure

JDK `java.net.http.HttpClient` provides `send()/sendAsync()`, connect timeout, per-request timeout, and multiple `BodyHandlers`. However, public `HttpResponse` **does not automatically expose per-request DNS milliseconds, TCP connect milliseconds, TLS handshake milliseconds, or pool-acquire milliseconds**.

### 10.1. `BodyHandler` Determines When the Response Completes

| Handler | When is the response returned? | Timing implication |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Body has been received and decoded | `send` duration includes body |
| `BodyHandlers.ofByteArray()` | Body has been collected into array | `send` duration includes body |
| `BodyHandlers.ofInputStream()` | Headers read; body may not be finished | Caller body consumption can be measured separately |
| `BodyHandlers.ofFile(...)` | Body subscriber wrote the file | `send` duration includes file/body processing |
| `BodyHandlers.ofPublisher()` | Provides publisher to consume body separately | Subscriber/caller must manage request/cancel |

The JDK Javadoc explicitly states that with `ofInputStream()`, the response object is returned **after headers**, without waiting for the entire body. You must read to EOF or call `close()` to release resources.

### 10.2. Example Code: Headers-Ready vs. Body-Consumed

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class JdkStageTiming {
    private static final int MAX_BYTES = 256 * 1024;

    public record Result(
            int status,
            long toHeadersNanos,
            long consumeBodyNanos,
            int bytes) {}

    public static Result get(
            HttpClient client, URI fixedTrustedUri)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest
                .newBuilder(fixedTrustedUri)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        long t0 = System.nanoTime();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long tHeaders = System.nanoTime();

        try (InputStream stream = response.body()) {
            byte[] bytes = stream.readNBytes(MAX_BYTES + 1);
            long tBody = System.nanoTime();

            if (bytes.length > MAX_BYTES) {
                throw new IOException(
                        "Response body exceeds bound");
            }

            Result result = new Result(
                    response.statusCode(),
                    tHeaders - t0,
                    tBody - tHeaders,
                    bytes.length);

            // For local testing illustration only:
            System.out.println("headers_ms="
                    + TimeUnit.NANOSECONDS.toMillis(
                            result.toHeadersNanos()));
            System.out.println("body_ms="
                    + TimeUnit.NANOSECONDS.toMillis(
                            result.consumeBodyNanos()));

            return result;
        }
    }
}
~~~

### 10.3. Interpreting Results Accurately

- `toHeadersNanos` includes phases occurring before headers arrive on the attempt, such as pool/DNS/TCP/TLS, request send, and server/proxy wait. It is **headers-ready latency**, not precise wire TTFB.
- `consumeBodyNanos` is the time the caller spends reading/consuming the body, which can include network/buffers/processing; it is not pure TCP transfer time.
- JSON parsing after reading the stream requires a separate timer.
- If `client.send` throws an exception before headers, record `elapsed_to_failure` and error kind in production `catch/finally`; do not fabricate an HTTP status.
- If the response body is oversized, record outcome `BODY_LIMIT_EXCEEDED` and close the stream.
- Use `System.nanoTime()` for elapsed measurements, not wall-clock differences from `Instant.now()`.
- Keep sufficient resolution in histograms; do not round all sub-millisecond durations down to 0 ms.

### 10.4. Transport Reuse and Version Note

~~~java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkStageTiming.Result timing = JdkStageTiming.get(
        transport,
        URI.create(
                "https://catalog.partner.example/v1/items/SKU-17"));
~~~

Do not create a new client per request. Java 21 adds `close/shutdown` lifecycle APIs for `HttpClient`, whereas Java 17 differs. Read/close the `InputStream` properly; request timeout and connect timeout do not replace an application-controlled deadline for steps after receiving the response.

### 10.5. What Cannot Be Inferred from This Code

You do not get accurate per-request `dns_ms`, `connect_ms`, `tls_ms`, and `pool_acquire_ms`. You cannot deduce them by subtracting `toHeadersNanos - responseTimeout`. To get stage metrics, choose a transport with corresponding hooks/metrics and verify them at runtime.

## 11. Spring RestClient: Whole-Exchange Observation vs. Phase Metrics

Spring `RestClient` can emit a Micrometer Observation such as `http.client.requests` when an `ObservationRegistry` and monitoring backend are configured. This observation describes the **framework client exchange**, not automatically a DNS/TCP/TLS/pool breakdown.

### 11.1. Attaching `ObservationRegistry` and Request Factory

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkTransport);

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .requestFactory(factory)
        .observationRegistry(observationRegistry)
        .build();
~~~

`observationRegistry` is created/injected by the application; appropriate Micrometer handlers/exporters are needed for metrics/traces to appear. Creating a registry alone does not guarantee Prometheus receives data. Using the JDK request factory also does not emit DNS/pool/TLS breakdowns just because Spring has observations.

### 11.2. `exchange` Callback Measuring Headers-Ready and Body-Consumed

~~~java
import java.io.IOException;
import org.springframework.http.MediaType;

record RestTiming(
        int status, long toHeadersNanos,
        long bodyConsumeNanos, int bytes) {}

RestTiming getTimed(RestClient client, String itemId) {
    if (itemId == null ||
            !itemId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid ID");
    }

    long t0 = System.nanoTime();

    return client.get()
            .uri("/v1/items/{id}", itemId)
            .accept(MediaType.APPLICATION_JSON)
            .exchange((request, response) -> {
                long headersReady = System.nanoTime();

                byte[] data = response.getBody()
                        .readNBytes(256 * 1024 + 1);
                long bodyRead = System.nanoTime();

                if (data.length > 256 * 1024) {
                    throw new IOException(
                            "Response exceeds byte limit");
                }

                return new RestTiming(
                        response.getStatusCode().value(),
                        headersReady - t0,
                        bodyRead - headersReady,
                        data.length);
            });
}
~~~

Limitations: `headersReady` measures when the callback receives `ClientHttpResponse`, not wire-level first byte. `bodyRead` measures the application reading the body, not pure network. `exchange()` handles statuses itself; `retrieve()` handlers do not apply. Note that if you need to classify statuses 404/429/503 yourself, branch before decoding JSON.

### 11.3. Interceptors Do Not Guarantee Including the Body Stream

A `ClientHttpRequestInterceptor` measuring from `execution.execute(req, body)` until returning `ClientHttpResponse` may **not yet have consumed the response body**, depending on the request factory. Do not name that duration “full network download” unless wrapping and managing the input stream lifecycle.

### 11.4. Different Transports Provide Different Phase Visibility

`RestClient` can use JDK, Apache HC5, or another request factory depending on Boot/classpath. If you want Apache HC5 pool wait, instrument the Apache pool/manager; if you want Netty DNS/TLS phases, you need Netty-based transport metrics. Do not assume every `RestClient` automatically exposes five timers at the request level.

## 12. Spring WebClient: Subscription, Headers, and Body Have Different Timestamps

Spring `WebClient` is commonly used with Reactor Netty and lets you measure both HTTP client observations and transport metrics. In reactive code, the time a publisher is constructed **is not** when the network request runs. Placing a timestamp too early may include time the publisher sits idle before subscription.

### 12.1. Using `Mono.defer` to Anchor at Subscription

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ReactiveTiming(
        int status,
        long toHeadersNanos,
        long bodyConsumeNanos,
        int bytes) {}

Mono<ReactiveTiming> measureOnce(
        WebClient client, String itemId) {

    if (itemId == null ||
            !itemId.matches("[A-Za-z0-9_-]{1,64}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid ID"));
    }

    return Mono.defer(() -> {
        long t0 = System.nanoTime();

        return client.get()
                .uri("/v1/items/{id}", itemId)
                .exchangeToMono(response -> {
                    long headersReady = System.nanoTime();

                    return response.bodyToMono(byte[].class)
                            .defaultIfEmpty(new byte[0])
                            .map(body -> {
                                long consumed = System.nanoTime();
                                if (body.length > 256 * 1024) {
                                    throw new IllegalStateException(
                                            "Response too large");
                                }
                                return new ReactiveTiming(
                                        response.statusCode().value(),
                                        headersReady - t0,
                                        consumed - headersReady,
                                        body.length);
                            });
                });
    });
}
~~~

### 12.2. Interpretation and Limitations

1. `Mono.defer` starts the clock when subscription occurs.
2. The `exchangeToMono` callback provides `ClientResponse` and headers; this is a library-side milestone, not exact first wire byte.
3. `bodyToMono(byte[].class)` buffers the body in memory. Use this example only for small JSON **with codec limits configured**. To hard-cap bytes while streaming, use a bounded `Flux<DataBuffer>` pipeline and manage release/cancellation per API.
4. `map` here runs after the body is buffered; `bodyConsumeNanos` includes network/buffer/scheduler overhead, not pure network.
5. If DNS/TCP/TLS/HTTP exchange fails before headers, the callback never runs; production needs `doOnError`/`doFinally` or an observation end handler recording `elapsed_to_failure`.
6. With `retryWhen`, one logical operation subscription can resubscribe and create multiple HTTP attempts; instrument attempts and operations in separate scopes.
7. SSE/file streaming needs time-to-first-event, per-chunk timing, throughput, idle gaps, and time-to-cancel/EOF; do not use `byte[]` for huge payloads.
8. Spring observation `http.client.requests` and Reactor Netty `response.time` have different scopes/milestones. Never add both together.

### 12.3. Configuring WebClient Observation

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

You must register Registry handlers and metrics/tracing exporters per your actual stack; creating a registry alone does not ship spans/metrics to a backend. To capture transport phases, enable Reactor Netty metrics on the connector as shown next.

## 13. Reactor Netty: Native Metrics for DNS, Connect, TLS, and Body

The Reactor Netty HTTP client supports Micrometer metrics. Documented meter names (verify against your exact deployed version):

| Metric | Type / meaning | When sampled |
| --- | --- | --- |
| `reactor.netty.http.client.address.resolver` | Timer for hostname/address resolution | Resolver activity is recorded |
| `reactor.netty.http.client.connect.time` | Timer for connecting to remote address | New connection created |
| `reactor.netty.http.client.tls.handshake.time` | Timer for TLS handshake | TLS handshake occurs |
| `reactor.netty.http.client.data.sent.time` | Timer recording HTTP request data | Client sends data |
| `reactor.netty.http.client.data.received.time` | Timer consuming HTTP response data | Incoming data events occur |
| `reactor.netty.http.client.response.time` | Timer for request/response at Netty layer | Exchange is instrumented |
| `reactor.netty.http.client.data.sent` | DistributionSummary of bytes sent | Data is sent |
| `reactor.netty.http.client.data.received` | DistributionSummary of bytes received | Data is received |
| `reactor.netty.http.client.errors` | Counter of errors | Recorder logs an error |

**Do not equate `response.time` = TTFB.** Documentation describes it as total time for the request/response per the HTTP client metrics recorder. It can differ from application elapsed time and from when the caller reads/parses JSON. `data.received.time` also differs from a `System.nanoTime()` timer wrapping a body decoder.

### 13.1. Enabling Micrometer for HTTP Client and Pool

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("catalog-pool")
                .maxConnections(50)
                .pendingAcquireMaxCount(100)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .metrics(true)
                .build();

HttpClient transport = HttpClient.create(pool)
        .responseTimeout(Duration.ofSeconds(4))
        .metrics(true, actualUri -> {
            if (actualUri.startsWith("/v1/items/")) {
                return "/v1/items/{id}";
            }
            return "/other";
        });

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();
~~~

Pool/timeout values are illustrative, not defaults. The code shows application setup; in Spring production, use beans with an **owner that disposes custom `ConnectionProvider` instances on shutdown**. Metrics will not appear automatically if the application lacks an appropriate Micrometer integration/registry/exporter.

### 13.2. Why Enable in Two Places?

- `ConnectionProvider.metrics(true)`: pool gauges and pending-acquire timer.
- `HttpClient.metrics(true, uriMapper)`: resolver/connect/TLS/data/response metrics.
- `WebClient.builder().observationRegistry(...)`: Spring HTTP exchange observation.

These three layers complement one another; they are **not the same timer**. When enabling multiple instrumentation hooks, check to avoid duplicate spans and tag explosion.

### 13.3. URI Label Cardinality

Never use full paths containing customer IDs, order IDs, access tokens, or arbitrary queries as tags. For instance, `/v1/items/SKU-17` should map to route template `/v1/items/{id}`. Add a meter filter capping URI tag values, such as `MeterFilter.maximumAllowableTags(...)` depending on Micrometer version.

### 13.4. Exporters Can Rename Metrics

Dot-separated Micrometer meters can turn into underscored Prometheus names with suffixes like `_seconds_count`/`_seconds_sum` or histogram buckets. **Verify actual metric names at runtime** before writing queries. If a metric has no samples on a reused connection, that may be expected rather than a scrape failure.

## 14. Reactor Netty: Pool Wait and HTTP/2 Streams

Key `ConnectionProvider` meters:

| Metric | Type | Purpose |
| --- | --- | --- |
| `reactor.netty.connection.provider.total.connections` | Gauge | Total connections in provider |
| `reactor.netty.connection.provider.active.connections` | Gauge | Connections currently in use |
| `reactor.netty.connection.provider.idle.connections` | Gauge | Idle connections |
| `reactor.netty.connection.provider.max.connections` | Gauge | Active connection limit |
| `reactor.netty.connection.provider.pending.connections` | Gauge | Pending acquire requests waiting |
| `reactor.netty.connection.provider.max.pending.connections` | Gauge | Queue limit |
| `reactor.netty.connection.provider.pending.connections.time` | Timer | Pending acquire duration |
| `reactor.netty.connection.provider.connections.lifetime` | Timer | Connection lifetime |
| `reactor.netty.connection.provider.active.streams` | HTTP/2 Gauge | Active streams |
| `reactor.netty.connection.provider.pending.streams` | HTTP/2 Gauge | Streams waiting to open |

Depending on version, H1/H2/H3 protocol, and configuration, some metrics may not exist. Specifically, **active/pending streams** are not metrics of a typical HTTP/1.1 connection pool.

### 14.1. Diagnosing with Multiple Metrics

~~~text
active connections       = 50
max connections          = 50
pending connections      = 180
pending-acquire p95      = 400 ms
tcp-connect p95          = 15 ms
~~~

This case **points to pool capacity or downstream holding slots too long**, not slow TCP connect. Check body cleanup, N+1/fan-out, retries, long-running streams, and upstream latency before raising `maxConnections`.

### 14.2. Gauge vs. Timer

`pending.connections` is a snapshot of requests waiting at scrape time. `pending.connections.time` is a histogram/timer of acquire samples. A Gauge reading 0 at one scrape does not prove there were no 300 ms pool waits between scrapes.

### 14.3. Pending Timer Does Not Necessarily Cover Setup Time

Documentation calls `pending.connections.time` the **time spent in pending acquire state**. It does not automatically include all DNS, TCP, TLS, and request waiting. Do not label `pool_wait_ms` for the entire “request start → usable connection” interval if that interval contains separately measured setup phases.

### 14.4. HTTP/2 Can Saturate Streams Despite Few Sockets

A single HTTP/2 TCP/TLS connection can multiplex many streams. If `max concurrent streams` is reached, requests can wait for a stream even when `active.connections` is low. Observe stream metrics, flow control, upstream H2 settings, and workload characteristics rather than tweaking `maxConnections` alone.

## 15. Apache HttpClient 5: Pool Stats Are State Snapshots, Not Durations

If Spring `RestClient` uses classic Apache HC5, `PoolingHttpClientConnectionManager` exposes pool snapshots. Example:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolStats;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

PoolStats stats = manager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int maximum = stats.getMax();
~~~

`getTotalStats()` provides a snapshot of leased/available/pending/max; it is **not a per-request duration** and does not tell you how many milliseconds DNS/TCP/TLS took.

### 15.1. What Else Is Needed to Measure Acquire Duration Accurately?

- Instrument per-connection lease/acquire lifecycles using hooks or wrapper APIs supported in your Apache version.
- Do not multiply `getPending()` by the scrape interval and call it per-request wait time.
- If you only have pool snapshots, label it `pool_pressure` rather than claiming `pool_wait_ms`.
- Separate HTTP response status/headers/body consumption via an adapter/response handler.
- Avoid writing a custom `ConnectionManager` unless you fully understand lifecycle and pool contracts.

### 15.2. Example Using a Pool with Classic Client

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

try (CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .build()) {
    // Perform GET with an appropriate response handler.
    // Collect pool stats from manager in a separate metrics collector.
}
~~~

Resource ownership rule: for a dedicated manager, the client/pool must be closed at the proper time. If a connection manager is shared across multiple Apache clients, use `setConnectionManagerShared(...)` per version/lifecycle contract and have one owner close the manager rather than closing it while another client still uses it.

### 15.3. Comparing the Two Stacks

| Need | Reactor Netty | Apache HttpClient 5 classic |
| --- | --- | --- |
| DNS timer | Native metric when instrumented | Cannot infer per-call DNS from `PoolStats` |
| TCP connect timer | Native metric when instrumented | Needs appropriate hooks/wrappers |
| TLS timer | Native metric when instrumented | Needs appropriate hooks/wrappers |
| Pool pending gauge | `ConnectionProvider` metric | `PoolStats` snapshot |
| Pool pending timer | Native metric | Needs extra instrumentation for per-acquire |
| Headers/body app timer | `WebClient` `exchangeToMono` + consume | Response handler/caller instrumentation |

Do not choose a library solely for a metric name; weigh API needs, security, connection behavior, version compatibility, and operational cost.

## 16. A Useful Measurement Schema: Scope, Unit, Denominator, and Outcome

To analyze latency, separate at least two groups:

**Logical operation metrics**

~~~text
operation = catalog.getItem
start = application decision to fetch
end = domain result/failure decided
attempts = 1..N
overallDeadline = 3000ms
~~~

**Transport/HTTP attempt metrics**

~~~text
attempt = 1
dependency = catalog
protocol = h1/h2 when known
connection = reused/new/unknown
dns/connect/tls phases = observed or absent
headersReady/bodyConsumed = client-observed
outcome = http_200 / dns_error / tls_error / pool_timeout / cancel ...
~~~

Do not mix logical operation p95 with connect-sample p95 as if they share the same population.

### 16.1. Illustrative Data Schema

~~~json
{
  "event": "outbound_http_attempt",
  "dependency": "catalog",
  "route": "/v1/items/{id}",
  "operation": "getCatalogItem",
  "attempt": 1,
  "protocol": "h2",
  "connectionMode": "REUSED",
  "networkStatus": 200,
  "outcome": "COMPLETE",
  "durationMs": {
    "attempt": 412,
    "headersReady": 240,
    "bodyConsume": 172
  },
  "phases": {
    "dns": "NOT_OBSERVED_REUSED",
    "tcpConnect": "NOT_OBSERVED_REUSED",
    "tlsHandshake": "NOT_OBSERVED_REUSED",
    "poolPending": "NOT_OBSERVED"
  },
  "responseBytes": 38000
}
~~~

This is an **illustrative application format**, not JSON automatically emitted by OpenTelemetry/Micrometer. Do not infer “REUSED” from missing DNS if the transport does not provide a reliable reuse signal.

### 16.2. Recording Null/Absence for Phases That Did Not Occur

A more compact representation:

| Phase | Duration | State |
| --- | --- | --- |
| DNS | absent | reused/unknown |
| TCP connect | absent | reused/unknown |
| TLS | absent | reused/unknown |
| Pending pool | 16 ms | measured |
| Headers-ready | 240 ms | measured application |
| Body consume | 172 ms | measured application |

Do not fabricate `dns_ms=0, tcp_ms=0, tls_ms=0` for every reused call and then use that average to claim DNS/TCP/TLS are “super fast”.

### 16.3. Recording Attempts Under a Logical Operation

A retried GET might look like:

~~~text
catalog.getItem logical duration 1100 ms
  attempt 1: TLS handshake failure after 350 ms
  backoff: 200 ms
  attempt 2: 200 OK, headers-ready 350 ms + body 200 ms
~~~

Logical duration includes backoff, scheduling, and validation; do not look only at attempt 2 as the time the caller actually waited. For mutations, retries must adhere to idempotency and remote outcome policies.

## 17. Tracing with OpenTelemetry: HTTP Spans and Phase Events

OpenTelemetry HTTP client instrumentation typically creates a span for an outbound HTTP exchange with attributes for method, sanitized route/URL, status/error, and peer information per semantic conventions.

### 17.1. Useful Spans

~~~text
CheckoutUseCase (logical span)
  └─ CatalogPort.getProduct (dependency logical span)
      ├─ attempt 1 HTTP client span (failed)
      │   ├─ event: pool acquire waited (if instrumented)
      │   ├─ event: DNS failure
      │   └─ status: error
      ├─ retry backoff 200ms
      └─ attempt 2 HTTP client span (success)
          ├─ event: new connection setup (if instrumented)
          ├─ event: headers ready
          ├─ event: response body consumed
          └─ status: HTTP 200
~~~

This is a target trace model, **not spans automatically emitted by OpenTelemetry on every client**. DNS/pool/TLS events require real instrumentation from the transport; when absent, do not draw “synthetic measured spans”.

### 17.2. Parent/Child and Phase Overlap

If `pool.acquire` encloses connect/TLS, represent it as:

~~~text
http.attempt
  └─ pool.acquire
      ├─ pool.capacity.wait
      └─ connection.create
           ├─ dns
           ├─ tcp
           └─ tls
~~~

If your stack decomposes differently, keep the true events rather than forcing the trace into an idealized shape. Use span durations from real events rather than subtracting p95 metrics.

### 17.3. Linking Traces with Logs and Metrics

A trace ID lets you inspect a specific attempt alongside aggregate metrics (pool gauge, DNS timer). However, not every metric histogram sample links to a trace ID; if using exemplars, verify sampling and exporter behavior.

Low-cardinality tags:

- `dependency=catalog`
- `operation=getItem`
- `route=/v1/items/{id}`
- `outcome=tls_error`
- `protocol=h2`
- `connection_mode=reused/new/unknown` if a reliable source exists.

Avoid full raw query/URLs, tokens, cookies, emails, customer/order IDs, unnecessary private IPs, and mTLS material in labels/spans. Standard OpenTelemetry attributes can evolve across versions; apply the semantic conventions matching your SDK.

### 17.4. Sampling Does Not Change Aggregate Measurements

Tracing may use sampling (e.g., a small fraction of requests), whereas metric counters/histograms can cover broader traffic. Do not take 10 sampled traces and claim system-wide p99 is exact. Traces explain individual cases; metric histograms show distributions.

## 18. Per-Stage Timeouts vs. End-to-End Deadlines

Timeouts must align with where delays occur:

| Timeout | Typically protects | Does not replace |
| --- | --- | --- |
| DNS resolver/query timeout | Waiting on lookup/resolution | TCP connect timeout |
| Pool pending-acquire timeout | Waiting for connection/stream slot | DNS/connect/response deadline |
| TCP connect timeout | Establishing new connection | Reading response body |
| TLS handshake timeout | TLS negotiation | Waiting for headers/body |
| Response timeout | Per library semantics, usually around waiting for response/read | Logical deadline for whole workflow |
| Read-idle timeout | Receiving no bytes for an interval | Absolute body completion deadline |
| Request/attempt timeout | One exchange per client contract | Total retries/backoff/calls |
| Logical operation deadline | Entire use case, retries, parsing, downstream calls | Individual resource limits |

**Check specific APIs and versions** to see whether response timeout covers the full body or idle gaps. The same name `readTimeout` across JDK factory, Apache, Netty, or OkHttp can have different semantics.

### 18.1. Total Deadline Is Not the Max of Child Timeouts

An operation with a 3 s budget:

~~~text
pool wait = 300ms
DNS       = 100ms
TCP       = 150ms
TLS       = 200ms
upload    = 100ms
headers   = 900ms
body      = 800ms
parse     = 200ms
total     = 2750ms
~~~

If 250 ms remain and a retry is configured with a 3 s timeout, the operation can breach its SLA unless the remaining deadline is propagated.

### 18.2. Retries Do Not Replenish the Global Budget

~~~java
long started = System.nanoTime();
long budgetNanos = Duration.ofSeconds(3).toNanos();

// Before each attempt:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new DeadlineExceededException();
}

// Per-attempt settings must be smaller than remaining,
// accounting for backoff, parsing, and downstream follow-ups.
~~~

`DeadlineExceededException` is an illustrative domain/application abstraction. Mutating a shared global `HttpClient` per attempt is not recommended; apply request/operation-specific timeouts via supported APIs appropriate to your stack.

### 18.3. Timeout Errors Have No HTTP Status

- Pool acquire timeout: the request never got a usable connection.
- DNS error: never connected to origin.
- Connect timeout: socket connect did not complete.
- TLS handshake timeout: no secure channel established.
- Read timeout after sending POST: **remote outcome unknown** if side effects may have happened.
- Application deadline exceeded: a transport exchange may still be running if cancellation did not propagate.

Record `phase_at_failure` and `outcome` when the stack provides evidence; do not assign a fake 500 to every timeout.

### 18.4. Do Not Raise Timeouts Before Analyzing Distributions

If DNS p99 spikes, increasing body read timeout does not fix DNS. If pool pending p99 spikes because response bodies are not closed, raising connect timeout helps even less. Choose interventions for the right phase and verify p95/p99/call counts, not just reduced exception counts.

## 19. HTTP/1.1, HTTP/2, Connection Coalescing, and Multiplexing

### 19.1. HTTP/1.1 Persistent Connections

Typically one HTTP/1.1 connection serves sequential requests via keep-alive. Until a response body is consumed/closed, the connection may not be free for reuse. Pool capacity usually correlates closely with in-flight exchanges, depending on implementation.

### 19.2. HTTP/2 Multiplexing

One HTTP/2 connection can carry many concurrent streams. Therefore:

- One TCP/TLS connection **does not** serve only one request at a time.
- `maxConnections=20` does not directly mean at most 20 concurrent HTTP requests.
- Capacity waits can happen due to HTTP/2 `max concurrent streams` even with low socket counts.
- HTTP/2 flow control and prioritization can affect body delivery.
- One failing stream does not necessarily kill the connection; a connection-level `GOAWAY`/close can affect many streams.

View connection + stream metrics together when your stack supports them.

### 19.3. Connection Coalescing

Some HTTP/2 clients can coalesce requests to eligible origins over one connection when TLS/certificate/authority/routing constraints permit. Therefore, “one host creates one TLS handshake” is not always true. Never mix credentials or cached/private state across origins merely because the transport shares a connection; evaluate library security boundaries.

### 19.4. ALPN and Protocol Fallback

The TLS handshake can negotiate HTTP/2 or HTTP/1.1 via ALPN. A server rollout changing protocols can change connection reuse, stream concurrency, queue wait, and body flow-control; monitor `protocol` when available rather than only comparing aggregate latency before/after.

### 19.5. HTTP/3 Needs a Different Timeline

HTTP/3 uses QUIC/UDP and has no TCP connect like H1/H2-over-TCP. When enabling H3, adjust phase names and metrics for QUIC setup and TLS integration; never display a fake `tcp_connect_ms`.

## 20. Request Upload/Write and Server Processing: The Most Misattributed Part

For a small JSON GET, request upload is usually tiny. For a 500 MiB multipart/stream POST, it can dominate total time:

~~~text
POST /files
headers sent
upload 500 MiB over slow link
server validation
first response header
response body
~~~

### 20.1. Do Not Label Elapsed-to-Headers as “Server Processing”

If `headersReady = 3s` while upload took 2.5 s, the server may have spent only a few hundred ms processing. You need request-body upload timing, bytes-sent, and backpressure; if the stack does not expose them, report “unknown split” rather than claiming server CPU is slow.

### 20.2. TTFB Has Multiple Definitions in Practice

- From request initiation to first response byte: may include pool/DNS/connect/TLS.
- From request fully sent to first response byte: focuses on network RTT/proxy/server wait after upload.
- From connection ready to first response byte: includes request write + upstream response.
- From headers ready: **is not** TTFB, as it is already past the first byte.

Do not compare dashboards from two clients if one uses “first byte since request start” and the other uses “headers completion since send”.

### 20.3. Server Timing Headers Are Only Supplementary

An upstream may send `Server-Timing` or trace context. That is server/intermediary-side data that can help separate DB/cache/service processing, but:

- It is not guaranteed to exist or be trustworthy across every vendor.
- It excludes client-side pool/DNS/TCP/TLS.
- There may be multiple intermediaries or server clock skew.
- Do not blindly subtract `Server-Timing` from client total and call the remainder “network”.

If distributed traces span both client and upstream, compare durations of well-defined spans, and avoid computing one-way network time from unsynchronized wall clocks across two hosts.

## 21. Reading Response Body, Decompression, Parsing, and Persistence

Body receive time can be affected by both network and client.

### 21.1. Separate Three Milestones When Possible

~~~text
response headers ready
  -> body bytes consumed/EOF
  -> decompression/JSON parse
  -> business mapping/validation
  -> persistence/cache update
  -> operation returned to caller
~~~

In some transports, decompression/decoding happens **inside the body consumption pipeline**, so they cannot be separated into distinct spans without hooks. Do not add a decompression timer to the total body timer when it is already nested.

### 21.2. Body Byte Counters

Record:

- Response bytes on the wire if provided by transport.
- Decoded/uncompressed bytes if provided by application or codecs.
- Body duration from headers until EOF or cancellation.
- Processing/parse duration if separable.
- `Content-Encoding` and response status as allowlisted labels.
- Consumer memory/buffer pressure.

Do not treat `Content-Length` as absolute truth: it may be absent/chunked, compressed length differs from decoded length, or the response may truncate. Hard byte caps must check actual bytes read.

### 21.3. When the Caller Reads Slowly

Suppose the upstream sends the body quickly, yet the client deserializes, writes to disk, or processes chunks slowly; TCP/HTTP/2 flow control can throttle transmission. High body time is **not necessarily** poor network quality. Test with a no-op sink consumer vs. the real consumer, and compare throughput and client CPU.

### 21.4. Slow Body Drip

A server returning headers immediately and then sending 1 byte every 500 ms yields low `headersReady` but high `bodyConsume`. This case requires distinguishing response timeout, read-idle timeout, absolute total deadline, and cancellation—not just increasing connect timeout.

### 21.5. Resource Cleanup Ties Directly to Pool Health

If a JDK `InputStream`, Apache response entity, or WebClient `DataBuffer` is not consumed/released properly, pool leases can be held indefinitely or leak memory. Rising pending acquire counts are a **symptom** that may originate in body-reading code rather than pool sizing. Test sequential requests and mid-stream cancellations.

## 22. DNS/TLS and Proxies: Identifying the Observation Point

With a corporate proxy or service mesh sidecar:

~~~text
Application / HTTP client
   -> local sidecar or proxy
   -> gateway/load balancer
   -> upstream service
~~~

If the HTTP client connects to a proxy, `tcp_connect` may only measure client→proxy. The proxy performs DNS and TCP/TLS to the origin **outside the client's direct visibility**. If the proxy reuses upstream connections, client metrics reveal even less about origin TLS.

### 22.1. Naming Rules

- `client_to_proxy_connect_ms` when you know the recorder measures TCP to the proxy.
- `origin_tls_handshake_ms` only when you actually have a measurement for the handshake to the origin.
- `proxy_upstream_wait_ms` from proxy telemetry if available.
- `end_to_end_http_attempt_ms` is the client's perspective, not attributable solely to the origin.

### 22.2. Redirects Create Multiple HTTP Exchanges

A `GET /items` receiving 302 and following another URL may incur separate DNS/connect/TLS and headers/body per hop. If a library auto-follows redirects, the application sees only the final response and one total duration. To analyze accurately, collect the redirect chain where allowed, enforce max redirects and origin allowlists, and never forward `Authorization`/cookies to unauthorized origins.

### 22.3. Service Mesh and Sampling

The client span and proxy span may measure two different segments, and sidecar metrics may be scraped/sampled differently. Do not add client p95 to proxy p95 to obtain end-to-end p95; correlate individual requests by trace and real timeline to explain specific cases.

## 23. Errors and Mid-Phase Cuts: Observation State Machine

~~~mermaid
flowchart TD
    A["Start attempt"] --> B{"Need connection?"}
    B -- "Use existing" --> G["Send HTTP request"]
    B -- "New" --> C["Resolve hostname"]
    C --> D["TCP connect"]
    D --> E["TLS handshake if HTTPS"]
    E --> G
    G --> H["Wait for response headers"]
    H --> I["Consume body"]
    I --> J["Decode and validate"]
    J --> K["Finish"]
    C --> X["DNS failure"]
    D --> X2["Connect timeout"]
    E --> X3["TLS failure"]
    H --> X4["Response timeout"]
    I --> X5["Body timeout / cancel"]
~~~

The diagram omits pool acquire, which can occur before or overlap connection creation. An attempt failing in a given phase should terminate at that phase rather than filling subsequent phases with `0 ms`.

| Failure | HTTP status? | Headers-ready? | Complete body time? |
| --- | --- | --- | --- |
| DNS resolve error | No | No | No |
| Pool acquire timeout | No | No | No |
| TCP connect timeout | No | No | No |
| TLS handshake failure | No | No | No |
| Response headers timeout | No | No | No |
| HTTP 503 with body | Yes, 503 | Yes | Yes if fully read |
| Body aborted after 200 headers | Yes, 200 | Yes | Incomplete |
| Caller cancels before body EOF | Possibly | Possibly | Incomplete |
| JSON validation fails after EOF | Possibly 200 | Yes | Body received, business failed |

### 23.1. Do Not Fabricate HTTP 500 for Network Errors

A DNS exception is not the origin returning 500. Use separate fields `httpStatus=null`, `failureStage=DNS`, and `outcome=RESOLUTION_FAILED` if your telemetry backend supports them. Never conflate error categories when grouping dashboards.

### 23.2. Interrupted/Cancelled vs. Timeout

Caller cancellation may happen because the user left the page or due to a deadline/circuit breaker. Classify it properly instead of counting every cancel toward the upstream error rate. However, if cancellation happens after a POST mutation, the business outcome still requires separate handling.

### 23.3. Parsing Failure After Body Completion

If HTTP 200 arrives with all bytes yet JSON is invalid, that is a **schema/contract failure**, not a TCP/SSL/connect issue. You can separate `bodyConsumed=true`, `parseOutcome=INVALID_RESPONSE`, `logicalOutcome=FAILED`.

## 24. Controlled Server Testing: Delayed Headers and Delayed Body Are Two Different Faults

Never use a production vendor to provoke timeouts intentionally. You can spin up a local HTTP server using JDK to verify `headers-ready` and `body-consume`.

### 24.1. Local Server with Two Routes

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

server.createContext("/slow-headers", exchange -> {
    sleepForTest(400);

    byte[] body = "{\"ok\":true}".getBytes(
            StandardCharsets.UTF_8);

    exchange.getResponseHeaders()
            .add("Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);

    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.createContext("/slow-body", exchange -> {
    byte[] body = "{\"ok\":true}".getBytes(
            StandardCharsets.UTF_8);

    exchange.getResponseHeaders()
            .add("Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);

    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body, 0, 1);
        out.flush();
        sleepForTest(400);
        out.write(body, 1, body.length - 1);
    }
});

server.start();
int port = server.getAddress().getPort();

// Test helper:
static void sleepForTest(long millis) throws IOException {
    try {
        Thread.sleep(millis);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IOException(interrupted);
    }
}
~~~

This snippet is an illustrative test skeleton; place the statements inside an appropriate test fixture/class and call `server.stop(0)` in teardown. Header/body timings are not millisecond-exact due to OS scheduling; use wide thresholds and repeat samples.

### 24.2. Target Assertions

With `/slow-headers`, expect `timeToHeaders` to increase significantly over baseline because the server **has not sent headers yet**. With `/slow-body`, expect `timeToHeaders` to be shorter while `bodyConsume` increases because the server **sent headers and then dripped the body**.

If you use `BodyHandlers.ofString()` for both, `send()` duration encompasses the body delay, making both cases look alike. Testing with `ofInputStream()` makes the distinction clear.

### 24.3. Status 200 Does Not Mean the Body Is Finished

On the `/slow-body` route, the client has already received status 200 and content type yet still has to wait for the body. Do not record `operationSuccess=true` as soon as headers arrive if the business logic requires complete, schema-valid JSON. On mid-body timeout, record a network/consume failure rather than success.

## 25. Testing Pool Starvation with One Connection

The goal is generating multiple requests while allowing only one active HTTP/1.1 connection as the server holds an incomplete response.

### 25.1. Test Harness Idea

~~~java
import java.time.Duration;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("pool-test")
                .maxConnections(1)
                .pendingAcquireMaxCount(2)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .metrics(true)
                .build();

HttpClient client = HttpClient.create(pool)
        .protocol(HttpProtocol.HTTP11)
        .responseTimeout(Duration.ofSeconds(3));
~~~

From the test, fire multiple requests to a local endpoint that sends headers and then stalls the body, verifying:

1. One request holds the connection/response resource.
2. Subsequent requests become pending while the pool opens no additional sockets.
3. Pending gauge/timer increases when recorder and registry are enabled.
4. A request can fail with pending-acquire timeout even though **DNS/TCP connect are not slow**.
5. Once the first response is consumed/closed, a pending request gets served.
6. At test end, cancel/close calls, dispose the provider, and verify zero leaks remain.

### 25.2. Avoiding Flaky Tests

Use a local server backed by barriers/latches so the first request definitely holds the connection before launching subsequent requests. Never rely on `Thread.sleep(50)` as proof of scheduling order. With HTTP/2, one connection can multiplex multiple streams, so force HTTP/1.1 when testing **one connection = one active exchange**.

### 25.3. Testing Connection Leaks

Intentionally skip reading/closing the body in an isolated negative test (bounded, cleaned up at test end) and observe pool pending rising. Then fix it using try-with-resources/response release and verify throughput recovers. Never deploy negative behavior to production.

## 26. Testing DNS, Connect, and TLS by Phase

### 26.1. DNS: Controlled Harness

To measure Netty's real resolver, use an owned test resolver/dedicated DNS service or inject an `AddressResolverGroup` suited to the API/version; introduce delay/failure in an isolated environment. Verify the recorder actually uses that resolver. You cannot “measure true HTTP DNS time” with a standalone `InetAddress.getByName` before the request.

Test cases:

- Fast lookup from local resolver cache.
- Controlled resolver delay.
- NXDOMAIN or temporary resolver failure.
- IPv4/IPv6 candidate/fallback behavior.
- Reused connection: no new resolver activity.
- DNS IP change while pooled connections still hold the old endpoint.

Separate `dns_resolution_duration` from resolver hit rate and connection creation count; do not assume one DNS record query per GET.

### 26.2. TCP Connect Delay/Failure

Use network fault injection in a test namespace/container or a fake endpoint capable of triggering connect timeout/refusal. Distinguish:

- **Connection refused:** usually fails fast, not the same semantics as a timeout.
- **Packets dropped / unreachable route:** can time out at the connect deadline.
- **Slow server accept handler:** does not necessarily slow TCP connect, because the kernel can complete the handshake before the application calls `accept()`.
- **Pool exhaustion:** can fail before any socket connect is attempted.

Do not simply put `server.sleep()` inside an HTTP handler and call it “TCP connect delay”; that usually delays **headers**.

### 26.3. TLS Handshake

Use a local HTTPS test server with an appropriate truststore/test CA. Cases:

- TLS success with valid certificate.
- Expired cert / hostname mismatch / unknown CA: expected TLS validation failure.
- mTLS missing client cert: handshake/authorization failure per server behavior.
- TLS setup delay and session resumption if the test harness supports it.
- Old vs. new connection to observe TLS timer samples appearing selectively.
- ALPN H1/H2 negotiation if stack/server supports it.

**Never use a trust-all `SSLContext`** to “make tests pass”: that bypasses the exact check under test. Test certs/self-signed CAs must be trusted explicitly in test configuration only; never ship test truststores to production.

### 26.4. Do Not Misassign Phase Errors

Hostname verification failures can surface as SSL/TLS exceptions; DNS NXDOMAIN as `UnknownHostException`; pool acquire timeouts as provider-specific exceptions. Map based on bounded exception types/causes tested per version, not just English message substrings.

## 27. Integration Test Matrix for Each Timing Type

| Scenario | DNS timer | Connect timer | TLS timer | Pool pending | Headers-ready | Body-consume |
| --- | --- | --- | --- | --- | --- | --- |
| Fresh HTTPS connection | Possible | Usually present | Usually present | Depends on capacity | Present on success | Present if body |
| Reused H1 connection | Possibly absent | No new connect | No new handshake | Possible | Present | Present |
| H2 new stream reused channel | Possibly absent | No new connect | No new handshake | Stream pending possible | Present | Present |
| Fresh HTTP cache hit | No network attempt | No | No | No | Per cache API | Body from cache |
| DNS delay | High if instrumented | After DNS or none | After connect or none | Cannot infer | High/absent | Present if response |
| Connect refusal | Depends on lookup | Fails fast | No | Depends on pool | No | No |
| Connect timeout | Depends on lookup | Fails/times out | No | Depends on pool | No | No |
| Invalid TLS cert | Depends on lookup | Possible | Fails | Depends on pool | No | No |
| Pool saturated | Possibly absent | Possibly absent | Possibly absent | High | High/absent | Present on success |
| Slow headers | Normal | Normal | Normal | Normal | High | Possibly low |
| Slow body | Normal | Normal | Normal | Normal | Low | High |
| CPU-heavy JSON parse | Normal | Normal | Normal | Normal | Low | Body/parse depends on scope |
| Truncated body after HTTP 200 | Normal | Normal | Normal | Normal | Present | Incomplete/error |
| Caller cancelled before headers | Possible | Possible | Possible | Possible | No | No |
| Redirect to another host | Multiple stages across hops | Possibly multiple | Possibly multiple | Per route | Final headers | Final body |

“Possible” means it depends on HTTP stack, cache/reuse state, and instrumentation: **do not force tests to expect all meter samples** when the underlying phase does not run.

### 27.1. Assert Latency Events Rather Than Exact Milliseconds

A 400 ms slow-body test may observe 370–700 ms in practice due to scheduling, buffering, and OS jitter. Assert broad ranges and relative relationships, repeating when needed; deterministic logical clocks/fake schedulers only test timing code, not real transport network behavior.

### 27.2. Assert Resource Cleanup

When timeout/cancellation occurs, active/pending connection counts must return to a steady baseline after cleanup; do not require idle count to be 0 if the pool intentionally retains keep-alive connections.

### 27.3. Assert No Status Confusion

DNS/TLS/pool failures must not record status 500; HTTP 503 with headers/body is a response-level error. A body read failure after 200 still has `httpStatus=200` alongside `attemptOutcome=BODY_FAILURE`.

## 28. Dashboards: Read in Order Instead of Guessing from p99

A useful dashboard can be structured into:

| Group | Charts |
| --- | --- |
| Business | Logical operation duration p50/p95/p99, success/failure |
| HTTP attempts | Request count, status classes, transport failures |
| Pool | Active/idle/max/pending gauges, pending wait p95/p99 |
| DNS | Resolver duration histogram, failures, sampled new-connection count |
| TCP | Connect duration, new connections, connect failures |
| TLS | Handshake duration, handshake failures |
| Request upload | Sent bytes/duration when available |
| Headers | Headers-ready timing if adapter supports it |
| Body | Received bytes/time, body consume duration |
| Parse | JSON decode/validation time, body-size errors |
| Retry | Attempts/logical operation, backoff, Retry-After waits |
| Protocol | H1/H2 ratio, active/pending streams if available |

### 28.1. Only Histograms Yield Reliable p95/p99

Never take p95 from a Gauge or plot averages only. With Micrometer/Prometheus, enable proper histogram/SLO buckets and ensure sufficient samples per label group.

The PromQL below is **an illustrative query shape only**; metric names can change by backend, histograms might not be enabled, and the pool label might not be named `name`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, name) (
    rate(
      reactor_netty_connection_provider_pending_connections_time_seconds_bucket[5m]
    )
  )
)
~~~

Check actual exported metric names, labels, and bucket exposure before deploying queries to production.

### 28.2. Do Not Subtract p95 Across Two Histograms

`p95(total) - p95(connect)` **is not** `p95(server)`. Percentiles do not add or subtract linearly, especially when samples belong to different populations (all HTTP calls vs. new connections only). To analyze a single request, use correlated trace events; to measure distributions, use per-stage histograms and counts.

### 28.3. Cold vs. Warm Baselines

Dashboards should distinguish:
- Cold start / connection rotation / cert renewal.
- Warm steady-state with reused connections.
- Load bursts driving up the pending acquire queue.
- Large background downloads saturating the pool.
- HTTP/2 rollouts changing stream concurrency.
- Cache hits vs. network revalidation vs. full 200.

Do not compare a cold 100-request load test against warm 10,000 req/s production traffic without stratifying.

## 29. Diagnostic Runbook When HTTP Client p99 Spikes

When `catalog.getItem p99 > 2s` fires, do not immediately raise all timeouts. Follow a verifiable sequence:

### 29.1. Step 1: Locate Scope

- Which dependency? Catalog, Shipping, Billing, or all?
- One operation or all URI routes?
- Which client instance/region/AZ/cluster?
- Did logical duration rise or just a single HTTP attempt?
- Did error rate rise alongside latency, or only traffic burst?
- Recent changes to config, library, certificate, DNS, proxy, network policy, or upstream rollout?
- Cold start/new connections or warm steady-state?

### 29.2. Step 2: Check Pool Pressure

If `pending.connections` rises and `active.connections ≈ max.connections`:

1. Check connection/stream leaks and response body cleanup.
2. Check long-running file downloads/SSE and N+1 calls.
3. Check retry amplification and per-tenant concurrency.
4. Compare upstream latency before/after.
5. Adjust pool/bulkhead or separate workloads only after knowing server-side quotas.

If the pool has no pending waits while DNS/connect/TLS are high, move to Step 3.

### 29.3. Step 3: Classify Setup Phase

- **High DNS:** resolver cache misses, CoreDNS, retries, packet loss, search domains, proxy resolution.
- **High TCP:** route/firewall, address family, packet loss, whether connect target is proxy or origin.
- **High TLS:** cert chain, mTLS, SNI/ALPN, CPU, handshake churn, resumption.
- **Setup phase has no samples:** likely reused connections; never conclude all setup = 0.
- **High H2 pending streams:** stream limit/flow control, not simply socket count.

### 29.4. Step 4: Headers and Body

- **High headers-ready, low body:** request upload, proxy/server wait, network RTT; correlate with upstream tracing if available.
- **Fast headers, slow body:** large payload, drip body, flow control, client read/decompression/disk.
- **Fast body EOF, slow parse:** JSON schema/CPU/GC, mapping, disk persistence.
- **Errors before headers:** DNS/connect/TLS/pool; no HTTP status.
- **200 response with truncated body:** HTTP status received, logical operation still fails.

### 29.5. Step 5: Decide and Record Verification

Document the hypothesis, evidence, change, and post-rollout measurements. Example:

~~~text
Hypothesis: High p99 caused by pool starvation, not DNS.
Evidence:
  active_connections ≈ max_connections
  pending_connections rose from ~0 to 200
  pending_acquire_p95 from 10ms to 650ms
  connect_p95 of new connections still ~15ms
Action:
  fix response body cleanup + bound download concurrency
Validation:
  pending_acquire_p95 drops, overall p99 drops
  no increase in upstream errors or memory
~~~

Never assume “p99 dropped after increasing the pool” means the root cause is fixed; you may have merely shifted the bottleneck upstream.

## 30. Three Scenarios: Similar Total Time, Different Fixes

### 30.1. Case A: DNS/Connection Churn

Suppose every minute the app creates thousands of per-request HTTP client instances, causing excessive open sockets and TLS handshakes:

| Metric | Illustrative observation |
| --- | ---: |
| New connections/s | 2,000 |
| DNS resolution p95 on fresh connects | 180 ms |
| TCP connect p95 on fresh connects | 120 ms |
| TLS handshake p95 | 160 ms |
| Pending pool wait | Near 0 |
| Body consume p95 | 20 ms |
| Logical GET p95 | 650 ms |

**Likelihood:** clients/pools are not reused, overloading resolver/proxy. Action: reuse clients within upstream trust boundaries, monitor connection open/close, tune TTL/idle policies, and test certificate/TLS behavior. Never weaken TLS verification.

### 30.2. Case B: Pool Starvation

Same API, except large file downloads share the JSON pool:

| Metric | Illustrative observation |
| --- | ---: |
| Active connections | 40/40 |
| Pending connections | 250 |
| Pool acquire p95 | 1,400 ms |
| TCP connect p95 (new connections) | 18 ms |
| TLS handshake p95 (new connections) | 35 ms |
| Headers-ready from app | 1,650 ms |
| Body consume p95 for JSON | 25 ms |

**Likelihood:** the pool is occupied by long-lived bodies or fan-out. Action: separate download pools/bulkheads, close streams properly, cap concurrency, eliminate N+1/retry amplification. Do not raise DNS timeout.

### 30.3. Case C: Slow Body, Fast Headers

Upstream sends headers promptly then streams the response very slowly:

| Metric | Illustrative observation |
| --- | ---: |
| Pool acquire p95 | 2 ms |
| Headers-ready p95 | 95 ms |
| Body consume p95 | 1,500 ms |
| Response bytes | 2 MiB |
| JSON parse p95 after EOF | 25 ms |

**Likelihood:** bandwidth/flow control/upstream drip or consumer backpressure. Action: check received byte throughput, read-idle gaps, decompression, and application sink speed, then apply streaming/bandwidth/buffering improvements. Do not increase `maxConnections` just because total p95 is high.

### 30.4. Do Not Compare p95 Across Populations Like a Single Timeline

These tables are **investigative illustrations**; they do not imply `180+120+160+...` must sum to an end-to-end p95. Only correlated per-request timestamps under a shared measurement contract reconstruct an individual request's timeline.

## 31. Security and Cost of Observing Phase Durations

Observability must never turn the HTTP client into a data leak vector.

### 31.1. Never Log Sensitive Data to “Debug Latency”

Do not record:

- Raw `Authorization`, `Cookie`, `Set-Cookie`, API keys.
- Request/response bodies containing payments, customer profiles, or secrets.
- Full URI queries with emails, tokens, or order/customer IDs.
- Internal DNS query names unnecessary under security policy.
- TLS private keys, truststore passwords, or client certificate material.
- Arbitrary exception stacks containing vendor response bodies.
- Session IDs/ETags/correlation secrets as metric labels.

Log route templates and logical dependencies:

~~~json
{
  "dependency": "catalog",
  "routeTemplate": "/v1/items/{id}",
  "attempt": 2,
  "phaseAtFailure": "TLS_HANDSHAKE",
  "outcome": "CERTIFICATE_VALIDATION_FAILED",
  "elapsedMs": 190
}
~~~

### 31.2. Trace Sampling and High-Cardinality Labels

An HTTP client handling hundreds of thousands of item IDs will overwhelm Micrometer registry and monitoring backend memory/CPU if every URI path becomes a distinct tag value. Use route templates and meter filters; enforce upper bounds on URI/dependency/host labels.

When trace sampling is low, never compute traffic-wide p99 latency from sampled traces. Aggregated histograms have separate sampling/persistence policies.

### 31.3. Overhead of Wire Logging and Body Capture

Enabling debug logs for all outbound traffic bytes can distort the latency being measured, trigger OOMs or log floods, and leak secrets. When network diagnostics are required, use sampling and redaction, keep sessions short, and prefer metrics/timestamps first. For TLS traffic, packet captures do not yield application headers/TTFB without authorized decryption; never extract private keys outside policy.

### 31.4. Multi-Tenant Observability

One tenant can generate many slow requests and drive up pending wait in a shared pool. You can apply per-tenant quotas/bulkheads to protect fairness, yet **never use raw tenant IDs as high-cardinality metric labels**; in access-controlled logs, an opaque correlation ID can support investigation.

## 32. Anti-Patterns That Distort Latency Analysis

| Anti-pattern | What's wrong? | Fix |
| --- | --- | --- |
| Taking total `HttpClient.send()` and naming it DNS time | Includes multiple phases and body | Name it method elapsed time accurately |
| Calling `ofString()` send time headers-ready | Handler already consumed body | Use `ofInputStream()` for an approximate split |
| Subtracting `p95(total) - p95(connect)` | Percentiles are non-additive | Correlated traces/histograms |
| Defaulting DNS/TLS = 0 on reuse | Absent sample differs from 0 | Mark phase absent/skipped |
| Treating pool pending gauge as duration | Gauge is only a count | Pending-acquire timer/trace |
| Treating active sockets = concurrent HTTP/2 requests | H2 multiplexes streams | Stream metrics |
| Treating TCP connect to proxy as origin TCP | Wrong connect target | Attach proxy/origin semantics |
| Raising connect timeout to fix slow body | Wrong phase | Investigate body read/decode |
| Raising pool size when response streams leak | Shifts bottleneck, burns resources | Close streams + fix lifecycle |
| Enabling `retry(3)` at every layer | Amplifies attempts | Single retry owner/budget |
| Timing from Mono construction | Includes publisher idle time | `Mono.defer` at subscribe |
| Treating HTTP 200 as operation success before EOF | Body may truncate / JSON fail | Complete body + validation |
| Reading `Content-Length` as actual bytes | May be compressed/missing | Count actual bytes |
| Equating Spring `http.client.requests` = Netty connect time | Different instrumentation layers | Read meter contract |
| Reading Netty `response.time` as TTFB | Broader semantics | Use first-byte hook if available |
| Enabling wire logging on every request | Overhead/secret leakage | Sampling + redaction |
| Raw URL as metric URI label | Cardinality explodes | Route templates/tag ceiling |
| Omitting cancels/transport errors | Histogram biased toward success | Outcome metrics |
| Comparing cold and warm without grouping | DNS/TCP/TLS sample populations differ | Stratify by connection mode |
| Recording upstream 500 for DNS failure | No HTTP response exists | Separate transport outcome |
| Using trust-all to bypass TLS failures | Disables security | Fix real trust/cert/SNI |
| Simulating TCP connect delay by sleeping in handler | Sleeps in app response path | Network fault injection at proper layer |
| Sharing one SLO across SSE and JSON GET | Different completion semantics | Operation-specific SLO |

## 33. Capstone Exercise: Optimizing a Catalog Client with High p99

System profile:

- 500 inbound requests/s into an aggregator API.
- Each request may call Catalog one or more times.
- Catalog uses `WebClient + Reactor Netty` over HTTPS with a pool max of 40 connections.
- Some calls use HTTP/2; background exports download large bodies.
- `getCatalogPage` p99 jumped from 500 ms to 2.5 s.
- Occasional DNS timeouts, HTTP 429s, and TLS handshake errors occur during cert rotation.
- The app is logging raw URI paths containing customer IDs.

### 33.1. Tasks

1. Define the logical operation and HTTP attempt, including retries.
2. Draw the timeline for DNS/pool/TCP/TLS/request/headers/body/parse.
3. Identify which phases do not appear on connection reuse.
4. Enable Micrometer metrics for the Netty HTTP client and custom `ConnectionProvider`.
5. List native meter names for DNS/connect/TLS/pending/received.
6. Use route template `/v1/items/{id}` instead of raw URIs to prevent cardinality leaks.
7. Configure histograms/distributions with p50/p95/p99 and counts.
8. Define safe labels: dependency, operation, protocol, outcome.
9. Build a local test server covering slow-headers and slow-body cases.
10. Create controlled pool saturation with `maxConnections=1`, never against production.
11. Create a TLS invalid-cert test **without** disabling hostname verification.
12. Simulate DNS failure using a controlled resolver/proxy.
13. Verify cancellations before/during body reads do not leak connections.
14. Distinguish HTTP 429 from DNS/TLS/pool errors without fabricating HTTP statuses.
15. Review body/codec caps and whether large downloads starve the pool.
16. Evaluate N+1 calls, batch reads, and retry attempts per logical operation.
17. Build a hypothesis table with supporting evidence before increasing pool sizes/timeouts.
18. Write a rollout/canary runbook and verify p99 and error rates post-change.

### 33.2. Acceptance Criteria

- Do not sum overlapping timers or subtract p95s from different populations.
- Clear per-attempt error reasons and completion markers.
- DNS/connect/TLS only record samples when they actually occur and are instrumented.
- Pending pool wait is distinguished from TCP connect.
- Headers-ready is separated from body-consume for JDK/RestClient/WebClient.
- Metrics/logs contain zero raw PII/tokens/cookies.
- Root-cause conclusions are backed by load tests and correlated traces, not guessed from one total elapsed time.
- Changes do not increase connection leaks, retry storms, or vendor quota violations.

## 34. Production Checklist

1. Have you defined start/end boundaries and body scope for “HTTP client total duration”?
2. Have you separated logical operations from network attempts and retry backoff?
3. Do you know the exact transport stack: JDK, Apache HC5, Reactor Netty, or other?
4. Which phases does native instrumentation actually support in your exact version?
5. Is the DNS timer attached to the actual HTTP transport resolver?
6. Are DNS caching, connection reuse, and proxy behaviors properly understood?
7. Is the TCP connect target the origin or a proxy?
8. Are TLS handshake samples solely from new connections, or are special TLS renegotiation/resumption paths involved?
9. Have you avoided labeling elapsed-to-headers as “server compute”?
10. Have you distinguished TTFB, headers-ready, and `response.body` EOF?
11. Are request upload time/bytes measured for POST/file uploads?
12. Are body-receive duration and parsing/decompression times accounted for reasonably?
13. Is the distinction between the pool pending gauge and pending duration timer understood?
14. Are active/idle/max/pending pool metrics and HTTP/2 streams tracked?
15. Are fresh/reused connections and HTTP cache hits distinguished?
16. Are absent phases reported as absent instead of fabricated `0 ms`?
17. Are overlapping spans/timers prevented from being summed twice?
18. Do histograms have sufficient samples and properly matched p95/p99 populations?
19. Are pre-HTTP-status DNS/connect/TLS/pool errors handled without fake statuses?
20. Is an HTTP 200 with a truncated body recorded as a logical failure?
21. Do per-phase timeouts and overall operation deadlines have clear owners?
22. Do retries have budgets and idempotency to avoid duplicate mutations and retry storms?
23. Are body streams and Netty buffers consumed/released on errors and cancellations?
24. Do local tests cover slow-headers vs. slow-body and pool saturation?
25. Do TLS/cert tests validate the real trust chain instead of using trust-all?
26. Are DNS resolver/IPv4/IPv6/proxy paths tested in a controlled environment?
27. Are response bytes, codec memory, and streaming bounds enforced?
28. Are route-template labels, meter tag ceilings, and redaction in place?
29. Are streaming SSE/download SLOs separated from JSON GET SLOs?
30. Is there a step-by-step runbook analyzing DNS/pool/TCP/TLS/headers/body?

## 35. Standards and Official API References

- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): DNS resolver/connect/TLS/data/response metrics, pool metrics, timeouts, and transport.
- [Reactor Netty — ConnectionProvider](https://projectreactor.io/docs/netty/release/reference/http-client.html#connection-pool): `maxConnections`, `pendingAcquireTimeout`, connection lifecycle.
- [Reactor Netty — HTTP Client API](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): `metrics(enable, uriTagValue)` and client configuration.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): `http.client.requests` and Micrometer Observation.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`/request factory, exchange callback, and status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive exchange/body handling.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector/`ObservationRegistry`/codec limits.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `connectTimeout`, `send`/`sendAsync`, and lifecycle.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`/`ofByteArray`/`ofInputStream` and header/body timing.
- [Java SE 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): streaming body ownership and close/cancel.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.5.x/current/tutorial/html/connmgmt.html): pooling, per-route limits, and resources.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): `getTotalStats()` and pool configuration.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client span conventions and error semantics.
- [OpenTelemetry — Span specification](https://opentelemetry.io/docs/specs/otel/trace/api/): spans, events, attributes, and sampling.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency distribution and units.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): p95/p99, histogram configuration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): statuses, GET/POST, conditional requests.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing/streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): QUIC transport vs. TCP.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log redaction and sensitive data.

**Verify your exact version** before deploying. Reactor Netty meter names, JDK/Spring/Apache timeout semantics, exporter naming, and callback timestamps can vary across library releases; cross-check actual metric samples before committing dashboards or SLOs. Numbers in tables and fault examples are educational models, not production benchmarks executed in this lesson.

## 36. Key Takeaways

1. **Total HTTP latency is not just server time**: it can include queueing, DNS, TCP, TLS, upload, headers, body, and parsing.
2. **Pool wait differs from TCP connect**; active/pending pool metrics reveal capacity saturation.
3. **DNS/connect/TLS do not occur on every attempt** when connections are reused; missing samples do not equal 0 ms.
4. **HTTP/2 multiplexes streams**, so socket counts cannot replace stream concurrency metrics.
5. **TTFB, headers-ready, and body EOF are three distinct milestones**; define start and end markers before comparing.
6. **JDK `HttpClient` does not automatically expose full per-request DNS/connect/TLS/pool breakdowns**, though `ofInputStream()` separates headers-ready from body consumption.
7. **Spring observations measure the client exchange**, not automatically transport phase timers.
8. **Reactor Netty provides native resolver/connect/TLS/data/pool meters** when Micrometer is enabled and supported in your version.
9. **Apache HC5 `PoolStats` are snapshots**, not a per-request pool-wait timer.
10. **Never sum nested/overlapping timers or subtract p95s from different populations**.
11. **Classify pre-HTTP-status failures separately** from HTTP 4xx/5xx and body read/parse failures.
12. **Per-phase timeouts differ from overall deadlines**; retries need budgets and idempotency.
13. **Unread/unclosed bodies can starve the pool**, even when DNS/connect/TLS are fast.
14. **Metric labels must be low-cardinality and redacted**: never record tokens, cookies, or raw IDs.
15. **Fault injection at the right layer** proves the true cause; sleeping in a server handler tests slow headers, not TCP connect.
16. **Optimize based on evidence**: fix pool cleanup, DNS, TLS, upstream headers, or body handling according to the dominant phase.

When designing a reliable HTTP client, the question is not just **“how long did the request take?”** but **“where was the time spent, on which exchange, over a new or reused connection, and do the measurements truly reflect that phase?”** Separating DNS, TCP connect, TLS handshake, pool wait, headers-ready, and body consumption within their true observation scopes lets you tune timeouts, pool sizing, retries, and optimizations without compromising security, accuracy, or operability.
