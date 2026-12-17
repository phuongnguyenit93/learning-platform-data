# Distinguishing Classic Client, Async Client, and I/O Processing Models

When implementing an HTTP client, two calls with the same URI, method, and headers do not necessarily consume resources in the same way. In **Apache HttpClient 5**, the **Classic client** and **Async client** both send and receive HTTP, but they are built on two different I/O models. Classic uses **synchronous (blocking)** calls, typically holding the calling thread while waiting for the response. Async uses **non-blocking I/O and an I/O reactor**, returning results via a Future/callback without requiring a caller thread to be held solely to wait on a socket.

This lesson belongs to the **Apache HttpClient 5** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the scope of designing reliable HTTP clients — URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, observability, and network fault testing — understanding the I/O model helps learners choose the right client for the application architecture and resource limits, and measure why slowdowns happen.

**Key message:** Async is not inherently faster than Classic, and non-blocking does not mean “uses no threads” or “never gets overloaded.”

## 1. Real-world scenario: 400 concurrent inventory calls

An ordering application needs to query remaining stock quantities:

~~~http
GET /api/stocks?sku=ABC-001 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

When the inventory service responds in 80 ms, both clients can serve well. However, if the inventory service slows down to 2 seconds and the application receives 400 concurrent requests:

- With **Classic**, each task calls `execute(...)` synchronously and typically holds a caller thread until completion or timeout.
- With **Async**, `execute(...)` returns a `Future`; the non-blocking transport coordinates the sockets, while the application can process other work before the result arrives.
- Both still use connections, buffers, quotas, and inventory-side resources. If an Async caller immediately calls `future.get()`, that thread still stands waiting.

The `.example` domain names in this lesson are for illustration only.

## 2. What does Apache HttpComponents 5 consist of?

Apache HttpClient 5 is built on top of Apache HttpCore 5. It is important to distinguish the HTTP layer from the I/O processing model:

| Component | Role |
| --- | --- |
| **HttpCore 5 Classic I/O** | HTTP infrastructure based on blocking streams such as `InputStream`/`OutputStream` |
| **HttpCore 5 NIO** | Non-blocking I/O, I/O reactor, read/write event handling, and producer/consumer |
| **HttpClient 5 Classic** | Synchronous client API, routing, authentication, redirects, and connection manager for blocking I/O |
| **HttpClient 5 Async** | Asynchronous client API, `Future`/callbacks, async connection manager, and streaming |
| **Spring RestClient/WebClient** | High-level APIs; the actual transport depends on the chosen request factory/connector |

Two commonly encountered package groups:

~~~text
org.apache.hc.client5.http.impl.classic
    HttpClients, CloseableHttpClient
org.apache.hc.client5.http.impl.async
    HttpAsyncClients, CloseableHttpAsyncClient
org.apache.hc.client5.http.impl.io
    PoolingHttpClientConnectionManager
org.apache.hc.client5.http.impl.nio
    PoolingAsyncClientConnectionManager
org.apache.hc.core5
    Timeout, FutureCallback, HttpEntity, and I/O primitives
~~~

Do not mix **HttpClient 4.x** APIs in the `org.apache.http.*` package with HttpClient **5.x** using `org.apache.hc.*`. Old and new examples may share class names while having different imports and response lifecycles. In Maven, the primary artifact is `org.apache.httpcomponents.client5:httpclient5`; pin a 5.x version consistent with the project's dependency management and verify the corresponding HttpCore 5 dependency.

## 3. Classic: a blocking call holds the caller thread

~~~mermaid
sequenceDiagram
    participant B as Business thread
    participant C as Classic client
    participant P as Classic connection pool
    participant S as Inventory API
    B->>C: execute(GET, responseHandler)
    C->>P: Lease connection
    Note over B: Caller is blocked inside execute()
    P-->>C: Grant connection
    C->>S: Send request over network
    S-->>C: Status, headers, body
    C->>P: Release/reuse connection
    C-->>B: Return value or exception
    B->>B: Continue business logic
~~~

With Classic, the calling thread may be waiting to **acquire a connection from the pool**, **establish TCP/TLS**, **wait for the server**, or **read the body**. The CPU is not always busy, yet the thread still occupies a slot in a traditional worker pool.

For example, if a servlet thread pool has 100 threads and 100 incoming requests all call the slow inventory service using Classic `execute`, every thread can be held, causing subsequent requests to queue up. Increasing the thread count helps accept more waiting work, but it does not make the inventory service respond faster and can put greater pressure on the upstream.

### 3.1. Classic code using a response handler

Modern HttpClient 5.x versions recommend the `execute(request, responseHandler)` overload because the client manages releasing the entity/connection once the handler finishes processing.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class ClassicExample {
    public static void main(String[] args) throws IOException {
        // Create/close the client only at the boundary of this demo.
        // Real applications should reuse the client across the application lifecycle.
        try (CloseableHttpClient client = HttpClients.createDefault()) {
            HttpGet request = new HttpGet(
                    "https://inventory.example/api/stocks?sku=ABC-001");
            request.setHeader("Accept", "application/json");

            String json = client.execute(request, response -> {
                if (response.getCode() != 200) {
                    throw new IOException(
                            "Inventory HTTP " + response.getCode());
                }
                HttpEntity entity = response.getEntity();
                if (entity == null) {
                    throw new IOException("Missing response body");
                }
                return EntityUtils.toString(
                        entity, StandardCharsets.UTF_8);
            });
            System.out.println(json);
        }
    }
}
~~~

This is an API example; the `inventory.example` domain is not a real endpoint. `EntityUtils.toString` buffers the entire body into memory: it is suitable for small JSON payloads, not for large file downloads or unbounded bodies. Production code must attach the Bearer token per request, validate the JSON schema, classify 4xx/5xx responses, and bound timeouts.

**Why not prefer `client.execute(request)` returning a response directly?** Overloads that directly return `CloseableHttpResponse` have been marked deprecated in newer 5.x versions; Apache recommends a response handler so the entity is automatically consumed and the connection is returned to the pool. When using `executeOpen` or streaming, the author of the code is responsible for closing/consuming the response properly.

### 3.2. When does Classic make sense?

- Spring MVC/servlet applications, batch jobs, or sequential business processing.
- The rest of the system already uses blocking APIs such as traditional JDBC.
- Concurrent traffic is clearly bounded and upstream latency is stable.
- The team wants easy-to-follow code flow with return values and exceptions.

Classic is a solid choice when threads, pools, timeouts, and load limits are properly managed.

## 4. Async: non-blocking I/O and completion

The Async client uses **non-blocking I/O** infrastructure: the I/O reactor registers sockets, processes read/write readiness events, and notifies completion. The caller can receive a `Future` before the HTTP response arrives.

~~~mermaid
sequenceDiagram
    participant A as Caller
    participant C as Async client
    participant R as I/O reactor
    participant S as Inventory API
    A->>C: execute(request, callback)
    C-->>A: Return Future immediately
    A->>A: Continue other work
    C->>R: Register I/O handling
    R->>S: Send request
    Note over R: Reactor serves other sockets
    S-->>R: Response data ready
    R->>C: Complete exchange
    C-->>A: Callback / Future completion
~~~

**Threads still exist:** the I/O reactor, callbacks, and parsing/validation logic all need threads to run. The difference is that the reactor does not have to hold one thread sitting idle waiting on each socket. A blocking callback can affect many other requests if it runs on the I/O/completion thread.

### 4.1. Async code with the Simple API and FutureCallback

Standard lifecycle: **create client → `start()` → send request → handle Future/callback → close when no more work remains**.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.apache.hc.client5.http.async.methods.SimpleHttpResponse;
import org.apache.hc.client5.http.async.methods.SimpleRequestBuilder;
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;
import org.apache.hc.core5.concurrent.FutureCallback;

public final class AsyncExample {
    public static void main(String[] args) throws Exception {
        try (CloseableHttpAsyncClient client =
                     HttpAsyncClients.createDefault()) {
            client.start();

            CountDownLatch done = new CountDownLatch(1);
            Future<SimpleHttpResponse> pending = client.execute(
                    SimpleRequestBuilder
                            .get("https://inventory.example/api/stocks?sku=ABC-001")
                            .setHeader("Accept", "application/json")
                            .build(),
                    new FutureCallback<SimpleHttpResponse>() {
                        @Override
                        public void completed(SimpleHttpResponse response) {
                            try {
                                System.out.println(
                                        "HTTP status " + response.getCode());
                                System.out.println(response.getBodyText());
                            } finally {
                                done.countDown();
                            }
                        }

                        @Override
                        public void failed(Exception exception) {
                            try {
                                System.err.println(
                                        "Request failed: " + exception.getClass());
                            } finally {
                                done.countDown();
                            }
                        }

                        @Override
                        public void cancelled() {
                            done.countDown();
                        }
                    });

            // Only block main so the demo does not exit prematurely.
            if (!done.await(5, TimeUnit.SECONDS)) {
                pending.cancel(true);
                throw new IllegalStateException("Demo deadline exceeded");
            }
        }
    }
}
~~~

`SimpleHttpResponse` is a **buffered** API suitable for relatively small responses. The `completed` callback can receive HTTP 400/503 if the HTTP exchange finishes normally; status errors are something **the application must classify**, not something automatically turned into `failed`. `failed` reports request execution failures such as broken connections, TLS errors, or timeouts. `cancelled` is the cancellation branch.

The example uses `CountDownLatch.await()` on the `main` thread to demonstrate the lifecycle, **not how to use Async inside an event loop or reactive controller**. In production, bridge completion into a `CompletableFuture` or an appropriate asynchronous signal; do not call `get()`/`join()` immediately after `execute(...)` if the goal is to free the caller thread.

### 4.2. Simple API and streaming API

| API | Characteristics | When to choose |
| --- | --- | --- |
| `SimpleHttpRequest` + `SimpleHttpResponse` | Easy to use; body is typically buffered in memory | Small/medium JSON REST, getting started with Async |
| `AsyncRequestProducer` + `AsyncResponseConsumer<T>` | Asynchronous producer/consumer mechanism, capable of streaming data | Large file downloads, streaming, buffer/backpressure control |
| `Future<T>` / `FutureCallback<T>` | Represents completed/failed/cancelled result | Coordinating multiple HTTP calls without blocking the caller |

**Not every API with “Async” in its name is streaming.** If each request uses the Simple API with a 20 MB body, 100 concurrent requests can still create a huge amount of buffered data.

## 5. Comparison table between Classic and Async

| Criterion | Classic | Async |
| --- | --- | --- |
| Primary client | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Default creation | `HttpClients.createDefault()` | `HttpAsyncClients.createDefault()` |
| Sending requests | `execute(request, handler)` | `execute(request, callback)` |
| Return value | Synchronous result / exception | `Future`; result via callback |
| I/O model | Blocking, stream-based | Non-blocking, I/O reactor |
| Caller on slow network | Usually held | Can continue other work |
| Connection manager | `PoolingHttpClientConnectionManager` | `PoolingAsyncClientConnectionManager` |
| Response body | Handler, entity, blocking stream | Simple buffered or async streaming |
| HTTP/2 | Classic typically uses HTTP/1.1 | Async supports HTTP/2 multiplexing when configured/supported |
| Under overload | Exhausted caller threads, pool connections | Many in-flight Futures, pool wait, buffers, reactor/worker lag |
| Complexity | Easy to trace execution order | Must manage callbacks, cancellation, backpressure, concurrency |

**Do not assume an async client always uses HTTP/2 or always uses fewer sockets.** With HTTP/1.1, many concurrent requests may still require many connections; HTTP/2 allows stream multiplexing but has its own limits.

## 6. Relationship between threads, requests, Futures, and connections

These are four distinct resources:

- **Thread** runs Java code. In Classic, the calling thread typically blocks in `execute`. In Async, the I/O reactor monitors multiple sockets, but callbacks, JSON parsing, and business logic still need threads.
- **Connection** is a network connection managed by the connection manager. An HTTP/1.1 connection typically serves one exchange awaiting a response in common usage; HTTP/2 can multiplex multiple streams.
- **HTTP request** is the logical operation sent to the server. A request may have to wait for a connection; retries can create additional attempts for the same business task.
- **Future/callback** represents a result yet to arrive. Thousands of pending Futures still consume memory, closures, and related resources; they are by no means free.

~~~mermaid
flowchart TD
    A["N business requests"] --> B["Admission / bulkhead / deadline"]
    B --> C{"Choose client?"}
    C -->|Classic| D["Caller threads run execute() and may wait on I/O"]
    C -->|Async| E["Caller receives Future; I/O reactor manages sockets"]
    D --> F["Classic connection pool"]
    E --> G["Async connection pool"]
    F --> H["TCP/TLS and upstream"]
    G --> H
    H --> I["HTTP response or error"]
    I --> J["Decode / validation / business result"]
~~~

An approximate relationship in steady state is **Little's Law**:

\[
L \approx \lambda \times W
\]

Where `L` is the average number of calls in the system, `λ` is the call rate per second, and `W` is the average duration of a call in seconds.

| Scenario | Traffic | Duration per call | Average in-flight calls (approx.) |
| --- | ---: | ---: | ---: |
| Fast inventory | 200/s | 0.1 s | 20 |
| Slow inventory | 200/s | 0.5 s | 100 |
| Very slow inventory | 200/s | 2.0 s | 400 |

Classic blocking can hold roughly one caller thread per waiting call if the application uses traditional threads in a one-request-per-thread model. Async does not necessarily increase caller threads proportionally, but connections/streams, buffers, pending work, and upstream concurrency still grow. This is why **in-flight work must be bounded**, even with Async.

## 7. Connection pools of the two models do not share the same type

~~~text
Classic:
  CloseableHttpClient
     -> PoolingHttpClientConnectionManager
     -> Blocking HTTP connections

Async:
  CloseableHttpAsyncClient
     -> PoolingAsyncClientConnectionManager
     -> Non-blocking connections / I/O reactor
~~~

Both managers reuse connections when still valid and manage **total** and **per-route** connection limits. A route can depend on the target, proxy, and transport path, so it is not always identical to a hostname. A connection pool is neither a thread pool nor a response cache.

### 7.1. Classic pool example with explicit timeouts

Apache HttpClient 5.2+ configuration example (verify the API when using a different 5.x branch):

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .setSocketTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(400))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

// In a real application: the client is a long-lived dependency,
// shared across requests; close it on application shutdown.
~~~

The three timeouts do not replace one another:

1. `connectionRequestTimeout`: waiting to **lease a connection from the pool**.
2. `connectTimeout`: establishing a **new connection**, with transport phases depending on the implementation.
3. `responseTimeout` and socket timeout: controlling parts of **waiting for a response or reading I/O**; exact semantics depend on the client/HTTP protocol.

The example uses `ConnectionConfig` for the connect timeout because `RequestConfig.Builder.setConnectTimeout` has been deprecated in newer HttpClient 5.x branches. For multiplexed HTTP/2, some response timeouts may not be supported the same way as in HTTP/1.1; consult the transport documentation and still enforce a business deadline at a higher layer.

### 7.2. Async connection pool

~~~java
import org.apache.hc.client5.http.impl.nio.PoolingAsyncClientConnectionManager;
import org.apache.hc.client5.http.impl.nio.PoolingAsyncClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;

PoolingAsyncClientConnectionManager asyncPool =
        PoolingAsyncClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpAsyncClient asyncClient = HttpAsyncClients.custom()
        .setConnectionManager(asyncPool)
        .disableRedirectHandling()
        .build();

asyncClient.start();

// Share asyncClient; await/cancel in-flight requests per policy
// and close the client on application shutdown.
~~~

Only create a Classic or Async pool according to architectural needs; there is no need to create both for a single endpoint. The values **80** total connections and **20** connections per route only illustrate the API: they are neither defaults nor universal recommendations. If HTTP/2 is used, **connection count is not identical to concurrent request count** due to multiplexing.

### 7.3. Additional in-flight limits are needed beyond the pool

Connection pool limits do not necessarily cap the number of pending Futures, created requests, or application queue length. A gateway could receive 10,000 requests and let them all wait on the pool, causing memory growth and missed deadlines.

You should bound:

- The number of **in-flight** calls to each dependency (bulkhead/semaphore or admission control mechanism).
- Queue length and wait time before execution is permitted; reject early when capacity is unavailable.
- Retry count, backoff/jitter, and overall deadline.
- Rate limits aligned with upstream quotas, separate from connection count limits.
- With Async, quota acquisition must be **non-blocking**: do not call `Semaphore.acquire()` or `Thread.sleep()` directly inside an I/O callback.

## 8. How do HTTP/1.1 and HTTP/2 affect behavior?

**HTTP/1.1** uses keep-alive to reuse connections across requests. Usually an HTTP/1.1 connection serves one request awaiting a response at a time; pipelining may exist but is not the default usage for all clients.

**HTTP/2** splits a single TCP connection into multiple logical streams. It allows multiplexing multiple requests/responses concurrently, but remains subject to concurrent stream limits, flow control, server capacity, and TCP-layer transport issues.

Apache HttpClient 5 **Async/NIO** is the foundation for HTTP/2 and streaming/multiplexing; Classic is primarily used for blocking HTTP/1.1. When HTTP/2 is needed, the appropriate transport must be configured and dependencies, TLS/ALPN, proxies, and server support verified. Do not assume `HttpAsyncClients.createDefault()` always negotiates HTTP/2 in every environment.

| Claim | Assessment | Reason |
| --- | --- | --- |
| “Async always uses HTTP/2” | False | Async can operate over HTTP/1.1 depending on configuration |
| “Classic always creates a dedicated thread per socket” | False | Calling threads execute blocking requests; thread/connection is not fixed 1:1 |
| “HTTP/2 can carry multiple requests on one connection” | True, with limits | Multiplexing is bounded by stream limits and flow control |
| “HTTP/2 eliminates all network bottlenecks” | False | Server capacity, TCP packet loss, and flow control still apply |
| “Non-blocking I/O makes JSON parsing free of CPU cost” | False | Decoding and validation still run on threads |

## 9. Why are blocking callbacks dangerous with Async?

A common mistake: receiving an HTTP callback and immediately performing synchronous JDBC or heavy CPU processing right inside it.

~~~java
// ANTI-PATTERN example: client, request, and
// legacyJdbcCall are assumed to already exist.
client.execute(request, new FutureCallback<SimpleHttpResponse>() {
    @Override
    public void completed(SimpleHttpResponse response) {
        legacyJdbcCall(response.getBodyText()); // May block for 1 second!
    }

    @Override
    public void failed(Exception ex) {
        // Record error and complete workflow appropriately.
    }

    @Override
    public void cancelled() {
        // Clean up workflow state appropriately.
    }
});
~~~

Callbacks may execute on the thread that completed the transaction or on a thread involved in I/O dispatch; never assume you can block indefinitely. If it runs on an I/O dispatch thread, a slow JDBC call can delay event processing for many other sockets.

~~~text
Async HTTP completion
       |
       +-- Check status, trigger brief completion
       |
       +-- Offload CPU/blocking work to a bounded worker executor
               |
               +-- Large JSON mapping / JDBC / business logic
               |
               +-- Return result to application flow
~~~

When offloading work, use an executor with bounded threads, queue capacity, and wait timeouts. `CompletableFuture.thenApplyAsync(..., executor)` can help separate processing stages; never spawn unbounded new threads inside each callback. If the target system supports true async APIs, prefer avoiding blocking by design rather than shifting every problem to another pool.

**Backpressure** also does not appear automatically just because Async is used. The Simple API buffers the full response; the streaming API lets the application control data consumption rate. Limiting in-flight requests and body size remains necessary separately.

## 10. Timeouts, cancellation, and retries must be designed at the business layer

Both Classic and Async can encounter DNS failures, TCP resets, TLS handshake errors, HTTP 429/503, and slow servers. The difference is primarily **how outcomes are reported**:

| Situation | Classic | Async | Common rule |
| --- | --- | --- | --- |
| HTTP 200 + valid body | Handler receives response and returns | Callback `completed` / Future completes | Parse/validate and return data |
| HTTP 400/401 | Handler receives error status | Callback `completed` may receive HTTP response | Do not treat status codes as network exceptions |
| HTTP 429/503 | HTTP response received | HTTP response received | Retry only when safe, within budget, honoring `Retry-After` if valid |
| TLS/connection error | `IOException` in `execute` | Future exceptional / callback `failed` | Report accurate cause and failure phase |
| Timeout | Exception on caller | Future/callback receives error or cancellation | Stop on time; server processing state may be unknown |
| Caller cancels | Interrupt/cancel depending on usage | `Future.cancel` / callback `cancelled` per implementation | Clean up resources; does not guarantee server rollback |

### 10.1. One overall deadline

For example, a business operation only has 4 seconds:

~~~text
0.0s  Receive request
0.3s  Acquire upstream slot and wait for connection
1.8s  Attempt #1 -> HTTP 503
2.1s  Backoff 0.3 seconds
3.5s  Attempt #2 -> HTTP 200
3.8s  Decode and validation complete
4.0s  Deadline to return result
~~~

Setting a 3-second response timeout per **individual** attempt does not guarantee the business operation finishes within 4 seconds. The deadline must cover admission/connection wait, connect, response, decoding, backoff, and all retries. Before each attempt, recompute remaining time and stop if budget is insufficient.

### 10.2. POST timeout: outcome unknown

~~~text
Client sends POST /reservations
           |
           v
Server receives request and commits reservation
           |
           v
Response lost / socket reset
           |
           v
Client sees timeout, but server already created reservation
~~~

**A timeout does not prove the server did not execute the request.** For read-only GETs, bounded retries can make sense. For a POST with side effects, only resend when the server supports `Idempotency-Key` with clear guarantees, or when the application has a state lookup/reconciliation workflow before retrying. For each business operation, use **the same idempotency key across attempts** if the contract allows.

Uncontrolled retries generate extra HTTP attempts right when the upstream is failing, increasing connection pool contention, pending Futures, or waiting threads. Use capped exponential backoff, jitter, max attempts, in-flight limits, and circuit breakers/bulkheads where appropriate.

## 11. Client lifecycle and resource release

**Classic:** create `CloseableHttpClient` once per application or dependency scope; share across requests. The `execute(..., HttpClientResponseHandler)` handler ensures entity consumption and connection return. When manual streaming is needed, read/close the response stream properly and do not hold connections indefinitely. Close the client after the application no longer has requests using it.

**Async:** create `CloseableHttpAsyncClient` once; typically must call `start()` before sending. On shutdown, stop accepting new work, allow in-flight Futures/callbacks to finish or cancel per deadline, then `close()` the client and resources the application actually owns.

If multiple clients are configured to share the same connection manager, clearly define **who owns the manager**; closing the manager while another client is still using it can break running requests. Similarly, a shared executor should not be shut down by one gateway that terminates before others.

## 12. Relationship with Spring RestClient and WebClient

- **Spring RestClient** is a synchronous API; when choosing `HttpComponentsClientHttpRequestFactory` with Apache HttpClient 5, the transport layer typically relies on **Classic**. Even with pooling, the thread calling `RestClient.retrieve()` still waits for the result.
- **Spring WebClient** is a reactive API; many Spring configurations use **Reactor Netty** as the transport. Choosing WebClient does not automatically mean Apache Async client is being used.
- A Spring MVC application can use Apache Async client directly; if the controller calls `future.get()` to return a result, the servlet thread is still held.
- A WebFlux application can stall if Apache Classic `execute` runs on an event-loop thread. Blocking work must be offloaded to a suitable scheduler or an async transport chosen.

Choose the library based on the **execution model and how the application layer consumes results**, rather than just the name or API syntax. Synchronous business logic with bounded load does not necessarily need Async; cases with many long-waiting connections can benefit from non-blocking I/O if limits and callbacks are properly managed.

## 13. Observability to locate bottlenecks

Measuring only total API call duration makes it hard to distinguish thread exhaustion, pool waiting, slow network, or blocked callbacks.

| Signal | Classic typically needs | Async typically needs |
| --- | --- | --- |
| Threads | Active caller threads, thread dumps, executor queue | I/O reactor lag, blocked callbacks, worker executor queue |
| Connection pool | Leased, available, pending, max per route | Active/idle/pending, multiplexing if HTTP/2 |
| Timing | Lease wait, connect, response, decode | Lease wait, connect, response, completion, decode |
| HTTP | Status 2xx/4xx/5xx, IOException, timeouts | Status, failed/cancelled Future, timeouts |
| Retry | Attempt count and waiting threads | Attempt count and pending Futures |
| Memory | Response buffering, thread stacks | Buffered bodies, pending requests/callback closures |

Log/record metrics by **dependency, method, route template, status or error category, attempt, and duration**; do not attach individual SKUs or user IDs to high-cardinality metric labels. Do not include Bearer tokens, cookies, sensitive bodies, or full URIs containing private data in logs/traces.

An illustrative trace:

~~~text
order.place                       0.0–2.8s
  inventory.pool_acquire          0.0–0.4s
  inventory.http attempt=1        0.4–1.6s  -> 503
  inventory.backoff               1.6–1.8s
  inventory.http attempt=2        1.8–2.6s  -> 200
  inventory.decode                2.6–2.8s
~~~

If pool wait takes 400 ms, increasing the pool can reduce wait time **only when the upstream has sufficient capacity**. If the upstream is already slow or returning 503, increasing concurrency can worsen errors. Correlate pool metrics with throughput, upstream latency, and error rate.

## 14. Testing matrix under load and abnormal network conditions

Use a mock HTTP server or test environment that controls responses, latency, connection closing, and TLS errors. When measuring the pool or I/O reactor, integration tests over a real HTTP transport are required; unit tests mocking completion do not prove network behavior.

| Test case | Simulation | What to prove |
| --- | --- | --- |
| Basic GET | 200 valid JSON | Classic returns result, Async completes; body parsed/validated |
| Slow server | 200 after 2 seconds | Classic caller waits; Async caller can continue |
| 404 | Server returns HTTP 404 response | 404 is a status, not a connection error by default |
| 503 then 200 | Two consecutive responses | Bounded retry with backoff/deadline |
| Saturated pool | Shrink pool, raise concurrent requests | Classic threads wait for lease; Async pending requests bounded |
| Blocking callback | Simulated JDBC call inside callback | Reactor/completion lag detected; improves when offloaded to executor |
| Large body | Multi-MB response | No unbounded buffering; appropriate streaming chosen |
| Socket reset | Close TCP mid-response | Classic exception; Async failed/exceptional completion |
| Timeout | Server stops sending data on time | No threads/connections/Futures held indefinitely |
| TLS error | Untrusted test certificate | Client rejects; TLS verification not disabled |
| POST lost response | Commit then drop connection | No duplicate operation created when retrying per contract |
| HTTP/2 | Multiplex-capable server | Verify actual protocol negotiated, do not infer from client name |
| Shutdown | Stop while in-flight active | Clients/resources released properly; cancellation handled |

### Hands-on exercise

**Task:** build `InventoryGatewayClassic` and `InventoryGatewayAsync`, both implementing `getAvailableStock(sku)`. Keep the HTTP contract, JSON schema, authentication, and error rules identical to compare the **I/O model**.

1. Create a shared Classic client with a pooling manager and response handler; do not create a new client per request.
2. Create a shared Async client, calling `start()` per lifecycle; expose an async method returning `Future` or an async abstraction so the caller does not have to block.
3. Send 20, 100, and 300 concurrent GETs against a mock server with latencies of 50 ms, 500 ms, and 2 seconds.
4. Measure p50/p95 latency, active caller threads, waiting requests, pool leased/available/pending, CPU, and memory.
5. Introduce a simulated blocking callback in the test environment, comparing before/after offloading to a bounded executor.
6. Test large JSON payloads to compare the Async Simple API against an appropriate streaming API.
7. Test 429, 503, connection reset, and timeout; prove deadlines and retries do not amplify overload.
8. Add a stock-reservation POST with an idempotency key if the upstream supports it; simulate a lost response after commit and verify no duplicate data is created.
9. Stop the client while requests are in-flight to verify cleanup.

| Scenario | Client | Concurrency | Waiting caller threads | Pool pending | p95 latency | Errors/timeouts |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fast | Classic | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Fast | Async | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Slow | Classic | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Slow | Async | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Saturated pool | Classic | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Saturated pool | Async | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |

**Completion criteria:** explain why Classic holds caller threads, why Async lets callers proceed while the transport monitors sockets, and why both still need pooling, timeouts, deadlines, safe retries, concurrency limits, and observability. Compare using measured data rather than claiming Async is faster by default.

## 15. Self-check questions

1. Why does an Async request waiting 2 seconds still consume resources even though the caller thread is not standing idle?
2. How does calling `future.get()` immediately after `execute(...)` change the calling thread's behavior?
3. Can Classic and Async share the same `PoolingHttpClientConnectionManager` instance? Why?
4. Does the `completed` callback receiving HTTP 503 mean the library encountered an I/O error?
5. Can multiple concurrent requests share a single HTTP/2 connection? What limits still apply?
6. Why does running synchronous JDBC in a callback risk cascading slowdowns?
7. Why does a 20-connection pool not mean the system only has 20 in-flight Futures?
8. Does a connection reset after a POST prove the server did not execute the operation?
9. When is Classic a better fit, and when does Async provide a real advantage?
10. Why can increasing `maxConnTotal` without measuring upstream capacity increase 429/503 responses?

## 16. Official references

- [Apache HttpClient 5 — Async examples](https://hc.apache.org/httpcomponents-client-5.6.x/examples-async.html): Async, streaming, HTTP/1.1, and HTTP/2 examples.
- [Apache HttpClient 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): Classic/Async pools, per-route and total limits.
- [Apache HttpClient 5 — CloseableHttpClient API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/CloseableHttpClient.html): response handlers and connection release.
- [Apache HttpClient 5 — CloseableHttpAsyncClient API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/async/CloseableHttpAsyncClient.html): Future, callback, and async producer/consumer.
- [Apache HttpClient 5 — RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): timeout types.

These links belong to the 5.6.x documentation branch; when applying examples to a project using another 5.x branch, verify the exact version and API of the dependency.
