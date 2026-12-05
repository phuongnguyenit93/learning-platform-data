# End-to-End Tests Through Application Entry Points

> **Chapter:** Test types  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Sending requests through a public entry point of a Spring Modulith application, observing results through a public exit point, and combining this with module boundary verification and a CI quality gate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain end-to-end (E2E) testing **through application entry points** and distinguish it from unit tests, slice tests, `@ApplicationModuleTest`, and cross-module integration tests.
2. Boot the application with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and send real HTTP requests using `TestRestTemplate`.
3. Build a test flow for `orders → event → fulfillment`, traveling from an HTTP request, through transactions and the database, to the consumer module's HTTP response.
4. Write assertions for **eventual consistency** when listeners run asynchronously and receive events only after commit.
5. Use Testcontainers to test against a database close to production, keep fixtures independent, and avoid fixed waits using `Thread.sleep`.
6. Identify what E2E tests **do not prove on their own**: every business case, event durability across restarts, performance, and module dependency boundaries.
7. Place E2E tests, architecture checks via `ApplicationModules.verify()`, and lower-level tests appropriately in a CI quality gate.

**Scope definition for this lesson:** "E2E through application entry points" means the test sends a request through a public entry point (here, the REST API) and observes results through a public exit point. The test traverses all necessary application layers instead of calling services or repositories directly from the test. For web UI applications, a browser E2E test can also exercise the UI; here we focus on **application/API E2E**, excluding browsers and unconnected external systems.

## 2. Why Does Spring Modulith Need E2E Tests?

Spring Modulith helps organize a Spring Boot application into **application modules** with clear boundaries and dependency relationships. Individual modules may pass unit and module tests while the path of a real request still fails—for instance:

- The HTTP adapter fails to validate or convert JSON properly.
- A service is injected incorrectly or lacks a transaction.
- Database migrations, constraints, or mappings cause persistence to fail.
- A module publishes the right event, yet another module's listener is absent from the context.
- A listener runs asynchronously; the client observes too early and sees an incomplete state.
- A read endpoint returns a structure or HTTP status differing from the published contract.

Consider a retail application:

~~~mermaid
flowchart LR
    C["HTTP client<br/>POST /api/orders"] --> W["orders<br/>OrderController"]
    W --> S["orders<br/>OrderManagement"]
    S --> D[("Orders DB")]
    S --> E["OrderPlaced<br/>event"]
    E --> F["fulfillment<br/>event listener"]
    F --> T[("Fulfillment DB")]
    C --> Q["GET /api/fulfillments/{id}"]
    Q --> T
~~~

From an E2E perspective, the **input** is an order creation request; the **expected output** is a `201 Created` response containing `orderId`, and once the event is processed, the fulfillment endpoint returns state `READY` for that exact order.

### Each Test Type Protects a Different Layer

| Test type | Typical entry point | What is proven | What is still missing |
| --- | --- | --- | --- |
| Unit test | Java method | Domain rules, branches, and invariants | Spring wiring, HTTP, database, events |
| Slice test | `MockMvc` or repository in a Spring slice | Web/JPA adapters and related configuration | Full multi-module path |
| `@ApplicationModuleTest` | Module API/beans | Bean wiring, use cases, persistence, publication within bootstrap scope | Real HTTP entry point and modules outside scope |
| Cross-module integration test | Module API bean or event | Producer/consumer collaboration and selected infrastructure | Does not necessarily cross HTTP boundaries |
| **Application/API E2E** | **HTTP on a real port** | Routing, deserialization, validation, services, transactions, database, events, response | May exclude UI/browser, external services, or every production failure mode |
| Architecture verification | `ApplicationModules` model | Valid dependency relationships and module boundaries | Does not verify HTTP or runtime business execution |

What sets this lesson apart is **how the test runs**: the client does not inject `OrderManagement` to call it directly; it sends HTTP requests like a real consumer of the application. Assertions likewise use observable APIs rather than reading internal repositories directly.

## 3. Designing an E2E Scenario with Clear Acceptance Criteria

Suppose the application has two modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderManagement.java                  # module API
│   ├── OrderPlaced.java                      # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── web/OrderController.java          # HTTP entry point
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java              # read API
    └── internal/
        ├── OrderFulfillmentListener.java
        ├── FulfillmentQueryService.java
        ├── web/FulfillmentController.java    # HTTP observation point
        └── persistence/
            ├── FulfillmentTaskEntity.java
            └── FulfillmentTaskRepository.java
~~~

By Spring Modulith's default convention, `orders` and `fulfillment` are two application modules under the root application package. Classes in each module's root package form its default API; classes under `internal` are internal implementation details of that module.

### Behavioral Contract

**Happy path:**

1. Client sends `POST /api/orders` with `customerId` and `amount > 0`.
2. API returns `201` with a positive `orderId`.
3. `orders` persists the order in a transaction and publishes `OrderPlaced`.
4. `fulfillment` receives the event after commit and creates a task.
5. Client calls `GET /api/fulfillments/{orderId}` and eventually receives `200`, the matching `orderId`, and `state = READY`.

**Invalid input flow:** `POST /api/orders` with a blank `customerId` or non-positive `amount` returns `400 Bad Request`.

**Representing asynchronous processing:** In this example, the fulfillment endpoint returns `404` **before the task is created** and `200` **once the task exists**. This is an illustrative contract; a real API might return `202 Accepted` and a `PENDING` status. Tests must follow the chosen contract rather than forcing one universal HTTP code across all applications.

~~~mermaid
sequenceDiagram
    participant Client as E2E HTTP client
    participant HTTP as Orders HTTP
    participant Service as Orders service
    participant DB as Test database
    participant Event as Event infrastructure
    participant Listener as Fulfillment listener
    participant Query as Fulfillment HTTP

    Client->>HTTP: POST /api/orders
    HTTP->>Service: placeOrder(...)
    Service->>DB: save order
    Service->>Event: publish OrderPlaced
    Note over Service,DB: Transaction commits successfully
    HTTP-->>Client: 201 {"orderId": ...}
    Event-->>Listener: receive OrderPlaced after commit
    Listener->>DB: create fulfillment task
    loop Bounded polling
        Client->>Query: GET /api/fulfillments/{id}
        Query->>DB: check task
        Query-->>Client: 404 before READY / 200 when READY
    end
~~~

At runtime, signal ordering can interleave due to schedulers and asynchronous listeners. Never write tests that assume the listener finishes before the `201` response returns.

## 4. Dependencies Needed for HTTP + Database E2E

The example targets **Spring Boot 3.x with `@ServiceConnection` (Boot 3.1+)**, Java 17+, and a compatible Spring Modulith version managed by the project's BOM. With Gradle Kotlin DSL, illustrative dependencies are:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

These lines must be paired with the project's plugins/BOM for version management; they are not a complete `build.gradle.kts`. Testcontainers requires an environment with a compatible container runtime. `@ServiceConnection` configures datasource connectivity from the container, letting tests avoid hardcoding PostgreSQL usernames, passwords, or ports.

`spring-boot-starter-test` provides JUnit infrastructure, HTTP test clients, and AssertJ. The example below uses Awaitility to wait for eventual consistency; if your starter version does not include Awaitility on the test classpath, declare `testImplementation("org.awaitility:awaitility")` at a properly managed version.

In production, use Flyway/Liquibase for schemas. To keep the example self-contained, the E2E test below uses `spring.jpa.hibernate.ddl-auto=create-drop` **in the test only**; never ship this setting to production.

## 5. Building the Illustrative Application

### 5.1. Spring Boot Entry Point

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@EnableAsync` enables the application's asynchronous execution infrastructure. `@ApplicationModuleListener` in the example uses Spring Modulith's listener mechanism, which typically processes events after commit asynchronously in a dedicated transaction. Exact semantics, executors, logging, and retries must be verified against your actual version and configuration.

### 5.2. Public API of orders

**`src/main/java/com/example/shop/orders/OrderManagement.java`**

~~~java
package com.example.shop.orders;

import java.math.BigDecimal;

public interface OrderManagement {
    long placeOrder(String customerId, BigDecimal amount);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

public record OrderPlaced(long orderId) {}
~~~

The `OrderPlaced` type belongs to the `orders` module's public API, allowing consumer modules to depend on the event payload. `orders` never needs to import internal entities or services from `fulfillment`.

### 5.3. Internal Persistence Inside orders

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerId;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal amount;

    protected OrderEntity() {}

    public OrderEntity(String customerId, BigDecimal amount) {
        this.customerId = customerId;
        this.amount = amount;
    }

    public Long getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {}
~~~

### 5.4. Service Executing Transaction and Publishing Event

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.math.BigDecimal;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderManagement {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public long placeOrder(String customerId, BigDecimal amount) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        var saved = repository.save(
                new OrderEntity(customerId, amount));

        long id = saved.getId();
        events.publishEvent(new OrderPlaced(id));

        return id;
    }
}
~~~

The event is published within `placeOrder`'s transaction. The transaction manager completes the commit when the service call through the Spring proxy succeeds. After-commit listeners must not execute side effects for a transaction that ultimately rolls back.

### 5.5. HTTP Entry Point of orders

**`src/main/java/com/example/shop/orders/internal/web/OrderController.java`**

~~~java
package com.example.shop.orders.internal.web;

import java.math.BigDecimal;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.orders.OrderManagement;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderManagement orders;

    OrderController(OrderManagement orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreatedOrderResponse> create(
            @Valid @RequestBody PlaceOrderRequest request) {

        long id = orders.placeOrder(
                request.customerId(),
                request.amount());

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new CreatedOrderResponse(id));
    }

    public record PlaceOrderRequest(
            @NotBlank String customerId,
            @NotNull @DecimalMin("0.01") BigDecimal amount
    ) {}

    public record CreatedOrderResponse(long orderId) {}
}
~~~

Spring MVC routes `POST /api/orders`, parses JSON, runs `@Valid` validation, and serializes the response. The E2E test exercises all of these mechanisms over real HTTP. For invalid data, Bean Validation produces an error response per Spring MVC configuration; the test below only constrains status `400` without assuming a detailed error body format.

## 6. Building the Event-Receiving fulfillment Module

### 6.1. Query API Exposed Outside the Module

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

public interface FulfillmentQueries {
    boolean hasTask(long orderId);
}
~~~

### 6.2. Entity and Repository Owned by fulfillment

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskEntity.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "fulfillment_tasks")
public class FulfillmentTaskEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private Long orderId;

    protected FulfillmentTaskEntity() {}

    public FulfillmentTaskEntity(long orderId) {
        this.orderId = orderId;
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskRepository.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTaskEntity, Long> {

    boolean existsByOrderId(long orderId);
}
~~~

The unique constraint on `orderId` enforces the invariant "no two tasks for the same order" at the database layer. However, `existsByOrderId` followed by `save` still has a race condition under concurrent processing; production requires a proper idempotency and duplicate-handling policy.

### 6.3. Fulfillment Listener

**`src/main/java/com/example/shop/fulfillment/internal/OrderFulfillmentListener.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskEntity;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Component
class OrderFulfillmentListener {

    private final FulfillmentTaskRepository tasks;

    OrderFulfillmentListener(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!tasks.existsByOrderId(event.orderId())) {
            tasks.save(new FulfillmentTaskEntity(event.orderId()));
        }
    }
}
~~~

The `fulfillment` module **depends on the `orders.OrderPlaced` API**, yet `orders` neither imports nor directly calls `fulfillment.internal.OrderFulfillmentListener`. Source-code dependency points `fulfillment → orders`, whereas runtime event flow starts from `orders` and is handled by consumer `fulfillment`.

### 6.4. Read API and HTTP Observation Point

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public boolean hasTask(long orderId) {
        return tasks.existsByOrderId(orderId);
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/web/FulfillmentController.java`**

~~~java
package com.example.shop.fulfillment.internal.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.fulfillment.FulfillmentQueries;

@RestController
@RequestMapping("/api/fulfillments")
class FulfillmentController {

    private final FulfillmentQueries fulfillment;

    FulfillmentController(FulfillmentQueries fulfillment) {
        this.fulfillment = fulfillment;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<FulfillmentResponse> get(
            @PathVariable("orderId") long orderId) {

        if (!fulfillment.hasTask(orderId)) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok(
                new FulfillmentResponse(orderId, "READY"));
    }

    public record FulfillmentResponse(long orderId, String state) {}
}
~~~

This endpoint is the **observable exit point** of the E2E test. In real systems requiring distinction between non-existent orders and orders currently processing, you can model `PENDING`, `READY`, `FAILED` states and matching HTTP contracts; returning `404` before task creation here simply keeps the example concise.

## 7. HTTP E2E Test on a Random Port

### 7.1. Why Use RANDOM_PORT and TestRestTemplate?

`@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` creates the application's Spring context and starts an HTTP server on a random port. `TestRestTemplate` sends requests over the loopback network to that server, verifying HTTP request mapping, Jackson, validation, Spring Security if configured, bean wiring, transactions, and responses.

Difference from `MockMvc`: `MockMvc` processes requests inside a simulated Spring MVC environment and may not start a real HTTP server. It is great for web slices and MVC integration tests, but does not prove network-port communication. Since this E2E scenario chooses a **real server**, it uses `RANDOM_PORT`.

### 7.2. Testcontainers PostgreSQL

Place the test at `src/test/java/com/example/shop/ShopHttpE2ETest.java`.

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestPropertySource(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class ShopHttpE2ETest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Test
    void post_order_eventually_creates_fulfillment_task() {
        var body = Map.of(
                "customerId", "CUS-" + UUID.randomUUID(),
                "amount", new BigDecimal("125.00"));

        var created = http.postForEntity(
                "/api/orders", body, JsonNode.class);

        assertThat(created.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);
        JsonNode createdJson =
                Objects.requireNonNull(created.getBody());

        assertThat(createdJson.has("orderId")).isTrue();
        long orderId = createdJson.path("orderId").asLong();
        assertThat(orderId).isPositive();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() -> {
                    var result = http.getForEntity(
                            "/api/fulfillments/{id}",
                            JsonNode.class,
                            orderId);

                    assertThat(result.getStatusCode())
                            .isEqualTo(HttpStatus.OK);

                    JsonNode resultJson =
                            Objects.requireNonNull(result.getBody());

                    assertThat(resultJson.path("orderId").asLong())
                            .isEqualTo(orderId);
                    assertThat(resultJson.path("state").asText())
                            .isEqualTo("READY");
                });
    }

    @Test
    void rejects_invalid_http_request() {
        var response = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "", "amount", BigDecimal.ZERO),
                JsonNode.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
    }
}
~~~

### 7.3. Why Is This E2E Through Entry Points?

- **Real entry point:** the test sends an HTTP `POST` to the running application on a real port.
- **Real web layer:** the controller is invoked by Spring MVC; Jackson parses JSON and Jakarta Validation enforces constraints.
- **Real service:** the `OrderApplicationService` bean is injected and executed through its transaction proxy.
- **Real database in the test environment:** the PostgreSQL container executes `INSERT` and `SELECT`; JPA entities and mappings are exercised.
- **Real module communication:** `OrderPlaced` is delivered by Spring to `fulfillment`'s listener under real configuration and transactions.
- **Real exit point:** the test calls `GET /api/fulfillments/{id}` to observe persisted data and verify the matching `orderId`.

The most critical part of the assertion is checking **the exact same ID from input through to the end of the flow**. If you merely assert any `200` response, a test can pass on leftover data from another test and miss event-routing failures.

### 7.4. Why Not Inject Repositories into the Test?

Calling `OrderRepository` or `FulfillmentTaskRepository` directly to prepare, trigger, or assert the flow under test bypasses HTTP and module contracts. In this lesson, the test injects only `TestRestTemplate`; both creation and observation paths go through the API.

In real test suites, you may need fixtures or dedicated admin APIs to seed/reset data, but you must clearly separate **test setup steps** from **the E2E behavior being proven**. Do not use internal repositories as your primary assertions when the goal is the external HTTP contract.

## 8. Synchronization, Transactions, and Eventual Consistency

### 8.1. A Published Event Does Not Mean the Consumer Has Finished

In the flow above, the service publishes the event inside a transaction. `@ApplicationModuleListener` supports transactional and asynchronous listeners; the test may receive `201` before the listener finishes writing to `fulfillment_tasks`. Therefore:

~~~java
// Unreliable when the listener runs asynchronously:
var response = http.getForEntity(
        "/api/fulfillments/{id}", JsonNode.class, orderId);
// Asserting status 200 immediately can fail due to timing.
~~~

Instead, the condition must reflect the **eventual target state**:

~~~java
await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            var response = http.getForEntity(
                    "/api/fulfillments/{id}", JsonNode.class, orderId);
            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
        });
~~~

`untilAsserted` retries the assertion until it passes or times out. It does not force the test to wait the full 15 seconds if the task is created sooner. Timeout thresholds should be measured and tuned for your CI environment; overly long timeouts mask bugs, while overly short ones make tests flaky.

### 8.2. Avoid @Transactional on E2E Test Classes

In HTTP-client tests, the server call's transaction is managed inside the server request/service. Annotating the client test method with `@Transactional` **does not wrap the server-side transaction**, because the request is handled on another thread. Never expect this annotation to roll back changes made during an HTTP E2E test.

If a test invokes beans directly instead of over HTTP, `@Transactional` on the test creates an outer transaction that rolls back after the test, preventing `AFTER_COMMIT` listeners from running. Always distinguish clearly between client-test transactions and server-flow transactions.

### 8.3. Failure Scenarios and Observing Negative State

A test structured as "send bad request, immediately hit GET endpoint, see `404`" **is not enough to prove no asynchronous side effect occurred**. To verify that no side effect is produced on rollback, you need a scenario that truly rolls back after beginning a write operation, along with appropriate event/transaction observability and a well-defined observation window.

`rejects_invalid_http_request()` in Section 7 only proves that validation errors translate to `400`. It **does not** claim all side effects were verified; achieving that guarantee requires a dedicated test with suitable data and observation criteria.

## 9. Designing Low-Noise, Reproducible E2E Tests

### 9.1. Test Data Must Have Clear Identity

Use `UUID.randomUUID()` for customer identifiers in requests, capture the `orderId` returned in the response, and assert only the task tied to that `orderId`. Never assume "the first ID is always 1" or "the database is always empty" when a test starts.

If tests run in parallel or reuse containers, isolate schemas, test data, or namespaces per test. Avoid sweeping `DELETE FROM` statements across data belonging to another test group.

### 9.2. Do Not Rely on Fixed Delays

- Use `await().untilAsserted(...)` or an event-waiting mechanism with an explicit timeout.
- Pick a reasonable `pollInterval`; polling every millisecond adds load and can mask race conditions.
- When business logic depends on time, inject a `Clock` to control it in unit/module tests; E2E tests can use deterministic timestamps or a fake clock in the test environment per contract.
- When timeouts happen, preserve listener, transaction, and database logs for investigation rather than merely raising the timeout.

### 9.3. Distinguish Response Codes from Business State

In real systems, creating an order may return `201`, while fulfillment finishes later. **`201` does not imply all downstream workflows are complete**. An API may also return `202 Accepted` for long-running workflows and expose a dedicated status endpoint.

Tests must verify the contract matching the domain: created, accepted, pending, ready, failed, or canceled. Never force every asynchronous workflow to behave synchronously.

### 9.4. Handling Authentication and Authorization

The example assumes an unauthenticated API to focus on test structure. In applications using Spring Security, E2E tests should traverse the test environment's real authentication mechanism: HTTP Basic, valid JWTs issued by a test identity provider, session cookies, or whichever scheme the system supports.

Bypassing security filters in E2E tests removes evidence that real requests are accepted or rejected with the right permissions. Missing-token and insufficient-privilege cases should be tested per the security contract, with test credentials managed separately.

## 10. What Environment Makes E2E Valuable?

E2E fidelity depends on **which infrastructure runs for real** and **which is substituted**. This test uses a real HTTP server, real Spring context, real PostgreSQL in a container, and Spring's in-process event infrastructure.

| Component | In the example | Consequence |
| --- | --- | --- |
| HTTP server | Embedded server on `RANDOM_PORT` | Tests request/response over the network stack |
| Bean wiring | Spring Boot context | Bean, profile, and configuration issues surface |
| Database | PostgreSQL Testcontainers | SQL dialect and constraints close to production PostgreSQL |
| Events | Spring Modulith in-process | Verifies in-JVM communication; does not verify external brokers |
| Browser/UI | None | Does not verify web rendering or user interactions |
| External email/payment services | None | Does not verify side effects on third-party providers |
| Production migrations | Example uses Hibernate DDL | Does not verify real Flyway/Liquibase migrations |

If production uses Flyway/Liquibase, **enable migrations in E2E tests** and remove the example's `ddl-auto=create-drop`. When schemas drift, tests relying on auto-generated JPA DDL can pass while production fails due to broken migrations.

### When External Services Are Involved

When a flow calls a payment gateway, email provider, or message broker, there are three options:

1. Run an equivalent service in Testcontainers when suitable images/infrastructure exist.
2. Use a controlled fake service/server (such as a mock HTTP server) and assert outbound requests over the real protocol; this makes it an **application E2E with simulated boundaries**.
3. Run a small smoke/E2E suite in a staging environment against real sandbox services and dedicated test data.

Never claim "full-system E2E" if critical services were mocked. HTTP-level tests remain valuable, but their scope must be stated clearly so readers understand what the evidence covers.

## 11. Additional E2E Cases Worth Adding

One happy path is a starting point. The test suite should target high-value risks:

| Scenario | Request/condition | Assertion |
| --- | --- | --- |
| Happy path | Create valid order | `201`, valid `orderId`, eventual `READY` for the same ID |
| Validation failure | Missing `customerId`, non-positive amount | `400` and contract-compliant error |
| Result not ready yet | GET fulfillment before task exists | Non-complete status per API contract |
| Not found | GET with invalid/unknown ID | `404` or matching error contract |
| Duplicate event | Consumer receives the same event multiple times | Only one final task, no duplicate side effects |
| Rollback | Failure after starting order write | No committed order and no bogus fulfillment |
| Database constraint | Invalid value/relationship | Error handled consistently without leaking raw SQL exceptions |
| Authorization | Invalid token / insufficient permissions | `401`/`403` per security contract |
| Downstream outage | Consumer or broker unavailable | Retries, error states, and operational observability work as designed |

### Retries and Idempotency

A listener receiving the same `OrderPlaced` twice may attempt to create the task twice. A unique constraint guards against duplicates at the database level, yet checking `existsByOrderId` then calling `save` still suffers from a race condition when two listeners execute concurrently. Reliable systems typically need idempotent database operations and proper duplicate-handling mechanisms.

With Spring Modulith's event publication registry, durability of unprocessed events, retries, and resubmission depend on the specific persistence adapter and configuration. An E2E test running inside a single JVM **does not prove** events survive restarts. If event durability is a requirement, test failure recording, publication persistence, restart, and continued processing separately.

## 12. Passing E2E Still Needs Architecture Verification

Suppose `fulfillment` directly accesses an internal entity:

~~~java
// Import violating application module boundaries:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Because a Java class can be `public`, this code can compile and the E2E test still passes. Yet under Spring Modulith's package model, `orders.internal` is not part of `orders`'s public API.

Dedicated architecture test:

**`src/test/java/com/example/shop/ArchitectureVerificationTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void modules_respect_dependency_rules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks the architectural model, dependencies, and module boundaries verifiable by Spring Modulith. When restricting dependency directions, an application can declare `@ApplicationModule(allowedDependencies = ...)` or named interfaces per design.

**Distinguishing the evidence:**

- E2E tests answer: *Does a real request achieve the expected public outcome?*
- Architecture verification answers: *Do modules obey allowed dependencies and APIs?*

Only a suite containing both prevents bugs from being patched by breaking architectural boundaries while keeping the happy path green.

## 13. CI Quality Gate for Spring Modulith

Do not force every small change to rely solely on one large E2E test. A well-structured quality gate combines fast tests that catch bugs close to their source with integration tests that catch wiring issues:

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit tests"]
    U --> S["Slice tests"]
    S --> A["ApplicationModules.verify()"]
    A --> M["Application module tests"]
    M --> E["HTTP E2E tests"]
    E --> G{"All mandatory<br/>gates pass?"}
    G -- "Yes" --> Merge["Allow merge"]
    G -- "No" --> Fix["Fix / re-run"]
~~~

| Quality gate layer | Typical defects caught | Execution cost |
| --- | --- | --- |
| Unit tests | Formulas, conditions, edge cases | Low |
| Slice tests | HTTP mapping, validation, JPA queries | Low to moderate |
| Architecture verification | Wrong-direction dependencies, internal API bypasses | Usually low |
| `@ApplicationModuleTest` | In-module wiring and use cases | Moderate |
| Cross-module integration | Listeners, databases, after-commit transactions | Moderate to high |
| HTTP E2E via entry points | Request/response contracts and application flows | Higher, needs server and possibly containers |

**In CI, ensure:**

- A compatible container runtime is available if running Testcontainers, with controlled PostgreSQL image versions.
- JUnit tests are discovered by Gradle/Maven; if splitting test suites, mark critical E2E jobs as merge blockers.
- Avoid hardcoded HTTP ports; `RANDOM_PORT` reduces conflicts in parallel runs.
- Preserve server, listener, and database logs on test timeouts; include transaction/order IDs clearly in logs when correlation IDs exist.
- Clean up test data or isolate schemas/containers so jobs can rerun cleanly without stale data interference.
- Tune timeouts and container resources based on real CI metrics rather than raising limits indefinitely.
- Never let flaky E2E failures become an excuse to disable the quality gate; investigate dependencies on timing, networking, fixtures, and shared state.

If an E2E suite becomes large and slow, you can keep **a core set of essential business flows** as merge blockers and run the rest on a schedule. Suite-splitting decisions must follow business risk; architecture checks and core unit/module tests should still run on every pull request.

## 14. Diagnosing E2E Failures

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| `POST` returns `404` | Wrong mapping or context path | Inspect controller mappings and actual URL |
| `POST` returns `400` on valid data | Mismatched JSON fields, validation, or content type | Inspect payload and binding errors |
| `POST` returns `401`/`403` | Security filters active | Use valid test credentials/roles |
| Spring context fails to start | Missing bean, module config, or database setup | Read startup exception root cause |
| `201` returned but never reaches `READY` | Listener not registered, transaction failed to commit, or event failed | Check listener bean, executor, transactions, and logs |
| `READY` appears intermittently | Polling starts too early, short timeout, or CI resource starvation | Observe conditions and tune polling with data |
| H2 passes, PostgreSQL fails | Different schema, dialect, or constraints | Test with a production-like database |
| Response comes from another order | Duplicate fixtures or shared state | Scope assertions strictly by the exact `orderId` |
| Tests pass while `verify()` fails | Module dependency rule violation exists | Fix API/imports; keep the architecture gate |
| Test hangs shutting down context | Executor, connection pool, or container cleanup stuck | Inspect bean lifecycles and thread dumps |

A timeout error does not automatically mean "the event did not run": the event may have arrived while the listener transaction rolled back, data failed to commit, the API queried the wrong ID, or a database connection failed. Ensure logs are detailed enough to pinpoint which segment of the execution chain broke.

## 15. Hands-On Exercises

### Exercise A — Creating Your First E2E Test

Build the `orders` and `fulfillment` modules as in the example, then create `ShopHttpE2ETest`:

1. Start Spring Boot on `RANDOM_PORT`.
2. Send `POST /api/orders` with a unique `customerId` and positive `amount`.
3. Assert `201` along with `orderId`.
4. Poll `GET /api/fulfillments/{orderId}` until `READY` appears.
5. Verify `orderId` matches between both HTTP responses.

**Pass criteria:** Removing the listener annotation or breaking the event mapping causes the E2E test to fail within the configured timeout.

### Exercise B — Validation and Error Contracts

Add tests sending requests with a missing `customerId`, zero amount, missing JSON fields, or wrong data types. Verify status codes and error bodies per the API contract. Explain the difference between errors rejected in Spring MVC and domain errors thrown from the service.

### Exercise C — Eventual Consistency

Try replacing `await().untilAsserted(...)` with an immediate `GET` assertion right after `POST`. Observe why the test might pass on one machine yet fail in another environment. Restore conditional waiting and record actual execution times to pick a sensible timeout.

### Exercise D — Database Migrations

Replace Hibernate's `ddl-auto=create-drop` with your project's migration mechanism. Run the E2E test against PostgreSQL Testcontainers and add a test case checking a unique constraint. Explain why running against H2 can miss SQL/schema differences.

### Exercise E — Architecture Verification

Run `ApplicationModules.of(ShopApplication.class).verify()`. Intentionally introduce an import from `fulfillment` to `orders.internal.persistence` on a practice branch to observe the architecture failure, then restore it using the `orders` API. Compare this failure with an HTTP E2E failure.

### Self-Assessment Questions

- Why is a test that calls `OrderManagement.placeOrder(...)` directly not yet an E2E test **through HTTP entry points**?
- Why does a `POST` returning `201` not prove `fulfillment` has finished processing the event?
- If a test runs with a fake payment gateway, can you conclude production payments will succeed?
- Why shouldn't `@Transactional` on a client test be assumed to roll back data written by the HTTP server?
- If E2E passes while `ApplicationModules.verify()` fails, should the quality gate allow merging?

## 16. Key Takeaways

**End-to-end tests through application entry points** must run from a public request to a public outcome, passing through real components within the scope under verification. In Spring Modulith, a high-value test submits an HTTP order creation request, lets `orders` commit and publish `OrderPlaced`, then waits for `fulfillment` to create its task and observes the state over HTTP. For asynchronous processing, tests must wait on an achieved condition within a bounded timeout while keeping data independent and environments reproducible.

Do not equate E2E tests with architecture verification. `@SpringBootTest(RANDOM_PORT)` verifies the behavior of the selected HTTP path; `@ApplicationModuleTest` verifies module-scoped behavior; `ApplicationModules.verify()` verifies dependency rules. Combine them with unit, slice, database, and event reliability tests in a **CI quality gate** to prevent both regressions and broken module boundaries.
