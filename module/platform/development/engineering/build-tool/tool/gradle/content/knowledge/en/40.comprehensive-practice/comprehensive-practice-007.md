# Setting Up Integration Tests, Quality Gates, and CI Reporting with Gradle

A Java build can compile cleanly and pass unit tests, yet still fail when multiple components work together: reading/writing data, interacting with a database, making HTTP calls, connecting to a message queue, starting the application, or distributing artifacts. In CI/CD, what must be ensured is not merely that `./gradlew test` passes, but also that **integration tests are executed under proper conditions, quality gates truly block defects, and test results can be viewed/downloaded after the job finishes**.

This Knowledge lesson **“Setting up integration tests, quality gates, and CI reporting”** belongs to the **Comprehensive Practice** group of **Build Tool Gradle**. The lesson guides how to build an operable verification pipeline:

- Separate `src/test` from `src/integrationTest`, understanding the `test` and `integrationTest` tasks.
- Declare a `SourceSet`, dependency configurations, compile/runtime classpaths, and a `Test` task type.
- Attach `integrationTest` to the `check` lifecycle so CI does not miss it.
- Run JUnit Jupiter via JUnit Platform using temporary fixtures, avoiding fixed resources/ports/machines.
- Collect **JaCoCo data from both unit and integration tests**, generate HTML/XML reports, and gate on minimum coverage.
- Understand gate conditions and failure propagation: test failures, coverage failures, toolchain/dependency failures, report-upload failures.
- Configure **GitHub Actions** and **GitLab CI** to run the Gradle Wrapper, retain JUnit XML/HTML/JaCoCo reports, and avoid “false green” when tests fail.
- Run the **Java 17 + Gradle Wrapper 8.10.2** lab, with complete Groovy/Kotlin DSL, standalone `javac`/`java` program, verification commands, and reliable stdout.
- Extend to integration tests using real databases, containers, and services; manage fixture isolation, secrets, timeouts, performance, and flaky tests.

**Principle:** An integration test only has value as a quality gate when it is **actually invoked by the task graph**, fails with a non-zero exit code when wrong, has reproducible inputs/environments, and produces retrievable CI evidence. Putting a folder named `integrationTest` in the source tree **does not automatically make Gradle run it**.

## 1. Distinguishing Unit, Integration, and End-to-End Tests

| Type | Focus | Example | Isolation level |
| --- | --- | --- | --- |
| **Unit test** | Logic of a small unit | `CsvTotals.sum("10,20,30")` returns 60 | Little or no I/O |
| **Integration test** | Two or more components collaborating | Java entry point → read CSV → parser → write report → check file | File/database/HTTP/service fixture |
| **Contract test** | Producer–consumer contract | API schema, status code, event format | Can use stubs or real provider |
| **System/E2E test** | Full user/deployment flow | Deploy application and call real APIs | Full environment, usually slow |
| **Smoke test** | Minimal check that system still works | Start up and return one response | Short, but does not replace deep suites |

There is no absolute boundary based on directory name alone. An `integrationTest` that only mocks one method may still be a unit test in essence; a test in `src/test` opening a real database may be an integration test. **Define by behavior, dependencies, and intent**, then use separate source sets/tasks to operate them.

### Why split suites?

- Unit tests are usually fast and run frequently in local IDEs and pull requests.
- Integration tests can be slower or require fixtures such as filesystems, databases, or test containers.
- You can run `./gradlew test` quickly during development and `./gradlew integrationTest` for that suite alone.
- `./gradlew check` should aggregate mandatory project verifications, including integration tests when policy requires.
- CI has separate reports for each suite, making it easier to pinpoint failure sources instead of mixing everything into one log.

**`test` and `integrationTest` are two distinct tasks**. The Java plugin creates `test` automatically; a custom `integrationTest` must be declared and wired to the lifecycle explicitly if not using the JVM Test Suite DSL.

## 2. Quality Pipeline Architecture

```mermaid
flowchart TD
    A["Checkout source + trusted Gradle Wrapper"] --> B["Install Java 17 / resolve dependencies"]
    B --> U["test: Unit tests"]
    B --> I["integrationTest: End-to-end local file fixture"]
    U --> C["JaCoCo execution data test.exec"]
    I --> D["JaCoCo execution data integrationTest.exec"]
    C --> R["combinedCoverageReport HTML + XML"]
    D --> R
    C --> G["combinedCoverageVerification >= 80% LINE"]
    D --> G
    U --> Q["check lifecycle"]
    I --> Q
    R --> Q
    G --> Q
    Q --> P{"All required gates pass?"}
    P -->|Yes| OK["CI green, candidate eligible for next stage"]
    P -->|No| FAIL["CI red, artifact cannot be promoted"]
    U --> J["JUnit XML/HTML from test"]
    I --> K["JUnit XML/HTML from integrationTest"]
    J --> E["Upload CI reports (even after failure)"]
    K --> E
    R --> E
```

The diagram depicts **dependency relationships**, not a guarantee that the combined coverage task always runs after a test failure. When a test task is a dependency of the report task and fails, Gradle can skip downstream reports; **JUnit XML/HTML from the executed test task remains the primary evidence**. CI uploads must be configured to run even on failure and tolerate missing ungenerated reports.

### What quality gates must prove

- **Tests actually executed**: number of test cases > 0 in mandatory suites.
- **Tests passed**: failures/errors = 0 per the corresponding policy.
- **Sufficient coverage**: JaCoCo thresholds meet agreed requirements, without “ignoring violations”.
- **Verifiable results**: JUnit XML, HTML, and JaCoCo XML/HTML are uploaded when produced.
- **Reliable CI status**: failing run commands fail the job, with no `|| true` or `continue-on-error` hiding failures.
- **Controlled inputs**: Wrapper/JDK/dependency versions, fixture isolation, secret boundaries.
- **Artifact promotion** (if any) occurs only after all gates pass and uses the exact verified binary.

## 3. What the Gradle Java Plugin Does and Does Not Do

When applying `java`, `java-library`, or `application`, Gradle normally provides:

- `sourceSets.main` for production code/resources.
- `sourceSets.test` for tests.
- Configurations such as `testImplementation`, `testRuntimeOnly`.
- Tasks `compileJava`, `compileTestJava`, `test`, `check`, `build`.
- Convention JUnit XML/HTML reports under `build/test-results/test` and `build/reports/tests/test` when `test` executes.

However, Gradle **does not automatically scan any directory named `src/integrationTest/java` and run tests inside it**. You need:

1. A source set with classpaths.
2. Configurations supplying JUnit, test libraries, and production dependencies.
3. A `Test` task using that source set's `testClassesDirs` and `classpath`.
4. `useJUnitPlatform()` when using JUnit Jupiter.
5. `check.dependsOn(integrationTest)` if integration tests are a mandatory gate.

### Why `testClassesDirs` and `classpath` are indispensable

`testClassesDirs` tells Gradle **where to find compiled test class files**. `classpath` holds test classes, production classes, the JUnit engine/launcher, and other dependencies needed for execution.

If you only register:

```groovy
tasks.register('integrationTest', Test)
```

without configuring matching classes/classpath, the test task may report `NO-SOURCE` or run the wrong test suite. A green CI job where `integrationTest NO-SOURCE` occurred **does not mean integration tests ran**.

## 4. Source Set and Dependency Scopes

An `integrationTest` source set typically gives:

```text
src/main/java/                  production source
src/test/java/                  unit tests (test task)
src/integrationTest/java/       integration tests (integrationTest task)

build/classes/java/main/        production compiled classes
build/classes/java/test/        unit compiled classes
build/classes/java/integrationTest/  integration compiled classes
```

Gradle also creates configurations named after the source set:

- `integrationTestImplementation` — libraries needed to compile/run integration tests.
- `integrationTestCompileOnly` — compile time only.
- `integrationTestRuntimeOnly` — runtime only.
- `integrationTestCompileClasspath`/`integrationTestRuntimeClasspath` — resolvable configurations.

Integration tests commonly use production classes and dependencies, so the source set must see `sourceSets.main.output`. For testing libraries like JUnit, `integrationTestImplementation` can extend `testImplementation`, and runtime-only can extend `testRuntimeOnly`.

Do not blindly have every suite inherit all test dependencies if requirements differ; specifically for this lab **both unit and integration use JUnit Jupiter**, so inheritance is chosen to avoid duplicate declarations.

### `shouldRunAfter` vs `dependsOn`

- `integrationTest.shouldRunAfter(test)`: if **both tasks are in the graph**, prefer running unit tests before integration tests; **does not pull `test` into the graph automatically**.
- `check.dependsOn(integrationTest)`: when running `check`, `integrationTest` is required in the graph.
- `integrationTest.dependsOn(test)`: forces `test` to run even when invoking `integrationTest` alone; not always desired.
- `--continue`: after one task fails, Gradle attempts remaining independent tasks, though **tasks depending on the failed task may still be skipped**.

Using `shouldRunAfter` usually makes sense to prevent a slow integration suite from running before the unit suite. **Never use an ordering rule as a substitute for a gate dependency.**

## 5. Practical Lab: Small CSV App, Integration Test with Real Filesystem

We use a Java 17 app requiring no database, Docker, or external network so everyone can run it identically on laptops and CI.

Production chain:

1. `CsvTotals` parses a CSV string of integers.
2. `FileReport` reads input CSV from a file, invokes `CsvTotals`, and writes UTF-8 output.
3. `Main` accepts two paths and prints `REPORT_OK` upon completion.
4. Unit tests verify parser logic and invalid inputs.
5. Integration tests create a temporary directory with JUnit `@TempDir`, invoke the **real entry point**, and read the output file, verifying both success and failure paths.
6. JaCoCo aggregates coverage from both `Test` tasks and requires LINE `COVEREDRATIO` of at least **0.80**.
7. CI uploads JUnit XML/HTML and JaCoCo reports when available.

This is a **real integration test touching the filesystem and multiple classes**, even without launching a subprocess or container. For apps with HTTP/DB, file fixtures can be swapped for similarly managed service fixtures.

### 5.1. File structure

```text
gradle-quality-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/java/demo/ci/
│   │   ├── CsvTotals.java
│   │   ├── FileReport.java
│   │   └── Main.java
│   ├── test/java/demo/ci/
│   │   └── CsvTotalsTest.java
│   └── integrationTest/java/demo/ci/
│       └── FileReportIntegrationTest.java
├── .github/workflows/gradle-quality.yml    # GitHub CI variant
└── .gitlab-ci.yml                           # GitLab CI variant
```

The two CI files are **two options for two platforms**: there is no need to keep both GitHub and GitLab configs if the project is hosted on only one. `gradle-wrapper.jar` is the official binary generated by Gradle's wrapper task — **do not create an empty file**.

### 5.2. `settings.gradle`

```groovy
rootProject.name = 'gradle-quality-lab'
```

A single-project build keeps focus on source sets, gates, and reports. For multi-project builds, a later section shows how to aggregate.

### 5.3. `gradle.properties`

```properties
org.gradle.caching=true
org.gradle.parallel=false
```

This is an **illustrative policy for the lab**, not a requirement for every repo to disable parallel builds. `org.gradle.caching` speeds up cacheable task outputs; it **does not decide QA pass/fail** and is not where CI artifacts are stored. Test tasks can become `UP-TO-DATE` if inputs/outputs and history are valid; to test clean scenarios, run `clean` in CI.

### 5.4. `build.gradle` — Complete Groovy DSL

```groovy
plugins {
    id 'application'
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
    options.release = 17
}

application {
    mainClass = 'demo.ci.Main'
}

jacoco {
    toolVersion = '0.8.12'
}

// Separate integration tests from src/test.
sourceSets {
    integrationTest {
        java.srcDir file('src/integrationTest/java')
        resources.srcDir file('src/integrationTest/resources')
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

// Integration tests need both app deps and the JUnit dependencies used in unit tests.
configurations {
    integrationTestImplementation.extendsFrom implementation, testImplementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly, testRuntimeOnly
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

// All Test tasks use JUnit Platform and generate reports.
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    reports {
        junitXml.required = true
        html.required = true
    }
    testLogging {
        events 'failed', 'skipped'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Run integration tests using a temporary filesystem'
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    shouldRunAfter tasks.named('test')
}

// Each Test task has its own JaCoCo .exec file.
// Collect via configureEach instead of calling
// executionData(TaskCollection) directly inside tasks.register.
def testTasks = tasks.withType(Test)
def coverageFiles = files()
testTasks.configureEach {
    def jacocoExt = extensions.getByType(JacocoTaskExtension)
    coverageFiles.from(provider { jacocoExt.destinationFile })
}

tasks.register('combinedCoverageReport', JacocoReport) {
    group = 'verification'
    description = 'HTML/XML JaCoCo report from unit and integration suites'
    dependsOn testTasks
    executionData coverageFiles
    sourceSets sourceSets.main
    reports {
        xml.required = true
        html.required = true
    }
}

tasks.register('combinedCoverageVerification', JacocoCoverageVerification) {
    group = 'verification'
    description = 'Fail if combined LINE coverage is below 80 percent'
    dependsOn testTasks
    executionData coverageFiles
    sourceSets sourceSets.main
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

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
    dependsOn tasks.named('combinedCoverageReport')
    dependsOn tasks.named('combinedCoverageVerification')
}
```

**Key points of the file:**

- `application` brings in the Java plugin and `run` task; `jacoco` instruments Gradle `Test` tasks.
- `mavenCentral()` provides JUnit Jupiter, JUnit Platform Launcher, and JaCoCo; offline CI needs a repository mirror/cache per policy.
- `java.toolchain` and `options.release` pin Java 17 target.
- `sourceSets.integrationTest` creates its own compilation task and configurations.
- `integrationTestImplementation.extendsFrom implementation, testImplementation` exposes both production and unit-test dependencies to the suite; appropriate only if those dependencies are approved.
- `integrationTest` uses **compiled classes and `runtimeClasspath` of `integrationTest`**, rather than accidentally pointing to `sourceSets.test`.
- `shouldRunAfter` defines relative order when both suites are requested, without adding a false dependency.
- `check` enforces integration tests **and** coverage report/verification. The Gradle Java plugin already attaches `test` to `check`.
- `JacocoReport` only generates reports; `JacocoCoverageVerification` **fails when coverage falls short**. Do not replace the verification task with manually reading HTML files.
- `sourceSets sourceSets.main` limits coverage measurement to **production code**, excluding test classes.
- `testTasks.configureEach` collects executionData from both `test` and `integrationTest` per Gradle guidelines; do not hardcode only `test.exec`.
- The 80% threshold example is an **exercise policy**, not a Gradle default or universal standard for every product.

**Why not just use `jacocoTestReport`?** That task is created by the JaCoCo plugin for the built-in `test` suite; it does not automatically know custom `integrationTest` should be merged. Looking only at the default report shows coverage from unit tests while missing lines exercised solely by integration tests.

### 5.5. `src/main/java/demo/ci/CsvTotals.java`

```java
package demo.ci;

public final class CsvTotals {
    public long sum(String csv) {
        if (csv == null || csv.isBlank()) {
            throw new IllegalArgumentException("CSV must not be blank");
        }

        long total = 0;
        for (String part : csv.split(",")) {
            total = Math.addExact(total, Long.parseLong(part.trim()));
        }
        return total;
    }
}
```

Pure Java class, no I/O. `Math.addExact` throws `ArithmeticException` on overflow; `Long.parseLong` throws `NumberFormatException` on invalid values. Never silently return 0 on bad inputs.

### 5.6. `src/main/java/demo/ci/FileReport.java`

```java
package demo.ci;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileReport {
    private final CsvTotals totals = new CsvTotals();

    public void write(Path input, Path output) throws IOException {
        String csv = Files.readString(input, StandardCharsets.UTF_8);
        String report = "TOTAL=" + totals.sum(csv) + "\n";
        Files.writeString(output, report, StandardCharsets.UTF_8);
    }
}
```

This is the **filesystem and business logic integration** layer: reads UTF-8, invokes the parser, and writes the output file. It does not create parent directories, so callers/tests must provide an output path whose parent exists. That keeps behavior simple and predictable in the exercise.

### 5.7. `src/main/java/demo/ci/Main.java`

```java
package demo.ci;

import java.nio.file.Path;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Expected: input.csv output.txt"
            );
        }

        new FileReport().write(
            Path.of(args[0]),
            Path.of(args[1])
        );
        System.out.println("REPORT_OK");
    }
}
```

`Main` is the real entry point invoked by `./gradlew run --args=...` or `java`. It prints `REPORT_OK` **only after** succeeding. On invalid input, the exception causes the Java process to exit non-zero; CI must not swallow the failure with `|| true`.

### 5.8. Unit tests: `src/test/java/demo/ci/CsvTotalsTest.java`

```java
package demo.ci;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CsvTotalsTest {
    private final CsvTotals totals = new CsvTotals();

    @Test
    void sumsCsvValues() {
        assertEquals(60L, totals.sum("10, 20,30"));
    }

    @Test
    void rejectsBlankOrNull() {
        assertThrows(
            IllegalArgumentException.class,
            () -> totals.sum("")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> totals.sum(null)
        );
    }

    @Test
    void rejectsMalformedNumber() {
        assertThrows(
            NumberFormatException.class,
            () -> totals.sum("10,not-a-number")
        );
    }
}
```

JUnit 5 Jupiter provides `@Test`, `assertEquals`, and `assertThrows`. Unit tests focus on `CsvTotals`, create no files, and do not depend on CI environments. Tests do not hardcode a JaCoCo percentage: real coverage is computed by Gradle from class files and execution data.

### 5.9. Integration tests: `src/integrationTest/java/demo/ci/FileReportIntegrationTest.java`

```java
package demo.ci;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

class FileReportIntegrationTest {
    @TempDir
    Path folder;

    @Test
    void entryPointCreatesReport() throws Exception {
        Path input = folder.resolve("amounts.csv");
        Path output = folder.resolve("summary.txt");
        Files.writeString(input, "10,20,30", StandardCharsets.UTF_8);

        Main.main(new String[] {
            input.toString(),
            output.toString()
        });

        assertEquals(
            "TOTAL=60\n",
            Files.readString(output, StandardCharsets.UTF_8)
        );
    }

    @Test
    void inputFileMustExist() {
        Path input = folder.resolve("missing.csv");
        Path output = folder.resolve("summary.txt");

        assertThrows(
            NoSuchFileException.class,
            () -> new FileReport().write(input, output)
        );
        assertFalse(Files.exists(output));
    }

    @Test
    void badCsvDoesNotProduceReport() throws Exception {
        Path input = folder.resolve("amounts.csv");
        Path output = folder.resolve("summary.txt");
        Files.writeString(input, "10,broken", StandardCharsets.UTF_8);

        assertThrows(
            NumberFormatException.class,
            () -> new FileReport().write(input, output)
        );
        assertFalse(Files.exists(output));
    }

    @Test
    void cliRequiresBothFilePaths() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Main.main(new String[0])
        );
    }
}
```

**This is a genuine integration test**, not a renamed unit test: it invokes the Java entry point, uses a temporary directory managed by JUnit, processes real files, and verifies the output artifact. The test fails if `TOTAL=60\n` is not written. Error cases verify that a missing file or bad CSV **does not accidentally create a report**.

Tests run inside **separate** temp directories supplied by JUnit via `@TempDir`; they never write to the repo or a fixed `/tmp/shared-test-data`. This avoids collisions when multiple CI jobs run. In real apps, integration tests may swap file fixtures for databases/containers while still allocating independent resources.

## 6. Generating the Wrapper and Running the Lab

For a new project on a machine with a **verified Gradle installation**, generate the Wrapper:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`. Never create an empty Wrapper JAR; in CI, validate the Wrapper and `distributionSha256Sum` against the official checksum for the pinned version.

### 6.1. Linux/macOS

```bash
./gradlew --version

# Unit tests only.
./gradlew test --console=plain

# Integration tests only.
./gradlew integrationTest --console=plain

# All gates wired to check.
./gradlew clean check --console=plain

# Inspect report/gate after tests have run.
./gradlew combinedCoverageReport combinedCoverageVerification --console=plain
```

Expected **task names** seen in output depending on cache state:

```text
> Task :compileJava
> Task :compileTestJava
> Task :test
> Task :compileIntegrationTestJava
> Task :integrationTest
> Task :combinedCoverageReport
> Task :combinedCoverageVerification
> Task :check
```

This is an **illustrative list** of relevant tasks; Gradle may include `processResources`, `classes`, `compileIntegrationTestJava` with `UP-TO-DATE`/`FROM-CACHE`/`NO-SOURCE`, and report/verify ordering may vary. Never hardcode this excerpt as verbatim stdout from `gradlew`.

### 6.2. Windows PowerShell

```powershell
.\gradlew.bat --version
.\gradlew.bat test --console=plain
.\gradlew.bat integrationTest --console=plain
.\gradlew.bat clean check --console=plain
.\gradlew.bat combinedCoverageReport combinedCoverageVerification --console=plain
```

Same source, same quality gates and reports. Windows uses `gradlew.bat`; do not assume `./gradlew` works in PowerShell the same as in Bash. JDK 17 must have a matching compiler or toolchain provisioning.

### 6.3. Running the application with Gradle

Create a small input file at root:

Linux/macOS:

```bash
printf '10,20,30\n' > amounts.csv
./gradlew -q run --args="amounts.csv summary.txt"
cat summary.txt
```

Two lines **from program stdout and `cat` in sequence**:

```text
REPORT_OK
TOTAL=60
```

PowerShell:

```powershell
Set-Content -LiteralPath 'amounts.csv' -Value '10,20,30' -Encoding ASCII
.\gradlew.bat -q run --args="amounts.csv summary.txt"
Get-Content -LiteralPath summary.txt
```

Program/file contents are identical. `REPORT_OK` is the Java program's stdout; `TOTAL=60` is the content of `summary.txt` printed by `cat`/`Get-Content`. **Do not confuse test task logs with app stdout**: JUnit captures `Main.main` stdout during integration tests under Gradle configuration; by default it does not print verbatim in `test` output unless `showStandardStreams` is enabled.

### 6.4. Expected output file

```text
TOTAL=60
```

`summary.txt` is UTF-8, with an `\n` newline after `60` written by `FileReport`. `cat` does not add that; it only prints it. Even on Windows, `Files.writeString` writes an LF byte because the string explicitly uses `\n`; `Get-Content` reads and displays the line value.

### 6.5. Java 17 independent of Gradle/JUnit

You can compile **production Java** directly:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes \
    src/main/java/demo/ci/CsvTotals.java \
    src/main/java/demo/ci/FileReport.java \
    src/main/java/demo/ci/Main.java

printf '10,20,30\n' > manual-input.csv
java -cp manual-classes demo.ci.Main manual-input.csv manual-report.txt
cat manual-report.txt
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes src/main/java/demo/ci/CsvTotals.java src/main/java/demo/ci/FileReport.java src/main/java/demo/ci/Main.java
Set-Content -LiteralPath 'manual-input.csv' -Value '10,20,30' -Encoding ASCII
java -cp manual-classes demo.ci.Main manual-input.csv manual-report.txt
Get-Content -LiteralPath manual-report.txt
```

Stdout from Java followed by file content:

```text
REPORT_OK
TOTAL=60
```

**Limitation:** `javac`/`java` does not download JUnit, does not create Gradle `Test` tasks, and does not generate JUnit XML/HTML or JaCoCo coverage. It only proves production code runs; integration tests/quality gates/CI reports are the additional work of the Gradle pipeline.

## 7. Report Files Generated by Gradle

After `clean check` succeeds, by Gradle Java/Test/JaCoCo plugin conventions, you can expect:

```text
build/
├── test-results/
│   ├── test/
│   │   └── TEST-demo.ci.CsvTotalsTest.xml
│   └── integrationTest/
│       └── TEST-demo.ci.FileReportIntegrationTest.xml
├── reports/
│   ├── tests/
│   │   ├── test/index.html
│   │   └── integrationTest/index.html
│   └── jacoco/
│       └── combinedCoverageReport/
│           ├── html/index.html
│           └── combinedCoverageReport.xml
└── jacoco/
    ├── test.exec
    └── integrationTest.exec
```

**Paths are conventions that can change** if the project customizes `layout.buildDirectory` or report destinations. XML filenames can depend on Gradle report styling / test class naming. CI patterns should use wildcards rather than assuming one rigid filename.

### JUnit XML vs HTML

- **JUnit XML**: machine-readable; CI test report parsers display pass/fail/count/duration by suite/case.
- **Gradle HTML test report**: human-readable `index.html` showing class/test failures, stacktraces, and stdout/stderr per logging policy.
- **JaCoCo HTML**: coverage by package/class/source line/branch, useful for reviewers.
- **JaCoCo XML**: machine-readable for coverage dashboards/quality platforms, **not JUnit XML**.
- **JaCoCo `.exec`**: binary execution data for JaCoCo, not opened directly like HTML; can be retained internally in CI for analysis if policy needs it.

Do not mistakenly upload `build/jacoco/*.exec` as a “JUnit report”. And never assume an HTML report by itself acts as a pass/fail gate: Gradle must run `JacocoCoverageVerification`/test tasks to set exit status.

### Reports may not be generated if the build fails very early

- If Java source fails to compile, `test` does not run → no test XML.
- If dependency resolution fails, reports may also be absent.
- If tests run and assertions fail, Gradle usually still writes test XML/HTML recording the failures.
- If a `Test` task fails and `combinedCoverageReport` depends on it, the combined report may be skipped even if CI passes `--continue`.
- If the upload step uses `if: always()`, it still uploads whichever files exist; it **cannot conjure missing reports**.

CI must tolerate missing reports on early failures, yet **never mark the job green** when verification tasks failed.

## 8. Complete Kotlin DSL for the Same Project

If using Kotlin DSL, **replace** `settings.gradle` with `settings.gradle.kts` and `build.gradle` with `build.gradle.kts`; keep the five Java source files and `gradle.properties` unchanged. Do not keep both DSL scripts expecting Gradle to merge them.

### 8.1. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-quality-lab"
```

### 8.2. `build.gradle.kts`

```kotlin
import org.gradle.testing.jacoco.plugins.JacocoTaskExtension

plugins {
    application
    jacoco
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.ci.Main")
}

jacoco {
    toolVersion = "0.8.12"
}

val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName].extendsFrom(
    configurations.implementation.get(),
    configurations.testImplementation.get()
)
configurations[integrationTest.runtimeOnlyConfigurationName].extendsFrom(
    configurations.runtimeOnly.get(),
    configurations.testRuntimeOnly.get()
)

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
    testLogging {
        events("failed", "skipped")
    }
}

val integrationTestTask by tasks.registering(Test::class) {
    group = "verification"
    description = "Run integration tests using a temporary filesystem"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    shouldRunAfter(tasks.named("test"))
}

val testTasks = tasks.withType<Test>()
val coverageFiles = files()
testTasks.configureEach {
    val ext = extensions.getByType<JacocoTaskExtension>()
    coverageFiles.from(provider { ext.destinationFile })
}

val combinedCoverageReport by tasks.registering(JacocoReport::class) {
    group = "verification"
    description = "HTML/XML JaCoCo report from unit and integration suites"
    dependsOn(testTasks)
    executionData(coverageFiles)
    sourceSets(sourceSets.main.get())
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

val combinedCoverageVerification by tasks.registering(
    JacocoCoverageVerification::class
) {
    group = "verification"
    description = "Fail if combined LINE coverage is below 80 percent"
    dependsOn(testTasks)
    executionData(coverageFiles)
    sourceSets(sourceSets.main.get())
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
        integrationTestTask,
        combinedCoverageReport,
        combinedCoverageVerification
    )
}
```

**Kotlin DSL notes:**

- `sourceSets.creating` creates the `integrationTest` name accurately; configuration names are read from `implementationConfigurationName`/`runtimeOnlyConfigurationName` instead of guessing strings.
- Gradle Kotlin DSL uses accessors `configurations.implementation.get()` and `sourceSets.main.get()` provided by the Java plugin.
- `JacocoTaskExtension` is imported explicitly to fetch each Test task's agent `destinationFile`.
- `minimum = "0.80".toBigDecimal()` matches the Gradle DSL decimal property type.
- `by tasks.registering` preserves lazy task registration; do not call `tasks.getByName()` to realize eagerly.
- `sourceSets(sourceSets.main.get())` is the JaCoCo report/verification API, not a custom helper method.
- Keep the JUnit/JaCoCo versions, Java 17 source, and expected stdout identical to the Groovy build.

### 8.3. When to consider the JVM Test Suite plugin?

The Gradle Java plugin includes the **JVM Test Suite** mechanism. The `testing { suites { ... } }` DSL models multiple suites and can manage configurations/targets more cleanly, though Gradle documentation marks several JVM Test Suite APIs as **incubating** depending on version. For large migrations, verify version compatibility.

Illustrative **alternative example — do not run concurrently alongside the custom `integrationTest` sourceSet in the lab**:

```kotlin
testing {
    suites {
        val integrationTest by registering(JvmTestSuite::class) {
            useJUnitJupiter()
            dependencies {
                implementation(project())
            }
            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
```

The snippet above is an **alternative API approach** with version-dependent conventions; it does not fully replace the lab's JaCoCo report/gate setup. If adopting the suite plugin, adjust coverage aggregation accordingly. Never let a custom source set and a test suite share the name `integrationTest` from both mechanisms at once.

## 9. Why Must Coverage Combine Both Unit + Integration?

The JaCoCo plugin automatically attaches a Java agent to `Test` tasks when applied alongside the Java plugin. Each task creates its own execution data:

```text
build/jacoco/test.exec
build/jacoco/integrationTest.exec
```

`test.exec` may reflect only code executed by unit tests; lines reached exclusively through filesystem/file-report integration tests reside in `integrationTest.exec`. If the gate relies only on the default `jacocoTestCoverageVerification`, the measured ratio may miss the intended **combined** policy.

In the lab, we collect via `tasks.withType(Test).configureEach` and `coverageFiles`, then:

- `combinedCoverageReport` reads all existing execution data and creates XML/HTML.
- `combinedCoverageVerification` reads the same data and checks the 80% threshold.
- Both `dependsOn testTasks` ensure test suites run **before** reading execution files.
- `check` depends on both tests, the gate, and the report.

This is the pattern recommended by Gradle documentation for combining coverage across multiple Test tasks. **Never call `executionData(tasks.withType(Test))` directly inside `tasks.register { ... }`** on current Gradle versions with mutation guards; collect into a `FileCollection` outside and add via `configureEach` as in the main code.

### What does the JaCoCo threshold mean precisely?

`counter='LINE'` and `value='COVEREDRATIO'` with minimum `0.80` mean at least **80% of lines with instrumentable bytecode** in the production classes scope are marked covered by execution data. It:

- Does not mean 80% of unit tests pass (a failing test must block independently).
- Does not mean 80% branch coverage.
- Does not prove the code is bug-free.
- Does not measure external services, SQL migrations, or contract semantics if code is uninstrumented.
- Does not check security, CVEs, licensing, or API compatibility.

Real products may set per-package/class limits, branch coverage, changed-lines coverage, or coverage trend policies. **Never inflate the ratio by excluding hard-to-test code from `classDirectories` without approval**.

### Why can the lab reach the 80% threshold?

Unit tests exercise parser success/blank/null/malformed cases; integration tests run the entry point, successful file path, and multiple failure paths. Key statements across `CsvTotals`, `FileReport`, and `Main` are executed. The actual coverage percentage **must be read from the real report** rather than hardcoding a predicted % in the README; if environments/instrumentation differ, the gate decides.

## 10. A Real Quality Gate Must Not Mask Failures

A **proper** quality gate:

```bash
./gradlew clean check --console=plain
```

exits non-zero when:

- `CsvTotalsTest` or `FileReportIntegrationTest` has a failing assertion.
- The test process fails to launch (JDK, engine, JVM args).
- `combinedCoverageVerification` reports coverage below threshold.
- Compilation or dependency resolution fails.
- Plugin/Gradle environment cannot run.

**Anti-patterns:**

```bash
# Never use these commands as a CI quality gate.
./gradlew check || true
./gradlew check; exit 0
./gradlew test -x integrationTest
```

`-x integrationTest` excludes the task from the invocation; the other test task may run, yet it proves nothing about the integration suite. Never set `ignoreFailures=true` on a Test task to keep CI green unless a separate reliable gate inspects XML/failures and still exits non-zero on failure.

### `--continue` is not “ignore failures”

```bash
./gradlew clean check --continue --console=plain
```

`--continue` attempts remaining **independent** tasks when one task fails, yet Gradle still returns a failure exit code at the end. Report tasks **depending on the failed task** may be skipped. This is why CI report uploads must be configured to run even when the verification command fails, and handle missing reports gracefully.

If you want to **guarantee coverage reports** even when tests fail, design the reporting stage and dependency/finalizer graph carefully, possibly using separate execution policies; do not blindly assume `--continue` guarantees every combined JaCoCo report is produced.

## 11. GitHub Actions: Running `check` and Uploading Reports Even on Failure

Example workflow `.github/workflows/gradle-quality.yml`. Refer to current GitHub/Gradle docs: `actions/checkout@v7`, `actions/setup-java@v6`, `gradle/actions/setup-gradle@v6`, and `actions/upload-artifact@v7`. In production, pin actions to **reviewed full commit SHAs** and verify self-hosted runner compatibility/permissions when upgrading majors.

```yaml
name: Gradle quality gate

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Install JDK 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Setup Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Verify unit, integration and coverage gates
        run: ./gradlew --no-daemon clean check --continue --console=plain

      - name: Upload verification reports
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: gradle-quality-reports
          path: |
            build/test-results/test/**/*.xml
            build/test-results/integrationTest/**/*.xml
            build/reports/tests/test/**
            build/reports/tests/integrationTest/**
            build/reports/jacoco/combinedCoverageReport/**
          if-no-files-found: warn
          retention-days: 14
```

**Line-by-line explanation:**

1. `checkout` fetches committed source and Wrapper files.
2. `setup-java` installs JDK 17; Gradle Java toolchains enforce the compiler version.
3. `setup-gradle` optimizes Gradle User Home caching and validates the Wrapper; it **does not upload JUnit XML** in place of `upload-artifact`.
4. The verification command runs unit/integration/coverage gates because all dependencies are wired into `check`.
5. No `continue-on-error: true`; when the build fails, the job stays **red**.
6. `--continue` lets independent tasks run on failure; it never hides exit codes.
7. `if: always()` gives the upload step a chance to run even when the verification command failed.
8. `if-no-files-found: warn` prevents the upload step from failing just because compilation failed before any report existed; it **does not turn verification green**.
9. `retention-days: 14` is **CI artifact** retention, not Gradle cache retention or release retention.
10. Upload only selected paths, avoiding uploading all of `build/` with intermediates or sensitive data.
11. Artifact name `gradle-quality-reports` works for a **single uploader in one job**; with a matrix or multiple jobs, use unique names to prevent conflicts.
12. Protected branch rules should require the `verify` job to pass before merging/deploying.

### CI status and report upload are two independent dimensions

Even when `upload-artifact` succeeds, **the quality gate may have failed**, and CI must still block merging. Conversely, if the verification command passed yet the report upload service failed, you may want the job to fail per reporting SLA, especially if compliance requires evidence. `if-no-files-found: warn` is a lab choice for early build failures; production policies may require at least one report or fail explicitly.

### Do not double-cache Gradle User Home

When using `gradle/actions/setup-gradle`, do not simultaneously enable `actions/setup-java cache: gradle` or a broad `actions/cache` for `~/.gradle`. Multiple mechanisms saving/restoring the same data cause cache misses, credential leakage, and hard-to-debug behavior. Caching **does not replace** CI artifact storage.

## 12. GitLab CI: JUnit XML as Report, HTML/JaCoCo as Artifacts

Example `.gitlab-ci.yml` **alternative to the GitHub workflow**, using a JDK 17 image and the repository's Gradle Wrapper:

```yaml
image: eclipse-temurin:17-jdk

stages:
  - verify

verify_gradle:
  stage: verify

  script:
    - sh ./gradlew --no-daemon clean check --continue --console=plain

  artifacts:
    when: always
    expire_in: 14 days

    reports:
      junit:
        - build/test-results/test/TEST-*.xml
        - build/test-results/integrationTest/TEST-*.xml

    paths:
      - build/test-results/
      - build/reports/tests/
      - build/reports/jacoco/combinedCoverageReport/
```

**Significance:**

- `artifacts:reports:junit` tells GitLab where JUnit XMLs reside to display test results in pipeline/MR UIs where supported.
- `artifacts:paths` stores HTML and JaCoCo XML/HTML as downloadable files.
- `when: always` preserves evidence even if the verification script fails.
- `expire_in: 14 days` is an illustrative CI artifact policy, not a Gradle cache TTL.
- No `allow_failure: true`: test/coverage failures fail the job.
- `sh ./gradlew` does not require the executable bit on the wrapper script (though the Wrapper and Java/runtime must still be trusted).
- Never upload `~/.gradle`, credentials, or the whole source tree as test artifacts.

**Important limitation:** GitLab `reports:junit` requires valid XML and existing paths. If the build fails before `test`, no JUnit XML exists; the upload step may warn about missing files depending on runner/version. The quality gate still fails. Check actual CI instance retention/artifact size limits before production use.

### Caching on GitLab is separate

You can cache Gradle dependency artifacts per runner policy, though if setting `GRADLE_USER_HOME` inside the workspace, avoid restoring `init.d`/`gradle.properties` containing secrets. `cache:` mainly speeds up builds, whereas `artifacts:reports`/`artifacts:paths` preserve run evidence. Never treat a cache hit as proof that tests ran and reported.

## 13. Reading JUnit XML Reports in CI

JUnit XML usually includes:

- `testsuite`/`testsuites`: total tests, failures, errors, skipped, time.
- `testcase`: class/name/duration.
- `failure` or `error` with message/stack trace when a test fails.
- Optional `system-out`/`system-err` depending on test logging/report configuration.

Example **XML fragment illustrating format**, not actual XML generated by Gradle in a specific run:

```xml
<testsuite name="demo.ci.CsvTotalsTest"
           tests="3" failures="0" errors="0" skipped="0">
  <testcase classname="demo.ci.CsvTotalsTest"
            name="sumsCsvValues"/>
  <testcase classname="demo.ci.CsvTotalsTest"
            name="rejectsBlankOrNull"/>
  <testcase classname="demo.ci.CsvTotalsTest"
            name="rejectsMalformedNumber"/>
</testsuite>
```

CI must not parse JUnit XML with naive `grep "failure"` because XML has attributes, nested tags, and escaping. Use the platform's report parser or a proper XML parser.

### What details to inspect

When the integration suite fails, check:

- Exact test case name.
- `expected vs actual` assertion.
- Exception and stack trace.
- Redacted fixture path/source state.
- JDK/OS/Gradle versions and CI runner ID.
- Dependency/container logs (if any), only logs permitted to store.
- Test duration/flaky history.

Do not just screenshot the final line “BUILD FAILED”; detailed reports distinguish compile errors, test assertions, timeouts, and coverage violations.

## 14. A Gate Can Fail Even When All Tests Pass

Example:

- Unit tests: 3/3 PASS.
- Integration tests: 4/4 PASS.
- JaCoCo LINE coverage: 0.73.
- Policy threshold: 0.80.

`combinedCoverageVerification` fails, causing `check` to fail even though all assertions are green. This is **correct** behavior if policy mandates 80%.

Conversely, 95% coverage with one failing integration test must still block. Never treat high coverage as license to ship a known defect.

### Trying a gate failure in the lab

In `build.gradle` or `build.gradle.kts` **of the lab only**, raise the threshold from `0.80` to `1.00` and run:

```bash
./gradlew clean check --console=plain
```

It is not guaranteed to fail if coverage genuinely reaches 100%, though 100% is rarely reached in real projects. For a **guaranteed negative test**, temporarily change the assertion in `FileReportIntegrationTest` from `"TOTAL=60\n"` to `"TOTAL=999\n"`, run `integrationTest`, and observe the failed task/report. After the experiment, **restore the source**; never commit an intentionally failing assertion.

### A gate with zero tests executed

Green CI with `:integrationTest NO-SOURCE` can be false assurance. Inspect:

```bash
./gradlew integrationTest --info
./gradlew tasks --all
```

Check `src/integrationTest/java`, packages/classes, JUnit annotations, engine/launcher, and `testClassesDirs`. Requiring at least one actually discovered integration test should be an acceptance criterion, not merely task existence.

## 15. Safe Test Fixtures: Isolation and Resource Cleanup

The lab uses `@TempDir`; JUnit manages the temporary folder per test scope. This has fewer side effects and is far more reproducible than hardcoded paths.

For databases, HTTP, Redis, or Kafka, also ensure:

- **Resource isolation:** dedicated DB schema/container/topic/port or unique namespace per test run.
- **Lifecycle:** `@BeforeAll`/`@AfterAll` or reusable fixtures managing start/stop cleanly; leave no orphan processes after the build.
- **Readiness:** wait on health checks or readiness events; avoid guessing with `Thread.sleep(5000)`.
- **Timeouts:** cap connect/read/test execution durations so CI never hangs indefinitely.
- **Deterministic seeds:** fixed datasets and transaction scopes.
- **Cleanup:** roll back transactions, remove temp resources/volumes, close sockets/pools.
- **Network:** avoid calling production endpoints from PR tests; use proper test environments.
- **Secrets:** inject credentials only into trusted jobs; never write them into JUnit XML/logs/caches.
- **Parallelism:** distinguish `maxParallelForks` from JUnit parallel mode; avoid shared mutable state.
- **Clock/timezone/locale:** pin them or use an injectable `Clock`, preventing tests from passing only in one timezone.
- **External rate limits:** never hammer unapproved public SaaS endpoints from integration tests.

### Testcontainers is optional, not a lab requirement

Real systems can use **Testcontainers** to launch PostgreSQL/Kafka via Docker, though it requires Docker/a compatible container runtime, network/image provenance, and timeout policies. **Testcontainers is excluded from this basic lab** so it runs with just Java 17 + Gradle on CI without a Docker daemon. When adding it, consult Testcontainers/JUnit docs, pin image tags/digests, and check runner security permissions.

## 16. Flaky Tests: Never Cure with Infinite Retries

Flaky test: identical code and inputs sometimes pass and sometimes fail due to concurrency, timing, network, fixture races, or external systems. Proper policy:

1. Record **test case/stack trace/duration** in CI.
2. Reproduce with the same seed and isolated fixture.
3. Investigate shared ports, files, timezones, parallelism, and timeouts.
4. Fix the actual race, teardown, or readiness bug.
5. If bounded retries are needed, record retry counts and flag flakiness in reports.
6. Never silently turn a failed test into passed without evidence.
7. For severe flaky tests, quarantine with a deadline, owner, and explicit quality risk acceptance rather than skipping silently forever.

**Never use `ignoreFailures` or `|| true` to hide flaky tests.** A slow `integrationTest` suite may run nightly if policy allows, but PR branch protection must accurately reflect what was actually verified.

## 17. Test Caching, Up-to-Date, and JaCoCo Execution Data

Gradle task states:

| Status | Meaning | QA note |
| --- | --- | --- |
| `EXECUTED` | Test task actions executed | Runtime evidence exists for this invocation |
| `UP-TO-DATE` | Inputs/outputs history valid; no need to re-run | Does not mean “tests ran again just now” |
| `FROM-CACHE` | Task outputs restored from build cache if cacheable/configured | Not proof tests ran on this runner |
| `NO-SOURCE` | No valid test classes found | For a mandatory integration suite: investigate |
| `FAILED` | Execution/assertions/process failed | Must block the gate |
| `SKIPPED` | Logic/flags skipped the task/test | Distinguish valid skips from disabled gates |

`./gradlew clean check` deletes build outputs before running; however, with build cache enabled, tasks can still be `FROM-CACHE`. If policy requires **running tests on every PR** rather than reusing outputs, configure test caching/up-to-date settings and runner policies explicitly; use `--rerun-tasks --no-build-cache` when investigating. Do not enable those flags on every build unnecessarily, as doing so hurts incremental performance.

### Why not commit JaCoCo `.exec` to Git?

`.exec` is binary execution data tied to specific class files/instrumentation. It should be regenerated during a build with matching class bytecode; never commit it to source or mix `.exec` files across versions/classpaths expecting valid coverage percentages. CI can store it as a diagnostic artifact if needed, while XML/HTML reports are the standard consumption format.

## 18. Multi-Module CI: Reports and Task Paths

In a multi-project build:

```text
:
├── :core
├── :service
└── :web
```

Each module may have its own `test`/`integrationTest`. When invoking `./gradlew check` from root, ensure modules apply the appropriate convention plugin so their `check` tasks depend on integration tests and coverage gates.

Required checks:

- Does `:core:integrationTest` exist and run the right source set?
- Does `:service:integrationTest` use an isolated database fixture?
- Do report paths include module names to avoid upload collisions?
- Does coverage aggregation cover every module without omissions?
- Are test suite names/attributes consistent across subprojects?
- Does Gradle `--parallel` cause DB/port fixture collisions?
- Are upstream CI/matrix artifacts stored with distinct identities?

Gradle offers the **Test Report Aggregation plugin** and **JaCoCo Report Aggregation plugin** for multi-project builds; they interact with JVM Test Suite variants, and aggregating coverage by **suite name** does not automatically merge unit + integration suites into one combined report. Read the docs for your exact Gradle version and model before adopting them.

### Paths on multi-project builds

Do not upload only root `build/reports` if tests execute under `service/build` and `core/build`. CI should use scoped patterns:

```text
core/build/test-results/**/*
core/build/reports/tests/**/*
service/build/test-results/**/*
service/build/reports/tests/**/*
```

Do not put those patterns into a single-project lab where those directories do not exist; in real apps, match uploader patterns to module layout.

## 19. Quality Gates Beyond Tests and Coverage

“Quality gate” in production usually encompasses several additional gates:

| Gate | Example | Proven by |
| --- | --- | --- |
| Compile | Java 17 target/build error-free | `compileJava`, toolchain |
| Unit | Logic matches unit cases | `test`, JUnit XML |
| Integration | Components collaborate properly | `integrationTest`, JUnit XML/HTML |
| Coverage | Minimum LINE/BRANCH per policy | `JacocoCoverageVerification` |
| Static analysis | Checkstyle, SpotBugs, PMD | Plugin tasks/rules/reports |
| Dependency supply chain | CVEs/licenses/signatures/lockfiles | Security scanner and dependency verification |
| Formatting/lint | Style conventions | Formatter/linter CI task |
| API compatibility | Release public ABI not broken unintentionally | ABI tools + consumer tests |
| Performance | Approved P95/budget | Performance suite in stable environment |
| Secret scanning | No committed credentials | Secret scanner |
| Artifact integrity | Right binary and digest | SHA-256/signature/attestation |

**Do not add a `checkstyle` plugin just for show**: adding one requires proper rules config, version pinning, enforcement, and report paths. The lab deliberately uses only core Gradle/JUnit/JaCoCo so it runs end-to-end as-is.

### Do not use coverage as the sole security gate

High coverage does not prove the absence of SQL injection, unsafe deserialization, or secret leakage. Security checks and code review are independent verifications. CI quality gates should fail whenever any mandatory gate fails, without letting one metric compensate for another unless policy explicitly defines it.

## 20. Report Governance: Retention and Sensitive Information

- **JUnit XML** can contain assertion messages, exception stacktraces, class names, and sometimes stdout.
- **HTML test reports** can expose test inputs or internal paths.
- **JaCoCo HTML** reveals source lines/coverage, which may be proprietary information.
- **CI artifact retention** should be long enough for debugging/auditing yet short enough to limit exposure of sensitive data.
- Restrict who can download reports via repository/project permissions.
- Never upload user-level `gradle.properties`, keystores, tokens, credential dumps, or all of `~/.gradle`.
- When using remote build scans, enforce data collection/redaction/consent policies.
- Build logs and report artifacts may live in different stores; policies must cover both.
- For compliance needing long-term records, promote approved evidence into durable storage rather than relying on expiring CI artifacts.

**Speed caches differ from report artifacts.** `gradle/actions/setup-gradle` or GitLab `cache` restores dependencies/build outputs for speed; `upload-artifact`/`artifacts:reports` preserves run evidence. Do not confuse cache eviction with report retention policies.

## 21. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `integrationTest NO-SOURCE` | Missing `src/integrationTest/java` or wrong `testClassesDirs` | Inspect sourceSets/task classpath |
| Integration tests skipped on `check` | Forgot `check.dependsOn` | `./gradlew check --dry-run` and task graph |
| `ClassNotFoundException` JUnit engine | Runtime classpath missing launcher/Jupiter | Check `integrationTestRuntimeClasspath` |
| Integration tests fail to compile against production class | Missing `main.output` on compileClasspath | Check sourceSet configuration |
| JUnit annotations present yet 0 tests | Wrong `useJUnitPlatform()`/engine/scanning | `--info`, compiled test classes |
| `test` runs integration tests by mistake | Integration source placed under `src/test` | Separate directory/source set |
| JUnit XML present yet JaCoCo report missing | Report task didn't run or empty execution data | `combinedCoverageReport` deps/`.exec` |
| Coverage counts unit tests only | Using default `jacocoTestReport` only | Aggregate `test` + `integrationTest` executionData |
| `executionData(TaskCollection)` mutation error | Called wrongly inside `tasks.register` | Use `configureEach` to collect `.exec` |
| JaCoCo verify reports 0% | Test process not instrumented or wrong class dirs | Check `build/jacoco/*.exec`, `classDirs` |
| Tests pass yet `check` fails | Coverage threshold not met | JaCoCo verification output |
| Report upload skipped when tests fail | Missing `if: always()`/`when: always` | Fix CI step policy |
| False-green CI | `|| true`/`ignoreFailures`/`allow_failure` | Remove status-hiding constructs |
| Random test failures on CI | Shared files/ports, timing, timezone | `@TempDir`, readiness, isolation |
| CI lacks Java 17 | Wrong toolchain/bootstrap | Setup Java and Wrapper |
| Wrong report path | Customized `buildDirectory`/report output | Inspect task report destination |
| Reports expire before review | Retention too short | Set artifact retention per policy |
| Cache restore pulls secrets | User Home cached too broadly | Exclude global config/credentials |
| CI XML report parser fails | Wrong format/paths | Pass JUnit XML, not JaCoCo XML |
| Tests too slow | DB startup/download per test | Fixture lifecycle, reuse within trust boundary |
| Cannot connect to Docker on CI | Testcontainers runner lacks daemon | Provision approved container runtime or pick another fixture |

### Useful investigation commands

```bash
./gradlew tasks --all
./gradlew integrationTest --info
./gradlew check --dry-run
./gradlew dependencies --configuration integrationTestRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter \
  --configuration integrationTestRuntimeClasspath
```

`--dry-run` prints the task execution plan; it **does not prove tests ran and passed**. `dependencies`/`dependencyInsight` explain classpaths/versions; they do not replace JUnit reports.

## 22. Runbook for Handling a Failed Quality Gate

1. **Identify the failing task**: `compileIntegrationTestJava`, `test`, `integrationTest`, `combinedCoverageVerification`, or report upload.
2. **Preserve evidence**: JUnit XML/HTML, redacted CI logs, JaCoCo reports if generated.
3. **Reproduce narrowly**: `./gradlew integrationTest --tests 'demo.ci.FileReportIntegrationTest'` or specific test method name.
4. **Inspect fixture**: temp paths, leftover state, file permissions, locale/timezone, JDK.
5. **Inspect dependency/runtime classpath**: JUnit launcher and connector libraries if any.
6. **Inspect coverage**: did the report receive both `test.exec` and `integrationTest.exec`; are threshold/counter/value right?
7. **Never lower thresholds to bypass a bug** without change review; never add `ignoreFailures`.
8. **Verify CI status**: a failing Gradle command must fail the job even if report upload succeeds.
9. **Fix the root cause**, then re-run `clean check` and compare reports.
10. **Document gate changes**: if policy must change, document rationale, owner, and expected impact.

### Debugging a specific test

```bash
./gradlew integrationTest \
  --tests 'demo.ci.FileReportIntegrationTest.entryPointCreatesReport' \
  --console=plain --info
```

A filtered command runs only one test; coverage from that run **is not representative** of the whole suite. Never accept a subset threshold report as a project-wide release quality gate.

## 23. Operational Workflow for Teams and CI

A practical policy can enforce:

**Locally:**

- `./gradlew test` when changing small business logic.
- `./gradlew integrationTest` when changing I/O, adapters, persistence, or HTTP contracts.
- `./gradlew check` before pushing or requesting PR review.
- Never treat `UP-TO-DATE` or `NO-SOURCE` as proof that new tests executed.
- When suspecting stale state, use `clean` or targeted `--rerun-tasks` to verify.

**On pull requests:**

- Required CI job runs `clean check` or an equivalent reviewed verification set.
- Archive JUnit XML/HTML and coverage evidence.
- Execute integration tests with isolated fixtures, never hitting production endpoints.
- Never expose publishing secrets to untrusted fork PRs.
- Block merging whenever required jobs fail.
- If a suite is extremely slow, explicitly define which suites are required PR gates and which run nightly.

**On main/releases:**

- Consider running deeper integration/security suites across supported JDK/OS/DB versions.
- Retain reports/artifacts/provenance per retention policy.
- Promote only the exact binary that passed quality gates.
- Maintain rollback capability and consumer compatibility tests.
- Monitor flaky tests, duration trends, coverage trends, and CI artifact health.

## 24. Practice Acceptance Verification

Before marking the lab complete, confirm:

- [ ] `./gradlew --version` reports Wrapper 8.10.2 and a compatible Java environment.
- [ ] `./gradlew test` runs **3** methods of `CsvTotalsTest` via JUnit Platform, not `NO-SOURCE`.
- [ ] `./gradlew integrationTest` runs **4** methods of `FileReportIntegrationTest`.
- [ ] `./gradlew clean check` runs both suites and `combinedCoverageVerification`.
- [ ] JaCoCo report includes `CsvTotals`, `FileReport`, and `Main`, not only test classes.
- [ ] JaCoCo XML/HTML exist on disk after a successful run.
- [ ] Minimum LINE `COVEREDRATIO` threshold of `0.80` is enforced.
- [ ] `build/test-results/test` and `build/test-results/integrationTest` contain JUnit XMLs.
- [ ] `build/reports/tests/test/index.html` and `integrationTest/index.html` open properly.
- [ ] Standalone Java app prints `REPORT_OK` and output file contains `TOTAL=60`.
- [ ] An intentional failing assertion causes `integrationTest` and `check` to fail.
- [ ] CI report upload is invoked on failure for existing artifacts.
- [ ] No `|| true`, `allow_failure: true`, or `ignoreFailures=true` masks outcomes.
- [ ] CI artifact paths/retention are appropriate and expose no secrets.
- [ ] Java 17/toolchain/Wrapper/dependency versions are pinned per policy.

## 25. Self-Check Exercises with Answers

**Q1.** How do `test` and `integrationTest` differ?

**Answer:** `test` is provided out of the box by the Java plugin and uses `src/test`; `integrationTest` in the lab is a custom `Test` task reading its own `src/integrationTest` source set.

**Q2.** Does creating `src/integrationTest/java` make Gradle run those tests automatically?

**Answer:** No. You need a `SourceSet`, classpaths, a `Test` task, and lifecycle wiring.

**Q3.** What are the two minimum properties on a custom `Test` task to find and run tests?

**Answer:** `testClassesDirs` and `classpath`.

**Q4.** Does `shouldRunAfter(test)` pull `test` into the graph when only `integrationTest` is invoked?

**Answer:** No. It only expresses ordering preference when both tasks are scheduled.

**Q5.** What does `check.dependsOn(integrationTest)` do?

**Answer:** It requires integration tests to participate in the `check` lifecycle whenever `check` is requested.

**Q6.** Which Java version does the lab use?

**Answer:** Java 17, Gradle Wrapper 8.10.2.

**Q7.** Does the lab require Docker or an external database?

**Answer:** No. It uses JUnit `@TempDir`, the filesystem, and real Java classes.

**Q8.** What does `CsvTotals.sum("10,20,30")` return?

**Answer:** `60L`.

**Q9.** What is the program stdout after a file is processed successfully?

**Answer:**

```text
REPORT_OK
```

**Q10.** What is the content of `summary.txt`?

**Answer:** `TOTAL=60` with a trailing LF byte.

**Q11.** What does `@TempDir` provide?

**Answer:** JUnit manages an isolated temporary directory per fixture, reducing shared-path collisions and assisting cleanup.

**Q12.** How many `@Test` methods are in the lab's unit tests?

**Answer:** 3 methods: success, blank/null, and malformed number.

**Q13.** How many `@Test` methods are in the integration tests?

**Answer:** 4 methods: full entry point success, missing file, malformed content, and invalid CLI args.

**Q14.** What does JUnit `assertThrows` do?

**Answer:** Passes if the executable throws the expected exception type; fails if nothing is thrown or a different type is thrown.

**Q15.** Why is the default `jacocoTestReport` insufficient for this lesson?

**Answer:** It is tied to the built-in `test` suite and does not collect execution data from custom `integrationTest`.

**Q16.** Why are `coverageFiles` and `testTasks.configureEach` needed?

**Answer:** To gather JaCoCo destination files across all `Test` tasks without invalidly calling `executionData(TaskCollection)` inside lazy task registration.

**Q17.** What does `LINE COVEREDRATIO=0.80` mean?

**Answer:** Production code lines marked covered by JaCoCo must reach at least 80% within the reporting scope.

**Q18.** Does 100% coverage prove there are no bugs?

**Answer:** No. Coverage signals code execution, not complete behavior or security verification.

**Q19.** If a test fails while coverage is good, does the quality gate pass?

**Answer:** No. Test failure is an independent blocking gate.

**Q20.** If coverage fails while tests pass, does `check` pass?

**Answer:** No, if the verification task is a dependency of `check`.

**Q21.** Does `--continue` make Gradle exit 0 when a test fails?

**Answer:** No. It runs remaining viable tasks, yet the final build still fails.

**Q22.** Does `--continue` guarantee `combinedCoverageReport` is produced when a `Test` task fails?

**Answer:** No. Downstream tasks depending on a failed task may still be skipped.

**Q23.** Which files does GitHub Actions upload so CI displays test evidence?

**Answer:** JUnit XML under `build/test-results/test` and `build/test-results/integrationTest`, plus corresponding HTML/JaCoCo reports.

**Q24.** Does `if: always()` in GitHub Actions turn a failed job green?

**Answer:** No. It only tells the upload step to attempt running after failure, without clearing verification errors.

**Q25.** Which file type does GitLab `artifacts:reports:junit` accept?

**Answer:** JUnit XML, not JaCoCo HTML or binary `.exec`.

**Q26.** Why shouldn't `ignoreFailures=true` be used on a required test gate?

**Answer:** It can mark failed tests as a successful task, creating a false-green CI pipeline.

**Q27.** Is `integrationTest NO-SOURCE` a pass?

**Answer:** Not sufficient evidence; mandatory suites must actually discover and run tests.

**Q28.** When tests fail before the combined report runs, what can CI still preserve?

**Answer:** JUnit XML/HTML generated by the executed `Test` task; the combined JaCoCo report may be absent.

**Q29.** How do JaCoCo XML and JUnit XML differ?

**Answer:** JaCoCo XML represents coverage metrics; JUnit XML represents suites/cases/pass/fail/time.

**Q30.** What is the one-sentence rule for an integration test gate on CI?

**Answer:** **Separate the suite cleanly, wire it into `check`, fail genuinely on errors, and always retain retrievable pipeline evidence.**

## 26. Official Reference Sources

- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task, source sets, integration test classpaths, ordering, JUnit reports.
- [Gradle — The JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): `testing.suites`, integration suite modeling, and incubating APIs.
- [Gradle — The JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): `test.exec`, reporting/verification, aggregation across test suites with `configureEach`.
- [Gradle — The Test Report Aggregation Plugin](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html): multi-project test aggregation and suites.
- [Gradle — JaCoCo Report Aggregation Plugin](https://docs.gradle.org/current/userguide/jacoco_report_aggregation_plugin.html): multi-project coverage by suite.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `test`/`check`/`build` lifecycle tasks, configurations.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 compiler/launcher, Gradle JVM vs toolchain.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning Gradle 8.10.2 and Wrapper integrity.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--continue`, `--tests`, `--info`, `--dry-run`, cache flags.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter, `@TempDir`, lifecycle, assertions.
- [JaCoCo — Documentation](https://www.jacoco.org/jacoco/trunk/doc/): counters, coverage reports, agent behavior.
- [GitHub — Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): Gradle setup action, Wrapper validation, and cache.
- [GitHub — setup-java](https://github.com/actions/setup-java): Java 17 provisioning and action caching.
- [GitHub — upload-artifact](https://github.com/actions/upload-artifact): `if-no-files-found`, `retention-days`, and immutable artifacts.
- [GitLab — CI/CD Unit Test Reports](https://docs.gitlab.com/ci/testing/unit_test_reports/): `artifacts:reports:junit` and UI/report behavior.
- [GitLab — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): `artifacts:when`, `artifacts:paths`, and `expire_in`.

**Conclusion:** Setting up integration tests with Gradle requires **`SourceSet` + dependencies + `Test` task + `check` dependency**. JUnit `@TempDir` keeps fixtures reproducible, JaCoCo combined reporting/verification must collect data from both unit and integration tasks, and **the coverage gate must genuinely fail below threshold**. On CI, run `clean check` without masking exit codes, upload JUnit XML/HTML and coverage reports using **`always`** when files exist, without promising ungenerated reports will magically appear. For every PR/release, retain evidence of test counts, pass/fail, coverage, toolchain, and artifact identity per policy rather than just looking at “BUILD SUCCESSFUL”.