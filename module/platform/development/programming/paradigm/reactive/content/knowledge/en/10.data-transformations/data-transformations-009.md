# Encapsulating an Operator Chain into a Reusable Transformation

In a reactive application, multiple data streams often need to apply the same set of processing steps: normalizing input data, checking conditions, recording metrics, enriching information, or converting into the type required by the next layer. Repeating the entire chain of `map`, `filter`, `flatMap`, and error-handling operators in many places quickly makes the codebase hard to read and hard to keep consistent.

Reactor allows encapsulating a chain of operators into a reusable transformation. For `Flux` and `Mono`, the `transform` method accepts a function that converts the current publisher into another publisher. You can name that group of operations, test it independently, and apply it across multiple pipelines. When per-subscriber configuration or state needs to be created, `transformDeferred` provides a way to apply the transformation function at subscription time.

## 1. The Idea of a Reusable Transformation

A reactive operator chain is already a transformation from an input publisher to an output publisher. For example:

    Flux<Order> validOrders =
        orders
            .map(Order::normalize)
            .filter(Order::isValid);

The two steps `map` and `filter` take a `Flux<Order>` and return a new `Flux<Order>`. We can group them into a function:

    Function<Flux<Order>, Flux<Order>> normalizeAndValidate =
        source -> source
            .map(Order::normalize)
            .filter(Order::isValid);

Then apply the function to a source using `transform`:

    Flux<Order> validOrders =
        orders.transform(normalizeAndValidate);

This function describes how to transform the stream without performing a subscription. When a subscriber subscribes to the result, the pipeline executes and the operators process each signal according to the subscriber's demand.

A good transformation usually has a name that expresses its purpose, clear input and output types, does not call `subscribe` itself, and does not hold unintended shared state. That turns a group of operators into a unit that can be read, composed, and tested.

## 2. transform on Flux and Mono

Conceptually, `transform` accepts a function applied to a publisher:

    Input Publisher
        |
        v
    transform(transformation function)
        |
        v
    Output Publisher

With `Flux`, the transformation function typically takes `Flux<T>` and returns a `Publisher<R>` or `Flux<R>`. With `Mono`, the function takes `Mono<T>` and returns a `Publisher<R>` or `Mono<R>`. The output type can stay the same or change data types.

Example with `Flux`:

    Function<Flux<String>, Flux<String>> normalizeNames =
        source -> source
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .map(String::toUpperCase);

    Flux<String> names =
        Flux.just(" An ", "", "Bình ")
            .transform(normalizeNames);

The result is two elements: `AN` and `BÌNH`. The normalization steps are named once and can be applied to many different string sources.

Example with `Mono`:

    Function<Mono<User>, Mono<User>> requireActiveUser =
        source -> source
            .filter(User::isActive)
            .switchIfEmpty(
                Mono.error(new IllegalStateException("User is inactive"))
            );

    Mono<User> user =
        userRepository.findById(userId)
            .transform(requireActiveUser);

Here, the transformation keeps the `Mono<User>` type, while adding a policy that only active users may proceed. If the `Mono` is empty or the user is inactive, downstream receives an error according to the defined policy.

## 3. Splitting an Operator Chain into Named Functions

When a pipeline has multiple responsibilities, it can be split into several smaller transformations instead of creating one large function. Each function should express a concrete business meaning.

Order model example:

    import java.math.BigDecimal;
    import java.util.Locale;
    import reactor.core.publisher.Flux;

    record Order(String id, String email, BigDecimal amount) {
        Order normalized() {
            String normalizedId = id == null ? "" : id.trim();
            String normalizedEmail = email == null
                ? ""
                : email.trim().toLowerCase(Locale.ROOT);
            return new Order(normalizedId, normalizedEmail, amount);
        }

        boolean isValid() {
            return !id.isBlank()
                && !email.isBlank()
                && amount != null
                && amount.signum() >= 0;
        }
    }

    record OrderSummary(String orderId, BigDecimal amount) {}

We can define the normalization and validation transformation:

    Function<Flux<Order>, Flux<Order>> normalizeAndValidate =
        source -> source
            .map(Order::normalized)
            .filter(Order::isValid);

And the summary conversion transformation:

    Function<Flux<Order>, Flux<OrderSummary>> toSummary =
        source -> source.map(
            order -> new OrderSummary(order.id(), order.amount())
        );

Applying each transformation:

    Flux<OrderSummary> summaries =
        incomingOrders
            .transform(normalizeAndValidate)
            .transform(toSummary);

The pipeline clearly expresses business sequence: normalize, drop invalid data, then convert to summaries. Both transformations can be reused individually in other streams requiring the same policy.

One note about the example above: the `Order` record may be constructed with nullable input values; `normalized` converts `null` `id` and `email` into empty strings before `isValid` is called. If data has more complex normalization rules, extract validation into a pure function for easier testing.

## 4. Composing Transformations with Function

Transformations with compatible types can be composed using Java's `Function.andThen` or `Function.compose`. `andThen` applies the second function after the first completes; `compose` applies the passed-in function before the current function.

Example:

    Function<Flux<Order>, Flux<Order>> normalizeAndValidate =
        source -> source
            .map(Order::normalized)
            .filter(Order::isValid);

    Function<Flux<Order>, Flux<OrderSummary>> toSummary =
        source -> source.map(
            order -> new OrderSummary(order.id(), order.amount())
        );

    Function<Flux<Order>, Flux<OrderSummary>> orderSummaryPipeline =
        normalizeAndValidate.andThen(toSummary);

    Flux<OrderSummary> summaries =
        incomingOrders.transform(orderSummaryPipeline);

The output of `normalizeAndValidate` is `Flux<Order>`, matching the input type of `toSummary`. Because the two functions are type-compatible, `andThen` produces a combined function.

When transformations change data types, check ordering and generic types carefully. You cannot compose two arbitrary `Function`s if the output type of the first is incompatible with the input type of the second.

You do not have to build a single combined `Function` for every pipeline. If composing makes variable names or generics overly complex, calling `transform` step by step is often easier to read:

    Flux<OrderSummary> summaries =
        incomingOrders
            .transform(normalizeAndValidate)
            .transform(toSummary);

Both approaches serve the same goal; choose whichever helps readers clearly see business boundaries.

## 5. When Does transform Apply the Transformation Function?

`transform` applies the transformation function when the pipeline is assembled. The function receives the source publisher and returns a publisher wrapped with the operators. The resulting publisher is still lazy: data-processing operations only run when a subscriber subscribes.

The difference between when the function is applied and when elements are processed is important:

| Phase | What Happens |
|---|---|
| Assembly | The function passed to `transform` is applied to build the pipeline structure |
| Subscribe | A subscriber subscribes to the publisher; the source begins executing on demand |
| Signal | Operators process `onNext`, `onError`, or `onComplete` sequentially |

If the transformation function creates a stateful object outside the callbacks, such as an `AtomicLong`, that object may be created once at assembly time and retained in the pipeline across multiple subscribers. This may be intentional, but is usually inappropriate when state must be independent per subscriber.

Example illustrating state created at assembly time:

    Flux<String> numbered =
        Flux.just("A", "B")
            .transform(source -> {
                AtomicLong counter = new AtomicLong();
                return source.map(
                    value -> counter.incrementAndGet() + ":" + value
                );
            });

If the same `numbered` publisher is subscribed to multiple times, the `counter` above is retained in the assembled pipeline. A later subscriber can continue counting from the previous subscriber. If subscribers run concurrently, `AtomicLong` guarantees atomic increments but remains a shared counter.

## 6. transformDeferred for Per-Subscriber Configuration

When you need to create fresh state or apply separate logic each time a subscriber subscribes, use `transformDeferred`. The transformation function is called for each subscription, so it can initialize resources or state tied to that subscriber.

Example:

    Flux<String> numberedPerSubscriber =
        Flux.just("A", "B")
            .transformDeferred(source -> {
                AtomicLong counter = new AtomicLong();
                return source.map(
                    value -> counter.incrementAndGet() + ":" + value
                );
            });

Each time `subscribe` is called, the function passed to `transformDeferred` creates a new `AtomicLong`. Therefore, each subscriber starts from 1:

    numberedPerSubscriber.subscribe(System.out::println);
    numberedPerSubscriber.subscribe(System.out::println);

Each subscription receives `1:A` and `2:B` in turn. The second subscriber also starts over at `1:A` because state was created specifically for that subscription.

Comparison:

| Criterion | transform | transformDeferred |
|---|---|---|
| When the transformation function runs | At assembly | Once per subscription |
| State created inside the function | Shared across subscriptions of the assembled pipeline | Each subscription has its own state |
| Common purpose | Encapsulating a fixed operator structure | Creating per-subscriber logic or state |
| Overhead | Transformation function is applied once | Transformation function is re-applied per subscriber |

Do not use `transformDeferred` merely to make a pipeline lazy; both `transform` and `transformDeferred` produce lazy publishers. Choose `transformDeferred` when building the pipeline branch itself needs to happen separately for each subscription.

## 7. Separating Policy by Subscriber Context

In Reactor, `Context` is data attached to a subscription, commonly used to propagate metadata such as correlation IDs, tenants, or authentication info through a pipeline without adding parameters to every method.

When transformation logic needs to read `Context`, you can use `transformDeferredContextual`. This function receives the current publisher and the subscription's `ContextView`:

    Flux<Event> taggedEvents =
        eventSource.events()
            .transformDeferredContextual((source, context) -> {
                String tenantId =
                    context.getOrDefault("tenantId", "public");

                return source.doOnNext(
                    event -> log.debug(
                        "tenant={} event={}", tenantId, event.id()
                    )
                );
            });

    taggedEvents
        .contextWrite(context -> context.put("tenantId", "tenant-42"))
        .subscribe(this::handleEvent);

`Context` is read when the subscription is established, so each subscriber can supply a different `tenantId`. `transformDeferredContextual` is useful when constructing pipeline branches depends on subscriber metadata. Avoid storing `ContextView` in a global variable or using it after the subscription has ended.

Do not use `Context` as a substitute for business data that should be passed explicitly in domain models. `Context` is suited for cross-cutting metadata across a pipeline; data that must be validated, persisted, or returned should stay in application data types.

## 8. Error Handling Inside a Transformation

A transformation can add a shared error policy across multiple pipelines. For example, a group of operations can translate technical errors into domain errors:

    Function<Flux<Order>, Flux<Order>> mapOrderErrors =
        source -> source.onErrorMap(
            error -> new OrderProcessingException(
                "Unable to process order stream",
                error
            )
        );

    Flux<Order> processed =
        incomingOrders
            .transform(normalizeAndValidate)
            .transform(mapOrderErrors);

`onErrorMap` transforms an upstream error into a new error while preserving the original exception as its cause. The error remains a terminal signal unless a recovery operator follows it.

If there is a shared fallback, you can encapsulate `onErrorResume`:

    Function<Flux<Price>, Flux<Price>> useCachedPrices =
        source -> source.onErrorResume(
            PriceServiceUnavailable.class,
            error -> cache.latestPrices()
        );

    Flux<Price> prices =
        remotePrices.transform(useCachedPrices);

Place error policies at the right boundaries. A shared transformation should not swallow every error with a default value if different pipelines have different business requirements. Errors that require retry, fallback, or propagating failure to the caller should be clearly categorized.

## 9. Do Not Subscribe Inside a Transformation

The function passed to `transform` should only construct and return a new publisher. Do not call `subscribe` inside that function:

    // Avoid: creates a subscription detached from the outer pipeline.
    Function<Flux<Order>, Flux<Order>> wrong =
        source -> {
            source.subscribe(this::saveOrder);
            return source;
        };

The snippet above creates an extra subscription as soon as the transformation function is applied. When a subscriber subscribes to the resulting publisher, the source may run in that side subscription and run again in the outer subscription. Errors, cancellation, and backpressure of the outer pipeline also can no longer manage that side subscription.

Return the publisher with the operators attached:

    Function<Flux<Order>, Flux<Order>> saveOrders =
        source -> source.doOnNext(this::saveOrder);

    Flux<Order> result = incomingOrders.transform(saveOrders);

For asynchronous persistence, use `flatMap` to bring the save publisher into the same pipeline:

    Function<Flux<Order>, Flux<Order>> persistOrders =
        source -> source.flatMap(
            orderRepository::save,
            16
        );

`flatMap` limits the number of concurrent saves to 16 in this example. Errors and cancellation of the branch remain part of the same externally managed subscription.

## 10. Testing Transformations Independently

Because a transformation is a function taking a publisher and returning a publisher, you can test it with a small source without starting the entire application.

Example testing order normalization and validation:

    Order valid = new Order(
        " order-1 ",
        " USER@EXAMPLE.COM ",
        new BigDecimal("125.00")
    );

    Order invalid = new Order(
        " ",
        "bad@example.com",
        new BigDecimal("10.00")
    );

    StepVerifier.create(
            Flux.just(valid, invalid)
                .transform(normalizeAndValidate)
        )
        .expectNextMatches(order ->
            order.id().equals("order-1")
                && order.email().equals("user@example.com")
        )
        .verifyComplete();

The test verifies that the valid element is normalized and the invalid element is dropped. The transformation can be tested independently with different sources such as `Flux.just`, `Flux.fromIterable`, or publishers from network clients.

Testing that `transformDeferred` creates separate state per subscriber:

    StepVerifier.create(numberedPerSubscriber)
        .expectNext("1:A", "2:B")
        .verifyComplete();

    StepVerifier.create(numberedPerSubscriber)
        .expectNext("1:A", "2:B")
        .verifyComplete();

Both subscriptions start from 1. If `transform` were used with a counter created inside the transformation function, the second subscription would continue from the state used in the first subscription; that result differs from the example's intent.

You can test errors and fallbacks with `expectError` or `expectNext` plus `verifyComplete` depending on the encapsulated policy. When a transformation uses `Context`, test at least two subscriptions with different `Context` values to verify their data is not mixed.

## 11. Organizing a Transformation Library in an Application

When a project has many pipelines, place transformations by business domain or feature rather than dumping everything into a single generic utility class.

Example structure:

    order/
      OrderTransforms.java
      OrderRepository.java
      OrderService.java

`OrderTransforms` can provide functions such as `normalizeAndValidate`, `enrichWithCustomer`, and `mapOrderErrors`. `OrderService` composes them according to the business flow; the repository is solely responsible for data access.

A transformation should:

- Have a name expressing the outcome or policy it applies.
- Keep input and output types clear.
- Perform a single cohesive set of responsibilities.
- Never call `subscribe` itself or block waiting for results.
- Not retain shared mutable state unless that is intentionally controlled.
- Have tests for valid data, invalid data, and errors.

There is no need to wrap a simple `map` used only once. `transform` is useful when a group of operators has its own meaning, is reused, or needs to be tested as a unit. Splitting too finely forces readers to jump across many functions to understand one pipeline; keep boundaries at a level that helps the business domain.

## 12. Common Misconceptions

**Thinking `transform` subscribes to the source.** `transform` only applies a function to construct a new publisher. Subscription is still decided by whoever consumes the resulting publisher.

**Thinking `transform` and `transformDeferred` are identical.** `transform` applies the function at assembly time; `transformDeferred` re-applies the function for each subscription. The difference becomes apparent when the function creates state or configuration.

**Using `transformDeferred` to mutate shared state.** State that must be isolated per subscriber should be created inside the deferred function or inside an appropriately deferred source.

**Calling `subscribe` inside a transformation function.** Doing so creates a side subscription and detaches it from the main pipeline's backpressure, errors, and cancellation.

**Packing too many responsibilities into one `Function`.** A monolithic transformation is hard to reuse and test. Split by business policy, then compose in the needed order.

**Assuming every error should fall back the same way.** Business errors, data errors, and infrastructure errors have different meanings. Choose `onErrorMap`, `onErrorResume`, or propagate the error depending on the caller's contract.

## 13. Checklist Before Reusing a Transformation

Before putting an operator chain into a shared library, determine:

1. Which publisher type does the transformation accept and which type does it return?
2. Do the steps in the function belong to the same business responsibility?
3. Should the function be applied at assembly time or created per subscriber?
4. Is any mutable state retained across subscriptions?
5. Does the function preserve backpressure and cancellation by returning the publisher?
6. What policy governs errors: forwarded, mapped, or fallen back?
7. Are there any `subscribe` calls or blocking operations inside the function?
8. Has `StepVerifier` verified outputs, errors, and per-subscription behavior?

When using `transform` to name an operator chain and `transformDeferred` for logic that must be created per subscription, `Mono` and `Flux` pipelines become readable, consistent, and easy to test. Reusable transformations preserve the reactive model: the publisher describes the work, the subscriber decides when to consume, and backpressure and cancellation flow through the same publisher chain.
