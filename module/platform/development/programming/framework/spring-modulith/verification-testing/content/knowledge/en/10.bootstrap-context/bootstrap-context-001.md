# Which ApplicationContext Is Created in a Module Test?

## 1. Core Answer

In Spring Modulith, a test class annotated with `@ApplicationModuleTest` initializes **a Spring Boot `ApplicationContext` scoped to the application slice selected along module boundaries**. The module containing the test class is the starting point. Which application modules are included in the context depends on `BootstrapMode`:

- **`STANDALONE` (default):** only the module under test.
- **`DIRECT_DEPENDENCIES`:** the module under test and the modules it directly depends on.
- **`ALL_DEPENDENCIES`:** the module under test and all of its direct and transitive dependencies.

Saying “only the module under test” refers to **the scope of selected business components**. The context can still contain infrastructure beans, Spring Boot auto-configurations, test support beans, and beans provided by the test itself. Therefore, `@ApplicationModuleTest` neither creates a container holding exclusively the classes in a single package, nor does it bootstrap the entire application by default like a typical integration test using `@SpringBootTest`.

The goal of this lesson is to determine precisely *where the context is bootstrapped from, which modules it contains, and why a bean is present or absent*, and then use that understanding to test modules, events, and data integration while preserving architectural boundaries.

## 2. How Spring Modulith Identifies the Module Under Test

Consider the following sample application structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                 // @SpringBootApplication
├── orders/                              // orders module
│   ├── OrderService.java
│   └── OrderPolicy.java
├── catalog/                             // catalog module
│   └── CatalogApi.java
└── pricing/                             // pricing module
    └── PricePolicy.java

src/test/java/com/example/shop/
└── orders/
    └── OrdersModuleTest.java            // @ApplicationModuleTest
```

With the standard module layout, direct sub-packages of the root application package represent modules. Because `OrdersModuleTest` resides in the `com.example.shop.orders` package, Spring Modulith selects `orders` as the **module under test**. Spring Boot still needs to locate the appropriate application bootstrap configuration (such as `ShopApplication` in the root package) to set up the context and auto-configuration.

You can think of the sequence as follows:

1. Spring Test and Spring Boot prepare the context bootstrapping process for the test class.
2. Spring Modulith uses the application module model to determine the module containing the test class and the modules allowed in scope according to `mode`.
3. Application components belonging to the selected scope are registered in the context; Spring Boot and the test configuration may contribute the corresponding infrastructure beans.
4. Spring instantiates beans, injects dependencies, and runs initialization lifecycle callbacks. If a bean requires a collaborator that does not exist in the context, startup can fail *before any `@Test` method runs*.

This is not about starting a separate child `ApplicationContext` per package. Each test configuration receives **one context matching its bootstrap scope**, and Spring Test can cache/reuse the context across test classes with compatible configurations.

## 3. How the Three Bootstrap Modes Determine Context Contents

Suppose the dependency graph recognized by Spring Modulith is:

```mermaid
flowchart LR
    O[orders] --> C[catalog]
    C --> P[pricing]
    S[shipping]
```

In this diagram, `orders` calls APIs published by `catalog`; `catalog` uses `pricing`. `shipping` is independent of the branch under test. Arrows indicate the direction of **a module depending on another module**, not chronological event flow.

| Mode | Application modules in context when testing `orders` | What to watch out for |
| --- | --- | --- |
| `STANDALONE` | `orders` | `catalog`, `pricing`, and `shipping` are not included as business modules. If `OrderService` requires a bean from `catalog`, you need to replace that dependency or choose another mode. |
| `DIRECT_DEPENDENCIES` | `orders`, `catalog` | Does not automatically include `pricing`. If a bean in `catalog` requires a bean from `pricing`, startup can still fail. |
| `ALL_DEPENDENCIES` | `orders`, `catalog`, `pricing` | Includes the transitive dependency chain. `shipping` is still excluded—it is not brought in simply because it exists in the same application. |

**Key distinction:** `DIRECT_DEPENDENCIES` evaluates the **module graph**, not a mechanism where Spring walks the entire constructor chain and infinitely pulls in missing beans. On the other hand, `allowedDependencies` rules exist to enforce architectural constraints; declaring a module as an allowed dependency does not mean its beans will always appear in `STANDALONE`.

### Selecting the Mode in Test Code

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest // equivalent to mode = BootstrapMode.STANDALONE
class OrdersStandaloneTest {

    @Test
    void moduleBootstraps() {
        // If the context boots, execution reaches here.
    }
}

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithDirectDependenciesTest {

    @Test
    void directDependenciesBootstrap() {
    }
}

@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersWithAllDependenciesTest {

    @Test
    void transitiveDependenciesBootstrap() {
    }
}
```

The three classes above illustrate the three configuration options; in a real project, pick one mode based on the objective of each test. A “context loads” test is useful as an initial configuration check, but you should add business assertions to prevent behavioral regressions.

## 4. Directly Verifying Which Beans Are in the Context

Suppose we have an internal component that does not need to call other modules:

```java
package com.example.shop.orders;

import org.springframework.stereotype.Component;

@Component
class OrderPolicy {

    boolean accepts(int quantity) {
        return quantity > 0;
    }
}
```

The test class can inject the `ApplicationContext` itself to inspect component scope:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersContextTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    OrderPolicy orderPolicy;

    @Test
    void loadsTheModuleBeanAndItsBehavior() {
        assertThat(context.getBeanNamesForType(OrderPolicy.class)).isNotEmpty();
        assertThat(orderPolicy.accepts(2)).isTrue();
        assertThat(orderPolicy.accepts(0)).isFalse();
    }
}
```

In this example application—**without declaring any extra bean or mock for `CatalogApi`**—you can add the assertion `assertThat(context.getBeanNamesForType(CatalogApi.class)).isEmpty()` to observe that the `catalog` module is not loaded in `STANDALONE` mode. However, do not draw conclusions about boundaries based solely on the total bean count in the context: beans added by auto-configuration or `@TestConfiguration` do not count as another “business module”.

In addition to inspecting `ApplicationContext`, you can review Spring Modulith Test startup logs to cross-check the bootstrapped module and the test's `mode`. When troubleshooting, check the test package, the module dependency graph, and any beans registered via test configuration.

## 5. Why `STANDALONE` Can Report Missing Beans

Suppose `OrderService` receives a public API from the `catalog` module via its constructor:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogApi;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final CatalogApi catalog;

    OrderService(CatalogApi catalog) {
        this.catalog = catalog;
    }

    // Order processing methods using catalog...
}
```

When running the default `@ApplicationModuleTest`, the `OrderService` component from `orders` is selected, while the `CatalogApi` implementation belonging to `catalog` is not. Spring may throw `UnsatisfiedDependencyException` due to the missing `CatalogApi` bean. This is a useful signal: **the component under test reaches outside the context boundary**.

There are three ways to handle this depending on your goal:

| Testing goal | Approach |
| --- | --- |
| Verify only `orders` logic | Keep `STANDALONE`; provide a test double/mock for `CatalogApi` at the module boundary. For example, use `@MockitoBean` on supported Spring Test versions; on older stacks, you may encounter Spring Boot's `@MockBean`. |
| Test real interaction between `orders` and `catalog` | Choose `DIRECT_DEPENDENCIES` when the module graph and required bean configuration allow it. |
| Test flows requiring transitive dependencies | Choose `ALL_DEPENDENCIES`, and explicitly assert the expected integration behavior. |

Do not automatically switch every test with a startup failure to `ALL_DEPENDENCIES`: a larger context can mask inappropriate dependencies and make tests slower and harder to isolate. Conversely, mocking every collaborator in every test will miss real integration configuration bugs. Choose the scope based on what the test needs to prove.

If an error originates from a bean belonging to an unexpected module in the context, check `@Import`, `@TestConfiguration`, manually registered beans, and component-scanning settings. Those configurations can introduce beans outside the selected module scope.

## 6. Module Test Context and Data, Event, and Integration Testing

**Database.** `@ApplicationModuleTest` still leverages Spring Boot's configuration capabilities. When Spring Data/JPA, a DataSource, or corresponding configuration is present, the context can initialize repositories, the entity manager, and the data connections required for the slice under test. Whether you use a real database, an in-memory database, or Testcontainers depends on the dependencies, profiles, test configuration, and infrastructure your project sets up; the `@ApplicationModuleTest` annotation by itself does not guarantee an isolated database or automatic data cleanup between tests. Check transactions, schema/migrations, and data-cleanup strategies according to your integration goals.

**Events.** A module test can verify that module logic *publishes* domain events or application events. Spring Modulith Test provides utilities such as `PublishedEvents` and `Scenario` to support testing event-driven interactions. However, a listener in a module outside the bootstrap scope will not appear automatically just because its event is published. When you need to observe another module *receiving and handling* an event, you must choose a bootstrap scope that includes that listener or write a separate integration test.

**Integration via module APIs.** `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` modes are useful when you need to test the real wiring of beans across multiple modules. However, context scope is a per-test choice; it does not replace verifying that module dependency directions are architecturally valid.

Example of two complementary test layers:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void moduleDependenciesRespectTheArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The snippet above **analyzes the module model and verifies architectural rules**; it does not prove every bean can actually be instantiated in a Spring context. Conversely, `@ApplicationModuleTest` verifies bootstrapping the selected application slice and behavior within that context; a test that boots successfully is not sufficient to assert that all dependency rules are valid. A solid CI quality gate should run both architecture verification with `ApplicationModules` and the relevant module tests, alongside any necessary data/event tests.

## 7. Diagnostic Workflow When the Context Behaves Unexpectedly

When a module test fails during bootstrap or pulls in too many beans, check in this order:

1. **Identify the target module:** Which package is the test class in? Does that package belong to the module you intend to test? Did Spring Boot locate the right root application configuration class?
2. **Check `BootstrapMode`:** Is it at the default `STANDALONE`, or expanded to `DIRECT_DEPENDENCIES` / `ALL_DEPENDENCIES`?
3. **Trace dependency directions:** Which modules does the module under test directly depend on, and what do those modules depend on in turn? Does `DIRECT_DEPENDENCIES` omit a transitive dependency needed by a bean being initialized?
4. **Inspect the root exception:** `NoSuchBeanDefinitionException` or `UnsatisfiedDependencyException` usually points to a missing bean; DataSource, migration, or broker errors typically relate to test infrastructure configuration.
5. **Check additional configuration:** Are `@Import`, fake/mock beans, profiles, auto-configuration, or test configurations adding or overriding any beans?
6. **Align assertions with the test level:** Single-module tests prove internal logic/constraints; multi-module tests prove integration; `ApplicationModules.verify()` verifies architectural dependencies.

### Common Misconceptions

| Claim | Accurate interpretation |
| --- | --- |
| “`@ApplicationModuleTest` loads the entire application.” | Only the application module scope selected by `mode`, plus appropriate infrastructure/test configuration beans. |
| “`STANDALONE` means the context has no beans outside the module package.” | Auto-configurations, Spring infrastructure, test configurations, or test mocks can still be present. |
| “`DIRECT_DEPENDENCIES` loads all dependencies of every bean.” | This mode only includes **direct** module dependencies according to the module model. |
| “If the module test passes, the architectural boundaries are valid.” | You still need to verify the architecture with `ApplicationModules.verify()` and your designed dependency rules. |
| “When an event is published, listeners in every module run.” | The listener must be present in the context or tested in a separate integration test. |

## 8. Self-Check Exercise

Given the graph `orders → catalog → pricing` and an independent `shipping` module, answer before running tests:

1. Which application modules will a test in the `orders` package annotated with `@ApplicationModuleTest` (no `mode` specified) select?
2. Can that test inject the `CatalogApi` bean implementation from the `catalog` module without additional configuration?
3. Does switching to `DIRECT_DEPENDENCIES` guarantee that a `catalog` bean requiring `PricePolicy` from `pricing` will be created successfully?
4. Which mode includes `pricing`, and does that mode automatically include `shipping`?
5. Which check detects an illegal module dependency relationship even when all Spring beans still instantiate cleanly?

**Answer key:** (1) `orders`; (2) no, under normal configuration if the bean is only provided in the `catalog` module—you need a test double or an expanded scope; (3) no; (4) `ALL_DEPENDENCIES`, and it does not automatically include `shipping`; (5) architecture verification via `ApplicationModules.of(ShopApplication.class).verify()`.

**Takeaway:** The question “which `ApplicationContext` is created?” must be answered by **the module containing the test + `BootstrapMode` + the active Spring Boot/test configuration**. Once you identify these three factors, you can keep the context small enough to test boundaries or expand it intentionally for integration testing without losing the ability to catch regressions.
