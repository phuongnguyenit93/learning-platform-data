# HTTP/2 Stream Concurrency and How It Differs from Physical Connection Count

In HTTP/1.1, when sending multiple concurrent requests to a service, a client typically had to open multiple TCP connections or queue requests behind each connection. **HTTP/2** changes this model through **multiplexing**: a single physical connection can carry many concurrent active **streams**. This is an important foundation for designing connection pools in service integration applications, yet it is also the source of a widespread misconception:

> **One HTTP/2 connection does not mean one active request. One hundred concurrent requests also do not require opening one hundred sockets.**

This lesson belongs to the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The direct topic is **HTTP/2 stream concurrency and how it differs from physical connection count**, covering protocol parameters, how connection pools allocate streams, server-advertised limits, flow control, timeouts, retries, and operational observability. Examples use **JDK HttpClient** and **Spring WebClient on Reactor Netty**; when evaluating Apache HttpClient 5, classic and async transports must also be distinguished.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP request**, **HTTP/2 stream**, **connection**, **TCP/TLS socket**, and **pool**.
2. Explain why multiple streams can run concurrently over one HTTP/2 connection.
3. Understand **SETTINGS_MAX_CONCURRENT_STREAMS**: who advertises it, which direction it bounds, and which streams count toward it.
4. Distinguish stream count limits from **flow-control windows**, bandwidth, CPU, and Java thread counts.
5. Estimate a pool's concurrency capacity without mistaking idealized slot math for actual throughput.
6. Configure HTTP/2 and concurrency limits in JDK `HttpClient` and Reactor Netty.
7. Recognize when pools open additional connections, queue requests, reset streams, or receive `GOAWAY`.
8. Plan measurement, testing, and operations to avoid pool starvation and timeouts under high load.

## 2. Four concepts that must be kept separate

| Concept | Nature | Common units |
| --- | --- | --- |
| **HTTP request** | An application operation sent to a server: GET, POST, PUT… | Request count; requests/s |
| **HTTP/2 stream** | A protocol-level independent frame-exchange flow inside a connection | Active streams; pending streams |
| **Physical connection** | A TCP transport link, typically with TLS for HTTPS | TCP sockets; active/idle connections |
| **Connection pool** | Manager that creates, reuses, limits, and closes connections | Max connections; pending acquire |

For a typical HTTP/2 connection over HTTPS:

~~~text
                 One physical TCP + TLS connection
       +-----------------------------------------------+
       | Connection #1                                 |
       |                                               |
       | Stream 1   GET /products/42   HEADERS, DATA   |
       | Stream 3   GET /products/43   HEADERS, DATA   |
       | Stream 5   POST /events       HEADERS, DATA   |
       | Stream 7   GET /products/44   HEADERS, DATA   |
       |                                               |
       |  Frames interleaved over the same TCP link    |
       +-----------------------------------------------+
                          |
                          v
                    One connection to server
~~~

The client-side **stream IDs** in this example are 1, 3, 5, and 7, matching the HTTP/2 rule for client-initiated streams. A stream ID is an internal protocol identifier, not a system-wide request sequence number, and does not indicate priority.

### One connection differs from one stream

**Connection #1** is a TCP/TLS connection persisting across multiple requests. When `GET /products/42` finishes, its stream closes, while the connection continues serving new requests. Closing a stream does not mean closing the socket.

If the connection closes due to a TCP or TLS failure, **every stream relying on that connection** can be affected. Conversely, an error on one stream does not necessarily break the entire connection; the protocol provides a per-stream reset mechanism.

### One stream differs from one Java thread

An HTTP/2 stream does not map 1:1 to a Java thread. With asynchronous HTTP clients, many streams can be multiplexed by a small number of event-loop threads. Conversely, a synchronous call can still block an application thread waiting for a result even when the underlying transport uses HTTP/2.

Therefore:

- **50 active streams** does not mean the application owns 50 TCP sockets.
- **50 active streams** also does not automatically mean 50 threads.
- **5 physical connections** does not mean the pool handles at most 5 concurrent requests.
- **1 HTTP/2 connection** does not guarantee high throughput or low latency for every workload.

## 3. HTTP/1.1 vs. HTTP/2: where does parallelism live?

In typical HTTP/1.1 usage, one connection serves only one active exchange at a time; to run multiple concurrent exchanges, the pool opens additional connections. HTTP/1.1 has a pipelining concept, but limited support and head-of-line blocking risks mean real-world clients rarely rely on it for parallel responses.

HTTP/2 lets responses interleave `DATA` frames on the same connection. Response A does not have to finish before part of response B can be transmitted.

~~~text
Typical HTTP/1.1

TCP #1: [ Request A ------ Response A -------- ]
TCP #2: [ Request B -- Response B -- ]
TCP #3: [ Request C ---------- Response C ------ ]

HTTP/2 multiplexing

TCP #1: [ A.headers | B.headers | C.headers |
         A.data | B.data | C.data | B.data |
         A.data | C.data | A.end | B.end | C.end ]
~~~

| Criterion | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Concurrency on one connection | Usually one active exchange | Multiple protocol-level parallel streams |
| Message framing | Sequential messages on a byte stream | HTTP/2 frames and stream IDs |
| TCP/TLS reuse | Keep-alive between requests | Keep-alive plus concurrent multiplexing |
| Connection-level limits | Pool and exchange state | Pool plus stream limits and flow control |
| Single-exchange failure | Can affect the connection | Can reset one stream without closing the connection |
| TCP packet loss | Affects the connection | Still affects every stream on that connection |

**Crucial point:** HTTP/2 solves head-of-line blocking at the **HTTP message scheduling** layer over one connection. It **does not eliminate TCP head-of-line blocking**: if a TCP segment is lost, subsequent bytes on the same socket must still wait for retransmission before the application receives ordered TCP data. HTTP/3 uses QUIC to address this differently at the transport layer; do not conflate HTTP/3 mechanisms with HTTP/2's TCP model.

## 4. What does stream concurrency mean?

**Concurrent streams** are incomplete streams coexisting simultaneously on an HTTP/2 connection—not the cumulative total of streams ever created. A connection may serve thousands of requests over time while holding only a few active streams at any given instant.

Per RFC 9113:

- Streams in the **open** state count toward the concurrency limit.
- **Half-closed (local)** or **half-closed (remote)** streams also count.
- **Closed** streams no longer occupy a slot.
- **Reserved** streams do not count toward the active stream limit under the same rule.

A simple GET typically passes through these states:

~~~text
idle
  |
  | Client sends HEADERS (GET ...)
  v
open or half-closed (local) if request already set END_STREAM
  |
  | Server returns response HEADERS / DATA
  v
half-closed / continues receiving body
  |
  | Receives END_STREAM from server
  v
closed --> stream slot is freed
~~~

If the client finishes sending the request while the server is still generating the response or streaming a long body, the stream still occupies part of the connection's concurrency capacity. **Receiving status and headers does not mean the stream has ended.**

### Timeline example

Suppose a connection permits at most **3 active streams**:

| Checkpoint | Active streams | Remaining slots |
| --- | --- | --- |
| t0 | None | 3 |
| t1 | GET A, GET B | 1 |
| t2 | GET A, GET B, GET C | 0 |
| t3 | A finishes; B, C remain alive | 1 |
| t4 | GET D opens; B, C, D remain alive | 0 |

A `GET E` arriving at `t2` may wait, or the pool may pick **another HTTP/2 connection** if policy and resources permit. It cannot become a fourth stream on a connection whose slots are full.

## 5. SETTINGS_MAX_CONCURRENT_STREAMS: peer-advertised limit

HTTP/2 uses **SETTINGS frames** for endpoints to advertise connection parameters. The key field here is **SETTINGS_MAX_CONCURRENT_STREAMS (0x03)**.

Per RFC 9113, this value indicates the number of concurrent streams **that the sender of the SETTINGS frame permits the peer to create**. It is a **directional** limit, not a single shared number for both sides.

~~~text
Client                                     Server
  |                                          |
  |<--- SETTINGS_MAX_CONCURRENT_STREAMS=80 --|
  |                                          |
  | Client may open up to 80 active          |
  | client-initiated streams on this conn    |
  |                                          |
  |--- SETTINGS_MAX_CONCURRENT_STREAMS=N --->|
  |                                          |
  | Limit for server-initiated streams       |
  | (not the client's request limit)         |
~~~

For client-request/server-response HTTP APIs, **the value advertised by the server** is what tells you how many concurrent request streams the client can open on one connection.

### There is no "HTTP/2 default = 100 streams"

The HTTP/2 standard defines the **initial value of `SETTINGS_MAX_CONCURRENT_STREAMS` as unlimited** before any setting is established, while **recommending** that an endpoint advertising a limit not set it needlessly below 100. That **does not mean every server defaults to exactly 100**:

- A server might advertise 50, 100, 250, or another value.
- A server might not advertise a specific limit.
- A client may enforce a lower local limit than the server.
- A proxy or load balancer may enforce its own limits on each hop.
- The value can change via a new `SETTINGS` frame during the connection's lifetime.

If the server lowers the limit, the client must respect the new limit when opening subsequent streams. Already-active streams may finish or be terminated by the server depending on protocol/implementation rules. Never treat the stream limit as a hard-coded constant copied from an example.

### A value of 0 is meaningful too

A limit of **0** temporarily prevents creating new streams in that direction. It does not mean "unlimited" or "disabled." Upon encountering a new setting of 0, the HTTP client must respect that state; the application may need to queue, switch connections, or fail by timeout depending on the implementation.

### Exceeding stream limit is not HTTP 429

If an endpoint actually sends `HEADERS` exceeding the peer-advertised limit, that is an HTTP/2 protocol violation; RFC 9113 describes stream errors such as **PROTOCOL_ERROR** or **REFUSED_STREAM**. This **differs** from HTTP status **429 Too Many Requests** returned by an API server for rate-limiting policy.

- **Stream limit:** protocol-level resource limit on a connection.
- **429:** application or gateway response indicating a request/rate limit.
- **503:** service unavailable; may be completely unrelated to stream limits.

During diagnosis, separate **pending streams**, **stream resets**, and **HTTP error statuses**.

## 6. Calculating idealized capacity of an HTTP/2 pool

Suppose a connection has:

- A **remote peer** limit of \(S_{\text{peer}}\).
- A **local/client** limit of \(S_{\text{local}}\), if configurable in the library.

When both limits are advertised, the usable limit for opening client → server streams does not exceed:

\[
S_{\text{effective}} = \min(S_{\text{peer}}, S_{\text{local}})
\]

If no explicit local limit is set, effective capacity must still obey the peer and other implementation bounds. This notation is a **slot-bound model**, not a throughput prediction formula.

In an idealized case with \(C\) identical connections to the same destination, each with \(S_{\text{effective}}\) streams per connection, the modeled stream slots are:

\[
K_{\text{slots}} \leq C \times S_{\text{effective}}
\]

When connections have different limits, sum across each connection: \(K_{\text{slots}} \leq \sum_{i=1}^{C} S_i\).

**Do not infer `throughput = slot count`.** Real serving capacity is bounded by bandwidth, server processing time, data volume, flow control, CPU, memory, scheduling policies, and downstreams.

### Three capacity calculation examples

| Example | Connection count | Server limit / local limit | Idealized slots |
| --- | ---: | ---: | ---: |
| **A** | 1 | 100 / 50 | **50** |
| **B** | 2 | 100 / 100 | **200** |
| **C** | 4 | 30 / 50 | **120** |

In **A**, one hundred requests arrive simultaneously: at most 50 streams run on the connection due to the local limit, while the rest queue unless another connection is opened. In **B**, if the pool actually uses two connections and distributes streams properly, 150 requests can obtain slots without needing 150 sockets. In **C**, raising the local limit from 50 to 100 does not help if the server only grants 30 per connection.

Do not apply "180 requests / 100 streams = must have 2 TCP connections" as an absolute runtime rule. The pool may open more, fewer, or queue depending on policy, TLS state, origin count, reuse eligibility, and instantaneous load.

### Relating Little's Law during planning

In steady state, average active requests \(L\), throughput \(\lambda\), and time spent in the system \(W\) are approximately related by:

\[
L = \lambda W
\]

For example, if a service receives **400 requests/second** with an average response time of **0.2 seconds**, average active requests are roughly **80**. This guides required concurrency, **but does not replace measuring P95/P99, burst traffic, or analyzing tail latency**. When `W` rises due to a slow upstream, concurrency climbs even when incoming RPS stays unchanged.

In practical design, set application concurrency thresholds below the level that overloads the backend rather than exhausting every available stream slot at all costs.

## 7. Multiplexing does not bypass bandwidth and flow control

Every HTTP/2 `DATA` frame carries a **stream ID**. Multiple streams can interleave `DATA` frames, yet all share the bandwidth of one TCP connection and must obey **two layers of flow control**:

1. **Stream-level window**: limits additional `DATA` bytes that can be sent on a single stream without fresh credit.
2. **Connection-level window**: limits additional `DATA` bytes that can be sent across **all streams** on the connection.

~~~text
                    TCP CONNECTION
                Connection window = Wc
                     /     |     \
                    /      |      \
               Stream A  Stream B  Stream C
                Window A  Window B  Window C

     To send DATA on stream B:
     - Window B must have remaining credit
     - Connection window Wc must also have remaining credit
~~~

The receiver grants additional credit via **WINDOW_UPDATE** frames. Per RFC 9113, the initial window is **65,535 bytes** per stream and for the connection; implementations may adjust and update it. These are **byte windows**, not concurrent stream counts. Never equate `SETTINGS_INITIAL_WINDOW_SIZE` with `SETTINGS_MAX_CONCURRENT_STREAMS`.

### What happens when a stream reads slowly?

Suppose the application reads stream A's response very slowly:

- Stream A can exhaust its own receive window.
- If connection-level credit is also exhausted, other streams on the same connection can be blocked from receiving/sending `DATA`.
- If the client fails to consume or release response bodies properly, stream A lingers, occupying concurrency slots and increasing pending requests.
- Even with 100 stream slots, they do not receive 100× the bandwidth of a single connection.

Hence **body lifecycle management** is just as important as connection count. Read, close, or release streams properly per protocol; avoid leaving `InputStream`/`Flux` open indefinitely or buffering unbounded responses in RAM.

### HTTP/2 does not automatically guarantee fairness

Streams share a connection, while frame scheduling and prioritization depend on implementation, server, proxy, and network. Never assume every stream always receives an equal share of bandwidth. Legacy HTTP/2 priority schemes have evolved across spec revisions; applications should not rely on HTTP/2 stream IDs or arbitrary priority headers to guarantee SLAs.

## 8. Impact of TCP head-of-line blocking

Multiplexing prevents one large response from necessarily blocking all small requests at the **HTTP layer**. However, every frame on the connection is still carried by a single TCP byte stream.

~~~text
TCP byte order: [A1][B1][C1][A2][B2][C2]
                       X
                 lost segment B1

TCP must recover byte order before the application
can receive subsequent bytes in sequence.
=> A, B, and C on the connection can all be affected.
~~~

Cases where opening additional connections or isolating workloads is worth considering:

- Large file transfers coexisting with small RPCs requiring very low latency.
- Long-lived streams lasting many minutes or indefinitely.
- High packet-loss/jitter networks where a single connection cannot reach target throughput.
- Services with distinct QoS tiers or tenants requiring resource isolation.

Do not conclude "the fewer TCP sockets, the better" for every workload. There is a balance among TCP/TLS overhead, memory, stream counts, bandwidth, and fault isolation.

## 9. Does an HTTP/2 pool decide to open a connection or a stream?

Imagine an application sending **150 concurrent requests** to an origin where the server permits **100 active streams per connection**.

If the pool prioritizes filling one connection first, the timeline might look like:

~~~text
T0: Connection #1 opens, 0 active streams
T1: Client opens streams 1..100 on connection #1
T2: 50 additional requests arrive
T3: Pool chooses one of:
    - Open connection #2 if permitted
    - Queue waiting for existing streams to finish
    - Reject/time out if pool policy is exceeded
~~~

If the pool opens connection #2, you may see **2 physical connections and 150 active streams**. If only one connection is allowed, there are at most **100 active streams and 50 waiting requests**, assuming none have finished yet.

### Three types of limits that can cause queuing

| Limit | Where does it live? | Symptom |
| --- | --- | --- |
| **Max physical connections** | Connection pool | Cannot open more TCP/TLS connections |
| **Max concurrent streams** | Server `SETTINGS` or client policy | Cannot open new streams on a connection whose slots are full |
| **Application concurrency** | Semaphore, rate limiter, Reactor `flatMap` concurrency… | Requests have not even reached the HTTP transport |

Separating these three queues is critical when diagnosing latency. If an application semaphore is full, raising `maxConnections` may have **no effect**. If slow response bodies fill up active streams, adding worker threads may also fail to address the root cause.

### HTTP/2 connection pools do not always use the HTTP/1.1 model

In HTTP/1.1, a connection is **leased** for a single request and then returned to the pool. In HTTP/2, many requests can simultaneously use one connection to open independent streams. Therefore, **active connections** and **active streams** can diverge widely.

Some libraries default to opening new connections under high concurrency even when an existing connection still has stream headroom. Other libraries offer **strict connection reuse** to fill existing connections' stream capacity first. Confirm exact behavior against the documentation/version of your transport.

## 10. HTTP/2 negotiation: not every HTTPS request is H2

HTTP/2 over HTTPS is normally negotiated via **ALPN** during the TLS handshake. When a server or proxy does not support HTTP/2 and the client allows fallback, requests can run over **HTTP/1.1**.

~~~text
Client -- TLS ClientHello (ALPN: h2, http/1.1) --> Server
Client <-- TLS/ALPN selects protocol             -- Server

If h2 is chosen:
    one connection can carry multiple streams

If http/1.1 is chosen:
    corresponding HTTP/1.1 pooling model applies
~~~

A few caveats:

- Setting "prefer HTTP/2" does not guarantee the actual connection is H2.
- A proxy may use HTTP/2 on one hop and HTTP/1.1 on the next hop.
- HTTP/2 cleartext (**h2c**) exists but is not equivalent to arbitrary plain HTTP connections; both client and server must explicitly support it.
- A server may accept HTTP/2 at ingress while calling its upstream over HTTP/1.1; client-side stream counts say nothing about backend TCP pools.
- Connection coalescing across multiple authorities imposes strict certificate, hostname/origin, and implementation conditions; **never assume** one socket is shared across all domains.

When benchmarking or troubleshooting, log the **actual observed HTTP version on the wire**, not merely the configured protocol preference.

## 11. JDK HttpClient: selecting HTTP/2 and checking actual protocol

JDK `HttpClient` supports HTTP/2 and HTTP/1.1. In Java 11+, you can set the preferred version at the client level and inspect `response.version()`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkHttp2Example {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding());

        System.out.println("status=" + response.statusCode());
        System.out.println("version=" + response.version());
    }
}
~~~

`api.example.com` is an illustrative endpoint; replace it with a real server when running. `BodyHandlers.discarding()` avoids retaining the body in RAM when the application only cares about status and version.

**Note:** `version(HTTP_2)` only sets a preference; a request may still use HTTP/1.1 depending on server support or protocol negotiation. The JDK manages connections internally; its public `HttpClient` API **does not expose a portable per-connection stream count setting like Reactor Netty's `Http2AllocationStrategy`**. Do not treat example stream limits as JDK defaults.

### sendAsync does not create "one TCP connection per future"

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<Void>> first =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.discarding());
CompletableFuture<HttpResponse<Void>> second =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.discarding());

CompletableFuture.allOf(first, second).join();
~~~

Two futures represent two **logical** HTTP exchanges; the transport may use the same HTTP/2 connection, two distinct connections, or fall back to HTTP/1.1 depending on implementation and network state. This snippet does not control physical stream counts. For thousands of requests, cap concurrency at the application layer and enforce timeouts; never fire unbounded futures expecting the pool alone to protect the entire system.

When the response body is returned as an `InputStream`, callers must still consume/close the stream properly. Future completion **does not guarantee the body stream was fully read** if the `BodyHandler` simply hands an `InputStream` to the application.

## 12. Spring WebClient and Reactor Netty: two separate sets of limits

When Spring `WebClient` uses **Reactor Netty**, you can configure the HTTP/2 transport and pool parameters. Modern Reactor Netty documentation describes **Http2AllocationStrategy** to tune connection counts and concurrent streams.

### Example limiting to at most 4 connections and 50 streams/connection

The following snippet illustrates a Reactor Netty version providing `Http2AllocationStrategy` and APIs documented in current releases. Select dependencies matching your project's Spring Boot version rather than mixing versions manually:

~~~java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.Http2AllocationStrategy;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog-h2")
        .allocationStrategy(Http2AllocationStrategy.builder()
                .maxConnections(4)
                .maxConcurrentStreams(50)
                .strictConnectionReuse(true)
                .build())
        .metrics(true)
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .protocol(HttpProtocol.H2)
        .secure()
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

Explanation:

- **maxConnections(4)**: limits connections within the provider's pool scope, **not at most four concurrent requests**.
- **maxConcurrentStreams(50)**: local cap of 50 streams/connection; if the server only permits 30, effective streams per connection cannot exceed 30.
- **strictConnectionReuse(true)**: prefers reusing existing connections that still have stream capacity before opening new connections, reducing TCP/TLS cost.
- **protocol(H2)**: requires H2 transport; over HTTPS this uses TLS/ALPN. If HTTP/1.1 fallback is needed, configure protocols suitable for your environment rather than assuming H2-only falls back automatically.
- **metrics(true)**: enables pool metrics via Micrometer when the corresponding dependencies are present.

Assuming all four connections have a local limit of 50 and the server accepts at least 50, the pool has **up to 200 idealized stream slots**. This is neither a guarantee of always sustaining 200 concurrent requests nor that every stream sees single-request latency.

**Lifecycle management:** the provider can be shared across multiple `WebClient`s; dispose it only at application shutdown or when no clients use it anymore. Never create and dispose a provider per API request.

### Capping concurrency at the Reactor layer

In addition to the pool, place limits on the reactive workflow:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<List<String>> productResponses =
        Flux.range(1, 120)
                .flatMap(id -> webClient.get()
                        .uri("/v1/products/{id}", id)
                        .retrieve()
                        .bodyToMono(String.class)
                        .timeout(Duration.ofSeconds(5)),
                        24) // At most 24 active inner publishers at a time.
                .collectList();
~~~

In this pipeline, `flatMap(..., 24)` bounds the concurrency of **a single subscription** to 24 concurrent requests/inner publishers. It does **not** set `SETTINGS_MAX_CONCURRENT_STREAMS`, guarantee HTTP/2, or limit total requests across other workflows in the process. If multiple callers subscribe to `productResponses` concurrently, total concurrency can exceed 24.

This snippet uses `String.class` to focus on the concurrency mechanism. For large responses, avoid collecting 120 strings via `collectList()` without memory bounds; use DTOs, streaming, or bounded chunk processing.

### Do not configure only the pool and ignore admission control

Suppose a pool provides 200 stream slots while the actual backend can only handle 40 concurrent requests gracefully. Setting application concurrency to 40–60 can yield more stable latency than trying to saturate all 200 slots. HTTP/2 lets you open more streams; it does not automatically scale the server's database, CPU, or downstreams.

## 13. Apache HttpClient 5: classic vs. async

Apache HttpClient 5 offers multiple implementations:

- **Classic HttpClient:** blocking I/O API suited for many HTTP/1.1 scenarios using traditional connection pooling.
- **Async HttpClient:** event-driven, supporting HTTP/2 multiplexing.
- **Async HTTP/2 HttpClient:** focused on HTTP/2 and sending multiple exchanges over a connection—not simply a renamed classic client.

Do not take `max connections per route` from a **classic HTTP/1.1 pool** and treat it as equivalent to HTTP/2 stream count. Before benchmarking, verify the exact implementation (classic vs. async), actual protocol version, peer stream limits, and active connection management API.

With Spring `RestClient` using classic Apache HttpClient as its request factory, do not assume requests travel over HTTP/2 merely because the artifact version is **5**. If multiplexing is a key requirement, choose a transport with explicit HTTP/2 support and verify via testing.

## 14. Cancellation, RST_STREAM, and GOAWAY

### Cancelling a single stream

HTTP/2 uses the **RST_STREAM** frame to cancel a single stream or report a stream-level error. Under normal conditions, cancelling stream A **does not require** closing the connection carrying streams B and C:

~~~text
Connection #1
  Stream A: GET /slow  -- RST_STREAM --> closed
  Stream B: GET /fast  -- DATA -------> completes
  Stream C: GET /tiny  -- DATA -------> completes
~~~

However, cancelling a publisher or `CompletableFuture` **does not prove the server did not process the request**. The server may have already committed to a database or completed the business action before receiving `RST_STREAM`.

### GOAWAY is a connection-level signal

The **GOAWAY** frame notifies an endpoint that the sender is stopping acceptance of new streams on the connection per HTTP/2 rules. It carries a **last stream ID** indicating which streams may have been processed. Already-active streams may finish or fail depending on the situation.

Upon receiving `GOAWAY`, the HTTP client typically needs a new connection for subsequent requests. However, the application **must not blindly retry every write operation just because of `GOAWAY` or connection reset**. Evaluate whether the server may already have executed the request and use idempotency keys or reconciliation when needed.

### Failure scope

| Event | Potential blast radius | What to do? |
| --- | --- | --- |
| `RST_STREAM` for stream X | Usually stream X only | Classify error code and retry conditions |
| One slow stream not reading body | That stream's slot; may apply flow-control backpressure | Consume or release the body |
| TCP socket reset | All streams on that connection | Open another connection; classify outcomes as uncertain |
| TLS failure during setup | New connection | Fix trust/certificate configuration; do not retry blindly |
| `GOAWAY` | Current connection and streams opened beyond allowed mark | Stop opening new streams there; govern retries carefully |
| Server changes `SETTINGS` limit | Allowed count of newly opened streams | Respect new limit; monitor pending |

### Unreleased body streams can choke the pool

This is a subtle root cause when physical connections are few yet latency climbs:

1. The client receives response headers for 100 streams.
2. Code fails to subscribe/read bodies or leaves `InputStream`s unclosed.
3. Many streams remain alive, occupying slots or flow-control credit.
4. New requests wait for slots even though the pool holds only a couple of sockets.
5. The application increases `maxConnections`, masking symptoms without fixing the body leak.

With **JDK HttpClient**, use try-with-resources when receiving `BodyHandlers.ofInputStream()`. With **WebClient**, use `retrieve().bodyToMono(...)`, `bodyToFlux(...)`, or manage `ClientResponse.releaseBody()` when handling responses manually. If manipulating pooled `DataBuffer`s directly, follow buffer release rules strictly, especially on errors and cancellations.

## 15. Timeouts and latency when streams must wait

Total call duration can span multiple stages:

~~~text
Application queue
      |
      v
Pool pending acquire
      |
      v
TCP / TLS / ALPN connect if needed
      |
      v
Wait for stream slot (if HTTP/2)
      |
      v
Server receives request / processes
      |
      v
Response HEADERS
      |
      v
Response DATA / decode body
      |
      v
Application completes
~~~

A **response timeout** only targets certain stages of the HTTP transport; it does not automatically cover time spent across every queue, retry backoff, decoding step, or business logic. Distinguish:

| Timeout | Meaning |
| --- | --- |
| **Pending acquire timeout** | Request waited too long for pool to grant a connection/stream |
| **Connect timeout** | Establishing a new TCP connection took too long |
| **TLS handshake timeout** | TLS handshake took too long |
| **Response/read timeout** | Waiting for response data per transport semantics |
| **Overall deadline** | Total time for the whole operation, including queues, exchanges, retries, and processing |

Align the overall deadline closely with the SLA and ensure cancellation/cleanup propagates to the transport. Simply increasing timeouts on every 504 causes requests to hold stream slots longer and worsens pool congestion.

## 16. Observing the right metrics: connections vs. streams

Operating HTTP/2 requires at least **two metric groups**:

### Physical connection metrics

- **Total connections**: existing connections.
- **Active/idle connections**: connection state as defined by the implementation.
- **Connection creation / close rate**: frequency of opening and tearing down TCP/TLS connections.
- **TLS handshake latency**: cost of establishing new connections.
- **Connection errors**: resets, `GOAWAY`, socket/TLS errors.

### Stream and request metrics

- **Active streams**: existing HTTP/2 streams.
- **Pending streams**: requests waiting for an HTTP/2 slot.
- **Stream reset/error**: stream-level errors such as `REFUSED_STREAM` or `RST_STREAM`.
- **Request latency**: total logical request time, separating TTFB and body completion where available.
- **In-flight requests**, **timeouts**, **retries**, **response statuses** per endpoint.

In Reactor Netty, enabling Micrometer on `ConnectionProvider` can expose metrics such as:

~~~text
reactor.netty.connection.provider.total.connections
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.active.streams
reactor.netty.connection.provider.pending.streams
~~~

These metric names follow Reactor Netty release documentation; availability and tags depend on version, provider, and instrumentation setup. Read metrics **together**, for example:

| Observation | Possibilities to check |
| --- | --- |
| Few connections, many active streams, low pending | Multiplexing is working effectively |
| Connections at cap, pending streams rising | Stream capacity or pool policy bottleneck |
| High active streams despite very low traffic | Unfinished body reads, long-lived streams, or flow control |
| Connections rising rapidly while active streams stay low | Pool opening new connections, lack of reuse, redirects, or changing origins |
| HTTP/1.1 connections rising with zero H2 active streams | ALPN/transport fallback or HTTP/2 not actually negotiated |
| P99 latency rising while RPS stays flat | Slow upstream, growing queues, retries, or flow control |

Never substitute JVM thread counts for active streams. Similarly, do not declare "the pool is healthy" just because TCP connection counts are small: inspect pending counts, stream utilization, and body processing duration.

## 17. Practical problem: 300 simultaneous requests to Catalog API

An application needs to query **300 products** as soon as a user opens a report page. Suppose:

- Each GET is small, averaging 100–200 ms when the backend is healthy.
- The HTTP/2 server advertises 100 concurrent streams/connection.
- The client permits at most 2 connections with a local limit of 80 streams/connection.
- Initial application logic fires 300 concurrent requests.

### Layer-by-layer analysis

1. **Peer limit:** 100 streams/connection.
2. **Local limit:** 80 streams/connection.
3. **Idealized stream slots per connection:** `min(100, 80)` = **80**.
4. **Two connections:** at most **160 idealized slots** if both open and are fully utilized.
5. **300 simultaneous requests:** requests beyond 160 must wait, get rejected, or be handled via another queue/backpressure mechanism; all 300 cannot open simultaneously on just those two connections.

Design options may include:

- Lowering application-layer concurrency to 40–80 to avoid massive queuing.
- Using pagination/batching if supported by the API and suitable for the data.
- Measuring TTFB, response body duration, pending streams, server CPU, and downstream database load.
- Tuning `maxConnections` or local stream limits **after** measuring, never changing both blindly.
- Applying timeouts and a retry budget; favoring partial completion or cached results if UX permits.

### Why merely raising connections to 10 can worsen results

Ten connections with 80 slots yield 800 idealized slots, yet the server might only handle 120 concurrent requests efficiently. Pushing concurrency too high causes:

1. Server queues to grow and P99 latency to spike.
2. Timeouts and retries to climb.
3. Retries to pile even more load onto the server.
4. The client to open more connections to "clear queues," creating a negative feedback loop.

The sustainable solution is **admission control + bounded retries + pinpointing the real bottleneck**, not merely raising stream ceilings.

## 18. Designing tests to distinguish concurrency from pool size

Set up a mock HTTP/2 server genuinely supporting H2 over TLS, capable of explicitly setting `SETTINGS_MAX_CONCURRENT_STREAMS`, delaying `HEADERS`, sending `DATA` slowly, resetting streams, and sending `GOAWAY`.

### Test matrix

| Test | Setup/condition | What to observe |
| --- | --- | --- |
| 1. Negotiation | H2 over HTTPS | Actual negotiated version is HTTP/2 |
| 2. Single connection | 1 connection, server limit 50 | Multiple active streams run on the same socket |
| 3. Slot exhaustion | 1 connection, 50 slots, 80 requests | Pending streams or rejection works per policy |
| 4. Opening another connection | 2 connections, 50 slots/connection | Total streams can exceed 50 when pool permits |
| 5. Server limit smaller than local | Peer 20, local 50 | Never opens more than 20 streams per connection |
| 6. Server updates `SETTINGS` | Lower stream limit under load | Client respects the new limit |
| 7. Flow control | One stream reads body very slowly | Inspect windows and impact on sibling streams |
| 8. Cancellation | Cancel a streaming request | Stream cancels/closes; sibling connections keep serving |
| 9. `GOAWAY` | Server retires connection | Client stops opening new streams there and obeys retry contract |
| 10. TCP reset | Reset socket with multiple active streams | Streams on that connection report appropriate errors |
| 11. HTTP/1.1 fallback | Target supports HTTP/1.1 only | Do not assume multiplexing still occurs |
| 12. Slow body | Fast `HEADERS`, slow `DATA` | TTFB differs from body completion time |
| 13. Pool teardown | Dispose provider while requests remain | Verify clean lifecycle/shutdown and zero leaks |
| 14. POST retry | Response lost after server commits data | No duplicates when idempotency is enforced |

### Values to record in benchmark reports

- Versions of JDK, Spring `WebClient`, Reactor Netty, or Apache HttpClient.
- Server/gateway version and actual HTTP protocol.
- Advertised limits: `SETTINGS_MAX_CONCURRENT_STREAMS` and flow-control windows if measurable.
- Pool `maxConnections`, local stream limit, reuse policy, pending timeout.
- Total requests, payload sizes, server latency, network error rates.
- Active/pending streams, active/pending connections, requests/s, P50/P95/P99 latency.
- Timeouts, retries, stream resets, `GOAWAY` counts, and backend resource impact.

Comparisons must keep target RPS and payload size constant; never compare HTTP/1.1 at 10 concurrent requests against HTTP/2 at 200 concurrent requests and attribute the entire difference to the protocol.

## 19. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "HTTP/2 runs only one request per connection" | One connection can carry many active streams simultaneously |
| "100 futures means 100 TCP sockets" | Futures are logical exchanges, not sockets |
| "HTTP/2 servers always allow 100 streams" | Limit is peer-advertised; there is no fixed default of 100 |
| "`maxConnections=10` means only 10 requests can run" | HTTP/2 can carry many streams per connection |
| "500 stream slots means serving 500 RPS" | Concurrency slots are not throughput |
| "`SETTINGS_INITIAL_WINDOW_SIZE` is the stream count" | It is the flow-control byte window |
| "HTTP/2 eliminates TCP head-of-line blocking" | HTTP/2 still runs over TCP, so packet loss impacts multiple streams |
| "Status 429 means HTTP/2 stream slots are exhausted" | 429 is an HTTP rate-limiting status, not a stream protocol error |
| "Receiving response headers frees the stream slot" | The stream may still have an unfinished body |
| "Raising `maxConnections` always lowers latency" | Can raise backend load/timeouts and TCP/TLS overhead |
| "Selecting H2 guarantees traffic uses H2" | ALPN, server, proxy, and fallback affect the actual protocol |
| "Cancelling a future guarantees the server never processed it" | The server may have already processed it before cancellation |
| "Low active pool connections means no bottleneck" | Inspect active/pending streams and body lifecycle |

## 20. Checklist for HTTP/2 clients in production

- [ ] Verify the **actual protocol** (HTTP/2 vs. HTTP/1.1) and all proxy/load balancer hops.
- [ ] Distinguish **physical connection** metrics from **active/pending stream** metrics.
- [ ] Know what `SETTINGS_MAX_CONCURRENT_STREAMS` the server advertises; do not hard-code "100."
- [ ] Configure local stream limits and `maxConnections` appropriate to your version/transport.
- [ ] Enforce application-layer admission control and overall deadlines, not just at the connection pool.
- [ ] Monitor pending acquire, pending streams, P95/P99, and stream/connection-level errors.
- [ ] Manage response bodies: consume, close, or release on errors and cancellations too.
- [ ] Prevent long-lived streaming from monopolizing all slots needed by low-latency RPCs.
- [ ] Inspect flow-control windows, payload sizes, bandwidth, and backpressure for large bodies.
- [ ] Test `SETTINGS` updates, `RST_STREAM`, `GOAWAY`, TCP resets, and HTTP/1.1 fallback.
- [ ] Do not retry side-effecting requests without idempotency or reconciliation.
- [ ] Close/dispose connection pools at application shutdown, never per request.
- [ ] Do not share tokens/cookies across wrong hosts when clients span multiple authorities or redirects.
- [ ] Tune configuration via benchmarks bounded by backend capacity, never blindly maximizing connections.

## 21. Self-check questions

1. An HTTP/2 connection has 40 active streams. Are there necessarily 40 TCP sockets?
2. A server advertises `SETTINGS_MAX_CONCURRENT_STREAMS=30`. Which side's stream creation does this limit on that connection?
3. If the client sets local max=20 while the server sets max=80, how many active request streams can open on one connection under the two-limit model?
4. With 3 connections and at most 50 streams per connection, what is the idealized slot count? Why can it not be treated as RPS?
5. Why does a half-closed stream still occupy a slot?
6. Distinguish `SETTINGS_MAX_CONCURRENT_STREAMS` from `SETTINGS_INITIAL_WINDOW_SIZE`.
7. Does HTTP/2 completely eliminate head-of-line blocking during TCP packet loss?
8. When a pool has one connection and every stream slot is busy, what are two common choices the pool has?
9. Why does receiving `ClientResponse` or `HttpResponse<InputStream>` not guarantee the stream is finished?
10. Does Reactor `flatMap(..., 24)` cap all requests across the entire JVM down to 24 streams?
11. Upon `RST_STREAM`, must the entire connection be closed?
12. Why does raising `maxConnections` not necessarily improve P99 when the server is already overloaded?

**Suggested answers:** (1) No, 40 streams can share one socket. (2) Limits streams the server permits the client to initiate when the server sends the setting. (3) 20. (4) 150 idealized slots, though RPS still depends on latency and processing capacity. (5) One direction closed while the other can still transmit data. (6) One counts streams; the other is a byte credit per stream/connection. (7) No. (8) Open a new connection if allowed, or queue/wait for a slot. (9) The body may not have been read or closed yet. (10) No, it only limits inner publishers within that single pipeline/subscription. (11) No, the individual stream can usually be cancelled independently. (12) Backend CPU/DB/queues remain the bottleneck; extra connections can increase load.

## 22. Standards and reference sources

- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): Streams and Multiplexing (Section 5), Stream Concurrency (5.1.2), Flow Control (5.2), SETTINGS (6.5), RST_STREAM (6.4), and GOAWAY (6.8).
- [Reactor Netty — HTTP Client, Connection Pool / HTTP/2](https://projectreactor.io/docs/netty/release/reference/http-client.html): `Http2AllocationStrategy`, `maxConnections`, `maxConcurrentStreams`, `strictConnectionReuse`, and Micrometer active/pending stream metrics.
- [JDK 21 — HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP version, `send`, `sendAsync`, and connection management.
- [Apache HttpClient 5 — Getting Started](https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html): distinguishing classic, async, and async HTTP/2 clients, and I/O-model multiplexing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, idempotency, and response status codes.

**Remember:** HTTP/2 increases concurrent exchange capacity **over a single physical connection** through multiplexing, yet concurrency is governed by **stream slots**, while data transfer speed remains subject to **flow control, TCP, network conditions, and server resources**. A healthy pool cannot be judged by socket count alone: inspect the actual protocol, connection count, active/pending streams, body consumption duration, P99 latency, and errors together. Only by measuring across all these layers can you size connections and streams reliably for an HTTP client.
