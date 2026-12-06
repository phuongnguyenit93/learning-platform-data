# Creating a Server with RSocketServer and SocketAcceptor

In rsocket-java, **RSocketServer** is responsible for opening the transport, accepting connections, and running the RSocket protocol. **SocketAcceptor** decides how to accept a new connection and returns an **RSocket** object to handle interactions on that connection. Separating these two roles allows applications to configure TCP or WebSocket at the server layer while keeping request-handling logic in a dedicated responder.

A minimal server requires three steps: creating a SocketAcceptor, binding RSocketServer to a transport, and managing the server lifecycle. Once a client connects, the acceptor receives the setup payload along with the reverse-direction socket, authenticates or builds context for the client, and returns the responder. The responder can handle request-response, fire-and-forget, request-stream, and request-channel.

This lesson focuses on the Java API of rsocket-java and how to structure an extensible server in a Spring Boot application. Examples use TCP as the primary transport; WebSocket is presented as an alternative option.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of RSocketServer, SocketAcceptor, and the RSocket responder.
- Create a server and bind it to a TCP or WebSocket transport.
- Read the setup payload and build per-connection context.
- Implement handlers for the four interaction models in AbstractRSocket.
- Use the reverse-direction socket so the server can proactively send requests to the client.
- Manage setup errors, interaction errors, and the server shutdown lifecycle.
- Distinguish a plain rsocket-java server from a Spring-managed messaging server.

## 1. Server Architecture in rsocket-java

An RSocket server can be viewed in layers:

~~~mermaid
flowchart TD
    A["TCP / WebSocket Client"] --> B["ServerTransport"]
    B --> C["RSocketServer"]
    C --> D["SocketAcceptor"]
    D --> E["ConnectionSetupPayload"]
    D --> F["RSocket responder"]
    F --> G["requestResponse"]
    F --> H["fireAndForget"]
    F --> I["requestStream"]
    F --> J["requestChannel"]
~~~

- **ServerTransport** opens the port and accepts connections at the transport layer, such as TCP or WebSocket.
- **RSocketServer** runs the RSocket protocol over connections accepted by the transport.
- **SocketAcceptor** is invoked when a new RSocket connection completes the setup step. It decides whether to accept the connection and which responder will serve that connection.
- **ConnectionSetupPayload** contains the data and metadata sent by the requester in SETUP.
- **RSocket responder** receives interactions from the peer and returns the corresponding publishers.

RSocket supports multiplexing multiple interactions over the same connection. Therefore, a SocketAcceptor is not a handler invoked per request. It creates a responder bound to the connection; that responder can receive multiple requests and streams throughout the session lifecycle.

### 1.1. Bidirectional RSocket in SocketAcceptor

The **SocketAcceptor.accept** method takes two parameters:

| Parameter | Role |
|---|---|
| **ConnectionSetupPayload setup** | Setup data and metadata sent by the client when opening the session |
| **RSocket sendingSocket** | Server-side socket used to proactively send interactions to the client |

The return value is **Mono<RSocket>**. The returned RSocket object handles requests from the client. The **sendingSocket** parameter serves the reverse direction: the server can invoke request-response, fire-and-forget, or other interactions toward the client if the client provides a corresponding responder.

This makes RSocket truly bidirectional communication. The server does not just wait for the client to call; it can proactively push information or ask the client to process requests.

## 2. Preparing Dependencies

With Gradle, a plain rsocket-java server application requires the core API and the Netty transport:

~~~kotlin
dependencies {
    implementation("io.rsocket:rsocket-core")
    implementation("io.rsocket:rsocket-transport-netty")
}
~~~

Use versions managed consistently in your project's version catalog or dependency management. **rsocket-core** provides RSocketServer, SocketAcceptor, Payload, and protocol abstractions; **rsocket-transport-netty** provides Netty-based TCP/WebSocket transports.

If the project uses Spring Boot, choose Spring Framework/Spring Boot versions compatible with the RSocket version managed by dependency management. Avoid mixing different versions of rsocket-core and transport-netty, as this can cause binary errors or incompatible behavior.

## 3. Creating a SocketAcceptor

SocketAcceptor is a functional interface. You can use a lambda when acceptance logic is short:

~~~java
SocketAcceptor acceptor = (setup, sendingSocket) ->
        Mono.just(new AbstractRSocket() {
            @Override
            public Mono<Payload> requestResponse(Payload payload) {
                String name = payload.getDataUtf8();
                return Mono.just(
                        DefaultPayload.create("Hello " + name));
            }
        });
~~~

This example accepts every connection and returns a responder with a request-response handler. In a real application, the acceptor typically inspects setup metadata, authenticates the client, and creates a responder carrying connection context.

### 3.1. Authentication and Creating Per-Connection Context

The setup payload can carry authentication details or initialization metadata. The server must verify credentials with a security component before trusting client identity:

~~~java
SocketAcceptor acceptor = (setup, sendingSocket) ->
        authenticationService.authenticate(setup)
                .map(identity ->
                        new ClientResponder(
                                identity, sendingSocket, auditService));
~~~

**authenticationService.authenticate** is an application-provided abstraction. It can verify a bearer token, certificate, or configured authentication mechanism. When authentication fails, the publisher can terminate with an error to reject setup; check how the implementation maps acceptor errors to protocol errors.

Do not use self-declared userId, role, or tenantId sent by the client in setup metadata as an authenticated identity. After verifying credentials, create an internal context such as **ClientIdentity** and use that context inside the responder.

### 3.2. SocketAcceptor as the Connection Boundary

An acceptor should perform tasks tied to the connection:

- Verify setup metadata and credentials.
- Create an authenticated principal or client context.
- Check whether the client is allowed to open a session.
- Wire dependencies or services needed by the responder.
- Register lifecycle hooks to release resources when the connection closes.

Business rules for individual requests still need to be checked inside handlers. Authenticating a connection does not mean every route or operation on that connection is authorized.

## 4. Implementing a Responder with AbstractRSocket

**AbstractRSocket** provides default methods for the interaction models. Applications extend this class and override the methods they need to support. The example below illustrates a responder for an authenticated client:

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.util.DefaultPayload;
import org.reactivestreams.Publisher;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.util.concurrent.atomic.AtomicLong;

public final class ClientResponder extends AbstractRSocket {

    private final ClientIdentity identity;
    private final RSocket sendingSocket;
    private final AuditService auditService;
    private final AtomicLong eventSequence = new AtomicLong();

    public ClientResponder(
            ClientIdentity identity,
            RSocket sendingSocket,
            AuditService auditService) {
        this.identity = identity;
        this.sendingSocket = sendingSocket;
        this.auditService = auditService;
    }

    @Override
    public Mono<Payload> requestResponse(Payload payload) {
        String command = payload.getDataUtf8();
        return Mono.fromSupplier(() ->
                DefaultPayload.create(
                        "Client " + identity.clientId()
                                + " sent: " + command));
    }

    @Override
    public Mono<Void> fireAndForget(Payload payload) {
        String event = payload.getDataUtf8();
        return Mono.fromRunnable(() ->
                auditService.record(identity.clientId(), event));
    }

    @Override
    public Flux<Payload> requestStream(Payload payload) {
        String topic = payload.getDataUtf8();
        return Flux.range(1, 5)
                .map(index -> DefaultPayload.create(
                        topic + "-" + eventSequence.incrementAndGet()));
    }

    @Override
    public Flux<Payload> requestChannel(Publisher<Payload> payloads) {
        return Flux.from(payloads)
                .map(Payload::getDataUtf8)
                .map(message -> DefaultPayload.create(
                        "ACK " + identity.clientId() + ": " + message));
    }

    public Mono<Void> notifyClient(String message) {
        return sendingSocket.fireAndForget(
                DefaultPayload.create(message));
    }
}
~~~

This is structural illustrative code. **ClientIdentity** and **auditService** are application-defined types/components; inject services via constructor rather than using global variables. In a real responder, each method must invoke the appropriate business service, verify permissions, and handle corresponding errors.

### 4.1. Request-response

**requestResponse** accepts one payload and returns at most one payload. It is suitable for queries or commands requiring a result:

~~~java
@Override
public Mono<Payload> requestResponse(Payload payload) {
    String orderId = payload.getDataUtf8();
    return orderService.findVisibleTo(identity, orderId)
            .map(order -> DefaultPayload.create(
                    order.id() + "|" + order.status()));
}
~~~

The publisher may complete empty if there is no result or emit an error if the request is invalid. Define clear semantics so clients can distinguish data not found from processing errors.

### 4.2. Fire-and-forget

**fireAndForget** accepts one payload and returns **Mono<Void>**. The client receives no response payload:

~~~java
@Override
public Mono<Void> fireAndForget(Payload payload) {
    String event = payload.getDataUtf8();
    return auditService.append(identity, event);
}
~~~

Fire-and-forget is suitable when the caller does not need a business result. However, do not treat it as a guarantee of durable storage unless the application has an appropriate acknowledgement or error observation mechanism. If the client must know a command was accepted, request-response is usually more appropriate.

### 4.3. Request-stream

**requestStream** accepts one request payload and returns **Flux<Payload>**. A single request initiates a stream that can emit multiple responses:

~~~java
@Override
public Flux<Payload> requestStream(Payload payload) {
    String deviceId = payload.getDataUtf8();
    return telemetryService.streamFor(identity, deviceId)
            .map(reading -> DefaultPayload.create(
                    reading.toWireFormat()));
}
~~~

The data stream is subject to RSocket flow control. The server should return a reactive publisher and avoid creating unbounded queues manually. When the client cancels the stream, the pipeline should propagate cancellation back to the source to release resources.

### 4.4. Request-channel

**requestChannel** accepts a payload publisher from the client and returns a payload publisher from the server. Both sides can simultaneously send and receive:

~~~java
@Override
public Flux<Payload> requestChannel(Publisher<Payload> payloads) {
    return Flux.from(payloads)
            .concatMap(inbound -> {
                String command = inbound.getDataUtf8();
                return commandService.process(identity, command)
                        .map(result -> DefaultPayload.create(
                                result.toWireFormat()));
            });
}
~~~

**concatMap** processes sequentially and preserves response order matching input order. If business logic permits parallel processing, you can use **flatMap** with bounded concurrency. Do not use unbounded concurrency when each message calls a remote service or writes to a database.

## 5. Starting the Server with RSocketServer

After creating the acceptor, bind the server to a transport. With TCP:

~~~java
import io.rsocket.RSocketServer;
import io.rsocket.SocketAcceptor;
import io.rsocket.transport.netty.server.CloseableChannel;
import io.rsocket.transport.netty.server.TcpServerTransport;

public final class RSocketServerApplication {

    public static void main(String[] args) {
        SocketAcceptor acceptor = createSocketAcceptor();

        CloseableChannel server = RSocketServer
                .create(acceptor)
                .bind(TcpServerTransport.create("0.0.0.0", 7000))
                .block();

        if (server == null) {
            throw new IllegalStateException(
                    "Unable to bind RSocket server");
        }

        Runtime.getRuntime().addShutdownHook(
                new Thread(server::dispose));

        server.onClose().block();
    }
}
~~~

**RSocketServer.create(acceptor)** creates a server attached to the acceptor. **bind(...)** opens the transport and returns a publisher of **CloseableChannel**. Call **block()** in main to wait for binding to complete, then wait on **onClose()** to keep the server process alive. In a reactive application running on an event loop, do not call block on an event-loop thread.

**0.0.0.0** listens on all network interfaces. In production, choose an interface appropriate for the deployment environment and configure firewall/network policies. Do not expose ports to untrusted networks without enabling TLS and authentication policies.

### 5.1. Switching Transport to WebSocket

The same SocketAcceptor can be used with the WebSocket transport:

~~~java
CloseableChannel server = RSocketServer
        .create(acceptor)
        .bind(WebsocketServerTransport.create("0.0.0.0", 7001))
        .block();
~~~

The WebSocket transport uses the **WebsocketServerTransport** class from the Netty transport's server package.

The transport determines how bytes are transmitted between the two peers. The interaction models, responder, and SocketAcceptor retain the same roles. Clients must connect using the corresponding WebSocket transport; a TCP client cannot connect directly to a WebSocket endpoint.

### 5.2. RSocketServer and ServerTransport

The server can decouple transport configuration from acceptor logic:

~~~java
import io.rsocket.transport.ServerTransport;
import io.rsocket.transport.netty.server.TcpServerTransport;

ServerTransport transport =
        TcpServerTransport.create("localhost", 7000);

CloseableChannel server = RSocketServer
        .create(acceptor)
        .bind(transport)
        .block();
~~~

This is useful when the same application needs to select a transport based on environment configuration. Do not bind multiple servers to the same address/port; each bind requires a valid endpoint and its own lifecycle.

## 6. Connecting from a Client to Verify the Server

An rsocket-java client establishes a connection using **RSocketConnector** and **TcpClientTransport**:

~~~java
import io.rsocket.RSocket;
import io.rsocket.RSocketConnector;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import io.rsocket.transport.netty.client.TcpClientTransport;

RSocket client = RSocketConnector.create()
        .connect(TcpClientTransport.create("localhost", 7000))
        .block();

if (client == null) {
    throw new IllegalStateException("Unable to connect to server");
}

Payload response = client.requestResponse(
        DefaultPayload.create("Lan")).block();

if (response != null) {
    try {
        System.out.println(response.getDataUtf8());
    } finally {
        response.release();
    }
}

client.dispose();
~~~

The example uses **block()** for a small test program. In reactive applications, compose publishers instead of blocking threads. Received payloads use reference-counted buffers; when an application holds a payload beyond a callback or reads manually at the raw API layer, it must respect ownership and release properly.

## 7. Setup Payload and Connection Lifecycle

SocketAcceptor is invoked when a requester establishes an RSocket session. The setup payload can contain:

- Data sent by the client when opening the connection.
- Metadata such as authentication or initialization details.
- Protocol parameters such as MIME types and extension capabilities negotiated during setup.

The server can read setup data and metadata to construct context. For example:

~~~java
SocketAcceptor acceptor = (setup, sendingSocket) -> {
    String clientLabel = setup.getDataUtf8();

    return authenticationService.authenticate(setup)
            .map(identity ->
                    new ClientResponder(
                            identity, sendingSocket, auditService));
};
~~~

**clientLabel** is only a label sent by the client, not proof of identity. Use the authentication result to construct **ClientIdentity**. If setup is invalid or credentials are rejected, terminate acceptance according to policy; do not return a dummy responder and let requests proceed.

### 7.1. One Acceptor, Multiple Connections

RSocketServer accepts multiple connections and invokes the acceptor for each new connection. Each successful accept can create a responder with its own context:

~~~text
RSocketServer
    ├── Connection A -> SocketAcceptor -> Responder A
    ├── Connection B -> SocketAcceptor -> Responder B
    └── Connection C -> SocketAcceptor -> Responder C
~~~

Do not store client identity in a shared mutable field on the acceptor and overwrite it on each new connection. Create a separate responder or context per connection. Shared services may be shared if they are thread-safe and hold no per-client state.

### 7.2. Tracking Connection Closure

A connection can end because the client closes it, a transport error occurs, or the server shuts down. Attach cleanup to the RSocket/session lifecycle to release permits, subscriptions, registry entries, and per-connection resources.

Active streams must react to cancellation. Avoid creating side effects when a responder is instantiated before any corresponding request arrives. If you need to track connection open/close events, use a lifecycle hook appropriate to the RSocket implementation or wrapper; do not confuse connection lifecycle with single-request lifecycle.

## 8. SocketAcceptor and Request Routing

SocketAcceptor decides the responder for a connection, but it is not itself a route dispatcher. RSocket core passes the interaction type and payload; the application must decide how to interpret metadata or routes.

There are two common ways to organize this:

1. **Raw RSocket API**: implement methods in AbstractRSocket and read metadata manually to dispatch to the corresponding service/handler.
2. **Spring Messaging**: use **@MessageMapping** and routing metadata so Spring dispatches to handler methods.

If an application needs routes like **orders.find** or **telemetry.stream**, do not assume **RSocketServer.create(acceptor)** automatically finds methods by route string. Route metadata must be understood and processed by a messaging layer or dispatcher.

### 8.1. When Is a Raw Responder Appropriate?

The raw API is useful when:

- Direct control over RSocket interactions and protocol is needed.
- Building an RSocket library or gateway.
- Specialized transport or connection logic integration is required.
- You want to organize your own dispatcher and payload codecs.

In return, the application must manually manage routing metadata, serialization, validation, security context, and error mapping.

### 8.2. When Is Spring RSocket Appropriate?

Spring RSocket is appropriate when the application already uses Spring and wants to declare handlers via annotations:

~~~java
@Controller
public class GreetingController {

    @MessageMapping("greeting")
    public Mono<String> greeting(String name) {
        return Mono.just("Hello " + name);
    }
}
~~~

Spring provides an integration layer to dispatch by route and convert payloads. Applications configure the RSocket server via Spring Boot or Spring Framework. This approach reduces protocol-level boilerplate, whereas raw RSocketServer/SocketAcceptor provides more direct control.

## 9. Error Management

Distinguish errors while accepting a connection from errors within an interaction:

| Scope | Example | Handling |
|---|---|---|
| Server bind | Port already in use, transport fails to start | Do not mark server ready; report startup error |
| Setup/accept | Invalid credentials, client not allowed to open session | Reject setup per protocol |
| Request handler | Malformed payload, data not found | Return error for the corresponding interaction |
| Stream | Data source error or timeout | Terminate stream and release subscriptions |
| Connection | TCP/WebSocket closed or peer disconnected | Clean up resources per lifecycle |
| Server shutdown | Process stopping intentionally | Stop accepting connections and close channel gracefully |

### 9.1. Do Not Block the Event Loop

RSocket on Netty operates on a non-blocking model. Do not call blocking JDBC, **Thread.sleep**, or **block()** inside handlers running on an event loop. If you must call a blocking API, offload the work to an appropriate scheduler or use a reactive driver.

For example, a blocking operation can be isolated:

~~~java
return Mono.fromCallable(() -> legacyService.load(id))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Do not offload every task to boundedElastic by default. Prefer reactive clients/databases; only isolate genuinely necessary blocking operations and set concurrency limits.

### 9.2. Releasing Payloads and Buffers

Raw API payloads may contain reference-counted ByteBufs. Reading data into an immutable type like String before asynchronous processing is usually simpler than holding onto buffers. If you must hold or pass buffers across asynchronous boundaries, follow the implementation's retain/release rules. Do not release twice or access a buffer after ownership has ended.

## 10. Security and Production Configuration

A server can listen successfully yet still not be ready for production. Additional configuration is needed:

- **TLS** for TCP or secure WebSocket (wss) when traversing untrusted networks.
- **Authentication** in setup or via an appropriate request metadata mechanism.
- **Authorization** by Principal, route, and tenant within each interaction.
- **Payload/metadata size limits** to prevent oversized messages.
- **Keepalive** to detect unresponsive peers.
- **Leasing** if the server wants to regulate the number of new requests per connection.
- **Resumption** if sessions need to resume after transport interruptions and the implementation supports it.
- **Metrics and tracing** to observe connections, requests, streams, errors, and latency.
- **Graceful shutdown** to stop accepting connections and release sessions.

Features such as TLS, keepalive, leasing, and resumption are configured on the server/transport according to the API of the rsocket-java version in use. Do not copy methods from another version without checking dependencies.

## 11. Testing the Server

Test both transport and interactions:

1. Server binds successfully to the expected address and port.
2. TCP client connects and executes request-response.
3. Fire-and-forget reaches the service and errors are observable.
4. Request-stream emits multiple elements and stops when the client cancels.
5. Request-channel receives the input stream and returns the response stream in proper order.
6. Valid setup metadata constructs the right context per connection.
7. Invalid credentials cause setup to be rejected.
8. Two different connections do not share identity or tenant context.
9. Server-initiated interactions using sendingSocket work when the client has a matching responder.
10. Server dispose closes the channel and releases resources.
11. WebSocket transport works when using the matching client transport.
12. Large payloads, slow streams, and sudden connection drops do not cause unbounded buffer growth.

An integration test can start the server on an ephemeral port, create an RSocketConnector client, run interactions, and close both client and server in a finally block. This avoids leaving Netty event loops or listening ports open after the test finishes.

## 12. Common Mistakes

### Thinking SocketAcceptor Is Called Per Request

The acceptor is invoked when establishing a connection. One responder is returned to serve multiple interactions on that session.

### Treating Setup Metadata as Authenticated Data

Client-sent metadata can be forged. Verify credentials before creating a Principal or tenant context.

### Thinking RSocketServer Understands Routes Automatically

RSocket core does not automatically dispatch route strings to Java methods. Use Spring Messaging or write a dispatcher/metadata parser.

### Sharing Mutable State Across Connections

One acceptor can serve multiple connections. Create a separate responder/context per client and share only thread-safe dependencies.

### Blocking Inside Handlers

Blocking on an event loop slows down other interactions on the connection or server. Use reactive APIs or isolate blocking work with bounded concurrency.

### Forgetting Lifecycle Management

Streams or resources may continue holding resources after a client leaves. Attach cleanup to cancellation, completion, and connection close.

### Binding the Server Without Keeping the Process Alive

If the program exits right after bind, the server stops with the process. Manage **CloseableChannel.onClose()** or framework lifecycle.

## 13. Checklist for Building an RSocket Server

Before deployment, verify:

1. rsocket-core and transport-netty dependencies use compatible versions.
2. SocketAcceptor is created with clear accept/setup logic.
3. Setup credentials are verified before accepting connections.
4. Each connection has its own responder and context.
5. Required interactions implement the appropriate methods.
6. Server-initiated requests use sendingSocket in the proper direction.
7. Server binds to the chosen transport, address, and port.
8. Process manages onClose and graceful shutdown.
9. Handlers do not block the event loop and handle cancellation.
10. TLS, authorization, size limits, and observability are configured.
11. Route dispatch is handled by Spring Messaging or a custom dispatcher.
12. Tests cover TCP/WebSocket, interactions, and connection lifecycles.

## 14. Summary

RSocketServer manages the server transport and protocol; SocketAcceptor decides how to accept each connection and returns an RSocket responder. The setup payload provides initialization data, while sendingSocket allows the server to proactively communicate back with the client. A responder can implement request-response, fire-and-forget, request-stream, and request-channel using AbstractRSocket.

To build a server, create an acceptor, bind RSocketServer to a TCP or WebSocket transport, and manage CloseableChannel. In production, authenticate setup, isolate context per connection, handle errors and cancellation, avoid blocking the event loop, secure the transport, and manage lifecycles. When route-based handlers and Spring integration are desired, use Spring Messaging; when direct protocol control is needed, SocketAcceptor and AbstractRSocket provide the right API layer.
