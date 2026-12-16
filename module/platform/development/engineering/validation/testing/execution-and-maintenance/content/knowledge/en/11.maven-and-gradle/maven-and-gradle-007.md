# Reading XML/HTML Test Reports and Command Exit Codes

After running tests with Maven or Gradle, teams typically receive multiple signals: the command exit code, terminal logs, XML reports, and HTML reports. These signals answer different questions. The exit code tells you whether the command or build completed per policy; XML provides structured results for CI/CD and downstream tooling; HTML gives human readers an overview, individual tests, and stack traces. Accurate evaluation of a run requires reading these sources together.

A pipeline can return a non-zero exit code even while complete reports are generated, such as when tests fail. Conversely, a command can return exit code `0` even when a suite ran zero tests due to filters, skip settings, or a module having no tests. Therefore, never rely solely on a job's green/red status or a terminal summary line. Verify **which command ran, which suites were expected, which tests were actually discovered and executed, individual test outcomes, whether reports belong to the current run, and whether the exit code reflects the intended policy**.

## 1. Three Information Sources and Their Roles

| Source | Purpose | Questions Answered |
| --- | --- | --- |
| Exit code | Success/failure signal for the shell, CI, or calling script | Did the command/build complete according to tool rules? |
| XML report | Structured data for machines and aggregation | How many tests ran, which failed/skipped/errored, and what are the failure details? |
| HTML report | Visual report for human readers | Which suites ran, which tests failed, and what are the stack traces/context? |

Console logs add context about configuration, tasks/goals, discovery, compilation, and errors occurring before tests begin. A reliable conclusion usually requires all four: exit code, logs, XML, and HTML if HTML generation is configured.

### Distinguishing Build Outcomes from Test Outcomes

A build can fail before tests even run—for example, due to compilation errors, unresolved dependencies, or a task failing to start. No test failures exist to inspect in that case, even though the job returns a non-zero exit code. A run can also complete while tests were skipped or never selected. Reports must distinguish:

- **Build/command failure:** the command or a build step failed.
- **Test failure:** an assertion failed or a test threw a failure exception.
- **Test error:** an unexpected error in the test, such as a runtime, setup, or infrastructure error.
- **Skipped/aborted:** the test was recognized but did not complete as a normal test check.
- **Zero tests:** no tests were discovered/selected/executed, depending on report metrics.
- **Not run:** tests did not run because the build stopped earlier, the task was bypassed, or the pipeline did not invoke the suite.

Do not conflate these statuses. For instance, a compile failure is not "all tests passed," and skipped is not passed.

## 2. Reading XML Report Structure

XML reports commonly serve as input for CI, dashboards, test management tools, and result aggregation steps. Exact formatting can vary across Surefire, Failsafe, Gradle, and plugins; many tools use a structure similar to JUnit XML, though you should not assume every extended field is identical.

A report usually contains one or more `testsuite` elements. Each suite describes a test group and aggregate counters. Inside are `testcase` elements representing test methods or invocations. Child nodes can represent `failure`, `error`, `skipped`, or plugin-specific extensions.

Illustrative example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.example.orders.OrderServiceTest"
           tests="4" failures="1" errors="0" skipped="1" time="1.842">
    <testcase classname="com.example.orders.OrderServiceTest"
              name="createsOrder" time="0.214" />
    <testcase classname="com.example.orders.OrderServiceTest"
              name="rejectsEmptyCart" time="0.108">
        <failure message="Expected 400 but was 201" type="AssertionError">
            org.opentest4j.AssertionFailedError: expected: 400 but was: 201
        </failure>
    </testcase>
    <testcase classname="com.example.orders.OrderServiceTest"
              name="handlesUnavailableInventory" time="0.002">
        <skipped message="Requires inventory sandbox" />
    </testcase>
    <testcase classname="com.example.orders.OrderServiceTest"
              name="updatesOrderStatus" time="0.518" />
</testsuite>
```

In this example there are four test cases, one failure, zero errors, and one skipped test. The remaining two tests completed with no `failure`/`error`/`skipped` child nodes. This is a simplified example; real reports may add hostname, timestamp, properties, stdout/stderr, rerun metadata, or an outer `testsuites` wrapper.

### Common Attributes and Nodes

| Attribute/Node | Typical Meaning | How to Read |
| --- | --- | --- |
| `tests` | Number of test cases/invocations in the suite | Establishes the denominator for results |
| `failures` | Number of tests failing assertions or classified as failures | Inspect `failure` nodes for expected vs. actual |
| `errors` | Number of tests hitting runtime errors or exceptions classified as errors | Inspect exceptions and stack traces |
| `skipped` | Number of skipped tests | Read reasons and confirm skipping is permitted |
| `time` | Execution duration, typically in seconds | Track slow tests; understand how the tool measures it |
| `testcase@classname` | Class containing the test | Locates the class and module |
| `testcase@name` | Test or invocation name | Identifies the specific test |
| `failure` | Assertion/failure outcome | Read `message`, `type`, and stack trace content |
| `error` | Exception or runtime error | Find execution, setup, or dependency root causes |
| `skipped` | Unexecuted or bypassed test | Read `message` for the reason |

Field names and classifications can depend on the provider. Some reports omit certain attributes or use extension nodes. When writing parsers, handle missing fields, empty reports, malformed XML, and tool-specific variants.

### Avoid Double-Counting Aggregate Totals

A file may have a root `testsuites` node holding totals alongside multiple child `testsuite` nodes. If a parser sums counters from both the root and each child suite, test counts will double. Identify the exact report structure and aggregate at a single appropriate level. When processing multiple XML files, aggregate each suite/file once and check whether a test appears in multiple reports due to retries or sharding.

## 3. Distinguishing Failure, Error, Skipped, and Retry

A single total number is not enough to assess suite quality. Inspect each status and message.

| Status | Operational Meaning | Action Required |
| --- | --- | --- |
| Pass | Test ran with no recorded failure/error | Verify it is the right test under the right conditions |
| Failure | Actual result differs from assertion/expected result | Read assertion message, inputs, and actual state |
| Error | Test failed to complete due to exception or runtime/setup error as classified by the tool | Read stack trace, fixtures, dependencies, and environment |
| Skipped | Test was skipped, disabled, or failed an assumption | Verify the reason is valid and time-bounded |
| Aborted | Test stopped via abort/assumption or condition | Determine if this was intended behavior |
| Retried/flaky | Test failed in an earlier attempt but succeeded in a later attempt | Preserve attempt history; do not record final status simply as pass |
| Not discovered | Engine/build tool did not find the test | Check source sets, naming, engines, and filters |
| Not run | Test did not execute because task did not run or build stopped early | Identify which stage prevented the test from starting |

Some reports record retries or flaky failures using custom extensions, such as extra nodes emitted by Surefire or providers. Do not assume the `failure` count always reflects all attempts. When retries exist, collect plugin logs, reports, and CI attempt records to tell whether a test failed then passed or passed on the first try.

## 4. Reading HTML Reports

HTML reports present results in a format convenient for testers and developers. They usually include an overview page, package/class lists, test counts, durations, and per-class/per-test detail pages.

When reading HTML, follow this order:

1. Confirm the task/suite name and report generation timestamp.
2. Review total tests, passed, failures, errors, and skipped counts.
3. Open classes or groups with failures/errors.
4. Read test names, messages, stack traces, and durations.
5. Cross-check tests with XML for machine-readable data or defect tracker integration.
6. Inspect skipped and slow tests, not only failures.

HTML is ideal for manual investigation, but not ideal as the sole source for automation. HTML structure can vary across plugins and versions. CI should consume XML or tool-supported APIs/report formats while preserving HTML as a human-readable artifact.

### Reading Failure Details

A useful failure page should answer:

- Which test failed and which class/module does it belong to?
- Which assertion or exception caused the failure?
- What were expected and actual values?
- Which line of production or test code does the stack trace point to?
- Is there related environment, data, or log context?
- How long did the test run and was it retried?

If the HTML report shows only a short message, open the XML to inspect stack traces and attached output. Then correlate with console logs, application logs, and artifacts from the same run ID.

## 5. Maven Surefire: Running Unit Tests and Reading Reports

Maven Surefire Plugin typically runs unit tests in the `test` lifecycle phase. Common commands:

```bash
mvn test
```

Or using the project's Maven Wrapper:

```bash
./mvnw test
```

Surefire usually writes XML reports to:

```text
target/surefire-reports/TEST-*.xml
```

`.txt` files in the same directory typically contain per-class/per-test summaries or outputs depending on configuration. HTML reports are not always generated automatically by `mvn test`; Maven Surefire Report Plugin can generate HTML pages from existing reports.

Example goal to generate the HTML report:

```bash
mvn surefire-report:report
```

Goals and output locations can be customized in the POM. Check the project's plugin configuration rather than assuming every module uses identical paths.

### Meaning of Maven Surefire Exit Codes

By default, if tests fail, Surefire fails the build and Maven returns a non-zero exit code. If tests pass and other phases succeed, the command normally returns `0`. However, a non-zero exit code can also result from compilation, dependency resolution, plugins, or configuration, so read logs to identify which phase failed.

Settings such as `testFailureIgnore` can allow Maven to continue without failing the build just because of test failures. Enabling this requires clear justification; if enabled without the pipeline checking XML reports, a job can turn green while tests fail. `skipTests` and `maven.test.skip` also behave differently: one can skip test execution while still compiling test sources, whereas the other can skip test compilation as well. Verify the actual properties for your project's plugin and version.

If a task must contain tests, consider enabling fail-on-no-tests options such as `failIfNoTests` or `failIfNoSpecifiedTests` appropriate for your Surefire version. Do not enable them mechanically on modules designed to have no tests.

## 6. Maven Failsafe: Reading Integration Tests in the Right Lifecycle

Failsafe Plugin is typically used for integration tests. Unlike Surefire, Failsafe usually records failures during the `integration-test` phase but defers failing the build until the `verify` phase. Thus, the standard flow is:

```bash
mvn verify
```

Running only:

```bash
mvn integration-test
```

may skip executing `failsafe:verify` to render the final verdict on integration tests. When inspecting a pipeline, verify that both `integration-test` and `verify` goals execute per project configuration.

Failsafe typically stores XML reports at:

```text
target/failsafe-reports/TEST-*.xml
```

Surefire and Failsafe can both produce reports within one build. Do not merge both directories into a single bucket and lose suite identity. Reports must identify whether a file belongs to unit tests or integration tests, which module, and which goal/task produced it.

If integration tests fail yet the pipeline stays green, check whether the command stopped at `integration-test`, whether `verify` is bound, and whether failure-ignoring settings are enabled.

## 7. Generating HTML Reports with Maven

Maven Surefire Report Plugin can read XML reports and generate HTML. In a project, the plugin can be declared under `reporting` or invoked directly via its goal according to configuration.

Illustrative plugin configuration:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-report-plugin</artifactId>
            <version>${surefire-report.version}</version>
        </plugin>
    </plugins>
</reporting>
```

The HTML report can only reflect the XML reports found by the plugin. If tests did not run, XML files do not exist, or report paths were customized, the HTML page may be empty or stale. When generating reports after a failing run, ensure HTML generation still executes under an appropriate CI strategy and consumes XML reports from the exact run.

## 8. Gradle: Reading XML and HTML Reports

The Gradle `Test` task generates both XML and HTML reports by default. For a task named `test`, default paths are typically:

```text
build/test-results/test/TEST-*.xml
build/reports/tests/test/index.html
```

If a task has another name, such as `integrationTest`, report directories normally match that task name:

```text
build/test-results/integrationTest/
build/reports/tests/integrationTest/index.html
```

Paths can change if the build script reconfigures `reports.junitXml` or `reports.html`. In a multi-project build, each subproject has its own reports; the pipeline must collect reports from every required module.

Running tests:

```bash
./gradlew test
```

Running tests of a single module:

```bash
./gradlew :orders:test
```

Running a specific class:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
```

Gradle normally fails the task and build when tests fail, unless `ignoreFailures` or task handling is altered. If `ignoreFailures = true`, a separate XML/report check is required to ensure failures are not ignored.

### Reading Gradle Task Outcomes

Besides per-test results, Gradle logs can show tasks as `SUCCESS`, `FAILED`, `UP-TO-DATE`, `FROM-CACHE`, or `SKIPPED`. These are task-level statuses, not individual test statuses.

| Task Outcome | General Meaning | Note |
| --- | --- | --- |
| `SUCCESS` | Task completed successfully | Still inspect reports to verify tests actually ran and were not skipped |
| `FAILED` | Task failed | May be due to test failures or another task error |
| `UP-TO-DATE` | Outputs are deemed still valid; task did not re-run | Does not mean tests just ran in this build |
| `FROM-CACHE` | Outputs were restored from the build cache | Check policy and provenance when fresh execution evidence is required |
| `SKIPPED` | Task was skipped by condition or configuration | Determine the skip reason and whether the suite is mandatory |

To force re-execution of tests during investigation, use an appropriate option such as `--rerun-tasks` or task configuration; do not use it habitually without understanding its impact on caching and build times.

## 9. Command Exit Codes and Shell Status Propagation

An exit code is an integer returned by a process to the shell. By convention, `0` means success and non-zero means an error occurred. Exact meaning depends on the tool and wrapper script.

### Capturing Exit Codes in Bash

In Bash, `$?` holds the exit code of the most recently executed command. Running another command before saving `$?` overwrites its value.

```bash
./mvnw verify
test_exit_code=$?

echo "Maven exit code: ${test_exit_code}"
exit "${test_exit_code}"
```

When piping output through `tee`, `$?` by default reflects the last command in the pipeline. Enable `set -o pipefail` so a pipeline returns a failure status if any command in the pipe fails:

```bash
set -o pipefail
./gradlew test --info | tee test-run.log
test_exit_code=$?
exit "${test_exit_code}"
```

### Capturing Exit Codes in PowerShell

When invoking native executables such as `mvn.cmd`, `gradlew.bat`, or `java`, use `$LASTEXITCODE` to read the native process's exit code. `$?` is only a boolean success/failure status of the last PowerShell statement and does not replace the detailed exit code.

```powershell
& .\mvnw.cmd verify
$testExitCode = $LASTEXITCODE

Write-Host "Maven exit code: $testExitCode"
exit $testExitCode
```

When running multiple commands sequentially, capture `$LASTEXITCODE` immediately after the target command. A wrapper script must propagate the test task's error code so CI receives the true status.

### Exit Codes with Post-Processing Steps

Pipelines often need to upload reports even when tests fail. If a script runs tests, uploads reports, and exits with the upload's exit code instead of the test's, the job can falsely turn green. Save the test exit code first, execute post-processing steps, and then return the test status per policy.

Logic example:

```text
run tests
save test exit code
collect XML and HTML artifacts even if tests failed
validate expected report files
return test exit code (or report-validation failure if more severe)
```

Do not use `|| true`, `continue-on-error`, or unconditional ignore-failure settings to hide errors. When a pipeline must continue to gather artifacts, decouple the continuation decision from the final outcome decision.

## 10. Reading Aggregate Summaries and Checking Consistency

When reviewing a run, cross-check numbers across the terminal, XML, and HTML. Example:

| Source | Example Value | Interpretation |
| --- | ---: | --- |
| Exit code | `1` | Build/test task reported failure |
| XML `tests` | `120` | 120 test cases/invocations recorded |
| XML `failures` | `2` | Two tests had assertion failures |
| XML `errors` | `1` | One test encountered a runtime/setup error |
| XML `skipped` | `5` | Five tests were skipped |
| HTML summary | 112 pass, 2 fail, 1 error, 5 skipped | Sum matches 120 |

Numbers are illustrative. When counting, note that retries, parameterized tests, dynamic tests, and sharding can make invocation counts differ from method or class counts. Some reports count `tests` per invocation; some systems aggregate by test case or node. Know each source's definition before comparing.

If numbers do not reconcile, check:

- Are any XML files missing or overwritten?
- Do reports belong to the same build/run ID?
- Was HTML generated from fresh XML or is it displaying stale reports?
- Are multiple modules, tasks, or shards left unaggregated?
- Did retries create extra testcases/attempts or extension nodes?
- Were tests filtered, skipped, or aborted?
- Did a parser double-count root `testsuites` and child `testsuite` totals?

## 11. Handling Missing XML or HTML Reports

Missing reports do not mean zero errors. Tests may not have started due to compile/dependency failures; tasks may have been skipped; report output paths may have been customized; directories may have been cleaned; plugins may not have run; or artifact upload steps may not have executed.

| Observation | Possible Cause | How to Investigate |
| --- | --- | --- |
| No XML and non-zero exit code | Build failed before tests or test provider failed to launch | Read logs from the top; identify the last phase/task |
| No XML yet exit code `0` | Tests skipped, zero tests, reporting disabled, or task did not run | Check task outcomes, filters, source sets, and report configs |
| XML exists without HTML | HTML plugin/report task did not run or was disabled | Run/check the HTML generation step and output paths |
| HTML shows stale data | Workspace was not cleaned or HTML was not regenerated | Check timestamps, run ID, and clean/report steps |
| Report has only partial tests | Test process killed, timed out, or worker crashed | Check logs, process exits, shards, and per-worker reports |
| CI lacks reports on job failure | Artifact upload runs only on job success | Configure upload step to always run after tests if supported by runner |

For runs under investigation, preserve both console logs and task statuses. Never generate a fresh HTML report from stale XML without clearly noting its source, lest readers mistake it for the current run's results.

## 12. Collecting Reports in CI/CD

CI should retain reports even when tests fail. Artifact upload steps should run using the CI platform's "always" or "finally" mechanism without overwriting the original exit code.

Suggested workflow:

1. Generate a run ID and record build/commit/module/task.
2. Run Maven/Gradle and save console logs.
3. Capture the exit code immediately after the test process.
4. Locate XML reports across all expected modules/tasks/shards.
5. Generate or save HTML reports if configured.
6. Verify reports belong to the right run and contain test counts matching mandatory suites.
7. Upload XML, HTML, logs, and evidence artifacts even if the test task failed.
8. Return final status based on the test exit code and report validation policy.

Artifacts should carry names or metadata containing project/module, task, run ID, commit, and environment. For XML reports, preserve original file structures rather than uploading only a condensed summary; CI tools may need raw files to display individual tests.

### Retention Policy

Keep reports long enough to investigate regressions and compare trends. Detailed reports can be retained short-term while aggregated metrics are stored long-term. Do not retain artifacts indefinitely if they can contain sensitive data; inspect logs, HARs, and outputs before sharing.

## 13. Maven Example: Running Tests, Generating Reports, and Preserving Exit Code

A Bash script can run `verify`, save the exit code, and still perform report collection. This illustrates control flow; exact HTML paths depend on plugin configuration.

```bash
#!/usr/bin/env bash
set -o pipefail

./mvnw verify 2>&1 | tee maven-verify.log
test_exit_code=$?

./mvnw surefire-report:report
report_exit_code=$?

echo "Test/build exit code: ${test_exit_code}"
echo "HTML report generation exit code: ${report_exit_code}"

if [ "${test_exit_code}" -ne 0 ]; then
  exit "${test_exit_code}"
fi

exit "${report_exit_code}"
```

In a production pipeline, ensure the HTML generation step does not inadvertently re-run tests and that the report plugin reads the generated XML. If `verify` fails before XML exists, HTML may contain no data. Artifact collection should still upload logs and any existing reports.

If the project uses Failsafe, `verify` is the critical phase for applying integration test outcomes. Running a report goal afterward must distinguish Surefire and Failsafe reports; do not assume one HTML report covers both unless the plugin is configured to do so.

## 14. Gradle Example: Preserving Reports When Tests Fail

The Gradle `Test` task configures XML/HTML reports and `ignoreFailures`. Keep default failure propagation on test failures. If the pipeline needs post-processing steps, use CI workflow controls or task dependencies rather than enabling `ignoreFailures` just to grab reports.

Report configuration example:

```kotlin
tasks.test {
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

Example running and capturing exit code in Bash:

```bash
./gradlew test --info 2>&1 | tee gradle-test.log
test_exit_code=$?

echo "Gradle test exit code: ${test_exit_code}"
find . -path "*/build/test-results/*/*.xml" -type f

exit "${test_exit_code}"
```

`set -o pipefail` must be enabled before the pipeline to preserve Gradle failures when output is piped through `tee`. On PowerShell, inspect `$LASTEXITCODE` immediately after `gradlew.bat`.

In multi-subproject builds, inspect reports per module. A module with no tests may generate no XML while other modules generate normal reports. Enforce zero-test policies per mandatory suite/task rather than requiring every module directory to produce XML.

## 15. Example Analysis of a Failing Run

Suppose CI runs `./gradlew :orders:test` and returns exit code `1`. HTML shows one failing test, and XML reports `tests="48"`, `failures="1"`, `errors="0"`, `skipped="2"`.

Investigation workflow:

1. Confirm `:orders:test` actually executed rather than showing `UP-TO-DATE` or `SKIPPED`.
2. Confirm XML and HTML match the job's timestamp/run ID.
3. Open the failing class/test in HTML.
4. Read the `failure` node in XML for message and stack trace.
5. Correlate console logs, application logs, and test evidence from the same run.
6. Check whether the two skipped tests have acceptable justifications.
7. Confirm exit code `1` aligns with the failure count and fail-on-test-failure policy.
8. Archive XML, HTML, logs, and commit/build metadata as defect artifacts.

If HTML instead shows everything passing while exit code is `1`, look for failures in other steps such as report validation, compilation, test worker crashes, or post-test build steps. The exit code reflects the whole command, not solely test assertions.

## 16. Common Report-Reading Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Reading only the exit code | Unknown which tests failed or which phase failed | Read logs together with XML/HTML reports |
| Reading only HTML | Difficult to automate and may miss module/report files | Keep XML as machine-readable artifacts |
| Treating skipped as passed | Overestimates tested coverage | Report skipped separately with reasons |
| Treating exit code `0` as tests having run | Suite may be empty or task skipped | Check discovered/executed counts and task outcomes |
| Running `mvn integration-test` and concluding Failsafe passed | `verify` goal may not have run | Run lifecycle `mvn verify` and inspect Failsafe results |
| Enabling `ignoreFailures` to keep jobs green | Masks test failures | Preserve failure state and upload reports in post-processing |
| Consuming stale XML in workspace | Misreads old results as current run | Clean workspace or verify run ID/timestamps |
| Summing root and child suite counts | Double-counts tests | Aggregate strictly at one XML level |
| Uploading artifacts only on pass | Loses evidence when tests fail | Use upload steps configured to always run after tests |
| Failing to distinguish retries from first-run passes | Masks flaky tests | Store attempt histories and retry metadata |

## 17. Checklist for Reading and Handing Off Test Reports

At the end of a Maven or Gradle run, verify:

- [ ] The right module, task/goal, profile, and filters ran.
- [ ] The exit code was captured immediately after the test process without being overwritten.
- [ ] Build failures are distinguished from test failures.
- [ ] XML reports belong to the right run ID, commit, build, and task.
- [ ] `tests`, `failures`, `errors`, `skipped`, and detail nodes were inspected.
- [ ] Root/child suite counts or retry/shard counts were not double-counted.
- [ ] HTML reports were generated from current XML and open properly.
- [ ] Skipped, aborted, retried, and zero-test outcomes are classified separately.
- [ ] For Maven Failsafe, the lifecycle ran through `verify`.
- [ ] For Gradle, task outcomes are distinguished from per-test statuses.
- [ ] The pipeline preserves XML, HTML, console logs, and evidence even on test failure.
- [ ] Artifact upload steps do not lose the original test exit code.
- [ ] Zero-test and ignore-failure policies are configured per suite.

Reading XML, HTML, and exit codes as three complementary perspectives lets teams evaluate test outcomes accurately. XML supports aggregation and per-test traceability, HTML supports human investigation, and exit codes communicate command status to CI/CD. Cross-checking them against logs, tasks/goals, and actual executed test counts lets teams separate test failures from build failures, catch empty suites or stale reports, and preserve evidence needed for defects and regressions.
