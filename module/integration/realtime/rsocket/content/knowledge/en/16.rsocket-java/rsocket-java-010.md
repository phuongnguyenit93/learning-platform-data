# Configuring Connectors, Servers, and Interceptors for Protocol Behavior

In RSocket Java, RSocketConnector creates connections from the client side, RSocketServer accepts connections, and SocketAcceptor selects the handler for each session. These classes provide configuration points for protocol behaviors such as MIME types, setup payload, keepalive, lease, resume, payload limits, and data decoding. Interceptors extend observability or adjust behavior at the transport scope, when accepting connections, when sending requests, or when responding to requests.

Good configuration places each behavior in the right scope. Validating SETUP information belongs in the acceptor phase; measuring the duration of a request-response belongs in the interaction scope; observing frames passing through the transport belongs in the connection layer. Placing logic in the wrong scope easily leads to logs lacking context, double-counted metrics, or policies applied across an entire connection when they only apply to one request type.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the roles of RSocketConnector, RSocketServer, and SocketAcceptor.
- Configure transport, setup payload, MIME types, keepalive, lease, resume, and payload limits.
- Distinguish requester from responder when configuring client and server.
- Choose the appropriate interceptor scope: connection, socket acceptor, requester, responder, or per-request.
- Use interceptors to observe requests, regulate demand, and inspect setup metadata.
- Manage lifecycles of RSocket, server channels, and Payloads.
- Test configurations using frame logs, metrics, and realistic failure scenarios.

## 1. Component Map

| Component | Role | Configuration or responsibility |
|---|---|---|
| ClientTransport | Opens channel from client to server | TCP, WebSocket, or other transport |
| RSocketConnector | Creates client RSocket over transport | SETUP, MIME types, keepalive, lease, resume, interceptors |
| Requester-side RSocket | Sends requests to peer | request-response, fire-and-forget, request-stream, request-channel |
| SocketAcceptor | Receives SETUP info and creates RSocket handler for connection | Checks setup context, attaches per-client/tenant handler |
| RSocketServer | Initializes RSocket endpoint on server transport | Acceptor, frame/payload limits, interceptors, lease, resume |
| Interceptor | Wraps an operational layer to observe or adjust behavior | Frames, connections, acceptor, request lifecycle, requester/responder |

~~~mermaid
flowchart TB
    C[Client application] --> CON[RSocketConnector]
    CON --> CT[ClientTransport]
    CT <--> ST[ServerTransport]
    ST --> SERVER[RSocketServer]
    SERVER --> ACC[SocketAcceptor]
    ACC --> HANDLER[Per-connection RSocket handler]
    HANDLER --> SERVICE[Application services]
    CON -. interceptors .-> CI[Client interceptor registry]
    SERVER -. interceptors .-> SI[Server interceptor registry]
~~~

RSocketConnector and RSocketServer are the primary configuration points of the core library. The transport determines how the network channel opens; the RSocket protocol determines how requests, payloads, and frames are exchanged. Interceptors can be attached at multiple points along this path.

## 2. Requester and Responder Scopes

Requester and responder describe a peer's role in a specific interaction:

- **Requester** is the side initiating the request.
- **Responder** is the side receiving the request and producing responses or handling a one-way request.

On a single connection, both peers can both send requests and handle requests from the other peer. Therefore, an RSocket client can have both a requester socket and a responder socket; the same applies to the server.

| Registration location | forRequester applies to | forResponder applies to |
|---|---|---|
| Client connector | Requests sent by client to server | Requests sent back by server to client |
| Server | Requests sent back by server to client | Requests sent by client to server |

Do not assume forResponder always means a server-side interceptor. On the client, the responder is the handler processing requests initiated by the server. Identify who initiates the interaction before choosing a registry.

## 3. Preparing Dependencies and Transports

Examples in this lesson use the rsocket-core 1.1.5 API to illustrate specific signatures. Projects require rsocket-core and a corresponding transport; TCP/WebSocket examples rely on Netty:

~~~gradle
dependencies {
    implementation("io.rsocket:rsocket-core:1.1.5")
    implementation("io.rsocket:rsocket-transport-netty:1.1.5")
}
~~~

If using Maven, declare the same two artifacts in pom.xml with matching versions. In Spring Boot projects, verify which RSocket version dependency management selects; do not mix RSocket Java modules of different versions.

TCP client transport:

~~~java
ClientTransport transport =
        TcpClientTransport.create("localhost", 7000);
~~~

WebSocket client transport:

~~~java
ClientTransport transport =
        WebsocketClientTransport.create(
                URI.create("ws://localhost:8080/rsocket"));
~~~

The transport is an input to the connector. Switching TCP to WebSocket does not change interaction models, routes, or the application's payload structure.

## 4. Configuring RSocketConnector

RSocketConnector.create() creates a builder to customize a session before connecting. Commonly used configurations:

| API | Purpose |
|---|---|
| dataMimeType(...) | MIME type of payload data |
| metadataMimeType(...) | MIME type of metadata |
| setupPayload(...) | Initial data/metadata sent in the SETUP frame |
| keepAlive(interval, maxLifeTime) | KEEPALIVE send interval and max wait duration |
| maxInboundPayloadSize(...) | Inbound payload limit after reassembly |
| fragment(mtu) | Splits large frames into fragments |
| payloadDecoder(...) | Chooses how Payloads are created from frames |
| lease(...) | Enables request-count limiting via LEASE |
| resume(...) | Enables resumption when transport is interrupted |
| reconnect(...) | Creates a shared RSocket and retries connecting per Retry |
| acceptor(...) | Provides a handler for the client to receive requests from the server |
| interceptors(...) | Registers interceptors across scopes |

Example creating a TCP client:

~~~java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.metadata.WellKnownMimeType;
import io.rsocket.transport.netty.client.TcpClientTransport;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

import java.time.Duration;

Mono<RSocket> socketMono = RSocketConnector.create()
        .dataMimeType(
                WellKnownMimeType.APPLICATION_JSON.getString())
        .metadataMimeType(
                WellKnownMimeType.MESSAGE_RSOCKET_COMPOSITE_METADATA.getString())
        .setupPayload(
                DefaultPayload.create("{\"client\":\"telemetry\"}"))
        .keepAlive(
                Duration.ofSeconds(20),
                Duration.ofSeconds(90))
        .connect(TcpClientTransport.create("localhost", 7000));
~~~

In this example:

- Data MIME type indicates that application data is serialized as JSON.
- Metadata MIME type uses composite metadata so multiple entries such as routing or tracing can be carried.
- Setup payload sends client identification information during session opening.
- Keepalive interval is 20 seconds; max lifetime is 90 seconds.
- connect(...) returns Mono<RSocket> because opening the connection is asynchronous.

Both peers must agree on MIME types and serialization/deserialization methods. Declaring application/json does not automatically turn a Java object into JSON; the application still needs an appropriate codec or serializer.

### Using the Connection

After Mono emits RSocket, the client can send requests:

~~~java
RSocket socket = socketMono.block();

try {
    Payload response = socket
            .requestResponse(
                    DefaultPayload.create("{\"deviceId\":\"sensor-17\"}"))
            .block();

    if (response != null) {
        try {
            System.out.println(response.getDataUtf8());
        } finally {
            response.release();
        }
    }
} finally {
    socket.dispose();
}
~~~

This example runs in a small app or test tool. In reactive applications, chain Mono<RSocket> with flatMap rather than blocking with block(). When receiving Payloads, manage lifecycle and release payloads according to the decoder and library usage.

### Configuring an Acceptor on the Client Side

The server can initiate reverse requests back to the client. If the client wants to handle those requests, register a SocketAcceptor on the connector:

~~~java
RSocketConnector connector = RSocketConnector.create()
        .acceptor((setup, sendingRSocket) -> {
            // setup contains session info sent by the server.
            // sendingRSocket is the requester socket for the client to send reverse requests.
            return Mono.just(clientHandler);
        });
~~~

clientHandler is an application implementation of RSocket. Without configuring an acceptor, the default handler does not handle requests sent by the server and those interactions may be rejected.

## 5. Configuring RSocketServer and SocketAcceptor

RSocketServer accepts a SocketAcceptor, then binds to a server transport. The acceptor is invoked for each new connection and receives two inputs:

- ConnectionSetupPayload setup: content, MIME types, keepalive, and capabilities declared in SETUP.
- RSocket sendingRSocket: the server's requester socket, used by the server to initiate requests to the client.

The acceptor returns a Mono<RSocket> containing the responder socket for that connection.

~~~java
import io.rsocket.RSocket;
import io.rsocket.util.RSocketProxy;
import io.rsocket.SocketAcceptor;
import io.rsocket.Payload;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

SocketAcceptor acceptor = (setup, sendingRSocket) -> {
    System.out.println("Data MIME type: " + setup.dataMimeType());
    System.out.println("Metadata MIME type: " + setup.metadataMimeType());
    System.out.println("Resume enabled: " + setup.isResumeEnabled());

    RSocket responder = new RSocketProxy(new RSocket() {}) {
        @Override
        public Mono<Payload> requestResponse(Payload payload) {
            String requestJson = payload.getDataUtf8();

            return deviceService.findStatus(requestJson)
                    .map(status -> DefaultPayload.create(status.toJson()));
        }
    };

    return Mono.just(responder);
};

RSocketServer.create(acceptor)
        .bind(TcpServerTransport.create("localhost", 7000))
        .block()
        .onClose()
        .block();
~~~

RSocketProxy is a wrapper that lets you override one or a few interaction methods while delegating the rest. In this example, the handler customizes only requestResponse; other methods keep the proxy's default delegation behavior. deviceService is an application-provided business service.

### When Reading SETUP Is Not Needed

If the server handles only one interaction type and does not need to construct per-connection handlers, you can use SocketAcceptor factory methods:

~~~java
SocketAcceptor acceptor =
        SocketAcceptor.forRequestResponse(payload ->
                deviceService.findStatus(payload.getDataUtf8())
                        .map(status -> DefaultPayload.create(status.toJson())));

RSocketServer.create(acceptor)
        .bind(TcpServerTransport.create("localhost", 7000))
        .block()
        .onClose()
        .block();
~~~

This style is more concise for simple request-response handlers. Use a full acceptor when you need to read setup metadata, identify principals, attach per-connection context, or support server-initiated reverse requests to clients.

## 6. Server Configuration Options

RSocketServer provides configuration points aligned with operational requirements:

| API | Meaning |
|---|---|
| acceptor(...) | Selects handler for new connections |
| bind(transport) | Starts server on transport |
| maxTimeToFirstFrame(...) | Limits wait time for the first frame, typically SETUP |
| maxInboundPayloadSize(...) | Limits payload size after fragment reassembly |
| fragment(mtu) | Splits large frames into fragments |
| payloadDecoder(...) | Selects decoder for inbound payloads |
| lease(...) | Emits LEASE to limit permitted request counts |
| resume(...) | Enables server-side resumption capability |
| interceptors(...) | Registers interceptors for connections and interactions |

Example configuring a server with a SETUP wait timeout and a stream rate-limiting interceptor:

~~~java
RSocketServer.create(acceptor)
        .maxTimeToFirstFrame(Duration.ofSeconds(10))
        .interceptors(registry -> registry
                .forResponder(
                        LimitRateInterceptor.forResponder(64, 48)))
        .bind(TcpServerTransport.create("localhost", 7000))
        .block()
        .onClose()
        .block();
~~~

maxTimeToFirstFrame helps the server reclaim connections that open without sending an initialization frame within the allowed window. When setting maxInboundPayloadSize, ensure the value is no smaller than the transport's max frame limit; if the two limits are incompatible, inbound frames may be rejected before reassembly completes.

### Default Decoder and Zero-Copy

RSocket Java defaults to PayloadDecoder.DEFAULT, which copies data and metadata out of frame buffers. This is straightforward to use because the application does not need to manage source buffer reference counts manually.

PayloadDecoder.ZERO_COPY uses retained slices of underlying buffers to reduce copying and potentially improve latency. In return, every Payload must be released promptly. Holding onto payloads after processing without releasing them can leak Netty memory. Enable zero-copy only when clear ownership conventions and leak tests are in place.

## 7. Keepalive, Lease, and Resume

Protocol features must be intentionally configured on both peers.

### Keepalive

keepAlive(interval, maxLifeTime) configures the KEEPALIVE send period and the maximum tolerated period without receiving a keepalive from the peer. The default values in API 1.1.5 are 20 seconds and 90 seconds.

Choose intervals based on network conditions and dead-connection detection requirements. Too short an interval increases control traffic; too short a max lifetime may treat temporary network slowdowns as a lost connection. Proxies and load balancers may also have their own idle timeouts that must be factored into configuration.

### Lease

Lease limits how many requests a peer may send within a time window. The server can issue LEASE frames on a schedule and quota; the client must obey the quota before opening new requests.

~~~java
RSocketConnector connector = RSocketConnector.create()
        .lease();

RSocketServer server = RSocketServer.create(acceptor)
        .lease(spec -> spec.sender(() ->
                Flux.interval(Duration.ofSeconds(1))
                        .map(tick -> Lease.create(
                                Duration.ofSeconds(2), 100))));
~~~

This is a skeleton example: the server grants a 2-second lease with a quota of 100 requests per emission. Lease configuration must be compatibly enabled on both sides. Leases limit the number of initiated requests, not the number of payloads a single request-stream can return.

### Resume and Reconnect

resume(Resume) enables resuming a session after transport interruption, provided the peer still holds session state and sufficient frames in the resume buffer. Client and server must both support resume, enable it, and be able to locate the matching session state.

reconnect(Retry) creates a shared Mono<RSocket> that can open a new RSocket after a connection drops. Reconnect only establishes a fresh connection; it does not automatically restore every running stream the way resume does. In API 1.1.5, resume(...) and reconnect(...) are mutually exclusive options; if both are configured, resume takes precedence.

Do not blindly retry business requests after a connection drops. A request may already have been processed before the client received the error. For operations with side effects, use idempotency keys or reconciliation mechanisms.

## 8. Four Interceptor Scopes

RSocket Java lets you register interceptors at four main scopes plus per-request hooks:

| Scope | Registration API | Observable data | Use cases |
|---|---|---|---|
| Transport connection | forConnection(...) | Duplex connection and bidirectional frames | Frame tracing, transport diagnostics, byte counting |
| Connection acceptance | forSocketAcceptor(...) | SETUP and both requester/responder sockets | Inspecting setup, attaching context, peer logging |
| Requester socket | forRequester(...) | Interactions initiated by this socket | Logging outbound requests, measuring caller latency |
| Responder socket | forResponder(...) | Interactions handled by this socket | Logging inbound requests, measuring processing time |
| Per-request lifecycle | forRequestsInRequester(...), forRequestsInResponder(...) | Start, terminate, cancel, reject of each stream | Counting requests, tracking cancellations and rejections |

Interceptors do not replace business handlers. They wrap a processing layer to observe or adjust technical behavior. Avoid placing complex business rules inside interceptors, as that logic becomes hard to test and its scope of impact hard to determine.

## 9. Interceptors at Requester and Responder

RSocketInterceptor is a function that takes an RSocket and returns a decorated RSocket. This fits logging, timing, adding metrics, or rate-shaping specific interaction models.

Example using the built-in LimitRateInterceptor:

~~~java
.interceptors(registry -> registry
        .forRequester(
                LimitRateInterceptor.forRequester(64, 48))
        .forResponder(
                LimitRateInterceptor.forResponder(64, 48)))
~~~

LimitRateInterceptor.forResponder(...) applies to outbound streams of the responder, including request-stream and request-channel. forRequester(...) applies to request-channel initiated by the requester. This interceptor regulates demand via Flux.limitRate(highTide, lowTide); it is not a requests-per-second rate limiter.

### Creating a Latency-Measuring Interceptor

RSocketProxy helps decorate a single method without manually delegating the entire interface:

~~~java
RSocketInterceptor requestResponseMetrics = socket ->
        new RSocketProxy(socket) {
            @Override
            public Mono<Payload> requestResponse(Payload payload) {
                long startedAt = System.nanoTime();

                return super.requestResponse(payload)
                        .doFinally(signal -> metrics.record(
                                "rsocket.request_response",
                                System.nanoTime() - startedAt,
                                signal.name()));
            }
        };
~~~

Register on the server responder to measure processing time for request-responses sent by clients to the server:

~~~java
RSocketServer.create(acceptor)
        .interceptors(registry ->
                registry.forResponder(requestResponseMetrics))
        .bind(TcpServerTransport.create("localhost", 7000));
~~~

Registering the same interceptor on the client requester measures client-side wait time for results. The two measurements differ because the client side includes network transit and response handling, while the server measures the responder socket's processing scope.

When writing custom interceptors:

- Always delegate to the underlying socket so protocol behavior is preserved.
- Do not subscribe manually inside an interceptor; attach reactive operators to the returned publisher.
- Do not read or overwrite payloads unnecessarily.
- Never log sensitive data/metadata.
- Define clearly when metrics start and stop to avoid comparing different scopes.

## 10. Interceptor at SocketAcceptor

SocketAcceptorInterceptor decorates the acceptor and has access to the setup payload and both connection sockets. This is the right place to log MIME types, check capabilities, or attach per-connection context.

~~~java
SocketAcceptorInterceptor setupAudit = next ->
        (setup, sendingRSocket) -> {
            log.info(
                    "RSocket setup: dataMimeType={}, metadataMimeType={}, resume={}",
                    setup.dataMimeType(),
                    setup.metadataMimeType(),
                    setup.isResumeEnabled());

            return next.accept(setup, sendingRSocket);
        };
~~~

Registration:

~~~java
RSocketServer.create(acceptor)
        .interceptors(registry ->
                registry.forSocketAcceptor(setupAudit))
        .bind(TcpServerTransport.create("localhost", 7000));
~~~

If you need to reject a connection due to invalid setup, validate before calling next.accept(...) and return an appropriate error publisher. Identity authentication and authorization still require a real security mechanism; MIME types or the resume flag are not proof of authentication.

Do not retain ConnectionSetupPayload or metadata buffers after the callback exits without proper reference count management. Extract only the required values and store them in the connection context.

## 11. Interceptor at Transport Connection

forConnection(DuplexConnectionInterceptor) lets you decorate DuplexConnection at the transport layer. This is the lowest scope among the interceptors provided by InterceptorRegistry.

Use it when you need to:

- Observe outbound and inbound frames.
- Measure byte counts and traffic at the transport layer.
- Analyze when connections close or fail.
- Attach frame-level tracing tools when request-level observability is insufficient.

Transport interceptors see protocol frames, not deserialized business objects. If you need to know which route a request belongs to, decode metadata according to the MIME type; do not assume all metadata bytes are plain text strings.

Because this interceptor sits close to the transport, avoid modifying bytes or altering frame order unless you thoroughly understand the protocol. A small bug here can break the entire connection rather than a single request.

## 12. Tracking Individual Request Lifecycles

In rsocket-core 1.1.x, forRequestsInRequester(...) and forRequestsInResponder(...) register a RequestInterceptor per request. Key hooks include:

| Hook | When invoked | Metrics you can record |
|---|---|---|
| onStart(streamId, requestType, metadata) | Request is accepted and started | Request counts by frame type, active streams |
| onTerminate(streamId, requestType, error) | Started request terminates | Success, error, duration if timestamped |
| onCancel(streamId, requestType) | Started request is cancelled | Cancelled stream count |
| onReject(cause, requestType, metadata) | Request cannot start | Exhausted lease quota, invalid payload, rejected requests |

Unlike RSocketInterceptor, request lifecycle interceptors allow observing individual streams separately without wrapping every method. This interface is also Disposable; implementations should release their own resources when disposed.

When reading metadata in hooks, parse according to the agreed structure and avoid logging credentials. Callbacks may run on an event loop; do not perform blocking I/O or heavy work inside hooks.

## 13. Combining Multiple Interceptors

A connection may need multiple interceptors simultaneously: tracing, metrics, rate control, and setup validation. Organize them by responsibility and keep each interceptor small.

Example:

~~~java
Consumer<InterceptorRegistry> instrumentation = registry -> registry
        .forSocketAcceptor(setupAudit)
        .forResponder(requestResponseMetrics)
        .forResponder(
                LimitRateInterceptor.forResponder(64, 48))
        .forRequestsInResponder(socket ->
                requestLifecycleMetrics.forSocket(socket));
~~~

requestLifecycleMetrics.forSocket(socket) represents an application-implemented factory creating a dedicated tracker per socket/connection. This organization avoids sharing mutable state across multiple connections.

Key principles:

- Every request should carry a correlation ID or trace context to stitch logs between client and server.
- Metrics should use bounded-cardinality tags; do not use request IDs or user IDs as metric tags.
- Interceptor order can affect how publishers are decorated. Test ordering if interceptors depend on one another.
- Do not maintain an unbounded global counter per stream without lifecycle cleanup.
- When a connection closes, release resources created specifically for that connection.

## 14. Configuring TCP and WebSocket Transports

Both connector and server accept a transport abstraction. Interaction model handling does not need to know whether frames travel over TCP or WebSocket.

TCP client:

~~~java
RSocketConnector.create()
        .connect(TcpClientTransport.create("localhost", 7000));
~~~

WebSocket client:

~~~java
RSocketConnector.create()
        .connect(WebsocketClientTransport.create(
                URI.create("ws://localhost:8080/rsocket")));
~~~

TCP server:

~~~java
RSocketServer.create(acceptor)
        .bind(TcpServerTransport.create("localhost", 7000));
~~~

For WebSocket, the server uses WebsocketServerTransport from the Netty module and configures the corresponding endpoint/path. Ensure reverse proxies allow HTTP Upgrade and have sufficiently long timeouts for realtime connections. When deploying TLS, use secure transport configuration or terminate TLS at the gateway per system policy; TLS does not replace application-layer authentication and authorization.

## 15. Integrating with Spring Boot

Spring Boot provides RSocket integration for servers and RSocketRequester for clients. When using Spring, handlers are typically declared with `@MessageMapping`, while transport and server settings can be managed via application properties or configuration beans.

TCP server example:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

WebSocket server example:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
~~~

On the client side, Spring's RSocketRequester.Builder provides a high-level API to create requesters, set data/metadata MIME types, and connect transports. rsocket-java-layer interceptors remain useful when observing lower-level protocol behavior or when the application does not use Spring's handler abstraction.

Avoid configuring the same behavior in both Spring and RSocket Java without understanding precedence. For example, an application-layer timeout, a connector timeout, and a proxy idle timeout can have different scopes.

## 16. Payload Decoders and Memory Management

PayloadDecoder.DEFAULT is the right choice when simplicity is preferred. It copies data and metadata out of frame buffers; the application does not have to hold references to source buffers.

PayloadDecoder.ZERO_COPY avoids copying via retained slices. When enabled, every Payload must be released upon completion, including error or cancel branches. Use try/finally or appropriate lifecycle operators to ensure release always happens.

Example illustrating received payload management:

~~~java
socket.requestResponse(request)
        .doOnNext(payload -> {
            try {
                process(payload.getDataUtf8());
            } finally {
                payload.release();
            }
        });
~~~

This snippet is only suitable when the application owns the payload in a way that permits releasing at that point. If passing the payload to another component or holding it for asynchronous work, ownership must be transferred explicitly. Never release twice and never access a payload after release.

## 17. Managing Client and Server Lifecycles

Connector returns an asynchronous publisher. Use the RSocket only after connection succeeds and close the socket when the application stops or the connection is no longer needed.

Server bind returns a closeable channel. Keep this handle to shut down the server cleanly when the application stops. Do not create a new connector/server per request; normally a long-lived RSocket connection multiplexes many streams.

Monitor:

- RSocket.onClose() to detect connection-level errors or normal closure.
- RSocket.availability() when checking socket readiness.
- Server channel onClose() to track server lifecycle.
- Connection counts, active stream counts, and requests by interaction model.
- Error rates, timeouts, cancellations, rejections, and processing durations.

Do not use onClose() of a stream-level publisher as a substitute for monitoring connection health. Connection-level errors and single-request errors have different scopes.

## 18. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| TCP connect succeeds but SETUP fails | Incompatible MIME types or setup payload | Check connector and server setup |
| WebSocket returns HTTP 404/400 | Wrong mapping path or proxy lacks Upgrade support | Check URI and gateway configuration |
| Request does not reach handler | Incorrect route metadata or codec | Check metadata MIME type and routing |
| Server does not handle reverse requests | Client has not configured acceptor | Register RSocketConnector.acceptor(...) |
| Request metrics are double-counted | Same interceptor registered in multiple scopes | Verify requester/responder and call flow |
| Stream is slow despite healthy network | Demand throttled or slow downstream consumer | Check LimitRateInterceptor, REQUEST_N, and downstream operators |
| Netty buffers grow abnormally | Zero-copy enabled without releasing payloads | Check reference counts and leak detector |
| Connection closes after idle period | Mismatched keepalive or proxy timeout | Compare keepalive interval/max lifetime with gateway timeouts |
| Large payloads rejected | Incompatible inbound payload/frame limits | Check max frame length, fragmentation, and reassembly limits |
| Requests rejected when using lease | Exhausted quota or no fresh LEASE received | Check lease configuration on both sides |

## 19. Configuration Testing Checklist

An integration test suite should verify distinct configuration layers:

1. **Transport:** connect TCP and WebSocket to the expected endpoints.
2. **SETUP:** client sends proper data MIME type, metadata MIME type, setup payload, and keepalive.
3. **Acceptor:** server reads setup context and returns the right handler per connection.
4. **Interactions:** request-response, fire-and-forget, request-stream, and request-channel behave per handler.
5. **Requester/responder:** requests initiate in both directions if the application uses bidirectional communication.
6. **Interceptors:** verify each request produces metrics the exact expected number of times and records outcomes for success/error/cancel/reject.
7. **Flow control:** verify LimitRateInterceptor and backpressure without losing data outside policy.
8. **Lease/resume:** verify quotas and connection recovery when these features are enabled.
9. **Payload lifecycle:** verify zero reference count leaks when using zero-copy.
10. **Shutdown:** close client and server channels, verifying network resources are released.

You can enable the io.rsocket.FrameLogger logger at DEBUG level in test environments to observe frames. Never leave sensitive frame payload logging on in production; frame loggers can expose metadata or application data and generate massive log volume.

## 20. Guidelines for Choosing Configuration Points

| Need | Suitable configuration point |
|---|---|
| Choose TCP or WebSocket | ClientTransport / ServerTransport |
| Set MIME types, setup payload, and keepalive | RSocketConnector |
| Set SETUP wait timeout and inbound limits | RSocketServer |
| Create handlers per client or connection | SocketAcceptor |
| Client receives requests from server | RSocketConnector.acceptor(...) |
| Log or measure interaction latency | RSocketInterceptor on requester/responder |
| Measure individual stream lifecycles | RequestInterceptor |
| Observe frames at transport | DuplexConnectionInterceptor |
| Inspect setup metadata before creating handler | SocketAcceptorInterceptor |
| Limit outbound stream demand | LimitRateInterceptor or operators inside handler |

Start from the behavior you need to observe or adjust, then choose the smallest scope that provides sufficient information. This keeps interceptors easy to test, easy to debug, and unlikely to cause unintended side effects on other streams.

## Conclusion

RSocketConnector is responsible for opening sessions from the client and configuring parameters such as MIME types, SETUP, keepalive, lease, resume, and interceptors. RSocketServer binds the transport, sets protocol limits, and uses SocketAcceptor to create per-connection handlers. Interceptors extend behavior at the transport, acceptor, requester, responder, or per-request lifecycle layer. By choosing the right scope, applications can measure, regulate, and protect RSocket connections while keeping clear boundaries between protocol and business logic.

## References

- [RSocketConnector – rsocket-core 1.1.5 Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocketServer – rsocket-core 1.1.5 Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [InterceptorRegistry – rsocket-core 1.1.5 Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/plugins/InterceptorRegistry.html)
- [RequestInterceptor – rsocket-core 1.1.5 Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/plugins/RequestInterceptor.html)
- [RSocket Java – GitHub](https://github.com/rsocket/rsocket-java)
