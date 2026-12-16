# Integrating Reactive Databases, HTTP Clients, and Message Consumers

## 1. Why Do Reactive Integration Tests Require a Different Mindset?

In a Spring WebFlux application, an endpoint may accept an HTTP request, write to PostgreSQL via R2DBC, call an external provider via `WebClient`, and process events from Kafka. Code is typically expressed with `Mono` and `Flux`, yet these publishers **do not automatically execute upon creation**.

An integration test can appear "green" while still broken if it only verifies a `Mono` was created without subscribing; or if the test calls `block()` where production forbids blocking; or if a Kafka consumer received a message yet the test commits the offset before the database transaction commits. Conversely, a well-designed test catches R2DBC mapping errors, SQL mistakes, transaction context bugs, HTTP timeouts, serialization issues, retries, and concurrency defects that mock-based unit tests miss.

This lesson belongs to the **WebFlux and Reactive** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI test suites.

The focus is three boundaries that may appear alone or combined:

1. **Reactive database:** controller/service → R2DBC repository or `DatabaseClient` → real PostgreSQL.
2. **Reactive HTTP client:** service → `WebClient` → real HTTP server/stub over sockets.
3. **Reactive message consumer:** broker → reactive consumer → service → database/HTTP side effects → acknowledgment/commit.

### Learning Objectives

After this lesson, you will be able to:

- Explain the difference between building a publisher and executing it when subscribed.
- Pick the right test scope: operators, R2DBC slice, WebFlux slice, `WebClient` contract, Kafka consumer, or full integration.
- Use JUnit Jupiter, `StepVerifier`, and `WebTestClient` to observe reactive outcomes with timeouts.
- Configure PostgreSQL Testcontainers for `r2dbc:postgresql://...` connections, avoiding JDBC vs. R2DBC confusion.
- Test reactive transactions, rollbacks, committed fixtures, and properly scoped cleanup.
- Test `WebClient` against a real HTTP stub, covering requests, responses, error mapping, and controlled retries.
- Understand message ordering, backpressure, idempotency, and offset commit timing.
- Avoid event-loop blocking, misplaced `subscribe()` calls, race-induced flakiness, and CI environment pitfalls.

## 2. Mental Model: A Reactive Pipeline Is a Description of Work

### 2.1. What Do `Mono` and `Flux` Represent?

In Project Reactor:

- `Mono<T>` represents a stream emitting **at most one item** plus a completion or error signal.
- `Flux<T>` represents a stream emitting **0 to many items** plus a completion or error signal.
- Pipelines are typically **lazy**: source operations involving I/O begin upon subscription, depending on whether the publisher is hot or cold and its specific mechanics.
- A subscriber requests item counts and receives `onNext`, `onError`, or `onComplete` per the Reactive Streams protocol.

Example:

~~~java
Mono<String> result = Mono.fromSupplier(() -> {
    System.out.println("Source invoked");
    return "ok";
}).map(String::toUpperCase);

// Pipeline constructed only: source has not been invoked yet.
~~~

Once a subscriber subscribes, the supplier executes:

~~~java
StepVerifier.create(result)
        .expectNext("OK")
        .verifyComplete();
~~~

Avoid overgeneralizing "every publisher runs only on subscribe": a hot source or work executed **before creating the `Mono`** may already have started. In tests, always identify **when side effects occur**.

### 2.2. Why Calling a Service Method Is Not Enough for Integration Testing

Wrong:

~~~java
@Test
void createsOrder() {
    Mono<Order> result = orderService.create(command);

    assertThat(result).isNotNull();  // Proves only that a Mono object exists.
}
~~~

This never forces the pipeline to run, so SQL queries, HTTP calls, or message publications may never execute.

Better:

~~~java
@Test
void createsOrder() {
    Mono<Order> result = orderService.create(command);

    StepVerifier.create(result)
            .assertNext(order ->
                    assertThat(order.status()).isEqualTo("CREATED"))
            .verifyComplete();
}
~~~

At integration boundaries, you must also **observe the real system**: query the database by ID, inspect requests on the HTTP stub, or check post-consumer state, rather than inspecting only returned Java objects.

### 2.3. Flow Across Multiple Dependencies

~~~mermaid
flowchart LR
    C[HTTP Client] --> W[WebFlux Handler]
    W --> S[Reactive Order Service]
    S --> D[R2DBC Repository / DatabaseClient]
    D --> PG[(PostgreSQL Testcontainer)]
    S --> H[WebClient]
    H --> EXT[HTTP Stub Server]
    K[(Kafka Broker)] --> MC[Reactive Message Consumer]
    MC --> S
    S --> OBS[Business state / events]
~~~

This diagram illustrates combinable boundaries. **Not every test needs to start all dependencies**: an R2DBC test does not need Kafka if the target behavior is SQL, and an HTTP client test can use a standalone stub without booting the full Spring Boot context.

## 3. Choosing Reactive Test Types by Risk

| Risk to guard against | Test scope | Minimum real components | Observation point |
| --- | --- | --- | --- |
| Wrong `map`, `flatMap`, `filter` | Reactor operator test | Publisher/operators | `StepVerifier` signal sequence |
| Wrong PostgreSQL query/mapping | R2DBC slice | R2DBC driver + PostgreSQL | Rows, constraints, transaction outcome |
| Wrong WebFlux routing/validation | `@WebFluxTest` | Handler/router, codecs, advice | `WebTestClient` status, headers, body |
| Wrong JSON/headers sent by HTTP client | HTTP client contract | `WebClient` + socket stub | Recorded request + decoded response |
| Order and outbox not atomic in reactive tx | Service integration | Service + R2DBC/PostgreSQL | State after transaction commit/rollback |
| Consumer fails decoding or DB writes | Messaging integration | Broker + consumer + DB | Offset/processing state by event ID |
| WebFlux API → service → DB | Full WebFlux integration | Reactive web app + PostgreSQL | HTTP response + DB state |
| API → HTTP client → broker/database | Full boundary test | Only relevant real dependencies | Per-seam contracts, correlation IDs |

**Scope selection rule:** start only enough dependencies for the target defect to surface and be observed. Using `Mono` does not automatically turn a test into an integration test.

### 3.1. Reactive Slices vs. Full Application

- `@DataR2dbcTest`: focuses on Spring Data R2DBC and database-related infrastructure without loading all application controllers/services.
- `@WebFluxTest`: focuses on WebFlux controllers/routes, codecs, and web test components per configuration without loading the full R2DBC/Kafka application.
- `@SpringBootTest(webEnvironment = RANDOM_PORT)`: creates a broad application context and launches a real WebFlux HTTP server when the project is configured as a reactive web application.
- `WebTestClient.bindToServer()`: sends requests over a real HTTP socket.
- `WebTestClient.bindToApplicationContext()` or slice auto-configuration: dispatches requests through in-process test infrastructure without opening a socket.

When both Spring MVC and WebFlux are on the classpath, Spring Boot may choose Servlet/MVC by default; confirm the **actual web application type** before calling a test a WebFlux integration test.

## 4. Testing Reactive Code with `StepVerifier`: Essential Checks

### 4.1. Success, Empty, Error, and Completion

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.create(Mono.just("PAID"))
        .expectNext("PAID")
        .verifyComplete();

StepVerifier.create(Mono.<String>empty())
        .verifyComplete();

StepVerifier.create(Mono.<String>error(
                new IllegalStateException("duplicate")))
        .expectError(IllegalStateException.class)
        .verify();
~~~

`expectNext` verifies the emitted value; `verifyComplete` additionally demands a successful completion signal. Inspecting only the first item without awaiting completion can miss errors emitted afterward.

### 4.2. Setting Time Limits to Prevent Hung CI

A publisher wired improperly across services or consumers may never complete. Bound verification time:

~~~java
StepVerifier.create(service.findOrder(orderId))
        .assertNext(order ->
                assertThat(order.status()).isEqualTo("CREATED"))
        .expectComplete()
        .verify(Duration.ofSeconds(10));
~~~

This is the **test verification timeout**, not a replacement for real JDBC/R2DBC, HTTP client, or Kafka consumer timeouts. Pick reasonable bounds for your CI environment rather than hiding race bugs behind huge timeouts.

### 4.3. Deliberate Backpressure Verification

With a finite `Flux`:

~~~java
Flux<Integer> values = Flux.range(1, 5);

StepVerifier.create(values, 0)
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .verifyComplete();
~~~

`initialRequest = 0` verifies the publisher emits only upon demand per Reactive Streams semantics. However, this alone does not prove real SQL drivers, HTTP clients, or Kafka brokers honor backpressure properly under load; test those I/O boundaries specifically.

### 4.4. Virtual Time: Useful, Yet No Substitute for Real Integration

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMinutes(5))
                .map(value -> "EXPIRED"))
    .thenAwait(Duration.ofMinutes(5))
    .expectNext("EXPIRED")
    .verifyComplete();
~~~

Virtual time works well for testing retry/backoff/timeout operators with controllable schedulers. It **does not run PostgreSQL, `WebClient` sockets, or Kafka brokers on a virtual clock**, and fails if the publisher is constructed before the virtual scheduler is installed or uses schedulers outside virtual-time control.

## 5. Reactive Database Integration with R2DBC

### 5.1. How R2DBC Differs from JDBC

JDBC typically uses a blocking connection/query model. R2DBC provides an API for relational databases over Reactive Streams with non-blocking protocol drivers.

| Aspect | JDBC/JPA | R2DBC |
| --- | --- | --- |
| Common APIs | `Connection`, `JdbcTemplate`, `JpaRepository` | `ConnectionFactory`, `DatabaseClient`, `ReactiveCrudRepository` |
| How results are awaited | Calls typically block threads | Publishers are subscribed; async execution |
| ORM | JPA/Hibernate entity lifecycle, lazy loading | Spring Data R2DBC mapping, not JPA ORM |
| Transaction context | Typically thread-bound via JDBC transaction manager | Attached to Reactor Context via `ReactiveTransactionManager` |
| Typical tests | AssertJ/JUnit with synchronous calls | `StepVerifier` or `WebTestClient` |
| Real database | PostgreSQL JDBC driver | PostgreSQL R2DBC driver |
| Migrations | Flyway/Liquibase usually over JDBC | Often still requires a separate JDBC datasource to run migrations |

An R2DBC test must use the **R2DBC driver/connection** to genuinely verify reactive flows. Do not slap a `Mono` return type around `JdbcTemplate` and claim I/O is non-blocking.

### 5.2. Typical Required Dependencies

In a Spring Boot project using a compatible BOM/dependency management:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-r2dbc</artifactId>
  </dependency>

  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>r2dbc-postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

These are illustrative dependencies typical of Spring Boot 3.x / Testcontainers 1.x; align artifacts and versions with your real BOM and app version. If using Flyway or Liquibase for migrations, add the PostgreSQL JDBC driver and configure a separate datasource/migration connection: never assume JDBC migration tools run over an R2DBC `ConnectionFactory`.

### 5.3. PostgreSQL Testcontainers and the R2DBC URL

`PostgreSQLContainer` starts a real PostgreSQL server in Docker. However, **`postgres.getJdbcUrl()` returns a URL prefixed with `jdbc:postgresql:`**, which cannot be passed directly as `spring.r2dbc.url`.

R2DBC expects an address formatted as:

~~~text
r2dbc:postgresql://<host>:<mapped-port>/<database-name>
~~~

JUnit + Testcontainers property registration example:

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
abstract class PostgresR2dbcBaseIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void r2dbcProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
                "r2dbc:postgresql://"
                    + POSTGRES.getHost()
                    + ":" + POSTGRES.getMappedPort(5432)
                    + "/" + POSTGRES.getDatabaseName());

        registry.add("spring.r2dbc.username", POSTGRES::getUsername);
        registry.add("spring.r2dbc.password", POSTGRES::getPassword);
    }
}
~~~

This is a **configuration pattern**. When multiple subclasses inherit from this base, consider `@Container` lifecycle vs. Spring context caching: the JUnit extension may stop the container after each class while the context remains cached. If the suite wants to reuse Spring contexts across classes, use a long-lived container (per-JVM singleton not stopped after each class) or a container managed by Spring Boot test infrastructure alongside the context lifecycle.

Never hard-code host port `5432`. `getMappedPort(5432)` returns the host port Testcontainers mapped to container port 5432.

### 5.4. Migrations Must Be Ready Before Test Queries Run

A fresh PostgreSQL container has no business tables. It needs the application's schema:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_order_id VARCHAR(120) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_key VARCHAR(120) NOT NULL,
    event_type VARCHAR(80) NOT NULL
);
~~~

Minimal schema example; in real projects run **versioned migrations** instead of letting each test create ad-hoc tables.

Note: Spring Boot can configure Flyway/Liquibase with a **separate JDBC datasource** even when the main application uses R2DBC. To test real migrations, ensure the migration tool targets the right database and completes **before** R2DBC tests start. A test executing DDL via `DatabaseClient` does not prove production migrations deploy cleanly.

## 6. Example: `@DataR2dbcTest` + Real PostgreSQL

### 6.1. When to Use the Data Slice

`@DataR2dbcTest` focuses on R2DBC auto-configuration, repositories, and database interactions. It does not start a full HTTP server or Kafka listeners.

Suppose we have a model:

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("orders")
public record OrderRow(
        @Id UUID id,
        String clientOrderId,
        String status) {
}
~~~

With Spring Data R2DBC, pay attention to column name mapping such as `client_order_id` per your project's naming strategy/converters. For different schemas, add `@Column("client_order_id")` explicitly if needed. Immutable records have constructor and ID-mapping requirements; this example assumes appropriate mapping configuration.

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Mono;

public interface OrderRepository
        extends ReactiveCrudRepository<OrderRow, UUID> {

    Mono<OrderRow> findByClientOrderId(String clientOrderId);
}
~~~

### 6.2. Testing R2DBC with `DatabaseClient` and `StepVerifier`

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.r2dbc.DataR2dbcTest;
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.test.StepVerifier;

@DataR2dbcTest
class OrderR2dbcIT extends PostgresR2dbcBaseIT {

    @Autowired DatabaseClient database;

    @Test
    void writesAndReadsOrderThroughPostgres() {
        UUID id = UUID.randomUUID();
        String businessKey = "it-" + UUID.randomUUID();

        var pipeline = database.sql("""
                    INSERT INTO orders(id, client_order_id, status)
                    VALUES (:id, :key, :status)
                    """)
                .bind("id", id)
                .bind("key", businessKey)
                .bind("status", "PENDING")
                .fetch()
                .rowsUpdated()
                .then(database.sql("""
                    SELECT status FROM orders
                    WHERE client_order_id = :key
                    """)
                        .bind("key", businessKey)
                        .map((row, metadata) ->
                                row.get("status", String.class))
                        .one());

        StepVerifier.create(pipeline)
                .expectNext("PENDING")
                .expectComplete()
                .verify(Duration.ofSeconds(10));
    }
}
~~~

**Run preconditions:** the project needs Spring Data R2DBC configuration, schema/migrations containing the `orders` table, a working Docker/Testcontainers environment, and matching package placement. `@DataR2dbcTest` may apply default database initialization/configuration depending on Spring Boot version; verify it actually uses `spring.r2dbc.url` from Testcontainers.

This snippet demonstrates real reactive SQL subscription. It tests PostgreSQL inserts and queries, yet does not prove HTTP controllers or Kafka consumers work.

### 6.3. Cleanup Issues in R2DBC Tests

Do not assume `@DataR2dbcTest` rolls back every test automatically like `@DataJpaTest`. Traditional Spring TestContext test-managed transactions rely on `PlatformTransactionManager` and thread-bound context; reactive transactions use `ReactiveTransactionManager` with Reactor Context. Therefore, **do not rely on `@Transactional` on a test method expecting all reactive publishers to auto-rollback**.

When sharing a container, clean up by `businessKey` or use isolated schemas/containers for destructive tests. You can run a cleanup publisher in `@AfterEach` subscribed cleanly from the JUnit test thread:

~~~java
@AfterEach
void cleanMyFixture() {
    if (businessKey != null) {
        StepVerifier.create(
                database.sql("""
                        DELETE FROM orders
                        WHERE client_order_id = :key
                        """)
                    .bind("key", businessKey)
                    .fetch()
                    .rowsUpdated())
            .expectNextCount(1)
            .verifyComplete();
    }
}
~~~

This is an **illustrative skeleton** assuming `businessKey` is assigned in each test. `rowsUpdated()` usually emits a count of deleted rows even when that count is 0; `expectNextCount(1)` verifies one count signal was emitted, not that exactly one row was deleted. If cleanup must guarantee deleting one row, assert the **emitted value** (e.g., `assertNext(count -> assertThat(count).isEqualTo(1L))` matching the numeric type returned by your API).

With foreign keys or outbox tables, clean up in dependency order or in a dedicated transaction. Never `TRUNCATE` shared tables while tests run in parallel.

## 7. Reactive Transactions: Commit/Rollback Tied to Subscription

### 7.1. Transaction Context Is Not Thread-Bound Like JDBC

In Spring Reactive Transaction Management:

- `R2dbcTransactionManager` implements `ReactiveTransactionManager` for R2DBC.
- Transaction state propagates through **Reactor Context** along the publisher chain.
- `TransactionalOperator` or `@Transactional` on a method **returning a reactive publisher** wraps operations in a transaction when subscribed.
- DB operations must stay within the **same reactive chain/context** to participate in the same transaction.
- A detached `subscribe()` call inside a service can escape the expected ordering and transaction.

### 7.2. Atomic Order + Outbox Example

Suppose the service must write `orders` and `outbox_events` atomically:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public class ReactiveOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final TransactionalOperator tx;

    public ReactiveOrderService(
            OrderRepository orders,
            OutboxRepository outbox,
            TransactionalOperator tx) {
        this.orders = orders;
        this.outbox = outbox;
        this.tx = tx;
    }

    public Mono<OrderRow> create(CreateOrderCommand command) {
        OrderRow order = command.toRow();

        return orders.save(order)
                .flatMap(saved ->
                        outbox.save(OutboxEvent.orderCreated(saved))
                                .thenReturn(saved))
                .as(tx::transactional);
    }
}
~~~

`OutboxRepository`, `OutboxEvent`, and `CreateOrderCommand` are hypothetical domain types; the example focuses on transaction structure. `as(tx::transactional)` applies the transaction operator to **a single reactive pipeline** rather than subscribing to each write independently.

When using `@Transactional` on a Spring-proxied reactive service:

~~~java
@Transactional
public Mono<OrderRow> create(CreateOrderCommand command) {
    return orders.save(command.toRow())
            .flatMap(saved ->
                    outbox.save(OutboxEvent.orderCreated(saved))
                            .thenReturn(saved));
}
~~~

A compatible `ReactiveTransactionManager` must exist, the method must be called through the Spring proxy, and the publisher must execute within the transactional context. Self-invoking `this.create(...)` from the same bean or assembling pipelines outside the proxy can bypass the annotation.

### 7.3. Antipattern: Separate `subscribe()` Inside a Service

Wrong:

~~~java
public Mono<OrderRow> create(CreateOrderCommand command) {
    outbox.save(OutboxEvent.from(command)).subscribe();
    return orders.save(command.toRow());
}
~~~

Here:

1. `outbox.save(...).subscribe()` starts an independent flow.
2. That flow is not chained via `flatMap` into the returned flow.
3. Callers neither await outbox completion nor observe errors from the detached subscription.
4. Any transaction operator wrapping `orders.save(...)` will not automatically cover the outbox write.
5. Tests may inspect `orders` before `outbox` finishes, creating races.

Better: **compose** with `flatMap`, `then`, `zipWhen`, or equivalent operators and subscribe only at boundaries managed by the framework/lifecycle.

### 7.4. Testing Real Rollbacks Rather Than Failure Signals Alone

A test checking only that an error was returned does not prove the database left no order behind.

Recommended flow:

~~~text
Given:
  clientOrderId = UUID, DB has no order for that ID.
  Configure a constraint/fault so the outbox write fails.
When:
  Subscribe to service.create(command).
Then:
  Publisher terminates with the expected error.
  Query PostgreSQL via an independent subscription/connection:
    orders for clientOrderId = 0
    outbox_events for aggregate key = 0
Finally:
  Clean up any auxiliary test data created by the scenario.
~~~

When a failing SQL statement puts a PostgreSQL transaction into an aborted state, wait for the transaction manager to finish rolling back before querying on an independent connection. Never continue issuing queries inside an aborted transaction.

### 7.5. Distinguishing R2DBC Transactions from Kafka Transactions

A reactive database transaction **does not automatically span** Kafka publishing or HTTP provider calls. When consistency across DB and Kafka is needed, use a transactional outbox, idempotency, and appropriate retries. Never assume wrapping `orders.save().then(kafkaSend)` in `TransactionalOperator` gives both systems a shared atomic commit.

## 8. WebFlux API Integration Tests with `WebTestClient`

### 8.1. Two Observation Modes of `WebTestClient`

`WebTestClient` can bind to a WebFlux application context/controller or send HTTP over a real socket. These represent distinct scopes:

| Usage mode | Execution path | Protects well | Does not prove |
| --- | --- | --- | --- |
| `WebTestClient.bindToController(...)` | Specified controller test setup | Controller routing/codecs/validation | Full bean wiring or production network |
| `@WebFluxTest` + `WebTestClient` | WebFlux slice context | Slice endpoints/JSON/errors/filters | Services/R2DBC/Kafka outside the slice |
| `WebTestClient.bindToApplicationContext(...)` | WebFlux context | Loaded handlers/filters/codecs | Real HTTP sockets |
| `WebTestClient.bindToServer()` | HTTP client → real host:port | Server socket, HTTP transport + running app | Prod proxy/TLS if absent from test env |

When a test must verify both the WebFlux server and PostgreSQL, choose full application context + `RANDOM_PORT` and a real R2DBC datasource.

### 8.2. Example: HTTP → WebFlux Handler → R2DBC

Suppose the application has:

- `POST /api/orders` accepting JSON `clientOrderId`, `sku`, and `quantity`.
- Controller returning `201 Created` and a body containing `clientOrderId`.
- Service persisting orders to PostgreSQL via R2DBC.
- `orders` created by migrations and an appropriate SKU reference existing.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.test.StepVerifier;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderWebFluxIT extends PostgresR2dbcBaseIT {

    @LocalServerPort int port;
    @Autowired DatabaseClient database;

    @Test
    void createsOrderOverHttpAndPersistsIt() {
        String clientOrderId = "it-" + UUID.randomUUID();

        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(10))
                .build();

        client.post()
                .uri("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {
                          "clientOrderId": "%s",
                          "sku": "BOOK-001",
                          "quantity": 2
                        }
                        """.formatted(clientOrderId))
                .exchange()
                .expectStatus().isCreated()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.clientOrderId")
                    .isEqualTo(clientOrderId);

        StepVerifier.create(database.sql("""
                    SELECT status FROM orders
                    WHERE client_order_id = :id
                    """)
                .bind("id", clientOrderId)
                .map((row, metadata) ->
                        row.get("status", String.class))
                .one())
            .expectNext("CREATED")
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
~~~

This is an **illustrative test for an application that already has the endpoint, schema, service, reactive web stack, and migrations**; it will not compile or pass standalone without those components. If database records are written asynchronously after returning `201`, use bounded polling rather than asserting immediately, and define the persistence timing contract explicitly.

### 8.3. What `WebTestClient` Actually Proves

- The test HTTP server starts and accepts socket requests.
- Request JSON decodes into the expected input type.
- The reactive handler/service completes the work required to respond.
- Response JSON encodes with expected HTTP status and headers.
- Combined with a database probe, the test's own row exists in real PostgreSQL.

Yet this test does not prove a Kafka broker received an event unless code triggers and observes Kafka. If an outbox publisher exists, test it in a dedicated scenario with a broker and correlation IDs.

### 8.4. Cleaning Up Data After API Tests

Do not rely on `@Transactional` on the test method to roll back requests processed by the server on other threads. Generate a fresh `clientOrderId` per test and clean up by ID over R2DBC after the request finishes.

If background processors make cleanup unsafe, wait for jobs to stop or finish, or allocate isolated schemas, databases, or containers. Never wipe shared tables while tests run in parallel.

## 9. Integrating `WebClient` with a Real HTTP Stub Server

### 9.1. Why Deeply Mocking `WebClient` Has Little Value

`WebClient` spans many steps: building requests, attaching headers, query params, serializing bodies, sending HTTP, receiving status codes, deserializing responses, and mapping errors. Mocking fluent interfaces like `RequestHeadersUriSpec`, `RequestHeadersSpec`, and `ResponseSpec` often tests only that your code invoked mock methods, missing:

- Wrong path or query parameter encoding.
- Wrong `Content-Type`, `Accept`, or authorization headers.
- Codecs failing to parse real JSON.
- 4xx/5xx statuses mapped to the wrong exceptions.
- Misconfigured timeouts, retries, or backoff.
- Clients accidentally sending duplicate requests on retry.

A **real-socket HTTP stub server**, such as MockWebServer or WireMock, verifies the HTTP contract without depending on a live Internet provider.

### 9.2. Example: `WebClient` + `MockWebServer`

Example using OkHttp `MockWebServer` with APIs matching your version:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ProviderWebClientIT {

    @Test
    void sendsCorrectPathAndDecodesResponse() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {"availability":"IN_STOCK"}
                            """));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var result = client.get()
                    .uri("/api/stock?sku={sku}", "BOOK-001")
                    .retrieve()
                    .bodyToMono(String.class);

            StepVerifier.create(result)
                    .expectNextMatches(body ->
                            body.contains("IN_STOCK"))
                    .verifyComplete();

            RecordedRequest sent =
                    server.takeRequest(5, TimeUnit.SECONDS);

            assertThat(sent).isNotNull();
            assertThat(sent.getMethod()).isEqualTo("GET");
            assertThat(sent.getPath())
                    .isEqualTo("/api/stock?sku=BOOK-001");
        }
    }
}
~~~

**Dependency/version note:** `MockWebServer`/`MockResponse` APIs, `try-with-resources` support, and package names depend on the OkHttp MockWebServer version. On versions without `AutoCloseable`, call `MockWebServer server = new MockWebServer(); server.start();` and `server.shutdown()` in `finally`. The snippet illustrates a real HTTP stub over loopback sockets; your project must use compatible dependencies.

Checking the body via `contains` is illustrative. In serious contract tests, deserialize into a real DTO with the real codec and assert **exact fields/schema**, rather than substring matching raw JSON.

### 9.3. Testing Provider Errors

`WebClient.retrieve()` generates error signals by default for many 4xx/5xx HTTP statuses, typically `WebClientResponseException` or a subtype. Example:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("temporary unavailable"));

Mono<String> response = client.get()
        .uri("/api/stock?sku=BOOK-001")
        .retrieve()
        .bodyToMono(String.class);

StepVerifier.create(response)
        .expectError(WebClientResponseException.ServiceUnavailable.class)
        .verify();
~~~

Assumes `server` and `client` from the previous example plus `WebClientResponseException` imported. If production code uses `onStatus` to map `503` to a domain exception, assert the **domain exception** instead of forcing the default exception.

### 9.4. Production Timeouts vs. Test Timeouts

- **Production timeout:** applied to HTTP transport/response or reactive pipelines so requests do not hang forever, e.g., Reactor Netty `responseTimeout` or `Mono.timeout` per contract.
- **Test timeout:** `StepVerifier.verify(Duration.ofSeconds(...))` keeps CI tests from hanging.
- **Stub delay:** simulates slow providers to test how real client timeout policies react.

Do not pick client timeouts based on `verify(Duration)`. Those two limits protect different layers.

### 9.5. Retries Can Duplicate Side Effects

~~~java
Mono<String> response = client.get()
        .uri("/api/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientProviderFailure));
~~~

Assumes `sku` and `isTransientProviderFailure` are defined. `retryWhen` **resubscribes** upstream; each subscription can send another HTTP request.

- For idempotent `GET` calls, retries are straightforward to design.
- For payment-creating `POST` calls, retries can trigger duplicate side effects unless the server supports idempotency keys.
- Never retry every exception: a `400` bad request must not be treated as a transient network glitch.
- Assert max retry attempts, backoff behavior, total timeout, and stub request counts.
- Tests must not mask final errors with an `onErrorResume` returning fake "success" unless the contract specifies a fallback.

## 10. Reactive Message Consumers: From Record to Database Commit

### 10.1. Defining the Boundary to Verify

Suppose Kafka delivers `PaymentCaptured(eventId, orderId)`; the consumer must:

1. Receive the message with the right key, headers, and payload.
2. Deserialize it into a domain event.
3. Run business logic and write to PostgreSQL via R2DBC.
4. Complete the **database transaction**.
5. Acknowledge/commit the Kafka offset after processing succeeds.
6. On transient failures, follow a controlled retry or dead-letter policy.

A test checking only that `handle(event)` returns `Mono.empty()` proves nothing about Kafka brokers, deserializers, partition assignment, offsets, or consumer lifecycles.

### 10.2. Ordering Matters

~~~mermaid
sequenceDiagram
    participant T as Integration Test
    participant K as Kafka Broker
    participant C as Reactive Consumer
    participant DB as PostgreSQL
    T->>DB: Create orderId=X fixture and commit
    T->>K: Publish PaymentCaptured(E, X)
    K->>C: Deliver record
    C->>DB: R2DBC update status + ledger(E)
    DB-->>C: Transaction committed
    C->>K: Acknowledge/commit offset
    T->>DB: Await state of X/E
    DB-->>T: Order PAID, ledger has E
~~~

**Note:** many Kafka clients buffer or batch acknowledgments internally, which does not mean the broker immediately durably stored the offset. When testing exact commit semantics, know whether the client is a Spring Kafka listener, Reactor Kafka, or another library, and inspect its commit configuration.

### 10.3. Reactor Kafka Example of Commit Ordering

With **Reactor Kafka** `KafkaReceiver`, record processing can be structured as:

~~~java
Flux<Void> processing = receiver.receive()
        .concatMap(record ->
                paymentService.apply(record.value())
                        .then(record.receiverOffset().commit()));
~~~

Here:

- `receiver` is a `KafkaReceiver<String, PaymentCaptured>` configured with bootstrap servers, group ID, deserializers, and topic subscription.
- `paymentService.apply(...)` returns `Mono<Void>` completing only after the business transaction finishes.
- `ReceiverOffset.commit()` returns a publisher for the commit operation, so `then(...)` executes only after `apply` succeeds.
- `concatMap` preserves processing order along received records and prevents committing ahead of processing, trading off concurrency.

**This is not a complete production consumer to copy verbatim.** Production needs error handling, retry policies, partition rebalance handling, cancellation/shutdown, and lifecycle-managed subscription ownership. A `Flux` reading Kafka normally never completes naturally; an owning bean must manage subscribe/stop lifecycles rather than scattering unmanaged `.subscribe()` calls in services or JUnit tests.

### 10.4. Error Handling Must Not Commit by Mistake

Semantically broken:

~~~java
receiver.receive()
    .flatMap(record ->
        paymentService.apply(record.value())
            .onErrorResume(error -> Mono.empty())
            .then(record.receiverOffset().commit()));
~~~

If `apply` errors and `onErrorResume` turns the error into completion, the offset still commits; the failed record risks being permanently lost.

If policy routes failures to a dead-letter topic before committing, require **evidence of successful DLT publication** before committing the offset. If policy retries, preserve errors and control consumer pause/retry/resume behavior without infinite retry loops masking poison pills.

### 10.5. Ordering, `flatMap`, and Consumer Groups

`flatMap` can process multiple records concurrently, causing completions and commits to happen out of arrival order. If two events update the same order, races can corrupt state.

- `concatMap` is simple and sequential, at the cost of throughput.
- You can serialize by partition/key or use controlled `groupBy`/concurrency when required, accounting for ordering and rebalances.
- Consumer groups and Kafka partitions govern which instance receives which record.
- Unique `eventId` values plus an idempotency ledger make consumers resilient to redelivery.
- Never equate "broker accepted" with "consumer processed" or "offset durably committed".

### 10.6. Idempotency Under Kafka Redelivery

A common pattern:

~~~text
Given:
  Order X is PENDING and committed.
  Event E is not yet in payment_ledger.
When:
  Publish PaymentCaptured(eventId=E, orderId=X) twice.
Then:
  Order X becomes PAID.
  payment_ledger has exactly one entry for E.
  Consumer finishes processing both deliveries per policy.
~~~

A database unique key on `eventId` prevents duplicate side effects when paired with transactions and proper constraint-error handling. If the test checks `ledger count = 1` immediately after the first delivery, it can pass before the second delivery is even processed. Observe processing/offset signals or use adequate synchronization to know the full scenario completed.

## 11. Organizing Kafka Consumer + R2DBC Integration Tests

### 11.1. Distinguishing Two Test Levels

**Test A — Consumer logic/persistence boundary:**

- Invoke the reactive handler directly with a valid event object.
- Use PostgreSQL R2DBC Testcontainers.
- Assert ledger/order state after transaction, error handling, and idempotency.
- Does not necessarily start Kafka.

**Test B — Broker/consumer integration:**

- Start Kafka Testcontainers + PostgreSQL Testcontainers.
- Configure the real consumer with group ID, topic, and deserializers.
- Publish a real record and wait for consumer subscription/assignment.
- Assert final PostgreSQL state and retry/commit semantics per contract.
- Clean up scoped fixtures without wiping shared topics/offsets arbitrarily.

Test A pinpoints business/R2DBC defects; Test B verifies broker-client wiring and message delivery. Both provide distinct value.

### 11.2. Commit Fixtures Before Publishing

If JUnit creates an order inside an uncommitted reactive transaction and then publishes a Kafka event, the consumer on another connection cannot see the order.

Proper sequence:

~~~text
1. Fixture subscription INSERTs order X.
2. Wait for fixture transaction COMMIT to finish.
3. Wait until consumer is subscribed / partitions assigned if needed.
4. Publish event E for order X; await producer acknowledgment.
5. Await order X reaching PAID in the database.
6. Assert payment ledger for eventId E.
7. Ensure consumer finished all related work before cleanup.
8. Clean up data scoped to the test's orderId/eventId.
~~~

Producer acknowledgment **does not replace** step 5. Use bounded polling with correlation IDs rather than `Thread.sleep(5000)` hoping the consumer finished.

### 11.3. Reactive Probes with Bounded Polling

Awaitility can re-evaluate an observation from a probe that builds a fresh publisher each poll:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        String status = orderProbe.statusOf(orderId)
                .block(Duration.ofSeconds(3));

        assertThat(status).isEqualTo("PAID");
    });
~~~

**Scope limit:** `block()` here runs on the **JUnit test thread** to bridge synchronous Awaitility with a reactive probe, never on a Reactor Netty event loop or consumer pipeline. In production reactive handlers, never call `block()`. You can also poll purely reactively via `Flux.interval(...).concatMap(...).filter(...).next().timeout(...)` if you want to avoid blocking even in test harnesses.

### 11.4. Topic, Group, and Fixture Ownership

When sharing one Kafka container across multiple tests:

| Element | Recommended isolation | Mistake to avoid |
| --- | --- | --- |
| Business event | Unique `eventId` and `orderId` | Consuming another test's events |
| Kafka key | Typically entity ID | Wrong ordering across partitions |
| Test probe consumer | Dedicated group if reading independently | Probe advancing the app listener's offset |
| Application listener | Group per app/contract under test | Changing group arbitrarily and invalidating the test |
| Topic | Dedicated topic or strong correlation key | Deleting a shared topic while other tests run |
| Postgres ledger | Unique event ID, scoped cleanup | Whole-table counts causing false passes |
| Container lifecycle | Class/JVM/context-scoped with readiness | Spring context holding connections to stopped containers |

Do not invent random consumer groups for the **application listener** if the test is meant to verify real group/rebalance behavior. Separate groups by purpose and contract, not habit.

## 12. Concurrency, Scheduling, and Event-Loop Blocking

### 12.1. `Mono` Does Not Turn Blocking Code into Non-Blocking

Wrong inside a reactive handler:

~~~java
public Mono<Order> create(CreateOrderRequest request) {
    // Blocking JDBC call executes before the Mono is even returned.
    Order saved = jdbcRepository.save(request.toOrder());
    return Mono.just(saved);
}
~~~

This can block the Reactor Netty event loop because JDBC executes synchronously before building `Mono`.

Even when wrapped:

~~~java
return Mono.fromCallable(() -> jdbcRepository.save(order));
~~~

blocking still occurs on whichever thread subscribes unless offloaded to a scheduler meant for blocking work. When forced to call legacy blocking APIs, `subscribeOn(Schedulers.boundedElastic())` can help intentionally, yet **it does not turn JDBC into R2DBC** or solve all load bottlenecks.

### 12.2. Prefer R2DBC When Non-Blocking DB I/O Is Required

With `ReactiveCrudRepository` or `DatabaseClient` + R2DBC driver, database work is modeled via Publishers. Still inspect every piece of the chain: custom JSON converters, encryption libraries, filesystem calls, or blocking remote SDKs can also stall the event loop.

### 12.3. Use BlockHound If Permitted by Project Policy

BlockHound (where compatible with JDK/framework versions) detects certain blocking operations on non-blocking threads. It is a supplementary guard, not a guarantee of catching every blocking operation. When enabling it in tests, account for classloading, runtime flags, and false positives; measure impact rather than blindly turning it on across all CI jobs.

### 12.4. Concurrency Exposes Shared Test Data Collisions

When `flatMap` consumers process events concurrently or CI runs classes in parallel:

- Never share an `orderId` or Redis key across independent scenarios.
- Never wipe entire PostgreSQL tables in `@AfterEach` while another consumer test is running.
- Never reset HTTP stub mappings while another test is sending requests.
- Never use ordered `expectNext` when the contract guarantees only set membership, not order.
- When ordering by key is required, test two events sharing a key and check final state, rather than merely counting messages.

## 13. Context Propagation and Tracing Across Reactive Chains

### 13.1. `ThreadLocal` Does Not Cross Scheduler Boundaries Automatically

In a reactive pipeline, execution can hop threads on `publishOn`, `subscribeOn`, or I/O callbacks. A correlation ID stored only in `ThreadLocal` on the HTTP request thread is not automatically present on later R2DBC or Kafka handler threads.

Reactor provides `Context` to bind metadata to subscriptions. Example:

~~~java
Mono<String> trace = Mono.deferContextual(context ->
        Mono.just(context.get("traceId")));

StepVerifier.create(
        trace.contextWrite(Context.of("traceId", "it-trace-123")))
    .expectNext("it-trace-123")
    .verifyComplete();
~~~

Requires imports for `reactor.util.context.Context`, `reactor.core.publisher.Mono`, and `reactor.test.StepVerifier`.

End-to-end tracing tests can:

1. Send a unique HTTP `X-Correlation-Id`.
2. Inspect log/trace context or headers forwarded to `WebClient`.
3. Inspect Kafka event headers when required by contract.
4. Query records/traces by correlation ID rather than scanning suite-wide logs.

Never put credentials, tokens, or sensitive PII into traces or logs just to simplify debugging.

### 13.2. Context Only Works Inside Composed Chains

If a service spawns a detached `subscribe()`, Reactor Context from the initial subscriber may not propagate as expected. Likewise, MDC bridging is a separate mechanism requiring framework/instrumentation support; do not assume every logging library integrates with Reactor Context out of the box.

## 14. Failure Paths: What Must Be Asserted?

### 14.1. Reactive Database Errors

For example, an insert violating a unique constraint:

- The publisher must emit the expected error.
- If inside a transaction, the transaction must roll back.
- A separate post-error query must observe no partial state outside contract.
- The test must not keep using a transaction already marked aborted by the database.

Avoid pinning overly specific driver exception subtypes if the app intentionally translates them into domain errors; observe at the proper abstraction boundary.

### 14.2. HTTP Provider Errors

For example, HTTP 503:

- `WebClient` maps the status properly.
- Retries are bounded and applied only to retryable faults.
- No duplicate payments occur for non-idempotent methods.
- If a fallback applies, responses/bodies match the fallback contract and logs aid diagnostics.
- The stub records the exact request count for the scenario, isolated from unrelated suite traffic.

### 14.3. Consumer Failures After Reading a Message

A consumer failing before DB commit must:

- Not acknowledge the offset as successfully processed when policy requires redelivery.
- Follow a bounded retry or dead-letter strategy.
- Avoid duplicate side effects upon redelivery.
- Emit metrics/logs/correlation sufficient to locate the message and DB state.
- Test awaits final business outcome rather than only producer acknowledgment.

### 14.4. Cancellation and Timeouts

Reactive cancellation does not necessarily undo external side effects. For instance, `Mono.timeout` may cancel the HTTP subscription while the remote server **already processed the request**. Therefore, retrying after timeouts—especially on create/payment APIs—requires idempotency keys, explicit contracts, and dedicated tests.

Similarly, a client canceling an R2DBC publisher must not be assumed to have rolled back a transaction without verifying driver/operator transaction semantics.

## 15. Readiness and CI Resources

### 15.1. "Container Started" Is Not Enough

With PostgreSQL Testcontainers, the DB must accept R2DBC connections, complete migrations, and have tables ready. With Kafka, broker metadata, topics, and consumer assignments must be ready when tests rely on delivery. With HTTP stubs, the server must be listening with mappings registered.

Never fix flakiness with fixed sleeps. Use Testcontainers wait strategies where appropriate and bounded polling for business/consumer readiness.

### 15.2. Time Limits Across Layers

| Layer | Mechanism to consider | Goal |
| --- | --- | --- |
| Container startup | Testcontainers wait/startup timeout | Detect unready infrastructure |
| Database operation | Driver/pool/query timeout per config | Prevent hung queries |
| `WebClient` transport | Connect/response timeouts | Bound I/O to providers |
| Reactive pipeline | Intentional `timeout(...)` | Business-level deadline |
| `StepVerifier` | `verify(Duration)` | Keep test JVM from hanging |
| Async consumer assertion | Bounded polling/Awaitility | Wait for final state |
| CI job | Job timeout + log artifacts | Prevent indefinitely stuck runners |

Do not set identical timeouts at every layer and hope they never collide. Outer deadlines should allow headroom for cleanup and diagnostics, and timeout failures should reveal which layer expired.

### 15.3. Containers and Spring Context Caching

Spring TestContext may keep an `ApplicationContext` across classes while the JUnit Testcontainers extension stops static `@Container` fields after each class. If a cached R2DBC `ConnectionFactory` points to a stopped PostgreSQL instance, later classes hit connection refused.

Pick one clean strategy:

- Per-JVM container outliving all contexts that use it.
- Container bean managed by Spring alongside the context lifecycle where supported.
- Explicitly scoped containers/contexts with synchronized teardown.
- Never let a dynamic property supplier yield a fresh endpoint while an older cached context keeps a connection factory built from the previous endpoint.

### 15.4. Reactive Resource Cleanup

Beyond Docker containers, tests can allocate:

- `WebClient` connection pools and Netty resources.
- Kafka receiver subscriptions and consumer threads.
- R2DBC connection pools.
- HTTP stub servers.
- Background schedulers or event processors.

Manage lifecycles via Spring or test infrastructure; never spawn unmanaged `.subscribe()` consumers per test without `Disposable`/shutdown hooks. Leaving Kafka consumers open can hang the entire test suite after assertions pass.

### 15.5. Never Depend on Ordering or "Accidentally Clean" Environments

- Generate unique `clientOrderId` and `eventId` per scenario.
- Use explicit fixture setup committed before other actors read.
- Query and clean up strictly by ID.
- Use per-owner stub mappings or dedicated stub servers.
- Never assume test A runs before test B.
- Account for Maven/Gradle forked worker JVMs and separate CI jobs.

## 16. Common Antipatterns

| Antipattern | Consequence | Improvement |
| --- | --- | --- |
| Only `assertThat(service.method()).isNotNull()` | Publisher may never run | Subscribe with `StepVerifier` and assert real side effects |
| Calling `subscribe()` in service for DB/messages | Detaches errors, ordering, transactions, context | Compose via `flatMap`/`then`; subscribe at lifecycle boundaries |
| Calling `block()` in WebFlux handlers/event loops | Blocks threads, cuts throughput, or throws at runtime | Keep chains reactive; isolate unavoidable legacy blocking on bounded schedulers |
| Passing JDBC URL to `spring.r2dbc.url` | Driver fails to connect | Build R2DBC URL from host and mapped port |
| Assuming JUnit `@Transactional` rolls back whole R2DBC chain | State persists unexpectedly | Use reactive transaction operators and ID-scoped cleanup |
| Testing DB rollback and assuming Kafka is also atomic | Two systems share no atomic commit | Outbox, idempotency, and recovery tests |
| Mocking `WebClient` fluent internals | Misses HTTP media types/headers/codecs | Use real-socket HTTP stub and inspect recorded requests |
| Retrying all 4xx and `POST` via `retryWhen` | Creates duplicate side effects | Filtered retries, caps, and idempotency |
| Waiting only for producer ACK | Consumer may not have processed yet | Poll business state or processing signals |
| Committing Kafka offset before DB commit | Drops messages if DB fails | Commit offset only after transaction succeeds |
| `onErrorResume(... -> Mono.empty())` then ACK | Hides business errors and loses records | Retry/DLT policy and conditional commit |
| Unbounded `flatMap` ignoring order/concurrency | Races and wrong commit order | Explicit concurrency/key-partitioning strategy |
| Virtual time to prove real DB/network works | Does not test real I/O | Use real Testcontainers and HTTP stubs |
| Querying entire table to assert | False pass from other tests' rows | Filter by isolated test IDs |
| `Thread.sleep` to wait for consumers | Flaky or slow | Bounded await on final state |
| Leaving reactive consumers/subscriptions open | Hung test JVM and resource leaks | Lifecycle-managed `Disposable`/receivers and teardown |
| Defaulting to `MockMvc` for WebFlux | Tests the wrong web stack | Use `WebTestClient` at the right scope |

## 17. Step-by-Step Design Process for a Reactive Integration Test

Follow these steps:

1. **Define the contract:** e.g., "`PaymentCaptured(E,X)` transitions order X to `PAID` exactly once."
2. **Map the boundary to protect:** broker → consumer → R2DBC DB; do not start unrelated HTTP providers.
3. **Prepare data:** order X must exist and be committed; event E must be unprocessed.
4. **Provision real dependencies:** Kafka + PostgreSQL Testcontainers with compatible drivers/config.
5. **Verify readiness:** PostgreSQL migrations, Kafka topics, consumer partition assignment.
6. **Trigger the event:** publish E and await producer acknowledgment as one step, not the final outcome.
7. **Observe:** poll R2DBC queries for X/E until `PAID` and ledger count = 1 within deadline.
8. **Verify failure paths:** DB failure must not commit offsets wrongly; duplicate E verifies idempotency.
9. **Clean up:** finish processing, then delete fixtures owned by X/E while leaving shared data untouched.
10. **Run in CI:** repeat runs and support parallelism with isolation; archive broker/DB logs on failure.

### 17.1. Given–When–Then Template for `WebClient`

~~~text
Given:
  HTTP stub server listening on a random port.
  Enqueue schema-valid 200 JSON response.
  Service configured with stub base URL.
When:
  Subscribe to service.fetchAvailability("BOOK-001").
Then:
  Publisher emits Availability(IN_STOCK) and completes.
  Stub received exactly one GET /api/stock?sku=BOOK-001.
  Headers/Accept/auth match contract.
Finally:
  Shut down stub server and dispose client resources owned by test.
~~~

### 17.2. Given–When–Then Template for R2DBC

~~~text
Given:
  PostgreSQL Testcontainer ready; migrations complete.
  Test-scoped clientOrderId, no matching record in DB.
When:
  Subscribe to service.createOrder(command).
Then:
  Publisher completes with expected order ID.
  Query on a fresh connection finds 1 order and 1 outbox event.
  On failure cases, zero partial commits remain.
Finally:
  Clean up test-owned records; never truncate shared tables.
~~~

## 18. Combining Layers Without Redundant Testing

An ordering feature can be split across focused checks:

| Test | Entry point | Real components | Primary assertions |
| --- | --- | --- | --- |
| `OrderRepositoryR2dbcIT` | Repository/`DatabaseClient` | PostgreSQL R2DBC | Mapping, constraints, queries |
| `OrderServiceTransactionIT` | Reactive service | R2DBC + transaction manager | Order/outbox atomicity |
| `OrderWebFluxApiIT` | HTTP socket | WebFlux + R2DBC | 201, JSON, DB state |
| `ShippingWebClientIT` | `WebClient`/service | Socket HTTP stub | Path/headers/body, error mapping |
| `PaymentHandlerR2dbcIT` | Handler(event object) | R2DBC | Idempotent DB effects |
| `PaymentConsumerKafkaIT` | Kafka broker record | Kafka consumer + R2DBC | Post-delivery state and offset policy |
| `OrderingEndToEndIT` | HTTP request | Necessary seams | Final outcome by correlation ID |

Not every test needs to span Kafka, PostgreSQL, Redis, and HTTP providers end-to-end. Testing by seam gives fast feedback, accurate boundaries, and easy fault localization.

### 18.1. What If the API Finishes Before Kafka?

If the API promises only "wrote outbox" and returns `202 Accepted`, HTTP assertions should verify acceptance and outbox persistence—**not** demand the Kafka consumer already finished within the same HTTP response unless truly contracted. A separate messaging test verifies eventual effects after event publication.

### 18.2. Do Not Confuse Backpressure with Message Broker Semantics

Reactive Streams backpressure regulates demand inside a publisher/subscriber chain. Kafka additionally has partitions, consumer offsets, polls, buffers, and commit semantics. A `thenRequest(1)` test on a `Flux` does not prove a consumer avoids message loss or duplicates during rebalances or heavy load; write dedicated broker integration tests.

## 19. Practice Exercises

### Exercise 1 — Unsubscribed Publisher

A test runs:

~~~java
Mono<Order> operation = service.createOrder(command);
assertThat(operation).isNotNull();
~~~

**Question:** why can this test pass even though PostgreSQL has no new order? Rewrite the observation point.

**Hint:** merely building the pipeline does not execute the source; use `StepVerifier` to subscribe and assert completion, then query the database by isolated ID.

### Exercise 2 — Mistaking JDBC URL for R2DBC

Configuration:

~~~java
registry.add("spring.r2dbc.url", postgres::getJdbcUrl);
~~~

**Question:** what is wrong? Fix the URL.

**Hint:** `getJdbcUrl()` returns `jdbc:postgresql://...`. R2DBC requires `r2dbc:postgresql://host:mappedPort/database` with matching username/password.

### Exercise 3 — Transaction Split by `subscribe()`

Service:

~~~java
Mono<Order> create(Command command) {
    outbox.save(event).subscribe();
    return orders.save(order).as(tx::transactional);
}
~~~

**Question:** if `outbox.save` fails, does `order` roll back? Fix it.

**Hint:** no guarantee; they are two independent subscriptions. Compose `orders.save(...).flatMap(saved -> outbox.save(...).thenReturn(saved)).as(tx::transactional)`.

### Exercise 4 — Consumer Commits at the Wrong Time

Consumer:

~~~java
receiver.receive()
    .flatMap(record ->
        record.receiverOffset().commit()
            .then(paymentService.apply(record.value())));
~~~

**Question:** what message-loss scenario can happen?

**Hint:** the offset can commit before the DB update completes; if the DB fails, the record is already treated as processed. Reverse it to process and commit business work first, then commit the offset, adding retry/DLT policies.

### Exercise 5 — `WebClient` Retries Creating Duplicates

A service calls `POST /payments` via `WebClient` with `retryWhen` on every timeout. The stub logs two identical POSTs after one attempt.

**Question:** is this always a client bug? How should you protect against it?

**Hint:** retries resubscribe and resend requests; non-idempotent operations risk duplicate payments. Use idempotency keys, retry policies, and provider-side side-effect verification.

### Exercise 6 — Using `@Transactional` on a JUnit Method

A `@DataR2dbcTest` adds `@Transactional` assuming R2DBC SQL executed by a reactive service rolls back automatically after the method.

**Question:** is that assumption reliable?

**Hint:** not by default. Test-managed transactions in Spring TestContext rely on thread-bound `PlatformTransactionManager`; reactive transactions use Reactor Context. Use `ReactiveTransactionManager`/`TransactionalOperator` for service transactions and clean up by ID.

### Exercise 7 — `StepVerifier` on an Unbounded Source

A test subscribes to `KafkaReceiver.receive()` and calls `verifyComplete()` with no termination condition.

**Question:** why does CI hang? What should be observed instead?

**Hint:** consumer streams rarely terminate naturally. Adjust lifecycle and test boundaries, using bounded business-state assertions or deliberate termination/cancellation instead of awaiting broker stream completion.

### Exercise 8 — Races Under Parallel Execution

Two Kafka tests share `eventId="PAY-001"`, query `SELECT COUNT(*) FROM payment_ledger`, and clean up with `DELETE FROM payment_ledger` across the whole table.

**Question:** which test can falsely fail or pass, and how do you fix it?

**Hint:** both interfere with each other. Generate unique event IDs, query and clean up by ownership, and never wipe whole tables when classes run in parallel.

### Exercise 9 — Green HTTP Test While Production Breaks

`@WebFluxTest` mocks `OrderService` and gets `201` with valid JSON. Production fails due to an R2DBC mapping error so orders are never saved.

**Question:** what does the current test protect and what test is missing?

**Hint:** the current test covers slice WebFlux routing/validation/JSON, not R2DBC persistence. Add a service/database IT with PostgreSQL Testcontainers or a full HTTP → R2DBC integration test.

## 20. Review Checklist for Reactive Integration Tests

- [ ] Clearly states the boundary under test: R2DBC, `WebClient`, message consumer, or full WebFlux flow.
- [ ] Actually subscribes to the reactive publisher instead of asserting a `Mono` object is non-null.
- [ ] `StepVerifier` asserts values, errors, and completion as appropriate.
- [ ] Tests specify finite timeouts instead of fixed sleeps.
- [ ] No `block()` inside code running on event loops, WebFlux handlers, or consumer paths.
- [ ] Any unavoidable legacy blocking API specifies its scheduler and resource bounds.
- [ ] PostgreSQL Testcontainers uses the proper R2DBC URL/driver, not a JDBC URL.
- [ ] Migrations/schema are ready before queries and test-generated DDL does not mask production bugs.
- [ ] Reactive transactions use `ReactiveTransactionManager`/`TransactionalOperator` or proper proxy semantics.
- [ ] No detached subscriptions escape transactions, correlation context, or error handling.
- [ ] Traditional test-managed `@Transactional` is not assumed to auto-rollback entire R2DBC chains.
- [ ] Database assertions execute after transaction completion through an appropriate observer.
- [ ] Fixtures use isolated `orderId`/`eventId` values and owner-scoped cleanup.
- [ ] `WebClient` tests use a real HTTP stub when verifying headers, paths, codecs, and statuses.
- [ ] Retry policies filter retryable errors, apply caps/backoff, and preserve idempotency.
- [ ] HTTP timeouts and test timeouts are configured at their proper layers.
- [ ] Consumers are subscribed/assigned before publishing when tests depend on message delivery.
- [ ] Kafka offsets are committed/acked per policy **after** successful business processing.
- [ ] Redelivery/idempotency tests do not pass prematurely before the second delivery is handled.
- [ ] Concurrency, ordering, and backpressure contracts are explicitly defined.
- [ ] Lifecycle hooks stop receivers, subscriptions, HTTP stubs, pools, and containers cleanly.
- [ ] Spring context cache never retains an R2DBC `ConnectionFactory` pointing to a stopped container.
- [ ] CI archives logs and correlation info to distinguish startup, subscription, transaction, HTTP, and messaging errors.
- [ ] `WebTestClient` is scoped accurately: slice, application context, or live HTTP server.
- [ ] HTTP slice tests never claim persistence or messaging was verified if those seams were bypassed.

## 21. Summary

**Reactive integration tests must prove three things: the publisher actually executed, real side effects completed, and final state is observable at the right boundary.** A `Mono` or `Flux` does not guarantee SQL, HTTP requests, or message processing ran merely because a Java method returned a publisher.

For **R2DBC**, use PostgreSQL Testcontainers, reactive connection URLs, `StepVerifier`, and proper transaction contexts to test queries, mappings, atomicity, and rollbacks. For **`WebClient`**, use real-socket HTTP stubs to verify paths, headers, codecs, timeouts, retries, and idempotency. For **message consumers**, ensure committed fixtures, consumer readiness, and completed business processing before committing offsets per policy; verify final state by event ID rather than producer acks alone.

Structuring tests by the real boundaries they protect, isolating fixtures, controlling subscription and resource lifecycles, bounding waits/polls, and collecting CI diagnostics yield WebFlux/reactive integration test suites that are both fast and trustworthy.
