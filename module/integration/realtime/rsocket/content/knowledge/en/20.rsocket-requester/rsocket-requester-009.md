# Providing RSocketMessageHandler to Handle Reverse Requests

In many RSocket examples, the client establishes a connection and sends requests to the server. That perspective can make it seem as though the server is always the responder and the client is always the requester. In reality, once an RSocket session is established, both peers have symmetric roles: either side can initiate requests and handle requests sent by the other side.

For example, an IoT device connects to a server and sends telemetry. When needed, the server can call back to the device to query status, update configuration, or check supported capabilities. For the client to receive those requests, the client must register a responder on the active RSocket connection itself. In Spring, `RSocketMessageHandler` provides the mechanism to map requests to `@MessageMapping` and `@ConnectMapping` methods; `RSocketRequester.Builder` registers this responder via `rsocketConnector`.

This lesson explains how to combine `RSocketRequester` and `RSocketMessageHandler` to handle reverse requests on the client, how the server sends requests to the right client connection, codec/route configuration, lifecycle management, and bidirectional testing.

## 1. Symmetric RSocket After Connecting

RSocket distinguishes two roles within each interaction:

- **Requester:** the side initiating a specific request.
- **Responder:** the side receiving the request and emitting responses if required by the interaction type.

These two roles are not fixed to client/server. After `SETUP` completes, the client can act as requester in one interaction and responder in the next. The server can also perform both roles over the same connection.

```mermaid
sequenceDiagram
    participant C as Client / device
    participant S as Server
    C->>S: SETUP
    S-->>C: Connection ready
    C->>S: REQUEST_RESPONSE route=device.telemetry
    S-->>C: PAYLOAD telemetry receipt
    Note over C,S: Either side can initiate requests
    S->>C: REQUEST_RESPONSE route=client.status
    Note right of C: RSocketMessageHandler dispatches to @MessageMapping
    C-->>S: PAYLOAD device status
```

In the diagram, the client initiates the `device.telemetry` request as usual. Then the server initiates a new request `client.status` on the same connection. The client must have a registered responder to handle that route.

Key point: `RSocketRequester` is the API for creating requests. `RSocketMessageHandler` is the infrastructure for dispatching requests to responder methods. To handle reverse requests on the client, configure both: create a responder and attach it to the requester's connector.

## 2. Roles of RSocketRequester and RSocketMessageHandler

| Component | Responsibility |
|---|---|
| `RSocketRequester` | Creates request-response, request-stream, fire-and-forget, or request-channel; encodes data and metadata; reads responses |
| `RSocketMessageHandler` | Receives requests from peer, reads route/metadata, finds matching annotated method, and passes payload to handler |
| `RSocketStrategies` | Supplies shared encoders, decoders, metadata extractors, and route matchers |
| `SocketAcceptor` | Supplies the responder for an RSocket connection; receives requests from peer and dispatches to handlers |
| `RSocketConnector` | Configures the client-side connection, including the local responder registered via `acceptor` |

On the server side, Spring Boot auto-configures `RSocketMessageHandler` to handle incoming application requests when RSocket server support is enabled. On the client side, registering a responder for requests from the server must be configured in `RSocketRequester.Builder`.

A concise way to create a responder is via the static factory:

```java
SocketAcceptor responder = RSocketMessageHandler.responder(
    strategies,
    new ClientResponder()
);
```

This factory creates an `RSocketMessageHandler`, registers the supplied handler objects, and returns a `SocketAcceptor`. Handler objects do not need stereotypes such as `@Controller` when passed directly into the factory.

The static factory `RSocketMessageHandler.responder(...)` has been available since Spring Framework 5.2.6. In older versions or when auto-discovery of handlers from the Spring context is needed, declare `RSocketMessageHandler` as a bean and retrieve `handler.responder()` for registration.

## 3. Writing Handlers on the Client Side

The client must declare the routes that the server is permitted to invoke. For example, a device supports route `client.status` to return status and route `client.apply-config` to receive configuration.

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import reactor.core.publisher.Mono;

public class ClientResponder {

    private final DeviceService deviceService;

    public ClientResponder(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("client.status")
    Mono<DeviceStatus> status(DeviceStatusQuery query) {
        return deviceService.readStatus(query.deviceId());
    }

    @MessageMapping("client.apply-config")
    Mono<ConfigResult> applyConfig(DeviceConfig config) {
        return deviceService.apply(config);
    }
}
```

`@MessageMapping` specifies the route the responder accepts. A method argument is treated as the payload by default if its type is not one of the special argument types. Return type `Mono<T>` produces a single response; `Flux<T>` can return a response stream; `Mono<Void>` fits handling with no response payload such as fire-and-forget.

This handler is client-side code. When the server sends a request to route `client.status`, Spring invokes `status`; when the server sends `client.apply-config`, Spring invokes `applyConfig`. The client does not need to manually parse RSocket frames or write a switch statement by route.

### 3.1. Distinguishing @MessageMapping and @ConnectMapping

The two annotations handle two different kinds of events:

| Annotation | Timing / Scope | Example |
|---|---|---|
| `@ConnectMapping` | Connection-level events, typically `SETUP` and metadata push | Identifying a device upon connecting, reading setup metadata |
| `@MessageMapping` | A specific routed request | Returning status, receiving commands, streaming data |

The server uses `@ConnectMapping` to receive setup information from the client. The client can also register `@ConnectMapping` in its own responder if it needs to handle connection/metadata events on the client side. Normal reverse requests such as querying status or sending configuration should use `@MessageMapping`.

## 4. Creating a SocketAcceptor from RSocketMessageHandler

`RSocketStrategies` defines how payloads and metadata are encoded/decoded. In applications requiring pattern-based route matching, `PathPatternRouteMatcher` can be used when `spring-web` is available.

```java
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.messaging.rsocket.annotation.support.RSocketMessageHandler;
import org.springframework.web.util.pattern.PathPatternRouteMatcher;
import io.rsocket.SocketAcceptor;

RSocketStrategies strategies = RSocketStrategies.builder()
    .routeMatcher(new PathPatternRouteMatcher())
    .build();

SocketAcceptor clientResponder = RSocketMessageHandler.responder(
    strategies,
    new ClientResponder(deviceService)
);
```

If advanced route patterns are unnecessary, the default route matcher can be used. With Spring Boot, `RSocketStrategies` is typically auto-configured; you can inject that bean to guarantee requester and responder use compatible codecs.

When payloads are DTOs, both sides must have compatible encoders/decoders. The Spring Boot RSocket starter can configure JSON/CBOR codecs based on available dependencies; if using other formats, register the corresponding encoders/decoders in `RSocketStrategies` on both sides.

## 5. Registering the Responder in RSocketRequester.Builder

This step connects the handler to the connection. `RSocketRequester.Builder.rsocketConnector` lets you customize `RSocketConnector`; call `acceptor(clientResponder)` to register the local responder.

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import io.rsocket.SocketAcceptor;

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .rsocketConnector(connector -> connector.acceptor(clientResponder))
    .tcp("rsocket.example.internal", 7000);
```

When the server sends a request over this connection, `clientResponder` receives the request and routes it to the annotated methods. The same `requester` can still be used by the client to send requests to the server:

```java
Mono<ServerReceipt> receipt = requester
    .route("device.telemetry")
    .data(new DeviceTelemetry("device-42", 21.5))
    .retrieveMono(ServerReceipt.class);
```

Thus, a single client connection can both call the server via `requester.route(...)` and receive requests from the server via the registered `SocketAcceptor`.

Note that `.tcp(...)` creates a transport-configured requester without necessarily opening a socket immediately on that line of code. Connection establishment and the `SETUP` frame typically happen when the first request is subscribed to. If the server needs to send reverse requests after the client connects, the client must initiate the connection first—such as through an initial registration/heartbeat request; the server can only call back after setup completes.

### 5.1. Using the Spring Boot Builder

Spring Boot provides an `RSocketRequester.Builder` prototype bean and auto-configured `RSocketStrategies`. Example client configuration:

```java
@Configuration
class DeviceRSocketClientConfig {

    @Bean
    RSocketRequester deviceRequester(
            RSocketRequester.Builder builder,
            RSocketStrategies strategies,
            DeviceService deviceService) {

        SocketAcceptor responder = RSocketMessageHandler.responder(
            strategies,
            new ClientResponder(deviceService)
        );

        return builder
            .rsocketStrategies(strategies)
            .rsocketConnector(connector -> connector.acceptor(responder))
            .tcp("rsocket.example.internal", 7000);
    }
}
```

The builder is a stateful configuration object; Spring Boot provides a prototype bean so each injection point gets its own instance. Do not reuse a pre-configured builder across multiple different requesters if connections require different setup, transports, or responders.

In an application with multiple client types, create an appropriate responder for each requester. Do not accidentally register device A's handlers on device B's connection.

## 6. Configuring the Server Side to Call Back to the Client

After the client registers a responder, the server needs to obtain the requester bound to the specific client connection. Spring supports injecting an `RSocketRequester` parameter in server-side `@ConnectMapping` and `@MessageMapping` methods.

Example of the server receiving setup and storing the requester by device identifier:

```java
@Controller
class DeviceConnectionController {

    private final DeviceConnectionRegistry registry;

    DeviceConnectionController(DeviceConnectionRegistry registry) {
        this.registry = registry;
    }

    @ConnectMapping("device")
    Mono<Void> register(
            @Payload DeviceHello hello,
            RSocketRequester requester) {

        return registry.register(hello.deviceId(), requester);
    }
}
```

The client needs to send the matching setup route if the server uses `@ConnectMapping("device")`. `DeviceConnectionRegistry` is an application component that stores requesters by connection/device and must handle removing entries when connections close.

After the setup handler finishes, a server service can use the stored requester to send requests to the client:

```java
Mono<DeviceStatus> queryDevice(String deviceId) {
    RSocketRequester requester = registry.require(deviceId);

    return requester
        .route("client.status")
        .data(new DeviceStatusQuery(deviceId))
        .retrieveMono(DeviceStatus.class);
}
```

The server calls route `client.status`; the responder on the client receives and handles that route. The result returns to the server via a request-response interaction.

### 6.1. Why Should Requests Not Be Sent Immediately Inside the Setup Handler?

`@ConnectMapping` processes the `SETUP` frame—meaning connection initialization. Requests should begin after setup handler processing completes. If a request must be issued as soon as a device connects, decouple request initiation from setup handling and manage lifecycle via a service/registry.

Do not store a single global `RSocketRequester` and overwrite it whenever a new client connects. Each requester represents a specific connection; using the wrong requester can send commands to the wrong device. Store them by authenticated connection ID or device ID and clean up the registry when the connection ends.

## 7. Reverse Request Flows by Interaction Type

A client responder can handle multiple interaction types. The interaction type is determined by the cardinality of input payloads and handler return values.

| Request from Server | Client-Side Handler | Result |
|---|---|---|
| Request-response | Single input payload, returns `Mono<T>` or a value | Single response |
| Request-stream | Single input payload, returns `Flux<T>` | Response stream |
| Fire-and-forget | Single input payload, returns `void` or `Mono<Void>` | No response payload |
| Request-channel | Input `Flux<T>`, may return `Flux<R>` | Two data streams in one interaction |

Example of client returning a status stream:

```java
@MessageMapping("client.telemetry.live")
Flux<DeviceMetric> liveMetrics(DeviceMetricQuery query) {
    return deviceService.streamMetrics(query.deviceId());
}
```

Server initiating request-stream:

```java
Flux<DeviceMetric> metrics = requester
    .route("client.telemetry.live")
    .data(new DeviceMetricQuery("device-42"))
    .retrieveFlux(DeviceMetric.class);
```

Backpressure operates on the response stream. If the server consumes slowly, demand is propagated back to the client to throttle the metric source, provided the client-side publisher respects demand.

Example of client receiving a command from the server via fire-and-forget:

```java
@MessageMapping("client.refresh-cache")
Mono<Void> refreshCache(CacheRefreshCommand command) {
    return cacheService.refresh(command.scope());
}
```

Server sending:

```java
Mono<Void> sent = requester
    .route("client.refresh-cache")
    .data(new CacheRefreshCommand("device-config"))
    .send();
```

`send()` completing only indicates that the send operation on the requester side finished per the API. It does not confirm that the client successfully refreshed the cache. If the server needs a result, use request-response or design an acknowledgement over a separate route.

## 8. Route, Setup Metadata, and Request Metadata

Three metadata scopes must be distinguished:

- **Setup metadata:** sent in `SETUP`, applies to the connection; can be used to identify the client or perform initial authentication.
- **Request route:** metadata attached to each request so the responder locates the `@MessageMapping` method.
- **Additional request metadata:** token, tenant, or other context sent alongside each request under registered MIME types.

Example of client sending setup route and data:

```java
RSocketRequester requester = builder
    .setupRoute("device")
    .setupData(new DeviceHello("device-42", "v2"))
    .rsocketConnector(connector -> connector.acceptor(clientResponder))
    .tcp("rsocket.example.internal", 7000);
```

The server can use `@ConnectMapping("device")` to receive this setup. When invoking a request route, the client or server uses `.route("...")`; that route is encoded into the request's metadata, e.g., `client.status`.

If using composite metadata, metadata values with matching MIME types can be added:

```java
import org.springframework.util.MimeType;

MimeType authMime = MimeType.valueOf(
    "message/x.rsocket.authentication.bearer.v0"
);

Mono<DeviceStatus> status = requester
    .route("client.status")
    .metadata(accessToken, authMime)
    .data(new DeviceStatusQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

Ensure encoders/decoders and metadata extractors on both sides understand the same format. Do not include access tokens or sensitive data in route/payload logs.

## 9. Multiple Handlers and Multiple Client Types in the Same Application

In an application acting as both server and client, two groups of responders may exist:

- Server-side responders handling requests sent by connecting clients.
- Client-side responders handling reverse requests sent by the server to each client connection.

If both handler groups live in the same Spring ApplicationContext, default stereotypes such as `@Controller` may cause an `RSocketMessageHandler` to discover the wrong handlers. With a client responder built directly via `RSocketMessageHandler.responder(strategies, handlerObjects)`, only objects passed to the factory are registered, making separation straightforward.

For advanced setups using an `RSocketMessageHandler` bean with auto-discovery, configure `setHandlerPredicate` or a custom stereotype to select only the appropriate client responders. For instance, server controllers use `@Controller`, while client responders use a dedicated annotation `@RSocketClientResponder`. This prevents the same method from being unintentionally registered on both server and client responders.

If a single process manages multiple requesters, each connection may need its own responder state. Avoid using a singleton handler with a mutable field storing the "current client"; requests from multiple connections can run concurrently. Pass connection context via payload/metadata or use a registry keyed by authenticated connection.

## 10. Error Handling and Connection Lifecycle

Reverse requests can fail because the client disconnected, the route does not exist, codecs are incompatible, authorization was denied, or the handler threw an exception. The server must distinguish transport errors from business errors.

On the client side:

- Handlers return `Mono.error` or `Flux.error` when request handling fails.
- Use `@MessageExceptionHandler` or `@ControllerAdvice` appropriately to map exceptions into structured RSocket errors.
- Do not swallow errors and return a fake success response.
- Bound execution time for operations depending on I/O or hardware devices.

On the server side:

- Handle errors from `retrieveMono`/`retrieveFlux` when calling the client.
- Set timeouts on reverse requests; an offline device should not hold a request indefinitely.
- When a requester is no longer valid, remove the connection from the registry and stop sending commands.
- Apply retry/backoff for transient failures, but avoid unbounded retries or resending non-idempotent commands.

A reverse route should have a clear contract regarding timeouts, response types, offline device states, and idempotency. For state-changing commands, use a command ID to avoid applying them twice if the caller retries after a disconnect.

## 11. Securing Reverse Requests

When the server can call into the client, the client-side responder becomes an API surface that must be protected. Do not treat a request arriving over the same connection as sufficient authorization for every route.

Points to check:

- Authenticate peers during setup using TLS and/or appropriate authentication metadata mechanisms.
- Bind the connection to an authenticated principal, device ID, or tenant.
- Check permissions on every route and every command; one client must not receive commands intended for another client.
- Limit payload sizes, concurrent requests, and route call rates.
- Do not trust a device ID inside a payload without checking it against the connection's identity.
- Do not log access tokens, credentials, or sensitive payloads.
- Handle permission revocation and close the connection when the principal is no longer valid.

When the server sends reverse requests to devices, the registry must be built from authenticated identity info. Do not let external callers pass an arbitrary device ID and look up its requester without an authorization check.

## 12. Testing Client-Side Responders

Write integration tests with real RSocket servers and clients. Tests should verify that the server can invoke client routes after the client registers a `SocketAcceptor`.

A minimal test skeleton:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.messaging.rsocket.annotation.support.RSocketMessageHandler;
import io.rsocket.SocketAcceptor;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import reactor.core.publisher.Mono;

class ServerHandler {

    @MessageMapping("server.query-client")
    Mono<DeviceStatus> queryClient(
            DeviceStatusQuery query,
            RSocketRequester requester) {

        return requester
            .route("client.status")
            .data(query)
            .retrieveMono(DeviceStatus.class);
    }
}

RSocketStrategies strategies = RSocketStrategies.builder().build();

SocketAcceptor serverResponder = RSocketMessageHandler.responder(
    strategies,
    new ServerHandler()
);

var server = RSocketServer.create(serverResponder)
    .bind(TcpServerTransport.create("localhost", 0))
    .block();

SocketAcceptor clientResponder = RSocketMessageHandler.responder(
    strategies,
    new ClientResponder(deviceService)
);

RSocketRequester client = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .rsocketConnector(connector -> connector.acceptor(clientResponder))
    .tcp("localhost", server.address().getPort());

// First request opens the connection; server handler calls back to client.status.
DeviceStatus status = client
    .route("server.query-client")
    .data(new DeviceStatusQuery("device-42"))
    .retrieveMono(DeviceStatus.class)
    .block();
```

This is an illustrative test skeleton; `DeviceService` and test data must be implemented in the fixture. The client's first request triggers the connection and invokes `server.query-client`. The server receives the `RSocketRequester` bound to the client, then sends a reverse request to route `client.status`. At test teardown, close the transport/client connection and server using the lifecycle handle used by the test to release resources. Do not use `.block()` on the event loop of a reactive application; it appears here only in a synchronous test.

Scenarios to test:

1. Server calls route `client.status`; client returns the right DTO.
2. Server calls a nonexistent route; receives an appropriate error.
3. Client handler returns an error; server observes that error.
4. Server sends a request before setup completes; verify the application does not initiate requests prematurely.
5. Two clients connect simultaneously; server requests route to the right connection.
6. Client disconnects; registry removes the old requester and the server stops using it.
7. Route has metadata/authentication; permissions are checked on the client side.
8. Request-stream and request-channel honor demand when consumers are slow.
9. Timeouts and cancellation release client-side tasks.

## 13. Common Mistakes

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Server sends request but client never invokes handler | Client `SocketAcceptor` not registered on connector | Use `RSocketMessageHandler.responder(...)` and `connector.acceptor(...)` |
| Route not found | Route name mismatch or responder not registered | Match `.route(...)` against `@MessageMapping` |
| DTO decoding error | Incompatible codecs or MIME types | Use compatible `RSocketStrategies` on both sides |
| Client handler mistakenly discovered on server | Shared auto-discovery stereotype in same context | Use static responder factory or custom handler predicate/stereotype |
| Server calls wrong client | Registry uses non-unique key or stale requester not cleaned up | Bind requester to authenticated connection/device identity and clean up on disconnect |
| Request right on client connect fails | Sending request while `@ConnectMapping` is still processing SETUP | Decouple request from setup handler and launch after setup completes |
| Fire-and-forget assumed processed | Confusing `send()` completion with business acknowledgement | Use request-response or a dedicated acknowledgement route |

## 14. Implementation Workflow

1. Identify which routes the server needs to call on the client and their corresponding interaction types.
2. Write client handlers with `@MessageMapping`/`@ConnectMapping` and appropriate reactive return types.
3. Create `RSocketStrategies` with compatible codecs and route matchers.
4. Create `SocketAcceptor` via `RSocketMessageHandler.responder(strategies, handlers...)` or obtain `handler.responder()` from a bean.
5. Register the acceptor via `RSocketRequester.Builder.rsocketConnector(connector -> connector.acceptor(responder))`.
6. Establish the connection via TCP or WebSocket and send setup metadata if needed.
7. On the server, obtain the requester bound to each client connection via `@ConnectMapping`/`@MessageMapping` and store it safely in a registry.
8. Send reverse requests using `.route(...).data(...).retrieveMono(...)` or `.retrieveFlux(...)`.
9. Add timeouts, error mapping, authorization, and connection cleanup.
10. Test multiple concurrent clients, disconnects, error routes, and backpressure.

## 15. Conclusion

RSocket is a bidirectional protocol: after setup, both client and server can initiate requests. `RSocketRequester` sends requests; `RSocketMessageHandler` dispatches requests to annotated methods; `SocketAcceptor` attaches a responder to a connection. For the client to receive reverse requests from the server, create a responder with `RSocketMessageHandler.responder(...)` and register it in `RSocketRequester.Builder.rsocketConnector(...)`.

On the server-to-client direction, capture the connection-bound `RSocketRequester` via `@ConnectMapping` or `@MessageMapping`, manage requesters keyed by authenticated clients, and send to routes registered by the client. When requesters and responders are cleanly separated, codecs/routes are consistent, connection lifecycles are managed, and routes are secured, applications can build control commands, status queries, and bidirectional data streams over a single RSocket connection.

## References

- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot Reference – RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [RSocketMessageHandler Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/annotation/support/RSocketMessageHandler.html)