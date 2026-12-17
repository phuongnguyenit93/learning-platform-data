# Managing HTTP Client Executors, Event Loops, and Shutdown

## 1. Why Does an HTTP Client Need an Explicit Lifecycle?

An HTTP client is more than an object for sending requests. A modern client can manage connection pools, TCP/TLS connections, I/O dispatchers, executors for asynchronous tasks, timers, response bodies, and request completion callbacks.

Creating a new client per request can spin up unnecessary pools and thread groups, increasing sockets, TLS handshakes, memory, and connection churn. Using a long-lived client without managing shutdown can leave connections and tasks alive after the service stops accepting traffic. Shutting down an executor too early can prevent in-flight requests from finishing callbacks or cleanup.

Within module **RUNTIME_RESOURCE_MANAGEMENT**, treat the HTTP client as a resource owner with a lifecycle. You must know:

- Which client owns the connection pool and internal I/O resources.
- Which executor is supplied by the application and who is responsible for shutting it down.
- Which callback runs on which executor.
- Which owner holds response bodies/streams and who must consume or close them.
- Which requests are in-flight when shutdown begins.
- The grace period, cancellation policy, and termination verification criteria.

An HTTP client is normally reused throughout the lifetime of a service or connection configuration. The client should be created in the composition root or owner component, injected into consumers, and closed when the owner terminates.

## 2. Components in the HTTP Client Lifecycle

An asynchronous request typically passes through these components:

~~~mermaid
flowchart TD
    A[Application creates HttpRequest] --> B[HttpClient.sendAsync]
    B --> C[Client request coordination]
    C --> D[Internal I/O selector]
    D --> E[TCP/TLS connection]
    E --> F[Remote HTTP server]
    F --> G[Response headers/body]
    G --> H[BodyHandler / BodySubscriber]
    H --> I[CompletableFuture completion]
    I --> J[Application callback]
    J --> K[Consume or close response resource]
~~~

Concepts to separate:

| Component | Role | Lifecycle Owner |
|---|---|---|
| `HttpClient` | Configuration, sending requests, reusing connections | Component that creates the client |
| Connection pool | Holds physical connections for reuse | HTTP client implementation |
| Internal I/O selector | Monitors socket readiness and dispatches I/O | HTTP client implementation |
| Configured executor | Runs certain async/dependent tasks per client contract | Typically the application if app-created |
| `CompletableFuture` | Represents request/stage completion | Caller holds handle and manages cancellation |
| Response body | Returned data, potentially a stream/file | Consumer receiving the body |
| Framework event loop | Runs callbacks/I/O in frameworks like Netty | Framework runtime or application owner |

Not all HTTP clients share the same architecture. Java's `java.net.http.HttpClient` has its own internal I/O machinery. Netty, Reactor Netty, and Vert.x provide event-loop/resource groups under framework abstractions. Never infer one framework's lifecycle from another's API.

## 3. Reusing the Client Instead of Creating One per Request

`HttpClient` is typically immutable after building and designed for reuse. Creating a new client per request forfeits connection pooling benefits and increases:

- TCP connects and TLS handshakes.
- Socket and file descriptor counts.
- `TIME_WAIT`/connection churn.
- Thread and executor overhead.
- Heap used by connection state and callbacks.
- Load on remote servers and load balancers.

Example creating a shared client for a component:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

final class PartnerApi {
    private final HttpClient client;

    PartnerApi() {
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    HttpClient client() {
        return client;
    }
}
~~~

In real applications, inject the client into services rather than recreating it inside methods. If multiple trust stores, proxies, authentication identities, or network policies exist, multiple clients may be needed; each client needs its own owner and lifecycle.

Do not create a global static client that every test or service closes arbitrarily. One consumer sharing a client does not own the right to shut down the entire client. A single owner must decide when the client stops accepting requests and terminates.

## 4. Java HttpClient: Executors and Internal Selectors Are Not the Same

Java's `java.net.http.HttpClient` uses asynchronous I/O and internal machinery to monitor socket readiness. The OpenJDK implementation uses a selector manager to coordinate network I/O. This is an implementation detail; the public API does not let applications configure or shut down the selector thread separately.

The builder can accept an executor:

~~~java
HttpClient client = HttpClient.newBuilder()
    .executor(applicationExecutor)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

The configured executor is used for asynchronous and dependent tasks per the `HttpClient` contract. It does not mean all network I/O or selector loops run on this executor.

Key points:

- If no executor is configured, the client uses the implementation's default executor.
- `HttpClient.executor()` returns an `Optional` containing the configured executor or an empty `Optional` if none was set on the builder; an empty `Optional` does not mean the client uses zero threads.
- Never rely on internal thread names, thread counts, or selector implementations as a stable API.
- Never attempt to shut down the internal selector by scanning thread names or calling internal APIs.
- To observe an application-supplied executor, instrument that executor at the application layer.

Do not confuse executors with connection pools. Executors run tasks; connection pools manage physical connections. Adding worker threads does not automatically increase connections or remote server capacity.

## 5. Choosing an Executor for the HTTP Client

The executor must match the types of tasks executed by the client and the callbacks attached by the application to completion stages.

### 5.1. Default Executor

If no executor is set, `HttpClient` uses the implementation's default executor. This keeps setup simple, yet the application cannot directly tune its queue, thread factory, or metrics through the builder.

If the workload is light and fine-grained executor control is unneeded, the default may fit. If callbacks do heavy work, block, or require per-service isolation, offload that work to a dedicated executor rather than assuming the default executor is suitable for running all business logic.

### 5.2. Application-Supplied Executor

Applications can supply an executor with explicit thread names and metrics:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;
import java.net.http.HttpClient;
import java.time.Duration;

ThreadFactory factory = new ThreadFactory() {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(
            task,
            "partner-http-" + sequence.incrementAndGet());
    }
};

ExecutorService httpExecutor =
    Executors.newFixedThreadPool(8, factory);

HttpClient client = HttpClient.newBuilder()
    .executor(httpExecutor)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

The example uses a fixed pool to illustrate ownership and thread naming. `Executors.newFixedThreadPool()` uses an unbounded queue; if tasks block or producers outpace consumers, the queue can grow and retain many objects/request contexts on the heap.

In production, size queues/concurrency for the workload and enforce admission control. When using bounded queues, understand the executor's rejection behavior and ensure clients/callers handle rejections properly. Never blindly use `CallerRunsPolicy`, because tasks may execute directly on request-submitting threads or framework threads that need to release quickly.

### 5.3. Never Use a Single-Thread Executor for Blocking Dependent Chains

An executor with a single worker can suffer starvation if a callback running on that worker blocks waiting for another request that needs the same executor.

Dangerous pattern:

~~~java
client.sendAsync(requestA, handler)
    .thenApply(response -> {
        // Blocking while waiting for another request.
        return client.sendAsync(requestB, handler).join();
    });
~~~

If the callback holds the sole worker while request B needs that same executor to progress, the system may fail to complete. Even without deadlock, blocking callbacks cut throughput and raise queue waits.

Prefer asynchronous stage composition:

~~~java
CompletableFuture<Result> result =
    client.sendAsync(requestA, handler)
        .thenCompose(responseA ->
            client.sendAsync(buildRequestB(responseA), handler)
                .thenApply(this::mapResponse));
~~~

Use composition to avoid tying up a worker just to wait on another `Future`. If a blocking operation is unavoidable, move it to a separate executor with appropriate capacity and timeouts.

## 6. Separating Network Completion from Business Callbacks

Post-request callbacks can perform diverse tasks:

- Parsing small JSON payloads.
- Validating responses.
- Writing to databases.
- Writing to files.
- Calling other services.
- Transforming large data or running CPU-bound algorithms.

Do not run heavy or blocking work on threads needed to drive HTTP client completions. Use a dedicated executor for business processing:

~~~java
CompletableFuture<Result> result =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(response -> parseAndValidate(response), businessExecutor);
~~~

`thenApplyAsync(..., businessExecutor)` explicitly specifies where the callback executes. Overloads omitting an executor may use `CompletableFuture`'s default asynchronous facility; callbacks without the `Async` suffix may run on the thread that completed the previous stage or the thread registering the callback if the stage already finished.

Practical rules:

- Short, non-blocking callbacks may run inline if semantics and thread contexts permit.
- Large parses, CPU work, or blocking I/O should move to a separate executor.
- Never call `join`/`get` inside an event loop or executor worker if the `Future` depends on the same pool.
- Bound concurrency for business processing so response objects and bodies do not pile up on the heap.
- Ensure callback exceptions are observed through completion stages or error handlers.

## 7. Event Loops in HTTP Client Frameworks

The term "event loop" appears across many frameworks, though its lifecycle varies.

| Client/Runtime | I/O Model | Resources to Manage |
|---|---|---|
| JDK `HttpClient` | Internal selector and async I/O | `HttpClient` lifecycle and application-supplied executor |
| Netty | `EventLoopGroup` and channel pipelines | `EventLoopGroup`, channels, `Bootstrap`/client owner |
| Reactor Netty | Netty event loops and connection providers | `ConnectionProvider` and `LoopResources` per ownership |
| Vert.x `WebClient` | Vert.x event loop and shared client resources | `Vertx` instance or shared runtime |
| Blocking HTTP client | Thread-per-call or pooled dispatcher per implementation | Dispatcher/executor, connection manager, and response body |

With Java `HttpClient`, the internal selector is not a public event loop for the application to close directly. With Netty/Vert.x, event-loop groups are explicit resources requiring shutdown via framework APIs.

### 7.1. Never Block the Event Loop

In event-loop frameworks, one or a few threads serve many channels. If a callback running on the event loop performs blocking database calls, `Thread.sleep`, blocking file I/O, or `Future.get()`, the event loop cannot process other channels while waiting.

Consequences:

- Multiple requests experience latency spikes simultaneously.
- Socket readiness is not serviced promptly.
- Timers and timeout callbacks are delayed.
- Connection pools appear congested even while remote servers are healthy.
- One slow callback impacts many connections.

Offload blocking work to a separate worker pool. Never use an event-loop thread to await the result of a task scheduled onto that same event loop.

### 7.2. Event Loops and Worker Pools Have Different Budgets

Event loops typically require few threads, low latency, and brief callbacks. Worker pools serve blocking or CPU work with their own concurrency limits.

Never raise event-loop thread counts to accommodate a long blocking callback. Locate the blocking callback and move that work type to a worker pool. Adding threads only masks the issue and increases context switching.

## 8. Request Timeout, Connect Timeout, and Overall Deadline

A request passes through multiple stages:

1. Waiting for admission or executor queues.
2. DNS resolution.
3. TCP connect.
4. TLS handshake.
5. Sending request headers/body.
6. Waiting for response headers.
7. Reading response body.
8. Parsing and processing business results.

**Connect timeout** bounds only connection establishment per the client contract. `HttpRequest.timeout()` sets the request timeout per the API. **Overall deadline** covers business execution across queue waits, network, body consumption, and post-response processing.

Example setting a timeout in Java `HttpClient`:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(8))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

A single timeout does not automatically bound every workflow step. If a response handler returns an `InputStream`, reading that stream can continue after the response object returns to the caller. The consumer must apply its own deadline/timeout for consumption and close the stream when stopping.

Use a monotonic deadline via `System.nanoTime()` to compute remaining time. Never add full timeouts again for every retry or child request when all belong to the same request deadline.

## 9. Response Bodies Are Resources with Owners

HTTP response bodies can be materialized in memory, written to files, or returned as streams. Each has distinct costs and ownership.

| BodyHandler | Result Shape | Resource to Manage |
|---|---|---|
| `ofString()` | `String` | Heap retains the entire body |
| `ofByteArray()` | `byte[]` | Heap retains the entire body |
| `ofInputStream()` | `InputStream` | Caller must consume/close |
| `ofLines()` | `Stream<String>` | Caller must close the stream |
| `ofFile(path)` | `Path` | File created/written by handler; caller manages after completion |
| custom subscriber | Application-defined type | Subscriber owns backpressure and resource lifecycle |

For large bodies, avoid materializing the whole payload into a `String` or `byte[]` unnecessarily. Streaming eases heap pressure yet extends socket/connection hold times and demands explicit cleanup.

### 9.1. Consuming and Closing InputStream

~~~java
HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

The caller owns the `InputStream` returned from the response and must consume or close it. If the caller ignores the body, the connection may fail to be released or reused as the implementation intends.

If writing to the destination fails, `try-with-resources` still closes the body. Never return success for the workflow before required consumption completes.

### 9.2. ofString and Large Bodies

~~~java
HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

This is convenient for small, bounded bodies. However, the entire body sits on the heap as a `String`; with large responses or many concurrent responses, memory pressure escalates rapidly.

Enforce payload limits at protocol/application layers where possible. Use streaming or file handlers for large bodies and manage target storage capacity.

### 9.3. Response Files

~~~java
HttpResponse<Path> response =
    client.send(request, HttpResponse.BodyHandlers.ofFile(targetPath));

Path downloadedFile = response.body();
~~~

`BodyHandlers.ofFile` writes the response to a file per the handler's contract. Use the file only after successful completion. The caller owns retention, moving, access control, and deleting the file once unneeded. If the download is cancelled or fails, recognize the target file may hold partial data and clean up per policy.

## 10. Request Body Publishers Also Have a Lifecycle

Request bodies can come from byte arrays, `String`s, files, or `InputStream` suppliers. For large bodies, avoid loading the entire payload onto the heap.

Points to watch:

- `BodyPublisher` may be subscribed to and consumed asynchronously.
- Source files must remain present and readable until the publisher completes.
- `InputStream` suppliers must produce a valid stream per subscription according to contract.
- If a request is cancelled, source resources must be closed per the lifecycle of the publisher or application-owned wrapper.
- Do not delete upload staging files immediately after `sendAsync` if the publisher is still reading them.
- Retries may require a replayable body publisher; single-use streams are not replayable by default.

If creating an `InputStream` externally and passing it into a custom publisher, clearly define who closes the stream on success, error, cancellation, or if never subscribed to.

## 11. send() and sendAsync(): Two Usage Models

### 11.1. Synchronous send()

`send()` blocks the caller until the response handler completes per handler semantics. It fits synchronous code or callers running on virtual threads, yet should never be called from event-loop threads.

With virtual threads, blocking in supported APIs can unmount the virtual thread and yield the carrier. Even so, sockets, connections, memory, and downstream capacity remain finite. Never spawn unbounded concurrent requests simply because you use virtual threads.

### 11.2. Asynchronous sendAsync()

`sendAsync()` returns a `CompletableFuture` so callers can compose steps without blocking threads waiting for responses.

~~~java
CompletableFuture<Order> order =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> parseOrder(response.body()));
~~~

The `Future` completes exceptionally if the request or callback fails. Callers must observe exceptions and define cancellation policies. Never drop the `Future` if tracking, cancellation, or awaiting during shutdown is needed.

### 11.3. Do Not Block Immediately After sendAsync

This pattern loses asynchronous benefits:

~~~java
Order order = client.sendAsync(request, handler).join();
~~~

It dispatches async and immediately blocks waiting. If the caller is an event loop or a capacity-limited worker, starvation can result. Use `send()` when synchronous semantics are desired, or compose `CompletableFuture`s for end-to-end async.

## 12. Cancellation and In-Flight Requests

Cancellation can stem from client disconnects, request deadlines, parent tasks, service shutdown, or sibling task failures.

With `sendAsync`, the caller holds a `CompletableFuture` and can request cancellation. However, cancelling a `Future` is not proof the server never received the request or all network resources released instantaneously. The request may have been sent; the server may continue processing after the client stops waiting.

When cancellation occurs:

- Stop issuing new stages/child requests.
- Close the response body if it was already delivered to the caller.
- Let `BodySubscriber`/custom publishers perform cleanup per contract.
- Do not return buffer/file leases to pools while another callback still uses them.
- Record cancellation reason and cleanup duration.
- Distinguish cancellation requested from actual request execution/resource termination.

If a callback is parsing a response or writing a file, that callback must cooperate with cancellation. `CompletableFuture` cancellation does not automatically halt arbitrary custom work submitted to another executor.

## 13. Graceful Shutdown: Proper Stopping Order

HTTP client shutdown should proceed in an ordered sequence:

~~~mermaid
flowchart TD
    A[Service receives shutdown signal] --> B[Close admission: reject new requests]
    B --> C[Wait for in-flight requests within grace period]
    C --> D{Drained?}
    D -->|Yes| E[Close owned response bodies and streams]
    D -->|No| F[Cancel requests past deadline]
    F --> G[Await cleanup acknowledgement]
    G --> E
    E --> H[Shutdown HttpClient]
    H --> I[Await client termination]
    I --> J[Shutdown app-owned executor]
    J --> K[Await executor termination]
    K --> L[Release connection/runtime resources]
~~~

A practical sequence:

1. Mark the component as closing and reject new requests.
2. Stop producers/schedulers generating new requests.
3. Wait for in-flight requests to finish within a grace period.
4. Cancel remaining requests once the deadline expires per policy.
5. Close response bodies/streams still owned by the component.
6. Shut down `HttpClient` if supported by the JDK/API.
7. Await client termination.
8. Shut down component-owned executors once the client no longer needs them.
9. Await executor termination; if timed out, call `shutdownNow` and log unfinished tasks.
10. Report actual shutdown status; never claim a clean shutdown if tasks/resources remain.

If an executor is shared with other components, only the executor's owner may shut it down. One HTTP client consumer must not stop a shared executor just because its own client closed.

## 14. Java HttpClient Lifecycle API by JDK Version

The Java `HttpClient` lifecycle API changed across JDK versions.

| JDK | Public Lifecycle API |
|---|---|
| JDK 11–20 | No `close`/`shutdown`/`awaitTermination` lifecycle API on `HttpClient` |
| JDK 21 and above | `HttpClient` provides `shutdown()`, `shutdownNow()`, `awaitTermination()`, `isTerminated()`, and `close()` |

### 14.1. JDK 21 and Above

Starting in JDK 21, `HttpClient` supports `AutoCloseable` and lifecycle methods:

- **`shutdown()`:** stops accepting new requests and lets already-submitted requests continue.
- **`shutdownNow()`:** best-effort request to stop running activities and cease processing waiting tasks.
- **`awaitTermination(Duration)`:** waits for client termination up to a time limit.
- **`isTerminated()`:** checks whether the client has terminated.
- **`close()`:** initiates orderly shutdown and awaits termination per API contract.

Example:

~~~java
client.shutdown();

if (!client.awaitTermination(Duration.ofSeconds(10))) {
    client.shutdownNow();

    if (!client.awaitTermination(Duration.ofSeconds(5))) {
        recordClientShutdownTimeout();
    }
}
~~~

Never call `shutdown` before stopping application-layer admission. If code continues submitting new requests, those requests may be rejected.

`close()` is convenient when an owner closes the client via `try-with-resources`, yet understand `close` can wait on already-submitted requests. Set a service-level shutdown grace period and time `close()` to fit within the overall deadline.

### 14.2. JDK 11–20

These versions lack a public `HttpClient` `shutdown`/`close` lifecycle API like JDK 21+. Applications must:

- Stop creating new requests.
- Track and await in-flight `CompletableFuture`s.
- Cancel remaining requests by deadline.
- Consume/close response bodies.
- Shut down application-supplied, application-owned executors.
- Never rely on GC or daemon threads to manage lifecycles for the application.

Internal implementations may use daemon threads, yet that is not a contract to ignore resource ownership. Never use reflection or internal APIs to locate and stop selector threads.

## 15. Managing Executors During Shutdown

An executor should be shut down after the component stops submitting tasks and the client no longer needs it to complete requests/callbacks.

For a dedicated executor serving only one client:

1. Stop accepting new requests.
2. Drain/cancel requests.
3. Wait for `HttpClient` to finish.
4. Call `executor.shutdown()`.
5. Wait on `executor.awaitTermination()`.
6. If the grace period expires, call `shutdownNow()`.
7. Record uncooperative tasks.

Executor shutdown example:

~~~java
httpExecutor.shutdown();

if (!httpExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
    List<Runnable> neverStarted = httpExecutor.shutdownNow();
    recordTasksNotStarted(neverStarted.size());

    if (!httpExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
        recordExecutorShutdownTimeout();
    }
}
~~~

These steps apply to application-owned executors. Never apply them to the common pool, shared executors, or framework-managed executors when the current component lacks shutdown authority.

If the executor is a shared resource, the component merely stops submitting tasks and releases its reference/registration. The runtime owner shuts down the executor once all consumers have drained.

### 15.1. Do Not Shut Down the Executor Too Early

Calling `executor.shutdown()` before in-flight requests finish can prevent the client from submitting tasks needed for response processing or completion. Exact behavior depends on implementation and contract, yet the safe order is draining the client first and stopping its executor afterward.

With framework event loops, do not close an event-loop group while other channels/clients still use it. Shared event loops need an owner at the runtime or application bootstrap level.

## 16. Example of an Owner Managing Both HttpClient and Executor

The example below requires JDK 21+ to use the `HttpClient` lifecycle API. The executor is created specifically for this owner, so the owner is responsible for shutting it down.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

final class PartnerHttpRuntime implements AutoCloseable {
    private final ExecutorService executor =
        Executors.newFixedThreadPool(8);

    private final HttpClient client =
        HttpClient.newBuilder()
            .executor(executor)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    HttpClient client() {
        return client;
    }

    @Override
    public void close() throws InterruptedException {
        client.shutdown();

        boolean clientStopped =
            client.awaitTermination(Duration.ofSeconds(10));

        if (!clientStopped) {
            client.shutdownNow();
            client.awaitTermination(Duration.ofSeconds(5));
        }

        executor.shutdown();

        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

This example illustrates simple ownership: the same owner creates both the client and the executor, so the owner closes both. In production, add `InterruptedException` handling, logging/metrics on termination timeouts, and policies for unstopped tasks.

If the executor is shared, do not store it as an owned field like this. Inject the executor from a higher-level owner and let that owner decide when to shut down.

## 17. Framework Event Loops: Shutdown per Framework Owner

### 17.1. Netty

Netty clients may use an `EventLoopGroup` to handle channel I/O. The component creating the group must shut it down gracefully once no channels/clients remain using it. A client merely borrowing a shared `EventLoopGroup` must not shut the group down itself.

Graceful shutdown gives active channels time to close, stops new tasks, and awaits event-loop completion. Never block an event-loop thread awaiting shutdown of that same group; invoke lifecycle methods from a management thread.

### 17.2. Reactor Netty

Reactor Netty has connection providers and loop resources. When using global/shared resources, do not dispose them from an individual service consumer. When creating a dedicated `ConnectionProvider` or `LoopResources`, the owner component must dispose of them once no requests and streams remain.

Distinguish connection pool disposal from event-loop disposal. The two resources have different lifecycles and can be shared at different scopes.

### 17.3. Vert.x

Vert.x `WebClient` typically uses a `Vertx` instance and shared event loops. Closing one `WebClient` does not mean closing the entire `Vertx` instance if multiple components share it. The owner of the `Vertx` runtime is responsible for closing it after consumers stop.

Exact method names and semantics vary across framework versions. Use the exact API of your project's version; ownership rules and never blocking the event loop remain unchanged.

## 18. Connection Pools and Client Shutdown

HTTP clients may retain persistent connections for reuse. During shutdown:

- Reject new requests.
- Let running requests finish or cancel by deadline.
- Complete/close response bodies and streams.
- Close connections/runtime resources per the client's lifecycle API.
- Do not assume the pool exposes a public API to close individual sockets manually.
- Do not manually close physical sockets managed by the client pool.

With HTTP/1.1, one connection typically handles one exchange at a time per implementation/pooling. HTTP/2 can multiplex multiple streams over one connection. An open connection may still carry active streams; drain streams before shutting down if graceful completion is desired.

If the server supports graceful close/`GOAWAY`, the client/framework can use protocol-specific behavior. Never send raw TCP closes while the client library still manages exchanges, as doing so can corrupt in-flight response reads.

## 19. Observing Executors, Event Loops, and Request Lifecycles

Collect metrics at both the request and runtime layers:

| Metric | Meaning |
|---|---|
| `http_requests_in_flight` | Requests currently being processed |
| `http_request_duration` | End-to-end request duration |
| `http_connect_duration` | Time to establish a connection |
| `http_response_headers_duration` | Time until response headers arrive |
| `http_body_consume_duration` | Time spent consuming the response body |
| `http_request_timeout_total` | Request timeouts |
| `http_request_cancel_total` | Cancelled requests |
| `http_response_body_open` | Body streams handed to callers yet unclosed |
| `http_client_shutdown_duration` | Time spent draining/shutting down the client |
| `executor_active_threads` | Actively running workers |
| `executor_queue_depth` | Waiting tasks |
| `executor_rejected_total` | Rejected tasks |
| `executor_task_duration` | Task execution time |
| `event_loop_blocked_duration` | Time event loop was blocked, if exposed by framework |
| `connection_pool_active` | Physical connections in use |
| `connection_pool_idle` | Idle pooled connections |
| `connection_pool_pending` | Callers waiting for connections |

Standard Java `HttpClient` lacks a complete public API to read all connection pool or internal selector metrics. Instrument at the application layer, application-owned executors, JFR, network telemetry, or choose clients/frameworks with suitable metric integrations.

Never create metric labels using full URLs, query strings, request IDs, connection IDs, or remote ephemeral ports. Use bounded labels such as dependency, route template, method, status class, and client name.

### 19.1. Distinguishing Queue Wait from Network Latency

Slow requests can stem from:

- Waiting for executor workers.
- Waiting on the connection pool.
- DNS/connect/TLS.
- Remote server processing.
- Slow response bodies.
- Callbacks parsing or writing files.
- Blocked event loops.

Looking only at total request latency is insufficient. Record timestamps or spans for each phase to see which resource is held and where waits happen.

### 19.2. JFR and Thread Dumps

JFR helps observe thread execution, socket I/O, blocking, and CPU samples. Thread dumps reveal blocked callbacks, workers waiting on `Future`s, or event-loop threads running work that should not block.

Capture multiple snapshots over time to separate normal waits from stuck tasks. Never rely on internal JDK `HttpClient` thread names as a stable contract.

## 20. Procedure for Investigating an HTTP Client That Fails to Shut Down

When a service fails to exit or retains sockets after shutdown:

1. Identify which component created the `HttpClient` and executor.
2. Verify the component stopped admission and producers.
3. Count in-flight requests and incomplete `Future`s.
4. Check for open response bodies/streams.
5. Inspect executor queues, active threads, and rejected tasks.
6. Capture thread dumps to find blocking callbacks, `Future.get`/`join`, or untimed I/O.
7. Check connection pools, HTTP/2 streams, and request deadlines.
8. Check whether the JDK version provides a lifecycle API.
9. Identify whether the client uses the default executor, a custom executor, or a shared executor.
10. Drain/cancel requests by deadline, then shut down resources per ownership.
11. Confirm client/executor termination and that FD/socket counts drop back to baseline.

If the executor already shut down yet the client still has unfinished requests, check whether the executor stopped too early or requests are blocking in response bodies. If the client has terminated yet the service remains alive, search for other threads/resources instead of trying to stop internal threads.

## 21. Common Mistakes

- **Creating an `HttpClient` per request:** forfeits connection reuse and increases thread/socket churn.
- **Calling the executor an event loop:** application executors and internal selectors have distinct roles.
- **Assuming a custom executor handles all socket I/O:** Java `HttpClient` still maintains internal I/O machinery.
- **Failing to manage application-created executors:** workers can outlive the component.
- **Shutting down a shared executor from one consumer:** disrupts other components.
- **Shutting down the executor before draining the client:** in-flight requests/callbacks lose workers to complete.
- **Blocking an event-loop thread:** stalls many channels simultaneously.
- **Using a single worker for callbacks then joining dependent requests on the same pool:** risks starvation/deadlock.
- **Using fixed thread pools with unbounded queues:** backlogs retain many request contexts on the heap.
- **Failing to specify an executor for heavy callbacks:** work may run on completion threads or an unsuitable default async facility.
- **Treating `HttpRequest.timeout` as a deadline for all post-response work:** body streams can be consumed after the response object returns.
- **Abandoning `InputStream`/`Stream` response bodies:** connections and resources remain held.
- **Materializing large bodies into `byte[]`/`String`:** drives up heap and GC pressure.
- **Cancelling `CompletableFuture` and assuming the server stopped:** client-side cancellation does not roll back requests already at the server.
- **Using JDK 21 shutdown APIs on older runtimes:** lifecycle APIs do not exist in JDK 11–20.
- **Locating and killing selector threads:** implementation-dependent and can break the client.
- **Closing shared event-loop groups:** breaks other active clients.
- **Waiting on shutdown without a deadline:** one uncooperative task can hang shutdown indefinitely.

## 22. HTTP Client Lifecycle Management Checklist

- [ ] Create `HttpClient` in an owner component and reuse it across many requests.
- [ ] Give each client a clear owner and appropriate configuration scope.
- [ ] Distinguish internal selectors, application executors, and framework event loops.
- [ ] If configuring an executor, define who creates and shuts it down.
- [ ] Never block event loops or callback threads needed for request progress.
- [ ] Use async composition instead of `join`/`get` inside callbacks.
- [ ] Offload CPU/blocking business work to a separate executor.
- [ ] Bound queues/concurrency and handle executor rejections.
- [ ] Set connect timeouts, request timeouts, and overall deadlines.
- [ ] Consume or close every response body/stream.
- [ ] Do not hold request body source files after the publisher finishes.
- [ ] Stop admission and producers before shutting down the client.
- [ ] Drain in-flight requests within a grace period.
- [ ] Cancel remaining requests and await cleanup acknowledgement.
- [ ] Use `HttpClient` shutdown/close APIs on JDK 21+.
- [ ] On JDK 11–20, manage `Future`s/bodies/executors via application lifecycle.
- [ ] Shut down only executors/event-loop groups owned by the component.
- [ ] Close executors after the client no longer needs them.
- [ ] Monitor in-flight requests, executor queues, open bodies, and shutdown duration.
- [ ] Test shutdown with slow requests, streaming bodies, blocking callbacks, and cancellation.

## 23. Practical Principles

- `HttpClient` is a long-lived resource owner; create it once per configuration and reuse it.
- Java `HttpClient`'s internal selector/I/O machinery differs from the executor configured on the builder.
- Custom executors serve async/dependent tasks per contract; they do not replace the entire event loop.
- Framework event loops must execute short, non-blocking callbacks.
- Streaming response bodies must be closed by consumers; large bodies should stream instead of materializing completely.
- Heavy or blocking callbacks require a dedicated executor with capacity limits and metrics.
- Request timeouts, connect timeouts, and overall deadlines cover different intervals.
- Cancellation is a stop request; await task and resource cleanup per actual lifecycle.
- JDK 21+ provides lifecycle APIs for `HttpClient`; JDK 11–20 require managing requests, bodies, and executors via application ownership.
- Shut down in order: stop admission, drain/cancel requests, close bodies, shut down client, await termination, then shut down application-owned executors.
- Never close shared executors or event-loop groups from a single consumer.
- Verify shutdown via in-flight counts, executor termination, body cleanup, and socket/FD baselines.

Managing HTTP client executors, event loops, and shutdown means managing the lifecycle of multiple interconnected resources. By properly separating I/O selectors, executors, connection pools, and response bodies, defining owners, and draining requests before stopping workers, services can terminate cleanly without dropping responses, holding sockets, or leaving threads running past the shutdown deadline.
