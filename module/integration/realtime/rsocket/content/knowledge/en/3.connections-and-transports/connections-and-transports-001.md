# TCP and WebSocket in the RSocket Transport Architecture

RSocket defines how two applications exchange asynchronous, bidirectional, and flow-controlled messages. For those messages to travel across the network, RSocket needs a transport layer. TCP and WebSocket are two common choices in Java and Spring applications.

The transport answers the question of how data is carried over a network connection. It does not determine whether the application uses request-response, fire-and-forget, request-stream, or request-channel. The interaction models belong to the RSocket protocol and retain their semantics when switching from TCP to WebSocket. Therefore, the choice of transport mainly depends on the network environment, client type, proxy infrastructure, and security requirements of the system.

## 1. Where Does the Transport Fit in the RSocket Architecture?

An RSocket system can be viewed in the following layers:

```mermaid
flowchart TB
    A[Business Logic] --> B[RSocket API or Spring Messaging]
    B --> C[RSocket Protocol<br/>setup, payload, metadata, request, stream]
    C --> D{Transport}
    D --> E[TCP]
    D --> F[WebSocket]
    E --> G[IP Network]
    F --> H[WebSocket Channel over TCP/IP]
```

The application initiates an RSocket interaction, such as sending a request to fetch an order status. The RSocket library packages the interaction into frames according to the protocol. The transport moves those frames across the network connection to the other side. On the receiving side, the transport delivers the data to the RSocket implementation to decode the frames and dispatch the interaction to a handler.

With TCP, RSocket uses a direct TCP connection. With WebSocket, RSocket uses a WebSocket connection as a bidirectional channel. WebSocket itself runs over TCP, but provides an HTTP handshake mechanism and WebSocket framing suitable for web environments.

A key point to remember is that WebSocket does not replace the RSocket protocol. A regular WebSocket connection only becomes an RSocket channel when both ends use an RSocket implementation and perform the RSocket setup flow after the transport has been established.

## 2. RSocket over TCP

TCP is a connection-oriented transport protocol that provides a reliable, ordered byte stream. Before sending application data, two machines establish a TCP connection to each other's IP address and port. TCP handles transmitting bytes, reordering arriving data, and detecting certain connection-loss conditions.

TCP does not inherently understand application message boundaries. A single write on the sender side does not necessarily correspond to a single read on the receiver side. The RSocket implementation must frame the data according to the protocol to distinguish frames on the TCP byte stream. Developers using the RSocket API typically do not need to handle this framing themselves.

### Connection Establishment Flow

When using RSocket over TCP, the general sequence is as follows:

1. The client opens a TCP connection to the server's address and port.
2. After TCP connects successfully, the client and server perform the RSocket setup exchange, including the `SETUP` frame and required initialization information.
3. Once the RSocket session is established, both sides can send interactions and metadata over that connection.
4. The connection is kept open to serve multiple interactions; it closes when one side actively closes it or when a network error renders the connection unusable.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant T as TCP
    participant S as RSocket Server
    C->>T: Open IP:port connection
    T-->>C: TCP connected
    T-->>S: Connected byte stream
    C->>S: RSocket SETUP
    Note over C,S: RSocket session established
    C->>S: REQUEST_RESPONSE / REQUEST_STREAM / ...
    S-->>C: PAYLOAD / COMPLETE / ERROR
```

### When to Choose TCP?

TCP is usually suitable for communication between backend services located in the same internal network, private network, or an environment where the operations team controls the firewall and network ports. Typical scenarios include:

- Java microservices exchanging realtime data within a service cluster.
- Workers and services needing to send continuous data streams over long-lived connections.
- Systems that need a direct transport with fewer intermediary layers and do not require a WebSocket endpoint for browsers.
- Infrastructure that already supports TCP load balancing and has corresponding port and TLS certificate management processes.

TCP generally has fewer encapsulation layers than WebSocket in the RSocket data path. However, you should not conclude that TCP is always faster in every system. Actual latency and throughput also depend on the network, proxies, TLS configuration, payload size, number of connections, and how the application processes data.

### Operational Considerations

Because TCP connects directly to an address and port, firewalls, security groups, service meshes, or load balancers must allow that TCP traffic. If a connection fails, check the target address, listening port, network routing, and firewall policies before inspecting RSocket routes.

TCP connections can remain open for a long time. Network infrastructure may close idle connections after a period of time. Therefore, it is necessary to configure appropriate timeout policies and monitor connection closures. OS-level TCP keepalive can help detect certain dead connections, but it is different from the RSocket protocol's keepalive.

## 3. RSocket over WebSocket

WebSocket is a bidirectional communication protocol over a single TCP connection, typically initiated via an HTTP Upgrade. The client starts with an HTTP handshake; if the server accepts, the connection is upgraded to WebSocket and both sides continue sending and receiving data bidirectionally over the same connection.

Common URIs are `ws://` for unencrypted connections and `wss://` for WebSocket secured with TLS. WebSocket can be bound to a specific path, such as `/rsocket`, so a reverse proxy or gateway can route traffic to the right application.

When using RSocket over WebSocket, RSocket frames are transmitted over the WebSocket channel. The overall process consists of two setup steps:

1. The client performs an HTTP Upgrade to create the WebSocket connection.
2. Over the newly created WebSocket connection, both ends proceed with RSocket session setup and exchange frames according to the RSocket protocol.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant W as WebSocket Endpoint
    participant S as RSocket Server
    C->>W: HTTP GET + Upgrade: websocket
    W-->>C: HTTP 101 Switching Protocols
    C->>S: RSocket SETUP over WebSocket
    Note over C,S: RSocket session established
    C->>S: RSocket frames
    S-->>C: Response frames
```

RSocket over WebSocket is still a long-lived, bidirectional connection. The application does not send a new HTTP request for each element of a stream. After the connection is established, RSocket interactions are carried over the open WebSocket channel.

### When to Choose WebSocket?

WebSocket is useful when the client runs in a browser or when the system needs to traverse existing web infrastructure. Modern browsers provide the WebSocket API, whereas JavaScript running in a browser cannot arbitrarily open a raw TCP socket to a server. An RSocket library for browsers can use WebSocket as the transport so the web application can communicate with an RSocket server.

WebSocket also fits well when an organization wants to expose a realtime endpoint through an HTTP reverse proxy or gateway. The infrastructure can route by hostname and path while reusing familiar website TLS certificates. This only works when proxies, ingresses, and load balancers are configured to support WebSocket Upgrade and keep connections open.

Examples of suitable scenarios:

- Web applications displaying price boards, transaction statuses, or realtime notifications.
- Browser dashboards receiving update streams from the server.
- Clients outside the internal network needing to connect through a publicly exposed WebSocket endpoint.
- Systems that already have an HTTP reverse proxy and want to share routing, certificate, and network observability mechanisms.

### Operational Considerations

The proxy must forward the WebSocket handshake headers properly and accept the `101 Switching Protocols` response code. After the handshake, the proxy must maintain the bidirectional connection and must not treat the content as a normal HTTP response. You should check the load balancer's idle timeout configuration, connection duration limits, concurrent connection limits, and connection closing policies.

If the WebSocket connection succeeds but RSocket does not work, check the endpoint path, transport configuration on both sides, the `SETUP` frame, metadata, and handlers. HTTP `101` only confirms that the WebSocket Upgrade succeeded; it does not prove that the RSocket session was established successfully or that the business route exists.

## 4. Comparing TCP and WebSocket

| Criterion | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Channel creation | Direct TCP connection to IP and port | HTTP Upgrade followed by WebSocket connection |
| Common URI | Host and port | `ws://` or `wss://` with host and path |
| Underlying transport layer | TCP/IP | WebSocket over TCP/IP |
| Suitable environments | Backend, private networks, internal services | Browsers, web applications, HTTP gateway infrastructure |
| Network requirements | Allow TCP connections to the server port | Allow HTTP Upgrade and keep WebSocket connections open |
| Infrastructure routing | Usually by address, port, or TCP load balancer | Can route by host and path through WebSocket-aware proxies |
| Transport encryption | Configure TLS for TCP when data protection is required | Use `wss://` to protect WebSocket with TLS |
| RSocket interaction models | Unchanged | Unchanged |
| RSocket metadata and payload | Unchanged | Unchanged |

There is no single optimal transport for every application. TCP is usually the natural choice for service-to-service connections in a controlled network. WebSocket is suitable when browser compatibility or leveraging web infrastructure is needed. Choose based on the actual network path of the connection and the operational capabilities of the system.

## 5. Transport Does Not Change the RSocket Interaction Model

One of the benefits of RSocket is that the interaction API is not tightly coupled to the transport. The same request contract can be invoked over TCP or WebSocket as long as the client and server agree on the route, metadata, payload format, and transport configuration.

| Interaction Model | Over TCP | Over WebSocket |
|---|---|---|
| Request-response | One request, at most one response | One request, at most one response |
| Fire-and-forget | Send request, no response expected | Send request, no response expected |
| Request-stream | One request opens a stream of responses | One request opens a stream of responses |
| Request-channel | Stream of requests and stream of responses | Stream of requests and stream of responses |

For example, a server exposing the `stock.updates.ACME` route can serve Java clients over TCP and browser clients over WebSocket. Both clients must adhere to the same route and payload contract. Changing the transport does not automatically convert schemas, grant additional access permissions, or replace user authentication.

Interactions can be multiplexed on the same RSocket connection. As a result, applications can reuse a connection instead of opening a new TCP or WebSocket connection for each request. Connection lifecycle, connection count, and per-connection load should be managed according to the scale of the system.

## 6. Keepalive, Timeouts, and Connection Recovery

Realtime connections are often kept open for long periods. Some network components close connections when they see no traffic for a period of time. Therefore, applications need to distinguish connection-checking mechanisms at each layer:

| Mechanism | Layer | Role |
|---|---|---|
| TCP keepalive | TCP and operating system | Detects certain unresponsive TCP connections |
| WebSocket Ping/Pong | WebSocket | Checks responsiveness of the WebSocket peer |
| RSocket KEEPALIVE | RSocket protocol | Maintains and checks RSocket session liveness |

These mechanisms do not replace each other. A TCP connection may still exist at the OS level while the RSocket application has already failed. Similarly, a successful WebSocket Upgrade does not mean all subsequent RSocket frames will be processed.

When configuring keepalive, align the send interval with the idle timeouts of proxies, load balancers, and firewalls. If the keepalive interval is longer than the infrastructure timeout, the connection may be closed before the next heartbeat is sent. If set too short, the system generates unnecessary background traffic and processing work.

When a connection closes, the client needs a policy for detecting failures, creating a new connection, and deciding which interactions are safe to retry. Not every request is safe to retry: an operation that creates a payment or writes data could be executed twice if the client lacks an idempotency key or appropriate acknowledgment mechanism. RSocket's resume mechanism, if supported by the implementation and configuration, also needs to be designed and tested separately; never assume that TCP or WebSocket automatically recovers application sessions.

## 7. Transport Security and Application Authentication

TCP and WebSocket are transport choices, not complete security policies. Realtime data still needs protection in transit, and senders still need to be authenticated and authorized according to business rules.

With WebSocket, use `wss://` to encrypt the connection with TLS. With TCP, configure TLS for the TCP transport according to library and infrastructure capabilities. Certificates must verify the correct hostname, be renewed, and be managed properly. When traversing a reverse proxy, determine whether TLS terminates at the proxy or at the application and secure the remaining network hop if data continues across an untrusted network.

Application-layer authentication is a separate concern. RSocket applications can exchange credentials via metadata or the framework's integrated security mechanisms. Using `wss://` or TLS over TCP should not be treated as proof that a user is authenticated or authorized to invoke every route. Also avoid logging passwords, long-lived tokens, or sensitive secrets when diagnosing connections.

For WebSocket connections from browsers, validate allowed origins, cookie or token policies, and authentication rules both during the handshake and within the RSocket session. Origin checks help restrict which web pages can initiate a connection, but do not replace authentication and authorization. For internal TCP, still restrict connection sources at the firewall or service network level and authenticate peers according to system requirements.

## 8. Configuring Transport with RSocket Java

RSocket Java provides transport adapters for servers and clients to choose how connections are created. Business handlers can be shared; the main change is the transport passed to the server or connector.

The following example illustrates a TCP server and TCP client. `acceptor` is a defined `SocketAcceptor` that creates a responder for each connection:

```java
import io.rsocket.RSocket;
import io.rsocket.RSocketConnector;
import io.rsocket.SocketAcceptor;
import io.rsocket.AbstractRSocket;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.client.TcpClientTransport;
import io.rsocket.transport.netty.server.TcpServerTransport;
import reactor.core.publisher.Mono;

SocketAcceptor acceptor = (setup, sendingSocket) ->
    Mono.just(new AbstractRSocket() {});

// Server listening on TCP port 7000.
RSocketServer.create(acceptor)
    .bind(TcpServerTransport.create("0.0.0.0", 7000))
    .block();

// Client connecting to the TCP server.
RSocket socket = RSocketConnector.create()
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();
```

In a real application, the responder must implement the interaction methods or be built from appropriate handlers. This example focuses on where the transport is chosen. The address `0.0.0.0` allows the server to bind on all IPv4 interfaces; deployment environments should restrict interfaces and network access according to security requirements.

For WebSocket, the server and client choose the corresponding WebSocket transport. Client example using a WebSocket URI:

```java
import java.net.URI;
import io.rsocket.RSocket;
import io.rsocket.RSocketConnector;
import io.rsocket.transport.netty.client.WebsocketClientTransport;

RSocket socket = RSocketConnector.create()
    .connect(WebsocketClientTransport.create(
        URI.create("ws://localhost:8080/")
    ))
    .block();
```

On the server side, you can bind the WebSocket transport as follows; the example uses the default endpoint at path `/` to match the client URI above:

```java
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.WebsocketServerTransport;

RSocketServer.create(acceptor)
    .bind(WebsocketServerTransport.create("0.0.0.0", 8080))
    .block();
```

The server and client in the two examples are separate programs agreeing on the host, port, and path. When deploying over TLS, the client uses a `wss://` URI along with appropriate certificate configuration. Transport initialization APIs can vary slightly across RSocket Java versions; use the correct dependency version and check the corresponding constructors or factory methods in that version's documentation.

## 9. Configuring Transport in Spring Boot

Spring Boot can start an RSocket server via application configuration. Example TCP configuration in `application.properties`:

```properties
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
```

When exposing a WebSocket endpoint, configure the transport and mapping path:

```properties
spring.rsocket.server.transport=websocket
spring.rsocket.server.port=8080
spring.rsocket.server.mapping-path=/rsocket
```

A client using `RSocketRequester` can choose the corresponding transport:

```java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;

// TCP client.
RSocketRequester tcpRequester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block();

// WebSocket client: path must match server mapping-path.
RSocketRequester websocketRequester = RSocketRequester.builder()
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"))
    .block();
```

The two requesters above are two independent connections illustrating the two transport options. In a real application, manage the requester according to an appropriate lifecycle, reuse connections, and close resources when the application stops. Spring Boot properties and builder APIs can change across versions; check the documentation for the exact Spring Boot/Spring Framework version in use, especially when configuring TLS, paths, authentication, or custom transports.

## 10. Stage-by-Stage Troubleshooting

When a client cannot communicate with a server, determine which layer the error occurs at before changing routes or handlers.

| Symptom | Layer to Check | What to Inspect |
|---|---|---|
| TCP connection refused or timeout | TCP and network | Host, port, server bind, firewall, network routes, and load balancer |
| WebSocket handshake does not return `101` | HTTP/WebSocket | URL, path, Upgrade headers, proxy, origin, and TLS certificate |
| WebSocket upgraded but RSocket setup fails | RSocket setup | Transport on both sides, SETUP frame, library versions, metadata, and security config |
| Setup succeeds but request fails | Protocol and application | Route, payload schema, MIME type, handler, and access permissions |
| Connection closes after idle period | Infrastructure and keepalive | Idle timeout, heartbeats at each layer, proxy, and connection closing policy |
| Connection drops and request is processed twice | Recovery and business logic | Retry policy, idempotency, acknowledgment, and server processing state |

A practical diagnostic sequence can proceed in order:

1. Confirm the server is listening on the right transport, address, and port.
2. Check whether the client can reach the endpoint at the network layer.
3. For WebSocket, confirm that the Upgrade handshake and path succeed.
4. Confirm that RSocket SETUP completes at both ends.
5. Send a simple request to a known route and check payload, metadata, and response.
6. Test long-lived streams, idle connections, closing connections, and reconnecting under conditions close to the deployment environment.

Do not use a lower-layer check to conclude that a higher layer is working. Being able to ping a host does not prove the RSocket port is open; an established TCP connection does not prove WebSocket Upgrade succeeded; HTTP `101` does not prove RSocket SETUP succeeded; and a successful SETUP does not prove a business route is registered.

## 11. Choosing a Transport for a Specific System

Start with where the client runs and the path the connection takes. If the client is a Java service in a controlled backend network, TCP is usually the straightforward choice. If the client runs in a browser, WebSocket is the practical choice to carry RSocket over the web. If the connection must go through an HTTP gateway or ingress, verify that the infrastructure supports WebSocket Upgrade, timeouts, and long-lived connections before choosing WebSocket.

Next, evaluate security and operational requirements: where TLS terminates, which layer handles authentication, which ports the firewall opens, how long proxies keep connections open, and how the system observes connection counts and errors. Finally, test latency, throughput, concurrent load, and behavior under unstable networks using the actual transport planned for deployment.

TCP and WebSocket are two different paths for moving RSocket frames across a network. By clearly separating the transport from the protocol, development teams can adapt how connections are made to the deployment environment while preserving the application's RSocket interaction contract.
