# Sending Route and Data with route(...) and data(...)

In Spring RSocket, **RSocketRequester** is the client-side API for creating and sending interactions to a server. The two calls **route(...)** and **data(...)** form the beginning of the fluent API: route identifies the target handler through routing metadata; data supplies the payload content that the server will receive and decode.

These two parts have distinct roles. A route is not an HTTP URL and does not by default carry all business data. Data does not select the handler on its own; it is the content sent to the specified route. After constructing the request, the client chooses how to terminate the interaction using **retrieveMono()**, **retrieveFlux()**, or **send()** depending on the interaction model.

## 1. RSocketRequester and RequestSpec

RSocketRequester provides a convenient API to send requests without manually constructing frames or hand-encoding routing metadata. Calling route(...) returns a RequestSpec to continue configuring the message content.

A typical chain of operations:

~~~java
Mono<OrderView> result = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

Each step can be understood as:

1. **requester** represents an established RSocket connection/session.
2. **route("orders.find")** selects the route the server uses to locate a handler.
3. **data(...)** supplies the data payload of the request.
4. **retrieveMono(OrderView.class)** declares that the client expects a single response decoded into OrderView.

RequestSpec is an object describing the request. Calling route(...) and data(...) does not immediately send data. Sending occurs when the final publisher is subscribed to; in the example above, that is the Mono returned by retrieveMono(...).

This aligns with the reactive model: creating a publisher does not equate to immediate execution. If the publisher is not subscribed to, the request will not be sent.

## 2. route(...) Identifies the Target Handler

route(...) attaches the route name to the message's routing metadata. The server uses this value to map to the corresponding @MessageMapping method.

Server example:

~~~java
@Controller
public class OrderController {

    @MessageMapping("orders.find")
    public Mono<OrderView> find(
            @Payload FindOrderRequest request) {
        return orderService.find(request.orderId());
    }
}
~~~

Client calling the matching route:

~~~java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

The route name on the client must match the mapping on the server. If the server registers orders.find but the client sends order.find, Spring will not find a matching handler and the interaction will terminate with an error.

An RSocket route is a logical identifier in routing metadata, not an HTTP path. Calling the route orders.find does not create a REST endpoint /orders/find and does not depend on an HTTP controller.

### Route Naming Conventions

Routes should be named by business domain and action:

- orders.find
- orders.create
- prices.watch
- telemetry.subscribe
- devices.commands

Routes should be stable, readable, and managed as part of the API contract. When renaming a route, update both client and server or maintain the old route during a transition period.

## 3. Route Templates and Route Variables

RSocketRequester supports passing route variables when the route is declared as a template. Example:

~~~java
Mono<DeviceView> device = requester
    .route("devices.{deviceId}.details", deviceId)
    .data(new DeviceDetailsQuery(false))
    .retrieveMono(DeviceView.class);
~~~

The server can receive variables from the route using @DestinationVariable:

~~~java
@Controller
public class DeviceController {

    @MessageMapping("devices.{deviceId}.details")
    public Mono<DeviceView> details(
            @DestinationVariable String deviceId,
            @Payload DeviceDetailsQuery query) {
        return deviceService.details(deviceId, query);
    }
}
~~~

Route variables are part of the route, not the data payload. They are useful when part of a resource identifier belongs in the route, while the request body carries other query parameters.

For instance, deviceId selects the device; query can choose whether to retrieve the latest telemetry. Do not put complex business objects into the route. Keep routes short and manageable, while structured content belongs in the data DTO.

Template syntax and route delimiter rules depend on the configured RouteMatcher. Client and server must use the same convention, especially when a route variable value contains delimiter characters or characters requiring encoding.

## 4. data(...) Supplies the Data Payload

data(...) sets the data content of the RSocket payload. The value can be a DTO, string, byte array, or another type supported by the codecs in RSocketStrategies.

Example with a DTO:

~~~java
public record FindOrderRequest(
    String orderId,
    boolean includeLines
) {}

Mono<OrderView> response = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001", true))
    .retrieveMono(OrderView.class);
~~~

Spring uses an appropriate encoder/codec to convert the object into bytes. On the server side, the message converter/decoder converts bytes back into the handler parameter's type.

Therefore, client and server must agree on:

- The data type and schema of the DTO.
- The data MIME type.
- Codecs capable of encoding/decoding that type.
- Compatibility rules when the schema changes.

Do not assume every Java object is automatically serializable. If codecs do not support the data type or the two sides configure incompatible MIME types, the request may fail during encoding or decoding.

### Sending Specific Data Types

For simple data, String or byte[] can be sent if both sides' contract agrees. For business requests, DTOs are typically easier to evolve and validate:

~~~java
public record CreateOrderRequest(
    String customerId,
    List<OrderLineRequest> items
) {}

public record OrderLineRequest(
    String sku,
    int quantity
) {}
~~~

DTOs clearly define required fields, data types, and validation. Do not directly pass database entities containing internal relationships or administrative fields not intended for the client.

## 5. Distinguishing Route, Data, and Metadata

An RSocket payload can contain data and metadata. Route is one kind of metadata serving routing; applications can also send custom metadata for tracing, tenant context, or auxiliary contract information.

| Component | Purpose | Client-side API |
|---|---|---|
| Route | Select handler | route(...) |
| Data | Business content | data(...) |
| Custom metadata | Auxiliary info | metadata(value, mimeType) |
| Response | Returned data | retrieveMono(...) / retrieveFlux(...) |
| No response payload | Fire-and-forget send | send() |

Example of sending data and custom metadata:

~~~java
Mono<OrderView> response = requester
    .route("orders.find")
    .metadata(
        new TraceMetadata("trace-8f31"),
        MimeType.valueOf("message/x.example-trace.v1")
    )
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

Custom metadata requires its own MIME type and a matching codec/metadata encoder. This example assumes the connection uses composite metadata (the default for Spring RSocketRequester), because composite metadata allows the route and multiple metadata entries with distinct MIME types to coexist. The server must know how to read the corresponding metadata. You cannot send an arbitrary metadata object without registering an encode/decode mechanism for it.

Do not put self-declared access tokens, roles, or tenant IDs from the client into metadata and treat them as authenticated identity. Security information must be authenticated via the session's security mechanism and authorized on the server.

## 6. Configuring Data MIME Type and Codecs

The MIME type describes the format of data or metadata. Both peers must be compatible in how they interpret received bytes.

The data MIME type is chosen at the connection level. With Spring Boot, you can inject an auto-configured RSocketRequester.Builder with matching codecs. Example of a service creating a TCP requester:

~~~java
@Service
public class OrderClient {

    private final RSocketRequester requester;

    public OrderClient(RSocketRequester.Builder builder) {
        this.requester = builder.tcp("localhost", 7000);
    }
}
~~~

In Spring Boot, the builder is auto-configured with application codecs. The builder is a prototype bean because it holds configuration state; each place needing a requester with a different setup should receive its own builder. Calling tcp(...) creates a requester but does not open a socket immediately. The shared connection is established when the first request is sent.

RSocketStrategies manages the encoders and decoders used to convert data/metadata. If you have custom DTOs or proprietary formats, register the corresponding codecs on both sides.

If creating RSocketStrategies manually without Spring Boot configuration, note that the basic codecs from spring-core only support String, byte[], and ByteBuffer. To send JSON DTOs, you must add JSON encoders/decoders, typically from spring-web. Spring Boot auto-configures RSocketRequester.Builder with the configured application codecs.

If not using Spring Boot auto-configuration, provide RSocketStrategies with appropriate encoders/decoders and configure dataMimeType(...) on the Builder before creating the requester. Example of configuring JSON MIME type at the connection level:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .rsocketStrategies(jsonStrategies)
    .tcp("localhost", 7000);
~~~

The connection-level MIME type applies to the data of requests on that connection. Setting dataMimeType(...) does not automatically create new codecs; the corresponding encoder/decoder must still be registered in RSocketStrategies. There is no data(Object, MimeType) overload in the current RequestSpec to change the MIME type per individual payload.

## 7. retrieveMono(...) Receives a Single Response

After configuring route and data, use retrieveMono(...) when the interaction returns at most one response.

~~~java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
~~~

The returned publisher can:

- Emit one OrderView and then complete.
- Complete without emitting a value when the client uses Mono<Void> and only needs to wait for the interaction to finish.
- Emit an error if the server returns ERROR or an encode/decode/transport error occurs.

For business outcomes that need clear distinction, such as an order not found, return a standardized error or a result DTO like OrderLookupResult with a FOUND/NOT_FOUND status. Avoid using an ambiguous empty Mono if the client needs to know the lookup result.

For complex generic types, use ParameterizedTypeReference to preserve type information at runtime:

~~~java
ParameterizedTypeReference<ApiResponse<OrderView>> type =
    new ParameterizedTypeReference<>() {};

Mono<ApiResponse<OrderView>> result = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(type);
~~~

If using Class<T> for a generic type affected by type erasure, the decoder may not know the element type inside a collection or wrapper. ParameterizedTypeReference passes a fuller type description.

If the route does not need a data payload, you can omit the data(...) step:

~~~java
Mono<AirportLocation> location = requester
    .route("find.radar.EWR")
    .retrieveMono(AirportLocation.class);
~~~

## 8. retrieveFlux(...) Receives a Response Stream

Use retrieveFlux(...) when the server returns multiple response payloads over time:

~~~java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(PriceTick.class);
~~~

Each response payload is decoded into a PriceTick. The client can apply Reactor operators to filter, transform, or limit the observation window.

~~~java
Flux<PriceTick> recentTicks = requester
    .route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(PriceTick.class)
    .filter(tick -> tick.price().signum() > 0)
    .take(Duration.ofMinutes(1));
~~~

Request-stream uses flow control. The consumer requests demand; the responder may only emit within the granted credit. Downstream operators and internal queues still need proper configuration to prevent backlog accumulation.

When a subscriber cancels the Flux, cancellation is propagated to the active RSocket interaction. Ensure the server side can stop the data source and release resources.

## 9. send() for Fire-and-Forget

When the client does not need a response payload, use send():

~~~java
Mono<Void> sent = requester
    .route("audit.record")
    .data(new AuditEvent(
        "EVT-1001",
        "ORDER_VIEWED",
        Instant.now()
    ))
    .send();
~~~

send() returns Mono<Void> to represent the send operation in the requester API. It is not a business response from the server and does not prove that the server has committed the data.

If you need confirmation that the server has received or successfully processed the request, design a request-response route that returns an acknowledgement:

~~~java
Mono<Accepted> accepted = requester
    .route("jobs.submit")
    .data(new SubmitJobRequest("JOB-1"))
    .retrieveMono(Accepted.class);
~~~

For commands with side effects, use an idempotency key or event ID to prevent duplicate processing when the client retries after a timeout or disconnect.

## 10. data(Publisher, elementType) for Request-Channel

Request-channel allows the client to send a stream of requests and receive a stream of responses. In RSocketRequester, data(...) has an overload taking a Publisher and the element type so the codec knows how to encode each element. The data(Object) API also accepts a Publisher; the overload with an element type allows the encoder to be looked up once up front rather than inspecting the type and finding an encoder for every single value.

~~~java
Flux<Command> commands = commandSource();

Flux<CommandResult> results = requester
    .route("devices.commands")
    .data(commands, Command.class)
    .retrieveFlux(CommandResult.class);
~~~

The server receives Flux<Command> and returns Flux<CommandResult>. The two directions have independent demand: the client throttles the responses it receives; the server throttles the requests it consumes. Spring infers the interaction model from input and output cardinality: a single input value with a Flux response is request-stream; a multi-value Publisher input with a Flux response is request-channel.

For generic element types, use the corresponding ParameterizedTypeReference if supported by the overload in the Spring version in use.

Do not treat the input Publisher as a single object. When passing a multi-value Publisher, choose the overload with the element type to avoid repeated encoder lookups and give the request-channel a clear type contract.

## 11. When the Request Is Sent and Subscription

The RSocketRequester API is built on Reactor. Publishers are created lazily; network operations begin when the publisher is subscribed to.

Example:

~~~java
Mono<OrderView> request = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);

// Request is not sent yet without a subscription.
request.subscribe(
    order -> log.info("Order: {}", order),
    error -> log.error("Request failed", error)
);
~~~

In a Spring WebFlux application or reactive service, calling subscribe() manually is usually unnecessary. Return the publisher to the framework or compose it into the existing pipeline:

~~~java
public Mono<OrderView> find(String orderId) {
    return requester
        .route("orders.find")
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class);
}
~~~

Subscribing inside a service typically detaches the request from the caller's lifecycle, making errors, cancellation, and results harder to manage. Only call subscribe at an application boundary when you truly need to launch an independent background task with an explicit lifecycle policy.

## 12. Validation and Payload Limits Before Sending

route(...) and data(...) do not automatically validate the business validity of DTOs. The client should validate input data before sending to avoid malformed or oversized requests; the server must still validate again because the client is not a trust boundary.

Example of simple validation before sending:

~~~java
Mono<OrderView> findOrder(String orderId) {
    if (orderId == null || orderId.isBlank()) {
        return Mono.error(
            new IllegalArgumentException("orderId is required"));
    }

    if (orderId.length() > 40) {
        return Mono.error(
            new IllegalArgumentException("orderId is too long"));
    }

    return requester
        .route("orders.find")
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class);
}
~~~

Client-side limits help detect errors early. The server still needs to validate schema, byte size, access permissions, and business rules. In particular, @Size on a String usually limits characters per the validator rather than UTF-8 bytes; if the contract specifies bytes, validate byte length separately.

## 13. Handling Errors When Route or Data Is Incorrect

Common errors can occur at multiple stages:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Handler not found | Wrong route or server has not registered mapping | Match route(...) against @MessageMapping |
| Decode error | Incompatible MIME type or codec | Check dataMimeType and RSocketStrategies |
| Missing handler argument | DTO missing field or payload violates schema | Check DTO and validation |
| Metadata unreadable | Mismatched MIME type or metadata encoder | Check metadata(...) and server-side decoder |
| Request does not run | Publisher not subscribed to | Check pipeline and subscription point |
| Client thinks FNF succeeded | Confusing send completion with business acknowledgement | Use request-response if confirmation is needed |
| Stream cancelled | Timeout or subscriber cancellation | Check doOnCancel and timeout |

Error handling should distinguish routing errors, decoding errors, business errors, and transport errors. Do not collapse everything into a single generic message because that hinders diagnosis and causes retries on the wrong error types.

## 14. Testing Route and Data

The publisher produced by a requester can be tested with StepVerifier given an appropriate mock/fake requester. However, to verify that routing metadata and serialization actually work, write integration tests with a real RSocket server/client.

Cases to verify:

1. Client sends the right route and server invokes the right handler.
2. Wrong route results in a mapping-not-found error.
3. DTO is encoded/decoded properly according to the MIME type.
4. Data with missing fields or wrong types is rejected by validation.
5. Custom metadata is encoded and read properly.
6. retrieveMono receives a single response of the expected type.
7. retrieveFlux receives multiple responses and respects demand.
8. send() is not mistaken for a business acknowledgement.
9. data(Publisher, elementType) sends a channel with the proper element type.
10. Cancellation or timeout propagates down the stream.

Example of testing the returned publisher:

~~~java
StepVerifier.create(
        requester.route("orders.find")
            .data(new FindOrderRequest("ORD-1001"))
            .retrieveMono(OrderView.class))
    .expectNextMatches(order ->
        order.orderId().equals("ORD-1001"))
    .verifyComplete();
~~~

This test is only complete when the requester is connected to a test server or replaced by a suitable test fixture. Integration testing over a real transport catches mapping, MIME type, and codec issues that isolated unit tests cannot cover.

## 15. Checklist When Using route(...) and data(...)

- Route matches @MessageMapping on the server.
- Route is treated as routing metadata, not confused with an HTTP URL.
- Route carries only routing info; business DTOs reside in data.
- Data type is supported by codecs on both sides.
- Data MIME type is compatible with serializer/deserializer.
- Custom metadata uses metadata(...) and an appropriate MIME type.
- Request-response uses retrieveMono(...).
- Request-stream uses retrieveFlux(...).
- Fire-and-forget uses send() and does not assume acknowledgement.
- Request-channel passes Publisher with an explicit element type.
- Publisher is subscribed to at the proper reactive boundary.
- Client validates early; server re-validates and checks permissions.
- Proper timeout, cancellation, and error handling are in place.
- Integration tests verify route, payload, and codecs over a real connection.

## 16. Conclusion

route(...) identifies the target handler using routing metadata; data(...) supplies the data payload converted into bytes by codecs. Custom metadata is sent separately via metadata(...). After configuring RequestSpec, the client selects retrieveMono(...) for a single response, retrieveFlux(...) for a stream, or send() for fire-and-forget.

For request-channel, data(...) accepts a Publisher and element type to send multiple request payloads while the client receives a response stream. Because RSocketRequester operates reactively, a request is only sent when the publisher is subscribed to. Treat routes, DTOs, MIME types, and codecs as a unified contract between both peers, and verify validation, timeouts, cancellation, and errors so realtime interactions operate reliably.

References:
- [Spring Framework Reference – RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html#rsocket-requester)
- [Spring Framework Javadoc – RSocketRequester](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
