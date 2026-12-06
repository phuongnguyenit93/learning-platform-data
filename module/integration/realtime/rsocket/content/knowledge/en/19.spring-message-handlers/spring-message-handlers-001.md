# Role of @Controller and @MessageMapping in RSocket Handling

In Spring, RSocket handlers are declared using controllers dedicated to handling messages. The **@Controller** annotation marks a Spring bean that can participate in message handling; **@MessageMapping** binds an RSocket route to a specific method. When a request arrives, Spring finds the matching method, converts the payload and metadata into parameters, invokes the handler, and then converts the value or publisher returned by the handler into the result of the interaction.

The two annotations have different roles: @Controller enables Spring to discover and manage the handler; @MessageMapping determines which requests are routed to the method. They are not HTTP annotations like @GetMapping or @PostMapping. An RSocket route is a protocol-level message address sent by the client in routing metadata.

## 1. Processing Flow from Client to Controller

A Spring RSocket application typically has the following components:

- An RSocket server that accepts connections and frames from TCP or WebSocket transport.
- RSocketMessageHandler that discovers annotated methods for handling messages.
- Spring mapping that selects the method based on the route.
- Argument resolvers that convert payload, route variables, and metadata into method parameters.
- A handler that executes business logic and returns a value or reactive publisher.
- A message handler that converts the result into the corresponding response payload or stream.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant T as RSocket Transport
    participant M as Spring Message Handler
    participant H as @Controller Handler
    participant S as Service
    C->>T: Request + routing metadata
    T->>M: RSocket message
    M->>M: Match @MessageMapping route
    M->>H: Resolve arguments and invoke method
    H->>S: Call business service
    S-->>H: Value / Mono / Flux
    H-->>M: Return result
    M-->>T: Encode response or stream
    T-->>C: Response payload(s)
~~~

With reactive publishers, the framework manages subscribing to execute the interaction. Handlers should return a Mono or Flux instead of calling subscribe() inside the method. That way, the framework can observe completion, error, and cancellation signals.

## 2. @Controller Registers a Message Handler

**@Controller** is a Spring stereotype, discovered during component scanning like other controllers. A class with this annotation becomes a bean in the ApplicationContext. The Spring RSocket infrastructure scans for mapped methods on that bean to register routes.

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import reactor.core.publisher.Mono;

@Controller
public class GreetingController {

    @MessageMapping("greetings.say")
    public Mono<GreetingReply> say(
            @Payload GreetingRequest request) {
        return Mono.just(new GreetingReply(
            "Hello, " + request.name()));
    }
}
~~~

In this example:

- @Controller marks GreetingController as a Spring-managed bean.
- @MessageMapping("greetings.say") binds the greetings.say route to the say method.
- @Payload indicates that the parameter is taken from the data part of the message.
- Mono<GreetingReply> represents an asynchronous response.

If the class is not discovered by Spring or not registered in the ApplicationContext, the route will not be registered and the client may encounter a handler-not-found error. Therefore, place the controller within the component scan scope or configure the bean explicitly.

There is no need to add @RestController just to handle RSocket. @RestController is intended for HTTP response bodies; for message handling, @Controller is the appropriate stereotype.

## 3. @MessageMapping Maps an RSocket Route

@MessageMapping declares a route that clients can call. A route is an identifier string in routing metadata, for example:

- greetings.say
- orders.find
- prices.watch
- telemetry.channel

The client creates a request using RSocketRequester:

~~~java
Mono<GreetingReply> reply = requester
    .route("greetings.say")
    .data(new GreetingRequest("Lan"))
    .retrieveMono(GreetingReply.class);
~~~

The value passed to route(...) must match the mapping on the server. The route is transmitted as RSocket protocol metadata, not as an HTTP URL. It does not mean the server will expose a REST endpoint like /greetings/say.

A method can be called by multiple clients if those clients adhere to the same route, payload, MIME type, and interaction model contract. Therefore, a route is part of the public API between two peers; name it consistently, follow a namespace convention, and avoid arbitrary changes.

### Route Templates and Destination Variables

When you need to extract part of a route, you can declare a template variable and receive it with @DestinationVariable. Route segment syntax depends on the configured RouteMatcher; client and server must use the same separator convention.

Conceptual example:

~~~java
@Controller
public class RoomController {

    @MessageMapping("rooms.{roomId}.info")
    public Mono<RoomInfo> info(
            @DestinationVariable String roomId) {
        return roomService.findRoom(roomId);
    }
}
~~~

The client calls the corresponding concrete route, such as rooms.team-a.info. If the application uses a custom route matcher, check how the matcher interprets separators and template variables before publishing the route.

## 4. Distinguishing Route, Payload, and Metadata

An RSocket message can carry both data and metadata. Spring maps them to different parameters:

| Component | Role | How to receive in handler |
|---|---|---|
| Route | Selects the handler | @MessageMapping |
| Data payload | Business content | @Payload or payload parameter |
| Destination variable | Part of a route template | @DestinationVariable |
| Metadata/header | Auxiliary information configured for mapping | @Header or @Headers |

Example of receiving a payload and a header:

~~~java
@MessageMapping("orders.find")
public Mono<OrderView> find(
        @Payload FindOrderRequest request,
        @Header("traceId") String traceId) {

    return orderService.find(request.orderId(), traceId);
}
~~~

A header is only present if the corresponding metadata is sent and configured for Spring to map. If a header is required, check for missing or malformed cases instead of assuming every peer sends all fields.

Do not use client-declared metadata as proof of access rights. Values such as userId, tenantId, or role must be authenticated by the session's security mechanism and authorized at the business layer.

## 5. Request-response: One Request, One Response

With request-response, the method receives one payload and returns at most one result. The return type is typically Mono<Response> or a single value.

~~~java
public record FindOrderRequest(String orderId) {}

public record OrderView(
    String orderId,
    String status
) {}

@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(
            @Payload FindOrderRequest request) {
        return orderService.find(request.orderId());
    }
}
~~~

The client receives it with retrieveMono:

~~~java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

If no data exists, the service can return Mono.empty() if the contract allows an empty response; or emit a business error if the client needs to distinguish "not found". Agree on how results are represented between client and server.

## 6. Fire-and-forget: Receiving a Request Without Returning a Response Payload

Fire-and-forget is used when a client sends an event or command without needing a response payload at the protocol level. The handler typically returns Mono<Void> or void.

~~~java
public record AuditEvent(
    String eventId,
    String action,
    Instant occurredAt
) {}

@Controller
public class AuditController {

    private final AuditService auditService;

    public AuditController(AuditService auditService) {
        this.auditService = auditService;
    }

    @MessageMapping("audit.record")
    public Mono<Void> record(@Payload AuditEvent event) {
        return auditService.append(event);
    }
}
~~~

The client calls:

~~~java
Mono<Void> sent = requester
    .route("audit.record")
    .data(event)
    .send();
~~~

Fire-and-forget does not provide a response payload to confirm that the server persisted the data successfully. Completing Mono<Void> in the handler only reflects server-side processing lifecycle; client send() is not a business acknowledgement that the work was committed. If you need acknowledgement of receipt or processing outcome, use request-response with an acknowledgement DTO.

## 7. Request-stream: One Request, Multiple Responses

Request-stream receives an initial request and then emits multiple response elements. The handler typically receives a DTO and returns Flux<Response>.

~~~java
public record PriceSubscription(String symbol) {}

public record PriceTick(
    String symbol,
    BigDecimal price,
    Instant time
) {}

@Controller
public class PriceController {

    private final PriceService priceService;

    public PriceController(PriceService priceService) {
        this.priceService = priceService;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceTick> watch(
            @Payload PriceSubscription request) {
        return priceService.watch(request.symbol());
    }
}
~~~

The client receives it with retrieveFlux:

~~~java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(PriceTick.class);
~~~

Spring converts Flux elements into response payloads. RSocket uses demand/REQUEST_N to regulate how many elements the responder is allowed to emit. If the client is slow, the responder must respect demand instead of emitting beyond the granted credits.

The handler also needs to respond to cancellation. When the client cancels the subscription, the server-side publisher should stop the data source and release resources such as cursors, listeners, or buffers.

## 8. Request-channel: Both Directions Are Streams

Request-channel allows the client to send multiple requests while the server emits multiple responses. The server side typically receives Flux<Request> and returns Flux<Response>.

~~~java
public record SensorCommand(
    String deviceId,
    String operation
) {}

public record SensorResult(
    String deviceId,
    String status
) {}

@Controller
public class SensorChannelController {

    private final SensorService sensorService;

    public SensorChannelController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensors.channel")
    public Flux<SensorResult> channel(
            @Payload Flux<SensorCommand> commands) {

        return commands.concatMap(
            command -> sensorService.execute(command));
    }
}
~~~

The client sends a publisher and receives a response publisher:

~~~java
Flux<SensorCommand> commands = commandSource();

Flux<SensorResult> results = requester
    .route("sensors.channel")
    .data(commands)
    .retrieveFlux(SensorResult.class);
~~~

In a channel, demand in both directions is managed independently. The client grants demand for the response stream; the server grants demand for the incoming request stream. One side completing its sends does not necessarily terminate the other direction.

Use concatMap when processing order must be preserved. If using flatMap, bound concurrency and clarify whether response order still matters. Do not create unbounded queues or unbounded concurrent tasks.

## 9. How Spring Selects Methods and Converts Parameters

When a message arrives, Spring uses the route to find the mapped method. Then argument resolvers process method parameters based on annotations and data types.

Common parameters:

- @Payload: extracts the data content after it has been decoded by codecs/message converters.
- @DestinationVariable: extracts a value from the route template.
- @Header: extracts a mapped header/metadata entry.
- @Headers: extracts the set of mapped headers into a Map or compatible type.
- Principal: retrieves the identity provided by the security infrastructure if authentication is configured in the application.

If a method has a single simple payload parameter, Spring can infer the payload argument without requiring @Payload in every case. However, using @Payload explicitly makes signatures clearer when there are multiple parameters.

Java types in the method must be compatible with codecs on both sides. If the client sends JSON but the server configures an incompatible MIME type or codec, errors may occur before the method is invoked.

## 10. Return Values Determine the Response

Spring supports single values and reactive publishers. The return type must match the interaction model initiated by the client.

| Return value | Common interpretation |
|---|---|
| An object | One synchronous response |
| Mono<T> | At most one asynchronous response |
| Flux<T> | Multiple responses over time |
| void | No response payload |
| Mono<Void> | Asynchronous processing completion, no response payload |

With publishers, the framework manages the subscription. Do not call subscribe() inside the handler and return void, because doing so detaches the work from the request lifecycle and errors are not properly tied to the interaction.

Do not call block() on the event loop or in the reactive request path. If a blocking API must be used, isolate the task on an appropriate scheduler, set concurrency limits, and configure timeouts.

## 11. Handling Errors with @MessageExceptionHandler

A controller can declare @MessageExceptionHandler to convert exceptions from handlers into structured error responses or messages aligned with the application contract.

~~~java
public record ErrorReply(String code, String message) {}

@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(@Payload FindOrderRequest request) {
        return orderService.find(request.orderId())
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(request.orderId())));
    }

    @MessageExceptionHandler
    public ErrorReply handle(OrderNotFoundException error) {
        return new ErrorReply(
            "ORDER_NOT_FOUND",
            "Order not found");
    }
}
~~~

Exception handlers should avoid returning stack traces, SQL queries, tokens, or internal information. @ControllerAdvice can be used for shared handling if the Spring version and application's message handler configuration support that scope.

An error in request-response usually terminates the current request. An error in request-stream or request-channel can terminate the corresponding stream. If an error on a single element should not terminate the entire stream, convert the error into a failure result DTO inside the pipeline.

## 12. @ConnectMapping for the SETUP Phase

@ConnectMapping is a separate annotation used for messages during the RSocket connection setup phase. It can receive setup metadata/payload to authenticate, initialize connection context, or associate peer information with the session.

~~~java
@Controller
public class ConnectionController {

    @ConnectMapping
    public Mono<Void> onConnect(
            @Payload ClientSetup setup,
            RSocketRequester requester) {
        return connectionService.register(setup, requester);
    }
}
~~~

@ConnectMapping does not replace @MessageMapping. Use @ConnectMapping for setup/connection lifecycle; use @MessageMapping for business message routes after the session is ready. Exact signatures and supported parameters should be verified against the Spring version in use.

## 13. Testing Routes and Controllers

Handler methods can be tested with unit tests using StepVerifier:

~~~java
StepVerifier.create(
        controller.find(new FindOrderRequest("ORD-1001")))
    .expectNextMatches(order ->
        order.orderId().equals("ORD-1001"))
    .verifyComplete();
~~~

Unit tests verify publisher logic, but they do not verify that routes are registered or that payloads are encoded/decoded properly. Integration tests should start a real RSocket server and client to verify:

1. Routes are discovered and registered by Spring.
2. The client calls the right route and receives the expected response type.
3. Request-stream emits multiple elements and respects demand.
4. Request-channel receives an input Flux and returns an output Flux.
5. Fire-and-forget is not mistaken for an acknowledgement.
6. Metadata/headers are mapped correctly.
7. Validation and @MessageExceptionHandler produce appropriate errors.
8. Cancellation stops the stream source and releases resources.
9. The controller is not missing due to component scanning or bean registration.

## 14. Common Configuration Pitfalls

| Symptom | Possible cause | How to check |
|---|---|---|
| Route not found | Controller not scanned or route mismatch | Check bean registration and @MessageMapping string |
| Payload decode error | Incompatible MIME type or codec | Check data MIME type and serializer |
| Handler receives null/missing parameter | Payload/header not sent or mapped incorrectly | Check @Payload, @Header, and metadata |
| Request-stream emits only one element | Handler returns Mono instead of Flux or source completed | Check return type and publisher |
| Channel does not receive request stream | Handler signature does not accept Flux<Request> | Check interaction model and method signature |
| Client thinks FNF was processed successfully | Confusing send completion with business acknowledgement | Use request-response if confirmation is needed |
| Stream keeps running after client leaves | Source does not react to cancellation | Add doOnCancel, cleanup, and cancellable APIs |

## 15. Annotated Controller Design Checklist

- The controller is managed by Spring via component scanning or bean registration.
- Each route has a clear name and does not conflict with others.
- @MessageMapping matches the route sent by the client.
- The handler signature matches request-response, fire-and-forget, request-stream, or request-channel.
- Payload and metadata have compatible MIME types/codecs.
- Dedicated DTOs and input validation are used.
- Access permissions are checked against the principal and actual resources.
- Publishers are returned to the framework; never self-subscribe or block.
- Streams have demand, cancellation, and cleanup policies.
- Errors are mapped safely with stable codes.
- Integration tests confirm routes actually work over RSocket.

## 16. Conclusion

**@Controller** registers a Spring bean capable of handling messages; **@MessageMapping** binds an RSocket route to a specific method. Spring finds the handler by route, decodes payload/metadata into parameters, invokes the method, and converts the return value into a response or stream.

The four interaction models are expressed through method signatures: request-response typically returns Mono<T>, fire-and-forget returns Mono<Void> or void, request-stream returns Flux<T>, and request-channel accepts Flux<Request> and returns Flux<Response>. @ConnectMapping handles the setup phase, separate from business routes.

In implementation, treat routes and DTOs as a contract between client and server, let the framework manage publishers, and design validation, error handling, demand, and cancellation from the start. This provides the foundation for Java applications using Spring RSocket to handle asynchronous and real-time communication in a structured, testable, and operable way.

References:
- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework Reference – Annotated Controllers](https://docs.spring.io/spring-framework/reference/rsocket-annotated-controllers.html)
- [Spring Framework Javadoc – MessageMapping](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/MessageMapping.html)
