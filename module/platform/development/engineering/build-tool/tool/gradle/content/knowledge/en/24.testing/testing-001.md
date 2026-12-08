# The Test Task and Its Relationship with test, check, and build in Gradle

## 1. Lesson Objectives

In a Java project using Gradle, developers often run three commands: `./gradlew test`, `./gradlew check`, and `./gradlew build`. These three commands are closely related, yet **not synonymous**. `test` is the task that executes the configured test suite; `check` is the aggregation point for quality verification activities; and `build` is the aggregation point for both artifact creation and verification. Understanding the difference helps avoid situations where CI reports success without running tests, or assuming that invoking `test` has already packaged the application for release.

This lesson belongs to the **Testing** group under the **Gradle Build Tool** topic. The primary examples use **Gradle Kotlin DSL**, Java 17, and JUnit Jupiter (JUnit 5), and can be applied similarly when a project uses Groovy DSL.

After this lesson, you will be able to:

1. Distinguish a `Test`-type task from the lifecycle tasks `test`, `check`, `assemble`, and `build`.
2. Explain the default relationships `check -> test` and `build -> check + assemble` when using the Java plugin, and why these are **task dependencies** rather than a fixed ordering rule between `assemble` and `check`.
3. Create a Java 17 project with JUnit 5, run `test`, `check`, and `build`, and inspect test reports.
4. Identify which task execution path includes `compileTestJava`, `processTestResources`, `testClasses`, and the test classpath.
5. Understand `Test.useJUnitPlatform()`, `testImplementation`, `testRuntimeOnly`, JUnit TestEngine, and Launcher.
6. Run a specific test class or method using `--tests`, use test logging, and filter tags.
7. Explain the behavior when a test fails, a test is skipped, or a task is `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or excluded via `-x test`.
8. Separate the compiler JVM, the Gradle Daemon JVM, and the **forked JVM executing tests**.
9. Integrate an additional test suite into `check` using explicit configuration, rather than assuming Gradle automatically collects every `Test` task.
10. Design appropriate commands for local development and CI, along with how to diagnose test failures.

**Scope:** Describes the default behavior of the Java plugin and Base plugin, plus intentional illustrative configurations. Results in a specific project may vary due to other plugins, custom task dependencies, skip conditions, multi-project setups, or build cache optimizations.

## 2. Distinguishing Test Tasks from Lifecycle Tasks

In Gradle, a **task** is a unit of work belonging to the task graph. A task may have **actions** (compiling, running tests, building a JAR) or merely act as a **lifecycle/aggregation** task—pulling other tasks into the same graph via `dependsOn(...)`.

| Task | Type / Role | Function when using the Java plugin |
| --- | --- | --- |
| `compileJava` | `JavaCompile` | Compiles production Java sources |
| `processResources` | `ProcessResources`/`Copy` | Copies resources of the `main` source set |
| `classes` | Lifecycle | Prepares main classes/resources |
| `jar` | `Jar` | Creates a JAR from production outputs |
| `compileTestJava` | `JavaCompile` | Compiles test Java sources |
| `processTestResources` | Copy | Prepares test resources |
| `testClasses` | Lifecycle | Prepares test classes/resources |
| `test` | **`Test`** | Executes tests with the configured framework/launcher and classpath |
| `check` | **Lifecycle** | Runs verification tasks attached to it; by default the Java plugin attaches `test` |
| `assemble` | **Lifecycle** | Produces artifacts; by default the Java plugin attaches `jar` |
| `build` | **Lifecycle** | Combines `assemble` and `check` |
| `clean` | `Delete` (from Base plugin) | Cleans build outputs; does not automatically run before every build |

**Key takeaway:** `test` is an executable task with test classes, a runtime classpath, and test results. `check` and `build` usually **do not run test logic via their own task actions**; they select dependent tasks to execute.

The lifecycle tasks `assemble`, `check`, and `build` are provided by the Base plugin, and the Java plugin adds default relationships. For a project that only applies the Base plugin without a Java testing setup, you must not assume a `test` task exists.

### 2.1. Question: “Does running check run test?”

**Yes, by default when applying the Java plugin**, because the Java plugin declares `check` as depending on `test`. However, tests might have no sources or be disabled, execution conditions might not be satisfied, or the user might have excluded the task via `-x test`.

Therefore, “`check` was executed” **does not necessarily mean** N tests actually ran. To confirm quality, you need to inspect test reports, executed test counts, and CI policy.

### 2.2. Question: “Does running build run test?”

**Usually yes**, because `build` depends on `check` and `assemble`, and `check` depends on `test`. By default, a failing test causes `test` to fail and causes `check`/`build` to fail along the task graph.

However, some plugins may alter dependencies, or the command `./gradlew build -x test` intentionally excludes tests. Thus, you cannot treat the task name `build` as an absolute guarantee without checking the graph and settings.

## 3. Default Task Graph: test, check, assemble, build

A minimal illustration for a project with the Java plugin:

~~~text
:build                      (lifecycle)
  |
  +-- :assemble             (lifecycle)
  |     |
  |     +-- :jar             (produces JAR)
  |           |
  |           +-- :classes
  |                 +-- :compileJava
  |                 +-- :processResources
  |
  +-- :check                (lifecycle)
        |
        +-- :test           (Test-type task)
              |
              +-- :testClasses
              |     +-- :compileTestJava
              |     +-- :processTestResources
              |
              +-- test runtimeClasspath
                    includes production outputs, test classes,
                    and test dependencies
~~~

This diagram illustrates **dependency relationships**, not an exact promise of the task list or log printing order across all Gradle versions. Tasks with `NO-SOURCE` may be marked accordingly. Plugins that add compile/resource/verification/packaging tasks may make the graph larger.

### 3.1. Important Rules

- `test` requires **compiled test classes** and the artifacts on the test runtime classpath. Gradle automatically determines which classpath producers must run first.
- `check.dependsOn(test)` by Java plugin convention.
- `assemble.dependsOn(jar)` by Java plugin convention.
- `build.dependsOn(assemble, check)` by the Base plugin.
- `build` does not necessarily run `assemble` and **then** `check`. If the two branches are independent, Gradle may choose the order or run them in parallel depending on the task graph, `--parallel`, and plugins.
- A task appearing in both branches is not executed twice in the same invocation simply because multiple dependency paths lead to it.

Do not confuse `dependsOn` with `mustRunAfter`/`shouldRunAfter`: `dependsOn` **brings the dependent task into the graph**; `mustRunAfter` and `shouldRunAfter` only specify **ordering when the tasks are already in the graph**, without pulling new tasks in.

### 3.2. What Happens When Running Each Command?

| Command | Work by Java plugin convention | What should not be assumed by default |
| --- | --- | --- |
| `./gradlew test` | Compiles required sources/tests and runs the `Test` task | Does not necessarily produce the final JAR or run all quality checks |
| `./gradlew check` | Runs `test` along with verification tasks attached to `check` | Does not necessarily package the JAR |
| `./gradlew assemble` | Produces artifacts such as the JAR | Does not necessarily run tests |
| `./gradlew build` | Produces artifacts and runs verification tasks | Does not guarantee every non-default test suite is attached to `check` |
| `./gradlew clean build` | Cleans outputs then rebuilds a full build | Does not wipe caches/downloads completely; also does not replace actual test verification |
| `./gradlew build -x test` | Runs build while **excluding the test task** | Does not qualify the build as having passed unit tests |

The sections below illustrate this with real code so learners can verify it themselves.

## 4. Complete Java 17 Project Example with JUnit 5

Create a simple Java project with a `Calculator` class and a unit test suite. We will run `test`, `check`, `assemble`, and `build` in turn, then observe the task graph and reports.

### 4.1. Project Structure

~~~text
test-lifecycle-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           ├── Calculator.java
│   │           └── Main.java
│   └── test/
│       └── java/
│           └── demo/
│               └── CalculatorTest.java
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

This lab requires a **valid Gradle Wrapper**. If a brand-new project does not yet have a Wrapper, generate the Wrapper using your environment's standard procedure before running `./gradlew`. JDK 17 must be available or provisioned for the Java toolchain, along with access to an allowed repository to download JUnit.

### 4.2. settings.gradle.kts

~~~kotlin
rootProject.name = "test-lifecycle-demo"
~~~

### 4.3. Complete build.gradle.kts

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // BOM coordinates versions across JUnit modules.
    testImplementation(platform("org.junit:junit-bom:5.10.2"))

    // JUnit Jupiter API + engine via the aggregate module.
    testImplementation("org.junit.jupiter:junit-jupiter")

    // Launcher declared explicitly on the test runtime classpath.
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    // Enable JUnit Platform to discover/run JUnit Jupiter tests.
    useJUnitPlatform()

    // While verifying the example, display test events.
    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

**Explanation:**

1. The Java plugin creates the `main` and `test` source sets, the `compileJava`, `compileTestJava`, and `test` tasks, and related lifecycle tasks.
2. `testImplementation` is used for the compile/runtime classpath of test sources; it does not push JUnit into the production JAR.
3. `platform("org.junit:junit-bom:5.10.2")` adds BOM constraints to select compatible versions of JUnit modules.
4. `org.junit.jupiter:junit-jupiter` is an aggregate dependency providing the required JUnit Jupiter modules, including the corresponding test engine.
5. Having `junit-platform-launcher` on `testRuntimeClasspath` avoids relying on Gradle's internal launcher dependencies; this is especially important with modern Gradle versions.
6. `useJUnitPlatform()` selects the framework runner for the `Test` task. Do not add JUnit dependencies and forget to configure the test framework.
7. `testLogging.events(...)` displays pass/skip/fail according to logging settings; **it does not affect whether tests are executed or assertion results**.

JUnit version `5.10.2` is an **illustrative version**, not a claim that it is the latest or default version recommended for production releases. You do not need a BOM if the project already uses an equivalent version alignment mechanism.

### 4.4. src/main/java/demo/Calculator.java

~~~java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

This class has no external dependencies; it takes two integers and returns their sum.

### 4.5. src/main/java/demo/Main.java

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
            "2 + 3 = " + Calculator.add(2, 3)
        );
    }
}
~~~

### 4.6. src/test/java/demo/CalculatorTest.java

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {

    @Test
    void addsTwoPositiveNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void addsNegativeNumbers() {
        assertEquals(-1, Calculator.add(-3, 2));
    }

    @Test
    void addingZeroKeepsValue() {
        assertEquals(7, Calculator.add(7, 0));
    }
}
~~~

These are three unit tests with real assertions, not three `println` statements simulating tests. Each method has the `@Test` annotation so JUnit Jupiter discovers it.

### 4.7. Running the Tests

macOS/Linux:

~~~bash
./gradlew clean test --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean test --console=plain
~~~

**Expected result:** After compilation, Gradle executes 3 test methods successfully and generates test result files and an HTML report. The log may include task lines for `compileJava`, `compileTestJava`, and `test`; with `testLogging`, you may see each test name and `PASSED` status.

However, **there is no single fixed Gradle stdout snippet** across all versions, shells, and environments. `CalculatorTest` does not print to `System.out`; what needs to be verified is **3 tests, 0 failures, 0 errors** in the test report.

### 4.8. Running Java Main Standalone and Comparing Stdout

The Java plugin does not create a `run` task by default like the Application plugin does. After compiling production classes:

~~~bash
./gradlew classes --console=plain
java -cp build/classes/java/main demo.Main
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat classes --console=plain
java -cp build\classes\java\main demo.Main
~~~

**Exact stdout of the Java program:**

~~~text
2 + 3 = 5
~~~

This clearly separates two jobs: `classes` **compiles sources**, while `test` **runs JUnit assertions**. The stdout line from `Main` does not prove that the three unit tests ran; to verify tests, you must run `test` and read the report.

### 4.9. Compiling Plain Java with JDK 17

Because `Calculator` and `Main` do not depend on JUnit, you can also run:

~~~bash
mkdir -p out
javac -encoding UTF-8 -d out \
  src/main/java/demo/Calculator.java \
  src/main/java/demo/Main.java
java -cp out demo.Main
~~~

The command prints `2 + 3 = 5`. To compile `CalculatorTest` with plain `javac`, you also need the JUnit JARs on the compile/runtime classpath and the JUnit Platform launcher; you **cannot** run JUnit tests simply with `java demo.CalculatorTest`. Gradle handles those dependencies and the launcher for you.

## 5. Using the Same Project to Compare test, check, and build

Keep the files from Section 4 and run the following commands in order.

### 5.1. Only test

~~~bash
./gradlew test --console=plain
~~~

Main work: prepares test classes, resolves the runtime classpath, and runs the `Test` task when needed. A subsequent run may be `UP-TO-DATE`, because sources and task inputs have not changed.

### 5.2. Check

~~~bash
./gradlew check --console=plain
~~~

Under the Java plugin, `check` depends on `test`; therefore Gradle includes `test` in the graph. However, if `test` just succeeded with unchanged inputs, the task may show `UP-TO-DATE` or `FROM-CACHE`, and does not necessarily re-execute the test process.

Do not think of `check` as “always re-run all tests”; it is **lifecycle aggregation**.

### 5.3. Assemble

~~~bash
./gradlew assemble --console=plain
~~~

Under the Java plugin, `assemble` pulls in `jar`. Check the JAR file, usually at:

~~~text
build/libs/test-lifecycle-demo.jar
~~~

The actual name may include the project version or `archiveFileName` configuration if the project changes it. **Assemble has no default requirement to run `test`.**

### 5.4. Build

~~~bash
./gradlew build --console=plain
~~~

Under the Base/Java plugins, `build` pulls in both `assemble` and `check`, so by convention it includes producing the JAR and running test verifications.

If you want to observe **every task action being re-executed** in the lab:

~~~bash
./gradlew clean build --console=plain
~~~

`clean` deletes build outputs in the project; Gradle can still use the dependency cache and other caching mechanisms. A “clean build” does not mean re-downloading every dependency from the internet.

### 5.5. Viewing the Task Graph Without Running Task Actions

~~~bash
./gradlew build --dry-run --console=plain
~~~

`--dry-run` shows which tasks are in the planned task graph, usually printing tasks as `SKIPPED` because **actions are not executed**. It does not check assertions and does not prove tests pass.

**Differences to remember:**
- `--dry-run`: does not execute task actions.
- `--test-dry-run`: a `Test` task mode simulating selection/execution per the Gradle Test API and generating simulated test reports; does not run test case bodies.
- `--tests`: filters tests while still executing the selected tests.

Do not use `--dry-run` in a CI stage to prove that code has been tested.

## 6. When a Test Fails, How Do check and build React?

To test this, temporarily change one assertion in `CalculatorTest`:

~~~java
@Test
void addsTwoPositiveNumbers() {
    assertEquals(6, Calculator.add(2, 3));
}
~~~

`Calculator.add(2, 3)` returns **5**, so this test **fails** when it is actually executed.

Run:

~~~bash
./gradlew clean test --console=plain
~~~

Expected result:

1. `compileJava` and `compileTestJava` can succeed.
2. The `test` task runs JUnit and sees expected 6 but actual 5.
3. `:test` is marked **FAILED** by default.
4. Gradle returns a **non-zero exit code**.
5. Test reports contain failure details and a stack trace.

If you run:

~~~bash
./gradlew clean check --console=plain
~~~

then `check` does not complete successfully because its dependent task `test` failed.

If you run:

~~~bash
./gradlew clean build --console=plain
~~~

then `build` also fails. Tasks in the `assemble` branch may or may not have completed at the time of failure, depending on task scheduling. **Do not infer that the `jar` task definitely did not run just because `test` failed**, or vice versa.

**Restore the assertion `assertEquals(5, ...)`** after the experiment so the three unit tests pass again.

### 6.1. What Does Gradle Continue When a Task Fails?

By default, Gradle stops remaining ineligible tasks after a failure. With:

~~~bash
./gradlew build --continue --console=plain
~~~

Gradle attempts to run **other tasks that do not depend on the failed task**, and then still returns a build failure. `--continue` is useful when you want to collect multiple errors in a single CI run; it **does not turn a test failure into success**.

### 6.2. What Does `ignoreFailures` Mean?

You can configure the `Test` task:

~~~kotlin
tasks.test {
    ignoreFailures = true
}
~~~

This snippet is only to **explain the risk**, and should not be applied to CI that requires tests to pass. When enabled, Gradle can continue the build and report success at the task/build level even when test cases fail; test reports still record the failures.

If your team needs a quality gate, keep `ignoreFailures = false` (the default) or an equivalent policy. `test`/`check`/`build` are only trustworthy when they are not turned into “ignore failures”.

### 6.3. `-x test` Is Not a Passing Test Run

~~~bash
./gradlew build -x test
~~~

`-x`/`--exclude-task` excludes `test` from the task graph, and may exclude dependencies that only serve `test` if no other task needs them. This is not a `SKIPPED` test result in the sense of each test method being skipped; rather, **the task was not selected to run**.

Use it for intentional fast development loops; **never call the output of this command a build that has passed unit tests**.

## 7. Configuring the Test Task in Gradle Kotlin DSL

In a Java plugin project, you can configure it directly:

~~~kotlin
tasks.test {
    useJUnitPlatform()

    maxHeapSize = "512m"

    systemProperty("demo.profile", "test")

    testLogging {
        events("passed", "skipped", "failed")
        showStandardStreams = true
    }
}
~~~

This is an **extension snippet** for the `build.gradle.kts` of the project in Section 4, not a standalone script file.

- `useJUnitPlatform()`: runs test engines on JUnit Platform.
- `maxHeapSize`: limits the heap for the **JVM running tests**, not the Gradle Daemon.
- `systemProperty`: provides a Java system property to the test process.
- `testLogging`: configures what is written to the console. `showStandardStreams = true` lets you view the test's stdout/stderr streams (which can be very noisy).
- If tests use resources, environment variables, or external services, you must configure them separately; Gradle does not automatically spin up databases for integration tests.

### 7.1. Configuring All Test Tasks

If the build has multiple test suites:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"

    testLogging {
        events("failed", "skipped")
    }
}
~~~

`configureEach` is a lazy configuration approach; `Test` tasks created later will also receive this policy.

**Distinguish clearly:** `tasks.test {}` only configures the default task named `test`; `withType<Test>().configureEach` configures **every task of type `Test`** in the project, including `integrationTest` if it has that type.

### 7.2. The Test JVM Is a Separate Process

Gradle normally runs tests in a **forked** JVM, independent of the Gradle Daemon. This prevents classpath pollution and allows separate memory/JVM arguments configuration:

~~~kotlin
tasks.test {
    maxHeapSize = "1g"
    jvmArgs("-Dfile.encoding=UTF-8")
    systemProperty("app.mode", "test")
}
~~~

This configures the **test runtime JVM**. It **does not change** `JavaCompile.options.compilerArgs`, does not change Java source encoding, and does not change `org.gradle.jvmargs` for the Daemon.

When tests rely on the default charset, consider the behavior of the JDK version and operating system; for file I/O requiring reproducibility, pass the charset explicitly in code instead of relying solely on `-Dfile.encoding`.

### 7.3. Tuning the Fork Count

~~~kotlin
tasks.test {
    maxParallelForks = 2
    forkEvery = 0
}
~~~

- `maxParallelForks=2`: allows up to two test JVM processes to run concurrently for the `Test` task (when enough test classes exist).
- `forkEvery=0`: imposes no maximum number of test classes before replacing the JVM process under this option.
- Increasing parallel forks can reduce runtime but cause race conditions when tests share files, databases, ports, or external shared state.

Do not set forks higher than the CPU/RAM allocated in CI. For tests needing temporary file isolation, Gradle provides the `org.gradle.test.worker` system property to distinguish worker processes when appropriate.

### 7.4. Fail-fast

Some `Test` tasks support:

~~~kotlin
tasks.test {
    failFast = true
}
~~~

When a failure occurs, the `Test` task attempts to stop early instead of running all remaining tests. Reports only include tests that actually ran. This is a trade-off between fast feedback and collecting all failures.

You can use the `--fail-fast` CLI flag for supported `Test` tasks. For CI that needs a complete report of all failures, keep the default `failFast = false`.

## 8. Dependencies of the Test Task

When using the Java plugin, Gradle creates common configurations:

| Configuration | Role |
| --- | --- |
| `implementation` | Dependencies of production sources |
| `testImplementation` | Dependencies needed to compile and run tests |
| `testCompileOnly` | Dependencies used only at test compile time |
| `testRuntimeOnly` | Dependencies needed only when running tests |
| `testCompileClasspath` | Resolvable compile classpath for tests |
| `testRuntimeClasspath` | Resolvable runtime classpath for tests |

Project test code can normally access production classes and dependencies because the Java plugin sets up the source sets and classpaths. Test libraries like JUnit do not need to be placed in production `implementation`.

### 8.1. Why `testRuntimeOnly` for JUnit Launcher?

In modern Gradle 9, you should not rely on the test runtime classpath accidentally receiving the launcher from Gradle's internal dependencies. If using JUnit Jupiter:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

JUnit Jupiter includes the necessary API and engine; the launcher is required on the test runtime. The BOM sets version constraints for JUnit modules. If a project uses the Test Suite DSL, the **suite's** `useJUnitJupiter()` configures framework dependencies and the `Test` task via a different mechanism; do not mix the two approaches unintentionally.

### 8.2. How to Inspect the Runtime Classpath

~~~bash
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

If Gradle reports that it cannot find a test engine or launcher class, inspect the dependency graph, repositories, and versions before adding arbitrary dependencies.

### 8.3. Unit Tests and Integration Tests Need Different Dependencies

Unit tests are usually fast and do not need the network. Integration tests may need database containers, messaging services, fixtures, and different timeouts. Do not put all integration tests into `src/test` hoping the `test` task will classify them properly, or create a new `Test` task while forgetting its source set and runtime classpath.

Gradle provides the JVM Test Suite plugin to model distinct test groups; see Section 12.

## 9. Running Only One Test Class or One Method

In the lab, you can run:

~~~bash
./gradlew test --tests demo.CalculatorTest --console=plain
~~~

Run only a specific method:

~~~bash
./gradlew test \
  --tests demo.CalculatorTest.addsTwoPositiveNumbers \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat test --tests demo.CalculatorTest.addsTwoPositiveNumbers --console=plain
~~~

When you have multiple patterns, you can pass multiple `--tests` flags. Filters declared in the build script (if any) can still restrict the test set. Do not use an overly broad command-line selection and assume the entire suite was verified.

### 9.1. Filtering in the Build Script

~~~kotlin
tasks.test {
    filter {
        includeTestsMatching("demo.CalculatorTest")
    }
}
~~~

This fixes the filter for `test` runs, even when invoked via `check`/`build`. If you only want a quick run while debugging, **prefer `--tests` on the command line** instead of committing a filter that prevents CI from running other tests.

### 9.2. Filtering by JUnit Tags

An example when a test method has `@Tag("fast")`:

~~~java
package demo;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class TaggedExampleTest {
    @Test
    @Tag("fast")
    void aFastTest() {
        org.junit.jupiter.api.Assertions.assertTrue(true);
    }
}
~~~

In the `Test` task:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("fast")
    }
}
~~~

When using a tag filter, only JUnit tests matching the tags are executed. Do not keep `includeTags("fast")` in the main build configuration if the team expects `build` to cover all tests.

### 9.3. The “No tests found for given includes” Error

If a user runs `--tests demo.UnknownTest` and no test matches, Gradle can fail with “No tests found for given includes” rather than assuming the tests passed. Check the package/class/method, JUnit version, and test discovery.

Do not disable the no-tests-found check in CI just to get a green status; running no tests must be distinguished from running and passing.

## 10. Test Reports, XML, and HTML: Verifying What Actually Ran

With the common default configuration of the Gradle `Test` task, reports are located at:

~~~text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        ├── TEST-demo.CalculatorTest.xml
        └── binary/
~~~

These paths are **default patterns** for the `test` task and may differ if the project changes `reporting.baseDirectory`, `java.testResultsDir`, or report/output paths.

- **HTML:** opened by readers to inspect test counts, durations, failures, and stack traces.
- **JUnit-compatible XML:** parsed by CI servers (Jenkins, GitLab, GitHub Actions via third-party actions, etc.) to display results.
- **Binary results:** used by Gradle for report generation and aggregation.

### 10.1. Do Not Judge Results Based Solely on BUILD SUCCESSFUL

`BUILD SUCCESSFUL` indicates that the tasks executed for that invocation succeeded according to Gradle policy. It **does not tell you** how many test methods ran, or whether the `test` task was `NO-SOURCE`, excluded via `-x test`, or configured with `ignoreFailures=true`.

For a trustworthy quality gate, CI should verify:

1. The appropriate test tasks were selected.
2. At least the expected number of tests ran, or an appropriate missing-tests detection mechanism is in place.
3. XML/HTML reports show 0 failures and 0 errors.
4. No temporary skip/filter flags exist on the release pipeline.
5. Important non-default test suites are attached to `check`.

### 10.2. Why Doesn't Test Stdout Appear Automatically?

Gradle may capture the test's `System.out`/`System.err` for reports instead of always printing to the console. If a test intentionally prints diagnostics:

~~~kotlin
tasks.test {
    testLogging {
        showStandardStreams = true
    }
}
~~~

Enable this only when needed because output can be noisy, slow, or contain sensitive data. Never print credentials or customer data with `println` in tests.

### 10.3. Reports of Other Test Suites

For an `integrationTest` task, reports are typically in a separate path such as `build/reports/tests/integrationTest/index.html`. Do not look at `build/reports/tests/test/index.html` and conclude integration tests did not run when that task has its own report.

In a multi-project build, the corresponding paths are located under `module-name/build/...`.

## 11. Test Tasks Can Be UP-TO-DATE, FROM-CACHE, or NO-SOURCE

Gradle tracks the inputs and outputs of a `Test` task, including test classes, the classpath, and configured properties marked as inputs. An invocation does not necessarily launch a test JVM if unnecessary.

| Task Status | Interpretation | Can we conclude the 3 tests just re-ran? |
| --- | --- | --- |
| No suffix, task executed | The `Test` task executed its actions in the current run | Usually yes, though check the report |
| `UP-TO-DATE` | Task outputs/inputs are still valid according to Gradle | No, Gradle reused local outputs |
| `FROM-CACHE` | Restored outputs from a valid build cache | No, test bodies did not necessarily run |
| `NO-SOURCE` | No valid test classes/sources found | No, there may be no tests yet |
| `SKIPPED` | Task was skipped due to a condition/`onlyIf` or another mode | No |
| `FAILED` | Test task or test process failed | Some or many tests may have run; inspect the report |

Gradle can restore test results from the cache when matching inputs and policy allow; for integration tests depending on a continuously changing database/network, configure appropriate inputs/outputs and caching policies rather than blindly trusting the cache.

### 11.1. `clean test` Differs from `--rerun-tasks`

~~~bash
./gradlew clean test --console=plain
~~~

deletes build outputs before testing (and may still use the build cache depending on configuration).

~~~bash
./gradlew test --rerun-tasks --console=plain
~~~

requests that selected tasks re-execute instead of being treated as up-to-date; it does not need to delete all build artifacts.

If the goal is to diagnose the real test process and bypass the cache, you can combine appropriate options such as `--no-build-cache` depending on policy. Do not force developers to re-run the entire test suite on every invocation when Gradle can reuse valid results.

### 11.2. Tests Without Sources

If a project has no `src/test/java` or no valid test classes, `test` may be `NO-SOURCE`/skipped. `check` and `build` can still complete successfully because there are no actual tests to fail.

Do not treat this as a Gradle bug; if a project **must have tests**, add a test-count/coverage policy or a CI check to detect modules missing tests.

### 11.3. Tests Marked @Disabled or @Ignore

JUnit provides mechanisms to skip test methods or classes via `@Disabled` or equivalents. When many tests are disabled, the `test` task can succeed while test quality drops. Test reports should display the skipped count; review the ratio and reasons for disabled tests.

## 12. Adding integrationTest with the JVM Test Suite Plugin

Default unit tests are part of `check`, whereas an additional suite does **not automatically** become a dependency of `check`. In modern Gradle, the Java plugin integrates the JVM Test Suite plugin, providing the `testing` extension and a built-in suite named `test`.

Why do we need another suite?

- Unit tests use mocks and run fast.
- Integration tests may interact with multiple modules, databases, or network sandboxes.
- Functional/E2E tests may be slow and fit only in a dedicated CI stage.
- Each suite has different dependencies, source directories, timeouts, and reporting.

### 12.1. Alternative Configuration Example for a Java Project

This is an **additional configuration snippet** requiring a project that already applies the Java plugin, with appropriate test sources. If used instead of the JUnit declaration in Section 4, choose **one clear mechanism** to manage framework dependencies rather than copying both unchecked.

~~~kotlin
import org.gradle.api.plugins.jvm.JvmTestSuite

testing {
    suites {
        val unitTestSuite = named<JvmTestSuite>("test") {
            useJUnitJupiter()
        }

        register<JvmTestSuite>("integrationTest") {
            // Use JUnit Jupiter for the separate suite.
            useJUnitJupiter()

            dependencies {
                // The new suite needs a dependency on production code.
                implementation(project())
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(unitTestSuite)
                    }
                }
            }
        }
    }
}

// Important effect: attach the additional suite to the check lifecycle.
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

This approach relies on the JVM Test Suite model; you can use the task name `integrationTest` on the CLI. At the suite level, `useJUnitJupiter()` adds framework dependencies/engine and configures the `Test` task according to suite conventions. Do not confuse it with `tasks.test { useJUnitPlatform() }`, which only selects the framework on the `Test` task without **automatically adding all dependencies**.

### 12.2. Integration Test Source and Java Example

With a suite named `integrationTest`, the conventional source directory is:

~~~text
src/integrationTest/java/demo/CalculatorIntegrationTest.java
~~~

Contents:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorIntegrationTest {

    @Test
    void combinedOperationsUseProductionCode() {
        int first = Calculator.add(1, 2);
        int second = Calculator.add(first, 4);
        assertEquals(7, second);
    }
}
~~~

This test illustrates the source set and dependency on a production class without needing an external database. In real projects, integration tests typically need additional environments or resources. Do not treat one simple test as sufficient proof of a large system's integration.

### 12.3. Running Commands

~~~bash
./gradlew integrationTest --console=plain
./gradlew check --console=plain
./gradlew build --console=plain
~~~

After adding `dependsOn(testing.suites.named("integrationTest"))`:

- Invoking `integrationTest` runs only that suite along with its required dependencies.
- Invoking `check` runs the built-in `test` **and** `integrationTest`.
- Invoking `build` runs `check` (including both suites) **along with** assemble tasks.
- `shouldRunAfter(unitTestSuite)` orders them when both suites are present, without pulling `test` into the graph if only `integrationTest` is invoked.

### 12.4. shouldRunAfter Is Not dependsOn

~~~kotlin
testTask.configure {
    shouldRunAfter(unitTestSuite)
}
~~~

This is merely a **preferred ordering** constraint when both tasks are in the graph. It does not force `integrationTest` to depend directly on `test`. The `check.dependsOn(testing.suites.named("integrationTest"))` relationship is what actually **pulls integration tests into check**.

Use `shouldRunAfter` instead of `mustRunAfter` when you want Gradle to retain scheduling flexibility, provided the order is not strictly required for system correctness.

### 12.5. Characteristics of Extra Suites

An extra suite **does not automatically have a production dependency** like the built-in `test` suite, so `implementation(project())` is needed in suite dependencies to access the project's main output and API.

By default, an extra suite follows framework and source set conventions; if the environment requires a specific framework version, declare it explicitly and review the graph. The JVM Test Suite API is still marked **incubating** by Gradle; check the DSL against your Gradle Wrapper before adopting it in long-term convention plugins.

## 13. What If You Don't Use the JVM Test Suite Plugin?

Another approach is to manually create a source set and a `Test` task:

1. Create a source set, e.g. `intTest`.
2. Declare dependencies for `intTestImplementation` and `intTestRuntimeOnly`.
3. Configure the compile and runtime classpaths properly.
4. Register a `Test` task with `testClassesDirs`, `classpath`, and `useJUnitPlatform()`.
5. Attach that task to `check` if you want it to run during a full build.

A **model snippet** illustrating the task step (assuming `intTest` has already been created and configured):

~~~kotlin
import org.gradle.api.tasks.testing.Test

val intTestSourceSet = sourceSets.named("intTest")

val integrationTest = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = intTestSourceSet.get().output.classesDirs
    classpath = intTestSourceSet.get().runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTest)
}
~~~

**This snippet is not a standalone `build.gradle.kts` file**: it requires the Java plugin, the `intTest` source set to exist, and dependencies plus the test engine to be configured accordingly. In Gradle 9+, a custom `Test` task is not configured by default to use the built-in `test` source set; `testClassesDirs` and `classpath` must be set explicitly.

For new projects, **prefer the JVM Test Suite plugin** when incubating features are permitted. The manual pattern is mainly useful for understanding the key inputs of a `Test` task.

### 13.1. Why Can't You Create an Empty `tasks.register<Test>`?

A custom `Test` task does not know which classes are compiled or which libraries are on the runtime classpath unless you configure them. Simply setting `useJUnitPlatform()` does not make it discover a source set automatically.

Similarly, `tasks.register<Test>("integrationTest")` **does not automatically attach itself to `check`**; that is an independent step that must be expressed with `dependsOn(...)`.

## 14. Adding Other Verification Tasks to check

`check` is not just for JUnit. If you use Checkstyle, PMD, SpotBugs, or policy checks, plugins can attach those tasks to the `check` lifecycle. Actual configuration depends on the plugin.

You can also create a non-Test verification task. Minimal illustrative example:

~~~kotlin
val verifyProjectRules = tasks.register("verifyProjectRules") {
    group = "verification"
    description = "Checks a simple project policy."

    doLast {
        val expected = "test-lifecycle-demo"
        require(project.name == expected) {
            "Project name must be $expected"
        }
    }
}

tasks.named("check") {
    dependsOn(verifyProjectRules)
}
~~~

**This is a wiring example**, not a production-value quality check. In real builds, write validation tasks with explicit inputs/outputs and avoid accessing `project` inside task actions if Configuration Cache / Isolated Projects compatibility is required. A dedicated plugin or convention task is usually more appropriate.

### 14.1. Do Not Attach Everything to `build` Arbitrarily

If you want to add an **artifact-producing** task, attach it to `assemble`. If you want to add **validation**, attach it to `check`. `build` already depends on both, so there is no need to call `build.dependsOn(...)` arbitrarily for every task.

Logical pattern:

~~~text
New JAR/package producer  -> assemble
New verification task     -> check
Both together             -> build
~~~

This keeps `check` usable as a quality gate without forcing artifact creation, and keeps `assemble` usable for fast packaging during development loops.

## 15. JaCoCo and Quality Gates Do Not Work Automatically as Imagined

If you apply the JaCoCo plugin:

~~~kotlin
plugins {
    java
    jacoco
}
~~~

Gradle adds the `jacocoTestReport` and `jacocoTestCoverageVerification` tasks according to the plugin's conventions.

**However, do not infer** that simply running `./gradlew build` generates a fresh HTML coverage report or enforces a coverage threshold.

Under Java/JaCoCo conventions:

- `test` can collect coverage execution data when JaCoCo is applied.
- `jacocoTestReport` **does not automatically depend on `test`** by default.
- `jacocoTestCoverageVerification` **is not a dependency of `check` by default**.
- To enforce coverage in CI, you must define the rules and the corresponding task relationships.

Example wiring for the report:

~~~kotlin
tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
}
~~~

This is an **extension snippet** for a build that already applies `jacoco`. `finalizedBy` runs the report task after the test task when `test` is selected; `dependsOn(test)` ensures invoking the report directly prepares test results. Details of report generation when tests fail depend on outputs and the plugin. Do not treat an empty report or `NO-SOURCE` tests as passing coverage.

If you want a coverage threshold to fail `check`, configure `jacocoTestCoverageVerification` with violation rules and attach it explicitly to `check`; do not assume applying the plugin alone is enough.

## 16. Multi-Project Builds: Task Names Are Scoped

With a multi-module project:

~~~text
root/
├── settings.gradle.kts
├── core/
│   └── build.gradle.kts
├── api/
│   └── build.gradle.kts
└── app/
    └── build.gradle.kts
~~~

And Settings:

~~~kotlin
rootProject.name = "multi-project-demo"

include(":core", ":api", ":app")
~~~

Gradle task paths have a module prefix:

~~~text
:core:test
:api:test
:app:test
:core:check
:api:check
:app:check
:app:build
~~~

The command:

~~~bash
./gradlew :app:test
~~~

targets the **`test` task of the `app` project**, plus any prerequisites needed from dependent modules. It **does not automatically mean running `:core:test` and `:api:test`**. If `app` depends on `core`, Gradle may run `:core:compileJava` or `:core:jar` to provide the artifact, which does not prove `core` unit tests ran.

The command:

~~~bash
./gradlew :app:build
~~~

targets the `build` lifecycle of `app` and its task dependencies. If CI needs tests/quality gates for **all modules**, use appropriate task selection, such as `./gradlew build` from the root in a multi-module convention or a declared aggregate task.

**Inspect the actual task paths**, because how `gradle build` from the root selects matching task names across subprojects depends on the multi-project structure and invocation context.

### 16.1. Modules Without the Java Plugin

A subproject without the Java plugin will not have the same set of `test`, `compileTestJava`, and `jar` tasks as a Java project. Do not write scripts iterating over every module assuming `:module:test` exists.

### 16.2. Test Reports Live Under Each Module's Build Directory

~~~text
core/build/reports/tests/test/index.html
app/build/reports/tests/test/index.html
~~~

Do not open the root `build/reports/tests/test` and conclude all modules have results.

## 17. Groovy DSL Equivalent

In a project using `build.gradle` Groovy DSL, the JUnit Jupiter configuration pattern is:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'skipped', 'failed'
    }
}
~~~

With the three Java source files from Section 4, the commands `gradlew test`, `gradlew check`, and `gradlew build` have the same task graph meaning. Do not keep both `build.gradle` and `build.gradle.kts` in the same project.

### 17.1. Groovy: Attaching Custom Verification to check

~~~groovy
tasks.register('verifyProjectRules') {
    group = 'verification'
    doLast {
        assert project.name == 'test-lifecycle-demo'
    }
}

tasks.named('check') {
    dependsOn tasks.named('verifyProjectRules')
}
~~~

This is a wiring demo, not production-ready validation, and Configuration Cache compliance should be reviewed before applying it to large projects.

## 18. CI: Choosing test, check, or build?

There is no single right command for every stage. Here is how to reason based on required outputs.

| Stage | Common Command | Reason |
| --- | --- | --- |
| Dev editing a unit test | `./gradlew test --tests ...` | Fast feedback on the exact test being edited |
| Dev running all unit tests | `./gradlew test` | No JAR packaging needed when only verifying logic |
| PR verification | `./gradlew check` | Includes unit tests and quality gates attached to `check` |
| PR full build | `./gradlew build` | Both produces artifacts and runs checks |
| Release pipeline | `./gradlew clean build` plus release-specific checks | Produces artifacts and verifies test/quality gates before publishing |
| Quick packaging | `./gradlew assemble` | Produces artifacts; **not sufficient to claim tests pass** |
| Task graph diagnosis | `./gradlew build --dry-run` | Inspects selected tasks without executing tests |

In real CI, **the command is only part of the policy**, not a substitute for checking results. If the team requires integration tests, security scans, static analysis, or coverage, attach them explicitly to `check` or add dedicated stages intentionally.

### 18.1. A Simple CI Shell Snippet

~~~bash
set -e

./gradlew --version
./gradlew clean build --console=plain
~~~

If a unit test fails, a non-zero exit code causes the shell job to fail. CI should retain and publish XML/HTML reports per policy, but does not need to run `test` immediately followed by `build` for the same test set: `build` already pulls `check` -> `test` by convention.

### 18.2. Running test and build in the Same Gradle Invocation

~~~bash
./gradlew test build --console=plain
~~~

This is usually redundant with the Java plugin because `build` already depends on `test`, though Gradle will not execute `test` twice in the **same task graph** just because it was requested both directly and indirectly. It can be simplified to `./gradlew build` unless there is a special reason.

### 18.3. Never Let `-x test` Slip Into Release Pipelines

`./gradlew build -x test` can be useful when a developer only checks packaging in a quick loop. However, if this command is copied into release CI, an artifact could be released **without a unit test gate**. Audit CI commands and rules regarding skipped tests.

### 18.4. CI Fails While Developer's Local Machine Passes

Common causes:

- Different JDK toolchain, locale, or timezone.
- Different test runtime classpath or repositories.
- Tests sharing files, ports, or databases causing race conditions.
- Different `maxParallelForks` or worker counts.
- Tests depending on uncontrolled time/clock/network.
- Gradle cache preventing local re-execution while CI runs on a clean worker.
- A test suite not attached to `check` in another environment or plugin version.

Do not start with `ignoreFailures=true` or disabling tests; reproduce with `clean test`, inspect reports, and control the environment.

## 19. Common Misconceptions About the Test Lifecycle

| Misconception | Reality | How to Handle |
| --- | --- | --- |
| `test`, `check`, and `build` are three names for the same task | One `Test` task + two lifecycle aggregators | Inspect `dependsOn` and `--dry-run` |
| Calling `test` always creates the JAR | `test` primarily prepares test classes and runtime deps | Use `assemble`/`build` to produce artifacts |
| Calling `assemble` always runs unit tests | The Java plugin does not attach `test` to `assemble` by default | Use `check`/`build` |
| Calling `check` always re-runs test bodies | The task can be `UP-TO-DATE`/`FROM-CACHE` | Read reports; rerun intentionally |
| Calling `build` always runs newly created `integrationTest` | Extra suites are not attached to `check` by default | `check.dependsOn(...)` |
| `shouldRunAfter(test)` causes `test` to be selected | Ordering rule, not a dependency | Use `dependsOn` if you want to pull the task into the graph |
| Gradle Test automatically adds JUnit Engine because of `useJUnitPlatform` | Test framework selection does not auto-add all framework libs | Declare test dependencies or use the suite DSL |
| `testImplementation` is the same as production `implementation` | Applies only to test classpaths | Keep JUnit out of production runtime |
| `BUILD SUCCESSFUL` guarantees tests ran | Could be `NO-SOURCE`/skipped/`ignoreFailures` | Verify test counts and settings |
| `-x test` just marks all tests `SKIPPED` | Excludes the task from the graph | Do not treat as passing tests |
| If `test` fails, no JAR could possibly exist | The `assemble` branch may already have run | Inspect the task graph; do not assume ordering |
| The `test` task performs all quality checks | Checkstyle/JaCoCo/integration depend on wiring | Attach the right tasks to `check` |
| JaCoCo coverage verification is automatically a `check` dependency | Not by default | Configure rules and `dependsOn` explicitly |
| No test stdout means the test did not run | Output may be captured | Read reports or enable `testLogging` |
| Running `:app:build` definitely tests all subprojects | Task paths are project-scoped | Run the right module tasks/gates |
| A custom `Test` task knows its source set automatically | Not always, especially in Gradle 9+ | Set `testClassesDirs`/`classpath` or use Test Suite |
| Test fails when filtering with `--tests` | Unmatched filter / classpath / JUnit discovery | Check package/method/launcher |
| Using more forks is always faster | Tests may contend on shared resources | Benchmark and isolate resources |
| A `NO-SOURCE` test is a passing test | No test classes were executed | Add tests and detection policies |

## 20. Troubleshooting Workflow for a Test Task Failure

When encountering `Execution failed for task ':test'`, work from verifiable causes.

### Step 1. Identify Which Test Task Failed

In a multi-project build, `:app:test` differs from `:core:test` and from `:app:integrationTest`. Read the task path from the error message rather than just looking at the word “test”.

### Step 2. Open the Test Report

With a default Java project:

~~~text
build/reports/tests/test/index.html
build/test-results/test/
~~~

Read the test class/method, assertion, stack trace, and skipped test count. If the task fails before a report is generated because the JVM could not start, check the Gradle/test worker stack trace.

### Step 3. Re-run the Exact Test

~~~bash
./gradlew test \
  --tests demo.CalculatorTest.addsTwoPositiveNumbers \
  --console=plain
~~~

If you need to bypass cache/up-to-date during investigation:

~~~bash
./gradlew clean test --console=plain
~~~

### Step 4. Inspect the Test Runtime Classpath

~~~bash
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

If the test engine or launcher is missing, inspect `testImplementation`, `testRuntimeOnly`, `useJUnitPlatform()`, and JUnit versions.

### Step 5. Check the Environment

Does the test worker have the right JDK, timezone, encoding, system properties, network isolation, database fixture, and file permissions? If `maxParallelForks > 1` is used, try reducing forks and isolating shared files to look for race conditions.

### Step 6. Inspect Task Wiring

If `integrationTest` does not appear when running `check`, inspect the `dependsOn` configuration. If a custom task reports no source, check `testClassesDirs` and `classpath`. If `build` does not run tests, check `-x test`, `enabled=false`, `onlyIf`, and `ignoreFailures`.

### Step 7. Fix the Root Cause, Do Not Mask Failures

Do not change an expected assertion to a wrong value, disable checks, remove tests from the graph, or enable `ignoreFailures` just to make CI green. If a test is genuinely flaky, isolate external dependencies, use stable fixtures, and collect sufficient diagnostics before applying any retry policy.

## 21. Self-Check Exercises and Answers

**Q1.** Does `./gradlew test` run the `check` task by default?

**Answer:** No. By Java plugin convention, `check` depends on `test`, rather than `test` depending back on `check`. Invoking `test` does not automatically run all quality checks attached to `check`.

**Q2.** Does `./gradlew check` produce a JAR like `assemble`?

**Answer:** Not by default. `check` focuses on validation; artifact creation belongs to the `assemble` branch.

**Q3.** Which lifecycle tasks does `./gradlew build` depend on?

**Answer:** `assemble` and `check`; with the Java plugin, `check` also depends on `test` and `assemble` depends on `jar`.

**Q4.** If `test` fails, can the `build` command still report success?

**Answer:** Normally no. However, relaxed or failure-ignoring configurations such as `ignoreFailures=true`, `-x test`, `enabled=false`, or modified quality gates can cause that; verify your build configuration.

**Q5.** Does `--dry-run` execute unit tests?

**Answer:** No. It simulates the task graph and skips task actions, unlike `--test-dry-run` which is specifically for dry-run selection of a `Test` task.

**Q6.** Can `build -x test` be considered a build that passed tests?

**Answer:** No. `test` was excluded from the graph, so there is no guarantee of fresh unit test results.

**Q7.** Why does a second run of `check` show `test UP-TO-DATE`?

**Answer:** Gradle sees that the `Test` task's inputs and outputs match the previous run, so it can reuse the previous result. It does not mean `check` dropped its dependency on `test`.

**Q8.** A JUnit 5 test has `@Test`, but Gradle does not discover it. What should you check?

**Answer:** Test source directory, `testImplementation` for JUnit Jupiter, runtime engine/launcher, `tasks.test { useJUnitPlatform() }`, package/class names, and filters.

**Q9.** When creating a new `integrationTest` suite, does `check` run it automatically?

**Answer:** No. You need to wire `check.dependsOn(testing.suites.named("integrationTest"))` or a dependency on the corresponding test task.

**Q10.** How do `shouldRunAfter(test)` and `dependsOn(test)` differ?

**Answer:** `shouldRunAfter` only suggests ordering when both are already selected; `dependsOn` pulls `test` into the task graph as a prerequisite.

**Q11.** Does running `./gradlew :app:test` run `:core:test`?

**Answer:** Not automatically just because `app` depends on `core`. It may run compilation/JAR of `core` for the classpath, but does not need to run `core` unit tests unless wired explicitly.

**Q12.** Where is the HTML test report located?

**Answer:** Typically at `build/reports/tests/test/index.html` of the project containing the `test` task; the location can be customized.

**Q13.** Does `testLogging.events("passed")` change assertions?

**Answer:** No. It changes **logging events** on the console, not JUnit discovery or test behavior.

**Q14.** Why does the Java plugin run the `Test` task in a forked JVM?

**Answer:** To isolate tests from the Gradle Daemon, reduce classpath contamination, allow independent memory/JVM args, and support parallel forks.

**Q15.** Should `ignoreFailures = true` be enabled in CI so the pipeline does not block releases?

**Answer:** No, if the release requires tests to pass. It can hide failures at the task/build level; CI should treat test failures as blockers or require an explicitly approved exception policy.

**Q16.** Does merely applying the JaCoCo plugin cause `build` to enforce a coverage threshold?

**Answer:** No. Coverage verification is not attached to `check` by default; you must define thresholds and task dependencies explicitly.

## 22. Practical Adoption Checklist

1. Verify whether the project applies the Java plugin; the Base plugin alone does not provide `test`.
2. Place Java production code in the `main` source set and JUnit tests in the `test` source set.
3. Declare framework dependencies and launcher explicitly; enable `useJUnitPlatform()` when using Jupiter.
4. Run `./gradlew test` when you need fast feedback for unit tests.
5. Run `./gradlew check` when you want all validations attached to `check`.
6. Run `./gradlew assemble` to produce artifacts and remember it does not run tests by default.
7. Run `./gradlew build` to produce artifacts along with `check`, without assuming a fixed `assemble`/`check` order.
8. Use `--dry-run` to inspect the graph, but never treat its output as proof of quality.
9. Read HTML/XML reports and check passed/failed/skipped test method counts.
10. For extra suites, attach `check.dependsOn(integrationTest)` explicitly and configure classpaths/frameworks.
11. In multi-project builds, use scoped task paths like `:app:test` and `:core:check`.
12. Do not let `-x test`, `ignoreFailures=true`, or temporary filters enter release CI unintentionally.
13. Size memory and parallel forks based on CI resources and test isolation.
14. Use the Gradle Wrapper and an appropriate JDK toolchain; do not confuse the test runtime JVM with the Gradle Daemon.
15. Cross-reference version-specific Gradle docs, especially when using the incubating JVM Test Suite API or Gradle 9+ custom `Test` tasks.

**Quick-reference cheat sheet:**

~~~text
test       -> runs configured test cases
check      -> test + other verification tasks wired into it
assemble   -> builds artifacts, does not run unit tests by default
build      -> assemble + check
-x test    -> excludes test from the graph, NOT "passed"
integrationTest (custom) -> runs in check only if dependsOn is configured
~~~

## 23. Official Documentation

1. Gradle — Testing in Java & JVM projects: https://docs.gradle.org/current/userguide/java_testing.html
2. Gradle — Java Plugin, source sets and lifecycle tasks: https://docs.gradle.org/current/userguide/java_plugin.html
3. Gradle — Base Plugin, assemble/check/build: https://docs.gradle.org/current/userguide/base_plugin.html
4. Gradle — JVM Test Suite Plugin: https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html
5. Gradle — Test Task API: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/Test.html
6. Gradle — Build Lifecycle and Task Graphs: https://docs.gradle.org/current/userguide/build_lifecycle.html
7. Gradle — Gradle Command-Line Interface: https://docs.gradle.org/current/userguide/command_line_interface.html
8. Gradle — JaCoCo Plugin: https://docs.gradle.org/current/userguide/jacoco_plugin.html
9. Gradle — Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
10. JUnit 5 — User Guide: https://junit.org/junit5/docs/current/user-guide/

The `current` links may describe a newer Gradle release than the Wrapper used by your project. For a real repository, verify the **Gradle Wrapper version**, JDK, testing framework versions, applied plugins, and actual task graph before confirming that `build`/`check` covers all required organizational quality gates.