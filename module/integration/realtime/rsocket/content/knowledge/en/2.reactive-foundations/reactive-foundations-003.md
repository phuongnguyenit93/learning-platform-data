# The onSubscribe, onNext, onError, and onComplete Signals

In reactive programming, data is transmitted as a sequence of asynchronous signals. Instead of calling a function and waiting for an immediate return value, the consumer subscribes to receive data and handles each signal as it arrives. Reactive Streams defines this exchange protocol; Project Reactor implements the protocol with the <code>Flux</code> and <code>Mono</code> types, commonly used in Spring Boot applications and RSocket communication.

The four signals <code>onSubscribe</code>, <code>onNext</code>, <code>onError</code>, and <code>onComplete</code> describe the fundamental lifecycle of a subscription. Understanding their exact meaning and ordering helps us control data demand, handle errors, release resources, and diagnose realtime streams.

## 1. Participants in a Reactive Stream

Reactive Streams has three primary components:

| Component | Role |
| --- | --- |
| <code>Publisher&lt;T&gt;</code> | Source that emits elements of type <code>T</code> and notifies completion or error. |
| <code>Subscriber&lt;T&gt;</code> | Party that subscribes to receive and handle elements, errors, and completion signals. |
| <code>Subscription</code> | Represents a single subscription; allows the Subscriber to request elements and cancel the subscription. |

When a Subscriber calls <code>publisher.subscribe(subscriber)</code>, the Publisher creates a Subscription and passes that Subscription to the Subscriber via <code>onSubscribe</code>. Afterward, data is emitted only according to the demand requested by the Subscriber.

A typical flow looks like:

~~~text
Subscriber                 Publisher
    |                          |
    |-------- subscribe() ---->|
    |<----- onSubscribe(s) ----|
    |                          |
    |------ request(n) ------->|  Subscriber requests up to n elements
    |<------- onNext(a) -------|
    |<------- onNext(b) -------|
    |<------- onNext(c) -------|
    |                          |
    |<------ onComplete() -----|  or onError(error)
~~~

A Publisher can emit zero elements, one element, or multiple elements. A single subscription terminates in only one of two ways: emitting <code>onComplete</code> to signal normal completion, or emitting <code>onError</code> to signal an error. These two terminal signals are mutually exclusive.

## 2. The onSubscribe Signal

<code>onSubscribe(Subscription subscription)</code> is the first signal a Subscriber receives in a valid subscription. The Publisher uses it to hand over control of the data stream to the Subscriber.

Inside <code>onSubscribe</code>, the Subscriber typically does one or more of the following:

- Stores the Subscription so it can request more data or cancel the subscription later.
- Calls <code>request(n)</code> to request at most <code>n</code> elements.
- Calls <code>cancel()</code> if it no longer needs to receive data.

Example of a Subscriber requesting one element at a time:

~~~java
public final class OneByOneSubscriber<T> implements Subscriber<T> {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T value) {
        process(value);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        log.error("Data stream failed", error);
    }

    @Override
    public void onComplete() {
        log.info("Data stream completed");
    }

    private void process(T value) {
        log.info("Processing: {}", value);
    }
}
~~~

<code>request(1)</code> inside <code>onSubscribe</code> allows the Publisher to emit at most one initial element. After processing that element, the Subscriber requests one more element inside <code>onNext</code>. This illustrates backpressure: the data emission rate is regulated according to the consumer's capacity to receive.

The argument to <code>request</code> must be a positive number. Calling <code>request(0)</code> or <code>request</code> with a negative number violates the protocol and leads to an error under Reactive Streams rules. <code>request(Long.MAX_VALUE)</code> expresses unbounded demand; this call is convenient, but loses the benefit of finite demand-based throttling.

If the Subscriber is no longer interested in the stream, it calls <code>subscription.cancel()</code>. Unsubscribing is not <code>onComplete</code>: the Publisher is not obligated to send a completion signal to a canceled Subscriber. Cancellation may also take time to propagate to the data source, so the application should not assume all running work stops instantaneously.

## 3. The onNext Signal

<code>onNext(T value)</code> is called each time the Publisher emits an element to the Subscriber. A stream can emit zero, one, or many <code>onNext</code> signals, depending on the Publisher type and actual outcome.

Example:

~~~java
Flux<String> events = Flux.just("CONNECTED", "MESSAGE", "DISCONNECTED");

events.subscribe(event -> log.info("Received event: {}", event));
~~~

The Subscriber receives three <code>onNext</code> calls, with values <code>CONNECTED</code>, <code>MESSAGE</code>, and <code>DISCONNECTED</code> in order, and then receives <code>onComplete</code>. A Reactive Streams–compliant Publisher must not emit <code>null</code> via <code>onNext</code>; if you need to represent the absence of data, use an empty stream or an appropriate domain type.

The number of <code>onNext</code> calls is bounded by the demand requested via the Subscription. If the Subscriber has requested three elements, the Publisher may emit at most three elements until additional demand is requested. This is the key difference between a backpressured reactive stream and an uncontrolled data-push mechanism.

Inside the <code>onNext</code> callback, processing should be fast and avoid blocking operations such as long synchronous I/O calls, waiting on locks, or heavy computation. Blocking callbacks can slow down consumption of subsequent elements. With Reactor, execution placement can be reorganized using operators such as <code>publishOn</code> or <code>subscribeOn</code> when appropriate; you must understand clearly which operator changes the execution thread and where it applies.

## 4. The onError Signal

<code>onError(Throwable error)</code> notifies that the Publisher cannot continue emitting the stream normally. This is a terminal signal: after emitting <code>onError</code>, the Publisher must not emit any further <code>onNext</code> or <code>onComplete</code> for the same subscription.

Common causes include:

- Connection to a service or database failed.
- Invalid input data during transformation.
- An asynchronous operation completed with an exception.
- A downstream system rejected or could not process the data.

In Reactor, you can log errors with <code>doOnError</code> and replace a failed stream using recovery operators:

~~~java
Flux<Integer> result = Flux.just(1, 2)
    .concatWith(Mono.error(new IllegalStateException("Data source failed")))
    .doOnError(error -> log.error("Received error from source", error))
    .onErrorResume(error -> Flux.just(99));

result.subscribe(
    value -> log.info("Value: {}", value),
    error -> log.error("Stream terminated with error", error),
    () -> log.info("Stream completed")
);
~~~

The source emits two values <code>1</code> and <code>2</code>, then emits an error. <code>doOnError</code> only performs side effects such as logging; it does not handle or swallow the error itself. <code>onErrorResume</code> switches to a fallback Publisher that emits <code>99</code>. Because the error was recovered inside the pipeline, the final Subscriber receives <code>onNext(1)</code>, <code>onNext(2)</code>, <code>onNext(99)</code>, and then <code>onComplete</code>, instead of receiving <code>onError</code>.

Common error-handling operators:

| Operator | Purpose |
| --- | --- |
| <code>onErrorReturn(value)</code> | Replace an error with a fixed fallback value. |
| <code>onErrorResume(fn)</code> | Choose another Publisher based on the error to continue the stream. |
| <code>onErrorMap(fn)</code> | Transform the current error into another error type. |
| <code>retry(...)</code> or <code>retryWhen(...)</code> | Resubscribe to the source on error according to a retry policy. |

Retrying can cause the source to execute multiple times. Therefore, only retry operations that can be repeated safely or have been designed to be idempotent. Do not use <code>doOnError</code> as a substitute for error handling; without recovery, the error still propagates to the Subscriber.

## 5. The onComplete Signal

<code>onComplete()</code> signals that the Publisher has finished emitting data normally. This is also a terminal signal. After <code>onComplete</code>, there must be no further <code>onNext</code> or <code>onError</code> within the same subscription.

Example:

~~~java
Flux.range(1, 3)
    .doOnNext(value -> log.info("Source emitted: {}", value))
    .doOnComplete(() -> log.info("Source finished emitting data"))
    .subscribe(
        value -> log.info("Subscriber received: {}", value),
        error -> log.error("Subscriber received error", error),
        () -> log.info("Subscriber received completion")
    );
~~~

In this example, the Publisher emits three elements and then completes. <code>doOnComplete</code> is a hook that observes successful completion of the <code>Flux</code>; the completion callback in <code>subscribe</code> is also invoked when the Subscriber receives <code>onComplete</code>.

Completion does not mean the stream must contain data. For <code>Mono</code>, three typical cases are:

| Publisher | Observed Signal Sequence |
| --- | --- |
| <code>Mono.just("OK")</code> | <code>onSubscribe</code> → <code>onNext("OK")</code> → <code>onComplete</code> |
| <code>Mono.empty()</code> | <code>onSubscribe</code> → <code>onComplete</code> |
| <code>Mono.error(error)</code> | <code>onSubscribe</code> → <code>onError(error)</code> |

Therefore, distinguish "no result" from "error". <code>Mono.empty()</code> is normal completion with no value; <code>Mono.error(...)</code> is termination due to error. For <code>Mono</code>, the <code>doOnSuccess</code> hook is often used to observe a successful outcome; its callback receives <code>null</code> when the Mono completes empty. Handle that case if you use this hook.

## 6. Signal Ordering and Rules to Remember

For a single subscription, the valid sequence can be summarized as follows:

~~~text
onSubscribe
    |
    +---- 0..n times onNext
    |
    +---- onComplete
    or
    +---- onError(error)
~~~

Important rules:

1. <code>onSubscribe</code> must arrive before all other signals and appear only once for that subscription.
2. <code>onNext</code> may appear zero or more times, but never exceeding the demand requested by the Subscriber.
3. A stream terminates with exactly one of <code>onComplete</code> or <code>onError</code>.
4. No data signals or terminal signals may be emitted after a terminal signal.
5. Signals sent to the same Subscriber must be serialized; a Subscriber must not have to process two signal callbacks concurrently for the same Subscription.
6. <code>cancel()</code> is a cancellation operation from the Subscriber, not a terminal signal replacing <code>onComplete</code> or <code>onError</code>.

A common point of confusion is that <code>doOnComplete</code> and <code>doOnError</code> observe only their respective terminal branches. If you need to observe completion, error, and cancellation together, Reactor provides <code>doFinally</code>, with <code>SignalType</code> indicating how the stream ended. This is useful when you need to stop timers, record durations, or release resources regardless of the outcome.

## 7. Relation to RSocket Communication

RSocket uses a reactive interaction model and coordinates with backpressure to transfer data between client and server. Reactive Streams signals remain the way an application observes the lifecycle of Publishers returned from RSocket operations.

| RSocket Interaction Type | Common Result Type in Java | Signal Semantics |
| --- | --- | --- |
| Request-response | <code>Mono&lt;T&gt;</code> | May receive one value then complete, complete empty, or terminate with an error. |
| Request-stream | <code>Flux&lt;T&gt;</code> | May receive multiple values based on demand, then complete or error. |
| Request-channel | <code>Flux&lt;T&gt;</code> | Both sides exchange data streams; each side has its own lifecycle and receive demand. |
| Fire-and-forget | No response stream for the sender | The sender receives no sequence of response <code>onNext</code> signals from the receiver. |

Example of a Spring Boot handler returning a realtime price stream:

~~~java
@MessageMapping("prices.stream")
public Flux<Price> streamPrices(String symbol) {
    return priceService.watch(symbol)
        .doOnSubscribe(subscription ->
            log.info("Started watching prices: {}", symbol))
        .doOnNext(price ->
            log.debug("New price for {}: {}", symbol, price))
        .doOnError(error ->
            log.warn("Price stream {} encountered an error", symbol, error))
        .doOnComplete(() ->
            log.info("Price stream {} completed", symbol));
}
~~~

When a client subscribes to the <code>prices.stream</code> route, the client receives values as <code>onNext</code>. When the price source closes normally, the client receives <code>onComplete</code>; when the source encounters an unrecovered error, the client receives <code>onError</code>. If the client unsubscribes, the stream is canceled and you should not wait for <code>onComplete</code> as a confirmation of cancellation.

Demand generated by the Subscriber is propagated back to the source by Reactor. For RSocket stream interactions, this demand coordinates with protocol flow control, where additional requests are represented by <code>REQUEST_N</code>. As a result, the sender can throttle elements transmitted according to the receiver's consumption capacity instead of pushing unbounded data into buffers.

In real applications, let the framework or the application boundary perform subscription. A service should typically return a <code>Mono</code> or <code>Flux</code> so the caller decides how to compose, handle errors, and cancel the stream. Calling <code>subscribe()</code> manually inside a service and discarding the Publisher can detach the workflow from the RSocket request lifecycle; errors and cancellation also become harder to propagate back properly.

## 8. Testing Signals

You can use <code>StepVerifier</code> from the <code>reactor-test</code> library to verify data and terminal signals without relying on logs:

~~~java
StepVerifier.create(Flux.range(1, 3))
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(Flux.error(new IllegalStateException("boom")))
    .expectErrorMessage("boom")
    .verify();
~~~

To test backpressure, you can start with zero demand and request batches of elements:

~~~java
StepVerifier.create(Flux.range(1, 3), 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
~~~

This testing style verifies that the Publisher emits data only after receiving demand and finally sends the expected completion signal. Similar tests can be written for error branches, empty streams, and cancellation to cover all lifecycle states the application must handle.

## 9. Common Issues When Reading and Handling Signals

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No <code>onNext</code> observed | No Subscriber yet, no demand yet, source has not emitted, or Publisher is an empty stream. | Confirm subscription occurred, check <code>request(n)</code> and source state. |
| No <code>onComplete</code> observed | Stream is still open, source never emits a terminal signal, stream errored, or Subscriber canceled. | Also observe <code>onError</code> and cancellation; check source closing conditions. |
| Subscriber receives <code>onError</code> | An upstream operation threw an unrecovered error. | Read the stack trace and decide on retry, fallback, or propagating the error to the caller. |
| Data processed multiple times | Multiple subscriptions occurred or the source is connected to multiple Subscribers. | Check where <code>subscribe()</code> is called and the cold/hot behavior of the source. |
| Stream slows down under load | Blocking callback or Subscriber requesting data faster than it can process. | Shorten callbacks, review schedulers, and apply appropriate demand. |

When debugging, identify the last signal the Subscriber received, then trace upward through the Publisher and pipeline operators. Logging in <code>doOnSubscribe</code>, <code>doOnNext</code>, <code>doOnError</code>, and <code>doOnComplete</code> helps observe each stage; use <code>doFinally</code> when you need to distinguish completion, error, and cancellation.

## 10. Takeaways

- <code>onSubscribe</code> hands over the Subscription so the Subscriber can request data or cancel the subscription.
- <code>onNext</code> carries each element and is bounded by demand.
- <code>onError</code> terminates the stream due to error; recover with appropriate operators or propagate the error to the caller.
- <code>onComplete</code> terminates the stream normally, even when the stream emits no elements.
- <code>cancel()</code> is a cancellation operation, not synonymous with completion.
- In RSocket, these signals help applications manage request-response, request-stream, and request-channel lifecycles; backpressure coordinates with flow control to regulate realtime data.
