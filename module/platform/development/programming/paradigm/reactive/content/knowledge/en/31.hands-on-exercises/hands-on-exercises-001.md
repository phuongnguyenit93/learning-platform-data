# Simulating a Publisher and Subscriber with Batched Data Requests

In the **Hands-on Exercises** chapter, this exercise builds a publisher that emits a sequence of numbers and a subscriber that proactively requests data in batches. The goal is to directly observe the Publisher–Subscriber contract: the publisher emits only the number of elements that have been requested, the subscriber can request additional demand after finishing a batch, and it can cancel the subscription when it no longer needs data.

This exercise belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Therefore, the example focuses on Reactive Streams demand and cancellation, how Reactor implements these contracts, and how to verify them with `StepVerifier`.

## 1. The Model to Build

We simulate a source with 10 integers, from 1 to 10. The subscriber requests 3 elements at a time, processes a full batch, and only then requests the next batch.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(3)
    P-->>S: onNext(1), onNext(2), onNext(3)
    Note over S: Process batch [1, 2, 3]
    S->>P: request(3)
    P-->>S: onNext(4), onNext(5), onNext(6)
    Note over S: Process batch [4, 5, 6]
    S->>P: request(3)
    P-->>S: onNext(7), onNext(8), onNext(9)
    Note over S: Process batch [7, 8, 9]
    S->>P: request(3)
    P-->>S: onNext(10)
    P-->>S: onComplete()
    Note over S: Process final batch [10]
```

The roles in the example:

- **Publisher:** the data-emitting source. We use `Flux.range(1, 10)`.
- **Subscriber:** the data receiver. We write a class extending `BaseSubscriber<Integer>`.
- **Subscription:** the control bridge between the two sides. The subscriber uses `request(n)` to signal demand and `cancel()` to stop receiving.
- **Demand:** the number of elements the subscriber has requested but not yet received. Demand is counted in elements, not in the number of `request` calls.

A single `request(3)` call means the subscriber allows the publisher to emit at most three additional elements. It does not mean the publisher must emit exactly three elements: the source may complete early or emit an error before then.

## 2. Creating the Publisher and Observing Demand

Use `Flux.range` to create a finite source. Add `doOnRequest` to observe the amount of demand propagated upstream to the source:

```java
Flux<Integer> publisher =
    Flux.range(1, 10)
        .doOnRequest(n ->
            System.out.println("Publisher received request(" + n + ")")
        );
```

A publisher does not emit data merely because the `publisher` variable has been created. It begins emitting when a subscriber subscribes. With a `Flux.range` source, emission is typically synchronous according to the requested demand.

You can try a subscriber that requests only a single batch:

```java
publisher.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(3);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
    }
});
```

The subscriber requests only three elements. After receiving three values, it does not request additional demand, so the source does not continue emitting the remaining elements. This is the difference between subscribing and requesting data: subscribing establishes the relationship, whereas `request(n)` grants demand to the publisher.

## 3. Writing a Batch-Processing Subscriber

Now we accumulate received elements into a list up to the batch size. Once a full batch is collected, the subscriber processes that batch and requests more data.

```java
import java.util.ArrayList;
import java.util.List;

import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

final class BatchSubscriber extends BaseSubscriber<Integer> {

    private final int batchSize;
    private final List<Integer> batch;
    private int batchNumber;

    BatchSubscriber(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException(
                "batchSize must be greater than 0"
            );
        }

        this.batchSize = batchSize;
        this.batch = new ArrayList<>(batchSize);
    }

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        System.out.println("Subscribed; requesting first batch");
        request(batchSize);
    }

    @Override
    protected void hookOnNext(Integer value) {
        batch.add(value);
        System.out.println("Received element: " + value);

        if (batch.size() == batchSize) {
            processBatch();
            request(batchSize);
        }
    }

    private void processBatch() {
        batchNumber++;
        System.out.println(
            "Processing batch " + batchNumber + ": " + List.copyOf(batch)
        );
        batch.clear();
    }

    @Override
    protected void hookOnComplete() {
        if (!batch.isEmpty()) {
            processBatch();
        }
        System.out.println("Publisher completed");
    }

    @Override
    protected void hookOnError(Throwable error) {
        System.err.println("Publisher error: " + error.getMessage());
    }
}
```

Run the subscriber with the publisher:

```java
Flux.range(1, 10)
    .doOnRequest(n ->
        System.out.println("Publisher received request(" + n + ")")
    )
    .subscribe(new BatchSubscriber(3));
```

The output looks like this:

```text
Subscribed; requesting first batch
Publisher received request(3)
Received element: 1
Received element: 2
Received element: 3
Processing batch 1: [1, 2, 3]
Publisher received request(3)
Received element: 4
Received element: 5
Received element: 6
Processing batch 2: [4, 5, 6]
Publisher received request(3)
Received element: 7
Received element: 8
Received element: 9
Processing batch 3: [7, 8, 9]
Publisher received request(3)
Received element: 10
Processing batch 4: [10]
Publisher completed
```

The final batch contains only one element because the source has 10 elements, which is not divisible by the batch size of 3. The publisher can send `onComplete` immediately after the last element; the subscriber must process the remaining elements inside `hookOnComplete`.

The subscriber requests another batch right after processing a full current batch. With a synchronous source like `Flux.range`, the new request can cause the source to continue emitting immediately on the same calling thread. Reactor manages signal emission and demand so that the subscriber can request more from within the `hookOnNext` callback.

## 4. Tracking Demand with a Counter

Demand is the number of elements still permitted to be emitted. When the subscriber calls `request(3)`, demand increases by three. Each `onNext` consumes one unit of demand. If the subscriber requests more once the previous demand has been consumed, the publisher receives new demand.

| Moment | Demand added | Elements emitted | Remaining demand after batch |
|---|---:|---|---:|
| Start | 3 | 1, 2, 3 | 0 |
| After batch 1 | 3 | 4, 5, 6 | 0 |
| After batch 2 | 3 | 7, 8, 9 | 0 |
| After batch 3 | 3 | 10 | 2 before complete |

In the final batch, the subscriber requests three elements, but the publisher has only one left. The publisher emits element 10 and then completes; the remaining two units of demand do not need to be fulfilled.

Demand is cumulative. If the subscriber calls `request(3)` twice before receiving data, the total demand is six, not two independent batches with enforced processing boundaries. To process in batches, the subscriber must track how many elements it has received and grant additional demand only at the appropriate time.

## 5. Testing Batched Requests with StepVerifier

`StepVerifier` lets you set the initial demand to 0 and then explicitly call `thenRequest(n)`. This is how you verify whether a publisher honors batched requests.

```java
@Test
void emitsOnlyWhenDemandArrivesInBatches() {
    StepVerifier.create(Flux.range(1, 7), 0)
        .thenRequest(3)
        .expectNext(1, 2, 3)
        .thenRequest(3)
        .expectNext(4, 5, 6)
        .thenRequest(3)
        .expectNext(7)
        .verifyComplete();
}
```

The test simulates granting demand three times:

1. Initially, demand is 0, so no elements are requested yet.
2. `thenRequest(3)` allows receiving 1, 2, 3.
3. The next request allows receiving 4, 5, 6.
4. The third request allows receiving the final element 7.
5. The source completes normally.

You can verify that the publisher emits nothing before demand is granted by using `expectNoEvent` with a short duration, though real-time tests easily depend on the environment. In this exercise, starting with zero demand and placing `expectNext` only after `thenRequest` already demonstrates the order of demand control.

### Testing Cancellation After One Batch

The subscriber can cancel once it has received enough data. The following test verifies that the publisher receives cancellation after three elements:

```java
@Test
void cancelsAfterFirstBatch() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Integer> source =
        Flux.range(1, 10)
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source, 0)
        .thenRequest(3)
        .expectNext(1, 2, 3)
        .thenCancel()
        .verify();

    assertTrue(cancelled.get());
}
```

You need to import `AtomicBoolean` and the `assertTrue` assertion from the test library in use. The test does not expect `onComplete`, because the subscriber proactively cancels the subscription. With a real source, cancellation should lead to closing a cursor, cancelling a request, or releasing resources if the connector supports it.

## 6. Distinguishing Batched Demand from Database-Layer Batching

`request(100)` is a request for the publisher to emit at most 100 additional elements under the Reactive Streams contract. It is not synonymous with:

- The database executing a SQL `LIMIT 100` query.
- The driver fetching exactly 100 rows in a single network packet.
- The HTTP client receiving exactly 100 records in one socket read.
- The publisher being required to emit a full 100 elements.
- The application having rate-limited itself to 100 elements per second.

Batched demand is a mechanism that controls how many elements may be emitted. Database batch fetching or external-service batch writing is a separate mechanism at the connector layer and must be configured or verified independently.

For example, the subscriber requests 100 elements while the source only has 20; the publisher emits 20 and completes. Conversely, if a connector has internal prefetching, it may read ahead from the underlying system according to its own policy. Therefore, demand at the subscriber boundary does not automatically prove there is no buffering at every stage.

## 7. Choosing Batch Size and Handling Slow Processing

Batch size affects the number of requests, the amount of data permitted in flight, and when the subscriber processes items. Larger batches can reduce coordination overhead but increase temporary data volume; smaller batches yield faster per-group feedback but increase the number of demand grants.

| Batch size | Characteristics | When to consider |
|---:|---|---|
| 1 | Grants demand one element at a time | Sequential processing requiring tight control |
| 10–50 | Small batches | Lightweight data, need to bound buffering |
| 100–500 | Medium batches | Need a balance between overhead and memory |
| Larger | More elements permitted to be emitted ahead | Only when measurements show resources can support it |

There is no single batch size that fits every application. Measure object size, per-element processing cost, service time, heap usage, and source speed. If processing a batch takes a long time, the subscriber should not request the next batch before it has enough capacity to receive it.

The example above processes batches synchronously inside the callback. If batch processing is asynchronous, you must request the next batch only after the publisher processing the current batch completes. You can use `concatMap` and bound concurrency instead of building a custom subscriber when low-level protocol control is not needed.

## 8. Handling Errors and Invalid Demand

A subscriber must never request zero or a negative number of elements. Under Reactive Streams, `request(n)` with `n <= 0` is a protocol violation and the subscription must terminate with an error. When using Reactor's `BaseSubscriber`, enforce a positive batch size in the constructor so invalid requests are never issued.

If the publisher emits an error between batches, the subscriber receives `onError` instead of `onComplete`. Elements received before the error have already been processed; the publisher does not automatically undo side effects from earlier batches.

Example checking a mid-stream error:

```java
Flux<Integer> source =
    Flux.concat(
        Flux.range(1, 4),
        Flux.error(new IllegalStateException("source failed"))
    );

StepVerifier.create(source, 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenRequest(3)
    .expectNext(4)
    .expectErrorMessage("source failed")
    .verify();
```

This test requests the first three elements and then requests more. The source emits element 4 and then emits an error. There is no `onComplete` after the error.

If each batch writes data, design idempotency or per-batch transactions. Backpressure controls how much data is emitted; it does not ensure that already-executed side effects are rolled back when the source errors.

## 9. When to Use BaseSubscriber and When to Use Operators?

`BaseSubscriber` is useful when you need to directly simulate subscriber behavior, observe demand, or integrate with an API that requires manual request control. However, in everyday applications, Reactor operators are usually easier to maintain.

For example, sequential per-batch processing can use `buffer` combined with `concatMap`:

```java
Flux<List<Event>> batches =
    eventSource.buffer(3);

Flux<Result> results =
    batches.concatMap(batch ->
        processBatch(batch)
    );
```

`buffer(3)` groups up to three elements into a list. `concatMap` processes each list sequentially and waits for the inner publisher to complete before handling the next batch. This approach suits requirements centered on grouped business processing; it differs from manually controlling `request(n)` in a subscriber.

Choose based on your goal:

- Want to learn or integrate directly with the demand protocol: use `BaseSubscriber`.
- Want to group elements into lists by size: use `buffer(n)`.
- Want to process inner publishers sequentially: use `concatMap`.
- Want to limit how many inner publishers run concurrently: configure concurrency on `flatMap`.
- Want to limit request rate over time: use an appropriate rate limiter; `request(n)` is not a rate limiter.

## 10. Extension Exercises

Make the following changes to the example:

1. Change the source to `Flux.range(1, 23)` and the batch size to 5. Record the number of full batches and the final batch.
2. Add `doOnRequest` to verify each time the subscriber grants demand.
3. Add counters for the total number of elements and total number of batches processed.
4. Cancel the subscription after processing the second batch; verify that no subsequent elements are processed.
5. Replace the source with a publisher that emits an error after the 12th element. Verify the processed batches and `onError` behavior.
6. Write a `StepVerifier` test with initial demand 0, requesting in groups of 5, and verify the element order.
7. Compare a subscriber that manually controls demand with `buffer(5).concatMap(...)`.

As you work through them, answer these questions:

- Why does calling `subscribe()` not mean the publisher is allowed to emit data indefinitely?
- Is demand counted by elements or by the number of `request` calls?
- What happens if the subscriber requests more elements than remain in the source?
- Why is batched demand not equivalent to database batch fetching?
- How does cancellation differ from `onComplete`?
- When processing a batch asynchronously, when is it safe to grant demand for the next batch?

The exercise is complete when the subscriber receives data only according to granted demand, handles an incomplete final batch, responds properly to errors and cancellation, and tests prove that behavior.
