# Identifying Packages That Belong to No Module

## Learning Objectives

After this lesson, you will be able to:

1. Use `ApplicationModules.getModuleForPackage(String)` to determine whether a Java package is assigned to any application module.
2. Accurately explain `Optional.empty()` results and distinguish **unassigned packages** from **packages outside the analysis scope**.
3. Recognize that the application root package and classes placed directly in it belong to no application module under default detection.
4. Combine `getModuleByType(...)`, `getRootPackages()`, and ArchUnit to inspect types/packages without a module owner.
5. Write JUnit tests to govern intentional exceptions and integrate architectural scope checks into CI alongside `ApplicationModules.verify()`.

This lesson belongs to the **ApplicationModules** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track. Boundary verification is only meaningful when we know which components are assigned to modules and which components **lie outside the expected module model**. A package without an owning module can be completely normal, or it can reflect a wrong scan entry point, an accidental exclusion, or code not yet organized along business boundaries.

## 1. What Does "Belongs to No Module" Mean?

`ApplicationModules` represents the application modules that Spring Modulith detects from source code and configuration. A Java package **belongs to a module** if the current model assigns that package to the boundary of an `ApplicationModule`.

Example with the default structure:

```text
com.acme.store                     <- application root package
├── StoreApplication.java          <- placed directly in root package
├── orders/                         <- application module orders
│   ├── OrderManagement.java
│   └── internal/
│       └── OrderService.java       <- still belongs to orders
├── inventory/                      <- application module inventory
│   ├── InventoryManagement.java
│   └── internal/
│       └── StockService.java       <- still belongs to inventory
└── payments/                       <- application module payments
    └── PaymentManagement.java
```

With the default detection mechanism, **direct sub-packages** of `com.acme.store` are recognized as application modules. The root package `com.acme.store` is the starting point for discovery and **does not default to a fourth module**.

| Package | Expected Result | Reason |
| --- | --- | --- |
| `com.acme.store.orders` | `orders` | Base package of the module |
| `com.acme.store.orders.internal` | `orders` | Sub-package inside the `orders` module |
| `com.acme.store.inventory.internal` | `inventory` | Sub-package inside the `inventory` module |
| `com.acme.store` | No module | Application root package, under default detection |
| `org.vendor.payment` | No module | Outside the modeled root package |

**Important:** `orders.internal` **is not an "unowned" package**. It already belongs to `orders`, even though types inside it are internal details that other modules are generally not permitted to use. "Having an owning module" and "being exposed as an API" are **two different questions**.

## 2. Preparing the `ApplicationModules` Model

The main application class is placed in the root package:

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

In the architecture test, build the model from the application class:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PackageOwnershipTests {

    @Test
    void inspectPackageOwnership() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        System.out.println(modules.getModuleForPackage(
                "com.acme.store.orders"));
    }
}
```

`ApplicationModules.of(StoreApplication.class)` analyzes the model based on the input class's package and metadata. It **does not start a Spring Boot context** and needs no database just to read module boundaries; this test does not require `@SpringBootTest`.

Before concluding that a package has no module, verify that `StoreApplication` is genuinely in **the root package you intend to analyze**. If you mistakenly pick a class in `com.acme.store.orders.internal`, the model scope may exclude sibling modules.

## 3. Core API: `getModuleForPackage(String)`

Method signature:

```java
Optional<ApplicationModule> getModuleForPackage(String name)
```

Here `name` is the **fully qualified Java package name** (such as `com.acme.store.orders.internal`), not a file path `src/main/java/...`, a module name `orders`, or a class name `OrderService`.

The method returns `Optional<ApplicationModule>`:

- **`Optional.of(module)`**: the model identified a module containing the queried package.
- **`Optional.empty()`**: no module containing that package was found **within the current model**.

Example:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

var orders = modules.getModuleForPackage(
        "com.acme.store.orders");
var ordersInternal = modules.getModuleForPackage(
        "com.acme.store.orders.internal");
var applicationRoot = modules.getModuleForPackage(
        "com.acme.store");
var external = modules.getModuleForPackage(
        "org.vendor.payment");

System.out.println(orders.map(m -> m.getIdentifier().toString()));
System.out.println(ordersInternal.map(m -> m.getIdentifier().toString()));
System.out.println(applicationRoot.isEmpty());
System.out.println(external.isEmpty());
```

In this lesson's default structure, the expected output is:

```text
Optional[orders]
Optional[orders]
true
true
```

**Do not interpret `Optional.empty()` as "the Java package does not exist".** It only states that the module model found no module owning the queried package. The package might have classes directly in the root, sit outside the scan scope, be excluded from analysis, or contain no types on the current classpath.

### Using `ifPresentOrElse` for Clear Reporting

```java
String packageName = "com.acme.store.orders.internal";

modules.getModuleForPackage(packageName)
        .ifPresentOrElse(
                module -> System.out.printf(
                        "%s belongs to %s%n",
                        packageName, module.getIdentifier()),
                () -> System.out.printf(
                        "%s has no owner in this model%n",
                        packageName)
        );
```

This presentation is helpful when investigating multiple packages that may have wrong boundaries.

## 4. Looking Up Multiple Packages at Once

To generate a quick report for an intentional list:

```java
package com.acme.store;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PackageOwnershipReportTests {

    @Test
    void printOwnershipForKnownPackages() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        List<String> candidates = List.of(
                "com.acme.store",
                "com.acme.store.orders",
                "com.acme.store.orders.internal",
                "com.acme.store.inventory.internal",
                "org.vendor.payment"
        );

        candidates.stream().sorted().forEach(packageName -> {
            String owner = modules.getModuleForPackage(packageName)
                    .map(module -> module.getIdentifier().toString())
                    .orElse("<no module>");

            System.out.printf("%-42s -> %s%n", packageName, owner);
        });
    }
}
```

Illustrative output:

```text
com.acme.store                             -> <no module>
com.acme.store.inventory.internal          -> inventory
com.acme.store.orders                      -> orders
com.acme.store.orders.internal             -> orders
org.vendor.payment                         -> <no module>
```

Sorting the list before printing keeps output stable across runs. The input list consists of **names to check**; it does not mean Spring Modulith provides an API to list every Java package present on the classpath.

## 5. Distinguishing Three Important Scenarios

```mermaid
flowchart TD
    P["Package to check"] --> Q{"getModuleForPackage(...)"}
    Q -->|"Has module"| A["Assigned to a module<br/>Check API if needed"]
    Q -->|"Optional.empty"| R{"Where is the package?"}
    R -->|"At root package"| B["May be bootstrap class<br/>intentionally outside modules"]
    R -->|"Outside roots"| C["Outside model scope<br/>or external dependency"]
    R -->|"Within another root scope"| D["Check exclusions,<br/>classpath, and detection strategy"]
```

### Scenario A — Root Package Containing the Bootstrap Class

`com.acme.store.StoreApplication` sits directly in `com.acme.store` to define the root package for Spring Boot and Spring Modulith. Under the default structure, `com.acme.store` is not an application module; an empty `getModuleForPackage("com.acme.store")` can be **by design**.

Note: do not move `StoreApplication` down into `orders` just so every package belongs to a module; doing so can break the scan scope and place bootstrap code inside an inappropriate business module.

### Scenario B — Package Outside the Analyzed Roots

For example, `org.vendor.payment` or `com.acme.legacy` lies outside `com.acme.store`. If you only create `ApplicationModules.of(StoreApplication.class)`, those packages **do not automatically become modules**. Having a library on the classpath does not mean Spring Modulith manages it as an application module of the system.

If a business area owned by the development team genuinely needs verification, consider moving the package into the managed region or configuring additional roots according to your Spring Modulith version's capabilities. Do not assume source code is "safe" merely because it lies outside `verify()`'s scope.

### Scenario C — Package Appears to Belong to the App, Yet No Module Is Found

One reason can be **exclusion rules**. Spring Modulith lets you construct the model with a predicate to ignore specific types/packages:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules filtered = ApplicationModules.of(
        StoreApplication.class,
        JavaClass.Predicates.resideInAPackage(
                "com.acme.store.generated..")
);
```

Here `generated..` is an example ArchUnit expression covering the `generated` package and its sub-packages. If a group of types has been excluded from the model, do not expect `getModuleForPackage(...)` to map them as in an unfiltered scan. Review **the applied predicate**, classpath contents, and module detection configuration.

Additionally, a project may customize the module detection strategy, use nested modules, or use open modules. Therefore, do not label a package "unowned" purely based on package depth when the project uses advanced configuration.

## 6. Checking by Java Type with `getModuleByType(...)`

When you know a specific class, looking up by class is often more accurate than guessing package names:

```java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class TypeOwnershipTests {

    @Test
    void applicationClassIsNotAModuleMemberByDefault() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        assertTrue(modules.getModuleByType(
                StoreApplication.class).isEmpty());
    }
}
```

This is an example of **a specific Java type placed in the root package**. The expected `Optional.empty()` result relies on the illustrative application's default module detection.

For an internal class:

```java
// Assume OrderService is public in this example so the test can reference it.
var owner = modules.getModuleByType(
        com.acme.store.orders.internal.OrderService.class);

System.out.println(owner.map(module ->
        module.getIdentifier().toString())); // Optional[orders]
```

In a real project, `OrderService` is usually package-private. You can then check using `getModuleByType(String)` with the fully qualified name instead of widening class visibility just for tests:

```java
var owner = modules.getModuleByType(
        "com.acme.store.orders.internal.OrderService");
```

`getModuleByType(...)` answers "**which module does this type belong to?**", whereas `getModuleForPackage(...)` answers "**which module is this package mapped to?**". The two queries are related but differ in level of granularity.

## 7. Identifying Packages That Actually Exist on the Classpath

`ApplicationModules.getModuleForPackage(...)` is a lookup by **a single name**. To find *all packages containing Java code that have no owning module*, you need an input list of packages from compiled classes.

You can use **ArchUnit** (the class analysis library used by Spring Modulith) to scan the project's classes:

```java
package com.acme.store;

import java.util.Set;
import java.util.TreeSet;

import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class UnassignedPackageScanTests {

    @Test
    void printPackagesWithoutModuleOwner() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        JavaClasses imported = new ClassFileImporter()
                .withImportOption(
                        ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages("com.acme.store");

        Set<String> packageNames = new TreeSet<>();

        for (JavaClass type : imported) {
            packageNames.add(type.getPackageName());
        }

        packageNames.stream()
                .filter(packageName -> modules
                        .getModuleForPackage(packageName).isEmpty())
                .forEach(System.out::println);
    }
}
```

With a minimal application having only `StoreApplication` in the root package and all other types inside the three modules, the expected output is:

```text
com.acme.store
```

This snippet performs two independent tasks:

1. ArchUnit collects package names of **classes actually imported from the classpath** belonging to `com.acme.store`.
2. Spring Modulith checks each name with `getModuleForPackage(...)`; packages with no module found are listed for review.

Note the scan's limitations:

- Empty directories, packages with uncompiled sources only, or classes outside `importPackages("com.acme.store")` will not be included in the list.
- If Spring Modulith and ArchUnit use **different import or exclusion rules**, a package may be flagged differently than expected. Use compatible scan scopes when building a quality gate.
- The list above includes cases where classes are **intentionally placed in the root**; flagging errors requires a clear policy on permitted exceptions.
- On applications with multiple roots, scan each appropriate root rather than assuming only `com.acme.store`.

**Do not use `getModuleForPackage` as a tool to confirm a package exists on disk.** It only reflects package ownership in the constructed model.

## 8. Classifying "Within Root" vs. "Outside Root"

Since **Spring Modulith 1.4**, `ApplicationModules.getRootPackages()` provides the list of root packages used by the model:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

modules.getRootPackages().stream()
        .map(root -> root.getName())
        .sorted()
        .forEach(System.out::println);
```

In the default example, the root name is typically `com.acme.store`. Do not equate a root with an `ApplicationModule`: the root defines **the application region being analyzed**; modules are the functional units recognized inside that region.

When checking a list of candidate packages, you can classify by root name:

```java
package com.acme.store;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PackageScopeReportTests {

    @Test
    void distinguishRootFromExternalPackages() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        List<String> candidates = List.of(
                "com.acme.store",
                "com.acme.store.orders.internal",
                "org.vendor.payment"
        );

        for (String name : candidates) {
            var owner = modules.getModuleForPackage(name);

            boolean withinKnownRoot = modules.getRootPackages()
                    .stream()
                    .anyMatch(root -> name.equals(root.getName())
                            || name.startsWith(root.getName() + "."));

            String classification = owner.isPresent()
                    ? "BELONGS_TO_MODULE"
                    : withinKnownRoot
                            ? "WITHIN_ROOT_BUT_NO_MODULE"
                            : "OUTSIDE_ROOT";

            System.out.printf("%s: %s%n", name, classification);
        }
    }
}
```

Illustrative output:

```text
com.acme.store: WITHIN_ROOT_BUT_NO_MODULE
com.acme.store.orders.internal: BELONGS_TO_MODULE
org.vendor.payment: OUTSIDE_ROOT
```

The comparison `name.startsWith(root.getName() + ".")` uses the dot as a **segment boundary**; it avoids mistaking `com.acme.storefront` for a sub-package of `com.acme.store`.

This is a **classification by package name**, not confirmation that the package contains existing classes. For Spring Modulith versions prior to 1.4, you can use the root package name defined in your project configuration, or check the Javadoc for the version in use.

**Do not use `withinRootPackages(String)` to replace the check above.** That API accepts **a class name** and checks whether the class sits **directly** in the root (excluding sub-packages), so it is not a general check for "whether this package falls under any root".

## 9. Writing Tests to Detect Unintended Unassigned Code

In many systems, a bootstrap class like `StoreApplication` is allowed to sit outside modules, whereas new business classes should live inside an application module with clear responsibilities.

You can enforce this policy with a test scanning all classes in the application scope:

```java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.TreeSet;

import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class UnassignedTypeContractTests {

    @Test
    void onlyBootstrappingCodeMayRemainUnassigned() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        JavaClasses classes = new ClassFileImporter()
                .withImportOption(
                        ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages("com.acme.store");

        Set<String> unassignedTypes = new TreeSet<>();

        for (JavaClass type : classes) {
            if (modules.getModuleForPackage(
                    type.getPackageName()).isEmpty()) {
                unassignedTypes.add(type.getName());
            }
        }

        assertEquals(
                Set.of("com.acme.store.StoreApplication"),
                unassignedTypes);
    }
}
```

In the minimal sample application, this test confirms that **only the bootstrap class** is permitted to have no owning module. If the team adds `com.acme.store.LegacyOrderService` directly into the root, the test fails and forces a decision on which module owns that class.

When applying this to a real system, **do not copy the allowlist verbatim** if the root also contains `package-info`, bootstrap configuration, or intentional support types. Agree on and document which exceptions are permitted; only expand the exception set after understanding each class's responsibility.

### Test Confirming a Key Package Belongs to the Expected Module

```java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class RequiredPackageOwnershipTests {

    @Test
    void criticalPackagesBelongToExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        String ordersOwner = modules
                .getModuleForPackage("com.acme.store.orders.internal")
                .orElseThrow()
                .getIdentifier()
                .toString();

        assertEquals("orders", ordersOwner);
        assertTrue(modules.getModuleForPackage(
                "com.acme.store").isEmpty());
    }
}
```

This test prevents a package change from misassigning `orders.internal` to another module, while documenting the expectation that the application's root package sits outside modules. Only add that assertion if that boundary is genuinely an architectural contract of the team.

## 10. Combining Ownership Checks with `verify()` and CI

`ApplicationModules.verify()` checks rules between **detected modules**, such as cyclic dependencies, unauthorized internal access, and declared `allowedDependencies` constraints.

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

If a business class is accidentally placed outside the module model, running `verify()` alone may not catch **a violation of the team's rule on where that class belongs**. Therefore, run both together:

| Test | Question Answered | Example Violation |
| --- | --- | --- |
| `getModuleForPackage(...)` lookup | Which module does a specific package belong to? | `orders.internal` no longer belongs to `orders` |
| Class scan + exception assertion | Are there classes outside modules that the team disallows? | `LegacyOrderService` placed directly in the root |
| `ApplicationModules.verify()` | Are dependencies between modules valid? | `orders` accesses `inventory.internal` or creates a cycle |
| `@ApplicationModuleTest` | Does a module operate properly in a Spring test context? | Module beans or wiring fail |
| Event / database / integration tests | Do runtime business flows work correctly? | Events are unhandled or transactions fail |

Place these tests in `src/test/java`, configure JUnit 5 and Spring Modulith appropriately, and run them in the CI pipeline:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

For projects with multiple source sets or code generators, ensure the ArchUnit scan and Spring Modulith model look at **the same appropriate set of classes**; avoid false positives caused by test classes or generated code appearing in only one of them.

**A class sitting outside a module is not automatically wrong.** However, if it is business logic the team wants governed by architectural rules, you must place it inside a recognized module or enforce additional checks, rather than implicitly assuming `verify()` protects every class on the classpath.

## 11. Diagnosing Common Discrepancies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `getModuleForPackage("com.acme.store")` is empty | Application root is not a module by default | Accept if it only holds bootstrap code, or set a policy checking root types |
| `orders.internal` has owner `orders` | Sub-package belongs to the parent module | Do not treat it as a separate module or an unowned package |
| Expected business package has no module | Scan point too deep, package outside scan area, exclusion, or custom detection | Check entry-point class, root package, classpath, and detection configuration |
| A package is detected as an unexpected module | Packages directly under root form modules by default | Review package placement and business boundaries |
| `getModuleByType(...)` is empty even though class exists in root | Type in root package is not assigned to a module | Decide whether it intentionally sits outside modules or should be moved |
| ArchUnit scan misses a package visible in IDE | Classes not yet compiled or `importPackages` excludes that area | Build the right source set and check the classpath |
| "Outside module" test flags unfamiliar class types | `package-info`, generated classes, or differing import rules | Inspect class names and adjust filters/exceptions with clear rationale |
| `verify()` passes despite a service in root | `verify()` does not enforce "all business code must belong to a module" | Add a contract test for classes without an owning module |

### Short Investigation Workflow

1. **Find owner:** call `getModuleForPackage(packageName)` and record the ID or `Optional.empty()`.
2. **Check scope:** check whether the package lies under the model's roots; inspect detection configuration, exclusions, and classpath.
3. **Check classes:** use `getModuleByType(...)` for a specific type or scan actual classes with ArchUnit.
4. **Compare against design:** decide whether the exception is intentional or the package must be placed inside a module.
5. **Lock in the result:** add appropriate assertions, then run `verify()` and necessary runtime tests.

## 12. Hands-On Exercise

**Context:** The sales system development team wants to ensure business code lives in `orders`, `inventory`, and `payments`, allowing only `StoreApplication` in the root package.

**Tasks:**

1. Create the package structure from section 1 and place `StoreApplication` directly in `com.acme.store`.
2. Write a test looking up `com.acme.store.orders`, `com.acme.store.orders.internal`, `com.acme.store`, and `org.vendor.payment` using `getModuleForPackage(...)`.
3. Explain why `orders.internal` is assigned to `orders` while `com.acme.store` is typically assigned to no module.
4. Scan actual classes with ArchUnit, collect the set of package names, and filter out packages for which `getModuleForPackage` returns `Optional.empty()`.
5. Use `getRootPackages()` if supported by your Spring Modulith version to distinguish package names within the root from those outside the root.
6. Add `com.acme.store.LegacyOrderService` directly in the root, run `UnassignedTypeContractTests`, read the failure, and move the class to the proper module; re-run the test.
7. Try excluding a package with a predicate on a practice branch, observe the effect on the model, then restore the configuration.
8. Add `ArchitectureVerificationTests` calling `verify()` to the CI quality gate; add `@ApplicationModuleTest` or database/event tests when runtime behavior needs protection.

**Completion Criteria:** You can explain `Optional.empty()` in terms of model scope, distinguish the root package from external packages and owned internal packages, locate unassigned classes, and write assertions that help CI catch a misplaced business class.

## 13. Self-Check Questions

1. Which module can `getModuleForPackage("com.acme.store.orders.internal")` return under the default structure? Why?
2. Why can `getModuleForPackage("com.acme.store")` return `Optional.empty()` even though this package contains `StoreApplication`?
3. Is `Optional.empty()` enough to conclude that a package does not exist in the project?
4. How do `getModuleByType(Class)` and `getModuleForPackage(String)` answer two different questions?
5. Why should `withinRootPackages(String)` not be used to classify all sub-packages within the scan region?
6. When is a package containing Java code without an owning module considered a valid exception? When should it be treated as an architectural risk?
7. Why should a test scanning for "unowned" classes be paired with `verify()`, `@ApplicationModuleTest`, and integration tests?

## Summary

To **identify packages that belong to no module**, use `ApplicationModules.of(...)` to build the model and `getModuleForPackage(packageName)` to look them up. An `Optional.empty()` result simply means **no owning module was found for that package in the current model**; you must still distinguish the application root package, packages outside the root, scan/exclusion scope, and uncompiled types. When searching in bulk, collect the package list from the classpath via ArchUnit and compare against the model; turn permitted exceptions into JUnit assertions. Combine package ownership checks with `verify()` in CI and `@ApplicationModuleTest`, event, and database tests to protect both **architectural structure** and **integration behavior**.

### References

- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Fundamentals: Application Modules, Package Exclusions](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
