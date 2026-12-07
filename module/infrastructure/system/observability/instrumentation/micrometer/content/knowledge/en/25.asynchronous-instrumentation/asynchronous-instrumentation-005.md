# Distinguishing Mono or Flux Assembly Time from Subscription and Execution Time

In Reactor, a method returning **Mono** or **Flux** typically only creates a description of a processing pipeline. Calling the method and receiving a publisher does not mean data has been loaded, queries have been sent, or tasks have finished running. With most cold publishers, work only begins when a Subscriber subscribes. Signals then flow through the operator chain and may continue asynchronously on different threads.

The difference between **assembly time** (when the publisher is constructed), **subscription time** (when subscription occurs), and **signal time** (when signals are emitted) directly affects business logic, the number of external system calls, and how metrics are measured. Placing a Timer around a method that creates a Mono may measure only pipeline assembly time and stop before the actual work begins.

## 1. Three phases in the Reactor lifecycle

A reactive sequence typically goes through three phases:

| Phase | What happens? | Example |
|---|---|---|
| Assembly time | Create the publisher and chain operators into a pipeline | Calling Mono.defer, map, flatMap, timeout |
| Subscription time | Subscriber subscribes; subscription propagates upstream to the source | Calling subscribe or WebFlux framework subscribing to the publisher |
| Signal/execution time | Source emits onNext, onError, or onComplete; operators process signals | Sending an HTTP request, reading a database, transforming data |

The diagram below illustrates the typical order for a cold publisher:

~~~mermaid
sequenceDiagram
    participant App as Application code
    participant P as Mono/Flux
    participant S as Subscriber
    participant Src as Source / Operator
    App->>P: Create publisher and chain operators
    Note over P: Assembly time - cold pipeline not yet running
    App-->>P: Return publisher to caller
    S->>P: subscribe()
    P->>Src: Propagate subscription upstream
    Note over S,Src: Subscription time
    Src-->>S: onSubscribe
    Src->>Src: Execute work
    Src-->>S: onNext / onError / onComplete
    Note over S,Src: Signal time
~~~

In a WebFlux application, the framework is usually the party that subscribes to the publisher after the controller returns a Mono or Flux. Thus, the controller method may have already returned while the HTTP response body is still being produced and sent.

Not every publisher is cold or waits for a subscriber to start. Hot sources, sinks, or connected publishers can emit data independently of subscribers. Therefore, identify the publisher type and actual work boundary before drawing conclusions about execution timing.

## 2. Assembly time: creating a pipeline does not mean executing it

Calls like map, filter, flatMap, timeout, and doOnNext typically create a new operator describing how to process signals. Lambdas passed to operators usually do not run at assembly time.

~~~java
AtomicInteger mapped = new AtomicInteger();

Mono<Integer> result = Mono.just(10)
    .map(value -> {
        mapped.incrementAndGet();
        return value * 2;
    });

System.out.println(mapped.get()); // 0
~~~

When `result` is created, Reactor has a pipeline consisting of the Mono.just source and the map operator. The function inside map runs only when there is a subscription and the source emits data.

However, Java expressions passed as arguments are still evaluated immediately by Java when the method is called. This is the source of many bugs when using Mono.just:

~~~java
Mono<Customer> customer = Mono.just(customerClient.loadCustomer(id));
~~~

The `loadCustomer` method is called immediately while constructing the publisher. Mono.just merely holds the already-computed result. If `loadCustomer` performs synchronous I/O, the I/O occurs at assembly time and can block the thread creating the publisher.

This does not mean Mono.just emits onNext before there is a subscriber. A subscriber still needs to subscribe to receive the signal; what happens early is that Java evaluates the argument expression and Mono captures that value.

Similarly, Flux.just receives values already evaluated before Flux.just is called:

~~~java
Flux<String> names = Flux.just(loadName(1), loadName(2), loadName(3));
~~~

The three `loadName` calls execute immediately when the expression above runs. Flux merely replays the already-created values when a subscriber subscribes.

## 3. Subscription time: when does the work start?

With a cold publisher, each new subscriber triggers a fresh subscription to the source. Factories like fromCallable, fromSupplier, and defer allow deferring value or publisher creation until subscription.

~~~java
Mono<Customer> customer = Mono.fromCallable(
    () -> customerClient.loadCustomer(id)
);
~~~

Here the lambda is not invoked when creating the Mono. When a subscriber subscribes, Reactor calls the Callable to produce the result. If there is no subscriber, `loadCustomer` does not run.

Use defer when you also need to defer creation of the inner publisher:

~~~java
Mono<Customer> customer = Mono.defer(
    () -> customerClient.loadCustomerReactive(id)
);
~~~

The defer supplier is called for each subscriber. The publisher returned from the supplier is then subscribed to run the actual processing chain.

We can compare the three approaches:

| Creation method | When source expression runs | Re-runs for each subscriber? |
|---|---|---|
| Mono.just(load()) | Immediately at assembly | No; all subscribers receive the captured value |
| Mono.fromCallable(() -> load()) | When source is subscribed | Yes, independently per subscription |
| Mono.defer(() -> createMono()) | Mono-creating supplier runs on subscribe | Yes, each subscription receives a newly created publisher |

Invocation counting example:

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<Integer> eager = Mono.just(calls.incrementAndGet());
Mono<Integer> lazy = Mono.fromCallable(calls::incrementAndGet);
Mono<Integer> deferred = Mono.defer(
    () -> Mono.just(calls.incrementAndGet())
);
~~~

After creating these three variables, `calls` has already incremented once because `eager` calls increment immediately. The remaining two publishers have not called increment yet. Each subscription to `lazy` or `deferred` increments the counter once more.

## 4. fromCallable and defer do not automatically make work asynchronous

Deferring execution until subscription does not mean the work automatically runs on a background thread. Mono.fromCallable runs the Callable on the thread performing the subscription unless the pipeline specifies an appropriate Scheduler.

If the Callable invokes a blocking API, you can offload the source to boundedElastic:

~~~java
Mono<Customer> customer = Mono.fromCallable(
        () -> blockingCustomerClient.load(id)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

subscribeOn affects the subscription process and the upstream source. It does not turn a blocking API into a non-blocking one; it merely moves blocking work onto a more suitable Scheduler to avoid blocking the event loop.

publishOn has a different role: it switches processing of downstream signals from that operator position onward to the chosen Scheduler.

~~~java
Mono<String> result = customer
    .publishOn(Schedulers.parallel())
    .map(Customer::displayName);
~~~

You do not need to add subscribeOn or publishOn just to "trigger" a publisher. Subscription is what triggers a cold source; Schedulers only determine where parts of the pipeline execute.

## 5. Signal time: how does data flow through the pipeline?

Once a subscription is established, the source can emit one or more signals:

- **onNext**: a new data element is available.
- **onError**: the sequence terminates due to an error.
- **onComplete**: the sequence terminates normally.
- **cancel**: the subscriber requests subscription cancellation; this is a control signal flowing upstream, not a successful result.

Mono emits at most one element and terminates, or completes empty, or emits an error. Flux can emit multiple elements before terminating. With asynchronous sources like WebClient, signals may arrive after some time and on a different thread.

~~~java
Flux<String> names = Flux.just("an", "binh", "chi")
    .doOnSubscribe(subscription -> log.info("Subscribed"))
    .map(String::toUpperCase)
    .doOnNext(name -> log.info("Received {}", name))
    .doOnComplete(() -> log.info("Completed"));
~~~

The callbacks doOnSubscribe, doOnNext, and doOnComplete are invoked only when there is a subscription and the corresponding signals occur. Creating the `names` variable prints no logs.

Backpressure also affects emission pacing. A subscriber can request a specific number of elements; a demand-respecting source emits according to the requested count. Thus, the interval between subscription and the first signal can include waiting for demand, scheduling, or I/O.

## 6. Cold publishers and hot publishers

A cold publisher typically generates fresh data for each subscriber. Example:

~~~java
Flux<Integer> numbers = Flux.range(1, 3)
    .doOnNext(value -> log.info("Generated {}", value));

numbers.subscribe(value -> log.info("Subscriber A: {}", value));
numbers.subscribe(value -> log.info("Subscriber B: {}", value));
~~~

The pipeline runs twice. Each subscriber receives elements 1, 2, 3 and doOnNext is invoked three times per subscription.

A hot publisher can emit data regardless of subscriber count. Late subscribers may receive only elements emitted after they subscribe.

~~~java
Sinks.Many<String> sink =
    Sinks.many().multicast().directBestEffort();

Flux<String> events = sink.asFlux();

events.subscribe(value -> log.info("A: {}", value));
sink.tryEmitNext("created").orThrow();

events.subscribe(value -> log.info("B: {}", value));
sink.tryEmitNext("updated").orThrow();
~~~

Subscriber A receives both `created` and `updated`. Subscriber B receives only `updated` because it subscribed after `created` was emitted.

Do not assume every Mono or Flux is cold. Some operators change sharing behavior:

| Operator or source | Key behavior |
|---|---|
| Mono.just / Flux.just | Captures values at assembly time and emits them to subscribers |
| Mono.defer / Flux.defer | Creates an inner source per subscription |
| share() | Shares one upstream subscription among concurrent subscribers after connecting |
| cache() | Retains and replays received signals to subsequent subscribers |
| replay() | Can replay part or all of emitted signals |
| Sinks.Many | Allows pushing signals into a publisher according to sink policy |

`share` and `cache` change how many times upstream work runs. A shared publisher may call an external system only once even with multiple subscribers.

## 7. Multiple subscribers can multiply metric counts

With a cold publisher, each subscription typically triggers a new execution. If the same Mono is subscribed twice, the HTTP or database call inside may run twice.

~~~java
AtomicInteger requests = new AtomicInteger();

Mono<String> source = Mono.fromCallable(() -> {
    requests.incrementAndGet();
    return "ok";
});

source.subscribe();
source.subscribe();
~~~

`requests` equals 2 after two subscriptions. If instrumentation is placed inside the cold pipeline, metrics are usually recorded twice as well.

With a cached publisher, the source may execute only once while multiple subscribers receive the cached result. Distinguish two questions:

- Do you want to measure how many times the upstream work actually runs?
- Do you want to measure how many subscribers received or waited for the result?

Place instrumentation **before share/cache** to measure the upstream execution lifecycle. Place instrumentation **after share/cache** to measure each downstream subscription. Operator placement determines what the numbers mean.

Example:

~~~java
Mono<Result> sharedWork = Mono.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return Mono.defer(() -> client.fetchResult())
        .doFinally(signal -> sample.stop(
            registry.timer("remote.work.duration")
        ));
}).cache();
~~~

The Timer here measures the upstream execution shared by the cache. Later subscribers receiving the stored result do not generate a new measurement for remote work.

If you need to measure how long each subscriber waits for the result, wrap `sharedWork` downstream with a separate measurement boundary.

## 8. Why can a Timer around a Mono-returning method measure the wrong thing?

Consider a service method:

~~~java
public Mono<Order> findOrder(String id) {
    Timer.Sample sample = Timer.start(registry);

    Mono<Order> result = repository.findById(id);

    sample.stop(registry.timer("orders.lookup.duration"));
    return result;
}
~~~

The Timer stops right after the repository returns the publisher. With a cold reactive source, the database query may not have been subscribed yet. The recorded value primarily reflects publisher assembly time, not query execution and result retrieval time.

This is a problem when using imperative measurement around a method returning Mono or Flux. An AOP aspect wrapping the method call may also only see the method build a publisher and return. Do not assume a standard Timer or `@Timed` automatically waits for a reactive pipeline to finish.

Micrometer's API documentation specifically describes `@Timed` waiting for a method returning CompletionStage to complete. Mono and Flux implement Reactive Streams Publisher, not CompletionStage; therefore, do not extrapolate that guarantee to Reactor. If you want to measure until the terminal signal or cancellation of Mono/Flux, attach a Timer or Observation to the publisher itself as shown in the examples below, or use reactive instrumentation provided by the framework.

Spring WebFlux can automatically create an Observation for the HTTP server request lifecycle. That Observation measures the request at the web layer, including reactive response processing time per framework integration. It does not necessarily represent a specific business operation inside a service. If you need to measure a business operation separately, attach instrumentation to the publisher at the appropriate boundary.

## 9. Measuring the full subscription lifecycle with Timer

To measure from subscription start until publisher completion, place Timer.Sample inside defer and stop it in doFinally:

~~~java
public Mono<Customer> findCustomer(String id) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);

        return Mono.defer(() -> customerClient.findReactive(id))
            .doFinally(signalType -> {
                String outcome = switch (signalType) {
                    case ON_COMPLETE -> "complete";
                    case ON_ERROR -> "error";
                    case CANCEL -> "cancelled";
                    default -> "other";
                };

                sample.stop(
                    registry.timer(
                        "customer.lookup.duration",
                        "outcome", outcome
                    )
                );
            });
    });
}
~~~

Mono.defer creates a separate sample for each subscription. doFinally is called when the subscription completes normally, with an error, or is cancelled. Thus the Timer records both I/O wait time and pipeline processing.

The inner Mono.defer is also intentional: if the publisher-creating method throws an exception synchronously before returning a Mono, Reactor converts that exception into onError. The outer doFinally still receives the error signal and stops the sample. The same principle applies in the Flux and Observation examples.

The outcome values form a finite set: complete, error, cancelled, and other. Do not put exception messages, request IDs, or customer IDs into tags.

With Flux, the same measurement records one duration for the entire subscription, not one duration per element:

~~~java
public Flux<Event> streamEvents() {
    return Flux.defer(() -> {
        Timer.Sample sample = Timer.start(registry);

        return Flux.defer(() -> eventClient.stream())
            .doFinally(signalType -> {
                sample.stop(
                    registry.timer(
                        "events.stream.duration",
                        "termination", normalize(signalType)
                    )
                );
            });
    });
}
~~~

A Flux may emit thousands of elements, yet the Timer still records only once when the subscription ends. If you want to count elements, use a Counter inside doOnNext:

~~~java
return eventClient.stream()
    .doOnNext(event -> eventsReceived.increment());
~~~

Do not use doOnNext to stop a stream-level Timer, as that would only measure until the first element or create an unintended measurement per element.

## 10. Subscription cancellation is a distinct outcome

doFinally receives all three main termination types: ON_COMPLETE, ON_ERROR, and CANCEL. Subscription cancellation is neither success nor business error.

For example, an HTTP client may stop waiting because the user closed the connection. The Flux is cancelled and the source can stop reading data. If metrics only have success/failure, lumping cancellation into success distorts interpretation.

Classify them clearly:

| SignalType | Interpretation | Example outcome |
|---|---|---|
| ON_COMPLETE | Publisher completed normally | complete |
| ON_ERROR | Publisher terminated with an error | error |
| CANCEL | Subscriber actively cancelled | cancelled |

If you only care about the duration of normal completions, you can record the Timer on the complete branch and record a separate Counter for cancellation. If you need duration across all subscriptions, record all three outcomes as in the previous example.

Note that doFinally runs after the terminal signal has been propagated downstream. In tests, the callback may execute right after StepVerifier receives the terminal signal; if asserting callback side effects, synchronize or await the condition instead of assuming the callback always finishes before verifyComplete returns.

## 11. LongTaskTimer for long-running or unbounded publishers

Timer only records duration when a subscription ends. For long-lived Fluxes or potentially unbounded streams, dashboards show no current duration if using Timer alone.

You can use LongTaskTimer to track active subscriptions:

~~~java
public Flux<Message> consumeMessages() {
    return Flux.defer(() -> {
        LongTaskTimer.Sample active = activeStreams.start();

        return Flux.defer(() -> messageClient.consume())
            .doFinally(signalType -> active.stop());
    });
}
~~~

Each subscription starts a LongTaskTimer sample. While the stream is running, the registry publishes activeTasks, duration, and max. When the stream completes, errors, or is cancelled, the sample is stopped and leaves the active set.

LongTaskTimer does not retain history of completed durations. If you need duration analysis of streams after they finish, combine it with a separate Timer.

## 12. Retries change measurement boundaries

`retry` creates a new subscription to upstream. Therefore, where you place instrumentation determines whether you measure each attempt or the entire logical operation.

Measuring each attempt:

~~~java
Mono<Result> oneAttempt = Mono.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return Mono.defer(() -> client.call())
        .doFinally(signal -> sample.stop(
            registry.timer("client.call.attempt.duration")
        ));
});

return oneAttempt.retry(2);
~~~

Each retry resubscribes to `oneAttempt`, creating a new sample. The Timer records once per attempt, including failed attempts before a retry.

Measuring the entire operation including retries:

~~~java
return Mono.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return Mono.defer(() -> client.call())
        .retry(2)
        .doFinally(signal -> sample.stop(
            registry.timer("client.call.operation.duration")
        ));
});
~~~

Here doFinally is placed after retry, so it records once for the entire logical subscription after retries finish, fail, or are cancelled.

The two measurements answer different questions:

- Attempt duration shows how slow or error-prone each external dependency call is.
- Operation duration shows how long the user waits for the entire process with retries.

You can keep both if the meter names clearly express their meaning and outcome tags are bounded.

## 13. Observation and Reactor Context

Micrometer Observation lets you record the lifecycle of an operation so multiple ObservationHandlers can produce metrics, tracing, or logs. With a reactive pipeline, the Observation needs to start when subscription starts and stop when the publisher ends.

~~~java
public Mono<Product> findProduct(String id) {
    return Mono.defer(() -> {
        Observation observation = Observation
            .createNotStarted("catalog.product.lookup", observationRegistry)
            .lowCardinalityKeyValue("operation", "lookup")
            .start();

        return Mono.defer(() -> productClient.find(id))
            .doOnError(observation::error)
            .doFinally(signalType -> observation.stop());
    });
}
~~~

Observation is created inside defer, so each subscription has its own lifecycle. doOnError records the error; doFinally stops the Observation on complete, error, or cancel. The ObservationHandlers registered in ObservationRegistry determine which metrics or tracing data are produced.

Reactor Context is the appropriate place to attach per-subscription data such as correlation IDs or Observations. Context is not a global ThreadLocal. It is tied to the Subscriber and propagates along the subscription mechanism from downstream upward to upstream.

~~~java
Mono<String> result = Mono.deferContextual(context -> {
    String requestId = context.get("requestId");
    return Mono.just("request=" + requestId);
});

StepVerifier.create(
        result.contextWrite(context -> context.put("requestId", "req-42"))
    )
    .expectNext("request=req-42")
    .verifyComplete();
~~~

Do not assume ThreadLocal or MDC automatically follows across every Scheduler switch. If the application needs a bridge from Reactor Context to ThreadLocal to integrate legacy libraries, use Micrometer Context Propagation and check configuration per version. With Reactor 3.5.3 and later, automatic context propagation can be enabled with `Hooks.enableAutomaticContextPropagation()`; this feature requires compatible versions of Micrometer Context Propagation and Micrometer. Do not enable the hook merely because you use Mono or Flux; verify the need for context propagation and evaluate its overhead.

Micrometer documentation currently lists minimum versions for this hook as Reactor 3.5.3, Micrometer Context Propagation 1.0.3, Micrometer 1.10.8, and Micrometer Tracing 1.0.7. Projects should align versions through a compatible BOM and recheck guidance when upgrading.

## 14. Do not self-subscribe inside a service

A common mistake is calling subscribe inside a service and returning another publisher or void:

~~~java
public void refresh() {
    repository.loadAll()
        .doOnNext(this::update)
        .subscribe();
}
~~~

This creates an independent subscription managed by the service itself. The caller loses direct control over cancellation, error handling, backpressure, or completion timing of that work. In WebFlux, it can also lose association with the request lifecycle and Reactor Context.

Usually you should return the publisher so the framework or calling layer decides when to subscribe:

~~~java
public Mono<Void> refresh() {
    return repository.loadAll()
        .doOnNext(this::update)
        .then();
}
~~~

An upper-layer subscriber can compose timeout, retry, cancellation, and Observation on the same chain. In tests, StepVerifier or controlled blocking can trigger subscription. In WebFlux handlers, let the framework subscribe to the publisher instead of calling subscribe yourself.

## 15. Testing assembly and subscription with StepVerifier

StepVerifier makes it easy to test publishers without manually managing complex callbacks. An important test is confirming a cold publisher does not execute when created:

~~~java
@Test
void fromCallableRunsOnlyAfterSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<Integer> source =
        Mono.fromCallable(calls::incrementAndGet);

    assertEquals(0, calls.get());

    StepVerifier.create(source)
        .expectNext(1)
        .verifyComplete();

    assertEquals(1, calls.get());

    StepVerifier.create(source)
        .expectNext(2)
        .verifyComplete();

    assertEquals(2, calls.get());
}
~~~

Testing Mono.just shows the value is captured immediately at assembly time:

~~~java
@Test
void justCapturesValueAtAssemblyTime() {
    AtomicInteger calls = new AtomicInteger();

    Mono<Integer> source = Mono.just(calls.incrementAndGet());

    assertEquals(1, calls.get());

    StepVerifier.create(source)
        .expectNext(1)
        .verifyComplete();

    StepVerifier.create(source)
        .expectNext(1)
        .verifyComplete();

    assertEquals(1, calls.get());
}
~~~

Testing defer confirms the inner publisher is created for each subscription:

~~~java
@Test
void deferCreatesSourceForEachSubscriber() {
    AtomicInteger calls = new AtomicInteger();

    Mono<Integer> source = Mono.defer(
        () -> Mono.just(calls.incrementAndGet())
    );

    assertEquals(0, calls.get());

    StepVerifier.create(source)
        .expectNext(1)
        .verifyComplete();

    StepVerifier.create(source)
        .expectNext(2)
        .verifyComplete();

    assertEquals(2, calls.get());
}
~~~

In addition, test cancellation and multiple subscribers:

- Cold publishers execute the source once per subscription.
- Shared publishers execute upstream according to connection and sharing rules.
- Cache replays stored results without re-invoking the source.
- Cancel triggers doFinally with SignalType.CANCEL.
- Retry recreates the upstream subscription according to attempt count.
- Timer or Observation starts on subscription and stops on terminal/cancel.
- Reactor Context remains readable after the pipeline switches Schedulers.

When testing doFinally, remember the callback runs after the terminal signal has been delivered downstream. Use appropriate synchronization if assertions depend on side effects inside the callback.

## 16. Common pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling I/O in Mono.just arguments | I/O runs immediately at assembly and can block the thread | Use fromCallable, fromSupplier, or defer |
| Thinking fromCallable automatically runs on a background thread | Callable may run on the subscribing thread | Choose an appropriate Scheduler with subscribeOn |
| Thinking creating a Mono executes it | Cold work may never run because there is no subscriber | Identify who subscribes and when subscription occurs |
| Wrapping a Mono-returning method with Timer | Measures only publisher creation time | Place Timer.Sample in defer and stop in doFinally |
| Timing a Flux element-by-element with Timer | Miscounts executions and durations | One Timer for the subscription; Counter per onNext |
| Ignoring cancellation | Misses duration of cancelled subscriptions | Classify SignalType.CANCEL |
| Placing instrumentation on the wrong side of share/cache | Measures subscribers instead of upstream or vice versa | Choose boundaries before/after sharing operators |
| Placing Timer before retry while expecting full operation timing | Each attempt creates a separate measurement | Place instrumentation after retry to measure the whole operation |
| Self-subscribing inside a service | Caller loses lifecycle control | Return Mono/Flux so upper layers subscribe |
| Using ThreadLocal as global context | Context can be lost across Scheduler switches | Use Reactor Context and Micrometer Context Propagation |
| Using only Timer for infinite streams | No measurements until the stream ends or is cancelled | Use LongTaskTimer for active state |

## 17. Reactive instrumentation checklist

- [ ] Clearly distinguish assembly time, subscription time, and signal time.
- [ ] Check Java expressions evaluated immediately when creating Mono/Flux.
- [ ] Use fromCallable/fromSupplier/defer for work that should be deferred.
- [ ] Do not assume defer automatically moves work to a background thread.
- [ ] Identify whether publishers are cold, hot, shared, or cached.
- [ ] Decide whether to measure a single upstream execution or each subscriber.
- [ ] Start Timer.Sample inside defer when measuring per subscription.
- [ ] Stop measurements on complete, error, and cancel per desired semantics.
- [ ] Use Counter inside doOnNext if counting elements.
- [ ] Use LongTaskTimer for long-running streams or subscriptions.
- [ ] Place instrumentation before/after share, cache, and retry at the right boundary.
- [ ] Return publishers to callers; avoid self-subscribing in services.
- [ ] Use Reactor Context for subscription-scoped data.
- [ ] Check Context Propagation when the pipeline switches Schedulers.
- [ ] Test assembly, multiple subscriptions, cache/share, retry, and cancel with StepVerifier.

Creating a Mono or Flux usually only assembles a pipeline; subscription triggers cold sources, and signals represent the actual work. Factories like fromCallable and defer postpone operations until subscription, while share/cache change how many times upstream executes. Place instrumentation at the exact boundary you want to measure: inside defer to create per-subscription samples, doFinally to terminate on complete/error/cancel, and before or after sharing operators depending on whether you want upstream work or individual subscriber wait time.

## References

- [Project Reactor — Hot Versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html)
- [Project Reactor — Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Reactor Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Micrometer — Instrumentation of Reactive Libraries](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer — Timers and @Timed](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Timed Annotation API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/annotation/Timed.html)
