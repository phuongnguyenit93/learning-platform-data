# Diagnostics

## Measuring Latency, Throughput, Errors, Cancellation, and Active Subscriptions

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When a pipeline runs in production, knowing that it returns the right data is not enough. We need to observe how long it takes, how much work it completes, where it fails, how many subscriptions are cancelled, and how many subscriptions are currently active.

These metrics answer concrete operational questions: is a request slow because of a dependency or because of a queue? Did throughput drop due to CPU saturation or connection pool exhaustion? Did error rates rise due to input data or downstream services? Do client disconnects actually cancel ongoing work? Are any subscriptions held too long, preventing resources from being released?

This lesson focuses on measuring these signals in Project Reactor and Java, placing hooks at the right pipeline boundaries and showing examples with Micrometer. A core principle is clearly defining **what is being measured and where**. The lifetime of a `Flux` stream is not the same as HTTP request latency; emitted element count is not the same as completed requests; cancellation is not an error; and active subscription count is not the number of running threads.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish latency, throughput, error rate, cancellation rate, and active subscription count.
- Measure duration from subscribe to pipeline termination using a `Timer`.
- Measure time to first item and per-item processing time when needed.
- Count emitted elements and started/completed requests.
- Classify errors, completions, and cancellations using `doOnError` and `doFinally`.
- Use a `Gauge` to track active subscriptions without leaking the counter.
- Understand how instrumentation placement affects metric meaning, especially with retries, fallbacks, and inner Publishers.
- Avoid high metric cardinality and blocking observation callbacks.
- Test measurement hooks with `StepVerifier` and fake clocks where appropriate.

## 1. Identifying the Boundaries to Observe

A reactive application typically has multiple layers:

- An HTTP request enters the controller.
- The service builds and composes `Mono`/`Flux`.
- A repository or HTTP client calls a dependency.
- Operators switch schedulers, retry, or apply fallbacks.
- The final subscriber receives results or cancels the subscription.

A single request can spawn multiple inner subscriptions. Thus, a metric at the controller answers a different question from a metric at the HTTP client or repository.

For example, HTTP request latency measures the entire time from when the application starts handling the request until the response finishes. Repository time measures only the data query segment. Measuring only the repository misses scheduler wait time, data processing, or response writing. Measuring only the full request shows the symptom but makes it hard to tell which dependency caused the slowdown.

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Controller]
    B --> C[Service pipeline]
    C --> D[Repository / HTTP client]
    D --> E[Result Publisher]
    E --> F[Response Subscriber]
    M1[Request metric] -. measures full flow .-> A
    M2[Dependency metric] -. measures sub-call .-> D
    M3[Subscription metric] -. measures lifecycle .-> C
~~~

Before adding metrics, define the unit of observation:

| Boundary | Unit to measure | Example question |
|---|---|---|
| HTTP endpoint | One request/response | What is the endpoint's p95? |
| Service method | One workflow execution | Did the workflow complete or cancel? |
| Dependency client | One external service call | Is the inventory API slow or failing? |
| Flux stream | One subscription and its elements | How long does the stream live and how many events does it emit? |
| Consumer | One processed message | How long does a message take from receipt to ack? |
| Sub-pipeline | One inner Publisher execution | Which step causes waiting or retries? |

Do not sum metrics from different boundaries and treat them as the same kind of request. One HTTP request may call three dependencies; dependency call counts can therefore exceed HTTP request counts.

## 2. Latency: Measuring Completion Time of a Pipeline

Latency is the time a unit of work takes to go from a starting point to a chosen ending milestone. For `Mono`, we typically measure from subscription until `onNext`/complete or error. For `Flux`, you must decide whether you are measuring time to first item, time between items, or total subscription lifetime.

Micrometer provides `Timer` to record durations and counts. You can use `Timer.Sample` to start timing when the subscription starts and stop when the subscription ends.

Example instrumentation class for `Flux`:

~~~java
final class ReactivePipelineMetrics {
    private final MeterRegistry registry;
    private final AtomicLong activeSubscriptions = new AtomicLong();
    private final Counter emittedEvents;
    private final Counter errors;

    ReactivePipelineMetrics(MeterRegistry registry) {
        this.registry = registry;

        this.emittedEvents = Counter.builder("app.reactive.events")
            .tag("flow", "order-updates")
            .register(registry);

        this.errors = Counter.builder("app.reactive.errors")
            .tag("flow", "order-updates")
            .register(registry);

        Gauge.builder(
                "app.reactive.subscriptions.active",
                activeSubscriptions,
                AtomicLong::get
            )
            .tag("flow", "order-updates")
            .register(registry);
    }

    Flux<OrderUpdate> observe(Flux<OrderUpdate> source) {
        return Flux.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            activeSubscriptions.incrementAndGet();

            return source
                .doOnNext(ignored -> emittedEvents.increment())
                .doOnError(ignored -> errors.increment())
                .doFinally(signal -> {
                    activeSubscriptions.decrementAndGet();

                    sample.stop(registry.timer(
                        "app.reactive.subscription.duration",
                        "flow", "order-updates",
                        "termination", termination(signal)
                    ));
                });
        });
    }

    private String termination(SignalType signal) {
        return switch (signal) {
            case ON_COMPLETE -> "complete";
            case ON_ERROR -> "error";
            case CANCEL -> "cancel";
            default -> "other";
        };
    }
}
~~~

Key points to note:

- `Flux.defer` creates a `Timer.Sample` and increments the counter once per subscription, not once when assembling the pipeline.
- `doOnNext` counts elements that actually pass through the instrumentation boundary.
- `doOnError` counts errors propagated across this boundary.
- `doFinally` runs on complete, error, or cancel; it decrements the active counter and stops the timer.
- The `termination` tag has a bounded set of values, distinguishing the three termination outcomes.

Keep `AtomicLong` in a field so the object referenced by the `Gauge` stays alive for the meter's lifetime. If you create a `Gauge` referencing a local variable without retaining a strong reference, some Micrometer configurations may not retain the measured target as expected.

This is an example of stream-subscription boundary instrumentation. In real applications, create metrics once in the component owning the pipeline and reuse them, avoiding re-registering the same name/tags per request.

## 3. Measuring Mono Latency and Completed Requests

For `Mono`, time from subscribe to terminal signal usually aligns closely with the processing time of a request or workflow. You can create a similar helper:

~~~java
<T> Mono<T> observeMono(
    Mono<T> source,
    MeterRegistry registry,
    Timer timer
) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);

        return source.doFinally(signal -> sample.stop(timer));
    });
}
~~~

The `Timer` is passed in so the owning component pre-creates it with stable names and tags:

~~~java
Timer orderLookupTimer = Timer.builder("app.order.lookup.duration")
    .tag("operation", "find-by-id")
    .register(registry);

Mono<Order> findOrder(String orderId) {
    return observeMono(
        orderRepository.findById(orderId),
        registry,
        orderLookupTimer
    );
}
~~~

The `Timer` records the subscription duration until termination via complete, error, or cancel. If you need separate analysis per termination type, use separate timers by outcome or an outcome counter metric. Do not use order ID or request ID as a tag.

An empty `Mono` still completes normally. Thus, if you want to measure successful requests, decide clearly whether "not found" counts as technical success or as a distinct business outcome. `Mono`'s `doOnSuccess` is invoked on empty completion as well, passing `null`; `doOnNext` only runs when an element is present.

Example counting outcomes at a service boundary:

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .doOnNext(ignored -> foundCounter.increment())
        .doOnSuccess(value -> {
            if (value == null) {
                notFoundCounter.increment();
            }
        })
        .doOnError(error -> failureCounter.increment());
~~~

Metrics should reflect the endpoint's contract. If 404 is a valid outcome when an order does not exist, do not lump it into infrastructure errors.

## 4. Distinguishing Request Latency, First-Item Latency, and Stream Lifetime

With `Flux`, a stream can live for hours. Measuring time from subscribe to complete may be unhelpful if the stream is designed to run continuously. Instead, choose appropriate measurements:

- **Subscription lifetime:** time from subscribe to complete/error/cancel.
- **Time to first item:** time from subscribe to the first element.
- **Inter-arrival time:** interval between two consecutive elements.
- **Per-item processing time:** time an element spends passing through a specific processing step.
- **Request latency:** time to complete a bounded request/response operation.

Example measuring time to first item:

~~~java
Flux<PriceTick> observed(Flux<PriceTick> source, MeterRegistry registry) {
    return Flux.defer(() -> {
        Timer.Sample firstItemSample = Timer.start(registry);
        AtomicBoolean firstItem = new AtomicBoolean();

        return source.doOnNext(item -> {
            if (firstItem.compareAndSet(false, true)) {
                firstItemSample.stop(
                    registry.timer("app.price-stream.time-to-first-item")
                );
            }
        });
    });
}
~~~

If the source completes or errors without emitting an element, this sample has not been stopped yet. In real applications, record an `"empty"` or `"error-before-first-item"` outcome inside `doFinally` so you do not lose visibility into subscriptions that emitted no data.

Measuring inter-arrival time requires care across threads. Although a `Flux` emits signals sequentially under Reactive Streams, you can store the previous element's timestamp in subscription-scoped state. Do not use a shared static timestamp across subscribers.

For long-lived streams, tracking items per second, per-item processing duration, lag from event source to consumer, and active subscription count is usually more useful than total lifetime alone.

## 5. Throughput: Measuring Completed Work

Throughput is the number of work units completed over a time interval. Define the unit:

- HTTP requests completed per second.
- Messages acknowledged per second.
- Events emitted from a `Flux` per second.
- Records successfully persisted per second.
- Tasks successfully processed per second.

With `Flux`, `doOnNext` can increment a counter for each element passing through:

~~~java
Flux<OrderEvent> events =
    eventSource.events()
        .doOnNext(event -> processedEvents.increment());
~~~

A `Counter` is a cumulative value. The metric backend can compute the rate of increase over a time window. Do not build your own `"events per second"` `Gauge` by dividing inside a callback when the backend supports rate functions; counters preserve information better across restarts and scrape intervals.

Counting started and completed requests at a service boundary:

~~~java
Mono<OrderReceipt> process(OrderCommand command) {
    return Mono.defer(() -> {
        requestsStarted.increment();

        return orderService.process(command)
            .doOnSuccess(ignored -> requestsCompleted.increment())
            .doOnError(ignored -> requestsFailed.increment());
    });
}
~~~

In this example, `doOnSuccess` also runs when the `Mono` completes empty. If business logic must distinguish success with a receipt from an empty result, inspect the value or use separate outcome metrics.

When measuring endpoint throughput, counting only started requests does not show how many succeeded. Track at least started, completed, failed, and cancelled to see the different outcomes.

### Throughput Is Not Concurrency

A system with 100 active requests does not necessarily complete 100 requests per second. Concurrency is the number of units of work in progress at the same time; throughput is the completion rate. Under Little's Law, in steady state, the average number of items in the system relates to throughput and average residence time. When latency rises, active requests can climb even while throughput remains unchanged.

Therefore, examine throughput alongside latency and active count. Looking at a single metric alone can lead to false conclusions about system capacity.

## 6. Counting Errors and Separating Final Errors from Per-Retry Errors

`doOnError` observes errors passing through the operator's position. That position is critical when a pipeline has retries.

~~~java
Mono<Inventory> inventory =
    Mono.defer(() -> inventoryClient.find(productId))
        .doOnError(error -> attemptErrors.increment())
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransient)
        )
        .doOnError(error -> requestFailures.increment());
~~~

Here:

- `attemptErrors` counts errors from each attempt before retry.
- `requestFailures` counts only the final error if all retry attempts still fail.
- If the second attempt succeeds, the first error is still recorded in the attempt metric, while the request is not counted as a final failure.

If `doOnError` is placed only after retry, transient errors recovered by retries remain invisible. If placed only before retry, you may overestimate the final request failure rate. Both metrics are useful, with distinct meanings.

### Classifying Errors into Stable Groups

Never put exception messages into tags because messages may contain IDs, URLs, queries, or variable data. Use normalized error codes:

~~~java
String errorKind(Throwable error) {
    if (error instanceof TimeoutException) {
        return "timeout";
    }
    if (error instanceof WebClientRequestException) {
        return "connection";
    }
    if (error instanceof BusinessRuleException) {
        return "business";
    }
    if (error instanceof InvalidDataException) {
        return "invalid-data";
    }
    return "other";
}
~~~

Then increment a counter for the bounded tag set:

~~~java
Map<String, Counter> errorCounters = Map.of(
    "timeout", registry.counter("app.reactive.errors", "operation", "inventory-lookup", "kind", "timeout"),
    "connection", registry.counter("app.reactive.errors", "operation", "inventory-lookup", "kind", "connection"),
    "business", registry.counter("app.reactive.errors", "operation", "inventory-lookup", "kind", "business"),
    "invalid-data", registry.counter("app.reactive.errors", "operation", "inventory-lookup", "kind", "invalid-data"),
    "other", registry.counter("app.reactive.errors", "operation", "inventory-lookup", "kind", "other")
);

.doOnError(error -> errorCounters.get(errorKind(error)).increment())
~~~

Pre-create counters for the expected tag set in the instrumentation component so callbacks only look up and increment a counter. This avoids creating builders or registering meters on every error signal.

Do not record raw exceptions or payloads in metrics. Logs can hold filtered stack traces and trace IDs, while metrics should use short, stable, low-cardinality labels.

## 7. Cancellation Is a Distinct Outcome, Not an Error

When a Subscriber cancels a subscription, downstream does not receive an `onError` merely because cancellation occurred. Reactor provides `doOnCancel` to observe cancellations and `doFinally` to distinguish termination types.

~~~java
Flux<Reading> readings =
    sensor.readings()
        .doOnCancel(() -> cancellations.increment())
        .doFinally(signal -> {
            switch (signal) {
                case ON_COMPLETE -> completedStreams.increment();
                case ON_ERROR -> failedStreams.increment();
                case CANCEL -> cancelledStreams.increment();
                default -> otherTerminations.increment();
            }
        });
~~~

Do not increment both the error counter and the cancellation counter for a single cancel action just because a request closed. Cancellation is often normal behavior: a user leaves a page, a client stops needing data, or an operator like `take` has collected enough elements.

Still, an abnormal spike in cancellation rate can be a signal worth investigating:

- Clients are timing out or disconnecting more than usual.
- Downstream cancels because users navigate away rapidly.
- An internal timeout triggers too early.
- A slow processing step causes callers to give up.
- A consumer was stopped or rebalanced.

Metrics should show at which boundary cancellation occurred and its origin if the system can determine it. Do not put request IDs in metric tags; use traces/logs with correlation IDs to inspect individual cases.

### Upstream Cancellation and Late Errors

When cancellation propagates to the source, an adapter can abort requests, unregister listeners, or release resources. If an error callback arrives after the subscription has cancelled, that error may have nowhere to go and become a dropped error. Observe dropped errors separately via the appropriate global hook; do not fold them into normal request error rates.

Cancellation does not roll back side effects already committed on remote systems. For write operations, idempotency and state reconciliation are still required.

## 8. Tracking Active Subscriptions with a Gauge

A `Gauge` represents a value at the time of observation, making it suited for active subscription counts. The common pattern increments a counter when a subscription begins and decrements it when the subscription terminates via any outcome.

~~~java
final class ActiveSubscriptionMetric {
    private final AtomicLong active = new AtomicLong();

    ActiveSubscriptionMetric(MeterRegistry registry, String flow) {
        Gauge.builder("app.reactive.subscriptions.active", active, AtomicLong::get)
            .tag("flow", flow)
            .register(registry);
    }

    <T> Flux<T> track(Flux<T> source) {
        return Flux.defer(() -> {
            active.incrementAndGet();

            return source.doFinally(signal -> active.decrementAndGet());
        });
    }
}
~~~

Use `Flux.defer` so the counter increments once per subscription. `doFinally` guarantees decrementing on complete, error, or cancel. Because callbacks may execute on different threads, use `AtomicLong` instead of an unsynchronized integer.

Some caveats:

- If there are multiple Subscribers, each subscription is counted separately.
- If the same `Flux` is subscribed to twice, active count increases by two.
- If a pipeline has inner Publishers, metrics outside and inside an inner count two different levels.
- If a source never terminates and is never cancelled, the subscription remains active; that may be expected for long-lived streams.
- If active count climbs continuously without dropping, investigate retained subscriptions, undisposed listeners, or clients failing to cancel.

Do not label this metric "number of running threads." A subscription can wait on I/O without holding a thread; one subscription can also use multiple threads across schedulers.

### Measuring Active Subscriptions for Mono

The same pattern works with `Mono.defer`:

~~~java
<T> Mono<T> track(Mono<T> source) {
    return Mono.defer(() -> {
        active.incrementAndGet();

        return source.doFinally(signal -> active.decrementAndGet());
    });
}
~~~

Place instrumentation at the appropriate boundary. To measure active HTTP requests, place it at the controller or `WebFilter`; to measure active dependency calls, place it in the client adapter. One request can spawn multiple sub-subscriptions, so these Gauges do not share the same meaning.

## 9. Combining Latency, Throughput, Errors, Cancellation, and Active Count

A useful dashboard correlates indicators rather than reading each metric in isolation.

| Metric | Type | Question answered |
|---|---|---|
| `app.reactive.subscription.duration` | Timer | How long does a subscription live? |
| `app.reactive.events` | Counter | How many elements cross the boundary? |
| `app.reactive.errors` | Counter | How many errors occurred and of which kind? |
| `app.reactive.cancelled` | Counter | How many subscriptions ended via cancel? |
| `app.reactive.subscriptions.active` | Gauge | How many subscriptions are currently active? |
| `app.reactive.requests.started` | Counter | How many requests started? |
| `app.reactive.requests.completed` | Counter | How many requests completed? |

Example interpretations:

- Latency rises, active subscriptions rise, throughput stays flat: work may be waiting on a dependency or queue.
- Errors rise alongside timeouts: the dependency may be slow or overloaded.
- Cancellations rise while errors stay steady: clients may be disconnecting more often or caller deadlines shortened.
- Active count fails to drop after traffic falls: there may be valid long-lived streams or leaked subscriptions/resources.
- Throughput drops, CPU is low, active count is high: inspect I/O pools, connection pools, and dependencies.
- Throughput drops, CPU is saturated: inspect CPU computations, worker counts, and scheduler queues.

These patterns are investigation hypotheses, not automatic conclusions. Cross-check logs, traces, queue lag, schedulers, and dependency metrics before changing configuration.

## 10. Placing Instrumentation in the Right Spot in the Pipeline

Instrumentation operator placement determines which portion of work is measured. For example:

~~~java
Mono<Order> order = Mono.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return orderRepository.findById(orderId)
        .doOnError(error -> repositoryErrors.increment())
        .onErrorMap(this::translateRepositoryError)
        .timeout(Duration.ofMillis(500))
        .doFinally(signal -> sample.stop(requestTimer));
});
~~~

Here, the repository error metric only observes errors emitted from the repository before translation. The outermost timer measures the repository step, error mapping, and timeout together. If the timeout triggers, upstream may receive cancellation while the outer pipeline ends with a timeout error. Thus, an upstream cancellation metric and a downstream error metric can both increment for one request; that is not double counting if metric names clearly express each boundary.

A cleaner organization:

~~~java
Mono<Order> dependencyCall =
    orderRepository.findById(orderId)
        .transform(repositoryMetrics::observe);

Mono<Order> request =
    dependencyCall
        .timeout(Duration.ofMillis(500))
        .transform(requestMetrics::observe);
~~~

`transform` applies a Publisher-transforming function at assembly time. The instrumentation function should create per-subscription state using `defer`, as in earlier examples. Metric naming should distinguish the dependency from the request.

Do not place a metric at one point and interpret it as measuring the entire request. Document the boundary in the metric name or `operation` tag.

## 11. Micrometer and Observation in Spring Applications

Micrometer provides core meter types:

- `Counter` for event occurrence counts.
- `Timer` for counts and durations.
- `Gauge` for current values such as active subscriptions.
- `DistributionSummary` for value distributions such as payload size or batch size.

In Spring Boot applications, `MeterRegistry` is typically injected from the context. You can create a dedicated component to register meters once and reuse them across services or adapters. Never create a new registry per request.

For tracing and observation, Spring/Micrometer Observation can propagate context and create spans for business boundaries. Reactor supports context propagation integration depending on versions and configuration. Use one consistent mechanism across the application to prevent duplicate spans or lost trace context across scheduler hops.

A practical rule:

- Use metrics to see overall trends and trigger alerts.
- Use traces to follow a single request across multiple dependencies.
- Use structured logs to investigate details of a specific error or cancellation.
- Use profiles/thread dumps when hunting CPU hotspots or blocking calls.

Metrics do not replace traces, and traces do not replace metrics. Metrics tell you "what is happening broadly," while traces help locate "where a specific request went."

## 12. Avoiding High Cardinality and Metric Leaks

Every combination of metric name and tags can create a separate time series. If a tag holds unbounded values, the number of series can explode rapidly.

Avoid using the following as metric tags:

- User ID or customer ID.
- Order ID, request ID, or message ID.
- URLs with path parameters.
- Exception messages.
- Unbounded tenant names.
- Payloads or search terms.

Prefer tags with small, stable value sets:

~~~java
Counter.builder("app.reactive.errors")
    .tag("operation", "order-lookup")
    .tag("dependency", "order-db")
    .tag("kind", "timeout")
    .register(registry);
~~~

If you need to investigate a specific order, use a trace ID or filtered logs instead of metric tags.

Another mistake is registering a new meter on every subscription with differing tags. This both raises cardinality and grows registry memory. Create meters in constructors or startup configuration and only update values inside callbacks.

A `Gauge` should reference an object with a clear lifecycle. Avoid creating a new `Gauge` per request; active count is a shared value at an instrumentation boundary, not a dedicated meter per subscription.

## 13. Measurement Callbacks Must Be Lightweight and Non-Blocking

Callbacks such as `doOnNext`, `doOnError`, and `doFinally` usually run on the signal-emitting thread. If a callback writes files, makes blocking HTTP calls, or waits on locks, it can slow down the pipeline and distort the very latency being measured.

Do:

- Update Counters/Gauges/Timers synchronously with lightweight operations.
- Avoid blocking I/O inside callbacks.
- Avoid serializing large payloads just to record metrics.
- Never throw exceptions from instrumentation callbacks.
- Use asynchronous loggers or bounded queues for logs requiring extra processing.
- Avoid heavy computation or database access inside observation hooks.

Instrumentation should minimally impact the system. If measurement callbacks are too heavy, metrics reflect the cost of measuring rather than application behavior.

## 14. Testing Instrumentation

Do not test only business results; verify that metrics increment and decrement accurately according to signals.

Example with Micrometer's `SimpleMeterRegistry`:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Counter events = registry.counter("test.events");

Flux<Integer> source =
    Flux.just(1, 2, 3)
        .doOnNext(value -> events.increment());

StepVerifier.create(source)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertThat(events.count()).isEqualTo(3.0);
~~~

Testing cancellation and active count:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
AtomicLong active = new AtomicLong();

Gauge.builder("test.active", active, AtomicLong::get)
    .register(registry);

Flux<Integer> tracked =
    Flux.defer(() -> {
        active.incrementAndGet();

        return Flux.range(1, 10)
            .doFinally(signal -> active.decrementAndGet());
    });

StepVerifier.create(tracked, 0)
    .expectSubscription()
    .then(() -> assertThat(active.get()).isEqualTo(1))
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assertThat(active.get()).isZero();
assertThat(registry.get("test.active").gauge().value()).isZero();
~~~

This test verifies that active count rises when the subscription is created and drops after cancellation. Assertions are placed after `verify()` because `thenCancel` ends the scenario and then the `doFinally` callback executes.

Latency tests can use `MockClock` or a controlled clock if supported by the Timer API in your Micrometer version; avoid long `Thread.sleep` calls. If the goal is merely verifying the Timer recorded an entry, check count first; if checking duration, use a mock clock or dedicated tests for the timing helper.

Cases worth testing:

- Normal completion: active drops, completion counter increases.
- Error: active drops, error counter increases.
- Cancel: active drops, cancellation counter increases, while error counter does not increase solely because of cancel.
- Empty Mono: request completes without `onNext`.
- Retry: separate per-attempt error counts from final request failure counts.
- Fallback: primary and fallback source metrics carry the proper operation tags.
- Multiple concurrent subscriptions: active count reflects live subscriptions.
- Long-lived sources: active count stays elevated until cancel or complete.

## 15. Common Confusions

- **Flux latency is always request latency:** long-lived streams can run for hours; measure first-item, inter-arrival, or per-item latency according to your goal.
- **Throughput is the number of active subscriptions:** throughput measures completion rate; active count measures work in progress.
- **Every `onError` is a final request failure:** errors before retry may recover; separate attempt errors from final failures.
- **Cancellation is an error:** cancel is a separate outcome; use `doOnCancel` and `doFinally`.
- **`doFinally` only runs on complete:** it runs on complete, error, and cancel.
- **`doOnNext` measures successful requests:** it counts elements; an empty `Mono` emits no `onNext` yet can still complete normally.
- **Active subscriptions equal running threads:** a subscription can wait on I/O without holding a thread.
- **Placing a `Timer` anywhere measures the full request:** a timer only measures the segment within the instrumented Publisher's boundary.
- **Retry does not affect error metrics:** placing `doOnError` before vs. after retry decides whether you count per-attempt errors or final errors.
- **Metric tags can hold any ID for easier debugging:** high-cardinality tags increase costs and can overload metrics backends.
- **Instrumentation callbacks can block:** callbacks run on signal-emitting threads; blocking can stall the pipeline.
- **A `Gauge` can be created per request:** meters should be registered once and updated via objects with clear lifecycles.

## 16. Practice Exercise

A WebFlux endpoint returns a `Flux<Notification>` to clients monitoring order status. Each subscription reads events from a broker, transforms them into notifications, and writes them to the response. Clients may disconnect; the broker occasionally redelivers messages; a dependency may time out.

Design the metric suite and testing approach:

1. Which latency measurement fits best: stream lifetime, time to first notification, or per-message processing time?
2. Should throughput count received messages, successfully processed messages, or notifications actually emitted to the response?
3. How do you distinguish per-retry errors from final subscription errors?
4. Which hook records cancellation when a client disconnects?
5. Where is the active subscriptions `Gauge` incremented/decremented so it does not drift on complete, error, or cancel?
6. How can you tell when a stream is active yet emitting no data?
7. Which tags are safe and low-cardinality?
8. If `flatMap` calls multiple dependencies, how do service-boundary metrics differ from dependency-boundary metrics?
9. Write `StepVerifier` tests for complete, error, cancel, and active count.
10. If a message is redelivered, which metric detects duplicates without using message IDs as tags?

**Hint:** place one instrumentation boundary on the response subscription and a separate boundary on each dependency. Use `Timer` for lifetime or time-to-first-item, `Counter` for events/attempts/final outcomes, and `Gauge` for active subscriptions. Use `doFinally` to decrement active count across every termination type. Tag by `operation`, `dependency`, and normalized error kind; use traces/logs to look up specific IDs. For duplicate messages, use an outcome counter tagged `duplicate` alongside idempotency logic in the consumer.

## Conclusion

Diagnosing a reactive system requires measuring the right units at the right boundaries: `Timer` for latency, `Counter` for throughput and errors, a distinct outcome for cancellation, and `Gauge` for active subscriptions. `doOnNext`, `doOnError`, `doOnCancel`, and `doFinally` let you hook into the Publisher lifecycle, while `defer` ensures measurement state is created per subscription. Distinguish request latency from stream lifetime, per-attempt errors from final errors, and active subscriptions from threads. Keep tags low-cardinality, callbacks lightweight, and test complete/error/cancel paths so metrics accurately reflect `Mono`/`Flux` pipeline behavior in production.
