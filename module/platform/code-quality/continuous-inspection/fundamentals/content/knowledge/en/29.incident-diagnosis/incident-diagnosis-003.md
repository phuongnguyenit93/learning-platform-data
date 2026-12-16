# Missing Coverage Due to Wrong Path or Missing Report

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate continuous code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. Coverage helps identify which parts of the code were executed during testing. For a scanner or quality analysis platform to use this metric, the pipeline must generate the right report, store it in an accessible location, and configure the scanner to read the right file.

A common situation is that both build and tests succeed, yet the analysis page shows no coverage, or coverage is reported as having no data. Possible causes include an ungenerated report, an incompatible report format, a wrong path, an unexecuted report task, an artifact not transferred between jobs, the scanner running in a different directory, or a report that does not belong to the revision under analysis.

Separate the diagnosis into two stages: **generating the coverage report** and **importing the report into the scanner**. If the report has not been generated, investigate the test task, JaCoCo agent, and report task. If the report already exists, check its format, contents, path, permissions, project base directory, and import logs. Do not conclude that coverage is 0 simply because the scanner could not find the report: having no data is a Missing state, distinct from a valid measurement with 0 covered lines.

This lesson guides you through identifying the exact symptom, tracing the data flow from tests to the Quality Gate, inspecting Gradle/Maven, configuring JaCoCo XML, handling multi-job and multi-module CI, reading scanner logs, distinguishing Missing from Measured Zero, and building a checklist to restore reliable coverage reporting.

## 1. Understanding the Coverage Data Flow

For Java projects running on the JVM, JaCoCo is commonly used to collect coverage data. The JaCoCo agent observes bytecode while the JVM runs tests and writes execution data. The report task combines that data with the corresponding class files and source files to generate the report.

In an inspection pipeline, the flow typically includes these steps:

1. Build compiles sources into class files.
2. Tests run on a JVM with the JaCoCo agent loaded.
3. JaCoCo writes execution data, typically a file ending in .exec.
4. The report task reads execution data, class files, and source files.
5. The report task generates HTML/XML/CSV as configured.
6. CI stores or transfers the XML report to the analysis job.
7. The scanner reads the XML report and attaches coverage to the right project, branch, and commit.
8. The platform updates metrics and evaluates the Quality Gate.

~~~mermaid
flowchart TD
    A["Checkout source at exact commit"] --> B["Build and compile"]
    B --> C["JVM runs tests with JaCoCo agent"]
    C --> D["Execution data (.exec)"]
    B --> E["Class files"]
    A --> F["Source files"]
    D --> G["JaCoCo report task"]
    E --> G
    F --> G
    G --> H["JaCoCo XML report"]
    H --> I["CI artifact / workspace"]
    I --> J["Scanner reads XML"]
    J --> K["Coverage metric"]
    K --> L["Quality Gate"]
~~~

If coverage does not appear, identify the first step in the chain that fails to produce the expected input. Do not start by changing Quality Gate thresholds, because the gate only evaluates metrics after data has been imported.

### 1.1. Distinguishing JaCoCo File Types

| File or format | Role | Can it be used directly for XML coverage import? |
|---|---|---|
| Execution data, typically .exec | Records probes executed in the JVM | No |
| HTML report | Human-readable report for developers in a browser | Usually no |
| XML report | Structured data for scanner import | Yes, if the scanner supports JaCoCo XML |
| CSV report | Tabular data for custom processing | Does not replace XML if the scanner requires XML |

A common mistake is seeing that an .exec file or HTML report exists and assuming the scanner will automatically have coverage. Scanners usually require a specific supported format, such as JaCoCo XML for SonarQube's Java analyzer.

### 1.2. A Coverage Report Is Not a Test Report

A test report typically shows which tests ran and which passed/failed or were skipped. A coverage report shows which code was executed during testing. The two report types are related but do not replace each other.

A green build only proves that the configured tasks completed according to their outcomes. It does not prove:
- The JaCoCo agent was loaded into the right JVM.
- Execution data was written.
- The XML report was generated.
- The scanner imported the report.
- The report belongs to the right commit.

### 1.3. Three Inputs Must Correspond

For the report to map accurately, use:
- Execution data from the test run being measured.
- Original class files compiled from the same source revision.
- Source files corresponding to those class files.

If class files are rebuilt from a different commit, execution data may not match class IDs. If source paths are wrong, the report may lack line information. Keep all inputs on the same revision throughout report generation.

## 2. Identifying Symptoms Before Fixing

Identify which situation the pipeline is in. Each symptom leads to a different investigation branch.

| Symptom | What to check first |
|---|---|
| No .exec file | JaCoCo agent, test task, JVM arguments |
| .exec exists but no XML | Report task and XML configuration |
| HTML exists but XML is missing | XML report not enabled or report task did not generate it |
| XML exists but scanner reports not found | Path, working directory, project base directory, artifact transfer |
| Scanner finds XML but does not import metrics | Format, contents, source mapping, import logs |
| Scanner analysis completes but coverage is blank | Import warnings, module scope, property path, and revision |
| Coverage shows 0% | Check covered/missed counters and denominator in XML |
| Local has coverage but CI does not | Differences in workspace, task graph, JDK, profile, or artifacts |
| One module has coverage, another does not | Multi-module report aggregation and per-module paths |
| Rerun has stale or unusual coverage | Artifact cache, commit SHA, and pipeline run ID |

### 2.1. Inspect in Order from Producer to Consumer

Trace in order:
1. Did the test task run?
2. Was the JaCoCo agent loaded?
3. Was execution data generated?
4. Did the report task run?
5. Does the XML report exist and have content?
6. Was the XML transferred to the right job?
7. Is the scanner looking at the right path?
8. Do scanner logs confirm import?
9. Is the analysis tied to the right commit?

This avoids changing multiple configurations at once and losing track of the original cause.

## 3. First Step: Verify Tests Actually Ran

JaCoCo only records code executed inside a JVM with the agent attached. If the test task did not run, was skipped, discovered no tests, or ran only part of the suite, execution data may not be generated or may not reflect the intended scope.

### 3.1. Check Test Task Logs

Look in the logs for:
- Was the test task included in the execution graph?
- Were test cases discovered?
- Were tests skipped due to conditions?
- Did tests run in a forked JVM?
- Were there test engine initialization errors?
- Was the test task marked up-to-date or skipped?

A test task marked UP-TO-DATE can be valid if its outputs have been verified and cache keys are sound. However, when investigating a report failure, run a controlled clean execution to rule out stale outputs.

### 3.2. Confirm the Expected Test Suite

A project may have:
- Unit tests.
- Integration tests.
- Functional tests.
- Separate test tasks per source set.
- Tests running inside a container or child process.

If policy requires coverage from unit tests while the pipeline only runs integration tests, or vice versa, the report may miss the expected code. Document clearly which suite the report represents.

### 3.3. Tests Running in Another JVM

If the test runner spawns a forked JVM or starts the application in a separate process, the agent must be passed to that exact JVM. Configuring the agent on Maven/Gradle's own JVM does not guarantee every child process is instrumented.

Check:
- Test runner JVM arguments.
- Surefire/Failsafe fork configuration.
- Gradle Test task configuration.
- Container or integration environment.
- Where execution data is written.
- Merging multiple .exec files if present.

### 3.4. Deliberately Rerun Tests

Gradle:

~~~bash
./gradlew clean test --info
~~~

Maven:

~~~bash
mvn -B clean test
~~~

After running, confirm test counts and ensure logs do not indicate the entire suite was skipped. Cleaning is useful to rule out stale execution data or class files; do not clean blindly if the pipeline relies on artifacts saved by a previous job.

## 4. Checking the JaCoCo Agent and Execution Data

When tests run without producing execution data, investigate the agent.

### 4.1. Gradle

When the JaCoCo plugin is applied, Gradle can attach the agent to tasks of type Test. Basic configuration:

~~~kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}
~~~

The plugin generates execution data for the Test task at the default path or a customized destination. Check:
- Is the JaCoCo plugin applied to the right project?
- Is the test task the one being instrumented?
- Is the agent overridden by other JVM arguments?
- Do tests run in another forked process?
- Was the output destination changed?

For custom test tasks, verify that the task receives the appropriate JaCoCo extension/destination. Do not assume all test tasks automatically share the same configuration.

### 4.2. Maven

The JaCoCo Maven plugin typically uses the prepare-agent goal to configure the Java agent for the test process. Abbreviated example:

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

The prepare-agent goal typically sets a JVM argument property used by Surefire. If the POM customizes argLine, verify that the configuration preserves JaCoCo's value rather than accidentally overwriting it.

If Failsafe is used for integration tests, configure the corresponding agent for the integration-test process, typically via the prepare-agent-integration goal or equivalent configuration.

### 4.3. Checking the Execution Data File

Common default paths:
- Gradle: build/jacoco/test.exec.
- Maven: target/jacoco.exec.

Paths may differ if destination or task names are customized. Locate the file in the current workspace and confirm its timestamp belongs to the pipeline run under investigation.

PowerShell:

~~~powershell
Get-ChildItem -Path . -Recurse -Filter *.exec |
  Select-Object FullName, Length, LastWriteTime
~~~

POSIX shell:

~~~bash
find . -type f -name '*.exec' -print
~~~

If there is no .exec file:
- Confirm tests ran.
- Confirm the agent was loaded.
- Check destination and write permissions.
- Check whether the JVM process exited normally and flushed data.
- Check whether the test task wrote the file in a different workspace.

If the file exists with size 0 or remains unchanged, verify the agent and test execution rather than jumping straight to editing scanner paths.

## 5. Checking Whether the Report Task Generates XML

Having execution data does not mean an XML report was generated. The report task is a separate step and may not automatically run alongside the test task in every build configuration.

### 5.1. Gradle Report Task

Illustrative configuration:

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

Points to verify:
- Was the jacocoTestReport task invoked?
- Is the XML report enabled?
- Does the task use the right execution data?
- Do class directories and source directories match?
- Was the report output location customized?

In Gradle, the report task does not necessarily depend on the test task automatically. Declaring dependsOn(tasks.test) ensures that when report is invoked, tests are scheduled per configuration. If the task graph is organized separately, verify the actual execution order.

You can run:

~~~bash
./gradlew clean test jacocoTestReport --info
~~~

The common default path is:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

This path is not immutable. Task names, project paths, and report configurations can place it elsewhere.

### 5.2. Maven Report Goal

The JaCoCo Maven plugin provides the report goal to generate reports from execution data and class files. You can bind report to the verify phase:

~~~xml
<execution>
  <id>report</id>
  <phase>verify</phase>
  <goals>
    <goal>report</goal>
  </goals>
</execution>
~~~

Run:

~~~bash
mvn -B clean verify
~~~

Inspect the effective POM and logs to ensure the report execution belongs to the active plugin configuration. If the goal is neither bound nor invoked, the XML file may not exist even when tests and execution data succeed.

Common Maven path:

~~~text
target/site/jacoco/jacoco.xml
~~~

Multi-module or report-aggregate setups may output the file elsewhere.

### 5.3. Ensure XML Format Is Enabled

An HTML report may be generated while XML is not enabled. Check the Gradle/Maven report configuration and verify the XML file actually appears.

Do not use:
- HTML files instead of XML if the scanner requires XML.
- .exec files instead of an XML report.
- Test result XML instead of coverage XML.

### 5.4. Inspect XML Contents

An XML file larger than 0 bytes may still lack expected data. Check:
- Can the file be parsed?
- Are the appropriate packages/classes present?
- Are instruction, line, or branch counters present?
- Are covered and missed counts present?
- Is the total class/line count reasonable for the module?
- Does the file timestamp match the current run?

PowerShell:

~~~powershell
Get-Content -Path build/reports/jacoco/test/jacocoTestReport.xml -TotalCount 20
~~~

To validate XML syntax with PowerShell:

~~~powershell
[xml]$report = Get-Content -Raw build/reports/jacoco/test/jacocoTestReport.xml
$report.report.counter
~~~

Replace the path with the actual path in your workspace. Do not conclude the XML is valid solely because reading the file succeeds; it must parse cleanly and contain appropriate counters.

## 6. Checking That the Scanner Looks at the Right Path

If the XML report exists yet the scanner does not import coverage, the path is one of the most common culprits.

### 6.1. Where Is the Path Resolved From?

Relative paths are typically resolved from the project base directory or scanner base directory depending on the tool. This can differ from the current working directory of an earlier step.

For example, a repository has the structure:

~~~text
repository/
  service-a/
    build/
      reports/
        jacoco/
          test/
            jacocoTestReport.xml
  service-b/
    build/
      reports/
        jacoco/
          test/
            jacocoTestReport.xml
~~~

If the scanner runs at the repository root, the path for service-a may be:

~~~text
service-a/build/reports/jacoco/test/jacocoTestReport.xml
~~~

If the scanner runs with service-a as the project base directory, the relative path may be:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

It is the same file, yet the relative path differs depending on the base directory. Verify the working directory and project base directory inside the scanner job itself.

### 6.2. Absolute vs. Relative Paths

Absolute paths help when diagnosing on a runner, but are usually less portable between local and CI. Relative paths from the project base directory are generally easier to maintain if the repository structure is stable.

Recommended practices:
- Explicitly record the scanner base directory.
- Use paths matching the actual workspace structure.
- Use forward slashes in scanner properties when supported by the tool.
- Avoid paths tied to drive letters or developer usernames.
- Do not construct paths by assuming the job runs at the repository root.

### 6.3. Check the File Before Invoking the Scanner

PowerShell:

~~~powershell
$coveragePath = "build/reports/jacoco/test/jacocoTestReport.xml"
Test-Path -LiteralPath $coveragePath
if (Test-Path -LiteralPath $coveragePath) {
    Get-Item -LiteralPath $coveragePath |
      Select-Object FullName, Length, LastWriteTime
}
~~~

POSIX shell:

~~~bash
test -s build/reports/jacoco/test/jacocoTestReport.xml
printf 'coverage report exit code: %s\n' "$?"
~~~

Run this check immediately before the scanner in the same job. If the file check succeeds in the test job but fails in the scanner job, the issue lies in artifact transfer or workspace path.

### 6.4. Distinguishing Path Errors from Permission Errors

Some runners or containers can see a path but cannot read the file. Check:
- File owner and permissions.
- User running the scanner.
- Volume mounts.
- Workspace mapping.
- Symlinks.
- Container path differing from host path.
- Artifact download permissions.

File existence does not guarantee the scanner process has read permissions.

### 6.5. Case Sensitivity

Windows typically uses a case-insensitive filesystem by default, whereas Linux is usually case-sensitive. A path that works on a Windows developer machine can fail on a Linux runner if directory or file names differ in casing.

For example, **JacocoTestReport.xml** and **jacocoTestReport.xml** are treated as different files on Linux. Capture the exact filename from the runner's filesystem.

## 7. Configuring JaCoCo XML for the Scanner

The scanner must be configured to know where the report lives. For the SonarQube Java analyzer, the common property to declare JaCoCo XML is:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

This is an example for Gradle when the scanner runs in the corresponding project base directory. For Maven, the path typically looks like:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Verify the documentation for the scanner/analyzer version in use, because property names and path resolution may depend on product or version.

### 7.1. Do Not Confuse Report Path Properties

Some tools have separate properties for:
- Coverage reports.
- Test execution reports.
- Source directories.
- Binary/class directories.
- Exclusions.
- Generic coverage formats.

The property used to import test results is not the same as the property used to import coverage. Verify you are using the right data type.

### 7.2. Multiple Reports or Multiple Modules

Some scanners allow declaring multiple XML report paths, typically using the list syntax specified in product documentation. Do not assume wildcards or delimiters work if the scanner version does not support them.

For multi-module projects:
- Determine whether the scanner runs at root or per module.
- Determine which base directory relative report paths resolve from.
- Determine whether the scanner automatically maps reports per module.
- Use an aggregate report if the architecture and scanner require it.
- Inspect import logs for each report.

### 7.3. Configure in the Right Place

Properties can be set in:
- Scanner properties files.
- Build plugin configuration.
- Command-line arguments.
- CI environment or pipeline variables.

If the same key is set in multiple places, know the scanner's precedence order. When investigating, print the effective configuration with secrets redacted, or inspect command-line arguments and safe debug logs.

Do not add a new property without checking where the old property is being loaded from. Two differing paths can make operators think the scanner read the right file while the final resolved value still points to the old file.

## 8. Multi-Job CI: Reports Do Not Automatically Follow Across Workspaces

A very common cause is that tests and scanner run in two different jobs or on two different runners.

For example:
- Job A checks out sources, runs tests, and generates the XML report.
- Job B runs the scanner with a fresh workspace.
- The XML report stays in Job A's workspace and was never published/downloaded.

Job B will not see the file simply because both jobs belong to the same pipeline.

### 8.1. Correct Artifact Flow

~~~mermaid
flowchart LR
    A["Test job<br/>Checkout commit"] --> B["Generate JaCoCo XML"]
    B --> C["Validate file and metadata"]
    C --> D["Publish artifact"]
    D --> E["Scanner job<br/>Download same artifact"]
    E --> F["Verify path and commit SHA"]
    F --> G["Run scanner"]
    G --> H["Read analysis result"]
~~~

Artifacts must be tied to the exact pipeline run and commit SHA. Avoid downloading a branch's latest artifact, which can pull a report from another commit.

### 8.2. Checking Artifact Publishing

In the test job:
- Does the report file exist before the publish step?
- Does the artifact pattern include the XML?
- Was the wrong output directory specified?
- Does the job publish after the report task finishes?
- Did artifact upload report success?

If the report path is right but the artifact pattern is wrong, the scanner job will lack the file.

### 8.3. Checking Artifact Download

In the scanner job:
- Is there a download artifact step?
- Do artifact ID/run ID match?
- Is the download destination correct?
- Is it extracted into a subdirectory?
- Does the scanner base directory account for that subdirectory?
- Was the file renamed or placed in a nested folder?

An artifact might download as:

~~~text
workspace/
  coverage-artifact/
    reports/
      jacoco.xml
~~~

In that case, the path is no longer the default build path. Inspect the actual directory structure after downloading.

### 8.4. Conceptual Pipeline Example

~~~yaml
jobs:
  test:
    steps:
      - checkout_source
      - run_tests_and_jacoco_report
      - verify_coverage_xml
      - upload_artifact:
          name: coverage-report
          path: build/reports/jacoco/test/jacocoTestReport.xml

  analysis:
    needs: test
    steps:
      - checkout_same_commit
      - download_artifact:
          name: coverage-report
          path: artifacts/coverage
      - verify_file:
          path: artifacts/coverage/jacocoTestReport.xml
      - run_scanner:
          coverage_report: artifacts/coverage/jacocoTestReport.xml
~~~

This is pseudoconfiguration, not runnable syntax across all CI platforms. What matters is that the test and scanner jobs use the same commit and the specific artifact from the same run.

### 8.5. Never Assume Workspace Reuse

Some CI platforms run jobs on the same runner yet still clean or re-checkout the workspace. Some platforms use separate runners. Always use the CI-supported artifact mechanism rather than relying on leftover files on disk.

## 9. Multi-Module Diagnosis

In multi-module projects, coverage may appear for some modules while missing for others. This usually involves report aggregation or path resolution.

### 9.1. Gradle Multi-Project

Each subproject can generate its own report. For example:

~~~text
payment-domain/build/reports/jacoco/test/jacocoTestReport.xml
payment-application/build/reports/jacoco/test/jacocoTestReport.xml
payment-api/build/reports/jacoco/test/jacocoTestReport.xml
~~~

If the scanner runs at root and is configured with only one path, the other reports may not be imported. Check project architecture and how the scanner handles multi-module builds.

Gradle provides the JaCoCo Report Aggregation plugin for cases requiring a combined report. When using aggregation, check:
- Test suites included in aggregation.
- Dependent projects properly selected.
- Complete class and source directories.
- Whether the aggregate report task runs before the scanner.
- Actual XML output path.

### 9.2. Maven Multi-Module

The Maven JaCoCo plugin has a report-aggregate goal to combine data across reactor modules under the appropriate configuration.

If report is invoked only per module, each module can produce its own XML. If the scanner expects an aggregate report, generate the combined report and configure the right path.

Check:
- Parent POM and module list.
- Execution data across modules.
- Reactor build.
- Report-aggregate execution.
- Output directory.
- Scanner module/base directory behavior.

### 9.3. Do Not Average Module Percentages

Total coverage must be calculated from total covered items and total eligible items, not the unweighted average of per-module percentages.

If an aggregate report omits a module, overall coverage can be wrong. Cross-check the expected module list against XML contents and actual source scope.

### 9.4. Distinguish Modules Without Source from Modules Missing Reports

A module containing only documentation or configuration may have no coverage-eligible code. That can be Not Applicable if confirmed by policy.

A Java module with sources but no XML report is Missing or Partial. Do not label it N/A merely because no report appeared.

## 10. Reading Scanner Logs to Confirm Import

Once you confirm the XML exists and the path is right, check scanner logs next.

### 10.1. Look for Coverage-Related Messages

Depending on scanner version, logs may show:
- Configured report path.
- Whether the report was found.
- Whether the file was parsed successfully or ignored.
- Which packages/classes/counters were read.
- Which source files were mapped.
- Any class mismatches or report parsing warnings.

Search for keywords such as **JaCoCo**, **coverage**, **report**, **XML**, **import**, **not found**, **cannot read**, **parse**, or **ignored**.

### 10.2. Distinguish Scanner Upload from Analysis Completion

The scanner may upload data successfully while server-side analysis is still processing. Wait for the analysis task to complete before reading metrics and the Quality Gate.

Do not use the scanner command's exit code as sole proof that coverage was imported. Inspect the final analysis result for the exact project, branch, PR, and commit.

### 10.3. Increase Log Verbosity Controlledly

Temporarily enable detailed logging to determine:
- Working directory.
- Project base directory.
- Final resolved properties.
- Resolved report paths.
- Import warnings.

Do not share logs containing tokens or secrets. Once the cause is identified, return logging to normal levels if debug mode produces excessive noise or risks data exposure.

## 11. Distinguishing Missing, Invalid, Partial, and Measured Zero

This is an essential step to avoid misdiagnosis.

| Status | Meaning | How to handle |
|---|---|---|
| Missing | Report not found or required metric absent | Fix generation/path/artifact transfer |
| Invalid | Empty file, parse error, wrong format, or wrong revision | Regenerate report and verify inputs |
| Partial | Only a subset of required modules/suites/scope present | Add missing reports or verify N/A per policy |
| Pending | Analysis not yet completed | Wait for the current task |
| Stale | Report belongs to an older commit/run | Generate or download report for right revision |
| Measured Zero | Valid report, meaningful denominator, 0 covered items | Investigate test scope and add tests |
| Measured | Valid report with numerical data | Evaluate metric per policy |
| Not applicable | Metric legitimately does not apply | Record reason and scope |

### 11.1. Example of True 0% Coverage

A valid report shows:
- Eligible lines: 120.
- Covered lines: 0.
- Missed lines: 120.

Coverage is 0%. Data was measured; the Quality Gate may mark Failed for not meeting the threshold.

### 11.2. Example of Missing Report

There is no XML report, or the scanner cannot find the file. Eligible lines, covered lines, and whether tests ran are unknown. Coverage is not 0%; its status is Missing.

### 11.3. Denominator of 0

If a valid report has zero eligible lines, the ratio may be undefined. Verify source scope and project type. Do not arbitrarily assign 0% or 100% if policy does not define how to handle it.

### 11.4. Do Not Mask Errors with N/A

N/A is appropriate only when the metric genuinely does not apply, such as a repository with no code in a coverage-measured language. If a project has Java sources but XML was not generated, that is Missing/Invalid, not N/A.

## 12. Common Causes and Fixes

| Cause | Symptom | Fix |
|---|---|---|
| XML report not enabled | HTML exists but no XML | Enable XML in report configuration |
| Report task did not run | .exec exists but XML missing | Invoke report task and check task graph |
| Tests did not run | No execution data | Fix test discovery/skip conditions |
| Agent not loaded | Tests run but no .exec | Check JVM arguments and plugin |
| Wrong scanner path | File exists in workspace but scanner says not found | Fix path relative to base directory |
| Different working directory | Works locally, fails in CI | Print working directory and check relative path |
| Artifact not transferred | Test job has file, scanner job does not | Publish/download the exact artifact |
| Case mismatch in path | Passes on Windows, fails on Linux | Fix exact casing |
| Insufficient permissions | File exists but cannot be read | Fix permissions or volume mount |
| Using HTML or .exec | Scanner does not pick up coverage | Supply XML in supported format |
| Report from wrong revision | Class mismatch or anomalous numbers | Generate report from the right commit |
| Missing module reports | Only part of project has coverage | Configure aggregation or multiple report paths |
| Wrong source mapping | XML exists but line coverage missing | Check class/source inputs and base directory |
| Custom argLine overrides agent | Tests run but execution data missing | Merge JVM arguments properly |
| Analysis incomplete | Scanner uploaded but metrics not updated | Wait for analysis task completion |

## 13. Step-by-Step Investigation Process

Use the following workflow to narrow down the cause without changing multiple settings at once.

### Step 1: Confirm Revision and Workspace

Record:
- Commit SHA.
- Branch or PR.
- Pipeline run ID.
- Report-producing job.
- Scanner-running job.
- Working directory of each job.

Ensure both jobs use the same commit and the report did not come from another run.

### Step 2: Check Tests

Confirm the test task executed, expected test suites were discovered, and the suite was not completely skipped.

### Step 3: Check Execution Data

Locate .exec files, their sizes, and timestamps. If absent, investigate the agent and test process.

### Step 4: Check the Report Task

Confirm Gradle jacocoTestReport or Maven report goal ran. Verify XML report is enabled.

### Step 5: Locate XML on the Filesystem

Find the report file in the test job's workspace. Confirm absolute path, size, timestamp, and contents.

### Step 6: Validate XML

Parse the XML, inspect packages/classes/counters, and compare numbers against project scope.

### Step 7: Check Artifact Transfer

If the scanner runs in another job, confirm the artifact was uploaded/downloaded and preserved the right directory structure.

### Step 8: Check Scanner Base Directory and Properties

Determine the project base directory and the path the scanner actually resolves. Inspect final resolved properties after configuration merging.

### Step 9: Read Scanner Logs

Look for JaCoCo XML import logs, warnings, and parse/mapping errors. Confirm the scanner read the report.

### Step 10: Check Analysis Result

Wait for the analysis task to finish. Cross-check project key, branch, PR, and commit SHA before reading coverage.

### Step 11: Classify Status

Select Missing, Invalid, Partial, Stale, Pending, Measured Zero, or Measured. Only then evaluate the Quality Gate.

### Step 12: Document Root Cause

Save:
- Symptom.
- First failing step.
- Relevant logs or artifacts.
- Root cause.
- Fixed configuration.
- Rerun result.
- Verified commit and pipeline run.

## 14. Diagnostic Example with Gradle

A Gradle project has passing tests, yet SonarQube displays no coverage.

### 14.1. Check the Report Task

Run:

~~~bash
./gradlew clean test jacocoTestReport --info
~~~

Then look for:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

If the file is absent:
- Confirm the jacoco plugin is applied.
- Confirm the XML report is enabled.
- Confirm the report task ran.
- Confirm the test task generated execution data.

### 14.2. Configure XML

~~~kotlin
tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
~~~

After fixing, rerun the task and inspect the file. Do not move on to the scanner until the XML is verified.

### 14.3. Configure the Scanner

If the scanner runs at project root and the report is in module service-a:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=service-a/build/reports/jacoco/test/jacocoTestReport.xml
~~~

If the scanner runs inside service-a and that directory is the base directory:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

These two configurations are not interchangeable if base directories differ. Verify the scanner's actual location.

### 14.4. If the Scanner Runs in Another Job

Publish the XML file as an artifact after the report task. In the scanner job, download the artifact to a defined path, verify file existence, and then invoke the scanner. Record the artifact's commit SHA and cross-check it with the commit the scanner is analyzing.

## 15. Diagnostic Example with Maven

A Maven project runs tests via Surefire, yet analysis shows no coverage.

### 15.1. Check the Agent

Confirm JaCoCo prepare-agent executed and Surefire received the JVM argument. If the POM declares a custom argLine, check that it does not overwrite the property set by JaCoCo.

Run:

~~~bash
mvn -B clean test
~~~

Look for execution data, typically at:

~~~text
target/jacoco.exec
~~~

If the file does not appear, inspect the agent and test process first.

### 15.2. Check the Report Goal

Run:

~~~bash
mvn -B verify
~~~

Confirm the report goal was invoked and XML exists at:

~~~text
target/site/jacoco/jacoco.xml
~~~

If the project uses multiple modules, check per-module reports or report-aggregate per design.

### 15.3. Configure the Scanner

When the scanner runs in the module base directory:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

When the scanner runs at parent/root, you may need module-prefixed paths or an aggregate report. The path must align with the base directory the scanner actually uses.

### 15.4. Check Failsafe

If coverage is expected from integration tests:
- Confirm Failsafe actually ran.
- Confirm the agent is configured for the integration-test JVM.
- Confirm execution data was written.
- Confirm the report includes that data or merges properly.
- Document clearly whether the report represents unit, integration, or both.

## 16. Missing Coverage After Configuration Changes or Upgrades

Sometimes reports disappear after changing build plugins, scanners, analyzers, or repository layout.

### 16.1. Build Tool/Plugin Changes

Check:
- Plugin version.
- JDK version.
- Gradle Wrapper or Maven version.
- Test task name.
- Report task name.
- Output path.
- Multi-module configuration.
- JVM arguments.

Do not assume old output paths remain unchanged after changing tasks or plugins.

### 16.2. Scanner/Analyzer Changes

Check:
- Is the property still supported?
- Is the report format still compatible?
- Did the scanner base directory change?
- Do logs warn of deprecated or unknown properties?
- Did module mapping change?

When upgrading the scanner, test on a representative revision and verify coverage import before rolling out widely.

### 16.3. Source Scope Changes

Exclusions or source roots can prevent reports from mapping to sources. Compare before/after scope and verify source files are included in project analysis.

Do not use exclusions to hide warnings caused by the scanner failing to find reports. Those are two separate issues.

## 17. Designing Automated Checks to Prevent Recurrence

A good pipeline validates reports before the scanner and publishes clear statuses.

### 17.1. Pre-scan Validation

Before the scanner:
- Verify the file exists.
- Verify the file is non-empty.
- Parse XML.
- Confirm required counters are present.
- Confirm commit/run metadata.
- Confirm the report belongs to the expected module/scope.
- Check that scanner properties point to the right path.

If a report is mandatory yet missing, readiness must be Failed or Missing and the pipeline must report it clearly. Do not let the scanner proceed as though coverage were measured.

### 17.2. Sanity Checks on Numbers

For coverage counters:
- Covered is non-negative.
- Missed is non-negative.
- Covered does not exceed total.
- Denominator is meaningful if calculating a ratio.
- Package/class counts fall within expected range.

Do not hardcode a fixed line-count threshold across all projects. Use a manifest or module-specific expectations.

### 17.3. Verify the Right Revision

Associate the report with:
- Commit SHA.
- Pipeline run ID.
- Module.
- Report format/version.
- Build task or test suite.
- Timestamp.

If the scanner job receives a report that does not match the commit, mark it Stale/Invalid and do not use that report.

### 17.4. Separate Readiness from Quality Gate

Keep two results distinct:
- **Coverage readiness:** is the report complete and valid?
- **Quality Gate:** does measured coverage meet the threshold?

For example:
- Missing report → readiness Missing, gate Not evaluated.
- Valid report, 0% coverage → readiness Passed, gate Failed if threshold is above 0.
- Valid report, 84% coverage with 80% threshold → readiness Passed, gate can be Passed if other conditions pass.

## 18. Anti-Patterns to Avoid

1. **Treating a missing report as 0% coverage:** turns missing evidence into a fabricated measurement.
2. **Treating a green build as imported coverage:** tests and report import are separate steps.
3. **Checking only HTML:** the scanner may require XML.
4. **Passing .exec files as scanner reports:** execution data is not an XML report.
5. **Checking files only in the test job:** the scanner job may use a different workspace.
6. **Using the branch's latest artifact:** can pull data from an old commit.
7. **Hardcoding developer machine paths:** CI runners have different working directories.
8. **Ignoring project base directory:** relative paths resolve wrongly.
9. **Ignoring case sensitivity:** passes locally on Windows, fails in Linux CI.
10. **Only enabling scanner debug mode:** does not fix an ungenerated report.
11. **Disabling coverage conditions to turn pipelines green:** destroys quality control.
12. **Merging incomplete module reports into Overall:** metric no longer represents the full project.
13. **Treating a 0 denominator as 0% coverage:** the ratio may be undefined.
14. **Omitting commit SHA from artifact metadata:** cannot prove which revision the report belongs to.
15. **Changing multiple paths and tasks simultaneously:** makes finding the root cause harder.

## 19. Coverage Report Diagnostic Checklist

When coverage does not appear, check:

- [ ] Identified the exact project, branch, commit, and pipeline run.
- [ ] Required test task actually ran.
- [ ] Expected test suites were discovered.
- [ ] JaCoCo agent loaded into the right JVM.
- [ ] Execution data .exec generated.
- [ ] Report task invoked after tests.
- [ ] XML report enabled.
- [ ] XML report exists in the report-producing job's workspace.
- [ ] File is non-empty and parseable.
- [ ] XML contains expected packages/classes/counters.
- [ ] Class files and source files share the same revision as execution data.
- [ ] Path calculated from the right scanner project base directory.
- [ ] Scanner process has read permissions on the file.
- [ ] Path casing is exact on the runner.
- [ ] Artifact published/downloaded if jobs are separate.
- [ ] Artifact tied to the exact pipeline run and commit SHA.
- [ ] Multi-module report includes all required modules.
- [ ] Scanner property points to properly formatted JaCoCo XML.
- [ ] Scanner logs confirm report import or explain warnings.
- [ ] Analysis task completed before reading metrics.
- [ ] Missing, Invalid, Partial, Stale, and Measured Zero are distinguished.
- [ ] Readiness Passed before Quality Gate evaluates coverage.
- [ ] Root cause and fix are documented.

## Conclusion

When coverage fails to appear, trace the flow from test execution to JaCoCo XML to scanner import. First confirm tests run and the JaCoCo agent loads; next inspect execution data, the report task, and XML output; then verify paths relative to the project base directory, read permissions, case sensitivity, and artifact transfer across CI jobs. For multi-module projects, check per-module reports or aggregate reports per project layout. Only scanner logs and analysis results for the right commit prove the report was imported. A missing or mispathed report is Missing/Invalid, not 0% coverage; only when valid XML has a meaningful denominator and zero covered items is it Measured Zero. When pipelines validate reports before scanning, bind artifacts to commits/runs, and separate readiness from the Quality Gate, teams can pinpoint causes early and keep quality decisions trustworthy.