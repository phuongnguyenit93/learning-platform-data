# Distinguishing Reactive Processing from Parallel Processing

## 1. Why Are the Two Concepts Often Confused?

In the **Processing Tools** chapter of the **DATA_PROCESSING** module, a pipeline typically reads data, normalizes, filters, transforms, groups, joins, aggregates, and persists results. With Java Collections and the Stream API, `parallelStream()` can split computation across multiple threads. For event streams or asynchronous I/O, *reactive processing* models can coordinate data arriving over time against consumption speed.

The two approaches solve different problems:

- **Parallel processing:** multiple parts of a workload execute **simultaneously** across multiple threads, CPU cores, or machines, primarily to increase computational throughput or shorten runtime.
- **Reactive processing:** models data flow as a sequence of asynchronous events/signals, with send–receive mechanics and typically **demand-based throttling (backpressure)** so a fast producer does not overwhelm a consumer.

**Reactive does not imply multi-threaded. Parallel does not automatically provide backpressure.** A reactive pipeline can run entirely on one thread; a parallel computation can read a bounded dataset and block until every branch finishes. The two techniques can be combined in the same system when there is a clear reason.

Examples:

- Aggregating revenue across 10 million transactions already in memory: consider parallel processing to utilize CPU cores.
- Consuming a continuous network event stream and writing to a slower service: worry about backpressure, bounding in-flight requests, and protecting resources; reactive may fit well.
- Receiving continuous events while performing heavy decryption/compression: use a reactive pipeline to regulate intake, then dispatch CPU-heavy transformations to a bounded parallel executor.

## 2. Comparison by Goal and Mechanism

| Aspect | Reactive Processing | Parallel Processing |
| --- | --- | --- |
| Core question | How are data items emitted, requested, consumed, and handled on error over time? | How is work partitioned into pieces to execute simultaneously? |
| Typical input | Event streams or asynchronous data, potentially unbounded | Bounded collection of elements or divisible workload |
| Typical components | Publisher, Subscriber, Subscription, Processor; stream operators | Tasks, workers, thread pools, partitioning, result combiners |
| Backpressure | Built into Reactive Streams/`java.util.concurrent.Flow` via `request(n)` | Not provided by `parallelStream()` as an end-to-end demand protocol |
| Thread count | Can be single-threaded, multi-threaded, or vary by scheduler | Typically uses multiple threads/workers for concurrency |
| Asynchrony | Central to the emit–consume model; specific APIs may run synchronously if scheduler is unchanged | Not necessarily asynchronous to the caller; `parallelStream()` terminal operations usually block for results |
| Ordering | Depends on operators, source, and concurrency; may require order-preserving operators | Depends on stream orderedness, terminal operation, and splitting |
| Errors | Propagated as error signals or async stages; typically terminates the subscription | Task exceptions can fail the overall operation; managed by the framework |
| Notable risks | Full buffers, slow downstream, blocking callbacks, missing consumption/cancellation | Over-splitting tasks, contention, race conditions, non-associative reductions |
| Typical Java APIs | `Flow.Publisher`, `Flow.Subscriber`, `SubmissionPublisher`; Reactor/RxJava libraries | `Stream.parallel()`, `parallelStream()`, `ForkJoinPool`, `ExecutorService` |
| Strengths | Continuous I/O streams, async composition, load throttling | Independent CPU transformations/aggregations on sufficiently large datasets |

The table describes **models**; real-world effectiveness depends on the application, data sources, libraries, schedulers, thread usage, and system resources. For instance, reactive programming does not guarantee all I/O is non-blocking; if a callback invokes synchronous JDBC, the execution thread will still block.

## 3. Parallel Processing in the Java Stream API

### 3.1. The Split-and-Combine Idea

A parallel aggregation can split a collection into parts, compute partial results, and combine them:

```mermaid
flowchart LR
    A["Input Collection"] --> B["Split elements"]
    B --> C1["Worker 1: filter, transform"]
    B --> C2["Worker 2: filter, transform"]
    B --> C3["Worker 3: filter, transform"]
    C1 --> D["Collector / Reduction"]
    C2 --> D
    C3 --> D
    D --> E["Aggregated Result"]
```

In the Java Stream API, `parallelStream()` creates a stream in parallel mode; intermediate operations like `filter` and `map` describe the pipeline, while a terminal operation like `collect` triggers execution. Java may employ multiple workers to process elements, usually via fork/join.

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ParallelSalesSummary {
    record Sale(String category, long amount) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale(" food ", 10),
            new Sale("tech", 8),
            new Sale("FOOD", 20),
            new Sale("food", -3)
        );

        Map<String, Long> totals = sales.parallelStream()
            .filter(sale -> sale.amount() > 0)
            .map(sale -> new Sale(
                sale.category().strip().toUpperCase(Locale.ROOT),
                sale.amount()
            ))
            .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amount)
            ));

        System.out.println(new TreeMap<>(totals));
    }
}
```

Output:

```text
{FOOD=30, TECH=8}
```

Notes on how the example works:

1. `parallelStream()` allows splitting processing across elements of `sales`.
2. `filter` removes invalid revenue under the illustrative rule `amount > 0`; `map` normalizes product categories.
3. `Collectors.groupingBy(..., summingLong(...))` supports valid accumulation and combining during parallel collection. No manual multi-threaded updates to a shared `HashMap` are needed.
4. `TreeMap` is only for **printing output deterministically in key order**; the `Map` returned by `groupingBy` does not guarantee that iteration order.
5. `collect` returns once processing finishes. For tiny collections like this example, parallel execution is usually no faster than sequential due to splitting and coordination overhead.

**Conditions for safe parallelization:** element operations should have no shared mutable state (*stateless*), should not depend on execution order, and the combine/reduce operation must be properly associative. For example, summing `long` values splits and merges cleanly; sequential subtraction or mutating global state does not. `long` addition can still overflow if data values are large enough, so business logic must control bounds and numeric types.

### 3.2. Anti-Pattern: Mutating Shared State in `forEach`

```java
// UNSAFE: HashMap does not support concurrent updates.
Map<String, Long> totals = new java.util.HashMap<>();

sales.parallelStream().forEach(sale ->
    totals.merge(sale.category(), sale.amount(), Long::sum)
);
```

Multiple workers can modify `HashMap` simultaneously, causing race conditions and corrupted results. Replace with an appropriate collector, or a concurrent structure with a proper merge strategy when shared updates are truly necessary. Wrapping the entire `forEach` body in `synchronized` usually negates most benefits of parallel execution.

Similarly, long-running blocking I/O inside `parallelStream` can occupy worker threads and starve other tasks. Parallelism in the Stream API shines when each item involves substantial independent CPU work without waiting on external services.

## 4. Reactive Processing: Signal Streams and Consumer Demand

### 4.1. The Publisher–Subscriber Model

In Java 9+, `java.util.concurrent.Flow` defines four core interfaces:

- `Publisher<T>`: data source allowing subscribers to register.
- `Subscriber<T>`: receives `onSubscribe`, zero or more `onNext` calls, and finally `onComplete` or `onError` per the protocol.
- `Subscription`: link between a publisher and subscriber; the subscriber calls `request(n)` to signal how many more elements it is ready to receive, or `cancel()` to stop receiving.
- `Processor<T, R>`: acts as both a subscriber receiving `T` and a publisher emitting `R`, used to build transformation stages.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(event 1)
    P->>S: onNext(event 2)
    S->>P: request(1)
    P->>S: onNext(event 3)
    P->>S: onComplete()
```

The `request(n)` count represents **unfulfilled demand**. Subscribers request more when ready. Compliant publishers will not emit more `onNext` signals than total granted demand for a subscription. This helps build throttled flows, though actual overload protection also depends on whether the upstream source can slow down, buffer sizes, queue-full policies, and intermediate stages.

**Reactive does not require parallel execution:** a publisher can emit signals sequentially on a single thread. Only when choosing appropriate schedulers/executors and operators can stages be distributed across multiple threads.

### 4.2. Java 17 Example with `SubmissionPublisher`

The standalone example below uses `SubmissionPublisher` as an event source and a subscriber that sums positive values. The subscriber grants **one unit of demand at a time**, requesting the next element only after finishing the current one.

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ReactiveDemandDemo {
    record Event(long id, long amount) {}

    public static void main(String[] args) throws InterruptedException {
        ExecutorService dispatcher = Executors.newFixedThreadPool(2);
        CountDownLatch finished = new CountDownLatch(1);

        try {
            try (SubmissionPublisher<Event> publisher =
                     new SubmissionPublisher<>(dispatcher, 8)) {

                publisher.subscribe(new Flow.Subscriber<Event>() {
                    private Flow.Subscription subscription;
                    private long sum;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        this.subscription = s;
                        s.request(1);
                    }

                    @Override
                    public void onNext(Event event) {
                        if (event.amount() > 0) {
                            sum += event.amount();
                        }
                        // Request another item after processing the current one.
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable error) {
                        System.err.println("Reactive error: " + error);
                        finished.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("Total = " + sum);
                        finished.countDown();
                    }
                });

                for (Event event : List.of(
                        new Event(1, 10),
                        new Event(2, -5),
                        new Event(3, 20),
                        new Event(4, 15))) {
                    publisher.submit(event);
                }
            } // close() emits the source completion signal.

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
            }
        } finally {
            dispatcher.shutdown();
            if (!dispatcher.awaitTermination(5, TimeUnit.SECONDS)) {
                dispatcher.shutdownNow();
            }
        }
    }
}
```

Output when successful:

```text
Total = 45
```

Meaning of the example:

- `publisher.subscribe(...)` links source and consumer; `onSubscribe` receives the `Subscription`.
- `request(1)` caps the `onNext` signals the subscriber allows before granting more demand. This is protocol-level backpressure.
- `SubmissionPublisher` maintains an internal buffer. `submit` **can block the publishing thread** when the subscriber's buffer fills up, so `submit` must not be assumed to be strictly non-blocking I/O.
- `close()` closes the source and signals completion to the subscriber; `CountDownLatch` keeps `main` alive until the subscriber receives the terminal signal.
- `SubmissionPublisher` is useful for learning `Flow`, but by itself **does not provide operators like `map`, `filter`, `flatMap`, `groupBy`** as in the Stream API. Building rich reactive pipelines requires writing custom `Processor`s or using libraries like Project Reactor or RxJava.

A production system also needs subscriber error classification, cancellation, source resource cleanup, and queue occupancy metrics. If the input source is a broker that cannot pause immediately, buffering, retry, dead-letter, and intake limit policies must be designed at the integration boundary.

## 5. Having Backpressure Does Not Guarantee Non-Blocking

Three common misconceptions:

1. **Using `Flow` or `Flux` makes every operation non-blocking.** False: if `onNext` calls `Thread.sleep`, synchronous JDBC, or a blocking HTTP client, the callback thread still blocks. Use truly asynchronous I/O clients or isolate blocking I/O onto a dedicated bounded executor.
2. **Having `request(n)` means memory will never grow.** False: operators may buffer/prefetch; sources may generate items faster before dispatching; adapters or brokers have separate buffers. Measure queue depth, bound in-memory items, and define overload policies.
3. **Adding more workers automatically fixes a slow downstream.** False: if a database can only sustain a fixed write throughput, adding workers can saturate connections, increase latency, and spike timeouts.

Distinguish three concepts clearly:

| Term | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple tasks are in progress or awaiting progress | 16 HTTP requests awaiting responses |
| **Parallelism** | Multiple pieces of work genuinely execute at the same instant | 4 CPU cores computing sums across partitions |
| **Backpressure** | Consumer signals intake capacity/demand so producer throttles | `Subscription.request(1)` then receiving the next item |

A program can be concurrent without executing in parallel, and can run in parallel without an end-to-end backpressure mechanism.

## 6. Placing Both Models in the Same Data Pipeline

Suppose we need to process a transaction event stream:

```mermaid
flowchart LR
    A["Continuous event source"] --> B["Demand limit / buffer"]
    B --> C["Normalize, validate, filter"]
    C --> D["Async join with reference data"]
    D --> E["Aggregate by window / key"]
    E --> F["Write to target system"]
    G["Bounded CPU worker pool"] -. "Only for CPU-heavy stages" .-> C
    H["I/O request limit"] -. "Protect target service" .-> D
```

Reading and writing adapt reactively to source and downstream speeds; CPU transformations can execute in parallel **if sufficiently heavy and independent**. Explicitly specify:

- When the next stage begins: on item receipt, after passing filters, on reference lookup completion, or on window close.
- Maximum concurrency for join/I/O and CPU stages, plus queue policies.
- State unit: per event, per key, per partition, or per time window.
- Required ordering: global stream order, per-key order, or unordered.
- Error handling, retry, duplicate, and checkpoint rules.

For bounded batch processing, a `parallelStream` summing values can be the clearest solution. For an unbounded stream, calling `collectList()` on the whole stream will either grow memory without bound or never complete; use count/time windows or bounded stateful aggregation stages instead.

### 6.1. With a Reactive Streams Library

Libraries like Project Reactor provide high-level pipeline operators. The snippet below **illustrates the concept, not a standalone Java program**; it assumes Reactor dependencies, `Event` and `Receipt` types, and `saveAsync(Event)` returning `Mono<Receipt>` via an async I/O client:

```java
Flux<Receipt> receipts =
    Flux.fromIterable(events)
        .filter(event -> event.amount() > 0)
        .map(this::normalize)
        .flatMap(event -> saveAsync(event), 8);
```

`flatMap(..., 8)` allows at most the specified concurrency of active inner publishers; output order may differ from input order. These operators define the pipeline; execution starts upon subscription.

If output order must be preserved, consider `concatMap` or order-preserving operators, though this may reduce concurrency. If **CPU-heavy** normalization must run across multiple workers, configure appropriate schedulers/operators; simply having `Flux` and `flatMap` does not prove `normalize` is distributed in parallel.

In practice, libraries differ in prefetch defaults, schedulers, and buffer overflow strategies; check the contract of the exact library version rather than guessing from the word "reactive".

### 6.2. Windows and State Are Not Solved by Parallelism Alone

For example, counting events per `customerId` every 5 minutes requires:

- time semantics: processing time vs. event time;
- window definitions and late-event handling;
- keys and temporary state storage location;
- finalization points for emitting outputs;
- retries/checkpoints to avoid losing or double-counting data.

Multiple keys can be processed in parallel or events received via a reactive stream, but **neither characteristic automatically provides windowing, checkpoints, exactly-once, or distributed state management**. Those requirements need explicit design or a dedicated stream processing system.

## 7. Choosing a Solution by Workload Type

| Scenario | Starting Consideration | Reason |
| --- | --- | --- |
| Normalize 2M records already in memory, CPU-heavy per record | Parallel Java Stream or bounded compute pool | Bounded dataset can be split and results merged |
| Read continuous network events, downstream speed varies | Reactive/backpressure model combined with broker intake control | Throttles source and bounds buffers/in-flight work |
| Call async HTTP service per record | Reactive or `CompletableFuture` with concurrency limit | Avoids blocking one thread per call if client is genuinely async |
| 1,000 records, `map` only trims short strings | Sequential Stream | Parallel coordination cost likely exceeds benefit |
| Write to DB via synchronous JDBC | Executor/workers for blocking I/O, bounded connection pool | A reactive wrapper alone does not make JDBC non-blocking |
| Compute across partitions on multiple machines | Distributed processing engine with coordination and backpressure as needed | `parallelStream()` only runs inside the current JVM |
| Strict per-account ordering required | Sequential processing per key or partitioned with cross-key concurrency | Prevents reordering state updates for the same key |

No fixed input size threshold guarantees parallel is always faster. Benchmark runtime with real data, core counts, collection sizes, task overhead, contention, and concurrent load from other services.

## 8. What Happens on Errors or Slow Branches?

### Errors in `parallelStream`

An exception thrown during `map` or `collect` can fail the terminal operation. Never place irreversible side effects inside `forEach` assuming an exception will automatically "roll back" already-processed elements. For data writes, design idempotency keys, appropriate transactions, and partial-outcome handling.

### Errors in Reactive Streams

Per the `Flow` protocol, `onError` terminates the subscription; `onComplete` signals normal completion. A stream that emits `onError` normally will not emit further `onNext` signals on the same subscription. Reactive libraries offer operator-level retry, fallback, skip, or resume, but you must specify which errors are bypassed and what state must be restored.

An asynchronous `flatMap` task already started may still produce side effects even after downstream cancels the subscription. Cancellation does not guarantee external services rolled back; HTTP/JDBC client deadlines and idempotency rules remain essential.

### Slow Downstream

When emission rate exceeds sustainable consumption rate, pick a bounded solution:

1. Throttle/pause the source when supported by the protocol, or lower `request(n)` demand.
2. Bound buffers and concurrency appropriately; consider reject/drop/dead-letter routing if business rules permit.
3. Offload to a durable queue to absorb spikes while monitoring accumulated lag.
4. Optimize the real bottleneck such as DB connections, join queries, batch size, or aggregation logic.

Never expand buffers unboundedly to mask a slow downstream; doing so merely trades congestion errors for out-of-memory crashes.

## 9. Verifying Results, Correctness, and Performance

Both reactive and parallel pipelines must verify **result semantics** before comparing speed:

1. **Sequential baseline:** on identical data and business rules, filter/group/aggregate outputs must match when switching to parallel execution.
2. **Concurrency bounds:** measure active I/O and CPU tasks; verify configured ceilings are respected under load spikes.
3. **State isolation:** verify interleaved keys/partitions never corrupt shared state; never use an unprotected shared mutable `HashMap`.
4. **Backpressure:** intentionally slow down downstream; measure buffer depth, intake rate, latency, and verify overflow policies.
5. **Errors and cancellation:** inject timeouts/errors at each stage; check retries, succeeded counts, and duplicates.
6. **Ordering and windows:** verify outcomes when events arrive out of order, late, or on window boundaries.
7. **Benchmarking:** test multiple data sizes and load levels, warm up the JVM, measure throughput, p95/p99 latency, CPU, GC, thread counts, and downstream resources.

With floating-point numbers, different parallel combine orders can cause minor rounding discrepancies; set allowed tolerances or choose business-appropriate numeric types. For currency data, establish exact numeric representations and rounding rules before parallelizing.

## 10. Practice Exercises

**Exercise A — Parallel CPU:** Generate 100,000 transactions, filter positive amounts, normalize categories, and aggregate with `groupingBy(..., summingLong(...))`. Compare sequential stream and `parallelStream`. Verify identical summaries; measure performance on small, medium, and large inputs.

**Exercise B — Reactive demand:** Starting from `ReactiveDemandDemo`, increase event counts and add controlled delays inside `onNext`. Observe how `submit` can block when the buffer fills. Explain why `request(1)` does not mean the system holds only one element at any moment.

**Exercise C — Hybrid:** Design a pipeline receiving streaming events, capping concurrent reference-data join requests at 8, then running CPU-heavy normalization on a dedicated pool. Document buffer design, error handling, ordering criteria, duplicate prevention, and reconciliation against a sequential baseline.

**Remember:** **Parallel** processing optimizes splitting and executing work concurrently. **Reactive** processing optimizes coordinating signal streams, consumption demand, and asynchronous execution. A resilient DATA_PROCESSING pipeline chooses models based on workload profile, ordering, state, rate throttling, and result correctness — combining both models with explicit resource bounds when appropriate.
