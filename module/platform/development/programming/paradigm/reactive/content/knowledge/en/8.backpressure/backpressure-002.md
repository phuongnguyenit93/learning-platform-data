# Regulating Demand from Consumer to Source

In a reactive pipeline, the rate of data production and the rate of data processing often differ. A source may read thousands of records per second, while a downstream service can only process a few hundred. If the source continues emitting at maximum speed, elements will accumulate in queues, increasing latency and potentially exhausting application memory.

Reactive Streams solves this problem with **backpressure**: the subscriber signals how many elements it is ready to receive via `Subscription.request(n)`. The publisher must honor the requested demand and not emit more than that amount. Demand can propagate backward through operators to regulate the upstream source.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, focusing on asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. In the Java ecosystem, learners work with `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing. Understanding how demand travels from subscriber to publisher is foundational for designing pipelines with controllable resource consumption.

## 1. What is demand?

`request(n)` indicates that the subscriber wants to receive up to `n` additional elements. This is incremental demand, not the cumulative total since subscription.

For example, a subscriber calls `request(3)`, then receives two elements and calls `request(2)`. The total granted demand is five elements; two elements have been consumed, so at the time of the second call, the publisher may emit up to three more elements.

```text
Subscriber                         Publisher
    |                                  |
    |------ request(3) --------------->|  Demand = 3
    |<----- onNext(A) -----------------|  Demand = 2
    |<----- onNext(B) -----------------|  Demand = 1
    |------ request(2) --------------->|  Demand = 3
    |<----- onNext(C) -----------------|  Demand = 2
    |<----- onNext(D) -----------------|  Demand = 1
    |<----- onNext(E) -----------------|  Demand = 0
```

Key rules:

- `request(n)` requests `n` additional elements; `n` must be greater than 0.
- The publisher must not send more `onNext` signals than the current total demand.
- `request` may be called multiple times within a subscription; requests accumulate, with overflow handled according to the Reactive Streams saturation rule.
- `request(Long.MAX_VALUE)` indicates unbounded demand.
- `cancel()` notifies the publisher that the subscriber no longer wants to receive data. The publisher must stop emitting for the cancelled subscription and release associated resources as far as the source allows.
- `onComplete` and `onError` are terminal signals and do not consume demand like `onNext`.

If a subscriber calls `request(0)` or a negative number, the publisher must signal an error per the Reactive Streams contract, typically via `onError(IllegalArgumentException)`. A terminated publisher or cancelled subscription does not resume emitting data merely because a new request arrives.

## 2. How does demand propagate backward through a pipeline?

In a pipeline with multiple operators, the final subscriber does not need to know how the data source works. The subscriber simply requests the number of elements it can process. Each operator receives downstream demand, combines it with its internal state, and decides how many elements to request upstream.

```text
Data source
    ^
    | request adjusted by operator
    |
  Operator A
    ^
    | demand propagated backward
    |
  Operator B
    ^
    | request(n)
    |
 Subscriber

Data signals (onNext) flow in the opposite direction: from source to subscriber.
```

For example, with `map`, one upstream element normally produces one downstream element, so demand can be forwarded correspondingly. With `filter`, the operator may have to request extra upstream elements to compensate for filtered-out elements, since not every element reaches downstream. With `flatMap`, one source element can open an inner publisher; the operator must coordinate concurrency, prefetch, and the demand of those inner publishers.

Therefore, demand is not necessarily forwarded at a one-to-one ratio across every operator. Each operator must uphold the contract at its boundaries while managing buffers and in-flight work.

### Demand is tracked per subscription

Each subscription has its own demand counter. Two subscribers subscribing to the same cold `Flux` can request different quantities and trigger two independent executions of the source. When multiple subscribers share an upstream source, the sharing operator must coordinate each subscriber's demand according to its policy; a slow subscriber can affect upstream pace or the amount of buffered data.

`Mono` emits at most one element, so the first positive demand is enough to allow emitting that element if the source has data. With `Flux`, demand can be granted in multiple batches throughout the lifetime of the subscription.

## 3. Controlling demand directly with `BaseSubscriber`

Simple `subscribe` overloads in Reactor typically request unbounded data. When you need to control when the next element is requested, you can use `BaseSubscriber`.

The following example requests one element at a time and only requests the next element after finishing the current one:

```java
class OneByOneSubscriber extends BaseSubscriber<Integer> {

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        request(1);
    }

    private void process(Integer value) {
        System.out.println("Processing " + value);
    }
}

Flux.range(1, 5)
    .doOnRequest(n -> System.out.println("Upstream received request: " + n))
    .subscribeWith(new OneByOneSubscriber());
```

`hookOnSubscribe` sends the initial request. After each `hookOnNext`, the subscriber processes the element before requesting one more. This establishes a sequential processing cadence and lets the source supply data strictly on demand.

If processing is asynchronous, do not call `request(1)` immediately after merely launching a background task. Request the next element when the current processing task actually completes; otherwise, many tasks may run concurrently and pending work will accumulate. In real implementations, you also need to define error handling, timeouts, and cancellation for running tasks.

`BaseSubscriber` fits when a custom demand policy is needed. For ordinary pipelines, prefer declarative operators so Reactor coordinates demand and subscription lifecycle.

## 4. Limiting upstream request size with `limitRate`

A subscriber may request many elements at once, yet the upstream source does not have to receive a huge single request. `limitRate` splits demand into smaller batches before forwarding them upstream.

```java
Flux<Integer> numbers = Flux.range(1, 1_000)
    .doOnRequest(n -> System.out.println("Source request: " + n))
    .limitRate(64);

numbers.subscribe(value -> consume(value));
```

In this example, `limitRate(64)` regulates how the operator requests data from the source in bounded batches. It helps control the amount of prefetched data and reduces the chance of a single upstream request pulling too many elements at once.

The parameters of `limitRate` control the request batch size and the replenishment threshold. When you need to fine-tune when more data is requested, use the `limitRate(highTide, lowTide)` overload. Choose values based on element size, downstream processing capacity, and acceptable latency.

`limitRate` does not replace backpressure at the subscriber. It adjusts how demand is forwarded across an operator boundary. If the subscriber requests no data, the pipeline still has no downstream demand to emit `onNext`.

## 5. Backpressure with data sources

Not every source can slow down emission on demand. A `Flux.range` can pause emission until demand arrives. A callback from an external library or a sensor may continue invoking callbacks regardless of whether the subscriber is ready.

For sources compliant with Reactive Streams, demand can propagate all the way to the source to throttle data generation. For external push sources that do not support demand, the adapter must decide how to handle elements when downstream is slow: buffer, drop, retain the latest value, or signal an error.

### `Flux.generate`: generating data on demand

`Flux.generate` fits synchronous sources that produce one element per request. Each generator invocation emits at most one element:

```java
Flux<Long> sequence = Flux.generate(
    () -> 0L,
    (state, sink) -> {
        sink.next(state);
        return state + 1;
    }
);
```

This source generates elements only when demand exists and maintains state across generator calls. It is suitable for sequential generation where creating the next element can wait until downstream requests it.

### `Flux.create`: choosing a policy when a push source is faster

`Flux.create` integrates callback APIs or asynchronous sources. Because external callbacks may emit faster than downstream can process, you must choose an appropriate `FluxSink.OverflowStrategy`:

```java
Flux<Event> events = Flux.create(sink -> {
    externalApi.register(event -> sink.next(event));
    sink.onDispose(() -> externalApi.unregister());
}, FluxSink.OverflowStrategy.ERROR);
```

Common strategies:

| Strategy | Behavior when downstream cannot keep up | When to consider |
|---|---|---|
| `BUFFER` | Buffers elements while waiting for demand. | Latency is acceptable and appropriate memory bounds exist. |
| `DROP` | Discards new elements when they cannot be forwarded. | New events do not strictly need full processing. |
| `LATEST` | Keeps the newest value, replacing older pending values. | Replaceable state data such as temperature or position. |
| `ERROR` | Signals an error when an element cannot be accepted due to lack of demand. | You want overload to be represented explicitly. |
| `IGNORE` | Ignores downstream demand. | Only when load is controlled elsewhere and overload risk is accepted. |

The default `BUFFER` strategy can accumulate a very large amount of data if the source is consistently faster than the subscriber. For push sources, a bounded buffer or a drop/latest/error policy helps contain the impact of overload. However, drop and latest intentionally discard data; use them only when business semantics permit.

## 6. Distinguishing backpressure propagation from overflow handling

Two groups of operators are commonly used to control pace, serving different purposes.

| Operator | Role | Primary effect |
|---|---|---|
| `limitRate(n)` | Throttles demand propagated upstream in batches. | Preserves backpressure and limits upstream request sizes. |
| `onBackpressureBuffer()` | Buffers elements when downstream lacks demand. | Requests unboundedly from upstream and holds pending elements at the operator boundary; requires a size bound if load can grow. |
| `onBackpressureDrop()` | Discards elements when downstream has no demand. | Upstream source can keep emitting; undeliverable elements are dropped. |
| `onBackpressureLatest()` | Keeps the newest element while downstream is slow. | Older pending values are replaced by the newest value. |
| `onBackpressureError()` | Signals an error when an element arrives without downstream demand. | Turns inability to accept data into an error. |

These `onBackpressure...` operators apply a policy at the downstream boundary and typically request unboundedly from upstream to handle fast incoming elements themselves. Therefore, they do not propagate a slowdown signal to the source the way `limitRate` does. They are overflow policies, not proof that the entire pipeline is regulated end-to-end.

Example using a bounded buffer:

```java
Flux<Event> bounded = eventSource
    .onBackpressureBuffer(
        256,
        dropped -> log.warn("Buffer overflow, event rejected: {}", dropped)
    );
```

When the buffer reaches its limit, the pipeline handles the overflow condition according to the chosen overload and may emit an error. The application must catch the error at the appropriate layer, record overflow counts, and decide whether to retry, persist, or reject new load.

Example of observable dropping:

```java
Flux<Position> positions = positionSource
    .onBackpressureDrop(position ->
        metrics.increment("position.events.dropped")
    );
```

For current position updates, dropping some old samples may be acceptable. For financial transactions or order status updates, dropping events can break business correctness.

## 7. Schedulers and prefetch also affect pending data volume

`publishOn` switches downstream processing to another scheduler and uses an internal queue to transfer elements between execution threads. This operator has a `prefetch` parameter controlling how many elements are requested in advance and held in the queue.

```java
Flux<Event> pipeline = eventSource
    .publishOn(Schedulers.parallel(), 32)
    .map(this::transform)
    .publishOn(Schedulers.boundedElastic(), 16)
    .map(this::persist);
```

The two `publishOn` boundaries maintain separate queues and prefetch levels. If prefetch is set too high, the pipeline can retain many elements in memory and increase latency. If set too low, the scheduler may have to coordinate more request cycles and reduce throughput in some scenarios.

With `flatMap`, you can limit both the number of concurrent inner publishers and the number of elements prefetched from each inner publisher:

```java
Flux<Result> results = requests.flatMap(
    request -> callRemoteService(request),
    8,  // concurrency: maximum active inner publishers
    4   // prefetch: elements prefetched from each inner publisher
);
```

`concurrency` limits the number of active inner tasks; `prefetch` controls how many elements are prefetched from each inner publisher. Both parameters affect the amount of in-flight work and pending data in the pipeline. If output order must be preserved, consider `flatMapSequential`; if inner publishers must run one after another, use `concatMap`.

Choosing a scheduler does not by itself create backpressure. An executor with an unbounded queue can still accumulate tasks when submission rate exceeds processing rate. Combine schedulers with demand, concurrency limits, and appropriate queue policies.

## 8. Designing backpressure policies around data semantics

No single overflow policy fits every source. Classify the data before selecting an operator:

| Data type | Common requirement | Design direction |
|---|---|---|
| Transactions, payments, audits | Must never silently lose events. | End-to-end backpressure, monitored bounded buffers, durable persistence, or explicit load rejection. |
| Latest state updates | New values can supersede old values. | `LATEST` or state conflation mechanisms. |
| High-frequency telemetry | Sample loss under high load is acceptable. | Metered drops, sampling, or batching. |
| External service calls | Need to bound in-flight requests. | Concurrency limits, timeouts, bounded retries, and appropriate demand. |
| Large file processing | Avoid loading the entire file into memory. | Read in chunks, request on demand, and process incrementally. |

When sizing a buffer, estimate element size and the rate mismatch between producer and consumer. For example, if an average of 500 elements per second arrive faster than processing capacity for 10 seconds, the queue may accumulate roughly 5,000 elements. This is only an element-count estimate; actual memory usage also depends on object size, references, and queue overhead.

A safe pipeline should enforce limits at multiple layers: upstream request limits, concurrency limits, bounded prefetch, bounded buffers, and an overload policy. Limiting at only one point can allow data to accumulate in another queue.

## 9. Testing demand with `StepVerifier`

`StepVerifier` allows starting a subscription with zero demand, then granting demand step by step. This verifies that the publisher emits elements only when requested.

```java
Flux<Integer> source = Flux.range(1, 3);

StepVerifier.create(source, 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
```

Here, the subscriber initially requests zero elements. After `thenRequest(1)`, the verifier receives one element. Then `thenRequest(2)` grants demand for the remaining two elements.

You can observe upstream request quantities with `doOnRequest`:

```java
Flux<Integer> observed = Flux.range(1, 10)
    .doOnRequest(n -> System.out.println("Source demand: " + n))
    .limitRate(4);

StepVerifier.create(observed, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .thenCancel()
    .verify();
```

This test verifies subscriber-side behavior and allows observing the request batches `limitRate` forwards to the source. Do not assert exact internal request schedules if the test does not directly test those values; the goal is to verify the limits and demand behavior the application relies on.

For custom callback adapters, add tests for: downstream not requesting, partial requests, cancellation while elements are pending, full buffer, source errors, and source completion. Verify emitted element counts, dropped or rejected counts, and that resources are released.

## 10. Real-world scenario: processing an order stream with fluctuating load

A service receives order events from a broker. Each event must be validated, call an inventory service, and write the result to a database. Load can spike during peak hours, while the inventory service can tolerate only a certain number of concurrent requests.

A pipeline can limit the number of downstream service calls:

```java
Flux<InventoryResult> results = orderEvents
    .limitRate(100)
    .flatMap(
        order -> inventoryService.check(order),
        12,
        4
    )
    .publishOn(Schedulers.boundedElastic(), 32)
    .flatMap(result -> orderRepository.save(result), 8, 2);
```

In this design:

1. `limitRate(100)` regulates the request batches sent to the event source.
2. `flatMap(..., 12, 4)` limits concurrent inventory checks and prefetch from each inner publisher.
3. `publishOn(..., 32)` introduces a scheduler boundary with the specified prefetch.
4. `flatMap(..., 8, 2)` limits concurrent save operations and their corresponding prefetch.

These numbers are only starting examples. Measure latency, throughput, element size, database connection counts, and inventory service capacity to choose real values. If the broker adapter does not support demand, `limitRate` only controls requests at the Reactive Streams boundary; the adapter still needs a bounded buffer or broker pause/resume to prevent data from accumulating outside the pipeline.

When the inventory service is overloaded, the system should have timeouts and clear error handling. Retries must be bounded, use backoff, and avoid creating even higher load while the service is degraded. Backpressure regulates accepted work; it does not replace circuit breakers, timeouts, or error-recovery policies.

## 11. Checklist when designing demand

- Determine how many elements the subscriber can process within a given period.
- Avoid `request(Long.MAX_VALUE)` if load must be bounded and the impact has not been evaluated.
- Let demand propagate backward through the pipeline when the source can comply with Reactive Streams.
- Use `limitRate` when upstream requests need to be split into smaller batches.
- Limit concurrency and prefetch on operators that spawn multiple inner tasks.
- Choose a bounded buffer or drop/latest/error policy for push sources that cannot slow down.
- Do not confuse `onBackpressure...` with end-to-end throttling; these operators handle overflow at their own boundary.
- Account for scheduler and operator queues, not just queues at the source.
- Define behavior on cancellation, timeouts, errors, and full buffers.
- Use `StepVerifier` to verify that publishers do not emit beyond demand and respond properly to cancellation.

When demand is designed end-to-end from subscriber back to source, the pipeline can pace itself according to consumption capacity and keep pending work within bounds. For sources that cannot slow down, an explicit overflow policy allows the application to handle overload intentionally instead of letting memory and latency grow unchecked.
