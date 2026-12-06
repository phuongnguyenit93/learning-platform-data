# Route Mismatch and Interaction Model Not Matching Handler Signature

An RSocket request can connect to the server successfully and still fail to reach the expected handler. Common causes include mismatched route metadata, route misconfiguration of MIME types, an interaction model incompatible with parameter or return types, or a handler not registered by Spring. These failures are easily mistaken for connection errors because the client only sees a failed request.

When diagnosing, separate the three parts of the contract: **route** identifies the operation being invoked, **interaction model** defines how payloads are exchanged, and **handler signature** describes how Spring should decode input data and encode the output. All three must align. `requester.route("devices.status")` does not turn a request-stream into a request-response; a valid route does not help Spring decode a payload of an incompatible type either.

## 1. Path of a Request to a Handler

With Spring RSocket, the client constructs a payload containing data and metadata. Routing metadata carries the destination; data holds the business DTO. The RSocket protocol frame also specifies the interaction type, such as request-response, fire-and-forget, request-stream, or request-channel.

On the server side, the transport receives the frame, the RSocket responder identifies the interaction, Spring decodes data/metadata, looks up the handler by route, invokes the method, and encodes the result according to that interaction.

```mermaid
flowchart TD
    A[RSocketRequester] --> B[route metadata]
    A --> C[data payload]
    A --> D[interaction type]
    B --> E[RSocket frame / transport]
    C --> E
    D --> E
    E --> F[Spring RSocket message handling]
    F --> G{Route matches?}
    G -- No --> H[No matching handler / error]
    G -- Yes --> I{Signature matches interaction?}
    I -- No --> J[Decode, invocation or response error]
    I -- Yes --> K[Invoke @MessageMapping handler]
    K --> L[Encode response / complete]
```

This inspection order helps narrow down issues quickly: first confirm the server received the connection and request; next check the route; only then check the interaction and payload types.

## 2. Route Is Metadata, Not Data Payload

With `RSocketRequester`, the route is declared via `.route(...)`:

```java
Mono<DeviceStatus> result = requester
    .route("devices.status")
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

In this example:

- `devices.status` is the destination/route in routing metadata.
- `DeviceQuery` is the data payload encoded per the data MIME type.
- `retrieveMono(...)` selects the request-response interaction and declares the expected response type.

Matching handler:

```java
@Controller
public class DeviceRSocketController {

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return deviceService.getStatus(query.deviceId());
    }
}
```

Common route mistakes:

- Client calls `devices.status` while the server declares `device.status`.
- Route differs in dots, hyphens, prefixes, or letter casing.
- Client forgets `.route(...)` or puts the route inside the data DTO.
- Server declares a class-level prefix while the client calls an uncombined route.
- A route pattern is configured, but the matcher/delimiter behaves differently than expected.
- Client uses a metadata MIME type incompatible with routing metadata.

Prefer explicit routes, enforce a single naming convention, and write contract tests. Do not try to fix issues by adding broad wildcard handlers before determining what route is actually sent.

## 3. Matching the Four Interaction Models to Handler Signatures

This is the most important reference table when the route matches, yet the handler fails to execute properly:

| Client interaction | Common requester API | Typical Spring handler signature | Outcome |
|---|---|---|---|
| Request-response | `.retrieveMono(Response.class)` | `Mono<Response> method(@Payload Request request)` | One response then complete |
| Fire-and-forget | `.send()` | `void method(@Payload Request request)` or `Mono<Void>` | No response payload |
| Request-stream | `.retrieveFlux(Response.class)` | `Flux<Response> method(@Payload Request request)` | One request opens a stream of multiple responses |
| Request-channel | `.data(Flux<Request>).retrieveFlux(Response.class)` | `Flux<Response> method(@Payload Flux<Request> requests)` | Both sides can exchange multiple payloads |

These are typical signatures for single payloads and typed DTOs. Additional parameters such as metadata headers, authentication principals, or destination variables can be added if Spring provides the corresponding resolvers and the application configures them.

Do not pick an interaction randomly based on Java return types. Client and server must agree on the wire interaction type. For example, if the client uses `.retrieveFlux(...)`, the server should supply a stream; a handler returning `Mono<T>` produces at most one response and cannot represent a multi-item stream.

## 4. Request-Response: One Request, One Response

Client:

```java
Mono<DeviceStatus> status = requester
    .route("devices.status")
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

Server:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    return deviceService.getStatus(query.deviceId());
}
```

`Mono<DeviceStatus>` fits because request-response expects one response payload. If the handler returns `Flux<DeviceStatus>`, the signature no longer matches request-response semantics. If the service returns `Mono.empty()`, the handler emits no response payload as expected by the interaction; depending on the adapter/version, the client may see empty completion or an interaction error. Do not rely on `Mono.empty()` to represent "not found" in request-response; return a result DTO with status `NOT_FOUND` or emit a domain error per contract.

Symptoms and fixes:

| Symptom | Possible cause | Fix |
|---|---|---|
| Client expects a response, but handler returns no payload | Handler returns `Mono<Void>` or `void` | Return `Mono<Response>` or switch client to FNF if no response is needed |
| Handler emits multiple items, but client only reads one | Using request-response for a streaming operation | Use request-stream and `Flux<Response>` |
| Client throws error decoding response | `retrieveMono` declares wrong response class or MIME type | Align DTOs and codecs on both sides |
| Client receives no response or interaction error | Handler returns `Mono.empty()` | Request-response needs a payload; return a result DTO or domain error |

## 5. Fire-and-Forget: Send One Payload, No Response

Client:

```java
Mono<Void> sent = requester
    .route("telemetry.ingest")
    .data(new TelemetryPoint("device-42", 21.5))
    .send();
```

Server:

```java
@MessageMapping("telemetry.ingest")
public Mono<Void> ingest(@Payload TelemetryPoint point) {
    return telemetryService.store(point).then();
}
```

`Mono<Void>` lets the handler complete asynchronous work without producing a response payload. A `void` handler also fits operations that return no result. The client cannot use `retrieveMono(TelemetryAck.class)` to demand a response from an FNF interaction.

A common misconception is thinking `send()` completing means data has been committed to the database. Client completion reflects sending semantics on the requester/transport side; it does not prove the server-side business transaction committed. If the caller needs confirmation that the server accepted or completed work, use request-response returning `Accepted`, `operationId`, or the business result.

## 6. Request-Stream: One Request Opens Many Responses

Client:

```java
Flux<TelemetryPoint> points = requester
    .route("telemetry.watch")
    .data(new TelemetryQuery("device-42"))
    .retrieveFlux(TelemetryPoint.class);
```

Server:

```java
@MessageMapping("telemetry.watch")
public Flux<TelemetryPoint> watch(@Payload TelemetryQuery query) {
    return telemetryService.watch(query.deviceId());
}
```

Request-stream has only one initial payload from the client; the server emits multiple payloads. Thus the handler typically accepts a single `TelemetryQuery` DTO, not `Flux<TelemetryQuery>`. If the method takes `Flux<TelemetryQuery>` while the client sends a request-stream, the signature describes an input stream that this interaction does not provide.

If the client needs to send multiple input payloads while the server also emits multiple payloads, that is a request-channel, and the handler accepts `Flux<Request>`.

## 7. Request-Channel: Multiple Payloads in Both Directions

Client:

```java
Flux<ControlCommand> commands = Flux.just(
    new ControlCommand("cmd-1", "START"),
    new ControlCommand("cmd-2", "SET_LEVEL"));

Flux<ControlReply> replies = requester
    .route("devices.control-session")
    .data(commands)
    .retrieveFlux(ControlReply.class);
```

Server:

```java
@MessageMapping("devices.control-session")
public Flux<ControlReply> control(
        @Payload Flux<ControlCommand> commands) {

    return commands.concatMap(command ->
        deviceService.execute(command)
            .map(result -> new ControlReply(command.commandId(), result)));
}
```

The input `Flux<ControlCommand>` represents the sequence of payloads sent by the client. The output `Flux<ControlReply>` represents the sequence of responses emitted by the server. `concatMap` preserves processing order; using `flatMap` may process multiple commands concurrently and emit responses out of input order.

Common signature mistakes:

- Handler takes a single `ControlCommand` while client sends `Flux<ControlCommand>`.
- Handler returns `Mono<ControlReply>` while client expects multiple replies.
- Client calls `.data(singleCommand)` while server declares `Flux<ControlCommand>`.
- Handler uses a raw `Flux` without generics, leaving the decoder without a target element type.

## 8. A Route Alone Does Not Determine the Interaction Model

The route only specifies the destination. The interaction model is carried in the request frame type created by the requester. Therefore, using the same route string while calling `.retrieveMono(...)`, `.retrieveFlux(...)`, or `.send()` sends different interactions.

Do not design a single route with varying semantics depending on the caller without an explicit contract. If the same feature needs both a single query and a stream, separate routes are usually clearer:

```text
devices.status       -> request-response
devices.status-watch -> request-stream
devices.command      -> request-response
devices.command-feed -> request-channel
telemetry.ingest     -> fire-and-forget
```

Spring can map a route to a handler and have the responder handle the corresponding interaction; clear route naming makes logs, authorization, metrics, and client code easier to diagnose. Distinct routes do not replace choosing the right interaction API.

## 9. Class-Level and Method-Level Route Prefixes

Spring supports declaring mappings at both the controller and method levels. If an application uses a class-level prefix, verify the final combined route according to the matcher rules of the Spring version in use.

Illustrative example:

```java
@Controller
@MessageMapping("devices")
public class DeviceController {

    @MessageMapping("status")
    public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return deviceService.getStatus(query.deviceId());
    }
}
```

When using mapping prefixes, client routes must follow how Spring combines type-level and method-level mappings. If you suspect a prefix is not combining as expected, check the registered mappings in startup logs or use an explicit route like `@MessageMapping("devices.status")` to eliminate ambiguity during diagnosis.

Do not guess separators or wildcards. Route matchers and delimiters are configurable; testing against the live application is the accurate way to confirm.

## 10. Route Mismatch: Client-to-Server Checklist

When encountering "handler not found" or rejected requests, check in order:

1. Is the client calling the right host, port, and transport of the RSocket server?
2. Did connection SETUP succeed?
3. Was `.route(...)` called before `.data(...)`?
4. Does the route string match character-for-character, including prefix and naming convention?
5. Does the server have a controller bean annotated with `@Controller` and an `@MessageMapping` method?
6. Is the handler included in component scanning / the application context?
7. Do class-level mappings or route patterns alter the final destination from what was expected?
8. Is routing metadata encoded with a metadata MIME type understood by the server?
9. Is any custom `RSocketStrategies`, metadata extractor, or interceptor dropping or misreading routing metadata?
10. Do server logs show the received destination and mapping result?

Exact error messages depend on Spring/RSocket versions and responder configuration. Use error codes, server logs, and traces to confirm; do not rely solely on client exception text.

## 11. Distinguish Route Metadata from Custom Metadata

An RSocket payload contains data and metadata. Routing metadata is a metadata entry with its own MIME type/convention. Custom metadata can carry tenant, trace context, or other application details.

Example:

```java
requester.route("devices.status")
    .metadata(new TenantMetadata("tenant-a"), TENANT_MIME)
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

In this example, `.route(...)` creates routing metadata; `.metadata(...)` adds a custom entry; `.data(...)` sends the business payload. Do not serialize the route string into a DTO and expect `@MessageMapping` to read that field automatically.

If custom metadata is used alongside routing metadata, the connection's metadata MIME type must support packaging multiple entries, usually Composite Metadata. Register an extractor/decoder for custom entries if the handler receives them as typed headers. When customizing `metadataMimeType`, verify that the routing entry still encodes and decodes properly.

## 12. Parameter Signature Incompatible with Payload Type

Once the route matches, Spring must decode data into the handler's parameter type. For example, if the client sends `DeviceQuery` while the handler expects `OrderQuery`, or the client sends JSON while the server only has a CBOR decoder, the request can fail before business logic runs.

| Client sends | Handler expects | Issue |
|---|---|---|
| `DeviceQuery` JSON | `@Payload OrderQuery` | Wrong DTO/schema |
| `DeviceQuery` JSON | `@Payload DeviceQuery`, but server lacks JSON decoder | Codec does not support MIME type |
| `Flux<ControlCommand>` | `@Payload ControlCommand` | Cardinality mismatch: multiple payloads vs. one |
| Single `DeviceQuery` | `@Payload Flux<DeviceQuery>` | Handler demands an input stream that the interaction does not supply |
| JSON object | Raw `Object` or raw `Flux` | Ambiguous target type or decoder cannot select desired type |

Prefer concrete DTOs and full generics. Ensure client encoder and server decoder (and vice versa for responses) agree on MIME types, schemas, and Jackson/module configuration.

## 13. Raw Mono/Flux and Lost Generic Types

Do not declare raw reactive types:

```java
// Avoid: loses element type
@MessageMapping("telemetry.watch")
public Flux watch(@Payload TelemetryQuery query) {
    return telemetryService.watch(query.deviceId());
}
```

Declare instead:

```java
@MessageMapping("telemetry.watch")
public Flux<TelemetryPoint> watch(@Payload TelemetryQuery query) {
    return telemetryService.watch(query.deviceId());
}
```

Generic types help the framework determine the response type to encode and let the compiler verify the contract. Similarly, `Flux<ControlCommand>` is clearer than raw `Flux` when receiving a request-channel.

If the DTO is a generic wrapper like `ApiResponse<DeviceStatus>`, verify that the codec preserves generic type information at runtime. In some cases, concrete types or `ParameterizedTypeReference` on the client side are needed so the decoder knows the target type.

## 14. `@Payload`, Metadata Headers, and `@ConnectMapping`

`@Payload` binds the data portion of the payload to a parameter. Custom metadata is exposed via headers or metadata resolvers when the application has registered matching extractors. Do not confuse metadata with the data DTO.

`@ConnectMapping` handles information during SETUP/connection establishment. It does not replace `@MessageMapping` for normal routed requests. Placing a handler intended for route `devices.status` under `@ConnectMapping` means it will not be invoked when a client calls `.route("devices.status")`.

Identify the right lifecycle hook:

- SETUP: authenticate/initialize session and process connection metadata.
- `@MessageMapping`: handle routed interactions.
- Metadata push: update connection-level metadata if supported by the application and a matching handler is configured.

## 15. Handler Not Registered by Spring

Having the right route and signature is not enough if the class is outside the application context.

Check:

- The class is annotated with `@Controller` or registered via the corresponding Spring messaging mechanism.
- The controller package is covered by component scanning.
- The method uses `@MessageMapping` from the proper Spring Messaging import.
- No custom RSocket server configuration bypasses the message handler infrastructure.
- The bean initializes cleanly; no dependency failure prevents the controller from being created.
- The server actually enables the RSocket responder and listens on the right transport/port.

A controller instantiated manually with `new` in a test does not mean Spring has registered its routes. Unit tests calling the method directly can pass while requests from an RSocket client still fail to find a handler.

## 16. Read Logs and Classify Failures by Phase

When a request fails, classify before changing code:

| Phase | Symptoms | What to inspect |
|---|---|---|
| Transport/connect | Connection refused, timeout, WebSocket upgrade failure | Host, port, TLS, proxy, listener |
| SETUP | Authentication/setup rejected | Setup metadata, auth manager, server interceptor |
| Route mapping | Destination/handler not found | Route string, routing metadata, `@MessageMapping`, bean registration |
| Decode input | Codec/decoding exception | Data MIME type, DTO, decoder, generic type |
| Handler invocation | Exception from method/service | Handler logs, validation, dependencies |
| Encode output | Serialization/encoder exception | Return type, response DTO, encoder, MIME type |
| Interaction mismatch | Client waits for response/stream, but server completes or emits wrong count | `send`/`retrieveMono`/`retrieveFlux`, handler return type |

Do not log raw tokens or sensitive payloads just to find routes. Log normalized routes, interaction types, error categories, and trace IDs.

## 17. Example of a Correct Contract Across All Four Interactions

Server:

```java
@Controller
public class DeviceRSocketController {

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
        return deviceService.getStatus(query.deviceId());
    }

    @MessageMapping("telemetry.watch")
    public Flux<TelemetryPoint> watch(@Payload TelemetryQuery query) {
        return telemetryService.watch(query.deviceId());
    }

    @MessageMapping("telemetry.ingest")
    public Mono<Void> ingest(@Payload TelemetryPoint point) {
        return telemetryService.store(point).then();
    }

    @MessageMapping("devices.control-session")
    public Flux<ControlReply> control(
            @Payload Flux<ControlCommand> commands) {
        return commands.concatMap(deviceService::execute);
    }
}
```

Client calling with matching semantics:

```java
// Request-response
Mono<DeviceStatus> status = requester.route("devices.status")
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);

// Request-stream
Flux<TelemetryPoint> watch = requester.route("telemetry.watch")
    .data(new TelemetryQuery("device-42"))
    .retrieveFlux(TelemetryPoint.class);

// Fire-and-forget
Mono<Void> ingest = requester.route("telemetry.ingest")
    .data(new TelemetryPoint("device-42", 21.5))
    .send();

// Request-channel
Flux<ControlReply> control = requester.route("devices.control-session")
    .data(commands)
    .retrieveFlux(ControlReply.class);
```

Independent routes keep logs and policies easy to trace. Handler signatures clearly express cardinality in each direction. In production applications, add validation, authorization, timeouts, idempotency, and demand limits suited to the domain.

## 18. Testing Routes and Signatures

Unit tests can invoke handlers directly and use `StepVerifier` to verify publishers. However, they do not test route mapping, codecs, or transport. Add integration tests that start an RSocket server and use a real `RSocketRequester`.

Example testing request-response through the server:

```java
@Test
void routesStatusRequestToHandler() {
    Mono<DeviceStatus> result = requester.route("devices.status")
        .data(new DeviceQuery("device-42"))
        .retrieveMono(DeviceStatus.class);

    StepVerifier.create(result)
        .expectNextMatches(status ->
            status.deviceId().equals("device-42"))
        .verifyComplete();
}
```

Integration tests should cover:

1. Exact route maps to the expected handler.
2. Wrong route or missing prefix is rejected per the error contract.
3. Request-response returns exactly one payload.
4. Request-stream emits multiple payloads and stops on cancel.
5. Fire-and-forget does not wait for a response payload on the client.
6. Request-channel accepts multiple payloads and emits multiple responses.
7. Wrong data MIME type or DTO produces a clear decode error.
8. Wrong metadata MIME type/routing metadata is not mistaken for a business error.
9. Unregistered controllers or misconfigured handler mappings are caught.
10. Handler errors are translated into application errors per contract.

When testing route mismatches, do not assert verbatim error message text if it varies across versions. Assert error types/codes or failure states appropriate to the API, while checking server logs to verify the error came from mapping.

## 19. Quick Diagnostic Procedure

When a client calls a route, yet the handler does not run or fails on signature:

1. **Verify transport:** Did TCP/WebSocket connect and SETUP succeed?
2. **Print the route:** Does the client-sent route match `@MessageMapping` character-for-character?
3. **Check metadata:** Is routing metadata actually sent and decoded by the server?
4. **Verify bean:** Is the controller in the Spring context and the method mapping registered?
5. **Compare interaction:** Is the client calling `send`, `retrieveMono`, or `retrieveFlux`?
6. **Compare signature:** Does the handler take a single DTO or `Flux<DTO>`; return `Mono`, `Flux`, or `Mono<Void>`?
7. **Check codecs:** Are data/metadata MIME types and DTOs compatible on both sides?
8. **Read the error by phase:** Mapping, decode, invocation, or encode?
9. **Create a minimal integration test:** One route, one DTO, and one interaction to reproduce.
10. **Add observability:** Log normalized route/interaction/error category and trace ID.

## 20. Common Mistakes and Fixes

| Error | Root cause | Fix |
|---|---|---|
| Handler not found | Route mismatch or controller not scanned | Synchronize route, check `@Controller` and component scan |
| Route string matches, yet still does not match | Wrong routing metadata MIME type/extractor | Check Composite Metadata and routing entry |
| `retrieveMono` receives no response | Handler emits no response or returns `Mono<Void>` | Return `Mono<Response>` or use FNF intentionally |
| `retrieveFlux` receives only one item | Handler returns `Mono<T>` | Return `Flux<T>` for request-stream/channel |
| Request-stream fails to decode query | Handler takes `Flux<Query>` | Take a single `Query` for request-stream |
| Request-channel does not receive multiple commands | Handler takes single DTO | Take `Flux<Command>` and return `Flux<Reply>` |
| Decode exception | Wrong MIME type, DTO, or generic type | Align encoder/decoder and data types |
| Handler runs, but client decode fails | Incompatible response encoder/schema | Check response class, data MIME type, and ObjectMapper |
| `@ConnectMapping` does not receive routed requests | Handler placed in wrong lifecycle | Use `@MessageMapping` for routed interactions |
| Unit tests pass, yet client fails to call | Test calls method directly, bypassing mapping | Add integration tests over RSocket transport |

## 21. Design Rules

1. Treat routes as routing metadata and data payloads as business DTOs.
2. Use explicit routes and maintain a consistent convention between client and server.
3. Remember that the route identifies the destination, while the interaction type defines exchange semantics.
4. Request-response uses one request and `Mono<Response>`.
5. Fire-and-forget uses `.send()` and a `void`/`Mono<Void>` handler.
6. Request-stream uses one request and `Flux<Response>`.
7. Request-channel takes `Flux<Request>` input and typically returns `Flux<Response>`.
8. Declare full generics; avoid raw `Mono`/`Flux`.
9. Distinguish `@MessageMapping` for routed requests from `@ConnectMapping` for SETUP.
10. Check data MIME type, metadata MIME type, and codecs once route and handler match.
11. Ensure the controller is a Spring bean and its mappings are registered.
12. Combine `StepVerifier` unit tests with integration tests using a real `RSocketRequester`.

Route mismatches and wrong handler signatures often look identical on the client side, yet they occur at different stages. Separating route metadata, interaction type, and input/output types into three parts of a contract speeds up diagnosis. When routes are registered clearly, handlers use the proper `Mono`/`Flux` for the interaction, and both sides agree on MIME types and DTOs, RSocket requests route and execute according to the intended semantics.
