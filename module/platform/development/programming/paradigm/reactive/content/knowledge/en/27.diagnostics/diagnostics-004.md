# Tracking Chains That Do Not Run, Do Not Terminate, or Cancel Early

When a reactive pipeline fails to produce the expected result, symptoms usually fall into one of three categories: work never starts, a subscription runs without terminating, or a subscription is cancelled before completion. These three situations have different root causes. A cold publisher that has not been subscribed to will not execute; a source that never emits a terminal signal can leave downstream waiting indefinitely; and an operator such as `take`, `timeout`, or `switchMap` may proactively cancel upstream according to its contract.

To diagnose accurately, you need to monitor the subscription lifecycle and signals at multiple points in the pipeline. Reactor provides hooks such as `doOnSubscribe`, `doOnRequest`, `doOnNext`, `doOnComplete`, `doOnError`, `doOnCancel`, and `doFinally`, along with `log()` and `checkpoint()`. Combining them with `StepVerifier`, `TestPublisher`, and `PublisherProbe` helps determine where work stopped, why it stopped, and which component triggered cancellation.

## 1. Distinguishing Subscribe, Demand, Terminal Signals, and Cancel

A publisher does not begin emitting data just because the pipeline was assembled. A subscriber must register first; then demand (`request(n)`) indicates how many elements downstream wants to receive. The publisher can emit `onNext` according to demand and end with `onComplete` or `onError`. The subscriber may also call `cancel()` to stop receiving data.

```text
Assembly
   |
   v
subscribe() ----> onSubscribe
                      |
                      v
                  request(n)
                      |
                      v
                  onNext(...)  zero or more times
                      |
              +-------+-------+
              |               |
          onComplete        onError

Subscriber may call cancel() before a terminal signal.
```

Concepts to separate:

| Observation | Meaning | First thing to check |
| --- | --- | --- |
| No `onSubscribe` | No subscription reached the observed position | Did the caller subscribe or did the framework receive the publisher? |
| `onSubscribe` seen, no `request` | Subscriber has not requested data yet | Is the subscriber holding demand at 0? |
| Request seen, no `onNext` | Source has not emitted yet, is waiting on I/O, waiting for events, or blocked | Does the source have data and can it emit? |
| `onNext` seen, no terminal signal | Stream remains open or a step is waiting to complete | Does the source complete/error; has an inner failed to finish? |
| `cancel` seen | Subscriber or downstream operator requested upstream to stop | Which component generated the cancellation? |

Cancellation is neither `onComplete` nor `onError`. It is an action sent from the subscriber to the subscription. Therefore, a cancelled source does not necessarily emit a terminal signal to the cancelled subscriber.

## 2. Observing the Lifecycle with Reactor Hooks

Place hooks before and after a suspected pipeline segment to see how far signals traveled:

```java
Mono<Order> traced = orderRepository.findById(orderId)
    .doOnSubscribe(subscription -> log.debug("order: subscribed"))
    .doOnRequest(n -> log.debug("order: requested {}", n))
    .doOnNext(order -> log.debug("order: value received, id={}", order.id()))
    .doOnSuccess(order -> log.debug("order: completed successfully"))
    .doOnError(error -> log.warn("order: failed", error))
    .doOnCancel(() -> log.debug("order: cancelled"))
    .doFinally(signal -> log.debug("order: finally {}", signal));
```

Hooks have distinct meanings:

- `doOnSubscribe` runs when a subscriber registers at the hook's position.
- `doOnRequest` observes the amount of demand requested through the subscription at that position.
- `doOnNext` observes each element passing through.
- `doOnComplete` observes normal completion.
- `doOnError` observes errors propagating through.
- `doOnCancel` observes cancellations passing through that position.
- `doFinally` runs when the stream ends via complete, error, or cancel and supplies the corresponding `SignalType`.

With `Mono`, `doOnSuccess` is called upon successful completion; its argument may be `null` if the `Mono` completes empty. Do not confuse `doOnSuccess` with `doOnNext`: an empty source has no `onNext` yet still invokes `doOnSuccess(null)`.

Placing hooks on both sides of an operator can isolate where signals stop:

```java
Flux<Result> result = source
    .doOnNext(value -> log.debug("before filter: {}", value.id()))
    .filter(this::isEligible)
    .doOnNext(value -> log.debug("after filter: {}", value.id()))
    .map(this::toResult);
```

If logs before `filter` appear but logs after do not, inspect the predicate and input data. If neither position logs anything, the problem may lie in subscription, demand, or the upstream source.

Do not write sensitive payloads, tokens, personal data, or full request bodies into diagnostic logs. Prefer correlation IDs, approved identifiers, and pipeline step names. Remove hooks or lower log levels after finishing investigation if they are not needed in operations.

## 3. Using log() and checkpoint() to Locate Errors

`log()` records Reactive Streams events such as subscribe, request, next, complete, error, and cancel:

```java
Flux<OrderView> views = orderRepository.findRecent()
    .log("orders.repository")
    .filter(Order::isVisible)
    .log("orders.visible")
    .map(orderMapper::toView)
    .log("orders.view");
```

Compare logs across points to see how far the subscription reached, whether demand was sent, and in which segment a terminal signal occurred. You can specify a logger name and `Level` to control log volume. `log()` is helpful in development and controlled investigations; avoid enabling broad payload logging on high-traffic streams or sensitive data.

`checkpoint()` attaches a descriptive marker to the assembly trace so errors carry context about the pipeline location:

```java
Mono<OrderView> view = orderRepository.findById(orderId)
    .flatMap(this::loadDetails)
    .map(orderMapper::toView)
    .checkpoint("OrderService.loadOrderView");
```

Descriptive checkpoints help identify the pipeline segment in stack traces when an error occurs. You can use the overload that forces full stack trace capture for deep investigations, though it adds overhead. Placing checkpoints at service boundaries or complex orchestration points is usually more helpful than sprinkling them on every operator.

`Hooks.onOperatorDebug()` can enable broader assembly tracing in development environments, but it carries significant overhead and is a global hook. If you only need to mark a few pipelines, prefer descriptive `checkpoint()` calls. Do not enable the global debug hook arbitrarily on high-load production systems.

## 4. When a Chain Does Not Run: Check Subscription First

Common cold publishers in Reactor only execute work when subscribed to. Creating a publisher and returning it from a method does not mean the work has executed:

```java
Mono<Customer> load(String id) {
    return Mono.fromCallable(() -> legacyDao.find(id));
}

void refresh(String id) {
    load(id); // Publisher is discarded, no subscription.
}
```

In this case, `legacyDao.find` is never called. The `refresh` method creates a publisher without returning it to the caller, composing it into a pipeline, or subscribing at an appropriate ownership boundary.

In a WebFlux controller, return the publisher to the framework:

```java
@GetMapping("/{id}")
Mono<CustomerView> find(@PathVariable String id) {
    return customerService.load(id).map(CustomerView::from);
}
```

For an intentional background task, the subscription can be created at an orchestration boundary of the application responsible for managing errors, cancellation, and lifecycle. Do not call `subscribe()` arbitrarily inside a mapper or service just to "make it run," because detached subscriptions are difficult for callers to control.

Check in order:

1. Does the method actually return the publisher to its caller?
2. Does the caller subscribe, or does the framework accept the publisher as the result?
3. Was the publisher created and then dropped in a conditional branch?
4. Was a subscription cancelled immediately after starting?
5. Is the subscriber emitting demand or keeping requests at 0?

## 5. Distinguishing Publisher Assembly from Execution Time

Some calls execute immediately when assembling the pipeline if the result is computed before being passed to a factory:

```java
// The legacyDao.find call runs immediately at assembly.
Mono<Customer> eager = Mono.just(legacyDao.find(customerId));
```

`Mono.just` holds a value that has already been computed. If you need to defer a synchronous call until subscribe time, use `fromCallable` or `defer`:

```java
Mono<Customer> lazy = Mono.fromCallable(() -> legacyDao.find(customerId));

Mono<Customer> lazyWithDefer = Mono.defer(() ->
    Mono.just(legacyDao.find(customerId))
);
```

`fromCallable` is suited to turning a synchronous call into a publisher. `defer` invokes a supplier to create a new publisher for each subscription. If the inner call is blocking, isolate it on a suitable scheduler, such as `subscribeOn(Schedulers.boundedElastic())`; laziness alone does not turn blocking into non-blocking.

When debugging, log the time the method creates the publisher separately from the time the callable executes. This helps distinguish "the publisher was never subscribed to" from "side effects ran too early during assembly."

## 6. Checking Demand When Subscription Exists Without Data

A subscriber can subscribe without requesting elements yet. Under Reactive Streams, a publisher must not emit `onNext` beyond the demand received. Use `doOnRequest` or a test with an initial request of 0 to observe this:

```java
Flux<Integer> source = Flux.range(1, 3)
    .doOnRequest(n -> log.debug("source demand={}", n));

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
```

Here the subscription exists from the start, but initial demand is 0. After `thenRequest(1)`, the first element is requested; then the test requests two more elements. If a real subscriber never requests, the pipeline may emit no `onNext` even though the source is subscribed and ready.

Not every publisher emits data immediately upon subscription. Some sources wait for I/O, callbacks, timers, or events from external systems. Demand grants permission to emit elements, but cannot create data if the source has none yet.

## 7. When a Chain Does Not Terminate: Find Sources That Emit No Terminal Signal

A pipeline may emit some elements and then wait forever because the source never sends `onComplete` or `onError`. For example:

```java
Flux<Event> events = eventSource.listen();

Mono<List<Event>> allEvents = events.collectList();
```

`collectList()` only emits the list after the source completes. If `listen()` is a long-lived stream that never completes, `allEvents` will keep waiting even after receiving many events. That may be the right behavior if the source is an infinite feed; in that case, do not wait for a final list. If business logic requires a finite batch, define boundaries by time, count, predicate, or cancellation.

Common reasons a source fails to terminate:

- A callback API forgets to call `sink.complete()` or `sink.error()` when finished.
- An inner publisher inside `flatMap`/`concatMap` never completes.
- `Mono.never()` or a publisher awaiting an external signal has no timeout.
- A blocking call has not returned, holding a worker thread.
- An operator such as `collectList`, `reduce`, or `then` is waiting for the upstream source to complete.
- The source is a long-lived stream by design, while downstream code assumes it is finite.

Place hooks before and after operators that wait for completion. If the source has emitted `onNext` without a terminal signal, check the source's contract and closing conditions. If the source has completed but the resulting publisher has not emitted, inspect downstream operators and conditional branches.

## 8. Checking for Hung Inner Publishers

With `flatMap`, one inner publisher may fail to complete. The outer pipeline can continue emitting results from other inners, yet completing the entire `Flux` still requires active inners to finish:

```java
Flux<Result> results = ids.flatMap(id ->
    id.equals("slow")
        ? Mono.<Result>never()
        : service.load(id)
);
```

If one inner never ends, the outer publisher may not complete even after all other inners finish. Concurrency limits can also force subsequent elements to wait for a free slot.

Apply a timeout at each inner boundary if individual calls have their own deadlines:

```java
Flux<Result> results = ids.flatMap(id ->
    service.load(id)
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(TimeoutException.class, error -> Mono.empty()),
    8
);
```

This snippet illustrates a policy that skips timed-out inners; use this only if business rules tolerate missing results. If an inner timeout must fail the entire pipeline, omit `onErrorResume` so the error propagates downstream. A timeout frees the slot once the timed-out publisher handles cancellation, though it does not guarantee a blocking API that ignores cancellation will stop immediately.

With `concatMap`, a non-terminating inner prevents the next inner from being subscribed to. This is the correct sequential behavior under the operator's contract; inspect the currently executing publisher before suspecting later elements were lost.

## 9. When a Chain Cancels Early: Find the Operator Issuing Cancellation

Cancellation can come from the caller or from a downstream operator that no longer needs upstream:

| Source of cancellation | Observable behavior | How to verify |
| --- | --- | --- |
| Caller invokes `Subscription.cancel()` | Upstream subscription receives cancel | `doOnCancel`, `doFinally(CANCEL)` |
| `take(n)` | Downstream completes after n elements and cancels upstream | Check element count and upstream hooks |
| `next()` | Takes the first element then cancels the Flux source | Check upstream cancel after the first `onNext` |
| `timeout` | Cancels upstream source and emits a timeout error downstream | Upstream hook sees CANCEL; downstream sees `TimeoutException` |
| `switchMap` | Cancels the old inner when outer emits a new value | Attach hooks to each inner and log its ID |
| HTTP client disconnect | Framework cancels the response publisher | Monitor `doFinally(CANCEL)` and resource cleanup |

Example with `take(2)`:

```java
Flux<Integer> limited = Flux.range(1, 100)
    .doOnCancel(() -> log.debug("upstream cancelled"))
    .take(2);

StepVerifier.create(limited)
    .expectNext(1, 2)
    .verifyComplete();
```

Downstream observes normal completion after two elements, while upstream receives cancellation because `take` no longer needs remaining elements. Therefore, an upstream cancellation log does not necessarily mean the request failed.

With `timeout`, the two sides can observe two different signals:

```java
Mono<String> guarded = Mono.<String>never()
    .doFinally(signal -> log.debug("source ended: {}", signal))
    .timeout(Duration.ofSeconds(1))
    .doOnError(TimeoutException.class,
        error -> log.warn("downstream timed out"));
```

The `never()` source sees cancellation when timeout cancels upstream. Downstream sees `onError(TimeoutException)`. Reading logs on both sides prevents confusing upstream cancellation with downstream terminal errors.

## 10. switchMap Can Cancel Previous Work

`switchMap` keeps only the latest inner publisher. When outer emits a new value, the old inner is cancelled to make room for the new one:

```java
Flux<SearchResult> results = searchTerms.switchMap(term ->
    searchService.search(term)
        .doFinally(signal -> log.debug(
            "search '{}' ended: {}", term, signal))
);
```

This is desirable for type-ahead search: results for an older query are no longer needed once a newer query arrives. If users expect every query to be processed, `switchMap` is unsuitable; consider `flatMap` or `concatMap` depending on ordering and concurrency requirements.

When debugging, log each inner's identifying key alongside `SignalType`. If you see an older inner ending with `CANCEL` right after a new inner is created, that is normal `switchMap` behavior, not a publisher disappearing on its own.

## 11. Distinguishing Error, Complete, and Cancellation in doFinally

`doFinally` receives a `SignalType` to distinguish the three termination paths:

```java
Flux<Data> traced = source.doFinally(signal -> {
    switch (signal) {
        case ON_COMPLETE -> metrics.completed();
        case ON_ERROR -> metrics.failed();
        case CANCEL -> metrics.cancelled();
        default -> metrics.otherTermination(signal);
    }
});
```

Do not increment a single "failed" metric every time `doFinally` runs. A pipeline may be cancelled by `take`, `switchMap`, or a client disconnect while the business flow did not fail. Conversely, a timeout may cancel upstream while downstream terminates with an error. Place hooks at positions matching the perspective you want to measure and classify signals separately.

`doOnTerminate` observes complete/error but does not observe cancel. If you need to measure the full subscription lifecycle, `doFinally` is more suitable. If you need asynchronous cleanup, use resource-management constructs such as `usingWhen`; `doFinally` only accepts a synchronous callback and does not wait for cleanup publishers.

## 12. Using StepVerifier to Reproduce the Three Symptoms

`StepVerifier` lets you test subscription, demand, data, and terminal signals without writing a custom subscriber:

```java
// Empty source: completes without onNext.
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();

// Error source: emits onError.
StepVerifier.create(Mono.<String>error(new IllegalStateException("failed")))
    .expectError(IllegalStateException.class)
    .verify();

// Non-terminating source: observe then cancel explicitly.
StepVerifier.create(Mono.<String>never())
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(50))
    .thenCancel()
    .verify(Duration.ofSeconds(1));
```

For non-terminating sources, do not call `verifyComplete()` because the test will wait forever. Use `thenCancel()` or a finite verification timeout. For timeouts based on the default scheduler, use virtual time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never().timeout(Duration.ofSeconds(10))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(10))
    .expectError(TimeoutException.class)
    .verify(Duration.ofSeconds(1));
```

Create the publisher inside the `withVirtualTime` supplier so time-based operators are assembled after the virtual scheduler has been installed. If using an explicitly passed custom scheduler, tests must control that scheduler separately.

## 13. Using TestPublisher and PublisherProbe to Inspect Sources and Branches

`TestPublisher` lets you programmatically emit signals after a subscriber has registered:

```java
TestPublisher<String> source = TestPublisher.create();

StepVerifier.create(source.flux())
    .then(() -> source.next("one", "two"))
    .expectNext("one", "two")
    .then(source::complete)
    .verifyComplete();
```

Tests can emit error or complete at specific moments to reproduce race conditions, empty sources, or sources that do not send terminal signals. For non-terminating sources, emit only the required elements and leave the source open; test downstream cancellation and verify the source receives cancel.

`PublisherProbe` checks whether an alternative publisher was subscribed to:

```java
PublisherProbe<String> fallback = PublisherProbe.of(Mono.just("cached"));

Mono<String> result = primary
    .switchIfEmpty(fallback.mono());

StepVerifier.create(result)
    .expectNext("cached")
    .verifyComplete();

fallback.assertWasSubscribed();
```

If the "did not run" symptom stems from a conditional branch not being selected, a probe verifies whether the fallback branch was actually subscribed to. If the branch is not subscribed to as expected, check empty/error conditions and the placement of `switchIfEmpty` or `onErrorResume`.

## 14. Inspecting Custom Publishers and Callback APIs

When integrating a callback API using `Flux.create` or `Mono.create`, check all termination paths and cleanup:

```java
Flux<Event> events = Flux.create(sink -> {
    Listener listener = eventBus.register(sink::next);

    sink.onDispose(() -> eventBus.unregister(listener));
});
```

This example creates a potentially long-lived stream until the subscription is disposed/cancelled or the external source ends. If the callback API has a "closed" event, wire it to `sink.complete()`; if it has an error event, call `sink.error(error)`. If no path emits a terminal signal, downstream consumers using `collectList()` or awaiting completion will never finish.

`sink.onDispose` cleans up the listener when the subscription is disposed, including cancellation and terminal completion/error. Do not register the listener at assembly outside `Flux.create`, because then the listener could be created even if the publisher is never subscribed to. Also do not call `sink.complete()` from multiple threads without following the sink's API and concurrency rules.

When debugging a custom source, log when the listener is registered, callbacks are received, complete/error is called, and the listener is disposed. Thoroughly test natural source completion, errors, subscriber cancellation, and multiple subscribers if the publisher is designed to support multiple subscriptions.

## 15. Isolation Workflow When a Pipeline Shows Abnormal Symptoms

Follow these steps in order to find the first place where expected signals no longer appear:

1. **Confirm subscription:** place `doOnSubscribe` at the start of the pipeline and check whether the caller returns/subscribes to the publisher.
2. **Confirm demand:** place `doOnRequest`; if demand is 0, check the subscriber and how elements are requested.
3. **Track elements:** place `doOnNext` or `log()` before/after filters, maps, and inner publishers.
4. **Track terminal signals:** place `doOnComplete`, `doOnError`, and `doFinally` at source, service, and response boundaries.
5. **Find waiting points:** check for `never`, callbacks without complete, blocking calls, inner publishers, and operators waiting on source completion.
6. **Find cancellation points:** attach `doOnCancel`/`doFinally` to upstream and each inner; check for `take`, `next`, `timeout`, `switchMap`, or client disconnects.
7. **Reproduce with tests:** use `StepVerifier`, `TestPublisher`, `PublisherProbe`, and virtual time to recreate the exact signal sequence.

Do not conclude a pipeline "did not run" just because there is no `onNext`: the source might be empty, demand might be 0, a filter might reject all elements, or the publisher might be waiting. Do not conclude a request failed just because upstream saw cancel: cancellation can be the normal outcome of `take` or `switchMap`. Cross-check hooks across multiple boundaries before changing code.

## 16. Symptom and Investigation Table

| Symptom | Common cause | Tool / action |
| --- | --- | --- |
| No `onSubscribe` seen | Publisher was not subscribed to or branch was not selected | `doOnSubscribe`, `PublisherProbe`, check caller |
| Subscribed but no request seen | Subscriber has not generated demand | `doOnRequest`, test with initial request of 0 |
| Request seen but no data | Source waiting for I/O/events, filter drops all items, or source has no data | `log`, `doOnNext` on both sides of operators |
| Data seen but no complete | Long-lived source, custom source missing complete, hung inner | Terminal signal hooks, check source/inners, timeouts |
| Upstream sees cancel while downstream completes | `take`, `next`, or operator received enough data | `doFinally` on both sides |
| Upstream sees cancel and downstream gets timeout error | `timeout` cancelled source then emitted error downstream | Check timeout, client deadline, and cleanup |
| Old inner cancels when new value arrives | `switchMap` replaced the previous inner | Log each inner's key, confirm desired semantics |
| HTTP stream request stops when client leaves | Framework propagates cancellation from response | `doFinally(CANCEL)`, check resource cleanup |

## 17. Designing Pipelines for Easy Diagnostics

Establish clear service and adapter boundaries, use meaningful checkpoint names, log correlation IDs instead of sensitive payloads, and ensure custom publishers have clear complete/error/cancel paths. For long-lived streams, avoid operators that require source completion if business rules have no closing boundary. For blocking calls, configure client timeouts and isolate schedulers; reactive timeouts do not guarantee interrupting an API that does not support cancellation.

Whenever a pipeline is cancelled, always distinguish who requested the cancel and which terminal signal downstream observed. Whenever a pipeline does not terminate, identify which source or inner has not emitted a terminal signal. Whenever a pipeline does not run, verify subscription and demand before examining business logic. These distinctions keep diagnostics evidence-driven, avoid arbitrarily adding `subscribe()`, retries, or timeouts, and preserve proper resource lifecycles in Project Reactor applications.
