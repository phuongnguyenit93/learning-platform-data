# Printing the Model to Inspect Structure

## Learning Objectives

After this lesson, you will be able to:

1. Create the application's `ApplicationModules` model and **print the model directly** using `System.out.println(modules)` to inspect its structure.
2. Read the groups of information that typically appear in the text representation: module name, base package, exposed APIs, direct dependencies, and Spring beans.
3. Print only a single `ApplicationModule` when investigating a specific business area.
4. Build a **deterministically ordered report** from Spring Modulith APIs to compare structure across runs.
5. Use inspection results to investigate missing modules, merged packages, and unexpected dependencies; then turn key rules into `verify()` tests and assertions in CI.

This lesson belongs to the **ApplicationModules** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. Printing the model is a helpful observational step when starting architectural boundary verification; it shows **how Spring Modulith currently understands the application's source code**, before moving on to `@ApplicationModuleTest`, event testing, or database integration testing.

## 1. Why Print the Model?

Developers might look at a folder tree and assume `orders`, `catalog`, and `payments` are three independent modules. However, Spring Modulith detects modules based on **the root package, detection strategy, and application configuration**. A folder tree in an IDE does not by itself prove that the module model matches the design.

For example, if everything sits under `com.acme.store.business`, default detection may treat `business` as one large module. If `ApplicationModules` is built from a class in a package nested too deep, the result may miss several business areas.

Printing the model helps answer practical questions:

| Question | What to Inspect |
| --- | --- |
| Which modules did Spring Modulith find? | Logical names and the module list |
| Where does each module's boundary start? | Base package |
| Which APIs does a module expose to other modules? | Named interfaces and public types |
| Are there unexpected dependency arrows? | Direct module dependencies |
| Which types are recognized as Spring beans? | The Spring beans section in the model |
| Why does a module test load multiple beans? | Inspect the model, then check the `@ApplicationModuleTest` mode and dependency relationships |

**Distinguish clearly:** Printing the model is an **observational** operation. It does not automatically verify the correctness of each dependency, nor does it execute business flows.

## 2. Creating a Sample Application with Clear Boundaries

Consider an e-commerce application with the root package `com.acme.store`:

```text
src/main/java/com/acme/store/
├── StoreApplication.java
├── catalog/
│   ├── ProductCatalog.java
│   └── internal/
│       └── ProductService.java
├── orders/
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderService.java
└── payments/
    ├── PaymentManagement.java
    └── internal/
        └── PaymentListener.java
```

Place the Spring Boot class in the root package:

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

Expected model under default detection:

```mermaid
flowchart TB
    R["com.acme.store<br/>StoreApplication"] --> C["catalog"]
    R --> O["orders"]
    R --> P["payments"]
    O -->|"uses ProductCatalog"| C
    P -->|"listens to OrderPlaced"| O
```

In this example, `orders.internal.OrderService` uses the public API `catalog.ProductCatalog`, while `payments.internal.PaymentListener` listens to `orders.OrderPlaced`. Therefore, the **static model** dependency arrows are `orders → catalog` and `payments → orders`. This is a sample architecture; actual results appear only when the corresponding Java types are declared and referenced in code.

Example of an API in the target module's package:

```java
// src/main/java/com/acme/store/catalog/ProductCatalog.java
package com.acme.store.catalog;

public interface ProductCatalog {
    boolean exists(String productId);
}
```

A service in the `orders` module referencing that type:

```java
// src/main/java/com/acme/store/orders/internal/OrderService.java
package com.acme.store.orders.internal;

import com.acme.store.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final ProductCatalog products;

    OrderService(ProductCatalog products) {
        this.products = products;
    }

    boolean accepts(String productId) {
        return products.exists(productId);
    }
}
```

To observe the `payments → orders` arrow via an event, add:

```java
// src/main/java/com/acme/store/orders/OrderPlaced.java
package com.acme.store.orders;

public record OrderPlaced(String orderId) {}
```

```java
// src/main/java/com/acme/store/payments/internal/PaymentListener.java
package com.acme.store.payments.internal;

import com.acme.store.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("Preparing payment for " + event.orderId());
    }
}
```

The arrow direction runs from **the type in the source module** to **the referenced type belonging to the target module**. When a listener resides in `payments` and accepts `OrderPlaced` in `orders`, `payments` is the module with a static reference to `orders`. Whether the event is actually published and consumed properly at runtime requires a separate event test.

## 3. Printing the Entire `ApplicationModules` via `toString()`

The shortest way to inspect the model:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructurePrintTests {

    @Test
    void printApplicationModuleModel() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        System.out.println(modules);
    }
}
```

`System.out.println(modules)` invokes `modules.toString()`. Spring Modulith provides a text representation of the model, making it easy to review key details quickly. You can also write it explicitly:

```java
String modelText = modules.toString();
System.out.println(modelText);
```

**`@SpringBootTest` is not required** for this test: `ApplicationModules.of(...)` analyzes code structure and builds an architectural model without starting an `ApplicationContext`. The test reads information from the Java types present on the test classpath.

### Common Output Format

The printed text can contain multiple blocks, one per module. The abbreviated illustration below shows common kinds of data, **not a fixed verbatim snapshot** across every Spring Modulith version:

```text
# Orders
> Logical name: orders
> Base package: com.acme.store.orders
> Named interfaces:
  + ... default API ...
> Direct module dependencies:
  - catalog
> Spring beans:
  + ... OrderService ...

# Payments
> Logical name: payments
> Base package: com.acme.store.payments
> Named interfaces:
  + ... default API ...
> Direct module dependencies:
  - orders
> Spring beans:
  + ... PaymentListener ...
```

Display names, leading symbols, ordering, type name abbreviations, and level of detail in `toString()` may vary by version or module detection configuration. Read **the meaning of each section**, and do not use the entire string above as a strict standard in tests.

| Output Section | How to Interpret |
| --- | --- |
| Module heading / logical name | Which module is being described and its logical name for lookup |
| Base package | The base package owned by the module |
| Named interfaces | Types exposed via the default API or named interfaces |
| Direct module dependencies | Other modules directly referenced by code in the current module |
| Spring beans | Types/beans recognized within the module's scope |

A type appearing in the `Spring beans` section **does not mean** it is allowed to be accessed from other modules. Access rights must still be evaluated against the default API, named interfaces, and dependency rules.

## 4. Printing a Single `ApplicationModule` for Focused Investigation

When an application has dozens of modules, printing the entire `ApplicationModules` produces long logs. You can look up the module you want to inspect and print only that module:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructurePrintTests {

    @Test
    void printOrdersOnly() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var orders = modules.getModuleByName("orders")
                .orElseThrow(() ->
                        new IllegalStateException("Missing module orders"));

        System.out.println(orders);
    }
}
```

`ApplicationModule.toString()` lets you inspect a specific module. This approach is helpful when explaining why a package is not exposed, why a module gained a new dependency, or why test results differ from the design diagram.

If `orders` is not found, `orElseThrow()` fails the test clearly, which is useful when that module is a mandatory part of the architecture. During manual investigation, you can print the full list of IDs first to check actual identifiers:

```java
modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

Do not look up by display name if it differs from the logical identifier. In a project with fully qualified module names or custom detection strategies, the lookup key may not be the last segment of the package.

## 5. Producing a Short, Deterministically Ordered Structure Report

`toString()` is designed for quick human reading. When you want a consistent report to store in CI logs or compare two runs, you can construct strings from meaningful API fields.

Example containing only ID, package, and direct dependency targets:

```java
package com.acme.store;

import java.util.Comparator;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureReportTests {

    @Test
    void printDeterministicStructureReport() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.stream()
                .sorted(Comparator.comparing(
                        module -> module.getIdentifier().toString()))
                .forEach(module -> {
                    List<String> dependencies = module
                            .getDirectDependencies(modules)
                            .uniqueModules()
                            .map(target -> target.getIdentifier().toString())
                            .sorted()
                            .toList();

                    System.out.printf(
                            "id=%s | package=%s | direct=%s%n",
                            module.getIdentifier(),
                            module.getBasePackage().getName(),
                            dependencies);
                });
    }
}
```

In the illustrative model from section 2, the expected report is:

```text
id=catalog  | package=com.acme.store.catalog  | direct=[]
id=orders   | package=com.acme.store.orders   | direct=[catalog]
id=payments | package=com.acme.store.payments | direct=[orders]
```

Padding spaces in the example are only for readability, since the `printf` code does not auto-align columns. Order is controlled by two `sorted()` steps: once on source modules and once on the list of target modules.

`uniqueModules()` avoids printing duplicate target module names when multiple different Java types reference the same module. If you need to know **which exact class created a dependency**, you must iterate through each `ApplicationModuleDependency` rather than using only the unique target list.

### Creating a Minimal Summary with Only ID and Base Package

When a minimal output is needed:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

modules.stream()
        .sorted(Comparator.comparing(
                module -> module.getIdentifier().toString()))
        .forEach(module -> System.out.printf(
                "%s => %s%n",
                module.getIdentifier(),
                module.getBasePackage().getName()));
```

This is useful when you suspect multiple business areas are being merged under the same package. It also avoids depending on how the framework's `toString()` formats data.

## 6. Reading Output to Diagnose Architectural Changes

### Case 1: Missing `payments` Module

If only `catalog` and `orders` are printed, check:

- Is `StoreApplication` located in the root package `com.acme.store`?
- Does `payments` actually reside under the scanned package region?
- Are `payments` types on the classpath running the test?
- Does the project use a custom module detection strategy or exclude packages?

Until the model scope is resolved, a passing `verify()` call can still miss code that is outside the model.

### Case 2: Only a `business` Module Appears

If the structure is changed to:

```text
com/acme/store/
└── business/
    ├── catalog/
    ├── orders/
    └── payments/
```

with default detection by direct sub-packages, Spring Modulith may detect a single `business` module. The log immediately reveals the issue: the business packages are only sub-packages **inside** `business` instead of three sibling modules.

The fix should reflect the intended design: adjust the package structure or intentionally configure module detection. Do not modify tests merely to accept a model with wrong boundaries.

### Case 3: Reversed Dependency Appears

The design expects `orders → catalog`, yet the report shows `catalog → orders`. Check which type of `orders` code in `catalog` is referencing—for example via fields, constructors, implemented interfaces, or method signatures.

An arrow in the report represents a **static dependency between types**. It does not necessarily describe the business call direction at runtime. With events, a listener module usually has a static dependency on the publisher module's event type, even when the publisher knows nothing about the listener.

### Case 4: Unexpected Spring Bean Appears

A bean in `orders.internal` printed under the `orders` module can be completely valid. When a bean from another module appears in `@ApplicationModuleTest`, also check **the test's bootstrap mode**, dependent modules, and test configuration. Looking only at a bean name in the architectural report is not enough to conclude whether a bean is instantiated in the Spring test context.

| Symptom | What to Confirm | Next Step |
| --- | --- | --- |
| Missing module name | Root package, classpath, module detection method | Fix scan scope and reprint |
| One large module instead of the design | Are business areas placed under a single top-level package? | Review the package tree |
| Unexpected extra module appears | Is a new technical package placed alongside business module packages? | Decide the boundary for the new package |
| Unfamiliar dependency | Actual source type and target type | Check imports/references and public APIs |
| Missing named interface | `@NamedInterface` placement, exposed types | Check annotation/package and `getNamedInterfaces()` |
| `verify()` fails | Cyclic dependency, internal access, `allowedDependencies` | Read the violation and fix dependency direction |

## 7. Supplementing Diagrams and Docs with `Documenter`

When the model grows large, `toString()` text remains helpful but struggles to convey all arrows clearly. Spring Modulith provides `org.springframework.modulith.docs.Documenter` to generate module diagrams and *Application Module Canvases*.

With the `spring-modulith-docs` dependency in test scope, you can write:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateArchitectureDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

The methods produce outputs serving different purposes:

| Method | Result |
| --- | --- |
| `writeModulesAsPlantUml()` | Overview diagram of relationships between modules |
| `writeIndividualModulesAsPlantUml()` | Diagram of each individual module with its relevant dependencies |
| `writeModuleCanvases()` | Tables describing notable components such as Spring beans, aggregate roots, events, and configuration |

Under default configuration, generated docs are placed in the `spring-modulith-docs` directory under Maven/Gradle's build folder. These are **test-generated files** for inspection and inclusion in technical documentation; generating them does not imply the system has passed all architectural rules.

For simple problems, `System.out.println(modules)` is enough. For systems with many modules and dependencies, also using `Documenter` makes diagrams easier for everyone on the team to read. The choice depends on how the team uses documentation.

## 8. From Observation to Quality Gate

A clean report only describes the current state. To prevent regressions, turn critical expectations into **assertions** and run `verify()`.

For example, the team has finalized three modules and wants to preserve the list:

```java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureContractTests {

    @Test
    void detectsExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        Set<String> detected = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog", "orders", "payments"),
                detected);
    }

    @Test
    void boundariesAreValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

The first test verifies that **Spring Modulith sees the agreed module list**; the second test checks **architectural rules** such as cyclic dependencies, internal access, and declared `allowedDependencies` constraints.

In CI, you can run the JUnit test suite through the project's build tool:

```bash
./gradlew test
```

or:

```bash
./mvnw test
```

With Gradle, if `System.out.println` in tests does not appear on the console, the reason may be that the test runner only shows output when configured. You can enable standard stream logging for test tasks in Gradle Groovy DSL:

```groovy
tasks.withType(Test).configureEach {
    testLogging {
        showStandardStreams = true
    }
}
```

With Maven Surefire, test logs may end up in reports under `target/surefire-reports`, depending on output redirection settings. Do not assume `ApplicationModules.of(...)` failed to find modules just because the console printed nothing while the runner buffered stdout.

**Do not use `toString()` strings as snapshot assertions.** Formatting changes, print order changes, or type name rendering changes across Spring Modulith versions can break snapshots even when the architecture has not changed. When a quality gate is needed, compare **IDs, base packages, or dependency sets** extracted from the API and sorted/normalized.

### Static Tests and Runtime Tests Protect Different Layers

| Check Type | Question Answered |
| --- | --- |
| `System.out.println(modules)` | What does the current model look like? |
| Inventory / metadata assertions | Does the model have the agreed set of modules and packages? |
| `ApplicationModules.verify()` | Do dependencies between modules violate architectural rules? |
| `@ApplicationModuleTest` | How does a module behave in an appropriately scoped Spring test context? |
| Event / database / integration tests | Do event publishing/consumption, transactions, and runtime connections work properly? |

Because the `ApplicationModules` model is static, seeing an event listener printed does not prove that the listener is registered at runtime, receives events successfully, or updates the database accurately.

## 9. Hands-On Exercise

**Context:** The team is adding a quality gate for the `com.acme.store` system consisting of `catalog`, `orders`, and `payments`. After moving packages, the team is unsure whether Spring Modulith still sees the right boundaries.

**Requirements:**

1. Create the packages and `StoreApplication` class from section 2; ensure each business package contains at least one Java type.
2. Write a test calling `ApplicationModules.of(StoreApplication.class)` and `System.out.println(modules)`. Point out the module ID, base package, exposed APIs, dependencies, and Spring beans in the output.
3. Create `OrderService` referencing `ProductCatalog`, and create a listener in `payments` receiving `OrderPlaced`. Observe the two edges `orders → catalog` and `payments → orders`.
4. Use `getModuleByName("orders")` to print only the `orders` module; explain the benefit when debugging a large module.
5. Write a deterministically ordered report using `stream()`, `getIdentifier()`, `getBasePackage().getName()`, and `getDirectDependencies(modules).uniqueModules()`.
6. Move `catalog` and `orders` under `business` in a practice branch; reprint the model and explain the boundary change, then restore.
7. Add `ModuleArchitectureContractTests` with module set assertions and `verify()`, and run it via Maven or Gradle.
8. If `spring-modulith-docs` is available, generate diagrams with `Documenter` and compare the readability of diagrams against text logs.

**Completion Criteria:** You can accurately identify the sections of the output, point out differences between the expected package tree and the detected model, create deterministic reports, and explain why assertions, `verify()`, `@ApplicationModuleTest`, and event/database tests must all be combined for a complete quality gate.

## 10. Self-Check Questions

1. Which method of `ApplicationModules` does `System.out.println(modules)` invoke?
2. Why should the full `toString()` output not be used as a mandatory snapshot string in CI?
3. If the output shows `orders` but not `payments`, which causes can you check before concluding the module was deleted?
4. If `payments` listens to `OrderPlaced` from `orders`, which static dependency direction is detected?
5. Why is a Spring bean listed under `Spring beans` not automatically an API callable by other modules?
6. When should `Documenter` be used alongside text logs?
7. Is a passing `verify()` enough to conclude that events are delivered properly and database transactions commit? Why or why not?

## Summary

To **print the model and inspect structure** in Spring Modulith, create `ApplicationModules.of(StoreApplication.class)` and call `System.out.println(modules)`. Use `getModuleByName(...)` and print a single `ApplicationModule` when you need focus. Learn to read logical names, base packages, public interfaces, direct dependencies, and Spring beans; then use the API to build deterministically ordered reports when comparing across runs. Finally, turn key expectations into assertions and `verify()` in CI, combining `@ApplicationModuleTest` and event, database, and integration tests to protect both **architectural boundaries** and **runtime behavior**.

### References

- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
