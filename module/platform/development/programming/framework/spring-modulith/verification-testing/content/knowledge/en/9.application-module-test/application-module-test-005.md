# Bootstrap Modes for Module Tests in Spring Modulith

## 1. What Does Bootstrap Mode Control?

A modular monolith Spring Boot application typically has multiple **application modules** such as `order`, `inventory`, `catalog`, `payment`, and `notification`. These modules run in the same application process yet maintain distinct dependency boundaries. When testing order calculations, we usually only need `order` beans; when testing inventory checks before placing an order, we may also need `inventory`.

In Spring Modulith, `@ApplicationModuleTest` initializes an `ApplicationContext` for module-level integration testing. The annotation's **`mode`** attribute selects how extensively dependent modules are brought into the context. The three values of `ApplicationModuleTest.BootstrapMode` are:

- `STANDALONE`: bootstraps only the module under test (**default**).
- `DIRECT_DEPENDENCIES`: bootstraps the module under test and modules it **directly depends on**.
- `ALL_DEPENDENCIES`: bootstraps the module under test and **all modules it depends on**, including transitive dependencies.

The three modes **do not change the target module** of the test; they change the set of modules loaded **alongside** the target module. Choosing the right mode keeps tests focused, reveals tight coupling, and separates context startup failures from business logic failures.

This lesson belongs to the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, aimed at building skills in verifying architectural boundaries with `ApplicationModules`, testing events, databases, and integrations, and establishing CI quality gates to prevent invalid dependencies or regressions.

### Learning Goals

After completing this lesson, you will be able to read a dependency graph to predict which modules bootstrap in each mode, choose the right mode for a test goal, handle out-of-scope dependencies, and integrate module/architecture tests into CI.

## 2. Distinguishing the Target Module from the Dependency Tree

Under Spring Modulith's default module organization, suppose the application has this structure:

```text
com.example.store
├── StoreApplication.java     # @SpringBootApplication
├── order/                    # order module
├── inventory/                # inventory module
├── catalog/                  # catalog module
├── payment/                  # payment module
└── notification/             # notification module
```

`OrderModuleTests` in package `com.example.store.order` selects **`order` as the target module**. Module selection relies on the `ApplicationModules` model and the test's package; `mode` controls whether additional modules are loaded.

Assume the following **valid static dependencies in source code**:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    O --> P[payment]
    I --> C[catalog]
    N[notification] --> O
```

The arrow convention `A → B` means **module A depends on module B**. In this example:

- `order` **directly** depends on `inventory` and `payment`.
- `order` **transitively** depends on `catalog` via `inventory`.
- `notification` depends on `order`, but `order` **does not depend on** `notification`.

This is a key point: `ALL_DEPENDENCIES` does not mean "load every module in the application." It only loads modules **along outgoing dependency paths from the target module**, never automatically loading modules that depend back on it.

| Mode of a test in `order` | Selected application modules | Modules **not** selected from the graph |
| --- | --- | --- |
| `STANDALONE` | `order` | `inventory`, `payment`, `catalog`, `notification` |
| `DIRECT_DEPENDENCIES` | `order`, `inventory`, `payment` | `catalog`, `notification` |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `payment`, `catalog` | `notification` |

This list reflects the **illustrative graph**; in a real project, results depend on the model analyzed by Spring Modulith. Infrastructure beans created by Spring Boot auto-configuration or test configuration may still exist even though they do not belong to the business modules above.

## 3. `STANDALONE` Mode: Testing an Isolated Module

`STANDALONE` is the **default** mode of `@ApplicationModuleTest`, equivalent to declaring explicitly:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderStandaloneTests {
    // @Test methods requiring only the order module and matching test infrastructure.
}
```

This mode fits when you want to verify startup of real Spring beans in `order`, business rules, module-scoped transactions/repositories, or domain event publication **without initializing event-consuming modules**. Typical benefits include clear test scope, minimal coupling to other modules' configuration, and early detection of constructor dependencies that cannot be satisfied within the selected scope.

### Complete example: `order` publishes an event

Suppose the project uses Spring Boot, JUnit Jupiter, AssertJ, and Spring Modulith's test dependency. Maven declaration:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Select a Spring Modulith version compatible with Spring Boot via the project's BOM/dependency management; the code below illustrates standard `@ApplicationModuleTest` and `PublishedEvents` APIs.

File `src/main/java/com/example/store/StoreApplication.java`:

```java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

File `src/main/java/com/example/store/order/OrderPlaced.java`:

```java
package com.example.store.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

File `src/main/java/com/example/store/order/OrderService.java`:

```java
package com.example.store.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit() {
        UUID id = UUID.randomUUID();
        // A real system also validates and persists the order.
        events.publishEvent(new OrderPlaced(id));
        return id;
    }
}
```

File `src/test/java/com/example/store/order/OrderModuleTests.java`:

```java
package com.example.store.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest // Default: STANDALONE
class OrderModuleTests {

    @Autowired OrderService orderService;

    @Test
    void submittingOrderPublishesMatchingEvent(PublishedEvents events) {
        UUID id = orderService.submit();

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
```

Two things are verified: (1) the real `OrderService` bean is initialized and injected in the `order` module context; (2) the emitted `OrderPlaced` event carries the right ID. `PublishedEvents` confirms **the event was published**, not that listeners in `notification` handled it successfully. In `STANDALONE`, listeners in `notification` are normally not bootstrapped.

### When `STANDALONE` fails to start

Suppose a `CheckoutService` in `order` has a constructor requiring `StockLookup`, a public API interface of `inventory`:

```java
package com.example.store.order;

import com.example.store.inventory.StockLookup;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final StockLookup stockLookup;

    CheckoutService(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    boolean canSubmit(String sku) {
        return stockLookup.available(sku);
    }
}
```

Assume the `StockLookup` implementation is a Spring bean inside `inventory`. Loading only `order` without a replacement bean can fail the context with `UnsatisfiedDependencyException`: Spring cannot find the bean to inject into `CheckoutService`.

If the goal is to **test `order` behavior in isolation**, mock the external integration point:

```java
package com.example.store.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import com.example.store.inventory.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class CheckoutStandaloneTests {

    @MockitoBean StockLookup stockLookup;
    @Autowired CheckoutService checkoutService;

    @Test
    void acceptsAvailableStock() {
        given(stockLookup.available("SKU-01")).willReturn(true);

        assertThat(checkoutService.canSubmit("SKU-01")).isTrue();
    }
}
```

This snippet is an **extended scenario**, assuming the `StockLookup` interface exists in `com.example.store.inventory`; it is not required for the minimal `OrderService` example. `@MockitoBean` requires a Spring Framework / Spring Boot version that supports that annotation (Spring Framework 6.2+). On older versions, projects can use `@MockBean` accordingly. Mocks verify caller-side behavior, without proving integration with the real implementation in `inventory`.

## 4. `DIRECT_DEPENDENCIES`: Current Module and Direct Dependencies

When the goal is to verify **real collaboration** between `order` and the modules it directly uses, choose:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderDirectDependenciesTests {
    // @Test using real beans from order and modules it directly depends on.
}
```

With the graph in section 2, the context is expected to include application beans from `order`, `inventory`, and `payment`. `catalog` is not automatically added just because `inventory` needs it; `notification` is also not added because the relationship is `notification → order` (the reverse direction).

**Common pitfall:** `DIRECT_DEPENDENCIES` selects modules based on *static dependencies recognized by the `ApplicationModules` model*, not all modules registering listeners for `order` events, and not every module located near `order` in the directory tree.

### When to use it?

- Verifying an `order` service calling a **public API** of `inventory` and receiving results from the real implementation.
- Verifying synchronous collaboration between `order` and `payment` designed as a valid dependency relationship.
- Testing repositories/services in the target module when its direct dependency needs real beans to complete the scenario.

### Limitation when a direct dependency has its own dependencies

In the `order → inventory → catalog` graph, `inventory`'s `InventoryService` bean may itself require a `CatalogQuery` bean from `catalog`. Because `DIRECT_DEPENDENCIES` does not include `catalog`, the context may fail to bootstrap if that dependency is not replaced. This is not a bug in `DIRECT_DEPENDENCIES`: the mode is doing its job of **loading only one dependency hop from the target module**.

The fix depends on the test's goal: supply a mock `CatalogQuery` bean if `catalog` does not need to be tested, or switch to `ALL_DEPENDENCIES` if you genuinely need the flow spanning all three modules. Evaluate the validity of the dependency relationship rather than merely bumping the mode to make errors go away.

## 5. `ALL_DEPENDENCIES`: The Entire Dependency Module Tree

If a scenario aims to verify collaboration across **multiple dependency hops**, use:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class OrderAllDependenciesTests {
    // Integration scenario needing order, inventory, payment, and catalog.
}
```

With the graph above, `catalog` is included because `inventory → catalog`; `notification` is still excluded because it **depends on `order`**, rather than being a dependency of `order`.

This mode is useful when testing a real processing chain, such as `order` querying `inventory` while `inventory` reads data from `catalog`. However, loading more modules increases the number of Spring beans, configurations, and infrastructure components; tests can become slower and more fragile to failures in other modules.

**Do not use `ALL_DEPENDENCIES` as the default for every test.** If a simple test only checks an `order` calculation, loading the entire dependency tree gives no better evidence about that calculation. In many cases, `STANDALONE` with mocks at boundaries yields a cleaner isolation signal.

## 6. Comparing the Three Modes by Goal and Testing Cost

| Criterion | `STANDALONE` | `DIRECT_DEPENDENCIES` | `ALL_DEPENDENCIES` |
| --- | --- | --- | --- |
| Business module scope | Target module | Target + direct dependencies | Target + direct and transitive dependencies |
| Primary goal | Independence and internal behavior | Contracts and collaboration with adjacent modules | Integration flows crossing multiple dependency layers |
| Out-of-scope dependencies | Usually need mocking/replacement | May need mocks for dependencies of dependent modules | Fewer missing beans since dependency branches are loaded |
| Potential beans/configurations | Smallest of the three modes | Scales with direct dependencies | Scales with the entire dependency tree |
| Isolation level | High | Medium | Lowest of the three modes |
| Startup time | Generally lower | May increase | Can be highest |
| Risk of masking coupling | Lower | Higher than `STANDALONE` | Highest if used indiscriminately |

Assessments of startup time and isolation are **general trends**, not absolute guarantees: Spring Test context caching, datasources, auto-configuration, and module characteristics also affect actual outcomes.

A practical mode-selection rule:

```mermaid
flowchart TD
    A[Define the test goal] --> B{Need real beans from other modules?}
    B -->|No| S[STANDALONE + mocks if needed]
    B -->|Yes| C{Need only direct dependencies?}
    C -->|Yes| D[DIRECT_DEPENDENCIES]
    C -->|No, also need transitive dependencies| E[ALL_DEPENDENCIES]
    S --> V[Write business assertions and inspect context]
    D --> V
    E --> V
    V --> Q[Verify module rules in CI]
```

If a test using `DIRECT_DEPENDENCIES` fails due to a bean deeper in the chain, do not treat `ALL_DEPENDENCIES` as the only option: mocking or splitting scenarios along module responsibilities can also be sound design choices.

## 7. `extraIncludes`: Adding Modules Independently of `mode`

Spring Modulith also offers the `extraIncludes` attribute to add **logical names of specific modules** to a bootstrap run, independently of the chosen mode:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    extraIncludes = "notification"
)
class OrderNotificationIntegrationTests {
    // Intentionally loads notification alongside order for a specific scenario.
}
```

In the graph from section 2, `notification` **does not lie on the outgoing dependency tree from `order`**. Therefore, switching `mode` to `ALL_DEPENDENCIES` will not load `notification` either. `extraIncludes` lets you explicitly add a module—for instance, to test that a listener in `notification` handles an event emitted by `order`.

`extraIncludes = "notification"` assumes this exact module name is recognized by Spring Modulith. With custom module declaration strategies, the logical name may differ from the package name. Adding a module to run a test **does not legitimize an illegal dependency**; architectural verification must still pass.

### `mode` and `extraIncludes` do not select the target module

By default, the target module is resolved from the test class's package. In Spring Modulith versions supporting the `module` attribute (since 1.3), a test class outside module packages can specify:

```java
package com.example.integration;

import com.example.store.StoreApplication;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    module = "order",
    classes = StoreApplication.class,
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class ExternalOrderIntegrationTests {
    // Target module: order; also loads order's direct dependencies.
}
```

Here `module` picks the business module, `classes` supplies the Spring Boot configuration when the test lies outside the application's package tree, and `mode` picks the dependency scope. If the test resides in `com.example.store.order`, `module` and `classes` are normally unnecessary.

## 8. Impact on `ApplicationContext`, Databases, and Events

**Application scanning scope.** `@ApplicationModuleTest` adjusts component scanning, auto-configuration packages, and entity scanning packages to the selected modules. Do not treat `mode` as a mechanism that removes classes from the classpath or disables all Spring Boot auto-configuration. Infrastructure beans such as `ApplicationEventPublisher`, datasources, or transaction managers can still initialize when configuration and dependencies call for them.

**Databases.** When choosing `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`, more entities/repositories can join the context and increase schema/migration requirements. `@ApplicationModuleTest` does not automatically create H2, Testcontainers, or a real database. If tests fail with `relation does not exist`, missing datasources, or migration errors, fix persistence configuration and test data; widening the bootstrap mode will not fix these infrastructure failures.

**Events.** The mode determines which **listener modules** can initialize. `PublishedEvents` verifies published events and works well in `STANDALONE` tests. If you must prove `notification` receives the event and persists a notification record, load the listener's module, observe an outcome (repository, fake outbound port, or follow-up event), and optionally use `Scenario` to await asynchronous/transactional handling. Never assert only that the source event was published and conclude the listener executed.

**Context caching and test isolation.** Two test classes with different `mode`, `extraIncludes`, or mock setups can create distinct Spring Test contexts. Minimize unnecessary custom configurations and avoid test-order dependencies. For listeners running in separate transactions, never assume `@Transactional` on the test method rolls back all side effects; manage test data and transactions accordingly.

## 9. Verifying the Bootstrapped Module Set and Diagnosing Errors

To observe how the bootstrapper adjusts scope, enable Spring Modulith logging when running tests:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Inspect logs for the target module, bootstrap mode, included modules, and package scanning limits. Log wording may vary across versions. In tests, you can also inject `ApplicationContext` to check whether specific beans were created:

```java
package com.example.store.order;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.store.notification.NotificationService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModeBoundaryTests {

    @Autowired ApplicationContext context;

    @Test
    void notificationBeanIsAbsentInStandalone() {
        assertThat(context.getBeansOfType(NotificationService.class)).isEmpty();
    }
}
```

**Assumption of this observation example:** `NotificationService` is a Spring bean in `notification`, and no test configuration or import creates it externally. This is an isolated illustration; `NotificationService` was not defined in the `OrderService` example. Observing the bean's absence confirms the context scope is restricted as expected, though business assertions are still required to confirm the module behaves properly.

| Symptom | Causes to inspect | Resolution |
| --- | --- | --- |
| Missing bean from another module | Mode does not load that module; bean must be replaced | Mock the external dependency or widen mode intentionally |
| `DIRECT_DEPENDENCIES` still misses a bean | Bean resides in a transitive dependency or unmet conditional configuration | Identify the bean source; mock deeper layers or use `ALL_DEPENDENCIES` when justified |
| `ALL_DEPENDENCIES` does not load `notification` listener | `notification` depends on `order`, not on `order`'s dependency tree | Consider `extraIncludes` or a dedicated integration test |
| External module bean still appears in `STANDALONE` | `@Import`, custom scanning, auto-configuration, or test configuration creates the bean | Trace bean origin and scanning configuration |
| Unable to determine target module | Test class sits outside module packages or module name is wrong | Place test inside module package, or specify `module`/`classes` if supported |
| JPA, database, or transaction error | Missing infrastructure, schema, migrations; entities/repositories out of scope | Configure the test environment before evaluating mode |
| Architecture verification fails | Source code contains an illegal dependency | Fix the dependency/module boundary; do not bypass by changing mode |

## 10. `BootstrapMode` and Architecture Verification Quality Gates

A module test whose context bootstraps successfully only proves **the environment under the selected mode can initialize**. It does not replace business-rule tests or explicit architecture verification. To safeguard module boundaries, add this test:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectArchitectureRules() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces structural constraints and cross-module dependency rules. `@ApplicationModuleTest` also offers `verifyAutomatically` (defaulting to `true` in matching Spring Modulith APIs), yet an independent architecture test lets CI report clear results even when the pipeline filters to run only certain integration tests.

Suggested test organization in CI:

1. Run **architecture verification** to catch boundary and public-API violations.
2. Run **`STANDALONE`** tests for key modules: real beans, business rules, published events.
3. Run **`DIRECT_DEPENDENCIES`** tests for contracts requiring real implementations from adjacent modules.
4. Selectively run **`ALL_DEPENDENCIES`** or `extraIncludes` tests for cross-module event/database flows with full test infrastructure ready.

With Maven or Gradle, standard JUnit tests can run via `./mvnw test` or `./gradlew test` when the pipeline and test tasks are configured properly. Failures in any mandatory step should fail the quality gate; never work around architectural errors by switching all module tests to `ALL_DEPENDENCIES`.

## 11. Practice Exercises and Self-Check Questions

1. Draw the dependency graph `order → inventory → catalog`, `order → payment`, `notification → order`. List the exact set of modules bootstrapped in each mode when the test class is placed in `order`.
2. Create a `STANDALONE` test verifying an `OrderService` publishes exactly one `OrderPlaced` event. Why doesn't this test need to load `notification`?
3. Add a `StockLookup` API provided by `inventory` and have an `order` bean depend on it. When `STANDALONE` misses the bean, try mocking first, then compare with `DIRECT_DEPENDENCIES` regarding test intent.
4. Make the `inventory` implementation depend on `catalog`. Explain why a `DIRECT_DEPENDENCIES` test might miss a bean and when `ALL_DEPENDENCIES` makes sense.
5. Create a listener in `notification` to handle `OrderPlaced`. Use `extraIncludes` in an `order` test and add assertions on processing outcomes, with appropriate waiting/data isolation if the listener is asynchronous.
6. Add `ApplicationModules.of(StoreApplication.class).verify()` to CI. Intentionally introduce a dependency into an unexposed `internal` package of another module and observe whether changing `BootstrapMode` resolves the architectural violation.

**Takeaway:** `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` define three levels of **expansion along outgoing dependencies from the target module**; modules that depend *on* the target module are never added automatically. Start with the smallest scope sufficient to verify behavior, mock external dependencies when appropriate, widen modes for real integration scenarios, and combine with `ApplicationModules.verify()` and event/database tests in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest.BootstrapMode`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.BootstrapMode.html)
- [Spring Modulith API — `ApplicationModuleTest` (`mode`, `extraIncludes`, `module`, `verifyAutomatically`)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
