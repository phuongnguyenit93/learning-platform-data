# HTML Reports, XML, Result Aggregation, and Archiving Test Evidence in CI with Gradle

## 1. Why Are Multi-Layered Test Reports Needed?

In a Java project, running **./gradlew test** does more than return a `BUILD SUCCESSFUL` or `BUILD FAILED` status. Gradle can generate an **HTML report** for developers to read, **JUnit XML** for CI systems to parse, and **binary test results** for result aggregation. When a project has multiple modules, multiple test suites, or multiple CI jobs, a single report is often insufficient to answer:

- How many tests were discovered, executed, passed, failed, or skipped?
- Which classes/methods failed, and what are their stack traces?
- Did a report come from unit tests, integration tests, or a specific Java/OS environment?
- Did a test fail before running, or was there an actual assertion failure?
- Did a retry mask a flaky test?
- When CI turns red, are reports uploaded before the runner is destroyed?
- Does an aggregated report include every module that should be verified?
- Can a report be traced back to the commit SHA, pipeline ID, and JDK version?

This lesson belongs to the **Testing** group of **Gradle Build Tool**, focusing on **“HTML Reports, XML, Result Aggregation, and Archiving Test Evidence in CI”**.

After this lesson, you will be able to:

1. Distinguish **Test task**, **testLogging**, **test results**, **HTML report**, **JUnit XML**, **binary results**, and **aggregate HTML**.
2. Configure **reports.html**, **reports.junitXml**, output locations, and stdout/stderr capture options.
3. Read JUnit XML fields such as **tests, failures, errors, skipped, time**, and testcase names.
4. Use **TestReport** and **test-report-aggregation** to aggregate results across projects or suites.
5. Create a multi-module Java 17 example with JUnit 5: two modules, four test methods, per-module XML/HTML, and aggregated HTML.
6. Run Java code with **javac --release 17**/**java** and distinguish that from executing JUnit.
7. Write a GitHub Actions workflow that preserves Gradle's exit code, uses **--continue**, and uploads reports with **if: always()**.
8. Apply equivalent patterns in GitLab CI/Jenkins, setting proper artifact retention and access permissions.
9. Avoid double counting from retries/matrices, invalid XML merging, and missing reports due to `NO-SOURCE` or early Gradle failures.
10. Verify quality gates and security of artifacts containing test names, stack traces, or logs.

## 2. Flow from Test Execution to CI Artifacts

~~~text
Commit / pull request
         |
         v
Gradle Wrapper + JDK 17 + dependencies
         |
         +--> :calculator:test
         |       +--> HTML
         |       +--> TEST-demo.calc.CalculatorTest.xml
         |       +--> binary test results
         |
         +--> :text:test
                 +--> HTML
                 +--> TEST-demo.text.SlugTest.xml
                 +--> binary test results
         |
         v
Gradle test-report-aggregation
         |
         +--> Aggregate HTML
         |
         v
CI upload (always, even when tests FAILED)
         |
         +--> JUnit XML artifacts
         +--> Per-module HTML artifacts
         +--> Aggregate HTML artifact
         |
         v
Test UI / reviewer / audit / debugging
~~~

**Executing tests** and **archiving test evidence** are two separate responsibilities. The Gradle `Test` task determines outcomes based on tests; CI preserves the files so others can inspect them after the runner terminates.

If tests fail yet CI uploads artifacts only on the success branch, the team loses its reports. If CI uses **|| true** to avoid failing before the upload step, you risk turning the pipeline into a false green. The proper workflow is: **let Gradle fail for real while ensuring the evidence-archiving step always runs**.

## 3. Three Key Result Formats of the Test Task

| Format | Primary Consumer | What Does It Contain? | Common Location for `test` Task |
| --- | --- | --- | --- |
| **HTML report** | Developer / QA | Summary, classes/methods, failures, stack traces | `build/reports/tests/test/index.html` |
| **JUnit XML** | CI publisher / analytics | `testsuite`, `testcase`, status, duration, errors | `build/test-results/test/TEST-*.xml` |
| **Binary test results** | Gradle `TestReport`/aggregation | Internal Gradle data used to build reports | `build/test-results/test/binary/` |

These paths are **common default conventions**, not guaranteed identical across every Gradle version or plugin. If the task is named **integrationTest**, paths normally use **integrationTest** instead of **test**. If you change **reporting.baseDirectory**, **java.testResultsDir**, or individual report `outputLocation` settings, update CI globs accordingly.

### 3.1. HTML Report

HTML provides a navigable UI to inspect class/test details and failures. Supporting CSS, JavaScript, and asset files sit alongside **index.html**, so **never upload `index.html` alone** expecting links and formatting to still work.

HTML is useful when a reviewer wants to open a report without installing XML tools. However, uploading HTML does not automatically give GitHub/GitLab/Jenkins a machine-readable test dashboard.

### 3.2. JUnit XML

JUnit XML is a “pseudo-standard” format supported by many CI providers. Illustrative structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="demo.calc.CalculatorTest"
           tests="2" failures="0" errors="0" skipped="0">
  <testcase classname="demo.calc.CalculatorTest"
            name="addsTwoNumbers" time="0.001"/>
  <testcase classname="demo.calc.CalculatorTest"
            name="rejectsDivisionByZero" time="0.001"/>
</testsuite>
~~~

**This is illustrative XML, not an actual measured report.** Gradle may add timestamps, properties, stdout, stack traces, and additional attributes. CI parsers may distinguish **failure** from **error** or represent retries differently. Do not assume XML from Gradle, Surefire, TestNG, and other runners is completely identical.

### 3.3. Binary Test Results

Gradle uses an internal binary format to build and merge reports. **TestReport** consumes binary results from multiple `Test` tasks to produce a new HTML report; **test-report-aggregation** consumes test-result variants from subprojects.

Never manually merge, modify, or parse the **binary/** directory with ad-hoc scripts as if it were a public stable file format. When CI needs to read test outcomes, **JUnit XML** is usually the right interface.

## 4. How the Java Plugin Provides the `Test` Task

With:

~~~groovy
plugins {
    id 'java'
}
~~~

the Java plugin creates the **test** source set and the **test** task of type **org.gradle.api.tasks.testing.Test**. A `Test` task has two core properties:

- **testClassesDirs**: directories containing compiled test classes.
- **classpath**: classes under test, compiled test classes/resources, test framework, and runtime dependencies.

The **test** task is not **compileTestJava**: Java test sources may compile while test execution still fails due to missing JUnit engine/launcher, test configuration, or runtime dependencies.

The Gradle Java plugin attaches the **test** task to **check**. Custom test suites such as **integrationTest** need explicit wiring (or the JVM Test Suite plugin); never assume `check` picks up every `Test`-type task automatically.

### 4.1. Baseline JUnit 5 Configuration Snippet

~~~groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

This is an illustrative configuration snippet requiring a repository and Java test source files to run. The complete example in Section 10 provides **settings.gradle**, **build.gradle** files, and all Java classes.

**JUnit Jupiter** supplies the JUnit 5 test API/engine via dependency metadata. **JUnit Platform Launcher** is declared explicitly so running on Gradle does not depend on accidental transitive dependencies from the Gradle distribution.

### 4.2. `testLogging` Does Not Replace Test Reports

~~~groovy
tasks.named('test', Test) {
    testLogging {
        events 'failed', 'skipped'
    }
}
~~~

**testLogging** controls which events appear in the console at specific log levels; it does not replace **reports.html** or **reports.junitXml**. Enabling **passed** for tens of thousands of tests can bloat CI console output and leak unnecessary data.

Running **./gradlew test --info** prints more detail, yet a long console log is no substitute for structured JUnit XML.

## 5. Configuring Reports in Groovy DSL

Common pattern:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    reports {
        html.required = true
        junitXml.required = true
        junitXml.outputPerTestCase = true
        junitXml.includeSystemOutLog = false
        junitXml.includeSystemErrLog = false
    }

    testLogging {
        events 'failed', 'skipped'
    }
}
~~~

**configureEach** applies configuration to existing and subsequently registered `Test` tasks without forcing Gradle to realize every task eagerly.

### 5.1. `html.required` and `junitXml.required`

- **html.required = true** enables the HTML report.
- **junitXml.required = true** enables JUnit XML result files.
- Both report types are usually enabled by convention, yet declaring them explicitly clarifies CI policy in case another plugin disables them.
- Enabling reports **does not automatically schedule a `Test` task to run**. If the task is `NO-SOURCE`, `SKIPPED`, or the build fails before tests launch, reports may be empty or absent.

### 5.2. `outputPerTestCase`

**junitXml.outputPerTestCase = true** attaches output logs to each individual testcase rather than the entire class/suite when stdout/stderr are exported. If both **includeSystemOutLog** and **includeSystemErrLog** are disabled, XML omits those logs anyway; `outputPerTestCase` remains valid yet has little effect when output capture is turned off.

### 5.3. `includeSystemOutLog`/`includeSystemErrLog`

Gradle normally includes stdout/stderr in XML by default. If a test prints API tokens, database URLs containing passwords, or customer payloads, reports can become a leak vector. Best practices:

- Never log secrets in test code.
- Mask or sanitize potentially sensitive data.
- Enable stdout/stderr export only when genuinely needed for debugging.
- Restrict artifact viewer permissions and retention.
- Understand that disabling system out/err **does not strip secrets from exception messages, stack traces, or testcase names**.

### 5.4. Customizing Output Locations

To override only the `test` task:

~~~groovy
tasks.named('test', Test) {
    reports.html.outputLocation =
        layout.buildDirectory.dir('reports/tests/unit')

    reports.junitXml.outputLocation =
        layout.buildDirectory.dir('test-results/unit')
}
~~~

**This snippet is an alternative configuration** to the lab's default paths. After setting a custom `outputLocation`, update CI globs accordingly. Do not conclude “reports are missing” when they were simply redirected to another directory.

Project-level conventions can also be set:

~~~groovy
reporting.baseDirectory = file('team-reports')
java.testResultsDir = layout.buildDirectory.dir('my-test-results')
~~~

These are illustrative and affect a group of `Test` tasks rather than a single task. Avoid changing paths unnecessarily, because many CI scripts expect the default conventions.

## 6. Reading JUnit XML Fields

| Field | Common Meaning | Notes |
| --- | --- | --- |
| **tests** | Number of testcase executions | Not necessarily equal to source method count |
| **failures** | Test assertion failures | Should fail the quality gate |
| **errors** | Execution/framework errors | May be distinguished from failures by runners |
| **skipped** | Tests not executed | Must verify whether skipping is intentional |
| **time** | Suite/testcase duration | Compare under consistent runner conventions |
| **testcase.classname/name** | Identity of a testcase | Parameterized/dynamic names may vary |
| **failure/error** | Error details, stack trace | May contain sensitive data |
| **system-out/system-err** | Logs if enabled | Check for secrets and file size |

With a commonly used metric definition:

~~~text
passed = tests - failures - errors - skipped
executed = tests - skipped
pass_rate = passed / executed
~~~

If **executed = 0**, report **N/A — no tests executed**; never report a 100% pass rate. These formulas apply only when fields share consistent definitions and are not skewed by retries or duplicate counting.

### 6.1. One XML File Is Not the Whole Build's Test Report

In a multi-project build:

~~~text
calculator/build/test-results/test/TEST-demo.calc.CalculatorTest.xml
text/build/test-results/test/TEST-demo.text.SlugTest.xml
~~~

These are two outputs in **two separate build directories**. If CI searches only **build/test-results/test/TEST-*.xml** at the root, it misses both.

### 6.2. Never Use `cat` to Merge XML Files

The following is **intentionally wrong**:

~~~bash
cat calculator/build/test-results/test/TEST-*.xml \
    text/build/test-results/test/TEST-*.xml \
    > build/all-tests.xml
~~~

Concatenating multiple XML declarations and root elements produces an invalid XML document. CI tools typically accept **multiple XML files**; feed them to the publisher via a glob. If a single XML file is required, use an XML-aware tool supporting the exact schema and retry semantics.

### 6.3. Reruns and Flaky Tests

Gradle provides the flag:

~~~groovy
tasks.withType(Test).configureEach {
    reports.junitXml.mergeReruns = true
}
~~~

When a runner/plugin **actually retries** a failing test and it passes, XML can represent earlier failures as **flakyFailure** elements inside one testcase. **`mergeReruns` does not perform retries by itself.**

Some CI parsers do not understand `flakyFailure` and may show the testcase as passing while hiding the prior failure. Define an explicit flakiness policy and archive attempt evidence if the team tracks nondeterministic bugs.

## 7. Aggregating Results Within One Project

### 7.1. `TestReport` Differs from `Test`

The **Test** task executes tests. The **TestReport** task takes already-generated test results and produces a consolidated HTML report.

If a project already has **test** and **integrationTest** tasks:

~~~groovy
tasks.register('allJvmTestsReport', TestReport) {
    destinationDirectory =
        layout.buildDirectory.dir('reports/tests/allJvm')

    testResults.from(
        tasks.named('test', Test),
        tasks.named('integrationTest', Test))
}
~~~

**This snippet runs only when `integrationTest` is already registered and properly configured.** `TestReport` reads binary test results from the two `Test` tasks; it does not generate aggregated JUnit XML and does not replace the JUnit runtime.

### 7.2. Not Every Source Set Is Included Automatically

If you create a source set **integrationTest** manually, Gradle creates compile/resources/classes tasks, yet **does not automatically create a `Test` task**. You need:

~~~groovy
tasks.register('integrationTest', Test) {
    testClassesDirs =
        sourceSets.integrationTest.output.classesDirs

    classpath =
        sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
}

tasks.named('check') {
    dependsOn(tasks.named('integrationTest'))
}
~~~

This is an **additional illustrative snippet**: to run, you must also declare `sourceSets.integrationTest`, its dependencies, and test sources. Do not mix this into the Section 10 lab, which uses two modules with the default **test** suite.

## 8. Aggregating Across Multiple Subprojects: `test-report-aggregation`

### 8.1. Why Use the Dedicated Plugin?

Gradle provides the core plugin **test-report-aggregation**. It uses **variant-aware resolution** to collect published test results from multiple projects, typically via the **testReportAggregation** dependency configuration, and builds an HTML report.

For the default JVM test suite **test**, result variants carry attributes such as:

~~~text
org.gradle.category          = verification
org.gradle.testsuite.name    = test
org.gradle.verificationtype  = test-results
~~~

This is metadata for resolving reports, not a production library JAR. The root report consumer selects matching `test-results` variants instead of copying arbitrary XML directories.

### 8.2. Root Aggregator Does Not Have to Be a Java Application

A root project dedicated solely to reporting can use:

~~~groovy
plugins {
    id 'base'
    id 'test-report-aggregation'
}

dependencies {
    testReportAggregation project(':calculator')
    testReportAggregation project(':text')
}

reporting {
    reports {
        testAggregateTestReport(AggregateTestReport) {
            testSuiteName = 'test'
        }
    }
}
~~~

**This is the root model used in the Section 10 lab.** Because root does not apply **java**, it declares `AggregateTestReport` explicitly using the DSL provided by Gradle. In builds where the aggregation project also applies JVM Test Suite, Gradle can auto-create aggregate tasks for matching suites; verify exact task names and configuration for your plugin version.

### 8.3. Do Not Confuse HTML Aggregation with XML Publishing

- **Aggregate HTML:** generated by Gradle `TestReport`/`test-report-aggregation` from binary test results.
- **Per-task/per-module JUnit XML:** parsed directly by CI publishers.
- **CI test dashboard:** a feature of the CI provider or plugin; plain `upload-artifact` alone does not create a test dashboard.
- **JaCoCo report:** code coverage, not testcase pass/fail outcomes.

### 8.4. Watch Out for Limitations

- Report aggregation requires producer projects to publish matching `test-results` variants.
- **testSuiteName='test'** does not automatically pick up a suite named **integrationTest**.
- Root cannot pull results from external Maven libraries or from a separate job's workspace.
- `TestReport` may make it hard to distinguish executions of the **same testcase/class** run across multiple tasks; include suite/task identity when debugging.
- Gradle docs note limitations with **com.android.application**; for Android, use reporting tailored for the Android Gradle Plugin.
- Task names and report paths may vary by Gradle Wrapper and configuration; verify via **tasks --all**.

## 9. When Tests Fail: Reports Must Still Exist, CI Must Still Fail

### 9.1. `--continue`

The command:

~~~bash
./gradlew --continue check testAggregateTestReport
~~~

tells Gradle to continue running eligible independent tasks even after one task fails. If a test task fails, Gradle still exits with a non-zero status. **`--continue` does not turn a failed build into a success**, nor does it guarantee the aggregate report always completes if required data or task prerequisites are absent.

Always upload **generated per-module HTML/XML** regardless; aggregate HTML may be absent if the build fails early.

### 9.2. Statuses That Must Not Be Equated

| Status | Meaning | Can We Conclude Tests Passed? |
| --- | --- | --- |
| Test task `SUCCESS` | Task executed successfully | Yes, within the scope of tests that actually ran |
| Test task `FAILED` | Test failure or execution problem | No |
| Test task `UP-TO-DATE` | Inputs/outputs unchanged | No fresh test execution occurred |
| Test task `FROM-CACHE` | Outputs restored from cache | Indicates cache provenance, not a fresh run |
| Test task `NO-SOURCE` | No matching test classes/sources found | No |
| Test task `SKIPPED` | Skipped by logic | No |
| `compileTestJava FAILED` | Never reached JUnit execution | No fresh XML execution results |
| Aggregate task `FAILED`/`SKIPPED` | Aggregate HTML incomplete | Per-module XML may still exist |

**BUILD SUCCESSFUL** is not proof that 100% of expected test cases were discovered. Inspect reports and test counts; a suite with zero tests can be skipped without producing any of the testcases you expected.

### 9.3. CI Anti-Patterns

Wrong:

~~~bash
./gradlew test || true
~~~

Wrong when used as a quality gate:

~~~groovy
tasks.named('test', Test) {
    ignoreFailures = true
}
~~~

Both prevent CI from reflecting real test failures. Instead of masking errors, preserve Gradle's exit status and run the artifact upload step with **always/on-failure**.

### 9.4. `failFast` Differs from `--continue`

**failFast** stops running tests early within a single `Test` task upon failure; as a result, reports can omit unexecuted tests. **--continue** affects scheduling across Gradle tasks. Choose policies by goal: PRs wanting fast failure vs. nightly runs collecting all failures. Never treat one option as a substitute for the other.

## 10. Runnable Lab: Java 17, Two Modules, and Aggregate HTML

We will create root **test-evidence-lab**, module **:calculator** with 2 JUnit tests, and module **:text** with 2 JUnit tests. Root applies the aggregation plugin. The example is designed with no intentional failures; the expected testcase count from the Java sources is **4**, not a figure measured from external CI.

### 10.1. Structure

~~~text
test-evidence-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── calculator/
│   ├── build.gradle
│   ├── src/main/java/demo/calc/Calculator.java
│   ├── src/main/java/demo/calc/CalculatorMain.java
│   └── src/test/java/demo/calc/CalculatorTest.java
├── text/
│   ├── build.gradle
│   ├── src/main/java/demo/text/Slug.java
│   ├── src/main/java/demo/text/SlugMain.java
│   └── src/test/java/demo/text/SlugTest.java
└── .github/
    └── workflows/tests.yml
~~~

If a Wrapper is not yet present, use a compatible installed Gradle CLI to run **gradle wrapper**, commit the Wrapper files, and run **./gradlew** on Unix or **.\gradlew.bat** on Windows. You need a JDK able to run the Gradle Wrapper along with a Java 17 toolchain; JUnit libraries are downloaded from Maven Central or an approved mirror. The example targets modern Gradle supporting `test-report-aggregation` (such as Gradle 9.x).

### 10.2. `settings.gradle`

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'test-evidence-lab'
include ':calculator', ':text'
~~~

### 10.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
    id 'test-report-aggregation'
}

group = 'demo.evidence'
version = '1.0'

dependencies {
    testReportAggregation project(':calculator')
    testReportAggregation project(':text')
}

reporting {
    reports {
        testAggregateTestReport(AggregateTestReport) {
            testSuiteName = 'test'
        }
    }
}

tasks.named('check') {
    dependsOn(tasks.named('testAggregateTestReport'))
}
~~~

Explanation:

1. **base** provides lifecycle tasks, including **check**, at the root.
2. **test-report-aggregation** supplies the configuration and reporting API.
3. **testReportAggregation project(...)** selects source projects exposing `test-results` variants.
4. Root lacks a JVM test suite, so it declares report type **AggregateTestReport** for suite name **test**.
5. **testAggregateTestReport** is the corresponding aggregate task/report created by Gradle.
6. **check.dependsOn** puts aggregate HTML into the quality lifecycle without blocking independent execution of per-module test tasks.

### 10.4. `calculator/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.evidence'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    reports {
        html.required = true
        junitXml.required = true
        junitXml.outputPerTestCase = true
        junitXml.includeSystemOutLog = false
        junitXml.includeSystemErrLog = false
    }
}

tasks.register('runDemo', JavaExec) {
    group = 'application'
    dependsOn(tasks.named('classes'))
    classpath = sourceSets.main.runtimeClasspath
    mainClass.set('demo.calc.CalculatorMain')
}
~~~

**java-library** provides the test suite/model allowing Gradle to expose a `test-results` variant. **runDemo** only runs the standalone Java `main` class, not a JUnit `Test` task.

### 10.5. `calculator/src/main/java/demo/calc/Calculator.java`

~~~java
package demo.calc;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static int divide(int a, int b) {
        return a / b;
    }
}
~~~

### 10.6. `calculator/src/main/java/demo/calc/CalculatorMain.java`

~~~java
package demo.calc;

public final class CalculatorMain {
    private CalculatorMain() {
    }

    public static void main(String[] args) {
        System.out.println("SUM=" + Calculator.add(3, 4));
    }
}
~~~

Stdout:

~~~text
SUM=7
~~~

### 10.7. `calculator/src/test/java/demo/calc/CalculatorTest.java`

~~~java
package demo.calc;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void rejectsDivisionByZero() {
        assertThrows(
                ArithmeticException.class,
                () -> Calculator.divide(4, 0));
    }
}
~~~

Both test methods **addsTwoNumbers** and **rejectsDivisionByZero** are expected to pass. Catching the expected exception with **assertThrows** is a passing test result, not a failure.

### 10.8. `text/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.evidence'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    reports {
        html.required = true
        junitXml.required = true
        junitXml.outputPerTestCase = true
        junitXml.includeSystemOutLog = false
        junitXml.includeSystemErrLog = false
    }
}

tasks.register('runDemo', JavaExec) {
    group = 'application'
    dependsOn(tasks.named('classes'))
    classpath = sourceSets.main.runtimeClasspath
    mainClass.set('demo.text.SlugMain')
}
~~~

Both modules share similar build logic so learners can follow easily. In a large monorepo, extract repeated conventions into a convention plugin while keeping JUnit dependency/scope declarations explicit.

### 10.9. `text/src/main/java/demo/text/Slug.java`

~~~java
package demo.text;

import java.util.Locale;

public final class Slug {
    private Slug() {
    }

    public static String normalize(String raw) {
        return raw.toLowerCase(Locale.ROOT)
                .trim()
                .replaceAll("[^a-z0-9]+", "-")
                .replaceAll("(^-|-$)", "");
    }
}
~~~

**Locale.ROOT** keeps letter-casing consistent across machines. The demo supports only ASCII a–z and digits, not a general Unicode transliteration algorithm.

### 10.10. `text/src/main/java/demo/text/SlugMain.java`

~~~java
package demo.text;

public final class SlugMain {
    private SlugMain() {
    }

    public static void main(String[] args) {
        System.out.println(
                "SLUG=" + Slug.normalize("Hello Gradle!"));
    }
}
~~~

Stdout:

~~~text
SLUG=hello-gradle
~~~

### 10.11. `text/src/test/java/demo/text/SlugTest.java`

~~~java
package demo.text;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SlugTest {
    @Test
    void normalizesWhitespaceAndCase() {
        assertEquals(
                "hello-gradle",
                Slug.normalize("  Hello Gradle!  "));
    }

    @Test
    void normalizesPunctuation() {
        assertEquals(
                "java-17",
                Slug.normalize("Java_17"));
    }
}
~~~

Both methods are expected to pass. Thus `:calculator:test` has 2 tests and `:text:test` has 2 tests, totaling **4 executions** in a normal run.

## 11. Running the Lab on Gradle

Linux/macOS:

~~~bash
./gradlew --version
./gradlew projects
./gradlew tasks --all

./gradlew :calculator:test
./gradlew :text:test

./gradlew testAggregateTestReport
./gradlew --continue check testAggregateTestReport

./gradlew -q :calculator:runDemo
./gradlew -q :text:runDemo
~~~

Both Java `main` methods print:

~~~text
SUM=7
SLUG=hello-gradle
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :calculator:test
.\gradlew.bat :text:test
.\gradlew.bat testAggregateTestReport
.\gradlew.bat --continue check testAggregateTestReport
.\gradlew.bat -q :calculator:runDemo
.\gradlew.bat -q :text:runDemo
~~~

**Expected report outputs:**

~~~text
calculator/build/reports/tests/test/index.html
calculator/build/test-results/test/TEST-demo.calc.CalculatorTest.xml
calculator/build/test-results/test/binary/...

text/build/reports/tests/test/index.html
text/build/test-results/test/TEST-demo.text.SlugTest.xml
text/build/test-results/test/binary/...

build/reports/tests/testAggregateTestReport/index.html
~~~

Module paths follow conventions. The aggregate path may differ if Gradle or reporting configuration changes; inspect task outputs or search under **build/reports/** instead of making rigid assumptions.

Inspect JUnit XML to verify test counts rather than inferring them solely from source code. If execution reports are missing, check **test** task outcomes and dependency resolution.

### 11.1. Do Not Confuse `UP-TO-DATE` with Having No Tests

On a second invocation of **./gradlew :calculator:test**, the task may be `UP-TO-DATE` or `FROM-CACHE` and print no test events; that is not proof of 0 tests. Inspect output reports, cache provenance, and testcase counts. To force re-execution during investigation:

~~~bash
./gradlew :calculator:test --rerun-tasks --info
~~~

Do not make **--rerun-tasks** the default CI configuration unnecessarily, because it repeats work that Gradle can validly optimize away.

## 12. Verifying Java 17 with `javac`/`java`

The demo's production classes use only the Java standard library and can compile without Gradle or JUnit to verify the Java sources independently:

~~~bash
mkdir -p out/calculator out/text

javac --release 17 -d out/calculator \
  calculator/src/main/java/demo/calc/Calculator.java \
  calculator/src/main/java/demo/calc/CalculatorMain.java

javac --release 17 -d out/text \
  text/src/main/java/demo/text/Slug.java \
  text/src/main/java/demo/text/SlugMain.java

java -cp out/calculator demo.calc.CalculatorMain
java -cp out/text demo.text.SlugMain
~~~

Stdout:

~~~text
SUM=7
SLUG=hello-gradle
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\calculator | Out-Null
New-Item -ItemType Directory -Force out\text | Out-Null
javac --release 17 -d out\calculator calculator\src\main\java\demo\calc\Calculator.java calculator\src\main\java\demo\calc\CalculatorMain.java
javac --release 17 -d out\text text\src\main\java\demo\text\Slug.java text\src\main\java\demo\text\SlugMain.java
java -cp out\calculator demo.calc.CalculatorMain
java -cp out\text demo.text.SlugMain
~~~

**This is not a test-reporting check.** These commands verify the two Java 17 programs, whereas **Gradle :calculator:test/:text:test** executes JUnit and creates XML/HTML; root **testAggregateTestReport** verifies Gradle aggregation; and the CI job verifies archiving evidence after a run.

## 13. GitHub Actions: Archiving Reports Even When the Build Fails

Create **.github/workflows/tests.yml**:

~~~yaml
name: Java tests and evidence

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Gradle setup
        uses: gradle/actions/setup-gradle@v6

      - name: Verify tests and build aggregate report
        run: ./gradlew --continue check testAggregateTestReport

      - name: Upload JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-xml
          path: |
            calculator/build/test-results/test/TEST-*.xml
            text/build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14

      - name: Upload HTML reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-html
          path: |
            calculator/build/reports/tests/**
            text/build/reports/tests/**
            build/reports/**
          if-no-files-found: warn
          retention-days: 14
~~~

### 13.1. Why Does This Workflow Preserve the Proper Quality Gate?

The **Gradle build step** returns its true exit code. A test failure fails the job; the workflow does not use **|| true**, **continue-on-error**, or **ignoreFailures**.

**if: always()** is GitHub Actions syntax for a step that must run regardless of previous step outcomes, so both upload steps still preserve generated files when tests fail.

**--continue** gives Gradle a chance to execute independent tests and the aggregate report after a failure. It **does not guarantee every report exists** if test compilation fails, dependency resolution breaks, or the aggregate task cannot run. Hence CI uploads **per-module** reports too, not just the aggregate HTML.

### 13.2. Uploading Artifacts Does Not Automatically Create a Test Dashboard

**actions/upload-artifact** stores files. For GitHub to display test case annotations or PR check summaries from XML, you need an organization-approved JUnit publisher/action. On GitLab, use **artifacts.reports.junit**; on Jenkins, use the JUnit plugin.

### 13.3. Retention and Permissions

**retention-days: 14** is only an example, not a mandatory policy. Real projects should pick retention periods matching organizational rules and access permissions, especially when stack traces/logs may hold internal information.

**permissions: contents: read** restricts workflow privileges when repository write access is not needed. If your organization requires SHA pinning for GitHub Actions to protect the supply chain, use vetted commit SHAs instead of major tags. Never place tokens inside YAML or JUnit XML.

If CI runs a matrix, include OS/JDK/run ID in artifact names to avoid upload collisions. A simple GitHub Actions workflow with one job like the demo has no internal conflict with **junit-xml** and **test-html**.

### 13.4. What If Reports Are Empty?

When Gradle fails before the `Test` task runs, **if-no-files-found: warn** warns that no reports were found. Never interpret that warning as a test pass. When policy mandates evidence, add a separate validation step checking XML file counts and testcase counts and fail explicitly if missing.

Do not upload the entire repository/workspace directory just to be sure evidence is kept. Artifact paths should intentionally target HTML/XML and necessary supporting sources.

## 14. GitLab CI and Jenkins: Same Principles

### 14.1. GitLab CI

Example **.gitlab-ci.yml**:

~~~yaml
stages:
  - test

java-tests:
  stage: test
  image: eclipse-temurin:17-jdk
  script:
    - bash ./gradlew --continue check testAggregateTestReport

  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - calculator/build/reports/tests/
      - text/build/reports/tests/
      - build/reports/
      - calculator/build/test-results/test/
      - text/build/test-results/test/
    reports:
      junit:
        - calculator/build/test-results/test/TEST-*.xml
        - text/build/test-results/test/TEST-*.xml
~~~

**artifacts.when: always** keeps generated files even when the script fails. **artifacts.reports.junit** feeds XML into the GitLab test results UI. Verify globs, repository permissions, artifact sizes, and runner environments for your GitLab version.

### 14.2. Jenkins

In a Jenkins Declarative Pipeline:

~~~groovy
pipeline {
    agent any

    stages {
        stage('Tests') {
            steps {
                sh './gradlew --continue check testAggregateTestReport'
            }
        }
    }

    post {
        always {
            junit testResults:
                '**/build/test-results/test/TEST-*.xml',
                allowEmptyResults: true

            archiveArtifacts artifacts:
                '**/build/reports/tests/**',
                allowEmptyArchive: true
        }
    }
}
~~~

This is an integration pattern requiring an agent with a suitable JDK and the JUnit plugin. **allowEmptyResults** prevents the publisher from masking the root error if Gradle fails before generating test XML, though a separate quality rule is needed if reports are mandatory. Never use `catchError` or discard failure status just to archive artifacts.

## 15. Summarizing JUnit XML Statistics Properly

With two XML files in the lab, we can write a standard-library-only Python 3 script to check counts without parsing HTML. This is an auxiliary utility, not a replacement for Gradle `TestReport`.

**scripts/summarize_junit.py**:

~~~python
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

if len(sys.argv) < 2:
    print("Usage: summarize_junit.py <dir> [dir ...]", file=sys.stderr)
    sys.exit(2)

files = []
for directory in sys.argv[1:]:
    files.extend(sorted(Path(directory).glob("TEST-*.xml")))

if not files:
    print("No JUnit XML files found", file=sys.stderr)
    sys.exit(2)

counts = {
    "suites": 0, "tests": 0, "failures": 0,
    "errors": 0, "skipped": 0
}

for file in files:
    root = ET.parse(file).getroot()

    if root.tag == "testsuite":
        suites = [root]
    elif root.tag == "testsuites":
        suites = root.findall("./testsuite")
    else:
        raise ValueError("Unsupported XML root: " + root.tag)

    if not suites:
        raise ValueError("Missing testsuite in " + str(file))

    for suite in suites:
        counts["suites"] += 1
        for key in ("tests", "failures", "errors", "skipped"):
            counts[key] += int(suite.get(key, "0"))

print(
    "SUITES={suites} TESTS={tests} FAILURES={failures} "
    "ERRORS={errors} SKIPPED={skipped}".format(**counts)
)
~~~

Command:

~~~bash
python3 scripts/summarize_junit.py \
  calculator/build/test-results/test \
  text/build/test-results/test
~~~

Expected output for four test methods:

~~~text
SUITES=2 TESTS=4 FAILURES=0 ERRORS=0 SKIPPED=0
~~~

**Do not assume this exact count applies in other projects.** The parser sums **executions declared by XML**, without deduplicating retries, test matrices, or duplicate cases. If XML has a special root structure, nested suites, or missing attributes, inspect and adapt rather than inventing numbers. The script exits 2 when no XML is found, avoiding claiming “0 failures” as proof of passing when no data exists.

Gradle's failure signal remains the primary quality gate; the summary script does not override the `Test` task's exit code and does not replace archiving the original XML.

## 16. CI Matrices, Parallel Tests, and Distinguishing Executions

### 16.1. Running the Same Tests Across Multiple Environments

If the same testcase runs on Java 17/Linux and Java 21/Windows, two XML files report the same test name yet represent **two distinct executions**. Summing XML files naturally increases total execution counts.

Do not report execution counts as unique test method counts. Attach metadata such as **OS, JDK, job ID, run attempt, branch, and commit SHA**.

### 16.2. Task-Level Parallelism and Forks

Gradle provides **--parallel** to run independent tasks across projects, and the `Test` task provides **maxParallelForks** to distribute test classes across forked JVMs. Tests must avoid:

- Sharing hardcoded ports.
- Writing to the same hardcoded temp directory.
- Mutating shared database state without isolation.
- Sharing immutable/static accounts or data across workers.
- Relying on unguaranteed execution order.

The test JVM receives the system property **org.gradle.test.worker**, which can distinguish test workers when naming temporary resources.

### 16.3. Sharding Across Multiple CI Jobs

If CI runs `:calculator:test` in job A and `:text:test` in job B, each job has its own workspace. The root aggregate task in job B **cannot automatically read binary results from job A**. Either upload/download results properly or let the CI JUnit publisher aggregate XML from both jobs.

Never claim an aggregate HTML report in a single job represents all shards unless results were actually gathered.

## 17. Sensitive Data in Test Evidence

Reports may contain:

- Test names containing customer IDs.
- Stack traces containing filesystem or internal paths.
- Database connection strings.
- Payloads printed to stdout/stderr.
- Screenshots containing PII.
- Endpoint URLs, API request headers, or tokens.
- Non-public fixture files.

Policies should include:

1. **Never log secrets in test code.**
2. Disable XML system stdout/stderr when unnecessary.
3. Mask sensitive data in exceptions and logs.
4. Upload only the required report directories.
5. Set explicit access permissions and retention.
6. Separate public-fork PRs from builds carrying secrets.
7. Never commit auto-generated reports into the Git source tree.
8. For long-term audit retention, use internal immutable versioned artifact storage instead of relying on default CI retention.

**Note:** omitting stdout from JUnit XML does not prevent exception messages or stack traces from exposing sensitive data. Fix the leak at its source rather than relying solely on report flags.

## 18. Test Reports Differ from Coverage Reports

| Report Type | Purpose | Common Tool |
| --- | --- | --- |
| **JUnit XML** | Test execution outcomes | Gradle `Test`, CI publisher |
| **HTML test report** | Reading testcases and failures | Gradle `Test`/`TestReport` |
| **Aggregate HTML** | Viewing multiple test result variants | Gradle `test-report-aggregation` |
| **JaCoCo HTML/XML** | Code coverage | Gradle JaCoCo Plugin |
| **Build Scan/Develocity** | Build execution insights | Gradle/Develocity per policy |
| **Deployment/provenance artifact** | Binary/release traceability | CI/CD supply-chain tooling |

100% passing tests does not prove 100% coverage. A JaCoCo coverage report does not list full testcase pass/fail details, and JUnit XML does not include branch coverage. When coverage quality gates are required, configure JaCoCo verification separately and archive the corresponding artifacts.

## 19. Layered Debugging Checklist

### 19.1. Missing HTML/XML

Check:

~~~bash
./gradlew --version
./gradlew :calculator:tasks --all
./gradlew :calculator:test --info
./gradlew :text:test --info
~~~

Then confirm the `Test` task was selected, the JUnit engine is on the runtime classpath, `reports.required=true`, and `outputLocation` was not redirected. **`NO-SOURCE`/`SKIPPED`** cannot produce real execution evidence.

### 19.2. Aggregate Task Did Not Run

~~~bash
./gradlew tasks --all
./gradlew help --task testAggregateTestReport
./gradlew --continue testAggregateTestReport --info
~~~

Verify root has the **test-report-aggregation** plugin, report **testSuiteName='test'**, dependencies on the right projects, and producers publishing `test-results` variants. A **No matching variant** error indicates a plugin/test-suite metadata mismatch, not a missing XML file at the root.

### 19.3. CI Fails to Upload

Inspect the workflow:

- Does the upload step have **if: always()**?
- Are paths relative to the right workspace/root?
- Were report directories actually created inside modules?
- Do artifact names collide across jobs or matrices?
- Do repository permissions and retention allow uploads?
- Was CI canceled before the upload step?
- Is there a **No files found** warning?

If Gradle fails during configuration or compilation, reports may not exist. Always-uploading preserves **whatever was produced**, without fabricating evidence for unexecuted tests.

### 19.4. File Verification Commands

Linux/macOS:

~~~bash
find calculator/build/test-results \
  -type f -name 'TEST-*.xml'
find text/build/test-results \
  -type f -name 'TEST-*.xml'
find calculator/build/reports/tests \
  -type f -name 'index.html'
find text/build/reports/tests \
  -type f -name 'index.html'
find build/reports \
  -type f -name 'index.html'
~~~

PowerShell:

~~~powershell
Get-ChildItem calculator\build\test-results -Recurse -Filter TEST-*.xml
Get-ChildItem text\build\test-results -Recurse -Filter TEST-*.xml
Get-ChildItem build\reports -Recurse -Filter index.html
~~~

If directories do not exist, inspect **task outcomes** instead of creating fake XML to upload.

## 20. Common Errors Table

| Issue | Possible Cause | Resolution |
| --- | --- | --- |
| `BUILD SUCCESSFUL` yet reports have no tests | `NO-SOURCE`, bad filter, missing engine | Check `testClassesDirs`, JUnit Platform, testcase counts |
| XML exists yet CI test UI is empty | Only `upload-artifact` configured; no JUnit publisher | Configure provider-specific parser |
| HTML shows only 1 module | Missing `testReportAggregation` dependency | Add project and verify `test-results` variant |
| Aggregate report missing | Task unregistered, wrong `testSuiteName` | Check plugin, `reporting`, task list |
| Reports missing on failure | Gradle stopped task graph early | Use `--continue`, archive per-module reports |
| CI is red yet artifacts exist | This is the expected behavior | Inspect test failures rather than deleting artifacts |
| CI is green despite assertion failures | `ignoreFailures`, `|| true`, `continue-on-error` | Restore true exit codes |
| One JUnit XML missing | Module task didn't run, wrong glob | Verify module test task and path |
| XML concat parse error | Multiple XML roots concatenated naively | Keep separate files or use an XML-aware merger |
| Test method counted multiple times | Retried, parameterized, or matrix executions | Distinguish executions from unique test cases |
| `FlakyFailure` not shown | CI parser lacks support | Review `mergeReruns` and retry policy |
| Artifact too large | Uploaded entire `build` directory | Archive only HTML/XML and necessary files |
| Artifact leaks secrets | Test output or exceptions contain sensitive data | Avoid logging secrets; sanitize/restrict access |
| Reports lost after `clean` | Files live under the `build` directory | Upload before cleaning |
| Test stdout missing from XML | `includeSystemOutLog=false` | Intentional for security |
| JUnit Platform does not run | Missing Launcher/engine or `useJUnitPlatform` | Fix `testRuntimeOnly` and `Test` task |
| Gradle task `UP-TO-DATE` | Inputs/outputs unchanged | Inspect reports; use `--rerun-tasks` while debugging |
| Gradle plugin lacks Android support | Different ecosystem model from JVM Java plugin | Use AGP/CI reporting tools accordingly |
| JDK toolchain not found | Runner/JDK/Gradle Wrapper incompatible | Install and configure the right JDK |

## 21. Hands-On Exercises

### Exercise 1 — Inspect Two HTML Reports

Run **./gradlew :calculator:test :text:test**, open both **index.html** files, and note test counts and class names. Why does each module have its own **build/reports/** path?

### Exercise 2 — Check the Aggregate HTML

Run **./gradlew testAggregateTestReport**, open the root report, and verify the expected total of **4 tests**. Why can't you simply copy both `index.html` files into one folder to aggregate them?

### Exercise 3 — Introduce an Intentional Test Failure

Temporarily change `CalculatorTest`:

~~~java
assertEquals(8, Calculator.add(3, 4));
~~~

Run **./gradlew --continue check testAggregateTestReport**. Inspect the task failure, `:calculator`'s XML, and generated artifacts. Then revert the assertion so the suite passes again.

### Exercise 4 — Test Uploading Without `always`

On a test branch, remove **if: always()** from the upload steps, trigger a test failure, and observe the artifact steps being skipped. Restore `always`; explain why **./gradlew test || true** must never be used instead.

### Exercise 5 — Change XML `outputLocation`

Set **reports.junitXml.outputLocation** on `:text` to a custom directory. Update the CI upload path accordingly. Why can a report exist while the glob still returns 0 files?

### Exercise 6 — No Tests Case

Temporarily rename the test class or configure a filter so zero tests are discovered. Inspect the `Test` task outcome and distinguish “no tests” from “all pass”.

### Exercise 7 — Reruns

Explain the difference between **mergeReruns=true** and the **test retry plugin**. When a CI parser does not understand `flakyFailure`, how should flakiness be governed?

### Exercise 8 — Matrix CI

Design Java 17/Linux and Java 21/Windows jobs with distinct artifact names. When both run 4 tests, what is the total execution count? Does the number of unique test methods change?

### Exercise 9 — Security Audit

Suppose a test intentionally prints an API token for debugging. Is setting **includeSystemOutLog=false** alone completely safe? What else must be fixed so artifacts do not leak sensitive data?

### Exercise 10 — CI Summary

Use the script in Section 15 to read XML from both modules. Run it when one test fails to inspect the failure count. Explain why the script does not replace Gradle's exit code or HTML test reports.

## 22. Self-Check Questions

1. What three result formats can a Gradle `Test` task produce?
2. Why does CI usually prefer JUnit XML over parsing HTML?
3. Does `TestReport` run JUnit tests?
4. How do you enable `useJUnitPlatform` on a `Test` task?
5. How does `testLogging` differ from `reports.html`?
6. Why do stdout/stderr in XML pose a security risk?
7. What data does `outputPerTestCase` affect?
8. If a module has two JUnit test methods, how many testcases does XML normally record?
9. When does `NO-SOURCE` differ from `SUCCESS`?
10. Does Gradle `--continue` return exit status 0 if tests fail?
11. Why should artifact uploads run `always`?
12. Why avoid `|| true` in a quality gate?
13. Why shouldn't XML files be merged with `cat`?
14. From what variant type does `test-report-aggregation` collect test results?
15. Why is the right `testSuiteName` required?
16. When does an aggregate HTML report fail to represent all CI shards?
17. Does test execution count always equal unique test method count?
18. Does `mergeReruns` trigger retries?
19. What metadata should be stored to trace an artifact back to its source commit?
20. Can a JaCoCo report replace JUnit XML?
21. How can artifact retention affect privacy?
22. Why does running `javac`/`java` on the production demo not prove JUnit reporting succeeded?

**Answer hints:** (1) HTML, XML, binary; (2) machine-readable; (3) no; (4) `useJUnitPlatform()`; (5) console vs. report files; (6) may contain secrets/PII; (7) attaches logs per testcase; (8) two executions when the suite runs normally; (9) `NO-SOURCE` executed no tests; (10) no; (11) preserve evidence after failures; (12) hides failures; (13) duplicate XML roots; (14) `verification`/`test-results`; (15) avoids missing result variants; (16) separate workspaces; (17) no; (18) no; (19) SHA, job/run/attempt, OS/JDK, task; (20) no, coverage differs from test outcomes; (21) long retention can increase exposure risk; (22) does not run JUnit or Gradle `TestReport`.

## 23. Production CI Deployment Checklist

- [ ] Required `Test` tasks are selected by **check** or explicit CI commands.
- [ ] Test sources compile and JUnit engine/launcher are on the classpath.
- [ ] `Test` tasks call **useJUnitPlatform()** when using JUnit 5.
- [ ] HTML and XML reports are enabled on the right tasks.
- [ ] CI globs cover every module and suite accurately.
- [ ] XML contains real testcases rather than 0 tests treated as passing.
- [ ] Aggregate tasks receive matching `test-results` variants and `testSuiteName`.
- [ ] When tests fail, Gradle's exit status remains non-zero.
- [ ] `--continue` is used when collecting extra results from independent tasks is desired.
- [ ] Artifact uploads use `always`/`on-failure` semantics.
- [ ] Entire HTML directories (assets plus `index.html`) are uploaded, not just `index.html`.
- [ ] XML is parsed by a JUnit publisher or XML-aware parser, never concatenated.
- [ ] Retry/matrix/shard metadata is preserved to avoid double counting.
- [ ] No secrets/PII appear in stdout, stack traces, or testcase names.
- [ ] Access permissions and artifact retention comply with policy.
- [ ] Artifact names are disambiguated by run/job/matrix when needed.
- [ ] CI verifies report existence and logs clearly when evidence is unavailable.
- [ ] Gradle Wrapper/JDK versions are valid and traceable.
- [ ] JaCoCo coverage (if used) is reported separately rather than mixed with JUnit outcomes.
- [ ] Test report paths and task reports are verified on the project's actual Gradle Wrapper.

## 24. Official Documentation

- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — The Test Report Aggregation Plugin](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html)
- [Gradle — Test Task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html)
- [Gradle — TestReport Task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.TestReport.html)
- [Gradle — The JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html)
- [Gradle — Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html)
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html)
- [GitHub Actions — Upload Artifacts](https://github.com/actions/upload-artifact)
- [GitLab — Unit Test Reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [Jenkins — JUnit Plugin](https://plugins.jenkins.io/junit/)

**Conclusion:** A trustworthy Gradle pipeline needs **real test results**, **HTML for human investigation**, **JUnit XML for CI parsing**, **proper aggregation from binary test results**, and **artifact archiving that runs even when tests fail**. Use Gradle **TestReport/test-report-aggregation** alongside **--continue**, archive per-module reports with **always**, preserve failing exit codes, and govern sensitive data. That way test results remain traceable, debuggable, and scalable across modules and CI jobs without compromising quality-gate integrity.