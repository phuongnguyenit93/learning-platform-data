# Bounded Buffers and Policies When the Buffer Is Full

In the `REACTIVE_PROGRAMMING` module, we learn how to structure asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. When upstream emits data faster than downstream can process it, a buffer can absorb the mismatch for a period of time. However, if the buffer is unbounded, waiting data can keep growing until memory is exhausted.

**Bounded buffering** establishes a maximum capacity for pending elements. When the buffer is full, the system must enforce an explicit policy: signal an error, drop incoming elements, drop the oldest elements, keep only the latest value, or throttle the source if it supports backpressure. This choice determines whether the application prioritizes data completeness, data freshness, or continued operation.

## 1. Why must buffers be bounded?

Suppose a source receives 5,000 events per second while downstream processes only 2,000 events per second. Each second, roughly 3,000 events remain unprocessed. If this mismatch persists, the queue grows continuously.

```mermaid
flowchart LR
    A[Upstream: 5,000 events/s] --> B[Buffer]
    B --> C[Downstream: 2,000 events/s]
    B --> D[Pending elements increase]
```

An unbounded buffer only delays when the failure occurs. It does not make downstream process faster, nor does it slow down upstream. As the queue grows, memory usage increases, per-event latency climbs, and the system can run out of memory.

A bounded buffer limits how much data resides in memory. When the limit is reached, the application must take a defined action. This is a business behavior decision, not merely a technical parameter.

## 2. Queue and consumption rate model

Let:

- \(\lambda\): element arrival rate from upstream, in elements/second.
- \(\mu\): downstream processing rate, in elements/second.
- \(B\): maximum number of elements the buffer can hold.

If \(\lambda \leq \mu\) over the long run, downstream can keep up with the source. If \(\lambda > \mu\), the queue tends to grow at a rate of approximately \(\lambda - \mu\), assuming no throttling or dropping occurs.

If the system needs to withstand an overload period lasting \(T\) seconds, the estimated minimum capacity to absorb the mismatch is:

\[
B \geq (\lambda - \mu) \times T
\]

For example, the source emits 5,000 elements/second, downstream processes 2,000 elements/second, and we want to absorb the mismatch for 4 seconds:

\[
B \geq (5000 - 2000) \times 4 = 12000
\]

This number is an estimate for a steady overload interval. In real systems, arrival rates vary over time, element sizes differ, and the buffer also incurs management overhead. Leave a safety margin and measure under realistic load.

Capacity counted in elements is also insufficient to predict memory usage. If each element holds an average of 2 KB of data, 12,000 elements can retain around 24 MB of payload, excluding object headers, references, queue structures, and objects referenced by those elements. Therefore, when elements are large or heterogeneous, monitor both element counts and actual memory usage.

## 3. Policies when the buffer is full

No overflow policy works well for every type of data. Choose based on event semantics and the consequences of losing data.

| Policy | Behavior when full | Suitable when |
|---|---|---|
| `ERROR` | Terminates the stream with an overflow error | Data loss is unacceptable; overload must be detected explicitly |
| `DROP_LATEST` | Discards the newly arriving element, keeping older pending elements | Prioritizes processing data that entered the queue earlier |
| `DROP_OLDEST` | Discards the oldest element currently in the buffer to accept the new element | Recent data has higher value than stale data |
| Drop on no demand | Discards elements arriving while downstream has not requested any | Data loss is acceptable and processing the remainder must continue |
| Keep latest value | Replaces the pending value with the newest value | Only the most recent state matters, such as current temperature or position |
| Throttle upstream | Reduces or pauses upstream request volume | The source supports backpressure and data must be preserved |

`DROP_LATEST` and `DROP_OLDEST` differ in which element is discarded. With a buffer currently holding `[A, B, C]` and a new element `D` arriving:

- `DROP_LATEST` drops `D`; the buffer remains `[A, B, C]`.
- `DROP_OLDEST` drops `A`; the buffer becomes `[B, C, D]`.

If the application only needs the most recent state, keeping the latest element can be simpler and more efficient than buffering many events only to drop them one by one. However, never use this policy for events representing transactions or actions that must be recorded completely.

## 4. Using bounded buffers in Reactor

Reactor provides `onBackpressureBuffer` to hold elements when downstream lacks sufficient demand. You can set a limit on element count and a policy when that limit is exceeded.

```java
import reactor.core.publisher.BufferOverflowStrategy;
import reactor.core.publisher.Flux;

Flux<Event> events = eventSource
    .onBackpressureBuffer(256);
```

The overload taking `maxSize` sets a bound of 256 elements. When the limit is exceeded, the default behavior signals an overflow error and terminates the subscription. This fits when exceeding the threshold must be detected explicitly.

If newer data is more valuable than older queued data, choose `DROP_OLDEST`:

```java
Flux<Event> recentEvents = eventSource
    .onBackpressureBuffer(
        256,
        BufferOverflowStrategy.DROP_OLDEST
    );
```

If you want to keep older pending elements and discard newly arriving elements when the buffer is full, choose `DROP_LATEST`:

```java
Flux<Event> preserveQueuedEvents = eventSource
    .onBackpressureBuffer(
        256,
        BufferOverflowStrategy.DROP_LATEST
    );
```

These two examples illustrate policy selection. When using drops in a real application, record the number of dropped elements using an overflow callback or corresponding metric so data loss can be detected and quantified.

### `onBackpressureBuffer` does not slow upstream down

An important point when using this operator is that it requests upstream to emit with large demand (typically unbounded), then holds data in its buffer for downstream to consume according to its demand. Therefore, `maxSize` bounds the number of elements held inside the operator's buffer, but does not automatically pause upstream whenever downstream slows down.

If the source emits fast and the buffer fills up, the overflow policy takes effect. This is the difference between **buffering to absorb a mismatch** and **throttling demand so the source emits more slowly**.

## 5. Distinguishing buffer, drop, and latest

Reactor provides operators with different behaviors when downstream lacks demand:

```java
// Holds at most 256 elements; defaults to signaling an error when exceeded.
Flux<Event> buffered = eventSource.onBackpressureBuffer(256);

// Discards elements arriving while downstream has no demand.
Flux<Event> dropped = eventSource.onBackpressureDrop();

// Holds only the newest element waiting for downstream.
Flux<Event> latest = eventSource.onBackpressureLatest();
```

| Operator | Retained data | Consequence |
|---|---|---|
| `onBackpressureBuffer(n)` | Up to `n` pending elements | Preserves ordering within retained elements; overflow defaults to error |
| `onBackpressureDrop()` | Does not accumulate a queue of elements lacking demand | Elements arriving without demand are discarded |
| `onBackpressureLatest()` | One newest pending element | Intermediate values may be replaced |

These drop/latest operators also receive upstream data in a way that does not force the source to wait for demand element by element. They are policies for handling a slow downstream, not mechanisms guaranteeing every element is delivered.

If the goal is to limit the demand sent upstream, consider `limitRate`:

```java
Flux<Event> inBatches = eventSource
    .limitRate(64);
```

`limitRate(64)` splits large downstream requests into smaller request batches sent upstream. It is useful when upstream honors backpressure and you want to regulate how much data is requested. It is not an overflow policy for a full buffer, and it cannot force a non-demand-aware hot source to stop emitting.

## 6. Choosing a policy based on data semantics

Start with the question: if an element must be dropped, which element can be discarded without breaking the system's meaning?

**Transactional or business events.** Examples such as payments, orders, balance updates, or audit logs usually need to be preserved completely and in order. Do not silently use `DROP_LATEST` or `DROP_OLDEST`. You can choose `ERROR` to halt the stream and trigger incident handling, or route data to a durable queue with explicit capacity and ingestion policies.

**Continuous measurement data.** For telemetry or sensor metrics, dropping some samples can be acceptable if the goal is observing trends. `DROP_OLDEST` prioritizes fresher samples, whereas `DROP_LATEST` retains already-queued samples. The choice depends on analytical requirements.

**Current state.** For a device's latest location, latest stock price, or display state, intermediate values are sometimes no longer useful. `onBackpressureLatest()` can fit because downstream only needs the most recent update.

**Throttlable sources.** If upstream is a Publisher compliant with Reactive Streams, prefer propagating demand back to the source or splitting requests. This preserves data without accumulating a large queue, provided the source can respond to backpressure.

## 7. Example testing overflow and DROP_OLDEST

`StepVerifier` can create a subscriber that initially requests zero elements. The buffer operator must then handle upstream data while downstream has no demand.

The following example tests the `DROP_OLDEST` policy:

```java
import reactor.core.publisher.BufferOverflowStrategy;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 5)
    .onBackpressureBuffer(
        2,
        BufferOverflowStrategy.DROP_OLDEST
    );

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(4, 5)
    .verifyComplete();
```

Because the buffer holds only two elements and drops the oldest, after the source emits `1` through `5` while the subscriber has requested nothing, the two remaining elements are `4` and `5`. When the subscriber requests two elements, it receives those exact two values.

You can test the default overflow behavior by requesting zero elements and letting the source emit beyond capacity:

```java
Flux<Integer> overflowing = Flux.range(1, 10)
    .onBackpressureBuffer(2);

StepVerifier.create(overflowing, 0)
    .expectError()
    .verify();
```

The source emits more than two elements while downstream has made no requests. The buffer fills up and the subscription terminates with an error. In application tests, you can also assert the specific error type or overflow metrics if handler logic depends on them.

## 8. Capacity planning and monitoring

Do not pick `maxSize` merely by guessing an arbitrary number. Estimate it from arrival rate, processing rate, and the overload duration to absorb. Then verify with real data:

1. Measure average and peak arrival rates.
2. Measure downstream processing rate under normal conditions and when external dependencies are slow.
3. Determine the overload duration the system must withstand.
4. Estimate element sizes and queue memory overhead.
5. Test with larger-than-expected bursts, paused downstream, and multiple concurrent subscriptions.
6. Set alert thresholds before the buffer hits maximum capacity.

Useful metrics include pending element count, maximum capacity, overflow count, dropped element count, average wait time, and end-to-end latency. If you measure only throughput without measuring queue depth, the system may appear healthy while latency is rapidly degrading.

Bounded buffers must also be evaluated alongside other queues in the pipeline. An application may have queues in drivers, schedulers, operators, and network clients. Bounding one buffer does not mean total queued data across the whole system is bounded. Identify every place where data can accumulate and budget memory across all of them.

## 9. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using an unbounded buffer to avoid overflow errors | Memory can grow until the application runs out of memory | Set a bound and choose a full-buffer policy |
| Assuming a bounded buffer slows upstream down | The source can still emit fast; the buffer will eventually fill up | Use demand/`limitRate` if the source supports backpressure |
| Dropping transactional data without metrics | Business data loss goes unnoticed | Signal an error or use a durable queue; monitor every drop |
| Using `DROP_OLDEST` when full history must be processed | Older unprocessed events are discarded | Choose a preserving policy or durable storage |
| Sizing capacity purely by element count | Large elements can consume much more memory than expected | Measure payload size and object overhead |
| Monitoring only final errors | Fails to notice buffer growth and worsening latency | Track queue depth, drop counts, and latency |

## 10. Selection workflow

When adding a buffer to a pipeline, determine in order:

1. **Does the source obey backpressure?** If yes, consider throttling demand before accumulating data. If the source is hot or cannot pause, an overflow policy is required.
2. **Is data loss permitted?** If not, choose fail-fast or a durable storage mechanism; never drop silently.
3. **If loss is permitted, which elements can be dropped?** Choose `DROP_LATEST`, `DROP_OLDEST`, drop, or latest according to data semantics.
4. **How long must overload be absorbed?** Estimate `maxSize` from rate mismatch and duration, then verify against the memory budget.
5. **How will policy activation be detected?** Measure overflows, drops, queue depth, and latency; test both normal paths and full-buffer paths.

A bounded buffer helps a system control pending data volume and make explicit decisions when downstream cannot keep up. Choosing the right policy requires understanding data value, upstream throttling capability, and the memory budget of the entire pipeline. Once these three factors are defined, backpressure becomes a designable and testable part of a reactive application.
