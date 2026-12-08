# Storing Reports for Post-Build Verification and Diagnostics

A build does more than produce a JAR or WAR file. It also generates evidence showing how source code was compiled and tested: which tests ran, which failed, where errors occurred, what code coverage looks like, and which issues quality tools found.

This evidence is commonly stored as HTML reports, XML files, logs, and diagnostic artifacts. If you inspect only the last few terminal lines and discard the entire report directory, the team will struggle to diagnose CI failures, compare builds over time, and prove a change was verified.

Storing reports means configuring the build tool to produce inspectable outputs, knowing exactly where they reside, preserving them after the build completes, and making them accessible to anyone who needs to analyze them. A sound workflow still saves reports when tests fail, because that is usually when reports are most valuable.

## 1. What Is a Build Report?

A **build report** is structured output describing the results of one or more steps in a build. Depending on the tools and plugins, reports can contain:

- Lists of test suites, test cases, and pass/fail/skip statuses.
- Error messages, stack traces, execution durations, and test output.
- Code coverage measurements.
- Warnings or errors from static analysis tools.
- Statistics on compilation, dependency checks, or packaging.
- Task details, execution timings, and build environment metadata.

Common formats:

| Format | Purpose | Characteristics |
|---|---|---|
| HTML | Human reading in a browser | Presents summaries, test links, and failure details |
| XML | Automated processing by CI or other tools | More stable structure for ingesting test results and statistics |
| JSON | Integration with tools or dashboards | Suitable when a plugin provides a clear JSON schema |
| TXT/log | Quick reading and investigation | Often holds messages, stack traces, or line-by-line output |
| CSV | Tabular data analysis | Useful for metrics or structured lists when supported by plugins |

Not every plugin generates every format. Consult plugin documentation and report settings.

## 2. Distinguishing Reports, Logs, and Build Artifacts

These three outputs are related, yet serve different purposes.

**Reports** summarize results in a structure easy to read or ingest into other systems. For example, a test report shows 120 tests passed, 2 failed, and 1 skipped.

**Logs** record the execution narrative. Logs can contain commands, task metadata, compiler messages, stack traces, stdout output, and environment details. Logs are often needed when a report indicates a failure without fully explaining why.

**Build artifacts** are deliverables or files produced for distribution, deployment, or downstream stages—such as JARs, WARs, Docker images, or installers. Test reports do not substitute for application artifacts, and application artifacts do not substitute for test reports.

| Output | Question Answered | Example |
|---|---|---|
| Test report | Which tests ran and what were the outcomes? | HTML, JUnit XML |
| Coverage report | Which lines or branches were executed? | JaCoCo HTML/XML |
| Static analysis report | Which quality rules were violated? | Checkstyle, PMD, SpotBugs reports |
| Build log | Which tasks ran, which command failed, and what was the stack trace? | Gradle/Maven logs |
| Build artifact | What deliverable was produced for distribution? | `application.jar` |

A single build can produce all of these outputs. Store each according to its purpose and required retention period.

## 3. Why Preserve Reports After a Build?

### Investigating Failures After the Pipeline Ends

CI usually runs on ephemeral virtual machines or containers. When a job ends, the workspace may be destroyed. If reports exist only inside that workspace, developers lose the data needed for inspection.

Saving reports as job artifacts lets anyone download them after the pipeline finishes, even after the runner has been torn down.

### Verifying That Changes Were Tested

When reviewing a change, teams can inspect reports to confirm which tests ran, test counts, and exact outcomes. This is especially valuable when a job covers multiple modules or test categories.

### Comparing Across Builds

Reports stored per commit or build number reveal trends: tests slowing down, test counts dropping, coverage shifting, or recurring failure clusters.

### Investigating Intermittent Failures

A flaky test may fail in only a single run. Without saving that run's logs and reports, the team may lose the evidence needed to identify the failure conditions.

### Feeding Downstream Tools

Many CI platforms, quality dashboards, and test management tools parse JUnit XML or other supported report formats. Structured reports automate result visualization.

## 4. Test Reports in Gradle

With the Gradle Java Plugin, the `test` task uses the configured test framework and engine to run tests. The `Test` task generates HTML reports and XML results by default.

For a task named `test`, common default locations are:

```text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        ├── TEST-*.xml
        └── ...
```

- `build/reports/tests/test/index.html`: HTML report for human inspection.
- `build/test-results/test/`: XML test results and related data.

If the task has a different name, such as `integrationTest`, report paths typically use that task name:

```text
build/reports/tests/integrationTest/index.html
build/test-results/integrationTest/
```

Exact paths can change if a project reconfigures `reports` or `binaryResultsDirectory`.

### Configuring Gradle Reports

In `build.gradle` (Groovy DSL):

```groovy
tasks.named('test', Test) {
    reports {
        html.required = true
        junitXml.required = true
    }
}
```

In `build.gradle.kts` (Kotlin DSL):

```kotlin
tasks.named<Test>("test") {
    reports {
        html.required.set(true)
        junitXml.required.set(true)
    }
}
```

Both configurations instruct Gradle to produce HTML and JUnit XML reports for the `test` task. This is usually the right choice when both human readability and automated CI ingestion are needed.

### Configuring Report Locations

You can change the report output directories:

```groovy
tasks.named('test', Test) {
    reports {
        html {
            required = true
            outputLocation = layout.buildDirectory.dir('reports/verification/unit-tests')
        }
        junitXml {
            required = true
            outputLocation = layout.buildDirectory.dir('reports/verification/junit-xml')
        }
    }
}
```

When changing locations, update the paths CI uses to collect artifacts. If CI still looks in `build/reports/tests/test/` while reports moved to `build/reports/verification/unit-tests/`, artifact uploads will miss the files.

## 5. Reading Gradle HTML and JUnit XML Reports

HTML reports typically provide an overview page showing:

- Total tests.
- Passed, failed, and skipped counts.
- Execution duration.
- List of test suites and test cases.
- Error details and stack traces.

JUnit XML is designed for machine parsing. Each XML file normally describes one test suite and its test cases. CI systems read these files to show test results directly in the pipeline UI.

Condensed structure example:

```xml
<testsuite name="com.example.OrderServiceTest"
           tests="3" failures="1" errors="0" skipped="1">
    <testcase name="createsOrder" classname="com.example.OrderServiceTest" />
    <testcase name="rejectsInvalidOrder" classname="com.example.OrderServiceTest">
        <failure message="Expected validation error">
            java.lang.AssertionError: Expected validation error
        </failure>
    </testcase>
    <testcase name="handlesLegacyOrder" classname="com.example.OrderServiceTest">
        <skipped message="Not supported in this environment" />
    </testcase>
</testsuite>
```

This is an illustrative structural example. Actual XML produced by Gradle/test frameworks may include extra attributes, timings, stdout/stderr, or extended elements.

Never directly edit XML generated by a test task. Treat it as run evidence. If another format is needed, create a separate transformation step that preserves the original report.

## 6. Saving Test Logs in Gradle

HTML and XML reports do not always include all console output printed by tests. You can configure `testLogging` so Gradle prints needed events to the console:

```groovy
tasks.named('test', Test) {
    testLogging {
        events 'passed', 'skipped', 'failed'
        exceptionFormat 'full'
        showStandardStreams = true
    }
}
```

These settings display passed, skipped, and failed tests, full stack traces, and test stdout/stderr in the console log.

In Kotlin DSL:

```kotlin
tasks.named<Test>("test") {
    testLogging {
        events("passed", "skipped", "failed")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
        showStandardStreams = true
    }
}
```

Not every project should enable `showStandardStreams = true` for all tests. If tests print heavily, logs can grow huge and obscure important details. Enable it temporarily during investigation or only for a specific test group.

### Increasing Gradle Log Verbosity

Helpful CLI options:

```bash
./gradlew test --stacktrace
./gradlew test --info
```

- `--stacktrace` prints stack traces when the build fails.
- `--info` increases log detail to understand tasks and execution flow.

`--debug` produces very verbose logs. Debug logs can include paths, environment properties, or sensitive data depending on plugins and build logic. Use only when needed, restrict access, and inspect contents before sharing externally.

## 7. Test Reports in Maven Surefire

The Maven Surefire Plugin runs unit tests in the `test` lifecycle phase. Under common default settings, reports are saved in:

```text
target/surefire-reports/
├── TEST-com.example.OrderServiceTest.xml
├── com.example.OrderServiceTest.txt
└── ...
```

- `TEST-*.xml` files contain test results in XML format compatible with many CI systems.
- `.txt` files typically contain output or detailed diagnostics for investigation.

When a test fails, Surefire still usually generates reports for executed tests before Maven exits with a failure code. CI must therefore collect `target/surefire-reports/` even when the Maven command returns a non-zero exit code.

### Configuring Surefire

Example configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
            <configuration>
                <reportsDirectory>${project.build.directory}/surefire-reports</reportsDirectory>
                <printSummary>true</printSummary>
                <trimStackTrace>false</trimStackTrace>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This example sets the report directory explicitly and preserves full stack traces in reports per plugin configuration. Choose a plugin version matching the project's compatibility policy.

If `reportsDirectory` changes, update the artifact path CI collects.

### Running Tests and Inspecting Reports

```bash
mvn test
```

After completion, inspect files inside `target/surefire-reports/`. If the Maven build fails on a test assertion, check the XML and TXT files to see which test case failed and its stack trace.

Inspecting dependencies or plugin configuration is not the purpose of Surefire reports; use separate diagnostic commands such as `mvn help:effective-pom` when checking effective plugin settings.

## 8. Integration Test Reports in Maven Failsafe

Unit tests and integration tests often follow different lifecycles. The Maven Failsafe Plugin is designed to run integration tests in the `integration-test` and `verify` phases.

Reports normally reside in:

```text
target/failsafe-reports/
├── TEST-com.example.OrderApiIT.xml
├── com.example.OrderApiIT.txt
└── ...
```

A typical configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Run:

```bash
mvn verify
```

`verify` runs earlier lifecycle phases, including integration tests and Failsafe's result-checking step. This is the normal way to ensure integration test failures are reflected at the end of the workflow.

Failsafe is designed to let teardown or `post-integration-test` steps execute before declaring build failure due to tests. Therefore, when investigating integration tests, inspect both logs and `target/failsafe-reports/`.

## 9. Coverage Reports with JaCoCo

Test reports show which tests ran and their outcomes. They do not answer how much source code was executed. To measure coverage, Java projects commonly use JaCoCo.

JaCoCo can generate HTML and XML reports. HTML suits developers reviewing package, class, method, line, and branch coverage. XML is commonly ingested by CI or quality analysis platforms.

### Configuring JaCoCo in Gradle

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        html.required = true
        xml.required = true
    }
}
```

With common defaults, reports are generated at:

```text
build/reports/jacoco/test/html/index.html
build/reports/jacoco/test/jacocoTestReport.xml
```

`test` runs first and `jacocoTestReport` uses execution data to generate reports. `finalizedBy` runs the report task after `test` in the configured flow; `dependsOn` expresses that the report task needs test results.

In real projects, inspect the existing task graph and configuration to avoid dependency cycles or unnecessary report runs. If tests fail, verify whether the report task still ran and whether execution data was produced.

### Configuring JaCoCo in Maven

The Maven JaCoCo Plugin is typically configured with `prepare-agent` to attach the Java agent during tests, followed by the `report` goal to generate reports:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.12</version>
    <executions>
        <execution>
            <goals>
                <goal>prepare-agent</goal>
            </goals>
        </execution>
        <execution>
            <id>report</id>
            <phase>verify</phase>
            <goals>
                <goal>report</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Reports typically reside in:

```text
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
```

Adjust the plugin version in the example to match your project's JDK and dependency policy.

### Coverage Does Not Equal Quality

High coverage does not prove tests have strong assertions or that all edge cases were tested. A line of code can execute without any assertion confirming the right outcome. Therefore, read coverage alongside test reports, assertion quality, and other checks.

## 10. Reports from Static Analysis and Quality Tools

Beyond tests and coverage, builds can produce reports from tools such as:

- Checkstyle: coding style and formatting violations.
- PMD: risky or hard-to-maintain code patterns.
- SpotBugs: potential bytecode-level defects.
- Error Prone: extra compile-time checks.
- Dependency analysis: unused dependencies, redundant dependencies, or version issues.

Report paths depend on the plugin, task, module, and configuration. For instance, a plugin might write HTML to `build/reports/checkstyle/` or XML to another directory. Do not hardcode paths based on assumptions; read task/report configuration or logs to find exact locations.

When CI ingests reports, prefer machine-readable formats provided by the plugin. Also retain HTML so developers can open detailed views. Some tools need both intermediate data files and final reports; uploading HTML alone can lose raw data needed for regeneration.

## 11. Reports in Multi-Module Builds

In multi-module builds, each module can run tests and produce its own reports:

```text
commerce/
├── app/
│   └── build/reports/tests/test/index.html
├── domain/
│   └── build/reports/tests/test/index.html
└── infrastructure/
    └── build/reports/tests/test/index.html
```

If CI collects only `app/build/reports/`, results from `domain` and `infrastructure` are missed. Configure artifact paths to include all modules, or generate an aggregated report.

### Aggregated Reports in Gradle

Gradle provides the `test-report-aggregation` plugin to aggregate test results across participating projects. This plugin fits multi-project builds needing a single unified report page rather than forcing reviewers to open every module individually.

Configuration depends on project relationships, test suites, and applied plugins. Declare projects to aggregate according to Gradle's aggregation model and inspect the generated report task. Aggregated reports should improve navigation rather than replacing per-task raw XML when CI or other tools need it.

### Aggregated Reports in Maven

The Maven reactor builds modules in one run, yet Surefire/Failsafe reports are normally still created per module. Reporting plugins or CI mechanisms can aggregate XML files across modules.

When aggregating, preserve module information in report names or metadata so two tests with identical names in different modules are not confused. Also avoid keeping only the aggregated summary while discarding raw per-module reports when teams need detailed diagnostics.

## 12. Saving Reports Even When the Build Fails

This is a critical pipeline design requirement. If the artifact upload step only runs on build success, the most valuable reports are lost precisely when tests fail.

CI should split into two independent parts:

1. Run the build and capture its exit code.
2. Collect diagnostic logs, reports, and artifacts with an always-run condition, even when the build step fails or is canceled as supported by the platform.

Conceptual flow:

```text
Checkout source
      |
      v
Setup JDK and build tool
      |
      v
Run build and tests
      |
      +---- success or failure
      |
      v
Collect reports and logs (always)
      |
      v
Upload artifacts
      |
      v
Publish final job status
```

In GitHub Actions, you can use `if: always()` on the artifact upload step:

```yaml
- name: Run tests
  run: ./gradlew test

- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-reports
    path: |
      **/build/reports/tests/**
      **/build/test-results/**
    if-no-files-found: warn
    retention-days: 14
```

This example shows collecting Gradle reports in GitHub Actions. With Maven, replace the paths with `**/target/surefire-reports/**` and `**/target/failsafe-reports/**`. Syntax and retention limits must follow the CI platform in use.

`if: always()` schedules the upload step even if the previous step failed. However, if a job is forcefully killed, the runner disconnects, or the platform can no longer execute subsequent steps, the upload may still fail to finish. Verify upload outcomes and actual artifacts.

## 13. Choosing Clear Artifact Paths

A common error is CI uploading the wrong directory because the build tool uses a different output location than expected.

Gradle examples:

```text
build/reports/tests/test/index.html
build/test-results/test/TEST-*.xml
build/reports/jacoco/test/html/index.html
build/reports/jacoco/test/jacocoTestReport.xml
```

Maven examples:

```text
target/surefire-reports/TEST-*.xml
target/failsafe-reports/TEST-*.xml
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
```

These paths are common defaults; project or plugin settings can override them. When a pipeline cannot find reports:

- Check task logs to verify whether the task actually ran.
- Check the task/plugin output directory.
- Confirm task or module names.
- Check CI glob patterns.
- Check whether `clean` or a post-build cleanup step deleted reports.

Do not use overly broad patterns like uploading the entire workspace unnecessarily. That can sweep in caches, large data, or files that should not be shared into artifacts.

## 14. Storing Reproducible and Diagnostic Logs

Reports normally tell you what failed; logs explain why. For logs to be useful, preserve context:

- Commit SHA or source revision.
- Build number or pipeline run ID.
- JDK version and vendor.
- Gradle/Maven version and key plugins.
- Operating system or container image.
- Build command and arguments used.
- Failing module/task.
- Start/end timestamps and exit code.

There is no need to dump unrelated machine details. Save factors that can affect results or help reproduce errors.

### Gradle Logs

```bash
./gradlew test --stacktrace --info
```

`--stacktrace` shows the cause of errors; `--info` provides additional execution detail. If deeper logs are required, use `--debug` carefully and inspect contents before saving or sharing.

### Maven Logs

```bash
mvn test -e
```

`-e` prints error stack traces. Maven provides `-X` for debug output:

```bash
mvn test -X
```

Debug output can be very long and, depending on plugins, may contain sensitive property values or paths. Never upload debug logs publicly without inspection and redaction.

## 15. Protecting Sensitive Information in Reports and Logs

Reports and logs can contain more data than expected:

- URLs with tokens or sensitive query parameters.
- Usernames, emails, or customer data inside test fixtures.
- Internal paths and hostnames.
- Environment variables or service configurations.
- Credentials printed by tests when failing.

Before storing artifacts where broad audiences can access them, define access permissions and retention limits. Never put passwords, access tokens, private keys, or real personal data into logs. Tests should use synthetic or anonymized data.

If debug output from a run is needed, redact logs before sharing outside the team. Marking artifacts private does not replace the principle of never logging secrets.

## 16. Retention Policies and Storage Size

Keeping reports indefinitely increases storage usage and cost. Not every artifact type needs the same retention period.

Reference policy:

| Data Type | Suggested Retention | Rationale |
|---|---|---|
| Pull request test reports | 7–14 days | Sufficient for review and recent failure investigation |
| Release build reports | Per release policy | May need correlation with published versions |
| Verbose debug logs | Shorter than regular logs | Large size and potential sensitive data |
| Branch coverage reports | Per quality trend needs | Needed to compare across multiple builds |
| Release build artifacts | Per artifact/release policy | Supports deployment, rollback, or auditing |

These numbers are discussion starters, not universal rules. Organizations should set retention based on operational requirements, cost, security, and compliance rules.

Separate temporary pull-request artifacts from release artifacts. PR reports can have short lifetimes, while release reports and artifacts should be retained longer for traceability.

## 17. Reports When Tests Do Not Run or Builds Fail Early

Not every failed build produces a test report.

Examples:

| Failure Point | Test Report Likely? | Where to Investigate First |
|---|---|---|
| Dependency resolution fails | No, test task did not run | Build logs, repositories, and dependency resolution |
| Compilation fails | Usually no test report for unrun tasks | Compiler output, source files, and toolchain |
| Test assertion fails | Yes, if the test task ran and generated reports | HTML/XML test reports and test logs |
| Test process crashes | Possible partial or incomplete report | Test worker logs, process exit code, and CI logs |
| Job canceled before upload | Reports may exist in workspace but were not saved externally | Runner/job cancellation and artifact upload step |
| Report task fails | Test data may exist while final report is missing | Report task logs and intermediate data |

When CI finds no reports, do not immediately assume the plugin is broken. Determine whether the report-generating task actually ran. If the build stopped at compilation, having no test report is expected.

## 18. Distinguishing Test Reports from Test Results

A test task may generate intermediate result data, which a reporting task later converts into HTML or XML. Uploading only HTML can omit raw data needed by an aggregator tool. Uploading only XML still leaves developers wanting HTML for quick browsing.

In Gradle, the `Test` task exposes properties for reports and binary results. In Maven, Surefire/Failsafe write reports per plugin settings. Keep:

- Human-readable reports.
- Structured results for CI ingestion.
- Diagnostic logs.
- Coverage or analysis data when needed.

Not every project needs every output on every job. Choose based on the questions you need answered and storage cost.

## 19. Automating Report Collection in Gradle

In multi-module builds, reports can be gathered into an easy-to-collect location. However, avoid manually copying everything after every task if Gradle's report aggregation or plugin output providers already handle it.

If a packaging task is needed for CI to download reports, declare inputs from report task outputs and a dedicated archive output. Conceptual example:

```groovy
tasks.register('packageVerificationReports', Zip) {
    from(layout.buildDirectory.dir('reports'))
    from(layout.buildDirectory.dir('test-results'))
    archiveFileName = 'verification-reports.zip'
    destinationDirectory = layout.buildDirectory.dir('distributions')
}
```

This is a simple single-project example. In multi-project builds, pull outputs from each subproject or use report aggregation; never assume every report sits under the root project's build directory.

If a packaging task runs in the pipeline, ensure test and report tasks have finished first. Declare explicit dependencies on report-producing tasks or structure lifecycles properly rather than relying on accidental execution order.

## 20. Investigating a Failed Test Using Reports

Suppose CI reports that `:orders:test` failed. An investigation workflow:

1. Open `orders/build/reports/tests/test/index.html` for an overview.
2. Locate the failing test case and read the assertion message.
3. Open the stack trace to pinpoint the code line and cause.
4. Inspect the corresponding XML in `orders/build/test-results/test/` if machine-readable data or CI integration is needed.
5. Read task/test worker logs for output printed prior to failure.
6. Record the commit, JDK, Gradle version, and invoked command.
7. Reproduce the specific test or suite in an equivalent environment.
8. After fixing, rerun and compare the new report against the failing run's report.

If a failure occurs only in CI, preserve both the reports and runtime environment details. A test can depend on timezone, locale, filesystem case sensitivity, test ordering, ports, environment variables, or external data. A report alone may be insufficient to reproduce without environment context.

## 21. Investigating Flaky Tests

A flaky test passes sometimes and fails other times under seemingly identical conditions. Reports and logs from individual runs are essential evidence for comparison.

Save:

- Test name and test suite.
- Timestamp and build/run ID.
- Retry count if supported by the framework or plugin.
- Stack trace and assertion message.
- Test output prior to failure.
- JDK version, OS, and execution settings.
- Parallel test execution details if applicable.

Never store only the final result after retries. If a test fails first and passes on the second attempt, the final status may be success yet the initial failure remains an important signal. Check whether plugins/frameworks export retry info and whether CI retains reports from those attempts.

## 22. Reports and Evidence for a Release

For release builds, link reports directly to the released artifact. An evidence bundle might look like:

```text
release-1.4.0/
├── application.jar
├── build-info.txt
├── test-reports/
│   ├── unit-tests.xml
│   └── integration-tests.xml
├── coverage/
│   ├── index.html
│   └── jacoco.xml
└── logs/
    └── build.log
```

`build-info.txt` can record the commit SHA, build number, JDK, build tool version, and build timestamp. Ensure this metadata contains no secrets.

Saving reports alongside artifact metadata helps teams answer which commit produced an artifact, in which environment, and which checks it passed. Release systems may store reports separately, yet need clear links to the artifact's version or digest.

## 23. Common Errors When Storing Reports

| Issue | Possible Cause | Resolution |
|---|---|---|
| CI cannot find HTML reports | Wrong glob or customized output directory | Check report configuration and actual output paths |
| Tests failed yet no report exists | Test task never ran, process crashed, or report task did not finish | Inspect logs and task statuses |
| Reports cover only one module | Artifact path points to a single build directory | Collect across all modules or create an aggregated report |
| Upload runs only on build success | Upload step lacks a failure-run condition | Use CI's always/always-run mechanism |
| XML uploaded yet CI displays no tests | Wrong format or pattern mismatch | Check XML schema and paths |
| Stale reports picked up by mistake | Reused workspace and uncleaned outputs | Clean outputs safely or separate by build run |
| Logs are huge | Standard streams/debug enabled for all tests | Limit log verbosity and turn on details only when needed |
| Artifacts contain secrets | Tests or plugins printed sensitive configs | Redact, use synthetic data, and restrict access |
| Cannot compare across builds | Missing commit/build metadata or overly short retention | Store metadata and set suitable retention |

## 24. Process for Setting Up Report Storage on a New Project

When setting up a project's build, follow these steps:

1. Identify steps needing evidence: unit tests, integration tests, coverage, static analysis, and build logs.
2. Enable HTML reports for human inspection and XML/machine-readable formats for CI.
3. Confirm actual output directories for every task and every module.
4. Run a passing build to verify reports generate and contain data.
5. Run a controlled failing test case to confirm reports are still generated.
6. Configure CI to collect reports even when the build fails.
7. Inspect downloaded artifacts to confirm all files are present, HTML opens cleanly, and XML is recognized by CI.
8. Set retention by artifact type and retention needs.
9. Verify logs and reports contain no secrets or real sensitive data.
10. Record commit, JDK, build tool, and build run ID to support reproducibility.

## 25. Post-Build Diagnostic Checklist

When a build finishes or fails, check:

- Did the build stop at dependency resolution, compilation, tests, or reporting?
- Did the report-generating task actually run?
- Which directories store HTML and XML outputs?
- Did CI upload artifacts when the job failed?
- Are reports present for all modules and all test suites?
- Do logs include required stack traces and output?
- Do coverage and static analysis reports match the same commit and build run?
- Is metadata present for JDK, build tool, OS, and commit SHA?
- Could artifacts be deleted or overwritten by another build run?
- Are access permissions and retention periods appropriate?

Storing reports after a build turns test and quality outcomes into inspectable evidence. Both Gradle and Maven generate test reports in default directories; JaCoCo and analysis plugins add coverage and quality evidence. When CI consistently collects these outputs—even when builds fail—teams can investigate defects using real data rather than guessing from a single final line in the terminal.
