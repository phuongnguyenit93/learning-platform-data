# Role of Reactor or RxJava in Asynchronous Streams

> **Chapter:** Processing Tools  
> **Module:** DATA_PROCESSING  
> **Objective:** Understand why Reactor and RxJava are useful for building asynchronous data processing streams in Java; distinguish `Publisher`, `Subscriber`, `Subscription`, demand/backpressure, cold/hot sources, Schedulers, and chained operators. Learners choose properly between Reactor's `Flux`/`Mono` and RxJava's `Flowable`/`Observable`, control concurrency, ordering, errors, retries, and resources, and connect these to batch, streaming, checkpoints, and distributed processing.

A system receives payment messages, validates schemas, enriches product data, filters, groups, sums, and writes results. In a sequential version, each step finishes before the next starts. When calling APIs or databases with unpredictable latency, waiting sequentially wastes time. However, naively spawning many threads to fire concurrent requests causes unbounded queues, duplicate writes on retry, out-of-order results, and unobserved failures.

**Reactor** and **RxJava** are two *reactive programming* libraries that express **data streams arriving asynchronously** using declarative operators: transforming, filtering, combining, capping concurrent tasks, handling errors, cancelling subscriptions, and merging sources with varying completion times. They coordinate streams **inside a Java application**, yet **do not replace** brokers, databases, state stores, checkpoints, or output publication protocols in a DATA_PROCESSING pipeline.

This lesson uses foundational concepts independent of any single library release. Primary examples use Java 17 and Reactor Core; comparison sections cover RxJava 3. In real projects, select compatible dependency versions from your project BOM/build rather than copying random version numbers.

## 1. What Problem Needs an Asynchronous Stream?

Suppose a batch has 1,000 payment events. For each event, a service must look up catalog info over the network, check status, and write an analytical result.

~~~text
Source -> Parse -> Validate -> Catalog lookup -> Normalize -> Aggregate -> Sink
                            network latency
~~~

With sequential calls, each lookup must finish before the next starts. Concurrency can hide I/O latency, provided we **bound in-flight work** and **prevent a fast producer from overwhelming a slow consumer**.

### 1.1. Three Concepts to Keep Separate

| Concept | Meaning | Does Not Automatically Imply |
| --- | --- | --- |
| **Asynchronous** | Submit work and receive results later without necessarily blocking to wait | Having multiple CPU cores |
| **Non-blocking** | Execution thread does not sit idle waiting on blocking I/O | Every line of code is automatically non-blocking |
| **Concurrent** | Multiple tasks make progress interleaved or simultaneously | Completion order matches source order |

A `flatMap` pipeline issuing concurrent HTTP requests can emit responses in completion order; preserving input order requires intentional use of `concatMap`, `flatMapSequential`, or explicit reordering. Calling a blocking API inside an event-loop callback without switching to an appropriate Scheduler means using Reactor **does not make that call non-blocking**.

### 1.2. When Reactive Helps

- Combining multiple asynchronous sources: message broker adapters, HTTP/gRPC clients, non-blocking database drivers.
- Expressing the pipeline as an **event stream** rather than deeply nested callback loops.
- Propagating backpressure/demand across protocol-compliant components.
- Bounding concurrency and buffering at I/O boundaries.
- Declaring timeouts, retries, and explicit error-routing branches.
- Managing cancellation/cleanup when consumers stop or requests abort.
- Processing item by item rather than materializing entire inputs upfront.

### 1.3. When Reactive Is Unnecessary

When processing a small in-RAM list via normalization, `filter`, `groupingBy`, and `Collectors`, Java Collections/Stream API is simpler and easier to verify. When workloads are mostly CPU-bound, adding schedulers or non-blocking wrappers does not automatically speed them up; it may add context switching and overhead.

**Choose tools by workload profile and recovery requirements**, not by library buzzwords.

## 2. Reactive Streams: Publisher, Subscriber, Subscription, and Demand

Reactor and RxJava 3's `Flowable` implement the Reactive Streams model. At its core is a protocol where a subscriber **requests up to the maximum number of items it is ready to receive**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(E01)
    P->>S: onNext(E02)
    S->>P: request(1)
    P->>S: onNext(E03)
    P->>S: onComplete()
~~~

### The Roles

- **Publisher:** Source emitting 0 to many elements per subscription, potentially completing or failing.
- **Subscriber:** Receives `onSubscribe`, `onNext`, `onError`, `onComplete`.
- **Subscription:** Binds one subscriber to one publisher; provides `request(n)` and `cancel()`.
- **Demand:** Count of items requested by downstream not yet delivered; not a fixed queue size across every system.
- **Backpressure:** Mechanism preventing a consumer from being forced to accept items faster than requested when producer/operators honor semantics.

A subscriber can call `request(1)` and request again after processing the prior item. Many Reactor operators manage requests internally and **prefetch** batches of items to boost throughput; never conclude all publishers emit strictly one item per application callback.

### 2.1. Signal Protocol

For any single subscription:

~~~text
onSubscribe
  -> onNext* -> onComplete
  OR
  -> onNext* -> onError
  OR
  -> cancel
~~~

Terminal signals `onError` and `onComplete` end the stream: no valid items follow on that same subscription. An error is not treated as "a bad event to skip and continue" unless an intentional error-handling operator is applied.

### 2.2. Backpressure Is Not Durability

A subscriber requesting 2 items and receiving E01 and E02 **does not prove** E01/E02 were durably committed to a database. `request(n)` only regulates signal flow; source offset commits, retry queues, outboxes, and sink transactions are separate responsibilities.

### 2.3. Sources May Not Respect Rate Limits

An external event callback or interface can push data without honoring demand. When an adapter must buffer, drop, or error, pick an explicit policy and track lost events. Never assume every source "wrapped as a Flux" propagates backpressure back to an external producer.

## 3. Reactor: Flux and Mono

Reactor Core exposes two familiar types:

| Type | Emitted Item Count | Example |
| --- | --- | --- |
| `Mono<T>` | At most one value, or empty/error completion | One HTTP response, one DB lookup, a commit result |
| `Flux<T>` | Zero, one, or many values | Events from a batch, multiple records, a result stream |

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> numbers = Flux.just(1, 2, 3, 4, 5);

Flux<Integer> doubledEven = numbers
    .filter(n -> n % 2 == 0)
    .map(n -> n * 2);
// On subscribe, emits 4 and 8.

Mono<String> one = Mono.just("ready");
Mono<String> empty = Mono.empty();
Mono<String> failure = Mono.error(
    new IllegalStateException("lookup failed")
);
~~~

### 3.1. Lazy Composition and Subscription

Defining a pipeline usually performs no business work yet. With a cold publisher, execution starts upon subscription:

~~~java
Mono<String> lookup = Mono.fromSupplier(() -> {
    System.out.println("lookup evaluated");
    return "SKU-A";
});

// Work inside supplier has not executed yet.
lookup.subscribe(value -> System.out.println(value));
~~~

Subscribing twice to a cold publisher can execute the supplier twice. This **matters for side effects**: placing a card charge or DB insert inside a source and subscribing twice can duplicate effects without idempotency.

### 3.2. Reading Operator Chains

~~~text
source Flux
  -> map:     normalize each element
  -> filter:  select valid records for branch
  -> flatMap: perform async I/O, may return out of source order
  -> collect: build bounded snapshot result
  -> subscribe: activate stream and receive terminal signal
~~~

`map` applies a synchronous function returning a plain value. `flatMap` applies when each element maps to another Publisher, e.g., `Mono<Response>` from an HTTP client. `collectList()` turns a bounded `Flux` into `Mono<List<T>>`, so it **buffers all elements** and is unsuitable for unbounded streams.

### 3.3. Reactor Is Not a Broker

`Flux` describes receiving and transforming signals within a subscription; it has no durable log, partition ownership, event replay policy, or checkpoints. When consuming from Kafka, RabbitMQ, or CDC, adapters/drivers and application design govern ACKs, retries, external backpressure, and recovery.

## 4. RxJava 3: Flowable, Observable, Single, Maybe, and Completable

RxJava 3 likewise offers a rich set of reactive types:

| RxJava 3 | Meaning | Key Notes |
| --- | --- | --- |
| `Flowable<T>` | Many elements, supports Reactive Streams backpressure | Best when demand between producer/consumer is required |
| `Observable<T>` | Many elements, **no** Reactive Streams backpressure | Needs another buffering/loss policy if producer outpaces consumer |
| `Single<T>` | Exactly one value or error | Fits a required response |
| `Maybe<T>` | Zero or one value, or error | Fits a lookup that may return empty |
| `Completable` | Completion or error signal only | Fits operations returning no payload |

Example:

~~~java
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Single;

Flowable<Integer> values = Flowable.just(1, 2, 3, 4);

Flowable<Integer> selected = values
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10);

Single<Long> count = selected.count();
~~~

`Flowable` and `Observable` **are not two names for identical semantics**. Against a fast producer, `Observable` has no Reactive Streams `Subscription.request(n)`; bounding load requires explicit operators/schedulers and buffer/loss/error policies. Choose `Flowable` whenever demand/backpressure is part of the contract.

### 4.1. Where Do Reactor and RxJava Differ?

| Aspect | Reactor | RxJava 3 |
| --- | --- | --- |
| 0..N with backpressure | `Flux` | `Flowable` |
| 0..1 | `Mono` | `Maybe` (0..1) or `Single` (exactly 1) |
| 0..N without backpressure | No primary dedicated type | `Observable` |
| Schedule upstream source thread | `subscribeOn` | `subscribeOn` |
| Switch downstream execution context | `publishOn` | `observeOn` |
| Blocking I/O adapter | `boundedElastic` usually fits | `Schedulers.io()` is an option; bound concurrency further by load |
| Cancellation | `Disposable.dispose()` / Subscription cancel | `Disposable.dispose()` or Subscription cancel |
| Ecosystem | Tight integration with Reactor-based components | Widely used in RxJava apps and diverse streams |

Never translate operator names across libraries without checking **exact overloads, typing, backpressure, and error semantics**.

## 5. Operator Structure: map, flatMap, concatMap, flatMapSequential

When each event triggers an async task, operator choice governs **concurrency**, **ordering**, and **buffer memory**.

Suppose E01, E02, and E03 hit an API taking 80, 10, and 30 ms respectively.

| Reactor Operator | Concurrent? | Output Order | Typical Use Case |
| --- | --- | --- | --- |
| `map(fn)` | No async inner publisher | Matches upstream signal order | Fast synchronous transform |
| `flatMap(fn)` | Subscribes to multiple inner publishers | Inner emission order (may differ from input) | Independent I/O, order unimportant |
| `concatMap(fn)` | Processes inner publishers sequentially in source order | Preserves encounter order | Steps needing strict ordering |
| `flatMapSequential(fn, concurrency)` | Starts multiple inner publishers concurrently | Emits in input order, may buffer | Parallel I/O requiring ordered output |

~~~java
Flux<String> input = Flux.just("E01", "E02", "E03");

Flux<String> concurrent = input.flatMap(
    id -> lookupAsync(id), 3
);

Flux<String> ordered = input.flatMapSequential(
    id -> lookupAsync(id), 3
);

Flux<String> oneAtATime = input.concatMap(
    id -> lookupAsync(id)
);
~~~

Here `lookupAsync` is a real-system function returning `Mono<String>`; this snippet illustrates operators and **is not a standalone program**. A self-contained example with sources and outputs appears later.

### 5.1. Preserving Order Has a Cost

If E01 is very slow while E02/E03 finish quickly, `flatMapSequential` must **buffer post-E01 results** to emit in order. Raising concurrency does not raise throughput indefinitely; evaluate latency, memory, and cancellation.

`concatMap` lowers inner concurrency, simplifying sequential state at the cost of throughput on slow I/O. `flatMap` runs faster for independent work, but downstream must never assume the latest event arrives last.

### 5.2. Async Completion Order Differs from Event Time and Offsets

Even though `flatMapSequential` preserves encounter order within a Flux, it does not guarantee inputs are ordered by `eventTime`. If source offsets do not reflect monotonically increasing event times, preserving offset order does not solve late events or time windows.

## 6. Schedulers, Blocking I/O, and Resource Bounds

Asynchronous does not mean spawning a new thread per element. Reactor and RxJava use Schedulers to control where subscriptions occur and where specific stages execute.

### 6.1. Reactor: subscribeOn and publishOn

~~~java
Mono<String> blockingLookup = Mono
    .fromCallable(() -> legacyClient.fetchProduct("SKU-A"))
    .subscribeOn(Schedulers.boundedElastic());

Flux<String> transformed = Flux.just("A", "B")
    .publishOn(Schedulers.parallel())
    .map(String::toUpperCase);
~~~

This is integration sample code; `legacyClient` is an application dependency.

- `subscribeOn` schedules subscription and upstream source work; it does not simply "switch every operator after it".
- `publishOn` switches downstream signal execution context from that call onward; it may involve buffering/prefetching.
- `Schedulers.boundedElastic()` isolates **blocking calls** away from event-loop threads in Reactor; it does not turn blocking I/O into non-blocking I/O.
- `Schedulers.parallel()` fits short CPU-bound tasks; never hold long blocking operations on it.
- Enforce `flatMap(..., concurrency)` or bulkheads to protect downstream services and resources.

### 6.2. RxJava: subscribeOn and observeOn

~~~java
Single<Product> product = Single
    .fromCallable(() -> blockingCatalog.get("SKU-A"))
    .subscribeOn(Schedulers.io());

Flowable<String> processed = Flowable
    .just("A", "B", "C")
    .observeOn(Schedulers.computation())
    .map(String::toLowerCase);
~~~

This assumes `Product` and `blockingCatalog` exist in the app. `Schedulers.io()` in RxJava targets I/O yet cannot replace connection limits; requests, threads, queues, and sink writes must still respect capacity budgets.

### 6.3. Never Call block() Inside an Event-Loop/Server Handler

~~~java
// Anti-pattern inside a reactive request handler:
String result = httpClientCallMono.block();
~~~

Calling `block()` can stall a thread serving many requests. In reactive apps, normally **return the `Mono`/`Flux`** to the framework for async orchestration. `block()` belongs only at **controlled CLI/test/synchronous batch boundaries**, with timeouts and clear thread awareness.

### 6.4. Schedulers Do Not Enforce Backend Backpressure

If an API handles only 20 concurrent requests while `flatMap` spawns 10,000 tasks, adding a Scheduler does not fix load policy. Bound concurrency, connection pools, retry budgets, timeouts, and queues; when downstream overloads, **throttle demand or hand off durably** rather than silently dropping payments.

## 7. Cold, Hot, Share, and Replay: What Does Each Subscription Actually Do?

A key design choice in reactive pipelines is whether a source **replays work for each new subscriber**.

### 7.1. Cold Sources

With an unshared `Flux.fromIterable(list)` or `Mono.fromCallable(...)`, each subscription typically restarts from the beginning.

~~~java
Flux<Integer> source = Flux.defer(() -> {
    System.out.println("new subscription");
    return Flux.just(1, 2, 3);
});

source.subscribe(System.out::println);
source.subscribe(System.out::println);
// Two subscriptions, each receives 1, 2, 3.
~~~

If the source executes a payment write or a network request with side effects, subscribing twice can repeat it. **A subscription is not an idempotency key**.

### 7.2. Hot Sources

A hot source can emit regardless of when a specific subscriber joins. Late subscribers may miss prior signals depending on source replay/buffer policy.

~~~text
Hot source: E01 -- E02 -- E03 -- E04 -- E05
                          ^
                    subscriber joins
Possible view:            E03 -- E04 -- E05
~~~

Never assume `Flux` automatically retains full history. A broker with durable logs/offsets differs fundamentally from an in-RAM hot publisher.

### 7.3. share, cache, and replay

- `share()` in Reactor shares one upstream subscription among concurrent subscribers; it is not durable replay.
- `cache()` retains/replays signals per configuration; evaluate **memory, TTL, terminal signals**, and cache size.
- `Sinks` in Reactor offer multicast/replay/unicast variants; pick explicit overflow policies.
- RxJava's `publish`/`refCount`/`replay` also define connection and replay semantics for subscribers.

**Never treat an unbounded cache as a "zero data loss" promise.** Business data requires durable storage, replay policies, and idempotent sinks.

### 7.4. Two Subscribes Do Not Create Atomic Fan-Out

~~~java
Flux<Payment> source = loadPayments();

source.subscribe(this::writeLedger);
source.subscribe(this::updateDashboard);
~~~

This illustrative snippet assumes `Payment` and both callbacks exist. On a cold source, two subscriptions can re-read/re-load inputs independently. Even on a shared source, two sinks can succeed or fail independently.

Use a fan-out contract, retry/outbox/transactions, or release manifests when multiple outputs must stay consistent. Two `subscribe` calls do not provide atomic multi-sink publication.

## 8. Backpressure, Prefetch, and Overload Policies

Backpressure coordinates demand across protocol-compliant stages, yet you must know **the boundaries where it holds**.

### 8.1. Request(n) in a Subscriber

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription sub) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("received=" + value);
        request(1);
    }
});
~~~

This code requests one element, processes the callback, and requests the next. Printing a log is not a durable business commit; `request(1)` regulates reactive chain signals, not external transaction ACKs.

### 8.2. Prefetch and Buffering

Some operators (such as `publishOn` and flattening operators) use **prefetch** and buffers to boost throughput:

- Downstream requesting one item does not mean upstream fetched only one network message.
- Buffers can hold events not yet durably written to a sink.
- Cancelling a subscription does not automatically nack/ack a broker message.
- When sizing concurrency, factor in payload size, prefetch, memory, and connection pools.

### 8.3. Overflow Policies Need a Business Contract

| Policy | What Happens | When to Use |
| --- | --- | --- |
| Cooperative demand | Producer matches downstream pace | Source/adapter genuinely propagates backpressure |
| Bounded buffer | Absorbs bursts within RAM limits | Explicit cap and overflow decision exist |
| Drop | Discards excess signals | Only droppable telemetry, never core payments |
| Latest | Keeps latest state, drops intermediates | UI updates not needing every intermediate frame |
| Error | Emits failure on overload | Explicit recovery/replay exists |
| Durable queue/handoff | Persists backlog durably | Data carries mandatory reprocessing obligation |

Never use `onBackpressureDrop` to discard payment events while still claiming accurate revenue totals. Where lost updates are allowed (e.g., UI refresh), document best-effort coverage clearly.

### 8.4. Concurrency Limits Must Account for Latency

A practical estimate from Little's Law:

\[
L \approx \lambda W,
\]

where L is in-flight requests, \(\lambda\) is throughput, and W is average latency. If downstream averages 200 ms/request and the target is 100 requests/s, average concurrency is ~20 under ideal conditions. Add headroom for p95/p99 latency plus upstream/sink limits; this is not a "hardcoded 20 default".

If upstream pushes 10,000 events/s while the sink handles 500/s, any bounded buffer will fill; throttle intake, use a durable handoff, or scale capacity. A Scheduler cannot create infinite capacity.

### 8.5. Cancellation Differs from Undoing External Effects

`cancel()` or `dispose()` signals no more items are wanted, yet an in-flight network request may still complete and commit an external side effect. Never equate a cancelled `Mono` with "payment definitely did not commit". Use idempotency keys and reconciliation against authoritative state.

## 9. Errors, Timeouts, Retries, and Side Effects

In reactive flows, `onError` **terminates the subscription**, unlike an ordinary input row. Specify which errors retry, which quarantine, and which fail the whole scope.

### 9.1. Error Classification

| Situation | Category | Handling Direction |
| --- | --- | --- |
| HTTP 503 / transient timeout | Transient | Bounded retry with backoff/jitter |
| DB connection reset | Transient | Retry with idempotency |
| Invalid payment schema | Data invalid | Reject/quarantine with eventId/reason |
| Same eventId, different amount | Identity conflict | Fail or apply source correction policy |
| Currency outside USD report | Business routing | Route/filter with explicit reason |
| Worker loses partition lease | Coordination | Rebalance / fence stale writer |
| Sink commits but ACK lost | Unknown outcome | Reconcile or idempotent retry |

### 9.2. onErrorResume Is a Conditional Fallback

~~~java
Mono<Product> lookup = catalogClient.getProduct("SKU-A")
    .timeout(Duration.ofSeconds(2))
    .onErrorResume(TemporaryCatalogException.class,
        error -> fallbackCatalog.lookup("SKU-A"));
~~~

`Product`, `catalogClient`, and exceptions are real-system dependencies, not a complete sample app. Using a stale cache may fit if allowed by contract and tagged with `referenceVersion`. Never write a blanket `onErrorResume(error -> Mono.empty())` that silently swallows payment data.

### 9.3. Retries Need Budgets and Classification

~~~java
Mono<Product> lookup = catalogClient.getProduct("SKU-A")
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(error ->
                error instanceof TemporaryCatalogException)
    );
~~~

In Reactor, `Retry.backoff(2, ...)` allows at most **two retries** after the initial attempt. Never retry data conflicts without changing the source, as it loops futilely; network/DB retries need timeouts, budgets, and overload protection.

### 9.4. Retry Placement Determines Replay Scope

~~~text
source -> parse -> lookup -> sink -> retry (outer subscription)
~~~

Placing retry around the entire chain can **resubscribe from the source** and reprocess every item before the failure. Placing retry inside a single `Mono` lookup replays mainly that lookup. Know what already persisted durably and verify idempotent effects before placing retries.

### 9.5. Timeouts Do Not Prove Server Rollback

An HTTP request may have committed on the server while the response was lost. Retrying risks doubling effects. For payments, rely on `operationId`, idempotent APIs, authoritative status queries, and reconciliation — never `retryWhen` alone.

### 9.6. Observing Terminal/Cancel Signals

`doOnError`, `doOnComplete`, and `doFinally` help with monitoring. `doFinally` receives the termination type (complete/error/cancel). Use hooks strictly for observation or non-business cleanup; remember retries/resubscriptions re-trigger hooks.

Avoid high-cardinality metric labels like `eventId`, customer IDs, or raw payloads. Use bounded labels like `reasonCode`, `outcome`, and `source`.

## 10. Fixture: Same Batch with Replays, Filtering, and Async Calls

We want to sum **PAID and LIVE** payments grouped by `(day, product, USD)`. Input snapshot `S42` contains **11 raw messages**, consisting of **9 logical events** and **2 exact replays**. Replays can arrive late or in different positions. No business corrections exist here, so **same eventId with different payload is a conflict**.

### 10.1. Input Data

| Raw Row | eventId | Product | Status | Channel | Amount USD | Classification |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | LIVE | 100.00 | Unique, accepted |
| 2 | E02 | A | PAID | LIVE | 40.00 | Unique, accepted |
| 3 | E03 | B | PAID | LIVE | 50.00 | Unique, accepted |
| 4 | E04 | B | PENDING | LIVE | 90.00 | Unique, filtered |
| 5 | E05 | B | PAID | LIVE | 30.00 | Unique, accepted |
| 6 | E06 | C | PAID | LIVE | 20.00 | Unique, accepted |
| 7 | E07 | A | PAID | TEST | 60.00 | Unique, filtered |
| 8 | E08 | B | PAID | LIVE | 15.00 | Unique, accepted |
| 9 | E09 | C | PAID | LIVE | 5.00 | Unique, accepted |
| 10 | E03 | B | PAID | LIVE | 50.00 | Replay of E03 |
| 11 | E05 | B | PAID | LIVE | 30.00 | Replay of E05 |

Raw count differs from logical event count; never use `productId` to deduplicate payments because multiple payments for the same product are valid.

### 10.2. Expected Result

| Group Day, Product, USD | Accepted Count | Sum USD |
| --- | ---: | ---: |
| 2026-11-28 / A | 2 | 140.00 |
| 2026-11-28 / B | 3 | 95.00 |
| 2026-11-28 / C | 2 | 25.00 |
| **Total** | **7** | **260.00** |

Invariants:

\[
N_{\mathrm{raw}}=11,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=2,\quad 11=9+2.
\]

\[
N_{\mathrm{accepted}}=7,\quad
N_{\mathrm{filtered}}=2,\quad 9=7+2.
\]

\[
T_A=100+40=140,\quad
T_B=50+30+15=95,\quad
T_C=20+5=25.
\]

\[
T_A+T_B+T_C=260.00\ \mathrm{USD}.
\]

Only the exact **260.00 USD** result may be reported. Recomputing the same snapshot does not create 260 USD of new revenue.

### 10.3. Goal of the Reactor Pipeline

~~~mermaid
flowchart LR
    A["Flux from snapshot S42"] --> B["Validate + dedup by eventId"]
    B --> C["Filter PAID and LIVE"]
    C --> D["Async enrichment with max concurrency=3"]
    D --> E["Serialized aggregate"]
    E --> F["Immutable Mono<Report>"]
    F --> G["Validate then publish by revision"]
~~~

In the example, `Mono.delay` simulates async completion; it **is not a real HTTP client**. `flatMapSequential` runs at most three concurrent async inner branches while emitting in normalized source order; aggregation receives serialized signals into a single temporary state.

**Explicit trade-off:** To detect replays across the whole snapshot, the example holds all unique events in a Map in RAM prior to async transformation. This safely illustrates bounded data, **not an optimal state design for unbounded streams**.

## 11. Java 17 + Reactor Core: Pipeline with Async, Bounded Concurrency, and Reconciliation

Save the code below as `ReactorAsyncProcessingDemo.java`. The project needs `io.projectreactor:reactor-core` managed by build/BOM for compatible versions. `analyze` returns `Mono<Report>` without subscribing or blocking; `main` calls `block(timeout)` solely at the CLI boundary to display results. Uses only Reactor Core and JDK 17.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.LocalDate;
import java.util.*;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactorAsyncProcessingDemo {
    enum Status { PAID, PENDING }
    enum Channel { LIVE, TEST }

    record Payment(
        String eventId,
        String productId,
        Status status,
        Channel channel,
        BigDecimal amount
    ) {
        boolean accepted() {
            return status == Status.PAID
                && channel == Channel.LIVE;
        }
    }

    record GroupKey(
        LocalDate day, String productId, String currency
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;

            int p = productId.compareTo(other.productId);
            if (p != 0) return p;

            return currency.compareTo(other.currency);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record Report(
        long raw,
        long unique,
        long replay,
        long accepted,
        long filtered,
        SortedMap<GroupKey, Stats> groups,
        BigDecimal total
    ) {
        Report {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }
    }

    // Snapshot state is created fresh per subscription.
    static final class Snapshot {
        private long raw;
        private final Map<String, Payment> unique =
            new LinkedHashMap<>();

        void accept(Payment event) {
            Objects.requireNonNull(event);
            raw = Math.addExact(raw, 1L);

            Payment old = unique.putIfAbsent(
                event.eventId(), event
            );
            if (old != null && !old.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + event.eventId()
                );
            }
        }
    }

    // Receives only unique and accepted events.
    static final class Aggregate {
        private long accepted;
        private final SortedMap<GroupKey, Stats> groups =
            new TreeMap<>();

        void accept(Payment event) {
            accepted = Math.addExact(accepted, 1L);

            GroupKey key = new GroupKey(
                LocalDate.parse("2026-11-28"),
                event.productId(),
                "USD"
            );
            groups.merge(
                key,
                new Stats(event.amount(), 1L),
                Stats::plus
            );
        }

        Report finish(long raw, long unique) {
            BigDecimal total = groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

            return new Report(
                raw,
                unique,
                Math.subtractExact(raw, unique),
                accepted,
                Math.subtractExact(unique, accepted),
                groups,
                total
            );
        }
    }

    static Payment p(
            String id, String product,
            Status status, Channel channel,
            String amount) {
        BigDecimal money = new BigDecimal(amount)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (money.signum() <= 0) {
            throw new IllegalArgumentException(
                "Positive amount required"
            );
        }
        if (id == null || id.isBlank()
                || product == null || product.isBlank()) {
            throw new IllegalArgumentException(
                "Missing business key"
            );
        }

        return new Payment(
            id.trim().toUpperCase(Locale.ROOT),
            product.trim().toUpperCase(Locale.ROOT),
            Objects.requireNonNull(status),
            Objects.requireNonNull(channel),
            money
        );
    }

    static List<Payment> fixture() {
        return List.of(
            p("E01", "A", Status.PAID,
                Channel.LIVE, "100.00"),
            p("E02", "A", Status.PAID,
                Channel.LIVE, "40.00"),
            p("E03", "B", Status.PAID,
                Channel.LIVE, "50.00"),
            p("E04", "B", Status.PENDING,
                Channel.LIVE, "90.00"),
            p("E05", "B", Status.PAID,
                Channel.LIVE, "30.00"),
            p("E06", "C", Status.PAID,
                Channel.LIVE, "20.00"),
            p("E07", "A", Status.PAID,
                Channel.TEST, "60.00"),
            p("E08", "B", Status.PAID,
                Channel.LIVE, "15.00"),
            p("E09", "C", Status.PAID,
                Channel.LIVE, "5.00"),
            p("E03", "B", Status.PAID,
                Channel.LIVE, "50.00"),
            p("E05", "B", Status.PAID,
                Channel.LIVE, "30.00")
        );
    }

    static Mono<Report> analyze(List<Payment> source) {
        return Flux.fromIterable(source)
            // 1. Capture full input scope, detect
            // replays and conflicts before aggregating.
            .collect(
                Snapshot::new,
                Snapshot::accept
            )

            // 2. Emit Flux of unique events.
            .flatMap(snapshot ->
                Flux.fromIterable(snapshot.unique.values())
                    .filter(Payment::accepted)

                    // 3. Simulate non-blocking async I/O.
                    // At most 3 concurrent inner Monos.
                    // Emit downstream in encounter order.
                    .flatMapSequential(
                        event -> Mono
                            .delay(Duration.ofMillis(5))
                            .map(tick -> event),
                        3
                    )

                    // 4. Serialized through one
                    // subscriber/aggregate state.
                    .collect(
                        Aggregate::new,
                        Aggregate::accept
                    )

                    // 5. Return immutable report.
                    .map(aggregate -> aggregate.finish(
                        snapshot.raw,
                        snapshot.unique.size()
                    ))
            );
    }

    static GroupKey g(String product) {
        return new GroupKey(
            LocalDate.parse("2026-11-28"),
            product,
            "USD"
        );
    }

    static void verify(Report r) {
        if (r.raw() != 11L
                || r.unique() != 9L
                || r.replay() != 2L
                || r.accepted() != 7L
                || r.filtered() != 2L
                || r.groups().size() != 3
                || !new Stats(
                    new BigDecimal("140.00"), 2L
                ).equals(r.groups().get(g("A")))
                || !new Stats(
                    new BigDecimal("95.00"), 3L
                ).equals(r.groups().get(g("B")))
                || !new Stats(
                    new BigDecimal("25.00"), 2L
                ).equals(r.groups().get(g("C")))
                || r.total().compareTo(
                    new BigDecimal("260.00")
                ) != 0) {
            throw new AssertionError(
                "Reactive report invariants failed"
            );
        }
    }

    public static void main(String[] args) {
        List<Payment> source = fixture();

        // Block only at CLI/test boundary;
        // reactive services return Mono<Report>.
        Report result = Objects.requireNonNull(
            analyze(source).block(Duration.ofSeconds(10))
        );
        verify(result);

        // Another subscription on the same immutable List
        // yields an identical report with no sink effects.
        Report rerun = Objects.requireNonNull(
            analyze(source).block(Duration.ofSeconds(10))
        );
        if (!result.equals(rerun)) {
            throw new AssertionError(
                "Rerun changed report"
            );
        }

        List<Payment> bad = new ArrayList<>(source);
        bad.add(
            p("E03", "B", Status.PAID,
                Channel.LIVE, "51.00")
        );

        boolean conflictRejected = false;
        try {
            analyze(bad).block(Duration.ofSeconds(10));
        } catch (IllegalStateException expected) {
            conflictRejected = true;
        }

        boolean immutable = false;
        try {
            result.groups().clear();
        } catch (UnsupportedOperationException expected) {
            immutable = true;
        }

        if (!conflictRejected || !immutable) {
            throw new AssertionError(
                "Missing conflict/immutability guard"
            );
        }

        System.out.println(
            "raw=" + result.raw()
            + " unique=" + result.unique()
            + " replay=" + result.replay()
        );
        System.out.println(
            "accepted=" + result.accepted()
            + " filtered=" + result.filtered()
        );
        result.groups().forEach((group, stats) ->
            System.out.println(
                group.day() + "/" + group.productId()
                + "/" + group.currency()
                + " sum=" + stats.sum()
                + " count=" + stats.count()
            )
        );
        System.out.println(
            "total=" + result.total()
        );
        System.out.println(
            "rerunEqualsBaseline="
            + result.equals(rerun)
        );
        System.out.println("maxConcurrency=3");
        System.out.println(
            "conflictRejected=" + conflictRejected
        );
        System.out.println("immutableReport=" + immutable);
    }
}
~~~

### 11.1. Expected Output

~~~text
raw=11 unique=9 replay=2
accepted=7 filtered=2
2026-11-28/A/USD sum=140.00 count=2
2026-11-28/B/USD sum=95.00 count=3
2026-11-28/C/USD sum=25.00 count=2
total=260.00
rerunEqualsBaseline=true
maxConcurrency=3
conflictRejected=true
immutableReport=true
~~~

### 11.2. Execution Flow Explained

1. `Flux.fromIterable(source)` creates a publisher from an immutable List, not a broker.
2. `collect(Snapshot::new, Snapshot::accept)` allocates **fresh state per subscription**, counting all raw messages and enforcing strict dedup by `eventId`.
3. Outer `flatMap` turns `Mono<Snapshot>` into `Mono<Report>` via a `Flux` and `collect`; no manual inner subscribe.
4. `filter(Payment::accepted)` keeps only PAID/LIVE among unique events.
5. `flatMapSequential(..., 3)` starts up to three concurrent simulated async tasks while emitting in encounter order.
6. `collect(Aggregate::new, Aggregate::accept)` computes sum/count as downstream receives serialized `onNext` signals.
7. `map(...finish...)` returns an immutable `Report` carrying per-group metrics and raw/unique/replay/filtered counts.
8. `block(timeout)` lives only in CLI `main`; reactive servers return `Mono<Report>` to the framework.

### 11.3. Why Doesn't the Example Use distinct(eventId)?

~~~java
// Short, yet skips conflict checking for same eventId:
Flux<Payment> maybeWrong = Flux.fromIterable(source)
    .distinct(Payment::eventId);
~~~

`distinct` keeps the first item and silently drops later items with the same key **without validating canonical payload**. For payments, seeing E03 with 50 vs. 51 is a conflict that must be caught. Additionally, `distinct` by `eventId` retains unbounded state proportional to key count on infinite streams; never use it blindly on unbounded event streams.

### 11.4. The Code Does Not Claim Exactly-Once at External Sinks

Every re-subscription to `analyze` on the same List returns 260.00, yet if downstream runs `UPDATE report_total = report_total + 260` on every subscription, the total multiplies. Publishing reports requires output keys/revisions and idempotent replace/transactions, **never appending a snapshot as a new payment**.

### 11.5. Memory Risks and Latency Semantics

`collect(Snapshot::new, ...)` holds all unique events before running async steps, and `collect(Aggregate...)` finishes only when the finite stream ends. On unbounded streaming inputs, `analyze` never completes and the unique Map grows without bound. Production systems use keyed dedup state bounded by replay horizons, window/partition boundaries, streaming sinks, and checkpoints instead of holding full history on heap.

## 12. RxJava 3: Equivalent Design and Key Choices

If a project already uses RxJava, there is no need to rewrite everything to Reactor for the same async problem. What matters is picking the **right demand-aware stream type** and combining operators with consistent contracts.

### 12.1. Flowable with Async Work Returning Single

The self-contained example below uses only RxJava 3 and JDK. It simulates an async lookup via a timer, preserving order with `concatMapSingle` and avoiding blocking APIs:

~~~java
import java.util.concurrent.TimeUnit;
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Single;
import io.reactivex.rxjava3.subscribers.TestSubscriber;

public class RxJavaFlowableDemo {
    public static void main(String[] args) {
        Flowable<Integer> result = Flowable.range(1, 5)
            .concatMapSingle(value ->
                Single.timer(5, TimeUnit.MILLISECONDS)
                    .map(tick -> value * 2)
            );

        TestSubscriber<Integer> test = result.test();
        test.awaitDone(3, TimeUnit.SECONDS)
            .assertNoErrors()
            .assertComplete()
            .assertValues(2, 4, 6, 8, 10);

        System.out.println("rxjavaFlowable=PASS");
    }
}
~~~

`TestSubscriber` is an RxJava test utility to observe emissions, not a persistence sink. Real RxJava projects require `io.reactivex.rxjava3:rxjava`. The example prints `rxjavaFlowable=PASS` when all assertions pass.

### 12.2. When Concurrency Is Needed

- `concatMapSingle` processes sequentially preserving order, ideal when each step depends on the prior outcome.
- `flatMapSingle` executes multiple inner Singles concurrently, emitting in completion order; cap concurrent work with appropriate overloads/policies.
- `Flowable` supports Reactive Streams demand, yet already-launched inner calls still require I/O capacity, buffer, and cancellation bounds.
- `Observable` lacks Reactive Streams backpressure; converting to `Flowable` requires explicit buffer/drop/error policies if sources emit fast.

Never assume `flatMapSingle` preserves input order by default, or that using `Flowable` automatically slows every external API to match demand.

### 12.3. subscribeOn and observeOn

~~~java
Flowable<String> pipeline = Flowable
    .just("A", "B", "C")
    .subscribeOn(Schedulers.io())
    .observeOn(Schedulers.computation())
    .map(String::toLowerCase);
~~~

This snippet requires importing `io.reactivex.rxjava3.schedulers.Schedulers`. `subscribeOn` schedules upstream subscription, while `observeOn` switches execution context for downstream signals. Threading and ordering must be verified across surrounding operators, distinct from Java `CompletableFuture` or `ExecutorService`.

### 12.4. Interoperability Does Not Imply Identical Semantics

Reactor `Flux` and RxJava `Flowable` interoperate via `org.reactivestreams.Publisher` when suitable, though type conversions still require checking error, cancellation, and demand behavior. `Observable` is not a backpressured Publisher; bridging it requires an explicit overflow policy.

Never chain cross-library conversions just to invoke a differently named operator without technical justification. When bridging, pick a clean boundary and test latency, error propagation, cancellation, retries, and data invariants.

### 12.5. Choosing Reactor or RxJava?

| Criterion | Reactor | RxJava 3 |
| --- | --- | --- |
| Existing codebase | Fits if already using Reactor-centric APIs | Fits if already using RxJava APIs |
| 0..N with backpressure | Flux | Flowable |
| 0..1 / exactly 1 | Mono 0..1 | Maybe 0..1, Single exactly 1 |
| Non-backpressured 0..N | No primary dedicated type | Observable |
| Legacy blocking I/O | Mono.fromCallable + boundedElastic | Single.fromCallable + bounded I/O scheduler |
| Debug/testing | Reactor Test / StepVerifier | TestSubscriber / TestObserver |
| Ecosystem presence | Common in Reactor-based frameworks | Common in RxJava-based applications |
| Core choice | Data contract, threading model, operations | Data contract, threading model, operations |

**Neither library natively creates event-time semantics, durable broker offsets, or exactly-once external effects.** Choose based on project ecosystem and workload traits rather than sweeping claims that one is always "faster".

## 13. Batch: Asynchrony Hides I/O Latency, Not Completeness Obligations

In batch jobs, data usually comes from a **bounded source**: a snapshot file, an offset range, or records up to a cutoff. Reactive operators help fire concurrent lookup calls across records without blocking a thread per call.

~~~mermaid
flowchart TD
    A["Immutable input snapshot S42"] --> B["Decode and normalize"]
    B --> C["Dedup business EventKey"]
    C --> D["Async lookup with bounded concurrency"]
    D --> E["Map/Filter/Join/Aggregate"]
    E --> F["Quality gate on full snapshot"]
    F --> G{"All required outputs valid?"}
    G -- "Yes" --> H["Publish versioned report"]
    G -- "No" --> I["Keep previous active result"]
~~~

### 13.1. Boundaries to Control

1. Pin `inputSnapshotId`, schema, `ruleVersion`, `referenceVersion`, and source cutoff.
2. Validate record identity, currency/units, and `eventTime` before grouping.
3. Bound `flatMap` concurrency to downstream capacity rather than input record count.
4. Reconcile fetched, parsed, filtered, unique, accepted, quarantined, and retried counts.
5. Never commit a chunk simply because a lookup `Mono` emitted; sink writes and progress need durable decisions.
6. On invalid records, choose strict failure or side outputs per contract; never use `onErrorContinue` as a catch-all because operator support and semantics vary sharply.
7. Publish a FULL report only after all required chunks and side decisions finish, backed by checksums/manifests.

### 13.2. Completion Time Is Not Source Order

E03 might finish catalog lookup faster than E02. If output needs source offset ordering, use `flatMapSequential` or sort with a complete comparator after collecting. If only independent sums/counts matter, ordering may be unnecessary; however, completion reordering must never corrupt deduplication, source progress, or business version selection.

### 13.3. When a Lookup Fails Mid-Batch

Suppose chunk 30 of 100 hits an HTTP timeout. Never mark the batch COMPLETED just because chunks 31..100 finished. Retry chunk 30, or route to durable quarantine if partial outputs are allowed by policy, recording an explicit **coverage/quality label** and refusing to publish as FULL when the contract requires complete data.

### 13.4. Never Use collectList on Unbounded Streams

`collectList()` fits producing the final result of a **bounded** batch. If a publisher never completes, `Mono<List<T>>` never emits while memory grows per element. For huge batches, use keyed aggregation, windowed batches, bounded chunks, spilling, or state stores.

### 13.5. Retries and Source Snapshots

If an outer retry resubscribes to the source, an underlying file may have changed. Pin snapshot checksums or source ranges; if the snapshot changed, start a new run/revision rather than blindly continuing with a stale cursor.

## 14. Streaming: Windows, Late Data, Cross-Time Dedup, and Publication

A continuous source from a broker or CDC has no natural end. Reactor/RxJava can transform individual signals, yet event-time results require explicit state and window architecture.

### 14.1. Event-Time Windows Are Not bufferTimeout

An operator batching items by **processing time/count** uses system processing clocks; it does not read `eventTime` from payloads:

~~~java
Flux<List<Payment>> chunks = source
    .bufferTimeout(100, Duration.ofSeconds(1));
~~~

If `source` is `Flux<Payment>` where `Payment` is an illustrative app model, the pipeline groups up to 100 items or operator time intervals — **not event-time windows like [09:00,09:05)**.

If an event with `eventTime` 09:03 arrives at `processingTime` 09:07, it needs late-event and watermark policies rather than getting bucketed into the current wall-clock second.

### 14.2. Separating Types of Time

| Time Type | Origin | Used For |
| --- | --- | --- |
| Event time | Timestamp inside event per business contract | Window/join/as-of logic |
| Processing time | Wall clock when system processes event | Timers, latency, timeouts |
| Ingestion time | When transport received event | Diagnostics, rough ordering |
| Source offset/sequence | Position or version assigned by source | Replay/checkpoints, sometimes source ordering |

An older `eventTime` at a newer offset is normal in many workflows. `flatMapSequential` preserves **encounter order**, never turning offset order into event-time order.

### 14.3. Deduplicating Across Micro-Batches

~~~text
Micro-batch 1: E01, E02, E03 -> accepted
Micro-batch 2: E03 replay, E04 -> accepted/pending
~~~

If each micro-batch only uses local `distinct(Event::id)` and sums, E03 appears **once per batch** and double-counts when reports merge. Deduplication state must span batches, use stable source identity, or rely on idempotent sink effects.

### 14.4. Window Results Can Revise

A window might emit provisional sum 100.00 and later update to 120.00 upon accepting a late event. Outputs need:

- Window key: start/end, time zone, group key, and currency.
- Rule/algorithmVersion, input/reference snapshots or cutoffs.
- Revision, changelog/upsert/retraction/replace semantics.
- Allowed lateness, finality/correction policies.
- Idempotent output writes keyed by `(windowKey,revision/operationId)`.

Never append both 100.00 and 120.00 and sum 220.00 as two separate payments. Reactor/RxJava merely wire transformations and async state access; correctness rests on the output contract.

### 14.5. Hot Sources and Slow Consumers

When brokers or hot sources outpace sinks, apply adapter backpressure where supported, durable queues/handoffs, bounded buffering, and overload feedback. If an alerting branch can drop items while a ledger branch cannot, **separate the two contracts** rather than placing `onBackpressureDrop` upstream where it loses payment facts for both.

## 15. Distributed Processing: One Publisher Does Not Create Global Order or Durable State

Across multiple workers, data may be partitioned by topic partition, `tenantId`, `productId`, or `eventId`. Reactive operators run locally per worker, yet ownership still requires coordination.

~~~mermaid
flowchart TD
    SRC["Source partitions P0/P1/P2"] --> W0["Worker 0: Flux + local state"]
    SRC --> W1["Worker 1: Flux + local state"]
    SRC --> W2["Worker 2: Flux + local state"]
    W0 --> ST["Durable keyed state and checkpoints"]
    W1 --> ST
    W2 --> ST
    ST --> SH["Shuffle / join / reduce by business key"]
    SH --> PUB["Validate -> atomic publication"]
~~~

### 15.1. Subscribe Order Does Not Create Global Offsets

Offsets are ordered only within their partition. Worker P0's subscription may emit offset 110 before worker P1 emits offset 108; offsets across different partitions share no global business order.

`flatMapSequential` inside one worker does not establish total ordering across nodes. If a report requires global ordering, use sequencers, comparators over frozen snapshots, or keys/windows with strict semantics.

### 15.2. Fencing Against Stale Workers

When worker A loses its lease while still processing a request, worker B may acquire partition ownership and publish newer outputs. Worker A might send a late write after B. Enforce epochs/fencing tokens and conditional sink writes rather than trusting that A called `dispose()`.

### 15.3. Task Attempts Differ from Logical Contributions

A shard task may retry on timeout. Two attempts both producing partial report 100.00 do not represent 200.00 of business data. Track stable logical `taskKey`, run/revision, and checksums so coordinators accept one valid output per logical task; if shards can overlap on `eventId`, globally deduplicate before summing.

### 15.4. Backpressure at Every Boundary

Web clients, database drivers, network shuffles, file sinks, and broker adapters each manage separate resources. Backpressure can terminate at an adapter; if a downstream service ignores demand, deploy bulkheads/circuit breakers, bounded queues, or durable handoffs.

No single `Flux` magically propagates demand backward across every external API. Verify whether each adapter honors demand, buffers, or drops.

### 15.5. Distributed Streaming State and Event-Time Processing

When distributed windows need two-stream joins and allowed lateness, you need keyed state, watermark coordination, checkpoint/restore, recovery, and output revisions. Reactor/RxJava do not deliver a full distributed streaming engine via `groupBy`; grouping within one `Flux` does not replace durable state, time windows, and hot-key handling in distributed systems.

## 16. Failure and Recovery Boundaries: Never Confuse onComplete with Durable Writes

A poorly designed reactive chain can emit `onComplete` before external obligations are confirmed. Distinguish six stages:

1. **Fetched:** Source delivered the message to the app.
2. **Validated:** Schema, business identity, and fields passed or received a rejection decision.
3. **Transformed:** Result computed in RAM.
4. **Written to sink:** External system confirmed an effect or output revision.
5. **Checkpointed/ACKed:** Source progress and state safely persisted.
6. **Report published:** Consumers can read a complete revision.

A successful `Flux.subscribe` alone **does not represent** all six states.

### 16.1. Failure Point Matrix

| Failure Timing | Remaining State | Appropriate Recovery |
| --- | --- | --- |
| Before subscription | No business work done | Subscribe per run plan |
| Parsing event | Invalid record | Quarantine/fail with reason and source ID |
| After async lookup, before sink | Output only in RAM | Rerun from safe source position |
| Sink committed, ACK/response lost | Unknown outcome | Query/reconcile or idempotent retry |
| After sink, before source checkpoint | Message may redeliver | Stable eventId/operationId prevents double effect |
| After source ACK, state not durable | Risk of losing event | Design atomic/handoff/checkpoint alignment |
| Downstream overloaded | Buffers/queues grow | Bounded concurrency/backpressure/durable handoff |
| Worker loses lease | Old worker still has in-flight work | Fencing at sink and source coordinator |
| Payment API timeout | Server may have committed | Never assume "retry is always safe" |
| Window finalized, late event arrives | Needs correction or late policy | Revision/tombstone/retraction, lineage |
| Report published, cache lags | Consumers may read stale state | Monitor convergence, pin revision per query |

### 16.2. Safe Next Offset per Partition

~~~text
P0:
  offset 100 -> COMMITTED, durable
  offset 101 -> COMMITTED, durable
  offset 102 -> RETRY_DEFERRED, not durable
  offset 103 -> COMMITTED, durable

safeNextOffset(P0) = 102
~~~

Even if `flatMap` finishes offset 103 before offset 102, never advance the cursor past 102 without a durable decision or handoff. Concurrency allows out-of-order completion; maintain a **contiguous frontier** per partition.

If offset 102 has been durably handed off to a retry queue under proper transactions, the source cursor may advance per contract, though 102's business effect still cannot be marked succeeded without proof.

### 16.3. Outer Retries Can Replay the Entire Source

Example:

~~~java
source
    .flatMap(event -> writeSink(event))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
~~~

`source` and `writeSink` are illustrative components. On sink failure, an outer retry resubscribes the whole chain, re-sending events already committed prior to the error. If `writeSink` applies `total = total + event.amount` without checking `eventId`, totals inflate.

Sounder designs for financial data typically use:

- Stable event identity and source sequence.
- Inbox/dedup state or unique constraints at the sink.
- Transactional outbox/conditional updates where applicable.
- Bounded retries reserved for transient errors.
- Dead-letter/quarantine with reasons and manual correction policies for data conflicts.
- Monitoring unknown outcomes and reconciliation.

### 16.4. Beware of onErrorContinue

In Reactor, `onErrorContinue` has operator-dependent support; it is not a general quarantine mechanism and easily causes surprising behavior and data loss if used to mask exceptions.

To keep one bad event from failing the whole pipeline, wrap steps in `Publisher<ResultOrError>` or place `onErrorResume` **directly on the inner publisher**, recording event identity and durably persisting side outputs before ACKing the source.

Conceptual example:

~~~java
Flux<Decision> decisions = events.flatMap(event ->
    process(event)
        .map(value -> Decision.accepted(event.id(), value))
        .onErrorResume(
            DataValidationException.class,
            error -> Mono.just(
                Decision.invalid(event.id(), error.code())
            )
        )
);
~~~

`Decision`, `DataValidationException`, and `process` are application models/logic. **Keeping a `Decision` in RAM is insufficient** to treat source progress as committed.

### 16.5. Never Trigger Business Side Effects in doOnNext

~~~java
// Anti-pattern under replays/retries:
pipeline.doOnNext(event -> paymentGateway.charge(event));
~~~

`doOnNext` suits observation in certain cases, but provides no exactly-once commit; callbacks re-fire on resubscribe/retry. Business side effects require an integration boundary with `operationId`, timeouts, idempotency, and reconciliation.

## 17. Observability, Capacity Planning, and Operating Reactive Pipelines

When a reactive pipeline stalls, low CPU usage does not prove health: requests may be waiting on network I/O, looping in retries, or piling up in RAM queues.

### 17.1. Recommended Metrics

| Metric | Meaning | Usage Notes |
| --- | --- | --- |
| `source_messages_received_total` | Deliveries received | Differs from unique events |
| `unique_events_total` | Deduplicated logical eventIds | Scoped by replay horizon |
| `duplicate_replay_total` | Duplicate messages with matching payload | By source and period |
| `conflicting_event_id_total` | Same ID, differing canonical payload | Alert on data integrity |
| `events_accepted_total` | Events passing business filters | Reconcile against sink effects |
| `events_filtered_total{reason}` | PENDING/TEST/unsupported | Use bounded reason labels |
| `inflight_async_requests` | Currently active requests | Compare against concurrency budget |
| `downstream_request_latency` | Client/API latency | p50/p95/p99, timeouts |
| `subscriber_cancel_total` | Cancellation count | Do not treat blindly as business failure |
| `reactive_terminal_error_total{type}` | Error signals by class | Separate transient vs. data errors |
| `retry_attempts_total` | Retry attempts | Do not count as new events |
| `retry_exhausted_total` | Exhausted retry budgets | Requires follow-up handling |
| `backpressure_buffer_items/bytes` | Buffer occupancy | Detect memory pressure |
| `overflow_drop_total` | Dropped messages if policy permits | Financial alert if non-zero |
| `event_loop_blocking_duration` | Blocking on sensitive threads | Catch legacy I/O on wrong Scheduler |
| `scheduler_queue_depth` | Queued tasks | Compare against Scheduler limits |
| `broker_partition_lag` | Source lag behind latest | Track per partition, not total only |
| `source_safe_next_offset` | Safe partition cursor | Never use last fetched |
| `checkpoint_success/failure` | Durable state status | Distinguish from collect completion |
| `output_revision_active` | Currently served revision | Audit/rollback |
| `consumer_convergence_lag` | Delay until downstream sees new revision | Measure where observable |

Never put `userId`, `eventId`, or `paymentId` into high-cardinality or sensitive metric labels. Keep `correlationId` inside controlled, masked traces/logs.

### 17.2. Trace Context Is Not Business Identity

Reactor provides `Context` to propagate metadata along a subscription without relying on `ThreadLocal` as in blocking code. A `traceId` links logs, yet:

- `traceId` can change across retries or external boundaries.
- `traceId` is neither a logical payment `eventId` nor an idempotency key.
- Propagation across libraries/bridges requires instrumentation.
- Never store secrets/PII unnecessarily in context or logs.

Simple example:

~~~java
Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "missing"))
).contextWrite(context ->
    context.put("traceId", "trace-demo-42"));
~~~

This lives inside a single subscription; it does not mean brokers or databases persist trace metadata automatically.

### 17.3. Alert by Root Cause Instead of Just "onError Spiked"

A pipeline can fail due to:

- Upstream source unavailable.
- Downstream overload causing timeouts.
- Data conflicts on the same `eventId`.
- Memory pressure from oversized buffers.
- Retry storms following an outage.
- Lease/fencing conflicts during rebalances.
- Late events breaching SLAs and requiring correction.

Each case requires a distinct runbook. Retrying a data conflict helps nothing; dropping payments to free buffers violates zero-loss contracts.

### 17.4. When Must Concurrency Be Lowered?

Signals include surging p95 latency, rising retry rates, queue/scheduler backlogs, exhausted connection pools, GC spikes, or sink rate limiting. Lower `flatMap` concurrency, apply bulkheads/circuit breakers, and ensure sources slow down or spill into durable queues.

### 17.5. Fair Benchmarking

Compare synchronous code, `CompletableFuture`, and Reactor/RxJava using the exact same fixture, concurrency budget, simulated I/O latency distribution, and output correctness checks. Record:

1. Sustained throughput.
2. p50/p95/p99 end-to-end latency.
3. CPU, heap/GC, and thread counts.
4. Buffer occupancy and dropped messages.
5. Recovery time when downstream fails.
6. Consistency across retries, cancellations, and resubscriptions.

**Never pick the "fastest" implementation if it skips error decisions or undercounts payments**.

## 18. Testing Reactive Flows: Values, Timing, Ordering, and Errors

A pipeline returning 260.00 USD on a clean run can still fail when sources resubscribe, inner tasks finish out of order, producers overwhelm buffers, or clients cancel mid-flight. Verify both **business data** and **Reactive Streams signals**.

### 18.1. Reactor StepVerifier

`reactor-test` provides `StepVerifier` to assert signals. For `ReactorAsyncProcessingDemo` in section 11, a same-package test can be written as:

~~~java
import reactor.test.StepVerifier;

StepVerifier
    .create(
        ReactorAsyncProcessingDemo.analyze(
            ReactorAsyncProcessingDemo.fixture()
        )
    )
    .assertNext(ReactorAsyncProcessingDemo::verify)
    .verifyComplete();
~~~

The test suite must declare a compatible `reactor-test` dependency. `verifyComplete()` confirms the flow emitted a valid `Report` and completed cleanly without errors. Logging with `subscribe(System.out::println)` cannot replace explicit assertions with pass/fail verdicts.

### 18.2. Testing Timers with Virtual Time

Never sleep tests for minutes to test timeouts/retries/backoffs:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofHours(1))
    )
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .verifyComplete();
~~~

Creating the Publisher inside the Supplier ensures operators attach to the virtual Scheduler. Virtual time verifies **timer semantics**; it does not simulate network failures, database commits, leases, or durability.

### 18.3. Sample Dataset Invariants

With 11 input messages:

\[
N_{\mathrm{raw}}=11,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=2,\quad 11=9+2.
\]

\[
N_{\mathrm{accepted}}=7,\quad N_{\mathrm{filtered}}=2,\quad
9=7+2.
\]

\[
N_A+N_B+N_C=2+3+2=7,
\]

\[
T_A+T_B+T_C=140.00+95.00+25.00
=260.00\ \mathrm{USD}.
\]

Never check only the grand total: if group A adds +10 erroneously and B loses -10, the grand total stays 260. Assert **group keys, counts, sums, currencies, and every logical event ID**.

### 18.4. Test Matrix

| Test Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| Empty source | `Flux.empty()` | Zero Report per contract |
| Single event | E01 | One unique, accepted=1 |
| Two payments, same product | E01/E02 | Both contributions summed |
| Exact replay | E03 delivered twice | One unique, one replay |
| Conflicting eventId | E03 50.00/51.00 | Rejected, never first-wins |
| Same ID, different status | E03 PAID/PENDING | Conflict/version policy |
| PENDING | E04 | Filtered by status, does not poison |
| TEST channel | E07 | Filtered, excluded from LIVE report |
| Amount 10.005 | Scale 2 UNNECESSARY | Invalid, never silently rounded |
| Canonical eventId case variance | e03/E03 | Deduplicated per contract |
| Cold source, two subscriptions | Same Publisher | Upstream may execute twice |
| Hot source, late subscriber | E01 already emitted | Explicit replay policy |
| Unbounded cache | Very long source | Memory pressure detected |
| flatMap | Three async tasks, varying delays | Completion order may flip |
| flatMapSequential | Three async tasks | Output matches source order |
| concatMap | Three async tasks | Inner subscriptions run sequentially |
| Concurrency limit=3 | Many events | Caps active inner tasks |
| Reactor publishOn | Switch execution context | Never blocks event loop |
| RxJava observeOn | Switch downstream Scheduler | Signal order obeys contract |
| Flowable demand | Subscriber `request(1)` | Respects demand cap |
| Observable fast producer | No backpressure | Explicit overflow/queue policy |
| Buffer overflow | Slow sink | Never silently drops payments |
| cancel | In-flight I/O active | Cleanup and idempotency hold |
| Timeout after sink commit | Response lost | Never charges/applies effect twice |
| Outer chain retry | Resubscribes source | Idempotent sink |
| Retry data conflict | Same ID, different payload | Does not retry futilely |
| Broad onErrorResume | Swallows errors | Test catches data loss |
| onErrorContinue | Invalid event | Not treated as default quarantine |
| Micro-batch replay | E03 repeated in later batch | Cross-batch deduplication |
| bufferTimeout | Processing time based | Never labeled an event-time window |
| Late event | Old eventTime at newer offset | Correction/side output |
| Two partitions | P0/P1 offsets in separate scopes | Never invents fake global cursor |
| Offset 102 not durable | P0/103 finished | Safe frontier stays 102 |
| Stale worker | Expired lease still writes | Fenced at sink |
| Retry same logical task | Two attempts, one partial | One logical effect |
| Second report publish | Same scope/revision | Never appends another 260 USD |
| Publisher error | Unhandled exception | Terminal `onError` |
| Publisher completion | End of finite source | Terminal `onComplete` |

### 18.5. Randomized and Fault-Injection Tests

Generate multiple snapshots with fixed seeds, deliberately injecting replays, data conflicts, varying latencies, cancellations, retries/timeouts, and changing concurrency `1→2→3→8`. Compare against baseline reports by **business identity**, never thread completion order.

Inject faults at boundaries:

1. After fetch, before validation.
2. After validation, before async request.
3. After async response, before sink.
4. After sink commit, before source ACK.
5. Retrying an inner `Mono` vs. retrying the whole chain.
6. Consumer rebalance during in-flight events.
7. Buffer full while upstream has not slowed.
8. Event-time window finalized while late event arrives.
9. One shard pending while later shards finish.
10. Output revision committed while notification/cache has not converged yet.

**PASS** requires accurate data for identical input snapshot/ruleVersion, zero duplicate business effects, safe progress, and adherence to overload policies. Tests verifying `onNext` values alone do not prove end-to-end recovery.

## 19. Practice Exercises: From Basic Flux to Recoverable Pipelines

### Exercise 1 — Reactive Source and Lazy Execution

Create `Flux.just(1,2,3,4,5)` and use `filter`/`map` to select even numbers and double them. Add logging inside `Flux.defer` to observe subscription timing.

**Pass criteria:** Output `[4,8]`; understand that cold publisher work starts on subscribe rather than variable declaration.

### Exercise 2 — Mono, Flux, and RxJava Types

Design APIs returning a single product lookup, a stream of order lines, and a no-result command. Compare `Mono`/`Flux` against `Single`/`Maybe`/`Flowable`/`Completable`.

**Pass criteria:** Distinguish 0..1, exactly 1, 0..N, complete-only, and when backpressure is needed.

### Exercise 3 — Preserving Order in Async Maps

Create E01/E02/E03 with latencies 80/10/30 ms. Compare outputs from `flatMap`, `flatMapSequential`, and `concatMap`.

**Pass criteria:** Identify which operator can reorder completions, which emits in encounter order, and latency/buffering trade-offs.

### Exercise 4 — Adapter for Blocking I/O

A legacy lookup calls `Thread.sleep(100)`. Wrap it with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`, bound concurrency, and compare against calling directly on an event loop.

**Pass criteria:** Never blocks event-loop threads and never spawns thousands of unbounded concurrent requests.

### Exercise 5 — Run the Java 17 Reactor Fixture

Run `ReactorAsyncProcessingDemo` over the 11 messages. Verify `raw=11, unique=9, replay=2, accepted=7, filtered=2`.

**Pass criteria:** Group totals `A=140, B=95, C=25`, `grandTotal=260.00 USD`, and the report is immutable after completion.

### Exercise 6 — Detecting ID Conflicts

Add E03 with `amount=51.00`. Compare `distinct(Payment::eventId)` against strict deduplication comparing canonical payloads.

**Pass criteria:** Explain why `distinct` can mask data corruption, whereas a strict pipeline must throw or follow a correction policy.

### Exercise 7 — Cold, Hot, and Shared Sources

Subscribe twice to a `Flux.defer` with a counter log, then switch to a shared/hot source and examine late subscribers.

**Pass criteria:** Track how many times upstream executes and never treat an in-memory hot cache as a durable event log.

### Exercise 8 — Throttling Demand

Use `BaseSubscriber` requesting items one by one from `Flux.range(1,10)`, then simulate a downstream slower than upstream.

**Pass criteria:** Choose bounded buffer/backpressure/durable queue appropriately; never drop payments just to avoid filling RAM.

### Exercise 9 — RxJava 3 Flowable

Run `RxJavaFlowableDemo`, swap `concatMapSingle` for a concurrent operator where appropriate, and inspect output and behavior.

**Pass criteria:** Understand `Flowable` supports demand while `Observable` does not; never assume async completion order matches source order.

### Exercise 10 — Timeouts and Retries

An HTTP lookup returns 503 twice before succeeding. Use budgeted retries and virtual time to test backoff.

**Pass criteria:** Never retry data conflicts, never retry infinitely, and recognize timeouts can hide unknown commit outcomes.

### Exercise 11 — Retrying After Sink Commit

The sink persists E01 successfully while the response drops, triggering source retry. Design idempotent upserts by `eventId`/`operationId` and reconciliation.

**Pass criteria:** E01 produces exactly one business effect despite two source deliveries.

### Exercise 12 — Per-Event Failures

An event lacks `productId`. Define a `Decision` type (`ACCEPTED`/`INVALID`/`RETRY_DEFERRED`); persist side outputs durably before ACKing the source.

**Pass criteria:** Never use global `onErrorContinue` to hide errors; know when strict batches must fail entirely.

### Exercise 13 — Event Time vs. Processing Time

A micro-batch receives `eventTime=09:03` at `processingTime=09:07`. Contrast `bufferTimeout` with an event-time window `[09:00,09:05)` and propose a late-event policy.

**Pass criteria:** Distinguish time axes, watermarks/allowed lateness, and output revisions/corrections.

### Exercise 14 — Two Partitions and Progress

P0 has unpersisted offset 102 while offset 103 completed; P1 reached 110. Design per-partition cursors and handle `flatMap` reordering.

**Pass criteria:** `SafeNextOffset(P0)=102` until a durable decision/handoff exists; never take max completed offset across a topic.

### Exercise 15 — Stale Worker Recovery

Worker A (`epoch 7`) loses its lease, B (`epoch 8`) takes the task, and A sends a late sink write. Design source coordinator, fencing, and stable logical task identity.

**Pass criteria:** Reject A's effects after revocation and never double-count partial reports on task retry.

### Exercise 16 — Tool Comparison

Evaluate three cases: (a) small CSV in RAM; (b) 10,000 I/O-bound HTTP lookups; (c) broker streaming needing windows/late events/checkpoints. Compare Java Collections/Stream, `CompletableFuture`, Reactor/RxJava, and a distributed processing engine.

**Pass criteria:** Choose based on state, I/O, backpressure, durable progress, and operations; never mistake Reactor/RxJava for a full stream engine.

### Exercise 17 — Benchmarking with a Quality Gate

Run a large fixture at concurrency 1, 2, 4, 8; measure throughput, p95/p99 latency, memory, queue depth, retries, and accurate group totals.

**Pass criteria:** Never declare a variant "fast" if it drops events, double-counts, or hides conflicts.

## 20. Checklist for Applying Reactor or RxJava to DATA_PROCESSING

- [ ] Identify the real requirement: async I/O, reactive composition, batch, or distributed streaming state.
- [ ] Avoid converting simple Collections/Stream API logic into reactive pipelines needlessly.
- [ ] Distinguish asynchronous, non-blocking, concurrency, and CPU parallelism.
- [ ] Reactor `Flux` is 0..N; `Mono` is 0..1.
- [ ] RxJava `Flowable` supports backpressure; `Observable` lacks Reactive Streams demand.
- [ ] Pick `Single`, `Maybe`, and `Completable` by cardinality and terminal semantics.
- [ ] Understand `Publisher`, `Subscriber`, `Subscription`, `request(n)`, and `cancel()`.
- [ ] Never equate demand/backpressure with source ACKs or durable checkpoints.
- [ ] Distinguish cold/hot publishers, fresh subscriptions, `share`, `cache`, and `replay`.
- [ ] Never resubscribe to a side-effecting stream without idempotency.
- [ ] Never substitute an in-RAM cache for durable storage.
- [ ] Use `map` for synchronous transforms and `flatMap` for async inner Publishers.
- [ ] When source order matters, use `concatMap` or bounded `flatMapSequential`.
- [ ] Never infer event time or offset order from completion order.
- [ ] Cap concurrency according to API connection pools, rate limits, and sink capacity.
- [ ] Budget prefetch, buffer bytes, queue depth, and payload size.
- [ ] Never call blocking I/O on event-loop threads; use appropriate Schedulers/drivers.
- [ ] Never call `block()` in reactive server handlers; use it only at intentional boundaries.
- [ ] Choose overflow policies by data criticality; never drop mandatory payment facts.
- [ ] When buffers fill, enforce backpressure/cooperative intake or durable handoffs.
- [ ] Retry/backoff requires budgets, timeouts, and transient-error classification.
- [ ] Never retry identity conflicts without an explicit correction/version policy.
- [ ] Timeouts do not prove external servers failed to commit.
- [ ] Use `operationId`/idempotency keys and reconciliation when sink ACKs drop.
- [ ] Recognize outer chain retries can resubscribe the source and replay processed events.
- [ ] Never use broad `onErrorResume` to swallow business failures.
- [ ] Never treat `onErrorContinue` as general data-error quarantine.
- [ ] Never execute charges/payments/commit ACKs inside `doOnNext` or `doFinally`.
- [ ] Emit traces/metrics safely without unintended side effects.
- [ ] Never use `productId` in place of `eventId` to deduplicate payments.
- [ ] Same `eventId` with differing canonical payload must conflict or follow versioned correction.
- [ ] Never use `distinct(eventId)` when contracts require payload conflict detection.
- [ ] Reconcile raw, unique, replay, accepted, filtered, and invalid counts separately.
- [ ] Use `BigDecimal`/minor units for money; never sum across currencies.
- [ ] Verify per-group count/sum, output keysets, and `grandTotal`.
- [ ] Never use unbounded `collectList()/collectMap()` on infinite streams.
- [ ] Match keyed/windowed state and retention to the replay horizon.
- [ ] Distinguish processing-time buffers from event-time windows.
- [ ] Late events need allowed lateness, watermarks, and correction/side-output policies.
- [ ] Deduplication state must span micro-batches if sources can replay.
- [ ] Across partitions, track per-partition cursors; never take max completed offset.
- [ ] Never ACK past offsets lacking durable decisions or safe handoffs.
- [ ] Keep checkpoints/state restoration aligned with source progress.
- [ ] Enforce stable logical `taskKey` and fencing/epochs against stale workers.
- [ ] Use output revisions/idempotent replacement for recomputed reports.
- [ ] Never publish a FULL report while required shards remain missing or unvalidated.
- [ ] Monitor in-flight requests, latency, buffers, retries, terminal errors, and lag.
- [ ] Never put `eventId`, tokens, or PII into high-cardinality metric labels.
- [ ] Test cancellation, resubscription, completion reordering, retries, and unknown outcomes.
- [ ] Use `StepVerifier`/virtual time or RxJava `TestSubscriber` to assert signals/timing.
- [ ] Inject faults at fetch, async I/O, sink commit, ACK, checkpoint, and publish boundaries.
- [ ] Benchmark with quality gates and concurrency budgets, not raw elapsed time alone.
- [ ] Recognize when a distributed processing engine is needed instead of Reactor/RxJava alone.

**Core takeaway:** Reactor and RxJava help Java process **asynchronous data streams** through operator composition, scheduling, error/cancellation handling, and publisher-specific demand/backpressure. They excel at wiring normalization, filtering, enrichment joins, and aggregation when multiple I/O steps cannot wait sequentially. Yet reliable DATA_PROCESSING pipelines still depend on **event identity, deduplication, load bounds, event-time semantics, checkpoints, idempotent sinks, fencing, and reconciliation**. Always separate "reactive operator succeeded" from "business effect safely persisted and published across retries, replays, and outages".
