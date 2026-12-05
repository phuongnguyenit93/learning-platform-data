# Nested Tests for Scenario Groups in JUnit Jupiter and Spring Modulith

## 1. Why Group Tests by Scenario?

A business module typically has multiple branches to verify. For instance, the `order` module might **accept an order** when input is valid and stock is available, **reject** when out of stock, or **fail fast** if quantity is invalid. If all tests sit side by side in a single long class, similar setup conditions are repeated, method names become hard to read, and CI reports fail to show the failure context clearly.

JUnit Jupiter provides `@Nested` to create **non-static nested test classes** inside an outer test class. Each nested class can represent a *scenario* or a group of situations. With `@DisplayName` and `@BeforeEach`, the test structure mirrors the business rules:

```text
Order — verifying ordering business logic
├── When order is valid and stock is available
│   ├── Publishes OrderPlaced with matching ID
│   └── Accepts maximum allowed quantity
├── When inventory reports out of stock
│   └── Rejects and does not publish OrderPlaced
└── When input data is invalid
    ├── Blank SKU → rejects before calling inventory
    └── Negative, zero, or over-limit quantity → rejects
```

The lesson title **"Nested tests for scenario groups"** refers primarily to JUnit Jupiter's `@Nested` feature. Distinguish this from **`org.springframework.modulith.test.Scenario`**, which is a separate API for testing *stimulus → event/state change* chains in Spring Modulith. The two tools can be combined, but neither replaces the other.

This lesson belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module: building skills to verify boundaries with `ApplicationModules` and inter-module dependency rules, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and integrating CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

- Organize an `@ApplicationModuleTest` class into `@Nested` groups by **business conditions and outcomes**.
- Explain the execution order of `@BeforeEach`/`@AfterEach` across outer and inner classes, and the impact of `@TestInstance`.
- Understand how Spring TestContext **inherits** configuration from the enclosing class under the default `@NestedTestConfiguration(INHERIT)`.
- Combine `@MockitoBean`, `@ParameterizedTest`, `PublishedEvents`, and when needed, Modulith `Scenario` inside nested tests.
- Avoid leaking state, breaking the context cache, or mistaking a nested class for an application module.
- Name and group CI reports, combined with `ApplicationModules.verify()` as a quality gate.

## 2. `@Nested` Creates a Test Hierarchy, Not a New Spring Module

A basic example purely in **JUnit Jupiter**, without Spring:

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@DisplayName("Order calculation")
class PricingRulesTests {

    List<String> trace;

    @BeforeEach
    void prepareSharedFixture() {
        trace = new ArrayList<>();
        trace.add("outer");
    }

    @Nested
    @DisplayName("When quantity is valid")
    class ValidQuantity {

        @BeforeEach
        void prepareScenario() {
            trace.add("inner");
        }

        @Test
        @DisplayName("Both shared and scenario fixtures are prepared")
        void preparesEnclosingContextBeforeNestedContext() {
            assertEquals(List.of("outer", "inner"), trace);
        }
    }
}
```

Key points to note:

1. `ValidQuantity` is a **non-static inner class**. It can access the `trace` field of the outer class instance.
2. Before a nested test, JUnit runs `@BeforeEach` on the outer class and then `@BeforeEach` on the inner class.
3. When `@AfterEach` is present, cleanup runs **from the inner class outward**.
4. You can run a single test inside a `@Nested` class and JUnit will still invoke the enclosing class's callbacks.
5. `@Nested` does not create an `ApplicationContext` and does not alter Spring dependency injection configuration if the test does not use Spring.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant O as Outer test class
    participant N as @Nested class
    J->>O: Create test instance per lifecycle
    J->>O: @BeforeEach
    J->>N: @BeforeEach
    J->>N: @Test / @ParameterizedTest
    J->>N: @AfterEach
    J->>O: @AfterEach
```

**Execution order between test methods or `@Nested` groups is not guaranteed.** Even though reports look like a tree, tests must remain independent; never use a test in the "valid order" group to prepare data for the "out of stock" group.

## 3. Where Should Scenario Boundaries Be Drawn?

A clean structure usually has three levels:

| Level | What It Holds | Example |
| --- | --- | --- |
| Outer class | **Target module or use case**, shared Spring context, shared test infrastructure | `OrderModuleScenarios` |
| `@Nested` class | **A stable business context** and specific fixtures | `StockAvailable`, `OutOfStock`, `InvalidRequest` |
| `@Test` method | **A contract with explicit assertions** | `publishesOrderPlacedWithMatchingId()` |

Name according to **"When ..., the system must ..."**:

```text
Outer class:     Order — ordering rules
@Nested class:   When inventory confirms stock is available
@Test:           Publishes matching OrderPlaced
```

Do not turn every scenario into a `@Nested` class if it only has a single simple assertion and shares no meaningful context. Conversely, when multiple branches require different setups, grouping reduces duplication and makes CI output easier to read.

**Module boundaries remain independent of JUnit grouping.** A nested class under `OrderModuleScenarios` **does not become a new module**; loading `order`, `inventory`, or `notification` is governed by `@ApplicationModuleTest` and `BootstrapMode`.

## 4. How Does Spring TestContext Handle Outer Class Annotations?

Spring Framework 5.3+ supports `@NestedTestConfiguration` to control **inheriting configuration from the enclosing test class**. The default is `INHERIT`. With this option, `@Nested` test classes can inherit compatible Spring Test annotations from the outer class, such as `@ContextConfiguration`, `@ActiveProfiles`, and `@TestPropertySource`.

```java
package com.example.shop.order;

import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.NestedTestConfiguration;

@ApplicationModuleTest
@ActiveProfiles("test")
@NestedTestConfiguration(
    NestedTestConfiguration.EnclosingConfiguration.INHERIT
)
class OrderModuleNestedConfigurationExample {

    @Nested
    class AcceptedOrderScenarios {

        @Test
        void inheritsModuleTestAndProfile() {
            // Inner class inherits Spring Test configuration from outer class.
        }
    }
}
```

This example illustrates **class configuration**, lacks business assertions, and is therefore insufficient as a final test. Note that `@NestedTestConfiguration(INHERIT)` on the outer class is **explicitly declared for clarity**; if the project has not changed the default, it can be omitted.

### `INHERIT` vs. `OVERRIDE`

| Mode | Meaning | Consequence in Module Tests |
| --- | --- | --- |
| `INHERIT` *(default)* | `@Nested` class inherits Spring Test configuration from the enclosing class | Scenario groups typically share `@ApplicationModuleTest`, profiles, and properties |
| `OVERRIDE` | Inner class does not inherit the enclosing class's Spring Test configuration annotations via this mechanism | It may no longer bootstrap as a module unless required configuration is redeclared |

If you want to switch to `OVERRIDE` for an inner class:

```java
@Nested
@NestedTestConfiguration(
    NestedTestConfiguration.EnclosingConfiguration.OVERRIDE
)
class DifferentContextScenarios {
    // Must declare all required Spring Test configuration for this group.
}
```

This block is only a **mechanism example**, not a standalone runnable test group. When using `OVERRIDE`, consider splitting the group into **a separate top-level test class** if it needs an entirely different target module, bootstrap mode, or context. Even though an inner class still has Java access to fields of the outer instance, that **does not guarantee the two Spring contexts are identical**.

Changing the global default via the system property `spring.test.enclosing.configuration=override` can also affect behavior. Therefore, when a scenario group suddenly fails to receive Spring beans, check nested inheritance configuration as well before arbitrarily adding `@ExtendWith`.

## 5. Preparing the Hands-On Example: `order → inventory`

The end-to-end example uses **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. `@MockitoBean` is available starting in Spring Framework 6.2. For Spring Boot 4/Spring Modulith 2.x, select the versions and imports matching your actual stack.

### 5.1. Directory Structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── StockAvailability.java
│   │   └── StockAvailabilityService.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderPlaced.java
│   └── notification/
│       └── NotificationFacade.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── OrderModuleScenarios.java
    │   └── OrderInventoryIntegrationTests.java
    └── ModuleArchitectureTests.java
```

With default module detection, `order`, `inventory`, and `notification` are three sibling application modules. Tests placed in `com.example.shop.order` will select `order` as the target module.

### 5.2. Maven Dependencies

In a Maven Spring Boot project already managing versions with an appropriate BOM:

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

This is not a complete `pom.xml`. Spring Boot test starter provides JUnit Jupiter, AssertJ, Mockito, and Spring Test; Modulith test starter provides `@ApplicationModuleTest` along with `PublishedEvents`/`Scenario`. The basic example **does not require a database or HTTP server**, keeping focus on scenario groups and JUnit lifecycle.

### 5.3. Spring Boot Application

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

### 5.4. Public API of `inventory`

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

Real implementation for the expanded integration test:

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

The interface is placed in the root package of the `inventory` module so `order` uses the **published module API** without referencing `inventory`'s internal packages.

### 5.5. Event and Service of `order`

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
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public OrderService(StockAvailability stock,
                        ApplicationEventPublisher events,
                        @Value("${orders.max-quantity:3}") int maxQuantity) {
        this.stock = stock;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

The real service has three independently verifiable branches: rejecting invalid input **before** calling stock; rejecting out-of-stock orders; accepting valid in-stock orders and publishing an event.

Add an independent bean in the `notification` module to observe context boundaries:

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

`@ApplicationModuleTest` in `STANDALONE` mode does not automatically load `notification` beans, even though the type is on the classpath. Module slicing determines the business bean scanning region, not whether a class can be imported in Java code.

## 6. Complete Example: Three `@Nested` Groups in One Module Test

File `src/test/java/com/example/shop/order/OrderModuleScenarios.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.NestedTestConfiguration;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order — ordering scenarios")
@ApplicationModuleTest
@TestPropertySource(properties = "orders.max-quantity=3")
@NestedTestConfiguration(
    NestedTestConfiguration.EnclosingConfiguration.INHERIT
)
class OrderModuleScenarios {

    @Autowired OrderService orders;
    @Autowired ApplicationContext context;

    @MockitoBean StockAvailability stock;

    @BeforeEach
    void verifyCommonModuleScope() {
        assertThat(orders).isNotNull();
        assertThat(context.containsBean("notificationFacade")).isFalse();
    }

    @Nested
    @DisplayName("When order is valid and stock is available")
    class StockAvailable {

        @BeforeEach
        void givenAvailableStock() {
            given(stock.available(anyString(), anyInt())).willReturn(true);
        }

        @Test
        @DisplayName("Publishes OrderPlaced with matching order ID")
        void publishesOrderPlacedWithMatchingId(PublishedEvents events) {
            UUID id = orders.place("SKU-READY", 2);

            assertThat(events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id))
                    .hasSize(1);
            then(stock).should().available("SKU-READY", 2);
        }

        @Test
        @DisplayName("Accepts exact maximum allowed quantity")
        void acceptsMaximumAllowedQuantity(PublishedEvents events) {
            UUID id = orders.place("SKU-READY", 3);

            assertThat(events.ofType(OrderPlaced.class)
                    .matching(event -> event.orderId().equals(id)
                            && event.quantity() == 3))
                    .hasSize(1);
            then(stock).should().available("SKU-READY", 3);
        }
    }

    @Nested
    @DisplayName("When inventory reports out of stock")
    class OutOfStock {

        @BeforeEach
        void givenStockUnavailable() {
            given(stock.available("SKU-EMPTY", 1)).willReturn(false);
        }

        @Test
        @DisplayName("Rejects and does not publish OrderPlaced")
        void rejectsOrderWithoutEvent(PublishedEvents events) {
            assertThatThrownBy(() -> orders.place("SKU-EMPTY", 1))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("OUT_OF_STOCK");

            assertThat(events.ofType(OrderPlaced.class)).isEmpty();
            then(stock).should().available("SKU-EMPTY", 1);
        }
    }

    @Nested
    @DisplayName("When request is invalid")
    class InvalidRequest {

        @Test
        @DisplayName("Blank SKU is rejected before calling inventory")
        void rejectsBlankSkuBeforeCallingInventory(PublishedEvents events) {
            assertThatThrownBy(() -> orders.place(" ", 1))
                    .isInstanceOf(IllegalArgumentException.class)
                    .hasMessage("INVALID_ORDER");

            then(stock).shouldHaveNoInteractions();
            assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        }

        @ParameterizedTest(
            name = "quantity={0}: rejected before calling inventory"
        )
        @ValueSource(ints = {-1, 0, 4})
        void rejectsInvalidQuantityBeforeCallingInventory(
                int quantity, PublishedEvents events) {
            assertThatThrownBy(() -> orders.place("SKU-READY", quantity))
                    .isInstanceOf(IllegalArgumentException.class)
                    .hasMessage("INVALID_ORDER");

            then(stock).shouldHaveNoInteractions();
            assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        }
    }
}
```

The class above has **five test methods**, with the `@ParameterizedTest` group generating multiple invocations. In the test context:

1. The outer class declares `@ApplicationModuleTest` in the `order` package; the target module is bootstrapped in `STANDALONE` mode. There is no second `@SpringBootTest` on the inner classes.
2. `@TestPropertySource` sets the quantity limit to `3` across all scenario groups.
3. `@MockitoBean StockAvailability` provides a fake dependency for the real `OrderService`; the `inventory` implementation does not need to be loaded.
4. `verifyCommonModuleScope()` is the outer `@BeforeEach`, running before **every invocation** across groups, verifying that the `notification` business bean does not leak into the context.
5. The `StockAvailable` group declares its own fixture with `@BeforeEach`; `OutOfStock` uses a different fixture. `InvalidRequest` needs no stock stubbing because validation must reject the request before calling the API.
6. `PublishedEvents` is supplied by Spring Modulith into **nested test method parameters**, enabling verification of event publication with the scenario's `orderId`.

**Setup interplay:** When running `publishesOrderPlacedWithMatchingId()`, the order is `verifyCommonModuleScope()` (outer) → `givenAvailableStock()` (inner) → `@Test` method. For an invocation of `rejectsInvalidQuantityBeforeCallingInventory(...)`, only the shared outer callback runs because `InvalidRequest` has no inner `@BeforeEach`.

### Why Assert That No Event Was Published?

An order-rejection test that only checks the exception can miss a critical bug: the service throwing an exception **after** already publishing an event. In both `OutOfStock` and `InvalidRequest`, verifying that `PublishedEvents` contains no `OrderPlaced` is a direct part of the business contract.

### Why Keep `@ParameterizedTest` Inside a `@Nested` Group?

The three values `-1`, `0`, and `4` all violate the quantity rule while the service is configured with a threshold of `3`. `@ParameterizedTest(name = ...)` surfaces each value in the JUnit report. Parameters from `@ValueSource` must come **before** parameters handled by other `ParameterResolver`s; hence the signature is `(int quantity, PublishedEvents events)`.

## 7. Test Instance, Spring Context, and Mockito Reset Are Three Distinct Lifecycles

`@Nested` creates a test hierarchy, but **does not create a new Spring `ApplicationContext` for each group** when the groups share equivalent Spring Test configuration. Likewise, JUnit may create new test instances while Spring singletons are still retrieved from the context cache.

| Lifecycle | Who Manages It? | What to Watch Out For |
| --- | --- | --- |
| **Test instance** | JUnit Jupiter, `@TestInstance` | JUnit defaults to `PER_METHOD`, though composite annotations can alter it |
| **Outer/inner fixtures** | JUnit `@BeforeEach`/`@AfterEach` | Outer setup runs before inner; teardown runs in reverse order |
| **Spring context** | Spring TestContext cache | Can be reused across groups/classes if configurations are equivalent |
| **Mockito mocks in context** | Spring Test + `@MockitoBean` | Reset automatically by test support mechanisms, not a brand-new bean per test |
| **Database, broker, files, async tasks** | Infrastructure and test code | Not automatically reset merely because a test lives in an inner class |

In **Spring Modulith 1.4**, `@ApplicationModuleTest` is also meta-annotated with `@TestInstance(PER_CLASS)` and `@TestConstructor(autowireMode = ALL)`. Therefore, do not assume "every module test always gets a fresh outer instance." For other versions, check the corresponding Javadoc. **Regardless of lifecycle, never rely on leftover mutable state from a prior test** as a precondition for the next test.

### How Should Mocks Be Reset?

In the example using `@MockitoBean`, Spring Test manages default mock resetting between tests. Each `@Nested` group should still configure behavior via `given(...)` and verify interactions within the same method. **Do not add `Mockito.reset(stock)` into every `@BeforeEach`** just to mask shared fixtures; manual resets can wipe out valid stubbing set up in the outer class.

If you use a fake bean or singleton with mutable state, Spring does not automatically restore business state for you. Design stateless fakes, clean up data in `@AfterEach`, or isolate fixtures using appropriate transactions/cleanup.

### `@BeforeAll` in Nested Classes

In JUnit Jupiter, **non-static** `@BeforeAll`/`@AfterAll` methods require `PER_CLASS` lifecycle. This can be declared explicitly on a nested group:

```java
@Nested
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ExpensiveFixtureScenarios {

    @BeforeAll
    void prepareOnce() {
        // Prepare only resources that are truly shared and safe.
    }
}
```

This snippet requires importing `Nested`, `TestInstance`, and `BeforeAll`, and must sit **inside a JUnit test class**. With Java 16+, static `@BeforeAll`/`@AfterAll` can also be used in inner classes; however, using `PER_CLASS` with non-static methods often communicates intent more clearly.

Do not use `@BeforeAll` to create data that each scenario needs its own copy of. It runs only once for the group, whereas `@BeforeEach` runs before every invocation and is better suited for isolation.

## 8. Scenario Groups Do Not Change Spring Modulith's `BootstrapMode`

Consider the dependency graph:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    N[notification] --> O
```

The outer class `OrderModuleScenarios` uses the default `STANDALONE` mode, so it only loads `order` application beans and supplies a mock for the inventory API. **Declaring three `@Nested` classes does not automatically switch to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`**.

If you want to use the real `inventory` implementation, write **a separate top-level test class**:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {

    @Autowired OrderService orders;

    @Test
    void usesRealInventoryServiceToAcceptAvailableSku() {
        UUID id = orders.place("SKU-READY", 2);
        assertThat(id).isNotNull();
    }
}
```

This test does not declare `@MockitoBean`, so the real `StockAvailabilityService` is loaded from the `inventory` module. Using a separate top-level class clearly separates **isolated module testing** from **two-module integration testing**. A single `@Nested` annotation on a new group is not a reliable way to override the outer class's entire bootstrapping configuration.

If the event-receiving `notification` module depends in the direction `notification → order`, `ALL_DEPENDENCIES` on an `order` test will not automatically load `notification`. You need `extraIncludes = "notification"` or a test placed in the consumer module when your goal is to prove the listener actually processes events.

## 9. Combining `@Nested` with Spring Modulith `Scenario`

The two occurrences of **scenario** in this lesson carry two different meanings:

| Tool | Framework | Purpose |
| --- | --- | --- |
| `@Nested` | **JUnit Jupiter** | Groups test methods by context to share fixtures and display hierarchical reports |
| `Scenario` | **Spring Modulith Test** | Coordinates stimuli, waits for resulting events or state changes, and performs assertions/cleanup |

A test class can use **both**: `@Nested` defines the group "When listener receives OrderPlaced", while `Scenario` verifies the asynchronous processing flow inside the `@Test` method.

Suppose the application adds a `notification` module listener that receives `OrderPlaced` and publishes `NotificationSent`. The following sample only illustrates **test structure** and cannot run standalone with Section 5 yet because `NotificationSent`, a real listener, a transaction manager, and listener infrastructure still need to be defined:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.order.OrderPlaced;
import com.example.shop.notification.NotificationSent;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(extraIncludes = "notification")
@DisplayName("Order → Notification — event flow")
class OrderNotificationScenarios {

    @MockitoBean StockAvailability stock;

    @Nested
    @DisplayName("When notification receives OrderPlaced")
    class NotificationDelivery {

        @Test
        @DisplayName("Publishes NotificationSent for the matching order")
        void publishesNotificationSentAfterHandlingOrderPlaced(
                Scenario scenario) {
            UUID id = UUID.randomUUID();

            scenario.publish(new OrderPlaced(id, "SKU-01", 2))
                    .andWaitAtMost(Duration.ofSeconds(5))
                    .forEventOfType(NotificationSent.class)
                    .matching(event -> event.orderId().equals(id))
                    .toArriveAndVerify(event ->
                            assertThat(event.orderId()).isEqualTo(id));
        }
    }
}
```

Key takeaways:

1. **`extraIncludes = "notification"`** explicitly loads the consumer module even though the dependency direction is not `order → notification`.
2. `@MockitoBean` supplies the inventory dependency for `OrderService` if that service needs injection when `order` initializes; the `publish(...)` stimulus itself does not go through `OrderService`.
3. **`Scenario.publish(...)`** publishes the event inside a Scenario-managed transaction so `@TransactionalEventListener`s can trigger after commit.
4. **`forEventOfType(...).matching(...)`** waits for the exact resulting event carrying the current order's correlation ID, avoiding false matches from other test cases.
5. If the listener fails, is not loaded, or does not publish `NotificationSent`, the scenario fails because the condition is not met within the timeout.

If you only need to verify that `order` **publishes** `OrderPlaced`, you do not need to load `notification`: `PublishedEvents` as in Section 6 suffices. If you need to prove the listener actually **handles it successfully**, bring the consumer into the context and assert the resulting event or persisted state.

**Do not use `@Nested` to hide missing infrastructure.** If `Scenario` needs a `PlatformTransactionManager` that the test application lacks, add datasource/JPA/JDBC or appropriate transaction infrastructure. Using `@Nested` does not create a transaction manager, broker, or database.

## 10. Data and Transactions in Nested Scenarios

When the `order` module has a JPA repository, scenario groups may require different data states:

- **"Order does not exist yet"**: fixtures must ensure no record exists for the ID in use.
- **"Order already exists"**: create the record during setup with an appropriate transaction.
- **"Transaction rollback"**: verify data does not exist **after rollback**, rather than merely checking that a bean throws an exception.
- **"After-commit listener"**: the stimulus must commit before an `AFTER_COMMIT` listener fires.

In JPA tests with `@Transactional` and a `PlatformTransactionManager`, Spring TestContext normally rolls back test-managed transactions after each method. However, **not every side effect stays inside that transaction**: `@Async` listeners, HTTP requests on another server thread, or `Scenario` stimuli may execute in separate transactions.

| Situation | Can You Rely on Default Test Rollback? | How to Keep Tests Independent |
| --- | --- | --- |
| Synchronous repository called inside test-managed `@Transactional` | Usually yes | Use test transactions and unique IDs |
| `Scenario.publish(...)` with a committed stimulus transaction | Should not | `andCleanup(...)`, delete data by ID, isolated database |
| `AFTER_COMMIT` listener running on a different thread | No | Wait for completion and clean up state created by the listener |
| Real HTTP server with `RANDOM_PORT` | Not guaranteed | Per-test data, explicit cleanup, and consistent fixtures |
| Fake bean with mutable state | Unrelated to DB transactions | Reset fake in `@BeforeEach`/`@AfterEach` |

A nested test skeleton for a repository:

```java
@ApplicationModuleTest
class OrderRepositoryScenarios {

    @Autowired OrderRepository repository;

    @Nested
    @DisplayName("When order does not exist yet")
    class MissingOrder {

        @Test
        @Transactional
        void findByIdReturnsEmpty() {
            assertThat(repository.findById("missing-id")).isEmpty();
        }
    }
}
```

This is a **skeleton example**, requiring `OrderRepository`, entities, a datasource, and imports for `ApplicationModuleTest`, `Autowired`, `Nested`, `DisplayName`, `Test`, `Transactional`, and AssertJ. It will not run standalone with Section 5's order service example because JPA is not declared there. Crucially, each nested test must establish its own preconditions rather than relying on another group having inserted data.

When you need to test real commit/rollback behavior, use the corresponding repository and transaction boundary, running assertions **after** the commit or rollback point under verification. Do not name a test `persistsAfterCommit` if it only reads an entity inside its own uncommitted transaction.

## 11. Profiles and Context Caching When Nested Groups Need Different Config

Spring TestContext **inherits** configuration from the outer class under `INHERIT`, yet a nested group can add its own profile or properties. For example:

```java
@SpringJUnitConfig(TestConfiguration.class)
class PricingScenarios {

    @Nested
    @ActiveProfiles("discount")
    class DiscountEnabled {
        // Tests using the discount profile in an appropriate context.
    }

    @Nested
    @ActiveProfiles("regular")
    class RegularPricing {
        // Tests using the regular profile in a separate context if configuration differs.
    }
}
```

This is a **Spring TestContext illustrative template**; add `TestConfiguration` and `@Test` methods when adopting it in a project. With `@ActiveProfiles`, inherited profiles from the outer class are also considered; when you want to completely replace outer profiles, use `inheritProfiles = false` or intentionally split into a separate top-level test.

Key points to remember:

1. Two nested groups with **different profiles/properties** can create **two distinct Spring contexts**, even inside the same Java file.
2. Conversely, multiple groups sharing configuration generally benefit from the **Spring context cache**. `@Nested` does not create a new context per test by default.
3. `@MockitoBean`/`@TestBean`, `@Import`, `@TestPropertySource`, and `@DirtiesContext` can all affect cache keys or context lifecycle.
4. If a nested group needs a different `BootstrapMode` or an entirely different target module, **splitting it into a separate top-level class** is usually easier to manage than stacking Spring annotations on an inner class.

To observe caching:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

Cache logs show whether a context is newly loaded or reused; Modulith logs show which modules are loaded. When a `@Nested` test fails due to a missing bean, inspect **both Spring configuration inheritance and module scope**, rather than assuming JUnit does not support nested Spring tests.

## 12. Naming, Tagging, and CI Reporting for Scenario Groups

A major benefit of `@Nested` is that JUnit reports can present a **context tree**, which helps when tests fail:

```text
Order — ordering scenarios
├── When order is valid and stock is available
│   ├── Publishes OrderPlaced with matching order ID    PASSED
│   └── Accepts exact maximum allowed quantity          PASSED
├── When inventory reports out of stock
│   └── Rejects and does not publish OrderPlaced        FAILED
└── When request is invalid
    ├── Blank SKU is rejected before calling inventory  PASSED
    ├── quantity=-1: rejected before calling inventory  PASSED
    ├── quantity=0: rejected before calling inventory   PASSED
    └── quantity=4: rejected before calling inventory   PASSED
```

This is an **illustrative report layout**, not fixed JUnit output or an actual test run result.

| Component | Purpose |
| --- | --- |
| `@DisplayName` on outer class | States the target use case/module |
| `@DisplayName` on inner class | States the **scenario condition** |
| `@DisplayName` on method | States the **outcome to verify** |
| `@ParameterizedTest(name = ...)` | Surfaces key input values in each invocation name |
| `@Tag("module")` on outer class | Groups module tests for CI filtering |
| `@Tag("architecture")` on dedicated test | Ensures the architecture quality gate can run independently |

Do not name nested groups after implementation details like `WhenMockReturnsFalseFromMethodX` when the business domain can express it more clearly as "When inventory reports out of stock". The more groups rely on public contracts, the less internal service refactors break test names.

### Do Not Let Tag Filters Skip Architecture Verification Tests

Gradle Kotlin DSL configuration example:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("module")
    }
}
```

If used on the default test task, **only tests tagged `module`** will run in that task. `@Tag("architecture")` tests may be excluded unless another stage/task exists. CI must enforce a mandatory architecture gate instead of relying solely on nested module test groups or change-aware selection.

A dedicated architecture verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` validates structural and dependency rules of the module model. It **needs no Spring `ApplicationContext`** for this test. Passing business nested scenarios still do not prove the code has no illegal dependencies on another module's `internal` package; both verification layers must be present in the quality strategy.

## 13. Common Pitfalls When Using `@Nested` with Spring Modulith

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| JUnit does not discover tests inside inner class | Inner class declared `static`, missing `@Nested`, or missing JUnit Jupiter engine | Use a **non-static inner class** with `@Nested`; check build/test engine |
| Group `@BeforeEach` does not run | Setup placed at wrong level or test is outside expected group | Check hierarchy and outer → inner order |
| Nested test has no Spring beans | Spring Test config not inherited due to `OVERRIDE`, or context failed to load | Check `@NestedTestConfiguration` and outer annotations |
| Context uses unexpected profile | Nested group adds profiles; outer profiles inherited | Check `@ActiveProfiles(inheritProfiles = ...)` and active properties |
| `PublishedEvents` fails to resolve | Missing Modulith test starter/extension, or outer class failed to bootstrap properly | Check `@ApplicationModuleTest`, JUnit `ParameterResolver`, and dependencies |
| Mock was stubbed but another test case fails | Test relies on stubbing/calls from an earlier test case or reset at wrong time | Each test stubs within its own group fixture; do not depend on order |
| `shouldHaveNoInteractions` fails | Code called stock before validation, or outer fixture called the mock | Inspect setup order and service logic; do not hide bugs with arbitrary `reset` |
| `Scenario` times out | Listener in another module not loaded, transaction uncommitted, or async failure | Choose proper listener scope, inspect transaction/exception logs and correlation ID |
| JPA test leaves data behind | Side effects committed in another transaction or thread | Clean up by ID/use Testcontainers; do not rely on outer test rollback |
| Context initializes multiple times | Groups differ in profiles/mocks/properties or use `@DirtiesContext` | Check cache logs and minimize unnecessary configuration variations |
| Used `@Nested` to change mode, scope stayed same | Nested class is only a JUnit grouping, not an application module | Split into a top-level class with the desired `mode` or `extraIncludes` |
| CI runs group tests but skips architecture | Tag filter selects only `module` | Run `ApplicationModules.verify()` and full regression separately per policy |

**Diagnostic workflow:** First check whether JUnit discovers the inner tests; next inspect outer/inner fixtures, Spring context inheritance, module scope/beans, and finally assertions and async/transactions. These layers are distinct; fixing the right layer avoids needlessly widening context scope.

## 14. Practice Exercises

1. Run `PricingRulesTests` from Section 2. Add `@AfterEach` to both outer and inner classes, record the callback order, and explain why cleanup runs from inner to outer.
2. Create three `@Nested` groups for valid orders, out-of-stock, and invalid requests as in Section 6. Put a shared `@BeforeEach` in the outer class and distinct fixtures in the inner classes.
3. Add a `@ParameterizedTest` for quantities `-1`, `0`, and `4`. Inspect the test tree report and verify each invocation is labeled with its input.
4. Rerun the `STANDALONE` test with `@MockitoBean`, then create a top-level `DIRECT_DEPENDENCIES` test using the real `StockAvailabilityService` bean. Explain why changing annotations on a `@Nested` group is insufficient to represent two independent bootstrap scopes.
5. Try adding `@NestedTestConfiguration(OVERRIDE)` to one group and observe the change in Spring configuration inheritance; then revert to `INHERIT` and verify beans/profiles are supplied as expected.
6. Add `@ActiveProfiles("custom")` to one nested group, measure how many contexts are created via cache logs, and explain the difference compared to groups sharing identical config.
7. Create a listener in `notification`, add a resulting event and transaction manager. Use `Scenario` inside `@Nested` to wait for the matching event/state by `orderId`.
8. Add a JPA repository for `order` and different fixtures across two nested groups. Verify synchronous rollback and add cleanup if an after-commit listener runs on a separate thread.
9. Use `@Tag("module")` and `@Tag("architecture")` in CI. Deliberately filter by `module` and then fix the pipeline so the architecture gate is not skipped.
10. Create a dependency into `inventory.internal`, run `ApplicationModules.verify()`, and explain why adding nested tests or widening `BootstrapMode` does not turn an invalid dependency into a valid one.

## 15. Pre-Commit Checklist for Nested Module Tests

| Question | Passing Criterion |
| --- | --- |
| Does the outer class accurately describe the target module/use case? | `@ApplicationModuleTest` placed in the proper package/target |
| Does each `@Nested` represent a business context? | Not grouped around private implementation details |
| Is outer/inner lifecycle under control? | Fixtures do not depend on test execution order |
| Is Spring TestContext inherited properly? | `INHERIT` or deliberate explicit configuration |
| Are out-of-module dependencies mocked when isolating? | Target module's real beans are still tested |
| Do names and assertions match? | Publishing an event is not confused with consumer handling |
| Are parameterized invocations clear about input data? | CI reports pinpoint the exact failing case |
| Do tests involve transactions/async execution? | Appropriate cleanup; no assumption of global rollback |
| Is the context cache broken unnecessarily? | Minimal variations in profiles/properties/`@DirtiesContext` |
| Is the architecture quality gate mandatory? | `ApplicationModules.verify()` runs independently of module test groups |

**Key takeaway:** JUnit Jupiter's `@Nested` helps group test cases by *business scenario*, inherit outer class setup, and present contextual reports. Spring TestContext defaults to **INHERIT** configuration annotations for nested test classes, allowing `@ApplicationModuleTest` to share a single module context across groups. Spring Modulith's `Scenario` is a separate API for testing event/state flows. Use each tool for its intended purpose, keep fixtures independent, choose bootstrap modes intentionally, and run `ApplicationModules.verify()` as a CI quality gate to protect both behavior and architectural boundaries.

### References

- [JUnit User Guide — Nested Tests](https://docs.junit.org/5.14.4/writing-tests/nested-tests.html)
- [JUnit User Guide — Test Instance Lifecycle](https://docs.junit.org/5.14.4/writing-tests/test-instance-lifecycle.html)
- [JUnit User Guide — Parameterized Tests](https://docs.junit.org/5.14.4/writing-tests/parameterized-classes-and-tests.html)
- [Spring Framework 6.2 — Spring TestContext and @Nested Test Configuration](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/support-classes.html)
- [Spring Framework 6.2 API — NestedTestConfiguration](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/NestedTestConfiguration.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 API — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
