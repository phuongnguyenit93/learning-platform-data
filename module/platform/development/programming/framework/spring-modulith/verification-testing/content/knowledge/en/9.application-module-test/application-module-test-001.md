# Purpose of `@ApplicationModuleTest` in Spring Modulith

## 1. The Problem to Solve

A Spring Boot application can be organized into multiple **application modules**, such as `order`, `inventory`, and `payment`. Modules run within the same process, yet each module must have clear responsibilities and dependency boundaries. When changing order processing logic, the development team wants to know whether the `order` module works properly on its own, rather than bootstrapping every component of the application for each test case.

With standard `@SpringBootTest`, Spring Boot typically initializes the application context for the entire application. This is useful for system-wide integration testing, but it can cause a test for `order` business logic to depend unnecessarily on the configuration, beans, or infrastructure of `inventory` and `payment`.

**`@ApplicationModuleTest` is Spring Modulith's integration testing annotation used to initialize a Spring application context scoped to a selected application module.** It lets you verify the actual behavior of Spring beans belonging to the module, exposes dependencies reaching outside the module, and creates a testing level between unit tests and full-application integration tests.

Within the **Spring Modulith Verification & Testing** curriculum, this is a key tool for verifying module bootstrap independence, testing event interactions, and coordinating with architecture rule checks in CI.

### Learning Outcomes

After this lesson, you will be able to:

- Explain why integration testing should follow **module boundaries** instead of always bootstrapping the entire application.
- Describe the bootstrap scope of `@ApplicationModuleTest`, along with `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` modes.
- Write a simple module test that verifies a Spring bean and a published domain event.
- Distinguish testing module behavior from verifying dependency rules using `ApplicationModules.verify()`.
- Identify when to mock other modules, integrate a database, or run broader tests in CI.

## 2. What Does `@ApplicationModuleTest` Do?

`@ApplicationModuleTest` belongs to the `org.springframework.modulith.test` package and integrates with JUnit Jupiter / Spring Boot Test. When a test class resides in the package of an application module, Spring Modulith identifies the module containing that test class and adjusts the application bootstrap process:

1. **Restricts component scanning** to the packages of the loaded module(s), rather than scanning for beans across all modules by default.
2. **Restricts package-related auto-configuration and entity scanning** to the selected module scope. Spring Boot infrastructure can still be auto-configured if needed for the test.
3. **Allows using real Spring beans inside the module** to test multiple business classes together: services, repositories, transactions, event publishers, etc.
4. **Detects dependency issues at startup**: if a bean requires a bean from another module that is neither loaded nor replaced, context initialization can fail.
5. **Automatically verifies module structure by default** via the annotation's `verifyAutomatically = true` option; you can still write a dedicated architecture verification test for an explicit quality gate.

The core idea is **testing a vertical slice along a module**: verifying the collaborating classes of a business capability together, rather than just a single layer like a controller or repository.

| Testing approach | Typical scope | When to use? |
| --- | --- | --- |
| Pure JUnit/Mockito unit test | One class, with dependencies replaced by fakes/mocks | Fast checks for business rules and algorithmic edge cases |
| `@ApplicationModuleTest` | Application context scoped to a module and selected dependencies | Verifying bean collaboration, events, repositories, and independent module startup |
| `@SpringBootTest` | Full application context under test configuration | Verifying shared configuration and cross-module flows |
| `ApplicationModules.verify()` | Architectural model of modules and dependency relationships | Explicitly detecting boundary and architecture rule violations |

> **Note:** Successful startup alone does not prove all business behavior is correct. Tests must still include concrete assertions. Conversely, `@ApplicationModuleTest` does not completely replace unit tests, real-database tests, or end-to-end tests.

## 3. Module Scope and the Three Bootstrap Modes

Suppose the application has the following valid dependencies:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    P[payment]
```

A test class placed in the `com.example.shop.order` package will test the `order` module by default. The annotation's `mode` attribute determines whether modules that `order` depends on are also loaded.

| `BootstrapMode` | Modules loaded in the example | Meaning |
| --- | --- | --- |
| `STANDALONE` *(default)* | `order` | Focuses on the current module; beans required from other modules must be handled appropriately, typically via mocks |
| `DIRECT_DEPENDENCIES` | `order`, `inventory` | Includes modules that `order` depends on **directly** |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `catalog` | Includes **transitive** dependencies of the current module as well |

Example of configuring test scope:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderWithInventoryIntegrationTests {
    // @Test methods for collaboration between order and inventory.
}
```

Start with `STANDALONE`. When the context fails to start due to a missing dependency outside the module, evaluate whether that dependency is genuinely required for the test scenario. You can replace the external bean with a mock (such as `@MockitoBean` in supported Spring Boot/Spring Framework versions), or intentionally widen the scope to `DIRECT_DEPENDENCIES`. Using `ALL_DEPENDENCIES` by default can mask tight coupling between modules.

**Important:** These modes describe *which dependent modules to bootstrap*, not permission to bypass architectural dependency rules. A module calling into a non-exposed internal package of another module can still be flagged by the architecture verification step.

## 4. Example: Testing the `order` Module and Domain Events

Consider a Spring Boot application with `ShopApplication` in the root package `com.example.shop`; `order` and `inventory` are two sibling module packages. The minimal example below focuses on a business operation publishing an event, without modeling full order persistence.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderCompleted.java
│   └── inventory/
│       └── ...
└── test/java/com/example/shop/
    └── order/
        └── OrderModuleIntegrationTests.java
```

### Step 1: Declare the test dependency

With Maven, add the Spring Modulith test starter to `test`-scoped dependencies (the Spring Modulith version should be managed consistently via the project's BOM):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

If using Gradle, declare the equivalent dependency:

```kotlin
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

The project also needs appropriate Spring Boot Test / JUnit Jupiter configuration and a `@SpringBootApplication` class in the root package so Spring Boot can locate the application configuration.

### Step 2: Create the business behavior to test

File `OrderCompleted.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
```

File `OrderService.java`:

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

    public void complete(UUID orderId) {
        // Simplified example: a real system also validates and updates order status.
        events.publishEvent(new OrderCompleted(orderId));
    }
}
```

In this example, `order` does not need to call an `inventory` bean directly just to announce that an order is completed. Interested modules can react to `OrderCompleted` through the event mechanism, helping reduce direct coupling.

### Step 3: Write the module integration test

File `OrderModuleIntegrationTests.java` in **package `com.example.shop.order`**:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Autowired OrderService orderService;

    @Test
    void completingOrderPublishesOneMatchingEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        orderService.complete(orderId);

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, orderId))
                .hasSize(1);
    }
}
```

Key observations:

1. `@ApplicationModuleTest` identifies the `order` module via the test class's package and initializes the context in `STANDALONE` mode.
2. `@Autowired OrderService` injects the **real bean** managed by Spring, so wiring and the `ApplicationEventPublisher` mechanism are active in the test.
3. `PublishedEvents` is injected directly as a test method parameter to capture events published during test execution.
4. The assertion expects exactly **one** `OrderCompleted` event whose `orderId` matches the completed order; if no event is published, the ID mismatches, or duplicates are emitted, the test fails.

This example can run independently of the `inventory` module because `OrderService` holds no direct reference to any `inventory` bean. That is the value of module testing: you can verify behavior at the event boundary without loading every consuming module.

## 5. Reading Errors to Spot Design Issues

Suppose `OrderService` is modified so its constructor also accepts `InventoryService` from the `inventory` module:

```java
// Illustrates a direct dependency; not part of the standalone example above.
public OrderService(ApplicationEventPublisher events,
                    InventoryService inventoryService) {
    // ...
}
```

In `STANDALONE` mode, if no replacement bean is provided, Spring may fail with an `UnsatisfiedDependencyException` when creating `OrderService`. This error indicates that the current module **cannot start on its own under the tested configuration**. Analyze the root cause before fixing it:

- If you only want to test `order` logic, mock the external module's interface/bean and verify the expected interactions.
- If you intentionally want to test the `order → inventory` flow, use `DIRECT_DEPENDENCIES` and provide data and infrastructure for both modules.
- If the direct call creates overly tight coupling, consider communicating via domain events or redesigning the API between modules.
- If the dependency reaches into another module's `internal` package, fix the boundary violation rather than merely increasing the bootstrap mode so the context starts.

**Distinguish two signals:** Failing to create a bean can be a wiring/configuration issue; an invalid architectural dependency must be verified by module rules. The two errors can be related, but they are not identical.

## 6. Relation to Databases, Asynchronous Events, and Quality Gates

`@ApplicationModuleTest` is a suitable foundation for testing repositories and transactions **belonging to the module**, provided the test environment supplies the required datasource, schema, and data. The annotation does not automatically create a separate database per module. With JPA, you should only assume entities/repositories within the loaded module scope are active; schemas, migrations, and Testcontainers/H2 still need to be configured appropriately for the project.

When testing asynchronous listeners or `@ApplicationModuleListener`, merely asserting that an event was **published** is not enough to prove it was **processed successfully**. Spring Modulith provides the `Scenario` API to trigger a stimulus and wait for expected events or state changes:

```java
@ApplicationModuleTest
class InventoryScenarioTests {

    @Test
    void reactsToIncomingEvent(Scenario scenario) {
        // Illustrates the concept: replace event and assertion with your project's actual types.
        scenario.publish(new StockReplenished("SKU-01"))
                .andWaitForEventOfType(InventoryUpdated.class)
                .toArrive();
    }
}
```

The `StockReplenished` and `InventoryUpdated` types in this snippet are **hypothetical** and are not defined in the `order` example. With `Scenario`, the stimulus may execute in a separate transaction so transactional listeners receive the event; data written by the stimulus **does not roll back by default** with the test method's transaction. Therefore, you should design a cleanup step or database isolation between test cases.

For architecture verification, maintain a dedicated test so CI results are easy to read and independent of which module integration tests ran:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectArchitectureRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks structural and dependency constraints of the module model. `@ApplicationModuleTest` also enables module verification at bootstrap by default, yet an explicit architecture test serves as a useful **quality gate** even when some integration tests are filtered out of a run. These tests can be executed alongside unit and integration tests in Maven/Gradle CI (`./mvnw test` or `./gradlew test` in an appropriate environment).

## 7. Common Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "`@ApplicationModuleTest` is just another name for `@SpringBootTest`." | It builds on Spring Boot Test mechanisms, but narrows bootstrapping according to the module and bootstrap mode. |
| "Module tests must always run without external dependencies." | In `STANDALONE`, external dependencies need to be mocked/replaced or the design reviewed; some integration scenarios genuinely require widening the mode. |
| "Green tests mean the architecture is definitely valid." | You need business assertions, dependency rule verification, and appropriate testing levels; pay attention to the `verifyAutomatically` option. |
| "Having `PublishedEvents` means asynchronous listeners are tested." | `PublishedEvents` verifies event publication; use `Scenario` or state assertions to verify asynchronous processing outcomes. |
| "Module tests don't need database configuration." | Repositories and transactions still require a datasource, schema, transaction manager, and proper data isolation. |
| "Using `ALL_DEPENDENCIES` is the safest choice." | It increases the number of loaded modules and can hide tight coupling signals; choose the smallest scope that satisfies the test goal. |

## 8. Self-Check Questions

1. Why might a full-application `@SpringBootTest` mask dependency issues in the `order` module?
2. What is the difference between `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` in the `order → inventory → catalog` example?
3. If `@ApplicationModuleTest` fails due to a missing bean from another module, what possibilities should you check before changing the mode?
4. What does `PublishedEvents` verify, and when do you need `Scenario`?
5. Why should you still run `ApplicationModules.verify()` in CI even when you already have `@ApplicationModuleTest` tests?

**Takeaway:** The primary purpose of `@ApplicationModuleTest` is **to test the behavior and startup capability of each application module within an intentional dependency scope**. Combined with dependency rule verification, event testing, and CI quality gates, it helps catch regressions early and keeps architectural boundaries clear in a Spring Modulith application.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
