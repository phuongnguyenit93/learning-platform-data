# Inference Limits When a Package Contains Multiple Roles

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **technical role** of a Java class (controller, service, repository, event listener...) from the **business boundary** of an application module.
2. Explain what Spring Modulith can infer from packages, annotations, and dependency relationships, as well as what it **cannot infer on its own** from that structure.
3. Read an `ApplicationModules` model when a package contains multiple kinds of classes or multiple business functions.
4. Recognize the risk of accidentally widening a module's API by placing too many `public` types directly in the base package.
5. Decide when technical roles should remain in the same module and when they should be split into separate business modules.
6. Create JUnit/CI tests to guard what **can be verified automatically**, while identifying architectural judgments that must be made through code review and behavioral testing.

This lesson belongs to the **ApplicationModules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The overall goal of this module is to practice verifying architectural boundaries using `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, and integration tests. This lesson highlights a crucial limitation: **a package model that is technically valid is not necessarily a good business model**.

## 1. An Application Module Is Not Equivalent to a Technical Role

In a Spring Boot application, these class names are very familiar:

- `OrderController`: receives HTTP requests.
- `OrderService`: coordinates business processing.
- `OrderRepository`: accesses and persists order state.
- `OrderPlacedListener`: reacts to an event.
- `Order`: entity or domain model.

These are the **roles** of Java types in the implementation. They do not automatically become five different application modules.

In Spring Modulith, a module typically represents a **bounded business capability or responsibility**, such as `orders`, `inventory`, or `billing`. An `orders` module may legitimately need a web adapter, domain service, persistence adapter, and event publisher to fulfill its function.

| Question | Level to Inspect | Example |
| --- | --- | --- |
| What does the class do? | Technical role | `OrderRepository` accesses data |
| Which functional area owns the class? | Application module | `orders` owns `OrderRepository` |
| Which types may the module expose? | Module API | `OrderManagement` in the base package |
| Where are other modules pointing? | Architectural dependency | `billing → orders` |
| Is the module taking on too many business areas? | Domain design, cohesion | Does `orders` handle both tax calculation and inventory management? |

**Core limitation:** Spring Modulith can detect boundaries described by packages/annotations and check certain constraints among them. It **cannot read business intent** to automatically decide that `OrderService` and `InvoiceService` belong in two separate modules.

## 2. Two Ways to Organize the Same Classes with Different Models

Suppose an e-commerce application has `OrderController`, `OrderService`, `OrderRepository`, `InventoryService`, and `InvoiceService`.

### Approach A — Splitting by Technical Layer

```text
com.example.store/
├── StoreApplication.java
├── controller/
│   └── OrderController.java
├── service/
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── InvoiceService.java
└── repository/
    └── OrderRepository.java
```

Under default detection from `com.example.store`, Spring Modulith may detect modules named **`controller`**, **`service`**, and **`repository`** because they are direct sub-packages of the root.

```mermaid
flowchart LR
    C["controller<br/>OrderController"] --> S["service<br/>OrderService / InventoryService / InvoiceService"]
    S --> R["repository<br/>OrderRepository"]
```

This model can be syntactically valid, yet its boundaries reflect **technical layers** instead of **business responsibilities**. A small change in the ordering flow often requires editing across `controller`, `service`, and `repository`. Furthermore, the `service` module bundles unrelated business capabilities together.

That does not mean Spring Modulith will automatically report an error: if the dependency graph is acyclic, respects exposed APIs, and violates no `allowedDependencies` restrictions, `verify()` can still pass.

### Approach B — Splitting by Business Capability

```text
com.example.store/
├── StoreApplication.java
├── orders/
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal/
│       ├── web/
│       │   └── OrderController.java
│       ├── application/
│       │   └── OrderService.java
│       └── persistence/
│           └── OrderRepository.java
├── inventory/
│   ├── InventoryManagement.java
│   └── internal/
│       └── InventoryService.java
└── billing/
    ├── InvoiceManagement.java
    └── internal/
        └── InvoiceService.java
```

Now default detection recognizes the modules **`orders`**, **`inventory`**, and **`billing`**. The packages `orders.internal.web`, `orders.internal.application`, and `orders.internal.persistence` are sub-packages **inside the same `orders` module**; they do not automatically become three modules.

```mermaid
flowchart TB
    O["orders<br/>OrderManagement"]
    O --> W["internal.web<br/>OrderController"]
    O --> A["internal.application<br/>OrderService"]
    O --> P["internal.persistence<br/>OrderRepository"]
    O -.-> I["inventory<br/>InventoryManagement"]
    B["billing<br/>InvoiceManagement"]
```

The engineering team can still organize code by technical roles **inside** a module without creating cross-module dependencies just because a controller needs to call a service.

### Comparing the Two Approaches

| Criterion | By Technical Layer | By Business Responsibility |
| --- | --- | --- |
| Direct sub-packages of root | `controller`, `service`, `repository` | `orders`, `inventory`, `billing` |
| Default module boundary | By class role | By business capability |
| Each business change | Easily spreads across multiple modules | Can stay focused inside the owning module |
| Internal packages | Easily scatters responsibilities | Can group web, application, persistence under `internal` |
| Does Spring Modulith grade it as "business-correct"? | No | Also no |

Organizing by capability generally aligns better with a modular monolith, yet one cannot conclude every "feature-organized" module is good. An `orders` module containing promotions, accounting, and warehouse management still risks taking on too many responsibilities even if the package tree looks tidy.

## 3. One Package with Multiple Roles Does Not Mean Multiple Modules

Suppose the team initially puts classes directly in `com.example.store.orders`:

```text
orders/
├── OrderController.java
├── OrderService.java
├── OrderRepository.java
├── Order.java
└── OrderPlaced.java
```

Under default rules, the model still has **one `orders` module**. Spring Modulith does not create extra modules just because `@RestController`, `@Service`, `@Repository`, or `@Entity` are present.

However, this layout carries an **API risk**:

- `public` types placed directly in the `orders` base package typically belong to the module's **default API**.
- Thus, a `public OrderRepository` in `orders` could inadvertently become a type other modules are architecturally allowed to reference.
- Placing `OrderRepository` in `orders.internal.persistence` clarifies that it is an implementation detail, not a cross-module contract.

**Splitting internal packages to hide implementation differs from splitting an application module.** The first aims to control the **API surface**; the second aims to establish a new **ownership and dependency boundary**.

### Minimal Public API Example

```java
// src/main/java/com/example/store/orders/OrderManagement.java
package com.example.store.orders;

public interface OrderManagement {
    void place(String orderId);
}
```

```java
// src/main/java/com/example/store/orders/internal/application/OrderService.java
package com.example.store.orders.internal.application;

import com.example.store.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService implements OrderManagement {

    @Override
    public void place(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        // Execute business logic and persist state through internal adapters.
    }
}
```

```java
// src/main/java/com/example/store/orders/internal/web/OrderController.java
package com.example.store.orders.internal.web;

import com.example.store.orders.OrderManagement;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderManagement orders;

    OrderController(OrderManagement orders) {
        this.orders = orders;
    }

    @PostMapping("/orders/{id}")
    void place(@PathVariable String id) {
        orders.place(id);
    }
}
```

All three types belong to the same `orders` module despite having different roles. Spring can still scan `@Service` and `@RestController` in sub-packages when component scanning covers them. The name `internal` is an **architectural boundary convention**; it does not mean Spring Boot excludes these beans at runtime.

## 4. Inspecting the Real Model Instead of Guessing from Class Names

Create the application class in the root package:

```java
// src/main/java/com/example/store/StoreApplication.java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

Then write a pure architecture test:

```java
// src/test/java/com/example/store/PackageRoleInspectionTests.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PackageRoleInspectionTests {

    @Test
    void inspectOwnershipByPackage() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        String[] packages = {
                "com.example.store.orders",
                "com.example.store.orders.internal.web",
                "com.example.store.orders.internal.application",
                "com.example.store.orders.internal.persistence",
                "com.example.store.inventory.internal"
        };

        for (String packageName : packages) {
            String owner = modules.getModuleForPackage(packageName)
                    .map(module -> module.getIdentifier().toString())
                    .orElse("<no module>");

            System.out.printf("%s -> %s%n", packageName, owner);
        }
    }
}
```

Expected output with default module detection:

```text
com.example.store.orders -> orders
com.example.store.orders.internal.web -> orders
com.example.store.orders.internal.application -> orders
com.example.store.orders.internal.persistence -> orders
com.example.store.inventory.internal -> inventory
```

`getModuleForPackage(...)` answers the question **"Which module owns this package in the model?"**, not **"Are the classes inside fulfilling the right business responsibility?"**.

Additionally, the package lookup API is not a tool to verify whether directories or Java files exist. A package name can structurally map to an owning module even if you have not imported the specific expected type. When you need to confirm which classes were actually scanned, check the classpath and use `getModuleByType(...)` for present types.

### Reading the Module List Instead of Looking at Folders

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

With the capability-based package tree:

```text
billing
inventory
orders
```

There is no separate `web`, `application`, or `persistence` module unless the project configured a non-default module detection strategy or declared nested modules.

## 5. Valid Inferences vs. Inferences Beyond the Data

When reading `ApplicationModules`, separate what the framework actually knows from business-architectural judgments:

| Claim | Can Be Concluded from Static Model? | Explanation |
| --- | --- | --- |
| `OrderService` belongs to `orders` by assigned package | Yes, if the class is within model scope | Can query owning module |
| `orders` directly depends on `inventory` | Yes, when analyzed references exist | Read `getDirectDependencies(modules)` |
| Cyclic dependencies exist between modules | Can be checked | `verify()` detects cycles per architectural rules |
| A module accesses another module's internal type | Can be checked | Dependencies outside exposed APIs are typically rejected by `verify()` |
| `OrderController` must be a separate module because of `@RestController` | No | Annotations indicate technical/framework role, not module ownership |
| `orders` has only a single business responsibility | No | Requires understanding use cases, data, and domain context |
| Repository persists to the database properly | No | Requires database/integration testing |
| Events are published, consumed, and committed successfully | No | Requires event and transaction testing |
| The design avoids all harmful coupling | No | Internal coupling, data coupling, or temporal coupling can fall outside static rules |

**Interpretation rule:** Passing `verify()` means that the **rules the framework checks across the detected modules** found no violations. It does not mean the architecture has achieved optimal cohesion, clean bounded contexts, or zero design flaws.

## 6. Key Limitation: Dependencies Within the Same Module

Suppose `OrderService` calls `InvoiceCalculator` and `StockUpdater`, both located inside `orders.internal`:

```text
orders/
├── OrderManagement.java
└── internal/
    ├── OrderService.java
    ├── InvoiceCalculator.java
    └── StockUpdater.java
```

If all of them belong to the `orders` module, calls between them are **intra-module internal dependencies**. Spring Modulith will not create three module edges `orders → invoice`, `orders → stock`, or `orders → order-service` merely because three classes exist.

```mermaid
flowchart TD
    subgraph O["orders — a single application module"]
        OS["OrderService"]
        IC["InvoiceCalculator"]
        SU["StockUpdater"]
        OS --> IC
        OS --> SU
    end
```

A development team might recognize that invoice calculation and stock updates belong to responsibilities that should be moved to `billing` and `inventory`. However, **while all the code still sits inside `orders`**, `verify()` has no inter-module boundary to detect this mixing of responsibilities.

That is the most important inference limit of this lesson: **module-level verification rules are only as strong as the boundaries the team has declared**.

### Not Every Distinct Role Should Be Split

Conversely, having `OrderController`, `OrderService`, and `OrderRepository` together in the order placement flow is sensible. Splitting them into three application modules solely because of different technical roles can increase dependency counts, force wider public APIs, and cause business changes to ripple across modules.

Ask: "**Which business capability do these classes implement together and for what reason do they change together?**", rather than simply asking "**Do they share the Service/Repository suffix?**".

## 7. Multi-Role Packages Also Risk Over-Exposing APIs

A root package containing many `public` classes can bloat the module's default API:

```text
orders/
├── OrderManagement.java       <- API to expose
├── OrderRepository.java       <- should not be a cross-module API
├── OrderController.java       <- internal HTTP adapter
├── DefaultOrderService.java   <- internal implementation
└── OrderEntity.java           <- data model that may need to be hidden
```

In Spring Modulith, types exposed in the **base package** are treated as the module's default API, while sub-packages are generally considered internal to other modules. Therefore, move technical details into sub-packages:

```text
orders/
├── OrderManagement.java
├── OrderPlaced.java
└── internal/
    ├── web/OrderController.java
    ├── application/DefaultOrderService.java
    ├── persistence/OrderRepository.java
    └── model/OrderEntity.java
```

This solution **does not necessarily increase the module count**. It only changes which types belong to the default API versus internal implementation.

### A Named Interface Is Not a New Module

If there is a group of types to expose from a sub-package, you can use `@NamedInterface`:

```java
// src/main/java/com/example/store/orders/query/package-info.java
@org.springframework.modulith.NamedInterface("query")
package com.example.store.orders.query;
```

```java
// src/main/java/com/example/store/orders/query/OrderLookup.java
package com.example.store.orders.query;

public interface OrderLookup {
    boolean exists(String orderId);
}
```

Here `orders.query` is a **named interface** of `orders`, not an application module named `query`. If `billing` is only allowed to use this interface, the team can add a rule:

```java
// src/main/java/com/example/store/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: query"
)
package com.example.store.billing;
```

That rule governs **which API in `orders` `billing` is allowed to reference**; it does not prove that placing `OrderLookup` there is the best business choice. Approving the API contract still requires architects and code review.

### A Nested Module Is a Different Decision

If a sub-capability truly has its own boundary, Spring Modulith supports **nested application modules** explicitly declared with `@ApplicationModule` on a sub-package in supported versions.

Placing:

```java
// src/main/java/com/example/store/orders/pricing/package-info.java
@org.springframework.modulith.ApplicationModule
package com.example.store.orders.pricing;
```

has a different meaning from creating `orders.internal.pricing` or `orders.query` with `@NamedInterface`. A nested module creates a **separate module boundary**, whereas an internal package or named interface merely organizes/exposes types within the existing module. Choose a nested module only when you truly want a boundary corresponding to a specific responsibility and dependency rules.

## 8. Reading Dependencies Without Over-Inferring

`ApplicationModule.getDirectDependencies(modules)` lets you see which modules the current module directly references:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyInspectionTests {

    @Test
    void printOrderModuleDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var orders = modules.getModuleByName("orders").orElseThrow();

        orders.getDirectDependencies(modules)
                .uniqueModules()
                .map(module -> module.getIdentifier().toString())
                .sorted()
                .forEach(System.out::println);
    }
}
```

If `OrderService` uses `inventory.InventoryManagement`, one target can be `inventory`. However, from this target list **you cannot conclude**:

- Whether `orders`'s internal types have well-separated responsibilities.
- That there is only a single call to `inventory` (there may be multiple Java references to the same target module).
- That services are fully instantiated as Spring beans or that integration methods actually succeed.
- Whether the module holds too many responsibilities, if those responsibilities stay completely inside the module itself.

To know which class creates an edge, iterate through direct `ApplicationModuleDependency` items and inspect source/target types; even with that information, judging **whether the dependency should exist** still requires an agreed architectural contract.

## 9. When to Keep Together and When to Split?

Instead of mechanically applying a rule by class suffix, examine these signals:

| Design Question | Consider **keeping in the same module** when... | Consider **splitting into a separate module** when... |
| --- | --- | --- |
| Use case | Classes collaborate on one business capability | There are independent capabilities with clear contracts |
| Data | Shared data ownership and transactional invariants | Each area has its own data ownership/invariants |
| Rate of change | Classes usually change for the same reason | Two parts change independently with separate lifecycles |
| Communication | Internal calls are implementation-level | Interaction can be expressed via APIs or events |
| Dependencies | Splitting creates forced edges and cycles | Splitting makes dependency direction clearer |
| Testing | Testing together makes behavior easy to verify | One part can be tested as an independent module |

These are **design heuristics**, not an automated Spring Modulith algorithm. Some cases are nuanced: a service named `PaymentService` might perform one small step of ordering, or it might be the starting point of a true payments module. Examine business rules and data scope, not just class names.

### A Safe Refactoring Workflow

1. **Build an inventory:** print the modules recognized by `ApplicationModules.of(...)`; check which packages belong to which modules.
2. **List use cases:** identify ordering, inventory, payment, and invoicing flows; locate the data and invariants owned by each flow.
3. **Check API surface:** keep public contracts small; move implementations from the base package into `internal` where appropriate.
4. **Split boundaries with rationale:** move independent business capabilities into separate modules or nested modules as needed; avoid splitting purely by Controller/Service/Repository suffixes.
5. **Adjust communication:** replace internal implementation imports with public APIs or events where appropriate.
6. **Run verification:** update inventory tests, call `verify()`, and then run `@ApplicationModuleTest` and integration tests for affected flows.

Splitting a module can alter transaction boundaries and how modules exchange data. Do not automatically replace every synchronous call with events if the use case needs immediate results and tight transactional consistency; that is a business/runtime decision.

## 10. Writing a Quality Gate for What Can Be Checked Automatically

A good quality gate must **not overpromise beyond its scope**. The example below only verifies module structure and package placement according to design:

```java
// src/test/java/com/example/store/ModuleBoundaryContractTests.java
package com.example.store;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryContractTests {

    @Test
    void applicationModulesMatchBusinessBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        Set<String> names = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("orders", "inventory", "billing"), names);

        assertEquals("orders", modules
                .getModuleForPackage(
                        "com.example.store.orders.internal.web")
                .orElseThrow()
                .getIdentifier().toString());

        assertEquals("orders", modules
                .getModuleForPackage(
                        "com.example.store.orders.internal.persistence")
                .orElseThrow()
                .getIdentifier().toString());
    }

    @Test
    void crossModuleDependenciesRespectBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

The two tests serve two distinct purposes:

- **Inventory/ownership assertion:** The model must recognize the exact three business modules, and `orders`'s role-specific packages must belong to `orders`.
- **`verify()`:** Dependencies between recognized modules must satisfy rules—such as no cycles, no access to unexposed internals, and compliance with `allowedDependencies`.

The tests above **cannot confirm** that `OrderService` handles only ordering or that `InvoiceService` has truly been placed in the right bounded context. That assessment uses domain documentation, use-case design, code review, and business tests.

### When Does a Module List Assertion Become Too Rigid?

If the team frequently adds valid new modules intentionally, comparing against the exact `Set.of("orders", "inventory", "billing")` will fail even when the new module is valid. In that case, you can assert only that **mandatory** modules are present:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

Set<String> required = Set.of("orders", "inventory", "billing");
assertTrue(names.containsAll(required));
```

Use assertions matching the **architectural contract** approved by the team; do not turn every valid structural change into a CI failure.

## 11. Combining Static and Runtime Testing

`ApplicationModules.verify()` does not start a Spring Boot application, run a database, or trigger event flows. Therefore, coordinate layers:

| Verification Level | Question | Tool |
| --- | --- | --- |
| Structural discovery | How are modules and packages being recognized? | `ApplicationModules.of(...)` |
| Architecture verification | Do dependency edges violate boundaries? | `ApplicationModules.verify()` |
| Runtime module testing | Are module beans and behavior right in a Spring test context? | `@ApplicationModuleTest` |
| Event testing | Were events published, received, and processed? | `@ApplicationModuleTest`, `PublishedEvents`, and appropriate assertions |
| Database testing | Are queries/persistence and transactions right? | Tests with an appropriate database/testcontainer |
| Integration testing | Do modules and external systems collaborate properly? | Integration/end-to-end tests |

For example, if `OrderService` calls `OrderRepository` in the same module, `verify()` will not report an error even if the SQL query is wrong. That is not a flaw in architectural verification: database tests are what verify persistence/query behavior.

Similarly, having `OrderPlaced` declared in the API package does not prove that a payment listener consumed the event or recorded the transaction properly. You must test when the Spring context and runtime dependencies are present.

### CI Integration

Once the project has JUnit 5, Spring Modulith, and a build tool configured, run:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

Place inventory/ownership assertions and `verify()` in a mandatory CI test step. For changes involving databases or events, also run the corresponding integration tests according to your project's CI infrastructure.

**Do not use a "green CI" result to infer strong business cohesion.** CI only confirms the specific rules and tests defined; code review still needs to evaluate responsibility alignment and domain organization.

## 12. Common Diagnostic Scenarios

| Symptom | What Can Be Concluded | What to Check Next |
| --- | --- | --- |
| `orders.internal.web` and `orders.internal.persistence` both return owner `orders` | Role-specific packages belong to the same module | Is this intentional or are multiple bounded contexts mixed? |
| `verify()` passes even though `orders` holds both invoicing and stock updates | No violation detected **among recognized modules** | Review data, use cases, and business responsibilities |
| `verify()` reports `billing` uses `orders.internal.persistence` | Another module accesses internal implementation | Design an appropriate public API or named interface |
| `controller`, `service`, `repository` become modules | Root package is organized by technical role | Should it be organized by feature/bounded context? |
| A `public` class in the base package appears in module API | The type sits on the default API surface | Was exposing that type actually intended? |
| Adding `orders.internal.pricing` produces no `pricing` module | Ordinary sub-package still belongs to `orders` | Is an explicit nested module needed, or is it just an implementation group? |
| Moving code to a new module breaks `verify()` | Boundary change turned calls into cross-module dependencies | Review call direction, APIs, and data ownership |
| Structure tests pass, yet transactions or events fail | Static checks do not verify runtime | Add `@ApplicationModuleTest` and integration tests |

### Three Questions Before Concluding a Module Is Poorly Designed

1. **Data:** Which modules does the code currently belong to according to `ApplicationModules`? Where do actual dependencies run from and to?
2. **Design:** Do those classes share the same business responsibility and reason to change? Which data does the module own?
3. **Verification:** Which rules can already be written as assertions/`verify()`? Which rules must be checked via behavior, domain docs, or code review?

Distinguishing these three questions avoids a common mistake: seeing differently named classes in the same package and rushing to split modules without evidence of distinct business boundaries.

## 13. Hands-On Exercise: Distinguishing Roles from Business Boundaries

**Context:** A team is migrating from `controller`, `service`, `repository` packages to `orders`, `inventory`, `billing`. Each new module may still contain multiple implementation roles.

**Tasks:**

1. Create `com.example.store` and `StoreApplication` in the root package.
2. Organize `OrderController`, `OrderService`, and `OrderRepository` under `orders.internal.web`, `orders.internal.application`, and `orders.internal.persistence`.
3. Create `OrderManagement` in `orders`, `InventoryManagement` in `inventory`, and `InvoiceManagement` in `billing`.
4. Use `ApplicationModules.of(StoreApplication.class)` to print the module inventory and the owners of the three `orders.internal.*` packages.
5. Explain why those three packages do **not** create three application modules.
6. Try moving a `public OrderRepository` into the `orders` base package; inspect its impact on the default API surface, then move it back to `orders.internal.persistence`.
7. Write `ModuleBoundaryContractTests` and a `verify()` test. Intentionally create a reference from `billing` to `orders.internal.persistence` on a practice branch, then fix it using the exposed API.
8. Add `InvoiceCalculator` and `StockUpdater` inside `orders.internal`. Run `verify()`, then discuss why it may **not detect** mixed business responsibilities inside a single module.
9. Based on use cases, data, and dependency direction, propose whether those two responsibilities should move to `billing` and `inventory`. When refactoring, add runtime tests for related events and databases.

**Completion Criteria:**

- Read the true owner of a multi-level package without confusing role names with module names.
- Distinguish splitting implementations under `internal` from splitting off a new application module.
- Explain one concrete limitation of `verify()` when multiple responsibilities coexist inside the same module.
- Write a quality gate for technical boundaries while knowing when code review and integration tests are needed.

## 14. Self-Check Questions

1. If `OrderController`, `OrderService`, and `OrderRepository` are all in `orders`, how many modules does Spring Modulith detect solely from those three class roles?
2. Why can organizing `controller`, `service`, `repository` directly under the root create module boundaries unsuitable for a modular monolith?
3. What changes when moving a `public OrderRepository` from the `orders` base package into `orders.internal.persistence`?
4. If `orders` contains both invoice calculation and stock updates, is `verify()` guaranteed to report an error? Why or why not?
5. How do `@NamedInterface` and `@ApplicationModule` on a sub-package solve two different problems?
6. What can a `getDirectDependencies(modules)` report tell you about `orders`, and what can it not tell you about cohesion inside that module?
7. After extracting a business capability from `orders` into `billing`, which test layers are needed to protect both boundaries and runtime behavior?

## Summary

**A package containing multiple roles is not automatically a flaw, nor do multiple roles automatically create multiple application modules.** Spring Modulith discovers modules from package/annotation structure and analyzes Java type relationships. It can verify declared boundaries, but it cannot determine on its own whether a group of classes shares a cohesive business responsibility. Keeping related technical roles inside one module is sensible; split modules when justified by use cases, data ownership, and dependency direction. Use `ApplicationModules`, assertions, and `verify()` in CI for verifiable constraints, combined with **code review, `@ApplicationModuleTest`, event testing, database testing, and integration testing** to evaluate the remaining aspects.

### References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
