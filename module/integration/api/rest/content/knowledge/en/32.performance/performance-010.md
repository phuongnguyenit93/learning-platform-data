# HTTP/2, Multiplexing, and Bottlenecks the Protocol Does Not Solve

In a REST application, a browser may concurrently fetch product listings, user profiles, images, and other resources. HTTP/2 exchanges those requests more efficiently over the wire, yet it does not speed up SQL queries, enlarge connection pools, or eliminate every form of *head-of-line blocking*. Separating protocol gains from system-wide limits is essential when optimizing Java/Spring APIs.

After this lesson, you will be able to:

- Explain **connections, streams, frames, multiplexing, HPACK, and flow control** in HTTP/2.
- Identify what HTTP/2 improves over HTTP/1.1 alongside bottlenecks that remain in TCP, servers, proxies, and dependencies.
- Enable and verify HTTP/2 at the TLS termination point, and use Java's `HttpClient` to inspect the negotiated protocol version.
- Design measurements that separate transport bottlenecks from application, database, or downstream bottlenecks.

## 1. How Does HTTP/2 Change HTTP Transport?

HTTP/2 preserves most **HTTP semantics**: `GET`, `POST`, URIs, status codes, caching, authentication, authorization, and idempotency keep their exact meanings. The primary change lies in how requests and responses are **framed and transported**. Rather than encoding HTTP/1.1 messages as text lines on a connection, HTTP/2 sends **binary frames** belonging to distinctly identified **streams**.

| Concept | Role in HTTP/2 | Remember |
| --- | --- | --- |
| Connection | One HTTP/2 connection, typically over one TCP connection (usually with TLS on the Internet) | Multiple streams share the same connection |
| Stream | A bidirectional, logically independent channel carrying one request/response exchange | Identified by stream ID; frames from different streams can interleave |
| Frame | Unit of transmission on a connection, e.g., `HEADERS`, `DATA`, `SETTINGS`, `WINDOW_UPDATE`, `RST_STREAM` | Bound to a stream or the connection depending on frame type |
| Multiplexing | Interleaving frames from multiple streams on one connection | No need to wait for **the entire previous response** before sending the next |
| HPACK | Compresses HTTP header sets, optionally using a per-connection dynamic table | Cuts repeated header overhead; does not compress message bodies |
| Flow control | Bounds `DATA` transmission until the receiver grants more window space | Operates per stream and per connection; can introduce waiting |

For example, two requests to `/v1/products/42` and `/v1/cart` may interleave like this:

```text
One TLS/TCP connection (HTTP/2)
Client                                                 Server
  |---- HEADERS [stream 1: GET /v1/products/42] ------->|
  |---- HEADERS [stream 3: GET /v1/cart] -------------->|
  |<--- HEADERS [stream 3: 200] -------------------------|
  |<--- DATA    [stream 3: payload chunk] ---------------|
  |<--- HEADERS [stream 1: 200] -------------------------|
  |<--- DATA    [stream 1: chunk 1] ---------------------|
  |<--- DATA    [stream 1: chunk 2, END_STREAM] ---------|
  |<--- DATA    [stream 3: end, END_STREAM] -------------|
```

This **illustrates frame ordering**, not exact wire syntax. Each stream maintains its own logical sequence. In HTTP/2, pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` carry request details, while `:status` carries the response status code. None of these alter REST endpoint semantics.

### How Do HTTP/1.1 and HTTP/2 Differ?

| Perspective | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Multiple concurrent requests | Clients usually open multiple TCP connections; pipelining is rarely used in practice | Multiplexes multiple streams over a single HTTP/2 connection |
| Message representation | Text with start-line and headers | Binary frames; preserves HTTP semantics |
| Headers | Repeated headers across requests unless omitted | HPACK shrinks repeated header overhead |
| Ordering stalls | Responses queue sequentially per HTTP/1.1 connection | Eliminates *HTTP-response* serialization per connection, yet still blocks at the TCP layer |
| Server-side contention | Still occurs | Still occurs |

HTTP/2 can cut connection counts and setup overhead in many scenarios. Actual connection counts still depend on browser/client behavior, origins, proxy configurations, and connection reuse; **there is no rule that an entire application always uses strictly one TCP connection**.

## 2. What Multiplexing Helps—and What It Does Not

Suppose a page loads 24 small resources from one origin. Over HTTP/1.1, browsers distribute requests across a handful of connections or queue them. Over HTTP/2, clients open multiple streams nearly simultaneously over an existing connection. Gains are clearest with **high RTT, many small requests, and repetitive headers**.

Still, streams share bandwidth, congestion state, and backend processing capacity. API response time can still be roughly broken down as:

```text
User-observed latency
  = client/proxy queue wait
  + network, TLS, and protocol transport
  + server queue wait
  + business logic and downstream services
  + sending response back to client
```

HTTP/2 mainly affects part of the **transport** cost. If a database query takes 800 ms, switching to HTTP/2 will not turn that query into 20 ms. Conversely, if dozens of tiny requests stall on connection caps and RTT, multiplexing can deliver significant gains.

Common misconceptions:

- **Multiplexing does not mean infinite parallel execution.** Servers still enforce stream, thread, CPU, RAM, queue, and downstream resource bounds.
- **Stream priority does not guarantee completion order.** Priority signals and scheduling vary across clients, proxies, and servers; never rely on them for business correctness.
- **HTTP/2 does not optimize payload size.** You still need pagination, field selection, appropriate body compression, `ETag`/`Cache-Control` caching, and fewer redundant calls.
- **HTTP/2 server push should not be treated as a default optimization.** Client support, especially in modern browsers, is restricted; measuring and using caching or preloading is more practical.

## 3. Bottlenecks HTTP/2 Does Not Automatically Solve

### 3.1. TCP-Level Head-of-Line Blocking

HTTP/2 runs atop a reliable, ordered TCP byte stream. When one TCP segment is lost, subsequent bytes normally wait for retransmission before the OS delivers ordered data to the application. Because multiple HTTP/2 streams share that single byte stream, **packet loss on one TCP connection stalls every stream sharing it**, even though their frames interleave.

```text
HTTP/2 streams:   A1  B1  A2  B2  A3  B3
TCP byte stream:  [A1][B1][A2][B2][A3][B3]
                         X  one segment lost
App receives:     bytes after the gap must wait for retransmission
```

This is *TCP-level head-of-line blocking*, distinct from HTTP/1.1 responses waiting sequentially on one connection. HTTP/3 over QUIC provides independent transport streams to reduce cross-stream packet-loss stalls, yet **does not remove network congestion, bandwidth caps, or backend load**.

### 3.2. Stream Limits and Flow Control

A server or peer can advertise `SETTINGS_MAX_CONCURRENT_STREAMS` to cap active streams. Beyond that limit, clients must wait or coordinate; throughput cannot scale by opening infinite streams. Opening extra connections is also not a default bypass, as it adds overhead and works against server load policies.

HTTP/2 also applies **flow control** to `DATA` frames at two levels: per-stream windows and connection-wide windows. Receivers emit `WINDOW_UPDATE` as they drain data. If a receiver reads slowly or exhausts its window, the sender must pause `DATA` transmission. This prevents buffer overruns yet can throttle throughput; huge responses or long streams can compete for window space with small responses. Control frames and headers are not flow-controlled the same way `DATA` frames are.

Example scenario: one endpoint streams a huge JSON file while small API calls share the same connection. If the client consumes the body slowly and the server produces faster than the client drains, inspect **backpressure, buffers, receive windows, memory usage, and body read speed** rather than merely raising stream limits.

### 3.3. CPU, Thread Pools, and Connection Pools

HTTP/2 lets many requests **arrive** simultaneously, yet Spring MVC still needs backend resources to process them. For example, a service accepts 100 active requests while HikariCP holds only 10 database connections. If every request holds a DB connection, 90 wait on the pool—driving p95/p99 up even though the client link is HTTP/2.

Common limits include:

- Slow queries, N+1 queries, missing indexes, locks, and insufficient DB connections.
- Executor queues, threads blocked on synchronous I/O, CPU saturation, and garbage collection.
- Multi-service fan-out, unrestrained retries, and overly long timeouts causing request pileups.
- Rate limits, queues, or connection pools at API gateways, reverse proxies, and downstream systems.

By Little's Law in steady state, average in-flight requests equal roughly `throughput × response time`. At 200 req/s and 0.25s mean residence time, roughly **50 concurrent requests** sit inside the system. If DB wait grows, queued requests grow regardless of how smoothly HTTP/2 delivers frames. This relationship **estimates capacity**, rather than precisely forecasting p99.

### 3.4. Networks, Proxies, and Operational Bounds

Multiplexing does not accelerate physical links: low bandwidth, high RTT, packet loss, congestion control, TLS handshakes on new connections, and oversized payloads still govern performance. Sharing one connection also makes streams compete over the same congestion window.

In real architectures, **hops along a path may speak different HTTP versions**:

```text
Browser --(HTTP/2, TLS)--> CDN / API Gateway
                               |
                               +--(HTTP/1.1 or HTTP/2)--> Spring API
                                                               |
                                                               +--> DB / cache / other services
```

Seeing `h2` in DevTools proves only that the browser-to-edge hop used HTTP/2. It **does not prove** the gateway speaks HTTP/2 to the backend. Inspect upstream hops, connection reuse, timeouts, and concurrency caps separately. During maintenance, `GOAWAY` signals peers to stop opening new streams on a closing connection for graceful draining; clients still need retry rules aligned with request safety and idempotency.

## 4. Enabling HTTP/2 in Java/Spring and Verifying What Actually Runs

### 4.1. Server-Side Spring Boot

With Spring Boot and an embedded server supporting HTTP/2, basic configuration is:

```yaml
# application.yml
server:
  http2:
    enabled: true
```

In browsers and production, HTTP/2 is typically negotiated over **HTTPS/TLS via ALPN** (`h2`). Therefore, the TLS termination point needs valid certificates and HTTP/2 enabled. When TLS terminates at a load balancer or API gateway, enable HTTP/2 **there** and verify the gateway-to-app hop independently. `server.http2.enabled=true` cannot force an upstream proxy to speak HTTP/2.

For HTTP/2 cleartext (`h2c`), support and setup depend on server and client; never assume browsers use `h2c` for ordinary HTTP APIs. Likewise, enabling HTTP/2 **never replaces** request limits, timeouts, worker pools, connection pools, or overload protection.

### 4.2. Verifying with `curl`

On a machine with an HTTP/2-capable `curl`, test against a valid HTTPS URL (replace the example domain with your API):

```bash
curl --version
curl -sS --http2 -o /dev/null \
  -w 'version=%{http_version} connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.com/v1/products/42'
```

On Windows, replace `/dev/null` with `NUL` and invoke `curl.exe`. `--http2` asks the client to attempt HTTP/2; **check the actual `version` output** because negotiation can fall back to HTTP/1.1. `time_starttransfer` measures time to first byte from request start; do not mistake it for SQL time alone. A single request also proves nothing about multiplexing gains—test multiple concurrent requests over a reused connection.

### 4.3. Java 11+ Client Sharing One `HttpClient`

The snippet below sends 10 async requests through **the same** `HttpClient`, preferring HTTP/2 and printing each response's negotiated protocol:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Http2Probe {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        List<CompletableFuture<Void>> calls = IntStream.rangeClosed(1, 10)
                .mapToObj(id -> {
                    HttpRequest request = HttpRequest.newBuilder(
                                    URI.create("https://api.example.com/v1/products/" + id))
                            .timeout(Duration.ofSeconds(5))
                            .GET()
                            .build();

                    return client.sendAsync(
                                    request, HttpResponse.BodyHandlers.ofString())
                            .thenAccept(response -> System.out.printf(
                                    "id=%d protocol=%s status=%d%n",
                                    id, response.version(), response.statusCode()));
                })
                .collect(Collectors.toList());

        CompletableFuture.allOf(calls.toArray(new CompletableFuture[0])).join();
    }
}
```

`Version.HTTP_2` is a **version preference**, not a guarantee: if the endpoint lacks HTTP/2 support, the Java client falls back to HTTP/1.1; inspect `response.version()` to confirm. Responses complete asynchronously, so output order varies. Repeat runs under consistent conditions and track p95/p99 for performance comparisons, since this output verifies only protocol negotiation and status.

## 5. Measuring the Real Bottleneck: High-Load REST API Example

Suppose `/v1/orders?status=PAID` hits p95 = 1.2 seconds at 300 req/s. Clients report `h2`, yet dashboards show ~40% app CPU, high DB connection acquire waits, and an unindexed query. Raising stream caps or switching back to HTTP/1.1 misses the root cause; fix SQL, indexes, data access, and DB capacity first.

Measure across layers simultaneously to isolate causes:

| Layer | Reference metrics / tools | Signals to inspect |
| --- | --- | --- |
| Client & network | Negotiated HTTP version, RTT, retransmissions, TTFB, total duration | Packet loss, huge payloads, connection churn, stream stalls |
| Gateway / proxy | Active connections/streams, queues, upstream time, 429/502/503/504, timeouts | One hop using HTTP/1.1, hitting stream or queue limits |
| Spring API | Request rate, p50/p95/p99, errors, executor queues, CPU, heap/GC | Blocked threads, high CPU, processing stalls |
| Database & downstreams | Query duration, pool active/idle/pending, locks, dependency latency | Pool waits, slow queries, fan-out, retry amplification |

Follow an ordered verification workflow:

1. **Lock down the baseline:** identical endpoint, payload, dataset, cache state, connections, and concurrency; record p50/p95/p99, throughput, and error rate. Never compare a cold HTTP/1.1 request against hundreds of warmed HTTP/2 calls.
2. **Verify the path:** check ALPN/protocol versions at client, proxy hops, and backend. Confirm connections are reused, check if max concurrent streams are hit, and watch for abnormal `GOAWAY`/`RST_STREAM` frames.
3. **Change one variable:** hold the API and workload constant when comparing HTTP/1.1 vs. HTTP/2. Use load tools capable of real HTTP/2 traffic—such as `h2load` from nghttp2—against authorized test targets at bounded load.
4. **Correlate metrics:** if p95 tracks DB pool pending or upstream latency, fix that bottleneck. If the app finishes rapidly while tiny requests queue at the transport layer, examine multiplexing, networking, and gateway settings.
5. **Test overload:** ramp concurrency step by step, watching p99 and `429`/`503`. Enforce admission control/rate limits, bounded timeouts, and backoff + jitter retries only for safe/idempotent operations to avoid synchronized retry storms.

`h2load` can generate controlled test traffic against staging endpoints:

```bash
# Example: 1,000 total requests, 5 connections, up to 20 streams per connection.
h2load -n 1000 -c 5 -m 20 'https://staging.example.com/v1/products/42'
```

`-m 20` sets target client concurrency per connection, which does not force the server to accept 20 concurrent streams if it advertises a lower limit. Never infer root causes from RPS alone: a configuration with higher RPS but worse p99 or higher error rates may violate real requirements.

## 6. Security and Resilience Still Require Dedicated Design

Because multiplexing lets clients fire many concurrent requests easily, servers and gateways need explicit resource bounds. For example, **HTTP/2 Rapid Reset** attacks abused rapid stream creation and cancellation to exhaust server resources. Operational defenses include patching web servers/proxies, bounding request and stream rates, monitoring abnormal `RST_STREAM` patterns, setting timeouts, and enforcing load shedding. Never treat HTTP/2 as DDoS protection.

Likewise, changing transport protocols never replaces **HTTPS, authentication, per-resource authorization, body-size caps, cache-leak prevention, or security testing**. Network drops can leave clients unsure whether a `POST` succeeded; safe retries still require **idempotency keys** or deduplication. `GET` should remain safe per HTTP contracts, yet clients must still bound GET retries.

## 7. Practice Exercises and Review Questions

**Exercise 1 — Identifying the Waiting Layer.** A page fires 30 small concurrent `GET`s. DevTools shows `h2` and 900 ms TTFB p95, while database metrics show 700 ms DB pool wait p95. Name two additional metrics to check and the fix order. **Hint:** inspect `pool.pending`, query duration, and request concurrency before touching `SETTINGS_MAX_CONCURRENT_STREAMS`.

**Exercise 2 — Measuring with Java.** Run `Http2Probe` against 10 small HTTPS test endpoints. Record `response.version()`, total time, and errors. Compare against `.version(HttpClient.Version.HTTP_1_1)` under identical conditions after warmup, across repeated runs and similar response sizes. Explain why total time may be similar—or HTTP/2 slightly slower—on small workloads over stable networks when the backend is the bottleneck.

**Exercise 3 — Analyzing Packet Loss.** One HTTP/2 connection carries stream A (large payload) and stream B (tiny JSON). When a TCP segment drops, B stalls too even though the server finished processing B. Distinguish this from B waiting on the DB, and explain what HTTP/3 changes versus what still requires backend optimization.

**Exercise 4 — Reading an Architecture.** Browser → gateway uses `h2`, gateway → Spring uses HTTP/1.1, and Spring → DB uses a 10-connection pool. Identify where to verify or change settings to enable multiplexing on the gateway → Spring hop, and explain why upgrading that hop alone will not keep p95 low when 100 requests contend for the DB.

**Completion criteria:** distinguish streams from TCP connections; explain clearly that **HTTP/2 removes HTTP-response serialization per connection yet does not eliminate TCP head-of-line blocking**; verify negotiated protocols with tools; and gather measurements proving whether the bottleneck sits in the network, gateway, Spring, or downstreams before optimizing.
