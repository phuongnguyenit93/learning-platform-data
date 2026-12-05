# Listing Discovered Modules

## Learning Objectives

After this lesson, you will be able to:

- Use `ApplicationModules` to retrieve the **actual list of application modules** detected by Spring Modulith.
- Print key information for each module: identifier, display name, and base package.
- Sort the list in a deterministic order to make logs easier to read and compare across runs.
- Write JUnit tests to confirm that critical modules still exist, while detecting unexpected or missing modules when package structures change.
- Distinguish between checking the **module list**, checking **dependency rules** with `verify()`, and runtime testing with `@ApplicationModuleTest`.

In the **SPRING_MODULITH_VERIFICATION_TESTING** track, inspecting the module list is the first observational step before enforcing architectural boundary rules. A `verify()` test can pass yet fail to reflect the intended design if the scan entry point only sees part of the application. Therefore, you need to know exactly which modules the model has detected.

## 1. Context: Expectations vs. Discovery Results

Suppose an e-commerce application has the root package `com.example.store` with three business areas:

```text
src/main/java/com/example/store/
├── StoreApplication.java
├── catalog/
│   ├── ProductCatalog.java
│   └── internal/
│       └── ProductRepository.java
├── orders/
│   ├── OrderManagement.java
│   └── internal/
│       └── OrderService.java
└── payments/
    ├── PaymentManagement.java
    └── internal/
        └── PaymentService.java
```

With Spring Modulith's default module detection, **direct** sub-packages of the application package typically form modules:

| Base Package | Expected Module | Associated Internal Package |
| --- | --- | --- |
| `com.example.store.catalog` | `catalog` | `catalog.internal` |
| `com.example.store.orders` | `orders` | `orders.internal` |
| `com.example.store.payments` | `payments` | `payments.internal` |

The `orders.internal` package does not automatically become a fourth module. It belongs to the `orders` module.

```mermaid
flowchart TD
    A["com.example.store<br/>StoreApplication"] --> C["catalog"]
    A --> O["orders"]
    A --> P["payments"]
    C --> CI["internal"]
    O --> OI["internal"]
    P --> PI["internal"]
```

This is the **design expectation**. What Spring Modulith actually detects may differ if packages are organized differently or if the project customizes the module detection strategy. This lesson focuses on reconciling those two views.

## 2. Creating `ApplicationModules` and Listing All Modules

Place the main application class in the root package:

```java
// src/main/java/com/example/store/StoreApplication.java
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

In test code, build the model from that class:

```java
// src/test/java/com/example/store/ModuleInventoryTests.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInventoryTests {

    @Test
    void listDiscoveredModules() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules.of(StoreApplication.class)` analyzes types and packages within the application scope and builds the module model. It does not need to start an `ApplicationContext` to list modules; the test above does not require `@SpringBootTest`.

`forEach(System.out::println)` is helpful for quick observation during development, but the output string can be verbose and its format may change across Spring Modulith versions. You should not use the entire `toString()` string as comparison data in tests.

### Listing with `stream()`

To get a concise list of names:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

modules.stream()
        .map(module -> module.getIdentifier().toString())
        .forEach(System.out::println);
```

Illustrative output, **with no guaranteed default ordering**:

```text
catalog
orders
payments
```

`getIdentifier()` returns the logical identifier of the module. Converting it to a `String` in this example helps display and compare identifiers; you should not derive module names merely by slicing package strings from the full `ApplicationModule` `toString()` output.

## 3. Producing a Deterministic List for Log Inspection

When printing an inventory in CI, non-deterministic ordering makes logs hard to compare. You can sort by identifier before printing:

```java
package com.example.store;

import java.util.Comparator;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInventoryTests {

    @Test
    void printSortedModuleInventory() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.stream()
                .sorted(Comparator.comparing(
                        module -> module.getIdentifier().toString()))
                .forEach(module -> System.out.printf(
                        "id=%s | display=%s | package=%s%n",
                        module.getIdentifier(),
                        module.getDisplayName(),
                        module.getBasePackage()
                ));
    }
}
```

Illustrative output with the default structure:

```text
id=catalog  | display=Catalog  | package=com.example.store.catalog
id=orders   | display=Orders   | package=com.example.store.orders
id=payments | display=Payments | package=com.example.store.payments
```

The display names above are for illustration only. The actual value of `getDisplayName()` can be configured differently; pull the values from the model rather than hardcoding log expectations.

| Field | Meaning | Recommended Usage |
| --- | --- | --- |
| `getIdentifier()` | Module identifier determined by the detection mechanism | Logical key for listing, lookup, and comparison |
| `getDisplayName()` | Display name, which can be customized | Human-readable reporting for developers |
| `getBasePackage()` | Base package of the module | Identifying the source boundary being scanned |

If you only need a list of identifiers in a pipeline:

```java
import java.util.List;

List<String> ids = ApplicationModules.of(StoreApplication.class)
        .stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .toList();

System.out.println(ids);
```

The expected output of this example is `[catalog, orders, payments]`. `Stream.toList()` requires Java 16 or higher; for older Java projects, use `collect(Collectors.toList())` if the corresponding Spring Modulith version supports that environment.

## 4. Counting Modules and Checking Presence

From `stream()`, you can count modules and check individual identifiers:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

long count = modules.stream().count();
boolean hasOrders = modules.stream()
        .anyMatch(module ->
                module.getIdentifier().toString().equals("orders"));

System.out.println("Module count: " + count);
System.out.println("orders detected: " + hasOrders);
```

In this example, `count == 3` and `hasOrders == true` are expected.

However, **checking the count alone is not enough**. Both the three modules `catalog`, `orders`, `payments` and the three modules `catalog`, `orders`, `shared` have a count of 3. If you need to guarantee the exact list, compare against a set of identifiers.

### Testing the Exact List

```java
package com.example.store;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInventoryContractTests {

    @Test
    void discoverExactlyTheExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        Set<String> discovered = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        Set<String> expected = Set.of("catalog", "orders", "payments");

        assertEquals(expected, discovered);
    }
}
```

Comparing with a `Set` ignores iteration order. The test will fail if `payments` disappears or if an unlisted module such as `common` appears.

**When should you use this strict test?** When the team treats the application module list as an agreed architectural contract. When the application actively adds modules frequently, update the expected list alongside the design change, or use the softer check below.

### Testing Required Modules

```java
package com.example.store;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class RequiredModuleTests {

    @Test
    void criticalModulesMustExist() {
        Set<String> discovered = ApplicationModules
                .of(StoreApplication.class)
                .stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertTrue(discovered.containsAll(
                Set.of("catalog", "orders", "payments")));
    }
}
```

This test still fails if a required module is missing, while allowing other valid modules to be added. Choose between these two levels of strictness based on architectural intent, rather than fixing a count just for test convenience.

## 5. Investigating Extra or Missing Modules in the List

### Scenario A: A `shared` Module Appears

The team adds a package:

```text
com/example/store/
├── catalog/
├── orders/
├── payments/
└── shared/
    └── Money.java
```

Under the default detection mechanism, `shared` may be detected as a fourth module because it sits directly under the application package. This is not necessarily a Spring Modulith bug. It shows that the current package design exposes `shared` as a module boundary.

How to handle it depends on architectural goals: treat `shared` as a module with clear responsibilities, move shared types to the appropriate owner, or configure the detection strategy to match the design. Avoid arbitrarily moving or excluding packages just to make the module count pass a test.

### Scenario B: Three Business Areas Are Merged into One

```text
com/example/store/
└── business/
    ├── catalog/
    ├── orders/
    └── payments/
```

With default detection by direct sub-packages, the result may be only a single `business` module. Even if the source tree still has three business folders, Spring Modulith will not necessarily treat them as three sibling application modules.

Compare the printed **base packages** with the actual package tree, then choose an appropriate organization or detection configuration.

### Scenario C: Wrong Starting Point

```java
// Not suitable for scanning the entire store application:
ApplicationModules modules =
        ApplicationModules.of(com.example.store.orders.internal.OrderService.class);
```

An entry-point class placed too deep can narrow the discovery scope to the `orders.internal` package, causing other modules not to appear. For whole-application tests, select a class in the root package:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);
```

Module detection can also be affected by annotations or project configuration. Therefore, when results differ from expectations, check the entry point, package tree, and configuration rather than just counting log lines.

### Quick Diagnostic Table

| Signal from Inventory | What to Check | Meaning |
| --- | --- | --- |
| `payments` is completely missing | Is the package within the scan scope? | The model scope may be wrong or the package was moved |
| `business` exists but not `catalog`/`orders`/`payments` | Are the three business areas nested under one top-level package? | Boundaries are being merged |
| Extra `shared`/`config` appears | Does that package sit directly under the application package? | An unintended module boundary may be introduced |
| Module count matches, but names differ | Was a module renamed or replaced? | Counting alone misses changes |
| Log order changes | Did you sort by identifier before printing? | Iteration order should not be a test contract |
| Inventory is right, but architecture test fails | Are there cyclic dependencies, internal access, or `allowedDependencies` rules? | Dependency edges between modules must be inspected |

## 6. What Are the Limitations of an Inventory?

**Listing modules** answers the question: "Which boundaries does Spring Modulith currently see?". It does not answer: "Are those boundaries being respected?".

For example, `orders` might directly import a repository in `catalog.internal`. The module list still includes `catalog`, `orders`, and `payments`; an inventory check alone will not catch access to internal implementation details.

To verify boundaries and dependency rules, add a test:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesMustBeValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

When `verify()` runs, Spring Modulith checks architectural principles such as cyclic dependencies and unauthorized references to another module's internal types, along with declared dependency rules if configured. This is a **static structural check**.

Subsequent tests address different questions:

| Verification Step | Goal |
| --- | --- |
| Inventory `stream()` / `forEach()` | See the list of detected modules |
| Module set assertion | Guard the exact list or presence of mandatory modules |
| `ApplicationModules.verify()` | Catch boundary violations, invalid dependencies, and cyclic dependencies |
| `@ApplicationModuleTest` | Test a module's behavior in an appropriately scoped Spring test context |
| Event, database, and integration tests | Confirm business flows and runtime resources operate properly |

Building an inventory is a helpful foundational step for a quality gate, but on its own it does not verify database behavior, event publishing/consumption, or communication with external systems.

## 7. Integrating Inventory Tests into CI

Place the tests in `src/test/java` so the project's test runner discovers them automatically. A minimal quality gate can have **two independent tests**:

1. `ModuleInventoryContractTests`: confirms expected modules are detected.
2. `ArchitectureVerificationTests`: calls `verify()` to check architectural dependencies.

Run them with a build tool configured with Spring Modulith and JUnit 5:

```bash
./gradlew test
```

Or with Maven Wrapper:

```bash
./mvnw test
```

In CI, let test failures fail the pipeline. When intentionally creating a new module, update the inventory test in the same code change and explain the new boundary during code review.

**Do not snapshot `System.out::println` strings as a quality gate**: assert meaningful data such as the set of module identifiers instead. Sorted logs are solely for diagnostics.

## 8. Hands-On Exercise: Detecting Boundary Changes

**Context:** The team is migrating a monolithic e-commerce application to a Spring Modulith architecture. The agreed architecture consists of `catalog`, `orders`, and `payments`.

**Tasks:**

1. Create the package tree as shown in section 1 and the `StoreApplication` class in `com.example.store`.
2. Write a test that prints the module list with `forEach(System.out::println)`.
3. Replace it with printing `id`, `displayName`, and `basePackage` sorted by ascending `id`.
4. Write a test comparing `Set.of("catalog", "orders", "payments")` with the set of discovered modules.
5. Add a `com.example.store.shared` package containing a Java type; inspect the inventory and explain why an exact-match assertion can fail.
6. Try moving `orders` and `payments` under `business`; record the change in module count/identifiers.
7. Restore the three-module design and add a test calling `verify()` to the CI test suite.

**Completion Criteria:**

- Be able to print a clear, deterministically ordered module inventory.
- Explain why direct sub-packages and `internal` packages have different roles.
- Distinguish between checking the **exact count**, the **exact identifier set**, and **mandatory modules present**.
- Describe why an inventory test does not replace `verify()` or `@ApplicationModuleTest`.

## Self-Check Questions

1. An application has three modules, but a test only asserts `stream().count() == 3`. Why might the test miss boundary errors?
2. How does sorting by `getIdentifier().toString()` before printing improve change tracking?
3. Why is `catalog.internal` not expected to appear as a sibling module alongside `catalog`?
4. If the inventory lists all modules correctly but `verify()` fails, what categories of issues should be investigated?
5. When adding a valid new module, should you update the test comparing the full identifier set or switch to checking mandatory modules? Which design principles guide that decision?

## Summary

After creating `ApplicationModules` with `of(StoreApplication.class)`, use `forEach` for quick inspection or `stream()` to collect identifiers, sort them, and assert expectations. A good inventory shows **which modules Spring Modulith detected and in which packages**, helping spot drift during refactoring. Combining the inventory with `verify()` in CI strengthens boundary verification confidence; meanwhile, `@ApplicationModuleTest`, event tests, and database tests continue to protect runtime behavior.
