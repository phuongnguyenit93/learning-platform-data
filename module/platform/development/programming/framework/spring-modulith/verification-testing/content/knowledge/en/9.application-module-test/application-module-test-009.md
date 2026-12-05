# ReplaceWithMocks and Isolating Module Dependencies in Spring Modulith

## 1. Why Replace Dependencies with Mocks?

Suppose a Spring Boot application is split into application modules `order`, `inventory`, `payment`, and `notification`. When testing order-placement business logic, the `order` module may need to call a public API of `inventory` to check whether a product is in stock. However, testing order rules does not necessarily require spinning up an inventory database or bootstrapping every `inventory` bean.

With `@ApplicationModuleTest`, Spring Modulith can bootstrap **only the module under test** using the default `STANDALONE` mode. If an `order` service needs to inject a bean from a module outside that scope, `ApplicationContext` creation can fail with `UnsatisfiedDependencyException`. We can **replace external module dependencies with a Mockito mock** to focus on testing `order`'s real beans and behavior.

The term **ReplaceWithMocks** in this lesson's title describes *the technique of replacing dependencies with mocks*. It is **not** a `@ReplaceWithMocks` annotation nor a `replaceWithMocks` attribute in Spring Modulith. The public API documented by Spring Modulith is Spring Test's `@MockitoBean` (or `@MockBean` in older Spring Boot versions). <https://docs.spring.io/spring-modulith/reference/testing.html>

This is a core skill in the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum: verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and using CI quality gates to catch invalid dependencies or regressions.

After this lesson, you will be able to choose the right beans to mock, perform stubbing/verification, compare mocking against bootstrapping multiple modules, and recognize the limits of mock-based tests.

## 2. Dependency Model and Module Test Scope

Consider valid dependencies among application modules:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    O --> P[payment]
    N[notification] --> O
```

Arrow convention `A → B`: module **A depends on B**. `inventory` and `payment` are direct dependencies of `order`; `notification` instead depends on `order`, so it is not in the outgoing dependency tree from `order`.

When the test class resides in package `com.example.shop.order`, common options are:

| Configuration | Business beans loaded per module | How `order` dependencies are handled |
| --- | --- | --- |
| `@ApplicationModuleTest` | Only `order` (`STANDALONE`) | Supply mocks/fakes for external APIs if `order` beans require them |
| `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` | `order`, `inventory`, `payment` | Use real implementations from direct dependencies |
| `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` | `order` plus all direct/transitive dependencies | Test flows collaborating across multiple modules |
| `STANDALONE` + `@MockitoBean` | Still scans only `order` application beans; mock is added to test context | Control external module responses to test `order` behavior |

**Module scope does not mean classpath removal.** The `InventoryAvailability` type remains on the classpath so `OrderService` compiles and declares its constructor dependency. In `STANDALONE`, the implementation in `inventory` is normally not component-scanned; `@MockitoBean` supplies a mock bean so Spring can inject it.

Aside from business beans, Spring Boot Test can still instantiate infrastructure beans such as `ApplicationEventPublisher`, transaction managers, or beans from test configuration. Scoping by module does not mean the context contains solely beans declared inside the `order` package.

## 3. How Does `@MockitoBean` Work?

Spring Framework 6.2+ provides `org.springframework.test.context.bean.override.mockito.MockitoBean`. This annotation integrates with Spring TestContext, using Mockito to register or replace beans in the test's `ApplicationContext`:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderIntegrationTests {
    @MockitoBean InventoryAvailability inventory;
}
```

There are two distinct cases to understand:

1. **No real bean exists in the test context:** Typical for external module dependencies in `STANDALONE`. `@MockitoBean` uses the default **REPLACE_OR_CREATE** strategy, so Spring creates a mock bean of the declared type and injects it into the module under test.
2. **A real bean already exists in the test context:** For instance, a test loading `inventory` via `DIRECT_DEPENDENCIES`. `@MockitoBean` can replace the real bean with a mock. In that case, the test no longer proves the real behavior of the replaced implementation.

| Capability | `@MockitoBean` | `@MockitoSpyBean` | `@TestBean` |
| --- | --- | --- | --- |
| Creates or replaces bean with Mockito mock | Yes | No; spies wrap an existing real bean | Does not use Mockito; uses a bean from a factory method |
| Invokes real behavior by default | No | Yes, unless stubbed | Depends on fake implementation |
| Suitable for external module dependencies in `STANDALONE` | **Yes** | Usually no, because the real bean is absent | Can be used to supply a fake |
| Easy call/argument verification | `then(mock).should()` | Yes | Requires custom observation logic |
| Risk if misused | Test hardcodes responses and misses bugs in the real implementation | May trigger side effects from real methods | Fake may drift from the real contract |

`@MockitoBean(enforceOverride = true)` switches to the **REPLACE** strategy: a matching bean must already exist in the context. Therefore, do not use this option to mock an `inventory` implementation that is **not loaded** in a `STANDALONE` `order` test.

> **Versions:** `@MockitoBean` arrived in Spring Framework 6.2, typically paired with Spring Boot 3.4+ or newer compatible stacks. For Spring Boot 3.3 and earlier, examples may require `org.springframework.boot.test.mock.mockito.MockBean`. `@MockBean` was deprecated in Spring Boot 3.4 and replaced by `@MockitoBean` in newer stacks; follow your project's BOM and actual versions.

## 4. Complete Example: Isolating `order` from `inventory`

We will build real order business logic while replacing the inventory API with a mock. The example uses Java 17+, compatible Spring Boot / Spring Modulith versions, JUnit Jupiter, AssertJ, and Mockito.

### 4.1. Example structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── InventoryAvailability.java       # Public API
│   │   └── InventoryAvailabilityService.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderPlaced.java
│   └── payment/
└── test/java/com/example/shop/
    ├── order/
    │   ├── OrderIsolatedModuleTests.java
    │   └── OrderWithInventoryTests.java
    └── ModuleArchitectureTests.java
```

With Maven, the required Spring Modulith test dependency is:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

In a real project, you also need the Spring Boot test starter and a compatible Spring Modulith BOM—for instance, managing test dependencies through the application's dependency management.

Root configuration class `ShopApplication.java`:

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

### 4.2. Public API of `inventory`

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

This interface sits in the **root package of the `inventory` module**, making it the module's public API under default conventions. The `order` module does not need to import classes inside `inventory.internal`.

Real implementation, used for the integration test in the next section:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryAvailabilityService implements InventoryAvailability {
    @Override
    public boolean available(String sku, int quantity) {
        // Illustrated with hardcoded data; real systems typically use a repository.
        return "SKU-READY".equals(sku) && quantity <= 5;
    }
}
```

### 4.3. Real bean in the `order` module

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
import com.example.shop.inventory.InventoryAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderService(InventoryAvailability inventory,
                        ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }
        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

`OrderService` is a real bean of the `order` module. It knows the `InventoryAvailability` **API** of `inventory`, without knowing the implementation or database setup of the external module. When `@ApplicationModuleTest` runs in `STANDALONE` without a bean providing `InventoryAvailability`, `OrderService` fails to instantiate. That is where we intentionally supply a mock.

### 4.4. `STANDALONE` module test using a mock

File `src/test/java/com/example/shop/order/OrderIsolatedModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest // Default: BootstrapMode.STANDALONE
class OrderIsolatedModuleTests {

    @Autowired OrderService orders;
    @MockitoBean InventoryAvailability inventory;

    @Test
    void acceptsOrderWhenInventorySaysAvailable(PublishedEvents events) {
        given(inventory.available("SKU-01", 2)).willReturn(true);

        UUID orderId = orders.place("SKU-01", 2);

        assertThat(orderId).isNotNull();
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
        then(inventory).should().available("SKU-01", 2);
    }

    @Test
    void rejectsOrderWhenInventorySaysUnavailable(PublishedEvents events) {
        given(inventory.available("SKU-OUT", 1)).willReturn(false);

        assertThatThrownBy(() -> orders.place("SKU-OUT", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        then(inventory).should().available("SKU-OUT", 1);
    }
}
```

**What does this test prove?**

1. `@ApplicationModuleTest` bootstraps the `order` module, injecting the **real** `OrderService` and Spring's event infrastructure.
2. `@MockitoBean` creates a mock `InventoryAvailability` inside the test context, satisfying `OrderService`'s constructor without loading the real `InventoryAvailabilityService`.
3. `given(...).willReturn(...)` defines responses from the external dependency, proactively testing both in-stock and out-of-stock branches.
4. `then(...).should()` verifies the external API was called with the exact expected SKU and quantity.
5. `PublishedEvents` verifies one event is emitted for a succeeded order and **no event** is emitted when the order is rejected.

This example initializes no inventory repository and tests no real stock algorithm. It verifies **how the `order` module reacts to `inventory`'s contract**. Ensuring `inventory` computes accurate real-world stock is the responsibility of dedicated tests in that module.

## 5. When Is Mocking Right vs. Loading Real Dependencies?

A practical rule of thumb is asking: *Does this test's outcome need to prove that the external module's implementation works properly?*

| Test goal | Recommended option | Evidence gained |
| --- | --- | --- |
| Check whether `order` rejects orders when inventory reports out of stock | `STANDALONE` + mock | `order` handling rules and outgoing API calls |
| Check whether `order` calls the real `inventory` service | `DIRECT_DEPENDENCIES` | Direct integration and real wiring between the two modules |
| Check whether inventory queries/JPA work correctly | `inventory` module test with test datasource | Real queries, mappings, transactions, and repository logic |
| Check a multi-module flow with transitive dependencies | `ALL_DEPENDENCIES` when needed | Collaboration of modules along the dependency tree |
| Check a listener in a module depending **on** `order` | Include the listener module or write a dedicated integration test | Event processing outcomes; requires state assertions or `Scenario` |

Using `InventoryAvailabilityService` from section 4, we can write a test with real beans:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderWithInventoryTests {

    @Autowired OrderService orders;

    @Test
    void placesOrderUsingRealInventoryService() {
        UUID id = orders.place("SKU-READY", 3);
        assertThat(id).isNotNull();
    }
}
```

No `@MockitoBean` is declared here: the context is allowed to load the real implementation of the direct dependency `inventory`. If this test needs databases, migrations, or brokers used by `inventory`, the test runner must supply the corresponding infrastructure. Such an integration test verifies the real contract better, at the cost of broader scope and potentially slower execution.

**Do not let mocks create false confidence.** If both `order` and `inventory` change how `sku` is interpreted while the `order` test keeps stubbing the old answer, mock tests can remain green. Therefore, pair isolated tests with real module-API tests or contract tests whenever contracts evolve.

## 6. Isolating the Right Integration Points: Public APIs, Adapters, and Events

Mocks are most valuable at **valid boundaries** between two modules. Ideal spots are public interfaces/APIs exposed by another module or outbound ports calling external systems (payment gateways, email senders, HTTP clients).

```mermaid
flowchart LR
    subgraph O[order: module under test]
        S[Real OrderService]
    end
    S --> API[Public InventoryAvailability]
    API -->|STANDALONE| M[Mockito mock in test context]
    API -->|DIRECT_DEPENDENCIES| R[Real InventoryAvailabilityService]
```

Never mock `OrderService` and claim the `order` module's business logic was tested: doing so eliminates the very component under verification. Similarly, mocking `order`'s internal repository may fit a service test, yet that test does not exercise JPA queries, entity mappings, or real transactions. If persistence testing is the goal, run the real repository against a test database.

For communication **via domain events**, the publishing module need not know which modules listen to the event. `@ApplicationModuleTest` with `PublishedEvents` lets you verify emitted events without mocking external listeners. If you want to verify an asynchronous listener finished processing, load the listener module and use `Scenario` or real state checks; mocking event listeners cannot substitute for testing the event-handling pipeline.

## 7. Advanced `@MockitoBean` Scenarios

### 7.1. Multiple beans implementing the same interface

When multiple implementations of the same interface exist in the **context under test**, `@MockitoBean` must locate the exact bean to replace. Use `@Qualifier`, bean names, or the `name` attribute to avoid ambiguity:

```java
// Illustrative example when a bean named "externalPaymentClient" exists in context.
@MockitoBean(name = "externalPaymentClient")
PaymentClient externalPaymentClient;
```

This assumes `PaymentClient` exists in the project with a matching bean. Without clearly identifying the replacement target, tests can fail due to multiple candidates or register extra unintended mocks. Spring Test also uses qualifiers/field names as part of context cache keys; keep naming consistent across test classes sharing mocks to avoid unnecessary extra cached contexts.

### 7.2. `enforceOverride = true`

```java
// Makes sense only if the bean already exists in the context and must be replaced.
@MockitoBean(enforceOverride = true)
PaymentClient paymentClient;
```

By default, `@MockitoBean` creates a bean if no real one exists. `enforceOverride = true` requires an existing bean, useful for catching configuration that accidentally failed to load the target bean. **Do not use it for an external module API intentionally absent in `STANDALONE`**: the enforcement check will fail startup as designed.

### 7.3. Spies vs. mocks

`@MockitoSpyBean` wraps a real bean, delegating to real methods unless stubbed, and requires exactly one matching bean to wrap. In tests isolating external modules, spies are usually unsuitable because the real implementation is not loaded. Furthermore, stubbing a spy with `when(spy.method())` can accidentally invoke the real method; prefer `doReturn(...).when(spy)...` to avoid side effects.

### 7.4. Mock lifecycle across test methods

Mockito mocks in Spring Test reset according to annotation/test support rules; avoid relying on stubbing history or invocation counts across `@Test` methods. Each test should set up its own `given(...)`, execute one action, and verify relevant interactions. Avoid self-managed `static` mocks or calling `Mockito.mock(...)` outside the container while expecting Spring injection without bean registration.

## 8. Alternatives When Avoiding Mockito: `@TestBean` and Fakes

When you need a fake implementation with deterministic rules, Spring Framework 6.2+ supports `@TestBean`. Unlike `@MockitoBean`, the bean instance is created by a **static factory method**. Example in the same `order` layout:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.convention.TestBean;

@ApplicationModuleTest
class OrderWithFakeInventoryTests {

    @Autowired OrderService orders;
    @TestBean InventoryAvailability inventory;

    static InventoryAvailability inventory() {
        return (sku, quantity) -> "SKU-FAKE".equals(sku)
                && quantity <= 10;
    }

    @Test
    void acceptsFixtureSku() {
        assertThat(orders.place("SKU-FAKE", 2)).isNotNull();
    }
}
```

In this example, the factory method matches the `inventory` field name and returns a compatible interface. This provides a reusable fake suitable for fixture-driven tests. Like `@MockitoBean`, `@TestBean` defaults to **creating a bean if none exists**, while `enforceOverride = true` should only be used when a real bean is guaranteed in context.

The choice is not "mocks are always better than fakes" or vice versa. Mockito excels when varying responses per test case and verifying calls; fakes help model repeatable rule sets cleanly. Both must honor the public API contract.

## 9. Diagnosing Dependency Replacement Errors

| Symptom | Causes to inspect | Resolution |
| --- | --- | --- |
| `UnsatisfiedDependencyException` for external module API | Missing `@MockitoBean`, fake, or real module not loaded | Declare a mock of the exact type in the module test, or choose a suitable integration mode |
| `@MockitoBean` fails to compile | Spring Framework / Spring Boot version is too old or wrong import | Check version; use `@MockBean` if supported by the older stack |
| Real bean is still called instead of mock | Mocked wrong type/name, injected wrong bean, or manually instantiated outside Spring | Inspect `@Qualifier`, bean origin, and constructor injection |
| Error with multiple beans of same type | Multiple candidates without specifying which bean to replace | Specify bean name or valid qualifier |
| `enforceOverride = true` reports no bean found | In `STANDALONE`, external module bean is absent by design | Drop `enforceOverride` for newly created mocks, or load real bean if replacement is intended |
| Mock unexpectedly returns `false`, `null`, or `0` | Mockito returns default values when unstubbed | Configure `given(...)` for exact arguments; verify calls with `then(...)` |
| Tests pass yet real integration fails | Only tested simulated responses, not the real implementation | Add `DIRECT_DEPENDENCIES` tests, contract tests, or integration environment tests |
| Order-dependent or flaky tests | Shared mock outside Spring Test lifecycle, unisolated data/side effects | Stub per test; isolate fixtures and avoid shared static state |
| CI reports module boundary violation | `order` calls internal API or forbidden dependency | Fix architecture and run `ApplicationModules.verify()`; mocks never legalize invalid dependencies |

To inspect bootstrap scope, enable Spring Modulith logging in test config:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Read logs for target module and scanning scope; use `ApplicationContext.getBeansOfType(...)` when confirming whether real/mock beans were registered. Note that Mockito-created mock types can be present even when another module's real implementation is absent from the context.

## 10. Mocks and Architecture Verification in CI

A mock-based module test can pass whenever the module under test behaves properly for simulated responses. However, it **does not** verify all dependency rules or the correctness of external module implementations. Keep an independent architecture verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void checksModuleDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches violated module constraints, such as depending on an unexposed internal package. `@ApplicationModuleTest` also defaults to `verifyAutomatically = true`, yet a dedicated test creates an **unmistakable quality gate** even if a pipeline selectively runs only a subset of module tests.

A balanced CI verification chain can include:

1. **Architecture tests:** verify `ApplicationModules` boundaries and dependency rules.
2. **Isolated module integration tests:** `STANDALONE` with `@MockitoBean` for external module APIs; test business branches, API call arguments, and published events.
3. **Dependent module implementation tests:** verify real `inventory` logic, repositories, and transactions against test data.
4. **Selected cross-module integration tests:** `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` for critical flows, using databases, brokers/Testcontainers as needed.

With Maven/Gradle, JUnit tests can run in CI via `./mvnw test` or `./gradlew test` depending on the project. If any critical boundary or behavioral check fails, the quality gate must fail the build. **Never widen every module test just to silence missing-bean errors** without inspecting root causes and intended test scope.

## 11. Practice Exercises

1. Given `order → inventory`, place a test in `com.example.shop.order`. Try running `@ApplicationModuleTest` when `OrderService` requires `InventoryAvailability` without declaring a mock. Read the context startup root cause.
2. Add `@MockitoBean InventoryAvailability`. Write test cases for in-stock, out-of-stock, and invalid inputs; verify `available(sku, quantity)` interactions and `OrderPlaced` event count.
3. Replace `@MockitoBean` with `@TestBean` providing an inventory fake; note differences in stubbing and verification.
4. Enable `@MockitoBean(enforceOverride = true)` in a `STANDALONE` test, then explain why it fails when the implementation resides in an unloaded external module.
5. Run `DIRECT_DEPENDENCIES` without the mock to use the real `InventoryAvailabilityService`; compare test scope and what defects each catches.
6. Make an `order` service depend on a class inside `inventory.internal`. Even if mocking lets the test pass, run `ApplicationModules.verify()` to check whether that dependency is valid.
7. Add a JPA repository to `inventory`, use a test database, and explain which kinds of defects an `order` mock test cannot catch.

**Takeaway:** "ReplaceWithMocks" is the technique of **providing mocks at module boundaries**, not a Spring Modulith API name. Combine `@ApplicationModuleTest` in `STANDALONE` mode with `@MockitoBean` to test the target module's behavior without loading external dependency implementations. Choose `DIRECT_DEPENDENCIES` or dedicated integration tests when real beans are required, and always pair them with `ApplicationModules.verify()` and CI quality gates to protect architectural boundaries.

### References

- [Spring Modulith Reference — Integration Testing Application Modules, Dealing with Efferent Dependencies](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework Reference — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework Reference — `@TestBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-testbean.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
