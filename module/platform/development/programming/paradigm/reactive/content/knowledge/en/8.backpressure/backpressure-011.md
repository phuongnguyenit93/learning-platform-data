# Testing Backpressure with a Controlled Slow Consumer

In **REACTIVE_PROGRAMMING**, a `Publisher` emits data asynchronously to a `Subscriber` under the Reactive Streams contract. When a consumer processes slower than the emitting source, the pipeline must control the number of requested elements, running tasks, and pending data volume. Backpressure lets the consumer signal demand via `request(n)`, yet to verify whether a pipeline truly obeys demand, you need to test with an intentionally slow and observable consumer.

A thorough test must answer: how many elements does the consumer request, how does upstream receive those requests, how much concurrent work runs, are elements accumulated or lost, and how does the pipeline terminate when the consumer keeps requesting or cancels its subscription. This lesson uses Reactor and `StepVerifier` to create slow load deterministically without depending on machine speed or real wall-clock waits.

## 1. Why is a controlled slow consumer needed?

If a producer emits 1,000 elements per second while each consumer processes only 100 elements per second, the backlog tends to grow by about 900 elements per second unless throttling or data dropping exists. A test running only with a fast consumer may fail to expose this bug.

You need to slow the consumer down in a repeatable way. Two distinct aspects must be tested separately:

- **Demand:** whether the Subscriber requests one element or a batch; the Publisher must not emit more than the remaining requested amount.
- **Processing time:** each element takes a deterministic duration to process; the pipeline must avoid spawning too many pending or simultaneously running tasks.

The two aspects are related yet distinct. `request(1)` controls the element count allowed by the protocol. A processing task taking 100 ms reflects time-based processing capacity. Backpressure is not a per-second rate limiter; a consumer can request many elements at once even though each element takes time to process.

## 2. Do not use `Thread.sleep` to simulate a slow consumer

An obvious temptation is placing `Thread.sleep` inside `map` or an `onNext` callback. Doing so blocks the thread executing the pipeline. In a Reactor application, that thread may be an event-loop or shared scheduler thread; blocking it skews results and can affect other tasks.

```java
// Should not be used to simulate slow processing in a reactive pipeline.
Flux<Integer> blocked = Flux.range(1, 10)
    .map(value -> {
        try {
            Thread.sleep(100);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
        return value;
    });
```

To simulate a time-consuming asynchronous task, use a delayed Publisher such as `Mono.delay`. That way, the thread does not sleep while waiting; the pipeline simply tracks the task's completion signal. Combine `concatMap` with a small `prefetch` to control concurrent tasks and pre-fetched element counts.

## 3. Observing demand and emitted data

Reactor provides `doOnRequest` to observe the number of elements requested passing a point in the pipeline. `doOnNext` observes elements emitted at the operator's position.

```java
Flux<Integer> source = Flux.range(1, 5)
    .doOnRequest(n -> log.info("Upstream received request: {}", n))
    .doOnNext(value -> log.info("Upstream emitted: {}", value));
```

Where `doOnRequest` is placed matters. Place it near the source to observe demand received by the source; place it downstream of a throttling operator to observe demand at that boundary. Operators such as `limitRate`, `publishOn`, `flatMap`, or `concatMap` can alter how demand is split, prefetched, or propagated upstream. Consequently, numbers recorded at two different positions can differ without indicating a protocol violation.

In a test environment, you can record requests into a list or counter instead of relying on logs:

```java
List<Long> requests = new ArrayList<>();

Flux<Integer> source = Flux.range(1, 3)
    .doOnRequest(requests::add);
```

After running the test, you can assert that the source received the expected requests. Observe both demand and `onNext`; measuring only final element counts does not tell you how the consumer throttled the source.

## 4. Testing element-by-element demand with StepVerifier

`StepVerifier` allows starting a subscription with initial demand of 0 and then requesting data step by step. This directly verifies the backpressure contract without introducing time delays.

```java
List<Long> requests = new ArrayList<>();

Flux<Integer> source = Flux.range(1, 3)
    .doOnRequest(requests::add);

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(1)
    .expectNext(2)
    .thenRequest(1)
    .expectNext(3)
    .verifyComplete();

assertEquals(List.of(1L, 1L, 1L), requests);
```

This test verifies:

1. The Subscriber subscribes without requesting data, so the source must not emit `onNext`.
2. Each time the Subscriber requests one more element, the source emits at most one element per the new demand.
3. After the third element, the finite source emits `onComplete`.
4. Requests observed at `doOnRequest` match the three individual requests.

`StepVerifier.create(source, 0)` sets initial demand to 0. If this parameter is omitted, StepVerifier requests a large amount by default for convenience; the test then no longer demonstrates an element-by-element consumer.

## 5. Simulating slow processing with concatMap

To simulate each element requiring 100 ms of asynchronous processing, transform each element into a `Mono.delay` and then return the element when the task completes:

```java
Flux<Integer> slowConsumer = Flux.range(1, 3)
    .concatMap(value ->
        Mono.delay(Duration.ofMillis(100))
            .thenReturn(value),
        1
    );
```

`concatMap` subscribes to inner Publishers in order and processes only one inner Publisher at a time. The parameter `prefetch = 1` limits how many outer elements are pre-fetched for the operator. This is a useful model for sequential consumers such as writing sequentially to a device or processing a stream of records in order.

The delay here is simulated asynchronous work, not `Thread.sleep`. It does not block a thread for 100 ms. Only when an inner Publisher completes does `concatMap` move on to the next element per its rules.

`prefetch = 1` is a configuration on the `concatMap` operator, not a guarantee that the entire system holds strictly one element. Other layers may have their own buffers or prefetch. When testing real systems, observe buffered boundaries and downstream dependencies as well.

## 6. Testing processing duration with virtual time

Do not force a unit test to wait several wall-clock seconds just to verify delays. `StepVerifier.withVirtualTime` allows advancing virtual time to test scheduler-based operators.

```java
StepVerifier.withVirtualTime(() ->
        Flux.range(1, 3)
            .concatMap(value ->
                Mono.delay(Duration.ofMillis(100))
                    .thenReturn(value),
                1
            )
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(99))
    .thenAwait(Duration.ofMillis(1))
    .expectNext(1)
    .thenAwait(Duration.ofMillis(100))
    .expectNext(2)
    .thenAwait(Duration.ofMillis(100))
    .expectNext(3)
    .verifyComplete();
```

The Supplier passed to `withVirtualTime` constructs the pipeline inside the virtual scheduler environment. The three elements appear sequentially after 100 ms virtual intervals. This test confirms that the sequential consumer does not complete the next element before the current element's processing interval finishes.

Virtual time works with `Mono.delay`, `Flux.interval`, `delayElements`, `timeout`, and operators using supported schedulers. It does not speed up arbitrary blocking calls like synchronous JDBC or `Thread.sleep`; those operations still need to be replaced with asynchronous sources or tested separately.

## 7. Measuring concurrent in-flight work

When testing a slow consumer, beyond emission timing, you often need to know how many tasks run simultaneously. You can use counters inside the test to measure active inner Publishers:

```java
AtomicInteger inFlight = new AtomicInteger();
AtomicInteger maxInFlight = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
        Flux.range(1, 3)
            .concatMap(value ->
                Mono.delay(Duration.ofMillis(100))
                    .doOnSubscribe(subscription -> {
                        int current = inFlight.incrementAndGet();
                        maxInFlight.accumulateAndGet(current, Math::max);
                    })
                    .doFinally(signal -> inFlight.decrementAndGet())
                    .thenReturn(value),
                1
            )
    )
    .thenAwait(Duration.ofMillis(300))
    .expectNext(1, 2, 3)
    .verifyComplete();

assertEquals(1, maxInFlight.get());
assertEquals(0, inFlight.get());
```

In this example, each inner Publisher increments the counter on subscribe and decrements it on termination. Because `concatMap` runs one inner Publisher at a time, the peak `inFlight` value is 1. After the stream completes, no active tasks remain.

In a real test, ensure the pipeline is created inside the `withVirtualTime` supplier so schedulers are swapped for the virtual scheduler in time. If reusing a pre-built pipeline, inspect which scheduler the source captured; the pipeline may have already bound a real scheduler earlier.

## 8. Distinguishing demand, prefetch, concurrency, and rate limit

These concepts are often lumped together as "load limiting," yet they control different aspects:

| Mechanism | What does it control? | Example |
|---|---|---|
| Demand | Number of elements the Subscriber permits the Publisher to emit | `request(1)` |
| Prefetch | Number of elements an operator pre-fetches from upstream | `concatMap(mapper, 1)` |
| Concurrency | Number of inner Publishers/tasks that can be active simultaneously | `flatMap(mapper, 8)` |
| Rate limit | Number of operations permitted per unit of time | 100 requests/second |
| Buffer capacity | Number of elements that can wait at a boundary | Queue max 500 elements |

For example, `flatMap(this::callRemote, 8)` limits at most eight concurrently active inner Publishers on that operator. It does not mean the external service receives only eight requests per second. If each request finishes very fast, requests per second can still be high. Conversely, a rate limiter does not automatically bound elements sitting in other queues.

When testing, be clear about the condition under test. If the goal is proving the source does not emit beyond demand, drive `request(n)` with StepVerifier. If the goal is bounding concurrent tasks, measure `inFlight`. If the goal is a time-based quota, test the rate limiter with a controllable clock or scheduler.

## 9. Testing behavior when the consumer cancels subscription

A slow consumer may stop processing due to a timeout, user cancellation, or application shutdown. In that case, verify that the subscription is cancelled and upstream work is stopped or released per the source's contract.

```java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .doOnCancel(() -> log.info("Upstream cancelled")),
        0
    )
    .expectSubscription()
    .thenRequest(1)
    .thenAwait(Duration.ofMillis(100))
    .expectNext(0L)
    .thenCancel()
    .verify();
```

The example requests one element, receives the first tick, and then cancels the subscription. `doOnCancel` lets you observe the cancellation request passing through the operator's position. For resources such as files, sockets, or cursors, also verify that resource-release callbacks run on cancellation.

Cancellation does not emit `onComplete` to the Subscriber. It is a control signal from downstream to upstream. Thus, cancellation tests must use `thenCancel()` or an equivalent cancellation mechanism, not wait for `verifyComplete()`.

## 10. Common testing mistakes

| Mistake | Why is it misleading? | Better practice |
|---|---|---|
| Using an unbounded-demand consumer | Default tests may request nearly all data immediately | Use `StepVerifier.create(source, 0)` and `thenRequest(n)` |
| Using `Thread.sleep` | Blocks threads and makes tests depend on machine load | Use `Mono.delay` and `withVirtualTime` |
| Checking only output elements | Reveals nothing about how demand propagated to the source | Attach `doOnRequest` at boundaries you need to observe |
| Confusing `prefetch` with concurrency | An operator can hold waiting elements while other tasks run | Measure pending elements and `inFlight` separately |
| Confusing demand with rate limit | `request(n)` carries no time unit | Test rate limiters separately against a clock |
| Ignoring cancellation | Tasks or resources may persist after downstream stops | Verify `doOnCancel`, `doFinally`, and resource cleanup |
| Using a non-backpressure source and expecting it to slow down | The source can keep emitting independently of demand | Test the adapter and buffer/drop/error policy at the boundary |

## 11. Checklist for a slow-consumer test

Before considering a test sufficient, verify:

1. Does the test source comply with Reactive Streams or is it a hot unthrottlable source?
2. What is the initial demand, and when does the test request more data?
3. Where is `doOnRequest` placed to observe the exact boundary under test?
4. Is slow work simulated with an asynchronous Publisher rather than blocking operations?
5. Are prefetch and concurrency set according to the test's objective?
6. Does the test measure running tasks and emitted element counts?
7. On completion, error, or cancellation, are subscriptions and resources released?
8. Is time controlled with virtual time whenever possible, avoiding unnecessary real-time waits?

A controlled slow consumer reliably reproduces rate mismatches and verifies pipeline behavior. Combining element-by-element demand, sequential async processing, request observation, concurrency measurement, and cancellation testing clarifies where backpressure holds, where buffers or prefetch remain, and whether the system retains resources after downstream stops.
