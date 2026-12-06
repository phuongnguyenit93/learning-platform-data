# TcpClientTransport, TcpServerTransport, and WebSocket Transport

RSocket Java decouples the RSocket protocol from the underlying transport. The same application can exchange Request-Response, Fire-and-Forget, Request-Stream, or Request-Channel over TCP or WebSocket; payload and route handling do not need to be rewritten simply because the connection method changes.

In the `INTEGRATION_REALTIME_RSOCKET` module, choosing a transport affects how clients connect, how servers bind ports, the ability to traverse proxies/firewalls, and which client types can be used. RSocket Java provides `TcpClientTransport` and `TcpServerTransport` for TCP, along with `WebsocketClientTransport` and `WebsocketServerTransport` for WebSocket. This article presents how to initialize both sides, manage connection lifecycles, and choose an appropriate transport.

## 1. Where Does Transport Sit in the RSocket Architecture?

An RSocket connection can be viewed in three layers:

- **Application handler:** processes requests, routes, metadata, and business payloads.
- **RSocket protocol:** manages streams, frames, demand/backpressure, cancellation, keepalive, and interaction models.
- **Transport:** moves frames across the network. In this article, the transport is TCP or WebSocket.

```text
Java Application
  RSocketRequester / RSocket API
             |
             v
       RSocket protocol
             |
       +-----+------+
       |            |
       v            v
   TCP transport  WebSocket transport
       |            |
       +-----+------+
             |
          Network
             |
       +-----+------+
       |            |
       v            v
   TCP server   WebSocket server
       |            |
       +-----+------+
             |
       RSocket protocol
             |
       Application handler
```

The transport does not decide the interaction model. For example, Request-Channel remains a bidirectional stream whether frames are transmitted over TCP or encapsulated inside WebSocket messages.

## 2. TCP Connections with RSocket Java

TCP is a direct choice for communication between Java services or applications that can open socket connections to one another. RSocket Java uses the Netty transport to open TCP connections and transmit RSocket frames over them.

### 2.1. Server with TcpServerTransport

`TcpServerTransport` binds the address and port on which the server listens. The server must provide a `SocketAcceptor`, which is the logic that creates a responder for each new connection.

```java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

var server = RSocketServer
    .create((setup, sendingSocket) -> Mono.just(new AbstractRSocket() {
        @Override
        public Mono<Payload> requestResponse(Payload request) {
            String message;
            try {
                message = request.getDataUtf8();
            } finally {
                request.release();
            }

            return Mono.just(DefaultPayload.create("echo: " + message));
        }
    }))
    .bind(TcpServerTransport.create("0.0.0.0", 7000))
    .block();

server.onClose().block();
```

In this example, the server listens on port `7000`. `0.0.0.0` allows binding across the machine's IPv4 interfaces; in production environments, select interfaces and firewall rules according to your network architecture. When only testing locally on a personal machine, you can bind `localhost` to accept only loopback connections.

`SocketAcceptor` creates a responder for the connection. `AbstractRSocket` lets you override the interaction models you need; this example implements only Request-Response for illustration. Payloads can be reference-counted resources, so the handler releases the request after reading its data. In a real application, implement the methods corresponding to your API's interaction models.

`bind(...).block()` returns a `CloseableChannel`. `onClose().block()` keeps the server running until the channel closes. In a Spring Boot application or a container with its own lifecycle, attach the channel to the application lifecycle for controlled shutdown.

### 2.2. Client with TcpClientTransport

The client creates a transport to the server's host and port, then passes the transport to `RSocketConnector`:

```java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;
import io.rsocket.util.DefaultPayload;

RSocket socket = RSocketConnector.create()
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();

String reply = socket
    .requestResponse(DefaultPayload.create("hello"))
    .map(response -> {
        try {
            return response.getDataUtf8();
        } finally {
            response.release();
        }
    })
    .block();

socket.dispose();
```

`TcpClientTransport.create("localhost", 7000)` only describes the remote address the client needs to connect to. `RSocketConnector` executes the SETUP handshake and returns `RSocket` once connected. When the socket is no longer needed, the application must dispose/close it to release the transport and associated resources.

In reactive services, avoid calling `.block()` on an event-loop thread. The example above illustrates a console program or synchronous startup snippet; reactive applications should hold `Mono<RSocket>` and compose it into pipelines instead of blocking threads.

## 3. WebSocket Connections with RSocket Java

WebSocket runs over HTTP Upgrade and then uses WebSocket frames to transport data. RSocket Java encapsulates RSocket frames inside WebSocket messages. This transport is useful when clients run in a browser, when infrastructure only permits traffic through HTTP/HTTPS ingress, or when routing through a WebSocket-capable reverse proxy.

WebSocket does not turn RSocket into REST. After the WebSocket handshake completes, both sides still exchange RSocket frames and use the same interaction models, metadata, demand, and cancellation.

### 3.1. Server with WebsocketServerTransport

The server uses the same `SocketAcceptor` as TCP; only the transport passed to bind changes:

```java
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.WebsocketServerTransport;

var server = RSocketServer
    .create(socketAcceptor)
    .bind(WebsocketServerTransport.create("0.0.0.0", 8080))
    .block();

server.onClose().block();
```

`socketAcceptor` is the handler already defined for the application. This example binds a WebSocket server on port `8080`. Clients must use the WebSocket URI matching the endpoint exposed by the server. When using Spring Boot, the mapping path can be configured separately; when using the Netty transport directly, verify the default path or configured path in the library version in use.

### 3.2. Client with WebsocketClientTransport

The client creates a transport from a `ws://` or `wss://` URI:

```java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.WebsocketClientTransport;
import java.net.URI;

URI endpoint = URI.create("ws://localhost:8080/");

RSocket socket = RSocketConnector.create()
    .connect(WebsocketClientTransport.create(endpoint))
    .block();
```

`ws://` is unencrypted WebSocket at the transport layer; `wss://` uses TLS. The client's host, port, path, and TLS configuration must match the server's or reverse proxy's WebSocket endpoint. If the proxy exposes path `/rsocket`, the client must connect to the exact URI with that path.

## 4. Comparing TCP and WebSocket

| Criterion | TCP | WebSocket |
|---|---|---|
| Connection | Direct TCP socket | HTTP Upgrade then switch to WebSocket |
| URI/address | Host and port | `ws://` or `wss://` with path |
| Browsers | Cannot open arbitrary TCP sockets from browser JavaScript | Supported by the browser's WebSocket API |
| Network infrastructure | Requires opening and routing dedicated TCP ports | Can traverse HTTP ingress/proxies supporting Upgrade |
| Overhead | Direct framing, typically fewer encapsulation layers | Additional WebSocket framing and handshake cost |
| Routing | Typically by address and port | Can route by host/path through a reverse proxy |
| Best-fit scenarios | Service-to-service, internal networks, Java/native clients | Browser clients, HTTP/HTTPS-only environments, proxies/ingress |

There is no single best transport for every scenario. If both client and server are Java services inside a controlled network, TCP is usually simpler and more direct. If you need to communicate with browsers or traverse HTTP infrastructure, WebSocket is usually more convenient. Measure latency and throughput on the actual network path before deciding.

## 5. Using Spring Boot with TCP or WebSocket

Spring Boot can auto-configure an RSocket server from `spring.rsocket.server` properties. Example TCP server:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
```

To run the server over WebSocket, change the transport and configure the mapping path:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      port: 8080
      mapping-path: /rsocket
```

A Spring client can create an `RSocketRequester` using the matching transport:

```java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester tcpRequester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block();

RSocketRequester websocketRequester = RSocketRequester.builder()
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"))
    .block();
```

The `block()` snippets above suit synchronous startup examples. In reactive Spring applications, create the requester in an appropriate lifecycle and avoid blocking the event loop. If you need to customize the connector, use the `rsocketConnector(...)` callback on the builder to configure keepalive, Resume, or other RSocket Java settings.

`mapping-path` applies to WebSocket endpoints; TCP uses host and port to connect. When deploying clients and servers across different environments, manage host, port, path, and scheme via environment configuration rather than hardcoding them in business code.

## 6. TLS, Authentication, and Metadata

Choosing TCP or WebSocket does not replace security design. You must define how to protect the transport, authenticate peers, and authorize each route:

- For TCP, use server/transport TLS configuration when data traverses untrusted networks or infrastructure policy mandates encryption.
- For WebSocket, use `wss://` to protect the handshake and data with TLS. Reverse proxies must forward the Upgrade headers properly and preserve bidirectional connections.
- Authenticate client identity using an agreed mechanism, such as protected authentication metadata or connection-layer authentication.
- Authorize by route and action. Having a valid connection does not mean the client is permitted to invoke every handler.
- Do not put tokens or sensitive data into URL query strings or proxy logs. Protect metadata with appropriate authentication and encryption mechanisms.
- Limit payload sizes, stream counts, processing time, and send rates to reduce resource abuse risks.

For WebSocket through a proxy, check idle timeouts, connection duration limits, and socket-closing policies of the load balancer. For TCP, check firewalls, NAT timeouts, and permitted ports. RSocket KEEPALIVE is an RSocket-layer frame; it differs from TCP keepalive and transport-layer WebSocket Ping/Pong.

## 7. Connection Lifecycle and Graceful Shutdown

A transport is a resource with a lifecycle. Applications must close client and server connections on shutdown, handle connect errors, and set reasonable timeouts.

For clients:

- Create a shared connection only when multiple requests can share the same RSocket session by application design.
- Monitor `onClose`/availability and handle connection errors.
- Dispose the socket when the application or owning component stops.
- If reconnect or Resume is required, define retry/backoff and maintain session state according to implementation capabilities.

For servers:

- Bind on the interface and port appropriate for the deployment environment.
- Manage `CloseableChannel` within the application lifecycle.
- On shutdown, stop accepting new connections, give in-flight requests a suitable grace period to finish, then close the channel.
- Monitor connection counts, stream counts, handshake errors, and transport errors.

Do not open a new RSocket connection for every payload if sessions can be reused. Reuse reduces handshakes and socket overhead, but requires bounding connection counts, managing concurrency, and handling session-level errors.

## 8. Common Configuration Mistakes

- **Client and server using different transports:** a TCP client cannot connect directly to a WebSocket endpoint and vice versa.
- **Wrong host/port:** server binds only `localhost`, while clients in other containers or machines need to reach it via a network interface.
- **Wrong WebSocket path:** reverse proxy or Spring Boot uses `/rsocket`, while the client connects to `/`.
- **Using `ws://` when the endpoint requires TLS:** handshake fails; `wss://` and a proper trust chain are required.
- **Proxy does not support WebSocket Upgrade:** HTTP requests may reach ingress, but the bidirectional connection is never established.
- **Proxy timeout shorter than idle period:** the connection gets closed even though the application assumes the session is alive; coordinate KEEPALIVE with idle timeouts.
- **Not closing sockets/channels:** Netty resources, event loops, and file descriptors may outlive the application lifecycle.
- **Blocking on the event loop:** `.block()` inside reactive flows can stall other connections and streams.

## 9. Testing TCP and WebSocket

Run the same handler test suite over both transports to confirm business logic does not depend on how frames are carried:

1. Start a TCP server and connect using `TcpClientTransport`.
2. Start a WebSocket server and connect using `WebsocketClientTransport` to the exact URI/path.
3. Verify Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel.
4. Verify metadata/routing, large payloads, fragmentation, and backpressure.
5. Close the client abruptly; verify streams are cancelled and resources are released.
6. Verify timeouts, KEEPALIVE, and reconnect/Resume if enabled by the application.
7. Test TLS with valid certificates, untrusted certificates, and mismatched hostnames.
8. For WebSocket, test through the real reverse proxy/ingress, including Upgrade headers, paths, idle timeouts, and connection limits.
9. For TCP, test firewalls, port mappings, NAT, and server restart scenarios.

In production, monitor connection counts by transport, handshake latency, connect failures, socket lifetime, active stream counts, throughput, protocol errors, and reconnect counts. Do not test only on localhost; real network paths with proxies, TLS termination, and timeouts can exhibit different behavior.

## 10. Conclusion

`TcpClientTransport` and `TcpServerTransport` provide direct TCP connections for Java applications; `WebsocketClientTransport` and `WebsocketServerTransport` carry RSocket frames over WebSocket, convenient for browsers and HTTP infrastructure. Both use the same RSocket protocol and application handlers. Choose the transport based on your network environment and client types, configure host/port/path/TLS consistently, manage socket/channel lifecycles, and test through the exact proxy or network path used in deployment.
