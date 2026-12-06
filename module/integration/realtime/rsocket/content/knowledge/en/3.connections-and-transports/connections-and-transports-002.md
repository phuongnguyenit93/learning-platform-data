# Boundary Between the Application Protocol and Underlying Transport Mechanism

RSocket is an application protocol for asynchronous, bidirectional, and reactive communication. It defines how two peers open interactions, distinguish streams, exchange payloads, regulate data flow, and signal errors. TCP or WebSocket handles transporting the RSocket frames across the network. Therefore, the **RSocket protocol and transport are two layers with distinct responsibilities**: the application selects the interaction model according to business needs, while the transport provides the channel for frames to reach the other peer.

Understanding this boundary helps you choose TCP or WebSocket in the right context, configure Spring Boot accurately, place security at the right layer, and determine whether an issue lies in the network connection or in the RSocket interaction.

## Learning Objectives

After this lesson, learners can:

- Distinguish the responsibilities of the RSocket application protocol and the transport.
- Explain how TCP and WebSocket encapsulate and transfer RSocket frames.
- Describe the sequence of establishing a transport connection and an RSocket session.
- Distinguish RSocket flow control from TCP-layer flow regulation.
- Identify the appropriate placement for TLS, authentication, authorization, and routing.
- Configure an RSocket server/client using TCP or WebSocket in Spring Boot.
- Analyze the impact of proxies, connection loss, and recovery policies on streams.

## 1. Two Layers Solving Two Different Problems

Imagine a device monitoring application that needs to send commands, receive statuses, and subscribe to a realtime measurement stream. The application needs to know whether a request can return one result or many results, which stream a request belongs to, and when to request more data. That is RSocket's job. The application also needs a channel to transfer data between two machines; that is the transport's job.

```mermaid
flowchart TB
    APP[Java / Spring Application] --> API[RSocket API]
    API --> PROTO[RSocket application protocol<br/>stream ID, interaction model, frame, payload, metadata, flow control]
    PROTO --> ADAPTER[Transport adapter]
    ADAPTER --> TCP[TCP transport]
    ADAPTER --> WS[WebSocket transport]
    TCP --> NET[IP Network]
    WS --> NET
```

| Layer | Question the Layer Solves | Typical Responsibilities |
|---|---|---|
| Application | What business data should be exchanged? | Data types, request handling, business rules |
| RSocket application protocol | By what rules do two peers interact? | Request-response, fire-and-forget, stream, channel, stream ID, frames, payloads, metadata, flow control, and error signals |
| Transport | How are frames moved between two endpoints? | Opening channels, closing channels, transferring bytes or messages, handling TCP/WebSocket characteristics |
| Network and OS | Through what infrastructure does data reach the destination machine? | IP addressing, network routing, sockets, and packet delivery |

This boundary also helps distinguish three units that are often confused:

- **Payload** contains the data and metadata that the application wants to exchange.
- **RSocket frame** is the unit of the RSocket protocol, containing a stream ID, frame type, and corresponding contents.
- **TCP segment or WebSocket frame/message** belongs to the underlying transport mechanism. They are not RSocket streams or business payloads.

A payload can be packaged in an RSocket frame; the frame is then transferred by the transport in a manner suitable for TCP or WebSocket. You should not assume one business request corresponds to one TCP packet. TCP can split or coalesce data during transmission; packet boundaries are not application message boundaries.

## 2. What Is the RSocket Application Protocol Responsible For?

RSocket defines how peers initiate and control interactions. A peer sends a request frame to open a stream. The stream is identified by a `stream ID`, allowing multiple interactions to run concurrently over the same connection. Depending on the interaction model, the other peer returns one payload, returns no response payload, emits a sequence of payloads, or exchanges payload sequences bidirectionally.

The core responsibilities of RSocket include:

| Responsibility | Mechanism in RSocket | Meaning for the Application |
|---|---|---|
| Describe interaction | `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, `REQUEST_CHANNEL` | Choose the shape of data exchange |
| Distinguish interactions | `stream ID` in the frame | Match responses and control signals to the right stream |
| Carry content | Payload consisting of data and metadata | Pass business data, route, or context |
| Regulate data sequences | `REQUEST_N` and flow control mechanism | Receiver grants demand so sender emits payloads at consumption pace |
| Cancel interaction | `CANCEL` | Stop stream work when no longer needed |
| Signal error and completion | `ERROR` frame and `COMPLETE` flag on `PAYLOAD` frame | Represent errors or completion of a stream's sending direction |
| Manage session | `SETUP`, `KEEPALIVE`, and resume mechanism when supported | Establish, monitor, and potentially recover an RSocket session |

These concepts retain their meaning whether the transport is TCP or WebSocket. For example, a `request-stream` remains a single request that initiates a stream and receives multiple payloads; switching to WebSocket does not turn it into a series of separate HTTP requests.

### Which Layer Do Route and Metadata Belong To?

A route such as `devices.sensor.readings` is typically passed as RSocket routing metadata. The server uses that metadata to select a handler, such as a method annotated with `@MessageMapping`. This route is routing information at the RSocket application layer. It is not an IP address, TCP port, or server network path.

In WebSocket, a URI such as `ws://host:8080/rsocket` helps the client locate the endpoint and establish the WebSocket. The path `/rsocket` selects the WebSocket endpoint at the transport/server layer. The route `devices.sensor.readings` is sent inside the RSocket interaction after the transport has been opened. The two values serve different purposes.

## 3. What Is the Transport Responsible For?

The transport creates the communication channel between two peers and transfers RSocket protocol data. It determines how the connection is opened, how data boundaries are recognized, and how the channel is closed. The transport does not decide which request is a request-response or which payload belongs to device business logic.

RSocket is commonly deployed over TCP or WebSocket:

### TCP: Ordered Byte Stream

TCP provides a reliable, ordered, bidirectional connection between two endpoints. The application reads a continuous stream of bytes; TCP does not preserve the message boundaries originally created by the sending program. One write on the sender side does not guarantee a corresponding single read on the receiver side.

Therefore, the RSocket TCP transport needs a framing mechanism so the receiver knows the start and length of each RSocket frame. In the standard TCP transport, a 24-bit length prefix is placed before the frame. This prefix belongs to the TCP transport's encapsulation, not to the application's stream ID or payload.

TCP is suitable when:

- Client and server are services or applications capable of opening direct TCP connections.
- Network infrastructure permits opening a TCP port dedicated to RSocket.
- Direct communication over TCP is desired without needing an HTTP Upgrade to establish the channel.
- Firewalls, load balancers, and TLS can be configured for the corresponding TCP connections.

### WebSocket: Bidirectional Channel with Message Boundaries

WebSocket begins with an HTTP handshake containing an Upgrade request. When the handshake succeeds, the connection switches to the bidirectional WebSocket protocol. WebSocket has message boundaries; the RSocket WebSocket transport maps RSocket frames onto WebSocket binary messages. A WebSocket message may be split into multiple WebSocket frames at the WebSocket layer, but that does not change the stream ID or the logical structure of the RSocket frame.

WebSocket is suitable when:

- The client runs in a browser or an environment that already supports WebSocket.
- Existing infrastructure allows HTTP Upgrade and long-lived WebSocket connections.
- You want to use ports and deployment workflows close to web applications, such as `wss://` over the HTTPS port.
- Upstream proxies or gateways are already configured to support WebSocket and long connection lifetimes.

WebSocket does not turn RSocket into REST. After the handshake, the application exchanges WebSocket binary messages carrying RSocket frames. The interaction models, stream IDs, and flow control are still defined by RSocket.

### Comparing TCP and WebSocket

| Criterion | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Transport setup | Open TCP connection to host and port | HTTP handshake then Upgrade to WebSocket |
| Underlying unit | Ordered byte stream | Bidirectional messages; a message may span multiple WebSocket frames |
| Recognizing RSocket frame boundaries | Transport uses a length prefix to delimit frames in the byte stream | Each RSocket frame is mapped to a WebSocket binary message |
| Common environments | Service-to-service, native applications | Browsers, web applications, WebSocket-capable infrastructure |
| Endpoint identifier | Host and TCP port | `ws://` or `wss://` URI and WebSocket path |
| Channel protection | Can use TLS over TCP | Can use TLS with `wss://` |
| RSocket interaction model | Unchanged | Unchanged |

Neither option is automatically faster in every system. Performance also depends on the network, payload size, number of streams, proxies, TLS, event loop configuration, server load, and how the application consumes data. Measure in a realistic deployment environment if latency or throughput is a deciding criterion.

## 4. Establishing the Transport Connection and RSocket Session

The transport connection and the RSocket session are two distinct stages. The transport must be ready before the client sends the `SETUP` frame to initialize the RSocket session. This frame carries information such as MIME types, keepalive settings, and setup payload. If the server rejects the setup, it can signal an error per the protocol; there is no mandatory `SETUP_ACK` frame for normal acceptance.

```mermaid
sequenceDiagram
    participant C as RSocket client
    participant T as TCP or WebSocket transport
    participant S as RSocket server
    C->>T: Open transport connection
    T-->>C: Channel ready
    C->>S: SETUP (MIME types, keepalive, setup payload)
    Note over C,S: If server does not reject SETUP, session is ready
    C->>S: REQUEST_RESPONSE / REQUEST_STREAM / ...
    S-->>C: PAYLOAD (may carry COMPLETE flag) or ERROR
```

The transport-specific sequence differs:

1. **With TCP**: the client opens a socket to the server's host and port. Once the TCP connection is established, the RSocket client sends the `SETUP` frame over that channel.
2. **With WebSocket**: the client sends an HTTP handshake to the WebSocket URI. The server accepts the Upgrade; then the client sends the `SETUP` frame as a WebSocket binary message.
3. **At the RSocket layer**: the client sends `SETUP`; if the server accepts, both peers begin exchanging request frames. Each request opens or uses a stream according to the corresponding interaction model.

Consequently, a successful TCP connection or WebSocket handshake does not prove that the RSocket session is established. Conversely, a `SETUP` failure does not necessarily mean TCP or WebSocket could not connect; the transport may have opened while the RSocket session was rejected due to incompatible protocol configuration or initialization data.

## 5. RSocket Backpressure and TCP Flow Control

Both layers have data regulation mechanisms, but they protect different scopes.

**TCP flow control** regulates the amount of bytes that can be sent based on the receiving capacity of the TCP endpoint. It operates at the byte-stream and receive-window level. TCP congestion control also adjusts the sending rate based on network congestion.

**RSocket flow control** regulates payload demand per stream. The receiver sends `REQUEST_N` to indicate how many additional payloads it wants to receive. This allows a stream to be consumed at a pace appropriate for the application, even when the connection carries many other streams.

```mermaid
flowchart TB
    APP[Application Consumer] --> DEMAND[Per-stream payload demand]
    DEMAND --> RS[RSocket flow control<br/>per-stream REQUEST_N]
    RS --> FRAMES[RSocket frames]
    FRAMES --> TCP[TCP flow control<br/>byte window and congestion control]
    TCP --> NET[Network]
```

For example, a client is monitoring device readings via `Flux<Reading>`. The client processes slowly and only requests a small number of additional payloads. RSocket flow control limits how many payloads the server is allowed to emit on that stream. TCP continues managing the amount of bytes flowing through the connection. The two mechanisms complement each other; TCP flow control does not replace RSocket's stream-level backpressure.

With WebSocket, data still typically runs over TCP underneath. Thus, TCP flow control still applies while RSocket continues regulating payloads per stream. When building reactive applications, preserve backpressure-capable publishers and avoid loading all data into memory before emitting.

## 6. Security at the Right Boundary

Security can appear at multiple layers. It is important to identify what each mechanism protects and which segment of the connection it applies to.

### TLS Protects the Transport Channel

TLS encrypts data on a transport channel and authenticates endpoint identity according to certificate configuration. With RSocket over TCP, TLS can be configured over TCP. With WebSocket, `wss://` uses TLS to protect the WebSocket connection. TLS protects RSocket frames as they traverse the encrypted channel segment, but it does not determine which business routes a user is allowed to invoke.

If TLS terminates at a reverse proxy or load balancer, the connection segment from the proxy to the backend must be evaluated separately. Encrypting client-to-proxy does not automatically encrypt proxy-to-server. Clearly define where TLS terminates, how backends are authenticated, and the trust policy between hops.

### Authentication and Authorization at the Application Layer

RSocket can carry credentials in the setup payload or in request metadata, depending on the implemented security mechanism. The server authenticates identity and checks access permissions by user, service, route, and data. With WebSocket, the system can also authenticate during the HTTP handshake; this is an additional check when opening the transport, distinct from authentication metadata inside RSocket interactions.

| Mechanism | What Does It Protect or Decide? | Example |
|---|---|---|
| TLS | Channel confidentiality and endpoint identity via certificates | `wss://`, TLS over TCP, mTLS |
| WebSocket handshake authentication | Who is allowed to open the WebSocket endpoint | Session cookie, token in an appropriate handshake mechanism |
| RSocket authentication | Identity attached to the RSocket session or request | Setup payload or authentication metadata |
| Business authorization | Which actions an identity is permitted to perform | Only devices belonging to the current tenant can have readings read |

Do not treat route names as secrets or use routes in place of authentication. Also avoid placing sensitive tokens in the URL query string because URLs can appear in logs, browser history, and observability systems. Use authentication mechanisms supported by the application's client, server, and infrastructure.

## 7. Proxies, Gateways, and Network Routing

The transport directly affects how intermediary infrastructure sees the connection:

- **Layer-4 TCP proxies or load balancers** can forward TCP connections to backends. If the proxy only operates at the transport layer, it usually does not understand routes or stream IDs inside RSocket.
- **HTTP reverse proxies or gateways** can accept the WebSocket handshake and forward the connection after Upgrade. WebSocket must be enabled, long-lived connections permitted, and timeouts configured appropriately for realtime sessions.
- **RSocket-aware gateways** can understand the protocol and apply policies at the stream or route level, but must support the exact protocol version and features in use.

Because a single connection can carry many streams, do not assume each RSocket request creates an independent HTTP request that a reverse proxy can redistribute. Once a connection is open, streams on that connection typically continue traveling over the same connection path to the corresponding backend.

When designing a deployment, verify:

1. Does the proxy support TCP passthrough or WebSocket Upgrade matching the transport?
2. Are idle timeouts and connection duration limits suitable for long-lived streams?
3. Where does TLS terminate, and does the proxy-to-backend segment need further encryption?
4. Do health checks verify the transport, the RSocket session, or business status?
5. When a backend instance is replaced, does the client need to reconnect or is the resume mechanism fully configured?

## 8. Configuring TCP and WebSocket in Spring Boot

Spring Boot lets you select the transport in server configuration. The following examples show two separate deployment configurations; in a specific server configuration, choose the transport suited to your infrastructure.

### Server Using TCP

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
```

The server listens on TCP port `7000`. Clients connect using host and port.

### Server Using WebSocket

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
```

The server exposes the WebSocket endpoint at path `/rsocket` on port `8080` (actual binding also depends on web server configuration and deployment environment). Clients use the URI `ws://host:8080/rsocket`, or `wss://...` when TLS is enabled.

### Client: Only Change How the Transport Is Opened

With `RSocketRequester`, route calls and payload handling can stay the same. The main change is how the requester is created:

```java
// Connect via TCP
RSocketRequester tcpRequester = RSocketRequester.builder()
        .tcp("localhost", 7000);

// Connect via WebSocket
RSocketRequester websocketRequester = RSocketRequester.builder()
        .websocket(URI.create("ws://localhost:8080/rsocket"));
```

Once you have a requester, the same request can be written using the same interaction model:

```java
Mono<DeviceStatus> status = requester
        .route("devices.status")
        .data(new StatusQuery("sensor-17"))
        .retrieveMono(DeviceStatus.class);
```

The `requester` variable in the last example can be either a TCP-created or WebSocket-created requester. The route, payload types, and request-response semantics do not depend on the transport.

### Server Handler Does Not Need to Know the Transport

```java
@Controller
public class DeviceController {

    private final DeviceService deviceService;

    public DeviceController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(@Payload StatusQuery query) {
        return deviceService.findStatus(query.deviceId());
    }
}
```

The handler processes RSocket routes and payloads. It does not need to read TCP packets or WebSocket frames directly. The transport adapter and RSocket runtime convert data between the protocol and the transport channel.

The examples above assume the application already has the required dependencies, codecs, and security configuration. In real implementations, verify the exact Spring Boot/Spring Framework version in use, as builder APIs and configuration options may differ across versions.

## 9. Which Layer Did the Error Occur At?

Distinguishing the transport from the RSocket protocol helps isolate failures faster:

| Symptom | Layer to Check First | Example Causes |
|---|---|---|
| Cannot open socket | Network and TCP transport | Wrong host/port, firewall, backend not listening |
| WebSocket handshake returns an error | HTTP/WebSocket transport | Wrong path, missing Upgrade header, proxy without WebSocket enabled, handshake auth failure |
| Transport opened but RSocket setup fails | RSocket session/protocol | Incompatible MIME types or setup info, server rejected session |
| Connection and setup succeed but handler not found | RSocket/application routing | Route metadata does not match `@MessageMapping` |
| One stream errors while other streams keep running | Stream and application | Business error, payload decoding error, or handler error on that stream |
| All streams on the same connection drop together | Transport connection or RSocket session | TCP reset, WebSocket closed, proxy timeout, or server closed connection |
| Long-lived stream slows down or stops emitting data | RSocket flow control and application | No further demand granted, slow consumer, publisher errored or cancelled |

### Reconnect Does Not Mean Resume

When a TCP or WebSocket connection closes, the streams running on that connection are affected. The application can open a new transport connection and establish a new RSocket session; that is a reconnect. Old streams do not automatically migrate to the new connection.

RSocket provides a resume mechanism for implementations that support and properly configure it. This mechanism requires session state and protocol frame buffering/reconciliation on both sides; you cannot assume that merely using TCP or WebSocket provides resume. If the application retries a request after reconnecting, consider idempotency, operation identifiers, and the possibility that the server already executed the request before the connection dropped.

## 10. Testing the Boundary Between Protocol and Transport

To verify that the application does not inadvertently depend on a specific transport, tests can be organized by layer:

1. **Handler tests**: call handlers or services with business payloads and verify `Mono`/`Flux` outcomes.
2. **RSocket protocol tests**: verify routing, interaction models, metadata, stream errors, cancellation, and backpressure.
3. **TCP transport tests**: connect a client to the TCP port and verify setup, requests, and connection closure.
4. **WebSocket transport tests**: perform an HTTP Upgrade to the right path, then verify the same RSocket requests work over binary messages.
5. **Security and infrastructure tests**: check TLS certificates, authentication, proxy timeouts, long-lived connections, and behavior on network disconnection.

An integration test suite can run the same business scenario over both TCP and WebSocket. If request results or semantics differ, inspect the transport adapter configuration, codecs, metadata, and library versions. Comparisons should also record latency, throughput, memory usage, and connection counts under equivalent load conditions.

## 11. Transport Selection Process

When starting an RSocket integration, answer the following questions in order:

| Question | Suggested Choice |
|---|---|
| Does the client run in a browser? | WebSocket is usually more suitable because browsers support WebSocket natively |
| Can services open direct TCP connections? | Consider TCP for service-to-service communication |
| Does infrastructure only allow HTTP/HTTPS and already support Upgrade? | Consider WebSocket, verifying proxies and timeouts |
| Is authentication needed at channel open or per request? | Choose handshake mechanism, RSocket authentication metadata, or a combination per security policy |
| Are there long-running streams? | Check timeouts, keepalive, reconnect/resume capability, and connection monitoring |
| Are there strict latency or throughput requirements? | Benchmark on real infrastructure with representative payloads and stream counts |

Keep business logic independent of the transport whenever possible. This structure lets you switch from TCP to WebSocket (or vice versa) through configuration and requester/server setup points while keeping routes, payloads, and interaction models consistent.

## Conclusion

The RSocket application protocol defines the semantics of interactions: streams, stream IDs, frames, payloads, metadata, flow control, and lifecycle signals. TCP or WebSocket defines how the channel is opened and how those frames are transported. TCP provides a byte stream requiring length framing; WebSocket provides bidirectional messages after an HTTP Upgrade. TLS protects the transport channel, while RSocket/application authentication and authorization decide who is allowed to perform which interactions. Maintaining a clear boundary makes transport selection, Spring Boot configuration, proxy deployment, and troubleshooting well-grounded.
