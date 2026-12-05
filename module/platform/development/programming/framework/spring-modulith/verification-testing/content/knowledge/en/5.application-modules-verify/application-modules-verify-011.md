# Protecting `ApplicationModules.verify()` from Being Bypassed

## 1. Why Having an Architecture Test Is Not Enough on Its Own

Spring Modulith helps organize a Spring Boot application into **application modules** with clear boundaries. `ApplicationModules.verify()` checks static dependency relationships between modules, catching issues such as dependency cycles, internal package access, or using modules outside `allowedDependencies`.

Yet even after a team writes a test calling `verify()`, a pull request can still introduce invalid dependencies if **the test is not executed**, **the exception is ignored**, or **CI does not require the check to pass**. For instance, someone runs the build with `-DskipTests`, accidentally leaves `@Disabled` on the test class, or drops the architecture check job from the pipeline. At that point, a "green build" no longer proves module boundaries are protected.

The goal of **Protecting `verify()` from Being Bypassed** is to establish a **trustworthy quality gate** for the `SPRING_MODULITH_VERIFICATION_TESTING` unit: verifying architecture with `ApplicationModules` and dependency rules, combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI to prevent both invalid dependencies and business regressions.

We will protect three links in the chain:

1. **Execution:** the JUnit test containing `verify()` must be discovered and executed by the test runner.
2. **Failure reporting:** architectural violations must fail JUnit/Maven/Gradle; exceptions must not be swallowed.
3. **Policy enforcement:** CI must run the test on relevant changes and have a **required check** so merges cannot proceed when verification fails.

```mermaid
flowchart LR
    PR["Change in pull request"] --> DISCOVERY{"JUnit test executed?"}
    DISCOVERY -->|"No"| GAP1["Verification gap"]
    DISCOVERY -->|"Yes"| VERIFY["ApplicationModules.verify()"]
    VERIFY -->|"Violations found"| FAILURE{"Did JUnit actually fail?"}
    FAILURE -->|"No"| GAP2["Exception ignored"]
    FAILURE -->|"Yes"| GATE{"Is CI job a required check?"}
    GATE -->|"No"| GAP3["Can merge when job fails"]
    GATE -->|"Yes"| BLOCK["Block merge"]
    VERIFY -->|"No violations"| TESTS["Run related behavioral tests"]
```

The diagram describes the necessary conditions for architectural quality to be enforced in the workflow; it does not imply that a single required check alone guarantees all application behavior is correct.

## 2. Start with a Minimal, Easily Recognizable JUnit Test

Suppose the application has root package `com.acme.shop`, class `ShopApplication`, and submodules `catalog`, `ordering`, and `payment`.

```text
src/
├── main/java/com/acme/shop/
│   ├── ShopApplication.java
│   ├── catalog/
│   │   ├── ProductCatalog.java
│   │   └── internal/ProductJpaRepository.java
│   ├── ordering/
│   │   ├── OrderService.java
│   │   └── package-info.java
│   └── payment/PaymentFacade.java
└── test/java/com/acme/shop/
    └── ModuleArchitectureTests.java
```

Under the default detection strategy, direct subpackages of the root package are application modules. Place the architecture verification test at `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectArchitecture() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

Key points to verify:

- `@Test` comes from **JUnit Jupiter**; the class is compiled in the test source set and the test runner supports JUnit Platform.
- `ApplicationModules.of(ShopApplication.class)` builds the module model from the right application package.
- `modules.verify()` is **called directly**; on violations, the call throws an exception.
- The exception must propagate out of the test method so JUnit records **failed**.
- The name `ModuleArchitectureTests` makes it easy to recognize and fits Maven Surefire's common test naming patterns.

**Neither `@SpringBootTest` nor `@ApplicationModuleTest` is needed in this static architecture test.** `verify()` normally does not start a full Spring context or database. Those annotations and module/integration tests belong in separate behavioral tests.

## 3. Ways `verify()` Can Be Bypassed

A green build might fail to run `verify()` for many reasons:

| Bypass point | Example | Consequence |
| --- | --- | --- |
| Test not discovered | Placed in wrong source set, missing `@Test`, missing JUnit Platform | `ModuleArchitectureTests` is never executed. |
| Test disabled | `@Disabled` or a condition running only under a specific profile | JUnit reports skipped/disabled instead of running verification. |
| Test runner skipped | Maven `-DskipTests`, `-Dmaven.test.skip=true`; Gradle `-x test` | Build can succeed without running architecture checks. |
| Test excluded by filter | Running only an integration test group or excluding class names | The `verify()` test is not part of the executed set. |
| Test runs but swallows exception | `catch` and log only, or misusing `assertThrows` | JUnit can report passed despite broken architecture. |
| Build ignores failures | Gradle `ignoreFailures = true`, CI step `continue-on-error: true`, or `|| true` | Violations do not turn into the necessary job failure. |
| CI does not run on pull requests | Workflow trigger misses changes, or job `if` condition mismatches | Architectural changes go unverified before merge. |
| CI job not required | Check missing from branch protection/ruleset | Authorized users can merge even when the job fails, depending on repository policy. |

Not every bypass is intentional. Changing a plugin, test name, or workflow configuration can also silently neutralize the test. Therefore, you must **check evidence that `verify()` actually ran and fails properly when architecture is broken**.

## 4. Protecting Test Discovery

### 4.1. Maven: Invoke the Test Directly and Check Surefire Reports

In a Maven project declaring JUnit Jupiter and the Spring Modulith test dependency compatible with Spring Boot, run:

```bash
# Run only the architecture verification test class
./mvnw -B -Dtest=ModuleArchitectureTests test

# Run all tests
./mvnw -B test

# Run the Maven lifecycle up to the verify phase, including test under standard configuration
./mvnw -B verify
```

With Maven Surefire, when specifying `-Dtest=ModuleArchitectureTests`, the filter requires a matching test class; default configuration normally fails if no test matches the specification. You can explicitly set `-Dsurefire.failIfNoSpecifiedTests=true` when you want to emphasize this requirement:

```bash
./mvnw -B -Dtest=ModuleArchitectureTests \
  -Dsurefire.failIfNoSpecifiedTests=true test
```

On Windows, use `.\mvnw.cmd` instead of `./mvnw`. The multi-line example command above uses Unix shell syntax; on Windows, write it on a single line or use PowerShell line continuation.

**Important:** `./mvnw verify` is **Maven's `verify` phase**, which is different from Spring Modulith's **`ApplicationModules.verify()`** method. Maven only executes the Java method when a test or configured build step invokes it.

Inspect reports typically under `target/surefire-reports/`. Look for `ModuleArchitectureTests` and the `applicationModulesRespectArchitecture` method; verify whether the test was run, passed, failed, or skipped. In multi-module Maven projects, reports live in the `target/` directory of the module running the test.

### 4.2. Gradle: Confirm the `test` Task Uses JUnit Platform

For Java/Spring Boot projects using Gradle, the standard test runner configuration in `build.gradle.kts` is:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

Run:

```bash
# Run only the architecture test
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Run all tests
./gradlew test

# Run verification tasks configured via the Java plugin
./gradlew check
```

With Gradle, the `--tests` filter normally fails if no matching test exists in the requested task. In a multi-project build, specify the exact module, such as `:shop-app:test`, because another project's `test` task may not contain `ModuleArchitectureTests`.

Results are typically placed under `build/test-results/test/` (XML) and `build/reports/tests/test/index.html`. Check the number of tests actually executed and the `ModuleArchitectureTests` entry. If the `test` task reports `SKIPPED`, `NO-SOURCE`, or lacks the expected test, inspect configuration/source sets; do not infer anything from `BUILD SUCCESSFUL`.

### 4.3. Avoid Fragile Test Names or Execution Conditions

The filename and location in the test source set should be stable and meaningful. Avoid placing boundary verification in a class that only runs with an external database, an optional profile, or a rarely invoked test suite. Static architecture should be checked **on every run of the main test suite**.

Example configuration unsuitable when `verify()` must always run:

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Temporarily skipped to keep build green") // Do not use for a quality gate.
class ModuleArchitectureTests {

    @Test
    void architectureIsValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`@Disabled` prevents the test from running. Remove the annotation, fix the root cause of failure, and confirm JUnit reports **executed**, not **skipped**.

## 5. Making Exceptions from `verify()` Cause Build Failures

### Right Way: Let JUnit Receive the Exception

```java
@Test
void architectureIsValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

If a dependency cycle, internal package access, or `allowedDependencies` violation is detected, `verify()` throws an exception. JUnit marks the test as failed; standard test tasks return a failing outcome for CI to handle.

### Wrong Way: Catching and Swallowing the Exception

```java
@Test
void hidesArchitectureViolations() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (RuntimeException exception) {
        System.err.println(exception.getMessage());
        // Wrong: exception was swallowed; JUnit may report passed.
    }
}
```

Logging helps diagnostics, but **logging does not fail a test**. If there is any reason to catch an exception to add context, rethrow it or use JUnit's assertion failure mechanism; normally, it is best not to catch it at all.

Another mistake is writing `assertThrows` around `verify()` for the real application. `assertThrows` treats **having an exception** as the expected outcome and can turn broken architecture into a green test. Only use `assertThrows` in a **deliberately violating architectural fixture** test to verify the detection mechanism, never as a gate for application architecture.

### Wrong Way: Telling the Build to Ignore Failures

Do not configure the Gradle task running architecture checks like this:

```kotlin
tasks.test {
    ignoreFailures = true // Unsuitable if the task is a required quality gate.
}
```

Similarly, in CI avoid:

```yaml
- name: Architecture test
  run: ./mvnw -B -Dtest=ModuleArchitectureTests test
  continue-on-error: true # Do not use for a required step
```

Another risky pattern is writing `./mvnw test || true` in shell commands, causing the exit code to become success even when Maven reports an error. When the gate must be mandatory, let the test runner return its normal error code.

## 6. Running on CI and Making the Job a Required Check

Example GitHub Actions workflow running the architecture test and Maven test suite in one job:

```yaml
name: Module architecture

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Verify Spring Modulith boundaries
        run: ./mvnw -B -Dtest=ModuleArchitectureTests -Dsurefire.failIfNoSpecifiedTests=true test

      - name: Run remaining tests and Maven verification
        run: ./mvnw -B verify
```

The example assumes Maven Wrapper is executable, the project uses JDK 21, and compatible dependencies/test plugins are configured. Adjust the JDK version, actions, and commands to fit your real project. In multi-module Maven builds, target the module containing `ModuleArchitectureTests`; selecting a single test name across the entire reactor may not fit modules that do not contain that test.

**For the job to truly protect merges**, in addition to the YAML workflow you must configure the repository:

1. Enable branch protection rules or rulesets for the target branch, such as `main`.
2. Set the **check from the `architecture` job** as a required status check using its exact display name.
3. Confirm the workflow runs on `pull_request` for changes requiring verification.
4. Keep the job/check name stable, or update the required check whenever renaming.
5. Protect changes to workflows, build scripts, and test classes with appropriate reviews.

Do not assume a workflow is a required check merely because it exists in the repository. **Branch protection/ruleset policies** determine whether a check failure blocks merging.

### Consider `if` Conditions and Path Filters Carefully

A workflow that only runs when `src/main/java/ordering/**` changes can miss changes in `catalog`, `payment`, `package-info.java`, or build scripts that alter dependency rules. For simplicity and safety, run the architecture verification job on **every pull request touching the application**.

If using `paths` or `if` conditions to optimize CI, evaluate every case that could affect the module graph and ensure required checks do not get stuck. In GitHub Actions, a workflow skipped due to a path filter can even leave a required check in a pending state, blocking merges; therefore, path filtering must be carefully designed and tested in practice rather than assuming "skipping is safe".

### Separating Architecture Checks from Time-Consuming Integration Tests

`verify()` typically does not need to start a Spring context or database, so it can run **early** for fast feedback. Yet an architecture test alone is not enough. The CI job must run—or require other jobs to run—`@ApplicationModuleTest`, event testing, database testing, and integration testing according to product needs.

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["Architecture check: verify()"]
    ARCH -->|"Failed"| BLOCK["Required check blocks merge"]
    ARCH -->|"Passed"| TESTS["Module / event / DB / integration tests"]
    TESTS -->|"Failed"| BLOCK
    TESTS -->|"Passed"| READY["Eligible to merge per checks"]
```

When splitting across multiple jobs, ensure **all critical checks are required** under repository rules; do not rely on one green job to represent unexecuted tests.

## 7. How to Prove the Gate Actually Detects Violations

After initial integration or after changing build/CI configuration, verify experimentally rather than just reading configuration files.

### Controlled Negative Test

On a test branch, temporarily introduce a **clear and still-compilable** invalid dependency. For example, module `catalog` has `public interface ProductJpaRepository` in `catalog.internal`, and module `ordering` adds a constructor parameter of that type:

```java
// com/acme/shop/ordering/OrderService.java - experimental change
package com.acme.shop.ordering;

import com.acme.shop.catalog.internal.ProductJpaRepository;

public class OrderService {
    private final ProductJpaRepository repository;

    public OrderService(ProductJpaRepository repository) {
        this.repository = repository;
    }
}
```

Under default API conventions, `ProductJpaRepository` belongs to an unpublished subpackage of `catalog`. When running `ModuleArchitectureTests`, `verify()` must detect an internal access violation. If no error occurs, investigate **test discovery, module configuration, execution steps, skip flags, or exception handling** before concluding architecture is protected.

After confirming the gate turns red, **revert that exact experimental change** and re-run tests to confirm the gate turns green on valid code. Never introduce an intentional violation into the main branch or mix it into business changes.

### Collect Sufficient Evidence for Review

Three pieces of evidence should be present:

| Evidence | What it confirms |
| --- | --- |
| JUnit report containing `ModuleArchitectureTests.applicationModulesRespectArchitecture` | The test is actually discovered and run by the test runner. |
| When an invalid relationship is intentionally created, the test and build command fail | Exceptions from `verify()` are neither swallowed nor ignored. |
| A test PR is blocked by the required check when the job fails | Branch-protection CI actually enforces the verification result. |

Whenever build scripts or CI workflows change, re-check the relevant evidence. For example, renaming the test class or the `architecture` job can affect test discovery or required check names.

## 8. When CI Is Green Yet Architecture Looks Wrong: Diagnostic Workflow

Do not rush to loosen `allowedDependencies`. Distinguish whether the system **failed to detect the violation** or **detected it yet ignored the outcome**.

1. **Confirm whether the test ran:** check JUnit XML, HTML reports, passed/skipped counts, and `ModuleArchitectureTests`-specific logs.
2. **Check build flags:** are there `-DskipTests`, `-Dmaven.test.skip=true`, `-x test`, exclude filters, disabled tasks, or `@Disabled`?
3. **Check exception handling:** is there a `catch` logging only, `assertThrows`, `ignoreFailures`, `continue-on-error`, or shell `|| true`?
4. **Check model scope:** does `ApplicationModules.of(ShopApplication.class)` point to the right application class and detect the modules properly?
5. **Check the nature of the relationship:** is there a direct Java type reference recognizable by the analyzer, or only an HTTP URL, message broker, reflection, or shared database?
6. **Check workflow and policy:** did the job run for this PR, and is it listed in the target branch's required checks?

If the test did not run, fix the **execution path**. If the test ran but exceptions were ignored, fix **failure reporting**. If `verify()` ran properly and did not detect a dynamic link, **supplementary integration tests / architecture reviews** are needed, as that may fall outside static analysis.

## 9. Do Not "Fix" the Gate by Weakening Boundaries

When `verify()` reports a genuine error, the proper response is to fix the invalid relationship. For example:

- `ordering` injects `catalog.internal.ProductJpaRepository` → switch to a published `catalog.ProductCatalog` contract; `catalog` manages the repository itself.
- `ordering → payment → ordering` forms a cycle → review responsibilities and use a port or event as appropriate to eliminate one static dependency direction.
- `ordering` has `allowedDependencies = "catalog"` yet starts using `payment.PaymentFacade` → decide whether this is a valid architecturally accepted direction or if communication needs redesign.

Do not move internal repositories/entities up to the root package, publish an entire `internal` package with `@NamedInterface`, or open `allowedDependencies` unconditionally just to get a green build. Those workarounds make tests catch fewer bugs while stripping module boundaries of their meaning.

If an intentional dependency policy change is needed, update the architecture, explain the rationale in code review, and keep the required test active.

## 10. Why `@ApplicationModuleTest` and Integration Tests Are Still Needed

`verify()` answers **"do static dependency relationships comply with module boundaries?"**. It does not prove **"does the application work correctly at runtime?"**.

| Testing layer | Purpose | Examples |
| --- | --- | --- |
| `ApplicationModules.verify()` | Block dependency cycles, internal API access, and invalid dependency rules | JUnit architecture test |
| `@ApplicationModuleTest` | Test beans and logic within module scope | Module slice/integration test |
| Event testing | Confirm events are published, received, and handled per scenarios | Spring Modulith event/scenario test |
| Database testing | Confirm repositories, transactions, mappings, and rollbacks | DB integration test; Testcontainers when appropriate |
| External system testing | Confirm HTTP contracts, brokers, and integrated services | Contract/integration test |
| CI required check | Require critical checks to pass before merging | Branch protection/ruleset |

For example, after switching `OrderService` from an internal repository to a public interface, `verify()` may pass while the interface's implementation still returns wrong inventory or mishandles transactions. Additional module, database, event, and integration tests must be run accordingly.

In particular, `@ApplicationModuleTest` may need a Spring context and test infrastructure depending on configuration; thus a practical time optimization is to run the fast architecture test frequently, then execute full behavioral tests in the pipeline.

## 11. Self-Check Scenarios

Suppose the project has `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`. The `main` branch is protected by the `architecture` job.

**Scenario A.** A developer runs `./mvnw -DskipTests verify` and gets `BUILD SUCCESS`. Does this result prove `verify()` ran?

**Answer:** No. `-DskipTests` normally skips test execution, so the JUnit test containing `verify()` might not have run. You must inspect test reports and use a non-skipping command for the quality gate.

**Scenario B.** The test class has `@Disabled`. CI reports green. Is the system protected?

**Answer:** No. The test is disabled; remove `@Disabled` and verify JUnit records it as **executed**, not skipped.

**Scenario C.** Inside the test is `try { modules.verify(); } catch (RuntimeException ex) { log(ex); }`. When an error exists, can JUnit report green?

**Answer:** Yes, because the exception was swallowed. Remove the `catch` or rethrow the exception.

**Scenario D.** The CI job has `continue-on-error: true`. A violation causes the test step to fail, yet the PR can still merge. Where is the issue?

**Answer:** Pipeline configuration is allowing errors to be ignored. The mandatory verification step must fail, and the corresponding check must be configured as required in branch protection rules.

**Scenario E.** `./gradlew check` is green, yet `test` reports `NO-SOURCE`. Can you conclude the architecture is valid?

**Answer:** No. Check the right source set and Gradle project, ensure JUnit Platform discovers `ModuleArchitectureTests`, and inspect the test result report.

**Scenario F.** `verify()` runs properly and passes, yet two modules share the same database table via configured SQL. Does `verify()` guarantee there is no coupling?

**Answer:** No. Dynamic or data-layer links do not necessarily create Java type dependencies between modules. Data ownership conventions, design reviews, and integration tests are required.

**Scenario G.** The team renames the `architecture` job to `module-check`. What operational step needs checking?

**Answer:** Re-check required status checks using the actual job/check name, workflow triggers, and test execution evidence, so branch protection does not lose effect.

## 12. Checklist for Maintaining `verify()` Quality

Before considering the pipeline to protect Spring Modulith architecture, confirm:

- **JUnit discovers and runs** `ModuleArchitectureTests`, without `@Disabled`, exclusions, or skips.
- **`verify()` is called directly** on a module model with the proper scope.
- **Exceptions fail both the test and the build**; there are no error-swallowing `catch` blocks, `ignoreFailures`, or `continue-on-error` on the gate.
- **CI runs on relevant pull requests** and the job is a **required check** on the target branch.
- **A controlled test verified** that an architectural violation turns tests/CI red, and the violation was then reverted.
- **Related behavioral tests still run**: `@ApplicationModuleTest`, event, database, and integration tests.

**Takeaway:** Protecting `ApplicationModules.verify()` means protecting **execution**, **failure signals**, and **mandatory CI enforcement**. An unexecuted test or swallowed exception does not form a quality gate. When all three links work and are checked periodically, boundary-violating dependencies are caught early, while module/event/data/integration tests continue to safeguard application behavior.
