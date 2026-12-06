# Designing Routes, Class-Level Prefixes, and Path Variables

In Spring RSocket, a route is metadata that helps the server select the handler method for an interaction. `@MessageMapping` declares routes at the controller or method level; `@DestinationVariable` extracts values from variables in the route. When routes are designed with clear conventions, an application can organize handlers by resource, keep route names consistent, and accurately map all four RSocket interaction models.

The `INTEGRATION_REALTIME_RSOCKET` module focuses on asynchronous, bidirectional, and reactive communication over TCP or WebSocket. Transport does not change how routing works at the Spring layer: the client sends the route in metadata, while Spring finds the matching handler and passes the payload into method parameters.

## 1. Routes Live in RSocket Metadata

An RSocket request typically carries a payload and metadata. In Spring RSocket, the route is transmitted as metadata using the RSocket routing MIME type. The server uses the route to locate the handler declared with `@MessageMapping`.

For example, a route might look like:

```text
devices.device-42.status.get
```

The route can be read segment by segment:

| Segment | Meaning |
|---|---|
| `devices` | Resource group or business domain. |
| `device-42` | Specific device identifier. |
| `status` | Operation group. |
| `get` | Action to perform. |

A route is the logical address of a handler; it is not an HTTP URL and does not determine TCP or WebSocket transport. With RSocket, clients can call the same route over two different transports if both sides have established connections and configured matching mappings.

## 2. Declaring Routes with @MessageMapping

`@MessageMapping` can be placed at both class level and method level:

- Class-level mapping creates a shared prefix for handlers within the controller.
- Method-level mapping specifies the specific route of the handler.
- When both levels are combined, the full route consists of the class prefix and the method's route part.

Example:

```java
@Controller
@MessageMapping("devices")
public class DeviceController {

    @MessageMapping("status.get")
    public Mono<DeviceStatus> getStatus(StatusQuery query) {
        // handle status query
        return deviceService.getStatus(query.deviceId());
    }
}
```

The handler above is mapped to the route `devices.status.get`. The `devices` prefix gives methods in the controller a shared namespace. When a module has multiple resource groups, controllers can be separated by domain such as `devices`, `telemetry`, or `sessions`.

If the class-level route contains a variable, that variable can be used in methods:

```java
@Controller
@MessageMapping("devices.{deviceId}")
public class DeviceController {

    @MessageMapping("status.get")
    public Mono<DeviceStatus> getStatus(
            @DestinationVariable("deviceId") String deviceId,
            @Payload StatusQuery query) {
        return deviceService.getStatus(deviceId, query);
    }
}
```

The full route is `devices.device-42.status.get`. Spring extracts the `device-42` part and passes it into the `deviceId` parameter via `@DestinationVariable`. `@Payload` marks the parameter containing the business content of the request.

## 3. Path Variables with @DestinationVariable

Route variables are enclosed in curly braces, such as `{deviceId}`. Handlers declare variables using `@DestinationVariable`; it is best to specify the variable name explicitly so the code is readable and does not depend on the compiler retaining parameter names.

```java
@MessageMapping("{deviceId}.telemetry.watch")
public Flux<TelemetryReading> watch(
        @DestinationVariable("deviceId") String deviceId,
        @Payload WatchRequest request) {
    return telemetryService.watch(deviceId, request.from());
}
```

If the controller has the prefix `@MessageMapping("devices")`, the full route becomes `devices.{deviceId}.telemetry.watch`.

Route variables are suitable for identifier values located in the logical address, such as `deviceId`, `sessionId`, or `tenantKey`. Payloads are suitable for structured business content such as filters, time ranges, or commands. Do not put entire request data into the route; routes should remain short, stable, and easy to manage.

When using route variables, check:

- Whether the variable value exists and has a valid format.
- Whether the identifier belongs to the authenticated principal/tenant.
- Whether access to the value is permitted; knowing `deviceId` does not imply permission to control the device.
- Whether route patterns overlap or create ambiguous mappings.

## 4. Route Organization Conventions

A useful convention is naming in the order **resource → identifier → operation group → action**. For example:

| Interaction model | Suggested route | Meaning |
|---|---|---|
| Request-Response | `devices.{deviceId}.status.get` | Retrieve the current status of a device. |
| Fire-and-Forget | `devices.{deviceId}.telemetry.publish` | Send a measurement sample without requiring an application response. |
| Request-Stream | `devices.{deviceId}.telemetry.watch` | Subscribe to receive multiple updates. |
| Request-Channel | `devices.{deviceId}.control.channel` | Send multiple commands and receive multiple statuses in the same session. |

Follow these principles:

- Use a consistent separator style. In Spring RSocket examples, routes are written as dot-separated segments.
- Use action names that express intent such as `get`, `publish`, `watch`, or `channel`.
- Avoid overly generic routes like `data` or `process`, as they are hard to authorize, monitor, and version.
- Do not attach continuously changing values such as timestamps or sequence numbers to the route; place them in the payload.
- Avoid declaring multiple handlers with the same full route. Use a distinct route for each operation and each interaction model so mappings stay unambiguous.
- Treat routes as part of the API contract; renaming routes requires compatibility management between client and server.

## 5. Mapping the Four Interaction Models to Handlers

Spring uses input data shapes and reactive return types to map interactions. The route identifies the handler; the interaction model is initiated by the requester on the client side and reflected in the server-side method signature.

| Interaction model | Client sends | Server receives | Server returns |
|---|---|---|---|
| Request-Response | One payload | One request object | `Mono<Response>` |
| Fire-and-Forget | One payload | One event/command object | `Mono<Void>` or `void` |
| Request-Stream | One initial payload | One request object | `Flux<Response>` |
| Request-Channel | A stream of payloads | `Flux<Request>` | `Flux<Response>` |

The example below groups all four handlers inside a single controller sharing the `devices.{deviceId}` prefix:

```java
import org.springframework.messaging.handler.annotation.DestinationVariable;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Controller
@MessageMapping("devices.{deviceId}")
public class DeviceRSocketController {

    private final DeviceService deviceService;
    private final TelemetryService telemetryService;

    public DeviceRSocketController(
            DeviceService deviceService,
            TelemetryService telemetryService) {
        this.deviceService = deviceService;
        this.telemetryService = telemetryService;
    }

    // Request-Response: one request, at most one response
    @MessageMapping("status.get")
    public Mono<DeviceStatus> getStatus(
            @DestinationVariable("deviceId") String deviceId,
            @Payload StatusQuery query) {
        return deviceService.getStatus(deviceId, query);
    }

    // Fire-and-Forget: one event, no response payload
    @MessageMapping("telemetry.publish")
    public Mono<Void> publishTelemetry(
            @DestinationVariable("deviceId") String deviceId,
            @Payload TelemetryEvent event) {
        return telemetryService.accept(deviceId, event);
    }

    // Request-Stream: one initial request, multiple responses
    @MessageMapping("telemetry.watch")
    public Flux<TelemetryReading> watchTelemetry(
            @DestinationVariable("deviceId") String deviceId,
            @Payload WatchRequest request) {
        return telemetryService.watch(deviceId, request);
    }

    // Request-Channel: multiple requests and multiple responses
    @MessageMapping("control.channel")
    public Flux<DeviceUpdate> control(
            @DestinationVariable("deviceId") String deviceId,
            @Payload Flux<DeviceCommand> commands) {
        return commands.concatMap(command ->
            deviceService.apply(deviceId, command)
        );
    }
}
```

The types `StatusQuery`, `TelemetryEvent`, `WatchRequest`, `DeviceCommand`, `DeviceStatus`, `TelemetryReading`, and `DeviceUpdate` are application DTOs. The controller returns publishers provided by the service so Spring/RSocket can manage subscription, demand, and cancellation. For Request-Channel, the `Flux<DeviceCommand>` parameter represents the input stream, while `Flux<DeviceUpdate>` is the response stream.

### 5.1. Request-Response

The client sends one payload and receives at most one result:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class);
```

The handler returns `Mono<DeviceStatus>`. Use this model for queries or commands that require a clear business result.

### 5.2. Fire-and-Forget

The client sends one payload and does not request a response payload:

```java
Mono<Void> sent = requester
    .route("devices.{deviceId}.telemetry.publish", deviceId)
    .data(event)
    .send();
```

The handler returns `Mono<Void>` to represent server-side asynchronous work. `send()` completing on the client does not confirm that the server has persisted or successfully processed the event. If business confirmation is needed, use Request-Response or a separate receipt mechanism.

### 5.3. Request-Stream

The client sends a payload describing the subscription and receives multiple items:

```java
Flux<TelemetryReading> readings = requester
    .route("devices.{deviceId}.telemetry.watch", deviceId)
    .data(new WatchRequest(fromTime))
    .retrieveFlux(TelemetryReading.class);
```

The handler receives a `WatchRequest` and returns `Flux<TelemetryReading>`. This is the right choice for sensor data or state that changes over time.

### 5.4. Request-Channel

The client sends a publisher and simultaneously receives a response stream:

```java
Flux<DeviceCommand> commands = commandSource.commands();

Flux<DeviceUpdate> updates = requester
    .route("devices.{deviceId}.control.channel", deviceId)
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceUpdate.class);
```

The handler receives `Flux<DeviceCommand>` and returns `Flux<DeviceUpdate>`. Both directions have independent demand. `concatMap` in the example preserves command processing order; if using `flatMap`, bound concurrency and accept that results may arrive out of input order.

## 6. Route Templates on the RSocketRequester Side

`RSocketRequester.route(...)` accepts a route template and route variable values. Values are passed in the order the variables appear in the template:

```java
requester.route("devices.{deviceId}.telemetry.watch", deviceId)
```

If the route has multiple variables, the argument order must match the declaration order:

```java
requester.route(
    "tenants.{tenantId}.devices.{deviceId}.status.get",
    tenantId,
    deviceId
)
```

The server side receives the corresponding values using `@DestinationVariable("tenantId")` and `@DestinationVariable("deviceId")`. Do not concatenate strings manually when the API supports route templates; using templates makes variable positions clear and prevents route formatting errors.

Route variables are untrusted input. The server must still validate formats, check access permissions, and confirm that the identifier belongs to the current tenant. Do not use route variables as proof of authentication.

## 7. Distinguishing Route, Payload, and Other Metadata

An RSocket message can carry several types of information:

| Component | Purpose | Example |
|---|---|---|
| Route | Selects the handler | `devices.device-42.status.get` |
| Payload data | Business content | `StatusQuery`, `TelemetryEvent` |
| Other metadata | Supplemental info per contract | MIME type, tracing context, or authentication metadata |
| Stream ID | Protocol-level interaction identifier | An ID managed by RSocket per stream |

Do not place large business data in the route. Do not confuse `deviceId` in the route with Stream ID: the route is application-level routing metadata, whereas Stream ID is an identifier used by the RSocket protocol to correlate frames of an interaction.

## 8. Error Handling and Access Control in Handlers

Route mapping only selects the method; the handler still needs to validate input and check execution permissions. A valid route does not mean the payload is valid or the caller has access to the resource.

- Verify that `deviceId` exists and belongs to the authenticated principal's tenant.
- Validate the payload before calling the service; enforce limits on size and field values.
- Return errors according to interaction model semantics. Request-Response can emit an error for the request; Request-Stream/Channel can terminate the stream with an error; Fire-and-Forget has no response payload to send a business error back to the requester.
- Attach a correlation ID to logs/traces to track a request or channel.
- With Request-Channel, cancel upstream publishers when the stream is cancelled and do not keep session-scoped tasks running after the requester disconnects, unless the work is designed as a durable job.

Do not reuse the same route for handlers with different signatures hoping Spring will auto-select by interaction model. Assign a distinct route per action, such as `status.get`, `telemetry.publish`, `telemetry.watch`, and `control.channel`, and test the mapping on the exact Spring Framework version in use.

## 9. Testing Routes and Handler Mappings

Test cases should verify full routes and interaction models, not just call Java methods directly:

1. Send the route `devices.device-42.status.get`; verify the Request-Response handler receives the right `deviceId` and payload.
2. Send `devices.device-42.telemetry.publish`; verify the Fire-and-Forget handler is invoked and emits no response payload.
3. Send `devices.device-42.telemetry.watch`; verify the client receives multiple items and cancellation stops the publisher when the client cancels.
4. Open `devices.device-42.control.channel`; verify multiple commands are received, multiple updates are returned, and demand is respected.
5. Send a route with missing segments or wrong names; verify it does not mistakenly map to another handler.
6. Send an invalid route variable or one belonging to another tenant; verify validation/authorization rejects it.
7. Create two mappings that could collide in pattern; verify the application detects the conflict instead of picking a handler unexpectedly.
8. Test routes over both TCP and WebSocket if the application supports both transports.

In integration tests, use a real `RSocketRequester` to verify that route metadata is encoded and decoded properly. Test payload, route variables, errors, backpressure, and cancellation separately to catch mismatches between the handler signature and the interaction model initiated by the client.

## 10. Conclusion

Class-level `@MessageMapping` creates a shared route prefix; method-level `@MessageMapping` appends the specific route segment; `@DestinationVariable` maps segments inside `{...}` to handler parameters. Name routes according to stable conventions and use a distinct route for each action. Request-Response typically takes one payload and returns `Mono<T>`; Fire-and-Forget takes one payload and returns `Mono<Void>`; Request-Stream takes one payload and returns `Flux<T>`; Request-Channel takes `Flux<T>` and returns `Flux<R>`. Combine clear routes with authorization checks, validation, and integration tests so Spring handlers map real-time communication accurately.
