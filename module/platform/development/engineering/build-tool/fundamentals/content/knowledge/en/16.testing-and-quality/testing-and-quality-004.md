# Test Discovery, Selection, and Result Reporting Mechanisms

In a Java project, a build tool does more than compile source code. It also has to identify which classes are test classes, locate the test cases provided by the framework, decide which tests need to run, and record the results so developers or CI systems can read them.

These three mechanisms are closely related, yet each solves a different problem:

- **Discovery:** finding test classes and methods that the framework can execute.
- **Selection/filtering:** narrowing the discovered test set by class name, method name, tag, group, or configuration condition.
- **Reporting:** recording which tests ran, passed, failed, or were skipped, along with error details.

```text
Test source code
       |
       v
Compile test classes
       |
       v
Discover tests via framework/engine
       |
       v
Apply filters and test selection
       |
       v
Execute tests
       |
       +--------------------+
       |                    |
       v                    v
Per-test results      Logs / exceptions
       |                    |
       +---------+----------+
                 |
                 v
           Test reports
          HTML / XML / log
```

If a test does not appear in the report, the cause may lie in compilation, discovery, selection, or framework configuration. If a test appears with a skipped status, that is a different situation from a test that was not discovered. Distinguishing these steps accurately helps locate the cause faster.

## 1. How Does a Test Go from Source Code to Report?

Suppose a project has a test class:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, 2 + 3);
    }
}
```

The build tool and test framework collaborate to process this class across several stages:

1. The compiler compiles `CalculatorTest.java` into `CalculatorTest.class` inside the test source set's output directory.
2. The `Test` task or Maven Surefire initializes the appropriate test runner.
3. The framework/engine recognizes the `@Test` annotation and creates a corresponding test descriptor.
4. Build tool or framework filters decide which tests are included in the current run.
5. The test runner executes each test and collects results and exceptions.
6. The build tool writes reports, logs, and the task/lifecycle status.

A test can only run if every required component is present. For example, a class can compile successfully yet go undiscovered if the test engine is missing from the test runtime classpath or the build tool has not been configured to use that engine.

### Distinguishing Statuses

| Status | Meaning |
|---|---|
| Passed | The test executed and all assertions succeeded. |
| Failed | The test executed, but an assertion or operation in the test caused an error. |
| Skipped | The test was recognized by the framework but not executed, for example due to a condition or skip annotation. |
| Aborted | The framework terminated the test early via an abort/assumption mechanism; presentation varies by framework and report. |
| Filtered out | The test was not selected by the current run's filter. It is usually not counted as an executed test. |
| Not discovered | The framework did not recognize that test during the current scan. |
| Not compiled | No corresponding updated test class exists in the output due to a compilation error or the source set not being compiled. |

Reports do not always use these exact labels. For instance, some frameworks display skipped or aborted tests in their own way. Read both the logs and the test runner's reports.

## 2. Conditions for a Test to Be Discovered

Test discovery is not simply finding every class whose name ends with `Test`. The build tool must know which framework is being used and how that framework defines a test case.

Common conditions include:

- The test file resides in the test source set/directory being processed by the build tool.
- The file compiles successfully and the class output is present.
- The test framework API and corresponding engine/provider are on the test runtime classpath.
- Classes, methods, and constructors meet the framework's rules.
- The test task is not disabled or skipped by build configuration.
- No filter excludes the test from the current run.

### JUnit 5 and JUnit Platform

JUnit 5 uses the JUnit Platform as the foundation for running tests. The primary modules commonly referenced are:

- **JUnit Jupiter:** the API and programming model for writing JUnit 5 tests.
- **JUnit Platform:** the test engine foundation and launcher.
- **JUnit Vintage:** a compatibility engine for running certain JUnit 3/4 tests on the JUnit Platform.

A JUnit Jupiter test typically uses `org.junit.jupiter.api.Test`. If only the API is present without a suitable engine, the test can compile but will not execute as expected.

Gradle dependency example:

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.test {
    useJUnitPlatform()
}
```

The JUnit BOM keeps JUnit modules on the same version line. `useJUnitPlatform()` configures Gradle `Test` tasks to run through the JUnit Platform. With newer Gradle versions, explicitly declaring the launcher in test runtime dependencies keeps the test execution platform setup clear.

Maven example:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
```

For Maven to run JUnit 5, a Maven Surefire version that supports the JUnit Platform is required. In real projects, declare the plugin version explicitly instead of relying on an old default Maven version.

### JUnit 4

JUnit 4 uses the `org.junit.Test` annotation. Example:

```java
import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class LegacyCalculatorTest {
    @Test
    public void addsTwoNumbers() {
        assertEquals(5, 2 + 3);
    }
}
```

If a project uses JUnit 4, ensure the corresponding dependency and test runner are present. If the project uses the JUnit Platform to run JUnit 4 tests, the JUnit Vintage Engine must be added. Do not assume a JUnit 5 configuration automatically runs all legacy JUnit 4 tests.

### TestNG

TestNG has the `org.testng.annotations.Test` annotation and its own group mechanism. Example:

```java
import org.testng.annotations.Test;

public class AccountTest {
    @Test(groups = {"fast"})
    public void validatesAccount() {
        // Test logic
    }
}
```

The build tool must be configured to use the TestNG provider/engine and have the TestNG dependency on the test runtime classpath. TestNG's `groups` options differ from JUnit Jupiter tags, even though they serve a similar filtering purpose.

## 3. Test Discovery in Gradle

The Gradle Java plugin creates the `test` source set with default directories `src/test/java` and `src/test/resources`. Test sources are compiled separately from application source code.

Common layout:

```text
src/
├── main/
│   ├── java/
│   └── resources/
└── test/
    ├── java/
    └── resources/
```

Compiled test classes typically reside in `build/classes/java/test/`. Test resources are processed into `build/resources/test/`.

The `test` task is of type `Test` and uses the configured test framework. With JUnit Platform, the typical configuration is:

```groovy
tasks.test {
    useJUnitPlatform()
}
```

If the right framework is not configured, test classes may exist in the output directory while the runner does not recognize the annotations or cannot find the engine.

### Separate Source Sets and Test Tasks

Beyond the `test` source set, a project can create other source sets such as `integrationTest`, `functionalTest`, or `acceptanceTest`. Each source set can have its own compilation and test tasks.

For example, a project can create an `integrationTest` task backed by a custom source set. Reports and results will then typically reside in directories named after that task, such as `build/reports/tests/integrationTest/` and `build/test-results/integrationTest/`.

Do not assume every test is executed by the `test` task. Inspect the task graph and source sets to see which task runs which group of tests.

## 4. Selecting Tests in Gradle by Class and Method Name

Gradle supports filtering tests with the `--tests` option. Examples:

Run all tests in a class:

```shell
./gradlew test --tests 'com.example.CalculatorTest'
```

Run a specific method:

```shell
./gradlew test --tests 'com.example.CalculatorTest.addsTwoNumbers'
```

Run classes matching a pattern:

```shell
./gradlew test --tests '*RepositoryTest'
```

Multiple patterns can be specified:

```shell
./gradlew test \
  --tests 'com.example.service.*Test' \
  --tests 'com.example.repository.UserRepositoryTest'
```

On Windows PowerShell:

```powershell
.\gradlew.bat test --tests 'com.example.CalculatorTest'
```

`--tests` filters tests by class name or test name recognized by Gradle. Wildcards can be helpful when running a group of classes. A method name may differ from how it appears in reports if the framework renders parameterized test names or custom display names.

### Filtering in the Build Script

You can define permanent filters in the task configuration:

```groovy
tasks.test {
    filter {
        includeTestsMatching 'com.example.unit.*'
        excludeTestsMatching 'com.example.unit.slow.*'
    }
}
```

These patterns apply to that test task. If there are multiple test tasks, configuring one task does not automatically apply to others. Place the configuration in a convention plugin or shared configuration if multiple tasks need the same policy.

When you need to run all tests, check filters in the build script and arguments passed from CI. An old filter can prevent a new test from being selected even though it compiled and was discovered.

## 5. Selecting Tests by Tag in JUnit 5

JUnit Jupiter lets you attach tags to test methods or test classes:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class PaymentServiceTest {
    @Test
    @Tag("fast")
    void calculatesFee() {
        // Test logic
    }

    @Test
    @Tag("integration")
    void savesPaymentToDatabase() {
        // Test logic
    }
}
```

Tags describe test groups by purpose, such as `fast`, `integration`, `slow`, `database`, or `smoke`. A test can carry multiple tags.

Gradle configures tags through the JUnit Platform:

```groovy
tasks.test {
    useJUnitPlatform {
        includeTags 'fast'
        excludeTags 'slow'
    }
}
```

With this configuration, the task selects only tests with an included tag that are not excluded by an excluded tag. If neither include nor exclude tags are declared, the JUnit Platform runs according to engine defaults and any other filters.

Do not confuse tag filters with `--tests`: `--tests` filters by test/class names recognized by Gradle; `includeTags` and `excludeTags` filter by JUnit Platform metadata.

### Selecting Tests by Tag in Different Environments

A project can define separate tasks:

```groovy
tasks.register('fastTest', Test) {
    group = 'verification'
    description = 'Runs tests tagged as fast.'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'fast'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Runs tests tagged as integration.'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }
}
```

This example shares a source set to demonstrate tag selection. For large projects, integration tests usually have a separate source set, runtime classpath, and dependencies to avoid pulling integration testing libraries into unit tests.

Run separately:

```shell
./gradlew fastTest
./gradlew integrationTest
```

Separate tasks let CI run fast unit tests on every change and run integration tests only at the appropriate stage. Ensure tasks do not overwrite the same result and report directories.

## 6. Selecting Tests in Maven Surefire

The Maven Surefire Plugin runs unit tests in the `test` phase of the default lifecycle. The plugin has include/exclude rules to determine test classes.

Common class name patterns recognized by Surefire by default include:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

For example, the following classes normally match the convention:

```text
TestCalculator.java
CalculatorTest.java
CalculatorTests.java
CalculatorTestCase.java
```

A class named `CalculatorCheck.java` may not be selected under the default patterns, even if it contains methods annotated as tests. To use a different naming convention, configure appropriate includes.

### Running a Specific Class

```shell
mvn -Dtest=CalculatorTest test
```

Run a specific method on Surefire versions supporting this syntax:

```shell
mvn -Dtest=CalculatorTest#addsTwoNumbers test
```

Run multiple classes using patterns:

```shell
mvn -Dtest='*RepositoryTest,CalculatorTest' test
```

On Windows PowerShell, you can also pass the pattern in single quotes:

```powershell
mvn '-Dtest=*RepositoryTest,CalculatorTest' test
```

Pattern support and method selection depend on the Surefire version and test provider. If a method selection command does not work, check the plugin version and the syntax supported by the active provider.

### Configuring Include/Exclude in `pom.xml`

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
            <configuration>
                <includes>
                    <include>**/*Test.java</include>
                    <include>**/*Spec.java</include>
                </includes>
                <excludes>
                    <exclude>**/*SlowTest.java</exclude>
                </excludes>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The example above adds selection for classes suffixed with `Spec` and excludes classes suffixed with `SlowTest`. Adjust patterns to fit the project's test organization. When changing includes, remember that custom includes can replace or extend the default selection depending on how they are declared; run a build and read the reports to verify how many tests are selected.

### Selecting Tests by JUnit 5 Tags or TestNG Groups

Surefire supports filtering by groups/tags via properties such as `groups` and `excludedGroups` with the corresponding provider. Example selecting a JUnit 5 tag:

```shell
mvn -Dgroups=fast test
```

Excluding a tag:

```shell
mvn -Dgroups=fast -DexcludedGroups=slow test
```

With TestNG, `groups` and `excludedGroups` refer to groups declared in TestNG annotations/configurations. With JUnit 5, they map to tag filters via the JUnit Platform provider. Verify that the Surefire provider and version in use support this configuration.

## 7. Distinguishing Unit Tests and Integration Tests in Maven

Maven typically uses two different plugins for the two test types:

- **Surefire:** runs unit tests in the `test` phase.
- **Failsafe:** runs integration tests in the `integration-test` and `verify` phases.

Failsafe commonly uses naming conventions such as:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

Examples:

```text
UserServiceIT.java
ITDatabaseMigration.java
PaymentGatewayITCase.java
```

A basic Failsafe configuration:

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

Run integration tests through the lifecycle:

```shell
mvn verify
```

Failsafe separates integration test execution from result verification so that subsequent phases have an opportunity to clean up resources before the build is marked failed at `verify`. This is helpful when tests start servers or containers that must be stopped after tests finish.

If you only run `mvn test`, Failsafe goals bound to `integration-test` and `verify` have not executed yet. Therefore, do not conclude that integration tests ran solely because unit tests passed.

## 8. Result Reporting in Gradle

Gradle's `Test` task collects results and typically generates HTML reports alongside XML data.

With the default `test` task:

```text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        ├── TEST-com.example.CalculatorTest.xml
        └── binary/
```

Open `build/reports/tests/test/index.html` in a browser to see an overview, passed/failed/skipped tests, durations, and stack traces. The XML files are suitable for CI systems to collect and render as test reports.

With a differently named task, report and result directories typically use that task's name, such as `build/reports/tests/integrationTest/`.

### Configuring Test Logging

Gradle lets you choose which events appear in the log:

```groovy
tasks.test {
    testLogging {
        events 'passed', 'skipped', 'failed'
        exceptionFormat 'full'
        showCauses true
        showExceptions true
        showStackTraces true
    }
}
```

The `passed`, `skipped`, and `failed` events show in the terminal what outcomes tests are producing. `exceptionFormat 'full'` displays fuller exception details when tests fail. Verbosity can be tuned so CI logs do not become overly long.

If you need to see `System.out` and `System.err` from tests in the log:

```groovy
tasks.test {
    testLogging {
        showStandardStreams = true
    }
}
```

Only enable standard streams when investigating, because many tests printing logs can make CI output hard to read. Typically, clear assertion messages and intentional logging are more useful.

### Test Results and Build Status

By default, a failing test fails the `test` task and can stop the build in a failed state. Reports are still typically generated so you can inspect the cause.

You can configure `ignoreFailures = true` so the task allows the build to continue even if tests fail:

```groovy
tasks.test {
    ignoreFailures = true
}
```

This setting is useful in certain multi-report collection scenarios, but be careful in CI: the pipeline may complete successfully at the build level even though the report contains failed tests. If used, a separate step must read the results and determine the pipeline status.

## 9. Result Reporting in Maven

Maven Surefire typically writes reports to:

```text
target/surefire-reports/
├── TEST-com.example.CalculatorTest.xml
└── com.example.CalculatorTest.txt
```

The XML file contains structured data such as test count, failures, errors, skipped tests, duration, and failure details. The TXT file usually holds logs or stack traces convenient for quick reading.

Maven Failsafe typically writes results to:

```text
target/failsafe-reports/
```

CI can collect these XML files to display unified test reports. If the report directory does not exist, verify that the right phase/plugin ran and that tests were discovered.

### Configuring Reports and Verbosity

Surefire can be configured in `pom.xml` to adjust output, for example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <printSummary>true</printSummary>
        <trimStackTrace>false</trimStackTrace>
        <redirectTestOutputToFile>true</redirectTestOutputToFile>
    </configuration>
</plugin>
```

`printSummary` displays a summary in the log. `trimStackTrace` controls stack trace trimming. `redirectTestOutputToFile` redirects test output to separate report files instead of interleaving everything into the console. Options and defaults may vary by Surefire version.

## 10. Selecting Tests and Skipping Tests Are Not the Same

One confusing situation in CI is a green build in which some tests did not run. Several mechanisms cause this, and they have different meanings.

### Gradle

Run a specific test:

```shell
./gradlew test --tests 'com.example.CalculatorTest'
```

Exclude the entire `test` task from the run:

```shell
./gradlew build -x test
```

`-x test` removes the `test` task from the executed task graph. This is not a test method filter; the entire task is excluded.

In test code, JUnit 5 can skip a test using `@Disabled` or assumptions. The test is still recognized by the framework, but the outcome is recorded as skipped or aborted depending on the mechanism.

### Maven

Run a single class:

```shell
mvn -Dtest=CalculatorTest test
```

Skip running tests while still compiling test sources:

```shell
mvn -DskipTests package
```

Skip both compiling and running tests:

```shell
mvn -Dmaven.test.skip=true package
```

These two Maven options differ:

- `skipTests` typically instructs Surefire/Failsafe not to execute tests; test sources can still be compiled.
- `maven.test.skip` instructs plugins that support this property to skip both test compilation and test execution.

In test code, annotations such as JUnit `@Disabled` or TestNG `enabled = false` cause tests to be skipped by the framework's mechanism. This differs from Maven not selecting the test class in the first place.

Do not use test-skipping options in a release pipeline merely to force a green build when failures exist. If a build without tests is needed for a specific purpose, document the reason clearly and ensure verification runs at another stage.

## 11. Report Shows Zero Tests: Distinguishing Causes

If a build succeeds but the report shows 0 tests or no report exists, trace this sequence:

1. **Check the source path:** is the file in `src/test/java` or the configured test directory?
2. **Check compilation:** were test classes generated in the output directory?
3. **Check dependencies:** are the test API and engine/provider on the test runtime classpath?
4. **Check framework setup:** did Gradle call `useJUnitPlatform()` if needed? Does Maven Surefire have a compatible version/provider?
5. **Check naming rules:** does the class match the default include patterns or custom patterns?
6. **Check filters:** do `--tests`, include/exclude, tags/groups, or profiles exclude the tests?
7. **Check tasks/phases:** was the right `test`, `integrationTest`, or Maven phase executed?
8. **Check skip flags:** are `-x test`, `-DskipTests`, `-Dmaven.test.skip`, or `enabled = false` configured?

Examples:

| Symptom | Where to Check First |
|---|---|
| `CalculatorTest` is not compiled | Source directories, source sets, compile errors, and `compileTestJava` task. |
| Test `.class` exists, but 0 test cases | Annotations, framework engine/provider, and runtime classpath. |
| Only a few classes run | `--tests`, include/exclude, or Surefire naming conventions. |
| Tests show as skipped | `@Disabled`, assumptions, runtime conditions, or framework configuration. |
| Unit tests run, but integration tests do not | Right task/phase, source set, Failsafe, and `IT` naming convention. |
| Build is green despite failed tests | Failure-ignoring configuration, `ignoreFailures`, or pipeline not reading XML results. |
| No reports found after the build | Task did not run, reporting disabled, different task name, or customized output directory. |

## 12. Test Reports in CI

CI systems typically need two kinds of information:

- **Build status:** whether the build process succeeded or failed.
- **Test details:** total tests, passed, failed, skipped, duration, and errors.

Console logs are useful during direct runs, yet hard to aggregate when there are thousands of tests. JUnit XML reports in the common format allow CI to ingest results from many frameworks and render them in the pipeline UI.

Example directories to collect:

| Build Tool | XML Results | HTML Reports |
|---|---|---|
| Gradle `test` | `build/test-results/test/` | `build/reports/tests/test/` |
| Maven Surefire | `target/surefire-reports/` | Can be generated by a separate reporting plugin; Surefire focuses on report files by default. |
| Maven Failsafe | `target/failsafe-reports/` | Can be generated by a separate reporting plugin. |

In CI, configure artifact/report collection to grab the right directories and save them even when tests fail. If the pipeline only uploads artifacts when the build succeeds, the team loses the most critical reports right when errors happen.

### Why Save Reports When the Build Fails?

A failed test is often the reason a task or pipeline fails. If CI keeps only short logs and discards XML/HTML, investigators must re-run the entire test suite to inspect details. Keeping reports helps:

- Identify failing tests and assertion messages.
- Compare test counts across builds.
- Spot slow tests or tests trending toward flakiness.
- Distinguish tests not selected from tests that ran and were skipped.
- Build a quality history by commit/branch.

Do not rely solely on test counts to judge quality. A test can be discovered yet have assertions that fail to verify the right behavior; a report is evidence of execution, not proof that every product requirement has been tested.

## 13. Diagnosing a Failed Test from Reports

When a report shows a failing test, read it in this order:

1. Class name and method/test case name.
2. Status and execution duration.
3. Assertion message or first exception.
4. Code line in the stack trace belonging to the test or production code.
5. Inputs, fixtures, mocks, resources, or environment used by the test.
6. Test logs if output capture is enabled.

Example report:

```text
CalculatorTest.addsTwoNumbers
Status: FAILED
Expected: 5
Actual:   4
AssertionError at CalculatorTest.java:18
```

This is an assertion error: the test was discovered and executed, but the result did not match expectations. If the report says `Skipped`, the test may have been bypassed due to an annotation or condition. If the test is absent from the report, check discovery and selection before modifying test logic.

### Distinguishing Test Failures from Test Runtime Initialization Errors

Some errors occur before a test method runs, for example:

- A class is missing from the runtime classpath.
- A test engine or provider is missing.
- Failure initializing an extension, test listener, or test fixture.
- Inability to start a database/container required by integration tests.
- Misconfigured test JVM or environment variables.

These errors may be reported as test errors, suite failures, or task failures depending on the framework. Inspect the full logs and stack traces to distinguish assertion failures from execution environment errors.

## 14. Parameterized, Nested, and Dynamic Tests

Not every `@Test` method maps one-to-one to a single result row. JUnit 5 supports parameterized tests, nested tests, and dynamic tests.

A parameterized test runs a single test method with multiple data sets:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class NumberTest {
    @ParameterizedTest
    @ValueSource(ints = {2, 4, 6})
    void numberIsEven(int value) {
        assert value % 2 == 0;
    }
}
```

A single method can produce multiple test invocations in the report. When selecting by method name, remember that reports may display invocation names including parameters.

Nested tests organize tests using inner classes:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

class AccountTest {
    @Nested
    class WhenAccountIsActive {
        @Test
        void allowsTransfer() {
            // Test logic
        }
    }
}
```

Dynamic tests are generated at runtime via `@TestFactory`. Some name-based filters may require checking how the framework assigns display names rather than looking only at Java method names. When a parameterized or dynamic test is not selected as expected, check the test descriptor or the name shown in the report.

## 15. Organizing Tests for Clear Selection

Consistent naming and tagging conventions help teams select tests by purpose without writing complex filters.

Example conventions:

| Group | Suggested Name/Tag | Purpose |
|---|---|---|
| Fast unit tests | `*Test`, tag `fast` | Run frequently on every commit. |
| Integration tests | `*IT`, tag `integration` | Verify interactions with DB, HTTP, queues, or real systems. |
| Smoke tests | tag `smoke` | Verify critical paths after deployment. |
| Slow tests | tag `slow` | Long-running tests, possibly run on a schedule or separate pipeline. |
| Platform-specific tests | tags `windows`, `linux` | Run only on matching environments. |

Tags should be used consistently. If a test is both an integration test and slow, it can carry both tags. CI policy determines which pipelines include or exclude those tags.

Do not rely on class names as the sole classification mechanism when a project has many test types. Combining source sets, dedicated tasks, and tags/groups makes build scripts express intent more clearly.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Compiling a test class means the test is guaranteed to run | You still need the framework/engine, discovery, selection, and the appropriate task. |
| A test absent from the report means it passed | The test may not have been discovered, may have been filtered out, or the task may not have run. |
| Skipped is the same as filtered out | Skipped usually means the framework recognized the test but did not execute it; filtered out means it was excluded prior to running. |
| Gradle `--tests` is how you select JUnit tags | `--tests` filters names; tag filters are configured via JUnit Platform. |
| Maven `mvn test` runs integration tests as well | Failsafe typically binds to `integration-test` and `verify`; the lifecycle must run through `verify`. |
| `-DskipTests` and `-Dmaven.test.skip=true` are identical | The second option also skips compiling test sources in supporting plugins. |
| A green build proves zero tests failed | Configuration may ignore failures; you must inspect reports and pipeline status. |
| Console logs alone are enough for investigation | XML/HTML reports usually contain fuller test lists, statuses, timings, and stack traces. |
| One parameterized method produces one test result | The framework can generate multiple invocations from one method. |
| Having the test engine on the compile classpath is enough | The engine must be on the runtime test classpath to execute. |

## 17. Workflow for Finding Why a Test Did Not Run as Expected

When a test is missing or produces unexpected results, follow this process:

1. Identify the build tool and the task/phase that ran.
2. Identify which source set or test directory the test belongs to.
3. Check whether the test class compiled.
4. Check for the framework API and engine/provider on the test runtime classpath.
5. Check annotations and framework discovery rules.
6. Check include/exclude patterns, tags/groups, and name filters.
7. Check options that skip tasks or skip tests.
8. Open HTML/XML reports and distinguish passed, failed, skipped, and error.
9. Read the stack trace and test logs to find the execution cause.
10. After fixing, run the specific test to reproduce, then run the full related test group.

Example: `CalculatorTest` is present in `build/classes/java/test`, yet the report shows zero tests. Check `useJUnitPlatform()`, the `junit-jupiter` dependency, and the runtime engine/launcher. If the class is discovered but does not run with `--tests`, check the class name and method patterns. If the report shows a skipped status, check annotations or assumptions inside the test. Each situation belongs to a different stage.

## 18. Practice Exercises

Practice on a Java project with Gradle or Maven:

1. Create a `CalculatorTest` class with two test methods and run all tests.
2. Verify the test class compiled and locate its `.class` file in the output directory.
3. Run a single method using Gradle `--tests` or Maven `-Dtest=Class#method`.
4. Create one test tagged `fast` and one tagged `integration`; configure a task to run only the `fast` tag.
5. Create a test skipped via a framework annotation and observe its status in the report.
6. Intentionally use a class name that does not match Surefire's default patterns, then configure includes so that class is discovered.
7. Run `mvn test` and `mvn verify` on a project with Surefire/Failsafe; compare which test groups run and which report directories are created.
8. Create a failing test with a clear assertion message. Open the HTML/XML reports and inspect the stack trace.
9. Try skipping a task or test using build tool options, then explain the difference between a task not running, a test being filtered out, and a test being skipped.
10. Save XML reports and determine how CI can collect them even when the build fails.

After this practice, you should be able to explain how tests are discovered, how to select a class/method/tag/group, how to distinguish an undiscovered test from a skipped test, where to find HTML/XML reports, and how to use reports to trace errors. This is the foundation for building a test pipeline with clear, trustworthy results.
