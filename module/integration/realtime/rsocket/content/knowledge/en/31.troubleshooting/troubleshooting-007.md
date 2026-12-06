# Timeouts Caused by Blocking Operations on the Event Loop

An RSocket application can suffer widespread timeouts even while the server is running and CPU has not hit 100%. A common cause is a blocking operation running on a Reactor Netty event-loop thread. Event loops must handle I/O for many connections; if one callback runs a synchronous database query, reads a file, blocks on `Future.get()`, or sleeps via `Thread.sleep()`, that thread cannot read frames, send responses, or process KEEPALIVE for other connections assigned to it.

In module `INTEGRATION_REALTIME_RSOCKET`, Spring handlers typically return `Mono` or `Flux`, yet returning a reactive type does not automatically make the code inside non-blocking. A synchronous call before the publisher is built, or an operator performing blocking work on the subscribing thread, can still stall the event loop. This article explains how to spot event-loop starvation, move blocking work onto bounded schedulers or switch to reactive APIs, and test that timeouts do not cascade across streams.

## 1. What Does the Event Loop Do in RSocket?

Reactor Netty uses event loops to handle I/O events for TCP and WebSocket connections. A single event-loop thread usually serves many channels rather than dedicating one thread per request. RSocket runs on top of that transport; when frames arrive, callbacks and reactive pipelines continue executing on the event-handling thread unless a scheduler boundary is introduced.

```text
Event loop thread
  ├─ read frames from connection A
  ├─ dispatch RSocket request A
  ├─ read frames from connection B
  ├─ process KEEPALIVE / CANCEL
  ├─ write response for connection C
  └─ receive data from connection D

If a callback blocks for 2 seconds:
  └─ other tasks on the event loop must wait
```

The key point is that one event loop serves multiple connections. If that thread is blocked, unrelated business streams can still be impacted because they share the same event-loop thread. Impact scope depends on event-loop count, channel distribution, and blocking duration.

## 2. Symptoms of Timeouts from Event-Loop Starvation

Symptoms typically appear together:

- Latency spikes and timeouts hit multiple unrelated routes or clients simultaneously.
- Simple requests slow down even when their own dependencies are healthy.
- KEEPALIVE frames, responses, and cancellations arrive late.
- Once a blocking task finishes, a burst of queued requests processes all at once.
- Thread dumps show `reactor-tcp-nio-*`, `reactor-http-nio-*`, or matching event-loop threads stuck in JDBC, file I/O, `Future.get()`, `Thread.sleep()`, or lock contention.
- CPU may stay low if threads are blocked waiting on I/O, or spike high if the event loop runs tight computation loops.

A telling clue is timeouts spreading to routes that share no database or downstream service. When a blocking call on the event loop pins a thread, every other channel served by that thread stalls too.

Not every timeout comes from the event loop. Also rule out pool exhaustion, slow downstreams, proxy idle timeouts, DNS, packet loss, GC pauses, and overloaded queues. Thread dumps captured during the timeout window are vital evidence to distinguish them.

## 3. Operations That Accidentally Block the Event Loop

Common culprits:

| Operation | Why it blocks or causes starvation |
|---|---|
| Synchronous JDBC/JPA/Hibernate | Waits on the database socket and executes queries on the calling thread. |
| `RestTemplate` or synchronous HTTP client | Thread waits for a response from another service. |
| `Files.readAllBytes`, `FileInputStream.read` | Waits on the filesystem or storage. |
| `Future.get()`, `CompletableFuture.join()` | Blocks waiting for another task to finish. |
| `Thread.sleep()` | Pins the thread without doing useful work. |
| `CountDownLatch.await()`, unbounded semaphore acquire | Synchronously waits on an I/O-handling thread. |
| `Mono.block()`, `blockFirst()`, `blockLast()` | Blocks on a reactive publisher synchronously; Reactor may throw on non-blocking threads. |
| Synchronized locks or lock contention | Waits for another thread to release a lock. |
| Slow synchronous logging/appenders | May block on file, console, or network sinks. |
| Long CPU loops / huge serialization | Not I/O blocking per se, yet hogs the event loop for too long. |

Calling `block()` on a Reactor non-blocking thread usually triggers an `IllegalStateException` warning. However, JDBC, `Thread.sleep()`, and other synchronous libraries do not necessarily throw immediately; they silently hold the event loop. Therefore, the absence of `block()` exceptions does not guarantee a pipeline is safe.

## 4. Reactive Types Do Not Make Synchronous Calls Non-Blocking

This is a widespread mistake in Spring RSocket handlers:

```java
@MessageMapping("inventory.lookup")
public Mono<Item> lookup(@Payload LookupRequest request) {
    // This call runs immediately when the method is invoked.
    Item item = blockingRepository.findById(request.itemId());

    return Mono.just(item);
}
```

The method returns `Mono<Item>`, yet `findById(...)` already executed synchronously before `Mono.just(...)` was constructed. If the method runs on an event-loop thread, the event loop is blocked before Reactor can schedule the publisher.

A `Mono` or `Flux` return type does not guarantee the work inside is non-blocking. Inspect the execution thread at the exact site of the source call.

Another wrong variation is calling blocking code inside a `map` lambda without switching schedulers:

```java
return requestMono
    .map(request -> blockingRepository.findById(request.itemId()));
```

`map` runs on whichever thread emits the upstream signal. If upstream emits on the event loop, the repository call runs on the event loop too.

## 5. Best Fix: Use Reactive APIs End-to-End

Whenever possible, replace blocking drivers/clients with reactive APIs so threads never wait idly for I/O.

Example with a reactive repository:

```java
@MessageMapping("inventory.lookup")
public Mono<Item> lookup(@Payload LookupRequest request) {
    return reactiveRepository.findById(request.itemId())
        .switchIfEmpty(Mono.error(
            new ItemNotFoundException(request.itemId())
        ))
        .timeout(Duration.ofSeconds(2));
}
```

In this example, the repository returns `Mono<Item>` using a reactive driver. While the database has not returned yet, no thread sits blocked synchronously; the publisher signals once I/O finishes. `timeout` caps the reactive caller's wait time, while the database/client still needs its own timeouts to cap connection-layer resources.

Common reactive sources:

- R2DBC instead of JDBC when database and driver support it.
- Reactive HTTP clients instead of synchronous clients.
- Reactive Redis/MongoDB clients instead of synchronous APIs.
- Appropriate reactive filesystem/stream APIs where supported by libraries and OS.

Do not wrap an already-reactive API inside `Mono.fromCallable()` just to "move it onto a scheduler." Return the native publisher directly to preserve cancellation, demand, and error propagation.

## 6. When Blocking Libraries Are Unavoidable: boundedElastic

If JDBC/JPA or a synchronous SDK cannot be replaced yet, isolate the blocking portion onto a scheduler designed for blocking work. `Schedulers.boundedElastic()` is Reactor's standard choice for blocking I/O waits, with thread counts and queues capped by scheduler settings.

```java
@MessageMapping("inventory.lookup")
public Mono<Item> lookup(@Payload LookupRequest request) {
    return Mono.fromCallable(() ->
            blockingRepository.findById(request.itemId())
                .orElseThrow(() ->
                    new ItemNotFoundException(request.itemId())
                )
        )
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(2));
}
```

`Mono.fromCallable(...)` defers execution until subscription. `subscribeOn(boundedElastic())` shifts subscription and callable execution onto the blocking-work scheduler. Thus the event loop stays free to serve other connections while a boundedElastic thread waits on the database.

### 6.1. Why Must You Use fromCallable?

Do not write:

```java
Item item = blockingRepository.findById(id).orElseThrow();
return Mono.just(item)
    .subscribeOn(Schedulers.boundedElastic());
```

The repository call already ran before `subscribeOn` was attached to the publisher. A scheduler cannot move an operation that already completed onto another thread.

Wrap the blocking call itself inside the callable:

```java
return Mono.fromCallable(() -> blockingRepository.findById(id))
    .subscribeOn(Schedulers.boundedElastic());
```

`Mono.defer(() -> Mono.just(blockingCall()))` only defers execution until subscription; if the subscriber is still the event loop, the call still blocks the event loop. `defer` does not choose a scheduler by itself.

### 6.2. Use Dedicated Schedulers to Cap Per-Dependency Contention

Shared `boundedElastic` works for small apps, yet multiple blocking dependencies can contend for the same pool. You can create a dedicated scheduler with explicit thread and queue caps:

```java
@Configuration
public class BlockingSchedulerConfig {

    @Bean(destroyMethod = "dispose")
    Scheduler legacyDatabaseScheduler() {
        return Schedulers.newBoundedElastic(
            24,      // thread cap
            500,     // queued task cap
            "legacy-db"
        );
    }
}
```

Use the lifecycle-managed scheduler:

```java
@Service
public class InventoryService {
    private final BlockingRepository repository;
    private final Scheduler legacyDatabaseScheduler;

    public InventoryService(
            BlockingRepository repository,
            Scheduler legacyDatabaseScheduler) {
        this.repository = repository;
        this.legacyDatabaseScheduler = legacyDatabaseScheduler;
    }

    public Mono<Item> find(String id) {
        return Mono.fromCallable(() ->
                repository.findById(id)
                    .orElseThrow(() -> new ItemNotFoundException(id))
            )
            .subscribeOn(legacyDatabaseScheduler);
    }
}
```

Thread caps should match connection pool capacity and dependency limits. If a JDBC pool has only 10 connections, creating 100 blocking threads mainly increases threads waiting for a connection. Queues must also be bounded; when full, reject or apply backpressure/load shedding per policy rather than queuing requests indefinitely.

Never create a new scheduler per request. Schedulers are shared resources that must be disposed on application shutdown.

## 7. Distinguish subscribeOn and publishOn

Both operators affect execution threads, yet they apply at different positions:

| Operator | Effect | Use when |
|---|---|---|
| `subscribeOn(scheduler)` | Schedules subscription and upstream source execution onto that scheduler. | Isolating a blocking source created with `fromCallable`, `fromRunnable`, or a deferred publisher. |
| `publishOn(scheduler)` | Switches downstream signals and operators after its position onto that scheduler. | Moving a downstream stage, such as CPU processing or a subsequent blocking step. |

Example where `subscribeOn` fits a blocking source:

```java
Mono<Item> item = Mono.fromCallable(() -> blockingRepository.find(id))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toResponse);
```

Example where `publishOn` switches a downstream step:

```java
Mono<Response> response = reactiveRepository.findById(id)
    .publishOn(Schedulers.boundedElastic())
    .map(entity -> legacyFormatter.formatBlocking(entity));
```

In the second example, the reactive repository runs natively; the `legacyFormatter` step after `publishOn` runs on boundedElastic. If blocking happens inside the source before `publishOn`, `publishOn` does not protect the source.

Common mistake:

```java
Mono<Item> item = Mono.fromCallable(() -> blockingRepository.find(id))
    .publishOn(Schedulers.boundedElastic());
```

The callable may already run on the subscribing thread before `publishOn` switches downstream signals. Use `subscribeOn` for blocking sources.

## 8. CPU-Bound Work Can Starve the Event Loop Too

I/O is not the only cause of timeouts. Long computation loops, huge payload encryption, heavy compression/decompression, or image processing on the event loop also monopolize the thread.

For CPU-bound work that can be split or run independently, use `Schedulers.parallel()` or a bounded CPU scheduler:

```java
return reactiveRepository.findById(id)
    .publishOn(Schedulers.parallel())
    .map(this::expensiveCalculation);
```

`parallel()` suits non-blocking CPU-bound work. Do not use it for JDBC or `Thread.sleep()`: parallel threads are non-blocking workers, and blocking there can starve the scheduler or trigger BlockHound errors.

If computation is very long, chunk work or cap concurrency so one task does not hog CPU too long. Increasing event-loop thread counts is not the root fix for an overlong callback.

## 9. Timeouts Do Not Automatically Interrupt Blocking Calls

A common misconception is thinking `.timeout(Duration.ofSeconds(2))` guarantees a blocking call stops after two seconds.

### 9.1. Blocking Before the Publisher Is Returned

```java
public Mono<Item> lookup(String id) {
    Item item = blockingRepository.find(id); // blocks right here
    return Mono.just(item).timeout(Duration.ofSeconds(2));
}
```

`timeout` cannot act because the method has not even returned a publisher to the caller yet. If the call takes 10 seconds, the calling thread stays pinned for 10 seconds before the timeout operator is even assembled.

### 9.2. Blocking Inside fromCallable Without Switching Schedulers

```java
return Mono.fromCallable(() -> blockingRepository.find(id))
    .timeout(Duration.ofSeconds(2));
```

The callable executes at subscription time. If subscription happens on the event loop, the event loop still blocks. `timeout`'s timer may fire on another scheduler, yet it cannot force an arbitrary synchronous API to halt immediately. The thread running the blocking call may remain tied up until the call returns or the API itself enforces timeout/cancellation.

### 9.3. Timeout After Offloading to boundedElastic

```java
return Mono.fromCallable(() -> blockingRepository.find(id))
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2));
```

The event loop is no longer held by the synchronous call. After two seconds, downstream receives `TimeoutException` and the subscription cancels. However, cancellation does not guarantee a JDBC driver or SDK aborts mid-flight immediately. Configure native query/socket timeouts on the dependency itself and clean up resources via lifecycle hooks.

Timeouts serve two distinct goals:

- **Cap reactive caller wait time:** stop waiting for results and emit a timeout error.
- **Cap dependency execution time:** tell the database/HTTP client/SDK to abort via its native timeout.

Both are needed with blocking clients. With only a reactive timeout, boundedElastic threads can remain pinned long after the caller timed out.

## 10. Thread Pools, Connection Pools, and Bulkheads

Moving blocking work to boundedElastic protects the event loop, yet resources remain finite. Coordinate limits across layers:

| Resource | Must bound | If unbounded |
|---|---|---|
| Blocking scheduler threads | Max thread count | Thread explosion, heavy context switching, high memory. |
| Scheduler queue | Max queued tasks | Request pile-up, rising latency, cascading timeouts. |
| JDBC connection pool | Max connections | Threads stall waiting for connections and pin the scheduler. |
| Downstream concurrency | Concurrent calls | Dependency overload and retry storms. |
| Payloads/buffers | Size and item count | Heap/direct memory growth, GC pauses, OOM. |

A practical design keeps blocking database concurrency within connection pool capacity, enforces bounded queues, and sets deadlines. When the scheduler queue fills, fail fast with controlled overload errors or use a bulkhead instead of queuing indefinitely.

## 11. Diagnose with Thread Dumps and BlockHound

### 11.1. Capture Thread Dumps During Timeouts

Take several thread dumps spaced closely apart during the incident. Inspect event-loop threads:

- Look for event-loop thread names such as `reactor-tcp-nio-*` or `reactor-http-nio-*` depending on transport/version.
- Are stack traces sitting in JDBC drivers, synchronous HTTP clients, filesystem calls, `Future.get()`, `Thread.sleep()`, or locks?
- Does the exact same stack trace repeat across consecutive dumps?
- Are multiple event-loop threads pinned by the same call path?

If stack traces change continuously inside heavy CPU computation, that suggests CPU starvation rather than I/O blocking. Use Java Flight Recorder or a profiler to inspect thread states, CPU hotspots, and lock contention.

Thread names vary with Reactor Netty versions and configuration. Identify threads by stack traces and actual thread factories rather than relying on one fixed prefix.

### 11.2. Use BlockHound in Tests

BlockHound detects many blocking operations running on threads marked non-blocking, making it especially useful with Reactor. Install and enable it in test suites or dev environments per version-compatibility instructions:

```java
@BeforeAll
static void installBlockHound() {
    BlockHound.install();
}
```

Illustrative test:

```java
StepVerifier.create(
        Mono.fromCallable(() -> {
            Thread.sleep(20);
            return "done";
        }).subscribeOn(Schedulers.parallel())
    )
    .expectError(BlockingOperationError.class)
    .verify(Duration.ofSeconds(3));
```

This test deliberately executes `Thread.sleep()` on a non-blocking scheduler to confirm BlockHound catches it. For production code, do not add `allowBlockingCallsInside(...)` just to turn tests green if the operation actually blocks the event loop. Only allowlist an exception when you fully understand its behavior, bounds, and why the library requires it.

BlockHound does not catch every form of starvation or every native library. Combine it with thread dumps, metrics, and integration tests.

### 11.3. Metrics to Monitor

Track:

- Event-loop pending tasks/queue depth if exposed by the transport.
- Handler execution time and latency by route/interaction model.
- Active and queued tasks on boundedElastic/dedicated schedulers.
- JDBC connection pool active/idle/pending counts and acquisition time.
- Timeouts, cancellations, and downstream errors.
- CPU, GC pauses, heap/direct memory, and thread counts.
- Open stream count and latency from client cancel to source cleanup.

Exact metric names depend on Reactor Netty, Micrometer, and metrics configuration. Confirm metrics are enabled and tagged with low-cardinality route/service tags; never put user IDs or tokens into metric labels.

## 12. Testing to Prove the Event Loop Is Not Blocked

Publisher unit tests verify scheduler switching, yet integration tests over RSocket are needed to verify impact on other connections.

### 12.1. Verify Execution Thread

```java
AtomicReference<String> threadName = new AtomicReference<>();

Mono<Item> result = Mono.fromCallable(() -> {
    threadName.set(Thread.currentThread().getName());
    return blockingRepository.find(id);
}).subscribeOn(Schedulers.boundedElastic());

StepVerifier.create(result)
    .expectNextCount(1)
    .verifyComplete();

assertThat(threadName.get()).contains("boundedElastic");
```

Asserting thread names can depend on scheduler/thread-factory naming and versions. For more resilient tests, assert the thread does not belong to known event-loop groups or use a dedicated named test scheduler.

### 12.2. Verify One Slow Request Does Not Block Other Routes

Create two routes:

- `legacy.lookup`: uses a blocking repository offloaded to boundedElastic.
- `health.ping`: returns a fast reactive response.

Have `legacy.lookup` wait on a latch in a test fixture, then call `health.ping` on another RSocket connection. Assert `health.ping` responds within its deadline while the lookup is still waiting. Then release the latch and confirm the lookup completes.

This test proves blocking work is isolated off the event loop. If both routes time out together, inspect scheduler boundaries and check whether any blocking code still runs before `subscribeOn`.

### 12.3. Verify Timeouts and Cancellation

- Configure a blocking call whose driver timeout exceeds the reactive timeout.
- Confirm the client receives the timeout on deadline.
- Confirm event-loop threads keep serving other routes.
- Observe whether the blocking worker stops or keeps running; do not assume cancel automatically interrupts SDKs.
- Confirm the driver timeout eventually releases the worker thread and connection.
- Verify cancellation propagates to reactive sources when supported.

## 13. Ordered Troubleshooting Workflow

1. **Confirm scope:** do timeouts affect one route or multiple routes/connections simultaneously?
2. **Capture thread dumps:** collect dumps while latency is elevated; look for event-loop threads waiting on I/O, locks, or computation.
3. **Find synchronous calls:** inspect JDBC/JPA, HTTP clients, filesystem I/O, `block()`, `Future.get()`, and logging.
4. **Pinpoint execution site:** does the call run before the publisher is built, inside a source callable, or inside a downstream operator?
5. **Apply the right fix:** prefer reactive APIs; otherwise wrap the exact call in `fromCallable` with `subscribeOn` onto a bounded scheduler.
6. **Set layered timeouts:** reactive timeout for callers and native timeouts for databases/HTTP/SDKs.
7. **Bound resources:** thread caps, queue caps, connection pools, concurrency, and deadlines.
8. **Cross-test:** verify one blocking request does not stall fast routes, and verify cancellation/cleanup.
9. **Monitor post-deploy:** latency, pending tasks, scheduler queues, pool waits, and timeout rates.

Do not attempt to fix this by raising timeouts or adding event-loop threads before hunting down blocking calls. Raising timeouts only makes callers wait longer; adding event-loop threads may temporarily mask symptoms without fixing thread starvation.

## 14. Common Wrong Fixes

- **Merely changing return type to `Mono`:** the blocking call already ran before the publisher was created.
- **Using `Mono.just(blockingCall())`:** the argument evaluates eagerly, so it still blocks.
- **Placing `publishOn` after a blocking source:** the source already ran on the event loop before the scheduler switched threads.
- **Using `Mono.defer` without switching schedulers:** defers invocation, yet keeps it on the same thread.
- **Using `Schedulers.parallel()` for JDBC:** CPU-bound workers get pinned by blocking I/O.
- **Creating a new scheduler per request:** leaks threads and loses lifecycle management.
- **Scaling boundedElastic threads without limits:** shifts starvation from the event loop to threads/memory/connection pools.
- **Adding only `.timeout(...)`:** the caller times out while the blocking call keeps pinning a worker.
- **Assuming cancellation rolls back side effects:** cancel does not undo committed transactions.
- **Over-broad BlockHound allowlists:** masks real blocking bugs.

## 15. Pre-Release Checklist

- RSocket handlers never invoke synchronous JDBC/JPA/HTTP/filesystem APIs directly on the event loop.
- No `block()`, `Future.get()`, `join()`, or `Thread.sleep()` inside reactive callbacks.
- Reactive drivers/clients are preferred end-to-end.
- Legacy blocking code is wrapped in `Mono.fromCallable`/`Flux.defer` appropriately and moved via `subscribeOn` onto a blocking-dedicated scheduler.
- Schedulers have thread and queue caps, are reused, and are disposed on lifecycle shutdown.
- Concurrency matches connection pool and downstream capacity.
- Native timeouts exist for databases/HTTP/SDKs alongside reactive caller timeouts.
- CPU-bound work is offloaded from the event loop with bounded concurrency.
- BlockHound or equivalent tests detect blocking on non-blocking threads.
- Integration tests prove fast routes are not stalled by blocking routes.
- Thread dumps/metrics are ready to diagnose production timeouts.
- Cancellation, timeout, and cleanup are not confused with business rollback.

## 16. Conclusion

Timeouts from event-loop blocking happen because a shared I/O thread gets held waiting on databases, HTTP, files, locks, or other synchronous work. A reactive return type does not automatically make blocking calls non-blocking. Prefer reactive APIs; when legacy blocking libraries are required, place the call inside `Mono.fromCallable(...)` and shift the source with `subscribeOn(Schedulers.boundedElastic())` or a bounded dedicated scheduler. `publishOn` only shifts downstream steps after its placement, and `timeout` or cancellation cannot guarantee immediate interruption of synchronous calls. Use thread dumps, BlockHound, metrics, and integration tests to ensure the event loop continues serving other connections while blocking work runs.
