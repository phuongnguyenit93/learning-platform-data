# @Import and Alternative Configuration

When writing an `@ApplicationModuleTest` for a Spring Modulith module, we often have to decide **which beans are allowed to be present in the test ApplicationContext**. If the `orders` module uses the `StockAvailability` port provided by `inventory`, a test may need a fake implementation to simulate "in stock" or "out of stock" scenarios without connecting to the inventory database. One option is to declare a dedicated test configuration and **`@Import` that configuration into the exact test that needs it**.

However, `@Import` is primarily a mechanism for **bringing bean definitions or configurations into a context**. It is not synonymous with "replacing every existing bean of the same type." Misunderstanding this point causes tests that fail to boot due to duplicate beans, tests that accidentally use production implementations, or green tests that fail to verify the behavior the team intends.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will practice controlled alternative configuration, verify architectural boundaries via `ApplicationModules.verify()`, test behavior with `@ApplicationModuleTest`, and connect this to event testing, databases, integration, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what `@Import` means in a Spring Test context and distinguish it from **bean override** mechanisms.
2. Create a top-level `@TestConfiguration` in `src/test/java` and `@Import` it into `@ApplicationModuleTest`.
3. Use **different alternative configurations for different test classes**, avoiding unintended fixture sharing.
4. Distinguish `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` regarding the likelihood of real beans from dependent modules appearing.
5. Choose among **fakes/stubs**, `@Primary`, `@Qualifier`, `@MockitoBean`, and loading real dependencies.
6. Diagnose missing beans, duplicate beans, name conflicts, and context caching issues.
7. Design event tests using `PublishedEvents` and recognize when a real database/transaction is required.
8. Place `verify()` structural verification alongside module tests in CI to prevent wrong dependencies and regressions.

## 2. What Does @Import Act On?

The `@Import` annotation belongs to the Spring Framework:

```java
import org.springframework.context.annotation.Import;
```

Fundamentally, it tells Spring **which configuration classes or components should be included in the bean registration process** of the `ApplicationContext` being created. In Spring, `@Import` can process several kinds of components, such as `@Configuration`, certain components, `ImportSelector`, or `ImportBeanDefinitionRegistrar`. In this lesson, we focus on the most common JUnit case: **importing a `@TestConfiguration` class containing `@Bean` methods**.

Example:

```java
@ApplicationModuleTest
@Import(AvailableStockTestConfiguration.class)
class OrdersAvailableStockTest {
    // The Spring Test context receives the beans declared
    // in AvailableStockTestConfiguration.
}
```

Read the snippet above as two independent ideas:

- `@ApplicationModuleTest` determines the **module model and bootstrap scope** of the Spring Test context.
- `@Import` contributes **supplementary configuration** into that context.

**`@Import` does not create an application module, does not change which package owns a Java type, does not grant access to internal APIs, and does not automatically remove an existing production bean.**

### Three operations to distinguish

| Operation | Meaning | Example mechanism |
| --- | --- | --- |
| **Adding a bean** | Registering an additional implementation in the test context | `@Import(MyTestConfiguration.class)` containing `@Bean` |
| **Prioritizing a bean** | Keeping multiple candidates while selecting one when injecting by type | `@Primary` or `@Qualifier` |
| **Replacing a bean** | Using an override mechanism to replace an existing bean with a mock/test bean | `@MockitoBean` or an appropriate bean override API |

These three operations are **not equivalent**. In particular, `@Primary` normally only affects **dependency selection during autowiring**, rather than preventing the remaining bean from being initialized.

## 3. Running Example: orders Depends on inventory

Suppose the application organizes its modules as follows:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── inventory/
    │   ├── StockAvailability.java
    │   └── internal/
    │       └── DatabaseStockAvailability.java
    ├── orders/
    │   ├── OrderId.java
    │   ├── OrderOperations.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── OrderPlaced.java
    │   └── internal/
    │       └── DefaultOrderOperations.java
    └── notifications/
        └── internal/
            └── OrderPlacedListener.java

src/test/java/
└── com/acme/shop/
    ├── ArchitectureVerificationTest.java
    └── orders/
        ├── OrdersAvailableStockTest.java
        ├── OrdersOutOfStockTest.java
        ├── OrdersWithRealInventoryTest.java
        └── testsupport/
            ├── AvailableStockTestConfiguration.java
            └── OutOfStockTestConfiguration.java
```

The Spring Boot application entry point resides in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under the default module detection strategy, the three direct subpackages `inventory`, `orders`, and `notifications` are three application modules. `orders.internal` is merely a subpackage of `orders` and does not form a new module.

### Two views of the system

```mermaid
flowchart LR
    O["orders<br/>DefaultOrderOperations"] -->|"StockAvailability"| I["inventory<br/>Public API"]
    N["notifications"] -->|"OrderPlaced"| O
```

Above is the **Java type dependency graph**. When placing an order at runtime, `orders` can publish an event for `notifications` to process; the event flow may run opposite to the `notifications → orders` edge. Test configuration only changes **how beans are supplied to the context**, not the dependency graph of production code.

## 4. Defining Production Contracts Before Writing Fakes

### 4.1. Inventory lookup contract

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

This interface sits in the `inventory` base package, making it the default public API of the closed module. The production implementation `inventory.internal.DatabaseStockAvailability` may use repositories, transactions, and a database; those are internal details of `inventory` that `orders` **must not import directly**.

### 4.2. Orders API

```java
// src/main/java/com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

### 4.3. Event contract

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku) {
}
```

If `notifications` needs to use the `OrderPlaced` type, the `orders` module exposes this subpackage using a named interface:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 4.4. Real implementation of the orders module

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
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

    DefaultOrderOperations(
            StockAvailability stock,
            ApplicationEventPublisher publisher
    ) {
        this.stock = stock;
        this.publisher = publisher;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        OrderId id = new OrderId(UUID.randomUUID());
        publisher.publishEvent(new OrderPlaced(id, sku));
        return id;
    }
}
```

This example intentionally **does not persist the order to a database or deduct stock** to focus on test configuration. In a real system, transactions, post-commit events, and data consistency need separate verification.

## 5. Creating Alternative Configurations in src/test/java

We want to create two scenarios:

- **In stock:** `StockAvailability.available(...)` returns `true` for certain valid SKUs.
- **Out of stock:** returns `false` for all valid requests.

The two scenarios can use **two different `@TestConfiguration` classes** in `src/test/java`, and each test imports **one** class. This avoids changing production code or using a real inventory database.

### 5.1. In-stock configuration

```java
// src/test/java/com/acme/shop/orders/testsupport/AvailableStockTestConfiguration.java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class AvailableStockTestConfiguration {

    @Bean
    StockAvailability availableStockForTest() {
        return (sku, quantity) ->
                "SKU-42".equals(sku) && quantity > 0 && quantity <= 5;
    }
}
```

With `proxyBeanMethods = false`, `@Bean` methods do not use proxies to intercept direct inter-method calls. This suits simple configurations where each bean is defined independently as in the example. It is **not the mechanism** that determines whether a bean is replaced or exists in production.

### 5.2. Out-of-stock configuration

```java
// src/test/java/com/acme/shop/orders/testsupport/OutOfStockTestConfiguration.java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class OutOfStockTestConfiguration {

    @Bean
    StockAvailability outOfStockForTest() {
        return (sku, quantity) -> false;
    }
}
```

Both configurations declare a bean of type `StockAvailability`, yet **each test class below imports only one configuration**. This is an easy-to-follow approach when you want different test configurations without using a stateful mutable singleton fake.

> Note: top-level `@TestConfiguration` classes in `src/test/java` are not automatically component-scanned under standard Spring Boot mechanisms. Tests need `@Import` to bring that class into the appropriate context.

## 6. @ApplicationModuleTest + @Import: In-Stock Case

Place the test in the `orders` module's package:

```java
// src/test/java/com/acme/shop/orders/OrdersAvailableStockTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.orders.testsupport.AvailableStockTestConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@Import(AvailableStockTestConfiguration.class)
class OrdersAvailableStockTest {

    @Autowired
    OrderOperations orders;

    @Test
    void placesOrderAndPublishesEvent(PublishedEvents publishedEvents) {
        OrderId id = orders.place("SKU-42", 2);

        assertThat(id).isNotNull();
        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }
}
```

Execution flow:

1. `@ApplicationModuleTest` identifies the `orders` module from the test class's package.
2. The default `STANDALONE` bootstrap mode limits the context to the `orders` module; `DatabaseStockAvailability` in `inventory` is not loaded merely because `orders` depends on the `StockAvailability` interface.
3. `@Import(AvailableStockTestConfiguration.class)` brings the fixture configuration into the test context.
4. `@Bean availableStockForTest()` creates a bean implementing `StockAvailability`.
5. Spring injects the fixture bean into the **real service** `DefaultOrderOperations`.
6. The test invokes `place(...)` and uses `PublishedEvents` to confirm the event was published.

The `@Import` annotation **adds the needed dependency** without modifying `DefaultOrderOperations` or changing the `orders → inventory` code relationship.

### Why is PublishedEvents useful?

`PublishedEvents` is a Spring Modulith testing utility that can be injected as a test parameter in `@ApplicationModuleTest`. The test verifies that the **producer** side published `OrderPlaced`; there is no need to start the real listener in `notifications`.

That **does not prove** the `notifications` module sent a notification or processed the event successfully. For the consumer, a separate module/integration test is needed.

## 7. Another @Import: Out-of-Stock Case

The second test is in the same `orders` module but imports a different configuration:

```java
// src/test/java/com/acme/shop/orders/OrdersOutOfStockTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.testsupport.OutOfStockTestConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
@Import(OutOfStockTestConfiguration.class)
class OrdersOutOfStockTest {

    @Autowired
    OrderOperations orders;

    @Test
    void rejectsOrderWhenStockIsUnavailable() {
        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-42", 2));
    }
}
```

In this example, the test does not need to change `StockAvailability` in production. Simply put, `OrdersOutOfStockTest` imports a configuration providing a bean with different behavior. Within a single test class, you should not import both configurations because they both contribute `StockAvailability`, easily leading to a **failure to resolve a unique bean**.

### Do the two test classes share an ApplicationContext?

Spring TestContext caches `ApplicationContext` instances by test configuration. In the example:

| Test class | `@Import` | `StockAvailability` contract | Expectation |
| --- | --- | --- | --- |
| `OrdersAvailableStockTest` | `AvailableStockTestConfiguration` | Allows up to 5 units of `SKU-42` | Order succeeds, event emitted |
| `OrdersOutOfStockTest` | `OutOfStockTestConfiguration` | Rejects every request | Throws insufficient stock exception |

Because the imported configurations differ, **context configuration metadata differs**, so Spring Test typically creates separate cache entries. This isolates fixtures between two test groups via **configuration differences**, rather than assuming every `@Test` gets a brand-new context.

Do not claim the contexts are always distinct objects across every test layout, since the cache key also depends on context properties, environment, profiles, and other test mechanisms.

## 8. Boundaries of @Import: Adding Is Different from Replacing

In the `STANDALONE` model, the `inventory` module is not bootstrapped in full, so the `StockAvailability` test fixture is usually the sole candidate for `DefaultOrderOperations`'s constructor.

However, when the test runs with real dependent modules:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealInventoryTest {
    // Needs test database and real dependencies of inventory.
}
```

Spring Modulith can load both `orders` and `inventory`. Once `inventory` supplies `DatabaseStockAvailability`, if you still `@Import(AvailableStockTestConfiguration.class)`, the context can contain **two beans both implementing `StockAvailability`**.

```text
Test context:
  DatabaseStockAvailability : StockAvailability   [production]
  availableStockForTest     : StockAvailability   [test fake]

Injection:
  DefaultOrderOperations(StockAvailability stock, ...)
                                  |
                                  +-- which bean to pick?
```

If Spring lacks sufficient information to choose, autowiring can fail with `NoUniqueBeanDefinitionException`. This shows that **`@Import` does not replace production beans by default**.

### Two forms of conflict to distinguish

| Situation | Possible symptom | What to do |
| --- | --- | --- |
| Two beans with **different names, same type** | Multiple `StockAvailability` candidates | Choose an appropriate bootstrap mode; if both are needed, use `@Primary`/`@Qualifier` |
| Two beans with **the same name** | Duplicate bean definition; Boot blocks overriding by default | Change configuration strategy or use an explicit replacement tool |
| Fake imported but production bean still present | Test may unintentionally open database connections | Do not use `@Primary` assuming the production bean is not instantiated |
| A production bean uses a custom qualifier name | `@MockitoBean`/injection misses the intended bean | Specify the exact bean name/qualifier |

**Do not enable `spring.main.allow-bean-definition-overriding=true` across the entire test suite just to suppress every conflict.** That easily hides configuration errors; instead, pick the option aligned with your test goal.

## 9. Option A — @Primary Only Helps Select a Bean

If you intentionally want to keep both implementations in the same context, you can annotate the fixture bean with `@Primary`:

```java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
public class PreferredStockTestConfiguration {

    @Bean
    @Primary
    StockAvailability preferredStockForTest() {
        return (sku, quantity) -> true;
    }
}
```

When constructor injection by **type `StockAvailability`** has no other qualifier, Spring usually favors the `@Primary` candidate. However:

- The `DatabaseStockAvailability` bean remains a bean in the context and can still be initialized.
- Dependencies of the production bean (such as datasource or repository) can still cause errors when the context bootstraps.
- `@Primary` **does not replace** same-named beans or delete other beans.
- If another bean is requested by `@Qualifier` or specific bean name, adding `@Primary` does not guarantee it will be selected.

Therefore, `@Primary` fits when **both beans need to exist** while designating one default choice for injection; it is **not** a module isolation tool or the best way to replace a production bean.

## 10. Option B — @MockitoBean for Intentional Bean Replacement

If you want to test `orders` alongside real dependencies while controlling one specific bean, modern Spring Framework supports `@MockitoBean`:

```java
// src/test/java/com/acme/shop/orders/OrdersWithMockedInventoryTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithMockedInventoryTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void usesMockedStockContract() {
        when(stock.available("SKU-42", 2)).thenReturn(true);

        assertNotNull(orders.place("SKU-42", 2));

        verify(stock).available("SKU-42", 2);
    }
}
```

`@MockitoBean` uses **Spring TestContext's bean override mechanism**, which by default can replace a matching existing bean or create a mock bean if no candidate exists yet; when multiple beans of the same type exist, you must specify the corresponding name/qualifier. On older Spring Framework/Boot versions, the mock bean API may differ. Do not blindly apply this example to a stack that does not yet support `@MockitoBean`.

Distinction:

- `@Import(AvailableStockTestConfiguration.class)`: registers **a new fake bean**.
- `@MockitoBean StockAvailability stock`: instructs Spring Test to set up a **mock bean** via the override/test registration mechanism.

Having a `@MockitoBean` still does not mean every component of the `inventory` module is excluded from the context. If the test loads `DIRECT_DEPENDENCIES`, other production beans may still be created; for genuine isolation, choose the **appropriate bootstrap scope**.

### When to use which option?

| Goal | Preferred option | Why |
| --- | --- | --- |
| Testing `orders`'s real service without the inventory database | `STANDALONE` + `@Import` fake | Small module, deterministic fixture |
| Multiple tests sharing a stable fake rule | Top-level `@TestConfiguration` + `@Import` | Easy to reuse, clearly named |
| Only stubbing a return value and verifying calls | `@MockitoBean` | Concise, includes Mockito verification |
| Integration test of both `orders` and `inventory` | `DIRECT_DEPENDENCIES`, using real implementations | Verifies real collaboration |
| Two beans of the same type must both remain active | `@Primary` or `@Qualifier` | Controls injection without removing beans |
| Testing JPA mappings/transactions | Real database and repositories | Fakes do not verify persistence |

## 11. @Import Has No Authority to Alter Architectural Boundaries

Suppose a developer writes:

```java
// INTENTIONALLY ARCHITECTURALLY INCORRECT EXAMPLE.
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.internal.DatabaseStockAvailability;

class BadOrderAdapter {
    private final DatabaseStockAvailability stock;

    BadOrderAdapter(DatabaseStockAvailability stock) {
        this.stock = stock;
    }
}
```

If `DatabaseStockAvailability` is `public`, Java allows the import. Yet this type sits in an **internal subpackage of the `inventory` module**; under the default closed module model, a class in `orders` must not reference it directly.

Even if `@Import`ing a test configuration with a `DatabaseStockAvailability` bean lets the Spring context start, production code still contains an **invalid architectural dependency**.

Add a verification test:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void expectedModulesExist() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
    }

    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` analyzes structural relationships across application modules, including:

1. Detecting **cyclic dependencies** between modules.
2. Detecting references to **internal types of another module** under closed module rules.
3. Checking **`allowedDependencies`** if the source module declares such restrictions.

If the project wants `orders` to depend only on `inventory`'s default API:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

**Do not use `@Import` to "legitimize" an inherently invalid production dependency.** Test configuration serves test runtime; API boundaries and dependency directions must be designed and verified independently.

## 12. @Import and Event Testing

In the example above, the `orders` module publishes the `OrderPlaced` event using Spring's real `ApplicationEventPublisher`. The test can use `PublishedEvents` to verify the event was published.

```mermaid
flowchart LR
    T["OrdersAvailableStockTest"]
    F["Fake StockAvailability<br/>from @Import"]
    O["Real DefaultOrderOperations"]
    P["Real ApplicationEventPublisher"]
    E["PublishedEvents"]
    T --> O
    O --> F
    O --> P --> E
```

If the goal is to observe events with `PublishedEvents`:

- Keep the real publisher so the event observation mechanism works.
- Do not use `@Import` to accidentally replace or bypass `ApplicationEventPublisher`.
- Assert the `OrderPlaced` event payload, not just that "the service did not throw an exception."
- Test `notifications`'s listener separately, because an `orders` `@ApplicationModuleTest` in `STANDALONE` mode does not prove the consumer handled the event.

### When is a multi-module test needed?

If you want to verify that `notifications` receives `OrderPlaced` and performs notification delivery, you can write a `notifications` module test or an integration test containing both producer and consumer modules. With asynchronous events or `@TransactionalEventListener`, you must account for event delivery timing, transaction commit, and appropriate waiting strategies.

**`@Import`ing a fake inventory port** can help the producer create deterministic event-publishing scenarios, but does not replace testing delivery, retries, or consumer error handling.

## 13. @Import, Repositories, and Databases

The area requiring the greatest care when introducing alternative configurations is the database:

| What the test aims to verify | Should you use a fake from `@Import`? | Explanation |
| --- | --- | --- |
| Order placement rules when stock is sufficient/insufficient | **Can** fake `StockAvailability` | Focuses on `orders` logic |
| Repository and JPA mappings of `inventory` | **Do not** fake the repository under test | A fake skips SQL, mappings, and constraints |
| `orders` order persistence transactions | Use the real repository/database of `orders` | Must verify commit/rollback and persisted data |
| Events processed **after commit** | Use real transactions and verify corresponding callbacks | Rollback tests may not fire `AFTER_COMMIT` |
| External system integration (payment, shipping APIs) | Fake or mock in focused module tests; higher-level integration tests | Avoid real network calls in narrow unit/module tests |

If `orders` later adds `orders.internal.OrderRepository`, you can **keep `orders`'s real repository** while faking `StockAvailability` from `inventory`. That way the test still isolates the contract between modules without **faking the persistence layer of the module under test**.

### @Import can accidentally pull external infrastructure into the context

If a new `@TestConfiguration` class has a `@Bean` requiring a `DataSource` or imports a complex production `@Configuration`, Spring may have to instantiate beans and dependencies the test wanted to avoid. Therefore:

1. Keep test configurations **small and direct**.
2. Inspect which dependencies each `@Bean` method requires.
3. Do not import a broad production package/module just for a tiny utility.
4. When genuinely testing the database, prepare a test DB/Testcontainers and intentional seed data.
5. For post-commit transactions, do not rely solely on `@Transactional` rollback tests and assume the consumer always runs properly.

## 14. Context Cache: Pick Configuration per Test, Do Not Mutate Mid-Way

Spring Test caches the `ApplicationContext`. For tests using `@Import`:

```text
OrdersAvailableStockTest
   @Import(AvailableStockTestConfiguration)
        |
        +--> Context A: StockAvailability allows SKU-42

OrdersOutOfStockTest
   @Import(OutOfStockTestConfiguration)
        |
        +--> Context B: StockAvailability rejects requests
```

These are **two distinct context configurations**, giving each scenario group a stable fixture. If instead of splitting classes, we used a stateful singleton fake and test A modified its value, test B could be affected if the context is cached.

### If you truly must use a stateful fake

Example fake allowing result overrides:

```java
// src/test/java/com/acme/shop/orders/testsupport/ControllableStock.java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockAvailability;

public final class ControllableStock implements StockAvailability {

    private boolean available = true;

    public void setAvailable(boolean available) {
        this.available = available;
    }

    public void reset() {
        available = true;
    }

    @Override
    public boolean available(String sku, int quantity) {
        return available && quantity > 0;
    }
}
```

The test configuration can register `@Bean ControllableStock` so Spring injects the same instance via the `StockAvailability` interface. If tests call `setAvailable(...)`, call `reset()` in `@BeforeEach` and handle parallel test execution appropriately.

However, when the two states are **constant and simple**, using two separate `@Import`s as in the main example is usually clearer. Do not slap `@DirtiesContext` unconditionally on every method just to avoid resetting state; refreshing the context is expensive.

## 15. Organizing Alternative Configurations in the Test Source Set

A maintainable convention:

```text
src/test/java/com/acme/shop/orders/
├── OrdersAvailableStockTest.java
├── OrdersOutOfStockTest.java
└── testsupport/
    ├── AvailableStockTestConfiguration.java
    ├── OutOfStockTestConfiguration.java
    └── ControllableStock.java
```

With standard build workflows, `src/test/java` is compiled for test runtime and **is not packaged into the production deployment artifact**. Top-level `@TestConfiguration` classes are normally excluded from Spring Boot's automatic component scanning; tests that want them must import them explicitly.

Avoid:

- Placing a fake `@Component` in `src/main/java` just so JUnit has a bean.
- Relying solely on `@Profile("test")` on a production class and assuming it vanished from the artifact.
- Creating one giant `@TestConfiguration` containing every fake for every module.
- Simultaneously importing multiple configurations that all provide the same interface without an injection resolution plan.
- Enabling global bean overriding without checking which real beans are being replaced.

If several tests must share a configuration, write it as a focused, easily discoverable fixture and import it only where needed.

## 16. Troubleshooting Errors When Using @Import

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `StockAvailability` | Forgot `@Import` or test class is outside the target module | Check import annotation, test package, and bootstrap mode |
| Top-level `@TestConfiguration` class is not loaded | Spring Boot does not auto-scan top-level test configurations by default | `@Import(MyTestConfiguration.class)` |
| `NoUniqueBeanDefinitionException` | Both fake and real implementation present, or two fakes imported | Narrow bootstrap, keep one fixture, or use `@Primary`/`@Qualifier` if multiple beans are intentional |
| Bean definition name conflict | Test bean shares name with real bean while overriding is blocked by default | Use an appropriate override mechanism; do not blindly add a same-named bean |
| `@Primary` present yet test still hits the database | Production bean is still created | Use `STANDALONE` or exclude real dependencies via an appropriate test strategy |
| `@MockitoBean` does not know which bean to replace | Multiple candidates of the same type | Specify the bean name/qualifier and inspect the test context |
| Test A causes Test B to fail | Stateful singleton fixture with reused context cache | Reset the fake or separate configuration/test contexts |
| `PublishedEvents` sees no events | Publisher was replaced or service did not publish | Keep the real publisher, invoke the right use case, check events |
| Module test passes yet `verify()` fails | Production dependency violates architecture | Fix imports/APIs/dependency direction, not just test config |
| DB test passes despite broken migration | Repository/database was faked | Run integration tests against a real database |

### An ordered investigation workflow

1. Identify which `@ApplicationModuleTest` and bootstrap mode the test runs with.
2. Confirm the test class is in the package of the **module to test**.
3. Check that `@Import` points to the right `@TestConfiguration` on the test classpath.
4. List beans by type/name in the context if an autowiring error occurs.
5. Determine whether you are **adding a bean**, **prioritizing a bean**, or **replacing a bean**; pick the right tool.
6. Check whether the fixture has mutable state or unexpectedly pulls in database/network dependencies.
7. Run business assertions, `PublishedEvents`, and database/integration tests according to your goal.
8. Run `ApplicationModules.verify()` to confirm production code boundaries remain valid.

## 17. CI Quality Gate: Do Not Treat Test Config as Architectural Proof

A test pipeline might look like:

```mermaid
flowchart TD
    A["Pull request"] --> B["Compile production + tests"]
    B --> C["ArchitectureVerificationTest<br/>ApplicationModules.verify()"]
    C --> D{"Boundaries valid?"}
    D -->|"No"| X["Block merge: fix dependencies"]
    D -->|"Yes"| E["OrdersAvailableStockTest + OrdersOutOfStockTest"]
    E --> F{"Both alternative configs and behaviors pass?"}
    F -->|"No"| Y["Block merge: fix fixture or logic"]
    F -->|"Yes"| G["Required event, DB, and integration tests"]
    G --> H{"All pass?"}
    H -->|"No"| Z["Block merge: fix regressions"]
    H -->|"Yes"| I["Allow merge per workflow"]
```

Example test commands when the project has a configured build:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

In projects with separate tasks for integration tests or Testcontainers, CI must also run those required tasks. Test configuration is only **a tool to make tests runnable within an appropriate scope**, not proof that production events, databases, or dependency graphs are correct.

### Four pre-merge review questions

1. Why did this test need to `@Import` this configuration instead of using the real bean?
2. Does the new configuration **add a bean**, **prioritize a bean**, or intend to **replace a bean**? Was the corresponding tool used?
3. Does the fixture cause the test to skip the exact behavior that needs verification (such as transactions/databases)?
4. Are the `verify()` architecture test and required behavioral tests running in CI?

## 18. Practice Exercise: Predicting How Spring Selects Beans

Suppose we have a ticketing application:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   └── internal/BookingService.java
├── payment/
│   ├── PaymentGateway.java
│   └── internal/HttpPaymentGateway.java
└── notification/
    └── internal/BookingConfirmedListener.java
```

`BookingService` injects the `PaymentGateway` interface from the `payment` module. The `BookingModuleTest` test is placed in package `com.example.ticket.booking`.

Two configurations in `src/test/java`:

```java
@TestConfiguration(proxyBeanMethods = false)
class ApprovePaymentTestConfiguration {
    @Bean
    PaymentGateway approvedPayment() {
        return request -> PaymentResult.approved();
    }
}

@TestConfiguration(proxyBeanMethods = false)
class RejectPaymentTestConfiguration {
    @Bean
    PaymentGateway rejectedPayment() {
        return request -> PaymentResult.declined();
    }
}
```

The snippets above are **illustrative configuration fragments**, assuming `PaymentGateway` is a functional interface with a single method taking `request` and returning `PaymentResult`, with two factory methods `approved()`/`declined()` defined by the application. In a real project, place the classes in proper packages and import `@TestConfiguration`, `@Bean`, `PaymentGateway`, and `PaymentResult` accordingly.

### Questions

1. If `BookingModuleTest` runs `STANDALONE` and `@Import(ApprovePaymentTestConfiguration.class)`, is the `HttpPaymentGateway` bean necessarily bootstrapped?
2. If another test class imports `RejectPaymentTestConfiguration`, what keeps the two scenarios from accidentally using each other's fixture?
3. If one test imports **both** configurations, what risk arises?
4. If the test switches to `DIRECT_DEPENDENCIES` and `payment` has a real bean, does `@Import(ApprovePaymentTestConfiguration.class)` automatically replace the real bean?
5. What does `@Primary` solve and **not** solve in the context of question 4?
6. When wanting to replace `HttpPaymentGateway` with a mock to verify calls, which mechanism should be considered?
7. If a fake has an `approved` field set to `false` by a previous test, why might a subsequent test be affected?
8. Does a test that only asserts `BookingConfirmed` was published prove that the `notification` module handled the event?
9. Why is `ApplicationModules.of(TicketApplication.class).verify()` still needed even when the module test boots successfully?
10. If the goal is to verify transactions and real HTTP communication, to what extent should `@Import` fakes be used and what tests should be added?

### Suggested Answers

1. **No.** `STANDALONE` only bootstraps `booking`; the test configuration supplies the `PaymentGateway` port without loading all of `payment`.
2. Different `@Import`s produce **different test context configurations**; it is not a single global fake mutating state.
3. There may be **two beans of type `PaymentGateway`**, making injection ambiguous or causing an error; import one appropriate configuration.
4. **No.** `@Import` adds a bean to the context; the real implementation may still exist.
5. `@Primary` selects the preferred candidate when injecting by type, but **does not remove or prevent initialization** of the remaining bean.
6. Modern Spring TestContext's `@MockitoBean`, with appropriate qualifier/name when multiple beans exist, or a bean replacement mechanism compatible with the project version.
7. Because a singleton fake can live in a cached context, state can be shared across test methods. Reset in `@BeforeEach` or use stateless fakes.
8. **No.** `PublishedEvents` in the publishing module verifies publication; the consumer needs its own event/integration test.
9. Runtime tests can pass with fixtures even when production code references internal APIs or creates cycles; `verify()` guards architectural boundaries.
10. Only fake ports **outside the verification scope**. To verify transactions, repositories, HTTP communication, and retries, add integration tests with a simulated system at the right level or a dedicated test environment.

### Extension Exercise

Practice three approaches for the same `booking` test:

1. `STANDALONE` + `@Import(ApprovePaymentTestConfiguration.class)`, testing the success flow.
2. `STANDALONE` + `@MockitoBean PaymentGateway`, stubbing a failure and verifying invocation count.
3. `DIRECT_DEPENDENCIES` without importing a fake, using the real `payment` implementation and an HTTP-level simulated payment server.

Explain **why the three tests provide different levels of assurance**, even though all three use `@ApplicationModuleTest`.

## 19. Pre-Merge Checklist for Alternative Configurations

- [ ] `@TestConfiguration` classes reside in the test source set, excluded from production artifacts.
- [ ] Top-level configurations are **explicitly** `@Import`ed in the tests that need them.
- [ ] It is clear whether the test runs in `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
- [ ] Each context contains the exact expected number of beans for the interface under test.
- [ ] `@Import` is not confused with a bean override mechanism.
- [ ] `@Primary` or `@Qualifier` is only used when keeping multiple beans is intentional.
- [ ] When a bean must be replaced, `@MockitoBean` or a version-compatible test override mechanism is chosen.
- [ ] Global bean-definition overriding is not enabled just to make tests pass.
- [ ] Fakes have no mutable state, or state is reset/isolated between tests.
- [ ] The core business service of the module under test is not mocked.
- [ ] Producer event tests keep the real publisher when checking `PublishedEvents`.
- [ ] Database/transaction tests do not fake repositories that need verification.
- [ ] `ApplicationModules.verify()` and required module/integration tests are run by CI.

**Key takeaway:** `@Import` is how you **bring a selected configuration into the exact Spring Test `ApplicationContext`**. It is very useful for supplying behaviorally alternative implementations when running `@ApplicationModuleTest` in `STANDALONE` mode, yet **it does not automatically replace an existing production bean**. To pick one bean among multiple candidates, use `@Primary`/`@Qualifier`; to override intentionally, use a compatible test bean override tool. Verify architecture with `ApplicationModules.verify()` independently of fakes, and use event/database/integration tests for runtime requirements.

## References

- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot API — TestConfiguration](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/context/TestConfiguration.html)
- [Spring Framework API — Import](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/annotation/Import.html)
- [Spring Framework Reference — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
