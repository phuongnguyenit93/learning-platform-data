# Detecting Direct Package Dependencies in Spring Modulith

## 1. What Is a Direct Package Dependency?

Suppose a Spring Boot application has modules `ordering`, `catalog`, and `payment`. Each module is organized under its own package. When a class in `ordering` uses a type declared in `catalog`'s package, the source code forms a **direct dependency** from `ordering` to `catalog`.

Example:

```java
package com.example.shop.ordering;

import com.example.shop.catalog.ProductLookup;

public class PlaceOrder {
    private final ProductLookup products;

    public PlaceOrder(ProductLookup products) {
        this.products = products;
    }
}
```

Because `PlaceOrder` belongs to the `ordering` module and `ProductLookup` belongs to the `catalog` module, the relationship is represented as a directed edge:

```mermaid
flowchart LR
    A["ordering.PlaceOrder"] --> B["catalog.ProductLookup"]
    A2["Module ordering"] --> B2["Module catalog"]
```

This relationship is not necessarily an error: it is valid if the `ordering` module is allowed to use the `ProductLookup` API, and the overall module graph does not violate other rules. **`ApplicationModules.verify()` checks detected dependency relationships against application module boundaries**, helping prevent accidental calls to internal code, disallowed dependencies, and dependency cycles. This is a key part of the `SPRING_MODULITH_VERIFICATION_TESTING` module: verifying architectural boundaries, then combining `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent regressions.

After this lesson, you will know how to:

- Identify the module owning a type based on its package.
- Distinguish an **actual type reference** from an unused `import` statement.
- Trace the cause of a direct dependency causing an error when running `ApplicationModules.verify()`.
- Fix boundary-crossing relationships through a public API or named interface, then protect them with architecture tests.

## 2. How Does Spring Modulith Determine Package Boundaries?

With the default detection strategy, direct subpackages of the application's root package are application modules. For example:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       ├── JpaProductRepository.java
│       └── JpaProductLookup.java
├── ordering
│   ├── PlaceOrder.java
│   └── internal
│       └── OrderRepository.java
└── payment
    ├── PaymentFacade.java
    └── internal
        └── PaymentEntity.java
```

In this case, `catalog`, `ordering`, and `payment` are application modules. Types declared directly in the module's root package, such as `com.example.shop.catalog.ProductLookup`, belong to the module's **default API**. Packages nested inside a module, such as `catalog.internal`, are treated as **internal by default**. A Java class with the `public` modifier is not automatically exposed to other modules at the Spring Modulith level.

| Java type | Owning module | Role under default conventions |
| --- | --- | --- |
| `catalog.ProductLookup` | `catalog` | Public API of the module |
| `catalog.internal.JpaProductRepository` | `catalog` | Internal implementation |
| `ordering.PlaceOrder` | `ordering` | Public API of the module |
| `ordering.internal.OrderRepository` | `ordering` | Internal implementation |
| `payment.PaymentFacade` | `payment` | Public API of the module |

This boundary **can be customized** when a project changes its module detection strategy or publishes additional `@NamedInterface` packages. Therefore, do not rely on the word `internal` as a rigid naming rule: what matters is whether the type sits in the **module root package** or an **unpublished subpackage**.

## 3. What Are Dependencies Detected From?

### 3.1. Analyzing Compiled Type Relationships

Spring Modulith uses an architecture analysis mechanism based on Java types and relationships between them, powered by a foundation such as ArchUnit. When a type belonging to module A statically references a type belonging to module B, the system can record a dependency A → B.

Typical examples of type references include:

| Reference location in Java code | Example from `ordering` to `catalog` | Meaning |
| --- | --- | --- |
| Field type | `private ProductLookup products;` | The class owning the field knows a type from another module. |
| Constructor parameter | `PlaceOrder(ProductLookup products)` | Dependency injection relationships are also type-level dependencies. |
| Method parameter or return type | `void check(ProductLookup products)` | The method contract is bound to another module. |
| Instantiating or calling members of another type | `new ProductId(...)` | Bytecode reflects usage of the target type. |
| Extending or implementing an interface | `implements CatalogListener` | Inheritance creates coupling at the type level. |
| Annotations, generics, and related expressions | `List<ProductLookup>` | Can create a dependency relationship when the target type appears in the information collected by the analyzer. |

**Do not equate `import` with a dependency.** In Java, `import` provides syntactic support for referencing type names in source code; it is not a runtime call. An unused redundant `import` typically leaves no corresponding type reference in bytecode and is not, by itself, sufficient to conclude a dependency edge exists. Conversely, code using a fully qualified name such as `com.example.shop.catalog.ProductLookup` without an `import` statement can still create a dependency.

A simple example:

```java
package com.example.shop.ordering;

import com.example.shop.catalog.ProductLookup;
import com.example.shop.payment.PaymentFacade; // unused import

public class PlaceOrder {
    private final ProductLookup products;

    public PlaceOrder(ProductLookup products) {
        this.products = products;
    }
}
```

The relationship to verify in this example is `ordering → catalog` because the field and constructor use `ProductLookup`. One should not claim `ordering → payment` merely because `import PaymentFacade` is present without referencing the type anywhere.

### 3.2. From Class-Level Dependencies to Module-Level Dependencies

The reasoning flow can be understood in four steps:

1. **Identify application modules** under the application's root package.
2. **Determine the owning module** of each analyzed type based on the package containing that type.
3. **Collect static dependencies** between types and map them to source → target module pairs.
4. **Verify architectural rules** against those inter-module relationships; if violated, `verify()` reports an error.

```mermaid
flowchart TD
    S["Bytecode of application classes"] --> T["Relationships between Java types"]
    T --> P["Map types to packages and application modules"]
    P --> D["Dependency edges between modules"]
    D --> V{"Violates module rules?"}
    V -->|Yes| F["verify() fails"]
    V -->|No| O["Relationship passes this check"]
```

This is an **explanatory model**, not a specification of the library's mandatory internal execution order.

## 4. Hands-On Example: A Direct Dependency Entering an Internal Package

Consider `catalog` having a repository inside `internal`:

```java
// com/example/shop/catalog/internal/JpaProductRepository.java
package com.example.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaProductRepository
        extends JpaRepository<ProductEntity, Long> {
}
```

`ProductEntity` is an entity managed by `catalog` and lives in the corresponding internal package. If the `ordering` module injects the repository directly:

```java
// com/example/shop/ordering/PlaceOrder.java
package com.example.shop.ordering;

import com.example.shop.catalog.internal.JpaProductRepository;

public class PlaceOrder {
    private final JpaProductRepository products;

    public PlaceOrder(JpaProductRepository products) {
        this.products = products;
    }
}
```

During analysis, the verifier sees:

- **Source type**: `com.example.shop.ordering.PlaceOrder`.
- **Target type**: `com.example.shop.catalog.internal.JpaProductRepository`.
- **Source module**: `ordering`.
- **Target module**: `catalog`.
- **Problem**: the `ordering` module uses a type in an **unpublished** subpackage of the `catalog` module.

This is an **internal API access** violation. Java may permit referencing the repository because the interface is declared `public`, yet Spring Modulith's encapsulation rule still forbids other modules from depending directly on an internal package.

### Fixing with a Public Contract

Place a stable interface in the `catalog` root package:

```java
// com/example/shop/catalog/ProductLookup.java
package com.example.shop.catalog;

public interface ProductLookup {
    boolean existsById(Long productId);
}
```

Implement that interface inside `catalog.internal`:

```java
// com/example/shop/catalog/internal/JpaProductLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.ProductLookup;
import org.springframework.stereotype.Service;

@Service
class JpaProductLookup implements ProductLookup {
    private final JpaProductRepository repository;

    JpaProductLookup(JpaProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean existsById(Long productId) {
        return repository.existsById(productId);
    }
}
```

In `ordering`, use the public interface:

```java
// com/example/shop/ordering/PlaceOrder.java
package com.example.shop.ordering;

import com.example.shop.catalog.ProductLookup;

public class PlaceOrder {
    private final ProductLookup products;

    public PlaceOrder(ProductLookup products) {
        this.products = products;
    }
}
```

Now the direct relationship `ordering → catalog` still **exists**, but it points to `catalog`'s **published API**. That is a better design fix than moving `JpaProductRepository` to the root package so every module can access it.

## 5. Direct Dependencies vs. Indirect Dependencies

Suppose `ordering.PlaceOrder` uses `catalog.ProductLookup`, and `catalog.internal.JpaProductLookup` uses `inventory.StockGateway`:

```mermaid
flowchart LR
    O["ordering"] --> C["catalog"]
    C --> I["inventory"]
```

The graph has direct edges `ordering → catalog` and `catalog → inventory`. **Do not automatically conclude there is a direct edge `ordering → inventory`** just because a two-hop path exists. Even if `PlaceOrder` triggers business logic that leads `catalog` to use `inventory` at runtime, that does not turn it into a direct Java type reference between `ordering` and `inventory`.

However, verifying the **entire graph** can still uncover issues involving multiple edges, such as a cycle `ordering → catalog → inventory → ordering`. Therefore, when reading an error, determine:

- Which **direct edge** is created by which class?
- Is there a **multi-hop path** leading to a dependency cycle?
- Does the violation belong to the **internal access** rule, **allowed modules list**, or **acyclicity** rule?

These three questions help pinpoint the right place to fix, avoiding confusing a single-edge error with a graph-wide error.

## 6. Combining Package Rules with `allowedDependencies`

Referencing another module's public API is a necessary condition, but a project may specify which modules are allowed to depend on which others. For example, in `ordering/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "catalog")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

With this declaration, `ordering` is permitted to have a direct dependency on the `catalog` module via its public API. If `PlaceOrder` adds a field of type `payment.PaymentFacade`, Spring Modulith can detect the `ordering → payment` edge outside the `allowedDependencies` list.

| Type reference from `ordering` | Direct edge | Expected outcome |
| --- | --- | --- |
| `catalog.ProductLookup` | `ordering → catalog` | Allowed by the list and default API, provided no other violation occurs. |
| `catalog.internal.JpaProductRepository` | `ordering → catalog` | Invalid because it uses an internal type, even though the `catalog` module is allowed as a dependency. |
| `payment.PaymentFacade` | `ordering → payment` | Invalid because `payment` is outside the allowed list. |
| `ordering.internal.OrderRepository` | Dependency within `ordering` | Does not create an **inter-module** dependency edge in this example. |

The two rules are independent in meaning:

- **API exposure rule**: **which types** does the target module allow other modules to use?
- **`allowedDependencies` rule**: **which modules/interfaces** is the source module allowed to use?

Being allowed to depend on `catalog` does not unlock all subpackages of `catalog`. Conversely, a `public` class in `payment` cannot bypass `ordering`'s `allowedDependencies` restriction on its own.

### When an API Must Reside in a Subpackage: `@NamedInterface`

If `catalog` needs to expose contracts at `catalog.api`, a named interface can be declared:

```java
// com/example/shop/catalog/api/package-info.java
@NamedInterface("api")
package com.example.shop.catalog.api;

import org.springframework.modulith.NamedInterface;
```

Then the consuming module can declare a specific restriction, for example:

```java
@ApplicationModule(allowedDependencies = "catalog::api")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

`catalog::api` means the **named interface `api` of module `catalog`**, not an arbitrary package string. `@NamedInterface` itself publishes an API region in a subpackage; `allowedDependencies` determines which API region the source module may use. When both the default API and a named interface of the same module are needed, the list of allowed interfaces must be designed and declared accordingly, rather than assuming a named interface represents the entire module.

## 7. Writing a Test to Detect and Block Invalid Dependencies

Add an architecture test in `src/test/java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void modulesDoNotDependOnInternalPackages() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
    }
}
```

When the test runs:

1. `ApplicationModules.of(ShopApplication.class)` builds the application module model from the application.
2. `verify()` checks architectural rules such as no dependency cycles, no use of internal APIs of other modules, and not exceeding `allowedDependencies`.
3. If violations exist, the test fails and reports information to help identify the offending relationship.

This test typically **does not need to start the Spring application context or connect to a database**, because it verifies static architectural relationships. The name `modulesDoNotDependOnInternalPackages` highlights the scenario being studied, though `verify()` actually checks **many other rules** as well, not limited to internal packages.

Run the test using your project's build tool:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

If the project configures CI to run tests on pull requests, this failure makes the test job fail. Configure the job as a **required check** on the protected branch to prevent merging when invalid dependencies are introduced.

## 8. How to Narrow Down Issues When `verify()` Fails

When a violation occurs, do not fix it by immediately changing `allowedDependencies`. Check step by step:

1. **Which package/module does the source class belong to?** For example: `ordering.PlaceOrder` belongs to `ordering`.
2. **Which package/module does the target class belong to?** For example: `catalog.internal.JpaProductRepository` belongs to `catalog`.
3. **Where does the relationship appear in the code?** Field, constructor, method signature, implements/extends, or a type-usage expression?
4. **Does the target type belong to a published API?** Root package or named interface?
5. **Is the source module allowed to depend on the target?** Check `@ApplicationModule(allowedDependencies = ...)`.
6. **Does this change create an inter-module cycle?** Inspect the remaining edges in the graph.

For example, when the report points to the `JpaProductRepository` field in `PlaceOrder`, fix it by injecting `ProductLookup`. Then re-run the architecture test and related behavioral tests. There is no need to make the repository public or open `catalog.internal` to the whole application.

If the dependency is created in a DTO class or in a public method signature, changing the internal implementation without changing the signature may still fail to resolve the violation. Fix the **direct reference point** and the contract at the module boundary.

## 9. Limitations to Understand Clearly

`ApplicationModules.verify()` evaluates **static dependencies that the analyzer can detect**, so there are cases requiring additional tests and rules:

| Scenario | Visible via static dependencies? | Additional verification step |
| --- | --- | --- |
| Constructor declares `catalog.ProductLookup` | Yes, explicit type reference | Business tests for `PlaceOrder`. |
| Module A calls module B through a Java interface | Yes, if the interface belongs to B | Behavioral tests for the interface and implementation. |
| Calling an HTTP endpoint of another module/service via a URL string | Not necessarily a Java type edge to the target module | HTTP tests, contract tests, integration tests. |
| Communicating via events over a broker | May show a reference to the event type, but does not verify send/receive flow | Event and asynchronous processing tests. |
| Two modules directly querying the same database table | Data ownership is not automatically inferred from the type graph | Persistence tests, transaction tests, and table ownership conventions. |
| Loading types via reflection using string names | No guarantee of detecting the relationship to the target type | Runtime tests and design reviews. |

Therefore, **passing `verify()` does not mean the application works properly in every scenario**. With Spring Modulith, combine:

- `ApplicationModules.verify()` to preserve module structure.
- `@ApplicationModuleTest` to confirm behavior and beans within a module's scope.
- Event tests to verify event publishing and consumption scenarios.
- Database and integration tests to verify queries, transactions, mappings, and external systems.
- CI requiring tests to pass before merging to prevent both architectural and business regressions.

## 10. Practice Exercise: Identifying Dependency Edges

Suppose `ordering` declares `allowedDependencies = "catalog"`, while `catalog` exposes `ProductLookup` in its root package but keeps `ProductEntity` in `catalog.internal`.

Consider the following changes in `ordering.PlaceOrder`:

**A.** Add `private ProductLookup lookup;`.

**B.** Add `private com.example.shop.catalog.internal.ProductEntity entity;`.

**C.** Add `private PaymentFacade payment;`, where `PaymentFacade` belongs to the `payment` root package.

**D.** Add only `import com.example.shop.payment.PaymentFacade;` without using this type anywhere.

**E.** `catalog.ProductLookup` uses `inventory.StockReader` in `catalog`'s implementation, while `ordering` only references `ProductLookup`.

Answers and explanations:

| Case | Direct relationship from `ordering` | Assessment |
| --- | --- | --- |
| A | `ordering → catalog` | Valid through the public API and allowed list, provided there are no other violations. |
| B | `ordering → catalog` | Violates API boundaries because it references `catalog.internal`. |
| C | `ordering → payment` | Violates `allowedDependencies`. |
| D | No edge determined solely from an unused `import` | Requires an actual type reference detected by the analyzer. |
| E | `ordering → catalog` | Do not automatically conclude `ordering → inventory`; `catalog`'s dependencies must be verified for its corresponding source module. |

**Takeaway:** To detect direct package dependencies, trace from **source type → target type → owning package/module → published interface → allowed dependency rules**. `ApplicationModules.verify()` turns that check into a repeatable architectural test in JUnit and CI. This verification complements `@ApplicationModuleTest` and event, database, and integration tests to both protect module boundaries and ensure application behavior.
