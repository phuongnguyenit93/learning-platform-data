# Turning Business Errors into Appropriate Responses or Error Signals

In an RSocket application, not every unsuccessful outcome should be represented in the same way. A non-existent order may be a business result that the client needs to display; a database error preventing the server from processing a request is an execution failure; a closed connection belongs to the transport lifecycle. Choosing the right representation helps the client know when to display a message, when to retry, and when to terminate the stream.

RSocket provides two key ways to communicate outcomes at the application level:

- **Business result payload**: the responder returns a valid payload whose content describes success or a business status such as `NOT_FOUND`, `CONFLICT`, or `INSUFFICIENT_BALANCE`.
- **RSocket error signal (`ERROR`)**: the responder terminates the interaction with an error. The requester receives an error signal in `Mono`/`Flux` and the stream stops emitting normal data.

These two approaches have different meanings. An error payload is still a response conforming to the application's data contract; `ERROR` is a signal that terminates the interaction. This lesson focuses on how to choose between them, how to map exceptions in Spring, and how to ensure clients handle errors consistently.

## 1. Distinguishing Error Layers

Before deciding whether to return a payload or emit an error signal, determine which layer the error originates from.

| Layer | Examples | Impact scope | Handling approach |
|---|---|---|---|
| Transport | TCP reset, WebSocket close, network timeout | May affect the entire connection and multiple streams | Monitor connection lifecycle, reconnect and recover if appropriate |
| Protocol/setup | Invalid SETUP, unsupported MIME type, malformed frame | Connection or stream depending on error type | Use appropriate protocol error code; do not turn into a business error |
| Application | Handler throws exception, dependent service down | Usually affects one interaction; severe errors may affect the connection | Emit error signal or map to the application error contract |
| Business | Order not found, out of stock, insufficient balance | Usually affects only the current operation | Return a business status with a stable code if it is an expected outcome |

For example, `ORDER_NOT_FOUND` does not necessarily mean the RSocket protocol failed. The client sent a valid request, the server processed it, and determined no matching order exists. This can be a valid business outcome. Conversely, if the server cannot read the database due to an infrastructure failure, the operation did not produce a reliable business outcome; the responder should signal an interaction error.

## 2. When to Return a Business Error Payload?

Return a payload when the unsuccessful case is an expected branch in the business contract and the client needs to continue handling it as a normal result.

Examples:

- Search yields no results.
- User is ineligible to perform the action.
- Order is already in a state that cannot be cancelled.
- Product is out of stock at check time.
- A command is rejected due to a business rule.

In these cases, the client usually needs to read the error code, display an appropriate message, or offer another choice. A stably structured payload saves the client from parsing exception text or depending on Java class names.

Example response contract:

```java
public record ApiError(
    String code,
    String message,
    String correlationId
) {}

public record OrderLookupResponse(
    OrderView order,
    ApiError error
) {
    public static OrderLookupResponse success(OrderView order) {
        return new OrderLookupResponse(order, null);
    }

    public static OrderLookupResponse failure(ApiError error) {
        return new OrderLookupResponse(null, error);
    }
}
```

The client receives the same payload type for both branches:

```java
Mono<OrderLookupResponse> response = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderLookupResponse.class);

response.subscribe(result -> {
    if (result.error() != null) {
        showMessage(result.error().message());
        return;
    }
    displayOrder(result.order());
});
```

Here `ORDER_NOT_FOUND` can be represented in `ApiError.code`. This code is an application-defined business code, not an RSocket frame error code.

## 3. When to Emit an RSocket Error Signal?

Use an error signal when the responder cannot complete the interaction according to contract, or when the requester needs to know that the stream failed. Some examples:

- Request has invalid structure or cannot be decoded.
- Handler encounters an unexpected failure.
- Dependent service is temporarily unavailable.
- A stream operation can no longer continue emitting data.
- Application policy requires rejecting the interaction instead of returning a business result.

In RSocket, `ERROR` is a terminal signal. With `request-response`, the requester receives an error instead of a result payload. With `request-stream` and `request-channel`, the error terminates the active interaction; items received earlier cannot be retracted. The requester typically observes the error via Reactor's `onError`.

Some common standard RSocket error codes:

| Code | General meaning | Notes |
|---|---|---|
| `APPLICATION_ERROR` | Application-layer error | Used for request-processing errors emitted by the application |
| `REJECTED` | Request rejected by responder | Can be used when policy or capacity does not allow processing |
| `CANCELED` | Interaction cancelled by requester | Not necessarily a business error |
| `INVALID` | Invalid request | Used for requests violating protocol/interaction requirements |
| `REJECTED_SETUP` | Connection setup rejected | Occurs at the SETUP step, not as a response to a business request |
| `CONNECTION_ERROR` | Connection-level error | Can affect multiple streams on the connection |

These codes describe error categories at the protocol layer. The application should still have its own business codes such as `ORDER_NOT_FOUND`, `PAYMENT_DECLINED`, or `INVENTORY_UNAVAILABLE` when returning payloads. Do not invent a new RSocket code for each business error.

## 4. Choosing Representation by Interaction Model

Each interaction model observes errors differently. Consider whether the requester receives a response and how much data an error would terminate.

| Interaction model | Business payload | Error signal | Notes |
|---|---|---|---|
| `request-response` | Return a success result or an error DTO | Replaces payload with error | Easy to represent both branches in one response type |
| `request-stream` | Can emit result items, including items carrying error status | Terminates the entire stream | If you want to continue after one item fails, encode the error as a data item |
| `request-channel` | Can send/receive result envelopes for individual messages | Terminates the active bidirectional interaction | A terminal error can stop both inbound and outbound flows |
| `fire-and-forget` | No business acknowledgment payload | Cannot rely on the send operation to confirm handler processed it | Use logs/metrics or choose an interaction model with acknowledgment if processing result is needed |

### Request-response

This is the right choice when the client needs to know the outcome of an operation. If the error is an expected business state, return a result DTO. If the handler cannot execute the request, emit an error so the client enters the `onError` branch.

### Request-stream

If a stream emits a list of orders and hits a query error midway, the responder can terminate the stream with `ERROR`. The client still keeps orders received prior to the error; the stream emits no further items.

If each item can fail independently while the stream must continue, emit an envelope type such as `StreamItem<OrderView>` with an `error` field per item. Do not use `Flux.error` for a single-item failure if the contract requires continuing to process later items.

### Request-channel

In a channel, the requester sends a stream of data and the responder can simultaneously emit a stream of results. If a terminal error occurs, the channel interaction ends. If an error belongs only to one input message, consider sending an error result for that message and continuing to accept subsequent messages.

### Fire-and-forget

Fire-and-forget has no business response. Completing the send operation on the client does not prove the handler processed it successfully. If the sender needs confirmation that it was saved or processed, use `request-response` with an acknowledgment, or an event mechanism with separate status tracking.

## 5. Mapping Exceptions to Payloads with Spring

Spring RSocket supports exception handling in controllers via `@MessageExceptionHandler`. If an exception handler returns a DTO, that DTO becomes the response payload per the application contract. This is useful when you want to turn business exceptions into structured statuses.

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderLookupResponse> find(FindOrderRequest request) {
        return orderService.findById(request.orderId())
            .map(OrderLookupResponse::success)
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(request.orderId())
            ));
    }

    @MessageExceptionHandler(OrderNotFoundException.class)
    public OrderLookupResponse handleNotFound(OrderNotFoundException ex) {
        return OrderLookupResponse.failure(
            new ApiError("ORDER_NOT_FOUND", "Order not found", null)
        );
    }
}
```

`@MessageExceptionHandler` here turns `OrderNotFoundException` into a normal `OrderLookupResponse` payload. Consequently, the client checks `result.error()`; it does not receive `onError` just because the order does not exist.

Keep error codes stable across API versions. `message` text can be localized or changed for clarity, while clients should rely on `code` to drive behavior. `correlationId` can link responses to logs, but should not contain sensitive data.

## 6. Letting Exceptions Become Error Signals

If the handler does not convert an exception into a payload, the error can propagate through the reactive pipeline and be converted by the RSocket adapter into an error signal for the requester. For example, a system failure preventing completion of the operation:

```java
@MessageMapping("payments.capture")
public Mono<PaymentReceipt> capture(CapturePaymentRequest request) {
    return paymentService.capture(request)
        .onErrorMap(DatabaseUnavailableException.class,
            ex -> new PaymentServiceUnavailableException(
                "Payment service is temporarily unavailable", ex
            ));
}
```

Do not declare an `@MessageExceptionHandler` to turn `PaymentServiceUnavailableException` into a payload if the contract requires the requester to receive a terminal error. On the client side, handle the error signal with Reactor:

```java
Mono<PaymentReceipt> receipt = requester
    .route("payments.capture")
    .data(new CapturePaymentRequest("PAY-9001"))
    .retrieveMono(PaymentReceipt.class)
    .doOnError(error -> log.warn(
        "Payment capture failed, correlationId={}", correlationId, error
    ));
```

`doOnError` only observes the error; it does not convert the error into a successful result. If a fallback is needed, `onErrorResume` can be used, but only for well-understood error types:

```java
Mono<PaymentReceipt> safeReceipt = receipt.onErrorResume(
    PaymentServiceUnavailableException.class,
    error -> loadPreviouslyConfirmedReceipt()
);
```

This fallback example only makes sense when `loadPreviouslyConfirmedReceipt()` genuinely provides a previously confirmed result. Do not turn every exception into an empty payload or default value, as that masks data and operational errors.

## 7. Per-Item Errors in a Stream

A `Flux` can emit multiple items and then finish. When a publisher emits `onError`, the stream terminates and cannot continue emitting subsequent items. Therefore, distinguish:

- **Terminal error**: the entire operation cannot continue; use an RSocket error signal.
- **Per-item error**: that item cannot be processed, but other items can still be processed; represent the error as data inside the stream.

Example envelope for a stream:

```java
public record StreamResult<T>(
    T value,
    ApiError error
) {
    public static <T> StreamResult<T> success(T value) {
        return new StreamResult<>(value, null);
    }

    public static <T> StreamResult<T> failure(ApiError error) {
        return new StreamResult<>(null, error);
    }
}
```

Responder processes each item independently:

```java
public Flux<StreamResult<OrderView>> exportOrders(Flux<OrderId> ids) {
    return ids.flatMap(id -> orderService.findById(id.value())
        .map(StreamResult::success)
        .switchIfEmpty(Mono.just(StreamResult.failure(
            new ApiError("ORDER_NOT_FOUND", "Order not found", null)
        )))
        .onErrorResume(error -> Mono.just(StreamResult.failure(
            new ApiError("ORDER_READ_FAILED", "Cannot read order", null)
        )))
    );
}
```

In this example, a lookup failure for one ID is converted into an error item so the stream can still process the next ID. If the database connection itself breaks to the point that no items can proceed, the application can choose to emit a terminal error instead of emitting many identical error results.

## 8. Fire-and-Forget and Acknowledgment Requirements

With fire-and-forget, the client sends a payload without waiting for a business response. Therefore, you cannot use `onError` of request-response to receive responder-side processing errors. The following practices make operations safer:

- Attach a unique event ID to trace the event.
- Record logs and metrics on the responder side on processing success or failure.
- Put events into a durable queue before acknowledging per the system contract.
- Use bounded retries on the producer if the sending layer can detect transport errors.
- Design idempotent consumers to safely handle redelivered events.

If the client needs to know the event was accepted or processed, use `request-response`:

```java
Mono<EventAck> acknowledgement = requester
    .route("events.publish")
    .data(event)
    .retrieveMono(EventAck.class);
```

An `EventAck` should make the acknowledgment meaning clear, for instance `ACCEPTED` meaning durably persisted versus `PROCESSED` meaning business processing completed. Those two states are not the same.

## 9. Error Codes, Messages, and Sensitive Information

An error contract should separate three fields:

| Field | Role | Example |
|---|---|---|
| `code` | Machine-readable code, stable across versions | `INSUFFICIENT_BALANCE` |
| `message` | Sanitized message for users or logs | `Insufficient balance to execute transaction` |
| `correlationId` | Links response to logs/tracing | `req-7f2a...` |

Do not send stack traces, SQL statements, table names, tokens, secrets, or internal details of dependent services to the client. The server should write exception details along with the correlation ID to secured logs; the payload or error signal should contain only information needed by the caller.

Do not use exception message text as an error code. Wording can change across libraries, languages, or deployment versions. Map internal exceptions to stable application codes at the API boundary.

## 10. Retries, Timeouts, and Cancellation

Not every error should be retried. Some principles:

- Only retry transient errors such as timeouts or temporary dependency unavailability, with a bounded attempt count and exponential backoff with jitter.
- Only retry operations without repeated side effects, or operations with an idempotency key and deduplication protection.
- Do not retry authentication, authorization, validation, or unchanged business rule errors.
- For requests already sent where the client timed out, the outcome may have already been executed by the server. Before resending a write command, check status or use an idempotency key.
- Cancellation means the requester no longer needs the result or cancelled the subscription; do not automatically record it as a server business error.

Example of bounded retry for a safely repeatable read operation:

```java
Mono<OrderView> order = requester.route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
        .filter(this::isTransientTransportFailure));
```

`isTransientTransportFailure` needs to classify errors specifically for the application. Do not retry every exception, and do not apply this example to payment or write operations without idempotency protection.

## 11. How to Inspect Error Flows

When debugging, trace from where the error originates to where it is observed:

1. Identify whether the error started in transport, protocol, handler, or business rules.
2. Check whether the contract requires a result payload or a terminal error signal.
3. Check whether the exception is converted into another payload by `@MessageExceptionHandler`, `onErrorResume`, or an adapter layer.
4. Check whether the requester handles the result via the success callback or `onError`.
5. For streams, determine whether the error belongs to a single item or the entire stream.
6. Use the correlation ID to correlate client, server, and dependent service logs.

A simple decision diagram:

```mermaid
flowchart TD
    A[Unsuccessful situation occurs] --> B{Which layer does the error belong to?}
    B -->|Transport / protocol| C[Handle connection or protocol error]
    B -->|Application / execution| D{Can interaction still complete?}
    B -->|Expected business outcome| E{Does client need it as a normal result?}
    E -->|Yes| F[Return payload with business error code]
    E -->|No| G[Emit error signal per contract]
    D -->|No| G
    D -->|Yes, per-item error| H[Emit result/error envelope for the item]
    C --> I[Observe, classify, and recover appropriately]
    F --> J[Client processes payload]
    G --> K[Client receives onError / stream terminates]
    H --> L[Client processes individual items]
```

## 12. Error Design Checklist

- [ ] Distinguish transport, protocol, application, and business errors.
- [ ] Each scenario has a clear convention: error payload or RSocket `ERROR`.
- [ ] Error payload has a stable code, safe message, and correlation ID when needed.
- [ ] Do not expose stack traces, secrets, or internal details to clients.
- [ ] `@MessageExceptionHandler` converts exceptions to payloads only when that is the desired contract.
- [ ] Client handles `onError` and does not turn every error into a false success.
- [ ] For stream/channel, distinguish terminal errors from per-item errors.
- [ ] For fire-and-forget, do not assume sending means processing succeeded.
- [ ] Retries are bounded, classify errors, and protect write operations with idempotency.
- [ ] Cancellation and connection errors are observed separately in logs/metrics.

Choosing properly between a business payload and an error signal helps clients understand the exact outcome of each interaction. An error payload fits expected business branches that the caller needs to handle as data; RSocket `ERROR` fits when the interaction cannot complete and must terminate. For streams and channels, this decision also determines whether data can continue flowing or the entire interaction must stop.
