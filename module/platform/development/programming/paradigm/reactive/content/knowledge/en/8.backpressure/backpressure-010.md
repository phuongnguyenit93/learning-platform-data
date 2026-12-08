# Unbounded Demand and the Risk of Unexpected Memory Growth

Backpressure allows a Subscriber to tell a Publisher how many elements it is ready to receive. When a Subscriber requests `Long.MAX_VALUE`, demand is considered **unbounded**: a contract-compliant Publisher can emit continuously without waiting for the Subscriber to grant more demand. This consumption style is convenient, yet it can remove a layer of load control if the pipeline contains buffers or asynchronous boundaries. When the source emits faster than processing speed, pending elements can accumulate and cause unexpected memory growth.

This topic belongs to the **Backpressure** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it then covers hands-on Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. To keep memory under control, you must distinguish unbounded demand from unbounded buffers, identify where data is queued, and choose policies matching business semantics.

## What does `request(Long.MAX_VALUE)` mean?

In Reactive Streams, `Subscription.request(n)` asks the Publisher to emit up to `n` additional elements. `Long.MAX_VALUE` is conventionally used as the sentinel for unbounded demand. The Publisher must still obey signal ordering, never emit `null`, and terminate properly with `onComplete` or `onError`; only the demand cap is lifted to a level practically impossible to exhaust.

```text
Subscriber                         Publisher
    |                                  |
    |------ request(Long.MAX_VALUE) -->|
    |<------------- onNext(A) ---------|
    |<------------- onNext(B) ---------|
    |<------------- onNext(C) ---------|
    |                 ...              |
```

How many elements are emitted depends on what the Subscriber has permitted and what the source supplies. It does not mean the Publisher must materialize every element immediately, nor does it mean the Subscriber has allocated memory to hold all data. It is solely demand information in the contract.

Reactor provides convenience callback-based `subscribe(...)` overloads, such as `subscribe(value -> handle(value))`. These overloads request unboundedly from upstream. Consequently, a pipeline using simple callbacks may no longer exert backpressure from the final Subscriber back to the source. When you need to control the number of requested elements, you can implement `BaseSubscriber` or use testing APIs to issue explicit demand.

## Unbounded demand does not automatically fill memory

This point is crucial: `request(Long.MAX_VALUE)` by itself does not create a queue and does not allocate memory for every future element. If the source emits synchronously and the Subscriber finishes processing each `onNext` before the Publisher emits the next element, data can pass through one by one with minimal extra memory.

The risk of memory growth arises when **production and consumption are decoupled**. For instance, the source emits on one thread while downstream processes on another; an operator stores data waiting for demand; or an adapter receives callbacks from a push-only system and enqueues elements. If production remains faster than consumption, the queue holding unprocessed elements grows steadily.

```text
Fast emitting source             Slow processing consumer
     |                                  |
     |---- event 1 ----> [ queue  ] ----|---- process 1
     |---- event 2 ----> [event 2 ]     |---- process 2
     |---- event 3 ----> [event 3 ]     |
     |---- event 4 ----> [event 4 ]     |
     |---- event 5 ----> [event 5 ]     |
                queue keeps growing if mismatch persists
```

An asynchronous boundary typically requires some buffering to coordinate threads. Finite buffering can absorb short fluctuations; an unbounded queue can keep growing if the input rate stays higher than the processing rate. Unbounded demand at the final Subscriber permits the Publisher to emit as fast as downstream allows, making it essential to inspect intermediate boundaries and buffering policies.

## Estimating accumulation rate

Let:

- \(\lambda\) be the rate at which elements enter the queue, in elements/second.
- \(\mu\) be the consumer processing rate, in the same units.
- \(Q_0\) be the number of pending elements when observation begins.

If the input rate remains steadily higher than the processing rate, backlog grows approximately as:

\[
Q(t) \approx Q_0 + (\lambda - \mu)t \quad \text{when } \lambda > \mu
\]

The memory required to hold them is not just payload size. Each element may also carry object headers, references, queue nodes or structures, plus objects referenced by the payload. A rough estimate is:

\[
M(t) \approx Q(t) \times S_{\text{retained}}
\]

Where \(S_{\text{retained}}\) is the average retained memory per element, including object overhead and referenced data.

For example, if a source pushes 80,000 events/second and the consumer processes 50,000 events/second, the backlog grows by roughly 30,000 events per second. If each event retains an average of about 1.2 KB on the heap, retained memory can grow by roughly 36 MB per second, excluding variance and additional overhead. This is an estimation to spot trends; actual figures must come from a heap profiler and application metrics.

If the input rate is less than or equal to the processing rate in the long run, the backlog does not grow linearly by the formula above. However, short bursts can still create memory spikes, so evaluate average rates, peak rates, and post-burst recovery times.

## Places in a pipeline that can hold elements

When investigating memory, do not look only at `subscribe()`. Trace the entire pipeline to find where data is retained:

| Location | Why it can retain data | What to check |
|---|---|---|
| `onBackpressureBuffer()` | Buffers elements when upstream keeps emitting while downstream lacks matching demand; default variant sets no size limit | Unbounded or bounded buffer? What happens when full? |
| `publishOn(...)` | Switches processing to another scheduler and uses a queue to decouple upstream and downstream | Prefetch, worker thread count, and drain rate |
| `flatMap(...)` | Runs multiple inner Publishers concurrently; each inner may have pending elements | `concurrency`, `prefetch`, and inner Publisher completion time |
| `buffer(...)` | Collects multiple elements into a collection before emitting | Batch size, emission period, and currently open batches |
| Callback/event bus adapter | Push source can keep invoking callbacks while consumer is busy | Bounded queue, overflow policy, and source throttling capability |
| Cache/replay | Retains data to replay for late-arriving Subscribers | Limit on element count or retention duration |

Not every operator has an unbounded queue. For instance, `publishOn` and `flatMap` have finite default prefetch/concurrency, yet multiple boundaries together can still hold substantial data. Risk depends on how limits interact with element size, subscription count, and how long the consumer slows down.

## Risk example: unbounded buffer before an asynchronous boundary

`onBackpressureBuffer()` is a choice requiring careful consideration. It requests upstream to emit without being blocked by downstream demand and stores elements in a buffer when downstream cannot receive more yet. If the source emits continuously, the consumer is slow, and the buffer is unbounded, the backlog can grow until the heap runs out of space.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.interval(Duration.ofMillis(1))
    .onBackpressureBuffer()
    .publishOn(Schedulers.single())
    .doOnNext(tick -> slowBusinessOperation(tick))
    .subscribe();
```

The source emits a tick every millisecond. `onBackpressureBuffer()` holds ticks when downstream cannot consume fast enough; `publishOn` moves the processing step to another scheduler. If `slowBusinessOperation` takes longer than the average emission interval, the backlog can grow continuously. The callback `subscribe()` at the end requests unboundedly, so it imposes no useful demand bound on the pipeline.

This example depicts a risky design, not a pattern suited to every source. In real applications, clarify whether every tick must be kept. If each tick represents only the latest state, keeping only the newest value may suffice. If every event is critical, bound the buffer and define how to react when that bound is exceeded.

## Controlling demand at the Subscriber

When a consumer must finish processing each element before receiving the next, you can use `BaseSubscriber` to request step by step:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        processSynchronously(value);
        request(1);
    }
});
```

The Subscriber starts with a demand of one. Only after finishing the current element does it request one more. This creates a sequential consumption cadence and avoids requesting a large batch ahead of time. In a real application, if `processSynchronously` merely submits work to an unbounded executor and returns immediately, requesting one by one can still let the executor's queue grow. Demand must reflect capacity to complete work, not merely capacity to offload work elsewhere.

If processing in batches, request an appropriate finite amount and request more only once most of the batch is done. Avoid calling `request(n)` too early while elements are still sitting in downstream queues.

## Limiting upstream request size with `limitRate`

Reactor offers `limitRate(highTide)` to split large downstream demand into smaller requests sent upstream. For example:

```java
Flux<Integer> values = remoteSource()
    .limitRate(128)
    .publishOn(Schedulers.parallel())
    .map(this::transform);
```

`limitRate(128)` regulates upstream requests into batches rather than passing unbounded demand directly to the source. It helps when upstream complies with Reactive Streams and can throttle on request. `limitRate` is not a time-based rate limiter, does not guarantee every queue in the application is capped at 128, and cannot force an external push-only source to stop emitting if its adapter does not support demand.

`limitRate` also does not replace limiting `flatMap` concurrency, buffer capacity, or pending tasks in an executor. Combine bounds at the right boundaries: upstream demand, concurrent task count, prefetch, and buffers.

## Choosing a policy when the consumer cannot keep up

Not every application needs to retain every element. The right policy depends on data semantics:

| Policy | Behavior | Suitable when |
|---|---|---|
| Bounded buffer | Holds pending elements up to a limit; when exceeded, can signal an error or apply a chosen overflow strategy | Every event within the limit matters and the application can handle a full buffer |
| Drop | Discards elements arriving while downstream is unready | Data consists of observational samples that can be lost without breaking business logic |
| Latest | Retains the newest value, replacing older pending values | Only the newest state matters, such as current position or latest sensor reading |
| Error | Terminates with an error when unable to accept on demand | Data loss is unacceptable and the system must fail so callers handle it |
| Source throttling | Slows down or pauses emission at the source | The source supports pull, demand, or rate-control mechanisms |

In Reactor, policies can be expressed on backpressure operators:

```java
Flux.interval(Duration.ofMillis(1))
    .onBackpressureBuffer(10_000)
    .publishOn(Schedulers.single(), 128)
    .subscribe(this::process);
```

The bounded buffer variant sets a threshold on pending elements. When the buffer is full, this overload signals overflow instead of retaining data infinitely. The application must handle that error by logging, retrying carefully, slowing the source, or switching to a business-approved lossy policy. Setting a bound without defining full-buffer behavior merely turns a heap-exhaustion risk into an opaque operational failure.

If data may be dropped, `onBackpressureDrop(...)` or `onBackpressureLatest()` may be better suited. Record metrics for dropped or replaced elements; otherwise the system may appear healthy while silently losing information.

## Handling push-only sources

Some external sources have no request/pause API. Examples include UDP-emitting devices, legacy library callbacks, or event buses pushing events at their own pace. An adapter cannot stop the source merely by lowering demand if the underlying API offers no control. It needs a boundary policy:

1. Bounded buffer signaling an error when full if all events within bounds must be preserved.
2. Drop or latest if business rules allow discarding stale data.
3. Writing to a durable off-heap/external queue if events must be retained over long periods while processing slowly.
4. Protocol-level flow control if the source supports pause or throttling signals.

Do not use an in-heap queue as durable storage. If the application needs to retain all events for minutes or hours while a consumer lags, offload the backlog to a broker or storage with explicit bounds and retention policies.

## Measuring to detect backlogs before exhausting the heap

Monitor emission rate and processing rate separately. A single throughput metric can hide a mismatch if it counts only completed elements. Useful signals include:

- Elements received from the source and elements completed per second.
- Queue depth or pending element counts at adapters and asynchronous boundaries.
- Latency from event creation to processing completion.
- Counts of overflows, drops, latest replacements, or retries.
- Heap used, allocation rate, garbage collection duration and frequency.
- Active subscriptions, running tasks, and queued tasks.

If input rate remains higher than processing rate, backlog grows. If heap usage rises alongside queue depth and event lag, that indicates a need to adjust load or buffer policies. If heap grows while queue depth stays flat, look for other retained references such as caches, unbounded replays, or application-level accumulating collections.

When logging, record timestamps, event sequence numbers, and subscription IDs to trace latency without printing full payloads. For high-load systems, aggregated metrics and sampling are usually more useful than logging every element.

## Testing behavior when the buffer is full

Tests should verify that the overflow policy actually triggers when the consumer is slow, not merely that the pipeline processes data under normal conditions. Use `TestPublisher` to control emission and `StepVerifier` to control demand:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

class BackpressureBufferTest {
    @Test
    void boundedBufferFailsWhenCapacityIsExceeded() {
        TestPublisher<Integer> source = TestPublisher.create();

        Flux<Integer> buffered = source.flux()
            .onBackpressureBuffer(2);

        StepVerifier.create(buffered, 0)
            .then(() -> source.next(1, 2, 3))
            .expectError()
            .verify();
    }
}
```

This example illustrates the test objective: downstream starts with zero demand, `onBackpressureBuffer` still requests the source to emit and holds at most two elements; the third element overflows the buffer and the pipeline terminates with an error. The test asserts only the error signal and does not assume pending elements are still emitted after overflow. When applying this in a project, check the Reactor Test version in use and pick the right `TestPublisher` mode to accurately simulate push sources and demand. Do not rely on thread timing or `Thread.sleep` to manufacture slowness nondeterministically.

For drop/latest policies, tests should assert which elements are dropped or retained. For source throttling, assert how many requests were sent upstream and the maximum elements emitted before the next request.

## Common misconceptions

**Assuming unbounded demand means unbounded buffer.** Demand is how many elements the Subscriber permits to be emitted; a buffer is where pending elements are stored. They are related yet distinct concepts.

**Assuming `request(Long.MAX_VALUE)` always causes OOM.** If a pipeline processes sequentially without accumulating elements, unbounded demand can run with stable memory. Memory growth risk appears when queues or accumulating state are present and the producer fills them faster than the consumer drains them.

**Assuming `subscribe()` callbacks create bounded backpressure.** Reactor convenience overloads typically request unboundedly. If finite demand is required, use a controlled Subscriber or design operators that bound upstream.

**Assuming `limitRate` is a rate limiter.** `limitRate` regulates request batches by element count; it sets no events-per-second cap and does not replace business-layer rate limiters.

**Enlarging buffers to fix a permanently slow consumer.** Larger buffers only extend the time before filling if input rate stays above processing rate. Address the rate mismatch or pick an overflow policy.

**Dropping data without measuring it.** Drop/latest can protect memory yet alter business data. Meter dropped counts and confirm business approval.

## Self-check

1. What does `request(Long.MAX_VALUE)` change in the demand contract? Does it automatically allocate memory for all future elements?
2. Why can a pipeline processing each `onNext` synchronously maintain stable memory despite unbounded Subscriber demand?
3. If a source emits 90,000 events/second and a consumer processes 60,000 events/second, roughly how many elements does the backlog grow by after 10 seconds if rates stay constant?
4. What risk can a pipeline face if it uses `onBackpressureBuffer()` before `publishOn` when downstream processes slowly for a long time?
5. What does `limitRate(100)` control and what does it not control?
6. When should you choose a bounded buffer, drop, or latest for a push-only source?
7. Which metrics help distinguish a growing backlog from application-layer caches or collections retaining memory?

Once you distinguish demand from buffering, pinpoint where data waits, and measure the gap between emission and processing rates, you can select bounds, overflow policies, and throttling so reactive pipelines do not accumulate unexpected memory.
