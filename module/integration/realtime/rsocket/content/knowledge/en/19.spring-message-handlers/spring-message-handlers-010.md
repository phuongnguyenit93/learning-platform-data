# Handling Exceptions with @MessageExceptionHandler

In Spring RSocket applications, methods annotated with @MessageMapping accept requests by route and return asynchronous results. During business processing, a method can encounter errors such as an invalid request, a missing resource, insufficient permissions, or a temporarily unavailable dependency. If each handler individually converts every error, exception-handling logic easily becomes duplicated and responses across routes become inconsistent.

Spring provides **@MessageExceptionHandler** to handle exceptions thrown from message handlers. Error-handling methods can be placed directly in the controller that owns the route, or **@ControllerAdvice** can be used to apply shared rules across multiple controllers. This lesson explains how to choose the scope, map exceptions to responses, preserve RSocket interaction semantics, and test both handled errors and errors that continue propagating to the client.

After this lesson, you will be able to:

- Explain the role of @MessageExceptionHandler in a Spring RSocket responder.
- Handle errors locally in a @Controller or centrally via @ControllerAdvice.
- Map specific exception types to stably structured error DTOs.
- Distinguish an error DTO returned as a response payload from an interaction-terminating error.
- Handle errors raised inside Mono/Flux without detaching the reactive pipeline.
- Design safe error information with correlation IDs that does not leak internal details.
- Test exception handlers with StepVerifier and RSocket integration tests.

## 1. Where Does @MessageExceptionHandler Fit in the Processing Flow?

Spring Messaging uses @MessageMapping to map an RSocket route to a method in a controller. RSocketMessageHandler discovers controllers, resolves routes, converts payloads into method parameters, and converts return values into response payloads.

If the method or its reactive pipeline throws an exception, Spring can look up a matching @MessageExceptionHandler method to handle the error.

~~~mermaid
flowchart TD
    A[Client sends RSocket request] --> B[RSocketMessageHandler]
    B --> C[Resolve route and payload]
    C --> D[@MessageMapping method]
    D --> E{Handler completes?}
    E -->|Yes| F[Encode response payload]
    E -->|No: exception/onError| G[Resolve @MessageExceptionHandler]
    G --> H{Matching handler found?}
    H -->|Yes| I[Invoke exception handler]
    I --> J[Encode handled result]
    H -->|No| K[Propagate interaction error]
~~~

Example:

~~~java
@Controller
public class ProductController {

    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @MessageMapping("products.get")
    public Mono<ProductView> getProduct(ProductRequest request) {
        return productService.findById(request.productId())
            .switchIfEmpty(Mono.error(
                new ProductNotFoundException(request.productId())
            ));
    }

    @MessageExceptionHandler
    public ProductError handleNotFound(
            ProductNotFoundException exception) {

        return new ProductError(
            "PRODUCT_NOT_FOUND",
            "Product not found"
        );
    }
}
~~~

When ProductService returns an empty Mono, switchIfEmpty turns that state into ProductNotFoundException. Spring locates the matching handler in the controller and invokes handleNotFound. The resulting ProductError is serialized into a response payload per codec configuration.

@MessageExceptionHandler is Spring Messaging's error-handling mechanism. It is not Spring MVC's @ExceptionHandler, nor is it an HTTP status handler.

## 2. Declaring Exception Types to Handle

There are two common ways to tell Spring which exception types a method handles.

### Inferring from the Exception Parameter

If a method takes an exception parameter, Spring can infer the type to handle:

~~~java
@MessageExceptionHandler
public ProductError handle(ProductNotFoundException exception) {
    return new ProductError(
        "PRODUCT_NOT_FOUND",
        "Product not found"
    );
}
~~~

This approach is concise when the method handles a single exception type.

### Declaring Explicitly in the Annotation

Exception types can be declared directly in the annotation:

~~~java
@MessageExceptionHandler(AccessDeniedException.class)
public ApiError handleAccessDenied(AccessDeniedException exception) {
    return new ApiError(
        "FORBIDDEN",
        "You do not have permission to perform this action"
    );
}
~~~

Explicit declaration is useful when you want a different method signature or want to make the error-handling contract explicit right on the annotation. The annotation can also accept multiple exception types:

~~~java
@MessageExceptionHandler({
    InvalidOrderException.class,
    InvalidQuantityException.class
})
public ApiError handleInvalidOrder(RuntimeException exception) {
    return new ApiError(
        "INVALID_ORDER",
        "Order information is invalid"
    );
}
~~~

Only group multiple exceptions into one handler if they share the same response behavior. If each error needs a different error code, log level, or action, create separate handlers.

When handlers exist for both parent and child exception classes, declare error types explicitly and avoid unnecessary overlapping mappings. Test to confirm the specific exception type is handled by the intended method.

## 3. Controller-Local Scope

By default, an @MessageExceptionHandler method applies within the controller where it is declared and its class hierarchy. This is a good choice when errors carry domain meaning specific to one group of routes.

Example order controller:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.reserve")
    public Mono<ReservationResult> reserve(ReserveRequest request) {
        return orderService.reserve(request);
    }

    @MessageExceptionHandler(InsufficientStockException.class)
    public ReservationResult handleInsufficientStock(
            InsufficientStockException exception) {

        return ReservationResult.rejected(
            exception.productId(),
            "Insufficient stock available"
        );
    }

    @MessageExceptionHandler(OrderNotFoundException.class)
    public OrderError handleOrderNotFound(
            OrderNotFoundException exception) {

        return new OrderError(
            "ORDER_NOT_FOUND",
            "Order not found"
        );
    }
}
~~~

Routes inside OrderController can share the handling rules for these two exceptions. Other controllers do not automatically inherit those local handlers.

Place handlers locally when:

- The exception only has meaning within one business domain.
- Two routes in the same controller require the same response DTO.
- The controller needs to add local context when converting the error.
- The response format is not suitable for system-wide reuse.

Do not place every technical error in the application inside one controller just because that controller happens to already have an exception handler method.

## 4. Shared Error Handling with @ControllerAdvice

When multiple controllers need the same response rules, exception-handling methods can be extracted into a class annotated with @ControllerAdvice.

~~~java
@ControllerAdvice
public class RSocketExceptionAdvice {

    @MessageExceptionHandler(AccessDeniedException.class)
    public ApiError handleAccessDenied(
            AccessDeniedException exception) {

        return new ApiError(
            "FORBIDDEN",
            "You do not have permission to perform this action"
        );
    }

    @MessageExceptionHandler(InvalidRequestException.class)
    public ApiError handleInvalidRequest(
            InvalidRequestException exception) {

        return new ApiError(
            "INVALID_REQUEST",
            "Request data is invalid"
        );
    }
}
~~~

Controllers can remain focused on business logic:

~~~java
@Controller
public class InventoryController {

    private final InventoryService inventoryService;

    public InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.reserve")
    public Mono<ReservationResult> reserve(ReserveRequest request) {
        return inventoryService.reserve(request);
    }
}
~~~

Spring Boot auto-configures Spring Messaging infrastructure for RSocket and discovers controllers. A Spring-managed @ControllerAdvice class can supply shared @MessageExceptionHandler methods. If manually configuring RSocketMessageHandler, ensure the handler is initialized in the ApplicationContext and can discover the corresponding controllers/advice.

You can use @ControllerAdvice scoping attributes such as basePackages, assignableTypes, or annotations when an application needs to restrict which controllers are targeted. This is helpful when a single application hosts multiple groups of RSocket APIs with different error conventions.

### When to Use Local vs. Global?

| Criterion | Handler in controller | @ControllerAdvice |
|---|---|---|
| Scope | Controller and class hierarchy | Multiple controllers per advice scope |
| Domain-specific errors | Suitable | Can be too broad |
| Common errors like invalid request | Can cause duplication | Suitable |
| Controller-specific context | Easy to access | Must be passed via exception or context |
| Code organization | Close to routes and business logic | Centralized error policy |

An application can use both. Reserve local handlers for domain-specific errors, while advice handles common errors that share a response contract.

## 5. Designing an Error DTO for Clients

Do not send raw exceptions or stack traces to clients. Define a stable DTO containing only the information callers need to decide the next step.

~~~java
public record ApiError(
    String code,
    String message,
    String correlationId
) {}
~~~

Example of converting a domain error into a DTO:

~~~java
@ControllerAdvice
public class DomainExceptionAdvice {

    @MessageExceptionHandler(ProductNotFoundException.class)
    public ApiError handleProductNotFound(
            ProductNotFoundException exception) {

        return new ApiError(
            "PRODUCT_NOT_FOUND",
            "Product not found",
            exception.correlationId()
        );
    }
}
~~~

Fields should be standardized:

| Field | Meaning | Example |
|---|---|---|
| code | Stable error code for client handling | PRODUCT_NOT_FOUND |
| message | User-safe description | Product not found |
| correlationId | Identifier for log lookup | req-7f21 |

Clients should rely on code rather than parsing message. Message text can be localized or reworded without breaking client logic.

Do not include the following in public error DTOs:

- Stack traces.
- SQL or internal query statements.
- Hostnames, ports, or internal file paths.
- Access tokens, passwords, or credentials.
- Unnecessary personal information.
- Configuration details or infrastructure versions that could aid system probing.

Log full exception details in server logs with a correlation ID for tracing. Clients receive only the error code and necessary information.

## 6. Exception Handlers Can Return Reactive Types

@MessageExceptionHandler supports flexible parameter and return types similar to @MessageMapping. You can return a direct object, Mono, or Flux depending on the result and interaction.

Example returning Mono:

~~~java
@MessageExceptionHandler(ProductNotFoundException.class)
public Mono<ApiError> handleNotFound(
        ProductNotFoundException exception) {

    return Mono.just(new ApiError(
        "PRODUCT_NOT_FOUND",
        "Product not found",
        exception.correlationId()
    ));
}
~~~

Example of handling an error in a request-stream:

~~~java
@MessageExceptionHandler(PriceFeedUnavailableException.class)
public Flux<PriceUpdate> handleFeedUnavailable(
        PriceFeedUnavailableException exception) {

    return Flux.just(
        PriceUpdate.unavailable(
            exception.symbol(),
            "Price feed is currently unavailable"
        )
    );
}
~~~

The fallback stream example emits a status item and then completes. Ensure the returned data type matches the response contract the client is using.

| Return type | Meaning |
|---|---|
| Concrete DTO | One synchronous result value |
| Mono<DTO> | Single asynchronous result |
| Flux<DTO> | Sequence of results |
| void or Mono<Void> | No response value |

The return type of an exception handler does not alter the interaction type initiated by the requester. For example, request-response remains request-response; request-stream remains request-stream. The handler must return a result compatible with how the client reads responses.

With fire-and-forget, the requester has no response payload to receive. If the handler deals with an error using Mono<Void> or completes normally, the client cannot interpret that as business confirmation of success. If the client needs to know whether an operation succeeded or failed, design a request-response or an interaction that produces a reply.

## 7. Distinguishing an Error DTO from an Interaction-Terminating Error

This is the most critical distinction in the API contract.

When @MessageExceptionHandler returns a DTO, Spring serializes that DTO into a response payload. At the RSocket layer, the interaction received a valid response. The client receives a value and can inspect the code inside the DTO.

When an exception is unhandled, the error continues propagating across the interaction. RSocket terminates the interaction with an error signal; the client receives a reactive error via onError.

| Scenario | What the client receives | How to handle |
|---|---|---|
| Handler returns normal result | Response payload | Read data |
| Exception is converted into an error DTO | Response payload containing error code | Check code |
| Exception has no matching handler | Interaction error | Handle onError |
| Connection closed or timed out | Connection/timeout error | Client-side recovery policy |
| Fire-and-forget fails | No response payload | Cannot receive error DTO over that interaction |

Error DTO example:

~~~java
@MessageExceptionHandler(InsufficientBalanceException.class)
public PaymentResult handleInsufficientBalance(
        InsufficientBalanceException exception) {

    return PaymentResult.declined(
        "INSUFFICIENT_BALANCE",
        "Insufficient balance"
    );
}
~~~

Example letting the exception propagate:

~~~java
@MessageMapping("payments.charge")
public Mono<PaymentReceipt> charge(ChargeRequest request) {
    return paymentService.charge(request);
}
~~~

If there is no matching exception handler, errors emitted from paymentService.charge propagate back to the client as an interaction error.

Do not convert every exception into a default DTO. Expected business errors such as NOT_FOUND or INSUFFICIENT_BALANCE may be normal application outcomes. Infrastructure errors such as database unavailable or programming bugs must be distinguished and can continue propagating as errors so clients apply appropriate retry/fallback logic.

## 8. Handling Errors in Mono and Flux Pipelines

In reactive applications, exceptions can occur immediately upon method call or later as an onError signal. Return the publisher to Spring so the framework observes the full error lifecycle.

Example converting empty into an exception:

~~~java
@MessageMapping("orders.get")
public Mono<OrderView> getOrder(OrderRequest request) {
    return orderService.findById(request.orderId())
        .switchIfEmpty(Mono.error(
            new OrderNotFoundException(request.orderId())
        ));
}
~~~

Exception handler:

~~~java
@MessageExceptionHandler(OrderNotFoundException.class)
public OrderError handleOrderNotFound(
        OrderNotFoundException exception) {

    return new OrderError(
        "ORDER_NOT_FOUND",
        "Order not found"
    );
}
~~~

Do not call subscribe() inside @MessageMapping if the goal is returning a result to the requester:

~~~java
// Avoid: detaches work from the request lifecycle.
@MessageMapping("orders.get")
public Mono<Void> getOrder(OrderRequest request) {
    orderService.findById(request.orderId())
        .subscribe();

    return Mono.empty();
}
~~~

When subscribing manually, exceptions emitted inside the inner subscription are no longer part of the publisher managed by Spring. @MessageExceptionHandler may never see those errors. Compose the pipeline instead:

~~~java
@MessageMapping("orders.get")
public Mono<OrderView> getOrder(OrderRequest request) {
    return orderService.findById(request.orderId());
}
~~~

If you need a technical fallback directly inside the pipeline, use onErrorResume. If you want to translate exceptions into a consistent response at the message-handler layer, use @MessageExceptionHandler. Both mechanisms can work together, but they serve two distinct responsibilities.

### Use onErrorResume for Fallback, Use Exception Handlers for Error Contracts

~~~java
@MessageMapping("catalog.product.get")
public Mono<ProductView> getProduct(ProductRequest request) {
    return primaryCatalog.findById(request.productId())
        .onErrorResume(
            CatalogUnavailableException.class,
            error -> cachedCatalog.findById(request.productId())
        )
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(request.productId())
        ));
}
~~~

In this example, the service tries a fallback source when the primary catalog is temporarily unavailable. If the product is still not found, the exception handler can convert ProductNotFoundException into an error DTO.

Do not use @MessageExceptionHandler as a substitute for retries or fallbacks at the service layer. Exception handlers are suited for deciding how errors are represented to peers.

## 9. Errors in Request-stream and Request-channel

A request-stream can emit multiple responses before the source encounters an error. When a terminal error occurs, previously emitted responses are not retracted; the interaction ends and no further response items are emitted.

If an exception handler replaces the error with a fallback Flux, decide explicitly whether the client may receive a final status event:

~~~java
@MessageMapping("prices.watch")
public Flux<PriceUpdate> watch(WatchPriceRequest request) {
    return priceService.watch(request.symbol());
}

@MessageExceptionHandler(PriceFeedUnavailableException.class)
public Flux<PriceUpdate> handleFeedError(
        PriceFeedUnavailableException exception) {

    return Flux.just(
        PriceUpdate.unavailable(
            exception.symbol(),
            "Unable to continue receiving data"
        )
    );
}
~~~

If the source already emitted several updates before failing, the client will have received those updates before receiving the fallback item or terminal error. The application must specify whether a terminal status is an event in the stream or whether the stream ends with an error.

With request-channel, errors can occur while processing an input element or while generating responses. Verify cleanup when the input stream errors or is cancelled; do not retain file handles, subscriptions, or buffers once the interaction has ended.

Do not assume an exception handler can recover from every transport error. It handles exceptions during Spring message processing; connection errors, SETUP failures, session closures, or client-side timeouts must be handled at the connection/client layer.

## 10. Classifying Errors by Business Domain

An application should define exceptions with business meaning rather than letting clients depend on internal class names or messages.

Example:

~~~java
public class ProductNotFoundException extends RuntimeException {
    private final String productId;

    public ProductNotFoundException(String productId) {
        super("Product not found: " + productId);
        this.productId = productId;
    }

    public String productId() {
        return productId;
    }
}
~~~

~~~java
public class InventoryConflictException extends RuntimeException {
    public InventoryConflictException(String message) {
        super(message);
    }
}
~~~

Then map domain exceptions to stable error codes:

~~~java
@ControllerAdvice
public class InventoryExceptionAdvice {

    @MessageExceptionHandler(ProductNotFoundException.class)
    public ApiError handleNotFound(ProductNotFoundException exception) {
        return new ApiError(
            "PRODUCT_NOT_FOUND",
            "Product not found",
            null
        );
    }

    @MessageExceptionHandler(InventoryConflictException.class)
    public ApiError handleConflict(InventoryConflictException exception) {
        return new ApiError(
            "INVENTORY_CONFLICT",
            "Inventory state changed, please try again",
            null
        );
    }
}
~~~

Error codes should remain stable across client/server versions. Correlation IDs from metadata or tracing context can be included. Do not use exception class names as a public protocol because class names can change during refactoring.

## 11. Errors That Should Not Be Swallowed into Generic Messages

Do not use an overly broad handler catching all Throwables and returning "An error occurred" without classification. Doing so can hide programming bugs and suppress signals needed for monitoring.

Guidelines:

- Validation error: return a clear input error code.
- Not found: return a not-found code if that is an expected business outcome.
- Access denied: return a safe message without revealing whether the resource exists if security policy requires it.
- Dependency unavailable: log and return a temporary service error or let the error propagate per contract.
- Unexpected runtime exception: log full details on the server, return a generic message or let the interaction terminate with an error.
- Cancellation: stop cancellable work and clean up; do not treat cancellation as a business error.

Do not catch JVM Errors such as OutOfMemoryError to continue normal execution. Severe errors like these must be handled at the operational and process-lifecycle level.

## 12. Handling Errors on the RSocketRequester Side

If the server returns an error DTO, the client receives it as a response object:

~~~java
Mono<PaymentResult> result =
    requester.route("payments.charge")
        .data(new ChargeRequest("order-42"))
        .retrieveMono(PaymentResult.class)
        .map(response -> {
            if (response.status().equals("DECLINED")) {
                log.info("Payment declined: {}", response.code());
            }
            return response;
        });
~~~

If the server does not handle the exception, the client receives a reactive error:

~~~java
Mono<PaymentReceipt> result =
    requester.route("payments.charge")
        .data(new ChargeRequest("order-42"))
        .retrieveMono(PaymentReceipt.class)
        .onErrorResume(error -> {
            log.warn("Payment interaction failed", error);
            return Mono.error(
                new RemotePaymentException("Payment service failed", error)
            );
        });
~~~

You can use onErrorMap to translate RSocket-layer errors into client exceptions, or onErrorResume to select a fallback source. Only retry if the error is likely transient and the operation is safe to repeat. For write commands, use an idempotency key to prevent executing the transaction multiple times when the client misses a response.

A client cannot use retrieveMono(PaymentReceipt.class) to receive a differently typed PaymentResult if the server can return multiple DTO types. Design a shared response envelope or a response type with an explicit discriminator when the server returns both success and error as payloads.

## 13. Testing @MessageExceptionHandler

Test three layers of behavior:

1. Exceptions are mapped to the expected response DTO.
2. Exceptions without a matching handler continue propagating to the client.
3. Errors raised asynchronously in Mono/Flux are also handled according to contract.

### Testing Handler Methods

You can directly test the logic converting an exception into a DTO:

~~~java
@Test
void mapsProductNotFoundToApiError() {
    ProductExceptionAdvice advice = new ProductExceptionAdvice();

    ApiError error = advice.handleNotFound(
        new ProductNotFoundException("p-42")
    );

    assertThat(error.code()).isEqualTo("PRODUCT_NOT_FOUND");
}
~~~

This unit test verifies data mapping, but does not prove Spring has registered and invoked the exception-handling method properly.

### Integration Testing with RSocketRequester

In a Spring Boot test running an RSocket server, send an actual request and verify the response payload:

~~~java
@Test
void returnsErrorPayloadForMissingProduct() {
    Mono<ApiError> response = requester
        .route("products.get")
        .data(new ProductRequest("missing-product"))
        .retrieveMono(ApiError.class);

    StepVerifier.create(response)
        .expectNextMatches(error ->
            error.code().equals("PRODUCT_NOT_FOUND")
                && error.message().equals("Product not found")
        )
        .verifyComplete();
}
~~~

### Testing Unhandled Exceptions

~~~java
@Test
void propagatesUnhandledException() {
    Mono<ProductView> response = requester
        .route("products.internal-failure")
        .data(new ProductRequest("p-42"))
        .retrieveMono(ProductView.class);

    StepVerifier.create(response)
        .expectError()
        .verify();
}
~~~

Do not couple tests to internal exception messages unless those messages are part of the public contract. If the application defines specific RSocket error codes, assert the error code using the API of the version in use.

### Testing Streams

~~~java
@Test
void streamReturnsTerminalStatusWhenFeedFails() {
    Flux<PriceUpdate> updates = requester
        .route("prices.watch")
        .data(new WatchPriceRequest("ACME"))
        .retrieveFlux(PriceUpdate.class);

    StepVerifier.create(updates)
        .expectNextMatches(update ->
            update.status().equals("UNAVAILABLE")
        )
        .verifyComplete();
}
~~~

Add tests for cases where a stream emits data before failing, when the exception handler itself throws an error, and when the client cancels the stream. Verify cleanup and logs/metrics as well, not just response values.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Using Spring MVC's @ExceptionHandler for RSocket messages | Use @MessageExceptionHandler in Spring Messaging |
| Placing a handler in one controller and expecting all controllers to use it | Local handlers apply only to that controller/class hierarchy; use @ControllerAdvice for shared scope |
| Returning an error DTO means the interaction is still an error | A DTO is a normal response payload at the protocol layer |
| Every exception should be converted into a DTO | Unhandled errors may need to propagate as interaction errors |
| Calling subscribe() inside @MessageMapping and expecting exception handler to catch errors | Errors in a detached subscription are no longer in the Spring-managed pipeline |
| Using exception handlers to retry services | Retries/fallbacks belong in the reactive service pipeline |
| Using exception handlers to handle disconnects or SETUP failures | Connection errors must be handled at the connection/client layer |
| Fire-and-forget can send an error DTO back to the client | Fire-and-forget has no response payload |
| Sending stack traces to clients for easier debugging | Log details on the server and return safe error codes |

## 15. Exception Policy Design Process

When adding a new RSocket route, determine:

1. Which business exceptions can occur?
2. Which cases are normal outcomes that should be represented as DTOs?
3. Which cases must terminate the interaction with an error?
4. Are the errors scoped to one controller or shared across controllers?
5. Does the error DTO have a stable code and a safe message?
6. Is there a correlation ID linking client and server logs?
7. Are errors in Mono/Flux kept within the Spring-managed pipeline?
8. How does the client handle error payloads vs. onError?
9. Have tests verified handled errors, unhandled errors, and cancellation?

@MessageExceptionHandler centralizes how exceptions from RSocket message handlers are converted into responses. By choosing the right scope, preserving interaction semantics, and publishing stable error codes, clients can handle errors consistently without depending on server internals.

## Key Takeaways

- @MessageExceptionHandler handles exceptions thrown from @MessageMapping methods.
- Exception types can be declared in the annotation or inferred from the exception parameter.
- Handlers inside a controller have local scope; @ControllerAdvice enables shared rules.
- A DTO returned from an exception handler is a response payload, not an error frame.
- Unhandled exceptions continue terminating the interaction with an error.
- Keep Mono/Flux errors inside the reactive pipeline; avoid hidden subscribe calls in handlers.
- Fire-and-forget has no response payload to deliver an error DTO.
- Do not leak stack traces or infrastructure details; use error codes and correlation IDs.
- Test local handlers, global advice, unhandled errors, and errors in streams.

## References

- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — Annotated Controllers and @MessageExceptionHandler](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/handle-annotations.html)
- [Spring Boot — RSocket support](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Framework — RSocketMessageHandler API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/annotation/support/RSocketMessageHandler.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/)
