# Test Configuration Beans and Where to Declare Them

## 1. The Problem: Where Should Test-Only Beans Be Declared?

When running `@ApplicationModuleTest` in Spring Modulith, a business module often needs collaborators such as a product query port, a time provider, a repository, or an integration adapter. Some collaborators lie outside the scope of the module under test. If Spring cannot find a corresponding bean, the `ApplicationContext` may fail to start before any `@Test` method runs.

Spring Boot's `@TestConfiguration` lets you **register beans dedicated exclusively to testing**: such as a fixed clock, a fake gateway, an in-memory adapter, or fixture configuration. The key point to understand is that **where you place the configuration class and how you import it determine which tests receive those beans**. Putting a class in `src/test/java` does not guarantee Spring loads it; similarly, placing it in a module package does not guarantee it aligns with test boundaries.

In the `SPRING_MODULITH_VERIFICATION_TESTING` learning module, we use this knowledge to test behavior with `@ApplicationModuleTest`, keep architectural boundaries verifiable with `ApplicationModules`, and implement CI quality gates that prevent invalid dependencies or integration regressions.

After this lesson, you should be able to answer four questions: which configuration class creates a test bean, how that class is discovered, whether the module test scope was expanded, and whether the test is verifying real behavior or the behavior of a test double.

## 2. Three Types of Configuration and Their Roles

| Component | Primary role | Typical usage |
| --- | --- | --- |
| `@Configuration` in `src/main/java` | Configures runtime application beans | Configures real services, adapters, repositories, or infrastructure |
| `@TestConfiguration` in `src/test/java` | Provides additional test-specific beans | Fake gateways, fixed clocks, test-specific configuration |
| `@MockitoBean` on a field or test class level | Overrides or creates mocks as supported by Spring Test | Isolates a dependency and defines behavior via Mockito |

`@TestConfiguration` is a specialized variant of `@Configuration`, differing in how Spring Boot processes it during tests. It is designed to **supplement the test configuration alongside the bootstrapped application configuration**. A *top-level* `@TestConfiguration` class is usually not picked up automatically by Spring Boot's default component scan; to use it, you must import it explicitly, for example via `@Import`.

By contrast, a **`static` nested `@TestConfiguration` class inside a test class** is typically detected by Spring Boot and automatically added to that test. This is why two classes both annotated with `@TestConfiguration` produce different results depending on where they are placed.

A bean whose Java type belongs to another module can still be a **test bean** if it is created by the test's `@TestConfiguration`. For instance, a fake bean implementing `CatalogReader` (an API of `catalog`) declared inside an `orders` test does not prove that the real implementation from the `catalog` module was loaded.

### Configuration Class Model

```mermaid
flowchart TD
    T[OrdersModuleTest\n@ApplicationModuleTest] --> B[orders module context]
    T --> N[Nested @TestConfiguration]
    T -.->|@Import| S[Top-level @TestConfiguration]
    N --> X[Fake bean or Clock]
    S --> Y[Shared fake bean]
    B --> O[orders business beans]
    X --> B
    Y --> B
```

In this diagram, the nested configuration is tied to the test class; the top-level configuration requires explicit importing. Created beans are registered into the **same `ApplicationContext` of the test**, not into a separate child container per fake.

## 3. Practical Scenario: Testing the `orders` Module Depending on `catalog`'s API

Suppose the application layout is:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                  // @SpringBootApplication
├── orders/
│   └── CheckoutService.java              // @Service, belongs to orders module
└── catalog/
    ├── CatalogReader.java                // public API of catalog module
    └── DatabaseCatalogReader.java        // real implementation of catalog

src/test/java/com/example/shop/
├── orders/
│   └── CheckoutModuleTest.java
└── testsupport/
    └── CatalogStubConfiguration.java     // optional, shared across multiple tests
```

Suppose direct sub-packages of `com.example.shop` are application modules. The API published by the `catalog` module:

```java
package com.example.shop.catalog;

public interface CatalogReader {
    boolean exists(String sku);
}
```

The `orders` module business bean using that API:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogReader;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogReader catalogReader;

    public CheckoutService(CatalogReader catalogReader) {
        this.catalogReader = catalogReader;
    }

    public String checkout(String sku) {
        if (!catalogReader.exists(sku)) {
            throw new IllegalArgumentException("Unknown SKU: " + sku);
        }
        return "ACCEPTED:" + sku;
    }
}
```

We want to test order acceptance conditions **inside `orders`**, without hitting `catalog`'s database yet. `@ApplicationModuleTest` defaults to `BootstrapMode.STANDALONE`, so the `catalog` business module is not loaded automatically. Without supplying a substitute `CatalogReader` bean for the test, `CheckoutService`'s constructor has no dependency to inject and bootstrapping can fail with `UnsatisfiedDependencyException`.

Adding a test bean to the context here is intentional: `CheckoutService` remains the real bean of the target module, while `CatalogReader` is replaced by a simple test-only implementation.

## 4. Approach 1: `@TestConfiguration` Nested Directly Inside the Test Class

When a fake serves only **a single test class**, the clearest approach is placing a `static` configuration class right inside that test class:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogReader;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest // default mode: STANDALONE
class CheckoutModuleTest {

    @Autowired
    CheckoutService checkoutService;

    @Test
    void acceptsAvailableProduct() {
        assertThat(checkoutService.checkout("SKU-001"))
            .isEqualTo("ACCEPTED:SKU-001");
    }

    @Test
    void rejectsUnavailableProduct() {
        assertThatThrownBy(() -> checkoutService.checkout("SKU-X"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("SKU-X");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class LocalCatalogConfiguration {

        @Bean
        CatalogReader catalogReader() {
            return sku -> "SKU-001".equals(sku);
        }
    }
}
```

How bootstrapping works:

1. `@ApplicationModuleTest` selects `orders` as the target module based on the test's package.
2. Spring Boot recognizes the **static nested** class `LocalCatalogConfiguration` as supplemental test configuration.
3. `@Bean` registers a fake `CatalogReader`. The lambda object satisfies the interface without needing `@Component`.
4. Spring creates the real `CheckoutService` and injects the fake into its constructor. The two assertions verify the acceptance and rejection branches.

`proxyBeanMethods = false` fits configurations that only provide independent beans without cross-calling `@Bean` methods in a way that requires proxying. It avoids unnecessary proxy behavior, though it is not strictly mandatory for a `@TestConfiguration` to work.

The `static` keyword matters: a static nested configuration class does not hold an instance of the enclosing test class. This matches how Spring Boot discovers and instantiates configurations for `ApplicationContext`. Declaring a non-static nested configuration can lead to instantiation issues or prevent the configuration from being picked up as expected.

**When to choose this?** Small configurations tailored to a single test class, making every fake bean immediately visible when reading the test. This reduces the risk of accidentally reusing an unsuitable fake in other tests.

## 5. Approach 2: Top-Level Configuration and `@Import`

When the same fake is useful across multiple tests, you can extract it into a top-level class in `src/test/java`:

```java
// src/test/java/com/example/shop/testsupport/CatalogStubConfiguration.java
package com.example.shop.testsupport;

import com.example.shop.catalog.CatalogReader;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class CatalogStubConfiguration {

    @Bean
    CatalogReader catalogReader() {
        return sku -> "SKU-001".equals(sku);
    }
}
```

Then any test that needs the fake imports the configuration with `@Import`:

```java
package com.example.shop.orders;

import com.example.shop.testsupport.CatalogStubConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@Import(CatalogStubConfiguration.class)
class CheckoutWithSharedStubTest {

    @Autowired
    CheckoutService checkoutService;

    @Test
    void checkoutUsesSharedStub() {
        assertThat(checkoutService.checkout("SKU-001"))
            .isEqualTo("ACCEPTED:SKU-001");
    }
}
```

These two approaches are **alternatives**; do not import both `LocalCatalogConfiguration` and `CatalogStubConfiguration` into the same context just to create the same `CatalogReader`, as that easily produces duplicate beans of the same type or name.

Placing `CatalogStubConfiguration` in `com.example.shop.testsupport` signals to readers that it is shared test support. However, package placement **does not activate it automatically**. With a top-level `@TestConfiguration`, `@Import(CatalogStubConfiguration.class)` is the explicit signal telling Spring this test class needs the beans from that configuration. Even if you place the top-level class directly under `com.example.shop.orders`, do not rely on regular component scanning to auto-discover it.

In most cases, keep test-only configurations inside `src/test/java` so fake beans are never accidentally packaged into production artifacts. Moving test configurations into a shared module requires a test-code reuse mechanism compatible with your project's build layout; simply moving a file into another package does not guarantee every build module can access it.

## 6. Rules for Choosing Where to Declare Configuration

| Location | How it is loaded in tests | When to use | What to avoid |
| --- | --- | --- | --- |
| `static` nested `@TestConfiguration` in test class | Spring Boot detects and adds it to that test's configuration | Fake/fixture dedicated to a single test class | Confusing it with regular nested `@Configuration` or forgetting `static` |
| Top-level `@TestConfiguration` next to test class in `src/test/java` | Usually requires explicit `@Import` | Splitting out large configuration for readability | Assuming same package means automatic scanning |
| Top-level `@TestConfiguration` in `src/test/java/.../testsupport` | `@Import` on each test that needs it | Multiple tests sharing a stable fake | Sharing a mutable singleton causing order-dependent test interference |
| `@Configuration` in `src/main/java` | Follows runtime configuration conditions/mechanisms | Real production beans needed by the application | Putting test fakes on production code paths |
| `@Bean` inside a loaded `@TestConfiguration` | Spring registers the bean returned by the method | Clocks, fake gateways, lightweight adapters | Putting `@Bean` in an unloaded class and expecting Spring to find it |

A common point of confusion in Spring Boot tests: **plain nested `@Configuration`** does not mean the same thing as nested `@TestConfiguration`. With `@SpringBootTest` configuration discovery, a nested `@Configuration` can be used **instead of** the primary configuration Boot would otherwise locate, whereas a nested `@TestConfiguration` is used **in addition to** the application configuration. `@ApplicationModuleTest` builds on Spring Boot test, so to add a few test beans, prefer `@TestConfiguration` in line with this intent.

If you use `@ContextConfiguration(classes = ...)` or customize bootstrap `classes`, re-check the selected source configuration: that mechanism is broader than adding a fake. Changing the source configuration can make component-scan scope and context beans differ significantly from module test expectations.

## 7. Does Test Configuration Cross Module Boundaries?

Putting a fake in a module test **does not alter the production dependency graph**. Still, importing a test configuration or a class from an external module can cause the `ApplicationContext` to contain beans outside the module set selected by `BootstrapMode`. That is a characteristic of **supplemental test configuration**; use it deliberately.

Suppose `orders` has a direct dependency on `catalog`'s public API, such as `CatalogReader`:

```mermaid
flowchart LR
    O[orders] -->|CatalogReader API| C[catalog]
    F[TestConfiguration fake] -.->|provides CatalogReader bean| O
```

In `STANDALONE`, Spring Modulith selects only the `orders` business module. The test-supplied fake bean satisfies `CheckoutService`'s dependency. It **does not prove** that the real `DatabaseCatalogReader` adapter was created, nor does it verify `catalog`'s database.

When you want to test real interaction with `catalog`, switch to:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class CheckoutWithCatalogIntegrationTest {
    // Test with the real adapter if catalog is a direct dependency
    // and the relevant infrastructure is fully configured.
}
```

`DIRECT_DEPENDENCIES` selects the target module plus its **direct** dependencies; `ALL_DEPENDENCIES` also includes **transitive** dependencies. Both differ from arbitrarily `@Import`-ing a few beans. If you accidentally `@Import` a broadly scanning production configuration or pull in numerous external services, reconsider the test's intent rather than treating it as the default way to set up module tests.

**Rule of thumb:** `@TestConfiguration` is a tool for proactively supplying dependencies for a test, whereas `BootstrapMode` is a tool for selecting **the application module scope** to bootstrap. The two mechanisms can be combined, but they do not replace each other's roles.

## 8. When to Use a Fake from `@TestConfiguration` vs. a Mock?

A fake is a simple implementation with deterministic behavior—for example, a catalog accepting only `SKU-001`. A mock managed by Mockito lets you stub return values per call and verify invocations. Both isolate the target module, yet fit different needs.

| Need | Reasonable choice |
| --- | --- |
| A dependency easily modeled with simple, low-state logic | Fake `@Bean` in `@TestConfiguration` |
| Varying outcomes per test method or verifying interactions | `@MockitoBean` with `given(...).willReturn(...)` / `verify(...)` |
| Shared fixed Clock, serializer, or test adapter | `@TestConfiguration` with the corresponding beans |
| Verifying real wiring/transactions across modules | Load real dependencies with the appropriate bootstrap mode and prepare integration infrastructure |

Example replacing a fake with a mock on Spring Framework versions supporting `@MockitoBean` (Spring Framework 6.2+):

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogReader;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class CheckoutWithMockTest {

    @MockitoBean
    CatalogReader catalogReader;

    @Autowired
    CheckoutService checkoutService;

    @Test
    void acceptsConfiguredSku() {
        given(catalogReader.exists("SKU-002")).willReturn(true);

        assertThat(checkoutService.checkout("SKU-002"))
            .isEqualTo("ACCEPTED:SKU-002");
    }
}
```

`@MockitoBean` can replace a matching bean in the context or create a mock when none exists, according to Spring Test override rules. Older Spring Boot versions may use the `@MockBean` annotation; use the annotation compatible with your project's stack version. A mock is also **a bean in the test context**, not a production implementation of an external module.

Avoid declaring both `@MockitoBean CatalogReader` and a fake `@Bean CatalogReader` simultaneously without a concrete reason: it becomes unclear which bean is replaced, which name wins, and whether assertions exercise the mock or the fake.

## 9. Handling Two Beans of the Same Type or Name

A common real-world snag when adding `@TestConfiguration` is ending up with multiple candidates for a dependency:

- **Duplicate type:** two `Clock` beans exist in the context; type-based injection can fail with `NoUniqueBeanDefinitionException` if there is no clear selection rule.
- **Duplicate name:** two `@Bean` methods both named `clock` can trigger bean definition override errors; Spring Boot typically disables implicit overriding by default.
- **Condition mismatch:** a bean only registers when a profile/condition holds, causing tests to load differently locally versus on CI.

If a test needs to **prioritize a new bean sharing a type with a production bean**, give it a distinct name and mark it `@Primary`:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@TestConfiguration(proxyBeanMethods = false)
static class FixedTimeConfiguration {

    @Bean("fixedTestClock")
    @Primary
    Clock fixedTestClock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

This is a **nested class used inside a test class**, abbreviated to focus on the bean method. `@Primary` only sets preference when multiple candidates match by type; it **does not resolve bean-name collisions**, and it does not delete the production bean. If you need to replace a specific bean outright, use an appropriate mock override/test-bean mechanism or clear profile/condition configuration. Avoid enabling global bean definition overriding just to mask unexamined conflicts.

When a fake holds mutable state, keep in mind that Spring Test **caches `ApplicationContext`** across tests with compatible configurations. A stateful singleton fake retaining state from a previous test can make test outcomes order-dependent. Prefer immutable/stateless fakes; if state is necessary, reset it in `@BeforeEach` or use deliberate isolation. Avoid adding `@DirtiesContext` to every test merely because state cleanup wasn't thought through.

## 10. Verifying the Right Bean in the Context

You can inject `ApplicationContext` to inspect which beans were registered, but interpret the result by **registration source** rather than solely by the package of the Java type:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogReader;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class BeanVisibilityTest {

    @Autowired
    ApplicationContext context;

    @TestConfiguration(proxyBeanMethods = false)
    static class CatalogTestConfiguration {
        @Bean
        CatalogReader catalogReader() {
            return sku -> "SKU-001".equals(sku);
        }
    }

    @Test
    void usesBeanSuppliedByTestConfiguration() {
        assertThat(context.getBeanNamesForType(CatalogReader.class))
            .hasSize(1);
        assertThat(context.getBean(CatalogReader.class).exists("SKU-001"))
            .isTrue();
    }
}
```

The `.hasSize(1)` assertion assumes no other supplemental configuration registers a `CatalogReader` in this test context. In a project with multiple test configurations, check the bean list before locking in expectations.

Checking that a bean exists is not enough to assert external behavior: the returned object could be a fake. Inspect the bean's class, bean definition (`BeanFactory`/`BeanDefinition`), and `@Import` setup when tracing origin. Beans such as `DataSource`, `ApplicationContext`, or transaction managers are typically infrastructure components; they do not mean all business modules were loaded.

## 11. Testing Events and Databases: Don't Let Test Config Hide Integration Bugs

**Events:** A fake listener in `@TestConfiguration` can record events emitted by the target module for internal assertions. Spring Modulith Test also provides utilities for inspecting published events, such as `PublishedEvents`. However, if `notifications` is another module, a fake listener does not prove the **real** listener in `notifications` works. To confirm cross-module business flows, write a test containing the real listener bean and proper transaction/event conditions.

**Database:** A test configuration can provide a `Clock`, fake repository, or in-memory adapter to isolate logic. When you need to verify JPA repositories, migrations, transactions, and real data, the test must initialize proper test infrastructure (test profile, database/container, schema, fixtures, cleanup). `@TestConfiguration` neither creates a database nor turns a module test into a real-data integration test. Accidentally supplying a fake repository in a test labeled “database integration” can leave assertions passing while real connectivity is broken.

**Boundaries:** If an `@ApplicationModuleTest` in `STANDALONE` needs too many intricate fakes, take it as a signal to review the test's objective, module coupling, and whether you should add an integration test using `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`. Expanding the context must go hand in hand with meaningful integration assertions.

## 12. CI Quality Gate: Verify Architecture and Bootstrapping Independently

A test passing with fakes can still overlook an illegal code dependency between modules. Therefore, maintain a dedicated architecture test:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void respectsModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

| CI check | Question answered | What it cannot replace |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do module dependency relationships comply with architectural boundaries? | Does not start an `ApplicationContext` to check test or production beans. |
| `@ApplicationModuleTest` with fakes or mocks | Can the target module's beans bootstrap, and is internal logic correct? | Does not verify external adapters or a real database. |
| Expanded module test / integration test | Do real beans, data, and event integrations operate according to assertions? | Does not statically scan all architectural code dependencies across modules. |

Place these checks at appropriate stages in your build pipeline so failures are reported at the right layer. For instance: architectural dependency errors require fixing module usage direction, `UnsatisfiedDependencyException` points to bootstrap mode and test configuration, and integration assertion failures warrant investigating infrastructure/data/events. Never add fakes to an architecture test just to silence warnings: the two verification types serve distinct responsibilities.

## 13. Diagnostic Checklist When a Test Bean Is Missing

When `@ApplicationModuleTest` cannot see a bean from a test configuration, work through these steps in order:

1. **Confirm the class annotation:** is the class annotated with `@TestConfiguration`, `@Configuration`, or is it a plain Java class without annotations?
2. **Verify placement:** is the `@TestConfiguration` class `static nested` inside the test, or top-level in its own file? If top-level, did the test declare `@Import`?
3. **Check module scope:** which mode is `@ApplicationModuleTest` using, and does the needed bean belong to an unloaded module?
4. **Inspect the `@Bean` declaration:** is the method registered, are there duplicate bean names or multiple candidates of the same type, or are profiles/conditions preventing registration?
5. **Check test overrides:** is `@MockitoBean`, another fake configuration, or `@Primary` causing you to pick up a different bean than expected?
6. **Read the deepest cause of startup failure:** a missing business bean, missing DataSource, migration error, or missing test library are distinct issues.
7. **Confirm the assertion target:** are you verifying `CheckoutService` with a fake, or verifying the real `DatabaseCatalogReader` adapter? Choose the matching test style.

### Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Placing a top-level `@TestConfiguration` in the test's package is enough.” | Top-level configurations typically require explicit `@Import`; package location does not auto-load them. |
| “Any class in `src/test/java` gets turned into a bean by Spring.” | There must be a registration mechanism (`@Bean`, override, import, recognized nested configuration, etc.). |
| “A fake bean of type `CatalogReader` means the `catalog` module bootstrapped.” | Test configuration can register a fake even when `catalog`'s production implementation is not loaded. |
| “`@Primary` replaces and deletes the old bean.” | `@Primary` only gives precedence during type-based injection; the old bean may still exist. |
| “Test configuration can import any service without affecting scope.” | `@Import` can load components outside the intended scope; re-check the test's goal. |
| “One passing module test with mocks is enough for CI.” | You still need `ApplicationModules.verify()` and integration tests for essential external flows. |

## 14. Self-Check Exercise

Given module `orders` calling `CatalogReader` from `catalog`, and an `@ApplicationModuleTest` in package `com.example.shop.orders` running with default `STANDALONE`:

1. If you create `src/test/java/com/example/shop/testsupport/CatalogStubConfiguration.java` with `@TestConfiguration`, which annotation must be added to the test to ensure the top-level configuration is used?
2. If you convert that configuration into a `static nested` class inside the test, do you need `@Import` solely for Spring Boot to recognize this nested configuration?
3. When `CheckoutService` injects the fake `CatalogReader`, does the test verify the real `DatabaseCatalogReader` or `catalog`'s database?
4. If the context contains both a production `Clock` and `fixedTestClock`, what does `@Primary` do, and which error does it NOT solve?
5. When you want to verify interaction between `orders` and the real `catalog`, what change should you consider besides `@TestConfiguration`?
6. Which check detects a code dependency reaching into another module's internals even when all unit/module tests using fakes pass?

**Suggested answers:** (1) `@Import(CatalogStubConfiguration.class)`; (2) normally no, Spring Boot automatically detects nested `@TestConfiguration`; (3) no, it is a fake; (4) it prioritizes which clock is chosen during type-based injection, and does not resolve **bean-name collisions**; (5) switch to an appropriate dependent-module scope and set up integration infrastructure/data; (6) `ApplicationModules.of(ShopApplication.class).verify()` with configured module rules.

**Takeaway:** Where you declare `@TestConfiguration` determines **how** test configuration is loaded; `BootstrapMode` determines **which application modules** are selected; `ApplicationModules.verify()` determines **whether architectural relationships are valid**. Keeping these three decisions explicit produces module tests that are fast, readable, and trustworthy enough for CI quality gates.
