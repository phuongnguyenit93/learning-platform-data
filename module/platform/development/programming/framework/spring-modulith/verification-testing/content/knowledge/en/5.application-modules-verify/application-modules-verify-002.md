# How Are Dependency Rules Between Modules Verified?

## 1. The Problem: Valid in Java Does Not Mean Valid in Architecture

In a Spring Boot application, two classes can call each other validly according to Java, the program compiles successfully, and business tests still pass. However, that relationship can violate **application module** boundaries. For example, the `ordering` module directly injects a repository in the `catalog.internal` package: changes to `catalog`'s storage risk forcing edits in `ordering`'s code.

Spring Modulith provides `ApplicationModules` to model application modules and the relationships between them. The **`ApplicationModules.verify()`** method checks dependency rules on this model, helping detect architectural errors with a repeatable test. This is the foundation for verifying module boundaries, complementing `@ApplicationModuleTest`, event testing, database testing, integration testing, and quality gates in CI.

After this lesson, you will be able to:

- Explain how Spring Modulith determines module boundaries and detects dependencies between classes.
- Distinguish the three verification categories: **dependency cycles**, **access to unpublished APIs**, and **dependencies outside the allowed list**.
- Declare `@ApplicationModule(allowedDependencies = ...)`, publish APIs with `@NamedInterface`, and determine which relationships are valid.
- Add `verify()` into JUnit/CI, interpret results, and choose an architecturally sound fix.

## 2. From Package Structure to Dependency Graph

### 2.1. Identifying Modules and Module Interfaces

Under the default detection strategy, direct subpackages under the application's root package are application modules. Suppose the project has the following structure:

```text
com.acme.store
├── StoreApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── JpaProductRepository.java
├── ordering
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── billing
    ├── InvoiceService.java
    └── spi
        ├── package-info.java
        └── BillingPort.java
```

In this example, `catalog`, `ordering`, and `billing` are three application modules. Types located directly in the module's root package, such as `catalog.ProductCatalog`, belong to the module's **default API**. Types in subpackages such as `catalog.internal.JpaProductRepository` do not automatically become public APIs, even when declared `public` in Java.

> Note: a project can customize module detection and expose additional named interfaces. Therefore, always rely on the module structure that `ApplicationModules` actually discovers, rather than looking solely at folder names.

### 2.2. Detecting Static Dependencies Between Types

When source code contains a dependency at the Java type level—for example, a class declares a field, constructor parameter, inheritance relationship, or calls a method of a type in another module—the architecture analysis tool can detect that relationship from bytecode. For example:

```java
package com.acme.store.ordering;

import com.acme.store.catalog.ProductCatalog;

public class OrderManagement {
    private final ProductCatalog products;

    public OrderManagement(ProductCatalog products) {
        this.products = products;
    }
}
```

`OrderManagement` belongs to `ordering`; `ProductCatalog` belongs to `catalog`. Thus, the application has a dependency edge **`ordering → catalog`**. Spring Modulith evaluates this edge based on the source module, target module, and the API exposed by the target module.

Merely seeing an `import` line is not enough to conclude a violation with certainty: what matters is the **actual static dependency relationship between types**. A call over HTTP or a message broker also does not automatically create a Java dependency edge between two application modules.

### 2.3. Graphs for Architectural Reasoning

An example of a valid design with `ordering → catalog` and `ordering → billing`:

```mermaid
flowchart LR
    O["ordering"] --> C["catalog"]
    O --> B["billing"]
```

A dependency graph is an intuitive way to visualize the check: **nodes** are modules, and **directed edges** are dependencies. This is a mental model for interpretation; the actual analysis is performed through Spring Modulith's architecture verification engine, not by manually comparing `import` strings.

## 3. Three Rule Categories Checked by `verify()`

### Rule 1 — No Dependency Cycles Between Application Modules

If `ordering` depends on `billing`, while `billing` depends on `ordering`, we have a cycle:

```mermaid
flowchart LR
    O["ordering"] --> B["billing"]
    B --> O
```

A cycle can also involve three or more modules, such as `ordering → billing → catalog → ordering`. A cycle makes the dependency direction hard to control, tying modules together during changes and testing. `verify()` checks the acyclicity of **relationships between application modules**, not merely whether Java compiles.

Remediation can involve redesigning business responsibilities, moving the contract to the proper owning module, inverting the dependency with an appropriate interface, or organizing interaction via events. Choose a fix according to actual business boundaries; do not simply move classes around just to make the test turn green.

### Rule 2 — Only Use the API Exposed by the Target Module

Consider the following code in `ordering`:

```java
package com.acme.store.ordering;

import com.acme.store.catalog.internal.JpaProductRepository;

class OrderManagement {
    private final JpaProductRepository repository;

    OrderManagement(JpaProductRepository repository) {
        this.repository = repository;
    }
}
```

The `JpaProductRepository` class belongs to an **internal package** of `catalog`. This relationship violates the boundary of the `catalog` module, even though Java permits the reference when the class is `public`. Whether a class is accessible under Java visibility rules is **different** from whether the class is published as an application module API.

Fix it by having `catalog` define a public contract:

```java
// com/acme/store/catalog/ProductCatalog.java
package com.acme.store.catalog;

public interface ProductCatalog {
    boolean existsById(Long productId);
}
```

```java
// com/acme/store/ordering/OrderManagement.java
package com.acme.store.ordering;

import com.acme.store.catalog.ProductCatalog;

class OrderManagement {
    private final ProductCatalog products;

    OrderManagement(ProductCatalog products) {
        this.products = products;
    }
}
```

The actual implementation of `ProductCatalog` can use `JpaProductRepository` inside the `catalog` module. After the fix, `ordering` only knows the public contract and does not need to know how `catalog` stores data.

### Rule 3 — Only Depend on Allowed Modules or Interfaces

Without declaring explicit restrictions, Spring Modulith allows a module to use the **public API** of other modules, provided that the relationship does not violate other architectural rules. To enforce a stricter architecture, place `@ApplicationModule` on the source module's `package-info.java`:

```java
// com/acme/store/ordering/package-info.java
@ApplicationModule(allowedDependencies = "catalog")
package com.acme.store.ordering;

import org.springframework.modulith.ApplicationModule;
```

From here, a direct dependency `ordering → catalog` through the public API is allowed, while `ordering → billing` falls outside the declared set and will be flagged by `verify()`. **`allowedDependencies` does not automatically expose internal packages**: even though `catalog` is listed, `ordering` is still not allowed to reference `catalog.internal.JpaProductRepository`.

| Dependency from `ordering` when only `catalog` is allowed | Check | Reason |
| --- | --- | --- |
| `catalog.ProductCatalog` | Valid if it does not form a cycle | Belongs to the public API of an allowed module. |
| `catalog.internal.JpaProductRepository` | Violation | Accesses an internal part of the target module. |
| `billing.InvoiceService` | Violation | Target module is outside `allowedDependencies`, even though the type is in the public API. |
| Another class within `ordering` itself | Not an inter-module dependency | Inter-module boundary rules do not apply to this internal edge in the same way. |

**Distinguish the two questions:** `allowedDependencies` answers "which **modules/interfaces** may I depend on?", whereas the API encapsulation rule answers "which **types** inside the target module may I access?". A relationship must satisfy both when dependency restrictions are declared.

## 4. `@NamedInterface` Helps Deliberately Expose APIs in Subpackages

There are cases where a shared contract must live in a subpackage yet still be used by other modules. Spring Modulith supports **named interfaces** to selectively publish that portion of the API.

For example, the `billing` module wants to expose `billing.spi.BillingPort` as a specialized contract. In `billing/spi/package-info.java`:

```java
@NamedInterface("spi")
package com.acme.store.billing.spi;

import org.springframework.modulith.NamedInterface;
```

```java
// com/acme/store/billing/spi/BillingPort.java
package com.acme.store.billing.spi;

public interface BillingPort {
    void requestPayment(Long orderId);
}
```

The `ordering` module can explicitly declare which interfaces it is allowed to use:

```java
// com/acme/store/ordering/package-info.java
@ApplicationModule(allowedDependencies = {"catalog", "billing::spi"})
package com.acme.store.ordering;

import org.springframework.modulith.ApplicationModule;
```

Then `ordering` can reference `catalog.ProductCatalog` and `billing.spi.BillingPort`. The notation `billing::spi` represents **module name `billing` together with named interface `spi`**, not a Java package name. It restricts which part of `billing`'s API may be used, rather than allowing access to all types in `billing`.

Do not create a named interface for an entire `internal` package just to bypass errors. Only expose the contracts that other modules genuinely need, keeping data, implementation, and persistence details inside the owning module.

## 5. What Steps Does `verify()` Conceptually Perform?

You can picture the verification sequence in the following four steps. This is a **mental model**, not a guarantee of the library's internal execution order:

1. **Identify modules** according to the root package, conventions, and Spring Modulith configuration. Determine the default API and declared named interfaces.
2. **Analyze static dependencies** between types, mapping them to edges between source and target modules.
3. **Evaluate rules**: are there inter-module dependency cycles; does the source module use an unpublished API; and does the dependency fall outside `allowedDependencies`?
4. **Report violations** if any exist. When called from JUnit, errors fail the test; if no violations are found, the test passes.

Place the call in a single architecture test:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModulesRespectDependencyRules() {
        ApplicationModules modules = ApplicationModules.of(StoreApplication.class);
        modules.verify();
    }
}
```

`ApplicationModules.of(StoreApplication.class)` builds the model of modules under the application; `verify()` runs the architectural verification. This test typically does not require starting a Spring application context or database, because the subject being checked is the **dependency structure**, not the runtime business flow.

Note: the actual set of rules applied is also influenced by project configuration, module detection strategies, and additional architecture verification libraries such as jMolecules when integrated. The three rule groups above are the foundational checks to master when working with Spring Modulith.

## 6. Comprehensive Scenario: Which Relationships Will Be Blocked?

Suppose there are three modules with the following architectural goals:

- `catalog` manages products, exposes `ProductCatalog`, and hides its repository in `catalog.internal`.
- `billing` provides the `BillingPort` contract via the `billing::spi` named interface.
- `ordering` may only depend on `catalog` and `billing::spi`, declared with `@ApplicationModule(allowedDependencies = {"catalog", "billing::spi"})`.

| Code change | Expected result with `verify()` | Explanation |
| --- | --- | --- |
| `ordering.OrderManagement` uses `catalog.ProductCatalog` | Passes for this edge | Default API of `catalog` and the target module is allowed. |
| `ordering.OrderManagement` uses `billing.spi.BillingPort` | Passes for this edge | References a published and allowed named interface. |
| `ordering.OrderManagement` uses `catalog.internal.JpaProductRepository` | Fails | Crosses the internal boundary of `catalog`. |
| `ordering.OrderManagement` uses `billing.InvoiceService` | Fails | Does not belong to the allowed `billing::spi` named interface. |
| `billing.InvoiceService` references a type in `ordering`, while `ordering` already depends on `billing` | Fails if it forms a module cycle | Creates the cycle `ordering → billing → ordering`, regardless of whether individual types are public. |

In the last row, the `ordering → billing` relationship exists via `billing::spi`. If `billing` depends back on `ordering`, the graph contains a cycle and violates the first rule. This shows that **being allowed to call an API is not sufficient to guarantee the entire architecture is valid**.

A check that finds no violation on a single edge also does not guarantee all modules are valid; `verify()` must be run on the entire module model.

## 7. Handling a Failed `verify()` Run

When `ArchitectureTests` fails, read the message to identify the **source module**, **target module**, and **offending class/relationship**, then classify it:

| Symptom | What to inspect | Preferred resolution |
| --- | --- | --- |
| Dependency cycle | Is there a path back to the originating module? | Reorganize responsibilities, invert the relationship, or use an appropriate contract/event. |
| Internal access | Is the target type in an unpublished subpackage? | Use the default API or a clearly designed named interface. |
| Disallowed dependency | Is the target module or named interface in `allowedDependencies`? | Change how they interact; only add to the declaration if it is an intentional architectural decision. |

For instance, switching `OrderManagement` from directly injecting `JpaProductRepository` to using `ProductCatalog` resolves the API encapsulation violation. However, if `catalog` references back to a type in `ordering`, a dependency cycle remains to be addressed separately.

Counterproductive "fixes" include moving every class into the root package so they become APIs, opening `allowedDependencies` to all modules, or adding a named interface to an entire implementation package. Such workarounds defeat the purpose of boundary verification.

## 8. Limitations of Static Dependency Checking

`verify()` is very useful, but you should understand what it **does not verify on its own**:

- Does not confirm business outcomes: whether an order is created properly, whether payment is charged accurately, or whether idempotency is guaranteed.
- Does not automatically test whether events are published, persisted, and handled successfully; listener and transaction bugs require behavioral tests.
- Does not guarantee two modules are not indirectly coupled by querying the same database tables, HTTP URLs, message brokers, string-based configuration, or reflection.
- Does not replace tests for transactions, repositories, database schemas, external service integrations, or the runtime behavior of the Spring context.

Therefore, a system can **pass `verify()` yet still fail in business logic**; conversely, integration tests can pass while the codebase uses an internal class against the module design.

In a Spring Modulith application, multiple testing layers should be combined:

| Layer | Question | Examples |
| --- | --- | --- |
| Architecture | Are relationships between modules valid? | `ApplicationModules.verify()` |
| Module | Does a single module work properly when initializing and invoking required beans? | `@ApplicationModuleTest` |
| Event | Are events published and handled properly according to scenarios? | Spring Modulith event/scenario testing |
| Data and integration | Do repositories, transactions, and external systems work properly? | Integration tests, Testcontainers when appropriate |
| Regression prevention | Do changes break accepted boundaries or behavior? | CI requiring tests to pass |

## 9. Turning Dependency Rules into a CI Quality Gate

Place `ArchitectureTests` in `src/test/java` so the build tool runs it with the test suite:

```bash
# If the project uses Maven Wrapper
./mvnw test

# If the project uses Gradle Wrapper
./gradlew test
```

Example integration flow:

```mermaid
flowchart LR
    PR["Pull request"] --> CI["CI runs test suite"]
    CI --> V["ArchitectureTests: verify()"]
    V -->|Violation| F["Build failed / cannot merge"]
    V -->|Pass| T["Module, event, DB, and integration tests"]
    T -->|Pass| OK["Eligible to merge"]
    T -->|Fail| F
```

Configure the job containing the architecture test as a **required check** before merging branches. When a change introduces a dependency cycle, internal access, or breaks `allowedDependencies`, the test fails and CI blocks the architectural regression. This rule only prevents merges if the workflow actually enforces that the check must pass.

Because architecture verification typically does not need to start a database, it can run early in the pipeline to catch dependency errors quickly. Even so, `verify()` must be run alongside appropriate behavioral and integration tests before judging the quality of a change.

## 10. Self-Check Questions

1. **Why can a `public` class in `catalog.internal` still be treated as a violation by `verify()` when used by `ordering`?** Because `public` is Java's access level, whereas an application module's API is determined by Spring Modulith via packages/named interfaces. Subpackages are not published by default.
2. **If `ordering` declares `allowedDependencies = "catalog"`, may it call any class in `catalog`?** No. It may only use the API that `catalog` exposes; internal parts remain protected.
3. **Can a relationship both be in `allowedDependencies` and still cause an error?** Yes. For example, a relationship allowed by the list still creates a cycle when the target module depends back on the source module.
4. **Does a passing `verify()` prove that payment events are processed correctly?** No. Appropriate event, transaction, and integration tests are still required.

**Takeaway:** `ApplicationModules.verify()` evaluates the **static dependency graph** between application modules against three critical constraints: no cycles, no access to unpublished APIs, and no exceeding declared `allowedDependencies`. Combine named interfaces to clearly publish contracts, JUnit for repeatable execution, `@ApplicationModuleTest` alongside event/database/integration tests to verify behavior, and CI to block invalid dependencies the moment they are introduced into the project.
