# Conditional Processing When One Input Produces Zero or One Output

In the **Data Transformations** chapter, this lesson focuses on scenarios where one input may produce either exactly one result or no result at all. This pattern is very common in applications: looking up a user that may not exist, checking whether an order qualifies for a promotion, filtering records by access permissions, or converting an optional value into reactive data.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides learners to: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Within the scope of this lesson, we use Reactor transformations to clearly preserve three possibilities: emitting a value, completing without emitting a value, or terminating with an error.

## 1. The Zero-or-One Result Model with Mono

`Mono<T>` represents a publisher that can emit at most one element of type `T`. When processing a single input, the outcome can take three forms:

| Business Outcome | Mono Signal |
|---|---|
| Result present | `onNext(value)`, followed by `onComplete()` |
| No result | `onComplete()` without `onNext` |
| Processing failure | `onError(error)` |

The diagram below illustrates the decision flow for a single input:

```mermaid
flowchart TD
    A["Single input"] --> B["Find or transform data"]
    B --> C{"Valid result?"}
    C -->|Yes| D["Mono emits one value"]
    C -->|No| E["Mono.empty()"]
    B -->|Error during processing| F["Mono emits onError"]
    D --> G["onComplete"]
    E --> G
```

Having no result and encountering an error are two distinct states. For instance, not finding a user may be a normal case represented by `Mono.empty()`. An unreachable database, on the other hand, is an error that should be propagated via `onError` or handled by error-recovery operators.

When designing a pipeline, explicitly decide whether "no data" is a valid business outcome or must be turned into an error. That decision shapes how you use `filter`, `flatMap`, `switchIfEmpty`, and error-handling operators.

## 2. Using filter to Keep or Discard a Value

`filter(predicate)` checks the element emitted from upstream. If the condition returns `true`, the element is forwarded. If the condition returns `false`, the `Mono` completes without emitting an element.

```java
Mono<Order> eligibleOrder =
    orderRepository.findById(orderId)
        .filter(Order::isPaid);
```

If the repository finds a paid order, `eligibleOrder` emits that order. If the order is not found or has not been paid, the publisher completes empty.

Another example is emitting only active user information:

```java
Mono<UserProfile> activeProfile =
    userRepository.findById(userId)
        .filter(User::isActive)
        .map(UserProfile::from);
```

The pipeline may emit no value in two cases: the repository finds no user, or the user exists but is inactive. If you need to distinguish between those two causes, check the status before merging them into the same empty branch.

`filter` is suitable when you only need to decide whether to keep or discard the current value itself. The predicate should be a synchronous, fast check with no side effects. If the condition requires calling an asynchronous service, do not call `block()` inside the predicate; use `filterWhen` or `flatMap`.

## 3. Using flatMap When the Transformation May Produce No Result

`map` turns one value into another value. In contrast, `flatMap` turns one value into a new publisher and flattens that publisher's result into the pipeline. With `Mono.flatMap`, the returned publisher may emit one value, complete empty, or emit an error.

For example, a promotion code only produces a discount when the order meets a threshold:

```java
Mono<Discount> discountFor(Order order) {
    if (order.total().compareTo(new BigDecimal("500000")) >= 0) {
        return Mono.just(new Discount(new BigDecimal("50000")));
    }

    return Mono.empty();
}

Mono<Discount> discount =
    orderRepository.findById(orderId)
        .flatMap(this::discountFor);
```

If the order is not found, upstream is already empty so `discountFor` is not called. If the order is found but its total is below the threshold, `discountFor` returns `Mono.empty()`; the entire pipeline also completes empty. If eligible, the pipeline emits a `Discount`.

`flatMap` is especially useful when the next transformation already returns a `Mono`, such as looking up permissions, checking status from another service, or querying related data:

```java
Mono<UserView> visibleUser =
    userRepository.findById(userId)
        .flatMap(user ->
            permissionService.canRead(user)
                .filter(Boolean::booleanValue)
                .map(allowed -> UserView.from(user))
        );
```

In this example, the permission check result is a `Mono<Boolean>`. If the user lacks permission, `filter` makes the permission publisher complete empty, and `flatMap` emits no `UserView` either. If allowed, the pipeline creates exactly one view.

Do not use `map` and end up creating a `Mono<Mono<T>>` when your intent is to flatten an inner publisher. For example:

```java
// Result type is Mono<Mono<Discount>>
Mono<Mono<Discount>> nested =
    orderRepository.findById(orderId)
        .map(this::discountFor);

// flatMap flattens the inner publisher into Mono<Discount>
Mono<Discount> flattened =
    orderRepository.findById(orderId)
        .flatMap(this::discountFor);
```

Choose `map` when the mapping function returns a plain value. Choose `flatMap` when the mapping function returns a publisher and the result may be asynchronous or empty.

## 4. Using filterWhen for Asynchronous Conditions

Some conditions cannot be evaluated immediately in memory. For instance, read access to a record must be verified via an authorization service. `filterWhen` accepts a function returning a Boolean publisher, waits for the check result, and then decides whether to forward the original element.

```java
Mono<Document> readableDocument =
    documentRepository.findById(documentId)
        .filterWhen(document ->
            accessService.canRead(currentUserId, document.getId())
        );
```

If `canRead` emits `true`, the document is forwarded. If it emits `false` or the checking publisher completes without emitting a Boolean, the document is dropped and the result is an empty `Mono`. If the permission check emits an error, the error is propagated downstream.

With `Mono`, the input has at most one element, so the asynchronous check happens for at most one value. This operator keeps the pipeline reactive without blocking a thread to wait for the check result.

Have the authorization service return `Mono<Boolean>` or a compatible publisher type. Do not call `block()` inside a predicate:

```java
// Avoid: blocks the thread executing the pipeline
.filter(document ->
    accessService.canRead(document).block()
)
```

Blocking in this way defeats asynchronous processing, can stall the scheduler, and is especially dangerous if invoked on an event loop.

## 5. Using handle When Deciding to Emit or Drop in the Same Step

`handle` lets you write a conditional processing step: it receives an element and decides whether to call `sink.next(value)`, emit nothing, or emit an error. This combines checking and transformation when the logic has multiple branches.

```java
Mono<NormalizedCode> normalizedCode =
    Mono.justOrEmpty(rawCode)
        .handle((code, sink) -> {
            String normalized = code.trim().toUpperCase(Locale.ROOT);

            if (normalized.matches("[A-Z]{2}-[0-9]{4}")) {
                sink.next(new NormalizedCode(normalized));
            }
        });
```

If the code is valid, `handle` emits a `NormalizedCode`. If the code is invalid, the function does not call `sink.next`, so the publisher completes empty. If invalid data needs to be represented as an error, you can call `sink.error(new InvalidCodeException(...))`.

Here `Mono.justOrEmpty(rawCode)` also handles a `null` input: the source completes empty and the `handle` callback is not invoked.

With a `Mono` source, each execution has at most one input and `handle` should emit at most one output. Do not call `sink.next` multiple times for the same element in a `Mono` pipeline. If you need to emit multiple elements, use `Flux` and design the transformation for the desired output cardinality.

`handle` is suited for synchronous logic. If deciding whether to emit or drop depends on an asynchronous operation, use `flatMap` or `filterWhen` instead of trying to run an asynchronous task inside `handle`'s callback.

## 6. Turning an Empty Branch into a Default Value or Alternative Publisher

After `filter` or `flatMap`, a publisher may complete empty. If business rules require a default result, Reactor provides two commonly used operators.

### defaultIfEmpty: replace with a concrete value

`defaultIfEmpty(value)` emits a default value when upstream completes without emitting any element:

```java
Mono<String> displayName =
    userRepository.findById(userId)
        .flatMap(user -> Mono.justOrEmpty(user.getDisplayName()))
        .defaultIfEmpty("Guest");
```

If a display name exists, the pipeline emits that name. If the user does not exist or the display name is `null`, the pipeline emits `"Guest"`. Combining `flatMap` with `Mono.justOrEmpty` converts a nullable value into a potentially empty branch without violating the rule forbidding `null` emissions.

The default value must be a valid non-`null` value. `defaultIfEmpty` does not run when upstream emits an error; errors still follow the `onError` branch.

### switchIfEmpty: switch to another publisher

`switchIfEmpty(alternate)` subscribes to an alternative publisher if upstream completes empty:

```java
Mono<Product> product =
    productRepository.findBySku(sku)
        .switchIfEmpty(
            catalogClient.findInExternalCatalog(sku)
        );
```

If the internal repository finds the product, the alternative publisher is not subscribed to. If no product is found, the pipeline switches to looking it up in the external catalog. The alternative publisher may also be empty or emit an error; those signals continue propagating downstream.

If constructing the alternative publisher is expensive or must be deferred until the empty branch actually occurs, use `defer`:

```java
Mono<Product> product =
    productRepository.findBySku(sku)
        .switchIfEmpty(
            Mono.defer(() -> catalogClient.findInExternalCatalog(sku))
        );
```

The argument passed to `switchIfEmpty` is evaluated at assembly time like any Java argument. `Mono.defer` defers invoking the alternative publisher factory until the branch switch is actually needed. This matters if the factory method has side effects or starts work immediately when called.

### Choosing an Alternative Branch or Keeping an Empty Result?

| Requirement | Operator |
|---|---|
| Emit a constant value when there is no result | `defaultIfEmpty(value)` |
| Run another publisher when there is no result | `switchIfEmpty(alternate)` |
| No result is a valid state and downstream decides | Keep `Mono.empty()` |
| No result must become a business error | `switchIfEmpty(Mono.error(...))` |

For example, if an account is not found and business rules require returning an error:

```java
Mono<Account> requiredAccount =
    accountRepository.findById(accountId)
        .switchIfEmpty(
            Mono.error(new AccountNotFoundException(accountId))
        );
```

Do not use `onErrorResume` to handle an empty case. Empty is a completion signal with no elements, not an error.

## 7. Distinguishing Empty, Default Values, and Errors

The three cases below have different meanings and should be kept distinct in your design:

```java
Mono<User> found =
    userRepository.findById(userId);

Mono<User> withFallback =
    found.switchIfEmpty(Mono.just(guestUser));

Mono<User> asError =
    found.switchIfEmpty(
        Mono.error(new UserNotFoundException(userId))
    );
```

- `found` preserves the repository's outcome: if the user exists, it emits one value; if not, it completes empty.
- `withFallback` converts the empty case into a guest user.
- `asError` converts the empty case into a business error.

If the repository encounters a connection error, all three pipelines receive that error. `switchIfEmpty` does not replace the error branch. To recover from errors, use operators such as `onErrorResume` according to your error-handling policy:

```java
Mono<User> user =
    userRepository.findById(userId)
        .onErrorResume(DatabaseUnavailableException.class,
            error -> cacheRepository.findById(userId));
```

This example only switches to the cache when upstream emits the specified exception type. If the repository completes empty, the `onErrorResume` branch does not run. If you want a fallback both when not found and when an error occurs, deliberately combine both branches while considering the business meaning of each case.

## 8. Building a Complete Pipeline for a Single Input

Suppose the system receives an order ID. The requirement is to find the order, keep only paid orders, check read permission asynchronously, and then map to a DTO. If no matching order exists, the system returns an `"unavailable"` status DTO.

```java
Mono<OrderView> getOrderView(String orderId, String userId) {
    return orderRepository.findById(orderId)
        .filter(Order::isPaid)
        .filterWhen(order ->
            permissionService.canRead(userId, order.getId())
        )
        .map(OrderView::from)
        .switchIfEmpty(
            Mono.just(OrderView.unavailable(orderId))
        );
}
```

Processing flow:

1. The repository emits an order or completes empty.
2. `filter` drops unpaid orders.
3. `filterWhen` checks access permission asynchronously.
4. `map` converts a valid order into an `OrderView`.
5. `switchIfEmpty` emits the default DTO if any filtering step causes the stream to become empty.

One business point to consider: the pipeline above collapses multiple reasons into the same fallback branch. Order not found, unpaid order, and unauthorized user all lead to the same DTO. If the API needs to return different status codes for each reason, model those outcomes as explicit data types or branch before merging them.

If a query error or permission-check error occurs, the pipeline emits `onError`; `switchIfEmpty` does not turn that error into an `"unavailable"` DTO. That is usually the desired behavior because infrastructure failures should not be masked as normal business outcomes.

## 9. Testing Branches With and Without Results

With `StepVerifier`, test the value-present, empty, and error cases. For example:

```java
StepVerifier.create(
        Mono.just(10).filter(value -> value > 5)
    )
    .expectNext(10)
    .verifyComplete();

StepVerifier.create(
        Mono.just(3).filter(value -> value > 5)
    )
    .verifyComplete();

StepVerifier.create(
        Mono.<Integer>empty()
            .defaultIfEmpty(0)
    )
    .expectNext(0)
    .verifyComplete();

StepVerifier.create(
        Mono.just("invalid")
            .flatMap(value -> Mono.empty())
    )
    .verifyComplete();
```

The first test verifies that a value matching the condition is kept. The second test verifies that a false predicate yields an empty stream. The third test verifies that the default value is emitted when the source is empty. The fourth test verifies that `flatMap` can turn one input into zero outputs.

You can test the error branch separately:

```java
StepVerifier.create(
        Mono.<String>empty()
            .switchIfEmpty(
                Mono.error(new IllegalStateException("missing"))
            )
    )
    .expectErrorMessage("missing")
    .verify();
```

For `filterWhen`, test at least three cases: the condition publisher emitting `true`, emitting `false`, and emitting an error. This verifies that asynchronous outcomes are accurately reflected as output, emptiness, or error.

## 10. Common Pitfalls in Conditional Processing

- **Using `map` for a transformation that may produce no result.** If the mapper needs to return a publisher, use `flatMap`; if you only need to drop elements conditionally, use `filter`.
- **Returning `null` from a mapper.** Reactive Streams does not allow emitting `null`. Represent no result with `Mono.empty()`, `Mono.justOrEmpty(...)`, or an appropriate `flatMap` branch.
- **Blocking to evaluate an asynchronous condition.** Never call `block()` inside `filter`; use `filterWhen` or `flatMap`.
- **Confusing empty with error.** `switchIfEmpty` only handles completion without elements; `onErrorResume` handles error signals.
- **Eagerly creating a fallback.** If creating the alternative publisher needs to be deferred, wrap it in `Mono.defer`.
- **Collapsing multiple empty reasons when the API needs to distinguish them.** Preserve information about why data was excluded if business rules require distinct responses.
- **Calling `subscribe()` inside a transformation.** This detaches a processing branch from the pipeline, making errors and lifecycle hard to coordinate. Return the publisher from `flatMap` so Reactor manages the full signal chain.

## 11. Practice Exercise

An API receives a `customerId` and needs to return viewable customer details. The repository returns `Mono<Customer>`, and the authorization service returns `Mono<Boolean>`.

Write a pipeline satisfying the following requirements:

1. Find the customer by ID; if not found, the result must complete empty.
2. Keep only customers with an active status.
3. Check read permission using an asynchronous publisher.
4. If the customer is valid and authorized, map to `CustomerView`.
5. If there is no result, choose one of two policies: emit `CustomerView.unavailable()` or turn it into `CustomerNotAvailableException`.
6. If the authorization service encounters an error, preserve that error so the error-handling layer decides how to respond.

After writing it, use `StepVerifier` to test an active and authorized customer, an inactive customer, a non-existent customer, an unauthorized user, and an error from the authorization service. Explain why `switchIfEmpty` handles the no-result cases but does not handle errors from the service.

When a single input can produce zero or one output, choose the operator according to each step's meaning: `filter` to keep or drop a value, `flatMap` to compose a reactive transformation, `filterWhen` for asynchronous checks, `handle` to emit or drop in synchronous logic, and `switchIfEmpty` to decide what happens when there is no result.
