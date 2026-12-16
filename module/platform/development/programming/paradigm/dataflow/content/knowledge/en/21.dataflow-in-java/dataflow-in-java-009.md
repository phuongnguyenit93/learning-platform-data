# Separating Sources, Processors, and Sinks with Java Contracts

In **dataflow programming**, a program is organized into a data graph: sources produce elements, processors transform elements, and sinks receive results. When implemented in Java, each role can be represented as an interface with explicit data types. As a result, the graph is assembled from independent, replaceable, and testable components.

A good contract must state more than method names. It must specify input/output types, error reporting, completion timing, resource ownership, cancellation mechanics, and when data is considered accepted. If components disagree on these semantics, a pipeline can report completion prematurely, lose data on restart, or duplicate side effects on retry.

This lesson builds the **Source → Processor → Sink** model in Java, compares pull, push, and asynchronous processing, introduces the Java Flow API with demand/backpressure, shows how to compose operators via `CompletionStage`, and covers lifecycle, cancellation, state, checkpoints, and testing. The final example uses Java 17 to connect a source, two processors, and a sink through typed contracts.

## 1. Data Graphs and the Three Fundamental Roles

A simple graph:

```mermaid
flowchart LR
    S["Source<RawOrder>"] --> V["Processor<RawOrder, ValidatedOrder>"]
    V --> E["Processor<ValidatedOrder, EnrichedOrder>"]
    E --> K["Sink<EnrichedOrder>"]
```

The three roles have distinct responsibilities:

| Role | Responsibility | Examples |
| --- | --- | --- |
| Source | Read or emit data into the graph | Database reader, file reader, message consumer |
| Processor | Transform input into output | Validate, map, filter, enrich, aggregate |
| Sink | Receive and finalize output | Database writer, file writer, API client |

A source does not need to know what downstream processors do. A processor should not open connections directly to sources or sinks. A sink should not decide how a source tracks offsets. The graph/orchestrator is responsible for wiring contracts and coordinating lifecycles.

### 1.1. Data Types Clarify Graph Edges

If a processor has type:

```java
Processor<RawOrder, ValidatedOrder>
```

then its input must be `RawOrder` and its output is `ValidatedOrder`. The next processor accepts `ValidatedOrder`:

```java
Processor<ValidatedOrder, EnrichedOrder>
```

The compiler catches many graph-wiring errors at compile time instead of waiting until runtime to discover payload mismatches.

Generic types do not replace schema validation. An object can have the right Java type yet contain invalid business values, missing fields, or incompatible schema versions. Therefore, contracts should combine data types with invariants and validation.

## 2. Designing Source Contracts

A source is responsible for producing or reading data and passing each element downstream. Two common models exist:

- **Pull:** downstream actively requests the next element.
- **Push:** the source proactively emits elements when data arrives.

### 2.1. Pull Sources

A pull source can be based on Iterator:

```java
interface PullSource<T> extends AutoCloseable {
    boolean hasNext() throws Exception;
    T next() throws Exception;
    @Override
    void close() throws Exception;
}
```

The orchestration loop calls `hasNext()` and `next()` when downstream is ready. This model is simple, makes rate control easy, and suits batch/file readers or JDBC cursors.

Advantages:

- Downstream controls read pace.
- No large queue needed to hold unconsumed data.
- Error flow and lifecycle are relatively easy to understand.
- Suitable for sequential processing or small batches.

Limitations:

- A synchronous `next()` call can block the thread.
- Harder to integrate naturally with event-driven or callback sources.
- Running multiple asynchronous tasks requires additional coordination.

### 2.2. Push Sources

A push source emits elements via callbacks:

```java
interface PushSource<T> extends AutoCloseable {
    void start(Listener<T> listener) throws Exception;
    void cancel();
    @Override
    void close() throws Exception;
}

interface Listener<T> {
    void onNext(T value);
    void onError(Throwable error);
    void onComplete();
}
```

This model suits event listeners, callback APIs, or message consumers. However, if the source emits faster than downstream processes, callbacks can build up backlog. A push contract must specify how the source learns downstream is full: request/credit, pause/resume, bounded queues, or rejection.

### 2.3. Asynchronous Sources via CompletionStage

A minimal contract for asynchronous pipelines:

```java
@FunctionalInterface
interface Emitter<T> {
    CompletionStage<Void> emit(T value);
}

interface Source<T> extends AutoCloseable {
    CompletionStage<Void> run(Emitter<? super T> downstream);

    @Override
    default void close() throws Exception {}
}
```

Here, the source invokes `emit(value)` and receives a CompletionStage. The contract can specify that the stage completes only after downstream finishes processing that element. When the source awaits the stage before emitting the next element, pace is regulated end-to-end.

This is completion-based backpressure. It is easy to understand and useful for sequential pipelines, though it does not maximize parallelism. To process multiple elements concurrently, enforce a finite in-flight limit and emit more only while capacity remains.

### 2.4. Metadata Traveling with Data

In pipelines requiring checkpoints or deduplication, sources should often emit an envelope carrying both payload and metadata:

```java
record RecordEnvelope<T>(
        T value,
        String sourceId,
        String partition,
        long sequence,
        String eventId
) {}
```

Metadata may include:

- Partition/offset or cursor to restore read position.
- Event ID for deduplication.
- Sequence/version to detect stale events.
- Event time and ingestion time.
- Schema version and source identity.

Not every source has an offset or monotonic sequence. Contracts should make metadata optional or define connector-specific types instead of fabricating misleading dummy values.

## 3. Designing Processor Contracts

A processor takes an input type and produces an output type:

```java
@FunctionalInterface
interface Processor<I, O> {
    CompletionStage<O> process(I input);
}
```

This contract supports synchronous or asynchronous processing. A synchronous processor can return `CompletableFuture.completedFuture(result)`; a processor calling an API can return `CompletableFuture.supplyAsync(...)`.

### 3.1. Processors Should Represent a Single Responsibility

Example:

```java
Processor<RawOrder, ValidatedOrder> validate;
Processor<ValidatedOrder, EnrichedOrder> enrich;
Processor<EnrichedOrder, RiskDecision> assessRisk;
```

Each step has concrete input/output types. Enrichment implementation can change without touching validation or risk assessment as long as contracts remain intact.

### 3.2. Map, Filter, and Flat-Map

Common operations:

| Operation | Meaning | Conceptual type |
| --- | --- | --- |
| Map | One input produces one output | `I → O` |
| Filter | Keep or drop input | `I → Optional<I>` or predicate |
| Flat-map | One input produces 0..n outputs | `I → Collection<O>` or publisher |
| Aggregate | Multiple inputs update state/result | `(State, I) → State` |
| Join | Merge data from multiple branches | `(A, B) → O` |

Avoid using `null` to represent filtering because downstream struggles to distinguish dropped data from programming errors. Use `Optional`, sum-type results, or dedicated filter operators instead.

Synchronous filter example:

```java
Optional<ValidatedOrder> validateAndFilter(RawOrder input) {
    if (input.amountCents() <= 0) {
        return Optional.empty();
    }
    return Optional.of(new ValidatedOrder(
            input.orderId(), input.customerId(), input.amountCents()));
}
```

For flat-map, define output ordering and cap how many elements a single input can expand into. One event spawning thousands of outputs can trigger fan-out explosion without bounded concurrency.

### 3.3. Pure Processors vs. Side-Effecting Processors

Pure processors depend solely on input and alter no external state. They are easy to test, retry, and parallelize.

Side-effecting processors may:

- Write to a database.
- Call payment APIs.
- Write files.
- Mutate external state.

Side effects require idempotency, timeouts, transactions, or compensation. Place side effects in adapters/sinks whenever possible so business operators remain easy to test.

## 4. Designing Sink Contracts

A sink receives outputs and executes final actions:

```java
interface Sink<T> extends AutoCloseable {
    CompletionStage<Void> write(T value);

    default CompletionStage<Void> complete() {
        return CompletableFuture.completedFuture(null);
    }

    default void abort(Throwable cause) {}

    @Override
    default void close() throws Exception {}
}
```

Each method has a distinct meaning:

- `write(value)`: accepts one element.
- `complete()`: signals no new inputs will arrive and finalizes trailing writes/flushes/commits.
- `abort(cause)`: aborts or marks output incomplete.
- `close()`: releases resources.

A practical contract must clarify when `write` completes:

1. When the sink merely accepts the element into an in-memory queue.
2. When data is written into a buffer.
3. When the operation is sent to an external system.
4. When the server/database confirms a durable commit.

These four points are not equivalent. If the source commits offsets after `write` completes at step 1, yet the process crashes before the sink flushes, data can be lost. When durable processing is needed, `write` must complete per defined commit semantics or the pipeline must coordinate checkpoints with sink transactions.

### 4.1. Batch Sinks

Some sinks are more efficient when writing multiple elements together:

```java
interface BatchSink<T> extends AutoCloseable {
    CompletionStage<Void> writeBatch(List<T> values);
    CompletionStage<Void> commit();
    CompletionStage<Void> abort(Throwable cause);
    @Override
    void close() throws Exception;
}
```

A batch contract must define partial failure: if 99 out of 100 rows succeed, does the batch roll back completely, retry completely, or return failed records? Without a clear definition, callers might retry the batch and duplicate the 99 already-committed rows.

## 5. Java Flow API: Standard Contract for Backpressured Streams

Java has provided `java.util.concurrent.Flow` since Java 9, based on the Reactive Streams model. This API cleanly separates publisher, subscriber, subscription, and processor.

| Interface | Role |
| --- | --- |
| `Flow.Publisher<T>` | Emits elements to subscribers |
| `Flow.Subscriber<T>` | Receives elements, errors, and completion signals |
| `Flow.Subscription` | Lets subscribers request demand or cancel |
| `Flow.Processor<T, R>` | Acts as both upstream subscriber and downstream publisher |

### 5.1. Subscriber Lifecycle

A subscriber receives a subscription first, then requests how many elements it wants. The main callbacks of `Flow.Subscriber<T>` (abbreviated) are:

```java
void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
```

`onSubscribe` usually stores the subscription and calls `request(n)`. The publisher must never emit more elements than requested. When the subscriber is no longer interested, it calls `cancel()`.

### 5.2. Demand Is the Backpressure Protocol

`Flow.Subscription` has two primary operations:

```java
void request(long n);
void cancel();
```

If a subscriber calls `request(10)`, it increases demand by 10 elements. The publisher must not emit `onNext` beyond remaining demand. Once the subscriber finishes processing elements, it can request more. Calling `request(n)` with `n <= 0` violates the protocol and the publisher must signal an error per the Flow API.

Demand limits how much data a publisher pushes to a subscriber. It does not automatically bound all downstream resources, such as how many async API calls a processor launches concurrently; processors must align demand with their own concurrency budgets.

### 5.3. Flow.Processor

`Flow.Processor<T, R>` combines both roles:

```text
upstream Publisher<T>
        |
        v
Processor<T, R>
        |
        v
downstream Subscriber<R>
```

A processor must propagate demand from downstream to upstream and guarantee it never emits beyond demand. If it pulls many inputs into an unbounded internal queue, backpressure is broken despite using Flow interfaces.

### 5.4. SubmissionPublisher

`SubmissionPublisher<T>` is a built-in implementation of `Flow.Publisher`:

- Delivers elements asynchronously to subscribers.
- Maintains a buffer per subscriber.
- Supports custom executors and buffer capacities.
- `submit(item)` can block when the buffer is full until space opens.
- `offer(item, ...)` lets you choose how to handle full buffers.
- `close()` signals completion; `closeExceptionally(error)` terminates with an error.

SubmissionPublisher's buffer capacity does not replace a global in-flight budget across the whole pipeline. With multiple subscribers or stages, sum all buffers and launched tasks.

### 5.5. Flow Is Not a Message Broker

Flow defines an in-application protocol for transferring elements in Java. It does not automatically provide:

- Durable message storage.
- Recoverable offsets across process restarts.
- Replay from historical positions.
- End-to-end transactions between source and sink.
- Cross-system exactly-once side effects.

When those capabilities are needed, sources/sinks must integrate with brokers/databases and add checkpoints, transactions, or idempotency.

## 6. CompletionStage and Flow Solve Two Different Problems

`CompletionStage<T>` describes a single asynchronous result available in the future. `Flow.Publisher<T>` describes a sequence of `0..n` elements with demand and lifecycle.

| Criterion | CompletionStage | Flow |
| --- | --- | --- |
| Number of results | One result or error | 0..n elements then complete/error |
| Rate control | Via completion timing and application-built in-flight limits | Via request(n)/cancel |
| Composition | thenApply, thenCompose, allOf | subscribe, onNext, demand |
| Best suited for | Request/response, async I/O, a single pipeline step | Event streams, many elements, backpressure |
| Persistence/replay | Not built-in | Not built-in |

You can use CompletionStage inside a Flow operator, provided active asynchronous operations remain bounded. Launching an unbounded future in onNext for every element accumulates futures and defeats backpressure.

## 7. Composing Contracts into a Typed Graph

For single-input/single-output processors, composition can be written as:

```java
static <I, M, O> Processor<I, O> compose(
        Processor<I, M> first,
        Processor<M, O> second) {
    return input -> first.process(input)
            .thenCompose(second::process);
}
```

The intermediate type `M` enforces compatibility between the first processor's output and the second's input. The graph composes without processors knowing each other's identity or implementation.

Connecting the final processor to a sink:

```java
static <I, O> Emitter<I> connect(
        Processor<I, O> processor,
        Sink<O> sink) {
    return input -> processor.process(input)
            .thenCompose(sink::write);
}
```

Connecting source to emitter:

```java
source.run(connect(graph, sink));
```

This is minimal composition. More complex graphs may require fan-out/fan-in, keyed routing, buffering, retries, checkpoints, and supervision policies.

### 7.1. Compile-Time Contracts vs. Runtime Contracts

The compiler checks generic types, yet cannot verify on its own:

- Whether a processor preserves order.
- Whether a sink completes on durable write or only on enqueue.
- Whether a source emits duplicates.
- Whether cancellation halts in-flight requests.
- Whether a processor is thread-safe under concurrent calls.
- Whether resources are closed exactly once.

These properties must be documented in contracts and tested.

## 8. Lifecycle: start, complete, cancel, and close

Every component should have an explicit lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start / subscribe
    Running --> Completing: source complete
    Completing --> Completed: sink commit
    Running --> Cancelling: cancel
    Cancelling --> Cancelled: resources released
    Running --> Failed: unrecoverable error
    Completing --> Failed: commit error
    Completed --> [*]
    Cancelled --> [*]
    Failed --> [*]
```

Signals must not be conflated:

- **Complete:** upstream has no more elements; downstream may flush/commit.
- **Cancel:** consumer wants no more data; upstream should stop emitting and release resources.
- **Error:** a step failed; the graph must fail, retry, or route errors per policy.
- **Close:** close connections/files/clients according to ownership.

Not every cancellation can roll back dispatched side effects. If an API already received a payment request, cancelling the client future does not guarantee the payment is cancelled. Idempotency or separate business compensation is required.

### 8.1. Who Owns Resources?

Explicitly designate owners:

| Resource | Typical owner |
| --- | --- |
| JDBC connection/cursor | Database source or repository adapter |
| File handle | File source/sink |
| HTTP client/connection pool | Service adapter or application lifecycle |
| Executor | Graph runtime or application container |
| Subscription | Subscriber/processor holding the subscription |
| Checkpoint store | Runtime/source coordinator |

Multiple operators should never independently close a shared client. Resources must be created, shared, and closed per defined lifecycles.

## 9. Error Contracts and Recovery Strategies

A graph must classify errors to decide behavior:

| Error category | Examples | Handling approach |
| --- | --- | --- |
| Invalid data | Missing customer ID, negative amount | Reject/quarantine or dead-letter |
| Transient I/O | Connection reset, HTTP 503 | Bounded retry with backoff |
| Permanent I/O | Bad credentials, unsupported schema | Fail or require intervention |
| Business conflict | Stale version, invalid state | Re-read state or apply business policy |
| Resource exhaustion | Queue full, rate limit, pool exhausted | Backpressure, throttle, or reject |
| Cancellation | Caller cancel, shutdown | Stop accepting work and clean up |

### 9.1. Errors in Processors

With CompletionStage, errors propagate as exceptional completions. Chained steps via `thenApply`/`thenCompose` generally skip execution when a prior stage fails, unless recovered via `exceptionally` or `handle`.

Example:

```java
CompletionStage<EnrichedOrder> safeEnrich =
        enrich.process(order)
              .exceptionally(error -> fallback(order, error));
```

Fallbacks are only appropriate when business rules permit substitute results. Never turn every error into a default object, as that hides bad data.

### 9.2. Retrying at the Right Boundary

Retries should sit near adapters that understand error classes and operation semantics. Retrying a pure processor is usually safe; retrying a side-effecting sink/API requires idempotency keys or versioning.

A retry policy should specify:

- Retryable error types.
- Maximum attempts and total deadline.
- Exponential backoff and jitter.
- System-wide retry budget.
- Behavior once retries are exhausted.
- Stable event ID/idempotency key across retry attempts.

### 9.3. Error Channels and Dead-Lettering

For long-lived streams, one bad record need not crash the whole graph. You can define:

```java
record ProcessingFailure<T>(
        T input,
        String stage,
        String errorCode,
        Throwable cause
) {}
```

An error sink can persist failed records with metadata for investigation and later replay. However, severe infrastructure failures such as losing the entire database connection may require halting the graph rather than dumping every record to dead-letter.

## 10. Backpressure and In-Flight Limits

Backpressure keeps emission rates aligned with downstream capacity. If a source emits 10,000 events/s while a sink writes only 2,000 events/s, queues grow unbounded without limits.

A contract must define when the source is permitted to emit more:

- When the processor has accepted the input.
- When the processor finishes.
- When the sink has buffered the item.
- When the sink has durably committed.

Later checkpoints tighten bounds on outstanding work, though latency and throughput characteristics differ. The contract must align with reliability goals.

### 10.1. Completion-Based Backpressure

In the `Emitter<T>` model above, `emit(value)` returns a CompletionStage. The source waits for that stage to complete before emitting the next element:

```text
read item 1 -> process -> sink commit -> emit completes
read item 2 -> process -> sink commit -> emit completes
...
```

This is simple and allows one in-flight element at a time. It suits small batches or moderate-throughput connectors.

### 10.2. Bounded Concurrency

To process $N$ elements concurrently, the source/runtime can issue up to $N$ permits. Each element holds a permit until the sink finishes; when released, the source emits another.

```mermaid
flowchart LR
    S["Source"] --> A["Admission window: N permits"]
    A --> P1["Processor task"]
    A --> P2["Processor task"]
    A --> PN["Processor task"]
    P1 --> K["Sink"]
    P2 --> K
    PN --> K
    K -. "release permit" .-> A
```

Do not confuse worker count with in-flight limits. An executor with 8 threads and a 100,000-task queue can still hold 100,008 outstanding items. Bound both active work and queued/outstanding work.

### 10.3. Reactive Streams Demand

With Flow, subscribers invoke `request(n)` to signal capacity. Publishers must emit only within demand. An asynchronous processor must:

- Track downstream demand.
- Maintain bounded queues for unprocessed inputs/outputs.
- Request from upstream only while capacity remains.
- Never emit outputs exceeding demand.
- Propagate cancellation upstream and to active tasks where possible.

## 11. Stateful Processors and Partitioning

Stateless processors can scale horizontally across many instances. Stateful processors must define how state is partitioned and updated.

Example:

```java
Map<String, Long> totalsByCustomer;
// state[customerId] += amountCents
```

If two workers update one customer's state without synchronization, updates can be lost. Options:

- Partition by key so all events for a key reach one owner.
- Use a concurrent state store with atomic updates.
- Use actors/mailboxes guaranteeing per-key sequentiality.
- Use a database/remote state store with versioning/transactions.

### 11.1. Checkpointing State

Stateful processors must checkpoint state alongside the corresponding source position. If state is saved without the offset, events may be re-applied. If the offset is saved before state, events may be skipped on restart.

Coordinate via transactions, snapshot protocols, or idempotent state updates. Explicitly document what a checkpoint covers:

- Processor state.
- Source offset/sequence.
- Pending outputs or sink transaction IDs if needed.
- Schema/state version.

### 11.2. Rebalancing

When a partition moves between workers, halt the old owner, checkpoint state, transfer ownership, and restore state on the new owner. Fencing/versioning prevents stale owners from writing after ownership transfers.

## 12. Thread-Safety and Execution Contexts

A processor contract must specify whether concurrent invocation is allowed:

- **Thread-safe:** multiple concurrent invocations supported.
- **Single-threaded:** runtime must serialize invocations.
- **Per-key serialized:** same-key events run sequentially; different keys can run concurrently.

Never assume every callback runs on its own thread. With CompletableFuture:

- `thenApply` often runs on the thread completing the prior stage if no executor is given.
- `thenApplyAsync` defaults to the common pool when no executor is passed.
- `supplyAsync` also uses the common pool when no executor is passed.

In production pipelines, specify executors by workload type and avoid running blocking I/O on the common ForkJoinPool.

## 13. Testing Component Contracts

### Source Contract

- Emits the right count of elements and preserves order if required.
- Signals complete exactly once.
- Signals error on read failures.
- Stops emitting after cancel.
- Closes cursors/files/connections on completion or cancellation.
- Never exceeds demand or in-flight limits.

### Processor Contract

- Outputs satisfy schema and invariants.
- Errors propagate properly.
- Does not mutate inputs if immutability is contracted.
- Supports concurrency as documented.
- Produces no duplicate side effects on retry.
- Restores state and checkpoints consistently.

### Sink Contract

- Writes accurate outputs.
- Distinguishes accepted, flushed, and durably committed.
- Handles duplicates per idempotency contract.
- Never reports completion before flushing/committing.
- Abort/close releases resources.
- Partial batch failures have clear semantics.

### Graph Contract

- Connects nodes with matching types.
- Routes errors to supervision/error paths.
- Propagates cancellation back to the source.
- Backpressure is not defeated by unbounded queues.
- Checkpoints align with sink commit semantics.

## 14. Java 17 Example: Connecting Source, Processor, and Sink

The example below defines asynchronous contracts and wires them into a graph:

- Source emits a list of orders.
- First processor validates inputs.
- Second processor enriches orders on a dedicated executor.
- Sink writes audit results on its own executor.
- Source waits for downstream completion before emitting the next element, providing simple backpressure.

Adapters in the example use simulated data so the program runs standalone without an external database or API.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class JavaDataflowContractsDemo {
    record RawOrder(
            String orderId,
            String customerId,
            long amountCents
    ) {}

    record ValidatedOrder(
            String orderId,
            String customerId,
            long amountCents
    ) {}

    record EnrichedOrder(
            String orderId,
            String customerId,
            long amountCents,
            String riskLabel
    ) {}

    @FunctionalInterface
    interface Emitter<T> {
        CompletionStage<Void> emit(T value);
    }

    interface Source<T> extends AutoCloseable {
        CompletionStage<Void> run(Emitter<? super T> downstream);

        @Override
        default void close() throws Exception {}
    }

    @FunctionalInterface
    interface Processor<I, O> {
        CompletionStage<O> process(I input);
    }

    interface Sink<T> extends AutoCloseable {
        CompletionStage<Void> write(T value);

        default CompletionStage<Void> complete() {
            return CompletableFuture.completedFuture(null);
        }

        default void abort(Throwable cause) {}

        @Override
        default void close() throws Exception {}
    }

    static <T> Source<T> fromIterable(List<T> values) {
        List<T> snapshot = List.copyOf(values);
        return downstream -> {
            CompletableFuture<Void> chain =
                    CompletableFuture.completedFuture(null);
            for (T value : snapshot) {
                chain = chain.thenCompose(
                        ignored -> downstream.emit(value).toCompletableFuture());
            }
            return chain;
        };
    }

    static <I, M, O> Processor<I, O> compose(
            Processor<I, M> first,
            Processor<M, O> second) {
        return input -> first.process(input)
                .thenCompose(second::process);
    }

    static <I, O> Emitter<I> connect(
            Processor<I, O> processor,
            Sink<O> sink) {
        return input -> processor.process(input)
                .thenCompose(sink::write);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService apiPool = Executors.newFixedThreadPool(2);
        ExecutorService sinkPool = Executors.newFixedThreadPool(1);

        Source<RawOrder> source = fromIterable(List.of(
                new RawOrder("O-101", "customer-1", 125_000),
                new RawOrder("O-102", "customer-2", 89_000),
                new RawOrder("O-103", "customer-1", 240_000)
        ));

        Processor<RawOrder, ValidatedOrder> validate = raw -> {
            if (raw.orderId() == null || raw.orderId().isBlank()
                    || raw.customerId() == null || raw.customerId().isBlank()
                    || raw.amountCents() <= 0) {
                return CompletableFuture.failedFuture(
                        new IllegalArgumentException("Invalid order: " + raw));
            }
            return CompletableFuture.completedFuture(
                    new ValidatedOrder(
                            raw.orderId(),
                            raw.customerId(),
                            raw.amountCents()));
        };

        Processor<ValidatedOrder, EnrichedOrder> enrich = order ->
                CompletableFuture.supplyAsync(() -> {
                    // Replace this calculation with a bounded remote call.
                    String risk = order.amountCents() >= 200_000
                            ? "REVIEW"
                            : "LOW";
                    return new EnrichedOrder(
                            order.orderId(),
                            order.customerId(),
                            order.amountCents(),
                            risk);
                }, apiPool);

        Sink<EnrichedOrder> sink = new Sink<>() {
            @Override
            public CompletionStage<Void> write(EnrichedOrder value) {
                return CompletableFuture.runAsync(
                        () -> System.out.println("SINK " + value),
                        sinkPool);
            }
        };

        Processor<RawOrder, EnrichedOrder> graph =
                compose(validate, enrich);
        Emitter<RawOrder> terminal = connect(graph, sink);

        try (source; sink) {
            source.run(terminal).toCompletableFuture().join();
            sink.complete().toCompletableFuture().join();
            System.out.println("PIPELINE completed");
        } catch (RuntimeException error) {
            sink.abort(error);
            throw error;
        } finally {
            apiPool.shutdown();
            sinkPool.shutdown();
            if (!apiPool.awaitTermination(5, TimeUnit.SECONDS)) {
                apiPool.shutdownNow();
            }
            if (!sinkPool.awaitTermination(5, TimeUnit.SECONDS)) {
                sinkPool.shutdownNow();
            }
        }
    }
}
```

Save as `JavaDataflowContractsDemo.java`, compile, and run on JDK 17+:

```text
javac JavaDataflowContractsDemo.java
java JavaDataflowContractsDemo
```

Output:

```text
SINK EnrichedOrder[orderId=O-101, customerId=customer-1, amountCents=125000, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-102, customerId=customer-2, amountCents=89000, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-103, customerId=customer-1, amountCents=240000, riskLabel=REVIEW]
PIPELINE completed
```

### Example Analysis

- `Source<T>` emits data through `Emitter<T>`; it does not need to know concrete processors.
- `Processor<I,O>` enforces input/output type relationships and returns a CompletionStage.
- `compose` chains two processors via thenCompose without blocking threads waiting for intermediate results.
- `connect` passes processor output to the sink.
- `fromIterable` sequences emissions; the next emission starts only once downstream completes the previous one.
- Dedicated executors keep API/enrichment and sink from sharing the same worker pool.
- Sink.complete is invoked after the source finishes to mark the final flush/commit boundary.

The example keeps one in-flight element at a time to illustrate backpressure semantics clearly, at lower throughput than a bounded-concurrency pipeline. Production can extend the source into an $N$-element window or use Flow demand, while still bounding queues and active requests.

## 15. When to Choose Custom Interfaces vs. Flow

| Scenario | Suitable choice |
| --- | --- |
| Sequential batch, simple pull source | Iterator/PullSource |
| One async request yielding one result | CompletionStage/CompletableFuture |
| Continuous events requiring demand | Flow.Publisher/Subscriber |
| Processor that both consumes and emits streams | Flow.Processor |
| Batched/transactional writes | BatchSink with explicit commit/abort |
| Persistence/replay across restarts | Broker/database connectors and checkpoints |
| Multi-step orchestration with side effects | Typed contracts + suitable transaction/outbox/saga |

Reactive Streams are not needed for every pipeline. For small batches, a pull source and CompletionStage may suffice. For long-lived event streams, Flow's explicit demand and cancellation help avoid unbounded queues. Choose based on lifecycle, throughput, and required guarantees.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using raw Object or Map on all edges | Type errors discovered only at runtime | Generic contracts and schema validation |
| Source directly invoking concrete processors | Tight coupling between nodes | Wire through interfaces/graph orchestrator |
| Processor mixing transforms and connection handling | Hard to test and swap connectors | Move I/O into adapters |
| Sink reporting completion upon enqueueing | Checkpoints advance before durable commit | Define write/commit semantics |
| Push source without demand | Unbounded queue and memory growth | Flow demand, bounded queue, or pause |
| Spawning unbounded futures per onNext | In-flight tasks explode | Bounded concurrency window |
| Using common pool for blocking I/O | Ties up shared workers | Dedicated executor and timeouts |
| Swallowing exceptions and returning default objects | Corrupted data treated as success | Error contracts and deliberate quarantine/fallback |
| Retrying non-idempotent side effects | Duplicate writes/calls | Stable event IDs and idempotency keys |
| Cancelling futures without stopping resources | Requests/files/connections keep running | Propagate cancellation and clean up |
| Unspecified thread-safety | Race conditions in stateful processors | Single-threaded or keyed serialization |
| Closing shared clients from individual nodes | Other nodes lose connectivity | Define resource ownership |

## 17. Applied Exercises

### Exercise 1 — Choosing a Source Contract

A file reader reads 10 million lines in batches. Should pull or push be chosen?

**Hint:** A pull source or iterator lets downstream control read speed and avoids holding many lines in memory. Reading in chunks can improve throughput.

### Exercise 2 — CompletionStage or Flow?

An HTTP request fetching a customer profile returns exactly one response. A topic emits an unbounded event stream. Which abstractions fit?

**Hint:** CompletionStage fits request/response; Flow fits multi-element streams with demand and cancellation.

### Exercise 3 — Sink Completion

A sink writes data into an internal buffer and immediately returns a completed future. The pipeline commits the source offset right after. What is the risk?

**Hint:** The process can crash before the buffer flushes; since the source offset already advanced, data can be lost. Define write completion as durable commit or coordinate checkpoints/transactions.

### Exercise 4 — Backpressure

A subscriber can process only 5 events concurrently. How many events should it request initially?

**Hint:** Request 5 initially, then request more as items finish and capacity opens. If each event triggers fan-out child tasks, account for fan-out too.

### Exercise 5 — Stateful Processors

A processor summing by customerId runs across 4 workers. What must be guaranteed?

**Hint:** All events with the same customerId must route to the same owner, or the state store must support atomic updates/versioning; checkpoint state together with source position.

### Exercise 6 — API Retries

A sink sends a shipment creation request; the server succeeds, yet the response times out. How should it retry?

**Hint:** Use a stable idempotency key per shipment command and query the outcome; never generate a new key per attempt.

## 18. Checklist for Designing Source, Processor, and Sink

Before wiring a graph, define:

1. Does the source use pull, push, or Flow publisher?
2. What are the input/output data types of each node?
3. Does the processor return one output, Optional, many outputs, or a stream?
4. Is the processor stateless, thread-safe, or per-key serialized?
5. Does the sink complete when accepted, flushed, or durably committed?
6. Who owns connections, file handles, executors, and subscriptions?
7. Are errors propagated, retried, fallen back, or dead-lettered?
8. Does cancellation propagate back to the source and active requests?
9. Does backpressure use demand, completion, semaphores, or bounded queues?
10. Does the in-flight limit cover queued tasks and pending retries?
11. Which source positions and states are included in checkpoints?
12. Do outputs/offsets have transactions or idempotency for recovery?
13. Are duplicates, crashes, cancellations, full queues, and partial failures tested?
14. Which metrics measure demand, queue depth, service time, and commit lag?

## 19. Summary

In Java dataflow, **Sources** produce data, **Processors** transform data, and **Sinks** finalize outputs. Generic interfaces clarify input/output types; CompletionStage represents a single asynchronous step; the Flow API models multi-element streams with demand and cancellation.

Contracts must specify lifecycle, errors, thread-safety, resource ownership, backpressure, and commit timing. In particular, distinguish data accepted into buffers from durably persisted data. Checkpoints must advance only as far as the sink genuinely guarantees.

With explicit contracts, graphs can be composed from independent nodes, implementations swapped without changing business logic, and boundaries tested cleanly. A solid Java dataflow program maintains **type safety, bounded execution, failure semantics, and recoverability** from source to sink.
