# Representing Responses with Data, Empty Completion, and Failure

Request-response is RSocket's interaction model for sending one request and receiving at most one result. In Java, Reactor typically represents that result with **Mono<T>**. A `Mono` can emit one value and complete, complete without emitting a value, or terminate with an error. These three states carry different meanings for the client and must be clearly designed on both the server and client sides.

For example, when looking up an order, the server might return the found order, indicate that no matching order exists, or report an error when the request is invalid or the storage service fails. How you choose between a response with data, an empty completion, and an error affects how the client displays results, retries, logs, and handles business logic.

## Learning objectives

After this lesson, you can:

- Describe the three terminal states of **Mono** in a request-response interaction.
- Implement Spring RSocket handlers returning data, empty, or error results.
- Distinguish missing-data cases from technical errors and business errors.
- Handle empty completion and error signals on the client side.
- Choose when to use a response DTO with explicit result types instead of using errors for every case.
- Apply timeouts, conditional retries, and cancellation without breaking request semantics.
- Test each state using Reactor Test and `StepVerifier`.

## 1. Request-response and Mono

Request-response consists of one request from the requester and one result from the responder. It suits operations such as reading a profile, checking order status, calculating fees, or confirming a command.

In Spring RSocket, handlers typically return **Mono<T>**:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload OrderQuery query) {
        return orderService.findById(query.orderId());
    }
}
~~~

On the client side, **RSocketRequester** sends the request and decodes the response into the expected type:

~~~java
Mono<OrderView> response = requester
        .route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class);
~~~

**retrieveMono(OrderView.class)** returns a `Mono`. The client needs to handle all three possibilities: receiving an `OrderView`, completing with no value, or terminating with an error. You should not assume every successful request necessarily emits an object.

### 1.1. The three states of Mono

| State | Reactor signal | Application-layer meaning |
|---|---|---|
| With data | **onNext(value)** then **onComplete()** | The server returned a result |
| Empty completion | **onComplete()** without **onNext** | The request completed successfully, but there is no value |
| Failure | **onError(error)** | The request did not complete successfully; the client receives an error |

A `Mono` emits at most one value. After **onComplete** or **onError**, the publisher has terminated and emits no further signals. **onError** is a terminal signal; to recover, you must switch to another publisher using an operator like **onErrorResume** or perform a retry.

At the RSocket boundary, the runtime translates reactive signals into interaction signals. A response with data is sent as a completed payload; an empty result is observed on the client as completion without an application value; an error is transmitted through the interaction's error path. The exact byte representation of an empty payload depends on the adapter and codec, so application code should rely on `Mono` semantics rather than assuming an empty object exists.

## 2. Successful response with data

When data is found, the service emits a value. **Mono.just** is suitable when the value is already available:

~~~java
public Mono<OrderView> findCached(String orderId) {
    OrderView cached = cache.get(orderId);

    if (cached == null) {
        return Mono.empty();
    }

    return Mono.just(cached);
}
~~~

For asynchronous operations, a repository or service typically returns a `Mono`:

~~~java
public Mono<OrderView> findById(String orderId) {
    return orderRepository.findById(orderId)
            .map(order -> new OrderView(
                    order.getId(),
                    order.getStatus(),
                    order.getTotal()
            ));
}
~~~

If the repository finds the order, **map** transforms the entity into a DTO and `Mono` emits exactly one `OrderView`. When the client receives the value, it can continue processing with **map**, **flatMap**, or **doOnNext**:

~~~java
Mono<OrderView> response = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .doOnNext(order -> log.info(
                "Received order {} with status {}",
                order.id(), order.status()
        ));
~~~

**doOnNext** only runs when `Mono` emits a value. It does not run when the response completes empty. If you need to observe every termination, including empty and error cases, choose appropriate hooks such as **doOnSuccess**, **doOnError**, and **doFinally**, and understand that the argument to **doOnSuccess** can be `null` when the `Mono` completes empty.

### 2.1. Do not use null as a response

Reactive Streams does not allow emitting `null` as an element. The following code is invalid:

~~~java
// Invalid: Mono.just does not accept null.
return Mono.just(null);
~~~

If there is no value, use **Mono.empty()**. If there is a valid value, use **Mono.just(value)** or the corresponding asynchronous publisher. **Mono.fromCallable** also completes empty when the callable returns `null`, though returning `null` should be avoided if the state can be expressed more explicitly.

## 3. Empty completion: request succeeds with no value

**Mono.empty()** emits **onComplete** without emitting **onNext**. This is not an error. It expresses that the operation ended normally but has no result to return.

For example, when the repository does not find an order:

~~~java
public Mono<OrderView> findById(String orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView);
}
~~~

If the repository returns **Mono.empty()**, the handler also completes empty. This can be appropriate when "no record found" is a normal outcome of the query.

An operation that needs no return value can also use **Mono<Void>**:

~~~java
public Mono<Void> recordAuditEvent(AuditEvent event) {
    return auditRepository.save(event).then();
}
~~~

**then()** discards the value from the source publisher and keeps only the completion or error signal. When using **Mono<Void>** for request-response, the client usually only cares whether the request completed successfully or failed, without expecting a DTO.

### 3.1. Handling empty responses on the client

The client can convert an empty completion into a default result using **defaultIfEmpty**:

~~~java
Mono<String> orderIdResult = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .map(OrderView::id)
        .defaultIfEmpty("NOT_FOUND");
~~~

Or use **switchIfEmpty** when wanting to run an alternative publisher:

~~~java
Mono<OrderView> order = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .switchIfEmpty(Mono.defer(() -> {
            log.info("Order ORD-1042 was not found");
            return Mono.empty();
        }));
~~~

**defaultIfEmpty** emits a fallback value. **switchIfEmpty** subscribes to an alternative publisher if the source completes empty. Use **defer** when creating the alternative publisher has side effects or should be deferred until actually needed.

If the client wants to turn the empty case into an application-layer error, it can make that explicit:

~~~java
Mono<OrderView> requiredOrder = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .switchIfEmpty(Mono.error(
                new OrderNotFoundException("ORD-1042")
        ));
~~~

In this example, the remote interaction completed empty; the client itself proactively interprets that state as **OrderNotFoundException**. This is a client-side decision and does not mean the server sent an error response.

### 3.2. When to use empty vs. returning a DTO?

Empty completion is concise when the caller only needs to know whether a result exists or not. However, it carries no reason or supplementary data. If the client needs to distinguish between multiple business outcomes, return a response with an explicit type.

For example, a query can return **Found** or **NotFound**:

~~~java
public sealed interface OrderLookupResult {
    record Found(OrderView order) implements OrderLookupResult {}
    record NotFound(String orderId) implements OrderLookupResult {}
}
~~~

The service converts the repository result into one of the two types:

~~~java
public Mono<OrderLookupResult> lookup(String orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView)
            .map(order -> (OrderLookupResult)
                    new OrderLookupResult.Found(order))
            .defaultIfEmpty(new OrderLookupResult.NotFound(orderId));
}
~~~

In this design, both outcomes are successful responses with data. The client can display the "not found" state without going through an exception-handling branch. This is helpful when "not found" is an expected business outcome.

| Representation | Use when |
|---|---|
| **Mono.empty()** | Having no result is normal and the caller needs no additional information |
| **Found** / **NotFound** DTO | The caller needs to distinguish multiple business outcomes or needs data describing the outcome |
| **Mono.error(...)** | The request cannot complete due to authentication errors, invalid input, system state, or abnormal conditions per the API contract |

There is no universal rule that every "not found" case must be empty or must be an error. Choose based on the API contract and apply it consistently across all clients.

## 4. Failure: error signals and RSocket errors

When an operation cannot complete, the publisher emits **onError**. Create an error in Reactor using **Mono.error**:

~~~java
public Mono<OrderView> findRequired(String orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView)
            .switchIfEmpty(Mono.error(
                    new OrderNotFoundException(orderId)
            ));
}
~~~

Here, the service chooses the contract that a missing order is an error. When the handler returns an errored `Mono`, the RSocket runtime translates the error into a failed outcome for the interaction. The client observes an error signal in the received `Mono`.

Do not rely on assuming that a custom exception object on the server will be reconstructed identically on the client. Across the network boundary, the runtime may only transmit an error code and descriptive information. If the client needs a stable error structure, define a clear error contract or use response DTOs for expected business outcomes.

### 4.1. Error classification

A request-response API should distinguish between error categories:

| Category | Example | Typical appropriate client behavior |
|---|---|---|
| Validation | Missing order ID, invalid format | Display input error; do not retry |
| Authentication | Invalid or expired token | Prompt re-login or refresh credentials |
| Authorization | User lacks permission to view the order | Display access denied; do not auto-retry |
| Domain conflict | Order already cancelled or state forbids operation | Display conflict or require another business step |
| Not found | Record does not exist | Empty, response DTO, or error per contract |
| Transient infrastructure | Database temporarily unavailable | May perform bounded retry if operation is safe |
| Timeout | No response within time limit | May retry if request is idempotent and deadline remains |

Expected business failures are often easier to handle when represented as response DTOs. Error signals should be reserved for cases where the request cannot complete under the contract or needs to enter the caller's error-handling path.

### 4.2. Transforming and recovering from errors in Reactor

**onErrorMap** transforms one error into another while preserving the failure state:

~~~java
public Mono<OrderView> find(String orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView)
            .onErrorMap(
                    DataAccessException.class,
                    ex -> new OrderServiceException(
                            "Unable to read order", ex
                    )
            );
}
~~~

**onErrorResume** replaces an errored publisher with another publisher:

~~~java
public Mono<PriceQuote> quote(String productId) {
    return quoteClient.fetch(productId)
            .onErrorResume(
                    QuoteProviderUnavailableException.class,
                    ex -> cachedQuote(productId)
            );
}
~~~

Fallbacks should only be applied to identified error categories and when substitute data is acceptable. Do not use fallbacks to mask authentication errors, authorization errors, or data errors that could produce incorrect results.

**onErrorReturn** replaces an error with a fixed value. It fits cases where a fallback truly makes sense, but can easily lose root-cause information if applied too broadly:

~~~java
Mono<Integer> stock = inventoryClient.available("SKU-100")
        .onErrorReturn(0);
~~~

The example above is only valid if the business accepts treating a system error as zero quantity. In many inventory systems, that can cause confusion between "out of stock" and "unable to check inventory".

**onErrorComplete** turns an error into an empty completion. Use it only when the contract allows ignoring the error and the caller does not need to know the operation failed:

~~~java
Mono<Void> optionalAudit = auditClient.write(event)
        .onErrorComplete(AuditUnavailableException.class);
~~~

If writing audit logs is a mandatory requirement, never swallow the error this way.

### 4.3. Avoid overly broad error handling

The following code can hide every kind of error:

~~~java
// Should not be used as a default policy.
return orderService.findById(orderId)
        .onErrorResume(ex -> Mono.empty());
~~~

After converting all errors to empty, the client cannot distinguish "no order exists" from "database is failing", "request was rejected", or "programming bug". Filter by the exact error type:

~~~java
return orderService.findById(orderId)
        .onErrorResume(
                OptionalAuditException.class,
                ex -> Mono.empty()
        );
~~~

Even when filtering by the exact exception type, verify that empty completion is a valid outcome under the operation's contract.

## 5. Handling results on the client side

The client should combine data handling, empty completion, and error handling into the same pipeline so no terminal branch is missed:

~~~java
Mono<OrderView> lookup = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class);

Mono<OrderScreenState> screenState = lookup
        .<OrderScreenState>map(OrderScreenState.Loaded::new)
        .defaultIfEmpty(new OrderScreenState.Missing("ORD-1042"))
        .onErrorResume(
                TimeoutException.class,
                ex -> Mono.just(
                        new OrderScreenState.TemporarilyUnavailable()
                )
        );
~~~

**map** handles responses with data. **defaultIfEmpty** handles empty completion. **onErrorResume** handles the selected timeout. Other errors continue propagating, allowing the caller or a higher layer to decide how to handle them.

This example assumes the application has a UI state type:

~~~java
public sealed interface OrderScreenState {
    record Loaded(OrderView order) implements OrderScreenState {}
    record Missing(String orderId) implements OrderScreenState {}
    record TemporarilyUnavailable() implements OrderScreenState {}
}
~~~

### 5.1. Timeout and cancellation

The client can set a timeout for the request:

~~~java
Mono<OrderView> response = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .timeout(Duration.ofSeconds(2));
~~~

If time expires without a result, **timeout** emits a **TimeoutException** and cancels the source subscription. RSocket can propagate the cancellation to the responder if the interaction is still active. However, cancellation does not guarantee that a side effect already started on the server is rolled back. For write commands, the service still needs transactions, idempotency, and consistent state-handling rules.

### 5.2. Conditional retry

Do not retry every error. Validation, authentication, and authorization failures usually cannot be fixed by resending the same request. For transient errors, bounded retries can be used:

~~~java
Mono<OrderView> response = requester.route("orders.find")
        .data(new OrderQuery("ORD-1042"))
        .retrieveMono(OrderView.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                        .filter(this::isTransientFailure)
        );
~~~

**isTransientFailure** must classify errors according to the application's contract. Backoff reduces pressure on a struggling service. If the request has side effects, only retry when the operation is idempotent or has an idempotency key properly enforced by the server.

## 6. Designing a clear response contract

A good response contract helps the client understand the exact outcome without guessing from whether the `Mono` emitted a value or not.

### 6.1. Response envelope for multiple business outcomes

When needing to return multiple business statuses, an envelope can be used:

~~~java
public record ApiResult<T>(
        String status,
        T data,
        String code,
        String message) {

    public static <T> ApiResult<T> success(T data) {
        return new ApiResult<>("SUCCESS", data, null, null);
    }

    public static <T> ApiResult<T> failure(
            String code, String message) {
        return new ApiResult<>("FAILURE", null, code, message);
    }
}
~~~

Example handler returning the result:

~~~java
public Mono<ApiResult<OrderView>> find(String orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView)
            .map(ApiResult::success)
            .defaultIfEmpty(ApiResult.failure(
                    "ORDER_NOT_FOUND",
                    "Order not found"
            ));
}
~~~

The envelope is a response with data in both cases. Use this approach when the caller needs a uniform schema and multiple business result codes. Do not return **status=FAILURE** inside the payload for every system error; infrastructure errors and protocol errors still need to be expressed via error signals so the system can observe and handle them properly.

### 6.2. Keeping the error contract stable

If using error signals for cases like validation or authorization, standardize:

- Stable error codes that do not depend on internal exception text.
- Client-facing messages without stack traces or sensitive data.
- Rules for mapping internal errors to protocol errors.
- Logging policies and trace IDs for the operations team to find root causes.
- Retry rules for each error category.

RSocket has protocol-level error codes, but exception mapping details depend on the runtime and framework. Clients should rely on the error contract published by the application rather than depending on server-specific exception class names.

## 7. Testing the three states with StepVerifier

Reactor Test's **StepVerifier** lets you assert signal ordering without calling **block()**:

~~~java
@Test
void emitsOrderWhenFound() {
    OrderView order = new OrderView(
            "ORD-1042", "PAID", new BigDecimal("125.00")
    );

    StepVerifier.create(orderService.findById("ORD-1042"))
            .expectNext(order)
            .verifyComplete();
}
~~~

Testing empty completion:

~~~java
@Test
void completesEmptyWhenOrderDoesNotExist() {
    StepVerifier.create(orderService.findById("MISSING"))
            .verifyComplete();
}
~~~

**verifyComplete()** asserts that the publisher completes normally and emits no values beyond the declared signals. If the service is expected to turn not-found into an error, explicitly test the error type:

~~~java
@Test
void reportsNotFoundWhenRequiredOrderIsMissing() {
    StepVerifier.create(orderService.findRequired("MISSING"))
            .expectError(OrderNotFoundException.class)
            .verify();
}
~~~

Testing fallback:

~~~java
@Test
void usesCachedQuoteWhenProviderIsUnavailable() {
    StepVerifier.create(quoteService.quote("SKU-100"))
            .expectNextMatches(quote -> quote.source().equals("CACHE"))
            .verifyComplete();
}
~~~

Beyond service tests, RSocket integration tests should verify the full path through requester and responder: responses are decoded into the right type, empty completions are not unexpectedly turned into errors, and server errors are observed by the client as error signals. This is especially important when changing codecs, RSocket versions, or Spring configurations.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using **Mono.just(null)** | Throws an error because Reactive Streams rejects `null` | Use **Mono.empty()** or a valid DTO |
| Treating empty completion as an error | Client creates unnecessary exceptions | Determine whether empty is a normal business outcome |
| Treating every error as empty | Hides infrastructure and security failures | Recover only from explicitly identified error categories |
| Using errors for every not-found case | Caller must handle exceptions for an expected outcome | Consider empty or a response DTO |
| Using empty when multiple business states are needed | Loses reason or descriptive info | Return a typed **Found**/**NotFound** response |
| Retrying write commands without idempotency | Can create duplicate side effects | Use an idempotency key and limit retries |
| Logging only in **doOnNext** | Misses empty and error cases | Monitor completion and errors with appropriate hooks |
| Assuming timeout means server rollback | Side effects may still complete on the server | Design cancellation, transactions, and idempotency |

## 9. Process for choosing response representation

When designing a request-response route, determine in order:

1. **Is there a domain value to return?** If yes, return a **Mono<T>** emitting one value.
2. **Is having no value a normal outcome?** If yes and the caller needs no extra info, use **Mono.empty()**.
3. **Does the caller need to distinguish multiple business outcomes?** Return a response DTO or sealed result type.
4. **Cannot complete the request due to an error?** Emit an error signal with a clear error contract.
5. **Does the client need fallback or retry?** Apply only to identified error categories and conditions.
6. **Does the request have side effects?** Define idempotency and cancellation before enabling retries.

This process ensures server and client share the same understanding of success, no result, and failure.

## 10. Summary

In Spring RSocket, request-response is typically represented by **Mono<T>** with three states: emitting one value and completing, completing empty, or terminating with an error. A value fits when there is a result to return; empty fits when there is no value and that is an acceptable outcome; error is for requests that cannot complete under the contract. If the caller needs to distinguish multiple business states, an explicitly typed response DTO is often easier to use than turning every case into an exception. The client must handle all three branches, set reasonable timeouts, retry conditionally, and verify signals using `StepVerifier`.
