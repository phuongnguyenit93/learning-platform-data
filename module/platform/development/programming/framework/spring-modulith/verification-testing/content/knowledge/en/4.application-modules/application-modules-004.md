# Reading Module Names and Base Packages

## Learning Objectives

After this lesson, you will be able to:

- Use `ApplicationModules` to retrieve each `ApplicationModule` detected in a Spring Modulith application.
- Distinguish between **logical identifier** (`getIdentifier()`), **display name** (`getDisplayName()`), and **base package** (`getBasePackage()`).
- Read the full package name with `getBasePackage().getName()` for logging, verification, and cross-checking source code boundaries.
- Customize the display name with `@ApplicationModule(displayName = ...)` without altering the base package.
- Write JUnit tests to protect module metadata and integrate this check into the CI quality gate.

In the **SPRING_MODULITH_VERIFICATION_TESTING** track, reading module metadata accurately is the basis for identifying architectural boundaries before running `verify()` and testing behavior with `@ApplicationModuleTest`. The same module can carry three different forms of information: a name used for identification, a name meant for humans, and a package address in source code.

## 1. Three Pieces of Information Not to Confuse

Consider an order management module:

| Information | API | Example | Purpose |
| --- | --- | --- | --- |
| Logical identifier | `module.getIdentifier()` | `orders` | Identify the module in the model, used for lookups and dependency declarations |
| Display name | `module.getDisplayName()` | `Order Management` | Readable description for readers, documentation, or reports |
| Base package | `module.getBasePackage().getName()` | `com.acme.bookstore.orders` | Identify the package scope owned by the module |

These three values are **related but not identical**. The display name can be changed for readability without changing the base package; the base package is the full name following Java package naming rules; the logical identifier serves to name a module the way Spring Modulith recognizes it.

For example, the report lines:

```text
ID: orders
Display name: Order Management
Base package: com.acme.bookstore.orders
```

all describe **the same module**, not three different modules.

## 2. Running Example: Bookstore Application

Suppose the application has the root package `com.acme.bookstore`:

```text
src/main/java/com/acme/bookstore/
├── BookstoreApplication.java
├── catalog/
│   ├── BookCatalog.java
│   └── internal/
│       └── CatalogRepository.java
├── orders/
│   ├── OrderManagement.java
│   ├── package-info.java
│   └── internal/
│       └── OrderService.java
└── shipping/
    ├── ShippingManagement.java
    └── internal/
        └── DeliveryService.java
```

Application class:

```java
// src/main/java/com/acme/bookstore/BookstoreApplication.java
package com.acme.bookstore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BookstoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(BookstoreApplication.class, args);
    }
}
```

With Spring Modulith's default detection mechanism, the direct sub-packages `catalog`, `orders`, and `shipping` form three application modules. The `catalog.internal` and `orders.internal` packages reside **inside** their respective modules.

```mermaid
flowchart TD
    R["com.acme.bookstore<br/>BookstoreApplication"] --> C["catalog"]
    R --> O["orders"]
    R --> S["shipping"]
    C --> CI["catalog.internal"]
    O --> OI["orders.internal"]
    S --> SI["shipping.internal"]
```

If a different detection strategy is used, the result may change. Therefore, always verify the actual metadata via `ApplicationModules` rather than guessing solely from directory names.

## 3. Obtaining `ApplicationModules` to Read Metadata

A minimal JUnit 5 test:

```java
// src/test/java/com/acme/bookstore/ModuleMetadataTests.java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleMetadataTests {

    @Test
    void printModules() {
        ApplicationModules modules =
                ApplicationModules.of(BookstoreApplication.class);

        modules.forEach(module -> {
            System.out.println("ID: " + module.getIdentifier());
            System.out.println("Display: " + module.getDisplayName());
            System.out.println("Base package: "
                    + module.getBasePackage().getName());
            System.out.println("---");
        });
    }
}
```

Here:

1. `ApplicationModules.of(BookstoreApplication.class)` builds the module model from the application class's package.
2. `modules.forEach(...)` iterates over the detected `ApplicationModule` instances.
3. Each module provides logical, display, and base package information.

This is a **static structural check**; `@SpringBootTest`, database connections, an HTTP server, or a message broker are not needed just to read metadata.

Version note: `getIdentifier()` was introduced in Spring Modulith **1.3**. For older versions, check the Javadoc for the exact project version rather than copying the example verbatim. This lesson uses the current Spring Modulith API.

## 4. Reading a Module's Logical Name: `getIdentifier()`

`getIdentifier()` returns an `ApplicationModuleIdentifier`, not a `String`. When printed directly, `toString()` typically represents the identifier value:

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);

modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

Expected list with default configuration:

```text
catalog
orders
shipping
```

In an application configured differently, the identifier might not simply be the last package segment. Therefore, **do not manually slice the string** `com.acme.bookstore.orders` to infer the ID or assume every configuration uses the short ID `orders`.

If you need to look up the module again by identifier:

```java
var orders = modules.getModuleByName("orders")
        .orElseThrow(() ->
                new IllegalStateException("Orders module not found"));

System.out.println(orders.getIdentifier());
```

`getModuleByName("orders")` uses the actual logical identifier, **not the display name**. If the ID changes due to module detection configuration, read the ID list first and then update the lookup key accordingly.

## 5. Reading the Display Name: `getDisplayName()`

The display name is used when you need to describe the module in natural language. Do not treat it as a logical key or hardcode assumptions about how Spring Modulith generates default names, because the display name can be customized.

In this example, declare a display name for `orders` in the **module's base package**:

```java
// src/main/java/com/acme/bookstore/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management"
)
package com.acme.bookstore.orders;
```

Then read it:

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);

var orders = modules.getModuleByName("orders").orElseThrow();

System.out.println(orders.getIdentifier().toString());
System.out.println(orders.getDisplayName());
System.out.println(orders.getBasePackage().getName());
```

Expected output, assuming no configuration alters the identifier or package:

```text
orders
Order Management
com.acme.bookstore.orders
```

Only the **display name** was changed via `displayName`. The Java package remains `com.acme.bookstore.orders` and the default logical ID remains `orders`.

If you add a `shipping` module or edit the display name of `catalog`, read the actual output rather than guessing capitalization or diacritic conversion. A reliable report should separate machine-comparable data (ID, package) from human-facing display data (display name).

### When Should You Set a Custom Display Name?

- The module has a short technical name, such as `orders`, but needs a clearer name in documentation for business stakeholders.
- The source code uses English packages, while the architecture report uses Vietnamese.
- Two modules have relatively similar names and need distinct descriptions.

Do not rename the display name to **mask** poor boundaries. For example, if a `common` package carries too many responsibilities, giving it a nice display name still does not fix the architectural problem.

## 6. Reading the Base Package: `getBasePackage().getName()`

`module.getBasePackage()` returns an **`org.springframework.modulith.core.JavaPackage`** object, not a string. To obtain the full Java package name, call `getName()`:

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);

var orders = modules.getModuleByName("orders").orElseThrow();

String basePackage = orders.getBasePackage().getName();

System.out.println(basePackage);
// com.acme.bookstore.orders
```

The `JavaPackage` object also has `getLocalName()`, which returns the **last segment** of the package name:

```java
String fullName = orders.getBasePackage().getName();
String localName = orders.getBasePackage().getLocalName();

System.out.println(fullName);  // com.acme.bookstore.orders
System.out.println(localName); // orders
```

In this structure, the local name happens to match the logical ID. This is not a mandatory contract between `getIdentifier()` and `getLocalName()`, especially in projects with custom detection or fully qualified module names.

**A base package is not an operating system file path.** The value `com.acme.bookstore.orders` is a Java package name; in a standard Maven or Gradle project, the source code may live in `src/main/java/com/acme/bookstore/orders`, but compiled sources, generated code, or multi-source-set modules may be laid out differently.

### What Boundary Does the Base Package Define?

In the default module organization:

- Public types placed **directly** in `com.acme.bookstore.orders` form the default public interface of the `orders` module.
- Types belonging to `com.acme.bookstore.orders.internal` still belong to the `orders` module, but are internal under the default encapsulation rules.
- Other modules are not implicitly allowed to depend on `orders.internal` merely because Java permits importing a type declared `public`.

You can use **named interfaces** or open module configuration to adjust the public surface in intentional cases. However, the base package name still represents the module's root location; exposing additional APIs does not turn a sub-package into a sibling module.

## 7. Printing an Easy-to-Inspect Metadata Table

Logging `System.out::println` on an entire `ApplicationModule` object can be hard to read and unstable. For architectural reports, select three clear fields and **sort by ID**:

```java
package com.acme.bookstore;

import java.util.Comparator;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleReportTests {

    @Test
    void printMetadataTable() {
        ApplicationModules modules =
                ApplicationModules.of(BookstoreApplication.class);

        System.out.println("ID | Display name | Base package");
        modules.stream()
                .sorted(Comparator.comparing(
                        module -> module.getIdentifier().toString()))
                .forEach(module ->
                        System.out.printf("%s | %s | %s%n",
                                module.getIdentifier(),
                                module.getDisplayName(),
                                module.getBasePackage().getName()));
    }
}
```

Illustrative output (default display names of other modules may vary):

```text
ID       | Display name     | Base package
catalog  | Catalog          | com.acme.bookstore.catalog
orders   | Order Management | com.acme.bookstore.orders
shipping | Shipping         | com.acme.bookstore.shipping
```

Sorting by ID makes it easy to compare two runs and reduces noise when reading CI logs. Do not test by comparing the entire console output text block: an unrelated formatting change can cause the test to fail.

## 8. Writing Metadata Tests to Prevent Regressions

Suppose the team has agreed on the three modules and their base packages. A JUnit test can verify the entire **ID → base package** mapping:

```java
package com.acme.bookstore;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleMetadataContractTests {

    @Test
    void moduleIdsMustMapToExpectedPackages() {
        ApplicationModules modules =
                ApplicationModules.of(BookstoreApplication.class);

        Map<String, String> actual = modules.stream()
                .collect(Collectors.toMap(
                        module -> module.getIdentifier().toString(),
                        module -> module.getBasePackage().getName()
                ));

        Map<String, String> expected = Map.of(
                "catalog", "com.acme.bookstore.catalog",
                "orders", "com.acme.bookstore.orders",
                "shipping", "com.acme.bookstore.shipping"
        );

        assertEquals(expected, actual);
    }
}
```

This test detects **missing modules**, **extra modules**, or **modules whose base package moved**. It does not depend on iteration order because it compares a `Map`.

For modules whose display name is part of a reporting contract, you can also assert:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

// Inside a @Test method, after initializing "modules":
var orders = modules.getModuleByName("orders").orElseThrow();

assertEquals("Order Management", orders.getDisplayName());
assertEquals("com.acme.bookstore.orders",
        orders.getBasePackage().getName());
```

Only assert the display name when the team **intentionally** requires that exact string. If the application frequently changes the language of display names, keeping strict assertions on ID/base package is enough to protect boundaries.

### What Do Metadata Tests Add to `verify()`?

`verify()` checks for architectural violations within the detected model, such as cyclic dependencies or unauthorized access to internal parts. It **does not inherently know** that the development team expects the exact three modules `catalog`, `orders`, and `shipping`.

If a refactor accidentally merges `orders` and `shipping` into a `business` module, checking dependency relationships on the new model might not report errors according to the original architectural expectations. Metadata tests detect this structural change.

How to combine both verification layers:

```java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(BookstoreApplication.class).verify();
    }
}
```

When both `ModuleMetadataContractTests` and `ModuleArchitectureTests` are included in CI, you verify both that **the detected model has the right scope** and that **dependencies between the detected modules are valid**.

## 9. Common Pitfalls When Reading Metadata

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `getDisplayName()` differs from the last package segment | The display name was customized or interpreted by the library | Read `getIdentifier()` for a logical key; read `getBasePackage().getName()` for the package |
| Lookup via `getModuleByName("Order Management")` finds nothing | Display name was used instead of the ID | Look up by logical identifier, usually `orders` in this example |
| Report prints only `orders` without the full package | `getLocalName()` was used or package string was manually sliced | Use `getBasePackage().getName()` |
| Base package does not match design | Package was moved or module detection strategy changed | Compare root package and detection configuration |
| Unexpected `common` module appears | There is a `common` package directly under the root package | Review that package's responsibility and placement |
| `verify()` passes even though modules were merged | The detected model does not match the expected module set | Add a test asserting the ID → package mapping |
| Code using `getIdentifier()` fails to compile | Spring Modulith version is too old | Check the Javadoc for the version in use; upgrade if appropriate |

Some projects configure detection for **explicitly annotated packages only** or add other root packages. In such cases, do not infer modules solely from folders under `@SpringBootApplication`: data retrieved from `ApplicationModules` reflects the model Spring Modulith is actually using.

## 10. Hands-On Exercise

**Context:** A team is building an architectural quality gate for the Bookstore system. They want to know clearly what ID each module is recognized by, how it is displayed, and which package it owns.

**Requirements:**

1. Create `BookstoreApplication` and the `catalog`, `orders`, and `shipping` packages as shown in section 2.
2. In `ModuleMetadataTests`, use `ApplicationModules.of(BookstoreApplication.class)` to print the ID, display name, and full base package for each module.
3. Add `package-info.java` to `orders` with `displayName = "Order Management"`; observe which field changes and which fields stay the same.
4. Compare the output of `getBasePackage().getName()` with `getBasePackage().getLocalName()`; explain the difference.
5. Write `ModuleMetadataContractTests` comparing the ID → base package mapping as shown in section 8.
6. Temporarily move `shipping` under `business.shipping`, run the tests, and observe the differences in ID/package; then restore the design.
7. Run an additional `ApplicationModules.of(...).verify()` test to distinguish failures caused by **wrong metadata** from failures caused by **invalid dependencies**.

**Completion Criteria:** You can explain why `orders`, `Order Management`, and `com.acme.bookstore.orders` all describe the same module; read the exact types and values of the three APIs; and write tests that detect unintended base package changes.

## 11. Self-Check Questions

1. Why can `getBasePackage()` not be treated as a plain `String`?
2. When `displayName` is changed in `package-info.java`, do the logical ID and base package necessarily change as well?
3. Why should module lookup code use `getIdentifier()` instead of `getDisplayName()`?
4. How do `getLocalName()` and `getName()` on `JavaPackage` differ?
5. A module is moved from `com.acme.bookstore.orders` to `com.acme.bookstore.sales.orders` while all dependencies remain valid. Which test can help detect this unintended boundary change?
6. Why do metadata tests and `verify()` still need to be supplemented by `@ApplicationModuleTest` or integration tests when event flows and databases are involved?

## Summary

`ApplicationModule` provides three important pieces of information: **`getIdentifier()`** to identify the module, **`getDisplayName()`** for display, and **`getBasePackage().getName()`** to obtain the module's full Java package name. These values answer three distinct questions; using each one properly prevents lookup errors and wrong boundary assumptions. Put ID → package mapping assertions into CI alongside `verify()` to catch both unexpected module structure changes and invalid architectural dependencies; `@ApplicationModuleTest` and integration tests continue to protect runtime behavior.

### References

- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
