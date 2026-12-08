# Testing HTTP and Reactive Data with Integration Infrastructure

In the **Testing** chapter, this lesson covers how to test a reactive application across HTTP and database boundaries using real integration infrastructure. A unit test can verify that a mapper or operator works, yet it does not prove that the controller, HTTP server, codecs, repository, driver, and transaction collaborate properly when a request traverses the whole application.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Accordingly, integration tests should observe the HTTP contract, reactive signals, data persisted to the database, error behavior, and subscription cancellation.

## 1. What Does Integration Testing Verify?

A reactive request typically traverses multiple components before producing a response:

```mermaid
flowchart LR
    A["WebTestClient / HTTP client"] --> B["HTTP server and router"]
    B --> C["Controller / Handler"]
    C --> D["Reactive service"]
    D --> E["Repository"]
    E --> F["Driver and database"]
    F --> E
    E --> D
    D --> C
    C --> G["Codecs and HTTP response"]
    G --> A
```

Integration tests should verify the contracts standing between components:

- Are HTTP method, path, status code, headers, and content type right?
- Is the request body decoded into valid data and is validation applied?
- Is the Publisher subscribed to and completed per expected behavior?
- Does the repository use the real driver to read or write data?
- Do transactions commit or roll back according to business outcomes?
- Are database or external-service errors mapped into appropriate HTTP responses?
- Do streams emit elements in order, and does cancellation propagate to the source when the client stops reading?
- Are test resources created and closed with proper lifecycles?

Not every test needs to boot the whole system. Unit tests remain suitable for mappers, predicates, and pure transformations. Integration tests focus on boundaries mocks cannot prove, such as HTTP protocol handling, codecs, SQL, drivers, and transactions.

## 2. Choosing the Right Integration Level

Spring WebFlux provides multiple ways to create `WebTestClient`. Your choice depends on the boundary you want to verify:

| Initialization Style | Infrastructure Executed | Suitable When |
|---|---|---|
| `WebTestClient.bindToController(...)` | Directly bound controller | Quickly testing handlers and simple mappings |
| `WebTestClient.bindToApplicationContext(...)` | ApplicationContext and WebFlux infrastructure | Testing routers, filters, controllers, and codecs in context |
| `@SpringBootTest(webEnvironment = MOCK)` with WebTestClient | Spring context with mocked web environment | Testing integration inside the app without opening a real HTTP port |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Full application and real HTTP server on a random port | Testing requests across the real network stack and server |

When you need to verify the HTTP server, codecs, and response behavior over a real connection, use `RANDOM_PORT`. When you only need to check Spring configuration and handlers without real sockets, a mocked web environment is typically faster.

Example test setup with a real server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class OrderHttpIntegrationTest {

    @Autowired
    WebTestClient webTestClient;
}
```

`WebTestClient` sends requests and provides a fluent assertion API similar to WebFlux's client. Under `RANDOM_PORT`, requests pass through the running server in the test context. You do not pick a fixed port manually; Spring manages random ports to prevent conflicts across tests.

## 3. Using a Real Database with Testcontainers

A repository returning `Mono` or `Flux` does not by itself prove SQL, schemas, drivers, and transactions work properly. If the application runs PostgreSQL via R2DBC, integration tests should start a compatible PostgreSQL instance with Testcontainers instead of mocking the repository.

Example using JUnit 5 and a PostgreSQL container:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class OrderHttpIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://"
                + postgres.getHost()
                + ":"
                + postgres.getFirstMappedPort()
                + "/"
                + postgres.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", postgres::getUsername);
        registry.add("spring.r2dbc.password", postgres::getPassword);
    }

    @Autowired
    WebTestClient webTestClient;

    @Autowired
    OrderRepository orderRepository;
}
```

The container starts for the test class; R2DBC properties are supplied before Spring builds the connection factory. This setup requires the R2DBC PostgreSQL driver and corresponding Testcontainers JUnit Jupiter/PostgreSQL dependencies in the project.

Use the exact URL scheme for the driver. PostgreSQL containers normally expose a JDBC URL, whereas an R2DBC application needs a URL with the `r2dbc:postgresql://` scheme. Do not pass a JDBC URL into `spring.r2dbc.url`.

### Schema and Migrations

Tests should create schemas using the same migration mechanism the application uses. If production runs Flyway or Liquibase, configure migrations for the test container to verify the real schema. For applications using JDBC Flyway for migrations and R2DBC for queries, the two connections can share host, port, database, and credentials with different URLs/drivers.

Avoid hand-crafting schemas in tests if that diverges from production migrations. A test might pass against a custom schema and fail on deployment due to missing indexes, constraints, or data types.

## 4. Sending HTTP Requests and Verifying Persisted Data

A valuable integration test goes through the HTTP endpoint and then checks the data in the database. Example of an order creation endpoint:

```java
@Test
void createsOrderAndPersistsIt() {
    EntityExchangeResult<OrderView> response =
        webTestClient.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest("customer-7", 250000))
            .exchange()
            .expectStatus().isCreated()
            .expectHeader()
            .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
            .expectBody(OrderView.class)
            .returnResult();

    OrderView created = response.getResponseBody();

    assertThat(created).isNotNull();
    assertThat(created.id()).isNotBlank();

    StepVerifier.create(orderRepository.findById(created.id()))
        .assertNext(order -> {
            assertThat(order.customerId()).isEqualTo("customer-7");
            assertThat(order.total()).isEqualByComparingTo("250000");
        })
        .verifyComplete();
}
```

This test verifies multiple layers working together:

1. The HTTP request uses the right method, path, and JSON body.
2. The controller receives the request and invokes the service.
3. The service executes the repository operation.
4. The real database persists the record.
5. The response is encoded as JSON with the expected status and content type.
6. The repository reads back the committed data.

Use `StepVerifier` to inspect the repository's publisher without blocking threads via `block()`. `verifyComplete()` confirms the read stream ends normally; `assertNext` checks the element's content.

If an endpoint returns `Mono<Void>`, verify the status and check side effects via the repository or an appropriate query. Do not check HTTP 204 alone and conclude data was persisted.

## 5. Testing Validation and HTTP Errors

Integration tests should cover both valid and invalid requests. For example:

```java
@Test
void rejectsInvalidOrderRequest() {
    webTestClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateOrderRequest("", -1))
        .exchange()
        .expectStatus().isBadRequest()
        .expectBody()
        .jsonPath("$.code").isEqualTo("INVALID_REQUEST");
}
```

The test verifies that validation, exception handlers, and codecs collaborate to produce the error response. The error JSON structure must match the application's API contract; avoid asserting environment-dependent message text if the API guarantees only an error code.

Test different failure cases:

- Malformed JSON or undecodable body.
- Missing required fields or validation violations.
- Record not found when the service returns empty.
- Business errors mapped to appropriate statuses.
- Database unavailability or transaction failure.
- External HTTP dependencies timing out or returning errors.

Distinguish empty from error in tests. A repository returning `Mono.empty()` might be translated by the service into a 404; database connection failures typically require a distinct infrastructure error response. Do not turn every failure into a 404 or empty response, which hides real incidents.

## 6. Testing Transactions with Real Data

To verify transactions, inspect observable database state after the request finishes. For example, a service saves an order and an audit entry in the same transaction; if the audit step fails, both operations must roll back per the transaction manager configuration.

An integration test can deliberately trigger a failure in the audit step:

```java
@Test
void rollsBackOrderWhenAuditWriteFails() {
    StepVerifier.create(
        orderService.createOrderWithFailingAudit(
            new CreateOrder("customer-9", new BigDecimal("100"))
        )
    )
    .expectError(AuditWriteException.class)
    .verify();

    StepVerifier.create(
        orderRepository.findByCustomerId("customer-9")
    )
    .verifyComplete();
}
```

The example assumes the service emits an audit error after issuing the order insert within the same reactive transaction. The subsequent query confirms the order does not exist because the transaction rolled back.

Do not assume `@Transactional` on a test method rolls back HTTP requests sent via `WebTestClient`. With a real server, requests run in the server's own subscription and transaction context; test-managed transactions do not automatically wrap that subscription. Use unique identifiers per test, clean up data via repositories or SQL afterward, and verify commit/rollback from the database side.

If a test needs to verify a service's transaction boundary, invoke the service publisher directly with `StepVerifier` and query the database after the publisher finishes. If testing the HTTP path, send requests through the real server and verify persistence using an independent query.

## 7. Test Isolation and Data Cleanup

Integration tests often run in parallel or share a container across multiple test methods. One test's data must not break another test.

Common isolation practices:

- Use UUIDs or unique identifiers per test.
- Create needed data inside the test rather than relying on execution order.
- Delete test-created data during cleanup.
- Use separate schemas/databases if the suite needs strict isolation.
- Never assume test execution order or leftover state from prior tests.
- Keep migrations and database configuration close to production.

Example cleanup using a reactive repository in JUnit:

```java
@AfterEach
void cleanUp() {
    StepVerifier.create(
        orderRepository.deleteAll()
    ).verifyComplete();
}
```

Deleting everything works only when the database container is dedicated to the test class and no concurrent tests share the data. In larger suites, delete by specific test ID or tenant so you do not delete another test's data.

Do not rely on `Thread.sleep` to wait for writes or cleanup to finish. Write publishers must be subscribed to and verified complete; HTTP tests must await responses before inspecting data.

## 8. Testing External HTTP Services with a Mock Server

An integration test does not have to call real third-party services. You can run a mock HTTP server such as MockWebServer or WireMock to verify real client-side HTTP communication while controlling responses.

Flow to verify:

1. The application receives a request from `WebTestClient`.
2. The service calls `WebClient` against the mock server.
3. The mock server returns JSON, a 503 error, or delays the response to simulate a timeout.
4. The application transforms the result into a response for the client.
5. The test verifies the outbound request had the right path, headers, and body.

With a mock server, check both the outbound request and the received response. Mocking a service method cannot check URLs, codecs, headers, or how WebClient handles status codes.

Cases to include:

- Successful response with valid JSON.
- 4xx and 5xx responses.
- Malformed body.
- Timeouts or closed connections.
- Bounded retries with backoff if the service is configured to retry.
- Cancellation when the inbound client disconnects.

Bind the mock server to a dynamic port and inject its base URL via test configuration. Avoid fixed ports that collide when tests run in parallel.

## 9. Testing Streaming Responses and Cancellation

If an endpoint returns `Flux<T>`, tests should verify the media type and elements as a stream. `expectBodyList` collects the response into a list, making it unsuitable when verifying element-by-element consumption.

Example with NDJSON:

```java
FluxExchangeResult<OrderEvent> result =
    webTestClient.get()
        .uri("/orders/events")
        .accept(MediaType.APPLICATION_NDJSON)
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .contentTypeCompatibleWith(MediaType.APPLICATION_NDJSON)
        .returnResult(OrderEvent.class);

StepVerifier.create(result.getResponseBody())
    .expectNextMatches(event -> event.id().equals("event-1"))
    .expectNextMatches(event -> event.id().equals("event-2"))
    .thenCancel()
    .verify();
```

This test verifies that the response stream emits two events in order and then simulates the client cancelling the subscription. For sources with cleanup, observe a `doFinally` callback or a resource spy to confirm cancellation reaches the source.

For SSE, verify `text/event-stream`, event IDs, event names, and payloads. If the endpoint streams infinitely, do not wait on `verifyComplete()`; use `thenCancel()` after checking the needed number of events.

A test receiving two elements does not prove proxies or production clients flush every element immediately. If inter-event latency is a critical requirement, test in a production-like environment and measure when the client actually receives bytes.

## 10. Testing Backpressure and Slow Clients

Backpressure is the demand contract between subscriber and publisher. An integration test can simulate a subscriber requesting elements one at a time via `StepVerifier` when inspecting a source publisher:

```java
StepVerifier.create(eventService.stream(), 0)
    .thenRequest(1)
    .expectNextMatches(event -> event.sequence() == 1)
    .thenRequest(1)
    .expectNextMatches(event -> event.sequence() == 2)
    .thenCancel()
    .verify();
```

This test verifies that the source is consumed strictly according to requested demand when the publisher supports backpressure. Over HTTP responses, servers, codecs, sockets, and proxies may add buffering; therefore, do not deduce that every `request(1)` on a test publisher maps to a single network packet.

When testing slow clients, design sources whose demand or queues are observable, then check buffer bounds, cancellation, and that unbounded generation stops once the client leaves. Measure heap and queue sizes under load if the goal is confirming resource bounds.

## 11. Using Virtual Time Within Its Proper Scope

`StepVerifier.withVirtualTime` fits testing time-based operators inside a publisher, such as `delayElements`, `timeout`, or retry backoff. It does not replace real time for an HTTP server, database container, or network socket.

Use virtual time for pure publisher logic:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L)
    .verifyComplete();
```

For integration tests over real HTTP and databases, use realistic bounded timeouts, avoid `Thread.sleep`, and await outcomes via test APIs. If testing a delayed mock HTTP dependency, coordinate it with latches or appropriate synchronization rather than assuming a virtual scheduler controls an out-of-process server.

## 12. Workflow for Testing a Reactive Endpoint

You can follow this sequence for an endpoint:

1. **Prepare infrastructure:** start the database container, migrations, and mock servers for external dependencies if needed.
2. **Create input data:** use unique IDs and set up fixtures via repositories or APIs.
3. **Send HTTP request:** verify method, path, headers, content type, and body.
4. **Verify response:** verify status, headers, JSON, or stream per contract.
5. **Verify persistence:** read data back via repositories or database queries.
6. **Verify transactions and errors:** trigger a failure in one step and verify rollback or error mapping.
7. **Verify cancellation:** cancel the response stream or disconnect the request and confirm cleanup.
8. **Clean up data and shut down infrastructure:** complete cleanup publishers, stop mock servers, and let Testcontainers shut down containers.

Each test should verify one primary behavior with specific assertions. Avoid stuffing too many scenarios into one long test where failures become hard to diagnose.

## 13. Common Pitfalls

- **Mocking repositories in tests meant to verify the database.** Mocks do not check SQL, schemas, drivers, or transactions.
- **Testing only with controller binding when the HTTP server must be verified.** Use a real server with `RANDOM_PORT` if the network stack is part of the requirement.
- **Using a JDBC URL for R2DBC.** URLs and drivers must match the real connection factory.
- **Using a different schema from production.** Run matching migrations on the test database.
- **Assuming test-level transactions roll back HTTP requests.** Server requests have their own subscription and transaction contexts.
- **Using `block()` in application code to make tests easier to write.** Use `StepVerifier` to inspect publishers; blocking on a test thread should only be an intentional choice at synchronous boundaries.
- **Collecting streams with `expectBodyList` when testing streaming.** Use `returnResult` and `StepVerifier`.
- **Waiting with `Thread.sleep`.** Await publishers or use explicit synchronization primitives.
- **Failing to isolate data.** Order-dependent tests or shared cleanup can fail intermittently.
- **Checking only status codes.** Verify persistence, error bodies, media types, and side effects per contract.
- **Using virtual time for real I/O.** Virtual schedulers do not control database containers or external sockets.

## 14. Practice Exercise

A WebFlux API creates orders, fetches customer details from another HTTP service, and saves the order and line items in PostgreSQL via R2DBC. When the customer service fails, the API must return an appropriate error and leave no partial order behind.

Build an integration test suite meeting these requirements:

1. Start PostgreSQL via Testcontainers and run production migrations on the container.
2. Boot the application with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and send requests with `WebTestClient`.
3. Use a mock HTTP server for the customer service; verify outbound requests have the expected path and headers.
4. For valid requests, check status, response body, and read back the order and line items via the repository.
5. When the customer service returns 503 or times out, verify error mapping and transaction rollback.
6. Verify invalid requests return 400 without writing to the database.
7. For the event-streaming endpoint, verify media type, element order, and cancellation.
8. Use `StepVerifier` for repository and stream publishers; use virtual time only for timing logic independent of real I/O.
9. Isolate data using unique IDs and clean up after each test.
10. Confirm containers, mock servers, and test resources close when the suite finishes.

Afterward, explain which tests require a real server, which can use a mocked application context, why mocking repositories is insufficient to prove transactions and drivers work, and how to distinguish HTTP errors from persistence errors.

A reliable reactive integration test crosses the exact boundaries needing verification, awaits signals with the right tools, inspects data after commit or rollback, and always manages the lifecycle of test infrastructure.
