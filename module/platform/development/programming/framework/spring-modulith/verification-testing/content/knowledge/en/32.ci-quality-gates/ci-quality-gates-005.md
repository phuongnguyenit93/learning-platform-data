# Collecting Reports When Tests Fail

In CI for a **Spring Modulith** application, a good quality gate must accomplish two things simultaneously: **return a failed status** when module boundaries are violated or regression tests fail, and **preserve enough evidence** to diagnose the root cause. If the pipeline stops right at the test command without publishing reports, whoever fixes the failure sees only a red job and has to re-run the entire test suite.

This lesson focuses on generating, collecting, reading, and inspecting reports after failures from `ApplicationModules.verify()`, `@ApplicationModuleTest`, JUnit 5, event tests, and database tests. Examples use Java 21 and a Maven or Gradle project; choose **one** build system matching your repository.

## 1. Defining the Evidence Set to Preserve

A failed run should leave behind at least **test name, cause, stack trace, commit and job identifiers, and execution timestamp**. Use machine-readable formats for CI aggregation and human-readable formats for developer investigation.

| Failure Source | Required Evidence | Where It Is Typically Produced |
| --- | --- | --- |
| Module dependency rules violate `ApplicationModules.verify()` | JUnit XML, stack trace describing the offending module and dependency | Maven `target/surefire-reports/` or Gradle `build/test-results/test/` |
| `@ApplicationModuleTest` fails to initialize application context | JUnit XML recording `error`, `BeanCreationException` stack trace, or configuration error | Report of the task running the test |
| Assertion/async event fails | JUnit XML recording `failure`, assertion message, logs with correlation ID | Test or integration test report |
| Database/Testcontainers setup failure | Stack trace in JUnit XML if test was discovered, startup and container logs | Test report, build log, and controlled test logs |
| Compile, dependency resolution, or plugin failure before JUnit runs | Build log and non-zero exit code; **JUnit XML may not exist** | `build.log` or `gradle-build.log` |

Clearly distinguish **evidence** from **gate decision**: a successful artifact upload does not turn broken tests into a success. The build command's exit code must remain the source of truth for pass/fail.

## 2. Turning Architecture Verification into a Clearly Named JUnit Test

Do not invoke `ApplicationModules.verify()` in an ad-hoc script if you want CI to record it as an independent test case. Place the call inside JUnit 5 so failures appear in the XML report tied to a specific class and method name:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesMustRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In the example, `ShopApplication` is the `@SpringBootApplication` class of the sample app and sits in the root package containing the modules. If one module calls into a disallowed type of another module, `verify()` fails the test; the report records the stack trace and violation details provided by Spring Modulith/ArchUnit. Standalone Maven command to reproduce:

```bash
./mvnw -B -ntp -Dtest=ModulithArchitectureTest test
```

Separating architecture tests from integration tests helps report readers immediately spot module dependency violations rather than mixing them up with database errors or Spring context initialization failures. Never catch exceptions from `verify()` just to log them: doing so can cause JUnit to mark the test as passed.

## 3. Making Module and Event Tests Produce Traceable Reports

`@ApplicationModuleTest` loads the application slice matching the module under test. The following example assumes the `inventory` module has an `InventoryService` bean and emits a `ReplenishmentRequested` domain event when a stock reservation exceeds the threshold:

```java
package com.acme.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryEventsIT {

    @Autowired
    InventoryService inventoryService;

    @Test
    void publishesReplenishmentRequest(Scenario scenario) {
        scenario.stimulate(() -> inventoryService.reserve("SKU-42", 999))
                .andWaitForEventOfType(ReplenishmentRequested.class)
                .toArrive();
    }
}
```

`InventoryService`, `reserve(...)`, and `ReplenishmentRequested` are **hypothetical** domain APIs of the example app and should be replaced with your project's real APIs. `Scenario` awaits the event instead of using `Thread.sleep(...)`; if the event does not arrive per the configured condition/wait, the test fails and appears by name in the report. When tests verify data, clearly document the CI database used (Testcontainers or test environment), migrations/schemas, and data isolation across tests; event wait times must be bounded so jobs do not hang.

The name `InventoryEventsIT` is intentional: **Maven Failsafe** discovers `*IT` by default, while **Surefire** discovers `*Test` by default. Naming must align with plugin and lifecycle configuration; if CI only runs `test`, `*IT` tests might not have executed.

## 4. Maven: Keeping XML and Stack Traces from Surefire/Failsafe

In Maven projects, Surefire typically executes unit/architecture tests in the `test` phase; Failsafe handles integration tests with the `integration-test` and `verify` goals. The sample configuration below uses the same plugin version to pin behavior in CI:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <trimStackTrace>false</trimStackTrace>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <trimStackTrace>false</trimStackTrace>
            </configuration>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Run `./mvnw -B -ntp verify` to execute both groups (assuming tests matching those patterns actually exist). Check the outputs:

| Report Type | Path Inside Each Maven Module | Purpose |
| --- | --- | --- |
| Surefire JUnit XML | `target/surefire-reports/TEST-*.xml` | Architecture/unit tests and annotation-based tests named `*Test` |
| Failsafe JUnit XML | `target/failsafe-reports/TEST-*.xml` | `*IT` tests executed by Failsafe |
| Text format | `target/surefire-reports/*.txt` and `target/failsafe-reports/*.txt` | Quick inspection of failures and stack traces |
| JaCoCo (if configured) | `target/site/jacoco/` or `target/site/jacoco-it/` | Coverage evidence, **never replaces** JUnit reports |

In multi-module Maven, reports reside **inside each submodule**; artifact paths must scan recursively. Never pass `-Dmaven.test.failure.ignore=true` or set `testFailureIgnore` if the goal is a red gate when tests fail.

## 5. Gradle: Enabling XML/HTML for All Test-Type Tasks

Gradle generates JUnit XML and HTML for the `test` task per its report configuration. To stay consistent across custom integration tasks as well, declare in `build.gradle.kts`:

```kotlin
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }

    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
    }
}
```

Run `./gradlew --console=plain check` when the integration task is wired into the `check` lifecycle. If your project defines a custom `integrationTest` task without wiring it to `check`, invoke that task explicitly; Gradle **does not automatically provide** an `integrationTest` task for every project.

Default paths for `test` are `build/test-results/test/TEST-*.xml` and `build/reports/tests/test/index.html`. For an `integrationTest` task, the corresponding directories are typically `build/test-results/integrationTest/` and `build/reports/tests/integrationTest/`. CI should upload `**/build/test-results/**` and `**/build/reports/tests/**` to cover multiple projects/tasks. As with Maven, preserve true failures by never setting `ignoreFailures = true`.

## 6. GitHub Actions: Uploading Artifacts Even When Verify Fails

The following example applies to **Maven**. `set -o pipefail` is critical: when piping output through `tee`, the job still receives the error code from `./mvnw`. The upload step uses `if: always()` so it still runs after a failing test step.

```yaml
name: modulith-quality-gate

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verification:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Verify module rules and tests
        shell: bash
        run: |
          set -o pipefail
          ./mvnw -B -ntp verify 2>&1 | tee build.log

      - name: Keep diagnostic evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-report-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            build.log
            **/target/surefire-reports/
            **/target/failsafe-reports/
            **/target/site/jacoco/
          if-no-files-found: warn
          retention-days: 14
```

Assumes the repository includes the Maven Wrapper `./mvnw`; if not, use `mvn` accordingly. For matrix builds, include JDK/OS variants in `name` so each job has its own artifact. `if-no-files-found: warn` helps detect missing reports, though you must investigate the cause rather than treating it as a test pass. `retention-days` should match organizational retention policies.

If using **Gradle**, replace the test command with `./gradlew --console=plain check` and replace `target/...` paths with `**/build/test-results/**`, `**/build/reports/tests/**`, plus `gradle-build.log` if logged via `tee`. Keep `pipefail` as above.

## 7. GitLab CI: Saving Artifacts and Publishing JUnit for Pipeline UI

With GitLab, `artifacts: when: always` ensures the runner attempts upload after `script` returns an error code; `reports:junit` lets the merge request/pipeline UI display failing test cases. Maven template:

```yaml
modulith-verification:
  stage: test
  image: eclipse-temurin:21-jdk
  script:
    - ./mvnw -B -ntp verify
  artifacts:
    when: always
    paths:
      - "**/target/surefire-reports/"
      - "**/target/failsafe-reports/"
    reports:
      junit:
        - "**/target/surefire-reports/TEST-*.xml"
        - "**/target/failsafe-reports/TEST-*.xml"
    expire_in: 14 days
```

The JDK image must support running the Maven Wrapper (the wrapper downloads the appropriate Maven version when needed); in environments with only a JDK and no artifact repository access, use a pre-prepared CI build image/environment. Command logs from `script` are captured in GitLab job logs per system policy; if a separate log file is desired, use `tee` with shell exit-code preservation. Do not confuse `reports:junit` with `paths`: the former feeds the test aggregator UI, while the latter archives files for download and investigation.

## 8. Reading JUnit XML to Classify Failures Accurately

A JUnit XML report typically contains `<testsuite>` and `<testcase>`, with `<failure>` for failed assertions, `<error>` for execution/initialization errors, and `<skipped>` for skipped tests. Exact element names and contents vary by test runner version. Example **illustrating structure**, not fixed Spring Modulith output:

```xml
<testsuite name="com.acme.shop.ModulithArchitectureTest"
           tests="1" failures="1" errors="0" skipped="0">
  <testcase name="moduleDependenciesMustRespectBoundaries"
            classname="com.acme.shop.ModulithArchitectureTest">
    <failure message="Module dependency violation">
      Violation details and stack trace...
    </failure>
  </testcase>
</testsuite>
```

When investigating, follow the order: **test case → failure type → first root-cause message → stack trace → corresponding commit/build**. For Spring Modulith:

- Architecture test fails: read the offending module pair and forbidden dependency type; fix the design or public API/named interface per convention rather than hiding the error by dropping the test.
- Module test reports `error` during context initialization: find the root `Caused by`; check module dependencies, test configuration, beans, migrations, and profiles.
- Event test fails: inspect which event was awaited, which action triggered it, and whether timeouts or transaction rollbacks occurred; correlate logs via correlation ID.
- DB integration fails: distinguish container/connection setup failures from data assertion mismatches; record database version, migrations, and sanitized logs without sensitive data.

Never rely solely on the `tests`/`failures` totals of one file: skipped tests, missing reports, or failed compilation jobs can leave counts at 0 even though the pipeline broke. Cross-check **the build exit code**, number of reports found, and expected test list.

## 9. Logging Enough Diagnostics Without Leaking Secrets

Useful logs should include **module name, test name, correlation ID, event name, topic/queue, migration version, container, or test profile**; for asynchronous failures, include event publish and receive timestamps. Logs must not contain passwords, tokens, connection strings with credentials, customer payloads, or database dumps.

For multi-threaded or event delivery tests, use a stable correlation ID per test case to link request → publish → consume → assertion. Set `INFO` or selective `DEBUG` log levels on test packages; avoid enabling `TRACE` application-wide and uploading everything. Because JUnit XML can also capture `system-out`/`system-err`, secret protection applies to **the XML as well**, not just `build.log`.

Artifact download permissions, retention windows, secret masking, and log sanitization steps should be enforced in CI. For deep investigations, archive sanitized container/database logs, image identifiers, and checksums/commits for exact reproduction.

## 10. Situations Where Reports Get Lost or Gates Report Falsely

| Symptom | Common Cause | Resolution / Verification |
| --- | --- | --- |
| Red job with empty artifact | Compile/dependency error before JUnit, or wrong glob | Read `build.log`; compare actual report paths against glob; distinguish "tests never ran" |
| Console shows test failures yet job is green | `\|\| true`, `continue-on-error`, `testFailureIgnore`, `ignoreFailures`, or `tee` pipeline masking exit code | Remove error-swallowing config; enable `pipefail`; verify non-zero exit code |
| `InventoryEventsIT` missing | Only ran Maven `test` without binding Failsafe to `verify`, or Gradle didn't wire `integrationTest` to `check` | Count executed tests; run the right lifecycle/task; inspect IT XML |
| Only last module's report remains | Artifact upload overwrites or path points only to root `target/` | Use recursive globs; name artifacts by job/matrix |
| XML shows error without enough context | Truncated stack traces, logs missing correlation IDs | Enable full stack traces; add targeted test logging |
| Artifact upload succeeds despite test failure | This is expected behavior for the collection step | Verify job/conclusion still fails and PR cannot pass the gate |
| JUnit XML exists yet UI shows no report | CI only saved files in `paths`, missing JUnit publisher config | Add `reports:junit` on GitLab or platform-specific test reporter |

Never use reports from another run as evidence for the commit under review. Tag artifacts with commit SHA, run ID, attempt, and task/test name—especially important when re-running only failed jobs.

## 11. Testing the Quality Gate with Intentional Failures

Before enforcing the gate on protected branches, test in an experimental branch or temporary pull request, then revert the injected faults:

1. **Architecture violation:** introduce a module dependency rejected by `verify()`. Expect `ModulithArchitectureTest` to fail, XML to contain the test case and violation details, the job to turn red, and the artifact to remain downloadable.
2. **Assertion/event failure:** make an `@ApplicationModuleTest` or `InventoryEventsIT` fail. Expect Surefire/Failsafe (or the matching Gradle task) to generate reports with test name and stack trace.
3. **Pre-test failure:** introduce a compile error on the test branch. Expect a red job; **XML is not mandatory**, yet the build log is preserved and pinpoints the error.
4. **Recovery:** revert the faults and re-run the same command. Expect a green job, reasonable executed test count, zero `failure`/`error` entries, and artifacts reflecting the new run.

A quality gate operates properly when **a failing test fails the build, evidence remains accessible, and anyone can reproduce it using the recorded commit and command**. Repeat this check whenever upgrading JUnit, Maven/Gradle plugins, Spring Modulith, or pipeline configuration, because task names and report paths may change.
