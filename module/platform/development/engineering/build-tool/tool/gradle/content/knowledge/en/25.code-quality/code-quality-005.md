# JaCoCo: Collecting Execution Data, Generating Reports, and Setting Coverage Thresholds

**Topic:** Build Tool Gradle  
**Knowledge Group:** Code Quality

## Learning Objectives

After this lesson, you will be able to:

1. Explain that **code coverage** measures which parts of the code were executed by the test suite, not directly the correctness or quality of assertions.
2. Distinguish three independent yet related stages: **collecting JaCoCo execution data**, **generating coverage reports**, and **verifying coverage thresholds** to decide build PASS/FAIL.
3. Use Gradle's core **jacoco** plugin with **Java 17 + JUnit Jupiter**, understanding how agent instrumentation operates in the test JVM and what **`build/jacoco/test.exec`** represents.
4. Properly configure **`test`**, **`jacocoTestReport`**, **`jacocoTestCoverageVerification`**, and **`check`**; and know which tasks **do not automatically depend** on one another.
5. Select **HTML, XML, and CSV** report formats, understand their paths, consumers, and how to feed XML into CI/SonarQube or compatible analysis tools.
6. Define rules by **BUNDLE/CLASS/PACKAGE**, counters **LINE, BRANCH, INSTRUCTION, METHOD, CLASS, COMPLEXITY**, and **COVEREDRATIO/MISSEDRATIO/MISSEDCOUNT**.
7. Understand threshold values: **minimum = 0.80** means a minimum ratio of 80%, not 0.80%; a rule applies to the specified **target element and `classDirectories` set**.
8. Practice adjusting thresholds to create an **intentional coverage gate failure**, then add tests for uncovered branches to restore PASS.
9. Distinguish **coverage from a currently executed test task** from stale/cached reports, and understand why `.exec` data can be missing or mismatched with class files.
10. Handle **multi-project builds, custom `Test` tasks/`integrationTest`, controlled exclusions, aggregation, configuration cache, CI artifacts**, and common coverage pitfalls.

**Upfront takeaway:** JaCoCo is more than a percentage number. Gradle **`test`** runs code with the JaCoCo agent and writes execution data; **`jacocoTestReport`** combines that data with classes/sources to emit HTML/XML/CSV; **`jacocoTestCoverageVerification`** checks data against rules and can fail the build. Without wiring task dependencies and aligning measurement scopes, CI may report passing tests while lacking reports or never enforcing thresholds.

## 1. What is JaCoCo? What can and cannot coverage tell us?

**JaCoCo** (Java Code Coverage) is a coverage analysis tool that instruments Java bytecode and records which code points were executed. Gradle provides a **core plugin** with ID **`jacoco`**, integrating the JaCoCo agent with appropriate JVM tasks and providing report/verification tasks.

Simple concept:

~~~text
Java source -> javac -> .class
                           |
Test task + JaCoCo agent -> test JVM instrumented classes
                           |
                           v
                    test.exec (execution data)
                           |
   .class files -----------+
   .java sources ----------+
                           v
                  jacocoTestReport
                           |
                 +---------+----------+
                 |         |          |
                HTML       XML        CSV
                           |
        execution data + class files
                           v
             jacocoTestCoverageVerification
                           |
                 PASS or FAIL gate
~~~

**Coverage measures execution**, such as whether an `if` statement traversed both true and false branches. It does not tell you:

- Whether assertions actually verify business requirements.
- Whether outputs are correct under rare data, real-time conditions, or external systems.
- Whether the test suite is stable, non-flaky, and includes sufficient integration tests.
- Whether there are security vulnerabilities, race conditions, or deadlocks.
- Whether the project meets performance, accessibility, or maintainability requirements.

A test that calls a method yet **asserts nothing** still raises coverage. Therefore, **high coverage ≠ good tests**, and **100% coverage ≠ bug-free software**.

### 1.1. Three questions to keep separate

| Question | Answering Mechanism | Typical Result |
|---|---|---|
| Which bytecode points were executed? | JaCoCo Java agent inside the test JVM | **`build/jacoco/test.exec`** |
| What is the coverage of sources/classes/packages? | `JacocoReport` matching execution data with bytecode/sources | HTML, XML, CSV |
| Does coverage meet policy? | `JacocoCoverageVerification` + `violationRules` | Task PASS or FAILED |

**You cannot derive a report from `.exec` alone** without matching class files. Nor can you **assume thresholds were enforced** merely because an HTML report exists.

### 1.2. JaCoCo is a core Gradle plugin

In Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}
~~~

**`id 'jacoco'` requires no version** in the `plugins` block because it ships with the Gradle distribution. This differs from the **JaCoCo tool version** configured via the extension:

~~~groovy
jacoco {
    toolVersion = '0.8.14'
}
~~~

- **Gradle Wrapper version:** the version of Gradle running.
- **JaCoCo Gradle core plugin:** integration code shipped with Gradle.
- **JaCoCo `toolVersion`:** version of the agent/report libraries actually downloaded to collect coverage.
- **Java toolchain:** JDK used to compile/run tests, e.g., Java 17.
- **JUnit version:** framework/engine providing and executing test methods.

These are **distinct version numbers**. Choosing JaCoCo 0.8.14, for example, uses a tool version referenced in Gradle documentation and sufficient for Java 17 in the lab; it **does not claim to be the newest release**. When upgrading the JDK or using newer bytecode features, verify compatibility with your chosen JaCoCo version.

## 2. Stage 1: collecting execution data

When both the Java Plugin and JaCoCo Plugin are applied, Gradle adds a **`JacocoTaskExtension`** to tasks of type **`Test`**. When a task runs a test JVM, Gradle attaches the JaCoCo agent to record executed bytecode instructions and branches.

Workflow:

~~~text
./gradlew test
     |
     v
Gradle Test task
     |
     +-- Compile test classes (when needed)
     +-- Fork test JVM (when tests actually execute)
     +-- Attach JaCoCo Java agent
     +-- JUnit Platform runs @Test methods
     +-- Java agent writes executed probes
     |
     v
build/jacoco/test.exec
~~~

**The `.exec` file is binary execution data**, not an HTML report, and cannot be opened in a browser to read percentages directly. You need `JacocoReport` alongside matching class files to analyze it.

### 2.1. Use defaults before customizing

Basic configuration:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

When tests **actually run**, the default file is typically:

~~~text
build/jacoco/test.exec
~~~

If the test task is named **`integrationTest`**, the default execution data file may be:

~~~text
build/jacoco/integrationTest.exec
~~~

This convention follows the **task name**. A custom `JavaExec` with its own agent also has a different destination. Never assume every task always writes to `test.exec`.

### 2.2. When tests do not execute, is there fresh data?

A task can be:

- **`UP-TO-DATE`:** Gradle does not re-invoke test methods.
- **`FROM-CACHE`:** Gradle restores `Test` task outputs from cache.
- **`SKIPPED`/`NO-SOURCE`:** No test suite executed.
- **Executed:** Tests actually ran when discovered/selected and not in dry-run mode.

With **`UP-TO-DATE`/`FROM-CACHE`**, do not claim the `.exec` file proves tests just ran in the current invocation. It may have been retained or restored from build state/cache.

**The JaCoCo plugin deletes the destination execution data file when an instrumented task starts executing**, preventing accidental retention of stale data. Still, if tests do not actually execute or a pipeline handles files manually/modifies the task graph, you must verify the provenance of `.exec` and test scope.

### 2.3. Configuring the JaCoCo agent for tests

Example customizing the destination:

~~~groovy
tasks.named('test') {
    jacoco {
        enabled = true
        destinationFile = layout.buildDirectory
                .file('jacoco/unit-tests.exec')
                .get()
                .asFile
    }
}
~~~

This is a **replacement snippet** for defaults, not something to add to the main lab. If changing `destinationFile`, ensure `JacocoReport`/`JacocoCoverageVerification` read the right execution data. In standard builds, keeping the **`build/jacoco/test.exec`** convention minimizes configuration.

The agent extension also supports:
- `includes`/`excludes` by **class-name patterns** on instrumented classes.
- `classDumpDir` for debugging class instrumentation.
- `dumpOnExit`, `output` (`FILE`/`TCP`), `sessionId`.
- `excludeClassLoaders`, `includeNoLocationClasses` for special cases.

**Note:** Agent `excludes` and **report `classDirectories` exclusions** are not the same operation. Agent `excludes` prevent instrumenting certain classes; report exclusions change **which classes count in the denominator** of coverage metrics.

### 2.4. What is inside `.exec`?

Execution data stores information for mapping executed probes back to the exact class versions. It **does not contain full source code**, is not an XML test report, and is not a runnable Java binary.

If a class keeps the same name while its bytecode changes between running tests and generating reports, class IDs may mismatch. JaCoCo can then treat the class as uncovered even though methods actually ran. Ensure **test execution and report analysis use the exact same compiled class files**.

### 2.5. Identifying stale data

Do not diagnose solely from timestamps. An `.exec` file may remain from an earlier run or be restored from cache. A more reliable check when verifying **fresh execution**:

~~~bash
./gradlew clean test --rerun-tasks --no-build-cache --console=plain
~~~

Still verify that the test task has real test cases and is not excluded/dry-run. With Gradle versions supporting the `--rerun` task option, you can use:

~~~bash
./gradlew test --rerun --no-build-cache --console=plain
~~~

The second form avoids re-running unrelated task dependencies unnecessarily. Do not force fresh runs on every build if unit tests are deterministic and caching is valid policy; use it when validating data trustworthiness or environment-dependent integration tests.

## 3. Stage 2: generating coverage reports

When Java + JaCoCo plugins are applied, Gradle provides the **`jacocoTestReport`** task of type **`JacocoReport`**.

Run directly:

~~~bash
./gradlew jacocoTestReport
~~~

**Very common pitfall:** Per Gradle documentation, **`jacocoTestReport` does NOT automatically `dependsOn test`**. If execution data does not exist yet, the report may lack data or do no useful work. To ensure `test` is requested before the report:

~~~groovy
tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
}
~~~

You can also use:

~~~groovy
tasks.named('test') {
    finalizedBy tasks.named('jacocoTestReport')
}
~~~

to schedule the report after tests. However, **`finalizedBy`** and **`dependsOn`** have different purposes:
- **`dependsOn test`**: requires `test` as a prerequisite when running the report.
- **`finalizedBy report`**: schedules the report as a finalizer after the test task finishes, even when only `test` was invoked (under Gradle's rules).
- If you want explicit ordering in CI, use **`dependsOn`** and invoke report/verification tasks in the pipeline.
- There is no need to use both in every project if doing so complicates the task graph.

**Important:** Making `test` a prerequisite does not mean it always **executes test methods afresh**; the task can still be `UP-TO-DATE` or `FROM-CACHE`. If CI requires fresh execution, handle caching/up-to-date state separately.

### 3.1. Three report formats

| Format | Purpose | Typical Consumer |
|---|---|---|
| **HTML** | Visual pages by package/class/line with covered/partly/missed colors | Developers, reviewers, QA |
| **XML** | Structured data for CI/code quality systems | SonarQube, report parsers, dashboards |
| **CSV** | Tabular data for scripts and statistics | Scripts, spreadsheets, internal analysis |

Example enabling HTML + XML and disabling CSV:

~~~groovy
tasks.named('jacocoTestReport') {
    reports {
        html.required = true
        xml.required = true
        csv.required = false
    }
}
~~~

By convention in a Gradle Java project:

~~~text
build/reports/jacoco/test/html/index.html
build/reports/jacoco/test/jacocoTestReport.xml
~~~

When CSV is enabled, a `.csv` file is written inside the appropriate report directory. If you **customize `reportsDirectory` or `outputLocation`**, actual paths change; never hard-code paths copied from another example into CI without checking.

### 3.2. What is inside the HTML report?

An HTML report typically includes:
- Total coverage by bundle/module.
- Package and class listings.
- Instruction and branch coverage percentages.
- Missed/covered line, method, class, and complexity counts.
- Source highlighting where matching sources and class debug info exist.
- A Sessions page listing class IDs associated with execution data.

Source line colors typically mean:
- **Red:** uncovered.
- **Yellow:** partially covered.
- **Green:** fully covered.

**A line's color does not mean every business scenario on that line was tested.** A single line can contain multiple bytecode instructions and multiple branches.

### 3.3. XML reports for tooling

An XML report may contain elements like:

~~~xml
<report name="coverage-lab">
  <package name="demo">
    <class name="demo/GradePolicy">
      <counter type="LINE" missed="1" covered="5"/>
      <counter type="BRANCH" missed="2" covered="4"/>
    </class>
  </package>
</report>
~~~

This is an **abbreviated structural example** with **illustrative** numbers, not guaranteed exact output from the lab. Actual XML includes a `DOCTYPE`, `sourcefile` elements, and counters at multiple levels. To compute a coverage ratio from XML, calculate **`covered/(covered+missed)`** for the right counter at the right element level.

**Do not take the number of passing JUnit tests and call it the coverage percentage.** The two metrics are independent: test case count versus executed bytecode/branches.

### 3.4. XML is not a threshold

Enabling:

~~~groovy
reports {
    xml.required = true
}
~~~

only generates a data report. It **does not** make the build fail when coverage drops below 80%. For a coverage gate, you must configure and run **`jacocoTestCoverageVerification`** with appropriate rules.

### 3.5. Configuring the report directory

The project's JaCoCo extension can set:

~~~groovy
jacoco {
    toolVersion = '0.8.14'
    reportsDirectory = layout.buildDirectory.dir('quality/jacoco')
}
~~~

This is an **optional configuration**. When changing `reportsDirectory`, update CI artifact paths. In the main lab, we keep the **default `reportsDirectory`** to keep verification steps simple.

### 3.6. Why do reports require matching classes and sources?

JaCoCo reports consume three input groups:

1. **`executionData`**: probes from the JaCoCo agent.
2. **`classDirectories`**: bytecode corresponding to the classes being evaluated.
3. **`sourceDirectories`**: source code for rendering source highlighting.

If bytecode is recompiled after tests before reporting, or class files differ from what the test JVM loaded, class IDs can mismatch. If sources are missing or source roots are wrong, HTML may show only class-level metrics without proper source highlighting.

Avoid modifying classes between test execution and reporting. When encountering unexpected 0% coverage, check the Sessions page in HTML and class ID mismatches before blindly altering thresholds or excludes.

## 4. Stage 3: setting thresholds with `JacocoCoverageVerification`

Gradle creates the **`jacocoTestCoverageVerification`** task of type **`JacocoCoverageVerification`**. It reads execution data/classes and evaluates **`violationRules`**.

Example 80% line coverage threshold for the entire project:

~~~groovy
tasks.named('jacocoTestCoverageVerification') {
    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}
~~~

**Proper interpretation:**
- **`element = 'BUNDLE'`**: measures the overall reported bundle/module.
- **`counter = 'LINE'`**: inspects line coverage.
- **`value = 'COVEREDRATIO'`**: measures `covered / (covered + missed)` lines.
- **`minimum = 0.80`**: requires at least **80%**.
- If below threshold, **`jacocoTestCoverageVerification` FAILS**.
- `0.80` is a ratio from 0 to 1, **not 0.80%**.

**Having no rules does not mean 80% is checked by default.** The task only evaluates rules defined by the build.

### 4.1. Element levels

| Element | Meaning | When to Use |
|---|---|---|
| **BUNDLE** | Total module/bundle in report scope | Overall project coverage gate |
| **PACKAGE** | Each package | Prevents a weak package from hiding behind a strong one |
| **CLASS** | Each class | Critical-class gate or catching completely untested classes |
| **SOURCEFILE** | Each source file | Source-level policy; note multiple classes per file |
| **METHOD** | Each method | Very granular gate; often noisy if applied universally |

You can use `includes`/`excludes` inside a rule to filter **which elements are evaluated**. Pick the element matching your goal:
- `BUNDLE` 80% is a total threshold.
- `CLASS` 80% means **each selected class** must pass.
- `METHOD` 80% means **each selected method** must pass, often overly strict for getters, constructors, or edge cases.

**Do not equate "80% overall project" with "every class at 80%".** The two rules can produce different PASS/FAIL outcomes on the exact same execution data.

### 4.2. Coverage counters

Per JaCoCo:

| Counter | What It Counts | Notes |
|---|---|---|
| **INSTRUCTION** | Java bytecode instructions | C0 coverage; independent of source line formatting |
| **BRANCH** | Branches from `if`/`switch` | C1 coverage; **exception handlers are not counted as branches** per JaCoCo's definition |
| **LINE** | Source lines containing executable bytecode | Requires debug line information for mapping |
| **METHOD** | Executed methods/constructors/static initializers | A method is covered if at least one instruction executes |
| **CLASS** | Classes with at least one executed method | Constructors/static initializers can count toward this |
| **COMPLEXITY** | Cyclomatic complexity split into covered/missed | Suggests path complexity, not a test-case count or correctness score |

**80% `BRANCH` `COVEREDRATIO` does not mean 80% of source lines.** One line can hold multiple branches; counters must be stated explicitly in docs/CI policies.

### 4.3. Rule values

A JaCoCo rule can use:

| Value | Meaning |
|---|---|
| **COVEREDRATIO** | `covered / (covered + missed)`, from 0 to 1 |
| **MISSEDRATIO** | `missed / (covered + missed)`, from 0 to 1 |
| **COVEREDCOUNT** | Number of covered units |
| **MISSEDCOUNT** | Number of missed units |
| **TOTALCOUNT** | Total number of units |

Examples:
- **`minimum 0.80`** with `COVEREDRATIO`: must reach at least 80%.
- **`maximum 0.20`** with `MISSEDRATIO`: cannot miss more than 20%.
- **`maximum 0`** with `MISSEDCOUNT`: zero units may be missed for that counter.
- **`minimum 15`** with `COVEREDCOUNT`: at least 15 covered units (completely different from 15%).

**Caution:** Coverage ratios have edge cases when the denominator is 0 (e.g., a class with zero branches). JaCoCo/Gradle have specific semantics for non-applicable counters; do not demand 100% branch coverage on classes lacking `if` statements manually. Inspect reports and omit nonsensical rules.

### 4.4. Multiple rules can apply together

~~~groovy
tasks.named('jacocoTestCoverageVerification') {
    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }

        rule {
            element = 'BUNDLE'
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.70
            }
        }
    }
}
~~~

All limits/rules are evaluated; **a single violation suffices to FAIL the task**. Current Gradle JaCoCo plugin docs note that JaCoCo may report only the **first violation**, so do not assume logs list every breached threshold. Use HTML/XML reports to diagnose all gaps.

### 4.5. `CLASS` rule and exclusions

~~~groovy
tasks.named('jacocoTestCoverageVerification') {
    violationRules {
        rule {
            element = 'CLASS'
            includes = ['demo.service.*']
            excludes = ['demo.service.generated.*']
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.75
            }
        }
    }
}
~~~

This is an **illustrative snippet**, not part of the standalone lab unless package `demo.service` exists. It sets a per-class threshold for the selected group. **Patterns must match the qualified class names used by JaCoCo**; verify against actual reports and Gradle docs rather than guessing package names from another project.

Adding exclusions avoids counting generated or out-of-scope classes **only when justified**. Never use exclusions to strip hard-to-test business classes from reports to inflate KPIs.

## 5. Task graph: why can a build command bypass the coverage gate?

Once Java + JaCoCo plugins are applied, key tasks exist:

~~~text
test
jacocoTestReport
jacocoTestCoverageVerification
check
~~~

However, **default relationships do not equal a complete workflow**:

- **`jacocoTestReport`** does not automatically `dependsOn` **`test`**.
- **`jacocoTestCoverageVerification`** is not automatically included in the Java Plugin's **`check`** per Gradle docs.
- **`jacocoTestReport`** writes files, but does not verify thresholds.
- **`check`** includes Java checks like `test` by default, but does not enforce a JaCoCo gate on its own.

**Recommended workflow configuration:**

~~~groovy
tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.named('jacocoTestReport')
}

tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

When running:

~~~bash
./gradlew check
~~~

Gradle establishes the logical flow:

~~~text
check
  |
  v
jacocoTestCoverageVerification
  |
  v
jacocoTestReport
  |
  v
test
  |
  v
compileTestJava / testClasses / classes (required dependencies)
~~~

**This is an illustrative dependency sequence**, not a complete task list. With this model, if a threshold fails, the HTML/XML report gets generated **before verification fails**, allowing developers to investigate immediately. If `test` fails, execution may halt before reporting; use appropriate `--continue`/finalizer policies when reports are needed even on test failures, while never treating post-failure reports as a passing build.

### 5.1. Why not rely solely on `finalizedBy`?

Some projects configure:

~~~groovy
tasks.named('test') {
    finalizedBy tasks.named('jacocoTestReport')
}
~~~

This conveniently generates reports after tests. However:
- It **does not automatically** bind the gate into `check`.
- It does not ensure all rules are verified.
- It does not force tests to execute afresh if `test` is `UP-TO-DATE`/`FROM-CACHE`.
- A report task still requires execution data and matching sources/classes.

You can combine `finalizedBy` with proper task dependencies if you understand the flow and avoid cycles. In this lab we choose **`check → verification → report → test`**.

### 5.2. Running step by step

| Command | Primary Effect | What to Check |
|---|---|---|
| **./gradlew test** | Compiles/runs tests per Gradle task state | Is `.exec` fresh or from an old run/cache? |
| **./gradlew jacocoTestReport** | Generates HTML/XML/CSV when execution data exists | Is `dependsOn test` configured explicitly? |
| **./gradlew jacocoTestCoverageVerification** | Evaluates rules | Does data exist, are class dirs right, did verification run? |
| **./gradlew check** | Java lifecycle verification + JaCoCo gate if wired | Is verification really a dependency of `check`? |
| **./gradlew clean check** | Clears old outputs then checks | Build cache may still restore results |
| **./gradlew check --rerun-tasks --no-build-cache** | Forces task re-execution, bypassing cache | Did selected tests actually execute? |

**Never report "80% coverage PASS" simply because `test` or `build` succeeded** without verifying that the verification task is in the task graph.

## 6. Complete hands-on lab: Java 17 + Gradle + JUnit 5 + JaCoCo

This lab creates a **`GradePolicy`** class, two test cases checking valid scores, and a modest coverage threshold. You will intentionally set the branch threshold to 100% to watch verification **FAIL**, then add two tests for invalid inputs to achieve better coverage.

### 6.1. Requirements

- JDK 17 compatible with your Gradle Wrapper.
- A Gradle Wrapper version supporting Java 17; using a Wrapper committed with the project is recommended.
- Access to Maven Central if JaCoCo/JUnit are not yet in the dependency cache.
- No databases, Docker, or web services required.

**Structure:**

~~~text
jacoco-quality-lab/
├── settings.gradle
├── build.gradle
├── gradlew                      # once Wrapper is generated
├── gradlew.bat
├── gradle/wrapper/...
├── src/
│   ├── main/java/demo/GradePolicy.java
│   └── test/java/demo/GradePolicyTest.java
└── manual/demo/Main.java        # optional Java program run outside Gradle tests
~~~

If no Wrapper exists yet, create the project files, run **`gradle wrapper`** from the root with an installed Gradle, and then use `./gradlew` or `.\gradlew.bat`. Downloading the Wrapper distribution may require network access the first time; that is not a JaCoCo agent error.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'jacoco-quality-lab'
~~~

### 6.3. `build.gradle` — complete example

~~~groovy
plugins {
    id 'java'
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

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    // BOM aligns JUnit component versions.
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

jacoco {
    // Pin a version tested with the project's Java/Gradle.
    toolVersion = '0.8.14'
}

tasks.named('test') {
    useJUnitPlatform()
    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

// Does not depend on 'test' by default: declare explicitly.
tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')

    reports {
        html.required = true
        xml.required = true
        csv.required = false
    }
}

// Uses the same execution data/classDirs as the standard test report.
tasks.named('jacocoTestCoverageVerification') {
    // Generate reports first so HTML/XML are available if the gate fails.
    dependsOn tasks.named('jacocoTestReport')

    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.50
            }
        }
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.50
            }
        }
    }
}

// Gradle does not automatically include JaCoCo verification in check.
tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

**Meaning:**
1. **`java`** and **`jacoco`** are both core plugins and require no separate plugin versions.
2. Maven Central only serves library dependencies and JaCoCo/JUnit artifacts resolved through the necessary configurations.
3. The toolchain specifies Java 17 and does not change the JaCoCo version.
4. `junit-bom` 5.10.2 aligns JUnit Jupiter and Platform artifacts.
5. The `test` task enables `useJUnitPlatform` to run JUnit 5.
6. The JaCoCo agent attaches to the `Test` task and writes execution data when tests run.
7. `jacocoTestReport` depends on `test` and generates HTML and XML.
8. `jacocoTestCoverageVerification` depends on the report and enforces **two bundle-level rules**: line coverage ≥50%, branch coverage ≥50%.
9. `check` depends on verification: this is a **coverage gate that can fail CI**.
10. No custom reporting, exclusions, or external services are declared, keeping scope small and clear.

**Why choose 50% as the baseline?** It is a **low experimental threshold**, sufficient to observe the configuration and pass with the initial two test cases. Real projects need justified thresholds (by module, code type, trend, and risk) rather than copying 50% as a default quality policy.

### 6.4. `GradePolicy.java`

**`src/main/java/demo/GradePolicy.java`**

~~~java
package demo;

public final class GradePolicy {
    private GradePolicy() {
    }

    public static String classify(int score) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException(
                    "score must be between 0 and 100"
            );
        }

        if (score >= 60) {
            return "PASS";
        }
        return "FAIL";
    }
}
~~~

**Behavior explanation:**
- Negative score or greater than 100 → `IllegalArgumentException`.
- 60 to 100 → `"PASS"`.
- 0 to 59 → `"FAIL"`.
- The method body contains branches to test, including validation boundaries and threshold boundaries.

When testing only `80` and `20`, both `PASS`/`FAIL` return paths execute, yet the validation-error branches **remain unexecuted**. This sets up the exercise of raising the `BRANCH` threshold to 100%.

### 6.5. `GradePolicyTest.java` — two initial tests

**`src/test/java/demo/GradePolicyTest.java`**

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GradePolicyTest {

    @Test
    void acceptsPassingScore() {
        assertEquals("PASS", GradePolicy.classify(80));
        System.out.println("TEST_EXECUTED=pass");
    }

    @Test
    void rejectsFailingScore() {
        assertEquals("FAIL", GradePolicy.classify(20));
        System.out.println("TEST_EXECUTED=fail");
    }
}
~~~

Both methods are valid JUnit Jupiter tests. When **actually executed**, assertions pass and print:

~~~text
TEST_EXECUTED=pass
TEST_EXECUTED=fail
~~~

These are **two marker lines**, though method execution order is not guaranteed. Gradle may surround stdout with test names, `PASSED` labels, and other messages. Do not use the console ordering of these two markers as a QA criterion.

**No test yet** calls `GradePolicy.classify(-1)` or `GradePolicy.classify(101)`, leaving the validation error branches uncovered. That is intentional in this lab.

### 6.6. Running and generating JaCoCo data

Linux/macOS:

~~~bash
./gradlew clean test --rerun-tasks --no-build-cache --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean test --rerun-tasks --no-build-cache --console=plain
~~~

With compatible JDK, dependencies, and framework:
- The `test` task runs two test methods.
- JUnit assertions pass.
- The `Test` task with JaCoCo agent produces execution data for that run.
- The file is typically created at **`build/jacoco/test.exec`**.
- JaCoCo HTML/XML **are not necessarily generated** just by invoking `test`, because the lab uses `report.dependsOn test` rather than `test.finalizedBy report`.

Using **`test --rerun-tasks --no-build-cache`** here makes a fresh test run easy to observe; where caching/up-to-date checks already satisfy policy, these flags are unnecessary in everyday builds.

### 6.7. Generating reports

~~~bash
./gradlew jacocoTestReport --console=plain
~~~

Because we configured `dependsOn(test)`, the `test` task is requested before the report; on subsequent runs where sources/inputs have not changed, `test` **may be `UP-TO-DATE`**. The report can still use valid execution data from the prior run.

Open:

~~~text
build/reports/jacoco/test/html/index.html
~~~

XML for CI:

~~~text
build/reports/jacoco/test/jacocoTestReport.xml
~~~

These paths assume default `reportsDirectory`/`outputLocation` and standard JaCoCo task names. If the files are absent, check task outcomes, source sets, `.exec`, report settings, and Gradle/JDK logs.

### 6.8. Checking the threshold on the baseline

~~~bash
./gradlew jacocoTestCoverageVerification --console=plain
~~~

Or run the lifecycle gate:

~~~bash
./gradlew check --console=plain
~~~

With the test class and production code above and bundle coverage rules of 50% `LINE` and `BRANCH`, the gate is expected to **PASS**. You do not need to memorize exact decimal digits to understand rule configuration; JaCoCo computes counts from bytecode, debug info, and method/constructor boundaries.

In this lab:
- Paths returning `"PASS"` and `"FAIL"` are executed.
- Branches throwing `IllegalArgumentException` are not yet tested.
- Line/branch coverage is **below 100%**.
- The 50% minimum was chosen so the baseline passes with the code above.

**Do not treat the illustrative 50% value as a definition of "well tested".** Assertion quality and boundary tests are what matter in practice.

### 6.9. Experiment A — setting the threshold too high to observe the gate FAIL

In **only** the `BRANCH` rule in `build.gradle`, replace:

~~~groovy
minimum = 0.50
~~~

with:

~~~groovy
minimum = 1.00
~~~

Keep the `LINE` rule at `0.50`. The `BRANCH` rule now looks like:

~~~groovy
rule {
    element = 'BUNDLE'
    limit {
        counter = 'BRANCH'
        value = 'COVEREDRATIO'
        minimum = 1.00
    }
}
~~~

Run:

~~~bash
./gradlew check --console=plain
~~~

**Expected outcome:** `jacocoTestCoverageVerification` **FAILED** because validation branches remain unexecuted. Gradle may report a violation such as `"covered ratio is ... but expected minimum is 1.00"`; exact values and message formatting depend on JaCoCo/Gradle version.

Key points:
- Both JUnit tests **still PASS**.
- The HTML report is still generated thanks to configured dependencies.
- **The coverage gate FAILS** because 100% `BRANCH` coverage was not met.
- This is not a Gradle bug, nor does it mean `assertEquals` failed; it is the build enforcing a quality decision.

### 6.10. Experiment B — adding tests for uncovered branches

Add the import:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
~~~

And **add two test methods** inside class `GradePolicyTest`:

~~~java
@Test
void rejectsNegativeScore() {
    assertThrows(
            IllegalArgumentException.class,
            () -> GradePolicy.classify(-1)
    );
    System.out.println("TEST_EXECUTED=negative");
}

@Test
void rejectsScoreAboveMaximum() {
    assertThrows(
            IllegalArgumentException.class,
            () -> GradePolicy.classify(101)
    );
    System.out.println("TEST_EXECUTED=aboveMaximum");
}
~~~

This is an **addition to `GradePolicyTest.java`**, not a second standalone file. Afterward, there are **4 test methods** in total.

**Why two cases?**
- `-1` makes branch **`score < 0`** true.
- `101` makes `score < 0` false and **`score > 100`** true.
- `80` and `20` exercise both true/false outcomes of `score >= 60`.
- For `GradePolicy` in this lab, all primary conditional branches are now executed.

Run:

~~~bash
./gradlew check --rerun-tasks --no-build-cache --console=plain
~~~

If you only raised the `BRANCH` threshold to 1.00 and added the two tests above, expected outcome:
- 4 JUnit methods PASS.
- `JacocoTestReport` updates from the fresh execution data.
- `JacocoTestCoverageVerification` **PASSES** with 100% branch coverage on the main class for the measured `if`/short-circuit branches.
- HTML/XML reflect the current source/bytecode/test versions.

**Note:** Do not hard-code exact covered line/instruction/complexity counts across every JDK/JaCoCo version. The lab fixes the **branch logic to execute**, while detailed counts are calculated by JaCoCo from emitted bytecode.

### 6.11. Experiment C — switching counters to understand thresholds

Keep the 4 tests and replace `BRANCH` with `INSTRUCTION`:

~~~groovy
rule {
    element = 'BUNDLE'
    limit {
        counter = 'INSTRUCTION'
        value = 'COVEREDRATIO'
        minimum = 0.80
    }
}
~~~

Interpretation: at least 80% of bytecode instructions were executed. This is **not equivalent** to at least 80% branches or 80% source lines. Inspect HTML/XML to compare the different counters; do not expect identical ratios.

To check **each class individually**, set `element = 'CLASS'`. However, classes with an uncalled private constructor or compiler-generated code may yield different class-level instruction/line coverage than branch coverage. Choose rules based on practical meaning.

### 6.12. Java 17 demo without JUnit

To verify business behavior with plain `javac`/`java` outside Gradle tests, create:

**`manual/demo/Main.java`**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(GradePolicy.classify(80));
        System.out.println(GradePolicy.classify(20));
    }
}
~~~

Because the **`manual`** directory is not in the default `main` source set, this file **is not included in the `:test` coverage denominator**. It is solely a demo program.

Compile Gradle's main sources:

~~~bash
./gradlew classes
~~~

Linux/macOS:

~~~bash
mkdir -p build/manual-classes
javac -encoding UTF-8 -cp build/classes/java/main \
  -d build/manual-classes manual/demo/Main.java
java -cp "build/classes/java/main:build/manual-classes" demo.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -encoding UTF-8 -cp build\classes\java\main -d build\manual-classes manual\demo\Main.java
java -cp "build\classes\java\main;build\manual-classes" demo.Main
~~~

**Exact stdout from `Main.main`:**

~~~text
PASS
FAIL
~~~

**Important:** Running the demo directly with `java` **does not attach the JaCoCo agent**, so the command above **adds no coverage to `test.exec`**. To measure coverage for a non-`Test` program, instrument the JVM with JaCoCo or properly apply Gradle's `jacoco.applyTo` to a `JavaForkOptions` task.

## 7. Distinguishing test reports from JaCoCo reports

| Report Source | Example Path | What Question Does It Answer? |
|---|---|---|
| **JUnit/Gradle test XML** | `build/test-results/test/TEST-demo.GradePolicyTest.xml` | How many test methods ran/passed/failed/skipped? |
| **Gradle test HTML** | `build/reports/tests/test/index.html` | Individual test outcomes and exceptions |
| **JaCoCo execution data** | `build/jacoco/test.exec` | Which code probes were triggered during execution |
| **JaCoCo HTML** | `build/reports/jacoco/test/html/index.html` | Which packages/classes/lines/branches are covered? |
| **JaCoCo XML** | `build/reports/jacoco/test/jacocoTestReport.xml` | Coverage counters in structured form for CI |
| **Verification result** | Task `:jacocoTestCoverageVerification` | Does coverage satisfy configured `violationRules`? |

**Two passing JUnit tests** can correspond to **60% coverage** or **100% coverage**, depending on which bytecode paths they traverse. Conversely, 100% coverage can be achieved by tests that assert no critical business conditions. Therefore, combine at least **test results + coverage metrics + assertion review**.

### 7.1. Why does a `FROM-CACHE` test task complicate QA conclusions?

If the `Test` task is `FROM-CACHE`, its test results and `.exec` file may be reused. The JaCoCo report may be valid for locked inputs, yet **it does not prove tests re-executed inside the current CI job**.

When requiring **fresh test execution**, pass `--rerun`/`--rerun-tasks` with `--no-build-cache` and verify test methods were actually selected and not skipped. When the goal is simply **evaluating coverage of code with unchanged inputs**, cache reuse can be appropriate and save time.

**Do not use HTML/XML timestamps as sole proof** of fresh execution; files can be regenerated or restored from cache without running new test methods.

### 7.2. When tests FAIL, is the report generated?

With the **`verification → report → test`** graph, if `test` fails, Gradle may halt before running the report. If a project needs coverage reports **even when tests fail**, you can:
- Use a suitable task finalizer such as `test.finalizedBy jacocoTestReport`.
- Run Gradle with `--continue` so independent tasks proceed when dependencies allow.
- Design the pipeline to collect artifacts while preserving the real non-zero exit status.

**Never set `test.ignoreFailures = true` solely to generate reports and then claim quality passed.** If a diagnostic workflow allows the test task not to fail immediately, the report must clearly reflect the truth.

## 8. Splitting coverage by class, package, and module

### 8.1. Bundle-level thresholds

~~~groovy
violationRules {
    rule {
        element = 'BUNDLE'
        limit {
            counter = 'LINE'
            value = 'COVEREDRATIO'
            minimum = 0.80
        }
    }
}
~~~

Pros: easy to maintain, measures aggregate. Cons: a large, well-tested package can **mask** a small, critical untested package.

### 8.2. Class-level thresholds

~~~groovy
violationRules {
    rule {
        element = 'CLASS'
        includes = ['demo.service.*']
        limit {
            counter = 'BRANCH'
            value = 'COVEREDRATIO'
            minimum = 0.70
        }
    }
}
~~~

This is an **illustrative snippet** for a package outside the lab, useful when you genuinely want every class in a group to pass a threshold. Utility classes without branches can exhibit special counter semantics; do not apply a strict branch threshold across all classes without reviewing the report first.

### 8.3. Package-level thresholds

~~~groovy
violationRules {
    rule {
        element = 'PACKAGE'
        includes = ['demo.*']
        limit {
            counter = 'LINE'
            value = 'COVEREDRATIO'
            minimum = 0.65
        }
    }
}
~~~

Used when an organization wants all packages to maintain baseline coverage. Where a package contains generated code or simple data models, evaluate whether the threshold makes sense first.

### 8.4. Per-module thresholds in multi-project builds

A Gradle multi-project build:

~~~text
root
├── core/
├── service/
└── app/
~~~

If each Java subproject applies `jacoco`, each typically has:
- **`:core:test`**, **`:core:jacocoTestReport`**, **`:core:jacocoTestCoverageVerification`**,
- **`:service:test`**, **`:service:jacocoTestReport`**, **`:service:jacocoTestCoverageVerification`**,
- **`:app:test`**, **`:app:jacocoTestReport`**, **`:app:jacocoTestCoverageVerification`**.

**The root project does not automatically collect coverage across all subprojects** merely by applying `jacoco` at root. Similarly, a report in `:app` does not automatically merge all JaCoCo execution data from tests run in `:core`/`:service`.

You can apply a **convention plugin** to define shared rules per module group; each subproject applies the appropriate plugin per policy. Modules with minimal logic (DTOs) and branch-heavy business modules may require different thresholds.

### 8.5. Aggregated coverage does not happen automatically from a root task

Gradle provides the **`jacoco-report-aggregation`** core plugin to generate aggregate reports for JVM test suites using variant-aware/aggregation models. That is a different setup from single-project `jacocoTestReport`.

Illustrative snippet in the project performing aggregation:

~~~groovy
plugins {
    id 'jacoco-report-aggregation'
}
~~~

This plugin must be used properly with JVM Test Suite/Java models and declare **`jacocoAggregation`** or appropriate project dependencies. Some aggregations automatically pull dependencies when applied in a distribution/application project. It is **not** a command to "scan every `build/jacoco/*.exec` across all projects".

Current Gradle documentation notes that aggregation produces **one report per test suite name** (`test`, `integrationTest`, etc.), rather than automatically merging all suites into a single report. Design the module/test-suite coverage scope carefully before setting overall thresholds.

## 9. Integration tests and JaCoCo data from multiple tasks

If you have an **`integrationTest`** task of type `Test`, the JaCoCo plugin can instrument it just like `test`:

~~~groovy
tasks.named('integrationTest') {
    useJUnitPlatform()
}
~~~

**This snippet requires the project to already have an `integrationTest` task registered properly.** A project with only the plain Java Plugin does not have an `integrationTest` task by default. You must register the corresponding source set/JVM test suite/task first.

In a build with two `Test` tasks:

~~~text
test            -> build/jacoco/test.exec
integrationTest -> build/jacoco/integrationTest.exec
~~~

The default **`jacocoTestReport` only processes the `test` suite** and does not automatically merge `integrationTest.exec`. To create a combined report for both suites **within a single project**, register a custom `JacocoReport` task specifying:
- `executionData` from **both `Test` tasks**,
- `sourceSets sourceSets.main`,
- dependencies on both `Test` tasks,
- separate reporting output locations.

### 9.1. Illustrative custom report

Assuming an `integrationTest` task already exists:

~~~groovy
tasks.register('combinedCoverageReport', JacocoReport) {
    dependsOn tasks.named('test'), tasks.named('integrationTest')
    executionData tasks.named('test'), tasks.named('integrationTest')
    sourceSets sourceSets.main

    reports {
        html.required = true
        xml.required = true
        csv.required = false
    }
}
~~~

This is an **optional snippet**; do not insert it into a single-project lab that only has `test`, because `integrationTest` does not exist there. Passing task collections to `executionData` is supported by the `JacocoReport` API for `Test`/JaCoCo-instrumented tasks. In complex projects, verify file paths and task dependencies before assuming data merged properly.

### 9.2. Verification must measure the same scope as the report

If `combinedCoverageReport` reads `test + integrationTest` while default `jacocoTestCoverageVerification` only reads **`test.exec`**, you may see:
- Combined HTML report shows 85%.
- Verification on test-only data reports 65% or FAILS.

This is a **scope mismatch**, not a JaCoCo calculation error. For an overall gate, create a custom `JacocoCoverageVerification` task using the same `executionData`/`classDirectories`/`sourceDirectories` per policy. Do not look at a combined HTML report and assume the default verification task enforces thresholds on the combined total.

### 9.3. Execution data from other projects

Do not merge arbitrary `.exec` files into one report if:
- Class files were compiled from different commits.
- Modules have duplicate class names with different class IDs.
- The same Java class exists in different versions.
- Tests ran against different bytecode than the `classDirectories` passed to the report.

JaCoCo must map execution data to **exact class identities**. Incompatible data can trigger warnings or mark classes as missed even when tests actually ran.

### 9.4. Want coverage from unit tests only?

Keep **`jacocoTestReport`** paired with `test`, and document the policy clearly:
- Unit coverage serves as a regression signal.
- Integration coverage runs in a separate pipeline.
- If "total coverage" is requested, provide proper report aggregation/combined semantics.

Avoid quoting a single number without naming the suites so readers do not assume it includes end-to-end tests.

## 10. Exclusions: avoid inflating numbers by dropping hard-to-test code

### 10.1. Different types of exclusions

| Exclusion Type | Layer Affected | Consequence |
|---|---|---|
| **Agent `excludes`** | JaCoCo Java agent skips instrumenting matching classes | No probes collected for those classes |
| **Report `classDirectories` exclusions** | Excludes classes from analysis/report inputs | Those classes leave the report/verification denominator if applied consistently |
| **Rule `includes`/`excludes`** | Filters which elements a rule checks | Report may still display the class, while the threshold rule skips evaluating it |
| **Test filtering** | Selects which test cases run | Changes how much code executes, without directly excluding classes from denominator |

If the goal is "exclude generated code from KPIs", you normally filter **`classDirectories`** on **both report and verification**, rather than setting only agent `excludes`.

### 10.2. Example of a controlled report exclusion

Suppose a code generator emits classes under package `demo.generated` and the organization decides not to count them. Illustrative example (not in the original lab):

~~~groovy
def qualityClasses = sourceSets.main.output.classesDirs
        .asFileTree
        .matching {
            exclude '**/generated/**'
        }

tasks.named('jacocoTestReport') {
    classDirectories.setFrom(qualityClasses)
}

tasks.named('jacocoTestCoverageVerification') {
    classDirectories.setFrom(qualityClasses)
}
~~~

Meaning: both report and verification use the **exact same filtered set of class files**, avoiding metric discrepancies. Path patterns must match actual **compiled classes directories**, not just `.java` source paths.

**Caution:** Exclusion patterns may need adjustment for source sets, Kotlin/Android output paths, or generated class naming conventions. Never copy a pattern without inspecting the actual compiled classes.

### 10.3. Exclusion policies should be transparent

Reasonable candidates for exclusion:
- Boilerplate/generated files whose behavior the organization does not control.
- Generated API clients regenerated by tools and tested via another strategy.
- Specific adapter/framework glue classes unsuited for unit gates, with reviewed rationale.

Unreasonable exclusions:
- Excluding a payment-processing service because it currently has 20% coverage.
- Excluding all exception branches because they are inconvenient to test.
- Dropping a failing class right before release to boost KPIs.
- Changing the denominator without notifying readers comparing historical trends.

Coverage trends are only meaningful when the **measurement scope** stays relatively stable. A project jumping from 55% to 90% after excluding 40% of its classes proves nothing about improved test quality.

## 11. XML reports in CI and code quality platforms

### 11.1. Collecting HTML and XML as build artifacts

A CI job can run:

~~~bash
./gradlew clean check --console=plain
~~~

With `check → coverage verification → report → test`:
- On pass, test results and coverage outputs are produced.
- On coverage threshold failure, the report is generated beforehand for archiving, provided tests passed.
- CI must preserve **`check`'s exit code**, not just upload HTML.
- CI should archive **`build/reports/jacoco/test/html/`** and **`build/reports/jacoco/test/jacocoTestReport.xml`** alongside unit test reports.

**Do not configure CI to run only `./gradlew test` and conclude thresholds were enforced.** In the lab configuration, `test` does not automatically trigger reporting or verification.

### 11.2. SonarQube and XML ingestion

Platforms like SonarQube/quality dashboards can ingest **JaCoCo XML**. Typical SonarQube property example:

~~~properties
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

This is an **analysis tool configuration snippet**, not a mandatory setting inside the lab's `build.gradle`. Verify exact property names and paths against the version of the tool in use. **JaCoCo `.exec` is not XML**; modern integrations generally require XML.

For multi-module projects:
- Multiple XML paths or an appropriate aggregate XML may be needed.
- Each module's report must match that module's compiled classes and source files.
- Do not feed the same XML into multiple modules expecting the tool to infer scopes automatically.

### 11.3. Gradle coverage gates differ from external service quality gates

**`jacocoTestCoverageVerification`**: Gradle checks thresholds directly using JaCoCo rules inside the build.

**SonarQube quality gate or CI dashboard**: external systems may enforce their own policies, including coverage on **new code**, code smells, duplication, security, tests, or other metrics.

These two gates can set different thresholds and produce different results. Establish one **clear policy source**, avoiding forcing developers to debug two "80%" figures computed over different denominators/scopes without explanation.

### 11.4. Test reports and coverage reports are both needed

A release gate may require:
- 100% of selected unit test cases passing.
- `BUNDLE` line coverage ≥80%.
- `BRANCH` coverage ≥70%.
- Zero critical quality violations.
- Critical integration tests passing in an appropriate environment.

Do not substitute 80% line coverage for "unit tests must pass". Coverage is a **complementary signal**, not a replacement for assertion correctness.

### 11.5. Preserving artifacts when verification fails

If the verification task fails after generating the report, CI should collect the report in an **`always`** step (or platform equivalent). Never delete build outputs before archiving. You can upload temporary artifacts while keeping the job status **`FAILED`**. Reports exist for investigation, not as an excuse to bypass the gate.

## 12. Common JaCoCo issues and how to fix them

### Issue 1 — Tests pass yet no HTML coverage exists

**Cause:** Only `test` was run; `jacocoTestReport` was not scheduled automatically. Or the report task lacked execution data.

**Fix:** Run `./gradlew jacocoTestReport`, set `dependsOn test`, and inspect `build/jacoco/test.exec` and task outcomes. Enable `html.required` if HTML was disabled.

### Issue 2 — Running `check` does not check thresholds

**Cause:** By default `jacocoTestCoverageVerification` is not a dependency of `check`.

**Fix:** Configure `check.dependsOn jacocoTestCoverageVerification`; also ensure verification has execution data and rules are actually defined.

### Issue 3 — HTML/XML exist yet the gate never fails on low coverage

**Cause:** Reporting is not verification; `violationRules` are missing or the verification task did not run.

**Fix:** Configure `counter`/`value`/`minimum` properly and run `jacocoTestCoverageVerification` or a wired `check`. Inspect rule elements and `classDirectories`.

### Issue 4 — Setting `minimum = 80` instead of `0.80`

**Cause:** `COVEREDRATIO` is a ratio from `0.0` to `1.0`, not a percentage from `0`–`100`.

**Fix:** Use `minimum = 0.80` for 80%. Do not use `80` unless the property type/configuration actually supports another notation and has been verified.

### Issue 5 — Confusing `LINE` coverage with `BRANCH` coverage

**Cause:** An `if` line may execute without running both true and false branches.

**Fix:** Track both counters independently; write boundary/invalid/else test cases instead of calling the method once.

### Issue 6 — `test.exec` missing or 0 bytes

**Possible causes:** Tests did not run, no test classes exist, JaCoCo agent disabled, test worker crashed before dumping data, wrong destination path, or report reading the wrong file.

**Fix:** Inspect `:test` outcome, test reports, `JacocoTaskExtension.enabled`/`destinationFile`, and Gradle logs. To confirm a fresh run, use `--rerun-tasks --no-build-cache`.

### Issue 7 — 0% coverage despite test methods running

**Possible causes:** Execution data and class files mismatch; classloaders/proxies altered bytecode; report points to wrong `classDirectories`; tests executed a different library version.

**Fix:** Open the HTML Sessions page to inspect class IDs; ensure Gradle `Test` and `JacocoReport` read outputs from the same build/source commit.

### Issue 8 — HTML source is not highlighted

**Cause:** Missing Java line debug information or `sourceDirectories` mismatch with class/package paths.

**Fix:** Compile classes with debug info, configure proper source roots, and check the JaCoCo FAQ and report. Never alter percentages to hide display issues.

### Issue 9 — `CLASS` threshold fails while `BUNDLE` passes

**Cause:** `BUNDLE` measures the aggregate ratio while `CLASS` applies per class. A weak class can be masked by strong classes in the bundle total.

**Fix:** Select policy appropriate to risk and review `excludes`/included elements. Do not treat the difference as a JaCoCo bug.

### Issue 10 — Only the first violation is shown

**Cause:** JaCoCo violation reporting may halt at and report only the first violation.

**Fix:** Use HTML/XML to view all uncovered classes/branches, refine rules or improve test quality, and re-run verification.

### Issue 11 — Task is `FROM-CACHE` yet team believes tests just ran

**Cause:** Gradle reused task outputs. `.exec` and coverage reports may be valid, yet do not prove fresh JUnit execution.

**Fix:** Report task outcomes clearly; when current-time verification is needed, force a real re-run and verify fresh test events.

### Issue 12 — `integrationTest` missing from reports

**Cause:** Default `jacocoTestReport` binds to the `test` suite and does not automatically merge `integrationTest.exec`.

**Fix:** Create a combined `JacocoReport`/`JacocoCoverageVerification` sharing `executionData`/scope or use the aggregation plugin per suite name.

### Issue 13 — Multi-project root reports unusually low coverage

**Cause:** Root report measures only one project, lacks module data, uses wrong class directories, or has duplicate versions.

**Fix:** Use `jacoco-report-aggregation` with proper variant/project dependencies, or generate per-module reports and aggregate with an appropriate tool; verify scope before comparing metrics.

### Issue 14 — Report and verification show different percentages

**Cause:** The two tasks use different `executionData`/`classDirectories`, exclusions, filtered elements, or thresholds over different counters.

**Fix:** Align all three input groups and rule elements/counters; ensure policy measures the exact same code set.

### Issue 15 — Coverage jumps suddenly after excluding generated code

**Cause:** Coverage denominator shrank; this is a scope change, not necessarily new tests written.

**Fix:** Publish exclusion policies, keep rules synchronized, and annotate trend comparisons.

### Issue 16 — JaCoCo instrumentation fails after upgrading JDK

**Cause:** An older JaCoCo version may not yet support the newer bytecode class-file format or Java features.

**Fix:** Check the JaCoCo changelog/compatibility matrix, upgrade `toolVersion` accordingly, and re-run; do not arbitrarily replace the core plugin ID with an external version.

### Issue 17 — Report exists yet Gradle marks the task `NO-SOURCE`/`SKIPPED`

**Cause:** Missing execution data, test classes, or valid inputs, or a task condition evaluated false.

**Fix:** Inspect the task graph and status at each stage `test → report → verification`; never claim the quality gate passed if verification did not execute.

### Issue 18 — Coverage data mixed across commits

**Cause:** Using `.exec` from one test run against compiled classes from another commit; class IDs mismatch.

**Fix:** Generate test data and reports from the same sources/compiled artifacts inside a controlled pipeline; discard incompatible stale data and avoid copying `.exec` arbitrarily.

### Issue 19 — No branch coverage in a class without `if`/`switch`

**Cause:** The `BRANCH` counter measures specific bytecode decisions; not every class contains branches.

**Fix:** Do not enforce meaningless branch ratios on branchless classes; use `BUNDLE`/`PACKAGE` policies or categorize classes.

### Issue 20 — Raised threshold to 100%, added tests, yet gate still fails

**Possible causes:** Another uncovered branch remains, a generated class is in scope, compiler bytecode emitted an extra branch, test filters excluded the new case, stale `.exec`/cache was reused, or verification reads different `classDirectories`.

**Fix:** Inspect HTML/XML by class/counter, run the new tests genuinely, confirm reports regenerated, and fix **the tests themselves**. Never lower thresholds blindly just for a green build.

## 13. Production implementation checklist

1. Applied **`java`/`java-library`** and **`jacoco`** to the appropriate subprojects?
2. Is JaCoCo **`toolVersion`** compatible with CI's JDK and Gradle?
3. Are test framework dependencies and JUnit Platform configured properly?
4. Does **`test`** actually execute when fresh data is required?
5. Is the JaCoCo execution data file at the right path and tied to the right test task?
6. Does the report task have **`dependsOn test`** or valid task ordering?
7. Are HTML/XML `required` flags set properly and files generated in CI?
8. Do `classDirectories`/`sourceDirectories` match compiled classes and tested sources?
9. Does the verification task define rules and read the right `executionData`?
10. Does **`check`** `dependsOn` verification when coverage is mandatory?
11. Do thresholds use `COVEREDRATIO` from 0 to 1, rather than percentages?
12. Do counters (`LINE`/`BRANCH`/`INSTRUCTION`) match the intended KPI?
13. Does element (`BUNDLE`/`CLASS`/`PACKAGE`) match organizational scope?
14. Are exclusions reviewed with rationale rather than hiding untested business logic?
15. Do report and verification share identical scope and exclusions?
16. Are multi-project builds and test suites aggregated using the appropriate model?
17. Does CI archive HTML/XML/test reports when the gate FAILS?
18. Are task cache hits/`UP-TO-DATE` distinguished from fresh test executions?
19. Do tests have strong assertions and critical edge cases rather than merely chasing 100% coverage?
20. Does the team track coverage trends over **a consistent denominator** and keep gates under version control?

## 14. Exercises and self-check questions

**Exercise 1.** Can an HTML coverage report be generated from `.exec` execution data alone, without `.class` files?

**Exercise 2.** When running only `./gradlew test`, is Gradle guaranteed to generate the `JacocoTestReport` HTML?

**Exercise 3.** Why does `report.dependsOn(test)` not mean tests always execute afresh in a CI job?

**Exercise 4.** Does `jacocoTestCoverageVerification` run automatically when invoking `check` by default? What must be done to enforce it?

**Exercise 5.** What percentage does `minimum = 0.80` with `LINE` `COVEREDRATIO` represent?

**Exercise 6.** Does 80% `BUNDLE` `LINE` guarantee every individual class reaches 80% `LINE`?

**Exercise 7.** How do `LINE` and `BRANCH` coverage differ for an `if/else` statement?

**Exercise 8.** Why can a test with zero assertions still increase JaCoCo coverage?

**Exercise 9.** Can `build/jacoco/test.exec` prove tests ran today when `:test` was `FROM-CACHE`?

**Exercise 10.** In the lab, two tests (`80` and `20`) already cover both `PASS` and `FAIL` results. Why is 100% `BRANCH` not yet reached?

**Exercise 11.** Which two test cases must be added in the lab to cover `score < 0` and `score > 100` validation?

**Exercise 12.** If `JacocoTestReport` HTML shows 90% while `JacocoCoverageVerification` fails reporting 75%, what should you inspect first?

**Exercise 13.** A custom `integrationTest` task produces `integrationTest.exec`. Does default `jacocoTestReport` automatically merge that file?

**Exercise 14.** If report `classDirectories` exclude generated code while verification does not exclude it, can the two results diverge?

**Exercise 15.** A project has no branches at all. Is it appropriate to require 100% `BRANCH` on every class?

**Exercise 16.** In which counters can JaCoCo count constructors and static initializers?

**Exercise 17.** Why can changing JDK or JaCoCo versions alter line/instruction percentages even for identical source code?

**Exercise 18.** When a CI code quality analyzer needs to ingest coverage reports, is HTML or XML typically the right choice?

**Exercise 19.** To enforce a threshold for **every individual class**, how should `element` be set?

**Exercise 20.** Why does a rule with `minimum = 0.50` not mean the project has "50% quality"?

### Suggested answers

1. **No.** Matching `.class` bytecode is required; sources enable line mapping and highlighting.
2. **No.** By default `jacocoTestReport` is not automatically triggered by `test`.
3. The `test` task can still be `UP-TO-DATE`/`FROM-CACHE` without invoking JUnit afresh.
4. **Not automatically**; add `check.dependsOn jacocoTestCoverageVerification`.
5. **80%**.
6. **No.** `BUNDLE` calculates the overall aggregate; individual classes may be lower.
7. `LINE` tracks source lines with executed instructions; `BRANCH` tracks true/false/`switch` paths, so a line may cover only one branch.
8. JaCoCo measures execution, not assertion strength.
9. **No.** `.exec` can be a leftover output or restored from cache.
10. Validation for `-1` and `101` was not executed, leaving branches uncovered.
11. Add `assertThrows` tests for `classify(-1)` and `classify(101)`.
12. Check whether **`counter`, `element`, `executionData`, `classDirectories`, exclusions, and test suite scope** match.
13. **No**; a combined report or suite-aware aggregation is required.
14. **Yes**; different denominators yield different policies.
15. **Usually no**; the branch counter may not apply to those classes.
16. They can be counted in **`METHOD`/`CLASS`** as well as `INSTRUCTION`/`LINE` where corresponding bytecode exists.
17. Bytecode/line mappings and JaCoCo instrumentation/counters can shift across JDK/compiler versions.
18. **XML** for machine ingestion; HTML for human readers.
19. **`element = 'CLASS'`**.
20. Coverage only reflects code executed under given test inputs; it does not measure correctness, assertions, security, concurrency, or behavioral completeness.

## Official documentation

- [Gradle User Manual — The JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): plugin, agent, `jacocoTestReport`, `jacocoTestCoverageVerification`, default wiring, and `violationRules`.
- [Gradle DSL — JacocoReport](https://docs.gradle.org/current/dsl/org.gradle.testing.jacoco.tasks.JacocoReport.html): `executionData`, `classDirectories`, `sourceDirectories`, and reports.
- [Gradle DSL — JacocoCoverageVerification](https://docs.gradle.org/current/dsl/org.gradle.testing.jacoco.tasks.JacocoCoverageVerification.html): `violationRules` and threshold checks.
- [Gradle API — JacocoTaskExtension](https://docs.gradle.org/current/javadoc/org/gradle/testing/jacoco/plugins/JacocoTaskExtension.html): agent `destinationFile`, `includes`/`excludes`, `dumpOnExit`.
- [Gradle User Manual — JaCoCo Report Aggregation](https://docs.gradle.org/current/userguide/jacoco_report_aggregation_plugin.html): aggregation by JVM test suite and project variants.
- [Gradle User Manual — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): Java `Test` task, JUnit Platform, test results, rerun/skip semantics.
- [Gradle User Manual — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): `UP-TO-DATE`/`FROM-CACHE`, cacheable `Test`/`JacocoReport` tasks.
- [JaCoCo Official Documentation — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html): `LINE`/`BRANCH`/`INSTRUCTION`/`METHOD`/`CLASS`/`COMPLEXITY` definitions.
- [JaCoCo Official Documentation — Report Checks](https://www.jacoco.org/jacoco/trunk/doc/ant.html): rule elements, counters, ratio/count values, and thresholds.
- [JaCoCo Official Documentation — FAQ](https://www.jacoco.org/jacoco/trunk/doc/faq.html): debug symbols, matching classes, source highlighting.
- [JaCoCo Official Documentation — Class IDs](https://www.jacoco.org/jacoco/trunk/doc/classids.html): class-file mismatch and unexpected 0% coverage.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter `@Test`, `assertEquals`, `assertThrows`.

**Takeaway:** **`test`** runs Java/JUnit with the JaCoCo agent and writes **`.exec`**; **`jacocoTestReport`** analyzes data/classes/sources into HTML/XML/CSV; **`jacocoTestCoverageVerification`** enforces coverage thresholds. **Reports do not run tests automatically; verification is not included in `check` automatically** — wire the task graph explicitly. Use the right **counter, element, minimum, and class scope**, test critical branches, avoid denominator-skewing exclusions, and never equate high coverage with accurate assertions or guaranteed software quality.