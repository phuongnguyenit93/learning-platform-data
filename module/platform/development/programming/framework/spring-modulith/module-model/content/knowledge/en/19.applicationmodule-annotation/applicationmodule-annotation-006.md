# `sharedModules` for Module Testing

In a Spring Modulith application, certain modules may contain Spring configuration or components shared across almost all business modules. For example, an application might have a `shared` module providing a `Clock`, serialization configuration, some infrastructure beans, or shared security configuration. When running `@ApplicationModuleTest` in `STANDALONE` mode, Spring Modulith by default bootstraps only the module under test. If shared beans are not loaded, the context may lack required dependencies.

The `sharedModules` attribute of `@Modulithic` addresses this case. It declares the names of application modules treated as shared and always included in the bootstrap of application module integration tests, regardless of whether the test uses `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.

The test examples require the `spring-modulith-starter-test` artifact in test scope. If the project manages versions with the Spring Modulith BOM, you can declare the dependency without specifying a version:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

## 1. Identifying Shared Modules

Suppose an e-commerce application has the package structure:

```text
com.acme.shop
├── ShopApplication.java
├── shared
│   └── configuration
│       └── TimeConfiguration.java
├── orders
│   └── OrderService.java
├── inventory
│   └── InventoryService.java
└── customers
    └── CustomerService.java
```

Under the default detection rules, `shared`, `orders`, `inventory`, and `customers` are direct application modules beneath the root package `com.acme.shop`. The `shared` module can contain configuration or beans used across many module tests.

For example, the `shared` module provides a `Clock` bean:

```java
package com.acme.shop.shared.configuration;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Services in business modules can inject `Clock` to control time and make tests more predictable. Because the bean is declared in a separate module, module tests need to bootstrap the `shared` module if they want to use that configuration.

## 2. Declaring `sharedModules` on the Application Class

Place `@Modulithic` on the Spring Boot application class and list the logical names of the modules that should be bootstrapped together:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(sharedModules = "shared")
@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

If there are multiple shared modules, pass an array of module names:

```java
@Modulithic(sharedModules = { "shared", "observability" })
@SpringBootApplication
public class ShopApplication {
    // main method
}
```

`sharedModules` accepts module names as `String[]` and defaults to an empty array if not configured. In this example, `shared` and `observability` are logical names of application modules, not arbitrary Java class names or directory paths. Use the names actually recognized by the module model. If the application customizes module naming, check the display/logical names in the model before declaring them.

`@Modulithic` is placed on the main application class to configure the overall module arrangement. The `sharedModules` attribute is not declared on `@ApplicationModule` of individual packages, nor is it an attribute of `@ApplicationModuleTest`.

If the application uses the composite annotation `@Modulith`, which already includes `@Modulithic` and `@SpringBootApplication`, you can declare `sharedModules` directly on `@Modulith`:

```java
package com.acme.shop;

import org.springframework.modulith.Modulith;

@Modulith(sharedModules = "shared")
public class ShopApplication {
    // main method
}
```

Use one declaration style consistent with the project's existing structure. There is no need to place both `@Modulith` and `@SpringBootApplication` on the same class because `@Modulith` is already a composite annotation for a Spring Boot application.

## 3. How Does `sharedModules` Affect Bootstrap Modes?

`sharedModules` is added to the bootstrap scope of module integration tests regardless of the `mode` on `@ApplicationModuleTest`:

| Bootstrap mode | Modules loaded by mode | Modules added from `sharedModules` |
|---|---|---|
| `STANDALONE` | Only the module under test | All modules declared as shared |
| `DIRECT_DEPENDENCIES` | The module under test and its direct dependencies | All modules declared as shared |
| `ALL_DEPENDENCIES` | The module under test and all transitive dependencies | All modules declared as shared |

For example, `orders` has a module test:

```java
package com.acme.shop.orders;

import java.time.Clock;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderModuleTests {

    @Autowired
    Clock clock;

    @Test
    void sharedClockIsAvailable() {
        // Clock is provided by the shared module.
    }
}
```

Even though the test uses `STANDALONE`, the `shared` module is still bootstrapped because it is declared on `@Modulithic`. Other modules are not automatically loaded just because `shared` is loaded; the remaining scope still follows the bootstrap mode.

If a module test runs in `DIRECT_DEPENDENCIES` mode, the direct dependencies of that module are still determined from the module graph. `sharedModules` only adds the modules marked as shared to the bootstrap set.

## 4. How Does `sharedModules` Differ from `extraIncludes`?

Spring Modulith provides two common ways to add modules to a module test:

- `sharedModules` on `@Modulithic`: declared at the application level, applied to every application module integration test.
- `extraIncludes` on `@ApplicationModuleTest`: declared at the test class level, adding only modules needed for that test, independent of bootstrap mode.

For example, only one test in `orders` needs the `audit` module:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
    extraIncludes = "audit"
)
class OrderAuditIntegrationTests {
    // Only this test adds the audit module to the bootstrap.
}
```

There is no need to put `audit` into `sharedModules` if only a few tests need it. Conversely, if `shared` contains Spring configuration genuinely needed in every module test, declaring it once on `@Modulithic` keeps tests consistent.

| Criterion | `sharedModules` | `extraIncludes` |
|---|---|---|
| Declared on | `@Modulithic` or `@Modulith` on the main application class | `@ApplicationModuleTest` on the test class |
| Scope | All application module integration tests | A specific test class |
| Purpose | Modules shared across many tests | Additional modules for a specific test scenario |
| Combination with bootstrap mode | Always added regardless of mode | Added in addition to the scope determined by mode |

## 5. When Should a Module Be Put in `sharedModules`?

A module is suitable to be marked as shared when it provides genuinely shared configuration or infrastructure components. For example:

- `Clock` or `ClockProvider` configuration so tests can control time.
- Shared serialization configuration for application events or message converters.
- Beans providing tenant information or a cross-cutting technical context across the application.
- Common Spring configuration that many module tests need to initialize the context.
- Stable infrastructure components whose presence is a foundational prerequisite for module tests.

Do not mark a business module as shared merely because many other modules depend on it. If `pricing` contains business pricing logic used by both `orders` and `catalog`, it remains a business module with explicit dependencies. Let the bootstrap mode or `extraIncludes` express the specific integration needs of each test.

A good shared module should be small, stable, and change infrequently. If a module contains many business services, repositories, or frequently changing logic, bringing it into every module test increases coupling between tests and makes contexts harder to understand.

## 6. `sharedModules` and Dependency Rules

`sharedModules` has two effects:

1. Adds the declared modules to the bootstrap of every `@ApplicationModuleTest`, regardless of bootstrap mode.
2. Marks those modules as allowed dependencies when Spring Modulith verifies `allowedDependencies`.

Therefore, if `shared` is already declared in `@Modulithic(sharedModules = "shared")`, consumers do not need to repeat `shared` in `allowedDependencies` just to permit dependencies on that module. For example, the following allow-list still allows `orders` to depend on `shared`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

However, being an allowed dependency does not by itself create a source-code reference or an edge in the module graph. The `orders → shared` edge only appears when source code actually depends on a type or bean belonging to `shared`, such as `orders` injecting a `TenantResolver` provided by that module.

`sharedModules` also does not expose internal packages, alter module detection or package ownership, or bypass the encapsulation of a `CLOSED` module. Consumers must still reference the API in the root package or an exposed Named Interface. If `TenantResolver` lives in `shared.api` and that package is annotated with `@NamedInterface("api")`, consumers can use the `shared::api` contract. If a consumer accesses `shared.internal.TenantResolver`, the package boundary is still violated even though `shared` is declared as a shared module.

In summary, `sharedModules` grants dependency permission during allow-list verification and adds the module to the test context. It does not create dependency edges on behalf of source code, nor does it turn internal implementations into public APIs. Two things must still be reviewed separately: actual reference relationships and the API scope exposed by the module.

## 7. Avoiding Using `sharedModules` to Mask Bootstrap Errors

When `@ApplicationModuleTest` reports a missing bean, do not immediately put the module containing that bean into `sharedModules`. Identify the root cause:

1. Does the bean belong to infrastructure configuration genuinely shared across all module tests?
2. Does the bean belong to a business module that only the module under test needs?
3. Does the test need to verify real interaction with that module or only a mocked collaborator?
4. Does the current bootstrap mode match the test's objective?

If only one test needs an auxiliary module, use `extraIncludes`. If the test only needs to verify how the current module calls a collaborator, use `@MockitoBean` to replace the external bean. If integration with direct or transitive dependencies is needed, choose `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`.

When many module tests need a technical configuration bean, a shared module is the right choice. If many business modules need to call a service in the same module, keep those dependency relationships explicit instead of turning that module into a shared module so every test loads it.

## 8. Verifying That a Shared Module Is Loaded in Tests

To confirm the configuration, you can enable DEBUG logging for Spring Modulith in `src/test/resources/application.properties`:

```properties
logging.level.org.springframework.modulith=DEBUG
```

When running an `@ApplicationModuleTest`, inspect the bootstrap logs to verify that the module under test, the dependencies per mode, and the shared modules have been included in the context. For example, when testing `orders` in `STANDALONE`, the expected bootstrap list includes `orders` and `shared`.

Beyond logs, you can write a simple assertion for the shared bean:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired
    Clock clock;

    @Test
    void sharedConfigurationIsLoaded() {
        assertThat(clock).isNotNull();
    }
}
```

This assertion confirms that the bean is present in the test's context. It does not prove that all architectural rules are satisfied; maintain a separate architecture test calling `ApplicationModules.verify()`, or rely on the module test's automatic verification according to project setup.

## 9. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Shared bean does not appear in module test | Module name is not declared or `@Modulithic` is not on the application class being used | Check the application class and module name in the module model |
| Package path declared instead of module name | `sharedModules` requires the recognized module name | Use the exact logical name of the module |
| Module test still lacks a bean from a business module | That module is not a shared module and is outside the bootstrap mode | Use the appropriate mode, `extraIncludes`, or a mock bean |
| Adding a module to shared slows down many tests | The module contains many beans/configurations or heavy dependencies | Narrow the shared module or use `extraIncludes` only in tests that need it |
| Tests pass but `verify()` reports a violation | Bootstrap scope and architectural rules are separate concerns | Fix the API, package boundary, or `allowedDependencies` |
| Shared module is not discovered | Package is outside the application module arrangement or excluded by the detection strategy | Check root packages and module detection |

## 10. Workflow for Configuring `sharedModules`

1. Identify the module containing genuinely shared technical configuration or components.
2. Confirm that the module is recognized by Spring Modulith and has a stable logical name.
3. Declare `@Modulithic(sharedModules = { ... })` on the Spring Boot application class.
4. Keep `@ApplicationModuleTest` in the package of the module to be tested and choose an appropriate bootstrap mode.
5. Run a module test in `STANDALONE` mode to confirm the shared module is still bootstrapped.
6. Use `extraIncludes` for modules needed only in a single test class.
7. Check DEBUG logs and verify that the shared bean is present in the context.
8. Verify dependency rules separately; do not treat shared bootstrap as API access permission.
9. Monitor context startup time and remove modules from shared if they are no longer globally needed.

## 11. Hands-On Exercise

Given an application `com.acme.shop` with modules `shared`, `orders`, `inventory`, `customers`, and `audit`, perform the following:

1. Create the `shared` module containing `TimeConfiguration` and a `Clock` bean.
2. Mark `shared` as a shared module using `@Modulithic(sharedModules = "shared")` on `ShopApplication`.
3. Create `OrderModuleTests` in package `com.acme.shop.orders` with `@ApplicationModuleTest(mode = STANDALONE)`.
4. Inject `Clock` in the test and verify the bean is present even though `STANDALONE` mode does not include `shared` by default.
5. Create another test using `extraIncludes = "audit"` to add `audit` only in that test.
6. Run one test in `DIRECT_DEPENDENCIES` and one test in `ALL_DEPENDENCIES`; record which modules are bootstrapped in each case.
7. Verify that `sharedModules` is always included in all three modes.
8. Run architecture verification and confirm that the shared configuration does not alter API or dependency rules.

Results to record:

| Test | Bootstrap mode | Expected modules |
|---|---|---|
| `OrderModuleTests` | `STANDALONE` | `orders`, `shared` |
| `OrderWithDependenciesTests` | `DIRECT_DEPENDENCIES` | `orders`, direct dependencies, `shared` |
| `OrderWorkflowTests` | `ALL_DEPENDENCIES` | `orders`, all transitive dependencies, `shared` |
| `OrderAuditIntegrationTests` | `STANDALONE` + `extraIncludes = "audit"` | `orders`, `audit`, `shared` |

The display order of modules in logs is not a contract to rely on; verify the set of bootstrapped modules instead. If the result differs from expectations, check logical names, module detection, and the application class carrying `@Modulithic`.

## 12. Self-Check Questions

| Question | Expected Answer |
|---|---|
| Where is `sharedModules` declared? | On `@Modulithic` or `@Modulith` of the main application class. |
| What values does this attribute accept? | Logical names of application modules that must always be bootstrapped in module integration tests. |
| Does `sharedModules` apply to every bootstrap mode? | Yes, shared modules are included regardless of `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`. |
| How does `extraIncludes` differ from `sharedModules`? | `extraIncludes` only adds modules for one test class; `sharedModules` applies to all module integration tests and is also treated as an allowed dependency in allow-list verification. |
| Does `sharedModules` automatically create source-code dependencies or expose internal packages? | No. It allows the dependency in allow-list verification and adds the module to test bootstrap; edges still require actual references, and consumers must use public APIs or Named Interfaces. |
| When should a shared module not be used? | When a module is merely a business dependency of a few consumers, or when adding it unnecessarily widens the test context. |

After this lesson, you should be able to accurately identify shared modules, configure `sharedModules` on the application class, distinguish it from `extraIncludes`, and choose the appropriate bootstrap mode. The goal is to keep module tests stable while preserving architectural boundaries between modules.

## References

- [Spring Modulith — Fundamentals: Customizing the Application Modules Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
