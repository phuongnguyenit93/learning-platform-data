# Delaying Subscription, Delaying Elements, and Delaying Signals

In the **Time** chapter, this lesson helps control when a reactive pipeline begins fetching data and when signals are delivered to the subscriber. We often need to wait a period of time before calling a source, space out emitted elements, or wait for an asynchronous condition to complete before forwarding a result.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure mechanisms. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Reactor's time operators allow expressing these wait intervals directly inside the pipeline while preserving the Reactive Streams signal contract.

## 1. Three Time Points to Distinguish

When adding delay to a pipeline, first determine what you want to delay:

1. **Delaying source subscription:** downstream subscribes to the current publisher, but the upstream publisher is only subscribed to after a duration or after a signal publisher permits it.
2. **Delaying elements:** the source is subscribed to and processed, but each `onNext` value is only forwarded after a duration.
3. **Delaying the entire signal sequence or waiting on a condition:** shifting the emission time of the whole sequence while preserving intervals between signals, or holding a value until another publisher completes.

These cases are not equivalent. If you need to delay an HTTP call to upstream, `delaySubscription` is usually the right target. If you already have a data stream and only want to space out elements, look at `delayElements`. If you need to wait on an asynchronous condition tied to a value, `delayUntil` expresses the intent more clearly than inserting a fixed sleep.

```mermaid
flowchart TD
    A["Subscriber subscribes"] --> B{"What should be delayed?"}
    B -->|"Starting the source"| C["delaySubscription"]
    B -->|"Each onNext element"| D["delayElements / delayElement"]
    B -->|"Entire sequence, keeping spacing"| E["delaySequence"]
    B -->|"Waiting on async condition"| F["delayUntil"]
    C --> G["Upstream source starts later"]
    D --> H["Values are forwarded later"]
    E --> I["Signal sequence is time-shifted"]
    F --> J["Original value emits after trigger"]
```

## 2. Delaying Source Subscription with delaySubscription

`delaySubscription(Duration)` delays subscribing to the upstream publisher by the specified duration. A downstream subscriber can subscribe immediately, but the actual source is only started after the timer expires.

```java
Flux<String> source = Flux.defer(() -> {
    System.out.println("Starting to read source");
    return Flux.just("A", "B", "C");
});

Flux<String> delayed = source
    .delaySubscription(Duration.ofSeconds(2));

delayed.subscribe(System.out::println);
```

When `subscribe()` is called, Reactor sets up a two-second wait. Only afterward does the publisher subscribe to `source`; the callback inside `defer` is invoked and elements begin emitting. If the source represents reading a file, querying a repository, or calling a remote service, that operation starts late according to the upstream subscription time.

A publisher can be passed as a delay condition instead of specifying a duration:

```java
Mono<Void> permissionReady = startupCoordinator.ready();

Mono<Configuration> configuration =
    configurationRepository.load()
        .delaySubscription(permissionReady);
```

The source publisher is only subscribed to after `permissionReady` emits a signal or completes. If the condition publisher emits an error, that error is propagated downstream and `configurationRepository.load()` is not subscribed to. This approach is useful when starting a pipeline depends on the readiness state of another component.

### Cancelling Before the Wait Expires

If downstream cancels the subscription while `delaySubscription` is still waiting, the wait task is cancelled and the upstream source is never subscribed to. This matters for resource-intensive sources: a request already cancelled by the user should not kick off a query or network call afterward.

```java
Disposable subscription =
    source.delaySubscription(Duration.ofSeconds(10))
        .subscribe();

subscription.dispose();
```

In this example, if `dispose()` occurs before ten seconds elapse, Reactor does not initiate a subscription to `source`.

Use `delaySubscription` when you need to delay when a source starts. It does not mean every operation in the pipeline runs on a separate thread, nor does it turn a blocking call into a non-blocking one.

## 3. Delaying Individual Elements with delayElements and delayElement

For `Flux`, `delayElements(Duration)` delays each `onNext` signal by the specified duration. Elements are still emitted in the source's order.

```java
Flux<Integer> pacedNumbers =
    Flux.range(1, 4)
        .delayElements(Duration.ofMillis(500));

pacedNumbers.subscribe(System.out::println);
```

The source has four integers. Each element is forwarded after a 500-millisecond delay; the subscriber receives 1, 2, 3, and 4 in sequence. This operator is useful when you want to observe or process a stream at a slower cadence.

For `Mono`, use `delayElement(Duration)` to delay the single value:

```java
Mono<String> delayedGreeting =
    Mono.just("Hello")
        .delayElement(Duration.ofSeconds(1));
```

If the `Mono` emits a value, `onNext` is delayed by one second. If the `Mono` completes empty or emits an error, those signals are not delayed like an `onNext` value. Therefore, do not use `delayElement` assuming every termination of a `Mono` is shifted by the same duration.

A scheduler can be specified as the timer:

```java
Flux<String> messages =
    Flux.just("received", "processing", "completed")
        .delayElements(
            Duration.ofSeconds(1),
            Schedulers.parallel()
        );
```

When no scheduler is passed, Reactor uses the operator's default timer scheduler. The overload taking a scheduler lets you specify where time tasks are managed. If you create a custom scheduler, the application must manage its lifecycle and dispose it when no longer in use.

### Delay Is Not Element Processing Time

Suppose upstream produces one element every 100 milliseconds, while `delayElements` is set to one second. Signals are routed through a timer mechanism and the subscriber observes a slower emission pace. This delay does not make upstream computations take less time, nor is it a comprehensive rate-limiting mechanism.

If the goal is to limit the number of requests within a time interval, use a rate-limiting strategy aligned with business requirements. If the goal is to avoid blocking an event loop with blocking operations, schedule the work on an appropriate scheduler, such as `subscribeOn(Schedulers.boundedElastic())` for a blocking source. Inserting `delayElements` does not replace those two designs.

## 4. Delaying the Entire Sequence with delaySequence

`delaySequence(Duration)` shifts the emission times of the entire sequence backward by a duration while preserving the relative intervals between signals in the sequence.

```java
Flux<Long> shiftedTicks =
    Flux.interval(Duration.ofMillis(300))
        .take(3)
        .delaySequence(Duration.ofSeconds(2));
```

The interval source produces three signals spaced roughly 300 milliseconds apart. `delaySequence` adds a two-second shift to the sequence; spacing between signals still follows the source's cadence. This operator is suitable when you need to shift an entire event sequence to a later time without applying a new per-element delay to each item.

Comparison:

| Operator | Primary Effect |
|---|---|
| `delaySubscription(d)` | Delays when the upstream source is subscribed to |
| `delayElements(d)` | Delays each `onNext` signal of a Flux |
| `delayElement(d)` | Delays the `onNext` value of a Mono |
| `delaySequence(d)` | Shifts the entire sequence later, preserving relative spacing between signals |

If the requirement is "wait two seconds before starting to call the source", use `delaySubscription`. If the requirement is "the source still generates the sequence at its own pace, but the receiver observes the entire sequence later", `delaySequence` fits better.

## 5. Waiting on a Value-Bound Condition with delayUntil

Not every delay is a fixed duration. In applications, we often need to hold a value until a related asynchronous task finishes. `Mono.delayUntil(triggerProvider)` receives a value from upstream, creates a trigger publisher based on that value, waits for the trigger to complete, and then re-emits the original value.

```java
Mono<Order> confirmedOrder =
    orderRepository.findById(orderId)
        .delayUntil(order ->
            paymentService.waitForConfirmation(order.id())
        );
```

The process unfolds as follows:

1. The repository emits an order.
2. Reactor calls `waitForConfirmation` with that order ID.
3. The order value is held while the trigger publisher runs.
4. When the trigger completes, the original order is emitted downstream.

Elements emitted by the trigger publisher do not replace the original value. The trigger only controls when the original value is forwarded. If the trigger emits an error, the pipeline terminates with an error and the original value is not forwarded.

Transformations can be chained after the condition completes:

```java
Mono<OrderView> orderView =
    orderRepository.findById(orderId)
        .delayUntil(order ->
            inventoryService.waitUntilReserved(order.id())
        )
        .map(OrderView::from);
```

Here `OrderView` is only constructed after inventory reservation finishes. This style clearly expresses the dependency between data and an asynchronous task.

Use `delayUntil` when the condition may vary per value. If you only need to wait for a fixed duration, `delayElement` or `delaySubscription` is usually simpler and easier to understand.

## 6. Creating Timers with Mono.delay

`Mono.delay(Duration)` is a timer publisher: it waits for the duration to elapse, then emits a `Long` value (typically `0L`) and completes. It is a time source, not an operator that automatically delays an existing publisher.

```java
Mono<Long> timer =
    Mono.delay(Duration.ofSeconds(3));

timer.subscribe(tick -> System.out.println("Waited: " + tick));
```

A timer can be combined with `then` or `thenReturn` to create a wait step in a pipeline:

```java
Mono<String> ready =
    Mono.delay(Duration.ofSeconds(2))
        .thenReturn("ready");
```

After two seconds, the publisher emits the string `"ready"`. If you want to finish waiting before subscribing to another source, you can use `delaySubscription` or pass the timer publisher as a condition signal:

```java
Mono<Data> data =
    dataRepository.load()
        .delaySubscription(Mono.delay(Duration.ofSeconds(2)));
```

In this case, the timer completes after two seconds, at which point the data source is subscribed to.

## 7. Completion, Error, and Cancellation Signals

Time operators must be understood alongside the three signal types in Reactive Streams:

- **onNext:** carries data. Element-delaying operators may hold this signal to emit it at a later time.
- **onComplete:** indicates the source ended normally. Handling depends on the operator: `delaySequence` shifts the signal sequence, whereas `delayElement` focuses on a `Mono`'s value.
- **onError:** indicates the source or trigger task failed. The error is propagated downstream according to the operator's contract; do not assume an error waits for the same delay as an element.

If downstream cancels the subscription, associated timer tasks are cancelled when possible and data is no longer delivered to the cancelled subscriber. With `delaySubscription`, cancelling before the connection point prevents the upstream source from starting. With `delayElements`, cancelling stops forwarding pending elements.

When using timers in business pipelines, consider timeouts and cancellation at the application level. A fixed delay does not automatically impose a maximum deadline on a remote service. If you need to limit how long to wait for a publisher, consider `timeout(Duration)` and decide clearly how to handle timeout errors.

## 8. Choosing an Operator for Practical Scenarios

| Scenario | Choice | Reason |
|---|---|---|
| Wait for system startup to finish before querying data | `delaySubscription(readyPublisher)` | Source is not subscribed to until the readiness signal arrives |
| Wait a period of time before calling the source | `delaySubscription(Duration)` | Delays starting the source |
| Space out Flux event emissions | `delayElements(Duration)` | Delays each individual value |
| Emit a Mono result later | `delayElement(Duration)` | Delays the single value |
| Shift an entire event sequence while keeping relative spacing | `delaySequence(Duration)` | Shifts the sequence's timing |
| Hold an order until payment confirms | `delayUntil(...)` | Waits for a value-bound condition publisher |
| Create a timer signal to compose with a pipeline | `Mono.delay(Duration)` | Timer source emitting after a wait period |

An example combining multiple operators:

```java
Flux<OrderEvent> scheduledEvents =
    orderEventSource()
        .delaySubscription(startupCoordinator.ready())
        .filter(OrderEvent::isRelevant)
        .delayElements(Duration.ofMillis(250));
```

The pipeline only begins subscribing to the event source once the system is ready. It then filters for relevant events and spaces out the forwarded values. Each operator has a single responsibility, so the pipeline can be read left to right to understand the order of timing conditions.

## 9. Testing Delays with Virtual Time

Do not use `Thread.sleep` in unit tests to wait for time operators. That approach makes tests slow, flaky, and dependent on the runner machine's real-time performance. Reactor Test provides `StepVerifier.withVirtualTime` to advance a virtual clock without real waiting.

Example testing `delayElement`:

```java
StepVerifier.withVirtualTime(() ->
        Mono.just("ready")
            .delayElement(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectNext("ready")
    .verifyComplete();
```

Testing `delaySubscription`:

```java
StepVerifier.withVirtualTime(() ->
        Mono.defer(() -> Mono.just("loaded"))
            .delaySubscription(Duration.ofSeconds(3))
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext("loaded")
    .verifyComplete();
```

Testing a timer:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(2))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L)
    .verifyComplete();
```

The `Supplier` passed to `withVirtualTime` must construct the publisher after the virtual clock is installed. Therefore, place pipeline creation inside the lambda as in the examples above. If you create the publisher beforehand and pass it into the verifier, the operators may have already captured the real-time scheduler and the test can no longer be controlled as desired.

With `delayUntil`, you can test using a trigger publisher that is also driven by virtual time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.just("order-1")
            .delayUntil(order ->
                Mono.delay(Duration.ofSeconds(4))
            )
    )
    .thenAwait(Duration.ofSeconds(4))
    .expectNext("order-1")
    .verifyComplete();
```

This test verifies that the original value is only emitted after the trigger timer completes.

## 10. Common Mistakes

- **Confusing `delaySubscription` and `delayElements`.** One operator delays when the source starts, while the other delays each value. Choose according to the point in time you want to control.
- **Thinking `Mono.delay` delays an existing publisher.** `Mono.delay` creates a new timer publisher; use `then`, `delaySubscription`, or an appropriate operator to compose it with a source.
- **Using `delayElement` to delay both errors and completion.** This operator focuses on a `Mono`'s `onNext` value; check the exact signal semantics you intend to shift.
- **Using `Thread.sleep` inside a pipeline.** This blocks threads and degrades asynchronous scheduling. Use Reactor's time operators.
- **Using a delay as a substitute for timeout.** `delay` makes something happen later; `timeout` caps wait time and can emit a timeout error.
- **Ignoring cancellation.** A cancelled request should not go on to start upstream work after a wait period.
- **Forgetting to manage custom schedulers.** If you pass an application-created scheduler, manage its lifecycle and dispose it at the right time.
- **Using `delayElements` as a full rate limiter.** Spacing between values does not replace rate-limiting mechanisms that enforce quotas and time windows.

## 11. Practice Exercise

An order-processing service has three requirements:

1. Start reading events only when the initialization component emits a readiness signal.
2. Once started, deliver each event to the subscriber at least 200 milliseconds apart.
3. When an order is received, emit the order information to the next step only after the payment service confirms completion.

Build the pipeline using `delaySubscription`, `delayElements`, and `delayUntil`. Explain the order in which the source is subscribed to, when each element is emitted, and the behavior if the payment-confirmation publisher emits an error.

Next, use `StepVerifier.withVirtualTime` to test a publisher delayed by five seconds, a publisher with a three-second delayed subscription, and a trigger completing after four seconds. Do not use `Thread.sleep`.

Finally, answer for yourself: which operator would you choose to delay an upstream query; which operator to shift individual values; which operator to preserve the cadence of an entire sequence while shifting when emissions begin; and why `Mono.delay` is not the same as `delaySubscription`?

Choosing the right time operator lets a pipeline clearly express start time, emission pacing, and forwarding conditions while preserving Reactive Streams cancellation and error handling.
