# Creating `ApplicationModules` from the Root Package

## Learning Objectives

After this lesson, you will be able to:

- Correctly identify the **root package** so that Spring Modulith detects application modules.
- Organize packages so that module boundaries are recognized as intended.
- Create an `ApplicationModules` model using `ApplicationModules.of(...)`, iterate through the module list, and run `verify()`.
- Integrate architectural verification into automated tests to detect cyclic dependencies or unauthorized access to a module's internal parts.

This is the foundational step in **Spring Modulith architecture verification**. To check dependency rules between modules, you first need to build an accurate module model from the source code structure. A model with the wrong starting point can cause tests to miss modules or merge multiple business areas into a single module.

## 1. What Is `ApplicationModules`?

`org.springframework.modulith.core.ApplicationModules` is a model describing the **application modules** that Spring Modulith detects within an application. This model is constructed by analyzing Java packages and types within the application's scope, and can then be used to:

| Need | Usage |
| --- | --- |
| Detect modules by package structure | `ApplicationModules.of(ShopApplication.class)` |
| Inspect detected modules | Iterate over `ApplicationModules` and print each module's details |
| Verify boundaries and dependencies | `modules.verify()` |
| Create a quality gate in the build/CI pipeline | Call `verify()` in a JUnit test |

Distinguish between two concepts:

- **Application root package**: the package used as the starting point for Spring Modulith to discover modules, for example `com.example.shop`.
- **Module root package**: the package representing a business module, for example `com.example.shop.orders`. Types directly inside this package typically form the module's default public API; types in sub-packages such as `orders.internal` are internal implementation details, unless explicitly exposed through a supported mechanism.

An `ApplicationModules` instance is an *architectural model*, not a running `ApplicationContext`, and it does not start a database, broker, or HTTP server on its own.

## 2. Starting from the Package Structure

Consider a sales application with the main Spring Boot class:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

A well-structured package layout:

```text
src/main/java/
└── com/example/shop/               <- application root package
    ├── ShopApplication.java
    ├── orders/                      <- orders module
    │   ├── OrderManagement.java    <- default API of orders
    │   ├── OrderPlaced.java
    │   └── internal/
    │       ├── OrderService.java
    │       └── OrderRepository.java
    ├── inventory/                   <- inventory module
    │   ├── InventoryManagement.java <- default API of inventory
    │   └── internal/
    │       └── StockRepository.java
    └── billing/                     <- billing module
        ├── BillingManagement.java  <- default API of billing
        └── internal/
            └── InvoiceRepository.java
```

With Spring Modulith's commonly used default detection strategy, **direct sub-packages** of the application package are the modules: `orders`, `inventory`, `billing`. The `orders.internal` package belongs to `orders` and does not become an independent module.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 260" role="img" aria-label="Application package diagram with three application modules">
  <rect x="10" y="10" width="760" height="240" rx="16" fill="#f8fafc" stroke="#64748b" stroke-width="2"/>
  <text x="30" y="43" font-family="Arial, sans-serif" font-size="20" font-weight="700" fill="#0f172a">com.example.shop</text>
  <text x="30" y="65" font-family="Arial, sans-serif" font-size="13" fill="#475569">ShopApplication — ApplicationModules initialization point</text>
  <g font-family="Arial, sans-serif">
    <rect x="28" y="89" width="221" height="142" rx="11" fill="#dbeafe" stroke="#2563eb"/>
    <text x="45" y="116" font-size="19" font-weight="700" fill="#1e3a8a">orders</text>
    <text x="45" y="143" font-size="14" fill="#1e40af">OrderManagement</text>
    <rect x="45" y="159" width="187" height="56" rx="7" fill="#eff6ff" stroke="#93c5fd"/>
    <text x="58" y="181" font-size="13" fill="#1e40af">internal/</text>
    <text x="58" y="201" font-size="12" fill="#334155">OrderRepository...</text>
    <rect x="279" y="89" width="221" height="142" rx="11" fill="#dcfce7" stroke="#16a34a"/>
    <text x="296" y="116" font-size="19" font-weight="700" fill="#166534">inventory</text>
    <text x="296" y="143" font-size="14" fill="#166534">InventoryManagement</text>
    <rect x="296" y="159" width="187" height="56" rx="7" fill="#f0fdf4" stroke="#86efac"/>
    <text x="309" y="181" font-size="13" fill="#166534">internal/</text>
    <text x="309" y="201" font-size="12" fill="#334155">StockRepository...</text>
    <rect x="530" y="89" width="221" height="142" rx="11" fill="#fef3c7" stroke="#d97706"/>
    <text x="547" y="116" font-size="19" font-weight="700" fill="#92400e">billing</text>
    <text x="547" y="143" font-size="14" fill="#92400e">BillingManagement</text>
    <rect x="547" y="159" width="187" height="56" rx="7" fill="#fffbeb" stroke="#fcd34d"/>
    <text x="560" y="181" font-size="13" fill="#92400e">internal/</text>
    <text x="560" y="201" font-size="12" fill="#334155">InvoiceRepository...</text>
  </g>
</svg>

**Key point:** Module names are derived from module detection rules and the package structure. If you place all of `orders`, `inventory`, and `billing` inside `com.example.shop.business`, then under the default detection configuration, `business` may be treated as **a single module**, rather than three sibling modules. Conversely, a utility package placed directly under `com.example.shop` may also be detected as a separate module. Therefore, you should design the package tree along business boundaries before running verification.

## 3. Initializing `ApplicationModules` from a Root Package Class

After adding the Spring Modulith dependencies appropriate for your project version (especially `spring-modulith-starter-test` in test scope to use the testing utilities), you can write a JUnit 5 test:

```java
// src/test/java/com/example/shop/ArchitectureVerificationTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void detectApplicationModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

Here:

1. `ShopApplication.class` resides in `com.example.shop`, so Spring Modulith uses that package as the starting point for analysis.
2. `ApplicationModules.of(...)` builds the model of modules found by the detection mechanism.
3. `forEach(...)` helps you inspect the actual detected result before enforcing constraints. The formatted output printed may vary across versions.

The test above mainly checks **model detection and inspection**; it does not yet act as an architectural quality gate until `verify()` is called.

### Why Use a Class in the Exact Root Package?

For example, if you pass a class from `com.example.shop.orders` instead of `ShopApplication.class`, the analysis scope may be narrowed to `orders`. In that case, sibling modules `inventory` and `billing` will not be included in the expected model. Selecting the wrong root package can cause `verify()` to pass simply because it only sees part of the system.

You should use the application class in the root package and place the test nearby so readers can easily identify the scope. For projects with multiple applications or multiple root packages, you must clearly define the scope to be verified and use the API/configuration supported by the Spring Modulith version you are running.

## 4. Turning the Module Model into an Architecture Test

Call `verify()` right after creating the model:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void shouldRespectModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

The `@SpringBootTest` annotation is not needed for this pure architectural test: the goal is to analyze the source code structure, not to bootstrap a Spring context to test runtime behavior.

Core architectural verifications include:

- **No cyclic dependencies between modules**: for example `orders → inventory → billing → orders`.
- **No access to another module's internal API**: for example, code in `orders` directly referencing `inventory.internal.StockRepository`.
- **Compliance with explicitly declared dependencies**, if using configuration such as `@ApplicationModule(allowedDependencies = ...)`.

When a violation is detected, `verify()` fails the test and reports details so you can trace the dependency relationship. Specific rules and messages may vary depending on the library version and which verification mechanisms are enabled.

### Example: Cross-Boundary Reference Violation

Suppose `orders` directly accesses the internal repository of `inventory`:

```java
// com.example.shop.orders.internal.OrderService
package com.example.shop.orders.internal;

import com.example.shop.inventory.internal.StockRepository;

class OrderService {
    private final StockRepository stockRepository;

    OrderService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

Even if `StockRepository` is declared `public` so Java can compile, it still resides in an internal package of the `inventory` application module. Architecture verification will detect that `orders` depends on an implementation detail that `inventory` has not exposed as a module API.

The fix is to provide a contract in the root package of the `inventory` module:

```java
// com.example.shop.inventory.InventoryManagement
package com.example.shop.inventory;

public interface InventoryManagement {
    boolean hasStock(String productCode, int quantity);
}
```

```java
// com.example.shop.orders.internal.OrderService
package com.example.shop.orders.internal;

import com.example.shop.inventory.InventoryManagement;

class OrderService {
    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    boolean canPlaceOrder(String productCode, int quantity) {
        return inventory.hasStock(productCode, quantity);
    }
}
```

The implementation of `InventoryManagement` can be placed inside `inventory.internal` and managed by Spring. Code in `orders` now only knows about `inventory`'s public contract; changing `inventory`'s repository or storage mechanism will not force `orders` to depend on implementation details.

### Example: Cyclic Dependency

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    I --> B[billing]
    B --> O
```

If static dependencies form a cycle as shown above, `modules.verify()` will report a violation. You can resolve this by reviewing each module's responsibilities, moving contracts to the appropriate owner, or using business events to reduce direct dependencies where appropriate. Simply renaming packages will not resolve a cyclic dependency in the design.

## 5. Finer-Grained Control with Dependency Rules

Beyond default boundary detection, you can explicitly declare which modules a module is allowed to depend on directly. For example, the `orders` module is allowed to depend on `inventory`:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

Then, if `orders` introduces a new dependency on `billing` that is not in the allowed list, the architectural verification step will catch it. The `allowedDependencies` list is a design constraint and should reflect actual business communication; you should not arbitrarily add every module name just to make the test pass.

Some applications also use *named interfaces* to expose designated sub-packages. That is an intentional choice: you should not assume every `public` type in every sub-package is an API that other modules can use.

## 6. Integrating Verification into CI

Place `ArchitectureVerificationTests` in `src/test/java` and let your project's JUnit test runner execute it alongside other tests. When a code change introduces an invalid dependency, the test fails, causing the build/CI test task to fail.

For example, with Gradle:

```bash
./gradlew test
```

With Maven:

```bash
./mvnw test
```

These commands are only meaningful when the project has JUnit 5, Spring Modulith, and the test runner plugin properly configured. You can run `ArchitectureVerificationTests` individually for investigation, but your CI quality gate should include this test in the mandatory test suite.

A typical verification pipeline has three layers:

| Verification Layer | Typical Tool | Question to Answer |
| --- | --- | --- |
| Static architecture | `ApplicationModules.of(...).verify()` | Do modules violate boundaries or have cyclic dependencies? |
| Module-scoped integration | `@ApplicationModuleTest` | Does a module work properly when Spring creates a context for its test scope? |
| Real integration behavior | Tests with events, database, broker, or HTTP as needed | Does the system exchange data and handle business flows properly at runtime? |

`ApplicationModules.verify()` **does not prove** that database transactions, event publishing/consumption, or external system connections behave correctly. Those aspects require separate behavioral tests.

## 7. Common Mistakes When Building the Module Model

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Only one large module is seen | Business areas are placed in sub-packages of a single top-level package | Adjust the package tree or configure module detection as needed |
| `inventory` or `billing` is missing | The starting point of `ApplicationModules.of(...)` is placed too deep | Pass a class in the root package matching the application scope |
| Unexpected module appears | A technical package is placed at the same level as business module packages | Review the package structure or module detection policy |
| Java compiles, but `verify()` fails | A module uses a `public` type from another module's internal package | Use an API in the module's root package or an explicitly exposed named interface |
| `verify()` reports a cycle | Modules statically reference each other in a loop | Realign responsibility boundaries and dependency directions |
| Architecture test passes, but runtime integration still fails | Static architecture checks do not run databases, brokers, or business flows | Add `@ApplicationModuleTest` and appropriate integration tests |

### Checklist Before Concluding Architecture Is Valid

1. `ShopApplication.class` actually resides in the root package of the scope to be verified.
2. The printed module list matches the expected business boundaries.
3. Cross-module APIs are placed on an intentional public surface; implementation details are kept inside the module.
4. `modules.verify()` runs in a mandatory CI test.
5. Specific constraints such as `allowedDependencies` are declared if the design requires strict control over dependency direction.

## 8. Hands-On Exercise

**Context:** The `com.example.shop` application has three modules: `orders`, `inventory`, and `billing`. The development team wants to prevent `orders` from calling `inventory`'s repository directly.

**Requirements:**

1. Create the package structure matching the example in section 2.
2. Write `ArchitectureVerificationTests` using `ApplicationModules.of(ShopApplication.class)`, print the module list, and call `verify()`.
3. Intentionally create a reference from `orders.internal` to `inventory.internal` (only in a test branch), run the test, and read the error.
4. Replace that reference with a public interface such as `InventoryManagement` in the `inventory` package, then re-run the test.
5. Add `allowedDependencies = "inventory"` for `orders` if appropriate for the business model, then try adding a dependency on `billing` to observe the rule being enforced.

**Expected Result:** Before fixing, the architecture test reports a boundary violation; after `orders` uses only allowed APIs and has no other violations, `verify()` completes successfully. You should be able to explain why a single import change can break module design even though the project still compiles.

## Summary

`ApplicationModules.of(ShopApplication.class)` is the cleanest entry point for Spring Modulith to build a module model from an application's root package. For verification to be valuable, you must choose the right starting package, inspect the detected module list, keep each module's API and internals distinct, and then call `verify()` in JUnit tests and CI. This is the foundation for expanding into `@ApplicationModuleTest`, event testing, and database integration tests in subsequent lessons.
