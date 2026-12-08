# Collecting Infinite Sources or Creating Unbounded Buffers

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` represent asynchronous data under the `Publisher–Subscriber` contract. A `Flux` may be finite and complete, or it may emit continuously without a natural `onComplete` signal. When an application collects all elements of an infinite source, retains unbounded history, or places an unbounded queue between producer and consumer, memory grows over time.

This is a common design flaw in reactive pipelines: the code does not block threads, yet it can accumulate unbounded elements on the heap, in direct memory, or inside library queues. Reactive does not mean memory is automatically bounded. For system stability, you must explicitly specify what data must be kept, how much at most, what happens when full, and what condition terminates collection.

## 1. Infinite Sources Do Not Complete on Their Own

A finite Publisher typically emits some elements and then sends `onComplete`. An infinite source can keep emitting until cancelled or errored:

```java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));
```

`Flux.interval` emits incrementing numbers periodically. Without a limiting operator or stop condition, the source keeps running and does not terminate normally.

Sources that can run indefinitely include:

- Timers, heartbeats, and periodic polling.
- Server-Sent Events, WebSockets, or event streams.
- Message broker consumers reading continuously.
- Watchers monitoring files or system changes.
- Callbacks from devices, sensors, or push APIs.
- Metric, log, or telemetry streams.

Infinite sources are completely normal. The bug occurs when a pipeline treats them as if they will complete soon, or stores every element without a bound.

## 2. Collecting an Entire Infinite Source Never Emits a Result

Operators like `collectList()` must wait for the source to complete before returning the final list. With a source that never completes, the list is never emitted; elements simply accumulate in memory:

```java
Mono<List<Long>> allTicks = Flux.interval(Duration.ofMillis(100))
    .collectList();
```

`collectList()` does not emit partial lists over time. It holds elements until `onComplete`. Because `interval` does not complete naturally, `Mono<List<Long>>` never emits a result and the list keeps growing until cancelled or the process runs out of memory.

Operators requiring special caution with infinite sources:

| Operator | Behavior | Risk with Infinite Sources |
|---|---|---|
| `collectList()` | Collects all elements into a `List` on completion | List grows forever and never emits the final result |
| `collectMap()` / `collectMultimap()` | Collects elements into a map | Map grows with keys/values and waits for source completion |
| Unbounded `buffer()` (no size/time limit) | Buffers elements until an emit condition occurs | Buffer may never emit if waiting for completion |
| `sort()` | Collects elements and sorts them | Cannot emit a global sort when the source never completes |
| `reduce()` with an unboundedly growing accumulator | Accumulates into a large structure | Accumulator can grow forever even though only one final result would emit |

`reduce` is not always dangerous. For example, summing numbers into a fixed-size `long` does not retain full history, even though on an infinite source it still never emits a final result. Memory risk depends on accumulator growth, not merely the operator's name.

## 3. Bound Time or Element Count Before Aggregating

If the business requirement only needs a finite slice of data, place a termination condition before the collecting operator:

```java
Mono<List<Long>> firstTenTicks = Flux.interval(Duration.ofMillis(100))
    .take(10)
    .collectList();
```

`take(10)` accepts at most ten elements, then completes downstream and cancels upstream. `collectList()` can now emit a finite list.

You can also bound by time:

```java
Mono<List<Event>> eventsInWindow = eventSource()
    .take(Duration.ofSeconds(5))
    .collectList();
```

The source stops after the chosen duration, and the list contains only elements that arrived during that interval. Note that `take(Duration)` creates a single finite time window; it is not appropriate if the requirement is continuous indefinite monitoring.

If you need periodic results, use `bufferTimeout` or a windowing mechanism instead of waiting for the whole source to complete:

```java
Flux<List<Event>> batches = eventSource()
    .bufferTimeout(100, Duration.ofSeconds(1));
```

Each batch emits when 100 elements arrive or when one second elapses, per the operator's semantics. Maximum batch size is bounded, and the consumer can process each batch while the source keeps running.

## 4. Distinguishing Bounded vs. Unbounded Buffers

A buffer forms a boundary between producer and consumer. If the consumer is slow, unprocessed elements can wait inside a queue.

```text
Fast Producer
     |
     v
  [ Buffer ] -----> Slow Consumer
     |
     +-- bounded capacity: has a full point and overflow policy
     +-- unbounded: backlog can grow over time
```

An unbounded buffer can absorb short bursts, but it does not solve a sustained producer-faster-than-consumer imbalance. When the rate mismatch persists, the queue grows endlessly.

Reactor provides buffer operators with different semantics:

```java
// Unbounded: unsuitable if producer can outpace consumer long-term.
Flux<Event> unsafe = source.onBackpressureBuffer();

// Bounded number of pending elements; emits overflow error when exceeded.
Flux<Event> bounded = source.onBackpressureBuffer(512);
```

Parameterless `onBackpressureBuffer()` can hold unconsumed elements with no size cap. The overload accepting `maxSize` bounds element count; when exceeded, it emits an overflow error by default. That surfaces overload rather than silently retaining more data.

A bounded buffer still needs a policy for when it fills up. Failing with an error, dropping new elements, dropping old elements, or keeping only the latest value are distinct business decisions.

## 5. Choosing an Overflow Policy by Data Meaning

No single backpressure strategy fits every stream:

| Strategy | Behavior | Appropriate When |
|---|---|---|
| Bounded buffer with error | Retains elements until full; emits error on overflow | Data loss is unacceptable and the app must detect overload |
| `onBackpressureDrop()` | Drops incoming elements when downstream has no demand | Sampled data can be lost, such as secondary telemetry |
| `onBackpressureLatest()` | Keeps only the latest value, replacing older pending values | Current state matters more than intermediate history |
| `onBackpressureBuffer(maxSize)` | Retains up to configured count, then signals overflow | Need to absorb short bursts and can handle overload errors |
| Rate limit / admission control | Reduces or rejects new incoming work per policy | Need to protect dependencies and cap load over time |

Example dropping old ticks when downstream is slow:

```java
Flux<Long> ticks = Flux.interval(Duration.ofMillis(10))
    .onBackpressureDrop();
```

Example caring only about the latest state:

```java
Flux<DeviceState> latestStates = deviceStateSource()
    .onBackpressureLatest();
```

Never use `DROP` or `LATEST` for payment commands, audit events, or data requiring every element to be processed. Losing a single element can corrupt business state.

## 6. Backpressure Is Not Rate Limiting

Reactive Streams demand represents the number of elements a Subscriber allows upstream to emit. It does not place a limit on elements per second.

`limitRate` splits demand into smaller request batches:

```java
Flux<Record> records = source
    .limitRate(64)
    .map(this::process);
```

This operator tunes how elements are requested from upstream. It does not guarantee at most 64 records/second, is not a quota, and cannot automatically slow down an uncontrollable push source.

If you need time-based throttling, use a rate limiter or an appropriate time operator. For instance, `delayElements` can space out emissions, though it increases processing time and may build a backlog at the source if the source does not honor demand. For quota-constrained APIs, use a token bucket or application/gateway-level rate limiting.

## 7. Uncontrollable Push Sources Still Need a Policy

Some sources emit callbacks independently of Subscriber demand. For example, sensors or event listeners may keep invoking callbacks while downstream is busy.

When bridging a push source into Reactor, choose an explicit handling policy:

- Buffer at most a fixed number of elements and then signal overflow.
- Drop new elements when the consumer is not ready.
- Retain only the latest element.
- Persist data into a broker or durable store for later consumption.
- Pause the source if the device or library API supports it.

You cannot create genuine backpressure merely by wrapping a callback inside a `Flux`. If the source lacks a pause/resume API or demand control, the application can only manage already-received data via buffer/drop/error/persist.

## 8. Other Places That Can Hold Data Unboundedly

`onBackpressureBuffer()` is not the only operator capable of holding unbounded data. Inspect the entire pipeline:

### Cache and Replay

```java
Flux<Event> cachedHistory = eventSource().cache();
```

`cache()` can retain signal history so late subscribers can replay data. With a long-lived or infinite source, retained history can grow endlessly. If only a recent slice of elements is needed, use a history-bounded overload such as `cache(1000)` and check the semantics of your Reactor version.

`replay()` can also retain history for replay. Choose element-count or duration limits if the business does not need full history. `share()` is not equivalent to replaying full history; it shares an active subscription among connected subscribers.

### High-Cardinality Grouping

`groupBy` creates a `GroupedFlux` per key. If the source has unbounded keys or the consumer does not subscribe to and drain groups promptly, groups and pending data can accumulate. Control key cardinality, bound group-consumption concurrency, and ensure groups are drained.

### Nested Windows and Buffers

`window` produces inner Publishers representing data windows. If downstream does not subscribe to or consume windows promptly, data can still queue in intermediate structures. `buffer` holds elements in collections; bound each buffer by size or time.

### Queues in Schedulers and Dependencies

`publishOn`, `flatMap`, connection pools, HTTP clients, broker consumers, and executors can all queue pending work or data. A pipeline with backpressure can still maintain multiple buffers across various boundaries.

## 9. Do Not Collect Full History When You Only Need Current State

Some applications retain every event to compute the latest state:

```java
Mono<DeviceState> state = deviceEvents
    .collectList()
    .map(this::rebuildState);
```

For long-lived event streams, this retains full history and waits for source completion. If you only need the current state, use a fixed-size accumulator or persist state into a store:

```java
Flux<DeviceState> states = deviceEvents
    .scanWith(
        DeviceState::initial,
        DeviceState::apply
    );
```

`scanWith` emits the state after each event. If `DeviceState` holds only bounded current-state fields, memory does not grow with total event history. If the accumulator holds an unboundedly growing `List` or `Map`, `scanWith` can still grow memory; inspect the accumulator's internal data structures.

If history is needed for audit or replay, persist it to a dedicated store with retention and storage policies. Never use the heap of a long-lived subscription as an event store.

## 10. Budgeting Memory for Buffers

Bounding a buffer by element count may not tightly bound memory if element sizes vary widely.

A simple estimate:

\[
M \approx N \times (S + O)
\]

Where:

- \(M\) is the estimated buffer memory.
- \(N\) is the maximum number of pending elements.
- \(S\) is the average payload size.
- \(O\) is the average overhead for objects/queue references.

For example, a 1,000-element buffer with an average 64 KiB payload holds about 62.5 MiB of payload alone, before counting objects, queue nodes, metadata, direct buffers, and codec copies. With multiple concurrent subscriptions, total memory multiplies.

This is only a budgeting estimate. Payloads may have heavily skewed size distributions; measure p95/p99 sizes and sum all buffers that can exist across all boundaries.

For variable-sized data, bound both element count and total bytes. You may need a weighted semaphore, byte budget, or application-level admission control instead of relying solely on element-count `maxSize`.

## 11. Cancellation Must Release Queues and Element Resources

When downstream no longer needs data, cancellation should propagate upstream to stop the source if possible. However, elements already sitting in a queue may require cleanup, especially if they hold `DataBuffer`, `ByteBuf`, file handles, or reference-counted resources.

For operators that support discard hooks, register cleanup:

```java
Flux<Message> messages = pooledFrames
    .filter(ByteBuf::isReadable)
    .doOnDiscard(ByteBuf.class, ByteBuf::release)
    .map(this::decodeAndCopy);
```

`doOnDiscard` must be placed downstream of operators that may discard elements and works only with operators that support discard. Normally consumed elements must be released along their regular processing path. Never release the same buffer twice.

For subscription-scoped resources such as cursors or connections, use `using` or `usingWhen` to clean up on complete, error, and cancel. Do not rely solely on `doOnComplete`, since cancellation does not emit `onComplete`.

## 12. Handle Overflow Instead of Letting Memory Grow Unchecked

A bounded queue must define what happens when full. Common options include:

- **Fail fast:** Emit an overflow error so upstream or the caller knows the system cannot accept more.
- **Drop newest:** Discard newly arriving elements.
- **Drop oldest:** Evict older pending elements to make room for new data.
- **Keep latest:** Retain only the latest state.
- **Persist:** Write data to a broker/log/database for later processing.
- **Pause producer:** Pause the source if the protocol or API supports it.

For critical data, fail fast or persist usually preserves semantics better than silent dropping. For non-critical telemetry or current state, drop/latest may be reasonable.

If using `onBackpressureBuffer(maxSize)`, overflow defaults to an error. You can handle that error at the appropriate boundary:

```java
Flux<Event> bounded = source
    .onBackpressureBuffer(512)
    .onErrorResume(Exceptions::isOverflow, error -> {
        metrics.increment("event-buffer-overflow");
        return Flux.error(new ServiceOverloadedException(error));
    });
```

In production code, match the exact overflow exception type for your Reactor version or check the cause according to the configured API. Do not catch all errors and replace them with an empty stream, as that can silently drop data and hide incidents.

## 13. Retry Is Not the Fix for a Full Queue

When a queue overflows, immediately retrying the entire pipeline can spawn additional subscriptions and add load to an already overloaded source. If the source re-emits from the beginning, retries can also duplicate elements or repeat side effects.

Retry only when the error is likely transient, with bounded attempts, backoff/jitter, and idempotent operations. For overflow caused by a persistently slow consumer, shed input load, scale processing capacity within dependency limits, or reject new work.

Do not attach unbounded retries to an unbounded `onBackpressureBuffer()` or a full queue. Retrying does not speed up consumption and can accelerate backlog growth.

## 14. Testing Infinite Sources and Buffer Bounds

Tests should verify that sources are bounded, queues behave properly on overflow, and cancellation stops data retention.

### Verifying an Infinite Source Bounded with take

```java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

Virtual time lets you test timers without waiting three real seconds. `take(3)` ensures the pipeline completes after three elements.

### Testing Bounded Buffer Overflow

```java
TestPublisher<Integer> source = TestPublisher.create();

StepVerifier.create(source.flux().onBackpressureBuffer(2), 0)
    .then(() -> source.next(1, 2, 3))
    .expectError()
    .verify();
```

The subscriber starts with zero demand. The buffer retains at most two elements; the third element exceeds the bound and the pipeline emits an overflow error. This test verifies element count bounds, not exact allocated bytes.

### Testing Cancellation

```java
AtomicInteger cancelled = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .doOnCancel(cancelled::incrementAndGet)
    )
    .thenAwait(Duration.ofMillis(100))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertEquals(1, cancelled.get());
```

The test confirms cancellation propagates to the `interval` source. For queues holding resources, add cleanup/discard assertions to confirm pending elements were released.

## 15. Monitoring Signs of Unbounded Buffering

Key metrics to watch:

1. Heap used, old-generation occupancy, and garbage collection rate.
2. Direct memory and pooled buffer usage.
3. Queue depth, pending element count, and overflow counts.
4. Elements dropped or replaced per policy.
5. Incoming element rate versus processing rate.
6. Consumer lag and age of the oldest pending element.
7. Long-lived subscription count, cache/replay size, and open group count.
8. Active request count, pending acquires, and cancellations.

If heap grows linearly over time while concurrent requests remain steady, look for history-retaining structures or unbounded queues. If heap is steady while direct memory grows, inspect `DataBuffer`/`ByteBuf` handling and release lifecycles. If a queue rises and drains after a burst, the buffer is likely doing its job; if the queue never drains, the consumer cannot keep up or has stopped draining data.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `collectList()` on an infinite source | Retains all elements and never emits final list | Use `take`, windows, `bufferTimeout`, or bounded accumulators |
| Unbounded `onBackpressureBuffer()` | Queue grows with producer/consumer mismatch | Set `maxSize` and an overflow policy |
| `cache()`/`replay()` retaining full history | Memory grows with emitted elements | Bound history or use a durable store |
| `groupBy` with unbounded keys | Creates too many groups and pending data | Bound key cardinality, concurrency, and drain groups |
| `buffer()` waiting for source completion | Buffer may never emit on infinite sources | Bound by size or duration |
| Treating `limitRate` as a rate limit | Does not cap elements per second | Use a time-based rate limiter |
| Bounding only element count, ignoring payload size | Even a small queue can consume huge memory | Calculate byte budget and limit payload size |
| Retrying on queue overflow | Adds load and may duplicate processing | Shed load, persist, fail fast, or tune capacity |
| Failing to clean up discarded elements | Leaks pooled buffers or resources | Use discard hooks and ownership-based cleanup |

## 17. Checklist Before Deploying Long-Lived Streams

Before putting a long-lived `Flux` into production, answer:

1. Does the source complete, or should it be treated as infinite?
2. Does any operator collect all data or wait for `onComplete`?
3. Can `cache`, `replay`, `groupBy`, or `window` retain unbounded history or queues?
4. Does every buffer have an explicit `maxSize`, duration, or byte budget?
5. When full, does the system fail, drop, keep latest, persist, or pause the producer?
6. Does the producer actually support demand/pause, or is it a push source?
7. Are `flatMap` concurrency and prefetch appropriately bounded?
8. Does cancellation stop the source and clean up pending elements?
9. Do retries have bounded attempts, backoff, and idempotency?
10. Do metrics track queue depth, lag, drops, overflows, and memory?
11. Do tests cover infinite sources, overflow, cancellation, and cleanup?

Infinite sources are a valid model for event streams, timers, and message consumers; what is dangerous is collecting full history or allowing backlogs to grow without bounds. Use `take` when a finite scope is needed, size- or time-bounded windows/buffers for batching, bounded accumulators when only current state is needed, and bounded queues with explicit overflow policies when consumers can fall behind. Combining byte budgets, cancellation, cleanup, and metrics keeps memory usage predictable even when sources run continuously.
