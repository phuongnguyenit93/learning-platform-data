# Detecting Tests That Access Internal Packages

An application module can keep sub-packages such as `internal`, `persistence`, or `infrastructure` as implementation details. Spring Modulith checks that code in other modules does not reference types in those packages. However, the default check only analyzes production code. If a test in the `inventory` module directly imports `orders.internal.OrderRepository`, a standard `ApplicationModules.of(ShopApplication.class).verify()` call will not see the relationship created by the test.

To detect this kind of dependency, you need to construct the module model with an `ImportOption` that allows importing both production classes and test classes, and then call `verify()` on the model that includes test sources. This ensures that a test crossing module boundaries also produces an architectural violation and can fail the architecture test.

## 1. Why does default verification not see test-only dependencies?

The common invocation:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.verify();
```

is designed to check production structure. Spring Modulith uses an import option that excludes test classes according to standard build directory conventions for Maven, Gradle, and IntelliJ. Consequently, references appearing only in `src/test/java` are omitted from the default dependency model.

This leads to two different outcomes:

| Reference type | Default verification |
|---|---|
| `OrderManagement` in `inventory` production code imports `orders.internal.OrderRepository` | Detected and reported as a violation |
| `InventoryTests` in `inventory` test source imports `orders.internal.OrderRepository` | Not detected when using default `ApplicationModules.of(ShopApplication.class)` |

The reason for separating these two cases is that test sources are intentionally excluded from the production model. However, if the goal is to enforce boundaries in tests as well, the architecture test must explicitly request importing test classes.

## 2. Using `ImportOption` to include test classes in the module model

Since Spring Modulith 1.2, `ApplicationModules.of(...)` provides an overload accepting `com.tngtech.archunit.core.importer.ImportOption`. You can pass `ImportOption.Predefined.DO_NOT_INCLUDE_ARCHIVES` to import classes located in the project's output directories, including both production classes and test classes, while excluding JAR and JRT archives.

```java
import com.tngtech.archunit.core.importer.ImportOption;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        ImportOption.Predefined.DO_NOT_INCLUDE_ARCHIVES);

modules.verify();
```

Unlike the default factory, this overload uses the supplied import option to decide which class locations are analyzed. `DO_NOT_INCLUDE_ARCHIVES` does not exclude the test output directory, so test classes can participate in the module model alongside production classes.

Place this check inside a JUnit architecture test:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesProductionAndTestCodeRespectModuleBoundaries() {
        ApplicationModules.of(
                ShopApplication.class,
                ImportOption.Predefined.DO_NOT_INCLUDE_ARCHIVES)
                .verify();
    }
}
```

Once test classes are imported, the dependency graph includes references declared in tests. If a test in one module uses an internal type from another module, `verify()` can catch that relationship as an API access violation.

## 3. Placing tests in the package of their owning module

Spring Modulith determines the source module based on a class's package. Therefore, a test must live in the package of the module it tests so dependencies are attributed to the proper source module.

Example Maven layout:

```text
src/main/java
└── com/acme/shop
    ├── ShopApplication.java
    ├── orders
    │   ├── OrderManagement.java
    │   └── internal
    │       └── OrderRepository.java
    └── inventory
        └── InventoryManagement.java

src/test/java
└── com/acme/shop
    ├── ModuleArchitectureTests.java
    └── inventory
        └── InventoryTests.java
```

`InventoryTests` belongs to package `com.acme.shop.inventory`, so Spring Modulith treats its references as dependencies originating from the `inventory` module. The architecture test in the root package only serves to trigger verification.

With Gradle, the corresponding structure typically resides in `src/main/java` and `src/test/java`; compiled outputs are in `build/classes/java/main` and `build/classes/java/test`. Maven usually uses `target/classes` and `target/test-classes`. ArchUnit recognizes these standard test directories when applying the default import option, whereas `DO_NOT_INCLUDE_ARCHIVES` allows importing both sets of class locations.

## 4. Example of a test accidentally accessing an internal package

Suppose the `orders` module has an internal repository:

```java
// src/main/java/com/acme/shop/orders/internal/OrderRepository.java
package com.acme.shop.orders.internal;

public interface OrderRepository {

    String findInternalRecord(String orderNumber);
}
```

The type may need to be `public` so components inside the `orders` module in other packages can use it. Even so, `orders.internal` remains an internal implementation detail of the `orders` module.

A test in the `inventory` module directly references this type:

```java
// src/test/java/com/acme/shop/inventory/InventoryTests.java
package com.acme.shop.inventory;

import com.acme.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;

class InventoryTests {

    @Test
    void readsOrderInternals() {
        OrderRepository repository = obtainRepository();
        // The test depends on orders's implementation details.
    }

    private OrderRepository obtainRepository() {
        throw new UnsupportedOperationException("Test fixture placeholder");
    }
}
```

This is a test-only dependency: production code in `inventory` might not import anything from `orders.internal`, yet the test source still introduces that reference. When using a module model that imports test classes as well, `verify()` detects that `inventory`'s test depends on an unexposed type of `orders`.

The violation message may look like:

```text
Module 'inventory' depends on non-exposed type
'com.acme.shop.orders.internal.OrderRepository'
within module 'orders'!
```

The actual message depends on module names, types, and reference sites in your project. Read the full message to locate the test class, field, constructor, method parameter, or method body creating the dependency.

## 5. Fixing the test to use only module APIs

Tests in `inventory` should verify behavior through `orders`'s public contract. For example, if `orders` provides `OrderLookup` in its API package:

```java
// src/main/java/com/acme/shop/orders/OrderLookup.java
package com.acme.shop.orders;

import java.util.Optional;

public interface OrderLookup {

    Optional<String> findByNumber(String orderNumber);
}
```

The test can depend on that contract:

```java
package com.acme.shop.inventory;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;

import com.acme.shop.orders.OrderLookup;
import org.junit.jupiter.api.Test;

class InventoryTests {

    @Test
    void checksOrderThroughPublicContract() {
        OrderLookup orders = orderNumber -> Optional.of("ORD-100");

        assertEquals(Optional.of("ORD-100"), orders.findByNumber("ORD-100"));
    }
}
```

This example illustrates type boundaries. Real test fixture setup might use Mockito, a Spring test context, or `@ApplicationModuleTest` depending on the testing goal. The key point is that a consuming module's test only references exposed types from the providing module.

If the API lives in a named interface, the consuming module needs the corresponding `allowedDependencies` declaration, such as `orders::order-api`. Importing test classes also applies allowlist rules to dependencies originating from tests; therefore, tests must obey the same dependency policy as production code.

## 6. Distinguishing valid internal tests from boundary-crossing tests

Not every test accessing an internal package is wrong. Tests located inside the module under test itself may need to verify that module's internal implementation. Spring Modulith permits internal references within the same module; what must be caught is access from another module.

| Test source | Referenced type | Assessment |
|---|---|---|
| `orders.OrderManagementTests` | `orders.internal.OrderRepository` | Same module; may be valid when testing internal implementation |
| `inventory.InventoryTests` | `orders.internal.OrderRepository` | Different module; violates `orders`'s boundary if that package is not exposed |
| `inventory.InventoryTests` | `orders.OrderLookup` in API package | Valid if the dependency is allowed |
| `inventory.InventoryTests` | Type in named interface `orders::order-api` | Valid when the named interface is public and permitted by the allowlist |

This allows tests to still verify internal details of the owning module while preventing tests in other modules from coupling to implementations that the owning module does not commit to maintaining.

## 7. Distinguishing `ApplicationModules.verify()` from `@ApplicationModuleTest`

These two mechanisms serve different goals:

| Mechanism | Purpose |
|---|---|
| `ApplicationModules.verify()` with an import option including tests | Statically checks cross-module references in production and test sources |
| `@ApplicationModuleTest` | Starts a Spring context scoped to the module under test, plus dependencies chosen via bootstrap mode |

`@ApplicationModuleTest` does not automatically replace checking whether test sources import internal packages. That annotation focuses on Spring context scope and module integration. A test can run inside a valid module context and still reference an internal type of another module at the Java level.

When a module test needs a Spring bean from another module that is not included in the bootstrap, you can use `@MockitoBean` to substitute the dependent bean. If many tests need to expand the bootstrap to pull in numerous beans from another module, review coupling and consider an appropriate API contract or domain event.

## 8. Other rules also apply to test sources

When test classes are included in `ApplicationModules`, full verification runs over the expanded model. That means test-only dependencies can trigger several kinds of violations:

- **Internal package access:** an `inventory` module test references `orders.internal`.
- **Non-allowlisted dependency:** the `inventory` module only allows `catalog`, yet a test imports an API from `customers`.
- **Module cycle:** an `orders` test references an `inventory` API while `inventory` production code already depends on `orders`.

Those violations can indicate that a test is coupling to a module outside its scope of responsibility. Do not resolve this by making the whole module `OPEN` merely so tests can import internal types. Identify which contract the test needs to verify and use the appropriate exposed API.

One consequence to keep in mind: a module graph with test sources contains more dependency records than a production-only graph. When using the graph to generate production documentation, continue using the default import or a model containing only production classes. Use the test-inclusive model for architecture tests specifically checking test source boundaries.

## 9. Import options and test detection limits

ArchUnit provides different `ImportOption.Predefined` options:

| Import option | Scope |
|---|---|
| `DO_NOT_INCLUDE_TESTS` | Excludes test classes; suitable for production-only verification and is Spring Modulith's default behavior |
| `DO_NOT_INCLUDE_ARCHIVES` | Excludes JAR/JRT archives while keeping class locations in project directories, including production and test outputs |
| `ONLY_INCLUDE_TESTS` | Imports only test classes; unsuitable for building a complete module model on its own if production metadata is missing |

ArchUnit detects test locations using common build conventions such as Maven's `target/test-classes`, Gradle's `build/classes/.../test`, and IntelliJ's `out/test`. For custom source sets or build layouts, check actual locations and write a custom `ImportOption` if needed. Ensure the import option always returns consistent results for the same location so it does not interfere with ArchUnit's caching mechanism.

The `ApplicationModules.of(Class, ImportOption)` overload accepts a single import option. If you need to combine multiple filter conditions, create a single `ImportOption` implementation with a combined predicate rather than assuming the overload accepts a list of options.

## 10. Workflow for integrating test-source checks into CI

1. **Place tests in the proper package:** tests belonging to `inventory` reside under `com.acme.shop.inventory` in the test source set.
2. **Create a dedicated architecture test:** use `ApplicationModules.of(ShopApplication.class, ImportOption.Predefined.DO_NOT_INCLUDE_ARCHIVES)`.
3. **Run verification:** call `verify()` to check both production and test classes.
4. **Read violations:** identify the source module, target module, internal type, and test class creating the dependency.
5. **Fix the test:** switch the test to a public API/named interface, or move the test into the module owning the implementation if the goal is internal testing.
6. **Keep separate production verification if needed:** a test using the default model can continue guarding the production-only dependency graph and generating architecture documentation.
7. **Add the architecture test to CI:** ensure the test runs on every change so test-only coupling does not accumulate.

Combined CI test example:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void productionAndTestsOnlyUseExposedModuleTypes() {
        var modules = ApplicationModules.of(
                ShopApplication.class,
                ImportOption.Predefined.DO_NOT_INCLUDE_ARCHIVES);

        modules.verify();
    }
}
```

When this test fails, CI stops at the architecture test and displays `Violations`. After fixing the dependency, re-run the test to confirm that both production and test sources adhere to module boundaries.

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| `ApplicationModules.of(...).verify()` checks test code by default | The default factory excludes test classes; you need the overload taking `ImportOption` to include tests |
| `ONLY_INCLUDE_TESTS` alone builds a complete module model | This option excludes production classes and may lack required metadata; use an option keeping both main and test class locations |
| Any test anywhere is imported as belonging to the module it tests | The test's package determines the source module; place tests under the owning module's package |
| A test accessing its own module's internals is always a violation | References within the same module are allowed; watch out for dependencies crossing module boundaries |
| `@ApplicationModuleTest` checks visibility of test sources | The annotation scopes the Spring context; static verification requires `ApplicationModules.verify()` with an appropriate import option |
| `DO_NOT_INCLUDE_ARCHIVES` imports only test classes | It retains both production and test class locations in the project while excluding archives |
| Marking a module as `OPEN` is a quick fix for tests | `OPEN` widens the API surface; prefer a well-designed API or named interface |
| Adding test dependencies has no effect on the dependency graph | Once test sources are imported, test dependencies participate in verification and can introduce cycles or allowlist violations |

## 12. Checklist for detecting tests accessing internal packages

- [ ] Test class is placed in the package of its owning module.
- [ ] Determined whether the test needs internal access to its own module or is referencing another module.
- [ ] Architecture test uses the `ApplicationModules.of(Class, ImportOption)` overload.
- [ ] Import option preserves both production and test classes, e.g. `DO_NOT_INCLUDE_ARCHIVES`.
- [ ] `verify()` is called on the module model that includes test sources.
- [ ] Full `Violations` output has been read to locate the test class creating the dependency.
- [ ] Cross-module tests use only the root package or exposed named interfaces.
- [ ] `allowedDependencies` has been checked for dependencies originating from tests.
- [ ] `OPEN` is not used to mask a test depending on internal implementation details.
- [ ] Architecture test runs in CI alongside the test suite.

Default verification protects module boundaries in production code. By adding an import option to include test classes in the same module model, teams can also catch internal references that appear only in tests. This keeps tests verifying the contracts a module provides instead of accidentally locking onto another module's implementation.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit – ImportOption API](https://javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/importer/ImportOption.html)
- [ArchUnit – Core API and ClassFileImporter](https://www.archunit.org/userguide/html/000_Index.html)
- [Introducing Spring Modulith – Verifying the Modular Structure](https://spring.io/blog/2022/10/21/introducing-spring-modulith/)
