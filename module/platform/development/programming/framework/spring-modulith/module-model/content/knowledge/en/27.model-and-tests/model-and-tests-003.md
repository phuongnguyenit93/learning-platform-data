# `sharedModules` and Modules Always Included in Tests

When using `@ApplicationModuleTest`, Spring Modulith normally bootstraps only the module under test along with the dependency scope requested by the bootstrap mode. This keeps tests focused on one capability and avoids starting the entire application. However, some modules contain Spring configurations or infrastructure components used by many modules, such as shared security configuration, clocks, audit infrastructure, or foundational beans.

If every module test needs those components, you can declare them as shared modules using the `sharedModules` attribute of `@Modulithic`. Spring Modulith will always include declared shared modules when bootstrapping application module integration tests, regardless of whether a test uses `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.

## 1. The problem when testing modules in isolation

Suppose an e-commerce application has these modules:

```text
com.acme.shop
├── ShopApplication.java
├── shared
│   ├── SharedInfrastructureConfiguration.java
│   └── ClockProvider.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── PlaceOrderService.java
├── inventory
│   └── InventoryManagement.java
└── customer
    └── CustomerManagement.java
```

The `order` module uses a `Clock` provided by the shared configuration:

```java
package com.acme.shop.shared;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class SharedInfrastructureConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

A service in the `order` module injects `Clock`:

```java
package com.acme.shop.order.internal;

import java.time.Clock;

import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final Clock clock;

    PlaceOrderService(Clock clock) {
        this.clock = clock;
    }
}
```

An integration test placed in the `order` package and annotated with `@ApplicationModuleTest` runs in `STANDALONE` mode by default. If only the `order` module is bootstrapped without the `shared` module, Spring cannot find a `Clock` bean to instantiate `PlaceOrderService`. The test can fail during `ApplicationContext` startup even though `Clock` is infrastructure designed for every module to use.

We can include `shared` in every module test with `@Modulithic(sharedModules = "shared")`.

## 2. Declaring shared modules at the application level

Place `@Modulithic` on the Spring Boot application class and list the logical names of the shared modules:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(sharedModules = "shared")
@SpringBootApplication
public class ShopApplication {
}
```

If there are multiple shared modules, pass multiple names:

```java
@Modulithic(sharedModules = {
    "shared",
    "security",
    "observability"
})
@SpringBootApplication
public class ShopApplication {
}
```

`sharedModules` is a `String[]` attribute; each value is a module name according to the module arrangement detected by Spring Modulith. In this example, `shared` must be an already discovered application module. This attribute marks an existing module as shared; it does not create a new module out of an arbitrary package.

With the default detection strategy, the direct sub-package `com.acme.shop.shared` is recognized as a module. If the application uses `explicitly-annotated` or a custom detection strategy, that package must still satisfy the corresponding discovery rules.

`@Modulithic` can be used alongside `@SpringBootApplication` as shown above. Spring Modulith also provides `@Modulith`, a composed annotation for Spring Boot applications following Modulith conventions with the corresponding attributes, including `sharedModules`.

## 3. Shared modules are included in every `@ApplicationModuleTest`

To use `@ApplicationModuleTest`, add the Spring Modulith test starter to the test classpath. Gradle example:

```kotlin
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

If the project manages versions with the Spring Modulith BOM, you do not need to specify a separate version for this dependency.

Create an integration test for the `order` module:

```java
package com.acme.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderIntegrationTests {

    // Tests for business flows of the order module.
}
```

With `sharedModules = "shared"`, the test bootstrap will include:

```text
ApplicationContext of OrderIntegrationTests
├── order       module under test
└── shared      module declared as shared
```

As a result, the `Clock` bean from `shared` is present when Spring creates `order`'s components. The test remains scoped by module, while also receiving the foundational modules that the team designated as required in every bootstrap.

This rule applies to application module integration tests using `@ApplicationModuleTest` (built on `@ModuleSlicing`). It does not mean every JUnit test, plain unit test, or `@SpringBootTest` in the project automatically loads shared modules.

## 4. How does `sharedModules` interact with bootstrap modes?

`@ApplicationModuleTest` has three main bootstrap modes:

| Mode | Modules included in test | Shared modules |
| --- | --- | --- |
| `STANDALONE` | Only the module containing the test | Always added |
| `DIRECT_DEPENDENCIES` | The module containing the test and modules it directly depends on | Always added |
| `ALL_DEPENDENCIES` | The module containing the test and the entire tree of direct and transitive dependencies | Always added |

For example, suppose the dependency graph is:

```text
order ------> inventory ------> catalog
  |
  +---------> customer

shared: included in every module test
```

A test for `order` can declare a mode:

```java
@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrderIntegrationTests {
}
```

Then the bootstrap includes `order`, `inventory`, `customer`, and `shared`. The `catalog` module is a transitive dependency of `order` via `inventory`, so it is not part of `DIRECT_DEPENDENCIES` solely through that transitive relationship.

If you switch to `ALL_DEPENDENCIES`, `catalog` is also included because this mode expands to the entire dependency tree. `shared` is still added via the application-wide configuration, independent of the mode choice.

## 5. Distinguishing `sharedModules` from `extraIncludes`

Not every module needed in a single test should be marked as shared. Spring Modulith provides the `extraIncludes` attribute on `@ApplicationModuleTest` to add modules for that specific test regardless of the bootstrap mode.

For example, only one test in `order` needs the `reporting` module:

```java
package com.acme.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(extraIncludes = "reporting")
class OrderReportingIntegrationTests {
}
```

Comparing the options:

| Configuration | Scope | When to use |
| --- | --- | --- |
| `@Modulithic(sharedModules = "shared")` | All application module integration tests | Foundational module needed in every bootstrap |
| `@ApplicationModuleTest(extraIncludes = "reporting")` | Only the annotated test class | Additional module needed only in a few scenarios |
| `mode = DIRECT_DEPENDENCIES` | Direct dependencies of the module under test | When testing integration with modules that the current module directly depends on |
| `mode = ALL_DEPENDENCIES` | Entire dependency tree | When testing across the full chain of transitively dependent modules |

Do not add a module to `sharedModules` simply because one specific test needs it. Doing so forces every module test to bootstrap that module, unnecessarily increasing startup time and `ApplicationContext` scope.

## 6. A shared module is still an application module

A shared module does not disappear from the module model, nor is it an ignored package. It remains an application module with a base package, Spring beans, an API, and internal implementation like any other module.

You can inspect modules marked as shared via the API:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

class ModuleInspection {

    void inspectSharedModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.getSharedModules().forEach(System.out::println);
    }
}
```

`getSharedModules()` returns the set of `ApplicationModule` instances registered as shared in the module arrangement. This is how you confirm that the `@Modulithic` configuration is reflected in the module model.

Shared modules remain subject to package boundary rules. If the `shared` module has a `shared.internal` package, other modules do not automatically gain access to that package just because `shared` is marked as shared. Consumers must still use the root API package or a Named Interface exposed by the `shared` module.

## 7. Shared modules and `allowedDependencies`

`sharedModules` also matters for dependency checks. Spring Modulith treats shared modules as allowed dependencies for other modules. The `ApplicationModule.getAllowedDependencies(modules)` API describes the set of permitted dependencies, including explicitly declared dependencies and dependencies marked as shared on `ApplicationModules`.

For example, `order` needs to use the API of the `shared` module. Once `shared` is declared in `@Modulithic(sharedModules = "shared")`, that module is included in `order`'s allowed dependencies.

This does not mean every dependency is allowed. If `order` calls `reporting` when `reporting` is neither shared nor in the allowlist, verification can still report a violation. Shared only extends dependency permission to the modules explicitly declared as shared.

A shared module also does not expose all internal packages. Two questions still need to be kept distinct:

- Which modules may be depended upon? `sharedModules` and `allowedDependencies` relate to this question.
- Which packages/types may a consuming module access? The API package, Named Interfaces, and closed/open module rules determine this scope.

Therefore, expose the shared module's API clearly and keep internal implementations in appropriate sub-packages.

## 8. Which modules should be marked as shared?

A module suitable for `sharedModules` typically contains foundational components genuinely needed in almost every module test:

| Functional group | Examples |
| --- | --- |
| Shared Spring configuration | `Clock` bean, common converters, serialization configuration |
| Cross-cutting infrastructure | Audit infrastructure, observability, correlation IDs |
| Foundational components | Security configuration or a common abstraction required by every module |
| Shared policies | Technical components enforcing an application-wide convention |

Do not dump all utility code into one large `shared` module just because many places might import it. Distinguish a foundational module with clear ownership from a `common` package that accumulates every class without an obvious home.

If a module contains its own business logic, its own data, or heavy dependencies on an external system, consider leaving it as a regular module. Tests that need it can choose `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, or `extraIncludes` appropriately.

## 9. Cost of loading shared modules in every test

Every shared module increases the bootstrap scope of all application module integration tests. If a shared module contains many beans, auto-configurations, infrastructure connections, or external dependencies, test startup time can grow and tests can become more environment-dependent.

For example, a `shared` module containing `DataSource` configuration, HTTP clients, message brokers, caches, and unrelated components forces many tests to load those components even when testing a small business flow.

To keep tests fast and reliable:

1. Mark only modules genuinely needed by every module test.
2. Separate heavy infrastructure configurations into their own modules if not every test needs them.
3. Use `extraIncludes` for special tests instead of expanding global scope.
4. Use `@MockitoBean` to replace a component from another module when only mocking a dependency is needed.
5. Enable `DEBUG` logging for `org.springframework.modulith` when inspecting which modules are included in bootstrap.

If a business module must load too many beans from other modules, review its coupling. The module may need a narrower contract or may be able to react to domain events instead of depending directly on many components.

## 10. Verifying shared module configuration

You can write a small test to confirm that the shared module appears in the module model:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class SharedModuleConfigurationTests {

    @Test
    void registersSharedModule() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getSharedModules())
                .anyMatch(module -> module.getBasePackage().getName()
                        .equals("com.acme.shop.shared"));
    }
}
```

Then run an `@ApplicationModuleTest` in a module that uses a shared bean. If you want to inspect the bootstrap scope, configure logging:

```yaml
logging:
  level:
    org.springframework.modulith: DEBUG
```

The module test log shows the logical name, base package, direct dependencies, and beans included in the `ApplicationContext`. Checking the log helps confirm that the shared module is actually bootstrapped alongside the module under test.

`ApplicationModules.verify()` can still be used to verify module boundaries and dependencies:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Verification checks the module arrangement; `@ApplicationModuleTest` tests module bootstrap capability and integration behavior. The two forms of verification complement each other.

## 11. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| `sharedModules` creates a new module from the named package | The module must be discovered in the module arrangement; the attribute only marks an existing module as shared |
| Shared modules are only loaded when the module under test directly depends on them | Shared modules are included in every application module integration test, regardless of bootstrap mode |
| `STANDALONE` always loads strictly one module | It loads the current module along with any declared shared modules |
| `sharedModules` and `extraIncludes` are the same | One configuration applies globally; the other applies only to a specific test class |
| Shared modules are exempt from module verification | They remain application modules and still have API/internal boundaries |
| Marking a module as shared opens all internal packages | Shared affects bootstrap and allowed dependencies; it does not automatically make the module `OPEN` |
| Every test in the project loads shared modules | The rule applies to application module integration tests, not automatically to every unit test or `@SpringBootTest` |
| The more shared modules, the better | Each added module increases bootstrap scope and can make tests slower and more environment-dependent |

## 12. Key Takeaways

`@Modulithic(sharedModules = { ... })` declares shared application modules. Spring Modulith always includes them when bootstrapping any `@ApplicationModuleTest`, independent of `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`. Shared modules are also counted as permitted dependencies when Spring Modulith constructs allowed dependencies.

Use shared modules for Spring configuration and foundational components genuinely needed in every module test. Use `extraIncludes` when only a single test needs an extra module; use bootstrap modes when you want to expand along direct or transitive dependencies. A shared module remains an application module and still follows API boundaries, Named Interfaces, and standard architectural rules. Keep the shared list small to avoid making every test start too much infrastructure.

## References

- [Spring Modulith 2.2 — Fundamentals: Customizing the Application Modules Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 2.2 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `@Modulithic`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — `ApplicationModule.getAllowedDependencies(…)`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
