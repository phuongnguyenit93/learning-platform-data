# rsocket-core, rsocket-transport-netty, and rsocket-test Components

## Context: RSocket Java Is Divided into Modules by Responsibility

RSocket Java is the Java implementation of the RSocket protocol. This protocol allows two peers to exchange messages asynchronously over a single connection, supporting request-response, fire-and-forget, request-stream, and request-channel. In Java applications, the library is divided into multiple artifacts to separate the protocol layer, the data transport layer, and testing utilities.

The three commonly used modules are:

- **rsocket-core:** provides the API and core processing of the RSocket protocol, including interaction models, payload, frames, metadata, keepalive, resume, lease, and the SPI for transports.
- **rsocket-transport-netty:** provides a Netty-based transport to run RSocket over TCP or WebSocket.
- **rsocket-test:** provides utilities and fixtures for testing RSocket components.

The dependency flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Java Application"] --> B["rsocket-core"]
    A --> C["rsocket-transport-netty"]
    B --> C
    D["Test Suite"] --> B
    D --> E["rsocket-test"]
    D --> F["reactor-test / StepVerifier"]
    C --> G["TCP or WebSocket"]
~~~

In a production application, core defines how interactions are exchanged and processed; Netty connects peers over the network. When writing tests, rsocket-test adds fixtures to simulate or verify protocol components without having to spin up a full network server for every scenario.

This lesson explains the role of each artifact, how to declare dependencies, how to combine them in a Java application, and how to choose the appropriate testing level.

## 1. rsocket-core: Core API and Protocol

rsocket-core is the central part of RSocket Java. This module defines the contracts that applications use to send or handle interactions. It does not force the application to use a specific transport; transports are provided via additional modules.

### Key APIs

| API or package group | Role |
|---|---|
| io.rsocket.RSocket | Contract for interaction models and connection state |
| io.rsocket.SocketAcceptor | Accepts SETUP and creates an RSocket to handle requests from the peer |
| io.rsocket.Payload | Represents the data and metadata of a payload |
| io.rsocket.util.DefaultPayload | Creates payloads from strings, byte arrays, ByteBuffer, or ByteBuf |
| io.rsocket.core.RSocketConnector | Configures and establishes client-side connections |
| io.rsocket.core.RSocketServer | Configures and starts an RSocket server |
| io.rsocket.exceptions | Exceptions tied to protocol errors and application errors |
| io.rsocket.metadata | Codecs for metadata, routing, authentication, and composite metadata |
| io.rsocket.plugins | Interceptors for transport, connection, and requests |
| io.rsocket.resume, io.rsocket.lease | Components supporting session resumption and leasing |

The RSocket contract can be used on both sides. The client typically holds an RSocket to call the server; the server creates a responder RSocket to handle incoming requests. Because RSocket is a bidirectional protocol, the server-side peer can also send requests back to the client if the client has configured an appropriate responder.

### Four Interaction Models

The methods of RSocket directly represent the data shape of each interaction:

| Method | Return type | Meaning |
|---|---|---|
| requestResponse(Payload) | Mono<Payload> | One request and at most one response |
| fireAndForget(Payload) | Mono<Void> | Sends a request without requiring a business response |
| requestStream(Payload) | Flux<Payload> | One request opens a stream of multiple responses |
| requestChannel(Publisher<Payload>) | Flux<Payload> | Both sides can exchange multiple payloads |

These methods return Reactor publishers. Subscribing triggers the actual data exchange. Therefore, code using core typically chains operations with Mono and Flux rather than managing I/O waiting threads manually.

For example, a request-response client call:

~~~java
Mono<Payload> response = socket.requestResponse(
    DefaultPayload.create("device.status")
);
~~~

Example of a request-stream client call:

~~~java
Flux<Payload> readings = socket.requestStream(
    DefaultPayload.create("sensor-01")
);
~~~

Payload is the object carrying protocol content. Data can be JSON, CBOR, protobuf, or a custom format agreed upon by the application. Metadata can carry routing, authentication, tracing, or auxiliary information. Both peers must agree on MIME types and how payloads are encoded.

### RSocketConnector and RSocketServer

RSocketConnector is the common entry point for creating a client connection. It takes a ClientTransport and returns a Mono<RSocket>. Beyond establishing the connection, the connector also allows configuring data MIME type, metadata MIME type, SETUP payload, keepalive, interceptors, resume, and lease.

RSocketServer starts a server with a SocketAcceptor and a ServerTransport. SocketAcceptor processes the SETUP information of a new connection and creates a responder RSocket for that peer.

~~~java
Mono<RSocket> connection = RSocketConnector.create()
    .dataMimeType("application/json")
    .metadataMimeType("message/x.rsocket.composite-metadata.v0")
    .connect(transport);
~~~

~~~java
Mono<Closeable> server = RSocketServer
    .create(SocketAcceptor.with(responder))
    .bind(serverTransport);
~~~

The snippets above illustrate the API and may need handle type adjustments depending on the specific transport. Both connector and server belong to core; the actual transport is passed in from another module.

### Payload and Memory Management

Payload in RSocket Java is tied to Netty reference counting. This is especially important when working with ByteBuf or enabling zero-copy mode.

- With PayloadDecoder.DEFAULT, data and metadata are copied out of the incoming frame. This approach makes memory management easier.
- With PayloadDecoder.ZERO_COPY, data and metadata are retained slices of the underlying ByteBuf. The application must manage the lifecycle and release the payload promptly after processing completes.
- Do not hold onto a ByteBuf or slice in an asynchronous task after the payload has been released.
- If data needs to be used longer than the payload lifecycle, copy it into an application-owned data type.

Do not enable zero-copy solely out of a desire for speed. Measure performance first, then thoroughly inspect ownership and leaks when enabling this mode.

## 2. rsocket-transport-netty: Transport over TCP and WebSocket

Core defines transport interfaces such as ClientTransport and ServerTransport. rsocket-transport-netty implements those interfaces using Netty and provides adapters to connect over TCP or WebSocket.

Commonly used classes:

| Class | Role |
|---|---|
| TcpClientTransport | Client opens an RSocket connection over TCP |
| TcpServerTransport | Server listens for RSocket over TCP |
| WebsocketClientTransport | Client connects to RSocket over WebSocket |
| WebsocketServerTransport | Server accepts RSocket over WebSocket |

The transport is responsible for connecting byte streams and converting data into frames for core. It does not decide business logic such as looking up devices, creating orders, or processing telemetry.

### When to Use TCP?

TCP is suitable for service-to-service or client/server communication where both sides can use a direct TCP connection. For example, Java services within the same internal network can use TCP to exchange data streams and commands.

Advantages of the TCP transport:

- Direct connection without an intermediate HTTP/WebSocket layer.
- Suitable for communication between backends where you control both ends.
- Can use RSocket's keepalive, frame limit, and fragmentation configurations.

You must design TLS, authentication, network authorization, and connection policies suited to the deployment environment. Do not expose a public RSocket TCP endpoint without access controls.

### When to Use WebSocket?

WebSocket is suitable when clients need to connect through web infrastructure, reverse proxies, or browser environments that support WebSocket. RSocket still preserves its interaction models at the protocol layer; WebSocket is merely the transport carrying frames.

Example of initializing a WebSocket client:

~~~java
ClientTransport transport = WebsocketClientTransport.create(
    URI.create("ws://localhost:8080/rsocket")
);

Mono<RSocket> socket = RSocketConnector.connectWith(transport);
~~~

The URI and path must match the server endpoint. For real deployments over TLS, use WSS and configure the proxy/load balancer for WebSocket upgrade, timeouts, and connection limits.

### Minimal TCP Client/Server Example

The server creates a responder to handle request-response:

~~~java
RSocket responder = new RSocket() {
    @Override
    public Mono<Payload> requestResponse(Payload request) {
        String message = request.getDataUtf8();
        request.release();

        return Mono.just(
            DefaultPayload.create("pong:" + message)
        );
    }
};

Closeable server = RSocketServer
    .create(SocketAcceptor.with(responder))
    .bind(TcpServerTransport.create("localhost", 7000))
    .block();
~~~

The client connects and sends a request:

~~~java
RSocket client = RSocketConnector
    .connectWith(TcpClientTransport.create("localhost", 7000))
    .block();

try {
    Payload response = client
        .requestResponse(DefaultPayload.create("ping"))
        .block();

    try {
        System.out.println(response.getDataUtf8());
    } finally {
        response.release();
    }
} finally {
    client.dispose();
    server.dispose();
}
~~~

The example illustrates wiring core to the Netty TCP transport. In a real application, manage the server handle in the application lifecycle, set timeouts for synchronous operations in startup code, configure MIME types, and handle errors when connections or requests fail.

Since requestResponse returns a Mono, you should not call block() on an event loop or inside a reactive controller. block() in the example only clarifies the sequence of a synchronous demo program; reactive applications should compose publishers and let the runtime manage subscriptions.

## 3. rsocket-test: RSocket Testing Utilities

rsocket-test is a testing artifact, not a dependency needed for production applications. This module provides utilities and fixtures for RSocket projects, helping verify the behavior of protocol components without having to build every test double or mock transport from scratch.

You can use rsocket-test to support testing categories such as:

- Verifying responder and requester logic with a simulated peer.
- Simulating RSocket interactions in controlled scenarios.
- Verifying request, response, cancellation, and error flows.
- Supporting tests of core components without opening real network ports for every test.

Specific class names and fixture APIs depend on the artifact version. Open the Javadoc or inspect the declared version's artifact contents before using a specific helper. Do not copy examples from an older version if packages or constructors have changed.

### Distinguishing rsocket-test from reactor-test

These two dependencies serve different purposes:

| Dependency | Purpose |
|---|---|
| rsocket-test | Fixtures and utilities specific to testing RSocket |
| reactor-test | Tools for testing Reactor publishers, notably StepVerifier and virtual time |
| JUnit Jupiter | Test runner and assertions for Java tests |
| Mockito or AssertJ | Additional mocking and assertions if needed by the project |

StepVerifier belongs to reactor-test, not rsocket-test. If a test uses StepVerifier, declare reactor-test explicitly rather than relying on transitive dependencies.

### Testing Publishers with StepVerifier

The following example tests a mock responder returning the expected response. It verifies the RSocket and Reactor contract without opening a network connection:

~~~java
@Test
void respondsToRequestResponse() {
    RSocket responder = new RSocket() {
        @Override
        public Mono<Payload> requestResponse(Payload request) {
            String value = request.getDataUtf8();
            request.release();

            return Mono.just(
                DefaultPayload.create("pong:" + value)
            );
        }
    };

    Mono<String> result = responder
        .requestResponse(DefaultPayload.create("ping"))
        .map(payload -> {
            try {
                return payload.getDataUtf8();
            } finally {
                payload.release();
            }
        });

    StepVerifier.create(result)
        .expectNext("pong:ping")
        .verifyComplete();
}
~~~

This is a unit test for the contract and signal flow. It does not yet test frame encoding, TCP, WebSocket, SETUP, metadata, or reconnect behavior. Those parts require integration tests with a real transport or suitable fixtures.

### Choosing Tests at the Right Layer

| Testing layer | Appropriate tools | What to verify |
|---|---|---|
| Business logic | JUnit, Mockito, StepVerifier | Payload mapping, error handling, and results |
| RSocket contract | rsocket-test, stubs, or fixtures | Interaction models, demand, cancellation |
| Transport integration | rsocket-transport-netty and loopback server/client | SETUP, frames, TCP/WebSocket connections |
| Load testing | Test harness and load measurement tools | Throughput, latency, concurrency, buffers, and backpressure |

Do not use a unit test to conclude that the transport works properly. Conversely, there is no need to spin up a real TCP server for every check of a payload transformation function.

## 4. Declaring Dependencies in Maven and Gradle

The artifacts share the group ID io.rsocket. Keep RSocket module versions consistent to avoid API and dependency conflicts.

The examples below use version 1.1.5 as an illustrative baseline. In real deployments, choose a release version compatible with the Spring Boot, Reactor, and Netty versions your application uses. Avoid mixing releases and snapshots in the same runtime.

### Maven

~~~xml
<properties>
    <rsocket.version>1.1.5</rsocket.version>
</properties>

<dependencies>
    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-core</artifactId>
        <version>${rsocket.version}</version>
    </dependency>

    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-transport-netty</artifactId>
        <version>${rsocket.version}</version>
    </dependency>

    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-test</artifactId>
        <version>${rsocket.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

In a real project, you can replace repeated versions with a property or import a BOM if the project already manages dependencies via a BOM. Test libraries such as JUnit Jupiter and reactor-test should be declared according to the project's dependency management.

### Gradle Kotlin DSL

~~~kotlin
val rsocketVersion = "1.1.5"

dependencies {
    implementation("io.rsocket:rsocket-core:$rsocketVersion")
    implementation("io.rsocket:rsocket-transport-netty:$rsocketVersion")

    testImplementation("io.rsocket:rsocket-test:$rsocketVersion")
    testImplementation("io.projectreactor:reactor-test")
}
~~~

If the project uses Spring Boot, check whether spring-boot-starter-rsocket already provides the appropriate core and transport. Avoid adding a different RSocket version that overrides the version managed by Spring Boot without checking compatibility.

### Which Modules Should Appear on Each Classpath?

| Module | Runtime application | Test classpath |
|---|---:|---:|
| rsocket-core | Yes | Yes |
| rsocket-transport-netty | Yes if running Netty TCP/WebSocket | Yes when testing Netty transport |
| rsocket-test | No | Yes |
| reactor-test | No | Yes when testing Mono/Flux with StepVerifier |

An application that only uses the RSocket API over a different transport may not need rsocket-transport-netty. Conversely, an application using Netty TCP or WebSocket requires transport-netty at runtime.

## 5. How the Three Modules Work Together in an Application

An initialization and request-response processing flow typically proceeds as follows:

1. The application creates an RSocket responder and registers it with a SocketAcceptor.
2. RSocketServer in core receives the SocketAcceptor.
3. TcpServerTransport or WebsocketServerTransport in Netty opens the endpoint.
4. The client creates a TcpClientTransport or WebsocketClientTransport.
5. RSocketConnector in core performs SETUP and creates the client RSocket.
6. The client invokes an interaction model; core creates and processes frames over the transport.
7. The server responder receives the payload, executes logic, and returns a response publisher.
8. When the application shuts down, the client and server handles are disposed according to their lifecycle.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant Core as rsocket-core
    participant Netty as rsocket-transport-netty
    participant Peer as Remote Peer
    App->>Core: Create RSocketServer / RSocketConnector
    Core->>Netty: bind or connect transport
    Netty->>Peer: TCP or WebSocket
    Peer-->>Core: SETUP / request frames
    Core-->>App: Invoke responder RSocket
    App-->>Core: Mono or Flux response
    Core->>Netty: Encode and send frames
    Netty->>Peer: Response payload
~~~

rsocket-test is not on the production execution path. It participates during development and testing, helping verify core behavior or build test fixtures.

## 6. Common Mistakes When Using These Modules

| Practice | Consequence | Resolution |
|---|---|---|
| Adding only rsocket-core while calling TCP transport | No TCP client/server implementation classes available | Add rsocket-transport-netty |
| Putting rsocket-test on runtime | Production classpath contains test-only dependencies | Use test scope or testImplementation |
| Using rsocket-test instead of reactor-test | Missing StepVerifier or required publisher test tools | Declare reactor-test separately |
| Using different versions across artifacts | Potential binary compatibility or dependency conflicts | Align versions or use a BOM |
| Assuming core opens sockets by itself | No executing transport | Pass ClientTransport/ServerTransport to connector/server |
| Using WebSocket but forgetting the endpoint path | Client cannot connect to server | Align the URI and WebSocket endpoint configuration |
| Calling block() on an event loop | Blocks other requests | Compose Mono/Flux and only block at demo or imperative app boundaries |
| Ignoring payload ownership | Potential ByteBuf leaks or premature release | Track reference counts and release at the right time |
| Enabling ZERO_COPY without managing buffers | Memory leaks or accessing released buffers | Only use when ownership is understood and leak-tested |
| Only unit testing responder and concluding transport works | Misses frame, SETUP, network, and lifecycle bugs | Add integration tests with Netty |
| Closing client RSocket but forgetting server handle | Server listener may remain running | Dispose both client and server in their respective lifecycles |

## 7. Learning and Practice Path

You can learn the modules in the following sequence:

1. **Start with rsocket-core:** read the contracts of RSocket, Payload, SocketAcceptor, RSocketConnector, and RSocketServer.
2. **Add rsocket-transport-netty:** build a TCP server and TCP client, then try switching to WebSocket.
3. **Inspect payloads:** exchange data and metadata, agree on MIME types, and manage buffers.
4. **Try the interaction models:** request-response, fire-and-forget, request-stream, and request-channel.
5. **Add tests:** use rsocket-test for RSocket fixtures, reactor-test for publishers, and Netty loopback for transport integration.
6. **Expand operational readiness:** verify keepalive, timeouts, cancellation, resume, lease, payload limits, and frame logging.

When debugging, you can enable the RSocket frame logger at an appropriate level to observe exchanged frames. In production, control log levels carefully because payloads or metadata may contain sensitive information.

## Conclusion

The three modules have complementary responsibilities. rsocket-core provides the contracts and protocol processing; rsocket-transport-netty sends frames over TCP or WebSocket; rsocket-test assists in building tests for RSocket components.

Start with core to understand the API and interaction models, add Netty when network connectivity is needed, and keep test utilities on the test classpath. Keep artifact versions consistent, manage Payload lifecycles properly, and combine unit tests with integration tests. When the boundaries between protocol, transport, and tests are clear, Java RSocket applications become easier to configure, test, and operate.

## References

- [RSocket Java source repository](https://github.com/rsocket/rsocket-java)
- [rsocket-core 1.1.5 API](https://javadoc.io/doc/io.rsocket/rsocket-core/1.1.5/index.html)
- [rsocket-transport-netty 1.1.5 API](https://javadoc.io/doc/io.rsocket/rsocket-transport-netty/1.1.5/index.html)
- [rsocket-test 1.1.5 API](https://javadoc.io/doc/io.rsocket/rsocket-test/1.1.5/index.html)
- [rsocket-test artifact information](https://socket.dev/maven/package/io.rsocket/rsocket-test/1.1.5)
