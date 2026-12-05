# Model-Based Application Module Integration Tests

Spring Modulith can use the application module model to bootstrap a single module in a Spring test context. The `@ApplicationModuleTest` annotation identifies the module containing the test and restricts component scanning, auto-configuration scanning, and entity scanning to that module's package. This lets you test multiple layers of a module together without booting the entire application like a standard `@SpringBootTest`.

The module model also helps select the scope of dependencies bootstrapped alongside the module under test. You can run only the current module, include direct dependencies, or include the entire dependency tree. When you need to verify event-based interactions, `Scenario` provides a DSL to trigger an event or invoke a bean, wait for the outcome, and assert the resulting state.

After this lesson, you will be able to:

- Set up test dependencies for Spring Modulith.
- Place `@ApplicationModuleTest` in the right package so the test is bound to the target module.
- Choose between `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`.
- Handle cross-module bean dependencies with mocks or intentional bootstrap expansion.
- Use `Scenario` to verify events and state changes.
- Understand transactions and cleanup when testing asynchronous events.
- Distinguish module integration tests from architecture tests and full-application integration tests.

## 1. How the module model supports integration testing

`ApplicationModules` describes the application modules discovered from packages, metadata, and dependency relationships in the codebase. Spring Modulith uses this model to identify the module containing the test and the packages to include in the Spring test context.

`@ApplicationModuleTest` is a vertical-slice integration test: the test can use controllers, application services, domain services, repositories, and other beans belonging to the selected module, while component scanning and entity scanning are restricted to module boundaries.

```mermaid
flowchart TD
    test["@ApplicationModuleTest in package inventory"] --> model["Spring Modulith module model"]
    model --> module["Select module inventory"]
    module --> scan["Restrict component, auto-configuration, and entity scanning"]
    scan --> context["Spring test ApplicationContext"]
    context --> verify["Test services, repositories, domain logic, and events in the module"]
```

How it differs from `ApplicationModules.verify()`:

| Mechanism | Purpose |
|---|---|
| `ApplicationModules.of(...).verify()` | Analyzes code structure and verifies module architecture rules |
| `@ApplicationModuleTest` | Bootstraps a Spring test context for the module and tests the module's integration behavior |
| `@SpringBootTest` | Bootstraps an application context with a broader configuration scope, typically spanning multiple modules |

By default, `@ApplicationModuleTest` also automatically verifies the module structure. However, structural verification and behavioral testing still answer two different questions: one verifies architectural boundaries, while the other executes beans and business flows in a test context.

## 2. Adding the test dependency

Add the Spring Modulith test starter to the test scope. Maven example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

If the project uses Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Let the Spring Modulith BOM or the project's dependency management manage the starter version so the test artifacts stay compatible with the `spring-modulith-core` version in use.

## 3. Placing tests in the module package

By default, `@ApplicationModuleTest` determines the module from the test class's package. Therefore, place the test class in the module package or one of its sub-packages.

Example application structure:

```text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   ├── InventoryQuery.java
│   └── internal
│       └── InventoryRepository.java
└── order
    └── OrderManagement.java
```

Place the test at `src/test/java/com/acme/shop/inventory/InventoryModuleIntegrationTests.java`:

```java
package com.acme.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleIntegrationTests {

    @Test
    void loadsInventoryModule() {
        // Integration tests for the inventory module
    }
}
```

Spring Modulith resolves the `inventory` module from the test's package. During bootstrapping, the framework limits component scanning and entity scanning to that module's package. Beans in sub-packages such as `inventory.internal` still belong to this module and can be included in the test context.

You can enable DEBUG logging for `org.springframework.modulith` to inspect which module is selected, its logical name, base package, direct dependencies, and the Spring beans included in the context:

```properties
logging.level.org.springframework.modulith=DEBUG
```

This log is useful when a test bootstraps the wrong module or when an expected bean does not appear in the context.

## 4. Choosing a bootstrap mode based on the dependency graph

`@ApplicationModuleTest` supports three bootstrap modes:

| Mode | Context scope |
|---|---|
| `STANDALONE` | Only the module containing the test; this is the default |
| `DIRECT_DEPENDENCIES` | The module containing the test and all modules it directly depends on |
| `ALL_DEPENDENCIES` | The module containing the test and the entire tree of direct and transitive dependencies |

For example, the `checkout` module directly depends on `inventory` and `payment`; `inventory` in turn depends on `catalog`:

```mermaid
flowchart TD
    checkout["checkout"] --> inventory["inventory"]
    checkout --> payment["payment"]
    inventory --> catalog["catalog"]
```

When testing `checkout`:

- `STANDALONE` bootstraps only `checkout`.
- `DIRECT_DEPENDENCIES` bootstraps `checkout`, `inventory`, and `payment`.
- `ALL_DEPENDENCIES` also bootstraps `catalog` because it is a transitive dependency through `inventory`.

Declare the mode directly on the annotation:

```java
package com.acme.shop.checkout;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutIntegrationTests {
}
```

Choose the smallest scope that satisfies the test's goal. If the test only needs to verify `checkout` logic, use `STANDALONE` and mock beans from other modules. If you need to verify real collaboration with direct dependencies, choose `DIRECT_DEPENDENCIES`. Use `ALL_DEPENDENCIES` when the behavior under test genuinely depends on the entire downstream module tree.

`extraIncludes` can add extra modules to include in the test run regardless of the bootstrap mode. This is a way to include a supporting module intentionally without expanding the entire dependency tree.

## 5. Handling cross-module bean dependencies

In `STANDALONE` mode, Spring Modulith bootstraps the beans belonging to the module under test. If a bean in that module injects a Spring bean from another module that is not included in the test context, bootstrapping may fail due to a missing bean.

Suppose `InventoryService` calls `PricingPolicy` from the `pricing` module:

```java
package com.acme.shop.inventory;

import com.acme.shop.pricing.PricingPolicy;
import org.springframework.stereotype.Service;

@Service
class InventoryService {

    private final PricingPolicy pricingPolicy;

    InventoryService(PricingPolicy pricingPolicy) {
        this.pricingPolicy = pricingPolicy;
    }
}
```

If the test focuses only on `inventory`, you can mock the external dependency:

```java
package com.acme.shop.inventory;

import com.acme.shop.pricing.PricingPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryIntegrationTests {

    @MockitoBean
    PricingPolicy pricingPolicy;

    @Test
    void calculatesInventoryValue() {
        // Test inventory behavior with the pricing dependency mocked
    }
}
```

`@MockitoBean` registers a mock bean in the test `ApplicationContext`. The test still bootstraps the real beans of `inventory`, while calls to `PricingPolicy` are controlled by the mock.

If a module requires too many beans from other modules, that may be a sign of high coupling. Re-examine the API, named interfaces, or whether an interaction can move to domain events. Avoid choosing `ALL_DEPENDENCIES` by habit just to mask an overly broad dependency design.

## 6. Writing tests for a module outside the test class's package

Normally, placing the test in the module package is the clearest approach. If you need to place the test in a shared package such as `com.acme.shop.architecture`, the annotation can take `module` to specify the module's logical name and `classes` to specify the main application class:

```java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        module = "inventory",
        classes = ShopApplication.class
)
class InventoryModuleTests {

    @Test
    void verifiesInventoryUseCase() {
        // Test for the inventory module
    }
}
```

`module` uses the module's logical identifier according to the current detection and naming configuration. If the application enables fully qualified module names, use the corresponding fully qualified identifier. `classes` specifies the application class when the test class lies outside the parent package that Spring Boot can infer automatically.

## 7. Testing events and state with `Scenario`

Asynchronous event flows often require triggering a stimulus, waiting for a listener to process it, and verifying the outcome. Spring Modulith provides `Scenario` to express this sequence inside an `@ApplicationModuleTest` test method.

Suppose the `order` module publishes an event:

```java
package com.acme.shop.order;

public record OrderPlaced(String orderId, String sku, int quantity) {
}
```

The `inventory` module listens to the event and creates a reservation:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InventoryManagement inventory;

    OrderPlacedListener(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId(), event.sku(), event.quantity());
    }
}
```

Place a test in the `inventory` package to verify the listener and that module's state:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryEventIntegrationTests {

    @Autowired
    InventoryQuery inventoryQuery;

    @Test
    void reservesStockWhenOrderIsPlaced(Scenario scenario) {
        scenario.publish(new OrderPlaced("order-42", "SKU-42", 2))
                .andWaitForStateChange(() -> inventoryQuery.findReservation("order-42"))
                .andVerify(reservation -> assertThat(reservation).isPresent());
    }
}
```

In this example, `Scenario` performs these steps:

1. `publish(...)` emits the `OrderPlaced` event as a stimulus.
2. `andWaitForStateChange(...)` repeatedly observes the reservation state until a change occurs or the timeout expires.
3. `andVerify(...)` receives the observed result and verifies that the reservation has been created.

By default, a non-`null` return value, a non-empty `Optional`, or `boolean true` is treated as a conclusive state change. If your application determines changes differently from the default, `andWaitForStateChange` provides an overload accepting a predicate.

You can also wait for another event to be published:

```java
scenario.publish(new OrderPlaced("order-42", "SKU-42", 2))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals("order-42"))
        .toArriveAndVerify(event -> assertThat(event.quantity()).isEqualTo(2));
```

`Scenario` supports both event publication and invoking a bean as the stimulus via `scenario.stimulate(() -> someBean.someMethod(...))`. You can configure a timeout with `waitAtMost(...)` or customize the waiting condition with `customize(...)`.

## 8. Transaction and cleanup considerations in `Scenario`

To ensure events and transactional listeners are processed within proper transaction boundaries, `Scenario.publish(...)` and `Scenario.stimulate(...)` execute the stimulus inside a transaction callback. This mechanism starts a new transaction even if the test method itself is already running in a transaction.

An important consequence: database changes triggered by the stimulus do not automatically roll back with the test method's transaction. After the scenario finishes, data may remain in the test database. Clean up data explicitly using `Scenario`'s cleanup methods or a cleanup mechanism suited to your test.

Conceptual example:

```java
scenario.publish(new OrderPlaced("order-42", "SKU-42", 2))
        .andCleanup(() -> reservationRepository.deleteByOrderId("order-42"))
        .andWaitForStateChange(() -> inventoryQuery.findReservation("order-42"))
        .andVerify(reservation -> assertThat(reservation).isPresent());
```

`andCleanup(...)` runs the cleanup action after the scenario. Use test-specific data keys to avoid deleting data created by other tests. With asynchronous events, also set an appropriate timeout so the test does not wait too long when a listener is not triggered.

## 9. Combining module slicing with Spring Boot slice tests

`@ApplicationModuleTest` tests all layers within a module vertically. If you want to combine module slicing with a horizontal Spring Boot slice, use `@ModuleSlicing` together with the corresponding slice annotation.

For example, testing the `inventory` module's repository with `@DataJpaTest`:

```java
package com.acme.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
import org.springframework.modulith.test.ModuleSlicing;

@ModuleSlicing
@DataJpaTest
class InventoryRepositoryTests {

    @Autowired
    InventoryRepository inventoryRepository;

    @Test
    void persistsInventoryRecord() {
        // Test persistence within the inventory module
    }
}
```

`@ModuleSlicing` is the foundation of `@ApplicationModuleTest`. When combined with `@DataJpaTest`, the test is scoped to the module and only bootstraps components belonging to the JPA slice. Use this approach when you want to focus on persistence; use `@ApplicationModuleTest` when you want to test multiple layers of the module together.

## 10. Diagnosing module test bootstrap failures

| Symptom | Common cause | Resolution |
|---|---|---|
| Cannot determine the module containing the test | Test class is outside a module package and `module` is not specified | Place the test in the module package or specify `module` and `classes` |
| Missing bean when bootstrapping `STANDALONE` | A bean in the module requires a component from another module | Use `@MockitoBean` or choose a broader bootstrap mode if real integration is needed |
| Test context contains too many beans | `ALL_DEPENDENCIES` was chosen even though the test only needs the current module | Narrow down to `STANDALONE` or `DIRECT_DEPENDENCIES` |
| Entity not found | Entity scan is restricted to the module or the entity belongs to another module | Clarify entity ownership; pick an appropriate mode or mock an abstraction instead of arbitrarily expanding the context |
| Event listener is not invoked | Module listener is not in the test context, event type is incorrect, or transactional event has not been processed | Check bootstrapped modules, event contract, transaction, and `Scenario` expectations |
| Test leaves leftover data | `Scenario` runs a new transaction and state changes do not auto-roll back | Use `andCleanup(...)` or explicit cleanup |
| `Scenario` timeout | Listener did not run, matching predicate is wrong, or wait duration is too short | Check listener, predicate, and customize the timeout |

When you need to inspect actual bootstrapping, set the `org.springframework.modulith` log level to `DEBUG`. The log shows which module is selected, its direct dependencies, and which packages are used for component/entity scanning.

## 11. Workflow for choosing module test scope

Before writing a test, identify the question you need to answer:

1. Does the test need to exercise real beans inside a module? If yes, place the class in the module package and use `@ApplicationModuleTest`.
2. Does the test need beans from other modules? If not, keep `STANDALONE` and mock external dependencies.
3. If you need direct integration with dependent modules, use `DIRECT_DEPENDENCIES`.
4. Only use `ALL_DEPENDENCIES` when the flow under test genuinely traverses the entire dependency tree.
5. If you need to verify asynchronous events or state changes, use `Scenario`.
6. If using `Scenario`, design timeouts and cleanup for transactional side effects.
7. Keep a separate architecture test to verify the module graph using `ApplicationModules.verify()`.

## 12. Key Takeaways

`@ApplicationModuleTest` uses the application module model to identify the module containing the test and restrict the Spring test context to that module's package. `STANDALONE` bootstraps only the current module; `DIRECT_DEPENDENCIES` adds direct dependencies; `ALL_DEPENDENCIES` adds the entire dependency tree. When a module has beans referencing modules outside the bootstrap scope, mock them with `@MockitoBean` or intentionally expand the scope. Use `Scenario` to trigger events or bean invocations, wait for events or state changes, and verify outcomes. Because stimuli run in a new transaction, generated data does not automatically roll back; clean it up explicitly. Combine module integration tests with architecture tests to verify both structure and behavior.

## References

- [Spring Modulith 2.2.0 – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith 2.2.0 API – `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 2.2.0 API – `Scenario`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
