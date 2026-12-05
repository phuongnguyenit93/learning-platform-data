# `UseMainMethod` and Its Impact on Spring Modulith Test Configuration

## 1. The Problem: The Application Runs, Yet the Test Uses Different Configuration

A Spring Boot application typically has a `@SpringBootApplication` class and a `public static void main(String[] args)` method. Many projects use `main()` solely to invoke `SpringApplication.run(...)`; some also customize `SpringApplication`—for example activating profiles, adding default properties, changing the banner, or configuring application mode before creating `ApplicationContext`.

When running integration tests, Spring Boot Test **does not invoke the application's `main()` method by default**. It locates the configuration class and creates a `SpringApplication` for testing. Therefore, if critical configuration lives only in `main()`, test behavior can diverge from normal application startup behavior.

Spring Boot provides `SpringBootTest.UseMainMethod` to control whether `main()` is invoked when bootstrapping the test context. In a Spring Modulith architecture, this must be considered alongside `@ApplicationModuleTest`, because tests must also preserve **application module boundaries**.

**Exact API scope:** `UseMainMethod` is a **Spring Boot** enum, not a Spring Modulith `BootstrapMode`. The current `@ApplicationModuleTest` Javadoc **does not declare a `useMainMethod` attribute**, even though the annotation is meta-annotated with `@SpringBootTest`. Consequently, `@ApplicationModuleTest(useMainMethod = ...)` **does not compile**. This lesson shows how to test the corresponding behavior and how to combine module slicing with `@SpringBootTest` on supported versions.

In the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, this topic connects directly to verifying boundaries via `ApplicationModules`, module/event/database testing, and setting up CI quality gates to prevent configuration drift, unauthorized dependencies, and regressions.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish bootstrapping via `main()` from Spring Boot Test's default context initialization path.
- Explain `NEVER`, `WHEN_AVAILABLE`, and `ALWAYS` of `SpringBootTest.UseMainMethod`.
- Identify how configuration in `main()` affects profiles, properties, conditional beans, and module testing.
- Avoid declaring `useMainMethod` on `@ApplicationModuleTest`; apply `@ModuleSlicing` paired with `@SpringBootTest` when the stack supports it.
- Write assertions proving the test context holds the expected configuration and maintain an independent architecture verification test in CI.

## 2. Which API Does `UseMainMethod` Belong To?

The `useMainMethod` attribute lives on `org.springframework.boot.test.context.SpringBootTest` (Spring Boot **3.0+**):

```java
@SpringBootTest(useMainMethod = SpringBootTest.UseMainMethod.ALWAYS)
class ApplicationStartupTests {
    // @Test methods verifying the effect of main().
}
```

The enum has three values:

| `SpringBootTest.UseMainMethod` | How Spring Boot creates the test context | When to use |
| --- | --- | --- |
| `NEVER` *(default)* | Does not call `main()`; Spring Boot Test builds a `SpringApplication` for testing | Everyday testing that does not require customizations inside `main()` |
| `WHEN_AVAILABLE` | Calls `main()` if the discovered `@SpringBootConfiguration` class has a `main` method; otherwise falls back to default test bootstrapping | When you want real startup behavior when `main()` exists, without requiring every configuration to define it |
| `ALWAYS` | Requires invoking the application configuration class's `main()` | Explicitly verifying startup configuration; the test fails if no suitable `main()` is found |

The **invalid** syntax snippet below will not compile against the current `@ApplicationModuleTest` Javadoc:

```java
// INVALID: @ApplicationModuleTest has no useMainMethod attribute.
// @ApplicationModuleTest(useMainMethod = SpringBootTest.UseMainMethod.ALWAYS)
```

For standard module tests, keep:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {
    // Spring Modulith scopes the context to the order application module.
}
```

`@ApplicationModuleTest` resolves the target module from the test class's package and defaults to `BootstrapMode.STANDALONE`. The `useMainMethod` option controls **how the application launches**, not which dependent modules are loaded.

## 3. What Do the Two Bootstrap Paths Produce?

The diagram below illustrates Spring Boot Test's two initialization paths:

```mermaid
flowchart TD
    A[JUnit initializes Spring TestContext] --> B{UseMainMethod}
    B -->|NEVER| C[Create SpringApplication for testing]
    B -->|WHEN_AVAILABLE| D{Suitable main exists?}
    B -->|ALWAYS| E[Require calling main]
    D -->|No| C
    D -->|Yes| E
    E --> F[Run SpringApplication customizations in main]
    C --> G[Initialize ApplicationContext]
    F --> G
    G --> H[Register beans per configuration and conditions]
    H --> I[JUnit executes @Test]
```

**Aspects to always check** when comparing outcomes:

1. **Root configuration class:** Which `@SpringBootConfiguration`/`@SpringBootApplication` did Spring Test locate or receive via `classes`?
2. **Active profiles:** Does `main()` call `setAdditionalProfiles(...)`? Does the test specify `@ActiveProfiles` or other properties?
3. **Property sources:** Does `main()` call `setDefaultProperties(...)` or customize `SpringApplication` in ways that alter properties checked by `@ConditionalOnProperty`?
4. **Module scope:** Is `@ApplicationModuleTest` or `@ModuleSlicing` choosing `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`?
5. **Infrastructure:** Does the main configuration change datasources, web environment, transaction managers, event listeners, or background tasks?

Running the same `@SpringBootApplication` class **does not guarantee identical contexts**. If customizations happen only in `main()`, a `NEVER` test may lack required profiles or properties. Conversely, an `ALWAYS` test may activate beans or live connections unsuitable for isolated module testing.

## 4. Example: A Profile Added in `main()` Changes Beans

Suppose the application has `order` and `reporting` as sibling module packages. We want to observe a bean in `order` created only when the `started-from-main` profile is active, while `reporting` stays outside the module test scope.

### 4.1. Directory structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderCalculator.java
│   │   └── MainProfilePolicy.java
│   └── reporting/
│       └── ReportingService.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── OrderDefaultModuleTests.java
    │   └── OrderMainMethodTests.java
    └── StartupConfigurationTests.java
```

This example assumes compatible Spring Boot and Spring Modulith versions, JUnit Jupiter, AssertJ, and `spring-modulith-starter-test` (`test` scope). When applying `@ModuleSlicing` in section 6, use **Spring Modulith 2.1+** because that API was introduced in that line.

### 4.2. Application configuration with `main()` customization

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication application = new SpringApplication(ShopApplication.class);
        application.setAdditionalProfiles("started-from-main");
        application.run(args);
    }
}
```

Here `setAdditionalProfiles(...)` is invoked **before** creating `ApplicationContext`. When launching the app through `main()`, the `started-from-main` profile is added to the Spring environment. If a test skips `main()`, this configuration line **never executes**.

In real systems, profiles are only one example. `main()` can also set default properties or alter other `SpringApplication` settings. For stable tests, keep behavior-defining initialization in a controllable place and minimize side effects on global JVM state.

### 4.3. Beans in the `order` module

File `src/main/java/com/example/shop/order/OrderCalculator.java`:

```java
package com.example.shop.order;

import org.springframework.stereotype.Service;

@Service
public class OrderCalculator {

    public long total(long unitPrice, int quantity) {
        if (unitPrice < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order input");
        }
        return unitPrice * quantity;
    }
}
```

File `src/main/java/com/example/shop/order/MainProfilePolicy.java`:

```java
package com.example.shop.order;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("started-from-main")
public class MainProfilePolicy {

    public String mode() {
        return "main-configured";
    }
}
```

`MainProfilePolicy` is registered only if the `started-from-main` profile is active. `OrderCalculator` does not depend on this bean, so it can still initialize when the profile is absent.

File `src/main/java/com/example/shop/reporting/ReportingService.java`:

```java
package com.example.shop.reporting;

import org.springframework.stereotype.Service;

@Service
public class ReportingService {
    public String status() {
        return "ready";
    }
}
```

`ReportingService` serves to observe module boundaries; it lies outside the `order` target. There is no extra `@Import` or manual component scan configuration for this bean in the example.

## 5. Default Behavior of `@ApplicationModuleTest`: `main()` Is Not Called

Place the test class inside the `order` package:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderDefaultModuleTests {

    @Autowired ApplicationContext context;
    @Autowired Environment environment;
    @Autowired OrderCalculator calculator;

    @Test
    void startsOrderWithoutMainOnlyProfile() {
        assertThat(calculator.total(50, 2)).isEqualTo(100);
        assertThat(environment.acceptsProfiles(Profiles.of("started-from-main")))
                .isFalse();
        assertThat(context.getBeansOfType(MainProfilePolicy.class)).isEmpty();
    }
}
```

**Why is this result expected?** `@ApplicationModuleTest` is meta-annotated with `@SpringBootTest`, yet **does not expose a `useMainMethod` alias**. Under Spring Boot Test's default `NEVER` behavior, `ShopApplication.main()` is not called to add the profile. Therefore, unless `@ActiveProfiles`, an environment variable, or another test config activates `started-from-main`, the profile-conditional bean is absent.

This is **expected behavior per test configuration**, not an automatic Spring Modulith bug. Notably, the test still verifies `OrderCalculator` and remains scoped to the `order` module.

> **Condition for accurate reproduction:** Do not activate `started-from-main` via environment profiles or other test config. If CI sets `SPRING_PROFILES_ACTIVE=started-from-main`, asserting `false` will no longer hold; actively isolate test configuration.

## 6. Actively Using `main()`: `@ModuleSlicing` Combined with `@SpringBootTest`

Since **Spring Modulith 2.1**, `@ModuleSlicing` provides the foundation for module-slicing an application and combining with Spring Boot test annotations. Because `@ApplicationModuleTest` does not expose `useMainMethod`, you can apply the following configuration **in a stack supporting `@ModuleSlicing`**, rather than adding a nonexistent attribute to `@ApplicationModuleTest`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ShopApplication;
import com.example.shop.reporting.ReportingService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.UseMainMethod;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.modulith.test.ModuleSlicing;

@ModuleSlicing
@SpringBootTest(
    classes = ShopApplication.class,
    useMainMethod = UseMainMethod.ALWAYS,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderMainMethodTests {

    @Autowired ApplicationContext context;
    @Autowired Environment environment;
    @Autowired OrderCalculator calculator;

    @Test
    void usesMainCustomizationAndKeepsModuleBoundary() {
        assertThat(environment.acceptsProfiles(Profiles.of("started-from-main")))
                .isTrue();

        assertThat(context.getBeansOfType(MainProfilePolicy.class)).hasSize(1);
        assertThat(context.getBeansOfType(ReportingService.class)).isEmpty();
        assertThat(calculator.total(50, 2)).isEqualTo(100);
    }
}
```

Role of each piece:

1. **`@ModuleSlicing`:** applies the package/module restrictions supported by Spring Modulith. Since the test class is in `com.example.shop.order`, the target module is `order`.
2. **`@SpringBootTest(useMainMethod = ALWAYS)`:** instructs Spring Boot Test to go through the application configuration's `main()` method, adding the profile.
3. **`classes = ShopApplication.class`:** explicitly names the root configuration class, keeping configuration lookup predictable and clear.
4. **`webEnvironment = NONE`:** avoids creating a web environment since this example only checks services and profiles.
5. **Assertions:** confirm the profile is active, the profile-conditional bean is present, and `reporting`'s bean remains unregistered via default module scanning.

This is an **integration pattern to run and verify in your project's actual version**: check compatibility across Spring Modulith 2.1+, Spring Boot, and your application's custom configurations. If your Spring Modulith version lacks `@ModuleSlicing`, do not copy the annotation verbatim; verify `main()` with a dedicated `@SpringBootTest(useMainMethod = ...)` test, and use `@ApplicationModuleTest` to test module boundaries.

**Do not also annotate the same class with `@ApplicationModuleTest` in this example.** `@SpringBootTest` already supplies the Spring Boot bootstrapper, while `@ModuleSlicing` applies module scoping. Avoid stacking overlapping meta-annotations without understanding their order and how Spring Test merges configuration.

## 7. Experimentally Comparing `NEVER`, `WHEN_AVAILABLE`, and `ALWAYS`

A plain `@SpringBootTest` can serve as a baseline to prove `main()` genuinely affects Spring configuration. With `ShopApplication` defining `main()`, three configurations make sense:

```java
// Option 1: Spring Boot Test creates SpringApplication directly (default).
@SpringBootTest(
    classes = ShopApplication.class,
    useMainMethod = UseMainMethod.NEVER
)
class WithoutMainTests {}
```

```java
// Option 2: Use main if present; otherwise fall back to standard test bootstrap.
@SpringBootTest(
    classes = ShopApplication.class,
    useMainMethod = UseMainMethod.WHEN_AVAILABLE
)
class MainWhenAvailableTests {}
```

```java
// Option 3: Require a valid main; otherwise fail during bootstrap.
@SpringBootTest(
    classes = ShopApplication.class,
    useMainMethod = UseMainMethod.ALWAYS
)
class RequireMainTests {}
```

The classes in these three snippets are **configuration illustrations**; add packages, imports, and real `@Test` methods to make them complete tests. They are **full-application Spring Boot Tests**, as they lack `@ModuleSlicing`; do not use them to infer whether application module boundaries hold.

| Scenario | `NEVER` | `WHEN_AVAILABLE` | `ALWAYS` |
| --- | --- | --- | --- |
| Configuration class has `main()` adding a profile | Does not execute `main()` | Executes `main()` | Executes `main()` |
| Configuration class lacks `main()` | Can still create context | Uses standard test bootstrap | Fails at bootstrap |
| Want stable tests independent of `main()` customizations | Suitable | Evaluate carefully | Evaluate carefully |
| Want to catch regressions in `main()` configuration logic | Not directly covered | Covered if `main()` exists | Covered and requires `main()` to exist |

Specifically, `ALWAYS` does **not** mean Spring Boot will always activate every profile or bean. It only controls whether `main()` is invoked; the resulting beans still depend on which Spring configurations and conditions execute.

## 8. Configurations That Can Change When `main()` Is Invoked

Launching via `main()` can affect `ApplicationContext` in several ways:

| Changed in `main()` | Observable effect | Consequence for module tests |
| --- | --- | --- |
| `application.setAdditionalProfiles("...")` | Alters active profiles | `@Profile` and profile-specific configs may create different beans |
| `application.setDefaultProperties(...)` | Alters default properties | `@ConditionalOnProperty`, client/DB configs, or feature flags may differ |
| Customizing `SpringApplication`/initializers | Adjusts environment or bootstrap process | Tests may run with different infrastructure, property sources, or beans |
| `application.setWebApplicationType(...)` | Changes web/non-web app type | May alter controller, servlet, or web server startup in tests |
| `main()` reads env vars/arguments | Dynamically selects profiles, endpoints, or properties | CI must supply stable inputs and avoid hitting live infra unintentionally |
| `main()` performs side effects outside Spring context | Mutates system properties, creates files, or calls services | Tests risk losing isolation or becoming order-dependent |

Not all of these customizations belong inside `main()`. When a setting directly drives business behavior, configuring it via `application-test.yml`, `@ActiveProfiles`, `@TestPropertySource`, or `@DynamicPropertySource` is usually easier to control in module tests.

For example, instead of forcing every `@ApplicationModuleTest` to run `main()` just to enable a test profile:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;

@ApplicationModuleTest
@ActiveProfiles("test")
class OrderConfiguredForTestTests {
    // @Test methods using properties and beans declared for the test profile.
}
```

This is direct, intentional, and well suited for most module integration tests. It **does not replace** a dedicated test for `main()` if application startup logic carries business/operational requirements worth protecting.

## 9. `UseMainMethod` Does Not Change Module Boundary Rules

Suppose the application's valid dependency model is:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    R[reporting]
```

`UseMainMethod` answers **whether to call `main()` when creating `SpringApplication` for a test?** Meanwhile, Spring Modulith's `BootstrapMode` answers **which application modules will be loaded into the context?**

| Configuration | What it decides | What it does NOT do |
| --- | --- | --- |
| `UseMainMethod.ALWAYS` | Calls `main()` to build the context with its customizations | Does not automatically load all dependent modules |
| `BootstrapMode.STANDALONE` | Loads the target module | Does not guarantee `main()` is called |
| `BootstrapMode.DIRECT_DEPENDENCIES` | Loads target and direct dependencies | Does not call `main()` or load transitive dependencies |
| `BootstrapMode.ALL_DEPENDENCIES` | Loads target and direct/transitive dependencies | Does not alter the policy for calling `main()` |

In section 6's example, if `OrderCalculator` needs a public API from `inventory`, a `STANDALONE` test may still throw `UnsatisfiedDependencyException` even after `UseMainMethod.ALWAYS` runs successfully. Choose a fix aligned with your goal: mock the external API, widen `@ModuleSlicing(mode = ...)`, or write an intentional multi-module test.

If loading direct dependencies in the combined configuration:

```java
package com.example.shop.order;

import com.example.shop.ShopApplication;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.UseMainMethod;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.ModuleSlicing;

@ModuleSlicing(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@SpringBootTest(
    classes = ShopApplication.class,
    useMainMethod = UseMainMethod.ALWAYS
)
class OrderWithDependenciesAndMainTests {
    // @Test methods verifying integration behavior and post-bootstrap configuration.
}
```

This example only makes sense when the actual model confirms `order` has the expected direct dependency. An external module bean could also appear due to `@Import`, auto-configuration, or test configuration; trace bean origins before concluding bootstrap scoping failed.

## 10. Notes for Events, Databases, and CI

**Application events.** If `main()` activates a profile containing listeners or event-handling configuration, `UseMainMethod` can alter which listeners actually register. `PublishedEvents` only proves an event was published; to prove a listener handled it successfully, load the listener's module, prepare infrastructure, and consider `Scenario` to await asynchronous results.

**Databases.** If `main()` sets datasource properties or profiles with migrations, a `NEVER` test may use a different datasource than normal app runs. Not every `ApplicationContext` failure is a module-scope issue: inspect profiles, `spring.datasource.*`, schemas, transaction managers, and migration status. Use controlled test configuration (e.g. Testcontainers or appropriate H2) and isolate data to avoid mutating real databases.

**Side effects of `main()`.** Avoid calling `ShopApplication.main(new String[0])` directly inside a `@Test` method just to "simulate startup." Doing so can spin up a **second application context** outside Spring Test's management without proper cleanup lifecycle. Use Spring Boot Test's `useMainMethod` mechanism when you want the framework to manage calling `main()`.

**Context caching.** Two tests differing in profiles, `useMainMethod`, `@Import`, or module slicing can produce separate contexts, increasing test duration. Never rely on execution order between test classes; avoid `System.setProperty(...)` and global mutable static state inside `main()`.

**Architectural quality gate.** Whether `main()` is invoked or not, the application still needs explicit structural module verification:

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

`ApplicationModules.verify()` validates structural and dependency constraints of the module model. A test context starting successfully with `main()` **does not prove** code avoids depending on another module's internal package. In CI, run architecture tests together with module integration tests and deliberate startup/configuration tests.

## 11. Diagnosing Common Errors

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `@ApplicationModuleTest(useMainMethod=...)` fails to compile | The annotation has no such attribute | Switch to an appropriate `@SpringBootTest`; use `@ModuleSlicing` if supported by your Spring Modulith version |
| `ALWAYS` fails at startup | No suitable `main()` found on the selected configuration class | Check `classes` and the `@SpringBootConfiguration` class; choose `WHEN_AVAILABLE` when `main()` is optional |
| `@Profile` bean exists when running app but is missing in module test | `NEVER` skips profile-adding configuration inside `main()` | Use `@ActiveProfiles` for normal tests or test `main()` separately |
| `ALWAYS` test opens unexpected external connections | `main()` activates different properties/profiles/initializers | Use a controlled test profile and isolate side-effecting startup customizations |
| `@ModuleSlicing` is not recognized | Spring Modulith version is too old or test starter is missing | Check BOM/versions; on older versions, separate `@SpringBootTest` and `@ApplicationModuleTest` |
| `UnsatisfiedDependencyException` in module test | Bean needed from another module is outside the loaded mode | Mock external APIs or intentionally choose `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` |
| Test runs but properties/beans differ from expectations | Different profiles, property sources, or overrides active | Print/inspect `Environment`, `ConditionEvaluationReport`, bootstrap logs, and test config |
| CI reports module violation | Invalid dependency relationship or API access | Fix boundaries; do not use `main()` or widen mode to mask violations |

To view Spring Modulith's module selection logs, configure:

```properties
logging.level.org.springframework.modulith=DEBUG
```

To verify effective configuration values, assert directly against `Environment` or observed beans rather than merely asserting "the context started." If failures involve conditional properties, read the root cause and condition evaluation report before changing `BootstrapMode`.

## 12. Practice Exercises

1. Create `ShopApplication.main()` adding the `started-from-main` profile as in section 4. Compare assertions in a default `@ApplicationModuleTest` against `@SpringBootTest(useMainMethod = ALWAYS)`.
2. Create a `@Profile("started-from-main")` bean in `order` and an independent bean in `reporting`. If using Spring Modulith 2.1+, try `@ModuleSlicing` + `@SpringBootTest(useMainMethod = ALWAYS)` and observe **the profile bean present while the `reporting` bean is absent**.
3. Run `WHEN_AVAILABLE` with a configuration class containing `main()`, then with a test configuration class lacking `main()`. Explain the fallback mechanism and how it differs from `ALWAYS`.
4. Move test profile selection from `main()` to `@ActiveProfiles("test")`; compare clarity and independence of `@ApplicationModuleTest`.
5. Have `order` depend on a public API of `inventory`; explain why enabling `UseMainMethod.ALWAYS` does not replace `BootstrapMode.DIRECT_DEPENDENCIES` or mocking.
6. Add a domain event published by `order` and a listener in another module. Compare tests asserting event **publication** versus tests asserting **successful listener execution** under different profile setups.
7. Introduce an invalid dependency into another module's internal package and run `ApplicationModules.verify()` in CI. Why doesn't changing the startup path via `main()` fix that violation?

**Takeaway:** `UseMainMethod` belongs to Spring Boot Test and controls whether `main()` is invoked when creating `ApplicationContext`; the default is `NEVER`. `@ApplicationModuleTest` scopes the context by module, yet currently exposes no `useMainMethod` attribute. When you need both startup customization testing and module slicing, combine `@ModuleSlicing` with `@SpringBootTest` on a compatible version and verify results with real assertions. In CI, independently verify `ApplicationModules` boundaries, module behavior, and critical startup configurations.

### References

- [Spring Boot Reference — Using the Test Configuration Main Method](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot Javadoc — `SpringBootTest` and `useMainMethod`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/context/SpringBootTest.html)
- [Spring Boot Javadoc — `SpringBootTest.UseMainMethod`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/context/SpringBootTest.UseMainMethod.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — `ModuleSlicing`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ModuleSlicing.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
