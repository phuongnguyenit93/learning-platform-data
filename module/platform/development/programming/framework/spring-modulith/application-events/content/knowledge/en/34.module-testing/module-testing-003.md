# Module bootstrapping

A Spring Modulith application can contain many modules running inside a single Spring Boot application. If every test boots the full application context, each test has to load many beans, configurations, and dependencies unrelated to the behavior under test. Tests run slower, failures become harder to isolate, and tests can accidentally depend on another module's internal implementation.

Spring Modulith provides `@ApplicationModuleTest` to bootstrap an application context focused on the module under test. This annotation enables testing a module in a real Spring environment while controlling which dependent modules are included in the context. By selecting a bootstrap mode, you can test a module in isolation, integrate with direct dependencies, or expand to all transitive dependencies.

Within `SPRING_MODULITH_APPLICATION_EVENTS`, module bootstrapping is especially useful when testing producers, listeners, and application event flows. You can initialize the module owning the event together with the required modules, verify beans and transactional listeners, and use test doubles for dependencies outside the test scope.

## Objectives

After this lesson, you will be able to:

- Explain why you should bootstrap a single module instead of always starting the entire application.
- Use `@ApplicationModuleTest` to create a module-scoped test context.
- Choose `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` based on the goal.
- Place test classes in the right package so Spring Modulith identifies the module under test.
- Replace external dependencies with test doubles in standalone mode.
- Verify producer, listener, and application event behavior inside the module context.
- Distinguish module integration tests from dependency structure verification.
- Keep contexts lean, reusable, and reasonable in startup time.

## 1. What is module bootstrapping?

Module bootstrapping means initializing a Spring application context whose component scope is limited to the module under test and selected dependencies. Instead of scanning every module in the application, Spring Modulith identifies the module containing the test class and configures the context according to the bootstrap mode.

For example, an application has modules `orders`, `inventory`, `payments`, and `notifications`. The `orders` module directly depends on `inventory` and `payments`; `payments` in turn depends on `customers`. A test for the `orders` module can choose to:

- Bootstrap only `orders`, replacing dependencies with test doubles.
- Bootstrap `orders` together with `inventory` and `payments` to test direct integration.
- Bootstrap `orders` and all transitive dependencies, including `customers`.

A larger context scope brings the test closer to a real integration environment, but startup time and the number of components that can affect the test also increase. A smaller scope makes failure causes clearer and encourages modules to expose clear APIs for other modules to depend on.

```mermaid
flowchart TD
    A[orders module under test] --> B{Bootstrap mode}
    B --> C[STANDALONE]
    B --> D[DIRECT_DEPENDENCIES]
    B --> E[ALL_DEPENDENCIES]
    C --> F[orders]
    D --> G[orders + inventory + payments]
    E --> H[orders + inventory + payments + customers]
```

This diagram only illustrates a sample dependency graph. Which modules are actually included in the context depends on the module relationships Spring Modulith detects in your application.

## 2. Organizing test classes by module package

Spring Modulith needs to identify the module a test intends to bootstrap. The simplest approach is placing the test class in the module's root package or a subpackage belonging to that module.

Example application structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── Order.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   └── InventoryManagement.java
├── payments
│   └── PaymentManagement.java
└── customers
    └── CustomerDirectory.java
```

Tests for the `orders` module should live in `com.example.shop.orders` or an appropriate subpackage:

```text
src/test/java
└── com/example/shop/orders
    ├── OrderManagementTests.java
    └── OrderEventListenerTests.java
```

When the test class resides in the right package, `@ApplicationModuleTest` can infer the module from the test's package. Placing tests in the root package or a shared package that does not represent a module can prevent module resolution from working as intended. Organize test packages to mirror the production module structure so tests read as part of that module.

The test class does not need to call internal implementations directly. Prefer interacting through the public API the module exposes, such as `OrderManagement`, to test behavior across the module boundary.

## 3. Bootstrapping a module with `@ApplicationModuleTest`

Minimal example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderModuleBootstrapTests {

    @Autowired
    OrderManagement orders;

    @Test
    void bootstrapsOrderModule() {
        assertThat(orders).isNotNull();
    }
}
```

`@ApplicationModuleTest` creates a test context scoped to the module containing the test class. The test can inject module beans, use repositories, or invoke module APIs to verify behavior. This annotation integrates with Spring Test and JUnit Jupiter; tests still use standard annotations and tools like `@Test`, `@Autowired`, and AssertJ.

By default, the bootstrap mode is `DIRECT_DEPENDENCIES`: the module under test along with the modules it directly depends on are included in the context. You can explicitly declare the mode in the annotation so readers know what scope the test covers.

Do not default to `@SpringBootTest` instead of `@ApplicationModuleTest` when the goal is to isolate a module. `@SpringBootTest` remains useful for full-application smoke tests or verifying final integrated configuration; the two test types answer different questions.

## 4. The three bootstrap modes

`@ApplicationModuleTest` offers three main modes:

| Mode | Bootstrap scope | Best suited for |
|---|---|---|
| `STANDALONE` | Only the module under test | Testing a module independently, replacing dependencies with test doubles |
| `DIRECT_DEPENDENCIES` | The module under test and its direct dependencies | Testing integration between a module and the modules it uses directly |
| `ALL_DEPENDENCIES` | The module under test and all transitive dependencies | Testing a flow that requires multiple layers of real modules |

### STANDALONE

Choose `STANDALONE` when testing a module's logic and configuration without bootstrapping dependent modules. Out-of-module collaborators need to be supplied via mocks, stubs, or test configurations.

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.STANDALONE
)
class OrderModuleStandaloneTests {
    // Bootstrap only the orders module.
}
```

This mode is useful for checking that a module can start using public dependency contracts and test doubles. If a module has too many dependencies that must be mocked, it may indicate overly broad module coupling or a test covering too many responsibilities at once.

### DIRECT_DEPENDENCIES

Choose `DIRECT_DEPENDENCIES` when testing interactions between the current module and the modules it directly depends on. This is the default option for `@ApplicationModuleTest`.

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderModuleIntegrationTests {
    // Bootstrap orders and the modules it directly depends on.
}
```

This mode usually balances isolation and realism. For instance, an `orders` test can use the real implementations of `inventory` and `payments`, while modules that are only transitive dependencies of those modules do not automatically expand the entire context.

### ALL_DEPENDENCIES

Choose `ALL_DEPENDENCIES` when the behavior under test depends on multiple layers of modules and replacing dependencies with mocks would undermine the point of the test.

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.ALL_DEPENDENCIES
)
class OrderWorkflowIntegrationTests {
    // Bootstrap orders and all transitive dependencies.
}
```

This mode can grow the context significantly. Use it only when dependent modules must participate together in the scenario and no cleaner isolation exists. If every test requires `ALL_DEPENDENCIES`, revisit module boundaries and dependency structure.

## 5. Using test doubles in standalone mode

When a module is bootstrapped standalone, dependent beans from other modules are not in the context. You can replace them with mocks to focus on testing the module under consideration.

For example, the `orders` module calls the public API of `Pricing`:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.STANDALONE
)
class OrderPricingTests {

    @Autowired
    OrderManagement orders;

    @MockitoBean
    Pricing pricing;

    @Test
    void usesPricingModuleContract() {
        when(pricing.quoteFor("SKU-42", 2))
            .thenReturn(new PriceQuote("SKU-42", 2, 250_000));

        var order = orders.create(new CreateOrderCommand("SKU-42", 2));

        assertThat(order.totalAmount()).isEqualTo(250_000);
    }
}
```

`Pricing`, `PriceQuote`, `CreateOrderCommand`, and `OrderManagement` are illustrative application types. `@MockitoBean` belongs to modern Spring Test (Spring Framework 6.2 and later). For projects on older Spring Boot versions, `@MockBean` from Spring Boot Test can be used according to your version. Pick the annotation matching the dependencies in your project.

Mocks should represent the public contract the module depends on. Avoid mocking internal implementation classes of another module; doing so ties tests to implementation details and undermines module boundaries.

## 6. Bootstrapping real dependencies for integration tests

If the goal is to test how two modules collaborate, bootstrap the real dependent module instead of mocking its API. For example, the `orders` module calls the `inventory` module to reserve stock; a test in `DIRECT_DEPENDENCIES` mode can run both modules in the same application context.

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderInventoryIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    InventoryManagement inventory;

    @Test
    void reservesInventoryWhenOrderIsCreated() {
        var order = orders.create(new CreateOrderCommand("SKU-42", 2));

        assertThat(inventory.reservationFor(order.id())).isPresent();
    }
}
```

This example assumes `orders` has a direct dependency on `inventory`'s public API. If that relationship does not exist in the module graph, `DIRECT_DEPENDENCIES` will not automatically pull `inventory` in just because the test injects its bean. Choose the mode or extra configuration according to actual dependencies, while checking whether the module under test is actually allowed to depend on the other module.

When a test requires multiple layers of real modules, `ALL_DEPENDENCIES` expands the context across the dependency closure. Still, if a transitive dependency is only needed for one small behavior, mocking that contract can make the test faster and more focused.

## 7. Bootstrapping modules with application events

A module can publish events and have internal listeners. `@ApplicationModuleTest` boots the beans within the module to test publishing and event handling inside the scoped application context.

Example service publishing an event after creating an order:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderManagement(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    Order create(CreateOrderCommand command) {
        var order = orders.save(Order.create(command));
        events.publishEvent(new OrderCreated(order.id()));
        return order;
    }
}
```

The test can bootstrap the `orders` module, call its public API, and verify state updated by a listener belonging to that module. If the listener uses `@ApplicationModuleListener`, it runs asynchronously and after commit; the test must wait for the completion condition rather than assuming the listener ran immediately when the publish method returned.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventBootstrapTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    OrderProjectionRepository projections;

    @Test
    void updatesProjectionAfterOrderCreated() {
        var order = orders.create(new CreateOrderCommand("SKU-42", 1));

        org.awaitility.Awaitility.await()
            .atMost(java.time.Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(projections.findByOrderId(order.id())).isPresent()
            );
    }
}
```

This snippet illustrates a listener updating a projection in the same module. The test must have transactions and configuration aligned with how the listener is declared. Do not wrap the test method in an enclosing transaction if doing so prevents `AFTER_COMMIT` events from firing until after assertions finish. For asynchronous listeners, use Awaitility or conditional waiting to avoid race conditions.

If the listener lives in another module, select a bootstrap mode that includes that module, or test producer and consumer in two separate module tests. Do not expand the context just so a simple test can check whether a producer emitted the right event; a test listener or publisher spy in a smaller scope can handle that.

## 8. Distinguishing bootstrap tests from module structure verification

`@ApplicationModuleTest` verifies a module's runtime behavior in a Spring context. It does not replace architecture testing with `ApplicationModules` to validate dependencies between modules.

Example structure verification test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The two test types answer different questions:

| Test type | Primary question |
|---|---|
| `@ApplicationModuleTest` | Does the module boot and behave properly within the chosen context scope? |
| `ApplicationModules.verify()` | Do module dependencies and boundaries obey architectural rules? |
| `@SpringBootTest` | Do the entire application context and integrated configuration start properly? |

A module can pass bootstrap tests while still violating dependency rules if architecture verification is never run. Conversely, valid module structure does not prove beans, repositories, transactions, or listeners work properly. Maintain complementary test layers for each objective.

## 9. Additional configuration for the test context

Some modules require beans used only in tests, such as a fixed clock, stub gateway, or configuration data. You can declare a `@TestConfiguration` and import it into the test class:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration
class OrderModuleTestConfiguration {

    @Bean
    FixedClock fixedClock() {
        return new FixedClock("2026-11-25T10:00:00Z");
    }
}
```

Then import the test configuration as supported by Spring Test:

```java
import org.springframework.context.annotation.Import;

@ApplicationModuleTest
@Import(OrderModuleTestConfiguration.class)
class OrderModuleWithFixedClockTests {
    // Tests using the fixed clock.
}
```

Test configuration should stay small and provide only the components needed for testing. Do not put substitute business implementations into test configuration if the goal is to test the module's real implementation. For infrastructure such as databases or brokers, pick embedded services or Testcontainers when the test truly needs to verify integration with that infrastructure.

## 10. Choosing a bootstrap mode by test question

Start from the question the test needs to answer, then pick the context scope:

| Question | Appropriate mode or approach |
|---|---|
| Does module logic work with mocked dependency contracts? | `STANDALONE` with test doubles |
| Does the module collaborate properly with direct dependency APIs? | `DIRECT_DEPENDENCIES` |
| Does a flow requiring multiple layers of real dependencies work? | `ALL_DEPENDENCIES` |
| Does the entire application configuration boot? | `@SpringBootTest` |
| Do dependencies violate module boundaries? | `ApplicationModules.verify()` |

Do not pick `ALL_DEPENDENCIES` merely because a test fails to start in `STANDALONE`. First identify which bean is missing and whether it is a valid dependency of the module. If it is indeed a direct dependency, `DIRECT_DEPENDENCIES` may be appropriate. If the test needs a module outside the dependency graph, revisit the design or use intentional extra configuration; avoid accidentally widening the context to mask an invalid dependency relationship.

## 11. Reusing contexts and keeping tests fast

Spring Test can cache application contexts across tests when configurations match. Tests sharing the same module, bootstrap mode, and configuration set can reuse a context, cutting down startup time.

Differences such as bootstrap mode, test configurations, mock beans, or environment properties alter the context cache key and trigger a new context. If every test class configures a different set of beans, the suite may spin up many nearly identical contexts.

To keep the test suite efficient:

- Group tests that share the same bootstrap mode and base configuration logically.
- Use `ALL_DEPENDENCIES` only for scenarios that truly require transitive dependencies.
- Avoid creating separate test configurations when a shared, safe configuration works.
- Do not share mutable test data across tests just because the context is cached.
- Clean up database data or use appropriate transactions/test fixtures.
- Set timeouts for asynchronous listeners and external dependencies.
- Keep tests independent of execution order or state left by previous tests.

Context caching is a test framework performance optimization, not a place to store business state. Each test must still prepare its own input data and verify outcomes independently.

## 12. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Placing test class outside module package | Fails to resolve the module to bootstrap | Place test inside the module package or a subpackage |
| Always using `@SpringBootTest` | Large context, slow tests, hard to isolate | Use `@ApplicationModuleTest` for module-scoped tests |
| Always choosing `ALL_DEPENDENCIES` | Tests depend on many modules and failure causes are obscured | Choose the smallest mode that answers the question |
| Using `STANDALONE` without supplying dependencies | Context fails to start due to missing beans | Add test doubles or select a mode with real dependencies |
| Mocking another module's internal implementation | Tests get locked to implementation details | Mock public APIs or bootstrap the real module |
| Assuming bootstrap tests verify architecture | Invalid dependencies can still exist | Run `ApplicationModules.verify()` separately |
| Asserting immediately after publishing an async event | Flaky tests because the listener hasn't finished | Wait on conditions using Awaitility and a timeout |
| Testing `AFTER_COMMIT` inside an uncommitted transaction | Listener is not triggered as expected | Design transaction boundaries appropriately for the test |
| Contexts with many slightly different configurations | Suite repeatedly starts new contexts | Standardize bootstrap modes and test configurations |

## 13. Workflow for bootstrapping a module

```mermaid
flowchart TD
    A[Select module under test] --> B[Place test class in module package]
    B --> C[Identify dependencies that must participate]
    C --> D{Need real dependencies?}
    D -->|No| E[STANDALONE and test doubles]
    D -->|Direct dependencies only| F[DIRECT_DEPENDENCIES]
    D -->|Transitive dependencies needed| G[ALL_DEPENDENCIES]
    E --> H[Spring Modulith bootstraps context]
    F --> H
    G --> H
    H --> I[Inject module API and execute scenario]
    I --> J[Wait for async listeners if any]
    J --> K[Assert behavior and state]
    K --> L[Verify architecture separately with ApplicationModules.verify]
```

Module bootstrapping keeps testing focused on module boundaries and behavior. Place test classes in the right package, choose the smallest suitable bootstrap mode, use test doubles for external dependencies when appropriate, and bootstrap real modules when verifying integration. For application events, account for `AFTER_COMMIT` transactions, asynchronous listeners, and the Event Publication Registry so assertions reflect the actual processing time. Combine bootstrap tests with architecture verification and a few full-application smoke tests to cover both behavior and structure.

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
