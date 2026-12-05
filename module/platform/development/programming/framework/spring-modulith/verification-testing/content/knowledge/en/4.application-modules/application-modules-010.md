# Customizing `ApplicationModules` Initialization

## Learning Objectives

After this lesson, you will be able to:

1. Choose the right overload of `ApplicationModules.of(...)` when starting from **an application class**, **a package name**, **an exclusion predicate**, or **an `ImportOption`**.
2. Explain why `of(Application.class)` and `of("com.example.app")` can yield different models if the application class carries `@Modulithic` metadata.
3. Use `@Modulithic(additionalPackages = ...)` to scan additional root packages and distinguish this from changing how modules are detected.
4. Switch to the `explicitly-annotated` detection strategy, or build a custom `ApplicationModuleDetectionStrategy` when the source layout does not follow default conventions.
5. Inspect detected modules before calling `verify()`, make initialization configuration part of the CI quality gate, and understand the limits of static architecture verification.

This lesson belongs to the **ApplicationModules** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track. Spring Modulith only verifies dependencies across the modules that the model has detected. Therefore, **the entry point, scan scope, excluded classes, and detection strategy** directly affect the value of architectural boundary verification.

## 1. Why Customize Initialization?

For a typical Spring Boot application, the simplest starting point is:

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);
```

Under the default detection strategy, Spring Modulith treats direct sub-packages of the package containing `BookstoreApplication` as application modules. This works well when bounded contexts are already clearly organized by package.

However, real projects often have exceptions:

- A few packages such as `generated` or `db` contain auxiliary code that the team wants excluded from architectural analysis.
- The application has business code in a root package **different** from the main Spring Boot class's package.
- Only packages annotated with `@ApplicationModule` should be treated as modules.
- The architecture follows a custom convention—for instance, modules only reside in packages matching a team-defined list of names.
- You need to adjust which classes are imported for analysis without altering module boundaries.

Each scenario should use **the right mechanism**. Do not arbitrarily exclude code from the model just because `verify()` is reporting violations: skipped parts will not be fully verified.

## 2. Running Example

Suppose the application has the structure:

```text
src/main/java/
└── com/acme/bookstore/
    ├── BookstoreApplication.java
    ├── catalog/
    │   ├── BookCatalog.java
    │   └── internal/
    │       └── BookRepository.java
    ├── orders/
    │   ├── OrderManagement.java
    │   └── internal/
    │       └── OrderService.java
    ├── payments/
    │   └── PaymentManagement.java
    └── generated/
        └── LegacyDatabaseMapping.java
```

`BookstoreApplication` resides in the root package:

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

If all packages above contain compiled classes and the project uses the default strategy, the module list may include:

```text
catalog
generated
orders
payments
```

This is a consequence of **detection rules**, not an assertion that `generated` is a good business boundary. Depending on the goal, the team must decide whether to keep it as a module, move the code to the appropriate owner, or exclude it with a clear rationale.

## 3. Common Overloads of `ApplicationModules.of`

| Call | Input | When It Fits |
| --- | --- | --- |
| `of(BookstoreApplication.class)` | Application class | Scan from the class's package; read Modulith metadata on the class |
| `of("com.acme.bookstore")` | Java package name | Initialize from a specific package without referencing the application class |
| `of(BookstoreApplication.class, ignored)` | Class + `DescribedPredicate` | Intentionally exclude specific classes/packages |
| `of("com.acme.bookstore", ignored)` | Package + `DescribedPredicate` | Specify root package and exclude types together |
| `of(BookstoreApplication.class, importOption)` | Class + `ImportOption` | Customize class file import conditions |
| `of("com.acme.bookstore", importOption)` | Package + `ImportOption` | Combine package name with an import policy |

In the current API, predicate overloads accept **`com.tngtech.archunit.base.DescribedPredicate`** over `JavaClass`. `ImportOption` is an **ArchUnit** abstraction for deciding which class files are imported. These are two distinct mechanisms and should not be swapped mechanically.

### Using the Application Class

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);
```

Spring Modulith uses `BookstoreApplication`'s package as the starting point and reads any Modulith configuration metadata placed on that class.

### Using a Package Name

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of("com.acme.bookstore");
```

This is a **Java package name**, not a file path like `src/main/java/com/acme/bookstore`. Initializing from a `String` suits an independent package-based inspection. It **does not have an application class from which to read `@Modulithic` annotations**.

Both approaches can produce the same model in default cases; however, do not assume they are always equivalent when the application configures additional roots or custom metadata.

## 4. Verifying Scope Immediately After Initialization

Before applying a quality gate, **inspect the modules that are actually detected**:

```java
// src/test/java/com/acme/bookstore/ModuleInitializationTests.java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInitializationTests {

    @Test
    void showDiscoveredModules() {
        ApplicationModules modules =
                ApplicationModules.of(BookstoreApplication.class);

        modules.stream()
                .map(module -> module.getIdentifier().toString())
                .sorted()
                .forEach(System.out::println);
    }
}
```

Useful APIs when checking initialization:

- `modules.getSource()`: the source object used to build the model, typically an application class or package name.
- `modules.stream()`: the stream of detected application modules.
- `modules.getModuleByName(...)`: look up a module by identifier.
- `modules.getModuleForPackage(...)`: check which module a package is assigned to.
- `modules.getRootPackages()`: the list of root packages used by the model (**Spring Modulith 1.4+**).

Example:

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);

System.out.println("Source: " + modules.getSource());

modules.getRootPackages().stream()
        .map(root -> root.getName())
        .sorted()
        .forEach(root -> System.out.println("Root: " + root));
```

If the project uses a version older than 1.4, read the root package names from the input configuration rather than using unsupported `getRootPackages()`. **A root package is not synonymous with a module**: the root defines the code region scanned to discover modules, while modules are the units recognized inside that region.

## 5. Excluding a Package with `DescribedPredicate`

Suppose `com.acme.bookstore.generated` is a code region generated by a data conversion tool, and the team decided not to include it in the business module model.

Spring Modulith allows passing a predicate specifying which classes **to ignore**:

```java
package com.acme.bookstore;

import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ExcludedPackageTests {

    @Test
    void ignoreGeneratedCode() {
        ApplicationModules modules = ApplicationModules.of(
                BookstoreApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.acme.bookstore.generated..")
        );

        modules.stream()
                .map(module -> module.getIdentifier().toString())
                .sorted()
                .forEach(System.out::println);
    }
}
```

In ArchUnit, the expression `com.acme.bookstore.generated..` matches the `generated` package **and its sub-packages**. When all types in that branch are excluded from the analyzed class set, the model no longer inspects their contents and typically no longer includes the `generated` module.

Distinguish the two expressions:

| `resideInAPackage(...)` Expression | Applicable Scope |
| --- | --- |
| `"com.acme.bookstore.generated"` | Only classes in that **exact package** |
| `"com.acme.bookstore.generated.."` | Classes in that package **and all sub-packages** |

If you only exclude classes directly in `generated`, `generated.internal` may still be analyzed. Always verify the actual effect by printing the inventory and checking which types remain assigned to modules.

### Excluding When Initializing from a Package String

```java
ApplicationModules modules = ApplicationModules.of(
        "com.acme.bookstore",
        JavaClass.Predicates.resideInAPackage(
                "com.acme.bookstore.generated..")
);
```

This overload specifies both the starting point and the exclusion condition, but does not read `@Modulithic` from an application class.

**Important limitation:** Excluding classes can **hide dependency violations** within that code. For business code owned by the team, prefer fixing actual boundaries; only exclude when you understand why those classes are removed from verification scope and have appropriate alternative tests.

## 6. Customizing Class Imports with `ImportOption`

ArchUnit's `ImportOption` decides **which class file sources** are permitted into the analysis process. It fits when you want to define class import policy at the test runner or classpath level.

Example:

```java
package com.acme.bookstore;

import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleClassImportTests {

    @Test
    void inspectProductionClasses() {
        ApplicationModules modules = ApplicationModules.of(
                BookstoreApplication.class,
                ImportOption.Predefined.DO_NOT_INCLUDE_TESTS
        );

        modules.forEach(System.out::println);
    }
}
```

Overloads accepting `ImportOption` have been available since **Spring Modulith 1.2**. This example instructs ArchUnit to skip classes from test locations using a predefined `ImportOption`. If a project uses a non-standard classpath layout, verify that the import option properly distinguishes production code from test code.

### How Does `DescribedPredicate` Differ from `ImportOption`?

| Criterion | Exclusion Predicate | `ImportOption` |
| --- | --- | --- |
| Target input | Java types/`JavaClass` or package groups | Class file locations processed by the importer |
| Example | Exclude `com.acme.bookstore.generated..` | Do not import classes from test paths |
| Goal | Specify which code is omitted from the model | Choose which class sources enter analysis |
| Risk if misused | Missing dependencies from important classes | Omitting a source set or classpath that needs verification |

In most projects following standard conventions, start with `of(BookstoreApplication.class)`. Only add a predicate or import option when there is a clear scoping requirement and a test confirming critical modules are still detected.

## 7. Expanding Root Packages with `@Modulithic`

Suppose the main application resides in `com.acme.bookstore`, while operational reporting sits in **another root**, `com.acme.backoffice`:

```text
src/main/java/
└── com/acme/
    ├── bookstore/
    │   ├── BookstoreApplication.java
    │   ├── catalog/
    │   ├── orders/
    │   └── payments/
    └── backoffice/
        └── reporting/
            └── RevenueReporting.java
```

With plain `of(BookstoreApplication.class)`, `com.acme.backoffice` lies outside the initial root package. You can declare an additional root:

```java
// src/main/java/com/acme/bookstore/BookstoreApplication.java
package com.acme.bookstore;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(
        systemName = "Bookstore",
        additionalPackages = "com.acme.backoffice"
)
@SpringBootApplication
public class BookstoreApplication {
}
```

With this metadata, Spring Modulith performs module discovery under the additional root as well. With default detection and classes present on the classpath, `reporting` becomes an application module discovered from `com.acme.backoffice.reporting`.

```mermaid
flowchart TB
    A["BookstoreApplication<br/>@Modulithic(additionalPackages=...)"] --> R1["Root: com.acme.bookstore"]
    A --> R2["Root: com.acme.backoffice"]
    R1 --> C["catalog"]
    R1 --> O["orders"]
    R1 --> P["payments"]
    R2 --> B["reporting"]
```

Two points to remember:

1. `additionalPackages` adds **roots to scan**; it does not mean all of `com.acme.backoffice` automatically becomes a single module.
2. Initializing by **class** `ApplicationModules.of(BookstoreApplication.class)` lets Spring Modulith read `@Modulithic` metadata. Initializing by **string** `ApplicationModules.of("com.acme.bookstore")` has no class metadata to learn about `additionalPackages`.

**Distinguish model scope from Spring Boot bean scanning scope:** `additionalPackages` adjusts how Spring Modulith detects modules; it does not guarantee Spring Boot finds and instantiates beans in `com.acme.backoffice`. If the `reporting` module has beans that need to run in practice, configure appropriate component scanning or imports in the application and verify them with `@ApplicationModuleTest` or integration tests.

### Checking Roots and Additional Modules

```java
ApplicationModules modules =
        ApplicationModules.of(BookstoreApplication.class);

modules.getRootPackages().stream()
        .map(root -> root.getName())
        .sorted()
        .forEach(System.out::println);

modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

Expected results include two roots `com.acme.bookstore` and `com.acme.backoffice`; the module list includes business areas from both regions. This example requires Spring Modulith **1.4+** if using `getRootPackages()`; declaring `@Modulithic(additionalPackages = ...)` is a separate configuration mechanism.

Beyond `additionalPackages`, `@Modulithic` has:

- `systemName`: system name used in generated docs/diagrams.
- `sharedModules`: modules treated as shared in module testing contexts.

`systemName` **does not change the module list**, and `sharedModules` relates to bootstrap scope when using `@ApplicationModuleTest`; do not confuse them with root scanning.

## 8. Changing the Module Detection Rule: `explicitly-annotated`

By default, Spring Modulith recognizes direct sub-packages of the root as modules. Another option is to **only recognize packages explicitly annotated** with `@ApplicationModule` or a supported annotation mechanism.

Setting:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

With that configuration, add `package-info.java` to the business packages that should become modules:

```java
// src/main/java/com/acme/bookstore/orders/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.bookstore.orders;
```

```java
// src/main/java/com/acme/bookstore/catalog/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.bookstore.catalog;
```

If `payments` lacks the corresponding annotation, it **is no longer automatically treated as a module merely for being a direct sub-package**. Do not assume all classes in `payments` are still protected by `verify()`.

### Distinguishing Detection Changes from Root Changes

| Mechanism | What Changes? | Question to Verify |
| --- | --- | --- |
| `@Modulithic(additionalPackages = ...)` | Which root package regions are analyzed | Are all business regions scanned? |
| `spring.modulith.detection-strategy=explicitly-annotated` | How **packages are chosen as modules** within roots | Do mandatory packages already have annotations? |
| `ignored` predicate in `of(...)` | Which types/packages are **excluded from analysis** | Was important code accidentally excluded? |
| `ImportOption` | Which class files enter the analyzer | Were the right source sets imported? |

**Common mistake example:** Enable `explicitly-annotated` and annotate only `orders`. A `verify()` test can pass even though `catalog` or `payments` does not appear as an expected module. Add inventory assertions so the quality gate catches this mismatch immediately.

## 9. Building a Custom `ApplicationModuleDetectionStrategy`

When a project has a convention more specialized than sub-package or annotation detection, Spring Modulith lets you implement `ApplicationModuleDetectionStrategy` yourself.

For example, the team has three packages selected as module boundaries: `catalog`, `orders`, and `payments`. Adjacent technical packages must not automatically be chosen as modules:

```java
// src/test/java/com/acme/architecture/BusinessModulesOnly.java
package com.acme.architecture;

import java.util.Set;
import java.util.stream.Stream;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModulesOnly
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_NAMES =
            Set.of("catalog", "orders", "payments");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(
            JavaPackage rootPackage) {

        return rootPackage.getDirectSubPackages().stream()
                .filter(candidate ->
                        MODULE_NAMES.contains(candidate.getLocalName()));
    }
}
```

Register the strategy via test configuration:

```properties
# src/test/resources/application.properties
spring.modulith.detection-strategy=com.acme.architecture.BusinessModulesOnly
```

The `getModuleBasePackages(JavaPackage rootPackage)` method receives the root identified by Spring Modulith and returns a **`Stream<JavaPackage>`** containing packages to treat as modules. Here, `JavaPackage.getDirectSubPackages()` returns a collection; `.stream()` and `.filter(...)` select the exact three expected packages.

Only use a custom strategy if architectural rules truly require it. An overly arbitrary selection rule can cause new business packages **not to be detected**, causing `verify()` tests to miss code that needs protection.

If the strategy serves only architecture testing and documentation generation, you can keep the implementation and config in test sources. If **runtime** Spring Modulith components also need this model (for example, module initialization or actuator/observability), place the implementation, config, and `spring-modulith-core` dependency in the appropriate production scope.

### How to Choose Between the Two Strategies

- Use `explicitly-annotated` when each module can be naturally marked at its package and reviewed easily.
- Use a custom `ApplicationModuleDetectionStrategy` when boundaries are defined by an existing convention and modifying every package is inconvenient.

In both cases, **checking the inventory is always necessary**: the correctness of the configuration depends on the set of modules actually recognized.

## 10. Writing Tests to Lock Down Scope and Catch Invalid Dependencies

Put expectations about mandatory modules into a JUnit test. The example below assumes the initial **three-module** structure and that the team decided to exclude the `generated` area:

```java
// src/test/java/com/acme/bookstore/ModuleBoundaryContractTests.java
package com.acme.bookstore;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;

import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryContractTests {

    @Test
    void intendedModulesAreDetected() {
        ApplicationModules modules = ApplicationModules.of(
                BookstoreApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.acme.bookstore.generated..")
        );

        Set<String> ids = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog", "orders", "payments"), ids);

        assertTrue(modules.getModuleByName("orders").isPresent());
    }

    @Test
    void moduleDependenciesRespectBoundaries() {
        ApplicationModules.of(
                BookstoreApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.acme.bookstore.generated..")
        ).verify();
    }
}
```

For projects using `@Modulithic(additionalPackages = ...)` or another module selection strategy, **update the expected set to match the agreed design**. The example above fits only the three given root modules.

The first and second tests complement each other:

| Test | What Does It Protect? | If This Test Is Omitted |
| --- | --- | --- |
| Identifier set assertion | The model must contain **the exact designated modules** | A package could be skipped unnoticed |
| `verify()` | Cyclic dependencies, unauthorized internal access, `allowedDependencies` restrictions | The module count is right, yet code can still have invalid dependencies |

If the system regularly adds valid new modules, you can use `ids.containsAll(requiredModules)` to lock down only mandatory modules. If the module list is a strict architectural contract, comparing the entire set also catches unexpected modules.

## 11. Diagnosing Unexpected Custom Models

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `of(String)` misses modules in additional roots | `@Modulithic` metadata is on the application class | Use `of(Application.class)` or provide appropriate initialization configuration |
| Unexpected `generated` module appears | Technical package sits directly under the default root | Confirm responsibility, adjust package, or intentionally exclude it |
| `generated.internal` still appears | Predicate matches only `generated` without sub-packages | Use an expression ending with `..` to exclude the entire branch |
| Enabling `explicitly-annotated` loses many modules | Module packages lack `@ApplicationModule` | Add annotations or revert strategy |
| `getRootPackages()` fails to compile | Spring Modulith is older than 1.4 | Check version-specific Javadoc or read scope from config |
| Model misses classes in another source set | Class import policy or test classpath excludes them | Verify `ImportOption`, build, and classpath |
| `verify()` passes despite missed architecture | Scan scope, predicate, or detection strategy is too narrow | Add inventory assertions and adjust the model |
| Custom detection works in tests but not at runtime | Implementation/config exists only in test sources | If runtime needs the model, move them to the appropriate production scope |

### Diagnostic Workflow

1. Print the model source `getSource()`, and print roots via `getRootPackages()` if supported by your version.
2. Print `getIdentifier()` in ascending order; compare against expected modules.
3. Check `getModuleByName`, `getModuleForPackage`, or `getModuleByType` for missing components.
4. Inspect the `of(...)` overload, `ignored` condition, `ImportOption`, `@Modulithic` metadata, and `detection-strategy`.
5. Once the model has the right scope, run `verify()` and necessary runtime tests.

## 12. Integrating Verification into CI and Distinguishing Test Layers

Once Spring Modulith and JUnit 5 are configured, place `ModuleBoundaryContractTests` in `src/test/java` and run it via the project's build tool.

With Gradle:

```bash
./gradlew test
```

With Maven:

```bash
./mvnw test
```

In CI, both the **inventory test** and **`verify()` test** should be mandatory steps. When intentionally changing initialization, update the expected module set at the same time; when a module is accidentally excluded, the pipeline should fail so the team can review.

`ApplicationModules.of(...)` analyzes **static** structure and does not start databases, brokers, or a Spring application context. Runtime questions belong to other test layers:

| Tool | Verification Scope |
| --- | --- |
| `ApplicationModules.of(...)` + inventory assertions | Do roots, exclusions, and detection strategy produce the right model? |
| `ApplicationModules.verify()` | Do detected modules comply with boundary rules? |
| `@ApplicationModuleTest` | Are beans and behavior in a module-scoped Spring test context correct? |
| Event, database, and integration tests | Do event publishing/consumption, transactions, and external systems work properly? |

Specifically, `@Modulithic(sharedModules = ...)` relates to the bootstrap scope of `@ApplicationModuleTest`, whereas `additionalPackages` affects the root model. They are two configuration mechanisms with different purposes.

## 13. Hands-On Exercise

**Context:** The Bookstore application has `catalog`, `orders`, `payments`, and a technical package `generated`. The team wants to verify business boundaries accurately and later bring `reporting` from `com.acme.backoffice` into the model.

**Tasks:**

1. Create the package tree from section 2 and `BookstoreApplication` in `com.acme.bookstore`.
2. Use `ApplicationModules.of(BookstoreApplication.class)` to print all detected modules; observe whether `generated` appears.
3. Use `JavaClass.Predicates.resideInAPackage("com.acme.bookstore.generated..")` to exclude the `generated` branch; reprint the inventory and explain what was excluded.
4. Try `of("com.acme.bookstore")` and compare the results before adding `@Modulithic`.
5. Add `@Modulithic(additionalPackages = "com.acme.backoffice")` along with `backoffice.reporting`; compare `of(Class)` with `of(String)` and inspect roots if supported by your version.
6. On a separate practice branch, enable `spring.modulith.detection-strategy=explicitly-annotated`, annotating only `catalog` and `orders` with `@ApplicationModule`; record why `payments` is no longer detected.
7. Build `ModuleBoundaryContractTests` asserting the expected module set and calling `verify()`. For each configuration style, update assertions to match the goal and observe the test when a module is missing.
8. If any business area uses events or a database, add `@ApplicationModuleTest` and appropriate integration tests, avoiding the mistake of inferring runtime correctness from a passing `verify()`.

**Completion Criteria:** You can explain the difference between changing roots, changing the detection strategy, exclusion predicates, and `ImportOption`; select the right `of(...)` overload; and maintain tests protecting both **model scope** and **dependency rules**.

## 14. Self-Check Questions

1. When should you use `ApplicationModules.of(BookstoreApplication.class)` instead of `ApplicationModules.of("com.acme.bookstore")`?
2. How does `JavaClass.Predicates.resideInAPackage("com.acme.bookstore.generated")` differ from the expression ending in `..`?
3. Why can excluding a package from the model make `verify()` pass without proving the whole architecture is valid?
4. What does `@Modulithic(additionalPackages = ...)` expand? Does it automatically turn an additional root package into a single module?
5. Does `spring.modulith.detection-strategy=explicitly-annotated` change root packages or module selection rules?
6. What are the benefits and risks of a custom `ApplicationModuleDetectionStrategy`?
7. Why should you verify the set of module identifiers before running `verify()`?
8. Which tests should you choose to catch issues with `@ApplicationModuleTest`, events, or databases after static architecture passes verification?

## Summary

**Customizing `ApplicationModules` initialization determines which architectural scope enters verification.** Use `of(Class)` when metadata on the application class is needed; use `of(String)` for a specific root package; add `DescribedPredicate` or `ImportOption` when there is a reason to restrict analyzed classes. `@Modulithic(additionalPackages = ...)` expands roots, while `spring.modulith.detection-strategy` or `ApplicationModuleDetectionStrategy` decides which packages become modules. Always check the actual module list, then combine assertions and `verify()` in CI. For runtime behavior, continue using `@ApplicationModuleTest` along with event, database, and integration tests.

### References

- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Fundamentals and Customizing Module Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith — JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
