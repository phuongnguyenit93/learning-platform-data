# Virtual Threads in Java 21 and Blocking HTTP Calls

A service integration application often needs to wait on many HTTP responses simultaneously. With traditional thread models, each blocking call can hold a platform thread for the entire network wait. As concurrent calls climb, the application needs more threads, stack memory, and scheduling overhead. Java 21 made **virtual threads** a standard feature, letting you keep readable synchronous code while serving many waiting I/O tasks.

Within the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, this topic connects reliable HTTP client design with **concurrency and load**: URIs, headers, methods, responses, authentication, timeouts, retries, connection pools, error handling, observability, and testing. We focus on JDK HttpClient, Spring RestClient/RestTemplate, Apache HttpClient 5 classic, and synchronous Spring Cloud OpenFeign on Java 21 / Spring Boot 3.3, while contrasting them with reactive WebClient.

**Virtual threads lower the waiting cost of a blocking task; they do not make upstreams process faster, do not add connection pool capacity, and do not replace concurrency limits, deadlines, or rate limits.**

## 1. How do platform threads and virtual threads differ?

A **platform thread** is mapped closely by the JVM to an OS thread. A platform thread typically retains considerable stack and runtime resources throughout its lifetime. If a blocking HTTP call waits 2 seconds for a response, that thread remains tied up during the wait.

A **virtual thread** is a lightweight thread managed by the JVM. Many virtual threads can be scheduled in turn onto a smaller number of platform threads, called **carrier threads**. When a virtual thread executes a JDK-supported blocking operation, the JVM can typically *unmount* the virtual thread from its carrier, freeing the carrier to run another virtual thread. Once I/O is ready, the virtual thread resumes on an available carrier.

```mermaid
flowchart TB
    subgraph V["Virtual threads — one task per thread"]
      A["VT-1: waiting on Inventory"]
      B["VT-2: waiting on Pricing"]
      C["VT-3: parsing response"]
      D["VT-4: waiting on Payment"]
      E["VT-5: waiting on pool permit"]
    end
    V --> S["JVM scheduler"]
    S --> P1["Carrier platform thread 1"]
    S --> P2["Carrier platform thread 2"]
    S --> P3["Carrier platform thread 3"]
    P1 --> OS["OS threads / CPU"]
    P2 --> OS
    P3 --> OS
```

This diagram is conceptual only. A virtual thread is not a "renamed" platform thread; the JVM manages scheduling and mounting onto carrier threads.

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Management | Tied primarily to an OS thread | Managed by the JVM scheduler |
| Creation / wait cost | Relatively higher | Significantly lower for many waiting tasks |
| Blocking I/O | Typically holds an OS thread | Many JDK operations can unmount the virtual thread |
| Best fit | CPU-bound work, thread affinity, or specialized libraries | High-concurrency I/O-bound tasks, blocking code |
| Pool for reuse? | Usually yes | **Never pool virtual threads**; create one virtual thread per task |
| Downstream limits | Not self-limiting | Not self-limiting |

A virtual thread is still a Java `Thread`: it has a name, stack trace, `ThreadLocal`, interrupt status, and familiar APIs. The difference lies in how the JVM schedules it and the low cost of keeping large numbers of threads parked.

## 2. Creating virtual threads in Java 21

Java 21 provides stable APIs via `Thread.ofVirtual()` and `Executors.newVirtualThreadPerTaskExecutor()`.

### 2.1. Creating a single virtual thread

```java
Thread task = Thread.ofVirtual()
        .name("inventory-check")
        .start(() -> {
            System.out.println(
                    "virtual = " + Thread.currentThread().isVirtual());
            callInventoryBlocking();
        });

task.join();
```

`Thread.currentThread().isVirtual()` returns `true` when code runs on a virtual thread. `join()` makes the caller wait for the task to complete; if the caller is also a virtual thread and the blocking wait is supported, the JVM can unmount it while waiting.

### 2.2. One virtual thread per task

Common pattern for batch jobs or application services:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<Stock> inventory = executor.submit(
            () -> inventoryGateway.getStock("SKU-100"));

    Future<Price> pricing = executor.submit(
            () -> pricingGateway.getPrice("SKU-100"));

    Stock stock = inventory.get();
    Price price = pricing.get();

    buildQuote(stock, price);
}
```

`inventoryGateway.getStock(...)` and `pricingGateway.getPrice(...)` are blocking calls in this example. The executor creates a new virtual thread for each submitted task; it is not a fixed-size worker pool.

`ExecutorService` implements `AutoCloseable` since Java 19, so try-with-resources closes the executor and awaits task completion per `close()` semantics. In long-running servers, never create/close an executor per HTTP request; manage the executor with the application lifecycle or use Spring Boot's configured task execution support.

### 2.3. Virtual threads are not an infinite resource

`newVirtualThreadPerTaskExecutor()` imposes no finite concurrency limit toward upstreams. Submitting one million tasks can create huge numbers of virtual threads, putting pressure on memory, request contexts, queues, sockets, and downstreams.

Distinguish clearly:

- **Virtual threads:** the execution and waiting overhead of a task.
- **Executor / admission control:** whether new tasks are accepted.
- **Bulkhead / semaphore:** how many operations may run concurrently against a dependency.
- **Connection pool:** how many HTTP connections can be leased/reused.
- **Rate limiter:** how many requests may be sent per unit time.
- **Timeout / deadline:** maximum allowed time per phase or full operation.

Virtual threads help scale waiting tasks; the remaining limits must still be explicitly designed.

## 3. Blocking HTTP calls on virtual threads

A major reason to adopt virtual threads is keeping synchronous sequential code instead of rewriting entire business flows around callbacks/futures just to wait on I/O.

JDK HttpClient example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryJdkClient {
    private final HttpClient client;

    public InventoryJdkClient() {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(500))
                .build();
    }

    public String getStockJson(URI uri)
            throws java.io.IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory HTTP " + response.statusCode());
        }

        return response.body();
    }
}
```

The method takes a URI already constructed and validated at the boundary—never concatenate raw SKUs into URLs. Use a URI builder to encode query components properly, validate inputs, and forbid callers from supplying arbitrary schemes/hosts.

When `getStockJson(...)` runs on a virtual thread, the caller waits on `client.send(...)` synchronously. The JDK can unmount the virtual thread during supported blocking operations, avoiding tying up a dedicated platform thread for the entire network wait.

### 3.1. Use URI builders and preserve the HTTP contract

With Spring's URI builder, pass the raw SKU as a template variable:

```java
URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/stock")
        .queryParam("sku", "{sku}")
        .encode()
        .buildAndExpand(rawSku)
        .toUri();
```

This snippet assumes `UriComponentsBuilder` is imported. Never double-encode raw values. Test actual request targets when SKUs contain spaces, `+`, `&`, `%`, or Unicode characters.

Virtual threads do not alter URI, HTTP method, header, body, redirect, or authentication semantics. Every HTTP client rule still applies as before.

## 4. Spring RestClient and RestTemplate fit the blocking model

Spring Framework 6.1 introduces `RestClient` for synchronous HTTP calls. Applications already using `RestTemplate` can continue running on the same blocking model. On virtual threads, business code remains straightforward:

```java
import org.springframework.web.client.RestClient;

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public Stock getStock(String sku) {
        return client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, Integer available) {}
}
```

Configure/build `RestClient` once and reuse it; never construct a new `RestClient` per virtual thread. The client facade, request factory, connection manager, and codecs each have their own lifecycles.

### 4.1. Calling RestClient on a virtual thread

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Stock> stock = executor.submit(
            () -> inventoryRestGateway.getStock("SKU-100"));

    Stock result = stock.get();
}
```

Here, the virtual thread executes the blocking `RestClient` call. Unmounting during I/O waits depends on the underlying request factory and APIs; supported JDK blocking primitives are virtual-thread-friendly, whereas third-party libraries using native calls or long monitor regions can pin carriers.

### 4.2. RestTemplate and synchronous OpenFeign

The same model applies to:

- `RestTemplate` backed by a `ClientHttpRequestFactory`.
- `RestClient` backed by JDK or Apache HttpClient 5 request factories.
- Synchronous Spring Cloud OpenFeign proxies.
- Apache HttpClient 5 classic API with blocking execution.

Running calls on virtual threads **does not make a non-thread-safe client thread-safe**. Configure clients and connection managers per library guidance, finalize setup before sharing, and never mutate headers, interceptors, or converters per request.

With older blocking libraries, verify versions and how they use sockets, locks, and native code. Run realistic load tests to confirm virtual threads unmount as expected rather than pinning.

## 5. Where does Spring Boot 3.3 enable virtual threads?

On Java 21, Spring Boot 3.3 provides the property:

```yaml
spring:
  threads:
    virtual:
      enabled: true
```

This property lets Spring Boot-supported task execution and scheduling components use virtual threads via corresponding auto-configuration. Exact scope depends on application type, executors, and integrations in use.

**Never treat this as a switch turning every thread in the JVM into a virtual thread.** Certain threads remain platform threads: carrier threads, GC/JIT/runtime threads, event-loop threads, library-managed threads, or custom executors not configured with a virtual thread factory.

### 5.1. Verify the actual thread at runtime

You can log:

```java
log.info("task thread={}, virtual={}",
        Thread.currentThread(),
        Thread.currentThread().isVirtual());
```

Or for temporary diagnostics:

```java
System.out.println(
        "isVirtual=" + Thread.currentThread().isVirtual());
```

Never infer from the configuration property that a specific controller or scheduled task runs on a virtual thread; verify at runtime on the actual call path.

### 5.2. Declaring a dedicated executor bean

When an application needs its own executor:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VirtualThreadConfiguration {

    @Bean(destroyMethod = "close")
    ExecutorService outboundVirtualExecutor() {
        return Executors.newVirtualThreadPerTaskExecutor();
    }
}
```

This bean creates one virtual thread per task and closes with the Spring lifecycle. Avoid declaring a separate executor bean per upstream without specific need; one shared executor often suffices, while downstream concurrency should be capped by per-dependency bulkheads.

When task types have distinct SLAs, separating executors or admission boundaries can help. Remember, however, that a virtual-thread executor does not bound task count; admission policy still needs explicit limits.

## 6. Per-upstream call isolation remains mandatory

This is the most common misunderstanding when adopting virtual threads.

Suppose the Inventory API handles only 20 concurrent calls. Previously, a 20-thread pool accidentally capped concurrency. Switching to `newVirtualThreadPerTaskExecutor()` can launch 2,000 virtual threads hitting Inventory simultaneously.

**An accidental concurrency cap from a thread pool is not a reliable downstream protection policy.** Changing the executor makes that accidental cap vanish.

Use a dedicated semaphore or bulkhead:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class InventoryAdmission {
    private final Semaphore permits = new Semaphore(20, true);

    public <T> T execute(InterruptibleSupplier<T> operation)
            throws Exception {

        if (!permits.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new InventoryOverloadedException(
                    "Inventory concurrency limit reached");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface InterruptibleSupplier<T> {
        T get() throws Exception;
    }
}
```

`InventoryOverloadedException` is an application-defined exception. `tryAcquire` bounds permit wait time; it is distinct from HTTP connect timeouts or pool acquisition timeouts.

Inside a virtual thread, `Semaphore.tryAcquire(timeout, unit)` is a blocking wait the JVM can handle cleanly; still keep waits short/bounded and never hold monitors while waiting. When permits run out, fail fast or return a controlled overload error instead of building an unbounded queue.

### 6.1. Using Resilience4j Bulkhead

A Resilience4j semaphore bulkhead can also protect synchronous calls:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;

Bulkhead inventoryBulkhead = Bulkhead.of(
        "inventory",
        BulkheadConfig.custom()
                .maxConcurrentCalls(20)
                .maxWaitDuration(Duration.ZERO)
                .build());
```

When invoking:

```java
Supplier<Stock> protectedCall =
        Bulkhead.decorateSupplier(
                inventoryBulkhead,
                () -> inventoryRestGateway.getStock("SKU-100"));

Stock stock = protectedCall.get();
```

Create the bulkhead instance once and share it across requests targeting the same capacity domain. Never instantiate a new one per virtual thread. Across multiple replicas, the limit of 20 is **per instance**, so cluster-wide concurrency can be higher.

### 6.2. Do not hold permits during backoff when limiting HTTP attempts

If GET Inventory gets a 503 and policy waits 300 ms before retrying, generally release the permit after the failed attempt and re-acquire when the next attempt begins. That way backoff sleeps do not occupy slots reserved for active HTTP exchanges.

Conversely, if the goal is capping total retrying business workflows, a separate operation-level bulkhead may be warranted. Never conflate the two scopes.

## 7. Virtual threads and connection pools are independent limits

A virtual thread can wait on a pool without holding a platform thread, yet the request context and virtual thread still consume memory. If 500 virtual threads wait on an Apache HC5 pool capped at 20 connections per route, 480 calls will queue or time out.

| Component | Example limit | What is bounded |
|---|---|---|
| Virtual-thread executor | One virtual thread per task | How tasks execute |
| Inventory bulkhead | 20 permits | Concurrently admitted operations |
| Apache HC5 pool per route | 20 connections | Physical connections for the route |
| Pool acquire timeout | 100 ms | Wait time for a connection |
| HTTP response timeout | 1,000 ms | Transport-level response wait |
| Business deadline | 1,500 ms | Full workflow, including calls and retries |
| Rate limiter | 100 rps | Requests sent over time |

With HTTP/1.1 classic, one leased connection typically maps to one exchange; with HTTP/2, one connection can carry multiple streams. Therefore `maxConcurrentCalls=20` need not always equal 20 physical connections across all transports.

**Sizing must align across upstream capacity, route pools, retries, and SLAs.** Never configure a bulkhead of 500 over a pool of 20 and leave hundreds of virtual threads waiting for connections.

### 7.1. Apache HttpClient 5 classic

A pool can be configured as follows (illustrative values):

```java
PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();
```

This manager attaches to `CloseableHttpClient`, and then to `RestClient`'s `HttpComponentsClientHttpRequestFactory`. Virtual threads can invoke the blocking client, yet **they never increase `maxConnPerRoute` automatically**.

Monitor `PoolStats`:

- `leased`: connections currently in use.
- `available`: idle connections.
- `pending`: requests waiting for a connection lease.
- `max`: configured limit in scope.

If `pending` grows, inspect upstream latency, pool capacity, response lifecycles, and bulkheads—do not just add more virtual threads.

## 8. Timeouts and deadlines do not change with virtual threads

Waiting on I/O costing fewer platform threads does not mean a task is allowed to wait longer.

A reliable HTTP call still requires:

1. **Admission timeout:** bounded wait for bulkhead/permit.
2. **Connection acquisition timeout:** waiting for the pool to lease a connection.
3. **Connect timeout:** establishing a new connection.
4. **Response/read timeout:** waiting for response/data.
5. **Business deadline:** total time budget for the whole operation.
6. **Shutdown/cancellation:** stopping unneeded work and freeing resources.

JDK HttpClient example:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(1))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`connectTimeout` applies when opening a new connection; `HttpRequest.timeout` bounds the request per JDK semantics. Neither replaces an overall deadline spanning multiple HTTP calls, JSON validation, database queries, or retries/backoffs.

### 8.1. Monotonic deadlines

Use `System.nanoTime()` to track remaining time, avoiding wall-clock jumps:

```java
long deadline = System.nanoTime()
        + Duration.ofMillis(1500).toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new OperationDeadlineExceededException();
}

Duration requestBudget = Duration.ofNanos(
        Math.min(remaining, Duration.ofMillis(800).toNanos()));
```

`OperationDeadlineExceededException` is an application-defined exception. In production code, guard against overflow when adding durations from unbounded configuration; validate durations at configuration binding time.

Each HTTP attempt draws its budget from **remaining time**, never resetting the operation deadline after retries.

## 9. Interruption and cancellation on virtual threads

Virtual threads support interruption via the standard `Thread` model. When a task must stop, `Future.cancel(true)` may interrupt the executing thread per executor/future contracts; supported blocking JDK APIs react to interruption per their specifications.

Boundary example:

```java
try {
    Stock stock = inventoryRestGateway.getStock("SKU-100");
    process(stock);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory operation interrupted", ex);
}
```

Never swallow `InterruptedException` and keep retrying or sleeping in backoff. Restore the interrupt flag at the appropriate boundary so callers see that the task was asked to stop.

### 9.1. JDK HttpClient.send and interrupts

`HttpClient.send(...)` throws `InterruptedException`. In the JDK 21 default implementation, interrupting the waiting thread attempts to cancel the HTTP exchange; however, cancellation is best effort and does not guarantee the server never received the request or rolled back side effects.

### 9.2. RestClient and third-party libraries

The `RestClient` facade does not define a uniform cancellation API like OkHttp's `Call.cancel()`. If you invoke blocking calls inside a virtual thread and interrupt the thread, network I/O behavior depends on the underlying request factory and transport.

- Verify how far your request factory supports interruption/cancellation.
- Test the exact Apache/JDK/OkHttp version in use.
- Never assume `Future.cancel(true)` reliably aborts every native call.
- For sent POSTs, remote outcomes may be unknown; rely on idempotency and reconciliation.

### 9.3. Cancellation does not replace resource cleanup

If code is reading an `InputStream`, `ResponseBody`, or `DataBuffer`, close/release it per ownership rules. Interrupting a thread does not automatically free every resource held by application code.

## 10. Java 21 pinning: when a virtual thread holds its carrier

A virtual thread can unmount only when the runtime supports detaching it from its carrier at a blocking point. In Java 21, a virtual thread can become **pinned** to its carrier when blocking inside:

- A `synchronized` block or method holding a monitor.
- A running native method or foreign function.
- Certain runtime/library-specific scenarios.

Dangerous example:

```java
public synchronized Stock callInventory() {
    // If HTTP blocks while holding the monitor,
    // the virtual thread can pin its carrier on Java 21.
    return inventoryRestGateway.getStock("SKU-100");
}
```

Here `synchronized` holds the monitor across the entire HTTP call. While blocking, the carrier thread may remain tied up instead of running other virtual threads.

**Fix by keeping critical sections short and never holding monitors across I/O:**

```java
public Stock callInventorySafely() {
    String sku;
    synchronized (this) {
        sku = currentSku;
    }

    return inventoryRestGateway.getStock(sku);
}
```

Only read/copy required state inside the critical section, then execute HTTP I/O outside.

You can use `ReentrantLock` when locking around potentially blocking operations is necessary, as its lock waits do not share `synchronized`'s monitor-pinning behavior; even then, keep lock scopes short to avoid contention and deadlocks.

### 10.1. Diagnosing pinning

On Java 21 you can enable diagnostics:

```text
-Djdk.tracePinnedThreads=full
```

JFR also emits the `jdk.VirtualThreadPinned` event for pinning exceeding configured thresholds. Use JFR / Java Mission Control and thread dumps to locate call stacks holding carriers.

Do not leave verbose pinning traces permanently enabled in production if overhead or log volume is excessive. Use them in test environments or controlled diagnostics.

### 10.2. Do not backport Java 24+ assumptions onto Java 21

Pinning behavior evolves across JDK releases. Java 21 is the baseline for this lesson; monitor-pinning improvements in newer JDKs must not be assumed present in Java 21. Always verify against your actual deployment runtime before drawing conclusions.

## 11. ThreadLocal, MDC, and context propagation

Virtual threads support `ThreadLocal` and `InheritableThreadLocal`, so many existing logging and security libraries continue working in synchronous code. However:

- Never use `ThreadLocal` as a shared business-state store across tasks.
- Never store a mutable bearer token in an interceptor field and swap it per request.
- Avoid storing large objects in `ThreadLocal` across huge numbers of virtual threads.
- Verify propagation of MDC, security context, tracing, and tenant context across executors.
- Never assume context from a reactive pipeline automatically converts into a virtual thread's `ThreadLocal` or vice versa.

Per-task correlation ID example:

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<?> task = executor.submit(() -> {
        try (MDC.MDCCloseable ignored =
                MDC.putCloseable("correlationId", correlationId)) {
            inventoryRestGateway.getStock("SKU-100");
        }
    });

    task.get();
}
```

`MDC` here is the configured logging facade in the application. Always ensure context cleanup after the task and proper propagation for tracing. With Spring Security, choose an appropriate context propagation mechanism rather than reading a `ThreadLocal` that may be absent.

Virtual thread-per-task reduces **thread-reuse leakage across tasks** because each task gets its own thread, yet it does not eliminate context creation/copy overhead or cleanup obligations.

## 12. Virtual threads vs. reactive WebClient

WebClient/Reactor is designed for non-blocking execution. There is no reason to offload every subscription onto a virtual thread just to make WebClient work.

| Model | Best fit | Execution style |
|---|---|---|
| RestClient on virtual threads | Synchronous code, heavy blocking I/O, readable sequential flow | One virtual thread per task |
| JDK HttpClient `send()` on virtual threads | Prefer JDK API with blocking style | Virtual thread waits for response |
| JDK HttpClient `sendAsync()` | Existing `CompletionStage`/async architecture | Non-blocking future; no VT needed just to wait |
| WebClient `Mono`/`Flux` | Reactive pipelines, streaming/backpressure | Event-loop / non-blocking I/O |
| WebClient + `block()` on event loop | Anti-pattern | Can block event loop and throw/stall |
| WebClient `block()` on virtual thread in sync adapter | Viable in certain architectures | Must verify; `RestClient` usually states intent more clearly |

### 12.1. Never block the Reactor event loop

A WebFlux controller should return a publisher:

```java
@GetMapping("/stock/{sku}")
public Mono<Stock> getStock(@PathVariable String sku) {
    return webClient.get()
            .uri("/v1/stock?sku={sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class);
}
```

Never call `block()` on an event-loop thread merely because Java 21 offers virtual threads. If WebFlux must invoke a legacy blocking client, isolate it on an appropriate executor with bounded concurrency rather than blocking the event loop.

### 12.2. Do not mix the two models aimlessly

If your gateway already uses `RestClient` and blocking style, virtual threads are a clean fit. If your system relies on streaming/backpressure and rich reactive composition, `WebClient` remains well suited.

Do not switch to reactive assuming it is always faster; equally, do not switch every call to virtual threads just because they are lightweight. Pick one execution model where cancellation, error propagation, and resource lifecycles stay easy to reason about.

## 13. Retries, timeouts, and concurrency on virtual threads

Virtual threads make waiting on I/O cheaper in platform threads, which can also let **concurrent retries** surge if left uncapped.

Suppose each retry spawns a new virtual thread/task:

```text
500 initial requests
    × 3 max attempts
    = up to 1,500 HTTP attempts in total workload
```

This is a simple theoretical bound if every request exhausts all attempts; real numbers depend on timing, cancellation, backoff, and policy. Even so, it shows virtual threads never replace a retry budget.

Policies must include:

- `maxAttempts` (counting the first attempt).
- Capped exponential backoff with jitter.
- HTTP status and transport error classification.
- Honoring `Retry-After` when sent by upstream.
- Overall operation deadline.
- Idempotency for side-effecting operations.
- Per-downstream bulkhead/concurrency limit.
- Rate limiter when upstreams enforce QPS quotas.

### 13.1. Do not hold permits while sleeping in backoff unintentionally

When bounding concurrent HTTP attempts, acquire a permit per attempt, release after response/error, then sleep for backoff. Re-acquire before the next attempt starts.

Holding the permit across backoff bounds the number of concurrently retrying business workflows—a different goal that must be explicitly chosen. Never use one ambiguous permit policy for both.

### 13.2. Never retry InterruptedException

Interruption indicates the caller or runtime wants the task to stop. Never catch an interrupt and keep retrying, or a cancelled task will restart itself and break cancellation semantics.

## 14. Pools, bulkheads, and virtual threads must be sized together

Inventory example:

```text
Inventory upstream capacity (estimated): 16 concurrent calls
Application bulkhead per instance:       12 permits
Apache pool per route:                   16 connections
Pool acquire timeout:                    100 ms
Connect timeout:                         500 ms
Response timeout:                        800 ms
Business deadline:                       1,500 ms
Executor:                                virtual thread per task
```

These are **illustrative figures**, not default settings. The bulkhead sits slightly below upstream capacity to leave headroom for other clients or external traffic. The pool may exceed the bulkhead without implying the bulkhead exhausts the pool.

If one instance receives 100 concurrent requests:

- 12 calls are admitted through the Inventory bulkhead.
- Excess requests are rejected or wait within a short policy bound.
- The 12 calls run on virtual threads.
- The connection pool leases connections; if short, requests wait up to acquisition timeout.
- Timeouts/deadlines bound total elapsed time.
- Pricing/Payment requests use their own separate bulkheads.

With 5 replicas at 12 permits each, cluster concurrency can reach 60. If the upstream account quota is 16 total, divide the budget per replica or enforce cluster-wide limits via a coordinated gateway/service.

### 14.1. Do not turn a virtual-thread executor into an unbounded queue

If an HTTP server accepts 100,000 inbound requests and immediately spawns a virtual thread per request to call an upstream, the app still retains 100,000 request contexts, virtual threads, and objects. Virtual threads shrink thread overhead, not memory, queueing, network, or downstream limits.

Enforce admission control early at the boundary before creating unserviceable work. Once an inbound request is accepted by the server, return a clean overload response if downstream capacity is exhausted.

## 15. When do virtual threads help, and when do they not?

| Workload | Expectation with virtual threads |
|---|---|
| Many blocking HTTP calls waiting on network | Often improves scaling of waiting tasks |
| Many blocking JDBC calls on compatible drivers | Simplifies concurrency; DB connection pool limits still apply |
| Heavy CPU-bound JSON transformation | Does not speed computation; CPU remains finite |
| Short, low-concurrency tasks | Benefit may be negligible |
| Libraries holding monitors/native calls long-term | Risk of carrier pinning; must verify |
| Event-driven reactive WebClient | No need to rewrite to blocking just for VT |
| Workloads needing strict concurrency caps | Still require semaphores/bulkheads alongside VT |
| Workloads with cluster-wide quotas | Require distributed rate/concurrency policies beyond local limits |

Virtual threads **do not** add CPU cores, network bandwidth, or upstream connection capacity. If 90% of latency is genuine server processing, VT will not reduce that time.

### Controlled load-test comparison example

Compare the same HTTP workload:

- Baseline: bounded platform thread pool.
- Candidate: virtual-thread-per-task executor.
- Keep HTTP client, pool size, timeouts, payload, upstream latency, and admission limit identical.
- Measure throughput, p50/p95/p99, rejections, CPU, heap, GC, connection pool stats, carrier thread activity, and pinning.
- Test both healthy conditions and slow downstream conditions.
- Ensure concurrency is not raised simply because the new executor can spawn more threads.

If the candidate admits more tasks only to drive up downstream p99 and error rates, reliability did not improve.

## 16. Observability: measuring virtual threads alongside the HTTP client

A dashboard for a virtual-thread application should combine runtime metrics with HTTP metrics:

| Category | Signals to watch | Diagnostic question |
|---|---|---|
| Virtual threads / runtime | Live virtual threads, carrier activity, pinning events | Are too many tasks waiting? Are carriers pinned? |
| Executor / admission | Tasks submitted/accepted/rejected, semaphore permits | Are we admitting too much work? |
| HTTP client | Request duration, status, transport failures, timeouts | Is upstream slow or failing? |
| Connection pool | Leased, available, pending, acquire duration | Are calls stuck waiting for connections? |
| Retries | Attempts, delay, retry reason, suppressed retries | Is retry amplification happening? |
| Deadlines | Remaining budget, expired operations | Are SLAs being breached? |
| Cancellation | Requested/terminal signal, cancellation reason | User cancel or timeout? |
| Business | Order/stock/payment outcomes | Does local HTTP state match business truth? |

JFR and thread dumps help diagnose virtual threads. `jdk.VirtualThreadPinned` highlights pinning events, and `-Djdk.tracePinnedThreads=full` aids investigation on Java 21.

Exact metric names depend on JDK, Spring Boot, Micrometer, and your exporter. Never attach raw URIs, SKUs, order IDs, tenant IDs, or tokens as high-cardinality or sensitive metric labels.

### 16.1. Distinguishing local overload from upstream errors

- Semaphore rejects permit: `LOCAL_BULKHEAD_REJECTED`, no upstream HTTP status.
- Pool denies connection: `POOL_ACQUIRE_TIMEOUT`, request may never have been sent.
- JDK connect timeout: transport error, not necessarily carrying an HTTP status.
- Upstream returns 503: real HTTP status code.
- Virtual thread interrupted: cancellation/interruption, never mislabel as upstream 500.
- HTTP 200 with invalid JSON: decode/contract error.

Never collapse all of these into one generic `http_client_failure` metric.

## 17. Testing blocking HTTP calls on virtual threads

A simple unit test confirming a task runs on a virtual thread:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class VirtualThreadTest {
    @Test
    void executesTaskOnVirtualThread() throws Exception {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<Boolean> result = executor.submit(
                    () -> Thread.currentThread().isVirtual());

            assertTrue(result.get());
        }
    }
}
```

This tests only the executor; it **does not prove the HTTP client unmounts when blocking**, does not measure throughput, and does not detect pinning.

### 17.1. Integration tests with a mock HTTP server

Using WireMock, MockWebServer, or an embedded test server:

1. Expose `/slow` delayed by a controllable latch.
2. Call `/slow` via JDK `HttpClient.send(...)` on a virtual thread.
3. Verify the request is sent and the response is decoded properly.
4. Run many concurrent requests while observing virtual threads, carrier activity, and latency.
5. Keep bulkhead and connection pool fixed for fair comparisons.
6. Have the server return 503/429/504, reset sockets, or stall body bytes to test retries and timeouts.
7. Cancel/interrupt some tasks and verify resource release and remote outcomes.
8. Count wire-level HTTP requests to catch duplicate retries.
9. Verify Payment POST sends an idempotency key and avoids duplicate transactions on lost responses.

### 17.2. Testing concurrency limits

Hold Inventory responses open while submitting many virtual-thread tasks:

```text
Inventory bulkhead max = 12
Submit 100 virtual-thread tasks

Expected:
  accepted/in-flight <= 12
  excess rejected or bounded-wait per policy
  wire requests to Inventory never exceed admitted calls
  Pricing/Payment still progress via their own bulkheads
```

Use latches/barriers to control responses rather than relying solely on `Thread.sleep()`, which produces race-prone flaky tests. Verify permits release on normal completion, exceptions, and interruption.

### 17.3. Deliberate pinning tests

In a test environment:

- Write a `synchronized` method holding its monitor across a slow HTTP call.
- Run many virtual threads invoking it concurrently.
- Enable `-Djdk.tracePinnedThreads=full` or JFR.
- Compare against a version holding the monitor only to read state before performing HTTP I/O outside.
- Observe carrier utilization and total completion time.

Never induce pinning in production just to test it. The goal is verifying whether your code paths and actual libraries pin carriers.

### 17.4. Load tests must measure more than thread counts

A solid load test holds constant:

- Inbound requests/second and burst distribution.
- Simulated upstream latency and status profiles.
- Connection pool max and per-route limits.
- Bulkhead concurrency.
- Retry/backoff rules and deadlines.
- Payload sizes and codecs.
- CPU/memory limits and replica count.

Compare platform threads against virtual threads under identical constraints. Measure p95/p99, rejections, queue/pool pending counts, CPU, heap, GC, pinning, and error rates. Never claim "X times faster" from a laptop micro-benchmark alone.

## 18. Common implementation mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Adopting virtual threads and removing bulkheads | Thousands of calls hit upstream together | Enforce per-dependency concurrency caps |
| Pooling virtual threads for reuse | Defeats thread-per-task model | Use an executor creating one VT per task |
| Creating a new executor per request | Overhead and messy lifecycle cleanup | Manage executor with application lifecycle |
| Assuming every Spring task runs on VT | Wrong runtime assumptions | Verify `Thread.isVirtual()` on real paths |
| Holding `synchronized` across HTTP calls | Pins carrier threads on Java 21 | Shrink critical section; run I/O outside |
| Using `ThreadLocal` as business state | Hard-to-control propagation/lifecycles | Pass context explicitly or use proper propagation |
| Treating VTs as CPU acceleration | Misguided throughput expectations | Profile CPU and real bottlenecks |
| Letting VTs queue unboundedly on pools | Memory growth and high tail latency | Acquire timeouts + admission control |
| Bulkhead much larger than pool | Calls pile up waiting for leases, p99 climbs | Balance limits and measure |
| Retrying `InterruptedException` | Cancelled tasks restart themselves | Restore interrupt flag and stop |
| Calling WebClient `block()` on event loop | Blocks non-blocking I/O threads | Return `Mono`/`Flux` or isolate blocking calls |
| Releasing permits immediately after `sendAsync` | Limit ceases to protect upstream | Release on completion/lifecycle |
| Treating cancel as rollback | Inconsistent Payment states | Idempotency and reconciliation |
| Disabling timeouts because VTs wait cheaply | Requests hold resources forever | Phase timeouts and overall deadlines |
| Benchmarking only thread counts | Ignores downstream capacity | Measure throughput, p99, pools, rejections, errors |

## 19. Step-by-step migration of a blocking HTTP client to virtual threads

Follow a structured sequence:

1. **Inventory call sites:** locate JDK `send`, `RestClient`/`RestTemplate`, Apache classic, and synchronous OpenFeign calls.
2. **Audit libraries/transports:** check thread safety, blocking I/O, native calls, `synchronized` blocks, and cancellation behavior.
3. **Configure the executor:** adopt a lifecycle-managed virtual-thread-per-task executor; never pool virtual threads.
4. **Enforce admission control:** per-upstream bulkheads, queue/wait bounds, and rate limits where quotas exist.
5. **Preserve HTTP resource limits:** connection pools, TLS, max connections, and acquire/connect/response timeouts.
6. **Preserve business deadlines:** compute remaining time across upstreams and retries.
7. **Audit context propagation:** security, correlation IDs, tracing, MDC, and tenants.
8. **Check for pinning:** JFR or trace diagnostics on Java 21.
9. **Test under load and faults:** slow upstreams, resets, timeouts, cancellation, and pool exhaustion.
10. **Roll out with observability:** compare baseline vs. candidate and tune by p95/p99, rejection rate, and downstream health.

Do not rewrite every API to blocking just to use virtual threads. Pick the right execution model per service and maintain strict resource boundaries.

## 20. Integrated scenario: OrderService calling three upstreams

An ordering service calls:

- Inventory: GET inventory checks, high volume, tight SLA.
- Pricing: GET price calculations, independent workload.
- Payment: POST transactions, requiring idempotency and reconciliation.

Suggested architecture:

```mermaid
flowchart TB
    A["OrderService"] --> E["Virtual thread per inbound/task"]
    E --> I["Inventory Gateway"]
    E --> P["Pricing Gateway"]
    E --> M["Payment Gateway"]
    I --> IB["Inventory bulkhead"]
    P --> PB["Pricing bulkhead"]
    M --> MB["Payment bulkhead"]
    IB --> IT["RestClient / JDK / HC5 pool"]
    PB --> PT["RestClient / JDK / HC5 pool"]
    MB --> MT["Payment client / TLS / pool"]
    IT --> IA["Inventory API"]
    PT --> PA["Pricing API"]
    MT --> MA["Payment API"]
```

Illustrative custom configuration:

```yaml
integration:
  inventory:
    max-concurrent-calls: 12
    acquire-timeout: 50ms
    response-timeout: 800ms
  pricing:
    max-concurrent-calls: 16
    response-timeout: 1200ms
  payment:
    max-concurrent-calls: 8
    response-timeout: 2s
    idempotency-required: true

spring:
  threads:
    virtual:
      enabled: true
```

`integration.*` represents application-defined properties; bind and validate them via `@ConfigurationProperties` and wire them into bulkheads/transports. `spring.threads.virtual.enabled` is Spring Boot's property for virtual thread support.

Design decisions:

1. Use virtual threads for per-task blocking calls.
2. Use a singleton bulkhead per downstream capacity domain.
3. Configure isolated connection pools and timeouts tailored to each partner.
4. GET Inventory/Pricing retry only allowed transient statuses/errors with capped backoff, jitter, max attempts, and deadlines.
5. Payment POST preserves one idempotency key per transaction intent; response timeouts transition to unknown status and reconciliation.
6. Never hold monitors across blocking HTTP calls; prevent sensitive context leaks between requests.
7. Monitor virtual thread runtime/pinning, pool leased/pending, bulkhead permits, attempt counts, and HTTP latencies.
8. Load test slow Inventory scenarios to verify Pricing and Payment retain capacity.

**Virtual threads let OrderService wait on multiple I/O calls with clear synchronous code. Bulkheads and transport limits are what keep each upstream from being overloaded.**

## 21. Self-check questions

1. How do platform threads differ from virtual threads in JVM scheduling and OS-thread mapping?
2. Why are virtual threads well suited for many blocking HTTP calls?
3. Does `Executors.newVirtualThreadPerTaskExecutor()` create a fixed thread pool or one virtual thread per task?
4. Why should you never pool virtual threads for reuse?
5. Do virtual threads accelerate CPU-bound JSON transformations?
6. When a virtual thread blocks on JDK-supported I/O, what can the JVM do with the carrier thread?
7. What is a carrier thread?
8. Why does `spring.threads.virtual.enabled=true` not prove every thread in the app is virtual?
9. Why must you check `Thread.currentThread().isVirtual()` on the actual execution path?
10. How can a virtual-thread executor without concurrency limits overload an upstream?
11. How does a bulkhead differ from a connection pool and a rate limiter?
12. Why is an old thread pool's accidental concurrency limit not a durable downstream protection policy?
13. When calling JDK `HttpClient.send()` on a virtual thread, which timeouts are still required?
14. Why must raw SKUs never be concatenated directly into URI query strings?
15. With Apache HC5 classic, do virtual threads automatically raise `maxConnPerRoute`?
16. How can hundreds of virtual threads still end up waiting in a pool acquisition queue?
17. When do Inventory, Pricing, and Payment need separate semaphores/bulkheads?
18. Why does a limit of 20 calls per instance not enforce a cluster-wide limit?
19. How can a Java 21 virtual thread become pinned when blocking inside `synchronized`?
20. What issue does `-Djdk.tracePinnedThreads=full` help diagnose?
21. Why should a monitor never be held across an entire HTTP call?
22. Do virtual threads support `ThreadLocal`, and what cautions apply to MDC and security contexts?
23. Does reactive WebClient need virtual threads just to perform I/O?
24. Why must you never block a Reactor event loop with `block()`?
25. Does `Future.cancel(true)` guarantee every third-party HTTP transport stops I/O?
26. Why must `InterruptedException` restore the interrupt flag at boundaries?
27. When a Payment HTTP POST is interrupted after sending, why can the remote outcome still be unknown?
28. Why must response streams still be closed when using virtual threads?
29. How should bulkheads, pool max per route, and upstream capacity be balanced together?
30. Which metrics must be captured in platform-thread vs. virtual-thread load tests?
31. Why does a high virtual thread count not mean the system processes more requests?
32. When is keeping reactive WebClient preferable to switching to blocking RestClient on virtual threads?

## 22. References

- **JEP 444 — Virtual Threads (Java 21):** [OpenJDK](https://openjdk.org/jeps/444), explaining virtual threads, scheduling, blocking, and pinning.
- **Java SE 21 API:** [Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html), [Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html), [Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html).
- **Java SE 21 API:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html).
- **Spring Boot 3.3 Reference:** [Task Execution and Scheduling](https://docs.spring.io/spring-boot/3.3/reference/features/task-execution-and-scheduling.html), including virtual thread support and executor configuration.
- **Spring Framework 6.1 Reference:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), covering RestClient, RestTemplate, and WebClient.
- **Resilience4j:** [Bulkhead](https://resilience4j.readme.io/docs/bulkhead), concurrency limits independent of the thread execution model.
- **OpenJDK JFR:** JDK 21 runtime/JFR documentation for observing `jdk.VirtualThreadPinned` events and diagnosing pinning.

When deploying, verify your exact JDK runtime, Spring Boot dependency management, and HTTP transport versions; pinning behavior and auto-configuration details can differ across releases.

**Takeaway:** Java 21 virtual threads run many **blocking I/O tasks** with low thread overhead while keeping sequential code readable. Use `newVirtualThreadPerTaskExecutor()` for a one-task-per-virtual-thread model and never pool virtual threads. You still must enforce **per-upstream bulkheads, connection pools, acquire/connect/response timeouts, business deadlines, retry budgets, rate limits, and idempotency**. Watch out for pinning when blocking inside `synchronized` or native code on Java 21, verify context propagation, and never block Reactor event loops. Measure p95/p99, pool pressure, rejections, pinning, and downstream capacity in real load tests; virtual threads improve how your application waits on I/O, while resource limits keep HTTP integration stable.
