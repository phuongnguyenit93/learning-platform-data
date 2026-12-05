# Self-Assessment Using Package Trees and Verification Evidence

Before sending a modular monolith design for review, the development team can self-check most structural risks using two sources of evidence: the **package tree** and **verification results**. The package tree shows what areas the code is organized into, which packages appear to be APIs, and which contain internal implementation. Spring Modulith's verification analyzes detected application modules and reports dependencies that violate architectural rules.

These two sources complement each other. The package tree helps reviewers understand structure and ask questions about boundaries. Verification confirms dependency, cycle, and encapsulation rules across analyzed classes. However, a tidy-looking package tree or a passing verification test is not enough to prove a good design. The team must still inspect business ownership, contracts, transactions, events, and data.

In `SPRING_MODULITH_MODULE_MODEL`, this lesson provides a repeatable self-assessment process: collecting the package tree, identifying modules and APIs, cross-checking dependency metadata, running architecture verification, classifying evidence, recording findings, and preparing a concise report to hand off to reviewers.

## 1. Self-Assessment Objectives

After completing this lesson, you will be able to:

- Read a package tree to identify application modules and internal packages.
- Cross-check package structure against package metadata.
- Identify public API packages, Named Interfaces, and internal packages.
- Spot noteworthy dependencies from imports and package references.
- Understand `ApplicationModules.verify()` output.
- Distinguish structural evidence from behavioral evidence.
- Document violations, locations, consumers, providers, and impact severity.
- Produce a checklist and self-review report before submitting a design review.

The goal is not to score code by package count or violation count. The goal is to substantiate module boundary decisions with verifiable evidence.

## 2. Two Primary Sources of Evidence

### Package Tree

A package tree is a snapshot of source package structure at a point in time. It helps answer:

- Which root-level packages sit beneath the application package?
- Which packages appear to be a business capability?
- Do modules have their own `internal` packages?
- Are there overly broad `shared`, `common`, or `util` packages?
- Are APIs and implementations placed in easily distinguishable locations?
- Are any subpackages exposed as Named Interfaces?

The package tree is evidence of how code is organized. It does not prove which dependencies are actually used, because a package can import types from another package in ways a directory tree does not show.

### Verification Evidence

Verification evidence is the result of checking the application module structure with Spring Modulith, typically via:

~~~java
ApplicationModules.of(ShopApplication.class).verify();
~~~

The output helps confirm the rules Spring Modulith checks on detected modules, such as:

- No dependency cycles between application modules.
- Modules do not access unexposed internal packages of other modules.
- Dependencies declared via `allowedDependencies` are respected.
- Configured additional verifications can also execute.

Verification is evidence about the specific rules that ran. It does not automatically evaluate business cohesion, module naming quality, API semantics, or data compatibility.

## 3. Collect the Package Tree with the Right Scope

Before self-reviewing, identify the application's root package. For example:

~~~text
com.acme.shop
~~~

An illustrative package tree:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java
│   ├── InventoryAvailability.java
│   ├── InventoryReservation.java
│   ├── events
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
├── order
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── internal
│       ├── PlaceOrderService.java
│       └── OrderRepository.java
└── catalog
    ├── package-info.java
    ├── ProductCatalog.java
    └── internal
        └── ProductRepository.java
~~~

This is an example of source structure. When self-assessing a real project:

1. Select the application's exact source root.
2. Record the root package containing the Spring Boot application class.
3. List direct subpackages.
4. Expand module packages to reveal APIs, Named Interfaces, and `internal` packages.
5. Cross-check `package` declarations in source files in case folder names and package declarations diverge.
6. Record the point in time or commit that the package tree represents.

Do not mix test source packages into the production package tree without explicitly noting it. Test fixtures can simulate modules or packages that do not exist in production code.

## 4. Identify Modules from the Package Tree

With the default configuration, Spring Modulith detects application modules from direct subpackages of the application's root package. In the example above, `inventory`, `order`, and `catalog` are module candidates.

Ask yourself:

- Does each top-level package represent a business capability?
- Is there a top-level package holding only shared classes without clear ownership?
- Is a single capability split across multiple modules merely by framework or class kind?
- Are multiple unrelated responsibilities grouped into the same module?
- Are there packages outside the root package that the team assumes Spring Modulith detects when in reality it does not?

For example, the following structure is usually a sign requiring investigation:

~~~text
com.acme.shop
├── controller
├── service
├── repository
├── entity
└── util
~~~

This is partitioning by technical layer. It obscures which business module owns use cases, data, and APIs. Classes for `order`, `inventory`, and `catalog` may be mixed together in the same `service` or `repository` package.

Organizing by capability is usually much easier to review:

~~~text
com.acme.shop
├── order
│   ├── api
│   └── internal
├── inventory
│   ├── api
│   └── internal
└── catalog
    ├── api
    └── internal
~~~

Specific package names may differ, but each module should have responsibilities and ownership clear enough to explain.

## 5. Distinguish Root Packages, Named Interfaces, and Internal Packages

In a closed module, the root package is normally the default API package. Subpackages do not automatically become APIs just because classes inside them are declared `public`. A subpackage can be exposed intentionally via a Named Interface.

For example:

~~~text
inventory
├── InventoryAvailability.java
├── events
│   ├── package-info.java
│   └── StockReserved.java
└── internal
    ├── DefaultInventoryAvailability.java
    └── InventoryRepository.java
~~~

Annotate each element for yourself:

| Package/Type | Intended Role | Review Question |
|---|---|---|
| `inventory` | Default API package | Does it contain only contracts needed by consumers? |
| `inventory.events` | Named Interface if annotated | Which consumers need the event contracts? |
| `inventory.internal` | Internal implementation | Do any external modules import this package? |
| `InventoryAvailability` | Public API | Is the contract stable and aligned with the capability? |
| `InventoryRepository` | Persistence implementation | Is it leaked outside the module? |

Open `package-info.java` to confirm metadata. Do not infer solely from folder names like `events` or `internal`. A folder named `internal` does not guarantee Spring Modulith treats everything as expected if package declarations or module configuration differ from assumptions.

## 6. Read `package-info.java` as Architectural Evidence

Package metadata establishes module identity, display name, allowed dependencies, and Named Interfaces.

Example `inventory` module:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

`events` Named Interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
~~~

`order` module restricting dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order",
        displayName = "Order Processing",
        allowedDependencies = { "inventory", "catalog" }
)
package com.acme.shop.order;
~~~

During review, record:

- The provider's module identifier.
- The display name so readers recognize the capability.
- The permitted dependencies.
- Which Named Interfaces are exposed.
- Whether metadata is consistent with the package tree and actual imports.

If `allowedDependencies` is not declared, do not conclude that all dependencies are restricted by an allowlist. Distinguish core rules on cycles and encapsulation from an explicitly declared dependency policy.

## 7. Find Dependencies from Package Trees and Source References

The package tree shows where packages live, while source references show which modules depend on which modules.

For example:

~~~text
order.internal.PlaceOrderService
  imports inventory.InventoryAvailability
  imports catalog.ProductCatalog

inventory.internal.DefaultInventoryAvailability
  imports inventory.internal.InventoryRepository

reporting.StockReport
  imports inventory.internal.InventoryRepository
~~~

The first two dependencies may align with exposed APIs. The dependency from `reporting` to `inventory.internal.InventoryRepository` is a sign of an encapsulation violation needing investigation.

During self-review:

1. Pick consumer classes in each module.
2. Record imports belonging to other modules.
3. Determine whether each import points to a root package, Named Interface, or `internal` subpackage.
4. Compare actual dependencies against `allowedDependencies`.
5. Determine whether the dependency is business-necessary or merely technical convenience.

Do not treat every import as an inter-module dependency. Imports from the JDK, Spring Framework, or third-party libraries are not module dependencies in the application module graph.

## 8. Evaluate Dependency Direction and Cycles

A modular monolith can have dependencies between modules, but dependency cycles make boundaries hard to understand and change.

Desired graph example:

~~~mermaid
flowchart LR
    O["order"] --> I["inventory"]
    O --> C["catalog"]
    I --> C
~~~

Cyclic graph:

~~~mermaid
flowchart LR
    O["order"] --> I["inventory"]
    I --> C["catalog"]
    C --> O
~~~

When reading dependencies:

- Identify the consumer and provider for each edge.
- Check whether dependency direction aligns with business ownership.
- Look for modules created solely to dodge cycles by shuffling classes back and forth.
- Check whether a dependency can be replaced by a stable API or event.
- Do not replace a synchronous command with an event if the consumer needs an immediate result.

An acyclic graph can still be poorly designed if one module depends on too many others or a provider module becomes a dumping ground for everything. Examine both the breadth and meaning of dependencies.

## 9. Run Module Verification in Tests

Place an architecture test in the application's test sources:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The test calls `verify()` to validate the module structure against active verification rules. When violations exist, the test fails and diagnostics indicate which dependencies or package accesses need attention.

A passing test result is valuable evidence when:

- The test actually executed in the recorded pipeline or environment.
- The test targets the right application class and application classpath.
- The modules under review were actually detected.
- No filters or custom options accidentally suppressed important violations.
- Dependencies and library versions match the build under evaluation.

A test file existing in the repository is not verification evidence by itself. You need a test execution result corresponding to the commit under review.

## 10. Distinguish a Passing Verification from a Good Design

Passing verification means the enforced rules detected no violations. It does not mean the entire design has been proven sound.

For example, the following structure may create zero dependency cycles:

~~~text
com.acme.shop
├── common
│   ├── CommonService.java
│   ├── CommonRepository.java
│   └── CommonUtils.java
├── order
├── inventory
└── catalog
~~~

Yet the `common` module might own too many unclear responsibilities. Verification cannot decide on its own whether those capabilities belong together.

Similarly:

- A module can satisfy `allowedDependencies` while its API is overly broad.
- `internal` packages may remain unaccessed while the module still lacks cohesion.
- A dependency graph can be acyclic yet have illogical dependency directions.
- Events may be exposed in the right package without a stable payload contract.
- Verification tests can pass even though transaction semantics changed.

Therefore, package trees and verification must be paired with business and contract reviews.

## 11. Interpret Verification Evidence by Violation Type

When tests fail, classify errors before proposing fixes:

| Evidence / Violation Type | What to Inspect |
|---|---|
| Dependency cycle | Modules in the cycle and dependency directions |
| Access to internal package | Consumer, provider, and accessed package |
| Dependency not allowed | Consumer's `allowedDependencies` and provider identifier |
| Invalid Named Interface reference | Interface name, `package-info`, and module identifier |
| Additional verification failure | Active jMolecules/ArchUnit rule or custom rule |
| No violations | Confirm the test ran with the right app class and options |

Do not fix every violation by opening the module or adding dependencies to the allowlist. First determine whether the design genuinely needs that dependency and whether the consumer can use an appropriate API.

## 12. Evidence to Record in a Self-Review

A self-review can be re-verified by another reviewer if it clearly records sources and scope:

| Evidence | Information to Record |
|---|---|
| Package tree | Source root, root package, commit, or timestamp |
| Package metadata | `package-info.java` and relevant annotations |
| Dependency references | Consumer, provider, imports, or event subscriptions |
| Verification test | Test class and analyzed application class |
| Test result | `PASS`/`FAIL`, test count, relevant diagnostics |
| Dependency configuration | Spring Modulith version and relevant classpath |
| Additional rules | `VerificationOptions`, ArchUnit/jMolecules, or custom rules |
| Findings | Location, impact, severity, owner, and action |

Do not write "verification passed" without a test name or commit. Do not write "clean package tree" without specifying which root package was inspected.

## 13. Confirm the Scope of Verification

Before using results as evidence, answer:

1. Which application class was passed into `ApplicationModules.of()`?
2. Which root package was used to detect modules?
3. Which modules were detected?
4. On which classpath did the test run?
5. Were any additional verifications enabled via classpath or `VerificationOptions`?
6. Did any filters, ignores, or custom predicates exclude violations?
7. Does the result belong to the exact same commit as the package tree?

Without knowing the scope, a passing result can create a false sense of security. For example, a test accidentally pointing to an application class in a different root package might fail to check the modules the team is reviewing.

## 14. Compare the Package Tree with Verification Results

Both sources of evidence should be cross-checked:

| Package Tree Shows | Verification Evidence Shows | Assessment |
|---|---|---|
| `inventory/internal` exists | `order` accesses `inventory.internal` | Encapsulation is violated |
| `inventory/events` exists | `order` depends on `inventory::events` | Confirm Named Interface is declared and dependency is permitted |
| `order` and `inventory` exist | Dependency cycle `order ↔ inventory` | Re-examine dependency direction |
| Very broad `common` package | No violations | Still need to review ownership and cohesion |
| Subpackage with unclear role | No violations | Clarify whether it is API, internal, or a separate module |
| Expected module missing from tree | Test reports no errors | Check module detection and application root |

If the package tree suggests an issue that verification does not report, do not rush to conclude verification is broken. The issue may concern design quality outside current rules, or the classes may lie outside the analyzed scope.

## 15. Example Self-Review of a Package Tree

Suppose the team prepares to review a change to the `inventory` module:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java
│   ├── InventoryAvailability.java
│   ├── events
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
├── order
│   ├── package-info.java
│   └── internal
│       └── PlaceOrderService.java
└── reporting
    ├── package-info.java
    └── StockReport.java
~~~

### Observations from the Package Tree

- `inventory` has its API in the root package.
- `inventory.events` looks like a Named Interface, though `package-info.java` must be opened to confirm.
- `inventory.internal` holds implementations and repositories.
- `order` and `reporting` are separate modules.
- You cannot tell whether `reporting` accesses `internal` from the package tree alone.

### Dependency Evidence

Suppose source references show:

~~~text
order.internal.PlaceOrderService
  -> inventory.InventoryAvailability

reporting.StockReport
  -> inventory.internal.InventoryRepository
~~~

The first dependency goes through the API package. The second accesses an `internal` package and must be fixed or backed by an explicit architectural decision.

### Hypothetical Verification Result

~~~text
Violation:
Module 'reporting' depends on non-exposed type
'inventory.internal.InventoryRepository'
~~~

This result matches the package tree and import evidence. The team can migrate `reporting` to a read API or projection exposed by `inventory` instead of using the internal repository.

Do not make all of `inventory.internal` a Named Interface just to make the test pass. Doing so turns implementation details into a contract and widens consumer coupling.

## 16. Evaluate the Package Tree Module by Module

For each module, ask yourself:

### Identity and Ownership

- Does the module name express a business capability?
- Is there a clear owner for logic and data?
- Does the module hold multiple unrelated capabilities?
- Do any classes exist solely because of an old technical-layer structure?

### API and Encapsulation

- Which contracts reside in the root package?
- Are Named Interfaces necessary and properly declared?
- Are `internal` packages genuinely kept internal?
- Does the API unnecessarily leak repositories, persistence entities, or framework types?

### Dependencies

- Which consumers depend on the module?
- Are dependencies declared explicitly when using allowlists?
- Are there cycles or reverse dependencies?
- Has any module become a central dependency for every capability?

### Changeability

- Can implementation change without changing consumers?
- Can the module be tested independently at an appropriate level?
- Are there clear event or API contracts when consumers need to interact?
- Is there a migration path if a public API needs to change?

## 17. Use `PASS`, `NEEDS EVIDENCE`, and `ACTION REQUIRED` Statuses

Do not rely solely on a single summary score. Record status per finding:

| Status | Meaning | How to Handle |
|---|---|---|
| `PASS` | Evidence shows the criterion is satisfied | Save evidence and proceed |
| `NEEDS EVIDENCE` | Insufficient data to conclude | Gather package metadata, references, or test results |
| `ACTION REQUIRED` | A concrete issue has been confirmed | Create a finding with owner and action |
| `ACCEPTED RISK` | Risk accepted with rationale and accountable owner | Record scope, review deadline, and exit criteria |

Example:

| Criterion | Status | Evidence / Notes |
|---|---|---|
| `inventory` module has clear identity | `PASS` | `package-info.java` has id `inventory` |
| API package is defined | `PASS` | `InventoryAvailability` in root package |
| `reporting` does not access `internal` | `ACTION REQUIRED` | Imports `InventoryRepository` in `StockReport` |
| No dependency cycles | `PASS` | `ApplicationModules.verify()` passes cycle check |
| Event contract is stable | `NEEDS EVIDENCE` | Consumer contract test missing |

`NEEDS EVIDENCE` is not `PASS`. If key evidence is missing, reviewers need to know before approving.

## 18. Write Actionable Findings

A good finding includes:

- **Location:** package, class, or metadata.
- **Evidence:** package tree, imports, diagnostics, or tests.
- **Impact:** which dependency, encapsulation, or contract is affected.
- **Action:** concrete change required.
- **Owner:** responsible person or team.
- **Closure criteria:** what evidence confirms the fix.

Example:

~~~text
Finding: reporting accesses inventory's internal repository

Location:
reporting.StockReport
inventory.internal.InventoryRepository

Evidence:
Source reference shows reporting imports InventoryRepository.
ApplicationModules.verify() reports dependency on non-exposed type.

Impact:
reporting depends directly on inventory's persistence implementation.
inventory cannot change its repository without breaking consumers.

Action:
Provide an appropriate read API or projection for reporting.
Migrate StockReport to the exposed contract.

Closure criteria:
No remaining imports of inventory.internal from reporting.
Architecture verification passes on the same commit.
~~~

Avoid vague findings like "improve module boundaries." Pinpoint the exact consumer, provider, and problematic reference.

## 19. Limitations of Package Trees and Verification Evidence

These two sources of evidence do not cover the entire system.

| What Remains Unproven | Additional Evidence Needed |
|---|---|
| Business cohesion of modules | Use case maps, domain models, owner reviews |
| Whether APIs preserve semantics | Characterization and contract tests |
| Whether event consumers understand payloads | Serialization/schema compatibility tests |
| Whether transactions are correct | Integration tests and transaction scenarios |
| Whether data ownership is respected | Repository/query inventory, database access review |
| Whether HTTP clients remain compatible | OpenAPI diffs and consumer contract tests |
| Whether configuration binds properly | Configuration metadata and context tests |
| Whether runtime behavior is stable | Logs, metrics, traces, and deployment observation |
| Whether consumers exist outside the source tree | Integration inventory and owner confirmation |

Package trees can miss dependencies introduced via reflection, configuration, or external integrations. Verification only checks what falls within the active module model and rules.

## 20. Pre-Review Self-Assessment Process

Follow this sequence:

1. **Lock scope:** record commit, application class, and source root.
2. **Collect package tree:** capture the production source package tree.
3. **Mark modules:** identify root modules, identifiers, and display names.
4. **Read metadata:** inspect `@ApplicationModule`, `allowedDependencies`, and Named Interfaces.
5. **Mark API/internal:** separate contracts from implementations.
6. **Build dependency list:** record consumers, providers, and referenced packages/types.
7. **Run architecture verification:** save the test name and result tied to the commit.
8. **Classify violations:** cycles, internal accesses, dependency policies, or additional rules.
9. **Cross-check evidence:** confirm package tree, source references, and diagnostics align.
10. **Assess limitations:** note contracts or runtime behaviors not yet verified.
11. **Create findings:** each finding has evidence, impact, owner, and closure criteria.
12. **Prepare report:** assign `PASS`, `NEEDS EVIDENCE`, `ACTION REQUIRED`, or `ACCEPTED RISK`.

Do not alter the package tree just to make the diagram look pretty. If the current structure is unsuitable, document the rationale and proposed changes before refactoring.

## 21. Self-Assessment Checklist

### Scope and Structure

- [ ] Correct application package and application class identified.
- [ ] Package tree belongs to the exact source root and commit.
- [ ] Direct subpackages classified as modules or supporting packages.
- [ ] Module names reflect business capabilities.
- [ ] No unexplained overly broad `shared`/`common`/`util` packages.

### API and Encapsulation

- [ ] Module `package-info.java` files reviewed.
- [ ] Module identifiers and display names identified.
- [ ] API packages and Named Interfaces marked.
- [ ] `internal` packages identified.
- [ ] Consumers do not access internal implementations unintentionally.

### Dependencies and Verification

- [ ] Consumers/providers and cross-module imports listed.
- [ ] `allowedDependencies` checked if modules use allowlists.
- [ ] Named Interface references checked.
- [ ] Architecture test invokes the right application class.
- [ ] Tests executed and results belong to the right commit.
- [ ] No filters or ignores accidentally hide violations.
- [ ] Violations classified by source.

### Quality of Evidence

- [ ] Package tree and verification results are consistent.
- [ ] Findings include locations and diagnostic/source references.
- [ ] Additional tests chosen for contracts, data, and behavior where needed.
- [ ] `NEEDS EVIDENCE` items clearly noted.
- [ ] Every `ACTION REQUIRED` has an owner and closure criteria.
- [ ] `ACCEPTED RISK` has rationale and review deadline.

## 22. Self-Review Report Template

~~~markdown
# Modular Design Self-Review

## Scope
- Commit:
- Application class:
- Application package:
- Source root:

## Package tree
<Paste package tree or path to artifact>

## Module inventory
| Module package | Identifier | Display name | Public API | Named Interfaces |
|---|---|---|---|---|

## Dependency review
| Consumer | Provider | Referenced package/API | Allowed? | Evidence |
|---|---|---|---|---|

## Verification
- Test class:
- Application class:
- Result:
- Additional rules/options:
- Diagnostic:

## Findings
| Status | Finding | Evidence | Impact | Owner | Exit criteria |
|---|---|---|---|---|---|

## Evidence gaps
- 

## Self-review decision
<Ready for review / Ready with accepted risks / Needs changes>
~~~

## 23. Conclusion

The package tree reveals module structure, API locations, and internal implementations. Verification evidence confirms the dependency, cycle, and encapsulation rules checked by Spring Modulith. Cross-checking these two sources helps the team spot poorly organized packages, consumers accessing internal packages, misconfigured dependency policies, or incomplete verification coverage.

A passing `verify()` result only proves the executed rules found no violations within the checked scope. It does not prove business cohesion, API semantics, event compatibility, transactions, data ownership, or runtime behavior. Supplement with contract and integration evidence according to risk, write actionable findings, and clearly state where evidence is missing. A solid self-review enables design reviewers to re-verify the package tree, test results, analysis scope, and architectural decisions on the exact same commit.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
