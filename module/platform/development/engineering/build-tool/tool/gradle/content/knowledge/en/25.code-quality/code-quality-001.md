# The Role of Quality Gates and Wiring Verification Tools into `check` in Gradle

## 1. What is a quality gate and why is a single verification point needed?

A Java system can compile successfully yet still contain logic bugs, failing tests, code that violates formatting standards, static analysis issues, low test coverage, or changes that fail to meet the team's engineering standards. The `compileJava` command only indicates that the compiler can process the source code according to the current classpath and configuration; it **does not prove that the code meets quality criteria**.

A **quality gate** is a predefined set of conditions used to decide whether a build, commit, or pull request **is allowed to proceed** to the merge, publish, or deploy step. For example:

- All unit tests must pass.
- There are no Checkstyle errors at the severity level agreed upon by the team.
- Line coverage must reach at least an experimental threshold, such as 80%.
- Critical static analysis tasks must be executed and not silently skipped.
- In CI, the quality job must exit with a success code before allowing a merge.

In Gradle, for a Java project, the **`check`** lifecycle task is the natural place to aggregate **verification** work. The command the team wants can be very short:

```bash
./gradlew check
```

However, for that command to act as a real quality gate, we must know **which tasks are already wired into `check`, which ones are not, and which tasks are capable of reporting a build failure**.

### 1.1. A quality gate is not synonymous with a single tool

| Component | Primary Function | Can it serve as a gate? |
| --- | --- | --- |
| `compileJava` | Compiles Java code | Usually a baseline prerequisite when build/check requires compilation |
| `test` | Runs unit tests | Yes, when the test task actually runs and fails on test failures |
| Checkstyle | Checks style rules and certain Java source issues | Yes, when the task is executed and violations cause a failure |
| PMD | Performs static analysis on source code against rulesets | Yes, if the plugin/task is wired and configured to fail properly |
| SpotBugs | Analyzes bytecode to find potential bug patterns | Yes, with the appropriate plugin/task |
| JaCoCo report | Measures/generates coverage reports | **A report alone is not yet a gate** |
| JaCoCo coverage verification | Compares coverage against thresholds | Yes, if the task is wired into `check` |
| Formatter `format` | Automatically modifies source formatting | Should not run auto-formatting of code inside a CI gate |
| Formatter `formatCheck` | Checks formatting only | Yes, if the task is wired and fails properly |
| Dependency/security scan | Detects risky dependencies according to policy | Yes, but false positives and data updates must be handled |

**Principle:** a quality gate is a **control policy**; the Gradle task graph is the mechanism that enforces that policy; tools like Checkstyle/JaCoCo are **signal sources** and do not define the entire policy for the project on their own.

## 2. Distinguishing `check`, `build`, `test`, and `assemble`

When the Java plugin is applied (directly or via `application`, `java-library`), Gradle provides related lifecycle tasks:

- **`assemble`:** produces the configured outputs/artifacts, such as JARs; focuses on build deliverables.
- **`check`:** runs the verification work wired into this task.
- **`build`:** lifecycle task that typically depends on both `assemble` and `check`.
- **`test`:** runs the default test suite of the Java project; usually wired into `check` by the Java plugin.
- **`classes`:** requests compilation of the classes/resource outputs of the main source set.
- **`compileJava`:** compiles the Java sources of the main source set.

Conceptual relationship:

```text
                 :build
                 /    \
                v      v
          :assemble   :check
              |         |
              v         +--> :test               (Java plugin)
            :jar        +--> :checkstyleMain    (Checkstyle plugin)
                        +--> :checkstyleTest    (Checkstyle plugin)
                        +--> :jacocoTestCoverageVerification
                        |          (only when wired manually)
                        +--> :jacocoTestReport
                                   (if reports are desired in the gate)
```

This is a dependency diagram, **not a fixed log execution order**. Gradle may run independent tasks in a different order or in parallel; tasks that are up-to-date or have no sources may show `UP-TO-DATE`/`NO-SOURCE`. Do not conclude that a task performed verification merely because its name appears in the configuration.

### 2.1. `check` is a lifecycle task, not a shell script

The `./gradlew check` command does not automatically scan for every tool installed on the machine by default. It relies on **task dependencies** declared by plugins and build scripts.

If the team installs an independent tool `scanSources` but **does not wire it into `check`**, running `check` does not guarantee that `scanSources` will execute.

Conversely, if a verification task produces an error and is properly wired via `dependsOn`, `check` will fail according to Gradle's mechanism when a dependent task fails.

### 2.2. `assemble` can succeed while `check` fails

A source file can be syntactically valid and produce a JAR normally, yet violate Checkstyle or a test assertion. In that case:

```bash
./gradlew assemble
```

can succeed, whereas:

```bash
./gradlew check
```

can fail. This is expected behavior, not a contradiction in Gradle. To prevent CI from publishing a defective build, force the publish/deploy step to depend on the **gate job**, rather than merely checking whether the artifact was created.

## 3. Two ways a tool becomes part of `check`

### 3.1. Plugin automatically wires tasks into `check`

The Gradle **Checkstyle plugin** creates tasks such as `checkstyleMain` and `checkstyleTest` for Java source sets. With the Java plugin, the Checkstyle tasks are **automatically added to the dependencies of `check`**.

For example:

```kotlin
plugins {
    java
    checkstyle
}
```

After configuring the appropriate ruleset and tool, `./gradlew check` usually already runs the Checkstyle tasks without needing to write additionally:

```kotlin
// No manual addition needed with the standard Checkstyle plugin.
tasks.named("check") {
    dependsOn("checkstyleMain", "checkstyleTest")
}
```

The second snippet is only meant to illustrate the relationship: repeating `dependsOn` for default Checkstyle is redundant. If you create a custom Checkstyle task outside the default source sets or use another plugin, you must verify whether that task is already wired.

### 3.2. Must be wired manually: `jacocoTestCoverageVerification`

The Gradle **JaCoCo plugin** provides the `jacocoTestCoverageVerification` task to evaluate coverage thresholds, but **does not automatically wire this task into `check`**. The reason is that not every project wants coverage thresholds to fail every `check` invocation.

We can proactively enforce the policy:

```kotlin
tasks.named("check") {
    dependsOn(tasks.named("jacocoTestCoverageVerification"))
}
```

If the coverage task requires test data, ensure tests run first:

```kotlin
tasks.named("jacocoTestCoverageVerification") {
    dependsOn(tasks.named("test"))
}
```

**Important:** `dependsOn` both requests that the task be included in the graph and creates an execution dependency relationship. Meanwhile:

- `mustRunAfter` only constrains the order **if both tasks are already included in the graph**; it does not schedule a missing task on its own.
- `shouldRunAfter` is a softer ordering constraint; it does not turn a task into a gate.
- `finalizedBy` is useful for always running reporting/cleanup after a task in appropriate cases, but **does not replace the `check.dependsOn(verificationTask)` policy**.
- `doLast { println("OK") }` does not add a verification tool nor does it define pass/fail thresholds.

## 4. A quality gate requires three conditions simultaneously

A check only becomes a truly useful gate when:

1. **There is a task that performs the check.** For example, the Checkstyle task has source code, config, and an appropriate classpath; JaCoCo has data generated from tests.
2. **The task must be included in the task graph.** Either automatically wired into `check` by a plugin or via `check.dependsOn(taskName)`.
3. **A failing result must fail the build.** Do not suppress errors with `ignoreFailures`, `onlyIf { false }`, or an action that only logs without throwing a failure.

It is possible to have a task named "quality check" that runs with no inputs; Gradle displays `NO-SOURCE`. A task can also return a success code despite violations because of an ignore-failures configuration. Neither case is equivalent to a gate that verified properly.

### 4.1. Distinguishing three types of outcomes

| Status | Meaning | Does it prove quality passed? |
| --- | --- | --- |
| `SUCCESS` | Task finished without reporting an error | Only when the task checked the right inputs/ruleset |
| `UP-TO-DATE` | Gradle determined outputs are still valid based on declared inputs/outputs | Can be valid, but requires trustworthy inputs/rules configuration |
| `FROM-CACHE` | Task output was restored from the cache | Valid under cache conditions, not evidence of a fresh scan |
| `NO-SOURCE` | Task had no suitable sources | Does not prove real sources were checked |
| `SKIPPED` | Task was skipped due to a condition | Must investigate the cause |
| `FAILED` | Task reported an error | Gate failed or infrastructure/configuration error; must classify |

Gradle provides up-to-date checks and the build cache to avoid redundant work. Do not assume `UP-TO-DATE` is an error by default; nor should `NO-SOURCE` be assumed to mean "checked with no errors".

## 5. Complete hands-on lab: Java 17 + JUnit 5 + Checkstyle + JaCoCo

We will build a runnable Java 17 project with a concrete quality gate:

- Java code in `src/main/java`.
- JUnit Jupiter unit tests in `src/test/java`.
- Checkstyle checking main/test sources with a minimal ruleset.
- JaCoCo generating HTML/XML coverage reports and verifying **minimum 80% line coverage**.
- `check` configured to **require** running coverage verification and generating reports.
- `build` will include the gate because the Java/Application plugin connects `build` to `check`.

This lab uses the built-in `application`, `checkstyle`, and `jacoco` plugins and tool artifacts from Maven Central. It requires a compatible JDK 17/toolchain, a compatible Gradle version, and network access or an existing dependency cache.

### 5.1. Directory structure

```text
quality-gate-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── config/
│   └── checkstyle/
│       └── checkstyle.xml
└── src/
    ├── main/
    │   └── java/
    │       └── demo/
    │           ├── Calculator.java
    │           └── Main.java
    └── test/
        └── java/
            └── demo/
                └── CalculatorTest.java
```

There is no need to pre-create `build/`; Gradle generates outputs when tasks run. If the project has a Gradle Wrapper, use the repo's Wrapper.

### 5.2. Settings file

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "quality-gate-lab"
```

A simple project only needs the root name. This is not a multi-project build, so we can focus on observing the Java plugin's `check`.

### 5.3. Build script: wiring the entire gate

**`build.gradle.kts`:**

```kotlin
plugins {
    application
    checkstyle
    jacoco
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.Main")
}

checkstyle {
    toolVersion = "10.21.4"
}

jacoco {
    toolVersion = "0.8.12"
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)
    violationRules {
        rule {
            limit {
                counter = "LINE"
                value = "COVEREDRATIO"
                minimum = "0.80".toBigDecimal()
            }
        }
    }
}

tasks.named("check") {
    dependsOn(
        tasks.jacocoTestReport,
        tasks.jacocoTestCoverageVerification
    )
}
```

Explanation of the key parts:

- `application` applies Java capabilities and provides the `run` task.
- `checkstyle` creates tasks to check Java sources and automatically wires them into `check`.
- `jacoco` attaches the coverage agent to tests and creates report/verification tasks; **coverage verification is wired manually**.
- `useJUnitPlatform()` selects the JUnit 5 runner, and does not automatically add JUnit dependencies.
- `jacocoTestReport.dependsOn(test)` prevents requesting the report before tests have run.
- `jacocoTestCoverageVerification.dependsOn(test)` ensures test execution data exists before evaluation.
- `check.dependsOn(report, verification)` ensures both tasks are actually scheduled when running `check`.
- The `0.80` threshold is an **example for the entire module using the LINE COVEREDRATIO metric**, not a mandatory universal rule for all projects.

**Ordering note:** `jacocoTestReport` and `jacocoTestCoverageVerification` both depend on `test` but do not depend on each other. Gradle does not guarantee that the report finishes generating before verification runs. If verification fails, the report may or may not have been generated depending on execution. When you need to collect more errors and reports in CI, see `--continue` and dedicated reporting configuration.

### 5.4. Checkstyle configuration

**`config/checkstyle/checkstyle.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="LineLength">
        <property name="max" value="120"/>
    </module>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
        <module name="NeedBraces"/>
    </module>
</module>
```

This is a ruleset **small enough for learning how gates work**, not a complete enterprise code quality rule set.

- `LineLength` reports lines longer than 120 characters.
- `AvoidStarImport` reports import statements that use `*`.
- `NeedBraces` requires braces for certain control-flow statements.
- By default, Checkstyle tasks can fail the build when errors occur, unless you configure ignore-failures or a different threshold.

The Checkstyle plugin normally looks for `checkstyle.xml` in `config/checkstyle` at the root project. When running in a multi-project build, explicitly specify `configDirectory` or the appropriate ruleset location for each project. Do not rely on a guessed directory when subprojects have different layouts.

### 5.5. Java 17 code: calculator class

**`src/main/java/demo/Calculator.java`:**

```java
package demo;

public final class Calculator {
    public int add(int first, int second) {
        return first + second;
    }
}
```

**`src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println(new Calculator().add(2, 3));
    }
}
```

The output of `Main.main` is `5`. This is a complete program runnable with Java 17; it has no external runtime libraries.

### 5.6. JUnit Jupiter tests verifying both logic and application execution path

**`src/test/java/demo/CalculatorTest.java`:**

```java
package demo;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, new Calculator().add(2, 3));
    }

    @Test
    void mainPrintsFive() {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        PrintStream original = System.out;

        try (PrintStream capture =
                     new PrintStream(output, true, StandardCharsets.UTF_8)) {
            System.setOut(capture);
            Main.main(new String[0]);
        } finally {
            System.setOut(original);
        }

        assertEquals("5" + System.lineSeparator(),
                output.toString(StandardCharsets.UTF_8));
    }
}
```

The test code serves two purposes:

1. `addsTwoNumbers` verifies the `Calculator.add` method.
2. `mainPrintsFive` invokes the application and compares the stdout produced by the program.

`System.out` is a global resource; replacing it in a test must be restored in `finally`. This simple example only has a single test suite that does not run tests modifying `System.out` in parallel. In larger projects, prefer testing logic with unit tests that do not depend on global I/O or control parallel execution if enabled.

The Checkstyle ruleset in section 5.4 only requires relatively light rules. The imports in the code do not use wildcards, braces are present for required blocks, and there are no unusually long lines.

### 5.7. Running commands and verifying

If the repo already has a Gradle Wrapper, use it. If creating a new directory from the files above **without a Wrapper yet**, the machine needs a compatible installed Gradle version to run once:

```bash
gradle wrapper
```

Linux/macOS:

```bash
./gradlew --version
./gradlew --quiet run
./gradlew clean check --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat --quiet run
.\gradlew.bat clean check --console=plain
```

**Stdout produced by the Java `Main` program:**

```text
5
```

The `check` command succeeds when tests pass, Checkstyle accepts the sources, coverage execution data is complete, and coverage verification meets the threshold. Do not claim the entire Gradle log only contains the line `5`: that is the stdout of `run`, whereas `check` has its own task status logs.

### 5.8. Finding which tasks are actually scheduled

Use:

```bash
./gradlew check --dry-run --console=plain
```

`--dry-run` shows the task plan Gradle intends to run, but **does not execute the checks**. It is useful to see that `test`, `checkstyleMain`, `checkstyleTest`, `jacocoTestReport`, `jacocoTestCoverageVerification`, and `check` belong to the task graph.

Do not use a `--dry-run` result to prove that a quality gate has passed. For real results, you must run `./gradlew check`.

### 5.9. Reports to inspect

With a typical Java/Test/Checkstyle/JaCoCo configuration, you can inspect:

| Report | Common Location |
| --- | --- |
| JUnit HTML | `build/reports/tests/test/index.html` |
| Checkstyle main | Under `build/reports/checkstyle/` |
| Checkstyle test | Under `build/reports/checkstyle/` |
| JaCoCo HTML | `build/reports/jacoco/test/html/index.html` |
| JaCoCo XML | Under `build/reports/jacoco/test/` |

Exact paths depend on plugins and report settings; if the build configures a different `layout.buildDirectory` or changes the report destination, use the task's actual path. Having HTML reports alone **does not prove the gate enforced thresholds**: check that the verification task ran and reported the proper status.

## 6. Experiments: intentionally failing each group of checks

Perform the following steps on a **copy** of the project or an experimental branch, changing only **one factor** at a time and restoring it before trying the next item.

### 6.1. Making Checkstyle report an error

In `src/main/java/demo/Calculator.java`, add a wildcard import:

```java
package demo;

import java.util.*;

public final class Calculator {
    public int add(int first, int second) {
        return first + second;
    }
}
```

This Java code still compiles, but `AvoidStarImport` from Checkstyle will report a violation. The command:

```bash
./gradlew check --console=plain
```

is expected to **fail at `checkstyleMain`**, showing that compiling successfully in terms of Java syntax is not enough to pass the gate. After observing the error, remove the wildcard import line and restore `Calculator.java`.

### 6.2. Making a unit test fail

In the `addsTwoNumbers` test, change the expected value from `5` to `99`:

```java
@Test
void addsTwoNumbers() {
    assertEquals(99, new Calculator().add(2, 3));
}
```

This is a **method snippet to replace**, not a standalone Java file. The `test` task will report an assertion failure, and because the Java plugin connects `test` to `check`, the quality gate fails.

Run:

```bash
./gradlew test --console=plain
./gradlew check --console=plain
```

Restore the expected value to `5` after the experiment.

### 6.3. Making coverage verification fail

Keep unit tests passing, but in `build.gradle.kts` change the JaCoCo threshold from `0.80` to a value higher than what is measured on the project. For example, setting `1.00` may cause the gate to fail if sources have untested lines/constructors; however, if coverage actually reaches 100%, it can still pass.

One way to **reliably test the failure path** is to set a threshold greater than `1.00`, but a JaCoCo ratio must lie in the range 0..1; such an invalid value is not a valid threshold. **Do not use meaningless values to verify production builds.**

A more meaningful approach:

1. Keep only `addsTwoNumbers`, temporarily removing the `mainPrintsFive` test.
2. Keep the `0.80` threshold (or adjust to a realistic threshold higher than measured coverage).
3. Run `./gradlew clean check --console=plain`.
4. Observe `jacocoTestCoverageVerification` reporting insufficient coverage if the actual metric is below the threshold.
5. Open the JaCoCo report to see which lines/methods were not executed.
6. Restore the `mainPrintsFive` test and re-run the gate.

Because coverage also depends on how the tool counts bytecode, **do not promise that removing a single test will definitely drop the ratio below 80%**. Read the actual ratio first, pick a valid threshold above that ratio to demonstrate the gate blocking, and then return the policy to the agreed value.

### 6.4. Why can `jacocoTestReport` succeed while the gate still fails?

`jacocoTestReport` only aggregates data and generates reports. If coverage is 40%, the report task can still succeed because it does not treat 40% as an error on its own. It is the `jacocoTestCoverageVerification` task that contains `violationRules` and fails the build when the ratio is not met.

Comparison table:

| Task | Role | If coverage is low |
| --- | --- | --- |
| `test` | Runs tests and generates execution data via the JaCoCo agent | Tests can still pass |
| `jacocoTestReport` | Generates XML/HTML coverage reports | Can still pass |
| `jacocoTestCoverageVerification` | Compares coverage against rules | Fails if violated |
| `check` | Verification aggregation point | Fails if a gate dependency fails |

**Conclusion:** measurement is not the same as rule enforcement. A quality gate requires both **measurement** and **enforcement**.

## 7. `dependsOn`, `mustRunAfter`, `finalizedBy`: using them properly

This distinction is especially important when the development team writes custom verification tasks.

| API | What is guaranteed? | Automatically adds new task to graph? | Use for gates? |
| --- | --- | --- | --- |
| `dependsOn(task)` | The dependent task must be run/resolved before the current task | **Yes** | **Yes** |
| `mustRunAfter(task)` | If both are scheduled, the order is enforced | No | Insufficient alone |
| `shouldRunAfter(task)` | Optimizes ordering when appropriate | No | Insufficient |
| `finalizedBy(task)` | Schedules finalizer to run after the task per Gradle semantics | Yes, as a finalizer | Use for cleanup/reports, does not replace a gate |
| `doFirst/doLast` | Adds an action inside the running task | Does not add an independent verification task | Only useful if the action actually verifies and fails on error |
| `onlyIf` | Decides whether the task should execute | No | Can accidentally cause a gate to be skipped |

**Common mistake:**

```kotlin
tasks.named("jacocoTestCoverageVerification") {
    mustRunAfter(tasks.named("test"))
}
```

The snippet above **does not cause `test` to run automatically** when invoking `jacocoTestCoverageVerification`. To create a producer–consumer relationship for coverage data, use `dependsOn(tasks.named("test"))`, as shown in the main example.

### 7.1. Do not turn `check` into a "print conclusion" task

Insufficient example:

```kotlin
tasks.named("check") {
    doLast {
        println("All checks passed")
    }
}
```

The log line only prints when the task reaches that action, but does not verify that tests/coverage/analysis actually exist or have sufficient inputs. If verification tasks are not declared, the gate can produce a false "green".

To summarize a gate, you can generate a report from actual task results; however, CI should rely on **the exit code of the Gradle command** and artifacts/reports, not parse the string "All checks passed" and infer that the build passed.

### 7.2. Adding a custom verification task

If an organization has a specific rule not provided by a plugin, you can create a custom task and wire it into `check`. Demo example **checking only for the existence of a documentation file**:

```kotlin
val verifyReadme by tasks.registering {
    group = "verification"
    description = "Require a README.md in the root project"

    val readme = layout.projectDirectory.file("README.md")
    inputs.file(readme)

    doLast {
        check(readme.asFile.isFile) {
            "README.md is required"
        }
    }
}

tasks.named("check") {
    dependsOn(verifyReadme)
}
```

This is a **separate configuration snippet**, and should only be applied if the actual project has a policy requiring a README. If the goal is to detect a missing file, `inputs.file(readme)` may trigger a Gradle validation error before the action runs when the input file does not exist; when designing a proper task, use an optional input or appropriate existence-checking logic. What matters is that a custom task must have proper **input semantics**, fail clearly on violation, and be wired into `check`.

For complex rules or multiple projects, write a custom task type with input/output annotations instead of stuffing check logic into an anonymous `doLast`. This is an example to understand wiring, not a complete plugin for production use.

## 8. How to wire other tools into `check`

Not all plugins share the same wiring mechanism.

### 8.1. PMD (built-in plugin)

Gradle has a `pmd` plugin for Java static analysis. When applied alongside the Java plugin:

```kotlin
plugins {
    java
    pmd
}
```

Gradle creates PMD tasks for source sets and has a mechanism to wire the plugin's checks into `check` following the verification model. However, PMD needs an appropriate tool version and ruleset. Do not infer that "having `pmd` means all bug types are detected." A ruleset that is too small or mismatched sources can still yield empty results.

### 8.2. SpotBugs (external plugin)

An external plugin such as SpotBugs can create `spotbugsMain`/`spotbugsTest` tasks, but auto-wiring behavior, versions, and failure configuration can vary by plugin/release.

Example **configuration snippet only when the plugin is already applied and the task exists**:

```kotlin
tasks.named("check") {
    dependsOn(tasks.named("spotbugsMain"))
}
```

Do not paste this snippet into the main example before applying the SpotBugs plugin; Gradle will report that the task does not exist. Read the documentation for the **exact plugin version** to determine whether manual wiring is needed.

### 8.3. Formatters: check instead of auto-fixing code

Many formatters provide two groups of tasks:

- `format`/`apply`: modifies sources.
- `formatCheck`/`check`: verifies whether sources match formatting rules.

A good CI gate should **check** and fail if non-compliant, rather than silently modifying the checked-out code and returning "pass". Conceptual example:

```kotlin
tasks.named("check") {
    dependsOn(tasks.named("formatCheck"))
}
```

The `formatCheck` task is just a hypothetical name for a specific plugin; it is not built into the Gradle Java plugin. Use the exact task name registered by your plugin, such as `spotlessCheck` if using Spotless with the appropriate version documentation.

### 8.4. Security/dependency scans

A security scanner may pull data from a CVE database, policy server, or external repository. If a scan task is wired into `check`:

- Define what severity fails the build.
- Control reviewed exceptions with expiration dates.
- Distinguish "scan failed due to infrastructure" from "scan completed and found vulnerabilities".
- Protect scanner tokens/credentials and never put them into public logs/reports.
- Consider offline/CI mode when the scan service is unavailable.

Do not equate having "a security plugin" with a pipeline that fully protects the software supply chain.

## 9. Organizing gates in a multi-project build

A real-world system might look like:

```text
root
├── :core             (java-library)
├── :service          (application)
├── :adapter-http     (java-library)
├── :test-fixtures    (test helpers)
└── :platform         (java-platform)
```

Each Java project has its own `:module:check` task. To run verification across all projects that apply the Java plugin, you can invoke:

```bash
./gradlew check
```

However, you must understand Gradle task selection in multi-project builds and the actual project structure; whether root has `check`, how identically named tasks are selected, and which plugins are applied depend on the build model. The most precise and reliable commands for a specific project are:

```bash
./gradlew :core:check
./gradlew :service:check
```

To create an **explicit aggregate gate**, you can register a task at the root:

```kotlin
tasks.register("qualityGate") {
    group = "verification"
    description = "Run checks for the main JVM subprojects"

    dependsOn(
        ":core:check",
        ":service:check",
        ":adapter-http:check"
    )
}
```

This example is **only valid when those project/task paths actually exist**; it is not a snippet to paste into a single-project lab. In large organizations, a shared convention plugin allows Java modules to share the same policy without copying every Checkstyle/JaCoCo block.

### 9.1. Convention plugin for Java quality policy

A team can create a `company.java-quality` plugin, inside which it:

1. Applies Java/Checkstyle/JaCoCo in the appropriate context.
2. Configures reviewed Checkstyle/JaCoCo versions and rulesets.
3. Configures JUnit Platform when projects use JUnit 5.
4. Creates/wires coverage verification into `check` according to policy.
5. Adds report formats required by CI.
6. Provides a transparent exception mechanism for special modules.
7. Restricts configuration that does not fit platform projects or non-Java projects.

Note that putting all policy inside root `subprojects { ... }` can increase coupling and configuration-order dependencies. Convention plugins are usually easier to maintain as systems grow, though there is no need to build a complex plugin for just a single project.

### 9.2. Different modules have different thresholds

Policies can specify:

- Core libraries: higher line coverage due to critical logic.
- Application shell: requires integration tests and external behavior checks beyond unit tests.
- Generated code: appropriately excluded from metrics if aligned with policy and documented.
- API contract modules: prioritize compatibility tests and schema checks.
- Platform BOM project: has no Java sources, so it does not need Checkstyle/JaCoCo in the same way.

Some policies should be standardized across the organization; others only need to apply to appropriate projects. **Do not force every project to use the same coverage threshold regardless of role/complexity.**

## 10. Quality gates in CI: from PR to merge and release

Workflow model:

```text
Pull request
    |
    v
Checkout + Gradle Wrapper
    |
    v
Restore dependency cache / provision JDK 17
    |
    v
./gradlew clean check --console=plain
    |
    +-- FAIL --> record red status, archive reports, block merge
    |
    +-- PASS --> can run integration/contract/security checks
                    |
                    v
              policy review / approval
                    |
                    v
                allow merge
                    |
                    v
              build/publish/deploy per pipeline
```

The quality gate should be a **required check** under repository policy: if the job fails, the pull request cannot be merged. Simply writing `./gradlew check` in a README without configuring CI branch protection is merely guidance, not an enforcement mechanism in the collaboration workflow.

### 10.1. Minimal shell pipeline example

```bash
set -e
./gradlew --version
./gradlew clean check --console=plain
```

`set -e` is suitable for POSIX shells in this example; it is not PowerShell syntax. The CI runner needs a JDK/toolchain, the Gradle Wrapper, and resolvable dependencies. The exit code of `./gradlew check` is the critical signal for CI to mark failure.

When using a specific CI platform (GitHub Actions, GitLab, Jenkins, Azure Pipelines), you also need to declare checkout, JDK setup, caching, artifact upload, merge policy, and credentials according to that platform. Do not invent a "universal CI" YAML without specifying the system.

### 10.2. Using `--continue` to collect more errors

By default, when a task fails, Gradle may stop executing dependent tasks and skip remaining work. To attempt running remaining independent tasks and gather more results:

```bash
./gradlew check --continue --console=plain
```

`--continue` does not turn a failing build into a passing one. It tells Gradle to continue tasks **that can run independently** and then report all discovered failures. Tasks directly depending on a failed task may still be skipped. Therefore, do not promise that every report will always be produced on every failure.

### 10.3. Archiving reports even when the job fails

In CI, archive:

- JUnit HTML/XML test results.
- Checkstyle XML/HTML or SARIF when configured.
- JaCoCo HTML/XML.
- SpotBugs/PMD/security scanner reports if the project uses them.
- Relevant Gradle Wrapper/JDK details and task failures.

The artifact upload step should be configured to run **even when `check` fails**, using your CI platform's syntax. Avoid writing credentials, tokens, or secrets into reports or artifact logs.

## 11. Designing trustworthy thresholds and gate policies

A coverage threshold is not "higher is always better" in every project. For instance, an 80% line coverage gate can be useful as a minimum signal, but:

- High coverage does not prove assertion quality.
- A test that runs code without verifying outputs can still increase coverage.
- Branch coverage differs from line coverage.
- Unit coverage does not replace integration/contract/end-to-end tests.
- Automatically generated code may require a different measurement policy than handwritten code.
- A critical class at 0% can be masked by an overall module score of 90%.

**Choose metrics clearly.** JaCoCo can measure INSTRUCTION, BRANCH, LINE, METHOD, CLASS, and other counters; `value = "COVEREDRATIO"` is a ratio from 0..1, not a percentage number like 80. A module-wide gate should be supplemented by checks on high-risk areas where appropriate.

### 11.1. Distinguishing "module reaches 80%" from "every class reaches 80%"

In JaCoCo, the default rule normally applies at the `BUNDLE` level. When declaring only:

```kotlin
violationRules {
    rule {
        limit {
            counter = "LINE"
            value = "COVEREDRATIO"
            minimum = "0.80".toBigDecimal()
        }
    }
}
```

the intent is a coverage threshold for the bundle/module scope per the rule. If each class needs to meet its own threshold, you can use:

```kotlin
violationRules {
    rule {
        element = "CLASS"
        limit {
            counter = "LINE"
            value = "COVEREDRATIO"
            minimum = "0.80".toBigDecimal()
        }
    }
}
```

This snippet is an **alternative option**; do not add it to the lab project if you want to keep a module-level threshold. In practice, you may need to transparently exclude generated classes or set module-appropriate thresholds.

### 11.2. Transitioning from no gate to a strict gate

A large codebase may already have many violations. Introducing a high threshold immediately without a plan will keep CI permanently red, tempting the team to disable the gate.

A possible roadmap:

1. Measure the current baseline with verifiable reports.
2. Identify critical bug rules that must be blocked immediately.
3. Categorize violations that can be auto-fixed versus violations requiring refactoring.
4. Set a minimum viable policy with clear scope and owners.
5. Increase thresholds according to plan, monitoring so quality does not regress.
6. Maintain exceptions with rationale, reviewers, and expiration dates.
7. Do not turn every warning into a blocker if it lacks value or generates excessive false positives.

If a team chooses a "do not decrease coverage in new code" policy, they need tooling that measures changed lines and an appropriate comparison baseline. **The basic JaCoCo plugin does not provide changed-line coverage inside `check` out of the box**; additional tooling or pipeline logic and reliable comparison data are required.

### 11.3. Avoiding faked passing results

Some anti-patterns:

```kotlin
// DO NOT DO THIS in a mandatory quality gate:
tasks.withType<org.gradle.api.plugins.quality.Checkstyle>().configureEach {
    isIgnoreFailures = true
}
```

`isIgnoreFailures = true` allows the Checkstyle task to complete successfully despite violations. It can be temporarily useful during an observation phase, but **is inappropriate when the team claims Checkstyle is a mandatory condition**.

Similarly, `onlyIf { false }` or `enabled = false` on a verification task prevents it from running; a green CI run afterward does not prove the policy was checked. If exceptions are needed, document their scope and conditions explicitly instead of silently disabling checks.

## 12. Task graph relationships to inspect

### 12.1. `check` dependencies can be added by other plugins

A plugin might call:

```kotlin
tasks.named("check") {
    dependsOn(tasks.named("customLint"))
}
```

If the `customLint` task is registered by that plugin, this wiring is valid. However, if the project does not yet have the plugin/task, `tasks.named("customLint")` will throw a configuration error. Do not copy snippets from another plugin's documentation before applying that plugin.

### 12.2. `test.finalizedBy(report)` is not a coverage policy

You can write:

```kotlin
tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}
```

When `test` is included in the graph, the report is a finalizer and is scheduled according to its semantics. This is a useful way to generate reports **after** tests, even in some test-failure scenarios. However, it **does not enforce a coverage ratio** and does not make `jacocoTestCoverageVerification` a dependency of `check`.

If coverage thresholds are mandatory, always inspect the rules and the verification task wiring.

### 12.3. Do not confuse `dependsOn` with artifact inputs/outputs

A quality verification task may need class files, test execution data, rulesets, and source directories. Declaring `dependsOn` only ensures the related tasks are included in the graph with a dependency order; it does not turn arbitrary files into **properly declared inputs/outputs**.

For complex custom tasks, use typed properties and input/output annotations so Gradle tracks caching and up-to-date checks accurately. Do not write a task that invokes a tool via shell without declaring input files and expect the build cache to be accurate.

## 13. Speed, caching, and running gates in the developer workflow

A quality gate that is too slow may discourage developers from running it; one that is too lenient may miss issues. Balance this by:

- Running fast unit tests + static checks in local and PR `check`.
- Separating slow integration/end-to-end tests into a separate task group or job if they are genuinely time-consuming.
- Running comprehensive jobs for releases or merges into important branches.
- Using Gradle parallel execution, build cache, and configuration cache when plugins/tasks are compatible.
- Applying tools only to relevant projects/source sets.
- Avoiding loading multiple scanning plugins with overlapping functionality that add no value.

**Do not use `--offline` to "speed up the gate" if a plugin needs fresh data** such as security advisories. If a repository/cache lacks an artifact, an offline build can fail due to infrastructure rather than code quality.

### 13.1. `--rerun-tasks` and trusting results

```bash
./gradlew check --rerun-tasks --console=plain
```

This option forces tasks to re-run rather than relying on normal up-to-date checks; it can be useful when investigating untracked inputs. It does not fix an incorrect ruleset, add missing tasks, or prove that every independent report is valid.

### 13.2. Cache hits do not replace task correctness

If a Checkstyle/JaCoCo task or custom analysis uses caching, Gradle needs to know inputs such as sources, tool version, ruleset, and execution data. When a plugin or task declares inputs improperly, the cache may reuse inappropriate results.

That is why you should use standard plugin/task APIs, pinned tool versions, and clear configuration instead of an `Exec` task running an arbitrary script without inputs/outputs.

## 14. Diagnosing issues when `check` does not run tools as expected

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Task 'check' not found` | Project does not apply an appropriate Java/base/verification plugin | Check plugins and `tasks --all` |
| `check` runs but `test` is missing | Task graph did not wire tests or target project is different | Check `check --dry-run` and project path |
| Checkstyle runs `NO-SOURCE` | Source set has no Java files or path is wrong | Check `src/main/java` and `src/test/java` |
| Checkstyle cannot find ruleset | `config/checkstyle/checkstyle.xml` misplaced or invalid | Check `configDirectory` and XML |
| Checkstyle reports violations yet `check` is green | `ignoreFailures` is set or task is not wired properly | Read Checkstyle config and task graph |
| `jacocoTestReport` runs with no data | Tests have not run or JaCoCo agent not attached | Add `dependsOn(test)`, check `build/jacoco` |
| Coverage report is 40% yet gate is green | Only reporting exists; verification is missing from `check` | Add `check.dependsOn(jacocoTestCoverageVerification)` |
| Verification runs before tests | Missing explicit dependency | Add `verification.dependsOn(test)` |
| `mustRunAfter(test)` but tests do not run | Ordering does not add a task to the graph | Use `dependsOn(test)` |
| JaCoCo checks wrong module | Default task only reads data/sources of configured suite | Check executionData/sourceSets and aggregation |
| CI is green despite failing tests | Test task skipped/ignoreFailures or CI ignores exit code | Check task config and required job |
| `./gradlew assemble` green, `check` red | Compiling/packaging does not mean quality passed | Block merge/release on `check` |
| JUnit tests report `No tests found` | Wrong engine/dependency/platform or path/class naming | Check JUnit deps and `useJUnitPlatform()` |
| `test` runs on a different JVM than required | Toolchain/test launcher not configured | Check `javaToolchains` and test Java launcher |
| SpotBugs task not found | Plugin not applied or task name differs | Run `tasks --all` and check docs for exact version |
| Checkstyle version reports Java class error | Checkstyle tool requires a compatible JDK | Cross-check Checkstyle tool version and Gradle/JDK toolchain |
| Build unusually slow | Task scans too broadly, lacks cache, runs heavy checks | Profile tasks and optimize with verification |
| CI fails to save reports after failure | Artifact upload only runs on job success | Configure upload step with `always` condition |
| 80% coverage yet bugs still slip through | Coverage only measures executed code, not test correctness | Write assertions, edge cases, and integration tests |

### 14.1. Quick debugging workflow

1. Run `./gradlew tasks --all` to confirm tasks exist.
2. Run `./gradlew check --dry-run` to see which tasks are scheduled.
3. Verify source locations and Checkstyle ruleset path.
4. Run individual tasks: `test`, `checkstyleMain`, `checkstyleTest`, `jacocoTestReport`, `jacocoTestCoverageVerification`.
5. Read actual stacktraces/reports on failure.
6. Check `ignoreFailures`, `onlyIf`, `enabled`, and active rules.
7. Run the real `check`, not just `--dry-run`.
8. In CI, verify the **exit code** and ensure the quality job is a required check.

## 15. Distinguishing quality failures from infrastructure failures

A quality gate can fail to complete for many reasons:

- A test assertion genuinely failed.
- Checkstyle found a real violation.
- JaCoCo coverage is below threshold.
- Maven Central or a proxy could not download JUnit/Checkstyle/JaCoCo.
- The JDK 17 toolchain was not provisioned.
- CI ran out of memory, the runner was killed, or a filesystem error occurred.
- The security scanner could not reach the metadata service.
- A plugin is incompatible with the running Gradle version.

For the first group of failures, fix the code/tests/policy according to workflow. For environment failures, fix the infrastructure/configuration; **do not disable the gate just to make the job green**.

A build that fails due to infrastructure must still be treated as **ineligible to merge**, even though it does not prove poor code quality. CI should label/classify failures so responders do not have to guess.

## 16. When should `check` run locally, on PRs, and at release?

| Stage | Goal | Appropriate Gate |
| --- | --- | --- |
| Developer editing code | Fast feedback | Relevant unit tests and static checks |
| Before push | Catch basic violations | `./gradlew check` when fast enough |
| PR validation | Enforced merge condition | `check` + other required jobs |
| Merge to main branch | Protect integration | Repo-wide or reliable affected-module gates |
| Release | Product/release quality | `build` + integration/security/compatibility checks |
| Production deploy | Operational protection | Approvals, artifact provenance, rollout checks, monitoring |

Not every test has to live inside a **single** `check` task. For example, integration tests requiring real databases/containers can be a separate job that is still required by CI before merge or release. An organizational quality gate is a **set of conditions**, while `check` is the standard entry point for verification tasks within a Gradle project.

## 17. Common misconceptions about `check` to avoid

### 17.1. "I installed JaCoCo, so `check` automatically blocks low coverage"

No. JaCoCo creates coverage data/report/verification tasks, but **`jacocoTestCoverageVerification` is not automatically depended upon by `check`**. You must add threshold rules and explicit wiring.

### 17.2. "Having an HTML report means we have a quality gate"

No. HTML is a readable artifact. It does not automatically fail CI when thresholds are breached. A verification task or CI policy must turn results into a pass/fail status.

### 17.3. "`mustRunAfter` alone is enough"

No. `mustRunAfter` does not schedule a task. If `check` does not depend on the task, the task may never run.

### 17.4. "Green `check` means bug-free code"

No. `check` only proves that the **configured and executed** rules reported no errors within the checked scope. A small test suite, narrow ruleset, or low coverage can still let bugs slip through.

### 17.5. "Running `build` means we don't need to care about `check`"

Java `build` normally depends on `check` and `assemble`, but if a custom build script alters the task graph or a plugin does not wire its tool into `check`, running `build` still does not guarantee every organizational scan was executed. Inspect the actual task graph.

### 17.6. "Setting `ignoreFailures` to false everywhere is enough"

No. A tool can run as `NO-SOURCE`, lack rules, lack data, or not be wired into the task graph. Policy must verify both **the presence and quality of inputs**.

## 18. Checklist for adding a new tool to a quality gate

When a team wants to add a new scanner/linter/plugin, they should answer:

1. What class of defects does this tool catch that existing tools do not?
2. Are plugin/tool versions pinned and compatible with the Gradle Wrapper and Java toolchain?
3. Where does the rule config live, and is it reviewed via PR?
4. What is the exact verification task name? Is it actually created in the target projects?
5. Does the task auto-wire into `check`? If not, has `dependsOn` been added?
6. Does the task have sufficient inputs (sources, bytecode, metadata, test results)?
7. If a rule is violated, does the task actually fail the build?
8. If inputs are absent, does the task report `NO-SOURCE`, and should that be treated as a policy error?
9. Where will results/reports be stored, and who has permission to view them?
10. Does CI block merging when the quality task is red?
11. Is there a plan for triaging false positives and time-bound exceptions?
12. Is the performance impact acceptable?
13. Does the tool require network access or secrets? Are they supplied securely?
14. Is there an intentional violation test demonstrating that the gate actually works?
15. Has it been tested in a clean CI environment, not just a cached laptop?

A good gate is not a long list of plugins. It is a **measurable, enforced set of conditions with clear ownership and remediation paths when failed**.

## 19. Hands-on exercises

**Exercise A — distinguishing lifecycle tasks.** In the section 5 project, run `assemble`, `check`, and `build`. Inspect the task graph and explain why a build can package a JAR yet still fail quality criteria.

**Exercise B — inspecting wiring.** Run `./gradlew check --dry-run`. List the tasks created by the Java plugin, Checkstyle plugin, and JaCoCo plugin. Which tasks are auto-wired and which must be wired manually?

**Exercise C — Checkstyle violation.** Add a wildcard import to `Calculator.java` and run `check`. Which task fails? Fix the code and re-run.

**Exercise D — test failure.** Change expected `5` to `99` in `CalculatorTest`. Why does `test` failing cause `check` to fail? Where is the JUnit report located?

**Exercise E — coverage threshold.** Run `jacocoTestReport`, read the current line coverage, then raise a valid threshold above the measured ratio. Why is an HTML report alone insufficient to block merges?

**Exercise F — removing wiring.** Temporarily remove `check.dependsOn(jacocoTestCoverageVerification)` while keeping `violationRules`. When running `check`, what happens to the coverage gate? Restore the wiring.

**Exercise G — `mustRunAfter` vs `dependsOn`.** Change `verification.dependsOn(test)` to `verification.mustRunAfter(test)` on a copy, then run only the verification task in a clean environment. Why does ordering not automatically add `test` to the graph?

**Exercise H — adding a custom task.** Create a `verifyProjectMetadata` task that checks for a predefined metadata file and is wired into `check`. If the file is missing, how should the task report a meaningful failure?

**Exercise I — multi-project.** Given `:core`, `:service`, `:adapter-http`, design `:qualityGate` at the root depending on each `:module:check`, and explain when a convention plugin should be used to standardize rulesets.

**Exercise J — CI report retention.** Design a shell/CI pipeline where `./gradlew clean check` is a merge condition, HTML/XML reports are still uploaded if the build fails, and tokens never appear in logs.

**Exercise K — coverage is not correctness.** A test calling a method without asserting anything still raises coverage. Write assertions checking edge cases to demonstrate why coverage metrics must accompany test quality.

**Exercise L — false positives and exceptions.** A Checkstyle rule generates many low-value warnings in generated sources. Propose how to scope the policy, document the exclusion rationale, reviewer, and expiration date instead of disabling everything.

### Self-check questions

1. How does a quality gate differ from a `compileJava` task?
2. What purpose does the `check` task serve in a Java project?
3. Does `assemble` automatically guarantee that unit tests pass?
4. How does `build` typically relate to `assemble` and `check`?
5. Does the Gradle Checkstyle plugin wire `checkstyleMain` and `checkstyleTest` into `check`?
6. Does `check` automatically run `jacocoTestCoverageVerification` when only `jacoco` is applied?
7. How does `jacocoTestReport` differ from `jacocoTestCoverageVerification`?
8. Why is `dependsOn` more important than `mustRunAfter` for scheduling quality gates?
9. When verification needs test execution data, what dependency relationship should be declared?
10. Why does a `NO-SOURCE` task not prove that Java sources were analyzed?
11. How does `ignoreFailures` affect quality gate outcomes?
12. Does 80% line coverage guarantee that all business rules are tested properly?
13. What do `counter = "LINE"` and `value = "COVEREDRATIO"` mean?
14. If you want each class to meet a threshold rather than the whole module, which rule setting must change?
15. Why should a formatter `apply` task not be run as a gate that silently modifies code?
16. How can you inspect which tasks `check` schedules without actually executing them?
17. When Checkstyle fails and the JaCoCo report has not yet been generated, how does `--continue` help and what are its limits?
18. In a multi-project build, why is `:core:check` different from `:service:check`?
19. Why must CI rely on Gradle's exit code rather than parsing a custom-printed "quality passed" string?
20. When a security scanner encounters a network error, should code quality be marked as passing? Why?
21. How do convention plugins help organize quality policies across multiple modules?
22. Why should rulesets, tool versions, and report configuration be managed under version control?
23. What is the difference between `UP-TO-DATE` and a task not being scheduled at all?
24. When should integration/security gates be separated into another job while still required before merge?

**Official documentation:** [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html), [Gradle — Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html), [Gradle — JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html), [Gradle — Task Dependencies](https://docs.gradle.org/current/userguide/controlling_task_execution.html), [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/).

**Takeaway:** `check` is the **verification aggregation point** of a Java build; it does not automatically discover every tool you expect. The Checkstyle plugin automatically wires standard tasks into `check`, whereas JaCoCo coverage verification must have thresholds configured and be wired via `dependsOn`. A reliable quality gate requires **real task execution + valid inputs/rulesets + failure propagation + CI merge-blocking policy**; reports and coverage metrics are only supporting data for decisions.