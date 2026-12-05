# Test-Only Beans Existing Only in the Test ApplicationContext

In a Spring Modulith application, the `orders` module may depend on the `StockAvailability` contract of the `inventory` module. In production, Spring Boot can inject a real inventory lookup implementation. However, when testing **only the `orders` module**, we often only need a fake bean returning predictable stock quantities to verify ordering behavior.

The key point is not merely "creating a fake bean," but ensuring **the fake bean appears only in the `ApplicationContext` of the test that needs it, without accidentally participating in the production application or unrelated tests**. That is why it is essential to properly understand `src/test/java`, `@TestConfiguration`, `@Import`, `@ApplicationModuleTest` modes, and Spring Test's context caching mechanism.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Its goal is to configure test beans safely while using `ApplicationModules.verify()` to preserve architectural boundaries, `@ApplicationModuleTest` to verify module behavior, along with event, data, integration testing, and CI quality gates to prevent regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain accurately what "a bean exists only in the test `ApplicationContext`" means and does **not** mean.
2. Distinguish **test classpath**, **context bean registration**, and **context lifecycle**.
3. Create a fake `@Bean` using a nested `@TestConfiguration` inside `@ApplicationModuleTest`.
4. Use a top-level `@TestConfiguration` and `@Import` to share fixtures without causing every test to receive the bean automatically.
5. Compare `@TestConfiguration`, `@MockitoBean`, and `@Profile("test")` in terms of isolation level.
6. Handle duplicate bean type/name errors, context caching, and fixture state leaking across tests.
7. Choose accurately what to fake versus what must use a real database, event publisher, or listener.
8. Set up architectural verification and runtime tests in CI.

## 2. Understanding the Three Isolation Layers of a Test Bean

The statement "the fake `StockAvailability` exists only in tests" must be examined across three layers:

| Layer | Question | How to safeguard |
| --- | --- | --- |
| **Artifact/classpath** | Is the class creating the fake bean packaged into the production application? | Place in `src/test/java` or test source set |
| **Bean registration** | Which Spring Test `ApplicationContext` actually receives that bean? | Nested `@TestConfiguration` or explicit `@Import` |
| **Lifecycle and state** | Is the bean created fresh per method or reused? | Understand singleton/context caching; reset fixtures if stateful |

Two concepts are very easy to confuse:

- **A class being on the test classpath** does not automatically mean Spring registers it as a bean. An appropriate configuration mechanism must register it.
- **A bean being created in a test context** does not mean it lives for only a single `@Test` method. Spring Test can cache and reuse the `ApplicationContext`; a singleton bean normally lives for the lifetime of that context.

**Practical conclusion:** test-only is not a new Spring bean scope. It is a way of **restricting where the class is packaged and where the bean is registered**.

### Scope diagram

```mermaid
flowchart TB
    subgraph MAIN["Production runtime"]
        P["Application ApplicationContext"]
        REAL["Real StockAvailability<br/>DatabaseStockAvailability"]
        P --> REAL
    end
    subgraph TEST["JUnit + Spring Test"]
        TC["ApplicationContext for OrdersModuleTest"]
        FAKE["Fake StockAvailability<br/>from @TestConfiguration"]
        TC --> FAKE
    end
    SRC["src/test/java<br/>OrdersModuleTest + TestBeans"] -->|"test classpath / test config"| TC
    MAINCODE["src/main/java<br/>Orders service + Inventory API"] --> P
    MAINCODE --> TC
```

The diagram illustrates the configuration concept; a real application may have multiple cached test contexts with different configuration sets.

## 3. Running Example: The orders Module Needs an inventory Port

Suppose we have this Java code:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── inventory/
    │   ├── StockAvailability.java
    │   └── internal/
    │       └── DatabaseStockAvailability.java
    └── orders/
        ├── OrderId.java
        ├── OrderOperations.java
        ├── events/
        │   ├── package-info.java
        │   └── OrderPlaced.java
        └── internal/
            └── DefaultOrderOperations.java

src/test/java/
└── com/acme/shop/
    ├── ArchitectureVerificationTest.java
    └── orders/
        ├── OrdersModuleTest.java
        ├── OrdersImportedFixtureTest.java
        └── testsupport/
            └── StockTestConfiguration.java
```

The `inventory` module owns the `StockAvailability` interface. The `orders` module depends on that interface, while owning its own order creation service and `OrderPlaced` event. Under default module detection, the application root is `com.acme.shop`:

```java
// com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

**Production** dependency graph:

```mermaid
flowchart LR
    O["orders<br/>DefaultOrderOperations"] -->|"StockAvailability"| I["inventory"]
```

**Test goal:** start the real `orders` module, have the `StockAvailability` interface return controlled results, verify order creation and event publishing, while **not** running the database or real implementation of the `inventory` module.

## 4. Production Types Used for Testing

### 4.1. API exposed by inventory

```java
// com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean canReserve(String sku, int quantity);
}
```

An interface in the base package is the default API of the `inventory` module. The real implementation `DatabaseStockAvailability` will live in `inventory.internal` and may connect to a repository/database. In an isolated `orders` module test, we **do not want to load** that implementation.

### 4.2. Orders API

```java
// com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

### 4.3. Order placed event

```java
// com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku) {
}
```

If another module needs to import `OrderPlaced`, you can expose the event package:

```java
// com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Note: `@NamedInterface` determines **the API shared across modules**, whereas `@TestConfiguration` determines **which beans are added to the Spring Test context**. The two annotations address completely different concerns.

### 4.4. Production service of orders

```java
// com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(StockAvailability stock,
                           ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (!stock.canReserve(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        OrderId id = new OrderId(UUID.randomUUID());
        publisher.publishEvent(new OrderPlaced(id, sku));
        return id;
    }
}
```

This is a minimal example to illustrate test configuration. A real system must also persist orders, maintain inventory consistency, manage transactions, and handle retries. Do not infer those guarantees from this simplified service.

## 5. Creating a Test Bean via Nested @TestConfiguration

`@ApplicationModuleTest` resides in `com.acme.shop.orders`, the module under test. The default bootstrap mode is `STANDALONE`: the `orders` module is loaded, while its dependent `inventory` module is not automatically loaded in full.

Therefore, the service needs a `StockAvailability` bean **supplied by the test**:

```java
// src/test/java/com/acme/shop/orders/OrdersModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderOperations orders;

    @Autowired
    StockAvailability stock;

    @Autowired
    ApplicationContext context;

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {

        @Bean
        StockAvailability availableStock() {
            // This bean is declared only in test configuration.
            return (sku, quantity) ->
                    "SKU-42".equals(sku) && quantity <= 5;
        }
    }

    @Test
    void testContextContainsItsOwnStockBean() {
        assertThat(context.getBean(StockAvailability.class))
                .isSameAs(stock);
        assertThat(stock.canReserve("SKU-42", 3)).isTrue();
    }

    @Test
    void placesOrderAndPublishesEvent(PublishedEvents events) {
        OrderId id = orders.place("SKU-42", 3);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }

    @Test
    void rejectsUnavailableStock() {
        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-99", 1));
    }
}
```

### Explaining the mechanism

1. `OrdersModuleTest` is in the `orders` package, so Spring Modulith determines the module to bootstrap is `orders`.
2. `@ApplicationModuleTest` creates a **Spring Test `ApplicationContext`**, without running the production application deployment pipeline.
3. The nested `static TestBeans` class is annotated with `@TestConfiguration`, becoming **supplementary** configuration for the test.
4. The `@Bean availableStock()` method registers a `StockAvailability` bean. It does not query any database.
5. Spring injects the fake bean into the **real** `DefaultOrderOperations` to test order placement behavior.
6. `PublishedEvents` captures the events emitted by the service, allowing verification of the event contract on the producer side.

When using the `STANDALONE` scope properly, `DatabaseStockAvailability` from the `inventory` module does not need to exist in the test context. As a result, the test does not depend on production inventory data.

**Important limitation:** the test above proves the fake bean **is registered in `OrdersModuleTest`'s context**. Proof that it **is not packaged into the production artifact** comes from the source set layout (`src/test/java`) and the build process; checking `context.getBean(...)` alone does not prove that.

## 6. Test Beans Do Not Automatically Appear in Every ApplicationContext

Consider three contexts:

| Context | How it is initialized | Contains `OrdersModuleTest`'s `availableStock`? |
| --- | --- | --- |
| Production `ApplicationContext` of `ShopApplication` | Running the application from the normal production classpath | **No**, because nested `TestBeans` is in `src/test/java` |
| Test context of `OrdersModuleTest` | `@ApplicationModuleTest` and nested `@TestConfiguration` | **Yes** |
| Test context of another test that does not import this configuration | Test bootstrapped with different configuration | **Not by default** |

Do not interpret the last row as "every test class always gets a brand-new context." Spring Test caches `ApplicationContext` instances. Test classes with equivalent context configurations can share a cached context, while test classes with different configurations can start separate contexts.

**A bean's scope belongs to the `ApplicationContext` in which it is created**, not directly to a single `@Test` method name.

### Why a static nested class?

A nested `@TestConfiguration` is written as a `static class` inside the test. It does not require an instance of the test class for Spring to instantiate the configuration. If written as a non-`static` inner class, the bootstrap process may fail to use the configuration as expected.

This also places the fixture closest to the scenarios that need it. For a simple fake, there is no need to create an extra global `testsupport` class.

## 7. Top-level @TestConfiguration Must Be Explicitly @Imported

When multiple module tests share the same inventory fake, you can extract the configuration:

```java
// src/test/java/com/acme/shop/orders/testsupport/StockTestConfiguration.java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class StockTestConfiguration {

    @Bean
    StockAvailability availableStock() {
        return (sku, quantity) ->
                !sku.isBlank() && quantity > 0 && quantity <= 5;
    }
}
```

Any test that wants to use this configuration must import it:

```java
// src/test/java/com/acme/shop/orders/OrdersImportedFixtureTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.testsupport.StockTestConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@ApplicationModuleTest
@Import(StockTestConfiguration.class)
class OrdersImportedFixtureTest {

    @Autowired
    OrderOperations orders;

    @Test
    void importsStockFixtureOnlyForThisTestContext() {
        assertNotNull(orders.place("SKU-42", 2));
    }
}
```

Spring Boot excludes **top-level `@TestConfiguration`** from regular automatic component scanning. Therefore, a class like `StockTestConfiguration` **is not automatically loaded** just because it sits under a package named `testsupport`.

This is intentional test protection: **whichever test needs the fixture explicitly chooses `@Import(...)`**. All other tests do not receive the fake bean simply because the class happens to be on the test classpath.

### Nested or top-level?

| Characteristic | Nested `@TestConfiguration` | Top-level `@TestConfiguration` |
| --- | --- | --- |
| Location | Inside the test class | Standalone class, typically under `src/test/java/.../testsupport` |
| Typical registration | Discovered by test bootstrap as supplementary nested configuration | `@Import(MyTestConfiguration.class)` |
| Reusability | Good for one or a few closely related scenarios | Good for multiple tests needing the same fixture |
| Risk of leakage | Low when tied to a specific test | Low if imported explicitly and kept in test sources |
| What to avoid | Non-`static` nested class; creating duplicate bean types | Forgetting `@Import`; importing an overly broad fixture |

The two examples in sections 5 and 7 are **two different options**, not beans to register together in the same context. If a test has both nested `TestBeans` and `@Import(StockTestConfiguration.class)`, there may be two `StockAvailability` beans, causing an autowiring error.

## 8. Why Is @Profile("test") Not Enough to Guarantee Test-Only?

Another approach is writing the bean directly in production sources:

```java
// NOT RECOMMENDED EXAMPLE just for building a fixture
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("test")
class AlwaysAvailableStock implements StockAvailability {

    @Override
    public boolean canReserve(String sku, int quantity) {
        return true;
    }
}
```

`@Profile("test")` only controls **conditional bean registration** based on active profiles. That class still resides in `src/main/java` and can end up in the production artifact. If the `test` profile is accidentally enabled unexpectedly, the fake bean could participate at runtime.

Comparison:

| Solution | Can the class end up in the production artifact? | Activation mechanism | Recommendation |
| --- | --- | --- | --- |
| `@TestConfiguration` in `src/test/java` | No in standard production packaging | Test context using nested config or `@Import` | **Preferred for test fixtures** |
| `@Component @Profile("test")` in `src/main/java` | Yes | `test` profile enabled | Use caution; unsuitable for guaranteeing test-only classes |
| Production `@Configuration` | Yes | Scanning or importing configuration | Intended for real application configuration |
| `@MockitoBean` in test | Mock registered in test context | Spring Test bean override mechanism | Suitable for quick stubbing/verification |

`@ActiveProfiles("test")` can be used in JUnit to activate a profile, but it **does not turn a production class into a test-only class**. Where a class lives and how it is packaged are independent of profiles.

### The test source set is another layer of protection

With a standard build layout:

```text
src/main/java       -> compile runtime / production
src/main/resources  -> production resources
src/test/java       -> compile test / test runtime
src/test/resources  -> test resources
```

A `StockTestConfiguration` class in `src/test/java` is absent from the production runtime JAR under standard packaging workflows. However, be cautious with projects that use **custom source sets**, package test classes into a test JAR, or publish test fixtures: those build configurations may produce separate artifacts containing test classes. What matters is that the **production deployment artifact** does not depend on those artifacts.

## 9. Comparing @TestConfiguration and @MockitoBean

An in-memory fake often makes sense when multiple scenarios need a simplified, repeatable rule. When you only need to specify return values and verify that a method was called, `@MockitoBean` usually requires less code.

```java
// src/test/java/com/acme/shop/orders/OrdersWithMockTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersWithMockTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void callsStockPort() {
        when(stock.canReserve("SKU-42", 2)).thenReturn(true);

        assertNotNull(orders.place("SKU-42", 2));

        verify(stock).canReserve("SKU-42", 2);
    }
}
```

`@MockitoBean` belongs to modern Spring Framework TestContext (from Spring Framework 6.2; corresponding to newer Spring Boot generations). It creates or replaces a bean in the test context via the bean override mechanism; for older projects, check the bean mocking mechanism supported by your current Spring Boot stack.

| Criterion | `@TestConfiguration` + fake | `@MockitoBean` |
| --- | --- | --- |
| How the bean is created | `@Bean` registers a test implementation | Test bean override mechanism with Mockito |
| Verifying method calls | Record manually or observe outcomes | Convenient `verify(mock)...` |
| Complex/reusable behavior | Fake can implement small business rules | Stubbing many calls can become hard to follow |
| Automatically replaces same-named production bean? | No | Dedicated override mechanism based on bean resolution |
| State across tests | Fake state must be managed explicitly | Mocks have Spring TestContext reset support, depending on config |
| Risk | Fake diverges from real behavior; duplicate bean types | Test becomes overly coupled to method call details |

**Do not mock `OrderOperations` itself when the goal is to test `DefaultOrderOperations` logic.** Fake/mock **dependency ports outside the module** and keep the service of the module under test as a real bean.

## 10. Duplicate Bean Types or Names: Common Configuration Errors

With `@ApplicationModuleTest`'s default `STANDALONE`, the real `inventory` beans are normally not bootstrapped. A fake `StockAvailability` in `@TestConfiguration` fills the gap.

However, if you switch the test to:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealInventoryTest {
    // May also load the inventory module.
}
```

then the context may contain `DatabaseStockAvailability` from `inventory`. If you still register a fake `StockAvailability`, you risk:

- **Two beans of the same type**, with no `@Primary` or `@Qualifier` to disambiguate, resulting in `NoUniqueBeanDefinitionException`.
- **Two beans with the same name**, causing a bean definition conflict if overriding is disabled.
- The test running with a fake while the author believes it is integrating with the real database.

### How to resolve

1. If only testing `orders`, **keep `STANDALONE`** and fake the `StockAvailability` port.
2. If testing real `orders + inventory`, remove the fake and configure the database/fixtures for `inventory`.
3. If you intentionally need to replace a specific bean, consider `@MockitoBean` with the right name/qualifier.
4. If intentionally keeping multiple beans for the same interface, use `@Qualifier` or `@Primary` deliberately.
5. Do not enable global bean-definition overriding just to mask bootstrap conflicts.

**Important:** `@TestConfiguration` adds beans, but **does not automatically replace** an existing bean. Therefore, "a test bean exists only in the test context" is different from "a test bean always takes precedence over a production bean."

## 11. Test Bean Lifecycle: Do Not Confuse with Per-@Test Method

Suppose the fake `StockAvailability` holds a state field `blocked`. If the singleton bean lives in a reused `ApplicationContext`, state from test A can affect test B.

Example of a stateful fake:

```java
// Only an implementation in test sources.
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;

public final class ControllableStock implements StockAvailability {

    private boolean blocked;

    public void setBlocked(boolean blocked) {
        this.blocked = blocked;
    }

    public void reset() {
        this.blocked = false;
    }

    @Override
    public boolean canReserve(String sku, int quantity) {
        return !blocked && quantity > 0 && quantity <= 5;
    }
}
```

When you want the test to inject this exact fake, you can register **the same instance** under both the interface and concrete type via a `@Bean` returning the concrete type:

```java
@TestConfiguration(proxyBeanMethods = false)
static class TestBeans {

    @Bean
    ControllableStock stockAvailability() {
        return new ControllableStock();
    }
}
```

Because `ControllableStock implements StockAvailability`, Spring can inject the bean into the production service via the interface and into the test via the concrete type.

Reset it in the test:

```java
@Autowired
ControllableStock stock;

@BeforeEach
void resetStock() {
    stock.reset();
}
```

The configuration and `@BeforeEach` snippets above are **illustrative fragments to add to a test class**, requiring the corresponding imports `TestConfiguration`, `Bean`, `Autowired`, `BeforeEach`, and `ControllableStock`. Do not register this bean simultaneously with `availableStock()` from section 5 in the same context.

### Why context caching matters?

Spring TestContext can cache the `ApplicationContext` across test methods and even across test classes with equivalent configurations. Therefore:

- A default singleton `@Bean` is created **once per `ApplicationContext`**, not once per method.
- A **stateless** fake is usually safer and easier to reason about than a stateful one.
- If a fake has state, reset it in `@BeforeEach` or use dedicated per-test fixtures when truly needed.
- `@DirtiesContext` can force Spring to refresh the context, but slows tests down; do not use it as the default reset strategy.
- If tests run in parallel and share a mutable singleton, design proper state isolation or concurrency configuration.

A test bean can **not exist in production** and still **leak state between tests**. Those are two distinct isolation concerns.

## 12. Test Beans and Spring Modulith Architectural Boundaries

Using a fake implementation of `StockAvailability` in the `orders` module test **does not turn `inventory` into part of `orders`** in the production model.

Production code still has the edge:

```mermaid
flowchart LR
    O["orders"] -->|"references StockAvailability type"| I["inventory"]
```

This boundary must be verified independently:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void expectedModulesArePresent() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
    }

    @Test
    void moduleDependenciesFollowRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

To restrict `orders` to depend only on `inventory`'s default API, you can declare:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

A test-only bean can allow the Spring context to start even when production sources mistakenly import a type from `inventory.internal`. `ApplicationModules.verify()` helps catch:

1. References to **internal types** of another application module.
2. Dependencies outside declared `allowedDependencies`.
3. Dependency cycles between application modules.

**A test context bootstrapping successfully does not prove production architecture is valid.** Both test groups should run together in CI rather than treating one's success as a substitute for the other.

## 13. Test Beans and Event Testing

`@TestConfiguration` typically creates fakes for **outbound ports** like `StockAvailability`. Meanwhile, if the goal is to verify that events are actually published, do not replace `ApplicationEventPublisher` with a fake that merely logs internally and expect `PublishedEvents` to observe them.

Using the example from section 5:

```java
@Test
void publishesAnOrderPlacedEvent(PublishedEvents publishedEvents) {
    OrderId id = orders.place("SKU-42", 1);

    assertThat(publishedEvents.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, id)).hasSize(1);
}
```

This is an **illustrative method to add to `OrdersModuleTest`**, using the `orders`, `OrderId`, `PublishedEvents`, `OrderPlaced`, and `assertThat` fields and imports already present in section 5. It confirms the producer emits the event in a test context with the real publisher.

**You cannot infer** that a listener in the `notifications` module handled the event: under `STANDALONE`, that module is not necessarily bootstrapped. You need a dedicated test for `notifications` or a multi-module integration test with the real listener.

If the listener uses `@TransactionalEventListener`, post-commit handling, or the module event publication registry, you must test **transaction/commit** behavior rather than just the count of published events.

## 14. Test Beans and Database Testing

A fake `StockAvailability` helps isolate order logic from the inventory database. However, to properly verify `orders` persistence, **keep `orders`'s real repository** and use an appropriate test database.

| Test goal | Should you fake? | Reason |
| --- | --- | --- |
| Order placement rules when stock is sufficient/insufficient | May fake `StockAvailability` | Needs predictable stock results |
| Queries and constraints of the inventory database | **Do not fake** the inventory repository | Needs real database/SQL to catch errors |
| Order persistence and transactions in orders | Do not fake the orders repository if this is what you are testing | A fake skips mappings, constraints, and transactions |
| Events processed after commit | Do not stub out the entire transaction if verifying commit | Must observe the runtime flow |
| Test only verifying component wiring of orders | May fake the inventory port | Avoids pulling another module into the context |

### When tests use @Transactional

Some Spring tests use test transactions and automatically roll back after each method. This keeps data clean, but **is not equivalent to an actually committed transaction**. If a listener waits for `AFTER_COMMIT`, a rolled-back test may not trigger the listener as the live system would.

Therefore:

- Only fake **components outside the test target**.
- For databases, choose a test DB/H2/Testcontainers matching the required fidelity.
- For post-commit events, create scenarios with a real commit and assert side effects appropriately.
- Do not treat registering a fake bean in `@TestConfiguration` as proof of data consistency.

## 15. Narrowing Configuration, Avoiding Global Fake Beans

Certain organizational patterns can cause test beans to appear more broadly than intended:

| Practice | Risk |
| --- | --- |
| Placing a fake `@Component` in `src/main/java` | Production may scan and use the fake |
| Placing a fake in a broadly component-scanned `@Configuration` | Unintended contexts receive the test bean |
| Importing one giant shared fixture for every test | Extraneous beans; tests pass even when real dependencies were never evaluated |
| Enabling the `test` profile in production with a `@Profile("test")` fake | Production-source fake can activate outside tests |
| Registering a fake of the same type as a production bean | Ambiguous injection or shadowing the real bean |
| Using a stateful singleton fake without resetting | Order-dependent tests |
| Faking the repository in a JPA mapping test | Hides the exact SQL/entity bugs you need to catch |

### Rules for keeping test fixtures clean

You should:

- Place test configurations in `src/test/java`.
- Use nested `@TestConfiguration` when a fixture serves a single test class.
- Use top-level `@TestConfiguration` + `@Import` when multiple tests genuinely share it.
- Use `@MockitoBean` for intentional bean replacement when verifying interactions.
- Keep fakes **stateless** whenever possible; reset state if not.
- Run at least one integration test with real dependencies at an appropriate level.
- Keep `verify()` independent of fakes/test beans.

## 16. Diagnostic Workflow When a Test Bean Has the Wrong Scope

When an error occurs, start by asking: **"Where is this bean registered from, into which context, and which modules does that context bootstrap?"**

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `StockAvailability` | `STANDALONE` excludes `inventory` and the test has not imported a fake | Add nested `@TestConfiguration`, `@Import`, or `@MockitoBean` |
| Top-level test config written but bean does not appear | Excluded from normal automatic component scanning | `@Import(StockTestConfiguration.class)` |
| Another test unexpectedly sees the fake | Shared fixture import or overly broad custom scan | Narrow imports and inspect context configuration |
| `NoUniqueBeanDefinitionException` | Both fake and real implementation are present | Use `STANDALONE`, qualifier/primary, or intentional bean replacement |
| Test A causes Test B to fail | Stateful singleton fake with reused context cache | Reset before each test; avoid shared mutable state |
| Event test sees no events | Producer did not publish, publisher was replaced, or use case did not run | Keep the real publisher and check `PublishedEvents` |
| Production mistakenly uses a fake | Fake placed in production sources or profile enabled | Move fixture to test sources and check packaging |
| Architecture test fails even though module test passes | Code uses internal APIs or unlisted dependencies | Fix production design, do not just add test beans |
| JPA test passes despite broken entity mapping | Repository was faked | Run tests against a real database |

### Investigation sequence

1. Check the **file path**: is the fixture in `src/test/java` or `src/main/java`?
2. Check the **annotations**: `@TestConfiguration`, `@Bean`, `@Import`, `@MockitoBean`, or `@Profile`?
3. Check whether `@ApplicationModuleTest` bootstraps `STANDALONE` or dependency modules.
4. Check **bean names and types**; use `ApplicationContext.getBeanNamesForType(...)` when needed.
5. Check whether the bean holds mutable state and is cached across tests.
6. Run assertions on real behavior, not stopping at context startup.
7. Run `ApplicationModules.verify()` and related integration tests.

## 17. CI Quality Gate: Checking Both Architecture and Test Context

To prevent structural and runtime regressions, the pipeline should run:

```mermaid
flowchart TD
    A["Pull request"] --> B["Compile production + tests"]
    B --> C["ArchitectureVerificationTest<br/>ApplicationModules.verify()"]
    C --> D{"Module boundaries valid?"}
    D -->|"No"| X["Block merge: fix dependencies/modules"]
    D -->|"Yes"| E["OrdersModuleTest<br/>@ApplicationModuleTest + fake bean"]
    E --> F{"Beans + behavior valid?"}
    F -->|"No"| Y["Block merge: fix fixture/logic"]
    F -->|"Yes"| G["Required event, DB, integration tests"]
    G --> H{"All required tests pass?"}
    H -->|"No"| Z["Block merge: fix regressions"]
    H -->|"Yes"| I["Allow merge per workflow"]
```

Example test commands on a configured project:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

If integration tests, Testcontainers, or migration tests run in a separate task, CI must also execute those corresponding required tasks. The commands above are **illustrative**; writing this lesson does not execute Maven/Gradle.

To avoid "false-green tests," combine two review rules:

1. Any new fake/test config must clearly justify **which module is being isolated** and **which contract is being stubbed**.
2. Any change affecting persistence/events/transactions must have tests using real components at an appropriate level, not solely fake-based tests.

## 18. Practice Exercise: Choosing the Right Test Bean Scope

Given a ticketing application:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── events/BookingConfirmed.java
│   └── internal/DefaultBookingOperations.java
├── payment/
│   ├── PaymentGateway.java
│   └── internal/HttpPaymentGateway.java
└── notification/
    └── internal/BookingConfirmedListener.java
```

Assume:

- `booking` calls the `payment.PaymentGateway` interface.
- `BookingModuleTest` resides in package `com.example.ticket.booking` and uses the default `@ApplicationModuleTest`.
- `HttpPaymentGateway` connects to a real payment gateway and should only run in appropriate payment integration tests.
- The test needs to verify that a successful booking publishes `BookingConfirmed`, while a failed booking does not issue a ticket.

### Questions

1. Why might `BookingModuleTest` lack a `PaymentGateway` bean even though production has `HttpPaymentGateway`?
2. Name two ways to supply a fake `PaymentGateway` without starting the entire `payment` module.
3. Why should the fake be placed in `src/test/java` instead of `src/main/java` with `@Profile("test")`?
4. If a top-level `@TestConfiguration` has no `@Import`, is the test guaranteed to find that bean?
5. If a fake bean holds a `paymentRejected` variable, test A sets it to `true`, and test B expects `false`, what failure can occur?
6. When switching to `DIRECT_DEPENDENCIES`, what risk arises if both the fake and `HttpPaymentGateway` are registered?
7. Does `PublishedEvents` in the `booking` module prove that the `notification` listener sent an email?
8. What class of errors does `ApplicationModules.verify()` guard against that registering a fake bean cannot solve?
9. To verify the booking persistence transaction and post-commit event dispatch, should you completely fake the database or run an integration test?

### Suggested Answers

1. Default `STANDALONE` only bootstraps the `booking` module, without automatically loading implementations in `payment`.
2. A nested `@TestConfiguration` with `@Bean PaymentGateway` or a top-level `@TestConfiguration` brought in via `@Import`; `@MockitoBean` can also be used if appropriate.
3. Classes in test sources are excluded from the production artifact in standard builds; `@Profile("test")` in main sources is only a runtime condition and can still be activated outside tests.
4. No. Top-level `@TestConfiguration` is normally excluded from automatic scanning, so it must be imported intentionally.
5. Tests depend on **cached singleton state**, causing order-dependent or parallel execution failures. Reset state or use a stateless fixture.
6. **Two beans of the same type** or duplicate names, causing ambiguous injection, override errors, or using the wrong bean; choose the proper bootstrap mode and bean replacement mechanism.
7. Not yet. It proves the producer published the event in the test context; the consumer in another module requires its own test.
8. Access to internal types of another module, disallowed dependencies, and dependency cycles.
9. Use an **integration test with a real database and transaction** at the appropriate scope; faking the DB hides what needs verification.

### Extension Exercise

Write two different tests for `BookingOperations`:

- Test A uses a nested `@TestConfiguration` with a stateless fake `PaymentGateway` that always approves valid transactions.
- Test B uses `@MockitoBean` to return a rejection and verifies the gateway method is called exactly once.

Then write a third test with `DIRECT_DEPENDENCIES`, removing the fake and connecting to an HTTP-level simulated payment system. Explain why **the three tests provide different levels of assurance**, even though all three are module tests.

## 19. Pre-Merge Checklist

- [ ] Test configuration resides in the test source set; not packaged into the production runtime artifact.
- [ ] Nested `@TestConfiguration` is `static` and contains only necessary test beans.
- [ ] Top-level `@TestConfiguration` is explicitly `@Import`ed in tests that use it.
- [ ] An appropriate `@ApplicationModuleTest` bootstrap mode is chosen.
- [ ] Fakes replace only outbound dependency ports, not the logic of the module under test.
- [ ] No duplicate bean types/names cause tests to use the wrong implementation.
- [ ] `@Profile("test")` in production sources is not relied upon as the sole guarantee of test-only behavior.
- [ ] Stateful fakes are reset or replaced with stateless fixtures.
- [ ] Event tests keep the real publisher when verifying `PublishedEvents`.
- [ ] Database/transaction tests use realistic infrastructure to verify mappings, commits, and constraints.
- [ ] `ApplicationModules.of(...).verify()` is part of the CI quality gate.
- [ ] CI runs required module tests and integration tests with real behavioral assertions.

**Key takeaway:** A **test-only bean** is a bean created by **test-specific configuration within a particular Spring Test `ApplicationContext`**. `src/test/java` keeps fixtures out of production artifacts; nested `@TestConfiguration` or `@Import` determines where the bean is registered; context caching and bean scope determine how long the bean lives across tests. Combining these properly with `@ApplicationModuleTest` isolates modules while keeping production architecture protected by `ApplicationModules.verify()` and necessary integration tests.

## References

- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot API — TestConfiguration](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/context/TestConfiguration.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
