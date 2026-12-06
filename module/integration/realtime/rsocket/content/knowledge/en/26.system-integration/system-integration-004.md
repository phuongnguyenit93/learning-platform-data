# Integrating Blocking Data Sources Without Blocking the Event Loop

An RSocket application typically serves many connections and streams on a small group of event-loop threads. If a handler directly calls synchronous JDBC, `RestTemplate`, a legacy SDK, or a blocking file-read API, the thread serving network I/O can be held until the operation finishes. During that time, other requests sharing the same event loop must wait, increasing latency and reducing overall system throughput.

When integrating a data source that only provides a blocking API, you can still keep the application surface reactive by isolating blocking calls on a scheduler designed for blocking work, typically `Schedulers.boundedElastic()`. This article explains how to wrap data sources at the right point, choose schedulers, limit concurrency, handle timeouts/cancellation, and test to ensure the event loop is never blocked.

## 1. Why Must the Event Loop Stay Unblocked?

In an RSocket setup based on Reactor Netty, the event loop handles socket events: reading bytes, writing frames, detecting closed connections, and passing data to the RSocket layer. One event loop typically serves many connections or channels. It is designed to perform short operations without waiting on blocking I/O.

Suppose a handler runs on the event loop and calls `repository.findById(id)` directly using JDBC. If the query takes 300 ms, that thread cannot process other socket events during the blocked interval. A single slow query caused by the database, DNS, filesystem, or an external service can spike latency across many streams at once.

```mermaid
flowchart LR
    subgraph Bad[Blocking on event loop]
        A[Socket event] --> B[Event loop]
        B --> C[JDBC call: waits 300 ms]
        C --> D[Event loop held]
        D --> E[Other requests wait]
    end
    subgraph Good[Isolating blocking work]
        F[Socket event] --> G[Event loop]
        G --> H[Offload Callable to boundedElastic]
        H --> I[Event loop keeps processing]
        H --> J[Worker executes JDBC]
        J --> K[Result returns to pipeline]
    end
```

Offloading blocking work to a worker does not make JDBC non-blocking. It merely protects the event loop by letting a separate thread pool wait on I/O. Therefore, workers still need limits on thread count, queued tasks, and connections to the dependent system.

## 2. Distinguishing Blocking APIs from Non-Blocking APIs

Before integrating, identify the type of API being called:

| Data source | Typical API style | Preferred integration approach |
| --- | --- | --- |
| Synchronous JDBC/JPA | `find`, `query`, `save` block the thread waiting for the database. | Wrap synchronous call in `Mono.fromCallable` and `subscribeOn(boundedElastic)`. |
| R2DBC | Reactive publisher for database operations. | Compose directly in the reactive pipeline; do not wrap onto boundedElastic. |
| `RestTemplate` or synchronous HTTP client | Call blocks waiting for network response. | Isolate with bounded elastic; consider migrating to `WebClient`. |
| `WebClient` | Reactive, non-blocking API. | Compose directly, never call `block()`. |
| Legacy SDK | Usually returns synchronously or waits on callbacks by blocking. | Read the contract carefully; wrap the actually blocking part and manage threads/resources. |
| Synchronous File I/O | Reads/writes can block waiting for the filesystem. | Use an appropriate scheduler or asynchronous file API when suitable. |

Not every API returning `Mono` or `CompletableFuture` is automatically non-blocking. A wrapper might call JDBC internally and then return a `Mono`. Verify the library's actual behavior, not just its return type.

If mature non-blocking drivers such as R2DBC or reactive HTTP clients exist, prefer using those APIs end-to-end. Bounded elastic is a pragmatic bridge for blocking dependencies, not an excuse to turn every operation into blocking code.

## 3. Core Pattern: fromCallable Combined with subscribeOn

`Mono.fromCallable(...)` creates a lazy source: the blocking function is invoked only when subscribed. `subscribeOn(...)` selects the scheduler that executes the subscription to the source, so the call inside `Callable` runs on the specified scheduler.

Example service using synchronous JDBC:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Order> findOrder(String orderId) {
    return Mono.fromCallable(() -> jdbcOrderRepository.findById(orderId))
        .subscribeOn(Schedulers.boundedElastic());
}
```

When the RSocket handler subscribes to this Mono, Reactor runs the JDBC call on bounded elastic. The event loop can continue handling frames and other streams while the worker waits on the database.

An RSocket handler can compose that service directly:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.lookup")
    Mono<OrderView> lookup(OrderQuery query) {
        return orderService.findOrder(query.orderId())
            .map(OrderView::from);
    }
}
```

The handler returns the publisher for Spring to manage. Never call `subscribe()` manually in the handler; the framework subscribes and ties the RSocket interaction lifecycle to the returned publisher.

## 4. Why Not Use Mono.just for Blocking Calls?

The following code is unsafe:

```java
// Wrong: JDBC is invoked immediately when building the pipeline.
Mono<Order> result = Mono.just(jdbcOrderRepository.findById(orderId))
    .subscribeOn(Schedulers.boundedElastic());
```

Java evaluates the argument to `Mono.just(...)` before calling `Mono.just`. Thus `findById` already ran on the current thread, which may be the event loop. Adding `subscribeOn` afterward cannot retroactively move a call that has already executed.

Fix it as:

```java
Mono<Order> result = Mono.fromCallable(
        () -> jdbcOrderRepository.findById(orderId))
    .subscribeOn(Schedulers.boundedElastic());
```

`Mono.defer(...)` can also defer creating the publisher until subscription time, but if creating the publisher involves blocking work, the subscription still needs to run on an appropriate scheduler:

```java
Mono<Order> result = Mono.defer(() -> {
        Order order = jdbcOrderRepository.findById(orderId);
        return Mono.justOrEmpty(order);
    })
    .subscribeOn(Schedulers.boundedElastic());
```

For a synchronous call returning a single value, `fromCallable` is usually more concise and expresses intent more clearly. If the repository returns `null`, `Mono.fromCallable` emits `Mono.empty()`; decide whether that is the desired semantics or whether it should map to a `NotFound` error.

## 5. How subscribeOn and publishOn Differ

These two operators are not interchangeable:

| Operator | Effect | When used with a blocking source |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Moves subscribing to the upstream source onto the chosen scheduler. | Place near the blocking source so the `Callable` executes on a worker. |
| `publishOn(scheduler)` | Switches subsequent downstream signals onto the chosen scheduler. | Can switch processing steps after the source; does not retroactively move a blocking call that already ran upstream. |

Example that fails to protect the blocking call:

```java
Mono<Order> result = Mono.fromCallable(
        () -> jdbcOrderRepository.findById(orderId))
    .publishOn(Schedulers.boundedElastic());
```

The `fromCallable` source may be subscribed on the current thread; `publishOn` only switches signals after that boundary. Use `subscribeOn` to control where the source executes.

`publishOn` remains useful when you need to shift a CPU-heavy downstream step or isolate a specific thread context. Avoid adding multiple scheduler switches without reason, as each boundary can introduce queues and thread-switching overhead.

## 6. Choosing the Right Scheduler for Each Workload

Reactor provides several schedulers for different purposes:

| Scheduler | Purpose | Suitable for waiting on blocking I/O? |
| --- | --- | --- |
| `Schedulers.parallel()` | CPU-bound work, using worker count close to core count. | No. Avoid calling JDBC or blocking APIs on this scheduler. |
| `Schedulers.single()` | Sequential work on a single thread. | No. One blocking call can stall all tasks using that scheduler. |
| `Schedulers.boundedElastic()` | Isolates blocking tasks with bounded threads and queues. | Yes, this is the standard choice for blocking APIs. |
| `Schedulers.immediate()` | Runs immediately on the current thread. | No. It creates no thread boundary. |
| Custom scheduler | Isolates a specific dependency or workload. | Yes, if configured with appropriate limits and lifecycle. |

Do not shift the entire pipeline onto bounded elastic if only one step is blocking. Keep reactive/non-blocking steps on the default scheduler and isolate only the segment that waits.

## 7. Using a Dedicated Scheduler to Isolate a Dependency

`Schedulers.boundedElastic()` is shared application-wide. For a dependency with high latency or pool-exhaustion risk, you can create a dedicated scheduler to enforce independent limits:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Component
class LegacyDatabaseScheduler {

    private final Scheduler scheduler =
        Schedulers.newBoundedElastic(12, 500, "legacy-db");

    Scheduler scheduler() {
        return scheduler;
    }

    @PreDestroy
    void shutdown() {
        scheduler.dispose();
    }
}
```

Service using this scheduler:

```java
Mono<Customer> findCustomer(String id) {
    return Mono.fromCallable(() -> legacyCustomerDao.find(id))
        .subscribeOn(legacyDatabaseScheduler.scheduler());
}
```

The example caps at 12 backing threads and bounds the queue per the scheduler configuration. Choose numbers based on connection pool size, database limits, latency, and real workload. A dedicated scheduler provides a thread-level bulkhead; it does not automatically cap database connections if the DAO uses another pool.

Custom schedulers must be disposed when the Spring context stops. Never create a new scheduler per request, as that defeats resource bounding and leaks threads.

## 8. Bounding Concurrency to Protect the Data Source

Moving blocking calls to bounded elastic protects the event loop, yet it can still overload the database if thousands of concurrent requests hit the DAO at once. Concurrency must be bounded in the pipeline and aligned with the connection pool.

Example processing a list of IDs with at most 8 concurrent queries:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<Customer> findCustomers(Flux<String> ids) {
    return ids.flatMap(
        id -> Mono.fromCallable(() -> legacyCustomerDao.find(id))
            .subscribeOn(Schedulers.boundedElastic()),
        8
    );
}
```

`flatMap(..., 8)` limits the number of active inner publishers in this pipeline. It is not a global limit if each request builds a separate pipeline. If you need a global quota across the application or per tenant, use a shared semaphore/bulkhead or rate limiter.

Choose the operator according to ordering requirements:

- `flatMap` allows concurrent execution and emits results as they finish.
- `flatMapSequential` executes concurrently while preserving emission order from the source.
- `concatMap` runs only one inner publisher at a time, preserving order at the cost of concurrency.

Do not raise concurrency far beyond the connection pool's capacity. If the database allows only 20 connections for this workload, spawning 100 workers merely leaves 80 tasks waiting while increasing memory and latency.

## 9. Paginating Large Datasets Instead of Loading Everything

A blocking source may return a very large list. Running `findAll()` on bounded elastic protects the event loop, yet it still risks holding a lot of heap and tying up a worker for a long time.

For DAOs with pagination APIs, fetch one page at a time on demand:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<Order> streamOrders(int pageSize) {
    return fetchPage(0, pageSize);
}

private Flux<Order> fetchPage(int page, int pageSize) {
    return Mono.fromCallable(() -> legacyOrderDao.findPage(page, pageSize))
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(rows -> {
            Flux<Order> currentPage = Flux.fromIterable(rows);
            if (rows.size() < pageSize) {
                return currentPage;
            }
            return currentPage.concatWith(
                Flux.defer(() -> fetchPage(page + 1, pageSize))
            );
        });
}
```

Each `findPage` call executes on bounded elastic, and the next page is queried only after the current page has been emitted. `Flux.generate` permits emitting at most one item per generator invocation, so do not use `rows.forEach(sink::next)` to emit an entire page. This example should validate that `pageSize` is positive and incorporate a cursor/checkpoint per the DAO contract. When a source supports cursor-based queries, prefer cursor or keyset pagination to avoid high offset costs.

Do not call `Flux.fromIterable(legacyDao.findAll())` directly in a handler because `findAll()` runs immediately when building the pipeline. If the DAO only supports blocking cursors or iterators, manage opening/closing the cursor with `using`/`usingWhen` and ensure neither reading nor closing runs on the event loop.

## 10. Timeouts, Cancellation, and Blocking Resources

You can set a timeout on a blocking operation:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Report> loadReport(String id) {
    return Mono.fromCallable(() -> legacyReportClient.load(id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(3));
}
```

`timeout` bounds how long the subscriber waits. Upon timeout, Reactor cancels the upstream subscription, but cancellation does not guarantee that every blocking API will stop immediately. A JDBC driver or legacy SDK may keep running until the call returns or its own timeout expires.

Therefore, configure timeouts on the dependency itself:

- JDBC query timeout and connection acquisition timeout.
- HTTP connect/read/response timeouts in synchronous clients.
- Socket timeouts or SDK deadlines.
- Queue and bulkhead timeouts if applicable.

When a blocking call is cancelled, do not assume the thread is interrupted and do not forcibly close resources from another thread unless the API supports it. Use the library's official cancellation/close API, manage transactions, and ensure resources are released in `finally` or an equivalent mechanism.

## 11. Do Not Call block or Subscribe Manually in Handlers

A reactive handler should return `Mono` or `Flux` so Spring can manage the subscription and bind the RSocket interaction lifecycle. Avoid these patterns:

```java
// Wrong: blocks the request-handling thread.
@MessageMapping("orders.lookup")
OrderView lookup(OrderQuery query) {
    return orderService.findOrder(query.orderId()).block();
}

// Wrong: detaches subscription from request lifecycle and drops error signals.
@MessageMapping("orders.refresh")
Mono<Void> refresh(RefreshCommand command) {
    orderService.refresh(command).subscribe();
    return Mono.empty();
}
```

Instead, compose the pipeline:

```java
@MessageMapping("orders.refresh")
Mono<RefreshResult> refresh(RefreshCommand command) {
    return orderService.refresh(command);
}
```

When calling `subscribe()` manually, the handler may return a response before the work finishes; errors no longer propagate back to the requester, and stream cancellation cannot stop the background task. If a background task genuinely needs to be detached from the request, use a queue/job system with its own lifecycle, retries, and observability rather than ad-hoc `subscribe()`.

## 12. Context, Security Principal, and MDC Across Scheduler Switches

Switching threads can affect data stored in `ThreadLocal`, such as logging MDC or thread-based security contexts. Reactor provides `Context` to propagate context per subscription; Spring supports Reactor Context integration for many reactive mechanisms.

Do not read a principal or trace ID from an arbitrary `ThreadLocal` inside a `Callable` assuming it will still be present after switching schedulers. Pass required data explicitly as arguments or via Reactor Context, and use context propagation mechanisms suitable for your Spring/Reactor version.

Example passing the tenant explicitly into a service:

```java
Mono<Account> findAccount(String tenantId, String accountId) {
    return Mono.fromCallable(
            () -> legacyAccountDao.find(tenantId, accountId))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Passing the authenticated principal explicitly also makes code easier to test and prevents tenant mix-ups under concurrent requests.

## 13. Virtual Threads and boundedElastic

In Reactor versions compatible with Java 21+, `Schedulers.boundedElastic()` can use virtual threads when the configuration option `reactor.schedulers.defaultBoundedElasticOnVirtualThreads` is enabled. Virtual threads reduce the per-waiting-task cost for some blocking workloads.

Virtual threads do not turn blocking I/O into non-blocking I/O and do not eliminate external resource limits. Database connection pools still have a finite number of connections; remote HTTP servers still have limits; CPU is still finite. Keep concurrency limits, timeouts, and bulkheads even when using virtual threads.

Enable this mode only when supported by your Java runtime and Reactor version, and measure performance under realistic workloads. Do not assume every `ThreadLocal`, native library, or legacy SDK behaves optimally on virtual threads.

## 14. Measurement and Operations

When integrating blocking sources, track these metrics separately:

- Active tasks and queued tasks on the scheduler.
- Queue wait time before a worker begins execution.
- Actual execution duration of the JDBC/SDK/API call.
- Counts of timeouts, errors, cancellations, and queue rejections.
- Active/idle connections in the database pool or HTTP connection pool.
- Per-route RSocket latency and event-loop utilization.

If latency spikes, distinguish whether the worker queue is full, the database is slow, the connection pool is exhausted, or the event loop is blocked. Increasing thread count is not the default fix; it can increase concurrent queries and overload the dependency further.

Logs should include correlation ID, route, and error code, while avoiding credentials or sensitive payloads. Use bounded-cardinality metric labels; never put arbitrary user IDs into metric labels.

## 15. Testing to Detect Blocking on the Event Loop

BlockHound can be used to detect blocking calls executed on threads marked as non-blocking. BlockHound integrates with Reactor and is commonly enabled in tests or staging environments:

With Maven, add the test dependency matching your project's BlockHound version:

```xml
<dependency>
    <groupId>io.projectreactor.tools</groupId>
    <artifactId>blockhound</artifactId>
    <scope>test</scope>
</dependency>
```

```java
import org.junit.jupiter.api.BeforeAll;
import reactor.blockhound.BlockHound;

class BlockingIntegrationTest {

    @BeforeAll
    static void installBlockHound() {
        BlockHound.install();
    }
}
```

During tests, intentionally calling a blocking API on the event loop triggers `BlockingOperationError`. Once wrapped in `fromCallable(...).subscribeOn(boundedElastic())`, the operation executes on a worker and is no longer flagged by BlockHound as blocking on the event loop.

Tests to include:

1. Invoke the blocking service through an RSocket handler and confirm the execution thread name belongs to a scheduler worker, not the event loop.
2. Send a fast request concurrently with a slow JDBC request; the fast request must not wait for the entire JDBC duration.
3. Simulate a slow database and confirm timeouts are enforced at both Reactor and driver layers.
4. Cancel an in-flight request and confirm resources/transactions are released as supported by the driver.
5. Generate concurrent load and verify concurrency does not exceed configured limits.
6. Saturate the scheduler queue in a controlled way and verify the system returns errors/backpressure appropriately instead of growing memory unboundedly.
7. Verify tenant, principal, and correlation ID remain intact across scheduler switches.

BlockHound does not replace load testing or production observability. It detects a specific class of bug: calling blocking methods on threads marked non-blocking.

## 16. Common Mistakes

**Calling JDBC directly inside `@MessageMapping`.** The handler may run on the event loop; wrap synchronous calls with `fromCallable` and `subscribeOn(boundedElastic())`.

**Using `Mono.just(blockingCall())`.** The call executes before the Mono is created. Use `Mono.fromCallable` or `defer`.

**Using `publishOn` to offload the source call.** `publishOn` switches downstream; use `subscribeOn` to control where the blocking source runs.

**Using `Schedulers.parallel()` for JDBC.** This scheduler is for CPU-bound work; blocking can stall workers and trigger BlockHound errors.

**Assuming boundedElastic solves all overload.** It only isolates threads; you still need concurrency, queue, and connection pool limits.

**Calling `block()` in a handler.** This blocks the thread and breaks the reactive pipeline. Return `Mono`/`Flux` for the framework to manage.

**Calling `subscribe()` inside a handler.** The task detaches from the request lifecycle, and errors/cancellations stop propagating properly. Compose publishers or use a dedicated job system.

**Assuming timeout immediately halts JDBC/SDK.** Cancellation does not force blocking APIs to stop instantaneously. Configure timeouts in the driver/client.

**Creating a scheduler per request.** This defeats resource bounding and leaks threads. Use a shared scheduler or a bean scheduler with a clear lifecycle.

## 17. Key Takeaways

- Event loops serve network I/O and many streams; never run JDBC, SDK, or blocking HTTP calls directly on them.
- `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` is the core pattern for isolating a synchronous call.
- `Mono.just(blockingCall())` executes the call while building the pipeline; `fromCallable` defers until subscription.
- `subscribeOn` switches source subscription; `publishOn` switches downstream signals after the operator boundary.
- Use `parallel` for CPU-bound work and bounded elastic for blocking I/O; create dedicated schedulers to isolate dependencies when needed.
- Bound concurrency and queues to match database/HTTP pool capacity; bounded elastic does not replace quotas or business bulkheads.
- Reactor timeouts do not guarantee blocking APIs halt immediately; configure driver/SDK timeouts and manage resources properly.
- Spring handlers should return `Mono`/`Flux`, never calling `block()` or manual `subscribe()`.
- Use Reactor Context/context propagation when carrying security, tenant, trace, and logging across schedulers.
- BlockHound detects blocking on the event loop; complement it with load, timeout, cancellation, and observability tests.