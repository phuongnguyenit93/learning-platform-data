# Distinguishing the JVM Running Gradle, the Java Compiler, and the Test JVM

## 1. Why Does the Same Project Use Multiple Java Versions?

When a Gradle project uses Java 17, beginners often assume that running `java -version` and seeing 17 means every step uses JDK 17. In reality, a single build can simultaneously use:

1. **The JVM launching the Gradle client** — the JVM of the process invoking the Wrapper/CLI.
2. **The JVM executing the Gradle build/Daemon** — where Gradle configures the project, runs build logic, and executes many task actions.
3. **The JDK containing the Java compiler (`javac`)** — the JDK selected by `JavaCompile` to compile sources.
4. **The JVM running tests** — one or more **test worker processes** separately forked by the `Test` task.
5. In the case of `JavaExec`/`application.run`, there is also an independent **application JVM**.

This lesson focuses on the three main roles: **build JVM, compiler JDK, and test JVM**. However, it is important to recognize that the Gradle client and Gradle Daemon **can also use different JVMs**; ignoring this makes debugging `JAVA_HOME`/IDE issues very error-prone.

After this lesson, you will be able to:

- Identify exactly which JVM is responsible for running Gradle, the Java compiler, and the test worker.
- Distinguish `JAVA_HOME`, `org.gradle.java.home`, **Daemon JVM criteria**, Java toolchains, `sourceCompatibility`, `targetCompatibility`, and `options.release`.
- Configure a **Java 17 compiler**, a **Java 17 or 21 test JVM**, and a Gradle Daemon that can run on a different JDK when supported by the Gradle version.
- Run a Java 17 + JUnit Jupiter demo and read the signals proving which version each environment is using.
- Diagnose `UnsupportedClassVersionError`, `invalid source release`, `No matching toolchains found`, test worker launch failures, and IDE/CI discrepancies compared to local runs.
- Set up reproducible CI without relying on whatever `java`/`javac` happens to be on `PATH`.

**Core takeaway:** the version numbers used to **run Gradle**, **compile code**, and **execute tests** are three separate decisions. Configuring one does not automatically replace the other two.

## 2. Diagram of JVMs in a Build

```text
Terminal / CI / IDE
       |
       |  ./gradlew test
       v
Gradle Client JVM  (launched by JAVA_HOME, PATH, or IDE)
       |
       |  build request; connects to a compatible daemon
       v
Gradle Build / Daemon JVM  (runs settings, build scripts, plugins)
       |
       +---- JavaCompile task ------> JDK Compiler (javac)
       |                               Java toolchain / javaCompiler
       |                               produces .class, .jar ...
       |
       +---- Test task ------------> Forked Test JVM #1
       |                               JavaLauncher / javaLauncher
       |                               runs JUnit + code under test
       |                            -> Test JVM #2 (if parallel forks)
       |
       +---- JavaExec / run -------> Forked Application JVM
                                       separate javaLauncher if configured
```

**Process note:** Gradle may use the **Java Compiler API** or a compiler worker inside a managed process, rather than necessarily spawning a separate external `javac` process for every compilation. The term “compiler JDK” refers to the **selected compiler toolset/version**, not a promise that there is always a standalone `javac.exe` process.

Test workers are different: according to Gradle, the `Test` task runs tests in a **forked JVM separate from the build process**, which can use different memory, system properties, module args, and Java version from the Gradle Daemon.

### 2.1. Quick Comparison Table

| Role | Purpose | Typical selection mechanism | How to verify |
| --- | --- | --- | --- |
| Gradle Client JVM | Runs the CLI/Wrapper client | `JAVA_HOME`, `java` on `PATH`, IDE launcher | `./gradlew --version` with launcher info if the version supports it |
| Gradle Build/Daemon JVM | Runs Gradle, settings, plugins, task build logic | Daemon JVM criteria; `org.gradle.java.home`; defaults to inheriting environment/Tooling API | `./gradlew --version`; print `System.getProperty("java.home")` from a build task |
| Java compiler JDK | Compiles `.java` into `.class` | `java.toolchain` or `JavaCompile.javaCompiler` | `javaCompiler.get().metadata`, `--info`, `javaToolchains` |
| Test worker JVM | Runs JUnit/TestNG/tests | `Test.javaLauncher`, defaults to the project toolchain | Print `Runtime.version().feature()` inside the test; `Test` task logs |
| `JavaExec`/`run` JVM | Runs a Java program | `JavaExec.javaLauncher`, toolchain/application plugin | Print the Java version directly inside `main` |

**Do not conflate:** `java -version` in a terminal only shows the JVM of the `java` command found by the shell. It is **not proof** that the Gradle Daemon, `JavaCompile`, or `Test` uses the same JDK.

## 3. The JVM Running Gradle: Client and Daemon Can Differ

### 3.1. Client JVM

When you run:

```bash
./gradlew --version
```

the Wrapper script needs a Java runtime to start the Gradle client. In a normal shell, `JAVA_HOME` can point the Wrapper to a JDK; if it is unset, the `java` executable on `PATH` may be used. IDEs usually invoke Gradle through the Tooling API and have their own **Gradle JVM** setting.

Some newer Gradle versions display **Launcher JVM** and **Daemon JVM** separately in `--version`. Older Gradle versions may print only a single JVM line; in that case, check the daemon logs or a task that prints system properties **inside the build process**.

### 3.2. Build/Daemon JVM

The Gradle Daemon is a JVM process that typically stays alive between builds. It:

- Reads settings and build scripts, and executes plugin logic.
- Configures tasks/the task graph and many task actions.
- Uses JVM runtime/library APIs supported by the **current Gradle Wrapper** version.
- Can serve multiple builds if the Gradle version/JVM settings are compatible.

Therefore, **the JVM running Gradle must fall within the compatibility matrix of the Gradle version**, not just whatever version the application code targets.

For example, according to Gradle 9.9 documentation, the runtime for running Gradle requires Java **17–27**; however, other Gradle versions have different ranges. Gradle 8.x/7.x do not share the same compatibility matrix. **Always check the documentation for the actual Wrapper version** and do not treat this range as a permanent rule.

### 3.3. What Takes Precedence When Selecting the Daemon JVM?

With modern Gradle, there are three common paths:

1. **Daemon JVM criteria** in `gradle/gradle-daemon-jvm.properties`, configured via the `updateDaemonJvm` task. When present, it has **higher priority** than `JAVA_HOME` and `org.gradle.java.home`.
2. `org.gradle.java.home` in `gradle.properties` or the corresponding environment/IDE configuration, requesting a specific Java home for the daemon.
3. If no other option is specified, Gradle typically uses the JVM that launched the Client or a compatible Daemon from the current environment.

Example **only to understand the syntax**, do not copy arbitrary paths into a multi-OS repository:

```properties
org.gradle.java.home=/opt/jdks/jdk-17
```

This property **selects the Daemon JVM**; it does not force `JavaCompile` to use that JDK if the build declares a different toolchain. And the path `/opt/jdks/jdk-17` is only valid when that machine actually has a JDK at that location.

### 3.4. Daemon JVM Criteria

Gradle supports specifying a version requirement for the Daemon via:

```bash
./gradlew updateDaemonJvm --jvm-version=17
```

This command creates/updates the `gradle/gradle-daemon-jvm.properties` file. The development team can commit that file so the Daemon JVM is determined by criteria rather than depending on each laptop. Depending on the Gradle version, when the task generates download URLs for multiple platforms, configured **toolchain download repositories/resolvers** may be required; a matching JDK may also need to be pre-installed.

**Different from `java.toolchain`:** Daemon JVM criteria control **the JVM running Gradle**, which does not mean project Java sources are compiled with that JDK. A build can pin the **Gradle Daemon to Java 17**, compile with **Java compiler 21**, and run tests on JVM 17/21 if the Wrapper/plugins support it. Likewise, a Java 21 Daemon can still compile using toolchain 17.

**Security note:** The Daemon executes build plugins/scripts; only run plugins/build scripts from trusted sources. Keep the Gradle Wrapper, daemon criteria, and toolchains within supported compatibility ranges.

## 4. Java Compiler: `java.toolchain` Is Not `JAVA_HOME`

The Java plugin provides Java toolchains to select **the JDK used for compiling, testing, and javadoc**. In `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Then the `compileJava` task typically uses **the Java 17 toolchain compiler**; `compileTestJava` also inherits this default toolchain. The `Test` and `Javadoc` tasks are bound to the toolchain by default by the Java plugin unless overridden.

**What does NOT happen:**

- The `java.toolchain` block **does not switch the JVM running the Gradle Daemon to Java 17**.
- It does not modify the shell's `JAVA_HOME` or `PATH`.
- It does not force Gradle to install a toolchain from the network if no **toolchain download repository/resolver** is configured.
- It does not make Java 21 code compatible with Java 17 if unsupported APIs/language features are used.

### 4.1. Where Does Gradle Find Toolchains?

Gradle has an **auto-detection** mechanism for JDKs/JREs from common locations: `JAVA_HOME`, OS install locations, SDKMAN!, IDEs, and supported JDK managers. You can also declare additional sources:

```properties
org.gradle.java.installations.fromEnv=JDK17,JDK21
```

This is a setting in `gradle.properties`. The environment variables `JDK17` and `JDK21` **must point to real installation directories** on the machine/CI; otherwise, Gradle may warn and ignore them. There is also `org.gradle.java.installations.paths` to specify explicit paths, though personal machine paths should not be hardcoded in a multi-OS repository.

List the toolchains Gradle detects:

```bash
./gradlew -q javaToolchains
```

This report shows **available installations**, Java version/vendor/location, and whether they can provide a compiler/launcher. **It does not prove on its own** which toolchain a specific task selected; you must inspect `JavaCompile.javaCompiler` or `Test.javaLauncher` for that task.

If a required JDK is missing, Gradle can auto-provision it **only when toolchain download repositories are configured** (usually via a resolver plugin). From Gradle 8 onward, do not assume “automatic download of any JDK” happens solely from `languageVersion`. Without a resolver or a matching JDK, Gradle typically reports **No matching toolchains found**.

### 4.2. Toolchain Specifications Have Multiple Criteria

Beyond version:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
        vendor.set(JvmVendorSpec.ADOPTIUM)
    }
}
```

This is an **intentional choice**, only to be used if the project needs a specific vendor and that JDK is available/provisionable. Specifying a vendor can reduce differences between developers and CI, but it will also cause builds to fail on machines lacking that vendor. You cannot request only a vendor while omitting `languageVersion` in a constrained toolchain specification (modern Gradle treats a spec missing a version as invalid).

Java toolchains can also distinguish JVM implementations, such as HotSpot/OpenJ9; however, most Java applications do not need to lock down that detail.

## 5. `--release` Differs from Compiler Version and Source/Target Compatibility

Three different questions:

1. **Which compiler JDK is used?** → `java.toolchain`/`javaCompiler`.
2. **Which Java syntax is the source code allowed to use?** → `--release` or `sourceCompatibility`.
3. **Which JVM version can the bytecode run on, and which Java APIs may it call?** → `--release` is the strictest choice when cross-compiling.

Example using JDK 21 to build code that still needs to run on Java 17:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

**Expected outcome:** Gradle selects the JDK 21 compiler; `javac --release 17` restricts syntax, bytecode, and **public JDK APIs** to Java 17. This allows compiling Java 17-compatible code on a machine with a newer compiler. Real runtime tests on a **true JVM 17** are still required to ensure the application and dependency graph are compatible.

If you only set:

```kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
```

the compiler may still be JDK 21 if that is the selected compiler; generating target 17 bytecode **does not automatically block every reference to APIs that only exist in Java 21**. Therefore, `options.release.set(17)` is a much more reliable way to restrict Java standard APIs.

**Limitation of `--release`:** it controls **JDK APIs and source/bytecode compatibility**, not whether every third-party library on the compile classpath runs on Java 17; a separate library could still have been compiled with Java 21. You must control dependency variants/JVM attributes and run real runtime tests.

### 5.1. Class-File Major Version Table

| Java target | `.class` major version |
| --- | ---: |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

When JVM 17 tries to load a major 65 class file, you typically see:

```text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
```

Having Gradle run with JDK compiler 21 does not mean the compiled artifact must have major 65: with `--release 17`, the bytecode typically has **major 61**. To inspect a built file, use `javap -verbose` as shown in the verification section.

## 6. Test JVM: Always Check `Test.javaLauncher`

The Java plugin's `Test` task does not run JUnit directly inside the Gradle Daemon JVM. It **forks** a separate Java process. By default, the Java plugin wires the launcher to the **project toolchain**. However, you can override it per task:

```kotlin
tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    })
}
```

This is an **alternative configuration snippet** that only works when the `test` task, Java toolchain service, and a Java 21 runtime are available. When code is compiled with Java 17, running tests on Java 21 is generally possible, but that **does not prove** the product will run on Java 17 in production.

**Important:** test classes also need to be compiled. The Java plugin defaults to compiling `src/test/java` with the project's Java toolchain. A Java 21 test worker can run Java 17 test bytecode; conversely, a Java 17 test JVM **cannot** run test classes compiled for Java 21.

### 6.1. Settings That Apply Only to the Test Worker

`Test` has settings such as:

- `javaLauncher`: which JDK's Java executable to use.
- `maxHeapSize` / `minHeapSize`: heap for the test process; **does not change** the daemon's `org.gradle.jvmargs`.
- `jvmArgs(...)`: JVM flags for the test worker (e.g., `--add-opens` when needed).
- `systemProperty("key", "value")`: passes a system property **into the test JVM**, not necessarily into the Gradle Daemon.
- `maxParallelForks`: number of test worker processes that can run concurrently.
- `forkEvery`: maximum number of test classes per worker before spawning another process.
- `testLogging.showStandardStreams`: allows seeing `System.out` from tests in the Gradle console.

Configuration:

```kotlin
tasks.named<Test>("test") {
    maxHeapSize = "1g"
    maxParallelForks = 2
    systemProperty("app.profile", "test")
    testLogging {
        showStandardStreams = true
    }
}
```

This is a **standalone snippet**; do not paste a duplicate block if `test` is already defined in the section 7 demo—merge the options into a single block. When running multiple tests in parallel, design test data/databases/files to avoid race conditions. JVM arguments affect the test worker, not the compiler or the CLI client.

### 6.2. Why Can `System.getProperty("java.version")` Sometimes Be Misleading?

If a unit test prints:

```java
System.out.println(System.getProperty("java.version"));
```

it reports the version of **the JVM actually executing the test**, not the compiler JDK, not the CLI launcher, and not the `Gradle Daemon JVM`. Placing a similar line inside a task's `doLast` reports the **build JVM**; the same API runs in a different process, so the value can differ.

## 7. Standalone Demo: Compile with JDK 17, Test on JDK 17 or 21

This is a **Gradle Kotlin DSL + Java 17 + JUnit Jupiter** example capable of verifying the **build JVM**, **compiler JDK**, and **test worker JVM**. The default configuration only requires JDK 17; if you want to try another version, install JDK 21 or configure toolchain provisioning.

Requirements: a Gradle Wrapper compatible with the JDK running Gradle and Java 17, access to Maven Central on the first run to resolve JUnit, and the Gradle Java plugin. No extra Gradle plugins beyond the core Java plugin are needed.

### 7.1. Structure

```text
java-jvm-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── src/
    ├── main/java/example/Greeting.java
    └── test/java/example/GreetingTest.java
```

Use the Wrapper committed in the repository. When creating a brand-new directory, you may need a temporarily installed Gradle to run `gradle wrapper` once; thereafter, use `./gradlew`/`.\gradlew.bat` to keep the version consistent.

`settings.gradle.kts`:

```kotlin
rootProject.name = "java-jvm-lab"
```

### 7.2. Complete `build.gradle.kts`

```kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    // JDK used for compiling; also used by default for tests.
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

// Restrict syntax, bytecode, and Java APIs to Java 17.
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

// Use -PtestJavaVersion=21 to switch only the test worker to JDK 21.
val testJavaVersion = providers.gradleProperty("testJavaVersion")
    .map { it.toInt() }
    .orElse(17)

tasks.named<Test>("test") {
    useJUnitPlatform()

    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(
            testJavaVersion.map { JavaLanguageVersion.of(it) }
        )
    })

    // The test verifies itself that it actually runs on the requested JDK.
    systemProperty("expected.test.java", testJavaVersion.get().toString())

    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}

// Runs in the JVM actually executing the Gradle build/task action.
tasks.register("reportBuildJvm") {
    group = "verification"
    doLast {
        println("GRADLE_BUILD_JVM_MAJOR=" + Runtime.version().feature())
        println("GRADLE_BUILD_JAVA_HOME=" + System.getProperty("java.home"))
    }
}

// Prints the selected compiler. Because this is a task action, if the task
// is UP-TO-DATE, this doFirst output will not appear.
tasks.named<JavaCompile>("compileJava") {
    doFirst {
        val jdk = javaCompiler.get().metadata
        println("COMPILER_JDK_MAJOR=" + jdk.languageVersion.asInt())
        println("COMPILER_INSTALLATION=" + jdk.installationPath.asFile)
    }
}
```

**Explanation of each group:**

1. `java.toolchain=17` selects the JDK 17 compiler and the default Java 17 launcher for Java-plugin test tasks.
2. `options.release=17` constrains the Java language/API/bytecode; using both makes the **selected JDK** and the **allowed output Java level** explicit.
3. `testJavaVersion` is an optional Gradle property, defaulting to 17. It **does not change the compiler toolchain**.
4. `Test.javaLauncher` uses a provider from `javaToolchains.launcherFor` instead of hardcoding `C:/Program Files/Java/.../java.exe`.
5. `systemProperty("expected.test.java", ...)` goes into the **test JVM**. The test reads it to verify its own runtime version.
6. `reportBuildJvm` prints only the version of **the JVM running the task action**, without claiming it is the compiler/test worker.
7. `compileJava.doFirst` reveals compiler metadata. When `compileJava` is already `UP-TO-DATE`, `doFirst` does not execute; use `--rerun-tasks` or modify sources if you need to observe it.
8. JUnit Jupiter is an **external test library**; `mavenCentral()` resolves test dependencies and has nothing to do with JDK selection or the Gradle Wrapper.

**Why not run `java -version` inside `build.gradle.kts`?** The shell executable can differ from the Java compiler service chosen by Gradle; running external commands during configuration hurts build reproducibility, breaks configuration cache friendliness, and obscures toolchain selection.

### 7.3. `src/main/java/example/Greeting.java`

```java
package example;

import java.util.Locale;

public final class Greeting {
    private Greeting() {
    }

    public static String shout(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
```

The code uses only the Java standard library, requiring no external dependencies. `Locale.ROOT` ensures uppercasing does not depend on the runner machine's locale.

### 7.4. `src/test/java/example/GreetingTest.java`

```java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {

    @Test
    void runsOnRequestedJvm() {
        int actual = Runtime.version().feature();
        int expected = Integer.parseInt(
            System.getProperty("expected.test.java")
        );

        System.out.println("TEST_JVM_MAJOR=" + actual);
        assertEquals(expected, actual);
        assertEquals("HELLO", Greeting.shout("hello"));
    }
}
```

`Runtime.version().feature()` runs inside the **test worker** and returns the Java major version (17, 21, etc.). `assertEquals` fails the task if the worker is not using the configured version. Thus, the demo not only prints information but also **verifies correctness**.

### 7.5. Running on Linux/macOS

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew -q reportBuildJvm
./gradlew --rerun-tasks compileJava test
```

If the build process runs on JDK 17, `reportBuildJvm` prints a line:

```text
GRADLE_BUILD_JVM_MAJOR=17
```

The `GRADLE_BUILD_JAVA_HOME=...` line is an actual machine path, so there is no fixed output across environments.

When `compileJava` executes, the action prints:

```text
COMPILER_JDK_MAJOR=17
```

The `COMPILER_INSTALLATION=...` path also varies by machine and vendor.

The test worker prints:

```text
TEST_JVM_MAJOR=17
```

This line usually appears inside the test's `STANDARD_OUT` section in the console because `showStandardStreams = true`; **the entire Gradle log is not just those three lines**. When JUnit tests pass, Gradle may display the test method name and `BUILD SUCCESSFUL`. Different Gradle versions/console modes may format logs differently.

**When the build JVM is not Java 17:** if the Gradle Daemon runs on Java 21, the first line will be `GRADLE_BUILD_JVM_MAJOR=21`, while the compiler still prints 17 and the default test worker still prints 17. This is direct proof that the three roles are independent.

### 7.6. Running on Windows PowerShell

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat -q reportBuildJvm
.\gradlew.bat --rerun-tasks compileJava test
```

The expected major values under the default configuration remain compiler 17 and test JVM 17, provided Gradle finds a Java 17 toolchain. `JAVA_HOME` and `COMPILER_INSTALLATION` may use `\` on Windows; do not assert correctness based on fixed slashes/paths.

### 7.7. Intentionally Switching **Only the Test JVM** to Java 21

If `javaToolchains` already lists a compatible JDK/JRE 21, run:

```bash
./gradlew --rerun-tasks test -PtestJavaVersion=21
```

PowerShell:

```powershell
.\gradlew.bat --rerun-tasks test -PtestJavaVersion=21
```

When a Java 21 toolchain is available, the test worker prints:

```text
TEST_JVM_MAJOR=21
```

**What does NOT change:**

- `compileJava`/`compileTestJava` still use the **Java 17 compiler** per the project toolchain.
- `options.release=17` still targets Java 17 bytecode/APIs.
- The Gradle Daemon JVM does not automatically switch to Java 21 just because `-PtestJavaVersion=21` was passed.
- Project dependencies and JUnit versions do not change automatically.
- The test runner may behave differently between Java 17 and 21 due to reflection, modules, VM flags, native libs, or third-party dependencies.

If only JDK 17 is present and no toolchain resolver is configured, the command will fail with an error like **No matching toolchains found for requested specification: Java 21**. That is an **environment/toolchain availability error**, not proof that `Test.javaLauncher` has no effect.

### 7.8. Verifying the Compiler and Bytecode

After a successful compilation:

```bash
javap -verbose build/classes/java/main/example/Greeting.class
```

Look for the line:

```text
major version: 61
```

Because of `--release 17`, Java 17 bytecode has major version 61. If `javap` is invoked from the PATH of an overly old JDK, the tool may not understand the newer class format; use `javap` from JDK 17+.

PowerShell can filter the line:

```powershell
javap -verbose build\classes\java\main\example\Greeting.class |
    Select-String "major version"
```

This is a **multiline PowerShell command with a pipe**, not a Bash command separator. If you prefer something simpler, write it on a single line.

**Key point:** major 61 only proves the class file is compatible in **bytecode format** with Java 17; running tests on a real Java 17 JVM is still needed to catch missing classes, native dependencies, reflection flags, or logic bugs.

## 8. Groovy DSL Equivalent

If the project uses `build.gradle` instead of `build.gradle.kts`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

tasks.named('test', Test) {
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This snippet **specifically illustrates how to set the toolchain/launcher**, not a complete `build.gradle`: to run JUnit, you must declare `repositories`, JUnit dependencies, and test sources as in the demo; if JDK 21 is not installed, set the test launcher back to 17.

**Both DSLs share the same model:** Java toolchain for the compiler/default tasks, `JavaCompile.options.release` for the Java API/bytecode target, and `Test.javaLauncher` to override the test execution JVM. Do not keep both `build.gradle` and `build.gradle.kts` in the same project just to configure things twice.

## 9. Compiling with Java 21 but Testing on Java 17: When Is It Impossible?

Suppose a project has:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

and no `options.release.set(17)`. When compiling, the Java 21 compiler defaults to producing major 65 bytecode or using APIs exclusive to Java 21. If you try to run a Java 17 test worker, JVM 17 **cannot load major 65 classes**; you may see `UnsupportedClassVersionError` before any test method is invoked.

A valid setup for **cross-compilation** when a JDK 21 toolchain is configured:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
```

This is a **replacement build configuration snippet**; do not paste it on top of the section 7 demo block. The compiler runs JDK 21 but emits Java 17 target code, and the test JVM runs Java 17 for real verification. Only use this when both JDK 17 and JDK 21 are installed/resolvable.

**Do not assume `--release` fixes third-party dependencies:** if the test classpath contains a library compiled with Java 21, the Java 17 test JVM can still fail because of that library. Gradle dependency variant metadata and runtime tests must cover the entire graph.

## 10. The `JavaExec`/`application.run` JVM Is Also Independent

The `Test` task is not the same as `run`. A Java application typically has a separate `JavaExec` task to run `main`. You can set its launcher independently:

```kotlin
// Snippet for projects applying the application plugin.
tasks.named<JavaExec>("run") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
```

The project needs the `application` plugin + `mainClass` configured for the `run` task to work. This `JavaExec` task uses the Java 17 launcher without forcing the test worker or Gradle Daemon to change along with it.

**Note when debugging integration tests:** if test code spawns `java` itself via `ProcessBuilder("java", ...)` without wiring it to a toolchain, that child process may fall back to the test worker/environment PATH. That differs from the `Test.javaLauncher` selected by Gradle. Configure the executable path from `JavaToolchainService.launcherFor` when the task supports a Provider, instead of relying on an implicit shell path.

## 11. `JAVA_HOME`, `PATH`, and IDEs: How They Cause Mismatches

### 11.1. `JAVA_HOME` Does Not Necessarily Equal `java` on PATH

Linux/macOS:

```bash
echo "$JAVA_HOME"
java -version
javac -version
./gradlew --version
```

Windows PowerShell:

```powershell
$env:JAVA_HOME
java -version
javac -version
.\gradlew.bat --version
```

Three different values can appear: `java`/`javac` are resolved via `PATH`, whereas the Wrapper may prefer `JAVA_HOME` to start the client. The Gradle Daemon may in turn be pinned by criteria/properties. Meanwhile, `JavaCompile` and `Test` follow the explicit toolchain. Therefore, **a single `java -version` command cannot verify the entire build**.

### 11.2. IDE Gradle JVM Differs from Project SDK

In IntelliJ IDEA, `Project SDK`, `Language level`, `Gradle JVM`, and **Run/Debug** configurations do not necessarily match. The IDE can invoke Gradle with JVM 21 while sources are compiled with Gradle toolchain 17. An IDE Run/Debug configuration can choose a different JVM from Gradle's `Test` task.

To compare local vs. CI:

1. Check **Gradle JVM** in IDE settings.
2. Run `./gradlew --version` in a terminal in the same project.
3. Read `reportBuildJvm` to identify the build process JVM.
4. Check `javaToolchains` and compiler metadata/task output.
5. Confirm whether tests are running through the **Gradle Test task** or the IDE-native test runner.
6. Compare the actual JUnit JVM via a test printing `Runtime.version().feature()`.

In Eclipse/Buildship, the idea is similar: the IDE's Gradle JDK can differ from the JRE/JDK used by a run configuration to execute code.

### 11.3. Daemon Reuse and `--stop`

Gradle can reuse an existing daemon if the JVM/Gradle version and flags are compatible. Changing `JAVA_HOME` after a build does not turn a running daemon into a different JDK; Gradle selects a matching daemon or starts a new one according to criteria.

When investigating a stale daemon after environment changes:

```bash
./gradlew --status
./gradlew --stop
./gradlew --version
```

`--stop` halts daemons managed by that Gradle version; it **does not fix** toolchain selection, `options.release`, or test launchers. Do not use it as a blanket fix for every compilation/test error.

## 12. Multi-Project Builds: Each Module and Task Can Need a Different JVM

A build containing `:legacy-api`, `:server`, and `:integration-tests` can have different requirements:

| Project/task | Build JVM | Compiler | Test JVM | Purpose |
| --- | --- | --- | --- | --- |
| `:legacy-api:compileJava` | Shared Gradle JVM | JDK 17, `--release 11` | Not applicable | Library still supporting Java 11 |
| `:server:compileJava` | Shared Gradle JVM | JDK 21, `--release 21` | Not applicable | Application requiring Java 21 |
| `:legacy-api:test` | Shared Gradle JVM | Test bytecode per target | JVM 11 or 17 | Compatibility verification |
| `:server:test` | Shared Gradle JVM | Test bytecode per target | JVM 21 | Running Java 21 code |
| `:integration-tests:test` | Shared Gradle JVM | Per test sources | JVM 21 | Integration environment |

This is a **design table**, not output from running the demo. The Gradle JVM is shared for configuring/running build logic across projects in the same build, while each project or task can choose a different toolchain.

Declare settings in the proper scope instead of forcing all subprojects:

```kotlin
// :legacy-api/build.gradle.kts
plugins { `java-library` }

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}
```

In this example, the JDK 17 compiler can cross-compile Java 11 code using `--release 11`. If tests genuinely must run on Java 11, configure `Test.javaLauncher=11` and ensure **test dependencies** also support Java 11. Do not treat major 55 bytecode as sufficient proof that the application runs properly on JRE 11.

**Toolchains do not automatically handle every compiler plugin:** Kotlin/Android/Scala/Groovy have their own plugins and tasks; check each plugin's version documentation to see how toolchain integration and JVM target semantics work. This lesson focuses on the Java plugin and `JavaCompile`/`Test`.

## 13. When a Toolchain Is Missing, Does Gradle Automatically Download a JDK?

**Not always.** Gradle:

1. Examines the toolchain specification for languageVersion/vendor/implementation.
2. Searches auto-detected installations and custom paths.
3. Selects a matching installation according to precedence rules.
4. If none is found, it can download a JDK **only if toolchain download repositories/resolvers are configured**.
5. If there is no match and no download resolver, it reports an error; it does not assume `JAVA_HOME` holds the desired JDK version.

Since Gradle 8.x, builds commonly use **toolchain resolver plugins** in settings, such as the Foojay resolver documented by Gradle. Exact configuration depends on the plugin/Gradle Wrapper version; avoid copying an incompatible resolver plugin version.

Sample snippet **only to show placement**; choose the actual plugin and version according to your environment's documentation:

```kotlin
// settings.gradle.kts, placed alongside pluginManagement if present.
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}
```

The plugin ID above is the Foojay resolver plugin used in Gradle guides; **the version in the illustrative snippet must be checked against the Plugin Portal/Gradle compatibility**, not adopted blindly. In projects requiring reproducibility and security, prefer an organization-approved version and audit the JDK download source.

If CI forbids downloading JDKs, pre-install the required JDK versions and use `javaToolchains` to confirm detection. For instance, install JDK 17 and JDK 21 and set `org.gradle.java.installations.fromEnv=JDK17,JDK21` when auto-detection does not pick them up.

## 14. Common Errors and How to Identify the Wrong JVM

### 14.1. `UnsupportedClassVersionError`

Symptom:

```text
java.lang.UnsupportedClassVersionError: ...
class file version 65.0, this runtime only recognizes up to 61.0
```

Interpretation: a class compiled for Java 21 (major 65) is being loaded into a Java 17 JVM (which only supports up to major 61). Identify **which process is loading the class**:

- Occurs during Gradle startup/plugin loading ⇒ the **Build JVM** may be too old for Gradle/the plugin.
- Occurs in `Test` ⇒ the **Test worker JVM** is too old for the test/application/dependency class.
- Occurs during `run` ⇒ the **Application JVM** is too old.

The fix is not always changing `java.toolchain`: if the test worker needs Java 21, adjust `Test.javaLauncher`; if the artifact must support Java 17, recompile with `--release 17`, ensure all dependencies are compatible, and test on Java 17.

### 14.2. `invalid source release: 21` or `release version 21 not supported`

The task is using a compiler too old to understand Java 21, or `--release` is incompatible with the compiler JDK. Inspect `JavaCompile.javaCompiler` and `options.release`. A Java 17 compiler **cannot** emit Java 21 bytecode just by setting `targetCompatibility=21`. You need a corresponding Java 21 compiler while checking Wrapper/plugin compatibility.

### 14.3. `No matching toolchains found`

Gradle cannot find a JDK/JRE satisfying the specification, or no download resolver is configured. Run `./gradlew -q javaToolchains`, and check vendor/version/installation paths and settings toolchain resolvers. **Do not jump to upgrading the Gradle Daemon JDK**; a Java 17 daemon can still request a Java 21 compiler.

### 14.4. Test Worker Process Fails to Start

Various causes:

- `Test.javaLauncher` points to a non-existent/incompatible runtime.
- Invalid Test JVM args, such as wrong `--add-opens` or flags unsupported on the target Java version.
- Heap size too large or worker exceeding resources.
- Missing test framework/launcher on `testRuntimeClasspath`.
- Runtime incompatible with test class bytecode.

Check `--info` or `--stacktrace`, test results, and JavaLauncher metadata. Do not confuse a Java executable launch error with a JUnit assertion failure — they happen at two different stages.

### 14.5. `No tests found` or `NO-SOURCE` Task

If `src/test/java` is empty/at the wrong path, or `Test` lacks proper source set/framework configuration, the task may skip or find no tests. That is **not** proof that tests ran on the right JDK. In the demo, the assertion and `TEST_JVM_MAJOR` appear only when the test actually runs.

### 14.6. CI and IDE Produce Different Results

Causes can include: Gradle Daemon JVM settings, toolchain availability/vendor, plugin version, Gradle Wrapper, IDE-native test runner, `JAVA_HOME`, `PATH`, and CI-provided JDKs. The fix is to **pin toolchains and runner requirements in build configuration**, then test on a clean runner rather than changing one environment variable and hoping every task follows.

## 15. Step-by-Step Diagnostic Workflow

**Step 1 — identify the Gradle Wrapper version.**

```bash
./gradlew --version
```

Check the Gradle/Java compatibility matrix; if the Wrapper cannot run on the current JDK, fix the Gradle runtime before investigating the compiler/tests.

**Step 2 — identify the JVM executing the build.**

```bash
./gradlew -q reportBuildJvm
```

In the demo, this task prints `GRADLE_BUILD_JVM_MAJOR` and `GRADLE_BUILD_JAVA_HOME`; that is direct evidence from the **task action process**, not the shell's `java -version`.

**Step 3 — list JDKs Gradle can choose from.**

```bash
./gradlew -q javaToolchains
```

Read Java version, vendor, installation path, and valid/invalid status. If Java 21 is requested but only Java 17 is present, install/provision 21.

**Step 4 — inspect the actual compiler.**

```bash
./gradlew --rerun-tasks compileJava --info
```

In the demo, `COMPILER_JDK_MAJOR=17` from compiler metadata appears when the task executes. `--info` can add compiler/toolchain details, though log formats vary across Gradle versions.

**Step 5 — inspect the actual test worker.**

```bash
./gradlew --rerun-tasks test
```

In the demo, `TEST_JVM_MAJOR=17` accompanies the JUnit assertion. To try Java 21:

```bash
./gradlew --rerun-tasks test -PtestJavaVersion=21
```

If tests do not run, resolve `NO-SOURCE`/JUnit configuration issues before considering JVM selection verified.

**Step 6 — verify class-file version and Java APIs.**

```bash
javap -verbose build/classes/java/main/example/Greeting.class
```

Look for `major version: 61` for `--release 17`. Run tests on the lowest Java target supported by the product, because a valid bytecode version alone does not prove runtime compatibility.

**Step 7 — check IDE/CI.** Compare Gradle JVM, Wrapper, toolchains, test tasks, `JAVA_HOME`, and Java installations. Separate **Gradle runtime**, **compiler**, **test worker**, and **classpath/dependency** errors into distinct buckets.

**Step 8 — protect reproducibility.** Commit the Wrapper, `build.gradle.kts`, and Daemon JVM criteria if used; document toolchain JDK versions/vendors, maintain a CI matrix for target runtimes, and check test failures. Never hardcode absolute paths or rely on IDE GUI settings to rescue CLI builds.

## 16. Quick Troubleshooting Table

| Symptom | Role to check first | Right direction to fix |
| --- | --- | --- |
| Gradle fails to start on a newly installed JDK | Client/Daemon JVM vs. Gradle Wrapper support | Use a JVM supported by the Wrapper or upgrade the Wrapper |
| `./gradlew --version` reports Java 21 but `compileJava` uses 17 | Daemon vs. compiler | This can be **correct** if `java.toolchain=17` |
| `java -version` reports 21, tests print 17 | Shell vs. `Test.javaLauncher` | This can be **correct** if the test launcher is 17 |
| `javaToolchains` lists JDK 21 but compile still uses 17 | Availability vs. selection | Inspect `JavaCompile.javaCompiler` and the toolchain spec |
| `UnsupportedClassVersionError` during tests | Test runtime older than class bytecode/dependency | Configure a compatible launcher or rebuild with the right target |
| Compiler reports `invalid source release: 21` | Compiler JDK does not support Java 21 | Select a valid Java 21 compiler |
| `options.release=17` but test JVM=21 | Compile target vs. runtime | Can be valid; still test on Java 17 if 17 is supported |
| `sourceCompatibility=17` but Java 21 API fails on Java 17 | Source/target do not fully restrict APIs | Use `--release 17` and test on runtime 17 |
| `No matching toolchains found` | Toolchain installation/resolver | Install the right JDK version/vendor or configure a resolver |
| Tests are `UP-TO-DATE`, not printing JVM | Gradle task actions did not run | Use `--rerun-tasks test` or change a valid input |
| Test task `NO-SOURCE` | Missing test classes/source set | Place tests properly in `src/test/java` with framework setup |
| Test heap/flags differ from expectations | Test worker config | Set `maxHeapSize`/`jvmArgs` on `Test`, not `org.gradle.jvmargs` |
| Gradle daemon OOM | Build JVM config | Check `org.gradle.jvmargs`; not `Test.maxHeapSize` |
| `:app:run` uses a different Java from tests | JavaExec vs. Test launcher | Declare `JavaExec.javaLauncher` separately |
| IDE behaves differently from CLI | Gradle JVM/IDE runner vs. toolchains | Compare settings, Gradle Test runner, Wrapper, and test Java |
| Java 17 classes run on Java 21 but not vice versa | JVM bytecode backward compatibility | Compile to the right target and test on the minimum runtime |
| CI runs tests on a different JDK than laptop | Different installations/daemon criteria | Pin versions/toolchains, inspect `javaToolchains`, run a matrix |
| Different JDK vendors cause native/crypto bugs | Toolchain vendor/runtime differences | Consider vendor criteria and CI coverage |

## 17. A Verifiable CI Strategy Pattern

For a library promising Java 17 support while the development team runs Gradle on JDK 21:

- **Gradle Daemon JVM:** a JDK within the Gradle Wrapper compatibility matrix (can be 21), specified via Daemon criteria or CI.
- **Compiler:** JDK 17 or a newer JDK combined with `--release 17` to guarantee the class target.
- **Minimum unit tests:** run on a **real JVM 17** to catch API/bytecode incompatibilities.
- **Runtime matrix:** additionally run the same test suite on Java 21 to catch behavioral differences.
- **Toolchain provisioning:** pre-install JDK 17/21 on CI or configure a resolver with a trusted JDK source.
- **Dependencies:** ensure the JUnit launcher/`testRuntimeClasspath` and third-party libraries match the target runtimes.
- **Build reproducibility:** use the Wrapper, pinned versions, plugin compatibility checks, and Gradle dependency verification when needed.

Test commands on a runner with all required JDKs:

```bash
./gradlew --rerun-tasks test -PtestJavaVersion=17
./gradlew --rerun-tasks test -PtestJavaVersion=21
```

Both invocations run the same test code on two target JVMs without creating a separate task or JUnit configuration. On CI, use **two separate jobs/matrix entries** if you want independent results and want to avoid cache/task output confusion.

**Do not test only on the newest JVM:** a Java 17 library can pass cleanly on Java 21 even while calling an API absent from Java 17 if the compiler/target was not properly constrained. Testing on the **minimum supported runtime** is a separate acceptance criterion.

## 18. Self-Check Questions

1. **With `JAVA_HOME` set to Java 21 and `java.toolchain=17`, which compiler does `compileJava` use?** Typically JDK 17 if Gradle finds a matching toolchain; `JAVA_HOME` may affect the client/build JVM, but it does not override a declared toolchain.
2. **`java -version` in the terminal prints 17, tests print 21: is that a contradiction?** No. The test worker uses `Test.javaLauncher`, which can select Java 21.
3. **Can a Gradle Daemon running Java 17 compile using Java 21?** Yes, if the Gradle Wrapper/toolchain supports it and a Java 21 compiler is available.
4. **Does `sourceCompatibility=17` guarantee no Java 21 APIs are used?** No. `options.release=17` protects standard JDK API compatibility much better.
5. **Does `--release 17` automatically download JDK 17?** No. It configures the selected compiler; that compiler can be a newer JDK.
6. **Do tests run inside the Daemon?** Standard `Test` tasks fork a separate worker JVM rather than running JUnit directly inside the Gradle Daemon.
7. **Does `javaToolchains` listing JDK 21 mean `Test` is already using 21?** No. You must inspect `Test.javaLauncher` or print the version inside the test.
8. **Can `Test.maxHeapSize` increase the Gradle Daemon heap?** No. The Daemon uses `org.gradle.jvmargs`/its own settings.
9. **If `compileJava` has outcome `UP-TO-DATE` and doesn't print the compiler version, is the compiler JDK missing?** No. The task action was skipped; use `--rerun-tasks` to observe it.
10. **Is JDK 21 compiler + `--release 17` + Java 17 test JVM a valid model?** Yes, when all sources/dependencies/Gradle/toolchain support are compatible.
11. **If a machine only has JDK 17 but a task requests test JVM 21, will Gradle definitely download it?** No. Configured toolchain download repositories/resolvers or a pre-installed JDK 21 are required.
12. **Why might daemon criteria prevent `JAVA_HOME` from deciding the build JVM?** Because Gradle gives Daemon JVM criteria higher precedence when the configuration file is active.

## 19. Pre-CI Checklist

- [ ] Use a pinned Gradle Wrapper and check its exact Java compatibility matrix.
- [ ] Identify the client/Gradle Daemon JVM, compiler, and test worker **separately**.
- [ ] Do not treat shell `java -version`/`javac -version` as proof of Gradle task selection.
- [ ] Declare `java.toolchain.languageVersion` for Java compilation.
- [ ] When supporting a Java version lower than the compiler JDK, use `JavaCompile.options.release` and test on the real target runtime.
- [ ] Explicitly configure `Test.javaLauncher` if the test JVM differs from the compiler/default.
- [ ] Check `./gradlew -q javaToolchains` and toolchain availability on CI.
- [ ] If using auto-provisioning, ensure managed resolvers/repos and permitted JDK downloads.
- [ ] Know the precedence among `org.gradle.java.home`, Daemon JVM criteria, `JAVA_HOME`, and the IDE Gradle JVM.
- [ ] Ensure JUnit/TestNG engine/launcher and proper `src/test/java` so the task does not become `NO-SOURCE`.
- [ ] Have test output/assertions confirm the actual Java major version used.
- [ ] Inspect bytecode major version via `javap -verbose` when needed.
- [ ] For `JavaExec`/application runners, configure the launcher separately; do not assume it matches `Test`.
- [ ] Have CI run tests on the lowest supported runtime and additional runtimes as needed.
- [ ] Do not change JVM versions to mask dependency, API, plugin, or class-file incompatibility bugs.

## 20. Key Takeaways

- **The JVM running Gradle** drives Gradle/Plugins/build logic; there are client and daemon processes, not necessarily the same installation.
- **The Java compiler** is chosen by the Java toolchain/`JavaCompile.javaCompiler`; it does not have to match the Daemon JVM.
- **The test JVM** is chosen by `Test.javaLauncher` and forks independently; it can differ from both the compiler and the Daemon.
- **`--release`** selects the Java language/API/bytecode target; it does **not** select the compiler JDK or the test JVM.
- **`sourceCompatibility`/`targetCompatibility`** do not replace `--release` when newer JDK APIs must be blocked.
- **`JAVA_HOME`** is an environment/launch default; it does not override explicit toolchains or Daemon JVM criteria.
- **`javaToolchains` lists JDKs; task metadata and test output confirm which JDK is actually used**.
- **Run tests on the lowest supported Java version** to catch runtime issues regardless of which JDK the build environment runs on.

## Official Documentation

- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): project/toolchain configuration, `JavaCompile.javaCompiler`, `Test.javaLauncher`, `--release`, detection, and provisioning.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): Client JVM, Daemon JVM, `org.gradle.java.home`, and Daemon JVM criteria.
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java versions for running Gradle vs. Java toolchain support by Gradle version.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): separate test worker JVM, JUnit Jupiter, `Test` task options.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): toolchains, `--release`, source/target compatibility.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): JavaCompile, Test, source sets, and tasks.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): lazy `tasks.named` and `configureEach`.
