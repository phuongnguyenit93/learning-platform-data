# ApplicationModules.toString and Structure Description

When safeguarding a Spring Modulith application, the first question is often not "which test is failing?" but **"how is Spring Modulith interpreting our application structure?"**. Two development teams might talk about `catalog`, `checkout`, and `payment`, yet the actual **application module** boundaries are inferred from packages, annotations, and module detection configuration. If the detected structure is misunderstood, an architecture test becomes difficult to diagnose and a documentation diagram can mislead readers.

`ApplicationModules.toString()` is a useful starting point: it produces **a textual representation of the application module model** that Spring Modulith has built. You can read or print this representation to test logs to inspect what the tool sees, and then use `ApplicationModules.verify()` to **actually verify** the architectural rules.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The goal is to read the structure description methodically, detect deviations from the intended design, combine `ApplicationModules.verify()`, `@ApplicationModuleTest`, event tests, database/integration tests, and establish CI quality gates to catch invalid dependencies or regressions.

> **Core distinction:** `toString()` **describes a static model** for human inspection; `verify()` **evaluates architectural constraints**; `@ApplicationModuleTest` and runtime metrics/tracing **verify different aspects**. A clean-looking description does not mean every rule is valid or that the application runs correctly.

## 1. What Is `ApplicationModules` and Where Does `toString()` Help?

In Spring Modulith, `org.springframework.modulith.core.ApplicationModules` represents the set of **application modules** detected from a Spring Boot application. A common way to initialize it is:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);
```

In this example, `ShopApplication` is the `@SpringBootApplication` class in the root package `com.example.shop`. Under the default detection convention, direct subpackages of the root package are usually application module candidates. The actual design can change with custom configuration or special annotations; therefore, **inspect the model detected by the tool rather than guessing from folder names**.

You can call:

```java
String description = modules.toString();
System.out.println(description);
```

Practical value:

- **See the detected model:** helps cross-check the module list, package scope, and characteristics described by the Spring Modulith version in use.
- **Verify assumptions:** for example, the team thinks there is a separate `checkout` module, but the model detects it differently.
- **Provide context for test failures:** when `verify()` reports an invalid dependency, the structure description helps readers identify which module owns what.
- **Support code review and onboarding:** provides a description derived directly from source code instead of relying solely on hand-drawn diagrams.
- **Track architectural changes:** when packages or module detection settings change, the description printed in tests helps spot differences.

**Do not treat the string returned by `toString()` as an immutable data protocol.** Its content, ordering, and formatting may change across Spring Modulith versions. Do not assume specific fields are guaranteed to be present or use it as the sole source of truth for an automated parser.

## 2. Running Example: `catalog` Exposes an API to `checkout`

Let us build a small ordering system with two main application modules:

- **`catalog`** owns quotes, pricing policies, and data persistence.
- **`checkout`** receives purchase requests and looks up quotes through an exposed API.

Application packages:

```text
com.example.shop
├── ShopApplication.java
├── catalog/
│   ├── offers/
│   │   ├── package-info.java        ← @NamedInterface("offers")
│   │   ├── CatalogOffers.java
│   │   └── OfferQuote.java
│   └── internal/
│       └── DefaultCatalogOffers.java
└── checkout/
    ├── package-info.java            ← allowedDependencies = "catalog::offers"
    └── CheckoutPricingService.java
```

Startup class:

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

The `catalog` module exposes a contract package named `offers`:

```java
// src/main/java/com/example/shop/catalog/offers/package-info.java

/**
 * Quote lookup API for other application modules.
 * Does not expose repositories, entities, or pricing algorithms.
 */
@org.springframework.modulith.NamedInterface("offers")
package com.example.shop.catalog.offers;
```

```java
// src/main/java/com/example/shop/catalog/offers/OfferQuote.java
package com.example.shop.catalog.offers;

import java.math.BigDecimal;
import java.util.Currency;

public record OfferQuote(
        String sku,
        BigDecimal amount,
        Currency currency
) {}
```

```java
// src/main/java/com/example/shop/catalog/offers/CatalogOffers.java
package com.example.shop.catalog.offers;

import java.util.Optional;

public interface CatalogOffers {
    Optional<OfferQuote> findBySku(String sku);
}
```

Example implementation inside `catalog`:

```java
// src/main/java/com/example/shop/catalog/internal/DefaultCatalogOffers.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.offers.CatalogOffers;
import com.example.shop.catalog.offers.OfferQuote;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
class DefaultCatalogOffers implements CatalogOffers {

    @Override
    public Optional<OfferQuote> findBySku(String sku) {
        if (!"SKU-101".equals(sku)) {
            return Optional.empty();
        }

        return Optional.of(new OfferQuote(
                sku,
                new BigDecimal("120000"),
                Currency.getInstance("VND")
        ));
    }
}
```

On the `checkout` side, declare narrow allowed dependencies:

```java
// src/main/java/com/example/shop/checkout/package-info.java

@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::offers"
)
package com.example.shop.checkout;
```

```java
// src/main/java/com/example/shop/checkout/CheckoutPricingService.java
package com.example.shop.checkout;

import com.example.shop.catalog.offers.CatalogOffers;
import com.example.shop.catalog.offers.OfferQuote;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CheckoutPricingService {

    private final CatalogOffers offers;

    public CheckoutPricingService(CatalogOffers offers) {
        this.offers = offers;
    }

    public Optional<OfferQuote> quoteFor(String sku) {
        return offers.findBySku(sku);
    }
}
```

In the default setup, `catalog` and `checkout` are **two application modules**, while `offers` is a **named interface of the `catalog` module**, not a third application module. The `DefaultCatalogOffers` class in `catalog.internal` is an implementation, not an API type that `checkout` should import.

## 3. Printing the Structure Description in a JUnit Test

The simplest practice is to create a dedicated test to observe the model:

```java
// src/test/java/com/example/shop/ModuleStructureDescriptionTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureDescriptionTest {

    @Test
    void printsDetectedApplicationModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        System.out.println("=== SPRING MODULITH STRUCTURE ===");
        System.out.println(modules.toString());
    }
}
```

This test intentionally only **prints the description**. It is useful as an exploratory tool, but it **has no assertions and does not call `verify()`**, so it **should not be treated as an architectural quality gate**. If the structure exists but contains invalid dependencies, this test will still PASS.

To print the description and enforce verification in the same test:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void describesAndVerifiesStructure() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        // Print first so context is available if verify() throws an error.
        System.out.println(modules);

        // This is the actual structural quality gate.
        modules.verify();
    }
}
```

Since `ApplicationModules` is a Java object, `System.out.println(modules)` calls `toString()`, which is equivalent to the explicit print above.

**Note on test logs:** Depending on configuration, JUnit, Maven, Gradle, and CI may capture, hide, or print `stdout` only when tests fail. If you do not see the description on screen, check the build tool's standard stream display settings or test report; do not conclude that `toString()` is broken just because the output is not visible in the console.

## 4. Reading the Description Through Architectural Questions, Not Format Assumptions

The `toString()` output is designed for human readers inspecting the Spring Modulith model. **Do not memorize exact dashes, indentation, or line ordering.** Instead, use a set of questions that remain applicable even if library versions change the formatting.

| What to observe | Verification question | Explanation when misaligned |
| --- | --- | --- |
| **Module names** | Is the tool detecting `catalog` and `checkout` as expected? | Root package or detection configuration may be misplaced |
| **Package scope** | Do business classes belong to the right owning module? | A class may have been moved to another module's package |
| **Exposed API** | Is the `offers` named interface declared inside the `catalog` module? | Check `package-info.java` and annotation name |
| **Expected dependencies** | Does `checkout` depend on `catalog` in the designed direction? | New imports or dependency directions may have appeared |
| **Unexpected dependencies** | Is any internal class being used by another module? | Run `verify()` and read the violation report |
| **Cycles** | Do module relationships form any circular dependencies? | Review dependency arrows and responsibility boundaries |
| **API consumer alignment** | Does `checkout` really only use `catalog::offers`? | Check `allowedDependencies` and architecture tests |

The following example is a **conceptual reading sketch**, **not the exact output string of `ApplicationModules.toString()`**:

```text
[Application com.example.shop]
  application module: catalog
    exposed API: catalog::offers
    internal: catalog.internal
  application module: checkout
    expected dependency: checkout -> catalog::offers
```

Depending on the version and configuration, the actual string may present information differently or omit certain fields shown in the sketch. If you need to prove a specific named interface or individual dependency relationship, **check the annotations/code and run `verify()`** rather than inferring from whether a line appears in `toString()`.

### A Three-Layer Reading Approach

**Layer 1 — Existence:** Are the detected application modules the ones the team agreed on? Missing `checkout` is a structure detection issue to investigate before looking at individual imports.

**Layer 2 — Boundaries:** Which classes belong to `catalog`, and which belong to `checkout`? The `catalog.internal` package belongs inside the `catalog` module, not as a "shared library" for other modules to access.

**Layer 3 — Rules:** Do the relationships allowed by the model match the architectural intent? At this step, `ApplicationModules.verify()` and other tests provide the automated verification.

## 5. `toString()` vs. `verify()`: Description vs. Judgment

These two methods are often placed side by side, yet they serve different purposes:

| Aspect | `ApplicationModules.toString()` | `ApplicationModules.verify()` |
| --- | --- | --- |
| Question | "What does the module model look like?" | "Does the model violate architectural rules?" |
| Result | Descriptive string for observation/logging | Verification; throws error on violations |
| Role in tests | Diagnostic information | Structural assertion/quality gate |
| Checks bean behavior? | **No** | **No** |
| Checks return values from `CatalogOffers`? | **No** | **No** |
| Detects every overly broad exposed API? | **No** | **Not necessarily** |
| Should assert verbatim string equality? | **Usually no** | Not applicable |

`verify()` can detect common structural violations, including:

1. Dependencies between application modules that create invalid cycles.
2. Another module referencing types inside an unexposed part of a **closed module**.
3. A consuming module with `allowedDependencies` using a module or named interface outside its permitted scope.

**The structure description helps understand violations, not fix them for you.** For example, when `checkout` references `catalog.internal.DefaultCatalogOffers`, `toString()` helps locate `catalog` as the owning module, while `verify()` determines that the relationship is invalid under architectural rules.

### Why Not Use a Full `toString()` Snapshot as a Gate?

A test like this easily causes false alarms:

```java
// NOT RECOMMENDED as a durable architectural contract
assertThat(ApplicationModules.of(ShopApplication.class).toString())
        .isEqualTo(""" 
                ... verbatim hundreds of lines from a specific version ...
                """);
```

Even when the application code preserves the exact architecture, a newer Spring Modulith version may change formatting, ordering, or descriptive details. A broken snapshot does not necessarily mean module boundaries were broken. Conversely, a business change could introduce a violation that the descriptive string does not provide enough evidence to catch.

**Recommendation:** use `toString()` for diagnostics and review; use `verify()` to block invalid dependencies; if more specific architectural rules are needed, write meaningful assertions against official model APIs or appropriate supplementary checks, rather than parsing a string not guaranteed as a machine-readable format.

## 6. Hands-On: Detecting an Unintended Structural Change

Suppose before refactoring, the model is valid:

```mermaid
flowchart LR
    subgraph CAT["catalog"]
        PUBLIC["offers: CatalogOffers, OfferQuote"]
        PRIVATE["internal: DefaultCatalogOffers"]
        PRIVATE -->|"implements"| PUBLIC
    end
    subgraph CHECK["checkout"]
        SERVICE["CheckoutPricingService"]
    end
    SERVICE -->|"allowed: catalog::offers"| PUBLIC
    SERVICE -.->|"disallowed"| PRIVATE
```

A developer changes `CheckoutPricingService` to inject the implementation class directly. Counterexample (assuming the implementation class is declared `public` purely so Java compilation allows it):

```java
// VIOLATION EXAMPLE, DO NOT KEEP IN PRODUCTION CODE
package com.example.shop.checkout;

import com.example.shop.catalog.internal.DefaultCatalogOffers;

class BadCheckoutService {

    private final DefaultCatalogOffers catalog;

    BadCheckoutService(DefaultCatalogOffers catalog) {
        this.catalog = catalog;
    }
}
```

Because `catalog` is a closed module, this reference reaches into an unexposed internal package. The `verify()` test must detect the structural violation when the relationship actually exists in the analyzed code.

**Note:** in the original implementation example, `DefaultCatalogOffers` is package-private, so the counterexample **will not compile** if visibility remains unchanged. To observe the Spring Modulith error on its own, create a dummy `public` internal type for this exercise or temporarily change visibility in an experimental branch and revert it afterward. Do not mistake a Java compilation error for an error reported by `verify()`.

Investigation steps:

1. Print `ApplicationModules.of(ShopApplication.class).toString()` to view model context.
2. Run `ApplicationModules.of(ShopApplication.class).verify()` to confirm whether an architectural violation exists.
3. Inspect the dependency from `checkout` to `catalog.internal` in the code.
4. Switch dependency injection back to the **`CatalogOffers` interface in `catalog::offers`**.
5. Re-run compilation, `verify()`, and affected behavior tests.

Merely adding an **unused** `import` statement may not produce a detectable dependency in compiled bytecode. When constructing a negative example, use that type in a field, parameter, return type, or explicit call.

### Experiment Matrix

| Change in code/config | How does `toString()` help? | Expected `verify()` | What other tests are needed? |
| --- | --- | --- | --- |
| **Baseline:** `checkout` uses `CatalogOffers` | Provides a reference model to read | PASS if entire architecture is valid | Module/integration test |
| `checkout` uses public `catalog.internal` | Owning module context | FAIL due to accessing unexposed internals | Compile before tests |
| `checkout` uses `catalog::events` while only `offers` is allowed | Helps inspect the model and API sections | FAIL due to `allowedDependencies` | Event test if new permission is needed |
| Remove `@NamedInterface("offers")` | Can help cross-check exposure changes | FAIL if external dependencies remain | Compile and API review |
| Rename `offers` to `pricing` while keeping old permission | Helps look up context | FAIL due to configuration name mismatch | Update contract |
| Change quote from VND to USD while keeping signature | Does not evaluate currency semantics | May PASS | Contract/database/integration |
| Place public repository inside `catalog.offers` | May still describe a valid model | May PASS | API surface review |

The PASS/FAIL outcomes in the table are **exercise expectations**, not execution logs from a specific repository. A violation in another module can also cause `verify()` to fail even while the experiment focuses on `checkout`.

## 7. Structure Description vs. Runtime Observability

The chapter name **Observability tests** can mislead learners into thinking `toString()` is like application logs, metrics, or distributed tracing. In reality, three layers must be distinguished:

| Observation layer | Data/source | What does it answer? |
| --- | --- | --- |
| **Static structure** | `ApplicationModules.of(...).toString()` | Which application modules are modeled from code/config? |
| **Architectural validity** | `ApplicationModules.verify()` | Do current dependencies obey the rules? |
| **Runtime/behavior** | `@ApplicationModuleTest`, integration tests, Spring events, logs, metrics, traces | Do beans initialize, do requests/events run, is the data right? |

`toString()` does **not** prove that:

- A `CatalogOffers` bean is registered and injected properly in the real application.
- A `findBySku` call takes a certain number of milliseconds or issues a specific number of SQL queries.
- An `OrderPlaced` or `PriceChanged` event was published, committed, or finished processing.
- A transaction actually rolls back, or concurrent requests cannot cause lost updates.
- A request passed through particular modules at runtime.

Those questions belong to behavioral checks or runtime observability tools. The module description is **a map of the system**, not **a journey log of a request**.

### Relation to Logs and Traces

When investigating production issues, logs and traces might show that a `checkout` request called a `catalog` API and failed. Yet those logs do not guarantee the codebase has no "shortcut" dependency into `catalog.internal` along another execution path. Conversely, `verify()` protects static boundaries but cannot tell which call is slow.

Therefore, use **both**: architecture tests to keep the topology valid, and runtime tests/observability to see how business flows behave.

## 8. Using `@ApplicationModuleTest` to Add Real Module Evidence

Once `toString()` confirms that the `catalog` module exists, verify that the **Spring context** initializes the contract bean properly:

```java
// src/test/java/com/example/shop/catalog/CatalogModuleTest.java
package com.example.shop.catalog;

import com.example.shop.catalog.offers.CatalogOffers;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class CatalogModuleTest {

    @Autowired
    CatalogOffers offers;

    @Test
    void exposesOffersBean() {
        assertThat(offers).isNotNull();
    }

    @Test
    void knownSkuProducesVndQuote() {
        var quote = offers.findBySku("SKU-101").orElseThrow();

        assertThat(quote.amount()).isEqualByComparingTo("120000");
        assertThat(quote.currency().getCurrencyCode()).isEqualTo("VND");
    }
}
```

This test bootstraps the appropriate module scope using `@ApplicationModuleTest`. It checks the `CatalogOffers` bean and the sample data output. To run it, the project needs Spring Modulith test along with the appropriate Spring Boot Test, JUnit, and AssertJ dependencies.

For a real JPA-backed implementation, the test needs a suitable datasource, schema, and test data. If a module depends on other modules, bootstrap scope or test doubles must be designed properly rather than turning an internal implementation class into a public API just so the test can load the context.

**Maintain `verify()` separately:** having a valid bean at runtime does not mean other modules reference the right API at the architectural level.

## 9. Module Description Does Not Replace Event and Database Tests

As the system grows, `catalog` might emit `PriceChanged`, and `checkout` might create orders and write to a database. These scenarios require supplementary tests even when the module model looks correct.

### When Events Are Involved

Suppose the `catalog` module exposes `catalog::events` containing `PriceChanged`. You must verify separately:

1. **Structure:** does the listening module have permission to depend on the `events` named interface?
2. **Event publication:** does a price change operation actually publish `PriceChanged` with the right SKU, price, and timestamp?
3. **Transactions:** is the event published or processed before/after commit according to business intent?
4. **Listeners:** do consumers handle the event properly, including duplicate delivery or reprocessing scenarios?
5. **Data safety:** does the event payload accidentally leak entities or unnecessary data?

`ApplicationModules.toString()` can help identify the involved modules, but **cannot answer those five questions by itself**. Event tests using `@ApplicationModuleTest`, Spring Test application events, or Spring Modulith scenario tools (per your version) are required to verify actual behavior.

### When a Database Is Involved

After migrating `DefaultCatalogOffers` from in-memory to a repository/JPA:

| Risk | Appropriate test | Why `toString()` is not enough |
| --- | --- | --- |
| Missing repository bean, context fails to start | `@ApplicationModuleTest` or integration test | Package structure does not confirm Spring wiring |
| Wrong SKU query | Database/contract test | Module model does not contain record values |
| Amount or currency mapped incorrectly | Producer contract/integration | Valid API types can still return wrong data |
| Wrong transaction or race condition | Integration/concurrency test | Valid dependencies do not prove atomicity |
| DTO accidentally returns JPA entity | API review, signature test, integration | An exposed API section might still be overly broad |
| Consumer module imports repository directly | `ApplicationModules.verify()` | This is a boundary issue, not a SQL issue |

Keeping checks at the right layer helps learners **avoid confusing model observability with runtime system correctness**.

## 10. Turning Structure Descriptions into an Investigation Tool in CI

A pipeline can run architecture tests alongside other test suites on pull requests:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

If integration tests reside in a separate task/plugin, CI must run the extra steps configured by the project. Do not assume a single `test` command runs every integration test.

### Recommended Workflow

1. **Compile:** ensure source code and Java signatures are valid.
2. **Print model when needed:** in architecture tests or diagnostic jobs, call `ApplicationModules.of(ShopApplication.class).toString()`; store logs/test reports where reviewers can read them.
3. **Block architectural violations:** call `ApplicationModules.verify()` and let the JUnit test fail on violations.
4. **Verify behavior:** run `@ApplicationModuleTest`, event, database, and integration tests as appropriate.
5. **Review topology changes:** if new modules appear, packages move, or named interfaces are renamed, cross-check against design decisions.
6. **Keep output controlled:** structural logs may contain internal package/class names, so store them within appropriate CI access scopes; do not expose them publicly if the project has security requirements.

**Do not use `try/catch` to swallow errors from `verify()`.** If you only print `toString()` and let the job PASS, the quality gate loses its purpose of guarding boundaries.

### When Should You Print the Description?

- Initially when building the architecture test suite to confirm module detection matches intent.
- In a diagnostic job or during major package/module restructurings.
- When `verify()` fails and readers need context about the application modules.
- During onboarding to introduce the codebase's current boundaries.

It is unnecessary to print a long description on every runtime request. `ApplicationModules` belongs to **structural analysis in development/test environments**, not business-traffic logging mechanisms.

## 11. Distinguishing "Observed Structure" from "Intended Structure"

A common misconception is assuming **everything displayed by `toString()` is already well-designed**. In reality, the model is built from the **current code**, including mistakes in package organization.

For example:

- If a developer accidentally places `CheckoutService` in `catalog.internal`, the model treats it as part of `catalog`, whereas the business team intends it to belong to `checkout`.
- If a `misc` package is added at the module package level and gets detected as a new application module, the model reflects its existence even if the team never agreed on a `misc` module.
- If a repository is placed in a package annotated with `@NamedInterface`, the model may treat the repository as a valid exposed API as declared, even though that is an undesirable design decision.
- If `checkout` is granted overly broad dependency permissions, `verify()` may PASS because the rule was relaxed; this does not prove the broader permission is necessary.

Therefore, the review process must compare the **actual model** against the **design intent**, not just check whether the tool runs without errors. `toString()` reveals what exists; `verify()` guards the expressed invariants; reviews and dedicated tests guard the quality of architectural decisions.

### A Structure Observation Checklist

- [ ] `ShopApplication` sits in the intended root package so Spring Modulith detects application modules properly.
- [ ] `catalog` and `checkout` are detected according to the package organization.
- [ ] Cross-module API types live in the module root package or intentional `@NamedInterface` packages.
- [ ] `catalog.internal` keeps repositories, entities, and implementations; `checkout` does not reference those types directly.
- [ ] `allowedDependencies` on `checkout` accurately expresses `catalog::offers`.
- [ ] `verify()` runs in the test suite, not just printing `toString()`.
- [ ] When modules/topology change, review the module list and expected dependency paths.
- [ ] Module, event, database, and integration tests continue to run for their respective risks.

## 12. Exercise: From Structure Description to Meaningful Verification

### Prompt

You are reviewing a pull request migrating a sales system from mixed packages into two application modules: `catalog` and `checkout`. The PR author claims that "`ApplicationModules.toString()` printed both names correctly, so the structure is definitely valid." You need to demonstrate why that conclusion is insufficient and build a reliable verification suite.

### Steps

1. **Set up the model:** place `ShopApplication` in `com.example.shop`, create packages `catalog` and `checkout`; keep implementations in `catalog.internal`.
2. **Expose the contract:** create `catalog.offers` with `@NamedInterface("offers")`, `CatalogOffers`, and `OfferQuote`.
3. **Restrict the consumer:** in `checkout/package-info.java`, set `allowedDependencies = "catalog::offers"`; inject only `CatalogOffers` into `CheckoutPricingService`.
4. **Print the description:** write `ApplicationModules.of(ShopApplication.class).toString()` in a JUnit test; observe the detected application modules without assuming a fixed string format.
5. **Write the quality gate:** add `ApplicationModules.of(ShopApplication.class).verify()` and run the baseline; distinguish the observation step from the verification step.
6. **Introduce an invalid dependency:** make `checkout` actually reference a dummy `public` type in `catalog.internal`, compile, and run `verify()`; explain why the module names are right while the dependency relationship is wrong.
7. **Introduce an API mismatch:** temporarily remove `@NamedInterface("offers")` or rename it without updating `allowedDependencies`; observe the structural change and architectural error.
8. **Introduce a behavioral bug:** keep the structure intact but change the quote amount from `120000` to `120`; verify why `toString()` and `verify()` do not catch it, while `@ApplicationModuleTest` needs assertions to catch it.
9. **Restore:** revert all intentional faults, re-run architecture and behavior tests, and add event/database/integration tests if the system includes those components.
10. **Integrate into CI:** require compilation, `verify()`, and mandatory behavior tests to PASS; keep the description output as diagnostic support rather than using string snapshots as the primary gate.

### Expected Outcome Table

| State | Output from `toString()` | `verify()` | Behavior tests |
| --- | --- | --- | --- |
| Both modules valid, dependencies valid, price valid | Used to read the structure | **PASS** | **PASS** |
| Both modules valid, `checkout` uses `internal` | May still detect both modules cleanly | **FAIL** | May not detect |
| Both modules valid, named interface renamed incorrectly | Used to inspect current structure | **FAIL** | May not detect |
| Both modules valid, dependencies valid, wrong price | Looks unchanged | **PASS** | **FAIL** if test asserts price |
| Code placed in wrong package, breaking ownership boundary | May show model differs from expectations | Depends on declared rules | Needs code organization review |

These are **expected outcomes for the illustrative scenarios**, not execution logs from a specific project.

### Self-Assessment Questions

**1. Why is `toString()` useful yet not an architecture test?** Because it provides a readable description of the model without enforcing assertions that dependencies comply with all architectural rules.

**2. When `verify()` fails, why should you print the model before calling it?** To capture module detection and package organization context in the logs even when the test throws an error.

**3. Should you assert exact equality on the entire `toString()` output?** Usually not. The format is not a stable machine-readable contract; assert real architectural invariants and use `verify()` as the gate.

**4. What if module tests PASS while `verify()` FAILS?** Successful bean initialization and local behavior do not fix an invalid cross-module dependency; you must fix the dependency direction or scope.

**5. What if `verify()` PASSES while quote data is wrong?** The architecture does not violate the checked rules, but you need to fix the implementation and expand producer/consumer contract, database, or integration test coverage.

## 13. Key Takeaways

**`ApplicationModules.toString()` helps observe and interpret the module model detected by Spring Modulith.** Use it when exploring structure, onboarding, reviewing refactors, or diagnosing verification failures; do not rely on an immutable string format. **`ApplicationModules.verify()` is the step that adjudicates architectural boundaries**, including unexposed dependencies, `allowedDependencies`, and cycles. Finally, **`@ApplicationModuleTest`**, event testing, database testing, integration testing, and runtime observability provide evidence of real behavior. Combined into a **CI quality gate**, these tools keep a model both easy to understand and protected in its boundaries and behavior.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
