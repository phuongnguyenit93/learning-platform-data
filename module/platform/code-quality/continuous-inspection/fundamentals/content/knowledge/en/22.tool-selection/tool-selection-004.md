# Role of JaCoCo in Providing Code Coverage Data

Within **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, teams integrate continuous code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. For a quality gate to evaluate coverage, the pipeline needs a data source indicating which parts of the code were executed during testing. For Java projects running on the JVM, **JaCoCo** is a standard tool for collecting and exporting that coverage data.

JaCoCo does not generate tests and does not determine test quality. It instruments bytecode in the JVM, records probes executed while the program runs, and combines execution data with class files to generate coverage reports. Reports can be read directly by developers or imported into a code quality analysis platform to compute metrics and evaluate a Quality Gate.

Using JaCoCo properly requires understanding three core components: **execution data** collected during test runs, **class files** matching that run, and **source files** used to map results back to source lines. If a report lacks data, uses mismatched class files, or belongs to a different revision, coverage may be wrong or fail to generate. This lesson explains JaCoCo's role, coverage counters, Gradle and Maven integration, feeding XML reports into CI, key limitations, and tool selection criteria.

## 1. What Part Does JaCoCo Play in Continuous Inspection?

JaCoCo is a Java Code Coverage library and toolset. It supplies data on which bytecode or source code was executed during program runs. In a continuous inspection workflow, JaCoCo typically performs three tasks:

1. Collecting execution data while tests run on the JVM.
2. Generating reports from execution data and class files.
3. Supplying reports to developers, CI, or a code quality analysis platform.

JaCoCo is usually integrated with the build tool rather than invoked manually by developers on every test run. Gradle and Maven offer plugins to attach the Java agent, collect data, generate reports, and optionally verify local coverage thresholds.

### 1.1. JaCoCo's Position in the Inspection Chain

~~~mermaid
flowchart TD
    A["Source code and tests"] --> B["Gradle / Maven build"]
    B --> C["JVM runs tests with JaCoCo agent"]
    C --> D["Execution data"]
    B --> E["Compiled class files"]
    A --> F["Source files"]
    D --> G["JaCoCo report generation"]
    E --> G
    F --> G
    G --> H["HTML / XML / CSV report"]
    H --> I["Developer review and CI artifacts"]
    H --> J["Scanner imports coverage"]
    J --> K["Quality metrics and Quality Gate"]
~~~

JaCoCo supplies coverage data; the scanner or quality platform analyzes other rules and evaluates overall policy. Do not mistake JaCoCo for a static analyzer or quality gate engine.

### 1.2. What JaCoCo Does Not Replace

| Need | Does JaCoCo Handle It? | Tools or Steps Typically Needed |
|---|---|---|
| Measuring code executed during test runs | Yes | JaCoCo agent and report |
| Generating unit tests | No | JUnit, TestNG, or suitable test frameworks |
| Verifying assertions match business logic | No | Test design, reviews, and acceptance tests |
| Detecting code smells or potential bugs | Not its primary goal | Static analysis such as SonarQube, SpotBugs, PMD |
| Detecting duplication | Not its primary goal | Duplication analyzer |
| Evaluating overall Quality Gate | No | Platform managing quality profiles and quality gates |
| Measuring coverage of JVM tests | Yes | Proper agent and test task configuration |
| Inspecting native code or non-JVM systems | Not directly | Platform-specific coverage tools |

JaCoCo is one data source in an inspection system. Coverage is one perspective on testing, not proof that code is bug-free.

## 2. How JaCoCo Collects Coverage Data

JaCoCo operates on compiled bytecode. In its standard mode, the JaCoCo Java agent is loaded into the JVM when tests or the application run. The agent instruments class bytecode by inserting probes to record execution flow.

### 2.1. From Source Code to Execution Data

High-level workflow:

1. Java source is compiled into `.class` files.
2. The JVM launches tests with the JaCoCo agent.
3. When a class loads, the agent instruments its bytecode using JaCoCo's mechanism.
4. Tests invoke methods and traverse branches; corresponding probes are marked executed.
5. JaCoCo saves execution data, typically to an `.exec` file.
6. The report task reads execution data, class files, and source files.
7. JaCoCo generates HTML, XML, or CSV reports as configured.

For example, a test calls a fee calculation method and traverses the urban zone branch. JaCoCo records that the probe along that path executed. If the remote zone branch is never exercised by tests, the corresponding branch is reported as uncovered.

### 2.2. Instrumentation Without Modifying Source Code

JaCoCo typically instruments bytecode when classes load into the JVM, so developers do not insert coverage counters into methods. The agent observes execution and records data per class.

This has several implications:

- Source code stays untouched.
- The build must produce class files matching the source revision.
- The test JVM must be configured to load the agent.
- Custom classloaders or special packaging can affect instrumentation.
- Coverage data must be flushed and read back by the report task.

JaCoCo also supports offline instrumentation for environments where a Java agent is inconvenient. That requires an explicit pre-run instrumentation step and careful class file management; most typical projects can start with agent mode.

### 2.3. Execution Data Is Not a Complete Report

An `.exec` file stores execution data by class and probe. It is neither a human-readable HTML report nor does it contain all source details needed to display code lines.

To generate a report, JaCoCo needs:

- Execution data from the test run.
- Original class files compiled from the same source revision matching the bytecode that ran. If using offline instrumentation, keep the original uninstrumented class files per JaCoCo's workflow for report generation; do not accidentally feed instrumented class files into analysis.
- Matching source files to map line numbers.
- Package, module, and filter configurations if any.

If class files change after tests run, class IDs may no longer match execution data. Report generation may then drop data or report mismatches. Therefore, generate reports before rebuilding or replacing class files with another revision.

### 2.4. Debug Information and Source Line Mapping

JaCoCo measures bytecode, yet source line reports rely on line number metadata written by the compiler into class files. If compiled without appropriate debug information, line-level reporting may be missing or incomplete.

Ensure the build emits class files with line number metadata per compiler configuration. Source files passed to reporting must also match the class file version. Never pair class outputs from a new commit with a source checkout from an older commit.

## 3. JaCoCo Coverage Counter Types

JaCoCo offers multiple counters describing different dimensions of execution coverage. Each counter tracks **covered** and **missed** items. Coverage percentages are computed from those items, and not all counters share the same unit.

### 3.1. Instruction Coverage (C0)

Instruction coverage measures executed bytecode instructions. This granularity is closer to bytecode than source lines.

For example, a single Java line may compile into several bytecode instructions. Part of those instructions might execute while others remain unexecuted, causing instruction coverage and line coverage to differ.

Instruction coverage is useful for low-level execution visibility, though developers typically rely on line and branch coverage to locate untested code areas.

### 3.2. Branch Coverage (C1)

Branch coverage measures control branches in `if` and `switch` constructs as defined by JaCoCo. It shows whether tests traversed decision paths.

Example:

~~~java
public String shippingZone(boolean remote) {
    if (remote) {
        return "REMOTE";
    }
    return "LOCAL";
}
~~~

There are two logical branches:
- `remote == true`.
- `remote == false`.

If tests only call with `true`, one branch is covered and the other remains uncovered. Line coverage may look relatively high because lines inside the branch partially executed, yet branch coverage reveals an untested decision path.

JaCoCo does not count exception handling as a branch in its branch counter. Hence, branch coverage does not represent every possible execution path in a program.

### 3.3. Line Coverage

Line coverage measures whether a source line has at least one executed instruction, based on line number metadata in class files.

A single line can hold multiple expressions or instructions. If one instruction on the line executes, the line can be counted covered even if another sub-expression on that same line was never tested across all cases.

Line coverage is easy to read and helpful for spotting unexecuted code. However, it does not fully reflect branches or boundary conditions.

### 3.4. Method Coverage

Method coverage tracks whether a method was executed. A method counts as covered when at least one instruction within it executes per JaCoCo's definition.

Method coverage helps spot methods never invoked by tests. Still, a method can be marked covered by a single call with trivial data while critical internal branches remain untested.

### 3.5. Class Coverage

Class coverage indicates whether a class was executed per JaCoCo's counter. A class counts as covered when at least one method in the class executes.

Class coverage gives an overview, yet is insufficient to conclude all behaviors of a class were tested.

### 3.6. Complexity Counter

JaCoCo reports cyclomatic complexity at method, class, or package level. This metric derives from control structures and branch counts per JaCoCo's model.

Cyclomatic complexity helps identify methods with many independent paths to consider in tests. It is not cognitive complexity and does not directly measure human readability.

### 3.7. Counter Summary

| Counter | What It Measures | Testing Question It Helps Answer |
|---|---|---|
| Instructions | Executed bytecode instructions | Are any bytecode instructions unexecuted? |
| Branches | Traversed `if` and `switch` branches | Have decision paths been tested? |
| Lines | Source lines with an executed instruction | Which lines have not executed? |
| Methods | Executed methods | Are any methods never called in tests? |
| Classes | Executed classes | Are any classes completely absent from test flows? |
| Complexity | Cyclomatic complexity from control flow | How many paths should a method consider? |

Not every counter carries equal meaning across all bytecode or JVM languages. Interpret reports according to the exact metric and JaCoCo version in use.

## 4. How Is Coverage Calculated?

For a given counter, JaCoCo reports covered and missed items. Coverage percentage is typically computed as:

\[
\text{Coverage} =
\frac{\text{Covered items}}
{\text{Covered items} + \text{Missed items}}
\times 100\%
\]

For example, if a module has 800 covered lines and 200 missed lines:

\[
\frac{800}{800 + 200} \times 100\% = 80\%
\]

This is line coverage when numerator and denominator are line counters. Using instruction or branch counters yields different units and percentages.

### 4.1. Coverage Is Not Test Count

A suite of 200 test cases does not necessarily achieve higher coverage than a suite of 20 cases. One test can exercise many paths, whereas many tests might repeatedly exercise the exact same path.

Coverage measures executed code, not the number of tests.

### 4.2. High Coverage Does Not Prove Strong Assertions

Example:

~~~java
@Test
void calculatesRefund() {
    refundService.calculate(100, 20);
}
~~~

This test invokes the method and covers its lines, yet never verifies the returned value is correct. A concrete assertion is needed to test expected behavior:

~~~java
@Test
void calculatesRemainingRefundAmount() {
    assertEquals(80, refundService.calculate(100, 20));
}
~~~

Even with assertions, tests still need to cover edge cases, invalid inputs, and critical branches. Coverage is a signal pointing to unexecuted code, not complete proof of correctness.

### 4.3. Branch Coverage Complements Line Coverage

Suppose a method has an `if/else` condition. A test taking the `true` path may execute most lines in the method, leaving the `false` branch untested. Line coverage may not expose that gap as clearly as branch coverage.

For critical business logic, inspect both line and branch coverage when tools and reports support them.

### 4.4. 100% Coverage Is Not Always Meaningfully Achievable

Some lines or branches are hard to exercise in standard tests, such as:
- Defensive code triggered only under exceptional environment failures.
- Integrations depending on external systems.
- Startup or shutdown glue code.
- Generated or framework code.
- Branches unreachable under proven invariants.

Verify each case specifically and justify exclusions or appropriate test designs. Do not exclude code wholesale merely to hit a target percentage.

## 5. Three Components Required to Generate a JaCoCo Report

A reliable report requires consistency across execution data, class files, and source files.

### 5.1. Execution Data

Execution data is typically recorded in `.exec` files. It holds probe execution data for the corresponding classes.

Sources may include:
- Unit tests.
- Integration tests.
- Functional tests running on the JVM.
- An application run configured with the JaCoCo agent.

If merging coverage across multiple test tasks, ensure each task produces distinct execution data or merges data in a supported manner.

### 5.2. Class Files

Class files must match the bytecode executed when execution data was collected. Rebuilding after tests in a way that alters class files can break report matching.

Avoid:
- Running tests on commit A and reading class files from commit B.
- Using caches containing class files mismatched with current source.
- Modifying build outputs between test execution and report generation.
- Mixing execution data from incompatible class versions.

### 5.3. Source Files

Source files allow reports to display filenames, packages, and source lines. Sources must match class files and carry line number metadata.

When sources are generated, transformed, or compiled in multiple stages, verify the source paths used by the report task. Misconfigured mappings cause reports to display only classes or mismatched lines.

### 5.4. Consistency Verification

Before publishing a report, confirm:
- Execution data comes from the current pipeline run.
- Class files belong to the exact commit.
- Source files belong to the same revision.
- The report task reads the right class directories.
- No stale data is mixed in.
- The report has valid content and counters.

## 6. Report Formats and Usage

JaCoCo supports common report formats:

- **HTML:** suited for developers to open and inspect packages, classes, methods, lines, and branches directly.
- **XML:** suited for automated ingestion by CI or analysis platforms.
- **CSV:** convenient for tabular processing or aggregation.

Projects commonly generate HTML for human review and XML for machine integration. Do not assume every platform supports CSV or shares the same report path property.

### 6.1. HTML Reports

HTML reports help developers:
- Browse packages and classes.
- Identify covered and uncovered lines.
- View executed branches.
- Drill down into low-coverage methods.
- Investigate code untouched by tests.

HTML reports are frequently archived as CI artifacts so reviewers can inspect them after a pipeline finishes.

### 6.2. XML Reports

XML is the standard format for integration with other tools. Scanners can read XML reports to import coverage instead of running tests themselves.

Verify:
- Which XML schema/format the platform supports.
- The property path matching the scanner version.
- That reports are generated before the scanner runs.
- That source mappings align.
- That reports belong to the right project and commit.

### 6.3. CSV Reports

CSV can help custom analysis, such as aggregating coverage by package or module. However, when importing into a quality platform, use officially supported formats. Never convert CSV into derived numbers and treat them as raw reports.

## 7. Integrating JaCoCo with Gradle

Gradle provides the JaCoCo plugin. It attaches the agent to `Test` tasks and provides tasks to generate reports or verify coverage.

### 7.1. Applying the Plugin

Kotlin DSL example:

~~~kotlin
plugins {
    java
    jacoco
}

repositories {
    mavenCentral()
}

tasks.test {
    useJUnitPlatform()
}
~~~

Applying the JaCoCo plugin exposes configuration extensions and related tasks. Manage plugin/tool versions in build logic per project policy and check compatibility with the JDK and Gradle Wrapper.

### 7.2. Generating XML and HTML Reports

Example:

~~~kotlin
tasks.jacocoTestReport {
    dependsOn(tasks.test)

    reports {
        xml.required.set(true)
        html.required.set(true)
        csv.required.set(false)
    }
}
~~~

`jacocoTestReport` generates reports from execution data and class/source inputs. In many Gradle configurations, the report task does not automatically depend on the test task; declaring `dependsOn(tasks.test)` ensures tests are scheduled when requesting the report.

The default report path is typically under `build/reports/jacoco/`, though it can vary by project, task, or configuration. Verify the actual output file after running.

### 7.3. Binding Reports to `check`

You can make `check` depend on the report:

~~~kotlin
tasks.check {
    dependsOn(tasks.jacocoTestReport)
}
~~~

Then run:

~~~bash
./gradlew clean check
~~~

The task graph should show tests and reporting executing in proper order. If a project has multiple test tasks, such as unit and integration tests, specify which tasks supply data to the report.

### 7.4. Verifying Coverage Thresholds Locally

Gradle's JaCoCo plugin provides `jacocoTestCoverageVerification` to enforce configured coverage rules.

Illustrative example:

~~~kotlin
tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)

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
~~~

The 80% threshold is illustrative only. Teams must pick thresholds based on baselines, module types, and risk. Also confirm that the coverage verification task uses the exact same execution data and class files as reporting.

### 7.5. Running Reports and Checking the Task Graph

Useful commands:

~~~bash
./gradlew test
./gradlew jacocoTestReport
./gradlew jacocoTestCoverageVerification
./gradlew check --dry-run
~~~

`--dry-run` shows which tasks are scheduled without executing them. After execution, verify the report path and XML contents. Do not treat a task's presence in a build file as proof it ran in CI.

## 8. Integrating JaCoCo with Maven

JaCoCo provides a Maven plugin with goals for collecting execution data, generating reports, verifying coverage, and aggregating reports.

### 8.1. `prepare-agent`

The `prepare-agent` goal configures the JaCoCo Java agent for the test process via a JVM argument property, typically consumed by Maven Surefire.

Compact configuration example:

~~~xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>prepare-agent</id>
      <goals>
        <goal>prepare-agent</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Note that if the POM already configures `argLine` for another agent or JVM option, preserve required parameters so `prepare-agent` does not overwrite existing flags or vice versa.

### 8.2. Generating Reports at `verify`

You can bind the `report` goal to the `verify` phase:

~~~xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>report</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Running:

~~~bash
mvn -B clean verify
~~~

Maven executes phases leading up to `verify`, running tests and generating the report in the bound phase. Inspect the effective POM and logs to confirm the plugin execution applies to intended modules.

### 8.3. Checking Thresholds with the `check` Goal

The JaCoCo Maven plugin provides the `check` goal to compare counters against configured rules. Bind it to `verify` to fail the build when coverage falls short of policy.

Conceptual example:

~~~xml
<execution>
  <id>coverage-check</id>
  <phase>verify</phase>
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
~~~

The 0.80 threshold is illustrative. Before enforcing, determine element scope, counter, and calculation method per module. Avoid applying a single global threshold across modules with different baselines or responsibilities without justification.

### 8.4. Integration Tests and Multiple Execution Data Files

If a project uses Maven Failsafe for integration tests, configure the JaCoCo agent for the integration-test process and generate corresponding reports. The plugin offers dedicated goals such as `prepare-agent-integration` and `report-integration`.

If unit and integration tests produce two separate execution data files, they may need merging before generating an aggregated report. Clarify whether the report represents:
- Unit test coverage only.
- Integration test coverage only.
- Combined coverage from both suites.

Never merge reports without stating scope explicitly, as readers might misinterpret which tests exercised the code.

## 9. Multi-Module Builds and Aggregated Reports

Java projects often span multiple modules. Each module can have its own tests, class files, and execution data. Project-level reporting must aggregate sources accurately.

### 9.1. Why Aggregation Is Needed

Suppose a project has `domain`, `application`, `infrastructure`, and `api`. Generating a report solely in the root module without aggregation configuration may omit classes and execution data from submodules. Overall coverage would then misrepresent the whole project.

### 9.2. Gradle Multi-Project Builds

Gradle offers the JaCoCo Report Aggregation plugin to combine data across dependent subprojects using appropriate configurations. Depending on structure, the aggregated report task can live in a reporting subproject.

Determine:
- Which modules produce test execution data.
- Which modules provide class files.
- Which modules contain sources.
- Which test suites enter aggregation.
- Whether all modules use the same tool version.
- Whether any module has no source or should be excluded from coverage.

Do not average module coverage percentages to derive overall coverage. Given numerators and denominators, sum the underlying counts and recompute the ratio.

### 9.3. Maven Multi-Module Builds

The Maven JaCoCo plugin provides the `report-aggregate` goal to produce an aggregated report for multi-module projects according to reactor and dependency configurations.

Verify:
- Parent POM and module list.
- Whether all modules participate in the reactor build.
- Whether execution data is collected in the right modules.
- Whether class/source directories are resolved.
- Which modules should be excluded and why.
- Whether the aggregate report runs before the scanner executes.

### 9.4. Weighted Aggregation Example

| Module | Lines to Cover | Covered Lines | Coverage |
|---|---:|---:|---:|
| domain | 100 | 90 | 90% |
| application | 300 | 240 | 80% |
| infrastructure | 600 | 420 | 70% |
| Total | 1,000 | 750 | 75% |

Total coverage is:

\[
\frac{90 + 240 + 420}{100 + 300 + 600}
\times 100\% = 75\%
\]

The unweighted average of 90%, 80%, and 70% is 80%, which is not the ratio over total lines. Aggregated reporting computes totals from underlying counts rather than unweighted percentage averages.

## 10. Feeding JaCoCo XML into Continuous Inspection

Code quality platforms typically require XML reports to import coverage. The scanner does not need to run tests or instrument code itself; it reads reports produced during the build step.

A reference pipeline:

1. Check out the exact commit.
2. Set up the JDK and Gradle/Maven Wrapper.
3. Run tests with the JaCoCo agent.
4. Generate the XML report.
5. Verify the report exists and is valid.
6. Publish the report as an artifact if the scanner runs in another job.
7. Invoke the scanner with the property pointing to the report path.
8. Wait for analysis completion.
9. Read coverage and Quality Gate status for that exact analysis.
10. Publish PR status.

### 10.1. Common Report Paths

For Gradle, the default path typically looks like:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

For Maven, the default path typically looks like:

~~~text
target/site/jacoco/jacoco.xml
~~~

These are only common defaults. Multi-module setups, task names, custom report output settings, or aggregation can change paths. Always inspect the actual files produced in CI.

### 10.2. Scanner Configuration

A scanner property points to the JaCoCo XML report. The exact property name depends on the platform and scanner version. For SonarQube's Java analyzer, the standard property is `sonar.coverage.jacoco.xmlReportPaths`.

Illustrative example:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

For Maven, the path may be:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Never configure an example path without confirming the report task writes there. If the report is missing, the scanner may finish source analysis without coverage data; check import logs and never treat missing coverage as 0% or Passed.

### 10.3. XML Reports Must Belong to the Exact Revision

Reports derive from class files and sources of a specific revision. If the scanner analyzes a different revision, coverage mappings can be inaccurate or mismatched.

In multi-job CI pipelines:
- Tag artifacts with pipeline run ID and commit SHA.
- Publish XML reports from the test job.
- Download the exact artifact in the scanner job.
- Never fetch the "latest" artifact on a branch.
- Do not rebuild sources between steps in a way that alters class files without regenerating reports.

### 10.4. Missing Reports Must Be Handled as Missing Evidence

If coverage is a mandatory condition:
- Report does not exist → Missing.
- Report is empty or fails parsing → Invalid.
- Report belongs to a different commit → Invalid.
- Analysis is still running → Pending.
- Measured coverage is below threshold → Failed.
- Measured coverage meets threshold → Passed.

Never default coverage to 0 or N/A simply because the scanner could not locate the report. N/A is valid only when the metric genuinely does not apply under policy.

## 11. JaCoCo in PRs and New Code

JaCoCo collects coverage per test run. Identifying New Code belongs to the analysis platform and baseline—JaCoCo itself does not decide which lines are new.

A PR workflow may:
- Run tests across the module and generate an Overall coverage report.
- Send the report to the scanner.
- Have the scanner compare source against the baseline and calculate New Code coverage if supported by the platform.

JaCoCo supplies raw coverage input; the platform determines how metrics map to New Code or Overall Code.

### 11.1. Do Not Confuse Report Coverage with New Code Coverage

A JaCoCo XML report can hold coverage for the entire class scope in that run. The scanner uses source diffs and baselines to compute New Code metrics as supported by the platform.

Therefore:
- Do not manually strip the XML report by diff if the scanner already computes New Code.
- Do not take the Overall percentage and label it New Code coverage.
- Document the baseline and scope clearly.
- Verify the scanner receives accurate PR metadata and SCM history.

### 11.2. Tests for Modified Lines

A modified legacy line can fall under New Code depending on platform rules. Tests must cover new or modified logic so New Code coverage accurately reflects the change.

If a PR modifies a condition without testing the new branch, New Code coverage can be low even while Overall coverage remains high. This signals that tests should be added for the change.

### 11.3. New Code Gate and Overall Trend

A PR Quality Gate may focus on New Code coverage, while dashboards track Overall coverage. These two figures can differ and should be reported separately.

Example:
- New Code coverage: 92%.
- Overall coverage: 68%.

A PR can pass the gate per policy while the codebase still holds legacy test debt. Teams must maintain plans to improve Overall coverage rather than assuming the entire project has reached 92%.

## 12. Limitations to Understand When Reading JaCoCo Reports

### 12.1. Coverage Does Not Prove Correctness

JaCoCo only shows which code executed. It does not know whether business outputs are correct, assertions are strong enough, or tests actually catch defects.

A test can execute every line without verifying outputs. Coverage must therefore accompany strong test quality and reviews.

### 12.2. Coverage Does Not Guarantee All Input Combinations

A multi-condition function has many input combinations. Branch coverage shows whether control branches were traversed per the counter, not whether every input combination, state, or interaction was tested.

For critical logic, design tests using equivalence partitions, boundary values, state transitions, or property-based testing where appropriate.

### 12.3. Branch Coverage Does Not Cover Every Flow Type

JaCoCo's branch counter focuses on `if` and `switch` branches as defined by the tool; exception handling is not counted as a branch. Thus, branch coverage should not be interpreted as the percentage of all possible runtime paths.

### 12.4. Auto-Generated and Framework Code

Bytecode may contain classes, methods, or instructions produced by compilers, frameworks, or generators. JaCoCo provides certain filters for compiler-generated structures, though filter coverage depends on versions and bytecode patterns.

To exclude auto-generated code from reports, use narrowly scoped exclusion rules and check their impact on source scope. Avoid excluding entire packages just to make reports look cleaner.

### 12.5. Code Running Outside JVM Tests

JaCoCo does not directly measure:
- Native code.
- JavaScript executing in browsers.
- Code running on incompatible runtimes.
- Uninstrumented external system behavior.

If an application spans multiple languages or runtimes, use dedicated coverage tools per runtime and establish explicit aggregation rules.

### 12.6. Forked JVMs and Separate Processes

If a test runner forks a separate JVM or the system under test runs in another process, ensure the JaCoCo agent is passed into the target JVM. If the agent is attached only to the main test process, coverage from child processes will be missing.

Check:
- JVM arguments.
- Surefire/Failsafe fork configuration.
- Test containers or integration environments.
- Which process writes execution data files.
- How multiple `.exec` files are merged.

## 13. Common Errors and Investigation Guide

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No `.exec` file produced | Agent not loaded or tests did not run | Check JVM args, test task, and logs |
| `.exec` exists but report shows no coverage | Class files mismatch execution data | Compare class output and revision |
| HTML report exists but XML is missing | XML report not enabled | Check report configuration |
| Unusually zero coverage | Tests did not hit target code, class mismatch, or wrong source scope | Check execution data, class files, and tests |
| Line coverage missing | Missing debug line metadata or incomplete source mapping | Check compiler debug metadata and source paths |
| Low branch coverage | Not all `if`/`switch` branches exercised | Open report and add branch tests |
| Unit coverage present, integration coverage missing | Agent not passed to Failsafe or forked JVM | Inspect integration test process setup |
| Submodules missing from report | Report aggregation unconfigured | Verify module list and execution data |
| Scanner fails to import coverage | Wrong XML path or property | Check file existence, scanner logs, and properties |
| Coverage varies across retries | Artifacts or class files from other runs mixed | Verify commit SHA and pipeline run ID |
| Green build but missing coverage report | Report task omitted from task graph or goal unbound | Inspect Gradle task graph / Maven effective POM |

### 13.1. Checking Gradle

Useful commands:

~~~bash
./gradlew clean test
./gradlew jacocoTestReport
./gradlew check --dry-run
~~~

After running, check:
- `build/jacoco/` or configured execution data paths.
- `build/reports/jacoco/`.
- XML contents.
- Whether tasks were skipped.
- Whether class files and sources share the same revision.

### 13.2. Checking Maven

Useful commands:

~~~bash
mvn -B clean test
mvn -B verify
mvn help:effective-pom
~~~

After running, check:
- `.exec` files per configuration.
- `target/site/jacoco/`.
- Plugin executions in the effective POM.
- Whether Surefire/Failsafe receive agent arguments.
- Whether the XML report contains data.

## 14. Selection and Adoption Criteria for JaCoCo

JaCoCo fits projects needing coverage measurement for JVM-executed code where the build/test process can integrate a Java agent or corresponding instrumentation.

Before adopting or standardizing, evaluate:

### 14.1. Runtime and Languages

- Does code execute on the JVM?
- Is the bytecode version supported by the JaCoCo version?
- Are Java, Kotlin, Scala, or other JVM languages present?
- Does source mapping work accurately with current compilers and plugins?
- Is there native code or another runtime requiring separate tools?

JaCoCo analyzes JVM bytecode, yet source mapping quality and handling of compiler-generated constructs vary across languages and versions.

### 14.2. Build Tool and Test Framework

- Does the project use Gradle or Maven?
- Do tests run with JUnit, TestNG, or another framework?
- Are both unit and integration tests present?
- Do tests fork JVMs or launch containers?
- Can the Java agent be passed to every process requiring measurement?
- Are plugin versions compatible with the JDK and build tool?

### 14.3. Reports and CI Integration

- Are HTML reports needed for developers and XML reports for scanners?
- Are report paths deterministic?
- Do multi-module builds require aggregation?
- Does CI publish and download artifacts across jobs?
- Are reports bound to the right commit?
- Does the quality platform support JaCoCo XML?

### 14.4. Coverage Policy

- Measure line coverage, branch coverage, or both?
- Does the Quality Gate apply to New Code or Overall Code?
- Are thresholds grounded in baselines and risk?
- Which generated code or packages require exclusions?
- Who approves exceptions?
- How are missing reports distinguished from low coverage?

Do not select JaCoCo merely to produce attractive coverage percentages. Choose it because it delivers reliable data suited to your runtime, test workflow, and inspection platform.

## 15. End-to-End Example: Measuring Coverage for a Refund Service

A Java service contains a method calculating refundable amounts:

~~~java
public BigDecimal refundableAmount(
        BigDecimal paid,
        BigDecimal refunded,
        boolean disputed) {

    if (paid == null || refunded == null) {
        throw new IllegalArgumentException("Amounts are required");
    }

    if (paid.signum() < 0 || refunded.signum() < 0) {
        throw new IllegalArgumentException("Amounts must be non-negative");
    }

    if (disputed || refunded.compareTo(paid) >= 0) {
        return BigDecimal.ZERO;
    }

    return paid.subtract(refunded);
}
~~~

A test suite should verify:
- Cases with remaining refundable balance.
- Disputed transactions.
- Refunded amount equal to or exceeding paid amount.
- Null inputs.
- Negative values.

### 15.1. Tests with Assertions

~~~java
@Test
void returnsRemainingRefundableAmount() {
    assertEquals(
        new BigDecimal("70"),
        service.refundableAmount(
            new BigDecimal("100"),
            new BigDecimal("30"),
            false
        )
    );
}

@Test
void returnsZeroWhenDisputed() {
    assertEquals(
        BigDecimal.ZERO,
        service.refundableAmount(
            new BigDecimal("100"),
            new BigDecimal("30"),
            true
        )
    );
}

@Test
void rejectsMissingAmounts() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.refundableAmount(null, BigDecimal.ZERO, false)
    );
}
~~~

This is an illustrative example; production tests must thoroughly cover both null arguments, negative cases, and business currency rules.

### 15.2. What Data Does JaCoCo Contribute?

When tests run with the agent:
- Executed method instructions are recorded.
- Traversed `if`/`switch` branches are recorded.
- The line counter shows lines with executed instructions.
- Method and class counters indicate whether methods/classes ran.
- The complexity counter provides cyclomatic complexity derived from bytecode structure.

Developers open the HTML report to inspect uncovered branches or lines. The scanner imports the XML report to compute New Code coverage and evaluate the Quality Gate.

### 15.3. Interpreting Results Responsibly

If line coverage reaches 95% while branch coverage is only 60%, inspect which branches remain untested. If both are high while tests lack strong assertions, coverage still does not prove correct behavior.

After adding tests, re-run on the exact revision, generate a fresh report, and verify the scanner ingests it. Never use an HTML report from an earlier run to draw conclusions about a new commit.

## 16. JaCoCo Deployment Checklist

Before enabling JaCoCo in CI, verify:

- [ ] Project runs on the JVM and bytecode is supported by the JaCoCo version.
- [ ] JaCoCo plugin or agent is configured.
- [ ] Agent loads into every JVM executing unit/integration tests.
- [ ] Execution data comes from the current test run.
- [ ] Class files match execution data.
- [ ] Source files match class files and carry line number metadata.
- [ ] HTML report is enabled for developer review if needed.
- [ ] XML report is enabled for scanner integration.
- [ ] Report task is included in the Gradle task graph or Maven lifecycle.
- [ ] Multi-module aggregation covers intended modules.
- [ ] Integration tests and forked JVMs are instrumented when needed.
- [ ] Report path matches scanner configuration.
- [ ] Artifacts are published/downloaded per exact pipeline run.
- [ ] Reports belong to the exact commit SHA and branch.
- [ ] Missing, Invalid, N/A, and low coverage are distinguished.
- [ ] New Code and Overall coverage are read separately.
- [ ] Coverage thresholds align with baselines and risk.
- [ ] Exclusions have explicit scope and rationale.
- [ ] Tests contain assertions and cover critical branches.
- [ ] Quality Gate is read only after server analysis completes.

## Conclusion

JaCoCo provides coverage data for JVM-executed code by instrumenting bytecode and recording executed probes. Reports are generated from matching execution data, class files, and source files; counters such as instruction, branch, line, method, class, and cyclomatic complexity offer distinct views of test execution. Gradle and Maven supply plugins for data collection, reporting, and threshold verification, while scanners can import XML to evaluate New Code or Overall Code against baselines. Coverage does not prove test assertions are right or that all business scenarios were tested. When revisions align, all test processes are instrumented, reports are verified, and metrics are read in context, JaCoCo becomes reliable evidence for continuous inspection and Quality Gates.
