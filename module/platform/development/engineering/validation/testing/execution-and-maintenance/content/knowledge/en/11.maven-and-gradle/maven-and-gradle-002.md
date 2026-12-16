# Maven Surefire, Failsafe, and the Unit/Integration Test Lifecycle

In a Java project, unit tests and integration tests verify different scopes and therefore need to be organized at appropriate points in the build process. Maven provides two commonly used plugins for this: **Maven Surefire** executes tests in the `test` phase, while **Maven Failsafe** executes integration tests in the `integration-test` phase and aggregates results in `verify`.

This separation lets a pipeline run unit tests early for fast feedback, then start required dependencies, run integration tests, and tear down the environment before deciding whether the build succeeded. If the wrong phase is invoked or tests are misnamed, the pipeline can skip integration tests while still returning a success code.

Gradle supports the same goal using its own task and source set model, without using Surefire or Failsafe. This article covers how to organize both test types in Maven, how they map to Gradle, and what controls are needed so results remain reproducible, traceable, and maintainable in CI/CD.

## 1. Distinguishing Unit Tests and Integration Tests

A unit test checks a small unit of a program, typically a class or a function, under controlled dependencies. These tests usually run fast and do not require databases, networks, or external services. Dependencies can be replaced with mocks, stubs, or fakes.

An integration test checks how multiple components work together across more realistic boundaries, such as:

- Repositories interacting with a database.
- Services calling HTTP APIs or message brokers.
- Applications reading configuration and initializing dependencies.
- Multiple modules collaborating in a business flow.
- Applications starting up in an environment close to deployment.

Using a database does not automatically make a test an integration test, nor is every test with mocks a unit test. Classification should be based on the boundary the test intends to verify and the dependencies actually exercised.

| Criterion | Unit Test | Integration Test |
|---|---|---|
| Scope | A small unit of logic. | Interaction across multiple components or services. |
| Dependencies | Usually replaced with mocks, stubs, or fakes. | Uses real dependencies or controlled integration environments. |
| Duration | Typically short. | Typically longer due to initialization and I/O. |
| Data | Small, in-memory, or minimal fixtures. | Requires schemas, seeds, namespaces, or integrated data. |
| Environment | Minimal external environment dependency. | Requires endpoints, databases, containers, or services. |
| Goal | Verify local logic. | Verify contracts and interactions between components. |
| Pipeline placement | Run early on every change. | Run after unit tests and required environments are ready. |

Each test should have a clear goal. If a test is labeled an integration test yet mocks every dependency, it may not be verifying real integration. Conversely, unit tests should not spin up an entire service stack when the logic under test can be isolated.

## 2. Maven Lifecycle and Plugin Placement

Maven executes builds according to lifecycles. For a standard Java project with regular packaging, key phases in the default lifecycle include:

~~~text
validate
   |
   v
compile
   |
   v
test-compile
   |
   v
test
   |   Maven Surefire
   v
package
   |
   v
pre-integration-test
   |   Start integration environment
   v
integration-test
   |   Maven Failsafe: run integration tests
   v
post-integration-test
   |   Collect evidence, stop environment
   v
verify
       Maven Failsafe: check integration test results
   |
   v
install
   |
   v
deploy
~~~

Invoking any phase automatically runs all preceding phases in the same lifecycle. For example, **mvn verify** runs from the beginning up to `verify`. Consequently, it can execute compile, test-compile, unit tests, package, integration tests, cleanup, and result verification.

### 2.1. Surefire Binds to the `test` Phase

Maven Surefire Plugin executes unit tests in the **test** phase. For Java projects using the default lifecycle, Surefire is typically invoked via Maven's default binding for this phase.

When running:

~~~bash
mvn test
~~~

Maven runs prior phases, compiles production and test sources, and invokes Surefire to execute discovered tests. This command does not automatically run Failsafe integration tests configured in the `integration-test` phase.

### 2.2. Failsafe Binds to `integration-test` and `verify`

Maven Failsafe Plugin is typically configured with two goals:

- **failsafe:integration-test**: discover and execute integration tests.
- **failsafe:verify**: read recorded results and fail the build if any integration test failed.

Failsafe separates executing tests from deciding whether the build fails. This gives Maven the opportunity to proceed to `post-integration-test` to stop services, release containers, or collect artifacts before `verify` renders the final outcome.

### 2.3. Why Run `verify`?

If you only run:

~~~bash
mvn integration-test
~~~

Maven stops at the `integration-test` phase. The `post-integration-test` and `verify` phases have not run yet. This can prevent cleanup from occurring and leave Failsafe results unaggregated into the final build status.

In CI, when running all configured integration tests, teams commonly use:

~~~bash
mvn clean verify
~~~

This command runs through both `post-integration-test` and `verify`. Do not substitute `mvn integration-test` and conclude that the pipeline has completed full verification.

## 3. Maven Surefire: Executing Unit Tests

Surefire is responsible for finding and running tests within a Maven module's scope. It integrates with test providers such as JUnit Platform, JUnit 4, or TestNG depending on dependencies and plugin version.

### 3.1. Default Test Naming Conventions

Surefire has common default discovery conventions for test classes, such as:

- Test*.java
- *Test.java
- *Tests.java
- *TestCase.java

Example:

~~~text
src/test/java/
  com/example/
    PriceCalculatorTest.java
    CustomerValidatorTest.java
    TestAddressParser.java
~~~

File naming is a critical part of discovery. A test class with valid annotations that does not match an include pattern or sits outside the test source set may still not be executed.

Custom includes/excludes can be configured in the plugin. When changing conventions, check reports to confirm the number of discovered tests rather than relying only on Maven's exit code.

### 3.2. Declaring JUnit Jupiter

Dependency example in `pom.xml`:

~~~xml
<properties>
    <junit.version>PINNED_JUNIT_VERSION</junit.version>
    <maven.test.plugin.version>PINNED_MAVEN_TEST_PLUGIN_VERSION</maven.test.plugin.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

`PINNED_JUNIT_VERSION` and `PINNED_MAVEN_TEST_PLUGIN_VERSION` are placeholders in this example. Projects must replace them with specific approved versions in the parent POM or project properties. Do not let builds rely on implicit plugin versions supplied by the environment.

With JUnit Jupiter, use a Surefire version compatible with JUnit Platform. In modern configurations, the plugin can automatically choose the appropriate provider from dependencies. Only add a separate provider when required by the documentation of the plugin version in use.

### 3.3. Explicit Plugin Configuration

Surefire configuration example:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`failIfNoTests` is useful when a module is expected to have unit tests. For an aggregator POM or a resource-only module, enabling this option mechanically can cause builds to fail even though the module has no tests by design. Set it according to each module's role.

### 3.4. Surefire Reports

Surefire typically writes reports under:

~~~text
target/surefire-reports/
~~~

Common files include per-class XML reports and summary text files. Reports show which tests ran, which were Pass/Fail/Error/Skipped, durations, and exception details.

CI should archive the report directory as an artifact even when tests fail. When reports are missing, determine whether Surefire was invoked, whether test discovery found any tests, or whether execution terminated before writing results.

## 4. Maven Failsafe: Executing Integration Tests

Failsafe is designed to run integration tests within the Maven lifecycle. The key distinction is that the test execution goal does not immediately halt the build just because a test fails; the `verify` goal determines the final outcome.

### 4.1. Integration Test Naming Conventions

Failsafe has common default discovery conventions:

- IT*.java
- *IT.java
- *ITCase.java

Example:

~~~text
src/test/java/
  com/example/
    CustomerRepositoryIT.java
    CheckoutFlowIT.java
    ITApplicationStartup.java
~~~

Separating unit test and integration test names prevents Surefire and Failsafe from accidentally running the same class twice. A class named `CheckoutFlowIT` typically does not match Surefire's default unit test patterns, but matches Failsafe's patterns.

If a project uses different conventions, declare explicit includes/excludes and inspect both report directories.

### 4.2. Declaring Both Failsafe Goals

Configuration example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>${maven.test.plugin.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
~~~

This example uses a shared property so Surefire and Failsafe are managed at the same version. Projects can use two separate properties if they need to upgrade or control them independently. Pin specific plugin versions in the parent POM or `pluginManagement` so modules share consistent configuration.

`integration-test` runs tests and saves results. `verify` checks those results. Both goals must be configured; declaring only `integration-test` will not perform final result verification per the expected workflow.

### 4.3. Configuring the Environment Before and After Integration Tests

Maven has dedicated phases for integration tests:

- **pre-integration-test**: start servers, containers, databases, or dependencies.
- **integration-test**: run Failsafe.
- **post-integration-test**: collect logs/traces, stop services, and perform cleanup.
- **verify**: Failsafe checks results and decides whether the build passes or fails.

For example, a container management plugin can be bound to start in `pre-integration-test` and stop in `post-integration-test`. Verify goal ordering and resource ownership so teardown only stops resources created by the current build.

Do not put all cleanup in a trailing shell command at the end of the pipeline if Maven can manage it in the lifecycle. When Maven runs all the way to `verify`, cleanup phases execute in lifecycle order. Even so, maintain fallback cleanup in case the process or runner is killed abruptly.

### 4.4. Why Does Failsafe Defer Build Failure?

Suppose an integration test fails while a database container is running. If the build stopped immediately in `integration-test`, `post-integration-test` goals might not run. Containers and test data could remain behind.

Failsafe records failures during execution, lets Maven proceed through `post-integration-test`, and only fails the build at `verify`. This gives cleanup a chance to complete while preserving reports.

This mechanism does not guarantee cleanup in every scenario. If the JVM crashes, the runner disconnects, or the process is killed, lifecycle callbacks may not execute. External resources still need run-ID tagging and controlled cleanup jobs.

### 4.5. Failsafe Reports

Failsafe typically writes reports under:

~~~text
target/failsafe-reports/
~~~

Reports should be archived alongside Surefire reports so operators can distinguish unit test failures from integration test failures. Summary files are also useful when investigating why the `verify` goal failed the build.

## 5. POM Example Organizing Both Test Groups

A POM can manage versions and both plugins separately. Condensed example:

~~~xml
<properties>
    <junit.version>PINNED_JUNIT_VERSION</junit.version>
    <maven.test.plugin.version>PINNED_MAVEN_TEST_PLUGIN_VERSION</maven.test.plugin.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>${maven.test.plugin.version}</version>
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
~~~

In this example, unit tests following Surefire conventions run in the `test` phase; integration tests following Failsafe conventions run in `integration-test` and are verified in `verify`. Placeholder properties must be replaced with specific versions verified by the project.

To manage environment startup, add corresponding plugins or executions to `pre-integration-test` and `post-integration-test`. Do not let integration tests rely on a server running on an engineer's machine that the pipeline does not start.

### 5.1. Separating Includes/Excludes When Needed

If a project uses special naming conventions, configure explicit includes for Surefire:

~~~xml
<configuration>
    <includes>
        <include>**/*UnitTest.java</include>
    </includes>
</configuration>
~~~

For Failsafe, use a corresponding pattern for integration tests. Do not configure the same class to run under both plugins unless intentional.

When changing includes/excludes, verify the actual number of discovered tests. A misconfiguration can cause a green build because zero tests ran.

## 6. Maven Commands and Expected Outcomes

Different commands stop at different phases and therefore run different groups of tests.

| Command | Surefire Unit Tests | Failsafe Integration Tests | `post-integration-test` Cleanup | Failsafe `verify` |
|---|---|---|---|---|
| mvn test | Yes | No | No | No |
| mvn package | Yes | No | No | No |
| mvn integration-test | Yes | Yes | No | No |
| mvn verify | Yes | Yes | Yes | Yes |
| mvn clean verify | Yes | Yes | Yes | Yes, after clean |

This table describes the default lifecycle when plugins and executions are properly configured. Profiles, skip properties, or module settings can alter actual behavior.

### 6.1. Fast Unit Test Execution

~~~bash
mvn -Dtest=PriceCalculatorTest test
~~~

`-Dtest` is Surefire's test selection mechanism. This command is suited for quickly running a single unit test class or pattern during development.

### 6.2. Running Integration Tests with Filters

~~~bash
mvn -Dit.test=CheckoutFlowIT verify
~~~

`-Dit.test` is Failsafe's test selection property. Even when filtering integration tests, still invoke `verify` so Failsafe aggregates results and lifecycle cleanup runs.

Filter syntax can accept classes or patterns depending on plugin version. Check the documentation for the pinned version when selecting methods, multiple classes, or wildcards.

### 6.3. Running the Full Test Suite

~~~bash
mvn clean verify
~~~

This is typically the right command for CI when the goal is to compile, run unit tests, run configured integration tests, clean up, and verify the final result.

### 6.4. Skip Options to Control

Common properties:

- **-DskipTests**: skips test execution as supported by plugins; test compilation typically still runs.
- **-Dmaven.test.skip=true**: skips both test compilation and test execution in plugins that support this property.
- **-DskipITs**: skips Failsafe integration tests according to the corresponding property.

These properties are useful for specialized build tasks, but should not be used in quality gates without explicitly recording which tests were skipped. A passing build with skipped tests does not mean quality has been verified.

## 7. Separating Test Sources and Test Data

Maven Java projects commonly place both unit tests and integration tests in `src/test/java`, distinguishing them by class name. This is simple, though dependencies and resources are shared. Larger projects may choose separate source sets or modules for cleaner separation.

A basic structure:

~~~text
src/
  main/
    java/
    resources/
  test/
    java/
      com/example/
        PriceCalculatorTest.java
        CheckoutFlowIT.java
    resources/
      fixtures/
      application-test.yml
~~~

If integration tests need heavy resources or separate dependencies, they can be split into a Maven module or a custom test source directory via plugins. Considerations:

- Unit tests should not depend on containers or credentials meant only for integration tests.
- Integration tests require versioned fixtures, schemas, and seeds.
- Data must be isolated per run or per test when running in parallel.
- Artifacts must link to test reports and run IDs.
- Cleanup must have clear ownership and retention rules.

Separating sources does not automatically create isolation. Plugins, classpaths, dependencies, and lifecycles still must be configured properly.

## 8. Gradle: Equivalent Task Model

Gradle does not use Maven Surefire or Failsafe. With the Java plugin, Gradle provides the `test` task of type `Test` to run unit tests. The `check` task is the verification lifecycle task and depends on `test` by default.

For integration tests, teams commonly create a separate source set and an `integrationTest` task. This task also uses type `Test`, but has its own classpath and test classes.

### 8.1. Source Set Structure

A common layout:

~~~text
src/
  main/java/
  test/java/
  integrationTest/java/
  integrationTest/resources/
~~~

`test` holds unit tests; `integrationTest` holds tests requiring integration dependencies. Separate configurations can be created for integration test dependencies or inherit required dependencies from the `test` configurations.

### 8.2. Gradle Groovy DSL Example

Example in `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:PINNED_JUNIT_VERSION'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

sourceSets {
    integrationTest {
        compileClasspath += sourceSets.main.output + configurations.testCompileClasspath
        runtimeClasspath += output + compileClasspath + configurations.testRuntimeClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter test
}

check.dependsOn integrationTest
~~~

`PINNED_JUNIT_VERSION` is a placeholder; the project must replace it with a specific managed version. The above configuration is a basic template; projects may need additional dependencies, system properties, environment variables, or service setup for integration tests.

`shouldRunAfter test` defines execution order if both tasks appear in the task graph. It does not make `test` a dependency of `integrationTest`. In this example, `check` depends on both `test` (via the Java plugin) and `integrationTest`.

### 8.3. Running Gradle Tasks

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

- `test` runs unit tests.
- `integrationTest` runs the integration test source set.
- `check` runs verification tasks wired into the lifecycle, including `integrationTest` in this example.

If running `integrationTest` directly, `test` does not run automatically just because of `shouldRunAfter`. If you want that command to always run unit tests first, declare the appropriate dependency or use `check`.

### 8.4. Comparing Maven and Gradle

| Item | Maven | Gradle |
|---|---|---|
| Unit tests | Surefire in `test` phase. | `test` task of type `Test`. |
| Integration tests | Failsafe in `integration-test` and `verify`. | Project-declared `integrationTest` task. |
| Lifecycle | Phases execute sequentially along lifecycle. | Task graph and task dependencies/ordering. |
| Environment cleanup | Can bind to `pre/post-integration-test`. | Can use task dependencies/finalizers or resource management plugins. |
| Overall verification | `mvn verify`. | `check` once verification tasks are wired. |
| Test discovery | Surefire/Failsafe patterns or plugin config. | Test source sets, framework, and `Test` task filters. |
| Reports | `target/surefire-reports`, `target/failsafe-reports`. | Typically under `build/reports/tests/` per task. |

Do not apply Surefire/Failsafe configurations to Gradle. Use Gradle's task and source set model, and ensure integration tests are wired into the lifecycle task that CI actually calls.

## 9. Managing Integration Test Dependencies and Environments

Integration tests often require databases, message brokers, services, or containers. Environment preparation should be tied to the lifecycle so it runs identically locally and in CI.

### 9.1. Starting Dependencies

Teams can use test containers, Docker Compose, container management plugins, or dedicated provisioned test environments. Regardless of approach:

- Pin image or dependency versions.
- Choose non-conflicting ports and namespaces.
- Wait for readiness conditions, not just process startup.
- Provide credentials via a secret store or CI environment.
- Seed versioned data and verify after loading.
- Record endpoints, image digests, and schema revisions as needed.

Do not depend on services started manually on an engineer's machine that the pipeline does not know how to launch.

### 9.2. Stopping Dependencies

After integration tests, collect necessary logs and traces, then stop containers or services owned by the run. With Maven, place this in `post-integration-test` where appropriate. With Gradle, design cleanup or finalizer tasks that fit the task graph and guarantee ordering.

Cleanup should be idempotent and have a timeout. If a runner is killed, a fallback mechanism should clean up leftover resources based on run ID, owner tag, and retention.

### 9.3. Data and Namespaces

Each run or worker should have its own namespace when tests write data. Avoid letting parallel integration tests update a shared account or record simultaneously. For read-only reference data, pin the revision throughout the run.

Record seeds, fixture revisions, run IDs, attempt IDs, and resource IDs in a manifest so failures can be replayed.

## 10. Classifying Errors and Handling Results

Not every build failure is a test assertion failure. Classify failures by phase:

| Error Type | Example | Investigation Focus |
|---|---|---|
| Compile failure | Test source does not compile. | Source code, dependencies, JDK, and compiler config. |
| Discovery failure | Expected tests not found. | Class names, includes/excludes, source sets, provider. |
| Unit test failure | Assertion or exception in unit test. | Local logic and fixtures. |
| Integration setup failure | Container not ready or seed failed. | Environment, network, credentials, readiness. |
| Integration test failure | Incorrect API, database, or message flow. | Service logs, traces, data lineage, and contracts. |
| Teardown failure | Failed to stop resources or clean up data. | Ownership, timeouts, and cleanup mechanisms. |
| Verification failure | Failsafe `verify` detects failing integration tests. | Failsafe reports and summary. |

Surefire and Failsafe reports must be preserved even when the build fails. Saving only console logs causes teams to lose structured test results and makes it difficult to link failures to specific test cases.

### 10.1. Distinguishing Skipped from Passed

Tests skipped due to assumptions, tags, filters, or skip properties are not Passed tests. CI reports must clearly show:

- Which tests ran.
- Which tests were skipped.
- Which tests were not discovered.
- Which tests were blocked by setup.
- Which tests failed.
- Which tests were inconclusive because the runner was aborted.

Green builds with zero tests or all integration tests skipped must be caught by appropriate policies.

### 10.2. Retaining Reports on Failure

Configure the pipeline to collect report directories in a step that always runs after tests, even when prior tasks fail. In Maven, `target/surefire-reports` and `target/failsafe-reports` are critical artifacts. In Gradle, preserve per-task test reports in `build/reports/tests/` and XML results according to project configuration.

## 11. Selecting Profiles and Environment Conditions

Some integration tests only run in environments with specific dependencies. Maven profiles or Gradle properties can control configuration, but avoid letting profiles silently skip tests in quality gates.

### 11.1. Maven Profiles

Profiles can enable a group of integration test settings, such as choosing endpoints or container configurations. If a profile enables plugin execution, ensure CI passes the right profile.

Example:

~~~bash
mvn -Pci-integration clean verify
~~~

Profiles do not replace lifecycles. When a profile is enabled, still invoke phases far enough to execute `integration-test`, `post-integration-test`, and `verify`.

### 11.2. Gradle Properties

Gradle can accept properties to configure endpoints or enable a group of tasks. However, if the `integrationTest` task is not in the `check` task graph, CI calling `check` will not run it.

Document required tasks and properties in the pipeline definition. Avoid setups where local runs execute integration tests while CI runs only unit tests due to diverging task graphs.

### 11.3. Avoiding Machine-Specific Configuration

Do not hardcode URLs, usernames, passwords, or local paths in `pom.xml` or `build.gradle`. Use environment variables, secret managers, and controlled config profiles. Record the effective configuration source without writing secret values into reports.

## 12. Parallel Execution, Forking, and Stability

Surefire, Failsafe, and Gradle Test can all run tests in parallel when configured. Increasing concurrency reduces duration but can introduce resource contention or data contamination.

### 12.1. Checkpoints

- Do tests share database records or accounts?
- Does each worker have an isolated browser/session?
- Are ports, temporary files, and namespaces unique?
- Can containers or servers handle the concurrent request load?
- Do tests depend on execution order or static state?
- Can retries create duplicate data?
- Do reports link results to workers and attempts?

### 12.2. Forked Processes and Threads

Forking creates separate JVM processes for tests; parallel execution can use threads within one process or combine multiple processes depending on the plugin and framework. These settings affect memory, static state, startup cost, and resource sharing.

Do not pick `forkCount` or parallel thread count based solely on CPU cores. Benchmark by test type, database capacity, and dependencies. Record worker/fork settings in reports for replayability.

### 12.3. Start with Low Parallelism

Measure a baseline with one worker, then scale up gradually while monitoring:

- Wall-clock duration.
- Test throughput.
- Flaky rate.
- Runner CPU/memory.
- Connection pools and queue depth.
- Dependency response times.
- Cleanup failures and resource leaks.

If tests only fail under parallel execution, inspect shared state and data isolation before increasing timeouts or adding retries.

## 13. Controlling Timeouts and Retries

Unit tests should have short, stable execution times. Integration tests may need larger timeouts due to service startup and I/O, yet no test should hang indefinitely.

### 13.1. Scoped Timeouts

Distinguish between:

- Dependency startup timeout.
- Readiness wait timeout.
- Request or database operation timeout.
- Individual test method timeout.
- Overall integration test suite timeout.
- Cleanup and container shutdown timeout.
- CI job deadline.

Child timeouts must fit within parent timeout budgets. If a job deadline expires before cleanup completes, resources can be left orphaned.

### 13.2. Retries Must Not Mask Failures

Retries should only be used for transient failures with clear rationale. Do not retry every assertion failure just to turn the pipeline green. For tests with non-idempotent operations, retries can create duplicate records or transactions.

Store results per attempt, not only the final outcome. A test that passes after a retry must still be identifiable as having failed earlier.

### 13.3. Measuring Duration by Group

Track durations separately for Surefire, Failsafe, setup, and teardown. If integration tests are slow, identify whether the time is spent in container startup, data seeding, requests, or cleanup. Total job duration alone is insufficient to pinpoint bottlenecks.

## 14. CI/CD Pipeline Integration

A testing pipeline can be divided into stages:

~~~text
Checkout source
      |
      v
Compile + unit tests
      |
      v
Package application
      |
      v
Start integration dependencies
      |
      v
Run integration tests
      |
      v
Collect reports and traces
      |
      v
Stop dependencies and cleanup
      |
      v
Verify test results
      |
      v
Publish build artifacts
~~~

With Maven, these steps can be wired into the lifecycle and run with `mvn clean verify`. With Gradle, use properly configured `test`, `integrationTest`, and `check` tasks.

### 14.1. Quality Gates

Quality gates should explicitly define:

- Whether unit tests are mandatory for a module.
- Which integration tests are mandatory per change type.
- Thresholds for skipped or missing tests.
- How flaky tests and retries are handled.
- Which reports must be archived.
- Conditions under which skipping tests is permitted and who approves.
- Whether builds may proceed if integration dependencies are unavailable.

Do not treat a build passing with skipped tests as meeting a quality gate. All exceptions must be explicitly documented in pipeline results.

### 14.2. Recording Metadata for Traceability

Attach to reports or manifests:

- Commit SHA and build ID.
- Module and test suite revision.
- Maven/Gradle and JDK versions.
- Surefire/Failsafe plugin versions or Gradle wrapper version.
- Test filters, profiles, and skip flags.
- Environment and dependency images/versions.
- Run ID, attempt ID, and worker/fork configuration.
- Dataset seed, fixture revision, and config snapshot.
- Reports, logs, traces, and cleanup outcomes.

Do not store secrets or full environment variables in artifacts. Use schema-based allowlists and redaction.

## 15. Common Pitfalls and Fixes

**Running `mvn test` and assuming integration tests ran.** Surefire runs in the `test` phase; Failsafe requires configured executions and the lifecycle must reach `integration-test`/`verify`. Use `mvn verify` when full integration testing is needed.

**Binding only Failsafe `integration-test` and forgetting `verify`.** Test results may not be aggregated into a build failure as intended. Declare both `integration-test` and `verify` goals.

**Calling `mvn integration-test` in CI.** The command stops before `post-integration-test` and `verify`. Use `mvn verify` or `mvn clean verify`.

**Naming integration tests outside expected patterns.** Failsafe will not discover the class, and the pipeline may stay green if no fail-on-empty-tests policy exists. Follow the `IT` convention and inspect reports.

**Surefire and Failsafe running the same class.** Overlapping includes/excludes run tests twice or in the wrong phase. Separate naming conventions and check both report directories.

**Not pinning plugin versions.** Discovery or provider behavior can vary across environments. Manage plugin versions in the parent POM or `pluginManagement`.

**Enabling `failIfNoTests` on every module.** Aggregator modules or test-free modules fail unexpectedly. Configure per module role and quality gate.

**Not cleaning up when tests fail.** Leftover containers or data corrupt subsequent runs. Put cleanup in `post-integration-test` or task finalizers, with fallback cleanup for killed processes.

**Gradle `integrationTest` not wired into `check`.** CI runs `check` but only executes unit tests. Declare `check` depending on `integrationTest` and verify the task graph.

**Confusing `shouldRunAfter` with `dependsOn` in Gradle.** `shouldRunAfter` only orders tasks when both are already in the task graph. Use `dependsOn` when another task must run.

**Using skip flags to make builds green.** Skipped tests prove nothing about quality. Record skip states explicitly and block unapproved skips.

**Saving only console logs.** Missing XML/HTML reports make per-case and duration analysis difficult. Save Surefire, Failsafe, or Gradle reports along with logs and traces.

## 16. Operational Checklist

### Before Running

- [ ] Unit tests and integration tests are clearly classified by the boundary verified.
- [ ] Class naming conventions match Surefire/Failsafe discovery or Gradle source sets.
- [ ] Plugin, framework, and JDK versions are pinned.
- [ ] Integration dependencies and environments have deterministic startup steps.
- [ ] Test data, seeds, namespaces, and cleanup are prepared.
- [ ] CI invokes the right command or task to run all required test groups.

### During Execution

- [ ] Surefire executes unit tests in the `test` phase.
- [ ] Failsafe executes integration tests in `integration-test`.
- [ ] Cleanup runs in `post-integration-test` or an equivalent mechanism.
- [ ] Timeouts and concurrency match capacity.
- [ ] Each test carries run ID, attempt ID, and resource IDs.
- [ ] No unauthorized retries or skips occur.

### After Running

- [ ] Failsafe `verify` or Gradle verification task ran.
- [ ] Surefire/Failsafe/Gradle reports are archived.
- [ ] Test discovery count and skipped count are checked.
- [ ] Cleanup results and leftover resources are logged.
- [ ] Logs, traces, and config snapshots are linked to test reports.
- [ ] Build status reflects both test failures and setup/cleanup failures.
- [ ] Skip exceptions are documented with an owner.

## Conclusion

Maven Surefire and Failsafe split responsibility for running unit tests and integration tests across different Maven lifecycle phases. Surefire runs unit tests in the `test` phase. Failsafe runs integration tests in `integration-test` and verifies results in `verify`, leaving room for `post-integration-test` to gather evidence and clean up.

In Gradle, the equivalent setup uses the `test` task, a dedicated source set and `integrationTest` task, and wiring `integrationTest` into `check`. Regardless of build tool, teams need to check test discovery, invoke the proper lifecycle/tasks, preserve reports, classify setup/test/cleanup errors, and record enough metadata for reproducibility. Doing so ensures a green build reflects that the test suites genuinely ran and passed project policy.
