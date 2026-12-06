# Testing RSocket Java with Network-Free Local Transport

When testing RSocket, you do not always need to open TCP sockets or start a WebSocket server. RSocket Java provides **Local Transport** to connect an RSocket server and client in the same process over an in-process transport channel. This lets both real RSocket peers run, perform SETUP, and execute interactions through the protocol stack without touching network interfaces, the IP stack, or OS TCP sockets.

Local Transport is ideal for fast integration tests: verifying request-response, fire-and-forget, request-stream, request-channel, metadata, errors, cancellation, and flow control. It sits between mock-based unit tests and network integration tests using TCP/WebSocket.

This article uses JUnit 5, Reactor Test, and LocalServerTransport/LocalClientTransport. Examples use RSocket Java 1.1.x APIs; keep RSocket artifact versions aligned with your project's dependency management.

## 1. What Is Local Transport?

RSocket Java separates the protocol engine from the transport. Server and client exchange frames via the ServerTransport, ClientTransport, and DuplexConnection abstractions. Local Transport provides two in-memory endpoints:

- LocalServerTransport registers a server under a local name.
- LocalClientTransport connects to the server by that name.
- RSocketServer still processes SETUP and creates a responder.
- RSocketConnector still creates a requester and executes interactions.
- Both RSocket peers still communicate via frames and Reactive Streams semantics.

~~~mermaid
flowchart LR
    A[Test / JUnit] --> B[RSocketConnector]
    B --> C[LocalClientTransport]
    C <-->|In-memory duplex connection| D[LocalServerTransport]
    D --> E[RSocketServer]
    E --> F[SocketAcceptor / RSocket Handler]
    F --> G[Mono / Flux]
~~~

The key point is that the test still uses real RSocket client and server instances. Local Transport replaces network I/O with an in-memory local connection.

### What Can Local Transport Verify?

- Server bind and client connect through the transport abstraction.
- SETUP and RSocket connection lifecycle.
- Request-response, fire-and-forget, request-stream, and request-channel.
- Payload data/metadata, routing, or setup payloads when configured by the test.
- Responses, application errors, cancellation, and stream completion.
- Demand and flow control at the Reactive Streams/RSocket level.
- Interceptors or responder logic attached to the RSocket stack.
- Spring handler integration when the server is built with RSocketMessageHandler.

### What Cannot Local Transport Verify?

- Real TCP sockets, IP routing, DNS, firewalls, and network policies.
- TLS handshakes, certificates, cipher suites, or mTLS.
- HTTP Upgrade and WebSocket framing.
- Proxies, load balancers, ingress, and network timeouts.
- Packet loss, retransmissions, congestion, MTU, and network jitter.
- Network partitions, reconnect storms, or real Wi-Fi/mobile handoffs.
- Latency and throughput representative of production environments.

Therefore, Local Transport is a fast integration test layer. You still need targeted network tests to verify TCP/WebSocket and deployment infrastructure.

## 2. Choosing the Right Testing Layer

Three layers are typically combined:

| Layer | Components Exercised | Best Used For | Limitations |
|---|---|---|---|
| Unit test | Handler/service with mocks or test publishers | Business rules, error branches, mappings | Does not test the RSocket protocol |
| Local Transport test | RSocket Java client and server in the same JVM | SETUP, interactions, frame handling, demand, cancel, metadata | No network I/O |
| Network integration test | Client and server over real TCP/WebSocket | Transport, TLS, proxy, ports, handshakes, network behavior | Slower and requires network resource management |

Avoid mocking RSocket everywhere. Mocks are useful for unit logic, but miss errors in wiring requesters/responders or handling streams across the protocol.

Conversely, you do not need to open a TCP server for every simple business test. Local Transport lets you cover many scenarios with fewer environmental dependencies.

## 3. Adding the Local Transport Dependency

The Local Transport artifact is a separate module of RSocket Java. If your project does not already manage versions through Spring Boot or the RSocket BOM, declare all RSocket artifacts at the same version.

Gradle Groovy example:

~~~groovy
dependencies {
    implementation "io.rsocket:rsocket-core:1.1.5"

    testImplementation "io.rsocket:rsocket-transport-local:1.1.5"
    testImplementation "io.projectreactor:reactor-test"
    testImplementation "org.junit.jupiter:junit-jupiter"
    testImplementation "org.assertj:assertj-core"
}

test {
    useJUnitPlatform()
}
~~~

If your application uses Spring Boot dependency management, let the BOM manage compatible versions. Do not override `rsocket-transport-local` alone to a different version than `rsocket-core`.

In a Maven project, the corresponding test dependencies are:

~~~xml
<dependency>
    <groupId>io.rsocket</groupId>
    <artifactId>rsocket-transport-local</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If Maven does not use a BOM or dependency management, declare an RSocket version matching the `rsocket-core` version used by the application.

## 4. Initializing a Local RSocket Server and Client

A test needs to perform four steps:

1. Generate a unique local server name for the test.
2. Bind RSocketServer with LocalServerTransport.
3. Connect RSocketConnector with LocalClientTransport.
4. Dispose both client and server after the test finishes.

The server name must be unique so parallel tests do not accidentally connect to another test's server.

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.SocketAcceptor;
import io.rsocket.core.RSocketConnector;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.local.LocalClientTransport;
import io.rsocket.transport.local.LocalServerTransport;
import io.rsocket.util.DefaultPayload;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.UUID;

class LocalRSocketTest {

    private String serverName;
    private Disposable server;
    private RSocket client;

    @BeforeEach
    void setUp() {
        serverName = "rsocket-test-" + UUID.randomUUID();

        SocketAcceptor acceptor =
            SocketAcceptor.with(new AbstractRSocket() {
                @Override
                public Mono<Payload> requestResponse(Payload payload) {
                    return Mono.just(
                        DefaultPayload.create(
                            "echo:" + payload.getDataUtf8()));
                }
            });

        server = RSocketServer.create(acceptor)
            .bind(LocalServerTransport.create(serverName))
            .block(Duration.ofSeconds(5));

        client = RSocketConnector.connectWith(
                LocalClientTransport.create(serverName))
            .block(Duration.ofSeconds(5));
    }

    @AfterEach
    void tearDown() {
        if (client != null) {
            client.dispose();
        }

        if (server != null) {
            server.dispose();
        }
    }
}
~~~

This is the setup skeleton. The tests below can live in the same class or in dedicated test classes. Condensed snippets require additional imports such as Flux, Publisher, StepVerifier, and AssertJ.

bind(...).block(...) returns a handle to stop the server. connectWith(...).block(...) returns the RSocket client. Both are created before the test sends requests.

### Why Dispose?

If you fail to close the client and server:

- The local server may remain registered under the old name.
- Connection and stream state can leak across tests.
- Repeated or parallel test runs can interfere with each other.
- Buffers and resources stay retained, increasing test suite memory usage.
- Cleanup errors may appear as failures in subsequent tests.

Place cleanup in `@AfterEach`, or use an extension managing lifecycle when multiple tests share a fixture pattern.

## 5. Testing Request-Response with StepVerifier

Request-response opens an interaction and receives at most one response. Use StepVerifier to check the data and terminal signal.

Handler:

~~~java
@Override
public Mono<Payload> requestResponse(Payload payload) {
    String input = payload.getDataUtf8();

    return Mono.just(
        DefaultPayload.create("echo:" + input));
}
~~~

Test:

~~~java
@Test
void requestResponseReturnsExpectedPayload() {
    Mono<String> result = client
        .requestResponse(DefaultPayload.create("hello"))
        .map(Payload::getDataUtf8);

    StepVerifier.create(result)
        .expectNext("echo:hello")
        .verifyComplete();
}
~~~

The test verifies:

- The client sends the request over Local Transport.
- The server receives the request and invokes the handler.
- The response returns to the client.
- The payload decodes to the expected content.
- The interaction completes normally.

verifyComplete() checks both the value and the completion signal. If a test risks hanging indefinitely, use `verify(Duration.ofSeconds(5))` to enforce a verification timeout.

## 6. Testing Request-Stream

Request-stream opens one interaction that can emit multiple payloads. Tests must verify ordering, item count, and completion.

Handler:

~~~java
@Override
public Flux<Payload> requestStream(Payload payload) {
    String prefix = payload.getDataUtf8();

    return Flux.range(1, 3)
        .map(index ->
            DefaultPayload.create(prefix + index));
}
~~~

Test:

~~~java
@Test
void requestStreamEmitsAllItemsInOrder() {
    Flux<String> result = client
        .requestStream(DefaultPayload.create("item-"))
        .map(Payload::getDataUtf8);

    StepVerifier.create(result)
        .expectNext("item-1")
        .expectNext("item-2")
        .expectNext("item-3")
        .verifyComplete();
}
~~~

This test verifies the responder emits all three elements in order. Using `Flux.range` creates a bounded, demand-respecting source suitable for testing stream completion.

For infinite streams, do not wait on verifyComplete(). Use `take`, `thenCancel`, or an explicit stop condition so the test can release resources.

## 7. Testing Bidirectional Request-Channel

Request-channel receives a stream of payloads from the requester and returns a stream of payloads from the responder. Both sides can emit multiple elements.

Handler:

~~~java
@Override
public Flux<Payload> requestChannel(
        Publisher<Payload> payloads) {

    return Flux.from(payloads)
        .map(Payload::getDataUtf8)
        .map(value ->
            DefaultPayload.create("ack:" + value));
}
~~~

Test:

~~~java
@Test
void requestChannelProcessesInputStream() {
    Flux<Payload> requests = Flux.just("a", "b", "c")
        .map(DefaultPayload::create);

    Flux<String> responses = client
        .requestChannel(requests)
        .map(Payload::getDataUtf8);

    StepVerifier.create(responses)
        .expectNext("ack:a")
        .expectNext("ack:b")
        .expectNext("ack:c")
        .verifyComplete();
}
~~~

This test checks one input stream and its corresponding response stream. For richer business logic, test separately:

- Order of received requests.
- Matching responses to the right commands.
- Behavior when the request publisher completes early.
- Behavior when one side emits an error.
- Cancellation when the requester stops reading responses.
- Independent backpressure in both directions.

Request-channel is not merely a request-stream with multiple inputs. It is a bidirectional interaction with independent demand and terminal signals on both sides.

## 8. Testing Fire-and-Forget and Understanding Completion

Fire-and-forget sends a request with no response payload. Client-side `Mono<Void>` completes once the send finishes per the client contract; that is not a business acknowledgment proving the server committed data.

A handler can record the event:

~~~java
private final AtomicReference<String> receivedEvent =
    new AtomicReference<>();

@Override
public Mono<Void> fireAndForget(Payload payload) {
    receivedEvent.set(payload.getDataUtf8());
    return Mono.empty();
}
~~~

When a test needs to prove the handler was called, use a test synchronization signal such as CountDownLatch or a test sink. Do not check only that the client send Mono completed and conclude the event was durably stored.

Example with a latch:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

private final CountDownLatch eventReceived =
    new CountDownLatch(1);
private final AtomicReference<String> receivedEvent =
    new AtomicReference<>();

@Override
public Mono<Void> fireAndForget(Payload payload) {
    receivedEvent.set(payload.getDataUtf8());
    eventReceived.countDown();
    return Mono.empty();
}

@Test
void fireAndForgetReachesResponder() throws Exception {
    client.fireAndForget(DefaultPayload.create("event-1"))
        .block(Duration.ofSeconds(5));

    assertThat(eventReceived.await(5, TimeUnit.SECONDS))
        .isTrue();
    assertThat(receivedEvent.get()).isEqualTo("event-1");
}
~~~

In real tests, reset latches and state per test instance. If you want to verify business persistence, wait until the test store or database confirms the committed state.

## 9. Testing Application Errors

A handler can return an error publisher. RSocket propagates the interaction error across the protocol so the requester receives a terminal error.

Handler:

~~~java
@Override
public Mono<Payload> requestResponse(Payload payload) {
    String input = payload.getDataUtf8();

    if ("invalid".equals(input)) {
        return Mono.error(
            new IllegalArgumentException("invalid request"));
    }

    return Mono.just(DefaultPayload.create("ok:" + input));
}
~~~

Test:

~~~java
@Test
void requestResponsePropagatesApplicationError() {
    Mono<Payload> result = client.requestResponse(
        DefaultPayload.create("invalid"));

    StepVerifier.create(result)
        .expectErrorSatisfies(error ->
            assertThat(error)
                .hasMessageContaining("invalid request"))
        .verify();
}
~~~

On the client side, exceptions may be translated into an RSocket error type rather than preserving the server's exact exception class. Assert on error codes or messages according to the required contract instead of assuming exception classes match on both sides.

Distinguish application errors from connection errors:

- Application errors typically terminate the current interaction.
- Connection errors can impact multiple active streams.
- Setup rejection happens before the RSocket connection is ready.
- Client-side timeouts can occur even while the server continues processing.

Test each category separately if the application has distinct retry or recovery logic.

## 10. Testing Cancellation

When a requester cancels a subscription, RSocket sends CANCEL for that stream. The responder should stop upstream work to avoid continuing queries or emitting data with no consumer left.

A handler can record cancellation:

~~~java
private final CountDownLatch streamCancelled =
    new CountDownLatch(1);

@Override
public Flux<Payload> requestStream(Payload payload) {
    String prefix = payload.getDataUtf8();

    return Flux.interval(Duration.ofMillis(10))
        .map(index ->
            DefaultPayload.create(prefix + index))
        .doOnCancel(streamCancelled::countDown);
}
~~~

Test:

~~~java
@Test
void cancellingStreamCancelsResponderPublisher()
        throws Exception {

    Flux<String> result = client
        .requestStream(DefaultPayload.create("tick-"))
        .take(2)
        .map(Payload::getDataUtf8);

    StepVerifier.create(result)
        .expectNext("tick-0")
        .expectNext("tick-1")
        .verifyComplete();

    assertThat(streamCancelled.await(5, TimeUnit.SECONDS))
        .isTrue();
}
~~~

`take(2)` cancels upstream after receiving two items. The latch waits for CANCEL to reach the responder and confirms the server-side publisher was cancelled.

Cancellation matters for streams holding database cursors, event subscriptions, timers, and resource handles. If a handler ignores cancellation, tests may show publishers continuing to run after the client stops consuming.

## 11. Testing Demand and Backpressure

Local Transport lets you test how subscriber demand affects a stream. Use a demand-controllable source like `Flux.range` to avoid generating unbounded data in tests.

~~~java
@Test
void requestStreamFollowsDownstreamDemand() {
    Flux<String> result = client
        .requestStream(DefaultPayload.create("item-"))
        .map(Payload::getDataUtf8);

    StepVerifier.create(result, 1)
        .expectNext("item-1")
        .thenRequest(2)
        .expectNext("item-2", "item-3")
        .verifyComplete();
}
~~~

The test starts with demand for one item, then requests two more items. It confirms the stream continues emitting according to the requester's demand.

You can expand tests to cover:

- Consumer requesting in small batches.
- Slow consumer with a fast producer.
- Buffer overflow per application policy.
- Cancellation when the consumer no longer needs data.
- Request-channel with different speeds in the two directions.

Do not use an unbounded unthrottled source in backpressure tests. If a source ignores demand, tests can grow queues without bound and hang or spike memory usage.

## 12. Testing Data and Metadata

RSocket payloads can carry both data and metadata. With the raw RSocket API, you can construct payloads containing both parts and verify the responder receives the expected contents.

Handler:

~~~java
@Override
public Mono<Payload> requestResponse(Payload payload) {
    String data = payload.getDataUtf8();
    String metadata = payload.hasMetadata()
        ? payload.getMetadataUtf8()
        : "";

    return Mono.just(DefaultPayload.create(
        "echo:" + data,
        "seen:" + metadata));
}
~~~

Test:

~~~java
@Test
void requestResponsePreservesMetadata() {
    Payload request =
        DefaultPayload.create("hello", "trace-123");

    Mono<String> result = client.requestResponse(request)
        .map(response ->
            response.getDataUtf8()
                + "|"
                + response.getMetadataUtf8());

    StepVerifier.create(result)
        .expectNext("echo:hello|seen:trace-123")
        .verifyComplete();
}
~~~

This tests raw metadata. If the application uses composite metadata, routing, authentication, or tracing extensions, test the MIME types and matching codecs too. Metadata with valid bytes but the wrong MIME type still may not decode as the application expects.

## 13. Testing Spring @MessageMapping over Local Transport

When testing Spring Messaging routing and codecs, you can use `RSocketMessageHandler` as the responder for `RSocketServer`, then build a requester with `LocalClientTransport`.

Example controller:

~~~java
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.rsocket.RSocketMessageHandler;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.stereotype.Controller;

@Controller
static class EchoController {

    @MessageMapping("echo")
    Mono<Message> echo(Message request) {
        return Mono.just(
            new Message("echo:" + request.value()));
    }
}

record Message(String value) {}
~~~

Setting up the Spring responder:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders ->
        encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders ->
        decoders.add(new Jackson2JsonDecoder()))
    .build();

SocketAcceptor acceptor =
    RSocketMessageHandler.responder(
        strategies,
        new EchoController());

Disposable server = RSocketServer.create(acceptor)
    .bind(LocalServerTransport.create(serverName))
    .block(Duration.ofSeconds(5));
~~~

Creating the client requester:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .transport(LocalClientTransport.create(serverName));
~~~

Testing the route:

~~~java
Mono<Message> result = requester
    .route("echo")
    .data(new Message("hello"))
    .retrieveMono(Message.class);

try {
    StepVerifier.create(result)
        .expectNext(new Message("echo:hello"))
        .verifyComplete();
} finally {
    requester.dispose();
    server.dispose();
}
~~~

When the test finishes, call `requester.dispose()` and `server.dispose()`. `RSocketRequester.Builder.transport(ClientTransport)` accepts a pre-built transport, so no TCP port is needed to test `@MessageMapping`.

This approach exercises Spring route mapping, serialization/deserialization, and RSocket interactions together. If your application relies on Spring Boot auto-configuration, security interceptors, custom codecs, or `@ConnectMapping`, wire those beans/configurations into the test rather than testing a standalone controller in isolation.

## 14. Testing SETUP and Rejected Connections

SETUP initializes the RSocket connection. If the application uses setup data or metadata, you can inspect `ConnectionSetupPayload` with the full `SocketAcceptor` signature.

Example acceptor validating setup and creating a responder:

~~~java
SocketAcceptor acceptor = (setup, sendingSocket) -> {
    String setupData = setup.getDataUtf8();

    if (!"test-client".equals(setupData)) {
        return Mono.error(
            new IllegalStateException("unexpected setup data"));
    }

    return Mono.just(new AbstractRSocket() {
        @Override
        public Mono<Payload> requestResponse(Payload payload) {
            return Mono.just(
                DefaultPayload.create("accepted"));
        }
    });
};
~~~

The client can send a setup payload:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .setupPayload(DefaultPayload.create("test-client"));

RSocket client = connector
    .connect(LocalClientTransport.create(serverName))
    .block(Duration.ofSeconds(5));
~~~

Setup rejection tests must verify the connection fails to establish and check the error per the contract. Do not rely on ordinary request-response tests to assume setup rejection works.

If the application authenticates via setup metadata, construct metadata with the proper MIME type and verify principal/authorization on the server. Local tests verify auth logic at the protocol/application layer; they do not test TLS certificates or WebSocket Origin checks.

## 15. Test Isolation and Parallel Execution

Local Transport uses the server name for clients to locate the local endpoint. A fixed name like `test-server` can cause concurrent tests to share an address or collide with a leftover server from an earlier test.

Generate a unique name:

~~~java
String serverName =
    "rsocket-" + UUID.randomUUID();
~~~

Isolation guidelines:

- Give each test its own server and client, unless explicitly testing multiple clients against one server.
- Dispose the requester/client before stopping the server.
- Avoid sharing mutable state across tests unnecessarily.
- Reset latches, sinks, counters, and fixtures for every test.
- Do not depend on test execution order.
- Configure timeouts for connect, block, and StepVerifier.
- When running in parallel, ensure every server name is unique.

To test multiple clients connecting to one server, intentionally create multiple clients using the same server name and close all clients after the test.

## 16. Testing Multiple Clients and Multiple Local Connections

Local Transport can verify that a server handles multiple independent connections. For example, create two requesters pointing to the same server address:

~~~java
RSocket first = RSocketConnector.connectWith(
    LocalClientTransport.create(serverName))
    .block(Duration.ofSeconds(5));

RSocket second = RSocketConnector.connectWith(
    LocalClientTransport.create(serverName))
    .block(Duration.ofSeconds(5));
~~~

Then send requests from both clients and assert per-session state. This is useful to verify:

- Session state does not leak across clients.
- SETUP metadata is processed independently per connection.
- Disposing one client does not disrupt another client.
- The server frees resources when a single connection closes.
- Multiple connections operate concurrently without mixing responses.

Do not substitute two requesters over a single connection for multi-connection tests. Multiplexing streams on one connection and managing independent connections are two distinct scenarios.

## 17. Managing Payloads and ByteBufs in Tests

RSocket Java payloads are built on Netty's reference counting. With `PayloadDecoder.DEFAULT`, data and metadata are copied independently; applications do not manually manage underlying frame buffers as in zero-copy mode.

If tests or the application enable `PayloadDecoder.ZERO_COPY`, payloads hold retained slices of frame buffers. You must manage release timing carefully. Never retain a Payload after the handler completes unless properly retained.

Common mistakes:

- Reading a payload without releasing it in zero-copy code.
- Releasing a payload before an asynchronous publisher finishes using it.
- Passing the same Payload instance to multiple subscribers without managing reference counts.
- Accessing an already-released payload in assertions.
- Calling `retain()` unnecessarily and creating leaks.

For standard tests, keeping the default decoder keeps code simpler. Add zero-copy tests only when the application actually uses zero-copy mode and needs ownership verified.

## 18. Testing Connection-Level Timeouts and Errors

Local Transport can test several RSocket-level lifecycle failures:

- Client disposes the connection.
- Server disposes or closes the connection.
- Handler returns an error.
- Request is cancelled.
- Setup is rejected.
- Active streams terminate when the connection closes.

However, Local Transport does not create real network partitions. Calling `client.dispose()` simulates a client-side close, not packet loss, TCP retransmissions, or proxy resets.

To test retry/reconnect, you can manually dispose and restart a local server. However, network fault injection, TCP resets, or WebSocket close codes require testing over the corresponding network transport.

## 19. Using StepVerifier to Verify Signals, Not Only Data

A reactive publisher has three critical terminal outcomes:

- `onComplete`: normal completion.
- `onError`: error termination.
- `cancel`: subscriber actively stops receiving.

Tests should verify the signal matching the contract. Tests that only call `block()` and compare a value often miss cancellation, ordering, and element counts.

Example:

~~~java
StepVerifier.create(client.requestStream(
        DefaultPayload.create("item-")))
    .expectNext("item-1")
    .thenCancel()
    .verify();
~~~

This verifies the requester actively cancels the subscription after the first item. To confirm the responder received cancellation, add a latch or test sink on the server side.

For long-lived streams, tests should define a deterministic stop condition so the suite never hangs.

## 20. Common Mistakes When Using Local Transport

| Mistake | Consequence | Fix |
|---|---|---|
| Using the same server name across all tests | Tests collide or connect to the wrong server | Generate a unique name per test |
| Not disposing client/server | Resources and state leak across tests | Clean up in `@AfterEach` |
| Using `block()` without timeout | Tests can hang indefinitely | Set timeouts on connect and verification |
| Testing only mocked RSocket | Misses protocol/transport integration bugs | Add Local Transport tests |
| Treating FNF completion as business ACK | Falsely asserts the server committed data | Wait on a dedicated business signal |
| Not testing cancellation | Upstream keeps running | Use `take`/`thenCancel` and verify cleanup |
| Using unbounded unthrottled sources | Queues or test runtimes grow without bound | Use bounded sources or cancellation |
| Enabling zero-copy without releasing | Buffer leaks | Verify ownership and reference counts |
| Using Local Transport to claim TCP/TLS works | Misses networking bugs | Add TCP/WebSocket integration tests |
| Testing only raw RSocket when using Spring routes | Leaves `@MessageMapping`/codecs untested | Wire `RSocketMessageHandler` and `RSocketRequester` |

## 21. Recommended Test Matrix

A baseline test suite can be structured as follows:

| Area | Minimum Tests | Tools |
|---|---|---|
| Connection | Server bind, client connect, dispose | JUnit 5 |
| Request-response | Valid response, error propagation | StepVerifier |
| Fire-and-forget | Handler receives event | CountDownLatch/test sink |
| Request-stream | Order, item count, completion | StepVerifier |
| Request-channel | Input stream and response stream | StepVerifier |
| Cancellation | CANCEL stops server-side publisher | StepVerifier + latch |
| Flow control | Demand in batches | StepVerifier with initial request |
| Metadata | Correct data and metadata | DefaultPayload |
| SETUP | Setup data/metadata and rejection | SocketAcceptor |
| Spring Messaging | `@MessageMapping`, codecs, routes | RSocketMessageHandler + RSocketRequester |
| Multi-client | Session isolation and concurrent connections | Multiple LocalClientTransports |
| Cleanup | Resources closed after test | JUnit lifecycle |

You do not need to put every test in one class. Split them by scope: raw protocol, Spring messaging, security, lifecycle, and domain behavior.

## 22. When Must Network Tests Be Added?

Local Transport does not replace network testing. Add network integration tests whenever changes involve:

- TCP/WebSocket transport configuration.
- TLS, certificates, and handshake authentication.
- WebSocket endpoints and HTTP mapping paths.
- Reverse proxies, ingress, and load balancers.
- Max frame size, fragmentation, or network buffers.
- Keepalive timeouts and connection idle timeouts.
- Reconnect/resumption across network interruptions.
- Clients in separate processes, containers, or hosts.
- Network latency, throughput, or packet failures.

A balanced suite usually has many unit tests, a solid set of Local Transport integration tests, and fewer targeted network tests covering infrastructure boundaries.

## 23. Workflow for Writing a Local Transport Test

You can follow this workflow for each new interaction or route:

1. Identify the behavior to prove: protocol, mapping, or business logic.
2. Generate a unique server name for the test.
3. Start `RSocketServer` with a real responder or Spring `RSocketMessageHandler`.
4. Connect with `LocalClientTransport`.
5. Send requests using `RSocket` or `RSocketRequester`.
6. Use `StepVerifier` to check payloads and terminal signals.
7. Verify side effects using a test sink, latch, or fake repository.
8. Verify cancellation/cleanup if the route opens a long-lived stream.
9. Dispose the client/requester and server in all paths.
10. Run the test standalone and again in a parallel suite.

Tests should assert observable behavior. Avoid asserting internal implementation details like specific Stream IDs or exact scheduler timing unless that is part of the application contract.

## 24. Pre-Merge Checklist

- Selected the right level among unit, Local Transport, or network tests.
- `rsocket-transport-local` is present in test scope.
- RSocket artifacts use compatible versions.
- Each test uses a unique server name.
- Server and client have clear lifecycle management.
- Client/requester is disposed after the test.
- Server is disposed after the test.
- Timeouts are set for connect and verification.
- Request-response tests both success and error cases.
- Streams test ordering, completion, and cancellation.
- Channels test both input and output streams.
- Fire-and-forget is not mistaken for a business acknowledgment.
- Metadata/SETUP are tested if used by the application.
- Spring `@MessageMapping` is tested through a Spring responder if annotations are used.
- Zero-copy ownership is tested if enabled.
- Network-specific behaviors have dedicated TCP/WebSocket tests.

## 25. Conclusion

RSocket Java's Local Transport lets a real client and server run inside the same JVM without opening network connections. It is well suited for quickly testing SETUP, request-response, fire-and-forget, request-stream, request-channel, metadata, errors, cancellation, and flow control.

Combining `LocalServerTransport`, `LocalClientTransport`, JUnit 5, and `StepVerifier` lets integration tests verify both payloads and reactive signals. When using Spring Messaging, you can wire `RSocketMessageHandler` and `RSocketRequester` over Local Transport to test `@MessageMapping` and codecs without allocating TCP ports.

Give every test its own server name, set timeouts, and always dispose resources. Local Transport does not verify TLS, WebSocket handshakes, or real network behavior; add network tests at those boundaries for full confidence.

References:
- [RSocket Java – Repository and transport modules](https://github.com/rsocket/rsocket-java)
- [RSocket Java – RSocketServer Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java – RSocketConnector Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [Spring Framework – RSocket Reference](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework – RSocketRequester.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)
- [Project Reactor – Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
