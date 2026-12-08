# Multi-Module Coverage Aggregation and the Limits of Percentages in Gradle

## Lesson Objectives

In a multi-module Java application, per-project JaCoCo reports are not enough to answer "how much of the entire system has been tested?". Each module differs in size, a test in one module can execute bytecode from a dependent module, and separate unit/integration test groups are not automatically combined into a single report. Simply averaging the visible coverage percentages across modules can yield an inaccurate figure.

Gradle supports **JaCoCo** and the **`jacoco-report-aggregation`** plugin to aggregate coverage data by project dependencies and JVM Test Suite names. Yet **code coverage only measures executed code**, not directly correctness, assertion quality, load resilience, security, or business requirement coverage.

This lesson enables you to:

1. Distinguish **execution data**, **JaCoCo reports**, **test results**, **aggregate reports**, and **coverage verification tasks**.
2. Read **`LINE`, `BRANCH`, `INSTRUCTION`, `METHOD`, `CLASS`, `COMPLEXITY`** counters and understand each ratio's denominator.
3. Compute overall coverage from total covered/missed counts rather than averaging module percentages.
4. Enable the **`jacoco`** plugin in Java subprojects and generate per-module HTML/XML reports.
5. Use **`jacoco-report-aggregation`** in a standalone project to collect coverage across modules.
6. Understand how Gradle selects result variants by **`testSuiteName`**, and why unit/integration suites are not automatically mixed into one report.
7. Build a runnable Java 17 Gradle lab comprising **`:core`**, **`:service`**, and **`:coverage`** using JUnit Jupiter.
8. Apply **`jacocoTestCoverageVerification`** when threshold checks are needed, without confusing per-module thresholds with aggregate thresholds.
9. Detect coverage reports with missing modules, missing tests, stale data, or altered exclusions.
10. Evaluate coverage alongside test pass/fail results, branch cases, risk-based testing, static analysis, and mutation testing.

Examples use **Groovy DSL**, with a Kotlin DSL section. Compatible Gradle Wrapper and JDK 17 are required; JUnit and JaCoCo dependencies require Maven Central, a mirror, or a local cache. Some JVM Test Suite and aggregation APIs remain marked **incubating** in Gradle documentation, so consult the docs for your exact Gradle Wrapper version.

## 1. What is coverage really?

The JaCoCo agent tracks probes as Java code executes inside the JVM. After a `Test` task runs, Gradle may produce a binary file such as:

~~~text
core/build/jacoco/test.exec
~~~

An **`.exec`** file contains execution data—it is **not** an HTML report or a file from which percentages can be read by counting bytes. To build a report, JaCoCo analyzes **execution data** alongside compiled class files and, where available, corresponding source files.

~~~text
Java classes + JUnit test
           |
           v
Gradle Test task runs JaCoCo agent
           |
           v
build/jacoco/test.exec
           |
           +----- class files/source files
           |                 |
           v                 v
              JacocoReport
                   |
             HTML / XML / CSV
                   |
             readers / CI
~~~

A module with multiple `Test` tasks can produce multiple execution data files. Each file reflects the JVM/test tasks that were instrumented. If a program is launched via an uninstrumented `JavaExec` or external process, the `Test` task's JaCoCo agent cannot record code executed inside that process.

### 1.1. Coverage differs from test pass rate

**100% tests passed**: all tests discovered and executed by the runner finished without assertion errors or failures per policy.

**100% line coverage**: JaCoCo observed that all measurable lines within the **report scope** were executed at least once.

Do not infer 100% coverage from 100% tests passed. Conversely, failing tests can still produce high coverage execution data because code ran before assertions failed. **High coverage must never be used to permit a release when tests are failing.**

### 1.2. Metric name and scope must go together

Saying "coverage reached 85%" lacks context. You must specify:

- **`LINE`** or **`BRANCH`**?
- Scope covering **`:core + :service`** or a single project?
- Which suite: **`test`**, **`integrationTest`**, or combined data?
- Which commit, JDK, and Gradle/JaCoCo versions?
- Which generated code or classes were excluded?
- Did the test process actually execute, or was the task `NO-SOURCE`/`SKIPPED`?

Without those details, two 85% figures from two CI jobs cannot reliably be compared.

## 2. JaCoCo counters

| Counter | What It Measures | Interpretation Limits |
| --- | --- | --- |
| **INSTRUCTION (C0)** | Executed bytecode instructions | Does not equal line count or correctness |
| **LINE** | Source lines with at least one executed instruction | A line with multiple branches can still be marked covered |
| **BRANCH (C1)** | Branches of `if` and `switch` statements | Does not cover all condition combinations or exception paths |
| **METHOD** | Methods with at least one executed instruction | Does not guarantee all cases were tested |
| **CLASS** | Classes with at least one executed method | Does not measure test quality for that class |
| **COMPLEXITY** | Cyclomatic complexity split into missed/covered | Hints at intricate paths, not a correctness score |

### 2.1. `LINE` is not equivalent to `BRANCH`

~~~java
public int fee(boolean express) {
    return express ? 30 : 10;
}
~~~

If tests only call **`fee(true)`**, the return line executed, yet the branch returning `10` was never exercised. Thus a line can appear covered in a `LINE` report while the `BRANCH` report shows only partial coverage.

### 2.2. Branch coverage still does not measure everything

JaCoCo counts branches of `if`/`switch`. Per JaCoCo Coverage Counter docs, **exception handling is not counted as a branch** in that metric's definition. Therefore, a method with `if/else` and `throw/catch` needs dedicated error-path tests; 100% branch coverage does not prove exception scenarios are thoroughly tested.

Two independent booleans have four combinations. Tests can hit true/false for each boolean individually while missing specific combined interactions. For high-risk business rules, use decision tables, boundary/property-based tests, and security negative cases.

### 2.3. `METHOD`/`CLASS` is not test-case count

A class whose constructor executes counts toward class coverage even if its critical methods were never called. A method invoked once counts as covered even when most branches remain untested.

Because counters are bytecode-based, compiler-generated methods, lambdas, records, or bytecode transformations can affect percentages. When upgrading Java or JaCoCo versions, compare source code, class files, and counter definitions before concluding tests got better or worse.

### 2.4. The exact formula

For a given counter type, where **`C = covered`** and **`M = missed`**:

~~~text
total = C + M
ratio = C / total               (for total > 0)
percent = ratio * 100
~~~

When **`total = 0`**, the ratio is undefined under this formula; do not assume 100%. Inspect actual API/report values and understand why the module/scope had no measurable code.

## 3. Multi-module aggregation must be weighted

Analytical error: computing **`(coverageA + coverageB)/2`** when two modules have different line counts.

### 3.1. Simple example

| Module | Covered LINE | Missed LINE | LINE % |
| --- | ---: | ---: | ---: |
| `core` | 10 | 0 | 100% |
| `service` | 0 | 90 | 0% |
| Total | 10 | 90 | 10% |

The unweighted average of module scores is **50%**, yet actual coverage across the **100 measured lines** is **10%**.

~~~text
Unweighted module average = (100% + 0%) / 2 = 50%
Real aggregate LINE = 10 / (10 + 90) * 100 = 10%
~~~

### 3.2. Formula for N modules

~~~text
coveredTotal = sum(covered_i)
missedTotal = sum(missed_i)
aggregatePercent =
    100 * coveredTotal / (coveredTotal + missedTotal)
~~~

This formula applies to the **same counter type**, across non-overlapping modules with consistent scoping. If an XML report has counters at report/package/class/method levels, **do not sum across all four levels**, as they summarize the same bytecode at nested granularities.

### 3.3. Java 17 program verifying the math

Create **`CoverageMath.java`**:

~~~java
import java.util.List;
import java.util.Locale;

public final class CoverageMath {
    record Module(String name, long covered, long missed) {
        double percent() {
            long total = covered + missed;
            return total == 0 ? Double.NaN
                    : covered * 100.0 / total;
        }
    }

    public static void main(String[] args) {
        List<Module> modules = List.of(
                new Module("core", 10, 0),
                new Module("service", 0, 90)
        );

        long covered = 0;
        long missed = 0;
        double sumPercent = 0.0;

        for (Module module : modules) {
            System.out.printf(
                    Locale.ROOT, "%s: %.2f%%%n",
                    module.name(), module.percent()
            );
            covered += module.covered();
            missed += module.missed();
            sumPercent += module.percent();
        }

        System.out.printf(
                Locale.ROOT,
                "Average: %.2f%%%n", sumPercent / modules.size()
        );
        System.out.printf(
                Locale.ROOT,
                "Aggregate: %.2f%%%n",
                covered * 100.0 / (covered + missed)
        );
    }
}
~~~

Run:

~~~bash
javac --release 17 CoverageMath.java
java CoverageMath
~~~

Exact stdout:

~~~text
core: 100.00%
service: 0.00%
Average: 50.00%
Aggregate: 10.00%
~~~

This is merely a standalone program calculating on **hypothetical figures**, not parsing JaCoCo XML. It demonstrates why averaging per-module percentages cannot represent overall codebase coverage.

### 3.4. Even a weighted average is not a quality score

A large module full of easily covered DTOs/getters can pull the total to 90%, while a small authorization module sits at 10% branch coverage. The headline number looks great while risk goes unchecked.

Drill down by **module, package, and class**, paying attention to high-risk code rather than only the top-line dashboard number.

## 4. Enabling JaCoCo in a Java module

Apply the core plugin:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}
~~~

When applied alongside the Java plugin, Gradle creates **`jacocoTestReport`** and **`jacocoTestCoverageVerification`**, and `Test` tasks are instrumented with JaCoCo per conventions.

### 4.1. Generating HTML/XML

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        html.required = true
        xml.required = true
        csv.required = false
    }
}
~~~

For JUnit Jupiter, framework/launcher dependencies are still required in `dependencies`. **`useJUnitPlatform()`** only selects the test runner.

### 4.2. `jacocoTestReport` does not automatically run tests

Gradle documentation states explicitly that **`jacocoTestReport` has no default `dependsOn test`**. If running the report should require test data, declare **`dependsOn`** as above.

Alternatively, you can use:

~~~groovy
tasks.named('test') {
    finalizedBy tasks.named('jacocoTestReport')
}
~~~

**`finalizedBy`** creates a finalizer relationship; depending on context, Gradle schedules the report after the test task runs. It does not replace ensuring the test suite actually executes in CI.

### 4.3. Default outputs

Typical paths:

~~~text
build/jacoco/test.exec
build/reports/jacoco/test/html/index.html
build/reports/jacoco/test/jacocoTestReport.xml
~~~

XML only appears when enabled in report configuration. Names/directories can vary by Gradle version or when an organization changes `reportsDirectory`; configure CI against task outputs rather than unverified hard-coded paths.

## 5. How `jacoco-report-aggregation` works

The **`jacoco-report-aggregation`** plugin gathers JaCoCo execution data from project dependencies via **variant-aware resolution**, then builds a unified report over matching class files and sources.

### 5.1. Which project applies which plugin?

A learning layout:

~~~text
gradle-coverage-lab
├── :core        java-library + jacoco
├── :service     java-library + jacoco
└── :coverage    base + jacoco-report-aggregation
~~~

The Java modules produce test execution data. The **`:coverage`** utility project needs no Java code; its sole job is collecting and publishing the aggregated report.

### 5.2. Automatic reports versus manual reports

Gradle offers two modes:

- **A project with JVM Test Suite + `jacoco-report-aggregation`**: the plugin can automatically create reporting objects for suite names, such as **`testCodeCoverageReport`**.
- **A standalone utility project applying only `base` + `jacoco-report-aggregation`**: you must explicitly declare a **`JacocoCoverageReport`** object with **`testSuiteName = 'test'`** and configure **`jacocoAggregation`** project dependencies.

Do not just apply the plugin at the root expecting every module to show up automatically. Aggregation pulls matching direct and transitive project dependencies; verify the dependency graph includes every module you intend to aggregate.

### 5.3. Matching by test suite name

When selecting data from projects, Gradle matches variants using attributes:

~~~text
org.gradle.category         = verification
org.gradle.testsuite.name   = test
org.gradle.verificationtype = jacoco-results
~~~

It does not accidentally pull production JARs merely because a dependency edge exists. If a report configures **`testSuiteName='test'`**, a separate suite named **`integrationTest`** is not automatically merged into that report.

### 5.4. The aggregation plugin is not a coverage gate on its own

**`jacoco-report-aggregation`** creates a backing **`JacocoReport`** task and reports; it does not enforce a global threshold like `LINE >= 80%`. A quality gate requires a separate policy or verification task. Successfully generating the aggregate report does not guarantee high coverage.

### 5.5. JaCoCo aggregation differs from Test Report Aggregation

- **`jacoco`**: instruments Java tests and produces per-module execution data/reports.
- **`jacoco-report-aggregation`**: aggregates code coverage.
- **`test-report-aggregation`**: aggregates test pass/fail results, test counts, and test reports.
- **`jvm-test-suite`**: models test sources, frameworks, dependencies, and test targets.

Do not equate **100 tests passed** in an aggregated test report with **100% lines covered** in JaCoCo.

## 6. Complete multi-module Java 17 lab

The lab includes **`:core`** for pricing calculation, **`:service`** depending on `:core`, and **`:coverage`** for reporting. Tests intentionally leave some branches uncovered so the report is informative to inspect.

### 6.1. Directory tree

~~~text
gradle-coverage-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── core/
│   ├── build.gradle
│   └── src/
│       ├── main/java/lab/core/PriceCalculator.java
│       └── test/java/lab/core/PriceCalculatorTest.java
├── service/
│   ├── build.gradle
│   └── src/
│       ├── main/java/lab/service/Checkout.java
│       └── test/java/lab/service/CheckoutTest.java
└── coverage/
    └── build.gradle
~~~

Obtain the **Gradle Wrapper** generated by Gradle or from a trusted project—never fabricate `gradle-wrapper.jar`. Ensure Gradle is compatible with JDK 17 and the aggregation APIs used; JUnit Jupiter/JaCoCo dependencies require Maven Central or an internal mirror/cache.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-coverage-lab'

include 'core', 'service', 'coverage'
~~~

### 6.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}
~~~

Root does not apply `jacoco` globally everywhere; each subproject owns the plugins and dependencies appropriate to it.

### 6.4. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'jacoco'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

jacoco {
    toolVersion = '0.8.15'
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        html.required = true
        xml.required = true
    }
}
~~~

**`toolVersion=0.8.15`** is an example version used in modern Gradle docs; real projects should follow organizational policy and JDK/Gradle compatibility. JUnit BOM prevents version skew across JUnit components.

### 6.5. `core/src/main/java/lab/core/PriceCalculator.java`

~~~java
package lab.core;

public final class PriceCalculator {
    public int finalPrice(int cents, boolean loyalCustomer) {
        if (cents < 0) {
            throw new IllegalArgumentException("negative price");
        }
        return loyalCustomer ? cents - cents / 10 : cents;
    }
}
~~~

Cases to consider: loyal customer, regular customer, negative price. The initial lab only tests the first two, leaving the negative path for an exercise.

### 6.6. `core/src/test/java/lab/core/PriceCalculatorTest.java`

~~~java
package lab.core;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public final class PriceCalculatorTest {
    @Test
    void loyalCustomerGetsDiscount() {
        assertEquals(
                90,
                new PriceCalculator().finalPrice(100, true)
        );
    }

    @Test
    void regularCustomerPaysFullPrice() {
        assertEquals(
                100,
                new PriceCalculator().finalPrice(100, false)
        );
    }
}
~~~

Assertions check concrete expected results; never write tests that call methods and ignore outputs.

### 6.7. `service/build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'jacoco'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

jacoco {
    toolVersion = '0.8.15'
}

dependencies {
    implementation project(':core')

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        html.required = true
        xml.required = true
    }
}
~~~

**`implementation project(':core')`** provides `:core`'s compiled library code to `:service`. While `:service`'s JaCoCo test agent can record probes executed in `:core` classes, `:service`'s local `JacocoReport` normally covers only `:service`'s `sourceSets.main`; hence an aggregate report is needed for broader visibility.

### 6.8. `service/src/main/java/lab/service/Checkout.java`

~~~java
package lab.service;

import lab.core.PriceCalculator;

public final class Checkout {
    public int total(
            int cents, boolean loyalCustomer,
            boolean expressDelivery
    ) {
        int discounted = new PriceCalculator()
                .finalPrice(cents, loyalCustomer);

        if (expressDelivery) {
            return discounted + 30;
        }
        return discounted + 10;
    }
}
~~~

### 6.9. `service/src/test/java/lab/service/CheckoutTest.java`

~~~java
package lab.service;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public final class CheckoutTest {
    @Test
    void loyalCustomerNormalDelivery() {
        assertEquals(
                100,
                new Checkout().total(100, true, false)
        );
    }
}
~~~

Explanation: 100 minus 10% is 90; normal delivery adds 10 for **100**. There is no `expressDelivery=true` test yet; inspect `Checkout`'s missed branches in JaCoCo.

### 6.10. `coverage/build.gradle`

~~~groovy
plugins {
    id 'base'
    id 'jacoco-report-aggregation'
}

repositories {
    mavenCentral()
}

dependencies {
    jacocoAggregation project(':core')
    jacocoAggregation project(':service')
}

reporting {
    reports {
        testCodeCoverageReport(JacocoCoverageReport) {
            testSuiteName = 'test'
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('testCodeCoverageReport')
}
~~~

This is the proper utility aggregator configuration for modern Gradle:

- **`jacocoAggregation`** explicitly lists the two modules to collect coverage from.
- **`testSuiteName='test'`** pulls data from the matching `test` suite of both Java projects.
- **`testCodeCoverageReport`** is the report task created by the plugin for that report object.
- **`:coverage:check`** will generate the report because we wired the task dependency.
- No Java classes are needed in `:coverage`.

**Version note:** older Gradle examples used property **`testType`**; newer APIs use **`testSuiteName`**. Do not mix both syntaxes in the same script. JVM Test Suite and aggregation plugins still have incubating APIs, so run with your chosen Gradle Wrapper and consult that version's docs.

### 6.11. Running per-module reports

Linux/macOS:

~~~bash
./gradlew :core:test :core:jacocoTestReport
./gradlew :service:test :service:jacocoTestReport
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :core:test :core:jacocoTestReport
.\gradlew.bat :service:test :service:jacocoTestReport
~~~

Typical HTML directories:

~~~text
core/build/reports/jacoco/test/html/index.html
service/build/reports/jacoco/test/html/index.html
~~~

Each module's XML report is enabled in `build.gradle`. If actual paths differ, inspect task outputs or `reportsDirectory` settings.

### 6.12. Running the aggregate report

Linux/macOS:

~~~bash
./gradlew :coverage:testCodeCoverageReport
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :coverage:testCodeCoverageReport
~~~

Gradle collects matching JaCoCo result variants from project dependencies and builds a unified report for the **`test`** suite, typically at:

~~~text
coverage/build/reports/jacoco/testCodeCoverageReport/
├── html/index.html
└── testCodeCoverageReport.xml
~~~

**Verify the artifact path actually written by Gradle**, as the reporting directory can be reconfigured or vary by version. Do not predict exact percentage figures for the lab prior to execution: counters depend on compiled bytecode, class/source scope, and JaCoCo/JDK versions.

### 6.13. Running the lifecycle

~~~bash
./gradlew :coverage:check
~~~

Because **`:coverage:check` depends on `testCodeCoverageReport`**, this command generates the aggregate report. It **does not fail automatically** on low `LINE` or `BRANCH` coverage; enforcing thresholds requires a separate coverage verification policy.

To inspect which tasks will execute:

~~~bash
./gradlew :coverage:testCodeCoverageReport --dry-run
~~~

**`--dry-run` does not execute tests**; it only previews the graph. Do not use it as evidence that reports exist or tests passed.

### 6.14. Collecting reports when a test fails

~~~bash
./gradlew :coverage:testCodeCoverageReport --continue
~~~

Per Gradle docs, **`--continue`** allows independent tasks to keep running after a failure to gather additional reports. This does not guarantee every artifact exists if a test task failed to run; the overall build must still be treated as failed when tests fail.

**Never set `ignoreFailures=true` to turn a test failure into a green pipeline just to read coverage.**

### 6.15. Enabling CSV if required by CI

Optional addition in `coverage/build.gradle`:

~~~groovy
tasks.named('testCodeCoverageReport', JacocoReport) {
    reports {
        html.required = true
        xml.required = true
        csv.required = true
    }
}
~~~

Default aggregate reports in modern Gradle generate HTML/XML; this enables CSV as well. When a dashboard reads percentages, prefer **`covered`/`missed` counters** from XML/CSV rather than parsing HTML or averaging displayed percentages.

## 7. Limitations when aggregating multiple suites

### 7.1. Aggregation matches by suite name, not all tasks

Suppose a module uses JVM Test Suites:

~~~groovy
testing {
    suites {
        test {
            useJUnitJupiter('5.11.4')
        }
        integrationTest(JvmTestSuite) {
            useJUnitJupiter('5.11.4')
            dependencies {
                implementation project()
            }
        }
    }
}
~~~

This is a **fragment inside a Java project**, not a complete `build.gradle`. If the aggregator only configures `testSuiteName='test'`, coverage from **`integrationTest`** is not automatically merged into the `test` report. To produce a separate report for `integrationTest`, declare in the aggregator project:

~~~groovy
reporting {
    reports {
        integrationTestCodeCoverageReport(JacocoCoverageReport) {
            testSuiteName = 'integrationTest'
        }
    }
}
~~~

Prerequisite: producer modules must expose suite/result variants named `integrationTest` instrumented by JaCoCo. If a module only defines a manual `Test` task outside JVM Test Suite variants, the aggregation plugin may not pick up its data as expected.

### 7.2. Two reports do not equal a merged report

**`testCodeCoverageReport`** and **`integrationTestCodeCoverageReport`** are **two separate reports**. Do not average `LINE %` across the two reports and call it combined coverage; the same class may be instrumented by both, and denominators may overlap.

True merging requires a single `JacocoReport` fed the right **class files + source files + execution data from both test tasks**, avoiding double counting. You can configure a custom report per project and design an appropriate cross-project mechanism if needed.

### 7.3. Merging multiple `Test` tasks within one Java project

Current Gradle JaCoCo documentation illustrates this pattern:

~~~groovy
def testTasks = tasks.withType(Test)
def allExecutionData = files()

testTasks.configureEach {
    def ext = extensions.getByType(JacocoTaskExtension)
    allExecutionData.from(provider { ext.destinationFile })
}

tasks.register('allSuitesCoverageReport', JacocoReport) {
    dependsOn testTasks
    executionData allExecutionData
    sourceSets sourceSets.main

    reports {
        html.required = true
        xml.required = true
    }
}
~~~

This is a **fragment for a Java project applying `jacoco`**, requiring actual `Test` tasks to exist. Do not pass **`executionData(testTasks)`** directly inside **`tasks.register`** if API/Gradle mutation guards reject it; use a `FileCollection` populated via **`configureEach`** and **`Provider`** per the documentation pattern.

**`executionData` does not create a task execution dependency automatically.** **`dependsOn testTasks`** is what ensures tests in scope run before the report.

### 7.4. Multiple targets in one suite

A `JvmTestSuite` can define targets running Java 17 and Java 21 sharing the same sources. Gradle 8.x/9.x introduced changes to APIs and result variant exports for multi-target suites. Do not assume each target becomes a separate suite name or independent report; inspect your Gradle Wrapper version and actual `outgoingVariants`.

### 7.5. A test in one module can cover another module

`:service` tests call **`PriceCalculator`** from `:core`. Execution data from `:service`'s test process may contain probes for `:core` classes. Including them in `:core` or aggregate reports requires `:core`'s class files and matching execution data. `:service`'s local report will not automatically show `:core`'s sources if `JacocoReport` only reads `:service`'s `sourceSets.main`.

That is why you must inspect the **module/class list in the report**, not just the overall percentage.

### 7.6. If a module is omitted, the denominator shrinks

If **`:payment`** is missing from the `jacocoAggregation` graph or lacks a matching coverage variant, the report does not treat its classes as uncovered—it omits them. A dashboard can suddenly jump from 75% to 90% **without adding a single test** simply due to a scope change.

Every aggregate policy must cross-check the expected module list against the actual modules listed in the report.

## 8. Reading XML/HTML at the right level

### 8.1. What to inspect in HTML

In JaCoCo HTML, look at:

- Packages/classes that are completely red or completely missing.
- Methods with high missed complexity.
- Yellow branches: conditions only partially exercised.
- High-risk code paths: authorization, payment, migration, error handling.
- Covered/missed counter numbers, not just percentages.
- Changes after a PR: were tests added, or were exclusions merely altered?

HTML is a tool for reviewers. XML is machine-readable data for CI.

### 8.2. Abbreviated XML counter example

~~~xml
<report name="example">
    <counter type="INSTRUCTION" missed="9" covered="41"/>
    <counter type="BRANCH" missed="4" covered="6"/>
    <counter type="LINE" missed="10" covered="90"/>
</report>
~~~

This is a **structural example**, not the lab's actual XML. It gives:

- `INSTRUCTION` = 41/50 = 82%.
- `BRANCH` = 6/10 = 60%.
- `LINE` = 90/100 = 90%.

Real JaCoCo XML contains counters at **`report`, `package`, `class`, `method`, and `sourcefile`** levels. For overall totals, read counters at the **`report` level** (or use an appropriate aggregation API). **Never sum counters across nested levels**, as the same classes are counted repeatedly.

### 8.3. Do not mix counter types

Invalid formula:

~~~text
(covered LINE of core + covered BRANCH of service)
----------------------------------------------------
(total LINE of core + total BRANCH of service)
~~~

Sum `LINE` separately, `BRANCH` separately, and `INSTRUCTION` separately. In dashboards, name metrics clearly as **`aggregateLineCoverage`** and **`aggregateBranchCoverage`**.

### 8.4. Do not mix execution data with bytecode from another version

If tests ran on commit A while reporting used class files from commit B, JaCoCo can report class mismatches or discard probes. CI should produce tests and reports from **the exact same commit, compiled outputs, and toolchain policy**.

Never forcibly merge `.exec` files from different builds by concatenating raw bytes. Use Gradle-modeled report tasks and execution data inputs.

## 9. Coverage verification differs from reporting

A Java project with the JaCoCo plugin gets **`jacocoTestCoverageVerification`**. This task checks threshold rules and **is not a default dependency of `check`**.

### 9.1. A `LINE` rule for a module

Add to **`core/build.gradle`** or **`service/build.gradle`** when the team wants a gate:

~~~groovy
tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.named('test')

    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.70
            }
        }
    }
}
~~~

**`0.70` means 70%**, not 70 lines. This is an **example policy**, not a universally recommended Gradle threshold. Teams must choose thresholds fitting their module's risk and role.

### 9.2. Wiring into `check` to actually fail the pipeline

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

Now **`:core:check`** or **`:service:check`** can fail when thresholds are missed. This **does not make `:coverage:testCodeCoverageReport` enforce an aggregate ratio automatically**.

### 9.3. Gating both `BRANCH` and `LINE`

~~~groovy
tasks.named('jacocoTestCoverageVerification') {
    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.70
            }
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.60
            }
        }
    }
}
~~~

This is a **replacement fragment** for the single rule above; do not blindly copy both. A module without branches needs its own policy consideration; avoid rigid `BRANCH` gates where the metric is meaningless.

### 9.4. Aggregate gates must be designed explicitly

The aggregation plugin creates a backing **`JacocoReport`** task; it **does not automatically create an aggregate `JacocoCoverageVerification`** with a chosen minimum. If an organization wants an aggregate threshold, it can:

- Parse root-level counters from aggregate XML using a tested CI tool.
- Build a custom coverage verification task using exact **`executionData` and class/source directories**.
- Use an external quality service with clear scope and counter policies.

Ensure **test failures still fail the build** and **reports include all expected modules**; otherwise an aggregate gate could pass on a shrunken denominator.

## 10. Limitations of coverage percentages

### 10.1. A test without assertions still raises coverage

~~~java
@Test
void runsWithoutCheckingResult() {
    new PriceCalculator().finalPrice(100, false);
}
~~~

This executes the lines/method yet proves nothing about output correctness. **Coverage does not inspect assertion quality.**

### 10.2. 100% `LINE` does not prove 100% business scenarios

A method can return valid results on happy paths while never testing negative inputs, `null`, boundaries, integer overflow, timeouts, or unauthorized callers. Even if every line ran, those behaviors may still be broken.

### 10.3. 100% `BRANCH` does not prove all paths

Two independent conditions have four combinations. Covering each true/false individually does not necessarily test all four. Nor does JaCoCo count exception handling as `BRANCH`. Use decision tables and combinatorial/property-based testing where needed.

### 10.4. Omitted modules create "inflated" percentages

If untested code is excluded from the aggregate project graph, it leaves the denominator. Compare the expected module list against the measured module list on every report.

### 10.5. Generated code and exclusions

Excluding generated DTOs or vendor-generated adapters may be reasonable, but excluding controller or security packages due to low coverage is an anti-pattern. Every exclusion shifts the denominator; require code review and versioned scope changes in Git.

### 10.6. Coverage does not measure risk

A module full of getters/boilerplate can reach 95%, while validation/security logic sits at 10%. Relying on a single system-wide percentage lets large low-risk areas "dilute" critical code.

Classify **critical packages** and apply branch/negative tests plus independent review rather than treating one percentage as a certificate of quality.

### 10.7. Coverage does not measure performance or concurrency

JaCoCo does not replace p95/p99 latency, throughput, memory profiling, race-condition testing, load testing, or resilience verification. Nor does it detect vulnerable CVEs in dependencies or security misconfigurations.

### 10.8. Mutation testing complements assertions

Mutation testing introduces small code changes (operators, conditionals, return values) to verify whether tests catch them. A suite with 95% `LINE` coverage yet a low mutation score likely lacks strong assertions. Mutation testing also has limits around equivalent mutants and runtime cost, so use it selectively as a supplement.

### 10.9. Coverage rising by deleting code does not mean better tests

A PR deleting large chunks of uncovered code can raise the overall ratio without adding any tests. A PR adding solid new production code before tests are finished can lower the ratio. Reviewers must inspect **diffs + reports**, not just dashboard trends.

### 10.10. Test failures remain failures

JaCoCo records probes as code executes, regardless of whether an assertion fails afterward. A build with failing tests can still report 100% coverage. Pipelines must never let passing coverage thresholds override test failures.

## 11. Improving the lab with meaningful tests

Add an import and test to **`PriceCalculatorTest.java`**:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativePrice() {
    assertThrows(
            IllegalArgumentException.class,
            () -> new PriceCalculator().finalPrice(-1, true)
    );
}
~~~

This is a **fragment** to place inside the existing test class, not a standalone Java file.

Add to **`CheckoutTest.java`**:

~~~java
@Test
void expressDeliveryAddsSurcharge() {
    assertEquals(
            120,
            new Checkout().total(100, true, true)
    );
}
~~~

100 minus 10% is 90; express adds 30 for **120**.

Add a regular-customer test:

~~~java
@Test
void regularNormalDelivery() {
    assertEquals(
            110,
            new Checkout().total(100, false, false)
    );
}
~~~

Re-run Gradle tests and the aggregate report, and watch missed branches/lines change. **Do not pre-assert an exact percentage**: compiled bytecode, instrumented probes, Java version, and class scope determine exact counters.

Even with these three tests added, cases like integer overflow, rounding cents, missing user data, out-of-range inputs, or concurrency may still remain untested.

## 12. Debugging reports with missing modules or wrong scope

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Missing **`testCodeCoverageReport`** | Aggregator lacks reporting object or wrong Gradle API version | Check `build.gradle`, Wrapper, and `tasks --all` |
| Report contains only `:service` | Failed to resolve `:core` result variant | Check `jacocoAggregation` and `outgoingVariants` |
| Report shows 0% despite tests running | Agent did not write data or source/classes mismatch | Check `build/jacoco`, `Test` tasks, and classfiles |
| **`NO-SOURCE`** | Wrong source root or test classes uncompiled | Check `src/test/java` and `compileTestJava` |
| **`SKIPPED`** report | No valid execution data | Check test task dependencies and `.exec` files |
| Report missing `integrationTest` | Only `test` suite name selected | Create a separate report or custom merge |
| Unusually high report after exclusion change | Denominator shrank | Compare class lists, file filters, and Git diff |
| Passes locally, missing data in CI | Differing test tasks, cache, JDK, repos, or Gradle version | Run with identical Wrapper/CI settings; inspect artifacts |
| JaCoCo class mismatch | `.exec` and classfiles come from different builds | Generate reports from the same commit/outputs |
| Missing XML | `xml.required=false` or report never ran | Enable XML and run task |
| `jacocoTestReport` skips running tests | Missing default `dependsOn` | Add `dependsOn test` |
| Coverage verification skips during `check` | Task not wired | Add `check.dependsOn` explicitly |
| Aggregate report passes when low | Reporting is not a gate | Add dedicated verification |
| No matching coverage variant | Producer lacks matching JaCoCo/JVM suite variant | Apply plugin properly and inspect `outgoingVariants` |
| Test Report Aggregation has data, JaCoCo does not | Two different report types | Check JaCoCo agent and coverage plugin |
| Compiled with newer Java, older JaCoCo | JaCoCo agent lacks support for bytecode version | Upgrade to compatible `toolVersion` |

### 12.1. Debugging commands

~~~bash
./gradlew projects
./gradlew :core:tasks --all
./gradlew :service:tasks --all
./gradlew :coverage:tasks --all
./gradlew :core:outgoingVariants
./gradlew :service:outgoingVariants
./gradlew :coverage:dependencies --configuration jacocoAggregation
./gradlew :coverage:testCodeCoverageReport --info
~~~

Verify: (1) `Test` tasks exist, (2) producers expose variants matching the **test suite name**, (3) aggregator resolves all project dependencies, and (4) test execution data files come from the same build.

**`--dry-run` only schedules tasks without running tests**; never treat `BUILD SUCCESSFUL` from a dry run as proof of a quality gate.

## 13. Kotlin DSL for the aggregator project

Equivalent **`coverage/build.gradle.kts`**:

~~~kotlin
plugins {
    base
    id("jacoco-report-aggregation")
}

repositories {
    mavenCentral()
}

dependencies {
    jacocoAggregation(project(":core"))
    jacocoAggregation(project(":service"))
}

reporting {
    reports {
        create<JacocoCoverageReport>("testCodeCoverageReport") {
            testSuiteName = "test"
        }
    }
}

tasks.named("check") {
    dependsOn(tasks.named("testCodeCoverageReport"))
}
~~~

This Kotlin DSL applies to **`:coverage`** using **`base`** + aggregation. Java modules still need **`java-library` + `jacoco`** and JUnit dependencies.

A Java module in Kotlin DSL can configure reporting as:

~~~kotlin
plugins {
    java
    jacoco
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
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required = true
        html.required = true
    }
}
~~~

For **`:service`**, also add **`implementation(project(":core"))`** and choose **`java-library`** when corresponding library variants/semantics are needed. Do not paste Kotlin syntax into Groovy `build.gradle`, as syntax differs.

## 14. Designing a team coverage quality policy

A coverage policy document should specify:
- List of included modules.
- Suite names: unit/integration/functional.
- Metrics and thresholds: `LINE`, `BRANCH`, critical packages.
- Exclusion rules, generated code, source directories.
- Gradle Wrapper, JaCoCo, and JDK versions.
- Handling failed, `NO-SOURCE`, or ignored tests.
- Who approves exceptions and how baselines are updated.
- CI report artifacts and retention periods.

### 14.1. Quality tiers

| Tier | Example Requirement | Why |
| --- | --- | --- |
| Test correctness | Tests have assertions and must pass | Coverage cannot replace pass/fail test checks |
| Scope correctness | All defined modules/suites included | Never accept dashboards with a missing denominator |
| Aggregate `LINE` | Meets organization-approved baseline/threshold | Tracks overall project coverage |
| Module/critical `BRANCH` | Dedicated minimum for risky code | Prevents small critical areas from being masked by large modules |
| Changed code | Behavior changes have corresponding tests | Focuses on new PR quality |
| Security/performance | Specialized tests when needed | Properties coverage does not measure |

Numbers like **70%, 80%, 90%** are merely examples. No single threshold fits every project. The goal is **honest metrics + risk-based decisions**, not pushing developers to write meaningless tests to game scores.

### 14.2. New code must be reviewed by behavior

Rather than saying "PRs must raise coverage by at least 1%", examine:
- Which cases changed?
- Which error paths need regression tests?
- Are negative and edge cases covered?
- Do assertions verify outputs and side effects?
- Do integration tests run in the right environment?
- Were any sources/counters dropped from the new report?

A PR whose overall coverage stays unchanged can still substantially improve quality through tests for critical paths.

### 14.3. Do not equate coverage with security

100% coverage on happy paths does not test broken authorization, forged requests, malicious payloads, or race conditions. When reviewing sensitive systems, add threat-based tests, fuzzing, policy checks, static analysis, and dependency verification.

## 15. Exercises with answers

### Exercise 1 — Wrong average

`:core` 10/10 covered, `:service` 0/90.

**Answer:** module average = 50%, aggregate line coverage = 10%.

### Exercise 2 — Test pass rate

20 tests all pass yet `LINE = 40%`.

**Answer:** 100% pass rate does not mean 100% code coverage; plenty of code was never executed by tests.

### Exercise 3 — `LINE` vs. `BRANCH`

An `if/else` line executes only the true branch.

**Answer:** the line may count as covered while the false branch remains missed; add a test hitting the false path.

### Exercise 4 — Report task produces no data

Running `jacocoTestReport` before `test` has run.

**Answer:** report does not `dependsOn test` by default. Run `test` first or configure `dependsOn`/`finalizedBy` appropriately.

### Exercise 5 — Report missing `:core`

**Answer:** check the `jacocoAggregation` graph, producer `jacoco` plugin, `outgoingVariants`, suite name, and execution data.

### Exercise 6 — Need to combine unit and integration tests?

**Answer:** JaCoCo aggregation groups by suite name and typically generates separate reports. True merging requires a custom `JacocoReport` fed scoped execution data and classfiles.

### Exercise 7 — One suite with multiple targets?

**Answer:** targets may share sources and produce separate `Test` tasks. Consult your Gradle version docs to understand how variants aggregate; do not assume each target becomes a differently named suite.

### Exercise 8 — Report jumps from 70% to 90% with no new tests

**Answer:** check exclusions, modules dropped from the graph, source/class directories, and tool versions before celebrating.

### Exercise 9 — Coverage Verification and `check`

**Answer:** `jacocoTestCoverageVerification` is not invoked by `check` by default; if policy requires a gate, wire the task via `dependsOn`.

### Exercise 10 — One module passes 80%; is the whole repo 80%?

**Answer:** no. A module-scoped verification task does not check the repo-wide aggregate ratio.

### Exercise 11 — Does 100% `BRANCH` test all exceptions?

**Answer:** no. JaCoCo defines branches for `if`/`switch` and does not count exception handling as branches.

### Exercise 12 — XML report has counters at package and root

**Answer:** use root-level counters for totals; never sum counters across nested levels.

### Exercise 13 — Test calls a method without asserting

**Answer:** coverage rises without catching incorrect outputs. Add meaningful assertions and negative tests.

### Exercise 14 — `.exec` from commit A, classfiles from commit B

**Answer:** `.exec` and bytecode identities may be incompatible; generate tests and reports from the same compiled outputs/commit.

### Exercise 15 — Security code covered on happy path

**Answer:** unauthorized/boundary/negative cases and domain review are still needed. Coverage does not prove security policy correctness.

### Exercise 16 — Build fails tests yet coverage is high

**Answer:** the build still fails. Never use coverage to override test failures.

### Exercise 17 — Test in `:service` calls `:core`

**Answer:** execution probes may cover `:core`, yet reporting needs `:core`'s classes/sources and proper aggregation; `:service`'s local report is not a full report for all project code.

### Exercise 18 — When to choose custom aggregation?

**Answer:** when merging multiple suites/processes or when projects do not publish matching coverage variants. Test aggregator logic carefully and avoid double counting.

## 16. Pre-publication coverage checklist

- [ ] Confirmed every target module is present in the aggregate graph?
- [ ] Did `Test` tasks actually execute without unexpected `NO-SOURCE`/`SKIPPED`?
- [ ] Do producers expose JaCoCo execution data/result variants?
- [ ] Does the report specify the right `testSuiteName` and cover all required suite names?
- [ ] Not confusing JUnit Test Reports with JaCoCo Coverage Reports?
- [ ] Not averaging percentages across modules with different denominators?
- [ ] Explicitly stated whether `LINE`, `BRANCH`, or `INSTRUCTION` is reported?
- [ ] XML counters read at the right level without double counting?
- [ ] Execution data comes from the same compiled class file version?
- [ ] Generated-code exclusions justified and reviewed?
- [ ] High-risk packages inspected separately rather than diluted in totals?
- [ ] Do tests have meaningful assertions and negative/boundary cases?
- [ ] Does CI still fail when tests fail?
- [ ] Is `jacocoTestReport` wired to `Test` when report generation is required?
- [ ] Are coverage thresholds enforced by a dedicated verification task/gate?
- [ ] Not confusing an aggregate report with an aggregate quality gate?
- [ ] Are JaCoCo/Gradle/JDK versions compatible and documented?
- [ ] Are HTML/XML artifacts archived by CI with appropriate scope?
- [ ] Does the baseline/quality policy have an owner, review cadence, and sensible thresholds?

## Official references

- [Gradle — The JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): Test agents, `JacocoReport`, verification rules, multiple suites, and outgoing variants.
- [Gradle — JaCoCo Report Aggregation](https://docs.gradle.org/current/userguide/jacoco_report_aggregation_plugin.html): `jacocoAggregation`, report objects, `testSuiteName`, manual/automatic aggregation.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): suite names, targets, JUnit framework, and variants.
- [Gradle — Testing Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task, JUnit runtime, and CI reporting.
- [Gradle — Test Report Aggregation](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html): test pass/fail results, distinct from code coverage.
- [JaCoCo — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html): exact definitions of `LINE`, `BRANCH`, `INSTRUCTION`, `METHOD`, `CLASS`, and `COMPLEXITY`.
- [Gradle — Upgrading within 8.x](https://docs.gradle.org/current/userguide/upgrading_version_8.html): changes to JVM Test Suite/aggregation APIs.
- [Gradle — Java compatibility](https://docs.gradle.org/current/userguide/compatibility.html): Gradle Wrapper and JDK versions.

**Conclusion:** Multi-module coverage must be derived from **summed counters across the right modules, test suites, and compiled classes**, not unweighted averages of displayed percentages. Gradle JaCoCo aggregation helps accomplish this, though every report reflects only its **selected scope**. A high percentage does not guarantee correct code or thorough testing of critical scenarios: combine **coverage, test assertions, branch/negative cases, risk reviews, and transparent quality gates**.