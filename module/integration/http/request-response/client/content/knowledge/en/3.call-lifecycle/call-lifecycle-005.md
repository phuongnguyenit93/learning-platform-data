# Maintaining HTTP/1.1 Connections and Multiplexing Streams over HTTP/2

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client does more than send the right URI, method, and headers. The client must also use connections appropriately, handle timeouts and errors when the network changes, and allow observing actual effectiveness. This article belongs to the **Call Lifecycle** chapter and focuses on two foundational mechanisms: **HTTP/1.1 persistent connections** and **HTTP/2 multiplexing**.

These two mechanisms solve related but distinct problems:

- **HTTP/1.1 keep-alive:** after completing an HTTP exchange, an open connection can be reused for the next exchange, reducing TCP/TLS setups.
- **HTTP/2 multiplexing:** multiple HTTP streams can be active simultaneously over a single connection, with frames from different streams interleaved; thus, one slow response does not necessarily force other responses to wait their turn at the HTTP layer.

You should not assume HTTP/2 is always faster, or that an HTTP client using keep-alive automatically supports multiple concurrent requests over the same connection. Actual efficiency depends on the negotiated version, server characteristics, network, pool, and how the application reads data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the steps to select, establish, reuse, and close an HTTP client connection.
2. Accurately explain the benefits and limits of HTTP/1.1 persistent connections, including when the server closes idle connections.
3. Distinguish HTTP/1.1 pipelining from HTTP/2 multiplexing and head-of-line blocking.
4. Explain HTTP/2 streams, frames, flow control, concurrent stream limits, and connection-closing signals.
5. Configure JDK HttpClient to prefer HTTP/2, inspect the actual negotiated version, and understand the role of Spring RestClient/WebClient.
6. Design tests for timeouts, pool saturation, dropped connections, and HTTP/2 downgrade.

## 2. Where Does the Connection Sit in the Call Lifecycle?

An HTTPS request typically goes through a sequence of work like the following; exact ordering and whether a phase occurs depend on the environment:

~~~mermaid
flowchart TD
    A["Application creates request"] --> B{"Pool has reusable connection?"}
    B -- "Yes" --> F["Send HTTP request / open HTTP/2 stream"]
    B -- "No" --> C["DNS / routing / proxy (if needed)"]
    C --> D["Establish TCP"]
    D --> E["TLS, ALPN, and protocol selection (HTTPS)"]
    E --> F
    F --> G["Receive headers and response body"]
    G --> H{"Exchange complete, connection still usable?"}
    H -- "Yes" --> I["Keep/return connection to pool or continue other streams"]
    H -- "No" --> J["Close or discard connection"]
~~~

A **TCP connection** is an ordered byte channel between two endpoints; with HTTPS, TLS runs on top of TCP. An **HTTP exchange** is a request paired with its corresponding response. An **HTTP/2 stream** is an independent logical exchange unit in the HTTP/2 protocol, carried as frames over a connection.

New connection setup time may include DNS, TCP handshake, and TLS handshake. When a reusable connection is retained, the client cuts connection setup cost on subsequent calls; however, a reused connection can still break due to load balancers, firewalls, server restarts, or idle timeouts.

**One connection does not equal one request:** with HTTP/1.1, a connection typically serves multiple exchanges sequentially over time; with HTTP/2, a connection can carry multiple concurrent streams.

## 3. HTTP/1.1: Keeping Connections After a Response

### 3.1. How Do Persistent Connections Work?

HTTP/1.1 allows **persistent connections** by default unless one side signals it wants to close, for example with the **Connection: close** header. With a persistent connection:

1. The client sends request A.
2. The server sends all of response A, including a properly framed body.
3. Both sides keep the TCP/TLS connection open.
4. The client sends request B over that connection, avoiding creating a new connection while the connection remains valid.

~~~text
HTTP/1.1 over one TCP/TLS connection (common flow, no pipelining)

Client  ---- Request A --------------------> Server
Client  <------------------- Response A ---- Server
Client  ---- Request B --------------------> Server
Client  <------------------- Response B ---- Server
          ^ the same connection is reused ^
~~~

**Connection: keep-alive** in HTTP/1.1 usually does not need to be sent to enable persistent connections because persistence is the default behavior. Some intermediaries or older protocol versions have their own rules; always verify actual behavior rather than blindly adding this header to every request.

A client can reuse a connection effectively only after the previous response has been fully consumed or handled/closed according to the library's streaming API. For instance, if a response is read as a stream without being consumed or closed, the connection may not be released back to the pool on time.

### 3.2. Can HTTP/1.1 Send Concurrently Over One Connection?

HTTP/1.1 has the concept of **pipelining**: sending multiple requests back-to-back before the first response completes. However, responses to pipelined requests must be returned in the **exact order** of the requests. Due to compatibility risks with older servers/proxies and head-of-line blocking issues, many modern HTTP clients do not use pipelining by default.

Therefore, the common practical model is **one active exchange per HTTP/1.1 connection at a time**. When multiple requests must run concurrently, the client typically uses **multiple connections** in a pool.

~~~text
HTTP/1.1: two concurrent requests, two connections (common pattern)

Connection #1  ---- Request A ---->  Server
               <---- Response A ---

Connection #2  ---- Request B ---->  Server
               <---- Response B ---
~~~

Do not confuse **a connection persisting across exchanges** with **multiple exchanges active in parallel**. Those are two separate capabilities.

### 3.3. Does Keep-Alive Mean Keeping the Connection Forever?

No. The server or a proxy can proactively close a connection after an idle period, upon reaching a request count limit, or when needing to free resources. The client can also evict a connection from the pool based on an idle timeout or configured lifetime.

A common scenario:

- The client keeps connection A in the pool.
- A load balancer closes A due to an idle timeout.
- The client assumes A is still valid and tries to reuse it.
- The request encounters an I/O error or the library detects the closed connection and may then open a new connection depending on implementation.

This case does not prove the remote service is down; it shows the pool and network device hold different states. Retry behavior depends on the request type, idempotency, and client policy.

**TCP keepalive** (an OS-level probing mechanism) and **HTTP persistent connections** are two different concepts. Configuring TCP keepalive does not turn HTTP/1.1 into HTTP/2, nor does it guarantee connections live forever. Whenever "keep-alive" appears in logs or configs, identify whether it belongs to the TCP, HTTP, or pool layer.

## 4. HTTP/2: Multiple Streams on One Connection

HTTP/2 preserves HTTP request/response semantics while changing wire encoding to **binary frames** and dividing logical exchanges into **streams**. Each stream has an ID; frames from multiple streams can interleave on a single TCP connection.

Example of three requests A, B, C sent nearly simultaneously:

~~~text
HTTP/2 over the same TCP/TLS connection (frame flow illustration)

Client -> Server:
    [HEADERS A, stream=1]
    [HEADERS B, stream=3]
    [HEADERS C, stream=5]

Server -> Client (frames can interleave):
    [HEADERS B, stream=3]
    [DATA B, stream=3]
    [HEADERS A, stream=1]
    [DATA A, stream=1]
    [HEADERS C, stream=5]
    [DATA C, stream=5]
    [DATA A, stream=1]
    [DATA C, stream=5]
    ...

The application reassembles frames by stream ID to receive responses A, B, and C.
~~~

Client-initiated streams normally use odd IDs; 1, 3, and 5 here are illustrative. Frames are not transmitted "simultaneously" at the byte level on the same TCP connection: they are **interleaved on the send schedule**. This is an important distinction from multiple parallel TCP connections.

### 4.1. HTTP/2 Improves Head-of-Line Blocking at the HTTP Layer

In HTTP/1.1 pipelining, if response A is slow, response B—even if already finished on the server—must wait in order to be sent. This is called **HTTP-layer head-of-line blocking**.

In HTTP/2, response B can send its frames and complete before response A, even though request A was issued earlier. Each stream maintains its own state, so the application can proceed with processing response B.

However, **HTTP/2 still runs over TCP**. TCP provides an ordered byte stream: if one TCP segment is lost, retransmission can temporarily stall data for **all** HTTP/2 streams sharing that connection. Thus, HTTP/2 reduces HTTP-layer head-of-line blocking caused by response ordering, **without eliminating transport-layer head-of-line blocking**.

When packet-loss latency is high, a single shared HTTP/2 connection can become a bottleneck. Comparisons must rely on workload, RTT, packet loss, and real measurements—not merely the protocol version number.

### 4.2. How Does a Stream Differ from a Connection?

| Property | TCP/TLS Connection | HTTP/2 Stream |
| --- | --- | --- |
| Scope | Transport channel between endpoints | One logical request/response within a connection |
| Identifier | Socket/connection managed by OS and client | Stream ID defined by HTTP/2 |
| Count | Pool may hold one or more connections | Multiple streams can be active on one connection |
| Errors | TCP reset usually affects every stream on the connection | Resetting a single stream normally does not require closing the whole connection |
| Termination | Close/timeout/GOAWAY and resource release | Stream ends upon receiving appropriate frames and close flags |
| Flow control | TCP congestion control; connection-level HTTP/2 flow control | Stream-level HTTP/2 flow control |

An HTTP/2 connection is not restricted to one stream, yet it also **does not guarantee unlimited streams**.

### 4.3. SETTINGS and Concurrent Stream Limits

HTTP/2 allows a peer to advertise **SETTINGS_MAX_CONCURRENT_STREAMS** to cap how many concurrent streams the peer accepts. If the client creates more requests than allowed, the connector may queue, throttle, or open another connection depending on implementation and configuration.

For example, suppose a server limits concurrent streams to 100. Having 300 concurrent requests to that service **does not mean** the client immediately runs 300 streams on one connection. Remaining requests may wait. If the wait queue grows too long, requests can hit their deadline before even reaching the server.

Similarly, HTTP/2 **flow control** uses stream-level and connection-level flow-control windows, updated via **WINDOW_UPDATE**. A consumer reading a body slowly can force the sender to stop sending DATA for that stream; a connection-level window limit can also affect other streams. Flow control regulates memory and data-ingestion rate at the HTTP/2 layer; it is distinct from TCP congestion control.

**Reactive application backpressure** helps the application pace data consumption, yet you should not mechanically equate every reactive signal with one `WINDOW_UPDATE` frame. Exact mapping depends on the transport and codec.

### 4.4. Header Compression, TLS, and Version Negotiation

HTTP/2 uses **HPACK** to compress headers, avoiding repeatedly sending identical header names/values within the same context. This helps when an application calls many APIs with similar header sets, though it does not eliminate all TLS, JSON, or application overhead.

Over HTTPS, client and server typically negotiate HTTP/2 via **ALPN** during the TLS handshake. A client may **prefer** HTTP/2 while the server, proxy, or network path only supports HTTP/1.1. When fallback occurs, the request can still succeed over HTTP/1.1.

HTTP/2 can also operate over cleartext (`h2c`) in suitable environments, though support and configuration vary by client/server. For service integration over the public Internet, treat HTTPS and ALPN as the primary case to study, and **inspect the actual version of the received response** when verifying behavior.

**Do not send `Connection`, `Keep-Alive`, `Upgrade`, or other HTTP/1.x connection-specific headers in HTTP/2 requests**. HTTP/2 forbids these headers, aside from the special rule for `TE: trailers`. Client libraries may strip, reject, or normalize them; applications should never inject `Connection: keep-alive` to "enable HTTP/2."

## 5. Comparing the Two Mechanisms with a Practical Scenario

Suppose an integration service needs to send six independent requests to the same partner. Each request takes about 100 ms on the server. Ignoring DNS/TCP/TLS costs, server-side limits, network congestion, and software overhead:

| Execution Approach | Network Picture | Ideal Time Just to Complete Six Responses |
| --- | --- | --- |
| HTTP/1.1, one persistent connection, sequential | A → B → C → D → E → F | Approximately 600 ms |
| HTTP/1.1, pool of six connections, parallel | A–F across six connections | Approximately 100 ms |
| HTTP/2, one connection, six concurrent streams | A–F on six streams over one connection | Approximately 100 ms |

This is a **mental model**, not a benchmark. HTTP/2 does not automatically make any single request execute faster. Benefits come from reducing the need to open many TCP/TLS connections and allowing multiple exchanges to overlap on one connection. Conversely, stream limits, flow control, a single TCP connection suffering packet loss, proxies, or overloaded servers can produce different results.

For APIs requiring ordering or having side effects, "can send in parallel" does not mean "should send in parallel." Ensure business dependencies and idempotency before optimizing concurrency.

## 6. Hands-On with JDK HttpClient

JDK HttpClient (since Java 11) supports HTTP/2 and HTTP/1.1. You can **prefer HTTP/2** when building the client, reuse the client across many requests, and inspect the actual version of each response.

The example below works on JDK 17+ and uses illustrative URLs that must be replaced with a real service before running:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class ProtocolDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest first = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpRequest second = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/43"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> a =
                client.sendAsync(first, HttpResponse.BodyHandlers.ofString());

        CompletableFuture<HttpResponse<String>> b =
                client.sendAsync(second, HttpResponse.BodyHandlers.ofString());

        CompletableFuture.allOf(a, b).join();

        for (HttpResponse<String> response : List.of(a.join(), b.join())) {
            System.out.println("Negotiated: " + response.version());
            System.out.println("Status: " + response.statusCode());
            System.out.println("Bytes (chars): " + response.body().length());
        }
    }
}
~~~

**Read the signals accurately:**

- **HttpClient.Version.HTTP_2** on the builder is the *preferred version*; **response.version()** indicates the actual version used for the exchange, which may be `HTTP_1_1` on fallback. You cannot rely solely on the builder option to claim requests multiplexed.
- **sendAsync** issues calls asynchronously; two requests can be active concurrently. However, whether they actually share **one HTTP/2 connection** must be confirmed via transport or server logs/telemetry.
- **HttpResponse.BodyHandlers.ofString()** reads the whole body into a string. For large/streaming data, select an appropriate body handler and consume or close the body properly to free resources.
- **connectTimeout** bounds connection setup in that phase; **request.timeout** sets the request time limit per JDK semantics. They do not automatically bound an entire multi-attempt workflow plus application processing time.
- The example uses **allOf(...).join()** to illustrate concurrency and does not implement a production application's overall deadline, cancellation, or retry policy.
- When receiving HTTP 429, 503, or 500, **sendAsync** can still complete normally with an `HttpResponse` containing that status. HTTP error statuses and DNS/TLS/socket exceptions are two separate signal classes that must be handled distinctly.

A valuable verification method is running this code against two test endpoints: one supporting ALPN `h2` and one supporting only HTTP/1.1. Compare **response.version()**, completion times, and connection identifiers on the server.

## 7. Role of Spring RestClient and WebClient

In Spring applications, the high-level API and the transport engine are configured separately. Therefore, **the Spring API itself does not dictate the HTTP version on the wire**.

### 7.1. RestClient Using the JDK Transport

~~~java
java.net.http.HttpClient jdkEngine = java.net.http.HttpClient.newBuilder()
        .version(java.net.http.HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

String orderJson = restClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .body(String.class);
~~~

**RestClient** provides a synchronous API; **JdkClientHttpRequestFactory** bridges to **JDK HttpClient**. This snippet prefers HTTP/2 at the transport, yet **a synchronous RestClient call still blocks the calling thread** until a result arrives. To run multiple calls concurrently, the application needs an appropriate concurrency model; simply configuring HTTP/2 does not automatically turn sequential code into parallel execution.

Spring **retrieve()** maps 4xx/5xx to exceptions by default, unlike JDK `send`/`sendAsync` returning an `HttpResponse` containing the status. This is an API-layer difference and does not prove whether the exchange used HTTP/1.1 or HTTP/2.

### 7.2. WebClient Using the Reactor Netty Transport

In Spring WebFlux applications, you can choose the Reactor Netty connector, configure allowed protocols, and execute calls reactively. Illustrative example (imports from Spring WebFlux and Reactor Netty):

~~~java
reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create()
                .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
                .secure();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<String> order = webClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .bodyToMono(String.class);
~~~

**WebClient** is the reactive API, **ReactorClientHttpConnector** is the adapter, and **Reactor Netty** manages the transport. With HTTPS, negotiating `h2` also depends on TLS/ALPN configuration and the server side; measure or inspect the actual protocol in use. **Mono** does not mean the exchange ran when the variable was created: execution depends on subscription.

Pool settings, idle timeouts, connect/response timeouts, and lifecycle are configured on the transport or corresponding resource. Do not create a new Netty engine and connection pool per request. In reactive code, calling **block()** on an event loop can stall concurrency.

Across Spring/Reactor Netty versions, default connectors, backends, and configuration details can vary. Explicitly select the engine and verify the actual protocol via testing.

## 8. Pools and Connection Lifecycle in Integrated Systems

An HTTP client may manage pools by origin/authority, proxy, TLS, and other internal criteria. Some libraries allow HTTP/2 **connection coalescing** to share one connection across multiple origins when certificates, DNS/authority, and security policies allow; **do not assume** different hostnames always share a connection.

A resilient HTTP client design should answer:

| Decision | With HTTP/1.1 | With HTTP/2 |
| --- | --- | --- |
| Connection count | Must balance parallel connections and server load | Can carry multiple streams per connection, yet is not guaranteed to use only one connection |
| Parallelism | Typically scales with available connections | Scales with concurrent streams, peer limits, and resources |
| Idle time | Idle connections can be closed by server/LB | Idle HTTP/2 connections can also be closed |
| Reading response | Must finish/close body to reuse the resource | Must consume/close/cancel stream and respect flow control |
| Timeouts | Connect, queue/pool acquire, response/read, total deadline | Similar timeouts plus stream and flow-control monitoring |
| Client shutdown | Close or release pool/engine per lifecycle | Stop opening new streams, drain and close connections per implementation |

**Do not create a client per call:** Client/transport instances should be reused at the service or component scope with a clear lifecycle. Constantly creating new connections increases latency, TLS load, and socket count.

**Do not merely raise `maxConnections`:** When a backend is saturated, adding connections or streams can worsen overload. Enforce in-flight request limits, bounded queues, timeouts, and load shedding.

**Do not hold body streams open indefinitely:** Streaming reduces memory usage, yet requires backpressure handling and timely close/cancel; if the consumer stops reading, resources on both client and peer can remain tied up.

## 9. Handling HTTP/2 Stream and Connection Errors

HTTP/2 provides normal exchange termination and multi-level error signaling:

- **END_STREAM:** marks that the sender has finished its sending half of the stream; a full response may consist of earlier HEADERS/DATA frames.
- **RST_STREAM:** cancels or signals an error for a single stream. Other streams on the same connection can continue if the connection remains healthy.
- **GOAWAY:** the peer announces it will stop accepting new streams on the connection; existing streams follow draining/processing rules based on frame metadata including `last-stream-ID`. The client usually must route new requests to another connection.
- **TCP reset / TLS error / lost connection:** can break **all** in-flight streams on that connection, unlike resetting a single stream.
- **HTTP 429/503/504:** these are responses with status codes requiring application error policy; seeing these statuses does not mean the connection itself is broken.

In particular, when a connection breaks mid-flight, **you cannot deduce the request never reached the server**. The server may have executed the operation while the response failed to reach the client. For a `POST` creating an order or charging payment, automatic retries can create duplicate records without an idempotency key or equivalent safeguard.

Some streams after a `GOAWAY` signal can be safely retried according to protocol and client rules, yet for side-effecting operations you must verify whether the stream was processed, the operation's semantics, and duplicate protection. Do not configure blind retries on every timeout or `RST_STREAM` without classification.

## 10. Observing and Testing at the Right Layer

To prove an application is using multiplexing, **seeing faster responses alone is not enough**. Observe a combination of signals:

1. **On the client:** actual HTTP version, total latency, timeout errors, active/idle connections, requests waiting for connections or streams, TLS/ALPN errors; metric granularity depends on the library.
2. **On the server or test proxy:** connection ID, HTTP protocol, stream ID, request arrival and response completion timestamps.
3. **In application logic:** in-flight requests, execution/wait time, 429/503 rates, retry counts, deadlines, and cancellations.
4. **At the network boundary:** TCP resets, TLS handshakes, idle connection closures, and proxy/load-balancer effects.

Tests should use an HTTP test server that **actually speaks HTTP/2** and allows controlling delays/frames/connections, rather than mocking a function returning a response. Unit mocks help verify DTO and status mapping; they do not prove HTTP/2 negotiation or pooling.

| Test Scenario | Setup | What to Verify |
| --- | --- | --- |
| HTTP/1.1 reuse | Send sequential requests through the same client; server keeps connection alive | Exchanges can reuse the same connection without re-handshaking each time |
| Server closes idle connection | Server/LB closes connection after idle interval | Client discards broken connection, does not hang, retries per policy |
| HTTP/2 multiplexing | h2 server delays response A but returns B quickly | B can complete while A is still waiting; multiple streams run on one connection |
| HTTP/2 downgrade | Server only offers HTTP/1.1 via ALPN | Client reports actual protocol HTTP/1.1 rather than assuming h2 |
| Concurrent stream limit | h2 server lowers `SETTINGS_MAX_CONCURRENT_STREAMS` | Excess requests queue/throttle; deadlines and metrics remain clear |
| Stream reset | Server sends `RST_STREAM` for one exchange | Application classifies stream error; remaining streams can proceed |
| Connection reset | Break TCP/TLS while multiple streams are active | Multiple streams may fail; retry only when idempotency permits |
| Slow response body | Server sends body slowly or client consumes slowly | Flow control, response timeout, cancellation, and memory behave properly |
| Pool saturation | Generate load exceeding connection/stream limits | No unbounded queues; timeouts and backpressure are observable |

If traffic passes through an API gateway or proxy, protocol versions can **differ per hop**: client ↔ gateway might run HTTP/2 while gateway ↔ backend runs HTTP/1.1. State explicitly **which hop** you are measuring before concluding the server "supports h2."

### 10.1. Pre-Production Checklist

- Define requirements for throughput, p95/p99 latency, in-flight requests, and partner limits.
- Choose JDK HttpClient, Apache HttpClient, Reactor Netty, or another backend based on genuinely needed features.
- Explicitly configure connect timeout, response/read timeout, pool/stream acquire timeout (if supported), and overall operation deadline.
- Bound concurrency to match downstream capacity; measure HTTP/1.1 pool and HTTP/2 stream effects under realistic load.
- Separate network, stream, and HTTP response errors; apply bounded retries for safe or idempotent operations.
- Enforce TLS policy, validate certificates, verify ALPN when `h2` is needed, and monitor fallbacks.
- Manage client/pool lifecycles, consume or close response bodies, and drain during shutdown.

## 11. Self-Check Questions and Exercise

**Question 1.** Does an HTTP/1.1 persistent connection mean two responses run in parallel on the same connection?

**Answer:** No. Persistent connections reuse a connection over time. HTTP/1.1 pipelining exists, yet responses must return in order and many clients do not use it; typically clients use multiple connections to handle requests in parallel.

**Question 2.** Why does HTTP/2 still suffer head-of-line blocking on TCP packet loss?

**Answer:** Streams are logically separate inside HTTP/2, yet all frames travel inside one ordered TCP byte stream. A lost segment can stall subsequent segments from being delivered up to the HTTP/2 layer until retransmission completes.

**Question 3.** The application configures `HTTP_2` in JDK HttpClient, yet logs show `HTTP_1_1`. Is this a programming bug?

**Answer:** Not necessarily. `HTTP_2` is a preference; ALPN, server/proxy capabilities, and negotiation determine the actual version. Inspect `response.version()`, TLS/ALPN, and the proxy path.

**Question 4.** Does an HTTP/2 stream receiving `RST_STREAM` necessarily close the TCP connection?

**Answer:** No. A stream reset can affect only that stream; other streams are impacted together only if the error occurs at the connection/TCP level.

**Hands-on exercise:** Build an HTTPS test server supporting both HTTP/1.1 and HTTP/2, with endpoint A returning a response after 1 second and endpoint B returning after 50 ms. Using a single reusable JDK HttpClient, call A and B concurrently with `sendAsync()`, and log `response.version()`, completion timestamps, and server-side connection/stream IDs. Re-run against a server supporting only HTTP/1.1 with a pool capped at one connection. Then have the server proactively close idle connections, send another request, and classify the results. In your report, clearly separate observed measurements from expectations about the protocol.

> **Key takeaway:** HTTP/1.1 keep-alive enables **connection reuse**; HTTP/2 multiplexing enables **overlapping streams** on a connection. Both still require resource bounds, timeouts, error handling, and real-transport measurement to operate reliably.
