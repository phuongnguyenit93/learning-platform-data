# Adding Tests and Quality Gates with Explicit Failure Conditions

A reliable build must answer two questions: **does this change work properly, and what will cause the pipeline to reject it?** Testing provides evidence about software behavior. Quality gates turn agreed-upon criteria into pass/fail conditions so defects are caught before merging or releasing.

In Gradle, you should not merely add a single `test` task and consider that a quality gate. You need to organize tests by appropriate scope, wire verification steps into lifecycle tasks, set clear thresholds for coverage and static analysis, ensure tasks actually run, and make the build return a non-zero exit code when a mandatory condition is not met.

For example, a pipeline might require:

- Unit tests must pass.
- Integration tests must pass in a prepared test environment.
- Coverage of measured code must meet a minimum threshold.
- Static analysis has no errors violating policy.
- Formatting and source structure follow conventions.
- Mandatory tasks must not be silently skipped or have errors ignored.
- CI must retain reports so reviewers know which tests failed and why.

A quality gate is only useful when criteria can be checked automatically, results are deterministic, and failure messages are clear enough to fix.

## 1. Testing and Quality Gates Solve Two Different Problems

Testing is the activity of executing software against input scenarios and verifying outcomes. A quality gate is a set of conditions deciding whether a change is deemed acceptable.

Examples:

- A unit test verifies a sum function returns the right result.
- An integration test verifies a repository queries the right data through a test database.
- Coverage verification checks whether the ratio of executed lines meets a threshold.
- Checkstyle checks source code rules.
- Dependency/security scans check dependencies or artifacts against policy.

A passing test does not mean the code is high enough quality. Tests might not cover critical branches, might not check error cases, or might only confirm a method throws no exception. Conversely, high coverage does not prove assertions are meaningful or that tests verify the right behavior.

Quality gates need to combine multiple signals, each answering a specific question. Avoid using a single number like coverage to represent overall quality.

### 1.1. Overall Flow

~~~mermaid
flowchart TD
    A["Developer makes changes"] --> B["Compile and build artifacts"]
    B --> C["Unit tests"]
    C --> D["Integration tests"]
    D --> E["Coverage verification"]
    E --> F["Static analysis and formatting"]
    F --> G["Other quality checks"]
    G --> H{"All mandatory gates pass?"}
    H -->|Yes| I["check/build succeeds"]
    H -->|No| J["Build fails, returns non-zero exit code"]
    J --> K["Inspect reports and fix root cause"]
~~~

In Gradle, the `check` lifecycle task is the natural aggregation point for verification tasks. The Java plugin's `build` task depends on `check` and `assemble`, so the pipeline can invoke `check` or `build` depending on the goal.

## 2. Designing a Test Strategy Before Adding Tasks

Tests should be divided by scope and execution cost. Common names are unit, integration, contract, and end-to-end tests. Not every project needs all four layers, but you need to understand what each layer verifies.

| Test Type | Scope | External Dependencies | Relative Speed |
|---|---|---|---|
| Unit test | A class or small unit of logic | Usually none | Fast |
| Integration test | Multiple components collaborating | May need database, queue, or service | Medium |
| Contract test | Compatibility between provider and consumer | May use stub/contract broker | Medium |
| End-to-end test | User flows across the system | Usually needs full application and infrastructure | Slow |

### 2.1. Unit Tests

Unit tests focus on the behavior of a single unit of code. Dependencies can be replaced with fakes or mocks when the goal is to test the logic of the class under test.

Example:

~~~java
class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void appliesDiscountToEligibleOrder() {
        Money result = calculator.total(
            Money.of(100),
            Discount.percent(10)
        );

        assertEquals(Money.of(90), result);
    }
}
~~~

A good unit test needs:

- A name describing behavior.
- Clear data preparation.
- One main action performed.
- Verification of meaningful results or side effects.
- Independence from execution order with other tests.
- No reliance on real time, uncontrolled randomness, or network.

Do not simply invoke a method and let the test pass without assertions. A test that verifies nothing can create a false sense of security.

### 2.2. Integration Tests

Integration tests check how components collaborate, such as a service with a repository, an HTTP client with a mock server, or an application with a test database.

An integration test can check:

1. Creating test data.
2. Calling the real service or endpoint.
3. Confirming data is saved/read accurately.
4. Cleaning up state after the test or using an isolated database.

Use a dedicated test database/container or temporary schema per job. Avoid letting integration tests write into development or production databases. Tests must have clear setup/teardown and be repeatable.

### 2.3. Contract and End-to-End Tests

Contract tests confirm both sides conform to an API or message contract. They are useful when providers and consumers are developed or deployed independently.

End-to-end tests traverse multiple application layers, usually testing critical flows such as login, order creation, or simulated checkout. Because cost is high, select high-value flows and keep tests stable.

Do not turn the entire test suite into end-to-end tests. When an E2E test fails, many components can be the cause and investigation time is usually higher than for unit tests.

## 3. Setting Up JUnit 5 in Gradle

The Gradle Java plugin provides the `test` task, but an appropriate test framework must be configured. With JUnit Jupiter (JUnit 5), declare dependencies and tell Gradle to use the JUnit Platform.

Groovy DSL example in `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}

tasks.test {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'skipped', 'failed'
        exceptionFormat 'full'
        showStandardStreams = false
    }

    ignoreFailures = false
}
~~~

The version in the example is an illustrative milestone; choose a JUnit version compatible with the project's Java baseline and dependency policy. Using a BOM keeps JUnit Jupiter modules at consistent versions.

With Kotlin DSL, the equivalent configuration is:

~~~kotlin
plugins {
    java
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()

    testLogging {
        events("passed", "skipped", "failed")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }

    ignoreFailures = false
}
~~~

### 3.1. Default Test Source Set

The Java plugin uses a standard structure:

~~~text
src/
├── main/
│   ├── java/
│   └── resources/
└── test/
    ├── java/
    └── resources/
~~~

- `src/main/java`: production sources.
- `src/main/resources`: production resources.
- `src/test/java`: unit tests.
- `src/test/resources`: fixtures/resources for unit tests.

Gradle compiles test sources and runs tests via the `test` task. The test runtime classpath includes production outputs and test-specific dependencies.

Placing tests in the right source set helps Gradle and the IDE clearly understand classpaths while avoiding putting test-only dependencies into production artifacts.

### 3.2. Assertions Must Express Requirements

Example checking an exception:

~~~java
@Test
void rejectsNegativeQuantity() {
    assertThrows(
        IllegalArgumentException.class,
        () -> order.addItem(product, -1)
    );
}
~~~

Example checking multiple conditions:

~~~java
@Test
void createsOrderWithExpectedStatusAndTotal() {
    Order order = service.create(sampleRequest);

    assertAll(
        () -> assertEquals(OrderStatus.PENDING, order.status()),
        () -> assertEquals(Money.of(120), order.total()),
        () -> assertNotNull(order.id())
    );
}
~~~

Assertions should check important business outcomes. Avoid asserting implementation details that are not part of the contract, as harmless internal changes can cause tests to fail.

### 3.3. Organizing Tests with Tags

JUnit 5 allows attaching tags to select test groups:

~~~java
@Tag("integration")
class OrderRepositoryIT {
    // integration tests
}
~~~

Test tasks can be configured to run or exclude tags. When separating unit and integration tests, ensure tags/filters do not accidentally prevent a test group from running in CI.

## 4. Configuring Failure Conditions of the Test Task

The Gradle `Test` task has properties controlling error handling and test filtering. These properties must be clearly understood because misconfiguration can make a pipeline pass even when a check ought to fail.

### 4.1. Do Not Ignore Test Failures

`ignoreFailures` defaults to `false`. When `false`, test failures cause the `test` task to fail and Gradle returns a non-zero exit code.

~~~groovy
tasks.withType(Test).configureEach {
    ignoreFailures = false
}
~~~

If `ignoreFailures = true` is set, Gradle records task errors but does not fail the build because of those errors. Only use this when there is a separate reporting process and policy permits it. For mandatory quality gates, keep `false`.

Do not catch exceptions inside a test and merely log errors. If a test detects incorrect behavior, an assertion must fail or an exception must escape so the test engine marks the test as failed.

### 4.2. Stopping Early on Test Failure

`failFast` allows stopping execution of remaining tests after the first test failure:

~~~groovy
tasks.test {
    failFast = true
}
~~~

This can shorten feedback time when a foundational error causes many other tests to fail. However, if the goal is to collect multiple independent failures in a single run, leave `failFast = false` so the test suite continues.

Whether `failFast` is enabled or disabled, the task must still fail if any test fails. It changes how tests execute, not turning failures into passes.

### 4.3. Test Filters Must Detect Invalid Selectors

When running a specific test, you can use:

~~~bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
~~~

Or in the build script:

~~~groovy
tasks.test {
    filter {
        includeTestsMatching 'com.example.orders.*'
        failOnNoMatchingTests = true
    }
}
~~~

`failOnNoMatchingTests` fails the build when a filter is selected yet no tests match. This prevents typos in test names from causing test commands to run without checking anything.

Depending on Gradle version and how filters are configured, verify this property is supported. It does not replace a policy checking for an empty test suite when no filter is active.

### 4.4. Do Not Confuse "0 tests" with "all tests passed"

A test task might find zero tests due to a wrong source set, missing engine, wrong filter, or excluded tests. A task with no discovered tests might not generate a regular test failure.

For mandatory suites, ensure tests are discovered. You can inspect XML test reports in CI or add a step verifying test counts per project convention. `failOnNoMatchingTests` is useful for unmatched filters, though it does not set a test count threshold for unfiltered runs.

### 4.5. Timeouts and Non-Terminating Tests

Hanging tests can cause CI to occupy workers for a long time or get killed by the runner. Task-level timeouts can be used:

~~~groovy
tasks.withType(Test).configureEach {
    timeout = java.time.Duration.ofMinutes(15)
}
~~~

Timeouts should be based on test suite characteristics and the CI environment. Too short a timeout creates false failures; too long a timeout slows feedback. For tests waiting on external services, prefer specific HTTP/database client timeouts and bounded polling rather than waiting indefinitely.

## 5. Separating Integration Tests from Unit Tests

When a project needs integration tests, a separate source set and task can be created. As a result, developers can run fast unit tests during development while CI runs both layers per policy.

Groovy DSL example:

~~~groovy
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

    useJUnitPlatform()
    shouldRunAfter tasks.test
    ignoreFailures = false
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

This is a common way to organize source sets. For new projects or supported Gradle versions, the JVM Test Suites DSL can be considered to describe test suites using a more modern model. Choose one approach consistently and verify source set dependency configurations.

Corresponding directory structure:

~~~text
src/
├── main/
├── test/
└── integrationTest/
    ├── java/
    └── resources/
~~~

### 5.1. Ensuring Integration Tests Have Separate Dependencies

Integration tests may need database drivers, Testcontainers, HTTP mock servers, or fixtures. Place dependencies in `integrationTestImplementation`/`integrationTestRuntimeOnly` rather than putting everything into production dependencies.

If integration tests share testing libraries with unit tests, they can extend configurations as shown in the example. For test engines, ensure the runtime configuration includes the corresponding engine.

### 5.2. Attaching Integration Tests to the check Lifecycle

A custom task will not run automatically just by being declared. If the quality gate requires integration tests to always run when calling `check`, wire the task to `check` using `dependsOn`.

`shouldRunAfter` only orders execution when both tasks are already in the task graph. It does not put a task into the graph by itself. `dependsOn` is the relationship that guarantees `integrationTest` is invoked alongside `check`.

This is an important distinction: creating a task successfully does not mean the pipeline executed that task.

### 5.3. Environment Conditions for Integration Tests

If integration tests need services, CI must provision services before running the task. Containers, CI service containers, or isolated test fixtures can be used.

If the environment is unprepared, tests should fail with a clear message such as "database test endpoint is unavailable", rather than silently skipping. If there is a valid reason not to run integration tests in a specific job, policy must clearly state which jobs are exempt and which are required to run.

## 6. Using Lifecycle Tasks as Quality Gates

The Java plugin creates core lifecycle tasks:

- `assemble`: creates artifacts.
- `check`: runs verification tasks.
- `build`: combines `assemble` and `check`.

Therefore, CI often calls:

~~~bash
./gradlew clean check
~~~

or:

~~~bash
./gradlew clean build
~~~

`check` fits when the pipeline only needs quality verification. `build` fits when both verification and artifacts are needed. If the pipeline has separate integration tests or coverage verification, wire them into `check` or call them directly in the command.

### 6.1. Checking Whether Tasks Are Wired into the Graph

You can inspect the task graph or logs:

~~~bash
./gradlew check --dry-run
~~~

`--dry-run` displays the tasks that will execute without running actions. Use it to confirm custom tasks like `integrationTest` or `jacocoTestCoverageVerification` have been included in the lifecycle.

If a task does not appear, inspect `dependsOn`, plugins, and task conditions. Do not just look at the build script file and assume the task was run.

### 6.2. Task Dependencies vs. Task Ordering

Three easily confused concepts:

| Configuration | Effect |
|---|---|
| `dependsOn` | Brings the dependency task into the task graph and runs it before the dependent task |
| `mustRunAfter` | Requires ordering if both tasks are already in the graph |
| `shouldRunAfter` | Suggests ordering if both tasks are already in the graph; can be ignored to resolve constraints |

Mandatory quality gates need appropriate dependency relationships. Using ordering rules alone will not guarantee the gate runs.

### 6.3. A Skipped Task Is Not Necessarily a Pass

Tasks can be skipped due to `onlyIf`, `enabled = false`, missing sources, or environment conditions. Some skips are valid; others indicate missing pipeline checks.

If a gate is mandatory, examine why the task was skipped and determine whether the exemption condition is allowed by policy. Do not use `onlyIf` to dodge a test or lint failure.

## 7. Setting Coverage Thresholds with JaCoCo

Coverage indicates how much code was executed when running tests. JaCoCo can generate reports and enforce coverage thresholds.

Apply the plugin:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}

jacoco {
    toolVersion = '0.8.12'
}
~~~

The JaCoCo version in the example is illustrative. Choose a version supporting the class-file version of the JDK used to compile and the project's Gradle runtime.

Configure reporting:

~~~groovy
tasks.test {
    finalizedBy tasks.jacocoTestReport
}

tasks.jacocoTestReport {
    dependsOn tasks.test

    reports {
        xml.required = true
        html.required = true
    }
}
~~~

HTML reports help developers see uncovered classes/methods/lines. XML reports fit CI or external analysis tools.

### 7.1. Defining Failure Thresholds

The `jacocoTestCoverageVerification` task can fail if coverage falls below a limit:

~~~groovy
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}
~~~

In the example, line coverage must reach at least 80%. If lower, the task fails and the build exits with a non-zero code when the task is in the graph.

Thresholds should be chosen based on the project's actual baseline and risk. Setting very high thresholds on legacy code can create pressure to write superficial tests; setting too low may fail to protect critical areas.

### 7.2. Wiring Coverage Verification into check

The JaCoCo plugin creates the verification task, but you should not assume it automatically joins the `check` lifecycle. Wire it explicitly:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.named('test')
}
~~~

As a result, invoking `check` runs tests, computes coverage, and checks thresholds. Without this dependency, the pipeline might run `check` without executing the coverage gate.

### 7.3. Choosing Appropriate Counters

JaCoCo supports counters such as:

- `INSTRUCTION`: bytecode instructions.
- `LINE`: source lines.
- `BRANCH`: conditional branches.
- `COMPLEXITY`: complexity.
- `METHOD`: methods.
- `CLASS`: classes.

Example requiring branch coverage:

~~~groovy
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.70
            }
        }
    }
}
~~~

80% line coverage does not mean 80% of logical branches were tested. For code with many conditionals, branch coverage can provide a different signal.

### 7.4. Intentionally Excluding Code from Coverage

Some auto-generated classes, simple DTOs, or configurations outside coverage scope can be excluded from reports. Exclusions must be agreed upon and applied consistently between reporting and verification.

Do not exclude hard-to-test classes merely to make percentages look nicer. Distinguish code not needing direct testing from critical code currently lacking tests.

### 7.5. Coverage Does Not Replace Assertions and Reviews

Coverage only records that code was executed. A test can pass through a line of code without asserting the right outcome. Therefore:

- Read assertions and test data.
- Add edge cases and error cases.
- Prioritize risky branches.
- Combine tests with code reviews, static analysis, and design checks.

Coverage is a quantitative gate, not a complete quality certification.

## 8. Static Analysis and Source Code Rules

Static analysis inspects sources without running the entire application. It can detect style violations, potential bugs, complex code, dangerous APIs, or disallowed patterns.

Gradle has plugins like Checkstyle and PMD. SpotBugs or specialized tools can be added as needed.

### 8.1. Checkstyle

Checkstyle checks Java formatting and style rules. Example:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

checkstyle {
    toolVersion = '10.12.4'
    configFile = file('config/checkstyle/checkstyle.xml')
}

tasks.withType(Checkstyle).configureEach {
    ignoreFailures = false
}
~~~

The Gradle Checkstyle plugin creates tasks for source sets and integrates verification tasks into the `check` lifecycle. If custom source sets exist, check whether corresponding tasks are configured and executed.

`ignoreFailures = false` ensures violations count as task failures. Ruleset configurations must be committed with the project so local builds and CI use the same rules.

### 8.2. PMD

PMD checks patterns that may indicate bugs or hard-to-maintain code:

~~~groovy
plugins {
    id 'pmd'
}

pmd {
    toolVersion = '6.55.0'
    consoleOutput = true
}

tasks.withType(Pmd).configureEach {
    ignoreFailures = false
}
~~~

Illustrative versions should be chosen based on the project's JDK, Gradle, and rulesets. Across PMD versions, support for newer Java language levels may differ. Check compatibility before upgrading the compiler target.

### 8.3. Formatting Is a Separate Gate

Formatting tools like Spotless can check whether code matches formatting rules. Typically there are two operations:

- Check: determines whether files violate formatting; fails if so.
- Apply: automatically fixes formatting.

CI should run check. Developers can run apply before committing. Do not let CI automatically rewrite files in the checkout and return pass without bringing those changes back to the pull request.

### 8.4. Static Analysis Needs Clear Policy

A ruleset can produce too many warnings and cause developers to ignore reports. Categorize them:

- Severe errors: fail immediately.
- Risky warnings: fail per threshold or policy.
- Style preferences: can use auto-formatting.
- Legacy findings: manage a baseline and gradually reduce on a schedule.

If legacy warnings are allowed, set a condition forbidding new violations or track them with issues. Do not set `ignoreFailures = true` on every task and still call that pipeline a quality gate.

## 9. Organizing Multiple Quality Gates in One Build

A project can have multiple verification tasks. The goal is for a single standard command to run all mandatory gates.

Example:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

If the Checkstyle plugin already attaches its tasks to `check`, do not add duplicate dependencies. If there are custom tasks or external plugins that do not auto-wire into the lifecycle, add explicit dependencies.

You can inspect the graph before running:

~~~bash
./gradlew check --dry-run
~~~

A common CI command:

~~~bash
./gradlew clean check --stacktrace
~~~

If artifacts are needed:

~~~bash
./gradlew clean build --stacktrace
~~~

### 9.1. Splitting Gates by Pipeline Stage

Not every check needs to run at every step. A common organization:

| Stage | Gate | Goal |
|---|---|---|
| Pull request | Compile, unit tests, formatting, static analysis | Fast feedback |
| Main branch | Integration tests, coverage, dependency checks | Deeper verification |
| Release | Full test suite, artifact verification, security/license policy | Release readiness |

Exemption conditions must be explicit. If integration tests run only on the main branch, pull requests still need suitable tests so untested code is not merged. This rule must be reflected in the pipeline configuration.

### 9.2. Do Not Leave Mandatory Tasks Manual-Only

If documentation states integration tests must run, yet CI only invokes `assemble`, that gate does not protect the branch. Attach the task to `check` or invoke it directly in the pipeline.

Similarly, if coverage verification is mandatory, the verification task must be wired into the lifecycle task CI invokes. The existence of a coverage report does not prove the threshold was checked.

## 10. Failure Semantics: What Conditions Fail the Build?

A quality gate should have concrete and easily interpretable pass/fail conditions.

| Gate | Pass Condition | Fail Condition |
|---|---|---|
| Compile | Sources compile successfully | Compiler error |
| Unit tests | All executed tests pass | Assertion/error/exception or timeout |
| Integration tests | Interactions with test services match expectations | Service unavailable, assertion failure, or timeout |
| Test filter | Tests match selector | No matching tests when policy requires |
| Coverage | Coverage meets threshold | Ratio below threshold |
| Checkstyle/PMD | Within policy limits | Ruleset violations |
| Formatting | Files properly formatted | `spotlessCheck` or formatter check fails |
| Dependency policy | Dependencies meet policy | Version/license/vulnerability exceeds threshold |
| Artifact verification | Artifact is valid | Metadata, signature, or structure fails |

Conditions must be codified in build scripts or pipelines, not merely written in documentation guides.

### 10.1. Avoiding Error-Suppressing Configurations

The following configurations can weaken gate strictness:

- `ignoreFailures = true`.
- `enabled = false`.
- `onlyIf` always returning false due to missing environment variables.
- Excluding entire important packages/tests.
- Unmatched test filters without failing.
- Verification tasks not wired into lifecycle.
- CI scripts using `|| true` after build commands.
- Shell scripts without error handling enabled that accidentally return the exit code of a different final command.

Treat every skip condition as a policy question: is the task permitted to be skipped in this job, and does the pipeline verify that?

### 10.2. Do Not Swallow Exit Codes in CI

Gradle returns a non-zero exit code when a build fails. CI runners rely on that exit code to mark the job failed.

Shell example:

~~~bash
set -e
./gradlew clean check --stacktrace
~~~

If invoking Gradle inside a script and then logging, ensure the script still returns Gradle's exit code. Do not use `|| true` to make the pipeline green after a quality gate error.

In PowerShell, check `$LASTEXITCODE` after calling native programs if the script continues running other commands. Do not rely on `$?` after another PowerShell command to determine Gradle's exit code.

### 10.3. --continue to Collect Multiple Failures

You can use:

~~~bash
./gradlew check --continue
~~~

`--continue` tells Gradle to keep running remaining independent tasks after a task fails. The build still ultimately fails if there is any task failure. Tasks depending on a failed task cannot run as if their prerequisites succeeded.

This option is useful when wanting to collect multiple reports in a single CI run. It is not a way to bypass quality gates.

### 10.4. Distinguishing FAILED, SKIPPED, and UP-TO-DATE

In Gradle output:

- `FAILED`: task failed.
- `SKIPPED`: task did not execute due to conditions or having nothing to do per skip state.
- `UP-TO-DATE`: current task outputs match execution history so re-running is unnecessary.
- `FROM-CACHE`: outputs restored from the build cache.
- `NO-SOURCE`: task has no matching source inputs.

An `UP-TO-DATE` gate can still be valid if Gradle determined inputs/outputs are unchanged. A `SKIPPED` gate must be understood according to policy. Do not treat every task lacking the word FAILED as having performed full verification.

## 11. Test Reports and How to Investigate When a Gate Fails

When a test task fails, reports must show test names, exceptions, stack traces, and assertion results.

The Gradle Java plugin normally generates reports:

~~~text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        └── TEST-*.xml
~~~

HTML reports fit human reading by developers. XML reports fit CI parsing and integration with test reporting systems.

For integration tests, reports reside in the directory matching the task name, such as `build/reports/tests/integrationTest`.

### 11.1. Reading Failures by Root Cause

When a test fails:

1. Identify the test class and test method.
2. Read the assertion message.
3. Inspect expected vs. actual values.
4. Read the stack trace down to the first line of project code.
5. Inspect fixtures and external services.
6. Run the individual test to reproduce.
7. Re-run the suite after fixing to detect regressions.

Do not stop at the summary "1 test failed". Detailed reports usually reveal input data, exceptions, and failure locations.

### 11.2. Running Individual Tests to Investigate

Example:

~~~bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
~~~

A single method can be run using selectors supported by Gradle/JUnit:

~~~bash
./gradlew test --tests "com.example.orders.OrderServiceTest.rejectsInvalidOrder"
~~~

When investigating, keep the Java/toolchain and environment close to CI. Running only via an IDE runner may fail to reproduce the difference being sought.

### 11.3. Retaining Reports Even When Jobs Fail

CI should be configured to upload test reports as artifacts in a post-build step, with a condition to always execute even if the build step fails. Exact syntax depends on the CI platform.

Retaining HTML/XML reports lets reviewers inspect failures after the job finishes. If reports are only saved when the build passes, the most useful diagnostic information disappears right when investigation is needed.

## 12. Making Tests Stable and Valuable

A good quality gate reflects product defects, not false failures caused by tests depending on time, order, or environment.

### 12.1. Do Not Depend on Test Ordering

Each test should prepare its own data and clean up its state. Do not let test A create a record that test B relies on, because CI may run tests in parallel or in a different order than the IDE.

### 12.2. Controlling Time and Randomness

Use an injectable `Clock` instead of calling system time directly in logic under test. Seed randomness explicitly if test outcomes depend on random values. For time-based tests, use a fixed clock or bounded time windows.

### 12.3. Do Not Use Production Services

Integration tests must use dedicated test environments. Data should be isolated per job/test run, avoiding deleting or modifying real data.

### 12.4. Managing Flaky Tests

Flaky tests sometimes pass and sometimes fail given the same code and inputs. Causes are usually race conditions, arbitrary sleeps, unstable external services, shared state, or resource contention.

Do not merely add infinite retries or mark tests ignored. Record frequency, identify reproduction conditions, fix the root cause, and only use bounded retries as a tracked temporary measure.

### 12.5. Controlled Parallel Execution

Gradle can fork multiple test workers. If tests share a database/schema/file or fixed port, parallel execution can create conflicts.

Workers can be capped in the task:

~~~groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 2
}
~~~

Appropriate values depend on CPU, memory, and how tests isolate state. Reducing parallelism can help diagnose issues but is no substitute for fixing tests that rely on shared state.

## 13. Combined build.gradle Example

The example below brings unit tests, integration tests, JaCoCo, and Checkstyle together into the `check` quality gate. This is an illustrative configuration for Groovy DSL; plugin versions, test dependencies, and source sets must be adjusted per project.

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'checkstyle'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
    ignoreFailures = false

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat 'full'
    }
}

tasks.test {
    failFast = false
    finalizedBy tasks.jacocoTestReport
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
    group = 'verification'
    description = 'Runs integration tests.'
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    shouldRunAfter tasks.test
    ignoreFailures = false
}

jacoco {
    toolVersion = '0.8.12'
}

tasks.jacocoTestReport {
    dependsOn tasks.test
    reports {
        xml.required = true
        html.required = true
    }
}

tasks.jacocoTestCoverageVerification {
    dependsOn tasks.test
    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}

checkstyle {
    toolVersion = '10.12.4'
    configFile = file('config/checkstyle/checkstyle.xml')
}

tasks.withType(Checkstyle).configureEach {
    ignoreFailures = false
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

In this example:

- `test` runs JUnit Platform and does not ignore test failures.
- `integrationTest` has its own source set and classpath.
- `jacocoTestReport` generates HTML/XML reports.
- `jacocoTestCoverageVerification` fails if line coverage is below 80%.
- The Checkstyle task does not ignore violations.
- `check` invokes integration tests and coverage verification alongside verification tasks that plugins have already wired into the lifecycle.

When applying to an actual project, verify the task graph using `./gradlew check --dry-run`. If custom tasks have environment conditions, confirm the CI job provisions those conditions and tasks are not skipped unintentionally.

## 14. Quality Gates in CI

CI should execute the same standard command developers can run locally. For a Gradle Java project, one option is:

~~~bash
./gradlew clean check --stacktrace
~~~

If artifacts are needed:

~~~bash
./gradlew clean build --stacktrace
~~~

CI must fail when the command returns a non-zero exit code. Avoid pipeline steps continuing and overwriting a failed status with a final succeeding command.

### 14.1. Distinguishing Required Checks and Advisory Checks

Not every tool needs to block merges right away. You can separate:

- Required gate: compile, unit tests, critical security rules, agreed coverage thresholds.
- Advisory: metrics or reports being monitored to establish a baseline.
- Migration gate: allows legacy violations while forbidding adding new violations.

If a check is merely advisory, display its status clearly and do not call it a required quality gate. When promoting from advisory to required, announce the policy and address the baseline beforehand.

### 14.2. Protecting Branches with Required Status Checks

A passing CI configuration does not prevent merging if the repository does not require that status check. Branch protection/rulesets must mark the quality gate job as required per team policy.

Ensure jobs run on the exact pull request commit, not just on the default branch. If there are multiple workflows, choose checks representing all mandatory gates.

### 14.3. Separating Reports from Pass/Fail Decisions

Reports help understand outcomes; gates decide pass/fail. A report may be generated successfully even if coverage is below threshold, yet the verification task must still fail.

Conversely, a report not being generated because a test task failed does not mean CI should ignore the test failure. Upload whatever reports exist and preserve the build's exit code.

## 15. Avoiding Misleading Quality Gates

### 15.1. Do Not Set Arbitrary Coverage Thresholds

If the current baseline is 45%, jumping immediately to 90% can push the team to write tests just to boost numbers rather than checking risky behavior. Start from the baseline, then raise thresholds on a planned schedule.

For new code, higher thresholds or test requirements for critical modules can be applied. If tools support diff coverage, that can focus on changed code; full suites are still needed for regression.

### 15.2. Do Not Remove Tests Just Because They Fail

A failing test may indicate a genuine regression. If a test is no longer accurate due to changed requirements, update the test alongside the implementation and document why. Do not delete tests or mark them ignored just to make the pipeline pass.

### 15.3. Do Not Use onlyIf to Hide Missing Services

If integration tests require a database yet CI does not provide one, a skipped task can create a falsely green pipeline. Provision the service or let the task fail clearly when mandatory conditions are missing.

If there is a lint-only job not needing integration tests, use a separate task and a job name reflecting its scope; do not call it full verification.

### 15.4. Do Not Leave Warnings Unbounded

If static analysis generates thousands of warnings, developers struggle to spot new issues. Legacy warnings can be baselined, but a policy against increasing them or a tech-debt reduction plan is needed. Quality gates need thresholds and owners.

### 15.5. Do Not Let Pipelines Succeed When Tasks Are Not Invoked

A task defined yet absent from the graph checks nothing. Use `check --dry-run`, read CI commands, and inspect logs to confirm mandatory gates executed.

## 16. Quality Gate Design Checklist

Before putting a gate into CI, determine:

- [ ] What scope is each test suite verifying?
- [ ] Do unit tests run via the Gradle `test` task?
- [ ] Do integration tests have a separate task/source set when needed?
- [ ] Are integration test services provisioned in CI?
- [ ] Do test failures fail the task?
- [ ] Do any test filters need `failOnNoMatchingTests`?
- [ ] Is there a policy detecting empty test suites?
- [ ] Are timeouts and parallelism appropriate?
- [ ] Are coverage reports generated and retained?
- [ ] Does coverage verification have explicit thresholds?
- [ ] Is coverage verification wired into `check`?
- [ ] Are static analysis rulesets/versions managed?
- [ ] Is `ignoreFailures` enabled on any mandatory task?
- [ ] Are custom tasks wired into the lifecycle?
- [ ] Are mandatory tasks skipped by `onlyIf` or `enabled`?
- [ ] Does CI preserve Gradle's failure exit code?
- [ ] Are test reports uploaded even when jobs fail?
- [ ] Does branch protection require the right CI status checks?
- [ ] Do developers have a local command equivalent to CI?
- [ ] Are gates stable, reproducible, and equipped with clear actionable messages?

## Conclusion

Adding testing and quality gates in Gradle requires more than creating a `test` task. Design a test strategy by scope, configure frameworks and clear assertions, separate integration tests when needed, and aggregate all mandatory verification tasks via the `check` lifecycle.

Set explicit failure conditions: test failures must fail the task, coverage below threshold must fail verification, static analysis must follow policy, and CI must preserve Gradle's exit code. Inspect the task graph to be certain gates actually run, retain test reports even when pipelines fail, and require corresponding status checks before merging. When pass/fail criteria are explicitly codified and locally reproducible, quality gates become a trustworthy part of the development workflow.
