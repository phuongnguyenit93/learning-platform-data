# Running Intentional Matrices of Operating Systems, JDKs, or Gradle Versions

**Group:** CI/CD Integration — Gradle Build Tool.

## 1. Why Is a CI Matrix Needed Instead of Only Running `./gradlew build`?

A Java project may pass cleanly on Ubuntu with JDK 21, yet fail when run on Windows, macOS, JDK 17, or another Gradle version advertised as supported. For example:

- `./gradlew` works in Bash, yet fails if a Windows job uses native PowerShell and needs `.\gradlew.bat`.
- A task reads `README.md` while the repository actually has `Readme.md`, so Windows hides the bug while Linux fails due to filesystem case sensitivity.
- A JAR is compiled with JDK 21 even though the README claims Java 17 compatibility.
- Tests are pinned to run on a Java 17 toolchain; changing `JAVA_HOME` in CI to Java 21 does not mean tests ran on Java 21.
- A Gradle convention plugin uses an API introduced in Gradle 9 while the team still promises the build works on Gradle 8.
- A task hard-codes `/tmp`, calls `grep`/`sed`, or joins classpaths with `:`, failing in a native Windows shell.
- A Java version being tested is unsupported by the Gradle distribution to **run Gradle itself**, failing CI before project compilation even starts.
- A matrix spawns many jobs that all just invoke `help` or a `test` task returning `NO-SOURCE`; green builds do not prove compatibility.
- Arbitrary `continue-on-error: true` masks failures on platforms the product genuinely claims to support.
- Letting every matrix job call `publish` causes race conditions, duplicate artifact coordinates, and leaked secrets.

**A CI matrix is a targeted suite of experiments**, not simply multiplying every choice of OS × JDK × Gradle. Each cell must answer a specific compatibility question and run real tests to verify it.

This lesson builds a **Java 17 library with Gradle Kotlin DSL**, JUnit tests confirming the actual JVM of the `Test` task, and a GitHub Actions workflow running intentional combinations. Advanced sections cover GitLab CI/Jenkins, Gradle TestKit, caching, reporting, security, and CI gates.

### Learning Outcomes

You will know how to:

1. Select `os`, `jdk`, `gradle`, `vendor`, and `architecture` axes according to the compatibility contract.
2. Distinguish **the JVM running Gradle**, **the JDK used to compile**, and **the JVM running tests**.
3. Run a baseline via Gradle Wrapper and test another Gradle version without mutating the Wrapper.
4. Use the Gradle Java compatibility matrix to avoid invalid runtime pairs.
5. Construct a `matrix.include` of combinations with clear justifications.
6. Use GitHub Actions `setup-java`, `setup-gradle`, `checkout`, and `upload-artifact`.
7. Execute real `check`/JUnit suites, not merely check for green status or `BUILD SUCCESSFUL`.
8. Apply `fail-fast`, `max-parallel`, and `cache-read-only` with proper semantics.
9. Read logs to distinguish OS, compiler, Test JVM, Gradle API, and repository errors.
10. Design fast PR checks, full pre-release runs, and periodic canary checks.

## 2. Intentional Matrix: Pick Targeted Cases, Don't Blindly Multiply Axes

Suppose a team states:

- The library compiles to Java 17-compatible bytecode.
- Users run the code on JDK 17/21; Java 25 is a future-compatibility case checked proactively.
- CI runs on Ubuntu, Windows, and macOS.
- The build uses Gradle Wrapper 9.1.0; build logic must still be verified on Gradle 8.14.3.

A naive Cartesian matrix:

```text
OS:       Ubuntu, Windows, macOS              = 3
JVM:      17, 21, 25                          = 3
Gradle:   8.14.3, 9.1.0                       = 2
Total:    3 × 3 × 2                           = 18 jobs
```

This creates **Gradle 8.14.3 + JVM 25** pairs outside Gradle's official compatibility; it also duplicates many OS/JDK checks when the code has no reason to depend on those combinations.

A more sensible selection:

| Case | Runner OS | JVM Running Gradle/Tests | Gradle CLI | Purpose |
| --- | --- | --- | --- | --- |
| `linux-wrapper-jdk17` | Ubuntu 24.04 | JDK 17 | Wrapper 9.1.0 | Java 17 baseline |
| `linux-wrapper-jdk21` | Ubuntu 24.04 | JDK 21 | Wrapper 9.1.0 | Newer runtime |
| `windows-wrapper-jdk21` | Windows 2025 | JDK 21 | Wrapper 9.1.0 | Windows paths/shell/filesystem |
| `macos-wrapper-jdk21` | macOS 15 | JDK 21 | Wrapper 9.1.0 | macOS/ARM64 smoke check |
| `linux-gradle814-jdk17` | Ubuntu 24.04 | JDK 17 | Gradle 8.14.3 | Older Gradle API compatibility |
| `linux-gradle814-jdk21` | Ubuntu 24.04 | JDK 21 | Gradle 8.14.3 | Old Gradle + supported newer JDK |
| `linux-gradle91-jdk25` | Ubuntu 24.04 | JDK 25 | Gradle 9.1.0 | Java 25 runtime canary |

These are **7 fixed cases** rather than 18 cases. The Gradle/JDK versions and runner labels are **example selections**, not a claim that they are always the latest releases. Review the support matrix and your repo's dependency/plugin versions before adopting them.

Gradle documentation confirms Java 21 is supported for running Gradle starting in **8.5**, and Java 25 starting in **9.1.0**. Therefore 8.14.3 + 17/21 and 9.1.0 + 17/21/25 are meaningful pairs to test; never put Gradle 8.14.3 + JDK 25 in a required job and treat its failure as a project bug.

**The key principle of intentionality:** each cell must answer **"what am I testing here?"** in one sentence. If you cannot write that sentence, consider dropping the cell or moving it to a nightly experiment.

## 3. Distinguish Three Types of Java Versions in Gradle

| Component | What Determines It? | What Does It Test? |
| --- | --- | --- |
| **JVM running Gradle Daemon** | `JAVA_HOME`/`PATH`, daemon criteria, Gradle runtime settings | Whether Gradle/plugins/build scripts run on this JVM |
| **Java compiler toolchain** | `java.toolchain.languageVersion` or task compiler | Bytecode/source compilation target |
| **JVM running JUnit tests** | `Test.javaLauncher` or task defaults | Whether apps/libraries actually work on that runtime |

A CI job printing:

```bash
java -version
./gradlew --version
```

only verifies the launcher/Gradle process environment. **It does not prove the JUnit `Test` task ran on the JVM requested by the matrix.**

For a Java library supporting Java 17+, the proper model is:

```text
JDK 17 compiler
       |
       v
classes target Java 17
       |
       +-- Test JVM 17
       +-- Test JVM 21
       +-- Test JVM 25
```

To achieve this, the Gradle build needs to:

- Use `java.toolchain` Java 17 for compilation.
- Select `Test.javaLauncher` based on a CI property `-PtestJdk=...`.
- Have the corresponding JDK installations actually present on the runner.
- Include a test assertion checking `Runtime.version().feature()`, preventing a "fake matrix".

A single build can compile Java 17 on JDK 17 and run tests on JDK 21. You do not need to compile the same Java source three times with JDK 17/21/25 if the goal is simply testing one bytecode target across three JVMs.

### 3.1. When Should You Matrix the Compiler JDK?

If your project develops an annotation processor, Gradle plugin, Kotlin compiler integration, code generator, or depends on `javac` behavior, testing compiler versions can matter. Create a separate `compileJdk` axis, specify the target bytecode, and test those specific tools. Do not confuse adding a compiler axis with adding a runtime axis.

### 3.2. Verification Commands

Linux/macOS:

```bash
java -version
./gradlew --version
./gradlew -q javaToolchains
```

Windows PowerShell:

```powershell
java -version
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

- `java -version`: Java executable version on `PATH`.
- `gradlew --version`: Gradle distribution and launcher/Daemon JVM info per Gradle release.
- `javaToolchains`: JDKs detected by Gradle.
- JUnit `Runtime.version().feature()`: the JVM on which **test code actually executes**.

Never assume all four report the same answer when toolchains are configured.

## 4. Gradle Wrapper Is Baseline; Explicit Gradle Versions Are Separate Cases

The Wrapper is Gradle's recommended way to control version in a repository. Key files:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

A `gradle-wrapper.properties` with a `distributionUrl` like:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.1.0-bin.zip
```

is **only an illustrative line**; the Wrapper file can contain other keys and must be generated/maintained properly by Gradle. Never create `gradle-wrapper.jar` as a text file.

For a new project without a Wrapper, temporarily install Gradle and run:

```bash
gradle wrapper --gradle-version 9.1.0 --distribution-type bin
```

Commit the Wrapper scripts/JAR/properties. If the project already has a Wrapper, use the `wrapper` task to upgrade versions per the official workflow, reviewing Gradle release notes, Wrapper JAR integrity, and source-control diffs.

### 4.1. A Very Common CI Mistake

```yaml
- uses: gradle/actions/setup-gradle@v6
  with:
    gradle-version: '8.14.3'

- run: ./gradlew check
```

**Misses the target if the Wrapper still pins 9.1.0**: even though the action provisioned 8.14.3, invoking `./gradlew` still selects the **Wrapper version**. That is why the sample workflow will:

- For `matrix.gradle == 'wrapper'`: invoke `./gradlew`.
- For explicit `'8.14.3'` or `'9.1.0'`: invoke the `gradle` CLI placed on `PATH` by `setup-gradle`.

And always **print `--version` of the exact executable used to run tests**. A job labeled `gradle8` that actually runs Gradle 9 is **false coverage**.

### 4.2. Never Mutate the Wrapper Inside Matrix Legs

Do not run `./gradlew wrapper --gradle-version=...` inside matrix jobs just to switch distribution versions. Doing so alters source files, makes logs/test state hard to reproduce, and no longer represents the original commit. For compatibility matrices, provision an explicit Gradle distribution and run the `gradle` CLI.

### 4.3. Wrapper Security

`gradle/actions/setup-gradle` validates the Wrapper JAR automatically per official docs. When not using this action, use `gradle/actions/wrapper-validation`. If using `distributionSha256Sum`, obtain the **real checksum** of the exact Gradle distribution from official sources; never enter an arbitrary SHA string.

## 5. Java 17 Demo Project: Source Code and Real Tests

Structure:

```text
gradle-matrix-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/example/math/Calculator.java
├── src/test/java/example/math/CalculatorTest.java
└── .github/workflows/gradle-matrix.yml
```

**Goal:** compile as a Java 17-compatible library and execute JUnit tests using the JDK selected in the matrix. The baseline requires a valid Gradle Wrapper, JDK 17, and Maven Central or a corporate mirror to fetch JUnit; this is not a completely offline example.

### 5.1. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-matrix-lab"
```

### 5.2. Complete `build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

group = "example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val testJdk = providers.gradleProperty("testJdk")
    .map(String::toInt)
    .orElse(17)

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    val selected = testJdk.get()

    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(selected))
    })

    systemProperty("expectedTestJdk", selected)

    testLogging {
        events("passed", "failed", "skipped")
    }
}
```

**Explanation:**

1. `java-library` creates Java source sets, compile/test tasks, `check`, and other Java lifecycle tasks.
2. `mavenCentral` resolves test dependencies; in enterprises, swap for an allowed mirror without hard-coding credentials.
3. JUnit BOM `5.11.4` pins a JUnit family version to keep Jupiter/launcher aligned; this is an **example** version, not a "latest" claim.
4. `java.toolchain.languageVersion=17` mandates the JDK 17 compiler toolchain even when the Gradle Daemon runs on Java 21/25.
5. `-PtestJdk=21` is a Gradle project property read via `providers.gradleProperty`; absent, it defaults to 17.
6. `Test.javaLauncher` selects the runtime Test JVM per `testJdk`, rather than relying solely on `JAVA_HOME`.
7. `systemProperty("expectedTestJdk", selected)` passes the expected value to the forked test JVM so the assertion verifies the actual runtime.
8. `configureEach` keeps `Test` task configuration lazy.
9. Calling `testJdk.get()` inside `Test` task configuration when realized is intentional; for projects with complex build logic combinations, you can model the `Provider` more deeply.
10. If the JDK 17 compiler or requested JDK 21/25 Test launcher is unavailable, Gradle reports no matching toolchain; the job has not verified application compatibility yet.
11. Running only `compileJava` without `test`/`check` means the JVM runtime check has not happened.

### 5.3. Java Source `Calculator.java`

File `src/main/java/example/math/Calculator.java`:

```java
package example.math;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int a, int b) {
        return Math.addExact(a, b);
    }
}
```

`Math.addExact` is standard Java API with explicit overflow behavior. Do not use a Java 21-only feature when targeting compilation for Java 17.

### 5.4. Java Test `CalculatorTest.java`

File `src/test/java/example/math/CalculatorTest.java`:

```java
package example.math;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class CalculatorTest {

    @Test
    void addsTwoValues() {
        assertEquals(7, Calculator.sum(3, 4));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> Calculator.sum(Integer.MAX_VALUE, 1)
        );
    }

    @Test
    void usesSelectedRuntimeJdk() {
        int expected = Integer.parseInt(
            System.getProperty("expectedTestJdk")
        );
        int actual = Runtime.version().feature();

        assertEquals(
            expected,
            actual,
            "JUnit tests should run on requested Java version"
        );
    }
}
```

**Three tests check different things:**

- `addsTwoValues` verifies simple business behavior.
- `rejectsOverflow` verifies a library edge case.
- `usesSelectedRuntimeJdk` verifies the **test environment itself**, protecting the matrix from "changing `JAVA_HOME` while `Test.javaLauncher` still ran Java 17".

If `expectedTestJdk=21` while tests actually run on Java 17, the assertion must fail instead of turning the job falsely green.

**Do not rely solely on `JAVA_HOME` inside tests as proof**: the Gradle `Test` task can use a different Java launcher than the Gradle process.

### 5.5. Running Manually Before Adding CI

Linux/macOS:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew --no-daemon clean check -PtestJdk=17
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat --no-daemon clean check -PtestJdk=17
```

When JUnit dependencies and JDK 17 are available, all three tests PASS. Gradle writes XML under `build/test-results/test/` and HTML at `build/reports/tests/test/index.html`. These are **example expectations**, not results claimed to have already executed on CI.

If JDK 21 is detected by Gradle:

```bash
./gradlew --no-daemon clean check -PtestJdk=21
```

The Java compiler stays 17 while tests run on 21. When requesting `-PtestJdk=25` with only JDK 17 installed, Gradle fails due to the missing test launcher unless toolchain auto-provisioning is properly configured.

## 6. Complete GitHub Actions Workflow for the 7-Case Matrix

Create `.github/workflows/gradle-matrix.yml`:

```yaml
name: Gradle compatibility matrix

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  compatibility:
    name: ${{ matrix.case }}
    runs-on: ${{ matrix.os }}
    timeout-minutes: 30

    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        include:
          - case: linux-wrapper-jdk17
            os: ubuntu-24.04
            jdk: '17'
            gradle: 'wrapper'
            cacheWriter: true

          - case: linux-wrapper-jdk21
            os: ubuntu-24.04
            jdk: '21'
            gradle: 'wrapper'
            cacheWriter: false

          - case: windows-wrapper-jdk21
            os: windows-2025
            jdk: '21'
            gradle: 'wrapper'
            cacheWriter: false

          - case: macos-wrapper-jdk21
            os: macos-15
            jdk: '21'
            gradle: 'wrapper'
            cacheWriter: false

          - case: linux-gradle814-jdk17
            os: ubuntu-24.04
            jdk: '17'
            gradle: '8.14.3'
            cacheWriter: false

          - case: linux-gradle814-jdk21
            os: ubuntu-24.04
            jdk: '21'
            gradle: '8.14.3'
            cacheWriter: false

          - case: linux-gradle91-jdk25
            os: ubuntu-24.04
            jdk: '25'
            gradle: '9.1.0'
            cacheWriter: false

    steps:
      - name: Checkout source
        uses: actions/checkout@v7

      - name: Install compiler and test JDKs
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: |
            17
            ${{ matrix.jdk }}

      - name: Setup Gradle, validate Wrapper
        uses: gradle/actions/setup-gradle@v6
        with:
          gradle-version: ${{ matrix.gradle }}
          cache-read-only: ${{ github.ref != 'refs/heads/main' || !matrix.cacheWriter }}

      - name: Verify actual versions
        shell: bash
        env:
          GRADLE_SELECTION: ${{ matrix.gradle }}
        run: |
          java -version
          if [ "$GRADLE_SELECTION" = "wrapper" ]; then
            ./gradlew --version
            ./gradlew -q javaToolchains
          else
            gradle --version
            gradle -q javaToolchains
          fi

      - name: Compile Java 17 and execute JUnit tests
        shell: bash
        env:
          GRADLE_SELECTION: ${{ matrix.gradle }}
          TEST_JDK: ${{ matrix.jdk }}
        run: |
          if [ "$GRADLE_SELECTION" = "wrapper" ]; then
            ./gradlew --no-daemon --stacktrace --console=plain \
              clean check -PtestJdk="$TEST_JDK"
          else
            gradle --no-daemon --stacktrace --console=plain \
              clean check -PtestJdk="$TEST_JDK"
          fi

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-${{ matrix.case }}
          path: |
            build/test-results/test/*.xml
            build/reports/tests/test/**
          if-no-files-found: warn
          retention-days: 7
```

**Conditions for the workflow to run:** source/Wrapper must exist as in section 5, JUnit dependencies must be reachable, GitHub-hosted runner labels must be available, and Git Bash on the Windows runner must work. On self-hosted Windows runners without Bash, separate PowerShell steps as shown in section 8.1.

Major action versions here reflect current GitHub/Gradle examples at the time of writing; in production check changelogs, and organizations may pin action commit SHAs. `actions/upload-artifact@v4` is an explicitly chosen major version; do not have multiple jobs upload to the same artifact name.

### 6.1. `matrix.include` Creates Exactly Seven Jobs

Each record specifies `case`, `os`, `jdk`, `gradle`, and `cacheWriter`. Having no outer `os: [...]`/`jdk: [...]` prevents CI from unintentionally generating an extra Cartesian product. Inspect the GitHub Actions run page to verify **7 matrix legs**.

### 6.2. `fail-fast: false` Does Not Turn Errors into PASS

When one leg fails, GitHub still lets the remaining legs finish so you get full signals. There is no `continue-on-error: true` in the baseline workflow; therefore a failing leg is a real failure and must count in required checks.

If an experimental job on an Early Access JDK is needed, define an `experimental` column for every record and set `continue-on-error: ${{ matrix.experimental }}` **at the job level**, never carelessly inside `strategy`. Never make the entire matrix non-blocking just for one canary.

### 6.3. `max-parallel: 4` Limits Concurrency

With seven jobs, at most four run simultaneously within the matrix scope. It controls runner quota/cost/network load, **not** the number of test cases. Pick the limit based on organization capacity rather than assuming "4 is fastest".

### 6.4. Why Install `17` and `matrix.jdk` Together?

`setup-java@v6` accepts multiple JDK versions via multiline input; the last installed version usually becomes the default on `PATH`. Consequently:

- JDK 17 is always available so the Java 17 compiler toolchain is never missing.
- JDK 21 or 25 is present when the `Test` launcher requests it.
- Default CLI Java in each matrix leg matches the `jdk` variable unless overridden by Gradle JVM settings.
- `-PtestJdk="$TEST_JDK"` selects the exact runtime Test JVM.
- Listing JDK 17 twice when `matrix.jdk == '17'` is handled by `setup-java`. When optimizing or customizing further, split `setup-java` JDK 17 and conditional matrix JVM installation.

**Do not rely on `java -version` to confirm JUnit used the requested Java:** the `usesSelectedRuntimeJdk` test serves as the second check.

### 6.5. Why Two Gradle Executables?

`gradle/actions/setup-gradle` accepts `gradle-version: 'wrapper'` or explicit versions. When an explicit version is given, the action places the `gradle` CLI on `PATH`. The Wrapper always follows the repo's `distributionUrl`.

```bash
# Wrapper baseline:
./gradlew --version
./gradlew check

# Explicit Gradle 8.14.3 after setup-gradle provisioning:
gradle --version
gradle check
```

Never call `./gradlew` in every job and assume the Gradle version axis was tested. The sample script checks `GRADLE_SELECTION` and invokes the appropriate executable.

### 6.6. Why Use `clean check`?

`check` runs verification tasks, which in the demo include the three JUnit tests. `clean` establishes a baseline independent of local outputs from prior invocations. GitHub-hosted runners typically start with fresh workspaces so `clean` may be redundant, yet it keeps compatibility tests explicit.

Never use `-x test` to "speed up" the matrix: doing so stops the JDK runtime axis from being tested at all. To also test the packaged JAR, run `build` or `jar` alongside `check`; in this demo the focus is compatibility tests.

### 6.7. Test Artifacts Per Case

`if: always()` attempts to upload reports even when `check` fails. Artifact name `junit-${{ matrix.case }}` prevents collisions across legs. If an error occurs during Java/Gradle setup before reports are produced, `if-no-files-found: warn` emits a warning; the job log still holds the primary diagnostics.

For multi-project Gradle builds, adjust patterns to `**/build/test-results/**/TEST-*.xml` and `**/build/reports/tests/**` as needed. Avoid uploading the entire `build` directory in PR workflows, as it may contain temporary files or secrets.

### 6.8. Caching in a Matrix

`cache-read-only` on `setup-gradle` is enabled for all cases except one primary writer on `main`. This minimizes cache write contention across legs and keeps PR/fork jobs read-only.

Do not simultaneously enable `actions/setup-java cache: gradle` in a workflow where `gradle/actions/setup-gradle` already manages Gradle User Home caching; two cache controllers can cause unpredictable behavior. Gradle's Build Cache and GitHub Actions cache are also distinct mechanisms.

## 7. Why `include` Beats Automatically Multiplying Every Axis

Counterexample:

```yaml
strategy:
  matrix:
    os: [ubuntu-24.04, windows-2025, macos-15]
    jdk: ['17', '21', '25']
    gradle: ['8.14.3', '9.1.0']
```

Creates 18 jobs, including unsupported Gradle 8.14.3 / JDK 25. You could add `exclude`:

```yaml
strategy:
  matrix:
    os: [ubuntu-24.04, windows-2025, macos-15]
    jdk: ['17', '21', '25']
    gradle: ['8.14.3', '9.1.0']
    exclude:
      - jdk: '25'
        gradle: '8.14.3'
```

Yet it still creates more jobs than needed if you only want Gradle 8 tested on Linux. With **curated cases** and a small target set, listing each case completely via `include` is easier to review.

### 7.1. `exclude` Differs from `continue-on-error`

- `exclude`: drops a combination, **never runs that job**.
- `continue-on-error`: **runs the job**, yet a job failure may not fail the overall workflow.
- `fail-fast: false`: one failing job does not auto-cancel the other matrix jobs.
- `max-parallel`: caps concurrently running jobs.
- `timeout-minutes`: prevents hung jobs from consuming resources indefinitely.

Never use `exclude` to hide a supported combination that is currently failing while continuing to advertise support for it.

### 7.2. Use Version Pins Instead of Arbitrary `latest`

`setup-java` supports `java-version: latest`; `setup-gradle` supports aliases like `current`, `release-candidate`, or `nightly`. Those aliases are handy for canaries, yet drift over time. For required checks, pin explicit majors/versions so failures reflect source changes rather than an unpinned tool auto-updating.

To catch upcoming breaking changes in a Gradle release candidate, create a **separate nightly experimental job** with an owner, reporting, and baseline-upgrade criteria.

## 8. Running Tests on Windows/macOS with Correct Semantics

### 8.1. Windows Shell

The sample workflow uses `shell: bash` across all runners, including Windows. GitHub-hosted Windows runners include Git Bash so `./gradlew` usually works. On self-hosted Windows runners without Bash, switch to native PowerShell:

```yaml
- name: Test with Wrapper on Windows
  if: runner.os == 'Windows'
  shell: pwsh
  run: |
    .\gradlew.bat --version
    .\gradlew.bat --no-daemon --console=plain check -PtestJdk=21

- name: Test with Wrapper on Unix
  if: runner.os != 'Windows'
  shell: bash
  run: |
    ./gradlew --version
    ./gradlew --no-daemon --console=plain check -PtestJdk=21
```

**This illustrates a Wrapper-only workflow** and does not handle the explicit Gradle version branch. When adapting for the full matrix, replace the hard-coded Java 21 with the matrix value, and for explicit Gradle versions invoke the `gradle` CLI instead of the Wrapper on both OSes.

CLI commands differ:

- Bash/Linux/macOS: `./gradlew check`.
- Windows PowerShell: `.\gradlew.bat check`.
- Windows `cmd.exe`: `gradlew.bat check`.
- Windows Git Bash: `./gradlew check` when the Wrapper script is available.

### 8.2. File Paths, Case Sensitivity, and Line Endings

Gradle Kotlin DSL and Java APIs help reduce OS-specific path bugs:

```kotlin
val inputFile = layout.projectDirectory.file("src/main/resources/config.txt")
val outputFile = layout.buildDirectory.file("generated/report.txt")
```

Instead of hard-coding:

```kotlin
val outputFile = "/tmp/report.txt" // invalid assumption on Windows
```

Use `java.nio.file.Path`/`Files` in Java code and Gradle `RegularFileProperty`/`DirectoryProperty` in tasks. Avoid arbitrarily concatenating path segments with `"/"` or `"\\"`; filesystem rules and case sensitivity differ.

Scenarios to test:

- `README.md` vs `readme.md` case sensitivity on Linux.
- CRLF vs LF in text assertions.
- Java source/tests using `StandardCharsets.UTF_8` instead of the default charset.
- Timestamp- and timezone-dependent tests should inject `Clock` rather than reading system current time directly.
- Locale: use `Locale.ROOT` for reproducible transformations.
- Shell commands: `grep`/`sed`/`rm` do not exist natively in PowerShell.
- Java `-cp` uses `:` on Unix and `;` on Windows; let Gradle `JavaExec`/`Test` build classpaths.

### 8.3. macOS ARM64 Is Not macOS Intel

The runner label `macos-15` currently usually refers to macOS ARM64; `macos-15-intel` is for Intel if needed. For pure Java, a single macOS smoke test may suffice. For JNI/native components or native images, OS **and architecture** are both required axes; never claim both arm64 and x64 support without testing both.

Because runners may change in the future, always consult the [GitHub-hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) when reviewing workflows.

## 9. Practical Verification Suite: Avoiding "Falsely Green" Matrices

A passing job must satisfy at minimum:

1. Runner OS matches the intended case.
2. `java -version` prints the expected JVM.
3. Gradle distribution matches the Wrapper/explicit case.
4. JDK 17 compile toolchain was detected by Gradle.
5. Test JVM matches `-PtestJdk`, proven by assertion.
6. `test` actually ran three methods, not `NO-SOURCE`/`SKIPPED`.
7. XML/HTML reports were generated upon `Test` task completion.
8. Neither `-x test` nor `continue-on-error` hid failures.
9. Artifacts carry case-specific names.
10. Nothing is published/deployed without a release gate.

Expected oracle table:

| Case | Compiler | Gradle Runtime/Test JVM | Gradle Distribution | Expected |
| --- | --- | --- | --- | --- |
| Linux Wrapper 17 | 17 | 17 | Wrapper 9.1.0 | JUnit 3/3 |
| Linux Wrapper 21 | 17 | 21 | Wrapper 9.1.0 | JUnit 3/3 |
| Windows Wrapper 21 | 17 | 21 | Wrapper 9.1.0 | JUnit 3/3 |
| macOS Wrapper 21 | 17 | 21 | Wrapper 9.1.0 | JUnit 3/3 |
| Linux Gradle 8 17 | 17 | 17 | 8.14.3 | JUnit 3/3 |
| Linux Gradle 8 21 | 17 | 21 | 8.14.3 | JUnit 3/3 |
| Linux Gradle 9 25 | 17 | 25 | 9.1.0 | JUnit 3/3 |

**These are expected outcomes, not a log of an executed workflow.** If Java setup, Gradle distribution download, repositories, or third-party plugins fail, investigate. Never claim "all platform support verified" from YAML code review alone.

### 9.1. A Job Reporting `BUILD SUCCESSFUL` Can Still Be Insufficient

Case where a Java project lacks test files:

```text
> Task :test NO-SOURCE
BUILD SUCCESSFUL
```

If you want to verify JDK runtime compatibility, such a job tested nothing. That is why the demo includes three JUnit tests and the Test JVM assertion.

Similarly, `compileJava` passing proves compilation, not Java 21 application runtime compatibility. `help` passing proves Gradle loads basic settings, not plugin code/tasks/test behavior.

### 9.2. When Packaging Is Part of the Contract

`check` does not necessarily produce `jar`. When verifying the binary distribution is needed, run:

```bash
./gradlew --no-daemon build -PtestJdk=17
jar tf build/libs/gradle-matrix-lab-1.0.0.jar
```

This tests packaging separately when the Java library build script creates a default JAR from project name/version. If the project customizes artifact ID/archive naming, use the exact resulting artifact path. Never assume a JAR exists just because tests succeeded.

### 9.3. Java Class File Compatibility

Java 17 class file major version is normally **61**. You can check with `javap -verbose` on a compiled class:

```bash
javap -verbose build/classes/java/main/example/math/Calculator.class
```

Look for `major version: 61` in the output. This supports verifying the bytecode target, **does not replace runtime testing**, and does not guarantee public APIs did not accidentally use runtime-specific dependencies.

## 10. Running a Gradle Version Matrix Properly

### 10.1. Why Do Both Gradle 8 and Gradle 9 Matter?

For shared Gradle build logic or plugins, the Gradle version is part of the contract. A plugin might:

- Use an API introduced only in Gradle 9.
- Call a deprecated API removed in Gradle 9.
- Hit differences in Kotlin DSL/embedded Kotlin behavior.
- Face stricter task validation in newer versions.
- Encounter changed configuration cache restrictions.
- Experience version-dependent dependency resolution/module metadata semantics.
- Target JVM bytecode too new for the JVM Gradle 8 can run on.

Thus running actual Gradle 8.14.3 and 9.1.0 catches build-tooling bugs even when application Java source is unchanged.

### 10.2. Gradle Plugins Should Be Tested via Consumer Builds

Simply running `./gradlew test` inside plugin source does not reliably verify the plugin applies cleanly on Gradle 8/9. Use Gradle TestKit with a consumer fixture:

```java
GradleRunner runner = GradleRunner.create()
    .withProjectDir(testProjectDir)
    .withPluginClasspath()
    .withGradleVersion("8.14.3")
    .withArguments("help", "--stacktrace");

BuildResult result = runner.build();
```

This is a **snippet**, requiring imports, a fixture directory, plugin-under-test classpath, and assertions. `withGradleVersion(...)` picks the Gradle distribution for the nested build; it **does not change the OS** and does not automatically switch the Java runtime. TestKit complements a CI matrix rather than replacing OS-specific cases.

### 10.3. Not Every Java App Needs Gradle 8 Compatibility

If users only consume your published JAR and do not build from source themselves, testing Gradle 8 may serve only build engineers. If you publish a plugin or Gradle starter template built directly by consumers, the Gradle version is a clearer contract. Select cases based on real users, not job count.

## 11. Using `fail-fast`, `continue-on-error`, and Required Checks by Policy

### 11.1. `fail-fast: false`

Allows remaining matrix jobs to complete when one fails, providing enough evidence to see whether the failure is OS-specific or global. It does not mean failures are acceptable.

### 11.2. `continue-on-error` Only for Experiments

You can include a canary:

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - case: stable
        jdk: '21'
        experimental: false
      - case: future-jdk
        jdk: '27'
        experimental: true

continue-on-error: ${{ matrix.experimental }}
```

This is a **policy illustration**, omitting `runs-on`, `setup-java`, or a JDK 27-compatible Gradle version; do not copy it as a standalone workflow. Key point: `continue-on-error` is **at the job level**, and `experimental` is a boolean on every record.

For JDK 27, you need a Gradle release supporting Java 27 (per the compatibility matrix) and a matching runner/JDK distribution. Never add an unsupported canary and call it a future compatibility test.

### 11.3. Required Check Names and Branch Protection

If branch protection requires an older matrix job name, renaming `matrix.case` or changing the legs can cause GitHub check statuses to stop matching. After modifying a matrix, review required checks. You can design an **aggregate gate job** with a stable name that depends on the matrix jobs and fails if required matrix results fail; use proper `needs`/`if: always()` and assertions, never printing a hard-coded "green" message.

### 11.4. Do Not Publish from Every Matrix Leg

```text
PR
 |
 +----> selected compatibility jobs
 |           |
 |           +----> reports and required checks
 |
 +----> protected release gate
             |
             +----> one controlled publish/signing job
```

Do not call `publish`/`deploy` inside each OS/JDK matrix job. Multiple jobs can collide on Maven coordinates or expose publishing credentials to untrusted PR sources. If native artifacts must be built per OS/architecture, each leg produces a unique artifact and promotion/publishing is centralized in a dedicated job.

## 12. Caching, Secrets, and Supply-Chain Security

### 12.1. Gradle Caching

`gradle/actions/setup-gradle@v6` supports `cache-read-only`, and the workflow designates one primary writer on `main`. Non-primary legs and PRs only read caches, reducing cache update contention.

**Distinguish:**

- GitHub Actions cache: stores Gradle User Home/downloads per action.
- Gradle build cache: reuses task outputs when tasks are cacheable and input fingerprints match.
- Gradle configuration cache: reuses configured task graphs, potentially holding sensitive configuration data.
- Gradle Wrapper distribution: Gradle executable version pinned in the repo.
- JDK toolcache: JDK installations on runners.

Do not lump them all into "one cache". If a custom task omits an input, cached outputs can be wrong on another OS/JDK; the bug lies in task input modeling, not something to "fix" by removing compatibility checks.

### 12.2. Do Not Run Two Gradle Cache Controllers Simultaneously

`actions/setup-java` also has `cache: gradle`, yet the workflow already uses `setup-gradle`; therefore do not enable Gradle caching in `setup-java`. Two controllers restoring/saving Gradle User Home can conflict or complicate debugging.

### 12.3. Security for PRs

- Use `permissions: contents: read` when only checking out and testing.
- Never pass Maven publishing tokens, GPG/signing keys, or cloud secrets into PR jobs.
- Avoid `pull_request_target` + checking out fork code and running Gradle with secrets.
- Never print Gradle debug logs containing credentials into public artifacts.
- Never disable Wrapper validation to "get past" a checksum mismatch.
- Pin actions by commit SHA if security policy requires; major tags in documentation aid readability but can move.
- If using remote build cache or configuration cache with an encryption key, follow Gradle documentation/security policy.
- Upload only necessary test reports; never upload all of `~/.gradle` or sensitive config files.
- For proxies/private Maven repositories, use scoped credentials from secrets in trusted workflows rather than committing them in `build.gradle.kts`.

### 12.4. Build Reproducibility

Pin:

1. Gradle Wrapper `distributionUrl` and optional official SHA-256.
2. Explicit Gradle matrix versions.
3. Java vendor + major/patch policy.
4. Runner image labels and architecture.
5. Test dependencies/JUnit BOM/plugins.
6. Repo revision/commit; never use arbitrary branch `HEAD` for included builds.
7. Maven repositories/mirrors and dependency verification when required by the organization.
8. Actions versions/SHAs.
9. Test properties/timezone/locale when they affect correctness.

This does not mean locking everything forever; update via PR review and run compatibility tests before shifting the baseline.

## 13. Diagnosing Failures with a Consistent Procedure

### 13.1. Gradle Startup Failure

Example:

```text
Unsupported class file major version
Gradle requires a JVM version ...
```

Check:

- `java -version` and `gradle --version`.
- Gradle Java runtime compatibility, **not** just Java toolchain compatibility.
- Whether a plugin has bytecode newer than the Daemon JVM.
- Whether build scripts/plugins require a newer Gradle.
- Whether you ran the intended `gradle` or accidentally ran the Wrapper.
- Whether logs show the expected executable path/version.

If the combination is unsupported, fix the matrix: pick a Gradle version supporting that JVM or pick a supported JVM. Never add `continue-on-error` to pretend the product supports it.

### 13.2. Missing Toolchain Error

```text
No matching toolchains found
No locally installed toolchains match requested specification
```

Inspect `./gradlew -q javaToolchains`, `setup-java` multiline installation, `java.toolchain=17`, and `-PtestJdk`. If the project compiles on 17 and tests on 25, the runner must have both JDK 17 and JDK 25 or valid provisioning configured.

### 13.3. Wrong Test JDK Error

If `usesSelectedRuntimeJdk` fails:

- Check `expectedTestJdk` passed via `Test.systemProperty`.
- Check whether another plugin overrides `Test.javaLauncher`.
- Check whether `-PtestJdk` is actually passed from the CI matrix.
- Check whether the test process and Gradle Daemon use the same JVM or different ones.
- Inspect which JDK installation Gradle selected.

Never weaken the assertion to `>= 17` just to pass; doing so destroys the value of the runtime matrix.

### 13.4. Windows/macOS Errors

- PowerShell fails on `./gradlew`: switch shell or use `.\gradlew.bat`.
- `Permission denied` on Linux/macOS: check Git executable bit on `gradlew` and line endings.
- Case-mismatched filenames: check exact source and Gradle paths.
- Wrong classpath separator: let Gradle/`JavaExec` manage classpaths.
- CRLF/LF causing assertion failures: compare against spec or normalize intentionally.
- JNI/native dependency missing ARM64 artifact: check architecture axis and vendor releases.
- Different default timezone/locale: pin or inject clock/locale in tests.
- Path length/file locks on Windows: inspect temp directories and process handles.

### 13.5. Gradle 8-Only Failures

- Did Gradle plugin/build logic use a Gradle 9-only API?
- Does Gradle 8 support the running JDK?
- Is Kotlin DSL syntax compatible?
- Does a third-party plugin require minimum Gradle 9?
- Did task validation/caching APIs change?
- Do dependencies require a newer Java runtime?
- Use a TestKit consumer fixture with Gradle 8.14.3 for a concrete regression test.

### 13.6. Missing JUnit Reports

If Gradle fails while downloading a JDK/distribution, missing reports are expected. If Gradle runs `test NO-SOURCE`, check `src/test/java/example/math/CalculatorTest.java` and the JUnit engine. If `test SKIPPED`, check `onlyIf`/`enabled`/`-x test`. If tests ran yet `upload-artifact` finds nothing, inspect path globs and working directory.

## 14. Summary Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Java 25 + Gradle 8 fails before compilation | Unsupported Gradle/JVM runtime combination | Drop combo; use Gradle 9.1+ for Java 25 |
| Gradle 8 job still reports 9.1 | Called `./gradlew` despite explicit Gradle 8 setup | Use `gradle` CLI and log version |
| CI reports Test JVM 17 in JDK 21 case | Hard-coded toolchain/test launcher 17 | Configure `Test.javaLauncher` from matrix |
| `Test` task `NO-SOURCE` | Missing JUnit files/source set | Add tests and verify execution |
| Windows wrapper fails | Shell/Wrapper file syntax | Git Bash or `.\gradlew.bat` |
| Linux file missing, Windows passes | Case-sensitive path mismatch | Fix exact filename casing |
| macOS Apple Silicon fails | Missing native arm64 binary | Add architecture coverage/native artifact |
| Compiler targets Java 21 | Compiler toolchain not pinned to 17 | `java.toolchain=17`, verify class major 61 |
| Gradle plugin fails only on Gradle 8 | Newer API/third-party plugin | TestKit regression, adjust min version |
| Gradle JAR builds, tests fail on Java 25 | Runtime behavior/third-party incompatibility | Minimal repro and dependency audit |
| CI green yet release JAR broken | Checked tests only, packaging differs | Test `build`/`jar` and bytecode target |
| Matrix jobs cancel one another | `fail-fast`/workflow concurrency | Review strategy policy |
| Artifact upload collision | Same name across multiple matrix legs | Unique `junit-${{ matrix.case }}` |
| Report not found | Job failed before `Test` or wrong path | Read stage logs, globs, and working dir |
| PR missing required check | Job name/filter changed | Review branch protection |
| Every PR job writes cache | Missing writer/read-only separation | `cache-read-only` per trust/branch |
| CI fails with Maven repo 403 | Credentials/proxy/mirror | Fix repository access; never disable tests |
| Performance varies widely across OSes | Different runner hardware/caches/FS | Never use matrix times as absolute benchmarks |
| Mac/Windows untested yet README claims support | Broken coverage contract | Add OS case or fix claim |
| All jobs pass yet app untested | Ran only `help`/`compileJava` | Run `check`/tests with assertions |
| Published artifact fails in consumer | Tested local project only, not publication metadata | Independent consumer integration test |

## 15. Verifying Real Coverage Before Claiming "Supported"

After a GitHub Actions run:

1. Count all cases you intended to run.
2. Verify each job had the right runner label/architecture.
3. Inspect `java -version` and the Gradle executable `--version`.
4. Verify compiler 17 availability and test launcher target.
5. Check that `test` was not `NO-SOURCE`/`SKIPPED`.
6. Inspect JUnit XML test counts/failures, not just green status.
7. Verify `expectedTestJdk` assertion PASSED in every case.
8. For Gradle 8, confirm `gradle --version` actually reported 8.14.3.
9. For Windows, review shell/path behavior and tests.
10. For macOS ARM, never claim Intel coverage.
11. For build logic/plugins, add TestKit consumer verification.
12. For releases, run a packaged artifact consumer test if required by contract.
13. Never call a canary passing when it has `continue-on-error` and tests actually failed.
14. Explicitly document untested OS/JDK/Gradle combinations.

An accurate summary statement:

> "Java 17 bytecode build and three JUnit tests passed on Ubuntu/JDK 17, Ubuntu/JDK 21, Windows/JDK 21, and macOS/JDK 21 with the pinned Wrapper version; Gradle 8.14.3 compatibility passed on Ubuntu/JDK 17 and 21; Java 25 runtime tests passed on Gradle 9.1.0/Ubuntu. Other combinations were outside the required matrix."

This is an **example report template when jobs actually succeed**, not a result this article claims to have executed.

## 16. How to Do This in GitLab CI or Jenkins

The core idea stays unchanged: **each case must provision the right toolchains and run the exact Gradle/test command**.

### 16.1. GitLab CI

GitLab supports `parallel:matrix`. Snippet:

```yaml
stages: [test]

compatibility:
  stage: test
  parallel:
    matrix:
      - JAVA_RUNTIME: ["17", "21"]
  image: eclipse-temurin:17-jdk
  script:
    - java -version
    - chmod +x ./gradlew
    - ./gradlew --no-daemon check -PtestJdk=17
```

**This is a counterexample of a label-only matrix**, not testing Java 21 at all: the Docker image is JDK 17 and the command hard-codes `testJdk=17`. To do it properly, the GitLab runner/container must have **JDK 17 compiler and the JDK matching `JAVA_RUNTIME`**, then pass `-PtestJdk=$JAVA_RUNTIME`. You can build a trusted CI image containing multiple JDKs or use appropriate executor/job images with toolchain provisioning. Windows/macOS require matching runners—you cannot get them just by changing `JAVA_RUNTIME` on a Linux container.

### 16.2. Jenkins

Jenkins Declarative Pipeline offers `matrix` `axes`; define `OS`, `JDK`, and corresponding agents. Yet merely `echo`ing two axis values is not a test. Every node must have the right JDK installations, checkout, Gradle Wrapper/explicit distribution, proper `sh` or `bat` shell selection, and `check` actually running.

Conceptual orchestration example:

```text
Jenkins matrix:
  linux × JDK17  -> ./gradlew check -PtestJdk=17
  linux × JDK21  -> ./gradlew check -PtestJdk=21
  windows × JDK21 -> gradlew.bat check -PtestJdk=21

If Gradle 8 is needed:
  provision Gradle 8.14.3 -> gradle check
```

This is a **task plan**, not an executable `Jenkinsfile`. Jenkins plugins/agent labels/tool installations depend on the company server, so you cannot assume every node mirrors a GitHub-hosted runner.

### 16.3. Which Decisions Belong to Gradle, and Which Belong to CI?

- CI decides the **OS/JDK/Gradle version combination** and runner.
- Gradle Wrapper/installation determines the executing distribution.
- Gradle build scripts determine the **compiler/test toolchain**.
- Gradle `check`/`test` performs the verification work.
- CI controls job gating, caching, artifact retention, and release workflows.

Keeping these boundaries clear lets you switch CI providers without rewriting all build logic.

## 17. When Should You Add Architecture or JDK Vendor Axes?

### 17.1. Architecture

Pure Java libraries usually do not need to multiply all `x64`/`arm64` combinations. However, when using JNI, GraalVM native image, protobuf native tools, native compression/crypto libraries, or database clients with native binaries, `amd64` and `arm64` can genuinely differ.

Verify that runners actually have the intended architecture; GitHub provides labels such as `ubuntu-24.04-arm` or `macos-15-intel` subject to plan/availability. Never name a job `linux-arm` when running on an `x64` runner.

### 17.2. JDK Vendor

Eclipse Temurin, Microsoft Build of OpenJDK, Zulu, Corretto, and Oracle/OpenJDK distributions can differ in patches/certificates/provider behavior. Usually pick one primary vendor; add a vendor matrix only if your product support contract or bug history demands it.

**Never multiply vendor × OS × version by default**; run a JDK 21 vendor comparison on Linux first, and expand only with evidence.

### 17.3. Android/Gradle Plugin Compatibility

Android builds add AGP version, Gradle version, JDK runtime, and Android SDK matrices. Never use the Gradle JVM compatibility table **alone** to claim support for every AGP/Android combination. You must verify Android Gradle Plugin compatibility and supported SDKs/runners too.

## 18. Choosing PR Matrix, Nightly Canaries, and Release Matrix

A sensible risk-based strategy:

| Stage | Matrix | Goal |
| --- | --- | --- |
| Fast PR | Linux baseline + min/next supported Java | Fast feedback |
| Required OS PR | Windows/macOS cases per support contract | Prevent merging cross-platform bugs |
| Build-logic PR | Min/current Gradle versions | Catch Gradle API breakage |
| Nightly | Early Access JDKs, experimental Gradle RC/current | Early warning |
| Release | Full supported matrix + packaged artifact tests | Protect public compatibility claims |
| Benchmark | One stable machine/JDK/Gradle, warm/cold states | Comparable performance measurements |

If your product is a Windows CLI, Windows cannot be merely an optional nightly case. If you distribute a Gradle plugin to Gradle 8 users, Gradle 8 compatibility cannot be downgraded to non-blocking.

### 18.1. Path Filters and Required Checks

Using filters to skip the OS matrix on markdown-only edits saves runner minutes, yet can leave branch protection **waiting forever for a status check that was never created**. If packaging/docs generation touches changed markdown, skipping can also miss legitimate tests.

Design a stable status job if policy requires, and record when an experiment was skipped instead of assuming "didn't run = passed".

### 18.2. Performance Does Not Equal Compatibility

A Windows job taking 7 minutes and a Linux job taking 2 minutes can stem from different runner CPU/SSD/network hardware. Never treat a compatibility matrix as a performance benchmark without pinning hardware/cache conditions. For build benchmarks, pick a stable runner, warm up, take multiple runs, and inspect task outcomes/build scans.

## 19. Security: Separate Verification from Publishing/Deployment

Matrix CI checking untrusted PR sources must minimize permissions:

- `permissions: contents: read`.
- Never inject signing tokens, Maven credentials, or cloud deployment secrets into matrix jobs.
- Never run `publish` on every matrix leg.
- Use GitHub branch protection/release approvals for a separate publication job.
- Validate Wrapper JAR and distribution SHA when policy requires.
- Never upload full `~/.gradle`/`gradle.properties` or debug logs that might contain secrets.
- Enable dependency verification/lockfiles when supply-chain risk is high.
- For fork PRs, avoid `pull_request_target` + checking out untrusted code with a high-trust token.
- For action caching, enforce read-only on non-primary/untrusted branches.
- For remote build cache, enforce cache write permissions and model task inputs accurately.
- For provenance artifacts, attach commit SHA, builder/version, and a controlled release stage.

Matrices ensure compatibility, yet **do not automatically guarantee provenance or supply-chain safety**; that is a separate policy layer.

## 20. Self-Check Questions

1. **Why is 3 OS × 3 JDK × 2 Gradle not automatically good?** It includes unsupported combinations and wasted cost.
2. **Can Gradle 8.14.3 run on JVM 25?** Not in the official Gradle runtime support matrix; Gradle 9.1+ is required.
3. **Can the compiler JDK differ from the `Test` task JVM?** Yes, when toolchains are configured properly.
4. **Is `java -version` enough to prove the JUnit runtime?** No.
5. **Which test checks the actual JVM?** Asserting `Runtime.version().feature()` inside the forked `Test` process.
6. **Does `gradle-version: 8.14.3` followed by `./gradlew check` test 8.14?** No, if the Wrapper pins another version.
7. **Where is the Wrapper version configured?** `gradle/wrapper/gradle-wrapper.properties`.
8. **Why not edit `distributionUrl` inside each job?** It mutates source/build state and harms reproducibility.
9. **What is `matrix.include` for?** Selecting explicit, purposeful cases.
10. **How does `exclude` differ from `continue-on-error`?** One skips running altogether; the other runs with a policy tolerating failure.
11. **Does `fail-fast: false` turn a test failure into success?** No.
12. **Does `max-parallel` reduce the number of jobs?** No, only concurrency.
13. **Why does `setup-java` install JDK 17 and the matrix JDK?** Compile on 17 and test runtime on the case's JVM.
14. **Does the Java 25 case need Gradle 9.1+?** Yes, per runtime compatibility.
15. **When a Windows runner uses native PowerShell, which Wrapper command runs?** `.\gradlew.bat`.
16. **Does `macos-15` ARM test macOS Intel?** No.
17. **Does a project showing `test NO-SOURCE` prove runtime compatibility?** No.
18. **Are missing reports normal when Java setup fails?** Yes; inspect the stage logs.
19. **Why include the matrix case in artifact names?** Avoids upload conflicts and simplifies triage.
20. **Should both `setup-java` Gradle caching and `setup-gradle` caching run together?** Avoid overlapping controllers unnecessarily.
21. **Does TestKit `withGradleVersion` replace an OS matrix?** No; it runs on the current OS.
22. **When is a Gradle version axis needed?** When build logic/Gradle plugins are part of the compatibility contract.
23. **Should every job publish?** No; centralize publishing after gated checks.
24. **Is the JDK `latest` alias safe as a permanent required check?** The version can change unexpectedly, so use pinning/canary policies.
25. **What does an intentional matrix demonstrate?** Every cell has a reason, right toolchains, real tests, reports, and documented limits.

## 21. Implementation Checklist

- [ ] Defined the OS/JDK/Gradle support contract before writing YAML.
- [ ] Every case has a clear goal and avoids unsupported Gradle/JVM pairs.
- [ ] Wrapper is committed and validated; baseline uses the Wrapper properly.
- [ ] Explicit Gradle version cases genuinely invoke the provisioned `gradle` CLI.
- [ ] Logs print `java -version` and exact `Gradle --version` in every case.
- [ ] Java compile toolchain is 17 when targeting 17.
- [ ] Test launcher uses the matching matrix JDK, with an assertion verifying the JVM.
- [ ] Every job runs real JUnit tests, not `NO-SOURCE`/`SKIPPED`.
- [ ] Windows shell/Wrapper commands match; paths are portable.
- [ ] macOS/architecture coverage limits are documented accurately.
- [ ] `fail-fast`, `max-parallel`, and `continue-on-error` match policy.
- [ ] `include`/`exclude` prevent redundant or unsupported combos.
- [ ] No accidental dual Gradle caching controllers managing User Home.
- [ ] Cache writes are restricted to the primary trusted context.
- [ ] Reports upload under `if: always()` with unique names.
- [ ] Required checks/branch protection are updated when changing the matrix.
- [ ] No secrets/publish credentials in the PR matrix.
- [ ] Gradle wrapper validation and action pinning follow security policy.
- [ ] Dependency versions/JUnit BOM are pinned.
- [ ] CI releases have a separate approved publication job.
- [ ] TestKit consumer tests exist if the product is a Gradle plugin.
- [ ] A CI routine upgrades JDK/Gradle baselines via PRs rather than random `latest` tags.
- [ ] A clear runbook exists for triaging OS/JDK/Gradle failures.
- [ ] Cross-platform elapsed times are never used as performance benchmarks.
- [ ] Support is advertised only for combinations actually tested.

## 22. Key Takeaways

- **A CI matrix is a set of targeted compatibility tests**, not a raw job count.
- **Three JDK concepts**: Daemon JVM, compiler toolchain, and Test launcher must be verified separately.
- **Gradle Wrapper** is the baseline version; explicit Gradle compatibility must run the separate executable.
- **Gradle Java compatibility matrix** dictates which combinations can run Gradle on a given JVM.
- **`include`, `fail-fast: false`, `max-parallel`** yield complete signal without pointless multiplication.
- **GitHub Actions `setup-java` installs JDKs; `setup-gradle` manages Gradle, caching, and wrapper validation**.
- **A JUnit test checking `Runtime.version()`** prevents matrices that merely swap labels/`JAVA_HOME`.
- **Windows/macOS carry filesystem/shell/architecture risks**; testing on the real target platform matters.
- **A green build with `NO-SOURCE` does not prove compatibility**.
- **Keep secrets and publishing out of PR matrices**; release through a separate gated job.
- **Every compatibility claim must accompany actual test results** and untested limits.

## Official Documentation

- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java runtime vs Gradle versions, toolchain support.
- [Gradle — GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): `setup-gradle`, Wrapper validation, matrix caching.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning distributions, scripts, checksum validation.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compile toolchains, `Test.javaLauncher`, JDK discovery.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `test`, `check`, lifecycle.
- [Gradle — Java Gradle Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): plugin development, TestKit integration.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner.withGradleVersion`.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): supply-chain integrity.
- [GitHub — setup-java](https://github.com/actions/setup-java): Temurin JDKs, multiple versions, `JAVA_HOME`, caching.
- [Gradle Actions — setup-gradle](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md): `gradle-version: wrapper`, explicit versions, cache rules.
- [GitHub Actions — Matrix Jobs](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs): `include`/`exclude`/`fail-fast`/`max-parallel`.
- [GitHub — Hosted Runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners): OS labels and architectures.
- [GitHub — Upload Artifact](https://github.com/actions/upload-artifact): report retention and naming.
- [GitHub Actions — Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): secrets and untrusted PR workflows.