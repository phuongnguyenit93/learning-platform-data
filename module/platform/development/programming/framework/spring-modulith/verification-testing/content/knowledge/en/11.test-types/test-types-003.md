# Application Module Tests for a Complete Module

> **Chapter:** Test types  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Using `@ApplicationModuleTest` to test the Spring parts of an application module—from its API through services, repositories, and event publication—while clearly defining the test's boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between a **unit test**, **slice test**, **application module test**, **architecture verification**, and **full-application integration test**.
2. Structure the packages of an application module so Spring Modulith recognizes the module accurately when running `@ApplicationModuleTest`.
3. Write a test that initializes the real beans of a module, invokes its API, and persists and reads data through JPA.
4. Verify events published by a module using `PublishedEvents`, and know when to separately test that a listener receives and processes an event after commit.
5. Choose appropriately between `BootstrapMode.STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`, and handle dependencies outside the module scope.
6. Combine `ApplicationModules.verify()`, module tests, and a CI quality gate to catch structural violations alongside behavioral regressions.

In Spring Modulith, an application module is the unit of functional organization within a Spring Boot application. We want each module to have a clear API, valid dependency directions, and enough independence to be tested. **`@ApplicationModuleTest` is the tool for verifying how the Spring beans belonging to one module collaborate** without having to load the entire application by default.

This lesson uses an illustrative ordering module. Package names, business rules, and data are standalone examples and do not represent a specific production system.

## 2. What Does "A Complete Module" Mean When Testing?

Suppose the application has three business modules:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders/                          # orders module
│   ├── OrderManagement.java         # public API
│   ├── OrderView.java               # public data type
│   ├── OrderPlaced.java             # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderJpaEntity.java
│           └── OrderJpaRepository.java
├── inventory/                       # another module
└── notification/                    # another module
~~~

In Spring Modulith's default layout, packages directly beneath the main application package are typically application modules. Types in the root package `com.acme.shop.orders` belong to the module's default API; components in `orders.internal` are internal implementation. Making a Java class `public` **does not automatically make it part of the API allowed for use by other modules**.

~~~mermaid
flowchart LR
    T["OrderModuleTest<br/>@ApplicationModuleTest"] --> API["orders API<br/>OrderManagement"]
    subgraph O["orders module"]
        API --> S["OrderApplicationService"]
        S --> R["OrderJpaRepository"]
        R --> DB[("Test database")]
        S --> E["OrderPlaced event"]
    end
    INV["inventory module"] -. "not loaded by default" .-> O
    N["notification module"] -. "not loaded by default" .-> O
~~~

Here, "complete" means **the components required to carry out a module behavior are tested together**: bean wiring, service calls, transactions, persistence, and event publication. It does not mean every other module or every production service must run in the test.

A module test should ask observable questions, such as:

- Does calling `OrderManagement.placeOrder(...)` persist an order and return the expected ID?
- Can persisted data be read back through the module's own API?
- Are invalid inputs rejected properly?
- When an order succeeds, does the module emit an `OrderPlaced` event containing the saved ID?

These questions require the module's internal execution parts to work together. Therefore, unit testing a single class or mocking every repository is not enough.

## 3. @ApplicationModuleTest and Bootstrap Modes

The `@ApplicationModuleTest` annotation belongs to `org.springframework.modulith.test`. It uses Spring Boot's testing mechanism while scoping beans to the application module associated with the test's package, combined with the chosen bootstrap mode.

### 3.1. Three Common Modes

| Bootstrap mode | Scope of application beans considered | When appropriate | Limitations to remember |
| --- | --- | --- | --- |
| `STANDALONE` (default) | The test's module | Testing a module operating on its own with needed dependencies provided/replaced | Beans from other modules are not available by default |
| `DIRECT_DEPENDENCIES` | The test's module plus modules it directly depends on | Testing collaboration with direct dependencies | Does not automatically pull in modules that depend back on this module |
| `ALL_DEPENDENCIES` | The test's module plus its transitive dependency chain | Flows requiring multiple modules along the dependency chain | Larger context and more influencing factors |

Syntax:

~~~java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest
class StandaloneOrdersTest {
    // STANDALONE is the default mode
}

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithDirectDependenciesTest {
    // Loads the orders module and its direct dependencies
}

@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersWithTransitiveDependenciesTest {
    // Loads the orders module along with transitive dependencies
}
~~~

These are **three independent configuration options** for illustration, not three test classes you must create for the same behavior.

**Directed dependencies:** If `notification` needs to read the `orders.OrderPlaced` event type, `notification` typically depends on `orders`. Testing `orders` with `DIRECT_DEPENDENCIES` does not cause Spring to automatically load `notification`. To verify `notification`'s listener, test the consumer module with its appropriate dependencies or run an integration test covering both.

### 3.2. Test Location Determines Module Recognition

Place the test under the package corresponding to the module, for example:

~~~text
src/test/java/com/acme/shop/orders/OrdersModuleIntegrationTest.java
~~~

Do not place all module tests in the shared `com.acme.shop` package and expect the framework to guess the target module from the class name. Module resolution for tests relies on package structure and the application module model; bootstrap settings are meaningless if the framework cannot identify the right module.

### 3.3. Required Dependencies

Gradle example in a Spring Boot/Spring Modulith application with dependency versions managed:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testRuntimeOnly("com.h2database:h2")
}

tasks.test {
    useJUnitPlatform()
}
~~~

In a real project, you must use a compatible Spring Boot and Spring Modulith BOM/version-management plugin. `spring-modulith-starter-test` provides Modulith testing utilities; `spring-boot-starter-test` provides JUnit Jupiter, AssertJ, and common test infrastructure. `H2` only serves as the test database for this example and is not a mandatory requirement of `@ApplicationModuleTest`.

If the project already declares equivalent dependencies, do not duplicate them. For applications using another database, you can choose Testcontainers to run the same database engine as production instead of H2.

## 4. Building an Application Module for Testing

Let us build the flow:

~~~mermaid
sequenceDiagram
    participant Test as Module test
    participant API as OrderManagement
    participant Service as OrderApplicationService
    participant Repo as OrderJpaRepository
    participant DB as Test database
    participant Events as ApplicationEventPublisher
    Test->>API: placeOrder(customerId, amount)
    API->>Service: transaction via Spring proxy
    Service->>Repo: save(entity)
    Repo->>DB: INSERT
    DB-->>Repo: generated ID
    Repo-->>Service: saved entity
    Service->>Events: publishEvent(OrderPlaced)
    Service-->>Test: orderId
    Test->>API: findById(orderId)
    API->>Service: lookup
    Service->>Repo: findById(orderId)
    Repo->>DB: SELECT
    DB-->>Test: result via service
~~~

### 4.1. Spring Boot Application and Module API

**`src/main/java/com/acme/shop/ShopApplication.java`**

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

**`src/main/java/com/acme/shop/orders/OrderManagement.java`**

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.Optional;

public interface OrderManagement {

    long placeOrder(String customerId, BigDecimal amount);

    Optional<OrderView> findById(long id);
}
~~~

**`src/main/java/com/acme/shop/orders/OrderView.java`**

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;

public record OrderView(
        long id,
        String customerId,
        BigDecimal amount
) {}
~~~

**`src/main/java/com/acme/shop/orders/OrderPlaced.java`**

~~~java
package com.acme.shop.orders;

public record OrderPlaced(long orderId) {}
~~~

The API contains only behaviors and types intended to be shared. It does not expose `JpaRepository` or JPA entities to clients of the module. The `OrderPlaced` event is placed in the API package because other modules may need to subscribe to it in the full system.

### 4.2. Internal Entity and Repository

**`src/main/java/com/acme/shop/orders/internal/persistence/OrderJpaEntity.java`**

~~~java
package com.acme.shop.orders.internal.persistence;

import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderJpaEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerId;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal amount;

    protected OrderJpaEntity() {
        // JPA constructor
    }

    public OrderJpaEntity(String customerId, BigDecimal amount) {
        this.customerId = customerId;
        this.amount = amount;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerId() {
        return customerId;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
~~~

**`src/main/java/com/acme/shop/orders/internal/persistence/OrderJpaRepository.java`**

~~~java
package com.acme.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderJpaRepository
        extends JpaRepository<OrderJpaEntity, Long> {
}
~~~

Types in `orders.internal.persistence` may be `public` to support framework reflection/proxying mechanisms. They remain **internal components of the application module** under Spring Modulith's default package model.

### 4.3. Application Service, Transactions, and Events

**`src/main/java/com/acme/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.acme.shop.orders.internal;

import java.math.BigDecimal;
import java.util.Optional;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.acme.shop.orders.OrderManagement;
import com.acme.shop.orders.OrderPlaced;
import com.acme.shop.orders.OrderView;
import com.acme.shop.orders.internal.persistence.OrderJpaEntity;
import com.acme.shop.orders.internal.persistence.OrderJpaRepository;

@Service
class OrderApplicationService implements OrderManagement {

    private final OrderJpaRepository repository;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderJpaRepository repository,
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
                new OrderJpaEntity(customerId, amount));

        long id = saved.getId();
        events.publishEvent(new OrderPlaced(id));
        return id;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderView> findById(long id) {
        return repository.findById(id)
                .map(entity -> new OrderView(
                        entity.getId(),
                        entity.getCustomerId(),
                        entity.getAmount()));
    }
}
~~~

Key points to observe in the module test:

- Spring creates the `OrderApplicationService` bean and injects `OrderJpaRepository` and `ApplicationEventPublisher`.
- Spring manages transactions for method calls through the bean proxy, while JPA persists and queries real data in the test database.
- The ID only exists after the entity is saved; `OrderPlaced` uses that ID as its payload.
- `findById` maps the internal entity into the API's `OrderView`, never returning the entity directly.

Because the service implements the module's public interface, the test can inject only `OrderManagement`, verifying the module contract while letting Spring resolve the implementation.

> **Example limitation:** Here the event is published inside the transaction, with no listener yet. Publishing an event **does not imply** that a listener in another module ran, committed, or sent data to an external system. Those properties require separate tests.

## 5. Complete Module Test with @ApplicationModuleTest

The example configures H2 in the test context; in projects with Flyway/Liquibase or real schema migrations, align your schema creation strategy and database versioning instead of defaulting to `ddl-auto=create-drop`.

**`src/test/java/com/acme/shop/orders/OrdersModuleIntegrationTest.java`**

~~~java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-test;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrdersModuleIntegrationTest {

    @Autowired
    OrderManagement orders;

    @Test
    void persists_and_reads_an_order_through_module_api() {
        long id = orders.placeOrder(
                "CUS-007", new BigDecimal("120.00"));

        var order = orders.findById(id);

        assertThat(order).contains(new OrderView(
                id, "CUS-007", new BigDecimal("120.00")));
    }

    @Test
    void publishes_order_placed_event(PublishedEvents events) {
        long id = orders.placeOrder(
                "CUS-008", new BigDecimal("85.00"));

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void rejects_non_positive_amount() {
        assertThatThrownBy(() -> orders.placeOrder(
                "CUS-009", BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("amount must be positive");
    }

    @Test
    void returns_empty_when_order_does_not_exist() {
        assertThat(orders.findById(-1L)).isEmpty();
    }
}
~~~

### 5.1. What Does Each Test Prove?

| Test | Proven behavior | Unproven behavior |
| --- | --- | --- |
| `persists_and_reads_an_order_through_module_api` | API is wired by Spring to the implementation; JPA saves/reads data and the mapper returns the right `OrderView` | Schema and SQL compatibility with every production database |
| `publishes_order_placed_event` | Calling the API makes Spring emit `OrderPlaced` with the right ID during the test | That listeners in other modules succeeded or ran after commit |
| `rejects_non_positive_amount` | Real service rejects rule-violating input | Full validation policy at the REST API layer |
| `returns_empty_when_order_does_not_exist` | Read path returns empty when no matching record exists | Controller HTTP status, if the app has an HTTP adapter |

In the second test, Spring Modulith provides a `PublishedEvents` instance to the test method. `ofType(OrderPlaced.class)` filters events published during the test scope, and the assertion checks that the event carries the expected ID.

### 5.2. Why Not Mock the Repository Here?

If you replace `OrderJpaRepository` with a mock, the test skips JPA mapping, the database, and real repository wiring. When the goal is to **test a module together with its collaborating internal components**, keep the real repository and supply a test database.

Conversely, in a dedicated unit test for `OrderApplicationService`, using a mock repository and a fake `ApplicationEventPublisher` makes sense because that test only checks the algorithm/coordination inside the class without Spring. The two test layers complement each other.

### 5.3. Why Is @Transactional Not Needed on the Test Class?

`OrderApplicationService.placeOrder(...)` opens its own transaction for writing data. The test itself in this example **does not have `@Transactional`**, allowing the service's transaction to commit before the method returns. This is important if you later want to observe `@TransactionalEventListener(phase = AFTER_COMMIT)` logic.

If you place `@Transactional` on the test, the service may participate in the test's transaction, and Spring Test typically rolls that transaction back afterward. In that situation, listeners requiring **AFTER_COMMIT** will not fire as they would in a real commit flow. Avoid accidentally writing tests in the wrong transaction phase and concluding that the system failed to publish events.

On the other hand, if a test needs to roll back data automatically, you can use a test transaction while choosing a separate strategy for after-commit event tests. Separating tests by transaction type helps prevent false positives and false negatives.

### 5.4. Data Independence

The suite above uses database-generated IDs, avoiding assumptions about specific IDs or total record counts across the database. `PublishedEvents` is inspected only within the scope of each test rather than counting application-wide events.

In larger suites, you can give each test class its own database/schema or run Testcontainers with a reset mechanism. Never depend on test execution order or treat one test's outcome as a precondition for the next.

## 6. Testing Events: Publishing Is Different from Successful Handling

Spring Modulith supports event-driven communication between modules. For example, `orders` publishes `OrderPlaced` and the `notification` module registers a listener.

~~~mermaid
flowchart LR
    O["orders<br/>publish OrderPlaced"] --> B["Spring event infrastructure"]
    B --> N["notification<br/>@ApplicationModuleListener"]
    N --> X["email/SMS adapter"]
~~~

**Three questions to test separately:**

1. **Publisher:** Does `orders` publish the right event type and payload when business processing succeeds? `PublishedEvents` in the publisher module test fits well.
2. **Consumer:** Does `notification` receive the event and execute its own logic properly? Test the consumer module, stimulate the event in the test, and use a fake outbound adapter or appropriate test infrastructure.
3. **Delivery and transactions:** Do after-commit listeners, retry mechanisms, the event publication registry, or brokers behave accurately? This requires appropriately configured module/integration tests, especially for asynchronous processing.

`PublishedEvents` is a tool for observing **published events**; do not use it as proof that an asynchronous listener has completed. If you need to intentionally wait for an event reaction, Spring Modulith provides the `Scenario` utility to describe a stimulus and an event completion/wait condition. Specific `Scenario` API details depend on the version; choose assertions and synchronization points appropriate for the listener type you are testing.

### 6.1. Receiving Events After Commit

A listener can be declared as:

~~~java
package com.acme.shop.notification.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.acme.shop.orders.OrderPlaced;

@Component
class OrderNotificationListener {

    private final NotificationSender sender;

    OrderNotificationListener(NotificationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendOrderConfirmation(event.orderId());
    }
}
~~~

This snippet illustrates the `notification` module and is not part of the minimal `orders` file set. `NotificationSender` is a consumer port assumed to already exist in the same module. The `@ApplicationModuleListener` annotation is Spring Modulith's option for transactional/asynchronous event listeners according to configuration. Specific handling, retries, and the publication registry also depend on the libraries, transaction manager, and infrastructure present in the application.

Testing this listener requires the **notification** listener bean and a way to observe `NotificationSender`; the `orders` module test in `STANDALONE` mode will not automatically load listeners from other modules. If the handler is asynchronous, use a bounded wait condition rather than a fixed `Thread.sleep(...)`.

## 7. Handling Dependencies Outside the Module

A real module may need beans provided by another module, such as `InventoryAvailability` or `PaymentGateway`. In `STANDALONE` mode, if that bean resides outside the module and is not created in the test context, Spring may throw an error like `NoSuchBeanDefinitionException`.

There are three ways to resolve this depending on your goal:

| Strategy | Purpose | Notes |
| --- | --- | --- |
| Keep `STANDALONE` and provide a fake/mock for the port | Focus solely on testing the current module | Avoid mocking internals of the module itself when verifying internal wiring |
| Switch to `DIRECT_DEPENDENCIES` | Test the module together with direct dependencies | Use only when the real dependency is part of the behavior under observation |
| Switch to `ALL_DEPENDENCIES` | Require the full transitive dependency chain | Tests may become slower and failures harder to isolate |

For example, if `OrderApplicationService` adds a dependency on an `InventoryAvailability` port, we can use a mock bean in the test context:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

// Illustrative snippet: place field inside the @ApplicationModuleTest class.
@MockitoBean
InventoryAvailability inventory;
~~~

The `@MockitoBean` annotation belongs to Spring Framework 6.2+ (typically corresponding to Spring Boot 3.4+). On older Boot versions you can use `@MockBean` per the available API; do not use both at once. The `InventoryAvailability` type is a hypothetical port that must be declared/exposed properly per module design; the snippet above only illustrates supplying the bean and **does not replace the need for architecture verification**.

A common mistake is switching every module test to `ALL_DEPENDENCIES` as soon as a missing bean error appears. First confirm whether the missing dependency is **actually part of the contract under test** and whether the module is allowed to depend on it according to the architectural model.

## 8. Architecture Boundary Verification Remains a Separate Step

`@ApplicationModuleTest` initializes a Spring scope to test behavior. It does not replace a module structure check with `ApplicationModules`.

**`src/test/java/com/acme/shop/ArchitectureVerificationTest.java`**

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void modules_respect_dependency_rules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks the application module model and the architectural rules enforced by Spring Modulith, including detecting invalid dependencies and module model violations. In architectures specifying `allowedDependencies` or named interfaces, this check is even more critical because **working code can still depend in the wrong direction**.

Example violation that structural checks should catch:

~~~java
// In package com.acme.shop.notification.internal
// Accessing internal implementation of the orders module:
import com.acme.shop.orders.internal.persistence.OrderJpaEntity;
~~~

If the `notification` module needs order data, it should work through a valid API or events published by `orders`, not import an internal JPA entity. The `orders` module test can still pass even if another module contains an invalid import, because the test restricts its component scope.

### Differences in Evidence

- **Architecture verification**: how well does the application obey dependency rules and API visibility?
- **Module test**: do the beans inside the module collaborate properly in the tested scenario?
- **Slice test**: do web/JPA/JSON adapters uphold their technology-specific contracts?
- **Unit test**: are the plain Java business rules right?
- **Integration/E2E test**: does a flow crossing multiple modules and real infrastructure satisfy the end-to-end contract?

Each test type answers a different question. A high-confidence quality gate must select enough layers of checks to match the application's risks.

## 9. Risks with Real Databases, H2, and Transactions

### 9.1. H2 Does Not Automatically Prove Production Compatibility

The example uses H2 to demonstrate the full path through Spring Data JPA with minimal setup. However, H2 differs from PostgreSQL, MySQL, or Oracle in SQL dialects, functions, locks, constraints, data types, and transaction details.

If an adapter relies on native queries, JSON columns, isolation levels, or locks, add module/integration tests using a database engine matching production. Testcontainers is a common choice. You can use a Spring Boot service connection or configure a datasource appropriate for your Boot version, then ensure the test connects to the container rather than embedded H2.

### 9.2. Schema and Test Data

- If using Flyway/Liquibase, tests need a migration strategy matching deployment environments and avoiding conflicts with Hibernate DDL generation.
- Use concise, meaningful data created by each test itself.
- For constraint tests, `flush` may be needed to force SQL errors to surface at the assertion point.
- Do not let tests rely on unmanaged "seed" records or IDs starting at 1.
- If you need to verify `AFTER_COMMIT`, ensure the transaction actually commits; default test rollbacks can put assertions in the wrong context.

### 9.3. When Should You Use Real Test Infrastructure?

Only use a database/container/broker when the test goal requires verifying its characteristics. For instance, standalone pricing logic needs no database; a JPA query with native SQL needs a compatible database; event delivery through a broker needs a broker or equivalent test infrastructure.

Pushing every check to `@SpringBootTest` with full infrastructure slows feedback loops without necessarily increasing precision for individual small questions. For module integration tests, keep the bean scope aligned with the dependencies you actually need to observe.

## 10. Common Errors and How to Address Them

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Test module not recognized | Test is in the wrong package, or module model differs from default structure | Check application package, test package, and module configuration |
| Missing bean from another module | `STANDALONE` does not load module dependencies | Provide a mock/fake at the boundary or choose an appropriate bootstrap mode |
| Test starts the whole system and boots slowly | Bootstrap scope is too broad | Narrow to `STANDALONE` or `DIRECT_DEPENDENCIES` if the contract allows |
| Missing database or schema error | No test datasource, missing driver, or missing migrations | Configure H2/Testcontainers and schema explicitly |
| Event assertion passes but listener does not run | `PublishedEvents` only verifies publishing | Write a separate consumer or after-commit delivery test |
| `AFTER_COMMIT` listener misses events | Test is rolling back the transaction | Check transaction boundaries and allow commit when required by the goal |
| Module test passes despite invalid internal package import | Module tests do not replace structural verification | Run `ApplicationModules.verify()` in CI |
| Flaky tests when running in parallel | Shared data, ports, database, or shared state | Isolate fixtures, IDs, schemas, or containers per contract |
| H2 JPA test passes while production fails | Different SQL dialect or constraints | Add database tests matching production type |

Do not reflexively solve every `NoSuchBeanDefinitionException` by importing all application configuration classes. Identify which module owns the bean, why it is needed, and whether the module is allowed to depend on it.

## 11. Quality Gate in CI

A minimal pipeline for a Spring Modulith application might include:

1. **Unit tests**: fast, focused on plain Java business rules.
2. **Slice tests**: verify HTTP adapters, JPA adapters, and sliced technology integrations.
3. **Application module tests**: verify bean wiring, use cases, and data/events within module scope.
4. **Architecture verification**: `ApplicationModules.verify()` to block invalid module dependencies.
5. **Infrastructure-backed integration tests**: verify production-compatible databases, after-commit listeners, brokers, and critical cross-module flows.

JUnit tests can run together via Gradle `test` or Maven `test`, depending on suite organization. If split into multiple tasks/jobs by speed and infrastructure, make the required jobs merge conditions. Never let architecture tests or event tests get dropped when reorganizing suites.

**Useful quality gate criteria:** all required tests pass; failure messages pinpoint the broken module and behavior; turnaround time fits pull requests; test environments are reproducible; no reliance on personal services or uncontrolled external resources.

A reliable module test can catch regressions such as forgetting `@Service`, broken repository wiring, unexpected transaction behavior, mappers returning wrong fields, events missing payloads, or methods no longer persisting data properly. However, it does not replace production monitoring, load testing, or full cross-module communication testing.

## 12. Hands-On Exercises

### Exercise A — Extending Module Behavior

Add `cancelOrder(long id)` to `OrderManagement` and define an `OrderCancelled` event. Write module tests for these scenarios:

- Canceling an existing order updates state and reading via the API reflects the change.
- Canceling a non-existent order yields the response/exception defined by your contract.
- A successful cancellation publishes exactly one `OrderCancelled` with the matching ID.
- Invalid input produces no events and no unintended persistent changes.

### Exercise B — Choosing a Bootstrap Mode

Suppose `orders` needs to call `inventory` to reserve stock. Explain:

- When to keep `STANDALONE` and mock an inventory-check port?
- When to use `DIRECT_DEPENDENCIES` to include the real `inventory` module?
- If `inventory` in turn depends on `catalog`, when is `ALL_DEPENDENCIES` genuinely needed?
- Is a `notification` listener receiving `OrderPlaced` automatically loaded when testing `orders` with `DIRECT_DEPENDENCIES`, and why?

### Exercise C — Diagnosing a Test

Consider this scenario: the module test records an order successfully and `PublishedEvents` sees `OrderPlaced`, yet confirmation emails are not sent in production. Identify what information to gather (listener module, transaction commit, async/retry mechanism, email adapter configuration, publication registry if present) and propose suitable consumer/integration tests.

### Exercise D — Architecture Verification

Write `ArchitectureVerificationTest` calling `ApplicationModules.of(ShopApplication.class).verify()`. Temporarily add an unauthorized import from the `notification` module to a class in `orders.internal` on a practice branch, confirm the architecture test fails, and then fix it using an appropriate public API or event.

### Self-Assessment Criteria

You meet the goals when you can prove four things **separately**: (1) the module service is actually wired by Spring, (2) data can be written/read through the module's port, (3) the event is published with the right payload, and (4) module structure obeys dependency boundaries. Then explain why you cannot infer that cross-module listeners or production integration succeeded solely from module test results.

## 13. Key Takeaways

`@ApplicationModuleTest` lets you test a Spring Modulith application module as an operational unit: **API, bean wiring, transactions, persistence, and event publication** inside a clearly scoped Spring context. Start with `STANDALONE`, and widen dependencies only when the scenario genuinely requires it. Use `PublishedEvents` to verify publishing, and write separate consumer/after-commit tests when asynchronous reactions must be guaranteed.

To **verify architectural boundaries and prevent regressions in CI**, combine module tests with `ApplicationModules.verify()`, unit/slice tests, and essential infrastructure integration tests. A passing module test is strong evidence for **tested behavior within the module's scope**, but does not by itself prove every cross-module dependency and interaction is valid.
