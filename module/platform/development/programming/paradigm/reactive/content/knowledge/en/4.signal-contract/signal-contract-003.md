# Signal Contract

## Distinguishing Normal Completion, Error, and Cancellation

A reactive pipeline does not only transmit data elements. It also communicates whether the stream has ended normally, ended due to an error, or the subscriber no longer wants to receive data. These three situations carry different meanings and lead to different handling in a Java application.

In Reactive Streams, **onComplete** and **onError** are the two terminal signals sent by the Publisher to the Subscriber. Cancellation is requested by the Subscriber via **Subscription.cancel()**. Cancellation controls data delivery and is not a terminal signal sent to the Subscriber. Understanding this boundary helps design Project Reactor pipelines with a proper lifecycle, release resources, and handle errors intentionally.

### 1. Signal lifecycle of a subscription

After a Subscriber subscribes to a Publisher, the Publisher provides a **Subscription** through **onSubscribe**. The Subscriber uses this object to request data or cancel the subscription. A subscription may emit zero or more elements, then terminate with exactly one of two signals: **onComplete** or **onError**.

| Signal or operation | Direction | Meaning |
| --- | --- | --- |
| **onSubscribe(subscription)** | Publisher → Subscriber | Provides the subscription so the subscriber can control demand and lifecycle |
| **request(n)** | Subscriber → Publisher | Requests up to n additional elements |
| **onNext(value)** | Publisher → Subscriber | Delivers one data element |
| **onComplete()** | Publisher → Subscriber | Normal termination; no further elements |
| **onError(error)** | Publisher → Subscriber | Error termination |
| **cancel()** | Subscriber → Publisher | Requests to stop delivering data for the subscription |

General sequence:

~~~text
Subscriber                         Publisher
    |                                  |
    |------------ subscribe() -------->|
    |<--------- onSubscribe(sub) ------|
    |                                  |
    |------------ request(2) --------->|
    |<----------- onNext(A) -----------|
    |<----------- onNext(B) -----------|
    |                                  |
    |<----------- onComplete() --------|  or
    |<----------- onError(error) ------|
~~~

The Publisher must send **onSubscribe** before other signals. Afterward it may emit zero or more **onNext** signals, then emit a terminal signal. **onComplete** and **onError** are mutually exclusive: a subscription cannot end both normally and with an error. After a terminal signal, the Publisher must not send any more signals for that subscription.

Signals must be serialized under the Reactive Streams contract. A Subscriber should not assume each callback always runs on the same thread; the library may dispatch signals across schedulers. Even so, thread dispatching does not change the meaning of a terminal signal.

### 2. Normal completion: onComplete

**onComplete()** indicates that the Publisher has finished emitting data and ended normally. The Subscriber does not need to request more elements after this signal. Completion can happen after many elements, after one element, or immediately with no elements at all.

Example of a stream emitting three states:

~~~java
Flux<String> orderStates =
    Flux.just("CREATED", "PAID", "SHIPPED");

orderStates.subscribe(
    state -> System.out.println("State: " + state),
    error -> System.err.println("Error: " + error.getMessage()),
    () -> System.out.println("Received all states")
);
~~~

The Subscriber receives three **onNext** signals, followed by **onComplete**. The completion callback runs only when the source finishes normally. It is appropriate for work that depends on the entire stream having finished, such as recording that a data import batch has completed processing.

An empty stream also completes normally:

~~~java
Mono<Order> lookup = Mono.empty();

lookup.subscribe(
    order -> display(order),
    error -> showFailure(error),
    () -> showNotFound()
);
~~~

**Mono.empty()** emits no **onNext**, yet still emits **onComplete**. Therefore, completion does not mean the subscriber has necessarily received a value. In the lookup example, the application can interpret an empty result as "not found," depending on the service layer's contract.

### 3. Error termination: onError

**onError(error)** indicates that the Publisher cannot continue emitting data because of an error. This is a terminal signal. After the Subscriber receives **onError**, that subscription emits no further **onNext** or **onComplete**.

Example:

~~~java
Flux<Integer> parsedValues =
    Flux.just("12", "7x", "25")
        .map(Integer::parseInt);

parsedValues.subscribe(
    value -> System.out.println("Value: " + value),
    error -> System.err.println(
        "Failed to parse data: " + error.getMessage()
    ),
    () -> System.out.println("Completed")
);
~~~

The Publisher emits **12**, then converting **"7x"** throws **NumberFormatException**. Reactor turns that error into **onError**; the element **"25"** is not processed in the current subscription and the normal completion callback does not run.

In reactive programming, errors propagate through the Publisher's signal channel. An error is not simply an exception thrown back up through every function call as in synchronous code. Therefore, you must place an error-handling strategy in the pipeline or provide an error callback when subscribing. Without a proper error handler at the subscription point, Reactor may pass the error to the library's default error-handling mechanism.

### 4. Error recovery and the meaning of the final signal

A recovery operator can replace an error with a fallback value or another Publisher. When recovery succeeds, downstream can receive replacement data and terminate with **onComplete**. This means the error has been handled within the pipeline; it is no longer propagated as an error terminal signal to the final subscriber.

Example using **onErrorResume**:

~~~java
Flux<Integer> values =
    Flux.just("12", "7x", "25")
        .map(Integer::parseInt)
        .onErrorResume(
            NumberFormatException.class,
            error -> Flux.just(-1)
        );

values.subscribe(
    value -> System.out.println("Value: " + value),
    error -> System.err.println("Pipeline failed: " + error),
    () -> System.out.println("Pipeline completed")
);
~~~

The result is **12**, then **-1** from the fallback Publisher, followed by normal completion. The element **"25"** is still not processed because the error already terminated the current upstream source; **onErrorResume** switches to the fallback Publisher at the failure point. If the fallback Publisher also emits an error, downstream receives **onError**.

Some commonly used operators:

| Operator | Behavior |
| --- | --- |
| **onErrorReturn(value)** | Replaces the error with a fallback value and completes |
| **onErrorResume(error → publisher)** | Switches to a fallback Publisher selected based on the error |
| **retry(n)** | Re-subscribes to upstream on error, up to n retry attempts |
| **timeout(duration)** | Emits a timeout error if no matching signal arrives within the specified duration |

Retry must be used carefully. Each retry usually creates a new subscription to upstream; elements already emitted before the error may be emitted again. If the pipeline has already performed data writes, charged money, or sent requests to external services, retrying may repeat side effects. Only retry when the operation is safe to repeat, uses an idempotency key, or has an appropriate reconciliation mechanism. You should set limits and backoff intervals rather than retrying indefinitely.

### 5. Cancellation: Subscriber no longer wants more data

Cancellation occurs when the Subscriber calls **Subscription.cancel()** to ask the Publisher to stop transmitting data. This is a control operation from the Subscriber, not **onComplete** or **onError**. When a Subscriber actively cancels, it does not receive an alternate terminal signal notifying it that it was "cancelled."

In Reactor, calling **subscribe** typically returns a **Disposable**. Calling **dispose()** cancels the corresponding subscription:

~~~java
Disposable subscription =
    Flux.interval(Duration.ofSeconds(1))
        .doOnCancel(() -> System.out.println("Source received cancel request"))
        .subscribe(
            tick -> System.out.println("Tick: " + tick),
            error -> System.err.println("Error: " + error),
            () -> System.out.println("Normal completion")
        );

// When the screen or component no longer needs data:
subscription.dispose();
~~~

After dispose, the source receives the cancellation request and stops emitting data for the subscription when possible. The **onComplete** callback does not run just because the subscriber disposed. **doOnCancel** can observe the cancel operation at its position in the pipeline.

Cancellation can occur while a signal is in transit or waiting to be processed. Under the contract, the Publisher must eventually stop sending signals after receiving a cancellation request; the Subscriber must still tolerate an **onNext** signal that was already in flight at the moment **cancel** was called. Therefore, do not treat cancellation as a synchronous boundary that guarantees all running work immediately vanishes.

### 6. Cancellation vs. completion from limiting operators

One common point of confusion is operators that limit the number of elements. For example:

~~~java
Flux<Integer> firstThree =
    Flux.range(1, 100)
        .take(3);

firstThree.subscribe(
    value -> System.out.println(value),
    error -> System.err.println(error),
    () -> System.out.println("Received three elements")
);
~~~

**take(3)** allows downstream to receive only three elements. Once that count is reached, the operator cancels the upstream subscription to stop pulling further elements, while emitting **onComplete** downstream. Thus, the same internal operation can produce two outcomes on the two sides:

- Upstream receives cancellation because downstream needs no more data.
- Downstream receives completion because the **take** publisher has completed its assigned work.

This does not mean every cancellation turns into completion. If the final subscriber itself calls **cancel** or **dispose**, that subscriber does not receive **onComplete** as a result of its own cancellation action.

### 7. Cleaning up resources according to the lifecycle

A reactive source may hold a socket, database cursor, listener, or background task. Resources must be released when the stream completes, errors, or is cancelled. Putting cleanup solely inside the **onComplete** callback is insufficient, because that callback does not run when the subscription is cancelled or terminates with an error.

Reactor provides **doFinally** to observe all three termination modes:

~~~java
Flux<OrderEvent> events =
    orderEventSource.events()
        .doFinally(signalType ->
            resourceTracker.finish(signalType)
        );
~~~

**SignalType** indicates whether the stream ended via **ON_COMPLETE**, **ON_ERROR**, or **CANCEL**. This hook is useful for logging, metrics, and simple resource cleanup. For resources with an asynchronous lifecycle such as connections or transactions that must be closed via a publisher, use appropriate resource-management APIs such as **usingWhen** to describe both opening and closing.

When building an adapter from external callbacks, bind listener unregistration to cancellation/disposal. Otherwise, the consumer may have left the screen while the source still retains the listener and continues emitting events, causing resource leaks or retaining unnecessary references.

### 8. Testing the three cases with StepVerifier

Reactive pipeline tests should verify both elements and terminal signals. **StepVerifier** in the **reactor-test** module lets you describe what the subscriber expects.

Testing normal completion:

~~~java
StepVerifier.create(Flux.just("CREATED", "PAID"))
    .expectNext("CREATED", "PAID")
    .verifyComplete();
~~~

Testing error termination:

~~~java
StepVerifier.create(Mono.error(new IllegalStateException("database unavailable")))
    .expectErrorMessage("database unavailable")
    .verify();
~~~

Testing cancellation:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.create(
        Flux.<Long>never()
            .doOnCancel(() -> cancelled.set(true))
    )
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
~~~

In the last test, **thenCancel()** instructs StepVerifier to cancel the subscription. The **doOnCancel** hook confirms that the cancel request reached the pipeline. Do not use **verifyComplete()** for this case, because cancellation is not completion.

### 9. Choosing behavior aligned with business semantics

When designing a pipeline, determine the meaning of each final outcome:

- Use **onComplete** when the source has finished delivering data per contract, even when there are no elements.
- Use **onError** to represent an error that prevents the pipeline from continuing along the current flow.
- Use **onErrorReturn** or **onErrorResume** when there is a clear recovery option valid for the business domain.
- Use bounded retry when the operation can be safely repeated and the error is likely transient.
- Use cancellation when the consumer no longer cares about the result or the component owning the subscription is shutting down.
- Clean up resources for completion, error, and cancellation alike.

In the Java reactive ecosystem, completion, error, and cancellation define the lifecycle boundaries of a data stream. Distinguishing them properly prevents the application from reporting success when an operation was cancelled, ignoring genuine errors, or holding onto resources after the subscriber has stopped caring. This is the foundation for building and testing **Mono**/**Flux** pipelines with clear behavior.
