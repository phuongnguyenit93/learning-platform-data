# Initializing the Requester with Builder and Choosing TCP or WebSocket

`RSocketRequester` is Spring's client-side API for sending RSocket requests without manually building frames or directly manipulating `Payload`. The builder helps configure codecs, MIME types, data in SETUP, and `RSocketConnector` options; the client then chooses either the TCP or WebSocket transport to open the connection.

In the `INTEGRATION_REALTIME_RSOCKET` module, the same `RSocketRequester` can invoke Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel. Choosing TCP or WebSocket only determines how the connection is established and how frames are transported. Routes, payloads, metadata, and interaction models are still handled at the RSocket/Spring layer.

## 1. Role of RSocketRequester.Builder

`RSocketRequester.Builder` is where pre-connection settings are prepared. An initialization flow typically includes:

1. Selecting `RSocketStrategies` and codecs to convert DTOs into payloads and vice versa.
2. Selecting MIME types for data and metadata.
3. Declaring information sent in SETUP if the server needs session initialization data.
4. Customizing `RSocketConnector` for keepalive, Resume, or other protocol settings.
5. Choosing the transport via `connectTcp(...)`, `connectWebSocket(...)`, or `connect(...)` with a custom transport.

```text
RSocketRequester.builder()
          |
          +-- RSocketStrategies / codecs
          +-- data MIME type / metadata MIME type
          +-- SETUP route, data, metadata
          +-- RSocketConnector options
          |
          v
   connectTcp(...)  or  connectWebSocket(...)
          |
          v
   Mono<RSocketRequester>
          |
          v
   requester.route(...).retrieveMono / retrieveFlux / send
```

Builder settings belong to the connection creation process. `route(...)` is called after obtaining a requester to route each business interaction. Do not confuse `setupRoute(...)` with `route(...)`: `setupRoute` is metadata of the SETUP frame when opening a session, whereas `route` is the route of each individual request after the connection has been established.

## 2. Initializing a Requester over TCP

TCP is suitable when the client and server are Java/native applications that can open sockets directly to each other's host and port, commonly seen in internal networks or service-to-service communication.

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectTcp("rsocket-service", 7000);
```

`connectTcp(host, port)` returns a `Mono<RSocketRequester>`. The connection is only established when the publisher is subscribed to. In a reactive application, keep this publisher and compose it into the processing flow instead of calling `block()` on an event-loop thread.

If a synchronous requester is needed in a console program or an application initialization step running outside the event loop, you can await the connection:

```java
RSocketRequester requester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block();
```

In a production environment, the host and port should come from environment-specific configuration. Do not hardcode `localhost` if the server runs in another container or machine; `localhost` always refers to the machine/container running the client itself.

## 3. Initializing a Requester over WebSocket

WebSocket is suitable when the client runs in a browser or the connection needs to pass through an HTTP ingress/reverse proxy that supports WebSocket Upgrade. The client passes a full URI consisting of scheme, host, port, and path:

```java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

URI endpoint = URI.create("wss://api.example.com/rsocket");

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectWebSocket(endpoint);
```

`ws://` uses unencrypted WebSocket at the transport layer; `wss://` protects the connection with TLS. The URI must point to the exact WebSocket endpoint exposed by the server or reverse proxy. If the server maps the `/rsocket` path, the client must use that exact path.

Example of a local WebSocket connection without TLS:

```java
RSocketRequester requester = RSocketRequester.builder()
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"))
    .block();
```

A WebSocket connection still carries RSocket frames after the Upgrade handshake completes. Spring handlers, route metadata, and interaction models do not need to change just because the client switches from TCP to WebSocket.

## 4. Configuring the Builder Before Connecting

The builder allows configuring codecs and MIME types. This helps both sides agree on how to encode data and metadata.

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;

RSocketRequester.Builder builder = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON);

Mono<RSocketRequester> requesterMono = builder
    .connectTcp("rsocket-service", 7000);
```

`dataMimeType(...)` declares the format of the payload data, such as JSON. Metadata has its own MIME type; when using routing or composite metadata, ensure the client and server have compatible `RSocketStrategies` configurations. Do not arbitrarily change the metadata MIME type if the server is expecting a different metadata format.

### 4.1. RSocketStrategies and Codecs

`RSocketStrategies` groups encoders, decoders, and supporting components for message conversion. In a Spring Boot application, strategies are auto-configured based on the classpath and application configuration; they can be customized when custom codecs or specialized data types are needed.

Example of creating strategies and passing them to the builder:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new CustomEventEncoder()))
    .decoders(decoders -> decoders.add(new CustomEventDecoder()))
    .build();

RSocketRequester.Builder builder = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON);
```

`CustomEventEncoder` and `CustomEventDecoder` are examples of application-provided codecs. Only add codecs when required by the application's formats or data types; for ordinary JSON DTOs, Spring Boot's default configuration is usually sufficient.

### 4.2. Initialization Data in SETUP

SETUP is sent when the client creates a logical connection. A route, data, or metadata can be attached so the server receives client/session initialization information:

```java
RSocketRequester.Builder builder = RSocketRequester.builder()
    .setupRoute("client.connect")
    .setupData(new ClientInfo("dashboard", "2.4"));
```

If custom metadata is needed, use `setupMetadata(value, mimeType)` with a MIME type that the server understands. SETUP only occurs when creating the connection; do not use it to send per-request changing information. Data such as `deviceId`, filters, or commands should reside in the route/payload of the corresponding interaction.

### 4.3. Customizing RSocketConnector

The builder allows customizing the underlying connector. For example, configuring the KEEPALIVE interval and the maximum time to wait for a peer response:

```java
import java.time.Duration;

RSocketRequester.Builder builder = RSocketRequester.builder()
    .rsocketConnector(connector -> connector.keepAlive(
        Duration.ofSeconds(20),
        Duration.ofSeconds(90)
    ));
```

This callback can be used to configure features supported by RSocket Java in the project's version, such as Resume or fragmentation. Parameters must be appropriate for the server and network infrastructure. KEEPALIVE helps detect an unresponsive peer; it does not replace business-level retries or the application's reconnection policy.

## 5. Choosing Transport by Environment

| Criterion | TCP | WebSocket |
|---|---|---|
| Builder API | `connectTcp(host, port)` | `connectWebSocket(URI)` |
| Address | Host and port | `ws://` or `wss://` URI with path |
| Typical client | Java service, native application | Browser, application behind HTTP ingress |
| Infrastructure | Must allow TCP connections to the service port | Proxy/ingress must support HTTP Upgrade and maintain bidirectional connections |
| TLS | Configure TLS for TCP transport as required | Use `wss://` and an appropriate trust chain |
| Routing | Host/port | Host/path, convenient for reverse proxies |

Choose TCP when services control the network path and want a direct connection. Choose WebSocket when a browser client is needed or traffic must pass through existing HTTP infrastructure. WebSocket adds an HTTP handshake and WebSocket framing; TCP has fewer encapsulation layers. Actual performance also depends on TLS, proxies, payload size, stream count, and network latency, so it should be measured in the deployment environment.

The client-side transport must match the server-side endpoint. A TCP client cannot connect to a WebSocket endpoint, and a WebSocket client cannot connect to a TCP port simply because both use the RSocket protocol.

## 6. Using One Builder for Shared Configuration

If the application supports both TCP and WebSocket depending on the environment, you can construct a builder with shared codec/connector configuration and choose the transport at the connection step:

```java
RSocketRequester.Builder baseBuilder = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .rsocketConnector(connector -> connector.keepAlive(
        Duration.ofSeconds(20),
        Duration.ofSeconds(90)
    ));

Mono<RSocketRequester> connectTcp = baseBuilder
    .connectTcp("rsocket-service", 7000);

Mono<RSocketRequester> connectWebSocket = baseBuilder
    .connectWebSocket(URI.create("wss://api.example.com/rsocket"));
```

This illustrates sharing common options. In a real application, check how the builder is used in the running Spring version; avoid mutating builder state concurrently from multiple threads or sharing a mutable builder across uncontrolled initializations. You can create a new builder from a factory for each connection if separate configurations are needed.

If a custom transport is required, the builder can also connect via the API that accepts a `ClientTransport`. This is useful when you need to configure TLS, the Netty client, or a specialized transport that the two TCP/WebSocket convenience methods cannot express.

## 7. Managing the Connection Mono and Requester Lifecycle

The `connectTcp`, `connectWebSocket`, and `connect` methods return a publisher. This means:

- No connection is created until it is subscribed to.
- DNS errors, connection refused, TLS handshake, or SETUP errors can occur upon subscription.
- You should not create a new connection for each message if multiple requests can share a single session.
- You must determine which component owns the requester and is responsible for closing the connection on shutdown.

In a reactive application, the requester can be composed into the pipeline:

```java
Mono<DeviceStatus> loadStatus(String deviceId) {
    return requesterMono.flatMap(requester ->
        requester.route("devices.{deviceId}.status.get", deviceId)
            .data(new StatusQuery())
            .retrieveMono(DeviceStatus.class)
    );
}
```

If a requester is created once and reused, manage it as an application-level or component-level resource. When the application stops, close the underlying RSocket according to the API of the Spring/RSocket Java version in use; do not leave the socket alive beyond the lifecycle of the owning component.

Example of synchronous initialization inside a component with a lifecycle:

```java
@Component
public class DeviceClient implements DisposableBean {
    private final RSocketRequester requester;

    public DeviceClient(RSocketRequester.Builder builder) {
        this.requester = builder
            .connectTcp("rsocket-service", 7000)
            .block();
    }

    public Mono<DeviceStatus> status(String deviceId) {
        return requester.route("devices.{deviceId}.status.get", deviceId)
            .data(new StatusQuery())
            .retrieveMono(DeviceStatus.class);
    }

    @Override
    public void destroy() {
        requester.rsocket().dispose();
    }
}
```

This example uses blocking in the constructor to illustrate owning a connection at startup; it is only suitable when initialization does not run on an event-loop thread and the application can accept waiting for the connection. For systems requiring non-blocking startup, manage `Mono<RSocketRequester>` and the corresponding asynchronous lifecycle. The exact way to close the requester should be verified against the project's Spring Framework/RSocket Java version.

## 8. Handling Connection Errors and Reconnecting

Errors when creating a requester can stem from DNS, port, WebSocket path, TLS, proxy, an unready server, or a rejected SETUP. Classify errors and limit retries:

```java
Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
    .connectTcp("rsocket-service", 7000)
    .retryWhen(Retry.backoff(3, Duration.ofSeconds(1))
        .maxBackoff(Duration.ofSeconds(8))
        .jitter(0.5));
```

This is a retry for establishing the initial requester. It does not automatically recreate every in-flight request if a connection is established and then lost. Reconnecting after a disconnect is a separate lifecycle policy; you must decide whether to create a new session or attempt Resume, how to restore subscriptions, and how to handle commands the server may have already executed before the connection dropped.

Do not retry infinitely with a fixed interval. Use backoff, jitter, attempt limits, and connection state observability to prevent many clients from simultaneously flooding a newly recovered server.

## 9. Using the Requester After Connecting

Once you have an `RSocketRequester`, business calls are independent of the chosen transport:

```java
// Request-Response
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class);

// Fire-and-Forget
Mono<Void> sent = requester
    .route("devices.{deviceId}.telemetry.publish", deviceId)
    .data(event)
    .send();

// Request-Stream
Flux<TelemetryReading> readings = requester
    .route("devices.{deviceId}.telemetry.watch", deviceId)
    .data(new WatchRequest())
    .retrieveFlux(TelemetryReading.class);

// Request-Channel
Flux<DeviceUpdate> updates = requester
    .route("devices.{deviceId}.control.channel", deviceId)
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceUpdate.class);
```

These calls demonstrate the four interaction models. `retrieveMono` fits a single result, `send()` sends without needing a response payload, `retrieveFlux` receives a response stream; Request-Channel takes an input publisher in `.data(...)` and receives an output `Flux`. If you switch from TCP to WebSocket, these routes and calls remain unchanged.

## 10. Common Configuration Mistakes

- **Wrong scheme or transport:** using `connectTcp` for a WebSocket endpoint or using `ws://` when the server requires `wss://`.
- **Wrong WebSocket path:** client connecting to `/` while the server/ingress exposes `/rsocket`.
- **Wrong host in containers:** `localhost` pointing to the client container rather than the server container.
- **Incompatible codecs:** client sending JSON while the server decodes using another MIME type or codec.
- **Confusing SETUP metadata with request routes:** `setupRoute` is only sent when opening the session and does not route subsequent requests.
- **Not subscribing to the connect Mono:** the requester has not been created yet, but the code already tries to use it.
- **Blocking on the event loop:** `.block()` can stall the reactive scheduler.
- **Unbounded retries:** many clients reconnecting simultaneously put heavy load on the server.
- **Not closing the socket:** connections and Netty resources remain alive after the component stops.

## 11. Testing Requester Initialization

You should test both the builder and the network path:

1. Start a TCP RSocket server and connect using `connectTcp(host, port)`.
2. Start a WebSocket endpoint and connect using `connectWebSocket(uri)` with the exact path.
3. Verify that SETUP route/data/metadata are received properly by the server.
4. Verify codecs and MIME types using DTOs on both sides.
5. Invoke the four interaction models through the requester and verify the corresponding response types.
6. Verify error handling when the server is down, or with a wrong port, wrong path, or invalid TLS certificate.
7. Verify that initial retries are bounded and do not create excess connections.
8. Close the requester/component; confirm sockets and transport resources are released.
9. Run WebSocket through an actual reverse proxy to verify Upgrade, path, TLS, and idle timeouts.

In production, monitor connection establishment time, connect failures by transport, SETUP errors, active requester count, reconnect count, session lifetime, and connection close errors. Do not log authentication credentials or sensitive metadata during diagnostics.

## 12. Conclusion

`RSocketRequester.builder()` creates shared configuration for codecs, MIME types, SETUP, and `RSocketConnector`; `connectTcp(host, port)` opens a TCP connection, while `connectWebSocket(uri)` opens a WebSocket connection by URI/path. Connection methods return `Mono<RSocketRequester>`, so subscriptions, initialization errors, and socket lifecycles must be managed explicitly. Choose TCP for direct service-to-service connections and WebSocket for browsers or HTTP infrastructure, then test codecs, SETUP, TLS, proxies, and graceful shutdown in the actual deployment environment.