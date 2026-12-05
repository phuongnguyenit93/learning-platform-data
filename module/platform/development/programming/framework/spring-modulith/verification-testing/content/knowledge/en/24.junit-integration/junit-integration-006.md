# Test Order and Why Order Dependency Should Be Avoided in JUnit Jupiter and Spring Modulith

## 1. Is a Test Green Because Business Logic Works, or Because It Ran in the Right Order?

Suppose the `order` module has two tests:

- Test **A** creates an order `order-001`.
- Test **B** reads that order back and checks that it still exists.

If B only passes after A has run, B is **not independent**: running B alone from an IDE fails; changing the ordering or running in parallel on CI can cause hard-to-reproduce failures. Worse still, B might stay green due to **leftover data from a previous run**, masking a real regression.

In a **Spring Modulith** application, this problem is even easier to trigger because multiple `@ApplicationModuleTest` classes share a cached Spring `ApplicationContext`, singleton beans, datasources, event publishers, and sometimes asynchronous listeners. A narrowly scoped module test **does not automatically** mean every piece of state is created fresh per JUnit method.

**Core principle:** Every test must prepare its own preconditions, perform its own action, and verify its own outcome; it must pass when **run alone**, **run before or after other tests**, and **re-run** in a properly initialized environment.

This lesson belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. The module builds skills in verifying boundaries via `ApplicationModules` and inter-module dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, combined with CI quality gates to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **JUnit execution order**, **test instance lifecycle**, **Spring context cache**, and **business data outliving a test**.
- Use `@TestMethodOrder`, `@Order`, and `MethodOrderer` implementations appropriately without relying on them to mask isolation bugs.
- Detect and fix the "later test relies on earlier test's output" anti-pattern.
- Write `@ApplicationModuleTest` classes with self-contained fixtures, `@MockitoBean`, `PublishedEvents`, and properly scoped cleanup.
- Use `MethodOrderer.Random` and reproducible seeds to uncover accidental dependencies between tests.
- Apply rollback/cleanup for databases, `Scenario` for event flows, and `ApplicationModules.verify()` as a CI quality gate.

## 2. How Does JUnit Jupiter Actually Determine Test Order?

JUnit Jupiter does **not promise** to run test methods in source declaration order, alphabetical order, or `@DisplayName` order when you do **not** configure an orderer. According to the JUnit User Guide, by default JUnit uses an algorithm that is **deterministic but intentionally nonobvious**.

That means:

1. A test suite generally runs in a repeatable order under identical conditions.
2. You must never treat that order as an **API or contract** that tests are allowed to depend on.
3. Changing versions, the set of methods, runner settings, test selection, or parallel execution can change the observed order.

### `MethodOrderer` Options

| Mechanism | Rule | Best Used When |
| --- | --- | --- |
| **Default** | Stable yet nonobvious algorithm | Tests are **order-independent** |
| `MethodOrderer.MethodName` | Sorts by method name and parameter list | Predictable presentation; must **not** turn names into dependencies |
| `MethodOrderer.DisplayName` | Sorts by display name | Ordering reports by human-readable names |
| `MethodOrderer.OrderAnnotation` | Sorts by `@Order` value | Cases where a **deliberate sequence** is needed with clear justification |
| `MethodOrderer.Random` | Pseudo-random order | **Detecting order-dependent tests** |

Example of explicit ordering configuration:

```java
package com.example.shop.testing;

import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class PresentationOrderExample {

    @Test
    @Order(1)
    void rejectsInvalidValues() {
        // Real assertions required in an actual application.
    }

    @Test
    @Order(2)
    void acceptsValidValues() {
        // Must not rely on side effects from the previous method.
    }
}
```

`@Order` on **test methods** only sorts numerically when JUnit has selected `MethodOrderer.OrderAnnotation` (explicitly or via default configuration). Placing `@Order(1)` without a matching orderer **does not guarantee the test runs first**.

**Do not confuse with class ordering:** `@TestClassOrder` with `ClassOrderer` controls the order of **test classes** or `@Nested` classes. `@TestMethodOrder` controls **test methods** within its scope. Neither substitutes for isolation.

## 3. Why Is Test-Order Dependency a Design Flaw?

```mermaid
flowchart LR
    A[Test A: creates order-001] -->|leaves state behind| S[(Bean / database / broker)]
    S --> B[Test B: reads order-001]
    R[Test runner changes order] -.-> B
    B -->|Missing fixture| F[Test fails]
```

A test that depends on another test typically shows these symptoms:

| Symptom | Possible Cause | What Is Being Masked |
| --- | --- | --- |
| Whole class passes, single method fails | Method relies on a fixture created by another method | Missing setup inside the test itself |
| Alphabetical run passes, renaming method fails | Accidental dependence on current order | Coupling to the runner instead of the business contract |
| CI behaves differently from IDE | Different context cache, profile, seed, test selection, database, or parallelism | Non-environment-independent behavior |
| A test only fails after another test runs | Leftover singleton/static data or mock stubbing | Failure to reset/clean up resources properly |
| DB test passes first time, fails second time | Unique key/record remains from previous run | No unique IDs or missing cleanup |
| Event test occasionally picks up wrong event | Shared correlation ID, async listener not yet finished | Overly broad assertion and race condition |

A common anti-pattern is **test B "verifying A's result"**. In that case there are no longer two independent tests, but really **one two-step scenario** mistakenly split across two JUnit methods. Merge both steps into **the same test** (Arrange–Act–Assert), or let B create its own precondition data.

## 4. Plain JUnit Anti-Pattern: Using `@Order` to Pass State

The following snippet shows **how not to write tests**; the learning goal is recognizing the issue, **not** using it as a standard CI test.

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.TestMethodOrder;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class FragileOrderTests {

    private final List<String> orders = new ArrayList<>();

    @Test
    @Order(1)
    void createOrder() {
        orders.add("order-001");
    }

    @Test
    @Order(2)
    void findPreviouslyCreatedOrder() {
        assertEquals(List.of("order-001"), orders);
    }
}
```

Because `PER_CLASS` uses **a single test instance** and `@Order` forces `createOrder()` to run first, the second test may pass. However, selecting **only** `findPreviouslyCreatedOrder()` from the IDE leaves the list empty and fails the test. Removing `@TestMethodOrder` or reversing the order also exposes the bug.

The flaw is not `@Order` itself; the flaw is that **test B fails to set up the state** B requires. Adding a comment saying "must run the whole class for test B to work" does not fix the lack of independence.

### Refactor: Each Test Creates the Data It Needs

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class IndependentOrderTests {

    private List<String> orders;

    @BeforeEach
    void createFreshFixture() {
        orders = new ArrayList<>();
    }

    @Test
    void createsOneOrder() {
        orders.add("order-001");
        assertEquals(1, orders.size());
    }

    @Test
    void readsOrderThatThisTestCreated() {
        orders.add("order-001");
        assertTrue(orders.contains("order-001"));
    }
}
```

Each test gets its own fixture and needs no guarantee about which method ran earlier. You can extract repeated setup steps into a **helper** called by each test, as long as the helper does not rely on another test having run first.

### Arrange–Act–Assert Checklist

For every test case, ask yourself:

1. **Arrange:** Does the test prepare all required data, mocks, profiles, and conditions on its own?
2. **Act:** Is the action under verification invoked **within this same test case**?
3. **Assert:** Does the verified outcome belong strictly to the stimulus just triggered?
4. **Cleanup:** Are side effects rolled back/deleted so later tests are unaffected?

## 5. A Special Trap in `@ApplicationModuleTest`: `PER_CLASS` Lifecycle

According to the Javadoc of **Spring Modulith 1.4**, `@ApplicationModuleTest` is meta-annotated with `@SpringBootTest`, the Modulith extensions, and `@TestInstance(PER_CLASS)`. That means in that version, JUnit can reuse **the same test class instance** across multiple test methods.

Alongside that, the **Spring TestContext cache** can reuse one `ApplicationContext` across multiple methods or classes with equivalent configurations. These are **two different lifecycle levels**:

| Piece of State | Where Does It Live? | Why Can It Leak? |
| --- | --- | --- |
| Java field on the test class | `PER_CLASS` test instance | Another test reads a field mutated earlier |
| `static` field | JVM/classloader | Retains values across multiple test classes |
| `@Service`/`@Repository` singleton | Spring `ApplicationContext` | Context is cached and beans are not recreated |
| Mockito bean `@MockitoBean` | Spring TestContext | Mock is reset per policy, which does not reset other business state |
| H2/PostgreSQL, Redis, message broker | Infrastructure outside test instance | Data persists after the JUnit method finishes |
| Async listener/cross-thread transaction | Separate executor and transaction | Side effects may arrive late or already be committed |

**Do not infer:** "`@TestInstance(PER_METHOD)` recreates the Spring context for every test." It only affects the **test object** lifecycle. Likewise, `@TestInstance(PER_CLASS)` **does not force** tests to depend on each other — just avoid using mutable fields to pass data.

When using Spring Modulith 2.x or another stack, check the Javadoc for that exact version rather than assuming every version shares the same meta-annotations. The rule of test-case independence holds regardless of lifecycle.

## 6. Preparing a Sample Application with Observable State

The Java examples below use **Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs; Java 17+. `@MockitoBean` was introduced in Spring Framework 6.2. For Spring Boot 4/Spring Modulith 2.x, check the matching versions and package imports.

The application contains an `order` module, a public `inventory` API, and an independent `notification` module. To make state clearly observable, the example uses an **in-memory `OrderBook`** inside the `order` module; in a production application this can be replaced by a JDBC/JPA repository.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── StockAvailability.java
│   │   └── StockAvailabilityService.java
│   ├── order/
│   │   ├── OrderRecord.java
│   │   ├── OrderBook.java
│   │   ├── OrderPlaced.java
│   │   └── OrderService.java
│   └── notification/
│       └── NotificationFacade.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── FragileOrderModuleTests.java
    │   └── IndependentOrderModuleTests.java
    └── ModuleArchitectureTests.java
```

### Maven Dependencies

In a project already managing compatible Spring Boot and Spring Modulith BOMs:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

This is the required dependency snippet, not a complete `pom.xml`. The core example omits datasources/brokers to illustrate test-order issues; later sections examine extending to real databases and listeners.

### Root Application Configuration

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### Public API of the `inventory` Module

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/StockAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

The `order` module depends only on the **public interface** `StockAvailability`, without importing classes from `inventory.internal`. In the `STANDALONE` `@ApplicationModuleTest`, `StockAvailabilityService` is intentionally replaced by a mock.

### Order Record and In-Memory Store

File `src/main/java/com/example/shop/order/OrderRecord.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRecord(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderBook.java`:

```java
package com.example.shop.order;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class OrderBook {

    private final ConcurrentMap<UUID, OrderRecord> records =
            new ConcurrentHashMap<>();

    public void save(OrderRecord order) {
        if (records.putIfAbsent(order.orderId(), order) != null) {
            throw new IllegalStateException("DUPLICATE_ORDER");
        }
    }

    public Optional<OrderRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }

    public int count() {
        return records.size();
    }
}
```

`OrderBook` is a Spring singleton bean: its map is shared across calls when the context is cached. The `deleteById` API is used in the example to delete **only the test case's own record** rather than blindly wiping all context data. In a production application with a database, design transactions/cleanup accordingly.

### Event and Use Case of the `order` Module

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability stock;
    private final OrderBook book;
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public OrderService(StockAvailability stock,
                        OrderBook book,
                        ApplicationEventPublisher events,
                        @Value("${orders.max-quantity:3}") int maxQuantity) {
        this.stock = stock;
        this.book = book;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public void place(UUID orderId, String sku, int quantity) {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }
        book.save(new OrderRecord(orderId, sku, quantity));
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));
    }
}
```

The business logic rejects invalid input **before calling inventory**, rejects out-of-stock orders **before saving**, and only publishes the event after saving the record. There is no `@Transactional` in this in-memory example: therefore, do not assume writing to the map and publishing the event form an atomic database transaction. To test atomicity in a real system, use JPA/JDBC transactions and appropriate event listeners.

Add an independent bean in the `notification` module to observe scanning limits:

```java
package com.example.shop.notification;

import org.springframework.stereotype.Service;

@Service
public class NotificationFacade {
    public String status() {
        return "ready";
    }
}
```

This bean is not instantiated by default in a `STANDALONE` test of `order`. The rest of the lesson uses this sample application to compare order-dependent tests with independent tests.

## 7. Anti-Pattern in Module Tests: "Create First, Verify Later"

File `src/test/java/com/example/shop/order/FragileOrderModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

// ANTI-PATTERN: for analysis only, do not include in CI as a standard test.
@ApplicationModuleTest
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class FragileOrderModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderBook book;
    @MockitoBean StockAvailability stock;

    private UUID orderId;

    @Test
    @Order(1)
    void createsOrderForAnotherTest() {
        given(stock.available("SKU-READY", 2)).willReturn(true);

        orderId = UUID.randomUUID();
        orders.place(orderId, "SKU-READY", 2);
    }

    @Test
    @Order(2)
    void readsOrderCreatedByPreviousTest() {
        assertThat(orderId).isNotNull();
        assertThat(book.findById(orderId)).isPresent();
    }
}
```

This is a **deliberately flawed example**. Because Spring Modulith 1.4 applies `PER_CLASS`, the `orderId` field can retain its value between both methods; meanwhile, `OrderBook` is a singleton in the Spring context. `@Order(1)` and `@Order(2)` ensure B usually runs after A when running the whole class.

**Experiment to see the bug:**

1. Run the whole class under `OrderAnnotation`: most likely both tests pass.
2. Run only `readsOrderCreatedByPreviousTest()`: `orderId` is unset and the first assertion fails.
3. Remove `@TestMethodOrder` or switch to `MethodOrderer.Random`: numeric order is no longer guaranteed, so B may run before A and fail.
4. Re-run against the same context after A created an order: the record may still exist, exposing unrelated data to another test.

The first test also has **no assertions** verifying order creation and **no cleanup** of the record afterward. Using `@Order` here masks **two independent design flaws**: missing assertions and missing test isolation.

## 8. The Right Fix: Each Module Test Creates Its Own ID, Asserts, and Cleans Up

File `src/test/java/com/example/shop/order/IndependentOrderModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order — order-independent behaviors")
@ApplicationModuleTest
@TestPropertySource(properties = "orders.max-quantity=3")
@TestMethodOrder(MethodOrderer.Random.class)
class IndependentOrderModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderBook book;
    @MockitoBean StockAvailability stock;

    @Test
    @DisplayName("In stock → saves matching order and publishes OrderPlaced")
    void savesAndPublishesOrderWhenStockIsAvailable(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();

        try {
            given(stock.available("SKU-READY", 2)).willReturn(true);
            orders.place(id, "SKU-READY", 2);

            assertThat(book.findById(id))
                    .contains(new OrderRecord(id, "SKU-READY", 2));
            assertThat(events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id))
                    .hasSize(1);
            then(stock).should().available("SKU-READY", 2);
        } finally {
            book.deleteById(id);
        }
    }

    @Test
    @DisplayName("Invalid quantity → does not call inventory, save, or publish event")
    void rejectsInvalidQuantityWithoutSideEffects(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();

        try {
            assertThatThrownBy(() ->
                    orders.place(id, "SKU-READY", 4))
                    .isInstanceOf(IllegalArgumentException.class)
                    .hasMessage("INVALID_ORDER");

            then(stock).shouldHaveNoInteractions();
            assertThat(book.findById(id)).isEmpty();
            assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        } finally {
            book.deleteById(id);
        }
    }

    @Test
    @DisplayName("Out of stock → rejects before saving or publishing event")
    void rejectsUnavailableStockWithoutSideEffects(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();

        try {
            given(stock.available("SKU-OUT", 1)).willReturn(false);

            assertThatThrownBy(() ->
                    orders.place(id, "SKU-OUT", 1))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("OUT_OF_STOCK");

            assertThat(book.findById(id)).isEmpty();
            assertThat(events.ofType(OrderPlaced.class)).isEmpty();
            then(stock).should().available("SKU-OUT", 1);
        } finally {
            book.deleteById(id);
        }
    }
}
```

### Why Is the New Version Order-Independent?

- **Each test creates its own `UUID`**, eliminating shared fields like `orderId` from the anti-pattern.
- **Each test drives its own stimulus**: stubbing the mock, calling the use case, and verifying the outcome all occur inside the same method.
- **Scoped assertions**: querying the record by the test's own `id`, filtering `OrderPlaced` by correlation ID, and verifying no events on rejection paths.
- **`finally` cleanup** runs even if an assertion fails mid-test; there is no need for a "cleanup test" scheduled **after** another test.
- **`@MockitoBean` is reset by Spring Test** under default policies between test methods; each method still explicitly stubs the data it uses.
- **`MethodOrderer.Random`** is used here as an **independence check/diagnostic**, not a requirement for the business feature to work.

The class loads via `@ApplicationModuleTest` on the `order` module in `STANDALONE` mode. `OrderService` and `OrderBook` are real beans of `order`; `StockAvailability` is a mock at the `inventory` module API boundary. The test does **not** pretend to verify real `StockAvailabilityService` logic.

**Scope limitation of the example:** `OrderBook` is a synchronous in-memory repository. Using `finally` to delete the record by ID afterward is sufficient for illustration, yet in real applications with async listeners, database transactions, or message brokers, cleanup may need to wait for side effects to finish; later sections cover those separately.

### Why Not Wipe the Entire `OrderBook` in `@BeforeEach`?

Deleting every record before each test looks simple, yet it can break another test case running in parallel or hide bugs caused by late-arriving side effects. **Deleting by the test case's own ID** is safer when multiple tests share a datasource/context. If a test truly needs a "completely empty database" state, use a separate database/schema/transaction or an explicitly managed fixture rather than deleting all data you do not own.

## 9. `@BeforeEach`, `@AfterEach`, and `@TestInstance`: Use for the Right Purpose

JUnit Jupiter provides callbacks to allocate/reclaim per-test resources:

| Tool | When Does It Run? | Appropriate Use |
| --- | --- | --- |
| `@BeforeEach` | Before **each** test method or invocation | Reset local temporary variables, create specific fixtures |
| `@AfterEach` | After **each** test method or invocation | Delete resources just created by that test |
| `@BeforeAll` | Before all tests in the class | Set up genuinely shared, immutable resources |
| `@AfterAll` | After all tests in the class | Close shared resources |
| `@TestInstance(PER_METHOD)` | JUnit creates a new instance per method/invocation | Limits accidental sharing of instance fields |
| `@TestInstance(PER_CLASS)` | JUnit reuses the same class instance | Convenient for constructor/non-static `@BeforeAll`, but requires managing mutable fields |

A pattern using `@AfterEach` instead of `try/finally`:

```java
@ApplicationModuleTest
class OrderCleanupExample {

    @Autowired OrderBook book;

    private UUID createdOrderId;

    @BeforeEach
    void resetTestLocalTracking() {
        createdOrderId = null;
    }

    @AfterEach
    void deleteOnlyWhatThisTestCreated() {
        if (createdOrderId != null) {
            book.deleteById(createdOrderId);
        }
    }

    // @Test: assign createdOrderId before saving order,
    // then use the same ID to query/assert.
}
```

This is a **structural template**, not a complete test. It requires importing `Autowired`, `BeforeEach`, `AfterEach`, `UUID`, and `ApplicationModuleTest` when used in a project. The `createdOrderId` field pattern is **safe only in sequential execution** or when tracking state is isolated per invocation. Under `PER_CLASS` and parallel execution, methods can overwrite this field: prefer `try/finally` with **local variables** or an appropriate per-invocation fixture mechanism.

**Avoid confusion:** `@BeforeEach` also does not clear `static` fields, databases, brokers, or Spring singletons unless you write explicit cleanup logic. `PER_METHOD` does not reset `ApplicationContext`. `@DirtiesContext` should only be used when the context is genuinely altered beyond safe reuse, not as a default per-method workaround.

## 10. Order of `@Nested` Tests and Scenario Groups

JUnit Jupiter's `@Nested` groups contexts, **not** dependencies of the form "group A runs to prepare data for group B." Inner classes can use the outer class's `@BeforeEach`; outer setup runs before inner setup. Even so, never assume a "Create" group will run before a "Read" group.

```java
@DisplayName("Order — independent scenarios")
class IndependentNestedScenarios {

    @Nested
    @DisplayName("When an order is valid")
    class ValidOrder {
        @Test
        void createsAnOrderWithItsOwnFixture() {}
    }

    @Nested
    @DisplayName("When reading an order")
    class ReadOrder {
        @Test
        void createsFixtureAndReadsItWithinSameTest() {}
    }
}
```

The block above only illustrates **naming and grouping**, without business assertions. When you want to **order nested groups for presentation**, JUnit provides `@TestClassOrder(ClassOrderer.OrderAnnotation.class)` on the outer class alongside `@Order` on `@Nested` classes. Still, **display order must never become a data precondition**.

If a real workflow has **three mandatory steps** such as create order → confirm payment → complete, write **one scenario test with all three steps** and assertions at the relevant points. That way you express the true **business** order without depending on **JUnit method** order.

## 11. Databases and Transactions: Rollback Does Not Mean Everything Is Clean

When the in-memory `OrderBook` is replaced with a JPA/JDBC repository, the database becomes a source of **shared state**. Many order-dependency bugs happen when one test inserts a record without removing it, causing a subsequent test to hit a duplicate unique key or read stale rows from an earlier run.

Spring TestContext supports **test-managed transactions** when the context has a `PlatformTransactionManager` and the test is annotated with `@Transactional`. By default, this transaction is **rolled back after each test method**. In simple synchronous cases, this provides convenient isolation:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
class OrderJdbcTransactionTests {

    @Test
    @Transactional
    void persistsAnOrderWithinThisTestTransaction() {
        // @Autowired real JdbcTemplate/Repository.
        // Generate unique orderId, insert, then query/assert that exact ID.
        // Test transaction rolls back by default after the method.
    }
}
```

This is a **conceptual skeleton**, not a standalone runnable test with the in-memory app from Section 6. To verify real JDBC/JPA, you need database dependencies, a `DataSource`, schema, repository, and full assertions. `@Transactional` does not create a database or transaction manager on its own.

### Distinguishing Transaction Types and Cleanup Timing

| Case | Transaction / Side-Effect Scope | Isolation Strategy |
| --- | --- | --- |
| Repository called synchronously inside `@Transactional` test | Usually joins the test-managed transaction | Roll back after test; unique IDs per test |
| `@BeforeEach` and `@AfterEach` of a transactional test | Run inside the test-managed transaction per Spring TestContext | Can prepare/clean up data within the transaction |
| `@BeforeAll` and `@AfterAll` | Not automatically inside per-test transactions | Use explicit transactions if needed |
| `@Transactional(propagation = REQUIRES_NEW)` in application code | May commit in a separate transaction | Explicit cleanup; do not rely on test rollback |
| `@TransactionalEventListener(AFTER_COMMIT)` | Listener waits for source transaction to commit | Default test rollback may prevent the listener from running |
| Real HTTP server / `@Async` listener | May use another thread and transaction | Wait for completion and delete data it created |
| `Scenario.stimulate(...)` or `publish(...)` | Stimulus uses a separate transaction to trigger event listeners | Clean up committed side effects |

**Especially dangerous:** wrapping database work that relies on a test-managed transaction inside JUnit's `assertTimeoutPreemptively(...)`. Spring TestContext binds the transaction to the executing thread; preemptive timeouts can run the body on a different thread and **write data outside the transaction being rolled back**. For transaction tests, prefer non-thread-switching timeouts or condition-waiting mechanisms built for async flows.

If a test specifies `@Commit` or `@Rollback(false)`, data can intentionally persist after the method, yet it must never be treated as a fixture "for the next test." When verifying post-commit behavior, **commit and assert inside the same test case**, then clean up the persisted data created.

### Example of a Deliberate "After Commit" Check

Spring Test supports `TestTransaction` to control ending the current transaction inside an `@Transactional` test. Illustrative template:

```java
@Test
@Transactional
void recordIsVisibleAfterExplicitCommit() {
    // Create record with a unique UUID using the real repository.

    TestTransaction.flagForCommit();
    TestTransaction.end(); // Ends and commits the test transaction.

    // Query again after commit, using the ID just created, in the same test case.
    // Delete committed data with explicit cleanup.
}
```

The snippet above requires importing `org.springframework.test.context.transaction.TestTransaction` and real database infrastructure. It does **not** run standalone because repository and assertions are omitted, yet it demonstrates a crucial rule: **never split "commit" into test A and "verify commit" into test B**.

## 12. Event Flows and Async Listeners: Temporal Dependency Is Also Dependency

Spring Modulith encourages cross-module communication via domain events where appropriate. For example, `order` publishes `OrderPlaced`, and `notification` handles the event after transaction commit. If test B runs right after test A and waits to see "notification sent," it could be observing:

- An event published by A, not B's stimulus.
- A's listener still running asynchronously when B starts.
- An uncleaned database/event publication log.
- An event of the same type with the **wrong correlation ID**.

**Do not write** "test A publishes event → test B waits for consumer." When the goal is **a complete event flow**, put both the stimulus and the assertion inside **one test**.

### `PublishedEvents` and `Scenario` Answer Different Questions

| API | Question It Helps Answer | What It Does **Not** Prove Alone |
| --- | --- | --- |
| `PublishedEvents` | Within the test case, was the source event published with the right payload/ID? | Whether a consumer in another module handled it successfully |
| `Scenario` | After a stimulus, does the expected resulting event or state appear within the timeout? | Real broker protocols, retries, or serialization if not used in the test |

Event-flow test template (assuming the application has been **extended** with a listener and `NotificationSent` type in `notification`, plus the required transaction manager):

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.notification.NotificationSent;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationFlowTests {

    @MockitoBean StockAvailability stock;

    @Test
    void handlesThisOrderEventWithoutRelyingOnPreviousTests(
            Scenario scenario) {

        UUID id = UUID.randomUUID();

        scenario.publish(new OrderPlaced(id, "SKU-01", 1))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(NotificationSent.class)
                .matching(event -> event.orderId().equals(id))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

This is a **structural template, not yet runnable with the minimal project** from Section 6: you must define `NotificationSent`, the `notification` listener, transaction infrastructure beans, and appropriate cleanup for side effects. A default `STANDALONE` `@ApplicationModuleTest` in `order` **does not automatically load the `notification` consumer**, because `notification → order` points in the reverse dependency direction; `extraIncludes` explicitly adds the listener module.

In this test:

1. The input event is created **right inside the test case**; it does not wait for another test to publish.
2. A unique `UUID` filters resulting events, preventing matches from other test cases.
3. `Scenario` waits on a condition with a timeout rather than relying on `Thread.sleep(1000)` or timing from an earlier test case.
4. If the listener writes to a DB or publication registry, add cleanup **after processing finishes**, usually via `Scenario`'s cleanup callback or ID-isolated fixtures.

**Do not abuse increasing timeouts** to hide bugs. If a scenario only passes after another test case, check listener registration, transaction commits, context scope, leftover data, and correlation IDs first.

## 13. Detecting Order Dependencies Using Random Order with a Reproducible Seed

`MethodOrderer.Random` is very useful as a **stress test for order tolerance**, though it cannot offer absolute proof that zero state leakage remains.

### 13.1. Choosing Random Order Directly on a Test Class

```java
@TestMethodOrder(MethodOrderer.Random.class)
class RandomizedScenarioTests {

    @Test
    void testWithOwnFixtureA() {}

    @Test
    void testWithOwnFixtureB() {}
}
```

This merely **illustrates configuring the orderer**; two empty methods are not valuable business tests. `IndependentOrderModuleTests` in Section 8 applied this orderer to tests with real assertions.

### 13.2. Setting Default Ordering in `junit-platform.properties`

A JUnit Jupiter 5.x configuration can live in `src/test/resources/junit-platform.properties`:

```properties
# Only when diagnosing suite-wide order dependencies:
junit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default=org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed=20261126
```

Explanation:

- `junit.jupiter.testmethod.order.default` chooses the **default method orderer**; classes with their own `@TestMethodOrder` can override it.
- `junit.jupiter.testclass.order.default` chooses the orderer for **test classes**. Class order and method order are **two separate settings**.
- `junit.jupiter.execution.order.random.seed` is a `long` integer. Using a fixed seed allows **reproducing the exact ordering** when execution conditions remain unchanged.
- One seed generates **one reproducible permutation**; running multiple seeds in a diagnostic job increases the odds of spotting hidden dependencies. Never treat a single green seed as complete proof.

**Important:** Placing this configuration in the project-wide `junit-platform.properties` file applies broadly to tests lacking a higher-priority configuration. It is an **example for deliberate testing**, not a recommendation to silently randomize all production tests uncontrollably.

### 13.3. Using the Seed When Reproducing Failures in CI

When a random-order job fails, record the seed, JUnit version, test selection, profile, Spring context configuration, and parallel execution status. You can pass the seed via a JVM system property when running tests:

```text
-Djunit.jupiter.execution.order.random.seed=20261126
```

The snippet above is a **JVM argument**, not a standalone build command. How you pass arguments through Maven Surefire or Gradle test tasks depends on each project's configuration; if a plugin forks JVMs, ensure the property reaches the **JVM running JUnit**.

Checks to run when a failure surfaces:

1. Run the **failing test alone** in a clean environment.
2. Run the whole class with the **recorded seed**, keeping the potentially interfering tests included.
3. Change the seed to identify which test starts causing side effects.
4. Inspect DB data, mock interactions, singleton/static state, async executors, and the context cache.
5. **Fix the fixture/isolation**, rather than finishing by adding `@Order` to "force the test green again."

### 13.4. Test Order vs. Parallel Execution

Random method order changes **sequence**; parallel execution can cause two test cases to **run concurrently**. These are two independent issues. A suite that passes under sequential random-order runs is not automatically safe when multiple methods share a `@MockitoBean`, H2 database, or mutable singleton in parallel.

If you cannot guarantee isolation for shared resources, run tests sequentially where sensible; when parallelism is needed, use isolated data/schemas/tenants or resource protection mechanisms (such as JUnit `@ResourceLock`) per real design. **`@Order` is not a synchronization tool** and does not replace resource locks.

## 14. Order-Independent Tests Do Not Guarantee Correct Module Architecture

An `order` test may pass in every permutation while the code still violates boundaries, e.g., importing a class from `inventory.internal`. Conversely, `ApplicationModules.verify()` may confirm valid dependencies while a database test still fails due to leftover data from an earlier test. These are **two complementary groups of quality gates**.

Spring Modulith provides the `ApplicationModules` model to verify structure without needing a Spring `ApplicationContext`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void modulesRespectDeclaredArchitecturalBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks architectural constraints enforced by Spring Modulith, including **dependency cycles** and illegal access to internal packages of other modules. If the project uses `allowedDependencies` to restrict allowed module references, those rules must also be declared properly in the model before expecting `verify()` to detect violations.

`@ApplicationModuleTest` in Spring Modulith 1.4 has `verifyAutomatically = true` by default; however, an **independent** architecture test remains valuable because CI may selectively run module tests while the architecture gate must always run.

### Designing a Pipeline That Does Not Rely on "Test A Prepares for Test B"

A suggested job/stage sequence:

```mermaid
flowchart TD
    C[Pull request] --> A[Architecture gate: ApplicationModules.verify]
    A --> U[JUnit unit tests]
    U --> M[ApplicationModuleTest: module behavior]
    M --> I[Selected DB / cross-module / event integration]
    I --> F[Full application smoke / regression]
    M -. Diagnostic job .-> R[Random order + multiple seeds]
    R --> Q[Analyze isolation failures if any]
```

Stages **may run sequentially at the pipeline level** because they serve different goals and weights; that **must never become a data precondition** between tests. An integration test stage must never implicitly rely on database records inserted earlier by unit tests.

| Quality Gate | What It Protects | Failure Signal |
| --- | --- | --- |
| JUnit unit tests | Pure Java rules | Logic assertion fails |
| `@ApplicationModuleTest` `STANDALONE` | Behavior/wiring inside a module with controlled external APIs | Missing bean or broken business branch |
| `DIRECT_DEPENDENCIES` / `extraIncludes` | Real interactions between related modules | Module communication or listener error |
| Database/event tests | Transactions, persistence, event flows, and durable side effects | Wrong record/event, timeout, dirty data |
| Random-order diagnostic | Independence of test cases | Test fails only under a different order/seed |
| `ApplicationModules.verify()` | Structural rules and module dependencies | Cycle, internal access, or declared rule violated |
| `@SpringBootTest` smoke | All modules starting together with shared config | Bean, datasource, or whole-app startup failure |

### `@Tag`: Grouping Without Filtering Out the Architecture Gate

`IndependentOrderModuleTests` in Section 8 uses `@Tag("module")`; `ModuleArchitectureTests` uses `@Tag("architecture")`. If a Gradle task only has:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("module")
    }
}
```

then tests **without the `module` tag** — including architecture tests — may be skipped by that task. Configure a dedicated job/task or appropriate filters so the architecture gate is always mandatory. Real Maven/Gradle projects run JUnit via `./mvnw test` or `./gradlew test` per configured plugins/tasks; **never** assume every task in every project automatically runs all test groups.

**Note on "fail fast":** Running fast or previously failed tests first can optimize CI wait time; that is **job scheduling order**, not business tests sharing state to pass.

## 15. Diagnostic Table for Order or Shared-State Failures

| Symptom | Investigation Step | Resolution |
| --- | --- | --- |
| Fails only when a single method runs alone | Does the test create its own fixture/ID or read a field from another method? | Move setup into the same test case or `@BeforeEach` |
| `@Order(2)` fails when `@Order(1)` is removed | Direct dependency exists between test methods | Merge into one scenario, or give B its own fixture |
| Random test fails when seed changes | Static/singleton state, DB data, mocks, or event listeners | Reproduce with seed, identify polluting test, clean up/roll back |
| Renaming a method breaks a test | Accidentally relying on default/MethodName orderer | Do not depend on name order; fix fixtures |
| `@ApplicationModuleTest` affected by prior test | Cached context reuses singletons, `PER_CLASS` test instance, or stored data | Do not pass state via fields; reset resources properly |
| Mockito verify sees unexpected interactions | Shared mock/stub or improperly reset interactions | Stub per test; check reset policy and parallelism |
| `DUPLICATE_ORDER` or unique key collision | Record from prior case not deleted or hardcoded ID | Unique IDs; proper transaction rollback/cleanup |
| `@Transactional` test leaves DB records | Code opens another transaction, commits separately, or runs on another thread | Check propagation/threads; clean up committed data |
| `AFTER_COMMIT` listener never runs | Test transaction rolls back instead of committing | Use a committing stimulus and observe results in the same test |
| Event test picks up wrong `orderId` | Predicate checks type only, without correlation ID filter | Use unique IDs and accurate `matching(...)` predicates |
| `Scenario` times out under heavy CI load | Listener not loaded, async exception, uncommitted transaction, or timeout too low | Investigate root cause, logs, wait conditions; do not just sleep/raise timeout |
| Parallel runs make tests flaky | Two tests write the same record or stub the same mock in a cached context | Isolate resources; control parallel scheduling |
| `@DirtiesContext` makes suite extremely slow | Forcing constant context reloads to cure state leakage | Clean up data properly; dirty context only when truly necessary |
| Module tests pass while CI architecture fails | Code depends on wrong package/module | Fix structure; do not add `@Order` or widen bootstrap |

### A Repeatable Investigation Process

1. **Reproduce:** Run the failing test alone and the full class; save the seed if using random order.
2. **Isolate the culprit:** Toggle preceding tests on/off to see which test case leaves state behind.
3. **Inspect state layers:** Test instance, `static`, Spring singletons, Mockito, DB, broker, transactions, async listeners.
4. **Check scope:** Does the data belong to the module under test? Which module's listeners are bootstrapped?
5. **Fix the root cause:** Generate unique IDs, keep setup in the same test, filter assertions by correlation ID, clean up/roll back, or split contexts when genuinely needed.
6. **Prevent recurrence:** Run tests individually, across multiple seeds, full pipeline, and `ApplicationModules.verify()`.

If a test only passes when "not run in parallel," that is a signal worth recording; still, distinguish **genuinely non-shareable resource constraints** from **non-independent test fixtures**. Marking tests sequential should be a reasoned decision, not a default bandage.

## 16. Practice Exercises and Checklist

### Exercises

1. Run `FragileOrderTests` in Section 4 under `PER_CLASS` and `OrderAnnotation`. Then run only `findPreviouslyCreatedOrder()` and explain why it fails.
2. Refactor the anti-pattern into `IndependentOrderTests`; try reversing the two method names, running each method alone, and checking the results.
3. Run `FragileOrderModuleTests` and then apply `MethodOrderer.Random`. Record the failing seed; distinguish the `orderId` field bug from state inside the `OrderBook` singleton.
4. Run `IndependentOrderModuleTests` with at least three seeds. Why do three green runs increase confidence without providing absolute proof of no race conditions?
5. Replace `OrderBook` with a JPA/H2 repository. Write two independent test cases with distinct IDs, use `@Transactional`, and verify rollback after each case.
6. Intentionally create a `REQUIRES_NEW` application method that writes and commits data; observe why the JUnit transaction rollback does not clean up that record.
7. Add a `@TransactionalEventListener(AFTER_COMMIT)` listener in `notification`, and use `Scenario` to test both stimulus and resulting event in **one method** with a unique ID.
8. Try running two test cases sharing `@MockitoBean` in parallel inside the same context. Analyze how stubbing/verification can interfere; propose isolation or sequential configuration.
9. Create a `@Nested` class containing "create order" and "read order" groups, intentionally making the read group depend on the create group. Refactor so each nested test prepares its own required data.
10. Deliberately have `order` import an `inventory.internal` class. Run `ApplicationModules.verify()` and explain why randomized test ordering cannot reliably detect this category of error.
11. Configure a CI job running only the `module` tag and confirm the architecture test is skipped; then split out a mandatory `architecture` job to block invalid dependencies.
12. Write a complete "create order → pay → complete" test inside **one test case**, then compare it against three `@Order(1/2/3)` tests sharing DB state. Why does a single test case represent the business workflow more faithfully?

### Pre-Commit Checklist

| Question | Passing Criterion |
| --- | --- |
| Does each test pass when run individually? | Every test creates all its own preconditions |
| Does changing method order alter the result? | No, unless an explicit sequence is intentionally designed and isolated |
| Is state passed through mutable or `static` fields? | Never relies on outputs from an earlier test case |
| Do Spring singletons/caches retain data? | Side effects are controlled without wiping another test's data |
| Is `@MockitoBean` stubbed/verified per test? | No reliance on interactions from prior tests |
| Do DB fixtures have unique IDs, transactions, and cleanup? | No key collisions or reliance on leftover data |
| Can async listeners keep running past the test? | Explicit wait conditions and timely cleanup |
| Do `PublishedEvents`/`Scenario` filter by correlation ID? | Never picks up events from other test cases |
| Does random order record a seed to reproduce failures? | Seed, JUnit version, and runner settings captured |
| Is parallel execution safe? | No uncontrolled shared mutable state |
| Does CI protect module boundaries? | Mandatory `ApplicationModules.verify()` runs |

**Key takeaway:** JUnit Jupiter supports `@TestMethodOrder` and `@Order`, yet **execution order is not a fixture-management tool**. A good test case sets up its own state, uses unique IDs, runs its own action and assertions, and rolls back/cleans up side effects. In Spring Modulith, pay close attention to `@ApplicationModuleTest`, the `PER_CLASS` lifecycle in version 1.4, Spring context caching, singletons, transactions, and async events. Use random ordering as a **coupling detector**, not fixed ordering to hide coupling; and pair event/database verification with `ApplicationModules.verify()` in CI to prevent both business regressions and architectural violations.

### References

- [JUnit 5.14.4 User Guide — Test Execution Order](https://docs.junit.org/5.14.4/writing-tests/test-execution-order.html)
- [JUnit 5.14.4 API — MethodOrderer.Random and Random Seed](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/MethodOrderer.Random.html)
- [JUnit User Guide — Test Instance Lifecycle](https://docs.junit.org/5.14.4/writing-tests/test-instance-lifecycle.html)
- [JUnit User Guide — Nested Tests](https://docs.junit.org/5.14.4/writing-tests/nested-tests.html)
- [Spring Modulith 1.4 Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
