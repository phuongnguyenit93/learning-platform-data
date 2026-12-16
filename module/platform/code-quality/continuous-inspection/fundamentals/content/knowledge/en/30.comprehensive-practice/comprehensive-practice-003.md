# Generating and Importing Coverage Reports from JaCoCo

Coverage indicates which parts of source code were executed by tests during a run. For Java projects, JaCoCo is a common tool for collecting JVM execution data and generating line coverage, branch coverage, and related metrics. When integrating with a quality analysis platform such as SonarQube, teams need to generate JaCoCo reports in XML format and configure the scanner to read that exact file.

The workflow has two distinct responsibilities: **JaCoCo measures execution data and generates the report; the scanner imports the report to display coverage and quality metrics**. The scanner does not run unit tests itself or infer coverage if the report is not generated and supplied properly. Consequently, a pipeline can run tests successfully yet still display 0% coverage or no data on the dashboard if the XML generation step is missing, the path is wrong, or the report does not match the source being analyzed.

This hands-on guide covers configuring JaCoCo with Maven and Gradle, generating XML reports, importing reports into SonarQube, handling multi-module projects, and diagnosing common CI errors.

## 1. Understanding the Coverage Data Flow

JaCoCo collects data while the JVM runs tests. The JaCoCo agent attaches to the test process to record executed classes, methods, lines, and branches. Raw execution data is typically written to an `.exec` file. After tests finish, JaCoCo combines execution data with the corresponding bytecode and source files to generate reports.

Components in the flow:

1. **Test runner:** executes unit or integration tests.
2. **JaCoCo agent:** records JVM execution data.
3. **Execution data:** raw data, typically with a `.exec` extension.
4. **JaCoCo report task/goal:** combines execution data, class files, and source files to compute coverage.
5. **XML report:** machine-readable data for analysis tools to import.
6. **HTML report:** visual report for developers to inspect details by package/class/line.
7. **SonarScanner:** reads the XML report and uploads analysis data to SonarQube.

```mermaid
flowchart TD
    A[Source code and tests] --> B[Build tool runs tests]
    B --> C[JaCoCo agent attaches to JVM]
    C --> D[Execution data .exec]
    D --> E[JaCoCo report goal/task]
    F[Bytecode and source files] --> E
    E --> G[JaCoCo XML report]
    E --> H[JaCoCo HTML report]
    G --> I[SonarScanner imports XML]
    I --> J[SonarQube measures and Quality Gate]
    H --> K[Developer inspects coverage details]
```

### Distinguishing JaCoCo Files

| File/Format | Role | Used to Import into SonarQube? |
|---|---|---|
| `.exec` | Raw execution data written by the agent | Not directly via the XML report property |
| `jacoco.xml` | Structured XML coverage report | Yes, this is the file typically configured for scanner import |
| `index.html` and HTML pages | Visual report for human readers | Not used as a coverage import source |
| CSV | Tabular report if enabled | Does not replace the XML report for this integration |

Do not confuse having an `.exec` file with having an XML report. An `.exec` file proves the agent recorded data, but the report goal/task must still run to produce XML.

## 2. What Does Coverage Measure?

JaCoCo provides several counters. Common metrics include:

- **Instruction coverage:** proportion of bytecode instructions executed.
- **Line coverage:** proportion of code lines with at least one instruction executed.
- **Branch coverage:** proportion of control flow branches executed, typically associated with `if`, `switch`, and conditional expressions.
- **Method coverage:** proportion of methods invoked.
- **Class coverage:** proportion of classes executed.
- **Complexity:** complexity information derived from bytecode structure; understand how JaCoCo defines this counter.

For instance, a method with an `if/else` condition might have tests traversing the `if` branch without traversing the `else` branch. Line coverage can be high while branch coverage remains low.

### General Formula

For a given counter, coverage is typically computed from covered items relative to total measurable items:

\[
\text{Coverage} = \frac{\text{Covered}}{\text{Covered} + \text{Missed}} \times 100\%
\]

For example, 80 covered lines out of 100 measurable lines yields 80% line coverage. This is an arithmetic example; aggregation across packages, modules, and projects is determined by the reporting tool.

Coverage is evidence that code was executed, not proof that tests check outcomes accurately. A test can invoke a method without meaningful assertions. Therefore, combine coverage with assertion quality, test reviews, risk-based test cases, and actual defects.

## 3. Configuring JaCoCo with Maven

With Maven, `jacoco-maven-plugin` is typically configured in `pom.xml`. The `prepare-agent` goal adds the JaCoCo agent to the JVM used to run tests; the `report` goal generates reports once tests produce execution data.

### Example Configuration in `pom.xml`

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>0.8.12</version>
            <executions>
                <execution>
                    <id>prepare-agent</id>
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
                    <configuration>
                        <formats>
                            <format>XML</format>
                            <format>HTML</format>
                        </formats>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Version `0.8.12` is an illustrative example only. Choose a JaCoCo version compatible with your JDK, Maven, and project dependency policy; pin a specific version and update in a controlled manner.

With the configuration above, Maven runs `prepare-agent` in the lifecycle before tests, then runs the `report` goal during the `verify` phase. Default paths are usually:

```text
target/site/jacoco/jacoco.xml
target/site/jacoco/index.html
```

Check your actual configuration because `destFile`, `outputDirectory`, execution IDs, or profiles can alter the paths.

### Running Build and Generating Reports

```bash
./mvnw -B clean verify
```

After the command completes, check the XML file:

```bash
test -s target/site/jacoco/jacoco.xml
```

On Windows PowerShell you can use:

```powershell
Test-Path -LiteralPath 'target/site/jacoco/jacoco.xml'
Get-Item -LiteralPath 'target/site/jacoco/jacoco.xml' | Select-Object Length, LastWriteTime
```

Using the Maven Wrapper (`./mvnw`) ensures the pipeline uses the Maven version declared in the repository. On Windows, you can invoke `mvnw.cmd`.

### Notes on Surefire/Failsafe and `argLine`

JaCoCo `prepare-agent` typically passes the agent argument via Maven Surefire's `argLine` property. If the project defines its own `argLine` for additional JVM options, merge it properly with the value set by JaCoCo. Completely overwriting `argLine` can prevent the agent from loading and stop the `.exec` file from being created.

For integration tests using Maven Failsafe, configure separate agent/execution data appropriately, such as `prepare-agent-integration` and the corresponding report goal. Do not assume unit test configuration automatically captures all integration tests if tests run in a different JVM or phase.

## 4. Importing JaCoCo XML into SonarQube with Maven

Once JaCoCo generates the XML, configure the scanner to read the exact file. For Java, the commonly used property is:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

You can set the property in `pom.xml`:

```xml
<properties>
    <sonar.coverage.jacoco.xmlReportPaths>
        ${project.build.directory}/site/jacoco/jacoco.xml
    </sonar.coverage.jacoco.xmlReportPaths>
</properties>
```

Or pass it in the scanner command:

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Verify the property name against the SonarQube/Java analyzer version in use. In Maven projects, relative paths are typically resolved relative to the corresponding project/module working or base directory. For multi-module builds or when running the scanner from another directory, configure paths accurately per module or use an aggregate report.

### Execution Order Is Critical

The pipeline must generate the report before the scanner runs analysis. A proper flow:

```text
clean
  -> compile
  -> test (JaCoCo agent collects execution data)
  -> JaCoCo report (generates jacoco.xml)
  -> SonarScanner (imports jacoco.xml)
  -> server processing and Quality Gate
```

If the scanner runs before the `report` goal, the XML may not exist yet or may still be a stale file from a previous run. In that case, coverage will not reflect the tests just executed.

## 5. Configuring JaCoCo with Gradle

With Gradle, the JaCoCo plugin provides the agent for test tasks and a report generation task. Kotlin DSL example in `build.gradle.kts`:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
        csv.required.set(false)
    }
}
```

Groovy DSL example in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

test {
    useJUnitPlatform()
    finalizedBy jacocoTestReport
}

jacocoTestReport {
    dependsOn test
    reports {
        xml.required = true
        html.required = true
        csv.required = false
    }
}
```

The default XML report path for the `test` task is typically:

```text
build/reports/jacoco/test/jacocoTestReport.xml
```

Run:

```bash
./gradlew clean test jacocoTestReport
```

Then confirm the XML report exists and is non-empty. Task names, report destinations, and configurations may vary by project.

### Importing XML into SonarScanner for Gradle

Configure the property:

```kotlin
sonar {
    properties {
        property(
            "sonar.coverage.jacoco.xmlReportPaths",
            layout.buildDirectory.file("reports/jacoco/test/jacocoTestReport.xml").get().asFile.absolutePath
        )
    }
}
```

This snippet illustrates providing an absolute path inside the build script. The SonarScanner for Gradle API varies across plugin versions; use the syntax matching your installed version and ensure the report generation task completes before the analysis task.

## 6. Multi-Module Projects

In a multi-module project, each module may run tests and produce its own execution data. If reporting is only configured at the root while execution data is scattered across modules, reports may miss data or reflect only part of the codebase.

Two common approaches exist:

1. Generate separate reports for each module and configure the scanner to read each module's XML.
2. Generate an aggregate report combining execution data across modules and import the aggregated report.

### Maven `report-aggregate`

The JaCoCo Maven Plugin provides the `report-aggregate` goal to create an aggregated report from the project and related modules. Typically, an aggregator/reporting module declares dependencies on the modules to include in the report.

Example high-level structure:

```text
root-project/
  pom.xml
  service-a/
    pom.xml
  service-b/
    pom.xml
  coverage-report/
    pom.xml
```

In the `coverage-report` module, you can configure:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.12</version>
    <executions>
        <execution>
            <id>aggregate-report</id>
            <phase>verify</phase>
            <goals>
                <goal>report-aggregate</goal>
            </goals>
            <configuration>
                <formats>
                    <format>XML</format>
                    <format>HTML</format>
                </formats>
            </configuration>
        </execution>
    </executions>
</plugin>
```

The default output path is typically under `target/site/jacoco-aggregate/`, such as `jacoco.xml`. Dependencies between the aggregator and modules, reactor order, and source/class mappings determine report contents. Inspect the actual output rather than assuming the report covers every module.

### Gradle Multi-Project

With Gradle, use the JaCoCo report aggregation mechanism suited to your Gradle version and project structure. Ensure:

- Required test tasks have executed.
- Execution data from each module is collected.
- The report aggregation task depends on the appropriate test tasks.
- Class and source directories for all modules are included in the report.
- The scanner reads the aggregate XML or individual module XMLs as configured.

Do not manually build a single XML file by concatenating module XML reports. Use supported aggregation tasks to combine execution data and metadata with valid structure.

## 7. Unit Tests and Integration Tests

Unit tests typically run in their own JVM/task. Integration tests may run in a separate JVM, container, or forked process. If the JaCoCo agent is not attached to that specific process, execution data from that test group will not appear.

Clearly define the coverage target:

- Unit tests only.
- Unit and integration tests.
- Selected contract or component tests.

If combining multiple runs, configure JaCoCo so tasks write execution data to appropriate files and generate a combined report after all tests finish. Avoid letting multiple JVMs overwrite the same execution data file if fork/parallel settings do not support concurrent writes.

### Checking Whether the Agent Is Active

- Check test JVM logs for the JaCoCo agent argument.
- Verify the `.exec` file is created/updated after tests.
- Check whether tests actually ran or were skipped.
- Check fork configuration in Surefire/Failsafe or Gradle test tasks.
- Check whether custom JVM args overwrite the agent argument.

If the `.exec` file exists but the XML report shows no coverage, the issue may lie in the report step, class/source mapping, or the XML not being generated from the current execution data.

## 8. Excluding Out-of-Scope Code

Not every class in the repository belongs in the coverage denominator. Generated code, vendor code, or auto-generated adapters can be excluded per policy. However, overly broad exclusions can artificially inflate coverage.

Determine:

- Which source directories are production code.
- Where generated sources reside and which patterns identify them.
- Whether test utilities and fixtures are counted.
- Whether vendor/third-party sources exist in the repository.
- Whether exclusions apply to JaCoCo reports, Sonar analysis, or both.

JaCoCo exclusions affect the data/report generated. Scanner exclusions affect the analyzed source scope. Both configurations must align; if a class is excluded from the report while the scanner still analyzes it, coverage results may lack data for that class.

Do not exclude files merely because they have low coverage or fail the Quality Gate. Every exclusion requires rationale, a narrow scope, and review.

## 9. Integrating the Report into a CI Pipeline

The pipeline must run tests, generate the XML report, and invoke the scanner in the right order. Artifacts can be archived for diagnostics or passed between jobs.

### GitHub Actions Example with Maven

```yaml
name: verify-and-analyze

on:
  pull_request:
  push:
    branches: [main]

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Build, test and create JaCoCo XML
        run: ./mvnw -B clean verify

      - name: Verify JaCoCo report
        run: test -s target/site/jacoco/jacoco.xml

      - name: Analyze with SonarQube
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
        run: >-
          ./mvnw -B sonar:sonar
          -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

This is an illustrative example. Action versions, JDK, scanner plugin, server URL, and token must be configured per project policy. Actions can be pinned by commit SHA in environments requiring supply-chain controls. Do not put tokens in commands or committed files; use a secret store. With SonarScanner for Maven, avoid inadvertently running build/tests a second time if the pipeline already produced reports in an earlier job.

### When Tests and Scanner Run in Separate Jobs

When splitting jobs, transfer the XML report (and other necessary files per configuration) via the artifact store. The scanner job must download the exact artifact from the same pipeline/run and commit SHA. Do not use a coverage report produced from another commit or an untagged "latest" artifact.

Example flow:

```text
Job test:
  checkout commit SHA
  -> build/test with JaCoCo agent
  -> generate jacoco.xml
  -> upload artifact tagged with run ID and SHA

Job analysis:
  checkout same commit SHA
  -> download artifact from exact run
  -> verify XML file exists
  -> run scanner with sonar.coverage.jacoco.xmlReportPaths
```

## 10. Verifying the XML Report Before Import

Before running the scanner, perform at least these checks:

1. The XML file exists at the configured path.
2. File size is greater than 0 bytes.
3. File modification timestamp belongs to the current run.
4. XML is structurally valid and contains appropriate counters.
5. The report contains sources/classes matching the analyzed revision.
6. The report is not a stale artifact restored from cache.

Example quick shell check:

```bash
REPORT="target/site/jacoco/jacoco.xml"

if [ ! -s "$REPORT" ]; then
  echo "JaCoCo XML report is missing or empty: $REPORT" >&2
  exit 1
fi

grep -m 1 '<report ' "$REPORT"
```

`grep` is only a quick check to confirm a report element exists, not a substitute for an XML parser or full validation. In production pipelines, use an XML parser to verify well-formedness and ensure required counters are present.

### Inspecting the Report via HTML

Open `index.html` generated by JaCoCo to inspect packages/classes/lines. The HTML report helps developers see which lines lack tests; the XML report is for machine import. If HTML contains data yet SonarQube shows no coverage, focus on checking the path property, scanner logs, and source mapping.

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| No `.exec` file | Agent not loaded, tests did not run, or `argLine` overwritten | Check test JVM args, Surefire/Failsafe, and logs |
| `.exec` exists but no XML | Report goal/task did not run or does not depend on tests | Run `report`/`jacocoTestReport` after tests |
| XML exists but is empty/missing counters | No test execution data or class mapping mismatch | Check tests, class files, and JaCoCo execution data |
| HTML shows coverage but SonarQube does not | Scanner cannot find XML or wrong property | Check `sonar.coverage.jacoco.xmlReportPaths` and scanner logs |
| Scanner reports file not found | Relative path resolved from an unexpected base directory | Use accurate relative or absolute paths; check working directory |
| Coverage drops to 0 after splitting CI jobs | XML not transferred via artifact or downloaded wrong run | Check artifact name, run ID, and commit SHA |
| Some modules have coverage, others do not | Only one module reported or aggregate missing dependencies/modules | Check module reports and aggregation configuration |
| Sudden coverage drop | Tests skipped, source scope changed, stale report, or module added | Compare test counts, source scope, report timestamps, and baseline |
| Report does not match source files | Source path/class mapping mismatches scanner workspace | Align checkout, module paths, and revision |
| Integration tests not counted | JaCoCo agent not attached to integration test JVM | Configure separate agent/task and merge execution data |
| Build reports incompatible JaCoCo version | JDK/bytecode newer than supported by JaCoCo | Upgrade JaCoCo to a compatible version and re-run |

### Diagnostic Order

- Step 1: confirm the test task actually ran and was not skipped.
- Step 2: confirm the agent loaded into the proper JVM.
- Step 3: verify the `.exec` file was created/updated.
- Step 4: run the report goal/task and inspect `jacoco.xml`.
- Step 5: open the HTML report to confirm coverage data.
- Step 6: check the scanner property and actual path.
- Step 7: read scanner logs to verify the XML was imported.
- Step 8: verify source paths, modules, commit SHA, and report artifacts.
- Step 9: re-run analysis and compare results on the same revision.

## 12. Reading Scanner Logs During Coverage Import

When XML is not imported, scanner logs typically show whether the property was read and whether the report path was found. Search for messages mentioning JaCoCo XML report, coverage report path, file not found, or parse error.

Questions to answer:

- Which base directory is the scanner running from?
- What is the final resolved value of `sonar.coverage.jacoco.xmlReportPaths`?
- Does the file exist inside the scanner's own workspace?
- Was the XML parsed successfully?
- Do source files in the XML map to source files the scanner is analyzing?
- Does the report belong to the exact commit?
- Are there multiple report paths where one failed?

Do not check the file only in the test job and assume the scanner job sees it too. If two jobs use separate workspaces, the report must be transferred via artifact and verified after download.

## 13. Coverage on New Code and Quality Gates

After a successful import, the quality platform can display overall coverage and New Code coverage depending on configuration. A Quality Gate can require a minimum coverage threshold for new code to encourage testing changes.

Before using coverage as a merge-blocking condition, verify:

- XML reports are imported reliably for every module under measurement.
- New Code definition and SCM metadata are accurate.
- Coverage is calculated over the exact source scope.
- Tests execute on the same commit as the scanner.
- Generated code/exclusions are applied consistently.
- The team understands that coverage does not measure assertion quality or test suitability.

Do not set arbitrarily high thresholds merely to make dashboards look good. Use baselines, business risk, and test-authoring capacity to select thresholds. For legacy code, prioritize New Code coverage while planning module-by-module overall coverage improvements.

## 14. Hands-On Exercise: Generating and Importing into SonarQube

Perform this on a Java project with unit tests and permission to run a scanner against a test SonarQube project.

### Part A: Configure JaCoCo

1. Add `jacoco-maven-plugin` to `pom.xml`.
2. Configure `prepare-agent` to instrument the test JVM.
3. Configure the `report` goal to run after tests, such as in the `verify` phase.
4. Enable XML reporting; optionally enable HTML for visual inspection.
5. Run `./mvnw clean verify`.
6. Confirm `.exec`, `jacoco.xml`, and `index.html` are created in expected locations.

### Part B: Inspect the Report

1. Open the JaCoCo HTML report.
2. Select a tested class.
3. Inspect covered and uncovered lines.
4. Check branch coverage if the class contains conditionals.
5. Cross-check test cases to see whether tests assert key behaviors.

### Part C: Import the XML

1. Configure `sonar.coverage.jacoco.xmlReportPaths` pointing to the XML.
2. Run the scanner after the report has been generated.
3. Read scanner logs to confirm the report was detected and imported.
4. Wait for the server to complete analysis.
5. Open the project dashboard and view coverage.
6. If data is missing, check paths, source mapping, and commit SHA.

### Part D: Controlled Failure Experiment

1. Change the property to a non-existent path in the test environment.
2. Run the scanner and observe logs.
3. Restore the correct path.
4. Re-run the pipeline from the report generation step.
5. Compare results to understand the difference between a missing report and genuinely 0% coverage.

Do not commit an invalid path configuration to release branches or production environments. The goal is to understand diagnostics in a reversible experiment.

## 15. JaCoCo Integration Completion Checklist

- [ ] JaCoCo version is compatible with the JDK and build tool.
- [ ] JaCoCo agent loads into the exact JVM running tests.
- [ ] Test tasks actually run and produce results.
- [ ] `.exec` execution data file is created/updated.
- [ ] Report goal/task runs after tests.
- [ ] XML report is enabled and created at a deterministic path.
- [ ] HTML report can be opened for visual inspection.
- [ ] Multi-module reports cover the intended analyzed modules.
- [ ] Unit/integration tests are included per defined targets.
- [ ] Exclusions do not unintentionally drop business code.
- [ ] `sonar.coverage.jacoco.xmlReportPaths` points to the exact XML.
- [ ] Scanner runs after the XML report is ready.
- [ ] If jobs are split, the report is transferred from the exact pipeline/run and commit SHA.
- [ ] Scanner logs confirm the report was found and imported.
- [ ] Dashboard coverage matches the JaCoCo report within the corresponding scope.
- [ ] Quality Gate uses coverage only after data and baselines are verified.

## Conclusion

To integrate coverage from JaCoCo, first attach the agent to the test-running JVM to collect execution data, then generate an XML report from execution data, bytecode, and corresponding sources. SonarScanner reads the XML via `sonar.coverage.jacoco.xmlReportPaths` after the report is ready; HTML reports help developers inspect details but do not replace XML for import. For multi-module projects or split-job pipelines, aggregate/transfer reports with the right modules, run IDs, and commit SHAs. By verifying the agent, `.exec`, XML, scanner paths, and source mappings, teams can rely on coverage as evidence for reviews and Quality Gates without confusing missing reports with genuinely low coverage.
