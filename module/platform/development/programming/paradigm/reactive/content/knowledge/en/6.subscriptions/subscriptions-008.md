# Observing Lifecycles with Pre- and Post-Signal Hooks

A reactive pipeline can emit data, complete, error, or be cancelled. When operating an application, we often need to log, measure duration, count elements, track demand, and release resources at specific points in that lifecycle. Project Reactor provides observation operators (side-effect hooks) to perform these tasks right at the desired position in the pipeline.

This lesson belongs to the **Subscriptions** chapter of the **REACTIVE_PROGRAMMING** module. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the lifecycle observation techniques covered here support using Mono, Flux, operators, schedulers, error handling, and Java pipeline testing.

## Learning Objectives

After this lesson, you will be able to:

- Identify when hooks are invoked relative to the signals they observe.
- Choose the right hook to track subscription, demand, elements, errors, completion, and cancellation.
- Distinguish hooks that run before a signal travels downstream from hooks that run after a terminal signal has propagated downstream.
- Explain why a hook's position in the pipeline changes the data and signals it observes.
- Use doFinally to record termination state, including when a subscription is cancelled.
- Test hook behavior with StepVerifier and avoid placing heavy side effects on the reactive processing path.

## 1. What Are Observation Hooks?

Operators such as map, filter, and flatMap transform data or how Publishers are combined. In contrast, operators starting with doOn, along with doAfterTerminate and doFinally, primarily attach a side action when an event occurs. Side actions are typically used for logging, metrics, tracing, auditing, or cleaning up observation state.

Example:

~~~java
Flux<Integer> numbers =
    Flux.range(1, 3)
        .doOnNext(value -> log.info("Source emitted {}", value))
        .map(value -> value * 10)
        .doOnNext(value -> log.info("After map: {}", value));
~~~

The two doOnNext hooks do not observe the same values. The hook before map sees 1, 2, 3; the hook after map sees 10, 20, 30. Both observe elements at their respective positions in the chain.

A hook does not create a subscription on its own. A Publisher executes the pipeline only when a subscriber subscribes, and a hook triggers only when a signal passes through the position where the hook is placed. Therefore, declaring a Flux without subscribing—or without another subscriber activating it—will not cause those pipeline hooks to run.

Hooks generally do not replace business processing. They are suited for observation and recording. If you need to transform values, use transformation operators; if you need to recover from errors, use error-handling operators like onErrorResume or onErrorReturn.

The code snippets below illustrate Reactor usage. Names such as log, customerRepository, Customer, and remoteSource represent application loggers or components; replace them with your project's actual types and beans.

## 2. Observing at Subscription Time and Data Request Time

### doOnSubscribe: When Subscription Passes Through the Pipeline

doOnSubscribe receives the Subscription at the hook's position when a subscriber subscribes:

~~~java
Flux<Integer> source =
    Flux.range(1, 3)
        .doOnSubscribe(subscription ->
            log.info("New subscription: {}", subscription)
        );
~~~

This hook is useful for counting subscriptions, attaching trace information, or recording a new consumption session. It is not the right place to process individual elements because it relates only to the subscription event.

A Publisher can be subscribed to multiple times. With a cold source like Flux.range, each subscription usually starts a new execution and the corresponding doOnSubscribe hook is invoked for that run. If an operator such as retry causes upstream to be re-subscribed, a hook placed upstream of retry can run again on each attempt.

Do not assume doOnSubscribe always runs only once across a Flux object's entire lifetime. Execution count depends on the actual number of subscriptions and the hook's position relative to operators that can re-subscribe upstream.

### doOnRequest: Observing Demand

doOnRequest is invoked when that position receives a data request from downstream:

~~~java
Flux<Integer> source =
    Flux.range(1, 10)
        .doOnRequest(n -> log.info("Demand received: {}", n));
~~~

The parameter n is the number of elements requested in that request call. Each request can be observed individually; multiple requests accumulate into total demand under the Subscription contract. If a subscriber requests Long.MAX_VALUE, that is an unbounded request.

Distinguish between demand at the final subscriber and requests that intermediate operators send upstream. Operators can prefetch, buffer, or adjust demand to perform their work. Consequently, doOnRequest placed at different positions may record different values.

The following example actively controls demand using BaseSubscriber:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5)
    .doOnRequest(n -> log.info("Source received request: {}", n))
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(2);
        }

        @Override
        protected void hookOnNext(Integer value) {
            log.info("Processed {}", value);
            request(1);
        }
    });
~~~

The subscriber requests two elements initially, then requests one more element after each processing step. The doOnRequest hook observes the request calls at the hook's position. In this example, the finite source has five elements so the subscription completes once all elements are consumed.

If you use a simple Consumer overload of subscribe, Reactor typically requests unbounded data. When learning or measuring backpressure, use BaseSubscriber or StepVerifier with a controlled initial request to observe meaningful demand.

## 3. Observing Emitted Elements

### doOnNext: Before onNext Travels Downstream

doOnNext runs when an element is emitted at the hook's position. The side action executes before the corresponding onNext signal is forwarded downstream:

~~~java
Flux<Integer> result =
    Flux.range(1, 3)
        .doOnNext(value -> log.info("Received from source: {}", value))
        .map(value -> value * 10)
        .doOnNext(value -> log.info("Value after transform: {}", value));
~~~

The first hook records values from the source. The second hook records values after map. This lets you place metrics or logs at specific boundaries: before transformation, after filtering, or after combining data.

doOnNext does not modify the emitted element. If you need to alter values, use map; if you need to drop elements conditionally, use filter. Avoid using hooks to silently mutate business state, as that makes pipelines harder to understand and test.

### doOnEach: Observing Signals as Signal Objects

doOnEach receives a Signal object representing the signal emitted by the pipeline. It is useful when you want to consolidate observing onNext, onError, and onComplete in one place:

~~~java
Flux<String> names =
    Flux.just("An", "Binh")
        .doOnEach(signal -> {
            if (signal.isOnNext()) {
                log.info("Value: {}", signal.get());
            } else if (signal.isOnError()) {
                log.error("Stream error", signal.getThrowable());
            } else if (signal.isOnComplete()) {
                log.info("Source completed");
            }
        });
~~~

Signal provides the signal type and its associated payload. Only call get() when Signal is onNext; only read getThrowable() when Signal is onError. A completion signal carries no data element. Do not assume every Signal holds a value.

Signal can also provide Reactor's ContextView for observing contextual data attached to the subscription, such as a correlation ID. Context belongs to the subscription and has its own propagation rules; it is not an ordinary ThreadLocal variable. When logging or tracing, read the context at the right position and avoid putting sensitive data into logs.

## 4. Observing Errors and Completion

A pipeline can terminate normally with onComplete or abnormally with onError. These two signals are mutually exclusive for a single subscription.

### doOnError: Recording Errors Before Forwarding

doOnError runs when the pipeline encounters an error at the hook's position. It is suitable for logging, incrementing error counters, or attaching diagnostic details:

~~~java
Mono<Customer> customer =
    customerRepository.findById(customerId)
        .doOnError(error ->
            log.error("Failed to load customer {}", customerId, error)
        );
~~~

doOnError only observes the error. It does not turn the error into a successful result and does not recover the pipeline. The error continues downstream unless another error-handling operator intercepts it.

If you want to switch to a default value or fallback source, use a recovery operator:

~~~java
Mono<Customer> customer =
    customerRepository.findById(customerId)
        .doOnError(error -> log.warn("Using fallback data", error))
        .onErrorResume(error -> customerCache.findById(customerId));
~~~

The hook records the initial error. onErrorResume decides to replace the error branch with another Publisher. If the fallback Publisher succeeds, the final subscriber can receive the fallback value and onComplete instead of the original onError.

### doOnComplete: Observing Normal Completion of Flux

doOnComplete is invoked when a Flux completes normally, before the completion signal is forwarded downstream:

~~~java
Flux<Integer> values =
    Flux.range(1, 3)
        .doOnComplete(() -> log.info("Finished emitting all data"));
~~~

This hook does not run when the stream ends with an error, nor does it run simply because the subscriber cancelled the subscription. It is appropriate for recording a normal completion run.

With Mono, doOnSuccess is commonly used to observe successful completion. The doOnSuccess Consumer receives the value if Mono emits an element; if Mono completes empty, the passed argument is null. This null value is only how empty state is represented in the doOnSuccess callback, not a null element emitted via onNext.

~~~java
Mono<Customer> customer =
    customerRepository.findById(customerId)
        .doOnSuccess(value -> {
            if (value == null) {
                log.info("Customer not found");
            } else {
                log.info("Loaded customer {}", value.id());
            }
        });
~~~

### doAfterTerminate: After the Terminal Signal Has Propagated Downstream

doAfterTerminate runs after the onComplete or onError signal has been forwarded to the subscriber:

~~~java
Flux<Integer> values =
    Flux.range(1, 3)
        .doAfterTerminate(() -> log.info("Terminal signal has been forwarded downstream"));
~~~

The name emphasizes timing after termination has been propagated. This hook is not invoked when a subscription is merely cancelled. Therefore, if you need to observe completion, error, and cancellation alike, doFinally is more suitable.

## 5. doFinally: Observing All Termination Types

doFinally is the general-purpose hook for observing a subscription's termination state. The callback receives a SignalType indicating whether the chain ended via onComplete, onError, or cancel:

~~~java
Flux<Integer> values =
    Flux.range(1, 10)
        .doFinally(signalType ->
            log.info("Subscription ended with {}", signalType)
        );
~~~

Common types to distinguish:

| SignalType | Meaning |
|---|---|
| ON_COMPLETE | Source completed normally |
| ON_ERROR | Source terminated due to error |
| CANCEL | Downstream cancelled the subscription |

doFinally runs after the terminal signal has been forwarded downstream. For cancellation, the hook is invoked after the cancellation operation is performed at that position. This makes doFinally useful for stopping timers, ending tracing spans, or recording the final outcome of a consumption run.

Example measuring how long a subscription lives:

~~~java
AtomicLong startedAt = new AtomicLong();

Flux<Integer> measured =
    Flux.range(1, 100)
        .doOnSubscribe(subscription -> startedAt.set(System.nanoTime()))
        .doFinally(signalType -> {
            long elapsed = System.nanoTime() - startedAt.get();
            log.info("Finished with {}, duration {} ns", signalType, elapsed);
        });
~~~

The example illustrates simple measurement for a single subscription. If the same Publisher object is used concurrently by multiple subscribers, do not store start times in a shared AtomicLong like above because subscriptions can overwrite one another's data. Create per-subscription state, for example using Flux.defer or Mono.defer to initialize measurement variables per subscription.

doFinally is an observation hook. If you need to manage the lifecycle of a resource tied to a publisher, consider dedicated operators such as using or usingWhen so allocation and release are bound to subscription, completion, error, and cancellation according to the proper resource contract.

## 6. Comparing Hooks by Timing

The table below helps select a hook based on the event to observe:

| Need | Appropriate hook | Timing and limitations |
|---|---|---|
| Count subscriptions | doOnSubscribe | When Subscription passes the hook position |
| Track requested data volume | doOnRequest | When request passes the hook position |
| Record each element | doOnNext | When element reaches the hook, before onNext goes downstream |
| Observe multiple signal types | doOnEach | When onNext, onError, or onComplete passes the hook |
| Log errors | doOnError | Before onError is forwarded downstream |
| Record normal Flux completion | doOnComplete | Before onComplete is forwarded downstream |
| Record Mono success | doOnSuccess | When Mono succeeds; null value if completed empty |
| Action after complete or error | doAfterTerminate | After terminal signal is forwarded downstream; excludes cancel |
| Record cancellation | doOnCancel | When downstream cancels the subscription |
| Record all termination types | doFinally | After complete, error, or cancel; receives SignalType |

Several hooks have similar names yet different timing. doOnComplete and doOnError run before the terminal signal travels downstream. doAfterTerminate runs after complete or error has traveled downstream. doFinally also runs after termination but recognizes cancel as well. Choosing the wrong hook can cause metrics to miss cancellations or record timing before downstream finishes processing the signal.

## 7. Hook Position Determines Observation Scope

Each hook observes signals only at the position where it is placed in the chain. Consider this example:

~~~java
Flux<Integer> pipeline =
    Flux.range(1, 3)
        .doOnNext(value -> log.info("A - source: {}", value))
        .map(value -> value * 10)
        .doOnNext(value -> log.info("B - after map: {}", value))
        .filter(value -> value >= 20)
        .doOnNext(value -> log.info("C - after filter: {}", value));
~~~

Observed output:

| Hook point | Observed values |
|---|---|
| A - before map | 1, 2, 3 |
| B - after map | 10, 20, 30 |
| C - after filter | 20, 30 |

Hook A sees all three source elements. Hook B sees values multiplied by ten. Hook C sees only elements that pass the filter. When investigating lost or unexpectedly transformed data, placing hooks on both sides of a suspected operator helps pinpoint the boundary of change.

For requests, control signals travel in the opposite direction of data: requests flow from downstream to upstream. Thus, the position of doOnRequest matters as well. A hook placed before publishOn or flatMap may observe different demand than a hook placed after them because operators can prefetch or adjust request counts.

## 8. Retry and Multiple Subscriptions

retry can create additional subscriptions to the upstream portion to retry upon errors. Hook placement determines whether it observes each attempt or the overall outer consumption:

~~~java
Flux<Integer> retried =
    remoteSource()
        .doOnSubscribe(s -> log.info("Upstream subscribed"))
        .doOnError(error -> log.warn("An upstream attempt failed", error))
        .retry(2)
        .doOnSubscribe(s -> log.info("Subscriber subscribed to retry pipeline"));
~~~

Hooks placed before retry sit inside the upstream portion that retry re-subscribes to, so they can be invoked on every attempt. Hooks placed after retry observe subscriptions to the outer pipeline. When reading logs, distinguish upstream subscription attempts from final-subscriber subscriptions.

Similarly, doFinally placed before retry can observe the termination of each upstream attempt, including errors that trigger retries. doFinally placed after retry observes the final outcome of the pipeline after retries are exhausted or succeed. Without checking placement, completion and error metrics may be counted differently from what operators expect.

## 9. Keeping Hooks Lightweight and Safe

Hooks execute on whatever thread the pipeline is currently using as signals pass through. Therefore, side actions inside hooks must be fast, non-blocking, and not introduce significant latency.

Practical guidelines:

- Use low-overhead loggers and metric counters; avoid making synchronous HTTP calls or database queries directly inside doOnNext.
- Do not use hooks to perform mandatory business work whose outcome depends on whether the hook ran. Hooks are observation tools; business logic belongs in data-processing operators.
- Do not throw exceptions from hook callbacks. Errors raised inside side effects can alter the pipeline result and mask the original error.
- Do not hold mutable state shared across multiple subscriptions without synchronization. Use defer to create separate state per subscription.
- Do not assume cancel will invoke doOnComplete or doAfterTerminate. Use doOnCancel or doFinally to record cancellations.
- Do not log personal data, tokens, or sensitive content merely because a hook can inspect elements.

Example creating a separate timer per subscription:

~~~java
Flux<Long> measured =
    Flux.defer(() -> {
        AtomicLong startedAt = new AtomicLong();

        return Flux.interval(Duration.ofMillis(100))
            .doOnSubscribe(subscription ->
                startedAt.set(System.nanoTime())
            )
            .doFinally(signalType -> {
                long elapsed = System.nanoTime() - startedAt.get();
                log.info("Subscription ended: {}, {} ns",
                    signalType, elapsed);
            });
    });
~~~

On each subscribe, defer creates a new AtomicLong. Independent subscribers therefore do not overwrite each other's timestamps. Flux.interval is an unbounded source; to finish the example, downstream can use take or cancel.

## 10. Testing Hook Behavior

Hooks are an observable part of pipeline behavior, so they can be tested by recording invocation counts or signal types. StepVerifier allows controlling demand and cancelling subscriptions deterministically.

### Testing an Element-Tracking Hook

~~~java
AtomicInteger observed = new AtomicInteger();

Flux<Integer> source =
    Flux.range(1, 3)
        .doOnNext(value -> observed.incrementAndGet());

StepVerifier.create(source)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertEquals(3, observed.get());
~~~

The test verifies that the pipeline emits three elements and the hook is invoked three times.

### Testing a Cancellation-Aware Hook

~~~java
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Integer> source =
    Flux.range(1, 5)
        .doFinally(finalSignal::set);

StepVerifier.create(source)
    .expectNext(1)
    .thenCancel()
    .verify();

assertEquals(SignalType.CANCEL, finalSignal.get());
~~~

After receiving the first element, StepVerifier cancels the subscription. doFinally records SignalType.CANCEL. This test helps catch cases where doOnComplete is used to count all terminations, missing cancelled runs.

### Testing Demand

~~~java
AtomicLong requested = new AtomicLong();

Flux<Integer> source =
    Flux.range(1, 3)
        .doOnRequest(requested::addAndGet);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assertEquals(2L, requested.get());
~~~

In this simple synchronous source example, the subscriber starts with zero demand, then requests two elements and cancels. The hook at the source records the request amount delivered to that position. In pipelines with prefetching or demand-adjusting operators, the observed value may differ from the request sent by StepVerifier; when testing, place the hook at the exact boundary to verify.

## 11. Practice Exercise

An API returns Flux<Order> from an order service. The pipeline filters out cancelled orders, transforms data into OrderSummary, and sends results to an HTTP subscriber. Operations needs to track subscription count, elements passing through each step, service errors, completion timing, and cancellations when clients disconnect.

Design hook placements and explain your choices:

1. Where should doOnSubscribe be placed to count subscriptions to the pipeline?
2. How should doOnNext be placed before and after filter/map to distinguish orders received from the source, remaining orders, and created OrderSummary items?
3. Use doOnError to record source errors. If business rules allow returning an empty list when the service fails, which operator should be used for recovery?
4. Use doOnComplete to count normal completions and doFinally to record ON_COMPLETE, ON_ERROR, and CANCEL alike.
5. Where should doOnRequest be placed to observe demand from the HTTP subscriber? Which intermediate operators could alter the observed request count?
6. Write a StepVerifier test verifying that the doFinally hook receives CANCEL when the client cancels after one element.

A good design clearly distinguishes data flowing through the pipeline, demand propagating back upstream, and subscription termination states. Keep hooks short, place them at the boundaries to observe, and test completion, error, and cancellation cases alike.

## Conclusion

Reactor hooks let you observe a pipeline's lifecycle at specific points. doOnSubscribe and doOnRequest track subscriptions and demand; doOnNext and doOnEach observe data and signals; doOnError and doOnComplete record the two signal terminations; doAfterTerminate runs after complete or error; doFinally includes cancel as well. By placing hooks in the right positions, understanding signal propagation order, and keeping side effects lightweight, you can build reliable logging, metrics, and tracing while keeping reactive processing clear.
