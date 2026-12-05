# Multi-Module Integration Tests

> **Chapter:** Test types  
> **Training Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries, dependencies, event behavior, databases, and CI quality gates.  
> **Lesson Focus:** Testing **a business flow spanning at least two application modules** with real beans, transactions, and events; clearly distinguishing integration test evidence from structural verification via `ApplicationModules.verify()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify when a behavior requires a **cross-module integration test**, rather than only unit tests, slice tests, or a single-module `@ApplicationModuleTest`.
2. Design a test that goes through the event-publishing module's public API and the event-consuming module's API.
3. Verify the flow: **write data → commit transaction → deliver event → process in consumer module → observe outcome**.
4. Write tests with bounded wait conditions for asynchronous listeners instead of relying on `Thread.sleep(...)`.
5. Choose the context scope between `@ApplicationModuleTest` and `@SpringBootTest` based on module dependency direction.
6. Isolate test data, recognize differences between H2 and production databases, and place appropriate tests into a CI quality gate.
7. Explain why passing integration tests still do not replace `ApplicationModules.verify()`.

**Context:** Spring Modulith divides a Spring Boot application into application modules with APIs and directed dependencies. A module may work properly when tested alone yet fail when communicating with another module because events are mishandled, transactions have not committed, listeners are not registered, payloads are incompatible, or persistence settings mismatch.

## 2. When Do You Need a Multi-Module Integration Test?

Consider a retail application with two modules:

- `orders`: receives an order creation request, persists the order, and publishes an `OrderPlaced` event.
- `fulfillment`: receives `OrderPlaced` and creates a fulfillment task.

The flow to prove:

~~~mermaid
sequenceDiagram
    participant Test as Integration test
    participant Orders as orders API
    participant DB as Database
    participant Event as Spring event infrastructure
    participant Fulfillment as fulfillment listener
    participant Query as fulfillment API

    Test->>Orders: placeOrder(customerId, amount)
    Orders->>DB: INSERT order
    Orders->>Event: publish OrderPlaced
    Orders-->>Test: orderId
    Note over Orders,Event: orders transaction commits
    Event-->>Fulfillment: deliver event after commit
    Fulfillment->>DB: INSERT fulfillment_task
    Test->>Query: hasTask(orderId)
    Query->>DB: SELECT task
    Query-->>Test: true
~~~

A **unit test** of `OrderService` can confirm the method calls the event publisher. A **module test** of `orders` with `PublishedEvents` can confirm the event is published with the right payload. However, neither proves that `fulfillment`'s listener bean is present in the Spring context, receives the event after commit, persists data, and lets the result be queried back.

A cross-module integration test must observe the **end-of-flow outcome**, such as the appearance of a `fulfillment_task` corresponding to the `orderId` returned from the `orders` API.

### Distinguishing Test Layers

| Test type | Question answered | Spring scope |
| --- | --- | --- |
| Pure Java unit test | Are business rules and decisions right? | No context needed |
| Slice test | Do HTTP/JPA/JSON adapters obey their technical contracts? | Context for one slice |
| `@ApplicationModuleTest` | Do beans in the module and selected dependencies collaborate properly? | One module and dependencies per mode |
| Cross-module integration test | Does a behavior crossing multiple modules produce the right real outcome? | Involved modules, transactions, events, test infrastructure |
| `ApplicationModules.verify()` | Are module dependency relationships and API boundaries valid? | Architectural model check |
| End-to-end test | Does the flow from system entry to final output meet the contract? | May include HTTP server, broker, and external services |

Cross-module integration tests **do not necessarily** require starting an HTTP server or using every production service. Choose the smallest scope that is faithful enough to prove the flow under test.

## 3. Designing Module Boundaries for the Example

Suppose the root application package is `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/                                # orders module
│   ├── OrderManagement.java              # public API
│   ├── OrderPlaced.java                  # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/                           # fulfillment module
    ├── FulfillmentQueries.java           # public API
    └── internal/
        ├── OrderFulfillmentListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTaskEntity.java
            └── FulfillmentTaskRepository.java
~~~

Under Spring Modulith's default module model, direct subpackages of the application root are typically application modules. Classes in a module's root package form its default API; the `internal` package holds implementation details that other modules must not arbitrarily reference.

~~~mermaid
flowchart LR
    A["orders<br/>OrderManagement"] --> E["OrderPlaced<br/>API event"]
    E --> L["fulfillment<br/>OrderFulfillmentListener"]
    L --> F["fulfillment<br/>FulfillmentTaskRepository"]
    L -. "event creates a type dependency<br/>from fulfillment<br/>to orders API" .-> A
~~~

The **source-code** dependency in this example is `fulfillment → orders`, because `fulfillment`'s listener references `orders.OrderPlaced`. Runtime data flow begins in `orders` and ends in `fulfillment`, yet publishing the event **does not require** `orders` to import any internal classes from `fulfillment`.

This distinction matters when choosing test scope: if you bootstrap only `orders`, `fulfillment`'s listener will generally **not be present** in the context.

### API Rules to Maintain

- The `fulfillment` module uses only the published `orders.OrderPlaced` event type.
- The cross-module test invokes `OrderManagement` and `FulfillmentQueries` rather than reading either module's internal repository directly.
- JPA entities and repositories do not become public module DTOs.
- Verify disallowed dependencies with `ApplicationModules.verify()` in a separate test.

## 4. Sample Application Code: Two Modules Connected by Events

The example uses Java 17+, Spring Boot 3.x, Spring Data JPA, a compatible Spring Modulith version, and a test database. The snippets below are **illustrative** source files, not code committed to the current repository.

### 4.1. Application Bootstrap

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

`@EnableAsync` enables infrastructure for asynchronous listeners in this example. When using `@ApplicationModuleListener`, understand the exact semantics of your Spring Modulith version: this annotation supports transactional event handling, typically with asynchronous execution and a dedicated transaction. Check your executor, transaction manager, and event publication registry configuration in real deployments.

### 4.2. The orders Module API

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

public record OrderPlaced(long orderId, String customerId) {}
~~~

`OrderPlaced` is an **internal integration event of the Modulith application**: consumer modules are permitted to depend on event types belonging to the `orders` API. The payload carries only the data needed by consumers; do not expose JPA entities or private persistence structures.

### 4.3. JPA Persistence for orders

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

    public String getCustomerId() {
        return customerId;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {}
~~~

These types are `public` for framework convenience and for use by classes in internal subpackages of the same module, but they are **not API types permitted for reference by other modules**.

### 4.4. Application Service Publishing an Event Inside a Transaction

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

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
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

        var saved = orders.saveAndFlush(
                new OrderEntity(customerId, amount));

        long id = saved.getId();
        events.publishEvent(new OrderPlaced(id, customerId));
        return id;
    }
}
~~~

`@Transactional` opens a transaction when the method is called through the Spring proxy. `saveAndFlush(...)` ensures the entity is synchronized with the database within the current transaction, though **flushing does not mean committing**. A transaction is only committed once the method completes and the transaction manager finishes committing.

The event is published inside the transaction. With an after-commit listener, the listener only begins downstream business work once the order-creation transaction has committed; this prevents the consumer module from processing data from a transaction that ultimately rolls back.

### 4.5. The fulfillment Module API

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

public interface FulfillmentQueries {
    boolean hasTask(long orderId);
}
~~~

The test observes the outcome through this **consumer API**; it does not need to import `FulfillmentTaskRepository`.

### 4.6. Persistence for fulfillment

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

    public Long getOrderId() {
        return orderId;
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

The `orderId` column has a unique constraint to guard against creating multiple tasks for one order at the database level. In production, you must still design for **duplicate events and concurrent contention**: a check-then-insert alone does not guarantee idempotency when two listeners execute concurrently.

### 4.7. Fulfillment Listener and Query Service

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

**Core integration point:** `orders` only publishes `OrderPlaced`, while `fulfillment` registers its own listener and manages its own data. With `@ApplicationModuleListener`, the application may process the event asynchronously after commit in its own transaction, depending on version/configuration. Therefore, the integration test **must not assume the task already exists the instant `placeOrder(...)` returns**.

Note on reliability: `@ApplicationModuleListener` declares event-handling semantics; actual persistence, replay, and retry capabilities of event publications also depend on the configured event publication registry and persistence adapter. Never treat a successful publish as proof that the event will survive every restart.

## 5. Writing an Integration Test for the orders → fulfillment Flow

### 5.1. Configuring Test Dependencies

In a project using Gradle Kotlin DSL with a compatible Spring Boot/Spring Modulith version manager, illustrative dependencies are:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testRuntimeOnly("com.h2database:h2")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`spring-boot-starter-test` commonly includes JUnit Jupiter, AssertJ, and Awaitility in current Spring Boot versions. If your project excludes Awaitility, add the dependency explicitly. Do not specify arbitrary library versions if your project's BOM already manages them.

This example uses in-memory H2 to illustrate the mechanism; when testing production SQL dialects or migrations, see Section 7 on Testcontainers.

### 5.2. Test Initializing Both Modules

Place the test in the root application package to test the full-context integration flow. The example below **does not** start an HTTP server, because the goal is the collaboration of Spring beans, event infrastructure, and database.

**`src/test/java/com/example/shop/OrdersFulfillmentIntegrationTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.awaitility.Awaitility.await;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderManagement;
import com.example.shop.fulfillment.FulfillmentQueries;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:cross_module_test;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrdersFulfillmentIntegrationTest {

    @Autowired
    OrderManagement orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void creates_fulfillment_task_after_order_is_committed() {
        String customerId = "CUS-" + UUID.randomUUID();

        long orderId = orders.placeOrder(
                customerId, new BigDecimal("125.00"));

        assertThat(orderId).isPositive();

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() ->
                        assertThat(fulfillment.hasTask(orderId)).isTrue());
    }

    @Test
    void rejects_invalid_amount_without_creating_order() {
        assertThatThrownBy(() -> orders.placeOrder(
                "CUS-INVALID", BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("amount must be positive");
    }
}
~~~

**Explanation of the first test:**

1. `@SpringBootTest` loads the modules into the Spring Boot application context, including producer `orders` and consumer `fulfillment`.
2. `orders.placeOrder(...)` goes through the Spring proxy, persists data via JPA, publishes the event, and completes the transaction.
3. The event infrastructure delivers the event to `fulfillment`'s listener according to configured semantics.
4. The listener creates the task in the test database.
5. `FulfillmentQueries.hasTask(orderId)` reads the result from the consumer module.
6. Awaitility retries the assertion until it succeeds or 10 seconds elapse. If the listener fails to run, event mapping breaks, or persistence fails, the test fails with assertion/timeout details.

The 10-second limit is **only an illustrative threshold** and should be chosen based on CI environment stability and actual execution times. Never raise timeouts endlessly to mask bugs. If tests frequently approach this limit, inspect thread pools, transactions, database contention, and event logs.

**Why not use `Thread.sleep(1000)`?** One second may be too short on a busy CI runner and needlessly slow on a fast machine. `await().untilAsserted(...)` observes the actual completion condition and fails deterministically when unmet.

**Why not annotate the test class with `@Transactional`?** The test would open a transaction around `placeOrder` and roll it back when the test finishes. In that case, an *after-commit* listener never gets to run as in real execution. Omitting `@Transactional` on the test allows the service-managed transaction to commit.

### 5.3. Evaluating Failure Cases

The second test only proves that invalid input is rejected. It **does not fully prove** that no event was published or no intermediate record was created. To test a rollback after a write has occurred, design a use case that fails **after the write operation**, then inspect both the producer database and consumer side effects according to your transaction policy. Do not intentionally alter production logic just to test a scenario absent from the contract.

If you need to assert the **absence of a task** after a rolled-back transaction during asynchronous processing, the test needs a sound observation strategy: inspect transaction/DB state, check whether any event was published/delivered on rollback, or perform a bounded negative wait designed deliberately. An immediate `false` assertion alone does not prove an event will not arrive shortly afterward.

## 6. When to Use @ApplicationModuleTest Instead of @SpringBootTest

`@ApplicationModuleTest` is a good choice when the test flow fits within **one module and its downstream dependencies**.

~~~java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

// Place the test in the fulfillment module package:
// package com.example.shop.fulfillment;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class FulfillmentWithOrdersTest {
    // The fulfillment module and the modules it directly depends on
}
~~~

This snippet illustrates package placement and configuration and does not replace the full test in Section 5. In this example, `fulfillment` directly depends on `orders` through `OrderPlaced`, so **placing a test in the `fulfillment` package** with `DIRECT_DEPENDENCIES` can be a reasonable way to test both modules together, provided the needed configurations and beans actually fall within the bootstrap scope.

### Three Bootstrap Modes to Understand Clearly

| Mode | Default scope along dependency direction | Impact |
| --- | --- | --- |
| `STANDALONE` | Module containing the test | Fast, ideal for testing a single module |
| `DIRECT_DEPENDENCIES` | Test's module and modules it directly depends on | Lets you test interaction with direct dependencies |
| `ALL_DEPENDENCIES` | Test's module and its transitive dependency chain | Larger context, used when the contract requires multiple dependencies |

**Common pitfall:** `DIRECT_DEPENDENCIES` does not load modules *that depend on* the test's module. If you place the test in `orders` and run `STANDALONE` or `DIRECT_DEPENDENCIES`, the `fulfillment` module (a consumer depending on `orders`) will not be added just because it has a listener for `OrderPlaced`.

Use `@SpringBootTest` when your target is a broad cross-module path or when isolating a separate dependency tree does not accurately reflect the runtime scope you need to verify. Use module tests when you want to keep the context small while still including the exact modules participating in the behavior.

### Comparing Published Events and Processed Side Effects

| Assertion | Required in the test | Meaning |
| --- | --- | --- |
| `PublishedEvents.ofType(OrderPlaced.class)` in producer module test | Modulith test configured to support `PublishedEvents` | Producer published the event |
| `fulfillment.hasTask(orderId) == true` in integration test | Producer, consumer, event dispatch, persistence, and query bean | Event led to an observable outcome in the consumer |
| Publication registry status is completed/retried | Registry + specific persistence adapter | Event delivery management handled it per registry contract |
| No module boundary violations | `ApplicationModules.verify()` | Dependency structure complies with architectural rules |

One assertion does not automatically imply the other rows.

## 7. Testing Real Databases and Infrastructure

H2 works well for concise examples. However, when the real application uses PostgreSQL, MySQL, or another database, integration tests must verify areas H2 cannot represent: data types, schema migrations, unique constraints, transaction isolation, locks, native SQL, and indexes.

### 7.1. Using Testcontainers with a Production-Compatible Database

With Spring Boot supporting `@ServiceConnection`, you can configure a PostgreSQL container in a test with an illustrative snippet like:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersFulfillmentPostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void integration_flow_uses_production_like_database() {
        // Call the orders API and await side effect in fulfillment,
        // similar to the test in Section 5.
    }
}
~~~

Running this example typically requires `spring-boot-testcontainers`, `org.testcontainers:postgresql`, `org.testcontainers:junit-jupiter`, and the PostgreSQL driver. Container and library versions must match project policy, and the CI environment must support a container runtime. This is a **configuration skeleton**; the real test still needs to declare/inject the module APIs and assertions as in Section 5.

Once using a service connection, do not leave the fixed H2 URL from the previous test in place, as it may override the intended datasource. Let the test datasource point to the running container.

### 7.2. Migrations and Transactions

- If production uses Flyway/Liquibase, integration tests should run equivalent migrations rather than relying solely on `hibernate.ddl-auto=create-drop`.
- For after-commit event handling, tests should observe **results after a real commit**.
- When race conditions are possible, unique constraints act as a safeguard, but you also need clear idempotency, retry, and conflict-handling policies.
- If a consumer module writes to a different database or calls an external service, substitute test infrastructure to verify that exact integration point; never assume transactional rollback covers external services.
- Tests must create their own data and avoid relying on unmanaged seed data or execution order.

**Scope warning:** Using Testcontainers with a production-like database increases persistence confidence, but does not automatically simulate production networking, permissions, resource limits, or outages.

## 8. Verifying Event Delivery, Retries, and Idempotency

Happy-path integration tests are not enough for systems with asynchronous events and high reliability requirements. Separate three responsibilities:

1. **Event publication:** producer emits the right payload after business processing.
2. **Event delivery/consumption:** consumer is actually registered, receives the event, and writes its side effect.
3. **Event reliability:** transient failures, retries, duplicate delivery, and restarts are handled per contract.

### 8.1. Checking Payloads and Contracts

For example, `OrderPlaced(orderId, customerId)` may be used by the consumer to create a task. If the producer renames the event, changes its API package, alters field types, or modifies payload contents without updating the consumer, cross-module tests must catch it via observable behavior or build-time compilation failure.

Every public DTO/event should have a clear contract: required fields, versioning when needed, and a migration policy as the system evolves.

### 8.2. Idempotency

Event infrastructure often involves redelivery scenarios. If a listener inserts a new record every time it receives the same event, one order could end up with two tasks.

In this example, `FulfillmentTaskEntity.orderId` has a unique constraint and the listener checks existence before saving. This is **not sufficient** to prevent a race condition when two listeners run concurrently:

~~~text
Listener A: existsByOrderId(id) -> false
Listener B: existsByOrderId(id) -> false
Listener A: INSERT task
Listener B: INSERT task -> unique violation
~~~

A production implementation typically needs an idempotent database operation (upsert or proper duplicate-error handling), event identifiers, and a retry mechanism that avoids duplicate side effects. Additional tests should publish the same event twice and confirm only **one** task exists in the end, while also testing concurrent consumer behavior.

### 8.3. Failures and Retries

If `OrderFulfillmentListener` encounters a database or external-service error, determine:

- Is the event recorded in a durable publication registry?
- Are errors recorded with enough detail for retry/replay?
- Are there retry limits, a dead-letter strategy, or operational alerts?
- Does reprocessing produce duplicate side effects?
- Does the listener's transaction roll back cleanly on failure?

Spring Modulith provides mechanisms to help manage event publications; **actual durability and replay depend on the configured registry adapter**. To verify retry/replay, run tests against the real durable adapter and realistic failure scenarios. In-memory tests observing events inside a single JVM do not prove survival across restarts.

## 9. Verifying Architecture Across Modules

Integration tests can pass even when the source code contains rule-violating dependencies. For instance, suppose a developer lets `fulfillment` directly import:

~~~java
// Example invalid dependency on an internal package of the orders module:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

When the compiler permits access to a `public` class, this import still compiles. Yet under the module model, `orders.internal.persistence` is not part of `orders`'s public API.

Dedicated architecture test:

**`src/test/java/com/example/shop/ArchitectureVerificationTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void modules_obey_dependencies_and_api_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This serves as independent evidence of your Spring Modulith application's architectural boundaries: inter-module dependencies, API accessibility, and the rules enforced by the Modulith model. In architectures with specific dependency constraints, you can declare them with `@ApplicationModule(allowedDependencies = ...)` or named interfaces per project conventions.

**Valid:** `fulfillment` references `orders.OrderPlaced` from the public API.  
**Invalid:** `fulfillment` directly depends on `orders.internal.persistence.OrderEntity`.

Integration tests verify **behavior**; `verify()` verifies **structure**. Both are required to prevent regressions and detect broken module boundaries.

## 10. Common Errors in Multi-Module Integration Tests

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Producer test passes but no task is created | Consumer module not bootstrapped, listener missing from context | Inspect test package, bootstrap mode, and registered beans/listeners |
| Event received but side effect not immediately visible | Asynchronous listener | Use Awaitility with an observable condition |
| Listener does not run in `AFTER_COMMIT` phase | Test wraps a rolled-back transaction; producer never committed | Remove `@Transactional` from the test when testing after-commit; inspect transaction logs |
| Flaky CI test failures | Timing, thread pools, database contention, shared fixtures | Isolate data and observable conditions; inspect executor config |
| Two tasks created for the same order | Duplicate event or race condition | Unique constraints, idempotency, and replay tests |
| H2 passes while PostgreSQL fails | Differences in SQL dialect, migrations, or constraints | Use Testcontainers with the matching database |
| Individual test passes while `verify()` fails | Invalid module dependency present | Fix imports and public APIs; never bypass the architecture gate |
| Missing beans after switching to a module test | Dependency lies outside bootstrap scope | Choose mode matching dependencies or use `@SpringBootTest` |
| Tests are too slow and brittle | Starting infrastructure unrelated to the contract | Narrow module context or split fast/slow suites |
| Test passes yet retries fail to work | Only happy path tested, registry not configured | Add failure/replay integration tests with the real adapter |

**Do not fix every missing-bean error by immediately switching to `@SpringBootTest`.** Verify whether the dependency aligns with module design, then decide how many modules and how much infrastructure the test needs to prove the behavior.

## 11. Designing the Test Suite and CI Quality Gate

A Spring Modulith test suite typically consists of multiple layers with different execution costs:

| Layer | Focus | Appropriate cadence |
| --- | --- | --- |
| Unit tests | Domain logic | Every build/PR |
| Slice tests | Web/JPA/JSON adapters | Every build/PR |
| `@ApplicationModuleTest` | Single-module behavior and wiring | Every PR |
| Architecture verification | Dependency boundaries/direction | Every PR, mandatory |
| Cross-module integration tests | After-commit events, cross-module data | Every PR for critical flows; larger suites can run in separate jobs |
| Production-like infrastructure integration | SQL dialects, brokers, retry/replay | Container-enabled CI, pre-merge/deploy based on risk |

The key to a quality gate is not test count, but **catching the right class of failure**:

- Calculation and validation bugs: unit tests.
- HTTP/JPA adapter bugs: slice tests.
- Module bean wiring and internal use-case bugs: application module tests.
- Cross-module event communication and side-effect bugs: cross-module integration tests.
- Rule-violating dependency bugs: architecture verification.
- Transaction/dialect/broker bugs missed in fake environments: integration tests with matching infrastructure.

### Example Pipeline Organization

~~~mermaid
flowchart LR
    PR["Commit / Pull request"] --> U["Unit & slice tests"]
    U --> A["Architecture verification"]
    A --> M["Module tests"]
    M --> I["Cross-module integration tests"]
    I --> Q{"All mandatory<br/>gates pass?"}
    Q -- "Yes" --> OK["Allow merge"]
    Q -- "No" --> FIX["Fix and re-run"]
~~~

In Gradle/Maven, JUnit tests can run under `test` alongside separately configured tasks/suites. If you split integration tests into a separate job, require that job to pass before merge per project policy. Never let a critical suite get skipped due to naming, tagging, or test-filter changes.

**Reproducibility:** CI needs freshly provisioned test databases, explicit executor/timeout settings, sufficient logs to diagnose events and transactions, and container support when using Testcontainers. Avoid depending on a manually started service on a personal machine.

## 12. Hands-On Exercises

### Exercise 1 — Event Between Two Modules

Create the `orders` and `fulfillment` modules as in the example. Complete a test that verifies:

1. Saving an order with a positive amount.
2. The order commits.
3. The `fulfillment` listener receives `OrderPlaced`.
4. A task is created with the matching `orderId`.
5. The outcome is confirmed via `FulfillmentQueries` within a bounded timeout.

**Pass criteria:** Removing `@ApplicationModuleListener` or deleting the task-saving code causes the test to fail meaningfully.

### Exercise 2 — Comparing Bootstrap Scopes

Write two variants:

- A test in the `orders` package with default `@ApplicationModuleTest`, observing only event publication via `PublishedEvents` where supported.
- A test in the `fulfillment` package with `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` or a root `@SpringBootTest`, asserting the final side effect.

Explain why the first variant does not by itself prove that `fulfillment`'s listener ran.

### Exercise 3 — Rollback and After-Commit

Design a business scenario where the order-creation transaction rolls back **after attempting to write data**. Add tests verifying:

- No order is committed.
- No valid task exists in `fulfillment`.
- The after-commit listener does not process an event from a failed transaction.

Do not use an immediate negative state assertion right after the failing call as the sole proof of an asynchronous event's absence.

### Exercise 4 — Duplicate Events

Publish the same `OrderPlaced` twice with the same `orderId`. Verify only one task exists; then discuss the scenario where two listeners receive the event concurrently and how database unique constraints plus conflict-handling strategies protect idempotency.

### Exercise 5 — Architecture Verification

Run `ApplicationModules.of(ShopApplication.class).verify()`. Temporarily add an import from `fulfillment` to `orders.internal.persistence.OrderEntity` to observe the architecture error, then refactor back to using the `orders` API.

### Self-Assessment Questions

- Why does `PublishedEvents` prove the producer published an event without proving the consumer finished processing it?
- Why should you avoid putting `@Transactional` on a test that verifies an after-commit listener?
- Does `DIRECT_DEPENDENCIES` load modules *that depend on* the test's module?
- What are the benefits and limits of H2, Testcontainers, and mocks at each test layer?
- If integration tests pass while `ApplicationModules.verify()` fails, should merging be allowed under the proposed quality gate?

## 13. Key Takeaways

**Multi-module integration tests verify the real behavior of a business flow crossing module boundaries.** In Spring Modulith, a high-value example is `orders` saving data, committing, publishing `OrderPlaced`, and `fulfillment` handling the event and writing a task queryable through its public API. When listeners are asynchronous, wait using observable conditions and bounded timeouts; never assume events are processed instantaneously.

Choose `@ApplicationModuleTest` when a module and its dependencies suffice for the scenario, and `@SpringBootTest` when multiple modules must operate together in a broader integration context. Always separate **architecture verification via `ApplicationModules.verify()`** from **behavioral testing via JUnit/Spring Test**, and combine both with necessary transaction, database, and event tests in your CI quality gate to prevent invalid dependencies and regressions.
