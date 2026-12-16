# Linking Verification Tasks to Gradle check or Maven verify

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and coverage, duplication, and complexity metrics. For Java projects, Gradle and Maven provide lifecycle tasks or phases to combine builds, tests, and other verification steps into a process that can be invoked consistently.

Gradle has the commonly used lifecycle task **check**; Maven has the lifecycle phase **verify**. These are appropriate integration points to require quality checks to run alongside the project verification workflow. However, checks running inside the build must be distinguished from analysis submitted to a code quality platform. Check or verify can run tests, style checks, static analysis, and generate reports. Scanners such as SonarScanner typically need to be invoked explicitly once inputs are ready; the server side may continue processing asynchronously before returning a Quality Gate.

This lesson presents how to link verification tasks to Gradle check and Maven verify, generate and import reports, configure dependency ordering, distinguish build failures from quality gate failures, handle multi-module projects, and ensure results are tied to the exact commit in CI.

## 1. Role of Gradle check and Maven verify

### 1.1. Gradle check Is a Lifecycle Task

With the Java plugin, Gradle provides the check task to aggregate project verification steps. The test task is part of the verification workflow; plugins such as Checkstyle, PMD, or other verification plugins can add corresponding tasks to the check lifecycle according to the plugin's integration mechanism.

When a developer or CI runs:

~~~bash
./gradlew check
~~~

Gradle executes the check task along with configured dependent tasks. The goal is a single common entry point to verify the project before merging or releasing.

The check task does not automatically mean every quality tool is integrated. Teams must determine which plugins are applied, which tasks are created, and whether the dependency graph actually includes them in check.

### 1.2. Maven verify Is a Lifecycle Phase

Maven has a sequence of lifecycle phases. The verify phase sits after test, package, integration-test, and earlier phases in the default lifecycle. When running:

~~~bash
mvn -B clean verify
~~~

Maven executes phases preceding verify in lifecycle order. Plugin goals bound to corresponding phases run at their configured points.

Verify is the right point to require builds, tests, and declared verification steps. However, a plugin runs only if its goal is bound to the lifecycle or invoked directly. Having a pom.xml file does not automatically mean Checkstyle, JaCoCo, SpotBugs, or scanners all ran.

### 1.3. Comparing the Two Integration Points

| Aspect | Gradle | Maven |
|---|---|---|
| Common verification point | Task check | Lifecycle phase verify |
| Organization model | Task graph and dependencies | Lifecycle phases and plugin goal executions |
| Unit test checks | Task test is usually included in check | Surefire usually runs in the test phase |
| Integration tests | Can use dedicated task/plugin | Failsafe is usually bound to integration-test and verify |
| Static analysis | Plugins create tasks and can wire into check | Plugin goals are bound to phases or invoked directly |
| Coverage report | JaCoCo report task | JaCoCo report goal |
| Server analysis | Usually a separate scanner task | Usually invokes sonar:sonar separately or after verify |
| Ordering control | dependsOn, finalizedBy, task graph | Phase binding and execution order |

Both can establish a unified checkpoint. The difference lies in the execution model: Gradle orchestrates a task graph, while Maven orchestrates plugin goals by lifecycle phase.

## 2. Distinguishing Local Verification and Server-Side Inspection

A Java pipeline typically has at least two verification layers.

**Local verification** runs inside the build tool and can usually fail immediately when errors are detected:

- Compiling sources.
- Running unit tests and integration tests.
- Checking formatting or coding conventions.
- Static analysis via Checkstyle, PMD, SpotBugs, or similar tools.
- Generating coverage reports.
- Checking local thresholds if supported by plugins.

**Server-side inspection** sends sources and reports to a quality platform to aggregate:

- Issues by rule and quality profile.
- Coverage, duplication, and complexity.
- Classification of New Code and Overall Code.
- Quality Gate per project policy.
- Analysis results that can be displayed on PRs.

These two layers complement each other. A build can pass Checkstyle and unit tests yet lack a Quality Gate result because the scanner has not run or the server is still analyzing. Conversely, the scanner may finish analyzing even though the build failed a mandatory test.

### 2.1. Reference Execution Sequence

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Gradle check or Maven verify"]
    B --> C["Compile and test"]
    C --> D["Static analysis tasks"]
    C --> E["Coverage report"]
    D --> F["Local verification checks"]
    E --> G["Validate report and source mapping"]
    F --> H["Prepare scanner"]
    G --> H
    H --> I["Submit server analysis"]
    I --> J["Wait for analysis completion"]
    J --> K["Read Quality Gate"]
    K --> L["Update PR status"]
~~~

The diagram shows the logical flow. Some static analysis tasks can run in parallel with tests if they do not depend on test outputs. The scanner should start only once the reports it needs have been generated and verified.

### 2.2. Why You Should Not Lump Everything Into One Uncontrolled Command

You can create a single CI command to run the build and scanner, yet the pipeline still needs to distinguish:

- Did the build tool complete?
- Were test reports generated?
- Is the coverage report valid?
- Did the scanner submit data?
- Did server analysis complete?
- Did the Quality Gate pass?

Looking only at the final exit code may prevent the team from knowing whether a failure came from compilation, tests, scanner, network, or gate. Keep steps and statuses clear enough for investigation.

## 3. Linking Checks to Gradle check

Gradle allows plugins to create tasks and wire them into the task graph. The objective is that when running check, the project's mandatory checks are also scheduled.

### 3.1. Applying Required Plugins

A Java project can use the Java plugin alongside verification and coverage plugins:

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
    pmd
}
~~~

The plugins above illustrate common capabilities:

- Java plugin provides compile, test, check, and related build tasks.
- JaCoCo creates tasks to collect and export coverage.
- Checkstyle checks coding conventions.
- PMD analyzes certain structural and code quality issues.

If using SpotBugs or other plugins, verify task names, configuration, and how the plugin hooks into the lifecycle for the version in use.

### 3.2. Including Coverage Reports in check

Kotlin DSL example:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
}

tasks.check {
    dependsOn(tasks.jacocoTestReport)
}
~~~

Meaning:

- test runs the unit test suite.
- jacocoTestReport generates reports from execution data.
- check depends on the report task so the report is scheduled when running check.
- finalizedBy can be used to require the report task to run after tests, even when the test task finishes with failures; exact behavior must be verified against configuration and plugin versions.

In the example, dependencies are declared explicitly so readers know the report needs test output. When a project has multiple test tasks or source sets, configure corresponding reports instead of assuming a single test task covers everything.

If you only want the report after tests without making check depend directly on the report, another wiring approach can be chosen. What matters is that CI has the report before the scanner consumes it.

### 3.3. Including Static Analysis Tasks in check

Checkstyle and PMD have per-source-set tasks. Plugins may already wire these tasks into check; inspect the project's task graph to avoid duplicate declarations or omissions.

You can inspect the task graph with:

~~~bash
./gradlew check --dry-run
~~~

This command shows which tasks are scheduled without executing them. When a mandatory task is missing, check whether the plugin is applied, whether task names are right, and whether dependencies are configured.

If the project defines its own custom verification task, it can be attached to check:

~~~kotlin
tasks.named("check") {
    dependsOn("verifyArchitectureRules")
}
~~~

The name verifyArchitectureRules is only an illustrative custom project task. Ensure the task actually exists before using it in the build.

### 3.4. dependsOn, mustRunAfter, and finalizedBy

These three mechanisms have different roles:

| Mechanism | Effect | Automatically Adds Secondary Task to Graph? |
|---|---|---|
| dependsOn | Current task depends on another task | Yes |
| mustRunAfter | If both tasks are scheduled, enforces ordering | No |
| finalizedBy | Schedules a finalizer task after the specified task | Yes, as a finalizer |

A common configuration mistake is using mustRunAfter expecting the verification task to run automatically when invoking check. That is incorrect: mustRunAfter only adjusts ordering if both tasks are already in the graph.

Use dependsOn when check must require a mandatory task. Use mustRunAfter when two tasks are already scheduled and need ordering. Use finalizedBy when a post-processing action is needed, such as generating reports or collecting data after the main task.

### 3.5. Verifying the Task Graph and Execution Results

After configuring, run:

~~~bash
./gradlew clean check
~~~

Verify:

- Did the test task run?
- Did Checkstyle and PMD run for the required source sets?
- Was the coverage report generated?
- Which tasks were skipped and why?
- Does a rule-violating task fail check according to policy?
- Are reports written to the paths expected by the scanner?

Do not rely solely on final logs like BUILD SUCCESSFUL. Confirm that mandatory tasks actually executed or were validly skipped due to up-to-date/cache status.

## 4. Linking Checks to Maven verify

Maven uses plugin goals bound to lifecycle phases. A sound configuration ensures the verify command runs mandatory verification steps under the same convention on developer machines and CI.

### 4.1. Surefire and Failsafe

Maven Surefire typically runs unit tests in the test phase. Maven Failsafe is used for integration tests and is typically bound to integration-test and verify so post-integration-test steps can run before determining the final outcome.

The command:

~~~bash
mvn -B clean verify
~~~

executes phases before verify in the default lifecycle. If the project needs integration tests, check Failsafe configuration and test naming conventions to ensure they are discovered.

Running only mvn test does not execute phases after test such as package, integration-test, and verify. Therefore, use verify in CI when policy requires full lifecycle verification.

### 4.2. Binding Checkstyle to verify

Illustrative Maven configuration example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-checkstyle-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>checkstyle-verification</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

The check goal can fail the build on violations per configuration. Versions must be managed in the POM or parent POM, configurations unified, and modules prevented from using differing versions if consistent results are desired.

### 4.3. Generating JaCoCo Reports in the Lifecycle

An illustrative configuration:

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
    <execution>
      <id>generate-report</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
      </goals>
    </execution>
    <execution>
      <id>check-coverage</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

prepare-agent configures the agent to collect data while tests run. report creates reports once execution data is available. check can enforce configured coverage rules.

Versions and configuration details must be selected based on the project's Maven, JDK, and JaCoCo versions. If the check goal is enabled, explicitly define thresholds and scope; do not copy a sample threshold into every module without reviewing baselines.

### 4.4. Binding SpotBugs or PMD

Other static analysis plugins can also be bound to verify or invoked in dedicated phases. Conceptual example:

~~~xml
<plugin>
  <groupId>com.github.spotbugs</groupId>
  <artifactId>spotbugs-maven-plugin</artifactId>
  <version>VERSION_DUOC_QUAN_LY</version>
  <executions>
    <execution>
      <id>spotbugs-verification</id>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Goal names and detailed configuration depend on the plugin version. Before applying, read documentation for the exact version in use and confirm whether the goal generates reports and fails the build on rule violations.

### 4.5. Verifying Plugin Goals Are Bound

Run:

~~~bash
mvn -B clean verify
~~~

Then inspect logs to confirm goals ran at the expected phases. For plugins managed through a parent POM, inspect the effective POM to see the actual configuration applied to each module.

If a plugin is declared only in pluginManagement, declaring the version and configuration does not automatically activate the plugin in the build. Verify that the plugin is declared in build or activated according to project mechanisms.

## 5. Feeding Reports into a Code Quality Platform

Gradle check or Maven verify can generate reports. The scanner needs to know report locations and corresponding sources to import results.

Commonly used report types:

| Report | Producing Source | Purpose |
|---|---|---|
| Unit test report | Surefire, Gradle Test, or corresponding runner | Displays test results |
| Integration test report | Failsafe or integration test task/plugin | Integration testing results |
| Coverage XML | JaCoCo or coverage tool | Imports coverage into analysis |
| Static analysis report | Checkstyle, PMD, SpotBugs, or dedicated scanner | Imports issues or views inspection results |
| Dependency report | Dependency scanner or corresponding plugin | Inspects dependent components |
| Analysis metadata | Scanner/CI | Associates results with project, branch, and commit |

Not every platform can import every report format. Check supported formats and corresponding properties in the scanner.

### 5.1. JaCoCo Report with Gradle

The JaCoCo Gradle plugin typically generates XML reports under the project's build reports directory. Default paths can vary by configuration, source set, or task.

A common path is:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

If the scanner requires a specific path, configure the coverage XML report path property suited to the plugin and scanner version in use. Do not assume the report was generated merely because the jacocoTestReport task appears in the build file.

### 5.2. JaCoCo Report with Maven

Maven JaCoCo reports are typically created under:

~~~text
target/site/jacoco/jacoco.xml
~~~

For multi-module projects or non-default report configurations, paths may differ. The scanner must receive each module's file or an aggregated report as supported by the platform.

### 5.3. Static Analysis Reports and Scanners

Some scanners analyze sources themselves using their own rule engines; some can import reports from external tools. Do not assume running Checkstyle or PMD automatically makes those findings appear in every platform.

Clarify:

- Which tool is the source of detections?
- Is the report in a supported format?
- Which property does the scanner need to import the report?
- Are rules managed in the quality profile or in local plugins?
- Could the same issue be double-counted across sources?
- How are local and server-side results merged?

## 6. Invoking the Scanner Once Inputs Are Ready

Scanners typically need sources, build context, and reports. Therefore, invoke the scanner after mandatory steps have produced those inputs.

### 6.1. Gradle

With SonarScanner for Gradle, the analysis task is usually invoked explicitly after build and report steps. An illustrative CI command:

~~~bash
./gradlew clean check sonar
~~~

Task names and configuration depend on the plugin version. In many setups, the sonar task is not automatically a dependency of check; invoking both in the same command ensures both are scheduled, though teams still must confirm the task graph and dependency order between them.

If the scanner requires a coverage report, ensure the report task completes before sonar reads the report. Configure dependencies/ordering appropriate to the task graph, and do not use mustRunAfter alone if the report task is not yet in the graph.

### 6.2. Maven

With SonarScanner for Maven, a common invocation runs lifecycle verification and then invokes the sonar goal:

~~~bash
mvn -B clean verify sonar:sonar
~~~

The sonar:sonar goal is explicitly invoked after verify in the command. It is not implicitly part of the default lifecycle verify phase. This ensures tests and reports have been generated before the scanner submits data.

Manage scanner plugin versions, server URL, project key, and credentials through CI secret mechanisms. Never write tokens into POMs or logs.

### 6.3. Waiting for Server-Side Analysis and Quality Gate

The scanner may submit data successfully and return a task ID while the server continues processing. The pipeline must wait for the final result using an integration mechanism supported by the platform.

Do not treat "scanner command exit code 0" as proof that the Quality Gate Passed. Verify:

- Analysis belongs to the right project and commit.
- Server has finished processing the task.
- Coverage reports were imported.
- Quality Gate result belongs to the current analysis.
- Final status is Passed or Failed.

If the server is Pending or Error, CI must surface the corresponding status and never use an old gate.

## 7. Complete Project-Level Gradle Example

The following Kotlin DSL example illustrates bundling tests, coverage, and local checks into check. Plugin versions and scanner properties must be managed per actual system.

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
    pmd
    id("org.sonarqube") version "VERSION_DUOC_QUAN_LY"
}

repositories {
    mavenCentral()
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.check {
    dependsOn(tasks.jacocoTestReport)
}

checkstyle {
    toolVersion = "VERSION_DUOC_QUAN_LY"
}

pmd {
    toolVersion = "VERSION_DUOC_QUAN_LY"
    isConsoleOutput = true
}
~~~

When this configuration is applied, running:

~~~bash
./gradlew clean check
~~~

requests check and its dependent tasks. However, verify whether Checkstyle and PMD tasks are added to check by the plugin version in use; if not, add explicit dependencies.

When server-side analysis is needed, invoke the scanner task once mandatory reports are ready:

~~~bash
./gradlew clean check sonar
~~~

In multi-module projects, scanner tasks and reports can have different configuration scopes. Check the task graph and properties of each module to avoid analyzing only the root module or missing source sets.

## 8. Complete Project-Level Maven Example

A POM can manage plugin versions and bind verification steps into the lifecycle. Abbreviated example:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>VERSION_DUOC_QUAN_LY</version>
    </plugin>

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
        <execution>
          <id>report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
          </goals>
        </execution>
      </executions>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>VERSION_DUOC_QUAN_LY</version>
      <executions>
        <execution>
          <id>checkstyle</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Run local verification:

~~~bash
mvn -B clean verify
~~~

Additionally run server-side analysis:

~~~bash
mvn -B clean verify sonar:sonar
~~~

The example POM does not yet show every needed configuration such as JaCoCo check rules, integration tests, SpotBugs, multi-module aggregation, or scanner properties. Add them according to the project's structure and versions.

## 9. Handling Ordering and Dependencies Correctly

### 9.1. Gradle Task Graph

In Gradle, tasks can be scheduled by dependsOn. If you only need to order two tasks that are already invoked, use mustRunAfter. If post-processing is needed after a primary task, use finalizedBy.

For example, the scanner needs the coverage report. Ensure the report task is scheduled and finishes before the scanner. Use dependsOn to ensure the report task is in the graph, then use appropriate task relationships to control ordering.

Do not configure a task with mustRunAfter and assume it runs automatically. Verify with --dry-run and execute the build in CI.

### 9.2. Maven Lifecycle Binding

In Maven, plugin goals are bound to phases. When running verify, Maven executes goals bound to phases before or at verify in lifecycle order.

If two plugins are both bound to verify, execution order is influenced by execution declaration order in the effective POM and Maven configuration. Do not rely on accidental ordering if one goal needs a report from another goal; verify the effective POM and actual logs.

### 9.3. Separating Local Gates and Remote Gates

Local checks can fail fast and help developers fix errors before sending PRs. Remote gates aggregate metrics, New Code, profiles, and platform policies. The two gate types may differ, but must be clearly documented.

For example:

- Checkstyle failure causes Gradle check or Maven verify to fail.
- Unit test failure causes the build to fail.
- Low coverage can fail a local JaCoCo check if configured.
- Scanner upload succeeds while server analysis is Pending.
- Quality Gate fails after the server finishes analyzing.

CI notifications must clearly state which check failed so developers do not confuse build errors with server policy failures.

## 10. Multi-Module and Large Projects

Java projects often have multiple modules. Each module can generate its own reports and have dependencies on other modules.

Determine:

- Which modules contain production code?
- Which modules contain tests?
- Which modules generate coverage reports?
- Is an aggregate report needed for the whole project?
- Does the scanner analyze each module or one overall project?
- Do source paths and binary paths match?
- Are there modules containing only parent POMs or build logic?
- Which modules are exempt from certain rules or metrics?

### 10.1. Gradle Multi-Project

Gradle has a root project and subprojects. Plugins can be applied at the root or per subproject. If a plugin is applied only at the root without configuring subprojects appropriately, report tasks might not cover every module.

Some projects use convention plugins to standardize:

- Java toolchain.
- Test framework.
- JaCoCo.
- Checkstyle/PMD.
- The check task.
- Report paths.
- Scanner properties.

Convention plugins avoid duplicating configuration and keep modules consistent.

### 10.2. Maven Multi-Module

Maven reactor builds run modules according to the dependency graph. A parent POM can manage plugin versions and configurations, while each module declares plugin executions by convention.

Aggregate coverage reports may need separate configuration. Do not sum module coverage percentages using a simple arithmetic mean if you want the total across eligible lines. Use report aggregation or an appropriately weighted formula.

### 10.3. Do Not Let Code-Free Modules Distort Metrics

Modules containing only POMs, documentation, or configuration may have no source code eligible for coverage. N/A status may be appropriate if verified. Do not fabricate dummy reports or assign 0% to modules with no executable code.

## 11. Managing JDK, Build Tool, and Plugin Versions

Inspection results can change when toolchains or plugin versions change. Manage versions consistently.

### 11.1. JDK and Toolchain

Gradle has Java toolchains to select the JDK for compiling and running tests. Maven can use the compiler plugin, toolchains, or CI environment configuration. Ensure local and CI JDKs are compatible with the project.

If the scanner runs on a different JDK than the build, verify scanner requirements and bytecode targets. Do not upgrade the JDK only in CI without updating build configuration and testing compatibility.

### 11.2. Gradle Wrapper and Maven Wrapper

Use the Gradle Wrapper or Maven Wrapper to pin the build tool version to the repository. This ensures developers and CI use the same version.

Example:

~~~bash
./gradlew --version
./mvnw --version
~~~

Do not rely on globally installed Gradle or Maven on runners when the repository already includes a wrapper.

### 11.3. Managing Plugin Versions

Plugin versions should be declared centrally in build logic, version catalogs, pluginManagement, or parent POMs according to project conventions. Avoid dynamic or unverified versions because results can shift between runs.

When upgrading plugins:

1. Read release notes and compatibility details.
2. Check JDK, Gradle/Maven, and scanner versions.
3. Run local verification.
4. Compare before and after reports.
5. Check rule or metric changes.
6. Record versions in evidence.

## 12. Ensuring Reports and Analysis Belong to the Exact Commit

A report can exist yet have been generated from a different source revision. This is a serious error because the scanner may combine current code with old coverage.

In CI, retain:

- Commit SHA.
- Branch and PR identifier.
- Pipeline run ID.
- Gradle/Maven version.
- JDK version.
- Scanner version.
- Source scope and exclusions.
- Report paths.
- Analysis task ID.

If the pipeline runs multiple jobs on different runners, publish and download artifacts tied to the exact pipeline run. Do not pull the latest report from the branch, as it may belong to a different commit.

### 12.1. Checking Reports Before Running the Scanner

Before invoking the scanner, confirm:

- Reports exist and are non-empty.
- XML is parseable.
- Source and coverage data are present.
- Report paths match scanner properties.
- Reports belong to the current commit.
- Every required module generated a report.
- No stale report was picked up by mistake.

If a report is Missing or Invalid, halt the analysis step requiring that report and report the cause. Never treat a missing report as 0 coverage or N/A without evidence.

### 12.2. Asynchronous Analysis

After the scanner submits data, the server may continue processing. The pipeline must wait for the task to complete and read the Quality Gate for the exact analysis ID. Do not use a previous run's gate result if the current task is Pending or Error.

## 13. Integrating into CI and PRs

A reference Java pipeline:

~~~mermaid
flowchart TD
    A["Push / Pull Request"] --> B["Checkout exact commit"]
    B --> C["Set up JDK and wrapper"]
    C --> D["Gradle check or Maven verify"]
    D --> E["Verify tests and static analysis"]
    E --> F["Validate coverage/report artifacts"]
    F --> G["Run scanner"]
    G --> H["Wait for server analysis"]
    H --> I["Read Quality Gate"]
    I --> J{"Gate Passed?"}
    J -->|Yes| K["Publish PR check Passed"]
    J -->|No| L["Publish PR check Failed"]
    J -->|No result yet| M["Pending / Error with cause"]
~~~

CI should have distinct steps or structured logs to distinguish:

- Build failed.
- Unit/integration test failed.
- Local static analysis failed.
- Required report missing.
- Scanner execution error.
- Server analysis pending or error.
- Quality Gate failed.

### 13.1. CI Command Example with Gradle

~~~bash
./gradlew --no-daemon clean check
./gradlew --no-daemon sonar
~~~

The example splits into two steps so reports can be published after check and the scanner is invoked only when local conditions pass. If the scanner must run even when tests fail to collect partial results, configure artifact and failure handling explicitly; do not accidentally ignore test failures.

### 13.2. CI Command Example with Maven

~~~bash
./mvnw -B -ntp clean verify
./mvnw -B -ntp sonar:sonar
~~~

They can be run in one command:

~~~bash
./mvnw -B -ntp clean verify sonar:sonar
~~~

Splitting steps often helps separate local verification from server analysis and save intermediate artifacts. Combining them can be simpler, but requires ensuring the scanner runs only after required reports exist.

### 13.3. Credentials and Secrets

Scanner tokens or repository credentials must be stored in the CI secret store. Inject them into processes via the platform's secure mechanism, avoiding printing values into command logs, POMs, build.gradle, or artifacts.

Do not use unmanaged personal credentials. Use a service account with least privilege and a token rotation process.

## 14. Investigating When check or verify Does Not Run Properly

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Gradle check does not run Checkstyle | Plugin not applied or task not wired into check | Inspect plugins and task graph with --dry-run |
| Gradle report does not exist | Report task not scheduled or tests produced no data | Check task graph, test task, and report path |
| Gradle uses task ordering yet task does not run | Used mustRunAfter without dependsOn | Inspect graph and add dependency if needed |
| Maven verify does not run plugin | Goal not bound to lifecycle or plugin only in pluginManagement | Inspect effective POM and goal logs |
| Maven test runs yet integration tests do not | Failsafe not configured or only test phase invoked | Check plugin execution and run verify |
| Scanner does not receive coverage | Incorrect report path or format | Check XML and scanner properties |
| Gate reads stale results | Did not wait for current analysis or wrong task ID | Cross-check commit and analysis ID |
| Local build Passed yet PR Failed | Server-side gate has different conditions | Read gate details and New Code metrics |
| CI differs from developer machine | Inconsistent JDK, wrapper, plugins, or dependencies | Compare toolchain and lock/version configuration |
| One module lacks coverage | Module has no source/test or missing report aggregation | Verify N/A vs. Missing and module scope |

## 15. Mistakes to Avoid

1. **Assuming check automatically runs every plugin:** verify the task graph.
2. **Assuming verify automatically runs every plugin goal:** only bound or explicitly invoked goals execute.
3. **Using mustRunAfter instead of dependsOn:** secondary tasks may not be scheduled.
4. **Reading coverage before reports are generated:** leads to Missing status or stale data.
5. **Treating scanner upload success as gate Passed:** the server may not have finished processing.
6. **Failing to separate local checks from remote gates:** makes failure causes hard to pinpoint.
7. **Using unpinned plugin versions:** results can shift unpredictably.
8. **Skipping integration tests:** invoking mvn test instead of verify when policy requires integration-test.
9. **Not checking multi-module setups:** some modules may be omitted.
10. **Mixing reports across commits:** produces wrong coverage results.
11. **Putting tokens in build files:** risks credential exposure.
12. **Using one threshold for all modules:** fails to reflect baselines and risk.
13. **Treating missing reports as N/A:** hides pipeline errors.
14. **Not verifying which tasks/goals actually ran:** a green build does not prove mandatory checks executed.

## 16. Java Inspection Integration Checklist

Before putting Gradle or Maven into CI, verify:

- [ ] Correct lifecycle point chosen: Gradle check or Maven verify.
- [ ] Required plugins and tasks/goals identified.
- [ ] Tasks or goals are actually wired into the lifecycle.
- [ ] Gradle dependencies properly use dependsOn, mustRunAfter, or finalizedBy.
- [ ] Maven plugin goals are bound to appropriate phases.
- [ ] Unit tests and integration tests run per policy.
- [ ] Coverage agent is enabled when tests run.
- [ ] JaCoCo XML report is generated and readable.
- [ ] Static analysis reports are generated if the scanner needs to import them.
- [ ] Report paths match scanner configuration.
- [ ] Multi-module reports cover the right modules.
- [ ] JDK, Gradle/Maven wrapper, and plugin versions are managed.
- [ ] Scanner runs after required inputs are ready.
- [ ] Server analysis is awaited until final status.
- [ ] Quality Gate result belongs to the right commit and analysis ID.
- [ ] CI distinguishes build/test failures from Quality Gate failures.
- [ ] Credentials are stored in the secret store.
- [ ] Artifacts and logs are traceable by pipeline run.
- [ ] Missing, Invalid, Pending, and N/A are handled separately.
- [ ] PR displays failure cause and next action.

## Conclusion

Gradle check and Maven verify provide integration points to bundle Java verification steps into a unified workflow. With Gradle, understand the task graph and properly use dependsOn, mustRunAfter, or finalizedBy; with Maven, bind plugin goals to lifecycle phases or invoke them explicitly. Tests, static analysis, and JaCoCo reports must be generated before the scanner consumes them. Server-side analysis is typically a separate step and must be awaited before reading the Quality Gate. When teams verify that tasks/goals actually run, reports have the right format and revision, multi-module setups and toolchain versions are managed, and build failures are separated from gate failures, continuous inspection becomes a stable part of the Java workflow from local development to PRs and CI.
