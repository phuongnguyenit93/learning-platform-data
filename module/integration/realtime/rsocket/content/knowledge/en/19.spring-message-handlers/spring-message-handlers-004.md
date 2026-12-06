# Reading Route Variables with `@DestinationVariable`

In Spring RSocket, a route identifies the handler that will receive an interaction. A route can contain variables enclosed in curly braces, such as `orders.{orderId}.events`. The `@DestinationVariable` annotation allows a handler to capture the values of these variables as strongly typed Java parameters.

Route variables are useful when an interaction targets a specific resource or group of data: an order ID, device ID, tenant, or user. They reside in the RSocket routing metadata, separate from the data portion containing business content and other custom metadata.

## 1. Route Templates and Route Variables

In Spring Messaging, `@MessageMapping` declares the destination pattern that a handler processes. With RSocket, the route value is transmitted in the request's routing metadata. A route pattern can contain fixed parts and variables:

```java
@Controller
public class OrderController {

    @MessageMapping("orders.{orderId}.summary")
    public Mono<OrderSummary> summary(
            @DestinationVariable("orderId") UUID orderId) {
        return orderService.findSummary(orderId);
    }
}
```

In the pattern above:

- `orders` is a fixed part of the route.
- `{orderId}` is a route variable.
- `summary` is the final fixed part.
- `@DestinationVariable("orderId")` instructs Spring to extract the value matched by `{orderId}` and pass it into the `UUID` parameter.

Route templates allow a single handler to serve many different values. Instead of creating a separate handler for each order, the same mapping can handle `orders.100.summary`, `orders.200.summary`, and other valid routes.

## 2. Sending Route Variables from RSocketRequester

On the requester side, use `RSocketRequester.route(...)` to select the route. Variable values are passed in the order they appear in the template:

```java
Mono<OrderSummary> summary = requester
    .route("orders.{orderId}.summary", orderId)
    .data(new SummaryOptions(true))
    .retrieveMono(OrderSummary.class);
```

`route(...)` creates the routing metadata for the request. `data(...)` provides the business payload; `retrieveMono(...)` indicates that the caller expects at most one response. Spring handles route formatting and metadata encoding, so the application does not need to manually build Composite Metadata just to pass route variables.

If the route has multiple variables, pass the values in the exact order:

```java
Flux<DeviceEvent> events = requester
    .route("tenants.{tenantId}.devices.{deviceId}.events",
        tenantId, deviceId)
    .data(new EventFilter("temperature"))
    .retrieveFlux(DeviceEvent.class);
```

The template has two variables, so `tenantId` is the first value and `deviceId` is the second. Keeping this order consistent between the template and the arguments prevents routing to the wrong resource.

## 3. Binding Route Variables in the Handler

`@DestinationVariable` resides in the `org.springframework.messaging.handler.annotation` package. You can declare the variable name explicitly:

```java
import org.springframework.messaging.handler.annotation.DestinationVariable;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.{deviceId}.status")
    public Mono<DeviceStatus> status(
            @DestinationVariable("deviceId") UUID deviceId) {
        return deviceService.getStatus(deviceId);
    }
}
```

When a request arrives with the route `devices.8a2...status`, Spring finds the handler with the matching pattern, extracts the portion matching `{deviceId}`, and binds it to the parameter. If conversion to `UUID` succeeds, the handler receives a `UUID` without having to split the route string manually.

The name in the annotation must match the variable name in the template. For example, `{deviceId}` pairs with `@DestinationVariable("deviceId")`. If the names do not match, Spring cannot retrieve the matched value.

### Can the Name in the Annotation Be Omitted?

You can write `@DestinationVariable UUID deviceId` when Spring can discover Java parameter names from compilation metadata. However, parameter names may not be preserved if the project is not compiled with the option to retain parameter names. Specifying the name explicitly in the annotation makes the mapping more stable and readable:

```java
public Mono<DeviceStatus> status(
        @DestinationVariable("deviceId") UUID id) {
    return deviceService.getStatus(id);
}
```

The Java parameter name can be `id`; the value in the annotation must still be `deviceId` to match the route template.

## 4. Typed Route Variables

Values in a route are transmitted in metadata as string routing data. Spring uses its parameter conversion mechanism to bind them into the Java type declared by the handler, provided a matching converter exists.

Commonly used types:

| Parameter type | Example route value | Notes |
|---|---|---|
| `String` | `devices.sensor-17.status` | Suitable for string-based identifiers. |
| `Long` or `long` | `orders.1024.summary` | Value must be convertible to a long integer. |
| `Integer` or `int` | `zones.12.readings` | Suitable for numeric IDs within `int` range. |
| `UUID` | `users.550e8400-e29b-41d4-a716-446655440000.profile` | Value must be in valid UUID format. |
| `Enum` | `devices.sensor-17.mode.AUTO` | Requires a converter/format compatible with how enums are represented in the route. |

Example with multiple types:

```java
@MessageMapping("tenants.{tenantId}.orders.{orderId}")
public Mono<Order> getOrder(
        @DestinationVariable("tenantId") UUID tenantId,
        @DestinationVariable("orderId") long orderId) {
    return orderService.find(tenantId, orderId);
}
```

If the route contains `tenants.not-a-uuid.orders.abc`, conversion may fail before the method is invoked. Clearly define the route format that the requester must send and handle conversion errors at the message-handling boundary.

For custom domain types, register a `Converter<String, T>` or `ConverterFactory` in the application's conversion service. Avoid manually parsing the same kind of identifier across multiple handlers.

## 5. Combining Route Variables with Payloads

Route variables and payloads serve two different purposes:

- Route variables select the destination or resource that the request targets.
- Payloads carry the business content to be processed at that destination.

For example, a client requests a list of events for a device starting from a point in time:

```java
Flux<DeviceEvent> events = requester
    .route("devices.{deviceId}.events", deviceId)
    .data(new EventQuery(from, to, 100))
    .retrieveFlux(DeviceEvent.class);
```

The handler receives the two separate data sources:

```java
@MessageMapping("devices.{deviceId}.events")
public Flux<DeviceEvent> events(
        @DestinationVariable("deviceId") UUID deviceId,
        EventQuery query) {
    return eventService.findEvents(deviceId, query);
}
```

`deviceId` comes from the route; `EventQuery` comes from the data payload and is converted by Spring through a message codec. There is no need to repeat `deviceId` in the body when the route is already the primary identifier source for the request, unless the business contract requires checking that the two values match.

## 6. Multiple Route Variables in One Handler

A route can contain multiple variables in different positions. Each variable is bound by its own `@DestinationVariable` parameter:

```java
@MessageMapping("tenants.{tenantId}.devices.{deviceId}.commands")
public Mono<CommandResult> sendCommand(
        @DestinationVariable("tenantId") UUID tenantId,
        @DestinationVariable("deviceId") UUID deviceId,
        DeviceCommand command) {

    return deviceService.sendCommand(tenantId, deviceId, command);
}
```

Corresponding requester:

```java
Mono<CommandResult> result = requester
    .route("tenants.{tenantId}.devices.{deviceId}.commands",
        tenantId, deviceId)
    .data(new DeviceCommand("reboot"))
    .retrieveMono(CommandResult.class);
```

Keep route templates in a shared location if the client and server are in the same project or share an API contract. This reduces mistakes such as wrong variable names, swapped parameter orders, or route typos during refactoring.

## 7. Using Route Variables with RSocket Interaction Models

`@DestinationVariable` is solely responsible for binding variables from the route; it does not restrict a handler to a specific interaction model. The handler's return type represents the response:

| Handler type | Typical interaction | Example |
|---|---|---|
| `Mono<T>` | Request-response | Fetch the status of a device. |
| `Flux<T>` | Request-stream | Watch events of a device. |
| `Mono<Void>` | Fire-and-forget | Send a command without needing a response payload. |
| `Flux<T>` accepting a `Flux<Command>` | Request-channel | Receive a stream of commands and return a stream of updates. |

Request-stream example:

```java
@MessageMapping("devices.{deviceId}.telemetry")
public Flux<Telemetry> telemetry(
        @DestinationVariable("deviceId") UUID deviceId,
        TelemetryFilter filter) {
    return telemetryService.stream(deviceId, filter);
}
```

Request-channel example:

```java
@MessageMapping("devices.{deviceId}.control")
public Flux<ControlUpdate> control(
        @DestinationVariable("deviceId") UUID deviceId,
        Flux<ControlCommand> commands) {
    return controlService.handle(deviceId, commands);
}
```

In both cases, route variables are resolved when the interaction is opened. Subsequent payloads of the stream/channel belong to the same interaction; the client does not resend the route for each element.

## 8. Differences Between DestinationVariable, Payload, and Header

Spring provides annotations for different data sources in a message:

| Annotation/Parameter | Data source | When to use |
|---|---|---|
| `@DestinationVariable` | Variable extracted from the route template | Select a resource/destination such as `deviceId`, `tenantId`. |
| `@Payload` | Data payload after message codec conversion | Receive a DTO or business content. |
| `@Header` | A header/metadata entry mapped by an extractor | Receive trace ID, correlation ID, or custom metadata. |
| `@Headers` | Collection of message headers | Need to read multiple mapped headers. |

Combined example:

```java
@MessageMapping("tenants.{tenantId}.orders.{orderId}.events")
public Flux<OrderEvent> events(
        @DestinationVariable("tenantId") UUID tenantId,
        @DestinationVariable("orderId") long orderId,
        @Header("traceId") String traceId,
        @Payload EventFilter filter) {

    return orderService.events(tenantId, orderId, filter, traceId);
}
```

`@Header` only works when the corresponding metadata has been decoded/mapped into message headers, for example via metadata extractor configuration. Do not confuse a route variable with custom metadata: routes belong to routing metadata, while custom metadata requires its own MIME type and decoder/extractor.

## 9. Unmatched Routes and Conversion Errors

Distinguish between two groups of errors:

**No matching handler found:** the sent route does not match any mapping or is missing/has extra segments. In this case, the method with `@DestinationVariable` is not invoked. Check the route template, separator, wildcards, and the actual route produced by the requester.

**Route matched but parameter binding failed:** the route was selected, but the value could not be converted to the parameter type. For example, `{orderId}` receives the string `abc` when the handler expects `long`. The method may not be called because the failure happens during argument resolution.

Example of a valid route:

```text
orders.1024.summary
```

Example of an invalid route for type `long`:

```text
orders.not-a-number.summary
```

Test both cases separately. Route-mismatch errors usually relate to mapping; conversion errors relate to variable data and the conversion service.

## 10. Validation and Access Control

Successful binding only means the value could be converted to the Java type. It does not prove that the value is business-valid or that the caller has permission to access that resource.

Example of an access control check:

```java
@MessageMapping("tenants.{tenantId}.devices.{deviceId}.status")
public Mono<DeviceStatus> status(
        @DestinationVariable("tenantId") UUID tenantId,
        @DestinationVariable("deviceId") UUID deviceId,
        Principal principal) {

    return authorizationService
        .canReadDevice(principal, tenantId, deviceId)
        .filter(Boolean::booleanValue)
        .switchIfEmpty(Mono.error(new AccessDeniedException("Forbidden")))
        .then(deviceService.getStatus(tenantId, deviceId));
}
```

This is an example illustrating the authorization flow; the `Principal` type and how identity is supplied depend on the application's authentication configuration. Ensure the principal information comes from a trusted security mechanism, and do not derive permissions from a route variable chosen by the client.

Principles to maintain:

1. Authenticate the caller independently of route values.
2. Verify the caller has permission on the exact bound tenant and resource.
3. Do not treat unpredictable UUIDs as an authorization mechanism.
4. Limit the length and format of route segments if required by the application.
5. Do not put tokens or sensitive personal data into routes because routes may appear in logs and traces.

If using Bean Validation for handler parameters, configure method validation according to your Spring version and application setup. Even with validation annotations, access control checks are still required at the service or security layer.

## 11. Rules for Designing Route Templates

A maintainable route should have a stable structure that clearly expresses the resource and action:

```text
devices.{deviceId}.status
devices.{deviceId}.telemetry
tenants.{tenantId}.orders.{orderId}.summary
tenants.{tenantId}.devices.{deviceId}.commands
```

Some recommendations:

- Use descriptive variable names reflecting their role, such as `{deviceId}` instead of `{id}` when a route has multiple identifiers.
- Keep the same variable order on both client and server.
- Choose stable data types for identifiers; UUIDs or integers are usually easier to validate than free-form strings.
- Avoid embedding arbitrary content or large data in the route; use the payload for that data.
- Avoid placing route variables containing the route matcher's separator unless explicit escaping rules exist.
- Manage route templates as an API contract and test whenever renaming or changing segment structure.

The route matcher and separator can be configured in the application. Use the same convention between requester and responder; do not assume every Spring RSocket application uses dots or slashes in the same way if a custom matcher has been configured.

## 12. Testing @DestinationVariable

Integration tests with a requester and responder should verify both route construction and parameter binding:

1. Send a route with one valid variable and verify the handler receives the exact value.
2. Send a route with multiple variables and verify none of the values are swapped in order.
3. Send values convertible to `UUID` or integers.
4. Send malformed values and verify binding errors are propagated to the requester.
5. Send a route that does not match the template and verify the handler is not called mistakenly.
6. Send a valid route where the caller lacks permission; verify rejection at the authorization step.
7. Combine route variables with a DTO payload and metadata header to verify all three sources bind independently.

Example of testing a publisher with StepVerifier:

```java
StepVerifier.create(
        requester.route("devices.{deviceId}.status", deviceId)
            .data(new StatusQuery())
            .retrieveMono(DeviceStatus.class))
    .expectNextMatches(status -> status.deviceId().equals(deviceId))
    .verifyComplete();
```

The test must initialize a test server with the `devices.{deviceId}.status` mapping and a fixture with deterministic state. If a test only invokes the Java method directly, it does not verify that the route matcher or argument resolver binds the variable properly.

## 13. Common Errors

| Error | Cause | How to fix |
|---|---|---|
| Name in `@DestinationVariable` differs from template | Spring cannot extract the right route variable. | Synchronize `{variable}` and annotation names. |
| Argument order in `route(...)` is swapped | Values are bound to unexpected segments. | Match the variable order in the template. |
| Parameter names not retained at compile time while omitting annotation name | Spring may fail to discover the parameter name. | Specify `@DestinationVariable("name")` explicitly. |
| Using `UUID`/`long` type but sending malformed string | Conversion fails before calling the handler. | Validate format on the client and handle binding errors. |
| Putting large DTOs in the route | Route metadata becomes unwieldy and misused. | Move business content into the payload. |
| Using route variables as authorization | Callers can pick another resource ID. | Check authorization against the authenticated principal. |
| Confusing route variables with custom metadata | Reading the wrong data source and decoder setup. | Use `@DestinationVariable` for routes, `@Header` for extracted metadata. |
| Testing handlers directly and assuming route binding works | Bypasses route matcher and argument resolver. | Add integrated requester-responder tests. |

## Conclusion

`@DestinationVariable` binds a variable in an `@MessageMapping` route template to a Java handler parameter. The requester passes values in template order via `RSocketRequester.route(...)`; Spring matches the route, extracts variables, and converts them to the parameter types if suitable converters exist. Use route variables for identifiers and target selection, payloads for business content, and headers for mapped metadata. Specify variable names explicitly, handle conversion errors, verify resource access permissions, and test over real RSocket connections to ensure routing works properly.
