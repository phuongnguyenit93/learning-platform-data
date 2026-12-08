# transform and transformDeferred in Reusing Operator Chains

When multiple pipelines need the same group of transformations, we often want to package those operators into a reusable unit. For example, multiple sensor streams all need to normalize data, discard invalid messages, and record metrics; multiple order streams all need to apply the same filtering and validation rules. Copying operators into every pipeline causes logic to drift and forces changes in multiple places.

Project Reactor provides two operators to apply a transformation to an entire publisher: `transform` and `transformDeferred`. Both let you package an operator chain into a reusable function. The key difference is when the transformation function is called: `transform` applies the function during pipeline assembly, whereas `transformDeferred` applies the function per subscription.

That difference directly impacts state created inside the function, per-subscriber configuration, and isolation across subscriptions. Understanding the application timing helps reuse operators without accidentally sharing state across independent consumers.

## 1. Why Encapsulate an Operator Chain?

A pipeline often has several consecutive steps:

1. Normalize incoming data.
2. Filter out invalid or irrelevant data.
3. Attach additional metadata.
4. Record metrics or traces.
5. Pass data to the next business step.

If multiple sources require the same policy, you can write a function that accepts a Flux and returns the transformed Flux:

    Function<Flux<SensorReading>, Flux<SensorReading>> validateReadings =
        flux -> flux
            .filter(reading ->
                Double.isFinite(reading.celsius())
            )
            .filter(reading ->
                reading.celsius() >= -80.0
                    && reading.celsius() <= 150.0
            );

This function describes an operator chain. It does not subscribe, run the source itself, or create an independent data stream. It simply takes the current publisher and returns a new publisher with additional processing steps.

The same function can be applied to multiple sources:

    Flux<SensorReading> roomA =
        sensorClient.readings("room-A")
            .transform(validateReadings);

    Flux<SensorReading> roomB =
        sensorClient.readings("room-B")
            .transform(validateReadings);

Each pipeline shares the same validation policy. When rules change, you only edit the transformation function in one place.

## 2. transform Applies the Function at Pipeline Assembly

`transform` takes a publisher transformation function and applies it immediately when the operator is called to build the pipeline. The result is a new publisher; subscription and signal emission still happen later when a subscriber subscribes.

Example:

    AtomicInteger transformCalls = new AtomicInteger();

    Flux<String> source = Flux.just("A", "B");

    Flux<String> transformed =
        source.transform(flux -> {
            int transformationId =
                transformCalls.incrementAndGet();

            return flux.map(value ->
                transformationId + ":" + value
            );
        });

    // The transformation function was called once when the pipeline was assembled.
    assertEquals(1, transformCalls.get());

    StepVerifier.create(transformed)
        .expectNext("1:A", "1:B")
        .verifyComplete();

    StepVerifier.create(transformed)
        .expectNext("1:A", "1:B")
        .verifyComplete();

    assertEquals(1, transformCalls.get());

In this example, `transform` calls the transformation function once for the `transform` call on the `source` publisher. The two subsequent subscriptions reuse the already-constructed publisher. They do not invoke the transformation function again.

This does not mean data is emitted at assembly time. `Flux.just` may hold the source values, yet the `map` operator still processes signals upon subscription. Distinguish two moments:

- Assembly time: operators are wired together and the function passed to `transform` is applied.
- Subscription time: a subscriber subscribes, demand propagates, and signals start flowing through the pipeline.

`transform` alters the pipeline structure at assembly time; it does not subscribe on its own or turn a lazy publisher into an eager one.

## 3. transformDeferred Applies the Function per Subscription

`transformDeferred` postpones applying the transformation function until a subscription occurs. Each subscription receives its own invocation of the function.

Example:

    AtomicInteger transformCalls = new AtomicInteger();

    Flux<String> source = Flux.just("A", "B");

    Flux<String> transformed =
        source.transformDeferred(flux -> {
            int transformationId =
                transformCalls.incrementAndGet();

            return flux.map(value ->
                transformationId + ":" + value
            );
        });

    StepVerifier.create(transformed)
        .expectNext("1:A", "1:B")
        .verifyComplete();

    StepVerifier.create(transformed)
        .expectNext("2:A", "2:B")
        .verifyComplete();

    assertEquals(2, transformCalls.get());

Here, the transformation function is invoked once for each subscription. The first subscribe receives `transformationId` equal to 1; the second receives `transformationId` equal to 2.

`transformDeferred` does not mean the transformation function is called for every element. It is called once per subscription, and then the returned publisher processes the elements of that subscription.

## 4. Direct Comparison

| Feature | transform | transformDeferred |
|---|---|---|
| When the transformation function runs | At pipeline assembly | When each subscription starts |
| Number of function calls | Once per operator application on the publisher | Once per subscription |
| Created operator structure | Shared across subscriptions to the resulting publisher | Recreated for each subscription |
| State created inside the function | Can be shared across subscribers | Can be isolated per subscriber |
| Suitable use cases | Pure policies, fixed operator structure | Configuration or state that must be created per subscription |

Remember that "can be shared" and "isolated" depend on where the state is created. `transformDeferred` only creates a separate scope when state is initialized inside the transformation function. If the function closes over an external mutable object, subscriptions can still share that same object.

## 5. Using transform to Reuse Pure Policies

`transform` fits when the transformation function only describes operator structure and does not need to create per-subscriber state. For example, normalizing and filtering sensor readings:

    record SensorReading(
        String sensorId,
        double celsius
    ) {}

    Function<Flux<SensorReading>, Flux<SensorReading>> validReadings =
        flux -> flux
            .map(reading -> new SensorReading(
                reading.sensorId(),
                Math.round(reading.celsius() * 10.0) / 10.0
            ))
            .filter(reading ->
                Double.isFinite(reading.celsius())
            )
            .filter(reading ->
                reading.celsius() >= -80.0
                    && reading.celsius() <= 150.0
            );

    Flux<SensorReading> normalized =
        sensorClient.readings("room-A")
            .transform(validReadings);

This policy stores no counters or mutable data across subscriptions. The function simply chains `map` and `filter` operators onto the publisher. This is the simplest and most reusable case.

Business parameters can be encapsulated with a factory:

    Function<Flux<SensorReading>, Flux<SensorReading>>
    withinRange(double minimum, double maximum) {
        return flux -> flux.filter(reading ->
            reading.celsius() >= minimum
                && reading.celsius() <= maximum
        );
    }

    Flux<SensorReading> roomReadings =
        sensorClient.readings("room-A")
            .transform(withinRange(-20.0, 60.0));

`minimum` and `maximum` are fixed when creating the policy function. This is appropriate assembly-time configuration if pipelines use the same thresholds throughout their lifetime.

## 6. transform and State Created Inside the Transformation Function

The most important difference appears when the transformation function creates mutable state and closes over it inside an operator.

Example using `transform`:

    record Sequenced<T>(long sequence, T value) {}

    Flux<SensorReading> readings =
        sensorClient.readings("room-A");

    Flux<Sequenced<SensorReading>> sharedSequence =
        readings.transform(flux -> {
            AtomicLong sequence = new AtomicLong();

            return flux.map(reading ->
                new Sequenced<>(
                    sequence.incrementAndGet(),
                    reading
                )
            );
        });

`AtomicLong` is created when `transform` applies the function at assembly time. If the resulting publisher is subscribed to multiple times, all subscriptions share that counter. `AtomicLong` makes increments thread-safe, yet the sequence number becomes shared state on the assembled publisher.

If two subscribers read a cold source, the first subscriber might receive numbers 1, 2 while the second receives 3, 4 if the subscriptions run sequentially. If they run concurrently, sequence numbers can be interleaved across the two subscribers. That is a different result from a dedicated counter per consumer.

Do not use `transform` when business logic requires the sequence to restart for each subscription while state is created inside the transformation function at assembly time.

## 7. transformDeferred Creates Isolated State per Subscriber

If each subscription needs its own counter, create the state inside the function passed to `transformDeferred`:

    Flux<SensorReading> sampleReadings = Flux.just(
        new SensorReading("sensor-1", 21.5),
        new SensorReading("sensor-1", 22.0)
    );

    Flux<Sequenced<SensorReading>> perSubscriberSequence =
        sampleReadings.transformDeferred(flux -> {
            long[] sequence = {0L};

            return flux.map(reading ->
                new Sequenced<>(
                    ++sequence[0],
                    reading
                )
            );
        });

Each subscribe call causes the transformation function to allocate a new `sequence` array, and that subscription's `map` operator closes over its own array. Signals within one subscription are serialized by contract, so this local state is updated in that subscriber's signal order.

The two subscribers do not share the `sequence` array. Each starts from 1 and progresses independently:

    StepVerifier.create(perSubscriberSequence)
        .expectNextMatches(item -> item.sequence() == 1)
        .expectNextMatches(item -> item.sequence() == 2)
        .verifyComplete();

    StepVerifier.create(perSubscriberSequence)
        .expectNextMatches(item -> item.sequence() == 1)
        .expectNextMatches(item -> item.sequence() == 2)
        .verifyComplete();

The sample source is cold and finite, so each subscription receives both elements again, its private counter starts at 1, and the verifier confirms completion.

Local state inside `transformDeferred` does not need to be atomic merely because Reactor uses multiple schedulers. The signal contract serializes callbacks within the same subscription. If the state is also accessed from external threads or shared with another subscription via another reference, appropriate synchronization must be applied.

## 8. transformDeferred Does Not Automatically Isolate All State

Consider the following example:

    AtomicLong sharedCounter = new AtomicLong();

    Flux<SensorReading> stillShared =
        readings.transformDeferred(flux ->
            flux.doOnNext(reading ->
                sharedCounter.incrementAndGet()
            )
        );

Even though `transformDeferred` is used, `sharedCounter` is created outside the function and shared by every subscription. The transformation function runs separately, but the closure still references the same external object.

To isolate state, create the state inside the function:

    Flux<SensorReading> isolated =
        readings.transformDeferred(flux -> {
            AtomicLong localCounter = new AtomicLong();

            return flux.doOnNext(reading ->
                localCounter.incrementAndGet()
            );
        });

State scope is determined by where the object is instantiated and which references hold it, not solely by the operator name.

## 9. Combining transformDeferred with Reactor Context

A subscriber can carry its own metadata such as tenant ID, correlation ID, or processing mode. Reactor Context is bound to a subscription, so a transformation that needs to read Context should be applied at subscribe time.

Example using `transformDeferredContextual`:

    Flux<EnrichedEvent> enriched =
        events.transformDeferredContextual(
            (flux, context) -> {
                String tenantId = context.get("tenantId");

                return flux.map(event ->
                    new EnrichedEvent(event, tenantId)
                );
            }
        );

    enriched.contextWrite(context ->
        context.put("tenantId", "tenant-A")
    );

`transformDeferredContextual` is the variant for cases where the transformation function needs both the publisher and the subscription's `ContextView`. It lets you read per-subscriber metadata without putting Context into global variables or `ThreadLocal`.

Context does not automatically make mutable state thread-safe. If you retrieve a mutable object from Context and multiple subscriptions reference that same object, proper ownership and synchronization are still required. Prefer placing immutable values in Context.

## 10. Packaging Reusable Policies

A transformation function should have a name describing its business purpose and clear input/output types. For example:

    static Function<Flux<Order>, Flux<Order>> eligibleOrders() {
        return flux -> flux
            .filter(Order::isValid)
            .filter(order -> order.totalCents() > 0);
    }

    Flux<Order> acceptedOrders =
        orderSource().transform(eligibleOrders());

If the policy requires configuration, accept parameters in the factory:

    static Function<Flux<Order>, Flux<Order>> minimumTotal(
        long minimumCents
    ) {
        return flux -> flux.filter(order ->
            order.totalCents() >= minimumCents
        );
    }

    Flux<Order> largeOrders =
        orderSource()
            .transform(minimumTotal(500_000));

These functions only describe filtering, creating no subscription-dependent state. `transform` is the natural choice because the operator structure can be built once and reused across subscriptions.

If the factory creates state such as counters, accumulators, or resources per subscriber, place that initialization inside `transformDeferred`. If state is intentionally shared across subscribers, place it in a component with clear ownership and apply proper synchronization.

## 11. Comparing with Manual defer

You can partially mimic `transformDeferred` using `Flux.defer`:

    Flux<SensorReading> deferredPipeline =
        Flux.defer(() -> {
            Function<Flux<SensorReading>, Flux<SensorReading>> policy =
                flux -> flux.filter(this::isValid);

            return readings.transform(policy);
        });

Each subscription recreates the `defer` body and applies the policy to the publisher. However, `transformDeferred` expresses the intent directly: apply a transformation to a publisher per subscription.

Use `defer` when you need to postpone creating the publisher or computing the source. Use `transform` when you want to package an operator chain at assembly time. Use `transformDeferred` when you want to reuse an operator chain while recreating the transformation per subscriber.

There is no need to wrap `transformDeferred` inside `defer` just to achieve the same effect; the extra layer of deferral can make the pipeline harder to read.

## 12. transform and transformDeferred Do Not Subscribe for You

Both operators only build the transformed publisher. They do not call `subscribe` and do not start a background subscription.

Example:

    Flux<String> source = Flux.just("a", "b");

    Flux<String> pipeline =
        source.transform(flux ->
            flux.map(String::toUpperCase)
        );

    // No subscriber exists merely because the pipeline is declared.

    StepVerifier.create(pipeline)
        .expectNext("A", "B")
        .verifyComplete();

Subscribing is still performed by the framework, `StepVerifier`, or application-boundary code. Do not call `subscribe` inside a transformation function to "activate" operators; doing so creates a detached subscription that is hard to coordinate with the main chain for errors, cancellation, and backpressure.

## 13. Testing Function Application Timing

You can verify how many times the transformation function is called using a separate counter:

    AtomicInteger assemblyCalls = new AtomicInteger();

    Flux<Integer> assembled =
        Flux.just(1, 2)
            .transform(flux -> {
                assemblyCalls.incrementAndGet();
                return flux.map(value -> value * 10);
            });

    assertEquals(1, assemblyCalls.get());

    StepVerifier.create(assembled)
        .expectNext(10, 20)
        .verifyComplete();

    StepVerifier.create(assembled)
        .expectNext(10, 20)
        .verifyComplete();

    assertEquals(1, assemblyCalls.get());

With `transformDeferred`:

    AtomicInteger subscriptionCalls = new AtomicInteger();

    Flux<Integer> deferred =
        Flux.just(1, 2)
            .transformDeferred(flux -> {
                subscriptionCalls.incrementAndGet();
                return flux.map(value -> value * 10);
            });

    assertEquals(0, subscriptionCalls.get());

    StepVerifier.create(deferred)
        .expectNext(10, 20)
        .verifyComplete();

    assertEquals(1, subscriptionCalls.get());

    StepVerifier.create(deferred)
        .expectNext(10, 20)
        .verifyComplete();

    assertEquals(2, subscriptionCalls.get());

These assertions demonstrate how many times the function is applied, not how many elements the `map` operator processes. In JUnit tests, import the appropriate assertions and place the snippets inside a test method.

## 14. Common Design Mistakes

**Confusing assembly with subscription.** `transform` calls the transformation function when assembling the pipeline, yet does not emit data immediately. Subscription remains the moment the publisher starts executing on demand.

**Assuming `transformDeferred` invokes the function per element.** The function is called only once per subscription; the returned publisher then handles each element.

**Creating state in `transform` while expecting per-subscriber isolation.** State created in the transformation function at assembly time can be shared across all subscriptions to the resulting publisher.

**Using `transformDeferred` while still closing over an external mutable variable.** Running the function separately does not make the object referenced by the closure separate.

**Using atomics to mask an ownership mistake.** Atomics prevent races on shared state, but do not turn shared-counter semantics into a per-subscriber counter.

**Calling `subscribe` inside the transformation function.** This detaches side effects from the main subscription and complicates managing errors, cancellation, and backpressure.

**Using `transformDeferred` for every pipeline.** If the policy is pure and the operator structure is fixed, `transform` is simpler and avoids recreating structures unnecessarily for every subscription.

**Capturing resources in a closure without managing cleanup.** If the transformation creates a session, file, or connection per subscription, bind the resource lifecycle to the publisher using `using` or `usingWhen`.

## 15. Choosing an Operator by Goal

| Goal | Choice |
|---|---|
| Encapsulate a pure operator chain, using the same structure for many subscribers | `transform` |
| Create an isolated counter or accumulator for each subscription | `transformDeferred` |
| Read each subscriber's Reactor Context when applying the transformation | `transformDeferredContextual` |
| Defer source or publisher creation until subscribe time | `defer` |
| Transform only individual elements | `map`, `filter`, and element operators |
| Create an asynchronous inner publisher per element | `flatMap` or appropriate composition operator |

A practical rule: choose `transform` if the function merely defines a processing structure. Choose `transformDeferred` if creating that processing structure itself must run separately for each subscription. If you only need to defer creating the source, use `defer`.

## 16. Checklist Before Reusing an Operator Chain

Before packaging a pipeline, verify:

1. Does the transformation function only chain pure operators, or does it create mutable state?
2. Is state created at assembly time or subscription time?
3. Does each subscriber need isolated state, or should state be intentionally shared?
4. Does the closure reference an external mutable object?
5. Does the transformation function read Reactor Context or subscriber-specific metadata?
6. Will the publisher be subscribed to multiple times or concurrently?
7. Are there resources requiring cleanup on complete, error, or cancel?
8. Is `subscribe` accidentally called inside the transformation function?
9. Do tests verify how many times the function runs and behavior across multiple subscriptions?

`transform` and `transformDeferred` both turn a group of operators into a named, testable, reusable unit. The deciding factor is when the transformation function is applied: `transform` at assembly time, `transformDeferred` per subscription. By scoping state properly and understanding how closures are shared, you can reuse Reactor pipelines without introducing unintended shared state.

APIs of the same name also exist on `Mono`. The semantics of transformation application timing remain similar; the primary difference is that the transformed publisher can emit at most one element rather than a multi-element stream.
