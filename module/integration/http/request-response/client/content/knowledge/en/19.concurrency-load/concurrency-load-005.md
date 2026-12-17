# Thread Limits, Connection Limits, and In-Flight Request Limits Are Independent

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, building a reliable HTTP client requires sending accurate URIs, methods, headers, and bodies; handling authentication, response/error classification, timeouts, retries, connection management, and testing abnormal network conditions. Under concurrent load, three distinct questions are often collapsed into one: **how many threads does the app have?**, **how many HTTP connections does the transport hold?**, and **how many logical requests are currently unfinished?**

This lesson belongs to the **Concurrency and Load** chapter and focuses on **independently bounding threads, connections, and in-flight requests**. The three limits interact, yet **they are not equivalent**. One HTTP/2 connection can carry many concurrent streams; one slow HTTP/1.1 request can occupy a connection while threads queue behind it; a reactive WebClient can hold thousands of waiting requests on just a handful of event-loop threads. Raising thread or connection counts without an in-flight limit merely shifts load problems from one bottleneck to another.

Examples use Java 17+, JDK `HttpClient`, Apache HttpClient 5, Spring `RestClient`/`WebClient`, Reactor Netty, OkHttp 4.x, and Resilience4j 2.x for illustration. Version-dependent APIs must be verified against your project build. The URL `https://api.partner.example` is illustrative only, not a real endpoint.

> **Principle:** **Thread limits** control execution capacity and concurrent blocking work; **connection limits** control transport resources; **in-flight limits** control how many logical calls are admitted or awaiting completion. Stable behavior under load requires tuning **all three budgets**, plus bounded queues, deadlines, retry policies, and per-upstream isolation.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish worker threads, event loops, TCP/TLS connections, HTTP/2 streams, queued tasks, and in-flight HTTP requests.
2. Explain why `maxThreads=100`, `maxConnections=20`, and `maxConcurrentCalls=10` are three non-interchangeable parameters.
3. Approximate average concurrency from throughput and latency using **Little's Law**, while recognizing the formula's limits.
4. Understand when threads wait on pools, wait on I/O, run CPU work, and when reactive I/O needs no thread per request.
5. Configure Apache HttpClient 5 connection limits and lease timeouts separately from Java executors and semaphores.
6. Configure Reactor Netty `ConnectionProvider` separately from `flatMap(..., concurrency)` or reactive bulkheads.
7. Avoid mistaking OkHttp `ConnectionPool` for a hard cap on active calls or assuming `Dispatcher` governs all synchronous calls.
8. Wrap JDK `HttpClient` with semaphores or concurrency limiters that follow proper lifecycles.
9. Choose bounded queues, fail-fast policies, timeouts, and in-flight limits per **logical dependency**.
10. Write loopback HTTP server tests proving one hanging request causes the next to be gated despite available threads, while an isolated upstream remains healthy.
11. Read pool leased/available/pending metrics, executor active/queue counts, in-flight calls, and HTTP/2 streams to pinpoint bottlenecks.
12. Detect retry storms, leaked response bodies, cancellations failing to release permits, and multi-replica scaling pitfalls.

## 2. Three limit types and the resources they protect

| Limit | Unit | Question answered | Example | Does not guarantee by itself |
| --- | --- | --- | --- | --- |
| **Thread limit** | OS/platform threads or executor concurrency | How many tasks can run/block on threads simultaneously? | Executor with 16 worker threads | Does not cap connections if async calls exist; does not cap reactive in-flight requests |
| **Connection limit** | TCP/TLS connections or pool connection slots per engine/route | How many network connections can remain open/pooled? | Apache HC5 `maxConnTotal=24` | Does not equal request count with HTTP/2 multiplexing; does not cap queued logical tasks |
| **In-flight request limit** | Unfinished logical calls (concurrency permits) | At most how many calls to an upstream are admitted? | Semaphore or Bulkhead with 12 permits | Does not cap sockets if one call triggers multiple exchanges/connections |
| **Queue bound** | Waiting tasks | How many callers may wait for a slot before rejection? | `ArrayBlockingQueue<>(20)` | Does not bound wait duration without a deadline |
| **Rate limit** | Attempts per unit time | At most how many requests/second reach downstream? | 100 requests/s | Does not keep in-flight counts low if calls run slowly |
| **Business deadline** | Time across whole workflow | How long before the caller stops waiting/retrying? | 3 seconds | Does not prove the server rolled back on expiration |

**In-flight request count** can be measured at multiple boundaries. Here, an *in-flight logical call* is a call admitted by the limiter that has not yet finished at the chosen boundary (e.g., **receiving and completing the response body**). If permits are released as soon as response headers arrive, a slow download can hold connections/streams outside the in-flight count. Always define **start and end boundaries** before measuring or capping.

### 2.1. What resources does a single HTTP call consume?

~~~mermaid
flowchart TD
    A["Task created / request enters app"] --> B["Executor queue"]
    B --> C["Worker thread or reactive subscription"]
    C --> D["Acquire in-flight permit"]
    D --> E["Wait for connection/stream from HTTP transport"]
    E --> F["DNS/TCP/TLS or reuse connection"]
    F --> G["Send request, wait for headers/body"]
    G --> H["Decode/consume response"]
    H --> I["Release permit, free body/connection"]
    D -- "No permit" --> J["Reject / bounded wait"]
    E -- "Pool acquire timeout" --> K["Fail-fast / classify error"]
~~~

This ordering is conceptual. In reactive systems, subscription and permit acquisition can happen **before** any dedicated thread is held. In blocking systems, a worker thread sits blocked while waiting for a connection from the pool.

### 2.2. Threads are not connections

A thread can:

- Execute CPU code before sending any request.
- Block waiting on a semaphore or queue.
- Block waiting for a connection from the pool.
- Wait for a response on an acquired connection.
- Over time, process many sequential requests.

A connection can:

- Sit idle in the pool with **no** thread blocked on it.
- Serve one HTTP/1.1 request/response at a time in standard usage.
- Serve **many HTTP/2 streams** concurrently.
- Stay pinned by an unclosed/unconsumed response body.
- Be reused across many sequential logical requests.

Therefore, never equate `threads = connections = in-flight requests`.

### 2.3. A connection is not one request

In HTTP/1.1, one connection generally serves one active request/response; 20 active connections roughly bound concurrency **at that transport layer**. Still, there are requests **waiting on the pool**, queued tasks, retries, and redirects.

In HTTP/2, many streams share one TCP connection. A client configured with one or a few connections can still run many HTTP requests concurrently. Concurrent stream capacity depends on server `SETTINGS_MAX_CONCURRENT_STREAMS`, flow control, and HTTP engine behavior; connection count **is not** a hard cap on request concurrency.

### 2.4. One thread can drive many requests

Spring WebFlux / Reactor Netty uses **event-loop threads** performing non-blocking I/O across many connections and subscriptions. A handful of event loops can serve huge numbers of requests; that **does not mean** you can skip limits on in-flight work, pending queues, or body memory.

Conversely, a worker-per-request blocking app ties up one platform thread per waiting call. Raising thread counts lets more tasks wait, yet also raises heap/stack usage, context switching, and load pushed downstream.

## 3. Three illustrative numbers: 16 threads, 8 connections, 40 in-flight calls

Suppose a synchronous service configures:

- Executor: max **16 worker threads**.
- HTTP/1.1 pool: max **8 connections** to Orders.
- Concurrency gate: max **40 permitted logical calls**, including pool wait time.
- Executor queue: max **100 tasks** waiting for a worker.

Possible runtime state:

1. 8 threads hold 8 HTTP connections waiting for responses.
2. The other 8 threads are **waiting on the pool for a connection**, not yet executing HTTP exchanges.
3. 24 in-flight permits remain unused because **no worker threads** are available to run them.
4. Up to 100 tasks back up in the executor queue if the upstream slows.
5. Continued submissions fill the executor queue and trigger rejections.

Setting `maxInFlight=40` **does not create 40 threads** and does not turn 8 HTTP/1.1 connections into 40 active sockets. It merely places an **independent ceiling** on logical operations inside the gate. A gate limit slightly higher than transport connections can allow small bounded waiting, yet setting it too high degrades p99 latency and memory.

In reverse: a reactive WebClient has **8 event-loop threads**, a provider capped at **16 connections**, and an HTTP/2 upstream. 100 subscriptions can easily be in flight via multiplexed streams on one connection without needing 100 Java threads. To enforce **at most 20 logical calls to Payments**, you need an explicit in-flight limiter/bulkhead.

## 4. Thread pools, executor queues, and request admission

In synchronous apps, an executor manages **threads executing tasks**, typically via worker counts and task queues. Not every JVM thread lives inside your declared executor: HTTP engines, DNS resolvers, event loops, schedulers, servlet containers, and GC have separate threads.

### 4.1. The Executors.newFixedThreadPool trap

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService workers = Executors.newFixedThreadPool(16);
~~~

`newFixedThreadPool(16)` caps **worker threads** at roughly 16, yet uses an **unbounded queue** in standard implementations. If an upstream stalls while thousands of tasks are submitted, the queue grows dramatically, driving up latency, heap pressure, and shutdown delays.

**Conclusion:** "max threads = 16" **does not mean** "at most 16 requests processing/waiting", because tasks accumulate in the queue.

### 4.2. Bounded ThreadPoolExecutor

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,                           // corePoolSize
        8,                           // maximumPoolSize
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(24), // bounded queue
        new ThreadPoolExecutor.AbortPolicy());

try {
    executor.execute(() -> callOrdersService());
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    // Return explicit overload error; never retry infinitely immediately.
}
~~~

`callOrdersService()` is an illustrative app method. A queue cap of 24 does not guarantee at most 32 network calls system-wide: other callers might invoke the client, or one task might spawn multiple calls. To cap **total in-flight calls per upstream**, place the limiter at the **HTTP call boundary**, not merely on one producer executor.

Avoid defaulting to `CallerRunsPolicy` unless you intentionally want caller threads executing tasks; it can block event-loop or inbound request threads and propagate overload backward.

### 4.3. Per-upstream vs. shared executors?

- **Shared executor:** fewer idle threads and simpler management, but slow upstream A can starve worker threads needed by B.
- **Dedicated executors:** protect worker budgets for critical upstreams, at the cost of higher total threads and memory.
- **Per-upstream semaphore over a shared executor:** bounds downstream in-flight calls, though tasks blocked waiting on permits still hold worker threads. Acquire admission early, fail fast, or use bounded async queues.
- **Reactive WebClient:** never create a blocking-per-request executor just for HTTP; prefer non-blocking pipelines with proper bulkheads.

Separating executors does not isolate connection pools; both still share CPU, process memory, file descriptors, and network interfaces.

## 5. In-flight limits as business protection per upstream

An **in-flight permit** represents authorization to keep one logical HTTP operation open. It prevents a slow upstream from receiving more calls than it can sustain, regardless of sockets or threads configured elsewhere.

Example:

- Orders GET: max 12 logical in-flight calls.
- Payments POST: max 8 logical in-flight calls.
- Documents streaming: max 3 in-flight streams.

If Documents holds three long downloads, Orders still retains its 12-permit budget. **Never share one semaphore** when the goal is isolating one upstream from exhausting another's slots.

### 5.1. Semaphore for blocking HTTP calls

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class InFlightGate {
    private final Semaphore permits;

    public InFlightGate(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent must be > 0");
        }
        // Fair=true reduces starvation across waiting threads,
        // though it may introduce throughput overhead.
        this.permits = new Semaphore(maxConcurrent, true);
    }

    public <T> T execute(Callable<T> operation) throws Exception {
        if (!permits.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException(
                    "Upstream in-flight limit reached");
        }

        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

Reuse one `InFlightGate` per downstream rather than instantiating one per call:

~~~java
InFlightGate ordersGate = new InFlightGate(12);
InFlightGate paymentsGate = new InFlightGate(8);

String json = ordersGate.execute(() ->
        ordersRestClient.get()
                .uri("/v1/orders/{id}", "A-42")
                .retrieve()
                .body(String.class));
~~~

`ordersRestClient` is a configured `RestClient` bean at the transport layer. The gate wraps the entire `retrieve().body(...)`; for small JSON payloads, when the method returns, the response is decoded per API semantics. If returning a raw stream to callers, **never** release the permit early: the stream still holds HTTP resources.

**Never call blocking `tryAcquire` on a Reactor Netty event loop.** This helper is strictly for synchronous calls on threads allowed to block.

### 5.2. Acquiring permits before vs. after queueing

If permits are acquired **after** a task enters a thread pool and then blocks 150 ms, waiting tasks can exhaust worker threads just sitting at the gate. Acquiring **before** submitting rejects early, provided rejected or cancelled tasks always release their permits before execution.

There is no single universal placement. Prioritize:

1. One explicit admission boundary.
2. Bounded wait or fail-fast behavior.
3. Releasing each permit **exactly once** across completion, error, and cancellation.
4. Never holding permits while sitting in a deep queue, unless policy intentionally counts queued items against concurrency.
5. Using a battle-tested bulkhead library when facing complex race conditions.

### 5.3. One retry can emit multiple physical requests

If `operation.call()` wraps Resilience4j `Retry` or Feign `Retryer`, **one permit** can allow **multiple sequential HTTP attempts**. The gate bounds open **logical operations**, not physical attempts per second. Add a retry budget and rate limiter at the right layer and measure actual wire requests.

If a transport issues concurrent calls from one logical call (fan-out, hedging), one permit likewise is not a hard cap on physical requests.

## 6. HTTP/1.1 vs. HTTP/2: why connection counts limit requests differently

### 6.1. HTTP/1.1

In typical client usage, one HTTP/1.1 connection handles one active exchange and returns to the pool once the response body is consumed or closed. Given a pool max of 8 connections and 20 concurrent callers:

- At most ~8 HTTP/1.1 exchanges use connections simultaneously on that route.
- Remaining calls **wait on the pool**, holding threads if using a blocking client.
- If the pool's pending queue is unbounded, waiting tasks continue piling up.
- Unclosed bodies keep leased connections from returning to the pool even after headers arrive.

### 6.2. HTTP/2

HTTP/2 multiplexes multiple streams over a single connection. Therefore:

- `maxConnections=1` **does not mean** only one request is in flight.
- Concurrent streams are bounded by protocol settings and client implementation, not merely connection caps.
- Flow control lets one stream impact latency/memory of sibling streams on the same TCP socket.
- Cancelling a stream sends `RST_STREAM`; it never rolls back a completed business transaction on the server.
- Providers may open multiple connections depending on behavior/capacity; inspect your engine and version.

Thus, "at most 10 concurrent calls to Payments" is expressed by an **in-flight gate of 10**, not by setting "HTTP/2 connections = 10".

### 6.3. HTTP keep-alive and idle connections

Idle connections consume sockets/file descriptors without representing active requests. Conversely, if 100 GETs multiplex across a few HTTP/2 connections, in-flight concurrency can be huge despite a tiny socket count.

A dashboard reading "pool active connections = 3" never proves a dependency is handling only three concurrent requests.

## 7. Apache HttpClient 5: independent connection manager and thread pools

Apache HttpClient 5 classic includes a connection manager for HTTP connections, yet **imposes no shared worker thread limit across callers**. If 100 application threads call `CloseableHttpClient.execute(...)`, excess callers wait on the pool.

### 7.1. Creating a bounded connection pool

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(12)
                .setMaxConnPerRoute(8)
                .build();

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(config)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// Apache classic bounds connections; it does not limit how many
// Java threads may concurrently attempt apache.execute(...).
~~~

**Meaning:**

- `setMaxConnTotal(12)` caps total connections inside **this manager**, not across all HTTP clients in the JVM.
- `setMaxConnPerRoute(8)` caps connections per route in the manager, rather than reserving "8 dedicated slots" per upstream.
- `setConnectionRequestTimeout(300ms)` caps wait time to lease a connection from the pool, **distinct from TCP connect timeout**.
- `setResponseTimeout(3s)` bounds response waiting per Apache implementation, not a deadline across retries.
- `disableAutomaticRetries()` keeps retry budgets under application control instead of hidden transport retries.
- `disableRedirectHandling()` prevents following cross-origin `Location` redirects outside security policy.

When setting TCP connect timeouts in Apache HttpClient 5, use the connection configuration or request factory API matching your **minor version**. Never assume `connectionRequestTimeout` bounds TCP connect time.

### 7.2. Reading pool statistics

~~~java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();

System.out.printf(
        "pool leased=%d available=%d pending=%d max=%d%n",
        leased, available, pending, max);
~~~

Seeing `leased=8, pending=30` indicates connection contention. Increasing `maxConnPerRoute` may help if the upstream has spare capacity, or **push additional load onto an already slow upstream**. Always inspect response latency, threads, pending waits, and retry amplification before changing limits.

### 7.3. Wiring into Spring RestClient

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient ordersRestClient = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// Pool manager is a shared resource; close on application shutdown.
~~~

Spring `RestClient` neither limits caller threads nor enforces a global bean-wide in-flight gate. To cap Orders at 10 concurrent calls, wrap HTTP methods in `InFlightGate` or a Bulkhead **in addition** to pool sizing.

### 7.4. Two RestClients do not imply two pools

If two `RestClient`s share one `HttpComponentsClientHttpRequestFactory` / `CloseableHttpClient` and manager, they **share the same connection budget**. When Payments holds connections, Orders can suffer from the shared `maxTotal`. To isolate upstreams, configure **dedicated managers** and separate in-flight limiters per logical service.

Conversely, creating a new manager **per request** is an anti-pattern that destroys connection reuse, spikes TCP/TLS handshakes and file descriptors, and risks leaks. Share pools per dependency across the application lifecycle.

## 8. Reactor Netty ConnectionProvider is not a global request limiter

Spring `WebClient` on Reactor Netty uses `ConnectionProvider` to manage connections and pending-acquire queues.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider ordersProvider =
        ConnectionProvider.builder("orders")
                .maxConnections(12)
                .pendingAcquireMaxCount(24)
                .pendingAcquireTimeout(Duration.ofMillis(400))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();

HttpClient ordersHttp = HttpClient.create(ordersProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(3));
~~~

Explanation:

- `maxConnections(12)` generally applies **per remote address/route pool** inside the provider—not necessarily 12 sockets total across all remote hosts.
- `pendingAcquireMaxCount(24)` caps pending connection acquisitions for that pool, **not a global WebClient request queue**.
- `pendingAcquireTimeout(400ms)` caps connection wait time, not response timeout.
- `maxIdleTime` manages idle connection eviction, not logical operation counts.
- `CONNECT_TIMEOUT_MILLIS` bounds TCP connection establishment.
- `responseTimeout` bounds response I/O waits per Reactor Netty semantics, not full retry workflows.

With HTTP/2 multiplexing, active connections and active requests diverge further. When WebClient calls multiple downstream addresses, inspect per-destination pools and add a **concurrency bulkhead per logical dependency**.

### 8.1. Attaching the provider to WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(ordersHttp))
        .build();

// ordersProvider is disposed on application shutdown;
// NEVER dispose after every subscription or request.
~~~

Instantiating a new `WebClient` **does not guarantee** a separate pool: multiple clients can still share connectors, providers, or global Reactor Netty resources. When isolation is needed, inject dedicated providers and verify via metrics or tests.

### 8.2. flatMap(..., concurrency) limits only **one pipeline**

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<OrderView> results = Flux.range(1, 100)
        .flatMap(i ->
                ordersWebClient.get()
                        .uri("/v1/orders/{id}", "A-" + i)
                        .retrieve()
                        .bodyToMono(OrderView.class),
                8); // At most 8 concurrent inner subscriptions in this pipeline.
~~~

The `8` in `flatMap` bounds **concurrently subscribed inner publishers in that Flux**, **not** a hard JVM-wide max of 8 HTTP requests. Running 20 identical pipelines concurrently can yield up to ~160 inner subscriptions (depending on speed/termination) before counting retries or fan-out.

**Never mistake `parallel(8)` or `publishOn(...)` for a global HTTP connection/request limiter.** They control scheduling/parallel rails, not system-wide physical requests.

### 8.3. Reactive Bulkhead for global in-flight calls

With Resilience4j Reactor integration, apply a semaphore bulkhead operator:

~~~java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import reactor.core.publisher.Mono;

Bulkhead ordersBulkhead = Bulkhead.of(
        "orders-http",
        BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build());

Mono<OrderView> limited = ordersWebClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class)
        .transformDeferred(BulkheadOperator.of(ordersBulkhead));
~~~

This requires compatible versions of `resilience4j-bulkhead` and `resilience4j-reactor`. `maxWaitDuration(Duration.ZERO)` fails fast when permits run out, avoiding blocking Reactor event loops.

Difference from `flatMap(..., 8)`:

- `flatMap` limits **per stream/pipeline**.
- `ordersBulkhead` is a **shared instance per logical dependency**, governing multiple pipelines/subscriptions.
- Creating `Bulkhead.of(...)` **per request** enforces no shared cap; reuse the same bean/instance.
- Permits must release on complete, error, and cancel per implementation; test cancellation and streaming to ensure zero leaks.
- Infinite streaming publishers hold permits for their lifetime; assign dedicated bulkheads to streaming traffic.

### 8.4. Never call blocking Semaphore.acquire on an event loop

A synchronous `Semaphore.acquire()` on a Reactor Netty thread blocks the event loop and stalls unrelated requests. If bridging blocking APIs is unavoidable, use proper bounded schedulers/boundaries and bound permit queues.

In reactive code, favor bulkhead operators or non-blocking, cancellation-aware admission controllers with bounded pending queues. Never hand-roll `doFinally(permits::release)` without proving acquisition occurred exactly once per subscription; races can over-release or leak on unsubscribed paths.

## 9. OkHttp: Dispatcher and ConnectionPool serve different roles

OkHttp has two commonly confused settings:

| OkHttp component | What it configures/limits | What it is not |
| --- | --- | --- |
| `ConnectionPool(maxIdleConnections, keepAliveDuration, ...)` | **Idle connections retained** and keep-alive duration | Hard cap on active HTTP connections |
| `Dispatcher.setMaxRequests(n)` | Asynchronous calls executing concurrently via Dispatcher | Hard cap on running synchronous `Call.execute()` calls |
| `Dispatcher.setMaxRequestsPerHost(n)` | Async concurrency per host per Dispatcher rules | Guaranteed isolated quota per logical upstream sharing a hostname |
| `Call.timeout()/callTimeout` | Duration for a single Call | Overall deadline across multiple retried Calls |
| App semaphore / bulkhead | In-flight logical operations | Hard socket cap if fan-out or redirects occur |

### 9.1. Configuring the async dispatcher

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(24);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient ordersClient = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .connectionPool(
                new ConnectionPool(5, 5, TimeUnit.MINUTES))
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

`ConnectionPool(5, ...)` **does not** cap active sockets at 5; it caps retained **idle** sockets. `Dispatcher.maxRequests` governs async `enqueue()` calls. With synchronous `Call.execute()`, Dispatcher tracks running synchronous calls, yet its async scheduling queues **do not automatically queue synchronous callers the same way**. Add a separate bulkhead to enforce a hard sync in-flight cap.

### 9.2. newBuilder does not isolate by default

~~~java
OkHttpClient base = new OkHttpClient.Builder().build();
OkHttpClient another = base.newBuilder().build();
~~~

In standard OkHttp, `newBuilder()` **shares the connection pool and dispatcher** with the parent client unless explicitly replaced. Two objects do not equal two separate budgets. To isolate logical upstreams, use `new OkHttpClient.Builder()` or assign explicit `new Dispatcher()` and `new ConnectionPool()` instances per group alongside per-upstream bulkheads.

### 9.3. Synchronous and asynchronous Calls have different lifecycles

~~~java
import okhttp3.Call;
import okhttp3.Request;
import okhttp3.Response;

// Synchronous: caller thread blocks until execute() returns.
Request req = new Request.Builder()
        .url("https://orders.partner.example/v1/orders/A-42")
        .get()
        .build();

try (Response res = ordersClient.newCall(req).execute()) {
    if (!res.isSuccessful()) {
        throw new IllegalStateException("HTTP " + res.code());
    }
    // Read response body in scope and close Response.
}

// With enqueue(Callback), no dedicated worker thread stays blocked
// waiting for all socket I/O as synchronous execute() does.
~~~

With async `enqueue`, consume and close the response properly inside the callback. A Dispatcher cap of 8 requests per host **never proves** a timed-out POST was not processed by the server; business state still requires idempotency and reconciliation.

## 10. JDK HttpClient: no Apache-style public maxConnPerRoute knob

JDK `java.net.http.HttpClient` reuses connections per client instance, exposes `send`/`sendAsync`, and accepts an optional executor. Java 17 **provides no standard public methods** like `setMaxConnTotal`/`setMaxConnPerRoute` as in Apache's pooling manager to express socket limits.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient orders = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Never assume "`HttpClient.Builder.executor(...)` = HTTP request limit". The executor runs client async tasks per JDK implementation; connection reuse, HTTP/2 streams, and in-flight subscriptions are separate concerns. When hard concurrency budgets are required, enforce application-level admission control and test against your target JDK version.

### 10.1. Bounding blocking send with a Semaphore

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

InFlightGate ordersGate = new InFlightGate(10);

String body = ordersGate.execute(() -> {
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://orders.partner.example/v1/orders/A-42"))
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

    HttpResponse<String> response = orders.send(
            request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }
    return response.body();
});
~~~

A blocking `send` call holds the caller thread even when HTTP/2 multiplexes beneath. `HttpRequest.timeout(...)` bounds one request—it **does not bound** a workflow retrying three requests in sequence.

### 10.2. With sendAsync, never release the permit upon receiving the Future

Anti-pattern:

~~~java
permits.acquire();
try {
    return orders.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
} finally {
    permits.release(); // WRONG: HTTP request may still be in flight.
}
~~~

This anti-pattern snippet assumes `permits` and `request` exist. `sendAsync` usually returns a `CompletableFuture` immediately before the HTTP exchange finishes; the permit must remain held **until actual completion, error, or cancellation**, matching the real lifecycle.

Hand-rolling an async limiter requires handling races across acquisition, subscription, future completion, cancellation, and release-once guarantees. Using bounded concurrency APIs or battle-tested bulkhead libraries is less error-prone. `whenComplete((result,error) -> release())` can be part of a solution, yet you must still handle futures **cancelled before transport stops** and open body streams.

### 10.3. Do Java 21+ virtual threads change the fundamentals?

Virtual threads run many **blocking tasks** with lower platform-thread overhead in many scenarios. However:

- They **do not** reduce upstream connection counts.
- They **do not** provide automatic concurrency admission or bulkheads.
- They **do not** prevent HTTP/2 stream or memory growth.
- They **do not** make POST retries safe.
- Max in-flight caps, bounded queues/deadlines, and resource budgets are still required.

Main examples here target Java 17 and do not require virtual-thread APIs standardized in Java 21.

## 11. Load modeling: throughput, latency, and concurrency

**Little's Law** for a stable system:

\[
L = \lambda W
\]

Where:

- `L`: average number of operations in the system.
- `λ`: average throughput (operations/second).
- `W`: average time an operation stays within the measured boundary (seconds).

Example: Orders receives **80 calls/second**, averaging **250 ms** from permit acquisition through response body completion:

\[
L \approx 80 \times 0{,}25 = 20 \text{ in-flight calls}
\]

If Orders slows to **2 seconds** at the same 80 calls/second:

\[
L \approx 80 \times 2 = 160
\]

With a bulkhead max of 24, the system **refuses to admit 160 concurrent operations into the protected region**. Excess calls either wait in a bounded queue or fail fast. That is the purpose of backpressure/admission control: **protecting resources by refusing work that cannot finish within deadline**.

### 11.1. Do not treat Little's Law as exact pool sizing

The formula describes **steady-state averages**—not p99 concurrency, traffic bursts, long tails, or optimal HTTP connection counts. Also account for:

- Arrival bursts and queue buildup rates.
- p50/p95/p99 latency, connection hold times, and body streaming.
- Retry amplification.
- HTTP/1.1 vs. HTTP/2 multiplexing.
- Replica counts and downstream quotas.
- Time waiting on pools vs. server processing time.
- Cache hit rates and multi-call fan-out per logical request.

Never plug `λ × p99_latency` directly as a definitive p99 concurrency predictor. Measure real concurrent in-flight counts via metrics and load tests.

### 11.2. Reviewing a combined capacity example

One instance configures:

| Upstream | Max logical in-flight | HTTP/1.1 connections | Queue cap | Goal |
| --- | ---: | ---: | ---: | --- |
| Orders | 16 | 12 | 16 | Fast lookups |
| Payments | 8 | 8 | 8 | Writes, tight timeouts |
| Documents | 3 | 4 | 3 | Long-lived streaming |
| **Local config total** | **27** | **24** | **27** | Excludes threads/system resources |

Numbers are **illustrative**. Running 20 replicas yields an upper bound of roughly **480** connection slots (20 × 24) across these pools alone under heavy load, excluding other connections. **Per-instance limits are not global limits.**

A downstream allowing 100 cluster-wide connections requires budgets coordinated across replicas or adjusting replica counts and caps. Never raise `maxConnections` blindly across every pod while an upstream is overloaded.

## 12. When adding threads makes things worse

Scenario:

1. Upstream Payments normally responds in 100 ms.
2. During an incident, latency jumps to 5 seconds.
3. 200 worker threads call `RestClient.post(...)` simultaneously.
4. The connection pool has only 20 slots; 180 threads wait on pool acquisition or other queues.
5. Callers time out and retry; queues lengthen further.
6. CPU climbs from context switching, stack/heap usage, logging, and backoffs while upstream throughput stays flat.

**Increasing threads from 200 to 500** does not cure Payments slowness. It simply lets **more requests pile up and time out**, worsening tail latency and load amplification.

Better steps:

- Cap Payments in-flight calls, bound queues, and fail fast.
- Set proper connect, response, and pool acquire timeouts.
- Enforce an overall logical operation deadline.
- Apply conditional retries with backoff/jitter and idempotency.
- Use circuit breakers / rate limiters when upstream emits 429/503 or stays slow.
- Keep separate pools for Orders so Payments cannot starve other paths.
- Reduce fan-out, add caching, or batch where contracts permit.

### 12.1. Raising connections also carries risk

If a downstream tolerates 50 concurrent requests, raising the pool from 20 to 200 may boost throughput in some cases, or push the upstream into overload and open circuits. Measure upstream saturation, server processing time, and queue time—never assume "high pool pending" always means "add more sockets".

With HTTP/2, adding connections also fails when the real bottleneck is server concurrent stream limits, flow control, or application-level concurrency.

### 12.2. Raising in-flight permits is not automatically helpful

When response times climb because the downstream is already saturated, raising in-flight permits just lets more requests stall together, breach deadlines, and trigger retry storms. Use load tests and metrics to find the stable throughput plateau and pick a **limit with headroom** rather than "as high as possible".

## 13. Isolation per logical upstream: preventing noisy neighbors

If Orders and Payments share an unclassified executor/pool/gate, slow Payments can cause Orders calls to time out or be rejected even when the Orders server is completely healthy.

~~~mermaid
flowchart TD
    A["Integration application"] --> G["Per-downstream gateway/admission"]
    G --> O["Orders: gate 16, pool 12"]
    G --> P["Payments: gate 8, pool 8"]
    G --> D["Documents: gate 3, pool 4"]
    O --> OS["Orders API"]
    P --> PS["Payments API"]
    D --> DS["Documents API"]
    PS -. "slow / retries" .-> P
    P -. "cannot exhaust Orders gate" .-> O
~~~

**A logical upstream does not always equal a hostname.** For example, `https://api.example/v1/orders` and `/v1/reports/export` share a host yet have vastly different load profiles. Per-route connection limits may **not distinguish paths**; to isolate business workloads, create separate pools/gates or traffic-class bulkheads.

A connection provider can also split by remote address; with service discovery returning multiple addresses, one provider may manage multiple sub-pools. Thus transport-level per-route caps are not a global in-flight cap for a logical service.

### 13.1. Resources that remain shared

Even with dedicated pools and gates, the app may still share:

- CPU, JVM heap, and GC.
- File descriptors, ephemeral ports, NAT, proxies, and network interfaces.
- Shared event-loop threads or common executors.
- DNS resolvers and TLS handshake resources.
- Database pools, caches, and metrics/logging pipelines.
- Shared upstream gateways or account-wide rate limits.

Pool/gate isolation is therefore a **bulkhead**, not an absolute guarantee that upstream A can never affect B. Test shared bottlenecks under load and keep capacity reserves.

## 14. Queues: both length bounds and time bounds matter

Suppose a bulkhead allows 8 in-flight calls with a **queue of 10,000** tasks. When the upstream slows, requests back up in the queue; callers exceed their SLAs before ever running, while the app still retains task objects, bodies, and traces. Deep queues simply **shift overload into heap pressure and latency**.

Enforce all of the following:

1. **Queue length bound:** maximum waiting requests.
2. **Queue wait timeout:** maximum time waiting for a slot.
3. **Request / business deadline:** once dequeued, does enough budget remain to call upstream?
4. **Cancellation removal:** if the caller disconnects, is the waiting task removed from the queue?
5. **Priority / fairness policy:** prevent batch/downloads from starving critical requests.
6. **Rejection semantics:** report overload cleanly instead of silently retrying infinitely.

### 14.1. Fail-fast is not "system crash"

When the system cannot serve another request within its deadline, early rejection is **reliable behavior**. For example, return an internal contract-aligned 503/429 for read-only APIs with safe retry/backoff hints where appropriate. For payment POSTs that may already have been sent, distinguish "rejected by gate **before sending**" from "sent but client lost the response".

Never map both cases to the same exception; one is safer to evaluate for retry, while the other carries an unknown side effect.

## 15. Layered timeouts—never collapse them into one

| Timeout / deadline | Measured from when? | Example | Key point |
| --- | --- | --- | --- |
| Queue wait | Task waiting on executor/bulkhead | Bounded task queue + timer | Expiring **before sending** is local overload |
| Gate acquire | Waiting for semaphore permit | `tryAcquire(150ms)` | Blocks thread; never use on event loops |
| Pool acquire | Waiting for HTTP connection | Apache `connectionRequestTimeout`, Netty `pendingAcquireTimeout` | Distinct from TCP connect timeout |
| TCP connect | Opening new connection | JDK `connectTimeout`, Netty `CONNECT_TIMEOUT_MILLIS` | Skipped when reusing pooled connections |
| TLS handshake | Establishing TLS session | Connector/SSL config | Never blindly retry certificate errors |
| Response / read | Waiting for response/chunks | Apache `responseTimeout`, OkHttp `readTimeout` | Not an overall deadline |
| Per-call | Single HTTP call | JDK `HttpRequest.timeout`, OkHttp `callTimeout` | Multiple retries mean multiple calls |
| Business deadline | Full orchestration | Service-level time budget | Covers retries, backoff, and queue waits |

An app with `readTimeout=5s` and three retries can span **over 15 seconds**. An inbound request timeout can fire while the downstream server keeps running. **Client-side timeouts/cancellation are not server rollbacks.**

To measure elapsed time in the JVM, use monotonic `System.nanoTime()`, never wall-clock time which can jump. When propagating deadlines across services, validate headers/sources, handle clock skew, and never let untrusted clients demand infinite waits.

## 16. Request bodies and resource release affect in-flight counts

When is a request "finished" so its permit can be released? It depends on the API and body handling:

| API | Appropriate completion point | Trap |
| --- | --- | --- |
| JDK `BodyHandlers.ofString` | Body fully received/read as String | Large bodies can fill heap |
| JDK `BodyHandlers.ofInputStream` | Caller finishes reading or closes stream | Releasing permit when `send` returns is too early |
| Apache `execute(request, handler)` | Response handler processes/closes body | Unclosed raw response streams hold connections |
| Spring RestClient `retrieve().body(DTO)` | DTO decoded and response closed | Custom `exchange` exposes its own stream lifecycle |
| Spring WebClient `bodyToMono(DTO)` | Publisher completes/errors/cancels | Unreleased raw `DataBuffer`s leak memory |
| Spring WebClient `bodyToFlux` (stream) | Stream completes/errors/cancels | SSE/NDJSON can stay open very long |
| OkHttp synchronous `Response` | Body read and `Response.close()` called | Receiving headers alone does not return connection to pool |

**Never release permits upon receiving headers** while streaming bodies still hold network resources. If a limiter intentionally tracks "time to headers", add a separate **stream concurrency gate** for the body lifecycle.

### 16.1. Long downloads need their own traffic class

A 30-minute SSE stream should not compete inside a 10-permit bulkhead against 100 ms JSON GETs. Separate streaming clients, gates, and pools, cap max streams, enforce format-appropriate idle timeouts and backpressure, and ensure cancellation frees bodies, streams, and permits cleanly.

### 16.2. HTTP/2 connection alive while a stream is cancelled

An HTTP/2 stream can reset while its underlying TCP connection stays open for other streams. Therefore request termination/cancellation and connection lifecycle **do not happen at the same instant**. Pool socket metrics never replace logical operation event metrics.

## 17. Retry amplification: one permit is not one network attempt

A single logical GET can traverse:

~~~mermaid
flowchart LR
    A["Gate: 1 logical permit"] --> B["Resilience4j Retry: 3 attempts"]
    B --> C["HTTP transport: may retry I/O errors"]
    C --> D["Gateway / Upstream"]
~~~

If Retry permits 3 attempts and the transport triggers 2 exchanges per attempt, one permit can generate up to **6 physical exchanges** in the worst case. If an outer application layer retries twice more, **12** exchanges become possible.

**In-flight limits** control open logical operations; **RateLimiter** caps attempts over time; **Retry budgets** bound extra retries. Each mechanism answers a different question.

### 17.1. Choosing RateLimiter placement

- RateLimiter **outside Retry**: one logical operation consumes one permit despite multiple attempts, potentially **under-counting upstream QPS**.
- RateLimiter **inside Retry**: each attempt acquires a permit, matching physical HTTP requests closely at the cost of extra latency.
- Internal transport retries can still issue exchanges invisible to an outer rate limiter.

Match placement to the quota contract: does the upstream limit physical HTTP requests or business operations? When upstreams enforce HTTP request rates, rate-limit **every physical attempt** at the layer that sees them.

### 17.2. Bulkhead and Retry must coordinate

- Bulkhead **outside Retry**: holds one permit across retries/backoff, capping concurrent retrying workflows while keeping slots busy during sleep.
- Bulkhead **inside Retry**: acquires per attempt and releases during backoff; needs an overall budget and fairness so retrying calls do not starve fresh ones.
- CircuitBreaker **inside Retry**: records every attempt and can trip mid-sequence.
- CircuitBreaker **outside Retry**: sees only the final outcome, hiding intermediate errors and counting backoff in duration.

No single decorator order fits all apps; define whether **each limiter tracks logical operations or physical attempts** and test it.

### 17.3. Payment POSTs: timeouts cannot auto-retry

If the server committed a payment POST and the response dropped, the client sees a read timeout. **Releasing the semaphore permit does not mean the server rolled back.** Any retry requires server-enforced idempotency keys or status queries/reconciliation.

For writes with uncertain responses, persist `PENDING_VERIFICATION` / `OUTCOME_UNKNOWN` with a stable operation ID and query/reconcile per contract. Avoid treating completion at the **in-flight gate** as **business failure**—the two lifecycles are independent.

Simply raising `maxThreads`, `maxConnections`, or `maxInFlight` without fixing policies can **multiply duplicate transactions** when an upstream slows.

## 18. Testing with a local HTTP server: one request holds the permit, the second is blocked

We will spin up a real loopback HTTP server with JDK `HttpServer`. The first request to `/hold` waits on a latch before sending its body, holding **one permit**. A second request to `/hold` is rejected **at the gate before HTTP**, even though the executor has spare worker threads and JDK `HttpClient` could open another connection.

This is a **JUnit 5 test** for Java 17+, requiring no Spring or external network. With Java modules, add `requires jdk.httpserver;` or equivalent module config.

### 18.1. In-flight gate integration test code

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class InFlightGateIntegrationTest {

    @Test
    void secondCallIsRejectedBeforeItReachesServer()
            throws Exception {
        CountDownLatch firstArrived = new CountDownLatch(1);
        CountDownLatch allowReply = new CountDownLatch(1);
        AtomicInteger received = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverWorkers =
                Executors.newCachedThreadPool();
        server.setExecutor(serverWorkers);

        server.createContext("/hold", exchange -> {
            try {
                received.incrementAndGet();
                firstArrived.countDown();
                if (!allowReply.await(5, TimeUnit.SECONDS)) {
                    exchange.close();
                    return;
                }
                byte[] body = "OK".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            }
        });

        server.start();
        ExecutorService callers = Executors.newFixedThreadPool(2);

        try {
            InFlightGate gate = new InFlightGate(1);
            HttpClient client = HttpClient.newHttpClient();
            URI url = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/hold");

            HttpRequest request = HttpRequest.newBuilder(url)
                    .timeout(Duration.ofSeconds(4))
                    .GET()
                    .build();

            Future<String> first = callers.submit(() ->
                    gate.execute(() -> client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString())
                            .body()));

            assertTrue(firstArrived.await(2, TimeUnit.SECONDS),
                    "Server must receive the first request");

            // Gate max=1. First call holds permit until body completes.
            // Second call is rejected locally within ~150ms.
            assertThrows(RejectedExecutionException.class, () ->
                    gate.execute(() -> client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString())
                            .body()));

            assertEquals(1, received.get(),
                    "Must not send a second HTTP request");
            assertEquals(0, gate.availablePermits());

            allowReply.countDown();
            assertEquals("OK", first.get(3, TimeUnit.SECONDS));
            assertEquals(1, gate.availablePermits());

        } finally {
            allowReply.countDown();
            callers.shutdownNow();
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
~~~

**What this test proves:** even though the executor has **two worker threads** and the HTTP engine can open additional sockets, **`InFlightGate(1)`** rejects the second call before any HTTP traffic leaves. Server request count remains 1, and once the first call finishes, the permit is returned.

This test does not assert a specific JDK `HttpClient` connection limit or OS thread limit; it intentionally isolates **admission policy** from transport and executor limits. On heavily loaded CI, increase latch and HTTP timeouts to prevent flakiness, relying on barriers/latches rather than sleeps to detect arrival.

### 18.2. Negative test: what if there is no gate?

Remove `InFlightGate` while keeping two worker threads and firing two GETs in parallel. Ensure the test server allows two concurrent handlers. If both handlers await the same latch, both can sit in flight concurrently (depending on transport), though connection reuse or scheduling may still interact.

Never rely on `Thread.sleep(50)` to claim "two requests are definitely running". Use `CountDownLatch(2)` inside the handler so both enter together, then assert `received == 2`. That proves **without a gate**, an executor with workers and capable transport imposes no single-request cap.

### 18.3. Testing connection pool max=1 independent of worker count

With Apache HC5, configure `maxConnTotal=1` and `maxConnPerRoute=1`. Have the server hold the first response open, then issue a second GET from a **different thread**. The second caller will:

- Still hold a worker thread.
- Wait on connection pool acquisition.
- Fail with `ConnectionRequestTimeoutException` (or equivalent) once the acquisition timeout expires.

This demonstrates **connection limit = 1 while Java callers = 2**. No in-flight gate is needed to observe pool waiting; conversely, **connection caps do not prevent threads from waiting**.

Assert server-received count (1 before releasing the first), pool `leased=1` and pending/timeout counts, and close bodies/responses cleanly. Never confuse Apache `connectionRequestTimeout` with TCP connect timeout.

### 18.4. Testing slow upstream A while B stays responsive

Create two `InFlightGate`s and two separate HTTP clients/pools: A max 1, B max 1. Hold A's permit open with a slow request; call B through its own gate and assert HTTP 200 before releasing A.

This proves **per-logical-upstream isolation** at the gate layer. If A and B shared a single-worker executor, B would still block—illustrating why **thread isolation is an independent dimension** that must also be verified against cascading failures.

## 19. Testing reactive code: local flatMap limits vs. global bulkheads

Reactive tests must distinguish:

- **Per-pipeline limit:** `Flux.range(...).flatMap(source, 4)`.
- **Global bulkhead:** a shared `Bulkhead(maxConcurrentCalls=4)` bean.
- **ConnectionProvider maxConnections:** not global request count; HTTP/2 and remote pools differ.
- **Reactor event-loop threads:** very few threads can serve many subscriptions.

### 19.1. Measuring peak concurrency in a single pipeline

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveConcurrencyProbe {

    @Test
    void assertPeakNoMoreThanFour() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> source = Flux.range(1, 30)
                .flatMap(value ->
                        Mono.defer(() -> {
                            int now = active.incrementAndGet();
                            peak.accumulateAndGet(now, Math::max);
                            return Mono.delay(Duration.ofMillis(30))
                                    .thenReturn(value)
                                    .doFinally(signal ->
                                            active.decrementAndGet());
                        }),
                        4);

        StepVerifier.create(source)
                .expectNextCount(30)
                .verifyComplete();

        assertTrue(peak.get() <= 4);
        assertEquals(0, active.get());
    }
}
~~~

This measures **concurrent inner publishers inside one Flux**, not HTTP connections. `Mono.delay` opens no sockets and simply demonstrates `flatMap`'s concurrency bound. Multiple parallel pipelines each get their own quota; to cap globally, enforce a shared bulkhead object.

### 19.2. Testing error/cancel permit release

With Resilience4j `BulkheadOperator`, test:

1. Four subscriptions are admitted.
2. A fifth subscription is rejected while permits are exhausted.
3. Completing one source makes a permit available again.
4. A `Mono.error(...)` source does not leak its permit.
5. Caller `cancel()` releases the permit per operator lifecycle.
6. Streaming `Flux.never()` holds the permit until cancelled; outer vs. inner timeout placement affects release ordering.
7. Unsubscribed publishers start no network exchanges and acquire no permits under cold-publisher semantics.

Do not assert only final outputs; inspect bulkhead available-permit metrics, test-server request counts, and verify zero permit leaks across repeated cycles.

## 20. Observability: three dashboards to watch together

### 20.1. Thread/executor metrics

| Metric | Question | Symptom |
| --- | --- | --- |
| `executor.active.threads` | How many workers are busy? | Stuck at max signals saturation |
| `executor.pool.size` | How many worker threads exist? | Does not reflect reactive in-flight requests |
| `executor.queue.size` | How many tasks are waiting? | Climbs steadily when upstream slows |
| `executor.rejected.tasks` | How many submissions were rejected? | Indicates admission/load shedding firing |
| Thread dump WAITING/BLOCKED | What are workers waiting on? | Pool acquire, semaphores, I/O, or locks |
| Event-loop latency | Are I/O loops blocked? | Reactor Netty slows all requests together |

### 20.2. HTTP connection/pool metrics

| Metric | Question | Symptom |
| --- | --- | --- |
| `pool.leased/active` | How many connections are in use? | Near max alongside rising pending |
| `pool.available/idle` | How many connections remain reusable? | High idle despite stalls can indicate route-specific saturation |
| `pool.pending` | How many requests wait for a connection? | Saturation or slow responses |
| `pool.acquire.duration` | How long does leasing take? | Can tie up threads before HTTP even sends |
| `pool.max` | Are total/per-route caps right? | Verify per-engine semantics |
| TCP connection opens/closes | Connection churn or stable reuse? | Excessive handshakes or FD pressure |
| HTTP/2 active streams | How many streams share connections? | More informative than socket count under h2 |

### 20.3. In-flight and business metrics

| Metric | Question | Symptom |
| --- | --- | --- |
| `http.client.inflight` | How many logical calls are admitted? | Pressing against gate max |
| `bulkhead.available.permits` | Any headroom left? | Sustained near 0 |
| `bulkhead.rejected` | How many calls were rejected locally? | Overload or overly tight limit |
| `queue.wait.duration` | How long did callers wait before sending? | Can consume SLA before HTTP starts |
| `http.client.duration` p50/p95/p99 | What are upstream and tail latencies? | Slow calls and timeouts |
| `http.client.attempts` | Is retry amplification happening? | Attempts climb while logical throughput stalls |
| `rate_limited` / `429` | Are quotas exceeded? | Need rate limiting and jitter |
| `outcome_unknown` | Did POSTs time out after sending bodies? | Requires status queries/reconciliation |

Metric names here are **illustrative conventions**, not guaranteed built-in names. Apache, Reactor Netty, OkHttp, JDK, and Micrometer use differing names across versions; verify your actual instrumentation.

**Avoid high cardinality:** use tags like `downstream=orders`, `operation=get-order`, `method=GET`, URI template, and status class. Never attach raw user IDs, full URIs with tokens, order IDs, or idempotency keys as metric labels.

### 20.4. Four diagnostic patterns

**Executor active=max, queue growing, pool leased low:** workers are likely blocked on locks, semaphores, CPU, or unrelated work; **do not** rush to raise connection caps.

**Pool leased=max, pending growing, executor has free workers:** connections are the bottleneck or bodies stay open too long. Inspect server latency, streaming, body leaks, and pool acquire timeouts.

**Few event-loop threads, high in-flight, low connections:** normal for HTTP/2/reactive, yet monitor active streams, pending counts, memory, and backpressure.

**In-flight=max, bulkhead rejections high, upstream fast 200s:** admission caps may be tighter than real capacity; measure latency/throughput and tune to SLAs/quotas rather than assuming an upstream outage.

## 21. Common misconceptions

**"16 threads means at most 16 HTTP requests in flight."** False. Queued tasks and async requests can be far higher; threads and in-flight calls are not equivalent.

**"One HTTP/2 connection handles only one request."** False. One connection multiplexes many concurrent streams.

**"Connection pool max=10 means at most 10 Java threads can call it."** False. Many threads can wait on the pool, driving up queues and latency.

**"Non-blocking WebClient means it cannot overload."** False. Subscriptions still consume memory, streams, upstream capacity, and pending queues.

**"Event-loop thread count equals concurrent WebClient requests."** False. One event loop drives many I/O exchanges.

**"OkHttp ConnectionPool(10, ...) caps active calls at 10."** False. It controls idle connection retention.

**"OkHttp Dispatcher maxRequests bounds every synchronous execute()."** False. Dispatcher primarily schedules async enqueued calls; synchronous calls need their own bulkhead.

**"Reactor Netty maxConnections(12) is the total socket limit across all hosts and clients."** Not by default. Providers pool per remote destination, and multiple providers/clients can exist.

**"flatMap(..., 8) limits JVM-wide WebClient calls to 8."** False. It bounds concurrent inner subscriptions within that single pipeline.

**"Creating a new Bulkhead per request still enforces a system-wide cap."** False. Each instance tracks separate state; share one per upstream.

**"Adding threads fixes high pool pending counts."** Usually false. It often just adds more threads waiting for connections.

**"Adding connections always increases throughput."** False. The upstream may already be saturated or rate-limited.

**"Executors.newFixedThreadPool uses a bounded queue."** False in standard implementations; task queues can grow unboundedly.

**"Permits can be released once response headers arrive."** False for streaming bodies or long-lived downloads.

**"Timeout then retry POST is safe because the permit was released."** False. The server may have committed while the client lost the response.

**"Per-instance in-flight=20 means cluster-wide max 20."** False. Multiply by replicas, before even counting internal fan-out.

**"An OPEN circuit breaker replaces a concurrency bulkhead."** False. Breakers measure health; bulkheads cap concurrent execution.

**"Bigger queues mean fewer errors."** False. Oversized queues usually just make more requests time out late while consuming memory.

**"One shared pool for all upstreams is always cheaper and safe enough."** False. One slow upstream can monopolize shared slots; isolate critical flows.

## 22. Practical implementation checklist

- [ ] Identify logical upstreams and traffic classes (short GETs, side-effecting POSTs, streaming).
- [ ] Measure arrival rate, latency, bursts, in-flight counts, body hold times, and retry attempts.
- [ ] Define **thread budgets**, **connection budgets**, and **in-flight budgets** independently.
- [ ] Verify sync/async/reactive semantics of the chosen HTTP client.
- [ ] Under HTTP/2, monitor active streams and request concurrency, not sockets alone.
- [ ] Enforce bounded task queues, bounded HTTP pending acquire queues, and bounded waits.
- [ ] Avoid default `newFixedThreadPool` without queue growth controls.
- [ ] Never block Reactor event loops with semaphores, sleeps, or synchronous JDBC.
- [ ] Share one bulkhead instance per upstream rather than creating per call.
- [ ] For WebClient, never mistake per-pipeline `flatMap` limits for global bulkheads.
- [ ] Apache HC5: verify `maxTotal`, `perRoute`, `connectionRequestTimeout`, and body closing.
- [ ] Reactor Netty: verify provider `maxConnections` per remote pool and `pendingAcquire`.
- [ ] OkHttp: separate idle `ConnectionPool` settings from async `Dispatcher` limits.
- [ ] JDK HttpClient: pair public APIs with lifecycle-correct application concurrency gates.
- [ ] Release permits only after response body completion/error/cancel, especially for streams.
- [ ] Isolate gates/pools for critical upstreams and long-running downloads.
- [ ] Audit shared resources: CPU, FDs, event loops, proxies, NAT, and memory.
- [ ] Configure connect/read/pool/queue/call timeouts plus an **overall business deadline**.
- [ ] Bound retries with attempts, backoff/jitter, `Retry-After`, and idempotency policies.
- [ ] For POSTs, never map timeouts automatically to business `FAILED` or blind retries.
- [ ] Monitor executor, pool, in-flight, slow-call, and rejection metrics together.
- [ ] Load test scenarios where upstream latency jumps 5–10x.
- [ ] Test that a second request is rejected by the gate while the first holds its permit.
- [ ] Test `pool max=1` with two threads to demonstrate pool waiting.
- [ ] Test slow upstream A while isolated upstream B continues responding.
- [ ] Test reactive cancel/error paths to prove zero permit, body, or connection leaks.
- [ ] Calculate budgets across **all replicas** against true upstream quotas.
- [ ] Keep tokens, PII, raw URIs, and secret headers out of metrics and logs.

## 23. Comprehensive exercises

You have three partners—Orders, Payments, and Documents—in a Java/Spring app using HTTP/1.1 and HTTP/2 depending on the server.

1. Illustrate with a diagram why `maxThreads=16`, `maxConnections=8`, and `maxInFlight=12` are three independent knobs.
2. Create `ThreadPoolExecutor(8, 8, queue=24)` and compare against `Executors.newFixedThreadPool(8)` under a burst of 1,000 tasks.
3. Configure Apache HC5 with `maxTotal=12 / perRoute=8`. Hold responses open on the server with 20 caller threads and inspect pool leased/pending and worker states.
4. Wire that manager into Spring `RestClient`. Add `InFlightGate(6)` and prove a seventh request is rejected pre-HTTP while six remain open.
5. Create a dedicated Reactor Netty `ConnectionProvider` (`maxConnections=12 / pendingAcquireMaxCount=24`), wire into `WebClient`, and observe active/idle/pending.
6. Run `Flux.range(1, 100).flatMap(httpCall, 8)` across two concurrent pipelines to demonstrate `8` **is not global**.
7. Add a shared `Bulkhead(maxConcurrentCalls=8)` across all Orders subscriptions and test complete/error/cancel permit releases.
8. Configure OkHttp Dispatcher `maxRequests=16 / maxPerHost=8`; compare async `enqueue` vs. sync `execute`; explain why `ConnectionPool(maxIdle=5)` does not cap active calls.
9. Protect JDK `HttpClient.send` with a gate; switch to `sendAsync` and design leak-free release-on-completion/cancellation.
10. Run `InFlightGateIntegrationTest` from Section 18: first request holds permit, second rejects, server receives exactly one request.
11. Build a negative test with Apache `pool max=1` and two threads showing the second caller waits for a connection despite free threads.
12. Simulate slow/503 Payments with Resilience4j and transport retries enabled; count physical attempts and ensure budgets hold.
13. Run long-lived SSE on Documents and verify its dedicated gate/pool cannot exhaust Orders slots.
14. Scale the app to 10 replicas and compute worst-case cluster connection and in-flight caps seen by upstreams.
15. Build a dashboard combining executor active/queue, pool leased/pending, logical in-flight, bulkhead rejections, HTTP attempts, and p95/p99 latency; identify the bottleneck as each rises.

### Self-check questions

**Q1.** How do thread limits and connection limits differ?  
**Answer:** Thread limits govern worker execution/scheduling, whereas connection limits govern transport slots/sockets; multiple threads can wait on a pool, and one connection can be reused across many requests.

**Q2.** If HTTP/2 has only one TCP connection, can only one request run at a time?  
**Answer:** No. HTTP/2 multiplexes multiple streams over a single connection.

**Q3.** Does `flatMap(..., 8)` cap JVM-wide WebClient calls at eight?  
**Answer:** No. It bounds concurrent inner subscriptions only within that pipeline; use a shared bulkhead across pipelines.

**Q4.** Why can `newFixedThreadPool(16)` cause memory pressure despite having only 16 threads?  
**Answer:** Its default task queue can grow without a strict capacity bound, accumulating waiting tasks in heap.

**Q5.** Does OkHttp `ConnectionPool(10, ...)` cap active HTTP requests at 10?  
**Answer:** No. It primarily controls how many idle connections are retained; async Dispatcher and application bulkheads serve separate roles.

**Q6.** When JDK `sendAsync` returns a future, can you release the semaphore permit immediately?  
**Answer:** No. The HTTP exchange may still be in flight; release on completion, error, or cancellation without racing.

**Q7.** Why is pool acquire timeout not the same as TCP connect timeout?  
**Answer:** Acquire timeout bounds local waiting for a pool slot; connect timeout bounds establishing a TCP connection when opening a new socket.

**Q8.** If executor `active=max` while HTTP `pool leased` is very low, should you raise `maxConnections`?  
**Answer:** Not without evidence. Workers may be blocked on semaphores, locks, CPU, or other work; check thread dumps, queues, and wait metrics first.

**Q9.** Why does `gate max=8` not limit an upstream to eight requests per second?  
**Answer:** A gate limits **concurrency**; fast calls turn over rapidly within one second. Use a RateLimiter to cap requests per second.

**Q10.** If the server returns 503 after a POST timeout, is it safe to retry because the permit was released?  
**Answer:** No. Permit release tracks only the client workflow; the server may already have committed side effects. Use idempotency, status queries, or reconciliation.

> **Takeaway:** **Threads**, **connections**, and **in-flight requests** are three distinct resources and limits. Thread pools govern execution; HTTP connection pools govern sockets/streams per protocol and engine; concurrency gates/bulkheads govern how much logical work is admitted simultaneously. Configure **each limit explicitly**, enforce bounded queues and deadlines, isolate per upstream, and verify with **real HTTP requests** to protect throughput without creating queue buildups, retry storms, or duplicate side effects.
