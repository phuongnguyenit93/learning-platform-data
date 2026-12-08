# Configuring Per-Task Toolchains for `JavaCompile`, `Test`, and `JavaExec` in Gradle

## Lesson Objectives

A Java project may need to **compile with JDK 21**, while **producing bytecode that runs on Java 17**, **running unit tests on Java 21**, and **launching the application on Java 17** to verify compatibility. These are three separate decisions: **which JDK compiles, which JVM runs tests, and which JVM runs the application**. Changing only `JAVA_HOME` or a `sourceCompatibility` property can accidentally run the entire pipeline on an unintended JDK.

Gradle provides **Java toolchains** to select Java tools by version/vendor/implementation at the project level or **per task**. For `JavaCompile`, you assign a **`JavaCompiler`**; for `Test` and `JavaExec`, you assign a **`JavaLauncher`**. Tools are exposed as **`Provider`** instances, enabling lazy configuration, reuse, and avoiding hardcoded JDK installation paths from a developer's workstation.

After this lesson, you will be able to:

1. Distinguish **Gradle Daemon JVM**, **compiler JDK**, **Test JVM**, **JavaExec JVM**, and **bytecode target**.
2. Set a project default via **`java { toolchain { ... } }`** and explicitly override it per task.
3. Use **`javaToolchains.compilerFor { ... }`** for **`JavaCompile.javaCompiler`**.
4. Use **`javaToolchains.launcherFor { ... }`** for **`Test.javaLauncher`** and **`JavaExec.javaLauncher`**.
5. Combine **JDK 21 compiler + `options.release = 17`** so Java 18+ APIs are never accidentally used when the product must run on Java 17.
6. Run the same test suite across multiple JVMs using separate `Test` tasks with properly configured `classpath` and `testClassesDirs`.
7. Register additional `JavaCompile` or `JavaExec` tasks via **`tasks.register`**, avoiding eager configuration.
8. Diagnose **No matching toolchains**, **invalid source release**, **`UnsupportedClassVersionError`**, IDE/`JAVA_HOME` mismatches, and toolchain auto-provisioning issues.
9. Translate Groovy DSL configurations to Kotlin DSL and set up reproducible CI with JDK 17/21.
10. Practice on a Java 17+ application with JUnit Jupiter; verify the compiler, bytecode target, and the actual JVM executing tests and the app.

**Prerequisites:** the comprehensive example requires a **Java 21-compatible Gradle version**, JDK 17 and JDK 21 installed and detected by Gradle, and access to Maven Central on the first run for JUnit (or cached dependencies). Without network access, the `JavaExec` parts that do not use JUnit can still run if Gradle/the Wrapper are ready.

---

## 1. Five Easily Confused Concepts

| Concept | Example | What does it decide? |
| --- | --- | --- |
| **Gradle Daemon JVM** | JDK 17 | JVM executing Gradle itself and plugins during the build process |
| **`JavaCompile.javaCompiler`** | JDK 21 | The **`javac`** compiler used by a `JavaCompile` task |
| **`CompileOptions.release`** | **17** | Constrains syntax, JDK APIs, and bytecode version emitted by `javac` |
| **`Test.javaLauncher`** | JDK 21 | Java executable running the JVM that hosts the test framework/tests |
| **`JavaExec.javaLauncher`** | JDK 17 | Java executable running the main class of a `JavaExec` task |

All five choices **can differ** without conflict. For example, Gradle can run on JDK 17, invoke JDK 21 to compile while emitting Java 17-compatible class files, and then run tests on Java 21.

### 1.1. Execution Diagram

~~~text
JDK 17 (Gradle Daemon)
          |
          +-- :compileJava (JavaCompile)
          |      javaCompiler = JDK 21 / javac
          |      options.release = 17
          |      => bytecode class file version 61 (Java 17)
          |
          +-- :compileTestJava (JavaCompile)
          |      javaCompiler = JDK 21 / javac
          |      options.release = 17
          |
          +-- :test (Test)
          |      javaLauncher = JDK 21 / java
          |      => tests run on JVM 21
          |
          +-- :run (JavaExec)
          |      javaLauncher = JDK 17 / java
          |      => app runs on JVM 17
          |
          +-- :runOn21 (JavaExec)
                 javaLauncher = JDK 21 / java
                 => app runs on JVM 21
~~~

This is an **illustrative scenario diagram**; the Gradle Daemon does not have to run JDK 17 on every system. Tasks execute according to Gradle's dependency graph and scheduling, not necessarily top-to-bottom as drawn here.

### 1.2. `JAVA_HOME` Is Not Necessarily the Selected Toolchain

**`JAVA_HOME`** typically helps Gradle pick a JVM to launch with, whereas **`javaToolchains`** allows each task to use a different Java tool. Even with `JAVA_HOME=JDK17`, configuring a `JavaCompile` task with toolchain 21 causes Gradle to invoke **`javac` 21** for that task.

Additionally, Gradle supports **Daemon JVM criteria** (depending on Gradle version/setup) that govern the Daemon JVM with their own precedence. Read **`./gradlew --version`**, **`./gradlew javaToolchains`**, and task configurations instead of guessing from a single environment variable.

### 1.3. Toolchain Java Version Differs from Source/Target Compatibility

**`javaCompiler=JDK21`** does not automatically mean the bytecode must target Java 21 if **`options.release=17`** is set. However, without proper release/source/target settings, a JDK 21 compiler can emit bytecode/APIs higher than the product allows.

**`sourceCompatibility=17`** only limits Java 17 syntax; **`targetCompatibility=17`** only sets the output class-file target version. These two legacy properties **do not fully constrain referenced JDK APIs**. **`--release 17`** is the preferred choice for cross-compilation when the compiler supports it.

---

## 2. How `JavaToolchainService` Works

Gradle exposes **`javaToolchains`**, an extension/service of type **`JavaToolchainService`**. It provides:

- **`compilerFor { spec }`** → **`Provider<JavaCompiler>`**.
- **`launcherFor { spec }`** → **`Provider<JavaLauncher>`**.
- **`javadocToolFor { spec }`** → **`Provider<JavadocTool>`**.

**`JavaToolchainSpec`** typically includes:

- **`languageVersion`**: `JavaLanguageVersion.of(17)`, `of(21)`, ...
- **`vendor`**: selects a JDK distributor when genuinely needed (e.g., `JvmVendorSpec.ADOPTIUM`).
- **`implementation`**: requests a JVM implementation when needed (e.g., vendor-specific or J9 as supported by the Gradle API).

Not every machine has a JDK matching a specific vendor/implementation. If any standard Java 21 is acceptable, **do not enforce a vendor**, as doing so makes CI harder to reproduce.

### 2.1. Providers and Lazy Configuration

Groovy DSL example:

~~~groovy
def compiler21 = javaToolchains.compilerFor {
    languageVersion = JavaLanguageVersion.of(21)
}

def launcher17 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
}
~~~

Both variables are **`Provider` objects**, not strings hardcoded to an installation path. Gradle resolves them lazily when tasks run, selects a valid installation, and tracks them as toolchain inputs.

Specifically:

- **`compiler21`** is not a `java` executable path for `Test`.
- **`launcher17`** is not a compiler for `JavaCompile`.
- Providers for the same JDK can be reused across multiple tasks.
- Using providers keeps builds resilient across Windows, Linux, macOS, and CI where paths differ.
- Avoid calling **`.get()`** prematurely in configuration logic just to print paths; it breaks laziness and can cause configuration failures when a JDK is not yet ready.

### 2.2. Matching Tool Types to Tasks

| Task type | Property | Corresponding tool provider |
| --- | --- | --- |
| **`JavaCompile`** | **`javaCompiler`** | **`javaToolchains.compilerFor { ... }`** |
| **`Test`** | **`javaLauncher`** | **`javaToolchains.launcherFor { ... }`** |
| **`JavaExec`** | **`javaLauncher`** | **`javaToolchains.launcherFor { ... }`** |
| **`Javadoc`** | **`javadocTool`** | **`javaToolchains.javadocToolFor { ... }`** |

**`Test`** runs a JVM for the test framework rather than compiling test sources; compilation is handled by **`compileTestJava`**. Hence `Test` needs a **`JavaLauncher`**, not a **`JavaCompiler`**. Even when tests run on Java 21, test sources are compiled by a separate **`compileTestJava`** task.

### 2.3. Projects with the Java Plugin Already Have the Service

**`java`**, **`java-library`**, **`application`**, and many JVM language plugins automatically register toolchain support via Java base support. You generally do not need to apply the **`jvm-toolchains`** plugin manually. A custom plugin/task without a Java language plugin that still needs toolchains can apply the core **`jvm-toolchains`** plugin per official documentation.

---

## 3. Project-Level Default: `java.toolchain`

**`build.gradle`**:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Without task overrides, `JavaCompile`/`Test`/`Javadoc` tasks created by the Java plugin use toolchain 17 by convention. The right mental model: **the project toolchain is the default; task-level properties are intentional overrides**.

This snippet is sufficient for a small project compiling and testing on JDK 17. It also eliminates “it worked on my JDK 21 laptop, but CI only has JDK 17 so class files differ” once toolchains are reliably configured/detected.

### 3.1. When to Override

Real-world needs:

- Using **compiler 21** for compiler fixes or tooling improvements while emitting **Java 17 bytecode**.
- **Testing on both JVM 17 and 21** against the same binary to catch runtime behavioral differences.
- Running **integration tests on Java 21** while keeping unit tests on Java 17.
- Running the app under test on **JVM 17** while developers mostly use 21.
- Running a **`JavaExec` code generator** on JDK 21 while the main product targets 17.
- Keeping a module/library on Java 17 while a specialized compile task builds a subset with `--release 11`.

**Do not override simply because one environment happens to have a different `JAVA_HOME`.** If the entire project genuinely requires one JDK for every task, keeping the project-level configuration is shorter and easier to maintain.

---

## 4. Configuring `JavaCompile.javaCompiler` Individually

### 4.1. Overriding Only `compileJava`

**`build.gradle`**:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('compileJava', JavaCompile) {
    javaCompiler = javaToolchains.compilerFor {
        languageVersion = JavaLanguageVersion.of(21)
    }

    options.release = 17
    options.encoding = 'UTF-8'
}
~~~

Meaning:

1. **`compileJava`** is the `JavaCompile` task compiling **`src/main/java`**.
2. **`javaCompiler`** is resolved from JDK **21** instead of the project default 17.
3. **`options.release = 17`** tells `javac` 21 to emit **Java 17 class files** and permit only Java 17 APIs per `--release`.
4. **`options.encoding = 'UTF-8'`** handles non-ASCII characters (such as Vietnamese text) consistently.
5. **`compileTestJava`** is not overridden here; it continues using project toolchain 17 unless configured otherwise.

### 4.2. Why Is `options.release` Needed?

Suppose the compiler is JDK 21 and code calls a JDK API introduced in Java 21. If you only request older target bytecode via `targetCompatibility` without constraining APIs, code using the newer API can compile and then fail on Java 17 with **`NoSuchMethodError`** or **`NoClassDefFoundError`**.

With:

~~~groovy
options.release = 17
~~~

the compiler rejects JDK APIs/syntax absent from Java 17. It also emits bytecode with **major version 61**. A JDK 21 compiler is new enough to support `--release 17`; conversely, **JDK 17 cannot compile with `--release 21`**.

### 4.3. Configuring All `JavaCompile` Tasks

~~~groovy
tasks.withType(JavaCompile).configureEach {
    javaCompiler = javaToolchains.compilerFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
    options.release = 17
    options.encoding = 'UTF-8'
}
~~~

This form applies to **`compileJava`, `compileTestJava`**, and any `JavaCompile` tasks registered later. Useful when all Java source sets need the same compiler, though it **can also affect custom tasks** registered by plugins. When only main sources should change, **`tasks.named('compileJava', JavaCompile)`** is narrower.

**`configureEach`** uses Gradle's configuration avoidance API: tasks that do not need to run are not eagerly realized merely because they are configured by type.

### 4.4. A Custom Compile Task with a Different Compiler

Additional example for a project with a **`src/probe/java`** directory:

~~~groovy
tasks.register('compileProbe', JavaCompile) {
    source = fileTree('src/probe/java') {
        include '**/*.java'
    }
    classpath = files()
    destinationDirectory = layout.buildDirectory.dir('classes/probe')

    javaCompiler = javaToolchains.compilerFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
    options.release = 11
}
~~~

If sources in **`src/probe/java`** use only Java 11 APIs, this task can compile with **JDK 21** and emit **Java 11 bytecode (major version 55)**. It is a **standalone task**; it does not alter **`compileJava`**'s target.

### 4.5. Why Not Just Use `forkOptions.executable`?

Legacy settings like:

~~~groovy
options.forkOptions.executable = '/opt/jdk-21/bin/javac'
~~~

may work in limited setups, but they **hardcode OS/CI-dependent paths** and easily conflict with Gradle's toolchain selection. Avoid mixing **`javaCompiler`** with inconsistent compiler-executable overrides. Toolchain providers state Java version requirements cleanly and integrate better with task caching/configuration.

---

## 5. Configuring `Test.javaLauncher` Individually

**`Test`** executes tests inside a JVM. **It does not compile test sources**; compilation is done by **`compileTestJava`**. Therefore, to run tests on JDK 21, configure `Test`'s **`javaLauncher`**:

~~~groovy
tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

A project with:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

can still compile Java 17 while executing tests on Java 21. **You do not need to raise `sourceCompatibility`/test source level to 21 just because the test runtime is 21**.

### 5.1. JUnit Jupiter Example

~~~groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

This configures JUnit Jupiter from Maven Central; it requires **`repositories { mavenCentral() }`** and network/cached artifacts. **`useJUnitPlatform()`** selects the test framework, not the JDK. **`javaLauncher`** is what chooses the JVM process for tests.

**Version `5.11.4`** is a concrete version for reproducibility; in production, use an organization-vetted version updated under control.

### 5.2. Test JVM Differs from `compileTestJava`

Model:

~~~text
src/test/java/*.java
      |
      v
compileTestJava (JavaCompile: JDK 17 or JDK 21 compiler)
      |
      v
build/classes/java/test (bytecode compatible with Java 17)
      |
      v
test (Test: javaLauncher JDK 21)
      |
      v
JUnit engine and test classes run on JVM 21
~~~

**The runtime JDK must support the generated class-file version**. Java 17 bytecode runs normally on Java 21. Java 21 bytecode **cannot run on Java 17**. If you compile tests with JDK 21 and `options.release=21` and then set `test.javaLauncher=17`, you are very likely to hit **`UnsupportedClassVersionError`**.

### 5.3. Running the Same Test Classes on Multiple JDKs

You can register an additional `Test` task:

~~~groovy
tasks.register('testOn17', Test) {
    group = 'verification'
    description = 'Run standard unit tests with Java 17'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This is a dedicated **test execution task**; it does not recompile sources on a different schedule by itself. **`testClassesDirs`** points to the compiled test class directories; **`classpath`** needs the runtime dependencies of the test framework and application code. File collections from **`sourceSets.test.output`** typically carry task dependencies so Gradle automatically schedules compilation when running the test task.

If tests rely on Java 21-only features, do not run them on 17 expecting them to pass. For a true compatibility matrix, write tests using compatible runtime APIs or conditionally skip by version with explicit justification.

### 5.4. Displaying Test Stdout

Gradle does not necessarily print individual test stdout by default. Configure:

~~~groovy
tasks.withType(Test).configureEach {
    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}
~~~

When a test calls **`System.out.println(...)`**, it can appear in Gradle test logging. Ordering and formatting vary by Gradle/worker process; do not match full transcripts verbatim—check the content emitted by each test.

### 5.5. Do Not Confuse `JavaLauncher` with JVM Args

~~~groovy
tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
    jvmArgs '-Dfile.encoding=UTF-8'
    maxHeapSize = '1g'
}
~~~

**`javaLauncher`** selects **the `java` executable**; **`jvmArgs`** and **`maxHeapSize`** pass options to that process. A JVM arg like **`-Djava.version=21`** cannot turn Java 17 into Java 21; arbitrary system properties do not swap the runtime binary.

---

## 6. Configuring `JavaExec.javaLauncher` Individually

**`JavaExec`** runs a main class from a classpath. It powers the **`run`** task of the **`application` plugin** and is also used for many custom tasks.

### 6.1. Overriding the `application` Plugin's `run` Task

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.App'
}

tasks.named('run', JavaExec) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

With code compiled for Java 17 compatibility, **`./gradlew run`** executes **`demo.App` on Java 17**, regardless of whether the Gradle Daemon uses Java 21 or `compileJava` uses JDK 21.

### 6.2. Creating a `JavaExec` Task Running on Another Version

~~~groovy
tasks.register('runOn21', JavaExec) {
    group = 'verification'
    description = 'Run the application using Java 21'

    classpath = sourceSets.main.runtimeClasspath
    mainClass = application.mainClass

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Properties:

- **`classpath`** must include main source set outputs and runtime dependencies.
- **`mainClass`** must point to a class with **`public static void main(String[] args)`**.
- **`javaLauncher`** specifies the JVM process.
- **`group`/`description`** make the task easy to discover in **`./gradlew tasks --all`**.
- When `classpath` is **`sourceSets.main.runtimeClasspath`**, it wires to Gradle outputs and preserves task dependency ordering instead of pointing to a static JAR path string.

Command:

~~~bash
./gradlew runOn21
~~~

### 6.3. Using `JavaExec` for Code Generation

A custom generator requiring Java 21 while the final product targets Java 17:

~~~groovy
tasks.register('runGenerator21', JavaExec) {
    group = 'build'
    description = 'Run a pre-built Java 21 compatible generator'

    classpath = configurations.generator
    mainClass = 'org.example.GeneratorMain'

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

**This is an illustrative snippet only** and cannot run as-is without creating a **`generator` configuration**, supplying a module containing **`GeneratorMain`**, and declaring inputs/outputs and dependencies. It illustrates that a build tool's toolchain can differ from the compiled product's toolchain.

Simply changing `javaLauncher` will not magically supply the generator artifact; `JavaExec` still needs a valid classpath.

### 6.4. `JavaExec` Differs from `Exec`

**`Exec`** runs an arbitrary process with an executable path; it **does not have `JavaExec.javaLauncher`**. If you use `Exec` to invoke `java`, you must manage the executable path, JVM args, and classpath manually. For Java main classes, **`JavaExec`** is safer, clearer, and consistent with Gradle toolchains.

---

## 7. Complete Runnable Lab: Compile on JDK 21, Test on 21, Run on 17 or 21

The lab below is a **complete project for verification**. You need **JDK 17 and JDK 21** detected by Gradle; the project uses **JUnit Jupiter** from Maven Central for tests, so the first test run requires network access unless cached.

### 7.1. Directory Structure

~~~text
toolchain-per-task-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java
~~~

Obtain the Gradle Wrapper from Gradle or a trusted project at a version supporting Java 21 toolchains; **never fabricate `gradle-wrapper.jar`**. Gradle 8.5+ or Gradle 9.x suits Java 21 scenarios well, though you should always check the **Java Compatibility Matrix** for your exact Wrapper version.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'toolchain-per-task-lab'
~~~

### 7.3. Complete `build.gradle` (Groovy DSL)

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    // Default for Java tasks without overrides.
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

// Tool providers: no hardcoded paths.
def compiler21 = javaToolchains.compilerFor {
    languageVersion = JavaLanguageVersion.of(21)
}

def launcher17 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
}

def launcher21 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(21)
}

// Both main and test Java sources compile with JDK 21,
// but only allow Java 17 language/APIs and bytecode.
tasks.named('compileJava', JavaCompile) {
    javaCompiler = compiler21
    options.release = 17
    options.encoding = 'UTF-8'
}

tasks.named('compileTestJava', JavaCompile) {
    javaCompiler = compiler21
    options.release = 17
    options.encoding = 'UTF-8'
}

// Default test task: executes on JDK 21.
tasks.named('test', Test) {
    useJUnitPlatform()
    javaLauncher = launcher21
    systemProperty 'expectedJavaFeature', '21'

    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

// Application plugin's run task: runs on Java 17.
tasks.named('run', JavaExec) {
    javaLauncher = launcher17
}

// Additional task: same classpath/main class, runs on Java 21.
tasks.register('runOn21', JavaExec) {
    group = 'verification'
    description = 'Run demo.App on Java 21'

    classpath = sourceSets.main.runtimeClasspath
    mainClass = application.mainClass
    javaLauncher = launcher21
}

// Additional task: runs the same test classes on Java 17.
tasks.register('testOn17', Test) {
    group = 'verification'
    description = 'Run unit tests on Java 17'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform()
    javaLauncher = launcher17
    systemProperty 'expectedJavaFeature', '17'

    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}
~~~

**Points to read carefully:**

1. Project default **17** applies to tasks without overrides.
2. **`compileJava`/`compileTestJava`** both use `compiler21` and `release=17`.
3. **`test`** runs on Java 21; **`testOn17`** runs the same test classes on Java 17.
4. **`run`** uses `launcher17`; **`runOn21`** uses `launcher21`.
5. **Launchers** are providers, not hardcoded **`JAVA_HOME`** values.
6. **JUnit Jupiter** must be downloaded from Maven Central if not cached.
7. **`testOn17`** declares its own `testClassesDirs`/`classpath` because it is a new `Test` task, not an automatic clone of **`test`**.
8. Application code must actually be Java 17-compatible. `options.release=17` lets the compiler reject newer Java APIs at compile time.
9. Running **`./gradlew build`** runs the default `test` task and **does not automatically run `testOn17`**. For CI to run both JVMs, invoke `testOn17` explicitly or wire it into a verification lifecycle task per policy.

### 7.4. `src/main/java/demo/App.java`

~~~java
package demo;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello, toolchains!";
    }

    public static void main(String[] args) {
        System.out.println(message());
        System.out.println("Runtime feature: " + Runtime.version().feature());
    }
}
~~~

**`Runtime.version().feature()`** returns the major feature release of the real JVM (e.g., 17 or 21). It verifies the launcher directly rather than guessing from **`JAVA_HOME`**.

### 7.5. `src/test/java/demo/AppTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public final class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("Hello, toolchains!", App.message());
    }

    @Test
    void runtimeMatchesTaskLauncher() {
        int expected = Integer.parseInt(
                System.getProperty("expectedJavaFeature")
        );
        int actual = Runtime.version().feature();

        assertEquals(expected, actual);
        System.out.println("Test JVM feature: " + actual);
    }
}
~~~

The test uses only **Java 17 APIs**. When running **`test`** on JDK 21, system property `expected=21`; when running **`testOn17`** on JDK 17, `expected=17`. Thus, **the exact same test source** validates different launchers without code changes.

### 7.6. Environment Check Commands

Linux/macOS:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
~~~

Check the **`javaToolchains`** output to ensure both Java 17 and Java 21 show **`Is JDK: true`**, or at least a valid Java 17 launcher and JDK 21 compiler. If JDK 21 is missing, `compileJava` cannot acquire **`JavaCompiler(21)`** until a proper JDK is installed/provisioned.

### 7.7. Running `main` on JDK 17

~~~bash
./gradlew clean run
~~~

Stdout printed by the application when running with `launcher17`:

~~~text
Hello, toolchains!
Runtime feature: 17
~~~

Gradle also prints task logs and build status; these two lines are **`demo.App`'s stdout**, not the full Gradle transcript.

### 7.8. Running `main` on JDK 21

~~~bash
./gradlew runOn21
~~~

Stdout:

~~~text
Hello, toolchains!
Runtime feature: 21
~~~

**Same `App.class`**, different launcher, different feature version. This proves **`JavaExec.javaLauncher`** is independent of **`JavaCompile.javaCompiler`** and the **Gradle Daemon JVM**.

### 7.9. Running Tests on JDK 21

~~~bash
./gradlew test
~~~

In the logs (with **`showStandardStreams`** enabled), **`runtimeMatchesTaskLauncher`** prints:

~~~text
Test JVM feature: 21
~~~

When assertions pass, Gradle's **`:test`** task succeeds. The HTML test report is normally written under **`build/reports/tests/test/`**.

### 7.10. Running the Same Tests on JDK 17

~~~bash
./gradlew testOn17
~~~

The test prints:

~~~text
Test JVM feature: 17
~~~

Task **`testOn17`** produces its own report at Gradle's default location for that task. Because both `Test` tasks share one test source set, they form a clean compatibility matrix: when a test passes on 21 but fails on 17, you have caught a difference to resolve.

### 7.11. Verifying the Bytecode Target Independently of Runtime

The class file is generated at:

~~~text
build/classes/java/main/demo/App.class
~~~

Using a JDK's **`javap`**:

~~~bash
javap -verbose build/classes/java/main/demo/App.class
~~~

Look for the line:

~~~text
major version: 61
~~~

**61** is Java 17's class-file major version. It does not change when running **`run`** vs. **`runOn21`**; switching the JVM that executes the program does not recompile the class file for the runtime's version.

PowerShell can filter it:

~~~powershell
javap -verbose .\build\classes\java\main\demo\App.class |
    Select-String 'major version'
~~~

**Meaningful takeaway:** the actual compiler was JDK 21, yet **`options.release = 17`** emitted Java 17 bytecode. The app runs cleanly on Java 17 and 21 because it uses no post-Java-17 APIs.

### 7.12. Running All Target Tasks Together

~~~bash
./gradlew clean compileJava compileTestJava test testOn17 run runOn21
~~~

Gradle schedules tasks based on dependencies and avoids re-running compilation tasks redundantly within a single invocation. Do not assume console output order strictly matches the order of task names on the command line when Gradle optimizes/schedules tasks; verify that each task succeeds and prints its expected stdout.

### 7.13. Network Dependencies of the Lab

- **Maven Central** is used for JUnit Jupiter/launcher; the first download requires network access unless already cached by Gradle.
- Running **`run`/`runOn21`** only compiles main sources and does not need JUnit artifacts unless tests or other tasks force test configuration resolution.
- The **Gradle Wrapper** may need to download the Gradle distribution if uncached.
- A **Java 21 toolchain**, if not installed locally, is only auto-provisioned when a **toolchain resolver repository** is properly configured.
- If your company uses an internal Maven mirror, replace `mavenCentral()` with the approved repository per policy.

Do not assume this demo is completely offline when it declares **`testImplementation`** dependencies from Maven Central.

---

## 8. Achieving the Same Design in Kotlin DSL

**`build.gradle.kts`** does not use Groovy syntax. The equivalent configuration:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = "demo.App"
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val compiler21 = javaToolchains.compilerFor {
    languageVersion = JavaLanguageVersion.of(21)
}

val launcher17 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
}

val launcher21 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(21)
}

tasks.named<JavaCompile>("compileJava") {
    javaCompiler = compiler21
    options.release = 17
    options.encoding = "UTF-8"
}

tasks.named<JavaCompile>("compileTestJava") {
    javaCompiler = compiler21
    options.release = 17
    options.encoding = "UTF-8"
}

tasks.named<Test>("test") {
    useJUnitPlatform()
    javaLauncher = launcher21
    systemProperty("expectedJavaFeature", "21")
}

tasks.named<JavaExec>("run") {
    javaLauncher = launcher17
}

tasks.register<JavaExec>("runOn21") {
    group = "verification"
    classpath = sourceSets["main"].runtimeClasspath
    mainClass = application.mainClass
    javaLauncher = launcher21
}

tasks.register<Test>("testOn17") {
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform()
    javaLauncher = launcher17
    systemProperty("expectedJavaFeature", "17")
}
~~~

Kotlin DSL features **typed task registration** such as **`tasks.named<JavaCompile>`**, **`tasks.register<Test>`**, and Kotlin-style function calls. Some documentation uses **`.set(provider)`** instead of **`= provider`** on properties; in modern Gradle Kotlin DSL both styles appear depending on API/compiler version, so follow the idiomatic style for your project's Gradle version.

Explicit `.set(...)` example:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    javaCompiler.set(
        javaToolchains.compilerFor {
            languageVersion.set(JavaLanguageVersion.of(21))
        }
    )
    options.release.set(17)
}
~~~

DSL syntax differences **do not change the underlying `JavaCompiler` vs. `JavaLauncher` mechanics**.

---

## 9. Precedence When Task-Level Differs from Project-Level

Suppose:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Followed by:

~~~groovy
tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

**`test.javaLauncher=21`** is an explicit override for the `test` task; project default 17 will not “override it back” unless another configuration block overwrites the same property later.

### 9.1. Do Not Apply Two Conflicting Rules to the Same Task

Confusing example:

~~~groovy
tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Both configure **`test`**; execution order and timing of configuration actions can alter the final value, making the logic brittle. Avoid multiple writers to the same **`javaLauncher`**. Better: set one type-wide default and override specific tasks in a single controlled place, or configure each `Test` task explicitly.

### 9.2. Changing the Launcher Does Not Change the Compiler

Setting **`test.javaLauncher=21`** does not switch **`compileTestJava`** to `compiler21`. If test sources require Java 21 syntax, you must also update compiler/`options.release` for `compileTestJava`—and remember that Java 21 test classes **will not run on Java 17**.

Similarly, **`JavaExec.javaLauncher`** does not compile main code; it merely executes existing outputs. To run on Java 17, ensure class files and runtime library dependencies are Java 17-compatible.

---

## 10. Filtering Toolchains by Vendor/Implementation

In addition to `languageVersion`:

~~~groovy
def adoptium21 = javaToolchains.compilerFor {
    languageVersion = JavaLanguageVersion.of(21)
    vendor = JvmVendorSpec.ADOPTIUM
}
~~~

This is an illustrative snippet. It only works when the machine/auto-provisioner has a JDK 21 toolchain from that vendor. Vendor restrictions help reproduce vendor-specific bugs, at the cost of narrowing valid choices. **Do not add `JvmVendorSpec.ADOPTIUM` if any standard JDK 21 is acceptable**.

You can also set a spec on launchers:

~~~groovy
def launcher21 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(21)
    vendor = JvmVendorSpec.ADOPTIUM
}
~~~

Declaring a vendor filter does not auto-install that vendor by itself: if missing locally, Gradle must find a supported download repository or fail.

### 10.1. JDK vs. JRE

- **`JavaCompile`** needs a JDK containing a compiler; a JRE cannot provide a `JavaCompiler`.
- **`Test`** and **`JavaExec`** may only need a matching Java runtime/JRE, though Gradle generally prefers JDK installs when picking toolchains.
- When needing `compiler21`, check for **`Is JDK: true`** on Java 21 in the **`javaToolchains`** report.
- Different vendors or implementations of the same major version can behave differently; restrict vendors only when compatibility testing or policy demands it.

---

## 11. Toolchain Discovery and Installation

Before concluding Gradle “picked the wrong JDK”, inspect detected toolchains:

~~~bash
./gradlew -q javaToolchains
~~~

The report may list:

~~~text
+ Options
    | Auto-detection:  Enabled
    | Auto-download:   Enabled

+ Some JDK 17 installation
    | Language Version: 17
    | Is JDK:          true
    | Location:        ...

+ Some JDK 21 installation
    | Language Version: 21
    | Is JDK:          true
    | Location:        ...
~~~

**The output above is illustrative**; vendor names, paths, and auto-download status vary by machine. What matters is having tools of the required version and type.

### 11.1. Declaring Environment-Specific JDK Locations

In **`gradle.properties`** (example on a Unix system with two JDKs):

~~~properties
org.gradle.java.installations.paths=/opt/jdks/jdk-17,/opt/jdks/jdk-21
~~~

Gradle treats these paths as **root directories of Java installations**; it does not recurse arbitrarily deep into subdirectories of a parent directory.

You can also list env var names pointing to Java homes:

~~~properties
org.gradle.java.installations.fromEnv=JDK17,JDK21
~~~

With this setting, the environment must set **`JDK17`** and **`JDK21`** to the corresponding installation paths. On Windows, use Windows paths and environment variables; avoid copying Unix paths onto Windows.

### 11.2. Auto-Detection and Auto-Provisioning Are Different Things

- **Auto-detection**: Gradle discovers local JDK/JRE installations from the environment, IDEs, SDKMAN, and supported system locations.
- **Auto-provisioning**: Gradle can download missing JDKs when **toolchain resolver plugins/repositories are configured** properly.

**Without a configured resolver, declaring Java 21 does not make Gradle download JDK 21 from Maven Central.** Dependency repositories for JUnit and toolchain download repositories **are two completely different repository types**.

Modern Gradle supports toolchain resolver plugins (such as the Foojay resolver convention). Exact configuration and plugin versions must match your Gradle version and organizational policy—consult official documentation rather than guessing a version in a lab.

### 11.3. Why Might Gradle Still Miss a JDK Even When `JAVA_HOME` Is Set?

- **`JAVA_HOME`** points to a JRE rather than a JDK.
- The JDK was installed after the Gradle Daemon started and the Daemon retains stale toolchain state.
- The **`javaToolchains`** spec requests an unavailable vendor/implementation.
- Gradle has auto-detection disabled without `paths`/`fromEnv` configured.
- The JDK 21 installation does not match the current OS/architecture.
- No toolchain resolver plugin is configured.
- The Gradle Wrapper version does not support the requested Java version.

Inspect **`./gradlew -q javaToolchains`**, check **`--info`**, and after changing paths/Java installations, consider **`./gradlew --stop`** to spawn a fresh Daemon. Never wipe global caches as a first step.

---

## 12. How to Verify Each Task Actually Picked the Right Java

### 12.1. `--version` Only Shows Which JVM Runs Gradle

~~~bash
./gradlew --version
~~~

This displays the Gradle/Daemon JVM as formatted by that Gradle version; it **is not proof that `compileJava` uses the same JDK**. With task-level toolchains configured, compilers/launchers can differ completely.

### 12.2. `--info` Reveals Compilers and Launchers

~~~bash
./gradlew compileJava --info
./gradlew test --info
./gradlew run --info
~~~

Gradle may log toolchain/compiler executable and runtime launcher info. Actual log phrasing varies across Gradle versions; do not match individual log lines as a stable API. From a verification standpoint, having **`App`/`Test` print `Runtime.version().feature()`** directly proves which JVM process ran.

### 12.3. Printing `JavaCompiler` Metadata at Execution Time

Diagnostic snippet to temporarily add to `build.gradle`:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    doFirst {
        println 'compileJava compiler version: ' +
                javaCompiler.get().metadata.languageVersion
    }
}
~~~

When `compileJava` actually executes, metadata comes from the selected compiler toolchain. **Do not leave `println` in regular build configs as permanent tracking**; use it deliberately and remove it to keep logs clean.

Note that Gradle may mark the task `UP-TO-DATE` and skip the action; to see the `doFirst` log, change an input or run **`clean compileJava`**.

### 12.4. Bytecode Major Version vs. JVM Runtime Version

| Java release | Major class-file version |
| --- | --- |
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

**`javap -verbose`** checks the class-file major version. **`Runtime.version().feature()`** checks the JVM process. An application with major 61 can still run on 21; that does not mean the compiler was JDK 17.

### 12.5. CI Matrix and Verifying Both Runtimes

Example lab commands:

~~~bash
./gradlew --dependency-verification strict clean test testOn17
./gradlew run
./gradlew runOn21
~~~

The dependency verification flag only makes sense when the project has a valid, reviewed **`gradle/verification-metadata.xml`**; if the lab has not enabled verification, omit that flag. When downloading JUnit from Maven Central, follow your organization's repository policy.

To run both test suites automatically during **`check`**, you can wire:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('testOn17')
}
~~~

When the Java plugin is applied, **`check`** already depends on the default `test` task. The block above **adds** `testOn17` to the lifecycle without creating a new task. Use it only when CI genuinely needs to verify both Java 17 and 21.

---

## 13. Common Errors and Fixes

| Error | Cause | Resolution |
| --- | --- | --- |
| **No matching toolchains found** | Gradle found no JDK matching `languageVersion`/vendor/implementation | Check `javaToolchains`; install the right JDK or configure a resolver |
| **Toolchain download repositories have not been configured** | Missing resolver for auto-provisioning | Install a local JDK or configure settings `toolchainManagement`/resolver plugin |
| **Cannot find a Java installation matching 21** | JDK 21 not detected | Check `JAVA_HOME`, `fromEnv`/`paths`, Gradle Daemon cache |
| **No compiler available** | Only a JRE is present; `JavaCompile` needs `javac` | Install a full matching JDK |
| **invalid source release: 21** | `javac` is too old for release 21 | Pick compiler 21+; do not tweak runtime launchers as a fix |
| **release version 21 not supported** | Compiler does not support `--release 21` | Upgrade compiler toolchain or lower target if acceptable |
| **`UnsupportedClassVersionError` on `runOn17`** | Class file compiled for Java 21 (major 65) running on Java 17 (max 61) | Use compiler >= 17 with `--release 17`; check dependencies |
| Java 17 runs yet throws **`NoSuchMethodError`** | Code/library calls a newer API absent on runtime 17 | Recompile with `--release 17` and pick compatible dependencies/runtime |
| Tests run on Java 21 even though `JAVA_HOME` is Java 17 | `Test.javaLauncher` was overridden to 21 | This may be intentional; inspect `build.gradle` |
| `testOn17` fails while `test` passes | Bytecode/library/test behavior depends on Java 21 | Find the differing API/classfile; do not delete the compatibility test |
| No JUnit tests discovered | Missing `useJUnitPlatform` or missing engine/runtime launcher | Check dependencies, framework setup, and Gradle test report |
| `testOn17` reports no tests | Wrong `testClassesDirs`/`classpath` or unconfigured test framework | Point to `sourceSets.test` output/`runtimeClasspath` and `useJUnitPlatform` |
| **Could not resolve JUnit** | Maven Central/proxy/repository policy missing | Fix dependency repositories/credentials; unrelated to Java launcher |
| IDE run uses Java 21 while Gradle run uses Java 17 | IDE run configuration differs from Gradle task | Run via Gradle task or align IDE settings |
| Build feels slow across multiple JDKs | Multiple toolchain resolves and forked JVMs | Create only needed tasks, keep providers lazy, reuse daemon properly |
| `JavaExec` cannot find main class | Missing classpath/`mainClass` or compilation not wired | Set `sourceSets.main.runtimeClasspath` and exact class name |
| Custom `JavaCompile` produces no output | Wrong `source` or missing `destinationDirectory` | Check `fileTree` path and output directory |
| Gradle runs on JVM 21 while compilation uses JDK 17 | Project/task compiler toolchain selects 17 | Inspect `javaCompiler`, not just `./gradlew --version` |
| Vendor restriction fails with another vendor installed | Toolchain filter is too narrow | Remove vendor constraint if not truly required |
| Older Gradle version fails with JDK 21 | Wrapper does not support the JDK version | Consult Gradle Compatibility Matrix and update Wrapper per policy |
| Plugin overwrites `javaCompiler` after configuration | Multiple blocks writing the same Property | Centralize config and inspect effective task values |

### 13.1. Concise Debugging Sequence

1. **`./gradlew --version`**: identify which JVM Gradle/the Daemon is using.
2. **`./gradlew -q javaToolchains`**: inspect local installations detected by Gradle.
3. Read default **`java.toolchain`**, then inspect any **`tasks.named`/`withType`** overrides.
4. Classify whether the error is compiler, launcher, bytecode, or dependency repository.
5. For compilation, inspect **`javaCompiler`** and **`options.release`**; for tests/exec, inspect **`javaLauncher`**.
6. Use **`--info`**, **`Runtime.version().feature()`**, and **`javap -verbose`** for hard evidence.
7. Check source sets, classpaths, and test frameworks when test/`JavaExec` fails.
8. Once verified, re-run on CI with matching JDKs and commit explicit task-level policies.

---

## 14. Recommended Patterns for Multi-Module Projects

### 14.1. Consistent Defaults, Narrow Exceptions

Design pattern:

~~~text
Organization-wide convention plugin
└── java.toolchain = 17
    ├── compileJava = JDK 21 compiler + release 17 (when needed)
    ├── compileTestJava = JDK 21 compiler + release 17
    ├── test = launcher17 (baseline unit tests)
    ├── testOn21 = launcher21 (compatibility matrix)
    ├── run = launcher17 (production baseline)
    └── integrationTest = launcher21 (integration-only environment)
~~~

This is an **architectural pattern**, not a standalone runnable file. Use a convention plugin when multiple projects share a policy, avoiding copy-pasting blocks that silently drift apart.

### 14.2. Do Not Treat the Java Toolchain as a Global Switch

A single project can simultaneously need:
- Main library API targeting Java 17.
- Test runtimes on both 17 and 21.
- A Java 21 code generator.
- Gradle Daemon on an organization-approved JVM.

**A single `JAVA_HOME` variable cannot express all these constraints**. Toolchains provide per-task properties to build cleanly for the right targets, release levels preserve compatibility, and test matrices verify behavior.

### 14.3. Protecting Public Library Compatibility

If your published library promises Java 17 support:
- Compile public/main sources with `--release 17`.
- Test on Java 17 and newer JVMs your organization supports.
- Verify transitive runtime dependencies are also Java 17-compatible.
- Do not let annotation processors/code generators slip Java 21 class files into the JAR.
- Inspect **`jar`** outputs and published artifacts, not only `compileJava`.
- If shipping a **multi-release JAR**, implement dedicated build logic and tests rather than merely swapping `javaLauncher`.

### 14.4. Toolchains for Plugin Authors

When writing a custom Gradle plugin/task type, inject **`JavaToolchainService`** and declare a **`Property<JavaLauncher>`** as a nested input, wiring its convention to **`JavaPluginExtension.toolchain`** so users can override it per task. Never retain `Project` references or hardcoded paths as hidden inputs, and do not resolve tools eagerly in constructors.

This is an advanced topic distinct from **`JavaCompile`/`Test`/`JavaExec`**, which already expose toolchain properties. For standard tasks, prefer built-in APIs over inventing custom task classes.

---

## 15. Exercises with Answers

### Exercise 1 — Different Compiler and Launcher

Project default 17, `compileJava.javaCompiler=21`, `options.release=17`, `test.javaLauncher=21`. Which target is **`App.class`**, and which JVM runs tests?

**Answer:** `App.class` will be a Java 17 class file (major 61); the test JVM is Java 21. The Gradle Daemon may run on a third Gradle-compatible JDK.

### Exercise 2 — Can `JavaCompile` Use `launcherFor`?

Code:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    javaCompiler = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

**Answer:** Wrong tool type; `javaCompiler` requires **`JavaCompiler`**, not `JavaLauncher`. Fix by using **`javaToolchains.compilerFor`**.

### Exercise 3 — Can `Test` Use `compilerFor`?

**Answer:** No. `Test` executes a JVM, so it needs **`javaLauncher = javaToolchains.launcherFor {...}`**. Compiling tests belongs to **`compileTestJava`**.

### Exercise 4 — Is `options.release = 17` Enough to Select JDK 17?

**Answer:** No. **`--release 17`** constrains APIs/syntax/bytecode; it does not select the compiler JDK. The compiler can still be JDK 21 while emitting release 17. Use **`javaCompiler`** to control the JDK.

### Exercise 5 — Can `JavaExec` 21 Run Major 61 Class Files?

**Answer:** Yes. Java 21 executes Java 17 bytecode. Ensure dependencies are also runtime-compatible.

### Exercise 6 — Can `JavaExec` 17 Run Major 65 Class Files?

**Answer:** No. Java 17 does not support Java 21 bytecode. Compile with `--release 17` or upgrade to a Java 21 runtime if product policy permits.

### Exercise 7 — Why Does `./gradlew --version` Say Java 17 While Tests Print Java 21?

**Answer:** The Gradle Daemon JVM differs from the Test launcher. Tests use **`Test.javaLauncher=21`**, so the forked test JVM process differs from the build JVM.

### Exercise 8 — Does Every New `Test` Task Automatically Know Where Tests Are?

**Answer:** Do not rely on guesswork. On a custom `Test` task, set **`testClassesDirs = sourceSets.test.output.classesDirs`**, **`classpath = sourceSets.test.runtimeClasspath`**, the test framework runner, and the right launcher.

### Exercise 9 — How Do You Force All `JavaCompile` Tasks to Use Compiler 21?

**Answer:** Use **`tasks.withType(JavaCompile).configureEach { javaCompiler = javaToolchains.compilerFor { languageVersion = JavaLanguageVersion.of(21) } }`**. Be careful, as it affects every `JavaCompile` task.

### Exercise 10 — Does Maven Central Solve a Missing JDK 21?

**Answer:** No. Dependency repositories fetch JUnit/libraries; **toolchain resolver repositories** provide JDKs during auto-provisioning. Otherwise, install JDK 21 locally.

### Exercise 11 — `JAVA_HOME` Is JDK 21, Yet You Want the App to Run on Java 17

**Answer:** Configure **`tasks.named('run', JavaExec) { javaLauncher = javaToolchains.launcherFor { languageVersion = JavaLanguageVersion.of(17) } }`**, ensuring bytecode/libs target 17 and JDK 17 is available.

### Exercise 12 — JUnit Tests Fail Due to Java Version?

**Answer:** Inspect the stacktrace first: **`UnsupportedClassVersionError`** means class files are newer than the runtime, **`NoClassDefFoundError`** means a missing runtime library, **`NoSuchMethodError`** means an API mismatch, or toolchain-not-found means a missing JDK. Do not blame every failure on toolchain settings.

### Exercise 13 — Why Does `runOn21` Automatically Trigger `compileJava`?

**Answer:** `classpath` uses **`sourceSets.main.runtimeClasspath`**, a Gradle `FileCollection` linked to source-set outputs and task dependencies; Gradle automatically schedules the required `classes`/`compile` tasks. Avoid passing `build/classes` strings and manually wiring fragile `dependsOn` links.

### Exercise 14 — When Is Vendor Pinning Needed?

**Answer:** When reproducing vendor-specific bugs or enforcing corporate policy for a specific vendor. If the goal is simply Java 21, leave vendor unconstrained to avoid unnecessary `No matching toolchains` failures.

### Exercise 15 — How Do You Verify Output Is Java 17?

**Answer:** Run **`javap -verbose`** on `App.class` to confirm **`major version: 61`**, and execute `App` on JDK 17. These are two complementary checks: bytecode target and runtime behavior.

---

## 16. Pre-CI/Production Checklist

- [ ] Clearly distinguished **Gradle Daemon JVM**, compiler, `Test` runtime, and `JavaExec` runtime?
- [ ] Decided between explicit **project-level toolchain** vs. task-level overrides?
- [ ] Assigned **`JavaCompile.javaCompiler`** from **`compilerFor`**?
- [ ] Assigned **`Test.javaLauncher` / `JavaExec.javaLauncher`** from **`launcherFor`**?
- [ ] All toolchain Providers avoid hardcoded paths and avoid premature `.get()` calls?
- [ ] **`options.release`** matches the committed API/bytecode compatibility contract?
- [ ] Compiler JDK is new enough to support the `--release` target?
- [ ] Test classes have a target no higher than the JVM executing the tests?
- [ ] Runtime dependencies are also compatible with the active JVM versions?
- [ ] Custom `Test` tasks specify `testClassesDirs`, `classpath`, and test framework setup?
- [ ] Custom `JavaExec` tasks specify proper `runtimeClasspath`/`mainClass`?
- [ ] Executed **`./gradlew -q javaToolchains`** on CI or documented JDK provisioning?
- [ ] Toolchain resolver/installed JDKs match version, vendor, and architecture?
- [ ] Verified **`Runtime.version().feature()`** and **`javap` major version**?
- [ ] Tests run on the lowest JVM supported by the product?
- [ ] No conflicting scripts/plugins overwrite `javaLauncher`/`javaCompiler` simultaneously?
- [ ] Gradle Wrapper is compatible with the JDKs used for running and compiling?
- [ ] If using JUnit, Maven dependencies/repositories come from vetted sources?
- [ ] CI runs all required tasks rather than only **`build`**, which skips custom `Test` tasks?
- [ ] Toolchain changes live in reviewed build scripts or convention plugins?

## Official Gradle Documentation

- [Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): project-level and per-task configuration, `compilerFor`/`launcherFor`, discovery, auto-provisioning, vendors, and Daemon.
- [JavaToolchainService Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JavaToolchainService.html): service API for `JavaCompiler`, `JavaLauncher`, and `JavadocTool`.
- [JavaCompile task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.JavaCompile.html): `javaCompiler` and `JavaCompile` properties.
- [CompileOptions task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html): `options.release`, encoding, and compiler options.
- [Test task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `javaLauncher`, `testClassesDirs`, `classpath`, `testLogging`, and testing frameworks.
- [JavaExec task API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html): `javaLauncher`, `mainClass`, `classpath`.
- [Java plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `sourceSets`, `compileJava`, `compileTestJava`, and lifecycle tasks.
- [Application plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` task and `mainClass`.
- [JVM Toolchains Plugins](https://docs.gradle.org/current/userguide/jvm_toolchains_plugins.html): `javaToolchains` extension, auto-applied plugin, settings toolchain management.
- [Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html): which Java versions are supported by Gradle for running Gradle itself vs. as toolchains.

**Conclusion:** A solid configuration does not stop at “project uses Java 17”—it specifies **which `javac` version**, **which JVM the output must support**, **which Java executes tests**, and **which Java executes the app**. In Gradle, **`JavaCompile` takes a `JavaCompiler` from `compilerFor`**, while **`Test` and `JavaExec` take a `JavaLauncher` from `launcherFor`**. Combining **task-level toolchains + `options.release` + JVM compatibility tests** keeps builds flexible, predictable, and verifiable on both developer laptops and CI.
