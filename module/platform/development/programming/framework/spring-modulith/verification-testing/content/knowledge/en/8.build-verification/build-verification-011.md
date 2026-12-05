# Not Turning Architectural Warnings into Arbitrary Suppressions

> **Chapter:** Build Verification  
> **Learning Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries of a Spring Modulith application with `ApplicationModules` and module dependency policies; combining `@ApplicationModuleTest`, event, database, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

## 1. Problem: The Test Is Red, Yet the “Fix” Removes the Safeguard

In a retail system, the `orders` module needs to query stock from `inventory`. A new developer directly uses `inventory.internal.StockJpaRepository` in `orders.OrderService` for quick implementation. The Java compiler may accept the import if that type is `public`. However, Spring Modulith checks module boundaries and reports an illegal dependency. The pull request turns red.

There are two very different ways to respond:

- **Fix the design:** `orders` uses `inventory.StockQuery`, a business contract published by the `inventory` module; the repository stays internal.
- **Hide the signal:** turn off the `verify()` test, add `@Disabled`, run Maven with `-DskipTests`, enable Gradle `ignoreFailures`, or let CI ignore the failed step.

The second approach may make CI green momentarily, yet it also strips away the ability to catch future violations. It does not solve the architectural problem.

After this lesson, you will be able to:

1. Distinguish compiler warnings, log warnings, structural verification failures, and behavioral test failures.
2. Recognize forms of **suppression/bypass** that neutralize the Spring Modulith quality gate.
3. Read `ApplicationModules.verify()` errors and decide whether to fix dependencies, clarify module contracts, or revise rules with consensus.
4. Distinguish a **controlled architectural exception** from arbitrary policy relaxation.
5. Record rationale, owner, risks, removal plan, and compensating checks for transitional cases.
6. Prove via a negative test that the quality gate still FAILS when invalid dependencies appear.

## 2. What Signal Is an “Architectural Warning”?

In team conversations, any design signal might casually be called a “warning”. Build tools and test frameworks do not treat them identically:

| Signal | Detection Source | Proper Reading and Response |
| --- | --- | --- |
| Compiler warning | `javac` or lint plugin | Assess severity and lint rules; do not automatically label as a Modulith violation |
| Runtime `WARN` log | Spring Framework or a library | Investigate runtime context; insufficient on its own to prove a module violation |
| JUnit FAIL from `ApplicationModules.verify()` | Structural test using Spring Modulith | Identify source/target modules and rule; failure must propagate to the build |
| JUnit FAIL from `@ApplicationModuleTest` | Module/runtime test | Inspect Spring context, bean collaboration, assertions; do not conflate with static dependency errors |
| Integration test FAIL | DB, event listeners, broker, HTTP, transactions | Diagnose infrastructure/behavior; structural verification might still PASS |
| CI required check FAIL | CI system and repository policy | Block merge until the defect is fixed or the rule is formally changed |

**Key point:** `ApplicationModules.verify()` is typically invoked inside a `@Test`. When violated, it throws an error to JUnit, failing the test; it is not merely a `WARN` log line you can silence via log level settings.

Java `@SuppressWarnings` applies to compiler/tool-supported warnings; it is **not** a mechanism to “permit” a dependency violating Spring Modulith. Nor should you expect changing log levels from `WARN` to `ERROR` or vice versa to alter `verify()` outcomes.

## 3. Declaring the Architectural Test as a Mandatory Contract

Suppose the Spring Boot application has root package `com.example.shop`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   └── OrderService.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/
│           ├── InventoryService.java
│           └── StockJpaRepository.java
└── test/java/com/example/shop/
    └── ModuleArchitectureTest.java
```

Under default module detection, `orders` and `inventory` are two application modules directly beneath the application package. Types directly in `inventory` typically belong to the published API; types in `inventory.internal` are not automatically APIs. Projects may configure named interfaces or different module discovery rules, so compare against the real model.

Create the test at `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules respect boundaries")
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test is an **automated verification contract**:

1. Maven Surefire or Gradle's `Test` task finds and executes the JUnit Jupiter test.
2. `ApplicationModules.of(ShopApplication.class)` discovers the module set to check.
3. `verify()` evaluates architectural constraints such as module cycles, access beyond published APIs, and allowed dependency lists.
4. On violation, the test reports FAIL; Maven/Gradle must return a non-zero exit code; the CI job must FAIL.

No `@SpringBootTest` is needed to run this static structural check. Conversely, `@ApplicationModuleTest` tests runtime context and module behavior; it **does not automatically replace** structural verification.

```mermaid
flowchart TD
    PR["Pull request"] --> T["JUnit: ModuleArchitectureTest"]
    T --> A["ApplicationModules.verify()"]
    A --> D{"Valid boundaries?"}
    D -->|"No"| F["JUnit FAIL → build FAIL → CI check FAIL"]
    D -->|"Yes"| P["JUnit PASS"]
    P --> B["Unit / @ApplicationModuleTest / event / DB / integration tests"]
    B --> G["All required checks must PASS"]
```

## 4. Recognizing Dangerous Suppression/Bypass Techniques

### 4.1. Directly Disabling the Test

Example **never to apply**:

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Temporarily disabled because structural test frequently fails")
class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        // Architectural check is no longer executed.
    }
}
```

Another variant is deleting the `verify()` call or leaving the `@Test` method empty. In both cases, JUnit sees a test class yet no longer verifies dependencies. Therefore **do not look only at total test counts**; inspect the test body and test an intentional violation.

### 4.2. Skipping All Tests in the Build

The commands below are listed to **identify anti-patterns**, not as instructions for a quality gate:

```bash
# Maven skips test execution.
./mvnw -DskipTests verify

# Maven can skip even test compilation.
./mvnw -Dmaven.test.skip=true verify

# Gradle excludes the test task from the execution graph.
./gradlew check -x test
```

When the architectural test sits inside the skipped test set, `BUILD SUCCESS` reflects only the tasks **that ran**; it cannot prove architectural validity.

### 4.3. Swallowing Failures, Turning Red into a False Green

| Bypass Technique | Consequence | Safe Alternative |
| --- | --- | --- |
| `continue-on-error: true` on the verification CI step | A red step may fail to terminate the job as failed | Let the test step fail normally |
| Shell using `|| true` after build commands | Failure status overwritten with success | Preserve real exit code; upload reports via an `if: always()` step |
| Gradle `ignoreFailures = true` | Test FAILS yet build can continue succeeding | Keep default failure behavior in mandatory gates |
| Maven Surefire `testFailureIgnore` or equivalent | Test FAILS yet Maven may not report `BUILD FAILURE` | Keep off in mandatory verification jobs |
| JUnit tag/filter excluding `architecture` | Behavioral tests may PASS without the structural test running | Run both architectural suite and full suite |
| `architectureTest` task not wired into `check` | `gradle check` does not guarantee running verification | Use `dependsOn` or invoke the task explicitly in CI |
| Removing required status check from branch | CI FAILS yet pull requests still have a merge path under weak policy | Restore branch protection/ruleset |
| Changing root package so `ApplicationModules` misses modules | Structural test PASSES by omitting modules | Inspect the model and run a negative test |

**Never treat “temporarily disable to merge” as normal workflow.** Any gate bypass should be treated as an approved risk-governance decision, not a technical fix.

## 5. Reading the Violation Before Deciding How to Fix

When `verify()` throws an error, classify it first:

| Violation Category | Example | Direction to Investigate |
| --- | --- | --- |
| Internal module access | `orders` imports `inventory.internal.StockJpaRepository` | Does the caller need a business API instead of a repository? |
| Module cycle | `orders → billing → orders` | Is there an unnecessary reverse dependency, or misplaced orchestration? |
| Outside `allowedDependencies` | `orders` depends on `shipping` while policy allows only `inventory` | Was this relationship designed or accidental? |
| Mis-scoped API/named interface | Class in an unpublished subpackage used directly by clients | Is there a smaller, stable, clearly owned contract? |
| Unexpected module model | Demo module misidentified, production module omitted | Are root package, build source sets, and module detection configured properly? |

Resolution process:

1. **Read the specific cause** from JUnit reports/logs: locate source module, target module, and offending type/dependency path.
2. **Confirm the test actually ran** and `ApplicationModules.of(...)` starts from the right package.
3. **Verify current rules.** Does the target type belong to default API, named interface, or internals? Is `allowedDependencies` declared?
4. **Ask the business intent:** what information/action does the caller genuinely need?
5. **Prioritize fixing code and design** via valid APIs, dependency inversion, or events.
6. Only consider changing rules when **the intended architecture has changed**, backed by evidence and explicit review.
7. Re-run the structural test and affected behavioral tests; update decision records if needed.

### Decision Tree to Avoid Suppression

```mermaid
flowchart TD
    E["verify() reports an error"] --> V{"Test and module scope accurate?"}
    V -->|"No"| C["Fix discovery/config; re-run"]
    V -->|"Yes"| R{"Design dependency wrong?"}
    R -->|"Yes"| S["Refactor to API, invert direction, or use events"]
    R -->|"Unclear"| H["Review architecture with owner"]
    H --> D{"Decision to change policy?"}
    D -->|"No"| S
    D -->|"Yes"| P["Widen selectively: minimal API/named interface/policy"]
    S --> T["Re-run verify() + behavioral tests"]
    P --> T
    T --> N["Test another violation to confirm the gate still catches errors"]
```

## 6. Fixing the Right Boundary: From Internal Repository to Business API

### 6.1. Code Valid in Java Yet Wrong Architecturally

Suppose `StockJpaRepository` is a `public` type in `inventory.internal`, and `orders` depends on it directly:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

class OrderService {

    private final StockJpaRepository stockRepository;

    OrderService(StockJpaRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

This is an example of a forbidden dependency **provided** `inventory.internal` is not published as an interface and modules are discovered as expected. Never expose the entire persistence API publicly just to make `verify()` turn green.

### 6.2. Publishing an Intentional Capability

The `inventory` module publishes a business contract in its root package:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

The implementation remains owned by `inventory`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockQuery;
import org.springframework.stereotype.Service;

@Service
class StockQueryService implements StockQuery {

    @Override
    public boolean available(String sku, int quantity) {
        // Illustrates the contract; real implementation uses repositories and inventory rules.
        return quantity > 0;
    }
}
```

The caller in `orders` switches to depend on the API:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockQuery;

class OrderService {

    private final StockQuery stockQuery;

    OrderService(StockQuery stockQuery) {
        this.stockQuery = stockQuery;
    }

    boolean canPlaceOrder(String sku, int quantity) {
        return stockQuery.available(sku, quantity);
    }
}
```

The code above illustrates dependency organization; the trivial `available` method in `StockQueryService` is **not** a complete inventory business implementation. After fixing the boundary, write unit/module/database tests to verify real logic and transactions.

**Long-term value:** `orders` knows a stable capability rather than `inventory`'s JPA methods, schemas, or transactions.

## 7. Other Design Fixes Instead of Relaxing Rules

### 7.1. Flipping Dependency Direction via Port/Adapter

If module A only needs computation results from B, place the interface at a clearly owned boundary and keep the implementation in the appropriate module. With dependency inversion, verify which interfaces are permitted to be public so you do not accidentally introduce a new cycle.

### 7.2. Using Events When Synchronous Results Are Not Required

Suppose `orders` publishes `OrderPlaced`; `shipping` wants to react after an order is created. One way to decouple is publishing a domain event and having `shipping`'s listener handle it. Using events can eliminate unnecessary reverse dependencies, yet it is not a cure-all for every cycle:

- If a business step needs an immediate result to decide a transaction, asynchronous events may not fit.
- You must test that events are published, listeners receive the right payload, errors are handled, and retries behave safely.
- You must consider transaction boundaries and event delivery semantics in your real configuration.

A passing structural test after switching to events **does not guarantee** event handling works properly; add `@ApplicationModuleTest` and appropriate integration tests.

### 7.3. Separating Orchestration Responsibility

An `orders → payments → orders` cycle may indicate orchestration logic sits in the wrong place. You can move the orchestration flow to the component owning the use case and keep dependencies one-way. This is a design choice requiring business analysis, not something fixed automatically with an annotation.

## 8. When Is Changing Module Policy Valid?

Not every structural change is a bug. A new feature may require adding a contract between two modules. In that case, **intentionally change the architecture**, rather than dropping verification.

### 8.1. `allowedDependencies` Is a Policy, Not a Blanket Suppression

For example, allowing `orders` to depend only on the `inventory` module:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

This declaration narrows the set of permitted target modules. **It does not mean** `orders` can use arbitrary types inside `inventory.internal`: the target module's published API rules must still be respected.

If a feature genuinely needs `payments` added, expanding the list should happen only after reviewing dependency direction and cycle implications, not by deleting the entire restriction.

### 8.2. Named Interface: Exposing a Small Surface Without Opening All Internals

Spring Modulith supports named interfaces so a module can expose a slice of API from a subpackage when needed. For instance, a team defines `inventory.query` as a query API for other modules, distinct from `inventory.internal` holding persistence adapters.

In supported versions, package metadata declarations can look like:

```java
@NamedInterface("query")
package com.example.shop.inventory.query;

import org.springframework.modulith.NamedInterface;
```

When restricting policy by named interface, the dependency name can be written as `inventory::query`:

```java
@ApplicationModule(allowedDependencies = "inventory::query")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

**Condition:** package layout, Spring Modulith version, and public types inside the named interface must align. Exposing this is a formal API decision: name it deliberately, review the contract, and ensure internal repositories or entities are not unnecessarily leaked.

| Change | Acceptable When | Danger Sign |
| --- | --- | --- |
| Add business API in module root package | Real caller exists, contract is stable, owning module is clear | Moving internal repositories/entities straight to the public package |
| Create named interface | Need to expose a small set of capabilities from a subpackage | Exposing all of `internal` just to pass tests |
| Add a module to `allowedDependencies` | Dependency direction was reviewed and avoids circular coupling | Allowing all modules for “convenience” or deleting policy |
| Reorganize module packages | Reflects real business ownership boundaries | Moving packages so the model stops seeing an invalid dependency |

## 9. How Does a Controlled Architectural Exception Differ from Arbitrary Suppression?

Transitional situations can happen: legacy architecture has cross-dependencies and refactoring spans multiple releases; it cannot be fixed in a single pull request. That **does not turn a broken rule into a valid one**. The team must manage architectural debt instead of disabling all checks.

### 9.1. Criteria for a Reviewable Exception

A transitional exception should only be approved when:

1. There is evidence of impact and technical/business reasons why it cannot be fixed immediately.
2. Scope is limited strictly to the **exact dependency or integration point** needed, not opened application-wide.
3. There is an owner, tracking ticket, and review deadline.
4. There is a clear removal or refactoring plan with milestones.
5. All remaining rules continue to be verified and CI still blocks new violations.
6. Reviewed by owners of involved modules; major changes undergo team architectural review.

If a framework or supplementary tool provides an exclusion mechanism for a rule, **use it only when you understand its exact scope and impact**, and keep tests catching violations elsewhere. Spring Modulith `ApplicationModules.verify()` has no mechanism to “put `@SuppressWarnings` on a class and ignore violations” like Java compiler warnings.

### 9.2. Example Decision Record (Documentation Illustration Only)

```yaml
decision: "ADR-027"
subject: "Temporarily retain orders -> payments connection for refund flow"
owner: "Architecture team / owners of orders and payments"
reason: "Preserve API compatibility during migration window"
affected_dependency: "orders -> payments (refund flow)"
risk: "Coupling between the two modules and potential cycle creation"
mitigation:
  - "Forbid adding new call sites outside the reviewed scope"
  - "Maintain contract tests and regression tests"
  - "Enforce structural gate on all unaffected parts"
removal_plan: "Migrate to a one-way business API and remove the legacy connection"
review_by: "Specific review date set by the team"
```

This is a **learning content template**, not a configuration format read automatically by Spring Modulith. An ADR/ticket **does not automatically make `verify()` PASS**; the team still needs a verifiable technical strategy that does not deceive CI.

### 9.3. Be Careful with Violation “Baselines”

Some teams maintain a list of existing architectural errors to gradually burn down debt. This governance style is safe only when:

- **Known violations** are clearly separated from **new violations**, rejecting any growth in debt.
- The baseline has an owner, review deadline, explicit count, and exact scope.
- Comparison/reporting tools do not accidentally replace running `verify()` without a compensating safeguard.
- Other architectural rules continue running normally with clear reporting.

Never adopt a “catch every exception and ignore it” pattern around `verify()`. The following example is an **anti-pattern** and must not be used as a gate:

```java
@Test
void architectureShouldBeValid() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (Exception ignored) {
        // Wrong: every new violation is also treated as PASS.
    }
}
```

If unresolved violations exist, transparently report the “unmet” status, remediation timeline, and control scope; do not present it as a cleanly PASSING structural test.

## 10. How to Prove the Gate Still Protects New Changes

One `BUILD SUCCESS` is not enough. A strong check is testing an **intentional mistake** on a test branch, without merging violating code.

### 10.1. Valid Baseline

- `orders` uses `inventory.StockQuery`.
- `inventory` implements the query in `inventory.internal`.
- `ModuleArchitectureTest` executes, sees both modules, and PASSES.
- Required behavioral tests continue running via JUnit and configured integration test tasks.

### 10.2. Creating a Violation That Still Compiles

For example, a `public` Java type in `inventory.internal`:

```java
package com.example.shop.inventory.internal;

public final class DebugStockCounter {

    private DebugStockCounter() {}

    public static int count() {
        return 5;
    }
}
```

A caller in `orders` intentionally imports the internal class:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.DebugStockCounter;

class OrderProbe {
    int currentStock() {
        return DebugStockCounter.count();
    }
}
```

With Java visibility as shown, the code compiles. Yet `orders` has referenced `inventory`'s internal package, so `verify()` must FAIL if the model and default policy behave as expected.

### 10.3. Verifying the Two Divergent Outcomes

With Maven:

```bash
./mvnw compile
./mvnw -Dtest=ModuleArchitectureTest test
./mvnw -B verify
```

With Gradle:

```bash
./gradlew compileJava
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

**Expectation:** compilation PASSES yet the structural test FAILS; the full build command FAILS and the mandatory CI job FAILS. Targeted test commands must match your real multi-project layout. If the test still PASSES, investigate test discovery, root package, policy, and reports before concluding the rule is unhelpful.

### 10.4. Fixing Properly and Confirming PASS

Remove the `DebugStockCounter` import from `orders`, switch the caller to the `StockQuery` API or a newly reviewed contract. Re-run the structural test and full suite.

**Acceptance evidence:** test report shows `ModuleArchitectureTest` executed; the sample violation triggers failure; after fixing, the test PASSES; impacted unit, `@ApplicationModuleTest`, event/database/integration tests also PASS.

## 11. CI: Preserving FAIL Status, Avoiding False Greens

### 11.1. Maven and Gradle Must Run the Right Test

In Maven/Gradle projects with compatible JUnit Jupiter and Spring Modulith test dependencies, a standard gate is:

- Maven: `./mvnw -B verify`, where Surefire runs `ModuleArchitectureTest` if test naming, engine, and configuration are right.
- Gradle: `./gradlew --no-daemon check`, where the Java plugin's `check` normally depends on the `test` task with JUnit Platform enabled.

Gradle Groovy DSL example:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If there is a separate `architectureTest` task, wire it into `check` or invoke it explicitly in CI. With Maven, `mvn verify` **does not automatically run Failsafe integration tests** unless corresponding plugin configuration exists.

### 11.2. GitHub Actions: A Workflow That Does Not Swallow Errors

Maven Wrapper example with Java 21; adjust versions to your project:

```yaml
name: Modulith quality gate

on:
  pull_request:

permissions:
  contents: read

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Verify module boundaries and tests
        run: ./mvnw -B verify

      - name: Keep reports even when verification fails
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

`if: always()` in the upload step preserves evidence; it does **not** make the Maven step succeed. After the workflow runs, configure branch protection/rulesets requiring the `verification` job to pass before merging.

If the project has multiple Maven modules, ensure the build covers the project containing the structural test. If CI runs a targeted `-Dtest=ModuleArchitectureTest` inside a reactor, select the right module or configure Surefire appropriately; never turn off fail-on-no-tests across the entire pipeline just to avoid missing-test errors.

### 11.3. Conditions for a Trustworthy “Green”

| Condition | Evidence |
| --- | --- |
| Structural test actually ran | Test name and non-skipped count in Surefire/Gradle report |
| Accurate module model | Protected business modules are discovered |
| Sample violation caught | Compile PASSES, `verify()` FAILS, and build FAILS |
| Errors are not suppressed | No skip flags, `@Disabled`, `ignoreFailures`, `continue-on-error`, or `|| true` |
| CI acts as a merge gate | Mandatory job in branch protection/ruleset |
| Behavioral tests preserved | Unit, module, event, DB, and integration tests matching business scope have reports |
| Policy changes reviewed | API/named interface/`allowedDependencies` reflect architectural decisions |

## 12. Why Can Behavioral Tests Not Replace the Structural Gate?

A module can work properly at runtime while depending on flawed design. For example, `orders` directly uses `inventory`'s JPA repository; unit tests may PASS with sample data, yet the module boundary is already broken.

Conversely, a passing `verify()` does not suffice to prove:

- `OrderService` rejects orders when out of stock.
- `@ApplicationModuleTest` initializes its context and valid collaborators.
- `OrderPlaced` is published with accurate payloads, and listeners process it properly and tolerate errors/retries.
- Transactions, schema migrations, and database constraints work.
- APIs, message brokers, and external systems collaborate per contract.

Thus, a sound strategy runs **structural verification early**, then executes all required unit/module/event/DB/integration tests. Never use “behavioral tests are green” as an excuse to suppress an unresolved structural violation.

## 13. Hands-On Exercise: Classifying and Handling Three Scenarios

**Context:** Project `ShopApplication` has `orders` and `inventory` modules, and structural test `ModuleArchitectureTest` calls `ApplicationModules.of(ShopApplication.class).verify()`.

### Scenario A — Genuine Violation, Wrong Fix

A PR makes `orders` use `inventory.internal.StockJpaRepository`. A developer proposes adding `@Disabled` to the structural test.

Requirements:

1. Explain why Java compilation can PASS while Spring Modulith still FAILS.
2. Prove that disabling the test does not remove the invalid dependency.
3. Propose `StockQuery` or an appropriate business API contract.
4. Re-run the architectural test, then affected functional and database tests.
5. Record FAIL before fixing and PASS after fixing.

### Scenario B — Rule Might Genuinely Need Updating

A new `reporting` module needs to query stock for reporting. The team plans to let `reporting` use `inventory.internal.StockJpaRepository` directly.

Requirements:

1. Identify the capability actually needed: aggregated queries, available quantity, or history?
2. Propose an API or small-surface named interface owned by `inventory`.
3. Update `allowedDependencies` only if `reporting → inventory` aligns with architectural direction.
4. Verify no cycles are introduced and unauthorized modules still cannot access this API.
5. Write review notes: rationale, public API scope, required contract tests.

### Scenario C — Architectural Debt Requiring a Transition Plan

A legacy API is used by many modules, and splitting it immediately poses compatibility risks. The team considers allowing several call sites during a transition window.

Requirements:

1. Create a decision record stating source/target modules, rationale, owner, and review date.
2. Establish a roadmap to decouple dependencies and reduce call sites.
3. Define how to keep the rest of the structural gate active, without catching and ignoring all exceptions.
4. Add behavioral/integration tests around the flow undergoing migration.
5. Describe what evidence must exist before removing the exception and restoring the full rule.

### Acceptance Checklist

- [ ] Never disable, delete, or empty `ModuleArchitectureTest` simply because `verify()` throws an error.
- [ ] Never use skip/ignore-failure settings to fake a green build gate.
- [ ] Know how to classify module internal access, cycles, and `allowedDependencies` errors.
- [ ] Prefer remediation via intentional business APIs or flipping dependency direction.
- [ ] Named interfaces/dependency policies are broadened only with justification and review.
- [ ] For any transitional exception, document owner, scope, risk, deadline, and removal plan.
- [ ] Have a negative test proving new violations still cause the architectural test to FAIL.
- [ ] CI required checks block merging; related behavioral tests continue running.

## 14. Self-Assessment Questions

1. Why is Java's `@SuppressWarnings` not a solution for an error detected by `ApplicationModules.verify()`?
2. What is the difference between `allowedDependencies` and the target module's published API?
3. Why can turning an entire `inventory.internal` package into a named interface cause long-term harm?
4. When is adding a new module dependency a valid architectural decision rather than a way to dodge tests?
5. If a CI job uses `continue-on-error: true`, can it be treated as a trustworthy required quality gate?
6. Why is a passing `@ApplicationModuleTest` insufficient grounds to ignore a structural violation?
7. What minimum information must a transitional exception record contain?
8. How do you prove `ModuleArchitectureTest` still catches invalid dependencies after a policy change?
9. When a build shows only `BUILD SUCCESS` without the structural test in reports, what do you investigate?

**Takeaway:** An architectural violation is a signal to **fix dependencies or revise rules through a verifiable design decision**, not an invitation to suppress. Keep `ApplicationModules.verify()`, JUnit, Maven/Gradle, and CI required checks active; only expose APIs or update policies within reviewed, necessary scope. An intentional violation test that fails the build is clear proof that the architectural safeguard remains effective.
