# How Model Tests Differ from Runtime Tests

When testing a modular monolith, there are two distinct questions: does the module structure follow architectural rules, and do the module's beans actually work when Spring boots the application? Spring Modulith supports both, yet each type of test observes a different layer of the system.

Model tests use `ApplicationModules` to analyze packages, module metadata, public APIs, and cross-module dependencies. They do not need to start a Spring `ApplicationContext`. Runtime tests use `@ApplicationModuleTest` to start a Spring Boot slice scoped to a module, then verify beans, persistence, transactions, and real interactions.

The two test types complement each other. Model tests detect invalid dependencies early even before a business flow is invoked; runtime tests confirm that real components actually wire and operate correctly within the bootstrapped scope.

## Objectives

After this lesson, you will be able to:

- Distinguish architectural model testing from Spring runtime testing.
- Use `ApplicationModules.of(…).verify()` to verify module structure without starting an application context.
- Use `@ApplicationModuleTest` to bootstrap a single module within a chosen scope.
- Choose between `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` according to test needs.
- Decide when to mock beans from other modules and when to run with real dependencies.
- Test asynchronous events using `Scenario`.
- Combine model tests, module integration tests, and full-application tests in a balanced testing strategy.

## Two layers of verification answer two different questions

Model tests answer the question: *Are modules organized and coupled according to the rules?* They inspect package structure and bytecode to construct the module model. Violations such as a module accessing an `internal` package, a disallowed dependency, or a cycle in the module graph can be caught without creating any Spring beans.

Runtime tests answer the question: *When starting real components within the target scope, do they collaborate properly?* They create an `ApplicationContext`, instantiate beans, apply Spring configurations, and can connect to persistence or other integration components configured for the test.

| Criterion | Model test | Module runtime test |
|---|---|---|
| Typical API | `ApplicationModules.of(…).verify()` | `@ApplicationModuleTest` |
| Subject under test | Packages, module metadata, APIs, and dependencies | Spring beans, configuration, transactions, repositories, listeners, and integration behavior |
| Starts `ApplicationContext` | No | Yes, within module and bootstrap mode scope |
| Needs to invoke a use case | Not required | Usually yes |
| Detects dependencies on internal packages | Yes | Module structure is also verified automatically by default |
| Detects misconfigured bean wiring or runtime config | No | Yes, within the bootstrapped context scope |
| Detects SQL or transaction errors | No | Yes, if the test exercises real persistence and transactions |
| Relative speed | Typically faster | Typically slower due to Spring and test infrastructure startup |

A passing model test does not prove that every bean can instantiate. Likewise, a passing runtime test does not replace verifying the entire module graph if the test only boots one module without touching other dependencies.

## Model tests with `ApplicationModules`

`ApplicationModules` builds the model from the application class. `verify()` enforces default module rules—such as an acyclic dependency graph, no access to internal packages of other modules, and compliance with `allowedDependencies` where declared.

Example of a standalone architecture test:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This test uses neither `@SpringBootTest` nor `@ApplicationModuleTest`. It does not instantiate `OrderManagement`, run `@Transactional`, or connect to a database. Spring Modulith analyzes the application structure to verify dependencies.

If you need to inspect results before deciding to fail the test, use `detectViolations()`:

```java
@Test
void reportsAndRejectsArchitecturalViolations() {
    var violations = ApplicationModules.of(Application.class)
        .detectViolations();

    violations.getMessages().forEach(System.err::println);
    violations.throwIfPresent();
}
```

`detectViolations()` returns a collection of findings that can be printed or filtered. `throwIfPresent()` throws `Violations` if any violations remain. If you only print messages without asserting or throwing, the test can still pass despite architectural violations.

### What should model tests cover?

Focus on the structural rules your team wants to protect:

- Modules are detected from the right root package and detection strategy.
- Other modules only use root packages or exposed named interfaces.
- `allowedDependencies` accurately reflects permitted dependencies.
- The dependency graph contains no cycles.
- Excluded packages genuinely lie outside the architectural scope under verification.
- Additional DDD or ArchUnit rules are enabled properly if the project configures them.

Model tests are well suited to run frequently in CI because they verify structure without booting the entire system. However, they cannot prove that a bean has all required runtime dependencies or that a repository query returns the expected data.

## Module runtime tests with `@ApplicationModuleTest`

Spring Modulith provides `@ApplicationModuleTest` to run integration tests with a startup scope restricted to an application module. Place the test class in the module's package or one of its sub-packages:

```java
package com.acme.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Test
    void createsAnOrder() {
        // Invoke the use case via the real Spring bean and assert results.
    }
}
```

This annotation builds on Spring Boot test infrastructure while tailoring bootstrap to:

- Restrict component scanning to the package of the module under test.
- Use the module package as the scope for auto-configuration and entity scanning.
- Include only modules selected by the bootstrap mode in the test context.

Thus, it is a module-sliced integration test. It boots a real Spring runtime scoped to the module rather than merely reading package structure.

Add the Spring Modulith test starter in the test scope:

```groovy
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Use your project's Spring Modulith dependency management/BOM version to align the starter and related artifacts.

## Choosing a bootstrap mode

`@ApplicationModuleTest` defaults to `STANDALONE`. There are three main modes:

| Mode | Context scope | When appropriate |
|---|---|---|
| `STANDALONE` | Only the current module | Test a module in isolation and mock external dependencies |
| `DIRECT_DEPENDENCIES` | The current module and modules it directly depends on | Need integration with APIs of directly used modules |
| `ALL_DEPENDENCIES` | The current module and its entire dependency tree | Flows requiring multiple layers of real module dependencies |

Example selecting direct dependencies:

```java
package com.acme.shipping;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ShippingIntegrationTests {
}
```

`DIRECT_DEPENDENCIES` does not automatically bring in reverse dependencies or every consumer into the context. It expands along the modules that the module under test directly depends on.

If the test class sits outside a module package, you can specify the logical module name with the `module` attribute. When needed, use `classes` to specify the application class. `extraIncludes` allows adding specific modules beyond the scope chosen by the mode. Keep the scope as small as possible to prove the behavior under test.

## Why is `STANDALONE` usually a good starting point?

Suppose `shipping` calls an API of `orders`. When testing `shipping` in `STANDALONE` mode, Spring starts only beans inside the `shipping` module. If a bean's constructor requires a real `OrderManagement` from `orders`, the context may fail to start because that module is outside the test slice.

This is a useful signal: the test forces the team to decide integration boundaries. If the goal is to test `shipping` logic on its own, replace external beans with mocks:

```java
package com.acme.shipping;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class ShippingServiceTests {

    @MockitoBean
    OrderLookup orderLookup;
}
```

Spring Boot creates a mock bean in the test's `ApplicationContext`. The test can focus on how `shipping` reacts to results from the external contract.

If the goal is to test real interaction between `shipping` and `orders`, pick `DIRECT_DEPENDENCIES` or write an appropriate integration test that brings real dependencies into the context. Do not expand every test to `ALL_DEPENDENCIES` just to avoid configuring mocks; overly wide scope slows tests down and obscures which module is actually under test.

If a module needs too many beans from other modules just to boot, that can indicate high coupling. Re-evaluate the API, named interfaces, or whether interactions can move to application events.

## `@ApplicationModuleTest` verifies module structure automatically

Under the current API, `@ApplicationModuleTest` has a `verifyAutomatically` attribute that defaults to `true`. Therefore, when a module test boots, Spring Modulith verifies the module structure automatically.

```java
@ApplicationModuleTest
class OrderModuleIntegrationTests {
    // verifyAutomatically = true by default
}
```

You can disable it with `verifyAutomatically = false`, though you should only do so with clear justification and while separate architecture tests still run elsewhere:

```java
@ApplicationModuleTest(verifyAutomatically = false)
class OrderRuntimeTests {
}
```

Automatic verification does not turn a module runtime test into a pure model test. The test still creates a Spring context and tests runtime behavior; it simply adds a module structure verification step during bootstrap.

## Testing events and asynchronous interactions with `Scenario`

A model test can confirm that an event type is exposed through the proper API package, but it cannot confirm that a listener actually receives the event and updates state. To test that behavior, use `Scenario` inside an `@ApplicationModuleTest`.

For example, when `orders` publishes `OrderCompleted`, a consuming module emits `StockReserved` after processing:

```java
package com.acme.inventory;

import java.time.Duration;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.orders.OrderManagement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class InventoryEventIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    ReservationRepository reservations;

    @Autowired
    OrderFixture orderFixture;

    @Test
    void reactsToOrderCompletion(Scenario scenario) {
        UUID orderId = orderFixture.createOpenOrder();

        scenario.stimulate(() -> orders.complete(orderId))
            .customize(conditionFactory -> conditionFactory.atMost(Duration.ofSeconds(3)))
            .andWaitForStateChange(() -> reservations.findByOrderId(orderId))
            .andVerify(result -> assertThat(result).isPresent());
    }
}
```

The example places the test in the `inventory` module, so `DIRECT_DEPENDENCIES` brings the `orders` module into context for a real `OrderManagement`. `orderFixture` represents a fixture creating an open order; `ReservationRepository` reads state owned by `inventory`. `Scenario` waits for the reservation to appear rather than assuming the listener ran immediately when `publishEvent()` was called.

`Scenario` lets you define a stimulus, wait duration, and expected outcome. The stimulus can publish an event or invoke a Spring bean. For asynchronous processing, the API waits for a matching event or module state change instead of relying on `Thread.sleep()`.

`Scenario` executes the stimulus inside a transaction callback to ensure events are delivered to transactional listeners. It starts a new transaction even if the test already has an active transaction; data changes produced by the stimulus therefore do not automatically roll back with the test transaction. Prepare reproducible data and clean up via `andCleanup(…)` or an appropriate fixture.

If you want to assert that an event was not published, use `notToArrive()` with a short timeout and a specific matching condition. Proving an event did not occur requires waiting out the configured duration.

## Combining `@ModuleSlicing` with Spring Boot test slices

Sometimes you only want to test a horizontal infrastructure layer while still scoping packages by module. `@ModuleSlicing` is the foundation of `@ApplicationModuleTest` and can be combined with Spring Boot slice annotations.

Example testing a repository inside a module:

```java
package com.acme.orders;

import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
import org.springframework.modulith.test.ModuleSlicing;

@ModuleSlicing
@DataJpaTest
class OrderRepositoryTests {
    // Tests only the JPA slice inside the orders module.
}
```

This combines vertical slicing by module with horizontal slicing by technology layer. Depending on your Spring Boot version, the package of the test slice annotation may vary; use the exact API from your project's Spring Boot dependencies.

## When is a full `@SpringBootTest` needed?

A module runtime test bootstraps only the selected module scope. Certain behaviors need verification at the whole-application level:

- HTTP flows passing through controllers, security filters, application services, and persistence.
- Integration configuration where multiple modules operate together in one context.
- Wiring across modules that do not sit inside a single module's dependency tree.
- System configuration or auto-configuration that appears only at the application root.
- End-to-end business flows spanning multiple modules.

In those cases, `@SpringBootTest` is a better fit:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ApplicationRuntimeTests {

    @Test
    void startsTheCompleteApplication() {
        // Verify wiring and configuration across the entire application.
    }
}
```

Full-application tests have a broader scope and higher cost. You do not need them for every package rule or every module use case. Combining unit tests, model tests, and module integration tests usually delivers faster feedback; reserve the full context for behaviors that genuinely depend on the whole application.

## Layered testing strategy

A practical strategy can be structured as follows:

```mermaid
flowchart TD
    Unit[Unit tests: class and domain logic]
    Model[Model tests: ApplicationModules.verify]
    Module[Module runtime tests: @ApplicationModuleTest]
    Full[Full application tests: @SpringBootTest]
    Unit --> Model
    Model --> Module
    Module --> Full
```

| Layer | Primary question | Recommended scope |
|---|---|---|
| Unit test | Is fine-grained logic right? | A single class or domain object, minimal infrastructure |
| Model test | Are boundaries and dependencies valid? | The entire application module model |
| Module runtime test | Do beans and use cases in a module run properly? | One module, optionally with selected dependencies |
| Full application test | Do modules and infrastructure collaborate properly at application level? | Full Spring Boot context or required integration environment |

Model tests can typically run on every pull request because they require no context startup. Module runtime tests should focus on key use cases and real integrations worth verifying. Full-application tests keep cross-module flows and overall configuration working properly.

## Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Assuming `ApplicationModules.verify()` checks runtime beans | Misses wiring, transaction, or persistence failures | Add `@ApplicationModuleTest` for runtime behavior |
| Using `@SpringBootTest` for every module test | Large context, slow tests, hard to pinpoint the failing module | Use module slicing when testing a single module |
| Always choosing `ALL_DEPENDENCIES` | Expands test scope and obscures coupling | Start with `STANDALONE`, add dependencies intentionally |
| Mocking every dependency even in integration tests needing real behavior | Fails to test cross-module interaction | Pick a bootstrap mode with real dependencies for integration tests |
| Disabling `verifyAutomatically` without a separate model test | Runtime tests no longer guard module structure | Keep default verification or ensure a separate model test runs in CI |
| Using `Thread.sleep()` to wait for listeners | Flaky and slow tests | Use `Scenario` with timeouts and event matchers |
| Assuming test transactions always roll back `Scenario` data | Stimulus data may persist after the test | Use cleanup or reproducible fixtures |
| Running only module tests with no full-application test | Misses configuration present only at the whole-application level | Keep an appropriate set of cross-module tests |

## Workflow for choosing test types

When adding a new test requirement, answer in order:

1. Is the requirement about package/dependency structure or bean behavior?
2. If structural, write a model test using `ApplicationModules.verify()`.
3. If real Spring beans are needed, place the test in the module and use `@ApplicationModuleTest`.
4. Choose `STANDALONE` first; mock external dependencies if only testing the current module.
5. If real dependencies are required, intentionally choose `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, or `extraIncludes`.
6. If testing asynchronous events, use `Scenario` and define timeouts, matchers, and cleanup.
7. If the behavior depends on the whole application, add targeted `@SpringBootTest` tests.
8. Include model tests and essential runtime tests in the required CI pipeline.

## Self-assessment exercise

The `orders` module has `OrderManagement`, `OrderRepository`, and a listener emitting `OrderCompleted`. The `inventory` module listens to the event to reserve stock. The team wants to verify three things:

1. `inventory` must not import `orders.internal.OrderRepository`.
2. When an order completes, `inventory`'s listener actually creates a reservation.
3. The application starts up with full security and database configuration.

Choose the appropriate test for each requirement, explain the context scope, and suggest how to wait for the asynchronous listener.

One solution approach:

- Use a model test `ApplicationModules.of(Application.class).verify()` to catch dependencies on `orders.internal`.
- Use `@ApplicationModuleTest` on the relevant module and `Scenario` to invoke the use case and wait for the event or reservation state. Choose a bootstrap mode matching the required real dependencies.
- Use a full `@SpringBootTest` to verify application context, security, and database wiring at the whole-application level.

These three tests prove three different things. With only a model test, the team has not proven that listeners and the database work. With only a full-application test, a passing flow will not necessarily catch every invalid architectural dependency in untouched packages.

## Conclusion

Model tests use `ApplicationModules` to verify structure and dependencies without starting the Spring runtime. `@ApplicationModuleTest` starts a Spring Boot slice scoped by module to test beans and integration behavior; the bootstrap mode governs which dependencies enter the context. `Scenario` supports testing asynchronous events, while `@SpringBootTest` is reserved for behaviors requiring the whole application. Combining test layers according to the question being answered helps a modular monolith preserve both clean boundaries and reliable runtime behavior.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — `Scenario`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith API — `ModuleSlicing`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ModuleSlicing.html)
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
