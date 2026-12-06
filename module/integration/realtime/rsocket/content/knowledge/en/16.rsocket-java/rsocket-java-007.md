# Implementing Handler Sides for requestResponse, fireAndForget, requestStream, and requestChannel

RSocket defines four core interaction types: request-response, fire-and-forget, request-stream, and request-channel. On the server side, Spring Boot maps these requests to methods annotated with **@MessageMapping**. A method's parameter types and return type express how the server receives payloads and emits responses.

When implementing handlers, choose the right method signature for each interaction type, return an appropriate reactive publisher, and let the framework manage subscriptions. Handlers should not manually call **subscribe()** or block threads with **block()**. This style allows RSocket and Reactor to coordinate demand, cancellation, errors, and stream lifecycles.

## 1. How Spring Maps Requests to Handlers

An RSocket controller is typically declared with **@Controller**. Each **@MessageMapping** method binds to a route that clients invoke with **RSocketRequester.route(...)**.

Example route orders.find:

~~~java
@Controller
public class OrderRSocketController {

    private final OrderService orderService;

    public OrderRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload FindOrderRequest request) {
        return orderService.find(request.orderId());
    }
}
~~~

Client sends a request to the route:

~~~java
Mono<OrderView> result = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

Spring selects the handler by route and converts the decoded payload into the parameter type. The return type determines the response the server emits. For reactive publishers, the framework subscribes and manages consumption of the publisher to execute the RSocket interaction.

A route contract should be agreed upon between client and server:

- Route name and business meaning.
- Request and response types.
- MIME types and codecs supported by both sides.
- Interaction model used by the client.
- Error rules, timeouts, authentication, and access permissions.

## 2. Request-response: Receiving One Request, Returning One Result

Request-response fits when the server handles a single request and returns at most one response. Handlers usually accept a DTO and return **Mono<Response>**, or a synchronous value if the operation is genuinely short and non-blocking.

~~~java
public record FindOrderRequest(String orderId) {}

public record OrderView(
    String orderId,
    String status,
    BigDecimal total
) {}

@Controller
public class OrderQueryController {

    private final OrderService orderService;

    public OrderQueryController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload FindOrderRequest request) {
        return orderService.find(request.orderId())
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(request.orderId())));
    }
}
~~~

**Mono<OrderView>** can emit one value and complete, or complete empty if business semantics allow no result. If the publisher emits an error, the request-response interaction terminates with an error. Do not turn a not-found error into an empty object if the API contract needs to clearly distinguish missing data.

Client invokes using retrieveMono:

~~~java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

Several notes:

- Use dedicated DTOs for requests and responses; avoid returning persistence entities directly.
- Validate ID formats, access permissions, and tenant on the server.
- Set appropriate timeouts on the client and server-side dependencies.
- Do not use request-response for data that needs to be emitted repeatedly over time; consider request-stream.

## 3. Fire-and-forget: Sending Commands Without Waiting for a Response

Fire-and-forget fits when the client sends an event or command without needing a protocol-level response. Handlers typically accept a payload and return **Mono<Void>** or **void**. If asynchronous work is needed, Mono<Void> represents the processing via a reactive pipeline.

~~~java
public record AuditEvent(
    String actorId,
    String action,
    Instant occurredAt
) {}

@Controller
public class AuditRSocketController {

    private final AuditService auditService;

    public AuditRSocketController(AuditService auditService) {
        this.auditService = auditService;
    }

    @MessageMapping("audit.record")
    public Mono<Void> record(@Payload AuditEvent event) {
        return auditService.append(event);
    }
}
~~~

Client sends using send():

~~~java
Mono<Void> sent = requester
    .route("audit.record")
    .data(event)
    .send();
~~~

**send()** completes when the client side has finished the send operation per the requester API. It is not a business confirmation that the server durably persisted or successfully processed the event. Fire-and-forget provides no response payload to the client.

If business logic requires confirmation that the server accepted or processed the request, use request-response with an acknowledgement response. For events with side effects, consider an event ID/idempotency key to handle duplicate requests and design controlled retries.

Do not discard the processing publisher by calling subscribe() inside the handler and returning immediately. That detaches the work from the request lifecycle, makes errors hard to observe, and prevents the framework from managing cancellation or task completion.

## 4. Request-stream: One Request, Multiple Responses

Request-stream fits when the client sends an initial request and the server emits multiple elements over time. The handler accepts a DTO and returns **Flux<Response>**.

Price-watching example:

~~~java
public record PriceSubscription(String symbol) {}

public record PriceTick(
    String symbol,
    BigDecimal price,
    Instant timestamp
) {}

@Controller
public class PriceRSocketController {

    private final PriceService priceService;

    public PriceRSocketController(PriceService priceService) {
        this.priceService = priceService;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceTick> watch(@Payload PriceSubscription request) {
        return priceService.watch(request.symbol())
            .doOnCancel(() ->
                log.debug("Price stream cancelled: {}", request.symbol()));
    }
}
~~~

Client receives the stream using retrieveFlux:

~~~java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(PriceTick.class);
~~~

The server does not need to write its own loop sending each response. It returns a Flux; the framework and RSocket manage emitting payloads according to the requester's demand.

### Demand and Backpressure

When the client requests only a certain number of elements, the server may only emit within the granted demand. For request-stream, RSocket uses an initial request N and `REQUEST_N` frames to replenish demand. If the consumer is slow, the responder must wait for additional credit rather than emitting beyond demand.

This does not automatically bound every buffer in the application. Operators like publishOn, flatMap, or adapters to non-reactive sources can still build queues. Choose appropriate prefetch/concurrency, limit payload sizes, and monitor backlogs.

### Cancellation and Cleanup

When the client cancels its subscription or stops watching, cancellation propagates down the active stream. The server should use cancellation-aware publishers and release resources such as cursors, subscriptions to event sources, or temporary buffers.

~~~java
@MessageMapping("telemetry.stream")
public Flux<Telemetry> stream(@Payload DeviceQuery query) {
    return telemetryService.stream(query.deviceId())
        .doOnCancel(() ->
            log.info("Telemetry subscription cancelled: {}", query.deviceId()))
        .doFinally(signal ->
            log.debug("Telemetry stream finished: {}", signal));
}
~~~

Not every blocking operation stops immediately when cancellation arrives. If calling a blocking library or an external system that does not support cancellation, apply timeouts, resource limits, and appropriate stop checks.

## 5. Request-channel: Receiving and Emitting Bidirectional Streams

Request-channel allows the client to send a request stream while the server simultaneously returns a response stream. The server accepts **Flux<Input>** and returns **Flux<Output>**.

Example where a client sends commands in an interactive session and receives processing events:

~~~java
public record OrderCommand(
    String commandId,
    String orderId,
    String action
) {}

public record OrderEvent(
    String orderId,
    String state,
    Instant changedAt
) {}

@Controller
public class OrderChannelController {

    private final OrderCommandService commandService;

    public OrderChannelController(OrderCommandService commandService) {
        this.commandService = commandService;
    }

    @MessageMapping("orders.commands")
    public Flux<OrderEvent> commands(
            @Payload Flux<OrderCommand> commands) {

        return commands
            .concatMap(command -> commandService.handle(command))
            .doOnCancel(() ->
                log.info("Order command channel cancelled"))
            .doFinally(signal ->
                log.debug("Order command channel finished: {}", signal));
    }
}
~~~

Here concatMap processes commands in the order received: it waits for the current command's publisher to complete before moving to the next command. If business logic allows parallel processing, you can use flatMap with bounded concurrency; consider event ordering and concurrent writes.

Client sends a publisher and receives a response publisher:

~~~java
Flux<OrderCommand> commands = Flux.just(
    new OrderCommand("CMD-1", "ORD-1001", "CONFIRM"),
    new OrderCommand("CMD-2", "ORD-1001", "PACK")
);

Flux<OrderEvent> events = requester
    .route("orders.commands")
    .data(commands)
    .retrieveFlux(OrderEvent.class);
~~~

The client can consume events while the commands source continues emitting. In a channel, both directions have separate demand. One side finishing its emissions does not necessarily mean the other side has finished as well.

### Choosing How to Combine Input/Output Data

There are two common processing patterns:

- **Responses tied to each request:** use concatMap or flatMap to turn each command into one or more results.
- **Responses from an independent source:** combine the command stream with another event stream using operators like merge or switchMap, while clearly specifying completion and cancellation handling.

Avoid operators with unbounded concurrency when each command may query a database or downstream service. Bound the number of active tasks to avoid exhausting connection pools and memory.

## 6. Handler Signature Selection Table

| Interaction model | Server-side input | Typical return type | Meaning |
|---|---|---|---|
| Request-response | Single DTO | Mono<Response> | One result |
| Fire-and-forget | Single DTO | Mono<Void> or void | No response payload |
| Request-stream | Single DTO | Flux<Response> | Multiple responses over time |
| Request-channel | Flux<Request> | Flux<Response> | Both sides exchange streams |

The method signature does not by itself turn a request into a different interaction model. The client initiates the interaction type using the matching RSocket API; the handler must have a signature compatible with the data sent and returned.

In Spring, handler methods usually receive decoded payloads. You can use @Payload to clarify which parameter holds the request content. If you need to pass route variables or metadata, use the argument resolver mechanism appropriate for your Spring version and application conventions.

## 7. Configuring Transport for the Server

Spring Boot can launch an RSocket server over TCP or WebSocket. TCP configuration example:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

For WebSocket, configure transport and mapping path according to the Spring Boot version in use, for example:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
~~~

These are two mutually exclusive configurations for different profiles or environments. Exact property names and configuration options may vary by Spring Boot version; consult the reference documentation for your project's version.

The transport only determines how peers connect and move frames. `@MessageMapping` routes and handler signatures for the four interaction models remain the application-level contract.

## 8. Validation and Security at the Handler

Payloads sent by a peer must be validated before executing business logic. Use dedicated DTOs, limit string and collection sizes, validate enums/IDs, and then check rules depending on current data in the service or domain layer.

Example DTO with constraints:

~~~java
public record FindOrderRequest(
    @NotBlank
    @Size(max = 40)
    String orderId
) {}
~~~

You can use Jakarta Bean Validation along with the validation mechanism supported by your Spring version. Even when a payload decodes into a DTO successfully, the server must still check the current principal's authorization for the requested order. Do not trust userId, tenantId, or roles solely because the client sent them in data or metadata.

Key security principles:

- Use TLS when transport traverses untrusted networks.
- Authenticate peers and authorize per route.
- Limit data and metadata sizes.
- Do not log tokens or sensitive payloads.
- Limit concurrent streams and call rates on sensitive routes.
- Set timeouts for dependencies and handle cancellation to release resources.

## 9. Error Handling Across the Four Interaction Types

Errors in a handler's publisher normally terminate the current interaction with an RSocket error. Distinguish validation errors, business errors, access errors, and infrastructure errors so clients can handle them appropriately.

| Interaction type | When handler emits an error | Handling guidance |
|---|---|---|
| Request-response | Request terminates with an error | Standardize error codes and messages |
| Fire-and-forget | No response payload to confirm | Log errors on server; use acknowledgement if client needs confirmation |
| Request-stream | Response stream terminates with an error | Retry only transient errors; define a cursor if replay is needed |
| Request-channel | Channel interaction errors per stream rules | Determine impact on both directions and clean up resources |

Do not catch every exception and convert it into a fake success response. For request-stream or channel, if a single element's error should not terminate the entire interaction, represent per-element outcomes using a DTO with success/failure state and handle errors inside operators.

## 10. Do Not Subscribe Manually or Block Inside Handlers

Handlers should return publishers to the framework. The following two patterns commonly cause problems:

~~~java
// Avoid: detaches the task from the request lifecycle
@MessageMapping("audit.bad")
public void bad(AuditEvent event) {
    auditService.append(event).subscribe();
}
~~~

~~~java
// Avoid: blocks the thread waiting for the result
@MessageMapping("orders.bad")
public OrderView bad(String id) {
    return orderService.find(id).block();
}
~~~

Instead, return the publisher:

~~~java
@MessageMapping("audit.record")
public Mono<Void> record(AuditEvent event) {
    return auditService.append(event);
}
~~~

When returning a publisher, the framework can track completion, errors, and cancellation. If a blocking API must be called, isolate it on an appropriate scheduler and bound concurrency; prefer non-blocking clients whenever possible.

## 11. Testing Handlers and Interaction Models

You can verify handler logic with unit tests using Reactor Test, then add integration tests through a real RSocket client/server.

### Testing Request-Response

~~~java
StepVerifier.create(controller.find(
        new FindOrderRequest("ORD-1001")))
    .expectNextMatches(order ->
        order.orderId().equals("ORD-1001"))
    .verifyComplete();
~~~

### Testing Fire-and-Forget Handler

~~~java
StepVerifier.create(controller.record(event))
    .verifyComplete();
~~~

This test verifies that the processing publisher completes. An integration test should verify that the client invokes the route using fire-and-forget and expects no response payload.

### Testing Request-Stream

~~~java
StepVerifier.create(controller.watch(
        new PriceSubscription("ACME")))
    .expectNextCount(2)
    .thenCancel()
    .verify();
~~~

This test verifies that the stream emits elements and can be cancelled. Add assertions to verify that the data source is cleaned up upon cancellation.

### Testing Request-Channel

~~~java
Flux<OrderCommand> input = Flux.just(
    new OrderCommand("CMD-1", "ORD-1001", "CONFIRM"),
    new OrderCommand("CMD-2", "ORD-1001", "PACK")
);

StepVerifier.create(controller.commands(input))
    .expectNextCount(2)
    .verifyComplete();
~~~

At the integration level, verify that both directions work concurrently, demand/backpressure, single-direction completion, cancellation, and mid-channel errors.

## 12. Checklist Before Putting Handlers into Use

- Route has a stable name and does not collide with other handlers.
- Request/response DTOs have clear schemas and size limits.
- Choose the right Mono, Flux, or Mono<Void> type for the interaction model.
- Fire-and-forget is not mistaken for a business acknowledgement.
- Streams and channels have appropriate demand, concurrency, and buffer policies.
- Cancellation stops the publisher and frees cancellable resources.
- Errors are categorized and do not leak internal details.
- Timeouts, authentication, and authorization are configured.
- Client and server agree on MIME types, codecs, and routes.
- Unit tests and integration tests cover all four interaction models.

## 13. Conclusion

On the server side in Spring RSocket, `@MessageMapping` declares routes and parameter/return types express how processing works. Request-response typically takes a DTO and returns `Mono<Response>`; fire-and-forget takes a DTO and returns `Mono<Void>` or `void`; request-stream takes a DTO and returns `Flux<Response>`; request-channel takes `Flux<Request>` and returns `Flux<Response>`.

Let the framework manage subscriptions, avoid calling `subscribe()` or `block()` inside handlers, and design validation, backpressure, cancellation, timeouts, and error handling upfront. When the four interaction models map cleanly to handler signatures and route contracts, Java services can communicate in realtime with clarity and operational reliability.
