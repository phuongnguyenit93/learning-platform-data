# Integration Boundaries in a Reactive Pipeline

> **Chapter:** WebFlux and Reactive  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies. The lesson uses Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build reliable test suites in CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Map the **integration boundaries** in a WebFlux flow: HTTP request, controller, Reactor publisher, service, R2DBC/database, WebClient, and broker/consumer.
2. Explain the difference between **creating a publisher**, **subscribing**, **emitting data**, **completing**, **emitting an error**, and **canceling a subscription**; avoid equating a method call with a side effect having occurred.
3. Choose the right tool: `StepVerifier` for publisher signals, `WebTestClient` for the HTTP boundary, and database/broker probes to prove that side effects were committed or processed.
4. Use Spring TestContext with PostgreSQL Testcontainers/R2DBC, per-test keyed fixtures, and reactive transactions to test an API → service → database flow.
5. Recognize the risks of using `block()`, `subscribe()`, `onErrorResume`, `retryWhen`, `flatMap`, or imperative-style transactions inside a reactive pipeline.
6. Design tests for timeouts, cancellation, backpressure, event messaging, and idempotency with clear completion conditions in CI.

## 2. Why Does WebFlux Require a Different View of Boundaries?

In imperative code, when calling `repository.save(order)`, the reader usually expects the method to execute while the call is running. In reactive code, a service may return:

~~~java
Mono<OrderReceipt> pending = orderService.create(request);
~~~

This call **may only create a description of work**. With a typical *cold publisher* in Reactor/R2DBC/WebClient, actual I/O starts when a subscriber subscribes. `Mono` represents at most one value or a completion/error signal; `Flux` represents multiple values, completion, or an error. Therefore, a test that merely calls `orderService.create(...)` without subscribing can PASS even if it never inserts an order.

~~~mermaid
flowchart LR
    H[HTTP client] --> WC[WebFlux controller]
    WC --> P["Mono / Flux pipeline"]
    P --> S[Reactive service]
    S --> RD[R2DBC repository / DatabaseClient]
    RD --> DB[(PostgreSQL)]
    S --> W[WebClient]
    W --> X[HTTP dependency / stub]
    S --> OB[(Transactional outbox)]
    OB --> MB[(Broker)]
    MB --> C[Reactive consumer]
    C --> D[(Downstream state)]
~~~

When reading this diagram, you should explicitly state **which dependencies are real and which are stubs**, which operations belong to the same transaction, and which signals are sufficient for a test to assert success.

### 2.1. One Call Can Have Multiple Observation Points

| Point in pipeline | What is known | What **cannot** yet be concluded |
|---|---|---|
| Service returns `Mono` | The publisher has been constructed | Not certain DB/HTTP was called |
| Subscriber starts | The pipeline has been requested to execute | Not certain all side effects succeeded |
| `onNext` emits `OrderReceipt` | Data was emitted to the subscriber | Under some designs, the transaction may still be completing |
| `onComplete` from transaction-wrapped publisher | The flow reported successful completion | Does not prove a downstream Kafka consumer has processed it |
| `onError` | The pipeline reported an error | Side effects already committed in dependencies outside the transaction may still remain |
| `cancel` | The subscriber stopped requesting / abandoned the result | Does not by itself prove all side effects were rolled back |
| HTTP `201` | WebFlux sent a response per handler/error mapping | Does not prove another system received the event if asynchronous |

**Rule:** choose checkpoints based on the **system's contract**, not merely on the Reactor signal type.

### 2.2. An Integration Boundary Is Not the Same as a Java Class Boundary

An integration test may verify:

- WebFlux HTTP codecs, validation, routes, handlers, and exception mapping.
- Reactive service + PostgreSQL over R2DBC, including real constraints, transactions, and queries.
- WebClient + HTTP provider stub at the network boundary.
- Publisher → Kafka → consumer → downstream database, if a real broker is started.

Conversely, a `StepVerifier` running `Flux.just(1, 2, 3)` is not an integration test, even though it uses Reactor. The test level is determined by **which real components interact**, not by the presence of reactive APIs in the test.

## 3. Fundamentals of Signals and Subscriptions

### 3.1. Cold Publishers and Re-executed Side Effects

~~~java
Mono<Long> count = databaseClient.sql(
        "select count(*) as n from orders")
    .map((row, meta) -> row.get("n", Long.class))
    .one();

// Only builds the publisher; no SQL statement runs yet if the publisher is cold.

StepVerifier.create(count)
    .expectNextCount(1)
    .verifyComplete(); // One subscription, SQL is executed.
~~~

If a test subscribes a second time to the same cold publisher, the SQL may run again. For write operations, **two subscriptions can cause two side effects**, unless the system protects against it with idempotency or the publisher was intentionally designed/cached.

~~~java
Mono<OrderReceipt> command = orderService.create(request);

// Two subscribers may cause two executions of the business operation.
StepVerifier.create(command).expectNextCount(1).verifyComplete();
StepVerifier.create(command).expectNextCount(1).verifyComplete();
~~~

The snippet above is a **warning**, not a recommended test. Exact behavior depends on how the publisher uses `defer`, `cache`, a hot source, or shared subscriptions. Do not arbitrarily add `.cache()` to a command publisher to "fix duplicates": caching has its own lifecycle, error caching, and state-sharing semantics, and does not replace database/API idempotency.

### 3.2. Operator Ordering and Concurrency

| Operator | Key meaning in an integration pipeline | Risk to verify |
|---|---|---|
| `map` | Synchronous value transformation | Does not subscribe to or await new I/O |
| `flatMap` | Connects async publishers, may run multiple branches concurrently | Emission order may differ from input order |
| `concatMap` | Processes each inner publisher sequentially | Less parallelism; usually easier to preserve order when that is the contract |
| `then` | Waits for upstream completion, discards value, moves to next step | If upstream errors, downstream usually does not run |
| `Mono.when` | Waits for multiple publishers to complete, may subscribe concurrently | Does not guarantee parent/child insert order for FKs |
| `onErrorResume` | Turns an error signal into an alternative publisher | Can cause a transaction to commit if the error is handled in the wrong place |
| `retryWhen` | Resubscribes per policy on error | Can repeat an HTTP POST/DB write that has side effects |
| `timeout` | Emits an error when waiting too long | Does not guarantee already-executed external work is reverted |
| `publishOn` / `subscribeOn` | Schedules execution on a scheduler | Does not automatically propagate imperative thread-local transactions |

For relational data, **do not** use `Mono.when(insertCustomer, insertOrder)` if `order` has a foreign key to `customer` and requires `customer` to exist first. Chain them sequentially:

~~~java
Mono<Void> setup = insertCustomer(customerId)
    .then(insertOrder(orderId, customerId))
    .then(insertOrderItem(itemId, orderId))
    .then();
~~~

The insert functions here are **illustrative helpers** returning `Mono<?>`; the example highlights that `then` expresses before–after dependency, whereas `Mono.when` is used when independent tasks can run concurrently.

### 3.3. Backpressure and Cancellation

With `Flux`, a subscriber can request items on demand (*backpressure*) and can cancel. This matters for streaming APIs or message consumers: a test that only inspects the first three items via `take(3)` can **cancel the subscription before the publisher completes**.

Do not conclude "the entire stream was read", "the consumer processed all messages", or "the transaction committed" when the test stops early on purpose. For finite streams, define an `onComplete` condition; for infinite streams, explicitly describe the observation window, item count, and cancellation handling.

## 4. Defining the Boundaries to Verify

| Boundary | Execution path | Tool | Required oracle |
|---|---|---|---|
| Pure pipeline | Reactor operators, no I/O | `StepVerifier` | `onNext`, `onComplete`, `onError`, request/cancel |
| Service → PostgreSQL | Reactive service, R2DBC | `StepVerifier` + SQL probe | Committed rows, rollback, constraints |
| HTTP → WebFlux → service | Route, JSON codec, validation, service | `WebTestClient` | HTTP status/body/headers and side effects |
| WebClient → provider | HTTP client and external dependency | Real HTTP stub/server | Request, headers, timeout, response mapping |
| API → DB → outbox | WebFlux, reactive transaction, R2DBC | HTTP test + SQL probe | Order/outbox commit together or roll back together |
| Broker → consumer → DB | Kafka/RabbitMQ and handler | Testcontainers broker + DB probe | Event ID, offset/correlation, and final effect |
| Multi-service | HTTP/broker across multiple processes | Separate integration/E2E | Cross-service state per contract |

A test does not need to run every dependency at once. Choose the **smallest boundary that still includes enough real interaction** to catch the target defect, and explicitly note which parts are intentionally stubbed or disabled.

## 5. Running Example: Reactive Order Creation

### 5.1. Illustrative Contract

Suppose a Spring Boot WebFlux application handles:

1. Client sends `POST /orders` with `requestKey`, `sku`, and `quantity`.
2. The handler calls a reactive service; the service uses R2DBC PostgreSQL to decrement inventory **only when sufficient stock remains**, creates the order, and writes `OrderCreated` to the outbox within the same **reactive transaction**.
3. On success, the API returns `201` with `orderId` and `status = PENDING_PAYMENT`.
4. If stock is insufficient, the API returns `409` with code `INSUFFICIENT_STOCK`; the database has no new order or outbox row.
5. A worker may publish the outbox to Kafka after commit, but this is **out of scope for the API–DB test**; the test profile only disables the worker if the application genuinely supports the corresponding property.

PostgreSQL schema created by the application's migrations:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    event_key varchar(120) not null unique
);
~~~

This is a **hypothetical schema and contract for the lesson**, not a description of existing code in a repository. Migrations, controllers, services, and configuration must be implemented accordingly before running the test snippets.

### 5.2. Commit and Publish Boundaries

~~~mermaid
sequenceDiagram
    participant H as HTTP client
    participant C as WebFlux controller
    participant S as OrderService
    participant T as Reactive transaction
    participant DB as PostgreSQL
    participant K as Kafka publisher
    H->>C: POST /orders
    C->>S: create(...) -> Mono
    Note over C,S: Controller/WebFlux subscribes to pipeline
    S->>T: Open reactive transaction on subscribe
    T->>DB: Conditional UPDATE inventory
    T->>DB: INSERT orders
    T->>DB: INSERT outbox
    T->>DB: COMMIT
    T-->>C: OrderReceipt / completion
    C-->>H: HTTP 201
    DB-->>K: Outbox can be read after commit
    Note over K: No guarantee broker received it from HTTP 201
~~~

Depending on the architecture, `onNext` may appear before the transaction wrapper finishes committing; what must be verified in the oracle is that **the publisher returned by the service/controller completed successfully** and an independent query observes the committed data. Do not merely see an `OrderReceipt` object in memory and conclude the database transaction has completed.

## 6. Writing Reactive Transactions at the Right Boundary

### 6.1. Do Not Unknowingly Mix Imperative Transactions with R2DBC

With Spring R2DBC, transactions are coordinated by `ReactiveTransactionManager` and transaction state is propagated via **Reactor Context**, rather than relying solely on `ThreadLocal` as in imperative JDBC. Therefore:

- `DataSourceTransactionManager` for JDBC does not automatically manage transactions on an R2DBC `ConnectionFactory`.
- `TransactionTemplate` is an imperative API; for reactive pipelines, `TransactionalOperator` or `@Transactional` backed by a reactive transaction manager is typically used.
- Calling `block()` in the middle of a pipeline on an event loop can throw errors and defeats non-blocking behavior.
- Calling `subscribe()` manually inside a service can create a detached subscription outside the coordinated pipeline/transaction.

### 6.2. Configuring `TransactionalOperator`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
class ReactiveTransactionConfig {

    @Bean
    TransactionalOperator orderTransaction(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
~~~

This example assumes Spring Boot already provides an appropriate `R2dbcTransactionManager`/`ReactiveTransactionManager` for the application's `ConnectionFactory`. If multiple connection factories or transaction managers exist, select the appropriate bean for the scope.

### 6.3. Service Chaining Operations Within the Same Transaction

~~~java
import java.util.UUID;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrderService {
    private final DatabaseClient db;
    private final TransactionalOperator tx;

    public ReactiveOrderService(
            DatabaseClient db, TransactionalOperator tx) {
        this.db = db;
        this.tx = tx;
    }

    public Mono<OrderReceipt> create(
            String requestKey, String sku, int quantity) {
        // defer: each subscription generates its own IDs and operation chain.
        return Mono.defer(() -> {
            UUID orderId = UUID.randomUUID();
            UUID eventId = UUID.randomUUID();

            return db.sql(
                    "update inventory " +
                    "set available = available - :quantity " +
                    "where sku = :sku and available >= :quantity")
                .bind("quantity", quantity)
                .bind("sku", sku)
                .fetch().rowsUpdated()
                .flatMap(changed -> {
                    if (changed.longValue() != 1L) {
                        return Mono.error(
                            new InsufficientStockException(sku));
                    }

                    return db.sql(
                            "insert into orders(" +
                            "id, request_key, sku, quantity, status) " +
                            "values (:id, :key, :sku, :qty, :status)")
                        .bind("id", orderId)
                        .bind("key", requestKey)
                        .bind("sku", sku)
                        .bind("qty", quantity)
                        .bind("status", "PENDING_PAYMENT")
                        .fetch().rowsUpdated()
                        .then(db.sql(
                                "insert into outbox_events(" +
                                "id, order_id, event_type, event_key) " +
                                "values (:id, :orderId, :type, :eventKey)")
                            .bind("id", eventId)
                            .bind("orderId", orderId)
                            .bind("type", "OrderCreated")
                            .bind("eventKey", requestKey)
                            .fetch().rowsUpdated())
                        .thenReturn(new OrderReceipt(
                            orderId, "PENDING_PAYMENT"));
                });
        }).as(tx::transactional);
    }
}

record OrderReceipt(UUID orderId, String status) {}

final class InsufficientStockException extends RuntimeException {
    InsufficientStockException(String sku) {
        super("INSUFFICIENT_STOCK: " + sku);
    }
}
~~~

**Design rationale:** `UPDATE`, `INSERT orders`, and `INSERT outbox` are composed via `flatMap`/`then` and the **entire publisher** is wrapped with `TransactionalOperator`. If an insert hits a constraint error, the transaction rolls back the inventory decrement as well. If stock is insufficient, `Mono.error` terminates the transaction on the error path without creating an order or outbox row.

**Snippet preconditions:** this example assumes `quantity` is validated as positive at the HTTP/API boundary; if `quantity` were negative, `available >= quantity` could allow an invalid update. In a real system, validate inputs before writing and enforce complete business constraints. A unique `request_key` prevents duplicate inserts in the DB, though the service still needs an explicit idempotency policy for retried requests.

**Limitations:** the example omits authentication, request validation, structured error responses, retry policies, consumers, and migrations. Those are application components that must be implemented separately. Using `rowsUpdated()` and `longValue()` reads the updated row count directly in the reactive pipeline; different providers/versions may represent the concrete integer type differently.

### 6.4. WebFlux Controller and Error Mapping

~~~java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import reactor.core.publisher.Mono;

record CreateOrderRequest(
        String requestKey, String sku, int quantity) {}

@RestController
@RequestMapping("/orders")
class ReactiveOrderController {
    private final ReactiveOrderService orders;

    ReactiveOrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    Mono<OrderReceipt> create(@RequestBody Mono<CreateOrderRequest> body) {
        return body.flatMap(req -> orders.create(
            req.requestKey(), req.sku(), req.quantity()));
    }
}

@RestControllerAdvice
class ReactiveOrderErrors {
    @ExceptionHandler(InsufficientStockException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    Map<String, String> insufficient(InsufficientStockException error) {
        return Map.of("code", "INSUFFICIENT_STOCK");
    }
}
~~~

WebFlux subscribes to the publisher returned from the controller according to the HTTP processing lifecycle; the controller does not need to call `subscribe()` itself. Exceptions propagated through the pipeline are handled by WebFlux error mapping. Do not call `block()` inside the controller to force a reactive service into imperative execution.

## 7. Spring TestContext and PostgreSQL Testcontainers for R2DBC

### 7.1. Which Dependencies Does the Test Need?

This example uses Spring Boot 3.1+ with `spring-boot-testcontainers` and `@ServiceConnection` when the version includes a matching factory for R2DBC PostgreSQL. Illustrative Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-data-r2dbc'
    runtimeOnly 'org.postgresql:r2dbc-postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
}
~~~

Versions should be managed by the Spring Boot BOM and project policy. If the project uses Flyway or Liquibase for migrations, the migration mechanism may **require a separate JDBC driver and migration configuration**, even though runtime business logic uses R2DBC; do not assume adding the R2DBC driver is enough for Flyway to connect. If the container is not recognized by a connection factory or on older Boot versions, use `@DynamicPropertySource` to supply the `spring.r2dbc.*` properties appropriate for your version.

Spring Boot 3.1 introduced `@ServiceConnection`, which does not guarantee that all subsequent Spring Boot and Testcontainers versions share the exact same classes, modules, or APIs. When implementing for real, consult the documentation for the version your project uses.

### 7.2. Container Bean Attached to the Spring Context

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresReactiveITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

When this configuration is imported, Spring Boot can obtain the container's connection details to create the `ConnectionFactory` used by reactive repositories and `DatabaseClient`. Do not hard-code port `5432` on the JVM side because Testcontainers maps the host port dynamically.

**Verify with a real query:** a container starting successfully does not prove the application's `ConnectionFactory` is connected to it. When multiple databases or test profiles exist, it is easy to point to the wrong endpoint.

### 7.3. Real R2DBC Smoke Test

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.test.StepVerifier;

@SpringBootTest
@Import(PostgresReactiveITConfig.class)
class ReactivePostgresConnectionIT {
    @Autowired DatabaseClient db;

    @Test
    void applicationDatabaseClientUsesRealPostgres() {
        var server = db.sql("select version() as version")
            .map((row, meta) -> row.get("version", String.class))
            .one();

        StepVerifier.create(server)
            .assertNext(value -> assertThat(value)
                .contains("PostgreSQL"))
            .verifyComplete();
    }
}
~~~

This test verifies that **the Spring-injected application `DatabaseClient`** executes a real query against PostgreSQL. It does not verify that the schema is fully migrated, service transactions, or HTTP endpoints. Those checks belong to separate, broader-scope integration tests.

## 8. `WebTestClient`: Verifying the Real HTTP Boundary

### 8.1. Two Very Different Modes

| How `WebTestClient` is created | What is tested | What must not be inferred |
|---|---|---|
| Bound directly to a controller/handler/router | Routing/codecs/handler depending on bind mode | Does not implicitly include the full Spring context or a real HTTP socket |
| Bound to Spring `ApplicationContext` | WebFlux request handling inside the context | Does not open a real HTTP TCP port |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` with client targeting server | HTTP over a real server port + WebFlux pipeline | External services may still be stubbed; downstream transactions remain independent |

If you need to verify `WebClient`, the HTTP listener, network decoding/filters, and the server, choose **`RANDOM_PORT`**. If you only need fast controller/service integration, application-context binding may suffice; state the exact boundary explicitly.

### 8.2. Creating Fixtures with R2DBC in Setup

The integration test example below builds on the Section 5 migrations and Section 6 controller/service. The fixture seeds committed inventory **before the request starts**:

~~~java
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
@ActiveProfiles("it")
@Import(PostgresReactiveITConfig.class)
class CreateOrderReactiveIT {

    @Autowired WebTestClient web;
    @Autowired DatabaseClient db;

    private String sku;
    private String key;

    @BeforeEach
    void seed() {
        sku = "it-sku-" + UUID.randomUUID();
        key = "it-req-" + UUID.randomUUID();

        db.sql(
            "insert into inventory(sku, available) " +
            "values (:sku, :available)")
            .bind("sku", sku)
            .bind("available", 5)
            .fetch().rowsUpdated()
            .block(Duration.ofSeconds(10));
    }

    @AfterEach
    void cleanup() {
        // Child before parent, scoped strictly to requestKey and SKU.
        db.sql(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = :key)")
            .bind("key", key)
            .fetch().rowsUpdated()
            .then(db.sql(
                "delete from orders where request_key = :key")
                .bind("key", key).fetch().rowsUpdated())
            .then(db.sql(
                "delete from inventory where sku = :sku")
                .bind("sku", sku).fetch().rowsUpdated())
            .block(Duration.ofSeconds(10));
    }

    @Test
    void successfulOrderCommitsStockOrderAndOutbox() {
        // When: test client goes through the HTTP server and WebFlux handler.
        web.post().uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(key, sku, 2))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.orderId").isNotEmpty()
            .jsonPath("$.status").isEqualTo("PENDING_PAYMENT");

        // Then: observe the real database using reactive probes.
        StepVerifier.create(countOrders(key))
            .expectNext(1L)
            .verifyComplete();

        StepVerifier.create(stockOf(sku))
            .expectNext(3)
            .verifyComplete();

        StepVerifier.create(countOutbox(key))
            .expectNext(1L)
            .verifyComplete();
    }

    @Test
    void insufficientStockDoesNotPersistOrder() {
        web.post().uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(key, sku, 6))
            .exchange()
            .expectStatus().isEqualTo(409)
            .expectBody()
            .jsonPath("$.code").isEqualTo("INSUFFICIENT_STOCK");

        StepVerifier.create(countOrders(key))
            .expectNext(0L).verifyComplete();
        StepVerifier.create(countOutbox(key))
            .expectNext(0L).verifyComplete();
        StepVerifier.create(stockOf(sku))
            .expectNext(5).verifyComplete();
    }

    private Mono<Long> countOrders(String requestKey) {
        return db.sql(
            "select count(*) as n from orders " +
            "where request_key = :key")
            .bind("key", requestKey)
            .map((row, meta) ->
                ((Number) row.get("n")).longValue())
            .one();
    }

    private Mono<Long> countOutbox(String requestKey) {
        return db.sql(
            "select count(*) as n from outbox_events " +
            "where event_key = :key")
            .bind("key", requestKey)
            .map((row, meta) ->
                ((Number) row.get("n")).longValue())
            .one();
    }

    private Mono<Integer> stockOf(String productSku) {
        return db.sql(
            "select available from inventory where sku = :sku")
            .bind("sku", productSku)
            .map((row, meta) ->
                row.get("available", Integer.class))
            .one();
    }
}
~~~

**Note:** calling `block(Duration)` in `@BeforeEach`/`@AfterEach` on the **JUnit test thread** to finish seeding and cleanup is an intentional choice; do not copy this into a Netty event loop or reactive service. If setup/teardown methods execute in an environment that is already a non-blocking event loop, design the lifecycle accordingly.

In a real suite, extract `ReactiveOrderFixture`, `ReactiveOrderProbe`, and HTTP clients/helpers to reduce duplicated SQL, while still keeping quantities, states, and expected values visible in each test case.

### 8.3. Conditions for the Snippet to Reflect Real Behavior

The example assumes:

- The application has compatible controller/service code and Spring scans the right packages.
- Migrations have created `inventory`/`orders`/`outbox`, and the R2DBC PostgreSQL driver is present.
- An outbox publisher does not process/delete the row while the API–DB test is reading it (for example, disabled by an `it` profile **with a real property**).
- No other background job modifies the SKU owned by the test.
- `requestKey` and `sku` are independent across methods, even during parallel CI execution.

If these conditions are not met, the failure stems from configuration/fixtures or test scope, not automatically from `@ServiceConnection` or `ReactiveTransactionManager`.

### 8.4. Observe After the Request Completes, Not Only When a Value Arrives

`WebTestClient.exchange()` executes the HTTP call and `expectBody()` checks the response, but **transaction semantics depend on the server pipeline**. After the test client has read the full body successfully, querying committed state over an independent connection provides additional proof of persistence. If the service returns HTTP before writing to the DB out-of-band via a manual `subscribe()`, the test may see a successful body without seeing the row — that is a boundary bug worth catching.

## 9. `StepVerifier`: Signals, Errors, Time, and Side Effects

### 9.1. Service Result Signals

~~~java
StepVerifier.create(service.create(requestKey, sku, 2))
    .assertNext(receipt -> {
        assertThat(receipt.orderId()).isNotNull();
        assertThat(receipt.status())
            .isEqualTo("PENDING_PAYMENT");
    })
    .verifyComplete();
~~~

This subscribes to and verifies the service publisher, but to prove inserts/transactions, you must run **real database probes** after the publisher completes. Receiving `OrderReceipt` alone is insufficient if the service runs side effects outside the pipeline.

### 9.2. Testing the Error Path with the Right Type

~~~java
StepVerifier.create(service.create(requestKey, sku, 99))
    .expectError(InsufficientStockException.class)
    .verify();

// After the error, query PostgreSQL to prove there is no order/outbox row.
~~~

The test must prepare stock smaller than the requested quantity and verify the baseline database state. If the service converts the error into a fallback result per its contract, test the expected fallback; do not force `onError` when the API is designed to return a structured error value.

### 9.3. Test Timeouts vs. Business Timeouts

~~~java
StepVerifier.create(stream)
    .expectNextCount(3)
    .verifyComplete();
~~~

In an integration suite, avoid hanging indefinitely. `StepVerifier` supports `verify(Duration.ofSeconds(...))` or timeout-bounded verification methods depending on the API version. A **test timeout** reports that the check did not finish in time; a **`timeout` operator in the business pipeline** is part of application logic and may trigger retries or fallbacks. Do not add a `timeout` operator to the publisher under test just to make a test pass, as that alters the observed behavior.

### 9.4. When to Use Virtual Time

`StepVerifier.withVirtualTime` is useful for testing `delay`/`interval` or retry backoff based on controllable schedulers, but it **does not replace real wall-clock time for PostgreSQL, TCP, Kafka, or Docker**. For integration tests with real I/O:

- Use finite real-world timeouts.
- Use signals/correlation IDs and condition-based polling.
- Do not expect a virtual clock to make a database transaction commit faster.

### 9.5. Backpressure with Multi-Element Flux

~~~java
StepVerifier.create(stream, 0)
    .thenRequest(1)
    .expectNextMatches(item -> item.id() != null)
    .thenRequest(2)
    .expectNextCount(2)
    .thenCancel()
    .verify();
~~~

This is an **example of testing demand and cancellation**; `stream` and `item` are illustrative publisher/domain types. It tests subscriber behavior and **does not prove the stream has only three items in total**, because the test canceled. When testing a WebFlux streaming endpoint, observe via `WebTestClient.returnResult(...)`/`getResponseBody()` and specify clearly whether completion is required or only a window is observed.

## 10. Transactions, Reactor Context, and Error Handling

### 10.1. Why `@Transactional` on a `Mono`-Returning Method Still Has Preconditions

Spring supports reactive transaction advice when:

1. The bean is genuinely Spring-managed and the call goes through the corresponding proxy.
2. An appropriate `ReactiveTransactionManager` is present.
3. The method participates in a reactive transaction and returns a supported publisher type.
4. The pipeline **is subscribed to** and the I/O resources participate in the same reactive transaction context.

~~~java
@Transactional
public Mono<OrderReceipt> createOrder(CreateOrderRequest req) {
    return repository.save(toEntity(req))
        .flatMap(this::writeOutbox)
        .map(this::toReceipt);
}
~~~

This is an outline; the repository and mapper belong to the application. In standard proxy mode, calling an annotated method from **the same class** (self-invocation) can bypass transaction advice. And because reactive execution occurs on subscribe, tests must verify both publisher signals and actual commit/rollback.

### 10.2. Risk of Placing `onErrorResume` Inside a Transaction

Suppose one branch inserts an order and a subsequent operation fails:

~~~java
// Dangerous if the contract requires rolling back all operations on error.
return insertOrder()
    .then(callDependency())
    .onErrorResume(ex -> Mono.just(fallbackReceipt()))
    .as(tx::transactional);
~~~

Here `onErrorResume` **inside** the transaction wrapper converts `onError` into `onNext/onComplete`. Without another rollback condition, the transaction may commit the operations already executed despite the dependency failure.

If the contract requires rollback when the dependency fails, place error handling **outside** the transaction:

~~~java
return insertOrder()
    .then(callDependency())
    .as(tx::transactional)
    .onErrorResume(DependencyUnavailableException.class,
        ex -> Mono.just(fallbackReceipt()));
~~~

Then the upstream transaction sees the error and rolls back before the outer publisher returns the fallback. **However**, an outer callback does not automatically roll back already-executed HTTP side effects; and which exceptions are caught or converted to completion signals depends on the real code. Another approach is designing explicit domain errors so controller advice maps exceptions to HTTP responses after transaction rollback.

### 10.3. Why `subscribe()` Inside a Service Is a Trap

~~~java
// Avoid this in a command service:
public Mono<OrderReceipt> createOrder(CreateOrderRequest req) {
    db.sql("insert into orders ...")
        .fetch().rowsUpdated()
        .subscribe(); // Detaches subscription and error handling.

    return Mono.just(new OrderReceipt(
        UUID.randomUUID(), "PENDING_PAYMENT"));
}
~~~

This is **antipattern illustration code**; the SQL lacks valid bindings/columns. It shows how the method can report success immediately without waiting for the insert to complete; errors from the detached subscription may never reach the caller and fall outside the intended transaction. Instead, **return the composed publisher** using `flatMap`/`then` and let the outer boundary subscribe.

### 10.4. Reactor Context Is Not Java `ThreadLocal`

Reactive transactions typically attach to Reactor Context. A pipeline can switch schedulers on subscribe/dispatch while keeping context when composed properly. Conversely, code that manually uses `ThreadLocal` to store connection/tenant/request IDs as in an imperative stack can break across thread hops.

For security, logging, and tracing, use framework-supported reactive/context-propagation APIs; do not assume every Spring/Reactor version automatically propagates all `ThreadLocal` values. To catch context loss in tests, check **identity/tenant, transaction, and trace ID** at the actual boundaries, not only in logs on the current thread.

## 11. Outbound HTTP Boundary: `WebClient` and Stubs

### 11.1. Integration Model

Suppose a service must call an Inventory Provider to validate a SKU before creating an order:

~~~mermaid
flowchart LR
    C[WebFlux controller] --> S[Order service]
    S --> WC[WebClient]
    WC --> HTTP[HTTP Inventory Provider or WireMock]
    S --> DB[(R2DBC PostgreSQL)]
~~~

`WebClient` returns a publisher, so sending the actual request also depends on subscription:

~~~java
public Mono<StockResponse> checkStock(String sku) {
    return webClient.get()
        .uri("/stock/{sku}", sku)
        .retrieve()
        .bodyToMono(StockResponse.class);
}
~~~

`StockResponse` is an application DTO. In service-only tests, you can use WireMock/MockWebServer as a **real HTTP server dependency**, rather than mocking `WebClient` completely, to verify URL encoding, headers, status mapping, JSON decoding, timeouts, and retries. When provider compatibility must be verified, separate contract tests or provider integration tests are needed; a stub only verifies how the consumer reacts to configured responses.

### 11.2. Cases to Test

| HTTP dependency response | What the pipeline should do | Integration test oracle |
|---|---|---|
| `200` valid body | Use response data and continue business flow | Request sent with right path/headers and DB state is correct |
| `404` SKU not found | Translate into business error per contract | API status/error code and no order created |
| `429` rate limit | Retry/backoff if policy permits | Request count and retry duration within limits |
| `503` transient error | Fail or retry with budget without duplicating side effects | No partially committed rows |
| Connect/read timeout | Pipeline emits specific error or fallback per contract | Bounded wait time; does not hang CI |
| Response JSON invalid schema | Decoding/error mapping verified | Does not convert format errors into false success |

When the stub returns `503` after the service wrote preliminary rows, assert that rows in the transaction rolled back **before cleanup**. If the service calls the provider before opening the DB transaction, the test has not verified post-write rollback; place fault injection accurately along the real flow.

### 11.3. HTTP Retries Do Not Mean Transaction Retries Are Safe

~~~java
Mono<StockResponse> response = checkStock(sku)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientHttpError));
~~~

`isTransientHttpError` is an illustrative application policy. Wrapping a **safe GET** with retries is easier to control than retrying an entire `POST /orders`. Retrying a pipeline that already decremented inventory or emitted a Kafka event can repeat side effects on each subscription; design idempotency and transaction boundaries carefully. Do not blindly retry validation errors or unique constraint conflicts.

**Check the request count** at the HTTP stub and **check the DB after completion**. Simply seeing a retry operator in source code does not prove backoff or error handling matches the contract.

## 12. Cancellation and Timeouts When Side Effects Have Occurred

### 12.1. Cancellation Can Originate from the HTTP Client

A client closing a connection or timing out can cancel the WebFlux subscription. With Spring reactive transactions, cancellation is an important signal and can trigger rollback of an active transaction per framework mechanics. However:

- A DB transaction **already committed before cancellation** is not undone.
- An HTTP request already sent to a provider may still be processed by the provider despite caller cancellation.
- A Kafka event already acknowledged by the broker is not automatically recalled.
- Work detached via `subscribe()` or scheduled out-of-band may keep running.

Therefore, a test that only sees publisher cancellation cannot conclude "no side effects occurred" without observing the database and external dependencies outside the transaction.

### 12.2. Designing a Cancellation Test

If the pipeline is a long/unbounded stream:

1. Create a publisher whose emission points are controllable via `TestPublisher` or a dedicated test source.
2. Use `StepVerifier` to issue finite requests, verify items, then cancel.
3. Record a `doOnCancel` callback if you need to check cancellation notification.
4. If a DB transaction is involved, query state **after the transaction completes rollback/cleanup**; do not measure immediately before upstream has processed the cancel signal.
5. Ensure cleanup runs even if the test times out.

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
Flux<Long> stream = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(stream)
    .expectNext(0L, 1L)
    .thenCancel()
    .verify(Duration.ofSeconds(3));

assertThat(cancelled).isTrue();
~~~

This is a **Reactor cancellation signal test** without PostgreSQL or WebFlux HTTP, so it is **not an integration test**. Classes like `AtomicBoolean`, `Flux`, `Duration`, and `StepVerifier` require appropriate imports. To verify real HTTP request cancellation or R2DBC transaction cancellation, start the application/dependencies and trigger cancellation from the client; results may depend on commit timing.

### 12.3. Asynchronous Negative Assertions Need an End Marker

"Event not seen at time $t$" differs from "event will never arrive". If a consumer is processing slowly, querying `count(payment) = 0` immediately after an error is **weak evidence**. Identify one of the observable markers:

- The consumer acknowledged or finished processing the corresponding event.
- The event entered the DLQ per contract.
- The publisher completed or was verified not to publish an event from the outbox after rollback.
- A contract-sanctioned time window with explicit bounds has elapsed.

Do not use `Thread.sleep(5000)` and make absolute assertions when the system provides no completion signal.

## 13. Broker and Consumer: The Next Boundary After HTTP/DB

### 13.1. Three Distinct Outcomes

An event-driven flow has at least three milestones:

1. **Order/outbox committed** in PostgreSQL.
2. **Broker accepted** `OrderCreated` from the publisher.
3. **Consumer processed** the event and committed the payment or downstream state.

~~~mermaid
sequenceDiagram
    participant API as WebFlux API
    participant DB as PostgreSQL
    participant Pub as Outbox Publisher
    participant K as Kafka
    participant Pay as Payment Consumer
    API->>DB: Transaction: order + outbox
    DB-->>API: COMMIT
    API-->>API: HTTP 201
    Pub->>DB: Read committed outbox
    Pub->>K: Send OrderCreated(eventId)
    K-->>Pub: Acknowledge message
    K->>Pay: Deliver event (may repeat)
    Pay->>Pay: Check idempotency
    Pay-->>K: Ack / commit offset per policy
~~~

Running `StepVerifier` on `publisher.send(...)` lets you observe producer signals, but does not ensure the consumer committed the business result. To verify the receiving side, use a Testcontainers broker with the real handler and probe the downstream database.

### 13.2. A Reliable Consumer Test

Suppose a test publishes `OrderCreated` with a unique `eventId`:

~~~java
// Pseudocode: eventClient and paymentProbe are project helpers.
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

eventClient.publishOrderCreated(eventId, orderId);

await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(paymentProbe.countPaymentsForOrder(orderId))
        .isEqualTo(1);
});
~~~

This is pseudocode for an event client/probe; publishing from the helper must await the publish result rather than firing and ignoring errors. The downstream database probe must read on an independent connection/transaction after commit.

With **at-least-once delivery**, publishers/consumers can process duplicate events. Tests should publish the same `eventId` twice in a separate scenario and assert **only one business payment effect**, rather than assuming the broker only ever delivers one physical message.

### 13.3. Data and Resources Must Be Isolated

- Topics or consumer groups used in tests must be intentionally configured to avoid competing for offsets with other tests.
- Every event should include `eventId`, `orderId`, and correlation IDs sufficient for filtering and observation.
- Do not wipe entire topics or truncate tables used by other consumers when the suite runs in parallel.
- API–DB test cases should not start Kafka if they only need to prove the outbox row was written.
- Broker/consumer test cases must actually include the broker, serializers, and listeners, rather than mocking them and calling it messaging integration.

## 14. Antipatterns That Distort Reactive Boundaries

| Antipattern | Why tests can mislead | Fix |
|---|---|---|
| Calling `service.create()` without subscribing | Cold publisher is never activated; SQL/HTTP never runs | `StepVerifier` or `WebTestClient` |
| Calling `subscribe()` inside a service | Detaches lifetime, exceptions, and transactions from caller | Return the composed publisher |
| `block()` inside a controller/event loop | Blocks request-handling thread; causes errors/low throughput | Non-blocking composition; block only intentionally on test thread |
| Using `Thread.sleep` to wait for Kafka/DB | Flaky timing in CI | Condition-based waiting with bounded timeout |
| `Mono.when` for parent/child inserts | Does not guarantee FK order | `then`, `flatMap`, or explicit transaction |
| Placing `onErrorResume` inside transaction and returning success | Can commit already-written data despite error | Let errors reach transaction boundary; map responses outside |
| `retryWhen` around non-idempotent command | Can create duplicate orders/messages | Scope retries properly, use unique keys, outbox, and retry limits |
| Asserting only HTTP `201` | Unclear whether order/outbox committed | SQL probe after request; verify side effects |
| Asserting only `onNext` | Unclear if publisher completed or failed during commit | `verifyComplete`/`expectError` and DB probe |
| Blocking JDBC inside event loop | Contends threads/connections; no longer reactive end-to-end | R2DBC or properly isolated blocking boundary |
| Imperative `@Transactional` for reactive chains | Transaction may not follow Reactor Context | `ReactiveTransactionManager` and `TransactionalOperator` |
| `StepVerifier.withVirtualTime` with real containers | Virtual time does not control Docker or network | Real integration test timeouts |
| Default test `@Transactional` rollback then asserting after-commit | Hides commits/events that production actually creates | Commit fixtures before request; probe in independent transaction |

### 14.1. Data Inconsistency from Calling External APIs Inside a Transaction

A SQL rollback only covers operations actually participating in that transaction. For example:

~~~java
return dbInsertDraft()
    .then(webClient.post()
        .uri("/charge")
        .retrieve()
        .bodyToMono(PaymentReply.class))
    .as(tx::transactional);
~~~

If `/charge` created a payment in an external system and the application's PostgreSQL transaction then rolls back, that payment may still exist. Wrapping `WebClient` in `TransactionalOperator` **does not turn an HTTP provider into a PostgreSQL transaction resource**. Design orchestration, outbox/saga/compensation, or stub boundaries appropriately.

### 14.2. Swallowed Errors Can Produce False-Positive Passes

~~~java
return saveOrder()
    .onErrorResume(error -> {
        log.warn("Unable to save", error);
        return Mono.empty(); // Pipeline completes instead of failing.
    });
~~~

If business rules require failing when saving fails, `Mono.empty()` causes upstream to emit nothing while **reporting completion**, making `verifyComplete()` falsely pass. Assert item count, error types, and database state; avoid helpers that only check "no exception thrown".

## 15. Integration Test Matrix for a Reactive System

| Case | Real boundary | Given/When | Then |
|---|---|---|---|
| RX-01 | Pure Reactor | Cold `Mono.defer` with side effect counting subscriptions | One subscription → one execution |
| RX-02 | R2DBC → PostgreSQL | Service writes order and outbox | Both rows commit under the key |
| RX-03 | R2DBC transaction | Insert order then forced error before commit | No order/outbox remains; stock rolled back |
| RX-04 | WebFlux HTTP → DB | Valid POST via `WebTestClient` | HTTP `201`; stock/order/outbox committed |
| RX-05 | WebFlux HTTP → DB | Quantity exceeds stock | HTTP `409`; no order/outbox |
| RX-06 | WebClient → HTTP stub | Provider returns `503` or times out | Error mapping/retry within budget; no bad commits |
| RX-07 | Reactor cancellation | Subscriber cancels mid-stream | Cancel signal correct; DB checked per commit timing |
| RX-08 | Broker → consumer | Receives `OrderCreated` | Payment side effect after consumer completes |
| RX-09 | Broker duplicate delivery | Same `eventId` sent twice | Single downstream business effect |
| RX-10 | HTTP/client retry | Same `requestKey` resent after lost response | No duplicate order or outbox row |

**Do not cram every case into one long test.** Each test should focus on one primary boundary, only the necessary real dependencies, and a complete oracle. Using WebFlux does not mean every test in the suite must run Kafka and the Payment Service.

## 16. Controlling Fixtures, Transactions, and CI

### 16.1. Separating Test Data from Shared Configuration

- Generate fresh SKU, `requestKey`, `eventId`, and correlation IDs per test method, stored in test-scoped variables.
- If fixtures have FKs, create parents before children in an ordered pipeline; clean up children before parents.
- Seed with a committed transaction before the HTTP request if server threads must read the data.
- Do not `TRUNCATE` shared Testcontainers databases when JUnit runs in parallel.
- Use owner-scoped SQL probes rather than whole-table `count(*)` assertions when multiple tests run.
- When an outbox publisher is active, define the right oracle: row still exists, row changed status, or broker received the event; do not set expectations that conflict with the publisher's lifecycle.

### 16.2. Spring TestContext, Containers, and Threads

- `@SpringBootTest` boots a real context, yet mocking a service or pointing to the wrong DB still narrows the verified boundary.
- Spring contexts may be cached; container beans and `ConnectionFactory` instances must remain valid across context reuse.
- Testcontainers requires a Docker daemon, image pull access, CPU/RAM, and host networking from the JUnit process.
- Netty event loops are not the place for blocking JDBC or `block()`.
- Reactor Context propagates transactions properly within the pipeline; code spawning separate threads or `subscribe()` calls easily breaks context propagation.
- Tests should not start unnecessary publishers or brokers if only verifying repository/API → DB.

### 16.3. Timeouts and CI Pass Conditions

| Action | Required bound | What to inspect on failure |
|---|---|---|
| Container startup | Reasonable startup timeout for runner/image | Docker/container logs |
| HTTP `WebTestClient` request | Response timeout per test config | HTTP request ID, status, server logs |
| `StepVerifier` | `verify(Duration)` or equivalent timeout | Terminal signal, stalled operator |
| Kafka consumer probe | Poll/await timeout and correlation ID | Topic, partition, offset, `eventId` |
| Test cleanup | Bounded wait; fail clearly if cleanup fails | SQLSTATE, remaining owner rows |

Do not raise timeouts indefinitely or rerun flaky tests until green. For flaky tests, diagnose Docker resource starvation, shared state, scheduler races, transaction commit timing, or colliding consumer offsets.

## 17. Practice Exercises

### Exercise A — Find the Forgotten Boundary

Given the service:

~~~java
public Mono<OrderReceipt> place(CreateOrderRequest req) {
    Mono<Void> write = inventory.reserve(req.sku(), req.quantity())
        .then(orders.insert(req))
        .then(outbox.insert(req));

    write.subscribe();
    return Mono.just(new OrderReceipt(
        UUID.randomUUID(), "PENDING_PAYMENT"));
}
~~~

**Tasks:**

1. Identify at least three defects: detached subscription, no transaction guarantee, write errors not propagated to the client, receipt potentially emitted before commit, and generated ID possibly mismatching the inserted row.
2. Rewrite it to return a publisher composed with `then`/`flatMap`, placing all three writes inside `TransactionalOperator`.
3. Add assertions verifying committed order/outbox rows and exact stock.
4. Explain why `StepVerifier` checking only the receipt is insufficient when writes are detached from the pipeline.

**Solution hint:** use `Mono.defer` if generating IDs per subscription, then compose reserve → insert order → insert outbox into the **returned** publisher wrapped in one reactive transaction. Only emit `OrderReceipt` after the write chain succeeds; in the test, subscribe through `verifyComplete()` and query PostgreSQL independently.

### Exercise B — Choose How to Test Three Targets

You need to test:

1. `onErrorResume` converting a validation error into an error DTO.
2. A WebFlux controller executing routing, JSON deserialization, calling the service, and returning HTTP `409`.
3. A Kafka consumer receiving an event and recording a payment.

Choose:

- (1) `StepVerifier` if only testing the operator/publisher.
- (2) `WebTestClient` with context or WebFlux server depending on the boundary, adding a DB probe if verifying side effects.
- (3) Testcontainers broker + real consumer bean + database probe; do not rely solely on `StepVerifier` over `Mono.just(event)`.

### Exercise C — Reactive Transactions and Retries

Suppose `createOrder(req)` executes three SQL statements in one transaction but hits an optimistic-lock/serialization failure. A developer adds:

~~~java
return createOrder(req)
    .retryWhen(Retry.max(3));
~~~

Answer:

- Does each retry get a genuinely new transaction, or is the old publisher stuck in a rollback-only transaction?
- What happens if the first attempt sent a Kafka message before the transaction rolled back?
- Do `requestKey` and the unique constraint prevent creating two logical orders?
- Which exceptions are retryable and which must fail immediately?
- What total order/outbox/event counts and committed state must the test assert?

**Hint:** place retries at the **outer boundary** of the transaction-wrapped publisher, classify transient errors, bound retries/backoff, re-read state on the fresh subscription, and use idempotency/outbox. Do not retry validation errors. If a message was already published outside the transaction, use appropriate consistency/compensation mechanisms; retrying the DB does not recall the earlier message.

### Self-Assessment Checklist

- [ ] I distinguish creating a `Mono` from subscribing to and completing it.
- [ ] I treat HTTP, service, database, external HTTP, and broker as distinct boundaries.
- [ ] I use `StepVerifier` for publishers and `WebTestClient` for HTTP at the appropriate test level.
- [ ] I use a real database/broker when proving commits, FKs, serialization, or delivery.
- [ ] I do not call `block()` on an event loop or detached `subscribe()` inside services.
- [ ] I sequence dependent operations with `then`/`flatMap` instead of parallelizing across FK dependencies.
- [ ] I distinguish reactive transactions from imperative JDBC transactions.
- [ ] I place `onErrorResume`/`retryWhen` at boundaries that do not break rollback or idempotency.
- [ ] I account for cancellation, timeouts, backpressure, and completion milestones when writing assertions.
- [ ] Fixtures have isolated owners, proper cleanup, and do not pollute parallel tests.
- [ ] I do not equate HTTP `201`, committed outbox, Kafka broker acceptance, and consumer processing.
- [ ] I maintain logs/correlation IDs and finite timeouts to diagnose CI failures.

## 18. Summary

Integration boundaries in a reactive pipeline do not sit at individual Java method calls; they sit **where the publisher is subscribed, where real I/O executes, where transactions commit or roll back, and where outcomes can be independently observed**. Use `StepVerifier` to verify Reactor signals, `WebTestClient` for WebFlux HTTP, R2DBC/PostgreSQL Testcontainers to prove durable state, and a real broker when testing messaging. Combining proper publisher composition, reactive transactions, isolated fixtures, correlation IDs, and bounded timeouts lets integration tests catch ordering, retry, cancellation, and distributed side-effect bugs while staying stable in CI.
