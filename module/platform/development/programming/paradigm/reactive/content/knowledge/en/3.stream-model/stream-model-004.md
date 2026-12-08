# Finite, Infinite, Empty, and Non-Terminating Streams

In **REACTIVE_PROGRAMMING**, the stream model helps describe data emitted over time, how a `Publisher` terminates, and how a consumer controls the subscription lifecycle. Reactive Streams provides the `Publisher–Subscriber` contract along with backpressure; Reactor implements those concepts via `Mono` and `Flux`. Therefore, when designing a pipeline, it is necessary to distinguish a source that will complete, a source that may emit forever, a source that completes without data, and a source that emits no signals at all.

These differences directly impact operator composition, handling absent results, resource bounds, and pipeline testing.

## 1. Signal lifecycle of a Publisher

After a Subscriber subscribes, the Publisher calls `onSubscribe` to provide a `Subscription`. Next, the Publisher can emit zero or more elements via `onNext`, and then terminate with exactly one terminal signal: `onComplete` or `onError`.

```text
onSubscribe
    |
    +---- onNext (0..n times) --+
    |                           |
    +---------------------------+
                                |
                    +-----------+-----------+
                    |                       |
                onComplete               onError
```

`onComplete` indicates the source finished emitting normally. `onError` indicates the source terminated due to an error. After either signal, the Publisher must not emit further `onNext` signals or another terminal signal for the same subscription. The Subscriber can call `request(n)` to request data and `cancel()` to unsubscribe before the source ends. Unsubscribing is a control signal from the Subscriber, not `onComplete`.

Streams can be classified based on element count and termination capability:

| Stream type | Data | Normal terminal signal | Reactor example |
|---|---|---|---|
| Finite | Finite number of elements, possibly 0 | `onComplete` after the last element | `Flux.range(1, 3)` |
| Infinite | Can continue emitting elements indefinitely | No natural completion point | `Flux.interval(...)` |
| Empty | Emits no `onNext` | Immediate `onComplete` | `Flux.empty()`, `Mono.empty()` |
| Non-terminating (`never`) | Emits no `onNext` | Emits neither `onComplete` nor `onError` | `Flux.never()`, `Mono.never()` |

An infinite source can still be cancelled or terminate due to an error. The word "infinite" describes that the source has no natural completion point in normal operation. `never` is a more specific case: the source emits no data and also emits no terminal signal.

## 2. Finite streams

A finite stream emits a definite number of elements and then completes. This is the common form when reading a list, query results, a page of data, or a bounded set of records.

```java
Flux<Integer> numbers = Flux.range(1, 3);

numbers.subscribe(
    value -> System.out.println("value = " + value),
    error -> System.err.println("error = " + error.getMessage()),
    () -> System.out.println("completed")
);
```

The output in order is `1`, `2`, `3`, followed by `completed`. `Flux.range(1, 3)` emits three elements and calls `onComplete`. A finite source can also emit zero elements; in that case it is simply an empty stream.

`Mono<T>` is also a finite Publisher with at most one element. It can emit one value and complete, or complete immediately without emitting a value. Thus, `Mono` is not synonymous with "guaranteed to have one result."

```java
Mono<String> found = Mono.just("Reactive Streams");
Mono<String> missing = Mono.empty();
```

Finite streams are suitable for transformations that need to know when completion occurs, such as `collectList`, `reduce`, or `then`. With a source that may not complete, operations that wait for the entire stream like `collectList` will not produce a result until a terminal signal is received.

## 3. Infinite streams

An infinite stream can continue emitting data without a natural completion point. Event sources, sensor data, broker messages, or periodic ticks typically have this shape.

```java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));

ticks.subscribe(tick -> System.out.println("tick = " + tick));
```

`Flux.interval` emits increasing `Long` values periodically. Without a limiting operation or unsubscribing, the subscription continues to exist and does not receive `onComplete` from this source.

When a consumer only needs a certain number of elements, the stream can be bounded using `take`:

```java
Flux<Long> firstFiveTicks = Flux.interval(Duration.ofSeconds(1))
    .take(5);
```

`take(5)` allows downstream to receive at most five elements. Once received, the operator completes downstream and cancels the upstream subscription so the source stops emitting data for that pipeline. Thus, an inherently infinite source can form a finite stream downstream of the operator.

Other operators such as `take(Duration)` or `takeUntil` can also bound reception time or conditions. Choose the condition that fits the business requirement: element-count limit, time limit, and stop condition carry different meanings.

Backpressure and stream bounding solve two different problems. Backpressure throttles how many elements downstream requests via `request(n)`; it does not automatically turn an infinite source into a finite source. For a pipeline to terminate, a termination condition is needed, such as `take`, a signal from the source, an error, or a subscription cancellation.

## 4. Empty streams

An empty stream emits no elements but completes normally. In Reactor, `Flux.empty()` and `Mono.empty()` represent this case.

```java
Mono<String> username = Mono.empty();

username
    .doOnNext(value -> System.out.println("username = " + value))
    .doOnSuccess(value -> System.out.println("lookup completed"))
    .subscribe();
```

No `onNext` is emitted, yet the Publisher still sends `onComplete`. For `Mono`, the `doOnSuccess` callback is invoked when the Mono completes successfully; the value passed to the callback is `null` if the Mono is empty. That does not mean Reactor emits a `null` element: Reactive Streams does not allow `null` as a data element.

An empty stream is useful when a query finds no record, a filter condition excludes all elements, or an asynchronous operation completes without needing to return data. When wanting to replace the empty case with a default value, `defaultIfEmpty` or `switchIfEmpty` can be used:

```java
Mono<String> displayName = Mono.<String>empty()
    .defaultIfEmpty("Guest");

Mono<String> profile = Mono.<String>empty()
    .switchIfEmpty(loadGuestProfile());
```

`defaultIfEmpty` emits a fallback value when the source completes with no elements. `switchIfEmpty` subscribes to a fallback Publisher in the same case. Both require the source to emit a completion signal to determine that the stream has no data.

Do not confuse an empty stream with `null`, an empty string, or an error stream. `Mono.empty()` is a valid Publisher whose result is "no elements"; `Mono.just("")` has one element which is an empty string; and `Mono.error(...)` terminates with `onError`.

## 5. Non-terminating streams (`never`)

A `never` stream emits no elements and also emits no terminal signal. In Reactor, this can be represented by `Mono.never()` or `Flux.never()`.

```java
Mono<String> pending = Mono.never();
```

After a Subscriber subscribes, the subscription remains open until cancelled or acted upon by an external component. No `onNext`, `onComplete`, or `onError` is emitted spontaneously. This is an important difference from `Mono.empty()`, which completes immediately.

Because `never` does not complete, empty-replacement operators are not triggered:

```java
Mono<String> result = Mono.<String>never()
    .switchIfEmpty(Mono.just("Fallback value"));
```

`result` does not emit the fallback value. `switchIfEmpty` is waiting for `onComplete` to confirm the source is empty, but `never` never sends that signal. Similarly, `collectList`, `then`, and completion-waiting operations do not produce a result on their own from a `never` source.

In real applications, `never` is often useful for modeling a source that has not yet emitted signals or for testing pipeline behavior in the absence of input signals. If used in business flows, a clear lifecycle management mechanism is needed, such as `timeout` to signal an error when waiting too long or `takeUntil` to stop on an external condition. Otherwise, resources attached to the subscription may be held longer than expected.

## 6. Distinguishing commonly confused cases

| Case | Has `onNext`? | Has terminal signal? | Does `switchIfEmpty` run? |
|---|---:|---|---:|
| `Flux.range(1, 3)` | Yes | `onComplete` after three elements | No |
| `Flux.empty()` | No | Immediate `onComplete` | Yes |
| `Flux.never()` | No | No | No |
| `Flux.error(error)` | No | `onError` | No |
| `Flux.interval(...).take(3)` | Yes | `onComplete` after three elements | No |

Two questions help determine the exact behavior: does the source emit elements, and does the source send a terminal signal? Merely seeing "no data yet" is not enough to conclude the source is empty. The source may be waiting, may emit data in the future, or may have already completed with no data.

`onError` is also a terminal signal, but it is not an empty completion. The `switchIfEmpty` and `defaultIfEmpty` operators handle the case of `onComplete` with no elements; they do not turn errors into default values. To handle errors, operators such as `onErrorResume` or `onErrorReturn` are needed according to business policy.

## 7. Testing each stream type with StepVerifier

Reactor Test's `StepVerifier` allows describing the expected sequence of signals. For finite and empty streams, verify both the data and the completion signal:

```java
StepVerifier.create(Flux.range(1, 3))
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(Flux.empty())
    .verifyComplete();
```

For `never`, the test needs to confirm no signals arrive during an observation window and then explicitly cancel the subscription:

```java
StepVerifier.create(Flux.never())
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(100))
    .thenCancel()
    .verify();
```

For periodic sources, virtual time can be used to test without waiting for a real wall clock:

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

Virtual time testing is especially useful when pipelines contain `interval`, `delayElements`, `timeout`, or scheduler-based operators. Verify both the emitted results and how the subscription terminates; a test that only checks emitted elements may miss bugs where a pipeline fails to complete or fails to cancel the source in time.

## 8. Choosing the stream model for your needs

- Use a finite stream when the source has a definite end point, such as a list, result page, or set of records.
- Use an infinite stream when processing continuous events; clearly define cancellation conditions, time limits, or subscription scope.
- Use an empty stream when an operation completes validly without data to emit; use `defaultIfEmpty` or `switchIfEmpty` if the business logic requires an alternative branch.
- Use `never` when intentionally emitting no signals; in tests, always set an observation duration and cancel the subscription so the test terminates.

When reading a Reactor pipeline, check where `onComplete` or `onError` is emitted, which operators may bound the stream, and where `cancel` is performed. Understanding these three points helps predict whether a pipeline will return data, complete empty, keep running, or wait indefinitely.
