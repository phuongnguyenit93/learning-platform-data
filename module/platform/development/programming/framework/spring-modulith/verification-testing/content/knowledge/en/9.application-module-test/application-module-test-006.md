# DirectBootstrap and Selecting Direct Configuration When Testing Spring Modulith

## 1. Setting the Stage: What Needs to Be Controlled During Bootstrap?

A Spring Modulith application may contain modules like `order`, `inventory`, `catalog`, `payment`, and `notification`. When running integration tests for `order`, we must decide **which module is the test target**, **which dependent modules to load**, and **which application configuration Spring Boot should use**. These choices directly affect the beans created in `ApplicationContext`, the success of dependency injection, and the scope of defects the test can catch.

The topic uses the term **DirectBootstrap** to refer to selecting bootstrap configuration directly. It is important to be precise about naming: in Spring Modulith's public API, **there is no standard annotation or `BootstrapMode` named `@DirectBootstrap` or `DirectBootstrap`**. The configuration supported by Spring Modulith is `@ApplicationModuleTest` with attributes such as `mode`, `module`, `classes`, and `extraIncludes`. When you want to load **direct dependencies** of the target module, the exact enum constant is `BootstrapMode.DIRECT_DEPENDENCIES`.

In the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, this selection capability supports verifying architectural boundaries with `ApplicationModules`, testing modules, events, and databases, and setting up CI quality gates to detect invalid dependencies or regressions.

After this lesson, you will know how to:

- Distinguish **selecting the target module**, **choosing the dependency loading mode**, and **specifying the Spring Boot configuration class**.
- Write tests with `BootstrapMode.DIRECT_DEPENDENCIES` to test a module together with its direct dependencies.
- Use `module` and `classes` when the test class sits outside an application module's package.
- Choose `@MockitoBean`, `extraIncludes`, or an additional test configuration for specific needs.
- Diagnose missing bean errors and verify bootstrap scope using logs, assertions, and `ApplicationModules.verify()`.

## 2. Mental Model: Four Distinct Decisions

Suppose the application has the following dependency graph:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    O --> P[payment]
    N[notification] --> O
```

The arrow `A → B` means **A depends on B**. `order` directly depends on `inventory` and `payment`; `catalog` is a transitive dependency of `order` through `inventory`. Conversely, `notification` depends on `order`, so it is not a dependency of `order`.

When organizing a module test, separate four decisions:

| Decision | Mechanism | Question answered |
| --- | --- | --- |
| **Target module** | Test class package; or `module = "order"` | Which business module does this test belong to? |
| **Dependency depth** | `mode = BootstrapMode.…` | Should only the module load, direct dependencies, or the entire dependency tree? |
| **Specific extra modules** | `extraIncludes = { "..." }` | Is there a module outside the `mode`-selected set that the scenario needs? |
| **Spring Boot configuration** | `classes = ShopApplication.class`, profiles, and test configuration as needed | Which root configuration and test infrastructure should Spring Boot use? |

These options can be combined, yet **they do not replace one another**. For example, `classes = ShopApplication.class` specifies the Spring Boot configuration entry point; it does not mean every bean from every module is included in the module test context.

## 3. `DIRECT_DEPENDENCIES`: Directly Loading Nearest Dependencies

Spring Modulith provides three bootstrap modes:

| Value | For a test in `order` on the graph above | Meaning |
| --- | --- | --- |
| `STANDALONE` *(default)* | `order` | Target module only |
| `DIRECT_DEPENDENCIES` | `order`, `inventory`, `payment` | Target and modules it **directly** depends on |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `payment`, `catalog` | Target and the entire **outgoing** dependency tree |

None of these three modes automatically includes `notification`, because `notification → order` goes in the reverse direction. The table lists **application modules**; Spring Boot may still instantiate infrastructure, auto-configuration, and test-configuration beans.

To select direct dependency loading:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {
    // Runs @Test methods with real beans from order and order's direct dependencies.
}
```

The `value` attribute is an alias for `mode`, so some projects write the shorthand `@ApplicationModuleTest(BootstrapMode.DIRECT_DEPENDENCIES)`. Using `mode = ...` makes the intent easier to read. Do not declare both `value` and `mode` with conflicting values.

### Why is `DIRECT_DEPENDENCIES` useful?

This mode helps when a test needs the **real implementation** of a public API from an adjacent module. For example, an `order` service calls `InventoryAvailability` in `inventory`: the test verifies the contract between both modules without initializing the entire system.

However, if the `inventory` bean in turn requires injecting a bean from `catalog`, `DIRECT_DEPENDENCIES` does not automatically bring `catalog` in. The context may then fail with a missing bean even when the module relationship is valid. Consider mocking deep dependencies, choosing `ALL_DEPENDENCIES` when testing across the full tree, or splitting test scenarios cleanly.

## 4. Complete Example: `order` Using a Real Bean from `inventory`

This example is intentionally minimal to focus on **direct bootstrapping**. In a real project, inventory typically reads from a database within transactions; here an in-memory implementation separates bootstrap issues from infrastructure issues.

### 4.1. Source code structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   └── CheckoutService.java
│   └── inventory/
│       ├── InventoryAvailability.java
│       └── InventoryAvailabilityService.java
└── test/java/com/example/shop/
    └── order/
        ├── CheckoutDirectDependenciesTests.java
        └── CheckoutStandaloneTests.java
```

Place the configuration class in the root application package:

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

The project requires Spring Boot Test / JUnit Jupiter, AssertJ, and Spring Modulith's test starter. With Maven, add the dependency and manage versions with a matching BOM:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 4.2. Public API of the `inventory` module

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku);
}
```

File `src/main/java/com/example/shop/inventory/InventoryAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryAvailabilityService implements InventoryAvailability {

    @Override
    public boolean available(String sku) {
        // Only for illustrating bootstrap testing; not real inventory logic.
        return "SKU-READY".equals(sku);
    }
}
```

The `InventoryAvailability` interface resides in the root package of `inventory`, which is the module's default API surface under standard organization. If an application defines named interfaces or a different module strategy, access rules follow the actual configuration.

### 4.3. `order` module bean depending on that API

File `src/main/java/com/example/shop/order/CheckoutService.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final InventoryAvailability inventory;

    public CheckoutService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    public boolean canCheckout(String sku) {
        return inventory.available(sku);
    }
}
```

Because `CheckoutService` references the `InventoryAvailability` API, the `ApplicationModules` model recognizes the `order → inventory` relationship. Under `STANDALONE`, the implementation bean in `inventory` is not loaded via normal component scanning; under `DIRECT_DEPENDENCIES`, it belongs to the bootstrapped module set.

### 4.4. Testing directly against the real `inventory` implementation

File `src/test/java/com/example/shop/order/CheckoutDirectDependenciesTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class CheckoutDirectDependenciesTests {

    @Autowired CheckoutService checkoutService;

    @Test
    void usesInventoryImplementationFromDirectDependency() {
        assertThat(checkoutService.canCheckout("SKU-READY")).isTrue();
        assertThat(checkoutService.canCheckout("SKU-MISSING")).isFalse();
    }
}
```

This is a **module integration test**, because `order`'s real `CheckoutService` invokes `inventory`'s real implementation. If wiring between the two modules breaks or `InventoryAvailabilityService`'s logic changes and alters results, the test will fail.

This example runs under the bootstrap principles above when the project uses compatible Spring Boot / Spring Modulith versions, has no conflicting configuration, and introduces no external infrastructure dependencies beyond the example. It does not validate complex inventory edge cases, transactions, or database integration.

## 5. Comparing with `STANDALONE` Configuration and Mocking Dependencies

In the same application, if we want to test `order`'s decision logic in isolation when `inventory` reports availability, we can keep `STANDALONE` and replace the external module API with a mock. With Spring Framework 6.2+ and the corresponding Spring Boot stack:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest // Default: STANDALONE
class CheckoutStandaloneTests {

    @MockitoBean InventoryAvailability inventory;
    @Autowired CheckoutService checkoutService;

    @Test
    void usesTheInventoryApiContract() {
        given(inventory.available("SKU-42")).willReturn(true);

        assertThat(checkoutService.canCheckout("SKU-42")).isTrue();
        then(inventory).should().available("SKU-42");
    }
}
```

This test runs with the real `CheckoutService` bean but uses a mock bean for `InventoryAvailability`. It verifies how `order` **calls the API** and handles given return values, without asserting that `inventory`'s implementation works correctly. `@MockitoBean` belongs to newer Spring Test versions; on older Spring Boot versions you can use `@MockBean` if supported.

| What you want to prove | Suitable configuration | Why? |
| --- | --- | --- |
| `order` behavior under simulated inventory responses | `STANDALONE` + `@MockitoBean` | Controls dependency inputs and minimizes startup scope |
| `order` works with the real `inventory` implementation | `DIRECT_DEPENDENCIES` | Requires real beans from the direct dependency |
| `order → inventory → catalog` flow with all real beans | Consider `ALL_DEPENDENCIES` | May require transitive dependencies |
| Listener in `notification` receives `order` event | `extraIncludes` or a dedicated integration test | `notification` depends **on** `order`, so it is not in `order`'s dependency tree |

Choose the mode based on what is being asserted. An `UnsatisfiedDependencyException` in `STANDALONE` does not automatically mean you must switch to `ALL_DEPENDENCIES`.

## 6. Explicitly Specifying `module` and `classes` When Tests Live Outside a Module

If tests are placed in `com.example.shop.order`, Spring Modulith resolves the target module from the package by default. However, some projects group shared tests under `com.example.integrationtests`, **outside** the application module package hierarchy. Starting in **Spring Modulith 1.3**, `@ApplicationModuleTest` supports two helpful attributes:

- **`module`:** the **logical** name of the application module to bootstrap, such as `order`.
- **`classes`:** an alias for `SpringBootTest.classes`, used to specify the Spring Boot configuration class, such as `ShopApplication.class`, when package-based auto-discovery does not apply.

Example of a test class outside the application package tree:

```text
src/test/java/com/example/integrationtests/
└── CheckoutExplicitConfigurationTests.java
```

```java
package com.example.integrationtests;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ShopApplication;
import com.example.shop.order.CheckoutService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    module = "order",
    classes = ShopApplication.class,
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutExplicitConfigurationTests {

    @Autowired CheckoutService checkoutService;

    @Test
    void testsOrderModuleUsingExplicitApplicationConfiguration() {
        assertThat(checkoutService.canCheckout("SKU-READY")).isTrue();
    }
}
```

Each attribute has a distinct role:

1. `module = "order"` selects the **target module**, because package `com.example.integrationtests` is not inside the `order` module.
2. `classes = ShopApplication.class` specifies the **root Spring Boot configuration** so Spring Test can build the context.
3. `mode = BootstrapMode.DIRECT_DEPENDENCIES` adds `inventory` to the set of modules loaded with `order`.

**Do not confuse `classes` with `module`.** Passing `ShopApplication.class` to Spring Boot does not turn the target module into the entire application. Conversely, setting `module = "order"` does not remove the need to specify the configuration class when Spring Boot cannot find `@SpringBootApplication` from the test's location.

When a test already lives in the module package and Spring Boot locates the root configuration normally, explicit configuration can be redundant. Prefer minimal configuration and add attributes only when needed.

## 7. `extraIncludes` and `@Import`: Deliberately Adding What Is Needed

`extraIncludes` accepts the logical names of one or more application modules to load additionally, **regardless of `mode`**. For example, `notification` only depends **back** on `order`; to include it in an event publish/consume test, declare:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    extraIncludes = "notification"
)
class OrderNotificationIntegrationTests {
    // @Test methods verifying event handling needing both order and notification.
}
```

This snippet illustrates scope selection: a real application must have the `notification` module, valid listeners, and appropriate event-processing configuration. `extraIncludes` does not prove a listener completed its work; assert the outcome and consider `Scenario` when waiting for asynchronous processing.

Meanwhile, **`@Import`** is Spring's mechanism to bring a *specific configuration/bean* into the context, rather than instructing Spring Modulith to load an entire application module. For example, if a module test needs a stub adapter in the test environment, define an explicit configuration:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration
class StubInventoryConfiguration {

    @Bean
    InventoryAvailability inventoryAvailability() {
        return sku -> "SKU-FIXTURE".equals(sku);
    }
}
```

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(StubInventoryConfiguration.class)
class CheckoutWithTestConfigurationTests {

    @Autowired CheckoutService checkoutService;

    @Test
    void usesTestSpecificInventoryAdapter() {
        assertThat(checkoutService.canCheckout("SKU-FIXTURE")).isTrue();
    }
}
```

This is one way to provide a test-managed **fake bean**, suitable when stable deterministic behavior is needed. Because `@Import` can add beans outside scanning limits, use it only when you understand how it alters the context. If you simply need to vary dependency responses per test case, `@MockitoBean` is usually more concise.

## 8. Other Direct Configurations and Their Effects

The Spring Test annotations below are frequently combined with `@ApplicationModuleTest`, each addressing a different aspect of configuration:

| Configuration | Role | Does it select the target module or dependencies? |
| --- | --- | --- |
| `@ActiveProfiles("test")` | Selects profiles holding test properties/beans | No; profiles can influence which beans are created |
| `@TestPropertySource` | Supplies or overrides test properties | No; properties can influence auto-configuration |
| `@Import(TestConfig.class)` | Adds specific beans/configurations | Not directly; can introduce out-of-module beans into context |
| `@MockitoBean` | Replaces/supplies mock beans | No; only replaces a dependency that needs isolation |
| `classes = ShopApplication.class` | Specifies Spring Boot configuration class | Does not widen the application module set by itself |
| `module = "order"` | Explicitly selects target module | Yes, for tests outside module packages |
| `mode = DIRECT_DEPENDENCIES` | Loads direct dependency modules | Yes, widens dependency scope |
| `extraIncludes = "notification"` | Loads a specific module by logical name | Yes, adds the specified module |

Example using profiles and properties in a module test:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ActiveProfiles("test")
@TestPropertySource(properties = "app.checkout.strict-validation=true")
@ApplicationModuleTest
class CheckoutWithPropertiesTests {
    // Meaningful only if the application reads app.checkout.strict-validation.
}
```

Setting a property does not turn that value into an assertion. Add `@Test` methods that actually verify the behavioral branch affected by the property. If the test uses repositories or transactions, you must also supply a datasource, migrations, and data; no `mode` setting automatically provides a database.

## 9. Diagnosing Direct Configuration Errors

When the context fails to initialize, inspect the **root cause** in the exception chain to separate architectural errors, bean errors, and infrastructure errors.

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| Unable to resolve module | Test is outside module packages, `module` is empty, or logical name is misspelled | Place test in module package or set the exact `module` (Spring Modulith 1.3+) |
| Spring Boot configuration not found | Test class is outside default configuration discovery scope | Add `classes = ShopApplication.class` or place test in the right package |
| `UnsatisfiedDependencyException` in `STANDALONE` | Required bean lives outside the target module | Mock/fake the external API or use a wider mode if real integration is needed |
| `DIRECT_DEPENDENCIES` still misses a bean | Dependency is in a transitive module or unmet auto-configuration | Inspect dependency graph; fake deeper layers or use `ALL_DEPENDENCIES` with clear intent |
| Test loads unexpected modules | `extraIncludes`, `@Import`, `@ComponentScan`, or test configuration adds beans | Inspect active configurations; narrow scope if needed |
| Test fails on JPA/schema/datasource | Missing database, migrations, or transaction configuration | Set up test infrastructure and isolate data; do not change mode to hide config errors |
| `ApplicationModules.verify()` reports an error | Source code depends on unexposed internal API/module | Fix module boundaries or dependency relationships per architecture design |

To observe bootstrapping, you can enable:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Spring Modulith logs confirm the target module, mode, and selected modules; log formatting may vary across versions. In tests with an injected `ApplicationContext`, you can check specific bean types using `context.getBeansOfType(InventoryAvailability.class)`, though avoid judging boundaries by total bean count because Spring Boot auto-configures many infrastructure beans.

## 10. Combining with Events, Databases, and CI Quality Gates

**Events:** To test that `order` emits an event, using `PublishedEvents` in a `STANDALONE` test may suffice. To verify that a listener in `notification` receives and handles the event, load the listener's module using an appropriate integration configuration, then assert resulting state or use the `Scenario` API for asynchronous processing. Clearly separate **publishing an event** from **successfully handling an event**.

**Databases:** When using the real `inventory` implementation, a repository may require a datasource, transaction manager, schema, and data. `DIRECT_DEPENDENCIES` only scopes application modules; database connectivity must match the test environment (e.g., H2 or Testcontainers depending on compatibility needs). For listeners running in separate transactions, do not assume all side effects roll back with the test's transaction.

**Architecture:** A single successful bootstrap does not replace structural dependency verification. Add an explicit test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects dependencies violating module boundaries. `@ApplicationModuleTest` also defaults to `verifyAutomatically = true` in current APIs, yet an explicit architecture test gives CI an unmistakable quality gate even when a pipeline runs only a subset of integration tests.

A sound CI workflow should run architecture verification, `STANDALONE` tests with business assertions, targeted `DIRECT_DEPENDENCIES` tests checking inter-module contracts, and data/event integration tests requiring dedicated infrastructure. Maven/Gradle projects can run these JUnit tests in the test stage when dependencies and runners are configured properly.

## 11. Exercises and Self-Check Questions

1. Given `order → inventory → catalog`, `order → payment`, `notification → order`, list the loaded modules when a test in `order` runs under each `BootstrapMode`. Why is `notification` absent in `ALL_DEPENDENCIES`?
2. Write a `CheckoutService` using the public `InventoryAvailability` API and a `DIRECT_DEPENDENCIES` test using the real implementation. When should it be replaced by `STANDALONE` + `@MockitoBean`?
3. Move the test class to `com.example.integrationtests`: explain the distinct roles of `module = "order"` and `classes = ShopApplication.class`.
4. Add `extraIncludes = "notification"` to a test in `order`. Why shouldn't this attribute be used merely to bypass an illegal architectural dependency error?
5. Create a fake bean via `@TestConfiguration` and `@Import`; compare it with mocking via `@MockitoBean` in terms of controlling data and behavior.
6. Add a database-backed repository to `inventory`, then describe how to distinguish module bootstrap errors from datasource/schema errors.
7. Intentionally call into an unexposed `internal` package of another module. Run `ApplicationModules.verify()` and explain why changing `mode` does not fix the violation.

**Takeaway:** "DirectBootstrap" in the title refers to **selecting bootstrap configuration directly**, not a standard API name. In Spring Modulith, choose `BootstrapMode.DIRECT_DEPENDENCIES` when you need the target module and its direct dependencies; use `module`/`classes` when explicitly specifying the target module and Spring Boot configuration; use `extraIncludes`, mocks, or test configuration deliberately. Combine behavioral testing, `ApplicationModules` boundary verification, and CI quality gates to control dependencies, events, and regressions.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest` (`mode`, `module`, `classes`, `extraIncludes`)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — `ApplicationModuleTest.BootstrapMode`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.BootstrapMode.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
