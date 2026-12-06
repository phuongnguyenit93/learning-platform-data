# Receiving Data with @Payload and DTO Parameters

In Spring RSocket, a method annotated with `@MessageMapping` can directly receive the data portion of a request through a `@Payload` parameter. This parameter can be a simple type like `String`, `byte[]`, or a Java DTO such as `CreateOrderRequest`. Spring uses encoders/decoders in `RSocketStrategies` to convert the payload bytes into the parameter type declared by the handler.

This allows the handler to focus on business data rather than manually reading bytes. For binding to work properly, client and server must agree on the data MIME type and have codecs that support the corresponding data types. The request route and metadata remain separate components; they do not automatically become properties of the DTO.

## 1. `@Payload` Receives the Data Part of an RSocket Message

An RSocket `Payload` has two main regions:

- **Data**: the primary content the application wants to process, such as strings, JSON, or binary data.
- **Metadata**: supplemental information such as route, tracing, or authentication details.

In Spring Messaging, `@Payload` marks a method parameter to be bound from the data portion. Example:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class GreetingController {

    @MessageMapping("greeting")
    public Mono<String> greet(@Payload String name) {
        return Mono.just("Hello " + name);
    }
}
```

When the client sends string data, Spring decodes the data into a `String` and passes it to `greet`. `@Payload` clarifies the source of the parameter's data. For handlers with multiple parameters, explicitly mark which parameter is the body, which is a header, and which is a route variable.

Do not confuse `@Payload` with `@RequestBody` from Spring MVC/WebFlux. RSocket does not receive HTTP request bodies the way HTTP controllers do; the handler method receives an RSocket message and the data portion of that message.

## 2. Receiving DTOs Instead of Parsing Strings Manually

For multi-field data, define a DTO representing the request contract. For example, an order creation request:

```java
public record CreateOrderRequest(
    String customerId,
    int quantity,
    String note
) {}
```

The handler receives the DTO with `@Payload`:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    public Mono<OrderView> create(
            @Payload CreateOrderRequest request) {
        return orderService.create(request);
    }
}
```

When a request arrives on the `orders.create` route, Spring selects the handler by route, decodes the data into `CreateOrderRequest`, and invokes the method. The handler does not need to read raw JSON or call `ObjectMapper` directly when codecs are configured.

DTOs should describe only the data that the client is allowed to send. Do not use database entities directly as request DTOs because entities may contain internal fields, server-managed states, or relationships that should not be accepted from clients.

## 3. Data MIME Type and Codecs Determine DTO Conversion

RSocket transmits data as bytes. The data MIME type is declared during `SETUP`; codecs use that information to choose how to encode/decode. For example:

| Data MIME type | Content | Typical Java types |
|---|---|---|
| `text/plain` | UTF-8 text | `String` |
| `application/json` | JSON | DTO, record, map, or collection |
| Custom binary MIME type | Bytes according to an agreed schema | `byte[]`, `ByteBuffer`, or codec-supported types |

With Spring Boot, the RSocket starter integrates Spring's codec system. When using JSON DTOs, ensure Jackson JSON encoders/decoders are present in `RSocketStrategies` and the client declares the appropriate data MIME type. In the example below, the client sets the MIME type to JSON:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;

Mono<OrderView> response = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .tcp("localhost", 7000)
    .flatMap(requester -> requester
        .route("orders.create")
        .data(new CreateOrderRequest("customer-01", 2, "Deliver in the afternoon"))
        .retrieveMono(OrderView.class));
```

The client encodes the DTO into JSON bytes; the server decodes the bytes into the handler's DTO parameter. The response is also encoded/decoded according to the agreed codec and data MIME type.

If the application needs a custom codec, encoders/decoders can be registered in `RSocketStrategies`. For instance, when using a custom binary format, both client and server must have compatible codecs. Simply declaring a MIME type without a corresponding decoder is not enough for Spring to construct the DTO.

## 4. Complete Request-Response Example with DTOs

Declare the request and response:

```java
public record CreateOrderRequest(
    String customerId,
    int quantity,
    String note
) {}

public record OrderView(
    String orderId,
    String status,
    int quantity
) {}
```

Server-side handler:

```java
@Controller
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    public Mono<OrderView> create(
            @Payload CreateOrderRequest request) {
        return orderService.create(request);
    }
}
```

Client sends the DTO and receives the response DTO:

```java
Mono<OrderView> created = requester
    .route("orders.create")
    .data(new CreateOrderRequest("customer-01", 2, "Deliver in the afternoon"))
    .retrieveMono(OrderView.class);
```

With `request-response`, the handler typically returns a `Mono<OrderView>`. Spring subscribes and converts the reactive result into a response payload following the RSocket lifecycle. The client specifies `OrderView.class` to decode the response payload into the expected type.

## 5. Receiving DTOs with Validation

DTOs are the boundary for data entering the server from clients, so data must be validated before calling business services. Jakarta Bean Validation can be used with `@Valid` and constraints:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @Positive int quantity,
    String note
) {}
```

Annotate the parameter with `@Valid`:

```java
import jakarta.validation.Valid;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import reactor.core.publisher.Mono;

@MessageMapping("orders.create")
public Mono<OrderView> create(
        @Valid @Payload CreateOrderRequest request) {
    return orderService.create(request);
}
```

To use validation constraints in Spring Boot, add the validation dependency if the project does not already have it:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-validation")
```

`@NotBlank` requires `customerId` to have non-whitespace content; `@Positive` requires `quantity` to be greater than 0. Validation must be enabled and configured in the application. When data is invalid, Spring raises a validation error; map that error into an error contract the client can understand, rather than letting the client depend on stack traces or internal exception messages.

Structural validation does not replace business checks. For example, `quantity` might be a positive number yet still exceed inventory limits. Such conditions must be checked in the business service.

## 6. Distinguishing DTO Payload from Route and Metadata

An RSocket request can simultaneously carry route, data, and metadata. Each serves a distinct purpose:

| Component | Example | How to receive in handler |
|---|---|---|
| Route | `orders.create` | Select method via `@MessageMapping` |
| Data payload | `customerId`, `quantity`, `note` | `@Payload CreateOrderRequest` |
| Route variable | `orderId` in route pattern | `@DestinationVariable` |
| Metadata/header | correlation ID, tenant context, or extracted info | `@Header` |

Example of route variable and DTO appearing together in a handler:

```java
@MessageMapping("orders.{orderId}.notes.add")
public Mono<OrderView> addNote(
        @DestinationVariable String orderId,
        @Payload AddOrderNoteRequest request) {
    return orderService.addNote(orderId, request.note());
}
```

In this example, `orderId` comes from the route; the note content comes from the data payload. There is no need to duplicate `orderId` inside the DTO if the route is already the identifier source for the operation and the contract does not require that field.

If custom metadata needs to be received via `@Header`, the metadata must be sent in the proper format and mapped by `MetadataExtractor` into Spring Message headers. `@Payload` does not automatically decode metadata or extract the route.

## 7. Receiving a DTO and Header in the Same Method

A handler can receive both a DTO and extracted metadata:

```java
@MessageMapping("orders.find")
public Mono<OrderView> find(
        @Payload FindOrderRequest request,
        @Header("correlationId") String correlationId) {

    return orderService.find(request.orderId())
        .doOnEach(signal -> log.debug(
            "orders.find correlationId={}", correlationId));
}
```

`FindOrderRequest` is decoded from data. `correlationId` comes from metadata mapped to headers. For this example to work, configure `RSocketStrategies`/`MetadataExtractor` on the server to extract the corresponding metadata MIME type into the `correlationId` key, and have the client send that metadata type.

Do not place tokens, secrets, or sensitive information into the DTO just because the handler already receives a payload. Authentication data should go through security mechanisms and separately verified metadata; the server must not trust self-declared fields like `role`, `isAdmin`, or `tenantId` from the client.

## 8. Receiving Data in Request-Stream and Request-Channel

`@Payload` is not limited to a single object. With request-stream, the client sends one initial payload and the handler can return a `Flux` of results:

```java
@MessageMapping("orders.search")
public Flux<OrderView> search(@Payload OrderSearchRequest request) {
    return orderService.search(request.status(), request.customerId());
}
```

With request-channel, the input is a stream of DTOs. The handler receives `Flux<ClientEvent>` and can return a stream of acknowledgements:

```java
@MessageMapping("events.ingest")
public Flux<EventAck> ingest(@Payload Flux<ClientEvent> events) {
    return events.concatMap(event -> eventService.accept(event)
        .map(result -> new EventAck(event.eventId(), result.status())));
}
```

`concatMap` processes each event sequentially and moves to the next event only after the inner publisher completes. If higher throughput is needed and parallel processing is acceptable, `flatMap` with bounded concurrency can be chosen. Operator choice must reflect ordering requirements and service load.

The client can send a channel using `RSocketRequester`:

```java
Flux<EventAck> acknowledgements = requester
    .route("events.ingest")
    .data(Flux.just(
        new ClientEvent("evt-1", "connected"),
        new ClientEvent("evt-2", "typing")
    ), ClientEvent.class)
    .retrieveFlux(EventAck.class);
```

With stream/channel, an error can terminate the entire interaction. If each DTO can be processed independently and the stream needs to continue after a single item fails, represent each item's outcome with a response envelope containing status/error fields.

## 9. Handling Invalid Payloads and Decode Errors

Not all errors originate inside handler logic. Some errors occur before the method is even invoked:

- Unsupported data MIME type.
- Malformed JSON or data that cannot be converted to the DTO.
- Incompatible field types for required fields, such as sending a string for a numeric field.
- Empty payload when the handler requires a DTO.
- Malformed metadata or a route that does not match any handler.

Decode errors can arise before the handler is called, so you cannot rely on a `try/catch` inside the DTO handler method to catch all of them. Check MIME types and codecs, configure centralized error handling appropriate to your Spring version, and do not expose internal parser details to clients.

For business errors raised inside the handler, `@MessageExceptionHandler` can be used to map exceptions to structured error payloads:

```java
public record ApiError(String code, String message) {}

@MessageExceptionHandler(OrderNotFoundException.class)
public ApiError handleNotFound(OrderNotFoundException ex) {
    return new ApiError("ORDER_NOT_FOUND", "Order not found");
}
```

Clients should handle stable error codes like `ORDER_NOT_FOUND`, rather than parsing exception strings or stack traces.

## 10. Testing DTO Binding

At least three things should be verified: the route calls the right handler, the data is decoded into the right DTO, and the returned result has the expected type. `RSocketRequester` can be used in integration tests with `StepVerifier` to assert reactive results:

```java
StepVerifier.create(
        requester.route("orders.create")
            .data(new CreateOrderRequest("customer-01", 2, "test"))
            .retrieveMono(OrderView.class)
    )
    .assertNext(order -> {
        assertThat(order.status()).isEqualTo("CREATED");
        assertThat(order.quantity()).isEqualTo(2);
    })
    .verifyComplete();
```

Beyond valid cases, test malformed JSON, missing required fields, values violating validation, mismatched MIME types, and missing metadata. For request-channel, test processing order, behavior when an event errors, and whether the stream completes or errors according to contract.

## 11. Common Mistakes When Using @Payload and DTOs

| Symptom | Common cause | How to fix |
|---|---|---|
| Handler is not called | Route does not match `@MessageMapping` | Check routing metadata and route name |
| DTO cannot be decoded | Incompatible MIME type or codec | Align data MIME type and register encoder/decoder |
| DTO receives null or default values | JSON field name/property mismatch or Jackson configuration | Check JSON, record components, and Jackson configuration |
| `@Header` has no value | Metadata has not been extracted into message headers | Configure `MetadataExtractor` and metadata MIME type |
| Validation does not run | Missing validation starter or validation not enabled | Add `spring-boot-starter-validation` and `@Valid` |
| Large payload causes error | Exceeds inbound payload limit or codec limit | Check max inbound payload and consider streaming/chunking at application level |
| Client gets decode error | Data does not match DTO schema | Check schema version and request contract |

When debugging, inspect in order: connection/SETUP, route metadata, data MIME type, codec, JSON/schema, validation, and then service logic. This helps pinpoint whether the error occurs before or after Spring invokes the handler.

## 12. Checklist for Designing DTO-Receiving Handlers

- [ ] Method has `@MessageMapping` with a clear route.
- [ ] Data parameter is marked with `@Payload` to clarify the data source.
- [ ] DTO contains only fields the client is permitted to send.
- [ ] Client and server agree on the data MIME type.
- [ ] `RSocketStrategies` includes encoders/decoders supporting the DTO type.
- [ ] Use `@Valid` and Jakarta Validation for input data requiring structural checks.
- [ ] Route variables, metadata/headers, and data payloads are handled separately.
- [ ] Do not trust self-declared authorization or tenant fields from the client.
- [ ] Decode, validation, and business errors have appropriate response handling.
- [ ] Integration tests exist for valid requests, malformed payloads, and validation errors.

`@Payload` lets Spring convert the data portion of an RSocket message into Java parameters that handlers can use directly. DTOs establish a clear request contract that is easy to test and evolve across versions. When data MIME types, codecs, and metadata are properly configured, the same binding approach works across request-response, request-stream, and request-channel while maintaining a clean boundary between business data, routes, and connection context.
