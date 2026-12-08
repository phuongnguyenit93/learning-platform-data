# Reading Signal Progressions of Edge Cases with Marble Diagrams

In Reactive Programming, a pipeline describes not only which values are processed, but also **which signal arrives first, which signals are discarded, and how the pipeline terminates**. A marble diagram lets you see that progression over time. It is a helpful way to read pipelines when learning the Publisher–Subscriber contract, `Mono`, `Flux`, and backpressure in Java Reactive Streams.

Edge cases that commonly cause confusion include sources that emit no elements, sources that emit and then fail, subscribers cancelling mid-stream, fallback operators on empty streams, retries after errors, and multiple interleaved sources. Looking only at return types or final values can hide signals that were already emitted earlier. Marble diagrams make clear what the subscriber actually observes.

## 1. How to read a marble diagram

A marble diagram depicts a signal stream from left to right. The horizontal axis represents relative order/time; spacing between symbols is illustrative only, not an exact stopwatch. Each line typically represents a publisher or a stage in the pipeline.

| Symbol | Meaning |
| --- | --- |
| `●a`, `●b` | An `onNext` signal carrying value `a`, `b` |
| `|` | `onComplete` signal: normal termination |
| `X error` | `onError` signal: error termination |
| `---->` | Direction of time/signal progression |
| `cancel` | Subscriber requests cancellation of the subscription; this is a control action, not a terminal signal |
| `request(n)` | Subscriber requests up to `n` additional elements |

Example of a publisher emitting two elements and completing:

```text
Publisher:  ----●a----●b----|
                 |     |    |
                 |     |    +-- onComplete
                 |     +------- onNext(b)
                 +------------- onNext(a)
```

Example of a publisher emitting one element and then failing:

```text
Publisher:  ----●a----X error
```

Element `a` was already emitted before the error occurred. `onError` does not erase or retract elements that have already reached the subscriber. A terminal signal only ends the signal sequence; after `onComplete` or `onError`, the publisher must not emit additional `onNext` calls or a second terminal signal.

## 2. Reading diagrams alongside the Reactive Streams contract

A valid subscription begins with `onSubscribe`. Afterward, the publisher may emit zero or more `onNext` signals, then terminate with exactly one of `onComplete` or `onError`. The subscriber may call `request(n)` to indicate demand and `cancel()` to stop receiving data.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(a)
    P-->>S: onNext(b)
    P-->>S: onComplete()
```

`request(n)` controls the number of `onNext` elements the subscriber is requesting. `onComplete` and `onError` are terminal signals, not data elements, and do not consume a unit of demand. Therefore, a publisher can report an error or complete even if the subscriber has not yet requested any elements.

Important reading rules:

- `onComplete` and `onError` are mutually exclusive: a subscription never terminates with both.
- After a terminal signal, no further data signals follow.
- `cancel()` travels from the subscriber to the subscription to request stopping data transmission; it does not mean the publisher must send `onComplete`.
- If `request` receives a non-positive number, the subscription must signal an error per the Reactive Streams contract.
- Standard diagrams do not automatically depict thread counts, internal queues, prefetch, or demand. To analyze those aspects, draw them as separate lanes.

## 3. Empty completion vs. an empty element

`Mono.empty()` completes without emitting `onNext`. `Mono.just("")` emits one element—an empty string—and then completes. Viewed as a diagram:

```text
Mono.empty():       ----------------|

Mono.just(""):      ----●""---------|
```

With `Flux`, a source with no elements also completes normally:

```text
Flux.empty():       ----------------|

Flux.just(List.of()): ----●[]--------|
```

In the second diagram, `[]` is an empty list, yet it is still a payload emitted via `onNext`. This is a crucial distinction when reading fallback operators.

`defaultIfEmpty` inserts a value only when the source completes without emitting any elements:

```text
Empty source:       ----------------|
defaultIfEmpty:     ----------------●fallback|

Source emits "":    ----●""---------|
defaultIfEmpty:     ----●""---------|
```

Reactor example:

```java
Mono<String> label = lookupLabel(id)
    .defaultIfEmpty("unnamed");
```

If `lookupLabel` is `Mono.empty()`, the subscriber receives `"unnamed"`. If the source emits `""`, the subscriber receives the empty string. `defaultIfEmpty` does not treat an empty payload as absent.

`switchIfEmpty` likewise switches to an alternate publisher only when the source completes empty:

```java
Mono<User> user = userRepository.findById(userId)
    .switchIfEmpty(Mono.defer(() -> userArchive.findById(userId)));
```

The diagram shows that the alternate branch runs only after the primary source completes without emitting any elements:

```text
Primary source:     ----------------|
Alternate source:                  ----●user----|
Downstream result:                 ----●user----|
```

If the primary source emits a user, the alternate branch is not subscribed to for producing a result. If the primary source terminates with `onError`, `switchIfEmpty` does not trigger either; the error continues along the error path.

## 4. Filtering elements can produce an empty stream

`filter` keeps elements that match a predicate. Discarded elements do not produce replacement signals; if all elements are filtered out, the publisher completes empty:

```text
Source:             --●1--●2--●3--●4--|
filter(n % 2 == 0): -----●2------●4--|

Source:             --●1--●3--●5------|
filter(n % 2 == 0): ------------------|
```

Example:

```java
Flux<Integer> evenNumbers = Flux.just(1, 2, 3, 4)
    .filter(number -> number % 2 == 0);
```

In the first case, downstream receives `2` and `4`. In the second case, downstream receives no elements yet still receives `onComplete`. This can cause a subsequent `defaultIfEmpty` to emit a default value:

```java
Mono<Integer> firstEven = Flux.just(1, 3, 5)
    .filter(number -> number % 2 == 0)
    .next()
    .defaultIfEmpty(-1);
```

The result is `-1`. If you need to distinguish "the source originally had no data" from "data existed but every element was filtered out," preserve that information before applying an operator that merges both cases into empty.

## 5. Reading errors and recovery operators

An error is a terminal signal. When a publisher emits `onError`, the source's success path ends. A recovery operator can replace the terminal error with another publisher, but it cannot retract elements already emitted before the error.

With `onErrorReturn`, the error is replaced by a fallback value and downstream completes:

```text
Source:             --●a--X error
onErrorReturn(b):   --●a--●b--|
```

With `onErrorResume`, the replacement publisher can emit multiple elements:

```text
Primary source:     --●a--X error
Fallback publisher:       ----●b--●c--|
Downstream result:  --●a------●b--●c--|
```

```java
Flux<String> names = primarySource()
    .onErrorResume(error -> backupSource());
```

The subscriber still sees `a` from the primary source before seeing `b` and `c` from the fallback source. When an error occurs after some elements have been emitted, those elements remain part of the observed output. When the fallback also errors, downstream terminates with the replacement publisher's error.

`onErrorComplete` turns an error into normal completion:

```text
Source:             --●a--X error
onErrorComplete():  --●a--|
```

Use it only when business logic intentionally treats that error type as normal completion. Arbitrarily converting all errors into empty prevents monitoring systems and callers from distinguishing "no data" from "failed to read data."

## 6. Retry can re-emit previously seen elements

`retry` does not erase elements that the subscriber already received during the previous subscription. When a source emits an element and then errors, retry re-subscribes to the source. If the new subscription emits the same element again, downstream can observe duplicate values:

```text
Attempt 1:          --●a--X error
Attempt 2:          --------●a--●b--|
Downstream result:  --●a------●a--●b--|
```

This is why retrying an operation with side effects—such as charging money or writing data—must be designed carefully. Use idempotency keys, transactions, or deduplication mechanisms when required by the business domain. Retry simply means re-subscribing according to a policy; it does not guarantee that the prior attempt produced no side effects.

Example bounding retry attempts:

```java
Flux<Event> events = eventSource()
    .retry(2);
```

`retry(2)` allows re-subscribing at most two times after the initial attempt. The marble diagram highlights that elements emitted in earlier attempts remain part of the history the subscriber already observed.

## 7. Subscription cancellation and take

Cancellation is a control action from the subscriber toward upstream. It differs from `onComplete` and `onError`: the subscriber does not require the publisher to send a terminal signal to confirm cancellation.

```mermaid
sequenceDiagram
    participant D as Downstream Subscriber
    participant O as Operator take(2)
    participant U as Upstream Publisher
    D->>O: request(2)
    O->>U: subscribe / request
    U-->>O: onNext(1)
    O-->>D: onNext(1)
    U-->>O: onNext(2)
    O-->>D: onNext(2)
    O->>U: cancel
    O-->>D: onComplete
```

`take(2)` exposes at most two elements downstream, then completes downstream and cancels the upstream subscription:

```text
Upstream if uncancelled: --●1--●2--●3--●4--●5--|
Downstream take(2):      --●1--●2--|
                               cancel upstream
```

The diagram shows the perspective at the subscriber boundary. In a real system, an operator might have already prefetched or had a signal in flight when the cancel command propagated. Therefore, do not infer that the physical source definitely has not read or produced a third element; what is guaranteed downstream is that `take(2)` will not forward elements beyond the limit.

Cancellation is also not equivalent to interrupting a running thread. An I/O source or blocking library stops actual work only if it supports a corresponding cancellation mechanism. When designing sources, pair cancellation with timeouts and proper resource management.

## 8. Backpressure: demand limits the number of onNext signals

In Reactive Streams, the subscriber calls `request(n)` to announce how many additional elements it is ready to receive. The publisher must not emit beyond the total requested demand. For example, a subscriber requests two elements, receives two `onNext` signals, and then requests one more element:

```text
Subscriber:         request(2)                 request(1)
                       |                          |
Publisher:          --●a------●b------------------●c--|
                       <--- 2 --->                 <-1->
```

Terminal signals do not require demand. An empty publisher can send `onComplete` even if the subscriber has not called `request(1)`:

```text
Subscriber:         subscribe (no request yet)
Empty publisher:    ----------------------------|
Downstream:         onComplete
```

Similarly, `onError` is not an element, so it can be sent without waiting for demand. Demand regulates `onNext`; it does not delay termination via `onComplete` or `onError`.

Operators such as `buffer`, `flatMap`, or `publishOn` may maintain queues and prefetch from upstream. Hence, a diagram at the downstream boundary does not always mirror the exact number of elements requested from the root source. When analyzing backpressure, annotate demand per subscription, buffer sizes, and overflow policies if present.

## 9. Combining sources: concat and merge produce different progressions

`concat` subscribes to the next source only after the previous source completes. Elements are preserved in source-by-source order:

```text
Source A:           --●a1--●a2--|
Source B:                        --●b1--●b2--|
concat(A, B):       --●a1--●a2----●b1--●b2--|
```

If A terminates with an error, B is not subscribed to in standard `concat` because the sequence terminated due to the error. To continue after an error, place an appropriate recovery operator before concatenating.

`merge` subscribes to multiple sources and forwards elements downstream as they arrive. Order can interleave depending on emission timing:

```text
Source A:           --●a1--------●a2----|
Source B:           ----●b1--●b2--------|
merge(A, B):        --●a1-●b1-●b2-●a2--|
```

The diagram illustrates one possible emission schedule; actual scheduling depends on timing and schedulers. If you need to preserve input element order while each element spawns an asynchronous publisher, consider `concatMap`. `flatMap` lets inner publishers execute interleaved, so output order can differ from input order.

With default `merge`, an error from one source can terminate the merged stream early and cancel remaining sources. If business requirements call for collecting errors after other sources finish, study delay-error variants and appropriate error representations rather than assuming every merge waits for all sources.

## 10. Marble diagrams do not replace signal testing

Diagrams aid reasoning, yet behavior must be confirmed with tests. With Reactor Test, `StepVerifier` lets you assert elements, errors, and completion in exact observed order:

```java
StepVerifier.create(
        Flux.just(1, 2, 3, 4).filter(value -> value % 2 == 0)
    )
    .expectNext(2, 4)
    .verifyComplete();

StepVerifier.create(Mono.<String>empty().defaultIfEmpty("fallback"))
    .expectNext("fallback")
    .verifyComplete();

StepVerifier.create(
        Flux.just("a").concatWith(Flux.error(new IllegalStateException("boom")))
    )
    .expectNext("a")
    .expectErrorMessage("boom")
    .verify();
```

When testing edge cases, also verify elements emitted before the terminal signal. Checking only `expectError` can miss whether downstream received data prior to the error. When testing cancellation or backpressure, use the corresponding Reactor Test APIs to control demand and verify cancellation rather than inferring from timing diagrams.

## 11. Workflow for reading an edge case

When encountering a confusing pipeline, trace it in sequence:

1. Identify the sources and subscriptions: who subscribes, who owns the subscription, and what is the initial demand?
2. Mark every `onNext`: which elements actually reach downstream, and which are dropped by `filter`, `take`, or other operators?
3. Locate each source's terminal signal: completed, errored, or cancelled? Do not treat these three states as equivalent.
4. Walk through each operator: can the operator turn empty into a value, switch errors to another source, re-subscribe to the source, or cancel upstream?
5. Separate upstream and downstream perspectives: an operator can change the count, order, timing, and termination mode observed by the subscriber.

Marble diagrams are most helpful when they clearly state the observation boundary and the role of each lane. A good diagram shows which values the subscriber received, which terminal signal ended the sequence, and which control actions occurred. Combining this reading technique with the Publisher–Subscriber contract, `Mono`, `Flux`, and backpressure makes analyzing edge cases consistent across reactive Java applications.
