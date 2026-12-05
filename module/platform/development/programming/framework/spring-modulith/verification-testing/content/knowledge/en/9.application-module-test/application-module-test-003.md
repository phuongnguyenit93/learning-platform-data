# Selecting the Module to Bootstrap with `@ApplicationModuleTest`

## 1. Why Must You Select the Right Module?

When testing a Spring Modulith application, the goal is usually to verify that a business capability works within its designed module boundary. For instance, the team wants to run tests for `order` without initializing all of `payment`, `reporting`, and unrelated components. If the wrong module is selected, the test may run with unintended beans, omit required beans, or fail when Spring cannot find the appropriate configuration.

**`@ApplicationModuleTest` selects one application module as the bootstrap target**, and then decides whether to load additional dependent modules. Selecting the **target module** and choosing the **scope of loaded modules** are two related yet distinct decisions:

- **Target module**: the module the test is written to verify, such as `order`.
- **Additional modules**: modules brought into the context by `BootstrapMode` or the `extraIncludes` attribute.
- **Actual context**: beyond beans from the selected modules, Spring Boot Test can still create required infrastructure beans and test configuration.

Within the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum, selecting the right module is the first step toward verifying architectural boundaries with `ApplicationModules`, testing behavior with `@ApplicationModuleTest`, testing events/databases, and putting tests into CI quality gates to detect invalid dependencies and regressions.

After this lesson, you will be able to place tests in the right package, use `module` and `classes` when tests live outside a module, predict the bootstrapped module set via `mode`/`extraIncludes`, and verify your selection through logs or targeted tests.

## 2. The Default Approach: Resolving the Module from the Test Class Package

In the default module model, each direct sub-package under the application's root package is an application module. Consider this application:

```text
src/
├── main/java/com/example/store/
│   ├── StoreApplication.java           # @SpringBootApplication
│   ├── order/                           # order module
│   │   ├── OrderPricing.java
│   │   └── internal/
│   │       └── OrderValidator.java
│   ├── inventory/                       # inventory module
│   ├── catalog/                         # catalog module
│   └── payment/                         # payment module
└── test/java/com/example/store/
    ├── order/
    │   ├── OrderPricingTests.java      # target module: order
    │   └── internal/
    │       └── OrderRulesTests.java    # still belongs to the order module
    └── payment/
        └── PaymentModuleTests.java     # target module: payment
```

With the test class:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderPricingTests {
    // @Test methods go here.
}
```

Spring Modulith uses the `ApplicationModules` model to determine that `com.example.store.order` belongs to the `order` module. A test class can also live in a sub-package such as `com.example.store.order.internal`; the target module is still `order`, **not** a separate module named `internal`.

This process can be represented as follows:

```mermaid
flowchart TD
    A[JUnit runs OrderPricingTests] --> B[Read the test class package]
    B --> C[Match against the ApplicationModules model]
    C --> D[Select target module: order]
    D --> E[Apply BootstrapMode and extraIncludes]
    E --> F[Initialize matching application context]
    F --> G[Run @Test assertions]
```

Notes on scope:

- Spring Modulith relies on the **application's module model**, rather than merely looking for the string `order` in the class name or test directory name.
- If the application uses a non-default module detection strategy, rely on the **actually recognized** module names and packages.
- Appropriate Spring Boot configuration is required—typically a `@SpringBootApplication` class in the root package or a configuration class specified for the test.
- With the default structure, the logical module name usually matches the module package name; projects may configure custom names.

## 3. Runnable Example: Placing Tests Inside the `order` Module

Suppose the application class is in `com.example.store`:

```java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

File `src/main/java/com/example/store/order/OrderPricing.java`:

```java
package com.example.store.order;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderPricing {

    public BigDecimal calculate(BigDecimal unitPrice, int quantity) {
        if (unitPrice.signum() < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Price and quantity must be valid");
        }
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

File `src/test/java/com/example/store/order/OrderPricingTests.java`:

```java
package com.example.store.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderPricingTests {

    @Autowired OrderPricing pricing;

    @Test
    void calculatesOrderTotalInOrderModule() {
        BigDecimal total = pricing.calculate(new BigDecimal("19.50"), 3);

        assertThat(total).isEqualByComparingTo("58.50");
    }
}
```

Project prerequisites: `spring-modulith-starter-test` in `test` scope, JUnit Jupiter, and AssertJ, with compatible Spring Boot / Spring Modulith versions managed consistently. `@ApplicationModuleTest` initializes the **real bean** `OrderPricing` from the `order` module; the assertion confirms the total calculation behavior. This example declares no external module beans and requires no datasource, making it ideal for observing module selection.

In practice, simply place the test in the right package and use the default annotation; **there is no need to write `module = "order"`**. Prefer this approach when test directories can mirror business modules.

## 4. Explicitly Selecting a Module When the Test Class Lies Outside Module Packages

Sometimes a group of tests is organized in a shared package such as `com.example.integrationtests` rather than under `com.example.store.order`. From that location, Spring Modulith cannot infer the target module from the package alone. **Starting with Spring Modulith 1.3**, `@ApplicationModuleTest` supports the `module` attribute to supply the **logical name** of the module to bootstrap.

```text
src/test/java/
└── com/example/integrationtests/
    └── OrderExternalTests.java         # Outside the order module package
```

Example explicitly specifying the module and application configuration class:

```java
package com.example.integrationtests;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.store.StoreApplication;
import com.example.store.order.OrderPricing;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    module = "order",
    classes = StoreApplication.class
)
class OrderExternalTests {

    @Autowired OrderPricing pricing;

    @Test
    void testsOrderModuleFromExternalPackage() {
        assertThat(pricing.calculate(new BigDecimal("12.00"), 2))
                .isEqualByComparingTo("24.00");
    }
}
```

In this example:

1. `module = "order"` selects the logical module `order`, even though the test class resides in `com.example.integrationtests`.
2. `classes = StoreApplication.class` explicitly points to the Spring Boot configuration class because the test lies outside the package hierarchy Spring Boot normally scans for configuration.
3. Since `mode` is omitted, the bootstrapper still uses the default `STANDALONE` mode.

`module` and `classes` serve **different roles**: `module` tells Spring Modulith *which business module to select*, whereas `classes` tells Spring Boot Test *which application configuration to use*. `classes` does not mean every bean in the application participates in the module test.

These two attributes are available in the Spring Modulith API **since version 1.3**. If your project uses an older version without support, place the test class inside the module package as shown earlier or upgrade according to your project's compatibility plan.

> **Naming warning:** The `module` value must be the **logical name of the module in the `ApplicationModules` model**. Do not default to `OrderService`, the test class name `OrderExternalTests`, or the full package `com.example.store.order` when the actual module name is `order`.

## 5. Distinguishing Target Module Selection from Bootstrap Scope Expansion

Once the target module is resolved as `order`, the bootstrapper determines which additional modules **are loaded alongside it**. Suppose dependencies are designed as follows:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    P[payment]
```

| Configuration on an `order` test class | Target module | Expected loaded application modules |
| --- | --- | --- |
| `@ApplicationModuleTest` | `order` | `order` |
| `mode = STANDALONE` | `order` | `order` |
| `mode = DIRECT_DEPENDENCIES` | `order` | `order`, `inventory` |
| `mode = ALL_DEPENDENCIES` | `order` | `order`, `inventory`, `catalog` |
| `mode = STANDALONE, extraIncludes = "payment"` | `order` | `order`, `payment` |

The values in the table are based on a **hypothetical** dependency graph; the actual list depends on the module model and dependencies analyzed in your application.

To request bootstrapping together with direct dependency modules:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryTests {
    // Target module remains order, while inventory is also loaded.
}
```

To load a specifically named additional module independently of `mode`:

```java
package com.example.store.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    extraIncludes = "payment"
)
class OrderPaymentTests {
    // payment is intentionally included for this integration scenario.
}
```

`extraIncludes` takes **application module names**, not arbitrary package names or class names. It adds modules to bootstrap; **it does not replace the target module**. In particular, including `payment` does not automatically make an illegal dependency from `order` to `payment` architecturally valid.

When integrating multiple modules, beans from additional modules may still require other dependencies or infrastructure. For instance, `DIRECT_DEPENDENCIES` brings `inventory` into the context without automatically bringing in all transitive dependencies of `inventory`; if an `inventory` bean requires a bean from `catalog`, review the scope and isolation strategy for that specific scenario.

## 6. Observing Logs and Beans to Confirm the Right Module Was Selected

A test that initializes successfully does not automatically tell the reader which module the bootstrapper selected. Spring Modulith provides detailed logging during module test preparation.

Add to your test configuration (for example `src/test/resources/application-test.properties` when the test activates the `test` profile, or whichever test configuration file Spring Boot loads):

```properties
logging.level.org.springframework.modulith=DEBUG
```

Then run `OrderPricingTests` and check the logs for details about the **target module**, **bootstrap mode**, and **included modules**. DEBUG logs may also show how component scanning and entity scanning are restricted. Exact log wording varies across Spring Modulith versions, so look for module names, packages, and reported module lists rather than matching a fixed message string.

Another way to verify is inspecting which beans were actually loaded. For instance, if `PaymentFacade` is a public bean in the `payment` module and the application has no extra test configuration supplying it:

```java
package com.example.store.order;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.store.payment.PaymentFacade;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleBoundaryTests {

    @Autowired ApplicationContext context;

    @Test
    void unrelatedPaymentModuleIsNotBootstrapped() {
        assertThat(context.getBeansOfType(PaymentFacade.class)).isEmpty();
    }
}
```

This bean check **assumes** the project defines `PaymentFacade` in the `payment` module; it is not part of the minimal `OrderPricing` example above. It simply verifies that the current context contains no bean of that type. Such checks should accompany business assertions rather than only asserting bean absence.

For large modules, the reliable verification strategy is **combining DEBUG logs, context startup results, and assertions on behavior/beans**. Avoid assuming every class on the JVM classpath is a bootstrapped Spring bean: classpath and application context are two distinct concepts.

## 7. Where Do Errors Appear When Selecting the Wrong Module?

| Symptom | Cause to inspect | Resolution |
| --- | --- | --- |
| Spring Modulith cannot resolve the test's module | Test class is outside module packages, or module detection strategy changed | Move the test into the module package; on supported versions, set `module` to the correct logical name |
| Spring Boot cannot find application configuration | Test package is not under the root configuration, or project configuration is misdeclared | Place the test in the right package or add `classes = StoreApplication.class` |
| Set `module = "orders"` when the actual module is `order` | Confused display name, package name, or class name with logical module name | Check the name in `ApplicationModules`/logs and correct the `module` value |
| Missing bean from another module (`UnsatisfiedDependencyException`) | `STANDALONE` does not load external dependencies or a test bean is missing | Mock the boundary, review boundaries, or intentionally widen `mode` |
| Test loads too many modules | Using `ALL_DEPENDENCIES`, broad `extraIncludes`, or extra test configuration | Narrow the scope and review integration needs |
| Datasource/schema initialization error | Persistence infrastructure is unconfigured, or entities/repositories fall outside scope | Prepare datasource, migrations/schema, and test data; check entity scanning |
| Architecture verification fails at test startup | Cross-module dependency rules are violated | Fix the dependency, public API, or architectural configuration; do not work around it by changing `mode` |

If a test fails, read the **root cause** in the exception chain before changing configuration. A missing bean error can reflect a narrow bootstrap scope, an awkward constructor dependency, or simply missing test infrastructure. Selecting the right module does not mean every dependency is automatically available.

## 8. Relation to Architecture Verification and Event Testing

Selecting a module only answers **"Which modules is this test initializing?"** A Spring Modulith system requires additional verifications:

**Structural and dependency verification.** You can create a standalone JUnit test:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesFollowDeclaredBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches dependency rule violations; `@ApplicationModuleTest` also performs structural verification automatically via `verifyAutomatically = true` in supported versions. Having an explicit architecture test in CI remains valuable for clear boundary error reporting, even when filters run only a subset of module tests.

**Event-based communication testing.** If `order` emits `OrderPlaced`, a `STANDALONE` test can confirm publication with `PublishedEvents` without loading consuming modules. To verify that **listeners actually execute** and modify data in another module, select an appropriate module scope and use `Scenario`, state assertions, or database integration tests. The fact that consuming modules are not loaded in `STANDALONE` is intentional.

**Persistence testing.** If the target module has JPA repositories, you need a datasource/schema and a data isolation strategy. `@ApplicationModuleTest` restricts bean/entity package scanning to the module, but does not supply a database or migrations itself. Check both module scope and persistence setup before concluding a test protects boundaries well.

**CI quality gate.** Run architecture verification tests together with module tests and integration tests in the Maven/Gradle test stage. In multi-module projects, group tests by execution time and infrastructure needs, while ensuring any module dependency violation fails the build.

## 9. Checklist for Selecting a Module Before Running Tests

1. **Define the goal:** Is the test verifying `order` alone or an `order → inventory` flow?
2. **Confirm the model:** Do the module's package and logical name in `ApplicationModules` match expectations?
3. **Place the test class:** Prefer placing it in the module package; if outside, use `module` and `classes` when needed (Spring Modulith 1.3+).
4. **Choose the mode:** Start with `STANDALONE`; only choose `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, or `extraIncludes` for a concrete integration reason.
5. **Prepare dependencies:** External module beans must be mocked or loaded via the selected scope; database and messaging infrastructure must be configured if needed.
6. **Verify in practice:** Read DEBUG logs, inspect loaded beans, and write business assertions.
7. **Protect the architecture:** Run `ApplicationModules.verify()` in CI alongside behavioral tests.

## 10. Questions and Practice Exercises

1. For a test in `com.example.store.order.internal`, is the target module `order` or `internal`? Explain using how Spring Modulith detects modules.
2. When moving `OrderPricingTests` to `com.example.integrationtests`, which attribute is needed to specify the target module? Why might `classes` also be required?
3. In the `order → inventory → catalog` graph, why do `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES` load different module sets? Does this change the target module?
4. Write a test class using `extraIncludes = "payment"` and compare its bootstrap logs with a `STANDALONE` test.
5. Introduce an illegal dependency from `order` to an `internal` package of `payment`. Inspect how `ApplicationModules.verify()` reports the error and explain why adding `payment` to `extraIncludes` is not an architectural fix.

**Conclusion:** In Spring Modulith, selecting the bootstrap module starts from the **test class package location**; from version 1.3+, you can explicitly select via `module` when tests sit outside module packages. Next, decide which dependent modules to load through `BootstrapMode` and `extraIncludes`. Combining deliberate selection with logs, assertions, and `ApplicationModules` verification ensures your test suite protects architectural boundaries and catches regressions in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest` (`module`, `classes`, `mode`, `extraIncludes` attributes)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
