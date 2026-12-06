# Testing All Four Interaction Models and Reverse Requests

RSocket defines four core interaction models: request-response, fire-and-forget, request-stream, and request-channel. All four share the same connection, yet differ in lifecycle, data flow direction, completion semantics, and acknowledgment rules. A test suite that only verifies request-response cannot prove an RSocket application behaves properly.

RSocket is also a bidirectional protocol: once a connection is established, the server can initiate requests toward the client as well. To test the reverse direction, the client must register a responder for the route invoked by the server. This article walks through testing all four client-to-server interactions plus a server-initiated reverse request to the client, using Spring RSocket, Reactor Test, and a real transport in tests.

## 1. Objectives of the Test Suite

A thorough test suite should verify:

- Request-response returns exactly one response and completes.
- Fire-and-forget delivers the payload and the server executes the side effect; send completion alone does not prove business processing finished.
- Request-stream emits multiple elements according to demand, completing or erroring properly.
- Request-channel consumes a request stream and emits a corresponding response stream while handling cancellation and backpressure.
- The server can initiate a reverse request over the same connection and receive a response from the client responder.
- Routing errors, handler errors, timeouts, and connection closes propagate properly to the caller.
- Subscriptions, streams, and connections are closed after tests to prevent resource leaks.

## 2. Diagram of Interactions to Test

~~~mermaid
flowchart TD
    C[Client requester] -->|REQUEST_RESPONSE| S[Server handler]
    S -->|One response| C
    C -->|REQUEST_FNF| S
    S -->|Executes side effect, no response| S
    C -->|REQUEST_STREAM| S
    S -->|Multiple PAYLOADs per demand| C
    C -->|REQUEST_CHANNEL: request stream| S
    S -->|Response stream| C
    S -->|Reverse request over same connection| C
    C -->|Client responder returns response| S
~~~

Tests should run over a real RSocket transport, such as TCP on loopback. Unit tests for services or handlers remain valuable, but cannot verify route registration, codecs, framing, interaction models, or bidirectional responders.

## 3. Preparing Test Dependencies

With Maven, a Spring Boot project usually already includes Reactor Test via managed dependencies. If missing, add:

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If using JUnit 5, include Spring Boot's matching test starter, typically `spring-boot-starter-test`. Do not pin a `reactor-test` version that differs from Spring Boot's Reactor BOM, as doing so can cause API mismatches.

## 4. Setting Up Server and Client Responders in Integration Tests

To test both directions, the test needs to start an RSocket server and connect a client that has its own responder. Spring provides `RSocketMessageHandler.responder` to turn objects with `@MessageMapping`-annotated methods into a `SocketAcceptor`.

A test fixture can be initialized as follows:

~~~java
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.CloseableChannel;
import io.rsocket.transport.netty.server.TcpServerTransport;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.messaging.rsocket.annotation.support.RSocketMessageHandler;
import io.rsocket.SocketAcceptor;

class RSocketIntegrationFixture {
    private final RSocketStrategies strategies = RSocketStrategies.create();
    private CloseableChannel server;
    private RSocketRequester requester;
    private ServerHandlers serverHandlers;

    void start(
            ServerHandlers serverHandlers,
            ReverseRequestServerHandler reverseHandler,
            ClientHandlers clientHandlers) {
        this.serverHandlers = serverHandlers;
        SocketAcceptor serverAcceptor =
            RSocketMessageHandler.responder(strategies, serverHandlers, reverseHandler);

        server = RSocketServer.create(serverAcceptor)
            .bind(TcpServerTransport.create("localhost", 7000))
            .block();

        SocketAcceptor clientAcceptor =
            RSocketMessageHandler.responder(strategies, clientHandlers);

        requester = RSocketRequester.builder()
            .rsocketConnector(connector -> connector.acceptor(clientAcceptor))
            .rsocketStrategies(strategies)
            .connectTcp("localhost", 7000)
            .block();
    }

    RSocketRequester requester() {
        return requester;
    }

    ServerHandlers serverHandlers() {
        return serverHandlers;
    }

    void stop() {
        if (requester != null && requester.rsocket() != null) {
            requester.rsocket().dispose();
        }
        if (server != null) {
            server.dispose();
        }
    }
}
~~~

This fixture illustrates the integration test structure with a dedicated test port. In parallel suites, do not share a single fixed port; assign a distinct port per fixture or let the test server allocate an ephemeral port and pass the actual port to the client. Always call `stop` in `finally` or `@AfterEach`, even if assertions fail.

JUnit lifecycle example for the fixture:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class RSocketInteractionTests {
    private final RSocketIntegrationFixture fixture =
        new RSocketIntegrationFixture();

    @BeforeEach
    void setUp() {
        fixture.start(
            new ServerHandlers(),
            new ReverseRequestServerHandler(),
            new ClientHandlers()
        );
    }

    @AfterEach
    void tearDown() {
        fixture.stop();
    }
}
~~~

`ServerHandlers` and `ClientHandlers` are test classes with `@MessageMapping` methods shown in the sections below. Both sides use compatible `RSocketStrategies` to encode and decode the same DTOs. If your application uses composite metadata, custom MIME types, or custom codecs, the fixture must use the production configuration.

## 5. Declaring the Server Handlers

The example below groups four routes into one class so each interaction's contract is easy to see:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;

@Controller
class ServerHandlers {
    final Sinks.One<AuditEvent> receivedEvent = Sinks.one();

    @MessageMapping("test.rr")
    Mono<Reply> requestResponse(Query query) {
        return Mono.just(new Reply("ok:" + query.value()));
    }

    @MessageMapping("test.fnf")
    Mono<Void> fireAndForget(AuditEvent event) {
        return Mono.fromRunnable(() -> receivedEvent.tryEmitValue(event));
    }

    @MessageMapping("test.stream")
    Flux<Integer> requestStream(StreamQuery query) {
        return Flux.range(query.start(), query.count());
    }

    @MessageMapping("test.channel")
    Flux<Reply> requestChannel(Flux<Command> commands) {
        return commands.map(command -> new Reply("done:" + command.id()));
    }
}
~~~

The DTOs `Query`, `Reply`, `AuditEvent`, `StreamQuery`, and `Command` are test Java records or classes. Handlers return publishers so Spring manages subscriptions. Never call `subscribe` or `block` inside a handler.

The example DTOs can be declared as records:

~~~java
record Query(String value) {}
record Reply(String value) {}
record AuditEvent(String id, String type) {}
record StreamQuery(int start, int count) {}
record Command(String id) {}
record DeviceCommand(String id) {}
record ClientAck(String commandId, boolean accepted) {}
~~~

## 6. Testing Request-Response

Request-response takes one request payload and emits at most one response payload. Once the response is emitted, the interaction completes. Tests should verify both the response contents and completion state:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void requestResponseReturnsOneReply() {
    Query query = new Query("order-17");

    StepVerifier.create(
            fixture.requester()
                .route("test.rr")
                .data(query)
                .retrieveMono(Reply.class)
        )
        .expectNext(new Reply("ok:order-17"))
        .verifyComplete();
}
~~~

Additional cases to cover:

- Handler returns `Mono.empty()`: requester completes with no response.
- Handler returns `Mono.error()`: requester receives the matching error.
- Route does not exist: requester receives a route/protocol error, not an empty response.
- Undecodable payload: test verifies serialization or metadata error propagates at the right layer.
- Request exceeds timeout: caller receives a timeout without holding an infinite subscription.

## 7. Testing Fire-and-Forget

Fire-and-forget sends only a request payload, with no response payload. With Spring, the client calls `send()` and receives a `Mono<Void>` for the send operation:

~~~java
import java.time.Duration;

@Test
void fireAndForgetDeliversEventToServerHandler() {
    AuditEvent event = new AuditEvent("evt-9", "order-created");

    StepVerifier.create(
            fixture.requester()
                .route("test.fnf")
                .data(event)
                .send()
        )
        .verifyComplete();

    StepVerifier.create(
            fixture.serverHandlers().receivedEvent.asMono()
                .timeout(Duration.ofSeconds(2))
        )
        .expectNext(event)
        .verifyComplete();
}
~~~

The two assertions mean different things:

- The `Mono` from `send()` completing indicates the requester-side send operation finished per the API.
- `Sinks.One` on the server verifies the handler observed and processed the event in the test.

Do not use `verifyComplete()` on `send()` alone to conclude a business side effect was committed. If business confirmation is needed, use request-response or a separate acknowledgment. In fire-and-forget tests, use a latch, sink, or probe with a timeout so the test does not hang if the handler never receives the event.

## 8. Testing Request-Stream and Demand

Request-stream returns multiple response payloads. The requester paces how many items it wants via demand. Start the test with one item and increase demand in small batches to verify the stream does not emit beyond requested demand:

~~~java
@Test
void requestStreamRespectsDemandAndCompletes() {
    Flux<Integer> response = fixture.requester()
        .route("test.stream")
        .data(new StreamQuery(10, 5))
        .retrieveFlux(Integer.class);

    StepVerifier.create(response, 1)
        .expectNext(10)
        .thenRequest(2)
        .expectNext(11, 12)
        .thenRequest(2)
        .expectNext(13, 14)
        .verifyComplete();
}
~~~

This test confirms the response stream emits all five elements across the requested batches and then completes. It checks not only the values, but also subscriber-controlled demand.

Another test should cancel the stream before the source completes:

~~~java
StepVerifier.create(response, 1)
    .expectNext(10)
    .thenCancel()
    .verify();
~~~

On cancel, the server receives cancellation for the stream, and the upstream publisher must stop or free resources. You can attach `doFinally` in the test handler to verify the `CANCEL` signal is observed. Do not require the server to keep sending payloads after the stream has been cancelled.

## 9. Testing Request-Channel

Request-channel takes a request publisher from the requester and returns a response publisher from the responder. Tests must verify both sending multiple requests and receiving multiple responses:

~~~java
@Test
void requestChannelMapsEachCommandToAReply() {
    Flux<Command> commands = Flux.just(
        new Command("c-1"),
        new Command("c-2"),
        new Command("c-3")
    );

    Flux<Reply> replies = fixture.requester()
        .route("test.channel")
        .data(commands)
        .retrieveFlux(Reply.class);

    StepVerifier.create(replies, 1)
        .expectNext(new Reply("done:c-1"))
        .thenRequest(2)
        .expectNext(
            new Reply("done:c-2"),
            new Reply("done:c-3")
        )
        .verifyComplete();
}
~~~

If the handler uses `flatMap` to process commands concurrently, response order may differ from request order. When ordering is part of the contract, use `concatMap` or `flatMapSequential` and write tests asserting order. If order is not guaranteed, assertions should compare result sets or match by command ID.

Other important scenarios:

- Request publisher errors mid-stream.
- Client cancels the channel while the response stream still has data.
- Server handler errors while processing a command.
- Downstream requests slowly to verify backpressure.
- Client sends an empty publisher and the server completes cleanly.

## 10. Testing Reverse Requests from Server to Client

This is the part most easily overlooked: the server acts as requester for a new interaction and the client acts as responder. The client must register the matching route in its `SocketAcceptor` when connecting:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import reactor.core.publisher.Mono;
import org.springframework.stereotype.Controller;

@Controller
class ClientHandlers {
    @MessageMapping("client.command")
    Mono<ClientAck> command(DeviceCommand command) {
        return Mono.just(new ClientAck(command.id(), true));
    }
}
~~~

The server handler receives the `RSocketRequester` bound to the current connection and calls a route on the client:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.messaging.handler.annotation.MessageMapping;
import reactor.core.publisher.Mono;
import org.springframework.stereotype.Controller;

@Controller
class ReverseRequestServerHandler {
    @MessageMapping("test.reverse")
    Mono<ClientAck> reverse(
            DeviceCommand command,
            RSocketRequester requester) {

        return requester.route("client.command")
            .data(command)
            .retrieveMono(ClientAck.class);
    }
}
~~~

The test sends a request to the server; while handling it, the server initiates a reverse request on the same connection and awaits the response from `ClientHandlers`:

~~~java
import java.time.Duration;

@Test
void serverCanRequestClientOnTheSameConnection() {
    DeviceCommand command = new DeviceCommand("cmd-12");

    StepVerifier.create(
            fixture.requester()
                .route("test.reverse")
                .data(command)
                .retrieveMono(ClientAck.class)
                .timeout(Duration.ofSeconds(2))
        )
        .expectNext(new ClientAck("cmd-12", true))
        .verifyComplete();
}
~~~

If the client has not registered the `client.command` route, the test should verify the server receives a routing or interaction error. If the client handler emits an error or does not reply, the test should verify the error propagates back or the timeout takes effect.

Here, the reverse request is composed inside a normal `@MessageMapping` handler. Inside a `@ConnectMapping` handling SETUP, do not block setup acceptance waiting on a reverse request to the client; finish setup first and launch any independent work according to the connection's lifecycle.

## 11. Testing Proactive Reverse Requests After SETUP

Another variation is when the server stores the requester per connection after setup completes and proactively sends requests when a business event occurs. The test should:

1. Connect a client that has a client responder.
2. Complete SETUP and confirm the server registered the session.
3. Trigger a server-side event, such as a refresh command.
4. Have the server look up the requester for that exact connection and invoke the client route.
5. Have the client return an acknowledgment; the test asserts the command ID and result.
6. Close the connection and verify the requester is removed from the registry.

Do not invoke a reverse request synchronously inside the pipeline accepting SETUP. Furthermore, the stored requester must be keyed by connection ID and authenticated principal; never share one global requester across multiple clients.

## 12. Testing Errors, Timeouts, and Cancellation

For each interaction, verify its termination paths:

| Scenario | What to Verify |
| --- | --- |
| Complete | Publisher completes and resources are released. |
| Application error | Requester receives the error or application error code per contract. |
| Cancel | Upstream publisher stops and cleanup runs. |
| Timeout | Caller terminates at deadline; no infinite subscription remains. |
| Connection loss | Active streams terminate with an appropriate error; client can reconnect/resume per policy. |
| Missing route | Requester receives a routing error, not mistaken for an empty response. |
| Serialization failure | Codec error is detected and reported to the test. |

Timeout example:

~~~java
import java.time.Duration;

StepVerifier.create(
        fixture.requester()
            .route("test.reverse")
            .data(command)
            .retrieveMono(ClientAck.class)
            .timeout(Duration.ofSeconds(2))
    )
    .expectNextMatches(ack -> ack.accepted())
    .verifyComplete();
~~~

A client-side timeout does not prove the server or client responder did not execute side effects. If a test retries a command, use a command ID and idempotency to avoid duplicate execution.

## 13. Testing WebSocket in Addition to TCP

Interaction tests do not depend on TCP when payload contracts and routes are identical. You can run the same tests over WebSocket by connecting the requester to the application's WebSocket endpoint URI:

~~~java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"))
    .block();
~~~

The server endpoint must be configured with the WebSocket transport and matching mapping path. Include at least a WebSocket smoke test to verify HTTP Upgrade, mapping path, codecs, and routing. You do not need to duplicate the entire test matrix over WebSocket if transport-specific behavior is unchanged; you can use parameterized tests to run the same contract suite over TCP and WebSocket.

## 14. Using StepVerifier Properly

StepVerifier inspects publishers signal by signal:

- `expectNext`/`expectNextMatches` checks values.
- `verifyComplete` verifies completion.
- `expectError`/`expectErrorMatches` checks errors.
- `thenRequest(n)` controls demand.
- `thenCancel` tests cancellation.
- `verify(Duration)` sets a time limit so tests do not hang indefinitely.

Avoid calling `block()` just to grab a value in reactive tests when `StepVerifier` can be used. In fixture setup/teardown, calling `block()` at test-lifecycle boundaries is acceptable because that is test scaffolding, not inside a handler or event loop.

For Fire-and-Forget, verify side effects separately with a timed sink or probe. For request-channel, test both the request publisher and the response publisher rather than only checking that a requester Mono/Flux was created.

## 15. Transport Testing and Cleanup

A reliable integration test manages server and requester cleanly:

- Start the server before the client connects.
- Use a dedicated or ephemeral port so tests can run in parallel.
- Create the client responder before connecting if the server will send reverse requests.
- Dispose the requester and server in `finally` or `@AfterEach`.
- Await `onClose` when you need to confirm the connection actually closed.
- Do not share a single requester across independent tests if tests mutate connection state.
- Set timeouts on any test that waits on network or handler work.

When using Spring Boot Test, you can start an ApplicationContext with a real RSocket server and inject a pre-configured requester builder. Tests should use the same `RSocketStrategies`, authentication, and route metadata as production to catch wiring defects.

## 16. Recommended Test Matrix

| Interaction | Happy Path | Demand/Cancel | Error/Timeout | Reverse Request |
| --- | --- | --- | --- | --- |
| Request-response | Single valid response | Multiple items N/A; cancel before response if needed | Handler error, missing route, timeout | Server calls client and receives one response |
| Fire-and-Forget | Handler receives event | No response demand | Connection loss or send error | Server sends FNF to client if client defines the route |
| Request-stream | Multiple responses in order | Incremental requests, cancel mid-stream | Publisher error, timeout | Server opens stream from client if route exists |
| Request-channel | Multiple requests and responses | Bidirectional backpressure, channel cancel | Request source or handler error | Server opens channel to client if responder exists |

Not every application needs the server to initiate all four interactions toward the client. However, if an application claims bidirectional support for a particular model, include tests proving the client registered a responder and the server can initiate that interaction.

## 17. Common Mistakes

**Testing only request-response.** The four interactions have distinct semantics and lifecycles; test each one individually.

**Using `send()` to assert Fire-and-Forget finished processing.** `send()` returns no business response; observe the handler or use an acknowledgment.

**Using initial demand 0 on request-stream without considering protocol rules.** Request-stream carries `initialRequestN` in the stream-opening frame; use positive initial demand (e.g., 1), then call `thenRequest` to test additional demand grants.

**Not testing cancellation.** Streams can retain database cursors, subscriptions, or other resources if cancel is not propagated and cleanup does not run.

**Forgetting the client responder.** The server calls a reverse route, yet the client did not register a `SocketAcceptor`, causing the interaction to fail.

**Issuing a reverse request inside setup and awaiting the response.** SETUP must finish before application requests begin; launch reverse work independently after the connection is ready.

**Sharing one requester across parallel tests.** State, streams, and connection lifecycle can interfere across tests; create isolated fixtures.

**Failing to dispose server/client.** Tests leave sockets or subscriptions open, causing flaky tests and preventing the JVM from exiting.

## 18. Key Takeaways

- RSocket testing must cover request-response, fire-and-forget, request-stream, and request-channel.
- Use `StepVerifier` to verify values, completion, errors, demand, and cancellation.
- Fire-and-Forget has no response payload; `send()` completing does not mean side effects committed.
- Request-stream must test incremental demand and cancellation when the subscriber no longer needs data.
- Request-channel requires testing both the request publisher and response publisher along with bidirectional backpressure.
- To test reverse requests, the client must register a responder in its `SocketAcceptor` when connecting.
- The server can accept an `RSocketRequester` parameter in a handler to invoke routes on that exact connection.
- Do not await reverse requests inside the SETUP acceptance pipeline; trigger them after the connection is ready.
- Test routing errors, application errors, timeouts, connection loss, and serialization failures.
- Run integration tests over TCP and include at least a WebSocket smoke test if the application supports both.
- Dispose requesters/servers and clean up streams on every test exit path.
