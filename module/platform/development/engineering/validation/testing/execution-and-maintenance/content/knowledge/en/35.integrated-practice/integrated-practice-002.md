# Running the Same JUnit Suite via IDE, Maven or Gradle, and CI

A JUnit suite can be run from an IDE, the Maven or Gradle command line, and a CI pipeline. However, sharing the same test source does not automatically guarantee identical results across runs. The IDE may use a different JDK, Maven and Gradle may apply different test configurations, and CI may run on Linux with a different timezone, filesystem, services, and environment variables than a developer machine.

Integrated practice means organizing these execution paths so they use the same test set, the same dependency versions, the same test selection rules, and the same defined data/configuration conditions. Every run must produce reports and evidence sufficient for comparison, failure analysis, and reproduction when needed.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, this practice connects environment preparation, data, configuration, execution, evidence collection, failure analysis, regression, and CI/CD. The goal is for a developer to run a test quickly in the IDE, verify with the build tool, and let CI run the exact suite on the exact commit with traceable results.

## 1. Practice Objectives and Scope

After completion, learners will be able to:

1. Prepare consistent JDK, dependencies, configuration, and test data.
2. Run a single test, a class, and the full suite using an IDE.
3. Run the same suite using the Maven or Gradle wrapper.
4. Distinguish unit tests from integration tests and choose the right task/phase.
5. Use JUnit tags to group tests by purpose.
6. Configure CI to run tests and save reports even when tests fail.
7. Compare IDE, local CLI, and CI results using run metadata.
8. Classify failures into product defect, test defect, or environment issue.
9. Save evidence, file defects, and run regression after a fix.
10. Keep the pipeline deterministic, isolated, and maintainable.

The exercise uses JUnit Jupiter (JUnit 5) and Java as examples. The same principles apply to projects using JUnit 4 or other frameworks, though discovery, engine, and runner configurations will differ.

## 2. Unified Execution Model

A project should have a single test source as the canonical source of truth. IDE, Maven/Gradle, and CI are ways to launch that test set:

~~~text
                   Shared test source
                 src/test/java + resources
                           |
             +-------------+-------------+
             |             |             |
            IDE          Maven         Gradle
             |             |             |
             +-------------+-------------+
                           |
                    Same JUnit tests
                           |
                 Test results + evidence
                           |
                           CI
                           |
                Gate / defect / regression
~~~

The IDE is suited for developing and debugging a single scenario. The build tool is the standard way to run locally and in CI because it applies the project's dependencies, test discovery, plugins/tasks, and report configuration. CI reruns on a specific commit, providing independent evidence before merge or release.

Do not maintain one test set for the IDE and another for CI. If different tests must be written for different environments, determine whether that is an intentional difference or a sign of configuration drift.

## 3. Preparing the Project Structure

A simple Java project can use this structure:

~~~text
order-service/
  src/
    main/
      java/
    test/
      java/
        com/example/order/
          OrderServiceTest.java
          OrderRepositoryIT.java
      resources/
        application-test.properties
        fixtures/
          order-valid.json
  pom.xml                 # if using Maven
  build.gradle            # if using Gradle
  mvnw / mvnw.cmd         # Maven Wrapper
  gradlew / gradlew.bat   # Gradle Wrapper
~~~

Projects typically choose either Maven or Gradle as their primary build tool. There is no need to include both wrappers in a project if the organization uses only one system. The structure above illustrates both options; the Maven and Gradle examples below are alternative configurations.

Keep test code in src/test/java and test resources in src/test/resources following standard Java conventions. Do not place machine-dependent fixtures at absolute paths such as C:\Users\....

## 4. Checking the JDK Before Running

The IDE, terminal, and CI need to use a JDK compatible with the project:

~~~powershell
java -version
javac -version
~~~

Check the Java version that Maven/Gradle actually uses:

~~~powershell
.\mvnw.cmd -version
.\gradlew.bat --version
~~~

On macOS/Linux, you can use ./mvnw -version or ./gradlew --version.

Compare:

- JDK vendor and version.
- Java release/source compatibility in the build.
- JAVA_HOME and PATH.
- The toolchain selected by Gradle or the Maven compiler plugin.
- The JDK configured in the IDE.
- The JDK of the CI runner.

The IDE displaying Java 21 does not mean the build tool also uses Java 21. The build tool may select a different toolchain or run with the JDK from JAVA_HOME. Document the project-supported version in README/build configuration and use the wrapper to pin the Maven/Gradle version.

## 5. Syncing the IDE with Build Configuration

When importing the project:

1. Open the exact root directory containing pom.xml or build.gradle.
2. Select the appropriate JDK/project SDK.
3. Let the IDE import dependencies and source sets from the build tool.
4. Verify src/test/java is recognized as a test source.
5. Verify the JUnit Jupiter engine is on the test runtime classpath.
6. Choose to use the project's Maven/Gradle wrapper if supported by the IDE.
7. Check the working directory and environment variables of the run configuration.

With IntelliJ IDEA, you can run a class or method via the gutter icon and select a JUnit run configuration. With Eclipse, verify the project uses JUnit 5 support and the classpath includes the Jupiter engine. Menu names vary by IDE version; the principle is to use the project's exact JDK, classpath, and test configuration.

When debugging tests that require integration dependencies, prefer configuring the IDE to delegate execution to Maven/Gradle or ensure the run configuration reproduces the exact services and profiles. A direct JUnit run in the IDE might not trigger lifecycle tasks or resource setup configured in the build tool.

## 6. A Shared JUnit Test

Example of a small, deterministic test:

~~~java
package com.example.order;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {

    @Test
    @Tag("fast")
    void calculatesOrderTotal() {
        OrderService service = new OrderService();

        long total = service.calculateTotal(2, 150_000L);

        assertEquals(300_000L, total);
    }
}
~~~

The example assumes OrderService has the corresponding method. The test makes no network calls, does not use the real clock, and does not depend on data from other tests. This is the type of test suitable to run quickly in the IDE, Maven/Gradle, and every pull request.

For tests with real dependencies such as a database or HTTP service, prepare a clear test environment and categorize them separately without making unit tests depend on external infrastructure.

## 7. JUnit Jupiter Dependency in Maven

If the project uses Maven, declare JUnit Jupiter in pom.xml. Minimal example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
~~~

The versions above are illustrative examples. Real projects should pin organization-approved versions, manage them via a BOM or dependency management, and update them in a controlled manner. Surefire requires a version supporting JUnit Platform to discover Jupiter tests.

Maven Surefire executes unit tests in the lifecycle. When a project has integration tests that must run in a separate phase, configure Maven Failsafe and bind integration-test along with verify; do not assume all *IT classes run automatically just by invoking mvn test.

## 8. Running Maven from the Terminal

From the project root directory:

~~~powershell
# Run tests in the test lifecycle
.\mvnw.cmd test

# Run a single test class
.\mvnw.cmd -Dtest=OrderServiceTest test

# Run a single method if the provider/version supports method filtering
.\mvnw.cmd "-Dtest=OrderServiceTest#calculatesOrderTotal" test

# Run the verify lifecycle (includes integration-test/verify if Failsafe is configured)
.\mvnw.cmd verify
~~~

On macOS/Linux, use ./mvnw. You can add -B -ntp in CI to run in batch mode and reduce transfer progress logs. Using the wrapper ensures all developers and runners use the same Maven distribution declared in the project.

mvn test and mvn verify do not necessarily run the same number of tests. Check the lifecycle/plugin configuration before comparing results. For projects with integration tests, verify is usually the appropriate entry point for a full verification pipeline.

## 9. Maven Surefire and Failsafe

Maven typically separates:

| Plugin | Role | Typical Phases |
|---|---|---|
| Surefire | Unit/component tests | test |
| Failsafe | Integration tests | integration-test, verify |

A Failsafe configuration needs to bind goals:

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

Integration test naming conventions such as OrderRepositoryIT can be configured in Failsafe includes. Surefire and Failsafe can run on the same JUnit Platform but have different scopes and phases. Do not let an important test be skipped because its class name does not match the pattern.

## 10. JUnit Jupiter Dependency in Gradle

If the project uses Gradle with Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

The BOM helps JUnit modules use the same release. Versions in the example must be replaced with project-approved versions. useJUnitPlatform() tells Gradle that the test task should use JUnit Platform to discover and run Jupiter tests.

If the project uses Kotlin DSL (build.gradle.kts), the syntax will differ, but the configuration goal is similar.

## 11. Running Gradle from the Terminal

On Windows:

~~~powershell
# Run the entire test task
.\gradlew.bat test

# Run a single test class
.\gradlew.bat test --tests "*OrderServiceTest"

# Run a single method per Gradle-supported filter
.\gradlew.bat test --tests "*OrderServiceTest.calculatesOrderTotal"

# Run verification tasks configured by the project
.\gradlew.bat check
~~~

On macOS/Linux, use ./gradlew. test runs the test task; check typically aggregates verification tasks attached to the lifecycle, including test and other checks per project configuration.

If the project defines a separate integration test task, call that task or a lifecycle task that includes it. Do not assume gradlew test will run integration tests declared in a separate source set.

## 12. Configuring the Test Task in Gradle

A minimal configuration can pin the timezone and select JUnit Platform:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    systemProperty 'user.timezone', 'UTC'
    systemProperty 'file.encoding', 'UTF-8'
}
~~~

If tests need to be selected by tag:

~~~groovy
def selectedTags = providers.gradleProperty('includeTags').orNull

tasks.withType(Test).configureEach {
    useJUnitPlatform {
        if (selectedTags) {
            includeTags(*selectedTags.split(','))
        }
    }
}
~~~

You can then run:

~~~powershell
.\gradlew.bat test -PincludeTags=fast
~~~

Do not hard-code includeTags 'fast' if the default needs to run the entire suite; doing so could exclude tests without the fast tag from a task that users assume is a full run.

## 13. Grouping Tests with JUnit Tags

Tags allow organizing tests by execution time, dependencies, or purpose:

~~~java
@Tag("integration")
class OrderRepositoryIT {
    // tests requiring a real test database
}
~~~

Common groups:

| Tag | Purpose | Example |
|---|---|---|
| fast | Fast feedback | Unit tests |
| component | Verify a single component | Service with test adapter |
| integration | Verify real dependencies | Database, queue, or HTTP service |
| contract | Verify interface | API/event contract |
| slow | Time-consuming tests | Large dataset or end-to-end |
| quarantined | Tests managed separately | Flaky test with ticket and expiry |

Tags must have definitions and usage policies. A test can have multiple tags; avoid ad-hoc tagging that makes test selection hard to understand. The quarantined tag does not mean the test passed or can be forgotten: attempts, owner, and recovery plan must still be recorded.

## 14. Selecting Tests by Tag in Maven

Maven Surefire supports filtering JUnit tags via groups and excludedGroups configuration:

~~~powershell
# Example selecting the fast group
.\mvnw.cmd -Dgroups=fast test

# Example excluding the slow group from a run
.\mvnw.cmd -DexcludedGroups=slow test
~~~

Exact behavior depends on the Surefire version and provider. Verify via the report that the right tests were selected, especially when the project has both JUnit 4 and JUnit 5 or multiple engines. Do not treat a successful command exit as proof that all required tests ran.

## 15. Selecting Tests by Class/Method in the IDE

In the IDE, you can:

- Run a single method to debug an assertion.
- Run a class to verify cases covering the same behavior.
- Run a package or test source set to validate a component.
- Run a tagged suite/configuration to simulate CI selection.

Before concluding a test passes, check that the run configuration has the right module classpath, JDK, working directory, VM options, environment variables, and test filter. A method run directly may not execute setup provided by a Maven/Gradle task.

Save shared run configurations in the repository if the IDE supports it and the organization wants standardization. Do not commit personal paths, secrets, or machine-specific environment variables.

## 16. Synchronizing Configuration Across IDE, Maven/Gradle, and CI

Create a standard configuration table:

| Attribute | IDE | Maven/Gradle | CI |
|---|---|---|---|
| JDK | Project SDK | Toolchain/JAVA_HOME | Setup JDK step |
| Test engine | JUnit Platform | Surefire/Gradle test | Build tool wrapper |
| Test profile | Run config/env | System property/profile | CI env/secret |
| Timezone | VM option | Test task property | Runner/test container |
| Locale/encoding | VM option | JVM/system config | Runner/test container |
| Test data | Fixture resource | Test resource/factory | Seed/ephemeral dataset |
| External services | Local container/sandbox | Test task dependency | Service container/ephemeral env |
| Parallelism | IDE setting | Build/test config | Worker/shard config |
| Reports | IDE test view | Surefire/Gradle reports | Uploaded artifacts |

Keep shared values in the build configuration or versioned config resources. Reserve IDE-specific settings only for debugging conveniences that do not alter suite behavior.

## 17. Managing Test Profiles and System Properties

A test profile defines runtime configuration, for example:

- Database URL or container endpoint.
- External provider sandbox.
- Feature flags.
- Locale/timezone.
- Timeouts.
- Retry policy.
- Logging level.
- Test account/tenant.

Do not hard-code secrets in application-test.properties, pom.xml, build.gradle, or test source. Use the runtime environment's secret store and authorized environment variables. For local development, use separate secrets for test/sandbox.

If the same test needs multiple configurations, name profiles clearly and save the profile revision in the report. Do not allow configuration to implicitly change based on the logged-in user or files outside the repository.

## 18. Standardizing Timezone, Locale, and Encoding

Timezone differences can cause date tests to pass locally but fail in CI. Locale differences can change decimal separators or date formats. Encoding differences can corrupt Vietnamese text or fixture files.

Common conventions:

- Use UTC for time logic unless requirements specify a local timezone.
- Use an injectable Clock instead of calling the system clock directly.
- Specify locale explicitly for formatting/parsing.
- Use UTF-8 for source and test resources.
- Do not rely on OS default formats.
- Test date boundaries and daylight saving if relevant to the domain.

If the product requires user-specific timezones, test specific timezones as well and record that context in evidence; do not force every test to UTC if doing so omits behavior that must be verified.

## 19. Preparing Test Data and Fixtures

Test data must be deterministic and independent:

1. Select fixtures per scenario.
2. Record fixture version/schema.
3. Create data with a dedicated ID/namespace per run or test.
4. Ensure preconditions are accurate before assertions.
5. Collect resource IDs and needed evidence.
6. Clean up according to ownership.

Do not share a mutable account or record across parallel tests if tests can modify state. Do not use sensitive production data as fixtures; generate synthetic or sanitized data.

Test data should be created via versioned factories/builders or seeds. When a fixture changes, rerun consumer tests and record the revision in the report.

## 20. Preparing External Dependencies

Integration tests may need a database, message broker, HTTP stub, or service sandbox. Determine:

- Which dependencies are mandatory?
- Which versions and configs are used?
- How services are started/stopped.
- Health checks before running.
- Test namespaces and credentials.
- Timeouts and retries.
- How logs/traces are collected.
- Cleanup and data reset.

Containers or dedicated test services can be used to create a reproducible environment. When using real dependencies, do not rely on a personal service or uncontrolled shared data.

Unit tests should mock appropriate boundaries; integration tests need to verify real wiring/contracts. Do not mock every dependency and call that an integration test.

## 21. Step-by-Step Execution from the IDE

A practical workflow:

1. Sync the project with Maven/Gradle.
2. Confirm JDK and test classpath.
3. Select the test method under development.
4. Run the test and inspect assertions/reports.
5. If it fails, debug with breakpoints and check input/actual.
6. Rerun the class to verify related cases.
7. Run the appropriate tag/group.
8. Run the full suite or build tool task before committing.

The IDE provides a fast development loop, but final results should be confirmed with the wrapper to verify the exact build lifecycle and test selection.

## 22. Executing from Maven or Gradle

Run the same test with the build tool:

~~~powershell
# Maven project
.\mvnw.cmd -Dtest=OrderServiceTest test
.\mvnw.cmd verify

# Gradle project
.\gradlew.bat test --tests "*OrderServiceTest"
.\gradlew.bat check
~~~

Record the command, working directory, commit, JDK, and profile when investigating. If using clean locally, remember that it deletes build outputs; do not run two Maven/Gradle processes concurrently on the same output directory if they can delete or overwrite each other's artifacts.

## 23. Integrating into CI with Maven

Minimal GitHub Actions example for a Maven project:

~~~yaml
name: Maven tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Run verification
        run: ./mvnw -B -ntp verify
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-test-reports
          path: |
            target/surefire-reports/**
            target/failsafe-reports/**
          if-no-files-found: warn
~~~

This is an illustrative example. Adjust branches, JDK, action versions, permissions, secrets, and caching per repository policy. For production CI, pin third-party actions by commit SHA if supply-chain policy requires it. if: always() ensures reports are uploaded even when the test step fails; still verify that reports were generated and uploaded successfully.

## 24. Integrating into CI with Gradle

Corresponding example for a Gradle project:

~~~yaml
name: Gradle tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4
      - name: Run verification
        run: ./gradlew check --no-daemon
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-test-reports
          path: |
            build/reports/tests/**
            build/test-results/**
          if-no-files-found: warn
~~~

Other CI providers have different syntax, but the general requirements remain unchanged: check out the exact commit, install the JDK, use the wrapper, prepare dependencies, run the standard task, and save reports even if the task fails.

## 25. Selecting Appropriate Test Suites per CI Stage

Not every test needs to run on every push. Tests can be tiered:

| Stage | Test Set | Objective |
|---|---|---|
| Local/IDE | Method, class, or tag under development | Fast feedback |
| Pull request | Unit + component + required contracts | Catch bugs early |
| Merge/protected branch | Related regression and integration | Confirm integration |
| Nightly | Full regression, compatibility, slow tests | Detect drift and broad failures |
| Release candidate | Required regression, migration, security/performance by risk | Evaluate release |
| Post-deploy | Smoke and health/business metrics | Verify environment after deployment |

Test selection should be based on tags, requirements, changed components, and risk. Do not leave a critical test running only nightly if the release gate requires it to run before promotion.

## 26. Ensuring CI Runs the Right Test Set

CI can turn green even when tests are skipped due to:

- Wrong tag filter.
- Class name not matching include/exclude patterns.
- Missing JUnit Platform engine.
- Test source set not declared.
- Test task not in the lifecycle command.
- Profile unintentionally excluding tests.
- Tests marked Disabled or conditions not met.
- Integration tests requiring a separate task while pipeline only invokes unit tests.

To verify:

1. Check total discovered tests.
2. Compare expected test list with actual report.
3. Check skipped/aborted/not-run tests.
4. Confirm tags/filters and build profile.
5. Check executed test tasks/phases.
6. Establish a required test inventory or gate check if needed.

Exit code 0 does not automatically prove all required scenarios ran. The gate should check both execution status and coverage.

## 27. Saving Test Reports and Evidence

Default report locations are typically:

| Build Tool | HTML Report | Test Result XML |
|---|---|---|
| Maven Surefire | target/site/surefire-report.html if report plugin is configured | target/surefire-reports/ |
| Maven Failsafe | Report depends on plugin/site configuration | target/failsafe-reports/ |
| Gradle | build/reports/tests/test/index.html | build/test-results/test/ |

Paths can change based on project configuration. Read build output to find actual locations; do not assume HTML reports are always generated if the plugin is not configured.

Evidence should include:

- JUnit XML/HTML report.
- Relevant console output.
- Stack traces.
- Screenshots/videos if UI tests.
- Request/response or trace IDs if API tests.
- Environment/config manifest.
- Build/commit and test code revision.
- Fixture version, seed, and resource IDs.
- Run/attempt ID and timestamp.

Do not save only the final screenshot. For unusual failures, retain relevant logs/traces and protect sensitive data with redaction.

## 28. Run Manifest for Traceable Results

A minimal manifest:

~~~yaml
test_run:
  run_id: ci-8421
  commit: a1b2c3d4
  build_tool: maven
  wrapper_version: 3.9.9
  java:
    vendor: temurin
    version: 17
  test_engine: junit-jupiter
  suite:
    tags:
      - fast
      - integration
    selected_tests: 142
  environment:
    profile: test
    timezone: UTC
    config_revision: cfg-104
  fixture:
    id: order-fixtures
    version: 3.1.0
  reports:
    junit_xml: target/surefire-reports
  result: FAILED
~~~

Values are illustrative. Real manifests should be generated from runtime information, not entered manually if the pipeline can collect them. Do not write credentials, tokens, or raw PII into the manifest.

## 29. Comparing Results Across IDE, CLI, and CI

When the same test produces different results, compare in order:

| Attribute | What to Reconcile |
|---|---|
| Source | Commit and whether working tree has uncommitted changes |
| JDK | Vendor, version, toolchain |
| Build | Wrapper and plugin versions |
| Classpath | JUnit engine, dependencies, and test resources |
| Selection | Tags, include/exclude, profile |
| Runtime config | System properties, environment variables |
| Locale/time | Timezone, locale, encoding, clock |
| Filesystem | Case sensitivity, path separator, permissions |
| Services | Database, queue, external sandbox, versions |
| Data | Fixture, seed, namespace, cleanup |
| Parallelism | Worker count, ordering, shared resources |
| Evidence | Report completeness, run ID, attempt |

Do not change multiple factors at once. Pick one difference, reproduce it, and gather evidence to identify the cause.

## 30. Analyzing When IDE Passes but CI Fails

Common causes:

- CI uses a different JDK.
- Linux paths are case-sensitive while Windows paths are not.
- Missing fixture files because they were not committed or wrong resource paths.
- Unprovided environment variables or secrets.
- Service dependencies not yet ready.
- Different timezone/locale.
- Tests running in parallel and using shared state.
- Tests depending on execution order.
- Shorter CI timeout.
- Different network or rate limits.

Procedure:

1. Obtain the run ID and CI test report.
2. Confirm the CI commit matches the local commit.
3. Obtain the command and build tool version.
4. Compare JDK/config/fixtures.
5. Rerun the exact task/filter in an equivalent environment.
6. If the failure repeats, analyze product/test; if it fails only in the environment, investigate dependencies/config/isolation.

Do not disable tests or increase timeouts indefinitely just to make CI green. Changes must have evidence of the cause.

## 31. Analyzing When Maven Passes but Gradle Fails (or Vice Versa)

If a project supports both build tools, compare:

- JUnit Platform engine/runtime.
- Test include/exclude patterns.
- Test task/phase.
- System properties and environment.
- Working directory.
- Test resource filtering.
- Parallel execution.
- Dependency resolution and version conflicts.
- Java toolchain.
- Plugin defaults.

The two build tools may not run the same set of tests if configured differently. First compare the discovered test lists and reports, then compare actual behavior.

If the repository officially supports only one build tool, the other tool is only an experimental way to run and is not the canonical source for the release gate.

## 32. Distinguishing Assertion Failure, Test Error, and Infrastructure Failure

Not every red test is a product defect:

| Failure Type | Indicator | Handling Approach |
|---|---|---|
| Assertion failure | Actual differs from expected | Check requirement, actual, and product behavior |
| Test code error | NullPointerException or wrong setup in test | Fix test/fixture |
| Discovery/config error | Test or engine not found | Check build config/classpath |
| Infrastructure failure | DB/runner/network unavailable | Restore dependency and rerun in a controlled manner |
| Timeout | Deadline exceeded | Classify product latency, deadlock, or test timeout |
| Flaky failure | Unstable pass/fail | Check race, clock, data, and isolation |

Record the source of failure in the report/defect. Do not assign a product defect before confirming the test ran under the right conditions.

## 33. Handling Flaky Tests

A test can be flaky due to:

- Fixed sleeps instead of waiting for conditions.
- Shared database records or accounts.
- Asynchronous queue/event processing.
- Non-deterministic clocks or random seeds.
- Parallel tests sharing ports/caches/files.
- Unstable external services.
- Tests depending on execution order.
- Incomplete cleanup.

To handle:

1. Preserve both failed and passed attempts.
2. Record seed, run/worker ID, and environment.
3. Run repeatedly within limits to measure instability.
4. Check resource ownership and isolation.
5. Replace sleep with bounded polling when appropriate.
6. Use deterministic fake clocks/seeds for unit tests.
7. Fix root cause and add regression coverage.
8. Only quarantine temporarily if there is an owner, ticket, expiry, and risk acceptance.

Do not use a final passing attempt to erase failure history. A flaky critical test can signal a real race condition.

## 34. Parallel Execution and Test Isolation

The IDE often runs a single class or method; CI may run multiple workers/shards. This difference exposes shared state:

- Same account or tenant.
- Same database row or schema.
- Same queue/topic/consumer group.
- Same file path or port.
- Same browser profile/session.
- Same cache key or feature flag.

Each test/run should have its own namespace or resource ID. Cleanup must delete only resources owned by the test. If a test depends on ordering, explicitly define that dependency and consider separating it from the parallel suite.

Do not enable parallel execution before checking isolation. Increasing worker count is not the fix for a slow test suite if it makes results non-deterministic.

## 35. Test Lifecycle and Cleanup

JUnit provides lifecycle callbacks such as BeforeEach, AfterEach, BeforeAll, and AfterAll. Use them to prepare and release resources:

~~~java
class OrderRepositoryIT {

    @BeforeEach
    void prepareData() {
        // create isolated data for this test
    }

    @AfterEach
    void cleanData() {
        // remove only resources owned by this test
    }
}
~~~

As an illustrative example, setup/cleanup should be implemented for actual resources. Cleanup should not delete shared data or obscure evidence needed for investigation. If setup fails, the report must distinguish a test unable to run from an assertion failure.

## 36. Retries and Test Reruns

Reruns can help identify intermittent failures, but must not turn a failure into a pass without recording attempts:

- Record the first attempt.
- Record the retry reason.
- Keep reports for each attempt.
- Reset fixtures/resources if required by policy.
- Use the same seed/context when reproducing.
- Determine the final state according to gate policy.

If the first attempt fails with the exact symptom and a subsequent attempt passes, classify as flaky or intermittent per policy; do not automatically close the defect. Retries do not replace fixing race conditions or unstable environments.

## 37. Running Regression After Fixing a Defect

After a developer provides a fix:

1. Confirm the build/commit containing the fix.
2. Run the test reproducing the original defect.
3. Run tests covering the same requirement/acceptance criteria.
4. Run regression related to the component and callers.
5. Run integration/contract tests if boundaries changed.
6. Verify test data and environment are on the right versions.
7. Save reports and evidence for the new build.
8. Update defect to verified/closed or reopen based on results.

Do not close a defect just because one test method passed if other mandatory criteria have not been verified.

## 38. Collecting Evidence When Tests Fail

A failure record should contain:

- Test ID/class/method.
- Build/commit and build tool version.
- JDK/runtime.
- Command/task and test filter.
- Run/attempt ID.
- Expected and actual.
- Stack trace.
- Fixture version/seed/resource ID.
- Environment/config revision.
- Relevant logs, traces, screenshots, or responses.
- Timestamp and timezone.

Evidence must be sufficient for someone else to inspect without having to ask the person who ran the test. Redact tokens, secrets, personal data, and sensitive payloads before attaching to the defect tracker.

## 39. Setting Quality Gates for the JUnit Suite

A gate may require:

- All required tests are discovered and executed.
- Critical tests do not fail.
- No tests are skipped outside policy.
- Test run is tied to the exact commit/artifact.
- Reports are generated and uploaded.
- No environment/isolation issue invalidates the run.
- Coverage of changed components meets criteria.
- Flaky tests have an owner and expiry; critical flaky tests are not ignored.

Do not gate solely on pass percentage. A failing test protecting authorization or data integrity must be handled specifically even if most of the suite passes.

## 40. Preserving Reports When Tests Fail in CI

CI should upload reports with an always-run condition, e.g., if: always() in GitHub Actions. If the test task fails, the pipeline still needs to preserve:

- JUnit XML.
- HTML report if available.
- Console log.
- Screenshots/traces for UI tests.
- Environment manifest.

Set retention matching defect investigation timelines and organizational policy. Do not store sensitive artifacts beyond the necessary timeframe or access scope.

## 41. Step-by-Step Integrated Practice

Perform on a sample JUnit project or assigned project:

**Step 1 — Prepare**

- Check out the right branch/commit.
- Check JDK and wrapper versions.
- Sync project in the IDE.
- Confirm test source, resources, and dependencies.

**Step 2 — Run in IDE**

- Run a single test method.
- Run the class containing that test.
- View expected/actual and report.
- Inspect the run configuration.

**Step 3 — Run with Build Tool**

- Maven: .\mvnw.cmd -Dtest=OrderServiceTest test.
- Gradle: .\gradlew.bat test --tests "*OrderServiceTest".
- Run the full verification task appropriate for the project.
- Compare discovered test count and results.

**Step 4 — Run by Tag**

- Run the fast group.
- Run integration/contract per task and profile.
- Check skipped and not-run tests.

**Step 5 — Run in CI**

- Push branch or create a pull request.
- Verify right commit, JDK, and wrapper.
- Inspect pipeline command and test count.
- Download reports regardless of whether pipeline passes or fails.

**Step 6 — Analyze Differences**

- Compare IDE/local/CI run manifests.
- Inspect environment, data, timezone, and parallelism.
- Classify product/test/infrastructure failures.

**Step 7 — Save Evidence and Regression**

- Create a defect if actual violates expected.
- Save run/attempt and evidence.
- After fix, run original test and related regression.
- Update defect status based on results.

## 42. Command and Output Comparison Table

| Activity | IDE | Maven | Gradle |
|---|---|---|---|
| One method | Run method | -Dtest=Class#method test | --tests "*Class.method" |
| One class | Run class | -Dtest=Class test | --tests "*Class" |
| Unit suite | Run tag/suite | test | test |
| Full verification | Run build configuration | verify | check |
| Tag selection | JUnit configuration | -Dgroups=tag | -PincludeTags=tag per config |
| Reports | IDE test view | target/surefire-reports | build/reports/tests and build/test-results |

Commands are examples based on the presented configuration. Check the project's actual plugins/tasks before using as a runbook.

## 43. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| IDE finds no JUnit tests | JUnit engine or test source not recognized | Sync build, check JUnit Platform and module classpath |
| Maven runs 0 tests | Wrong Surefire include pattern or provider | Check test naming, plugin version, and report |
| Gradle runs 0 tests | Missing useJUnitPlatform() or wrong task/source set | Check test task and test runtime |
| IDE passes, CI fails | Different JDK, timezone, env, filesystem, or parallelism | Compare manifests and reproduce in equivalent environment |
| Maven passes, Gradle fails | Different filter, dependencies, or system properties | Compare test discovery, classpath, and config |
| Integration tests do not run | Failsafe/separate task not invoked | Check lifecycle binding and CI command |
| No report after failure | Artifact upload did not run or wrong path | Use always-run upload and verify paths |
| Tests fail intermittently | Shared data, timing, or dependencies | Collect attempt history and fix isolation/determinism |
| Tests fail only on Linux | Path case, permissions, or line endings | Check resource paths and filesystem assumptions |
| Tests pass and gate turns green despite missing cases | Skipped/not-run not checked | Reconcile required test inventory with report |

## 44. Anti-Patterns to Avoid

- **Assuming running tests in the IDE is enough:** bypasses the build lifecycle and CI configuration.
- **Using different JDKs without recording:** results cannot be compared.
- **Using global Maven/Gradle instead of wrappers:** version drift across machines.
- **Maintaining a separate test suite for CI:** testing logic diverges.
- **Looking only at exit code:** misses skipped or undiscovered tests.
- **Saving reports only on pass:** loses the most critical evidence on failure.
- **Using personal profiles/secrets:** pipeline is not reproducible.
- **Using shared test data:** causes races and cross-contamination.
- **Increasing retries to hide flakiness:** distorts quality gate signals.
- **Invoking test while thinking integration ran:** skips separate task/phase.
- **Running in parallel without isolation:** order-dependent failures.
- **Disabling tests to make CI green:** creates unmanaged coverage gaps.
- **Debugging with overly verbose logs containing secrets:** exposes credentials or sensitive payloads.
- **Not saving build/commit:** unknown which artifact the tests verified.

## 45. Checklist Before Considering a Test Pipeline Ready

**Environment**

- [ ] IDE, build tool, and CI use compatible JDKs.
- [ ] Maven/Gradle wrapper is pinned and used.
- [ ] Test profile, timezone, locale, and encoding are defined.
- [ ] Dependencies and external services are ready.
- [ ] Secrets are retrieved from proper secret management, not stored in source.

**Test execution**

- [ ] JUnit Platform/engine is configured properly.
- [ ] Test discovery and tag selection are accurate.
- [ ] Required unit, component, integration/contract tests ran.
- [ ] Test data/fixtures are versioned and isolated.
- [ ] Parallelism, timeouts, and retries follow policy.

**Evidence and triage**

- [ ] XML/HTML reports are generated and saved.
- [ ] Runs are linked to commit, build, JDK, and config.
- [ ] Failures include expected/actual and stack traces.
- [ ] Artifacts are uploaded even when tests fail.
- [ ] Secrets and sensitive data are redacted.

**Gate and regression**

- [ ] No critical test failures.
- [ ] Skipped, blocked, and not-run tests are explained.
- [ ] Flaky tests have owners and expiry dates.
- [ ] Post-fix regression ran on the right build.
- [ ] Defects are verified/reopened based on evidence.

Running the same JUnit suite via IDE, Maven or Gradle, and CI helps the team maintain a single unified test source from development through release. Pin the JDK and build wrapper, synchronize test discovery, tags, profiles, and fixtures, verify both unit and integration tasks, and save reports along with a run manifest in every environment. When results differ, compare commits, toolchains, configuration, data, and isolation before drawing conclusions; when tests fail, preserve evidence, classify the root cause, and run regression after the fix. A pipeline should only be considered ready when required tests actually ran on the right build with traceable evidence.
