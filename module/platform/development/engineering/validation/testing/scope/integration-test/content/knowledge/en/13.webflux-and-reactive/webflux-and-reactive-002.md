# WebTestClient: Bound to Application vs. Live Server

## 1. Same WebTestClient, Two Different Kinds of Evidence

In Spring WebFlux, `WebTestClient` is an HTTP testing tool with a fluent API for building requests, receiving responses, and making assertions. A common point of confusion is that **the exact same statement `webTestClient.get().uri(...).exchange()` can run under two different models**:

- **Bound directly to a controller, router function, or Spring application context** (*mock-server binding*): `WebTestClient` dispatches the request into the WebFlux processing chain **inside the same JVM**, without opening a TCP port or sending HTTP over the network.
- **Bound to a listening server address** (*live-server binding*): `WebTestClient` acts as a real HTTP client, sending requests over an actual socket to the application's embedded Netty/server or an external server.

Both modes are valuable, but their evidence is not equivalent. A test checking that a controller returns HTTP 400 for an invalid body **does not need** to start a real server. Conversely, a test proving port configuration, HTTP codecs over transport, and communication with a network-listening application **must use a live server**.

In the **WebFlux and Reactive** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the learning goal is to design integration tests that verify real interactions across **API, service, database, messaging, and external dependencies**. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation are the supporting tools for building suites with reliable signals in CI.

**Principle for choosing a binding:** base the decision on **the boundary that needs verification**, not merely because both modes share the same `WebTestClient` API.

### Learning Outcomes

After this lesson, you will be able to:

1. Describe how `WebTestClient.bindToController`, `bindToRouterFunction`, `bindToApplicationContext`, and `bindToServer` work.
2. Explain the differences among `@WebFluxTest`, `@SpringBootTest(MOCK)`, and `@SpringBootTest(RANDOM_PORT)`.
3. Identify which components run for real and which are mocked in each binding mode.
4. Write reactive request/response tests using status, header, JSONPath, and body assertions.
5. Write integration tests with a real HTTP server, WebFlux application, and PostgreSQL R2DBC Testcontainers.
6. Test streaming (SSE/`Flux`), timeouts, cancellation, and asynchronous business outcomes using appropriate tools.
7. Avoid defects involving transactions, uncommitted data, event-loop blocking, context caching, and container lifecycles.
8. Report evidence boundaries accurately so CI does not turn "false green" when a test never crossed the intended boundary.

## 2. Layer Map of a WebFlux Integration Test

Suppose an order-management application exposes `POST /api/orders`. The controller calls `OrderService`, the service writes to PostgreSQL via R2DBC, and it may emit `OrderCreated` to Kafka. The client sends JSON and the server returns `201 Created` with `requestId`.

```mermaid
flowchart LR
    A["WebTestClient"] --> B{"Bind mode?"}
    B -->|"Mock-server binding"| C["WebFlux HTTP handler\ninside JVM"]
    B -->|"Live-server binding"| D["HTTP TCP socket\nlocalhost:randomPort"]
    D --> E["Embedded reactive server"]
    E --> C
    C --> F["Controller / RouterFunction"]
    F --> G["OrderService"]
    G --> H[("PostgreSQL / R2DBC")]
    G --> I[("Kafka / Messaging")]
```

**The execution path is determined by how the client is bound:**

- `bindToController` provides a controller and the WebFlux test-framework components set up around it; services are not provided unless you declare or mock them.
- `bindToApplicationContext` uses the WebFlux handler infrastructure from the Spring context built by the test. It **does not open a socket by itself**.
- `bindToServer` sends requests to a **real server** at `baseUrl`. How that server is built, which database it uses, and whether Kafka is enabled are matters of **test environment configuration**, not something the client itself decides.

### Quick Selection Matrix

| Test objective | Appropriate setup | Real TCP? | Primary evidence |
|---|---|---:|---|
| Controller reads JSON, validates, and returns status | `bindToController` or `@WebFluxTest` | No | Handler/controller/codec/validation per test config. |
| Functional endpoint via `RouterFunction` | `bindToRouterFunction` | No | Declared routes/functions and handler logic. |
| Filters/codecs/security + controllers in selected context | `bindToApplicationContext` | No | Beans and processing chain present in context. |
| Full application wiring without HTTP socket | `@SpringBootTest(MOCK)` + `@AutoConfigureWebTestClient` | No | Multiple layers in full context, excluding socket transport. |
| WebFlux HTTP server receiving real requests | `@SpringBootTest(RANDOM_PORT)` + `bindToServer` | Yes | Embedded server and full HTTP request/response path exercised. |
| Separate running service or external container | `bindToServer` + provided URL | Yes | HTTP contract of server at that address; other dependencies verified separately. |

A **mock-bound** test can still be a genuine integration test if multiple real beans collaborate in the context or it exercises part of the WebFlux HTTP pipeline. Conversely, a **live-bound** test can still lack real database verification if the app points to a mock repository. Annotation names or API calls do not replace declaring the **actual boundary**.

## 3. What Are the Parts of `WebTestClient`?

`WebTestClient` provides a fluent API typically structured in three phases:

1. **Arrange:** build the client, base URL, default headers, and fixture state.
2. **Act:** construct the request via `get()`/`post()`/`put()`, set URI/body/headers, then `exchange()`.
3. **Assert:** verify `expectStatus()`, `expectHeader()`, `expectBody()`, `jsonPath(...)`, or return `FluxExchangeResult` to inspect streaming bodies.

General skeleton example:

```java
webTestClient.post()
    .uri("/api/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("""
        {"requestId":"it-01","sku":"SKU-42","quantity":2}
        """)
    .exchange()
    .expectStatus().isCreated()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.requestId").isEqualTo("it-01");
```

This statement **does not reveal the transport mode**. You must inspect where `webTestClient` was built or how Spring Boot configured the bean:

```java
// Requests are handled through a mock WebFlux server (no TCP opened).
WebTestClient mockClient =
    WebTestClient.bindToController(controller).build();

// Requests go to a server genuinely listening on the network.
WebTestClient liveClient =
    WebTestClient.bindToServer()
        .baseUrl("http://localhost:8080")
        .build();
```

Both support the same assertions, yet the defects they can detect differ. An SSL/TLS handshake failure, connection-pool issue, or server port failing to bind will **not be detected** in mock-bound mode.

## 4. `bindToController`: Focusing on Controllers and WebFlux Infrastructure

`WebTestClient.bindToController(...)` lets you supply one or more controllers directly, using the appropriate WebFlux test-framework components to handle requests. This is useful for verifying request mapping, JSON decoding, bean validation, response status, and exception handlers within a narrow scope.

Suppose the controller has this contract:

- `POST /api/orders` accepts `CreateOrderRequest(requestId, sku, quantity)`.
- `quantity` must be at least 1.
- The controller calls `ReactiveOrderService` and returns a response with `id` and `requestId`.
- The service returns `Mono<OrderReceipt>`.

Example binding a controller independently of an HTTP socket:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

class OrderControllerBindingTest {

    private final ReactiveOrderService service =
        request -> Mono.just(new OrderReceipt("ord-31", request.requestId()));

    private final WebTestClient client = WebTestClient
        .bindToController(new OrderController(service))
        .build();

    @Test
    void validRequest_returnsCreatedResponse() {
        String requestId = UUID.randomUUID().toString();

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(
                requestId, "SKU-42", 2
            ))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31")
            .jsonPath("$.requestId").isEqualTo(requestId);
    }
}
```

`OrderController`, `ReactiveOrderService`, `CreateOrderRequest`, and `OrderReceipt` are **hypothetical application classes/contracts**; the snippet illustrates test binding only. If the real controller has different constructor parameters or relies on extra validation/exception-mapping configuration, declare those accordingly.

### When to Choose This Mode

- A controller has self-contained behavior that is easy to isolate.
- The goal is HTTP mapping/codec/validation rather than persistence logic.
- You want fast startup and clear controller-level failure diagnostics.
- You need control over a service test double without loading the full Spring application context.

### Evidence Boundaries

Only the controllers/handlers, codecs, and advice/filters configured in the binding are exercised. The client has no knowledge of whether the app's Netty/Undertow port can open, whether the DB can migrate, or whether the Kafka broker is available. If a fake service returns `Mono.just(...)`, HTTP 201 **does not prove** the real service wrote to PostgreSQL.

## 5. `bindToRouterFunction`: Testing Functional Endpoints

WebFlux can declare routes using the functional API:

```java
RouterFunction<ServerResponse> routes = RouterFunctions.route()
    .GET("/api/health/demo", request ->
        ServerResponse.ok().bodyValue("ready"))
    .build();

WebTestClient client = WebTestClient
    .bindToRouterFunction(routes)
    .build();

client.get()
    .uri("/api/health/demo")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("ready");
```

This snippet assumes imports for `RouterFunctions`, `RouterFunction`, `ServerResponse`, and `WebTestClient`. This binding fits when the goal is functional routing/filter/handler composition for the **declared router function**. It does not start a real HTTP server, nor does it automatically test all router beans registered in the production application.

To test security filters, global error handlers, or the app's actual codec configuration, use `bindToApplicationContext` or an appropriate WebFlux test slice/full context instead of assuming a standalone router function carries all policies.

## 6. `@WebFluxTest` and `bindToApplicationContext`: Binding to a Spring Context

### 6.1. WebFlux Test Slice

`@WebFluxTest` focuses on controller and WebFlux infrastructure. Spring Boot typically provides a `WebTestClient` for this slice to test controllers **without an HTTP socket**.

This example uses `@MockitoBean`, supported in Spring Framework 6.2+/Spring Boot. On older versions, a project may use `@MockBean`; pick the annotation compatible with your stack.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@WebFluxTest(controllers = OrderController.class)
class OrderControllerWebFluxSliceTest {

    @Autowired WebTestClient client;

    @MockitoBean ReactiveOrderService service;

    @Test
    void createOrder_returns201AndMappedJson() {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(Mono.just(
                new OrderReceipt("ord-31", "it-31")
            ));

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                {"requestId":"it-31","sku":"SKU-42","quantity":2}
                """)
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31")
            .jsonPath("$.requestId").isEqualTo("it-31");
    }
}
```

**What the test proves:** the controller, slice route/HTTP codecs, and response mapping work with a mocked `ReactiveOrderService`.

**What the test does not prove:** the real `ReactiveOrderService`, R2DBC repository, PostgreSQL transactions, or broker. With Spring Security/WebFlux Security on the classpath, configure test authentication/CSRF properly or document why security filters are out of scope; do not arbitrarily disable filters when security is part of what must be verified.

### 6.2. Binding to `ApplicationContext` via `WebTestClient` Builder

When you have a valid Spring WebFlux `ApplicationContext`:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client =
    WebTestClient.bindToApplicationContext(applicationContext)
        .configureClient()
        .responseTimeout(Duration.ofSeconds(10))
        .build();

client.get()
    .uri("/api/orders/ord-31")
    .exchange()
    .expectStatus().isOk();
```

This snippet illustrates client construction, assuming `applicationContext` is a WebFlux context with route `GET /api/orders/ord-31` and the required imports. If the context lacks the beans needed to assemble the WebFlux handler chain, the builder cannot deliver the expected behavior.

**How this differs from `bindToController`:** application-context binding uses the beans, filters, codecs, and routers loaded in that Spring context. It is suited to verifying **a selected internal configuration**, without routing requests over TCP.

### 6.3. Full Spring Context, Still Without a Socket

Example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class OrderApplicationMockBindingIT {

    @Autowired WebTestClient client;

    @Test
    void callsWebFluxPipelineWithoutTcpServer() {
        client.get()
            .uri("/api/orders/ord-31")
            .exchange()
            .expectStatus().isOk();
    }
}
```

For a **reactive WebFlux** application in an appropriate Spring Boot environment, `@AutoConfigureWebTestClient` configures a client against the WebFlux pipeline in a mock web context. Seed `ord-31` or adjust the URI to match your real test fixture; this example only illustrates the binding choice.

A full-context mock-bound test can run real services, repositories, and transactions if the datasource is configured that way. Yet **it cannot detect errors at the socket/embedded server transport**, because requests never leave the JVM.

## 7. `bindToServer`: Calling a Real Running HTTP Server

To verify the real HTTP path, use:

```java
WebTestClient client = WebTestClient.bindToServer()
    .baseUrl("http://localhost:8080")
    .responseTimeout(Duration.ofSeconds(10))
    .build();
```

When `exchange()` is called, the client opens a connection via an HTTP client connector to the specified endpoint. Additional aspects verified include:

- The embedded server genuinely binds a port and accepts HTTP requests.
- Request serialization and response decoding across network transport.
- HTTP status, headers, cookies, content type, body, and client-side response timeout.
- Behavior of filters/middleware actually deployed by the server.
- Interactions with PostgreSQL, Kafka, or providers if the request exercises those paths and the test asserts them.

Even over real TCP, tests hitting `localhost` inside the JVM/CI **do not prove** production ingress, TLS termination, reverse proxies, CDNs, service meshes, firewalls, or load balancers in the deployment environment. The network scope is solely from the client to the embedded/target server running in the test.

### 7.1. Where Can the Server Run?

| Server | How URL is obtained | Important limitation |
|---|---|---|
| `@SpringBootTest(RANDOM_PORT)` | `@LocalServerPort` composed into `http://localhost:<port>` | Tests real embedded server; no production ingress. |
| `@SpringBootTest(DEFINED_PORT)` | Configured application port | Prone to port conflicts in parallel suites; rarely needed for ITs. |
| Testcontainers app container | `getHost()` and `getMappedPort(containerPort)` | Must wait for app container readiness/health and configure host/network properly. |
| Staging/sandbox service | Provided environment URL | State/credentials/network may vary; isolate fixtures and respect risks. |

**CI recommendation:** use `RANDOM_PORT` rather than a fixed port for embedded application tests to avoid collisions across parallel jobs/tests. Do not hard-code `localhost:8080` across runs.

## 8. JUnit Live HTTP Test Pattern with Spring Boot WebFlux

A live HTTP integration test typically follows this structure:

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpLiveIT {

    @LocalServerPort int port;

    WebTestClient client;

    @BeforeEach
    void createLiveClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void fetchOrder_goesThroughRealHttpServer() {
        client.get()
            .uri("/api/orders/ord-31")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            )
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31");
    }
}
```

This snippet is a **skeleton for the binding pattern** and needs a `MediaType` import plus an existing `ord-31` order in the fixture. A complete test must seed data, manage transactions/cleanup, and compare actual outcomes against the application contract.

### Comparison with Full-Context Mock Binding

| Aspect | `@SpringBootTest(MOCK)` + context-bound `WebTestClient` | `@SpringBootTest(RANDOM_PORT)` + `bindToServer` |
|---|---|---|
| Loads full app beans | Yes, per configuration | Yes, per configuration |
| Runs WebFlux handlers/filters | Yes | Yes, via HTTP server |
| Opens HTTP listening socket | No | Yes |
| Tests TCP connection to server | No | Yes |
| Uses real PostgreSQL | Possible, if configured | Possible, if configured |
| Verifies production TLS ingress | No | Not by default |
| Best suited for | Controller/filter/app wiring without network | API integration across real HTTP path |

In applications having both Spring MVC and Spring WebFlux starters, Spring Boot may prefer the MVC application type by default. If the target is a WebFlux reactive server, confirm the application genuinely uses a **reactive web application context** rather than inferring it from WebFlux/WebClient dependencies.

## 9. Connecting Real PostgreSQL R2DBC with a WebFlux Server

WebFlux and Reactor do not mandate a reactive database, but if the target is **non-blocking HTTP → reactive service → R2DBC PostgreSQL**, you must verify the real R2DBC driver and transaction path. Traditional JPA/JDBC is blocking and does not magically turn reactive just because a controller returns `Mono`.

Suppose:

- Controller `POST /api/orders` returns HTTP 201 and JSON containing `requestId`.
- Service uses Spring Data R2DBC/`DatabaseClient` to write to the `orders` table.
- Migrations created `orders(id, request_id, sku, quantity)` with unique `request_id`.
- Test dependencies include `r2dbc-postgresql`, PostgreSQL JDBC driver if using Flyway, and Testcontainers PostgreSQL.
- No out-of-scope service/messaging is required for the app to boot.

### 9.1. Configuring the R2DBC Endpoint from Testcontainers

With PostgreSQL Testcontainers, `getJdbcUrl()` is for JDBC. **Do not pass `jdbc:postgresql:...` directly into `spring.r2dbc.url`**; R2DBC expects an `r2dbc:postgresql://...` URL. Here we construct the R2DBC URL from the container's host and mapped port, while supplying a separate JDBC URL for Flyway if the project uses Flyway for schema migrations.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderReactivePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_reactive_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://" + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", postgres::getUsername);
        registry.add("spring.r2dbc.password", postgres::getPassword);

        // Needed only when the application uses JDBC-based Flyway.
        registry.add("spring.flyway.url", postgres::getJdbcUrl);
        registry.add("spring.flyway.user", postgres::getUsername);
        registry.add("spring.flyway.password", postgres::getPassword);
    }

    @LocalServerPort int port;
    @Autowired DatabaseClient databaseClient;

    WebTestClient client;
    String requestId;

    @BeforeEach
    void setupClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void createOrder_persistsThroughRealHttpAndR2dbc() {
        requestId = "it-" + UUID.randomUUID();

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(
                requestId, "SKU-42", 2
            ))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.requestId").isEqualTo(requestId);

        Mono<Long> count = databaseClient.sql("""
                SELECT COUNT(*) AS total
                FROM orders
                WHERE request_id = :requestId
                  AND sku = :sku
                  AND quantity = :quantity
                """)
            .bind("requestId", requestId)
            .bind("sku", "SKU-42")
            .bind("quantity", 2)
            .map((row, metadata) ->
                ((Number) row.get("total")).longValue())
            .one();

        StepVerifier.create(count)
            .expectNext(1L)
            .verifyComplete();
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            StepVerifier.create(databaseClient.sql("""
                    DELETE FROM orders WHERE request_id = :requestId
                    """)
                .bind("requestId", requestId)
                .fetch()
                .rowsUpdated())
                .expectNextCount(1)
                .verifyComplete();
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}
}
```

### 9.2. Required Imports and Preconditions

This code focuses on **configuration and interaction paths**, assuming imports for JUnit Jupiter, Spring Boot Test, `@LocalServerPort`, `@Autowired`, `@DynamicPropertySource`, `DatabaseClient`, `WebTestClient`, `MediaType`, Testcontainers, Reactor `Mono`/`StepVerifier`, and `java.util.UUID`/`Duration`. The application needs the matching controller/service, R2DBC configuration, and schema/migrations; the snippet cannot run standalone without them.

**Key points when combining R2DBC + Flyway:**

- Flyway uses a PostgreSQL JDBC connection when configured; `spring.flyway.url` does not replace `spring.r2dbc.url`.
- Spring Boot and the corresponding starters must provide the auto-configuration supporting R2DBC/Flyway as required by the project.
- `@DynamicPropertySource` only supplies properties; it does not enable migrations or create tables by itself.
- If only R2DBC is declared without Flyway/JDBC/SQL initialization, provide a standardized test schema creation step rather than assuming a fresh PostgreSQL container already has the `orders` table.

### 9.3. Evidence from the Live + R2DBC Test

1. The HTTP client goes over TCP to the embedded server on a random port.
2. The controller/service handled the request and returned 201.
3. `DatabaseClient` queries back the real data in the PostgreSQL container over R2DBC.
4. `COUNT(*) = 1` verifies the exact `requestId`/`sku`/`quantity` after the response.
5. Per-ID fixtures and cleanup limit cross-run interference.

**Limitations:** the test does not verify Kafka/outbox unless those components and assertions are present. If the service uses eventual consistency and responds before DB writes finish, an immediate query may not match the contract; inspect the API semantics and use a bounded wait condition for that outcome.

## 10. Why `StepVerifier` Does Not Replace `WebTestClient`

The two tools complement each other:

- `WebTestClient` builds HTTP requests and provides assertions for status, headers, cookies, and HTTP body.
- `StepVerifier` verifies Reactive Streams signal flows (`onNext`, `onComplete`, `onError`, cancellation), typically on `Mono`/`Flux` or a streaming response body obtained from `WebTestClient`.

A pure reactive service test:

```java
Mono<OrderReceipt> result = orderService.create(request);

StepVerifier.create(result)
    .assertNext(receipt -> {
        assertThat(receipt.id()).isNotBlank();
        assertThat(receipt.requestId()).isEqualTo(request.requestId());
    })
    .verifyComplete();
```

It tests the **service publisher** but does not test HTTP routes, content types, or transport. Conversely, `WebTestClient` `expectStatus().isCreated()` can pass without checking that side effects committed to the database; pair it with queries/`StepVerifier` as needed.

### 10.1. Reactive Publishers Only Do Work When Subscribed

A classic test mistake:

```java
// Wrong: this Mono is never subscribed to, so the query may never execute.
Mono<Long> count = repository.countByRequestId(requestId);

// Wrong: only creates the publisher, with no assertion and no subscription.
repository.save(new Order(...));
```

To verify, subscribe with `StepVerifier` or let the WebFlux infrastructure subscribe when a request passes through an HTTP handler. Do not manually call `subscribe()` and finish the test immediately, because side effects may not be complete and errors can be swallowed in the async flow.

### 10.2. Use Finite Timeouts

```java
StepVerifier.create(
    repository.countByRequestId(requestId)
)
    .expectNext(1L)
    .expectComplete()
    .verify(Duration.ofSeconds(5));
```

Bounding execution time keeps CI from hanging indefinitely if a publisher never signals. Each timeout belongs to a specific layer: HTTP response timeout, DB client timeout, `StepVerifier` expectation timeout, and eventual-consistency waits all have distinct meanings. Do not simply raise every timeout to mask readiness, backpressure, or transaction bugs.

## 11. Testing Streaming `Flux` and Server-Sent Events

In WebFlux, a response may be a long-lived or infinite stream, such as `GET /api/events` returning `text/event-stream`. Calling `expectBody()` to aggregate the whole payload is unsuitable because the stream never ends.

The proper approach is receiving `FluxExchangeResult<T>` and using `StepVerifier` to inspect several items and actively cancel the subscription:

```java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import reactor.test.StepVerifier;

FluxExchangeResult<ServerSentEvent<OrderEvent>> result =
    client.get()
        .uri("/api/orders/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
            MediaType.TEXT_EVENT_STREAM
        )
        .returnResult(
            new ParameterizedTypeReference<
                ServerSentEvent<OrderEvent>>() {}
        );

StepVerifier.create(result.getResponseBody())
    .expectNextMatches(event ->
        event.data() != null
            && "ORDER_CREATED".equals(event.data().type()))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

**Assumptions:** the server exposes the SSE route, `OrderEvent` has a `type()` accessor, and the fixture ensures an event is observable. With a hot stream, the client may subscribe **after** the event is emitted; coordinate subscription/readiness or trigger the event after the subscriber is ready. Otherwise, timeouts can come from test setup rather than a product bug.

### What to Record When an SSE Test Fails

- Initial HTTP status and content type.
- Timestamps of client subscription and server emission.
- Event ID/key, ordering, and expected event count.
- Whether `onError`, `onComplete`, or a timeout before `onNext` occurred.
- Whether client cancellation closed the connection and released resources as expected.
- If events originate from Kafka, broker/topic/consumer readiness and transaction commit.

### Avoid Infinite Waits or Ignoring Cancellation

Do not call `expectBodyList(...)` on an unbounded stream. Use `returnResult(...)`, check a finite number of items, and call `thenCancel()`/`take(n)` according to the contract. With streaming, the test canceling the subscription is not inherently an error; it can be the proper cleanup behavior.

## 12. Testing `Mono.error`, HTTP Error Mapping, and Reactive Timeouts

In a WebFlux application, a business error may be represented as `Mono.error(...)`. Tests must verify it translates into the right HTTP response instead of assuming every error defaults to 500.

Example contract:

- `OrderNotFoundException` is mapped by the app's exception handler to HTTP 404.
- JSON error includes `code = "ORDER_NOT_FOUND"`.
- No unintended side effects occur when querying a nonexistent order.

```java
client.get()
    .uri("/api/orders/{id}", "missing-order")
    .exchange()
    .expectStatus().isNotFound()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
```

This test is only valid when the application has the matching exception mapper. If the handler returns 500 by default, fix the production code/contract rather than changing expectations to make the test pass.

### 12.1. Distinguishing Timeout Types

| Timeout signal | Where it occurs | What to check |
|---|---|---|
| `WebTestClient` response timeout | Client did not receive a response within deadline | HTTP server, handler subscription, downstream, network, timeout policy. |
| Reactor `timeout(...)` in service | Pipeline emitted no item within application deadline | Scheduler, dependency, retry/fallback semantics. |
| `StepVerifier` verification timeout | Publisher/body stream did not reach expected signal | Subscription, backpressure, event readiness, fixture. |
| DB query does not return in time | R2DBC/JDBC connection/query slow or hung | Database, query, locks, pool, and transaction. |
| Eventual consistency deadline | Projection did not reach expected state after Act | Kafka producer/consumer, outbox, DB commit, observer. |

A timeout does not immediately prove "Netty is broken" or "Kafka is broken". Trace where the pipeline stalled using correlation IDs, request logs, queries, message keys, and events.

### 12.2. Retries in a Publisher Are Also Behavior to Test

For instance, `retryWhen` can replay a call to a dependency; if an order-creation request is not idempotent, retries can create duplicates. Tests should assert call counts and DB/event state matching the retry contract. Do not apply suite-wide retries to hide missing readiness or race conditions.

## 13. Reactive Transactions, R2DBC, and the HTTP Server

### 13.1. Reactive Transactions Live in Reactor Context

With Spring reactive transaction management and R2DBC, transaction state is bound to the subscribed publisher's **Reactor Context**, rather than relying simply on `ThreadLocal` as in many imperative flows. Example:

```java
@Service
class ReactiveOrderServiceImpl {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    @Transactional
    public Mono<Order> create(CreateOrderRequest command) {
        return orders.save(new Order(command))
            .flatMap(saved ->
                outbox.save(new OutboxEvent(saved))
                    .thenReturn(saved)
            );
    }
}
```

This is **illustrative code**, assuming repositories return reactive types, an appropriate `ReactiveTransactionManager` is configured, and the method is invoked through a Spring proxy. In the proper model, once subscribed, both operations join the same reactive transaction, committing when the publisher completes successfully and rolling back on error per transaction rules.

Pay close attention to:

- A `@Transactional` method returning `Mono` that is never subscribed to may never run the expected operations.
- Calling `subscribe()` inside a service to run an outbox save "fire and forget" can **detach** the side effect from the original pipeline/transaction.
- Returning the publisher for controller/WebFlux infrastructure to subscribe ties execution to the request lifecycle.
- If the application uses multiple `ReactiveTransactionManager` beans, verify which resource/transaction boundary is selected.
- Kafka events or external HTTP calls do not automatically join a local PostgreSQL transaction; use outbox or compensation when cross-system consistency is required.

### 13.2. Testing Real Transactions: Observe Data After Completion

To verify rollback, do not rely solely on `StepVerifier.expectError(...)`. If the service wrote a row before emitting `onError`, query PostgreSQL after the reactive transaction rolls back and assert no new row remains. A business error over HTTP might return 4xx/5xx while the DB still commits wrongly if transaction boundaries are misconfigured.

Similarly, a reactive test calling the service directly with `StepVerifier` can verify the service transaction, yet does not verify controller/HTTP mapping. Use live `WebTestClient` when the contract covers the full HTTP path.

### 13.3. Blocking on the Event Loop Causes Timeouts and False Failures

WebFlux may run on Reactor Netty event loops. Calling `Thread.sleep`, blocking JDBC, or `Mono.block()` inside a request handler/event-loop path can block threads serving many requests or throw exceptions where blocking is forbidden by the scheduler.

- Prefer R2DBC or reactive clients for non-blocking paths.
- If a blocking API is unavoidable, design appropriate scheduling and evaluate impact instead of calling it directly on the event loop.
- `StepVerifier.verify(...)` blocks **the JUnit test thread**, which differs from calling `block()` inside a production handler.
- Do not work around test timeouts by raising deadlines while production code blocks the event loop.

Testing with multiple concurrent HTTP requests can expose starvation or latency issues, provided fixtures are isolated and metrics/logs exist for root-cause attribution.

## 14. Fakes vs. Real Dependencies: Declare What Was Replaced

To pick the right binding, list every dependency in the scenario:

| Component | In controller slice | In full mock-bound | In full live-bound |
|---|---|---|---|
| WebFlux routing/codec | Included in slice scope | Included per full app context | Included via real server |
| Controller bean | Included if selected | Included per app config | Included per app config |
| Reactive service | Usually mocked or selectively imported | Included if declared by app | Included if declared by app |
| R2DBC PostgreSQL | Not by default | Can be real if configured | Can be real if configured |
| Kafka producer/consumer | Not by default | Per app config and test broker | Per app config and test broker |
| External HTTP provider | Usually out of scope | Stub/mock or real per config | Stub/mock or real per config |
| TCP network request to app | **No** | **No** | **Yes** |
| Production ingress/TLS topology | No | No | Not by default |

**Example:** `@SpringBootTest(RANDOM_PORT)` with `OrderRepository` mocked and asserting 201 JSON proves the HTTP server/controller path, yet **provides zero evidence of real PostgreSQL writes**. Conversely, `bindToApplicationContext` with a real R2DBC repository can verify persistence layers without testing sockets.

For external HTTP providers like shipping or pricing:

- WireMock/MockWebServer serving real HTTP from a stub verifies `WebClient` URIs, headers, JSON, and error handling.
- Mocking `WebClient.Builder` may only check mocked interactions without proving the network contract.
- Real provider sandboxes can have shifting state and rate limits, requiring test accounts and safe data.

Do not upgrade a test's name to "full-system E2E" merely because it uses `bindToServer`.

## 15. Fixtures, Cleanup, and CI Stability

### 15.1. Data Must Be Ready Before the HTTP Request

If the controller runs on a separate server thread/reactive pipeline, fixture data inside an uncommitted test transaction will not be visible. For R2DBC/HTTP tests:

1. Seed data with unique IDs and **wait for the insert publisher to complete/commit**.
2. Send the live `WebTestClient` HTTP request.
3. Query results via the real database/repository; if the outcome is async, wait under a finite condition.
4. Clean up by ID with a subscribed/verified publisher, or isolate per database/schema.

Do not assume `@Transactional` on a JUnit method will roll back data committed by the HTTP server in a separate transaction. Imperative test-managed transactions and reactive transactions have different scopes; verify actual transaction manager semantics.

### 15.2. Do Not Confuse Readiness with Outcome

- A running PostgreSQL container does not mean migrations have completed.
- A loaded reactive application context does not mean the server port is listening.
- A `RANDOM_PORT` server being ready does not mean the Kafka listener has partition assignment.
- `WebTestClient` receiving HTTP 202 does not mean an async projection has completed.

Each stage requires its own evidence: Testcontainers wait strategies, Spring startup, HTTP status, broker metadata/listener readiness, `StepVerifier`, or Awaitility for final state.

### 15.3. Risks of Context Caching and Container Lifecycle

Spring TestContext caches and reuses application contexts, while a static `@Container` tied to a JUnit test class can stop when the class finishes. If a cached context holds an R2DBC URL/port pointing to a stopped container, subsequent tests will fail in the suite even though they pass when run alone.

The fix lies in **consistent container/context lifecycle design**, not `Thread.sleep`. Choose an appropriate container scope, avoid sharing mutable fixtures, control active profiles/properties, and use `@DirtiesContext` only with a clear reason.

### 15.4. Signals to Capture in CI

- Test class/method, `runId`/`requestId`, commit SHA, and active profile.
- Binding mode: controller/router/context or live-server.
- For live-server: logical base URL, random port, sanitized status/headers/body.
- PostgreSQL/Kafka image tags, migration state, R2DBC connection target (redacting credentials).
- Expected/actual values, error chain, timeout layer, and polling condition.
- For SSE: subscription timestamp, event IDs, cancellation.
- For Kafka: topic/group/key, publish/consume logs, and DB projection state.

Never put tokens, `Authorization` headers, passwords, cookies, or real PII into artifacts. If a test fails before Act, classify it clearly as a provisioning/startup/fixture failure rather than a business API defect.

## 16. Common Mistakes When Using `WebTestClient`

### Mistake 1 — Claiming "called a real server" in `bindToApplicationContext`

The client passed through WebFlux handlers inside the JVM, not over a socket. Correct the scope description or switch to `bindToServer` against a listening server if network verification is needed.

### Mistake 2 — Using `@WebFluxTest` and concluding PostgreSQL works

Repositories/services are typically unloaded or mocked. You need a context with real services/repositories/`ConnectionFactory` and post-request assertions on a real DB.

### Mistake 3 — Hard-coding `localhost:8080` in a `RANDOM_PORT` test

Spring assigns the port randomly, so the test may hit another server or an unopened port. Use `@LocalServerPort` or a framework-configured client targeting the exact server.

### Mistake 4 — Putting a JDBC URL into the R2DBC property

`spring.r2dbc.url` requires an R2DBC URL, not JDBC. Use the proper driver/protocol and retrieve dynamic host/mapped port values from Testcontainers.

### Mistake 5 — Creating a `Mono` without subscribing and then asserting data

Lazy publishers may not have run. Use `StepVerifier` or return the publisher for the WebFlux runtime to subscribe properly. Do not call fire-and-forget `subscribe()` in tests and assert before side effects complete.

### Mistake 6 — Trying to aggregate an infinite SSE stream

`expectBody()` on a non-completing stream can hang or exhaust memory. Use `returnResult(...)`, `StepVerifier`, a finite deadline, and cancellation.

### Mistake 7 — Believing status 201 alone proves commit

If the controller returns 201 while database writes occur asynchronously or roll back improperly, response assertions will miss it. Assert DB rows/projections against the right source and API semantics.

### Mistake 8 — Using `withVirtualTime` for real HTTP/sockets

Reactor virtual time controls schedulers/publishers created inside its virtual scheduler scope; it does not speed up Docker, TCP, databases, or OS clocks. Use virtual time for isolated time-based logic, not to shorten network end-to-end waits.

### Mistake 9 — Mocking away the bean you intended to test

Mocking `ReactiveOrderService` is valid when only verifying controller validation. When testing transaction/order persistence, mocking the service erases the production boundary you meant to guard.

### Mistake 10 — Tests skipped due to missing Docker or undetected by the build

An `*IT` test only has value if the Gradle/Maven task is configured to run it and JUnit reports confirm execution. If CI silently skips tests when Docker is absent, results do not prove WebFlux + PostgreSQL work.

## 17. Practice Exercise: Choosing the Right Binding for Four Scenarios

**Context:** a Spring Boot WebFlux application manages orders, persists to PostgreSQL via R2DBC, emits Kafka events, and provides an SSE stream for customers. There is also an external HTTP shipping service, simulated with an HTTP stub in CI.

### Scenario A — Verify Controller Validation

**Requirement:** send `POST /api/orders` with `quantity = 0`; return 400 and do not call the service. No database needed.

**Choice:** `@WebFluxTest(OrderController.class)` with mock-bound `WebTestClient` and mocked service. Assert status/error JSON and `verifyNoInteractions(service)` if the validation contract stops before the service.

**Do not conclude:** that the repository saves rows, the server binds a port, or the shipping API works.

### Scenario B — Verify Routes and Filters Wired in Context

**Requirement:** auth filters, exception mappers, and router functions registered in the application context must produce 401/403/200 responses per policy; no HTTP socket needed.

**Choice:** `bindToApplicationContext` with an appropriate WebFlux context or `@SpringBootTest(MOCK)` + `@AutoConfigureWebTestClient`. Ensure filter/security beans are loaded. When testing authentication, use supported test authentication rather than disabling filters.

**Do not conclude:** production TLS/ingress or that a real port is open.

### Scenario C — Verify HTTP 201 and PostgreSQL Data

**Requirement:** client sends HTTP over TCP to the embedded server, receives 201, then queries the R2DBC DB and finds the committed row matching `requestId`.

**Choice:** `@SpringBootTest(RANDOM_PORT)`, `bindToServer`, PostgreSQL Testcontainers, dynamic R2DBC connection, proper migrations, and `StepVerifier` DB query. Use isolated test IDs/fixtures and thorough cleanup.

**Do not conclude:** that a Kafka consumer processed the event unless asserted.

### Scenario D — Verify SSE and Kafka Consumer

**Requirement:** an SSE client subscribes, the system processes `OrderCreated` on Kafka, and pushes a notification with the matching `eventId` over the stream.

**Choice:** real server, Kafka Testcontainers, listener readiness/topic fixture, `FluxExchangeResult` + `StepVerifier` inspecting the event and canceling the subscription. Ensure the client subscribes before triggering the event if the publisher is a hot stream.

**Do not conclude:** that receiving one stream item proves exactly-once processing or absence of duplicates; add dedicated duplicate/retry tests if the contract requires them.

### Advanced Exercise: Comparing Two Tests for the Same Endpoint

Write two tests for `GET /api/orders/{id}`:

- Version 1: `@WebFluxTest` + mocked `ReactiveOrderService` returning a stubbed order.
- Version 2: `RANDOM_PORT` + real R2DBC PostgreSQL with committed fixtures.

Both include `expectStatus().isOk().expectBody().jsonPath("$.id")`. Explain **why similar-looking assertions yield different evidence**, what bugs Version 2 catches that Version 1 cannot, and why keeping Version 1 in the suite remains valuable for faster controller diagnostics.

## 18. Pre-Merge Review Checklist for WebFlux Integration Tests

- [ ] Test name states the boundary under verification and expected outcome?
- [ ] Explicitly documents whether `WebTestClient` uses controller, router, application-context, or live-server binding?
- [ ] If using `bindToApplicationContext`/`@WebFluxTest`, makes no claim of testing TCP?
- [ ] If real HTTP is required, uses `RANDOM_PORT`/server URL and `bindToServer` appropriately?
- [ ] Test uses the genuine WebFlux application context, not accidentally falling back to MVC?
- [ ] Important services/repositories/filters are real or mocked per goal, with limitations stated?
- [ ] Asserts status, headers, and body/error contract rather than just calling `exchange()`?
- [ ] If using real PostgreSQL, Testcontainers is ready and the R2DBC URL is not confused with JDBC?
- [ ] Migrations and fixtures match the schema and are committed before HTTP/server/consumer reads?
- [ ] Subscribes to and verifies all critical reactive publishers, avoiding uncontrolled fire-and-forget?
- [ ] Post-Act DB/outbox/projection state is observed with separate assertions when required by the goal?
- [ ] Long SSE/`Flux` streams have deadlines and cleanup/cancellation instead of unbounded aggregation?
- [ ] Timeouts are classified by layer: HTTP, Reactor, DB, or eventual consistency?
- [ ] Transaction boundaries follow reactive `Reactor Context`, without assuming DB rollback reverts Kafka/HTTP?
- [ ] Event loops are not blocked with JDBC/`Thread.sleep`/`block()` in production handlers?
- [ ] Test IDs and fixtures are isolated under parallel execution; cleanup runs after failures?
- [ ] Spring TestContext caching and Testcontainers lifecycles are aligned?
- [ ] JUnit/Gradle/Maven actually discovers and runs the tests; required ITs are not skipped due to Docker?
- [ ] Logs/reports are sufficient for reproduction and expose no secrets?

## 19. Self-Check Questions

**1. Does `WebTestClient` with `bindToController` send HTTP over TCP?** No. It invokes the WebFlux handler chain inside the test framework with no real server socket.

**2. Does `@WebFluxTest` prove `ReactiveOrderService` writes to PostgreSQL?** No when the service is mocked or unloaded. It checks the MVC/WebFlux slice per configuration and declared bounds.

**3. How does `bindToApplicationContext` differ from `bindToController`?** It uses WebFlux infrastructure, filters, and beans from a built Spring context rather than only directly supplied controllers and support config. Neither typically uses TCP.

**4. Is `@SpringBootTest(MOCK)` equivalent to `RANDOM_PORT`?** No. `MOCK` uses a mock web environment inside the JVM; `RANDOM_PORT` starts an embedded web server on a random port.

**5. Does `bindToServer` automatically guarantee Kafka and PostgreSQL are real?** No. It only ensures requests travel over HTTP to the server; other dependencies are determined by app/test configuration.

**6. Why not pass `postgres.getJdbcUrl()` to `spring.r2dbc.url`?** Because JDBC and R2DBC use different URLs and drivers. R2DBC requires a connection string using the R2DBC protocol.

**7. Why might an R2DBC test that only calls `repository.save(order)` without subscribing fail to write data?** Because reactive publishers are typically lazy: without a subscription, the work does not run.

**8. Is receiving HTTP 201 from `WebTestClient` enough to prove a Kafka consumer updated a projection?** Not yet. A real broker/consumer and contract-aligned assertions on projection/event state are needed.

**9. What is the right way to verify the body of a non-terminating SSE stream?** Obtain the body `Flux` via `returnResult(...)`, use `StepVerifier` to check required signals within a deadline, and actively cancel.

**10. Does virtual time speed up HTTP and PostgreSQL Testcontainers?** No. It applies to controlled reactive scheduler logic in tests, not sockets, containers, databases, or OS clocks.

**11. Can `@Transactional` on a reactive service lose effect if `subscribe()` is called manually outside the pipeline?** Yes. Creating a separate subscription can detach the flow from Reactor Context/transaction scope; keep the pipeline structured and verify real transactions.

**12. When a test passes in isolation but fails in the suite with R2DBC connection refused, what should be investigated?** Container lifecycle, cached Spring context holding stale endpoints, dynamic mapped ports, datasource configuration, and readiness; do not jump to blaming the controller.

**13. Why does `@SpringBootTest(RANDOM_PORT)` on localhost not prove production ingress/TLS configuration?** Because traffic only traverses the embedded server and local loopback; production ingress, proxies, and TLS termination are absent.

**14. What is the single most important principle for choosing a binding?** Pick the smallest test mode that still exercises **the exact boundaries your assertions claim to prove**, and explicitly document which components are real, mocked, or stubbed.

**Conclusion:** `WebTestClient` can test WebFlux requests and responses when **bound directly to controllers, routers, or application contexts**, or when **sending HTTP to a real server**. The assertion syntax looks nearly identical, yet the scope of evidence differs sharply. Use mock-bound setups for HTTP mapping/filters and selected/full contexts when networking is not needed; use `bindToServer` with `RANDOM_PORT` when real HTTP sockets must be tested. Combine proper reactive subscriptions, `StepVerifier`, R2DBC PostgreSQL Testcontainers, fixtures, transactions, SSE cancellation, and reliable CI execution so tests reflect real integration behavior — never mistaking a simulated response for a fully verified system.
