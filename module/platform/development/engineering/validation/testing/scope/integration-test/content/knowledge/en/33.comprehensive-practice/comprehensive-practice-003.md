# Testing an HTTP Flow Across Controller, Service, and Database

## 1. Objective: Verifying a Real Request Traverses All Application Layers

A valuable integration test must verify the exact boundary it claims to cover. For a basic HTTP flow in a Spring Boot application, what must be proven is:

1. An HTTP request enters the embedded server and is routed to the controller.
2. The controller binds the request, applies validation, and calls the service.
3. The service enforces business rules inside a transaction.
4. The repository/JPA or JDBC writes data to a real database.
5. The transaction commits successfully before a success response is returned.
6. The client receives the status, headers, and response body conforming to the contract.
7. The database state accurately reflects the processed request.

The lesson **"Testing an HTTP Flow Across Controller, Service, and Database"** belongs to the **Comprehensive Practice** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module teaches integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

In this lab, we build an order-creation endpoint. JUnit sends HTTP over the application's real port; the controller calls the service; the service persists the order via Spring Data JPA into PostgreSQL running in Testcontainers. The test verifies both the HTTP contract and persisted state.

### Learning Outcomes

Upon completion, you will be able to:

- Choose the right scope among **@WebMvcTest**, **@DataJpaTest**, and **@SpringBootTest**.
- Structure an integration test traversing a real HTTP server, controller, service, repository, and PostgreSQL.
- Use Spring TestContext and Testcontainers to spin up reproducible dependencies.
- Design isolated per-test fixtures and clean up by ownership.
- Verify status codes, headers, JSON responses, and database state.
- Test validation, duplicate requests, not found, and transaction boundaries.
- Distinguish the test thread from the HTTP server thread and understand why test-managed rollback does not cover real requests.
- Establish a CI gate proving the tests are actually discovered and executed.

## 2. Business Problem and HTTP Contract

We build an order creation endpoint: **POST /api/orders**.

Sample request:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "customer-100",
  "clientReference": "checkout-2026-001",
  "amountMinor": 259900
}
~~~

**amountMinor** is the monetary amount in the currency's smallest unit, e.g., 259900 represents 2,599.00 for a two-decimal currency. This lab performs no currency conversion; the goal is to avoid floating-point types for money.

Success response:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/7c6f1a0b-...
Content-Type: application/json

{
  "id": "7c6f1a0b-...",
  "customerId": "customer-100",
  "clientReference": "checkout-2026-001",
  "status": "CREATED",
  "amountMinor": 259900
}
~~~

Contract to verify:

| Case | HTTP status | Database expectation |
| --- | ---: | --- |
| Valid request, new reference | **201 Created** | Exactly one order committed |
| Missing customer ID or invalid amount | **400 Bad Request** | No order created |
| clientReference already exists | **409 Conflict** | Second order not created |
| GET for non-existent order ID | **404 Not Found** | Database unchanged |
| Database write failure | **5xx** per error policy | Transaction rolls back, no dangling rows |

In this example, `clientReference` acts as an idempotency-like business key for order creation requests. A database unique constraint serves as the final safeguard when two requests check the same reference concurrently.

## 3. Defining the Integration Test Boundary

Not every test that boots Spring proves the entire HTTP flow. Identify the test boundary before choosing annotations:

~~~mermaid
flowchart TD
    CLIENT["JUnit HTTP client"] --> HTTP["Embedded HTTP server"]
    HTTP --> FILTER["Filters / routing / argument binding"]
    FILTER --> CTRL["OrderController"]
    CTRL --> SVC["OrderService @Transactional"]
    SVC --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL Testcontainer")]
    DB --> COMMIT["Transaction commit"]
    COMMIT --> RESP["HTTP response to JUnit"]
~~~

| Test style | Real components | Proven well | Not proven automatically |
| --- | --- | --- | --- |
| Service unit test | Service class, mocks | Business branching | Spring transactions/JPA/HTTP |
| @WebMvcTest | MVC slice, MockMvc | Routing, binding, validation, controller mapping | Real service/database/network server |
| @DataJpaTest | JPA slice, embedded or configured DB | Mapping, queries, constraints | Full HTTP/controller/business workflow |
| @SpringBootTest + MockMvc | Full Spring context, in-process MVC | Wiring and HTTP pipeline via MockMvc | Real network port and server-thread semantics |
| @SpringBootTest(RANDOM_PORT) | Embedded server, Spring beans | HTTP request through controller/service/database | Real external gateways if mocked |
| Full environment test | App + real dependencies | Workflow across declared boundaries | Systems outside the test topology |

The lab chooses **@SpringBootTest(webEnvironment = RANDOM_PORT)** because the goal is the HTTP flow across controller, service, and PostgreSQL. The application, JPA, repository, and database are real; the test's HTTP client calls the embedded server over a random port.

If the goal is solely controller mapping, `@WebMvcTest` is usually faster and more focused. There is no need to load the full application context for every test; choosing the right test scope keeps the suite fast while preserving the boundary under verification.

## 4. Suggested Source Layout

A standard Maven/Gradle layout:

~~~text
src/
  main/
    java/com/acme/orders/
      OrdersApplication.java
      api/
        OrderController.java
        ApiExceptionHandler.java
        CreateOrderRequest.java
        OrderResponse.java
      application/
        OrderService.java
        OrderAlreadyExistsException.java
      persistence/
        OrderEntity.java
        OrderRepository.java
    resources/
      application.yml
      db/migration/
        V1__create_orders.sql
  test/
    java/com/acme/orders/
      OrderHttpIntegrationTest.java
    resources/
      application-test.yml
      junit-platform.properties
~~~

Separate layers by responsibility:

- **API layer:** HTTP routes, validation, request/response DTOs, exception mapping.
- **Application/service layer:** business rules and transaction boundaries.
- **Persistence layer:** entities, repositories, database mapping.
- **Migration:** schema versions managed as code.
- **Integration test:** provisions dependencies, sends HTTP, checks responses and persisted state.

Do not let tests auto-create a schema different from production and then claim migrations were tested. Using the application's actual migrations is a solid way to catch schema drift.

## 5. Creating the PostgreSQL Schema via Flyway Migration

File **src/main/resources/db/migration/V1__create_orders.sql**:

~~~sql
CREATE TABLE orders (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(100) NOT NULL,
    client_reference VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_orders_client_reference
        UNIQUE (client_reference)
);

CREATE INDEX idx_orders_customer_created
    ON orders(customer_id, created_at DESC);
~~~

Schema decisions:

- `id` is a string-formatted UUID for readability and portability in the example.
- `client_reference` is unique to prevent creating two orders for the same logical checkout.
- `amount_minor` is an integer/bigint; avoid `FLOAT`/`DOUBLE` for money.
- `CHECK (amount_minor > 0)` protects the invariant in the DB beyond Bean Validation.
- The index supports customer history queries.
- `created_at` stores a timezone-aware timestamp.

Migrations are executed by Flyway when Spring Boot starts the context. Tests should only send requests after context refresh/migrations complete. If a migration fails, the test context must fail clearly; never catch and continue against an old schema.

## 6. Application and Database Configuration

Example **application.yml**:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: orders
    password: orders
  jpa:
    hibernate:
      ddl-auto: validate
    open-in-view: false
  flyway:
    enabled: true
server:
  error:
    include-message: never
~~~

`ddl-auto: validate` requires Hibernate to verify mappings against the existing schema rather than creating tables in place of migrations. `open-in-view: false` prevents accidental lazy database queries while serializing HTTP responses.

Test profile configuration in **application-test.yml**:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
  datasource:
    hikari:
      maximum-pool-size: 5
~~~

The credentials in the example are purely illustrative local defaults; never commit real passwords to the repository. Testcontainers overrides the URL/username/password via dynamic properties.

## 7. Entity and Repository

Entity **OrderEntity**:

~~~java
package com.acme.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.time.Instant;

@Entity
@Table(
    name = "orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_orders_client_reference",
        columnNames = "client_reference"
    )
)
public class OrderEntity {

    public enum Status {
        CREATED
    }

    @Id
    @Column(length = 36, nullable = false)
    private String id;

    @Column(name = "customer_id", length = 100, nullable = false)
    private String customerId;

    @Column(
        name = "client_reference",
        length = 120,
        nullable = false
    )
    private String clientReference;

    @Enumerated(EnumType.STRING)
    @Column(length = 30, nullable = false)
    private Status status;

    @Column(name = "amount_minor", nullable = false)
    private long amountMinor;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected OrderEntity() {
    }

    public OrderEntity(
            String id,
            String customerId,
            String clientReference,
            long amountMinor,
            Instant createdAt) {
        this.id = id;
        this.customerId = customerId;
        this.clientReference = clientReference;
        this.amountMinor = amountMinor;
        this.status = Status.CREATED;
        this.createdAt = createdAt;
    }

    public String getId() {
        return id;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getClientReference() {
        return clientReference;
    }

    public Status getStatus() {
        return status;
    }

    public long getAmountMinor() {
        return amountMinor;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

Repository:

~~~java
package com.acme.orders.persistence;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {

    boolean existsByClientReference(String clientReference);

    Optional<OrderEntity> findByClientReference(String clientReference);
}
~~~

Having the unique constraint in both migration and JPA metadata keeps schema and entity aligned on the same invariant. Migration remains the actual schema source of truth; do not rely solely on annotations to generate the database in integration tests.

## 8. Request/Response DTOs and Validation

Request DTO:

~~~java
package com.acme.orders.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotBlank
    @Size(max = 100)
    String customerId,

    @NotBlank
    @Size(max = 120)
    String clientReference,

    @Positive
    long amountMinor
) {}
~~~

Response DTO:

~~~java
package com.acme.orders.api;

public record OrderResponse(
    String id,
    String customerId,
    String clientReference,
    String status,
    long amountMinor
) {}
~~~

Validation is applied at the HTTP boundary via `@Valid`. This gives clients early error feedback; database constraints remain necessary to protect invariants when requests arrive via other paths or race concurrently.

With Java primitive `long`, a missing JSON field binds to default `0`, which `@Positive` then rejects. If you need to distinguish "missing field" from `0`, use `Long` and add `@NotNull`.

## 9. Business Service and Transaction Boundary

Duplicate reference exception:

~~~java
package com.acme.orders.application;

public class OrderAlreadyExistsException
        extends RuntimeException {

    public OrderAlreadyExistsException(String clientReference) {
        super("Order already exists for client reference: "
            + clientReference);
    }
}
~~~

Service:

~~~java
package com.acme.orders.application;

import com.acme.orders.api.CreateOrderRequest;
import com.acme.orders.api.OrderResponse;
import com.acme.orders.persistence.OrderEntity;
import com.acme.orders.persistence.OrderRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderResponse create(CreateOrderRequest request) {
        if (orders.existsByClientReference(
                request.clientReference())) {
            throw new OrderAlreadyExistsException(
                request.clientReference()
            );
        }

        OrderEntity entity = new OrderEntity(
            UUID.randomUUID().toString(),
            request.customerId(),
            request.clientReference(),
            request.amountMinor(),
            Instant.now()
        );

        OrderEntity saved = orders.saveAndFlush(entity);

        return toResponse(saved);
    }

    @Transactional(readOnly = true)
    public OrderResponse getById(String id) {
        OrderEntity entity = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        return toResponse(entity);
    }

    private OrderResponse toResponse(OrderEntity entity) {
        return new OrderResponse(
            entity.getId(),
            entity.getCustomerId(),
            entity.getClientReference(),
            entity.getStatus().name(),
            entity.getAmountMinor()
        );
    }
}
~~~

`saveAndFlush` pushes SQL to the database inside the active transaction so constraint violations surface early; **flush is not commit**. The Spring-managed transaction still commits when the transactional method completes successfully. If commit fails, a success response cannot be considered a valid result.

The `existsByClientReference` check improves duplicate error messages in sequential scenarios, yet two concurrent requests can still both observe "does not exist". The PostgreSQL unique constraint is the final safeguard. Production code should map the specific constraint `uk_orders_client_reference` to HTTP 409; avoid turning every `DataIntegrityViolationException` into a duplicate error if the application enforces other constraints.

## 10. Controller and HTTP Exception Mapping

Not-found exception:

~~~java
package com.acme.orders.application;

public class OrderNotFoundException extends RuntimeException {

    public OrderNotFoundException(String id) {
        super("Order not found: " + id);
    }
}
~~~

Controller:

~~~java
package com.acme.orders.api;

import com.acme.orders.application.OrderService;
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse created = service.create(request);

        return ResponseEntity
            .created(URI.create("/api/orders/" + created.id()))
            .body(created);
    }

    @GetMapping("/{id}")
    public OrderResponse getById(@PathVariable String id) {
        return service.getById(id);
    }
}
~~~

Illustrative exception handler:

~~~java
package com.acme.orders.api;

import com.acme.orders.application.OrderAlreadyExistsException;
import com.acme.orders.application.OrderNotFoundException;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderAlreadyExistsException.class)
    ResponseEntity<Map<String, String>> duplicate(
            OrderAlreadyExistsException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of("code", "order_already_exists"));
    }

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<Map<String, String>> notFound(
            OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(Map.of("code", "order_not_found"));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, String>> invalidRequest(
            MethodArgumentNotValidException ex) {
        return ResponseEntity.badRequest()
            .body(Map.of("code", "validation_failed"));
    }
}
~~~

To handle races on the unique constraint, add a handler targeting the known constraint or translate the exception at the persistence boundary. Constraint-name parsing can depend on the database/driver; test against real PostgreSQL and avoid catching all integrity errors under one code if doing so breaks the contract.

## 11. Why Use Real PostgreSQL in Integration Tests?

An embedded database can differ from PostgreSQL regarding:

- SQL dialect, identity/UUID/timestamp behavior.
- Unique/check constraints and error details.
- Transaction isolation, locking behavior, and concurrency.
- Indexes, JSONB, extensions, collation, and query planner.
- Migration scripts and driver behavior.

Testcontainers lets JUnit run a version-pinned PostgreSQL image, spinning up a disposable database for the test scope. This runs migrations and repositories against an engine much closer to production.

### 11.1. Required Dependencies

A Gradle/Maven project needs compatible dependencies for:

- `spring-boot-starter-web`
- `spring-boot-starter-validation`
- `spring-boot-starter-data-jpa`
- `org.postgresql:postgresql`
- `org.flywaydb:flyway-core` (and the database-specific module if required by the Flyway version)
- `spring-boot-starter-test`
- `org.testcontainers:junit-jupiter`
- `org.testcontainers:postgresql`

Manage versions via Spring Boot dependency management/Testcontainers BOM compatible with the project. Never mix Testcontainers/JUnit/Spring versions arbitrarily; compile/runtime incompatibilities can prevent test discovery or break the container extension.

### 11.2. Do Not Hardcode PostgreSQL Ports on CI Machines

Testcontainers maps ports dynamically. Retrieve the URL/username/password from the container itself via dynamic properties; never assume the container always listens on `localhost:5432`. CI requires a Docker-compatible runtime and permission to access the Docker daemon.

## 12. Spring TestContext + Testcontainers Setup

The full test uses `SpringBootTest` with `webEnvironment = RANDOM_PORT`, a static PostgreSQL container in the class, and `DynamicPropertySource`:

~~~java
package com.acme.orders;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ActiveProfiles("test")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.jpa.hibernate.ddl-auto=validate",
        "spring.flyway.enabled=true"
    }
)
class OrderContextSmokeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void applicationContextStartsWithPostgres() {
        // Context startup and migrations must finish before test execution.
    }
}
~~~

Spring TestContext boots the embedded server and application beans; the Testcontainers extension manages PostgreSQL's lifecycle. `DynamicPropertySource` supplies the container coordinates before the context initializes the DataSource.

### 12.1. Container Lifecycle and Spring Context Cache

Spring can cache `ApplicationContext` for reuse across test classes with equivalent configurations. If a container stops while a cached context still holds a DataSource pointing to it, subsequent test classes can fail with connection refused.

Options to consider:

- Keep the container alive long enough for cached contexts (managed suite-level/singleton lifecycle).
- Separate context/cache keys by dependency configuration.
- Use `DirtiesContext` deliberately if a class terminates a container whose context cannot be reused.
- Run test groups with a unified container/context lifecycle.

Do not scatter `DirtiesContext` everywhere: rebuilding contexts and rerunning migrations slows the suite down. Conversely, never reuse a context whose backing dependency is gone just to save a few seconds.

### 12.2. Readiness at the Right Layer

`PostgreSQLContainer` waits for the database to be ready per Testcontainers' wait strategy. Spring context refresh and Flyway migrations follow. Once the JUnit test method begins, context startup is already complete. Tests do not need `Thread.sleep` to wait for migrations; if migrations fail, context startup must fail.

### 12.3. Docker Is a Real Test Dependency

If CI lacks a Docker-compatible runtime, the container cannot start. Never silently skip the integration suite and mark the gate as passing. CI should provision an appropriate runner or report the test environment unavailable. In a lesson requiring real PostgreSQL, missing Docker means missing evidence.

## 13. Writing an Integration Test Through Real HTTP

The test sends requests via `TestRestTemplate`, checks the HTTP response, and queries the database via `JdbcTemplate`.

~~~java
package com.acme.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.orders.api.CreateOrderRequest;
import com.acme.orders.api.OrderResponse;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ActiveProfiles("test")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String ownedReference;

    @AfterEach
    void cleanOwnedOrder() {
        if (ownedReference != null) {
            jdbc.update(
                "DELETE FROM orders WHERE client_reference = ?",
                ownedReference
            );
        }
    }

    @Test
    void createsOrderThroughHttpControllerServiceAndPostgres() {
        ownedReference = "it-" + UUID.randomUUID();

        CreateOrderRequest request = new CreateOrderRequest(
            "customer-100",
            ownedReference,
            259900
        );

        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders",
                request,
                OrderResponse.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        OrderResponse body = response.getBody();
        assertThat(body.clientReference()).isEqualTo(ownedReference);
        assertThat(body.customerId()).isEqualTo("customer-100");
        assertThat(body.status()).isEqualTo("CREATED");
        assertThat(body.amountMinor()).isEqualTo(259900);

        assertThat(response.getHeaders().getLocation())
            .isNotNull();
        assertThat(response.getHeaders().getLocation().toString())
            .endsWith("/api/orders/" + body.id());

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE client_reference = ?
            """,
            Integer.class,
            ownedReference
        );

        assertThat(count).isEqualTo(1);
    }
}
~~~

This is the self-contained version of the test class: container and dynamic properties live directly inside the class. If multiple classes share the same database setup, they can be extracted into a base class as shown next; in that case, remove the duplicate fields/methods here.

This test verifies that:

- The HTTP request passes through the embedded server.
- Request JSON binds to the DTO.
- Controller invokes the service and response serializes properly.
- Service/repository writes to PostgreSQL.
- The row committed and is readable by the test thread via JDBC.
- Response body and Location reflect the created resource.

## 14. Organizing a Shared Database Base Class in Test Scope

If multiple integration test classes need the same wiring, a base class can be extracted. Example:

~~~java
package com.acme.orders;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
public abstract class PostgresIntegrationTestBase {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }
}
~~~

Test classes extend the base class and share the static container lifecycle under the JUnit/Testcontainers extension. However, verify exact lifecycle behavior across subclasses, context caching, and test parallelism; do not assume a static container in a base class is automatically managed properly under every runner configuration. Another option is composition/a suite-level container manager with clear ownership.

To keep the lab simple, container and dynamic properties can stay directly inside `OrderHttpIntegrationTest`; avoid declaring them in both a base class and a subclass.

## 15. Testing Validation and Confirming No Data Is Written

Test a request missing customer ID:

~~~java
@Test
void rejectsInvalidRequestBeforePersistingOrder() {
    ownedReference = "it-invalid-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        " ",
        ownedReference,
        259900
    );

    ResponseEntity<String> response =
        http.postForEntity(
            "/api/orders",
            request,
            String.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE client_reference = ?",
        Integer.class,
        ownedReference
    );

    assertThat(count).isZero();
}
~~~

This test verifies validation is enforced at the HTTP boundary before the service creates a row. It also checks for absence of database side effects. Never assert only status 400: a buggy controller could return 400 after the service already wrote data if validation sits at the wrong layer.

Additional cases to add:

- `customerId` is null/blank.
- `clientReference` is empty or exceeds length limit.
- `amountMinor` is 0 or negative.
- Malformed JSON.
- Unsupported Content-Type.

Each test uses a distinct reference when inspecting database state. When a request cannot bind JSON, no valid `clientReference` exists; assert no rows were added against a test-specific correlation/DB count baseline rather than wiping the whole table.

## 16. Testing Duplicate Requests and the Unique Constraint

~~~java
@Test
void rejectsDuplicateClientReferenceWithoutCreatingSecondOrder() {
    ownedReference = "it-duplicate-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        "customer-200",
        ownedReference,
        12500
    );

    ResponseEntity<OrderResponse> first =
        http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

    assertThat(first.getStatusCode()).isEqualTo(HttpStatus.CREATED);

    ResponseEntity<String> second =
        http.postForEntity(
            "/api/orders", request, String.class
        );

    assertThat(second.getStatusCode())
        .isEqualTo(HttpStatus.CONFLICT);

    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE client_reference = ?",
        Integer.class,
        ownedReference
    );

    assertThat(count).isEqualTo(1);
}
~~~

The test above verifies sequential duplication. It does not yet induce a race between two concurrent requests. The unique constraint remains essential because check-then-insert in the service is non-atomic under two competing requests. To test races, fire two parallel HTTP requests behind a barrier with the same `clientReference`, verifying only one transaction inserts a row while the other maps to 409 for that specific constraint.

## 17. Testing GET: HTTP Response Matches Database

~~~java
@Test
void readsPersistedOrderThroughHttp() {
    ownedReference = "it-read-" + UUID.randomUUID();

    CreateOrderRequest request = new CreateOrderRequest(
        "customer-300",
        ownedReference,
        8800
    );

    ResponseEntity<OrderResponse> created =
        http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(created.getBody()).isNotNull();

    String id = created.getBody().id();

    ResponseEntity<OrderResponse> read =
        http.getForEntity(
            "/api/orders/" + id,
            OrderResponse.class
        );

    assertThat(read.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(read.getBody()).isNotNull();
    assertThat(read.getBody().id()).isEqualTo(id);
    assertThat(read.getBody().clientReference())
        .isEqualTo(ownedReference);
    assertThat(read.getBody().amountMinor()).isEqualTo(8800);
}
~~~

This tests across two HTTP requests and committed database state. It catches DTO, persistence, or query mapping bugs. If a GET endpoint reads from a cache/separate read model, state that boundary explicitly; in this lab GET uses the same repository and PostgreSQL source table.

## 18. Testing Not Found and Zero Side Effects

~~~java
@Test
void returnsNotFoundForUnknownOrderId() {
    ResponseEntity<String> response =
        http.getForEntity(
            "/api/orders/" + UUID.randomUUID(),
            String.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.NOT_FOUND);
}
~~~

This case verifies HTTP mapping from `OrderNotFoundException` to 404. Never catch every exception and return 404; database connectivity failures or programming bugs must preserve 5xx classification so incidents are not hidden.

## 19. Transaction Boundary: Why Not Put `@Transactional` on the HTTP Test?

A common mistake is adding `@Transactional` to the test class hoping to roll back data after every method:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class OrderHttpIntegrationTest {
    // ...
}
~~~

With a real HTTP server, requests run on a server thread separate from the test thread. The test-managed transaction opened by Spring Test for the method does not propagate to the server thread. Once the service commits its own transaction, rolling back after the test does not undo that commit.

Consequences include:

- Fixtures inserted by the test thread without committing are invisible to the server thread.
- `EntityManager.flush()` sends SQL without committing the transaction.
- The HTTP request can commit rows even though the test transaction rolls back.
- Kafka listeners/async executors also run on different threads.
- Other tests see leftover data and fail depending on execution order.

**Appropriate approach for this lesson:** do not put an outer `@Transactional` on real HTTP integration tests. Create fixtures via committed transactions; when tests insert data over HTTP, clean up by unique `clientReference`/ID after all related async work finishes. With a disposable DB per class/suite, row cleanup might be skipped, though fixture isolation must still be maintained if test classes share a container.

## 20. Where Should Transaction Rollback Be Tested?

There are two different kinds of assertions:

1. **HTTP workflow:** verify the commit boundary and persisted state after the server handles a request.
2. **Service transaction atomicity:** deliberately trigger an exception after some writes inside the same service transaction and verify all writes roll back.

Do not try to use test-thread rollback to prove server transaction rollback. To test atomicity, design a business operation with multiple writes in one transaction and inject a controlled failure after the first write (via a dedicated test seam/profile). After the HTTP 5xx, query on an independent connection and verify zero partial rows exist. Test hooks must be restricted to the test profile and never alter production semantics.

Example pseudo-flow:

~~~text
HTTP POST /api/orders
  → Controller
  → @Transactional OrderService
  → INSERT order
  → injected failure before second write/commit
  → transaction rollback
  → HTTP error response

Independent JDBC query:
  → no order row
  → no dependent/audit row
~~~

If a test merely sends a negative amount and Bean Validation rejects it before entering the service, that proves validation blocked the write; it **does not** prove rollback of a started transaction.

### 20.1. One Way to Implement a Fault Seam

Inject an interface enabled only in the test profile, e.g., `OrderCreationCheckpoint`, invoked after the first persist. The test implementation throws an exception when the checkpoint is reached. The production implementation is a no-op or omitted from the production profile.

Never add a debug HTTP endpoint just to trigger transaction failures. Fault seams belong at controlled application boundaries, never exposed on the production HTTP contract.

## 21. Fixture Isolation and Safe Cleanup

### 21.1. Use Unique Business Keys

~~~java
String reference = "it-" + UUID.randomUUID();
~~~

Never hardcode `IT-ORDER-1` in a parallel suite. Two tests could insert the same reference, one test could delete the other's row, or trigger unintended duplicate errors.

### 21.2. Clean Up by Owner

~~~java
@AfterEach
void cleanup() {
    if (ownedReference != null) {
        jdbc.update(
            "DELETE FROM orders WHERE client_reference = ?",
            ownedReference
        );
    }
}
~~~

If child tables exist, delete in foreign-key order or design appropriate cascades. Never run `TRUNCATE TABLE orders CASCADE` on a database shared across tests. With async workers, await completion before cleanup; if a worker is still pending, early cleanup can cause FK errors or reappearing rows.

### 21.3. When to Use Transaction-Rollback Fixtures?

Rollback fits repository/service tests where all operations share the same transaction/thread and other processes do not need to see the fixture. For real HTTP, Kafka listeners, or async workers, use committed fixtures and explicit cleanup. Choose according to the boundary actually under test.

## 22. Test Data and Clock: Keeping Tests Deterministic

Do not depend tightly on real wall time in assertions. The entity uses `Instant.now()`; asserting timestamp equality against request creation time can fail due to precision/timezone. Check that the timestamp exists within a reasonable range, or inject `Clock` into the service to control time.

Example service accepting `Clock`:

~~~java
@Service
public class OrderService {

    private final OrderRepository orders;
    private final Clock clock;

    public OrderService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    // ...
    // Instant createdAt = clock.instant();
}
~~~

Production configures `Clock.systemUTC()`; tests can inject a fixed clock when asserting exact timestamps. Never hardcode CI machine timezones. Test data should be synthetic, never real customer information.

## 23. Expanding: Testing HTTP Boundaries and Database Behavior

Once the happy path is stable, add test cases covering business risks:

| Group | Scenario | Assertions |
| --- | --- | --- |
| Validation | Missing field/blank/amount <= 0 | 400; no row |
| Uniqueness | Duplicate reference | 409; exactly one row |
| Persistence | GET after POST | Body matches committed row |
| Not found | Unknown ID | 404 |
| Transaction | Failure between writes | No partial state |
| Concurrency | Two requests with same reference | One succeeds, one conflicts; one row |
| Mapping | Enum/amount/timestamp | DB values and JSON contract match |
| Migration | Context starts with new schema migration | Hibernate validate succeeds |
| Database failure | DB unavailable/constraint violation | Correct error policy; no false success |
| Security (if applicable) | Request missing/wrong principal | 401/403; no row |

Do not cram all scenarios into one long method. Each test should have one primary objective and enough assertions to prove the behavior. Shared setup can use helpers, provided they do not obscure boundaries or transaction ownership.

### 23.1. Race Test for Unique Reference

To test two concurrent requests, use `ExecutorService` and `CountDownLatch`/`CyclicBarrier`:

~~~text
Create one clientReference shared by two concurrent requests.
Both requests wait at a barrier before POST.
Release both requests at once.
Collect both HTTP responses with a bounded timeout.

Expected:
  exactly one response is 201 Created
  exactly one response is 409 Conflict
  database contains exactly one row for clientReference
~~~

This test makes sense only when the production path translates unique constraint races into 409. If it only checks `existsByClientReference` before inserting without translating unique violations, one request may return 500; the test exposes that missing behavior. Never use sleeps to induce races; barriers and timeouts reproduce them deliberately.

## 24. Running Tests in Gradle and Maven

### 24.1. Gradle

If tests live in `src/test/java` and classes are named `*IT`, you need an `integrationTest` task with matching filters; invoking `test` alone may skip `*IT` classes if configured to exclude them.

Illustrative command:

~~~bash
./gradlew clean test integrationTest
~~~

Check task graph output and test reports. If the project configures `check` to depend on `integrationTest`, `./gradlew check` can run both; verify the dependency graph rather than assuming.

### 24.2. Maven Surefire/Failsafe

Surefire typically runs unit tests in the `test` phase; Failsafe runs integration tests in `integration-test` and verifies in `verify` when goals are bound.

Command:

~~~bash
mvn -B clean verify
~~~

Running only `mvn test` may skip integration tests bound to Failsafe. Inspect `target/failsafe-reports` and task/module scope.

### 24.3. Docker and Testcontainers in CI

Runners must provide a Docker-compatible environment. Pin image versions, retain logs when containers fail, and never skip a mandatory integration suite when Docker is unavailable while still marking the pipeline green. CI must distinguish environment unavailability from test assertion failures.

## 25. Diagnosing Failures in HTTP → Controller → Service → Database Tests

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| Connection refused to HTTP port | App server failed to start or context failed | Spring startup logs, random port, context exception |
| Connection refused to PostgreSQL | Container lifecycle/readiness | Container logs, JDBC URL, wait strategy |
| `relation does not exist` | Flyway did not run/wrong schema | Flyway history, current schema, DataSource |
| Unexpected HTTP 400 | JSON binding/validation/content type | Response body, DTO constraints |
| HTTP 409 despite fresh reference | Fixture collision or stale data | Query by reference, cleanup, DB schema |
| HTTP 201 yet row missing | Reading wrong DB/schema or wrong tx contract | JDBC URL, DB name, commit logs |
| Test sees row yet server returns 404 | Uncommitted fixture/snapshot/tenant mismatch | Test transaction, server connection, query params |
| Duplicate rows | Missing unique constraint or bad ID mapping | Migration, constraint, concurrent requests |
| Row persists after test | Server tx committed; test rollback does not cover | Transaction manager/thread boundary |
| Fails only in parallel | Fixed IDs, global cleanup, DB locks | Fixture owner, test order, SQL lock graph |
| Test times out after POST | Server/DB pool saturation or lock wait | HTTP timing, Hikari pending, PostgreSQL locks |

### 25.1. Retaining Failure Evidence

On failure, record:

- Test class/method, CI run ID, commit SHA.
- Request correlation ID and synthetic `clientReference`.
- Sanitized HTTP status/body.
- JDBC URL host/database/schema (never log passwords).
- PostgreSQL container logs and Flyway migration state.
- Transaction/SQL exception and constraint name.
- App startup/first request timestamps.
- JUnit worker/fork if running in parallel.

Do not just rerun until green. Classify the root cause and write a regression test.

## 26. Comprehensive Practice Exercise

### 26.1. Task

Starting from the skeleton in this lesson, implement a complete order flow:

1. Provision a PostgreSQL Testcontainer with a pinned version.
2. Run real Flyway migrations when the Spring context starts.
3. Write the entity/repository and transactional service.
4. Create `POST /api/orders` with validation.
5. Return `201` + `Location` + response DTO.
6. Create `GET /api/orders/{id}` returning `200` or `404`.
7. Map duplicate reference exceptions to `409`.
8. Write an integration test using `RANDOM_PORT` and a real HTTP client.
9. Assert the response and query the DB via an independent `JdbcTemplate`.
10. Test that invalid requests create no rows.
11. Test that duplicate requests create no second row.
12. Test that `GET` returns committed data.
13. Write a concurrency test sending two `POST`s with the same `clientReference`.
14. Write a rollback test with a fault injected after the first write inside the service transaction.
15. Ensure cleanup by fixture owner without truncating the entire table.
16. Run both the individual test and the full suite; verify Docker, migrations, context lifecycle, and reports.

### 26.2. Acceptance Criteria

- Happy path goes through the real HTTP server and persists a row in real PostgreSQL.
- Controller, service, repository, and database boundaries under test are not mocked.
- Response status/header/body are verified.
- DB state is read back after commit from an appropriate connection/transaction.
- Validation failures create zero data.
- Duplicate requests are guarded in both service and DB unique constraint.
- Transaction failures leave zero partial state.
- Distinct fixture IDs and owner-scoped cleanup.
- No fixed sleeps waiting for startup or database readiness.
- CI defines a task running the integration suite and generates corresponding reports.
- Failure logs carry enough metadata to reproduce without leaking secrets.

### 26.3. Self-Assessment Questions

**A.** Why is `@DataJpaTest` insufficient to prove `POST /api/orders` returns `201 Created`?

Because it does not test HTTP routing, controller binding, exception mapping, or server responses. It is suited for testing the JPA slice and database behavior.

**B.** Why does `@Transactional` on the test not roll back an order created through `TestRestTemplate`?

Because the HTTP request executes on a separate server thread/transaction; JUnit's test-managed transaction does not span that transaction.

**C.** Does `saveAndFlush()` mean the database has committed?

No. It flushes SQL within the current transaction; commit happens only when the transaction boundary completes successfully.

**D.** Why check `existsByClientReference` AND enforce a unique constraint?

Two competing requests can both observe the reference as absent. The unique constraint enforces the invariant atomically in the database.

**E.** Why verify both the HTTP response and the database?

The HTTP response verifies the client contract; the database assertion verifies persistence/side effects. A `201` status alone does not prove data was saved properly.

**F.** If an HTTP test fails with `relation does not exist`, should you increase the Awaitility timeout?

No. That indicates a schema/migration/database configuration error; inspect Flyway and DataSource.

## 27. Pre-Merge Review Checklist

- [ ] Test scope matches the HTTP → controller → service → database goal.
- [ ] Uses `SpringBootTest RANDOM_PORT` when a real network server is required.
- [ ] Boundaries under verification are not mocked out.
- [ ] PostgreSQL/Testcontainers image is pinned and Docker is available in CI.
- [ ] Real Flyway migrations run when the Spring context starts.
- [ ] Hibernate uses `validate`, never silently generating a schema diverging from migrations.
- [ ] DTO validation and exception mapping are tested.
- [ ] Service transaction boundaries are explicit.
- [ ] `flush` is not confused with `commit`.
- [ ] Tests do not rely on test-thread rollback for server-side writes.
- [ ] Fixtures are committed before servers/workers read them.
- [ ] Each test uses a unique business reference.
- [ ] Cleanup deletes only rows owned by the test.
- [ ] No global `TRUNCATE`/reset in parallel suites.
- [ ] Happy path asserts status, Location, response body, and DB row.
- [ ] Negative paths assert status and absence of side effects.
- [ ] Duplicate protection includes both service check and DB unique constraint.
- [ ] Concurrency tests use barriers/deadlines, not sleeps.
- [ ] Tests query the DB through the right DataSource/schema without stale snapshots.
- [ ] Container lifecycle is compatible with Spring TestContext caching.
- [ ] CI invokes the proper `integrationTest` or Maven `verify` task.
- [ ] Reports prove tests were discovered and executed.
- [ ] Logs contain sanitized run/test/reference/SQL/HTTP metadata.
- [ ] Failures are classified and backed by regression tests.

## 28. Conclusion

A reliable HTTP integration test must traverse the exact execution path clients use: **HTTP server → controller → service transaction → repository → database commit → HTTP response**. Checking status codes alone is not enough; persisted state must be verified via a transaction/connection capable of seeing the commit. Conversely, querying the DB alone does not prove controller mappings and response contracts are sound.

In this lab, Spring TestContext boots the application, Testcontainers supplies real PostgreSQL, Flyway creates the schema, JUnit sends requests over a random port, and `JdbcTemplate` verifies the outcome. Fixture ownership, transaction boundaries, and cleanup determine whether tests remain stable when executed concurrently in CI.

When expanding to messaging or external services, keep the same discipline: define the boundary to prove, wait on genuine readiness/completion signals, inspect committed side effects, and collect complete evidence. A strong test verifies both **the request path** and **the durable state produced by that request**.
