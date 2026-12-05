# Reading Output in Build Logs

> **Chapter:** Build Verification  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries of a Spring Modulith application using `ApplicationModules`, while distinguishing `@ApplicationModuleTest`, event, database, and integration test outcomes, and CI quality gates.

## 1. Objective: Reading Logs to Know What Actually Failed

A pipeline can end with `BUILD FAILURE` or `BUILD FAILED`, yet those lines **are not the root cause**. Within the same Spring Modulith project, a failure might stem from Java failing to compile, JUnit failing to discover the test, `ApplicationModules.verify()` finding an unauthorized dependency, `@ApplicationModuleTest` failing to start a context, or a database test failing to connect.

After this lesson, you will be able to:

1. Read the structure of Maven and Gradle output: phases/tasks, test class names, executed test counts, outcomes, and build status.
2. Locate the **first failing step**, avoiding diagnosing from the final `BUILD FAILED` line.
3. Recognize signs of an **architectural violation** versus compile, unit, module, event, database, and integration test errors.
4. Use Maven Surefire or Gradle Test reports to cross-check console logs, even when CI truncates output.
5. Spot **false greens** when tasks are skipped, tests go undiscovered, filters drop `ModuleArchitectureTest`, or `ApplicationModules` scan scope is wrong.
6. Write a concise diagnostic summary for pull requests and confirm an intentional violation genuinely fails the CI quality gate.

**Scenario:** A pull request modifies `orders.OrderService`. A developer reads the final `BUILD FAILURE` line and bumps a dependency version, whereas the JUnit report actually reports `orders` accessing `inventory.internal`. When classified accurately, the fix is repairing the inter-module relationship rather than changing Maven/Gradle configuration.

## 2. Tracing the Path from Code to Logs

Suppose the application has these packages:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   └── OrderService.java
└── inventory/
    ├── StockQuery.java
    └── internal/StockJpaRepository.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/OrderModuleTest.java
```

The structural test lives in the test source set:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules comply with architectural boundaries")
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With default module detection, `orders` and `inventory` are application modules directly beneath the application package. Java can compile an import of a `public` type in `inventory.internal`, yet `ApplicationModules.verify()` can treat it as a dependency crossing the published API.

```mermaid
flowchart TD
    S["Source code"] --> C["Compile production + test"]
    C --> J["Maven Surefire / Gradle Test"]
    J --> T["JUnit calls ApplicationModules.verify()"]
    T --> V{"Architectural error?"}
    V -->|"No"| P["JUnit PASS"]
    V -->|"Yes"| F["JUnit FAIL + violation details"]
    F --> B["Build command returns non-zero exit code"]
    B --> CI["CI job FAIL / required check unmet"]
    P --> R["Proceed with behavioral tests"]
```

**Distinguishing three “verifies”:** `ApplicationModules.verify()` belongs to Spring Modulith; `mvn verify` is a phase in the Maven lifecycle; `gradle check` is the verification lifecycle task of Gradle's Java plugin. Build commands only perform architectural verification when the JUnit test containing that call is executed.

## 3. A Six-Step Log Reading Process

When CI turns red, follow this order:

1. **Identify the exact command that ran.** For example, `./mvnw -B verify`, `./gradlew check`, or a command selecting a single test. Record subproject, JDK, and any skip/filter parameters.
2. **Find the first failing step.** In Maven, look for the phase/plugin name near `[ERROR]` lines; in Gradle, look for `:compileJava`, `:compileTestJava`, `:test`, or `:integrationTest` marked `FAILED`.
3. **Find the relevant test name or Java file.** Compile errors typically include source path and line number; test failures include class name, method, exception, and JUnit reports.
4. **Read the root-adjacent cause, not just the wrapper exception.** Look at `Caused by`, assertions, bean creation, database connections, or inter-module dependencies.
5. **Confirm the test actually ran.** Check test count, skipped count, XML/HTML reports, and specifically `ModuleArchitectureTest`; if zero tests ran, architecture is not proven valid.
6. **Reproduce selectively, then re-run the full gate.** Run the failing test alone for fast feedback, fix the right layer, and finally re-run the required CI command.

| Evidence to Look For | Question to Answer |
| --- | --- |
| Build command + flags | Are `-DskipTests`, `-x test`, tag filters, `-pl`, or subproject restrictions present? |
| Plugin/Gradle task | Did failure occur at compile, test compile, test runtime, or integration? |
| Test class + method | Was the failure from `ModuleArchitectureTest`, `OrderModuleTest`, or another test? |
| Root cause + dependency path | If a Modulith violation: which source module, target module, and reference type failed? |
| Tests run/failures/errors/skipped | Did tests actually execute, or were there 0 tests or skipped tests? |
| CI job status | Did a non-zero exit code make the job/required check FAIL? |

## 4. Reading Maven Output by Phase and Plugin

Maven typically proceeds through phases such as `compile`, `test-compile`, `test`, and `verify`. Actual execution depends on declared plugins: **Surefire** typically runs `*Test` tests in the `test` phase, whereas **Failsafe** runs integration tests in appropriate phases only if configured by the project.

### 4.1. Maven Log When the Architectural Test PASSES

**Illustrative, condensed** output example (plugin names/versions and formatting may vary):

```text
[INFO] --- maven-compiler-plugin:...:compile (...) @ shop-app ---
[INFO] --- maven-compiler-plugin:...:testCompile (...) @ shop-app ---
[INFO] --- maven-surefire-plugin:...:test (...) @ shop-app ---
[INFO] Running com.example.shop.ModuleArchitectureTest
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
[INFO] Results:
[INFO] Tests run: 12, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
```

How to read it:

- The `compiler` plugin processed main code and test code.
- Surefire ran `ModuleArchitectureTest`; this detail carries more value than `BUILD SUCCESS` alone.
- `Tests run: 1` is the count for the architectural class in the example; `Tests run: 12` is the total suite for the build module under inspection.
- These counts are **illustrative values**, not Spring Modulith defaults.

If the log shows only `BUILD SUCCESS` without `ModuleArchitectureTest`, look inside Surefire reports or verify test discovery before drawing conclusions.

### 4.2. Maven Log When `verify()` Reports a Violation

```text
[INFO] --- maven-surefire-plugin:...:test (...) @ shop-app ---
[INFO] Running com.example.shop.ModuleArchitectureTest
[ERROR] Tests run: 1, Failures: 0, Errors: 1, Skipped: 0
[ERROR] com.example.shop.ModuleArchitectureTest.verifiesBoundaries
[ERROR]   [architectural violation: orders depends on inventory.internal]
[ERROR] There are test failures.
[ERROR] Please refer to target/surefire-reports for the individual test results.
[INFO] BUILD FAILURE
```

This is a **scenario illustration pattern**, not the verbatim exception of a specific Spring Modulith version. When reading real logs, look for **source module**, **target module**, and the class or method causing the unauthorized dependency. A structural violation may show up as `Errors: 1` instead of `Failures: 1` because `verify()` throws an exception; both fail the test.

In this case, do not change Maven Surefire because it **did its job**. Fix the `orders → inventory.internal` dependency, or revisit policy if the design was intentionally changed.

### 4.3. `BUILD FAILURE` Appears for Multiple Causes

| Maven Line/Context | Likely Error Category |
| --- | --- |
| `maven-compiler-plugin:compile` + `cannot find symbol` | Production code fails to compile |
| `maven-compiler-plugin:testCompile` + import error | Test code or test dependencies fail to compile |
| `maven-surefire-plugin:test` + `ModuleArchitectureTest` | Potentially an architectural violation; read the actual exception |
| `maven-surefire-plugin:test` + `OrderPolicyTest` | Potentially a business assertion failure |
| `maven-surefire-plugin:test` + `OrderModuleTest` | Potentially a Spring context/bean, event, or module business error |
| `maven-failsafe-plugin` (when configured) + `OrderDatabaseIT` | Integration/database or environment failure |
| Dependency resolution/plugin download before compile | Maven repository, network, authentication, or dependency declaration |

A multi-module Maven reactor prints a `Reactor Summary` and one or more submodules marked `FAILURE`. Identify the **failing submodule** before opening report files. Spring Modulith application modules (by package) and Maven submodules (by `pom.xml`) are **not synonymous**.

## 5. Reading Gradle Output by Task and Test Report

Gradle displays tasks such as `:compileJava`, `:compileTestJava`, `:test`, and `:check`. In multi-subproject builds, task paths may look like `:shop-app:test`. A `test` task running JUnit Jupiter requires `useJUnitPlatform()` and appropriate runtime dependencies.

### 5.1. Gradle Log When the Architectural Test FAILS

**Condensed, illustrative** example:

```text
> Task :compileJava
> Task :compileTestJava
> Task :test

ModuleArchitectureTest > verifiesBoundaries() FAILED
    [architectural violation: orders references inventory.internal]

> Task :test FAILED
12 tests completed, 1 failed
See the report at: build/reports/tests/test/index.html

FAILURE: Build failed with an exception.
Execution failed for task ':test'.
BUILD FAILED
```

From this pattern, you can conclude `compileJava` and `compileTestJava` passed, the error surfaced in the `test` task, and the specific JUnit method is `verifiesBoundaries()`. `Execution failed for task ':test'` is not a standalone root cause; read the test error above it and the detailed test report.

### 5.2. Task Statuses Easily Misinterpreted

| Gradle Output | Meaning to Verify | Does It Prove `verify()` Just Ran? |
| --- | --- | --- |
| `> Task :test` | Task executed during this build | Not enough on its own; inspect reports and specific tests |
| `> Task :test UP-TO-DATE` | Gradle reused results because inputs/outputs did not change | No fresh execution in this run; inspect prior results or verify when needed |
| `> Task :test FROM-CACHE` | Results restored from the build cache | No fresh execution; caching can be valid yet does not replace initial discovery proof |
| `> Task :test NO-SOURCE` | Task had no input test classes | No; must inspect source sets and selected project |
| `> Task :test SKIPPED` | Task did not run due to conditions or configuration | No; check `onlyIf`, `enabled`, flags, and task selection |
| `> Task :test FAILED` | Test task failed | Must inspect test name and exception to classify |

When you suspect caching hides changes, run `./gradlew test --rerun-tasks` **for diagnostic purposes**. You do not need to disable caching in every CI job if caches and task inputs are managed properly. What matters is having proof that the test was previously discovered and that any new violation turns the build outcome to FAIL.

### 5.3. Do Not Infer from Total Test Counts

`12 tests completed, 0 failed` shows a test set completed, yet **does not guarantee** that set included `ModuleArchitectureTest`. If the build applies tag filters, `--tests`, or targets the wrong subproject, the structural test may be absent from that set. Open the report to verify **class and method names**.

## 6. Distinguishing Three Failure Layers from Logs

In a Spring Modulith system, there are three primary diagnostic layers:

```mermaid
flowchart TD
    E["Build FAILED"] --> P{"Where is the first error?"}
    P -->|"compile / testCompile"| C["Compile failure: Java/type/classpath"]
    P -->|"test / integrationTest"| T{"Which test failed?"}
    T -->|"ModuleArchitectureTest"| A["Read ApplicationModules.verify() violation"]
    T -->|"@ApplicationModuleTest"| M["Read Spring context / bean / assertion"]
    T -->|"event, DB, API test"| I["Read assertion / transaction / external system"]
    P -->|"plugin/dependency/setup"| O["Build infrastructure / environment failure"]
```

### 6.1. Compile Failure

Example:

```text
.../orders/OrderService.java:42: error: cannot find symbol
    stockQuery.available(sku);
              ^
  symbol: method available(String)
```

The compiler cannot find a method with a matching signature. If the build stops at `compile`, `ApplicationModules.verify()` **has not run**, so there is no evidence regarding architecture yet. Fix the Java error and re-run the structural check; another architectural error might surface in the next step.

### 6.2. Architectural Verification Failure

For example, a `public` class in `inventory.internal` is imported from `orders`: the Java compiler may accept it, yet `ApplicationModules.verify()` can report crossing the default module boundary. Or Java-valid dependencies create an `orders → payments → orders` cycle, or violate `@ApplicationModule(allowedDependencies = ...)`.

Extract **three pieces**: source module, target module, and violated rule. Never assume every `ModuleArchitectureTest` FAIL means a bad dependency; if the error is `NoClassDefFoundError`, classpath or test setup may be the culprit.

### 6.3. Behavioral/Integration Failure

Example:

```text
OrderModuleTest > bootsModule() FAILED
  [Spring context failed to start due to missing bean]

OrderEventTest > publishesOrderPlaced() FAILED
  [assertion: event payload did not match expectations]

OrderDatabaseIT > persistsOrder() FAILED
  [database connection / transaction / constraint error]
```

Bracketed lines are **illustrative scenario descriptions**, not verbatim framework logs. `@ApplicationModuleTest` uses a Spring test context to check module/runtime behavior; event tests and database integration tests evaluate runtime execution. They can FAIL even when `ApplicationModules.verify()` PASSES, because valid architecture does not guarantee business logic or infrastructure works properly.

## 7. Reading Stack Traces: Wrappers, Causes, and Origin

An exception can be wrapped across multiple layers:

```text
Test failed
  Framework / runner exception
    Caused by: underlying error
      at ...Class.method(...:line)
```

Do not immediately pick a line like `at org.junit...` or `at org.gradle...` as the place to fix; the runner is only reporting the error. Instead:

1. Find the first test marked FAIL and the exception type.
2. Inspect relevant `Caused by:` entries, especially near the root cause and readable messages.
3. If the message states a module dependency, identify source/target and the specific class.
4. If it is a Spring context error, locate the closest failing bean or configuration.
5. If it is a database error, identify the connection, migration, transaction, or violated constraint.
6. If the stack trace contains only framework classes, cross-reference test/production files in application-package frames and the full XML report.

A **good reading order** is: test name → exception message → cause chain → application frames → related configuration. Simply grabbing the last `Caused by` is not always enough: combine error type, message, and test context.

## 8. Inspecting Test Reports Instead of Truncated Console Output

### 8.1. Maven Surefire

Common location:

```text
target/surefire-reports/
├── TEST-com.example.shop.ModuleArchitectureTest.xml
└── com.example.shop.ModuleArchitectureTest.txt
```

In a multi-submodule Maven project, the path may live at `shop-app/target/surefire-reports/`. Surefire/Failsafe configuration can change report locations, so check the corresponding plugin settings.

### 8.2. Gradle Test

```text
build/test-results/test/
└── TEST-com.example.shop.ModuleArchitectureTest.xml

build/reports/tests/test/
└── index.html
```

In multi-project builds or when using an `architectureTest` task, paths usually include the corresponding subproject/task name. The Gradle HTML report lets you browse by package, class, and method; XML is useful for CI system collection.

### 8.3. Understanding Fields in a JUnit XML Report

**Illustrative** structure example:

```xml
<testsuite name="com.example.shop.ModuleArchitectureTest"
           tests="1" failures="0" errors="1" skipped="0">
  <testcase name="verifiesBoundaries"
            classname="com.example.shop.ModuleArchitectureTest">
    <error message="Module dependency violation">
      ...stack trace and details...
    </error>
  </testcase>
</testsuite>
```

`tests` is the count of recorded test cases; `failures` and `errors` describe unsuccessful tests; `skipped` indicates skipped count. For `ModuleArchitectureTest`, verify the test case exists **and was executed**. `tests=0` or only `skipped` entries do not prove module boundaries were checked.

Note: XML formatting, `failure`/`error` classification, and extra attributes depend on the runner/plugin. Read the exception content rather than guessing an architectural error solely from `errors=1`.

## 9. Commands to Reproduce and Increase Log Verbosity

### 9.1. Short Commands to Reproduce the Architectural Test

Maven:

```bash
# Run only the structural test when the project has Maven Wrapper.
./mvnw -Dtest=ModuleArchitectureTest test

# Run the full build quality gate.
./mvnw -B verify
```

Gradle:

```bash
# Run only the test by full name.
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'

# Run the general verification lifecycle.
./gradlew check
```

In projects with multiple Maven modules, `-Dtest=ModuleArchitectureTest` can hit submodules lacking that test and report no match. In that case, select the right submodule/reactor and check Surefire configuration rather than blanket-ignoring missing tests. With Gradle multi-project builds, target `:shop-app:test` instead of root `test`.

### 9.2. When Deeper Stack Traces or Build Details Are Needed

```bash
# Maven: display stack trace of build/plugin error.
./mvnw -e test

# Maven: detailed debug log; use only when needed due to verbose output.
./mvnw -X test

# Gradle: view stack trace when a task fails.
./gradlew test --stacktrace

# Gradle: additional detail on tasks and test execution.
./gradlew test --info
```

Maven's `-e`/`-X` and Gradle's `--stacktrace`/`--info` primarily help track down configuration, resolution, classpath, or task execution issues. For architectural violations already detailed in reports, **do not enable debug logging on every CI run**. Debug output can be huge and expose configuration details; manage secrets, masking, and log access carefully.

### 9.3. Filtering Logs Locally for Fast Inspection

On Unix-like environments:

```bash
# Illustrative search for key markers in a saved log file.
grep -nE 'ModuleArchitectureTest|Tests run:|FAILED|BUILD FAILURE|Caused by:' build.log
```

With PowerShell:

```powershell
Select-String -Path .\build.log -Pattern 'ModuleArchitectureTest','Tests run:','FAILED','BUILD FAILURE','Caused by:'
```

This is only a way to **locate** sections to inspect. Do not draw conclusions from a single context-free matched line: inspect surrounding log output, module/task names, and corresponding reports.

## 10. When Logs Report Success Without Sufficient Evidence

Situations that turn CI green without proving quality:

| Symptom | Why Is It Suspicious? | How to Verify |
| --- | --- | --- |
| Maven `BUILD SUCCESS` without `ModuleArchitectureTest` | Surefire may not have discovered the test, or it was skipped | Run `-Dtest=ModuleArchitectureTest` alone; inspect Surefire report |
| `Tests run: 0` | Zero tests ran within that scope | Check source set, naming, engine, and fail-on-zero configuration |
| `Skipped: 1` for the structural test | Test may have `@Disabled` or test conditions | Search for annotations, JUnit tags, and environment conditions |
| Gradle `NO-SOURCE` | Task had no input test classes | Check build project, source sets, and test compilation |
| Gradle `UP-TO-DATE` or `FROM-CACHE` | No new execution occurred in this run | Check reports/cached results; try rerunning while diagnosing |
| Maven uses `-DskipTests` or `-Dmaven.test.skip=true` | Tests excluded from lifecycle | Remove skip flags in required jobs |
| Gradle uses `-x test` | Test task excluded from task graph | Ensure `check` executes required tests |
| CI has `continue-on-error: true` or shell swallows errors | Test step FAILS yet job may not reflect error | Remove error-swallowing config; verify exit code and job status |
| Maven `testFailureIgnore`, Gradle `ignoreFailures` | Tests fail yet build is allowed to continue | Keep these options off in mandatory gates |
| `verify()` PASSES despite intentional dependency on `inventory.internal` | Scan scope/policy may not match expectations | Check `ApplicationModules.of(...)`, module detection, and APIs/named interfaces |
| Running only a subproject without the structural test | Green job does not cover the application to verify | Select the right Maven module/Gradle task and check the right reports |
| `mvn verify` succeeds without DB integration tests | Failsafe/integration plugin is not configured | Inspect separate integration test reports and lifecycle |

**Principle:** `BUILD SUCCESS` only proves that **what the build actually ran** succeeded. It does not prove that anything skipped, undiscovered, or out of scope succeeded.

## 11. CI: Archiving Evidence and Putting Useful Details into Pull Requests

### 11.1. Minimal Maven Workflow

GitHub Actions example for a project with Maven Wrapper and Java 21 (adapt to your project):

```yaml
name: Modulith build verification

on:
  pull_request:

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run structural and behavioral tests
        run: ./mvnw -B verify

      - name: Keep Surefire reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

`if: always()` preserves reports even when the test step errors, yet **must never be used** to hide a failed `mvn verify` step. If module tests or event/DB/integration tests live outside the invoked Maven lifecycle, add steps or jobs to run them.

### 11.2. Equivalent Steps for Gradle

```yaml
- name: Run structural and behavioral tests
  run: ./gradlew --no-daemon check

- name: Keep Gradle test results
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: gradle-test-results
    path: '**/build/test-results/**'
    if-no-files-found: warn
```

Gradle `check` in the standard Java plugin depends on `test`, yet custom `integrationTest` or `architectureTest` tasks only run if wired by dependency or called directly. Inspect actual task logs and reports instead of inferring from the name `check`.

### 11.3. What Makes a Good Diagnostic Comment?

When CI FAILS due to Spring Modulith, a summary for the pull request should include:

- **Command/job:** CI command, JDK, failing project/subproject.
- **Test:** `ModuleArchitectureTest.verifiesBoundaries()`.
- **Evidence:** test report path and a concise excerpt of the invalid dependency message.
- **Cause:** which internal detail/target module the source module used, or whether a cycle/`allowedDependencies` breach occurred.
- **Remediation:** replace the dependency with a valid module API or discuss a justified policy update.
- **Verification:** re-run structural test and full suite; record PASS.

Do not paste entire log files if they are huge or contain credentials, tokens, URLs with sensitive parameters, or customer data. A minimal excerpt plus a link to access-controlled artifacts is usually much more helpful.

To block merging, configure the job running the architectural test as a **required status check** in branch protection/rulesets. A clean report does not replace propagating a FAIL exit code from JUnit through Maven/Gradle to CI.

## 12. Practice: Reading Four Output Snippets and Naming the Action

### Scenario A — Java Compiler Fails

```text
> Task :compileJava FAILED
.../orders/OrderService.java:42: error: cannot find symbol
BUILD FAILED
```

**Diagnosis:** compile failure; `ApplicationModules.verify()` did not run in this execution. Action: fix Java import/signature/type, re-run compilation, and only then evaluate the structural test.

### Scenario B — Structural Test Finds an Invalid Dependency

```text
> Task :compileJava
> Task :test
ModuleArchitectureTest > verifiesBoundaries() FAILED
  [orders uses inventory.internal.StockJpaRepository]
> Task :test FAILED
BUILD FAILED
```

**Diagnosis:** build passed compilation, the JUnit architectural test ran and reported a dependency crossing the module API. Fix `orders` to use `inventory.StockQuery` or an appropriate published API contract; **do not disable the test**.

### Scenario C — Module Test Fails Spring Context

```text
[INFO] Running com.example.shop.orders.OrderModuleTest
[ERROR] OrderModuleTest > bootsModule()
  [Spring context: missing a required bean]
[INFO] BUILD FAILURE
```

**Diagnosis:** module/runtime test failure; no basis to say `ApplicationModules.verify()` found a violation. Check bean dependencies, test configuration, `@ApplicationModuleTest` scope, and test-only stubs; after fixing, still run the structural test.

### Scenario D — Test Task Has No Source

```text
> Task :shop-app:test NO-SOURCE
> Task :shop-app:check
BUILD SUCCESSFUL
```

**Diagnosis:** the test task had no test sources to run. `BUILD SUCCESSFUL` is **not proof** that `ModuleArchitectureTest` ran. Check the selected project, `src/test/java`, test compilation, JUnit Platform, and reports.

## 13. Hands-On Exercise: Reproducing FAIL, Reading Logs, and Confirming PASS

**Context:** application `com.example.shop.ShopApplication` has two modules `orders` and `inventory`, plus `ModuleArchitectureTest` from section 2. Use **Maven or Gradle** matching your project's build tool.

### Part A — Establish a Baseline with Evidence

1. Configure JUnit Jupiter and Spring Modulith test dependencies compatible with your project's Spring Boot version.
2. With Maven, ensure Surefire discovers `*Test` classes; with Gradle, ensure the `test` task calls `useJUnitPlatform()`.
3. Run `./mvnw -B verify` or `./gradlew check`.
4. Locate `ModuleArchitectureTest` in reports; record executed tests, failures, errors, skipped count, and executing task/plugin.
5. Note which behavioral tests (`@ApplicationModuleTest`, event, database, integration) actually ran and which groups have separate tasks/plugins.

### Part B — Contrast Compile PASS with Architectural Test FAIL

1. Place a `public` type in `com.example.shop.inventory.internal`.
2. Have `orders` reference that type directly while keeping the code valid under Java visibility rules.
3. Run compilation alone: `./mvnw compile` or `./gradlew compileJava`; confirm PASS.
4. Run `ModuleArchitectureTest` alone; confirm JUnit FAILS with module dependency details.
5. Locate the plugin/task and root cause in console logs; open Surefire/Gradle test reports to cross-check.
6. Push the error to a test PR branch and confirm the CI job/required check FAILS; do not merge violating code.

### Part C — Fix and Prove Gate Recovery

1. Remove the dependency on `inventory.internal`; replace it with a valid `com.example.shop.inventory.StockQuery` contract.
2. Re-run the structural test; confirm PASS and verify the report shows the test executed.
3. Run the full suite; confirm related unit, module, event, and database/integration tests remain PASSING.
4. Verify the CI job and required check achieve success status.
5. Save a brief summary of root cause and fix as a diagnostic template for future PRs.

### Acceptance Criteria

- [ ] Can identify **command**, **phase/task**, **test class**, and **first cause** from logs.
- [ ] Distinguish compile/testCompile failures from architectural violations in JUnit.
- [ ] Read executed, failed, error, and skipped test counts from reports rather than just reading `BUILD SUCCESS`.
- [ ] Confirm `ModuleArchitectureTest` is discovered and `ApplicationModules` covers protected modules.
- [ ] Reproduce a case where compile PASSES yet architectural verification FAILS.
- [ ] Distinguish `@ApplicationModuleTest`, event, and database/integration errors from static violations.
- [ ] CI preserves test FAIL status and the required check blocks merging.
- [ ] After fixing architecture, the structural test and mandatory behavioral tests PASS.

## 14. Self-Assessment Questions

1. Why is `BUILD FAILURE` at the end of a log insufficient to know the failure came from Spring Modulith?
2. In Maven, what does `Tests run: 1, Failures: 0, Errors: 1` tell you, and what additional data do you need to read?
3. In Gradle, how does `> Task :test UP-TO-DATE` differ from `> Task :test NO-SOURCE`?
4. Why might a passing `ModuleArchitectureTest` still fail to prove that both `orders` and `inventory` were scanned properly?
5. When `@ApplicationModuleTest` FAILS because a bean fails to initialize, can you conclude that `allowedDependencies` was violated?
6. Why does running `mvn verify` not automatically guarantee that Maven Failsafe executed integration tests?
7. When expanding log output, what is the difference in purpose among `mvn -e`, `mvn -X`, `gradle --stacktrace`, and `gradle --info`?
8. Does a pull request with clean-looking logs meet quality gate requirements if CI ignores a FAIL exit code?
9. How would you write a diagnostic summary so the fixer knows the source module, target module, broken rule, and reproduction command?

**Takeaway:** Reading build output properly means finding **the first failing step, executed tests, root cause, and report evidence**. With Spring Modulith, distinguish `ApplicationModules.verify()` dependency errors from compile errors, `@ApplicationModuleTest` failures, and integration failures. Logs only safeguard architecture when the test actually runs, failures propagate to CI, and required checks reflect true results.
