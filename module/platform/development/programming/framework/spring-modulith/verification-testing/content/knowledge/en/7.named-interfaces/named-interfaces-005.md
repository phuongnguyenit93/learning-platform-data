# Verifying that other modules only use named interfaces

In Spring Modulith, **defining a named interface** is the step of exposing part of an application module's API; **verifying that other modules only use that named interface** is the step of ensuring source code dependencies go strictly through the permitted API surface. Both sides must cooperate:

- The **providing** module declares `@NamedInterface("pricing")` to expose the types belonging to the `pricing` interface.
- The **consuming** module declares `@ApplicationModule(allowedDependencies = "catalog::pricing")` to restrict its own dependency permissions.
- An `ApplicationModules.of(...).verify()` test verifies these architectural rules, catching consuming modules that reference internal types or other unpermitted parts of the API.

This lesson belongs to the **Named interfaces** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The focus is turning architectural boundaries into automated verification, combining `@ApplicationModuleTest`, event tests, database tests, integration tests, and CI quality gates to prevent invalid dependencies as well as regressions.

**Verification scope:** "Only using named interfaces" means that **static dependencies between application modules** must target types exposed in permitted named interfaces. It does not mean Spring Modulith intercepts every runtime call, prohibits reflection, or guarantees that business logic behaves correctly.

## 1. The verification model: who provides, who consumes?

Suppose an e-commerce system has:

- `catalog`: owner of pricing information, product data store, and pricing rules.
- `checkout`: needs to look up prices to create orders.
- `shipping`: may receive events from catalog but has no involvement in price lookup logic.

The application has `ShopApplication` annotated with `@SpringBootApplication` in the `com.example.shop` package. With default module detection, direct subpackages `catalog`, `checkout`, and `shipping` are application modules.

```text
com.example.shop
├── ShopApplication.java
├── catalog/
│   ├── CatalogAdministration.java     ← default API of catalog
│   ├── api/
│   │   ├── pricing/
│   │   │   ├── package-info.java      ← @NamedInterface("pricing")
│   │   │   ├── PriceQueries.java
│   │   │   └── PriceQuote.java
│   │   └── events/
│   │       ├── package-info.java      ← @NamedInterface("events")
│   │       └── PriceChanged.java
│   └── internal/
│       ├── PriceRepository.java
│       └── DefaultPriceQueries.java
├── checkout/
│   ├── package-info.java              ← allowedDependencies = "catalog::pricing"
│   └── CheckoutPricingService.java
└── shipping/
    └── ...
```

Dependency paths to distinguish:

| Dependency from `checkout` | Which part of `catalog` does the type belong to? | Expected outcome |
| --- | --- | --- |
| `catalog.api.pricing.PriceQueries` | Named interface `catalog::pricing` | **Allowed** |
| `catalog.api.pricing.PriceQuote` | Named interface `catalog::pricing` | **Allowed** |
| `catalog.api.events.PriceChanged` | Named interface `catalog::events` | **Rejected** when `checkout` only permits `catalog::pricing` |
| `catalog.CatalogAdministration` | Default API (*unnamed interface*) | **Rejected** with the same configuration |
| `catalog.internal.PriceRepository` | Internal part, not exposed | **Rejected** in a closed module |

**Key takeaway:** A type can belong to an exposed API of `catalog` and **still be forbidden to `checkout`** if `checkout` only declares permission for a different named interface. Therefore, you must check both the **provider-side API** and **consumer-side permissions**.

## 2. Step 1 — Properly expose the types of the named interface

In Spring Modulith, `public` types in the root package of a **closed application module** belong to the default API; types in subpackages are internal by default unless exposed through a named interface or equivalent configuration mechanism.

To expose the price query types, place `package-info.java` inside `com.example.shop.catalog.api.pricing`:

```java
// src/main/java/com/example/shop/catalog/api/pricing/package-info.java

/**
 * Price lookup API for other business modules.
 *
 * <p>Exposes only the lookup contract and quote data.
 * Does not expose entities, repositories, or internal pricing formulas.
 */
@org.springframework.modulith.NamedInterface("pricing")
package com.example.shop.catalog.api.pricing;
```

Two public types in that package:

```java
// PriceQuote.java
package com.example.shop.catalog.api.pricing;

import java.math.BigDecimal;
import java.util.Currency;

/** Minimal quote data for checkout to create orders. */
public record PriceQuote(
        String sku,
        BigDecimal amount,
        Currency currency
) {}
```

```java
// PriceQueries.java
package com.example.shop.catalog.api.pricing;

import java.util.Optional;

public interface PriceQueries {
    Optional<PriceQuote> findBySku(String sku);
}
```

Although `PriceQueries` is a Java `interface`, the named interface `catalog::pricing` **does not consist of just a single Java interface**. It represents the group of public types inside the marked package, including `PriceQuote`. Implementations `DefaultPriceQueries`, repositories, and entities in `catalog.internal` must not slip into the exposed contract.

Another package can separately declare `@NamedInterface("events")`. In that case, `catalog::events` is **a distinct API set**; exposing `events` does not automatically grant `checkout` permission to use it.

## 3. Step 2 — Allow the consuming module to depend only on the selected API

In `checkout`, place the rule in `package-info.java` at the module's root package:

```java
// src/main/java/com/example/shop/checkout/package-info.java

@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::pricing"
)
package com.example.shop.checkout;
```

The syntax **`catalog::pricing`** consists of the providing module name (`catalog`) and the named interface name (`pricing`). This value is completely distinct from the Java import `com.example.shop.catalog.api.pricing.PriceQueries`: the first describes **dependency permission**, while the second is an **actual code dependency**.

The consuming module's service:

```java
// CheckoutPricingService.java
package com.example.shop.checkout;

import com.example.shop.catalog.api.pricing.PriceQueries;
import com.example.shop.catalog.api.pricing.PriceQuote;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CheckoutPricingService {

    private final PriceQueries prices;

    public CheckoutPricingService(PriceQueries prices) {
        this.prices = prices;
    }

    public Optional<PriceQuote> quoteFor(String sku) {
        return prices.findBySku(sku);
    }
}
```

Spring can inject a bean implementing `PriceQueries` located in `catalog.internal` through the public interface. The **referenced type** on `checkout`'s side is `PriceQueries`, so the consuming module does not need to import the implementation class.

```mermaid
flowchart LR
    subgraph C["catalog — providing module"]
        P["pricing: PriceQueries, PriceQuote"]
        E["events: PriceChanged"]
        I["internal: PriceRepository, DefaultPriceQueries"]
        R["default API: CatalogAdministration"]
        I -->|"implements"| P
    end
    subgraph H["checkout — consuming module"]
        S["CheckoutPricingService"]
    end
    S -->|"allowed: catalog::pricing"| P
    S -. "not allowed: catalog::events" .-> E
    S -. "not exposed" .-> I
    S -. "outside allowedDependencies" .-> R
```

Declaring `allowedDependencies` specifies the **list of permitted dependency relationships between application modules**. When `checkout` needs another module, you must evaluate and explicitly declare the exact API required, rather than deleting the constraint to make a test pass.

### Distinguishing commonly confused configurations

| Configuration on `checkout` | Permissions regarding `catalog` |
| --- | --- |
| `allowedDependencies = "catalog::pricing"` | Only the `pricing` named interface |
| `allowedDependencies = { "catalog::pricing", "catalog::events" }` | The two listed named interfaces |
| `allowedDependencies = "catalog"` | `catalog`'s default API, **not equivalent to** all named interfaces |
| No `allowedDependencies` declared | Dependency targets are not restricted by this list; must still obey exposed APIs of closed modules |

For example, if `checkout` genuinely needs the `PriceChanged` event type, the proper fix is to evaluate event consumption and add `catalog::events` to the list. If there is no need, importing `PriceChanged` is a violation to remove.

## 4. Step 3 — Write an architecture test runnable in CI

Place the JUnit test in the package containing the application's startup class so Spring Modulith identifies the root of the module model:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void checkoutOnlyUsesPublishedModuleInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is an **architecture test for the entire application module model** discovered from `ShopApplication`; the method name merely describes the test's intent and does **not** limit `verify()` to checking only `checkout`. If a violation is detected in `checkout` or another module, the test will fail.

The project requires the appropriate Spring Modulith and JUnit dependencies to compile and run tests. `verify()` analyzes module structure and dependencies, including:

1. **API access:** other modules must not reference types in unexposed internal subpackages of a **closed module**.
2. **`allowedDependencies` rules:** if a consuming module restricts dependencies, it must not reference modules or named interfaces outside the list.
3. **Dependency cycles:** dependency relationships between application modules must not form invalid architectural cycles.

`verify()` is well-suited as a **fast quality gate** because it does not need to boot the full Spring Boot application context or connect to a database to analyze structural dependencies. However, it does not test return values from `PriceQueries`, event publishing, or transactions.

### Sequence to verify valid and invalid behavior

Use the table below during practice. To avoid mixing causes, change only **one** dependency at a time and re-run `ModulithArchitectureTest`:

| Experiment | Temporary change | Expectation |
| --- | --- | --- |
| **A — Baseline** | `checkout` imports only `PriceQueries` and `PriceQuote` | PASS if remaining modules are also valid |
| **B — Accessing internal** | `checkout` imports `catalog.internal.PriceRepository` | FAIL due to depending on an unexposed part |
| **C — Using another named interface** | `checkout` imports `catalog.api.events.PriceChanged` | FAIL due to exceeding `allowedDependencies` |
| **D — Using default API** | `checkout` imports `catalog.CatalogAdministration` | FAIL because the default API is not in the allowlist |
| **E — Removing API marker** | Temporarily remove `@NamedInterface("pricing")`, keep `checkout` code unchanged | FAIL: `pricing` package is no longer an exposed API of the closed module |
| **F — Proper fix** | Restore `@NamedInterface`, keep `catalog::pricing`, remove all invalid references | PASS if no other violations exist |

In experiment B, to observe an **architectural error instead of a compilation error**, the imported internal type must have suitable Java visibility (e.g., `public`). Do not make a real repository public in production code; you can use a simulated public internal type strictly for practice, then remove the test code.

In experiment E, the `catalog::pricing` reference also ceases to match any exposed named interface. **Do not rely on a hardcoded error message string**, as violation formatting may vary across library versions. Cross-check the report against the dependency path, providing module, and `allowedDependencies`.

### A clear violation example

```java
// DO NOT KEEP THIS IN MAIN CODE
package com.example.shop.checkout;

import com.example.shop.catalog.internal.PriceRepository;

// Suppose PriceRepository is public so Java allows the import.
// When checkout actually references this type, architectural verification
// must detect that checkout is using an internal part of catalog.
```

Merely adding an **unused** `import` line might not create a dependency recognized by the analysis tool in the way you expect. During experiments, actually use the type in a signature, field, constructor, or call site to create a clear dependency relationship:

```java
// Illustrates the effect of an invalid dependency; requires PriceRepository to be public.
private final PriceRepository repository;
```

After each trial, **restore valid code** before returning tests to CI. Never leave intentionally failing branches in the project's default test suite.

## 5. Classifying failures to fix the root cause

A failing verification does not necessarily mean `@NamedInterface` is missing. Identify whether the invalid dependency stems from **API exposure**, **consumption permission**, or **dependency direction design**.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `checkout` references `catalog.internal.*` | Using implementation/entity/repository across modules | Provide an operation/DTO in `catalog::pricing`, keep repositories in `catalog` |
| `checkout` references `catalog.api.events.*` | The `events` interface is exposed but not yet permitted | Remove the dependency or add `catalog::events` if justified by business needs |
| `checkout` references root API `catalog.*` | Only `catalog::pricing` is permitted | Route the need through `pricing`; if the default API is truly needed, declare `catalog` explicitly |
| Name `catalog::price` mismatches `@NamedInterface("pricing")` | Wrong named interface identifier | Fix to match the exact exposed name |
| Using `PriceQueries` whose signature returns internal `ProductEntity` | Public API leaks implementation types | Use `PriceQuote` or an exposed contract type |
| `catalog` directly imports a type from `checkout`, and `checkout` also imports `catalog` | Risk of dependency cycle | Reverse direction via proper owner contract or use events |
| Java reports inaccessible class | `private`/package-private visibility or missing compile dependency | Fix visibility appropriately for the contract; do not mistake this for a `verify()` result |

**Do not fix failures by exposing all of `catalog.internal`** or moving repositories into the root package just to "legalize" imports. The architectural rule might stop failing, yet the module design loses its ability to evolve independently.

### Checking dependency forms beyond direct imports

Inspect the following places in `checkout`'s code:

- Field types, constructor parameters, and method parameters, including types injected by Spring.
- Return types, `throws` clauses, `extends`/`implements`, and generic type arguments such as `List<PriceRepository>`.
- Static calls, `new`, type references, or annotations referencing classes in another module.
- DTOs, event payloads, and adapters used cross-module; avoid leaking entities or internal exception types in signatures.

Do not rely solely on eyeballing `import` statements: **a dependency relationship is how a type is actually used in compiled code**. Certain dynamic relationships via reflection, string class names, SQL, or external data are not fully covered by static structural verification. Those cases require dedicated controls and appropriate integration tests.

## 6. Relationship with `@ApplicationModuleTest` and behavioral testing

The `ApplicationModules.verify()` test answers **"is the right module API surface being used?"**. It does not confirm whether `PriceQueries`'s implementation looks up prices accurately, whether beans initialize properly, or whether events are handled successfully.

| Test type | What to verify | Example |
| --- | --- | --- |
| **Architecture: `ApplicationModules.verify()`** | Exposed APIs, `allowedDependencies`, module cycles | `checkout` references only `catalog::pricing` |
| **Module: `@ApplicationModuleTest`** | Bootstrapping and behavior of a single module in the appropriate scope | `catalog` module test creates the `PriceQueries` bean and returns quotes |
| **Database/integration** | Repositories, transactions, data mapping to public contracts | `PriceQuote` matches stored prices |
| **Event tests** | Correct event type, payload, listeners, and processing timing | Listeners handle `PriceChanged` according to business rules |
| **Cross-module integration tests** | Modules coordinate via the right contracts when running together | `checkout` fetches quotes from `catalog` without touching repositories directly |
| **CI quality gate** | Prevent changes from breaking boundaries or behavior | Block merge if any mandatory test fails |

For instance, an `@ApplicationModuleTest` for `checkout` might need to mock `PriceQueries` or adjust bootstrap scope per Spring Modulith's supported modes if the `catalog` module dependency is not loaded in the default test. Never use missing beans in a module test as an excuse to move `DefaultPriceQueries` into a public package.

If `catalog` publishes `PriceChanged` via `catalog::events`, there must be independent event tests verifying publishing and handling. Prohibiting `checkout` from using `catalog::events` is an **architectural decision**; `verify()` enforces that decision, while event tests verify behavior for modules actually allowed to consume the event.

## 7. Integrating the check into the CI quality gate

Place `ModulithArchitectureTest` in regular test sources so every JUnit run verifies structure rather than relying on manual checks during module design.

Example with Gradle:

```bash
./gradlew test
```

On Windows using the Gradle wrapper:

```powershell
.\gradlew.bat test
```

Or if the project uses Maven:

```bash
mvn test
```

The CI pipeline accepts changes only when:

1. Java code compiles, including public types in named interfaces.
2. `ModulithArchitectureTest` PASSES: no dependencies on `internal`, unauthorized named interfaces, or invalid cycles.
3. Relevant `@ApplicationModuleTest`, event, database, and integration tests PASS.
4. When reviewing API changes, reviewers confirm the list of exposed types is genuinely necessary and does not leak implementation details.

**Do not merely log a warning** when the architecture test reports a violation. For the quality gate to be effective, the JUnit test must fail and the build/CI job must return a failure status. If architectural exceptions are needed during legacy system migration, manage them intentionally and time-box them instead of disabling all verification.

## 8. Practice exercise with clear acceptance criteria

### Context

`catalog` has two named interfaces: `pricing` for price queries and `events` for events. `checkout` is only allowed to call `pricing`. A developer adds new logic allowing `checkout` to directly access `catalog.internal.PriceRepository`.

### Requirements

1. **Create the contract:** in `catalog.api.pricing`, add `PriceQueries`, `PriceQuote`, and `package-info.java` with `@NamedInterface("pricing")`.
2. **Keep internals private:** put repositories and implementations inside `catalog.internal`. The public signature of `PriceQueries` must not contain entities/repositories.
3. **Declare permissions:** in `checkout/package-info.java`, use `allowedDependencies = "catalog::pricing"`.
4. **Establish baseline:** `ApplicationModules.of(ShopApplication.class).verify()` must PASS when all modules are valid.
5. **Create violation 1:** have `checkout` actually use a public type from `catalog.internal`, re-run the test, and identify the invalid dependency.
6. **Create violation 2:** replace that dependency with a public type from `catalog.api.events`; explain why it is still blocked even though `events` is a valid named interface of `catalog`.
7. **Create violation 3:** try depending on `CatalogAdministration` in the default API, and determine why `catalog::pricing` does not include the root API.
8. **Restore and lock against regression:** return `checkout` to using only `PriceQueries` and `PriceQuote`; re-run `verify()` together with behavioral tests and integrate them into CI.

### Self-check answers

- In step 5, the flaw is on the **provider API side**: the internal type is unexposed, so editing `allowedDependencies` will not make it valid.
- In step 6, `catalog::events` is an **exposed API**, yet `checkout` is not permitted to depend on it under the current allowlist.
- In step 7, the default API is a **different** API surface from `catalog::pricing`. Using it requires an explicit architectural decision and updating dependency limits intentionally.
- When returning to the valid state, `checkout` sees only the types of `catalog::pricing`, while `catalog`'s implementation can change without introducing new imports in `checkout`.

**Completion criteria:** learners accurately explain both sides `@NamedInterface`/`allowedDependencies`, set up a `verify()` test independently, distinguish internal access errors from misusing named interfaces, and combine architecture tests with behavioral tests in CI.

## 9. Takeaways

To **verify that other modules only use named interfaces**, the providing module must first expose the right package and contract types via `@NamedInterface`. The consuming module restricts dependency targets using **`allowedDependencies = "module::interface"`**. Finally, the **`ApplicationModules.of(...).verify()`** test acts as an automated architectural guardrail to catch invalid imports and dependencies before changes enter the main branch. Additional `@ApplicationModuleTest`, event, database, and integration tests ensure the permitted API actually works as intended.

### References

- [Spring Modulith Reference — Named Interfaces and Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
