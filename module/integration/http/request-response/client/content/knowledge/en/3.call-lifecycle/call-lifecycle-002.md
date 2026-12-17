# Connection Reuse and Distinguishing a Request from a Connection

In service-integration applications, "calling an API once" does not mean the HTTP client must open a new network connection. **A request is a single HTTP exchange expressing intent to perform an operation; a connection is a transport channel that can serve multiple requests.** Distinguishing these two lifecycles properly helps configure JDK `HttpClient`, Spring `RestClient`/`WebClient`, timeouts, retries, and connection limits sensibly.

This article belongs to the **Call Lifecycle** chapter and focuses on designing reliable HTTP clients when integrating disparate systems. The examples use `.example` domain names for illustration and are not real reachable addresses.

## 1. How Is a Request Different from a Connection?

An **HTTP request** consists of a method, URI, headers, and body (if any). The server returns a response with status, headers, and body. A request is considered complete when the client receives/processes the result or terminates due to error, cancellation, or timeout.

A **connection** is a transport-layer communication channel that the client uses to transmit requests and receive responses. For typical HTTP/1.1 and HTTP/2, a connection is built on TCP, usually with TLS for HTTPS. HTTP/3 uses QUIC over UDP, so not every HTTP connection can be equated with a TCP socket.

| Criterion | HTTP Request | Connection |
| --- | --- | --- |
| Represents | One HTTP operation and its associated response | A data transmission channel between parties |
| Lifecycle | Created → sent → response received/read → completed | Established → active/idle → reused → closed |
| Resources | Headers, body, processing memory, deadline | Socket/QUIC state, TLS, buffers, file descriptor, pool slot |
| Volume | Possibly thousands of requests/minute | May need only a handful of connections if reused or multiplexed |
| On error | Retry can create a new attempt | Failed channel can be discarded; new attempt uses another channel |
| Analysis | Method, URI, status, latency, request ID | Active/idle connections, pool wait time, handshakes |

There is one more conceptual layer: a **logical call** is the business intent, such as checking inventory for a SKU. Each actual HTTP transmission is an **attempt**. When the client retries, one logical call can produce multiple attempts; each attempt may use an existing connection or a new one. Automatic redirects can also trigger requests to different URIs.

Example: the inventory service receives a GET; the client times out after sending the data and retries. The developer sees a single Java method call, yet the server may have received **two requests**. A timeout error does not prove the first attempt was not processed.

## 2. One Connection Serving Multiple Requests

### HTTP/1.1: Persistent Connections (Keep-Alive)

HTTP/1.1 supports persistent connections by default. The client sends a request, finishes reading the response, and can then send another request over the same connection as long as both sides still allow reuse.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server
    Note over C,S: One TCP/TLS connection
    C->>S: GET /products/A
    S-->>C: 200 + body
    Note over C,S: Connection remains open and idle
    C->>S: GET /products/B
    S-->>C: 200 + body
    Note over C,S: Reused or closed per policy
```

Most mainstream HTTP clients do not rely on HTTP/1.1 pipelining. In normal capacity planning, an HTTP/1.1 connection handles one in-flight request awaiting a response at a time; concurrent requests typically require multiple connections.

Do not manually add `Connection: keep-alive` to every request: HTTP/1.1 already allows persistence by default. `Connection` is a hop-by-hop header and is not applied that way in HTTP/2 or HTTP/3. The server, proxy, or client retains the right to close a connection proactively when idle, expired, or errored, so **keep-alive is not a promise to keep a socket open forever**.

To enable reuse, the client must consume or release the response body properly. If the response is not fully read and closed, the connection may remain busy or be forcibly closed. When a response is delimited by closing the connection itself, the socket is likewise unavailable for the next request. By contrast, `Transfer-Encoding: chunked` in HTTP/1.1 is simply a body framing method and does not imply the connection must close.

### HTTP/2: Multiplexing with Streams

HTTP/2 splits requests and responses into independent **streams**, allowing multiple concurrent streams over a single connection. Frames from different streams can be interleaved, so the second response does not necessarily have to wait for the first response to finish.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    Note over C,S: One connection, multiple streams
    par Stream 1
        C->>S: GET /products/A
        S-->>C: Response A
    and Stream 3
        C->>S: GET /products/B
        S-->>C: Response B
    and Stream 5
        C->>S: GET /products/C
        S-->>C: Response C
    end
```

Multiplexing does not mean unlimited requests: the number of concurrent streams is subject to limits negotiated with the peer, flow control, bandwidth, server resources, and client policies. HTTP/2 over TCP is still affected by TCP-layer packet loss. HTTP/3 also multiplexes but uses QUIC; configuration details depend on the client and library version.

Therefore:

- Creating a **new `HttpRequest`** does not mean creating a new socket.
- Reusing one **`HttpClient`** does not guarantee only a single socket is used; the client may manage an entire pool.
- An HTTP/2 connection can carry **multiple active requests**.
- A retry may be sent over a new connection even when the application's logical call has not changed.

## 3. Connection Lifecycle and the Connection Pool

```mermaid
flowchart TD
    A[Application creates HTTP request] --> B[Determine URI, route, proxy, TLS]
    B --> C{Suitable connection available?}
    C -->|Yes| D[Select connection or stream]
    C -->|No| E{Allowed to create more?}
    E -->|Yes| F[DNS, TCP or QUIC, TLS if needed]
    F --> D
    E -->|No| G[Wait in pool or timeout]
    G --> D
    D --> H[Send request and read response]
    H --> I{Can body and channel be reused?}
    I -->|Yes| J[Keep in pool for next use]
    I -->|No| K[Release and close/discard]
```

This is a conceptual model: with HTTP/2, the client can open a new stream on an active connection instead of exclusively leasing a socket for one request.

An actual call may go through these steps:

1. **Select target:** scheme, host, port, proxy, and TLS security determine the matching route. You cannot assume different origins share a connection, even if they share the same IP.
2. **Find a usable connection:** if the pool has a matching channel, the client reuses it; otherwise, it opens a new one or queues within configured limits.
3. **Establish if needed:** DNS lookup, TCP handshake, TLS handshake, and protocol negotiation (e.g., ALPN for HTTP/2 over HTTPS). Reuse avoids most of this setup cost.
4. **Transmit request/response:** send headers/body, read status/headers/body; monitor timeouts, cancellation, and network errors.
5. **Complete:** the body is consumed/closed; the connection is retained while healthy, or evicted from the pool on error, server close, idle timeout, or max age.

An idle connection can be closed by a proxy, NAT, or load balancer before the client notices. On reuse, the client may encounter EOF/connection reset and must handle the error appropriately, retrying only when the operation is safe.

### Pool Size Does Not Equal Request Count

Connection pooling has two benefits: reducing socket/handshake overhead and bounding the number of open network channels. Too small a pool queues requests; too large a pool consumes file descriptors, memory, and ephemeral source ports, and can overload the upstream.

Suppose a dependency receives `300 requests/second`, and each active request takes `200 ms` on average. By Little's Law:

\[
L = \lambda W = 300 \times 0{,}2 = 60
\]

On average, about **60 concurrent requests are in flight**. With HTTP/1.1, roughly the same order of magnitude of connections is typically needed to serve those in-flight requests. With HTTP/2, fewer connections may be needed thanks to multiplexing, depending on max concurrent streams, bandwidth, and policy. **60 is not a recommended pool configuration**: you must account for peak load, p95/p99, backlog, and dependency limits.


## 4. JDK `HttpClient`: One Client for Many Requests

JDK `java.net.http.HttpClient` (Java 11+) is designed to be shared across many calls. Creating a new instance per request generally reduces connection reuse and increases resource overhead. Conversely, creating a **new `HttpRequest`** on the same client is normal.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogGateway {
    // Shared client across many requests and threads.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .version(HttpClient.Version.HTTP_2)
            .build();

    public String findProduct(String productId)
            throws IOException, InterruptedException {
        // Example assumes productId is already a valid path segment.
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://catalog.example/products/" + productId))
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException("Catalog returned " + response.statusCode());
        }

        // Print the actual protocol; this could be HTTP_1_1.
        System.out.println(response.version());
        return response.body();
    }
}
```

Two calls `findProduct("A")` and `findProduct("B")` create two separate requests while sharing **one client managing connections**. The result may reuse one connection or pick two different connections, depending on the protocol, pool, route, network state, and server response.

Points to remember:

- `.version(HttpClient.Version.HTTP_2)` sets the **preferred protocol**; it does not guarantee HTTP/2 is negotiated. Check `HttpResponse.version()` if you need the actual protocol used.
- `connectTimeout` applies when the client needs to **establish a new connection**; it does not run again for every request on a reused connection.
- `HttpRequest.timeout` bounds the time waiting for a response per the JDK contract; you still need a business deadline and a dedicated policy for long-running body/stream processing.
- `BodyHandlers.ofString()` collects the body into a string; it should not be used for unbounded payloads. With streaming, read/close the stream properly to avoid holding onto resources.
- When a request receives `InterruptedException`, the calling layer must propagate or preserve the interruption properly; never swallow the interrupt signal.
- Do not create a new client per user token just to attach a header. Most bearer tokens should be placed **on the request** rather than stored in shared mutable headers.

### When the Response Body Is a Stream

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = response.body()) {
    byte[] prefix = body.readNBytes(256);
    // Continue reading/decoding content while the stream is open.
}
```

Closing the stream releases resources. However, if unread data remains in the body, the client **cannot necessarily** return the connection to the pool. When you need to discard the entire body in a controlled way, consider `BodyHandlers.discarding()`. Always set content size limits and corresponding timeouts.

### Asynchronous Calls Still Reuse Connections

```java
var futureA = client.sendAsync(requestA,
        HttpResponse.BodyHandlers.ofString());
var futureB = client.sendAsync(requestB,
        HttpResponse.BodyHandlers.ofString());

var combined = futureA.thenCombine(futureB,
        (a, b) -> a.body() + "\n" + b.body());
```

`requestA` and `requestB` are two pre-built `HttpRequest` instances. They can execute concurrently: HTTP/1.1 usually requires multiple connections if the calls are in-flight together, whereas HTTP/2 can use multiple streams over one connection. Using `CompletableFuture` does not make requests "free"; you still need concurrency limits, backlog limits, and deadlines.

## 5. Spring `RestClient`: Reuse at the Request Factory Layer

`RestClient` is a synchronous HTTP client, while actual connection pooling and timeouts are governed by the **request factory/transport**. When you need transport control, configure the factory once and share the `RestClient` rather than creating a new client per call.

Example with Spring Framework 6.1+ and JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient sharedClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(sharedClient);
factory.setReadTimeout(Duration.ofSeconds(4));

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.example")
        .requestFactory(factory)
        .build();

String product = restClient.get()
        .uri("/products/{id}", "A-123")
        .retrieve()
        .body(String.class);
```

Create `sharedClient` and `restClient` in Spring configuration and reuse them across services. Each call to `restClient.get()...` creates a new request; it does not create a new pool by default.

If using Apache HttpComponents instead of the JDK transport, configure pooling via Apache's manager—for example, total and per-route limits. Do not assume `PoolingHttpClientConnectionManager` options automatically apply to `JdkClientHttpRequestFactory`. Similarly, when handling error statuses, distinguish mapping `4xx/5xx` from closing and releasing the response.

## 6. Spring `WebClient`: Pool, Pending Acquire, and Connector

`WebClient` provides a reactive API. When using Reactor Netty as the HTTP connector, `ConnectionProvider` coordinates connections. The following example illustrates explicit limits; do not treat these numbers as default production settings.

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog-pool")
        .maxConnections(80)
        .pendingAcquireMaxCount(160)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(4));

WebClient webClient = WebClient.builder()
        .baseUrl("https://catalog.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();

// Mono describes the call; actual subscription triggers the request.
var result = webClient.get()
        .uri("/products/{id}", "A-123")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5));
```

Explanation of the limits:

- `maxConnections` limits the number of connections in the pool. With HTTP/2, one connection can carry multiple streams; therefore, a connection limit **does not equal** the limit on running requests.
- `pendingAcquireMaxCount` and `pendingAcquireTimeout` control the queue waiting to acquire a connection/slot according to transport behavior. Exceeding these limits can cause errors even when the upstream is healthy.
- `maxIdleTime` sets the eligibility condition to evict connections idle for too long; actual eviction timing depends on the provider's mechanism.
- `responseTimeout` bounds waiting for data/response at the Reactor Netty layer; `Mono.timeout` enforces a time limit at the reactive layer. These are not necessarily the same type of timeout.
- A manually created `ConnectionProvider` must have its lifecycle managed and be disposed when the application shuts down. In Spring applications, prefer registering and sharing it via appropriate configuration; do not create a new provider per request.
- Do not call `block()` on a WebFlux event-loop thread. Blocking processing does not improve reuse and can tie up threads needed for I/O.

Configuring `WebClient` does not automatically guarantee HTTP/2; the actual protocol depends on the transport, server, and configuration. Always verify when measuring concurrency or planning capacity.

## 7. Connect Timeout Is Not Request Timeout

Time limits apply to **different steps** in the call lifecycle:

| Limit | Affected Stage | Example |
| --- | --- | --- |
| Connect timeout | Creating a new connection to the target | TCP cannot connect |
| Pool acquisition timeout | Waiting for the pool to provide a connection/slot | Pool is busy, request must queue |
| Read/response timeout | Waiting for the server to send data or a response as defined by the transport | Server stops responding |
| Request timeout/deadline | Allowed duration of the call at the API/business layer | All steps combined exceed SLA |
| Idle timeout/max lifetime | When a connection is idle or lives too long | Pool evicts old channel to open a new one |

A request that reuses a connection can skip the connect step completely, so **connect timeout provides no protection** if the server receives the request and then stalls. Conversely, a request can time out while waiting in the pool, before any data is sent.

Suppose an API's total SLA is `800 ms`. Waiting in the pool for `300 ms`, creating a connection for `200 ms`, and receiving a response in `500 ms` exceeds the budget, even though no individual step hit its timeout. Compute an overall deadline, propagate remaining time to relevant steps, and leave margin for the final response.

The names `readTimeout`, `responseTimeout`, and `request.timeout` have different exact meanings across libraries. Always check the API documentation of the transport in use; do not assume settings can be copied mechanically between JDK, Apache HttpClient, and Reactor Netty.

### Retrying After a Connection Error

A retry creates a **new HTTP attempt**. That attempt may reuse a different connection from the pool or create a new one; you should not require the client to bind the retry to the previous socket.

- For safe/idempotent `GET` requests, consider bounded retries with backoff + jitter on transient errors.
- For a `POST` that creates an order or payment, a timeout after sending can leave an unknown state. Use a **server-supported** idempotency key, or query business status before resending.
- Do not retry endlessly when the pool is exhausted, as doing so can grow the backlog and increase pressure on the dependency.


## 8. Pooling Is Affected by DNS, Proxies, TLS, and Security

Pooling is not just "keeping a socket open." When deciding whether a channel is suitable for the next request, the client must consider destination, network mechanisms, and security state:

1. **Origin and route:** scheme, host, port, and proxy usually govern connection grouping. HTTP/2 connection coalescing across origins (when supported) has strict certificate and authority rules; do not assume two hostnames pointing to the same IP share a connection.
2. **Proxy and TLS:** HTTPS over a proxy may use a `CONNECT` tunnel. A TLS connection is bound to negotiated security parameters; changing proxy, certificate, or client certificate requirements can affect reusability.
3. **Authorization and cookies:** the same connection may carry requests for different users. Tokens/cookies must be attached to the **request**, not stored in global mutable variables that another request can overwrite. Never write credentials to network logs.
4. **DNS changes:** an already open connection continues talking to its current endpoint even when DNS records change. The pool may keep channels to old nodes until closed or evicted. During rollouts or load-balancing shifts, understand connection lifetime and transport DNS policies.
5. **Load balancers, NAT, and firewalls:** can close idle connections sooner than the client expects. The client must tolerate reset/EOF and reconnect; you cannot rely on keep-alive to prevent all disruptions.
6. **Protocol framing:** in HTTP/1.1, `Content-Length` or chunked framing indicates where the body ends without requiring the socket to close. HTTP/2 uses its own frames, not `Transfer-Encoding: chunked`.

In multi-tenant systems, sharing a single transport also requires separating **shareable connection configuration** (host, proxy, TLS identity) from **per-request data** (tokens, correlation IDs, idempotency keys). Reuse must never come at the expense of credential leakage.

## 9. Measuring Right: Request, Attempt, Connection, and Stream

A dashboard showing only "20 active connections" is not enough to conclude 20 requests are active. Over HTTP/2, 20 connections may carry many concurrent streams. Conversely, hundreds of idle connections can exist while request traffic is near zero.

| Metric | Unit or Scope | Helps Detect |
| --- | --- | --- |
| Request throughput | Logical calls/second or HTTP attempts/second (must specify) | Business traffic, retry storms |
| HTTP latency p50/p95/p99 | Per attempt or logical call | Dependency latency, deadline breaches |
| Active/idle connections | Current connections | Pool saturation, reuse, or excess idle connections |
| Pending acquire count/time | Requests waiting for pool and wait duration | Pool too small or body holding channel too long |
| New connection/handshake rate | New connections/second | Churn from creating clients per call or server closing idle connections |
| HTTP/2 active streams | Concurrent streams if exposed by transport | Multiplexing limits and actual load |
| Connection reset, EOF, timeout | Network events | Stale channels, proxy/NAT drops, or abnormal upstream |
| Retry count | Attempts per logical call | Repeated errors, overly aggressive retry policy |

Correlate requests across hops with trace/correlation IDs; record metrics with **templated** URIs (e.g., `/products/{id}`) to avoid high cardinality. Tools such as OpenTelemetry, Micrometer, Reactor Netty metrics, or transport monitoring systems can provide these signals, though metric names and detail levels depend on version/configuration.

**Investigation example:** An API suddenly times out, yet the server responds quickly whenever it actually receives a request. If `pending acquire time` spikes at the same time, inspect pool limits, unreleased response bodies, or sudden traffic spikes. If the handshake rate spikes and connections are rarely idle, check for per-call client instantiation, mismatched idle timeouts, or a proxy frequently closing channels.

## 10. Common Misconceptions and Consequences

| Misconception | Reality and Correction |
| --- | --- |
| "Every GET creates its own TCP socket" | HTTP/1.1 can reuse connections over time; HTTP/2 can multiplex concurrently |
| "A singleton HttpClient means only one connection" | The client usually manages multiple connections/routes as needed |
| "Reuse means no timeout is needed" | Reused connections can be reset or the server can become unresponsive |
| "Increasing maxConnections always improves performance" | It can overload upstream and increase source ports/memory/file descriptors |
| "Reading the status means the connection is back in the pool" | Streaming bodies may still hold the channel; consume/close properly |
| "HTTP/2 over one connection never waits" | Stream limits, flow control, bandwidth, and queues still exist |
| "Timeout means the server processed nothing" | The request may have been processed and only the response was lost |
| "WebClient fires the request as soon as Mono is defined" | HTTP Mono is usually lazy; subscription triggers it, and retry/resubscribe can create new attempts |

## 11. Verifying Reuse in a Test Environment

Create a test HTTP server that can observe the client's remote address/port and actual negotiated protocol. Note: proxies and HTTP/2 can make measurements differ from naive intuition, so treat socket IDs as just **one signal**, combined with transport metrics.

**Scenario A — two sequential requests.** Create **one** JDK `HttpClient`, send two GETs to the same origin, and read the full bodies. Observe response times, handshake counts, negotiated version, and connections recorded by the server. Expect reuse opportunities when the server keeps the connection open, but the test **must not strictly assert a single socket**, because the server is allowed to close it.

**Scenario B — 100 concurrent requests.** Use `sendAsync` with a concurrency limit, then compare HTTP/1.1 and HTTP/2 if the test server properly supports both protocols. Measure active connections, p95 latency, and streams. Verify `response.version()` before assuming HTTP/2; configuring "prefer HTTP/2" is not enough.

**Scenario C — streaming response and pool exhaustion.** Have the server return a large or slow body. One variant intentionally keeps the body stream unclosed; the other reads/closes it properly. Compare pending acquire, active connections, and timeouts. Clean up resources after the test; never run intentional leak scenarios in production.

**Scenario D — server/proxy closes idle connection.** Have the server proactively close connections after an idle interval. Send the next request, verify the client handles EOF/reset/reconnect, and apply retries only to eligible operations.

**Scenario E — load exceeding pool capacity.** Configure a small pool, issue many slow requests, and see which requests wait for slots and which time out. Verify the system bounds its pending queue and does not open unbounded connections.

MockWebServer or WireMock can be used to simulate slow/error responses; for HTTP/2, ensure the test server and TLS/ALPN (or h2c if supported by the library) are configured appropriately. Prefer verifying **observable behavior**: attempt counts, resource release, timeouts, and retries, rather than asserting a rigid socket ordering.

### Case Study Exercise

An application handles `500 requests/second` to a payment API. Response p95 is `400 ms`, the client uses HTTP/1.1, and an interceptor was just added that creates a new client on every call. After deployment, TCP connections and TLS handshakes spike; users occasionally hit timeouts.

Answer:

1. Why can an interceptor creating a client per call cause reuse to drop even though the method and endpoint did not change?
2. From throughput and latency, can you deduce the exact pool size needed? Why does p95 not replace average latency in Little's Law?
3. Why can't you retry every payment POST when a timeout occurs?
4. Which metric distinguishes a timeout caused by **waiting for a connection** from a timeout caused by a **slow server response**?

Hint: share the client/transport at the configuration layer, and measure active/idle/pending pool metrics, new connections, and latency. Use average duration to estimate average concurrency, then run load tests with bursts to choose limits. POST needs a server-supported idempotency key or transaction lookup mechanism. Compare pending acquire time with response time and the different timeout types.

## 12. Checklist for Designing a Reliable HTTP Client

- **Reuse the client, request factory, and pool** at an application-appropriate scope; create a separate request for each operation.
- Distinguish **logical call, HTTP attempt, connection, and HTTP/2 stream** when sizing load and designing retries.
- Confirm the actual protocol in use; understand the difference between persistent HTTP/1.1 and multiplexed HTTP/2.
- Configure **connect, pool acquire, read/response, and total deadline** appropriate to the specific transport.
- Read or release the response body; for streaming, manage the closing point explicitly.
- Bound **pool size, concurrency, pending queue, and payload size**, and monitor the corresponding metrics.
- Handle closed or reset connections properly; never treat a timeout as proof that no side effects occurred.
- Attach tokens per request and manage DNS, proxies, TLS, and connection lifetime across deployment changes.

### References

- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — shared client, `send`, `sendAsync`, and protocol versions.
- [JDK HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — strategies for receiving/releasing bodies.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` and request factories.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client.
- [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool and timeouts.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) and [RFC 9113 – HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — connection reuse and HTTP/2 streams.
