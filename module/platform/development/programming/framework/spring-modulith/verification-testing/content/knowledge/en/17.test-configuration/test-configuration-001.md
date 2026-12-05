# @TestConfiguration in Module Tests

When testing an application module with Spring Modulith, you should not always boot the entire application. For example, the `orders` module needs an inventory lookup port provided by the `inventory` module. To test order placement logic, we can **boot only `orders`** and provide a fake inventory implementation with deterministic behavior, solely for the test. Spring Boot provides `@TestConfiguration` to register such beans and customizations in the **test ApplicationContext**, pairing conveniently with Spring Modulith's `@ApplicationModuleTest`.

This is the first lesson in the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. It focuses on using `@TestConfiguration` with the right scope, distinguishing it from mocks and production configuration, relating it to `ApplicationModules.verify()`, event testing, databases, integration, and incorporating tests into CI quality gates.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain what `@TestConfiguration` is and why it fits **module integration tests**.
2. Distinguish nested test configurations inside a test class from top-level configurations imported via `@Import`.
3. Write `@Bean` definitions that stub dependency ports from other modules so `@ApplicationModuleTest` can run in `STANDALONE` mode.
4. Choose appropriately between `@TestConfiguration`, `@MockitoBean`, and expanding the module bootstrap scope.
5. Avoid duplicate bean name/type errors, test configuration leaking into production, and false-green tests.
6. Use `PublishedEvents` to verify events within a module without needing listeners in consuming modules.
7. Identify which parts require a real database, test fixtures, or Testcontainers instead of arbitrary stubs.
8. Combine structural tests (`ApplicationModules.verify()`) and behavioral tests in CI.

## 2. Three Different Scopes: Module, Bean, and Test

Suppose a retail application has the following structure:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── inventory/
    │   ├── StockLookup.java
    │   └── internal/
    │       └── DatabaseStockLookup.java
    ├── orders/
    │   ├── OrderOperations.java
    │   ├── OrderId.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── OrderPlaced.java
    │   └── internal/
    │       └── DefaultOrderOperations.java
    └── notifications/
        └── internal/
            └── OrderPlacedListener.java

src/test/java/
└── com/acme/shop/orders/
    ├── OrdersModuleTest.java
    ├── OrdersWithImportedConfigTest.java
    └── testsupport/
        └── OrderTestBeans.java
```

Under default module detection, `inventory`, `orders`, and `notifications` are three application modules. `DefaultOrderOperations` belongs to the `orders` module even though it resides under `orders.internal`. `StockLookup` belongs to the default API of `inventory` because it is placed in the base package.

In production code, the `orders` module requires the `StockLookup` contract. This creates an **`orders → inventory`** edge on the dependency graph. However, **to test the `orders` module in isolation**, we do not necessarily need to load `inventory`'s implementation and database.

```mermaid
flowchart LR
    subgraph PROD["Application Code"]
        O["orders<br/>DefaultOrderOperations"] -->|"StockLookup"| I["inventory<br/>DatabaseStockLookup"]
    end
    subgraph TEST["@ApplicationModuleTest: STANDALONE"]
        OT["orders<br/>DefaultOrderOperations"]
        FAKE["Fake StockLookup bean<br/>@TestConfiguration"]
        OT --> FAKE
    end
```

**The Java dependency graph does not change:** `orders` still depends on `inventory`'s interface. Only the **bean implementing the contract supplied into the test context** changes.

| Question | Mechanism that answers it |
| --- | --- |
| Which class belongs to which module? | `ApplicationModules`, module base package |
| Is `orders` allowed to use the `StockLookup` API? | `verify()`, public API, `allowedDependencies` |
| When running `orders` tests, where does the `StockLookup` bean come from? | `@TestConfiguration`, `@MockitoBean`, or bootstrapping additional modules |
| Did the test verify emitted events and persisted data properly? | `@ApplicationModuleTest` and appropriate event/DB tests |

## 3. What Does @TestConfiguration Actually Do?

`@TestConfiguration` belongs to **Spring Boot**, in the package:

```java
import org.springframework.boot.test.context.TestConfiguration;
```

It is a specialized form of `@Configuration` for tests: it holds `@Bean` definitions or `ApplicationContext` customizations needed by a test. Those beans are created when the **corresponding test context** starts; they are not treated as default production beans simply because tests use them.

Example of a small test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@TestConfiguration(proxyBeanMethods = false)
class FixedClockTestConfiguration {

    @Bean
    Clock clock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC
        );
    }
}
```

This is an example of a **bean with a deterministic value**. It is only useful if an application bean actually injects `Clock` and there is no other `Clock` bean causing a conflict. `proxyBeanMethods = false` is suitable when `@Bean` methods do not call each other to rely on proxy-enforced singleton semantics.

### How does @TestConfiguration differ from @Configuration?

| Criterion | `@Configuration` | `@TestConfiguration` |
| --- | --- | --- |
| Primary purpose | Application configuration | Supplementary configuration for tests |
| Discovered by default Spring Boot component scan | Can be discovered like regular configuration | Top-level test configuration is excluded from normal automatic scanning |
| Used inside a test class as a nested class | Can replace primary configuration discovery in test configuration search | Supplements the automatically discovered primary configuration |
| Used top-level from `src/test/java` | Risks leaking into multiple tests if scanned | Should be explicitly `@Import`ed in tests that need it |
| Automatically overrides a production bean with the same name? | Not by default | **Not by default** |

**Note:** `@TestConfiguration` is not a Spring Modulith annotation; it does not declare a new application module, does not modify `allowedDependencies`, and does not make an internal interface part of the public API.

## 4. Why Combine It with @ApplicationModuleTest?

`@ApplicationModuleTest` belongs to `org.springframework.modulith.test`. The test is placed in the package of the module to be tested (or one of its subpackages). Spring Modulith restricts bootstrapping along module boundaries instead of always loading every module in the application like a standard `@SpringBootTest`.

Three bootstrap modes:

| Mode | Bootstrapped modules | When to use |
| --- | --- | --- |
| `STANDALONE` (default) | Only the module containing the test | Isolate module logic; mock/stub external ports |
| `DIRECT_DEPENDENCIES` | The module under test and its **direct** dependency modules | Test collaboration with direct dependencies |
| `ALL_DEPENDENCIES` | The module under test and the entire dependency module tree | Test broader integration flows along the dependency graph |

Syntax example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithInventoryIntegrationTest {
    // The test must ensure dependent module beans/data are actually ready.
}
```

With `STANDALONE`, if `DefaultOrderOperations` injects `StockLookup` while the `inventory` module is not loaded, the context lacks a matching bean. `@TestConfiguration` is one option to **provide a fake bean matching the contract** without expanding the entire test scope.

### What stays the same when using a test stub?

- `orders` code still imports `inventory.StockLookup`: the **`orders → inventory`** dependency still exists during structural analysis.
- The `StockLookup` type must still be validly exposed by `inventory` in the architecture.
- `@TestConfiguration` does not mask a dependency cycle or illegal access to `inventory.internal`.
- The `verify()` test still needs to run, because a test stub can allow a context to start successfully even when **production code has invalid module relationships**.

## 5. Building a Minimal Business Example

To make the test meaningful, let's define the contracts and a real implementation in the `orders` module.

### 5.1. API of the inventory module

```java
// inventory/StockLookup.java
package com.acme.shop.inventory;

public interface StockLookup {
    boolean available(String sku, int quantity);
}
```

`StockLookup` is an interface in the base package of the `inventory` module, so it can serve as the default API for the `orders` module to use. The production implementation `DatabaseStockLookup` in `inventory.internal` will need a real repository, but **does not need to appear in `orders` tests in STANDALONE mode**.

### 5.2. Public API of orders

```java
// orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

### 5.3. Events belonging to the orders module

```java
// orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku) {
}
```

If the `notifications` module wants to listen to the event using the `OrderPlaced` type, expose the package via a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

A named interface resolves **cross-module Java type reference permissions**; it does not automatically register listeners or guarantee event delivery.

### 5.4. Internal implementation of orders

```java
// orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockLookup;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockLookup stock;
    private final ApplicationEventPublisher events;

    DefaultOrderOperations(
            StockLookup stock,
            ApplicationEventPublisher events
    ) {
        this.stock = stock;
        this.events = events;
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
        events.publishEvent(new OrderPlaced(id, sku));
        return id;
    }
}
```

The example intentionally omits transactions and the database to clarify test configuration. In a real system, order creation, data persistence, and event publication need to be verified with an appropriate transaction mechanism; data consistency should not be inferred from this illustrative method alone.

## 6. Approach 1 — Nested @TestConfiguration in the Module Test

Place the test in package `com.acme.shop.orders` belonging to the `orders` module. The test configuration is a **nested static class** inside the test itself:

```java
// src/test/java/com/acme/shop/orders/OrdersModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockLookup;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderOperations orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {

        @Bean
        StockLookup stockLookup() {
            // Always allows up to 3 units, no inventory database needed.
            return (sku, quantity) -> !sku.isBlank() && quantity <= 3;
        }
    }

    @Test
    void placesOrderWhenEnoughStock(PublishedEvents publishedEvents) {
        OrderId id = orders.place("SKU-1", 2);

        assertThat(id).isNotNull();
        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-1", 7));
    }
}
```

### Step-by-step explanation

1. `@ApplicationModuleTest` bootstraps the module containing `OrdersModuleTest`'s package, namely `orders`.
2. The default `STANDALONE` mode does not require the `inventory` module to be present in the test context.
3. `static class TestBeans` is annotated with `@TestConfiguration`; Spring Boot detects it as **supplementary configuration** for the test class.
4. The `@Bean StockLookup stockLookup()` method creates a predictable interface implementation.
5. Spring injects this bean into `DefaultOrderOperations` so the `orders` module can start.
6. The test invokes the **real service** of `orders`, without mocking `OrderOperations`.
7. `PublishedEvents` verifies the event published by the module; no real `notifications` listener is needed.

**Expected outcome:** `place("SKU-1", 2)` is accepted and publishes exactly one matching `OrderPlaced`, while `place("SKU-1", 7)` throws an insufficient stock exception.

Note: `PublishedEvents` is supported by Spring Modulith inside `@ApplicationModuleTest`. In a standard Spring Boot test without the corresponding integration, you cannot assume this parameter will always be resolved by default.

### Advantages and limitations of nested configuration

**Advantages:** the fake bean sits right next to the scenario, making it easy to understand and unlikely to leak into other tests. The test can be read without hunting for an external fixture class.

**Limitations:** if multiple tests need the same complex fixture, duplicating nested classes becomes hard to maintain. In that case, you can switch to a **top-level `@TestConfiguration`** and import it intentionally.

## 7. Approach 2 — Top-level @TestConfiguration + @Import

When multiple tests need to share the same fake, define it in `src/test/java` as a standalone class:

```java
// src/test/java/com/acme/shop/orders/testsupport/OrderTestBeans.java
package com.acme.shop.orders.testsupport;

import com.acme.shop.inventory.StockLookup;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class OrderTestBeans {

    @Bean
    StockLookup stockLookup() {
        return (sku, quantity) -> quantity > 0 && quantity <= 3;
    }
}
```

Import it **explicitly** in the tests that need it:

```java
// src/test/java/com/acme/shop/orders/OrdersWithImportedConfigTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.testsupport.OrderTestBeans;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@ApplicationModuleTest
@Import(OrderTestBeans.class)
class OrdersWithImportedConfigTest {

    @Autowired
    OrderOperations orders;

    @Test
    void createsAnOrderWithImportedTestBean() {
        assertNotNull(orders.place("SKU-2", 1));
    }
}
```

**Why is `@Import` required?** By Spring Boot's design, top-level `@TestConfiguration` classes are excluded from normal automatic component scanning so that a fixture meant for test A does not accidentally show up in test B. `@Import(OrderTestBeans.class)` explicitly declares which test uses that configuration.

**The two approaches in sections 6 and 7 are alternatives.** You should not simultaneously import `OrderTestBeans` and keep a nested `TestBeans` that both provide `StockLookup` in the same test, unless qualifiers or precedence have been explicitly configured.

## 8. When to Use @MockitoBean Instead of @TestConfiguration?

`@TestConfiguration` fits when you want **a fake with consistent rules** or a group of helper beans for testing. If you only need to stub a few return values and verify calls on a dependency, `@MockitoBean` is usually more concise.

Example using the same `orders` module **without nested `@TestConfiguration` and without importing a fixture**:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersWithMockDependencyTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockLookup stock;

    @Test
    void callsInventoryContract() {
        when(stock.available("SKU-3", 2)).thenReturn(true);

        assertNotNull(orders.place("SKU-3", 2));

        verify(stock).available("SKU-3", 2);
    }
}
```

In modern Spring Framework/Boot versions, `@MockitoBean` can **replace an existing bean or create a mock bean when none exists yet** in the test context. This is a dedicated bean-override mechanism, different from defining an additional `@Bean` via `@TestConfiguration`. For projects on older Spring Boot/Spring Modulith versions, the mocking API may differ; check the version in use.

| Need | Typically sensible choice |
| --- | --- |
| A small fake with consistent behavior across multiple scenarios | `@TestConfiguration` + `@Bean` |
| Stubbing a few return values and verifying method calls | `@MockitoBean` |
| Running real logic of a dependent module | `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` |
| Testing a multi-module dependency chain | `ALL_DEPENDENCIES` or a broader integration test |
| Replacing a specific bean in a context that already has the real bean | `@MockitoBean` or an explicit override strategy |
| Providing helpers, clocks, serializers, fake publishers, or in-memory adapters | `@TestConfiguration` |

**Principle:** stub/mock the **outbound ports** of the `orders` module rather than mocking `OrderOperations` itself. If you mock the entire service under test, the test only verifies mock configuration rather than checking the real behavior of the module.

## 9. Critical Pitfall: @TestConfiguration Does Not Automatically Override Real Beans

Consider a test running in `DIRECT_DEPENDENCIES` mode, which may load both `orders` and `inventory`. The context may then contain:

- The production bean `DatabaseStockLookup` implementing `StockLookup`.
- The test bean `stockLookup()` also implementing `StockLookup`.

Spring needs to know which bean to inject. If there are multiple beans of the same type without disambiguation, the context may fail with **NoUniqueBeanDefinitionException**. If the test bean tries to use the same name as the real bean, Spring Boot typically **does not allow bean definition overriding by default**.

### Appropriate ways to handle this

1. **Prefer STANDALONE** when you need to stub dependencies located in other modules; in that case, production beans from external modules are not bootstrapped.
2. **Use `@MockitoBean`** if the real goal is to replace an existing bean and verify interactions.
3. **Use `@Primary` or `@Qualifier`** when you intentionally want multiple beans to coexist and need to select a specific one.
4. **Do not enable `spring.main.allow-bean-definition-overriding=true` just to hide a configuration error** when a clearer and safer approach exists.

`@Primary` example:

```java
@TestConfiguration(proxyBeanMethods = false)
class PreferredTestClock {

    @Bean
    @org.springframework.context.annotation.Primary
    java.time.Clock testClock() {
        return java.time.Clock.fixed(
                java.time.Instant.parse("2026-01-01T00:00:00Z"),
                java.time.ZoneOffset.UTC
        );
    }
}
```

This snippet only illustrates how to select a preferred `Clock` bean when multiple beans of the same type exist. `@Primary` **does not remove the real bean** and does not prevent the production bean from being created. When incorporating it into an actual test, register the configuration via a nested `@TestConfiguration` or `@Import`, and ensure the service under test actually injects `Clock`.

## 10. @TestConfiguration and Event Testing

The `orders` module publishes `OrderPlaced`. With the default `@ApplicationModuleTest`, we can verify publication using `PublishedEvents` as in section 6, without loading `notifications`.

```mermaid
flowchart LR
    TEST["OrdersModuleTest"]
    STUB["Fake StockLookup<br/>@TestConfiguration"]
    O["Real DefaultOrderOperations"]
    E["Spring ApplicationEventPublisher"]
    CAP["PublishedEvents<br/>in module test"]
    TEST --> O
    O --> STUB
    O --> E --> CAP
```

This model separates two contracts:

1. **Publishing module contract:** when an order is placed successfully, `orders` publishes `OrderPlaced` with the appropriate `orderId`.
2. **Consuming module contract:** when the event occurs, `notifications` handles the notification per business requirements.

`@TestConfiguration` in `orders` should only provide minimal dependencies such as `StockLookup`. **Do not replace `ApplicationEventPublisher` itself with a fake** in tests aimed at checking `PublishedEvents`, as doing so can break the event pipeline that the test needs to observe.

### Testing listeners in other modules

Separate tests for `notifications` can use `@ApplicationModuleTest` and, when asynchronous or transactional handling is involved, use Spring Modulith's `Scenario` utilities. When testing a consumer, decide whether to load the real producer or explicitly publish a test event according to the exposed API.

**Distinction:**

| What needs to be verified | Appropriate test |
| --- | --- |
| Does `orders` publish `OrderPlaced`? | `@ApplicationModuleTest` in `orders` with `PublishedEvents` |
| Does `notifications` handle the event properly? | Module test for `notifications` with `Scenario` or appropriate event triggers |
| Do publication, consumption, transactions, and retries all work together? | Multi-module integration test with real data and retry policies |

An event test only measures **whether the event was published**; it does not automatically guarantee that a listener in another module executed successfully.

## 11. @TestConfiguration and Database Testing

The database is one of the easiest places to create false-green tests if fake beans are misused.

For example, suppose the `orders` module has `OrderRepository` in `orders.internal.persistence`. If the goal is solely to verify the service's **business rules**, an in-memory repository from `@TestConfiguration` can be useful. However, if the goal is to verify **JPA mappings, transactions, unique constraints, locking, or migrations**, replacing the real repository with a fake skips the very aspects that need testing.

| Goal | Recommendation |
| --- | --- |
| Service logic independent of persistence | Fake repository/in-memory adapter in `@TestConfiguration`, if the contract allows |
| JPA entity mappings and SQL queries | Real repository, appropriate test database |
| Behavior matching the production database | Testcontainers with the matching database engine |
| Transactions and post-commit event handling | Integration test with real transactions, observing committed results |
| Testing `orders` in isolation while needing stock from `inventory` | Stub `StockLookup`; keep `orders`'s real repository if order data needs verification |

### Caution with rollbacks in tests

If `@Transactional` is used on a test method, data changes may be rolled back at the end of the test. This is very useful for data isolation, but it can prevent event listeners configured to run **after commit** from firing as they would in production. Do not conclude that an after-commit listener is broken if the test has not actually committed a transaction.

`@TestConfiguration` only customizes **beans and context configuration**; it does not automatically solve rollback, isolation, migration, or event publication registry concerns. Those tests must be designed separately.

## 12. Keeping Test Fixtures in the Proper Scope

### Why should fixtures live in src/test/java?

A `@TestConfiguration` used for JUnit should normally live at:

```text
src/test/java/com/acme/shop/orders/testsupport/OrderTestBeans.java
```

and only be selected in tests that need it via `@Import` (or as a nested configuration of the test). Do not place a fake that answers "always in stock" inside `src/main/java` just to let tests boot: it risks entering runtime or being autowired in production environments.

Although top-level `@TestConfiguration` is excluded from Spring Boot's default component scan, overly broad manual scanning configurations can alter default filters. Therefore, **separate test sources + explicit imports** remains the easiest rule to control.

### Context caching and sharing fixtures

Spring Test caches the `ApplicationContext` keyed by test configuration. Two test classes using different configurations (different nested `@TestConfiguration`, different `@Import`, different mock beans, or different properties) can produce two cache keys and force the context to restart.

Do not lump every fake for the entire application into one giant configuration just for reuse, as this easily leads to:

- Creating extraneous beans outside the target module test's scope.
- Hiding a cross-module dependency that ought to be mocked or explicitly declared.
- Increasing bootstrap overhead and making it hard to trace why one test has a bean and another does not.

Prefer small, clearly named fixtures, and reuse them only when they truly share the same scope. If a test mutates singleton state in the context, reset state between tests or handle caching deliberately; never let execution order dictate results.

## 13. @TestConfiguration Does Not Replace Architectural Verification

Consider a bug: `DefaultOrderOperations` imports `com.acme.shop.inventory.internal.InventoryRepository`, assuming the interface is declared `public` in Java. A fake `InventoryRepository` bean supplied via `@TestConfiguration` might allow the test context to boot, yet **production code is still referencing an internal type of another module**.

That is why there should be a JUnit test **independent of test context fixtures**:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void modulesRespectArchitecturalBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In the default closed module model, `verify()` checks these categories of issues:

- **Cyclic dependencies** between application modules.
- **Access to internal types** of target modules.
- **Dependencies outside declared `allowedDependencies`**.

It does not execute business logic to know whether a service published the right event, DB mappings work, or test stubs reflect real business rules. Conversely, `@ApplicationModuleTest` can pass with fixtures without proving every Java dependency in the application matches the design.

### Limitations within module tests

`@ApplicationModuleTest` supports automatic structural verification depending on the Spring Modulith version; however, a dedicated `ApplicationModules.of(...).verify()` test remains useful to ensure **the entire model** is included in the quality gate, even when some modules lack dedicated integration tests.

If you want to safeguard the **expected set of modules**, add assertions checking `getModuleByName(...)`. Merely calling `verify()` on a model missing modules due to a misconfigured root package can give an incomplete sense of security.

## 14. Common Errors and How to Fix Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `StockLookup` | `STANDALONE` did not load `inventory` and the test provided no stub/mock | Add nested `@TestConfiguration`, `@Import`, or `@MockitoBean` |
| Declared top-level `@TestConfiguration` but the bean is missing | The class is not automatically scanned by default | Add `@Import(TestBeans.class)` |
| Two `StockLookup` beans of the same type | Both real `inventory` and a fake are loaded | Choose `STANDALONE`, `@MockitoBean`, or explicit qualifiers |
| Duplicate bean name cannot be registered | Attempting to override a bean definition with a new `@Bean` | Avoid implicit bean overriding; use an override mechanism or adjust the test model |
| Event test does not observe `OrderPlaced` | Fake publisher, service did not run, or event was not emitted | Keep the real publisher, invoke the use case, and check `PublishedEvents` |
| Test passes locally but fails in CI due to database | Fixture lacks matching DB or differs in transaction behavior | Configure test DB/Testcontainers and seed data |
| Test bean unexpectedly appears in another test | Fixture is too broad or unintentionally shared via import | Narrow `@Import` and configuration scope |
| Test context starts but `verify()` fails | Production code depends on an internal type or introduces a cycle | Fix module boundaries; do not merely add a fake bean |
| Tests run unusually slow | Too many `ApplicationContext` variants or overly broad bootstrap | Keep fixtures small, consider caching and scope |

### Diagnostic workflow when a module test fails to start

1. Check whether the test class resides in the package of the **module you want to test**.
2. Check whether `@ApplicationModuleTest` is using `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
3. Read the first missing or duplicate bean error and identify the **module owning the interface**.
4. Decide whether to **stub**, **mock**, or load the **real dependency module**.
5. If using a top-level `@TestConfiguration`, check `@Import` and its path under `src/test/java`.
6. Re-run the test and verify **behavior**, not just that the context loads.
7. Run `ApplicationModules.verify()` to rule out architectural violations.

## 15. Integrating Test Configuration into CI Quality Gates

A pipeline should include both **structural verification** and **module/integration tests**:

```mermaid
flowchart TD
    A["Pull request"] --> B["Compile + run JUnit"]
    B --> C{"ArchitectureVerificationTest passes?"}
    C -->|"No"| X["Block merge: fix module boundaries"]
    C -->|"Yes"| D["OrdersModuleTest<br/>@TestConfiguration + behavior tests"]
    D --> E{"Module tests pass?"}
    E -->|"No"| Y["Block merge: fix bean/logic/events"]
    E -->|"Yes"| F["Required DB/event/integration tests"]
    F --> G{"Quality gate passes?"}
    G -->|"No"| Z["Block merge: fix regressions"]
    G -->|"Yes"| H["Allow merge per workflow"]
```

Example execution in a project with a complete build configuration:

```bash
# Maven Wrapper:
./mvnw test

# Or Gradle Wrapper:
./gradlew test
```

These commands are illustrative only; if a project places integration tests in a separate task, the pipeline must run those tasks. Ensure test dependencies include **Spring Boot test**, **JUnit**, and the **Spring Modulith test starter** matching the version in use.

Example Maven dependency for Spring Modulith test:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The Spring Modulith version should be managed consistently with Spring Boot through the project's BOM/dependency management. **This documentation step does not execute builds or integration tests**; the goal here is to describe how to organize and test.

## 16. Practice Exercise: Choosing the Right Way to Supply Beans for a Module Test

Given the application:

```text
com.example.booking
├── BookingApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── events/BookingConfirmed.java
│   └── internal/DefaultBookingOperations.java
├── payment/
│   ├── PaymentGateway.java
│   └── internal/RealPaymentGateway.java
└── notifications/
    └── internal/BookingConfirmedListener.java
```

Assume:

- `DefaultBookingOperations` in the `booking` module injects the `payment.PaymentGateway` interface.
- The test needs to verify that on successful payment, `booking` publishes `BookingConfirmed`.
- `payment.internal.RealPaymentGateway` calls the real payment system.
- `@ApplicationModuleTest` is placed in the `com.example.booking.booking` package and runs in the default `STANDALONE` mode.

**Questions**

1. Why might the test fail on startup even though the production application has `RealPaymentGateway`?
2. How can a nested `@TestConfiguration` solve this?
3. If `PaymentGateway` only needs to return success/failure per test, which annotation should be considered?
4. Why might placing a fake configuration at top-level `src/test/java` without `@Import` have no effect?
5. If `DIRECT_DEPENDENCIES` is chosen, what issue could importing an extra fake `PaymentGateway` cause?
6. Does `@TestConfiguration` eliminate the `booking → payment` dependency edge?
7. Does a `PublishedEvents` test in `booking` prove that `notifications` sent the notification successfully?
8. What types of tests does a minimal quality gate require?

### Suggested Answers

1. `STANDALONE` only loads the `booking` module, whereas the production `PaymentGateway` bean resides in the `payment` module which has not been bootstrapped.
2. Use a nested static `@TestConfiguration` to declare a fake `@Bean PaymentGateway` with simulated payment behavior and predictable results.
3. Use `@MockitoBean` if you only need to stub values and verify calls. If the fake has shared business state across cases, `@TestConfiguration` may be more appropriate.
4. Spring Boot excludes top-level `@TestConfiguration` from normal automatic component scanning; it must be explicitly imported to take effect.
5. The context may already contain `RealPaymentGateway`; adding a fake creates two beans of the same type or a name conflict. You should narrow the test scope or use an explicit bean override mechanism.
6. **No.** `booking` code still references the `payment.PaymentGateway` type; the fake only changes how the bean is supplied in the test context.
7. **No.** It confirms the event was published; consumer handling and transactions require separate tests.
8. An `ApplicationModules.verify()` test, module tests for `booking` with intentional fakes/mocks, and any necessary event/DB integration tests.

### Extension Exercise

Write two `BookingModuleTest` classes using the same `PaymentGateway` interface: one using a nested `@TestConfiguration` with a fixed fake, and the other using `@MockitoBean` to simulate a gateway failure. Compare readability, reusability, state reset, and conditions that could cause bean conflicts.

## 17. Pre-Merge Checklist for Tests with @TestConfiguration

- [ ] The test class is in the exact module package targeted by `@ApplicationModuleTest`.
- [ ] The bootstrap scope is explicitly decided: `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
- [ ] `@TestConfiguration` provides only the dependencies/fixtures needed for the test.
- [ ] Nested configurations are `static`; top-level configurations are `@Import`ed where needed.
- [ ] Test fixtures live in `src/test/java`, not in production runtime artifacts.
- [ ] No beans of the same type/name cause conflicts or unintended overrides.
- [ ] Stubs/mocks do not replace the core logic of the module under test.
- [ ] Event tests retain the real publisher when verifying `PublishedEvents`.
- [ ] Database/transaction tests use an appropriate backend rather than faking components that must be verified for real.
- [ ] `ApplicationModules.of(...).verify()` runs in CI alongside behavioral tests.
- [ ] Tests check business assertions and failure cases, not just context loading.
- [ ] Spring Boot/Spring Modulith/Mockito imports are compatible with the project version.

**Key takeaway:** `@TestConfiguration` is a Spring Boot tool for **adding test-specific beans**, especially useful when `@ApplicationModuleTest` isolates a module and needs to supply fakes for dependency ports pointing to other modules. It **does not alter production architecture**, does not automatically override real beans, and does not replace `ApplicationModules.verify()`. Choose small fixtures with clear scope, and combine event, database, and integration testing to preserve module boundaries while preventing behavioral regressions.

## References

- [Spring Boot Reference — Testing Spring Boot Applications, Test Configuration](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot API — TestConfiguration](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/context/TestConfiguration.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
