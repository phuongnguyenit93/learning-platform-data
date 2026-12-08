# Pushing Data with Server-Sent Events and WebSocket

Web applications often need to push new data to the browser without forcing the user to reload the page or repeatedly poll the server. For instance, an order-tracking page needs new delivery statuses, a dashboard needs updated metrics, and a chat screen needs to send and receive messages as events occur. Two protocols commonly used for these scenarios are **Server-Sent Events (SSE)** and **WebSocket**.

SSE opens a streaming HTTP response so the server can send text events to the browser in one direction. WebSocket establishes a bidirectional connection so both the browser and the server can send messages over the same session. In Spring WebFlux, both can be modeled using reactive streams like `Flux`, though they differ in protocol mechanics, client usage, connection lifecycle, and policies for handling slow or disconnected clients.

This topic belongs to the **Web Applications** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, alongside hands-on practice with Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on pushing data from a web server to clients via SSE and WebSocket, from controllers/handlers to subscription management, security, and operations.

## Choosing a Protocol by Data Flow Direction

SSE fits when data flows primarily from server to browser. The browser uses `EventSource` to open a long-lived HTTP connection; the server pushes sequential events. The client can still send commands via separate HTTP requests such as `POST`, while SSE acts as the channel for receiving updates.

WebSocket fits when both sides need frequent exchanges over the same connection: chat, online games, real-time collaboration, or device control. After the handshake, the connection upgrades to the WebSocket protocol and either side can send frames in both directions.

| Criterion | Server-Sent Events | WebSocket |
|---|---|---|
| Data direction | Server → browser | Bidirectional: server ↔ browser |
| Protocol foundation | `text/event-stream` HTTP response | WebSocket connection after HTTP handshake |
| Common data format | UTF-8 text in event format; typically carrying JSON in `data` | Text frames or binary frames defined by the application |
| Browser API | `EventSource` | `WebSocket` |
| Automatic reconnection | `EventSource` has built-in reconnect and supports `retry`/`Last-Event-ID` | Applications typically design reconnect and resume themselves |
| Client sending data | Uses separate HTTP requests | Sends directly over WebSocket |
| Suitable use cases | Notifications, statuses, feeds, dashboards | Chat, two-way collaboration, continuous interaction |

You do not need WebSocket simply because data updates in real time. If the browser only needs to receive notifications and can send actions via regular HTTP, SSE is usually simpler. Conversely, if the client must send many small messages continuously and receive responses over the same connection, WebSocket may be more appropriate.

## How Does Server-Sent Events Work?

SSE uses an HTTP response with content type `text/event-stream`. The server keeps the response open and writes events in UTF-8 text format. An event ends with a blank line. Key fields include:

- `data`: the event payload; multiple `data` lines can appear within a single event.
- `event`: the event type name so clients can register separate listeners.
- `id`: event identifier, stored by the browser to send back in the `Last-Event-ID` header upon reconnect.
- `retry`: reconnection delay in milliseconds.
- `:` at the start of a line: comment, commonly used as a heartbeat to keep connections alive through proxies.

Example of an SSE response:

```text
id: order-847-12
event: order-status
retry: 5000
data: {"orderId":"847","status":"SHIPPED"}

: keepalive

```

The first event has ID `order-847-12`, name `order-status`, and a JSON payload. The `: keepalive` comment line does not trigger an event for listeners; it only sends a small amount of data to keep the connection active through some proxies or load balancers.

SSE is a unidirectional protocol. Clients do not send messages over `EventSource`; if a user changes an order's status, the browser sends a separate HTTP request to a command endpoint. Separating the command channel and notification channel often makes APIs easier to observe and secure.

## Emitting SSE from Spring WebFlux Using `Flux<ServerSentEvent<T>>`

Spring WebFlux can write a `Flux` as a streaming response. With SSE, use `ServerSentEvent<T>` to specify the ID, event name, retry, or comment along with the payload:

```java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

record OrderUpdate(String eventId, String orderId, String status) {}

@RestController
class OrderEventController {
    private final OrderEventService events;

    OrderEventController(OrderEventService events) {
        this.events = events;
    }

    @GetMapping(value = "/api/orders/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<OrderUpdate>> streamOrderUpdates() {
        return events.streamUpdates()
            .map(update -> ServerSentEvent.builder(update)
                .id(update.eventId())
                .event("order-status")
                .retry(Duration.ofSeconds(5))
                .build());
    }
}
```

`eventId` must be stable and unique within the scope of the stream that the client resumes. If the system uses per-order sequences, combine the order ID and sequence in an unambiguous format. The server must apply the same rule when handling `Last-Event-ID` to query subsequent events.

You can return `Flux<OrderUpdate>` directly with `produces = TEXT_EVENT_STREAM_VALUE`; Spring will encode each element in SSE format. Use `ServerSentEvent<T>` when you need control over metadata such as `id`, `event`, `retry`, or comments.

### Creating the Event Stream in a Service

A service can source data from a broker, event bus, or an internal Publisher. The example illustrates a shared event source:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

class OrderEventService {
    private final Sinks.Many<OrderUpdate> sink =
        Sinks.many().multicast().onBackpressureBuffer(256);

    Flux<OrderUpdate> streamUpdates() {
        return sink.asFlux();
    }

    void publish(OrderUpdate update) {
        Sinks.EmitResult result = sink.tryEmitNext(update);
        if (result.isFailure()) {
            handleEmitFailure(result, update);
        }
    }
}
```

`Sinks.Many` is one way to bridge events from imperative code into a Publisher. `multicast()` broadcasts events to active subscribers; late-joining subscribers do not automatically receive the full history. The `onBackpressureBuffer(256)` overload bounds the buffer for slow subscribers; when no more can be accepted, emit operations can fail and must be handled via `EmitResult`. Choose bounds based on payload size and real load. If event replay is needed for reconnecting clients, use an event store or broker capable of reading back by sequence, rather than treating a multicast sink as a history store.

`tryEmitNext` returns an `EmitResult`. Do not ignore this result: emission can fail if the sink has terminated, has no subscribers under the chosen semantics, or violates emission conditions. Record metrics and define how to retry/drop/fail by emission failure type.

## Receiving SSE in the Browser

The browser `EventSource` API manages connections and automatically reconnects when closed unexpectedly:

```javascript
const source = new EventSource("/api/orders/events");

source.addEventListener("order-status", (event) => {
  const update = JSON.parse(event.data);
  renderOrderStatus(update);
});

source.onopen = () => {
  console.log("SSE connected");
};

source.onerror = () => {
  // EventSource usually attempts to reconnect automatically when possible.
  showConnectionState("reconnecting");
};

// When leaving the screen or updates are no longer needed:
source.close();
```

If the server sends an `event: order-status` field, the client registers a listener with that exact name. If the server omits the event name, `source.onmessage` can be used. `event.data` is a string; if the payload is JSON, the client must parse it and handle malformed data errors.

### Reconnect and `Last-Event-ID`

When receiving an event with an `id` field, the browser stores the latest ID. When the connection drops and `EventSource` reconnects, the browser can send the `Last-Event-ID` header so the server knows how far the client has received. The server can read that header and query an event store to emit newer events:

```java
import org.springframework.web.bind.annotation.RequestHeader;

@GetMapping(value = "/api/orders/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<OrderUpdate>> streamOrderUpdates(
        @RequestHeader(name = "Last-Event-ID", required = false) String lastEventId) {
    return events.streamAfter(lastEventId)
        .map(update -> ServerSentEvent.builder(update)
            .id(update.eventId())
            .event("order-status")
            .build());
}
```

`Last-Event-ID` is only the position the client reports having received; it does not by itself guarantee exactly-once delivery. The network can drop after the server sends an event but before the client finishes processing it, or the client may process an event and lose connection before state is saved. Design consumers to be idempotent by event ID and tolerate duplicate deliveries. If event loss cannot be permitted, persist events durably and clearly define retention, replay, and cursor policies.

The `retry` field in SSE hints a reconnection interval to the browser. It is not a retry of server business operations, nor does it replay lost events if the server has no resume mechanism.

### Limitations of `EventSource`

The native `EventSource` API primarily opens GET connections and does not allow setting arbitrary headers like `Authorization: Bearer ...`. For authentication, secure session cookies are commonly used along with `withCredentials` when cross-origin credentials are needed:

```javascript
const source = new EventSource("https://api.example.com/api/events", {
  withCredentials: true
});
```

If the system requires bearer tokens in headers, you can use a `fetch`-based streaming client or a library that supports custom headers; in that case the application must implement SSE parsing, reconnection, and `Last-Event-ID` itself. Avoid placing long-lived access tokens in the query string because URLs can appear in logs, browser history, or observability systems.

## Heartbeats, Timeouts, and Proxies for SSE

An SSE connection may see no business events for extended periods. Some proxies or load balancers close idle connections. The server can send periodic heartbeat comments:

```java
Flux<ServerSentEvent<OrderUpdate>> heartbeats =
    Flux.interval(Duration.ofSeconds(20))
        .map(tick -> ServerSentEvent.<OrderUpdate>builder()
            .comment("keepalive")
            .build());
```

Heartbeats can be merged with the event stream:

```java
Flux<ServerSentEvent<OrderUpdate>> response = Flux.merge(
    orderEvents.streamUpdates().map(this::toSse),
    heartbeats
);
```

Heartbeats only help keep the connection open through intermediate network components; they do not prove the client is processing events or still displaying the page. Configure proxy/load balancer timeouts appropriately, verify responses are not buffered at intermediate layers, and ensure the server cancels timers when clients disconnect.

In the `Flux.merge` example, the heartbeat source is non-terminating, so the response stays open even if the business event source completes temporarily. This is intentional for long-lived streaming endpoints; when the client disconnects, cancellation must propagate to both sources to stop the timer and release subscriptions.

When a client closes the tab or calls `source.close()`, the server receives cancellation as the transport closes. `doFinally` can be used to record the subscription lifecycle:

```java
return events.streamUpdates()
    .doFinally(signal -> metrics.recordSseTermination(signal));
```

Do not log every heartbeat at INFO level if the client count is large. Use aggregate metrics for open connections, connection lifetime, reconnects, response write errors, and emitted event counts.

## WebSocket: Bidirectional Connections

WebSocket begins with an HTTP handshake and then upgrades to the WebSocket protocol. The connection lives longer than a typical request/response and allows both sides to send text or binary frames. A message can consist of one or more frames; the library layer handles frame assembly according to the protocol.

The browser uses `WebSocket`:

```javascript
const socket = new WebSocket("wss://example.com/ws/chat");

socket.addEventListener("open", () => {
  socket.send(JSON.stringify({ type: "join", roomId: "room-7" }));
});

socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  renderMessage(message);
});

socket.addEventListener("close", (event) => {
  showConnectionState(`closed: ${event.code}`);
});

socket.addEventListener("error", () => {
  showConnectionState("connection error");
});
```

Web pages should use `wss://` in production to encrypt connections. `send()` only transmits data when the socket is in the OPEN state; applications should check `readyState` and handle cases where the connection is not yet ready or already closed.

## Handling WebSocket with Spring WebFlux

In Spring WebFlux, `WebSocketHandler` receives a `WebSocketSession`. The session provides a Publisher for inbound data (`receive()`) and a method to send an outbound Publisher (`send(...)`). Both directions can be modeled as reactive pipelines:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.socket.WebSocketHandler;
import org.springframework.web.reactive.socket.WebSocketSession;
import reactor.core.publisher.Mono;

@Component
class ChatWebSocketHandler implements WebSocketHandler {
    private final ChatService chatService;

    ChatWebSocketHandler(ChatService chatService) {
        this.chatService = chatService;
    }

    @Override
    public Mono<Void> handle(WebSocketSession session) {
        String connectionId = session.getId();

        Mono<Void> inbound = session.receive()
            .map(message -> message.getPayloadAsText())
            .concatMap(text -> chatService.handleMessage(connectionId, text))
            .then();

        Mono<Void> outbound = session.send(
            chatService.messagesFor(connectionId)
                .map(session::textMessage)
        );

        return Mono.when(inbound, outbound);
    }
}
```

`session.receive()` produces the stream of messages from the client. `concatMap` processes them sequentially to preserve command ordering for a single connection; if messages are independent and concurrency is desired, `flatMap` with an appropriate limit can be used. `session.send(...)` consumes the outbound Publisher and writes messages to the connection. `Mono.when` combines the lifecycles of both directions; when one branch completes or errors, session termination behavior must align with the handler and service contract.

The example uses `connectionId` to illustrate a connection identifier. In a real application, do not use the session ID in place of user identity. Obtain the authenticated principal from the handshake/session or the application's security mechanism, and verify room/topic access permissions for each message.

### Registering the WebSocket Handler to a Route

One way to configure the handler in WebFlux is mapping the URL via `SimpleUrlHandlerMapping` and providing a `WebSocketHandlerAdapter`:

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.HandlerMapping;
import org.springframework.web.reactive.handler.SimpleUrlHandlerMapping;
import org.springframework.web.reactive.socket.server.support.WebSocketHandlerAdapter;

@Configuration
class WebSocketConfiguration {
    @Bean
    HandlerMapping webSocketMapping(ChatWebSocketHandler handler) {
        SimpleUrlHandlerMapping mapping = new SimpleUrlHandlerMapping();
        mapping.setOrder(-1);
        mapping.setUrlMap(Map.of("/ws/chat", handler));
        return mapping;
    }

    @Bean
    WebSocketHandlerAdapter webSocketHandlerAdapter() {
        return new WebSocketHandlerAdapter();
    }
}
```

In an application that already has WebFlux or security configuration, ensure the mapping and adapter do not conflict with existing settings. When using Spring Boot, many foundational components are auto-configured; declare only the necessary beans according to the configuration conventions of the version in use.

## Managing WebSocket Protocols and Message Types

WebSocket only defines framing and text/binary types at the protocol layer. JSON structure, command names, versioning, acknowledgments, and errors are an application-designed contract. Use an envelope containing `type`, `id`, `version`, and `payload` fields to evolve while maintaining compatibility:

```json
{
  "type": "chat.message",
  "id": "msg-8f31",
  "version": 1,
  "payload": {
    "roomId": "room-7",
    "text": "Hello"
  }
}
```

The server should validate message schemas and sizes before processing. Never trust a `userId` or `role` supplied by the client; extract identity from the security context and enforce authorization on the server. For commands requiring confirmation, reply with an acknowledgment message carrying the correlation ID so the client knows whether the command was accepted or failed.

WebSocket does not inherently provide message persistence, replay, or exactly-once delivery. If a client reconnects, the application needs its own resume protocol: sequence numbers, cursors, acknowledgments, or querying history from the backend. Design commands to be idempotent so resent messages do not create duplicate side effects.

## Backpressure and Slow Clients

`Flux` and `Mono` on the server comply with Reactive Streams internally. However, the SSE and WebSocket protocols do not directly expose a `request(n)` API to JavaScript browser consumers. `EventSource` and `WebSocket` can receive data from the network without informing the server exactly when the application has finished processing each event. Therefore, do not assume Reactive Streams backpressure automatically spans across the browser to the source Publisher.

On the server side, WebFlux coordinates demand with response/socket writing and transport buffers. If the client or network reads slowly, writes can slow down; operators with queues or push-only source adapters may still accumulate data. Define explicit policies:

- Bound buffers and concurrency at internal boundaries.
- Drop older events if only the latest state matters, such as current position.
- Retain events in a broker/event store if data loss is unacceptable.
- Disconnect overly slow clients if retaining queues threatens the overall system.
- Use application-level acknowledgments/windows if the server must know up to which sequence the client has processed.

With SSE, `Last-Event-ID` lets the browser report the last received cursor; the server must replay from a durable source. With WebSocket, design similar acknowledgment messages if the business logic requires processing confirmation. TCP flow control protects byte transmission at the network layer, but does not replace business-level acknowledgments.

## Connection and Message Security

Both SSE and WebSocket are long-lived connections, so security checks must cover the handshake, session lifecycle, and individual messages:

1. **Authentication:** identify the user before opening the stream or WebSocket. Use TLS (`https`/`wss`) in production.
2. **Authorization:** verify the user is allowed to receive events for the specific order/room/topic; do not authenticate once at the URL and stop checking.
3. **Origin:** for WebSocket, validate the `Origin` header against an appropriate allowlist to mitigate Cross-Site WebSocket Hijacking when cookies are used.
4. **Size and schema:** limit message size, field counts, data types, and send rates; reject malformed payloads.
5. **Rate limiting:** limit concurrent connections and messages per client to prevent one connection from exhausting resources.
6. **Sensitive data:** do not emit tokens, personal information, or unauthorized payloads; avoid logging secret content.
7. **Credential lifecycle:** handle token expiration, logout, permission revocation, and close the corresponding connections.

SSE over HTTP still requires appropriate CORS and credential policies when cross-origin. A WebSocket handshake may pass through the application's filter/security chain, but you must explicitly verify that your WebFlux Security configuration protects the endpoint. Do not assume an endpoint is protected simply because it is not a REST controller.

## Scalability and Multi-Instance Deployments

When running across multiple instances, an SSE or WebSocket connection is usually pinned to the instance that accepted it. If an event is published on another instance, the client may miss it unless instances share events.

A common architecture uses a broker or event bus as a shared distribution backbone:

```mermaid
flowchart LR
    A[Event-emitting service] --> B[Broker / Event Bus]
    B --> C[WebFlux instance A]
    B --> D[WebFlux instance B]
    C --> E[SSE / WebSocket clients]
    D --> F[SSE / WebSocket clients]
```

Each instance subscribes to the required topics/partitions and pushes to the clients connected to that instance. For SSE replay, the event store must support querying by cursor or ID. For WebSocket, session state should be treated as connection-local state; room membership, presence, and access permissions must be stored or synchronized via shared storage when multiple instances serve users.

Sticky sessions at the load balancer can help a client reconnect to the same instance in some architectures, but they do not replace a broker or shared state. Instances can restart, scale down, or lose connectivity; clients must be able to reconnect and restore state from a durable source.

## Testing SSE with `WebTestClient` and `StepVerifier`

You can verify the status, content type, and events emitted by an SSE endpoint. The example below checks that the response has the SSE media type and receives the first couple of events:

```java
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.test.StepVerifier;

class OrderEventControllerTest {
    private final WebTestClient client;

    OrderEventControllerTest(WebTestClient client) {
        this.client = client;
    }

    @Test
    void streamsOrderEvents() {
        var result = client.get()
            .uri("/api/orders/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(new ParameterizedTypeReference<ServerSentEvent<OrderUpdate>>() {});

        StepVerifier.create(result.getResponseBody())
            .expectNextCount(2)
            .thenCancel()
            .verify();
    }
}
```

The test cancels the subscription after two events because SSE endpoints are usually long-lived streams. In integration tests, control the event source with a sink or test publisher to emit data on cue; do not wait for real-time events or use `Thread.sleep`. When testing resume, send the `Last-Event-ID` header and verify that the service emits only events after that cursor.

## Testing WebSocket

For WebSocket, you can use Spring's `WebSocketClient` to connect to the endpoint in an integration test. A test should verify that the handshake succeeds, messages sent by the client are received by the handler, and server responses return on the same session. You can also test malformed messages, unauthorized access, client disconnect, and service errors.

Example client-side test skeleton:

```java
import java.net.URI;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.socket.WebSocketMessage;
import org.springframework.web.reactive.socket.client.WebSocketClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

Mono<Void> exchange = webSocketClient.execute(
    URI.create("ws://localhost:" + port + "/ws/chat"),
    session -> {
        Mono<Void> send = session.send(
            Mono.just(session.textMessage("ping"))
        );
        Mono<Void> receive = session.receive()
            .map(WebSocketMessage::getPayloadAsText)
            .take(1)
            .doOnNext(response -> assertEquals("pong", response))
            .then();
        return Mono.when(send, receive);
    }
).timeout(Duration.ofSeconds(3));

StepVerifier.create(exchange).verifyComplete();
```

The test sends `ping` while concurrently subscribing to receive the first message and asserting the server replies with `pong`. `Mono.when` runs the send and receive branches concurrently so an early response is not missed. In real integration tests, ensure the server closes the session after replying or teardown cancels the connection; the timeout ensures the test fails clearly if the server does not respond.

## Monitoring Long-Lived Connections in Operations

Short HTTP requests are typically measured by request count and latency. For SSE/WebSocket, add connection-lifecycle metrics:

- Open connections by endpoint, tenant, and instance.
- Connection lifetime and disconnect/reconnect rates.
- Events/messages sent, received, write errors, and dropped count.
- Queue depth, buffer overflows, slow client count, and write wait duration.
- Latency from event creation to server dispatch.
- Failed handshakes, authentication/authorization failures, and WebSocket close codes.
- Replay counts, invalid cursors, and duplicate event IDs.

Do not use very high-cardinality user IDs or room IDs as metric labels unless the metrics backend handles them well; record them in sampled traces or controlled logs instead. For long-lived connections, logging one entry on open and one on close is usually more useful than logging every frame.

## Common Design Mistakes

**Using WebSocket for every update stream.** If you only need the server to push events one way, SSE is usually simpler and has built-in browser reconnection.

**Using SSE for continuous bidirectional exchanges.** `EventSource` does not send messages to the server. Use separate HTTP commands or WebSocket when the client must exchange data continuously.

**Assuming SSE `retry` replays lost events.** `retry` only suggests the reconnect delay. Resuming requires event IDs, `Last-Event-ID`, and a data source capable of replay.

**Assuming `Last-Event-ID` guarantees exactly-once delivery.** It is the cursor the client reports having received; the application still needs idempotency and duplicate-event handling.

**Using a multicast sink as an event store.** New subscribers may miss history. Use a broker or durable storage if replay is required.

**Ignoring `EmitResult` from a sink.** Events may fail to emit because the sink terminated or emit conditions were invalid. Record and handle failures explicitly.

**Leaving buffers unbounded for slow clients.** Slow networks or browsers unable to keep up can cause queues to grow. Set limits and clear drop/replay/disconnect policies.

**Trusting data received from WebSocket.** Clients can send forged or over-privileged payloads. Authenticate, validate schemas, enforce size limits, and authorize every operation.

**Using session ID as user identity.** A session ID identifies a connection, not access rights. Use the authenticated principal and enforce business permissions.

**Relying solely on sticky sessions when scaling.** Instances can restart or clients may reconnect to another instance. Use a broker/event store and an appropriate resume mechanism.

## Self-Check

1. How do SSE and WebSocket differ in data direction and browser APIs?
2. What do the `data`, `event`, `id`, and `retry` fields mean in an SSE event?
3. Why does `Last-Event-ID` need to be paired with a replay-capable event store or broker?
4. When should you use `Flux<ServerSentEvent<T>>` instead of just returning `Flux<T>` with the SSE content type?
5. What limitation does `EventSource` have when a bearer token must be sent in a header?
6. In WebFlux, which directions do `WebSocketSession.receive()` and `session.send(...)` represent?
7. Why might `concatMap` be suitable for sequentially processing commands from a WebSocket session?
8. Does Reactive Streams backpressure propagate directly to JavaScript `EventSource` or `WebSocket`? If the server needs confirmation that the client processed an event, what else is required?
9. When running multiple instances, how do a broker and event store solve distribution and replay?
10. Which metrics help detect slow clients or failing long-lived connections?

By choosing SSE for unidirectional notification streams and WebSocket for bidirectional exchanges—while properly managing cursors, cancellation, buffers, security, and session lifecycles—a WebFlux application can push data continuously to browsers while preserving observability and resource control.
