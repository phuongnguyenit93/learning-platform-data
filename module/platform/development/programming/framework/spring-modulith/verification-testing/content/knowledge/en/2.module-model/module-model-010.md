# The Model Derived from Code Differs from the Intended Model

A development team may agree on a crystal-clear architecture diagram: `checkout` depends on `catalog`, `notifications` only listens to events from `checkout`, and `catalog` must know nothing about the ordering workflow. Yet after several rounds of changes, the codebase may pick up an extra `import` of an internal repository, a dependency cycle, or a misplaced package. **The intended architecture** and **the architecture actually present in code** no longer match.

Spring Modulith addresses this gap by constructing `ApplicationModules` **from actual code and module detection configuration**, then verifying declared rules. However, `verify()` **cannot read intentions that exist only in documentation or in the designer's head**. To preserve an intentional architecture, we must turn those decisions into package structures, dependency constraints, and automated tests.

This lesson belongs to the **Module Model** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. It focuses on recognizing discrepancies between the **as-is** (inferred) model and **to-be** (intended) model, using `ApplicationModules` and `verify()` to prevent unwanted dependencies, and combining `@ApplicationModuleTest`, event, database, and integration tests with CI quality gates to curb regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **the actual model derived from code** from **the target model chosen by the development team**.
2. Explain why `ApplicationModules.of(...)` reflects discovered structure rather than determining optimal business boundaries on its own.
3. Classify discrepancies: **missing/extra modules**, wrong base packages, overly broad exposed APIs, reversed dependencies, internal access, or introduced cycles.
4. Turn intended architecture into concrete checks: module identifiers, package regions, named interfaces, `allowedDependencies`, and `verify()`.
5. Recognize cases where **`verify()` passes yet the model still differs from expectations**, such as a module falling outside the detection scope.
6. Organize architectural tests alongside `@ApplicationModuleTest`, event, DB, and integration tests in CI without conflating their guarantees.
7. Evaluate an architectural change before updating the baseline or loosening dependency permissions.

## 2. Two Models: As-Is and To-Be

| Perspective | **As-is** Model: Currently Inferred | **To-be** Model: What the Team Wants to Maintain |
| --- | --- | --- |
| Source of truth | Java packages, compiled types, annotations, discovery config, and type relationships | Design decisions, business responsibilities, module contracts, dependency rules |
| Question | "In the current code, which modules and edges does Spring Modulith recognize?" | "Which modules and dependency directions **should** the system have?" |
| Produced by | `ApplicationModules.of(...)` and code analysis mechanisms | The architecture/development team, encoded into checkable constraints |
| Example | `catalog → checkout` appears because a `catalog` class imports `CheckoutOperations` | `checkout → catalog` is allowed; `catalog` must stay independent of `checkout` |
| Risk | May include accidental, unapproved structure | If left only on diagrams, cannot stop drift in code |
| How to bridge the two | Inspect the model and compare against defined invariants | Enforce invariants via packages, `@ApplicationModule`, `@NamedInterface`, architectural tests, and CI |

**As-is does not equal "correct." To-be does not equal "already implemented."** They align only when existing boundaries and relationships satisfy what the team intends to protect.

### Why Is a "Discovered" Module Not Necessarily an "Intended" Module?

By default, Spring Modulith treats direct sub-packages of the application package as application module candidates. If a team places `checkout`, `catalog`, and `util` under the application package, the model may recognize `util` as a peer module even though the team only wanted two business modules.

Conversely, if `ShopApplication` is moved down into `com.example.shop.bootstrap`, sibling packages `com.example.shop.checkout` and `com.example.shop.catalog` may no longer fall within the default detection region. `verify()` can still run on **an incomplete set of modules**.

Therefore, **never treat a passing `verify()` call as sole proof that the model matches the design**. Check **which modules were discovered** as well.

## 3. Running Scenario: Online Store

Suppose the team agreed on the design:

- `catalog` owns products and stock; it provides the `CatalogQuery` query contract.
- `checkout` orchestrates order placement; it depends only on `catalog`'s API.
- `notifications` sends notifications after `checkout` emits events; it references only `checkout`'s **`events` named interface**.
- Each module's repositories and JPA entities are **internal** and must not be used directly by other modules.

**Intended** architecture:

```mermaid
flowchart LR
    N["notifications"] -->|"checkout :: events"| C["checkout"]
    C -->|"catalog (query API)"| K["catalog"]
```

This graph has clear dependency directions and no cycles.

An appropriate package structure:

```text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java
    ├── catalog/
    │   ├── CatalogQuery.java
    │   └── internal/
    │       ├── DefaultCatalogQuery.java
    │       └── persistence/
    │           ├── ProductEntity.java
    │           └── ProductRepository.java
    ├── checkout/
    │   ├── CheckoutOperations.java
    │   ├── CheckoutId.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── CheckoutCompleted.java
    │   └── internal/
    │       ├── DefaultCheckoutOperations.java
    │       └── CheckoutRepository.java
    └── notifications/
        ├── NotificationOperations.java
        └── internal/
            └── CheckoutCompletedListener.java
```

The application class sits at the shared root:

```java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under the default detection strategy, `ApplicationModules.of(ShopApplication.class)` selects the three direct sub-packages `catalog`, `checkout`, and `notifications` as three application modules.

## 4. From a Java Import to an Unwanted Edge

First, the `catalog` module provides a public API:

```java
// com/example/shop/catalog/CatalogQuery.java
package com.example.shop.catalog;

public interface CatalogQuery {
    boolean canOrder(String sku, int quantity);
}
```

The `checkout` module provides its own contract:

```java
// com/example/shop/checkout/CheckoutId.java
package com.example.shop.checkout;

import java.util.UUID;

public record CheckoutId(UUID value) {
}
```

```java
// com/example/shop/checkout/CheckoutOperations.java
package com.example.shop.checkout;

public interface CheckoutOperations {
    CheckoutId submit(String sku, int quantity);
}
```

`checkout`'s implementation calls `catalog`'s API:

```java
// com/example/shop/checkout/internal/DefaultCheckoutOperations.java
package com.example.shop.checkout.internal;

import com.example.shop.catalog.CatalogQuery;
import com.example.shop.checkout.CheckoutId;
import com.example.shop.checkout.CheckoutOperations;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class DefaultCheckoutOperations implements CheckoutOperations {

    private final CatalogQuery catalog;

    DefaultCheckoutOperations(CatalogQuery catalog) {
        this.catalog = catalog;
    }

    @Override
    public CheckoutId submit(String sku, int quantity) {
        if (!catalog.canOrder(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Illustrates module relationships; order persistence/transactions are not implemented.
        return new CheckoutId(UUID.randomUUID());
    }
}
```

The actual dependency **`checkout → catalog`** now matches the intended model.

### A Small Change Makes As-Is Diverge from To-Be

A developer wants to "check recently placed orders to forecast stock" and makes a class in `catalog` reference `CheckoutOperations`:

```java
// com/example/shop/catalog/internal/BadStockForecast.java
package com.example.shop.catalog.internal;

import com.example.shop.checkout.CheckoutOperations;

// INTENTIONALLY ILLUSTRATES WRONG DEPENDENCY DIRECTION.
class BadStockForecast {

    private final CheckoutOperations checkouts;

    BadStockForecast(CheckoutOperations checkouts) {
        this.checkouts = checkouts;
    }
}
```

`CheckoutOperations` belongs to `checkout`'s base package, so Java compiles and the target type is a public API. However, the `catalog` module now has a new edge **`catalog → checkout`**, while `checkout` already depends on `catalog`.

```mermaid
flowchart LR
    C["checkout"] -->|"CatalogQuery"| K["catalog"]
    K -->|"CheckoutOperations (new)"| C
```

**Result:** the as-is model forms a two-module cycle. Having the new edge go through a public API does not fix the issue because **the dependency direction and cycle** still conflict with to-be. `ApplicationModules.verify()` can detect this cycle.

**How to fix:** move forecasting or orchestration responsibility to an appropriate module; provide a query contract owned by the right module if needed; avoid letting `catalog` know the entire `checkout` workflow just to read data.

## 5. Another Discrepancy: Java Public Yet Modulith Internal

Another discrepancy arises when `checkout` directly calls `catalog`'s JPA repository.

Suppose the internal package has an interface declared `public`:

```java
// com/example/shop/catalog/internal/persistence/ProductRepository.java
package com.example.shop.catalog.internal.persistence;

public interface ProductRepository {
    long countInStock(String sku);
}
```

And a `checkout` class imports it:

```java
// com/example/shop/checkout/internal/BadCheckoutService.java
package com.example.shop.checkout.internal;

import com.example.shop.catalog.internal.persistence.ProductRepository;

// INTENTIONALLY VIOLATES MODULE BOUNDARIES.
class BadCheckoutService {
    private final ProductRepository products;

    BadCheckoutService(ProductRepository products) {
        this.products = products;
    }
}
```

Java allows importing this `public` type, yet `ProductRepository` sits inside an internal sub-package of the `catalog` module. Under default **closed** application modules, this is not a public API usable by other modules.

| Question | Result |
| --- | --- |
| Can the Java code compile? | Yes, assuming classes and dependencies are available |
| Is `checkout` allowed to depend on `catalog`'s API? | Potentially yes, depending on `allowedDependencies` |
| Is `ProductRepository` an API of `catalog`? | **No** by default |
| What should `verify()` detect? | Cross-module internal access |
| How to fix it? | Keep the repository in `catalog.internal`; put required query logic into `catalog.CatalogQuery` |

**Do not move the entire repository to the base package just to turn the test green.** That alters **the intended model** in a way that leaks implementation instead of fixing **actual code** to match the design.

## 6. Discrepancies Can Lie in the *Module Set*, Not Only Edges

There are cases with **zero bad imports** where as-is still differs from to-be.

### 6.1. Missing Modules Due to Misplaced Startup Class Package

```text
com.example.shop
├── bootstrap/
│   └── ShopApplication.java  (package com.example.shop.bootstrap)
├── catalog/
├── checkout/
└── notifications/
```

When calling `ApplicationModules.of(ShopApplication.class)`, the default root is `com.example.shop.bootstrap`. The three sibling packages do not lie under that root and risk not being recognized as application modules.

A test calling only `modules.verify()` may report no errors about expected edges because it is verifying **a model missing nodes**. The fix is usually placing the application class in an appropriate shared package or configuring root packages explicitly, then verifying the discovered module set.

### 6.2. Extra Module Due to a Sibling Technical Package

```text
com.example.shop
├── ShopApplication.java
├── catalog/
├── checkout/
├── notifications/
└── common/
    ├── Strings.java
    └── ClockProvider.java
```

Under the default strategy, `common` can also become an application module. If the to-be design has only three business modules, the as-is model already has **one extra node**. This does not necessarily trigger a `verify()` violation if `common` causes no cycles and references are valid.

Review `common`'s responsibility, package layout, or detection strategy. Do not assume by default that every technical package ought to be an independent business application module.

### 6.3. Out-of-Root Module Not Yet Included in the Model

A multi-project build may have `com.vendor.shipping` on the classpath while `ShopApplication`'s root is `com.example.shop`. If the development team considers `shipping` an application module, bring that package into discovery sources via `@Modulithic(additionalPackages = ...)` or `ApplicationModuleSourceFactory`, depending on organization.

**Having classes on the classpath does not mean the package has been selected as a module.** Confirm with `getModuleByName(...)` or `getModuleForPackage(...)` after building `ApplicationModules`.

### 6.4. Sub-package Becoming an Unintended API

Packages `checkout.events` or `catalog.api` do not automatically become public APIs by name alone. When someone adds `@NamedInterface` to a sub-package containing many types, the module's exposed surface may become wider than designed. Conversely, if a named interface is missing, a consumer valid by design may be rejected by `verify()`.

This is a discrepancy in **contract surface**, not module count.

## 7. Classifying Drift Across Independent Dimensions

| Discrepancy Type | As-Is Example | Check to Have | Adjustment Direction |
| --- | --- | --- | --- |
| **Missing module** | `notifications` does not appear | Assertions on module names/packages | Fix root or detection strategy |
| **Extra module** | `common` treated as a module | Exact comparison of identifier set | Review packages/discovery |
| **Wrong module owning a type** | `CheckoutRepository` moved into `catalog.internal` | `getModuleByType(...)` or `getModuleForPackage(...)` | Move type back to owning responsibility region |
| **API too narrow** | Shared event sits in an unexposed sub-package | `verify()` with real consumers | Declare an intentional named interface |
| **API too wide** | Entity/JPA repository placed in base package or whole module opened | Review APIs/named interfaces; add custom policy if needed | Narrow contract and re-partition |
| **Edge in wrong direction** | `catalog → checkout` | `allowedDependencies`, `verify()`, and graph review | Fix orchestration/contract location |
| **Internal access** | `checkout → catalog.internal.ProductRepository` | `verify()` | Use `catalog`'s query API |
| **Cycle** | `checkout → catalog → checkout` | `verify()` | Remove reverse edge, split responsibilities |
| **Missing behaviorally required edge** | Listener no longer receives event yet model remains valid | Event/integration testing | Fix publish/subscribe logic or test fixtures |

The last two rows are critical to distinguish: `verify()` can detect **violating edges** in the model, yet cannot on its own guarantee that a business flow **exists or succeeds**.

## 8. Turning the Intended Model into Testable Rules

Describe the design in four condition groups:

1. **Expected module set:** `catalog`, `checkout`, `notifications`, without accidentally spawning unintended technical modules.
2. **Package/type ownership:** `catalog.internal.persistence` belongs to `catalog`; `checkout.events` belongs to `checkout`.
3. **Exposed API:** default API in the base package; `checkout.events` exposed separately under the name `events`; repositories and entities remain internal.
4. **Permitted dependency directions:** `checkout` needs only `catalog`; `notifications` needs only `checkout :: events`; no cycles allowed.

Conceptually, let:

```text
V_actual  = set of discovered application modules
E_actual  = set of dependency edges derived from Java types
V_expect  = set of modules accepted by the design team
E_allow   = set of edges/interfaces permitted by the team

Goal:
  V_actual == V_expect       (if the project wants to freeze the exact module set)
  E_actual is within E_allow
  E_actual forms no cycles
  Cross-module target types belong to valid APIs
```

In some projects, `E_allow` is a **maximum allowlist**, not a list of mandatory edges. If `checkout` no longer uses `catalog`, verification does not necessarily fail merely because `allowedDependencies` still permits `catalog`. To require that a relationship or behavior exist, write **dedicated assertions or business tests**.

### To-Be Can Evolve Intentionally

The intended model is not immutable forever. When extracting a new module, changing contracts, or switching from synchronous calls to events, the team can **review and approve the architectural change** and then update constraints. What matters is knowing whether a change is a **design decision** or merely **tweaking tests to legitimize a new import**.

## 9. Constraining Dependency Direction with @ApplicationModule

In the to-be example, `checkout` may only use `catalog`'s default API:

```java
// com/example/shop/checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.example.shop.checkout;
```

`notifications` only uses `checkout`'s events:

```java
// com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "checkout :: events"
)
package com.example.shop.notifications;
```

Meanwhile, `catalog` should have no outgoing dependencies on the other business modules in the example. One option is to explicitly allow no module dependencies:

```java
// com/example/shop/catalog/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {}
)
package com.example.shop.catalog;
```

This illustrates **an explicitly declared empty list**. Per current Spring Modulith Javadoc, `allowedDependencies = {}` **disallows dependencies on other application modules**, unlike leaving the annotation's default value (no explicit restriction). Any **shared modules** configured by the application remain a special case to consider. If to-be requires `catalog` to have zero outgoing dependencies completely, you can add a direct assertion on the actual graph to enforce a stricter invariant.

### Why Does allowedDependencies Not Mean Every Import Is Valid?

Even when `checkout` is allowed to depend on the `catalog` module, it still **must not** access `catalog.internal.persistence.ProductRepository` under default closed modules. Two questions must be answered independently:

- **Which modules/interfaces may the source module use?** — governed by `allowedDependencies` when declared.
- **Does the target type belong to an exposed API of that module?** — determined by base packages, named interfaces, and module type.

If a module does not declare `allowedDependencies`, this explicit restriction rule does not apply; that does not disable rules on internal APIs or cyclic dependencies.

## 10. Declaring Named Interfaces Matching the Intended Contract

The `CheckoutCompleted` event is exposed by the `checkout` module, yet does not reside directly in the base package:

```java
// com/example/shop/checkout/events/CheckoutCompleted.java
package com.example.shop.checkout.events;

import java.util.UUID;

public record CheckoutCompleted(UUID checkoutId, String customerId) {
}
```

Declare the sub-package as a named interface:

```java
// com/example/shop/checkout/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.checkout.events;
```

The `notifications` module can listen to the event:

```java
// com/example/shop/notifications/internal/CheckoutCompletedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.checkout.events.CheckoutCompleted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class CheckoutCompletedListener {

    @EventListener
    void on(CheckoutCompleted event) {
        // Illustration: send notification; email interaction not implemented.
    }
}
```

At the **static** dependency level, `notifications` references an event type belonging to `checkout`, so the edge is **`notifications → checkout`**. At runtime, the event can be published from `checkout` to `notifications`'s listener in the opposite direction. Do not confuse **event flow** with **dependency graph** when comparing as-is and to-be.

A named interface ensures the event type is **exposed for architectural referencing**, not that the event is published, the listener receives it, transactions commit, or retries work. That is the job of event/integration tests.

## 11. First Test: Preventing Missing or Extra Modules

A subtle mistake is **`verify()` running on the wrong scope**. Therefore, we need a test confirming that the module set **matches to-be**, rather than only asking "does some module exist?"

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleModelContractTest {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void discoversExactlyTheIntendedModules() {
        Set<String> actual = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog", "checkout", "notifications"), actual);
    }

    @Test
    void mapsPackageToItsIntendedOwner() {
        var catalog = modules.getModuleForPackage(
                "com.example.shop.catalog.internal.persistence"
        ).orElseThrow();

        assertEquals("catalog", catalog.getIdentifier().toString());
        assertEquals("com.example.shop.catalog",
                catalog.getBasePackage().getName());

        assertTrue(modules.getModuleByName("checkout").isPresent());
    }

    @Test
    void catalogHasNoOutboundModuleDependencies() {
        var catalog = modules.getModuleByName("catalog").orElseThrow();

        assertTrue(catalog.getDirectDependencies(modules).isEmpty());
    }

    @Test
    void enforcesModuleBoundaries() {
        modules.verify();
    }
}
```

**Four checks protect four different things:**

1. `discoversExactlyTheIntendedModules()` catches both **missing modules** and **extra modules**. If a new module is added intentionally, the team must update the expected list after review.
2. `mapsPackageToItsIntendedOwner()` confirms internal packages belong to the right module. When detection config changes or nested modules are introduced, the assertion alerts on ownership shifts.
3. `catalogHasNoOutboundModuleDependencies()` confirms **there are actually no outgoing edges** from `catalog`, even if a shared module configuration is added later.
4. `enforcesModuleBoundaries()` verifies dependency rules on the discovered model.

The APIs `stream()`, `getIdentifier()`, `getModuleForPackage(...)`, `getBasePackage()`, and `verify()` exist in modern Spring Modulith releases; check your project's version if APIs differ. The snippet assumes the corresponding business classes exist and are on the classpath.

### When Should You Not Assert Every Exact Module?

A plugin platform may allow adding modules dynamically via `ApplicationModuleSourceFactory`. In that case, strict equality on the name set may be too rigid. You can replace it with:

- **A mandatory core module set** that must exist, such as `catalog`, `checkout`, and `notifications`.
- **Naming and root package rules** for plugin-contributed modules.
- **Architectural verification** applied across all currently discovered modules.

Still, relaxing the test should be a design decision; if the team genuinely wants a fixed module set, a set-equality assertion on names is a useful quality gate.

## 12. Second Test: Verifying Actual Dependencies

`ApplicationModules.verify()` is Spring Modulith's architectural check. It examines core rule groups:

| Rule | Scope Protected | Invalid Example |
| --- | --- | --- |
| No **cycles between application modules** | Dependency graph must be acyclic | `checkout → catalog → checkout` |
| No access to **internal types** of another module | Cross-module edges must target valid APIs | `checkout` imports `catalog.internal.ProductRepository` |
| Comply with **`allowedDependencies`** when declared | Source module uses only permitted modules/interfaces | `checkout` imports `notifications.NotificationOperations` |

Example standalone test, if the team wants CI to surface error causes clearly:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void architectureMatchesDeclaredConstraints() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` throws an error when violations are found. If you need to collect and inspect the list before deciding to fail, modern APIs also support `detectViolations()`:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.detectViolations().throwIfPresent();
```

Do not filter out all violations by default just to keep the pipeline green. Temporarily ignoring a legacy violation requires a documented reason, clear scope, and remediation plan. Any filter must avoid hiding new architectural errors.

### Critical Gap: `verify()` Does Not Know *Required* Edges

If `notifications` removes its listener and stops referencing `CheckoutCompleted`, the edge `notifications → checkout` can vanish. That **does not necessarily fail `verify()`**, because having fewer dependencies usually violates no architectural rules.

Yet if the business requires sending a notification whenever checkout completes, this is a **behavioral regression**. An event/integration test is needed to verify:

- `checkout` actually publishes `CheckoutCompleted` under the right conditions;
- `notifications`'s listener is invoked;
- expected side effects (such as an email send request) occur;
- transactions, error handling, and retries are tested if required by the system.

Thus, "the graph has no invalid edges" and "behavior has all required links" are **two different assertions**.

## 13. Visually Confirming the Inferred Model

When joining a project, the first step is to **print the model** and compare it against the architecture diagram the team uses.

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);

// Inspect direct dependencies of the checkout module when diagnosing.
var checkout = modules.getModuleByName("checkout").orElseThrow();
System.out.println(checkout.getDirectDependencies(modules));
```

Per the Spring Modulith API, `getDirectDependencies(...)` lets you inspect direct dependencies detected by the model. Avoid turning the `toString()` output of this into a brittle character-by-character snapshot test; for stable verification, prefer assertions on identifiers, packages, and architectural rules.

### As-Is / To-Be Reconciliation Workflow

```mermaid
flowchart TD
    A["1. Document intended boundaries and contracts"]
    B["2. Build ApplicationModules from actual code"]
    C["3. Compare module set, base packages, APIs"]
    D["4. Verify edges and cycles with verify()"]
    E{"Any discrepancy?"}
    F["5. Classify: code bug, discovery issue, or design change"]
    G["6. Fix code/config; update tests after review"]
    H["7. Run module, event/DB/integration tests"]
    I["8. CI quality gate"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> G --> B
    E -->|"No"| H --> I
```

**Do not automatically edit the design on paper to match the code.** The purpose of the classification step is to determine what is wrong: the new code structure, the discovery config, or the target model itself needing intentional adjustment.

## 14. When Is Changing the Intended Model Reasonable?

A legitimate refactor may introduce a new module, rename an interface, or change dependency direction. For example, the team decides to extract pricing into a separate `pricing` module to avoid sharing logic through `catalog.internal`.

The change can proceed in sequence:

1. **Propose design:** add `pricing` to the to-be diagram, defining responsibilities and APIs.
2. **Choose package:** create `com.example.shop.pricing` as the base package, keeping implementation in `pricing.internal`.
3. **Specify dependencies:** `checkout` is allowed to depend on `catalog` and `pricing` if genuinely needed.
4. **Move code:** relocate pricing logic and tests to the new owning module.
5. **Update assertions:** add `pricing` to the reviewed expected module list.
6. **Run `verify()`:** ensure no internal access or dependency cycles appear.
7. **Run behavior tests:** confirm pricing results, transactions, and checkout flow remain right.

With agreement and test evidence, **changing to-be is architectural evolution**. Conversely, simply adding `pricing` to `allowedDependencies` because a new import appeared without design review is **legitimizing drift**.

### Opening a Module Can Mask Discrepancies

Spring Modulith supports **open application modules**, which can allow access to more internal types. This feature helps in some legacy codebase migration scenarios, yet if to-be aims for closed modules, switching to open just to dodge `verify()` errors weakens the exact goal you meant to protect.

Do not apply `@NamedInterface` to every internal package or move every repository to the base package as a quick verification fix. Expose **only genuinely needed contracts**, not entire implementation layers.

## 15. What Gap Does @ApplicationModuleTest Fill?

`ApplicationModules` and `verify()` focus on **structural modeling**. `@ApplicationModuleTest` tests **one module in a Spring Test context** and can verify integration behaviors within an appropriate scope.

Example test for the `checkout` module:

```java
package com.example.shop.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CheckoutModuleIntegrationTest {

    @Test
    void moduleContextStarts() {
        // Add business outcome assertions once beans and fixtures are complete.
    }
}
```

If `checkout` uses `CatalogQuery` from `catalog`, a module-scoped test may need to mock that contract or widen bootstrap scope depending on `@ApplicationModuleTest`'s mode. The model detecting the right dependency does not mean every external bean is automatically loaded in every test configuration.

| Required Guarantee | Suitable Check |
| --- | --- |
| Right modules and packages match design | Assertions on `ApplicationModules` |
| No invalid edges, internal access, or cycles | `ApplicationModules.verify()` |
| A module bootstraps with required beans | `@ApplicationModuleTest` |
| Events are published and listeners react properly | Event / module integration testing |
| Transactions and repositories update data properly | Database / transaction testing |
| End-to-end use cases across modules produce right results | Appropriate integration / end-to-end tests |

An architecture completely valid at the package level can still suffer database bugs or emit events at the wrong time. Conversely, a working end-to-end flow does not prove every `import` respects module public APIs.

## 16. Designing CI Quality Gates Against Architecture Drift

Running `verify()` alone is a good start, yet to **prevent drifting from the agreed architecture**, include at least two structural check groups:

1. **Model contract test:** confirms expected modules, package ownership, and key invariants.
2. **Dependency verification test:** invokes `verify()` to check internals, `allowedDependencies`, and cycles.

Then supplement with **module integration tests**, event tests, and database tests according to risk.

```mermaid
flowchart TD
    A["Pull request with code changes"]
    B["Compile + run architectural tests"]
    C{"Right module set / ownership?"}
    D{"verify() passes?"}
    E["Module, event, and DB/integration tests"]
    F{"All quality gates pass?"}
    G["Allow merge per workflow"]
    X["Block merge: fix drift or submit design change for review"]
    A --> B --> C
    C -->|"No"| X
    C -->|"Yes"| D
    D -->|"No"| X
    D -->|"Yes"| E --> F
    F -->|"No"| X
    F -->|"Yes"| G
```

Example commands for projects with configured builds:

```bash
# Maven Wrapper:
./mvnw test

# Or Gradle Wrapper:
./gradlew test
```

On Windows, use `mvnw.cmd` or `gradlew.bat`. In projects splitting multiple test suites, make sure architectural tests are in the **mandatory pre-merge** group and not skipped by CI configuration.

### Avoid Two Ways of Creating a False Sense of Security

- **Automatically generating the expected list from code on every test run.** If the expected model is rebuilt from the actual model during execution, the comparison cannot detect drift.
- **Suppressing all `verify()` errors because the project still has legacy code.** If certain violations must be temporarily tolerated, isolate them, document the reason, set a time limit, and forbid new violations from being added.

Especially when switching to explicit module detection, make sure unannotated modules do not **accidentally vanish from scope**. A "smaller" model is not necessarily a "cleaner" model.

## 17. Practice Exercise: Three Different Drift Scenarios

Given the application:

```text
com.acme.travel
├── TravelApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── events/
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── BookingConfirmed.java
│   └── internal/
│       ├── BookingService.java
│       └── BookingRepository.java
├── payment/
│   ├── PaymentOperations.java
│   └── internal/PaymentAdapter.java
├── notification/
│   └── internal/BookingConfirmedListener.java
└── common/
    └── StringUtils.java
```

**To-be** design:

- Only three business modules: `booking`, `payment`, `notification`.
- `booking` depends on `payment`'s default API.
- `notification` depends only on `booking :: events`.
- `payment` must not depend back on `booking`.
- Each module's repositories and adapters must remain internal.

### Questions

1. With the default detection strategy, how might the **as-is** module set differ from to-be even with zero bad imports?
2. If `payment.internal.PaymentAdapter` imports `booking.BookingOperations`, which new edge appears? What risk does it create since `booking` already depends on `payment`?
3. If `notification` references `booking.internal.BookingRepository` and the repository is declared `public`, can Java compile? Which violation type must `verify()` report?
4. If `@NamedInterface("events")` is removed, how is the listener referencing `BookingConfirmed` affected?
5. If `TravelApplication` is moved into `com.acme.travel.bootstrap`, why might a test calling only `verify()` be insufficient to protect to-be?
6. If `BookingConfirmedListener` is deleted yet `verify()` still passes, which test type must detect that the notification requirement is broken?
7. Sketch two independent architectural tests that protect (a) the module set and (b) dependency rules.

### Suggested Answers

1. `common` is a direct sub-package under the application root, so it can be inferred as a fourth application module. Review package responsibilities or the detection strategy.
2. Adds `payment → booking`, while `booking → payment` already exists. These two edges form a **cycle** conflicting with the design.
3. Java may allow it because the type is `public`, yet Spring Modulith under default closed modules treats it as **cross-module internal type access**.
4. `BookingConfirmed` sits in sub-package `booking.events` and is no longer exposed as a named interface; the listener from `notification` referencing it can violate boundaries.
5. The detection root shifts to `com.acme.travel.bootstrap`; sibling packages can be missed. Calling `verify()` alone does not guarantee the expected modules actually exist.
6. **Event/integration testing** verifies event publishing and handling, notification side effects, and required transaction conditions.
7. The first test compares discovered identifiers against the approved set, e.g., `{"booking", "payment", "notification"}` after adjusting `common` appropriately; the second calls `ApplicationModules.of(TravelApplication.class).verify()` with design-aligned dependency restriction annotations.

### Extension Exercise

The team decides to extract a `fraud` module for transaction screening. Describe **the intentional changes required**: new base package, `fraud`'s API, dependency direction from `booking` or `payment` to `fraud`, updating `allowedDependencies`, updating the identifier set in tests, and re-running transaction tests.

**Critical reflection question:** "The `verify()` test passed, so architecture drift definitely does not exist"—where is this conclusion wrong? Point out at least two discrepancies beyond what `verify()` alone can prove.

## 18. Review Checklist Before Accepting an Architectural Change

- [ ] **To-be** is clearly documented with its modules, responsibilities, and contracts.
- [ ] **As-is** is built from the right classpath, application root, and detection strategy.
- [ ] The module set is completely discovered; no unintended or missing modules.
- [ ] Base packages and sub-packages accurately reflect **owning modules**.
- [ ] Public APIs include only needed contracts; repositories/entities/adapters remain internal.
- [ ] Named interfaces are declared on the right packages and match the names consumers use.
- [ ] All cross-module edges point in the right direction and comply with `allowedDependencies`.
- [ ] No direct or indirect cyclic dependencies exist.
- [ ] An `ApplicationModules.of(...).verify()` test runs in CI.
- [ ] Tests verifying module set/ownership do not auto-update expected values from actuals.
- [ ] `@ApplicationModuleTest` and event, database, and integration tests protect mandatory behaviors.
- [ ] To-be changes are reviewed before adjusting baselines or granting additional dependency permissions.

**Remember:** **Spring Modulith describes the architecture present in code; it does not guess the business architecture the team intends.** Translate to-be into package boundaries, public APIs, named interfaces, `allowedDependencies`, and module-set assertions. Combine them with `verify()` and runtime tests in CI to catch both **structural violations** and **behavioral regressions**.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
