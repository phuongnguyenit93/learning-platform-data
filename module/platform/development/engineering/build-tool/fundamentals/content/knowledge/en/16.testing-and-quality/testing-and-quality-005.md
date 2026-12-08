# Zero Tests Run: Detecting Misconfigurations

A build command can finish with a successful status without running a single test. This typically happens when the test directory is wrong, class names do not match discovery rules, the framework or engine is not configured, tasks are excluded, a profile disables testing, or the build command never reaches the test execution stage.

A "BUILD SUCCESSFUL" or "BUILD SUCCESS" message only tells you that the requested steps completed under the current configuration. If the test count is 0, that result does not prove the application's behavior was verified. In CI, this situation is particularly dangerous because the pipeline can stay green even though the test suite was never discovered.

This lesson covers how to diagnose "zero tests run" in Maven and Gradle, how to read statuses and reports, how to configure builds to catch zero-test conditions, and how to ensure pipelines actually execute the required checks.

## 1. Distinguishing Statuses When Tests Do Not Run

Not every case of unexecuted tests has the same cause. Before changing configurations, identify what the tool is reporting.

| Status | Meaning | What to Check |
| --- | --- | --- |
| No tests found | The tool did not discover any matching test classes or methods. | Source directory, class names, annotations, framework, and engine. |
| No test sources | No source files exist in the configured test source set or directory. | Source set paths and the module being built. |
| Tests skipped | A task or plugin was requested, but a condition or option prevented it from running. | Skip flags, profiles, `onlyIf`, `enabled`, and logs. |
| Task not selected | The build command did not request tests or tests were excluded from the task graph/lifecycle. | Invoked command, dependency graph, phases, and exclusion options. |
| Tests up-to-date | The tool reused previous test results because inputs and outputs did not change. | Task history, inputs, outputs, and existing reports. |
| Tests discovered, zero cases executed | The framework found the class, but there are no valid test methods or execution conditions were not met. | Annotations, engine, test conditions, and reports. |
| Tests ran, but report is empty or stale | You may be looking at an old report, the wrong module, or the wrong task. | Report timestamp, output path, and actual task executed. |

A task displaying **NO-SOURCE** usually means there are no matching sources to process. **SKIPPED** indicates the task or unit of work was skipped for some reason. **UP-TO-DATE** means the task's current outputs are considered still valid. These three statuses are distinct and should not be lumped together as "tests passed."

## 2. General Diagnostic Workflow

When a build reports no tests, trace from the invoked command down to the generated report:

1. Confirm whether the build command actually requests running tests.
2. Identify which module or project is actually being built.
3. Check the source directory and test source set.
4. Check whether test classes were compiled.
5. Check class names, annotations, and the framework.
6. Check which engine/provider is loaded at runtime.
7. Check filters, include/exclude patterns, profiles, and skip flags.
8. Read the logs and test reports of the right module.
9. Configure the build so it does not silently accept zero tests if the project requires tests.

Diagnostic diagram:

    Does the build command request tests?
          |
          +-- No --> Choose the appropriate task/phase
          |
          +-- Yes
               |
               v
        Are there test sources?
          |
          +-- No --> Check source directories/modules
          |
          +-- Yes
               |
               v
        Were test classes compiled?
          |
          +-- No --> Check test compiler and compile errors
          |
          +-- Yes
               |
               v
        Does framework/engine recognize tests?
          |
          +-- No --> Check dependencies, providers, annotations
          |
          +-- Yes
               |
               v
        Do filters/conditions exclude all tests?
          |
          +-- Yes --> Check include/exclude/skip/profiles
          |
          +-- No --> Read reports and logs for the right task

## 3. Verify the Build Command Actually Requests Test Execution

A simple cause is that the developer ran a goal that only compiles or packages partially.

### With Maven

Maven has a default lifecycle. Some key phases:

    validate
    compile
    test
    package
    verify
    install
    deploy

The command:

    mvn compile

only requests up to the `compile` phase. It compiles main source code without running unit tests.

The command:

    mvn test

proceeds to the `test` phase, including preceding phases, and executes tests configured in the Maven Surefire Plugin.

The command:

    mvn package

passes through the `test` phase before `package`, so unit tests configured in the normal lifecycle have a chance to run. If tests still do not run, check plugins, profiles, and skip flags.

For integration tests, projects commonly use the Maven Failsafe Plugin and the `integration-test` and `verify` phases. You can run:

    mvn verify

Running only `compile` or `package` does not cover extra checks configured in the `verify` phase.

### With Gradle

With the Java plugin, common tasks include:

- **compileJava:** compiles main source code.
- **compileTestJava:** compiles test source code.
- **testClasses:** prepares test classes.
- **test:** executes tests.
- **check:** aggregates verification steps, typically depending on `test`.
- **build:** aggregate target combining `assemble` and `check`.

The command:

    ./gradlew compileJava

does not request running tests.

The command:

    ./gradlew test

requests the `test` task and its dependencies.

The commands:

    ./gradlew check
    ./gradlew build

usually include tests per standard Java plugin configuration. However, the task can still be excluded or disabled by project configuration.

On Windows, use **gradlew.bat** instead of **./gradlew**.

## 4. Check the Right Module or Project

In a multi-module project, tests may reside in child modules rather than the root project.

Maven example:

    product-app/
      pom.xml
      api/
        pom.xml
        src/test/java/
      service/
        pom.xml
        src/test/java/

If the root POM is solely an aggregator with `pom` packaging, the root project may have no tests of its own. The tests live in `api` and `service`. When building, confirm whether those two modules are listed in the root POM's modules and included in the reactor.

You can run a specific module along with its required dependencies:

    mvn -pl service -am test

Here **-pl** selects the project, and **-am** instructs Maven to also build the required projects that the selected project depends on.

With a Gradle multi-project build:

    product-app/
      settings.gradle
      app/
      domain/

You can run tests in a specific module:

    ./gradlew :app:test
    ./gradlew :domain:test

Running **./gradlew test** from the root can execute selected `test` tasks across projects per configuration. If a module is not included in `settings.gradle`, that module's tasks do not participate in the build.

Check the full task path in the log, such as **:service:test** or **:app:test**, to ensure you are inspecting the right module.

## 5. Check the Test Source Directory

Common default conventions:

| Tool | Main Source | Test Source | Test Resources |
| --- | --- | --- | --- |
| Maven | src/main/java | src/test/java | src/test/resources |
| Gradle Java Plugin | src/main/java | src/test/java | src/test/resources |

Example:

    src/
      main/
        java/
          com/example/OrderService.java
      test/
        java/
          com/example/OrderServiceTest.java
        resources/
          orders-fixture.json

If you place tests inside **src/main/java**, the tool treats them as application code rather than tests. If you place tests in a custom directory without declaring the corresponding source directory or source set, the tool will not discover them.

### Maven: testSourceDirectory

Maven uses **src/test/java** by default. If a project places tests in another path, configure:

    <build>
        <testSourceDirectory>tests/java</testSourceDirectory>
    </build>

The path is relative to the project directory. If tests span multiple directories or a special layout, a helper plugin may be needed to add extra source roots.

### Gradle: Test Source Set

The Gradle Java Plugin creates the **test** source set by default. If tests live in another directory, configure the source set:

    sourceSets {
        test {
            java {
                srcDirs = ['tests/java']
            }
            resources {
                srcDirs = ['tests/resources']
            }
        }
    }

If overriding `srcDirs`, make sure not to accidentally remove the default directory or other source roots needed by the project. After configuring, check whether the `compileTestJava` task actually sees the test files.

## 6. Check Whether Test Classes Compiled

Test sources may exist yet remain uncompiled due to a wrong source directory, compiler error, disabled test compilation task, or a build running only a phase/task that excludes tests.

With Maven, test classes typically reside in:

    target/test-classes/

With Gradle, test classes typically reside in:

    build/classes/java/test/

Checking this directory helps distinguish discovery issues from test compilation failures.

If the directory is empty:

- Inspect `compileTestJava` or Maven `test-compile` logs.
- Check source directories.
- Check for test compilation errors.
- Check options that skip test compilation.
- Check which module is being built.

If `.class` files are present, proceed to check class names, annotations, and framework configuration.

## 7. Check Test Names Against Discovery Rules

Some plugins use naming conventions to find tests. In particular, Maven Surefire has common default naming patterns:

    **/Test*.java
    **/*Test.java
    **/*Tests.java
    **/*TestCase.java

Examples of names typically discovered:

    TestOrderService.java
    OrderServiceTest.java
    OrderServiceTests.java
    OrderServiceTestCase.java

If a class is named **OrderServiceSpec.java** or **OrderServiceCheck.java**, Surefire may not pick it up under the default patterns. You can configure includes:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
        <configuration>
            <includes>
                <include>**/*Spec.java</include>
                <include>**/*Test.java</include>
            </includes>
        </configuration>
    </plugin>

When declaring custom includes, keep all patterns the project intends to support. If you only add one pattern and forget the required default patterns, some tests can disappear from discovery.

Gradle does not use the exact same default pattern set as Maven Surefire. Gradle delegates discovery to the test framework/provider and scans compiled test classes according to the configured framework. However, `Test` task include/exclude patterns and test filters can still exclude classes from execution.

Do not rename all tests by guesswork. First check the discovery rules of the plugins and frameworks the project actually uses.

## 8. Check Annotations and Framework

A class whose name ends in `Test` is not guaranteed to be a valid test. The framework must recognize annotations or class structures according to its rules.

### JUnit 4

JUnit 4 example:

    import org.junit.Test;
    import static org.junit.Assert.assertEquals;

    public class OrderServiceTest {
        @Test
        public void calculatesTotal() {
            assertEquals(10, 5 + 5);
        }
    }

The class must use JUnit 4 annotations and have the JUnit 4 dependency on the test classpath. In JUnit 4, standard test methods must be `public` and take no parameters.

### JUnit Jupiter (JUnit 5)

JUnit Jupiter example:

    import org.junit.jupiter.api.Test;
    import static org.junit.jupiter.api.Assertions.assertEquals;

    class OrderServiceTest {
        @Test
        void calculatesTotal() {
            assertEquals(10, 5 + 5);
        }
    }

The **org.junit.jupiter.api.Test** annotation is different from JUnit 4's **org.junit.Test**. Mixing up imports can prevent the runner from recognizing methods as expected.

### TestNG

TestNG example:

    import org.testng.annotations.Test;
    import org.testng.Assert;

    public class OrderServiceTest {
        @Test
        public void calculatesTotal() {
            Assert.assertEquals(5 + 5, 10);
        }
    }

If a project writes tests with TestNG while the build still configures a JUnit runner, tests may not be discovered. Configure the matching framework in Maven Surefire or the Gradle `Test` task.

## 9. Check Dependencies and Test Engine

Having annotations in source code is not enough; the test framework must be present on the appropriate classpath.

### JUnit 5 Needs an Engine

JUnit 5 separates the API, engine, and platform. Tests written with JUnit Jupiter require the Jupiter engine to execute. Using the aggregating **junit-jupiter** dependency normally brings in the API, params, and engine together.

Gradle:

    dependencies {
        testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
        testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
    }

    tasks.named('test', Test) {
        useJUnitPlatform()
    }

The launcher version should align compatibly with the JUnit Platform version the project uses. Exact setup depends on the Gradle and JUnit versions.

If only `junit-jupiter-api` is declared without an engine, tests may compile yet lack a suitable engine to execute.

### Gradle Must Enable JUnit Platform

The Gradle Java Plugin typically uses JUnit 4 as its default framework. To run JUnit Jupiter, configure:

    tasks.test {
        useJUnitPlatform()
    }

If this setting is omitted, tests written with JUnit 5 may not run even though dependencies and sources exist.

For JUnit 4:

    dependencies {
        testImplementation 'junit:junit:4.13.2'
    }

There is no need to call `useJUnitPlatform()` if the project runs JUnit 4 with the default runner.

For TestNG:

    dependencies {
        testImplementation 'org.testng:testng:7.10.2'
    }

    tasks.test {
        useTestNG()
    }

### Maven Needs a Compatible Surefire/Provider

For JUnit Jupiter, you can configure:

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>

Modern versions of Surefire support the JUnit Platform. For projects using JUnit 5, ensure the plugin/provider and engine dependencies are compatible. Using a very old plugin version may prevent tests from being recognized even when source code compiles.

If a project mixes JUnit 4 and JUnit 5 on the JUnit Platform, the JUnit Vintage Engine may be required to run JUnit 4 tests through the platform. Do not add Vintage if the project does not need compatibility with JUnit 4 tests.

## 10. Check Filters, Includes, and Excludes

Tests can be removed from discovery by a filter.

### Gradle Test Filter

Example:

    ./gradlew test --tests com.example.OrderServiceTest

This command only runs tests matching the filter. If the class name or package is wrong, nothing matches.

You can run a single method:

    ./gradlew test --tests 'com.example.OrderServiceTest.calculatesTotal'

If the filter is too narrow or has incorrect capitalization, the outcome may be no matching tests found. Double-check the fully qualified class and method names.

### Gradle Include/Exclude

A `Test` task can configure:

    tasks.test {
        include '**/*Test.class'
        exclude '**/integration/**'
    }

If the include pattern does not match actual `.class` file paths or the exclude pattern is too broad, tests can be filtered out. When adjusting filters, inspect relative paths inside `testClassesDirs`.

Gradle has a **failOnNoMatchingTests** property to control whether the task fails when a test filter matches no tests. This property is useful when running specifically selected tests. It does not replace checking empty source sets or guaranteeing that the entire expected test suite was discovered.

### Maven -Dtest

Surefire supports selecting tests by name:

    mvn -Dtest=OrderServiceTest test

Run multiple classes:

    mvn -Dtest=OrderServiceTest,PaymentServiceTest test

If the filter matches no class names, Maven may report that the specified tests were not found. Check class names and Surefire's include/exclude configuration.

Maven Surefire can also be configured with:

    <includes>
        <include>**/*Test.java</include>
    </includes>

    <excludes>
        <exclude>**/slow/**</exclude>
    </excludes>

An overly broad exclude can accidentally eliminate all tests. In particular, check profiles and inherited configuration if includes/excludes appear only in one environment.

## 11. Check Skip Options

A build can complete without running tests because skip flags were passed on the command line or configured in the build file.

### Maven skipTests

The command:

    mvn package -DskipTests

usually instructs Surefire to skip executing tests while still compiling them. This option is commonly used when packaging quickly without running tests during that invocation.

### Maven maven.test.skip

The command:

    mvn package -Dmaven.test.skip=true

skips both test compilation and test execution across common Maven plugins supporting this property, including the Maven Compiler Plugin and Surefire. Because tests are not compiled, errors in test source code may also go undetected.

### Configuration in POM or Profiles

Look for configurations such as:

    <skipTests>true</skipTests>

    <maven.test.skip>true</maven.test.skip>

They may reside in a parent POM, a profile, or plugin configuration. A profile activated only in CI or only locally can also alter test behavior.

View active profiles:

    mvn help:active-profiles

View the merged configuration:

    mvn help:effective-pom

### Gradle enabled and onlyIf

A test task can be disabled:

    tasks.named('test') {
        enabled = false
    }

Or run only when a condition is true:

    tasks.named('test') {
        onlyIf {
            project.hasProperty('runTests')
        }
    }

If the command does not pass the `runTests` property, the task is skipped:

    ./gradlew test

To satisfy the condition:

    ./gradlew test -PrunTests

Do not leave a mandatory test gate defaulting to false. If you only want an option to skip tests locally, make sure the CI pipeline does not inadvertently use that configuration.

## 12. Check Maven Surefire and Failsafe

Maven commonly uses two plugins for two different test types:

| Plugin | Purpose | Typical Phase Binding |
| --- | --- | --- |
| Surefire | Unit tests | `test` |
| Failsafe | Integration tests | `integration-test` and `verify` |

Surefire uses common default naming patterns such as:

    **/Test*.java
    **/*Test.java
    **/*Tests.java
    **/*TestCase.java

Failsafe typically uses:

    **/IT*.java
    **/*IT.java
    **/*ITCase.java

For example, an **OrderServiceIT** class may be picked up by Failsafe, yet not picked up by Surefire under default patterns. If running **mvn test**, integration tests may not execute because the project configured them for Failsafe in later phases. Run:

    mvn verify

to execute through the `integration-test` and `verify` phases.

### Failsafe Must Be Properly Bound to the Lifecycle

Configuration example:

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

Failsafe separates executing integration tests from evaluating the final result in `verify`, allowing reporting and teardown handling to run in the appropriate lifecycle order. If only `mvn test` is called, these goals are not requested yet.

## 13. Configuring Builds Not to Silently Accept Zero Tests

If a project requires tests to exist, configure the build so that zero tests becomes an actionable failure.

### Maven Surefire failIfNoTests

Surefire has a **failIfNoTests** parameter. You can configure:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
        <configuration>
            <failIfNoTests>true</failIfNoTests>
        </configuration>
    </plugin>

When no tests are discovered, Surefire can fail the build instead of merely logging that no tests were found. Exact behavior and scope should be checked for the plugin version in use.

If a module legitimately has no tests, enabling `failIfNoTests` across every module can cause unwanted failures. It can be configured per module or profile, or applied only to modules where tests are mandatory.

### Gradle failOnNoMatchingTests

Gradle's `Test` task has a **failOnNoMatchingTests** property to fail the task when a specified filter matches no tests. Example:

    tasks.named('test', Test) {
        failOnNoMatchingTests = true
    }

This is a useful safeguard when running filtered tests, such as in a CI job running a specific test subset. However, this property does not guarantee automatic failure in every case of an empty source set or zero tests in a project. Also verify test reports and source sets.

### Checking Test Counts Explicitly

A pipeline can inspect XML reports and verify that the count of executed tests is greater than 0. If a project has multiple modules, check per module or per mandatory test group so that a legitimately empty module does not mask a critical module running zero tests.

The condition "at least one test" is a bare minimum. Larger projects should define expected test coverage across scopes, such as domain module unit tests, service integration tests, and application smoke tests.

## 14. Reading Logs and Test Reports

Do not rely solely on the build summary line. Check the actual tasks, test counts, and generated reports.

### Gradle Reports

With the Java Plugin, the default HTML report typically resides at:

    build/reports/tests/test/index.html

XML reports typically reside in:

    build/test-results/test/

When running tests in a child module, paths normally lie under that module's build directory, for example:

    app/build/reports/tests/test/index.html

Open the report and check total tests, failures, skipped tests, and the class/method list. If the test count is 0, determine whether the module has no tests by design or due to a discovery error.

You can run:

    ./gradlew test --info --console=plain

The **--info** log gives extra detail about tasks and test execution. To see which tasks are selected:

    ./gradlew test --dry-run

A dry run only shows the plan and does not execute tests. Never use a dry-run result as evidence that tests ran.

### Maven Surefire Reports

Surefire typically writes reports to:

    target/surefire-reports/

XML and TXT files reveal discovered test classes, test counts, failures, errors, and skipped tests. In multi-module builds, each module has its own `target` directory.

### Maven Failsafe Reports

Failsafe typically writes reports to:

    target/failsafe-reports/

If integration tests did not run, check whether the plugin is bound to the lifecycle and whether the command reached the `verify` phase.

### Stale Reports

An HTML or XML report can remain from a previous build. If the test task did not run in the current invocation, old reports may still exist and mislead you. Check modification timestamps, logs from the current run, and results after a clean build when needed.

Do not delete reports before preserving evidence needed for investigation. When confirming from scratch, you can run `clean` followed by the appropriate test task.

## 15. Gradle Diagnostic Example

Suppose a project has a JUnit 5 test in:

    src/test/java/com/example/OrderServiceTest.java

Yet running:

    ./gradlew test

reports zero tests.

Check layer by layer:

### Step 1: Confirm the `test` Task Is Invoked

    ./gradlew test --dry-run

If the task does not appear, check the task path, Java plugin, and task graph configuration. If the task appears, proceed.

### Step 2: Check Test Sources and Compilation

    ./gradlew testClasses

Inspect `compileTestJava` logs and check:

    build/classes/java/test/com/example/OrderServiceTest.class

If the `.class` file does not exist, check `sourceSets`, test source paths, and the compiler.

### Step 3: Check JUnit Platform

In `build.gradle`:

    dependencies {
        testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
        testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
    }

    tasks.test {
        useJUnitPlatform()
    }

Without `useJUnitPlatform()`, Gradle may be using a default framework that does not recognize JUnit Jupiter.

### Step 4: Check Filters and Conditions

Look for `include`, `exclude`, `onlyIf`, `enabled`, and `--tests` arguments. Run that specific test class:

    ./gradlew test --tests com.example.OrderServiceTest --info

If the filter does not match, verify the actual package and class name.

### Step 5: Inspect the Report

Open `build/reports/tests/test/index.html` and inspect the total test count. If there are zero tests, the report helps confirm whether the task found no tests or tests were skipped.

## 16. Maven Diagnostic Example

Suppose a JUnit Jupiter test resides in:

    src/test/java/com/example/OrderServiceTest.java

Running:

    mvn test

results in Surefire reporting zero tests.

### Step 1: Check Whether Tests Compiled

    mvn test-compile

Verify that the class was generated at:

    target/test-classes/com/example/OrderServiceTest.class

If the `.class` file is missing, check `testSourceDirectory`, the test compiler, and compilation errors.

### Step 2: Check JUnit Jupiter Dependencies

The POM needs the appropriate test dependency:

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>

If only the API is present without an engine, Surefire lacks a matching engine to execute Jupiter tests.

### Step 3: Check Surefire

Declare a plugin version that supports the JUnit Platform:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
    </plugin>

Then run:

    mvn -Dtest=OrderServiceTest test

If the test is selected, inspect reports inside `target/surefire-reports`.

### Step 4: Check Profiles and Skip Settings

    mvn help:active-profiles
    mvn help:effective-pom

Look for `skipTests`, `maven.test.skip`, `include`/`exclude`, and plugin configuration inherited from a parent POM.

## 17. Common Causes and Symptoms

| Cause | Symptom | Resolution |
| --- | --- | --- |
| Wrong task/phase invoked | Only partial compilation or packaging runs; no test task/goal appears. | Run Gradle `test`/`check`/`build` or Maven `test`/`verify` as intended. |
| Wrong test directory | Test sources exist, yet `compileTestJava`/`test-compile` sees nothing. | Place in `src/test/java` or declare `sourceSets`/`testSourceDirectory`. |
| Wrong test name for Surefire | `.class` file exists, yet Surefire does not pick up the class. | Rename to match default patterns or configure `includes` appropriately. |
| Wrong annotation/import | Class compiles, yet runner does not recognize test methods. | Use annotations from the right framework. |
| Missing engine/provider | JUnit 5 tests compile, yet lack an engine to execute. | Add Jupiter engine/dependencies and use JUnit Platform. |
| Gradle missing `useJUnitPlatform` | Jupiter tests do not run as expected. | Configure the test task to use the JUnit Platform. |
| TestNG used while configured for JUnit | No tests match the runner. | Add TestNG dependency and configure `useTestNG` or Surefire provider. |
| Filter too narrow | Full run finds tests, yet filtered command matches none. | Check class name, package, method, and include/exclude patterns. |
| Skip flag active | Log shows tests skipped or plugin skipped. | Remove skip flags in mandatory gates; check configs/profiles. |
| Module not selected | Root build does not run the module containing tests. | Check reactor/modules or multi-project task paths. |
| Test compilation skipped | No classes in `test-classes`. | Check `maven.test.skip` or `compileTestJava` configuration. |
| Stale reports | Report exists, yet timestamp does not match the current build. | Cross-check logs and report timestamps; re-run the right task if needed. |

## 18. Designing CI to Catch Misconfigurations

A quality pipeline should not treat zero tests as a default success when the project requires tests.

You can apply:

- Explicitly invoke test tasks or phases in CI.
- In Maven, use `failIfNoTests` on modules that must have tests.
- In Gradle, enable `failOnNoMatchingTests` on filtered test commands.
- Check XML reports to confirm test counts per module or mandatory group.
- Store test reports as pipeline artifacts.
- Separate unit tests and integration tests by task/phase name.
- Do not use skip flags in mandatory pipelines.
- Check profiles, environment variables, and `onlyIf` conditions in the CI environment.
- Perform a smoke check to ensure the pipeline does not accidentally run an empty build.

A pipeline might be divided into:

    compile
       |
       v
    unit tests
       |
       v
    integration tests
       |
       v
    package
       |
       v
    report/test-count gate

Actual ordering depends on the build tool and project workflow. What matters is that each gate has output evidence and clear success criteria.

If a module has no tests by design, document that exception explicitly rather than disabling zero-test checks for the entire build. Test-count checks can be scoped to critical modules or specific test groups.

## 19. Distinguishing "Zero Tests" from "Tests Discovered, All Skipped"

A test suite can be discovered yet execute no test methods due to conditions:

- JUnit has `@Disabled` on the class or method.
- TestNG has `enabled = false`.
- Tests have unmet assumptions.
- Environment conditions or tag filters exclude tests.
- Tests are configured to run only under one profile.

In this case, the number of discovered tests differs from the number of actually executed tests. Reports usually break out `tests`, `skipped`, `failures`, and `errors`. Inspect each metric rather than looking only at the total.

If all tests are disabled or skipped, the pipeline may still fail to provide the desired verification coverage. Verify whether the skip reason is valid in the current environment.

JUnit Jupiter example:

    @Disabled("Waiting for external test environment")
    @Test
    void connectsToService() {
        // test body
    }

This test is discovered but not executed. If the CI environment is already ready while `@Disabled` remains, the configuration or test code may need an update.

## 20. Checklist for Investigating a Build That Ran Zero Tests

When encountering this issue, record the following information:

| Question | Evidence to Look For |
| --- | --- |
| Did the command request tests? | Command line and tasks/phases in logs. |
| Is it the right module? | Module path, reactor summary, or Gradle task path. |
| Are there test sources? | `src/test/java` or custom source set. |
| Did tests compile? | `target/test-classes` or `build/classes/java/test`. |
| Is the framework right? | Annotation imports and test dependencies. |
| Is the engine/provider present? | Runtime test classpath and plugin version. |
| Did discovery filter everything out? | Include/exclude, `--tests`, `-Dtest`, and naming patterns. |
| Is there a skip setting? | `skipTests`, `maven.test.skip`, `onlyIf`, `enabled`, profiles. |
| Did tests actually run? | XML/HTML reports, test counts, and skipped counts. |
| Can the build stay green with zero tests? | `failIfNoTests`, `failOnNoMatchingTests`, and CI test-count gates. |

## 21. Principles for Maintaining Reliable Test Configuration

- Keep tests in the standard source set unless there is a clear reason to change it.
- Name tests according to the plugin's discovery rules or configure explicit includes.
- Use matching annotations, frameworks, and engines.
- Pin Maven Surefire/Failsafe and test plugin versions in the project.
- Configure Gradle `Test` tasks for the framework in use.
- Verify which tasks/phases are actually invoked locally and in CI.
- Avoid default conditions that cause tests to be silently skipped.
- Enable fail-on-zero-tests wherever the project requires tests.
- Read reports to confirm test counts, failures, and skipped tests.
- Retain logs and reports for the exact build run under investigation.

When a build reports zero tests run, determine whether the tool failed to find tests, lacked sources, lacked an engine, filtered them out, skipped them, or was never asked to run them. Each cause requires a different fix. Only when tests are discovered, executed under the intended configuration, and reflected in reports does a build deliver the verification evidence the team expects.
