# Generating Module Documentation to Inspect Architecture

A Spring Modulith system can function properly while gradually accumulating **cross-module dependencies**, exposing too many internal types, or forming hard-to-spot dependency cycles. When developers only view code class by class, the bigger picture of **which module owns which functionality and which module depends on which** is easily lost.

Spring Modulith provides the `ApplicationModules` model alongside `org.springframework.modulith.docs.Documenter` to **generate architectural documentation from the application structure**. Automatically generated documentation—especially application module diagrams and per-module descriptions—helps the team inspect, discuss, and check whether the current structure still aligns with the intended design.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** program. We will build an example, generate module documentation, read the dependency paths, combine **`ApplicationModules.verify()`** as a quality gate, and then clarify the complementary roles of **`@ApplicationModuleTest`**, event tests, database tests, and CI integration.

> **Keep in mind from the start:** Automatically generated documentation reflects **the architectural model that Spring Modulith detects**, not an assertion that every design decision is sound. **`Documenter` is for describing; `verify()` is for verifying structural rules; behavioral testing and runtime observability address different questions.**

## 1. Why Generate Documentation Instead of Only Drawing Diagrams Manually?

Suppose an application has three modules: `catalog`, `checkout`, and `shipping`:

- `catalog` manages products, pricing, and product data.
- `checkout` creates orders and needs to look up quotes from `catalog`.
- `shipping` prepares deliveries upon receiving an order-created event.

The team might initially draw a diagram like this:

```mermaid
flowchart LR
    C["catalog"] -->|offers API| O["checkout"]
    O -->|event| S["shipping"]
```

However, this diagram easily causes confusion about **source-code dependency direction**. Statically, `checkout` references `catalog`'s API; `shipping` references **the event type exposed by `checkout`**. Therefore, a more accurate compile-time dependency diagram is:

```mermaid
flowchart LR
    SHIPPING["shipping"] -->|"uses checkout::events"| CHECKOUT["checkout"]
    CHECKOUT -->|"uses catalog::offers"| CATALOG["catalog"]
```

A business-flow diagram showing "where information flows" and a diagram showing "which module's code depends on which module" **do not necessarily point in the same direction**. This is why architectural documentation should be generated from the application model and accompanied by clear explanations.

| Manual documentation | Documentation generated from `ApplicationModules` |
| --- | --- |
| Convenient for presenting goals or target architecture | Useful for reflecting the structure detected from code |
| Can become stale after package/import changes | Can be regenerated after every change |
| Allows adding business context absent from code | Closely tracks detected application modules and analyzed relationships |
| Does not automatically catch invalid dependencies | Can be paired with `verify()` and tests to block invalid dependencies |
| Still requires maintenance | Still requires review to confirm the detected model **matches design intent** |

**The goal is not to eliminate all manual diagrams**, but to use them for business explanations while using generated documentation to cross-check against actual code.

## 2. What Roles Do `ApplicationModules`, `Documenter`, and `verify()` Play?

These concepts often appear together, so it helps to distinguish them:

| Component | Primary role | What it does not guarantee |
| --- | --- | --- |
| `ApplicationModules.of(...)` | Initializes the application module model from the application/config class | Does not yet conclude that dependencies are valid |
| `ApplicationModules.toString()` | Produces a textual description for quick model inspection | Does not itself act as an architecture test |
| `Documenter` | Generates visual documentation, such as PlantUML diagrams and module docs depending on the version | Does not fix bad relationships; is not a runtime tracer |
| `ApplicationModules.verify()` | Checks structural rules such as out-of-API dependencies, boundaries, and cycles | Does not prove SQL, transactions, events, or business logic are correct |
| `@ApplicationModuleTest` | Tests module bootstrapping and behavior in a Spring test context | Does not replace `verify()` or full topology descriptions |
| Event/database/integration tests | Verify runtime behavior and real collaboration | Do not replace static boundary evaluation |

Typically, a sound workflow is **build model → verify → generate docs → read and review → run behavioral tests**. Generating documentation enables observation; having `verify()` PASS is what turns the architecture test into a quality gate.

## 3. Building a Sample Application with Clear Boundaries

Suppose the startup class `ShopApplication` is in `com.example.shop`. Under default module detection conventions, direct subpackages may be detected as application modules:

```text
com.example.shop
├── ShopApplication.java
├── catalog/                               ← catalog module
│   ├── offers/
│   │   ├── package-info.java             ← @NamedInterface("offers")
│   │   ├── CatalogOffers.java
│   │   └── OfferQuote.java
│   └── internal/
│       ├── PriceRepository.java
│       └── DefaultCatalogOffers.java
├── checkout/                              ← checkout module
│   ├── package-info.java                  ← uses catalog::offers
│   ├── CheckoutService.java
│   ├── events/
│   │   ├── package-info.java             ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       └── OrderRepository.java
└── shipping/                              ← shipping module
    ├── package-info.java                  ← uses checkout::events
    └── OrderPlacedListener.java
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

### Module `catalog` Exposes a Quote Contract

File `catalog/offers/package-info.java`:

```java
/**
 * Quote lookup contract for other application modules.
 * Does not expose repositories or persistence entities.
 */
@org.springframework.modulith.NamedInterface("offers")
package com.example.shop.catalog.offers;
```

Two API types:

```java
// catalog/offers/OfferQuote.java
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
// catalog/offers/CatalogOffers.java
package com.example.shop.catalog.offers;

import java.util.Optional;

public interface CatalogOffers {
    Optional<OfferQuote> findBySku(String sku);
}
```

`catalog.internal` implements the API and manages the repository. Other modules do not need to import the repository to retrieve prices.

### Module `checkout` Uses Only `catalog::offers`

File `checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::offers"
)
package com.example.shop.checkout;
```

Example service:

```java
// checkout/CheckoutService.java
package com.example.shop.checkout;

import com.example.shop.catalog.offers.CatalogOffers;
import com.example.shop.catalog.offers.OfferQuote;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogOffers offers;

    public CheckoutService(CatalogOffers offers) {
        this.offers = offers;
    }

    public Optional<OfferQuote> quoteFor(String sku) {
        return offers.findBySku(sku);
    }
}
```

### Module `checkout` Exposes Events to `shipping`

Create `checkout/events/package-info.java`:

```java
/**
 * Business events from checkout for integrating modules.
 * Payload carries only required data; does not return entities.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.checkout.events;
```

```java
// checkout/events/OrderPlaced.java
package com.example.shop.checkout.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "checkout::events"
)
package com.example.shop.shipping;
```

Listener:

```java
// shipping/OrderPlacedListener.java
package com.example.shop.shipping;

import com.example.shop.checkout.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Initialize shipping work using event.orderId().
        // In a real system, handle retries, errors, and transactions.
    }
}
```

This is **code illustrating dependency relationships**, not a complete application: you need a `CatalogOffers` implementation, order-creation/event-publishing logic for `OrderPlaced`, repositories, and an appropriate Spring Test environment when testing behavior.

**The two architectural relationships to observe on the diagram** are `checkout -> catalog` and `shipping -> checkout`. The `offers` and `events` packages are named interfaces, **not standalone application modules**.

## 4. Adding the Documentation Tool to Test Scope

Spring Modulith includes the `spring-modulith-docs` module, which provides `org.springframework.modulith.docs.Documenter`. In a project already managing Spring Modulith versions via a BOM or dependency management mechanism, you can add this dependency to test scope.

With Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <scope>test</scope>
</dependency>
```

These are **additional configuration snippets**, not complete build files. The project needs Spring Modulith core, Spring Boot, and compatible JUnit; dependency versions must be managed consistently. If not using a BOM/dependency management, specify compatible versions matching your actual setup.

Placing `Documenter` in **test scope or a documentation generation task** usually makes more sense than embedding diagram generation logic inside the application's runtime request flow.

## 5. Generating PlantUML Diagrams from `ApplicationModules`

JUnit example using `Documenter`:

```java
// src/test/java/com/example/shop/ModulithDocumentationTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTest {

    @Test
    void createsArchitectureDiagrams() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        // Verify first: avoid creating the impression that a valid-looking
        // diagram means architectural boundaries have been verified.
        modules.verify();

        // Module overview diagram.
        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
```

The calls in the example mean:

- `ApplicationModules.of(ShopApplication.class)` creates the model from the application.
- `modules.verify()` confirms baseline architectural rules before generating docs.
- `writeModulesAsPlantUml()` creates an **overview representation of relationships between modules** in PlantUML format.
- `writeIndividualModulesAsPlantUml()` creates representations focused on **individual modules**, useful when many relationships make the overview diagram too dense.

Depending on the library version, `Documenter` also supports combined documentation generation or descriptive module docs (commonly called a **module canvas**). Specific APIs and output options may vary by version; consult the Javadoc/reference for the version declared in your build.

### Variant for Combined Documentation Generation

Another commonly used invocation with `Documenter`:

```java
@Test
void createsCompleteModuleDocumentation() {
    ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    modules.verify();

    new Documenter(modules).writeDocumentation();
}
```

You can use **whichever approach** fits your goal: generating only diagrams via explicit methods or calling the combined documentation method. You do not need to run both in the same test suite if they produce duplicate artifacts.

**Important note on outputs:** filenames, default output paths, and exact contents of each artifact depend on the Spring Modulith version, `Documenter` options, and build system. Do not hardcode a path as if it were a stable contract; observe where `Documenter` actually writes files in your project and configure CI to archive the right directory.

## 6. Reading Generated Diagrams to Inspect Architecture

### 6.1. What Questions Does the Overview Diagram Answer?

The module overview diagram helps the team see:

1. Which **application modules** Spring Modulith is detecting.
2. Which modules each module **statically depends on** according to the modeled representation.
3. Whether the model exhibits **reverse dependencies**, **cycles**, or a module connecting to too many other modules.
4. Which areas need closer inspection via individual diagrams and source code.

For our sample application, the intended dependency directions are:

```mermaid
flowchart LR
    SHIPPING["shipping"] -->|"checkout::events"| CHECKOUT["checkout"]
    CHECKOUT -->|"catalog::offers"| CATALOG["catalog"]
```

**This is the expected architectural diagram**, not a verbatim snapshot of PlantUML generated from a specific running project. The actual diagram may show different components and labels depending on the detected model and display options.

A helpful reading technique is to verbalize each arrow as a sentence: "`checkout` knows about `catalog`'s quote API"; "`shipping` knows about `checkout`'s event type." Then ask **why that relationship is necessary**, whether it aligns with `allowedDependencies`, and whether it prevents the owning module from refactoring independently.

### 6.2. When Are Per-Module Diagrams Useful?

When an application has many modules, an overview diagram can turn into a "spiderweb." A dedicated diagram for `checkout` helps focus on:

- Which modules `checkout` uses.
- Which modules depend on `checkout`.
- The exposed API surface the team must maintain, combined with package and annotation details.
- Potential impact if an interface is renamed or a public type is moved.

Do not assume a per-module diagram **automatically displays every method, class, and annotation**. If you need to answer a Java-type-level question, read the package source and use appropriate checks/APIs instead of guessing from the diagram rendering.

### 6.3. What Does a Module Canvas Add?

Some documentation capabilities of Spring Modulith describe each application module as a **module canvas**: aggregating information developers need when exploring a module and its integration points. Depending on version and configuration, sections may cover exposed interfaces, dependencies on other modules, detected Spring components, and events.

Use the module canvas as an **index for investigation**; do not treat the presence of a bean or event in documentation as proof that the bean initialized successfully or that the event was actually published at runtime.

| Documentation layer | Questions to ask |
| --- | --- |
| Whole application | Do major modules and dependency directions match the design? |
| Individual module | Who depends on this module and which modules does it use? |
| API/module canvas | Are the exposed API and integration points easy to understand and minimal? |
| Code and JavaDoc | Exactly which classes/methods/DTOs belong to the contract, and with what semantics? |
| Architecture/behavior tests | Which rules and behaviors have actually been verified? |

## 7. Observing Structure Is Not the Same as Validating Rules

`Documenter` and `ApplicationModules.verify()` handle **two different responsibilities**:

```mermaid
flowchart TD
    SOURCE["Source code + packages + annotations"] --> MODEL["ApplicationModules"]
    MODEL --> VERIFY["verify(): check rules"]
    MODEL --> DOCS["Documenter: generate descriptions and diagrams"]
    VERIFY --> GATE["JUnit / CI quality gate"]
    DOCS --> REVIEW["Code review / onboarding / change analysis"]
    REVIEW --> CHANGE["Propose architectural adjustments"]
    CHANGE -.-> SOURCE
```

A diagram can display an unintended dependency path, yet **it does not block a commit on its own**. Conversely, `verify()` produces a verification outcome that can fail a JUnit test on violations.

Separating the architecture test makes mandatory conditions clear to developers:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesAllModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Among core rules, verification can detect:

- Dependency relationships creating cycles between application modules.
- External modules using types outside the exposed API of a **closed module**.
- Consumer module dependencies exceeding the `allowedDependencies` list.

**An important limitation:** `verify()` checks against **the rules that have been declared**. If a repository is moved into an exposed package or `allowedDependencies` is broadened too far, the model may remain rule-compliant while **no longer matching design intent**. Thus, reviewing diagrams and the API surface remains essential.

## 8. Experiment Suite Using Documentation to Detect "Architectural Drift"

Keep a valid baseline, then make temporary changes one by one to practice reading diagrams and interpreting tests:

| Experiment | Change | What to observe in documentation | Expected `verify()` result |
| --- | --- | --- | --- |
| **A — Baseline** | `checkout` uses `catalog::offers`; `shipping` uses `checkout::events` | Dependency directions match design | **PASS** if entire model is valid |
| **B — Shortcut into internal** | `checkout` references a public type in `catalog.internal` | Relationship between the two modules still appears; must inspect API level in code | **FAIL** for using unexposed part |
| **C — Wrong named interface** | `checkout` uses a `catalog::events` type without permission | May still show the same module pair on the overview diagram | **FAIL** for exceeding `allowedDependencies` |
| **D — Cycle** | Add `catalog -> checkout` when `checkout -> catalog` already exists | Diagram may reveal bidirectional link | **FAIL** due to cyclic dependency |
| **E — Interface rename mismatch** | Rename `@NamedInterface("offers")` to `"pricing"` without updating `checkout` | Model and API metadata change; may not show a new arrow | **FAIL** due to mismatched permission |
| **F — Wrong package placement** | Move a `checkout` class into `catalog.internal` | Owning module for the class is detected differently than expected | **Depends on rules**; needs review |
| **G — Overly broad exposure** | Move repository into `catalog.offers` | Module names may stay the same, diagram still looks "clean" | May **PASS**; needs API review |
| **H — Wrong data** | `CatalogOffers` returns wrong price while using the right API | Structure diagram may look unchanged | May **PASS**; behavior tests must catch it |

These outcomes are **exercise expectations**, not claims of having run tests on a specific repository. Individual generated diagrams may vary by version and configuration.

### Experimenting with Invalid Dependencies While Java Still Compiles

If `DefaultCatalogOffers` in `catalog.internal` is package-private, `checkout` cannot import it; a Java compilation error occurs before Spring Modulith checks architecture. To test Modulith's boundary checks in isolation, use **a dummy public type** inside `catalog.internal` and actually reference it from a field or method in `checkout`. An unused `import` statement might not create a dependency visible to bytecode analysis.

After the experiment, remove the intentionally faulty code and re-run both architecture tests and documentation generation to restore the baseline.

### Why Is Documentation Useful Even When It Does Not Always Show Violations?

A `checkout -> catalog` edge can appear in both cases:

- `checkout` properly uses `CatalogOffers`.
- `checkout` improperly uses `catalog.internal.PriceRepository`.

Viewed at the **module level**, both have the same dependency direction. The error lies in **the specific API being used**. Therefore, the overview diagram helps locate relationships to examine, while **`verify()` and reading the referenced types** distinguish valid from invalid usage.

## 9. Checking Documentation Diffs in Pull Requests

Regenerating documentation can surface changes that are hard to notice when reading Java diffs alone:

- A new application module appears after adding a top-level package.
- A dependency direction flips or a new consumer module is added.
- A previously low-coupling module becomes a hub connecting many modules.
- A module splits or merges due to detection configuration changes.
- A named interface or consumer permission is renamed, requiring cross-checks with related modules.

An effective review workflow:

1. **Regenerate documentation** at the pull request's code state rather than relying on old diagrams.
2. **Read the overview diagram** to spot new modules and dependency edges.
3. **Read per-module diagrams** for modified modules.
4. **Cross-check business intent:** does the new module have a single clear responsibility? Is the new dependency necessary?
5. **Verify contracts:** are named interfaces, public types, and `allowedDependencies` kept narrow and synchronized?
6. **Run `verify()` and behavior tests** to guard properties that documentation does not prove.

**Do not use verbatim line-by-line snapshots of PlantUML/AsciiDoc as the sole criterion to block PRs.** Ordering or rendering structure may change across tool versions; a formatting change is not necessarily an architectural error. If custom invariants must be enforced, use assertions designed for the model or dedicated architecture checks.

### Short Review Checklist Example

| Question | Answer required before merging |
| --- | --- |
| Any new application module? | Name and responsibility agreed upon, not an accidental package |
| Any new dependency arrow? | Explanation of why the consuming module needs the provider's API |
| Does any dependency reach into internal? | No; `verify()` test guards the boundary |
| Any newly exposed API? | Signatures, DTOs, and JavaDoc reviewed |
| Any new integration event? | Event payload, emission timing, listeners, and retry behavior tested |
| Does CI regenerate docs? | Clear step exists, artifacts are located, and reviewers can access them when needed |

## 10. Combining Documentation with `@ApplicationModuleTest` to Verify Behavior

Diagrams only reflect modules and static dependencies. They do not confirm that Spring creates the expected beans or that a call returns the right data.

A test for the `catalog` module can exercise the public API:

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
    void exposesPublicOffersContract() {
        assertThat(offers).isNotNull();
    }
}
```

This is a **bootstrap/wiring test**; it does not yet prove quotes are accurate. In a real project, add tests for `findBySku` with existing/missing SKUs, monetary values, rounding rules, and invalid inputs.

If the implementation uses a database, provide a datasource and appropriate test data. When the application swaps repositories, module documentation may remain nearly unchanged—**which can be a good sign** because the public boundary stayed stable—yet persistence tests must still run.

### Events: A Clean Diagram Can Still Misbehave

Similarly, a diagram may confirm that `shipping` only references `OrderPlaced` in `checkout::events`. Nevertheless, you still need to check:

| Event question | Appropriate check |
| --- | --- |
| Does `checkout` actually publish `OrderPlaced` when an order succeeds? | Producer/event test |
| Are the `orderId` and `occurredAt` payloads accurate? | Event contract test |
| Does the `shipping` listener process the event properly on arrival? | `@ApplicationModuleTest`/integration test |
| Can the event be reprocessed without creating duplicate shipments? | Idempotency test |
| Is the event handled at the right transactional boundary? | Transaction/event integration test |
| Does the listening module have proper reference permissions? | `ApplicationModules.verify()` |

In Spring Modulith, listeners annotated with `@ApplicationModuleListener` have event-handling semantics that must be understood for your version. Processing mechanics, durability, or delivery ordering cannot be deduced simply by looking at an arrow on a diagram.

## 11. Relationship with Database and Integration Testing

While the architectural model is generated from code, internal packages and the real application can evolve rapidly:

- `catalog` moves from in-memory to JPA.
- `checkout` adds transactions and order-persistence logic.
- `shipping` calls an external carrier service or persists delivery progress.

These changes can preserve **valid architectural arrows** while introducing numerous runtime regressions:

| Risk | Visibility in documentation | Additional testing needed |
| --- | --- | --- |
| Wrong price returned from repository | Not necessarily visible | Database/producer contract test |
| Order creation transaction rolls back incorrectly | Cannot be inferred from diagram | Integration/transaction test |
| `CatalogOffers` bean lacks an implementation | Not proven by documentation | `@ApplicationModuleTest` or `@SpringBootTest` |
| Right event type emitted at wrong time | Not proven by documentation | Event/transaction test |
| `shipping` directly references `checkout.internal` | May still show the same module edge | `verify()` |
| A JPA entity type leaks into public API | Overview diagram may not reflect enough detail | API signature review/test |

Thus, maintain an **evidence pyramid**: diagrams observe topology; `verify()` enforces rules; module and integration tests confirm behavior; runtime observability helps diagnose live execution flows.

## 12. Integrating Doc Generation into CI Without Confusing It with a Quality Gate

A practical workflow should separate **artifact generation** from **PASS/FAIL checks**.

Example running JUnit tests with Gradle:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

If you want to run only the documentation generation test during development, use your build tool's test filter, for example with Gradle:

```bash
./gradlew test --tests 'com.example.shop.ModulithDocumentationTest'
```

With Maven Surefire:

```bash
mvn -Dtest=ModulithDocumentationTest test
```

Test filtering only helps preview docs quickly; **the main pipeline must still run mandatory architecture and behavior tests**. If the documentation test calls `modules.verify()`, it can also fail on architectural issues, but keeping a standalone `ModulithArchitectureTest` keeps the quality gate's intent unmistakable.

### Recommended CI Workflow

```mermaid
flowchart TD
    PR["Pull request"] --> COMPILE["Compile"]
    COMPILE --> ARCH["Architecture test: verify()"]
    ARCH --> TESTS["Module / event / database / integration tests"]
    TESTS --> DOC["Generate diagrams and module documentation"]
    DOC --> ARTIFACT["Save documentation as CI artifact"]
    ARTIFACT --> REVIEW["Reviewers cross-check architecture"]
```

**Implementation tips:**

1. Add the `spring-modulith-docs` dependency in the appropriate scope.
2. Create a clearly named JUnit test or documentation generation task using `Documenter`.
3. Run the `verify()` architecture test on every PR, ensuring failures produce a **non-zero exit**.
4. Run module, event, and database/integration tests per project configuration; note that a single `test` command might not include integration tests placed in separate tasks/plugins.
5. After generating docs, verify that output files are actually created at the **observed or configured** path, then pass that directory to CI's artifact upload step.
6. During review, compare design intent against the new diagrams/module canvas; require justification for new dependencies or APIs.
7. Do not auto-commit generated files to the repository without a clear convention. You can use CI artifacts to avoid noisy diffs; if the team chooses to commit docs, establish a consistent regeneration mechanism.

Note: Java code invoking `Documenter` **does not automatically upload** CI artifacts or grant access to docs; storing and publishing them is the pipeline's responsibility. Additionally, diagrams may contain internal class/package names, so apply appropriate storage and access-control policies.

### Why Not Use Documentation as Sole Evidence?

Suppose a PR moves `PriceRepository` from `catalog.internal` directly into `catalog.offers`. Documentation might still show the right modules and dependency directions. `verify()` might also PASS because the repository now sits inside the exposed API. Yet **this change exposes persistence internals**; only code review or an explicit API-surface check can stop it.

Hence, automatically generated documentation is **a discussion and observation tool**, not a "blank check" to expand APIs arbitrarily.

## 13. Common Pitfalls When Generating and Reading Module Docs

**1. Running `Documenter` without running `verify()`.** The system can still generate diagrams when invalid dependencies exist. Keep architecture tests as an explicit gate.

**2. Confusing business arrows with source-code dependency arrows.** Events may flow from `checkout` to `shipping`, while the listener's Java dependency points from `shipping` to the event type exposed by `checkout`.

**3. Treating a named interface as a separate application module.** `catalog.offers` still belongs to the `catalog` module; `@NamedInterface` only exposes a group of API types.

**4. Hardcoding generated paths and filenames without verifying.** Output locations and naming vary across versions and build configs; check the actual directory before uploading artifacts.

**5. Using verbatim documentation snapshots instead of architectural verification.** Formatting/display details can change, producing false positives or missing semantic drift.

**6. Making a module open to simplify diagrams/tests.** An open module relaxes internal boundaries; it is not an automatic fix for a bad dependency.

**7. Assuming a module canvas proves beans work properly.** A module canvas describes the model; `@ApplicationModuleTest` and runtime tests confirm wiring, data, and transactions.

**8. Inspecting only the overview diagram.** Module-level diagrams may not distinguish a valid dependency on a named interface from an invalid dependency on `internal`; you need `verify()` and inspection of code/module details.

**9. Forgetting to regenerate documentation during module refactoring.** Stale diagrams can mislead reviewers about the new architecture. Always regenerate from the same commit under review.

**10. Assuming CI tested every integration just because `./gradlew test` PASSED.** Depending on the project, integration tests may live in separate tasks or plugins; gate quality depends on which jobs actually execute.

## 14. Exercise: Using Generated Documentation to Spot Invalid Dependencies

### Context

A sales application has three modules: `catalog`, `checkout`, and `shipping`. The development team needs a **reproducible architectural documentation suite** for PR reviews while automatically blocking dependencies that violate contracts.

### Step-by-Step Tasks

1. **Set up modules:** create `ShopApplication` in `com.example.shop`; place `catalog`, `checkout`, and `shipping` as direct subpackages.
2. **Expose the quote API:** create `catalog.offers`, declare `@NamedInterface("offers")`, define `CatalogOffers` and `OfferQuote`; keep implementations in `catalog.internal`.
3. **Expose the event type:** create `checkout.events` with `@NamedInterface("events")` and `OrderPlaced`.
4. **Restrict consumers:** `checkout` uses only `catalog::offers`; `shipping` uses only `checkout::events`.
5. **Create the architecture test:** write `ApplicationModules.of(ShopApplication.class).verify()` and confirm the baseline has no invalid dependencies.
6. **Generate docs:** use `Documenter` with `writeModulesAsPlantUml()` and `writeIndividualModulesAsPlantUml()` or the appropriate combined documentation method; inspect the generated outputs.
7. **Read the diagrams:** identify `checkout -> catalog` and `shipping -> checkout`; explain why business flow direction can differ from code dependency direction.
8. **Introduce an API-level error:** make `checkout` reference a dummy public type in `catalog.internal`. Recompile and run `verify()`; explain why the overview diagram alone is not conclusive.
9. **Introduce a module-level error:** add a `catalog -> checkout` dependency to form a cycle alongside the reverse edge. Observe the change in the diagram and the test failure.
10. **Introduce a behavioral bug:** keep module relationships valid while returning a wrong quote. Contrast why docs and `verify()` may PASS while `@ApplicationModuleTest`/database tests must FAIL when proper assertions exist.
11. **Restore and verify:** remove the faulty code, regenerate docs, and run the architecture test along with related behavior tests.
12. **Integrate into CI:** run required verification suites, generate and store documentation as an artifact so reviewers can cross-check against the same commit.

### Expected Outcomes

| Situation | Module documentation | `verify()` | Runtime tests |
| --- | --- | --- | --- |
| Structure and behavior valid | Reflects expected modules and dependencies | **PASS** | **PASS** |
| Dependency on internal type of another module | Overview diagram may still resemble baseline | **FAIL** | May not detect |
| New cycle between modules | May reveal the new dependency edge | **FAIL** | May not notice |
| Repository accidentally exposed in API | May still render as a valid model | May **PASS** | Needs API review/check |
| Wrong quote, valid boundaries | Structure may remain unchanged | May **PASS** | **FAIL** when tests assert expected values |

**These are expected outcomes for the exercise**, not reports from running a build/test in a specific repository.

### Self-Assessment Questions

**1. Why is documentation generated from `ApplicationModules` more reliable about current structure than hand-drawn diagrams?** Because it originates from the model built from code/configuration at generation time, reducing the risk of missed changes; yet it still must be compared against architectural intent.

**2. Why does `Documenter` not replace `ApplicationModules.verify()`?** Because generating descriptions does not adjudicate whether every dependency is valid or fail tests against enforced rules.

**3. Why can `shipping -> checkout` be the accurate direction on a dependency diagram even though events flow from `checkout` to `shipping`?** Because `shipping` must reference the `OrderPlaced` type exposed by `checkout`; compile-time dependency direction is determined by the consuming code.

**4. When diagrams are unchanged but a database test FAILS, should you conclude the documentation is wrong?** No. Static topology and runtime data are two separate layers of information; fix the behavior and keep the appropriate tests.

**5. When adding a new named interface, what must be checked?** The exposed package, public types/DTOs/events, consumer `allowedDependencies`, existing dependencies, architecture tests, behavior tests, and regenerated documentation.

## 15. Key Takeaways

**Generating module documentation is a way to observe and verify the architectural evolution of Spring Modulith.** From `ApplicationModules.of(...)`, use **`Documenter`** to produce overview diagrams, per-module diagrams, and descriptive docs appropriate to your project version. Read them to cross-check **owning modules, dependency directions, and exposed APIs** against the intended design. Use **`ApplicationModules.verify()`** as the structural quality gate, rather than substituting diagrams or text snapshots for rule adjudication. Finally, maintain **`@ApplicationModuleTest`**, event tests, database tests, integration tests, and runtime observability to confirm behavior. Combined in **CI**, documentation helps the team understand the architecture while tests prevent invalid dependencies and regressions.

### References

- [Spring Modulith Reference — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
