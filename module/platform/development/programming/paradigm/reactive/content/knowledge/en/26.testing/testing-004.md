# Testing

## Requesting Data Incrementally to Verify Backpressure

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Backpressure lets a Subscriber regulate how much data a Publisher is allowed to emit. To verify that a pipeline respects this mechanism, a test needs to control demand in batches, observe emitted elements, and confirm that the source does not exceed the requested amount at the boundary under test.

In Reactor Test, `StepVerifier` provides a natural way to do this. Instead of requesting all data immediately upon subscription, we initialize the verifier with zero initial demand, then call `thenRequest(n)` to request incrementally. We can verify that elements appear only after demand is issued, request more data in the next step, observe completion, and cancel the subscription when data is no longer needed.

A good demand test also needs to distinguish **downstream demand** from **requests forwarded upstream**. Operators such as `publishOn`, `flatMap`, or `limitRate` may prefetch, split, or adjust requests. Therefore, the number of elements requested by the final Subscriber does not necessarily equal the exact number of elements the root source receives in a single `request` call. We must test the exact boundary and contract the application intends to protect.

### Learning Objectives

After this lesson, you will be able to:

- Explain demand and how `request(n)` governs `onNext` signals.
- Use `StepVerifier.create(publisher, 0)` to start with zero demand.
- Use `thenRequest(n)` to request data in batches.
- Verify that no elements are emitted before the Subscriber requests them.
- Observe upstream requests using `doOnRequest` at a specific boundary.
- Distinguish Subscriber demand from operator prefetching and buffering.
- Test completion, error, and cancellation under partial-demand conditions.
- Use virtual time when testing asynchronous timer-based sources without losing control over demand.
- Avoid assertions that depend on internal details outside the pipeline's contract.

## 1. Demand Is the Contract Between Subscriber and Publisher

In Reactive Streams, a Subscriber controls how many elements it can receive by calling `Subscription.request(n)`. The value `n` must be greater than 0. Demand is the remaining count of elements permitted to be emitted; each `onNext` signal consumes one unit of demand.

For example, the Subscriber requests two elements:

~~~text
request(2)
onNext(A)
onNext(B)
~~~

After two elements, demand is exhausted. The Publisher must wait for the next request before emitting further elements. If the Subscriber requests one more element, the Publisher can emit the next one:

~~~text
request(1)
onNext(C)
~~~

Demand is cumulative. If the Subscriber calls `request(2)` and then `request(3)` before receiving data, total demand can be five elements. Calling `request(Long.MAX_VALUE)` represents unbounded demand in practice; many Subscribers and test tools use this by default to consume the entire stream.

Terminal signals follow their own rules:

- `onComplete` and `onError` do not require demand to be emitted.
- `onNext` must obey demand.
- After `cancel()`, the Subscriber no longer requests subsequent elements.
- A Publisher must not emit `onNext` beyond the demand it has received.

Therefore, backpressure testing needs to focus on the count and timing of `onNext`, while properly verifying terminal and cancellation behavior.

## 2. Why Default StepVerifier Can Hide Backpressure Bugs

A common way to write tests:

~~~java
StepVerifier.create(Flux.range(1, 5))
    .expectNext(1, 2, 3, 4, 5)
    .verifyComplete();
~~~

`StepVerifier.create(publisher)` requests unbounded initial demand by default. The test consumes all elements without simulating a Subscriber that requests data slowly or in batches.

This style is useful for verifying values, ordering, and terminal signals. However, it is not enough to prove the pipeline works properly when downstream requests only a limited number of elements.

To test backpressure, set initial demand to 0:

~~~java
StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
~~~

Test sequence:

1. Subscribe with zero demand.
2. Confirm the subscription is established.
3. Request two elements.
4. Confirm only the first and second elements are received.
5. Request one more element.
6. Confirm the third element is received.
7. Cancel the subscription when the remainder is not needed.

The key point is that `thenRequest(n)` issues a request at that exact position in the scenario. We can inspect the stream step by step instead of letting the verifier request all data from the start.

## 3. Using an initialRequest of 0

The `StepVerifier.create(Publisher, long initialRequest)` overload lets you specify initial demand. The value 0 is especially useful when you want to control every request yourself:

~~~java
Flux<Integer> source = Flux.range(1, 6);

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .thenRequest(1)
    .expectNext(4)
    .thenCancel()
    .verify();
~~~

The test simulates a Subscriber consuming in batches of 1, 2, and 1 element. Elements 5 and 6 are never requested; `thenCancel()` ends the subscription before they are emitted.

If you want to express configuration more explicitly, you can use `StepVerifierOptions`:

~~~java
StepVerifierOptions options =
    StepVerifierOptions.create()
        .initialRequest(0);

StepVerifier.create(source, options)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();
~~~

Both approaches serve the same purpose. Use the simple overload when only adjusting initial demand; use options when the test also needs other settings such as a scenario name or context.

## 4. Verifying No Data Arrives Before a Request

With a synchronous source that respects demand such as `Flux.range`, we can confirm the Subscriber receives no `onNext` while demand is 0:

~~~java
StepVerifier.create(Flux.range(1, 3), 0)
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(50))
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify();
~~~

`expectNoEvent` verifies that no signals arrive during the specified duration. It also treats subscription as a signal; therefore, call `expectSubscription()` before using `expectNoEvent`. If you place `expectNoEvent` right after starting the verifier, the test can fail because `onSubscribe` already occurred.

In the example, after the subscription is confirmed, the verifier waits 50 ms without requesting any element. When `thenRequest(1)` is called, the first element is emitted.

The wait here only checks that the source does not emit data spontaneously without demand. For synchronous sources like `Flux.range`, a short interval suffices; for asynchronous sources, control schedulers and timers so the test does not depend unintentionally on real time.

### Terminal Signals Are Not Blocked by Demand

Do not misunderstand zero demand to mean the Publisher cannot emit any signal at all. An empty source can complete immediately without the Subscriber requesting elements:

~~~java
StepVerifier.create(Flux.<Integer>empty(), 0)
    .expectSubscription()
    .verifyComplete();
~~~

Similarly, an errored source can emit `onError` without demand:

~~~java
StepVerifier.create(
        Flux.<Integer>error(new IllegalStateException("source failed")),
        0
    )
    .expectSubscription()
    .expectError(IllegalStateException.class)
    .verify();
~~~

What needs checking is that the Publisher does not emit `onNext` beyond demand. `onComplete` and `onError` signals do not consume demand.

## 5. Observing Requests at the Source with doOnRequest

In addition to checking output elements, you can observe the requests a Publisher receives using `doOnRequest`. This is useful to verify that requests are forwarded to the source at a specific boundary.

~~~java
AtomicLong requested = new AtomicLong();

Flux<Integer> source =
    Flux.range(1, 5)
        .doOnRequest(n -> requested.addAndGet(n));

StepVerifier.create(source, 0)
    .expectSubscription()
    .then(() -> assertThat(requested.get()).isZero())
    .thenRequest(2)
    .expectNext(1, 2)
    .then(() -> assertThat(requested.get()).isEqualTo(2))
    .thenRequest(1)
    .expectNext(3)
    .then(() -> assertThat(requested.get()).isEqualTo(3))
    .thenCancel()
    .verify(Duration.ofSeconds(5));
~~~

In this simple pipeline, `doOnRequest` is placed directly on the source so it observes the demand forwarded to `Flux.range`. The test confirms:

- Before the first request, the source has received no demand.
- After `thenRequest(2)`, the total demand received by the source is 2.
- After `thenRequest(1)`, the total demand received by the source is 3.
- The subscription is cancelled after verifying three elements.

`AtomicLong` is used because the request callback may be invoked from a different thread in asynchronous pipelines. For a synchronous source running only on the test thread, a local variable might suffice, but an atomic makes the example safer as the pipeline changes.

### Where You Place doOnRequest Matters

`doOnRequest` observes requests at the exact position where it is placed. If there are operators in between, the request count seen at the source may differ from the requests sent by the final Subscriber.

For example:

~~~java
Flux<Integer> pipeline =
    Flux.range(1, 100)
        .doOnRequest(n -> log.info("Source received request: {}", n))
        .limitRate(8)
        .map(this::transform);
~~~

The final Subscriber requests some elements from the pipeline. `limitRate` can reshape how requests are forwarded upstream and request in batches. Therefore, the log at the source reflects requests the source receives from `limitRate`, not necessarily each direct `request(n)` call from the final Subscriber.

This is essential to understanding backpressure properly: demand is mediated through each operator, and each operator may have its own prefetch or buffering policy.

## 6. Demand and Prefetch Are Two Different Concepts

Demand is the number of elements downstream permits to receive. Prefetch is the amount of data an operator can request ahead from upstream to keep work moving or fill an internal buffer.

For example, `publishOn` may prefetch a number of elements into a queue before downstream finishes processing all of them. `flatMap` may subscribe to multiple inner Publishers and request data from each inner. Those behaviors do not violate backpressure as long as the operator still manages demand and buffers according to its contract.

A pipeline may look like:

~~~text
Final Subscriber
    request(2)
       |
       v
publishOn / buffer
    may prefetch upstream
       |
       v
Source
~~~

Because of prefetching, do not write a blanket assertion that "downstream requesting 2 means the root source receives exactly request(2)" for every pipeline. That holds only at simple boundaries without operators that alter demand.

When testing, separate your goals:

- **Output contract:** the Subscriber does not receive more elements than it requested.
- **Source behavior:** the source receives requests in the way intermediate operators are designed to issue them.
- **Buffer bounds:** operators do not retain unbounded data under tested load conditions.
- **Cancellation:** cancellation propagates to the source or inner Publishers according to their capabilities.

Do not depend on a default prefetch number if it is an implementation detail that can vary across Reactor versions. Assert exact upstream requests only when that number is part of a contract the application configures and intends to protect.

## 7. Testing Demand Through a Pipeline with limitRate

`limitRate(highTide)` shapes upstream requests into bounded batches. It is useful to avoid requesting a large amount of data from a source all at once.

Example:

~~~java
Flux<Integer> source =
    Flux.range(1, 20);

Flux<Integer> limited =
    source.limitRate(4);

StepVerifier.create(limited, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(2)
    .expectNext(3, 4)
    .thenCancel()
    .verify();
~~~

This test verifies the observable downstream contract: only two elements are requested and received in each batch. It does not assert that the source receives a request of 2 at each step. `limitRate` may prefetch according to its high-tide and low-tide configuration.

If you need to inspect how `limitRate` throttles upstream, place `doOnRequest` before or after the operator at the exact boundary you want to observe:

~~~java
AtomicLong upstreamDemand = new AtomicLong();

Flux<Integer> limited =
    Flux.range(1, 20)
        .doOnRequest(n -> upstreamDemand.addAndGet(n))
        .limitRate(4);
~~~

When writing assertions for `upstreamDemand`, understand the configuration and semantics of the `limitRate` overload in use. Some replenishment details depend on high tide, low tide, and Reactor version. If the test's goal is merely to prove the final Subscriber receives data strictly according to demand, assertions on the output are usually more stable.

## 8. Testing Demand with flatMap

`flatMap` can process multiple inner Publishers concurrently. It also manages demand and prefetching for the inners. Therefore, tests should verify two separate properties: the number of elements downstream receives and the limit on active inners.

Example:

~~~java
Flux<String> results =
    Flux.range(1, 5)
        .flatMap(
            value -> Mono.just("item-" + value),
            2
        );

StepVerifier.create(results, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext("item-1")
    .thenRequest(1)
    .expectNext("item-2")
    .thenCancel()
    .verify();
~~~

The test verifies that downstream receives only two elements after two requests. The concurrency parameter of 2 limits how many inner Publishers are subscribed to concurrently; it does not mean the final Subscriber requested two elements, nor is it a thread count.

If you want to verify actual concurrency, use a counter incremented when an inner starts and decremented when it ends. Then verify that the maximum value does not exceed the configured limit. That is a different test from a demand test, even though both relate to throttling work.

Do not assert output ordering of `flatMap` if asynchronous inners can complete in a different order. If order preservation is required, choose `flatMapSequential` or `concatMap` and test that ordering contract.

## 9. Testing Cancellation After Consuming Partial Data

A Subscriber may request a few elements and then cancel because it no longer needs data. Tests must verify that cancellation propagates to the source and cleanup is invoked.

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Integer> source =
    Flux.range(1, 10)
        .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
~~~

The `Flux.range` source only needs to emit two elements per demand. When the verifier cancels the subscription, the `doOnCancel` callback runs.

In real pipelines, the source may be a listener, cursor, or HTTP response body. Verify that cancellation leads to appropriate cleanup: the listener is removed, the cursor is closed, the connection is returned to the pool, or the dependent request is cancelled if the adapter supports it.

Cancellation does not guarantee that a side effect already sent to a remote system is rolled back. If a write has already been committed, you need idempotency or reconciliation rather than assuming `cancel()` reverses it.

## 10. Testing Asynchronous Sources with Incremental Demand

Sources with timers or asynchronous emissions can be tested with `StepVerifier.withVirtualTime`. When using virtual time, create the Publisher inside the supplier so the virtual scheduler is installed before the pipeline is assembled.

Example:

~~~java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1))
            .onBackpressureBuffer(10),
        StepVerifierOptions.create().initialRequest(0)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .thenRequest(2)
    .expectNext(0L, 1L)
    .thenAwait(Duration.ofSeconds(1))
    .thenRequest(1)
    .expectNext(2L)
    .thenCancel()
    .verify();
~~~

The test advances virtual time by three seconds while demand remains 0. `Flux.interval` is a paced source and does not wait for demand on its own; without buffering, it can emit an overflow error when a tick arrives while the Subscriber has not requested yet. `onBackpressureBuffer(10)` makes the example's policy explicit: hold at most 10 pending ticks. After three seconds, the test requests two elements and receives 0 and 1; after the next tick, it requests one more element and receives 2. If the buffer exceeds capacity, the pipeline errors according to the operator's overflow policy. This test illustrates incremental demand alongside a bounded buffer, not a default configuration for every event stream.

With asynchronous sources, time and demand are two independent axes:

- `thenAwait` controls advancing test time.
- `thenRequest(n)` controls how many elements the Subscriber allows receiving.
- `expectNext` verifies emitted elements.
- `thenCancel` terminates the subscription.

Do not use `Thread.sleep` in backpressure tests. Virtual time keeps tests fast and avoids machine-speed dependence, though it does not replace integration testing for real transports or drivers.

## 11. Checking Terminal Signals When Demand Is 0

Some tests need to verify that a source completes or errors without emitting elements. Terminal signals do not require demand, so they can be checked with an initial request of 0:

~~~java
StepVerifier.create(Mono.<String>empty(), 0)
    .expectSubscription()
    .verifyComplete();
~~~

With an error:

~~~java
StepVerifier.create(
        Mono.<String>error(new IllegalArgumentException("invalid")),
        0
    )
    .expectSubscription()
    .expectError(IllegalArgumentException.class)
    .verify();
~~~

This is an important check when a pipeline can complete empty or fail before emitting data. If a test waits for `onNext` before finishing, it can hang even though the Publisher already emitted a valid terminal signal.

For a source with both data and a terminal signal, completion can arrive only after elements are emitted per demand, or the source errors. Do not use an initial request of 0 to deduce that a Publisher must wait for a request before emitting an error.

## 12. Testing Demand Violations and Non-Compliant Sources

Reactive Streams–compliant sources do not emit `onNext` exceeding demand. However, a custom adapter or callback library might emit faster than consumption capacity.

When integrating an external source, determine:

- Does the source support pull/demand, or only push callbacks?
- Where does the adapter buffer, and is it bounded?
- When the buffer is full, can the source pause, drop, fail, or must it persist durably?
- Can callbacks arrive after cancellation?
- Can two callbacks arrive concurrently?
- Do resources of dropped elements need cleanup?

For push callback sources, `Flux.create` provides overflow strategies such as `BUFFER`, `DROP`, `LATEST`, and `ERROR`. Choose the strategy based on data semantics:

| Strategy | Behavior When Source Emits Faster Than Demand | Suitable When |
|---|---|---|
| `BUFFER` | Holds elements awaiting demand | Data must be kept, but capacity and memory risk must be controlled |
| `DROP` | Discards new elements when they cannot be forwarded | Some updates can be skipped |
| `LATEST` | Keeps only the latest value, overwriting older waiting values | Latest state matters more than intermediate samples |
| `ERROR` | Emits an error when consumption capacity is exceeded | Wanting to detect a producer violating the contract |

Example of a state source needing only the latest value:

~~~java
Flux<Reading> readings =
    Flux.create(sink -> {
        SensorListener listener = sink::next;
        sink.onDispose(() -> sensor.removeListener(listener));
        sensor.addListener(listener);
    }, FluxSink.OverflowStrategy.LATEST);
~~~

Incremental demand tests can verify that downstream receives data only when requested, yet you also need separate tests for overflow policies. You cannot rely solely on `StepVerifier` to prove an adapter's buffer is bounded if the test does not generate load exceeding consumption rate.

### Testing Non-Compliant Sources with Specialized Tools

Reactor Test has `TestPublisher` to create controllable sources in tests. It supports both compliant and non-compliant Reactive Streams modes, helping simulate sources emitting out of contract or late callbacks. Use non-compliant mode only when the test goal is verifying that an adapter handles an untrusted external source; do not use it as a pattern for building ordinary Publishers.

When testing a non-compliant source, define the adapter's expected output behavior clearly: translate to an error, drop, bound the buffer, release resources, or log late callbacks. Avoid writing a test that merely confirms Reactor throws an exception without verifying the application's policy.

## 13. Timeouts and Avoiding Hanging Tests

A backpressure test can hang if the verifier waits for an element without issuing enough requests, or if the source never completes. Set a timeout for verification:

~~~java
StepVerifier.create(Flux.range(1, 10), 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify(Duration.ofSeconds(5));
~~~

The timeout here is a limit on test execution time, not the Publisher's `timeout` operator. If the verifier does not receive the expected signals, the test fails instead of holding the process indefinitely.

For tests using `withVirtualTime`, use `thenAwait` to advance virtual time instead of setting long real wait times. However, the `verify(Duration)` timeout remains useful as a safety bound for the test runner.

Do not set timeouts so short that high CI load makes tests fail randomly. Choose a limit wide enough for test overhead, while controlling business deadlines with virtual time.

## 14. Common Misconceptions

- **Default StepVerifier tests backpressure:** default demand is usually unbounded; use an initial request of 0 to control batches.
- **request(2) means the Publisher must emit two elements immediately:** the Publisher may not have data yet; a request merely permits emitting up to two elements.
- **Zero demand blocks onComplete and onError too:** terminal signals do not require demand; only `onNext` is constrained by demand.
- **Each thenRequest maps to one exact request at the root source:** intermediate operators may prefetch or adjust requests.
- **Concurrency equals demand:** concurrency limits active inner Publishers; demand limits how many elements downstream is permitted to receive.
- **limitRate limits every buffer in the system:** it throttles upstream requests at one boundary; other queues still need their own bounds.
- **expectNoEvent can come before expectSubscription:** subscription is also a signal; confirm subscription before checking a silent window.
- **thenAwait creates demand automatically:** elapsed time does not mean the Subscriber requested data; use `thenRequest` separately.
- **Cancelling after a few elements rolls back work:** cancellation asks the stream to stop; committed side effects are not automatically undone.
- **One demand test proves a callback adapter has a bounded buffer:** you must generate load exceeding consumption speed and test the overflow policy, buffer capacity, or rejection behavior.
- **Every default prefetch number should be asserted:** internal details can change by operator and version; verify exact numbers only when they are part of application configuration/contracts.

## 15. Practice Exercise

An API returns a `Flux<Reading>` consisting of sensor samples. The client can process only small batches at a time and may cancel the stream after receiving enough data.

Design a test suite:

1. Create a 10-element source using `Flux.range` or a fake source.
2. Initialize `StepVerifier` with an initial request of 0.
3. Verify there is no `onNext` before the first request.
4. Request two elements and verify only the first two samples arrive.
5. Request three more elements and verify the exact next batch.
6. Observe requests at the source with `doOnRequest`; explain why callback placement affects the observed counts.
7. Cancel the subscription after five elements and verify cleanup is invoked.
8. Add a prefetching operator such as `publishOn` or `limitRate`; verify the downstream contract without assuming upstream requests must equal final demand.
9. If the sensor source fires callbacks faster than the Subscriber, which overflow strategy should you choose and why?
10. Write additional tests for a source completing empty and a source emitting an error when demand is 0.

**Hint:** use `StepVerifier.create(source, 0)`, `expectSubscription()`, `thenRequest(n)`, `expectNext(...)`, `thenCancel()`, and `verify(Duration)`. Use `AtomicLong` inside `doOnRequest` to observe requests at a simple boundary. When adding a prefetching operator, verify the actual count of downstream elements received and measure upstream requests as a separate behavior. For callback sources, choose `LATEST` if only the newest state matters; choose a bounded buffer or durable persistence if events must not be lost.

## Conclusion

To verify backpressure, control demand rather than letting `StepVerifier` request all data immediately upon subscription. Initialize with zero demand, request incrementally with `thenRequest(n)`, confirm emitted elements stay within bounds, and verify cancellation, completion, or error. Use `doOnRequest` to observe requests at a specific boundary, while remembering that operators may prefetch and adjust upstream demand. Tests should separate the output contract from internal buffer details, while also verifying the overflow policy of callback sources when producers outpace consumers. These tests help catch pipelines that over-emit past demand, retain data uncontrollably, or fail to stop work when the Subscriber no longer needs data.
