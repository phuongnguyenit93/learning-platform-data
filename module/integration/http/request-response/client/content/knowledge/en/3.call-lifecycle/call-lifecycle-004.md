# Relationship Between Application, Thread Pools, Event Loops, and Connection Pools

An HTTP client is not just a method for sending a request and reading a response. When an application concurrently calls dozens or thousands of external services, each call traverses multiple resource layers: where the application accepts work, the threads executing code, the I/O processing mechanism, the queue waiting for a connection, and the actual network connection. Understanding the relationship between these layers helps design integrations that **do not stall threads, do not exhaust connections, place timeouts in the right spots, and identify the cause of slowdowns**.

This article belongs to the **Call Lifecycle** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It places JDK `HttpClient`, Spring `RestClient`, and `WebClient` into a unified operational picture: from URIs, headers, methods, responses, and authentication to timeouts, retries, connection pooling, observability, and network failure testing. The focus is on **who executes what, which resource is busy, and what happens when many calls run concurrently**.

## 1. A Concrete Scenario

Suppose an order service calls `GET https://inventory.example/api/stocks?sku=SKU-42` to check inventory before confirming an order. During peak hours, the application receives 200 requests/second; each request must call the inventory service.

An ideal call takes 100 ms, yet occasionally the inventory service takes 2 seconds to respond. At that point, the important questions are not just "did the server return 200?" but also:

- Does the order-processing thread have to stand around waiting for the entire 2 seconds?
- Which thread reads data arriving from the socket?
- If only 30 HTTP connections are available, where are the 200 calls waiting?
- When queues grow long, which timeout takes effect, and who closes or reuses the connection?
- If retries occur, how much new work is generated and could it amplify overload?

There is no single answer across all libraries. You must determine the **blocking vs. non-blocking model**, the HTTP transport in use, and your application's own resource-limiting policies.

## 2. Distinguishing Five Commonly Confused Concepts

| Component | Function | What Is Actually Bounded | Example When Saturated |
| --- | --- | --- | --- |
| Application / request handler | Accepts work, orchestrates business logic, invokes HTTP client | Incoming rate, concurrent calls, deadline | Orders queue up before even calling inventory |
| Thread / thread pool | Runs Java code; with blocking calls, a thread may wait on I/O | Execution threads, executor queue, CPU/memory | No free threads left to process new requests |
| Event loop | Runs non-blocking I/O tasks and short callbacks for many sockets | CPU time of an event-loop thread, callback latency | One long-running callback slows down many connections |
| Connection pool | Holds and reuses physical/logical connections to the target service | Connection count, connection leases, acquire queue | Calls have started but cannot obtain a connection |
| OS and target server | DNS, TCP/TLS, sockets, receiving and processing requests | File descriptors, ports, network resources, server capacity | Connections refused, TLS errors, or 503 responses |

**A thread is not a connection.** A blocking thread usually waits on one call at a time, whereas an HTTP/2 connection can carry multiple concurrent streams; with non-blocking I/O, one event-loop thread can manage a great many connections. Conversely, a connection pool of 50 connections does not mean the system owns 50 threads.

**An event loop is also not synonymous with a general-purpose thread pool.** An event loop is an I/O event-processing loop, usually running on a fixed or relatively small group of threads. A thread pool for business tasks may be a separate executor. Some HTTP transports do not use event loops the way Reactor Netty does; therefore, do not impose the exact same detailed diagram onto every `HttpClient`.

## 3. Viewing the Lifecycle from Two Angles: Work and Resources

An HTTP request typically goes through the following logical stages:

~~~mermaid
flowchart TD
    A["Application receives work"] --> B["Check deadline, input, token"]
    B --> C["Build URI, method, headers, body"]
    C --> D["Allowed to execute call?"]
    D -->|Yes| E["Request connection from HTTP transport"]
    D -->|Overloaded| X["Reject early or fallback"]
    E --> F{"Suitable connection?"}
    F -->|Yes| G["Use existing connection"]
    F -->|No, quota remaining| H["DNS / TCP / TLS; create connection"]
    F -->|Quota exhausted| I["Wait for acquire in bounded queue"]
    I --> F
    G --> J["Send request and receive response"]
    H --> J
    J --> K["Read status/headers/body, decode"]
    K --> L["Return result or error to application"]
    L --> M["Return or close connection based on state"]
~~~

This diagram is a **conceptual model**, not a claim that every transport has the exact same queues or implementation order. For example, HTTP/2 can allocate a stream on an already open connection, and a response can be streamed rather than reading the entire body at once.

When diagnosing an issue, answer two independent questions:

1. **Where is the work running?** On the application's request-handling thread, a worker executor, an event loop, or a dedicated executor for blocking tasks?
2. **Which resource is the work waiting on?** Sitting in an executor queue, waiting for a concurrency permit, waiting for the connection pool, waiting on DNS/TCP/TLS, waiting for the first byte, or reading the body?

Looking only at a total duration of 2 seconds will not distinguish these cases.

## 4. Blocking Calls: Application Thread Held While Waiting

In a Spring MVC architecture with `RestClient`, for example:

~~~java
// Illustration: restClient is already configured and reused.
StockDto stock = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .retrieve()
        .body(StockDto.class);

// Calling thread resumes after receiving a response or exception.
if (stock != null && stock.available() > 0) {
    // Continue business flow.
}
~~~

The call `body(StockDto.class)` has synchronous semantics: the calling thread waits for the result. If this is a servlet request handler, the request-handling thread remains busy/waiting until the call finishes. The underlying HTTP engine may handle sockets using its own mechanism, yet **the caller still waits**.

~~~mermaid
sequenceDiagram
    participant U as Incoming HTTP request
    participant T as Application worker thread
    participant P as Connection pool
    participant S as Inventory service
    U->>T: Receive order request
    T->>P: Request connection
    Note over T: Caller blocked during call
    P-->>T: Grant connection or report timeout
    T->>S: GET /api/stocks
    S-->>T: HTTP response
    T->>P: Complete and return eligible connection
    T-->>U: Return business result
~~~

In the diagram, arrows are simplified to focus on thread state; actual network operations pass through the HTTP transport.

If 100 concurrent requests are all waiting on inventory, up to roughly 100 caller threads can be tied up in a one-blocking-thread-per-request model. With a 100-thread pool, incoming requests may queue even though CPU is underutilized. This is **thread starvation due to waiting on I/O**, not necessarily CPU overload.

**Key takeaways:**

- Increasing the thread count only increases capacity to hold more waiting work; it does not make the inventory service respond faster.
- Spawning a new thread per request does not replace concurrency limits or timeouts.
- With Java 21+, virtual threads can reduce application-side blocking overhead when used in the right model, yet you still must limit calls to the server and limit connections. Virtual threads do not make a connection pool infinite.

## 5. Non-Blocking Calls: Event Loop Handles I/O, Result Arrives Later

`WebClient` is commonly paired with Reactor Netty in Spring WebFlux applications. Once a pipeline is **subscribed**, I/O can be processed asynchronously; the caller thread does not need to wait on the server to proceed with other work. Socket events and short callbacks are executed on the transport's event-loop threads.

~~~java
// Illustration in an application using a configured WebClient.
Mono<StockDto> stock = webClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .retrieve()
        .bodyToMono(StockDto.class);

// Return Mono to the WebFlux layer so the framework subscribes.
return stock.map(value -> new StockView(value.sku(), value.available()));
~~~

`Mono` describes a computation that may emit a result in the future; creating a `Mono` does not mean a request has been sent. In normal reactive flows, subscription triggers the pipeline. Do not manually call `subscribe()` and discard the handle in a controller if the framework needs to manage errors, cancellation, and the response.

~~~mermaid
sequenceDiagram
    participant A as WebFlux application
    participant E as Event loop
    participant P as Connection pool
    participant S as Inventory service
    A->>E: Subscribe HTTP pipeline
    E->>P: Acquire connection
    P-->>E: Connection/stream ready
    E->>S: Send request
    Note over A: No need to hold caller thread waiting for network
    Note over E: Can serve other sockets
    S-->>E: Response data arrives
    E->>A: Emit onNext/onComplete or onError signal
    A-->>A: Continue processing pipeline
~~~

This **does not mean there are no threads**. Code that builds requests, processes responses, decodes data, and runs callbacks all requires CPU and executes on some thread. The difference is not tying up a thread solely to sit idle waiting for a socket to return data.

### Why Must You Not Block the Event Loop?

The following example is a design flaw when executed directly on an event-loop thread:

~~~java
// DO NOT place this blocking operation inside an event-loop callback.
return webClient.get()
        .uri("/api/stocks?sku=SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .map(stock -> legacyDatabaseCall(stock)); // Synchronous JDBC, can block
~~~

If `legacyDatabaseCall` blocks on JDBC for 1 second, the thread running that callback cannot service other sockets in time. Many unrelated calls sharing the same event loop suffer even though they have nothing to do with the database.

When a blocking API is unavoidable, isolate it on an appropriate, bounded scheduler:

~~~java
return webClient.get()
        .uri("/api/stocks?sku=SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .flatMap(stock -> Mono.fromCallable(() -> legacyDatabaseCall(stock))
                .subscribeOn(Schedulers.boundedElastic()));
~~~

`Schedulers.boundedElastic()` is intended for blocking work that needs to be offloaded from the event loop; it is **not an infinite resource**. When blocking work exceeds its limits, queues also form there. Better in the long run is using a genuinely asynchronous driver if the architecture and dependencies allow.

**Warning:** calling `block()`, `Thread.sleep()`, synchronous file I/O, or heavy CPU work directly inside an event-loop callback can cause cascading slowdowns; `block()` on a Reactor thread marked non-blocking may even be rejected by the library with an exception. Using `WebClient` inside an MVC app with `block()` still ties up the caller thread under that usage pattern.

## 6. A Diagram Comparing Four Sources of Limits

~~~mermaid
flowchart LR
    subgraph APP["Application layer"]
        IN["Incoming requests"]
        LIMIT["In-flight limit / bulkhead"]
        WORK["Executor / caller threads"]
        IN --> LIMIT --> WORK
    end
    subgraph HTTP["HTTP client / transport"]
        ACQ["Acquire queue"]
        POOL["Connection pool"]
        LOOP["Event loops if transport uses non-blocking I/O"]
        ACQ --> POOL
        LOOP <--> POOL
    end
    WORK -->|"blocking send or async registration"| ACQ
    POOL --> NET["TCP/TLS → Target service"]
~~~

Components here may exist across different implementation layers. The diagram's goal is to distinguish **where work is held**, **where callbacks run**, and **where sockets are kept**, rather than implying one arrow equals one thread or one connection.

Specifically, a system can have **multiple queues at once**:

| Queue / Waiting Area | Usually Located At | Symptom | How to Control |
| --- | --- | --- | --- |
| Work queue | Executor or request-receiving server | Large queue depth, shortage of worker threads | Bound queue and admission; return controlled overload errors |
| Concurrency permit wait | Semaphore, bulkhead, rate limiter | In-flight hits ceiling even if pool still has connections | Bound call concurrency, allocate quota per dependency |
| Connection acquire wait | HTTP connection provider | Pending acquire increases, acquire timeouts | Right-size pool, bound pending queue, optimize server latency |
| Response wait | Socket/transport after sending request | High active connections, rising response latency | Response timeout, deadline, backpressure |
| Worker wait for blocking tasks | Bounded elastic / worker executor | Scheduler saturated, tasks wait long | Reduce blocking, bound and isolate work |

A timeout on one queue **does not automatically** cover other queues. Design an end-to-end operation deadline starting from when the application receives the work, including time before HTTP transmission even begins.

## 7. How Does a Connection Pool Work?

When calling the same origin repeatedly, an HTTP client can reuse established connections to avoid repeating DNS/TCP/TLS. "Origin" in HTTP typically means **scheme, host, and port**; exact grouping policies also depend on transport, proxy, and TLS settings.

Basic lifecycle of a connection:

1. Client requests a matching connection/stream.
2. If a connection is still healthy and able to serve, the client can reuse it.
3. If none is available and the pool has not reached its limit, the transport can open a new connection; DNS, TCP, and TLS add startup latency.
4. If the pool is at its limit, the request may wait in an acquire queue or be rejected, depending on policy.
5. Once the response is consumed and the exchange ends, the transport decides whether to keep the connection for reuse or close it on error, age limit, server close request, etc.

With HTTP/1.1, each connection typically handles one in-flight request waiting for a response at a time in common usage (excluding HTTP pipelining). With HTTP/2, one connection can **multiplex** multiple requests across streams, though it remains bounded by concurrent stream limits, flow control, and server capacity. Hence, you cannot conclude "pool of 30 connections = max 30 HTTP requests" across all protocols.

**Difference between a pool and a cache:** a connection pool retains communication resources for reuse; it does not cache JSON results. An open connection does not mean an old response can be reused for a new request.

### Example Pool Limits with Reactor Netty

Here is an illustrative configuration for `WebClient` using **Reactor Netty**. Numbers must be measured and tuned to actual load:

~~~java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory")
        .maxConnections(30)
        .pendingAcquireMaxCount(60)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

In this example:

- `maxConnections(30)` limits the number of connections scoped per the provider's mechanism, **not setting 30 event-loop threads**.
- `pendingAcquireMaxCount(60)` caps the number of waiting acquire requests; it is not the number of HTTP requests allowed to queue at every layer.
- `pendingAcquireTimeout(500 ms)` caps wait time to acquire a connection; distinct from response wait time.
- `CONNECT_TIMEOUT_MILLIS` caps the connect phase; `responseTimeout` is response wait time per Reactor Netty semantics.

In a real application, create and share the provider/client with bean lifecycle, and close/dispose application-owned resources on shutdown. If using Spring's resource management, avoid manually closing shared resources still used by other components. Pool limits may be applied per destination group; do not infer total application-wide connections from a single example number.

### What About JDK HttpClient and RestClient?

- **JDK `HttpClient`:** reusing one instance enables connection reuse; the implementation manages I/O and connections internally. The standard public API does not expose the same `maxConnections/pendingAcquire` knobs as Reactor Netty's `ConnectionProvider`. When an explicit quota per dependency is needed, enforce a semaphore/bulkhead at the application level and manage permit wait times separately.
- **Spring `RestClient`:** this is a synchronous client API; pooling, connection timeout, and read timeout behavior depend on the configured `ClientHttpRequestFactory`/HTTP engine (such as JDK or Apache HttpClient). Looking solely at `RestClient.create(...)` cannot tell you the exact pool limits.
- **Spring `WebClient`:** this is a reactive API that can use different connectors; the event-loop and pooling behavior in the example above is specific to **Reactor Netty**, not an immutable property of every `WebClient`.

## 8. When Do Thread Pools, Event Loops, and Connection Pools Become Bottlenecks?

A useful approximation in steady state is **Little's Law**:

\[
L \approx \lambda \times W
\]

Where `L` is the average number of work items in the system, `λ` is the arrival rate (requests/second), and `W` is the time each work item spends in the system (seconds). This relates average quantities—it is not a direct formula for picking exact thread or connection counts.

Suppose each application request triggers exactly one inventory call with no caching:

| Scenario | Call Rate | Average Duration | Approximate Calls in System |
| --- | ---: | ---: | ---: |
| Normal | 200/s | 0.10 s | 20 |
| Inventory starts slowing down | 200/s | 0.50 s | 100 |
| Inventory severely slow | 200/s | 2.00 s | 400 |

If the system continues receiving 200 calls per second while inventory slows down, concurrent and waiting work grows sharply. In a blocking architecture, many caller threads can become tied up. In a reactive architecture, fewer I/O threads can handle more sockets, **yet in-flight requests, memory, queues, and pressure on the inventory service still increase**.

If an HTTP/1.1 pool allows only 30 requests actively transmitting at once while the application generates 100 concurrent requests, roughly 70 requests may have to wait (assuming the transport queues and other conditions are equal). Raising the pool from 30 to 300 is not guaranteed to solve the problem: the inventory service may only handle a low concurrency efficiently and will return 429/503 when flooded.

**Set two distinct limits:** transport-level connection limits and application-level per-dependency/endpoint in-flight limits. In reactive systems, you can limit how many inner publishers are subscribed concurrently:

~~~java
// skus: list of SKUs; webClient is reused.
Flux<StockDto> stocks = Flux.fromIterable(skus)
        .flatMap(sku -> webClient.get()
                        .uri(builder -> builder.path("/api/stocks")
                                .queryParam("sku", sku)
                                .build())
                        .retrieve()
                        .bodyToMono(StockDto.class),
                20); // Maximum 20 active inner publishers in this pipeline.
~~~

The parameter `20` bounds only **this pipeline**. If 50 incoming requests each spin up a pipeline with concurrency 20, total concurrency can still be high. Overall limits require a shared dependency-level control (bulkhead, limiter, or admission control). Avoid using a blocking semaphore directly on an event loop because waiting on the semaphore itself causes stalls.

## 9. Where Do Timeouts Sit in the Lifecycle?

There is no single "HTTP timeout" that automatically covers every phase across every library.

~~~text
Receive request
   |
   +-- [1] Wait for executor / concurrency permit
   |
   +-- [2] Wait to acquire connection / HTTP/2 stream
   |
   +-- [3] DNS, TCP, TLS
   |
   +-- [4] Send request
   |
   +-- [5] Wait for response headers / read response body
   |
   +-- [6] Parse, validate data, business processing
   |
   v
Return result or error
~~~

| Limit | Prevents | Notes |
| --- | --- | --- |
| Executor/admission timeout | Waiting too long for work to be accepted | Usually managed by the application itself |
| Pending acquire timeout | Waiting too long for a pool connection | Requires transport support; does not replace connect timeout |
| Connect timeout | Hanging during connection setup | Does not cover pool waiting or response waiting |
| Response/read timeout | Service failing to deliver data in time | Exact semantics (first byte, per-read, full response) depend on HTTP engine |
| Request timeout | A single request taking too long to send/receive | Exact scope depends on client/handler |
| End-to-end deadline | Entire operation, including all attempts, exceeding SLA | Must account for queues, backoff, retries, parsing, and fallbacks |

Suppose the application must return a result within 3 seconds. If it sits in the executor queue for 1 second, waits on the pool for 800 ms, performs HTTP transfer for 1.5 seconds, and parses for 200 ms, the total is **3.5 seconds**, even though each individual phase stayed under a 2-second timeout. The overall deadline must be propagated and checked from the business entry point rather than resetting the clock for each phase.

**On cancellation:** `CompletableFuture.cancel(...)`, canceling a `Mono`, or hitting a timeout can stop part of the client-side work and help release resources depending on the implementation, yet **does not guarantee the server has not received or processed the request**. For state-mutating POSTs, retrying after cancellation/timeout is safe only when idempotency or status lookup is designed in.

## 10. Same JDK HttpClient, Different Lifecycles for Two Calling Styles

### Synchronous: Caller Waits for Result

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example/api/stocks?sku=SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

// Blocks the calling thread until a response or error arrives.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

### Asynchronous: Returns a Future, Completes Later

~~~java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> decoded = future.thenApply(response -> {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Inventory HTTP " + response.statusCode());
    }
    return response.body();
});

// Calling layer composes or consumes the future; do not call join() immediately
// on an event-loop thread or a thread that must serve many requests.
~~~

Both patterns use the **same HTTP client**. `sendAsync` does not force the caller to wait synchronously for `HttpResponse`; however, completion stages also need an execution thread. `thenApply` may run on the thread completing the future or a participating completion thread, so avoid long blocking work there. If heavy computation is needed, use `thenApplyAsync(..., executor)` with an appropriately bounded executor.

Do not infer from `sendAsync` that the JDK provides the exact same Reactor Netty event loop or the same connection pool limits. They are **two APIs with different implementations and configuration points**.

## 11. Retries, Callbacks, and Load Amplification Risk

When a service is slow, unconditional retries create extra requests right when the system is short on resources. Example:

~~~text
100 business requests in progress
     x 1 call per request = 100 HTTP attempts
     x up to 3 attempts   = potentially up to 300 HTTP attempts
~~~

That is the maximum total attempts if all are retried; **it does not mean 300 concurrent attempts always occur at once**. Concurrency depends on retry timing, delay/backoff, pool, and admission control. Still, retries can increase queues, acquire counts, and overall latency.

Apply recovery policies aligned with the lifecycle:

1. Cap total attempts, overall deadline, and in-flight requests.
2. Retry only transient error categories permitted by the contract, such as certain 429/502/503/504 responses and eligible network errors.
3. For retries that may occur concurrently, use capped exponential backoff with jitter; honor valid `Retry-After` headers when budget remains.
4. Do not retry side-effecting POSTs by default when the prior outcome is unknown; use `Idempotency-Key` if supported by the server or a reconciliation mechanism.
5. Count both the initial attempt and additional attempts in metrics; verify whether retries are adding pressure to the pool or event loop.

A circuit breaker can fail fast when a dependency errors repeatedly; a bulkhead isolates impact from other business flows. They complement—but do not replace—timeouts, idempotency contracts, or load limits.

## 12. Observing and Isolating Bottlenecks

When a user reports "fetching inventory took 5 seconds," a metric like `http_client_duration=5s` is not enough. Track the following data groups:

| Layer | Metrics / Signals | Question Answered |
| --- | --- | --- |
| Application | RPS, requests in-flight, deadline exceeded, input wait time | Is the application accepting too much work? |
| Thread pool | Active threads, queue depth, rejected tasks, queue wait time | Are caller/worker threads scarce? |
| Event loop | Event-loop scheduling delay, blocked-thread warnings, per-thread CPU | Are callbacks blocking the event loop? |
| Connection provider | Active/idle connections, pending acquire, acquire timeouts | Are calls waiting on the pool or the server? |
| HTTP | Status 2xx/4xx/5xx, connect errors, TLS errors, time-to-first-byte, body duration | Which phase of the response is slow? |
| Recovery policy | Attempts/request, retry count, backoff, circuit-breaker state | Are retries amplifying errors? |
| Business | End-to-end deadline, final success rate, uncertain-outcome errors | What did the user actually experience? |

Metric labels should use dependency name, method, route template, status class, and exception class. Avoid using SKU, user ID, tokens, or URLs with sensitive queries as high-cardinality labels. Logs and distributed traces can record controlled correlation/trace IDs, per-attempt duration, and failure stage, while **never logging bearer tokens, cookies, or bodies containing secrets**.

An illustrative trace:

~~~text
checkout.accept                  0–2800 ms
  inventory.admission            0– 100 ms
  inventory.pool_acquire       100– 600 ms
  inventory.http attempt=1     600–1700 ms  -> 503
  inventory.backoff           1700–1900 ms
  inventory.http attempt=2    1900–2700 ms  -> 200
  inventory.decode            2700–2800 ms
~~~

In this example, enlarging the pool could shave off 500 ms of acquire wait **if** the server has spare capacity; conversely, it could increase the 503 rate. Traces must be paired with load and dependency health metrics before tuning.

### Diagnosing from Symptoms

| Symptom | Priority Hypothesis | Verification Check |
| --- | --- | --- |
| Low CPU yet servlet threads always saturated | Blocking I/O holding caller threads | Thread dump, dependency wait time |
| Widespread slow responses, rising event-loop lag | Blocking/CPU-heavy code on event loop | Blocked-thread warning, profiler, stack trace |
| High pending acquire, connections at cap | Pool too small for in-flight load or server too slow | Pool metrics, request duration, server capacity |
| 429/503 increases after enlarging pool | Pushing too much load upstream | Compare throughput, concurrency, retries, status |
| App deadline exceeded yet per-request timeout didn't fire | Waiting in queues/phases not covered by request timeout | Phase-by-phase trace, enforce end-to-end deadline |
| Duplicate POST creations after timeout | Retrying when server processing state is unknown | Audit idempotency key, request ID, and server data |

## 13. Testing Behavior Under Load and Network Faults

A mock server with controllable latency is a good start; for real connection-pool/event-loop tests, run integration tests over an actual HTTP transport. Keep **policy tests** separate from **capacity tests**.

| Test Case | Simulation | What Must Be Proven |
| --- | --- | --- |
| 20 concurrent GETs, fast server | 200 after 20 ms | Accurate data, no abnormal pool wait |
| Slow server response | 200 after 2 seconds | Blocking holds caller; reactive does not block event loop |
| Full connection pool | Small pool quota, many concurrent GETs | Bounded pending queue and acquire timeouts/rejections recorded |
| Saturated executor | Small worker pool, bounded queue | No unbounded queue; app rejects early in a controlled manner |
| Blocked event loop | Inject blocking API inside test callback | Lag detected; offloading blocking work to proper scheduler improves latency |
| DNS/TCP/TLS failure | Invalid address, closed port, wrong test cert | Correctly classifies error per stage; does not disable TLS verification |
| Read timeout | Server accepts request but sends no body | Client stops on time; does not hold connection/scheduler indefinitely |
| HTTP/2 multiplexing | Multiple streams on one connection when both sides support it | Do not assume every request always needs a separate TCP connection |
| Retry on upstream 503 | 503, 503, 200 | Bounded attempts; deadline and backoff honored |
| Lost POST response | Server processes POST then drops connection | No duplicate side effects when retrying per contract |
| Client canceled | Cancel future/subscription mid-flight | Client-side resources released; unknown server outcome handled |

To make tests meaningful, measure **end-to-end business duration, active threads, pending acquire, active connections, and event-loop lag** simultaneously, rather than asserting status alone. Set load and time caps before running so a test does not accidentally congest a shared environment.

## 14. Lab Exercise: Deciding Limits and Pinpointing Slowdowns

**Assignment.** Build an `InventoryGateway` for 2 endpoints:

- `GET /api/stocks?sku=...`: inventory lookup, bounded retries allowed.
- `POST /api/reservations`: stock reservation, side-effecting, must have an idempotency or reconciliation strategy.

Implement both branches or choose the branch matching your application:

1. **Spring MVC + RestClient:** pinpoint where caller threads wait; configure the HTTP engine with timeouts and pooling as needed; cap in-flight requests to avoid exhausting servlet threads.
2. **Spring WebFlux + WebClient/Reactor Netty:** configure bounded pool, pending acquire timeout, connect/response timeouts; return `Mono` to the framework, never call `block()` on the event loop; if an external blocking API must be used, isolate it on a bounded scheduler.

For both branches, create a mock server supporting 200, 429, 503, slow responses, and dropped connections. Step up concurrency incrementally and record the table:

| Test Run | Concurrent Requests | Active Threads | Active Connections | Pending Acquire | p95 Latency | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast server | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Slow server | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Pool saturated | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |
| Timeout/retry | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* |

**Completion criteria:** explain the cause of every measured row, pinpoint which layer calls are waiting at, choose justified changes, and verify no deadline breaches or duplicate side effects occur. Never use "increase maxConnections" or "increase thread pool" as an automatic answer.

### Self-Check

1. Why do 100 asynchronous requests not necessarily need 100 threads, yet can still overload a connection pool?
2. Does an executor with 200 threads and a pool of 20 HTTP/1.1 connections mean at most 200 parallel calls to the same server?
3. If `WebClient` is used with `block()` inside Spring MVC, is the caller thread freed while waiting on the network?
4. Why is `pendingAcquireTimeout` different from `connectTimeout` and response timeout?
5. When event-loop lag increases while overall host CPU is low, what callback code should you inspect?
6. Why can adding retries on upstream 503 put heavier load on both the thread pool and the connection pool?
7. Why can enlarging a connection pool cause the target service to return more 429/503 responses?
8. After a POST times out, does canceling the subscription prove the server did not create the reservation?

**Key takeaway:** the application decides *when to call and how much work to admit*; the thread pool decides *which code gets a thread to run*; the event loop coordinates *non-blocking I/O events*; the connection pool manages *connections to the target service*. Designing a reliable HTTP client means coordinating all four layers alongside timeouts, backpressure, security, and observability—not merely choosing a library with convenient request syntax.
