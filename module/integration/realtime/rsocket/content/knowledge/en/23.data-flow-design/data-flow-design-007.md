# Isolating Blocking Work from the Event Loop and Bounding Execution Resources

RSocket is built around a reactive model and typically runs on a non-blocking transport such as Reactor Netty. A small number of event loop threads can serve many connections and streams concurrently. If a handler invokes synchronous JDBC, `Thread.sleep`, synchronous file reads, or a blocking HTTP client directly on an event loop, that thread cannot continue handling other network events while waiting. Consequently, latency rises across many requests, throughput drops, and connections may time out even when the server still has spare CPU.

The solution is not simply moving everything onto another scheduler. The application must accurately identify blocking segments, isolate them on a bounded scheduler, cap concurrent tasks and buffered elements, and configure timeouts and rejection policies under overload. With RSocket, backpressure throttles payload counts on a stream; it does not automatically turn a blocking call into a non-blocking one and does not bound all resources a single request may consume.

## 1. What Is the Event Loop's Job?

Transports such as TCP or WebSocket typically use an event loop for non-blocking I/O. One event loop thread can interleave handling incoming data, writing outgoing data, connection signals, and callbacks across many streams. Instead of waiting for an I/O operation to complete, the thread registers interest in the event and moves on to other work.

In a Spring Boot RSocket application, requests pass through the transport, RSocket protocol, message conversion, and handlers. Callbacks typically run on threads used by the transport/reactive pipeline; you should not assume every callback always executes on a fixed thread. Regardless, the core rule remains: never perform blocking operations on non-blocking transport threads.

```mermaid
flowchart LR
    A[Client A] --> E[Netty event loop]
    B[Client B] --> E
    C[Client C] --> E
    E --> D[RSocket frames and reactive handlers]
    D --> F{Has blocking I/O?}
    F -- No --> G[Continue non-blocking pipeline]
    F -- Yes --> H[Offload task to bounded scheduler]
    H --> I[Blocking worker pool]
    I --> J[Return result to reactive pipeline]
    J --> G
```

The event loop should be reserved for short, non-blocking work: reading/writing frames, forwarding signals, lightweight mapping, and coordinating publishers. An operation waiting on a database, file, socket, or lock can hold the thread far longer than it takes to process a frame.

## 2. Signs That Code Is Blocking

Operations that commonly need review:

- Synchronous JDBC, JPA/Hibernate, or database libraries that only provide blocking APIs.
- `RestTemplate`, `HttpURLConnection`, synchronous HTTP clients, or SDKs calling external services synchronously.
- `Files.readAllBytes`, `FileInputStream.read`, synchronous file writes, and filesystem calls with unpredictable latency.
- `Thread.sleep`, `Future.get`, `CountDownLatch.await`, `synchronized` holding locks for a long time, or waiting on semaphores.
- Calling `.block()` or `.toIterable()` on `Mono`/`Flux` inside a reactive handler/service.
- Encryption/decompression or very heavy CPU processing running for a long time on I/O threads.

Not every synchronous method call causes significant blocking; what matters is whether it can wait on external resources or occupy CPU long enough to stall the event loop. Conversely, a method returning `Mono` does not guarantee its internals are non-blocking. Inspect the dependency's implementation and execution threads.

Unsafe example:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    // Synchronous JDBC runs directly on the request-handling thread
    DeviceEntity entity = jdbcRepository.findById(query.deviceId());
    return Mono.just(mapper.toStatus(entity));
}
```

Wrapping an already-fetched result in `Mono.just(...)` does not make the JDBC call non-blocking. JDBC already ran before the `Mono` was created.

## 3. Do Not Call block() Inside a Reactive Pipeline

`block()` waits for a publisher to emit its result by holding the current thread. On an event loop, this can trigger blocking-detection errors or halt processing for other connections sharing the same event loop.

Do not write:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    DeviceEntity entity = deviceService.find(query.deviceId()).block();
    return Mono.just(mapper.toStatus(entity));
}
```

If the service is genuinely reactive, chain the publisher directly:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    return reactiveDeviceRepository.findById(query.deviceId())
        .map(mapper::toStatus);
}
```

If a dependency only has a blocking API, wrap the blocking call itself in a lazy publisher and assign an appropriate scheduler. Do not execute the call before constructing the publisher.

## 4. Using `subscribeOn` for Blocking Sources

For a synchronous API, the common Reactor pattern is `Mono.fromCallable(...)` combined with `subscribeOn(Schedulers.boundedElastic())`:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    return Mono.fromCallable(() ->
            jdbcRepository.findById(query.deviceId()))
        .subscribeOn(Schedulers.boundedElastic())
        .map(mapper::toStatus);
}
```

`Mono.fromCallable` defers invoking JDBC until subscription occurs. `subscribeOn` shifts subscription and source execution onto the chosen scheduler. Thus, the JDBC call runs on a `boundedElastic` worker while the event loop can continue handling network events.

The same pattern applies to blocking HTTP clients or synchronous SDKs:

```java
Mono<ExternalProfile> profile = Mono.fromCallable(
        () -> legacyProfileClient.fetch(userId))
    .subscribeOn(Schedulers.boundedElastic());
```

Do not wrap an already non-blocking API in `boundedElastic` just because it returns `Mono`/`Flux`. Switching schedulers does not increase reactive I/O throughput and can add unnecessary context switches.

## 5. Distinguishing `subscribeOn` and `publishOn`

Both operators affect threading, but they have different scopes:

| Operator | Primary Effect | Typical Placement |
|---|---|---|
| `subscribeOn(scheduler)` | Schedules subscription and upstream source execution | Near the blocking source to isolate |
| `publishOn(scheduler)` | Shifts processing of downstream signals from that operator onward | Before downstream processing that needs to run on another scheduler |

Example:

```java
Mono.fromCallable(() -> legacyClient.fetch(id))
    .subscribeOn(blockingIoScheduler)
    .map(this::toDomain)
    .publishOn(Schedulers.parallel())
    .map(this::performCpuTransformation);
```

In this example, the blocking call and the first mapping run on the scheduler selected by `subscribeOn`. After `publishOn`, subsequent operators run on the `parallel` scheduler when receiving signals. Placing `publishOn` after a blocking call cannot rescue that call if it already executed on the event loop before the pipeline switched threads.

Notes:

- `doOnNext`, `map`, or `flatMap` do not switch threads on their own.
- Multiple `subscribeOn` calls in the same pipeline are not a good way to split execution across stages; usually only one `subscribeOn` near the source needing a scheduler change is required.
- `publishOn` can create signal queues and prefetch; do not add it arbitrarily since it also consumes memory.
- Do not move every pipeline onto `parallel()`; that scheduler is meant for short CPU-bound work, not blocking I/O.

## 6. Choosing a Scheduler by Workload Type

Reactor provides several common schedulers:

| Scheduler | Purpose | Use For |
|---|---|---|
| `Schedulers.parallel()` | Worker pool for CPU-bound tasks | Pure CPU calculations and data transformations |
| `Schedulers.boundedElastic()` | Bounded worker pool and queue for blocking tasks | Legacy JDBC, synchronous SDKs, blocking filesystem I/O |
| `Schedulers.single()` | One shared sequential worker | Short tasks requiring serialization, where appropriate |
| `Schedulers.immediate()` | Executes immediately on the current thread | Special cases, not an offloading mechanism |
| `Schedulers.fromExecutorService(...)` | Scheduler wrapping an application-managed executor | Integrating specialized pools with explicit lifecycles |

Do not use `parallel()` to run JDBC or synchronous HTTP calls. One blocking task can occupy a CPU worker and slow down unrelated computations. Do not use `single()` for multiple potentially long-waiting I/O calls because one task will block every task queued behind it.

`boundedElastic()` is a convenient default for isolating blocking sources. However, it has thread and queue limits; under system overload, tasks may wait or be rejected. Measure and configure appropriate limits instead of treating the scheduler as an infinite resource.

## 7. Creating a Dedicated Scheduler for Blocking Dependencies

The global `boundedElastic()` scheduler can be shared across many types of work. If one legacy dependency is chronically slow, it can compete for workers and queue space with other blocking tasks. A dedicated scheduler establishes clearer resource boundaries:

```java
@Configuration
public class BlockingWorkConfiguration {

    @Bean(destroyMethod = "dispose")
    @Qualifier("legacyDatabaseScheduler")
    Scheduler legacyDatabaseScheduler() {
        return Schedulers.newBoundedElastic(
            12,      // maximum worker threads
            500,     // queued task cap per scheduler configuration
            "legacy-db");
    }
}
```

Inject the scheduler into the service owning the dependency:

```java
@Service
public class LegacyDeviceService {
    private final JdbcDeviceRepository repository;
    private final Scheduler databaseScheduler;

    public LegacyDeviceService(
            JdbcDeviceRepository repository,
            @Qualifier("legacyDatabaseScheduler") Scheduler databaseScheduler) {
        this.repository = repository;
        this.databaseScheduler = databaseScheduler;
    }

    public Mono<DeviceEntity> find(String id) {
        return Mono.fromCallable(() -> repository.findById(id))
            .subscribeOn(databaseScheduler);
    }
}
```

The numbers 12 workers and 500 queued tasks are only examples. Choose values based on the connection pool, dependency limits, processing duration, and memory budget. `destroyMethod = "dispose"` ensures Spring closes the scheduler when the application context stops.

Do not create `newBoundedElastic(...)` inside individual requests. Doing so spawns many unmanageable pools and invalidates application-level resource bounds.

## 8. Bounding Concurrency for Parallel Work

Offloading blocking calls off the event loop only solves where execution happens. If a single request spawns thousands of blocking calls at once, the scheduler's queue can still fill up and the backend dependency can overload.

Reactor's `flatMap` accepts a `concurrency` parameter to limit how many inner publishers are subscribed to concurrently. Example:

```java
Flux<DeviceStatus> statuses = Flux.fromIterable(deviceIds)
    .flatMap(id -> Mono.fromCallable(() -> jdbcRepository.findById(id))
        .subscribeOn(databaseScheduler)
        .map(mapper::toStatus),
        8, 1);
```

In this example, up to 8 inner publishers are processed concurrently within this subscription; the prefetch parameter `1` limits how many elements are requested ahead from each inner publisher. Choose concurrency based on database capacity and pool size, not on input ID count.

Other options:

- `concatMap` processes sequentially, suited when order must be preserved and only one inner task may run at a time.
- `flatMapSequential` allows concurrent processing while emitting results in source order; it may retain completed results while waiting for earlier items.
- `flatMap(mapper, concurrency, prefetch)` gives explicit control over concurrency and prefetch.

Concurrency within a single subscription is only a local bound. If 100 connections open requests simultaneously and each has concurrency 8, total active tasks can be much higher. Combine with process-wide limits, per-tenant limits, or bulkheads on shared dependencies.

## 9. Bounding Workers, Queues, and Admission Control

A stable system requires limits at multiple levels:

| Resource | Limiting Mechanism | Goal |
|---|---|---|
| Worker threads | Bounded scheduler/thread pool | Avoid spawning unbounded threads |
| Task queue | Capacity-bounded queue | Bound waiting work |
| Inner publishers | `flatMap` concurrency | Bound concurrent tasks in one pipeline |
| Database connections | Connection pool | Stay within database capacity |
| Requests/streams | Quotas or admission control | Prevent one caller from monopolizing all resources |
| Buffers | Bounded buffers and overflow policies | Avoid holding unbounded data when consumers are slow |
| Time | Timeouts/deadlines | Avoid holding resources indefinitely |

Admission control decides whether to accept additional work. When pools or queues approach thresholds, the server can fail fast with an overload/retryable error per contract rather than accepting every request and letting them queue indefinitely. For fire-and-forget, since the client receives no business response, separate metrics/audits and publish/quota policies are needed; do not use this interaction for work requiring acceptance confirmation unless another status mechanism exists.

Unbounded queues merely convert overload into higher memory usage and latency. Explicitly choose one of the policies: wait in a bounded queue, reject, drop old data, keep latest values, or persist durably in a broker/store. The policy must fit data semantics; never silently drop control commands or transactions that must be preserved.

## 10. Backpressure Does Not Replace Resource Bounds

RSocket uses demand to throttle how many payloads a peer may emit on a stream. Reactive Streams propagates demand via `Subscription.request(n)`; when a consumer processes slowly, it can reduce or pause requesting more data.

However, backpressure does not automatically solve the following:

- A single oversized payload.
- A handler making a blocking call on the event loop.
- A request spawning too many inner publishers.
- Many concurrent connections calling a database with a small pool.
- A scheduler with an oversized queue.
- Fire-and-forget having no response demand while still spawning substantial background work.

For request-stream or request-channel, let the pipeline preserve natural demand and avoid calling `subscribe()` manually inside handlers. If buffering is needed, configure explicit capacity and overflow strategy:

```java
events.onBackpressureBuffer(
    256,
    dropped -> metrics.incrementBufferOverflow(),
    BufferOverflowStrategy.ERROR);
```

This example caps the buffer at 256 elements and emits an error when full. Use `DROP` or `LATEST` only when the business allows losing older data; for control commands or data requiring preservation, reject or persist durably instead of silently dropping items.

`REQUEST_N` counts payloads, not bytes or blocking tasks. Even a small demand can permit large payloads or a single payload triggering resource-intensive work. Limit payload sizes and processing cost independently.

## 11. Example RSocket Handlers Combining Blocking I/O and Resource Bounds

Request-response using legacy JDBC:

```java
@Controller
public class DeviceHandler {
    private final LegacyDeviceService service;

    public DeviceHandler(LegacyDeviceService service) {
        this.service = service;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return service.find(query.deviceId())
            .switchIfEmpty(Mono.error(
                new DeviceNotFoundException(query.deviceId())))
            .map(mapper::toStatus);
    }
}
```

The handler does not manage schedulers itself because the service already isolates the JDBC call right at the blocking source.

Request-channel receiving events and writing to a synchronous library:

```java
@MessageMapping("events.ingest")
public Flux<IngestAck> ingest(@Payload Flux<DeviceEvent> events) {
    return events.flatMap(event ->
        Mono.fromCallable(() -> blockingEventStore.append(event))
            .subscribeOn(eventStoreScheduler)
            .map(result -> new IngestAck(event.id(), result.sequence())),
        4, 1);
}
```

This example caps active write operations within the subscription at four. If event order must be preserved, use `concatMap` or an explicit sequence/partition mechanism instead of `flatMap`.

## 12. Timeouts and Cancellation with Blocking Work

You can attach a timeout to a publisher:

```java
Mono<DeviceEntity> device = Mono.fromCallable(
        () -> jdbcRepository.findById(deviceId))
    .subscribeOn(databaseScheduler)
    .timeout(Duration.ofSeconds(2));
```

`timeout` limits how long the subscriber waits for a result. However, cancelling a subscription does not guarantee that every blocking library stops its operation immediately. JDBC drivers, SDKs, or filesystem calls may not respond to interrupts/cancellation. If the task keeps running after timeout, it still occupies a worker and may continue causing side effects.

Therefore, configure timeouts on the dependency itself:

- Connection timeouts and query timeouts for databases.
- Connect/read/call timeouts for HTTP clients or SDKs.
- Business-layer deadlines and lock wait limits.
- Library cancellation APIs where supported.

For write commands, a timeout does not reveal whether the operation committed. Use an idempotency key or operation ID to check status before retrying. Never automatically replay commands solely because the client timed out.

## 13. CPU-Bound Work and Blocking I/O Are Different Categories

Not every heavy task belongs on `boundedElastic`:

- **Blocking I/O:** time is mostly spent waiting on external resources; use `boundedElastic` or a dedicated blocking scheduler.
- **CPU-bound:** time is mostly spent computing; use `parallel()` or a specialized bounded CPU pool.
- **Non-blocking I/O:** API already returns `Mono`/`Flux` without blocking threads; keep the reactive pipeline and only switch schedulers for a specific reason.

Example running CPU processing after a blocking read:

```java
Mono<Report> report = Mono.fromCallable(() -> legacyRepository.load(id))
    .subscribeOn(databaseScheduler)
    .publishOn(Schedulers.parallel())
    .map(reportCalculator::calculate);
```

The repository call runs on the blocking I/O scheduler; computation after `publishOn` runs on the CPU scheduler. Do not perform heavy computations on an event loop, and do not push all I/O onto the CPU pool either.

## 14. Preserving Reactor Context and Security Context Across Scheduler Switches

In reactive applications, contextual data such as security principals, trace contexts, or correlation IDs are usually passed via Reactor Context rather than relying on a fixed thread's `ThreadLocal`. `subscribeOn` and `publishOn` change execution threads, but Reactor Context propagates along the subscription when the pipeline is built properly.

With reactive Spring Security, use `ReactiveSecurityContextHolder` or the corresponding integration; do not read principals from `ThreadLocal` on worker threads. For logging/tracing, use Micrometer Context Propagation or configured Reactor observability integrations if context needs to reach ThreadLocal-based libraries.

Avoid calling `subscribe()` manually inside services to spawn detached pipelines. Doing so can lose context, detach lifecycle from the request, prevent errors from reaching the caller, and hinder cancellation. Return the publisher for the calling layer to manage.

## 15. Limits per Dependency and per Caller

A thread-bounded scheduler does not replace database connection pool limits or per-tenant quotas. If a JDBC pool has 20 connections, creating 100 worker threads only leaves most workers waiting on connections. Size concurrency to match the pool and database capacity.

In multi-tenant systems, one tenant can generate heavy load and monopolize the pool. You can apply:

- Concurrent request or stream quotas per principal/tenant.
- Dedicated bulkheads for critical dependencies or tenants with different service tiers.
- Time-based rate limits for expensive routes.
- Admission control rejecting early when capacity is exhausted.
- Durable queues for background work that must be preserved.

If using Resilience4j Bulkhead or RateLimiter, configure concurrency, wait duration, and rejection policies together. Do not use unbounded waiting queues. For dependencies prone to hanging, combine timeouts with appropriate circuit breakers.

## 16. Testing for Blocking and Overload

Testing should include:

1. Verifying JDBC/SDK calls execute on the blocking scheduler, not the event loop.
2. Verifying purely reactive pipelines are not needlessly shifted onto blocking schedulers.
3. Sending many concurrent requests and verifying blocking tasks do not exceed configured concurrency.
4. Slowing down a dependency to observe queues, latency, and overload rejection behavior.
5. Cancelling requests or streams and verifying subscription cleanup; verifying whether underlying blocking tasks actually stop.
6. Testing timeouts at both Reactor and underlying dependency levels.
7. Testing request-channel when consumers are slow and buffers reach limits.
8. Testing fire-and-forget when send rates exceed processing capacity.
9. Verifying security/trace context remains intact after scheduler switches.
10. Running sustained load tests to detect unbounded queue growth, thread leaks, or pool exhaustion.

BlockHound can detect certain blocking calls on threads marked non-blocking in tests. BlockHound configuration must be compatible with your JDK, Reactor, and library versions; some calls known to be safe may need allowlisting. BlockHound complements load testing rather than replacing real measurements of latency, queues, and resources.

## 17. Metrics and Operational Diagnostics

Monitor at minimum:

- Event loop processing time and active connection/stream counts.
- Tasks submitted, running, queued, and rejected on blocking schedulers.
- Worker thread counts and scheduler queue utilization.
- Connection pool wait times, query latencies, and dependency timeouts.
- Requests/streams throttled by concurrency limits or admission control.
- Buffer occupancy, overflows, dropped items, and backpressure events.
- Error, cancellation, and retry rates plus p50/p95/p99 latency per route.
- Process CPU, heap, direct memory, and thread counts.

When latency spikes, identify whether the bottleneck is the event loop, scheduler queue, database pool, external dependency, or CPU. Simply raising thread caps can overload the database and increase context switching. Simply increasing queue capacity can make requests wait longer and retain more objects. Tune based on metrics and dependency limits.

## 18. Design Rules

1. Never invoke blocking APIs or `block()` on event loop/non-blocking threads.
2. Wrap synchronous calls in `Mono.fromCallable` or `Flux.defer` to defer execution.
3. Use `subscribeOn(boundedElastic)` or a dedicated blocking scheduler right at the blocking source.
4. Use `publishOn` to shift downstream processing; do not use it to mask a call that already blocked earlier.
5. Use `parallel()` for CPU-bound work and `boundedElastic` for blocking I/O.
6. Create shared schedulers as lifecycle-managed beans; never create pools per request.
7. Bound workers, queues, concurrency, connection pools, buffers, and per-caller quotas.
8. Combine RSocket backpressure with payload size limits and admission control.
9. Set timeouts on both the reactive pipeline and blocking dependencies; do not assume cancellation always stops I/O.
10. Return publishers for callers to manage, preserve Reactor Context, and test with BlockHound alongside realistic load.

Isolating blocking work from the event loop protects RSocket concurrency, while bounding schedulers, queues, concurrency, and dependency pools prevents work from merely shifting elsewhere and growing unchecked. When designed together, the application can maintain steadier latency under load and handle overload through explicit policies instead of stalling all connections.
