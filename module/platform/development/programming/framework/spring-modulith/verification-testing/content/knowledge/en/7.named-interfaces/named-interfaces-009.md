# API changes and their impact on structural tests

In Spring Modulith, an application module's API consists of more than just callable Java methods. The API is also defined by **which packages are exposed**, **which named interfaces own the public types**, and **which consuming modules are permitted to depend on them**. Therefore, a seemingly simple change—renaming a named interface, moving a DTO, adding a public class, or modifying a facade signature—can affect code compilation, architectural dependencies, and business behavior.

This lesson belongs to the **Named interfaces** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The goal is to assess the impact of API changes, verify boundaries with `ApplicationModules.verify()`, add `@ApplicationModuleTest`, event tests, database tests, and integration tests, and put those checks into a **CI quality gate** to prevent invalid dependencies and regressions.

> **Principle:** A passing `ApplicationModules.verify()` run only proves that the current dependency model satisfies supported architectural rules; it does not by itself conclude that an API change is backward-compatible, business-correct, or data-preserving.

## 1. Which contract layers make up a module API?

Consider a Spring Boot application with a `catalog` application module providing price quotes and `checkout` consuming them. In a **closed application module**, public types in the root package belong to the **default API**; types in subpackages are treated as internal unless exposed via a named interface or equivalent mechanism.

```text
com.acme.shop
├── ShopApplication.java
├── catalog/
│   ├── api/
│   │   └── pricing/
│   │       ├── package-info.java       ← @NamedInterface("pricing")
│   │       ├── PriceLookup.java        ← query contract
│   │       └── PriceQuote.java         ← exposed data type
│   └── internal/
│       ├── ProductEntity.java
│       ├── PriceRepository.java
│       └── DefaultPriceLookup.java
└── checkout/
    ├── package-info.java               ← allowedDependencies = "catalog::pricing"
    └── CheckoutPricingService.java
```

There are **three layers to examine** when changing an API:

| Contract layer | Contents | Example change |
| --- | --- | --- |
| **Java API** | Package names, classes, methods, record components, and public signatures | Renaming `PriceLookup.findBySku` to `findQuote` |
| **Architectural API** | Types exposed via default API or `@NamedInterface` | Changing `pricing` to `offers` |
| **Consumption rules** | `allowedDependencies` on consuming modules | `checkout` switching from `catalog::pricing` to `catalog::offers` |

A single change can impact multiple layers at once. For instance, moving `PriceQuote` from `catalog.api.pricing` into `catalog.internal` changes both its fully qualified name and removes a previously API-owned type from the exposed surface.

### Initial configuration example

On the providing module:

```java
// catalog/api/pricing/package-info.java
/**
 * Public price quote lookup contract of the catalog module.
 *
 * <p>Contains only the lookup API and DTOs, no entities or repositories.
 */
@org.springframework.modulith.NamedInterface("pricing")
package com.acme.shop.catalog.api.pricing;
```

```java
// catalog/api/pricing/PriceQuote.java
package com.acme.shop.catalog.api.pricing;

import java.math.BigDecimal;
import java.util.Currency;

public record PriceQuote(
        String sku,
        BigDecimal amount,
        Currency currency
) {}
```

```java
// catalog/api/pricing/PriceLookup.java
package com.acme.shop.catalog.api.pricing;

import java.util.Optional;

public interface PriceLookup {
    Optional<PriceQuote> findBySku(String sku);
}
```

On the consuming module:

```java
// checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::pricing"
)
package com.acme.shop.checkout;
```

```java
// checkout/CheckoutPricingService.java
package com.acme.shop.checkout;

import com.acme.shop.catalog.api.pricing.PriceLookup;
import com.acme.shop.catalog.api.pricing.PriceQuote;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CheckoutPricingService {

    private final PriceLookup prices;

    public CheckoutPricingService(PriceLookup prices) {
        this.prices = prices;
    }

    public Optional<PriceQuote> quoteFor(String sku) {
        return prices.findBySku(sku);
    }
}
```

Assume `catalog.internal` provides a Spring bean implementing `PriceLookup`. Implementations and repositories do not need to appear in `checkout`'s code. With the configurations above, the relationship from `checkout` to `catalog::pricing` is an intentionally permitted architectural contract.

## 2. Three categories of failure after an API change

When CI fails, identify **which kind of guarantee broke** before fixing.

| Failure type | Detected by? | Example | What must not be inferred |
| --- | --- | --- | --- |
| **Compilation** | `javac`, Maven/Gradle compile | Renaming `findBySku` while the consuming service still calls the old name | A compile error is not necessarily an `ApplicationModules.verify()` error |
| **Architecture** | `ApplicationModules.verify()` in a JUnit test | `checkout` references `catalog.internal` or an unpermitted named interface | PASS does not mean the API wasn't unintentionally widened |
| **Behavior** | Unit, `@ApplicationModuleTest`, event, database, and integration tests | `findBySku` compiles yet returns the wrong price or wrong currency | Architectural PASS does not prove transactions and data are correct |

For example, changing `@NamedInterface("pricing")` to `@NamedInterface("offers")` while keeping the package and Java classes may **still compile**. However, `checkout` still declares `allowedDependencies = "catalog::pricing"`, so its dependency permission no longer matches the exposed API name. Architecture tests must detect that mismatch.

Conversely, if `PriceLookup.findBySku` starts returning pre-tax prices instead of final prices while **keeping the exact same signature**, structural verification cannot recognize that the business contract changed. That case requires behavioral tests asserting expectations about tax and currency.

## 3. Renaming a named interface

### Scenario: `pricing` becomes `offers`

Initially, package `catalog.api.pricing` declares:

```java
@org.springframework.modulith.NamedInterface("pricing")
package com.acme.shop.catalog.api.pricing;
```

The team decides the name `offers` better reflects the new contract:

```java
@org.springframework.modulith.NamedInterface("offers")
package com.acme.shop.catalog.api.pricing;
```

Even though the Java package remains `catalog.api.pricing`, the **architectural name** changed from `catalog::pricing` to `catalog::offers`. Existing consuming modules must be updated in sync:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::offers"
)
package com.acme.shop.checkout;
```

Impact steps:

1. Identify which modules reference `catalog::pricing` in `allowedDependencies`.
2. Assess whether the interface actually changed meaning or just its name. If documentation was merely unclear, updating JavaDoc is sometimes less disruptive.
3. Update the annotation on the providing module and allowlists on **all affected consuming modules** in the same controlled change.
4. Run compilation, `ApplicationModules.verify()`, and relevant behavioral tests.
5. Update architectural documentation and code examples so consumers do not keep using the old name.

Do not just rename `package-info.java` or the folder and assume `allowedDependencies` updates automatically. The value `"catalog::pricing"` is a **configuration string**, not automatically refactored by Java like a symbol import.

### Scenario: changing the Java package as well

If you move `PriceLookup` and `PriceQuote` from `catalog.api.pricing` to `catalog.api.offers`, the fully qualified names of the Java types also change. That brings extra impact:

- Imports in `checkout` and other modules must be updated for the code to compile.
- `package-info.java` must reside in the **exact new package** and declare `package com.acme.shop.catalog.api.offers;`.
- If the named interface is still called `pricing`, dependency configuration might **not need changes**, provided the module model still exposes `pricing`. Java package names and named interface names are two independent concepts.
- If the architectural name also changes, `allowedDependencies` must be updated too.

**Conclusion for this case:** changing packages and renaming a named interface are two separate axes that must each be checked individually.

## 4. Moving or removing a type from the exposed API

Suppose the team considers `PriceQuote` an internal detail and moves it into `catalog.internal`, yet `PriceLookup` still returns that type:

```java
// WRONG example regarding contract boundaries
package com.acme.shop.catalog.api.pricing;

import com.acme.shop.catalog.internal.PriceQuote;
import java.util.Optional;

public interface PriceLookup {
    Optional<PriceQuote> findBySku(String sku);
}
```

Now consumers of `PriceLookup` are pulled into a type belonging to an **unexposed** part of a closed module. Even if the implementation compiles, the design leaks internal types through a public signature.

To fix this, keep a `PriceQuote` contract DTO inside the `pricing` API and map from internal entities/DTOs **inside `catalog`**. If `PriceQuote` is genuinely no longer needed by consumers, replace the signature with a new intentional contract and update consuming modules and tests.

A quick checklist when moving a type out of an API package:

| What to check | Risk |
| --- | --- |
| Does consuming code directly import the type? | Compile error; must update imports/signatures |
| Does the type still appear in public generics, parameters, `throws`, or return types? | Leaks internal details through remaining contracts |
| Do other public types inherit from or annotate with references to that type? | Indirect dependency persists |
| Are consumers still allowed to reference the new API? | `allowedDependencies` violation |
| Did the DTO/event change data semantics? | Behavioral regression even if architecture tests PASS |

**Do not fix this by marking `catalog.internal` as a giant named interface.** That exposes additional implementation details and weakens the boundary you are trying to protect.

## 5. Changing facade, interface, and DTO signatures

Not every API change requires editing `@NamedInterface`. For example, the team extends the price lookup contract:

```java
// Before
Optional<PriceQuote> findBySku(String sku);

// After
Optional<PriceQuote> findBySku(String sku, String customerSegment);
```

This may break compilation at old call sites or `PriceLookup` implementations, while the package remains exposed as `catalog::pricing` and `allowedDependencies` rules remain valid.

With Java `record`s, structural changes have a similar effect:

```java
// Before
public record PriceQuote(String sku, BigDecimal amount, Currency currency) {}

// After: add tax and change the record's canonical constructor
public record PriceQuote(
        String sku,
        BigDecimal amount,
        Currency currency,
        BigDecimal taxAmount
) {}
```

Existing `new PriceQuote(sku, amount, currency)` calls may fail to compile because the canonical constructor gained a new parameter. JSON serialization, event payloads, or record equality tests can also be affected depending on usage.

### Classifying changes by impact level

| Change | Minimum verification | Notes |
| --- | --- | --- |
| Adding an abstract method to a public interface | Compile implementation + callers, module tests | Existing implementations must satisfy the new method |
| Adding a `default` method | Compile + behavioral tests | May be source-compatible, yet the new default still needs verification |
| Removing/renaming a method | Compile all affected modules | Old callers risk breaking |
| Changing a record component or return type | Compile, serialization/event tests, integration tests | Constructors and data schemas may change |
| Changing parameter semantics while keeping signature | Contract tests, domain tests, review | `verify()` does not detect semantic changes |
| Adding a `public` class to a `@NamedInterface` package | API surface review, architecture tests | `verify()` may still PASS even if the API widens unintentionally |

**Distinguish compatibility levels:** a change may compile inside the current repository yet break pre-compiled external clients; Spring Modulith primarily addresses **in-application architecture**. If modules are packaged as standalone libraries for external consumers, binary/source compatibility tools and API versioning policies may also be needed.

## 6. Expanding the public API while architecture tests still PASS

Suppose someone adds `PriceRepository` directly into the already-exposed `catalog.api.pricing` package for convenience. Neither the named interface name nor `allowedDependencies` changes. The `checkout` module can begin depending on the repository without architectural verification **necessarily reporting a violation**, because the class now sits inside the marked API surface.

This is a critical scenario: **architecture tests verify validity against the declared model, not the design quality of exposure choices**.

To prevent unintended API expansion:

1. Keep named interface packages limited strictly to necessary contracts such as interfaces, DTOs, or events.
2. Put repositories, entities, and adapters in internal subpackages of the providing module.
3. Whenever a new `public` type appears in an API, review why other modules need it.
4. Check that public signatures do not leak internal types or sensitive data.
5. For systems requiring stricter governance, add explicit checks against an approved list of exposed API types; do not assume `verify()` performs this business check.

A change that **widens `allowedDependencies`** can also let architecture tests PASS without proving the design is sound. For example, switching from `catalog::pricing` to a broader permission must be justified by genuine consumer needs, not used as a shortcut to silence errors.

## 7. Verifying with `ApplicationModules.verify()`

Create a JUnit test in the application package:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesPublishedApisAndDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in `com.acme.shop`, enclosing the modules. This is an architecture test **for the entire discovered application module model**, not only `catalog` or `checkout`.

`verify()` performs essential structural checks, including detecting dependency cycles, cross-module dependencies on **unexposed** parts of closed modules, and `allowedDependencies` violations. The test requires appropriate Spring Modulith/JUnit dependencies without needing to boot the full `ApplicationContext` or connect to a database just for architectural analysis.

### Change matrix and expected outcomes

| Experiment | Temporary change | Expected verification outcome |
| --- | --- | --- |
| **A — Baseline** | `checkout` uses `PriceLookup` and `PriceQuote` via `catalog::pricing` | PASS if no other violations exist |
| **B — Mismatched interface rename** | Rename `@NamedInterface("pricing")` to `@NamedInterface("offers")`, keep `allowedDependencies = "catalog::pricing"` | FAIL: permission configuration and exposed API no longer match |
| **C — Revoking exposure** | Remove `@NamedInterface` from `catalog.api.pricing` while `checkout` still depends on those types | FAIL: subpackage is no longer an exposed API |
| **D — Accessing implementation** | `checkout` uses a `public` class in `catalog.internal` | FAIL: depends on internal types |
| **E — Wrong interface** | `checkout` uses a type in `catalog::events` while only `pricing` is allowed | FAIL: exceeds `allowedDependencies` |
| **F — Changing price semantics** | Keep signature, but implementation calculates wrong price or omits tax | `verify()` may PASS; behavioral tests must fail |
| **G — Over-exposing** | Add a public repository into `catalog.api.pricing` | `verify()` may PASS; requires review/API catalog check |
| **H — Restoring contract** | Align named interface, imports, and dependency permissions | PASS if entire architecture is valid |

**Experiment note:** to test the architectural error in D, the internal class must be `public` enough for Java to compile and must be **actually referenced** in a field, constructor, signature, or call. Adding an unused `import` alone might not generate a bytecode dependency visible to the analyzer. If the class is package-private, a compilation error occurs before the architecture test runs.

Never merge intentional violations into the main branch. After each experiment, restore the valid state and re-run tests. Results in the table are **model-based expectations**, not logs run against a specific repository.

## 8. Testing behavior and data after API changes

A validly exposed API can still behave incorrectly. When changing the signature or semantics of `PriceLookup`, expand testing according to the type of change.

| Test category | Responsibility | Example after an API change |
| --- | --- | --- |
| **Unit tests** | Pricing transformation, state, validation logic | Are prices by `customerSegment` and tax calculated accurately? |
| **`@ApplicationModuleTest`** | Module bootstrapping and bean/behavior checks within module scope | Does `PriceLookup` still have an implementation after refactoring? |
| **Database/integration tests** | Queries, mapping, transactions, and migrations | Does the new `PriceQuote` map persistence data accurately? |
| **Event tests** | Events published/received with right payload and semantics | If prices change, does `PriceChanged` match the schema consumers handle? |
| **Cross-module integration tests** | `checkout` calls `catalog` through the real contract | Is the final price used to create orders accurate? |
| **Architecture tests** | Dependencies obey API/named interfaces with no cycles | Does `checkout` still use only `catalog::pricing`? |

Example testing that a module provides its contract bean:

```java
// src/test/java/com/acme/shop/catalog/CatalogModuleTest.java
package com.acme.shop.catalog;

import com.acme.shop.catalog.api.pricing.PriceLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class CatalogModuleTest {

    @Autowired
    PriceLookup prices;

    @Test
    void providesPublicPricingContract() {
        assertThat(prices).isNotNull();
    }
}
```

The example test assumes `catalog` has a bean implementing `PriceLookup` and an appropriately configured test context, including a test datasource if the implementation needs a database. It catches **bean wiring issues** after refactoring, though it is insufficient to verify pricing accuracy.

### For events exposed via named interfaces

If `catalog` also has `@NamedInterface("events")` containing `PriceChanged`, changing the event record payload or moving its package can affect listeners in other modules. In that case:

- Audit named interfaces and `allowedDependencies` of event-listening modules.
- Compile all listeners referencing the event type.
- Test publishing the right event, right data, right transaction timing, and error handling.
- Check idempotency, deduplication, or redelivery handling if real flows may replay events.

`verify()` checks **dependency relationships to the event type**, not whether events are actually published or listeners execute properly.

## 9. Impact review workflow before merging

To safely manage an API change, proceed in order:

1. **State the reason clearly:** renamed for clarity, new capability needed, or separating responsibilities between modules?
2. **Snapshot current contract state:** module name, named interfaces, public types, signatures, and list of consuming modules.
3. **Identify change scope:** are Java packages/types, `@NamedInterface`, `allowedDependencies`, event payloads, and the default API affected?
4. **Assess compatibility:** do old callers compile; do test data, JSON payloads, or side effects change?
5. **Update in sync:** provider code, consumer code, dependency rules, documentation, and relevant tests.
6. **Run the quality gate:** compile, `ApplicationModules.verify()`, `@ApplicationModuleTest`, and relevant event/database/integration tests.
7. **Review exposed scope:** did the change place repositories, entities, or helpers into API packages; were permissions widened just to pass tests?
8. **Lock against regression in CI:** ensure boundary violations or behavioral test failures fail the pipeline.

A helpful code review technique is writing a **before-and-after** table for changed contracts:

| Attribute | Before | After |
| --- | --- | --- |
| Named interface | `catalog::pricing` | `catalog::offers` |
| Package containing API | `catalog.api.pricing` | `catalog.api.pricing` (unchanged) |
| Public types | `PriceLookup`, `PriceQuote` | Unchanged |
| `checkout` permission | `catalog::pricing` | `catalog::offers` |
| Items to verify | Current architecture | Synced names, `verify()`, behavioral tests |

The table above represents a **pure architectural rename**; if also moving packages, include import and signature updates. In a large codebase, structured tracking avoids missing any consuming module.

## 10. CI quality gate: which test blocks which change?

At minimum, run the architecture test in the regular JUnit suite:

```bash
./gradlew test
```

On Windows use the appropriate wrapper; with Maven you can run:

```bash
mvn test
```

A real pipeline may split compilation, architecture tests, module tests, and integration tests into separate steps, yet **all mandatory checks must PASS before accepting the change**. Splitting jobs optimizes speed without reducing boundary verification scope.

Example gate rules:

- **Compile FAIL:** stop if consuming code still imports old types or methods.
- **Architecture FAIL:** stop if `allowedDependencies` mismatches exposed interfaces, references `internal`, or creates dependency cycles.
- **Behavior FAIL:** stop if DTOs, transactions, events, data, or pricing logic fail to meet the updated contract.
- **Review not approved:** revisit if the public API is broader than needed, even when all technical tests PASS.

Do not "fix" failures by deleting `verify()`, converting entire modules to open, or widening `allowedDependencies` unconditionally. Those actions destroy the boundary quality the gate is meant to protect.

## 11. Practice exercise: renaming an API without breaking architecture

### Context

The `catalog` module exposes `catalog::pricing`; the `checkout` module may depend only on that API part. The team wants to rename the named interface to `offers` while considering adding tax details to `PriceQuote`.

### Steps to perform

1. **Build baseline:** create `PriceLookup`, `PriceQuote`, `catalog/api/pricing/package-info.java`, and `checkout/package-info.java` as in the examples. Run `ApplicationModules.of(ShopApplication.class).verify()`.
2. **One-sided rename:** change only `@NamedInterface("pricing")` to `@NamedInterface("offers")`; keep `checkout` on `catalog::pricing`. Re-run the architecture test and record the mismatch cause.
3. **Sync the consumer:** update `allowedDependencies` to `catalog::offers`, keeping Java imports unchanged; verify the valid state returns.
4. **Create a Java API error:** rename `findBySku` to `findQuote` in `PriceLookup` without updating consumers/implementations yet. Run compilation and explain why this error differs from named interface constraints.
5. **Sync signatures:** update callers and implementations, then re-run compilation and `verify()`.
6. **Change DTO:** add `taxAmount` to `PriceQuote`, update record instantiations and data tests. Explain why architecture tests alone are insufficient to verify tax accuracy.
7. **Create an exposure error:** temporarily move `PriceQuote` into `catalog.internal` while keeping it in `PriceLookup`'s signature; analyze the leaked dependency and restore the DTO to the API package.
8. **Test accidental API expansion:** add a `public` type unused by consumers into `catalog.api.pricing`. Observe why code review or API catalog checks are needed even when `verify()` PASSES.
9. **Restore and finalize:** finalize code, `@NamedInterface`, `allowedDependencies`, and necessary module/event/database/integration tests; lock rules in CI.

### Self-assessment questions

**1. Does renaming `@NamedInterface("pricing")` to `@NamedInterface("offers")` require changing the Java package?** No. Architectural names and Java package names are distinct concepts; you only need to synchronize related dependency permissions.

**2. When removing `@NamedInterface` from a subpackage while keeping classes `public`, why can architecture tests fail?** Because that subpackage is no longer an exposed API of the closed module, even though Java still permits imports.

**3. Why might adding a record component fail compilation while `verify()` is not the primary tool to diagnose it?** Because changing constructors/signatures is a Java API compatibility issue, caught by compilation and behavioral tests.

**4. Why might adding a public repository to a named interface package still PASS?** Because the tool sees a type residing inside an exposed API; evaluating whether that type **should** be exposed is the responsibility of design/review and dedicated checks.

**5. When pricing semantics change without changing signatures, which tests catch it?** Business logic tests, database/integration tests, and contract tests with explicit data cases; `verify()` does not interpret price semantics.

## 12. Takeaways

**Module API changes simultaneously affect Java names, exposure boundaries, and dependency permissions.** When changing `@NamedInterface`, moving types, altering signatures, or expanding DTOs, evaluate both providing and consuming modules. **Compilation** catches language compatibility errors; **`ApplicationModules.verify()`** catches structural dependency violations; **`@ApplicationModuleTest`**, event, database, and integration tests catch behavioral regressions. Put these checks in the **CI quality gate** and review public API scope to preserve module independence across every refactoring.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
