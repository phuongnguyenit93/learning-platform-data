# Creating a Client Connection with RSocketConnector

In RSocket Java, **RSocketConnector** is the starting point for establishing a connection from a client to a responder. The connector configures the transport, SETUP information, MIME types, keepalive, leasing, resumption, and how the client handles reverse requests from the peer. Once connected successfully, the application receives an RSocket object to invoke request-response, fire-and-forget, request-stream, or request-channel.

This lesson focuses on creating and managing connections at the RSocket Java layer. It forms the foundation for implementing Java and Spring Boot clients/servers over TCP or WebSocket, bidirectional exchange, connection lifecycle control, and preparing for realtime features.

After this lesson, you will be able to:

- Explain the role of RSocketConnector and distinguish it from RSocketRequester.
- Choose an appropriate ClientTransport for TCP or WebSocket.
- Configure the SETUP payload, data MIME type, metadata MIME type, and keepalive.
- Create connections asynchronously using connect and use the RSocket API.
- Register a client-side SocketAcceptor to receive reverse requests from the server.
- Manage connection closing, connection errors, resumption, and leasing.
- Test the connection process and interactions after connecting successfully.

## 1. Where Does RSocketConnector Sit in the Architecture?

RSocket is a bidirectional communication protocol. Once a connection is established, both peers can send requests using the supported interaction models. On the Java client side, RSocketConnector configures the handshake process and creates an RSocket session.

A basic connection flow:

~~~mermaid
flowchart TD
    A[Application client] --> B[RSocketConnector]
    B --> C[SETUP configuration]
    B --> D[ClientTransport]
    D --> E[TCP or WebSocket]
    E --> F[Remote RSocket server]
    F --> G[SETUP accepted]
    G --> H[RSocket connection]
    H --> I[Request-response]
    H --> J[Fire-and-forget]
    H --> K[Request-stream]
    H --> L[Request-channel]
~~~

Key components:

| Component | Role |
|---|---|
| RSocketConnector | Configures and initiates client-side connections |
| ClientTransport | Selects how data is transported, such as TCP or WebSocket |
| SETUP frame | Exchanges initial configuration between the two peers |
| SocketAcceptor | Handles requests that the peer sends back to the client |
| RSocket | API used after the connection is established |
| RSocketRequester | High-level Spring API for sending objects, routes, and metadata |

RSocketConnector is the low-level API of RSocket Java. It works directly with Payload and RSocket. Spring's RSocketRequester builds on top of this layer and adds DTO conversion, routing, metadata, and more convenient APIs.

Choose RSocketConnector when you need fine-grained control over the connection or want to work directly with the protocol API. Choose RSocketRequester when a Spring application primarily exchanges objects and wants the framework to manage serialization.

## 2. Choosing a ClientTransport

The connector does not decide the network address on its own. The application supplies a ClientTransport to specify where and how to connect.

### TCP Connection

TCP is suitable for communication between services or Java applications within a backend network:

~~~java
ClientTransport transport =
    TcpClientTransport.create("localhost", 7000);

Mono<RSocket> connection =
    RSocketConnector.create()
        .connect(transport);
~~~

TcpClientTransport creates a transport that connects to a host and port. The transport manages establishing the network connection; RSocketConnector then performs the RSocket SETUP handshake over that transport.

### WebSocket Connection

WebSocket is useful when RSocket must traverse web infrastructure or communicate with browser applications:

~~~java
ClientTransport transport =
    WebsocketClientTransport.create(
        URI.create("ws://localhost:8080/rsocket")
    );

Mono<RSocket> connection =
    RSocketConnector.create()
        .connect(transport);
~~~

The WebSocket address must point to the endpoint configured by the server to serve RSocket. When traversing untrusted networks, use WSS instead of WS to encrypt the link and verify the server.

### Transport Comparison

| Criterion | TCP | WebSocket |
|---|---|---|
| Address | Host and port | URI and endpoint path |
| Common use | Service-to-service, backend | Web apps, gateways, web environments |
| Overhead | Fewer encapsulation layers | Has WebSocket framing layer |
| Web infrastructure compatibility | Requires direct TCP support | Easily traverses WebSocket-capable proxies |
| Transport protection | TLS depending on transport configuration | WSS uses TLS |

The same RSocket interaction can run over different transports if both sides support that transport and agree on connection configuration.

## 3. Configuring SETUP Before Connecting

When opening a new RSocket connection, the requester sends a SETUP frame. This frame provides information so both sides agree on how to interpret payloads and maintain the connection.

Key details include:

- Data MIME type: format of the data region in payloads.
- Metadata MIME type: metadata format used on the connection.
- Setup payload: initial information sent by the client to the server.
- Keepalive interval and max lifetime: configuration for checking connection liveness.
- Feature flags such as leasing or resumption when enabled.

Example connector configuration:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .setupPayload(
        DefaultPayload.create(
            "{\"client\":\"order-service\",\"version\":1}"
        )
    )
    .dataMimeType("application/json")
    .metadataMimeType(
        WellKnownMimeType
            .MESSAGE_RSOCKET_COMPOSITE_METADATA
            .getString()
    )
    .keepAlive(
        Duration.ofSeconds(20),
        Duration.ofMinutes(2)
    );
~~~

In this example:

- Setup payload sends client identification information at connection open time.
- Data MIME type indicates that payload data uses JSON.
- Metadata MIME type declares Composite Metadata so a single payload can carry multiple independent metadata entries.
- Keepalive sends periodic signals and defines the maximum time to wait for an active peer.

The setup payload is not a business request. It is sent once during connection establishment. If you need to send a route, tenant, or correlation ID per request, pass metadata on each individual payload.

### Data MIME Type and Metadata MIME Type

The two MIME types have distinct roles:

| MIME type | Description | Example |
|---|---|---|
| Data MIME type | How business content is decoded | application/json |
| Metadata MIME type | How the metadata region is decoded | message/x.rsocket.composite-metadata.v0 |
| Routing entry MIME type | Route format within Composite Metadata | message/x.rsocket.routing.v0 |
| Authentication entry MIME type | Authentication information format | message/x.rsocket.authentication.v0 |

If the client declares JSON while the server decodes data in another format, deserialization can fail or produce corrupted data. Both sides must agree on MIME types and codecs.

If only a single simple metadata type is used, you can declare the corresponding metadata MIME type. If requests need routing alongside authentication, tracing, or custom metadata, Composite Metadata is generally more appropriate.

## 4. Creating a Connection with connect

The connect method accepts a ClientTransport and returns Mono<RSocket>:

~~~java
Mono<RSocket> connection =
    RSocketConnector.create()
        .connect(
            TcpClientTransport.create("localhost", 7000)
        );
~~~

Mono represents an asynchronous operation: connecting may succeed and emit an RSocket, or terminate with an error. Only when there is a subscriber does the connection process execute.

Example of using the connection to send a request-response:

~~~java
Mono<String> response =
    RSocketConnector.create()
        .dataMimeType("application/json")
        .connect(
            TcpClientTransport.create("localhost", 7000)
        )
        .flatMap(socket ->
            socket.requestResponse(
                DefaultPayload.create(
                    "{\"orderId\":\"order-42\"}"
                )
            )
            .map(payload -> {
                try {
                    return payload.getDataUtf8();
                } finally {
                    payload.release();
                }
            })
            .doFinally(signal -> socket.dispose())
        );
~~~

This example opens a connection, sends one request, and closes the socket after the interaction ends. It works well for illustrating a single-call lifecycle. Realtime applications usually keep connections open longer and reuse the socket across many requests instead of reconnecting for every operation.

Do not call block on an event loop or inside a reactive pipeline serving requests. If you need to await connection in a simple startup program, you can block at the bootstrap boundary; in reactive applications, compose Mono<RSocket> into the application lifecycle.

### A Connection Is a Resource with a Lifecycle

Once connect succeeds, the application is responsible for managing the RSocket:

- Reuse the connection for appropriate interactions.
- Monitor closed or error states.
- Stop issuing new requests when the connection is no longer available.
- Call dispose when the application no longer uses the connection.
- Do not hold a Payload or ByteBuf beyond its ownership lifecycle.

RSocket provides onClose to observe when the connection closes. It can be combined with logging and metrics to track lifecycle:

~~~java
connection.subscribe(socket -> {
    socket.onClose()
        .doFinally(signal ->
            log.info("RSocket connection closed: {}", signal)
        )
        .subscribe();

    // Pass socket to the application's connection management component.
});
~~~

In a real application, a connection management component should own the subscription and close the socket when the application context stops. Avoid creating multiple independent subscriptions from the same connection Mono unintentionally, as each execution can create a separate connection.

## 5. Configuring a Client-Side SocketAcceptor

RSocket is a bidirectional protocol. After a connection is established, the server can also initiate requests back to the client. To receive those reverse requests, the client provides a SocketAcceptor to the connector.

Example configuring a simple handler:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .acceptor((setup, sendingSocket) ->
        Mono.just(new AbstractRSocket() {
            @Override
            public Mono<Payload> requestResponse(Payload payload) {
                String message;

                try {
                    message = payload.getDataUtf8();
                } finally {
                    payload.release();
                }

                return Mono.just(
                    DefaultPayload.create("client received: " + message)
                );
            }
        })
    );
~~~

SocketAcceptor is invoked during connection establishment. It receives the SETUP information and an RSocket representing the sending side, then returns an RSocket handler that the peer can invoke.

In this example, the client provides an implementation handling reverse request-response. The server can use its sending RSocket to send request-response calls to the client once the connection is ready.

If the client only needs to call the server and does not need the server to call back, you can use the default acceptor or omit configuring a handler depending on the library version.

Do not confuse RSocketConnector's SocketAcceptor with the server-side handler. The acceptor on the connector belongs to the client side and handles interactions initiated back toward the client by the peer.

## 6. Invoking Interactions After Connecting

After obtaining an RSocket, the application can use the APIs corresponding to the four interaction models:

~~~java
Mono<Payload> oneResponse =
    socket.requestResponse(
        DefaultPayload.create("{\"id\":\"42\"}")
    );

Mono<Void> noResponse =
    socket.fireAndForget(
        DefaultPayload.create("{\"event\":\"opened\"}")
    );

Flux<Payload> responseStream =
    socket.requestStream(
        DefaultPayload.create("{\"symbol\":\"ACME\"}")
    );

Flux<Payload> channel =
    socket.requestChannel(
        requestPublisher
    );
~~~

| API | Model | Return type |
|---|---|---|
| requestResponse | One request, at most one response | Mono<Payload> |
| fireAndForget | One request, no response payload | Mono<Void> |
| requestStream | One request, multiple responses | Flux<Payload> |
| requestChannel | One request stream and one response stream | Flux<Payload> |

Payload is a low-level data type. The application must encode data and metadata according to the declared MIME types. When receiving a Payload, decode its contents and release it at the right time to avoid memory leaks from reference counting.

If using Spring's RSocketRequester, the framework can convert DTOs and metadata for the application. You do not need to manipulate Payload directly unless you need low-level protocol control.

## 7. Keepalive and Detecting Dead Connections

RSocket has KEEPALIVE frames so peers can check whether a connection is still alive. The connector configures two intervals:

- Keepalive interval: the interval between keepalive transmissions.
- Max lifetime: the maximum duration a peer can go without sending keepalive before the connection is considered dead.

Example:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .keepAlive(
        Duration.ofSeconds(20),
        Duration.ofMinutes(2)
    );
~~~

If no keepalive is received within max lifetime, the connection may be closed. Values should balance failure detection speed against the overhead of sending periodic signals.

Keepalive is not a business heartbeat. It does not indicate that a specific request was processed, nor does it replace response payloads. If the application needs to know whether a device or process is healthy, design a separate business-level heartbeat.

## 8. Leasing: Initiating Requests Only When Quota Is Available

The connector can enable leasing so the requester obeys quotas issued by the responder:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .lease(spec ->
        spec.maxPendingRequests(128)
    );
~~~

When leasing is enabled, the connector sends the leasing support flag in SETUP and manages the number of requests allowed to be initiated based on LEASE frames from the peer.

maxPendingRequests limits the number of requests waiting for a lease on the requester side. It is not the quota granted by the server. The server must configure a LeaseSender to issue TTLs and request counts appropriate for its capacity.

Leasing controls how many new interactions can start within a time window. Backpressure still regulates how many response items the requester requests within a stream. The two mechanisms solve different problems.

## 9. Resumption and Connection Recovery

TCP or WebSocket connections can experience temporary interruptions. RSocket supports resumption so two peers can continue a session if both sides are configured and retain sufficient required state.

Resumption can be enabled on the connector:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .resume();
~~~

Resumption differs from creating a new connection:

| Mechanism | Behavior |
|---|---|
| Reconnect | Creates a new connection/session after the old connection fails |
| Resumption | Attempts to restore the previous RSocket session and continue interactions from saved state |

Resumption requires support from both peers and depends on session retention time, resume tokens, buffers, and implementation configuration. If the session has expired or required continuation data is no longer in the buffer, resumption can fail.

Do not assume that enabling resume guarantees every business request executes exactly once. For write commands, you still need idempotency keys and business state recovery mechanisms. For event streams, you need cursors or sequence numbers to handle duplicates and missed data gaps.

If resumption fails, the application can create a new connection according to a retry/backoff policy. Retrying by creating a new session does not mean resuming at the exact position of the old stream.

## 10. Fragmentation and Large Payloads

RSocket can split large payloads into multiple fragments when fragmentation is configured appropriately. RSocketConnector can configure the maximum fragment size via the library version's fragment API.

Fragmentation helps transmit large payloads across transport frame limits, but it does not replace data size control. The application still needs to:

- Limit request and response sizes.
- Choose a fragment size suitable for the transport.
- Avoid creating unnecessarily large objects.
- Handle timeouts and cancellation during long transfers.
- Test oversized payloads and peers that do not support the corresponding configuration.

For large data or continuous streams, consider request-stream or request-channel instead of packing all data into a single payload.

## 11. Interceptors and Connection Observability

RSocket Java allows registering interceptors to observe or augment behavior at different layers. Interceptors can serve to:

- Record when connections are created and closed.
- Measure request-response durations.
- Attach trace context.
- Record transport errors or interaction errors.
- Collect the count of active streams.

Do not log sensitive payloads, access tokens, or personal data. Use correlation IDs and trace IDs to link logs across client, server, and downstream services.

Useful metrics:

| Metric | Meaning |
|---|---|
| Connection attempts | Number of connection creation attempts |
| Connection success/failure | Number of successful and failed connections |
| Connection lifetime | How long a connection stays open |
| Active interactions | Number of currently active interactions |
| Request latency | Time to complete a request |
| Reconnect/resume attempts | Number of recovery attempts |
| Keepalive timeout | Number of connections closed due to missing keepalives |
| Payload size | Size of data and metadata |

Interceptors should be lightweight and never block the event loop. If logs or metrics must be shipped to external systems, use an asynchronous pipeline with bounded queues.

## 12. Handling Errors During Connect

Connections can fail before an RSocket session is created. Common causes include:

- Incorrect host or port.
- Server not running or not listening.
- TCP/WebSocket handshake failure.
- Server rejecting SETUP due to incompatible MIME types or configuration.
- Authentication or setup validation failure.
- Timeout during connection establishment.
- Transport closing mid-handshake.

Errors can be handled with Reactor:

~~~java
Mono<RSocket> connection =
    RSocketConnector.create()
        .connect(
            TcpClientTransport.create("localhost", 7000)
        )
        .doOnError(error ->
            log.error("Cannot establish RSocket connection", error)
        );
~~~

If retrying, retry only potentially transient errors and configure limits with backoff:

~~~java
Mono<RSocket> connection =
    RSocketConnector.create()
        .connect(
            TcpClientTransport.create("localhost", 7000)
        )
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(500))
                .filter(this::isTransientConnectionFailure)
        );
~~~

Do not retry indefinitely with a fixed delay. When the server is overloaded, aggressive retries can worsen the situation. You can combine jitter, attempt limits, and an application-level circuit breaker.

Distinguish connect errors from interaction errors after connecting. If connect succeeds but request-response emits an error, the issue may lie in the route, payload, permissions, or business processing.

## 13. Connection Security

RSocketConnector establishes connections, but it does not replace application security policies. When deploying over untrusted networks:

- Use TLS for TCP or WSS for WebSocket.
- Verify server certificates and identity.
- Use authentication metadata via an extension or an appropriate Spring Security mechanism.
- Do not treat client-sent setup payloads or metadata as authenticated proof.
- Limit payload and metadata sizes.
- Never log credentials.
- Check permissions on every route and resource.

The setup payload may carry version info or client identifiers, but should not hold plaintext secrets. Authentication must be handled by a security mechanism designed for that purpose.

## 14. Combining RSocketConnector with Spring RSocketRequester

If the application uses Spring, you can configure RSocketConnector via RSocketRequester.Builder:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector ->
        connector
            .keepAlive(
                Duration.ofSeconds(20),
                Duration.ofMinutes(2)
            )
            .lease(spec ->
                spec.maxPendingRequests(128)
            )
    )
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .tcp("localhost", 7000);
~~~

RSocketRequester manages DTO conversion, routing, and metadata. The rsocketConnector callback lets you customize lower-level connection settings.

Then send requests using the Spring API:

~~~java
Mono<OrderView> order = requester
    .route("orders.get")
    .data(new GetOrderRequest("order-42"))
    .retrieveMono(OrderView.class);
~~~

This is well suited when most of the application works with DTOs. Use RSocketConnector directly when you need the low-level RSocket API, manual Payload management, or custom connection behavior.

## 15. Testing Connection Creation and Management

Tests should separate connector configuration, transport, and interactions.

### Testing Successful Connection

With a test server listening, create a connector and verify the Mono emits an RSocket:

~~~java
StepVerifier.create(
    RSocketConnector.create()
        .connect(TcpClientTransport.create("localhost", 7000))
)
.assertNext(socket -> {
    assertThat(socket.availability()).isGreaterThan(0.0);
    socket.dispose();
})
.verifyComplete();
~~~

### Testing Unavailable Server

When the transport cannot connect, the Mono must terminate with an error rather than emitting an RSocket:

~~~java
StepVerifier.create(
    RSocketConnector.create()
        .connect(TcpClientTransport.create("localhost", 7999))
)
.expectError()
.verify();
~~~

### Testing Lifecycle

Beyond successful connection, verify:

- When the client disposes the socket, transport resources are released.
- onClose signals when the connection closes.
- Keepalive timeouts are detected as configured.
- SETUP payload and MIME types are understood consistently by both sides.
- The client acceptor handles reverse requests if the application uses bidirectional communication.
- Resumption works when both peers support it and the session remains valid.
- Connect errors and interaction errors are distinguished in logs/metrics.

Integration tests should run with the actual transport the system will use. A TCP test does not prove a WebSocket endpoint is configured correctly.

## 16. Connection Setup Workflow in an Application

When implementing an RSocket client, proceed in order:

1. Choose the transport and endpoint address.
2. Agree on data MIME type and metadata MIME type with the server.
3. Define the setup payload to send when opening the session.
4. Configure keepalive according to network characteristics and dead-connection detection requirements.
5. Decide whether a client SocketAcceptor is needed for reverse requests.
6. Enable leasing or resumption if required by the system and supported by both peers.
7. Call connect asynchronously and handle setup errors.
8. Reuse the RSocket for interactions over an appropriate lifecycle.
9. Monitor onClose, dispose on shutdown, and collect metrics.
10. Test transport, SETUP, interactions, cancellation, and recovery.

RSocketConnector provides control over client-side connection establishment. When transport, SETUP, MIME types, and lifecycle are configured consistently, an application can use a long-lived RSocket session for multiple interaction types and bidirectional communication.

## Key Takeaways

- RSocketConnector establishes client-side RSocket connections through a ClientTransport.
- connect returns Mono<RSocket>, so connection establishment is asynchronous and only runs when subscribed.
- SETUP declares MIME types, setup payload, keepalive, and connection capabilities.
- SocketAcceptor on the connector handles requests sent back to the client by the peer.
- RSocket is a low-level API; Spring's RSocketRequester adds DTO conversion, routing, and metadata.
- Keepalive checks connection liveness and does not replace a business heartbeat.
- Leasing limits new interactions; resumption attempts to restore a previous session.
- Always manage dispose/onClose, connect errors, timeouts, and transport security.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
- [RSocket Java — RSocketConnector](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/core/RSocketConnector.html)
- [RSocket Java — RSocket](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/core/RSocket.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
