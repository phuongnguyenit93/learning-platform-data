# BaseSubscriber and Controlling Data Demand

## Why Control Demand at the Subscriber?

In Reactive Streams, a subscriber not only receives data but also decides how much data it is ready to accept. After receiving a `Subscription` via `onSubscribe`, the subscriber calls `request(n)` to request up to `n` more elements or calls `cancel()` when it no longer needs data. This mechanism forms the foundation of backpressure: the consumer expresses its processing capacity, and the publisher must respect the requested demand.

In Project Reactor, the convenience `subscribe` overloads typically request unbounded demand. That approach works well for small pipelines, finite sources, or cases where the receiver can handle every element. When you need to control the element count step by step, in batches, or based on business conditions, Reactor provides `BaseSubscriber<T>` to implement subscriber behavior explicitly.

`BaseSubscriber` is a base class implementing a subscriber according to the Reactor API. You override lifecycle hooks such as `hookOnSubscribe`, `hookOnNext`, `hookOnError`, `hookOnComplete`, `hookOnCancel`, and `hookFinally`, and then call `request(n)` or `cancel()` at the appropriate times. This is useful when the subscriber must regulate data according to processing capacity, though it also requires understanding how demand accumulates and how intermediate operators forward requests.

## Subscription and Demand at the Subscriber Boundary

A subscription starts when the publisher calls `onSubscribe(subscription)`. From that point on, the subscriber can request data. `request(n)` takes a positive `long` integer; each `onNext` consumes one unit of finite demand. Request calls accumulate. If total demand exceeds the representable range of `long`, it is treated as `Long.MAX_VALUE`, meaning unbounded demand.

A publisher must not emit more `onNext` signals than the remaining demand. However, a publisher can emit fewer if the source has no data yet or terminates early. `onComplete` and `onError` are terminal signals and do not consume a unit of demand like `onNext`.

For example, if a subscriber calls `request(3)` and then `request(2)` before receiving all data, total demand is five elements. After each `onNext`, remaining demand decreases by one. A subscriber does not need to call `request(1)` for every element if it has already requested a sufficiently large batch; it only needs to replenish demand after processing part of a batch or when more consumption capacity becomes available.

Demand is measured at the boundary between publisher and subscriber. If a pipeline includes `filter`, `buffer`, `flatMap`, or `publishOn`, the number of elements requested from the source may differ from the number requested by the final subscriber. `BaseSubscriber` controls demand at its own subscription; intermediate operators can still adjust demand, prefetch, or buffer elements in queues.

## Basic Structure of BaseSubscriber

A custom subscriber typically needs to perform three tasks:

1. Initialize the initial demand in `hookOnSubscribe`.
2. Process each element in `hookOnNext`, then decide when to request more data.
3. Handle errors, completion, or cancellation in the corresponding lifecycle hooks.

The following example requests one element at a time and proactively stops after receiving the value `5`:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class StepSubscriber extends BaseSubscriber<Integer> {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        System.out.println("Subscribed, requesting first element");
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);

        if (value == 5) {
            cancel();
            return;
        }

        request(1);
    }

    @Override
    protected void hookOnComplete() {
        System.out.println("Source completed normally");
    }

    @Override
    protected void hookOnError(Throwable error) {
        System.err.println("Source encountered error: " + error.getMessage());
    }

    @Override
    protected void hookOnCancel() {
        System.out.println("Subscriber canceled receiving data");
    }
}

Flux.range(1, 10).subscribe(new StepSubscriber());
```

The subscriber requests only one element at a time. After processing a value less than `5`, it replenishes one unit of demand. When receiving `5`, it calls `cancel()` and requests no more. Because the subscription is canceled, the subscriber does not receive `onComplete` from the source; `hookOnCancel` is invoked to reflect the cancellation. If signals can be processed concurrently with cancellation, callbacks must be safe against race conditions.

In this example, `Flux.range` is a synchronous source that respects demand. When `request(1)` is called, the source can emit `onNext` directly on the thread calling request. Therefore, do not assume every request call always schedules an asynchronous task or that callbacks will arrive only after the request method returns.

## Requesting in Batches Instead of One by One

Requesting one element at a time gives fine-grained control but produces many `request` calls. For a subscriber that processes elements in groups, you can request in batches to reduce coordination overhead. The following example requests four elements initially, processes a full batch, and then replenishes four more elements:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

final class BatchSubscriber extends BaseSubscriber<Integer> {
    private static final int BATCH_SIZE = 4;
    private int receivedInBatch;

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(BATCH_SIZE);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        receivedInBatch++;

        if (receivedInBatch == BATCH_SIZE) {
            receivedInBatch = 0;
            request(BATCH_SIZE);
        }
    }

    @Override
    protected void hookOnError(Throwable error) {
        System.err.println("Stream processing error: " + error.getMessage());
    }

    @Override
    protected void hookOnComplete() {
        System.out.println("All data received");
    }

    @Override
    protected void hookFinally(SignalType signalType) {
        System.out.println("Subscription terminated: " + signalType);
    }

    private void process(Integer value) {
        System.out.println("Processing: " + value);
    }
}

Flux.range(1, 10).subscribe(new BatchSubscriber());
```

Here, demand is replenished after every four processed elements. The source has only ten elements, so the final group has two elements; the source then completes without needing another full batch. A subscriber must not assume every batch will be full, because the source can complete or error mid-batch.

If processing each element takes a long time, requesting the next batch only after finishing the current batch limits how much additional data the subscriber receives. However, the example above processes synchronously right inside `hookOnNext`. If processing needs to call an asynchronous API, express that operation inside the same pipeline with `flatMap` and bounded concurrency; do not call `subscribe()` nested inside the hook to spawn a separate flow detached from the managed subscription.

## Lifecycle Hooks to Know

| Hook | When Invoked | Suitable Work |
|---|---|---|
| `hookOnSubscribe(Subscription)` | When the subscriber receives the subscription | Set initial demand or cancel immediately if no data is needed |
| `hookOnNext(T)` | When an element arrives according to demand | Process the element and replenish demand when appropriate |
| `hookOnError(Throwable)` | When the publisher terminates due to error | Log error, update state, or release subscriber-specific state |
| `hookOnComplete()` | When the publisher completes normally | Finalize aggregate work or signal completion |
| `hookOnCancel()` | When this `BaseSubscriber` cancels the subscription, e.g. via `cancel()` or `dispose()` | React to cancellation initiated by this subscriber |
| `hookFinally(SignalType)` | After the subscription terminates via complete, error, or cancel | Common cleanup, record metrics, and record termination type |

`hookOnCancel` pertains only to cancellation. `hookFinally` is suitable when a single cleanup point is needed for all termination kinds; the `SignalType` parameter indicates whether termination was `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. If both `hookOnCancel` and `hookFinally` release a resource, the cleanup operation must be idempotent to avoid double release.

`BaseSubscriber`'s default behavior requests unbounded demand in the default subscribe hook. When you override `hookOnSubscribe`, you are responsible for calling `request(n)` or `requestUnbounded()` if you want to receive data. If no demand is issued, the source will not emit `onNext` to the subscriber; it can still send terminal signals such as error or completion depending on source state.

## Switching to Unbounded Demand

Sometimes tight control is needed initially, but after a certain condition the subscriber can accept all remaining data. `requestUnbounded()` expresses unbounded demand, equivalent to requesting `Long.MAX_VALUE`:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class WarmupSubscriber extends BaseSubscriber<Integer> {
    private int inspected;

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(3);
    }

    @Override
    protected void hookOnNext(Integer value) {
        inspected++;
        System.out.println("Inspecting: " + value);

        if (inspected == 3) {
            requestUnbounded();
        } else {
            request(1);
        }
    }
}

Flux.range(1, 20).subscribe(new WarmupSubscriber());
```

The subscriber inspects the first three elements under finite demand, then switches to receiving the rest without calling request in batches. Use this approach only when the receiver can genuinely handle the remaining data volume and the source has a reasonable bound. `requestUnbounded()` removes the demand limit at this subscriber; it does not make an infinite source complete or bound the memory of accumulating operators.

## Controlling Cancellation from BaseSubscriber

`BaseSubscriber` provides `cancel()` to cancel the current subscription. It can be called inside a hook when enough data has been received, when a business condition no longer holds, or when the subscriber can no longer continue processing. Cancellation propagates backward through operators to the source publisher.

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class ThresholdSubscriber extends BaseSubscriber<Integer> {
    private final int threshold;

    ThresholdSubscriber(int threshold) {
        this.threshold = threshold;
    }

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
        if (value >= threshold) {
            cancel();
        } else {
            request(1);
        }
    }
}

Flux.range(1, 100).subscribe(new ThresholdSubscriber(7));
```

Upon receiving a value reaching the threshold, the subscriber cancels the source and requests no more. This can stop further reading or emission. However, cancellation is only a request to stop the subscription; an in-flight I/O operation in an external library may not stop immediately if the adapter does not bind cancellation to an actual cancellation API.

If a source owns listeners, timers, cursors, or connections, the source must tie cleanup to the subscription lifecycle. For sources created with `Flux.create`, you can use `FluxSink.onCancel` or `onDispose`; for synchronous or asynchronous resources, consider `using` or `usingWhen`. `BaseSubscriber.cancel()` does not automatically close external resources if the publisher does not provide that cleanup behavior.

## BaseSubscriber Does Not Replace Throttling Operators

`BaseSubscriber` controls demand at the subscriber boundary. In a pipeline with intermediate operators, demand can be forwarded or adjusted. For instance, `filter` may request additional upstream elements to compensate for filtered-out items; `buffer(10)` needs multiple source elements to emit one list element; `publishOn` can prefetch and hold elements in a queue.

```java
import java.util.List;
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 100)
    .filter(number -> number % 10 == 0)
    .buffer(2)
    .doOnRequest(n -> System.out.println("Demand at this point: " + n))
    .subscribe(new BaseSubscriber<List<Integer>>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1); // Request one batch.
        }

        @Override
        protected void hookOnNext(List<Integer> batch) {
            System.out.println("Batch: " + batch);
            request(1);
        }
    });
```

In this example, the subscriber requests elements of type `List<Integer>` at the end of the pipeline, one batch at a time. `buffer(2)` needs two filtered numbers to form one list; `filter` may have to inspect many more source numbers to find two multiples of ten. The demand emitted by the subscriber is not the number of initial source elements that must be read.

`limitRate(n)` can shape request batches forwarded upstream; `onBackpressureBuffer`, `onBackpressureDrop`, and related operators define policies when the source cannot pause emissions according to demand. These operators solve different aspects. `BaseSubscriber` states how much the receiver wants; throttling or buffering operators decide how demand coordinates with sources and queues.

## Hot Sources and Limits of Request

With backpressure-capable cold sources like `Flux.range`, the publisher can emit on demand. With hot sources or external callback APIs, events can occur independently of the rate at which the subscriber requests. When the adapter cannot pause the source, merely lowering subscriber demand is insufficient to prevent data from arriving.

In that case, you must choose an overflow strategy when creating the source, such as `Flux.create` with `BUFFER`, `DROP`, `LATEST`, or `ERROR`, depending on data semantics. Each strategy has trade-offs:

- `BUFFER` holds events waiting to be processed, but requires bounds and memory monitoring; an unbounded queue can grow indefinitely.
- `DROP` discards events when downstream cannot receive yet; suitable when dropped events are acceptable.
- `LATEST` keeps the latest value, useful for continuously updated state where older values no longer matter.
- `ERROR` signals an error when forwarding cannot follow the policy; suitable when data loss is unacceptable and failures must be handled explicitly.

Do not assume `request(1)` forces a message broker or event listener to emit exactly one event. Source-level throttling capability depends on the adapter API and external protocol. Check whether the client supports pause/resume, bounded prefetch, acknowledgements, or its own backpressure mechanism.

## BaseSubscriber Is an Object for One Subscription

Each `BaseSubscriber` should be newly instantiated for a single subscription. Do not reuse the same instance across multiple publishers or multiple independent subscriptions. This class holds the current subscription state; when subscribed a second time, the previous subscription may be canceled to prevent one subscriber from receiving signals from multiple sources simultaneously.

For example, create a new subscriber for each subscribe call:

```java
Flux<Integer> source = Flux.range(1, 5);

source.subscribe(new StepSubscriber());
source.subscribe(new StepSubscriber());
```

The two instances have separate demand and lifecycles. Sharing a single subscriber object can cause batch counters, cancellation conditions, and subscriptions to interfere with one another. When you need to share a single execution across multiple receivers, use multicasting mechanisms like `share()` or `publish()` instead of reusing a `BaseSubscriber`.

## Common Mistakes When Controlling Demand

- **Overriding `hookOnSubscribe` and forgetting to call `request`:** with no demand, the subscriber receives no `onNext`. Request an initial amount or intentionally call `requestUnbounded()`.
- **Calling `request(0)` or a negative number:** violates the Reactive Streams contract. Only request positive numbers.
- **Requesting more before finishing the current batch:** demand accumulates, which can cause more elements than expected to be sent to the subscriber.
- **Assuming subscriber request equals the number of source elements read:** `filter`, `buffer`, `flatMap`, and `publishOn` operators can alter the demand relationship.
- **Using small requests to control a hot source without backpressure support:** the source can still emit; an overflow policy or adapter-level pause/resume mechanism is needed.
- **Performing blocking I/O directly in `hookOnNext`:** the callback holds the signal-emitting thread and can slow or stall the pipeline. Use an asynchronous publisher and bounded concurrency for I/O work.
- **Calling `subscribe()` nested inside a hook:** creates a detached subscription, making it hard to coordinate errors, demand, and cancellation. Compose publishers with operators inside the same pipeline.
- **Reusing a single BaseSubscriber across multiple sources:** subscription state and counters can be overwritten. Create a separate instance per subscription.
- **Treating cancellation as normal completion:** `cancel()` does not emit `onComplete`; use `hookOnCancel` or `hookFinally` for lifecycle handling.

## Choosing the Right Demand Level

When implementing a custom subscriber, start from the actual processing capacity of the receiver. If each element needs immediate processing and has low cost, request one element at a time or a small batch. If processing in batches, choose a batch size aligned with storage API and memory limits. If work is performed asynchronously, bound the number of in-flight tasks using operators like `flatMap` rather than continuously increasing demand.

Monitor demand at boundaries with `doOnRequest`, while observing queued elements, prefetch, buffers, and processing time. Verify behavior when the source completes early, emits an error, is canceled, or emits faster than consumption capacity. For hot sources, verify the overflow policy and stopping mechanism at the adapter layer.

`BaseSubscriber` turns consumption capacity into concrete requests. Used properly, a subscriber can receive element by element or batch by batch, proactively stop once it has enough data, and coordinate better with the source. Combined with an understanding of intermediate operators, backpressure, and resource lifecycles, a Reactor application controls the amount of active work while upholding the Reactive Streams contract.
