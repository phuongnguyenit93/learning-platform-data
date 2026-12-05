# Failing the Build When Module Structure Is Violated

> **Chapter:** Build Verification  
> **Learning Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries of a Spring Modulith application with `ApplicationModules`, protecting module dependency rules, and combining results with module, event, database, and integration tests in CI.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain what a **build gate** is and why architectural errors must fail the build even when Java code still compiles.
2. Write the `ApplicationModules.verify()` check as a JUnit Jupiter test so Maven/Gradle automatically reports errors.
3. Integrate the test into CI, propagate test failures into a failed job status, and require that job to pass before merging.
4. Distinguish violation types: dependency cycles, internal package access, and dependencies outside the `allowedDependencies` policy.
5. Verify the gate using the scenario **PASS → intentionally introduce a violation → FAIL → fix design → PASS**.
6. Spot **false green** states when tests are skipped, undiscovered, scan incomplete modules, or when the CI job does not actually block merges.

**Scenario:** In an e-commerce system, the `orders` module needs to ask the `inventory` module whether stock is available. A developer accidentally imports `inventory.internal.StockJpaRepository` from `orders`. That type might be `public`, so the Java compiler still accepts it; however, the way the two modules are wired violates the team's architectural conventions. A pull request containing this change must be rejected by the quality gate before being merged into the main branch.

## 2. What Does a Build Gate Protect?

A **build gate** is an automatically verifiable condition: when unmet, the build or CI job terminates with a failure status; when configured as a required check on the branch, that failure prevents the pull request from being merged per repository policy.

In Spring Modulith, `ApplicationModules.verify()` checks architectural invariants from the application module model discovered by Spring Modulith, including:

- **No dependency cycles between application modules.** A relationship like `orders → billing → orders` introduces circular coupling.
- **No arbitrary access to another module's internal implementation.** `orders` should rely on APIs published by `inventory`, not directly depend on `inventory.internal`.
- **Respecting the allowed dependencies list**, if the module declares `@ApplicationModule(allowedDependencies = ...)`.

Java has language-level access modifiers like `public`, yet a `public` class is not necessarily an **architectural API** that other modules are permitted to use. Therefore, `compile` PASS does **not** mean module boundaries PASS.

An effective quality gate is an unbroken failure propagation chain:

```mermaid
flowchart TD
    PR["Pull request modifies code"] --> CO["Compile"]
    CO --> JT["JUnit: ArchitectureBoundaryTest"]
    JT --> AM["ApplicationModules.verify()"]
    AM --> D{"Structural violation?"}
    D -->|"No"| OK["JUnit PASS"]
    D -->|"Yes"| NO["JUnit FAIL"]
    OK --> CI["Build/CI job continues"]
    NO --> FAIL["Build/CI job FAIL"]
    FAIL --> BLOCK["Required check unmet → cannot merge"]
    CI --> NEXT["Remaining tests and other gates"]
```

If any link breaks — for example, the test does not run or CI allows ignoring a failed step — the gate fails to protect the architecture.

> **Distinguishing names:** `ApplicationModules.verify()` is a Spring Modulith method. `mvn verify` is a phase in the Maven lifecycle. `gradle check` is Gradle's lifecycle task with the Java plugin. The two build commands only run Spring Modulith's check if the project has wired it into a corresponding test or task.

## 3. Preparing the Sample Application and Expected Boundaries

Suppose the application has the root package `com.example.shop`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── OrderService.java
│   │   └── package-info.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/
│           ├── InventoryService.java
│           └── StockJpaRepository.java
└── test/java/com/example/shop/
    └── ArchitectureBoundaryTest.java
```

Under default module discovery, the two direct subpackages `orders` and `inventory` are application modules. Types directly in the `inventory` package typically belong to the published API; `inventory.internal` is an implementation detail. Projects may customize module declarations and named interfaces; check actual configuration when analyzing results.

Desired dependency design:

```mermaid
flowchart LR
    O["orders: OrderService"] --> Q["inventory: StockQuery (API)"]
    Q --> S["inventory.internal: InventoryService"]
    S --> R["inventory.internal: StockJpaRepository"]
    O -. "Forbidden dependency" .-> R
```

The API in `inventory` represents the business capability needed, without forcing callers to know whether JPA, JDBC, or an external service backs it.

## 4. Creating a Verification Test That Automatically FAILS the Build

Create `src/test/java/com/example/shop/ArchitectureBoundaryTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ArchitectureBoundaryTest {

    @Test
    @DisplayName("Application modules do not violate architectural boundaries")
    void verifiesModuleArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

How it works:

1. JUnit Jupiter identifies the `@Test` method.
2. `ApplicationModules.of(ShopApplication.class)` builds the module model starting from `ShopApplication`'s package.
3. `verify()` checks the structure and throws an error on violations.
4. With no errors, the method finishes normally and JUnit records **PASS**; if `verify()` throws an error, JUnit records **FAIL** and a properly configured build tool fails.

You do not need `assertTrue` or `assertDoesNotThrow`: calling `verify()` already reports errors on its own. `@Tag("architecture")` is useful for grouped test execution but does not change PASS/FAIL logic.

**Choose the right scope:** `ShopApplication.class` must reside in a package covering the modules to verify. If too narrow a starting point is used, the test may PASS by omitting modules. This is one source of “false green” results that should be checked with an intentional failure test case.

**No `@SpringBootTest` or `@ApplicationModuleTest` is needed** for this structural verification class. Architecture is verified from the dependency model of compiled code, requiring neither a Spring ApplicationContext startup nor a database connection.

## 5. Ensuring Maven or Gradle Actually Runs the Test

### 5.1. Testing Dependencies

Maven example with compatible Spring Boot and Spring Modulith dependency management/BOM already declared in the project:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle Groovy DSL example with corresponding version management:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

JUnit Jupiter TestEngine must be present on the test runtime classpath. With Maven, Surefire needs a version supporting JUnit Platform; standard Spring Boot parent/BOM configurations already manage these parts. If managing dependency/plugin versions manually, choose compatible versions rather than copying arbitrary version numbers.

### 5.2. Commands to Enforce the Quality Gate Locally

Maven:

```bash
# Run all Surefire tests, including ArchitectureBoundaryTest
./mvnw test

# Run only the architectural test while fixing a dependency
./mvnw -Dtest=ArchitectureBoundaryTest test

# Run lifecycle up to verify, including the test phase
./mvnw -B verify
```

Gradle:

```bash
# Run the test task on JUnit Platform
./gradlew test

# Run only the architectural verification class
./gradlew test --tests 'com.example.shop.ArchitectureBoundaryTest'

# Run verification tasks attached to check
./gradlew check
```

On Windows you can use `mvnw.cmd` and `gradlew.bat`. `mvn test` only runs tests through Surefire under the current configuration; `mvn verify` runs subsequent phases. Gradle `check` typically depends on the `test` task with the Java plugin, though the task graph may be customized.

| Build Tool | Where Test Results Typically Appear | Conditions for an Effective Gate |
| --- | --- | --- |
| Maven | `target/surefire-reports/` | Surefire discovers `*Test`, uses Jupiter engine, does not skip tests, and does not ignore failures |
| Gradle | `build/test-results/test/`, `build/reports/tests/test/index.html` | `test` task runs JUnit Platform, is not excluded, and does not set `ignoreFailures` |

The evidence to look for is that `ArchitectureBoundaryTest` **actually executed** with the expected test count; simply seeing `BUILD SUCCESS` is not enough.

## 6. Demonstrating the PASS → FAIL → PASS Transition

### 6.1. Baseline: Valid Architecture

Suppose `orders.OrderService` depends only on the following contract:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

The implementation of `StockQuery` and persistence reside in `inventory.internal`. When no other violating dependencies exist, `ArchitectureBoundaryTest` is expected to PASS.

### 6.2. Intentionally Introducing a Boundary Violation

Create a type that is accessible at the Java level yet resides inside module internals:

```java
package com.example.shop.inventory.internal;

public final class InventoryDebugCounter {
    private InventoryDebugCounter() { }

    public static int currentCount() {
        return 10;
    }
}
```

Have a class in `orders` use that type directly:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.InventoryDebugCounter;

class OrderStockCheck {
    boolean canProceed() {
        return InventoryDebugCounter.currentCount() > 0;
    }
}
```

Java can compile both classes because `InventoryDebugCounter` is `public`. Yet `orders` just bypassed `inventory`'s default API to depend on `inventory.internal`. `ArchitectureBoundaryTest` must report **FAIL** if module discovery scope and default rules are applied as expected.

An illustrative output (actual messages vary by Spring Modulith version):

```text
ArchitectureBoundaryTest > verifiesModuleArchitecture() FAILED
  Violation: orders depends on inventory.internal.InventoryDebugCounter

Tests run: 1, Failures: 1
BUILD FAILURE
```

In real logs, read the source/target module information and the offending type or dependency. Do not rely on a fixed exception string to identify violations.

### 6.3. Fixing the Design, Then Confirming the Gate Turns Green Again

Remove the direct call to `InventoryDebugCounter` in `orders`. If business logic needs to check stock, `OrderStockCheck` should accept `StockQuery` from the `inventory` API:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockQuery;

class OrderStockCheck {
    private final StockQuery stockQuery;

    OrderStockCheck(StockQuery stockQuery) {
        this.stockQuery = stockQuery;
    }

    boolean canProceed(String sku, int quantity) {
        return stockQuery.available(sku, quantity);
    }
}
```

Re-run the architectural test, then run the appropriate test suite. Expected outcome: the architectural test PASSES and related unit/module tests still PASS. There is no need to modify or disable `ArchitectureBoundaryTest` to achieve this result.

**Avoid shortcuts:** moving `InventoryDebugCounter` or a JPA repository to the `inventory` root package just to turn the test green can leak implementation details. The fix should reflect the genuine business contract between modules.

## 7. Gating Cycles and Dependency Policies

The gate does more than catch imports into `internal` packages.

### 7.1. Cycles Between Modules

```mermaid
flowchart LR
    O["orders"] --> P["payments"]
    P --> O
```

Two modules can use only each other's public APIs and still form a cycle. `ApplicationModules.verify()` checks dependency cycles; if the test detects this structure, the gate will FAIL.

Remediation options include adjusting dependency direction, moving orchestration to a module with appropriate responsibility, or replacing reverse calls with events when business requirements permit. When using events, additional tests are needed to verify asynchronous handling, transactions, and failure branches.

### 7.2. Dependencies Outside the Allowed List

If `orders` is allowed to depend only on `inventory`, declare it in `com.example.shop.orders.package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

A dependency from `orders` to another module outside the list can cause `verify()` to throw an error. This rule helps govern even dependencies on **public APIs** of modules that the architecture disallows.

If there is a need to expose an API inside a subpackage, Spring Modulith supports `@NamedInterface` and dependency names like `inventory::query`. Only expose intentional API surfaces and update `allowedDependencies` after a design review; do not widen the policy simply to mask errors.

| Error Category | How Does the Gate Detect It? | Preferred Remediation |
| --- | --- | --- |
| Module A uses a type in B's `internal` part | Reference relationship crosses module API | Use a clearly designed public API or named interface |
| A depends on B and B depends on A | Module cycle | Remove reverse dependency, revisit module roles or events |
| A depends on C outside `allowedDependencies` | Policy declared for A | Remove invalid dependency or revise policy with architectural justification |

## 8. Turning Test Failures into an Unbypassable CI State

A test FAIL on a developer's machine only helps that individual. To prevent regressions on the main branch, CI must execute that test for pull requests and a **required status check** must be enforced on the target branch.

### 8.1. GitHub Actions: Maven

Example for a repository with Maven Wrapper and an application using Java 21 (adjust versions to your project):

```yaml
name: Module architecture gate

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture-gate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Verify build including architecture tests
        run: ./mvnw -B verify

      - name: Keep test reports for review
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-test-reports
          path: target/surefire-reports/
          if-no-files-found: warn
```

The Maven step fails when tests report errors and the build is not configured to ignore failures. The `upload-artifact` step runs even when the build fails to preserve reports for diagnosis; it does **not** turn a FAILED Maven step into PASS.

If the repository has multiple Maven modules, ensure the build command covers the project actually containing `ArchitectureBoundaryTest`; report paths also need adjustment per module.

### 8.2. GitHub Actions: Gradle

For a project using Gradle Wrapper, keep the same job structure and replace the Maven steps with:

```yaml
- name: Verify build including architecture tests
  run: ./gradlew --no-daemon check

- name: Keep test reports for review
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: gradle-test-reports
    path: build/test-results/test/
    if-no-files-found: warn
```

In a standard Java plugin project, `check` depends on `test`. If the project defines a separate `architectureTest` task that is **not** wired into `check`, invoke it explicitly or connect it to the task graph. Otherwise, CI may stay green without ever checking module boundaries.

### 8.3. Enforcing Requirements Before Merge

Once the workflow exists and has run successfully at least once, configure repository branch protection or rulesets to require the **`architecture-gate`** job to succeed before merging into `main`. With other CI setups, choose the exact check name of the job executing the architectural test.

Operational rules the team should agree upon:

- Pull requests must run on the candidate commit according to repository policy.
- The job fails if the architectural test fails; do not use configurations turning failures into warnings.
- Do not bypass required checks in normal merge workflows.
- Test reports and logs contain enough detail for the author to spot the invalid dependency.
- If an architectural change is approved, update the API or dependency policy transparently and re-run all related tests.

**A green CI run is only meaningful when the job executes completely and is a mandatory condition.** A workflow showing success on unrelated steps alone does not guarantee the architecture gate has been satisfied.

## 9. Preventing “False Greens”: Configurations That Invalidate the Gate

| Risk | Symptom or Example | How to Verify and Fix |
| --- | --- | --- |
| Skipping tests in Maven | `-DskipTests`, `-Dmaven.test.skip=true` | Remove skip flags in the gate job, look for `ArchitectureBoundaryTest` in Surefire reports |
| Skipping Gradle task | `-x test` or task skip configuration | Run the test execution task and inspect actual reports |
| CI swallows errors | `continue-on-error: true`, shell `|| true`, Gradle `ignoreFailures = true` | Let the build command propagate non-zero exit codes so the job FAILS |
| Maven ignores test failures | `testFailureIgnore` / `maven.test.failure.ignore` configuration | Restore default error reporting and prove a test FAIL fails Maven |
| JUnit does not discover test | Missing Jupiter TestEngine, incompatible Surefire, Gradle lacks `useJUnitPlatform()` | Inspect reports and run `ArchitectureBoundaryTest` directly |
| Class name breaks convention | Test named `*IT` while only default Surefire runs | Use `*Test` or configure an integration test plugin explicitly |
| All tests filtered out | `@Tag` mismatches filter, only another test group runs | Check executed test count; run full suite in the gate |
| Scan scope misses modules | `ApplicationModules.of(...)` starts from an unsuitable package | Inspect module discovery scope and test an intentional violation |
| Job not required on merge | Check fails yet merge is still allowed | Configure required checks/rulesets properly for the main branch |
| Multi-subproject builds | Command builds only a module without the architectural test | Run the right subproject or full reactor; check reports of the test hosting the gate |

Specifically, **do not treat “0 tests” as an architectural PASS**. With Maven Surefire, projects can configure `failIfNoTests` appropriately to catch missing test classes; however, evaluate Maven submodules that genuinely have no tests separately. With Gradle, running tests with `--tests` and inspecting reports confirms the verification class exists. Also review any tag-based test filters if used for the gate.

Avoid enabling a filter that runs only the `architecture` tag on the default `test` task if doing so removes all other unit tests. A separate gate for early feedback can run alongside a step running the full test suite, but it should never create the illusion that behavioral tests also PASSED.

## 10. Verifying the Gate with a Controlled Experiment

You cannot look at a single green build and assert the quality gate works. You need an experiment confirming the **failure propagation path**:

1. **Measure baseline state.** Run `./mvnw -B verify` or `./gradlew check`; locate `ArchitectureBoundaryTest` in the test report and confirm PASS.
2. **Intentionally introduce an illegal dependency** on a test branch: `orders` uses `inventory.internal.InventoryDebugCounter`. Ensure the Java code still compiles to prove this is an architectural violation.
3. **Re-run the exact CI command.** Require the architectural test to FAIL, the build process to return a non-zero exit code, and the CI job to turn FAIL.
4. **Observe merge policy.** With required checks enabled, the test pull request cannot pass this condition while the job is FAIL.
5. **Fix the root cause.** Remove the internal dependency, replace it with `inventory.StockQuery`, or adjust module design per agreed policy.
6. **Re-run.** Confirm the architectural test PASSES, required behavioral tests PASS, and the CI job succeeds.

```mermaid
sequenceDiagram
    participant D as Developer
    participant CI as CI
    participant J as JUnit + Spring Modulith
    participant B as Branch protection
    D->>CI: Submit PR with invalid dependency
    CI->>J: Run ArchitectureBoundaryTest
    J-->>CI: FAIL: boundary violation
    CI-->>B: Required check FAIL
    B-->>D: Merge requirements not met
    D->>CI: Push fix using valid API
    CI->>J: Re-run tests
    J-->>CI: PASS
    CI-->>B: Required check PASS
    B-->>D: Architecture gate passed
```

There is no need to merge broken code to perform this experiment. Use a test branch/pull request and remove the invalid dependency after verification.

**Acceptance evidence** should include the executed test name, violation message or report link, FAIL exit code/job status before fixing, and PASS result after fixing. That is how you verify the gate truly works rather than merely having a CI YAML file on disk.

## 11. Diagnosing Violations to Fix the Root Cause

When `verify()` fails:

1. **Identify the source module**, target module, and the type/dependency path causing the error.
2. **Classify:** `internal` package, cycle, or `allowedDependencies`.
3. **Determine business need:** what capability does the calling module actually need from the target module?
4. **Fix the boundary:** use a published API, create an appropriate business contract, flip dependency direction, or design events when appropriate.
5. **Re-run** the architectural test and all impacted tests.
6. **Re-check CI logs/reports** to confirm the test ran and was not skipped.

Not every violation should be solved with `@NamedInterface` or by expanding `allowedDependencies`. If the existing rule is sound, relaxing permissions only weakens the gate. If the rule genuinely needs to change, review it with module owners and document the architectural decision clearly.

## 12. Where Does the Architecture Gate Fit in the Spring Modulith Testing Strategy?

`ApplicationModules.verify()` verifies **static dependency structure**. It does not directly prove that listeners execute properly, database transactions roll back properly, or an HTTP endpoint works. Therefore, the `SPRING_MODULITH_VERIFICATION_TESTING` module also requires other test layers:

| Test Type | Verification Question | Can Results Act as a CI Gate? |
| --- | --- | --- |
| `ApplicationModules.verify()` in JUnit | Are module boundaries, cycles, and dependency policies valid? | Yes, via JUnit and build |
| Unit test | Are business logic and error branches correct? | Yes |
| `@ApplicationModuleTest` | Do the module's Spring beans and collaboration scope work properly? | Yes |
| Event testing | Are events published, delivered, and handled properly in success/failure scenarios? | Yes |
| Database testing | Do transactions, repositories, migrations, and data constraints behave as expected? | Yes |
| Integration testing | Do components connected via APIs, messaging, and external systems collaborate properly? | Yes |

These tests have different execution costs; architectural tests are typically fast and suited for catching invalid dependencies early. CI can organize multiple jobs in parallel or in layers for fast feedback, but must require all necessary jobs to succeed before merging.

**Limitation to remember:** static dependency analysis does not fully cover runtime links via reflection, string-based class names, HTTP, message brokers, or other dynamic dependency mechanisms. If code lies outside the module discovery scope or tests do not run, `verify()` may PASS without the system being comprehensively verified.

## 13. Hands-On Exercise: Building a Gate That Blocks Architectural Errors

**Requirement:** Given an application with `orders` and `inventory`, set up a quality gate such that a Java-valid change that improperly depends on `inventory.internal` causes the PR to fail.

### Part A — Build the Test

1. Create exactly two application modules under the application's root package.
2. Add JUnit Jupiter and Spring Modulith test dependencies according to your build tool.
3. Create `ArchitectureBoundaryTest` calling `ApplicationModules.of(ShopApplication.class).verify()`.
4. Run the test from IDE and build tool; capture the test report proving it executed.

### Part B — Introduce a Violation into the Build

1. Have a class in `orders` reference a `public` type in `inventory.internal`.
2. Verify compilation succeeds while the architectural test FAILS.
3. Record the test failure, source/target modules, and Maven/Gradle status.
4. Fix the caller to use `StockQuery` in the `inventory` root package; re-run and confirm PASS.

### Part C — Activate the CI Gate

1. Add a workflow running `mvn verify` or `gradle check` depending on your build tool.
2. Ensure there are no `skipTests`, `-x test`, `continue-on-error`, or error-swallowing mechanisms.
3. Set the job running the test as a required check for the main branch.
4. On a test branch, verify that a commit with a violation makes the job FAIL and blocks merging.
5. After fixing, verify the job PASSES; run additional related module, event, database, or integration tests.

### Acceptance Checklist

- [ ] An architectural JUnit test exists and is discovered in Maven/Gradle reports.
- [ ] `ApplicationModules.of(...)` covers the modules to verify.
- [ ] A negative test case exists: code compiles yet `verify()` FAILS due to internal module access.
- [ ] CI receives a non-zero exit code and displays job FAIL when the test errors.
- [ ] The architecture job is a required check on the protected branch.
- [ ] The gate cannot be bypassed via test-skipping or failure-ignoring configurations.
- [ ] After fixing module APIs, the build and related behavioral tests PASS.

## 14. Self-Assessment Questions

1. Why does `javac` accept a `public` import while `ApplicationModules.verify()` can still report a violation?
2. What links are needed for an exception from `verify()` to genuinely block merging a pull request?
3. What is the difference between a passing `gradle check` task and having proof that `ArchitectureBoundaryTest` actually ran?
4. Why does a CI job with `continue-on-error: true` fail to meet quality gate objectives?
5. If a test FAILS because `orders` references `inventory.internal`, what two possible fixes are better than exposing the entire internal repository?
6. When fixing a cycle between two modules using events, what runtime tests should be added?
7. How do you prove that a required check genuinely prevents violating changes rather than merely having a CI workflow file present?

**Takeaway:** A Spring Modulith architectural build gate is only reliable when `ApplicationModules.verify()` runs as an actual test, errors propagate across JUnit → Maven/Gradle → CI, and the CI job becomes a required check before merging. The FAIL → fix → PASS experiment is the clearest proof that module boundary rules are being enforced.
