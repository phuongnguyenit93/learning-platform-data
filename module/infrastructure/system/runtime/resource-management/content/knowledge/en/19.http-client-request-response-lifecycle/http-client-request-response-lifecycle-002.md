# Managing Connection Reuse and the Cost of Repeated Client Creation

## 1. Why Should You Not Create an HTTP Client per Request?

An HTTP client is a component that manages many shared states and resources across requests: TLS configuration, proxy settings, cookie/auth policies, executors, connection managers, buffers, and I/O processing mechanisms. Depending on the library, a client may initialize or hold selectors, threads, connection pools, caches, and TLS state. Creating a new client for each request increases allocation overhead and prevents requests from leveraging already-established connections.

A new HTTP connection may require:

- DNS resolution or cached address lookup.
- Establishing a TCP handshake.
- TLS negotiation and certificate verification if using HTTPS.
- HTTP version/ALPN negotiation.
- Initializing connection state and buffers.

If every request creates a new client, the application may continuously open new connections instead of reusing healthy ones. This increases latency, TLS CPU usage, socket/file descriptor counts, ephemeral port usage, pressure on downstream servers, and the amount of runtime state that must be managed.

Typically, create the client at the lifecycle of the application or an integration/service with stable configuration, and then reuse it across many requests. Create a separate `HttpRequest` per operation; reuse the client to share configuration and connection management.

## 2. Distinguishing Client, Request, Response, and Connection

These concepts have distinct lifecycles:

| Component | Role | Typical Lifecycle |
|---|---|---|
| HTTP client | Configures and coordinates sending requests, manages transport/resources per implementation | Long-lived, shared across many requests |
| HTTP request | Method, URI, headers, body publisher, and timeout for a single call | Created per operation; immutable after build in JDK `HttpClient` |
| HTTP response | Status, headers, and body of a single call | Per request; body must be consumed/closed properly |
| TCP/TLS connection | Transport channel between client and server/proxy | May be reused across multiple requests if protocol and state allow |
| Connection pool | Manages idle/active connections and reuse policies | Typically owned by the client or connection manager |
| Executor | Runs certain asynchronous tasks/callbacks | Follows client or application ownership |

Creating a new request does not mean creating a new client. One client can send many requests concurrently and sequentially. Requests/responses are short-lived, whereas clients and connection pools usually persist throughout the service lifecycle.

## 3. How Does Connection Reuse Reduce Cost?

### 3.1. HTTP/1.1 Persistent Connections

HTTP/1.1 supports persistent connections by default. After a response completes, the connection can be retained to send the next request rather than closing the TCP socket immediately. A `Connection: close` header, server timeout, network error, or unsafe connection state can cause the connection to be closed.

When reusing a connection, the next request avoids a TCP handshake and, for HTTPS, a full TLS handshake. TLS session resumption can lower the cost of new connections, yet still incurs transport setup overhead and does not replace connection reuse.

An HTTP/1.1 connection typically serves one request/response exchange at a time under standard client models. A pool can maintain multiple connections to the same host to support concurrency. Connection limits per route/host depend on the library and configuration.

### 3.2. HTTP/2 Multiplexing

HTTP/2 allows multiple concurrent request/response streams over a single TCP connection. This enables one client to handle many requests to the same origin without necessarily opening a socket for each request.

However, multiplexing does not make concurrency infinite. The peer can cap concurrent streams; flow control, bandwidth, CPU, server capacity, and connection-level congestion remain limits. If a connection fails, multiple streams on that connection can be affected simultaneously.

### 3.3. Connection Reuse Is Not Strictly Guaranteed

A client can only reuse a connection when the connection remains valid and the protocol allows it. Reasons a connection cannot be reused include:

- The server or proxy closed the idle connection.
- The response body has not been fully read or closed.
- The HTTP/1.1 server/proxy sent `Connection: close`; the TCP peer sent FIN/RST; or the HTTP/2 peer sent GOAWAY per the protocol.
- The connection encountered an I/O, TLS, or timeout error.
- Pool policy evicted the connection for exceeding its max age or idle timeout.
- The request requires a different transport/security configuration from the existing connection.

Applications should let the HTTP client library manage connection health and reuse. Do not store raw sockets or attempt to reuse half-closed connections at the application layer.

## 4. Shared Client Model Tied to Service Lifecycle

For a service calling the same group of downstreams with stable configuration, the client can be created once and injected into the components that use it.

```mermaid
flowchart TD
    A[Application startup] --> B[Build shared HTTP client]
    B --> C[Service A]
    B --> D[Service B]
    B --> E[Background worker]
    C --> F[Request 1]
    C --> G[Request 2]
    D --> H[Request 3]
    E --> I[Request 4]
    F --> J[Shared connection management]
    G --> J
    H --> J
    I --> J
    J --> K[Downstream endpoints]
    K --> L[Application shutdown]
```

The client is created once configuration is ready and shared within the scope of the service. At shutdown, the application stops accepting new work, waits for/cancels in-flight requests per deadline, and then closes the client/executors according to the library's API and ownership.

You do not need a single global client for every traffic type. Separate clients may be needed for genuinely different configurations—such as different proxies, different `SSLContext`/client certificates, different cookie policies, or different trust boundaries. The number of clients must be bounded and have a clear lifecycle.

## 5. Example of Reusing `java.net.http.HttpClient`

The JDK provides `java.net.http.HttpClient` starting in Java 11. The client is built from `HttpClient.Builder`, is immutable after building, and can send multiple requests.

```java
final class PartnerApiClient {
    private final HttpClient httpClient;

    PartnerApiClient() {
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_2)
                .build();
    }

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        return httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
}
```

In this example, `PartnerApiClient` holds a single `HttpClient` for reuse. Each call to `get()` creates a new `HttpRequest` because URI, headers, and timeouts can vary. `BodyHandlers.ofString()` consumes the body into a `String`, making it suitable for small, size-bounded responses; do not use it for uncontrolled large bodies because the entire content is kept on the heap.

`HttpClient` can send requests concurrently. There is no need to synchronize the entire call merely because multiple threads share the client. However, builder objects and business state managed by the application must still follow their own thread-safety rules.

### 5.1. Using a Streaming Response Body

For large bodies or when streaming is needed, `BodyHandlers.ofInputStream()` returns an `InputStream`. The application must close the stream after use:

```java
long download(URI uri, Path target) throws IOException, InterruptedException {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

    HttpResponse<InputStream> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream());

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        try (InputStream ignored = response.body()) {
            // Close the body even when the status is unsuccessful.
        }
        throw new IOException("Unexpected HTTP status: " + response.statusCode());
    }

    try (InputStream body = response.body();
         OutputStream output = Files.newOutputStream(target)) {
        return body.transferTo(output);
    }
}
```

Closing the response body is part of the request lifecycle. Failing to read/close the body can prevent the client from releasing the stream or connection in time; this reduces reuse potential, holds sockets/buffers, and puts pressure on the pool. Once the body is fully read, the client has the opportunity to reuse the connection if the protocol and peer state permit.

The example uses `transferTo()` to stream to a file, avoiding holding the entire body on the heap. Production code should still enforce byte limits, validate content type/status, write to a temporary file before publishing safely, and handle file deletion if the download fails.

## 6. The Cost of Repeated Client Creation

Creating a client per request can cause multiple forms of churn:

### 6.1. Lost Connection Reuse Opportunities

A new client generally cannot use the connection pool/state of an old client. Requests must establish new connections more frequently, resulting in extra DNS/TCP/TLS work, higher latency, and increased CPU usage.

### 6.2. Increased Sockets and File Descriptors

While old connections have not yet fully closed, new connections are continuously created. Socket and FD counts can climb, `TIME_WAIT` may appear more frequently under certain connection-closing patterns, and ephemeral ports can come under pressure when connection creation rates are high.

Not every new client immediately creates sockets; many implementations initialize transport lazily. Even so, creating clients repeatedly increases object churn and prevents requests from reliably sharing connection state when needed.

### 6.3. Increased Thread, Selector, and Executor Churn

Some client libraries manage their own dispatchers, selectors, or executors. Creating many clients can spawn additional threads or I/O management structures. If they are not closed or allowed to terminate cleanly, threads/resources can outlive the request.

### 6.4. Increased Memory and GC Pressure

Clients can retain TLS configurations, caches, pool metadata, buffers, task queues, and connection management objects. Creating a new one per request raises allocation rates and creates many short-lived objects; if the client/pool remains referenced, its state can retain memory longer than expected.

### 6.5. Increased Load on Downstreams

Repeated TCP/TLS handshakes, authentication, connection setups, and warm-ups consume resources on both client and server sides. As traffic grows, downstreams can receive bursts of new connections, straining accept queues, TLS CPU, and connection limits.

## 7. Choosing the Scope of Client Reuse

You should not create a client per request. Nor must you force every traffic type in the entire system onto a single client if security or routing configurations differ.

| Scope | When Appropriate | Notes |
|---|---|---|
| Application/service singleton | Multiple requests share endpoint/configuration/security policy | Usually the default choice |
| Client per downstream/integration | Each dependency has different timeout, proxy, TLS, or auth | Keep the number of clients finite |
| Client per tenant | Only when a tenant truly needs isolated trust/auth/egress | Avoid creating unbounded clients across all tenants |
| Client per request | Almost never appropriate for normal requests | Loses reuse and increases churn |
| Client per batch/job | Can be suitable if the job has specific config and a clear lifecycle | Do not create one client per file/task inside the batch |

If there are many dynamic configurations, use a bounded registry/cache with clear eviction. Do not maintain an unbounded map keyed by arbitrary URLs, user IDs, or tenant IDs; that registry can become a source of client, pool, and thread leaks.

## 8. Response Bodies Must Be Consumed or Closed

Reusing the client is not enough if response bodies are abandoned. A body can hold sockets/streams, buffers, and protocol state.

With JDK `HttpClient`:

- `BodyHandlers.ofString()` and `ofByteArray()` consume the body into memory; use them only when response size is reasonably bounded.
- `BodyHandlers.ofInputStream()` returns a stream; the caller must close the stream.
- Custom body subscribers/handlers must properly implement the subscription protocol and clean up on cancellation/error.

With other libraries:

- OkHttp: close `Response`/`ResponseBody`, typically via `try-with-resources` on `Response`.
- Apache HttpClient classic: close `CloseableHttpResponse` or use a response handler that consumes the body within a managed scope.
- Reactive clients: consume, release, or cancel the body according to the publisher/client contract.

Do not only close send-side request streams; handle response bodies for every status code, including 4xx/5xx. If code only reads the body on the success path and skips error bodies, connections may fail to be released as expected.

Streaming request bodies also require clear ownership. With `BodyPublishers.ofInputStream()`, the supplier must create a fresh `InputStream` on each invocation; do not share an already-consumed stream across requests. JDK `HttpClient` manages reading and closing the supplied stream according to the publisher contract. With a custom `BodyPublisher` reading from a file/socket, the publisher or designated owner component must close the source on all completion, error, and cancellation paths. For retries, recreate the body only if the data source is repeatable and the operation is safe to resend.

## 9. Keep-Alive, Pools, and Connection Lifetimes

Connection pools typically have these concepts:

- **Active/in-use:** Connections currently serving a request/response.
- **Idle/available:** Connections that finished an exchange and can be reused.
- **Pending/acquire wait:** Requests waiting for an available connection or capacity.
- **Evicted/closed:** Connections removed due to idle timeout, max lifetime, error, or shutdown.

Key policies include:

- Maximum total connections or per route/host.
- Maximum idle connections.
- Idle timeout/keep-alive duration.
- Maximum connection lifetime, if supported by the library.
- Validating stale connections before reuse when needed.
- Connection acquisition timeout.

Not every HTTP client exposes all of these settings. JDK `HttpClient` provides connection management abstractions but lacks portable public APIs to configure every pool limit the way dedicated libraries do. If fine-grained per-route settings, idle eviction, or pool metrics are needed, choose a library that supports them and manage the connection manager according to its lifecycle.

A server can close an idle connection at any time per its policy. The client must handle errors when a connection is stale or unexpectedly closed by the peer. Do not automatically retry every request after a connection error: retrying an idempotent GET differs from retrying a POST that may have already caused side effects on the server.

## 10. HTTP/2 Does Not Eliminate Connection and Load Limits

HTTP/2 multiplexes multiple streams over the same connection, reducing the need to open many sockets to the same origin. However, the peer can limit concurrent streams, flow control bounds in-flight data, and connection-level failures can impact many requests at once.

When using HTTP/2:

- Check the actual negotiated version; configuring a preference does not guarantee peer support.
- Limit in-flight requests according to downstream capacity.
- Monitor stream resets, GOAWAYs, connection errors, and request latency.
- Do not assume a single connection can serve an unlimited number of requests.
- Set deadlines and cancellation for individual requests/streams.

HTTP/2 also does not turn creating a new client per request into a good design. Client reuse remains essential for sharing configuration and transport state.

## 11. Timeouts and Deadlines at the Right Layer

An HTTP operation has multiple waiting stages:

| Timeout | Scope |
|---|---|
| DNS resolution | Name resolution; timeout/cache behavior depends on resolver/runtime |
| Connect timeout | Establishing the TCP connection |
| TLS handshake timeout | TLS negotiation; configuration depends on the client |
| Connection pool acquisition timeout | Waiting to acquire a connection from the pool if the library exposes a pool API |
| Request/response timeout | Time spent waiting for a response per client semantics |
| Read/body timeout | Time spent reading the body or between reads, depending on the API |
| Overall deadline | Total budget from receiving the request until completion |

JDK `HttpClient.Builder.connectTimeout()` sets the wait time for a new connection; `HttpRequest.Builder.timeout()` sets the timeout for the request. Detailed timeouts for body streaming or connection pools depend on the API and must be managed separately when needed.

Propagate the overall deadline down through steps and compute the remaining budget using `System.nanoTime()`. Do not set every stage timeout independently equal to the entire request budget, as the combined total can exceed the SLA.

A timeout does not automatically guarantee the request was cancelled on the server. If the client stops waiting, the server may still finish processing the request. For operations with side effects, use idempotency keys or operation status checks for safe retries.

## 12. Async Executors and Ownership

JDK `HttpClient.sendAsync()` returns a `CompletableFuture`. The client may use the builder-provided executor for certain asynchronous tasks; if the application passes a custom executor, it must manage that executor's lifecycle.

```java
ExecutorService httpExecutor = Executors.newFixedThreadPool(16);
HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

CompletableFuture<HttpResponse<String>> response =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());
```

In this example, the executor is created by the application, so the application owns it and must shut it down per its lifecycle. Do not shut down a shared executor while clients or requests still need it. Conversely, do not let the executor live indefinitely after the integration has stopped.

`CompletableFuture.cancel(true)` does not guarantee interrupting the thread executing the underlying supplier/operation. For HTTP requests, follow the cancellation semantics of `sendAsync()`/the client and check the documentation for your JDK version; you still must handle response bodies, callbacks, and side-effect state properly.

Do not block an event loop or callback executor with `join()`/`get()` if that executor is needed to run the callback itself to complete the operation. Avoid creating circular dependencies between executors, callbacks, and request completion.

## 13. HTTP Client Lifecycle and Shutdown

A shared client needs a clear owner: an application container, dependency injection scope, or integration service. The owner is responsible for stopping new request submissions, waiting for in-flight requests, and closing the client/executor per contract.

With JDK `HttpClient`:

- Java 11 through Java 20: the `HttpClient` API lacks public `close()`/`shutdown()` lifecycle methods; design long-lived clients and manage application-supplied executors separately.
- Java 21 and above: `HttpClient` provides lifecycle methods such as `shutdown()`, `shutdownNow()`, `awaitTermination(...)`, `isTerminated()`, and `close()`; `try-with-resources` or service lifecycle callbacks can be used.
- Prefer graceful shutdown when possible so in-flight requests finish within the grace period.
- Use `shutdownNow` when an early stop is required, but do not treat it as a guarantee that all operations have cleaned up immediately.

Example for JDK 21+:

```java
final class PartnerClient implements AutoCloseable {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        return client.send(request,
                HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        client.close();
    }
}
```

This example is for JDK 21+. In a long-running service, frameworks typically call `close()` when the application context stops rather than closing the client after each request.

With Apache HttpClient or OkHttp, close/evict the connection manager, dispatcher, or executor according to the API of the version in use. Do not close a shared pool just because a single request finished.

## 14. When Are Multiple Clients Needed?

Creating multiple clients can make sense when each group of requests has different security or transport boundaries:

- Different client certificates or trust stores.
- Different proxies or network routes.
- Different cookie/authentication policies.
- Different redirect policies or protocol versions.
- Separate executors or resource budgets for critical workloads.
- Isolating an unstable downstream from other dependencies.

However, more clients also mean more pools/transport state and potentially more executors. Keep the client count finite, configure them explicitly, and monitor total connections/FDs. Do not create clients per request ID, arbitrary URL, or unbounded tenants.

If only headers, URI, body, or request timeout need to change, create a new `HttpRequest` on the existing client. There is no need to build a new client just to change an `Authorization` header for a request; pass the header on the request and manage tokens safely.

## 15. Common Libraries and Reuse Patterns

| Library | Common Reuse Approach | Resources to Manage |
|---|---|---|
| JDK `java.net.http.HttpClient` | Build one client per stable configuration and send many requests | Response body streams, application-supplied executor, lifecycle per JDK version |
| OkHttp | Reuse a single `OkHttpClient`; the client holds the connection pool and dispatcher | Close `Response`/body; manage dispatcher/executor and pool per service lifecycle |
| Apache HttpClient | Reuse the client with a pooling connection manager | Close responses; close client/connection manager when owner shuts down |
| Spring `WebClient` | Reuse the client bean and underlying connector | Consume/release body; manage connector/event-loop per framework lifecycle |

API details and defaults can change across versions. Read the documentation for the exact dependency version, especially changes regarding close/shutdown, pool eviction, timeouts, and body release.

## 16. Metrics and Diagnosing Client Churn

To determine whether clients are being created too frequently or pools are congested, monitor:

| Metric | Meaning |
|---|---|
| `http_client_instances` | Number of live client instances if instrumented by the application |
| `http_requests_total` | Requests sent, tagged with bounded-cardinality route/operation labels |
| `http_request_duration` | Overall request duration |
| `http_connect_duration` | Time to establish a new connection |
| `tls_handshake_duration` | TLS handshake duration if measurable |
| `connections_created_total` | Number of newly created connections |
| `connections_reused_total` | Number of times connections were reused if exposed by the library |
| `pool_active` / `pool_idle` | Connections currently in use and idle |
| `pool_pending` | Requests waiting for a connection |
| `response_body_duration` | Time spent consuming/closing response bodies |
| `response_body_abandoned_total` | Response bodies abandoned or cancelled early if measurable |
| `socket_open_count` | Number of sockets/FDs associated with the HTTP client |
| `request_timeout_total` | Number of request timeouts |
| `connection_error_total` | Number of connect/reset/TLS errors |

Not every client exposes pool metrics or connection reuse counters. You can instrument wrappers, listeners, event hooks, or connection managers. Avoid creating metric labels with full URLs, user IDs, or connection IDs because cardinality grows unbounded.

Signs of client churn include a connection-created rate nearly equal to the request rate, elevated TLS handshakes, rising socket/`TIME_WAIT` counts, connect latency dominating total latency, and many live client instances simultaneously. Signs of pool contention include rising pending borrowers, active pool connections hitting max, and rising request latency even when downstream is not saturated.

## 17. Testing Reuse and Lifecycle

A test suite should verify behavior across multiple requests on the same client:

1. Send multiple sequential requests to the same server and verify connection reuse via server logs/metrics or appropriate instrumentation.
2. Send multiple concurrent requests and measure connection counts, pool wait, latency, and response correctness.
3. Fully close response bodies and compare against abandoned-body cases to detect unreleased connections.
4. Have the server close idle connections and verify the client handles stale connections and retries under safe semantics.
5. Test both HTTP/1.1 and HTTP/2 if both are supported; verify the actual negotiated version.
6. Trigger timeouts during connect, request, and body read; verify resources are released.
7. Shut down the service while requests are running; verify the grace period, cancellation, and executor lifecycle.
8. Compare client instance count, sockets/FDs, threads, and allocations between reusing one client versus repeated client creation.
9. Verify that dynamic client registries enforce bounded cardinality and proper eviction.
10. Verify that retries on POST/side-effect operations use idempotency keys or operation status checks.

Do not benchmark just a single isolated request. Run warm-ups, steady load, bursts, and soak tests long enough to catch sockets, threads, or pool state growing over time.

## 18. Common Mistakes

- **Creating a client inside every method/request:** loses pool sharing and increases churn. Inject a long-lived client.
- **Reusing mutable response or request builders across threads:** can cause data races. Create separate requests/builders per operation.
- **Not closing response bodies:** holds streams/connections and shrinks pool capacity. Consume or close on every status.
- **Using `ofString()`/`ofByteArray()` for unbounded bodies:** pulls the entire body into the heap. Use streaming and max byte limits.
- **Assuming HTTP/2 needs no concurrency limits:** streams and downstreams still have quotas. Use admission control.
- **Creating unbounded clients per tenant:** registries hold pools/executors. Bound client count and evict per lifecycle.
- **Closing the client after every request:** breaks reuse and causes connection churn. Close on owner/service shutdown.
- **Not managing custom executors:** executors get shut down too early or live forever. Define owner and shutdown order.
- **Retrying every connection error:** can duplicate side effects. Only retry safe/idempotent operations or use idempotency keys.
- **Assuming a request timeout stops the server:** client timing out does not prove the server stopped. Use cancellation protocols or operation status when needed.
- **Using `isConnected()` or a single socket count as the sole health check:** misses pool waits, stale connections, and unconsumed response bodies. Monitor multiple layers.

## 19. Implementation Checklist

- Is the client created per service/integration lifecycle rather than per request?
- Do requests with the same configuration share a client?
- Do separate clients have clear reasons regarding TLS, proxy, auth, or isolation?
- Are dynamic client counts bounded with eviction?
- Is a separate request builder created per operation?
- Are response bodies consumed/closed across all status codes?
- Do large bodies use streaming and a max byte limit?
- Are HTTP/1.1 keep-alive and HTTP/2 multiplexing properly understood for both client and server?
- Does the connection pool have appropriate limits, idle timeout, and acquisition timeout?
- Do connect/request/body timeouts fit within the overall deadline?
- Do retries enforce idempotency and backoff?
- Do custom executors have clear ownership and lifecycles?
- Does shutdown stop accepting tasks, drain requests, and close clients/pools in the right order?
- Are metrics tracked for client count, connection creation/reuse, pool pending, body duration, and sockets/FDs?
- Have load/soak tests been run comparing reuse against client-per-request?

## 20. Conclusion

An HTTP client should be managed as a long-lived resource of an application or integration. Repeatedly creating clients increases object/thread/pool churn, forfeits TCP/TLS connection reuse, increases sockets/FDs, and adds extra load to downstreams. Use one client per stable configuration group, create a separate request per operation, consume/close response bodies, and bound concurrency to dependency capacity.

Connection reuse depends on the protocol, server, and implementation; HTTP/1.1 keep-alive and HTTP/2 multiplexing reduce overhead but do not eliminate timeouts, pool limits, or resource budgets. Enforce deadlines, manage executors/clients by ownership, shut down according to lifecycle, and measure connection creation/reuse alongside pool wait times. This structure keeps connection costs stable as request rates grow and prevents services from creating unnecessary sockets, threads, or client instances.
