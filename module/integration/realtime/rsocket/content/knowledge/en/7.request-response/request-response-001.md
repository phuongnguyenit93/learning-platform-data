# The Request-Response Model: One Request and At Most One Response

Request-response is the fundamental interaction model of RSocket: the requester sends one payload to request processing, and the responder returns at most one result payload. This model fits operations with a defined input and a single result, such as retrieving order information, checking inventory, verifying access permissions, or calculating transaction fees.

In Java, Reactor represents a request-response call with `Mono`. Spring RSocket provides `RSocketRequester` on the client side and `@MessageMapping` on the server side to map routes to handlers. Properly understanding the lifecycle of requests, responses, errors, and timeouts helps design clear realtime APIs while avoiding retries that cause duplicate side effects.

After this lesson, you can:

- Describe the request-response flow and the main frames of an interaction.
- Distinguish request-response from fire-and-forget, request-stream, and request-channel.
- Send requests and receive responses using `RSocketRequester`.
- Write a Spring handler returning `Mono` and clearly define the empty-data case.
- Handle errors, timeouts, request cancellation, and safe retries.
- Test behavior using `StepVerifier` and client/server integration tests.

## 1. What problem does request-response solve?

A business operation often takes the form: send a request, wait for the system to process it, and receive one result. For example:

- Looking up an order by ID.
- Retrieving a user profile.
- Checking whether a product is in stock.
- Asking a pricing service to calculate the total amount.
- Sending a confirmation command and receiving the processing status.

With HTTP, applications typically use one request and one response per HTTP cycle. RSocket also has a one-request, one-response model, but the interaction is managed by a stream ID over a bidirectional connection that can remain open long-term. RSocket also provides stream and channel models when a single response is not enough.

Request-response is suitable when the caller needs one result for a specific operation. It is not suitable if the server needs to continuously push multiple updates afterward; in that case, consider request-stream.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_RESPONSE (request payload)
    Note over S: Process request
    alt Success
        S-->>C: PAYLOAD (response, NEXT + COMPLETE)
    else Failure
        S-->>C: ERROR
    else Request cancelled before completion
        C--xS: CANCEL
    end
~~~

Each interaction has its own stream ID. Multiple request-response calls can be pending concurrently on the same connection, with each interaction paired by its stream ID. Therefore, the application does not need to open a new TCP connection for each call.

## 2. Cardinality: one request, at most one response

In Reactor, the typical return type for request-response is **Mono<T>**:

- `Mono` can emit one value and then complete.
- `Mono` can complete empty, meaning it emits no value.
- `Mono` can terminate with an error.
- `Mono` does not emit multiple values.

At the business contract level, request-response is usually designed to return one response payload. If the business logic has a "not found" possibility, explicitly decide how to represent that case. You can return a response DTO containing a `NOT_FOUND` status, or emit a domain error if that is a failure condition according to the contract.

Example of a DTO with explicit status:

~~~java
public record GetOrderRequest(String orderId) {}

public record OrderResponse(
    String orderId,
    String status,
    String message
) {
    public static OrderResponse found(Order order) {
        return new OrderResponse(
            order.id(),
            "FOUND",
            order.status()
        );
    }

    public static OrderResponse notFound(String orderId) {
        return new OrderResponse(
            orderId,
            "NOT_FOUND",
            "Order not found"
        );
    }
}
~~~

If the service returns an empty `Mono`, that state can be converted into a concrete response:

~~~java
Mono<OrderResponse> getOrder(String orderId) {
    return orderRepository.findById(orderId)
        .map(OrderResponse::found)
        .defaultIfEmpty(OrderResponse.notFound(orderId));
}
~~~

This approach ensures the caller always receives an `OrderResponse` object in both found and not-found cases. If the contract requires not-found to be an error, you can use `switchIfEmpty(Mono.error(...))` instead of `defaultIfEmpty`.

You should not leave the client guessing the meaning of an empty `Mono`. Agree clearly on whether the server returns a status DTO, a domain error, or a valueless result according to the specific mapping behavior of the framework in use. When a response needs to be handled consistently across clients, a status DTO is often the clearest choice.

## 3. Request-response lifecycle at the protocol layer

The requester sends a `REQUEST_RESPONSE` frame containing the request payload. The frame carries a stream ID to associate the response with the open interaction. The responder processes the request and terminates the interaction in one of the following ways:

| Frame | Direction | Role |
|---|---|---|
| REQUEST_RESPONSE | Requester → Responder | Sends the request payload and opens the interaction |
| PAYLOAD with NEXT and COMPLETE | Responder → Requester | Returns one response payload and ends the interaction |
| ERROR | Responder → Requester | Terminates the interaction with an error |
| CANCEL | Requester → Responder | Cancels a pending interaction |

### Success

The responder returns a `PAYLOAD` frame with the `NEXT` and `COMPLETE` flags. `NEXT` indicates that the frame carries a payload; `COMPLETE` indicates that the interaction ends after this payload. There is no continuing response stream as in request-stream.

### Error

If the responder cannot process the request, it can terminate the interaction with an `ERROR` frame. `ERROR` carries a protocol error code and error information. The framework can map application errors to RSocket errors according to its mechanism.

A response DTO with a `status="FAILED"` field is still a successful response at the protocol layer. Conversely, an `ERROR` frame terminates the interaction with an error. These two representations have different meanings to the client and must be chosen deliberately.

### Request cancellation

If the requester no longer needs the result, it can cancel the subscription. While the interaction is still active, cancellation is propagated via a `CANCEL` frame. The responder should honor cancellation to stop stoppable work, release resources, and avoid continuing expensive processing when the result is no longer used.

Cancellation cannot undo a side effect that has already completed. If the server already wrote data before receiving `CANCEL`, that data may still have been written.

## 4. Distinguishing request-response from other interactions

| Interaction | Sending side request | Receiving side response | Typical Reactor type |
|---|---|---|---|
| Request-response | One payload | At most one payload | `Mono<T>` |
| Fire-and-forget | One payload | No response payload | `Mono<Void>` for the sending API |
| Request-stream | One payload | Zero or more payloads | `Flux<T>` |
| Request-channel | A stream of payloads | A stream of payloads | Input `Flux<T>` and output `Flux<R>` |

Selection examples:

- Fetching a single order: request-response.
- Sending an audit event without needing processing confirmation: fire-and-forget.
- Continuously monitoring product prices: request-stream.
- Continuously sending sensor data and receiving corresponding processed results: request-channel.

Do not choose request-response simply because an API currently returns one value. If the actual requirement is to receive ongoing future updates, request-stream describes the behavior more accurately.

## 5. Creating a responder with Spring Boot

Spring maps an RSocket route to a method annotated with `@MessageMapping`. The method returns a `Mono` when handling a request-response.

Controller example:

~~~java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.get")
    public Mono<OrderResponse> getOrder(GetOrderRequest request) {
        return orderService.findById(request.orderId())
            .map(OrderResponse::found)
            .defaultIfEmpty(
                OrderResponse.notFound(request.orderId())
            );
    }
}
~~~

The requester sends the route `"orders.get"`. Spring uses routing metadata to locate the corresponding method. The data content is decoded into `GetOrderRequest`, and then the `Mono<OrderResponse>` result is encoded into the response payload.

The service should keep processing asynchronous end-to-end:

~~~java
@Service
public class OrderService {

    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public Mono<Order> findById(String orderId) {
        return orderRepository.findById(orderId);
    }
}
~~~

If the repository is a reactive repository, there is no need to call `block()` to retrieve the result. Calling `block()` inside a handler can block the event-loop thread and reduce the server's concurrency capacity.

### Handling input data

Validate the request before calling the data layer. A domain error can be returned if the data is invalid:

~~~java
@MessageMapping("orders.get")
public Mono<OrderResponse> getOrder(GetOrderRequest request) {
    if (request == null
            || request.orderId() == null
            || request.orderId().isBlank()) {
        return Mono.error(
            new InvalidRequestException("orderId is required")
        );
    }

    return orderService.findById(request.orderId())
        .map(OrderResponse::found)
        .defaultIfEmpty(
            OrderResponse.notFound(request.orderId())
        );
}
~~~

In a real-world system, use consistent DTO validation and standardize input errors into application error codes that the client understands. Do not return stack traces or internal database details to the requester.

## 6. Sending request-response with RSocketRequester

`RSocketRequester` is Spring's fluent API for sending data and metadata. Example connecting over TCP:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .tcp("localhost", 7000);
~~~

After creating the requester, the client calls a route and requests a response of type `OrderResponse`:

~~~java
Mono<OrderResponse> response = requester
    .route("orders.get")
    .data(new GetOrderRequest("order-42"))
    .retrieveMono(OrderResponse.class);
~~~

The result can be handled using Reactor operators:

~~~java
response
    .doOnNext(order -> log.info(
        "Order response status: {}",
        order.status()
    ))
    .doOnError(error -> log.warn(
        "Request-response failed",
        error
    ))
    .subscribe();
~~~

In application code, it is usually better to return `Mono` from service-layer or controller methods so the caller decides where to subscribe at the appropriate boundary. Avoid nested `subscribe()` calls inside services because they detach the request lifecycle from the caller and make errors harder to manage.

Client-side service example:

~~~java
@Service
public class OrderClient {

    private final RSocketRequester requester;

    public OrderClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public Mono<OrderResponse> getOrder(String orderId) {
        return requester
            .route("orders.get")
            .data(new GetOrderRequest(orderId))
            .retrieveMono(OrderResponse.class);
    }
}
~~~

A requester can be reused for multiple calls over a connection. Do not create a new connection for every request if the application can reuse an active connection.

### Sending metadata with a request

The route is transmitted via routing metadata. Additional metadata such as a correlation ID or tenant context can also be sent:

~~~java
Mono<OrderResponse> getOrder(
        String orderId,
        String tenantId,
        String correlationId) {

    return requester
        .route("orders.get")
        .metadata(
            new TenantMetadata(tenantId),
            TENANT_METADATA_MIME_TYPE
        )
        .metadata(
            new CorrelationMetadata(correlationId),
            CORRELATION_METADATA_MIME_TYPE
        )
        .data(new GetOrderRequest(orderId))
        .retrieveMono(OrderResponse.class);
}
~~~

Custom MIME types must have matching encoders/decoders registered on both sides, and the connection must use Composite Metadata. A tenant ID sent by the client is only request context; the server must still verify that the tenant belongs to the authenticated principal.

## 7. Using the RSocket Java API directly

At the low level, the `RSocket` interface provides the `requestResponse` method, which accepts a `Payload` and returns a `Mono<Payload>`:

~~~java
Mono<Payload> responsePayload =
    rSocket.requestResponse(
        DefaultPayload.create(
            requestBytes,
            requestMetadata
        )
    );
~~~

The requester and responder work with `Payload` instead of DTOs. The application must encode data/metadata before sending and decode the response upon receipt. RSocket Java uses reference counting for payloads and buffers; you must follow the ownership rules of the API in use, release payloads at the right time, and avoid retaining a `ByteBuf` slice beyond the lifecycle of the underlying buffer.

Conceptual example of reading a response payload:

~~~java
Mono<OrderResponse> response =
    rSocket.requestResponse(requestPayload)
        .map(payload -> {
            try {
                return decodeOrderResponse(payload.getData());
            } finally {
                payload.release();
            }
        });
~~~

The illustrative snippet must be adapted to the actual codec and the ownership semantics of `requestPayload` in the RSocket Java version being used. When using Spring's `RSocketRequester`, the framework manages converting between `Payload` and DTOs, so the application typically does not need to manipulate `ByteBuf` directly.

## 8. Error handling on both sides

Request-response errors typically fall into one of the following categories:

- Invalid request.
- Unauthorized access to the resource.
- Resource does not exist.
- Downstream service unavailable.
- Data or metadata serialization/deserialization error.
- Connection closed while the interaction was pending.
- Request timed out.

Distinguish between business errors and infrastructure errors. For example:

~~~java
Mono<OrderResponse> getOrder(String orderId) {
    return orderService.findById(orderId)
        .map(OrderResponse::found)
        .switchIfEmpty(
            Mono.error(new OrderNotFoundException(orderId))
        )
        .onErrorMap(
            DataAccessException.class,
            error -> new OrderServiceUnavailableException(error)
        );
}
~~~

On the client side, technical errors can be translated into errors appropriate for the calling layer:

~~~java
Mono<OrderResponse> response = requester
    .route("orders.get")
    .data(new GetOrderRequest("order-42"))
    .retrieveMono(OrderResponse.class)
    .onErrorMap(
        RSocketException.class,
        error -> new RemoteOrderServiceException(error)
    );
~~~

Do not collapse all errors into a default response. If the server encounters a database error and returns a DTO that looks like "not found", the client may make an incorrect business decision. Maintain a clear distinction between `NOT_FOUND`, `FORBIDDEN`, `INVALID_REQUEST`, and `SERVICE_UNAVAILABLE` according to the published contract.

### Response errors and protocol errors

There are two common options:

1. **Response DTO**: used when it is a normal business outcome that the client needs to read, such as `NOT_FOUND` or `REJECTED`.
2. **ERROR frame**: used when the interaction fails and cannot return a response under the contract, such as a malformed request, unauthorized access, or an unprocessable service failure.

Do not include sensitive information in error messages. The server should log internal details along with a correlation ID, while the client receives only enough information to handle the error.

## 9. Timeout and request cancellation

Request-response often depends on another service, so the client needs to bound the wait time. Reactor can apply a timeout:

~~~java
Mono<OrderResponse> getOrder(String orderId) {
    return requester
        .route("orders.get")
        .data(new GetOrderRequest(orderId))
        .retrieveMono(OrderResponse.class)
        .timeout(Duration.ofSeconds(3));
}
~~~

If the response does not arrive within three seconds, the `Mono` terminates with a `TimeoutException`. The `timeout` operator cancels the upstream subscription; if the request is still active, RSocket can propagate `CANCEL` so the responder knows the requester is no longer waiting for the result.

The timeout should be chosen based on the SLA and the actual processing time of the service. A value that is too short increases cancelled requests even though the server might finish immediately afterward; a value that is too long keeps resources and pending tasks held unnecessarily.

A timeout can be mapped to an application error:

~~~java
return requester
    .route("orders.get")
    .data(new GetOrderRequest(orderId))
    .retrieveMono(OrderResponse.class)
    .timeout(Duration.ofSeconds(3))
    .onErrorMap(
        TimeoutException.class,
        error -> new OrderRequestTimeoutException(orderId, error)
    );
~~~

A timeout on the client does not prove the server has not processed the request. The server may have already written data, with only the response being delayed or lost. Therefore, a timeout should not automatically be interpreted as the transaction having failed completely.

## 10. Retry and idempotency

Retries can be useful when failures are transient, but request-response does not guarantee that a business operation is executed only once. For example, the client sends a payment creation request; the server creates the transaction, but the response does not arrive in time. A client retry could create a second transaction.

Before retrying, answer the following questions:

- Is the error likely transient or is it a business error?
- Could the server have already received and processed the request?
- Does repeating the request create additional side effects?
- Is there an idempotency key to identify the same operation?

Example of a bounded retry for a read query:

~~~java
Mono<OrderResponse> getOrder(String orderId) {
    return requester
        .route("orders.get")
        .data(new GetOrderRequest(orderId))
        .retrieveMono(OrderResponse.class)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(200))
                .filter(this::isTransientFailure)
        );
}
~~~

This example performs at most two retries after the initial attempt. Only retry errors identified as transient. Do not retry validation errors, authorization errors, or unrecoverable business errors.

For write commands, send a stable idempotency key in the request data or metadata. The server stores the result by key and returns the previous result when receiving the same operation again. The key must be scoped to the user/tenant and the appropriate operation type to prevent misuse across transactions.

## 11. Security and access control

Request-response often accesses specific data, so the responder must authenticate and authorize on the server side:

1. Authenticate credentials using the configured security mechanism.
2. Determine the principal and tenant from the authenticated identity.
3. Verify that the principal has permission to invoke the route and access the requested resource.
4. Check permissions on each individual resource, not just at the route level.
5. Return only the fields the caller is permitted to see.

Do not trust a `userId`, `tenantId`, or `role` sent by the client in data or metadata without verifying it against the authenticated principal. Metadata only transports context; it does not grant permissions by itself.

When running over untrusted networks, use TLS for TCP or WSS for WebSocket. Do not write tokens, passwords, or sensitive data into logs. For tracing, strip or mask fields that may contain personal information.

## 12. Testing request-response

`StepVerifier` allows testing response values, errors, and timeouts at the reactive publisher level.

Testing a successful response:

~~~java
@Test
void returnsOrderResponse() {
    Mono<OrderResponse> response =
        Mono.just(new OrderResponse(
            "order-42",
            "FOUND",
            "Found"
        ));

    StepVerifier.create(response)
        .expectNextMatches(result ->
            result.orderId().equals("order-42")
                && result.status().equals("FOUND")
        )
        .verifyComplete();
}
~~~

Testing not-found mapped to a DTO:

~~~java
@Test
void returnsNotFoundResponse() {
    Mono<OrderResponse> response =
        Mono.<Order>empty()
            .map(OrderResponse::found)
            .defaultIfEmpty(
                OrderResponse.notFound("order-42")
            );

    StepVerifier.create(response)
        .expectNextMatches(result ->
            result.status().equals("NOT_FOUND")
        )
        .verifyComplete();
}
~~~

Testing an error:

~~~java
@Test
void propagatesServiceFailure() {
    Mono<OrderResponse> response =
        Mono.error(
            new OrderServiceUnavailableException(
                new IllegalStateException("database unavailable")
            )
        );

    StepVerifier.create(response)
        .expectError(OrderServiceUnavailableException.class)
        .verify();
}
~~~

Testing timeout:

~~~java
@Test
void timesOutWhenResponseIsTooSlow() {
    Mono<String> response = Mono.<String>never()
        .timeout(Duration.ofMillis(100));

    StepVerifier.create(response)
        .expectError(TimeoutException.class)
        .verify();
}
~~~

Integration tests should run a real requester and responder over the deployed transport, then verify:

- The route maps to the correct `@MessageMapping`.
- The request DTO deserializes properly.
- The response DTO serializes and deserializes properly.
- Metadata and access permissions are handled properly.
- Server errors reach the client according to the contract.
- Timeouts or cancellations do not leave unnecessary work running.
- Multiple concurrent requests do not mismatch responses.

## 13. Observability and operations

Request-response is often the integration point between multiple services. You should record the following metrics:

| Metric | Meaning |
|---|---|
| Request count | Number of requests per route |
| Response latency | Time from sending the request to receiving the response |
| Error rate | Percentage of interactions ending in error |
| Timeout count | Number of requests exceeding the wait timeout |
| Cancellation count | Number of requests cancelled before completion |
| In-flight requests | Number of interactions currently awaiting a response |
| Payload size | Size of data and metadata |

Attach a correlation ID or trace context to link logs across the requester, responder, and downstream services. Do not use `orderId`, email, or tokens as metric labels that have high cardinality or contain sensitive information.

When investigating slow requests, break down connection time, server processing wait time, downstream call time, and serialization/deserialization time. Measuring each stage separately helps pinpoint the source of latency instead of merely increasing the timeout.

## 14. Process for designing a request-response API

When creating a new route, determine the following in order:

1. Which fields does the request DTO contain and how is it validated?
2. How does the response DTO represent success, not-found, and business statuses?
3. Which failures are returned as a response status, and which terminate the interaction with `ERROR`?
4. How are route, authentication, tenant, and tracing metadata transmitted?
5. What timeout fits the operation's SLA?
6. Are retries needed, and is the operation idempotent?
7. What metrics, logs, and traces are needed to monitor the interaction?
8. Is test coverage sufficient for concurrency, errors, timeouts, cancellation, and serialization?

A good request-response API has a clear input/output contract, terminates on time, and preserves error semantics. For operations requiring multiple responses or continuously updated data, choose another interaction model suited to that cardinality instead of stretching a request-response into an implicit stream.

## Key takeaways

- Request-response sends one request payload and returns at most one response payload.
- In Reactor, `Mono` represents a 0..1 result; define a clear policy for when no value is present.
- RSocket correlates interactions by stream ID; a successful response ends with `PAYLOAD` carrying `NEXT` and `COMPLETE`, while an error uses `ERROR`.
- Spring uses `RSocketRequester` on the client and `@MessageMapping` on the responder.
- A timeout can trigger request cancellation, but it does not prove the server has not performed side effects.
- Retries must be based on transient errors and the idempotency of the operation.
- Authentication, authorization, tracing, and testing should be designed alongside the route contract.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Protocol: Request-Response](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [Spring Framework: RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
