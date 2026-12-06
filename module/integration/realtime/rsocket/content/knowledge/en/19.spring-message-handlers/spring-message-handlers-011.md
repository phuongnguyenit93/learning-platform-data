# Receiving RSocketRequester in Handlers to Call Back Connected Peers

RSocket is a bidirectional protocol: once a connection is established, either side can initiate requests. Therefore, the server does not merely reply to requests sent by the client; the server can also proactively call a route on a connected client. In Spring, `@ConnectMapping` and `@MessageMapping` handlers can receive an `RSocketRequester` parameter representing the exact connection that delivered the message to the handler.

In the `INTEGRATION_REALTIME_RSOCKET` module, this callback capability is useful for real-time applications such as the server asking the client to refresh data, sending commands to a device, subscribing to an event stream, or querying client state. This lesson explains how to receive the per-connection requester, send reverse requests, register responders on the client, and manage lifecycles so requests are not sent to the wrong connection or resources retained after a peer disconnects.

## 1. What Is RSocketRequester Inside a Handler?

`RSocketRequester` is Spring's fluent API for sending RSocket requests using Java objects and metadata instead of manipulating `Payload` and `ByteBuffer` directly. It operates symmetrically: the client uses a requester to call the server, and the server can use the requester provided in a handler to call back the client.

When Spring injects `RSocketRequester` into a handler method, that requester is bound to the connection that delivered the current request or connection event to the handler. It is not a global requester, not an `RSocketRequester.Builder`, and does not represent an arbitrary server address.

```mermaid
flowchart LR
    C[Client] <-->|Single RSocket connection| S[Server]
    C -->|REQUEST: client -> server| H1[@MessageMapping / @ConnectMapping]
    H1 -->|RSocketRequester bound to connection| R[Server-side requester]
    R -->|REQUEST: server -> client| C
    C -->|Client responder handles route| CH[Client @MessageMapping]
```

The key point is that the server uses the requester of the specific connection to call back the corresponding peer. If many clients connect simultaneously, each connection has its own requester and can have different state, permissions, and subscriptions.

## 2. Why Does the Server Need to Call Back Clients?

Several practical scenarios:

- The server asks a client application to reload configuration or refresh its cache.
- The server sends a control command to a device and receives an acknowledgement.
- The server queries the client about UI state, session state, or local resources.
- The server subscribes to a request-stream from the client to receive telemetry or events.
- Both sides coordinate a real-time workflow in which either client or server can initiate requests.

If limited strictly to responding to initial client requests, the server is constrained to moments when the client calls first. Whenever the server needs to push commands at any point in the connection lifecycle, a server-side requester is the natural approach.

## 3. Receiving Requester in @ConnectMapping

`@ConnectMapping` handles the initial `SETUP` frame and connection-level `METADATA_PUSH` notifications. Spring supports an `RSocketRequester` parameter in this handler. This is the appropriate place to validate setup information, create session context, and register the requester per connection.

Example:

```java
import reactor.core.Disposable;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.annotation.ConnectMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class ClientConnectionController {

    private final ClientSessionRegistry sessions;

    ClientConnectionController(ClientSessionRegistry sessions) {
        this.sessions = sessions;
    }

    @ConnectMapping("client.connect")
    Mono<Void> onConnect(
            @Payload ClientHello hello,
            RSocketRequester requester) {

        return sessions.register(hello.clientId(), requester)
            .doOnSuccess(session -> {
                Disposable events = startClientEvents(session.connectionId(), requester);
                sessions.attach(session.connectionId(), events);
                watchConnectionClose(session.connectionId(), requester, sessions);
            })
            .then();
    }
}
```

The client sends the `client.connect` route in `SETUP` metadata and data containing `ClientHello`. The handler receives both the payload and the requester bound to that connection. `Mono<Void>` represents setup processing; when the Mono completes successfully, the server accepts the connection. If the Mono emits an error, the server can reject setup.

In the example, `sessions.register(...)` is an application service returning `Mono<ClientSession>` after authentication and creating a connection ID. Once registration succeeds, the handler launches the reverse event stream and registers cleanup keyed by connection ID. These actions are decoupled from the Mono used to accept setup.

On the client side, send the corresponding setup route and setup data:

```java
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
    .setupRoute("client.connect")
    .setupData(new ClientHello("device-17"))
    .rsocketConnector(connector -> connector.acceptor(clientResponder))
    .tcp("localhost", 9898);
```

`clientResponder` is a `SocketAcceptor` registering client handlers as shown in a later section. `setupRoute` and `setupData` are encoded according to the MIME types and codecs configured for the connection.

`@ConnectMapping` does not return data to the client. If you need a structured reply for an operation, use request-response or a business route after the connection is ready.

## 4. Do Not Block SETUP with Reverse Requests

The `@ConnectMapping` handler processes `SETUP`, and this handling must finish before application requests begin. Therefore, do not wait for a reverse request to the client to finish inside the same pipeline used to accept setup. Doing so can create a deadlock: the server waits for the client to process the request, while the client cannot start normal requests until setup completes.

Spring requires requests initiated from the `RSocketRequester` parameter to run independently of the `@ConnectMapping` processing thread, for example by subscribing on another scheduler. One way to structure this is storing the requester and launching tracking work in a separate pipeline:

```java
import reactor.core.Disposable;
import reactor.core.scheduler.Schedulers;

private Disposable startClientEvents(
        String connectionId,
        RSocketRequester requester) {

    return requester.route("client.events")
        .retrieveFlux(ClientEvent.class)
        .subscribeOn(Schedulers.parallel())
        .subscribe(
            event -> eventService.accept(connectionId, event),
            error -> log.warn("Client event stream failed: {}", connectionId, error),
            () -> log.info("Client event stream completed: {}", connectionId)
        );
}
```

`subscribeOn` ensures subscribing and requesting run independently of the thread handling setup. The subscription is returned as a `Disposable` so the registry can manage and cancel it when the connection closes.

Do not call `block()` inside the handler. Likewise, do not return `retrieveMono(...)` or `retrieveFlux(...)` of a reverse request as the completion value of `@ConnectMapping`; doing so makes setup depend on another request.

## 5. Sending Request-Response from Server to Client

Once the connection's requester is obtained, the server can call a route the client has registered as a responder:

```java
Mono<ClientAck> sendCommand(
        RSocketRequester requester,
        DeviceCommand command) {

    return requester.route("client.command")
        .data(command)
        .retrieveMono(ClientAck.class);
}
```

The steps mirror when a client calls the server:

1. `route(...)` selects the route on the peer side.
2. `data(...)` provides the request payload.
3. `retrieveMono(...)` declares the expected response type.

Here the server is the requester for the new interaction, and the client is the responder. RSocket does not restrict clients to sending requests and servers to sending responses; requester/responder roles are determined per interaction.

If no business acknowledgement is needed, the server can use `.send()` for Fire-and-Forget. `Mono<Void>` from `send()` only indicates the send operation finished on the requester side, not that the client processed the command. If you need a result, use `retrieveMono` or a stream with acknowledgements.

## 6. The Client Must Register a Responder for Callback Routes

The server calling `client.command` succeeds only if the client has a responder accepting that route. The client can use `@MessageMapping` just like the server, but must register these handlers on `RSocketConnector` when creating the connection.

Example client-side handler:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class ClientCommandHandler {

    private final LocalDeviceService deviceService;

    ClientCommandHandler(LocalDeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("client.command")
    Mono<ClientAck> handle(DeviceCommand command) {
        return deviceService.execute(command)
            .map(result -> new ClientAck(command.commandId(), result.accepted()));
    }
}
```

On the client side, build a `SocketAcceptor` from annotated handlers and attach it to the connector:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.messaging.rsocket.annotation.support.RSocketMessageHandler;
import org.springframework.web.util.pattern.PathPatternRouteMatcher;
import io.rsocket.SocketAcceptor;

RSocketStrategies strategies = RSocketStrategies.builder()
    .routeMatcher(new PathPatternRouteMatcher())
    .build();

SocketAcceptor clientResponder =
    RSocketMessageHandler.responder(strategies, new ClientCommandHandler(deviceService));

RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector -> connector.acceptor(clientResponder))
    .tcp("localhost", 9898);
```

`RSocketMessageHandler.responder(...)` builds a responder from classes with `@MessageMapping` or `@ConnectMapping`; `connector.acceptor(...)` registers that responder on the client connection. If the client uses a Spring context and already has an `RSocketMessageHandler` bean, you can obtain `handler.responder()` instead of creating a responder manually.

When a single process acts as both server and client, or has multiple groups of client handlers, configure appropriate handler-detection predicates to avoid accidentally registering server controllers as client responders.

## 7. Calling Back with Request-Stream

The server can also open a stream from the client. For example, the server subscribes to receive events emitted by the client during the session:

```java
import reactor.core.publisher.Flux;

Flux<ClientEvent> events = requester.route("client.events")
    .retrieveFlux(ClientEvent.class);
```

The client responder returns a `Flux`:

```java
@MessageMapping("client.events")
Flux<ClientEvent> events() {
    return eventSource.events();
}
```

This is a server-initiated request-stream: the server requests a data source from the client and receives multiple payloads. Backpressure propagates across the connection; the client should not emit faster than the server's demand. When the server no longer needs the stream, the subscription can be cancelled and the client must stop the event source and associated resources.

If continuous bidirectional data is needed within the same interaction, use request-channel instead of opening multiple independent request-streams.

## 8. Receiving Requester in @MessageMapping

Not only `@ConnectMapping`, `@MessageMapping` handlers can also receive `RSocketRequester`. That requester still represents the connection that delivered the current request to the server.

For example, a handler receives a request to watch orders, queries the client for display preferences, and then creates an update stream:

```java
@Controller
class OrderStreamController {

    private final OrderService orders;

    OrderStreamController(OrderService orders) {
        this.orders = orders;
    }

    @MessageMapping("orders.watch")
    Flux<OrderUpdate> watch(
            OrderFilter filter,
            RSocketRequester requester) {

        return requester.route("client.preferences")
            .retrieveMono(ClientPreferences.class)
            .flatMapMany(preferences -> orders.watch(filter, preferences));
    }
}
```

In this example, the reverse request is a necessary step before building the response stream, so it is composed into the `@MessageMapping` return pipeline. This differs from `@ConnectMapping`: there is no constraint requiring `SETUP` to finish before processing an ordinary request. Still, apply timeouts and error handling in case the client does not respond.

If the reverse request is just a side task that does not determine the current response, run it independently and manage its subscription rather than holding the client's request open indefinitely.

## 9. Storing Requesters per Connection for Later Calls

In some systems, the server needs to send commands to a client at a moment when no client request is currently in flight. In that case, the requester can be stored by a connection ID in a registry.

Example of a simple registry:

```java
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.Disposable;

class ClientSessionRegistry {

    private final ConcurrentHashMap<String, RSocketRequester> requesters =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, Disposable> subscriptions =
        new ConcurrentHashMap<>();

    void put(String connectionId, RSocketRequester requester) {
        requesters.put(connectionId, requester);
    }

    RSocketRequester get(String connectionId) {
        return requesters.get(connectionId);
    }

    void attach(String connectionId, Disposable disposable) {
        subscriptions.put(connectionId, disposable);
    }

    void remove(String connectionId) {
        requesters.remove(connectionId);
        Disposable disposable = subscriptions.remove(connectionId);
        if (disposable != null) {
            disposable.dispose();
        }
    }
}
```

This is a minimal example for a single server instance. A production registry must also handle multiple connections for the same principal, requester replacement, concurrent cleanup, and command authorization. Do not use `clientId` as the sole key if a user or device can open multiple connections. Generate a dedicated connection ID and store principal/tenant as session attributes.

If the system runs multiple server instances, an in-memory registry only sees connections residing on that instance. A message broker or connection directory can help route commands to the right instance; `RSocketRequester` itself cannot be serialized and moved to another node.

## 10. Cleanup When a Connection Closes

An injected requester is only valid while its corresponding connection remains active. Watch `onClose()` of the RSocket and remove the requester along with related subscriptions when the connection ends:

```java
private void watchConnectionClose(
        String connectionId,
        RSocketRequester requester,
        ClientSessionRegistry registry) {

    requester.rsocket().onClose()
        .doFinally(signal -> registry.remove(connectionId))
        .subscribe();
}
```

`onClose()` is a connection lifecycle signal. `doFinally` handles cleanup whether the connection closes normally or terminates due to an error or cancellation on the corresponding publisher. In a real system, removal should be idempotent and avoid accidentally deleting a new requester if the same client reconnects with a new connection ID.

`RSocketRequester.rsocket()` returns the underlying `RSocket` when the requester wraps an active socket; for requesters created under certain other client modes, this method may return `null`. For a requester injected into a handler for an incoming connection, it represents that connection's socket. If reusing a cleanup helper with self-created requesters, check for null before calling `onClose()`.

When removing a session, release:

- The requester from the registry.
- Request-stream subscriptions opened from the server back to the client.
- Timers, application heartbeats, and listeners tied to the connection.
- Pending commands or session-specific queues per business policy.

Do not dispose another connection's requester simply because a client sharing the same principal disconnected. Each requester has its own lifecycle.

## 11. Managing Errors and Timeouts for Callback Requests

A reverse request can fail because the client lacks the responder route, the client closes the connection, the client handler emits an error, or a timeout occurs. The server should classify errors and set a deadline on requests:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ClientAck> sendCommand(
        RSocketRequester requester,
        DeviceCommand command) {

    return requester.route("client.command")
        .data(command)
        .retrieveMono(ClientAck.class)
        .timeout(Duration.ofSeconds(5))
        .onErrorResume(error -> {
            log.warn("Command delivery failed: {}", command.commandId(), error);
            return Mono.just(ClientAck.failed(command.commandId(), "CLIENT_UNAVAILABLE"));
        });
}
```

In this example, the server translates transport or timeout errors into an internal outcome. If the caller needs to distinguish timeout, missing route, and business errors, map exceptions to distinct error codes instead of collapsing them all into one code.

`onErrorResume` should only be used when the application has a valid fallback result. Do not turn security or protocol errors into fake successes. For commands with side effects, a timeout does not prove the client did not execute the command; use `commandId` and idempotency to handle retries safely.

## 12. Security When the Server Proactively Calls the Client

A server-side requester can send commands to clients, so bind the requester to the connection's identity and permissions:

- Authenticate the client during setup and store the verified principal in the session context.
- Verify which routes the server is permitted to call on that connection.
- The client must also validate permissions and validity of each command; do not execute blindly just because a request arrived over the RSocket connection.
- Do not use self-declared client ID or tenant ID from the payload as proof of identity.
- Bound payload size, command rate, and concurrent requests.
- Do not log tokens, personal data, or sensitive payloads when requests fail.

If a principal has multiple connections, define whether commands target all connections, the latest connection, or a specific device. Target selection policy must be explicit and authorized before sending.

## 13. Backpressure and Concurrency Limits

Reverse requests use the same RSocket interaction models: request-response, request-stream, fire-and-forget, and request-channel. With streams, demand propagates from subscriber to publisher across the connection. The server should not open unbounded reverse streams or issue too many concurrent requests to a single client.

Useful measures:

- Bound the number of in-flight request-responses per connection.
- Use `flatMap(..., concurrency)` with an appropriate concurrency limit when calling multiple clients.
- Use `concatMap` if commands must preserve order.
- Cancel stream subscriptions when the client disconnects or loses permission.
- Bound queues and acknowledgement wait times.

Backpressure regulates data within a stream; it does not replace per-client or per-tenant business quotas. If you need to cap commands per minute, enforce a dedicated rate limit.

## 14. Testing Reverse Calls over RSocket

An integration test needs both a requester and a responder. If you only create an `RSocketRequester` on the server while the client registers no responder routes, reverse requests will have nowhere to be handled.

Cases to test:

- `@ConnectMapping` receives the requester for the newly set up connection.
- Server sends a request-response to a client route and receives `ClientAck`.
- Server opens a request-stream from the client and receives multiple events under demand.
- If the client has not registered the route, the server receives a clear error.
- Client handler emits an error or fails to respond within timeout.
- When the connection closes, the requester and subscriptions are removed from the registry.
- Two connections sharing the same principal do not overwrite or mistakenly clean up each other's requesters.
- Client reconnection creates a new connection ID and the registry updates properly.
- Resending a command with the same `commandId` produces no duplicate side effects.
- Client rejects unauthorized commands even when the route is registered.

Example of testing reverse request creation logic with `StepVerifier`:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ServerCommandServiceTest {

    // commandService and connectedClientRequester are test fixtures.

    @Test
    void returnsClientAcknowledgement() {
        Mono<ClientAck> result = commandService.sendCommand(
            connectedClientRequester,
            new DeviceCommand("cmd-17", "device-4", "refresh")
        );

        StepVerifier.create(result)
            .assertNext(ack -> {
                assertEquals("cmd-17", ack.commandId());
                assertTrue(ack.accepted());
            })
            .verifyComplete();
    }
}
```

The test above assumes `connectedClientRequester` was created from a test connection with a real client responder or compatible test double. To verify full wiring, run an RSocket server on a test TCP/WebSocket transport, register the client-side responder, and invoke routes over a real connection.

## 15. Common Pitfalls

**Confusing RSocketRequester with the builder.** The parameter in a handler is the requester bound to the current connection; the builder is for creating outbound connections.

**Assuming the server cannot initiate requests.** Once a connection is established, either side can act as requester or responder for each interaction.

**Forgetting to register a responder on the client.** The server sends a reverse route, but the client has no `@MessageMapping` or appropriate acceptor, causing the request to fail.

**Waiting on reverse requests inside @ConnectMapping.** This handler processes `SETUP`; reverse requests must run independently of the setup thread and must not hold setup waiting for that response.

**Storing the requester as a shared singleton.** A requester belongs to one specific connection. Store by connection ID and manage multiple connections for the same principal.

**Skipping cleanup when the connection closes.** Requesters and reverse streams can hold subscriptions or resources. Watch `onClose()` and dispose related resources.

**Treating Mono<Void> from send() as an acknowledgement.** It only indicates the send operation completed at the requester; use request-response if processing results are needed.

**Retrying commands after timeout without idempotency.** The client may have executed the command while the response was lost. Use command IDs and deduplication mechanisms.

## 16. Key Takeaways

- `@ConnectMapping` and `@MessageMapping` can receive `RSocketRequester` representing the connection that delivered the event/request to the handler.
- `RSocketRequester` works symmetrically on client and server; the server can proactively invoke routes on the client.
- `@ConnectMapping` handles `SETUP` and Metadata Push, returning `void` or `Mono<Void>`; errors during setup can cause the connection to be rejected.
- Reverse requests initiated in `@ConnectMapping` must run independently of the setup thread; do not block or wait for a reverse response inside the connection-acceptance pipeline.
- The client must register responders with `@MessageMapping` and attach a `SocketAcceptor` to `RSocketConnector`.
- Use `retrieveMono`/`retrieveFlux` when responses are needed; `send()` sends Fire-and-Forget and gives no business confirmation.
- Store requesters by connection ID if commands need to be sent later; do not use a single global requester for multiple clients.
- Watch `requester.rsocket().onClose()` to clean up requesters and subscriptions bound to the connection.
- Apply timeouts, authorization, backpressure, concurrency limits, and idempotency to callback commands.

## References

- [Spring Framework Reference — Server Requester and RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework Reference — Annotated Responders and @ConnectMapping](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework API — ConnectMapping](https://docs.spring.io/spring-framework/docs/6.0.9/javadoc-api/org/springframework/messaging/rsocket/annotation/ConnectMapping.html)
- [Spring Boot Reference — Calling RSocket Services with RSocketRequester](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
