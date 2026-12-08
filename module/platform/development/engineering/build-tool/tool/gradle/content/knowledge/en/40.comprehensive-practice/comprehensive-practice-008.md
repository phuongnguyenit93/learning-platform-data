# Performing a Gradle Upgrade with Before-and-After Behavioral Evidence

**Knowledge group:** Comprehensive Practice — Build Tool Gradle.  
**Practice context:** Upgrading the Gradle Wrapper **8.14.6 → 9.9.0** of a Java 17 project, keeping Java source, JUnit, and the compiler toolchain unchanged, then comparing behavior before and after using reproducible evidence.

## 1. What Does “Successful Gradle Upgrade” Mean?

Changing one `distributionUrl` line from Gradle 8 to Gradle 9 only **swaps the build execution tool**. It does not prove the application still works properly. Even a console `BUILD SUCCESSFUL` is insufficient if the test task became `NO-SOURCE`, discovered zero tests, a custom task skipped its output, or a publication dropped an artifact.

A credible upgrade conclusion must answer:

1. **Version and environment:** Does the Wrapper actually run the target Gradle? Does the Daemon run a compatible JDK? Are the Java compiler and test launcher selected properly?
2. **Functionality:** Did tests actually execute without skips? Does the application print/return the exact same results as before?
3. **Artifacts:** Do JARs, distributions, resource files, and POM/Gradle Module Metadata contain all committed components?
4. **Dependencies:** Did resolved versions/variants change unexpectedly? Are lockfiles and checksum verification still valid?
5. **Build semantics:** Do task dependencies, `UP-TO-DATE`/`FROM-CACHE`, configuration cache, and incremental behaviors function properly?
6. **Diagnostics:** Which deprecated APIs and compatibility issues were fixed, and which are tracked in follow-ups with owners?
7. **CI and rollback:** Did all required jobs pass? If a regression occurs, is there a clean way to revert to the prior build without discarding unrelated source changes?

**This practice performs a controlled comparison:** same source commit, same JDK 17, same JUnit versions, same task requests, and same project semantics; **the primary changed variable is the Gradle distribution**. If build logic code must be edited for Gradle 9 compatibility, record those edits in a separate commit/item instead of conflating them into a Wrapper-only change.

The goal is not to force every log file, JAR, or HTML report to be byte-identical. The goal is to verify **invariants** that matter to users and release quality.

## 2. Choosing a Controlled Upgrade Path

This example uses:

| Component | Before | After | Why |
| --- | --- | --- | --- |
| Gradle Wrapper | 8.14.6 | 9.9.0 | Test major upgrade 8 → 9 |
| Gradle Daemon JVM | 17 | 17 | Keep the build execution environment stable |
| Java compiler toolchain | 17 | 17 | Avoid accidentally changing target bytecode |
| Java source | Unchanged | Unchanged | Isolate the Gradle change |
| JUnit Jupiter | 5.11.4 | 5.11.4 | Avoid upgrading the test framework simultaneously |
| JUnit Platform Launcher | 1.11.4 | 1.11.4 | Keep test discovery dependencies consistent |
| Target program output | `UPGRADE_OK;sum=7` | Same value | Compare actual runtime behavior |
| JUnit tests | 3 pass | 3 pass | Ensure no tests are dropped |
| Artifact JAR | Contains both required classes | Contains both required classes | Packaging contract preserved |

According to [Gradle Release Notes](https://docs.gradle.org/current/release-notes.html), **Gradle 9.9.0 was released on November 7, 2026**. This is the **pinned target version for this lesson**, not advice to use one fixed version across every project or point in time.

Gradle 9.0 introduced significant breaking changes: the Gradle Daemon requires **JVM 17+**, several public Gradle APIs were removed, custom `Test` tasks no longer implicitly inherit the `test` source set, and when test sources exist yet zero tests are discovered, a `test` task can fail by default. Subsequent 9.x releases up to 9.9.0 add further changes: consult both the **9.0** and **9.x** migration guides.

**Mandatory docs to evaluate the plan:** [Gradle 9 major upgrade](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html), [Gradle 9.x upgrades](https://docs.gradle.org/current/userguide/upgrading_version_9.html), [Gradle 8.x upgrades](https://docs.gradle.org/current/userguide/upgrading_version_8.html), [Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

### 2.1. Do not bundle too many upgrades into one measurement

Never upgrade Java 11 → Java 25, Gradle 8 → Gradle 9, Spring Boot 3 → Boot 4, Kotlin plugin, AGP, JUnit, and the entire dependency BOM simultaneously without staging and isolating factors. Each has distinct compatibility contracts.

If a product mandates multiple concurrent upgrades, use staged migration:

- Fixed baseline.
- JVM/Gradle compatibility preflight.
- Wrapper-only trial.
- Plugin compatibility fixes, each group accompanied by tests.
- Library/platform version migrations reviewed separately.
- Full CI matrix and release staging.
- Explicitly note **a fault cannot be attributed to Gradle alone** if multiple variables changed in the same run.

## 3. Before Touching a Byte: Declare the Acceptance Contract

For the demo, define:

| Verification | Expected value | Failure signal |
| --- | --- | --- |
| `./gradlew --version` | Before 8.14.6; after 9.9.0 | Wrong system Gradle or Wrapper executed |
| Experiment Java runtime | JDK 17 | Environment drift |
| `:compileJava` | PASS on Java 17 toolchain | Compiler/plugin compatibility issue |
| `:test` | Exactly 3 tests, 0 failures/skips | Test engine/discovery regression |
| `demo.Main` | `UPGRADE_OK;sum=7` | Application behavior changed |
| `:jar` | Contains `demo/Main.class` and `demo/Calculator.class` | Packaging regression |
| `runtimeClasspath` | Version selections clearly understood | Dependency resolution drift |
| `testRuntimeClasspath` | JUnit Jupiter/Launcher compatible | Test framework drift |
| Unchanged repeat run | Tasks can become `UP-TO-DATE` | Hidden inputs or missing outputs |
| Deprecations | Recorded beforehand and triaged afterward | APIs about to be removed or already removed |
| CI | Required OS/JDK jobs PASS | Pipeline incompatibility |
| Rollback | Can restore old Wrapper + PASS | Missing fallback plan |

**Do not force binary hashes, task durations, or full text logs to match byte-for-byte** merely for a clean diff. They can contain timestamps, file paths, metadata, elapsed times, Gradle versions, or ZIP implementation details.

The strongest evidence comes from **automatically verifiable criteria**: stdout/application contract, executed test count, required JAR entries, selected modules, and CI exit codes.

## 4. Evidence Folder Map

Create a directory **outside `build/`**:

```text
evidence/
├── before/
│   ├── gradle-version.txt
│   ├── java-version.txt
│   ├── help.log
│   ├── build.log
│   ├── repeat.log
│   ├── app-output.txt
│   ├── jar-entries.txt
│   ├── test-results.xml
│   ├── runtime-deps.txt
│   └── test-deps.txt
└── after/
    ├── gradle-version.txt
    ├── java-version.txt
    ├── help.log
    ├── build.log
    ├── repeat.log
    ├── app-output.txt
    ├── jar-entries.txt
    ├── test-results.xml
    ├── runtime-deps.txt
    └── test-deps.txt
```

**Each file answers a specific question:**

- `gradle-version.txt`: **actual** Gradle version of the process.
- `java-version.txt`: Java CLI environment; cross-check the JVM inside `gradle-version.txt` in case the Daemon overrides it.
- `help.log`: whether build scripts/plugins load cleanly, and which deprecation warnings appear during configuration.
- `build.log`: task graph, task failures, and whether `test` and `jar` ran.
- `repeat.log`: whether a second run with unchanged inputs re-executes work.
- `app-output.txt`: program execution output, serving as the functional oracle.
- `jar-entries.txt`: whether required classes/resources are inside the JAR.
- `test-results.xml`: test counts, passed/failed/errors/skipped, and method names.
- `runtime-deps.txt`/`test-deps.txt`: selected dependency graphs.

**Provenance note:** each evidence directory must record the commit SHA, OS/JDK, Gradle Wrapper version, command, and exit code. In an enterprise setting, never publish logs containing repository URLs/credentials/hostnames unless permitted by policy.

## 5. Building the Java 17 + Gradle Kotlin DSL Demo

### 5.1. Project layout

```text
upgrade-proof/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/
    │   ├── Calculator.java
    │   └── Main.java
    └── test/java/demo/
        └── CalculatorTest.java
```

Requires JDK 17, a real Gradle Wrapper generated by Gradle, and Maven Central or approved mirror access for JUnit. If a Wrapper does not exist yet, use a temporary installed Gradle to bootstrap:

```bash
gradle :wrapper --gradle-version 8.14.6 --distribution-type bin
```

Afterward, use the **Wrapper** for every step. Commit `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties` from official sources; never fabricate a fake JAR.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "upgrade-proof"
```

Keep the root project name identical in both before and after so JAR output paths do not change unintentionally.

### 5.3. Complete `build.gradle.kts`

```kotlin
import org.gradle.jvm.tasks.Jar

plugins {
    application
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

application {
    mainClass.set("demo.Main")
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("passed", "failed", "skipped")
    }
}

tasks.withType<Jar>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

**Explanation:**

1. `application` is a Gradle core plugin, avoiding adding a third-party plugin solely for the Gradle upgrade exercise.
2. `java.toolchain` selects JDK 17 for compilation; the Gradle Daemon JVM can differ if configured, though here it also uses Java 17.
3. `mainClass` is the application contract; do not leave it to Gradle to guess.
4. JUnit Jupiter `5.11.4` and Platform Launcher `1.11.4` come from the same release family and are pinned; never use `latest.release` or dynamic versions.
5. `useJUnitPlatform()` specifies the Gradle test engine; do not let the task silently discover zero JUnit 5 tests.
6. `withType<Test>().configureEach` lazily configures Test tasks.
7. `Jar` archive tasks configure reproducible file order/timestamps to reduce noise when comparing archive bytes; this does not guarantee every Gradle release produces byte-identical JARs.
8. `mavenCentral()` serves dependencies only; it does not replace buildscript/plugin repositories if the project uses external plugins.
9. Do not change dependency coordinates, Java source, or the build script during the Wrapper-only trial.
10. Gradle `jar` is a library/plain archive task; never assume it has an executable manifest like Spring Boot `bootJar`.

### 5.4. `src/main/java/demo/Calculator.java`

```java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int a, int b) {
        return Math.addExact(a, b);
    }
}
```

`Math.addExact` in Java 17 throws `ArithmeticException` on integer overflow, providing a testable edge case.

### 5.5. `src/main/java/demo/Main.java`

```java
package demo;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "UPGRADE_OK;sum=" + Calculator.sum(3, 4);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Exact **program stdout** (a single line with trailing platform newline):

```text
UPGRADE_OK;sum=7
```

Do not put timestamps, hostnames, or random numbers into the demo contract, as they cause before and after to diverge even when code is correct.

### 5.6. `src/test/java/demo/CalculatorTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class CalculatorTest {

    @Test
    void addsPositiveValues() {
        assertEquals(7, Calculator.sum(3, 4));
    }

    @Test
    void addsNegativeValues() {
        assertEquals(1, Calculator.sum(-2, 3));
    }

    @Test
    void preservesOutputAndOverflowBehavior() {
        assertEquals("UPGRADE_OK;sum=7", Main.message());
        assertThrows(
            ArithmeticException.class,
            () -> Calculator.sum(Integer.MAX_VALUE, 1)
        );
    }
}
```

**Expectation:** JUnit Jupiter discovers **3 tests** and every test PASSES. If Gradle reports `NO-SOURCE`, `SKIPPED`, or generates XML with 0 tests, **do not** consider that a compatibility PASS.

### 5.7. Checking Java independently of Gradle

To separate Java code bugs from Gradle build logic, compile with `javac`:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -d manual-classes \
  src/main/java/demo/Calculator.java \
  src/main/java/demo/Main.java
java -cp manual-classes demo.Main
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -d manual-classes src/main/java/demo/Calculator.java src/main/java/demo/Main.java
java -cp manual-classes demo.Main
```

Expected:

```text
UPGRADE_OK;sum=7
```

This is only a Java runtime oracle when **no third-party dependencies are required**; it **does not replace** running Gradle tests, packaging, and dependency resolution.

## 6. BEFORE Phase: Collecting Data with Gradle 8.14.6

**Condition:** Wrapper untouched, source code and test dependencies in their chosen state, JDK 17 installed. Create a baseline branch/commit to know the exact source revision.

### 6.1. Collecting baseline with Bash

```bash
mkdir -p evidence/before evidence/after

./gradlew --version > evidence/before/gradle-version.txt 2>&1
java -version > evidence/before/java-version.txt 2>&1

./gradlew help --warning-mode=all --stacktrace \
  --no-configuration-cache --console=plain \
  > evidence/before/help.log 2>&1

./gradlew clean check jar --no-build-cache \
  --no-configuration-cache --warning-mode=all --console=plain \
  > evidence/before/build.log 2>&1

./gradlew check jar --no-build-cache \
  --no-configuration-cache --console=plain \
  > evidence/before/repeat.log 2>&1

java -cp build/classes/java/main demo.Main \
  > evidence/before/app-output.txt

jar tf build/libs/upgrade-proof-1.0.0.jar \
  > evidence/before/jar-entries.txt

cp build/test-results/test/TEST-demo.CalculatorTest.xml \
  evidence/before/test-results.xml

./gradlew dependencies --configuration runtimeClasspath \
  > evidence/before/runtime-deps.txt

./gradlew dependencies --configuration testRuntimeClasspath \
  > evidence/before/test-deps.txt
```

**These are commands to execute with exit-code checks; not an already-executed script.** In real automation scripts, use `set -euo pipefail` or check status after each command. If `clean check jar` fails, stop immediately: never copy a stale XML/JAR and report baseline PASS. `grep ... || true` is fine when **filtering logs only**, never wrap critical build commands in `|| true` to mask failures.

### 6.2. Collecting baseline with PowerShell

```powershell
New-Item -ItemType Directory -Force evidence/before | Out-Null
New-Item -ItemType Directory -Force evidence/after | Out-Null

.\gradlew.bat --version *> evidence/before/gradle-version.txt
java -version *> evidence/before/java-version.txt

.\gradlew.bat help --warning-mode=all --stacktrace --no-configuration-cache --console=plain *> evidence/before/help.log
if ($LASTEXITCODE -ne 0) { throw "Baseline help failed" }

.\gradlew.bat clean check jar --no-build-cache --no-configuration-cache --warning-mode=all --console=plain *> evidence/before/build.log
if ($LASTEXITCODE -ne 0) { throw "Baseline build failed" }

.\gradlew.bat check jar --no-build-cache --no-configuration-cache --console=plain *> evidence/before/repeat.log
if ($LASTEXITCODE -ne 0) { throw "Baseline repeat failed" }

java -cp build/classes/java/main demo.Main *> evidence/before/app-output.txt
if ($LASTEXITCODE -ne 0) { throw "Baseline Main failed" }

jar tf build/libs/upgrade-proof-1.0.0.jar *> evidence/before/jar-entries.txt
if ($LASTEXITCODE -ne 0) { throw "Baseline JAR inspection failed" }

Copy-Item build/test-results/test/TEST-demo.CalculatorTest.xml evidence/before/test-results.xml

.\gradlew.bat dependencies --configuration runtimeClasspath *> evidence/before/runtime-deps.txt
if ($LASTEXITCODE -ne 0) { throw "Baseline runtime dependencies failed" }

.\gradlew.bat dependencies --configuration testRuntimeClasspath *> evidence/before/test-deps.txt
if ($LASTEXITCODE -ne 0) { throw "Baseline test dependencies failed" }
```

PowerShell `*>` redirects all streams; commands suit PowerShell 5+. If your shell/team standard differs, adjust redirection accordingly. Never blame a Gradle upgrade just because Windows PowerShell wrongly ran `./gradlew` instead of `.\gradlew.bat`.

### 6.3. What must be confirmed before proceeding?

- `gradle-version.txt` shows Gradle **8.14.6**, not an accidental system Gradle version.
- Java environment is **17**, Gradle Daemon JVM/toolchain match.
- `help.log` was generated and deprecation warnings were read.
- `build.log` shows `:test` executed and `:jar` was built.
- `test-results.xml` records **3 tests, 0 failures, 0 errors, 0 skips**.
- `app-output.txt` contains `UPGRADE_OK;sum=7`.
- `jar-entries.txt` contains `demo/Main.class` and `demo/Calculator.class`.
- `repeat.log` shows unchanged tasks can be `UP-TO-DATE` (and outputs remain valid).
- Dependency graphs are captured with no unexplained new artifacts.
- Exit codes of **all critical commands** are 0.

**If the baseline does not PASS, do not upgrade to “see if new Gradle fixes it”** when the goal is to prove the upgrade introduces no regressions. Fix the baseline first or document existing failures to distinguish them from newly introduced errors.

## 7. Reading Deprecations Before Crossing a Major Version

Gradle recommends running:

```bash
./gradlew help --warning-mode=all --console=plain
```

When permitted by organizational policy, `--scan` offers a detailed deprecations view. However, Build Scans can contain build metadata/environment details, so do not publish them by default from internal repositories.

Triage:

| Warning source | How to handle |
| --- | --- |
| Build script uses deprecated DSL | Update source to the new API |
| Internal plugin uses old Gradle API | Update custom plugin and add regression tests |
| Third-party plugin uses deprecated Gradle API | Upgrade plugin per compatibility matrix or contact upstream |
| Deprecation in task configuration | Migrate to `tasks.register`/`named`/`configureEach` if relevant |
| Legacy Java toolchain configuration | Use Gradle `javaToolchains`/appropriate managed properties |
| Configuration cache problem | Fix task model/Provider usage, not just disabling cache |
| Test framework classpath warning | Check JUnit engine/Launcher/Gradle Test configuration |
| Resolution/variant warnings | Inspect `dependencies`/`dependencyInsight` and metadata |

**Never default to `--warning-mode=none`** because it only hides warnings without bringing removed APIs back. After triaging, `--warning-mode=fail` can serve as a quality gate if the team has a zero-deprecations policy; do not enable it while the baseline still has unhandled warnings.

## 8. Upgrading the Gradle Wrapper in Two Passes

### 8.1. Four Wrapper files to manage

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

`gradle-wrapper.jar` is executable code; verify integrity before committing. `distributionUrl` is the URL of the Gradle distribution, while `distributionSha256Sum` (if present) is the distribution checksum. **Never confuse the SHA of the Wrapper JAR with the SHA of the distribution ZIP.**

If a project already has `distributionSha256Sum` for Gradle 8, upgrading to 9 requires replacing it with the **real checksum of Gradle 9.9.0**, not leaving the old hash. You can fetch the official value from:

```text
https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256
```

Never fabricate a SHA-256 just to fill documentation; retrieve and verify from the publisher. If the wrapper task requires `--gradle-distribution-sha256-sum` because a checksum already exists in the project, supply the **verified value** from official docs.

### 8.2. First pass: switching the distribution

Linux/macOS:

```bash
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
```

Windows PowerShell:

```powershell
.\gradlew.bat :wrapper --gradle-version 9.9.0 --distribution-type bin
```

The first command runs under Gradle 8.14.6 and updates Wrapper configuration. It **may not yet update scripts/JAR to the target version**. If the command is rejected by a checksum guard, stop to supply the official target SHA rather than stripping the security control.

Inspect `gradle/wrapper/gradle-wrapper.properties`; the version in the URL must pin exact **9.9.0**. With Gradle 9, Wrapper properties use **X.Y.Z** format; avoid using a `9.9` alias in the distribution URL.

### 8.3. Verify the new Gradle starts

```bash
./gradlew --version
```

Expect the banner to show **Gradle 9.9.0**. If Gradle download, proxy, certificate, checksum, or Daemon JDK errors occur, those are setup/compatibility issues **before** application tests run; handle them separately.

Never use a cold run downloading a hundred-megabyte distribution as a performance benchmark against a warm run of the old version.

### 8.4. Second pass: syncing Wrapper files

```bash
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
```

The second pass runs under Gradle 9.9.0 to produce updated scripts/JAR for this version. Inspect:

```bash
git status --short
git diff -- gradlew gradlew.bat gradle/wrapper/gradle-wrapper.properties
./gradlew --version
```

Binary `gradle-wrapper.jar` requires checksum integrity verification; do not try to inspect it with `git diff` like a text file. Verify officially via Gradle release checksums or the Wrapper validation action.

**Practical note:** Gradle 9.9.0 preserves many customized Wrapper properties on regeneration. If the old build used `-all.zip` or custom `networkTimeout`/`validateDistributionUrl`, inspect the file to ensure policies did not change silently. Use corresponding wrapper task options when specific values are required.

### 8.5. Why not use `latest`?

```bash
./gradlew :wrapper --gradle-version latest
```

The alias can change versions over time. For a lesson requiring **reproducible** before/after evidence, always use an exact target like `9.9.0`; to track releases automatically, run a separate canary job and log the resolved version.

## 9. AFTER: Re-running the Exact Pre-Upgrade Workload

Do not just run `help`. Re-run the same tasks and capture each piece of evidence as before.

### 9.1. Bash commands

```bash
./gradlew --version > evidence/after/gradle-version.txt 2>&1
java -version > evidence/after/java-version.txt 2>&1

./gradlew help --warning-mode=all --stacktrace \
  --no-configuration-cache --console=plain \
  > evidence/after/help.log 2>&1

./gradlew clean check jar --no-build-cache \
  --no-configuration-cache --warning-mode=all --console=plain \
  > evidence/after/build.log 2>&1

./gradlew check jar --no-build-cache \
  --no-configuration-cache --console=plain \
  > evidence/after/repeat.log 2>&1

java -cp build/classes/java/main demo.Main \
  > evidence/after/app-output.txt

jar tf build/libs/upgrade-proof-1.0.0.jar \
  > evidence/after/jar-entries.txt

cp build/test-results/test/TEST-demo.CalculatorTest.xml \
  evidence/after/test-results.xml

./gradlew dependencies --configuration runtimeClasspath \
  > evidence/after/runtime-deps.txt

./gradlew dependencies --configuration testRuntimeClasspath \
  > evidence/after/test-deps.txt
```

**Apply the same exit-code checks as BEFORE.** Use `set -euo pipefail` in real Bash scripts or separate CI steps. Never keep copying artifacts after a failed `check`/`jar`; stale files on disk do not mean the target built successfully.

### 9.2. PowerShell commands

```powershell
.\gradlew.bat --version *> evidence/after/gradle-version.txt
java -version *> evidence/after/java-version.txt

.\gradlew.bat help --warning-mode=all --stacktrace --no-configuration-cache --console=plain *> evidence/after/help.log
if ($LASTEXITCODE -ne 0) { throw "Target help failed" }

.\gradlew.bat clean check jar --no-build-cache --no-configuration-cache --warning-mode=all --console=plain *> evidence/after/build.log
if ($LASTEXITCODE -ne 0) { throw "Target build failed" }

.\gradlew.bat check jar --no-build-cache --no-configuration-cache --console=plain *> evidence/after/repeat.log
if ($LASTEXITCODE -ne 0) { throw "Target repeat failed" }

java -cp build/classes/java/main demo.Main *> evidence/after/app-output.txt
if ($LASTEXITCODE -ne 0) { throw "Target Main failed" }

jar tf build/libs/upgrade-proof-1.0.0.jar *> evidence/after/jar-entries.txt
if ($LASTEXITCODE -ne 0) { throw "Target JAR inspection failed" }

Copy-Item build/test-results/test/TEST-demo.CalculatorTest.xml evidence/after/test-results.xml

.\gradlew.bat dependencies --configuration runtimeClasspath *> evidence/after/runtime-deps.txt
if ($LASTEXITCODE -ne 0) { throw "Target runtime dependencies failed" }

.\gradlew.bat dependencies --configuration testRuntimeClasspath *> evidence/after/test-deps.txt
if ($LASTEXITCODE -ne 0) { throw "Target test dependencies failed" }
```

All steps assume you are still using the **same Windows host/JDK 17/source** as BEFORE. If switching OSes, do not cite newline/classpath/timezone changes as Gradle regressions.

## 10. Comparing by Invariants Instead of Naive Text Diffs

### 10.1. Program stdout

Bash:

```bash
diff -u evidence/before/app-output.txt \
  evidence/after/app-output.txt
```

Expect exit code 0 and zero differing lines. Also verify the actual value:

```bash
cat evidence/after/app-output.txt
```

Expected output:

```text
UPGRADE_OK;sum=7
```

PowerShell:

```powershell
$before = (Get-Content evidence/before/app-output.txt -Raw).TrimEnd()
$after  = (Get-Content evidence/after/app-output.txt -Raw).TrimEnd()
if ($before -ne $after) { throw "Behavior changed" }
if ($after -ne "UPGRADE_OK;sum=7") { throw "Unexpected output" }
```

`TrimEnd()` is reasonable only because the demo contract is **one line** and platform trailing newlines carry no semantics. For binary protocols or outputs with meaningful trailing whitespace, use an exact comparator so regressions are not masked.

### 10.2. Test XML

`test-results.xml` may contain timestamps, elapsed times, and environment differences. Do not compare the entire XML byte-for-byte. Check **logic counters and method names**:

```text
Test class: demo.CalculatorTest
Expected tests: 3
Expected failures: 0
Expected errors: 0
Expected skipped: 0
```

This is the **expected oracle**, not executed XML output. A CI JUnit publisher or XML parser should fail on missing reports or zero tests, rather than relying solely on Gradle exit status.

### 10.3. JAR entries

Bash:

```bash
grep -Fx "demo/Main.class" evidence/before/jar-entries.txt
grep -Fx "demo/Calculator.class" evidence/before/jar-entries.txt

grep -Fx "demo/Main.class" evidence/after/jar-entries.txt
grep -Fx "demo/Calculator.class" evidence/after/jar-entries.txt
```

When diffing:

```bash
sort evidence/before/jar-entries.txt > evidence/before/jar-sorted.txt
sort evidence/after/jar-entries.txt > evidence/after/jar-sorted.txt
diff -u evidence/before/jar-sorted.txt evidence/after/jar-sorted.txt
```

**Do not require Gradle 9 to emit the exact same ZIP hash** if your contract only requires classes/manifest semantics; hashes can differ due to archive implementation/metadata. If a project promises byte-reproducible artifacts, bitwise comparison becomes its own gate with strictly pinned toolchains and build environments.

### 10.4. Dependency graph

```bash
diff -u evidence/before/runtime-deps.txt \
  evidence/after/runtime-deps.txt

diff -u evidence/before/test-deps.txt \
  evidence/after/test-deps.txt
```

Text reports can change formatting. Read the actual **resolved modules/versions**. If JUnit modules resolve to a different version, run:

```bash
./gradlew dependencyInsight --dependency junit-jupiter \
  --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency junit-platform-launcher \
  --configuration testRuntimeClasspath
```

Inspect requested and selected versions, BOM/constraints/lockfile effects. Never upgrade JUnit versions in the same Wrapper-only pass, or you lose the ability to attribute changes.

### 10.5. Archive checksum

```bash
sha256sum build/libs/upgrade-proof-1.0.0.jar
```

PowerShell:

```powershell
Get-FileHash build/libs/upgrade-proof-1.0.0.jar -Algorithm SHA256
```

Matching hashes are strong byte-level evidence under those conditions. Differing hashes **are not enough** to conclude a functional regression. Inspect JAR entries, manifest, classes, timestamps/ZIP metadata, and required public APIs.

## 11. Task Outcomes and Gradle Incremental Behavior

| Outcome | Meaning | Upgrade relevance |
| --- | --- | --- |
| `UP-TO-DATE` | Inputs/outputs unchanged so Gradle skipped action | Verify outputs are still valid |
| `FROM-CACHE` | Task outputs restored from build cache | Does not mean the action ran |
| `NO-SOURCE` | Task has no matching sources | For required tests, investigate |
| `SKIPPED` | Action skipped via predicate/disabled/flags | Never treat required tests as run |
| `FAILED` | Task error | Never accept as PASS |
| No suffix | Task action executed normally | Check behavior/outputs, not just task count |

**Good verification pattern:**

1. `clean check jar --no-build-cache --no-configuration-cache` for fresh execution evidence.
2. `check jar --no-build-cache --no-configuration-cache` without clean to observe `UP-TO-DATE`.
3. Change **one** input and observe invalidation.
4. Restore input and verify artifact behavior.
5. Test build cache/configuration cache **in a separate run**, after functional checks pass.

Do not pass `--rerun-tasks` when measuring up-to-date behavior since it forces execution and invalidates the test. Conversely, use it when debugging a `@TaskAction` code path that keeps getting skipped.

### 11.1. Controlled input change

On a sandbox branch:

- Change the literal in `Main.message()` from `UPGRADE_OK;sum=` to `UPGRADE_CHANGED;sum=`.
- Run `./gradlew check jar --no-build-cache --no-configuration-cache`.
- `preservesOutputAndOverflowBehavior()` must **FAIL**, because it still expects the old output.
- This is a **negative control** proving JUnit catches regressions.
- Afterward, you can update the test expectation to match the new contract to illustrate an intentional migration, but **restore source/tests back to baseline before finalizing a Gradle-upgrade-only PR**.

If tests do not fail after a controlled source change, inspect test discovery, stale outputs, task graph, and source set wiring; never celebrate “faster builds” when tests have lost the ability to catch regressions.

## 12. Gradle 9 Breaking Changes to Check in Real Projects

### 12.1. Gradle Daemon requires Java 17+

A CI runner still using JVM 11 for the Gradle Daemon cannot run Gradle 9, even if the build configures Java 17 toolchains to compile the application. Upgrade the **Daemon JVM** or configure valid JVM criteria/`org.gradle.java.home`; compilation targets do not necessarily have to change.

Check:

```bash
java -version
./gradlew --version
./gradlew -q javaToolchains
```

Java 17 on the CLI does not guarantee Gradle Daemon Java 17 if an explicit override exists.

### 12.2. Custom `Test` tasks no longer implicitly inherit the `test` source set

Before Gradle 9, a custom `Test` task could rely on a deprecated default convention to inherit the `test` source set. Gradle 9 removed that convention.

**Anti-pattern:**

```kotlin
tasks.register<Test>("otherTest") {
    useJUnitPlatform()
}
```

The task may fail to run the tests you expected. **Explicit configuration example**:

```kotlin
val testSourceSet = the<SourceSetContainer>().named("test")

tasks.register<Test>("otherTest") {
    testClassesDirs = testSourceSet.get().output.classesDirs
    classpath = testSourceSet.get().runtimeClasspath
    useJUnitPlatform()
}
```

This is an **isolated illustrative snippet**, not part of the demo's `build.gradle.kts`. It intentionally runs the **same test source set** to illustrate migration; in production, use Gradle JVM Test Suites or a dedicated integration-test source set to avoid running tests redundantly.

### 12.3. Test sources exist yet no tests are discovered

Gradle 9 adds a check: when test sources exist yet running `test` discovers zero tests, the task fails by default. This commonly catches missing JUnit engines, wrong test frameworks, or misconfigured source sets.

Do not “fix” it with:

```kotlin
tasks.withType<Test>().configureEach {
    failOnNoDiscoveredTests = false
}
```

unless the task is explicitly allowed by policy to have zero tests and reviewed. For required unit tests, failing is right — fix JUnit `useJUnitPlatform()`, launcher/engine, source sets, or filters.

### 12.4. `Project.exec` and `Project.javaexec` removed

Older build scripts/plugins may call `project.exec`/`project.javaexec`/script-level equivalents. Gradle 9 removed these helpers.

**Replacement approaches:**

- If process invocation is a standalone task, use typed `Exec` or `JavaExec`.
- Inside a custom task type, use injected `ExecOperations`.

Illustrative Kotlin DSL snippet:

```kotlin
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.tasks.TaskAction
import org.gradle.process.ExecOperations

abstract class PrintGitVersion @Inject constructor(
    private val execOperations: ExecOperations
) : DefaultTask() {

    @TaskAction
    fun run() {
        execOperations.exec {
            commandLine("git", "--version")
        }
    }
}

tasks.register<PrintGitVersion>("gitVersion")
```

This **snippet depends on `git` being on `PATH`**, only prints the version, and has no declared output; it is not a production cacheable task. Never execute I/O/process commands in the configuration phase just to avoid updating plugin APIs.

### 12.5. Gradle 9.x also introduces incremental changes

Do not stop at the 9.0.0 migration guide: Gradle 9.x releases can alter Kotlin DSL compilation, diagnostics/Problems API, Wrapper properties, Test/JUnit filtering, configuration cache, and publishing behavior.

In a plugin/monorepo, audit:

- Embedded Kotlin/Groovy versions and Kotlin Gradle Plugin compatibility.
- Java/Scala/Groovy compilers & annotation processors.
- Gradle `ValidatePlugins` and injected Gradle APIs.
- Changes to `assemble`/`archives`/publication variants.
- JSpecify nullability and newly `final` methods in Gradle public APIs.
- Project directories, build output locations, and stale outputs.
- TestNG/JUnit engine selection and test discovery.
- Configuration cache unsupported listeners/state capture.
- Deprecated APIs in third-party plugins.
- CI tooling/IDE versions when importing Gradle 9 projects.

Do not assume every project hits every change; pick checks matching your plugins/tasks and read actual stacktrace/deprecation evidence.

## 13. Triaging a Red Build After Upgrading

| Failing phase | Symptom | Where to investigate |
| --- | --- | --- |
| Wrapper/download | ZIP, network, TLS, SHA mismatch | Distribution URL, official checksum, mirror/proxy |
| JVM startup | Unsupported class file / JVM requirement | Gradle Java compatibility matrix |
| Settings/plugin resolution | Plugin not found, missing project directory | `settings.gradle.kts`, `pluginManagement` |
| Script evaluation | Unresolved reference/`NoSuchMethodError` | Gradle removed APIs, DSL/plugin version |
| Dependency resolution | No matching variant / version conflict | Attributes/constraints/lockfiles/repositories |
| Java compile | Compiler/toolchain error | JDK 17, compiler options, source/ABI |
| `Test` | 0 tests, engine error, `failOnNoDiscoveredTests` | Source sets, JUnit engine/launcher, `useJUnitPlatform` |
| Custom task | Missing output, implicit dependency error | Declared inputs/outputs, `TaskProvider` wiring |
| `jar`/`assemble` | Missing/changed artifact | Archive tasks, Gradle 9 artifact semantics |
| `publish` | POM/metadata/variant mismatch | Consumer contract, Gradle Module Metadata |
| Configuration cache | Incompatible task/plugin state | Gradle problems report and task model |
| CI | Old JDK/Gradle wrapper path/image issue | CI runner versions/shell/caching |

When failing:

1. Record exact command, environment, stacktrace, and Gradle version.
2. Run `./gradlew help --warning-mode=all --stacktrace` to see if the failure occurs before task execution.
3. Run only the failing task, e.g., `./gradlew test --stacktrace --info`.
4. Check the first build script/plugin code frame outside Gradle internals.
5. Cross-reference migration docs for that API/behavior change.
6. Fix **one cause**, then re-run the narrow command and full gate.
7. Save before/after logs and a regression test.
8. Never use `-x test`, `ignoreFailures=true`, or `--warning-mode=none` to hide incompatibilities.

### 13.1. Configuration cache vs build cache

- **Configuration cache** reuses the task graph/configuration state across invocations; configuration code may not re-run.
- **Build cache** reuses task outputs when input/implementation fingerprints match and the task is cacheable.
- **Up-to-date checking** uses current workspace state/outputs to skip task actions.
- **Incremental compilation** compiles fewer classes even when `compileJava` executes.

These mechanisms operate at different layers. A `FROM-CACHE` report does not prove `@TaskAction` ran under the target Gradle version. To compare actual execution, disable build cache on a clean run.

## 14. CI Job to Verify the Exact New Wrapper in Pull Requests

GitHub Actions workflow for the demo itself:

```yaml
name: Gradle upgrade verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-24.04
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v6

      - name: Show versions
        run: |
          ./gradlew --version
          java -version

      - name: Check and package
        run: |
          ./gradlew clean check jar \
            --no-build-cache --no-configuration-cache \
            --warning-mode=all --console=plain

      - name: Check program output
        run: |
          actual="$(java -cp build/classes/java/main demo.Main)"
          test "$actual" = "UPGRADE_OK;sum=7"

      - name: Upload JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-upgrade-tests
          path: |
            build/test-results/test/*.xml
            build/reports/tests/test/**
          if-no-files-found: error
```

This is a **sample workflow**, not evidence of an executed CI run. Action major versions must be checked for runner/organization compatibility and can be pinned to commit SHAs per security policy.

**Why run `./gradlew`?** The PR's purpose is to verify the **new Wrapper**. If CI sets up a system Gradle version and runs `gradle`, the job could pass while the PR's Wrapper JAR/scripts/properties remain broken.

### 14.1. Test count requires its own gate

`build.log` and JUnit XML must prove all 3 tests ran; when using an XML report publisher, configure it to fail on missing XML or zero tests. `if-no-files-found: error` prevents silence if reports were never created, yet does not replace asserting that the XML contains three executed methods.

### 14.2. Which CI matrix makes sense?

For a Java library and Gradle 9:

- Linux JDK 17: mandatory to preserve the baseline target.
- JDK 21/25: if product runtimes advertise support or plugin build logic needs testing.
- Windows/macOS: if native tools/paths/shell behavior exist.
- Gradle 8.14.6 compatibility: only if maintaining support for build-logic/Gradle plugin consumers.
- Gradle 9.9.0 Wrapper job: required because it is the version being upgraded to.

**Do not generate a Cartesian product of every OS × JDK × Gradle** without corresponding contracts/risks. Gradle 9.9 supports specific Java runtimes per the compatibility matrix; do not put JVM 11 in a job to run the Daemon and file it as a Gradle bug.

### 14.3. Do not release from a PR matrix

Matrices are for verification. Publishing, signing, pushing Docker images, or uploading Maven artifacts with credentials must be a separate job after required checks and approvals. Never let multiple matrix jobs publish the same coordinate/version concurrently.

## 15. Measuring Performance After Passing Functional Gates

An upgrade can make compilation faster or slower, yet functional checks must PASS first.

For a valid benchmark:

1. Same machine/runner class, OS, CPU/memory/disk.
2. Same JDK/Gradle Daemon mode and Gradle JVM args.
3. Warm-up runs for each Gradle version.
4. Record multiple runs; compare median/p95 where appropriate.
5. Separate first-build/cold distribution from warm incremental builds.
6. Never mix `--build-cache` on one side and `--no-build-cache` on the other.
7. Never run `clean` between two runs when measuring `UP-TO-DATE`.
8. Use Gradle profiling/Build Scans if organization policy permits.
9. Same source revision/test selectors/compiler/toolchain.
10. Never optimize by disabling tests, annotation processors, or mandatory checks.

**Never declare “Gradle 9 is X% faster” just because one banner printed a lower elapsed time.** Dependency downloads, Daemon warm-up, and test runtime jitter can dwarf a plugin/script change.

### 15.1. Configuration cache after basic upgrade PASSES

```bash
./gradlew check jar --configuration-cache \
  --no-build-cache --console=plain

./gradlew check jar --configuration-cache \
  --no-build-cache --console=plain
```

The second run can reuse the configuration cache entry if build logic is compatible and configuration inputs are unchanged. If a problems report appears, fix task state/unsupported listeners or `Project` access in task actions per Gradle docs; **never mark cache compatibility PASS just by turning problems into warnings**.

### 15.2. Separate build cache test

```bash
./gradlew clean check jar --build-cache \
  --no-configuration-cache --console=plain
```

Task caching depends on cacheable tasks/inputs/implementation/cache state. Not every task needs to be `FROM-CACHE`. What matters is restoring valid outputs and avoiding hidden inputs that corrupt artifacts.

## 16. Rolling Back Without Destroying Other Work

If Wrapper changes are **uncommitted edits from this upgrade attempt**, you can restore **only the Wrapper files**:

```bash
git restore -- \
  gradlew gradlew.bat \
  gradle/wrapper/gradle-wrapper.jar \
  gradle/wrapper/gradle-wrapper.properties

./gradlew --version
./gradlew clean check jar --no-build-cache --no-configuration-cache
```

Windows PowerShell:

```powershell
git restore -- gradlew gradlew.bat gradle/wrapper/gradle-wrapper.jar gradle/wrapper/gradle-wrapper.properties
.\gradlew.bat --version
.\gradlew.bat clean check jar --no-build-cache --no-configuration-cache
```

**Warning:** `git restore` discards uncommitted changes to those exact four Wrapper files. Use it only if those are the changes you confirmed need reverting, without wiping legitimate edits by teammates. If the migration was already committed/merged, create a **reviewed revert commit** instead of resetting the whole repository.

**Never use `git reset --hard` as a default rollback.** It can delete unrelated uncommitted work and erase evidence/bug fixes.

A rollback is verified when:

1. Wrapper version returns to **8.14.6**.
2. Java/JUnit/other environment matches baseline.
3. `clean check jar` PASSES.
4. JUnit XML shows 3 passing tests.
5. Program stdout returns `UPGRADE_OK;sum=7`.
6. Required artifacts/classes are intact.
7. CI checkout/branch policy is unbroken.
8. Independent build-logic fixes are kept or reverted by deliberate decision.

**Seeing the Gradle 8 banner alone is not enough to declare rollback successful.**

## 17. Plugins, Android, and Spring Boot: Differences in Real Projects

### 17.1. Gradle plugins or convention plugins

If what you release is a **Gradle plugin**, consumers may apply it across multiple Gradle distributions. When upgrading the plugin's build to Gradle 9, also verify **consumer compatibility**.

Gradle TestKit offers `GradleRunner.withGradleVersion(...)`:

```java
BuildResult result = GradleRunner.create()
    .withProjectDir(testProjectDir)
    .withPluginClasspath()
    .withGradleVersion("9.9.0")
    .withArguments("help", "--stacktrace")
    .build();
```

This is a snippet inside a TestKit test method, **not a full runnable Java test class**: it requires imports, a consumer fixture, plugin-under-test classpath, and assertions. `withGradleVersion` controls the Gradle version of the nested build, not the OS or JDK.

Key checks: plugin application, task registration/execution, publication metadata, configuration cache, variant APIs, and backward compatibility if Gradle 8 support is still promised.

### 17.2. Spring Boot

The Spring Boot Gradle plugin has a support matrix per **Boot release**. Never upgrade to Gradle 9 on an unsupported Boot version. Check plugin release notes and Gradle minimum/maximum supported versions, separate Boot major migrations from Gradle major upgrades when possible, and run integration/startup/`bootJar` tests.

### 17.3. Android Gradle Plugin

Android builds involve **AGP, Gradle, JDK, Android SDK**, and variant APIs. Gradle 9.9 does not imply your current AGP version is compatible. Read Android Developers AGP/Gradle compatibility notes and run compile/tests/assemble for each relevant variant.

### 17.4. Kotlin/Scala/Groovy

Gradle 9 bumps embedded Kotlin/Groovy, which does not automatically mean your project's Kotlin Gradle Plugin/KSP/Scala compiler is compatible. Check plugin minimum versions, compiler options, binary/API compatibility, and test source set behavior.

## 18. Common Errors Table

| Symptom | Likely cause | How to handle |
| --- | --- | --- |
| Wrapper still reports Gradle 8 | Wrong URL / wrong executable invoked | `./gradlew --version` and properties |
| Scripts/JAR unchanged | Ran `:wrapper` only once | Run a second pass with target Gradle |
| Gradle 9 fails to start | Daemon JVM older than 17 | Configure Gradle JVM 17+ |
| `Checksum mismatch` | Old hash / wrong ZIP / tampering | Stop, verify official checksum |
| Plugin apply fails | Third-party plugin lacks Gradle 9 support | Plugin release notes and migration |
| `Project.exec` unresolved | Removed Gradle 9 API | Inject `ExecOperations`/typed `Exec` |
| Custom `Test` does not run | Removed implicit `Test` sourceSet default | Set `classpath`/`testClassesDirs` |
| `No tests discovered` | Wrong JUnit platform/engine/source set | Fix test config; do not disable gate |
| `test NO-SOURCE` | Missing test files/source set | Check tests actually compile |
| `test SKIPPED` | `onlyIf`/enabled/task exclusion | Verify quality gate is not bypassed |
| Build log format changed | New Gradle logging/problem reports | Compare semantics, not verbatim text |
| JAR SHA differs | ZIP metadata/implementation changed | Check entries/classes/manifest |
| JAR missing classes | Archive config/variant issue | `jar tf`, task graph, packaging |
| Test JUnit XML timestamp differs | Runtime duration differs | Compare counters/methods |
| Runtime deps changed | Constraints/locks/variant resolution | `dependencyInsight` per configuration |
| `UP-TO-DATE` after repeat | Inputs/outputs unchanged | Expected if outputs are valid |
| `FROM-CACHE` after clean | Cacheable task/cache hit | Distinguish execution vs restoration |
| Configuration cache fails reuse | Incompatible plugin/task state | Problems report/Provider API |
| Unexplained new warnings | New Gradle 9.x deprecations | Migration guide, assign triage owner |
| CI Java 11 fails | Gradle 9 Daemon requires 17+ | Update Gradle JVM |
| CI Windows script fails | Wrong shell/Wrapper invocation | `.\gradlew.bat` on PowerShell |
| CI green with 0 tests | Missing report/skip/zero source | Assert report counters |
| Slower performance after upgrade | Cold dist/cache, daemon warm-up | Profile under matching conditions |
| Gradle TestKit consumer fails | Plugin API compatibility | `withGradleVersion` fixtures |
| Red IDE sync | Outdated tooling/IDE version | Check IDE Gradle support |
| Rollback to Gradle 8 still fails | Environment/source drift | Run baseline full gates |
| `--warning-mode=none` cleans logs | Only masks warnings | Use `--warning-mode=all` |
| `-x test` turns build green | Skipped quality checks | Restore required tests |

## 19. PR Verification Report Template

Fill values from **actually executed** files:

```text
Change:
  Gradle Wrapper 8.14.6 -> 9.9.0
  JDK 17 unchanged
  JUnit Jupiter 5.11.4 / Launcher 1.11.4 unchanged

Before:
  - Gradle: 8.14.6
  - JUnit: 3 tests passed / 0 failed
  - Program: UPGRADE_OK;sum=7
  - JAR: demo/Main.class, demo/Calculator.class
  - Deprecations: documented

After:
  - Gradle: 9.9.0
  - JUnit: 3 tests passed / 0 failed
  - Program: UPGRADE_OK;sum=7
  - JAR: required classes retained
  - Dependency graph: changes reviewed
  - New warnings/problems: triaged

Gates:
  - Wrapper JAR and distribution validated
  - Required CI jobs passed
  - No hidden skip/zero-test result
  - Rollback path tested or documented
```

**This is a report skeleton, not certification that a run occurred.** Never fill “3 passed” when JUnit XML does not exist, or “Gradle 9.9.0” when `--version` still shows 8.14.6.

## 20. Self-Practice Exercises

### Exercise 1 — baseline evidence

Set up the `upgrade-proof` demo, run `clean check jar` on Gradle 8.14.6, and record all ten `evidence/before` files. Confirm 3 test methods and expected stdout.

### Exercise 2 — warnings audit

Run `help --warning-mode=all`; classify each warning as build script, plugin, or Gradle toolchain. If zero warnings appear, record “none observed for this invocation” rather than claiming all build paths are completely clean.

### Exercise 3 — Wrapper two-pass

Execute both passes of `:wrapper --gradle-version 9.9.0`. Inspect Wrapper properties, JAR checksum, and `./gradlew --version` after each step.

### Exercise 4 — verify full behavior

Re-run `clean check jar`, copy JUnit XML, program stdout, and JAR entries into `evidence/after`. Compare every acceptance invariant.

### Exercise 5 — canary regression

Intentionally modify `Main.message()` while keeping the old test expectation. Prove JUnit fails. Restore source and re-run the full quality gate.

### Exercise 6 — Test task migration

In a sandbox, create a `Test` task without `testClassesDirs`/`classpath`. Compare Gradle 8 vs 9 behavior, then fix with explicit source set wiring; never disable no-tests failure project-wide.

### Exercise 7 — removed API

Locate `project.exec`/`project.javaexec` in an older plugin, replace with `ExecOperations`/typed task, and write a regression test for the action/output.

### Exercise 8 — dependency graphs

Compare `runtime-deps.txt` and `test-deps.txt`, explaining each resolved version change or formatting change rather than running a raw diff blindly.

### Exercise 9 — cache/performance

Compare warm `help`/`check` on the same machine/JDK, separating configuration cache/build cache/incremental cases. Record multiple samples; never claim a performance win from a single run.

### Exercise 10 — rollback rehearsal

On a separate branch, restore **only Wrapper files**, verify Gradle 8.14.6, and run tests/app/JAR. Never use `git reset --hard` as a general-purpose solution.

## 21. Self-Check Questions

1. **Is changing `distributionUrl` enough to prove an upgrade?** No; must verify behavior/tests/artifacts/CI.
2. **Why not upgrade JDK and Gradle at once?** Hard to attribute regressions.
3. **What minimum JVM does the Gradle 9 Daemon require?** Java 17.
4. **Does compiling for Java 17 require the Daemon to run the same JVM?** No, toolchains are independent.
5. **Which command reports the actual Wrapper version?** `./gradlew --version`.
6. **Why run the Wrapper task twice?** To sync Wrapper properties, scripts, and JAR.
7. **What does `distributionSha256Sum` verify?** The distribution ZIP, distinct from the Wrapper JAR checksum.
8. **Why use `--warning-mode=all` at baseline?** To catch APIs slated for removal.
9. **Why is `BUILD SUCCESSFUL` insufficient?** Tests might not have executed.
10. **When is `test NO-SOURCE` a PASS?** Never if tests are a mandatory requirement.
11. **What must be checked in JUnit XML?** Test counts, failures/errors/skips, and method names.
12. **Does a differing archive hash imply a regression?** No; inspect contents/behavior too.
13. **What does `UP-TO-DATE` mean?** Action skipped because local state is valid.
14. **What does `FROM-CACHE` mean?** Outputs restored from cache without running the action.
15. **Should `--rerun-tasks` be used to measure up-to-date?** No, it forces execution.
16. **Is `--no-configuration-cache` the same as `--no-build-cache`?** No; two separate layers.
17. **What changed on custom `Test` tasks in Gradle 9?** Implicit `test` source set defaults were removed.
18. **Can Gradle 9 fail when sources exist but no tests are discovered?** Yes.
19. **Does `Project.exec` still exist in Gradle 9?** Removed; use alternative APIs.
20. **Does TestKit `withGradleVersion` test a new OS?** No, it picks the Gradle distribution for the nested build.
21. **What conditions does a valid performance comparison need?** Same host/JDK/cache states and multiple samples.
22. **Should rollback default to `git reset --hard`?** No.
23. **Does rollback only require seeing the old version banner?** No, baseline behavior must PASS.
24. **Why store evidence outside `build`?** `clean` deletes `build`.
25. **What constitutes trustworthy evidence?** Real commands/exit codes, test results, stdout, artifacts, and dependency reports.
26. **Must Build Scans always be published?** No, if policy prohibits.
27. **Can a required check pass `-x test`?** No, if defined as a verification gate.
28. **When is upgrading a dependency simultaneously justified?** When compatibility requires it, with dedicated evidence/changelogs.
29. **Must JARs always be bitwise identical?** Only when release contracts require reproducible bytes in controlled environments.
30. **When can QA PASS be recorded for a real upgrade?** Once all acceptance invariants have been verified via actual runs.

## 22. Acceptance Checklist

- [ ] Have a baseline commit and pinned source/Gradle script/JUnit versions.
- [ ] Before upgrading, Gradle Wrapper reports exact 8.14.6.
- [ ] Daemon JVM and compiler toolchain are recorded explicitly.
- [ ] Baseline JUnit XML has 3 passing tests, zero skips/zero-source.
- [ ] Baseline app stdout is exact `UPGRADE_OK;sum=7`.
- [ ] Baseline JAR contains required classes.
- [ ] Collected before logs/versions/dependency graphs.
- [ ] Ran `--warning-mode=all` and triaged deprecations.
- [ ] Read Gradle 9 major guide and 9.x upgrading guide.
- [ ] Gradle 9 Daemon uses Java 17+.
- [ ] Target Wrapper version pinned to 9.9.0, not `latest`.
- [ ] Wrapper task run twice per docs.
- [ ] Wrapper properties/scripts/JAR inspected.
- [ ] Official distribution/JAR checksums verified.
- [ ] Gradle 9.9.0 `./gradlew --version` starts successfully.
- [ ] Full after `clean check jar` runs on the same source/JDK.
- [ ] After JUnit XML has 3 executed and passing tests.
- [ ] After stdout preserves the behavior contract.
- [ ] After JAR required entries remain intact.
- [ ] Runtime/test resolved dependencies checked.
- [ ] Task outcomes understood, without confusing `UP-TO-DATE`/`FROM-CACHE`.
- [ ] Negative control proves tests catch regressions if needed.
- [ ] Custom `Test` tasks/removed APIs audited if used by the project.
- [ ] Third-party plugin support for Gradle 9 verified.
- [ ] Configuration/build cache tested separately if required.
- [ ] CI required OS/JDK/jobs all genuinely PASS.
- [ ] No checks bypassed via `-x test`/`ignoreFailures`/`--warning-mode=none`.
- [ ] Wrapper-only rollback tested without destroying unrelated work.
- [ ] If already merged, rollback uses a reviewed revert commit.
- [ ] PR evidence ledger records only actual results, never assumptions.
- [ ] Performance claimed only when measured under controlled conditions.

## 23. Key Takeaways

- **Upgrading Gradle is a build platform migration, not merely bumping a version number**.
- **Prove pre-upgrade behavior** with test XML, stdout, artifacts, and dependency reports.
- **Keep JDK/source/dependencies constant** to isolate the Gradle distribution variable.
- **Run the Wrapper task in two passes** and verify checksums/integrity.
- **Gradle 9 requires Daemon JVM 17+, removes several old APIs, and changes Test task discovery/default conventions**.
- **Do not equate log/JAR hash differences with regressions** when contracts only require behavior/entries.
- **Never treat zero tests, skipped tests, or cached outputs as a full execution test**.
- **Benchmark performance separately** after functional gates pass.
- **Have CI gates, warning triage, and tested rollbacks** before releasing.
- **Never mark PASS for an unexecuted check**.

## Official Documentation

- [Gradle 9.9.0 Release Notes](https://docs.gradle.org/current/release-notes.html): target version and release November 7, 2026.
- [Gradle — Upgrade to Gradle 9](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html): Java 17, removed APIs, Test task changes, and packaging/metadata.
- [Gradle — Upgrade within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html): breaking changes and deprecations after 9.0.
- [Gradle — Upgrade within Gradle 8.x](https://docs.gradle.org/current/userguide/upgrading_version_8.html): baseline preparation and deprecated APIs.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): version pinning, two-pass upgrade, checksums, and integrity.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle runtime JVM/toolchain requirements.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compiler/test launcher vs Gradle Daemon JVM.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test`, test discovery, reports.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): config state reuse/compatibility.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cached task outputs and correctness.
- [Gradle — Incremental Build and Task Outcomes](https://docs.gradle.org/current/userguide/gradle_optimizations.html): outcomes/`UP-TO-DATE`/`FROM-CACHE`.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): consumer plugin tests with `withGradleVersion`.
- [Gradle — Build Scans](https://docs.gradle.org/current/userguide/inspect.html): deprecation/performance diagnostics when policy allows.
- [Gradle — Security Best Practices](https://docs.gradle.org/current/userguide/best_practices_security.html): Wrapper JAR integrity and supply-chain controls.