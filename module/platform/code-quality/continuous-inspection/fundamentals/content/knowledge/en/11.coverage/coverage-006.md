# Collecting Coverage Data with Tools Like JaCoCo

Coverage shows which parts of eligible code were executed during test runs. To use this metric in continuous inspection, teams need to collect data from the exact code version, produce readable reports, and feed reports into an analysis system or quality gate. For Java projects, JaCoCo is a popular tool for recording bytecode execution and generating coverage reports.

JaCoCo does not generate tests on its own, nor does it prove tests verify the right behavior. The tool collects execution traces while tests run, then correlates that data with bytecode and source code to compute metrics such as instruction, line, branch, complexity, method, and class coverage. Therefore, the workflow requires complete inputs: compiled code, the JVM running tests with the JaCoCo agent, execution data, matching class files, and source files to generate human-readable reports.

## Coverage data flow from tests to quality gate

A typical collection flow consists of:

1. Check out the exact commit to evaluate.
2. Build the Java code and generate bytecode for the modules to inspect.
3. Attach the JaCoCo agent to the JVM executing tests.
4. Run unit tests, integration tests, or selected test suites.
5. JaCoCo writes execution data to an execution data file, usually with the `.exec` extension.
6. Use the `.exec` file, bytecode, and source to generate XML/HTML reports.
7. Verify the reports are generated completely and belong to the right commit.
8. Pass the XML report to the scanner or quality gate system to read coverage.

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Compile Java to bytecode]
    B --> C[Launch test JVM with JaCoCo agent]
    C --> D[Run unit and integration tests]
    D --> E[JaCoCo writes .exec execution data]
    E --> F[Generate report from .exec, classes, and source]
    F --> G[Verify XML report and scope]
    G --> H[Scanner imports coverage]
    H --> I[Quality gate evaluates new or overall code]
```

Build and test steps may vary depending on Maven, Gradle, or CI configuration. The key rule is that execution data, bytecode, and source must correspond to the exact same code version. Reports generated from stale class files or artifacts from another commit may not accurately reflect current changes.

## How does JaCoCo collect data?

JaCoCo measures coverage at the Java bytecode level. The common approach is on-the-fly instrumentation: a Java agent is loaded into the JVM, monitors classes as they are loaded, and inserts probes to record which bytecode segments executed. Offline instrumentation mode can be used in certain specialized environments, though standard pipelines typically use the agent.

While tests run, the agent records executed probes for instrumented classes. This data is saved as execution data, commonly a `jacoco.exec` file. That file contains information about classes and executed probes; it is not a complete human-readable coverage report.

To generate a report, JaCoCo must match execution data against `.class` files from the exact build. When matching source files and required debug information are present, the tool can map results back to source lines and display covered or missed lines.

### Required inputs

| Input | Role | If missing or mismatched |
|---|---|---|
| Java source code | Provides content and line locations for report display | File names or readable line coverage info may be missing |
| `.class` bytecode | Provides class structure and compiled instructions | Cannot produce accurate reports if classes are missing or from a different build |
| JaCoCo agent | Records probes in the test JVM | No coverage execution data from that JVM |
| `.exec` execution data | Stores executed probes | No data to generate report; empty or mismatched-build files are unusable either |
| Build metadata | Connects modules, source roots, output directories, and dependencies | Modules may be omitted or inputs mapped incorrectly |
| Test report | Shows which tests ran, failed, or were skipped | Hard to tell low coverage caused by unexecuted tests from uncovered code |

JaCoCo requires exact bytecode to match execution data. When a class is recompiled with different content, class IDs can change and old execution data will no longer match. Thus, do not reuse an `.exec` file from a prior build to generate reports with new classes.

### Why must tests run in a JVM with the agent?

Merely adding JaCoCo to the build file does not guarantee all tests are measured. The agent must be attached to the JVM actually executing tests. With Maven Surefire or Failsafe, the JaCoCo plugin typically configures JVM arguments via `argLine`. With Gradle, the JaCoCo plugin integrates with `Test`-type tasks.

If tests run in another JVM, another container, or a custom task that does not receive the agent, those tests may produce no execution data. When a pipeline runs multiple tasks or forks in parallel, verify how each JVM writes data to avoid overwriting or dropping results.

## Understanding JaCoCo counters

JaCoCo provides several counters. They describe different aspects of execution, not different names for the same percentage.

| Counter | Meaning | Interpretation |
|---|---|---|
| Instruction | Executed bytecode instructions vs. total measured instructions | Provides fine-grained bytecode view; can shift if compiler emits different bytecode |
| Line | Source lines with executed instructions vs. total mappable lines | Easy to read in reviews; depends on class debug information |
| Branch | Executed control branches vs. total branches recognized by JaCoCo | Useful for `if` and `switch`; exception handling is not counted as a branch in this counter |
| Complexity | Covered cyclomatic complexity vs. total complexity as computed by JaCoCo | Indicates decision paths not yet executed; not a complete maintainability measure |
| Method | Methods with at least one executed instruction vs. total measured methods | A called method does not mean every branch in the method was tested |
| Class | Classes with at least one executed method vs. total measured classes | Shows whether a class was touched, not the quality of its tests |

JaCoCo computes counters based on available bytecode and metadata. For instance, line coverage needs line number information from the compiler; if debug information is missing, line-level reporting may be incomplete. Branch coverage primarily evaluates branches of `if` and `switch` constructs, not every possible execution path through the program.

### Line coverage

Line coverage is the ratio of lines of code with at least one executed instruction. General formula:

\[
\text{Line coverage} = \frac{\text{Covered lines}}{\text{Total eligible lines}} \times 100\%
\]

For example, if a report has 200 eligible lines and 160 covered lines, line coverage is 80%. This number does not tell how many input variations tested those lines or whether assertions confirmed right outcomes.

A single line can contain multiple bytecode instructions. If some instructions on a line ran while others did not, JaCoCo may show that line in a partially covered state. Thus, colors displayed in the HTML report can convey more detail than an aggregate percentage.

### Branch coverage

Branch coverage reflects the number of executed control branches. For an `if` condition, tests should traverse both true and false branches if both are feasible. For `switch`, recognized branches should be examined accordingly.

Example:

```java
int calculateFee(boolean isPremium, int amount) {
    if (isPremium) {
        return 0;
    }
    if (amount > 1000) {
        return 20;
    }
    return 10;
}
```

Testing only `isPremium = true` leaves the remaining branches uncovered. Tests should include premium customers, regular customers with amount above the threshold, and regular customers with amount at or below the threshold. Achieving branch coverage still does not prove all boundary values and business rules are verified.

### Instruction and complexity coverage

Instruction coverage can change when the compiler or bytecode structure changes, even if source looks nearly identical. It is a detailed counter, though line and branch are usually easier to relate to test design.

JaCoCo's complexity counter is based on cyclomatic complexity derived from bytecode structure. Uncovered complexity can suggest untested decision paths. It should not be interpreted as a direct measure of maintenance difficulty or overall design quality.

## Distinguishing execution data, XML reports, and HTML reports

JaCoCo can produce several output types for different purposes:

| Output | Purpose | Intended consumer |
|---|---|---|
| `.exec` execution data | Stores probe execution data inside the JVM | JaCoCo report task or data merge step |
| XML report | Provides structured data for other tools to import | Scanners, CI, and analytics systems |
| HTML report | Displays covered classes, methods, lines, and branches | Developers and reviewers investigating details |
| CSV report | Provides tabular metrics for processing or aggregation | Custom reporting tools when needed |

Execution data is raw input for creating reports. The XML report is typically the right input for scanners. The HTML report helps human readers find untested areas. Having an `.exec` file does not automatically mean the scanner received coverage; the pipeline still needs to generate the right report format and configure its path.

## Configuring JaCoCo with Maven

With Maven, `jacoco-maven-plugin` is typically configured to attach the agent before tests run and generate the report after the build completes. The example below illustrates a basic `pom.xml` setup:

```xml
<properties>
    <jacoco.version>0.8.13</jacoco.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>${jacoco.version}</version>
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
    </plugins>
</build>
```

`prepare-agent` configures the Java agent for test JVMs supported by Maven plugins. The `report` goal creates reports from execution data and class files after the build. In common Maven configurations, the XML report resides at `target/site/jacoco/jacoco.xml`, and the HTML report resides in the same directory. Paths can change if the project customizes output directories or report configuration.

Run build and tests:

```bash
./mvnw clean verify
```

After `verify` completes, check that the report file exists and is non-empty. If running SonarScanner for Maven in the same pipeline, analysis can run after `verify` has generated the XML report:

```bash
./mvnw clean verify sonar:sonar
```

For SonarScanner, the property commonly used to specify the XML path is:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

The scanner imports data from XML; it does not replace JaCoCo's test execution or report generation steps. Use the property name suited to the project's SonarQube/SonarScanner version and check logs to confirm the report was imported.

### Notes on Maven Surefire and Failsafe

Maven Surefire runs unit tests; Failsafe typically runs integration tests. JaCoCo must be attached to the JVM of each test group the team wants to measure. If Surefire/Failsafe `argLine` configuration is overwritten by another plugin, the agent may not load. In that case, the build may pass tests without generating expected coverage.

If a project sets `forkCount=0`, tests run inside Maven's own JVM and agent arguments passed for forked JVMs may not take effect under default configuration. Use integration suited to the test execution environment and verify execution data is actually generated.

### Checking thresholds with JaCoCo Maven Check

JaCoCo has a `check` goal to evaluate limits on a configured bundle or scope. The example below illustrates a minimum 80% line coverage threshold at bundle level:

```xml
<execution>
    <id>coverage-check</id>
    <goals>
        <goal>check</goal>
    </goals>
    <configuration>
        <rules>
            <rule>
                <element>BUNDLE</element>
                <limits>
                    <limit>
                        <counter>LINE</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.80</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
    </configuration>
</execution>
```

This checks thresholds on JaCoCo's configured scope. It is not by default identical to a quality gate applied solely to new code in an analysis platform. To protect new code, choose an appropriate new-code detection mechanism and configure corresponding conditions in the quality gate tool.

## Configuring JaCoCo with Gradle

Gradle has a JaCoCo plugin integrating with test tasks. Kotlin DSL example:

```kotlin
plugins {
    java
    jacoco
}

jacoco {
    toolVersion = "0.8.13"
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

After running:

```bash
./gradlew clean test
```

Gradle typically saves test task execution data at `build/jacoco/test.exec`, the XML report at `build/reports/jacoco/test/jacocoTestReport.xml`, and the HTML report in `build/reports/jacoco/test/html`. Paths may differ if the project customizes tasks or source sets.

If a project uses multiple test tasks, such as `test`, `integrationTest`, or per-source-set tests, configure the report to pull execution data from all corresponding tasks. Configuring only the default `test` task can omit integration tests or other modules.

### Setting thresholds with Gradle

The `jacocoTestCoverageVerification` task can check coverage thresholds. Kotlin DSL example:

```kotlin
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = "LINE"
                value = "COVEREDRATIO"
                minimum = "0.80".toBigDecimal()
            }
        }
    }
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification)
}
```

Gradle does not automatically wire coverage verification into the `check` lifecycle in every setup, so the example above declares the dependency explicitly. The 80% threshold is only illustrative; choose a threshold fitting the project and measurement scope.

## Collecting coverage in multi-module projects

A Maven or Gradle repository may contain multiple modules with separate sources, class files, and tests. If each module produces separate execution data, the aggregate report must include data from all modules in scope.

With Maven, the `report-aggregate` goal can be used in an aggregation module to generate reports from related modules in the reactor. Exact configuration depends on module relationships and where the aggregator resides. With Gradle, a `JacocoReport` task can be configured to gather execution data and class/source directories from the tasks or projects to include.

When aggregating, ensure:

- Every module is built and tested against the same commit or code snapshot.
- Each module's execution data is included in the aggregate report.
- Class files and source directories match the execution data.
- Two different bytecode versions of the same class are not put into one report.
- Test code, auto-generated code, and third-party libraries are classified per scope policy.
- The report clearly shows which modules are included and which are excluded.

Do not take the simple arithmetic mean of per-module coverage percentages to form a project-wide percentage if module sizes differ. The aggregate percentage should be calculated from total covered units divided by total eligible units for the same counter type. For example, overall line coverage is based on total covered lines and total eligible lines across modules, not an unweighted mean of module percentages.

## Combining unit tests, integration tests, and execution data

Unit tests usually cover small components in isolation; integration tests verify interactions between components; end-to-end tests check user flows across multiple layers. Each test type can contribute execution data for the same codebase if instrumented and aggregated properly.

Teams can collect coverage from multiple test groups, while avoiding these mistakes:

- Running a test group without attaching the JaCoCo agent.
- Generating reports before all required execution data is written.
- Using class files from a different build than the ones executed in tests.
- Unintentionally overwriting execution data across tasks or JVMs.
- Merging data from different commits.
- Double-counting or omitting modules in the aggregate report.

If tests run across multiple JVMs or agents, keep separate execution data files and merge them with JaCoCo tools before generating reports. When merging, all data must match the exact same bytecode. If the same class was compiled differently across jobs, JaCoCo may not merge probes as expected.

Coverage from production environments or external test systems also requires separate evaluation for compatibility, security, and reproducibility. Do not mix execution data of uncertain provenance into a commit's quality gate.

## Verifying reports before scanner ingestion

Producing an XML file is not enough to declare coverage valid. Before passing a report to the scanner, CI should verify several conditions:

1. Report exists at the configured path.
2. File is non-empty and parses as valid XML.
3. Report was generated after tests finished.
4. Source and bytecode used to build the report belong to the exact commit.
5. All required modules appear in the report.
6. Total classes, source files, or counters are not anomalous compared to the prior build without explanation.
7. JaCoCo logs show no class ID mismatch errors or missing execution data.
8. Scanner confirms it imported the report, rather than completing analysis with no coverage.

For XML, inspect the report structure and `package`, `class`, `sourcefile`, and `counter` elements. Do not manually edit values in a report to pass thresholds. If a report is wrong, fix the data-generation step or source configuration.

### Example file check in a pipeline

In PowerShell, you can quickly verify the report exists and has content:

```powershell
$report = "target/site/jacoco/jacoco.xml"

if (-not (Test-Path -LiteralPath $report)) {
    throw "JaCoCo XML report is missing: $report"
}

if ((Get-Item -LiteralPath $report).Length -eq 0) {
    throw "JaCoCo XML report is empty: $report"
}

[xml]$coverage = Get-Content -LiteralPath $report -Raw
if ($null -eq $coverage.report) {
    throw "JaCoCo XML report has no report root element."
}
```

This check confirms only that the file exists, is non-empty, and has a `report` root. It does not prove the report belongs to the exact commit or covers all required modules. CI still needs to check build metadata, JaCoCo logs, and project scope.

## Importing coverage into analysis tools and quality gates

JaCoCo generates coverage reports; the analysis platform uses those reports to display metrics, compare against baselines, and evaluate quality gates. These two responsibilities need separate configuration and verification.

With SonarScanner for Java projects, the typical property is:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

For multi-module projects, multiple XML paths or an aggregate report path can be declared using syntax supported by the scanner version. Prefer a single aggregate report with clear scope if the project needs repository-wide coverage.

The CI flow typically runs build and tests first, generates the XML report, and only then runs the scanner. After analysis, check logs to confirm the report was imported. If the scanner reports the report could not be found, do not interpret coverage as 0 or N/A without verifying the cause.

### Full-code coverage and new-code coverage

JaCoCo reports reflect execution data across configured classes and sources. They do not define the project's new-code policy on their own. The analysis platform can use SCM, baselines, or new-code definitions to compute coverage for changes.

Therefore, teams must distinguish:

- Full-code coverage per the JaCoCo report.
- New-code coverage calculated by the analysis platform using baseline and diff.
- JaCoCo Maven/Gradle check thresholds on a bundle or configured scope.
- Coverage conditions inside the analysis platform's quality gate.

These thresholds can coexist yet do not necessarily measure the same scope. Passing a JaCoCo check task does not guarantee the new-code quality gate passes, and vice versa. Document the scope and data source of each condition.

## High coverage does not mean good tests

Coverage is evidence that code was executed in the tests that ran. It does not directly measure:

- Whether assertions verify the right outcomes.
- Whether tests cover boundary values and error cases.
- Whether tests catch regressions when behavior goes wrong.
- Whether test data represents real-world data.
- Whether security and business requirements are verified.
- Whether tests are stable, isolated, and maintainable.

For instance, a test can invoke a method and execute all lines without asserting the return value. JaCoCo records high coverage while the test barely protects behavior. Another test might thoroughly verify outcomes while covering only one branch; low coverage does not automatically prove that test is poor.

Teams should combine coverage with test reviews, assertion quality, regression tests, mutation testing where appropriate, and other behavioral checks. The goal is to build tests capable of catching bugs, not merely turning lines different colors in an HTML report.

## Causes of wrong or missing coverage

| Symptom | Possible cause | How to check |
|---|---|---|
| No `.exec` file | Agent not attached to test JVM or tests did not run | Check agent config, `argLine`, test tasks, and JVM logs |
| `.exec` exists but report is empty | No probes recorded, class mismatch, or data out of scope | Check class IDs, test JVM, and class files |
| XML not imported by scanner | Wrong path, report not generated yet, or wrong scanner property | Check scanner logs and `sonar.coverage.jacoco.xmlReportPaths` |
| Missing line coverage | Missing debug information, wrong source directory, or class mismatch | Check compiler options and source mapping |
| Some modules lack coverage | Module tests did not run or execution data was not aggregated | Check per-module tasks and aggregate report config |
| Unusual coverage drop | Tests skipped, scope grew, report from different commit, or untested code added | Compare commit, test reports, file lists, and baseline |
| Sudden coverage jump | Files excluded from scope, module unanalyzed, or denominator changed | Check exclusions, source roots, and eligible line counts |
| Unit tests have coverage but integration tests do not | Agent attached to only one JVM group | Check Failsafe config or integration test tasks |
| Results differ between local and CI | Different JDK, build profile, test selection, or dependencies | Compare toolchains, tasks, and build metadata |
| Stale report still imported | Artifact cache or output path not cleaned | Run clean build and bind report to commit/build ID |

Do not fix these issues by excluding entire modules or manually editing reports. First identify which step in the collection chain failed.

## Managing scope and exclusions

JaCoCo allows restricting which classes or packages enter the report. Some code can be excluded from measurement per policy, such as auto-generated code or code outside application scope. However, exclusions directly affect the denominator and can raise coverage without new tests.

When configuring exclusions:

- State the exclusion reason and affected code type clearly.
- Use narrow patterns matching exact packages or classes to exclude.
- Check the actual list of excluded classes after building.
- Do not exclude business code just because it is hard to write tests for.
- Distinguish coverage exclusions from static analysis exclusions.
- Document changes to explain why before-and-after metrics are no longer directly comparable.

If a module is excluded from coverage yet still statically analyzed, dashboards should make the scope difference clear. N/A is appropriate only when measurement genuinely does not apply and evidence exists; a missing report is not a valid reason to exclude.

## Example: Java pipeline collecting coverage from Maven

Suppose a Java service uses Maven, JUnit, and JaCoCo. The goal is to generate an XML report for the scanner to import coverage on every PR.

The pipeline can execute:

1. Check out the PR commit.
2. Use the Maven Wrapper and JDK declared by the project.
3. Run `clean verify` to compile, run tests, and produce JaCoCo reports.
4. Check `target/site/jacoco/jacoco.xml` exists, parses cleanly, and has counters.
5. Save the report as an artifact tied to commit and build ID.
6. Run SonarScanner after the report is created.
7. Check scanner logs confirming the coverage report was imported.
8. Read new-code coverage and other conditions in the quality gate.

If the report does not exist, the pipeline marks the coverage collection step as errored and requires investigation. If the report is valid but coverage is below threshold, that is a failed quality check. The two statuses should be reported separately so developers know whether to fix tests or fix the pipeline.

## Checklist for deploying JaCoCo in CI

- [ ] Pipeline checks out the exact commit and uses the right JDK/toolchain.
- [ ] All modules to measure compile successfully.
- [ ] JaCoCo agent is attached to the JVM running each test group to measure.
- [ ] Unit tests and integration tests run per defined scope.
- [ ] `.exec` execution data is generated and not unintentionally overwritten or missed.
- [ ] Reports are created from execution data and exact class files of the same build.
- [ ] Source directories and debug information are sufficient for line reports.
- [ ] XML report is enabled with a clear path.
- [ ] Report is verified to exist, parse cleanly, and cover all required modules.
- [ ] Scanner is configured with the exact XML path and confirms data ingestion.
- [ ] Full-code coverage is distinguished from new-code coverage.
- [ ] Exclusions have justification, narrow scope, and are reviewed.
- [ ] Quality gate distinguishes missing reports from genuinely insufficient coverage.
- [ ] Reports and logs are tagged with commit/build ID for traceability.

## Conclusion

To collect reliable coverage for Java, teams must attach the JaCoCo agent to test-running JVMs, save execution data, build XML/HTML reports from matching bytecode and source, and feed the XML into the scanner or quality gate. Instruction, line, branch, complexity, method, and class counters reflect distinct execution aspects; no counter proves tests have good assertions or thoroughly verify business rules. When CI validates report completeness, consistency, and scope while distinguishing collection failures from low coverage, teams can use coverage as valuable evidence to improve test quality and govern new code.
