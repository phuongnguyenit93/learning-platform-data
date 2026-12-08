# Choosing the Gradle JVM and Build/Test Execution Mechanisms in the IDE

A Gradle project can run `./gradlew test` successfully in the terminal yet fail when opened in IntelliJ IDEA: the IDE uses a **different JDK** to run Gradle, chooses its own IDE compiler instead of Gradle, or runs JUnit directly instead of the `Test` task configured in `build.gradle.kts`. Conversely, sometimes the Run button in the IDE works while CI fails, because the IDE "helped" by constructing a classpath, generating sources, or passing VM options that the Gradle build has not actually declared.

This lesson belongs to the **IDE and Diagnostics** section of the *Gradle Build Tool* topic, focusing on **"Choosing the Gradle JVM and build/test execution mechanisms in the IDE"**. The content uses **IntelliJ IDEA** as the primary example (suited for Java 17 + Gradle Kotlin DSL), then compares briefly with **Eclipse Buildship** and **VS Code**. After this lesson, you will be able to distinguish the Gradle version, Gradle Client JVM, Gradle Daemon JVM, IDE Project SDK, Java Toolchain, Test JVM, and Run configuration JRE; choose properly between the Gradle builder/test runner and the IDE's own runner; compare stdout, test reports, and task graphs; and troubleshoot common environment issues.

The IDE steps reference IntelliJ IDEA 2026.x and Gradle 9.x (current Gradle documentation 9.9.0, released 2026-11-07). UI layouts may vary by edition or version; always prioritize option names and semantics over exact pixel positions in screenshots.

## 1. Diagram: Multiple JVMs Can Exist Within a Single Project

~~~text
IntelliJ IDEA process
  ├─ IDE runtime (JetBrains Runtime)
  ├─ Project SDK / Module SDK
  │    └─ serves editor, code insight, and some IDE run configs
  └─ Gradle integration (Tooling API)
       └─ Gradle Client JVM / Gradle JVM selection
            └─ Gradle Daemon JVM
                 ├─ Gradle build scripts + plugins
                 ├─ JavaCompile toolchain: javac JDK 17
                 ├─ Test task Java launcher: test worker JDK 17
                 └─ Application run task: Java launcher JDK 17

Terminal:
  JAVA_HOME / java on PATH
       └─ ./gradlew launcher
            └─ Gradle Daemon JVM per build configuration
                 ├─ JavaCompile ...
                 ├─ Test ...
                 └─ run ...
~~~

The **Gradle Wrapper** is yet another factor: it determines the **Gradle distribution/version**, not exclusively the Java version. A build can use Gradle 9.9 on a **Gradle Daemon JDK 21**, while still compiling and running tests on a **Java 17 toolchain**. The IDE Project SDK may be JDK 17, JDK 21, or another choice, but Gradle compilation tasks will use the toolchain if the build script declares it properly.

### Six Concepts Not to Equate

| Component | Who/Where Configured? | What Is It Used For? | Does It Determine JavaCompile When Toolchain Is Set? |
| --- | --- | --- | --- |
| **IDE runtime** | IntelliJ/JBR installation | Running the IDE UI and IDE plugins | No |
| **Project/Module SDK** | Project Structure / Gradle import model | IDE indexing, language level, IDE compiler / run configurations | Not necessarily; when Gradle build is delegated, the Gradle toolchain takes precedence |
| **Gradle distribution** | `gradle-wrapper.properties` / IDE Distribution | Version of Gradle engine/API/plugins | No, this is not a JDK |
| **Gradle Client JVM** | Shell `JAVA_HOME`/`PATH`, IDE Tooling API | Starting the launcher/client connecting to the Daemon | No |
| **Gradle Daemon JVM** | IDE Gradle JVM, `org.gradle.java.home`, Daemon JVM criteria | Executing Gradle scripts and plugin code | No when a separate Java toolchain is specified |
| **Java toolchain / Test launcher** | `java.toolchain`, `tasks.test.javaLauncher` | `javac`, Javadoc, forked Java tests/JavaExec | Yes |

An IntelliJ **Run configuration JRE/JDK** forms a seventh layer when you choose to run the application directly with IDEA rather than through Gradle `run`. It can differ from the JVM used in `./gradlew run`.

## 2. Establishing a Comparison Baseline: Terminal Using the Wrapper

Before changing IDE settings, run at the **project root**:

~~~bash
java -version
./gradlew --version
./gradlew javaToolchains
./gradlew test
~~~

Windows PowerShell:

~~~powershell
java -version
.\gradlew.bat --version
.\gradlew.bat javaToolchains
.\gradlew.bat test
~~~

Meaning:

- `java -version`: The JDK/JRE the shell finds on `PATH`, **not necessarily the Gradle Daemon JVM**.
- `./gradlew --version`: Gradle version and Java info used for the launcher/daemon depending on version. In newer Gradle releases, output may display **Launcher JVM** and **Daemon JVM** separately.
- `javaToolchains`: Gradle lists detected JDKs and their paths, helping verify whether JDK 17 is available.
- `test`: runs the **Gradle Test task** with the real dependency graph and task configuration, an ideal baseline for comparing against the IDE.

**Do not use `gradle --version` instead of `./gradlew --version`** if the goal is to inspect the pinned project version. A `gradle` command on `PATH` may point to a completely different Gradle installation.

To reduce noise during comparison, record: the Wrapper distribution URL, terminal `JAVA_HOME`, the JDK selected by the IDE Gradle JVM, project `java.toolchain`, and the current runner (`Gradle` or `IntelliJ IDEA`).

## 3. Gradle JVM DIFFERS from Java Toolchain

For example, in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

When configuring Java tasks, Gradle will look for a Java 17 toolchain to compile/test/Javadoc according to plugin semantics. **This does not force the Gradle Daemon to run on Java 17.** If the Daemon is running on JDK 21 and Gradle supports Java 21, `compileJava` can still use `javac` from JDK 17.

Conversely, if you only change the **Gradle JVM** in the IDE to JDK 17 **without declaring a Java toolchain**, the project has no guarantee that all machines and CI will compile and run tests with JDK 17. When multiple Java installations exist, different IDEs/CLIs can exhibit different behavior.

### Practical Rules

- **Gradle JVM/Daemon JVM** must be compatible with the **Gradle Wrapper version** and plugins running in the buildscript.
- **Java toolchain** must match the target Java API/compiler/runtime required by the project.
- **IDE Project SDK** should align with the toolchain for code insight and language level when practical, though it does not replace version-controlled toolchain configuration.
- **IDE runner JRE** must be chosen explicitly if you intentionally run `main()`/JUnit **without Gradle**.
- If you want to emit bytecode targeting an older Java version than the toolchain JDK, use `options.release` to control Java API/classfile compatibility rather than relying solely on `sourceCompatibility/targetCompatibility`.

### Note on Gradle 9.x

Gradle 9.0 and later require **JVM 17+ for the Gradle Daemon**. The Gradle Wrapper launcher and certain Tooling API clients may have different runtime compatibility; consult the [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) for your exact Wrapper version. Do not assume "newer is always better": a newly released JDK might not yet be supported by an older Gradle version to **run the Daemon**, even if it is already supported as a **toolchain**.

Valid real-world example when allowed by the compatibility matrix:

~~~text
IDE Project SDK          = JDK 17
IDE Gradle JVM / Daemon  = JDK 21
Gradle Wrapper           = Gradle 9.9
JavaCompile toolchain    = JDK 17
Test.javaLauncher        = JDK 17
Application :run         = JDK 17
~~~

Not every field must be equal, but you need to be able to **explain why they differ** and test against all supported versions.

## 4. Choosing the Gradle Distribution: Use the Wrapper, Not the IDE Bundled Version

In IntelliJ IDEA, open:

**Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle**.

Under **Distribution / Use Gradle from**, prefer **Gradle Wrapper** or **`gradle-wrapper.properties` file** (the exact label varies by version). This instructs the IDE to use the version recorded in:

~~~text
gradle/wrapper/gradle-wrapper.properties
~~~

An illustrative property snippet:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
~~~

This is an **illustrative properties fragment**, not the full file generated by the Wrapper. The backslash in the URL is properties escaping for the colon, not a URL starting with `https\://` in a browser. When bootstrapping a new project, use the Gradle `wrapper` task to generate proper files instead of writing the JAR/sha manually.

Using **Specified location** in the IDE may use a different Gradle version than the repository Wrapper, causing API or plugin compatibility mismatches. Only use that option for documented reasons (such as testing an upgrade or investigating an issue).

### Checking the Version Inside the IDE

In IntelliJ IDEA:
1. Open the Gradle tool window and select the right project.
2. Run the `help` task or `--version` via an appropriate Gradle run configuration or IDE Gradle terminal.
3. Compare with `./gradlew --version` from a terminal at the same root.
4. If they diverge, check the linked project and **Distribution** before rushing to edit `JAVA_HOME`.

**Changing the Wrapper version ≠ changing the Gradle JVM.** One is the Gradle engine; the other is the Java runtime running Gradle.

## 5. Configuring the Gradle JVM in IntelliJ IDEA

Per JetBrains documentation, go to:

**Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle**.

For **Gradle projects** with multiple linked builds, select the target project first. Locate **Gradle JVM** (or Gradle JVM Criteria when Daemon JVM toolchain support is enabled).

Select an installed JDK compatible with the Gradle Wrapper; for example, JDK 17 to align cleanly with a Java 17 project, or JDK 21 if the Gradle version and plugins support it and the organization has standardized on JDK 21 for the build process.

After changing it:
1. Click Apply/OK.
2. **Reload/Sync Gradle Project** from the Gradle tool window.
3. Run a lightweight task, such as `help` or the diagnostic `showGradleRuntime` in our example.
4. Observe the Gradle version/JVM in the console and compare with the CLI.

**Do not assume IDE Project SDK = Gradle JVM** in all cases. JetBrains may default to the Project SDK, but user settings, Gradle JVM criteria, or build properties can override it.

### Where Is the IDE Project SDK?

Typically under **File → Project Structure → Project → SDK**. This controls code insight and the IDE project model, and can affect direct IDEA compilation/execution. When a Gradle build script declares a Java toolchain, the source/target model is imported by the IDE from Gradle; do not edit the IDE language level manually and assume you changed the Gradle compiler in CI.

### What to Check in Settings When Selecting a JVM

In current JetBrains versions, **Gradle JVM** selects the JVM used when the IDE imports and runs tasks. **Gradle JVM Criteria** appears when Daemon JVM toolchain support is enabled. Additionally, Gradle has its own daemon criteria in `gradle/gradle-daemon-jvm.properties`. When both mechanisms exist, do not infer solely from one dropdown which JVM the Daemon will actually run; observe the actual output/daemon JVM and read the rules for your active Gradle and IDE versions.

## 6. Daemon JVM Selection: `JAVA_HOME`, `org.gradle.java.home`, and Criteria

Without specific Daemon JVM criteria, Gradle typically uses the JVM from the launcher/shell or an explicit setting such as:

~~~properties
# gradle.properties (fragment, local machine):
org.gradle.java.home=/absolute/path/to/jdk-17
~~~

**Do not commit machine-dependent absolute paths** (`C:\Program Files\...` or `/Users/...`) into a shared project `gradle.properties`. It can break CI or teammates' builds even when the JDK is installed at another path.

In modern Gradle, Daemon JVM criteria can be generated with:

~~~bash
./gradlew updateDaemonJvm --jvm-version=17
~~~

This command creates or updates:

~~~text
gradle/gradle-daemon-jvm.properties
~~~

with JVM version criteria and optionally vendor/URL metadata. **When the criteria file is provided**, Gradle documents that daemon criteria **take precedence over `JAVA_HOME` and `org.gradle.java.home`** for selecting the Daemon. You can commit this file per project once agreed upon with appropriate provisioning/availability configured. If the JDK is unavailable and auto-provisioning is not configured, the build will fail rather than downloading it automatically.

To check **which Java the Daemon actually uses**:

~~~bash
./gradlew --version
./gradlew showGradleRuntime
~~~

The second command only works once you add the diagnostic task shown in the example section. Do not rely on `java -version` in the terminal as the sole source of truth.

### Gradle Client and Gradle Daemon

The Gradle client is the process launched by the Wrapper or Tooling API; the Gradle Daemon is the process executing build scripts and tasks and reusing state across invocations. Gradle can keep **multiple Daemons** running if different Java versions or JVM arguments are requested. Therefore, seeing multiple Java processes does not by itself prove a leak.

Try:

~~~bash
./gradlew --status
./gradlew --stop
~~~

`--status` inspects Daemons; `--stop` stops daemons managed by that Gradle version, which is useful when investigating a stale daemon, but **is not a mandatory first step every time IDE Gradle Sync fails**. Stopping the Daemon does not fix an invalid configuration and may make the next build slower.

## 7. Complete Example: Java 17 + JUnit + Gradle Test Task

The goal of this example is to have **a self-contained runnable project** and a test demonstrating the difference between:
- Running the `Gradle Test task`: applies `tasks.test.systemProperty`.
- Running the **IntelliJ IDEA JUnit runner**: may not apply system properties, filters, or fork options of the Gradle `Test` task when the IDE runner launches the JVM itself.

### 7.1. Directory Tree

~~~text
ide-gradle-jvm-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/app/
    │   ├── Calculator.java
    │   └── Main.java
    └── test/java/demo/app/
        ├── CalculatorTest.java
        └── GradleTestPolicyTest.java
~~~

Requirements: a Java 17-compatible Gradle Wrapper and JDK 17 installed or provided via toolchain provisioning. Maven Central access is needed to download JUnit on the first run. Package/path structure must match, and do not omit the Wrapper JAR from VCS.

### 7.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "ide-gradle-jvm-demo"
~~~

### 7.3. `build.gradle.kts` — Complete

~~~kotlin
plugins {
    application
}

group = "demo"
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

application {
    mainClass.set("demo.app.Main")
}

tasks.test {
    useJUnitPlatform()

    // The Gradle Test task itself passes this VM property to the forked test JVM.
    systemProperty("demo.test.mode", "gradle-runner")

    testLogging {
        events("passed", "failed", "skipped")
    }
}

// Diagnostic task: intentionally non-cacheable, prints only Daemon runtime.
tasks.register("showGradleRuntime") {
    doLast {
        println("Daemon Java feature: " + Runtime.version().feature())
        println("Daemon Java home: " + System.getProperty("java.home"))
    }
}
~~~

**Explanation of choices:**

- `application` applies the Java plugin and provides the `run` task to launch the main class.
- The Java toolchain requires JDK 17 for Java tasks. Even if the IDE Gradle JVM/Daemon differs from JDK 17 (while supported by Gradle), the Java compiler and test worker still follow the toolchain when the build is configured properly.
- The JUnit BOM pins versions across artifacts of the platform; `junit-jupiter` and `junit-platform-launcher` are sufficient for Gradle to discover and run JUnit 5 tests.
- `useJUnitPlatform()` is a configuration belonging to the **Gradle Test task**.
- `systemProperty("demo.test.mode", "gradle-runner")` specifies a **Java system property in the test worker JVM** launched by Gradle, which is not necessarily present in the IDEA JUnit runner's JVM.
- `testLogging` only displays pass/fail/skipped events in the console; it does not alter assertions.
- `showGradleRuntime` prints information about the **Gradle Daemon JVM**, not the Java toolchain. This task has no output file, so it is a diagnostic task that runs when invoked and should not be made cacheable.

### 7.4. `src/main/java/demo/app/Calculator.java`

~~~java
package demo.app;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

### 7.5. `src/main/java/demo/app/Main.java`

~~~java
package demo.app;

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

### 7.6. `src/test/java/demo/app/CalculatorTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public final class CalculatorTest {

    @Test
    void addsTwoIntegers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void addsNegativeInteger() {
        assertEquals(-1, Calculator.add(2, -3));
    }
}
~~~

### 7.7. `src/test/java/demo/app/GradleTestPolicyTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public final class GradleTestPolicyTest {

    @Test
    void receivesGradleTestConfiguration() {
        assertEquals(
            "gradle-runner",
            System.getProperty("demo.test.mode")
        );
    }
}
~~~

This test is an **intentional experiment**: it expects a property supplied by the **Gradle Test task**. In Gradle CLI runs and in the IDE with `Run tests using: Gradle`, the property is passed into the test worker. If the IDE runs JUnit directly without passing `-Ddemo.test.mode=gradle-runner`, this test will fail. That is **not a Java code bug**, but a difference in contract between the two runners. You can configure equivalent VM options on the IDEA runner, though for projects relying heavily on Gradle-specific test settings, using the Gradle runner is generally safer.

### 7.8. Running via Gradle CLI

Bash:

~~~bash
./gradlew clean test
./gradlew run --quiet
./gradlew showGradleRuntime --quiet
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean test
.\gradlew.bat run --quiet
.\gradlew.bat showGradleRuntime --quiet
~~~

**Java Main stdout**:

~~~text
2 + 3 = 5
~~~

With Gradle `test`, **three tests** across two classes should PASS, assuming dependency resolution and JDK setup succeed. Console output may show:

~~~text
CalculatorTest > addsTwoIntegers() PASSED
CalculatorTest > addsNegativeInteger() PASSED
GradleTestPolicyTest > receivesGradleTestConfiguration() PASSED
~~~

This is an **illustrative test logging format**; ordering and formatting depend on the Gradle/JUnit version, so do not compare log lines byte-for-byte. `showGradleRuntime` prints:

~~~text
Daemon Java feature: <actual integer>
Daemon Java home: <actual JDK path>
~~~

These two lines are **patterns with variable parts**, not fixed stdout: feature may be 17, 21, or another Gradle-supported version; Java home is the path used on your machine. Do not fabricate a specific Windows/macOS/CI path.

### 7.9. Running a Single Test Class or Method

~~~bash
./gradlew test --tests "demo.app.CalculatorTest"
./gradlew test --tests "demo.app.CalculatorTest.addsTwoIntegers"
./gradlew test --tests "*GradleTestPolicyTest"
~~~

This is Gradle **test filtering**, not an IntelliJ IDEA shell invocation. When running a method via the gutter with the **Gradle runner**, the IDE typically creates an equivalent Gradle test run configuration with the corresponding filter.

Gradle also provides:

~~~bash
./gradlew test --rerun-tasks
~~~

to force tasks to execute and bypass up-to-date checks; use it during investigation, not on every run, since it defeats incremental optimization. As of Gradle 9.9, filtering has been improved for JUnit Platform tests with special structures, though you should still verify test listing/reruns for your specific framework.

### 7.10. Reports and Cache Outcomes

After `test`:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-demo.app.CalculatorTest.xml
build/test-results/test/TEST-demo.app.GradleTestPolicyTest.xml
~~~

These are the **expected Gradle Test task paths**. The IDEA JUnit runner has its own test UI and may produce separate result files; it does **not automatically** write to `build/test-results/test` per the Gradle Test task contract.

On a second unchanged run:

~~~bash
./gradlew test
~~~

`test` may report `UP-TO-DATE` or `FROM-CACHE` (if caching applies), so it **does not necessarily re-execute test methods**. However, when clicking the gutter "Run test" icon in IntelliJ using the Gradle runner, the IDE has a **Run as test** feature to request that the test run again even though the Gradle task would otherwise be up-to-date. Do not confuse a skipped test task with "the IDE did not discover tests".

## 8. Importing the Project Properly in IntelliJ IDEA

For the IDE to pick up the **Gradle model**:

1. Choose **File → Open** and point to the directory containing `settings.gradle.kts` (or select a valid build script/Gradle project).
2. Accept **Load/Import as Gradle Project** when prompted by the IDE. For an untrusted project, only enable execution after inspecting build scripts, since Gradle scripts and plugins are executable code.
3. Open the **Gradle tool window**; verify the root project `ide-gradle-jvm-demo` and its tasks are listed.
4. Open Gradle settings and choose **Distribution = Wrapper** and an appropriate **Gradle JVM**.
5. Open **File → Project Structure** to inspect the imported Project SDK/Module SDK and language level.
6. **Sync/Reload Gradle Project** whenever `settings.gradle.kts`, `build.gradle.kts`, or the version catalog changes.
7. Run `:test` and `:run` directly from the Gradle tool window as a baseline before switching to gutter tests.

**IntelliJ "Sync Gradle Project" is not `./gradlew build`.** Sync re-imports the project structure, dependencies, source sets, and task models; it may evaluate scripts and resolve dependencies, but it does not promise to compile or test all sources. For full verification, invoke the Gradle `build`/`test` task.

### Do Not Edit the IDE Model Instead of Gradle Scripts

A common mistake is manually adding a library under **Project Structure → Libraries** to clear red highlights in the editor, while `./gradlew test` and CI continue to fail because the dependency is missing from `dependencies { }`. Or editing an IDE source root without declaring `sourceSets`/generated sources, causing CI compilation to fail.

The **source of truth** for source sets, dependencies, test settings, compiler flags, and toolchains must be version-controlled Gradle build logic. IDE import/sync reflects it rather than replacing it.

## 9. Two Separate Settings: Building and Testing in IntelliJ

In **Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle**, IntelliJ offers two independent choices for a linked project:

1. **Build and run using:** `Gradle` or `IntelliJ IDEA`.
2. **Run tests using:** `Gradle`, `IntelliJ IDEA`, or `Choose per test` (depending on version).

These are not a single switch. Switching the builder to IDEA **does not automatically force** the test runner to IDEA; JetBrains documents that `Run tests using` remains independently configurable.

| Build and run using | Run tests using | Strengths | Risks / What to Check |
| --- | --- | --- | --- |
| **Gradle** | **Gradle** | Closest to CI and CLI; preserves Gradle task graph, codegen, test flags, and reports | May incur Gradle configuration/daemon overhead |
| **IntelliJ IDEA** | **IntelliJ IDEA** | Fast feedback when running/debugging pure Java unit tests | Bypasses some Gradle build/test task configuration and transforms |
| **Gradle** | **IntelliJ IDEA** | Builds via Gradle but runs JUnit directly | Gradle test worker options, system properties, and filters may not be applied |
| **IntelliJ IDEA** | **Gradle** | Fast local editor/build but tests run via Gradle | Compiler/build outputs of the two systems can differ; verify generated sources |
| **Gradle** | **Choose per test** | Allows selecting the test runner per test | The IDE can remember a specific runner per test, making comparisons tricky if untracked |

**Default recommendation for large projects with codegen, annotation processors, test flags, custom test suites, or strict CI parity:** `Build and run using: Gradle` and `Run tests using: Gradle`. For small pure-Java projects, the IDEA builder/runner can be convenient for rapid debugging, but re-run `./gradlew test`/`build` before committing or when divergence appears.

## 10. "Build Project" Is Not Necessarily Equivalent to Gradle `build`

In IntelliJ, **Build → Build Project** (commonly `Ctrl+F9` on Windows/Linux) is intended to compile the project. When delegated to Gradle, JetBrains describes its behavior as typically invoking tasks such as `classes` and `testClasses`, **which is not equivalent to a full Gradle `build`** that includes verification and packaging per lifecycle plugins.

For example, in our demo:

~~~text
Build → Build Project
  -> compile classes / test classes (depending on source sets & settings)

Gradle tool window → Tasks → build → build
  -> check + assemble lifecycle
  -> test task, jar/distribution tasks per plugin wiring
~~~

To **ensure tests run**, invoke `:test` from the Gradle tool window or terminal. To **produce the distribution artifact**, invoke `:distZip`; a `Build Project` run does not guarantee a ZIP is created.

**IDE build success ≠ CI build success** when the two mechanisms select different tasks. Always record the exact task name you ran.

## 11. When to Choose the IntelliJ IDEA Compiler Over Gradle?

IntelliJ IDEA has incremental compilation, which can be faster when editing just a few Java source files. This is convenient for tight edit–run–debug loops when the Gradle build graph is complex. However, JetBrains also warns that the IDEA compiler does not fully support every processing step of a Gradle project.

Differences are especially likely with:
- Generated Java sources from OpenAPI/Protobuf/annotation processing/plugin-specific tasks.
- Custom bytecode weaving, resource filtering, or packaging.
- Toolchains, compiler args, `--release`, or module path differing from IDE defaults.
- Custom Gradle source sets or feature variants.
- Kotlin Symbol Processing, mixed-language builds, or plugins requiring pre-compile setup.
- Test resources generated by Gradle tasks, or Test workers needing system properties, environment variables, or working directory.
- Builds using complex dependency resolution or variant-aware selection.

**How to verify:** run the same class or test with both runners and compare the JVM command line, classpath, generated resources, system properties, Gradle test report, and actual output. If results differ, do not try to force CI to match the IDE manually; fix the Gradle model and choose Gradle delegation when fidelity is required.

## 12. How Does "Run tests using: Gradle" Work?

When the user clicks **Run/Debug Test** in the gutter or context menu, the IDE creates or uses a **Gradle Test run configuration** (or a JUnit config if the IDEA runner is selected).

With the Gradle runner:
- Gradle still handles the test task, source set, and classpath.
- `tasks.test { useJUnitPlatform(); systemProperty(...); jvmArgs(...); environment(...); maxParallelForks; filter ... }` is applied per the Task contract.
- Test reports under `build/reports/tests` and `build/test-results` are generated by Gradle when the task runs.
- Gradle caching and up-to-date mechanisms can operate.
- The IDE can render the test tree, attach the debugger, rerun failed tests, and show reports.

JetBrains documentation notes **Run as test** in Gradle run configurations: when a test is triggered from the gutter, it is typically configured to **re-run test tasks even if they are otherwise up-to-date** and show test results in the Run tool window. In contrast, clicking a Gradle task without the Run-as-test option may show `UP-TO-DATE` without executing new assertions.

Do not conclude "the Gradle runner is always slow": Gradle has the daemon, configuration cache, build cache, and task-level incremental optimizations. Measure **cold vs. warm** timings on your own project.

## 13. How Does "Run tests using: IntelliJ IDEA" Differ?

When the IDE uses its own JUnit runner:
- The IDE directly launches the JUnit JVM and classpath from its project model and run configuration.
- IntelliJ **VM options**, environment variables, working directory, and JRE/test runner options take effect.
- Gradle `Test` task actions, `systemProperty`, `filter`, `maxParallelForks`, and custom dependencies **are not automatically** executed as they would be in the Gradle task.
- A small test class can start very quickly and debug directly, which is helpful when tracking down a bug in pure Java code.

In the demo, `GradleTestPolicyTest` requires `demo.test.mode=gradle-runner`. With the Gradle runner, Gradle `test` sets that property. With the IDEA JUnit runner lacking an equivalent property configuration, the assertion fails. You can add the VM option in the IDEA test run configuration:

~~~text
-Ddemo.test.mode=gradle-runner
~~~

but this only fixes **one property**; if the build has generated resources or Gradle test suites, the less error-prone option is usually the Gradle runner.

### Choose Per Test and Runner Stickiness

Depending on the IntelliJ version, `Choose per test` lets you pick the Gradle or JUnit runner per test. JetBrains notes that the IDE **remembers the chosen runner** in the run configuration. Therefore, changing the global default and re-running a test may still use the old runner.

How to resolve:
1. Open **Run/Debug Configurations** for that test and check whether the type is `Gradle` or `JUnit`.
2. Edit the run configuration or delete the related temporary/saved config so the IDE prompts or picks the new default.
3. Run via the **Gradle tool window** with a task filter to compare.
4. Note which runner is active before concluding "the IDE ignored my new setting".

## 14. How to Run Tests from IntelliJ IDEA

### Running All Tests Like the CLI

In the **Gradle tool window**:
- Select the proper root project.
- Expand `Tasks → verification → test` if the IDE groups tasks by category.
- Double-click `test` or create a Gradle Run Configuration with Tasks/Arguments set to `test`.

CLI equivalent:

~~~bash
./gradlew test
~~~

### Running One Test Class

Open `CalculatorTest.java`, click the gutter icon next to the class or test method, and choose **Run CalculatorTest**. When `Run tests using: Gradle` is set, the IDE selects the Gradle runner and passes the corresponding test filter.

CLI equivalent:

~~~bash
./gradlew test --tests "demo.app.CalculatorTest"
~~~

### Running One Test Method

~~~bash
./gradlew test --tests "demo.app.CalculatorTest.addsTwoIntegers"
~~~

In IntelliJ, click the gutter icon on the `addsTwoIntegers` method. Parameterized, nested, and dynamic tests may have naming and filter differences; Gradle 9.9 improves matching for JUnit Platform non-method tests, though not every third-party engine uses the same format.

### Run as Test: The UP-TO-DATE State

If a Gradle `test` task is invoked from the Gradle tool window and is already `UP-TO-DATE`, the IDE may not open fresh JUnit results. When you actually need assertions to re-run:
- Use the gutter test action (Run as test).
- Enable `Run as test` in the Gradle Run Configuration if supported by your IDE.
- Or use `./gradlew test --rerun-tasks` to force Gradle tasks to re-execute (note that it reruns upstream dependencies too, not only tests).

**Do not use `clean test` as a default habit** for every run: deleting outputs discards optimization and can mask task configuration bugs.

## 15. Running and Debugging a Java Application in the IDE

For the demo:

~~~bash
./gradlew run --quiet
~~~

Exact output:

~~~text
2 + 3 = 5
~~~

If `Build and run using: Gradle` is selected, the IntelliJ run action can delegate building and running to Gradle. If IDEA is chosen, the IDE uses its own compiler and runtime classpath per the run configuration.

When running **Main** directly with IDEA, check:
- **Main class**: `demo.app.Main`.
- **Module/classpath**: correct source set/module.
- **JRE**: JDK 17 or a compatible JDK.
- **Program arguments**: command-line args for `String[] args`.
- **VM options**: Java flags such as `-Dapp.mode=...`.
- **Environment variables**: variables for the Java process.
- **Working directory**: base path for relative file reads by the application.

Do not confuse settings in an IDE Run Configuration with the Gradle `application` plugin configuration. If the app needs a `-D` flag across CI, local runs, and the IDE, model it centrally in Gradle tasks or a documented run profile. Setting flags ad hoc in IDEA without documenting them leaves `./gradlew run` unable to reproduce the behavior.

### Debugging Gradle Build Scripts vs. Debugging Java Applications

There are **two kinds of debugging**:
1. **Debugging the application/test JVM**: breakpoints in `Calculator`, `Main`, or JUnit classes.
2. **Debugging Gradle build logic**: breakpoints in Kotlin DSL, plugins, task configuration, or actions—which run in a different process and lifecycle.

JetBrains provides a Gradle Run/Debug configuration with options to debug Gradle scripts and forked tasks. Do not expect a breakpoint in `build.gradle.kts` to be hit simply because you are debugging a JUnit test, or a Java test breakpoint to hit when you are only debugging Gradle Daemon startup.

## 16. IDE Gradle Sync: Can Fail Before Compiling Java

When opening a project, the IDE runs Gradle import/sync. It requires:
- A JDK capable of running the Gradle Daemon.
- The Gradle Wrapper distribution downloadable or already cached.
- Ability to resolve plugins, repositories, and dependencies needed for the model.
- Valid build scripts and settings files.
- Toolchain detection/provisioning matching project requirements.
- Correct network, proxy, and certificates if dependencies are not cached.

Therefore, a `Gradle project sync failed` error is not necessarily a Java syntax error. Read the **first error in the Gradle Sync output**, not just the generic summary popup.

### A Standard Procedure When Sync Fails

1. Open a terminal at the **same root** and run `./gradlew help --stacktrace`.
2. If the CLI fails: the issue lies in the Gradle build, plugins, repos, or JDK generally—fix it in the Gradle scripts or environment.
3. If the CLI passes but the IDE fails: check the **IDE Gradle JVM**, Wrapper Distribution, offline mode, linked Gradle project settings, and IDE proxy/environment.
4. In the IDE, **Reload/Sync Gradle Project** and inspect the full logs.
5. Do not delete `~/.gradle/caches`, `.idea`, or gradle wrappers indiscriminately before knowing the error; doing so can trigger long downloads and wipe local configuration.
6. For untrusted repositories, inspect Gradle scripts and plugins before allowing IDE sync, as Gradle import **executes build logic**.

### Offline Mode

The IDE Gradle tool window has a **Toggle Offline Mode** option. When enabled, if a required dependency, plugin, or toolchain is not yet in the cache, project sync or tests can fail even with working Internet access. Disable offline mode and re-import if appropriate, or ensure all dependencies are cached when an offline workflow is mandatory.

## 17. How to Verify Which JDK Is Actually Used

Do not rely on a single `java -version` call in the IDE terminal. Use these observation points:

| What You Want to Know | Where to Check |
| --- | --- |
| JDK of terminal `java` | `java -version`, `echo $JAVA_HOME` or `$env:JAVA_HOME` |
| Gradle distribution | `./gradlew --version`, Wrapper properties |
| Gradle Daemon JDK | `./gradlew --version` and `showGradleRuntime` |
| Gradle discovered toolchains | `./gradlew javaToolchains` |
| Compiler target | `java.toolchain`, `options.release`, compile task args/bytecode |
| Gradle Test worker JVM | `tasks.test.javaLauncher`/toolchain, test worker output if needed |
| IntelliJ JUnit JVM | Test Run Configuration → JRE/VM options |
| IntelliJ application JVM | Application Run Configuration → JRE |

### Java Test JVM Diagnostic (Optional Snippet)

You can add a dedicated JUnit test to print the version at runtime:

~~~java
@Test
void printsTestRuntime() {
    System.out.println(
        "Test JVM Java feature: " + Runtime.version().feature()
    );
}
~~~

This is a **method fragment**; it requires importing `org.junit.jupiter.api.Test` and placing inside a test class. The version printed is the **actual runtime value on the executing machine** and cannot be hardcoded in advance. When run via Gradle, Gradle normally captures stdout into the report (to display it on the console, configure `testLogging.showStandardStreams`).

Additional Gradle Kotlin DSL fragment:

~~~kotlin
tasks.test {
    testLogging {
        showStandardStreams = true
    }
}
~~~

This is a **configuration fragment to merge into the existing `tasks.test` block**, not a replacement for `useJUnitPlatform()` and `systemProperty(...)`.

## 18. Test Runtime Must Be Declared Explicitly in Gradle

Another project might compile on JDK 17 yet **run tests on JDK 21** for compatibility testing. This should not be done by arbitrarily changing the IDE Gradle JVM.

Gradle Kotlin DSL configuration fragment for a separate test `JavaLauncher`:

~~~kotlin
tasks.test {
    javaLauncher.set(
        javaToolchains.launcherFor {
            languageVersion.set(JavaLanguageVersion.of(21))
        }
    )
}
~~~

This is a **variant fragment**, not part of the default runnable demo, because it requires JDK 21 to be available or provisioned. Keep `useJUnitPlatform()` and the existing test dependencies intact.

Per Gradle Java toolchain semantics:
- `java.toolchain=17` applies to Java compile tasks across the project.
- `tasks.test.javaLauncher=21` forks a JDK 21 test worker for that task.
- `--release 17` (if added) compiles using the toolchain JDK while restricting Java APIs and bytecode target for compatibility.
- The direct IDEA JUnit runner has its own JRE; it does not automatically enforce `Test.javaLauncher` like the Gradle runner does.

**Do not infer that "IDE Gradle JVM is 21" means tests run on 21.** Specify `javaLauncher` or toolchain explicitly and verify inside the test worker.

## 19. JUnit 5 and Test Discovery in the IDE

If test sources exist but Gradle `test` reports zero tests:
1. Is `src/test/java` configured as the proper source set?
2. Is `testImplementation("org.junit.jupiter:junit-jupiter")` declared?
3. Is `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` compatible with your Gradle version?
4. Is `tasks.test { useJUnitPlatform() }` present?
5. Do test classes/methods use `@Test` imported from Jupiter?
6. Does the `--tests` filter use the correct fully qualified class/method name?
7. Has the IDE re-imported the Gradle model after build script changes?
8. Is the IDE runner using Gradle or JUnit directly?
9. Does a custom test suite plugin define a separate `integrationTest` task?

### Do Not Assume Every Test Belongs to `:test`

The Java `test` task is the default test suite. If a project defines custom test suites, such as `integrationTest` via the JVM Test Suite plugin, they can have a **different task** and separate source sets. Select the IDE run configuration for the right suite, or run:

~~~bash
./gradlew integrationTest
~~~

**The command above is illustrative**; only run it if the build registers an `integrationTest` task. Do not invent tasks solely from names mentioned in a README.

### Parameterized/Nested Tests and Filters

In JUnit Jupiter, nested and parameterized tests have display names that do not match plain Java method names identically. In Gradle, use `--tests` matching the class/method name exposed by the test engine. If a filter finds no tests, Gradle may fail with "No tests found for given includes"; do not disable validation just to get a "green pass".

## 20. IDE Test Runner vs. CI: Choosing the Right Standard

**When CI parity is required**, prefer the **Gradle runner**:
- The test worker uses the `Test` task JVM and classpath.
- Gradle passes test system properties, environment variables, and JVM arguments.
- Dependent and preprocessing tasks execute via the Gradle task graph.
- Reports and caching behavior match the Gradle CLI for the same inputs.

**When debugging a small Java unit test**, the IDEA runner can be fast and convenient:
- Fast feedback, test UI, and breakpoints.
- No need to evaluate the entire Gradle task graph in certain cases.
- Integrates with IDEA coverage and testing tools.

However, do not treat `IntelliJ IDEA runner PASS` as a substitute for `./gradlew test PASS` in a pipeline. When the two runners differ, the task model declared by Gradle is the standard for release verification.

### Quick Decision Table

| Scenario | Recommended Runner |
| --- | --- |
| Codegen or annotation processor before compilation | Gradle build/test |
| Test needs `systemProperty`/`environment` from `Test` task | Gradle |
| Custom test suites and Gradle test filters | Gradle |
| Pure Java test, rapid method debugging | IntelliJ IDEA may be suitable |
| "Works in IDE, fails on CI" issue | Re-run with Gradle CLI / IDE Gradle runner |
| Checking task output/cache correctness | Gradle |
| Using IDE JUnit UI/coverage features | IntelliJ IDEA |
| Testing the whole project before merge | `./gradlew build`/CI equivalent |

## 21. Configuration Cache, Build Cache, and IDE Sync Are Not the Same Thing

| Mechanism | What It Optimizes | IDE-Related Behavior |
| --- | --- | --- |
| IDE indexing/caches | Symbols, navigation, editor models | Does not prove Gradle tasks are up-to-date |
| IDE Gradle sync | Importing the model from Gradle | Can resolve dependencies without building or testing |
| Gradle Configuration Cache | Configuration and task graph state | IDE Gradle task invocations can use it when compatible |
| Gradle Build Cache | Cacheable task outputs | Can restore compile/test outputs |
| Gradle up-to-date checks | Skips task when inputs/outputs are unchanged | Clicking a Gradle task may report `UP-TO-DATE` |
| IntelliJ compiler incremental state | Compiles IDE modules | Not equivalent to the Gradle Build Cache |

If you just edited sources or build scripts, Gradle CI passes, but the IDE shows red code:
- Reload the Gradle model.
- Ensure the IDE selects the right linked project and source set.
- Check the Gradle JVM and toolchain model.
- Wait for IDE indexing to complete.
- Only **after finding evidence of corrupted IDE caches** should you consider invalidating IDE caches.

Do not delete Gradle dependency caches simply because the IDE highlights a type in red; that is usually the wrong layer.

## 22. Using an IntelliJ Gradle Run Configuration to Reproduce the CLI

Instead of relying solely on the gutter, create a **Gradle Run/Debug Configuration** with:
- **Gradle project**: the proper root/linked project.
- **Tasks/arguments**: `test --tests "demo.app.CalculatorTest"` or `run`.
- **Environment variables**: if actually required by the build or test task.
- **Gradle VM options / Gradle arguments**: per your IDE version's fields.
- **Run as test** when you want test tasks to re-execute and display results.

Note that the **Gradle JVM in project settings** differs from **Test worker VM options**. Passing `-Ddemo.test.mode=gradle-runner` to the **Gradle Daemon** does not automatically forward it to the forked test JVM. In the demo, the right place is `tasks.test { systemProperty(...) }`.

When a test worker property needs to be overridden from the command line, design the build script to read a Gradle project property via `Provider` and forward it into `systemProperty`, rather than assuming a `-D` flag on the client or daemon will appear in the forked JVM.

### Variant Example for the Test Task

~~~kotlin
tasks.test {
    val mode = providers.gradleProperty("testMode")
        .orElse("gradle-runner")
    systemProperty("demo.test.mode", mode.get())
}
~~~

This is a **replacement fragment** for the hardcoded `systemProperty` line in the demo—do not paste both side by side. With it:

~~~bash
./gradlew test -PtestMode=gradle-runner
~~~

preserves the behavior. To keep task inputs and caching accurate when the Gradle project property changes, the Gradle `Test` task input properties are tracked via `systemProperty`; try changing the value and verifying task reruns/outputs. For complex designs, wire managed `Provider`/Task inputs cleanly and avoid unnecessary eager reads.

## 23. Eclipse Buildship and VS Code: The Same Principles Apply

### Eclipse + Buildship

Per Gradle Toolchains documentation, in Eclipse:

**Preferences → Gradle → Gradle JDK**.

Choose a JDK compatible with the Gradle Wrapper/Daemon, while letting the Gradle Java toolchain declare the compiler/test JVM version. Eclipse workspace JREs / installed JREs and Gradle JDK are **separate settings**. Sync/refresh the Gradle project so Buildship updates classpaths and source sets.

Running JUnit from the Eclipse UI may use Eclipse's own test runner, which does not share identical semantics with the `Gradle Test` task. To reproduce CI failures, invoke the Gradle task via the Gradle Tasks view or Wrapper CLI at the proper project root.

### VS Code + Gradle for Java

The **Gradle for Java** extension provides the Gradle Projects view, letting you inspect tasks/dependencies and run Gradle tasks inside VS Code. The Java Test Runner / Java extension can run JUnit using the Java extension's runner instead of the Gradle `test` task. Therefore:
- To reproduce CI, run `./gradlew test` in the terminal or pick `test` from the Gradle Tasks view.
- When using the Java Test Runner for fast debugging, check the runner's classpath, JRE, and VM options if results differ from Gradle.
- Do not assume Java extension "Test Explorer PASS" means the Gradle `test` task ran with all `Test` options applied.

IDE menus and extensions evolve across versions; the principles of **Gradle runtime, Java toolchain, test runner, and project source of truth** remain unchanged.

## 24. Diagnosing Common Errors

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| IntelliJ Gradle import error "Unsupported class file major version" | Incompatible Daemon JDK and Gradle/plugin version | `./gradlew --version`, Gradle Compatibility Matrix, IDE Gradle JVM |
| "Gradle requires Java 17 or later" | Gradle 9.x Daemon JVM is too old | Select a suitable Gradle JVM/Daemon JDK 17+, check criteria |
| CLI passes, IDE sync fails | Different Gradle JVM, offline mode, proxy, linked build | Compare IDE settings vs. terminal, reload model |
| IDE passes, CLI/CI tests fail | IDE JUnit runner skips Gradle `Test` options | Select Run tests using Gradle, inspect `tasks.test` |
| `GradleTestPolicyTest` fails in IDE | Missing `demo.test.mode` from Gradle Test task | Use Gradle runner or configure IDEA JUnit VM option |
| Changed `Run tests using Gradle` but test still uses JUnit | IDE remembers the old run config | Inspect/delete/recreate test run configuration |
| `Build Project` is green but `./gradlew build` is red | IDE only compiled or used its own builder | Run the proper Gradle `build`/`test` tasks |
| 0 JUnit tests discovered | Wrong `useJUnitPlatform`/engine/launcher/source path | Gradle `test --info`, dependency setup |
| `No tests found for given includes` | `--tests` filter has wrong class/method/suite | Use FQCN / proper test task |
| Java 17 code red in IDE though Gradle compiles | IDE Project SDK/language level/model not synced | Project Structure + Reload Gradle |
| "No matching toolchains found" | JDK 17 missing / provisioning unconfigured | `javaToolchains`, JDK installation/configuration |
| Two Gradle Daemons with different Java | Different Gradle runtime/JVM args | `./gradlew --status`, inspect daemon criteria |
| Test runs on JDK 21 despite Gradle JVM 17 | `Test.javaLauncher`/toolchain selects JDK 21 | Check `tasks.test.javaLauncher` |
| `run` prints different output from IDEA Main | Different Run config JRE/args/env/working directory | Compare `./gradlew run` vs. IDEA VM options |
| Gradle test is `UP-TO-DATE`, assertions don't appear to run | Inputs/outputs unchanged from previous run | Gutter Run as test, or `--rerun-tasks` when needed |
| Gradle build classpath lacks library seen by IDE editor | Dependency added only in IDE model | Declare in `dependencies`, sync |
| Test passes with direct JUnit, Gradle Test fails | Gradle filter/systemProp/fork settings or generated task | Read Test task config/reports |
| Slow Gradle sync | Network/caches/plugins/configuration-time work | `--info`, wrapper, offline/proxy/cache, build scripts |
| "Could not resolve plugin" during import | Plugin repository/network/offline | `pluginManagement.repositories`, proxy, reload |
| `Kotlin DSL script compilation error` in IDE | Mismatched Wrapper/embedded Kotlin/API version | Use Wrapper, sync, remove local Gradle override |
| "Permission denied gradlew" on Linux | Missing executable bit on Wrapper script | `chmod +x gradlew` and commit mode |
| IDE build skips generated sources | IntelliJ compiler ignores Gradle generator task | Delegate build to Gradle; register generator outputs properly |
| Breakpoint in test not hit | Debugging wrong process/test runner | Debug test worker/Application, not just Gradle script |
| Gradle console omits test `println` | Gradle Test captures stdout | `testLogging.showStandardStreams=true` when needed |
| Opened `src` folder instead of root | Failed to import Gradle model | Open root containing `settings.gradle.kts` |
| IntelliJ "offline mode" enabled | Dependency/plugin not yet cached | Disable offline or provision valid cache |

## 25. Step-by-Step Procedure for IDE vs. CLI Issues

**Step 1 — Establish the baseline:** at the project root run:

~~~bash
./gradlew --version
./gradlew javaToolchains
./gradlew clean test --stacktrace
~~~

If the CLI fails, fix the Gradle scripts, dependencies, or JDK first; do not blame the IDE.

**Step 2 — Verify the Gradle version:** the IDE Distribution must be the Wrapper, not an arbitrary Gradle installation.

**Step 3 — Verify JVMs:** compare IDE Gradle JVM, terminal `JAVA_HOME`, Gradle Daemon criteria, and the project Java toolchain. Do not change all four at once; change one variable and re-test.

**Step 4 — Verify the task:** `Build Project` may only compile; `:build`/`:test` from the Gradle tool window is the fair comparison against the CLI.

**Step 5 — Verify the runner:** check whether the Run Configuration type is `Gradle` or `JUnit`. Pick the Gradle runner when tests rely on Gradle task configuration.

**Step 6 — Verify the environment:** debug apps/tests checking JRE, `-D` flags, program args, environment variables, working directory, and test framework options.

**Step 7 — Verify outputs/reports:** check `build/reports/tests/test/index.html`, `build/test-results/test`, and Java compiler outputs; an IDEA JUnit report does not replace a Gradle report.

**Step 8 — Verify caches:** if only the IDE shows a stale model, reload Gradle first; do not bulk-delete cache directories. If a task reports `UP-TO-DATE`, that is not necessarily an error.

**Step 9 — Regression check:** re-run `./gradlew build` or its CI equivalent after making edits. Switching to the IDEA runner just to "turn it green" does not resolve a mismatch in the Gradle build.

## 26. Practice Exercises

### Exercise A — Comparing Gradle JVM and Toolchain

1. In the terminal: `java -version`, `./gradlew --version`, `./gradlew javaToolchains`.
2. Run `./gradlew showGradleRuntime --quiet`.
3. Note the Daemon JVM feature/home and Java 17 toolchain availability.
4. In IntelliJ, set Gradle JVM to another JDK **that is still compatible with the Wrapper**, reload, and run the diagnostic task.
5. Explain why `java.toolchain=17` in the buildscript remains the contract for `JavaCompile` even when the Daemon JDK changes.

Do not pick an arbitrary Java version unsupported by the Gradle Wrapper; consult the compatibility matrix.

### Exercise B — Comparing the Two Test Runners

1. Select **Run tests using: Gradle**.
2. Run `GradleTestPolicyTest.receivesGradleTestConfiguration` from the gutter.
3. Verify it passes and inspect the Gradle test results.
4. Switch to **Run tests using: IntelliJ IDEA**, ensuring the run configuration is recreated if the IDE remembers the old runner.
5. Re-run the test without setting the JVM property; explain why it fails due to `demo.test.mode` not being passed by the Gradle Test task into the IDE JVM.
6. Add `-Ddemo.test.mode=gradle-runner` to the IDEA JUnit run configuration and compare results.

### Exercise C — Build Project Is Not `build`

1. Execute **Build → Build Project**.
2. Check which IDE/Gradle tasks ran.
3. Run `./gradlew build`.
4. Compare the presence of test reports and JAR/distribution artifacts, and explain the lifecycle difference.

### Exercise D — Running a Single Test

~~~bash
./gradlew test --tests "demo.app.CalculatorTest.addsTwoIntegers"
~~~

Explain why `addsNegativeInteger` is not selected. Then use the gutter icon on the method and observe which runner the IDE uses.

### Exercise E — Test JVM Different from Daemon JVM

With JDK 21 installed:
1. Keep `java.toolchain=17`.
2. Customize `tasks.test.javaLauncher` to JDK 21 following Section 18.
3. Run `javaToolchains` and the test runtime diagnostic.
4. Explain why changing the IDE Gradle JVM **does not replace** configuring `Test.javaLauncher`.

## 27. Self-Check Questions

**1. What does the Gradle Wrapper pin?** The Gradle distribution/version; not the Java compiler version.

**2. Is the IDE Project SDK always the Gradle Daemon JVM?** No; there are also the Gradle JVM setting, Daemon criteria, and JVM selection rules.

**3. Does `java.toolchain=17` force the Daemon to use Java 17?** No; it configures compiler/test/Javadoc toolchains per the Gradle Java plugin.

**4. What JVM does Gradle 9.x require to run the Daemon?** JVM 17 or higher within the supported range of that exact Gradle version.

**5. Is `java -version` enough to determine the Gradle Daemon JVM?** No; use `./gradlew --version` / a diagnostic task and check Daemon criteria.

**6. Can selecting a Specified Gradle installation in the IDE differ from the Wrapper?** Yes, because it overrides the distribution specified by the repository.

**7. When changing `build.gradle.kts`, what should you do in IntelliJ?** Reload/Sync Gradle Project so the IDE imports the updated model.

**8. Does Build → Build Project automatically run JUnit tests and distribution tasks?** Not by default; it generally handles compilation, while Gradle `test`/`build` is needed for the full lifecycle.

**9. Does `Run tests using: IntelliJ IDEA` apply all Gradle `tasks.test` settings?** Not guaranteed; the JUnit runner uses a separate process/test configuration.

**10. Which JVM property does the policy test in the demo require?** `demo.test.mode=gradle-runner`, passed to the worker by the Gradle `Test` task.

**11. How do you run a single method via the CLI?** `./gradlew test --tests "demo.app.CalculatorTest.addsTwoIntegers"`.

**12. Why might the IDE re-run a test even when the Gradle task is up-to-date?** IntelliJ's Gradle Run-as-test option can force a rerun to show test results.

**13. Is `--rerun-tasks` a fix for IDE/Gradle mismatches?** No; it forces task execution without fixing differing runner/JVM configurations.

**14. Where can Daemon JVM criteria be stored?** `gradle/gradle-daemon-jvm.properties`, created via `updateDaemonJvm`.

**15. When criteria are applied, does `JAVA_HOME` still always govern the Daemon?** No; criteria take precedence according to Gradle docs.

**16. Where does running Gradle tests generate reports?** `build/reports/tests/test` and `build/test-results/test` per Test task defaults.

**17. Can a different test runner affect coverage or debugging?** Yes; runner integrations differ, so compare generated reports and options.

**18. Where does Eclipse Buildship choose the Gradle JDK?** Preferences → Gradle → Gradle JDK.

**19. Does VS Code Java Test Runner PASS prove Gradle `test` PASSES?** No; you must run the actual Gradle task.

**20. What is the standard for matching CI?** Same Wrapper, Gradle tasks, Java toolchain/test launcher, and environment inputs.

## 28. Pre-Commit / Support Checklist

- [ ] Gradle project imported from root containing `settings.gradle.kts`/Wrapper.
- [ ] IDE Distribution prefers Wrapper; `./gradlew --version` matches the IDE.
- [ ] Gradle JVM is compatible with the Wrapper and plugin versions.
- [ ] Project SDK is set appropriately for IDE indexing and source language level.
- [ ] Gradle Client/Daemon JVM is not confused with the Java toolchain.
- [ ] `java.toolchain` declares the proper compiler/test JDK in the Gradle buildscript.
- [ ] If using Daemon criteria, `gradle-daemon-jvm.properties` and provisioning are reviewed.
- [ ] No machine-specific absolute `org.gradle.java.home` paths committed.
- [ ] Java toolchain JDK is available (`javaToolchains`) or auto-provisioning is valid.
- [ ] Build and run using Gradle enabled when compiler/task graph fidelity is needed.
- [ ] Run tests using Gradle enabled when `Test` task system properties, filters, or fork settings are needed.
- [ ] Checked Run Configuration type (`Gradle` vs. `JUnit`), noting IDEA can remember runners per test.
- [ ] `Build Project` is not treated as equivalent to `./gradlew build`.
- [ ] `testImplementation`, JUnit engine/launcher, and `useJUnitPlatform` are complete.
- [ ] Tests contain real assertions; tested at least one intentional failure.
- [ ] Test reports and Gradle task outcomes are checked at the proper source.
- [ ] Debugging Java test workers/apps is distinguished from debugging Gradle scripts.
- [ ] IDE Gradle sync has refreshed the model after build script edits.
- [ ] IDE offline mode and proxy settings checked if dependency resolution fails.
- [ ] Gradle caches and IDE caches are not wiped indiscriminately to hide root causes.
- [ ] `./gradlew test`/`build` executed before concluding the source code is healthy.
- [ ] CI uses the Wrapper and matching JDK/toolchain without relying on local IDE defaults.

## 29. Official References

- [JetBrains — Gradle Settings](https://www.jetbrains.com/help/idea/gradle-settings.html): Gradle JVM, Distribution, Build and run using, Run tests using.
- [JetBrains — Gradle Projects](https://www.jetbrains.com/help/idea/work-with-gradle-projects.html): import/sync project, delegate build to IDEA, build vs. project model.
- [JetBrains — Testing in Gradle](https://www.jetbrains.com/help/idea/work-with-tests-in-gradle.html): Gradle vs. IDEA test runner, Choose per test, gutter tests, reports.
- [JetBrains — Gradle Run/Debug Configuration](https://www.jetbrains.com/help/idea/run-debug-gradle.html): Run as test, task/debug options.
- [JetBrains — Build Actions Overview](https://www.jetbrains.com/help/idea/build-overview.html): Build Project vs. Gradle `build` lifecycle.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): Java compiler/test launcher, IDE Gradle JVM setup, toolchain detection.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client vs. daemon, Daemon JVM criteria, `updateDaemonJvm` and precedence.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.java.home`, Gradle Java environment and properties.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): supported JVM/Gradle combinations.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): JUnit Platform, test filtering, reports.
- [Gradle — Command Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--tests`/`--rerun-tasks`, debugging task execution.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): distribution pinning and wrapper validation.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse, Gradle task execution vs. cache.
- [Eclipse Buildship — Gradle Integration for Eclipse](https://github.com/eclipse-buildship/buildship): Gradle project import and task support.
- [VS Code — Gradle for Java](https://github.com/microsoft/vscode-gradle): Gradle tasks, dependency views, and IDE integration.