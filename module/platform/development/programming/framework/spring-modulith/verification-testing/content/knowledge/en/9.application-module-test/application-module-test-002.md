# Bootstrapper for Testing a Single Module in Spring Modulith

## 1. Why Does an Application Module Need Its Own Bootstrap?

In a traditional Spring Boot application, a `@SpringBootTest` typically initializes the application context for the entire application. This approach works well for testing cross-system business flows, but it can be resource-heavy and cause an `order` module test to fail simply due to an unrelated configuration issue in the `reporting` module.

**Spring Modulith provides a module-scoped bootstrap mechanism via `@ApplicationModuleTest`.** When you use this annotation, Spring Test still creates a real application context and beans, while Spring Modulith identifies the module under test and restricts which application modules are included in the context. This lets the team verify independent behavior and catch dependencies reaching outside expected boundaries.

Within the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum, this topic supports verifying architectural boundaries with `ApplicationModules`, module testing with `@ApplicationModuleTest`, testing events/databases, and integrating these checks into CI quality gates to reduce regressions.

After this lesson, you should understand:

- How the bootstrapper identifies the **target module** from the test class location.
- How `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` change the context scope.
- Why an `UnsatisfiedDependencyException` during module testing can signal a dependency design issue.
- How to choose between isolating dependencies with mocks, expanding loaded modules, and running cross-module integration tests.
- How to combine bootstrap tests with architecture verification, event testing, and infrastructure checks in CI.

## 2. Understanding the Bootstrapper

*Bootstrap* refers to preparing and initializing the test runtime environment. With `@ApplicationModuleTest`, it is neither a standalone `main()` program nor a separate JUnit runner. It is the coordination between Spring Boot Test, Spring TestContext, and Spring Modulith's testing support.

The conceptual flow looks like this:

```mermaid
flowchart TD
    A[JUnit runs the test class] --> B[Spring Test locates Spring Boot configuration]
    B --> C[Spring Modulith finds the application module containing the test class]
    C --> D[Selects modules according to BootstrapMode]
    D --> E[Restricts application components included in the context]
    E --> F[Spring initializes beans, infrastructure config, and dependencies]
    F --> G{Context starts successfully?}
    G -->|Yes| H[Run @Test methods and assertions]
    G -->|No| I[Analyze missing bean, configuration, or infrastructure]
```

There are four key points:

1. **Module identification:** Spring Modulith uses the application's module model and the test class's package to determine which module is under test.
2. **Scope selection:** The `mode` attribute controls whether only the current module is initialized or also its direct/transitive dependencies.
3. **Real context creation:** Selected beans still go through Spring's dependency injection, lifecycle, and auto-configuration mechanisms. Tests can therefore catch wiring errors that pure mock unit tests miss.
4. **Assertion execution:** A successful bootstrap only proves the context can initialize under the chosen configuration. Business behavior must be verified with dedicated assertions.

> **Distinction:** `ApplicationModules` models and verifies the **dependency structure** between modules; `@ApplicationModuleTest` bootstraps a **module-scoped execution environment**. The two tools complement each other but answer different questions.

## 3. Conditions for the Bootstrapper to Find the Right Module

With Spring Modulith's default module detection, direct sub-packages under the application's root package represent application modules. For example:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java          # @SpringBootApplication
│   ├── order/                         # order module
│   │   ├── OrderService.java
│   │   ├── OrderPlaced.java
│   │   └── internal/
│   ├── inventory/                     # inventory module
│   └── catalog/                       # catalog module
└── test/java/com/example/shop/
    ├── order/
    │   └── OrderBootstrapTests.java  # Belongs to the order module
    └── architecture/
        └── ModuleArchitectureTests.java
```

The application configuration class sits in the root package:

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

When `OrderBootstrapTests` is placed in `com.example.shop.order`, the bootstrapper can identify `order` as the target module. Misplacing the test class in `com.example.shop` or a package outside the module model may prevent Spring Modulith from resolving the module under test.

If a project uses custom module declarations, module names and package scopes may differ from this example. Rely on the application's own `ApplicationModules` model rather than guessing modules solely from directory names on disk.

## 4. `BootstrapMode`: Deciding Which Modules Are Initialized

Suppose dependencies in the application look like this:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    P[payment]
```

`order` directly depends on `inventory`; `inventory` in turn depends on `catalog`. `payment` is not part of this dependency chain.

| Mode | Application module scope for `order` tests | Purpose |
| --- | --- | --- |
| `STANDALONE` *(default)* | `order` | Isolates the target module; out-of-scope dependencies must be handled explicitly |
| `DIRECT_DEPENDENCIES` | `order`, `inventory` | Integration testing between the target module and its direct dependencies |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `catalog` | Testing the module together with its entire transitive dependency chain |

Examples of selecting scope via `mode`:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderStandaloneTests {
    // Only verifies behavior within the order module scope.
}
```

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {
    // Verifies collaboration between order and its direct dependencies.
}
```

When you genuinely need to include an additional module **by module name**, you can use `extraIncludes`:

```java
@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    extraIncludes = "inventory"
)
class OrderWithExtraModuleTests {
    // Intentionally includes the inventory module.
}
```

In this example, `extraIncludes = "inventory"` assumes `inventory` is an actual application module name recognized by Spring Modulith. Do not add modules indiscriminately just to make tests pass. In boundary testing, **the smallest scope that meets the test objective** usually gives a clearer signal about coupling.

**Constraint to remember:** The table above lists *application modules*. The context may still contain beans and infrastructure configuration provided by Spring Boot Test, auto-configuration, or test configuration. `STANDALONE` does not mean the JVM only loads classes belonging to `order`.

## 5. Hands-On Example: Bootstrapping the `order` Module and Verifying Events

To make this example runnable, you need a Spring Boot project with the `spring-modulith-starter-test` test dependency, JUnit Jupiter, and AssertJ (typically included with the Spring Boot Test ecosystem). Align the Spring Modulith version with a BOM compatible with your Spring Boot version.

With Maven, the main dependency looks like:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### Step 1: Create an event and service inside the `order` module

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID placeOrder() {
        UUID orderId = UUID.randomUUID();
        // Simplified example: a real app also validates and persists order state.
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

The service only relies on core Spring components, making it well suited for `STANDALONE` bootstrapping.

### Step 2: Run a module test with real beans

File `src/test/java/com/example/shop/order/OrderBootstrapTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest // Default: BootstrapMode.STANDALONE
class OrderBootstrapTests {

    @Autowired OrderService orderService;

    @Test
    void contextStartsAndOrderEmitsEvent(PublishedEvents events) {
        UUID orderId = orderService.placeOrder();

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
```

This test verifies **two distinct things**:

1. Spring Test can bootstrap the `order` module context and inject the real `OrderService` bean. If the module has an unsatisfied dependency, the test can fail right during context preparation.
2. When `placeOrder()` is invoked, `ApplicationEventPublisher` produces exactly one `OrderPlaced` event with the returned ID. `PublishedEvents` verifies that the event was **published**, not yet asserting that listeners in other modules handled it successfully.

To verify that an asynchronous listener finished processing, add checks on processing outcomes (such as database state changes) or use Spring Modulith's `Scenario` support to wait for an expected condition/event. That is a different goal from testing bootstrap alone.

## 6. External Module Dependencies: Mock or Load Another Module?

Suppose `order` later introduces a service that calls a public API of the `inventory` module:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final InventoryOperations inventory;

    CheckoutService(InventoryOperations inventory) {
        this.inventory = inventory;
    }
}
```

This illustration assumes the `inventory` module exposes the `InventoryOperations` interface as a public API. When running `@ApplicationModuleTest` in `STANDALONE` mode without a replacement bean, Spring may throw `UnsatisfiedDependencyException`: `CheckoutService` requires `InventoryOperations`, whose implementation bean lies outside the loaded scope.

There are two main approaches, depending on your goal:

**Isolate the `order` module with a mock:** If you only want to verify `order` business logic, replace the integration point with `inventory`. For example, with Spring Framework 6.2+ (`@MockitoBean` support):

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryOperations;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderIsolatedTests {

    @MockitoBean
    InventoryOperations inventory;

    // @Test verifying order behavior and expected interactions with inventory.
}
```

In older Spring Boot versions, a project might still use `@MockBean`; check compatibility with your actual stack. Mocks should have meaningful expectations/verifications, rather than merely being declared to silence context errors.

**Test both modules together:** If the goal is to verify real collaboration between `order` and `inventory`, use `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` to load real beans from direct dependencies. In that case, the test may require database configuration, migrations, messaging infrastructure, or `inventory`'s own application dependencies.

Switching from `STANDALONE` to `ALL_DEPENDENCIES` solely because of one missing bean typically makes tests heavier and blurs the boundaries under test. Before changing the mode, confirm whether that module is a valid dependency and truly needed for the **behavior being tested**.

## 7. Bootstrapping with Databases, Transactions, and Spring Boot Configuration

A module test with a JPA repository is still a real Spring context test. If a repository bean is loaded without a datasource/schema, the test can fail with infrastructure errors even when the module package is correct.

For example, to verify `OrderRepository` reads and writes data:

- Prepare a test datasource using H2 or Testcontainers depending on the level of fidelity required with the target database engine.
- Provide schema/migrations and repeatable input data. Load only repositories/entities relevant to the module scope when the design allows.
- Explicitly decide how data is isolated between tests. You can use transaction rollbacks where appropriate, but do not assume all asynchronous operations or event listeners roll back inside the test's transaction.
- Do not blame the bootstrapper immediately when encountering `relation does not exist`, migration failures, or database connection errors: these stem from infrastructure setup.

Example using a test profile:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("test")
@ApplicationModuleTest
class OrderPersistenceTests {
    // @Test methods for repository/transaction behavior after configuring the test datasource.
}
```

`@ActiveProfiles("test")` only selects a profile; it **does not automatically create a datasource or schema**. The actual configuration must be supplied by your project or test infrastructure.

## 8. Reading Bootstrap Errors to Pinpoint the Real Issue

| Symptom | What to check | Appropriate action |
| --- | --- | --- |
| Spring Boot configuration not found | Root package with `@SpringBootApplication`, test class package location, test configuration | Place the test in the right package/module and ensure Spring Boot can locate configuration |
| Unable to determine the test class's application module | Does the test's package actually belong to the `ApplicationModules` model? | Move the test into the target module's package or adjust module detection configuration |
| `UnsatisfiedDependencyException` / missing bean | Is the missing bean in an external module, an excluded internal bean, or missing test configuration? | Mock the external dependency, load the required module, or fix wiring appropriately |
| Beans from unrelated modules are also initialized | `mode`, `extraIncludes`, `@Import` configuration, shared/test infrastructure | Inspect context configuration; keep module scope aligned with test goals |
| JPA, datasource, or migration errors | Test database, entity scanning, transaction manager, schema, and seed data | Set up a consistent integration environment; do not widen modules just to mask DB errors |
| Test passes bootstrap but logic is wrong | Do assertions actually verify business outcomes? | Add behavior tests, published event assertions, database state checks, or contract tests |

To diagnose effectively, inspect the **root cause** in the exception chain, check which module the test resides in, and note the `BootstrapMode`. A test failing with a missing bean does not automatically mean there is an architectural violation; it signals that the current runtime configuration does not satisfy a dependency.

## 9. Integrating Module Bootstrap Checks into CI

Successful bootstrapping alone is not enough to prove cross-module dependencies respect boundaries. Pair `@ApplicationModuleTest` tests with an explicit architecture verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` validates structural constraints and module dependency rules. `@ApplicationModuleTest` also has a `verifyAutomatically` option (enabled by default in supported versions), yet a dedicated architecture test provides CI with an unambiguous boundary-check signal even when only a subset of integration tests runs.

A minimal CI quality gate should include an **architecture test**, **isolated module tests** for critical modules, and **integration tests** for selected event/database interactions. In standard Maven/Gradle projects, these JUnit tests can run in the test stage via `./mvnw test` or `./gradlew test` when the test task and infrastructure are configured.

## 10. Practice Exercises

1. Create a three-module application `order → inventory → catalog` with `@SpringBootApplication` in the root package. Place an `@ApplicationModuleTest` in the `order` package and record which modules load under each `BootstrapMode`.
2. Add a constructor dependency from an `order` service to a public API of `inventory`; observe the bootstrap failure in `STANDALONE` mode, then resolve it first with a mock and then with `DIRECT_DEPENDENCIES`.
3. Emit an `OrderPlaced` event from an `order` action; write an assertion with `PublishedEvents` verifying the exact `orderId`.
4. If you have a repository, prepare test data using an appropriate database and verify a write/read operation; separate database errors from module-scope errors when troubleshooting.
5. Add `ApplicationModules.of(ShopApplication.class).verify()` to your CI test suite, then intentionally introduce an illegal dependency to confirm the quality gate fails.

**Takeaway:** The `@ApplicationModuleTest` bootstrapper enables integration testing on an **application slice scoped by application module**. Start with `STANDALONE`, widen dependencies intentionally, inspect startup errors to surface dependencies, and combine `ApplicationModules.verify()` with business assertions to protect your architecture from regressions.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
