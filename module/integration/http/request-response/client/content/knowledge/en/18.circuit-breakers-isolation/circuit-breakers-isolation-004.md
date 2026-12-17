# Queue Bounds and Early Rejection Under Overload

## 1. The Problem: Queues Do Not Give a System More Processing Capacity

This lesson belongs to the **Circuit Breakers and Isolation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. A reliable HTTP client must construct requests properly, authenticate, configure timeouts, retry safely, manage connections, and handle abnormal network conditions. Yet even when each individual request is well configured, an application can still collapse when **concurrent requests exceed the processing capacity** of thread pools, connection pools, or upstreams.

Suppose Order Service calls Inventory API. Inventory stably handles only 100 requests/second, but during a traffic spike Order Service emits 400 requests/second. If the application accepts everything into an unbounded queue, requests can sit waiting for seconds or minutes. Meanwhile, users hit their deadlines, callers cancel, or data goes stale—yet requests still occupy memory and eventually slam into Inventory anyway.

**Bounded queues and fail-fast early rejection** protect resources by placing explicit caps on both waiting work and running work. When no room remains, the system rejects controllably instead of silently absorbing extra load.

After this lesson, you will be able to:

- Distinguish application queues, bulkheads, connection pool pending queues, rate limiters, and circuit breakers.
- Choose concurrency caps, queue capacities, and wait limits from throughput, latency, and deadlines.
- Use `ThreadPoolExecutor` with bounded queues and explicit rejection policies.
- Configure Resilience4j `Bulkhead`/`ThreadPoolBulkhead` and Reactor Netty connection pools.
- Separate internal overload from upstream HTTP errors, mapping to 429/503 per contract.
- Avoid retrying overload rejections, avoid `CallerRunsPolicy` on event loops, and avoid keeping expired tasks in queues.
- Test burst load, queue saturation, cancellation, and recovery after upstream slowdowns.

**Illustrative scope:** Java 17+, Spring Boot 3.x, Spring Framework 6.x, Resilience4j, and Reactor Netty. Verify configuration APIs against your project's specific dependencies/BOM. Numbers in examples are starting points for measurement, not universal optimal settings.

## 2. Why Do Unbounded Queues Make Incidents Worse?

A queue absorbs brief bursts when arrival rate temporarily exceeds service rate. However, if arrival rate persistently exceeds processing capacity, the queue grows without bound.

```mermaid
flowchart TD
    A[Incoming request] --> B[Admission control]
    B --> C{Execution slot free?}
    C -->|Yes| D[Running / in-flight]
    C -->|No| E{Space in bounded queue?}
    E -->|Yes| F[Enqueue in bounded queue]
    E -->|No| G[Reject early]
    F --> H{Deadline left when dequeued?}
    H -->|Yes| D
    H -->|No| I[Cancel / discard expired work]
    D --> J[HTTP upstream]
    G --> K[429 or 503 per contract]
```

Suppose workers process 100 requests/second while 400 requests/second keep arriving:

- Each second adds roughly 300 more queued items than capacity can drain.
- With an unbounded queue, waiting requests grow endlessly.
- Each queued request retains contexts, object graphs, tracing metadata, payloads, or related resources.
- Users time out and retry; old requests stay queued, multiplying work for a single intent.
- When upstream recovers, the backlog drains all at once, causing a **recovery surge** that overloads upstream again.

**Queues do not create throughput.** They only shift when requests execute and absorb brief fluctuations. Under sustained overload, you must shed load, throttle ingress, serve contract-permitted caches/fallbacks, or add real processing capacity.

### 2.1. Distinguishing Queue Layers

An outbound HTTP call can wait in several places:

| Layer | Work waiting | Limits to watch |
|---|---|---|
| Ingress/server request queue | Inbound requests awaiting app handling | Worker/request concurrency, server backlog, and connection limits |
| Application executor queue | Blocking tasks awaiting worker threads | Queue capacity, wait time, deadline |
| Bulkhead semaphore | Callers awaiting entry into resource boundary | Max concurrent calls, max wait |
| HTTP connection pool pending queue | Requests awaiting a leased connection | Max connections, pending acquire count/timeout |
| Event loop / reactive demand | Work or signals awaiting processing | Backpressure, concurrency, non-blocking event loops |
| Message broker queue | Durable jobs awaiting workers | Retention, consumer concurrency, lag, redelivery policy |

Not all queues serve the same purpose. An executor queue holds a `Runnable`; a connection pool pending queue holds a socket lease request; a message broker persists durable work for later execution. Monitor and bound **each layer**, because a bounded application queue does not stop another layer's queue from growing unboundedly.

### 2.2. Queues Can Retain Expired Requests

Suppose a caller has an 800 ms deadline. A request waits in an executor queue for 1,200 ms before a worker picks it up. If code still calls upstream, it executes an HTTP call nobody is waiting for anymore. Consequences include:

- Wasting connections and threads on unused responses.
- Triggering side effects after the client already timed out.
- Prompting caller retries while old work still executes.
- Inflating p95/p99 latency and lengthening queues further.

Therefore, **queue wait must count against the overall deadline**. Once work begins executing, check remaining time; if expired, skip the HTTP call.

## 3. Admission Control: Deciding Before Consuming Resources

**Admission control** is the checkpoint deciding whether a request enters processing. A simple scheme has three outcomes:

1. Execution slot available: accept and run immediately.
2. No slot available, yet queue space and wait budget remain: enqueue.
3. Both slots and queue are full, or deadline is insufficient: reject early.

Place admission control **before** expensive resources like blocking workers, HTTP connections, large buffers, or downstream requests. Detecting overload only after reading full request bodies or allocating heavy objects still incurs wasted work.

### 3.1. Bounded Queues vs. Unbounded Queues

| Queue | Characteristics | When to use |
|---|---|---|
| Unbounded queue | No element cap; can grow until memory exhaustion | Only when external bounds guarantee finite volume; usually unsuitable for outbound overload |
| Bounded queue | Fixed capacity; rejects or applies policy when full | Recommended default for blocking HTTP tasks and finite resources |
| Synchronous handoff | Zero queue buffer; accepts only when a worker is free | Strong fail-fast, predictable latency, though bursts reject sooner |
| Durable queue | Persists work outside process | Async jobs completable after response; unsuitable for hiding sync request/response timeouts |

**Do not use durable queues to fake synchronous HTTP responses.** If business rules allow returning `202 Accepted` and processing later, design operation IDs, statuses, retries, idempotency, and lookup endpoints. If callers need an answer within 500 ms, putting work in a broker and waiting on consumers still blows the deadline.

### 3.2. Fail-Fast Does Not Always Mean Zero Queueing

Two common admission strategies exist:

- **Immediate rejection:** reject immediately when no slot is free. Suits tight-deadline endpoints, overloaded downstreams, or zero-value waiting.
- **Short bounded wait:** permit a brief wait—e.g., 20–50 ms—when workers are likely to free quickly and sufficient deadline remains. Bound both waiter count and wait time.

A small bounded queue absorbs micro-bursts; bounded waits avoid premature rejections on minor jitter. Yet once a caller's budget is gone, waiting longer is pure waste.

## 4. Sizing Queue Capacity from Throughput and Deadlines

An initial rule of thumb uses **Little's Law**:

```text
L = λ × W

L: average items in system
λ: throughput (items/second)
W: average time in system (seconds)
```

If a pool processes 80 requests/second with a target max queue wait around 100 ms, a rough capacity estimate is:

```text
μ ≈ 80 requests/second
Wq_budget = 0.1 second

Q ≈ μ × Wq_budget
  ≈ 80 × 0.1
  ≈ 8 waiting requests
```

This is an **initial estimate**, not a maximum-wait guarantee. Little's Law describes steady-state averages; it does not predict p99 queue wait under high service-time variance, heterogeneous request sizes, or stalled workers.

With 8 workers averaging 100 ms per call, theoretical throughput is near 80 calls/second. An 8-slot queue holds roughly one average batch. However, if latency degrades to 500 ms, throughput drops to ~16 calls/second; an 8-slot queue then adds substantial wait latency.

### 4.1. Queues Must Fit Remaining Deadlines

Suppose:

- Remaining end-to-end deadline reaching the outbound gateway: 300 ms.
- Reserve 50 ms for deserialization, mapping, and response writing.
- Per-attempt timeout needs at least 150 ms to succeed meaningfully.
- Maximum tolerable queue wait: 100 ms.

If 8 requests are already queued and workers process 20 requests/second, estimated queue wait is around 400 ms. **Do not admit the request**, even if queue slots remain, because it cannot finish inside the deadline.

Admission rule:

```text
remaining_budget
  > estimated_queue_wait
  + minimum_useful_attempt
  + response_reserve

If violated: reject or serve contract-permitted fallback.
```

Exact per-request wait prediction is unnecessary; conservative bounds from queue depth, service-time EWMA/percentiles, and available workers work well. Without reliable estimates, **keep wait caps short and re-check deadlines at execution start**.

### 4.2. Oversized Queues Degrade p99

Increasing queue capacity lowers immediate rejection rates, yet often causes:

- Higher queue wait and p99 latency.
- More requests expiring before processing starts.
- More caller-abandoned requests lingering in the queue.
- Higher heap consumption and GC pressure.
- A secondary burst draining the backlog when upstream recovers.

Size capacity around **latency distributions, deadlines, and per-task memory cost**, never around a goal of "never returning 503."

## 5. Blocking HTTP Clients: `ThreadPoolExecutor` with Bounded Queues

With blocking JDK HttpClient, Spring RestClient, or synchronous Feign, isolate outbound calls in a dedicated executor. This example uses 8 workers and at most 16 queued tasks:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

ThreadFactory threadFactory = new ThreadFactory() {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "inventory-http-" + sequence.incrementAndGet());
        thread.setDaemon(false);
        return thread;
    }
};

ThreadPoolExecutor inventoryExecutor = new ThreadPoolExecutor(
        8,                         // corePoolSize
        8,                         // maximumPoolSize
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(16), // bounded queue
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Meaning:

- At most 8 tasks execute concurrently in this executor.
- At most 16 tasks wait in the queue.
- The 25th task (with all 8 workers busy and 16 queue slots full) is rejected with `RejectedExecutionException`.
- `AbortPolicy` makes overload immediately visible to callers for contract-driven mapping.
- Dedicating an executor to Inventory keeps Inventory slowdowns from starving Pricing or Payment workers.

In Spring apps, register executors as beans with explicit shutdown lifecycles. If graceful worker draining is needed, implement proper shutdown/awaitTermination; never instantiate executors per request.

### 5.1. Submitting Tasks and Mapping Rejections

Gateway example returning `CompletableFuture`:

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public final class InventoryAsyncGateway {
    private final ThreadPoolExecutor executor;
    private final BlockingInventoryClient client;

    public InventoryAsyncGateway(
            ThreadPoolExecutor executor,
            BlockingInventoryClient client) {
        this.executor = executor;
        this.client = client;
    }

    public CompletableFuture<Stock> getStock(
            String sku, Duration remainingBudget) {

        // Capture deadline before submission so queue time
        // consumes the same operation budget.
        long deadline = System.nanoTime() + remainingBudget.toNanos();
        try {
            return CompletableFuture.supplyAsync(() -> {
                long left = deadline - System.nanoTime();

                if (left <= 0) {
                    throw new DeadlineExceededException();
                }

                // Adapter must enforce remaining timeout on real HTTP request.
                return client.getStock(sku, Duration.ofNanos(left));
            }, executor);
        } catch (RejectedExecutionException rejected) {
            return CompletableFuture.failedFuture(
                    new OutboundOverloadedException(
                            "Inventory outbound capacity is full",
                            rejected));
        }
    }
}
```

This illustrates the admission boundary. In real applications:

- Establish the deadline at the **start of the operation**, before hitting the executor, and propagate it across layers. Above, `remainingBudget` arrives from the caller to compute a local monotonic bound.
- When the task starts, recompute remaining time; never pass the original pre-queue budget unchanged.
- `BlockingInventoryClient` must configure HTTP transport timeouts; passing a `Duration` without applying it to the request accomplishes nothing.
- Catch rejections right at the boundary; never catch broad `Exception` and return `stock = 0`.
- `CompletableFuture.supplyAsync` throws `RejectedExecutionException` synchronously on submit; wrap the submission call in `try/catch`.
- Cancelling a `CompletableFuture` does not guarantee blocking tasks stop. Proper cancellation requires wiring cancel hooks to `Future`/task handles and transport; never assume caller abandonment immediately stops I/O.

### 5.2. Why Avoid `CallerRunsPolicy` Arbitrarily?

`CallerRunsPolicy` executes the task on the calling thread when the executor is full. While that occasionally creates natural backpressure for synchronous producers, on HTTP servers with event loops or latency-sensitive threads it can cause:

- Netty event loops executing blocking HTTP calls.
- Inbound request threads stalling indefinitely.
- Unrelated requests on the same event loop freezing.
- One overloaded upstream cascading to other APIs.

In particular, **never use `CallerRunsPolicy` on Reactor Netty event loops** for blocking tasks. With Spring MVC, callers are servlet workers; still assess servlet thread exhaustion risks and avoid hiding overload behind rejection policies.

`DiscardPolicy` and `DiscardOldestPolicy` also fail request/response contracts: dropped tasks may leave futures incomplete or callers unaware work was discarded. Any intentional drop must complete caller state with an explicit error per contract.

### 5.3. Queue Wait Consumes the Deadline

Tasks should issue HTTP calls only if sufficient budget remains:

```java
long remainingNanos = deadlineAtNanos - System.nanoTime();
if (remainingNanos <= minimumUsefulAttempt.toNanos()) {
    throw new DeadlineExceededException();
}
Duration requestTimeout = Duration.ofNanos(remainingNanos);
return jdkHttpClient.send(
        requestWithTimeout(requestTimeout),
        HttpResponse.BodyHandlers.ofString());
```

This shows the pattern for JDK `HttpClient`; build a new request with `.timeout(requestTimeout)` before calling `send`. If a task waited 250 ms out of a 300 ms budget, do not issue a fresh HTTP call just because a worker finally freed up.

**Tasks expiring before execution** should be purged from queues if task handles are tracked. With `ThreadPoolExecutor`, keep `FutureTask`/`Runnable` references to call `remove(task)` or call `purge()` to clear cancelled `FutureTask` entries. Never assume `CompletableFuture.cancel()` automatically removes tasks from `ArrayBlockingQueue` or aborts running HTTP requests.

## 6. Resilience4j Bulkhead: Bounding Concurrency at the Dependency Boundary

Bulkheads isolate per-dependency resources so one slow service cannot consume the whole application. Resilience4j offers two common variants:

- **SemaphoreBulkhead:** caps concurrent calls via semaphore without spawning dedicated worker threads.
- **ThreadPoolBulkhead:** uses a dedicated worker pool and bounded queue to isolate blocking tasks.

### 6.1. Semaphore Bulkhead and Early Rejection

Java configuration example:

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(20)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead inventoryBulkhead = Bulkhead.of("inventory", config);
```

Up to 20 permits allow concurrent entry. Once exhausted, `maxWaitDuration(Duration.ZERO)` rejects callers immediately rather than waiting. This is an **in-flight limit**, not a 20-slot bounded work queue. If waiting is allowed, keep max wait short and within the deadline; semaphore waiters do not substitute for a queued executor with explicit capacity/metrics.

Wrap via decorator or `executeSupplier` per pinned Resilience4j APIs:

```java
Stock stock = inventoryBulkhead.executeSupplier(
        () -> blockingInventoryClient.getStock(sku));
```

When full, Resilience4j typically throws `BulkheadFullException`. Map it to a typed overload error; do not retry immediately against the same dependency, as that only adds permit contention.

### 6.2. `ThreadPoolBulkhead` with Queue Capacity

When blocking calls need a separate pool, configure `ThreadPoolBulkhead`:

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.ThreadPoolBulkhead;
import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;

ThreadPoolBulkheadConfig config = ThreadPoolBulkheadConfig.custom()
        .coreThreadPoolSize(8)
        .maxThreadPoolSize(8)
        .queueCapacity(16)
        .keepAliveDuration(Duration.ofSeconds(20))
        .build();

ThreadPoolBulkhead inventoryBulkhead =
        ThreadPoolBulkhead.of("inventory", config);
```

`queueCapacity(16)` bounds waiting tasks in the bulkhead pool. When both workers and queue are full, submissions reject (typically via `BulkheadFullException` or integration equivalents). Use `submit`/`executeSupplier` per version; e.g.:

```java
java.util.concurrent.CompletionStage<Stock> result =
        inventoryBulkhead.submit(
                () -> blockingInventoryClient.getStock(sku));
```

**Note:** `ThreadPoolBulkhead` isolates **blocking tasks**. Never wrap a non-blocking WebClient pipeline inside `ThreadPoolBulkhead` just to add threads. For reactive I/O, rely on reactive concurrency/backpressure and connection pool limits.

### 6.3. Bulkheads, Queues, and Circuit Breakers Solve Different Problems

| Mechanism | Question answered | Example behavior |
|---|---|---|
| Bounded queue | How many tasks may wait? | Max 16 pending tasks. |
| Bulkhead | How many calls may hold resources concurrently? | Max 20 running calls. |
| Circuit breaker | Is the dependency failing enough to pause calls? | Opens circuit past threshold, returns fast error/fallback. |
| Rate limiter | How many calls may start per unit time? | Max 100 calls/second. |
| Retry | Should a transient error get another attempt? | Max 2 retries, backoff, and deadline. |
| Timeout | How long may a step wait? | Max 300 ms per attempt, 800 ms whole operation. |

These mechanisms complement one another without replacing each other. A CLOSED circuit breaker can still saturate on concurrency; a bulkhead can reject while the circuit stays closed; a rate limiter can throttle traffic even when queues have room.

## 7. WebClient and Reactor Netty: Bounding Pending Connection Acquisition

Non-blocking WebClient does not allocate a dedicated worker thread per request, yet still has connection pool and upstream resource limits. In Reactor Netty, `ConnectionProvider` caps connections, pending acquisitions, and acquire wait durations.

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class InventoryWebClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(100))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            ConnectionProvider inventoryPool) {

        HttpClient httpClient = HttpClient.create(inventoryPool);

        return builder
                .baseUrl("https://inventory.example.com")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

Meaning:

- `maxConnections(40)`: bounds pooled connections per pool key/host and provider config.
- `pendingAcquireMaxCount(80)`: caps requests awaiting a connection; excess acquisitions reject.
- `pendingAcquireTimeout(100ms)`: bounds wait time for an idle connection.
- `destroyMethod = "dispose"`: cleans up the provider on Spring context shutdown.

These settings **do not guarantee at most 40 active publishers**. Publishers may wait prior to acquisition, target multiple endpoints/pool keys, or sit in application queues. Control pipeline concurrency too.

### 7.1. Bounding Active HTTP Calls via `flatMap` Concurrency

When processing a collection of items, `flatMap` accepts a concurrency parameter limiting simultaneously subscribed inner publishers:

```java
Flux<Stock> stocks = Flux.fromIterable(skus)
        .flatMap(
                sku -> inventoryWebClient.get()
                        .uri("/stock/{sku}", sku)
                        .retrieve()
                        .bodyToMono(Stock.class),
                24 // max 24 active inner publishers
        );
```

24 limits concurrency within this single `flatMap`, not system-wide. With 10 concurrent subscriptions each running concurrency 24, total active calls can far exceed 24. For a global per-upstream cap, use a shared bulkhead/reactive semaphore or admission gate.

`limitRate` shapes downstream demand/prefetch between publishers; it helps backpressure yet **is not always a direct cap on concurrent HTTP calls**. For outbound calls inside `flatMap`, use the concurrency argument and track active subscriptions.

### 7.2. Never Block the Event Loop Waiting for Queues

WebClient is designed to be non-blocking. Never call `.block()` on a Netty event-loop thread to wait for slots, semaphores, or HTTP responses. Blocking an event loop causes:

- Delays across all connections/responses sharing that event loop.
- Growing pending queues despite low CPU utilization.
- Cascading timeouts triggering further retries.
- One slow dependency stalling unrelated endpoints on the same event loop.

When calling a blocking library is unavoidable, isolate it behind a bounded executor/bulkhead with concurrency caps. Do not treat `boundedElastic` as an infinite queue; verify scheduler limits, concurrency, and backlog behavior for your version.

## 8. Early Rejection at HTTP APIs: 429 or 503?

When rejecting excess work, responses should match the API contract:

- **429 Too Many Requests:** appropriate when callers/tenants exceed rate limits or quotas applied to them.
- **503 Service Unavailable:** appropriate when the service lacks capacity or an internal dependency is overloaded and the request cannot be served.
- **504 Gateway Timeout:** when acting as a gateway that did not receive a timely response from upstream; not the default for pre-upstream local queue exhaustion.
- **409 Conflict:** for business state conflicts, not a catch-all technical rejection code.

An API may define different mappings by contract, provided they are consistent and documented. Never return 200 with a "busy" payload unless clients explicitly expect that contract.

### 8.1. Spring MVC Rejection Mapping Example

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OverloadExceptionHandler {

    @ExceptionHandler(OutboundOverloadedException.class)
    ResponseEntity<ProblemDetail> overloaded(
            OutboundOverloadedException error) {

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Inventory dependency is temporarily at capacity.");

        body.setTitle("Outbound capacity exhausted");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "1")
                .body(body);
    }
}
```

Sending `Retry-After: 1` makes sense only if the service has evidence supporting retrying after roughly one second. If queues are full and upstream is under prolonged overload, too short a `Retry-After` makes callers retry in lockstep. Adapt the header to system state or omit it when unpredictable. For per-tenant rate limits, 429 is generally more accurate.

`ProblemDetail` belongs to Spring Framework 6; on older versions, return a contract-compliant error DTO. Never expose internal hostnames, stack traces, pool stats, or credentials in public error bodies.

### 8.2. WebFlux: Mapping Overload Errors Without Blocking

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.server.ServerResponse;
import reactor.core.publisher.Mono;

Mono<ServerResponse> handleOverload(Throwable error) {
    if (error instanceof OutboundOverloadedException) {
        return ServerResponse.status(HttpStatus.SERVICE_UNAVAILABLE)
                .bodyValue("Temporarily unavailable");
    }
    return Mono.error(error);
}
```

This helper illustrates functional endpoints. With annotated controllers, `@ExceptionHandler` returning `Mono<ResponseEntity<...>>` works cleanly. The key rule is turning rejections into typed errors mapped at the HTTP boundary without blocking to wait for queues to drain.

## 9. Retrying When Queues Are Full Usually Worsens Overload

Suppose the Inventory pool is saturated. Callers get 503 and retry 10 ms later. Hundreds of callers doing this create a fresh burst. If multiple layers retry, traffic grows faster than capacity can recover.

**Never immediately retry local rejections.** They signal exhausted local admission capacity. Appropriate responses include:

1. Return an overload error quickly, optionally with a grounded `Retry-After`.
2. Let callers retry with exponential backoff + jitter only when operations are safe to retry.
3. Enforce rate limits or retry budgets capping total returning traffic.
4. Ramp traffic up gradually on upstream recovery rather than draining old queues all at once.
5. Keep retries out of the already-full queue; if scheduling retries, use a separate bounded queue and budget.

**Open circuit breakers** also fail fast or serve fallbacks. Do not queue short-deadline requests waiting for the circuit to close; in half-open state, admit only a small probe budget.

## 10. Isolation by Dependency and Tenant

A shared pool for Inventory, Pricing, and Payment lets a slow Inventory occupy all workers/connections, breaking healthy Payment calls. **Per-dependency bulkheads** draw resource boundaries:

```mermaid
flowchart TD
    A[Order Service] --> B[Admission control]
    B --> C[Inventory bulkhead]
    B --> D[Pricing bulkhead]
    B --> E[Payment bulkhead]
    C --> F[Inventory HTTP pool]
    D --> G[Pricing HTTP pool]
    E --> H[Payment HTTP pool]
```

Example:

| Dependency | Active/worker cap | Queue cap | Rationale |
|---|---:|---:|---|
| Inventory | 8 | 16 | Many short GETs, absorbs brief bursts |
| Pricing | 6 | 8 | Variable latency, avoid long backlogs |
| Payment | 4 | 0 or tiny | Sensitive side effects; fail-fast and idempotency/operation status |
| Reporting | 2 | 4 | Long requests, keep off transactional resources |

Numbers are illustrative only. Never copy into production without measuring SLOs, latency, throughput, and upstream quotas.

### 10.1. Tenant Fairness

If one tenant generates 90% of traffic, a shared queue can starve other tenants. Consider:

- Per-tenant rate limits/quotas.
- Per-tenant in-flight limits.
- Weighted/fair queues when business policy demands fairness.
- Overall dependency caps so tenants combined never exceed upstream capacity.
- Business-policy prioritization rather than strict arrival order alone.

Be cautious with **one dedicated queue per tenant** when tenant counts are large or unbounded: total queued capacity and memory can balloon unexpectedly. Combine a shared bounded queue with per-tenant permits/quotas instead.

### 10.2. Priority Does Not Mean Dropping Deadlines

Even when payment requests outrank reporting requests, enforce deadlines and concurrency limits on both. A strict priority queue can starve low-priority items indefinitely; add fairness/aging or wait caps. Never leave expired tasks sitting in queues merely because they are low priority.

## 11. Circuit Breakers, Bulkheads, and Queues: Coordinating the Right Order

An outbound gateway flow might execute:

1. Check sufficient remaining deadline.
2. Check rate limit/quota.
3. Check whether circuit breaker permits the call.
4. Attempt admission into bulkhead or bounded executor queue.
5. Lease an HTTP connection from the pool with a short pending wait.
6. Execute HTTP attempt with connect/response timeouts.
7. Retry only per policy and remaining deadline.
8. Release response/connection and emit metrics.

Exact ordering between circuit breaker, retry, and bulkhead depends on measurement goals. For example, a circuit breaker outside retry observes the overall sequence result; inside retry it observes each attempt. Decide deliberately and test—never copy an annotation stack blindly without knowing what each decorator measures.

```mermaid
flowchart TD
    A[Outbound request] --> B{Enough deadline left?}
    B -->|No| X[Fail fast: deadline]
    B -->|Yes| C{Rate quota permits?}
    C -->|No| R[429 / quota exceeded]
    C -->|Yes| D{Circuit breaker permits?}
    D -->|No| S[503 / fallback]
    D -->|Yes| E{Bulkhead slot / queue available?}
    E -->|No| T[503 / overload]
    E -->|Yes| F[Connection pool acquire]
    F --> G{Acquire succeeded?}
    G -->|No| U[Pool saturation]
    G -->|Yes| H[HTTP request]
    H --> I{Outcome}
    I -->|Success| J[Release + response]
    I -->|Transient error & safe retry| K[Backoff within deadline]
    K --> B
    I -->|Final error| L[Return error]
```

**Avoid long default waits at every queue layer.** If an application queue waits 500 ms, bulkhead waits 300 ms, connection pool pending waits 500 ms, and response timeout is 1 second, one request can wait over 2 seconds. Budget total waiting and keep each layer short relative to the remaining deadline.

## 12. Observing Queues and Overload

CPU alone cannot reveal queue-induced latency. Track at minimum:

| Metric | Meaning |
|---|---|
| `active_workers` | Workers currently executing |
| `queue_depth` | Waiting tasks count |
| `queue_capacity` | Maximum queue size |
| `queue_wait_seconds` | Wait time before worker pickup |
| `oldest_queued_task_age` | Age of oldest waiting task; warns of approaching expirations |
| `rejected_total` | Total rejected tasks |
| `in_flight_calls` | Active HTTP calls executing |
| `pool_leased`, `pool_available`, `pool_pending` | HTTP connection pool state |
| `bulkhead_available_permits` | Remaining concurrent slots |
| `upstream_latency` p50/p95/p99 | Separates worker shortage from slow upstreams |
| `deadline_expired_before_start` | Tasks already expired upon dequeue |
| `retry_attempts` and `retry_after` | Assesses whether retries are amplifying overload |

**Queue depth does not tell the whole story.** A queue of 10 tasks is critical if the oldest item is 5 seconds old against a 500 ms deadline, whereas a depth of 10 with ultra-fast workers drains almost instantly. Combine depth, oldest age, wait duration, and service-time distributions.

### 12.1. Avoid Unbounded Label Cardinality

Use low-cardinality metric tags like `dependency=inventory`, `outcome=rejected`, `route=/stock/{sku}`. Never put user IDs, request IDs, SKUs, raw URLs, or unbounded tenant IDs into tags. Specific IDs belong in access-controlled traces/logs with proper retention.

Rejection logs should include dependency, limit hit (bulkhead, executor queue, pool acquire), bucketed remaining deadline, correlation ID, and retry policy decision—never bodies or `Authorization` headers.

## 13. Testing Overload: Verifying Queues Stay Bounded

### 13.1. Deterministic Executor Test

With a `ThreadPoolExecutor` of 1 worker and queue capacity 1, hold the worker busy using a latch:

1. Submit task A; task A waits on the latch.
2. Submit task B; B enters the queue.
3. Submit task C; executor must reject immediately.
4. Assert active count 1, queue size 1, rejection count 1.
5. Release the latch and confirm A then B complete.
6. Verify a subsequent request is accepted once resources free.

Never rely on `Thread.sleep` for precise ordering; use `CountDownLatch`, `CyclicBarrier`, or test hooks. Release latches in `finally` so failed assertions never hang tests.

### 13.2. Testing Deadlines Expiring in the Queue

1. Assign a 100 ms deadline to task B.
2. Keep the single worker busy longer than 100 ms via a latch.
3. Submit B into the queue.
4. Wait past the deadline, then release the worker.
5. Assert B is discarded/skips calling HTTP upstream upon dequeue.
6. Count server requests to prove expired tasks emit zero HTTP calls.

This test matters because **rejection and timeout are distinct outcomes**: a task can be admitted while queue slots exist yet expire before running.

### 13.3. Testing Reactor Netty Pool Saturation

Use a local server holding responses open to fill the pool:

- Configure `maxConnections(2)`, `pendingAcquireMaxCount(1)`, `pendingAcquireTimeout(100ms)`.
- Send two requests and keep their bodies open to occupy both connections.
- Send a third request; it enters pending acquire.
- Send a fourth request; acquisition rejects because the pending queue is full.
- Complete/cancel initial requests and confirm new requests acquire connections again.
- Inspect leased/idle/pending stats and verify cancellation/response cleanup.

Never interpret `maxConnections(2)` as "only two publishers can exist"; it caps pooled connections. Test pipeline concurrency separately.

### 13.4. Production Scenario Matrix

| Scenario | Expectation |
|---|---|
| Short burst exceeds active cap, queue has space | Accepts up to capacity; queue waits remain inside deadline. |
| Burst exceeds active cap + queue cap | Fast rejection; queue never exceeds bound. |
| Sustained slow upstream | Queue age rises then triggers rejections; memory and workers stay bounded. |
| Upstream recovery | Backlog drains controllably; no retry storm unleashed. |
| Caller cancels while queued | Task purged from queue if supported; zero upstream calls post-cancel. |
| Deadline expires before worker runs | Zero HTTP requests sent; `deadline-before-start` metric increments. |
| Connection pool pending full | Pool-acquire errors distinguished from server HTTP 503s. |
| One dependency saturated | Bulkheads for other dependencies continue serving requests. |
| One tenant sends massive burst | Quotas/fairness prevent tenant from starving overall capacity. |
| Circuit breaker OPEN | Do not queue requests long-term waiting for circuit closure. |
| Retries hit local rejections | Do not retry immediately; return overload per contract. |
| App shutdown with queued items | Stop admitting new work, drain or reject pending tasks per policy, close clients/pools. |

## 14. Choosing Strategies by Workload Type

| Workload | Appropriate strategy |
|---|---|
| Internal GET needing 300–800 ms response | Small bulkhead, zero or tiny queue, clear deadline, fail-fast when full |
| Payment/reservation POST | Strict admission, idempotency key, no blind retry on UNKNOWN; operation status lookup |
| Large download/export | Dedicated pool/concurrency, tiny queue, business-aligned long deadline, disk/byte limits |
| Background reconciliation | Durable queue/outbox with retention, consumer concurrency, and dedicated retry policy |
| Non-blocking WebClient request | Reactor concurrency, pool pending cap/timeout, never block event loop |
| Multi-downstream batch fan-out | Bounded `flatMap` concurrency, per-dependency bulkheads, shared deadline |
| Per-tenant quota workloads | Rate limiter + per-tenant concurrency, plus global bulkhead protecting upstream |

**Synchronous vs. asynchronous is a contract decision.** If clients need immediate results, queues must stay short and inside deadlines. If deferred processing is acceptable, return `202 Accepted` with an operation ID and use durable queues—never hold HTTP requests open for minutes waiting on jobs.

## 15. Hands-On Exercise: Protecting Order Service When Inventory Overloads

**Context:** Order Service calls Inventory over a blocking HTTP client. Inventory normally serves 100 requests/second at 120 ms p95, yet occasionally slows to 1–2 seconds. Order API has a 700 ms deadline and burst traffic up to 300 requests/second. Pricing and Payment have independent SLOs and must remain unaffected when Inventory overloads.

Implement:

1. Create a dedicated executor for Inventory with fixed workers and a bounded queue; catch rejections as typed exceptions.
2. Choose `maxConcurrent`, queue capacity, and queue wait from throughput/latency/deadline; document assumptions and measurement approach.
3. At task start, compute remaining deadline and skip HTTP if less than a minimum useful attempt remains.
4. Configure a dedicated HTTP pool with short acquire timeout and suitable connect/response timeouts; separate pool pending from upstream responses.
5. Try both `SemaphoreBulkhead` and `ThreadPoolBulkhead`; explain when dedicated workers are needed vs. concurrency caps alone.
6. Build an alternative WebClient version using Reactor Netty pending acquire caps and `flatMap` concurrency.
7. When full, return 503 or 429 per contract; never immediately retry local rejections.
8. Instrument queue depth, oldest age, wait time, rejected count, pool leased/pending, p95/p99, and `deadline_expired_before_start`.
9. Run load tests generating bursts followed by sustained slow upstream; prove memory/queues remain bounded while Pricing/Payment stay healthy.
10. Cancel callers while tasks sit queued; verify cancelled/expired tasks emit zero upstream requests.
11. Restore Inventory from slow to normal; verify stale backlogs do not cause a second surge.

**Acceptance criteria:** Queues have finite capacity; concurrency is bounded; requests do not wait past deadlines; overload fails fast and maps clearly; cancelled/expired tasks never call upstream; other dependencies stay unaffected; metrics capture both waits and rejections.

## 16. Common Mistakes

- **Using unbounded queues to avoid 503s.** Turns transient overload into backlogs, spikes memory and latency, risking OOM.
- **Increasing queue capacity to raise throughput.** Queues only buffer waiting tasks; they never speed up workers.
- **Bounding workers without bounding connection pool pending.** Another queue layer simply grows unboundedly.
- **Bounding pools without bounding publisher/concurrency.** Massive request counts still pile up outside the pool.
- **Starting HTTP timeouts after dequeue without deducting queue wait from deadlines.** Expired tasks still call HTTP.
- **Using `CallerRunsPolicy` on Netty event loops.** Blocking calls stall unrelated requests.
- **Using `DiscardPolicy` without failing callers.** Callers hang indefinitely or never know tasks vanished.
- **Immediately retrying bulkhead/queue rejections.** Adds load precisely when capacity is exhausted.
- **Treating pool acquire timeouts as HTTP 503.** These are local resource errors; upstream may never have received anything.
- **Using `limitRate` as an HTTP concurrency limit.** Backpressure demand and inner-publisher concurrency are distinct concepts.
- **Sharing one bulkhead across all dependencies.** One slow upstream steals permits from healthy ones.
- **Measuring only queue depth.** Ignores oldest age, wait time, and deadlines.
- **Holding critical background work in volatile executor queues.** Process restarts lose work; use durable queues/outboxes when durability is required.
- **Letting low-priority queues starve indefinitely.** Enforce deadlines, fairness, and aging.
- **Using queues to wait out open circuit breakers.** Low-deadline sync requests should fail fast or use fallbacks.

## 17. Key Takeaways and Self-Check Questions

**Remember:** Bounded queues absorb short bursts; bulkheads bound concurrent calls; connection pools bound sockets and pending acquisitions; circuit breakers pause calling failing dependencies; rate limiters enforce rates; timeouts/deadlines bound elapsed time. When all capacity is full, **early rejection is system self-protection**, not a design flaw.

A well-sized queue stays small enough that admitted tasks have a realistic shot at finishing before their deadline. Queue wait must be deducted from budgets; tasks expired upon dequeue must never emit HTTP requests. Retrying after local rejections almost always worsens overload. Use durable queues only when the business contract permits asynchronous execution.

**Self-check:**

1. If upstream handles 80 requests/second and you configure a queue of 800 tasks, what happens to estimated wait times? Why does larger queue capacity add zero throughput?
2. What is the difference between `maxConnections`, `pendingAcquireMaxCount`, and `flatMap(..., concurrency)`?
3. Why should a task admitted with 300 ms remaining deadline skip HTTP if only 20 ms remain when execution starts?
4. Why is `CallerRunsPolicy` dangerous with WebFlux/Netty?
5. When a bulkhead rejects, why do immediate retries typically worsen the incident?
6. When should you return 429 vs. 503? Under what conditions can `Retry-After` trigger a retry storm?
7. Why must queue depth be monitored alongside oldest task age and wait duration?
8. If reconciliation must survive caller disconnects and process restarts, is an in-memory executor queue sufficient?
