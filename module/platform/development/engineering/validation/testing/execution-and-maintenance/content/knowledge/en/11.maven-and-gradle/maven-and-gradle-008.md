# Handling Skipped Tests, Undiscovered Tests, and Wrong-Module Execution

A Maven or Gradle command can finish successfully without running the tests the team expected. Tests may have been skipped by a configuration flag, excluded by a filter, misnamed relative to discovery rules, missing a test engine, or the build tool may have executed in a different module. These situations must be distinguished because each requires a different fix: removing skip flags, correcting discovery/filters, adding runtime dependencies, or selecting the right module.

In test operations, **build success does not equal test execution**. You must verify the right module, the right task/goal, the right discovered test set, and corresponding execution results. This article guides diagnosis of skipped tests, undiscovered tests, and wrong-module runs in Maven and Gradle, and recommends CI/CD guards to catch zero-test runs early.

## 1. Distinguishing Easily Confused States

Before changing configuration, determine exactly what happened. "Tests did not run" can describe several distinct states:

| State | Meaning | Common Evidence |
|---|---|---|
| Tests not compiled | Test sources failed to produce class outputs or compile task did not run. | Compiler errors, missing class outputs, `compileTestJava`/`test-compile` incomplete. |
| Tests not discovered | Classes may be compiled, yet build tool or engine selected no tests. | Zero tests, `No tests found`, empty reports, or missing test descriptors. |
| Tests skipped/disabled | Tests were discovered but not executed due to annotations, assumptions, conditions, or filters. | Reports show skipped/aborted or disable reasons. |
| Test task skipped | Build tool bypassed the test task due to skip flags, task exclusions, or task predicates. | Maven logs report skipped; Gradle task shows `SKIPPED` or is absent from executed graph. |
| Task has no test source | Task exists but finds no matching test classes/resources in the source set. | Gradle `NO-SOURCE` or report shows zero tests. |
| Task up-to-date/from-cache | Gradle reused valid outputs rather than re-running the task in this build. | `UP-TO-DATE` or `FROM-CACHE`. |
| Wrong module executed | Build tool ran tasks in a different project/module than where target tests live. | Logs show a different project path, zero test count, or reports live in another module. |
| Tests executed and failed | Test methods ran, yet setup, assertions, or teardown failed. | Reports contain failed tests with exceptions or failure details. |

In particular, Gradle's `SKIPPED`, `NO-SOURCE`, and `UP-TO-DATE` are task-level outcomes, whereas a skipped test method in JUnit is a test-level status. Do not collapse them into one cause.

## 2. General Diagnostic Workflow

Work from build scope down to test results so you do not edit the wrong layer:

1. **Confirm module/project:** does the working directory, POM, or Gradle project selected actually contain the tests?
2. **Confirm task/goal:** did the command invoke `test`, `verify`, `check`, or only a compile task?
3. **Check skip flags and profiles:** are any properties, profiles, task exclusions, or conditions preventing execution?
4. **Check test sources and outputs:** are files in the right source set and compiled?
5. **Check discovery:** do naming conventions, includes/excludes, selectors, tag filters, and engines select the tests?
6. **Check runtime dependencies:** are the test API and corresponding engine/provider on the runtime classpath?
7. **Read reports:** which tests were discovered, how many ran, how many were skipped/failed, and which module owns the report?
8. **Run a single test:** use a narrow selector to confirm discovery/execution before re-running the entire suite.

Do not start by wiping caches or mass-renaming classes. Gather evidence showing which stage stopped the tests first.

## 3. Maven: Common Ways Tests Get Skipped

Maven has several properties and plugin configurations that bypass tests. Two common properties have different effects:

| Setting | Typical Impact | Are Test Sources Compiled? |
|---|---|---|
| `-DskipTests` | Skips Surefire test execution; typically still compiles tests. | Yes, unless another setting blocks compilation. |
| `-Dmaven.test.skip=true` | Skips both test compilation and test execution in plugins supporting this property. | No. |
| `-DskipITs` | Skips integration tests managed by Maven Failsafe. | Test compilation still depends on separate configuration. |
| `<skipTests>true</skipTests>` | Configures Surefire/Failsafe to skip executing corresponding tests. | Typically still compiles tests. |
| `<skip>true</skip>` in plugin config | Can skip the goal/plugin depending on plugin and configuration scope. | Depends on plugin. |

Examples:

```bash
# Run unit tests normally
mvn test

# Skip test execution while usually still compiling test sources
mvn test -DskipTests

# Skip both test compilation and test execution
mvn test -Dmaven.test.skip=true

# Run integration tests via Failsafe in the verify lifecycle
mvn verify -DskipITs=false
```

The `skipTests` property can be declared in a POM or profile and evaluate differently locally versus in CI. When a command unexpectedly skips tests, search parent POMs, module POMs, active profiles, and pipeline parameters. Do not inspect only the visible command line; properties may arrive via environment variables or CI settings.

`maven.test.skip` has broader impact than `skipTests`: it can prevent test sources from compiling at all. When diagnosing discovery failures, first verify whether `target/test-classes` was generated by the current build.

## 4. Maven: Surefire and Failsafe Have Separate Scopes

Maven commonly uses two plugins for two test groups:

- **Surefire** runs unit tests in the `test` phase.
- **Failsafe** runs integration tests via `integration-test` and `verify` goals.

Some settings skip only one group. For example, `-DskipTests` commonly affects both Surefire and Failsafe if both honor it; `-DskipITs` specifically targets Failsafe. Inspect actual plugin configuration rather than assuming every property behaves identically.

`mvn test` does not guarantee integration tests run if Failsafe is bound only to `integration-test`/`verify` phases. With standard Failsafe setup, use:

```bash
mvn verify
```

If unit tests run while integration tests are missing, check whether Failsafe executions are declared/bound, whether the command reaches `verify`, whether `skipITs` is enabled, and whether classes match Failsafe naming patterns.

If integration tests appear in reports as skipped, check `skipTests`, `skipITs`, profiles, and test-level conditions. Do not turn an integration test into a unit test just to make it appear under `mvn test` if it inherently requires an integration environment.

## 5. Maven: Checking Test Naming and Includes/Excludes

Surefire and Failsafe use distinct class-selection rules. Common Surefire defaults include:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

Failsafe typically looks for names such as:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

These patterns can vary by plugin version and POM configuration. If a class is named `OrderValidationSpec` while Surefire uses default patterns, it may not be selected despite compiling cleanly.

Specify a class directly using plugin properties:

```bash
# Run one class via Surefire
mvn test -Dtest=OrderServiceTest

# Run one method if the Surefire/provider version supports this pattern
mvn test -Dtest=OrderServiceTest#rejectsOrderWhenCartIsEmpty

# Run an integration test class via Failsafe
mvn verify -Dit.test=OrderServiceIT
```

If targeting the class directly works yet `mvn test` misses it, the culprit is likely naming patterns or plugin includes/excludes. Check both `<includes>` and `<excludes>` in the parent POM, module POM, and profiles. An inherited exclude can silently drop an entire module's tests.

Do not mass-rename tests the moment you see zero tests. First use `-Dtest=...` or `-Dit.test=...` to verify the plugin can select the class; then decide whether to fix naming conventions or plugin configuration.

## 6. Maven: Profiles Can Alter Test Behavior

Maven profiles can change dependencies, plugins, includes/excludes, skip properties, or environments. A CI profile might inadvertently disable tests; a local profile might enable a different engine or configuration.

Inspect active profiles:

```bash
mvn help:active-profiles
mvn help:effective-pom
```

`effective-pom` shows resolved plugin configuration after parent POM inheritance and profile activation. Check:

- `skipTests`, `maven.test.skip`, `skipITs`.
- Surefire/Failsafe `<includes>` and `<excludes>`.
- `maven-surefire-plugin` and `maven-failsafe-plugin` executions.
- Providers/dependencies and plugin versions.
- Profiles activated by properties, JDK, OS, or environment.

For instance, if a POM has a `fast-build` profile setting `skipTests=true`, running `mvn test -Pfast-build` can succeed without executing tests. Confirm whether CI activates profiles via `-P`, environment variables, or wrapper settings.

## 7. Maven: Running the Wrong Module in a Reactor

In a multi-module project, the root POM may be purely an aggregator with `packaging` set to `pom`. Actual tests reside in one or more child modules. Running Maven at the root orchestrates the reactor; it does not mean every module contains tests.

Example layout:

```text
platform/
  pom.xml
  common/
    pom.xml
    src/test/java/...
  orders-service/
    pom.xml
    src/test/java/...
  web-adapter/
    pom.xml
```

If tests reside in `orders-service`, select the module using:

```bash
# Build only the module by relative reactor path
mvn -pl orders-service test

# Select by artifactId to avoid folder-name ambiguity
mvn -pl :orders-service test

# Build required upstream dependency modules before the selected module
mvn -pl :orders-service -am test
```

`-pl` selects projects in the reactor; `-am` adds upstream projects that the selected module depends on. Running from a non-root directory can make Maven resolve a different POM than expected. Use `-f path/to/pom.xml` to specify the POM explicitly when needed.

When investigating, verify Maven logs list the intended module, `artifactId`, and POM path. Inspect `target/surefire-reports` or `target/failsafe-reports` inside the module containing the tests rather than looking only at the root.

## 8. Maven: Distinguishing Skips, Zero Tests, and Masked Failures

Several settings make builds look successful even when tests did not run or failed:

- `skipTests=true`: tests are skipped per plugin configuration.
- `maven.test.skip=true`: both test compilation and execution may be skipped.
- `failIfNoTests`: when enabled, plugins can fail the build if no matching tests exist.
- `testFailureIgnore=true`: plugins let the build continue despite test failures; this is not test skipping.
- Profiles or includes/excludes can reduce test count to zero.

If the organization requires certain modules to have tests, configure `failIfNoTests` appropriately in Surefire/Failsafe. However, avoid enabling it mechanically on aggregators or modules legitimately lacking tests; apply the guard on the right modules and test types.

Never use `testFailureIgnore` to address skipping issues. That property changes how the build reacts to test failures; it does not restore test discovery or execution. Reports must still be inspected and failures handled per project gates.

## 9. Gradle: Common Ways the `test` Task Fails to Run

In Gradle, the `test` task may not execute if excluded from the invocation, disabled, failing an `onlyIf` predicate, lacking test sources/outputs, or evaluated as up-to-date.

| Configuration/Situation | Impact |
|---|---|
| `-x test` or `--exclude-task test` | Excludes the `test` task from the executed task graph. |
| `tasks.test { enabled = false }` | Disables the `test` task. |
| `onlyIf { ... }` returns false | Task is skipped due to predicate. |
| `exclude(...)` or non-matching filter | Some or all tests are excluded from scope. |
| Missing `useJUnitPlatform()` with Jupiter | Jupiter tests may not be discovered by the configured runner. |
| Missing runtime engine | Test sources compile, yet the engine cannot run corresponding tests. |
| Wrong source set or missing class outputs | Task finds no valid test sources. |
| Task `UP-TO-DATE`/`FROM-CACHE` | Gradle reuses prior results; task does not necessarily re-execute in this invocation. |

Commands that accidentally omit tests:

```bash
# Run build while excluding the test task from invocation
./gradlew build -x test

# Compile tests only, without executing tests
./gradlew compileTestJava

# Run the test task
./gradlew test
```

`compileTestJava` is not equivalent to `test`. If the goal is to verify tests actually ran, invoke `test` or the task matching the target source set/module.

## 10. Gradle: Inspecting Task Configuration, `onlyIf`, and `enabled`

Search task configurations in `build.gradle`, `build.gradle.kts`, convention plugins, and applied scripts. A task may be disabled in a different file than the module build file you are viewing.

Example conditional configuration:

```kotlin
tasks.test {
    onlyIf("tests are enabled for this pipeline") {
        providers.gradleProperty("runTests").orNull != "false"
    }
}
```

If the pipeline passes `-PrunTests=false`, the predicate skips the task. Inspect actual property values and sources: command lines, `gradle.properties`, CI variables, or init scripts.

Look for declarations such as:

```kotlin
tasks.test {
    enabled = false
}

tasks.withType<Test>().configureEach {
    onlyIf { someCondition }
}
```

These are configuration examples, not recommendations to disable tests. Because convention plugins apply across many modules, checking only a module's `build.gradle` is sometimes insufficient.

Diagnostic commands:

```bash
# Preview which tasks will enter the invocation
./gradlew test --dry-run

# Print more detail on tasks and test execution
./gradlew test --info

# List tasks across the project, including hidden ones
./gradlew tasks --all
```

`--dry-run` only displays the planned task graph; it does not verify test discovery. `--info` exposes task and test runner details; avoid enabling debug logging in environments where secrets or sensitive data could print.

## 11. Gradle: Includes, Excludes, Filters, and Tags

Gradle can filter tests at both the task layer and the JUnit Platform layer. Check both:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("manual")
    }

    filter {
        includeTestsMatching("com.example.orders.*")
        excludeTestsMatching("com.example.orders.legacy.*")
    }
}
```

In this example, tests must both match the Gradle package pattern and satisfy JUnit Platform tag filters. If no tests satisfy all criteria, reports may show zero tests or the task may report no matching tests depending on configuration and version.

Run a specific class with:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
```

If a class runs when filters are removed yet disappears during CI runs, compare `includeTestsMatching`, `excludeTestsMatching`, tags, engine filters, and `--tests` flags. Watch for filters in convention plugins or shared scripts applied across multiple tasks.

With Gradle `TestFilter`, you can configure failure when a specified pattern matches no tests if supported by your Gradle version. This guard is useful when CI passes an explicit test pattern and needs to catch typos rather than silently running zero tests.

## 12. Gradle: JUnit Conditions and Method-Level Skipped Tests

Even when the `test` task runs and test classes are discovered, individual test methods can be skipped or aborted by framework annotations or conditions:

- JUnit Jupiter `@Disabled` disables a test or container.
- `@EnabledOnOs`, `@DisabledOnOs`, `@EnabledOnJre`, and similar conditions depend on environment.
- `@EnabledIfSystemProperty` or `@EnabledIfEnvironmentVariable` depend on properties/environment variables.
- Unmet `Assumptions.assumeTrue(...)` can abort tests.
- Tag filters exclude tests from execution scope.
- JUnit 4 `@Ignore` can cause legacy tests to be skipped under Vintage.

Example:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnOs;

import static org.junit.jupiter.api.condition.OS.LINUX;

class NativeFilePermissionTest {
    @Test
    @EnabledOnOs(LINUX)
    void preservesExecutablePermission() {
        // Verify executable permission on Linux OS.
    }
}
```

This test is discovered yet skipped on Windows or macOS. That is intentional if the test is meaningful only on Linux. Reports should retain the skip reason; if the test must run on every OS, review the annotation condition or CI matrix.

Do not confuse disabled tests with undiscovered tests. A filter excludes tests before execution; a condition causes the engine to mark them skipped/aborted. Read reports and exact reasons to identify which layer excluded them.

## 13. Gradle: Running the Wrong Module in a Multi-Project Build

In a Gradle multi-project build, each subproject has its own path, typically starting with `:`. Running `./gradlew test` at root usually invokes `test` across configured projects that define it; however, the target project might not be included, its task might be disabled, or the task name called might be wrong.

Example structure:

```text
workspace/
  settings.gradle.kts
  build.gradle.kts
  services/
    orders/
      build.gradle.kts
    billing/
      build.gradle.kts
  libraries/
    common/
      build.gradle.kts
```

If tests reside in `services/orders`, invoke the task by project path:

```bash
# Run tests for the orders project
./gradlew :services:orders:test

# Run tests for billing
./gradlew :services:billing:test

# List projects in the build
./gradlew projects
```

Project paths depend on `include(...)` and `projectDir` in `settings.gradle(.kts)`, not necessarily folder names. If a module is not included or is mapped to another directory, task paths will differ from expectations.

When running tasks at root, read logs to see which project paths actually executed. Default reports normally live inside the subproject's build directory, e.g., `services/orders/build/reports/tests/test/`. Check reports in the module containing the tests.

## 14. Gradle: Separate Source Sets and Test Tasks

Modules can separate `test`, `integrationTest`, `componentTest`, or other source sets. Invoking `test` does not automatically run custom test tasks.

Example project layout:

```text
orders/
  src/test/java/                 # unit tests
  src/integrationTest/java/      # integration tests
```

The build script may register a custom `integrationTest` task. If CI only invokes `:orders:test`, integration tests will not run unless wired into `check`, `build`, or invoked directly.

Check commands:

```bash
# Run unit tests
./gradlew :orders:test

# Run dedicated integration tests
./gradlew :orders:integrationTest

# Run verification lifecycle if integrationTest is wired into check
./gradlew :orders:check
```

Confirm the custom task exists and is wired into the lifecycle as intended. A declared `integrationTest` task without a `dependsOn` from `check` will not run simply because CI runs `build`.

## 15. Diagnosing Up-to-Date, Cached, and No-Source Tasks

Gradle may skip executing a test task when prior outputs are considered valid or when no input sources exist:

- **`UP-TO-DATE`:** inputs and outputs have not changed; Gradle skips re-running the task.
- **`FROM-CACHE`:** outputs were restored from the build cache instead of executing the task in this invocation.
- **`NO-SOURCE`:** no matching sources exist for the task to process per configuration.
- **`SKIPPED`:** task was excluded or execution predicates evaluated to false.
- **`FAILED`:** task executed and failed.

To force a task to re-run during investigation, use:

```bash
./gradlew test --rerun-tasks
```

`--rerun-tasks` tells Gradle to re-execute tasks instead of relying on up-to-date state. It does not override `enabled=false`, `onlyIf=false`, `-x test`, empty source sets, non-matching filters, or missing engines. Fix those underlying causes directly.

Do not wipe the entire cache as a first step. Cached state may be completely valid; confirm task outcomes and inputs/outputs before forcing re-execution.

## 16. Guards to Prevent CI from Silently Running Zero Tests

A test pipeline should know the minimum expected test scope and fail when mandatory scopes do not execute. Multiple guard layers can be applied:

### Maven

- Configure `failIfNoTests` on Surefire/Failsafe for modules required to have tests.
- When using `-Dtest` or `-Dit.test`, enable corresponding guards so unmatched patterns fail the build.
- Archive and inspect Surefire/Failsafe reports; compare test counts against baseline or minimum thresholds.
- Do not enable guards on aggregators or modules legitimately containing no tests.

### Gradle

- Use `failOnNoMatchingTests` on `TestFilter` when CI passes explicit patterns and the Gradle version supports it.
- Inspect task outcomes to catch `SKIPPED`, `NO-SOURCE`, or missing tasks in the invocation.
- Parse XML/HTML test reports and check executed test counts.
- For modules required to have tests, add a verification task or CI step enforcing minimum test counts.

### CI Pipeline

- Ensure module/project paths and executed commands are logged.
- Archive test reports even when tests fail.
- Compare test counts with baseline; investigate unexpected drops.
- Distinguish zero tests, all skipped, and tests executed with failures.
- Never treat exit code `0` as sole proof that a suite ran.

Test count thresholds must be maintained as suites evolve. Avoid hardcoding one fixed number without accounting for modules, profiles, tags, or selected test types; a smoke suite legitimately has fewer tests than a regression suite.

## 17. End-to-End Example: CI Turns Green While `orders` Module Skipped Tests

Suppose a repository has a Maven reactor with `common`, `orders-service`, and `billing-service`. Target tests live in `orders-service`, yet CI ran `mvn -pl common test -DskipTests` and reported success.

1. **Check module:** `-pl common` selected `common`, not `orders-service`.
2. **Check skip property:** `-DskipTests` told Surefire to skip execution.
3. **Check reports:** no fresh test reports exist in `orders-service`; stale reports do not prove the current build ran.
4. **Fix scope:** update selection to `-pl orders-service -am` if dependency modules must build.
5. **Remove skip flag:** drop `-DskipTests` or override the property per approved configuration.
6. **Verify discovery:** check that test classes match Surefire patterns and engine/runtime dependencies are present.
7. **Confirm execution:** inspect `orders-service` reports, test counts, and per-test outcomes.

In a Gradle multi-project setup, the same issue happens when CI runs only `:common:test` or excludes tests via `-x test`. Invoking `:services:orders:test` and inspecting reports inside that subproject confirms the right module executed.

## 18. Quick Symptom Reference Table

| Symptom | Maven Checks | Gradle Checks |
|---|---|---|
| Green build, zero tests | `skipTests`, `maven.test.skip`, Surefire provider, naming patterns, includes/excludes | `-x test`, `enabled`, `onlyIf`, filters, task outcomes, and test reports |
| Tests compile but do not run | Runtime engine, Surefire version/provider, class patterns | `useJUnitPlatform()`, runtime engine, `Test` task, and source sets |
| Only unit tests run | Failsafe execution and `mvn verify` | `integrationTest` task and wiring to `check`/`build` |
| Tests skipped by environment | Profiles, system properties, and test conditions | Gradle properties, environment variables, and JUnit conditions |
| A class is not found | Surefire `-Dtest`, Failsafe `-Dit.test`, includes/excludes | `--tests`, class filters, tag filters, and engine filters |
| Wrong module runs | `-pl`, `-am`, `-f`, reactor summary, and per-module reports | Project path `:subproject:test`, `settings.gradle(.kts)`, `projects` |
| Task does not re-run | Inspect lifecycle/plugins and fresh reports | `UP-TO-DATE`, `FROM-CACHE`, `--rerun-tasks` |
| Passes locally, fails in CI | Profiles, JDK, POM/modules, plugins, and properties | Gradle project paths, init scripts, properties, task graph, and runtime classpath |

## 19. Common Mistakes

- **Looking only at build status:** green builds can come from skipped tests or modules with zero selected tests.
- **Confusing `skipTests` with `maven.test.skip`:** one typically skips only execution, while the other can skip test compilation too.
- **Running `mvn test` expecting Failsafe to run:** integration tests typically require the lifecycle to reach `verify`.
- **Overlooking CI profiles:** properties or plugin settings inside profiles can alter all test behavior.
- **Renaming tests before checking patterns:** the issue may lie in includes/excludes or providers.
- **Running root tasks without checking project paths:** multi-project builds may exclude the module under test.
- **Assuming `build` always runs every custom test task:** custom tasks must be wired into the lifecycle or invoked directly.
- **Using `--rerun-tasks` to fix a disabled task:** it does not override `enabled`, `onlyIf`, or task exclusions.
- **Enabling `testFailureIgnore` to solve zero tests:** this controls failure handling, not discovery or skipping.
- **Failing to check report freshness:** stale reports from prior runs can mislead readers into thinking tests ran in the current invocation.
- **Having no guard for zero tests:** pipelines can proceed without checking mandatory scopes.

## 20. Checklist Before Concluding Tests Ran

**Modules and Commands**

- [ ] Working directory and POM/project path point to the module containing tests.
- [ ] Goal/task includes test execution, not compilation alone.
- [ ] Reactor selection (`-pl`, `-am`, `-f`) or Gradle project path is correct.
- [ ] Source sets containing tests are included in the build.

**Skip Settings and Discovery**

- [ ] No unintended `skipTests`, `maven.test.skip`, or `skipITs`.
- [ ] No unintended `-x test`, `enabled=false`, or `onlyIf=false`.
- [ ] Profiles, properties, environment variables, and init scripts have been checked.
- [ ] Naming patterns, includes/excludes, `--tests`, tags, and engine filters are accurate.
- [ ] APIs and TestEngine/providers exist on the appropriate classpaths.

**Execution Outcomes**

- [ ] Fresh test reports were generated for the right module and invocation.
- [ ] Test counts match expected scope; no unintended zero tests.
- [ ] Task `SKIPPED`/`NO-SOURCE`/`UP-TO-DATE` outcomes are distinguished from skipped test methods.
- [ ] Guards exist when a mandatory module discovers zero tests.
- [ ] Build ID, commit, module, task/goal, profile, and reports are archived for traceability.

Conclude that tests ran only when evidence covers the right module, right task/goal, discovered tests, and execution results in the current invocation's report. For Maven, check skip properties, Surefire/Failsafe, profiles, and reactor selection; for Gradle, check task graph, task outcomes, filters, source sets, and project paths. Zero-test guards and run-ID-linked reports help pipelines catch green builds that failed to execute required test scopes early.
