# Purpose of `ApplicationModules.verify()` in Spring Modulith

## 1. Why Verify Module Boundaries?

In a large Spring Boot application, organizing source code into packages such as `ordering`, `catalog`, and `payment` only expresses **design intent**. If a class in `ordering` directly calls an internal repository of `catalog`, or if two modules reference each other, the system can still compile and run. However, the modules have become tightly coupled: changes to how `catalog` stores data can break `ordering`, and independent testing and development become increasingly difficult.

**`ApplicationModules.verify()` is Spring Modulith's architecture verification check** designed to detect dependencies that violate declared module boundaries. You can place this check in a JUnit test to catch errors right when developers run tests or when CI checks a pull request.

Lesson objectives:

- Understand that `verify()` checks the **structure and dependency relationships** between application modules to protect modularity.
- Know how to write a test using `ApplicationModules` and interpret the meaning of a verification failure.
- Distinguish architecture verification from behavioral testing using `@ApplicationModuleTest`, event testing, database testing, and integration testing.
- Know how to turn architecture verification into a **quality gate** in CI to prevent invalid dependencies and regressions.

## 2. What Does `ApplicationModules` Represent?

Spring Modulith identifies **application modules** from the application's package structure (by default, the direct subpackages of the root package; alternative detection strategies can be configured). The `ApplicationModules` object is a model of the discovered modules and the dependency relationships between them.

Example application structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java              # Public API of the catalog module
│   └── internal
│       └── JpaProductRepository.java    # Internal implementation
├── ordering
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
└── payment
    └── PaymentService.java
```

With the default conventions, `catalog`, `ordering`, and `payment` are three application modules. Types located directly in a module's root package, such as `com.example.shop.catalog.ProductLookup`, belong to the interface that other modules may use. Types in subpackages such as `catalog.internal` are considered **internal**, even when the Java class has the `public` modifier. When you need to expose an API located in a subpackage, you can declare a **named interface** with `@NamedInterface` instead of exposing all internals by default.

Example of intended boundaries:

```mermaid
flowchart LR
    Ordering[ordering] -->|Uses ProductLookup| CatalogAPI["catalog: public API"]
    CatalogAPI --> CatalogInternal["catalog.internal: implementation"]
    Ordering -.->|Must not access directly| CatalogInternal
```

Solid arrows indicate valid relationships as designed. Dashed arrows indicate boundary-crossing access that needs to be detected.

## 3. Calling `verify()` in a Test

Create a test in the application's test sources using Spring Modulith and JUnit Jupiter:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesArchitecture() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model based on the application whose root class is `ShopApplication`. Calling `verify()` checks the architectural rules against that model. If a violation is detected, the check throws an error and JUnit marks the test as **failed**; if no violations are found, the test is marked as **passed**.

This is a dependency check at the source/bytecode structure level. **There is no need to start the full Spring application context or connect to a database** just to run this verification. The project needs to declare the Spring Modulith dependencies compatible with its Spring Boot version and have a test framework to run JUnit.

## 4. Which Rules Does `verify()` Enforce?

| Rule | Example violation | What it protects |
| --- | --- | --- |
| **No dependency cycles between modules** | `ordering → payment → ordering` | Maintains a clear dependency direction and prevents modules from having to change together. |
| **Access only the exposed API of other modules** | `ordering` references `catalog.internal.JpaProductRepository` | Hides implementation details, allowing the owning module to change its internals freely. |
| **Comply with declared dependency restrictions** | `ordering` is only allowed to depend on `catalog`, yet references `payment` | Forces the codebase to follow the agreed-upon architecture. |

In addition to the foundational checks above, additional architectural rules may be applied when a project integrates corresponding tools such as jMolecules or ArchUnit. Therefore, the exact set of rules also depends on the configuration and library versions in use.

### 4.1. Detecting Dependency Cycles

Suppose `ordering.OrderService` uses `payment.PaymentService`, while `payment.PaymentService` also uses a type belonging to the `ordering` module. This creates a cycle `ordering → payment → ordering`. Even though the code compiles, dependency cycles blur responsibilities and hinder the ability to extract or test modules independently. `verify()` detects cycles at the **application module** level.

Resolution should start from business responsibilities: move a shared contract to the appropriate module, invert the dependency via an interface, or communicate through events if appropriate for the business flow. Do not move classes arbitrarily just to make the test turn green.

### 4.2. Blocking References to Internal Details

**Invalid** example in the `ordering` module:

```java
package com.example.shop.ordering;

import com.example.shop.catalog.internal.JpaProductRepository;

class OrderService {
    private final JpaProductRepository products;

    OrderService(JpaProductRepository products) {
        this.products = products;
    }
}
```

The `JpaProductRepository` class belongs to an internal package of `catalog`; being `public` at the Java level does not automatically make it an application module API. The proper fix is for `catalog` to provide a public contract at the module boundary:

```java
// com.example.shop.catalog.ProductLookup
package com.example.shop.catalog;

public interface ProductLookup {
    boolean existsById(Long productId);
}
```

```java
// com.example.shop.ordering.OrderService
package com.example.shop.ordering;

import com.example.shop.catalog.ProductLookup;

class OrderService {
    private final ProductLookup products;

    OrderService(ProductLookup products) {
        this.products = products;
    }
}
```

The implementation of `ProductLookup` can reside in `catalog.internal`. The `ordering` module only needs to know the stable contract, without depending on `catalog`'s storage structure.

### 4.3. Enforcing Allowed Dependencies

If you want `ordering` to only have direct dependencies on `catalog`, declare it in `ordering/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "catalog")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

Once this restriction is declared, a direct reference from `ordering` to `payment` will be considered invalid when `verify()` runs. **Not declaring `allowedDependencies` does not mean forbidding all dependencies**; if you want strict restrictions, you must explicitly declare the set of allowed modules.

`allowedDependencies` controls **which target modules are allowed as dependencies**, while the public API rule controls **which parts of the target module may be accessed**. Being allowed to depend on `catalog` still does not allow `ordering` to call `catalog.internal`.

When designing APIs in subpackages, `@NamedInterface` allows intentionally publishing a portion of that package; dependency configuration can reference a named interface using the form `module::interface`. Only expose the contracts needed by consuming modules.

## 5. Interpreting Results and Fixing Violations

A workflow for handling a failed test:

1. **Identify the source module and target module** named in the violation report, along with the offending class or dependency relationship.
2. **Compare against the design**: is the error a dependency cycle, an internal package access, or usage of a module outside `allowedDependencies`?
3. **Fix at the boundary**: use a public API, reallocate responsibilities, or adjust the communication direction between modules when aligned with business requirements.
4. **Re-run the architecture test** and related behavioral tests to ensure the change remains functionally correct.

For example: if before the fix `OrderService` directly injected `JpaProductRepository`, and after the fix it injects `ProductLookup`, the architecture test will no longer fail with an **internal access** error for that relationship. However, business tests still need to confirm that `ProductLookup` returns the correct result when querying actual products.

Avoid "fixing" by moving all internal classes to the root package to make them public, or unconditionally expanding `allowedDependencies`: doing so may make the test pass, but it weakens architectural boundaries.

## 6. How Does `verify()` Differ from Other Types of Testing?

`verify()` answers the question **"does the codebase comply with the designed module architecture?"**. It does not answer the question **"does the business logic work correctly at runtime?"**.

| Check | Core question | Commonly used tools |
| --- | --- | --- |
| Static architecture | Are there dependency cycles, internal accesses, or disallowed dependencies? | `ApplicationModules.of(...).verify()` in JUnit |
| Single-module behavior | Do the beans and logic inside a module behave correctly? | `@ApplicationModuleTest`, unit tests |
| Events | Are events published, handled, and carrying the right data? | `@ApplicationModuleTest`, event testing / `Scenario` mechanisms as appropriate |
| Database and integration | Do transactions, mappings, repositories, messages, and external services coordinate properly? | Integration tests, Testcontainers, tests with related systems |
| Preventing regressions on main branch | Do new changes break verified architectural rules or behavior? | CI running the test suite and requiring a passing status |

Keep in mind: an application can **pass `verify()` yet still have business bugs**, such as events not being sent, listeners handling them incorrectly, transaction rollbacks, or failing database queries. Conversely, all integration tests can pass while one module directly depends on another module's internal package. The two layers of testing complement each other.

`verify()` primarily relies on static dependencies recognized by the analysis tool. Dependencies created dynamically via reflection, string-based class names, HTTP, message brokers, or direct access to the same database tables do not necessarily appear as Java type relationships between modules; appropriate design conventions and integration tests are needed to govern them.

## 7. Integrating Architecture Verification into CI

Place `ModularityTests` in the standard test suite (`src/test/java`). Then the standard test command will also run the module boundary check:

```bash
# Maven project with Maven Wrapper
./mvnw test

# Or Gradle project with Gradle Wrapper
./gradlew test
```

Example of minimal steps for a quality gate:

```mermaid
flowchart LR
    PR["Pull request"] --> Build["CI: build and test"]
    Build --> Verify["ModularityTests: verify()"]
    Verify -->|Pass| OtherTests["Unit / module / integration tests"]
    Verify -->|Fail| Block["Block merge"]
    OtherTests -->|Pass| Ready["Eligible to merge"]
    OtherTests -->|Fail| Block
```

In a real pipeline, tests may run together in one pass or be split into multiple jobs. The important thing is that **the job containing the architecture test must run on every relevant change and be configured as a required check** before merging. If `verify()` detects a boundary-violating reference, JUnit fails, the test command exits with an error code, and CI blocks that change from entering the protected branch.

Keep the `verify()` test short, clearly named, and run frequently; it is generally cheaper than tests requiring context startup or a database. For changes that alter public APIs or dependency directions, also run `@ApplicationModuleTest` and relevant integration tests.

## 8. Self-Check Scenario

Suppose the `ordering` module declares `allowedDependencies = "catalog"`. A developer adds two dependencies:

- `OrderService` calls `catalog.ProductLookup` in the root package of `catalog`.
- `OrderService` injects `payment.PaymentService` to trigger payment.

The first dependency complies with the public boundary and the allowed modules list. The second dependency violates `allowedDependencies`, even though `PaymentService` is part of `payment`'s public API. `verify()` helps detect undeclared architectural changes. The development team should decide on the intended communication direction between `ordering` and `payment`, rather than automatically relaxing all restrictions.

**Takeaway:** `ApplicationModules.verify()` is a test-executable architectural guardrail: it detects dependency cycles, access to unpublished APIs, and violations of dependency restrictions between application modules. Combine this guardrail with `@ApplicationModuleTest`, event/database/integration testing, and required CI checks to both protect the structure and preserve the behavior of a Spring Modulith application.
