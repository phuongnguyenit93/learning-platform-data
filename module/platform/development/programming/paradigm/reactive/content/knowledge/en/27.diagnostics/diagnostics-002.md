# Logging Signals and Tracing Subscription Lifecycle

When a reactive pipeline produces the wrong result or runs slowly, logging only the final value is rarely enough to find the root cause. We need to know when the Publisher was subscribed to, how many elements the Subscriber requested, which operators the signals passed through, where an error appeared, and whether the subscription ended with complete, error, or cancel. Lifecycle logging helps reconstruct the execution of a single flow without altering the stream's contract.

This lesson belongs to the **Diagnostics** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in terms of asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on Reactive Streams signals, observation hooks in Reactor, per-subscription correlation IDs, and testing the subscription lifecycle.

## What Does a Subscription Lifecycle Consist Of?

When a Subscriber registers with a Publisher, a sequence of signals and requests takes shape:

1. The Subscriber calls `subscribe`.
2. The Publisher sends `onSubscribe` along with a `Subscription`.
3. The Subscriber calls `request(n)` to request elements, or calls `cancel()` to cancel.
4. The Publisher emits at most the number of requested elements via `onNext`.
5. The stream terminates with `onComplete` or `onError`; the Subscriber can also cancel before termination.

The diagram illustrates the main flow of signals:

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(n)
    P-->>S: onNext(value)
    P-->>S: onNext(value)
    alt Normal completion
        P-->>S: onComplete()
    else Error
        P-->>S: onError(error)
    else Subscriber cancels
        S->>P: cancel()
    end
~~~

`request(n)` and `cancel()` are calls from the Subscriber through the Subscription, not `on...` signals sent by the Publisher to the Subscriber. Distinguishing these two directions is crucial when reading logs: a `request(10)` log shows downstream asking for more demand, whereas an `onNext` log shows that an element was actually emitted.

A subscription has at most one terminal signal: `onComplete` or `onError`, or it is cancelled before a terminal signal is sent. After cancelling, the Subscriber no longer expects a terminal signal from the Publisher. Therefore, cancellation must be observed separately.

## Choosing Hooks According to the Signal to Observe

Reactor provides `doOn...` operators to perform side effects when a subscription event or signal passes through the operator's position:

| Hook | When it runs | Used to observe |
|---|---|---|
| `doOnSubscribe` | When receiving the Subscription | Start of a subscription |
| `doOnRequest` | When demand is requested upstream through the hook position | Number of elements downstream is requesting |
| `doOnNext` | When an element passes through | Value or identifier of the element |
| `doOnEach` | When an `onNext`, `onError`, or `onComplete` signal passes through | Observing multiple signal types in one place |
| `doOnError` | When an error passes through | Recording exceptions and diagnostic details |
| `doOnComplete` | Upon normal completion | Recording that the stream completed |
| `doOnCancel` | When cancellation is requested | Recording that downstream cancelled |
| `doFinally` | After ending with complete, error, or cancel | Recording the termination type for all branches |

These hooks do not replace one another. `doOnComplete` does not run when the stream errors or is cancelled. `doOnError` does not run when the Subscriber cancels. If you need a single place to record all termination types, use `doFinally`.

Example observing the lifecycle of an order stream:

~~~java
Flux<Order> orders = orderRepository.findOrders()
    .doOnSubscribe(subscription ->
        log.info("orders subscribed"))
    .doOnRequest(n ->
        log.debug("orders demand={}", n))
    .doOnNext(order ->
        log.debug("order emitted id={}", order.id()))
    .doOnError(error ->
        log.warn("orders failed", error))
    .doOnComplete(() ->
        log.info("orders completed"))
    .doOnCancel(() ->
        log.info("orders cancelled"))
    .doFinally(signalType ->
        log.info("orders terminated signal={}", signalType));
~~~

This code records subscription time, demand, emitted elements, and the termination branch. In a real application, add a correlation ID to distinguish concurrent requests and avoid logging full payloads if the data may contain sensitive information.

## Where You Place a Hook Determines What the Log Sees

Hooks observe signals at the position where they appear in the operator chain. Thus, hook placement matters:

~~~java
Flux<String> names = source
    .doOnNext(value ->
        log.debug("before map value={}", value))
    .map(String::trim)
    .doOnNext(value ->
        log.debug("after map value={}", value));
~~~

The first hook logs values before `map` transforms them; the second hook logs values after `map` finishes. If you place `doOnError` before an error-mapping or recovery operator, the hook may see the original error; if placed after, it may see the mapped error or a newly raised one.

`doOnRequest` also depends on position. The hook observes demand traveling upstream through the point where the hook is placed. Operators such as `publishOn`, `buffer`, or `flatMap` can change how demand is batched, prefetched, or forwarded. Consequently, the number logged at one position does not necessarily equal the number of elements downstream ultimately receives.

Do not interpret `request(n)` as "the application has processed n elements." It is the demand requested at a pipeline boundary. The source might not have emitted enough elements yet, or the stream might error or be cancelled before all requested elements are emitted.

## Using log() to View Reactor Signals

Reactor has the `log()` operator to record subscription events and signals at a position in the pipeline:

~~~java
Flux<Order> orders = orderRepository.findOrders()
    .log("orders.repository")
    .map(this::toOrderView)
    .log("orders.view");
~~~

Two log positions let you compare signals before and after mapping. The log can show `onSubscribe`, request, `onNext`, `onComplete`, `onError`, and cancel depending on the signal types enabled in the overload used.

`log()` is useful during investigation in development environments or when you need a quick check of signal order. In production, logging every element can generate massive log volume, increase formatting and I/O overhead, and expose data. Once you understand the issue, switch to selective hooks or configure appropriate categories and levels.

Reactor logs typically include the category name, thread, subscription, and signal. Use them to identify processing boundaries, but do not rely solely on thread names to identify requests because workers can be reused across multiple subscriptions.

## Attaching Per-Subscription Correlation IDs with Reactor Context

A system handling multiple concurrent requests needs to know which request each log belongs to. You can pass `requestId` in the Reactor Context and read it in hooks:

~~~java
Flux<Order> tracedOrders = Flux.deferContextual(context -> {
    String requestId =
        context.getOrDefault("requestId", "unknown");

    return orderRepository.findOrders()
        .doOnSubscribe(subscription ->
            log.info("request={} subscribed", requestId))
        .doOnRequest(n ->
            log.debug("request={} demand={}", requestId, n))
        .doOnNext(order ->
            log.debug("request={} order={}",
                requestId, order.id()))
        .doOnError(error ->
            log.warn("request={} failed", requestId, error))
        .doFinally(signalType ->
            log.info("request={} terminated as {}",
                requestId, signalType));
});
~~~

When subscribing, set the Context for the subscription:

~~~java
tracedOrders
    .contextWrite(context ->
        context.put("requestId", requestId))
    .subscribe(
        this::handleOrder,
        error -> log.error("request failed", error)
    );
~~~

`deferContextual` reads the Context at subscription time, so each subscription can receive a different `requestId` even when reusing the same pre-declared Publisher. Context propagates per subscription and does not depend on the current thread.

You can also read Context directly from `Signal` inside `doOnEach`:

~~~java
Flux<Order> traced = orderRepository.findOrders()
    .doOnEach(signal -> {
        String requestId = signal.getContextView()
            .getOrDefault("requestId", "unknown");

        if (signal.isOnNext()) {
            log.debug("request={} next order={}",
                requestId, signal.get().id());
        } else if (signal.isOnError()) {
            log.warn("request={} error",
                requestId, signal.getThrowable());
        } else if (signal.isOnComplete()) {
            log.debug("request={} complete", requestId);
        }
    });
~~~

`doOnEach` observes `onNext`, `onError`, and `onComplete` signals; it does not replace `doOnSubscribe` or `doOnRequest`. Use `Signal.getContextView()` to retrieve metadata attached to the signal, which is especially useful when you do not want to capture a request ID variable across multiple lambdas.

Reactor Context is not logging MDC. If your logging library reads MDC from a `ThreadLocal`, putting a request ID in Context does not automatically populate MDC across scheduler hops. Use proper context propagation integration or pass metadata explicitly; avoid setting a `ThreadLocal` in one hook and assuming another hook will run on the same thread.

## Tracing a Pipeline Across Multiple Boundaries

For pipelines involving service calls, transformations, and data persistence, use the same correlation ID at every boundary:

~~~java
Mono<Receipt> processOrder(String orderId) {
    return orderService.load(orderId)
        .doOnSubscribe(s ->
            log.debug("load order subscribed id={}", orderId))
        .flatMap(order ->
            paymentService.authorize(order)
                .doOnSubscribe(s ->
                    log.debug("payment subscribed order={}",
                        order.id())))
        .flatMap(payment ->
            receiptRepository.save(payment)
                .doOnNext(receipt ->
                    log.info("receipt saved id={}", receipt.id())))
        .checkpoint("order.process");
}
~~~

This example shows how hooks can be placed at business steps to pinpoint where a pipeline stops. In real systems, put `requestId`, `orderId`, or trace ID in Context so every layer uses the same correlation identifier, rather than only capturing local variables as in this short example.

Per-subscription logging and distributed tracing serve two related but distinct goals. Logging records events and diagnostic data; tracing creates spans, parent-child relationships, and timings across services. For systems with Micrometer Tracing or OpenTelemetry, use the corresponding instrumentation to create and propagate span context. Do not manually create a span for every `onNext` if a stream carries millions of elements; spans at operation or batch boundaries are usually far more useful.

## Using checkpoint to Trace Errors Back to Assembly

Reactive pipelines are often assembled in one method and subscribed to elsewhere. The runtime stack trace at error time may focus on where the signal was emitted without fully showing where the operator chain was assembled.

`checkpoint(description)` adds a named marker to error information:

~~~java
Mono<Invoice> invoice = invoiceRepository.findById(invoiceId)
    .map(this::calculateTotal)
    .checkpoint("invoice.calculate-total");
~~~

The marker helps identify the pipeline boundary in the stack trace when an error passes through. Argumentless `checkpoint()` can capture the assembly-time stack trace for deeper diagnostics, though at a higher cost. Prefer descriptive checkpoints at key boundaries, and enable global debug mode only when investigating.

`Hooks.onOperatorDebug()` enables assembly-information tracking for operators created after the hook is turned on. This mode carries runtime overhead and can reduce throughput. If used for investigation, enable it early before creating the pipelines to monitor, limit its environment scope, and call `Hooks.resetOnOperatorDebug()` when no longer needed. Do not treat it as a free default configuration for production.

## Do Not Let Hooks Alter Pipeline Behavior

`doOn...` operators are meant for observation side effects. They should not perform business work, block threads, or throw new exceptions:

- Heavy synchronous logging can slow down the thread emitting signals.
- Making HTTP or database calls inside `doOnNext` turns the hook into a hidden processing step.
- Throwing an exception from an observation callback can change the pipeline's outcome.
- Logging entire objects can expose tokens, personal data, or business data.

If you need to perform an asynchronous operation whose result affects the stream, use transformation operators such as `flatMap`, `concatMap`, or `then`, not observation hooks. If you only need metrics or logs, keep callbacks short and non-blocking.

For high-frequency streams, record aggregated metrics instead of logging every element. You can count elements, record start/end durations, error counts by kind, and cancellation counts. Use sampling or controlled log verbosity to reduce overhead.

## Testing Lifecycle with StepVerifier

Tests can verify subscription, demand, and cancellation without relying on text logs. The following example checks a subscriber requesting two elements and then cancelling:

~~~java
AtomicInteger subscriptions = new AtomicInteger();
AtomicLong requested = new AtomicLong();
AtomicReference<SignalType> termination = new AtomicReference<>();

Flux<Integer> source = Flux.range(1, 5)
    .doOnSubscribe(s -> subscriptions.incrementAndGet())
    .doOnRequest(requested::addAndGet)
    .doFinally(termination::set);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assertEquals(1, subscriptions.get());
assertEquals(2L, requested.get());
assertEquals(SignalType.CANCEL, termination.get());
~~~

The test starts with zero demand, then requests two elements. `doFinally` records `CANCEL`, while `doOnRequest` observes demand at the hook's position. If you place an operator with prefetch before the hook, the observed demand value may differ; place the hook at the exact boundary you want to test.

Testing the completion branch:

~~~java
AtomicReference<SignalType> termination = new AtomicReference<>();

StepVerifier.create(
        Flux.just("a", "b").doFinally(termination::set))
    .expectNext("a", "b")
    .verifyComplete();

assertEquals(SignalType.ON_COMPLETE, termination.get());
~~~

Testing the error branch:

~~~java
RuntimeException failure = new IllegalStateException("database unavailable");
AtomicReference<SignalType> termination = new AtomicReference<>();

StepVerifier.create(
        Flux.<String>error(failure).doFinally(termination::set))
    .expectErrorSame(failure)
    .verify();

assertEquals(SignalType.ON_ERROR, termination.get());
~~~

These tests verify pipeline behavior through observable state. If you need to verify log contents, you can use your logging framework's test appender, but avoid turning log wording into a business contract unless truly necessary.

## Common Mistakes

| Practice | Issue | How to fix |
|---|---|---|
| Logging only `onNext` | You do not know when subscription started, what demand looked like, or how it ended | Track subscribe, request, and finally as well |
| Assuming `doOnComplete` runs on cancel | Cancellation is not completion | Use `doOnCancel` or `doFinally` |
| Treating `request(n)` as the number of processed elements | Demand might not yet be fulfilled or may be batched | Distinguish request from `onNext` |
| Placing a hook at an arbitrary position | Observed values and demand may belong to a different boundary | Place hooks before/after operators according to your goal |
| Using ThreadLocal as a correlation ID | Context can be lost across scheduler switches or mixed on shared workers | Use Reactor Context and context propagation |
| Logging every payload in production | Increases overhead and may expose sensitive data | Log IDs, filtered metadata, and aggregated metrics |
| Calling another service inside `doOnNext` | Creates hidden side effects and complicates error orchestration | Use `flatMap` or an appropriate operator |
| Leaving global operator debug enabled long-term | Increases runtime overhead | Use named checkpoints and time-boxed debugging |
| Not passing an error consumer to subscribe | Errors may go to dropped/unhandled handlers | Handle errors in the pipeline or provide an explicit error consumer |

## Principles for Designing Logs and Tracing

When adding observability to a reactive pipeline, determine:

1. Which subscription start, demand, elements, errors, or termination types do you need to know?
2. At which boundary is the hook placed to observe the exact signals you are looking for?
3. Does each subscription have its own correlation ID propagated via Context?
4. Do logs avoid sensitive payloads and limit line volume on high-frequency streams?
5. Are hooks short, non-blocking, and free from altering business behavior?
6. At which assembly boundaries are checkpoints needed for errors?
7. Are distributed traces created using proper instrumentation or being confused with logs?
8. Do tests cover complete, error, request, and cancel?

Lifecycle logging helps determine where a subscription started, how much demand it requested, which signals it emitted, and how it ended. When hooks are placed in the right positions, correlation IDs are propagated via Reactor Context, and all termination branches are tested, you can diagnose reactive pipelines without relying on the assumption that all work runs on a single thread.
