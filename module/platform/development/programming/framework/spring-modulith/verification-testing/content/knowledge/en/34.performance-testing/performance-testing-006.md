# Limiting the Number of Scenarios in a Test Class

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **business scenario**, a **Spring Modulith `Scenario` DSL call**, a **JUnit test invocation**, and a **Spring `ApplicationContext`**. These units do not have a 1:1 ratio.
2. Explain why an `@ApplicationModuleTest` class packed with too many scenarios can become slow, hard to diagnose, stateful, and unreliable even if the context bootstraps only once.
3. Split test classes by **business contract, fixture, transaction, timeout, and bootstrap mode** rather than an arbitrary test-method count limit.
4. Write Java/JUnit tests using the **real `orders` module service**, `@MockitoBean` at an external module's public API, and `Scenario.stimulate(...).andWaitForEventOfType(...)` to verify events.
5. Know when to use **`@ParameterizedTest`** for simple input variants and when to keep asynchronous scenarios as separate tests.
6. Isolate correlation IDs, repository state, and Mockito stubs across runs; avoid state leaks caused by `@ApplicationModuleTest`'s `PER_CLASS` lifecycle in Spring Modulith 1.4.
7. Recognize the costs of **multiple event wait timeouts**, database cleanup, `@DirtiesContext`, and a single test method chaining many behaviors.
8. Measure **per-test invocation duration**, context cache misses, and wait/cleanup counts before resizing test classes.
9. Preserve the `ApplicationModules.verify()` architectural quality gate, real DB/event integration tests, and key branch coverage when reorganizing test classes.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: building skills to verify architectural boundaries through `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, events, databases, and integrations, along with regression-preventing CI quality gates. The sole focus here is **sensibly limiting the number of scenarios per test class**. Context caching, containers, or migrations appear only insofar as they explain decisions on whether to **merge or split** scenarios.

> **Example environment:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Spring Data JPA, H2, JUnit Jupiter 5, and Mockito. For Boot 4 or Modulith 2.x, re-check the current BOM and APIs. This is a test-design lesson; Spring Modulith does not enforce a fixed scenario count limit.

## 1. How Many Scenarios Should a Test Class Contain?

There is no rule stating “an `@ApplicationModuleTest` may hold at most 5, 8, or 10 test methods.” **Limits are a team engineering decision** based on isolation, cost, readability, and diagnosability when a scenario fails.

Distinguish four units:

| Term | Example | Does it correspond to a new context? |
| --- | --- | --- |
| **Business scenario** | In stock, out of stock, invalid input | No |
| **JUnit test invocation** | One `@Test` or one data row of `@ParameterizedTest` | Not necessarily |
| **Modulith `Scenario` DSL** | `scenario.stimulate(...).andWaitForEventOfType(...)` | No; it drives a stimulus and awaits an outcome |
| **Spring `ApplicationContext`** | `orders` context in `STANDALONE`, same profile/mocks | Can be reused across multiple classes |

One `@ParameterizedTest` with seven `@CsvSource` rows looks like **one method** yet executes **seven invocations**. Conversely, two JUnit classes with identical context configurations can usually **share a single cached context** in the same JVM. Thus, **counting `@Test` annotations does not reflect true cost**.

### A Reviewable Starting Heuristic

Instead of rigid rules, the team can start with these questions:

- Does this class describe **one primary business contract**?
- Does each scenario have **independent stimulus → outcome → cleanup**?
- Does the class require excessive `if` branches, switches, mutable fields, or resets between scenarios?
- Does any scenario require a **different DB, async timeout, or bootstrap mode**?
- When a test turns red, do the class and method names immediately reveal **which invariant broke**?

**Heuristic guidance, not a framework limit:** an event-integration test class can hold a handful of scenarios sharing a goal (e.g., 2–5) if they are independent and similarly priced. A class with 12 simple, deterministic scenarios can still be healthier than one with three scenarios that each await long timeouts and mutate shared DB state.

### Two Ways to Organize the Same Three Contracts

```text
Hard to maintain:
OrdersEverythingIntegrationTests
  - successful order
  - out of stock
  - validation
  - database failure
  - notification listener
  - retry
  - web security
  - ...

Clear scope:
OrdersAcceptedScenariosTests     -> OrderSubmitted event + persisted row
OrdersRejectedScenariosTests     -> OrderRejected event + no persisted row
OrdersInputValidationTests       -> synchronous validation, many small variants
OrdersDatabaseRollbackTests      -> real rollback, when feature requires it
NotificationListenerTests        -> consumer in the notifications module
```

The names used below correspond to the **first three test classes**; the rollback and listener names merely illustrate **contract groups worth separating** when an application includes those features, not extra files you must create in the sample code.

## 2. Why Does a Scenario-Heavy Class Stay Slow Even with Good Context Caching?

A test class with many methods under the same `@ApplicationModuleTest` may create **only one** Spring context. However, context reuse cannot eliminate **per-scenario** costs.

```mermaid
flowchart TB
    C["One cached orders ApplicationContext"] --> T1["Scenario A: transaction + event wait + cleanup"]
    C --> T2["Scenario B: transaction + event wait + cleanup"]
    C --> T3["Scenario C: input validation"]
    C --> T4["Scenario D: DB rollback"]
    T1 --> R["Test suite cost"]
    T2 --> R
    T3 --> R
    T4 --> R
```

Decompose runtime for diagnosis:

\[
T_{\mathrm{suite}}
\approx
\sum_{\mathrm{cold\ contexts}} T_{\mathrm{bootstrap}}
+ \sum_{\mathrm{invocations}}
  \left(T_{\mathrm{setup}} + T_{\mathrm{stimulus}}
  + T_{\mathrm{wait}} + T_{\mathrm{assert}}
  + T_{\mathrm{cleanup}}\right)
\]

This is a **relative model**, not an exact formula for every situation. Even with cold contexts equal to 1, a class containing many scenarios with expensive waits or DB fixtures can still dominate runtime.

| Scenario type | Prominent potential cost | What should it live alongside? |
| --- | --- | --- |
| Synchronous validation | Very brief service call and assertion | Validation variants sharing a fixture |
| Synchronous event publication | Transaction, event collector, state query | Scenarios sharing the same event contract |
| Asynchronous listener wait | Scheduler/transaction, polling/timeout | Scenarios sharing timeout and resource lifecycles |
| DB transaction/rollback | Seeding, commit/rollback, cleanup | Tests with matching database semantics |
| External-module integration | Many real beans/containers/clients | Test groups sharing bootstrap scope |
| HTTP/security | Filters, MVC mappings, principals/CSRF | Web test groups, not stuffed into JPA-only classes |

If five scenarios fail to receive an event and each has a 5-second timeout, failed waits alone **can** add nearly \(5 \times 5 = 25\) seconds when executed sequentially. Splitting classes **will not magically erase those 25 seconds**; you need to fix event correlation, timeouts, or duplicate contract checks.

### Distinguish Performance Optimization from Deleting Coverage

Trimming 15 scenarios down to two by deleting out-of-stock, rollback, or retry cases makes the suite faster while **eroding regression detection**. The proper goal is:

- Eliminate **duplicate-invariant scenarios** and waits that produce no extra evidence.
- Separate tests with **different setups or contracts**.
- Use lightweight tests for input variants and heavier tests for **real paths** needing DB/events.
- Ensure success, business failure, and transaction branches each retain **at least one clear piece of evidence**.

## 3. Sample Application Keeping Scenarios Meaningful and Independent

The demo consists solely of **`orders` and `inventory`**. The `orders` module uses `inventory.StockAvailability`'s public API; when placing an order, the real `orders` service publishes one of two events: `OrderSubmitted` or `OrderRejected`.

```text
src/main/java/com/acme/store/
├── StoreApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/DemoStockAvailability.java
└── orders/
    ├── OrderApplication.java
    ├── OrderSubmitted.java
    ├── OrderRejected.java
    └── internal/
        ├── PurchaseOrder.java
        ├── PurchaseOrderRepository.java
        └── DefaultOrderApplication.java

src/test/java/com/acme/store/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersAcceptedScenariosTests.java
    ├── OrdersRejectedScenariosTests.java
    └── OrdersInputValidationTests.java
```

In an `orders` module test using `STANDALONE`:

- `DefaultOrderApplication`, JPA repository, and entity are **real beans**.
- `StockAvailability` is a **Mockito bean at `inventory`'s public API**, so `DemoStockAvailability` does not need to bootstrap.
- H2 acts as the test database, supplying a transaction manager for JPA and Modulith's `Scenario`.
- Events belong to `orders`'s API so external callers/consumers can subscribe under module rules if needed.

### 3.1. Spring Boot and Dependencies

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

Gradle Groovy DSL — assuming compatible Spring Boot/Spring Modulith BOMs:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'com.h2database:h2'
}
```

The sample tests let Hibernate generate the schema **only in the test profile**. Never treat H2 results as proof of production PostgreSQL migrations; dedicated DB integration tests must protect that.

### 3.2. `inventory` API

```java
// src/main/java/com/acme/store/inventory/StockAvailability.java
package com.acme.store.inventory;

public interface StockAvailability {
    boolean hasEnough(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/inventory/internal/DemoStockAvailability.java
package com.acme.store.inventory.internal;

import com.acme.store.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class DemoStockAvailability implements StockAvailability {
    @Override
    public boolean hasEnough(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

**Note:** Controllers/services in `orders` must never import `DemoStockAvailability` from `inventory.internal`. In module tests, mock only **`StockAvailability`**.

### 3.3. Application API and Two Independent Events

```java
// src/main/java/com/acme/store/orders/OrderApplication.java
package com.acme.store.orders;

public interface OrderApplication {
    void place(String correlationId, String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/orders/OrderSubmitted.java
package com.acme.store.orders;

public record OrderSubmitted(
        String correlationId, String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/store/orders/OrderRejected.java
package com.acme.store.orders;

public record OrderRejected(
        String correlationId, String sku, String reason) {
}
```

`correlationId` keys **one stimulus and its own outcome**. Thus, when the event collector or listeners process multiple events in the same context, a test will not mistakenly match an earlier event of the same type from another request.

### 3.4. Real JPA Entity and Repository in `orders`

```java
// src/main/java/com/acme/store/orders/internal/PurchaseOrder.java
package com.acme.store.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "correlation_id",
            nullable = false, unique = true, length = 64)
    private String correlationId;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected PurchaseOrder() {
    }

    PurchaseOrder(
            String correlationId, String sku, int quantity) {
        this.correlationId = correlationId;
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

```java
// src/main/java/com/acme/store/orders/internal/
// PurchaseOrderRepository.java
package com.acme.store.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;

interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

### 3.5. Real Service: Validate, Branch, Persist, and Publish Event

```java
// src/main/java/com/acme/store/orders/internal/
// DefaultOrderApplication.java
package com.acme.store.orders.internal;

import com.acme.store.inventory.StockAvailability;
import com.acme.store.orders.OrderApplication;
import com.acme.store.orders.OrderRejected;
import com.acme.store.orders.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final StockAvailability stock;
    private final PurchaseOrderRepository repository;
    private final ApplicationEventPublisher events;

    DefaultOrderApplication(
            StockAvailability stock,
            PurchaseOrderRepository repository,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public void place(
            String correlationId, String sku, int quantity) {

        if (correlationId == null
                || correlationId.isBlank()
                || sku == null
                || sku.isBlank()
                || quantity < 1) {
            throw new IllegalArgumentException(
                    "Invalid order input");
        }

        if (!stock.hasEnough(sku, quantity)) {
            events.publishEvent(new OrderRejected(
                    correlationId, sku, "OUT_OF_STOCK"));
            return;
        }

        repository.save(new PurchaseOrder(
                correlationId, sku, quantity));
        events.publishEvent(new OrderSubmitted(
                correlationId, sku, quantity));
    }
}
```

**Read the semantics carefully:** This is a focused demo on structuring scenarios. `OrderRejected` is a business event published inside a transaction that **completes normally**; there is no rollback on the out-of-stock branch because the method returns `void`. If a real application throws an exception and rolls back instead, design the invariant and event policy accordingly.

There is no asynchronous `@ApplicationModuleListener` in the demo. `Scenario` observes **the event published** by the service; testing an async consumer in another module requires **a dedicated test for that module**, rather than inferring listener execution merely from event publication.

## 4. A Successful Scenario: Verifying Both Event and Row via Correlation ID

In `OrdersAcceptedScenariosTests`, every method verifies **the same contract**: when stock is sufficient, the real service saves an order and publishes `OrderSubmitted` with the matching payload.

```java
// src/test/java/com/acme/store/orders/
// OrdersAcceptedScenariosTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.store.inventory.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.datasource.generate-unique-name=true"
})
class OrdersAcceptedScenariosTests {

    @Autowired
    OrderApplication orders;

    @Autowired
    JdbcTemplate jdbc;

    // Public port of inventory: DO NOT mock orders.
    @MockitoBean
    StockAvailability stock;

    private String correlationId;

    @BeforeEach
    void newScenarioIdentity() {
        correlationId = UUID.randomUUID().toString();
    }

    @AfterEach
    void cleanOnlyThisScenario() {
        jdbc.update(
                "DELETE FROM purchase_orders "
                + "WHERE correlation_id = ?",
                correlationId);
    }

    @Test
    void acceptedOrderPublishesMatchingEventAndPersists(
            Scenario scenario) {

        given(stock.hasEnough("BK-42", 2))
                .willReturn(true);

        scenario.stimulate(() ->
                orders.place(correlationId, "BK-42", 2))
            .andWaitForEventOfType(OrderSubmitted.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event -> {
                assertThat(event.sku()).isEqualTo("BK-42");
                assertThat(event.quantity()).isEqualTo(2);
            });

        Integer persisted = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE correlation_id = ?",
                Integer.class, correlationId);

        assertThat(persisted).isEqualTo(1);
        then(stock).should().hasEnough("BK-42", 2);
    }
}
```

This test has **one stimulus**, **one event expectation keyed by correlation ID**, **one DB state check**, and targeted row cleanup. It does not depend on which test class runs before or after it.

**Why `Scenario.stimulate(...)` instead of calling the service and `Thread.sleep`?** Spring Modulith's `Scenario` runs the stimulus inside a transaction it manages to support transactional event listeners while letting you wait conditionally on outcomes. `Thread.sleep` guesses wait durations and breeds flaky tests; `Scenario` predicate polling checks the exact state awaited.

### A Transaction Detail You Must Not Miss

Per Spring Modulith 1.4 documentation, `Scenario` executes its stimulus in a **new transaction**, even when the test itself runs inside another transaction. Writes performed by the stimulus **do not automatically roll back with a test-managed transaction**. Therefore:

- Do not assume putting `@Transactional` on the test class cleans up rows written by `Scenario`.
- `@AfterEach` cleanup keyed by `correlationId` is a **mandatory part** of this example.
- If a use case writes to multiple tables/outboxes or async listeners persist additional state, clean up all side effects after **awaiting the final outcome**.

`Scenario` verifies event-driven behavior; it **does not replace** transaction-boundary verification or database cleanup.

## 5. Splitting Rejection Scenarios and Grouping Validation Variants Properly

The out-of-stock scenario has a **different invariant**: publish `OrderRejected` and **create no row**. It lives in its own class so failure names immediately identify the broken branch, even while both classes can share a Spring context.

### 5.1. Standalone `OrderRejected` Test Class

```java
// src/test/java/com/acme/store/orders/
// OrdersRejectedScenariosTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.store.inventory.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.datasource.generate-unique-name=true"
})
class OrdersRejectedScenariosTests {

    @Autowired
    OrderApplication orders;

    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    StockAvailability stock;

    private String correlationId;

    @BeforeEach
    void newScenarioIdentity() {
        correlationId = UUID.randomUUID().toString();
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
                "DELETE FROM purchase_orders "
                + "WHERE correlation_id = ?",
                correlationId);
    }

    @Test
    void rejectedOrderPublishesReasonWithoutPersisting(
            Scenario scenario) {

        given(stock.hasEnough("BK-42", 9))
                .willReturn(false);

        scenario.stimulate(() ->
                orders.place(correlationId, "BK-42", 9))
            .andWaitForEventOfType(OrderRejected.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event -> {
                assertThat(event.sku()).isEqualTo("BK-42");
                assertThat(event.reason())
                        .isEqualTo("OUT_OF_STOCK");
            });

        Integer persisted = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE correlation_id = ?",
                Integer.class, correlationId);

        assertThat(persisted).isZero();
        then(stock).should().hasEnough("BK-42", 9);
    }
}
```

Keep `@MockitoBean StockAvailability stock` with **the same field name** across both classes. Spring Framework 6.2 can use the field name as a fallback qualifier for bean overrides; arbitrarily renaming `stock` to `inventory` can alter `contextCustomizers` and hurt cache reuse.

**Do not assume splitting into two classes forces two contexts.** Two classes sharing the same module, `STANDALONE` mode, `webEnvironment = NONE`, `@TestPropertySource`, and equivalent bean overrides **can share the same cached `ApplicationContext` within one JVM**.

### 5.2. Synchronous Validation: `@ParameterizedTest` for Variants of One Invariant

Blank `sku` or non-positive `quantity` inputs share a single contract: **reject before calling `inventory`**, write nothing to the DB, and publish no success event.

```java
// src/test/java/com/acme/store/orders/
// OrdersInputValidationTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.then;

import com.acme.store.inventory.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.datasource.generate-unique-name=true"
})
class OrdersInputValidationTests {

    @Autowired
    OrderApplication orders;

    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    StockAvailability stock;

    @ParameterizedTest(name = "sku={0}, quantity={1}")
    @CsvSource({
            "'', 2",
            "BK-42, 0",
            "BK-42, -1"
    })
    void rejectsInvalidInputBeforeCallingInventory(
            String sku, int quantity) {

        String correlationId = UUID.randomUUID().toString();

        assertThatThrownBy(() ->
                orders.place(correlationId, sku, quantity))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("Invalid order input");

        then(stock).shouldHaveNoInteractions();

        assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE correlation_id = ?",
                Integer.class, correlationId))
                .isZero();
    }
}
```

Three `@CsvSource` rows still produce **three JUnit invocations**. Parameterization eliminates boilerplate and clarifies varying inputs; **it does not turn three executions into one**. Because validation does not wait on events, omit the `Scenario` DSL here: adding an event wait yields no extra evidence.

**Do not collapse** validation into a single method calling `Scenario.stimulate(...)` three times and counting aggregate outcomes. When a mid-test failure happens, pinpointing which input failed and which state already committed becomes unnecessarily hard.

## 6. Watch Out for State When a Test Class Has Multiple Scenarios

A subtle pitfall in Spring Modulith 1.4: `@ApplicationModuleTest` is meta-annotated with **JUnit `@TestInstance(PER_CLASS)`**. This tells JUnit to reuse a single test class instance across its methods, unlike the default `PER_METHOD` lifecycle many developers expect.

**Consequence:** mutable instance fields can persist across methods:

```java
// ANTI-PATTERN: generates only one ID for every test invocation.
private final String correlationId =
        UUID.randomUUID().toString();
```

If a class has 10 scenarios inserting the same `correlationId` into a table with a unique constraint, the second test fails due to the leftover row; in event-based tests, an overly broad matcher can accidentally pick up an earlier event. Failures then depend on **execution order** and cleanup.

### Safe State-Handling Pattern

```java
private String correlationId;

@BeforeEach
void allocateIdentity() {
    correlationId = UUID.randomUUID().toString();
}

@AfterEach
void cleanFixture() {
    jdbc.update(
            "DELETE FROM purchase_orders WHERE correlation_id = ?",
            correlationId);
}
```

This is the exact pattern used in sections 4–5. A fresh ID is allocated **before every invocation**, even while the class instance is reused.

Additional notes:

- Mockito bean overrides are normally reset by Spring between test methods under default policy. However, **custom singleton state, static maps, DB rows, files, or message backlogs do not reset automatically** alongside mocks.
- Do not store `Scenario`, `PublishedEvents`, or event matching results in fields for reuse in another method. Pass `Scenario` as a **method parameter** in `@ApplicationModuleTest`.
- Do not use `@TestMethodOrder` to legitimize data dependencies A → B. A multi-step integration flow may have a dedicated test, but whenever each step is its own contract, prepare independent fixtures.
- If tests execute in parallel on the same `PER_CLASS` instance, a mutable `correlationId` field can be overwritten. **This pattern assumes sequential execution**; if concurrent test methods are enabled, make the ID a local variable and manage per-invocation cleanup in a thread-safe way.
- Never slap `@DirtiesContext` after every method as a workaround for a buggy field variable. That triggers expensive context rebuilds without fixing fixture design.

**Keep two lifecycles distinct:** JUnit `PER_CLASS` governs how long **the test object** lives; the Spring TestContext cache governs how long **the `ApplicationContext`** is shared. They are two separate mechanisms.

## 7. When Should You Split a Large Scenario Class?

Split along **evidence boundaries** and **setup cost**, not mechanically every five test methods.

### 7.1. Signals That Warrant Splitting

| Signal | Why it is a problem | Appropriate split |
| --- | --- | --- |
| One method runs three sequential stimuli and three event waits | Mid-test failures are hard to diagnose; partial state left behind | One primary stimulus/outcome per method |
| One class mixes input validation and async delivery waits | Different timeouts and costs | Parameterized validation class + separate async scenario class |
| Methods need different `STANDALONE` vs `DIRECT_DEPENDENCIES` | Differing bootstrap contracts; easy to misconfigure imports/mocks | Two classes with explicit configurations |
| One subset needs real JPA/Testcontainers while another does not | Expensive infrastructure imposed on the whole class | Separate DB integration group |
| Methods must vary `@ActiveProfiles` or test properties across tests | Context cannot be safely reconfigured per method | Split classes by profile/property |
| Bloated `@BeforeEach` branching on `if (testName...)` | Hidden setup coupled to test names | Fixture builders or separate classes |
| `@DirtiesContext` needed for only one scenario | Invalidates context for unrelated tests | Isolate destructive scenario; prefer state cleanup when safe |
| Multiple event matchers lacking correlation keys | Risk of matching events from other scenarios | Unique IDs, explicit predicates, separate consumer tests |
| High runtime variance due to an external service | Stable tests get dragged down by external timeouts | Separate slow integration group with its own resource policy |

### 7.2. Signals That Are **Not** Enough to Split

- The class has six methods instead of five.
- Two scenarios share the same fixture/transaction and both run fast and independently.
- The team wants shorter files, yet ends up renaming classes without changing setups.
- Someone wants a “faster” test suite without measuring context misses, wait times, or per-test fixtures.

**Splitting classes does not automatically reduce scenarios or suite duration.** More classes with divergent contexts can even slow startup down. Before splitting, always compare **genuinely distinct configuration factors**.

### 7.3. Anti-Pattern: One Method Chaining a Long Sequence

```java
// PSEUDOCODE — not a complete compilable API call.
@Test
void everyOrderFlowInOneTest() {
    // Publish OrderSubmitted; wait; commit.
    // Publish OrderRejected; wait; query DB.
    // Publish PaymentAuthorized; wait for listener.
    // Retry; mutate fixture; wait.
    // Assert all outcomes at the very end.
}
```

When `PaymentAuthorized` never arrives, that single test fails and may **skip assertions and isolated cleanup** for earlier flows. One giant test **is not better** than three independent tests just because it has a single `@Test` annotation.

Good structure for each scenario:

```text
Given: isolated fixture, fresh input/correlation ID
When:  one meaningful business stimulus
Then:  one primary outcome + related assertions
After: properly scoped cleanup, independent of other classes
```

## 8. Splitting Classes While Keeping Context Caching and Module Rules Intact

Spring TestContext uses a **configuration key** to decide cache reuse. If two classes share:

- Module `orders`, `mode = STANDALONE`.
- `webEnvironment = NONE`.
- `@TestPropertySource` with the **exact same** property set.
- `@MockitoBean StockAvailability stock` with identical type, fallback qualifier, and reset policy.
- Equivalent Boot configuration, active profiles, imports, and context customizers.

...then they **can reuse** a single `ApplicationContext` within the same JVM. Splitting into `OrdersAcceptedScenariosTests`, `OrdersRejectedScenariosTests`, and `OrdersInputValidationTests` does not automatically cause three cold boots.

```mermaid
flowchart LR
    A["Accepted scenarios"] --> K["Context key: orders + STANDALONE + NONE"]
    B["Rejected scenarios"] --> K
    V["Input validation"] --> K
    K --> C["Cached ApplicationContext"]
    C --> R["Real OrderApplication / JPA"]
    C --> M["Mock public inventory.StockAvailability"]
```

### **Wrong** Ways to Split That Cost More

```java
// Class A:
@MockitoBean
StockAvailability stock;

// Class B:
@MockitoBean
StockAvailability inventory;
```

Despite identical types, **field-name fallback qualifiers** can alter bean override configurations in Spring Framework 6.2.

```java
// Class A:
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)

// Class B:
@ApplicationModuleTest // defaults to WebEnvironment.MOCK
```

These two classes have different bootstrap goals, so do not expect a shared context. Likewise, adding an extra `@TestPropertySource`, `@ActiveProfiles`, `@Import`, or `@DirtiesContext` triggers cache misses or invalidations.

**Do not force sharing when contracts truly differ.** One class requiring real Testcontainers and another mocking `inventory` are **two legitimate test groups**, even though they create two contexts. When only a mock field name or redundant property differs, standardize it.

### Static Architecture Checks Remain Essential

```java
// src/test/java/com/acme/store/ModuleArchitectureTests.java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`@ApplicationModuleTest` in Spring Modulith 1.4 sets `verifyAutomatically = true` by default. Still keep a standalone `verify()` JUnit test in CI so structure is checked even when test selection runs only validation or web slices and skips module integration classes.

Never use scenario-based splitting as an excuse to **mock the real `OrderApplication` or disable module verification**. Test restructuring is only valid when architectural and business evidence remain undiminished.

## 9. Measuring the Effect of Scenario Limits with the Right Metrics

### 9.1. Baseline by Test Group, Not Method Count

Track at minimum:

| Metric | Question it answers | What you must not infer |
| --- | --- | --- |
| JUnit invocations | How many scenarios/test rows ran? | Does not tell you context count |
| Per-test duration | Which scenarios dominate runtime? | Not the cold context startup |
| Event wait / timeout count | How many outcomes were awaited? | Does not prove listener correctness alone |
| DB inserts/cleanup | How heavy are the fixtures? | Does not prove transaction commit |
| Context cache `hitCount`/`missCount` | Was a context reused or bootstrapped? | One hit does not equal one JUnit class |
| Container/database startups | How often did infrastructure boot? | Cannot be inferred from test method count |
| Failures/flakiness | Which scenarios fail when run together or reordered? | Never delete scenarios just to turn green |

### 9.2. Run the Group in the Same JVM

Enable test logging:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

Illustrative Gradle command:

```bash
./gradlew test \
  --tests 'com.acme.store.orders.OrdersAcceptedScenariosTests' \
  --tests 'com.acme.store.orders.OrdersRejectedScenariosTests' \
  --tests 'com.acme.store.orders.OrdersInputValidationTests' \
  --rerun-tasks --no-build-cache
```

Inspect JUnit/Gradle test reports for **total invocations and per-method durations**, then examine cache logs to verify whether they reused the Spring context. `--rerun-tasks` prevents skipping up-to-date tasks; `--no-build-cache` prevents restoring Gradle outputs without **disabling** the Spring TestContext cache inside the test JVM.

### 9.3. Controlled Experiments

| Run | Change | Condition to hold constant | Results to record |
| --- | --- | --- | --- |
| A | One giant class with the same test invocations | Equivalent logic and assertions | Per-method durations, cache misses, total suite time |
| B | Split into accepted/rejected/validation as in lesson | **Do not drop** scenarios or coverage | Context count, total time, failure clarity |
| C | Rename mock field in one class | Equivalent test behavior | Did an extra context get created? |
| D | Group input variants using `@CsvSource` | Same input case set | Invocations still equal row count |
| E | Remove unnecessary `@DirtiesContext` | Proper fixture cleanup | Cold boots and isolation |
| F | Separate async consumer tests | Keep subscriber/event coverage | Timeout/flakiness of async group |

**Never invent arbitrary baselines** such as “max 3 seconds per class” or `assertThat(elapsedMs).isLessThan(500)` in JUnit. CI runners vary in CPU, I/O, JIT, Docker, and scheduling. Take multiple measurements in comparable environments, report variance/percentiles, and investigate regression root causes.

A class with few scenarios **is not proof of good performance** if it forces a fresh database/container each time. Conversely, a class with many straightforward validation rows can stay together as long as runs remain fast and readable.

## 10. Checklist, Hands-On Exercise, and Acceptance Criteria

### Checklist Before Merging or Splitting Scenarios

- [ ] Does each scenario verify **one primary invariant**, rather than bundling unrelated workflows into one `@Test`?
- [ ] Do test names clearly state **stimulus and outcome**, not generic names like `testHappyPath`/`testAll`?
- [ ] Do scenarios within a class share **the same bootstrap mode, profile, mock boundary, and DB/event policy**?
- [ ] Are synchronous input variants grouped cleanly with `@ParameterizedTest` while keeping invocation counts explicit?
- [ ] Is the `Scenario` DSL used only when **transactional stimuli and outcome events/state** are needed, without pointless waits?
- [ ] Do all event waits filter by predicate/correlation ID to avoid matching events from other scenarios?
- [ ] Does `@BeforeEach` allocate fresh state and `@AfterEach` clean up after every invocation, especially since `@ApplicationModuleTest` 1.4 uses `PER_CLASS`?
- [ ] Are there no mutable fields or shared singletons causing order-dependent behavior or parallel race conditions?
- [ ] Is `@DirtiesContext` avoided when merely masking leaky fixtures?
- [ ] Did class splits avoid inadvertently changing `@MockitoBean` field names/qualifiers, properties, or imports?
- [ ] Are DB/rollback failures, async listeners/retries, and HTTP/security still verified in appropriate test groups?
- [ ] Are the `ApplicationModules.verify()` architecture gate and module integration tests still enforced as required CI checks?
- [ ] Do you have per-test durations, cache hit/miss counts, and timeout stats demonstrating the benefit?

### Verified Hands-On Exercise

1. Create the `orders`/`inventory` sample project from section 3 with test-only H2; ensure `OrderApplication` and `orders`'s JPA repository are **real beans**.
2. Create the three JUnit classes from sections 4–5. Verify `OrderSubmitted` carries the expected `correlationId`, `sku`, `quantity`, and creates one row; `OrderRejected` carries the expected reason and creates no row; validation never invokes `inventory`.
3. Run each class **independently**, then run all three in a single test task. Results must not depend on test class order.
4. On an experimental branch, change the `@BeforeEach`-generated `correlationId` into a `final` field and add a second row-writing scenario. Observe the unique-constraint/dirty-state failure under `PER_CLASS`; revert afterward.
5. Create a large `@Test` calling two sequential stimuli and intentionally make the second scenario time out. Contrast diagnostic clarity against two independent test methods; discard the flawed test.
6. Add `@TestPropertySource` to only one class or rename the mock field `stock` → `inventory`; read cache logs to spot the extra context. Restore uniform configuration if the difference is unneeded.
7. Convert several validation cases to `@ParameterizedTest`; note explicitly that **invocation count does not drop**, only code duplication does.
8. If your project includes an async `@ApplicationModuleListener` consumer, place the subscriber test in the **listener's owning module**, use `Scenario.publish(...)`, and await outcomes by correlation ID; clean up committed data afterward.
9. Record a before/after report: scenario count, JUnit invocations, context misses, per-group durations, failure clarity, DB cleanup, and invariant coverage.
10. Run `ApplicationModules.of(StoreApplication.class).verify()` alongside every required CI suite; never use test selection to run only fast classes while skipping essential transaction/event integration tests.

### Acceptance Criteria

| Axis | Minimum evidence |
| --- | --- |
| **Scenario boundaries** | One primary stimulus/outcome per method; accepted/rejected/validation branches clearly separated |
| **Isolation** | Fresh correlation ID, targeted row cleanup; passes alone or in any order |
| **Module integration** | Real service/repository in `orders`; only external-module public API mocked |
| **Event contract** | Payloads matched by correlation ID, never picking up stale events |
| **Performance** | Cold context cost clearly separated from per-scenario setup/wait/cleanup |
| **Context reuse** | Two or three identically configured classes reuse the context per cache logs |
| **Architecture** | `ApplicationModules.verify()` passes; verification never disabled |
| **CI** | DB/async/HTTP/security groups preserved whenever they protect real contracts |

### Self-Check Questions

1. Is a `@ParameterizedTest` with five CSV rows one or five JUnit invocations?
2. Why doesn't splitting a 20-method class into four classes automatically make the test suite faster?
3. **In which phase** does a `Scenario.andWaitForEventOfType(...)` timeout cost arise, and does it require a new context?
4. What is the difference between **JUnit `PER_CLASS`** and the **Spring TestContext cache**?
5. Why can `final String correlationId = UUID.randomUUID().toString()` leak state between methods in Modulith 1.4?
6. Why doesn't `Scenario.stimulate(...)` automatically roll back committed JPA data at the end of an `@Transactional` test?
7. Why should `OrderSubmitted` be matched by correlation ID rather than event type alone?
8. Which invalid input variants belong in `@CsvSource`, and why do they need no event wait?
9. How can two classes in the same module with different `@MockitoBean` field names affect caching?
10. When should an `@ApplicationModuleListener` subscriber test live in another module?
11. What evidence proves a change in scenario/class count helped **without reducing coverage**?
12. Which quality gates must remain intact after refactoring the test suite?

## Summary

**Limiting the number of scenarios in a test class** means giving each class **one cohesive set of contracts, sensible setup, and independent test invocations** — not obeying a magic number cap. In Spring Modulith, a single class with multiple methods can reuse one cached context, and multiple classes sharing a configuration can also share that context. The dominant cost of event/database scenarios usually lies in **transactions, outcome waits, fixtures, and per-invocation cleanup**. Use the `Scenario` DSL when verifying event/state outcomes, `@ParameterizedTest` for synchronous input variants, and split classes when invariants, infrastructure, or timeouts diverge. Crucially, `@ApplicationModuleTest` 1.4 uses JUnit `PER_CLASS`, so mutable state must reset **per method**, events must correlate by ID, and data written by `Scenario` must be cleaned up explicitly because stimuli run in their own transactions. Measure per-test durations, context misses, and failure clarity before and after, while keeping `ApplicationModules.verify()` and essential database/event integration tests in CI.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules and the Scenario DSL](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — `@ApplicationModuleTest` API (`PER_CLASS`, `verifyAutomatically`)](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 — `Scenario` API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Framework 6.2 — TestContext Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework 6.2 — `@MockitoBean` and bean overrides](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [JUnit 5 — Parameterized Tests](https://docs.junit.org/5.12.2/user-guide/#writing-tests-parameterized-tests)
- [JUnit 5 — Test Instance Lifecycle](https://docs.junit.org/5.12.2/user-guide/#writing-tests-test-instance-lifecycle)
