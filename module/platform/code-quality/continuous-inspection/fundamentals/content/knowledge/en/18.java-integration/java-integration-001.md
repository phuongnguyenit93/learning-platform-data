# The Role of Gradle, Maven, and the Project Verification Lifecycle

In a Java project, Gradle and Maven orchestrate the process of turning source code into artifacts that can be tested, packaged, and deployed. They manage dependencies, plugins, compiler configuration, test tasks, coverage reports, and quality checks. Thanks to a clearly declared build lifecycle, the same command can run on a developer's machine and in CI to produce repeatable results.

In continuous inspection, the build tool is the bridge between source code and quality evidence. A pipeline that only compiles successfully does not prove the project has been verified: unit tests might not have run, integration tests might have been skipped, coverage reports might not have been generated, and static analysis might not have been executed. The team needs to understand which command runs which steps, which tasks or goals are triggered, which artifacts are produced, and which conditions cause the build to fail.

This lesson explains the role of Gradle and Maven, how they organize dependencies and plugins, the difference between phase-based lifecycles and task graphs, how to integrate tests, coverage, and static analysis, and how to standardize the verification lifecycle across commits, pull requests (PRs), and CI.

## 1. What Do Build Tools Solve?

Build tools automate the steps required to create and verify software. For a Java project, the tasks typically include:

- Reading the source set structure and project configuration.
- Downloading dependencies and plugins from repositories.
- Compiling source code against the selected Java version.
- Running unit tests and integration tests.
- Building a JAR, WAR, or other artifact.
- Generating test and coverage reports.
- Running style, bug pattern, and security rule checks.
- Packaging artifacts along with required metadata.
- Exporting artifacts to a local repository or publishing them to a remote repository.

Build tools allow the team to define these tasks in reviewable configuration stored in version control. A new developer can use the wrapper to run the repository's exact build tool version instead of manually installing an arbitrary version.

### 1.1. Distinguishing Build from Verification

**Build** typically includes compilation and artifact creation. **Verification** checks whether the artifact and source code satisfy the declared quality conditions.

A compile command can succeed even if tests would fail because tests have not run. A test command can succeed without generating a coverage report. A package command can produce a JAR without running integration tests or static analysis.

Therefore, when reading a pipeline, it is necessary to answer specifically:

1. Are main sources compiled?
2. Are test sources compiled?
3. Are unit tests run?
4. Are integration tests run?
5. Is a coverage report generated?
6. Are coverage thresholds checked?
7. Are static analysis and quality rules executed?
8. Is the final artifact produced?
9. Are reports and artifacts stored for review?

Command names like build, verify, or check do not by themselves guarantee that all of the steps above are configured. You must inspect the repository's actual lifecycle, task graph, and plugins.

## 2. Gradle and Maven: Two Ways to Organize the Build Process

Gradle and Maven both support dependency management, compilation, testing, packaging, and plugins. The major difference lies in how they model the workflow.

- Maven organizes work into **lifecycles** consisting of ordered **phases**. Plugin goals are bound to phases for execution.
- Gradle organizes work into **tasks** and builds a **task graph** based on dependency relationships. Tasks can be flexibly configured and wired together.

| Aspect | Maven | Gradle |
|---|---|---|
| Primary configuration | XML in pom.xml | Groovy DSL or Kotlin DSL |
| Execution model | Lifecycle, phases, and plugin goals | Task graph and task dependencies |
| Conventions | Strongly standardized structure and lifecycle | Conventions combined with customizability |
| Dependencies | Declared in POM, scopes | Configurations such as implementation, testImplementation |
| Plugins | Plugin goals bound to phases | Plugins apply tasks and conventions |
| Multi-module | Parent POM and reactor | Root project and subprojects |
| Wrapper | Maven Wrapper | Gradle Wrapper |
| Well suited for | Projects needing clear conventions, standard POMs, and the Maven ecosystem | Projects needing flexible task graphs, custom build logic, or convention plugins |

Neither tool is always better. Choose a tool based on project structure, existing ecosystem, operational capability, and build needs. What matters is that the configuration is transparent, reproducible, and runnable in CI.

## 3. The Maven Lifecycle and Verification Phases

Maven has independent lifecycles, of which the most common are the default lifecycle, clean lifecycle, and site lifecycle. The default lifecycle orchestrates steps from project validation through artifact deployment.

Some important phases:

| Phase | Common Role |
|---|---|
| validate | Checks project structure and validity |
| initialize | Initializes build state |
| generate-sources | Generates source code if any |
| process-sources | Processes sources before compilation |
| compile | Compiles main sources |
| process-classes | Processes bytecode after compilation |
| generate-test-sources | Generates test sources if any |
| test-compile | Compiles test sources |
| test | Runs unit tests via the configured plugin |
| prepare-package | Prepares before packaging |
| package | Creates JAR, WAR, or corresponding artifact |
| pre-integration-test | Prepares the integration test environment |
| integration-test | Runs integration tests if the plugin is configured |
| post-integration-test | Cleans up or tears down the test environment |
| verify | Runs additional checks and verifies the artifact |
| install | Installs the artifact into the local Maven repository |
| deploy | Publishes the artifact to a remote repository |

Maven executes phases sequentially when a user invokes a phase. For example, invoking verify runs the preceding phases in the default lifecycle up to verify. Invoking package does not automatically run subsequent phases such as integration-test and verify.

### 3.1. Maven Goals and Phases

A phase is a point in the lifecycle. A goal is a specific operation provided by a plugin. A plugin goal can be bound to a phase in the POM or invoked directly.

For example:
- The Compiler plugin provides the compilation goal.
- The Surefire plugin provides the goal to run unit tests.
- The Failsafe plugin provides goals to run integration tests.
- The JaCoCo plugin provides goals to collect and generate coverage reports.
- Checkstyle or SpotBugs plugins provide code analysis goals.

When reading a POM, you need to check which phase a plugin goal is bound to. Merely seeing a plugin declared is not enough to conclude that its goal will run in every Maven command.

### 3.2. Commonly Used Maven Commands

~~~bash
./mvnw validate
./mvnw compile
./mvnw test
./mvnw package
./mvnw verify
./mvnw install
~~~

Practical meaning:

- validate runs only up to the validate phase.
- compile runs preceding phases and compiles main sources.
- test runs up to the test phase, including compilation and bound unit tests.
- package runs through test and then creates the artifact.
- verify runs up to the verify phase, making it suitable as an aggregate checkpoint if plugins are configured properly.
- install continues to install and places the artifact into the local repository.

In CI checking PRs, the verify command is usually more appropriate than compile or package because it can include verification steps bound before the verify phase. However, the team must confirm that integration tests, coverage, and quality plugins are actually bound to the lifecycle.

### 3.3. The Clean Lifecycle Is Independent

Maven clean is a separate lifecycle. The clean command deletes old build outputs, typically the target directory. When invoking:

~~~bash
./mvnw clean verify
~~~

Maven runs the clean lifecycle and then runs the default lifecycle up to verify. This helps avoid using stale outputs during a clean verification run, but increases build time compared to an incremental build.

Not every local run requires clean. In CI that creates a fresh workspace, stale outputs usually do not exist; with caches or reused workspaces, it is necessary to clearly understand how artifacts are isolated.

## 4. Maven Wrapper and Project Configuration

Maven Wrapper allows a repository to specify the Maven version used by the project. Developers and CI run the wrapper instead of depending on a globally installed Maven.

Common files:
- mvnw and mvnw.cmd: wrapper scripts for Unix-like systems and Windows.
- .mvn/wrapper/maven-wrapper.properties: Maven distribution information.
- pom.xml: project, dependency, and plugin configuration.

Example command:

~~~bash
./mvnw -B clean verify
~~~

Depending on the repository, the wrapper may download the Maven distribution on the first run. CI needs appropriate caching and control over download sources.

### 4.1. POM and Dependencies

A POM can declare:
- Coordinates: groupId, artifactId, version.
- Packaging: jar, war, or another type.
- Properties such as Java release.
- Dependencies and scopes.
- Dependency management.
- Build plugins.
- Profiles and repositories.

Abbreviated configuration example:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.0</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
~~~

The example illustrates how declarations are written, not a recommendation to pin those exact versions for every project. In a real project, dependency versions should be managed centrally, reviewed for security updates, and locked when build reproducibility is required.

### 4.2. Dependency Scopes

Scopes affect the classpath and where a dependency is used. Common scopes include:
- compile: used during compilation and usually present at runtime.
- provided: needed at compile time but supplied by the runtime environment.
- runtime: needed at runtime but not needed to compile main sources.
- test: used only for test compilation and execution.
- system: uses a specific local path, is usually hard to reproduce, and should be avoided if alternatives exist.

Scopes are not merely a way of grouping. Incorrect declarations can cause dependencies to be missing at runtime, accidentally package unnecessary libraries, or allow tests to compile while the artifact fails to run.

## 5. Maven Plugins for Tests and Integration Tests

Maven typically uses Surefire to run unit tests in the test phase and Failsafe to run integration tests in the integration-test and verify phases.

### 5.1. Surefire for Unit Tests

Surefire executes test classes by convention or provider configuration. Check the following:
- Recognized test naming patterns.
- Compatibility of the test engine with the JUnit/TestNG version in use.
- Whether test failures fail the build.
- Whether test skipping is unintentionally enabled.
- Whether XML and text reports are saved for CI collection.

A minimal plugin configuration might look like this:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
</plugin>
~~~

### 5.2. Failsafe for Integration Tests

Failsafe typically runs integration tests in the integration-test phase and evaluates the results in the verify phase. This allows post-integration-test to clean up the environment before deciding whether the build succeeds or fails.

Configuration example:

~~~xml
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
~~~

Failsafe must be configured with the appropriate naming conventions, test framework, and environment. If the team only invokes mvn test, integration tests bound to the integration-test phase will not run.

### 5.3. Avoiding Unintentional Test Skipping

Options such as skipTests or maven.test.skip can skip part or all of test compilation/execution depending on the option. They can be useful in certain intentional packaging tasks, but should not appear in PR quality gate commands without an approved reason.

CI should clearly record which tests ran, which tests were skipped, and why. A green build caused by skipped tests is not evidence that tests pass.

## 6. Gradle Task Graph and Lifecycle

Gradle uses a task graph. Each task represents a piece of work; dependsOn, finalizedBy, and mustRunAfter relationships affect how tasks are included and ordered in the graph.

Common tasks when using the Java plugin:

| Task | Common Role |
|---|---|
| clean | Deletes build outputs |
| compileJava | Compiles main Java sources |
| processResources | Processes resources |
| classes | Aggregates steps that produce main classes |
| compileTestJava | Compiles test sources |
| test | Runs unit tests |
| check | Aggregates verification tasks |
| jar | Creates the JAR |
| assemble | Creates project artifacts |
| build | Aggregates assemble and check |

The Java plugin provides these tasks and conventions. Other plugins can add their own tasks or attach tasks to check.

### 6.1. The Task Graph Is Built on Demand

When running:

~~~bash
./gradlew test
~~~

Gradle builds a graph containing test and its required prerequisites such as compileTestJava, classes, or processTestResources. It does not automatically run every task in the project.

When running:

~~~bash
./gradlew check
~~~

Gradle runs verification tasks configured as dependencies of check, typically including test and checks added by other plugins.

When running:

~~~bash
./gradlew build
~~~

The build task typically depends on assemble and check, so it both builds artifacts and runs verification steps wired into the graph.

Do not assume the check task already includes coverage thresholds or all security scans. You need to inspect which tasks plugins have attached to the graph and verify the actual graph.

### 6.2. Inspecting the Task Graph

Useful commands:

~~~bash
./gradlew tasks
./gradlew tasks --all
./gradlew test --dry-run
./gradlew check --dry-run
./gradlew build --dry-run
~~~

dry-run shows the tasks scheduled to execute without running the actual work. It can be used to verify configuration, though it does not prove tasks will pass or reports will be generated properly.

### 6.3. The Gradle Wrapper

Gradle Wrapper consists of scripts and distribution configuration, typically including:
- gradlew and gradlew.bat.
- gradle/wrapper/gradle-wrapper.properties.
- The wrapper JAR in the repository depending on project configuration.

CI should use the wrapper to ensure the same Gradle version. Changes to the wrapper distribution URL, checksum verification if configured, and compatible JDK version should be reviewed.

## 7. Configuring Gradle for Java and Tests

The example below uses Kotlin DSL in build.gradle.kts:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Java toolchains help Gradle select the appropriate JDK as configured rather than relying completely on the machine's default JDK. CI still needs to provide or allow Gradle to download the toolchain according to the organization's network and cache policies.

### 7.1. Dependency Configurations

Common configurations:

- implementation: dependencies needed for the module's implementation.
- api: dependencies exposed through a library's public API when using the Java Library plugin.
- compileOnly: needed at compile time but not included in the runtime classpath.
- runtimeOnly: needed only at runtime.
- testImplementation: dependencies for test sources.
- testRuntimeOnly: dependencies needed only when running tests.

Using implementation instead of api when a dependency is not part of the public API can reduce dependency leakage to consumers. This is an encapsulation and build graph decision, not just a build-time optimization.

### 7.2. Gradle Integration Tests

Gradle does not have a default integration-test phase like Maven Failsafe. Teams usually create a separate source set and task, then attach the task to check.

Conceptual example with Kotlin DSL:

~~~kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

val integrationTestTask by tasks.registering(Test::class) {
    description = "Runs integration tests."
    group = LifecycleBasePlugin.VERIFICATION_GROUP
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTestTask)
}
~~~

Actual configurations may need additional dependency configurations, resource handling, test frameworks, and runtime environments. Source set and task names should align with repository conventions.

The important point is that integration tests only run during check when the task is properly wired into the graph. If a task is only declared without being requested or depended upon by the task CI invokes, it may never execute.

## 8. Integrating Coverage with Maven and Gradle

Coverage measures the portion of code executed during tests. JaCoCo is a common tool in the Java ecosystem for collecting and reporting coverage. Three steps must be distinguished:

1. An agent or instrumentation collects data while tests run.
2. A report task/goal generates reports from execution data.
3. A verification task/goal compares results against policy thresholds.

Merely generating a report does not mean the quality gate has checked the threshold.

### 8.1. JaCoCo in Maven

The JaCoCo Maven plugin typically uses prepare-agent to configure the agent for the test process, report to generate reports, and check to verify thresholds.

Abbreviated example:

~~~xml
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
      <id>report-and-check</id>
      <phase>verify</phase>
      <goals>
        <goal>report</goal>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

This example illustrates where goals are bound. In a real project, rules, bundle/package scope, counters, exclusions, and appropriate thresholds must be configured. You also need to confirm that the test provider and plugin are compatible with the JDK in use.

If Failsafe runs integration tests separately, execution data and reports must be configured so that data from multiple test processes is merged properly.

### 8.2. JaCoCo in Gradle

Gradle has a JaCoCo plugin. Example:

~~~kotlin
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
    }
}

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
~~~

The configuration above illustrates an 80% line coverage threshold. This is not a standard benchmark for every project. The team should choose scope and thresholds based on risk, baseline, and test quality. If coverage on new code is needed, there must be a mechanism to identify the diff or appropriate source scope; a repository-wide report does not automatically represent coverage of new code.

### 8.3. XML Reports and Artifacts

CI typically needs XML for other tools to parse and HTML for developers to investigate. Requirements include:
- Saving reports at the expected paths.
- Collecting reports even when tests fail if the tool can produce them.
- Not confusing stale reports in the workspace with reports from the current commit.
- Associating reports with the commit SHA, build ID, and tool version.
- Merging execution data from multiple test tasks if required by configuration.
- Preserving source paths so dashboards map files accurately.

If a coverage report does not exist, the pipeline must report a data error or a collection step failure. A missing report must never be treated as passing coverage.

## 9. Integrating Static Analysis and Quality Rules

Build tools can orchestrate multiple analyzers. Depending on the project, steps typically include:

- Checkstyle: formatting and style conventions.
- PMD: problematic or hard-to-maintain code patterns.
- SpotBugs: bytecode analysis to find bug patterns.
- Error Prone: compile-time checks for certain bugs and Java API usage.
- JaCoCo: coverage.
- SCA: dependency and vulnerability analysis.
- SonarScanner or quality platform integration plugins: aggregating rules, metrics, and quality gates.

### 9.1. Choosing the Right Place to Run Analyzers

Not all analyzers need to run in the same phase or task:
- Fast checks such as formatting/linting can run early.
- Static analysis requiring the compile classpath can run after compilation.
- Bytecode analysis runs after class files exist.
- Coverage reports require test execution data.
- Integration scans may require an environment and packaged artifacts.

Incorrect ordering can leave analyzers without input data, cause unnecessary reruns, or produce incomplete reports.

### 9.2. Fail the Build or Just Publish Reports?

Each check needs a clear policy:
- Blocker: fails the build when mandatory new issues are found.
- Advisory: generates reports for the team to monitor without blocking.
- Baseline: blocks only new findings or changed code.
- Manual review: requires review by a responsible owner.

Do not make every warning fail the build by default. Nor should you only publish a report for a critical vulnerability without an appropriate gating mechanism.

### 9.3. Keeping Quality Configuration in Version Control

Profiles, plugin versions, thresholds, and exclusions should be reviewed like code. If configuration lives only on a local machine or in an external UI without history, build results can change without anyone knowing why.

Record the following:
- Analyzer and version.
- Rule set/profile revision.
- Plugin version.
- Scope and exclusions.
- Thresholds.
- Report paths.
- Failure policy.
- Configuration owner.

## 10. Standard Verification Lifecycle in CI

A Java pipeline can be organized into the following steps:

~~~mermaid
flowchart TD
    A[Checkout commit] --> B[Select JDK and build wrapper]
    B --> C[Resolve dependencies]
    C --> D[Compile main and test]
    D --> E[Unit tests]
    E --> F[Integration tests]
    F --> G[Coverage report and thresholds]
    G --> H[Static analysis and dependency scan]
    H --> I[Quality gate]
    I --> J[Package artifact]
    J --> K[Publish reports and artifacts]
~~~

This is a conceptual order. In practice, some steps can run in parallel or be bound to different phases/tasks. For example, Maven package occurs before integration-test and verify in the default lifecycle, while Gradle's task graph can run compilation, tests, and analyzers according to declared dependencies.

What must be preserved is that CI has a final verification point where mandatory checks have completed and results are tied to the exact revision.

### 10.1. A Unified CI Command

For Maven, you can choose:

~~~bash
./mvnw -B clean verify
~~~

For Gradle, you can choose:

~~~bash
./gradlew --no-daemon clean check
~~~

If CI needs production artifacts, Gradle build typically includes assemble and check; or build can be run directly. Maven verify creates and verifies artifacts in target without installing them into the local repository or deploying them to a remote repository.

The specific command must follow project configuration. Do not switch from verify to package or from check to test just to save time without checking which quality steps are skipped.

### 10.2. CI Must Retain Evidence

A verification build should store:
- Build tool logs.
- Test reports and pass/fail/skip counts.
- Coverage XML/HTML.
- Static analysis reports.
- Dependency/SCA reports if present.
- Quality gate status and failing conditions.
- Generated artifacts.
- Commit SHA, branch, and build ID.
- JDK, build tool, plugin, and profile versions.

If the build fails mid-way, generated reports should still be retained to support investigation.

## 11. Multi-Module Projects

Large Java projects are often split into multiple modules. Both Maven and Gradle support multi-module builds, though their orchestration differs.

### 11.1. Maven Reactor

Maven uses the reactor to build modules in a multi-module project in dependency order. A parent POM can manage shared versions, plugins, and dependencies.

Common commands:

~~~bash
./mvnw -pl orders -am verify
./mvnw -pl orders -DskipTests package
~~~

- -pl selects the project/module.
- -am also builds modules that the selected module depends on.
- -DskipTests skips test execution under typical plugin configuration; review carefully when used in quality gates.

Avoid assuming that building a single module will always include all consumer modules or all system integration tests.

### 11.2. Gradle Multi-Project

Gradle uses a root project and subprojects, usually declared in settings.gradle.kts or settings.gradle. Tasks have paths such as:

~~~bash
./gradlew :orders:test
./gradlew :orders:check
./gradlew build
~~~

A module's tasks can depend on tasks in other modules via the graph. Root tasks can aggregate child tasks depending on configuration.

### 11.3. Coverage and Quality Gates in Multi-Module Projects

Determine the following:
- Whether coverage is calculated per module or aggregated.
- Which modules belong to mandatory gates.
- Which tests need to run when a module changes.
- Whether reports properly merge execution data.
- Whether the dependency graph leaves a module unbuilt in CI.
- Whether generated modules or integration fixtures are mistakenly included in scope.

Repository-wide total coverage can mask a new module with low coverage. Both per-module and overall results should be displayed when it helps decision-making.

## 12. Build Reproducibility and Dependency Hygiene

An inspection result is only trustworthy if the build is reasonably reproducible between developer machines and CI.

### 12.1. Locking Versions and Toolchains

Manage the following:
- Maven/Gradle version via the wrapper.
- JDK via toolchains or CI configuration.
- Plugin versions.
- Dependency versions and dependency constraints.
- Lockfiles or dependency verification where appropriate.
- Trusted repositories and artifact sources.

Do not use dynamic plugin versions such as latest in critical pipelines if stable results are required. Dynamic versions can alter build behavior even when the commit has not changed.

### 12.2. Dependency Locking and Verification

Gradle supports dependency locking and dependency verification. Maven has dependency management and ways to control dependencies through POMs, repository policies, and appropriate plugins. Specific implementation depends on the tool and organization.

Goals:
- Know exactly which dependencies are resolved.
- Detect unexpected artifact changes.
- Reduce the risk of dependency substitution.
- Maintain build reproducibility during incident investigation.

### 12.3. Caches Must Not Corrupt Results

Build caches and dependency caches speed up builds, but they require proper keys and invalidation. If a cache does not reflect task inputs, the build may reuse stale outputs.

When CI reports unusual results:
- Try a clean build in a fresh workspace.
- Inspect cache keys and input/output declarations.
- Confirm that reports belong to the exact commit.
- Compare against a non-cached run if there is evidence of suspicion.

Do not permanently disable all caching because of a single build error; find the root cause and preserve verifiable optimizations.

## 13. Handling Failures and Reading Build Results

When a build fails, identify which step failed rather than looking only at the last line.

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Dependency resolution failed | Repository, credentials, version, or network | Check repositories and dependency coordinates |
| Compilation failed | JDK/API/type error or source compatibility | Read compiler diagnostics and toolchain settings |
| Test failed | Regression or test environment | Check test reports, stack traces, and fixtures |
| No tests found | Wrong pattern, source set, or test engine | Check discovery configuration |
| Coverage report missing | Agent/report task did not run or wrong path | Check execution data and task/goal binding |
| Coverage threshold failed | Actual coverage is below policy | Check reports, scope, and threshold rules |
| Static analysis failed | Finding gate or analyzer error | Distinguish violations from infrastructure errors |
| Integration test timeout | Dependent service or environment not ready | Check setup, health checks, and logs |
| Packaging failed | Resources, manifest, or plugin configuration | Check phase/task and outputs |
| Green build but missing reports | Verification task not in lifecycle/graph | Check CI command and task/goal dependencies |

An analyzer error may be a technical tool failure rather than a code quality finding. CI should distinguish:
- Quality violation: code does not satisfy rules.
- Test failure: incorrect behavior.
- Infrastructure/tool failure: analyzer or environment could not complete.
- Missing evidence: mandatory report was not produced.

Do not map all these cases to PASSED. Nor should infrastructure errors be reported as if code definitively violated quality rules.

## 14. Optimizing Build Time While Preserving Reliability

Fast CI provides early feedback, but skipping mandatory checks makes results unreliable.

You can optimize by:
- Using wrappers and dependency caching.
- Running independent tasks in parallel when safe.
- Separating fast unit tests from time-consuming integration tests.
- Running only relevant tests for local feedback while preserving full verification at appropriate gate points.
- Using build caches with accurate input/output declarations.
- Avoiding unnecessary dependency resolution.
- Using controlled shared test fixtures and environments.
- Analyzing diffs for PRs if supported by tools while keeping scheduled full repository scans.

### 14.1. Fast Feedback and Full Verification

A strategy might include:

| Stage | Checks |
|---|---|
| Local while editing | Targeted compile/test, fast lint |
| Commit or pre-push | Unit tests and fast static checks |
| PR | Full unit tests, necessary integration tests, coverage, and quality gate |
| Main branch/nightly | Full repository analysis, deep security/dependency scans, and trend reports |
| Release | Full verification, artifact integrity, and compatibility checks |

This structure must match project risk. A change in authentication or payment may require integration tests directly on the PR rather than waiting for nightly runs.

## 15. Example Maven Verification Lifecycle Configuration

A real POM can combine compiler, Surefire, Failsafe, JaCoCo, and Checkstyle. The conceptual example below only shows plugin and phase placement; versions, rules, and thresholds must be adjusted per repository.

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>21</release>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>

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
          <id>coverage-report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

To make this truly a verification loop, the team must also:
- Configure test naming and the test engine.
- Configure Failsafe to select integration tests properly.
- Set up JaCoCo rules and scope.
- Add static analysis plugins or invoke scanners at the appropriate step.
- Collect reports in CI.
- Verify that the CI command invokes verify rather than only compile or package.

## 16. Example Gradle Verification Lifecycle Configuration

Kotlin DSL example combining Java, JaCoCo, and Checkstyle:

~~~kotlin
plugins {
    java
    jacoco
    checkstyle
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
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
    }
}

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
~~~

When running check, Gradle includes test, Checkstyle, and coverage verification in the graph according to configured dependencies. Inspect the actual task graph if the repository has custom source sets, multiple test tasks, or other plugins.

To add integration tests, declare a separate source set/task and attach it to check as shown earlier. Do not assume the Java plugin creates an integration test task automatically.

## 17. Reviewing Build Configuration as Part of Code Review

Changes to POMs, build.gradle, or settings files can alter the verification quality of the entire repository. Reviewers should check:

- Was the JDK, compiler release, or toolchain changed?
- Were plugins added, removed, or upgraded?
- Were dependency scopes or versions changed?
- Were tests skipped or rules disabled?
- Were coverage thresholds lowered or exclusions widened?
- Are integration tests still included in verify/check?
- Did report paths change such that CI can no longer collect data?
- Did the multi-module dependency graph change?
- Does the build still run via the wrapper in a clean environment?

A build script change can make a quality gate greener simply because a task is no longer executed. Therefore, inspect configuration diffs alongside task graph output and reports.

## 18. Common Mistakes When Integrating Gradle/Maven

| Mistake | Consequence | Improvement |
|---|---|---|
| Running only compile | No test evidence | Use the appropriate verification phase/task |
| Invoking Maven package and assuming integration tests ran | Failsafe usually runs in a phase after package | Invoke verify and inspect bindings |
| Declaring Gradle integrationTest without attaching it to check | Task does not run in CI | Add dependency and verify task graph |
| Generating only the JaCoCo report | Thresholds are not checked | Configure the check/verification goal |
| Skipping tests for faster builds | Gate does not reflect tests | Separate fast feedback from required verification |
| Using dynamic plugin versions | Results change outside commits | Pin plugin versions |
| Using arbitrary local JDKs | Differences between local and CI | Use wrappers and toolchains |
| Not saving XML reports | Dashboards receive no data | Configure report and artifact paths |
| Reusing old reports | Results do not belong to the current commit | Clean or tie reports to build IDs |
| Overly broad exclusions | Artificially clean coverage/analysis | Review exclusions and record rationale |
| Treating analyzer errors as quality passes | Missing evidence yet green gate | Distinguish tool failures from quality results |
| Looking only at root summaries | Weak modules are hidden | Display reports per module |

## 19. Java Project Verification Lifecycle Checklist

- [ ] The project uses Gradle Wrapper or Maven Wrapper stored in the repository.
- [ ] Build tool and JDK versions are clearly defined.
- [ ] Compiler release/toolchain matches the CI environment.
- [ ] Dependency and plugin versions are managed intentionally.
- [ ] Repositories and artifact sources are controlled.
- [ ] Unit tests are discovered and executed in the verification command.
- [ ] Integration tests are configured and actually included in the lifecycle/task graph.
- [ ] Test skipping is governed by policy and not enabled unintentionally.
- [ ] JaCoCo collects data from the right test processes.
- [ ] Coverage reports are generated and saved in the format CI needs.
- [ ] Coverage thresholds are checked separately from report generation.
- [ ] Static analysis runs after required inputs are available.
- [ ] Rules, profiles, thresholds, and exclusions are versioned.
- [ ] Quality gates distinguish violations, test failures, tool failures, and missing evidence.
- [ ] Multi-module reports include both per-module scope and proper aggregation.
- [ ] CI runs the agreed verify/check/build command.
- [ ] Logs, test reports, coverage, analysis reports, and artifacts are tied to the exact commit.
- [ ] Build configuration is reviewed like source code.
- [ ] Caches do not cause outputs from the wrong revision to be reused.
- [ ] A clean build can reproduce results in the CI environment.

Gradle and Maven provide two different build orchestration models: Maven uses lifecycles and phases, while Gradle uses a task graph. Understanding that model helps the team know exactly what the CI command executes, which tests ran, how coverage is generated and checked, which analyzers participate in the quality gate, and which artifacts are verified. By using wrappers, pinning toolchains and plugins, attaching verification steps properly to the lifecycle/task graph, and storing reports by commit, the team can turn each build into a repeatable and traceable quality check cycle.
