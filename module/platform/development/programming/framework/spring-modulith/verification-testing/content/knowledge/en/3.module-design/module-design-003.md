# Open Modules and When to Expose Packages

In a Spring Modulith application, a module may contain dozens of Java packages yet want other modules to see only a few stable contracts. When migrating a legacy application to a modular architecture, closing everything at once can surface many dependencies that cannot all be fixed in a single pass. Spring Modulith provides two key mechanisms for this situation: **`OPEN` modules** to relax access restrictions into module internals, and **`@NamedInterface`** to intentionally expose one or more packages of a module that remains **`CLOSED`**.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is deciding **when to allow access, how far to allow it, and how to verify that decision**. These rules are guarded by `ApplicationModules.verify()`, `@ApplicationModuleTest`, event/database/integration tests, and CI quality gates to prevent invalid dependencies from returning.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `OPEN` changes the encapsulation policy of an application module.
2. Distinguish opening **the entire module internals** via `OPEN` from exposing **selected packages** via `@NamedInterface`.
3. Evaluate when a group of data types or APIs truly needs to be exposed across modules.
4. Use `allowedDependencies` to control **the direction and scope of dependencies** from calling modules.
5. Plan a migration from an `OPEN` module to `CLOSED` while preserving business behavior.
6. Verify structure with `ApplicationModules` and test contracts, events, and data in CI.

## 2. The Practical Problem: `public` in Java Is Not an Architectural API

Suppose a commerce system has three capabilities:

- `catalog` manages product data, list prices, and commercial status.
- `ordering` creates orders and looks up product information to lock in unit prices.
- `reporting` tracks price changes to generate reports.

An expected package structure:

```text
com.example.shop/
├── ShopApplication.java
├── catalog/
│   ├── package-info.java
│   ├── queries/
│   │   ├── package-info.java
│   │   ├── ProductQueries.java
│   │   └── ProductView.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── ProductPriceChanged.java
│   └── internal/
│       ├── ProductEntity.java
│       ├── ProductRepository.java
│       └── CatalogService.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── reporting/
    ├── package-info.java
    └── internal/PriceReportListener.java
```

`ProductRepository` may need to be declared `public` for framework requirements or for Java packages inside `catalog`. However, `ordering` **must not use that repository by default**. Java visibility and architecturally permitted access are two distinct layers:

| Control layer | Question | Who enforces it? |
| --- | --- | --- |
| Java access control | Can the type and methods be referenced from another package? | Java compiler |
| Application module interface | Does the type belong to the public or internal part of the target module? | Spring Modulith rules during verification |
| Dependency direction | Is the source module allowed to depend on that target module/interface? | `allowedDependencies` and `ApplicationModules.verify()` |
| Business behavior | Does calling that API preserve invariants, transactions, and data? | Business logic together with behavioral/integration tests |

**Spring Modulith does not use `OPEN` to replace Java modifiers.** Marking a module `OPEN` does not make a package-private class `public`, nor does it automatically expose `private` methods. Conversely, a Java `public` class in an `internal` package can still be rejected by a closed module's architectural rules.

## 3. Three Options for Exposing a Module's Capabilities

Under Spring Modulith's common detection convention, direct sub-packages of the package containing the Spring Boot application class are treated as application modules. How a module exposes its types depends on configuration and package placement.

| Option | What other modules may reference under encapsulation rules | When to use |
| --- | --- | --- |
| **Default `CLOSED`, root-package API** | Accessible types in the root package, e.g., `catalog.ProductCatalog` | Small, stable contracts with few API groups |
| **`CLOSED` + `@NamedInterface`** | Root-package API plus sub-packages annotated as named interfaces, e.g., `catalog.queries` | Need to expose a well-bounded group of queries, events, or SPI |
| **`OPEN`** | Relaxes access restrictions to sub-packages of the module, including packages without named interfaces | Migrating legacy applications, temporarily preserving existing dependencies, or controlled exceptions |

The first two options are usually right for greenfield design because they force the team to define the exact contracts that truly need sharing. `OPEN` is helpful when the cost of closing everything immediately exceeds current refactoring capacity, provided there is a rationale, scope, and management plan.

### 3.1. Default `CLOSED` and Root-Package API

With `catalog` as a default `CLOSED` application module, public types in the root package `com.example.shop.catalog` form the default API. Types placed in sub-packages such as `catalog.internal` or `catalog.queries` **do not automatically become APIs** simply by being declared Java `public`.

Example of a small API in the root package:

```java
package com.example.shop.catalog;

public interface CatalogAvailability {
    boolean isActive(String sku);
}
```

This design fits if the module has only a few contracts. But when multiple consumer groups have different needs, packing every type into the root package makes the API surface hard to control. At that point, you can intentionally expose sub-packages.

### 3.2. Exposing a Sub-Package with `@NamedInterface`

If `ordering` needs to look up products, the `catalog` module can expose the query group separately via `catalog/queries/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("queries")
package com.example.shop.catalog.queries;
```

Define the contract with only the data `ordering` needs to know:

```java
// catalog/queries/ProductView.java
package com.example.shop.catalog.queries;

import java.math.BigDecimal;

public record ProductView(
    String sku,
    String displayName,
    BigDecimal listPrice,
    boolean active
) {}
```

```java
// catalog/queries/ProductQueries.java
package com.example.shop.catalog.queries;

import java.util.Optional;

public interface ProductQueries {
    Optional<ProductView> findBySku(String sku);
}
```

Providing `ProductView` avoids pushing `ProductEntity` or `ProductRepository` into the ordering module. `catalog` remains responsible for list pricing and commercial status; `ordering` can store **a snapshot of the locked-in unit price** according to ordering rules.

If `reporting` needs to listen to price-change events, expose a second package:

```java
// catalog/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.catalog.events;
```

```java
// catalog/events/ProductPriceChanged.java
package com.example.shop.catalog.events;

import java.math.BigDecimal;

public record ProductPriceChanged(
    String sku,
    BigDecimal previousPrice,
    BigDecimal newPrice
) {}
```

Note: this is an event type **carrying a business fact**, not a JPA entity or an event-dispatcher detail. Event usage must be tested separately; annotating `@NamedInterface` does not guarantee that events are processed successfully.

We can illustrate the exposure rules:

```mermaid
flowchart LR
    subgraph CAT["catalog — CLOSED"]
        Q["queries<br/>@NamedInterface"]
        E["events<br/>@NamedInterface"]
        I["internal<br/>not exposed"]
    end
    O["ordering"] -->|calls API| Q
    R["reporting"] -->|references event type| E
    O -. "no access" .-> I
    R -. "no access" .-> I
```

**A named interface is an intentional allowlist.** Declaring it on `catalog.queries` does not mean `catalog.internal` or any other sub-package is exposed. When organizing multi-level packages, do not assume an annotation on a parent package automatically turns the entire sub-tree into an API; declare and verify the exact packages containing the contracts you intend to publish.

### 3.3. Restricting Calling Modules with `allowedDependencies`

Having the target module publish a contract only solves **half** of the policy: the caller must also be permitted to depend on that contract.

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::queries"
)
package com.example.shop.ordering;
```

In `reporting/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::events"
)
package com.example.shop.reporting;
```

`catalog::queries` and `catalog::events` are **module + named interface** identifiers, not full Java package names. A source module without an explicit `allowedDependencies` attribute is generally not restricted in which target modules it may reach by this specific constraint; that **does not** mean it is free to access internal packages of a closed module.

This design expresses concrete permissions: `ordering` reads catalog data through `queries`, and `reporting` knows the event type through `events`. Publishing events from `catalog` to `reporting` is the runtime information flow; having the listener in `reporting` import `ProductPriceChanged` makes the **source-code dependency direction** `reporting → catalog`.

## 4. What Does `OPEN` Change?

In a system that already has many cross-module imports into sub-packages, you can declare `catalog` as `OPEN` in `catalog/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.catalog;
```

When set, Spring Modulith relaxes the encapsulation check that prevents other modules from referencing unpublished sub-packages. Regarding **module surface rules**, `ordering` can reference Java-accessible types inside `catalog.internal` without hitting the same "accessing closed module internals" error as before.

What **does not change**:

- Java access control still applies. `OPEN` cannot make an inaccessible Java class or member accessible.
- `allowedDependencies` declared on the source module remains an independent rule that must still be checked and verified.
- Cyclic dependency checks and other architectural rules enforced by Spring Modulith remain active; `OPEN` is not a directive to bypass all verification.
- `OPEN` does not provide transactions, locking, idempotency, contract versioning, or distributed deployment mechanisms.
- Relaxed architectural access **does not prove** that modifying another module's internal data is safe.

In particular, **opening a target module** and **restricting a source module via `allowedDependencies`** are two separate decisions. When testing `OPEN`, read `verify()` results against the actual configuration: an import may stop violating encapsulation limits yet still violate allowed dependencies or introduce a module cycle.

### 4.1. Comparing Access Scenarios

Suppose `ordering` is permitted to reference `catalog` under its dependency policy and `ProductRepository` is a Java-accessible type:

| Reference | `catalog` is `CLOSED` | `catalog` is `OPEN` |
| --- | --- | --- |
| `catalog.queries.ProductQueries`, package with `@NamedInterface` | Allowed on API surface | Allowed on API surface |
| `catalog.internal.ProductRepository`, unpublished package | Rejected for accessing module internals | Not rejected by the closed-module encapsulation rule **alone** |
| `catalog.internal.ProductEntity`, unpublished package | Rejected for accessing module internals | Not rejected by the closed-module encapsulation rule **alone** |
| Reference causing a cycle between application modules | Violates cycle verification | Still subject to cycle verification |
| Reference absent from caller's `allowedDependencies` | Violates dependency constraint | Must still satisfy dependency constraint |

These rows isolate the **encapsulation** aspect; actual `verify()` output is the combination of all active rules. Therefore, do not treat a passing `verify()` run while a module is `OPEN` as proof that internal imports are healthy contracts worth keeping.

## 5. When Should `OPEN` Be Used?

### 5.1. Migrating a Legacy Application (Brownfield)

This is the case with the clearest justification. For example, a long-lived monolith has controllers, services, and repositories across many packages; after grouping them into `catalog`, `ordering`, and `reporting`, dozens of places still use `catalog.internal.ProductEntity` directly.

Switching everything to `CLOSED` immediately could require massive edits, introduce business regressions, and stall modularization. Choosing `OPEN` **temporarily** for `catalog` lets you keep refining boundaries and writing tests while migrating callers incrementally to stable contracts.

Conditions to have in place before accepting this:

1. You know **who is using** the internal types and why.
2. You have prioritized which dependencies to remove first due to high risk—especially direct writes to another module's repositories or entities.
3. There is an owner and clear criteria for deciding when to switch back to `CLOSED`.
4. `ApplicationModules.verify()` and behavioral tests are in place to prevent new cycles or regressions during the transition.

### 5.2. Intentionally Evaluated Architectural Exceptions

Some systems include generated code or legacy integrations with many public classes that are hard to change all at once. `OPEN` can help preserve compatibility **for a bounded period** once the team has weighed the cost of change. Even then, the justification must rest on **actual source-code dependencies**, not the misconception that Spring needs every module open to scan beans.

Spring component scanning, JPA mapping, or framework proxy generation **are not automatic reasons** to open an entire application module: the framework can use internal classes to run the application without another application module importing them. If the real issue is a bean failing to initialize, investigate Spring configuration and bean scopes before changing architectural policy.

### 5.3. Insufficient Reasons to Open an Entire Module

| Emerging need | Solution usually better than `OPEN` |
| --- | --- |
| `ordering` needs to read product price and status | Expose `catalog::queries` with minimal DTOs |
| `reporting` needs to know when a price changed | Expose `catalog::events` and publish a business event |
| Another module needs to trigger an update owned by `catalog` | Expose an interface expressing the **business action**, keeping repositories internal |
| Tests need to seed test data | Use fixtures, test builders, or test-scoped helpers; do not open internals to production by default |
| Need to share an enum or value object | Identify its owner; expose that shared type via an appropriate API/named interface |
| `verify()` reports an invalid import, yet the Java build succeeds | Fix the dependency relationship; do not use `OPEN` to silence warnings |

A good decision weighs the **blast radius of change**. If `ordering` is granted direct access to `ProductEntity` today, tomorrow a JPA mapping change in `catalog` can force edits in `ordering`, even when the business lookup contract hasn't changed.

## 6. When You Need to Expose a Package: Pick the Right Contract Type

A sub-package should only be exposed when the team can express it as a sentence: **"Which capability does an external module need, with which data, under what commitment?"**

| Contract type | Suggested package | Data/behavior to expose | What to keep internal |
| --- | --- | --- | --- |
| Use-case queries | `catalog.queries` | `ProductQueries`, `ProductView` | JPA entities, repositories, caching strategies |
| Business events | `catalog.events` | `ProductPriceChanged` and stable event payload | Event publisher implementation, persistence details |
| Business commands | `inventory.api` | `reserve(...)`, `release(...)` with clear outcomes/errors | Inventory locking and transaction mechanics |
| Intentional extension point | `pricing.spi` | Documented plugin/callback interfaces | Orchestrators, sensitive pricing state |
| Owned shared data references | `customer.api` | `CustomerId`, `CustomerStatusView` | Customer entities and personal data not meant to be shared |

`api`, `queries`, `events`, and `spi` are merely **meaningful design names**; Spring Modulith does not force every module to use those exact names. Defining a named interface is a maintenance commitment: changing or removing types inside it can break callers.

### 6.1. Expose Data, Not Data Ownership

Suppose `ordering` needs to retrieve a product's current price:

```java
package com.example.shop.ordering.internal;

import com.example.shop.catalog.queries.ProductQueries;
import com.example.shop.catalog.queries.ProductView;

class OrderPricing {
    private final ProductQueries products;

    OrderPricing(ProductQueries products) {
        this.products = products;
    }

    ProductView requireActiveProduct(String sku) {
        ProductView product = products.findBySku(sku)
            .orElseThrow(() -> new IllegalArgumentException("SKU does not exist"));
        if (!product.active()) {
            throw new IllegalStateException("Product is discontinued");
        }
        return product;
    }
}
```

This is a **lookup illustration**, not the full order-placement use case or pricing policy. When prices must remain locked inside an order, you need price-snapshotting rules and proper concurrent-change handling. The key point is that `ordering` does not import `ProductEntity`, know `catalog`'s database tables, or mutate prices itself.

### 6.2. Expose Event Types to Reduce Coupling to Implementations

If `catalog` publishes `ProductPriceChanged`, the listener in `reporting` only needs to know the event type in `catalog::events`. While **events flow from `catalog` to `reporting` at runtime**, the listener's source code **depends on the type published by `catalog`**. This dependency direction is valid when declared accordingly.

Do not put a full `ProductEntity` inside an event simply because it is convenient in `catalog`. Entities often carry persistence relationships, lazy-loading state, and internal details unsuitable for contracts. Pass fields that carry business meaning, serialize cleanly, and support a sensible compatibility policy.

Events may be delivered multiple times, arrive late, or fail during processing depending on the mechanism. `@NamedInterface` only governs type reference permissions; event and integration tests must prove that listeners meet idempotency, transaction, and error-handling requirements.

### 6.3. Expose an SPI When There Is a True Extension Point

A named interface like `pricing::spi` can make sense when another module is **intentionally allowed** to implement a calculation strategy that `pricing` invokes. This is a plugin/extension relationship: clearly define lifecycle, contract versioning, error handling, and keep `pricing`'s internal classes out of the SPI.

Do not turn every service into an SPI just so other modules can subclass it or reach into internals. Extensibility is a specific use case with a concrete contract, not blanket permission to access the entire module.

## 7. Roadmap from `OPEN` to `CLOSED`

Consider a legacy application where `ordering` calls `catalog.internal.ProductRepository` for prices, and `reporting` reads `catalog.internal.ProductEntity` directly for statistics.

```mermaid
flowchart TD
    A["Phase 1<br/>catalog OPEN<br/>inventory existing dependencies"] --> B["Phase 2<br/>define queries and events<br/>using DTOs/events"]
    B --> C["Phase 3<br/>migrate callers<br/>add contract tests"]
    C --> D{"Any imports into<br/>catalog.internal left?"}
    D -->|Yes| B
    D -->|No| E["Phase 4<br/>catalog CLOSED<br/>verify + CI"]
```

### Phase 1 — Map Dependencies and Risks

Document cross-module references at the **type and behavior** level, for example:

| Caller | Internal type used | Real intent | Risk |
| --- | --- | --- | --- |
| `ordering` | `ProductRepository.findBySku(...)` | Fetch price and status | Coupled to JPA structure; risks misapplying pricing rules |
| `reporting` | `ProductEntity` | Detect price changes | Mixes data reads with product update lifecycle |
| `promotion` | `CatalogService.adjustPrice(...)` | Request price update | May bypass authorization or business validation |

Categorize dependencies as **reads**, **commands**, and **event reactions**. Prioritize removing direct entity/repository writes first, as they pose a higher risk of breaking invariants.

### Phase 2 — Design Target Contracts

- For `ordering`: `ProductQueries.findBySku(...)` returning `ProductView`.
- For `reporting`: event `ProductPriceChanged` or an owned read model.
- For `promotion`: a business command `requestPriceChange(...)` with authorization and rule checks; the decision to change the price remains owned by `catalog`.

Every contract needs clear error semantics, null/empty handling, transaction semantics, and versioning. Do not simply move an entire `JpaRepository` into an `api` package and call it "module refactoring".

### Phase 3 — Migrate Callers and Verify Behavior

Replace `catalog.internal.*` imports in each caller with types from the published interfaces. For each updated branch, verify:

1. Returned prices and products carry the same business meaning before and after the change.
2. No write path into catalog data from another module bypasses catalog validation.
3. Required events are published/received accurately and listeners handle duplicates.
4. Transactions, database constraints, and critical concurrency scenarios remain correct.

Do not delete legacy infrastructure before critical callers have been migrated and tested. You can migrate one use case at a time while keeping the application running during the `OPEN` phase.

### Phase 4 — Close the Module and Lock Rules in CI

Once no references to internal packages remain, switch `catalog` back to the default `CLOSED`:

```java
// catalog/package-info.java
@org.springframework.modulith.ApplicationModule
package com.example.shop.catalog;
```

Keep `catalog/queries/package-info.java`, `catalog/events/package-info.java`, and caller `allowedDependencies` rules in place. Run architectural and behavioral tests. If an invalid dependency appears, fix the caller or contract instead of reflexively reopening the module.

**Migration completion criteria:** the module is closed; only intentional APIs are used across boundaries; `ApplicationModules.verify()` passes; relevant contract, business, and integration tests pass; CI blocks reintroducing internal imports.

## 8. Verifying Access Policies with `ApplicationModules`

Spring Modulith provides the application module model and structural verification mechanism:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectDependenciesAndVisibility() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In a design with `CLOSED` modules, this check catches typical issues:

- External modules referencing types in unpublished internal sub-packages.
- Dependencies disallowed by `allowedDependencies`.
- Cyclic dependencies between application modules.

When `catalog` is `OPEN`, the sub-package access check is relaxed for `catalog`; other rules may still report violations. Therefore, when interpreting test results, always note **whether the target module is currently `OPEN` or `CLOSED`** and what constraints the source module declares.

### 8.1. Controlled Experiment

To clearly observe the differences among the three options, you can run an experiment on a learning branch with `catalog`, `ordering`, and `reporting`:

| Action | Expected per policy | What to observe |
| --- | --- | --- |
| `catalog CLOSED`; `ordering` imports `catalog.internal.ProductRepository` | Encapsulation violation | `verify()` reports reference to internals |
| `catalog CLOSED`; `queries` has `@NamedInterface`; `ordering` uses `ProductQueries` | Valid if dependency direction is allowed | `verify()` passes when no other violations exist |
| `catalog OPEN`; test internal import from a caller **without a narrow `allowedDependencies` restriction** | Does not violate the closed-encapsulation rule alone | Check remaining errors, especially cycles |
| `catalog CLOSED`; `ordering` only allows `catalog::queries` but imports `catalog.events` | Violates caller's dependency constraint | `verify()` reports a dependency outside the allowed list |

There is no need to open permissions in a production codebase just to experiment. This is a learning exercise to see **which rule triggers each failure**, so you fix the right root cause.

### 8.2. `@ApplicationModuleTest` Verifies Contracts Work at Runtime

A green `verify()` does not prove Spring created beans properly or that use cases return right results. Add module tests with `@ApplicationModuleTest` as needed:

```java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingModuleTests {

    @Test
    void orderUsesCatalogQueriesContract() {
        // Add fixtures, invoke the use case, and assert the locked-in price.
        // Configure the test environment so dependent beans bootstrap properly.
    }
}
```

The snippet above **only illustrates bootstrap scope configuration**; the test body must contain real assertions to provide verification value. `DIRECT_DEPENDENCIES` boots the module under test along with its direct dependencies; you can use `STANDALONE` with appropriate test doubles or expand to `ALL_DEPENDENCIES` for specific integration goals. A module kept `CLOSED` architecturally can still be tested alongside its own internal components.

### 8.3. Combining Quality Gate Layers

| Test layer | What does it protect? | Example failure to catch |
| --- | --- | --- |
| Architecture `ApplicationModules.verify()` | Boundaries, dependency directions, cycles | `ordering` imports `catalog.internal.ProductRepository` while `catalog` is `CLOSED` |
| Module tests | Use cases and boundary contracts are wired and called properly | Locked-in order price does not match `ProductView` |
| Event tests | Payload, listener registration, errors, and duplicate handling | Same price-change event produces two report records |
| Database / transaction tests | Invariants, rollback, concurrency, and proper isolation | Two concurrent price updates overwrite each other |
| Integration tests | Real components connect properly in relevant environments | Persistence DTO mapper drops a required field |
| CI quality gate | Automatically runs checks before merging | New internal import is caught on a pull request |

At minimum, CI must actually run `ModularityTests` alongside relevant behavioral tests. Exact setup depends on Maven/Gradle, pipelines, and suite runtime. Heavy test suites can be split into stages, provided there is a clear policy on what is mandatory before merging. Never treat an "`OPEN` module" label as an exemption from transaction or event defects.

## 9. Common Design Mistakes

| Mistake | Why it is harmful | Solution |
| --- | --- | --- |
| Setting an entire module `OPEN` because one caller needs to read data | Unnecessarily widens dependency scope | Expose a `queries` interface and DTOs |
| Putting `@NamedInterface` on `internal` | Turns implementation details into formal contracts | Create an independent API package expressing business behavior |
| Moving JPA entities into `events` | Leaks persistence model; hard to version and serialize | Use dedicated event records |
| Writing broad `allowedDependencies` to make tests pass | Loses ability to detect unintended new dependencies | Declare only truly required interfaces/modules |
| Letting two modules write to the same table | No single place enforces invariants | Pick one owner; communicate via APIs/events |
| Confusing Java `public` with Modulith API | Internal imports may compile yet violate architecture | Use `verify()` and review contracts |
| Switching to `OPEN` to fix Spring wiring errors | Masks real bean/component scan issues | Investigate scan scope, dependency injection, and configuration |
| Closing a module while skipping integration tests | Structure is clean, yet behavior can still fail | Test APIs, events, transactions, and database |

## 10. Decision-Making Exercise

Your team is splitting a legacy system into `catalog`, `ordering`, and `reporting`. Currently:

- `ordering` uses `catalog.internal.ProductRepository` to get unit prices.
- `reporting` reads `catalog.internal.ProductEntity` nightly to aggregate reports.
- `catalog` plans to replace JPA with a different storage mechanism in the future.
- The roadmap only permits updating one use-case group per week; everything else must keep running.

**Task:** select the access policy for each phase, propose packages to expose, describe when `catalog` can switch to `CLOSED`, and explain how to prove there are no regressions.

### Suggested Solution

**Transition phase:** Keep `catalog` `OPEN` while internal dependencies remain and track the number of callers left to migrate. Do not treat this as the target state. Source modules must still be checked for cycles and their respective dependency rules.

**Target contract design:** Create `catalog.queries` containing `ProductQueries` and `ProductView`, annotated with `@NamedInterface("queries")`; migrate `ordering` to that API. For `reporting`, consider `catalog.events`/`ProductPriceChanged` if reports react to **price changes**, or a dedicated read API/read model if periodic statistical snapshots are truly needed. Events are not mandatory for every read need.

**Caller restrictions:** `ordering` declares `allowedDependencies = "catalog::queries"`; `reporting` declares `catalog::events` or the chosen read named interface accordingly. Each contract contains only the data that module is authorized to know.

**Closing criteria:** No imports into `catalog.internal` remain from other modules; price-lookup and reporting use cases work properly; write authority belongs to `catalog`; `ApplicationModules.verify()` passes after switching to `CLOSED`. Module, data, event, and integration tests prove that swapping the repository does not alter business commitments.

### Self-Check Questions

1. If `catalog` is `OPEN`, can `ordering` import a `private` or package-private class in `catalog.internal`? **No**; Java rules still apply.
2. If `catalog` is `CLOSED`, does adding `@NamedInterface("queries")` also expose `catalog.internal`? **No**.
3. If `@NamedInterface` is configured properly, yet the caller's `allowedDependencies` omits that interface, is the dependency valid? **No**; caller constraints must also be satisfied.
4. If `verify()` passes while `catalog` is `OPEN`, can you conclude every transaction accessing catalog is safe? **No**; behavioral and data tests are still required.
5. If `reporting` only needs to know when prices changed, must `catalog` depend on `reporting`? **Not necessarily**; `catalog` can publish a public event, and `reporting` depends on the event type to handle it.

## 11. Checklist Before Accepting `OPEN` or Exposing a Package

- [ ] There is a clear business rationale for other modules to use each contract.
- [ ] You know exactly which packages/types are API, named interface, or internal.
- [ ] Only genuinely needed DTOs, commands, queries, events, or SPIs are exposed; no repositories or entities leak out.
- [ ] `allowedDependencies` on callers expresses the approved scope rather than being widened arbitrarily.
- [ ] One module owns invariants and write operations for each critical piece of data.
- [ ] If a module is `OPEN`, its rationale, remaining dependencies, and criteria to transition to `CLOSED` are documented.
- [ ] Encapsulation errors are distinguished from cycle errors and dependency-limit errors when reading `verify()` output.
- [ ] `ApplicationModules.verify()` runs in CI to block invalid dependencies.
- [ ] Module, event, database, and integration tests cover affected business commitments.
- [ ] Switching back to `CLOSED` is confirmed by removing internal imports, running tests, and reviewing contracts.

**Conclusion:** `OPEN` is a deliberate mechanism for relaxing encapsulation, especially helpful during transitions. When the real need is simply to let other modules use a stable set of capabilities, **exposing packages with `@NamedInterface` and narrowing `allowedDependencies`** protects modules far better. Placing access decisions alongside business rules and encoding them into automated tests helps your Spring Modulith design preserve its boundaries as the application grows.
