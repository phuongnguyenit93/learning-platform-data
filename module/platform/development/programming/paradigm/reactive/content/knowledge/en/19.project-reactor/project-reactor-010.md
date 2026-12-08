# Bridging Reactor with Java Flow, CompletionStage, and Other Libraries

A Java application rarely uses only a single asynchronous model. A project may use Reactor for its main pipeline while still having to call APIs returning `CompletableFuture`, integrate libraries built on `java.util.concurrent.Flow`, or consume a publisher from another library. How well these models are bridged determines whether the application preserves backpressure, cancellation, error handling, and subscription ownership across boundaries.

Project Reactor provides conversion points to bring common asynchronous APIs into `Mono` and `Flux`, or expose Reactor data to external components. When integrating, examine cardinality, when work starts, how errors propagate, cancellation capability, and data throttling policies. Type conversion is only part of the work; the lifecycle contract between the two libraries must also be understood clearly.

## 1. Asynchronous Models in Java

Commonly encountered APIs represent different shapes of work:

| API | Model | Result Count | Demand Regulation |
|---|---|---:|---|
| `Mono<T>` | Reactor Publisher | 0 or 1 | Reactive Streams |
| `Flux<T>` | Reactor Publisher | 0 to many | Reactive Streams |
| `Flow.Publisher<T>` | JDK Flow | 0 to many | Has `Subscription.request(n)` |
| `CompletionStage<T>` | Asynchronous completion outcome | One result or error | No backpressure |
| `CompletableFuture<T>` | An implementation of `CompletionStage` | One result or error | No backpressure |
| Callback API | Callback function invoked on result or event | Depends on API | Depends on library |

`Mono` and `Flux` conform to Reactive Streams. `Flow.Publisher` from JDK 9+ shares a similar protocol, but uses types in the `java.util.concurrent.Flow` package. These two type systems are related by specification yet cannot be passed directly to each other because their Java signatures belong to different packages.

`CompletionStage` represents a single future result. It suits an asynchronous query or an operation returning one value. It does not represent a multi-element stream and has no per-element request mechanism like Reactive Streams.

When choosing an adapter, start by asking: does the external API return one result, a stream of data, or repeated callbacks? Choosing the right cardinality avoids mistakenly collecting a stream into a future or turning a single result into an unnecessary stream.

## 2. Integrating with Java Flow

Java 9 introduced `Flow.Publisher`, `Flow.Subscriber`, and `Flow.Subscription` in `java.util.concurrent.Flow`. This protocol was designed to be conceptually compatible with Reactive Streams: the subscriber receives a subscription, requests an element count, and can cancel.

However, `java.util.concurrent.Flow.Publisher<T>` is not the same type as `org.reactivestreams.Publisher<T>`. When an external library provides only Java Flow, use Reactor's adapter to convert.

Reactor provides `JdkFlowAdapter` in the adapter module. For the matching Reactor version, add the `reactor-adapter` dependency with the same version as `reactor-core`:

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-adapter</artifactId>
        <!-- Version managed by BOM or dependencyManagement. -->
    </dependency>

Example converting a Flow publisher into a Flux:

    import java.util.concurrent.Flow;
    import reactor.adapter.JdkFlowAdapter;
    import reactor.core.publisher.Flux;

    Flow.Publisher<String> jdkPublisher = jdkClient.events();

    Flux<String> events =
        JdkFlowAdapter.flowPublisherToFlux(jdkPublisher);

After conversion, the pipeline can use Reactor operators:

    Flux<Event> processed =
        JdkFlowAdapter.flowPublisherToFlux(jdkClient.events())
            .map(this::decode)
            .filter(Event::isRelevant)
            .publishOn(Schedulers.parallel())
            .map(this::enrich);

In the reverse direction, when an API expects a `Flow.Publisher`, convert a Reactor publisher using `publisherToFlowPublisher`:

    import java.util.concurrent.Flow;
    import reactor.adapter.JdkFlowAdapter;
    import reactor.core.publisher.Flux;

    Flux<Event> reactorEvents = eventService.events();

    Flow.Publisher<Event> flowPublisher =
        JdkFlowAdapter.publisherToFlowPublisher(reactorEvents);

    jdkConsumer.consume(flowPublisher);

The adapter translates the protocol and signals between the two type systems. It does not turn a source lacking backpressure support into one capable of physically slowing down emission; actual throttling capability still depends on the underlying publisher.

### 2.1. What to Check When Converting Flow

Java Flow and Reactive Streams both share the `request(n)`, `cancel`, `onNext`, `onError`, and `onComplete` model. Nonetheless, when integrating a specific library, verify:

- Whether the publisher adheres to the Flow protocol and demand rules.
- Whether calling `cancel()` stops the underlying source or merely stops forwarding signals to the subscriber.
- Whether the publisher emits signals concurrently in violation of the contract.
- Whether errors are forwarded as-is or wrapped by the adapter.
- Whether the library requires a dedicated executor or scheduler.

Do not introduce an unbounded queue just to bridge two APIs. If the source can emit faster than downstream, define explicit buffer, drop, latest, or overflow policies at the integration boundary.

## 3. Converting CompletionStage and CompletableFuture into Mono

`CompletionStage<T>` represents a single asynchronous outcome. Reactor can convert it into `Mono<T>` via `Mono.fromCompletionStage`.

Example:

    import java.util.concurrent.CompletionStage;
    import reactor.core.publisher.Mono;

    CompletionStage<User> userStage =
        userClient.fetchUser(userId);

    Mono<User> userMono =
        Mono.fromCompletionStage(userStage);

The stage outcome translates to one of the following cases:

- Completes with a value: Mono emits one `onNext`, then `onComplete`.
- Completes with `null`: Mono cannot emit `null` under Reactive Streams; the adapter treats this as an empty result.
- Completes exceptionally: Mono emits `onError`.
- Cancels stage or future: behavior depends on the implementation and how the adapter is configured.

`CompletableFuture<T>` is also a `CompletionStage<T>`, so the same adapter can be used:

    CompletableFuture<Inventory> future =
        inventoryClient.fetchAsync(sku);

    Mono<Inventory> inventory =
        Mono.fromFuture(future);

`Mono.fromFuture` is a convenient option when an API returns `CompletableFuture`. If the API declares the general type `CompletionStage`, `Mono.fromCompletionStage` reflects the input type more accurately.

### 3.1. Does Work Start Before or After Subscribe?

Many APIs that create a `CompletableFuture` start work immediately when the method is called:

    CompletableFuture<User> future =
        userClient.fetchUserAsync(userId);

    Mono<User> user = Mono.fromFuture(future);

In this case, the future was created before any subscriber subscribed to the Mono. The Mono merely wraps the in-progress result; it does not make the external operation lazy.

If you want to create a new future for each subscription, defer the API call:

    Mono<User> user =
        Mono.defer(() ->
            Mono.fromFuture(
                userClient.fetchUserAsync(userId)
            )
        );

On each subscribe, the supplier in `defer` is invoked and creates the corresponding future. This is important when:

- Each subscriber needs an independent request.
- Retries are present and each retry must initiate a fresh operation.
- Parameters or context are determined at subscribe time.
- You do not want to start work when there is no subscriber.

Not every `CompletionStage` is lazy. If a stage was already launched beforehand, wrapping it in `Mono.defer` cannot turn back time to delay already-started work; you must defer the call that creates the stage itself.

### 3.2. Mapping Errors from CompletionStage

When a stage completes exceptionally, Reactor converts the error into `onError`. Some implementations wrap the original error in `CompletionException` or `ExecutionException`. When classifying errors, inspect the root cause rather than assuming the exception type is always the original domain type.

You can map errors at the boundary:

    Mono<User> user =
        Mono.fromCompletionStage(
            userClient.fetchUser(userId)
        )
        .onErrorMap(
            error -> new UserLookupException(
                "Unable to load user",
                unwrapCompletionException(error)
            )
        );

`unwrapCompletionException` in the example is an application helper to extract the cause when the error is wrapped. Preserve the original exception as the cause for logging and tracing. Only translate errors that the current layer has sufficient context to classify.

## 4. Converting Mono into CompletableFuture

When an external library or interface requires `CompletableFuture<T>`, you can convert a Mono using `toFuture()`:

    Mono<User> userMono = userService.findById(userId);

    CompletableFuture<User> userFuture =
        userMono.toFuture();

Calling `toFuture()` subscribes to the Mono to complete the future. The future will:

- Complete with the value when the Mono emits an element.
- Complete with `null` if the Mono completes empty.
- Complete exceptionally if the Mono emits an error.

The difference regarding emptiness must be noted: Reactive Streams does not emit `null` via `onNext`, whereas `CompletableFuture` can complete with `null`. If the calling layer needs to clearly distinguish "not found" from a `null` value, map to an explicit result type such as `Optional<T>`:

    CompletableFuture<Optional<User>> userFuture =
        userService.findById(userId)
            .map(Optional::of)
            .defaultIfEmpty(Optional.empty())
            .toFuture();

When you need to convert an entire `Flux` into a future containing a list, collect the data first:

    CompletableFuture<List<Event>> allEvents =
        eventService.events()
            .collectList()
            .toFuture();

`collectList()` waits for the source to complete and holds elements in memory. Do not use this approach for infinite streams or streams of unbounded size; in those cases, continue processing as a publisher or write data incrementally.

### 4.1. Bidirectional Cancellation

When converting a Mono into a `CompletableFuture`, the future represents the created subscription. If the caller cancels the future, the Reactor adapter can propagate cancellation to the subscription. Conversely, when a subscriber cancels a Mono created from a `CompletableFuture`, Reactor can request canceling the underlying future if the future supports it and the adapter is not configured to suppress cancellation.

However, cancellation does not mean the external operation has definitely stopped:

- `CompletableFuture.cancel()` changes future state and may request task cancellation.
- Running work only stops if the implementation cooperates with cancellation or interruption.
- A request that has already reached a remote server may still be processed.
- A general `CompletionStage` does not necessarily expose a cancel API.

Factory methods from futures and completion stages provide overloads to configure suppressing cancellation of the source. Use the suppress-cancellation option when a future is shared or owned by another component. Do not cancel a shared future merely because one subscriber is no longer interested in the result.

## 5. Choosing the Right Cancellation Boundary and Ownership

When wrapping a future, identify who owns it:

| Case | Handling |
|---|---|
| Future created exclusively for one subscription | Allow cancellation to propagate down if API supports it |
| Future shared among multiple subscribers | Do not let one subscriber cancel work for all remaining parties |
| Future managed by an external component | Agree explicitly on who has authority to cancel |
| Future represents a side effect already sent to a server | Treat cancellation as stopping waiting; do not assume rollback |
| Future is purely a safely stoppable computation | Can propagate cancellation and check stopped status |

Example of a shared future:

    CompletableFuture<Configuration> sharedLoad =
        configurationClient.loadOnce();

    Mono<Configuration> configuration =
        Mono.fromFuture(sharedLoad, true);

In this overload, the `true` parameter tells the adapter to suppress canceling the underlying future when the Mono is canceled. That prevents one subscriber from disrupting work that other subscribers still need. In exchange, the work may continue even though the current subscriber canceled; the component owning the future remains responsible for its lifecycle.

If an independent operation is needed per subscriber, do not use a shared future. Create the future inside `defer` and let the subscription own that operation.

## 6. Combining CompletionStage with Reactor Operators

After converting a stage into a Mono, you can combine it with other reactive sources using operators:

    Mono<Order> order =
        orderRepository.findById(orderId);

    Mono<Customer> customer =
        Mono.defer(() ->
            Mono.fromCompletionStage(
                customerClient.fetchAsync(customerId)
            )
        );

    Mono<OrderView> view =
        order.zipWith(customer, OrderView::new);

`zipWith` waits for both Monos to produce values and then combines them. If either source is empty, the zip result can also be empty; if either source errors, the error propagates according to the operator's semantics.

You can use `flatMap` when the stage result depends on each element of a publisher:

    Flux<EnrichedOrder> enriched =
        orders.flatMap(order ->
            Mono.fromCompletionStage(
                customerClient.fetchAsync(order.customerId())
            )
            .map(customer ->
                new EnrichedOrder(order, customer)
            ),
            16
        );

The concurrency parameter bounds how many customer operations run concurrently via inner publishers. If each call creates a future directly inside the mapper, the corresponding operation starts when the mapper is invoked. `flatMap`'s concurrency limit bounds how many inner publishers are active simultaneously; do not pre-create futures elsewhere and feed them into the pipeline if you want to bound start timing.

## 7. Integrating Publishers from Other Reactive Streams Libraries

Many Java libraries expose `org.reactivestreams.Publisher<T>`. Because `Flux` and `Mono` also implement this interface, you can convert using factories:

    org.reactivestreams.Publisher<Message> external =
        messagingClient.receive();

    Flux<Message> messages = Flux.from(external);

If at most one element is needed:

    Mono<Message> firstMessage = Mono.from(external);

`Flux.from` preserves the publisher's stream of elements. `Mono.from` represents at most one element; it is appropriate when only the first element is needed and stopping the subscription afterward is acceptable. If the entire stream must be processed, do not use `Mono.from` because remaining elements do not belong in the Mono result.

If a library returns its own type yet offers a Reactive Streams adapter, prefer the library's official adapter. For instance, ecosystems like RxJava, Akka/Pekko, or messaging libraries often provide dedicated bridges. Official adapters typically understand better how to translate backpressure, schedulers, errors, and cancellation than a hand-rolled callback queue.

When using RxJava, distinguish backpressure-aware types like `Flowable` from non-backpressured types like `Observable`. Converting an `Observable` into a `Flux` does not create the ability to pause the source; choose the appropriate buffer, drop, or limit policy in the corresponding adapter.

## 8. Integrating Callback APIs with create and push

Not every library returns a Publisher or CompletionStage. A legacy API might accept callbacks when data arrives. Reactor provides `Flux.create`, `Flux.push`, and `Mono.create` to turn callbacks into publishers.

Example of a callback API returning a single result:

    Mono<Profile> profile =
        Mono.create(sink ->
            legacyClient.fetchProfile(
                userId,
                sink::success,
                sink::error
            )
        );

With a callback that can emit multiple events:

    import reactor.core.publisher.FluxSink;

    Flux<Event> events =
        Flux.create(sink -> {
            Listener listener = sink::next;
            legacyClient.addListener(listener);

            sink.onDispose(() ->
                legacyClient.removeListener(listener)
            );
        }, FluxSink.OverflowStrategy.ERROR);

The snippet illustrates registering a listener when a subscriber arrives and removing the listener when the subscription is disposed. In practice, ensure the listener has a compatible callback signature, handle errors from the API, and avoid calling `next` after the sink has terminated.

`Flux.create` fits when callbacks may be invoked from multiple threads or emit multiple elements in push style. `Flux.push` fits better when the source emits sequentially from a single thread. If no strategy is specified, `Flux.create` buffers pending signals by default; for sources that cannot pause, unbounded buffering can grow memory continuously. The example uses `OverflowStrategy.ERROR` to turn exceeding reception capacity into an observable, handleable error.

Do not hold a global listener shared across all subscribers if each subscription needs its own lifecycle. If a listener is shared, use an intentional sharing mechanism and manage registration/unregistration by subscriber count.

## 9. Schedulers and Thread Boundaries

Adapters do not automatically make every callback run on your desired scheduler. A `CompletionStage` may complete on an HTTP client thread, `ForkJoinPool`, or an executor chosen by the library. When a pipeline needs to switch to another scheduler, use `publishOn` or `subscribeOn` in the right place.

Example:

    Mono<Result> result =
        Mono.fromCompletionStage(client.calculateAsync(input))
            .publishOn(Schedulers.parallel())
            .map(this::cpuIntensiveTransform);

`publishOn` moves processing of downstream signals after it to the chosen scheduler. It does not necessarily change which executor the `CompletionStage` uses to complete its work.

If calling a blocking API, move that call onto `boundedElastic`:

    Mono<Document> document =
        Mono.fromCallable(
            () -> legacyClient.loadDocument(documentId)
        )
        .subscribeOn(Schedulers.boundedElastic());

Do not place `publishOn` after a blocking call that already ran on the event loop assuming it offloads the blocking call; place `subscribeOn` around the blocking source to change where the supplier executes.

## 10. Context Does Not Automatically Cross Every Adapter

Reactor Context is attached to a subscription and accessed by Reactor operators via `deferContextual` or `transformDeferredContextual`. An external library or a callback on a separate thread does not inherently know about that Context.

Example reading a correlation ID before invoking a `CompletionStage`:

    Mono<Response> response =
        Mono.deferContextual(context -> {
            String correlationId =
                context.get("correlationId");

            return Mono.fromCompletionStage(
                remoteClient.callAsync(
                    request,
                    correlationId
                )
            );
        });

    response.contextWrite(context ->
        context.put("correlationId", "req-42")
    );

Pass metadata explicitly into external APIs if they need it inside callbacks or requests. Do not assume `ThreadLocal`, MDC, or Reactor Context will automatically appear on threads managed by another library.

If your application uses Reactor's context propagation mechanism and compatible library integrations, configure it per your version's guide. Even with propagation, keep subscription-scoped metadata distinct from global thread state.

## 11. Backpressure Across Integration Boundaries

When both sides support Reactive Streams or Java Flow, the adapter can forward demand between subscriptions. However, when bridging to `CompletionStage` or callback APIs, there is no per-element demand to propagate down.

| Boundary | Throttling Behavior |
|---|---|
| Reactor ↔ Java Flow | Can forward `request`/`cancel` through the adapter |
| Reactor ↔ Reactive Streams Publisher | Uses the Publisher/Subscriber contract directly |
| Reactor ↔ CompletionStage | Single result; no `request(n)` |
| Reactor ↔ Callback push API | Needs buffer, drop, latest, or dedicated pause mechanism |
| Reactor ↔ Blocking API | Throttle concurrent tasks and execution threads |

A Mono wrapping a future has only one result and therefore does not need element-count backpressure. Yet if thousands of futures are created concurrently, the application can still exhaust connections, threads, or memory. Limit concurrency where operations are created, use an appropriate rate limiter or semaphore, and apply timeouts matching business deadlines.

With push callback streams that cannot pause, `Flux.create` can use an overflow strategy. Choose a policy based on data semantics:

- Buffer if data must be kept during bursty load and clear bounds exist.
- Drop if some events can be discarded.
- Latest if only the latest state matters.
- Error if overflow represents a limit violation that must be handled.

## 12. Errors and Cancellation When Combining Multiple Models

When connecting APIs, identify how each kind of error enters the pipeline:

- `CompletionStage` exceptional completion becomes `onError`.
- Reactive Streams or Flow Publishers emit `onError`.
- Callback APIs must call the sink's error branch.
- Synchronous exceptions thrown when creating a publisher must be turned into error signals via `defer`, `fromCallable`, or an appropriate factory.

Example catching both synchronous stage-creation errors and asynchronous stage-completion errors:

    Mono<User> user =
        Mono.defer(() ->
            Mono.fromCompletionStage(
                userClient.fetchAsync(userId)
            )
        )
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(
            UserServiceUnavailable.class,
            error -> userCache.find(userId)
        );

`defer` brings synchronous errors thrown by `fetchAsync` into Reactor's subscription lifecycle. `timeout` bounds how long to wait for a signal and cancels upstream when expired. Whether the remote operation actually stops still depends on how well the client and server support cancellation.

Do not turn all exceptions into empty via `onErrorComplete` if callers need to distinguish "no data" from "service failed." Preserve or map errors according to the business contract.

## 13. Comprehensive Example: Using CompletionStage in a Reactor Pipeline

Suppose a system reads orders with Reactor, calls a customer profile service returning `CompletionStage`, and persists or returns enriched views through reactive repositories:

    record Order(String id, String customerId) {}
    record Customer(String id, String name) {}
    record OrderView(Order order, Customer customer) {}

    Flux<OrderView> orderViews =
        orderRepository.findRecentOrders()
            .flatMap(order ->
                Mono.defer(() ->
                    Mono.fromCompletionStage(
                        customerClient.fetchAsync(
                            order.customerId()
                        )
                    )
                )
                .map(customer ->
                    new OrderView(order, customer)
                )
                .timeout(Duration.ofSeconds(2))
                .onErrorResume(
                    CustomerUnavailableException.class,
                    error -> customerCache.find(order.customerId())
                        .map(customer ->
                            new OrderView(order, customer)
                        )
                ),
                12
            );

In this pipeline:

1. Repository emits orders as a `Flux`.
2. `flatMap` creates an inner `Mono` per order and limits concurrent operations to at most 12.
3. `defer` creates the `CompletionStage` when the inner `Mono` is subscribed to.
4. The stage is converted into a `Mono` so `map`, `timeout`, and `onErrorResume` can be applied.
5. If the profile service fails with a fallback-eligible error, the cache provides a substitute result.
6. Other errors continue propagating downstream.

This example assumes the repository and cache both return Reactor publishers, whereas `fetchAsync` returns a `CompletionStage`. In production, define appropriate timeouts, eligible fallback error types, HTTP client cancellation behavior, and data consistency between the cache and primary service.

## 14. Testing Adapters and Integration Contracts

Verify observable behavior on both sides of the adapter:

- Success values are converted with the right types.
- Errored `CompletionStage` becomes `onError`.
- Empty `Mono` converts to `null` when using `toFuture`, or `Optional` if mapped.
- Cancellation propagates to the source as configured.
- Callback listeners are removed when the subscription is canceled.
- Backpressure or overflow is handled per the selected policy.

Example testing a successful `CompletionStage`:

    CompletableFuture<String> future =
        CompletableFuture.completedFuture("ready");

    StepVerifier.create(Mono.fromFuture(future))
        .expectNext("ready")
        .verifyComplete();

Testing an error:

    CompletableFuture<String> failed =
        new CompletableFuture<>();
    failed.completeExceptionally(
        new IllegalStateException("remote failed")
    );

    StepVerifier.create(Mono.fromFuture(failed))
        .expectError(IllegalStateException.class)
        .verify();

Java Flow tests should use a test publisher or sample publisher that can record `request` and `cancel`. Verify requested element counts, terminal signals, and cancellation at the exact boundary. For callback APIs, use a flag or mock to verify the listener is registered once and removed upon cancel.

## 15. Checklist Before Integrating Another Library

Before connecting an external API into Reactor, verify:

1. Does the API return a single value, a stream of elements, or repeated callbacks?
2. Is its type a Flow Publisher, Reactive Streams Publisher, `CompletionStage`, or custom callback?
3. Is there an official adapter and corresponding dependency?
4. Does work start when calling the API or upon subscribing?
5. Does cancellation propagate to the source, and can the source actually stop?
6. How are synchronous and asynchronous errors converted into `onError`?
7. Is backpressure supported, lost, or replaced by buffer/drop/latest?
8. On which thread do callbacks and futures complete; is a scheduler switch needed?
9. Are Context, correlation ID, and security metadata passed explicitly?
10. Who owns resources and subscriptions when the caller cancels or the application shuts down?
11. Do tests verify success, error, empty, cancellation, and overflow?

Bridging Reactor with Java Flow, `CompletionStage`, and other libraries lets an application use one unified processing pipeline while still leveraging existing APIs. To integrate safely, keep clear distinctions between backpressured streams and single outcomes, between subscription cancellation and stopping external tasks, and between assembly and when work actually starts. The right adapters combined with policies for errors, schedulers, context, and ownership make asynchronous boundaries far easier to control and test.
