# Signal Serialization and Thread Safety Across Multiple Execution Threads

In a reactive system, a `Publisher` may receive data from many sources: network callbacks, timers, event queues, or tasks running on different threads. These sources may emit data almost simultaneously. However, each `Subscriber` still needs to receive a sequence of signals that can be processed safely: callbacks must not overlap, terminal signals must not appear out of place, and data must not be reordered uncontrollably.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, where learners practice reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; while using `Mono`, `Flux`, combining operators, schedulers, error handling, and pipeline testing in the Java ecosystem. Within the **Signal Contract** chapter, serialization is the requirement that enables those components to coordinate properly when multiple execution threads are involved.

## 1. The problem when multiple threads emit signals concurrently

Imagine an order-tracking service. One thread receives status updates from the warehouse system, while another thread receives updates from the shipping carrier. Both push events into a single `Publisher` serving one `Subscriber`.

If two threads call `onNext` directly on the same `Subscriber` without a coordination mechanism, the two calls can occur simultaneously. In that case, the subscriber's `onNext` callback can execute concurrently with itself. While one callback is updating the order status, another callback has already started overwriting the state or mutating the same data structure.

The following example illustrates an unsafe way to emit signals:

```java
void publish(Event event) {
    // Each event is handed to an independent task.
    // Two tasks may call onNext at the same time.
    executor.execute(() -> subscriber.onNext(event));
}
```

If `executor` has multiple workers, two tasks can run in parallel. Offloading the call to an executor only changes where execution happens; it does not automatically guarantee that callbacks for the same subscriber are serialized. Even if the `publish` method is called sequentially, tasks already submitted to the executor can still run concurrently.

Reactive Streams defines a contract to solve this problem: signals sent to a subscriber must be serialized.

## 2. What does serialization mean in Reactive Streams?

For a subscription, a valid signal sequence has the form:

```text
onSubscribe(subscription)
        |
        v
   onNext(item)       (there may be zero items)
        |
        v
   onNext(item)
        |
        v
   ...
        |
        v
   onComplete()  or  onError(error)
```

Points that must hold true:

- `onSubscribe` is sent before data signals and terminal signals.
- There may be zero or more calls to `onNext`.
- Upon termination, the publisher sends at most one terminal signal: `onComplete` or `onError`.
- After a terminal signal, the publisher sends no further `onNext` or another terminal signal.
- Signal calls to the same subscriber must occur serially: no two signal callbacks overlap, and there is a *happens-before* relationship between invocations.

This is a per-subscription requirement. Two different subscribers can still receive signals concurrently on different threads. Nor does the contract require the entire application to use only a single thread.

### Serial does not mean the same thread

A publisher can emit the first signal on thread A and the next signal on thread B, as long as the handoff preserves the ordering relationship and the two callbacks do not overlap. Therefore, serialization is not synonymous with *thread affinity*—binding every callback to run on the exact same thread.

The *happens-before* relationship ensures that actions of an earlier callback are ordered before the subsequent callback in the same signal sequence. This is a key part of the signal contract and memory visibility across invocations. Still, the publisher must publish/hand off data properly; serialization does not fix arbitrary data races already present in shared objects outside the pipeline.

### Serialization does not determine business ordering by itself

If two producers emit `A` and `B` concurrently, the subscriber will receive them in some serial order—such as `A` then `B`, or `B` then `A`. The signal contract requires the output sequence not to overlap; it does not inherently know which event happened first in business terms.

If business ordering matters, the system must define the point where order is decided. You can assign a sequence number upon event ingestion, use sequence numbers from the source, or feed events through a sorting step based on a well-defined time rule. You should not rely on thread names or the timestamp when logs appear to deduce business order.

## 3. Distinguishing serialization, thread safety, and thread affinity

These three concepts are related, but they do not substitute for one another.

| Concept | Question to answer | Meaning in the pipeline |
|---|---|---|
| Signal serialization | Can two callbacks of the same subscriber run overlapping each other? | Each signal is delivered in a serial sequence. |
| Thread safety | Can multiple threads access shared state without causing race conditions? | Requires synchronization, thread-safe data structures, or state isolation when multiple parties access it concurrently. |
| Thread affinity | Must the callback run on a specific thread? | Determined by the scheduler and how execution is organized. |

For example, a `Flux` can guarantee that callbacks of a single subscriber do not overlap, yet two subscriptions may both call a service with mutable state. Those two subscriptions can run concurrently and mutate the service state at the same time. Shared state still needs to be protected through thread-safe design.

Similarly, `request(n)` and `cancel()` on a `Subscription` must be safe to call from multiple threads under the Reactive Streams contract. That does not mean the publisher is allowed to make concurrent `onNext` calls to the same subscriber. Thread safety of subscription control operations and serialization of downstream signals are two distinct requirements.

## 4. Common bugs when signals are not serialized

### Overlapping callbacks

Two producers call `onNext` concurrently. If a subscriber or operator is updating a counter, buffer, or mutable state without expecting concurrent access, results can be corrupted or produce hard-to-reproduce bugs.

### Terminal signal arriving out of place

Suppose one thread emits `onNext` while another thread emits `onComplete`. If the publisher does not coordinate signals, the subscriber could receive `onComplete` before an in-flight `onNext` callback finishes, or receive additional data after completion. A proper publisher must funnel terminal signals through the same serialization mechanism as data signals.

### Order changing depending on scheduling

A multi-threaded executor can process tasks in an order different from the order in which producers submitted them. If the business logic requires deterministic ordering, merely serializing callbacks is not enough; order must be established at the point where data is merged.

### Unbounded queue growth

A naive fix is to push every event into a queue and emit sequentially. But if producers are faster than the subscriber for an extended period, the queue can grow continuously and exhaust memory. The serialization mechanism must be designed alongside backpressure or an overflow policy.

## 5. Ways to create a safe signal sequence

### Prefer operators and sources with a clear contract

In a Reactor application, both `Mono` and `Flux` adhere to the Reactive Streams signal contract. Reactor operators organize downstream signals according to this contract, even when some upstream operations or inner publishers execute concurrently.

When integrating an external callback API, choose the source-creation API matching the number of emitting threads:

- `Flux.push` is intended for sources emitting from a single producer thread.
- `Flux.create` supports multiple producer threads emitting data into the sink concurrently.

The example below simulates two producers running concurrently. `Flux.create` accepts `sink.next` calls from multiple threads and coordinates signals so the subscriber receives them per contract. The example uses `BUFFER` to hold elements while downstream has not requested yet; under real load, evaluate memory limits and choose an appropriate strategy.

```java
Flux<String> events = Flux.create(sink -> {
    ExecutorService producers = Executors.newFixedThreadPool(2);
    sink.onDispose(producers::shutdown);

    CompletableFuture<Void> warehouse = CompletableFuture.runAsync(() -> {
        for (int i = 1; i <= 3 && !sink.isCancelled(); i++) {
            sink.next("warehouse-" + i);
        }
    }, producers);

    CompletableFuture<Void> delivery = CompletableFuture.runAsync(() -> {
        for (int i = 1; i <= 3 && !sink.isCancelled(); i++) {
            sink.next("delivery-" + i);
        }
    }, producers);

    CompletableFuture.allOf(warehouse, delivery)
        .whenComplete((ignored, failure) -> {
            if (failure != null) {
                sink.error(failure);
            } else {
                sink.complete();
            }
        });
}, FluxSink.OverflowStrategy.BUFFER);

events.subscribe(value ->
    System.out.println(Thread.currentThread().getName() + " -> " + value)
);
```

The `warehouse-*` and `delivery-*` events may interleave depending on the scheduling of the two producers. The subscriber still receives callbacks serially. If you need all downstream callbacks to run on a chosen worker, you can place a scheduler boundary using `publishOn`:

```java
events
    .publishOn(Schedulers.single())
    .doOnNext(value -> System.out.println(
        Thread.currentThread().getName() + " -> " + value
    ))
    .subscribe();
```

`publishOn` shifts downstream processing onto the selected scheduler and creates a queue boundary between upstream and downstream. It lets you control where the pipeline after the operator executes. A scheduler is an execution-dispatching tool; choosing a scheduler by itself does not replace designing a contract-compliant emitter.

### Use `Sinks` when an active event-emitting bridge is needed

Reactor provides `Sinks` for cases where application code needs to proactively emit data into a `Flux` or `Mono`. A sink detects concurrent emit attempts. With `tryEmitNext`, the `FAIL_NON_SERIALIZED` result indicates that another emit is competing and the current operation was not accepted.

```java
Sinks.Many<String> sink = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Sinks.EmitResult result = sink.tryEmitNext("order-updated");

if (result == Sinks.EmitResult.FAIL_NON_SERIALIZED) {
    // Route the event through a queue/serial emitter and retry emitting.
}
```

The application must handle emit results appropriately for each case. Do not ignore concurrency failures because the event may then be dropped. If multiple producers emit concurrently on a frequent basis, route them through a shared queue with a single serial consumer, or choose a bounded, intentional retry strategy. An unbounded busy loop can spike CPU usage without resolving sustained contention.

### Use a queue and a drain loop when writing a custom source integration

When you have to write your own adapter for a multi-producer API, a common structure is **multi-producer, single-consumer** (*MPSC*):

1. Each producer enqueues an event into a thread-safe queue.
2. An atomic `work-in-progress` counter elects exactly one thread to perform the drain at a time.
3. The draining thread pulls events one by one and emits them to the subscriber, while respecting the remaining demand.
4. Terminal signals are coordinated through the same queue; emit a terminal signal only after previously accepted elements.
5. When the subscription is cancelled, the drain loop stops emitting and releases queued elements according to the source's policy.

The skeleton code below illustrates only the contention point of a drain loop, not a complete `Publisher`:

```java
void enqueue(Signal<T> signal) {
    queue.offer(signal);

    // Only the thread transitioning work-in-progress from 0 to 1 starts draining.
    if (workInProgress.getAndIncrement() == 0) {
        drain();
    }
}
```

An actual `drain()` implementation must handle demand, subscription cancellation, errors, terminal signals, races where producers enqueue items during draining, and queue cleanup. Simply adding a `ConcurrentLinkedQueue` is not enough: if multiple threads dequeue items and call `onNext`, callbacks can still overlap. The goal of the drain loop is to maintain a single consumer at the signal emission boundary.

## 6. Serialization when using concurrent operators

Signal serialization does not forbid parallel processing. Reactor can run multiple upstream tasks or multiple inner publishers concurrently, then merge the results into a serial sequence of signals downstream.

| Approach | Execution characteristics | Notes on output ordering |
|---|---|---|
| `concatMap` | Processes inner publishers sequentially one by one. | Preserves order according to source elements. |
| `flatMap` | May subscribe to and process multiple inner publishers concurrently. | Results may interleave based on completion time; downstream callbacks remain serialized. |
| `flatMapSequential` | Allows inner publishers to execute concurrently. | Preserves output order matching source elements; may have to buffer early results. |
| `parallel().runOn(...).sequential()` | Splits work into multiple rails for parallel processing, then merges them. | Rails run independently; after merging, the downstream subscriber still receives signals serially per contract. |

For example, three requests dispatched concurrently may complete in a different order than they were launched:

```java
Flux<Integer> results = Flux.just(1, 2, 3)
    .flatMap(id -> fetchAsync(id), 3);
```

`flatMap` allows results to arrive in completion order. The subscriber never receives two overlapping `onNext` callbacks, yet you cannot assume the result is always `1, 2, 3`. If you need to preserve source order while still running work concurrently, consider `flatMapSequential`. If inner publishers must be processed strictly one after another, use `concatMap`.

`subscribeOn` and `publishOn` also serve different roles. `subscribeOn` affects where the subscription process and the corresponding upstream source execute; `publishOn` creates a scheduler boundary for downstream operators after it. Neither acts as a lock protecting shared mutable state in the application.

## 7. Combining serialization with backpressure

Serialization governs how signals are delivered to the subscriber. Backpressure governs how the subscriber tells the publisher how many elements it is ready to receive via `request(n)`. The two mechanisms solve different problems and must be designed together.

A multi-producer source may emit faster than the subscriber can process. If the adapter simply buffers every element into an unbounded buffer, callbacks remain serial, but memory can grow until failure occurs. With `Flux.create`, you can choose a `FluxSink.OverflowStrategy` aligned with business semantics:

| Strategy | Behavior when downstream has no demand | Considerations |
|---|---|---|
| `BUFFER` | Holds elements in a buffer until demand arrives. | Element count is bounded or source rate is controlled; watch for memory growth risk. |
| `DROP` | Drops new elements when they cannot be passed downstream. | New data is not strictly required to be processed in full. |
| `LATEST` | Keeps the latest value, discarding older pending values. | Snapshot state such as temperature or current location, where newer values supersede older ones. |
| `ERROR` | Signals an error when unable to emit due to lack of demand. | Useful when you want overload surfaced as an explicit error for upper layers to handle. |

`BUFFER` does not automatically impose a memory limit. `DROP` and `LATEST` intentionally discard some events; use them only when the business logic permits data loss. For financial, order, or audit events, dropping data is generally unacceptable; proper storage, load limiting, or producer throttling is needed. `IGNORE` ignores demand and can overwhelm downstream, so avoid selecting it unless you clearly understand the consequences.

Backpressure is not a synchronization lock either. A subscriber requesting one element at a time does not automatically make all shared application state thread-safe. Keep three questions distinct: are callbacks serialized, is the producer throttled by demand, and is shared data properly protected?

## 8. Testing callback serialization

`StepVerifier` helps verify element counts, expected order, and terminal signals. To check that callbacks do not execute concurrently, you can add an atomic counter inside an observation operator. Using the `events` source from the `Flux.create` example above:

```java
AtomicInteger callbacksInProgress = new AtomicInteger();
AtomicBoolean overlapDetected = new AtomicBoolean();

StepVerifier.create(events.doOnNext(value -> {
        if (callbacksInProgress.incrementAndGet() != 1) {
            overlapDetected.set(true);
        }

        try {
            Thread.yield();
        } finally {
            callbacksInProgress.decrementAndGet();
        }
    }))
    .expectNextCount(6)
    .verifyComplete();

assertFalse(overlapDetected.get());
```

The example assumes imports for Reactor, `StepVerifier`, `AtomicInteger`, `AtomicBoolean`, and the testing library's assertions. `Thread.yield()` only increases the chance of exposing bugs from competing threads; it does not guarantee a single test run will reproduce every race condition. For custom adapters, run concurrency tests repeatedly, test cancellation and error cases as well, and verify that the terminal signal appears only once after accepted elements.

A thorough test suite should verify at least the following properties:

- No two signal callbacks on the same subscriber execute concurrently.
- No `onNext` occurs after `onComplete` or `onError`.
- Only one terminal signal is emitted.
- Under bounded demand, the publisher does not emit more elements than requested.
- Upon cancellation, the source stops emitting per contract and releases resources.
- When producers emit concurrently, event counts and ordering policies match the design.

## 9. Applied scenario: merging order updates

A service receives updates from both a warehouse and a delivery carrier. Each source runs on its own executor. The subscriber aggregates order state and sends notifications to customers.

A safe design must explicitly decide the following points:

1. **Merge point:** both sources feed events into a reactive source that supports concurrent producers, such as `Flux.create`, or an MPSC queue with a drain loop.
2. **Ordering rule:** if events carry sequence numbers from the source systems, use those numbers to detect late or missing events. If not, define ordering at the ingestion point and do not assume ordering between the two producers.
3. **Overload policy:** which status updates can be coalesced into the latest state, which updates must be preserved in full, and what the maximum buffer size is.
4. **Downstream processing:** if notifications for each order must preserve order, choose an appropriate operator like `concatMap`; if processing is independent and out-of-order completion is acceptable, you can use `flatMap` with bounded concurrency.
5. **Shared state:** if multiple orders are processed concurrently, each order's state must be isolated or updated via a thread-safe mechanism.

This design takes advantage of concurrency where beneficial while preserving the signal contract per subscriber. It also makes business ordering and resource limits explicit instead of leaving them up to thread scheduling.

## 10. Checklist when designing a multi-threaded emitter

- Identify how many producers can feed data into a single subscription.
- Ensure all signals to the same subscriber are serialized, including terminal signals.
- Do not treat the use of an executor or scheduler as proof that callbacks are safe.
- Choose `Flux.push` for a single producer and `Flux.create` for multiple producers when using Reactor's corresponding source creation APIs.
- With `Sinks`, inspect `EmitResult` and handle concurrent emit failures.
- If writing a custom adapter, use a single-consumer drain mechanism that properly handles demand, cancel, errors, and terminal signals.
- Define explicit business ordering when multiple sources emit concurrently.
- Choose a buffer/overflow strategy aligned with data semantics and memory limits.
- Protect mutable state shared across multiple subscriptions or multiple threads.
- Test for overlapping callbacks, terminal signals, backpressure, and cancellation.

When these rules are upheld, `Mono`/`Flux` pipelines can leverage schedulers and parallel execution while still providing a predictable sequence of signals to each subscriber. That is the foundation for operators, backpressure, and error handling to work together properly in a reactive system.
