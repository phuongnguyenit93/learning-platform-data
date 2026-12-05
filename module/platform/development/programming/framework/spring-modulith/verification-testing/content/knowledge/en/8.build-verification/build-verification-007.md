# Running Verification on CI

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries with `ApplicationModules` and inter-module dependency policies; combining `@ApplicationModuleTest`, event, database, and integration testing into an anti-regression quality gate.

## 1. Objectives

After this lesson, you will be able to:

1. Put `ApplicationModules.verify()` into a CI pipeline via a JUnit Jupiter test.
2. Write a GitHub Actions workflow for a Spring Modulith project using Maven **or** Gradle, from checkout and JDK setup to running and archiving test reports.
3. Understand the propagation path of an architectural error: **dependency violation → JUnit FAIL → build FAIL → CI job FAIL → required check unmet**.
4. Choose to run structural tests early, followed by unit, `@ApplicationModuleTest`, event/database/integration tests.
5. Spot “false green” CI runs when tests are skipped, misfiltered, the build misses modules, or failure statuses are ignored.
6. Prove the quality gate works via an intentional experiment: code compiles yet violates architecture, then fix and re-run.

**Scenario:** A retail project has two application modules, `orders` and `inventory`. The team agreed that `orders` only uses the published API of `inventory` and never accesses repositories in `inventory.internal`. A developer opens a pull request that accidentally introduces an invalid dependency. The goal of CI is to catch this error before merging, even when Java compilation and several unit tests still pass.

## 2. What Does “Running Verification on CI” Actually Involve?

**Continuous Integration (CI)** is the process of automatically checking changes pushed to a repository. With Spring Modulith, architecture is only protected if CI **actually executes** the check and **preserves the failure status** from the check all the way to the merge decision.

```mermaid
flowchart TD
    PR["Commit / Pull request"] --> CO["Checkout source + JDK + dependencies"]
    CO --> CP["Compile source code and tests"]
    CP --> JT["JUnit Jupiter: ModuleArchitectureTest"]
    JT --> AV["ApplicationModules.verify()"]
    AV --> D{"Boundary violation?"}
    D -->|"Yes"| TF["JUnit test FAIL"]
    TF --> BF["Maven / Gradle FAIL"]
    BF --> CF["CI required check FAIL"]
    D -->|"No"| TP["JUnit test PASS"]
    TP --> RT["Unit / module / event / DB / integration tests"]
    RT --> G{"Mandatory checks pass?"}
    G -->|"Yes"| OK["Quality requirements met for merge"]
    G -->|"No"| CF
```

Note two easily confused terms:

| Name | Level | Function |
| --- | --- | --- |
| `ApplicationModules.verify()` | Spring Modulith API | Checks application module boundaries and dependency rules |
| `mvn verify` | Maven lifecycle phase | Executes phases up to `verify`, including `test` and configured plugins |
| `gradle check` | Gradle Java plugin lifecycle task | Executes verification tasks attached to `check`, typically including `test` |
| Required status check | Repository rule | Requires a specific job/check to finish successfully before merging |

`mvn verify` does not automatically know which modules `orders` is allowed to depend on. Neither does `gradle check`. The **connecting link** is a JUnit test invoking `ApplicationModules.verify()` that is discovered and executed by the build tool.

## 3. Preparing an Architectural Test So CI Has Something to Run

Example Spring Boot application with main class in `com.example.shop`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── OrderService.java
│   │   └── package-info.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/StockJpaRepository.java
└── test/java/com/example/shop/
    └── ModuleArchitectureTest.java
```

Under Spring Modulith's default module recognition conventions, `orders` and `inventory` are two application modules beneath the root package. Types directly in a module's root package typically belong to its published API; subpackages such as `inventory.internal` are implementation internals. Projects can customize module discovery and named interfaces, so scan scope should be checked against actual configuration.

Create `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules comply with architectural boundaries")
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Requirements for the test to deliver value in CI:

- Import `@Test` from `org.junit.jupiter.api.Test` and include the JUnit Jupiter TestEngine on the test runtime classpath.
- `ShopApplication.class` must reside in a package covering all modules to verify. Picking a class in too narrow a package can miss invalid dependencies.
- The test sits in the `src/test/java` source set; `*Test` naming works smoothly with standard Maven Surefire and Gradle.
- The test **does not need** `@SpringBootTest` or a database: `verify()` analyzes the module model and reports architectural errors without starting the application to run the static check.

When `verify()` throws an error, JUnit records FAIL. No dummy assertion is needed for JUnit to observe the result.

### 3.1. Test Dependencies

With Maven, assuming compatible Spring Boot and Spring Modulith versions are already managed:

```xml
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
```

With Gradle Groovy DSL, appropriate version management is also required:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If the project lacks a parent/BOM or dependency management for Spring Modulith, add version configuration compatible with your Spring Boot version. Maven Surefire must support JUnit Platform; Gradle's `Test` task must call `useJUnitPlatform()`. Do not treat successful code compilation as proof that tests were discovered.

## 4. CI with GitHub Actions and Maven

In an application repository using Maven Wrapper, you can create `.github/workflows/modulith-verification.yml`. This is an **example configuration**; do not create this file if the project uses Gradle.

```yaml
name: Spring Modulith verification

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    name: Compile, test and verify
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Run Maven verification
        run: ./mvnw -B --no-transfer-progress verify

      - name: Retain JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

Decisions in this example:

1. `pull_request` validates candidates before merging; `push` on `main` also catches regressions after changes land on the branch.
2. `actions/setup-java` provisions a consistent JDK environment. Replace `21` with the Java version your project supports.
3. `cache: maven` helps reuse dependencies; it does not replace building or running tests.
4. `./mvnw -B --no-transfer-progress verify` runs Maven's lifecycle through `verify`, during which Surefire normally runs `*Test` JUnit tests in the `test` phase.
5. `if: always()` preserves Surefire reports for diagnosis even when an earlier step FAILS. Uploading reports does not turn a FAILED test outcome into PASS.
6. `**/target/surefire-reports/**` can collect reports from Maven submodules; actual report paths still depend on plugin configuration.

**Deployment prerequisite:** the repository must include `mvnw` and accompanying Maven Wrapper files; the script must be executable on Linux. If not using Wrapper, replace it with a pre-installed Maven command or one standardized on your organization's runners.

**Caution:** `mvn verify` runs Failsafe integration tests only when the project has configured the corresponding plugin and lifecycle bindings. If `@ApplicationModuleTest`, DB tests, or event tests are configured under separate test tasks/profiles, the workflow must invoke those exact steps as well.

### 4.1. What Causes the Maven Job to Fail?

When the architectural test is executed by Surefire:

```text
ModuleArchitectureTest.verifiesModuleBoundaries()
    → ApplicationModules.verify()
    → reports dependency violation
    → JUnit FAIL
    → Surefire reports test failure
    → Maven non-zero exit code
    → GitHub Actions job FAIL
```

Specific exception messages vary by Spring Modulith version. When analyzing, look for the source module, target module, and offending dependency type, such as `orders → inventory.internal.StockJpaRepository`.

## 5. CI with GitHub Actions and Gradle

For a project using Gradle Wrapper, the equivalent workflow can be:

```yaml
name: Spring Modulith verification

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    name: Compile, test and check
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Run Gradle checks
        run: ./gradlew --no-daemon check

      - name: Retain test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-test-results
          path: '**/build/test-results/**'
          if-no-files-found: warn
```

With the Java plugin, Gradle `check` normally depends on the `test` task, and `test` runs JUnit Platform when `useJUnitPlatform()` is called. If the project customizes tasks or separates `architectureTest`, wire that task into `check` or invoke it explicitly in CI.

**These two workflows are build-tool alternatives, not two mandatory files in one project.** Both must ensure that commands run locally and in CI inspect the exact same modules and test runtime classpath.

## 6. Separating Structural Verification from Behavioral Verification

In a Spring Modulith application, the architectural test verifies only module relationships recognized by the tool. It cannot prove that:

- `OrderService` handles out-of-stock scenarios properly per business rules.
- Modules initialize Spring beans successfully in `@ApplicationModuleTest`.
- `OrderPlaced` is published with the proper payload and listeners react accurately.
- Transactions, JPA mappings, and migrations work properly with the database.
- HTTP/APIs, message brokers, or external systems integrate properly.

Therefore, CI should include both **structural checks** and **behavioral checks**. Structural tests are typically low-cost and suited to fail fast; module tests and integration tests may require heavier resources.

| Layer | Example | Environment Dependency |
| --- | --- | --- |
| Compile | `javac`, `compileJava` | JDK and dependency classpath |
| Structural verification | JUnit calling `ApplicationModules.verify()` | Test runtime, compiled code |
| Unit test | Out-of-stock order must be rejected | Simple fixtures, typically without Spring |
| Module test | `@ApplicationModuleTest` for `orders` | Spring test context |
| Event/DB test | Publish/handle events, repositories, transactions | DB/broker or appropriate test environment |
| Integration/API test | Ordering flow across endpoints and modules | Multiple runtime components |

### 6.1. A Single Job Is Often Enough

If all architectural, unit, and module tests reside in the `test` source set and integration tests are wired into the build lifecycle, `./mvnw -B verify` or `./gradlew check` can execute all necessary tests. This is usually the lowest-configuration starting point.

Inspect actual reports: test class names, executed test counts, failure counts, and which test groups are not included in the lifecycle. Running `verify` or `check` **does not automatically** cover every type of test the team has written.

### 6.2. When Fail-Fast Is Needed: Two Steps in One Job

Maven example running the structural test separately first:

```yaml
- name: Architectural verification first
  run: ./mvnw -B -Dtest=ModuleArchitectureTest test

- name: Full test suite
  run: ./mvnw -B verify
```

If the architectural test FAILS, the next step is normally skipped under GitHub Actions' default success condition, and the job fails. If it PASSES, the full suite runs and may re-run `ModuleArchitectureTest`. That re-run has a cost, yet keeps the full suite comprehensive.

In Gradle, you can do the same:

```yaml
- name: Architectural verification first
  run: ./gradlew --no-daemon test --tests 'com.example.shop.ModuleArchitectureTest'

- name: Full test suite
  run: ./gradlew --no-daemon check
```

Single-class selection commands suit **single-module build projects** or setups where test names/paths are explicit. In a multi-module Maven reactor, `-Dtest=ModuleArchitectureTest` can cause Surefire to error on projects lacking that class; select the right project with `-pl`/`-am` and appropriate test discovery flags. With Gradle multi-project builds, use the subproject task path if needed, such as `:app:test`.

### 6.3. Splitting into Multiple Jobs with Dependencies

When integration tests require containers/databases and take significant time, a pipeline can use two jobs:

```mermaid
flowchart TD
    PR["Pull request"] --> A["Job architecture: compile + verify()"]
    A -->|"PASS: needs"| B["Job behavior: unit + module + event + DB/integration"]
    A -->|"FAIL"| F["Required check FAIL; dependent job does not proceed"]
    B -->|"PASS"| OK["Required checks passed"]
    B -->|"FAIL"| F
```

Example `jobs` block in GitHub Actions using Maven Wrapper:

```yaml
jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Verify module boundaries
        run: ./mvnw -B -Dtest=ModuleArchitectureTest test

  behavior:
    needs: architecture
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run required behavioral checks
        run: ./mvnw -B verify
```

Each job runs in its own environment; the `behavior` job needs its own checkout, JDK, and dependencies. `needs: architecture` makes `behavior` run by default only when `architecture` succeeds. In this setup, `verify` in `behavior` typically re-runs the architectural test; that is acceptable to keep the full suite intact.

If choosing a parallel model, remove the `needs` relationship and mark **all necessary jobs** as required checks. A failing architecture job must not be masked by a passing unit/integration job.

## 7. From Green/Red Jobs to Merge Conditions

Merely declaring a workflow in the repository only enables running CI. **To truly block merges**, the repository must enforce branch protection/rulesets requiring the corresponding checks to succeed.

General configuration process for GitHub:

1. Push the workflow to the repository and run it at least once so the system registers the actual check/job names.
2. Open branch protection/ruleset settings for the target branch, such as `main`.
3. Enable requiring status checks to pass before merging.
4. Select the exact job name containing verification, e.g., `Compile, test and verify`, or both `architecture` and `behavior` if split.
5. Test on a pull request with a violation to confirm a FAILED check genuinely blocks PR merge eligibility.

Choose stable, distinct check names to avoid picking a job from another workflow by mistake. For merge queues or repositories with special trigger rules, ensure the workflow runs on the events required by that policy.

Avoid conditional filters that prevent a **required check** from appearing on pull requests that need verification. Depending on repository rules, missing or pending checks can stall merges; the key is triggering required jobs consistently without gaps.

## 8. A Negative Test to Prove CI Actually Catches Violations

Before considering the gate complete, introduce an **intentional** violation on a test branch. This validates `verify()`, JUnit, the build tool, CI, and branch protection together.

### 8.1. Initial Valid Structure

The `inventory` module publishes an API:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

`orders` uses only `StockQuery`, while the real query implementation lives in `inventory.internal`. Before introducing the violation, run the architectural test and confirm the report shows `ModuleArchitectureTest` PASSING.

### 8.2. Creating Code That Compiles Yet Violates Architecture

Add a `public` type in `inventory`'s internal package:

```java
package com.example.shop.inventory.internal;

public final class DebugStockCounter {

    private DebugStockCounter() {}

    public static int currentCount() {
        return 1;
    }
}
```

Then reference it from `orders`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.DebugStockCounter;

class OrderProbe {
    boolean hasStock() {
        return DebugStockCounter.currentCount() > 0;
    }
}
```

With Java visibility as shown, the code can **compile PASS**. Yet `orders` now depends directly on `inventory.internal`, bypassing the module's default published API.

Run:

```bash
# Maven: code can compile, then the test catches the architectural error
./mvnw compile
./mvnw -Dtest=ModuleArchitectureTest test

# Or with Gradle
./gradlew compileJava
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
```

**Expected result:** compile PASSES, architectural test FAILS. When pushing the test branch to a pull request, the CI job containing the test also FAILS. If it stays green, do not immediately assume `verify()` is broken; check whether the test actually executed, whether the root package covers both modules, whether API configuration was customized, and whether failures were ignored.

### 8.3. Fixing the Dependency and Observing a Green Gate

Remove the `DebugStockCounter` reference from `orders`, replacing it with `StockQuery` in the `inventory` root package. Keep inventory lookup implementation inside the module owning the data.

Re-run the architectural test and full suite; only when all mandatory gates PASS does the CI check succeed. **Turning tests green by disabling checks or arbitrarily moving internal repositories to the public API** defeats the lesson's goal.

## 9. When CI Is “Falsely Green”: Things to Check

| Situation | Why Is It Dangerous? | How to Fix |
| --- | --- | --- |
| Maven uses `-DskipTests` or `-Dmaven.test.skip=true` | Skips executing tests, sometimes even compiling tests | Remove skip flags in the gate job; check reports for `ModuleArchitectureTest` |
| Gradle uses `-x test` | Skips the `test` task even though `check` runs | Do not exclude tests from the gate job |
| `continue-on-error: true`, shell swallowing errors, `ignoreFailures` | Test FAILS yet CI can still show PASS | Let non-zero exit codes propagate to the job |
| Maven `testFailureIgnore` or equivalent | Surefire can let the build continue despite failing tests | Remove failure-ignoring configuration |
| Missing JUnit Jupiter TestEngine | `@Test` may compile yet tests do not run properly | Check dependencies, Surefire, and JUnit Platform |
| Gradle has not called `useJUnitPlatform()` | Jupiter tests are not discovered as expected | Configure the `Test` task to run JUnit Platform |
| Test name does not match Surefire | `*IT` may not run under default unit test filters | Use `*Test` or configure Failsafe properly |
| CI runs tests with wrong tag filter | Result may be 0 tests or missing architectural test | Check executed test count and reports; fix filter |
| `ApplicationModules.of(...)` scans incompletely | Violations in modules outside scope go undetected | Confirm root package and test an intentional violation |
| Building only one Maven/Gradle subproject | Project containing the architectural test is not executed | Run the right project/reactor and check its reports |
| Separate `architectureTest` task not wired to `check` | `gradle check` skips the custom gate | Wire task dependency or invoke the task explicitly in CI |
| Job is not in required checks | Pull requests can merge even when the job FAILS | Enable appropriate branch protection/ruleset |

### 9.1. Read Reports Instead of Only Reading `BUILD SUCCESS`

Common report locations:

```text
Maven:
target/surefire-reports/
  TEST-com.example.shop.ModuleArchitectureTest.xml

Gradle:
build/test-results/test/
  TEST-com.example.shop.ModuleArchitectureTest.xml
build/reports/tests/test/index.html
```

Paths may include a subproject prefix or vary by plugin configuration. Look specifically for `ModuleArchitectureTest`, the executed test count, and the result. If report files do not exist, verify test discovery before concluding the architecture passed.

### 9.2. Do Not Conflate Compile Errors and Architectural Errors

`javac` can fail due to wrong method signatures, incompatible types, imports of nonexistent classes, or invalid Java access modifiers. In those cases, the build stops **before** the architectural test produces a result.

Conversely, a `public` class in an internal package can be accepted by the compiler; only when `ApplicationModules.verify()` runs does the boundary-crossing dependency appear. CI reports must clearly show **which stage and test** failed so authors do not confuse Java errors with module policy errors.

## 10. Running Reliable Behavioral Tests and Integration Resources on CI

Spring Modulith supports `@ApplicationModuleTest` to test a module inside a Spring test context. This test serves a different goal from `ApplicationModules.verify()`: it can uncover bean initialization errors, component collaboration bugs, or runtime behaviors.

For modules using events and persistence, CI may need:

- **Event tests:** assert event type, payload, and listener handling per contract. Tests involving asynchronous processing need proper synchronization/await conditions rather than arbitrary fixed sleeps.
- **Database tests:** provision a test database matching the real database type, migrations/schemas, and deterministic data; verify transactions and constraints.
- **Integration tests:** provision dependent services using service containers, Testcontainers, or test doubles matching test scope; do not assume GitHub runners come with a database or broker pre-installed.
- **Secrets/configuration:** use the CI system's secrets mechanism for sensitive values; never hardcode credentials in workflows.

With Maven, integration test classes like `*IT` can be executed by Failsafe when properly configured. With Gradle, you can create a separate test suite/task and wire it into `check` or a mandatory CI step. **The command name `verify` or `check` alone does not prove these dynamic tests are configured to run.**

A complete pipeline should provide separate reporting or at least clearly distinguish root causes: architectural dependency, business assertion, Spring context bootstrap, events, database, or integrated external systems.

## 11. Checklist Before Enabling Required Checks

| Item to Verify | Evidence to Collect |
| --- | --- |
| Architectural test exists | `ModuleArchitectureTest` uses JUnit Jupiter and calls `ApplicationModules.of(...).verify()` |
| CI discovers and executes the test | Test report includes the class and executed test count > 0 |
| Full scan scope | Root application class covers modules and negative test is caught |
| Build propagates failure properly | When `verify()` FAILS, Maven/Gradle returns non-zero exit code |
| CI propagates failure properly | Job FAILS when architectural test FAILS, no ignore flags used |
| Target branch is protected | Corresponding job is listed in required checks/rulesets |
| Full suite executes | Related unit, `@ApplicationModuleTest`, event, DB, and integration tests all have an execution path |
| Reports remain accessible | Logs and XML/HTML reports can be inspected when job FAILS |
| Project uses one clear build tool | Maven/Gradle workflow matches repository, stable JDK, and dependencies |
| Regression test verified | FAILS on intentional invalid dependency; PASSES after fixing via valid API |

## 12. Hands-On Exercise: Setting Up and Verifying the CI Gate

**Context:** Shop application repository has `orders` and `inventory` modules, `ShopApplication` in the root package, and `ModuleArchitectureTest` as in section 3. The project uses **Maven or Gradle** according to its existing setup.

### Part A — Build the Pipeline

1. Place the architectural test file in the test source set and verify it runs locally.
2. Add a GitHub Actions workflow matching your actual build tool, JDK, and branch name.
3. Run the full test suite in CI; preserve JUnit reports even on failure.
4. Check reports for the architectural test, related business/module tests, and expected test counts.

### Part B — Verify the Failure Propagation Path

1. Create a `public` type in `inventory.internal`; add a reference from `orders`.
2. Run compilation alone and confirm the Java code remains valid.
3. Run the architectural test and capture the violation message.
4. Push the test branch, open a pull request, and confirm the CI job FAILS.
5. Enable the required check on the target branch and confirm the PR does not meet merge conditions.

### Part C — Fix and Prevent Regressions

1. Remove the dependency on the internal type; switch the caller to `inventory.StockQuery`.
2. Re-run the structural test, then the full suite including related behavioral tests.
3. Push the fix commit, confirm the job/check PASSES, and verify reports contain test results.
4. Double-check that the workflow does not use `skipTests`, `-x test`, broken filters, failure ignoring, or an incomplete root package.

### Acceptance Criteria

- [ ] CI has a Maven/Gradle command that genuinely runs the JUnit architectural test.
- [ ] Have evidence of **compile PASS, architectural verification FAIL** when introducing an invalid dependency.
- [ ] Violations surface as JUnit failure, build failure, and CI job failure.
- [ ] Required check blocks merging when the architectural job FAILS.
- [ ] After fixing via module API, the architectural test and required behavioral suite PASS.
- [ ] CI reports are sufficient to distinguish boundary errors, behavioral errors, and test infrastructure errors.
- [ ] Broken code never needs to be merged to prove the quality gate works.

## 13. Self-Assessment Questions

1. Why is merely declaring `./mvnw verify` in a workflow insufficient to assert that `ApplicationModules.verify()` ran?
2. When the JUnit architectural test FAILS yet CI still reports green, which configurations do you inspect first?
3. Why must you test an intentional invalid dependency instead of trusting a single passing build?
4. How does `needs: architecture` change the execution order and behavior of the `behavior` job?
5. Can a passing `@ApplicationModuleTest` replace structural verification? Why or why not?
6. In a multi-submodule Maven project, why might `-Dtest=ModuleArchitectureTest test` require selecting a specific project scope?
7. When a CI workflow succeeds yet required checks are not configured, is the repository already protected against architectural violations?
8. If `verify()` PASSES yet a listener processes events in the wrong transaction, what type of test must be added?

**Takeaway:** Running verification on CI means establishing an unbroken verification path from `ApplicationModules.verify()` to JUnit, Maven/Gradle, the CI job, and required merge checks. **The test must actually run, failures must be preserved, and behavioral tests must still be executed.** Only after proving FAIL on an intentional violation and PASS after fixing does the quality gate have proof it works properly.
