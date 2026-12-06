# Distinguishing Synchronous APIs, Future, CompletionStage, and Reactive Streams

## 1. A NoSQL Read Operation Can Have Four Different Calling Contracts

A Java application serving parcel tracking needs to read order information from MongoDB, Redis cache, Cassandra scan history, and Neo4j shipping links. The four methods below appear to perform the same read task, but express different contracts:

```java
ShipmentView load(String tenantId, String shipmentId);

Future<ShipmentView> loadFuture(
    String tenantId, String shipmentId);

CompletionStage<ShipmentView> loadAsync(
    String tenantId, String shipmentId);

Publisher<ShipmentEvent> streamEvents(
    String tenantId, String shipmentId);
```

- **Synchronous**: the method returns a result or throws an exception when finished. With a synchronous driver, the caller typically **waits blocking** on I/O.
- **`Future<T>`**: a handle representing a future result; you can call `get()` to wait and `cancel()` to request cancellation, but it lacks rich standard combinators.
- **`CompletionStage<T>`**: represents a completed result or error, allowing you to compose tasks with `thenApply/thenCompose/thenCombine` and callbacks without forcing the caller to invoke `get()`.
- **Reactive Streams `Publisher<T>`**: a signal source of `0..N` elements, completion, or error, with `Subscription.request(n)` for downstream to express **demand** and `cancel()`.

The lesson **"Distinguishing Synchronous APIs, Future, CompletionStage, and Reactive Streams"** belongs to the **Asynchronous and Reactive** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java accesses document, key-value, wide-column, and graph NoSQL databases via MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling. This lesson focuses on the **execution model, flow control, and resource lifecycle** of Java APIs, without assuming every database has the same driver or the same backpressure semantics.

**Learning objectives:**

1. Distinguish async, non-blocking I/O, threading, and Reactive Streams.
2. Choose return types `T/Future/CompletionStage/Publisher` based on **single or multiple elements**, latency, and data throttling needs.
3. Write Java `Future` and `CompletableFuture` properly with timeouts, errors, and cancellation.
4. Understand the `Publisher/Subscriber/Subscription` protocol, `onNext/onError/onComplete`, and `request(n)`.
5. Use Reactor `Mono/Flux`, understand lazy/cold/hot, `map/flatMap`, `subscribeOn/publishOn`.
6. Compose NoSQL drivers without blocking the event-loop or losing transactions/sessions.
7. Design bounded concurrency, retry, idempotency, pagination, and observability.
8. Write unit/integration tests for backpressure, cancel, timeout, errors, and large datasets.

**Core principle:** merely changing the return type to `Mono<T>` or `CompletableFuture<T>` **does not automatically make a blocking operation non-blocking**, does not make I/O free, and does not automatically create resource bounds.

## 2. Independent Conceptual Axes

An API should be analyzed along multiple axes:

| Axis | Question | Example |
| --- | --- | --- |
| **Synchronous/asynchronous** | Must the caller wait for the function to finish? | `T` vs `CompletionStage<T>` |
| **Blocking/non-blocking** | Does the thread sleep/wait for I/O or yield control to do other work? | JDBC/sync driver vs async network driver |
| **Cardinality** | One result or multiple records? | `Mono<Order>` vs `Flux<Event>` |
| **Demand/backpressure** | Does downstream request chunks before upstream sends them? | `Subscription.request(n)` |
| **Eager/lazy** | Does I/O start when creating the object or upon subscribing? | `supplyAsync` vs `Mono.defer` |
| **Threading/scheduler** | Which thread does the callback run on? | `thenApply`, `publishOn`, driver I/O thread |
| **Lifecycle** | When are connections, cursors, and transactions canceled/closed? | `try-with-resources`, `usingWhen` |

### 2.1. Comparison Table

| Criterion | Synchronous API `T` | `Future<T>` | `CompletionStage<T>` | `Publisher<T>` |
| --- | --- | --- | --- | --- |
| Caller receives | Result | Handle to one result | Completion stage of one result | Signal source |
| Blocking caller | Possibly | Not at submit time; `get()` blocks | Not when composing; `join()` blocks | No need to wait when assembling pipeline; signals may be synchronous |
| Number of items | According to type `T` | 1 result (may be a list) | 1 result (may be a list) | 0 to N `onNext` |
| Async composition | Manual orchestration | Limited | `thenCompose/thenCombine` | `flatMap/concatMap` and operators |
| Demand protocol | No | No | No | `request(n)` |
| Cancellation | API-specific | `cancel` best effort | Implementation-dependent; `CompletableFuture` has cancellation | `Subscription.cancel` best effort |
| Error | Throw | `ExecutionException` via `get` | Exceptional completion | `onError` terminal |
| Suitable for | Simple CRUD | Legacy executor tasks | Multiple one-shot operations | Streams, pipelines, backpressure |

**A `Publisher` is not async by default**: `Flux.range(1,10)` can emit elements directly on the thread calling `request(n)`. Reactive Streams is a **signaling/demand protocol**, whereas threading is an implementation choice.

### 2.2. Async Is Not Necessarily Faster in Latency

A Redis query taking 15 ms does not automatically shrink to 1 ms when using callbacks; async allows one thread to serve multiple pending I/O tasks and can improve **concurrency/throughput** for suitable workloads. CPU, database capacity, network, and memory remain the limiting resources.

### 2.3. Offloading Blocking Differs from a Non-Blocking Driver

```text
HTTP event-loop  -> submit task -> ExecutorService -> blocking MongoDB sync call
      |                                  |
      | returns quickly                 | worker waits for DB
      v                                  v
serve next request                  complete future later
```

The caller may receive a `Future` immediately, yet the worker is still blocked. Conversely, a non-blocking driver uses callbacks/event-loops to handle responses without keeping a worker thread sleeping for each pending I/O.

Java 21+ provides virtual threads, making it easier for many synchronous blocking I/O workloads to scale concurrency, but they **do not increase database capacity**, do not create backpressure, and still require bounding connection pools and in-flight requests.

## 3. Synchronous: Good for Simple Tasks, Should Not Block the Event-Loop

A synchronous read port:

```java
record ShipmentView(String shipmentId, String status) {}

interface BlockingShipmentReader {
    ShipmentView findById(
        String authenticatedTenantId,
        String shipmentId
    );
}

final class ShipmentService {
    private final BlockingShipmentReader reader;

    ShipmentService(BlockingShipmentReader reader) {
        this.reader = reader;
    }

    ShipmentView load(
        String tenantId, String shipmentId
    ) {
        ShipmentView shipment =
            reader.findById(tenantId, shipmentId);

        if (shipment == null) {
            throw new IllegalArgumentException(
                "Shipment not found");
        }
        return shipment;
    }
}
```

In a synchronous MongoDB/Redis/Neo4j call, `findById` typically waits for the socket/database to return a response, keeping the caller thread occupied in a waiting state. On a servlet server with sufficient threads, this can be completely reasonable. On a Spring WebFlux/Netty event-loop, calling a synchronous driver directly can cause **one slow query to block numerous requests** sharing the same I/O thread.

### 3.1. Synchronous Does Not Mean Always Fetching One Row

```java
List<ShipmentView> loadAllShipments();
```

If the method above materializes millions of records, the heap can fill up even though the repository returns the correct result. Whether sync or async, page size, cursor, limit, timeout, and load testing are necessary when results are large.

### 3.2. Transaction Boundaries Are Often Easier to See

```text
Open session/transaction
  -> execute query (blocks)
  -> map to DTO
  -> commit/close
  -> return DTO
```

When switching to async/reactive, **never** close the session immediately after the method returns a stage/publisher if the query will continue executing later. The lifecycle must encompass the actual result consumption phase.

## 4. `Future<T>`: A Handle for a Pending Result

`java.util.concurrent.Future<T>` has:
- `get()`: waits for completion, **blocks** the caller.
- `get(timeout, unit)`: stops waiting and throws `TimeoutException` if not yet done.
- `isDone()/isCancelled()`: checks state, not a callback.
- `cancel(mayInterruptIfRunning)`: requests cancellation; may not stop I/O that has already been sent.

### 4.1. `ExecutorService` Example

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class FutureReadExample {
    static ShipmentView read(
        BlockingShipmentReader reader,
        String tenantId, String shipmentId
    ) throws Exception {
        ExecutorService executor =
            Executors.newFixedThreadPool(4);

        try {
            Future<ShipmentView> task = executor.submit(
                () -> reader.findById(tenantId, shipmentId)
            );

            try {
                return task.get(500, TimeUnit.MILLISECONDS);
            } catch (TimeoutException timeout) {
                task.cancel(true);
                throw timeout;
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The example creates the executor inside the method to illustrate the full lifecycle; **production must reuse an application-managed bounded executor**, rather than opening a thread pool per HTTP request.

### 4.2. Caller Timeout Differs from Database Timeout

`get(500ms)` stops **waiting** after 500 ms; it does not guarantee the query did not run or the write did not commit. `cancel(true)` may interrupt the worker but does not necessarily roll back a database operation. Alongside caller timeout, you must configure the driver's request timeout, retry budget, and idempotency for writes.

### 4.3. Weakness of Plain `Future` When Composing Operations

If you need to read two `Future`s from MongoDB and Redis, the application often has to call `get()` twice, manually track deadlines, unwrap `ExecutionException`, and manage cancellation. If workers wait on each other inside a small pool, there is also a risk of deadlock due to **thread starvation**. `Future` lacks standard combinators for declarative composition, which is the motivation for `CompletionStage`.


## 5. `CompletionStage<T>`: Composing Asynchronous Tasks

`java.util.concurrent.CompletionStage<T>` expresses a result or error that will be completed. Commonly used combinators:

| Operation | Role | Note |
| --- | --- | --- |
| `thenApply` | Transform `T` into `R` | Callback may run on the thread completing the stage |
| `thenCompose` | `T -> CompletionStage<R>` and flatten | Suitable for two dependent I/Os |
| `thenCombine` | Combine results from two stages | Both sources need independent initiation to overlap |
| `exceptionally` | Handle errors with a fallback value | Can mask incidents if used too broadly |
| `handle` | Transform success or failure | Must distinguish business vs infrastructure errors |
| `whenComplete` | Observe success/error | Often used for metrics/logging |
| `thenApplyAsync` | Move callback to an executor | Specify a bounded executor when needed |

`CompletableFuture<T>` implements **both `Future<T>` and `CompletionStage<T>`**. However, not every `CompletionStage` is a `CompletableFuture` that a caller can arbitrarily complete or cancel.

### 5.1. `thenApply` and `thenCompose` Are Not the Same

```java
import java.util.concurrent.CompletionStage;

interface AsyncShipmentStore {
    CompletionStage<ShipmentView> findShipment(
        String tenantId, String shipmentId
    );
}

interface AsyncHistoryStore {
    CompletionStage<String> findLatestEvent(
        String tenantId, String shipmentId
    );
}

final class StageComposition {
    static CompletionStage<String> latest(
        AsyncShipmentStore shipments,
        AsyncHistoryStore events,
        String tenantId, String shipmentId
    ) {
        return shipments.findShipment(
                tenantId, shipmentId
            ).thenCompose(shipment ->
                events.findLatestEvent(
                    tenantId, shipment.shipmentId()
                )
            );
    }
}
```

`thenCompose` flattens the result into `CompletionStage<String>`. Using `thenApply` with a callback returning a stage produces `CompletionStage<CompletionStage<String>>`: a nested stage not properly composed.

### 5.2. Combining Two Independent Sources

```java
record ShipmentAndEta(
    ShipmentView shipment,
    String eta
) {}

CompletionStage<ShipmentAndEta> loadTogether(
    AsyncShipmentStore shipments,
    AsyncHistoryStore etaStore,
    String tenantId, String shipmentId
) {
    CompletionStage<ShipmentView> base =
        shipments.findShipment(tenantId, shipmentId);

    CompletionStage<String> eta =
        etaStore.findLatestEvent(tenantId, shipmentId);

    return base.thenCombine(eta, ShipmentAndEta::new);
}
```

Both calls were initiated before `thenCombine`, so they can run concurrently if the adapters actually dispatch requests immediately. Do not treat MongoDB and Redis results as **sharing a transaction/snapshot** just because two stages are combined.

### 5.3. Stages Have No Backpressure

A `CompletionStage<List<Row>>` still completes only **once**, carrying the entire list. The consumer cannot call `request(20)` via this API to request only 20 rows per batch. If you want page-by-page, use `CompletionStage<Page<Row>>` with an explicit cursor; if you want demand-driven streaming, use a `Publisher` supported by the driver.

### 5.4. Callbacks Can Stall I/O Threads

`thenApply` without the `Async` suffix may execute on the thread that completes the stage. With a driver/event-loop, heavy data parsing or calling a blocking API inside the callback can slow down the entire connection group. When needed, use `thenApplyAsync(fn, managedExecutor)`; do not offload every blocking task to the default common pool without bounds.

## 6. `CompletableFuture`: Eager Scheduling, Timeout, and Errors

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<ShipmentView> offloadBlocking(
    BlockingShipmentReader reader,
    Executor boundedBlockingExecutor,
    String tenantId, String shipmentId
) {
    return CompletableFuture.supplyAsync(
        () -> reader.findById(tenantId, shipmentId),
        boundedBlockingExecutor
    );
}
```

`supplyAsync` schedules the work **immediately when called**, without waiting for a subscription. This is **offloading blocking I/O to worker threads**, not yet a native non-blocking driver. The executor must have appropriate bounded capacity and queue size.

### 6.1. Timeout Does Not Mean the Database Stopped

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<ShipmentView> withDeadline(
    CompletableFuture<ShipmentView> original
) {
    return original.orTimeout(
        500, TimeUnit.MILLISECONDS
    );
}
```

`orTimeout` completes the future exceptionally after the deadline if unfinished; it **does not guarantee stopping the query or rolling back a dispatched write**. It mutates `original` itself; if multiple consumers share the future, the timeout can affect all of them.

`completeOnTimeout(defaultValue,...)` further turns an error into a default value. Use fallback only for secondary components such as a displayed ETA, not as a payment receipt or to conclude "the write did not happen."

### 6.2. Errors Propagate Through the Completion Channel

`exceptionally` can produce a fallback, `handle` handles both success and error, and `whenComplete` records logs/metrics. When someone calls `get()`, errors may be wrapped in `ExecutionException`; `join()` usually wraps in `CompletionException`. Unwrap to classify timeouts, validation, auth, network failures, retryable errors, and unknown write outcomes.

`CompletionStage` has no generic `cancel()` method. `CompletableFuture.cancel()` changes the future's state but does not promise to cancel the actual DB operation.

## 7. Reactive Streams: The `Publisher/Subscriber/Subscription` Contract

Reactive Streams for JVM defines:

```java
// Simplified form; do not redeclare in a project.
interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T value);
    void onError(Throwable failure);
    void onComplete();
}
interface Subscription {
    void request(long n);
    void cancel();
}
interface Processor<T, R>
    extends Subscriber<T>, Publisher<R> {}
```

```mermaid
sequenceDiagram
    participant D as Downstream Subscriber
    participant U as Upstream Publisher
    D->>U: subscribe(subscriber)
    U-->>D: onSubscribe(subscription)
    D->>U: request(2)
    U-->>D: onNext(row1)
    U-->>D: onNext(row2)
    Note over D,U: Demand exhausted, row3 must not be emitted yet
    D->>U: request(1)
    U-->>D: onNext(row3)
    U-->>D: onComplete()
```

Rules:
1. The Subscriber receives the `Subscription` via `onSubscribe`.
2. Total `onNext` signals must not exceed the requested demand.
3. `request(n)` must have `n > 0`; `request(0)` or a negative number is a protocol violation and is signaled with `onError` per the specification.
4. A Publisher may emit **fewer** items than demanded and then terminate with `onComplete` or `onError`.
5. Each subscription ends with **one** terminal signal; no further emissions after a terminal signal.
6. Signals to a subscriber must be **serialized**; never invoke `onNext` concurrently without synchronization.
7. `cancel` is a stop/cleanup request, not a transaction rollback.
8. `null` is not a valid item in Reactive Streams.
9. A publisher may be hot, cold, or support only a single subscriber; never assume every publisher replays or can be re-subscribed.

### 7.1. Java `Flow` Is a Different Type Family

`java.util.concurrent.Flow.Publisher/Subscriber/Subscription` since Java 9 has similar semantics, but is not the same Java type as `org.reactivestreams.Publisher` used by Reactor/Spring. Connecting these ecosystems requires a bridge/adapter rather than direct casting. The Neo4j Java Driver provides reactive APIs via Java Flow and via Reactive Streams in different packages depending on version.

## 8. Backpressure: `request(n)` and Resource Limits

```text
Without backpressure:
DB: 20,000 rows/s -> unbounded queue -> worker: 100 rows/s
                       (heap growth)

With throttling:
subscriber request(20) -> publisher sends rows per demand
processing done -> subscriber requests more
```

Reactor example using `BaseSubscriber`:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class DemandExample {
    static void demonstrate() {
        Flux.range(1, 5)
            .doOnRequest(n ->
                System.out.println("demand=" + n))
            .subscribe(new BaseSubscriber<Integer>() {
                @Override
                protected void hookOnSubscribe(
                    Subscription subscription
                ) {
                    request(1);
                }

                @Override
                protected void hookOnNext(Integer value) {
                    System.out.println("received=" + value);
                    request(1);
                }

                @Override
                protected void hookOnComplete() {
                    System.out.println("done");
                }
            });
    }
}
```

The `Flux.range` source is synchronous, showing that the reactive protocol **does not mandate I/O or a separate thread**. On a real driver, `request(1)` may be too small and create overhead; measure batch/prefetch sizes.

### 8.1. Demand Does Not Equal Disk Reads

The driver may prefetch pages, the network has socket buffers, operators like `flatMap/publishOn` have internal queues, and the database has its own server-side processing. `request(10)` limits **the number of `onNext` signals delivered to the subscriber**, not a promise that the disk only reads 10 rows or memory holds strictly at most 10 objects.

### 8.2. `subscribe()` Often Requests Unbounded Demand

Many `Flux.subscribe(...)` overloads with lambdas request `Long.MAX_VALUE` (effectively unbounded) by default. To manage demand, use `BaseSubscriber`, bounded-concurrency operators, or an explicit policy.

An unbounded `onBackpressureBuffer()` merely shifts pressure onto the heap. If a hot source cannot slow down, set a bounded buffer, an overflow strategy, and deliberate rules for dropping data or blocking the producer.

## 9. Project Reactor's `Mono` and `Flux`

- `Mono<T>`: terminates with 0 or 1 element, or an error.
- `Flux<T>`: 0..N elements; may never terminate for live sources.
- `map`: synchronous transformation of each value.
- `flatMap`: creates inner publishers and merges results; may execute concurrently or reorder items.
- `concatMap`: preserves inner publisher order, with lower concurrency.
- `take(n)`: takes `n` elements then attempts to cancel the upstream subscription.
- `collectList`: collects all elements into RAM; must be bounded on large streams.
- `timeout`: signals an error on deadline; does not guarantee canceling a DB write.
- `retryWhen`: can re-subscribe to the source and **re-run side effects**.

### 9.1. `map` Differs from `flatMap`

Suppose `repository.findById(id)` returns `Mono<ShipmentView>`:

```java
Flux<String> ids = Flux.just("S-1", "S-2", "S-3");

Flux<ShipmentView> result =
    ids.flatMap(repository::findById);
```

This is an illustrative snippet (`repository` is an application variable), not a standalone runnable method. Using `map(repository::findById)` produces an unflattened `Flux<Mono<ShipmentView>>`.

### 9.2. Concurrency and Ordering

```java
Flux<ShipmentView> concurrent =
    ids.flatMap(repository::findById, 8);

Flux<ShipmentView> ordered =
    ids.concatMap(repository::findById);
```

`flatMap(...,8)` caps concurrent inner publishers to 8 **at this operator**, not as a system-wide quota. `concatMap` guarantees emission order matching the input source, though it may reduce throughput; `flatMapSequential` can combine concurrency with ordering via buffering.

### 9.3. `Mono.just(blockingCall())` Is Not Reactive

```java
// WRONG if called on an event-loop: the method already blocked before creating the Mono.
Mono<ShipmentView> incorrect =
    Mono.just(blockingReader.findById("SHOP-A", "S-101"));
```

A `Mono` object does not automatically make the code computing its value non-blocking. When only a blocking API is available, bridge it with a dedicated scheduler (covered later).

## 10. Cold/Hot Sources and Double Subscription

```java
import reactor.core.publisher.Mono;

Mono<String> deferred = Mono.defer(() -> {
    System.out.println("starting work at subscribe");
    return Mono.just("value");
});
```

`Mono.defer` creates a source **per subscription**. Many cold reactive database queries issue a new query for each subscriber. A `Publisher` from the Cassandra Java Driver may also be **cold yet unicast/single-subscription**, so you must not arbitrarily subscribe twice to the same instance.

### 10.1. A Write Can Run Twice

```java
// Pseudocode: writeOperation() creates a cold publisher with a side effect.
Mono<Void> write = writeOperation();
write.subscribe();
write.subscribe(); // May send two writes.
```

`retryWhen`, HTTP retries, or two subscriptions can also re-trigger a write operation. Only idempotency/operation IDs, conditional writes, and appropriate DB transactions protect correctness; `Mono` does not guarantee exactly-once execution.

### 10.2. `cache/share` Has Costs and Semantics

`share` lets multiple subscribers share an upstream subscription; `cache` can replay/retain data and terminal signals. Caching a `Flux` returning millions of rows can blow up memory. For hot Pub/Sub, data emitted before subscription may not replay; for Kafka/Redis Streams, design consumer offsets/acks explicitly.

### 10.3. Resources Must Live Within Subscription Lifecycle

Do not open a Mongo/Neo4j session/transaction outside the pipeline, return a `Flux`, and close the session when the method returns. Because I/O may not start before `subscribe`, the session will close too early or leak indefinitely if no one subscribes. Use `usingWhen`, resource-scoped operators, or the driver's transaction framework, ensuring cleanup on `complete`, `error`, and `cancel`.


## 11. Bridging Synchronous APIs to Reactor: Isolate Blocking, Do Not Pretend It Is Non-Blocking

When a project only has a synchronous driver or SDK, it can still be integrated into a Reactor pipeline to maintain compatibility. A common pattern:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

final class BlockingToReactiveAdapter {
    private final BlockingShipmentReader blockingReader;

    BlockingToReactiveAdapter(
        BlockingShipmentReader blockingReader
    ) {
        this.blockingReader = blockingReader;
    }

    Mono<ShipmentView> findById(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return Mono.fromCallable(() ->
                blockingReader.findById(
                    authenticatedTenantId, shipmentId
                )
            )
            .subscribeOn(Schedulers.boundedElastic())
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Shipment not found")
            ));
    }
}
```

Key points:

- `fromCallable` **defers the invocation** until subscription.
- `subscribeOn(boundedElastic())` shifts source execution onto a scheduler suited for blocking work, avoiding blocking the Netty event-loop.
- The database code still **blocks a thread** while waiting for I/O; this is a blocking adapter, not a native reactive driver.
- `boundedElastic` has pool/queue bounds depending on Reactor release and configuration; under overload, latency can still rise, queues can fill, or tasks can be rejected.
- `Mono.fromCallable` returning `null` completes empty; `switchIfEmpty` expresses not-found according to the example contract.
- Never use `Schedulers.parallel()` for blocking I/O. That scheduler is primarily intended for short CPU-bound tasks.

### 11.1. `subscribeOn` and `publishOn` Differ

```text
Source (fromCallable blocking read)
    |
    | subscribeOn(boundedElastic)
    v
Execute read on boundedElastic thread
    |
    v
map (CPU-light)
    |
    | publishOn(parallel)
    v
Further CPU transformations
```

`subscribeOn` affects the subscribe/upstream source context, whereas `publishOn` switches the execution context for downstream operators from that point onward. Placing `publishOn` **after a blocking call has already occurred** does not save the event-loop. Do not sprinkle schedulers arbitrarily at every step because context switching also incurs cost.

### 11.2. `Mono.just(blockingCall())` Is an Anti-Pattern

```java
// Wrong: blockingCall executes immediately when the expression is evaluated.
Mono<ShipmentView> bad =
    Mono.just(blockingReader.findById("SHOP-A", "S-101"));
```

`Mono.just` only wraps an **already computed value**; it does not defer computation. On an event-loop serving many clients, this bug is very dangerous even though the `Mono` return signature looks right.

### 11.3. Java 21 Virtual Threads Are Another Option

In services running Java 21+, virtual threads can make synchronous I/O ergonomic in programming model when drivers/JDK fit. However, you must still bound DB connections, in-flight queries, total rows, retry storms, and memory. Not every library avoids pinning/carrier-thread contention equally; evaluate real workloads before choosing virtual threads or end-to-end reactive.

## 12. Bridging `CompletionStage` to `Mono`: Lazy or Eager?

If a driver has a one-shot async API:

```java
import reactor.core.publisher.Mono;

final class StageToMonoAdapter {
    private final AsyncShipmentStore store;

    StageToMonoAdapter(AsyncShipmentStore store) {
        this.store = store;
    }

    Mono<ShipmentView> read(
        String tenantId, String shipmentId
    ) {
        return Mono.fromCompletionStage(() ->
            store.findShipment(tenantId, shipmentId)
        );
    }
}
```

The `Supplier` overload of `Mono.fromCompletionStage` creates the stage **upon subscription** (in Reactor versions supporting this overload). If you write:

```java
CompletionStage<ShipmentView> alreadyStarted =
    store.findShipment("SHOP-A", "S-101");

Mono<ShipmentView> wrapper =
    Mono.fromCompletionStage(alreadyStarted);
```

I/O may have **already started** before `subscribe`, because creating a stage is not necessarily lazy. How many subscribers share the stage and whether work is canceled depends on the adapter/implementation, rather than automatically issuing a new request per subscriber.

### 12.1. Cancellation When Bridging Has No Single Universal Rule

In certain Reactor versions, `cancel` can propagate to `Future/CompletableFuture` when using `fromFuture` or `fromCompletionStage`. However:
- A `CompletionStage` may not support cancel via its generic API.
- Canceling a future does not guarantee the database request was aborted.
- The driver may have already sent a write or closed a transaction before the cancel signal arrived.
- Details of overloads/suppress-cancel flags vary across Reactor releases.

Verify your **Reactor version** and driver behavior instead of claiming categorically that "canceling Mono = canceling SQL/NoSQL query."

### 12.2. Turning a Multi-Element Stream into One `CompletionStage` Materializes Data

A `Flux<Row>` can be converted to `Mono<List<Row>>` via `collectList()`, and then to a future via the corresponding API. However, this **materializes every row**. Only do this when max rows/bytes are bounded beforehand:

```java
Mono<java.util.List<String>> bounded =
    eventIds.take(100)
        .collectList();
```

`eventIds` is a `Flux<String>` produced from an authorized/partition-bounded source. `take(100)` requests at most 100 items downstream, but upstream may prefetch according to the driver; page size/timeout/response bounds are still needed.

## 13. MongoDB: Synchronous Driver vs Reactive Streams Driver

MongoDB Java has synchronous and Reactive Streams access paths. Pick the right artifact/driver version; **do not grab synchronous `MongoCollection` and assume returning `Flux` makes it non-blocking**.

### 13.1. MongoDB Reactive Streams Driver Returns `Publisher`

Example (assuming a reactive collection and proper indexes):

```java
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

final class MongoReactiveShipmentReader {
    private final MongoCollection<Document> collection;

    MongoReactiveShipmentReader(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    Mono<Document> findOne(
        String tenantId, String shipmentId
    ) {
        return Mono.from(
            collection.find(
                and(
                    eq("tenantId", tenantId),
                    eq("_id", shipmentId)
                )
            ).first()
        );
    }

    Flux<Document> recent(
        String tenantId, int maxRows
    ) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException(
                "maxRows must be in 1..100");
        }

        return Flux.from(
            collection.find(eq("tenantId", tenantId))
                .sort(descending("eventTime"))
                .limit(maxRows)
        );
    }
}
```

`Mono.from` takes at most one document from a `Publisher`; `Flux.from` handles streams. The MongoDB query still needs **indexes, tenant predicate, sorting, and server-side limit**: backpressure does not make an unindexed collection scan cheap.

### 13.2. Spring Data Reactive MongoDB

`ReactiveMongoTemplate` and reactive repositories can return `Mono`/`Flux` in Spring Data MongoDB, with framework-supported transaction/session/codec/error translation. Do not apply a transaction from synchronous `MongoTemplate` onto `ReactiveMongoTemplate` and assume the transaction context transfers automatically. The reactive transaction context is tied to the framework's subscription/context; use a compatible transaction operator/manager.

### 13.3. MongoDB Resources Do Not Close When the Method Returns

If a pipeline reads a cursor across multiple pages, let it be consumed and cleaned up according to the driver/subscription lifecycle. `take(n)` can request cursor cancellation, but does not promise the server immediately has no remaining work or that responses have flushed; test cursor lifecycle and server metrics.

## 14. Redis: `ReactiveRedisTemplate`, Cache, and Streams

Spring Data Redis reactive APIs typically run over Lettuce reactive connections and return `Mono`/`Flux`. A `GET` is a **one-shot Mono**, whereas iterating `SCAN` or reading a stream can emit multiple elements.

```java
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.ScanOptions;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveTrackingCache {
    private final ReactiveStringRedisTemplate redis;

    ReactiveTrackingCache(
        ReactiveStringRedisTemplate redis
    ) {
        this.redis = redis;
    }

    Mono<String> latestStatus(
        String tenantId, String shipmentId
    ) {
        String key =
            "tracking:" + tenantId + ":" + shipmentId;
        return redis.opsForValue().get(key);
    }

    Flux<String> scanTrackingKeys() {
        return redis.scan(
            ScanOptions.scanOptions()
                .match("tracking:*")
                .count(100)
                .build()
        ).take(100);
    }
}
```

- `get` normally returns `Mono.empty()` if the key does not exist; distinguish **cache miss** from `onError` caused by timeout/ACL/cluster failure.
- `scan` uses a cursor and supports streaming; `count(100)` is a **hint to SCAN**, not an exact key count per command. `take(100)` truncates output; it does not guarantee the entire keyspace was scanned.
- Never use `KEYS tracking:*` on a large keyspace to replace `SCAN` just because it is easier to write.
- Redis Pub/Sub is push-based and does not persist messages like a durable queue with ACK; do not assume a reactive stream adds durability or upstream backpressure.
- Redis Streams have consumer groups, pending entries, and `XACK`; reactive operators do not automatically acknowledge messages after effects succeed.

### 14.1. Cache Error Differs from Cache Miss

```java
Mono<String> status = redis.opsForValue().get(key)
    .switchIfEmpty(Mono.just("CACHE_MISS"));
```

`switchIfEmpty` handles only **empty success**. If Redis times out, `onError` must still be classified. You may fall back to the MongoDB base table when the cache is optional, but never blindly fall back if Redis holds idempotency/lock/session state with different integrity guarantees.

## 15. Cassandra: Sync `ResultSet`, Async `CompletionStage`, and Reactive `Publisher`

Apache Cassandra Java Driver 4.x offers multiple execution models:

| Read Path | Common API | Behavior to Remember |
| --- | --- | --- |
| Synchronous | `session.execute(statement)` | `ResultSet` iterator may auto-fetch the next page and block |
| Asynchronous | `session.executeAsync(statement)` | `CompletionStage<AsyncResultSet>`; `fetchNextPage` fetches pages explicitly |
| Reactive | `session.executeReactive(statement)` | Reactive `Publisher` emitting `ReactiveRow`, demand throttles returned rows |

### 15.1. Reactive Query

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

import reactor.core.publisher.Flux;

final class CassandraReactiveHistory {
    private final CqlSession session;

    CassandraReactiveHistory(CqlSession session) {
        this.session = session;
    }

    Flux<String> statuses(BoundStatement statement) {
        return Flux.defer(() ->
            Flux.from(session.executeReactive(statement))
                .map(row -> row.getString("status_code"))
        );
    }
}
```

The example assumes the statement is prepared with a **full partition key**, consistency, timeout, and page size per business contract. Use `Flux.defer` so each subscription creates a **new reactive result set**: some driver implementations have a **cold, unicast, single-subscription-only** contract. Do not reuse the same `Publisher` instance across two subscribers if the driver forbids it.

### 15.2. Page-by-Page Async Is Still Useful Without Reactive Streams

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(boundStatement);

CompletionStage<AsyncResultSet> second =
    first.thenCompose(page -> {
        if (!page.hasMorePages()) {
            return java.util.concurrent
                .CompletableFuture.completedFuture(page);
        }
        return page.fetchNextPage();
    });
```

This is one-shot async **per page**, fitting an HTTP API that fetches one page and returns a cursor. `AsyncResultSet.currentPage()` reads rows of the current page without auto-fetching another; by contrast, a `ReactiveResultSet` can be consumed via `request(n)`.

Do not switch to reactive just to call `fetchNextPage`; if the consumer only needs one page, async `CompletionStage` is usually simple enough.

### 15.3. Reactive Writes Must Be Subscribed Even When Returning No Rows

An `INSERT` executed reactively may **emit no `onNext`**, signaling only `onComplete` or `onError`. Use `then()`/completion to ensure the command was subscribed and completed:

```java
Mono<Void> completedWrite =
    Flux.from(session.executeReactive(writeStatement))
        .then();
```

If you merely call `session.executeReactive(writeStatement)` inside `doOnNext` with **no one subscribing to the returned Publisher**, the command may never execute. Furthermore, completion does not prove other stores committed or other replicas converged; it still depends on write consistency/durability.

## 16. Neo4j: Keep the Session Alive Until the Stream Ends

Neo4j Java Driver provides sync, async, and reactive APIs. In modern releases, the `org.neo4j.driver.reactivestreams` package uses Reactive Streams, while `org.neo4j.driver.reactive` is the Java Flow family. The example below uses the **Reactive Streams variant**; verify your exact dependency/driver release.

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class Neo4jReactiveHubs {
    private final Driver driver;
    private final String database;

    Neo4jReactiveHubs(
        Driver driver, String database
    ) {
        this.driver = driver;
        this.database = database;
    }

    Flux<String> reachableHubIds(
        String tenantId, String sourceHub
    ) {
        String cypher = """
            MATCH (h:Hub {
                tenantId: $tenantId,
                hubId: $sourceHub
            })-[:NEXT_HOP*1..3]->(destination:Hub)
            WHERE destination.tenantId = $tenantId
            RETURN DISTINCT destination.hubId AS hubId
            LIMIT 100
            """;

        return Flux.usingWhen(
            Mono.fromSupplier(() ->
                driver.session(
                    ReactiveSession.class,
                    SessionConfig.forDatabase(database)
                )
            ),
            rxSession ->
                Mono.fromDirect(
                    rxSession.run(
                        cypher,
                        Map.of(
                            "tenantId", tenantId,
                            "sourceHub", sourceHub
                        )
                    )
                )
                .flatMapMany(ReactiveResult::records)
                .map(record ->
                    record.get("hubId").asString()
                ),
            ReactiveSession::close
        );
    }
}
```

`Flux.usingWhen` allocates the session **at subscription time** and guarantees cleanup on complete/error/cancel according to the resource lifecycle. `ReactiveResult.records()` emits records from Cypher. Never call `block()` on a Spring WebFlux event-loop and wrap it back into a `Mono`.

**Correctness warning:** the example checks tenant only on start/destination; a graph may contain **intermediate nodes belonging to another tenant**. A multi-tenant graph must check all intermediate paths/relationships or model safe relationship types at write time. `*1..3` bounds path length, while `LIMIT 100` limits rows only after `DISTINCT`: the database may still evaluate many paths. Reactive backpressure **does not replace** bounded traversal, tenant isolation, or `EXPLAIN/PROFILE`.

### 16.1. Managed Reactive Transactions Can Retry

With `executeRead/executeWrite`, the callback may be re-invoked after a transient failure depending on driver release. Some implementations may even have emitted some records before retrying; check exact version behavior. Do not place external side effects (sending payments, writing Redis, emails) inside a callback lacking idempotency, and do not assume every `onNext` arrives strictly once when the driver retries a streaming transaction.

### 16.2. A Reactive Result Is Not Valid After the Session Closes

Do not return a `ReactiveResult` object and close the session at the end of the method; the caller will subscribe later and fail because the resource is no longer valid. Map to DTOs **inside the reactive chain**, within the same resource scope and transaction scope.


## 17. Error Handling and Empty Data: Do Not Turn `onError` into `onComplete`

In a reactive stream, three states matter:

```text
Data present:
  onSubscribe -> onNext(Order) -> onComplete

No data (successful read):
  onSubscribe -> onComplete

Read failure:
  onSubscribe -> onError(DatabaseTimeoutException)
```

`Mono.empty()` represents a result with **no items when the source completes successfully**. It differs from authorization errors, driver timeouts, partition unavailability, or query validation errors.

### 17.1. `switchIfEmpty` and `onErrorResume` Solve Different Problems

```java
import reactor.core.publisher.Mono;

Mono<String> cacheValue(
    Mono<String> redisLookup
) {
    return redisLookup
        .switchIfEmpty(Mono.just("NOT_CACHED"));
}
```

`switchIfEmpty` handles only empty success. If Redis fails, the pipeline still emits `onError`. When cache is optional and **MongoDB is authoritative**, conditional `onErrorResume` may read MongoDB instead; however, classify cache timeouts accurately and never mask authentication errors, data corruption, or mandatory consistency requirements.

```java
Mono<String> optionalCacheRead(
    Mono<String> cache,
    Mono<String> authoritativeFallback
) {
    return cache.onErrorResume(
        error -> isRecoverableCacheFailure(error),
        error -> authoritativeFallback
    );
}
```

`isRecoverableCacheFailure` is a **policy helper the application must define**, not built into Reactor. Never use `onErrorResume(error -> Mono.empty())` on all errors and return "order not found" when the backend is actually unavailable.

### 17.2. Errors Can Travel Through Multiple Wrappers

| Model | Error Channel | What to Watch |
| --- | --- | --- |
| Synchronous | `throw` | Error appears immediately on call |
| `Future` | `get()` throws `ExecutionException` or other error | Unwrap cause, handle `get` timeout separately |
| `CompletionStage` | Exceptional completion | Callback handles `CompletionException` or wrapped error |
| `Mono/Flux` | `onError` terminal | Error does not mean empty; handle inside chain |
| Cross-store pipeline | Error may originate in a secondary source | Is the fallback valid per the business contract? |

An API returning success with no items must be **proof of a successful read against the proper source/consistency**, not a catch-all exception handler.

### 17.3. Retry Can Re-Subscribe and Duplicate Side Effects

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<Void> writeWithRetry(Mono<Void> write) {
    return write.retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isRetryableFailure)
    );
}
```

`isRetryableFailure` is an illustrative policy method. **Only retry writes when truly idempotent or backed by an operation receipt/conditional write**. For counter increments, payment events, Redis `INCR`, Cassandra `COUNTER`, or transaction callbacks with side effects, network timeouts can happen **after the write has committed**; arbitrary retries duplicate effects.

`retryWhen` can re-subscribe to a cold `Publisher`, re-executing the query/command. For reads, retries must still keep a budget and recognize data may have changed between attempts; it does not create a snapshot.

## 18. Deadlines and Cancellation Across HTTP, Reactor, Driver, and Database

An HTTP request can have multiple time limits:

```mermaid
flowchart LR
    HTTP[HTTP client timeout] --> API[Java API deadline]
    API --> REACT[Reactor timeout / cancel]
    REACT --> DRIVER[Driver request timeout / cancel]
    DRIVER --> DB[Server-side query timeout]
    DB --> ACK[Response / commit / failure]
```

Timeouts must be designed as an **end-to-end budget**, not completely independently. If the HTTP gateway expires after 2 seconds while the driver has a 10-second timeout and multiple retries, tasks can keep holding connections long after the client left.

### 18.1. Reactor `timeout` and `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<ShipmentView> bounded(
    Mono<ShipmentView> query
) {
    return query
        .timeout(Duration.ofMillis(500))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Record cancellation metric; no raw user IDs.
            }
        });
}
```

On timeout, `timeout` signals an error downstream and usually cancels the upstream subscription per operator semantics. However, that **does not** prove the database stopped reading or rolled back a write. The source driver, network, and server may still have work in flight.

### 18.2. Cancellation and Business Effects

Suppose:
1. The client sends a POST requesting shipment confirmation.
2. The Java subscriber starts a `Mono<Void>` writing a Neo4j projection.
3. The client disconnects.
4. Downstream cancels.
5. Neo4j already received the query and may commit.

When the client retries the request, the system must rely on **operation ID/idempotency/receipt** to decide whether the operation already ran. Never treat subscription cancellation as "not written" or "rolled back."

### 18.3. A Timeout Should Not Become a Retry Storm

A cluster failover can cause thousands of `Mono`s to time out and retry simultaneously. If all use unbounded `retryWhen`, load spikes precisely when the backend is weakest. Exponential backoff/jitter, concurrency caps, circuit breakers/bulkheads where appropriate, metrics, and a **total deadline cap** are required.

## 19. Bounded Concurrency, CPU-Bound Work, and Operator Prefetch

Reactive Streams backpressure regulates elements between operators, but does not automatically solve **every** resource limit:

| Resource | Limiting Mechanism |
| --- | --- |
| Concurrent DB requests | Bounded `flatMap` concurrency, pool/request caps |
| Driver connection pool | Max connections, acquisition timeout, metrics |
| Server query cost | Partition/index/graph depth/paging, read timeout |
| JVM heap | No unbounded `collectList`, bounded buffers |
| CPU mapping | Scheduler/CPU quota, avoid blocking in I/O threads |
| HTTP response | Max rows/bytes/time, network write backpressure |
| Retry | Max attempts, jitter, total deadline |
| Multi-tenant quotas | Per-tenant in-flight requests and API limits |

### 19.1. Bounding Inner Reads

```java
import reactor.core.publisher.Flux;

Flux<ShipmentView> loadMany(
    Flux<String> shipmentIds,
    ReactiveShipmentPort store,
    String tenantId
) {
    return shipmentIds
        .take(500)
        .flatMap(
            id -> store.findById(tenantId, id),
            8
        );
}
```

`ReactiveShipmentPort` is an application interface defined in the next section. `flatMap(...,8)` limits concurrent inner subscriptions to 8 at that operator; `take(500)` avoids requesting an infinite list of IDs. However, it can still emit **500 results**, without bounding response bytes if each item is huge. Combine with indexes/pagination and size limits.

### 19.2. `publishOn` May Prefetch

Some Reactor operators reshape demand and use prefetch to improve throughput. `publishOn` can maintain a queue between upstream and downstream; `flatMap` can subscribe to multiple inner publishers. Therefore measure:
- Actual in-flight requests/rows.
- Buffer sizes and allocations.
- p95/p99 latency, GC/heap.
- Server CPU/IO/network.
- Cancel/timeout rates under load.

Do not take `request(1)` at the final subscriber as proof that upstream network only has one row in flight if multiple operators prefetch.

### 19.3. CPU-Bound Mapping and Blocking Work Need Proper Schedulers

If `map` performs CPU-intensive parsing, it runs on whichever thread carries the current signal, possibly a driver I/O thread. Shift the work onto an appropriate executor/scheduler, without treating `boundedElastic` as a dumping ground for all CPU-heavy operations. `parallel` fits bounded CPU-bound tasks; `boundedElastic` fits bridging blocking I/O. Depending on release, scheduler implementation/virtual-thread behavior can differ; measure in practice.

## 20. From Driver to WebFlux: Who Subscribes, Who Closes the Response?

A standard Spring WebFlux application **returns `Mono` or `Flux` to the framework**, rather than calling `subscribe()` manually inside a controller and immediately returning `200 OK`.

### 20.1. Port Without Exposing Driver Implementation

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

record TrackingView(
    String shipmentId,
    String status,
    String eta
) {}

interface ReactiveShipmentPort {
    Mono<ShipmentView> findById(
        String authenticatedTenantId,
        String shipmentId
    );

    Flux<ShipmentView> history(
        String authenticatedTenantId,
        String shipmentId,
        int limit
    );
}
```

The port describes **cardinality and business read contracts**, without forcing the domain to return raw MongoDB `Document`, Cassandra `Row`, Neo4j `Record`, or Redis bytes. The adapter owns codecs, sessions, consistency, retries, and query limits.

### 20.2. Composition with Primary Source and Optional Cache

```java
import reactor.core.publisher.Mono;

final class TrackingService {
    private final ReactiveShipmentPort shipments;
    private final ReactiveTrackingCache cache;

    TrackingService(
        ReactiveShipmentPort shipments,
        ReactiveTrackingCache cache
    ) {
        this.shipments = shipments;
        this.cache = cache;
    }

    Mono<TrackingView> load(
        String tenantId, String shipmentId
    ) {
        return shipments.findById(tenantId, shipmentId)
            .flatMap(shipment ->
                cache.latestStatus(tenantId, shipmentId)
                    .defaultIfEmpty("NOT_CACHED")
                    .map(cached ->
                        new TrackingView(
                            shipment.shipmentId(),
                            shipment.status(),
                            cached
                        )
                    )
            );
    }
}
```

This example **propagates error signals** when Redis fails rather than silently treating failure as a cache miss. If the cache may degrade, add a policy-governed `onErrorResume`. If read-after-write guarantees are needed for shipment status, reading only an eventual Redis cache may be insufficient; querying authoritative MongoDB first is an intentional choice.

### 20.3. HTTP Streaming Differs from `collectList`

An endpoint returning `Flux<ShipmentView>` can be serialized by the framework in multiple ways:
- A JSON array may require framing and waiting until completion before the client treats the response as complete.
- NDJSON or Server-Sent Events can flush per record, suited for streaming.
- Loading the entire `Flux` into a `List` before returning loses bounded-memory benefits.
- Proxies/gateways/clients also have their own buffering, timeouts, and line limits.

Define the HTTP representation and real network backpressure. Do not assume "controller returns Flux" guarantees the client receives every row immediately or can hold connections indefinitely.

### 20.4. Do Not Call `subscribe` and Abandon Lifecycle Control

```java
// Anti-pattern in a WebFlux controller:
service.save(shipment).subscribe();
return Mono.just("saved");
```

`Mono.just("saved")` completes almost immediately without waiting for the write to succeed; errors may be ignored and cancellation/transactions are detached from the HTTP response. Better is to **return a chain dependent on write completion**:

```java
Mono<String> saveAndReply(
    Mono<Void> saveOperation
) {
    return saveOperation.thenReturn("saved");
}
```

`thenReturn` emits only when `saveOperation` completes successfully; errors still propagate downstream. Do not treat HTTP 200 as proof of a cross-store commit if async projections to Redis/Neo4j remain.

## 21. Transactions, Consistency, and Side Effects Across Multiple Stores

None of the four API styles (sync/Future/Stage/Publisher) provides a distributed transaction across MongoDB, Redis, Cassandra, and Neo4j.

```text
MongoDB write succeeds
   |
   v
Neo4j projection update begins reactively
   |
   +-- timeout --> Unknown whether it was applied
   |
   v
Redis cache invalidation may fail
```

Chaining operations sequentially with `flatMap` does not make the chain an ACID transaction across stores. When step three fails, the first two steps may already be committed.

### 21.1. Managed Transactions and Retries Need Idempotency

- MongoDB reactive transactions have session/transaction boundaries within the reactive context.
- Neo4j `executeRead/executeWrite` callbacks may re-execute on transient failures.
- Cassandra consistency levels/conditional writes have their own semantics; a reactive `Publisher` does not make multiple CQL writes atomic.
- Redis pipelines/transactions/Lua/Streams have their own constraints; Reactor `then` does not replace `MULTI/EXEC`, scripting, or idempotency.

When cross-store updates are required, consider **transactional outbox**, idempotent consumers, projection watermarks, compensating actions, or a different data model. Never place unguarded external side effects directly inside a retryable callback.

### 21.2. `onComplete` Is Publisher Completion, Not Proof All Replicas Converged

A write Publisher emitting `onComplete` means the request completed **according to the command/driver contract**. It does not by itself prove:
- MongoDB GSIs/secondary indexes are updated.
- A Cassandra read replica will immediately see the write under arbitrary consistency.
- Redis cache has been invalidated.
- The Neo4j graph projection has processed the event.
- Every downstream event had exactly-once delivery.

Specify write concern/consistency, transaction commit, durability, outbox status, and product-specific watermarks explicitly.

## 22. Decision Tree: Which API Style for an Access Pattern?

| Problem | Usually Suitable Choice | Why |
| --- | --- | --- |
| Read one MongoDB document, small sync service | Synchronous driver | Simple, sufficient for moderate concurrency |
| Need to overlap two independent reads into one DTO | `CompletionStage` | Single-result combinators, no streaming protocol needed |
| Legacy `ExecutorService` returning a task handle | `Future` | Present in legacy APIs; bridge to Stage when composing |
| HTTP GET one Cassandra page with cursor | `CompletionStage<AsyncResultSet>` or stage returning page DTO | Fetches one page, explicit continuation |
| Stream many Cassandra rows by consumer demand | Reactive `Publisher<ReactiveRow>` | Demand/backpressure for multi-element streams |
| Spring WebFlux + Reactive MongoDB/Redis | Native `Mono/Flux` drivers | End-to-end non-blocking if no blocking is injected |
| Neo4j graph query with many slowly processed records | Reactive driver or paged async | Controls fetch/records, still requires bounded Cypher |
| Driver only has a blocking API in WebFlux | `fromCallable().subscribeOn(boundedElastic())` | Bounded bridge, not native non-blocking |
| Critical POST write needing idempotency | Stack-appropriate API **plus** receipt/conditional write | Async/reactive types do not protect retries |
| Java 21+ synchronous API with high I/O concurrency | Virtual threads may fit | Easy to write; still requires quotas and performance testing |

### 22.1. Sequential Decision Flow

```mermaid
flowchart TD
    A[How many elements does the use case read?] --> B{Single result or stream?}
    B -->|One / one page| C{Need to compose async I/O?}
    C -->|No| D[Sync or virtual threads if suitable]
    C -->|Yes| E[CompletionStage or Mono per stack]
    B -->|Continuous multiple rows| F{Does consumer need demand/backpressure?}
    F -->|Yes| G[Reactive Publisher with supporting driver]
    F -->|No / bounded dataset| H[Paging + async or bounded sync]
    G --> I[Verify query, prefetch, cancel, transaction]
    E --> I
    H --> I
    D --> I
```

**Conditions more important than API type:** determine the read pattern, partition/index, consistency, cost, concurrency, deadline, and error semantics. For example, a Cassandra `SELECT` omitting the partition key can still be expensive even if returning `Flux`, and an unindexed MongoDB `find` remains slow even with a native reactive driver.


## 23. Testing Boundaries of Sync, Future, Stage, and Reactive Streams

Testing is divided into:
1. **Unit tests** for ordering, composition, demand, error mapping, and cancellation signals.
2. **Integration tests** against MongoDB/Redis/Cassandra/Neo4j with exact driver versions/topologies to inspect query execution, session lifecycle, timeouts, and retries.
3. **Controlled load/failure tests** for slow consumers, connection pool exhaustion, failover, DB backpressure, network disconnects, and memory limits.

A mocked `Flux.just(...)` can prove the application maps records correctly, **not native driver backpressure or cursor cleanup**. Likewise, `CompletableFuture.completedFuture` does not prove a real SDK call is non-blocking.

### 23.1. Unit Testing `request(n)` with Reactor Test

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

final class BackpressureTest {

    @Test
    void sendsOnlyAccordingToDemand() {
        StepVerifier.create(Flux.range(1, 3), 0)
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(2)
            .expectNext(2, 3)
            .verifyComplete();
    }

    @Test
    void errorIsNotEmptyResult() {
        StepVerifier.create(
            Flux.<String>error(
                new IllegalStateException("backend unavailable")
            )
        )
        .expectError(IllegalStateException.class)
        .verify();
    }
}
```

`StepVerifier.create(..., 0)` starts with **0 demand**. The test then requests one item, then two items, proving the stream is consumed according to demand. This is a **unit test of `Flux.range`**, not proof that Cassandra sent strictly three network rows; that requires integration/load tests.

### 23.2. Testing Time Without Real Waiting

Reactor Test provides `StepVerifier.withVirtualTime(...)` to test many scheduler/time-based operators when properly configured. Example:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

final class TimeoutOperatorTest {
    @Test
    void timesOutWithoutRealSleep() {
        StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofSeconds(5))
                .timeout(Duration.ofSeconds(2))
        )
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify();
    }
}
```

Virtual time tests verify **operator-level timeouts**; they cannot simulate whether a real database committed when a network response is lost. Testing driver cancellation requires fault injection or a real environment, not just checking Reactor's cancel signal.

### 23.3. Test Matrix

| ID | Scenario | What Must Be Proven |
| --- | --- | --- |
| R01 | Sync driver on a normal servlet thread | Caller waits for I/O per contract |
| R02 | Sync driver called on Netty event-loop | Blocking/latency detected; not treated as reactive |
| R03 | `Future.get()` before completion | Caller blocks |
| R04 | `Future.get(timeout)` expires | Timeout stops waiting; does not promise stopping DB request |
| R05 | `Future.cancel(true)` | Best-effort cancellation; driver behavior verified |
| R06 | `thenApply` with function returning Stage | Creates nested stage, does not flatten |
| R07 | `thenCompose` | Returns result after dependent I/O in order |
| R08 | `thenCombine` two independent stages | Both results combined; does not promise same snapshot |
| R09 | `thenApply` doing CPU-heavy work on completion thread | Impact on driver event-loop detected |
| R10 | `supplyAsync` called without `get` | Task may already have started (eager) |
| R11 | `CompletableFuture.orTimeout` | Future fails after deadline; DB task may continue |
| R12 | `Mono.fromCompletionStage(() -> stage)` | Stage is created only upon subscribe |
| R13 | Bridging null stage result to Mono | Does not emit `onNext(null)`, obeys empty semantics |
| R14 | `request(0)` or `request(-1)` | Publisher signals protocol error per specification |
| R15 | No `request` | No `onNext` before demand |
| R16 | `request(2)` with 5-row source | Does not emit more than two rows before further request |
| R17 | Publisher runs out of data before demand fulfilled | `onComplete` can arrive after emitting fewer than requested |
| R18 | Publisher errors | `onError` terminal, no further data emitted |
| R19 | Subscriber `cancel` mid-stream | Upstream requested to clean up; does not claim rollback |
| R20 | `Flux.range` on caller thread | Reactive can emit synchronously |
| R21 | Default lambda `subscribe()` | Analyze that demand may be unbounded |
| R22 | Unbounded `onBackpressureBuffer` | Test detects memory risk; use bounded buffer |
| R23 | Subscribing twice to a cold Publisher | Source may run twice |
| R24 | Single-subscriber Cassandra reactive result | Never subscribe twice to the same result set |
| R25 | `Mono.cache()` on a large stream | Has memory/TTL policy, does not retain infinitely |
| R26 | `Mono.just(blockingCall())` on event-loop | Blocking occurs at assembly before subscription |
| R27 | `fromCallable.subscribeOn(boundedElastic)` | Blocking is isolated from event-loop |
| R28 | `publishOn` placed after blocking source | Does not make an already-blocked source safe |
| R29 | Blocking executor queue saturation | Has concurrency bound and signals failure/latency |
| R30 | `flatMap` with concurrency 8 | No more than eight inner publishers active at operator |
| R31 | `flatMap` sources finishing out of order | Does not promise preserving source order |
| R32 | `concatMap` | Results preserve input order per semantics |
| R33 | `collectList` on large data | Has `take/page/byte` bounds, avoiding OOM |
| R34 | MongoDB reactive driver `find().first` | `Mono` 0/1 and proper connection lifecycle |
| R35 | MongoDB unindexed `find` | Reactive does not rescue poor query plan |
| R36 | Missing Redis key | `Mono.empty` distinguished from `onError` |
| R37 | Redis `SCAN` cursor | Demand/cursor works, count is a hint |
| R38 | Cassandra `executeAsync()` | `CompletionStage<AsyncResultSet>`, next page not auto-fetched |
| R39 | Cassandra `executeReactive(INSERT)` unsubscribed | Write may not be sent; test must subscribe completion |
| R40 | Cassandra reactive read slow consumer | Prefetch/pages/buffers measured, not guessed |
| R41 | Neo4j `usingWhen` succeeds | Session closes after records are consumed |
| R42 | Neo4j `usingWhen` fails or cancels | Proper resource cleanup per driver/library |
| R43 | Neo4j managed transaction retry | Callback/records risk repetition per version; effects idempotent |
| R44 | HTTP client cancels after write dispatched | Never claim write rolled back without receipt |
| R45 | `retryWhen` on non-idempotent increment | Test detects double effects or blocks retry |
| R46 | Backend returns error instead of missing | API does not return fake 404/empty for timeout |
| R47 | WebFlux controller calls `subscribe()` manually | Test prevents returning 200 before write completes |
| R48 | Slow HTTP streaming | Bounded buffers, cancellation, and latency |
| R49 | Multi-store reactive chain | Never assume ACID transaction across MongoDB/Redis/Neo4j |
| R50 | Tenant A sends Tenant B's ID | Auth-scoped adapter/query blocks cross-tenant read |
| R51 | Driver connection pool exhausted | Request timeout, metrics, no unbounded pending work |
| R52 | Paginated result stream exceeds API limit | Does not auto-materialize entire dataset |
| R53 | Stage/Publisher errors before returning value | Logs/metrics have correlation, no PII leaked |
| R54 | Local mock vs server failover | Separate unit proofs from integration proofs and load tests |

### 23.4. Proper Integration Tests Must Not Rely Solely on `StepVerifier`

When testing MongoDB, verify real async cursors, transaction boundaries, and index-backed queries. With Redis, measure scan and Pub/Sub/Streams behavior under the actual server topology. With Cassandra, verify single-subscriber reactive result sets, async page continuation, and consistency/timeouts. With Neo4j, verify session cleanup and retry semantics per driver release.

Use only test data, least-privilege accounts, and resettable environments. Tests such as failover, large graph traversals, and memory pressure **must never be run casually against production**.

## 24. Lab: A Tracking Endpoint with Four Stores and Two Consumer Types

A logistics system has these components:

- MongoDB stores shipment/order as the **authoritative source**.
- Redis caches tracking/ETA status (subject to misses/evictions).
- Cassandra stores millions of events partitioned by shipment/time.
- Neo4j stores the shipping route graph, queried with bounded hops.
- Java service exposes a detail lookup REST API and an event history stream API.

Product has two requirements:

**A.** `GET /shipments/{id}` needs only one DTO within the published p95 budget. Missing cached ETA is acceptable, but a nonexistent shipment must never be confused with a MongoDB error.

**B.** `GET /shipments/{id}/events` serves the first 100 events plus a long export mode; a client may be very slow or disconnect mid-stream.

### Tasks

1. Draw a timeline comparing a synchronous MongoDB read with APIs returning `CompletionStage` and `Mono`.
2. Write `BlockingShipmentReader` and explain when synchronous is a good enough choice.
3. Write a `Future` using a bounded executor with `get(timeout)` and explain why cancellation is not rollback.
4. Write a `CompletionStage` reading two independent I/Os and combining via `thenCombine`; use `thenCompose` for dependent lookup.
5. Handle exceptions: MongoDB timeout vs missing item, Redis cache miss vs cache error.
6. Write a `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` bridge for a legacy blocking driver.
7. Write a `Mono.fromCompletionStage(() -> adapter.fetchAsync(...))` bridge; prove it is lazy when the stage supplier is invoked only on subscribe.
8. Use `StepVerifier` to prove `request(0)`, `request(2)`, and `cancel` per protocol.
9. Explain how `Publisher` differs from `CompletableFuture<List<Row>>` in cardinality and demand.
10. Write a `Flux` reading a reactive MongoDB collection with tenant/key/index and server-side limit.
11. Write a `Mono` reading Redis cache; fall back to MongoDB on cache error only if the contract permits.
12. Use Cassandra `executeAsync` for one page and `executeReactive` for a stream; when is each preferable?
13. Create a Cassandra reactive write source that emits no rows; prove `doOnNext(session::executeReactive)` does not imply subscribing to the inner write publisher.
14. Create a bounded-depth Neo4j reactive query, keeping the session inside `usingWhen`, returning DTOs instead of raw `Record`.
15. Compare `flatMap(concurrency=8)` and `concatMap` when event ordering must be preserved.
16. If the consumer processes 100 events/s while Cassandra can emit faster, describe `request(n)`, driver prefetch, and network buffers; never claim `request(10)` stops all read-ahead.
17. Write a `retryWhen` test on a non-idempotent write to demonstrate double-effect risk; add an operation ID.
18. Describe what happens if the HTTP client disconnects after MongoDB commits successfully but before Redis cache invalidation.
19. If streaming NDJSON/SSE, define limits for rows, bytes, deadlines, proxy buffers, and cancellation.
20. Build a per-driver metrics table: inflight requests, connection pool, completion latency, throughput, cancellation, retry, buffering, and errors.
21. Design failure paths when Redis is unavailable, Cassandra times out, Neo4j projection lags, and MongoDB primary is unavailable.
22. Propose a Java 21 virtual threads alternative to reactive for a simple CRUD endpoint and compare tradeoffs.
23. Write at least 15 integration tests covering slow subscriber, double subscribe, failover, data-too-large, IAM/ACL, and cross-tenant isolation.
24. Document clearly in the API specification which data is authoritative, cached, eventual, and which values remain indeterminate after timeout.

**Acceptance criteria:** code cleanly separates **single results** from **multi-result streams**, does not block the event-loop, enforces bounded concurrency/resource budgets, does not confuse cancel with rollback, does not use reactive to mask unindexed/unpartitioned queries, and never unconditionally re-sends a write when the outcome is unknown.

## 25. Checklist Before Selecting and Implementing a NoSQL Access API

1. **Result count:** is one item, one page, or a continuous stream of rows needed?
2. **Access pattern:** are MongoDB indexes, Redis keys/scans, Cassandra partitions/pages, and Neo4j bounded paths correct?
3. **Can the caller block?** Servlet thread, worker thread, or event-loop?
4. **What is the real driver?** Synchronous, async `CompletionStage`, or native Reactive Streams?
5. **Eliminate fake reactive:** never use `Mono.just(blockingCall())` on the event-loop.
6. **If bridging blocking:** use `fromCallable/subscribeOn(boundedElastic)` with quotas.
7. **If `Future`:** `get()` can block; timeout/cancel does not guarantee DB rollback.
8. **If `CompletionStage`:** `thenCompose` vs `thenApply`, callback thread, errors, and timeouts clear.
9. **If `Publisher`:** understand `onSubscribe`, `request(n)`, `onNext`, terminal signals, and `cancel`.
10. **Do not confuse `Publisher` with Async:** a reactive source can emit synchronously.
11. **Do not confuse demand with server reads:** prefetch, pages, and buffers must be tested.
12. **Do not use unbounded `subscribe()` when flow control is needed:** make downstream request policy explicit.
13. **Do not `collectList()` unbounded data:** enforce max rows/bytes/pages.
14. **Bound concurrency:** `flatMap` and connection pool/tenant quotas.
15. **Data ordering:** use `concatMap` or an order-preserving mechanism if required.
16. **Cold/hot semantics:** will multiple subscriptions re-run the source or side effects?
17. **Safe retries:** never retry non-idempotent counters/payments/transaction callbacks.
18. **Proper cancellation semantics:** cancel/timeout is not proof of non-commit.
19. **Resource cleanup:** session/cursor/transaction stays alive until subscription finishes consuming.
20. **No manual `subscribe()` in WebFlux controllers:** return the publisher for the framework to manage.
21. **Errors differ from missing:** empty, `onError`, timeout, and unauthorized must be distinguished.
22. **Explicit cross-store consistency:** `Mono`/`Flux` composition does not create a distributed transaction.
23. **Use right driver/API version:** Mongo reactive driver, Lettuce/Redis reactive, Cassandra `ReactiveSession`, Neo4j Reactive Streams vs Flow.
24. **Monitor p95/p99 and throughput:** heap, GC, inflight, timeouts, queue/connection saturation.
25. **HTTP contract:** JSON page, NDJSON, or SSE; limit response/network buffers.
26. **Protect tenants and data:** auth context, parameter binding, secrets, logs/metrics masking.
27. **Unit test the protocol:** `StepVerifier`, demand, errors, lazy/eager, cleanup.
28. **Integration tests:** real drivers, topology/ACL, failover, slow consumer, and cancel.
29. **Benchmark the workload:** reactive does not automatically lower single-query latency vs sync.
30. **Choose the simplest correct option:** synchronous/virtual threads, `CompletionStage`, or Reactive Streams depending on the use case.

### 25.1. Version-Specific Technical References

- [Reactive Streams Specification for JVM](https://github.com/reactive-streams/reactive-streams-jvm): `Publisher`, `Subscriber`, `Subscription` rules and backpressure.
- [Reactive Streams API 1.0.4 — Subscription](https://www.reactive-streams.org/reactive-streams-1.0.4-javadoc/org/reactivestreams/Subscription.html): `request(n)`, `cancel()`.
- [Project Reactor Core Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, schedulers, request reshaping, cold/hot, testing.
- [Project Reactor Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `fromCallable`, `fromCompletionStage`, `fromFuture`, cancellation version notes.
- [MongoDB Java Reactive Streams Driver](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/): async `Publisher` and collection query APIs.
- [Spring Data Redis Reactive APIs](https://docs.spring.io/spring-data/redis/reference/): `ReactiveRedisTemplate`, Redis Streams, and `SCAN`.
- [Apache Cassandra Java Driver 4.x — Reactive Streams](https://apache.github.io/cassandra-java-driver/4.18.0/core/reactive/): `executeReactive`, single-subscription behavior, and demand.
- [Apache Cassandra Java Driver — Non-blocking](https://apache.github.io/cassandra-java-driver/4.18.0/core/non_blocking/): distinguishing sync/async/reactive execution models.
- [Neo4j Java Driver — Reactive Streams](https://neo4j.com/docs/java-manual/current/reactive/): `ReactiveSession`, session lifetime, transaction retry, and Java Flow variant.
- [Spring Data MongoDB — Reactive](https://docs.spring.io/spring-data/mongodb/reference/): `ReactiveMongoTemplate`, repositories, reactive transaction integration.
- [Java `CompletionStage` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletionStage.html) and [`Future` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): JDK concurrency contracts.

**Version note:** Project Reactor, Spring Data, MongoDB/Cassandra/Neo4j drivers, and Java continuously update their APIs. Illustrative examples must be checked against the **exact version, package, and dependency BOM** deployed; in particular, verify cancellation propagation to network, transaction retries, single/multi-subscription behavior, and interoperability between `Flow.Publisher` and Reactive Streams. This lesson does not claim the examples run unmodified on every release.

**Conclusion:** `Future`, `CompletionStage`, and Reactive Streams can all help Java applications decouple where I/O originates from where results are processed, yet they solve **different problems**. `Future` is a handle to one result; `CompletionStage` offers composable callbacks for a single completion; Reactive Streams provides a **demand/cancellation** protocol for streams of `0..N` elements. When accessing MongoDB, Redis, Cassandra, and Neo4j, real effectiveness comes from **the right driver execution model, proper queries/indexes/partitions, resource limits, and accurate transaction/cancellation/retry semantics** — not merely from the word `reactive` appearing in a method name.
