# The Role of Automated Testing in the Build Contract

A successful build command should provide an understandable and verifiable level of assurance. For a Java project, build users typically expect valid source code, resolved dependencies, passing critical tests, satisfied quality rules, and properly created artifacts. This set of expectations can be viewed as the project's **build contract**.

Automated testing is a key part of this contract. It turns behavioral requirements into repeatable checks that can run on every build or in CI. When tests fail, the build must reflect that failure with an unsuccessful status so that users and pipelines know the artifact is not eligible for release.

The build contract is not a Gradle- or Maven-specific standard. It is a way of describing the project's agreement: which command counts as a full check, which conditions must pass, and which outcomes are eligible for release. Gradle and Maven provide tasks, lifecycles, and plugins to implement that agreement.

## 1. What Does a Build Contract Include?

A build contract typically describes inputs, verification steps, and accepted outputs.

| Component | Question to Answer | Example |
|---|---|---|
| Inputs | Which sources, dependencies, and configurations does the build use? | Java sources, resources, dependency versions, JDK toolchain |
| Compilation | Does the source code compile? | `compileJava`, `compileTestJava` |
| Testing | Is the required behavior verified? | Unit tests, integration tests, API contract tests |
| Quality | Are technical rules satisfied? | Static analysis, formatting, dependency verification |
| Packaging | Is the artifact created properly? | JAR, WAR, distribution ZIP |
| Outcome | Which conditions make the build succeed or fail? | Test failures fail the task and CI blocks merge/release |
| Reproducibility | Can the same inputs produce consistent results? | Dependency locks, toolchains, stable test data |

A good build contract should be clear to both developers and CI. For example, a project might specify:

- `./gradlew check` runs compilation and all required checks, including unit tests and integration tests.
- `./gradlew build` creates artifacts after the required checks succeed.
- CI does not publish a release artifact if `check` fails.
- Tests requiring external services must use a managed test environment and not depend on random data on a personal machine.

When everyone uses the same commands and rules, the build result becomes a more reliable signal about the state of the project.

## 2. Automated Testing Turns Requirements into Verifiable Behavior

An automated test is a program that executes a scenario and verifies that the actual outcome matches expectations. Tests can check return values, data state, exceptions, interactions between components, or communication contracts.

For example, the requirement "an order cannot be confirmed if it has no line items" can be expressed with a test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void rejectsAnOrderWithoutItems() {
        OrderService service = new OrderService();

        assertThrows(
            IllegalArgumentException.class,
            () -> service.confirm(new Order())
        );
    }
}
```

This test records a business rule. If someone changes `OrderService` so that an empty order is accepted, the test will fail and the build will report an error.

Automated testing provides several benefits:

- Detecting regressions when code changes.
- Documenting expected behavior through executable examples.
- Supporting refactoring because checks can be re-run after restructuring code.
- Providing evidence for CI before merging or releasing.
- Helping library users understand supported behavior and edge cases.

However, tests only verify the scenarios that have been designed. A green build does not prove the program is bug-free; it indicates that the checks executed passed within the scope of their data, environment, and assumptions.

## 3. Testing Layers in a Java Project

Not all tests have the same scope or cost. Projects typically combine multiple testing layers.

| Test Type | Scope | Example | Characteristics |
|---|---|---|---|
| Unit test | A single class or small unit of logic | Checking price calculation, validating data | Fast, usually isolates dependencies |
| Integration test | Multiple components working together | Repository with a database, HTTP client with a test server | Verifies more realistic integration |
| Component test | A large component with controlled dependencies | Testing a service module through its public API | Larger scope than unit tests |
| Contract test | Agreement between two systems/components | Consumer-provider API contract | Detects schema or protocol mismatches |
| End-to-end test | Full end-to-end flow | Creating an order via HTTP and verifying it in the database | Close to user behavior, usually slow and environment-sensitive |
| Smoke test | A few core paths after packaging/deployment | Starting the application and calling the health endpoint | Confirms the artifact can start and function basically |

A common model is to prioritize many unit tests, fewer integration tests, and a small number of high-value end-to-end tests. This is a common organizational approach, not a mandatory ratio for every system.

```text
             End-to-end tests
            Fewer, higher cost
          -----------------------
             Contract tests
          -----------------------
            Integration tests
          -----------------------
                Unit tests
           More, fast execution
```

Each testing layer adds a different perspective. Unit tests do not replace testing against a real database if the project depends on SQL behavior; integration tests also do not replace testing edge-case logic in small functions.

### 3.1. Unit Tests

Unit tests verify small units of logic under controlled conditions. Tests usually avoid the network, shared filesystems, and real services so they run quickly and reliably.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void appliesDiscount() {
        PriceCalculator calculator = new PriceCalculator();

        assertEquals(90, calculator.afterDiscount(100, 10));
    }
}
```

Unit tests are well suited for checking business rules, boundary conditions, null handling, data transformations, and input errors. If a test needs to spin up a database or call an external service, it may be testing a broader integration scope.

### 3.2. Integration Tests

Integration tests confirm that multiple components work together. For example, a repository might run against a test database to verify mappings, transactions, indexes, or real queries.

Integration tests can use:

- Ephemeral databases/containers.
- Test HTTP servers or message brokers.
- Filesystems in temporary directories.
- Mock servers with clear contracts.

Importantly, tests must manage resource lifecycles: initialization, data preparation, execution, and cleanup. They should not depend on a personal database containing state from a previous run.

### 3.3. Contract Tests

Contract tests verify compatibility between two communicating parties. For example, a consumer expects an endpoint to return a string `orderId` field; the provider must continue to fulfill that contract.

Contract tests can verify:

- Field names and types in JSON.
- HTTP methods, paths, and status codes.
- Request/response validation rules.
- Message schemas in event-driven systems.
- Agreed-upon errors and boundary conditions.

Contract tests are valuable when services are developed or deployed independently. They help detect API changes that could break consumers before deploying to production.

### 3.4. Post-Packaging Smoke Tests

Unit and integration tests may run on the source set classpath. However, a released artifact can still fail due to missing resources, an incorrect manifest, unpackaged dependencies, or incorrect runtime configuration.

A smoke test can run the packaged artifact, start the application in a test environment, and call a few core endpoints. This is a check closer to the product users will receive.

## 4. Tests Are Part of the Task Graph, Not an Optional Out-of-Band Step

The build tool must connect test tasks into the standard lifecycle. If tests are only invoked manually, someone could run `build` and produce an artifact without executing any tests.

With the Gradle Java plugin, the tasks commonly involved are:

```text
compileJava -----------+
                      |
processResources -----+----> classes
                            |
compileTestJava ------------+
                            |
                            v
                           test
                            |
                            v
                           check
                            |
                            v
                           build
```

This is a conceptual diagram. The Gradle Java plugin has default dependencies, and other plugins can add tasks to the graph.

Key tasks:

| Task | Role |
|---|---|
| `test` | Runs tests of the default primary test source set, `test` |
| `check` | Aggregating lifecycle task for verification checks |
| `assemble` | Creates the project's artifacts |
| `build` | Aggregates verification and assembly |

If a project adds an `integrationTest` task, that task should be wired into `check` if integration tests are a mandatory condition of the build.

### 4.1. Configuring JUnit 5 in Gradle

Example with Groovy DSL:

```groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

`testImplementation` places JUnit on the test compile/runtime classpath. `useJUnitPlatform()` configures the Gradle `Test` task to use the JUnit Platform, which is required when running JUnit Jupiter under common configurations.

Run:

```bash
./gradlew test
```

Or run full verification:

```bash
./gradlew check
```

When running `check`, Gradle executes `test` and other verification tasks attached to the lifecycle.

### 4.2. Adding Integration Tests to `check`

A project can define a separate integration test source set and task. The example below illustrates a basic configuration in Groovy DSL:

```groovy
plugins {
    id 'java'
}

sourceSets {
    integrationTest {
        compileClasspath += sourceSets.main.output + configurations.testRuntimeClasspath
        runtimeClasspath += output + compileClasspath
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
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

In this example, the `integrationTest` source set has the default directory `src/integrationTest/java` and corresponding resources. The `integrationTest` task runs compiled tests from this source set. `shouldRunAfter` suggests running after unit tests if both are selected; `dependsOn` in `check` ensures integration tests are pulled into the graph when running `check`.

For large projects, a convention plugin or shared source set configuration can be used to avoid repeating this setup across multiple modules. You also need to ensure the test framework is properly declared in the integration test configuration.

## 5. Maven Lifecycle and Where Tests Run

Maven organizes builds into lifecycles and phases. Plugins bind goals to the appropriate phases.

Important phases in the default lifecycle:

| Phase | Test-Related Role |
|---|---|
| `test-compile` | Compiles test source code |
| `test` | Runs unit tests |
| `package` | Packages the artifact after tests |
| `pre-integration-test` | Prepares the environment for integration tests |
| `integration-test` | Runs integration tests |
| `post-integration-test` | Cleans up or tears down the test environment |
| `verify` | Verifies results and post-integration conditions |
| `install` | Installs the artifact into the local repository after previous phases |

### 5.1. Unit Tests with Maven Surefire

The Maven Surefire Plugin typically runs unit tests in the `test` phase.

Configuration example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.2.5</version>
    </plugin>
  </plugins>
</build>
```

When running:

```bash
mvn test
```

Maven executes phases prior to `test`, compiles main/test sources, and runs unit tests according to the Surefire configuration.

### 5.2. Integration Tests with Maven Failsafe

The Failsafe Plugin is designed for integration tests and typically binds two goals:

- `integration-test`: executes integration tests.
- `verify`: checks test results and fails the build if errors occurred.

Example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.2.5</version>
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
```

Failsafe separates test execution from final failure reporting so that the `post-integration-test` and `verify` phases have an opportunity to perform cleanup and summarization. Therefore, when using Failsafe, you should run:

```bash
mvn verify
```

Do not only invoke `mvn integration-test` and treat that as the final result of the entire integration test process.

### 5.3. Differences Between `mvn package` and `mvn verify`

If Failsafe is configured for integration tests, `mvn package` reaches the `package` phase but does not run through the `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify` phases that follow `package` in the default lifecycle. Therefore, `mvn package` does not replace `mvn verify` when the build contract requires integration tests.

In CI, `mvn clean verify` is often a suitable choice to run unit tests, integration tests, and configured verification steps before an artifact is considered eligible.

## 6. Test Failures Must Fail the Build

A failing test is only meaningful when it causes the build outcome to reflect that state. If a test task prints errors but the build still exits with code `0`, the pipeline might continue to publish an ineligible artifact.

Typically:

- Tests pass: the test task succeeds.
- An assertion fails or a test throws an unhandled error: the test task fails.
- A test task fails: lifecycle tasks that depend on it cannot complete successfully.
- CI receives a non-`0` exit code and marks the job as failed.

Do not disable failures just to make the pipeline green. If a test is inappropriate or being replaced, handle it explicitly by fixing the test, categorizing it, or changing the contract with review.

### 6.1. Gradle: Do Not Skip Tests in Standard Builds

The following command excludes the `test` task from the graph:

```bash
./gradlew build -x test
```

It is useful for certain diagnostic scenarios or temporary builds, but it should not be used as the CI command for quality verification if tests are part of the build contract.

Gradle also has an `ignoreFailures` option on the `Test` task. When enabled, the task can record test failures without failing the task in the usual way. Only use it when there is a dedicated process for handling results and never let release artifacts bypass quality gates simply because failures were ignored.

### 6.2. Maven: Distinguish Skipping Tests from Skipping Test Compilation

Surefire supports:

```bash
mvn test -DskipTests
```

This option skips test execution while still compiling test sources as usual.

The option:

```bash
mvn package -Dmaven.test.skip=true
```

can skip both test source compilation and test execution via plugins that support this property. These are two different behaviors.

Skip options can be helpful when investigating a build or creating a temporary artifact in a controlled workflow. However, they should not replace the standard CI/release verify command.

## 7. Test Reports Are Build Evidence

When tests run, the build tool and test framework generate reports so developers can see which tests passed, failed, were skipped, or encountered initialization errors.

The Gradle Java plugin typically generates HTML reports at:

```text
build/reports/tests/test/index.html
```

and binary/XML result data in the test task's output directories, depending on the version and configuration.

Maven Surefire typically writes reports to:

```text
target/surefire-reports/
```

Maven Failsafe typically writes reports to:

```text
target/failsafe-reports/
```

Reports can contain:

- Total number of tests executed.
- Counts of passed, failed, and skipped tests.
- Stack traces and assertion messages.
- Execution duration for each test.
- Test suite and environment information.

CI should store test reports as job artifacts, even when the build fails. That way, the team can inspect the root cause without immediately re-running everything locally.

## 8. Automated Testing and Quality Gates

Tests are part of a quality gate, but not the only part. A project can combine:

- Compilation with controlled compiler warnings.
- Unit/integration/contract tests.
- Static analysis and linting.
- Formatting checks.
- Dependency/license/security checks.
- Coverage checks against meaningful thresholds.
- Post-packaging artifact checks.

In Gradle, verification tasks are typically wired into `check`. For example:

```groovy
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
    dependsOn tasks.named('verifyApiCompatibility')
}
```

The `check` task becomes the unified entry point for the project's checks. CI can run:

```bash
./gradlew clean check
```

With Maven, check plugins can be bound to the `verify` phase. CI runs:

```bash
mvn clean verify
```

Do not force every developer to remember a long list of separate test, lint, and check commands. Placing mandatory checks behind a single standard entry point keeps the build contract understandable and consistent.

### 8.1. Coverage Is Not the Sole Measure of Quality

Code coverage measures the portion of code executed during tests according to a criterion such as line, branch, or instruction coverage. High coverage does not guarantee meaningful assertions; a test can execute a line without verifying the right outcome.

Use coverage to find untested code areas and track trends, not as a single number to declare quality. If setting thresholds, choose an appropriate scope and threshold, and ensure reports are generated from the right source and test sets.

### 8.2. Static Analysis Complements Testing

Tests verify behavior when code runs. Static analysis can detect certain bugs or risks that tests have not triggered yet, such as nullability issues, code smells, dangerous APIs, formatting errors, or violations of internal rules.

The two types of checks complement each other. Static analysis does not replace runtime testing, and runtime testing does not replace checking sources and dependencies.

## 9. Test Stability and Repeatability

A build contract is only trustworthy if the same change does not sometimes pass and sometimes fail due to random state unrelated to the code.

Stable tests should:

- Create isolated data for each run.
- Clean up resources after completion.
- Not depend on the execution order of other tests.
- Not use the default wall-clock time, timezone, or locale if results depend on them.
- Control the random seed when using random data.
- Avoid calling production services or uncontrolled shared resources.
- Have reasonable timeouts for network operations and waits.
- Run reliably on a clean CI environment.

For example, instead of assuming the machine's timezone is always UTC, a test should set the timezone or pass an explicit `Clock` to time-dependent logic. Instead of using a personal database, integration tests should spin up an ephemeral database/container or an isolated schema.

## 10. Flaky Tests and Their Impact on the Build Contract

A flaky test is a test that can pass or fail inconsistently even though the code and inputs are supposedly unchanged. Common causes include:

- Tests depending on wall-clock time or timezone.
- Race conditions in multithreaded tests.
- Using fixed ports or shared resources.
- Calling unstable external APIs.
- Failing to clean up data from a previous run.
- Assuming test execution order.
- Timeouts that are too short or sensitive to machine load.

Flaky tests erode trust in CI. If people get used to re-running jobs until they pass, the signal of a test failure loses its value.

When a flaky test is detected:

1. Save the logs, seed, timestamp, and environment of the failing run.
2. Identify the unstable dependency.
3. Reproduce the failure locally or in CI.
4. Fix the root cause such as a race, shared state, timeout, or external dependency.
5. Monitor the test after the fix to ensure it no longer oscillates.

Limited retries can be used as a temporary measure in some pipelines, but retries do not fix the root cause and can mask real bugs. If a test must be quarantined, record the owner, reason, impact scope, and conditions for returning the test to the quality gate.

## 11. Test Isolation and Parallel Execution

Build tools can run multiple tests or test suites in parallel to reduce execution time. This is only safe if tests are independent or resources are isolated.

In Gradle:

```groovy
tasks.named('test') {
    maxParallelForks = 2
}
```

`maxParallelForks` allows Gradle to run multiple test worker processes for a single `Test` task. The appropriate count depends on CPU, RAM, and data isolation. Increasing parallelism can expose race conditions or port/file contention if tests share resources.

With Maven Surefire, fork and parallel execution options are available. Choose a mode based on the test framework, level of isolation, and code thread safety.

A test should not rely on another test running beforehand to prepare data. Each test or test fixture must create the necessary state and clean up afterward.

## 12. Testing Before and After Packaging

Most unit tests run on the source set classpath before the artifact is published. However, some bugs only appear after packaging:

- Missing resources in the JAR.
- Manifest missing `Main-Class` or an appropriate `Class-Path`.
- `META-INF/services` service descriptors overwritten when building a fat JAR.
- Runtime dependencies not packaged or resolved correctly.
- Incorrect module path / JPMS configuration.
- Startup scripts pointing to the wrong classpath.

Therefore, a complete build contract may include a smoke test or artifact verification step after `jar`/`assemble`.

Example task checking whether the JAR exists:

```groovy
tasks.register('verifyApplicationJar') {
    dependsOn tasks.named('jar')
    inputs.file(tasks.named('jar').flatMap { it.archiveFile })

    doLast {
        def archive = tasks.named('jar').get().archiveFile.get().asFile
        if (!archive.isFile() || archive.length() == 0) {
            throw new GradleException("Application JAR is missing or empty: ${archive}")
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('verifyApplicationJar')
}
```

The example above only checks artifact existence and size; it is not yet a smoke test that executes the application. A real smoke test needs to launch the artifact in a test environment and verify the required behavior.

## 13. CI Uses the Build Contract to Decide Merges and Releases

CI executes the same build steps defined in the repository. When a pull request is created, the pipeline can:

1. Check out the source.
2. Select the JDK/toolchain and build tool version.
3. Resolve dependencies.
4. Compile main and test sources.
5. Run unit tests, integration tests, and contract tests.
6. Run static analysis and quality checks.
7. Package the artifact.
8. Save reports and artifacts for review.

Flow:

```text
Pull request / commit
         |
         v
    CI build job
         |
         v
       Compile
         |
         v
     Automated tests
         |
         v
   Quality checks
         |
         v
      Package
         |
         v
   Build successful?
      /       \
    Yes        No
     |          |
     v          v
 Artifact    Fail job
 eligible    Save reports
 for next    Block merge/release
 stage
```

Example CI command for Gradle:

```bash
./gradlew clean check build
```

For Maven:

```bash
mvn clean verify
```

In Gradle, `build` already depends on the aggregating verification and assembly tasks; calling both `check build` may be redundant in the task graph, though it can make the pipeline's intent explicit. Choose one standard command consistent with the project's configuration.

Only when the job meets all conditions should the pipeline advance the artifact to the publish/deploy step. Never let test failures be ignored while still allowing releases to proceed normally.

## 14. Build Contracts for Libraries and Applications

The build contract can differ depending on the product type.

**Shared libraries** typically need:

- Unit tests for APIs and logic.
- Compatibility tests for public APIs if version support is required.
- Publication tests to confirm POM/module metadata and artifacts are correct.
- Consumer tests or sample projects to verify the library can be consumed externally.
- Checks for sources/Javadoc artifacts if the project publishes them.

**Applications** typically need:

- Unit tests and integration tests for business logic, databases, messaging, and HTTP.
- Contract tests for APIs with consumers/providers.
- Smoke tests for the packaged JAR/WAR or container image.
- Checks for required configurations and migrations.
- Startup/shutdown and health endpoint checks in a test environment.

Not every project needs every type of test. The build contract should select checks based on the product's risks and critical behaviors.

## 15. Testing Dependencies and the Build Environment

Some bugs lie not in business logic, but in the dependency graph or toolchain:

- A different dependency version is selected than expected.
- The runtime classpath is missing a library.
- An API is only available in a newer JDK.
- A published artifact is missing a classifier or metadata.
- Generated sources are not compiled.

The build contract can include dependency/toolchain checks:

- Declaring the Java toolchain and supported compiler/runtime versions.
- Using dependency locking to control selected versions.
- Using dependency verification when checksums/signatures need to be checked.
- Running consumer tests against artifacts published to a temporary repository.
- Reviewing the dependency tree in CI when updating important libraries.

These checks complement functional tests. A test passing on the project's own classpath does not necessarily prove a published artifact has the right metadata and dependencies.

## 16. Avoid Making the Build Contract Overly Heavy

If every end-to-end test, deep security scan, and long benchmark runs on every compile, developer feedback loops become slow. Conversely, if the standard build only compiles without running any tests, CI can miss critical regressions.

Checks can be divided into tiers:

| Tier | When It Runs | Typical Contents |
|---|---|---|
| Fast feedback | During development | Compilation, fast unit tests, basic formatting |
| Pull request gate | Before merge | Full unit tests, essential integration tests, static analysis |
| Release verification | Before publish/deploy | Full test suite, contract/smoke tests, security/license checks, artifact verification |
| Scheduled checks | On a schedule | Long-running tests, compatibility matrices, benchmarks, periodic dependency checks |

These tiers should be invoked through clearly named tasks/lifecycles or CI jobs. What matters is that users know which command is a quick check and which command represents the full contract before release.

## 17. Common Pitfalls When Integrating Tests into a Build

| Symptom | Common Cause | Resolution |
|---|---|---|
| `build` succeeds even though tests did not run | The test task is not wired into the lifecycle or was excluded from the graph | Check `check`, task dependencies, and CI commands |
| Tests run locally but not in CI | Test sources/configuration not discovered or framework engine missing | Check the test runtime classpath and test reports |
| Maven `package` does not run integration tests | Failsafe is bound to phases after `package` | Use `mvn verify` for contracts with integration tests |
| Tests fail but pipeline still publishes | Skip/ignore options are active or pipeline ignores exit codes | Remove skip flags and require quality gates to pass |
| Tests sometimes pass and sometimes fail | Flaky tests, shared state, races, or external services | Isolate data, control time/seeds, and fix the root cause |
| Test reports are missing when a job fails | CI only uploads artifacts on job success | Configure report upload even on failure |
| Unit tests are too slow | Tests perform heavy I/O or call real services | Separate integration tests and narrow unit test scope |
| Integration tests affect shared data | No dedicated schema/database or missing cleanup | Use ephemeral resources and manage lifecycles |
| Parallel test execution causes failures | Tests share files, ports, databases, or static state | Isolate resources or limit parallelism |
| High coverage yet bugs still occur | Assertions do not verify key behavior or edge cases are missing | Design tests around risks and requirements, not just coverage |
| Tests pass locally in IDE/classpath, but JAR fails | Tests do not verify packaged artifact/runtime classpath | Add post-packaging smoke tests or consumer tests |

## 18. Process for Designing a Project Build Contract

When establishing a build contract, you can follow this sequence:

1. **Identify critical behaviors:** list the business rules, APIs, and integrations to protect.
2. **Choose appropriate test layers:** unit for small logic, integration for interactions, contract for interfaces, and smoke for artifacts.
3. **Choose standard entry points:** Gradle `check`/`build` or Maven `verify` as required.
4. **Wire tasks into the right lifecycle:** mandatory tests and checks must be pulled into the corresponding graph/lifecycle.
5. **Define failure behavior:** test failures must fail the job; skipping must be a controlled exception.
6. **Manage the test environment:** data, services, ports, timezones, and credentials must have clear provisioning mechanisms.
7. **Save reports:** ensure test reports can be reviewed when CI fails.
8. **Set quality gates:** define conditions for merging, publishing, and deploying.
9. **Track flaky tests:** fix root causes and do not let retries mask persistent bugs.
10. **Verify artifacts:** add smoke/consumer tests when packaging or publication risks are significant.

## 19. Example of a Documented Build Contract

A Java library might publish a contract like this:

```text
Local development:
  ./gradlew test
  Run fast unit tests.

Pull request:
  ./gradlew clean check
  Compile, unit tests, integration tests, and static analysis.

Release candidate:
  ./gradlew clean build
  Produce JAR, sources/Javadoc if configured, run verification.

Publication:
  Publish only when CI verification succeeds.
  Verify POM/module metadata and artifacts in a staging repository.
```

A corresponding Maven project might specify:

```text
Local development:
  mvn test

Pull request / release verification:
  mvn clean verify

Publication:
  Deploy artifacts only after verify succeeds.
```

The exact commands depend on the plugins and tasks the project configures. What matters is that the contract is clearly written in contributor documentation or README and CI enforces those same rules.

## 20. Summary

Automated testing turns behavioral requirements into executable checks and helps detect regressions on every build. Unit, integration, contract, end-to-end, and smoke tests verify different scopes; they complement each other and should be chosen based on product risk.

In Gradle, tests and mandatory checks should be wired into `check`; `build` aggregates verification and assembly. In Maven, Surefire typically runs unit tests in the `test` phase, while Failsafe runs integration tests in `integration-test` and verifies results in `verify`. Therefore, CI commands must reach the phase or task that covers all checks the project commits to.

A reliable build contract must ensure test failures fail the build, reports are saved, test environments are reproducible, and artifacts are only released after quality gates pass. Green tests do not prove zero bugs, but they provide automated, repeatable evidence that critical behaviors have been verified within the defined scope.
