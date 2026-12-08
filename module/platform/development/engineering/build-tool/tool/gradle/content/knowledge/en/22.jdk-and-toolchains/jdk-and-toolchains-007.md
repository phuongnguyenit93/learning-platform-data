# Inspecting the Actual Toolchain with `javaToolchains` and Logs in Gradle

## 1. Goal: Verify the JDK Actually Used, Not Just the One You Think Is Used

A developer workstation might have Java 8, 11, 17, and 21 installed. Running `java -version` in the terminal prints Java 21, yet the Gradle build compiles with JDK 17; the IDE uses another JVM; and the `test` task is configured to run on JDK 11. This is not necessarily a bug: **the Gradle Daemon JVM** and **each task's Java toolchain** are independent concepts.

Suppose a project declares:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

This expresses a **request** to use Java 17 for tasks managed by the Java plugin's conventions. It **does not prove** JDK 17 is installed on the machine, **does not prove** which installation Gradle chose, and **does not prove** every custom plugin/task uses that JDK.

Lesson objectives:

- Read `./gradlew -q javaToolchains` to see **which JDKs/JREs Gradle detects**, along with location, vendor, version, and detection source.
- Distinguish terminal Java, the JVM running the Gradle client/daemon, `JavaCompiler` of `compileJava`, `JavaLauncher` of `test`/`run`, and the Javadoc tool.
- Use `--info`, `--stacktrace`, `--rerun-tasks`, and task reports to find **the actual selected tool** without guessing from `JAVA_HOME`.
- Build a **runnable Java 17+ compile/run/test** example that prints its Java runtime feature and verifies its class-file major version.
- Analyze auto-detection, custom paths, `fromEnv`, auto-provisioning, and toolchain resolver plugins.
- Troubleshoot situations where Java 17 is configured yet the compiler/runtime/task uses the wrong version, no JDK is found, or IDE behavior differs from the terminal.
- Record JDK evidence for CI and handle differences in vendor, architecture, and patch versions.

Examples use **Gradle Kotlin DSL**, preferring the Gradle Wrapper. Outputs whose paths and patch versions vary by machine are marked as **illustrative**, not fixed stdout. On Windows PowerShell, use `.\gradlew.bat` instead of `./gradlew`.

## 2. Multiple “Java Versions” Exist in a Single Build

Before running diagnostic commands, clarify **which JVM** you are looking for.

| Target | What is it for? | Appropriate way to verify |
| --- | --- | --- |
| `java -version` in shell | JVM picked by `java` from `PATH`. | `java -version`; executable path via `which`/`where.exe`. |
| `javac -version` in shell | Compiler picked by `javac` from `PATH`. | `javac -version`. |
| `JAVA_HOME` | Env var often used by the Gradle launcher/IDE to locate Java. | `echo "$JAVA_HOME"` or `$env:JAVA_HOME`. |
| Gradle launcher/daemon JVM | JVM executing Gradle and build plugins. | `./gradlew --version` and Daemon JVM settings. |
| `JavaCompile.javaCompiler` | Compiler for `compileJava` or `compileTestJava`. | Toolchain configuration, `--info`, and task property metadata. |
| `Test.javaLauncher` | JVM running forked test processes. | `--info test`; test printing `java.version`/`java.home`. |
| `JavaExec.javaLauncher` | JVM running `run` or a `JavaExec` task. | `--info run`; program printing `Runtime.version()` and `java.home`. |
| `Javadoc.javadocTool` | Tool generating Javadoc. | Toolchain spec, task property, and Javadoc task logs. |
| Bytecode target | Class-file version emitted by the compiler. | `javap -verbose`, `major version` field. |
| API compatibility | Which JDK APIs code is permitted to call during compilation. | `options.release`, not just `targetCompatibility`. |

You can validly observe:

~~~text
Terminal java:           Java 21
Gradle Daemon:           Java 21
compileJava compiler:   JDK 17
test launcher:          JDK 17
app run launcher:       JDK 17
class-file major:       61  (Java 17)
~~~

This is an **illustrative valid scenario**, not measurements from the current machine. `JAVA_HOME`, `PATH`, Gradle Daemon, and selected task toolchains can all differ. When debugging, always state **which version at which layer** you mean.

## 3. Preparing Terminal Diagnostic Commands

From the project root containing the Gradle Wrapper:

~~~bash
./gradlew --version
java -version
javac -version
echo "$JAVA_HOME"
command -v java
command -v javac
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat --version
java -version
javac -version
$env:JAVA_HOME
Get-Command java
Get-Command javac
~~~

`java -version` and `javac -version` commonly write to stderr or use vendor-specific formatting; do not write tests matching these lines verbatim. On Windows, `where.exe java` lists `java.exe` locations on `PATH`, though **locations on `PATH` do not prove which JDK a Gradle task selects**.

`./gradlew --version` reports the Gradle Wrapper version and the JVM used for Gradle according to the current version's format. Newer Gradle versions display **Launcher JVM** and **Daemon JVM** separately; older versions may show only a **JVM** line. Log labels change across Gradle releases, so inspect the version/home data rather than matching a single rigid text template.

**Important:** Gradle can run on Java 21 while compiling with Java 17 via a toolchain. This is not a configuration error; Gradle toolchains are designed to decouple **the JVM running build logic** from **the JVM compiling/running application code**.

## 4. Primary Command: `./gradlew -q javaToolchains`

Gradle includes the **`javaToolchains`** task to display detected Java installations:

~~~bash
./gradlew -q javaToolchains
~~~

Windows:

~~~powershell
.\gradlew.bat -q javaToolchains
~~~

In a multi-project build, run from the root or target a specific project/task if needed. This is a **toolchain inventory report**, not a Java compilation step.

### 4.1. Reading the Report Line by Line

**Illustrative** example, not actual output from the learner's machine:

~~~text
 + Options
     | Auto-detection:     Enabled
     | Auto-download:      Enabled

 + Eclipse Temurin JDK 17.0.x
     | Location:           /opt/jdks/temurin-17
     | Language Version:   17
     | Vendor:             Eclipse Adoptium
     | Architecture:       amd64
     | Is JDK:             true
     | Detected by:        environment variable 'JDK17_HOME'

 + OpenJDK 21.0.x
     | Location:           /opt/jdks/jdk-21
     | Language Version:   21
     | Vendor:             a JDK vendor
     | Architecture:       amd64
     | Is JDK:             true
     | Detected by:        system location
~~~

Exact labels/paths/vendors vary by operating system, Gradle version, and distributor. Never copy illustrative output as CI evidence.

| Field | Proper interpretation |
| --- | --- |
| `Auto-detection` | Whether Gradle automatically scans supported sources for Java installations. |
| `Auto-download` | Flag permitting toolchain downloads if appropriate. **Enabled does not mean a resolver repository is configured.** |
| `Location` | Installation directory of the JDK/JRE detected by Gradle. |
| `Language Version` | Java major version used to match `JavaLanguageVersion.of(...)`. |
| `Vendor` | Vendor string extracted by Gradle from runtime metadata. |
| `Architecture` | CPU architecture; critical for Apple Silicon macOS, x86_64 CI, containers. |
| `Is JDK` | Whether it is a full JDK with compiler/tools, not just a JRE. |
| `Detected by` | Discovery source: PATH, `JAVA_HOME`, OS location, SDKMAN!, IDE, custom property, etc., depending on machine. |

### 4.2. Inventory Is NOT Proof of Which Installation a Task Uses

A machine might list **three JDK 17s** from Adoptium, Microsoft, and Oracle. `javaToolchains` shows they are **available**, not which one `compileJava` definitely selected. Gradle applies **toolchain matching** and **precedence rules** to pick an installation meeting the spec.

Thus you need additional evidence:

1. **Spec** in `build.gradle.kts`: which major/vendor/implementation does the project/task request?
2. **Report** from `javaToolchains`: which matching installations are available?
3. **Task logs** from `compileJava --info --rerun-tasks`: the actual compiler used by the compile task.
4. **Runtime evidence** from Java code or `Test` tasks: the actual JVM executing code.
5. **Bytecode check** via `javap`: whether class targets match requirements.

Running `javaToolchains` alone and concluding “Gradle is compiling with Java 17” is insufficient.

## 5. Complete Java 17 Example: Configure, Run, Test, and Inspect the JDK

This exercise uses the Application/Java plugins, a Java main class, and a JUnit 5 unit test. The core app needs no external libraries, though **JUnit dependencies require Maven Central** on the first test run.

### 5.1. Project Structure

~~~text
toolchain-diagnostics-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/example/App.java
└── src/test/java/example/AppTest.java
~~~

The machine needs a **JDK 17-compatible Gradle Wrapper** and either a detected JDK 17 or a configured toolchain resolver repository to provision the JDK. The Gradle Wrapper must already exist with execute permissions; the example does not generate Wrapper files itself.

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "toolchain-diagnostics-lab"
~~~

### 5.2. Complete `build.gradle.kts`

~~~kotlin
plugins {
    application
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
    // Controls both API level and class-file target simultaneously.
    options.release.set(17)
}

application {
    mainClass.set("example.App")
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    testLogging {
        showStandardStreams = true
    }
}
~~~

Key points:

- `application` applies the required Java plugin capabilities and creates the `run` task.
- `java.toolchain.languageVersion` selects **JDK 17 for Java tasks** per the Java plugin convention, provided the toolchain can be resolved.
- `options.release.set(17)` adds a guard so the Java compiler cannot accidentally compile against APIs newer than Java 17 while emitting the right class-file target. `toolchain` and `--release` do **two different jobs**.
- `JUnit BOM` only aligns versions; `junit-jupiter` and `junit-platform-launcher` are the actual dependencies needed to run tests.
- `testLogging.showStandardStreams` prints test output into Gradle logs; it does not make console formatting across the whole build identical everywhere.
- Do not assume `options.release` applies to Groovy/Kotlin tasks as though every JVM compiler understands `javac --release`; with Kotlin/JVM plugins, inspect toolchain and JVM target settings separately.

This is a **runnable project** when the Wrapper, JDK 17, and Maven Central are working. JUnit version `5.11.4` is an illustrative baseline, not necessarily the latest required release.

### 5.3. `src/main/java/example/App.java`

~~~java
package example;

public final class App {
    private App() {
    }

    public static String reportJavaFeature() {
        return "RUN_JAVA_FEATURE=" + Runtime.version().feature();
    }

    public static void main(String[] args) {
        System.out.println(reportJavaFeature());
        System.out.println(
            "RUN_JAVA_HOME=" + System.getProperty("java.home")
        );
    }
}
~~~

With an actual Java 17 launcher, the **first stdout line** is:

~~~text
RUN_JAVA_FEATURE=17
~~~

The second line starts with `RUN_JAVA_HOME=` followed by a **machine-dependent path**, such as CI's JDK 17 directory. **You cannot predict the full path before running.** `java.home` measures the runtime executing the program, not automatically the Gradle Daemon JVM or compiler executable path.

### 5.4. `src/test/java/example/AppTest.java`

~~~java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void testsRunOnJava17() {
        int feature = Runtime.version().feature();

        System.out.println("TEST_JAVA_FEATURE=" + feature);
        assertEquals(17, feature);
        assertEquals("RUN_JAVA_FEATURE=17", App.reportJavaFeature());
    }
}
~~~

This test deliberately **asserts the actual Java runtime version inside the test process**. It fails if tests run on any Java other than 17, even if the code compiles fine. Therefore, it provides runtime evidence for `Test.javaLauncher`, not just configuration on paper.

### 5.5. Running the Commands

~~~bash
./gradlew --version
./gradlew -q javaToolchains

# Compile main and test Java sources, forcing tasks to re-execute.
./gradlew compileJava compileTestJava --rerun-tasks --info

# Run the application to measure the Java runtime.
./gradlew -q run

# Run unit tests and inspect the Java feature of the real process.
./gradlew test --rerun-tasks --info

# Inspect the class-file major version after compilation.
javap -verbose build/classes/java/main/example/App.class
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat compileJava compileTestJava --rerun-tasks --info
.\gradlew.bat -q run
.\gradlew.bat test --rerun-tasks --info
javap -verbose build/classes/java/main/example/App.class
~~~

**Expected results:**

- `javaToolchains` detects at least one toolchain matching **Java 17**, or Gradle provisions a matching toolchain.
- `compileJava`/`compileTestJava` run with the compiler from the selected toolchain.
- `App` prints `RUN_JAVA_FEATURE=17` and a machine-specific home path.
- The test prints `TEST_JAVA_FEATURE=17` in test logs and assertions pass.
- `javap -verbose` shows `major version: 61` when compiled to Java 17 bytecode.
- Gradle finishes with `BUILD SUCCESSFUL` if all requested tasks succeed.

Do not fabricate a complete `--info` transcript. Real logs also include daemon status, dependency resolution, cache hits, incremental compiler details, worker API messages, Gradle version, and test logging format.

### 5.6. Why Use `--rerun-tasks`?

Gradle uses up-to-date checks and build caching. Running `./gradlew compileJava --info` can report `UP-TO-DATE` **without executing the compiler**; you would then miss fresh compilation logs.

`--rerun-tasks` forces Gradle to re-execute requested tasks even when up-to-date. It **does not change the toolchain spec**; it simply guarantees fresh task execution evidence and prevents confusion when logs appear missing because tasks were skipped.

If you only want the **inventory**, `javaToolchains` does not need `--rerun-tasks` to print output. When measuring **test runtime**, invoke `test --rerun-tasks --info` so tests actually execute.

## 6. Reading `--info` Logs Properly

Key commands:

~~~bash
./gradlew compileJava --info --rerun-tasks
./gradlew compileTestJava --info --rerun-tasks
./gradlew test --info --rerun-tasks
./gradlew run --info
~~~

`--info` enables much more verbose messages than default output, though **exact wording is not fixed across all Gradle versions**. Look in the logs for:

- Task paths, such as `> Task :compileJava` or `> Task :app:compileJava`.
- Information on **toolchain matching**, compiler, Java home, and worker process/forking emitted by Gradle/plugins.
- Whether the task ran or resolved as `UP-TO-DATE`/`FROM-CACHE`/`NO-SOURCE`.
- Test worker/Java executable details when Gradle launches forked tests.
- `RUN_JAVA_FEATURE=17` or `TEST_JAVA_FEATURE=17` from **the real program**.
- Resolution failure reasons if no matching Java installation was found.

A log might contain phrases like `Compiling with toolchain ...` or Java compiler installation details, but **it is not guaranteed to appear identically on every run**. When you need exact task-level proof, read `JavaCompile.javaCompiler` and `Test.javaLauncher` properties or use the diagnostic task in section 8.

### Task Status Explanation Table

| Status | Proves the task ran the compiler/JVM this time? |
| --- | --- |
| `UP-TO-DATE` | **No.** Gradle skipped the task because inputs/outputs matched. |
| `FROM-CACHE` | **No.** Gradle restored outputs from cache without running the compiler. |
| `NO-SOURCE` | **No.** No matching source files exist to compile. |
| `SKIPPED` | **No.** The task did not execute its action due to conditions/configuration. |
| `FAILED` | May have failed before launching the compiler; read the cause. |
| Task actually ran its action | Provides execution evidence; check details on the chosen toolchain. |

Never see `BUILD SUCCESSFUL` and assume JDK 17 was used. A build can succeed on a toolchain **different from your requirement** if a custom task ignores Java plugin conventions, or simply because Java tasks never executed.

### `--debug` and `--stacktrace`

- `--stacktrace` is helpful when a toolchain/plugin fails to resolve or a task crashes.
- `--info` is normally sufficient to trace compiler/JVM selection.
- `--debug` can be extremely verbose and expose paths, credentials, or sensitive details; use it only in controlled environments when normal logs are insufficient.
- Before sharing logs publicly, **redact home paths, usernames, tokens, and repository credentials**.

## 7. Reading Gradle's JVM vs. Task Toolchains

Suppose you observe:

~~~text
java -version:                21
./gradlew --version:           Daemon JVM 21
./gradlew -q javaToolchains:   detected JDK 17 and 21
./gradlew -q run:              RUN_JAVA_FEATURE=17
~~~

There is no contradiction: Gradle can **run on Java 21 while launching the app on Java 17**.

Common points of confusion:

- `JAVA_HOME` commonly affects the Gradle launcher or default JVM if unoverridden, **without forcing project toolchains to that same version**.
- `org.gradle.java.home` can select the JDK for the Gradle build process/daemon, **not replace `java.toolchain`**.
- Gradle Daemon JVM criteria can be managed separately via `gradle/gradle-daemon-jvm.properties` in supporting Gradle versions; if that file exists, include it when debugging.
- IDEs can choose a separate **Gradle JVM** in Settings and invoke builds via Gradle Tooling; terminal and IDE runs may use different daemons/JDKs.
- `sourceCompatibility`/`targetCompatibility` mainly control source/bytecode levels, **not which compiler JDK installation is chosen**.

Therefore, when reporting an issue, never write “the project uses Java 17” without specifying whether you mean the **daemon, compiler, test runtime, app runtime, or bytecode target**.

## 8. Inspecting Task Properties: `JavaCompiler` and `JavaLauncher`

Gradle exposes tool providers via the `javaToolchains` service:

~~~kotlin
val java17Compiler = javaToolchains.compilerFor {
    languageVersion.set(JavaLanguageVersion.of(17))
}

val java17Launcher = javaToolchains.launcherFor {
    languageVersion.set(JavaLanguageVersion.of(17))
}
~~~

This is a **Kotlin DSL snippet inside a project with the Java plugin**, not a complete Gradle file. Providers let Gradle resolve tools **lazily** when a task needs them; avoid calling `.get()` at configuration time whenever possible, since it can trigger detection/provisioning prematurely.

### 8.1. Specific Tasks Can Override the Project Toolchain

To force compilation with a specific compiler:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    javaCompiler.set(javaToolchains.compilerFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
~~~

To run tests on Java 21 to verify runtime compatibility on another JDK:

~~~kotlin
tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    })
}
~~~

Both blocks are **standalone override examples**; do not add them to the section 5 Java 17 lab if you still expect the test asserting version 17 to pass. When overriding tests to Java 21, `testsRunOnJava17()` will **fail as intended** because it asserts 17.

To test another runtime with a `JavaExec` task:

~~~kotlin
tasks.register<JavaExec>("runOn21") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    })
    classpath = sourceSets["main"].runtimeClasspath
    mainClass.set("example.App")
}
~~~

This is an **addition for an Application project containing `example.App`**. Running `./gradlew runOn21` requires a compatible JDK 21; the first stdout line is `RUN_JAVA_FEATURE=21`, while bytecode can still be produced by Java 17 (class-file major 61).

### 8.2. Diagnostic Task Reading the Actual Tools Selected for Compile/Test/Run

When `--info` logs are still ambiguous, create a diagnostic task that reads **the tool providers actually configured on those tasks**. To avoid accessing the `Project` model inside a task action, declare a task type with **`@Nested` properties**.

Place these imports at **the top of `build.gradle.kts`, before the `plugins` block**:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Nested
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.JavaExec
import org.gradle.jvm.toolchain.JavaCompiler
import org.gradle.jvm.toolchain.JavaLauncher
~~~

**After** the `plugins`/`java`/`application` blocks of the section 5 example, add:

~~~kotlin
abstract class ReportSelectedJavaTools : DefaultTask() {
    @get:Nested
    abstract val compiler: Property<JavaCompiler>

    @get:Nested
    abstract val testLauncher: Property<JavaLauncher>

    @get:Nested
    abstract val runLauncher: Property<JavaLauncher>

    @TaskAction
    fun report() {
        val c = compiler.get()
        val t = testLauncher.get()
        val r = runLauncher.get()

        println("COMPILE_VERSION=" + c.metadata.languageVersion.asInt())
        println("COMPILE_HOME=" + c.metadata.installationPath.asFile)
        println("TEST_VERSION=" + t.metadata.languageVersion.asInt())
        println("TEST_HOME=" + t.metadata.installationPath.asFile)
        println("RUN_VERSION=" + r.metadata.languageVersion.asInt())
        println("RUN_HOME=" + r.metadata.installationPath.asFile)
    }
}

tasks.register<ReportSelectedJavaTools>("reportSelectedJavaTools") {
    compiler.set(
        tasks.named<JavaCompile>("compileJava")
            .flatMap { it.javaCompiler }
    )
    testLauncher.set(
        tasks.named<Test>("test")
            .flatMap { it.javaLauncher }
    )
    runLauncher.set(
        tasks.named<JavaExec>("run")
            .flatMap { it.javaLauncher }
    )
}
~~~

In modern Gradle Application/Java projects, these task properties expose toolchain providers. Command:

~~~bash
./gradlew -q reportSelectedJavaTools
~~~

If all three tasks use Java 17 as in the section 5 lab, the **version lines** must be:

~~~text
COMPILE_VERSION=17
TEST_VERSION=17
RUN_VERSION=17
~~~

There are also three `COMPILE_HOME=...`, `TEST_HOME=...`, and `RUN_HOME=...` lines with **environment-dependent paths**. Because the task prints version and home lines interleaved, those three version lines are **the set of values to verify**, not three consecutive adjacent lines in output. To audit paths, inspect the actual output.

**Note:** this is advanced diagnostic code. It reads **the tools actually configured on the tasks** via `TaskProvider.flatMap`, rather than creating another Java 17 provider and pretending the tasks use it. Whenever the project changes `javaCompiler` or `javaLauncher`, the report reflects the change. This task does not verify external non-Gradle actions (such as an `Exec` task running `java` from `PATH`).

To keep production build scripts clean, place diagnostic tasks in an init script or managed convention plugin, or use built-in `javaToolchains`, `--info`, and Java runtime probes from section 5. Do not leave temporary debug code behind without an owner or test.

## 9. `--release` and Bytecode: Verifying the API Target, Not the JDK Path

A major misconception: **does setting Java language level 17 guarantee code only calls Java 17 APIs?**

- `java.toolchain.languageVersion = 17` selects a **Java 17 compiler/toolchain** for Java tasks.
- `sourceCompatibility = JavaVersion.VERSION_17` sets Java syntax compatibility, but neither chooses the compiler JDK nor reliably blocks newer JDK APIs if a newer compiler is active.
- `targetCompatibility = JavaVersion.VERSION_17` sets the class-file target without restricting source API calls.
- `options.release.set(17)` invokes `javac --release 17`: simultaneously setting language/bytecode level and constraining standard library APIs to the target release.

When using JDK 21 to compile a Java 11-compatible library:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}
~~~

This is a **separate setup**, not the Java 17 lab configuration above. `compileJava` runs the JDK 21 compiler while emitting Java 11 class files (`major version: 55`) and disallowing Java platform APIs added after Java 11.

**Therefore, check both:**

1. `javaToolchains`/task property/`--info` → which JDK installation provides the compiler.
2. `javap -verbose ...` → what bytecode major version was produced.

Java 17 class-file example:

~~~text
major version: 61
~~~

Quick reference table:

| Java release | Class-file major |
| --- | --- |
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

`javap` from `PATH` can belong to a different JDK (e.g., 21) and still read Java 17 class files. Hence `javap` proves the **bytecode format**, not which **`javac` binary compiled it**.

## 10. Auto-Detection: Where Does Gradle Find JDKs/JREs?

By default, Gradle scans Java installations from multiple sources:

- `JAVA_HOME` and standard OS locations.
- Package managers such as SDKMAN!, asdf, and Jabba where supported.
- Java installations provided by IDEs/JDK managers.
- Gradle-managed auto-provisioned JDKs in Gradle User Home.
- Custom paths and custom environment variables you declare.

Read `Detected by` in `javaToolchains` to see **why an installation appeared**. Never assume `ls /usr/lib/jvm` on Linux or the Windows Registry matches everything Gradle discovered.

### 10.1. Supplying Explicit Paths to Gradle

`gradle.properties`:

~~~properties
org.gradle.java.installations.paths=/opt/jdks/jdk-17,/opt/jdks/jdk-21
~~~

These are **example paths** for Linux; replace them with real locations. Gradle treats them as **installation candidates** and does not recursively search inside each directory. If a path does not exist, Gradle may ignore it with a warning; it does not create a JDK.

You can use environment variables:

~~~properties
org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME
~~~

This requires you to **already have those two env vars set** to JDK homes on the machine/CI. It **does not set** `JDK17_HOME`/`JDK21_HOME` itself. Then run:

~~~bash
./gradlew -q javaToolchains
~~~

to see whether Gradle detects them and what metadata it reports.

**Custom paths simply expand the candidate pool when auto-detection is enabled**; they do not automatically outrank other matching JDKs. Selection follows matching/precedence rules, not “the first listed path wins”.

### 10.2. Disabling Auto-Detection for Investigation

In `gradle.properties`:

~~~properties
org.gradle.java.installations.auto-detect=false
org.gradle.java.installations.paths=/opt/jdks/jdk-17
~~~

Or via CLI for a temporary check:

~~~bash
./gradlew -Dorg.gradle.java.installations.auto-detect=false -q javaToolchains
~~~

When auto-detection is off, Gradle can still use installations you **explicitly declare** via `paths`/`fromEnv` per Gradle version support, along with other valid sources such as the JVM running Gradle. Read the actual report rather than assuming only a single line remains.

Do not commit `auto-detect=false` unless the organization standardizes Java homes across all OSes/CI; other developers may hit missing-JDK failures.

## 11. Auto-Provisioning: `Auto-download: Enabled` Is Not Enough

If no installed JDK matches the requirement, Gradle **can** auto-download a matching JDK, **but a toolchain download repository/resolver must be configured** according to your Gradle version. Seeing in the report:

~~~text
Auto-download: Enabled
~~~

**does not prove** Gradle has a repository to download from or that downloading will succeed.

Key distinctions:

1. **Auto-detection**: discovering existing local JDKs/JREs.
2. **Auto-provisioning**: fetching a missing JDK from a configured repository when no matching local toolchain is found.
3. **Toolchain resolver plugin**: mechanism configuring repositories/resolvers so Gradle knows where to download from.
4. **Gradle Daemon JVM criteria**: separate mechanism controlling the JVM running Gradle; never confuse with the project compile toolchain.

A popular resolver is the Foojay Toolchains Plugin. In `settings.gradle.kts`, you can apply the convention plugin, verifying the version at the time of adoption:

~~~kotlin
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "toolchain-provisioning-demo"
~~~

This is a **Settings snippet illustrating a resolver**, unnecessary for the lab if JDK 17 is already present locally. Version `1.0.0` is an illustrative baseline used in Gradle docs, not a guarantee of the latest release. Organizations may configure internal resolvers/repositories per policy. Auto-downloading depends on network, architecture, repository availability, file permissions, and vendor/version support.

### Disabling Auto-Download When CI Requires Pre-Installed JDKs

`gradle.properties`:

~~~properties
org.gradle.java.installations.auto-download=false
~~~

Or:

~~~bash
./gradlew -Dorg.gradle.java.installations.auto-download=false -q javaToolchains
~~~

If JDK 17 is absent locally, `compileJava` needing Java 17 will **fail resolution** instead of fetching a new JDK. This is often desirable on CI where base images must use vetted JDKs.

**Note on patch versions:** auto-provisioning downloads a JDK only when a matching toolchain is missing; it does not upgrade an already installed `17.0.x` to newer patches on each run. To govern patches/security updates, manage JDK installations/container images and update policies explicitly.

## 12. Selection Precedence: Which JDK 17 Does Gradle Pick When Multiple Exist?

Gradle filters **installations matching the spec** and orders them by precedence rules. Per current Gradle documentation, key criteria include:

1. The installation running Gradle is generally preferred if it **also matches the toolchain spec**.
2. A JDK is preferred over a JRE when both match; compilation needs a JDK.
3. Vendors follow a Gradle-defined precedence order.
4. Newer minor/patch versions may be preferred within the same tier.
5. Path acts as a deterministic tie-breaker.

These are selection rules, **not a contract that Gradle always chooses `JAVA_HOME` or the most recently installed JDK**. Precedence policy can evolve across Gradle versions.

Example when a machine has:

~~~text
JAVA_HOME               -> Microsoft JDK 21
JDK17_HOME              -> Adoptium JDK 17.0.10
/opt/jdks/other-jdk17   -> Oracle JDK 17.0.9

Project toolchain:
  languageVersion = 17
~~~

`JAVA_HOME` is Java 21, so it **does not match the major 17 requirement** for the compiler task. Gradle selects among valid JDK 17s by vendor/version/rules rather than picking Java 21 just because `JAVA_HOME` points to it.

### Selecting a Vendor When Needed

In `build.gradle.kts`:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
        vendor.set(JvmVendorSpec.ADOPTIUM)
    }
}
~~~

This **adds a vendor constraint**. If the machine only has Microsoft/Oracle JDK 17 and auto-provisioning lacks a suitable repository, the build can fail with **no matching Java installation found**. Do not add vendor filters just to make logs look tidy; add them only if the project genuinely requires that vendor and CI ensures matching JDKs are installed.

### Selecting Architecture

`javaToolchains` prints architecture to help diagnose JDK issues on Apple Silicon, Windows ARM, or x86_64 CI. Gradle normally selects a toolchain compatible with the current OS/architecture. When binary architecture is incompatible or a path points elsewhere, toolchain detection/provisioning can fail. Never copy a macOS Java home path into a Linux container.

## 13. Gradle Daemon JVM, `JAVA_HOME`, and IDE Settings

When CLI and IDE report different Java versions:

### Gradle Daemon

- `./gradlew --version` reflects the Gradle version and launcher/daemon JVM as formatted by that Gradle version.
- `JAVA_HOME` can affect the launcher/default JVM if not overridden by another policy.
- `org.gradle.java.home` in `gradle.properties` can specify the Java home for the Gradle build process.
- **Daemon JVM criteria** in supporting Gradle versions can set separate requirements for the daemon JVM via `gradle/gradle-daemon-jvm.properties`.
- After changing JDK paths/configuration, the Gradle Daemon may cache information for a while. When a controlled refresh is needed, stop the Gradle Daemon and re-run.

Example command to stop the daemon (only when safe for other builds):

~~~bash
./gradlew --stop
./gradlew --version
./gradlew -q javaToolchains
~~~

Do not treat stopping the daemon as a cure-all for JDK issues. It restarts build processes and can disrupt concurrent Gradle builds on the same machine. In ephemeral CI/containers, clean image/toolchain management beats constant restarts.

### IntelliJ IDEA and Eclipse

IDEs typically have their own **Gradle JVM** setting:

- IntelliJ IDEA: Settings/Preferences → Build, Execution, Deployment → Gradle → **Gradle JVM**.
- Eclipse/Buildship: select the appropriate Gradle JDK in Gradle preferences.

IDE Project SDK, language level, and Gradle JVM are not always identical. When the IDE compiles cleanly while the CLI fails, compare:

1. Gradle Wrapper version—is the IDE actually using the **wrapper**?
2. JVM used for the Gradle Daemon in the IDE vs. terminal.
3. Project/toolchain requirements from `build.gradle.kts`.
4. Toolchain discovery sources/vendor/architecture.
5. Any Gradle properties overrides from user home/IDE/CI.

If Gradle tasks in the IDE invoke the same Wrapper and toolchain spec on a different daemon, the compiler task can still choose Java 17. Compare the **task-selected toolchain**, not just the IDE's Java badge.

## 14. Test Runtime Differs from Compiler: A Very Practical Case

Suppose a library must compile with Java 17 yet run tests on Java 21 to verify forward compatibility:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    })
}
~~~

This is an **alternative configuration snippet**; do not combine it with `testsRunOnJava17()`, because that test asserts Java 17. Under this configuration:

- `compileJava` still uses Java 17 per the project toolchain.
- `test` forks its process using Java 21.
- `javaToolchains` may list both JDK 17 and 21 without stating that `test` was overridden.
- A test verifying `21` must assert `Runtime.version().feature() == 21`.

That is why a **test printing runtime properties itself** is worth more than a checklist saying “Java 21 is installed”. When designing a CI test matrix for Java 17/21, be explicit about which task uses which version.

### Custom `JavaExec` Task

Gradle only wires toolchain conventions automatically for tasks managed by Java plugins or explicitly configured. If you create an `Exec` task invoking the string `"java"` from `PATH`, it can run a completely different JVM:

~~~kotlin
tasks.register<Exec>("runSystemJava") {
    commandLine("java", "-version")
}
~~~

This is a **reliability anti-pattern**: `Exec` spawns an external process via `PATH` and does not honor `java.toolchain.languageVersion`. To run a Java main class using a toolchain, use `JavaExec` and `javaLauncher.set(...)` as in section 8.

## 15. Gradle 17 Compiler vs. Java 21 Classpath: When Is It an Error?

Common scenarios:

| Symptom | Evidence | Cause/resolution |
| --- | --- | --- |
| `java -version` prints 21, app prints 17 | `PATH` java differs from app launcher. | **Not an error** if toolchain 17 is configured. |
| `./gradlew --version` prints daemon 21, `compileJava` uses JDK 17 | Daemon and toolchain are separate. | **Not an error** if Gradle supports running on 21. |
| `javaToolchains` lists JDK 17 yet `compileJava` uses 21 | Task overrides compiler, project spec is missing, or custom plugin bypasses toolchains. | Inspect `javaCompiler` property and rules in plugins/tasks. |
| `test` prints Java 21 though app expects Java 17 | `Test.javaLauncher` has an override or custom test task does not inherit. | Inspect task-specific launcher and test worker logs. |
| `JavaCompile` does not execute | `UP-TO-DATE` or `FROM-CACHE`. | Use `--rerun-tasks --info` when fresh execution proof is required. |
| `javap` shows major 65 while project targets 17 | Emitted Java 21 bytecode. | Check `options.release`, compiler task, stale classes, or source JAR. |
| `No matching toolchains found` | Gradle found no matching JDK and could not provision one. | Check `javaToolchains`, custom paths, vendor, and resolver. |
| `Is JDK: false` for Java 17 | JRE lacks the `javac` compiler. | Install a full JDK; never use a JRE for compile tasks. |
| IDE works, CLI fails | Daemon/JDK/Gradle versions/repositories differ. | Compare Wrapper, Gradle JVM, and `javaToolchains`. |
| Linux CI fails while macOS works | Different JDK image/path/architecture/permissions. | Install the right JDK in CI or use a resolver; avoid hardcoded paths. |
| Changed toolchain yet logs show old path | Daemon cache, cached task, or property override. | Inspect spec/metadata, `--rerun-tasks`, stop daemon carefully if needed. |
| `targetCompatibility=17` set yet Java 21 API used | Bytecode target does not block all new APIs. | Use `options.release.set(17)` when compiling with a newer `javac`. |
| Custom plugin runs `java` from `PATH` | Plugin does not integrate `JavaToolchainService`. | Update plugin to consume a `JavaLauncher` provider. |

## 16. Troubleshooting: Cannot Find JDK 17

When Gradle reports no matching Java toolchain, troubleshoot in order:

1. Run `./gradlew -q javaToolchains` to see whether JDK 17 appears.
2. If Java 17 appears with `Is JDK: false`, it may be a JRE; `compileJava` requires a **JDK with a compiler**.
3. Verify `Language Version`, `Vendor`, `Architecture`, and `Detected by` match the spec.
4. Ensure the path points to **JDK home**, not just `bin` or `java.exe`.
5. Check whether `org.gradle.java.installations.auto-detect` is disabled in user/project `gradle.properties`.
6. If using `fromEnv`, confirm the variable is actually exported to Gradle's process.
7. If expecting auto-provisioning, verify **toolchain resolver plugins/repositories** and network access. `Auto-download Enabled` alone is insufficient.
8. If the project must work offline, pre-install JDK 17 in the image/container with consistent paths.
9. Verify the Gradle Wrapper version supports both running on the daemon JDK and the toolchain APIs you use.
10. Run `compileJava --info --stacktrace --rerun-tasks` to capture the root exception instead of only the summary.
11. If JDKs were just installed and Gradle misses them, check daemon cache and try `./gradlew --stop` before re-running.
12. Never change `JavaLanguageVersion.of(17)` to 21 merely to “get a green build” when the product has a Java 17 contract.

### Example Verifying a Custom JDK Path

On Linux, if a JDK is installed at `/opt/jdks/jdk-17`, you can run:

~~~bash
/opt/jdks/jdk-17/bin/java -version
/opt/jdks/jdk-17/bin/javac -version
./gradlew -q javaToolchains
./gradlew compileJava --info --rerun-tasks
~~~

These are **hypothetical paths** for a test environment, not valid commands on every machine. If the installation path is wrong, fix `gradle.properties` or CI image provisioning before compiling.

## 17. Managing Logs and Evidence in CI

To simplify investigating “works on my machine” issues, capture at least:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava test --rerun-tasks --info
./gradlew -q run
~~~

In production pipelines, avoid forcing `--rerun-tasks` on every single run because it **negates incremental builds and build caching** and wastes time. Effective approach:

- Normal builds use caching as usual.
- A diagnostic job or incident run uses `--rerun-tasks --info`.
- Log versions and JDK homes only as needed; avoid exposing sensitive paths/usernames/secrets externally.
- If machine-readable evidence is needed, create a diagnostic task printing clear fields (compiler/test/run `languageVersion` and `installationPath`).
- Pin the Gradle Wrapper; define container image/JDK vendor/patch versions per policy.
- For libraries supporting multiple JDKs, run a test matrix for Java 17/21 and store per-job logs.
- Regularly track JDK patch/security updates; Gradle toolchain versions normally pin only the **major** version unless detailed installation/vendor policies are enforced.

Never call a `javaToolchains` report “proof that compilation used the right JDK” without actually running the compile task or inspecting task properties. It only reports **which tools are eligible to be selected**.

## 18. Difference Between Toolchain Requirement, Selected Tool, and Runtime Evidence

A three-layer checklist:

| Layer | Question | Evidence |
| --- | --- | --- |
| **Declaration** | What Java does the build ask for? | `java.toolchain`, task `javaCompiler`/`javaLauncher`, `options.release`. |
| **Selection** | Which installation did Gradle pick? | `javaToolchains` inventory + task properties/`--info` logs. |
| **Execution** | Which JVM ran code/tests, and what is the bytecode? | `Runtime.version().feature()`, `java.home`, `javap -verbose`. |

Bugs are diagnosed accurately only when you identify which layer is wrong:

- Wrong declaration → fix build scripts and conventions.
- Wrong inventory → fix detection/provisioning/CI image.
- Wrong selected tool → check task-specific overrides, precedence/vendor/implementation.
- Unexpected runtime → check forked JVM/`JavaExec`/`Test` config or custom `Exec`.
- Wrong bytecode/API target → check `options.release`, stale outputs, and compiler arguments.

## 19. Self-Check Questions

1. **What does `javaToolchains` report?** The Java installations Gradle detects along with metadata such as `languageVersion`, vendor, path, JDK/JRE flag, and detection source.
2. **Can you conclude `compileJava` used JDK 17 solely because JDK 17 appears in the report?** No; you need the spec and selected task tool.
3. **Is Gradle Daemon running Java 21 while compiling with Java 17 valid?** Yes; toolchains decouple compilation/runtime from the daemon.
4. **Does `JAVA_HOME` dictate the compiler for every task?** Not when Java toolchains or task overrides are configured.
5. **What is `--rerun-tasks` used for in diagnostics?** Forcing tasks to execute again instead of skipping with `UP-TO-DATE`/cache.
6. **Does `--info` have an immutable `"Compiling with toolchain ..."` line?** No; log phrasing varies across Gradle/plugin versions.
7. **How do you confirm the test process ran Java 17?** Print `Runtime.version().feature()` inside the test and/or inspect `Test.javaLauncher`.
8. **What does `javap -verbose` showing major 61 prove?** That the class file targets Java 17, **not** which `javac` path produced it.
9. **Does `Auto-download Enabled` guarantee Gradle will download a JDK?** No; a suitable resolver/repository must be configured and reachable.
10. **Is `Is JDK: false` suitable for compilation?** Generally no; `JavaCompile` requires a JDK/compiler.
11. **How does Gradle use `org.gradle.java.installations.paths`?** As a list of candidates; it does not rank them above auto-detected installations.
12. **Does `fromEnv=JDK17_HOME` create the environment variable?** No; the variable must already be set in the shell/CI.
13. **Why record vendor and architecture?** JDKs sharing a major version can differ in implementation/ABI/behavior, especially on CI and with native plugins.
14. **Does `targetCompatibility=17` lock down Java 17 APIs?** Not completely when compiling with a newer `javac`; use `options.release.set(17)` to restrict APIs.
15. **If an `Exec` task calls `java` from `PATH`, does it automatically use the Java toolchain?** No; use `JavaExec.javaLauncher` when needed.
16. **When should you run `./gradlew --stop`?** When you need to refresh daemon-cached JDK settings and accept impacting other builds on the machine.
17. **Should CI enable `--rerun-tasks` on every build to check toolchains?** No; reserve it for diagnostic jobs because it wastes build time.
18. **Does the toolchain report guarantee Kotlin/Groovy/Scala plugins use the same JDK?** No; inspect each task/plugin's conventions separately.
19. **If Java `main` prints feature 17 while `test` prints 21, what are likely causes?** `Test.javaLauncher` was overridden or a custom test task uses a different JDK.
20. **What is the minimum evidence bundle for a “wrong JDK” bug?** Wrapper/daemon version, `javaToolchains` report, task-level compiler/launcher, runtime probe, and bytecode target if relevant.

## 20. Final Hands-On Checklist

- [ ] Use the **Gradle Wrapper** to avoid global Gradle dependencies.
- [ ] Run `./gradlew --version` and distinguish launcher vs. daemon JVMs.
- [ ] Run `./gradlew -q javaToolchains` to inspect detected toolchains.
- [ ] Read `Language Version`, `Vendor`, `Architecture`, `Location`, `Is JDK`, and `Detected by`.
- [ ] Never assume a JDK listed in the inventory is the JDK a task used.
- [ ] Set `java.toolchain.languageVersion` to match the product contract.
- [ ] When targeting an older API level, use `options.release` and inspect the class-file major version.
- [ ] Use `compileJava --rerun-tasks --info` when you need proof the compiler actually ran.
- [ ] Use `test --rerun-tasks --info` and a runtime probe to prove the test JVM.
- [ ] For `Application`/`JavaExec`, measure runtime via `Runtime.version()` and `java.home`.
- [ ] Inspect task-specific `javaCompiler`/`javaLauncher` when logs are unclear.
- [ ] Govern `auto-detect`/`auto-download`/`fromEnv`/`paths` explicitly in CI.
- [ ] Never assume `Auto-download Enabled` means a resolver is configured.
- [ ] When IDE differs from CLI, compare Gradle JVM, toolchain specs, and Wrapper.
- [ ] Never publish logs containing credentials, user paths, or sensitive details.
- [ ] Archive diagnostic logs and test on every genuinely supported JDK.

## Official Documentation

- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): project/task toolchains, `javaToolchains`, detection, provisioning, precedence, and custom paths.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.java.home`, `org.gradle.java.installations.*`, Gradle JVM, and properties.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): the JVM running Gradle, Daemon JVM criteria, and daemon lifecycle.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): Java toolchains, compilers, `--release`, and source/target compatibility.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--info`, `--stacktrace`, `--rerun-tasks`, and `--offline`.
- [Gradle — Java Toolchain Service](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JavaToolchainService.html): `compilerFor`, `launcherFor`, `javadocToolFor`.
- [Gradle — JavaCompile Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.JavaCompile.html): `javaCompiler`, options, and task execution.
- [Gradle — Test Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `javaLauncher` and test logging.
- [Gradle — JavaExec Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html): Java launcher and runtime classpath.
- [Gradle — Toolchain Resolver Plugins](https://docs.gradle.org/current/userguide/toolchain_plugins.html): configuring repositories to auto-provision JDKs.
