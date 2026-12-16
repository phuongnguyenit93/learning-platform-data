# In-Process Integration and Over-the-Network Integration

## 1. Why Distinguish Between the Two Integration Styles?

In *integration testing*, what needs verification is not only whether a function returns the right value, but whether **components actually collaborate properly**: an API forwards a request to a service, the service runs business logic and persists data, or the application calls external services or produces/consumes messages. Two common ways to structure these tests are:

- **In-process integration:** the components under test run within the same application process; the test calls Java methods directly or uses a framework-level request simulation mechanism.
- **Over-the-network integration:** at least one boundary between components is crossed over a real network connection, such as HTTP over TCP, gRPC, a PostgreSQL connection, or broker communication.

This distinction matters for the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: we need to pick the right test level to evaluate interactions across **APIs, services, databases, messaging, and external dependencies**, while still building a JUnit/Spring TestContext/Testcontainers suite that stays stable on CI.

After this lesson, learners will be able to:

1. Identify process boundaries, network boundaries, and the classes of bugs each test level can catch.
2. Distinguish direct Spring bean calls, `MockMvc`, and HTTP calls to a server running on a real port.
3. Write integration tests against a real database using Testcontainers, using fixtures and transactions appropriately.
4. Choose how to test APIs, external services, and messaging based on risk; handle data isolation and asynchrony.
5. Design a test suite that runs repeatably on developer machines and CI.

## 2. Where Do Integration Boundaries Lie?

A system often has multiple boundaries at once:

```mermaid
flowchart LR
    T["JUnit test"] -->|"Direct Java call"| S["OrderService"]
    S -->|"Direct bean call"| R["OrderRepository"]
    R -->|"JDBC over TCP"| DB[("PostgreSQL Testcontainer")]
    H["HTTP client in test"] -->|"HTTP to random port"| A["Spring Boot HTTP server"]
    A -->|"Spring MVC / DI"| S
    S -->|"HTTP or messaging over network"| E["External service / broker"]
```

In the diagram above, `OrderService` and `OrderRepository` may run in the same JVM, yet accessing PostgreSQL via JDBC still crosses a network connection. Similarly, an HTTP client and server running on the same machine, in the same JVM, or on the same host still traverse the **network protocol** if the client connects to a real TCP port. Therefore, "in-process test" does not mean "zero network connections"; the phrase describes the **primary boundary of the components under test**.

Let us further distinguish three easily confused concepts:

| Execution Mode | Call Path | Tests Real TCP/HTTP? | Strengths and Limitations |
|---|---|---|---|
| Direct Spring bean invocation | Test → service → repository | Not on test → service call; repository may still connect to DB over TCP | Fast, easy to pinpoint business and persistence bugs; does not test routing or HTTP serialization. |
| `MockMvc` with Spring MVC | Test → `DispatcherServlet` simulated request → controller → service | Does not open a real HTTP socket | Checks routing, filters, validation, JSON, and HTTP status inside MVC; does not catch socket, proxy, or server network config issues. |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | HTTP client → socket → embedded server → controller → service | Yes, typically HTTP on `localhost` | Tests the full HTTP path at the application level; slower and requires managing ports, resources, and state. |
| Two services or service and broker running independently | Client → network → service/broker → receiving component | Yes | Exposes protocol issues, network configuration, timeouts, and asynchrony; higher operational cost. |

Integration breadth and network usage are **two separate axes**. A test running only a service and repository against real PostgreSQL has a narrow business scope yet still relies on a network connection to the DB. A `MockMvc` test can traverse many application layers without testing an HTTP socket. Never use "integration test" as a label that replaces describing the actual boundary.

## 3. In-Process Integration Testing

### 3.1. Purpose and Observation Points

A typical scenario is `OrderService` using `OrderRepository` to save an order. The test starts the Spring `ApplicationContext`, injects real beans, and calls the service directly. Aspects that can be verified include:

- Whether Spring Dependency Injection and bean configuration work properly.
- Whether the service coordinates the repository and applies transactions per rules.
- Whether entity mappings, queries, constraints, and migrations are compatible with the real database.
- When data is invalid, whether the transaction rolls back without leaving partial state.

This level is suitable when the primary risk lies in collaboration between classes or data structures, and HTTP transport is not the target of the test. If you only mock the repository and assert that the service called `save()`, the test only proves interaction with a mock; it does not prove that SQL statements, mappings, or constraints actually run.

### 3.2. JUnit 5 + Spring TestContext + PostgreSQL Testcontainers Example

Suppose a Spring Boot application has `OrderService.createOrder(requestId, sku, quantity)`, an `Order` entity, and `OrderRepository`. We want to prove that the service creates a real PostgreSQL record. The example below illustrates **an integration test with the application's schema/migrations**; adjust class and field names to match your project.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class OrderServiceIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;
    @Autowired EntityManager entityManager;

    @Test
    @Transactional
    void createOrder_shouldPersistToDatabase() {
        String requestId = "it-" + UUID.randomUUID();

        Order created = orderService.createOrder(requestId, "SKU-42", 2);
        entityManager.flush();
        entityManager.clear(); // Re-read from DB instead of cached entity.

        Order stored = orderRepository.findById(created.getId())
            .orElseThrow();
        assertThat(stored.getRequestId()).isEqualTo(requestId);
        assertThat(stored.getQuantity()).isEqualTo(2);
    }
}
```

**Key points in the code:**

1. `@SpringBootTest` loads the Spring context with real beans. `@Autowired` uses the application's `OrderService`, `OrderRepository`, and `EntityManager`.
2. `@Testcontainers` and `@Container` start PostgreSQL in a container; `@DynamicPropertySource` binds the datasource to the real port allocated by Testcontainers.
3. `flush()` pushes SQL to the DB and `clear()` clears the first-level persistence context so `findById()` re-reads data instead of returning the already-managed entity.
4. With synchronous calls on the same thread and default `REQUIRED` propagation, `@Transactional` on the test usually rolls back DB changes when the test ends. This rule **does not apply** to transactions opened on another thread, process, or connection; `REQUIRES_NEW` can also commit independently.
5. The test assumes migration configuration (e.g., Flyway or Liquibase) and the application schema run in the test environment. When using `@DataJpaTest`, check the auto-replace database setting to avoid accidentally testing H2 instead of PostgreSQL.

You can narrow the context with `@DataJpaTest` when only JPA is needed, or use `@SpringBootTest` when logic spans multiple beans. The selection rule is **load enough real components to test the interaction of interest**, rather than always loading the entire system.

### 3.3. Using MockMvc to Verify the API Contract Without Sockets Yet

For Spring MVC applications, `MockMvc` executes the request chain through `DispatcherServlet` inside the test process, useful for checking:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerIntegrationTest {
    @Autowired MockMvc mvc;

    @Test
    void createOrder_returns201AndValidJson() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-order-001","sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.requestId").value("it-order-001"));
    }
}
```

This snippet assumes the controller returns HTTP 201 and the response includes `requestId`. In a real project, allocate isolated data per test (for example using UUIDs) and configure appropriate cleanup. `@WebMvcTest` is a narrower choice for the web layer that usually mocks services; it does not prove that the service and database collaborate properly. `MockMvc` can test Spring MVC mappings, validation, filters, and JSON, yet does not prove port binding, TCP socket opening, or proxy/TLS handling.

## 4. Over-the-Network Integration Testing

### 4.1. What Can Break at the Network Boundary

When calls cross a network, the program must serialize/deserialize data over a protocol and face failures that direct Java call tests rarely reveal:

- **Connectivity:** DNS, host/port addressing, server not ready, connection resets, and timeouts.
- **Protocol:** HTTP method, path, status, headers, content type, JSON serialization, schema version, or gRPC contract.
- **Security:** tokens, cookies, TLS, authorization, and headers forwarded through proxies.
- **Distributed behavior:** retries, duplicate requests, idempotency, event ordering, latency, and asynchronous processing.
- **Operations:** environment configuration, resource limits, health checks, container/broker lifecycle, and parallel CI execution issues.

Not every over-the-network test needs to call the public Internet. For CI, prefer controllable dependencies: the application running on a random port, PostgreSQL/Kafka/RabbitMQ in Testcontainers, or a locally running HTTP stub server. Tests calling real partner services belong more appropriately in sandbox environments or dedicated smoke checks because data and availability lie outside the test suite's control.

### 4.2. Example Calling an API Over a Real HTTP Port

To verify that the API is served by a real HTTP server, Spring Boot can open a random port during testing. The example below assumes `POST /api/orders` returns `201 Created` and `GET /api/orders/{id}` returns the created order.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @Autowired TestRestTemplate http;

    @Test
    void createAndReadOrder_overRealHttp() {
        String requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        ResponseEntity<OrderResponse> created =
            http.postForEntity("/api/orders", request, OrderResponse.class);

        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(created.getBody()).isNotNull();

        ResponseEntity<OrderResponse> loaded = http.getForEntity(
            "/api/orders/{id}",
            OrderResponse.class,
            created.getBody().id()
        );

        assertThat(loaded.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(loaded.getBody()).isNotNull();
        assertThat(loaded.getBody().requestId()).isEqualTo(requestId);
    }

    record CreateOrderRequest(String requestId, String sku, int quantity) {}
    record OrderResponse(Long id, String requestId, String sku, int quantity) {}
}
```

`TestRestTemplate` is provided by Spring Boot for `RANDOM_PORT` tests and automatically targets the server's base URL. The HTTP client serializes the request to JSON, sends it over TCP, the server decodes the request, invokes the controller/service, and returns the response over the socket. That is the slice of the path that calling the service directly or using `MockMvc` cannot verify.

**Note on repeatability:** if the application needs a DB, connect PostgreSQL Testcontainers using `@DynamicPropertySource` as shown in section 3.2 (or a shared configuration fixture). Do not share fixed data across runs; clean up created records after the test with an appropriate delete statement or fixture mechanism. Placing `@Transactional` on an HTTP test **does not roll back** the request's transaction: the test client and HTTP server run on different threads. If the endpoint requires authentication, the test must send a real token/header per test configuration and also check the rejection case.

### 4.3. When the Application Calls an External HTTP Service

Suppose `OrderService` calls a shipping service to fetch shipping rates. Two sides of the HTTP client must be tested: the request the application actually sends and how it reacts to responses. An HTTP stub server such as WireMock or MockWebServer running on a local port enables controlled scenarios:

1. Start the stub server on a random port; pass the base URL into Spring client configuration **before the context creates the client**.
2. Configure `POST /shipping/quote` to return HTTP 200 and valid JSON; trigger order creation in the application.
3. Verify the stub received the right method, path, headers, and body (item code, address, correlation ID); verify the shipping fee is recorded on the order.
4. Repeat with HTTP 400/500, responses missing fields, dropped connections, or responses slower than the timeout; verify errors translate to business outcomes and retries follow policy.
5. If retries exist, verify call counts and idempotency so unintended duplicate side effects are avoided.

HTTP stubs test **the protocol and how the application uses the client over the network**, yet do not prove that the real partner system behaves properly. Add contract tests to check schema compatibility between provider/consumer, plus a small number of sandbox smoke tests if needed.

### 4.4. Messaging or Event-Driven Integration

Kafka/RabbitMQ integration differs from synchronous HTTP: the producer sends a message and the consumer processes it later. Tests should use a real broker via Testcontainers when risks lie in serialization, topic/routing keys, acknowledgements, consumer groups, or retries. Recommended workflow:

- Create an isolated topic/queue and consumer group; load DB fixtures before emitting messages.
- Send a message with a distinct `eventId`; verify payload fields, headers, routing, and final outcome in the DB or output topic.
- Wait on an **observable condition** instead of `Thread.sleep(...)`. For example, using Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(orderRepository.findByEventId(eventId)).isPresent()
    );
```

- Test duplicate messages (idempotent handling), transient failures and retry/backoff, and unprocessable messages routed to a dead-letter queue (if the architecture has a DLQ).
- Set sensible wait limits and provide traceable logs on timeout; do not assume strict global ordering if the broker/consumer allows parallel processing.

The Awaitility example needs corresponding imports and assumes the repository has `findByEventId`; this snippet illustrates the strategy for awaiting asynchronous processing results.

## 5. Choosing the Test Style by Target Risk

| Question to Answer | Preferred Testing Approach | Rationale |
|---|---|---|
| Does the service write data with the right column types, constraints, and transactions? | Service + real repository + PostgreSQL Testcontainers | Gives real SQL/schema without an HTTP round trip. |
| Is an invalid JSON request rejected by validation with HTTP 400? | `MockMvc` or HTTP `RANDOM_PORT` | Tests mapping, validation, and response contract. |
| Does the server accept requests over an HTTP socket with real headers/tokens? | `RANDOM_PORT` + HTTP client | Tests transport and server configuration. |
| Does the client send proper requests and handle timeouts/5xx? | Application + local HTTP stub server | Controls failure scenarios at the outbound HTTP boundary. |
| Do producer/consumer interact properly with the broker? | Testcontainers broker + publish/consume test | Exercises real protocol, serializer, subscription, and acknowledgement. |
| Do multiple deployed services coordinate properly in a production-like environment? | Integration/staging environment test, containerized services | Additionally checks cross-service config; higher cost and variability. |

**Rule of thumb:** start with the smallest test that proves the risk you need to guard; add some over-the-network tests for boundaries with real value. Running every scenario through the entire system typically makes tests slow, hard to root-cause, and sensitive to infrastructure failures.

## 6. Fixtures, Transactions, and Data Isolation

Integration tests become flaky when they depend on shared data. A good test suite explicitly defines **inputs, expected state, cleanup, and resource ownership**.

| Concern | How to Handle | What to Avoid |
|---|---|---|
| Creating input data | Fixtures/builders creating minimal orders, users, and inventory; distinct identifiers via UUID | Relying on pre-existing manual records or test execution order. |
| Same-thread transactions | Use `@Transactional` rollback if the service joins the test transaction | Assuming rollback covers `REQUIRES_NEW`, async threads, or an HTTP server. |
| Over-the-network transactions | Delete records via test admin API/controlled SQL cleanup, or use separate schemas/databases | Putting `@Transactional` on an HTTP test and assuming the DB is clean. |
| Parallel execution | Dedicated schema/container/topic/consumer group per suite, or lock contended resources | Sharing primary keys, topics, and consumer groups causing cross-test data reads. |
| Contexts and containers | Reuse Spring context and containers within sensible scopes; reset state per test | Putting `@DirtiesContext` on every test, inflating startup time. |
| Time and asynchrony | Mocked clock in pure logic where suitable, Awaitility with deadlines for consumers | Fixed `sleep` or asserting outcomes before the consumer finishes. |
| Exceptions and network errors | Fixtures producing controlled 4xx/5xx/timeouts, finite max retries | Calling public third-party services throughout the whole pipeline. |

**Three crucial transaction cases:**

1. **Test calls a synchronous service on the same thread:** Spring TestContext opens a test transaction, the service uses `REQUIRED` propagation; end-of-test rollback generally cleans up data.
2. **Test calls an HTTP server running on a real port:** the controller handles the request on a server thread and the server's transaction is independent of the client; explicit cleanup is required.
3. **Test emits an event and a consumer processes it on another thread:** the consumer's transaction is independent of the test transaction; assert only once data is committed and observed by the consumer, then clean up both DB and broker state if needed.

When testing real commit behavior, default rollback can hide bugs that happen only at commit time, such as deferred constraints or triggers. In those cases, let the transaction genuinely complete and clean up via a separate mechanism; also avoid false passes caused by objects still residing in the first-level cache.

## 7. Running Reliably on CI

A trustworthy test must yield the same outcome when run standalone, across the full suite, and repeatedly. Practical checklist:

1. **Dependencies ready:** the CI runner has Docker/Testcontainers or provisioned test services; containers start and become ready via health/wait strategies before the test sends requests.
2. **Dynamic configuration:** use random ports and addresses supplied by containers; do not hardcode `localhost:5432`, unless the environment truly guarantees that port.
3. **Production-aligned schema:** run real migrations, load minimal seeds; avoid substituting H2 for the production DB when checking SQL, transactions, or PostgreSQL-specific types.
4. **Bounded timing:** configure connection timeouts, read timeouts, test timeouts, and Awaitility deadlines; log causes to distinguish failed connections from failed assertions.
5. **Independent data:** tests do not depend on execution order; clean up even on failure paths, isolate data if running in parallel.
6. **Sensible resources:** cap container/context counts, decide which fast tests run on pull requests and which heavier multi-service tests run at appropriate stages.
7. **Diagnosability:** retain assertion messages, redacted requests/responses, container logs, and event IDs/correlation IDs on failure.

A common failure pattern is tests over the network failing repeatedly in CI while passing locally because the app, DB, or broker was not yet ready. The fix is real readiness checks and bounded condition waits, not extending `sleep` arbitrarily. Another bug is two tests sharing the same data/consumer group; raising timeouts will not fix that contention.

## 8. Practice Exercise: Testing the Order Placement Flow

**Context:** API `POST /api/orders` accepts `requestId`, `sku`, `quantity`; `OrderService` checks inventory, saves the order in PostgreSQL, calls an HTTP shipping provider to calculate fees, and publishes an `OrderCreated` event to the broker. A consumer updates the `order_projection` table.

Design a three-layer test suite:

**A. In-process**

- Call `OrderService` with real `OrderRepository` and PostgreSQL Testcontainers. Assert the full order is persisted, the unique `requestId` constraint works, and rollback leaves no order if business logic fails.
- Use `MockMvc` to send JSON missing `sku`; assert HTTP 400 and a consistently structured error body. On the happy path, verify serialization and HTTP 201.

**B. Over HTTP**

- Use `RANDOM_PORT` to send `POST` then `GET` with the same order ID; check HTTP status, JSON response, and real DB persistence.
- Use an HTTP stub server for the shipping provider, verify outbound requests; simulate timeouts and HTTP 503, verifying retries and behavior when the provider is unavailable.

**C. Over messaging**

- Use a broker Testcontainer, create an order with a distinct `eventId`; await `order_projection` appearing with Awaitility.
- Publish the same `eventId` twice; assert the consumer is idempotent and does not create two projections. Clean up database and broker resources after the test.

For each scenario, write out **Given** (fixtures and initial state), **When** (action across the target boundary), **Then** (observable outcomes in DB/API/broker), and **Cleanup** (precise teardown of created resources). When a test fails, identify the boundary: business bean, DB mapping, HTTP transport, outbound client, or messaging.

## 9. Knowledge Self-Check

1. Is a test calling `OrderService` directly while using PostgreSQL Testcontainers considered network-free? **No:** the service call is in-process, yet JDBC connects to the database over the network.
2. Does `MockMvc` completely replace `RANDOM_PORT`? **No:** `MockMvc` does not open a real HTTP socket; `RANDOM_PORT` is needed when verifying transport and a listening server.
3. Why does `@Transactional` not guarantee data cleanup after a test calling an HTTP API? **Because** the HTTP handler thread has a transaction independent of the test thread's transaction.
4. Why should consumer tests use Awaitility instead of `Thread.sleep(2000)`? **Because** asynchronous processing has variable latency; condition-based waiting lets the test finish as soon as state is reached and fails promptly at the deadline.
5. When should an HTTP stub be used instead of calling a real partner API? **When** you need control over responses, network errors, and repeatability in CI; reserve real partner environment checks for an appropriate smoke test set.

**Conclusion:** An effective integration testing strategy clearly articulates **which real components are connected, which boundaries are crossed, and which outcomes are observed**. Combining in-process tests for logic/persistence with over-the-network tests for HTTP, databases, brokers, and external dependencies builds higher confidence, provided fixtures, transactions, data isolation, and CI are designed consistently.
