# Violations When Accessing Internal Packages in Spring Modulith

## 1. Scenario: Java Code Compiles and Runs but Breaks Module Boundaries

Suppose a sales application is split into **application modules**: `catalog` manages products, `ordering` handles orders, and `payment` handles payments. A developer working on `ordering` wants to check whether a product exists and directly injects `catalog.internal.ProductJpaRepository` into `OrderService`. The Java code compiles, Spring injects the bean successfully, and business tests might still pass. However, `ordering` now knows too much about how `catalog` stores its data.

That is an **internal package access violation**: a type belonging to one module directly depends on a type located in an implementation part that another module **has not exposed**. Spring Modulith can detect that violation when running `ApplicationModules.verify()`.

This lesson belongs to the **ApplicationModules.verify** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The goal is to build skills in verifying architectural boundaries and dependency rules between modules, while coordinating module testing with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

- Explain why Java's `public` does not mean **public API of an application module**.
- Pinpoint the specific reference from a type in a source module to an internal package of a target module.
- Write a JUnit test calling `ApplicationModules.verify()` and interpret the cause of failure.
- Fix violations using a public business contract or a deliberately designed `@NamedInterface`.
- Distinguish architecture verification results from business, event, and persistence testing.

## 2. Which Packages Are Considered Internal?

With Spring Modulith's default module detection, direct subpackages under the application's root package form the application modules. Consider the structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   ├── api
│   │   ├── package-info.java
│   │   └── ProductPricing.java
│   └── internal
│       ├── ProductJpaRepository.java
│       ├── JpaProductLookup.java
│       └── ProductEntity.java
├── ordering
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
└── payment
    ├── PaymentFacade.java
    └── internal
        └── PaymentEntity.java
```

In this example, `catalog`, `ordering`, and `payment` are three application modules.

**Default rule to remember:** types in the **module root package** such as `com.example.shop.catalog.ProductLookup` belong to `catalog`'s default API. Types located in **subpackages** such as `catalog.internal.ProductJpaRepository` are considered internal if not published via a named interface. Custom module detection configuration or explicit module definitions can alter this classification; always check the actual structure of your project.

| Location | Classification in example | Usable from another module? |
| --- | --- | --- |
| `catalog.ProductLookup` | Default API of `catalog` | Yes, if Java visibility and dependency rules permit. |
| `catalog.internal.ProductJpaRepository` | Internal to `catalog` | Must not be used directly from `ordering` under default encapsulation rules. |
| `catalog.internal.ProductEntity` | Internal to `catalog` | Must not be exposed as a type that `ordering` directly references. |
| `catalog.api.ProductPricing` | Subpackage; can become a named interface | Usable only when this package is appropriately published. |
| `ordering.internal.OrderRepository` | Internal to `ordering` itself | Classes within `ordering` may use it under Java rules; not cross-module access. |

**Two concepts to separate:**

1. **Java visibility:** `public`, `protected`, package-private, and `private` determine where Java allows a type or member to be visible.
2. **Spring Modulith Module API:** module boundaries and named interfaces determine **which types are exposed to other application modules**.

A `public` repository placed in `catalog.internal` can still be an implementation detail of `catalog`. Conversely, a type located in the root package that is not `public` is still subject to Java access rules; Spring Modulith does not grant extra language-level visibility.

> The word `internal` in a package name only helps communicate intent. Spring Modulith's rules rely on **package location relative to the module and published APIs**, not solely on the string `internal`.

## 3. Violation Example: `ordering` Directly Depends on `catalog`'s Repository

Suppose `catalog` uses Spring Data JPA. Repository in the internal part:

```java
// com/example/shop/catalog/internal/ProductJpaRepository.java
package com.example.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, Long> {
}
```

Here `ProductEntity` is an entity belonging to `catalog`, defined in the same internal package; JPA mappings are omitted to focus on architecture verification.

On the `ordering` module side, an initial implementation looks like this:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import com.example.shop.catalog.internal.ProductJpaRepository;

public class OrderService {

    private final ProductJpaRepository products;

    public OrderService(ProductJpaRepository products) {
        this.products = products;
    }

    public boolean productExists(Long productId) {
        return products.existsById(productId);
    }
}
```

The issue is not whether `existsById()` returns the right data. The issue is that **the `ordering` module directly depends on a type in a subpackage not published by `catalog`**. From here, changing the persistence framework, replacing the repository, or altering the data schema in `catalog` can force `ordering`'s code to change.

```mermaid
flowchart LR
    O["ordering.OrderService"] -.->|"Invalid dependency"| R["catalog.internal.ProductJpaRepository"]
    R --> E["catalog.internal.ProductEntity"]
    E --> DB[("Database")]
```

Nature of the error:

| Component | Value in example |
| --- | --- |
| Source type | `com.example.shop.ordering.OrderService` |
| Source application module | `ordering` |
| Target type | `com.example.shop.catalog.internal.ProductJpaRepository` |
| Target application module | `catalog` |
| Crossed boundary | `catalog` module API: using an unpublished type |
| Related rule | Must not access internal parts of another application module |

Even with `@ApplicationModule(allowedDependencies = "catalog")` in `ordering`, the relationship above still **violates encapsulation rules**: being allowed to depend on the `catalog` module does not mean being allowed to use all of its internal classes.

## 4. Reference Forms That Can Lead to Violations

Spring Modulith uses an analysis mechanism for static dependencies between Java types (based on an architecture analysis engine such as ArchUnit). Therefore, internal package access does not only occur when you call a method. It can also appear through **type signatures** or **inheritance**.

| Reference form from `ordering` | Example | What to check |
| --- | --- | --- |
| Field | `private ProductJpaRepository repository;` | Field holds a type from another module. |
| Constructor injection | `OrderService(ProductJpaRepository repo)` | Constructor directly depends on an internal type. |
| Method parameter | `void place(ProductEntity product)` | Source API contains a target internal entity. |
| Method return type | `ProductEntity getProduct()` | Caller needs to know another module's implementation type. |
| Inheritance/implements | `implements InternalCatalogPort` | Inheritance depends on an unpublished interface. |
| Instantiation or member invocation | `new InternalPriceCalculator()` | Code directly uses the target's implementation class. |
| Generic signatures and annotations containing target types | `List<ProductEntity>` | Can create a dependency detected by the analyzer. |

**Example of a leak via a method signature:**

```java
package com.example.shop.ordering;

import com.example.shop.catalog.internal.ProductEntity;

public interface OrderReport {
    ProductEntity loadProduct(Long id);
}
```

Here, the `OrderReport` interface has not even executed any query yet, yet it already directly mentions the internal type `ProductEntity`. Even if Java allows accessing that type, the relationship between the two application modules still violates the designed boundaries.

**Do not mistake `import` for the sole proof of a dependency.** A redundant `import` line that is unused in code does not by itself prove a static dependency exists in bytecode. Conversely, writing a fully qualified type name such as `com.example.shop.catalog.internal.ProductEntity` without an `import` still creates a reference if the type is actually used.

### Case That Is Not a Cross-Module Violation

Suppose `catalog.internal.JpaProductLookup` uses `catalog.internal.ProductJpaRepository`. Both classes belong to the **same `catalog` module**: this is a valid internal relationship with respect to boundaries between application modules. `verify()` does not forbid a module from using its own implementation details just because the package is named `internal`.

Do not interpret the rule as "every reference to an `internal` package is wrong". The exact question is: **which module's class is accessing which module's internal package?**

## 5. How Does `ApplicationModules.verify()` Detect the Error?

Conceptually, detection can be understood through these steps:

1. **Identify modules** from packages and Spring Modulith configuration.
2. **Collect static type references** between classes in the application.
3. **Map source and target types** to their owning application modules.
4. If a reference **crosses a module boundary**, check whether the target type belongs to the default API or a published named interface.
5. Check additional related rules such as allowed dependencies lists and dependency cycles between modules.
6. When violations occur, `verify()` reports errors so the JUnit test fails.

```mermaid
flowchart TD
    A["Detect Java type reference"] --> B["Identify source module and target module"]
    B --> C{"Same module?"}
    C -->|"Yes"| IN["Not a cross-module internal access"]
    C -->|"No"| D{"Target type in published API?"}
    D -->|"No"| FAIL["Internal package access violation"]
    D -->|"Yes"| E["Check allowedDependencies and cycle rules"]
    E -->|"Pass"| PASS["Relationship passes architectural rules"]
    E -->|"Fail"| FAIL
```

This is a **mental diagram**, not an exact specification of Spring Modulith's internal algorithm execution order.

### Placing the `verify()` Call in JUnit

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application's module model. `modules.verify()` checks architectural violations on that model. When `OrderService` references `catalog`'s internal repository, the check can detect the invalid relationship and fail the test.

This is a **static structure** verification, so it typically does not need to start the full Spring application context or connect to a database just to run `verify()`. Compatible Spring Modulith and JUnit dependencies must be present in the project to compile and run the test.

**Illustration of error meaning**, not verbatim library output:

```text
Module boundary violation:
  Source: ordering.OrderService
  Target: catalog.internal.ProductJpaRepository
  Reason: ordering depends on an internal type of catalog
```

Actual paths, error names, and phrasing in the real output depend on the tool version. Identify the **source type**, **target type**, and **violated rule** rather than asserting against a fixed message string.

## 6. The Fix: Have the Target Module Publish a Business Contract

So that `ordering` knows whether a product exists without knowing how `catalog` stores data, place an interface in `catalog`'s root package:

```java
// com/example/shop/catalog/ProductLookup.java
package com.example.shop.catalog;

public interface ProductLookup {
    boolean existsById(Long productId);
}
```

`catalog` implements the contract itself using its internal repository:

```java
// com/example/shop/catalog/internal/JpaProductLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.ProductLookup;
import org.springframework.stereotype.Service;

@Service
class JpaProductLookup implements ProductLookup {

    private final ProductJpaRepository repository;

    JpaProductLookup(ProductJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean existsById(Long productId) {
        return repository.existsById(productId);
    }
}
```

`ordering` injects only the public interface:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import com.example.shop.catalog.ProductLookup;

public class OrderService {

    private final ProductLookup products;

    public OrderService(ProductLookup products) {
        this.products = products;
    }

    public boolean productExists(Long productId) {
        return products.existsById(productId);
    }
}
```

```mermaid
flowchart LR
    O["ordering.OrderService"] -->|"Published API"| A["catalog.ProductLookup"]
    I["catalog.internal.JpaProductLookup"] -.->|"implements"| A
    I --> R["catalog.internal.ProductJpaRepository"]
    R --> E["catalog.internal.ProductEntity"]
```

After the fix, the inter-module edge **`ordering → catalog` still exists**, but it points to the **public API** `ProductLookup` rather than `catalog`'s repository. This allows the `catalog` development team to swap implementations without forcing `ordering` to know about persistence.

**Business note:** the `existsById()` example only expresses checking whether a product exists. It does not verify stock levels, inventory reservation, concurrency, or transactions. Those business requirements need appropriate contracts and tests, and cannot be inferred from `verify()` passing.

## 7. When Is `@NamedInterface` Needed?

Sometimes inter-module contracts are placed in a subpackage, such as `catalog.api`, instead of the `catalog` root package. By default convention, subpackages are not automatically public. Spring Modulith allows deliberate publication via a **named interface**.

For example, in `catalog/api/package-info.java`:

```java
@NamedInterface("api")
package com.example.shop.catalog.api;

import org.springframework.modulith.NamedInterface;
```

And a contract in that package:

```java
// com/example/shop/catalog/api/ProductPricing.java
package com.example.shop.catalog.api;

import java.math.BigDecimal;

public interface ProductPricing {
    BigDecimal priceOf(Long productId);
}
```

Once `catalog.api` is published as a named interface, public types in that area can be used by other modules according to the applicable dependency rules. If you want `ordering` to depend only on this API region, `ordering/package-info.java` can declare:

```java
@ApplicationModule(allowedDependencies = "catalog::api")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

`catalog::api` is the **named interface `api` of the `catalog` module**. The name `api` comes from the `@NamedInterface("api")` declaration; it is not syntax pointing to every package in `catalog`. If `ordering` also needs `catalog`'s default API, the `allowedDependencies` list must reflect the interfaces/modules actually permitted.

Do not mark `catalog.internal` as a named interface just to hide repository access errors. Publishing repositories or entities as inter-module APIs creates unnecessary coupling and spreads persistence changes.

## 8. Separating Internal Package Rules from `allowedDependencies` and Cycle Rules

A relationship must be evaluated along multiple dimensions. Suppose `ordering/package-info.java` declares:

```java
@ApplicationModule(allowedDependencies = "catalog")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

The table below evaluates each individual relationship, assuming no dependency cycles arise elsewhere:

| Dependency from `ordering` | Expected result | Why |
| --- | --- | --- |
| `catalog.ProductLookup` | Valid | Type belongs to the default API of an allowed module. |
| `catalog.internal.ProductJpaRepository` | **Internal violation** | Module is allowed, yet the **target type** is unpublished. |
| `catalog.internal.ProductEntity` | **Internal violation** | Leaks a persistence type of another module. |
| `payment.PaymentFacade` | **Allowed dependencies violation** | The type may be public API, yet `payment` is outside `allowedDependencies`. |
| `ordering.internal.OrderRepository` | Not a cross-module violation | Relationship lies within `ordering` itself. |

Thus:

- **API/encapsulation rule** asks: "Is the target type exposed by the target module?"
- **`allowedDependencies`** asks: "Is the source module allowed to depend on the target module or named interface?"
- **Acyclicity rule** asks: "Does the overall inter-module dependency graph form a cycle?"

A relationship pointing to a public type and listed in `allowedDependencies` can still contribute to a cycle, such as `ordering → catalog → ordering`. `verify()` is used to verify the entire structure, not just a single field line.

## 9. A Subtle Error: Internal Types Slipping Into API Signatures

Suppose `catalog` writes an interface in its root package yet uses an internal entity in the return type:

```java
// Design with risk of implementation leak
package com.example.shop.catalog;

import com.example.shop.catalog.internal.ProductEntity;

public interface ProductCatalog {
    ProductEntity getById(Long id);
}
```

Even though `ProductCatalog` is the default API, its signature ties the contract to `ProductEntity`. When `ordering` uses `ProductEntity` directly, the `ordering` module creates a reference to an internal type of `catalog`; architecture verification can detect the corresponding violation.

**Precise distinction:** `catalog`'s own code mentioning `catalog.internal.ProductEntity` in a signature is not by itself a **cross-module access** error. One should not claim `verify()` always fails the instant this interface is created. Still, such a signature is a design-level **API leak**, because consuming modules risk depending on `catalog`'s entity.

Improve it by using a simple, public data type not tied to persistence:

```java
// com/example/shop/catalog/ProductSummary.java
package com.example.shop.catalog;

public record ProductSummary(Long id, String name, boolean active) {
}
```

```java
// com/example/shop/catalog/ProductCatalog.java
package com.example.shop.catalog;

public interface ProductCatalog {
    ProductSummary getById(Long id);
}
```

The implementation inside `catalog.internal` is responsible for converting from `ProductEntity` to `ProductSummary`. This approach keeps the contract unbound to the JPA model and easy to test independently.

## 10. When `verify()` Fails, How to Trace and Fix It?

A concise workflow for developers or reviewers:

1. **Identify the offending edge:** which module does the source type belong to; which module does the target type belong to?
2. **Locate the reference site:** field, constructor, method signature, generic, inheritance, or object instantiation site?
3. **Identify the source of the leak:** is an internal repository/entity/adapter being used directly by another module?
4. **Check against the actual API:** does the target type belong to the root package or a published named interface?
5. **Fix at the boundary:** move the business need to a public interface/DTO; keep the implementation in the owning module.
6. **Re-run architecture and business tests:** confirm both that violations are gone and functionality remains intact.

For example, if the output points to `OrderService`'s constructor having a `ProductJpaRepository` parameter, switch the contract to `ProductLookup` and add the corresponding implementation in `catalog`. Then re-run `ModuleArchitectureTests` and test the order placement flow.

Avoid three fixes that undermine verification's purpose:

- Moving all repositories/entities out to the root package so they become default API.
- Mechanically adding `allowedDependencies` to "allow everything" when the real issue is internal access.
- Publishing the entire `internal` package with `@NamedInterface` just to make the test pass.

It is better to identify the **business capability** that the caller needs and publish only that contract.

## 11. Limitations of `verify()` and Tests to Combine With

`verify()` primarily checks **static dependencies detected by the analyzer**. Therefore, it does not automatically verify whether all runtime interactions behave properly.

| Scenario | How does `verify()` help? | Additional verification needed |
| --- | --- | --- |
| `ordering` injects `catalog.internal.ProductJpaRepository` | Detects static reference crossing module boundary | Test the order flow after fixing the API. |
| `ordering` uses only `catalog.ProductLookup` | Can confirm valid architectural relationship | Test lookup results and missing-product cases. |
| `ProductLookup` uses a buggy JPA query | Does not evaluate query correctness | Repository and database integration tests. |
| Module publishes an event but listener does not handle it | Does not prove the event flow works properly | Event/scenario tests per Spring Modulith. |
| Two modules manipulate the same table via SQL or config | No guarantee of detecting table-ownership violations | Data architecture conventions and integration tests. |
| Calling services via HTTP, broker, or reflection by string name | No guarantee of inferring a Java type edge to target | Contract/integration tests and design reviews. |

**`@ApplicationModuleTest`** tests how an application module behaves with an appropriate Spring context; event tests confirm publishing/consuming; database tests confirm mappings, transactions, and repositories; integration tests confirm interactions with other components. These testing layers complement boundary protection via `verify()`.

A project that **passes architecture verification can still have business bugs**, and a project with all passing integration tests can still violate internal package boundaries. Both perspectives are necessary.

## 12. Putting Internal Package Checks into a CI Quality Gate

Place `ModuleArchitectureTests` in `src/test/java` to run alongside the test suite:

```bash
# If the project uses Maven Wrapper
./mvnw test

# If the project uses Gradle Wrapper
./gradlew test
```

Configure the job containing the architecture test as a **required check** for pull requests. When a new change introduces `catalog.internal.ProductJpaRepository` into `ordering`, `verify()` causes the JUnit test to fail, the test command exits with an error, and the CI job fails.

```mermaid
flowchart LR
    PR["Pull request"] --> TEST["CI: run tests"]
    TEST --> V["ApplicationModules.verify()"]
    V -->|"Internal API violation"| BLOCK["Block merge"]
    V -->|"Pass"| NEXT["Module, event, DB, integration tests"]
    NEXT -->|"Pass"| READY["Eligible to merge"]
    NEXT -->|"Fail"| BLOCK
```

Because running architecture verification usually requires neither a Spring context nor a database, the `verify()` test can run frequently and provide fast feedback. However, CI **actually blocking merges** requires configuring the check as required; merely writing the test without running it in the pipeline or requiring it to pass is not enough.

## 13. Self-Check Exercises

Suppose `ordering` declares `allowedDependencies = "catalog"`, `catalog` has default API `ProductLookup`, and repository `catalog.internal.ProductJpaRepository` is unpublished.

**Exercise 1.** `OrderService` uses `ProductLookup`, and `JpaProductLookup` in `catalog.internal` uses `ProductJpaRepository`. Is there a cross-module internal package violation?

**Answer:** None in the described edges. `ordering` uses `catalog`'s API; the implementation accesses the repository **within the same module** `catalog`.

**Exercise 2.** `OrderService` directly injects `ProductJpaRepository` with a `public` Java interface. Why is it still invalid?

**Answer:** `public` does not override application module API rules. The target type is in an unpublished subpackage, so the cross-module dependency violates encapsulation.

**Exercise 3.** If `ordering` depends on `payment.PaymentFacade` (a type in the `payment` root package), is this an internal package violation?

**Answer:** Not necessarily. `PaymentFacade` is the default API of `payment` in the example; the error is `ordering` exceeding `allowedDependencies = "catalog"`. Classify the rule accurately so you fix the right root cause.

**Exercise 4.** `catalog` switches its implementation from JPA to an external system API. Which design impacts `ordering` less?

**Answer:** `ordering` depending only on `catalog.ProductLookup`. The `catalog` module can swap its internal adapter without changing callers, as long as the business contract stays intact.

**Exercise 5.** Does `verify()` passing prove that product data reads and order transactions are always correct?

**Answer:** No. Module, repository, transaction, event, and integration tests are needed depending on the scenario.

**Takeaway:** An **internal package access violation** occurs when a type in one application module references an unpublished implementation part of another module. `ApplicationModules.verify()` helps detect those static dependencies; the sustainable fix is to keep repositories/entities/adapters inside the owning module and publish stable business contracts. Combine boundary verification with `@ApplicationModuleTest`, event testing, data testing, integration testing, and CI to prevent both invalid dependencies and behavioral regressions.
