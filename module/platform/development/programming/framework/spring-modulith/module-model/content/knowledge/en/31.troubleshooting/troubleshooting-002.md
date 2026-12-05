# Wrong Root Package Selected for the Main Application Class

Spring Modulith infers the application module structure from the package of the application class passed to `ApplicationModules.of(…)`. Therefore, the package location of the `@SpringBootApplication` class directly affects module recognition. If this class sits too high or too deep in the package tree, Spring Modulith may identify the wrong module base packages, merge multiple business areas into a single module, or omit expected modules.

This problem often occurs when a Spring Boot application has grown over time, the main class was placed in a convenience package like `com.acme`, or the startup class was moved into a `bootstrap` subpackage without revisiting the module model. The first step is to determine the root package the application actually needs, then place the main application class in the exact common parent package of the modules.

## 1. The application class package determines the module root

Suppose a shop application has these packages:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
├── customers
└── shipping
```

With the main class declared as:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

When creating the model with:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Spring Modulith uses `com.acme.shop` as the root package to detect modules. With the default detection rule, direct subpackages such as `orders`, `inventory`, `customers`, and `shipping` can be recognized as application modules.

The expected structure can be visualized as follows:

```mermaid
flowchart TD
    root[com.acme.shop - application root]
    root --> orders[orders module]
    root --> inventory[inventory module]
    root --> customers[customers module]
    root --> shipping[shipping module]
```

The root package should be the common parent package that accurately reflects the application boundary. It is not a folder name on disk, nor an arbitrary package just because the main class happens to compile there. The `package` declaration in Java code and the application class location are used to determine the root.

## 2. Symptoms of a root package that is too high

Suppose the main class is placed at `com.acme.Application`:

```java
package com.acme;

@SpringBootApplication
public class Application {
    // main method
}
```

While the actual modules reside under `com.acme.shop`, the root package Spring Modulith receives is `com.acme`, which is broader than the shop application boundary.

```text
com.acme
├── Application.java
├── shop
│   ├── orders
│   ├── inventory
│   └── customers
└── reporting-tool
    ├── exports
    └── dashboards
```

With default detection, direct subpackages of `com.acme` may be recognized as module base packages. `shop` can then become one large module, with `orders`, `inventory`, and `customers` nested inside it instead of being recognized as separate modules. The `reporting-tool` package may also be pulled into the same application model even though it does not belong to the shop application.

Common symptoms include:

- `ApplicationModules.of(Application.class)` returns only a few top-level modules without the expected business modules.
- Module names reported in verification errors differ from the group names used in design.
- Dependencies between `orders` and `inventory` are not represented as two separate modules.
- A package belonging to a tool or neighboring application is pulled into the module model.
- `@ApplicationModuleTest` or architecture tests run with a different scope than expected because an overly broad application class is used as the anchor.

Check the application class package before editing `allowedDependencies` or adding Named Interfaces. If the root is too broad, metadata changes on individual modules may only mask the symptoms without fixing the root cause.

## 3. Symptoms of a root package that is too deep

The opposite case is placing the main class in a subpackage, such as `com.acme.shop.bootstrap`:

```java
package com.acme.shop.bootstrap;

@SpringBootApplication
public class ShopApplication {
    // main method
}
```

While the business modules are sibling packages of `bootstrap`:

```text
com.acme.shop
├── bootstrap
│   └── ShopApplication.java
├── orders
├── inventory
└── customers
```

The selected root package is `com.acme.shop.bootstrap`. The `orders`, `inventory`, and `customers` packages sit outside this package tree, so they are not detected as submodules of that root. Default Spring Boot component scanning also starts from the `@SpringBootApplication` class's package and its subpackages, so beans in sibling packages may not be scanned.

Symptoms may include:

- The module model lacks the business modules or only detects packages beneath `bootstrap`.
- Some beans are not registered by Spring and throw `NoSuchBeanDefinitionException` at startup.
- `@SpringBootTest` or `@ApplicationModuleTest` fails to locate the expected application configuration.
- Tests need extra component scan or configuration classes specified in order to see beans outside the root package.

In this situation, moving the main application class up to `com.acme.shop` usually resolves both module discovery and default component scanning at the same time.

## 4. Place the application class in the common parent package

For the example structure, the appropriate location is `com.acme.shop.ShopApplication`, sitting directly in the application's root package:

```text
src/main/java
└── com/acme/shop
    ├── ShopApplication.java
    ├── orders
    ├── inventory
    ├── customers
    └── shipping
```

Follow these steps:

1. Identify the smallest common parent package covering the application class and the business modules to manage.
2. Move the main class file into that package.
3. Update the `package` declaration and any imports/references to the new fully qualified name.
4. Check run configurations, manifests, or launchers referencing the old main class.
5. Check tests using `ShopApplication.class` or Spring Boot configuration so they all point to the new application class.
6. Rebuild the module model with `ApplicationModules.of(ShopApplication.class)` and inspect the module list.

Example of the main class after moving:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

There is no need to add `scanBasePackages` if the default package already covers all application packages. Explicit component scan configuration should only be added when there is a clear reason regarding the scope of beans to scan.

## 5. Distinguish the module root from the component scan base package

Both mechanisms often rely on the main class's package, yet they answer two different questions:

| Mechanism | Question | Default determination |
|---|---|---|
| Spring Modulith module discovery | Which packages are considered application modules? | Package of the application class passed to `ApplicationModules.of(…)`, then the detection strategy is applied |
| Spring Boot component scanning | Which packages are scanned for Spring components? | Package of the `@SpringBootApplication` class and its subpackages |

For example, Spring Boot can be configured as:

```java
@SpringBootApplication(scanBasePackages = "com.acme.shop")
public class Application {
    // main method
}
```

This changes the component scan scope. It does not automatically change the root package used by `ApplicationModules.of(Application.class)`. If `Application` still resides in `com.acme`, module discovery still uses `com.acme` as the root.

Therefore, `scanBasePackages` is not a direct fix when Spring Modulith picks the wrong module root. Placing the application class in the appropriate common parent package is simpler and more consistent. If there is a reason the main class cannot be moved, handle the module model and component scanning separately while ensuring both scopes are verified clearly.

## 6. Verify the root and module list with tests

Write an architecture test using the exact application class that runs in production:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversExpectedModulesFromApplicationPackage() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();
        assertThat(modules.getModuleByName("customers")).isPresent();
    }
}
```

When you need to inspect all discovery results, iterate over the model:

```java
ApplicationModules.of(ShopApplication.class)
        .stream()
        .forEach(module -> System.out.printf(
                "%s -> %s%n",
                module.getName(),
                module.getBasePackage().getName()
        ));
```

The output lets you compare the module names and base packages that Spring Modulith actually selected. Compare this against the intended package diagram, especially for modules that are being merged or missing.

After confirming discovery, call `verify()` to check dependencies and boundaries:

```java
@Test
void verifiesModuleBoundaries() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

If discovery is already correct but verification fails, then address the specific dependencies, Named Interfaces, or `allowedDependencies`. Do not use a verification error to infer a wrong root without checking the module model list first.

## 7. Ensure tests use the same application root

Another cause is production and tests using different application configuration classes. For instance, production calls `ApplicationModules.of(ShopApplication.class)`, whereas an older architecture test uses `ApplicationModules.of(TestApplication.class)` with `TestApplication` located in a different package.

In that case, the two places can produce different module models even while reading the same source tree. You should:

- Use the same application class for architecture tests and runtime verification.
- Avoid creating an extra `@SpringBootApplication` class in a test package just to boot the context unless necessary.
- If separate test configuration is needed, use `@TestConfiguration` or import test configuration while keeping the original application class as the anchor.
- Place `@ApplicationModuleTest` classes inside the package of the module under test so Spring Modulith identifies the right module under test.

Example module test for `orders`:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {
    // Tests focused on the orders module.
}
```

The test class's package determines the module under test; the application root still needs to be determined from the appropriate application class. Avoid letting a test anchor in a different package skew discovery results away from production.

## 8. When do you need a custom module detection strategy?

Once the root package is correct, you may find that the project's package structure does not follow the default convention. For example, modules are placed under `com.acme.shop.contexts.orders` and `com.acme.shop.contexts.inventory` rather than as direct subpackages of `com.acme.shop`.

In that case, a custom `ApplicationModuleDetectionStrategy` can change how module base packages are selected beneath the identified root. This strategy is suitable when:

- The application intentionally groups modules under an intermediate package such as `contexts`.
- Only certain subpackages are considered modules.
- The project has its own module base package convention that must be explicitly encoded.

A custom detection strategy is not a substitute for choosing the right application root. If the root is too deep, a strategy cannot make parent or sibling packages outside the root appear in the analyzed package tree. If the root is too broad, a strategy can filter out detected modules, but Spring Boot component scanning may still scan a broad scope corresponding to the application class.

Therefore, the resolution order should be: set the right root first, then customize the detection strategy if the sub-structure requires non-default rules. When using a custom strategy in production, its implementation and registration configuration must be on the runtime classpath; if placed only in test sources, the module model at test time and runtime can diverge.

## 9. Quick diagnostic checklist

When the module list does not match expectations, check in order:

| Question | Error symptom | Action |
|---|---|---|
| Which package is the application class in? | Lies outside the common parent package or in a subpackage that is too deep | Move the main class to the appropriate root package |
| Which class is `ApplicationModules.of(…)` receiving? | Tests use a different class than production | Use the same application class as the anchor |
| Are business modules subpackages of the root? | Some packages lie outside the root tree | Fix the root location or package organization |
| Is the detection strategy changing default rules? | Selected module base packages differ from expectations | Inspect the strategy and its registration |
| Does component scan cover the required beans? | Missing beans from sibling packages | Fix the main class package or configure intentional component scanning |
| Is `scanBasePackages` expected to change the module root? | Component scan works, but the module model is still wrong | Pass the right class to `ApplicationModules.of(…)` |
| Are architecture tests placed in the right package? | Module tests misidentify the target module | Place tests in the target module's package |

## 10. Self-check exercise

Given the following structure:

```text
com.acme
├── Application.java
└── shop
    ├── orders
    ├── inventory
    └── customers
```

The `Application` class is annotated with `@SpringBootApplication`. Answer:

1. When calling `ApplicationModules.of(Application.class)`, what root package is selected?
2. With default detection, which package can be recognized directly as a module base package?
3. Why might `orders`, `inventory`, and `customers` fail to appear as three separate modules?
4. If only `scanBasePackages = "com.acme.shop"` is added, does the module root automatically change to `com.acme.shop`?
5. Which package should the main class be moved to so that module discovery and default component scanning both cover the shop application?

Expected answers:

| Question | Answer |
|---|---|
| Current root package | `com.acme` |
| Direct subpackage | `com.acme.shop` |
| Business modules | Located one level deeper than the default root |
| Does `scanBasePackages` change the module root? | No, it only changes the component scan scope |
| Suitable main class location | `com.acme.shop.Application` or `com.acme.shop.ShopApplication` |

Try moving the application class on an experimental branch, updating references to that class, and re-running the discovery test. Confirm that the module model recognizes `orders`, `inventory`, and `customers`, then run `ApplicationModules.verify()` to check boundaries. If the root package is already right yet the module base packages still do not fit, only then consider a custom detection strategy.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — API: ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
- [Spring Boot — Auto-configuration and Component Scanning](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html)
