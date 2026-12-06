# Testing Pyramid: Handler Methods, Protocol, Integration, and End-to-End

An RSocket application has multiple layers participating in handling a single request: business logic, reactive pipelines, protocol frames, TCP/WebSocket transport, codecs, metadata, security, and deployment infrastructure. A test that only calls a service directly cannot detect a wrong route or an incompatible MIME type; conversely, running only end-to-end tests makes small bugs hard to pinpoint and slows down the feedback loop.

An effective strategy is a testing pyramid. Each layer has its own scope, tools, and classes of defects to catch:

| Layer | Subject Under Test | Required Infrastructure | Goal |
| --- | --- | --- | --- |
| Unit / handler methods | Service, handler method, mapper, validator, reactive operator | JUnit, Mockito, Reactor Test | Test logic quickly, isolate dependencies |
| Protocol | RSocket interaction, frame semantics, demand, cancel, error, setup | RSocket Java client/server, test transport | Verify both peers conform to the protocol contract |
| Integration | Spring `@MessageMapping`, codec, metadata, security, real transport and service | Spring Boot test, RSocketRequester | Verify application components wire together properly |
| End-to-end | Browser/mobile/gateway, service, discovery, proxy, TLS, and dependent systems | Production-like deployment environment | Verify actual behavior end to end |

You do not need to run every scenario at every layer. Place each test at the lowest layer capable of verifying that behavior, then add targeted tests at higher layers for critical boundaries.

## 1. Overall Picture of the Test Pyramid

```text
                 /\
                /  \       End-to-end
               /    \      Few tests, high cost
              /------\
             /        \    Integration
            /----------\   Verify wired components
           /            \
          /--------------\ Protocol
         /                \ Verify interactions and transport
        /------------------\
       /                    \ Unit
      /______________________\ Many tests, fast execution
```

Unit tests should make up the majority because they are fast and easy to diagnose. Protocol tests focus on RSocket characteristics that mocks cannot verify. Integration tests verify Spring configuration, encoders/decoders, metadata, and security. End-to-end tests are fewer in number but must represent critical user and operational paths.

For example, with the `orders.create` route:

1. Unit tests verify `OrderService` checks inventory, saves the order, and emits the right event.
2. Protocol tests verify request-response sends one payload and receives at most one response payload; streams honor demand and cancel.
3. Integration tests send a request through `RSocketRequester`, verifying the route, JSON decoder, Bean Validation, security, and Spring handler.
4. End-to-end tests sign in from the web app, open WSS through the proxy, create an order, and verify the state appears in downstream systems.

## 2. Preparing Testing Dependencies

With Spring Boot, the base test starter typically already includes JUnit Jupiter, AssertJ, Mockito, and Spring Test. Add `reactor-test` to test `Mono`/`Flux`.

Gradle example:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

If you are not using a Spring Boot starter, declare the corresponding test dependencies:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter")
    testImplementation("org.assertj:assertj-core")
    testImplementation("io.projectreactor:reactor-test")
}
```

Keep the Reactor Test version compatible with Reactor Core in the application's dependency management. Do not upgrade `reactor-test` independently to a different version line than Reactor Core just to get a new API.

When testing a real transport, you need the transport dependency the application uses, usually `rsocket-transport-netty`. If you want to use local transport for pure protocol tests, add `rsocket-transport-local` at the same version as `rsocket-core`. You do not need to add a test transport if all integration tests already run over real TCP/WebSocket.

## 3. Unit Testing Services and Handlers

Unit tests focus on business decisions. They do not open sockets, create a Spring ApplicationContext, or serialize payloads over the network.

Example of a service that receives a reading, checks bounds, and saves to a repository:

```java
public record SensorReading(
        String deviceId,
        BigDecimal temperatureC,
        Instant measuredAt
) {}

public record StoredReading(String id, SensorReading reading) {}

public interface SensorRepository {
    Mono<StoredReading> save(SensorReading reading);
    Mono<SensorReading> findById(String id);
}

@Service
public class SensorService {

    private final SensorRepository repository;

    public SensorService(SensorRepository repository) {
        this.repository = repository;
    }

    public Mono<ReadingAccepted> store(SensorReading reading) {
        if (reading.temperatureC().compareTo(new BigDecimal("-40")) < 0
                || reading.temperatureC().compareTo(new BigDecimal("125")) > 0) {
            return Mono.error(new InvalidTemperatureException());
        }

        return repository.save(reading)
                .map(saved -> new ReadingAccepted(saved.id(), "ACCEPTED"));
    }
}
```

Testing the service with a mock repository:

```java
@ExtendWith(MockitoExtension.class)
class SensorServiceTest {

    @Mock
    SensorRepository repository;

    @InjectMocks
    SensorService service;

    @Test
    void storesValidReading() {
        SensorReading reading = new SensorReading(
                "sensor-17", new BigDecimal("28.5"), Instant.parse("2026-11-22T10:00:00Z"));
        StoredReading saved = new StoredReading("reading-91", reading);

        when(repository.save(reading)).thenReturn(Mono.just(saved));

        StepVerifier.create(service.store(reading))
                .expectNext(new ReadingAccepted("reading-91", "ACCEPTED"))
                .expectComplete()
                .verify(Duration.ofSeconds(5));

        verify(repository).save(reading);
    }

    @Test
    void rejectsTemperatureOutsideDomainRange() {
        SensorReading reading = new SensorReading(
                "sensor-17", new BigDecimal("160"), Instant.now());

        StepVerifier.create(service.store(reading))
                .expectError(InvalidTemperatureException.class)
                .verify(Duration.ofSeconds(5));

        verifyNoInteractions(repository);
    }
}
```

`StepVerifier` subscribes to the publisher and verifies signals in order. The test does not call `block()` on production pipelines and does not need to sleep while waiting for results.

A handler can be tested directly if the goal is only to verify how it delegates to the service:

```java
@Controller
public class SensorMessageHandler {

    private final SensorService service;

    public SensorMessageHandler(SensorService service) {
        this.service = service;
    }

    @MessageMapping("sensors.reading")
    public Mono<ReadingAccepted> receive(@Valid @Payload SensorReading reading) {
        return service.store(reading);
    }
}
```

```java
@ExtendWith(MockitoExtension.class)
class SensorMessageHandlerTest {

    @Mock
    SensorService service;

    @InjectMocks
    SensorMessageHandler handler;

    @Test
    void delegatesReadingToService() {
        SensorReading reading = new SensorReading(
                "sensor-17", new BigDecimal("28.5"), Instant.now());
        ReadingAccepted accepted = new ReadingAccepted("reading-91", "ACCEPTED");
        when(service.store(reading)).thenReturn(Mono.just(accepted));

        StepVerifier.create(handler.receive(reading))
                .expectNext(accepted)
                .expectComplete()
                .verify(Duration.ofSeconds(5));

        verify(service).store(reading);
    }
}
```

Calling `handler.receive(...)` directly does not test the Spring route, argument resolvers, `@Valid`, codecs, or security interceptors. Those behaviors belong in integration tests.

## 4. Testing Reactive Pipelines with Reactor Test

Reactor Test provides three key tools:

- `StepVerifier`: describes a script of signals, demand, errors, completion, and cancellation.
- `TestPublisher`: programmatically emits `onNext`, `onError`, and `onComplete` to test consumers or operators.
- `PublisherProbe`: verifies whether a publisher branch was subscribed to, requested, or cancelled.

### 4.1. Testing Demand and Cancellation

Example of a service transforming a stream of readings. The test starts with zero demand, then explicitly requests elements:

```java
@Test
void respectsDemandAndCancelsUpstream() {
    TestPublisher<SensorReading> source = TestPublisher.create();

    Flux<String> result = source.flux()
            .map(reading -> reading.deviceId() + ":" + reading.temperatureC());

    StepVerifier.create(result, 0)
            .expectSubscription()
            .then(() -> source.assertSubscribers())
            .thenRequest(1)
            .then(() -> source.next(new SensorReading(
                    "sensor-17", new BigDecimal("28.5"), Instant.now())))
            .expectNext("sensor-17:28.5")
            .thenCancel()
            .verify(Duration.ofSeconds(5));

    source.assertCancelled();
    source.assertMaxRequested(1);
}
```

This test verifies the subscriber receives no data before requesting it. After `thenCancel()`, cancellation propagates upstream to the source. Use `TestPublisher` to test backpressure at the reactive layer; add protocol tests to verify that demand is transmitted over RSocket as `REQUEST_N`.

### 4.2. Testing Fallback Branches

`PublisherProbe` is useful when a service has fallback or conditional branches:

```java
@Test
void usesFallbackWhenReadingIsMissing() {
    SensorRepository repository = Mockito.mock(SensorRepository.class);
    when(repository.findById("missing")).thenReturn(Mono.empty());

    PublisherProbe<SensorReading> fallback = PublisherProbe.of(
            Mono.just(new SensorReading(
                    "sensor-fallback", new BigDecimal("20.0"), Instant.now())));

    Mono<SensorReading> result = repository.findById("missing")
            .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
            .expectNextMatches(value -> value.deviceId().equals("sensor-fallback"))
            .expectComplete()
            .verify(Duration.ofSeconds(5));

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
}
```

Do not assert only the final value; verify that the fallback branch was actually used if that is a guarantee you need.

### 4.3. Testing Timeout and Retry with Virtual Time

You do not need to wait seconds or minutes to test timeouts or retries. `StepVerifier.withVirtualTime` lets you control Reactor's time:

```java
@Test
void timesOutWithoutWaitingInRealTime() {
    StepVerifier.withVirtualTime(() -> Mono.<String>never()
                    .timeout(Duration.ofMinutes(2)))
            .expectSubscription()
            .thenAwait(Duration.ofMinutes(2))
            .expectError(TimeoutException.class)
            .verify();
}
```

The publisher must be created inside the `withVirtualTime` supplier; if created beforehand, an operator may already have captured a real scheduler and will not react to the virtual clock. Virtual time only controls operators that use schedulers replaced by Reactor. It does not fast-forward TCP sockets, WebSocket handshakes, the Netty event loop, or external servers.

### 4.4. Always Set Timeouts on Asynchronous Tests

`verify()` can wait indefinitely if the publisher never emits a terminal signal. In tests that could hang, use `verify(Duration.ofSeconds(...))` or configure a default timeout at the test-suite level. Do not use overly short timeouts that cause false negatives on slow CI runners or heavily loaded machines.

## 5. Protocol Tests: Testing RSocket Behavior Directly

Protocol tests verify two RSocket peers communicating over a transport without Spring `@MessageMapping`. This is the right layer to verify interaction models, metadata, demand, cancellation, protocol errors, and extensions.

You can use `RSocketServer`, `SocketAcceptor`, `RSocketConnector`, and the Netty transport. The example below uses TCP on a test port allocated per test case:

```java
class RSocketProtocolTest {

    private Disposable server;
    private RSocket client;
    private int port;

    private void startServerAndClient(SocketAcceptor acceptor) throws IOException {
        try (ServerSocket reservation = new ServerSocket(0)) {
            port = reservation.getLocalPort();
        }

        server = RSocketServer.create(acceptor)
                .bind(TcpServerTransport.create("localhost", port))
                .block(Duration.ofSeconds(5));

        client = RSocketConnector.create()
                .connect(TcpClientTransport.create("localhost", port))
                .block(Duration.ofSeconds(5));
    }

    @AfterEach
    void closeResources() {
        if (client != null) {
            client.dispose();
        }
        if (server != null) {
            server.dispose();
        }
    }

    @Test
    void requestResponseCrossesTheProtocol() throws IOException {
        startServerAndClient(SocketAcceptor.forRequestResponse(request ->
                Mono.just(DefaultPayload.create("reply:" + request.getDataUtf8()))));

        Mono<String> response = client
                .requestResponse(DefaultPayload.create("ping"))
                .map(Payload::getDataUtf8);

        StepVerifier.create(response)
                .expectNext("reply:ping")
                .expectComplete()
                .verify(Duration.ofSeconds(5));
    }
}
```

The example uses `ServerSocket(0)` to find a free port and then closes the reservation socket before binding RSocket. In parallel test suites or multi-process environments, there is still a small race window between releasing the port and RSocket binding; prefer the local test transport or a managed test port allocator if the project provides one. Do not share a single fixed port across all tests.

This test verifies RSocket `SETUP`, TCP transport, `REQUEST_RESPONSE`, and the `PAYLOAD` response. It does not test Spring codecs, routes, or authorization because the server uses only a low-level `SocketAcceptor`.

The following Request-Stream, Fire-and-Forget, and Request-Channel examples are bodies of other test methods in the same `RSocketProtocolTest`; each method calls `startServerAndClient(acceptor)` with the corresponding handler before using `client`. Because the helper binds a dynamic port, those methods declare `throws IOException`.

### 5.1. Testing Request-Stream and Demand

The server can return a stream of multiple payloads:

```java
SocketAcceptor acceptor = SocketAcceptor.forRequestStream(request ->
        Flux.range(1, 5)
                .map(index -> DefaultPayload.create("item-" + index)));

startServerAndClient(acceptor);
```

The client requests elements in batches:

```java
Flux<String> stream = client
        .requestStream(DefaultPayload.create("start"))
        .map(Payload::getDataUtf8);

StepVerifier.create(stream, 0)
        .expectSubscription()
        .thenRequest(2)
        .expectNext("item-1", "item-2")
        .thenRequest(3)
        .expectNext("item-3", "item-4", "item-5")
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

The test verifies the client receives no more than the requested demand and the stream completes in order. If you need to verify the server does not generate data beyond demand, attach `doOnRequest`/`doOnNext` to the server publisher and observe the emitted counts; do not check only the final item count on the client.

### 5.2. Testing Fire-and-Forget Semantics Properly

Fire-and-Forget has no response payload. The requester-side `Mono<Void>` completes when the send operation is confirmed on the client/transport side; that does not prove the server has finished processing the message.

```java
CountDownLatch handled = new CountDownLatch(1);
AtomicReference<String> received = new AtomicReference<>();

SocketAcceptor acceptor = SocketAcceptor.forFireAndForget(payload ->
        Mono.fromRunnable(() -> {
            received.set(payload.getDataUtf8());
            handled.countDown();
        }));

// Start the server with the acceptor on the test transport before creating the client.
startServerAndClient(acceptor);
client.fireAndForget(DefaultPayload.create("sensor-online"))
        .block(Duration.ofSeconds(5));

assertThat(handled.await(2, TimeUnit.SECONDS)).isTrue();
assertThat(received).hasValue("sensor-online");
```

The handler snippet demonstrates how to confirm the server actually processed the request. In a complete test, start the server with this `acceptor` and close both client and server after the assertions. Do not assert only that `fireAndForget(...).block()` completes and conclude the business handler ran; if you need business acknowledgment, use Request-Response or a dedicated status lookup route.

### 5.3. Testing Request-Channel

Request-Channel allows the requester to send a stream of payloads and the responder to return a stream of payloads as well. Tests need to verify both directions:

```java
SocketAcceptor acceptor = SocketAcceptor.forRequestChannel(requests ->
        Flux.from(requests)
                .map(payload -> DefaultPayload.create(
                        "ack:" + payload.getDataUtf8())));

startServerAndClient(acceptor);

Flux<Payload> outbound = Flux.just(
        DefaultPayload.create("one"),
        DefaultPayload.create("two"),
        DefaultPayload.create("three"));

Flux<String> responses = client.requestChannel(outbound)
        .map(Payload::getDataUtf8);

StepVerifier.create(responses)
        .expectNext("ack:one", "ack:two", "ack:three")
        .expectComplete()
                .verify(Duration.ofSeconds(5));
```

Real-world tests should also cover a slow requester, a slow responder, one side cancelling, and one side emitting an error. A channel is not three independent request-responses; it is a single interaction with two payload streams bound to the same stream ID.

## 6. Integration Testing with Spring Boot and RSocketRequester

Integration tests start a real Spring ApplicationContext alongside a real RSocket server, then invoke endpoints through `RSocketRequester`. This is the place to test routing, argument resolvers, encoders/decoders, metadata extraction, validation, exception handlers, security, and service wiring.

Spring Boot can bind the server to a random port using `spring.rsocket.server.port=0`. `@LocalRSocketServerPort` injects the port assigned at test runtime.

Request-Response test example:

```java
@SpringBootTest(properties = {
        "spring.rsocket.server.transport=tcp",
        "spring.rsocket.server.port=0"
})
class SensorRSocketIntegrationTest {

    @LocalRSocketServerPort
    int port;

    @Autowired
    RSocketRequester.Builder requesterBuilder;

    @MockBean
    SensorService sensorService;

    @Test
    void sendsReadingThroughSpringMapping() {
        RSocketRequester requester = requesterBuilder.tcp("localhost", port);
        SensorReading reading = new SensorReading(
                "sensor-17", new BigDecimal("28.5"), Instant.now());
        when(sensorService.store(reading))
                .thenReturn(Mono.just(new ReadingAccepted("reading-91", "ACCEPTED")));

        Mono<ReadingAccepted> response = requester
                .route("sensors.reading")
                .data(reading)
                .retrieveMono(ReadingAccepted.class);

        StepVerifier.create(response)
                .assertNext(result -> {
                    assertThat(result.status()).isEqualTo("ACCEPTED");
                    assertThat(result.id()).isEqualTo("reading-91");
                })
                .verify(Duration.ofSeconds(5));

        verify(sensorService).store(reading);
    }
}
```

The example assumes the application defines `@MessageMapping("sensors.reading")` and a JSON codec compatible with the DTOs. Test dependencies need Spring Boot Test and the appropriate RSocket/WebFlux starters. `@LocalRSocketServerPort` is available from Spring Boot 2.7 onward; on older versions, use the `local.rsocket.server.port` property if supported by that version's test utilities.

`RSocketRequester.Builder` is a stateful prototype bean. Create a dedicated requester per test or per specific connection configuration; do not mutate the same shared builder across concurrent tests.

If production uses WebSocket, add an integration test that starts the WebFlux server on a random HTTP port and opens the matching mapping path:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "spring.rsocket.server.transport=websocket",
                "spring.rsocket.server.mapping-path=/rsocket"
        })
class SensorWebSocketIntegrationTest {

    @LocalServerPort
    int httpPort;

    @Autowired
    RSocketRequester.Builder requesterBuilder;

    @Test
    void connectsThroughWebSocketUpgrade() {
        URI endpoint = URI.create("ws://localhost:" + httpPort + "/rsocket");
        RSocketRequester requester = requesterBuilder.websocket(endpoint);

        StepVerifier.create(requester.route("health.ping")
                        .retrieveMono(String.class))
                .expectNext("pong")
                .expectComplete()
                .verify(Duration.ofSeconds(5));
    }
}
```

The example assumes the application has a `health.ping` route returning `pong`. This test checks HTTP Upgrade, WebSocket transport, RSocket SETUP, and routing through the mapping path. When production uses TLS, add an E2E test over `wss://` and the reverse proxy; local `ws://` tests do not verify certificates, TLS termination, or CSP.

### 6.1. Testing Routes and Codecs

Send a DTO via `.data(dto)` and receive it with `.retrieveMono(Response.class)` to verify both sides' encoders and decoders. Add tests for:

- Valid and invalid data MIME types.
- Payloads missing fields or having wrong types.
- Non-existent route metadata.
- Custom metadata lacking a decoder.
- Payloads exceeding configured limits.
- Nested DTOs with validation constraints.

When testing a wrong route, verify the client receives an appropriate routing error and the service is not invoked. When testing decode errors, send raw bytes or a payload encoded with a different MIME type; `.data(dto)` through the normal encoder will not produce malformed JSON.

### 6.2. Testing Bean Validation and Error Mapping

Send a structurally decodable payload that violates constraints to verify `@Valid` runs before entering the business handler:

```java
@Test
void rejectsInvalidPayloadBeforeCallingService() {
    RSocketRequester requester = requesterBuilder.tcp("localhost", port);
    SensorReading invalid = new SensorReading(
            "", new BigDecimal("300"), Instant.now());

    StepVerifier.create(requester.route("sensors.reading")
                    .data(invalid)
                    .retrieveMono(ApiError.class))
            .assertNext(error -> assertThat(error.code()).isEqualTo("INVALID_PAYLOAD"))
            .expectComplete()
            .verify(Duration.ofSeconds(5));

    verifyNoInteractions(sensorService);
}
```

The test assumes the application maps validation errors into an `ApiError` response payload via `@MessageExceptionHandler`. If your application's contract uses a terminal RSocket error, replace the assertion with `expectError...`. Do not mix both error representations in the same contract without clear rules.

### 6.3. Testing Authentication and Authorization

Write dedicated tests for:

- Missing credentials in `SETUP` when policy requires connection authentication.
- JWTs with an invalid signature, wrong issuer, expired timestamp, or invalid audience.
- Valid tokens lacking the required route authority.
- User A sending a request for a resource owned by User B.
- Shared connections with per-request tokens.
- Logout, token refresh, and privilege revocation according to policy.

For security tests, use mock/test credentials in a test profile. Never commit production tokens or real secrets into source or test reports.

## 7. Testing Interaction Models and Semantics

Each interaction has a different contract. Tests must reflect the exact contract rather than merely checking that no exception was thrown.

| Interaction | Minimum Test | Misconception to Avoid |
| --- | --- | --- |
| Request-Response | One request receives one response or error | Does not receive multiple responses |
| Fire-and-Forget | Server receives and processes message; verify via server-side signal/state | Client send completion does not mean the handler has finished |
| Request-Stream | Verify order, demand, completion, error, and cancel | Do not request unbounded demand in backpressure tests |
| Request-Channel | Verify both the request stream and the response stream | Do not treat each channel payload as a new interaction |
| Metadata-Push | Verify metadata is connection-scoped and received by responder | Do not confuse metadata-push with per-request metadata |

For streams and channels, test terminal errors and cancellation on both sides. A cancelled subscriber should not leave producers or background tasks running indefinitely when the application expects cancellation propagation.

## 8. Testing Protocol Setup, Metadata, and Errors

An RSocket connection starts with `SETUP`. Integration tests should verify:

- Both sides agree on data MIME type and metadata MIME type.
- Setup metadata is decoded properly.
- The server rejects SETUP when credentials or protocol settings are invalid.
- Route metadata is extracted under the right key.
- Custom metadata has a matching decoder.
- Oversized or malformed metadata is rejected in a controlled way.
- `METADATA_PUSH` is handled at the connection level rather than attached to an active request.

When testing errors, distinguish errors across layers:

| Error | Typically Observed At | What the Test Should Verify |
| --- | --- | --- |
| Rejected SETUP | `connect` / connection close | No requests are processed |
| Non-existent route | Request error | Handler/service does not run |
| Decode error | Message conversion/decode error | Business service is not called |
| Validation error | Handler argument resolution | Error returned per contract, no data persisted |
| Business error | Service/handler | Stable business error code |
| Transport reset | `onClose`, request/stream error | Cleanup and reconnect policy |
| Protocol violation | Protocol error/connection close | Faulted connection is not reused |

Do not assert solely on exception message text because messages can change across versions. Prefer checking the exception type, protocol error code, error DTO code, or connection state.

## 9. Testing Backpressure, Cancellation, and LEASE

RSocket propagates Reactive Streams demand across the network boundary. Protocol tests should verify:

1. The client sends an initial request-N when opening a Request-Stream/Channel.
2. The server does not emit more items than the granted demand.
3. When the client requests more, the server resumes emitting.
4. When the client cancels, the server receives cancellation and stops cancellable work.
5. When one side emits an error, the other receives the terminal signal and resources are released.
6. If LEASE is enabled, requests without a valid lease are rejected and are permitted once a new lease arrives.

`StepVerifier.create(stream, 0).thenRequest(n)` is useful for controlling client-side demand. To verify wire-level impact, use a server publisher with `doOnRequest` and `doOnCancel`, or a test interceptor recording requests/cancellations. Do not rely solely on the client receiving the expected count; intermediate queues can hide eager upstream emission.

Do not use virtual time to simulate real networking or keepalives. Virtual time is suited for timeout/retry operators within a pipeline; keepalives, idle timeouts, and TCP disconnects require transport tests or integration environments with bounded real time.

## 10. Testing Fragmentation and Large Payloads

If the application sends large payloads, test both sides with fragmentation enabled and appropriate inbound limits:

```java
RSocketServer server = RSocketServer.create(acceptor)
        .fragment(1024)
        .maxInboundPayloadSize(16 * 1024 * 1024);

RSocketConnector connector = RSocketConnector.create()
        .fragment(1024)
        .maxInboundPayloadSize(16 * 1024 * 1024);
```

The example uses a 16 MiB limit so it is large enough to exceed RSocket Java 1.1.5's default maximum frame size of roughly 16 MiB. In real configurations, `maxInboundPayloadSize` must always be greater than or equal to `Transport.maxFrameLength()`; if the transport configures a higher frame limit, increase the inbound limit accordingly. Test sending payloads smaller than, equal to, and larger than the MTU; verify the peer receives the exact data and metadata after reassembly. Add a case exceeding `maxInboundPayloadSize` to verify errors are bounded before excessive memory allocation.

When using `PayloadDecoder.ZERO_COPY`, tests must verify payload ownership and cleanup along success, error, cancel, and discard paths. With the default decoder, RSocket Java copies data/metadata and does not require the application to track reference counts of received payloads in the same way zero-copy does.

## 11. End-to-End Tests in a Production-Like Environment

End-to-end tests verify the system works across the entire real path. A scenario might include:

```text
Browser / Mobile
       |
       | WSS + authentication
       v
Ingress / Reverse Proxy
       |
       v
API Gateway / RSocket Edge
       |
       | service discovery + load balancing
       v
RSocket Service Cluster
       |
       +------> Database
       |
       +------> Event Broker
       |
       +------> Downstream Service
```

End-to-end tests should cover representative scenarios:

- User signs in, opens a WSS connection, and calls Request-Response.
- User subscribes to Request-Stream, receives events, and cancels upon leaving the screen.
- Two users share a gateway connection while authorization remains isolated.
- Token expires while the connection is still open.
- Proxy idle timeout or network drop occurs; client reconnects with backoff.
- One server instance is stopped; new requests route to healthy instances.
- Server restarts and re-registers with discovery.
- Large payloads traverse TLS/proxy without truncation or hitting size limits.
- Slow client causes the queue to hit its limit, and the system enforces its drop/disconnect/backpressure policy.
- Metrics, tracing, and logs carry correlation IDs across the request.

Do not run every failure combination on every commit if the cost is too high. Pick a small E2E smoke suite for pull requests and run resilience/full E2E suites on a schedule or before release.

## 12. Contract Testing Between Client and Server

Clients and servers may be released independently. Contract tests help detect breaking changes before deployment:

- Route names and route variables.
- Data MIME type and metadata MIME type.
- Request/response DTO schemas.
- Required/optional fields and default values.
- Interaction model for each route.
- Error codes and terminal error representations.
- Authentication metadata and required authorities.
- Payload limits, fragmentation, and flow control.

You can store sample JSON/CBOR payloads and sample metadata as contract fixtures. Both client and server builds run the same contract test suite. When schemas change, test old consumers against the new server and new clients against the old server according to your supported version matrix.

Do not compare Java classes alone, because two services may use different languages or serializers. The contract is the wire byte format, MIME types, metadata, and observable protocol semantics.

## 13. Infrastructure, Transport, and Fault Injection Testing

Some failures only surface with real networking or infrastructure:

| Scenario | Tool / Fault Injection Method | What to Verify |
| --- | --- | --- |
| TCP reset | Stop server or have proxy drop socket | Client receives error and releases streams |
| Latency/jitter | Toxiproxy or network emulator | Timeouts, queues, and backpressure stay within bounds |
| Packet loss | Network emulator | Keepalive/reconnect and retries are bounded |
| Proxy idle timeout | Configure ingress/test proxy | Keepalive is compatible with timeout |
| Bad TLS certificate | Expired test certificate / wrong hostname | Handshake is rejected securely |
| DNS endpoint change | Discovery/DNS test fixture | Client reconnects to the new endpoint |
| Dead instance | Container stop/kill | Discovery evicts target and new requests fail over |
| Temporary registry outage | Stop stub or registry container | Stale snapshots are handled per policy |
| Slow database | Testcontainer or database proxy | Deadline/cancel propagates down to persistence |

Toxiproxy or similar tools belong in integration/resilience suites. Do not add random delays or packet loss to unit tests, as that makes tests slow and hard to reproduce.

## 14. Load Testing and Capacity Testing

Load tests answer how many requests/streams the system handles at what latency and error rate. Stress tests push the system to saturation. Soak tests sustain load over time to expose leaks, growing queues, and connection churn.

Metrics to collect:

- Throughput by interaction model: request-response, FNF, stream, and channel.
- p50, p95, p99 latency and timeout rate.
- Concurrent connections and concurrent streams.
- Pending requests and queue depth.
- Cancel, disconnect, reconnect, and protocol error rates.
- Heap/direct memory, GC pauses, and CPU.
- Payloads dropped or rejected due to overflow/lease.
- Database and downstream service load.

Load profiles must mirror real behavior. One million tiny Request-Response calls do not represent one thousand long-lived streams. For streams, measure lifetime, emission rate, demand, and slow subscribers. For FNF, provide a way to verify the server actually processed messages rather than measuring only the client's frame-sending rate.

Never rely on a single benchmark run to size pools or keepalives. Run multiple iterations with consistent data, warm-up, concurrency, and environment; record client/server versions and transport settings.

## 15. Organizing the Test Suite in a Project

A maintainable structure:

```text
src/test/java/
  .../service/
    SensorServiceTest.java
  .../handler/
    SensorMessageHandlerTest.java
  .../protocol/
    RSocketProtocolTest.java
  .../integration/
    SensorRSocketIntegrationTest.java
    RSocketSecurityIntegrationTest.java
  .../e2e/
    SensorFlowE2ETest.java
```

Suffixes can categorize suites:

- `*Test`: fast unit tests run on every build.
- `*ProtocolTest`: RSocket client/server and interaction semantics tests.
- `*IT`: integration tests requiring a Spring context, database, or real transport.
- `*E2E`: tests requiring a deployed environment or multiple services.

Naming suffixes alone do not make Maven/Gradle run the right suites. Configure tasks or plugins to specify which patterns execute in `test`, `integrationTest`, or the release pipeline.

Example pipeline split:

| CI Stage | Tests Executed | Goal |
| --- | --- | --- |
| Every commit/PR | Unit + selected fast protocol tests | Fast feedback |
| Merge to main | Unit + protocol + Spring integration | Verify wiring and contracts |
| Nightly | Full integration + fault injection + short soak | Detect timing and resource bugs |
| Pre-release | E2E, TLS/security, compatibility, and load tests | Assess release readiness |

## 16. Avoiding Flaky Tests and Misleading Results

Practical guidelines:

- Do not use `Thread.sleep` to wait for messages; use `StepVerifier`, a `CountDownLatch` with timeout, or Awaitility.
- Do not share fixed ports across tests; prefer random ports or local transport.
- Always close or dispose RSocket client/server connections, schedulers, and containers after tests; let requester-managed connections terminate with the test context lifecycle.
- Do not share a mutable `RSocketRequester.Builder` across parallel tests.
- Do not depend on test execution order or leftover data from previous runs.
- Use a controllable clock for expiry/token logic; do not fake transport clocks with Reactor virtual time.
- Use reasonable timeouts for connect, requests, and `StepVerifier.verify`.
- Use retries in tests only when testing retry behavior; never retry failing assertions to mask flakiness.
- Log correlation ID, route, and test case ID when investigating protocol failures.
- Clean up or isolate test data in databases/brokers so tests remain repeatable.

A green test does not prove the entire system is correct. Evaluate coverage across behaviors, failure paths, and system boundaries; high line coverage without tests for cancellation, timeouts, malformed metadata, or unauthorized routes can still miss critical bugs.

## 17. Minimum Testing Matrix for a Route

For each RSocket route, you can use the following checklist:

| Category | Test Cases |
| --- | --- |
| Input | Valid, missing field, wrong type, out-of-range value, oversized payload |
| Routing | Correct route, non-existent route, invalid route variable |
| Metadata | Required metadata present/missing, optional metadata, wrong MIME type |
| Security | Anonymous, invalid token, expired token, missing authority, wrong-tenant access |
| Interaction | Correct model, response cardinality, stream order, bidirectional channel |
| Reactive | Demand, cancel, timeout, retry, fallback, error propagation |
| Protocol | SETUP, REQUEST_N, CANCEL, ERROR, fragmentation if used |
| Resource | Payload release, connection close, scheduler/queue cleanup |
| Operations | Reconnect, discovery change, server restart, proxy timeout |
| Compatibility | Old-new client/server versions, codecs, and schemas |

Not every route needs every item. Mark applicable cases and reasons for omissions in the test plan or contract so reviewers understand the scope.

## 18. Pre-Merge and Release Checklist

- [ ] Unit tests cover happy paths, business errors, and fallback branches.
- [ ] Reactive tests verify demand, cancel, timeout, and error signals.
- [ ] Protocol tests cover the interaction model used by the route.
- [ ] FNF tests verify server-side processing, not just send completion.
- [ ] Stream/channel tests exercise bounded demand and cancellation.
- [ ] Integration tests run through Spring `RSocketRequester` or a raw RSocket client.
- [ ] Codec, route metadata, Bean Validation, and error mapping are tested.
- [ ] Authentication, authorization, and tenant isolation are tested.
- [ ] Large payloads, fragmentation, and inbound size limits are tested if applicable.
- [ ] TCP/WebSocket transport actually used in deployment is tested.
- [ ] Server down/recovery, reconnect, and discovery are tested if applicable.
- [ ] Tests do not leak payloads, sockets, schedulers, or queues.
- [ ] E2E smoke tests run through proxy/TLS in a production-like environment.
- [ ] Client/server contract and version compatibility tests are present.
- [ ] Load tests define throughput, latency, memory, and error-rate thresholds.
- [ ] CI tiers tests appropriately by duration and cost.

The testing pyramid puts checks at the right boundary. Unit tests verify logic quickly; protocol tests verify RSocket semantics; integration tests verify Spring, codecs, metadata, and security; end-to-end tests verify the system across real networks and infrastructure. By combining these layers with targeted load tests and fault injection, teams catch contract violations, reactive lifecycle bugs, and operational issues early while maintaining fast feedback.

## References

- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot 3.3 — `@LocalRSocketServerPort`](https://docs.spring.io/spring-boot/3.3/api/java/org/springframework/boot/test/rsocket/server/LocalRSocketServerPort.html)
- [RSocket Java 1.1.5 — `RSocketServer`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — `RSocketConnector`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 — `SocketAcceptor`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/SocketAcceptor.html)
- [RSocket Java 1.1.5 — `Payload`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/Payload.html)
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor Test — `StepVerifier`](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
- [Project Reactor Test — `TestPublisher`](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/TestPublisher.html)
- [Project Reactor Test — `PublisherProbe`](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html)
- [Spring — Getting Started with RSocket: Testing Spring Boot Responders](https://spring.io/blog/2020/05/25/getting-started-with-rsocket-testing-spring-boot-responders/)
