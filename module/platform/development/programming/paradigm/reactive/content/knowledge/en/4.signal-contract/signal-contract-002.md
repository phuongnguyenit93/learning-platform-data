# Terminal Signals and Prohibition of Post-Termination Emission

In Reactive Streams, a Publisher emits data elements via `onNext(value)` and terminates a subscription with one of two signals: `onComplete()` or `onError(error)`. These two signals mark the final boundary of the stream. Once a terminal signal has been emitted, the Publisher must not emit any further data elements or another terminal signal on the same subscription.

This rule allows the Subscriber to know exactly when it can stop waiting for data, release resources, and move on to the next step. It also prevents a stream from entering an ambiguous state—such as reporting completion and then emitting additional results afterward.

## 1. The two terminal signals of a subscription

A subscription can terminate in two ways:

- **Normal completion — `onComplete()`:** The Publisher has finished emitting all expected data elements.
- **Error termination — `onError(Throwable error)`:** The Publisher cannot continue the stream because of an error.

Both are lifecycle signals, not data elements of type `T`. They are sent from the Publisher to the Subscriber and do not consume demand requested via `request(n)`.

For example, a stream that emits three order IDs and then completes:

~~~java
Flux<String> orderIds = Flux.just("ORD-101", "ORD-102", "ORD-103");
~~~

When a Subscriber subscribes and requests enough data, the Publisher emits `onNext` three times, followed by one `onComplete`. If the source finishes earlier than the number of elements the Subscriber requested, the Publisher can still emit `onComplete` right after the last element. The completion signal does not have to wait for the Subscriber to exhaust all demand.

Another source may terminate with an error:

~~~java
Flux<String> orderIds = Flux.concat(
    Flux.just("ORD-101", "ORD-102"),
    Flux.error(new IllegalStateException("Cannot read next order"))
);
~~~

The Subscriber receives two data elements, then receives `onError`. For this subscription, the Publisher must not emit any further `onNext` after the error.

## 2. Lifecycle: from active to terminated

The lifecycle of a subscription can be modeled with the following states:

~~~mermaid
stateDiagram-v2
    [*] --> Active: onSubscribe
    Active --> Active: onNext(value)
    Active --> Completed: onComplete()
    Active --> Failed: onError(error)
    Active --> Cancelled: cancel()
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

While in the active state, the Publisher may emit data elements according to demand. The subscription leaves the active state when one of three situations occurs:

- The Publisher completes normally.
- The Publisher terminates with an error.
- The Subscriber requests cancellation via `cancel()`.

The first two states are communicated to the Subscriber via terminal signals. Cancelling a subscription is a control operation from the Subscriber; it does not produce an `onCancelled()` callback and does not require the Publisher to send `onComplete()` as confirmation.

Once `onComplete()` or `onError()` has been emitted, the subscription is considered terminated. It cannot return to the active state by calling `request()` again. If the application needs to run a new stream, it must create a new subscription or subscribe to another Publisher.

## 3. Rules prohibiting signals after termination

Reactive Streams requires a Publisher to follow these termination rules:

1. A subscription may terminate with at most one `onComplete()` or `onError()` signal.
2. After a terminal signal, the Publisher must not emit any more `onNext`, `onError`, or `onComplete` on that subscription.
3. If the Publisher terminates normally, it must signal `onComplete()`.
4. If the Publisher terminates due to an error, it must signal `onError(error)`.
5. `onNext`, `onError`, and `onComplete` signals must be emitted serially, without overlapping in a way that violates the contract.
6. After a subscription is cancelled, the Publisher must stop emitting signals to the Subscriber. Stopping at the source may take time to finish if work or signals are already in flight.

You can see the terminal rule through a valid signal sequence:

~~~text
onSubscribe(subscription)
onNext(value1)
onNext(value2)
onComplete()
~~~

The following sequence is invalid:

~~~text
onSubscribe(subscription)
onNext(value1)
onComplete()
onNext(value2)       // Must not emit after onComplete
onError(error)       // Must not emit a second terminal signal
~~~

Similarly, after `onError(error)`, no further `onNext` or `onComplete` may be emitted. A Publisher must not use `onComplete()` as a secondary signal after an error; the error is already the sole terminal signal for that subscription.

These rules apply per subscription. A single Publisher can serve multiple independent Subscribers; the termination of one subscription does not mean all other subscriptions to that Publisher have terminated.

## 4. Terminal signals do not depend on demand

`request(n)` controls the number of data elements that the Subscriber allows the Publisher to emit. Demand only counts `onNext(value)` calls, not `onSubscribe`, `onError`, or `onComplete`.

For example, a Subscriber requests five elements, but the source only has two elements:

~~~java
Flux<Integer> source = Flux.just(10, 20);

source.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(5);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
    }

    @Override
    protected void hookOnComplete() {
        log.info("Source finished emitting data");
    }
});
~~~

The Publisher emits only `10` and `20`, then emits `onComplete()`. The remaining three elements are not needed to complete. A terminal signal can pass through even when demand has not been fully consumed.

An empty source can also complete without emitting any elements:

~~~java
Mono<String> optionalName = Mono.empty();
Flux<Integer> noEvents = Flux.empty();
~~~

When subscribed to, these Publishers emit `onComplete()` without emitting `onNext`. This is valid behavior and is commonly used to represent an operation that produced no data but completed normally.

Conversely, a Publisher can emit `onError()` without emitting any data elements:

~~~java
Mono<Order> failedOrder =
    Mono.error(new IllegalArgumentException("Invalid order ID"));
~~~

Therefore, you should not infer that a subscription must emit at least one data element before it can terminate.

## 5. Cancelling a subscription vs. terminating with a signal

`cancel()` is called by the Subscriber on the Subscription to indicate that it no longer wants to receive data. The Publisher must stop emitting signals to that Subscriber and release any releasable resources.

However, cancellation differs from a terminal signal:

| Behavior | Who initiates? | What signal does the Subscriber receive? | Is `onComplete()` required? |
|---|---|---|---|
| Normal completion | Publisher | `onComplete()` | This is the completion signal itself. |
| Error termination | Publisher | `onError(error)` | No. |
| Subscription cancellation | Subscriber | No dedicated cancellation confirmation callback | No. |

Subscription cancellation is cooperative. If an I/O operation has already been dispatched to a driver or external system, calling `cancel()` does not guarantee that all physical work stops immediately. The source layer needs to support cancellation in order to stop work and reclaim resources effectively.

Cancellation can also race with a signal being emitted. A signal that started before the Publisher finished processing the cancellation request may already be on its way to the Subscriber. The contract requires the Publisher to eventually stop emitting; the application should not rely on the assumption that every underlying layer stops synchronously at the exact instant `cancel()` is called.

For example, the `take(2)` operator lets downstream receive only two elements. Once that count is reached, it cancels the upstream subscription and completes the downstream stream:

~~~java
Flux<Integer> firstTwo = Flux.range(1, 100)
    .doOnCancel(() -> log.info("Upstream received cancel request"))
    .take(2);

StepVerifier.create(firstTwo)
    .expectNext(1, 2)
    .verifyComplete();
~~~

Here there are two distinct events: upstream receives cancellation because `take(2)` needs no more data; downstream receives `onComplete()` because the Publisher created by `take` has completed after two elements. You should not interpret upstream cancellation as upstream having emitted `onComplete()`.

## 6. Error handling does not revive a terminated subscription

When a Publisher emits `onError`, that upstream subscription has terminated. In Project Reactor, operators like `onErrorResume` can replace the error branch with a fallback Publisher so downstream continues receiving data.

~~~java
Flux<String> result = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IllegalStateException("Source encountered an error"))
    )
    .onErrorResume(error -> Flux.just("FALLBACK"));

StepVerifier.create(result)
    .expectNext("A", "B", "FALLBACK")
    .verifyComplete();
~~~

Downstream receives `A`, `B`, then `FALLBACK`, and completes normally. This does not mean the original Publisher emitted data after `onError`. When the error occurred, the original source branch terminated; `onErrorResume` subscribes to or uses the fallback Publisher and appends the results of that branch to the downstream stream.

Similarly, `onErrorReturn` turns an error into a fallback value:

~~~java
Mono<String> displayName = loadName()
    .onErrorReturn("Could not load name");
~~~

If the source needs to be retried, `retry` also creates a new subscription to the source Publisher. It does not erase the error signal that occurred on the old subscription or resume the old subscription from the failure point.

~~~java
Mono<Order> order = loadOrder(orderId)
    .retry(2);
~~~

Each retry attempt is a new subscription. If all attempts fail, the final error is propagated downstream via `onError`, unless a subsequent operator handles the error.

The key point is that error recovery operators build a new downstream stream or switch to an alternate processing branch. They do not allow a Publisher to violate the terminal rule on the original subscription.

## 7. Representing termination cases in Reactor

Project Reactor has Publishers that directly express different lifecycle outcomes:

| Publisher | Data elements | Terminal signal |
|---|---|---|
| `Flux.just("A", "B")` | `A`, `B` | `onComplete()` |
| `Flux.empty()` | None | `onComplete()` |
| `Mono.empty()` | None | `onComplete()` |
| `Mono.error(error)` | None | `onError(error)` |
| `Flux.concat(Flux.just("A"), Flux.error(error))` | `A` | `onError(error)` |

You can observe these cases using `doFinally`:

~~~java
Flux<String> source = Flux.just("A", "B")
    .doFinally(signalType ->
        log.info("Subscription ended: {}", signalType)
    );
~~~

`doFinally` is invoked when the subscription ends due to completion, error, or cancellation. The `SignalType` parameter distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. This is a lifecycle observation hook; it does not change the terminal signal sent to the Subscriber.

Several other useful operators:

- `doOnComplete` observes normal completion.
- `doOnError` observes an error.
- `doOnCancel` observes a cancellation request.
- `onErrorResume` switches to a fallback Publisher on error.
- `retry` re-subscribes to the source Publisher according to a retry policy.
- `take(n)` limits the number of elements downstream receives and can cancel upstream once enough elements are received.

When reading logs, distinguish which hook observes upstream termination and which hook observes downstream termination. An error-recovery operator can cause upstream to terminate with an error while downstream completes normally after receiving the fallback Publisher.

## 8. Testing the termination contract with StepVerifier

`StepVerifier` lets you verify element ordering and terminal signals without running a full application.

Testing normal completion:

~~~java
@Test
void streamCompletesAfterTwoElements() {
    StepVerifier.create(Flux.just("A", "B"))
        .expectNext("A")
        .expectNext("B")
        .verifyComplete();
}
~~~

`verifyComplete()` requires the Publisher to emit `onComplete()` after the declared elements. If the Publisher emits an error or does not terminate within the test timeout, the test fails.

Testing error termination:

~~~java
@Test
void streamTerminatesWithError() {
    RuntimeException expected =
        new IllegalStateException("Cannot read source");

    StepVerifier.create(
            Flux.concat(Flux.just("A"), Flux.error(expected))
        )
        .expectNext("A")
        .expectErrorMatches(error -> error == expected)
        .verify();
}
~~~

This test verifies that `A` is emitted first and the subscription ends with the expected error. There is no `expectNext` step after `expectError`, because no data element is allowed after a terminal signal.

Testing subscription cancellation:

~~~java
@Test
void cancellingSubscriptionStopsReceivingMoreData() {
    StepVerifier.create(Flux.interval(Duration.ofMillis(100)))
        .expectNext(0L)
        .thenCancel()
        .verify();
}
~~~

In this case, `thenCancel()` tells StepVerifier to cancel the subscription. The Publisher does not need to emit `onComplete()` to confirm cancellation. When testing asynchronous sources, you can use virtual time to avoid waiting on real wall-clock time.

In addition, you should test the following scenarios:

- An empty Publisher emits `onComplete()` without `onNext`.
- A Publisher that fails immediately emits `onError()` without `onNext`.
- A Publisher that emits some elements and then fails emits no further elements after the error.
- `onErrorResume` produces fallback results downstream and terminates according to the fallback Publisher.
- `retry` performs new subscriptions up to the configured retry count.
- When `take(n)` receives enough elements, upstream receives cancellation and downstream completes.

## 9. How to diagnose terminal contract violations

If logs show an element emitted after `onComplete()` or `onError()`, inspect custom Publishers, callback adapters, and synchronization across threads. A hand-written Publisher may emit a terminal signal prematurely, emit signals concurrently, or continue calling the Subscriber after the subscription has already ended.

If a Subscriber receives two terminal signals on the same subscription, look for an error branch and a completion branch emitting simultaneously. For example, one callback might call `onError` while another calls `onComplete` without serialization or shared terminal state.

If logs only record `cancel()` without `onComplete()`, that is usually normal behavior. Cancellation is a request to stop receiving data; it is not a terminal callback sent to the Subscriber.

A useful way to read logs is to group signals per subscription:

~~~text
onSubscribe
request(2)
onNext(A)
onNext(B)
onComplete
~~~

If you see `onNext(C)` after `onComplete`, the Publisher has violated the contract. If you see `cancel` without a terminal callback, verify whether the source layer actually stopped its work and released resources, rather than waiting for an optional `onComplete` that is not required.

In Java applications, respecting terminal boundaries gives `Mono` and `Flux` pipelines a clear lifecycle, prevents late data emissions, ensures timely resource management, and provides consistent error handling. This is a foundational requirement for building reliable asynchronous streams with Reactive Streams and Project Reactor.
