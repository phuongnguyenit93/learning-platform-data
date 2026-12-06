# Designing Queries or Commands Requiring Result Confirmation

RSocket request-response fits when one side sends a single request and needs to receive exactly one result to continue its work. This model is commonly used for queries with clear results or commands requiring confirmation of processing, such as reading a device profile, checking quotas, calculating charges, reserving stock, or confirming a transaction. The client sends one payload on a new stream; the responder returns one response payload or an error signal. Neither side needs to maintain a multi-element data stream as in request-stream or request-channel.

The critical design point is defining the exact meaning of the response. A successful response might mean data was read, a command was accepted, or a change was committed. These three meanings are different. For operations with side effects, the API must state clearly when confirmation occurs, how timeouts are handled, and whether requests can be resent. RSocket provides the request-response and cancellation mechanisms; business correctness, idempotency, and handling uncertain outcomes remain the application's responsibility.

## 1. How does request-response work?

In the request-response model, the requester opens a new stream with a `REQUEST_RESPONSE` frame carrying the input payload. The responder processes the request and sends at most one result payload in a `PAYLOAD` frame with the completion flag set. If processing fails, the responder sends an error for that stream. Each request-response has its own stream ID, so multiple requests can run concurrently over the same TCP or WebSocket connection.

```mermaid
sequenceDiagram
    participant C as Requester / Client
    participant S as Responder / Server
    C->>S: REQUEST_RESPONSE (stream 1, request payload)
    S->>S: Validate and execute business logic
    alt Success
        S-->>C: PAYLOAD (stream 1, response + COMPLETE)
    else Processing failure
        S-->>C: ERROR (stream 1)
    end
```

Key characteristics:

- One request opens a new stream and carries one request payload.
- The responder returns one result payload; no continuous sequence of payloads is emitted in this interaction.
- The requester can cancel the stream when it no longer needs the result.
- An error for one request is scoped to its corresponding stream; it does not necessarily close the entire connection.
- There is no need to send `REQUEST_N` to pull additional response payloads because the response has only one element.

Request-response is not a synchronous call in the sense that a thread must block waiting. In reactive APIs, the client receives a `Mono<T>`; the calling thread can continue other work and the subscriber handles the result when it arrives. `Mono` represents a result of at most one element, while the business contract should clearly define success, not-found, rejection, and technical error cases.

## 2. When should you choose request-response?

Use request-response when each invocation has bounded input, a single result, and expected bounded processing time.

| Need | Example | Why it fits |
|---|---|---|
| Querying an entity | `customer.get`, `device.status` | One request returns one record or status |
| Calculation | `price.calculate`, `risk.evaluate` | One input produces one computed result |
| Condition checking | `quota.check`, `permission.evaluate` | Needs a clear decision to proceed |
| Command needing confirmation | `inventory.reserve`, `payment.authorize` | Client needs to know the processing result or confirmation ID |
| Update with result | `profile.update`, `device.configure` | Server can return the new state or updated version |

Some scenarios fit other interaction models better:

- If the client only sends events and does not need a business response, consider fire-and-forget.
- If the server needs to emit multiple results over time, use request-stream.
- If the client and server need to send multiple payloads in both directions, use request-channel.
- If a command starts long-running work and the client only needs a task ID, you can use request-response to return a `jobId` after acceptance, and then use request-response to poll status or request-stream to track progress.

Do not hold a request-response open for minutes just waiting on a background job. A long-lived interaction increases active stream counts and makes timeouts, reconnects, cancellation, and resource lifecycles harder to manage.

## 3. Designing the contract for request and response

The contract should describe the business goal, input data, output data, and possible outcomes. Route names should be stable and express the action or query, such as `orders.get`, `inventory.reserve`, or `payment.authorize`.

Example contract for an inventory reservation command:

```java
public record ReserveInventoryCommand(
    String sku,
    int quantity,
    String warehouseId
) {}

public record ReservationResult(
    String reservationId,
    String status,
    int reservedQuantity,
    String message
) {}
```

`ReservationResult` can represent expected business outcomes such as `RESERVED`, `REJECTED`, or `INSUFFICIENT_STOCK`. The client then receives a structured result and does not need to parse arbitrary error strings.

Clarify the following points before publishing a route:

1. **Route name and versioning:** Is the route stable across deployments; are contract changes backward-compatible?
2. **Required fields:** Which fields must be present, what values are valid, and what are the length and quantity limits?
3. **Success outcome:** Does the response confirm that data was read, accepted, or committed?
4. **Unsuccessful business outcomes:** Are not-found, out-of-stock, or insufficient permissions represented as a status response or an error?
5. **Consistency:** Does the response include an ID, version, or timestamp so the client knows which version the result applies to?
6. **Compatibility:** Do new fields have defaults; how do older clients handle unknown fields?

For commands with side effects, the response should carry a stable reference ID such as `reservationId` or `paymentId`. The client can use that ID to query again if the response is lost after the server completes the operation.

## 4. Distinguishing business outcomes from technical errors

Not every unexpected outcome is a protocol error or an exception. Classify them clearly:

| Scenario | Typically appropriate representation |
|---|---|
| Entity found | Response with data and success status |
| Not found | Response with `NOT_FOUND` status, or business error per the agreed contract |
| Insufficient stock / quota | Response with rejection status and a clear reason code |
| Malformed request | Validation error mapped to an application error or error response per contract |
| Database unavailable | Technical error; may retry if the operation is safe |
| Unexpected server error | Application error; log full details internally and return safe info to client |
| Connection closed before reply | Client receives transport error or timeout; business outcome may be unknown |

If using a response DTO for business outcomes, include a `status` field or stable result code that does not rely on user-facing display messages. If using error signals, the server should map exceptions to appropriate error details without leaking stack traces, SQL statements, or confidential data.

`Mono.empty()` should not be used arbitrarily to represent every not-found or rejection case. Define clearly what empty completion means in the contract; for APIs needing explicit confirmation, a response DTO with a status is usually easier to understand and test.

## 5. Implementing a responder with Spring Boot

Spring Messaging maps RSocket routes to methods annotated with `@MessageMapping`. For request-response, a method can return an object or `Mono<T>`. Use `Mono` when work is asynchronous, such as querying a reactive database or calling another service via `WebClient`.

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class InventoryController {
    private final InventoryService inventoryService;

    public InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @MessageMapping("inventory.reserve")
    public Mono<ReservationResult> reserve(
            @Payload ReserveInventoryCommand command) {
        return inventoryService.reserve(command);
    }
}
```

The service should contain the business logic and return a reactive result:

```java
public interface InventoryService {
    Mono<ReservationResult> reserve(ReserveInventoryCommand command);
}
```

In a real application, the service needs to validate input, check permissions, apply changes within an appropriate transaction, and only emit the response after meeting the committed-confirmation condition. Do not call `block()` inside a controller or on the EventLoop. If using a blocking library that cannot yet be replaced, isolate that call on a suitable scheduler and bound concurrency.

For queries, the handler can be simpler:

```java
@MessageMapping("device.status")
public Mono<DeviceStatus> getStatus(@Payload DeviceQuery query) {
    return deviceService.findStatus(query.deviceId());
}
```

`Mono` represents the asynchronous result. When the query completes, Spring/RSocket sends one response payload; when the publisher emits an error, the framework converts it into a stream error signal per the error-handling configuration.

## 6. Calling request-response from RSocketRequester

On the client side, `RSocketRequester` provides an API by route and expected result type. `retrieveMono` fits request-response:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ReservationResult> result = requester
    .route("inventory.reserve")
    .data(new ReserveInventoryCommand("SKU-42", 2, "WH-HCM"))
    .retrieveMono(ReservationResult.class)
    .timeout(Duration.ofSeconds(3));
```

The client does not need to manually build `REQUEST_RESPONSE` frames or manage stream IDs. The framework translates the route call into frames, decodes the response payload, and emits the result via `Mono`.

Do not call `.block()` on the reactive execution path just to extract the result. You can compose it with other operations using operators:

```java
Mono<CheckoutView> checkout = cartService.load(cartId)
    .flatMap(cart -> requester
        .route("pricing.calculate")
        .data(new PriceQuery(cart.items()))
        .retrieveMono(PriceQuote.class)
        .map(quote -> CheckoutView.from(cart, quote))
    );
```

In this example, the pricing result is combined with cart data when it arrives. The pipeline does not hold a thread waiting for the network response. If an upstream step fails, the error propagates downstream and should be handled at the appropriate boundary.

## 7. Timeouts and time budgets

Request-response usually has a bounded deadline. The client should set a timeout based on the application's latency target and the time needed for downstream stages. For example, a request with a 2-second budget might allocate time across authentication, data queries, downstream service calls, and response transmission.

```java
Mono<OrderView> order = requester
    .route("orders.get")
    .data(new OrderQuery(orderId))
    .retrieveMono(OrderView.class)
    .timeout(Duration.ofSeconds(2));
```

Client-side `timeout` limits how long the subscriber waits. When time expires, the pipeline emits a timeout error and cancels the upstream subscription. Cancellation may cause the library to send `CANCEL` for the stream if the request is still active. However, a client timeout does not prove the server did not execute side effects. The server may have already committed the transaction while the response was delayed or lost in transit.

If the application propagates a deadline or timeout budget via metadata, clearly define the unit, timezone or timestamp representation, how the budget decreases across hops, and the behavior once the deadline expires. RSocket does not automatically enforce a shared business deadline across requests merely because the client called `.timeout(...)`.

Do not set timeouts so short that valid requests are frequently cancelled. Nor set them so long that streams hang and consume resources. Measure latency percentiles, distinguish network wait time from processing time, and set timeouts per route.

## 8. Retry, idempotency, and uncertain outcomes

Retrying is an application decision. RSocket does not automatically guarantee that a command executes only once. When the client receives no response, there are at least three possibilities:

1. The server never received the request.
2. The server received it but has not finished processing.
3. The server completed and committed the change, but the response did not reach the client.

If the client resends the command in the third case, the side effect could occur a second time. Therefore, retrying commands that create transactions, charge money, or reserve stock requires an idempotency mechanism.

A common pattern is for the client to generate a unique idempotency key for a business intent and send it in the request metadata. The server stores the key along with the processing status and the generated result. If it receives the same key with the same content again, the server returns the previous result; if it receives the same key with different content, the server rejects it to prevent key misuse.

```java
Mono<ReservationResult> reserve(String idempotencyKey,
                                ReserveInventoryCommand command) {
    return reservationRepository.findByKey(idempotencyKey)
        .flatMap(existing -> Mono.just(existing.toResult()))
        .switchIfEmpty(Mono.defer(() ->
            reservationRepository.reserveOnce(idempotencyKey, command)
        ));
}
```

This is illustrative pseudocode. In a real implementation, checking the key, creating the reservation, and saving the result must be protected by a transaction or a database unique constraint so two concurrent requests with the same key cannot produce duplicate side effects. Store a hash of the command content as well to detect key reuse with a different payload.

Retries should only be applied to recoverable errors, with bounded attempts and backoff:

```java
Mono<ReservationResult> result = sendReserveCommand(command, key)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .filter(this::isTransientFailure));
```

Every retry must use the same idempotency key for the same business intent. Do not retry validation errors, authorization errors, or business rejections. For non-idempotent operations without deduplication, return an uncertain status so the client can query by reference ID instead of sending a new command.

## 9. Cancellation and operation lifecycle

The requester can cancel a request-response if it no longer needs the result, such as when a user leaves a screen or a timeout occurs. Subscription cancellation can be propagated via a `CANCEL` frame to the responder. The server-side service should support cancellation if the operation can still be stopped safely.

Cancellation is not a transaction rollback. If a command already committed before receiving cancel, the server cannot pretend the change never happened. For read queries, cancelling usually helps stop the query or free resources. For write commands, establish clear commit points and outcome states.

Several principles:

- Release resources and stop upstream work when cancellation arrives and the operation can still be stopped.
- Do not ignore errors or cancellation by keeping subscriptions alive indefinitely.
- Do not use cancellation as a business undo mechanism.
- For long commands, create a job and return a reference ID early; let the client query status separately.
- Record states such as `ACCEPTED`, `RUNNING`, `COMPLETED`, and `FAILED` if the business needs progress tracking.

## 10. Metadata, authentication, and authorization

Request-response can carry metadata alongside the input payload. Metadata typically contains the route, trace ID, tenant, or idempotency key. In Spring, metadata can be attached to the request:

```java
Mono<ReservationResult> result = requester
    .route("inventory.reserve")
    .metadata(new IdempotencyMetadata(key), IDEMPOTENCY_MIME)
    .metadata(new TraceMetadata(traceId), TRACE_MIME)
    .data(command)
    .retrieveMono(ReservationResult.class);
```

Custom MIME types must be agreed upon and have codecs/metadata extractors registered on both sides. Metadata is data sent by the client, so the server must still authenticate the principal and verify permissions for each command. Never trust a tenant ID or role in metadata as proof of identity.

Do not log tokens, passwords, or full sensitive metadata. Use TLS for TCP or WebSocket when data and metadata need protection in transit. Limit payload and metadata sizes to prevent oversized requests from exhausting memory.

## 11. Error handling and observability

On the client side, errors can be classified by category:

| Error category | Recommended action |
|---|---|
| Validation / business rejection | Display or handle according to result code; do not auto-retry |
| Authentication / authorization | Refresh credentials if policy permits, or reject the operation |
| Timeout | Determine whether outcome is certain; query by idempotency key or reference ID |
| Transport disconnect | Reconnect per policy; avoid sending a new write command with a different key |
| Transient downstream failure | Perform bounded retry if operation is idempotent |
| Unexpected application error | Log with correlation ID and return a safe error |

On the server side, log the route, stream ID if safely obtainable, correlation ID, processing duration, outcome, and error code. Do not log sensitive payloads. Metrics should include:

- Request count by route and result status.
- Latency p50/p95/p99 by route.
- Count of timeouts, cancellations, and transport errors.
- Retry rate and count of requests deduplicated by idempotency key.
- Active request count and downstream dependency concurrency level.
- Payload/metadata sizes and decoding errors.

When one connection serves multiple streams, do not measure only connection-level aggregate latency. Track individual requests/routes to pinpoint which dependency is increasing latency.

## 12. Testing request-response

A test suite should cover contracts, errors, and timing behavior:

1. **Success:** A valid request returns exactly one response payload with fields matching the contract.
2. **Validation:** Missing fields or malformed data are handled properly without creating side effects.
3. **Business rejection:** Out-of-stock or insufficient permissions return consistent status/error codes.
4. **Timeout:** The client times out within budget; verify server behavior and business state after the client cancels.
5. **Cancellation:** Read work stops when the client cancels; write commands are not mistakenly assumed rolled back.
6. **Retry:** Transient errors are retried within limits; non-retryable errors do not generate repeat load.
7. **Idempotency:** Concurrent requests with the same key or resending after a lost response does not create duplicate side effects.
8. **Concurrency:** Multiple request-response calls running concurrently on one connection do not mix data or metadata.
9. **Compatibility:** Clients and servers on different contract versions handle new or missing fields according to rules.

`StepVerifier` can test a `Mono` emitting a value, completing, emitting an error, or being cancelled. RSocket integration tests should run a real requester and responder over the chosen transport, because service unit tests do not verify routing, serialization, metadata, and stream lifecycle.

## 13. Practical design rules

1. Choose request-response for operations with one request and one bounded result.
2. Define responses to distinguish success, business rejection, and technical errors.
3. For write commands, clarify whether the response confirms accepted or committed.
4. Set timeouts based on the latency budget; understand that a client-side timeout does not prove the server has not committed.
5. Use an idempotency key and persist results for safe retries on operations with side effects.
6. Cancel subscriptions when results are no longer needed, but do not treat cancellation as rollback.
7. Keep processing paths non-blocking; isolate blocking APIs if they cannot yet be replaced.
8. Use request metadata for trace, tenant, and idempotency; authenticate and authorize on the server side.
9. Monitor latency, timeouts, cancellations, retries, and deduplication results per route.
10. Switch to a job or streaming model if work is long-running or requires multiple progress updates.

Request-response is a clear choice for queries and commands requiring result confirmation. When the contract clearly states what the response means, timeouts and errors are handled per layer, and write operations are idempotent, clients can obtain reliable results without blocking threads. This provides a solid foundation for realtime APIs such as status checks, calculations, reservations, and command confirmations in RSocket systems.
