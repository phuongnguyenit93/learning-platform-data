# Subscription: Requesting Data with request and Canceling with cancel

## Subscription Coordinates Data Reception

In Reactive Streams, a `Publisher` emits data and a `Subscriber` receives data through a contract called `Subscription`. When a subscriber subscribes to a publisher, the publisher calls `onSubscribe(subscription)` to hand the subscriber a control handle. From there, the subscriber can request more elements with `request(n)` or stop receiving with `cancel()`.

`Subscription` addresses two core needs:

- **Throttling demand:** the subscriber tells the publisher how many elements it can accept. The publisher must not emit `onNext` beyond the requested demand.
- **Canceling consumption:** the subscriber notifies that it is no longer interested in subsequent data. The publisher must stop emitting for that subscription and release associated resources when possible.

This is the foundational mechanism of backpressure in Reactive Streams. A subscriber can request data in chunks matching its processing capacity, rather than receiving an unbounded amount of data by default. `request` and `cancel` are two distinct operations: one adds demand, while the other ends data reception.

## Lifecycle of a Subscription

A subscription typically goes through the following steps:

1. The subscriber calls `publisher.subscribe(subscriber)` to register.
2. The publisher calls `subscriber.onSubscribe(subscription)` and provides the subscription object.
3. The subscriber calls `subscription.request(n)` with a positive `n` to request elements, or calls `subscription.cancel()` if it does not want to continue.
4. The publisher emits at most the number of elements matching demand via `onNext(value)`. When more data is needed, the subscriber can call `request(n)` again.
5. If the stream ends naturally, the publisher emits one of the two terminal signals: `onComplete()` or `onError(error)`. If the subscriber cancels first, the subscription ends via cancellation and does not need to emit `onComplete()` to the subscriber.

`onSubscribe` is called before data signals or terminal signals. Each subscription creates its own Subscription; the demand and cancellation state of one subscriber do not automatically apply to another subscriber. A publisher may serve multiple subscriptions, though the sharing or source re-execution policy depends on how the publisher is built.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(value 1)
    P-->>S: onNext(value 2)
    S->>P: request(2)
    P-->>S: onNext(value 3)
    P-->>S: onNext(value 4)
    P-->>S: onComplete() or onError(error)
```

The diagram shows a finite stream. The publisher may emit fewer elements than requested if the source currently has no more data; remaining demand can still be used when data appears or the source continues emitting.

## request(n): Declaring How Much Data Can Be Accepted

`request(n)` informs that the subscriber is ready to receive at most `n` additional elements; parameter `n` has type `long` and must be a positive integer. Passing `0` or a negative number violates the Reactive Streams contract; the publisher must terminate the subscription with an error signal, typically `IllegalArgumentException`.

Demand is cumulative. If the subscriber calls `request(3)` and then `request(2)` before all demand is fulfilled, the total added demand is five elements. When the publisher emits an `onNext`, the remaining finite demand decreases by one. If adding demand overflows `long`, demand is treated as `Long.MAX_VALUE`. A publisher may emit fewer than demand, but must not emit more than the requested number of elements.

For example, a subscriber can request two initial elements, process them, and then request the next two elements. With Reactor, `BaseSubscriber` helps control demand explicitly:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    private int receivedInBatch;

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(2); // Request only the first two elements.
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Processed: " + value);
        receivedInBatch++;

        if (receivedInBatch == 2) {
            receivedInBatch = 0;
            request(2); // Replenish demand after every group of two elements.
        }
    }

    @Override
    protected void hookOnComplete() {
        System.out.println("Received all data");
    }
});
```

With a synchronous `Flux.range` source, calling `request` can cause the publisher to emit elements right inside that call. Therefore, you should not assume `request` always schedules an asynchronous task or always returns before `onNext` occurs. A subscriber should keep signal handling brief and avoid performing blocking work inside callbacks.

### Finite Demand and Unbounded Demand

A subscriber may request a finite amount multiple times, or request `Long.MAX_VALUE` to indicate unbounded demand. When demand is `Long.MAX_VALUE`, the publisher can emit continuously without waiting for the subscriber to request more. Reactive libraries often use this value for convenience `subscribe` overloads when the caller does not specify a demand strategy.

In Reactor, consumer-accepting `subscribe` forms typically make an unbounded request. This usage is simple for finite streams or when the receiver has enough capacity for all elements, but it does not express a concrete consumption limit. If you need to control data volume, use `BaseSubscriber` or a custom subscriber to decide when to call `request(n)`.

Demand is not a number of elements the publisher is forced to emit immediately. It is the permitted emission limit. A source can emit slowly, emit fewer than requested, or complete before exhausting demand. Terminal signals `onComplete` and `onError` do not wait for `onNext` demand.

## cancel(): Stopping Data Reception

`cancel()` notifies that the subscriber no longer wants to receive elements from the current subscription. Upon receiving a cancellation request, the publisher must stop emitting signals for that subscription in a timely manner and should release associated resources, such as canceling an active query, closing a cursor, detaching listeners, or unsubscribing from a message source when possible.

Cancellation has characteristics to keep in mind:

- Calling `cancel()` multiple times does not change its meaning; cancellation must be idempotent.
- A subscriber can cancel even before requesting data or while waiting for data.
- Cancellation is not equivalent to successful completion. The publisher does not need to send `onComplete()` after the subscriber has canceled.
- Cancellation is a request to stop emitting data for the subscription; it does not automatically undo side effects that have already happened or guarantee an external task stops instantaneously.
- If a signal is being processed concurrently with cancellation, the application needs to design callbacks safely for race conditions and not rely on all running work being retracted immediately.

With Reactor's `subscribe` overloads, the return value is a `Disposable`. Calling `dispose()` on this object requests cancellation of the subscription:

```java
import java.time.Duration;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

Disposable subscription = Flux.interval(Duration.ofMillis(250))
    .subscribe(tick -> System.out.println("Tick: " + tick));

// When the component owning the stream no longer needs data:
subscription.dispose();
```

In real applications, the component creating the subscription should retain this handle and call `dispose()` when its lifecycle ends, such as when a session closes or a user leaves a screen. Avoid creating unmanaged subscriptions if the source can emit indefinitely or hold long-lived resources.

### Upstream Cancellation Is Not Necessarily Downstream Completion

An operator can cancel an upstream subscription while still sending a normal completion signal downstream. For example, `take(3)` only needs the first three elements, so after receiving three elements, it cancels the upstream source and signals completion to the downstream subscriber:

```java
import reactor.core.publisher.Flux;

Flux.range(1, 100)
    .doFinally(signal -> System.out.println("Source finished: " + signal))
    .take(3)
    .subscribe(
        value -> System.out.println("Received: " + value),
        error -> System.err.println("Error: " + error.getMessage()),
        () -> System.out.println("Received all three elements")
    );
```

The `take(3)` operator cancels reception from the source after three elements. `doFinally` placed before `take` observes cancellation on the upstream side, whereas the downstream subscriber receives `onComplete` because `take` satisfied its limit. This example shows that cancellation and completion signals have different meanings at different positions in the graph.

## Subscription and Backpressure in a Pipeline

In a pipeline with multiple operators, each internal publisher–subscriber boundary participates in coordinating demand. The final subscriber requests data; intermediate operators forward or adjust demand toward the upstream source. Consequently, a downstream request is not necessarily translated into the exact same number of upstream requests.

Some operators need to prefetch data or hold data in a buffer to do their work. For instance, context-switching operators like `publishOn` may use an internal queue and prefetching mechanism. Grouping, sorting, or combining operators may also need to hold elements in memory. These operators may issue upstream requests in batches to maintain throughput while still honoring the demand contract across boundaries.

```mermaid
flowchart LR
    S["Final Subscriber"] -->|request(n)| O["Operator / queue"]
    O -->|adjusted request or prefetch| P["Source Publisher"]
    P -->|onNext| O
    O -->|onNext per downstream demand| S
    S -->|cancel| O
    O -->|cancel upstream| P
```

Therefore, backpressure does not mean the entire pipeline uses no memory or cannot be overloaded. You need to understand which operators buffer data, prefetch sizes, buffer limits, and full-buffer policies. A subscriber with low demand can still sit behind an operator holding data in a queue; pipeline configuration must account for total queued data across boundaries.

Reactor provides `limitRate` to regulate how demand is propagated upstream in smaller batches. Example:

```java
import reactor.core.publisher.Flux;

Flux.range(1, 1_000)
    .limitRate(32)
    .map(number -> "record-" + number)
    .subscribe(System.out::println);
```

`limitRate(32)` regulates upstream data requests into batches with a high-tide mark of 32 elements. It does not cap the stream's total elements at 32; the source can still emit all 1,000 elements if downstream keeps requesting. To cap the total number of elements, use an operator like `take(32)`. The two operations serve different purposes: `limitRate` throttles demand in batches, whereas `take` limits the number of forwarded elements.

## Observing Termination and Cancellation States

When analyzing subscription lifecycles, distinguish three cases:

| Case | Observed Signal | Meaning |
|---|---|---|
| Normal completion | `onComplete` | Source ended without error |
| Error termination | `onError(error)` | Pipeline ended due to an unrecovered error |
| Canceled | `cancel()` upstream; Reactor can observe with `doOnCancel` or `doFinally` with `SignalType.CANCEL` | Subscriber or operator no longer requests data |

`doOnComplete` only observes normal completion; `doOnError` observes errors; `doOnCancel` observes cancellation requests. `doFinally` is useful when cleanup must run for every termination type because it receives the final signal type. Do not use `onComplete` to infer that a subscriber canceled, or use `cancel` as a way to represent a business error.

Example recording all three states:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<Integer> pipeline = Flux.range(1, 10)
    .doOnComplete(() -> System.out.println("Source completed normally"))
    .doOnError(error -> System.err.println("Source encountered error: " + error))
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            System.out.println("Subscription was canceled");
        }
    });

pipeline.subscribe();
```

In an application, you can add `doFinally` to release resources owned by the pipeline. For external resources like connections, cursors, or requests to other services, ensure the source adapter actually ties cancellation to the corresponding stop or release operation.

## Common Design Mistakes

- **Not requesting data after `onSubscribe`:** the subscriber generates no demand and thus receives no `onNext`. With `BaseSubscriber`, if you override `hookOnSubscribe`, proactively call `request(n)` when ready to start receiving.
- **Non-positive request:** `request(0)` or `request(-1)` violates the contract. Only request a positive integer.
- **Unbounded request without considering load:** `Long.MAX_VALUE` is convenient but can force the receiver to process a large volume of data rapidly. Choose a demand strategy matching consumption capacity.
- **Forgetting to cancel long-lived sources:** subscriptions to infinite event sources can hold listeners, timers, or resources beyond the owning component's lifecycle. Store and manage cancellation handles.
- **Treating cancel as rollback:** cancellation does not reverse already executed side effects and does not guarantee an external I/O operation stops instantaneously.
- **Confusing upstream cancellation with whole-pipeline completion:** operators like `take` can cancel an upstream source and then proactively emit `onComplete` downstream.
- **Assuming demand passes unchanged through every operator:** operators may prefetch or buffer. Examine queue limits and throttling policies at each step.

## Usage Principles in Java Applications

When building a subscriber or Reactor pipeline, clearly identify who owns the subscription, how many elements the subscriber can handle concurrently, and under what conditions the stream is no longer needed. Use `request(n)` to express consumption capacity, replenish demand after processing data, and call `cancel()` or `dispose()` when the work lifecycle ends. Inspect operators with buffers or prefetching to avoid unexpected data buildup.

For simple pipelines, convenience `subscribe` overloads keep code concise and typically make unbounded requests. For long-lived sources, heavy load, or resource-control requirements, manage demand and subscription lifecycle explicitly. Designing the two operations `request` and `cancel` properly helps the system match emission rates to consumption capacity, stop unneeded work, and run more stably when processing asynchronous event streams.
