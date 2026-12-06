# Spring Boot Integration Testing with Dynamic Ports and RSocketRequester

## Context: Tests Must Traverse a Real RSocket Connection

A unit test can verify a service or handler in isolation, but it cannot prove that a client and server actually communicate over RSocket. Bugs such as incorrect route metadata, incompatible codecs, misconfigured transports, an unstarted responder, or mismatched interaction models surface only when both sides exchange payloads.

Spring Boot integration tests can boot a real ApplicationContext, start an RSocket server, and use `RSocketRequester` as the test client. Instead of hardcoding a port like 7000 or 9898, ask the operating system for an unused port by configuring:

~~~properties
spring.rsocket.server.port=0
~~~

Once the RSocket server binds successfully, Spring Boot publishes the actual port via the `local.rsocket.server.port` property. Tests retrieve that value with `@LocalRSocketServerPort` and create an `RSocketRequester` connected to `localhost`.

This approach lets tests run in parallel on CI without fixed-port contention. This lesson covers starting the server, retrieving the dynamic port, creating and closing the requester, testing request-response and request-stream, asserting errors, managing lifecycle, and distinguishing standalone TCP ports from RSocket over WebSocket.

## 1. Distinguishing Unit Tests, Slice Tests, and Integration Tests

Each test category verifies a different scope:

| Test Type | Components Run | What Is Verified |
|---|---|---|
| Unit test | Service, mapper, or handler with fake dependencies | Business logic and processing branches |
| Spring context/slice test | Partial ApplicationContext | Wiring, beans, and limited configuration |
| RSocket integration test | Spring Boot context, RSocket server, requester, and real transport | Routing, codecs, metadata, interactions, and lifecycle |
| End-to-end test | Multiple services and real dependencies | System-wide behavior in a production-like environment |

When testing Spring Boot and `RSocketRequester`, tests should traverse a real transport. Do not call controller methods or service beans directly and assume RSocket routing works.

A basic integration test should verify:

1. Spring Boot creates the RSocket server.
2. The server binds to a dynamic port.
3. The test obtains the actual assigned port once the server is ready.
4. `RSocketRequester` connects to the server.
5. Routes dispatch to the right `@MessageMapping` handler.
6. Payloads encode and decode properly.
7. Responses or errors follow the right semantics.
8. The requester and test resources are closed after the test ends.

### Required Dependencies

With Gradle and Spring Boot dependency management, common dependencies are:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rsocket")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
~~~

If testing RSocket mapped over HTTP WebSocket with WebFlux, the application also needs `spring-boot-starter-webflux`. Let Spring Boot dependency management choose compatible versions; do not pin Reactor to a version different from the BOM without a specific reason.

## 2. Starting an RSocket TCP Server on a Dynamic Port

When the application exposes a standalone RSocket TCP server, set the port to 0:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 0
~~~

Setting `0` asks the operating system to select an available port at bind time. You do not need to probe for a free port manually by opening and closing a `ServerSocket` in tests.

Manual port probing introduces a race condition:

1. The test finds a free port.
2. The test closes the probing socket.
3. Another process claims that port.
4. The RSocket server attempts to bind and fails with `Address already in use`.

Letting the server bind directly to port 0 lets the OS assign a port atomically during bind, eliminating that race window.

You can set these properties directly on the test:

~~~java
@SpringBootTest(properties = {
    "spring.rsocket.server.transport=tcp",
    "spring.rsocket.server.port=0"
})
class DeviceRSocketIntegrationTest {
    // Test body
}
~~~

Or place them in a test-profile configuration file if multiple test classes share the setup. In this example, declaring properties on the annotation makes it clear that the test starts a standalone RSocket TCP server.

### Do Not Confuse the RSocket Port with the HTTP Port

`@SpringBootTest(webEnvironment = RANDOM_PORT)` controls the embedded HTTP server's port. It does not automatically turn the HTTP port into a standalone RSocket TCP port.

When the application runs a separate RSocket TCP server, set `spring.rsocket.server.port=0` and read `local.rsocket.server.port`.

Do not inject `spring.rsocket.server.port` and connect to `0`. That property still holds `0`; the client must use the actual assigned port after the server binds.

## 3. Retrieving the Actual RSocket Port with @LocalRSocketServerPort

Spring Boot provides `@LocalRSocketServerPort` to inject the port bound by the RSocket server.

Example:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.rsocket.server.LocalRSocketServerPort;

@SpringBootTest(properties = "spring.rsocket.server.port=0")
class DeviceRSocketIntegrationTest {

    @LocalRSocketServerPort
    private int rsocketPort;
}
~~~

This annotation reads the `local.rsocket.server.port` property. Spring Boot can supply the actual value only after the RSocket server starts and publishes `RSocketServerInitializedEvent`.

To read it directly from `Environment`, query `local.rsocket.server.port` after the ApplicationContext finishes starting:

~~~java
int port = environment.getRequiredProperty(
    "local.rsocket.server.port",
    Integer.class
);
~~~

Do not read this value too early inside an application bean constructor. The port is known only after the server binds. In tests, injecting it into a field or test method once the context is ready is much simpler.

### Package Differences Across Spring Boot Versions

The annotation's package changed across versions:

| Spring Boot Version | Annotation |
|---|---|
| 2.2 to 2.6 | `org.springframework.boot.rsocket.context.LocalRSocketServerPort` |
| 2.7 and newer | `org.springframework.boot.test.rsocket.server.LocalRSocketServerPort` |

In Spring Boot 2.7, the older package was replaced by the annotation under the test package. Use the package matching the Boot version managed by your project.

If your project version lacks this convenience annotation, you can inject `local.rsocket.server.port` via `@Value` or read it from `Environment`, provided `RSocketPortInfoApplicationContextInitializer` is registered as appropriate for that version.

## 4. Creating RSocketRequester from Spring Boot's Builder

Spring Boot auto-configures `RSocketRequester.Builder` with the application's codecs and `RSocketStrategies`. Using this builder ensures tests exercise the same encode/decode configuration as the application.

Creating a requester:

~~~java
RSocketRequester requester = requesterBuilder.tcp(
    "localhost",
    rsocketPort
);
~~~

Calling `tcp(...)` creates a requester for the TCP endpoint. The actual connection is typically established when the first interaction is subscribed to, since the requester uses a shared connection that can be initialized lazily.

### Builder Is a Prototype Bean

`RSocketRequester.Builder` holds mutable configuration state. Spring Boot registers the builder with prototype scope so each injection or lookup can receive a separate instance.

If you need a fresh builder per test, inject `ObjectProvider`:

~~~java
@Autowired
private ObjectProvider<RSocketRequester.Builder> requesterBuilders;

private RSocketRequester newRequester(int port) {
    return requesterBuilders.getObject()
        .tcp("localhost", port);
}
~~~

`ObjectProvider.getObject()` asks Spring for a fresh builder instance. This is useful when each test uses different setup data, metadata, MIME types, or responders.

Do not reuse a configured builder across multiple requesters with different setups unless you understand its internal state. Creating a fresh builder keeps tests independent and readable.

## 5. Writing a Spring Responder for Testing

An integration test needs real routes registered in the Spring context. Example controller:

~~~java
package com.example.device;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Controller
class DeviceRSocketController {

    @MessageMapping("device.greeting")
    Mono<String> greeting(@Payload String name) {
        return Mono.just("Hello, " + name);
    }

    @MessageMapping("device.samples")
    Flux<Integer> samples(@Payload Integer count) {
        return Flux.range(1, count);
    }
}
~~~

The `device.greeting` route takes one payload and returns one response. The `device.samples` route takes an item count and returns a `Flux`.

Spring Messaging uses `@MessageMapping` to map route metadata to handler methods. A `Mono` return type represents a single response; `Flux` represents multiple responses.

In tests, invoke the actual routes and payloads just like a real client. Do not call `greeting(...)` or `samples(...)` directly, as that bypasses route matching, transport, and codecs.

## 6. Complete Integration Test for TCP and Dynamic Ports

A test class can use `RSocketRequester.Builder` and the dynamically assigned port:

~~~java
package com.example.device;

import java.time.Duration;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.rsocket.server.LocalRSocketServerPort;
import org.springframework.messaging.rsocket.RSocketRequester;

import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
    "spring.rsocket.server.transport=tcp",
    "spring.rsocket.server.port=0"
})
class DeviceRSocketIntegrationTest {

    @LocalRSocketServerPort
    private int rsocketPort;

    @Autowired
    private ObjectProvider<RSocketRequester.Builder> requesterBuilders;

    private RSocketRequester requester;

    @BeforeEach
    void setUp() {
        requester = requesterBuilders.getObject()
            .tcp("localhost", rsocketPort);
    }

    @AfterEach
    void tearDown() {
        if (requester != null) {
            requester.rsocket().dispose();
        }
    }

    @Test
    void startsServerOnDynamicPort() {
        assertThat(rsocketPort).isPositive();
    }

    @Test
    void handlesRequestResponse() {
        StepVerifier.create(
            requester.route("device.greeting")
                .data("RSocket")
                .retrieveMono(String.class)
        )
        .expectNext("Hello, RSocket")
        .verify(Duration.ofSeconds(5));
    }

    @Test
    void handlesRequestStream() {
        StepVerifier.create(
            requester.route("device.samples")
                .data(3)
                .retrieveFlux(Integer.class)
        )
        .expectNext(1, 2, 3)
        .verify(Duration.ofSeconds(5));
    }
}
~~~

Key points:

- `@SpringBootTest` loads the application configuration and starts the RSocket server.
- `spring.rsocket.server.port=0` requests a dynamic port.
- `@LocalRSocketServerPort` receives the actual RSocket port.
- `ObjectProvider` supplies a fresh builder for each test.
- `requesterBuilder.tcp(...)` creates a requester connecting to `localhost` and the bound port.
- `StepVerifier` subscribes to the publisher and verifies responses.
- `verify(Duration)` bounds wait time so tests do not hang forever.
- `requester.rsocket().dispose()` closes the connection after each test.

This example assumes Spring Boot 2.7 or newer with the current annotation package. On older Boot versions, change the `@LocalRSocketServerPort` import to the matching package noted earlier.

## 7. Why Use StepVerifier?

`RSocketRequester` returns a `Mono` or `Flux`. Because these are reactive publishers, tests must subscribe for the interaction to execute.

`StepVerifier` lets you verify signals sequentially:

- `onNext`: response payload.
- `onComplete`: normal interaction completion.
- `onError`: interaction terminated with error.
- Cancellation: test actively cancels the stream.

Request-response example:

~~~java
Mono<String> result = requester.route("device.greeting")
    .data("Spring")
    .retrieveMono(String.class);

StepVerifier.create(result)
    .expectNext("Hello, Spring")
    .verify(Duration.ofSeconds(5));
~~~

Request-stream example:

~~~java
Flux<Integer> result = requester.route("device.samples")
    .data(4)
    .retrieveFlux(Integer.class);

StepVerifier.create(result)
    .expectNext(1, 2, 3, 4)
.verify(Duration.ofSeconds(5));
~~~

If a route can take longer or depends on external services, always set a timeout:

~~~java
StepVerifier.create(result)
    .expectNextCount(4)
    .verify(Duration.ofSeconds(10));
~~~

Avoid calling `block()` in every test merely for brevity. `StepVerifier` explicitly expresses response counts, ordering, completion, errors, and cancellation. `block()` can still be used in very simple tests, but requires a timeout and blocks the test thread.

## 8. Testing Request-Stream with Cancellation

A stream can emit continuously. Tests must verify that when the client cancels its subscription, the server receives cancellation and cleans up associated resources.

Example responder:

~~~java
@MessageMapping("device.live")
Flux<Long> liveSamples() {
    return Flux.interval(Duration.ofMillis(100))
        .doOnCancel(() -> metrics.streamCancelled());
}
~~~

Test consuming a few items and then cancelling:

~~~java
StepVerifier.create(
    requester.route("device.live")
        .retrieveFlux(Long.class)
)
.expectNext(0L, 1L, 2L)
.thenCancel()
.verify(Duration.ofSeconds(5));
~~~

When you need to confirm server-side cleanup, use a latch, counter, or test probe to wait for the cancellation signal within a bounded time. Do not use long `Thread.sleep` calls, which make tests slow and flaky.

When the server opens a database cursor, listener, or broker subscription per request-stream, cancellation must propagate to the source and close the resource. Integration tests can catch leaked listeners or publishers that keep running after the client stops.

## 9. Testing Errors and Non-Existent Routes

Happy-path tests verify only one execution path. You must also test wrong routes, invalid payloads, and service errors.

Calling a non-existent route:

~~~java
@Test
void unknownRouteReturnsError() {
    StepVerifier.create(
        requester.route("device.unknown")
            .data("test")
            .retrieveMono(String.class)
    )
    .expectError()
    .verify(Duration.ofSeconds(5));
}
~~~

Avoid coupling tests to internal error message strings if those messages can change across Spring versions. Assert on error types or stable application-defined error details.

If a service throws a domain error, test the error mapping:

~~~java
@Test
void invalidDeviceReturnsDomainError() {
    StepVerifier.create(
        requester.route("device.lookup")
            .data("missing-device")
            .retrieveMono(DeviceStatus.class)
    )
    .expectErrorSatisfies(error ->
        assertThat(error)
            .hasMessageContaining("Device not found")
    )
    .verify(Duration.ofSeconds(5));
}
~~~

In real systems, also test authentication, authorization, codec, and dependency failures. Do not assert merely that the client received a generic error; verify the handler executes no side effects when a request is rejected at the security layer.

## 10. Testing DTOs and Codecs

When sending DTOs instead of `String` or `Integer`, tests need to verify that encoders and decoders are configured properly.

Example DTOs:

~~~java
public record DeviceQuery(String deviceId) {}

public record DeviceStatus(
    String deviceId,
    String state
) {}
~~~

Handler:

~~~java
@MessageMapping("device.status")
Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    return Mono.just(
        new DeviceStatus(query.deviceId(), "ONLINE")
    );
}
~~~

Test:

~~~java
@Test
void encodesAndDecodesDtoPayload() {
    StepVerifier.create(
        requester.route("device.status")
            .data(new DeviceQuery("device-01"))
            .retrieveMono(DeviceStatus.class)
    )
    .assertNext(status -> {
        assertThat(status.deviceId()).isEqualTo("device-01");
        assertThat(status.state()).isEqualTo("ONLINE");
    })
    .verify(Duration.ofSeconds(5));
}
~~~

Spring Boot auto-configures `RSocketStrategies` and codecs based on dependencies on the classpath. If the application uses JSON, CBOR, or custom codecs, tests should use the `RSocketRequester.Builder` provided by Boot so the exact same configuration is tested.

If client and server use mismatched codec configurations, errors can appear during decoding even when the route is invoked. Verify data MIME types, metadata MIME types, and encoders/decoders on both sides.

## 11. Testing Metadata and SETUP

RSocket carries connection-level metadata and per-request metadata. When the application authenticates during SETUP, tests can build a requester with setup metadata:

~~~java
RSocketRequester requester = requesterBuilders.getObject()
    .setupMetadata(
        credentials,
        authenticationMimeType
    )
    .tcp("localhost", rsocketPort);
~~~

When metadata is sent per request:

~~~java
Mono<DeviceStatus> result = requester
    .route("device.status")
    .metadata(tenantContext, tenantMimeType)
    .data(new DeviceQuery("device-01"))
    .retrieveMono(DeviceStatus.class);
~~~

Tests should verify:

- The server receives metadata with the expected MIME type.
- The principal or tenant context is resolved properly.
- Requests missing required metadata are rejected when routes require authentication.
- Malformed metadata yields an observable error.
- Authorized requests can access only their permitted data scope.

Never include real production tokens or credentials in tests. Use test keys, test identities, or a mock identity provider dedicated to the test environment.

## 12. Testing RSocket Over WebSocket with a Dynamic HTTP Port

A WebFlux application can expose RSocket on an HTTP server over WebSocket. This setup differs from a standalone RSocket TCP server.

Example:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket

server:
  port: 0
~~~

Test using a random HTTP port:

~~~java
import java.net.URI;
import java.time.Duration;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.messaging.rsocket.RSocketRequester;

import org.junit.jupiter.api.Test;

import reactor.test.StepVerifier;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.rsocket.server.transport=websocket",
        "spring.rsocket.server.mapping-path=/rsocket",
        "server.port=0"
    }
)
class DeviceRSocketWebSocketIntegrationTest {

    @LocalServerPort
    private int httpPort;

    @Autowired
    private ObjectProvider<RSocketRequester.Builder> requesterBuilders;

    @Test
    void communicatesOverWebSocket() {
        RSocketRequester requester = requesterBuilders.getObject()
            .websocket(URI.create(
                "ws://localhost:" + httpPort + "/rsocket"
            ));

        try {
            StepVerifier.create(
                requester.route("device.greeting")
                    .data("WebSocket")
                    .retrieveMono(String.class)
            )
            .expectNext("Hello, WebSocket")
            .verify(Duration.ofSeconds(5));
        }
        finally {
            requester.rsocket().dispose();
        }
    }
}
~~~

In this setup:

- RSocket is mounted on the WebFlux HTTP server.
- `server.port=0` asks the HTTP server to pick a dynamic port.
- `@LocalServerPort` receives the actual HTTP port.
- `RSocketRequester.Builder.websocket(...)` connects to the RSocket mapping path.
- The URL uses `ws://` for non-TLS connections or `wss://` when TLS is enabled.

WebSocket mapping requires a WebFlux environment with Reactor Netty as supported by Spring Boot. If both Spring MVC and WebFlux are on the classpath, Spring Boot may choose MVC; when you need to run as a reactive web application, configure `spring.main.web-application-type=reactive` in the test or appropriate application configuration.

Do not use `@LocalRSocketServerPort` when RSocket is mounted on an HTTP WebSocket endpoint. In that case, the port to inject is the HTTP port via `@LocalServerPort`.

## 13. Distinguishing the Two Dynamic Port Configurations

These two setups are frequently confused:

| Model | Dynamic Port Property | Port Annotation | How to Connect |
|---|---|---|---|
| Standalone RSocket TCP server | `spring.rsocket.server.port=0` | `@LocalRSocketServerPort` | `builder.tcp("localhost", port)` |
| RSocket WebSocket mounted on WebFlux HTTP server | `server.port=0` | `@LocalServerPort` | `builder.websocket(uri)` |

Standalone RSocket TCP does not require an HTTP server. Consequently, default `@SpringBootTest` with `webEnvironment = MOCK` can still start a standalone RSocket server when `spring.rsocket.server.port` is configured.

Conversely, WebSocket mapping uses the HTTP server. The test must start an embedded web server with `RANDOM_PORT` and connect to the WebSocket URL.

Choose the right model before writing the test. Using the wrong port annotation can make the test connect to the wrong endpoint or read an unset value.

## 14. Managing Requester and Test Context Lifecycle

Spring Test can cache `ApplicationContext` instances across test classes with identical configurations, reducing server startup time. Even so, each requester and connection must be managed explicitly.

Guidelines to follow:

- Create a requester in `@BeforeEach` when each test needs an isolated connection.
- Or share one requester across the class if tests do not alter SETUP and have no mutually interfering interaction state.
- Call `requester.rsocket().dispose()` after tests finish.
- Never keep a requester pointing to a server whose context has already closed.
- Never leave infinite streams running across tests.
- Close subscriptions and resources in `finally` or lifecycle callbacks.
- Set timeouts on `StepVerifier` to catch hanging tests.

If creating a requester once in `@BeforeAll`, verify that the requester stays valid throughout the class lifecycle and is closed in `@AfterAll`. If tests run in parallel, do not let multiple tests mutate shared responder state or share unisolated test data.

### Prototype Builder vs. Requester Lifecycle Are Separate

The builder is a factory for creating requesters. A requester represents an RSocket connection and interactions over it. Obtaining a fresh builder does not close earlier requesters; tests must still dispose requesters when done.

Do not create a new requester for every payload in the same stream. Reusing a connection across multiple interactions is part of RSocket's multiplexing model and makes tests reflect real application behavior.

### API Differences Between Spring Framework 5.2 and 5.3+

The main examples in this article use the builder API from Spring Framework 5.3 onward: `tcp(...)` returns an `RSocketRequester` and establishes the connection when the first interaction is subscribed to. In Spring Framework 5.2, the API is `connectTcp(...)`, which returns `Mono<RSocketRequester>`; tests must wait for the connection before using the requester:

~~~java
RSocketRequester requester = requesterBuilders.getObject()
    .connectTcp("localhost", rsocketPort)
    .block(Duration.ofSeconds(5));
~~~

Similarly, the WebSocket builder in Spring Framework 5.2 uses `connectWebSocket(URI)` returning `Mono<RSocketRequester>`, whereas 5.3+ uses `websocket(URI)` returning `RSocketRequester`. `connectTcp` and `connectWebSocket` still exist but have been deprecated since 5.3. Check the Javadoc of the Spring Framework version managed by your Spring Boot BOM before choosing a method.

## 15. Parallel Tests and Avoiding Port Contention

Dynamic ports let multiple test contexts start servers simultaneously without static port assignments.

Important precautions:

- Have every server bind directly to port `0`.
- Do not probe for a free port first and bind afterward.
- Read the port from the local property only after the server is ready.
- Never hardcode `localhost` ports in tests.
- Do not depend on test execution order.
- Reset shared data or give every test distinct identifiers.
- When context caching is shared, never close a server context from one test while another test still uses it.

Parallel tests can still collide on databases, message brokers, or fixture data. Dynamic ports solve socket contention; they do not automatically isolate external dependencies or business data.

## 16. Transactions and Test Data

Tests are often annotated with `@Transactional` to roll back database writes after completion. With RSocket integration tests, however, the test client and server process requests on separate threads and transactions.

A transaction opened on the test thread does not wrap transactions inside server handlers. Consequently, data written to the database by an RSocket handler will likely not be rolled back by the test method's transaction.

Appropriate data management approaches:

- Create fixture data with unique IDs per test.
- Clean up data in `@AfterEach` via repositories or a test cleanup service.
- Use a dedicated schema or database for the test suite.
- Use Testcontainers when a real database is needed in integration tests.
- Avoid relying on test order or leftover data from previous tests.

When verifying business transactions, query the committed result independently after the interaction completes.

## 17. Testing Timeouts, Reconnects, and Multiple Interactions

Beyond basic request-response and request-stream, add tests for realistic edge cases:

| Scenario | What to Verify |
|---|---|
| Slow server response | Client times out per policy |
| Handler emits error | Client receives error and resources close |
| Client cancels stream | Server stops the data source |
| Multiple requests on one requester | Interactions multiplex independently |
| Requester reconnects | New connection can invoke routes |
| Missing or invalid metadata | Security policy rejects request |
| Malformed payload schema | Codec returns an observable error |
| Server context closes | In-flight requests terminate as expected |
| Long-lived streams | Keepalive and cancellation are verified |

Avoid cramming every scenario into one giant test. Splitting tests by purpose makes it fast to pinpoint the failing layer: server config, routing, codecs, security, or lifecycle.

For reconnect and Resume, write dedicated tests because that behavior depends on Resume configuration, session state, and transport. A test that merely disposes a requester and creates a new one tests a fresh connection, not Resume of an old session.

## 18. Recommended Test Suite Structure

A well-proportioned test suite can be organized as follows:

| Test Class | Focus | Examples |
|---|---|---|
| `DeviceServiceTest` | Business logic | Status lookup, validation |
| `DeviceRSocketIntegrationTest` | TCP and routing | Request-response, request-stream |
| `DeviceRSocketCodecTest` | Serialization | DTOs, nested types, MIME types |
| `DeviceRSocketSecurityTest` | Authentication/authorization | SETUP metadata, request metadata |
| `DeviceRSocketLifecycleTest` | Resource lifecycle | Cancel, dispose, timeout |
| `DeviceRSocketWebSocketTest` | WebSocket transport | Mapping path and dynamic HTTP port |

This structure avoids running a huge end-to-end suite for every change while retaining an integration test layer over a real transport.

## 19. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Using fixed TCP ports | Parallel tests collide binding ports | Use `spring.rsocket.server.port=0` |
| Using `@LocalServerPort` for standalone RSocket TCP | Reads wrong HTTP port or no HTTP server exists | Use `@LocalRSocketServerPort` |
| Using `@LocalRSocketServerPort` for WebSocket mapping | Connects to wrong port | Use `@LocalServerPort` of the HTTP server |
| Injecting `spring.rsocket.server.port` after setting 0 | Client tries connecting to port 0 | Read `local.rsocket.server.port` |
| Probing for a free port before server bind | Creates a race condition | Let the server bind port 0 directly |
| Calling controller methods directly | Bypasses transport, routing, and codecs | Send requests via `RSocketRequester` |
| Not subscribing to `Mono`/`Flux` in tests | Interaction never executes | Use `StepVerifier` or `block` with timeout |
| Omitting timeouts | Tests can hang for a long time | Use `verify(Duration)` |
| Sharing one mutable builder across setups | Test configurations bleed into each other | Obtain a fresh prototype builder |
| Not disposing the requester | Connections and resources stay open | Dispose in `@AfterEach`/`@AfterAll` |
| Assuming `@Transactional` rolls back server requests | Server-committed data remains | Clean up data explicitly |
| Using HTTP `WebTestClient` to test RSocket routes | Does not test RSocket interactions | Use `RSocketRequester` |
| Not testing codecs | Route might work while DTO decoding fails | Test DTO payloads through the requester |
| Testing only happy paths | Misses route, timeout, and security bugs | Add error and lifecycle tests |

## Conclusion

RSocket integration testing with Spring Boot requires a real server, a dynamically assigned port, and a requester sending requests over the transport. For standalone RSocket TCP, set `spring.rsocket.server.port=0` and inject the actual port with `@LocalRSocketServerPort`. Build `RSocketRequester` from Spring Boot's provided builder and use `StepVerifier` to verify responses, streams, errors, and cancellation.

When RSocket is mounted on a WebFlux HTTP server via WebSocket, use `server.port=0`, `@SpringBootTest` with `RANDOM_PORT`, and `@LocalServerPort` to build the WebSocket URL. The two port styles have distinct lifecycles, so pick the right annotation and transport.

Obtain a fresh builder for independent setups, dispose requesters after tests, set timeouts, isolate database data, and test both codecs and lifecycle. These practices keep integration tests reliable locally and in CI while catching defects that unit tests cannot see.

## References

- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot — RSocket Messaging](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot — LocalRSocketServerPort API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/rsocket/server/LocalRSocketServerPort.html)
- [Spring Boot — RSocketServerInitializedEvent API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/rsocket/context/RSocketServerInitializedEvent.html)
- [Spring Framework — RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring — Getting Started with RSocket: Testing Spring Boot Responders](https://spring.io/blog/2020/05/25/getting-started-with-rsocket-testing-spring-boot-responders/)
