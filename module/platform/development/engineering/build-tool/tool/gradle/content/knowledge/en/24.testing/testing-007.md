# Configuring Heap, JVM Args, System Properties, and Test Logging in Gradle

## 1. Context: Why Do Tests Behave Differently from the Application or CI?

A Java test suite may run smoothly on a laptop yet fail in CI due to memory, Java runtime, JVM arguments, system properties, or logging configuration. Familiar symptoms include:

- `java.lang.OutOfMemoryError: Java heap space` when the test suite allocates many objects.
- A test reading `System.getProperty("app.profile")` sees `null` even though the developer passed `-Dapp.profile=ci` to Gradle.
- A test contains `System.out.println(...)`, yet no output appears in the console.
- Re-running tests shows `UP-TO-DATE`, so no new logs appear.
- Parallel tests contend over databases, files, or ports.
- Stack traces in CI are truncated, making root-cause diagnosis difficult.
- The test Java process is killed by the OS because total memory exceeds the container limit, even though `maxHeapSize` seemed reasonable.

These scenarios must be addressed on **Gradle's `Test` task**. The `java` or `java-library` plugin creates the `test` source set and the `test` task of type `org.gradle.api.tasks.testing.Test`; the `application` plugin also integrates Java support. The `Test` task executes tests inside **one or more separate JVM processes** distinct from the JVM running the Gradle daemon.

This lesson belongs to the **Testing** topic of the **Gradle Build Tool** module. It focuses on four groups of settings:

1. **Heap:** `minHeapSize`, `maxHeapSize`, and total memory budgeting.
2. **JVM args:** `jvmArgs(...)` and JVM flags of the **test worker process**.
3. **System properties:** `systemProperty(...)`/`systemProperties(...)` and the difference between `-P` and `-D`.
4. **Test logging:** `testLogging`, `events(...)`, `showStandardStreams`, `exceptionFormat`, and test reports.

After this lesson, you will be able to configure a working Java 17 + JUnit Jupiter project, verify stdout, reproduce property/logging issues, and choose an appropriate CI configuration without masking real failures.

## 2. First, Distinguish the Three JVM Layers

A Java build can involve multiple processes:

~~~text
Terminal or IDE
       |
       v
Gradle client / Gradle daemon JVM
       |  configured via Gradle runtime/JVM settings
       |
       +--------------------> JavaCompile task
       |                      JDK compiler/toolchain (javac)
       |
       +--------------------> Test task
                                 |
                                 +--> Test worker JVM #1
                                 |     -Xms, -Xmx
                                 |     jvmArgs(...)
                                 |     -Dsystem.properties
                                 |     JUnit Platform / JUnit Jupiter
                                 |
                                 +--> Test worker JVM #2 (if parallelized)
                                       same task config, separate process
~~~

**Key point:** `org.gradle.jvmargs=-Xmx2g` in `gradle.properties` primarily configures the **JVM running the Gradle daemon**; it does not automatically grant a 2 GiB heap to test worker JVMs.

Conversely, configuring:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"
}
~~~

sets the heap limit for **each JVM test worker** launched by the task, without changing the Gradle daemon's heap limit or the production application's heap.

### 2.1. Quick Comparison Table

| What you want to configure | Appropriate API / Place | Do not confuse with |
| --- | --- | --- |
| Gradle daemon heap | `org.gradle.jvmargs`, daemon JVM options | Test worker heap |
| Test JVM heap | `Test.minHeapSize`, `Test.maxHeapSize` | `JavaCompile` heap or Gradle daemon |
| Test worker JVM flags | `Test.jvmArgs(...)` | `gradle --info`, `gradle --stacktrace` |
| Properties tests read via `System.getProperty` | `Test.systemProperty(...)` | Gradle `-P` unless forwarded |
| Toolchain/JDK running tests | `Test.javaLauncher`, Java toolchain | `System.getProperty("java.version")` of the daemon |
| Logging of test cases | `Test.testLogging` | General Gradle build logging |
| Test result files | `Test.reports`, `build/test-results` | Console lines alone |
| Parallel test processes | `Test.maxParallelForks` | Gradle `--parallel` across projects |

To investigate memory, logging, and version errors, first identify **which process actually failed** before changing settings.

## 3. Configuring Heap: `minHeapSize` and `maxHeapSize`

### 3.1. What Is the Heap?

The Java heap is the memory area where the JVM allocates most Java objects. Two common flags:

- `-Xms`: **initial** heap size.
- `-Xmx`: **maximum** heap limit.

The Gradle `Test` API exposes two matching properties:

~~~kotlin
tasks.named<Test>("test") {
    minHeapSize = "128m"
    maxHeapSize = "512m"
}
~~~

Equivalent intent:

~~~text
Test worker JVM: -Xms128m -Xmx512m
~~~

`"128m"` and `"512m"` are size strings accepted by the JVM/Gradle. Choose numbers based on actual workload needs and machine/container limits; there is no “one right number” for every test suite.

### 3.2. Kotlin DSL vs. Groovy DSL

Kotlin DSL (`build.gradle.kts`):

~~~kotlin
tasks.withType<Test>().configureEach {
    minHeapSize = "128m"
    maxHeapSize = "512m"
}
~~~

Groovy DSL (`build.gradle`):

~~~groovy
tasks.withType(Test).configureEach {
    minHeapSize = '128m'
    maxHeapSize = '512m'
}
~~~

`tasks.withType<Test>().configureEach` applies to **all `Test` tasks** in the **current project**, including test tasks registered later. `tasks.named<Test>("test")` configures only the task named `test`. If a project has `integrationTest`, `functionalTest`, etc., you may want shared or per-task settings depending on requirements.

### 3.3. `minHeapSize` Does Not Mean “The JVM Can Only Use 128 MiB”

`minHeapSize` affects the initial heap size; `maxHeapSize` sets the maximum heap. The JVM also uses **off-heap memory**:

- Metaspace holding class metadata.
- Thread stacks.
- JIT/code cache.
- Native/direct buffers.
- JVM native allocations.
- Process memory and native libraries.
- I/O data held by the OS page cache (not all of which belongs to the test JVM's RSS).

Thus, a test process with `-Xmx512m` **does not guarantee total RSS ≤ 512 MiB**. When killed by the Linux OOM-killer or container runtime, raising `-Xmx` can actually make things worse.

### 3.4. Do Not Mix Overlapping Heap Flags

Pattern to avoid:

~~~kotlin
tasks.named<Test>("test") {
    maxHeapSize = "512m"
    jvmArgs("-Xmx2g") // Two places configuring Xmx, causing confusion.
}
~~~

Even though the launcher builds a command line in some order, **do not rely on flag ordering** to guess which one wins. Pick one primary mechanism: `maxHeapSize`/`minHeapSize` for heap, and reserve `jvmArgs(...)` for other JVM flags.

### 3.5. Total Memory Budget When Multiple Workers Run

Example:

~~~kotlin
tasks.named<Test>("test") {
    maxHeapSize = "512m"
    maxParallelForks = 4
}
~~~

If 4 test workers run concurrently, **just the heap upper bounds alone** sum to around 4 × 512 MiB = 2 GiB; add the Gradle daemon, compiler, Metaspace, native memory, and OS/process overhead and total usage is even higher.

In a 2 GiB CI container, that configuration is very likely to be OOM-killed, especially if other tasks run concurrently. Possible remedies:

- Lower `maxParallelForks` to 1 or 2.
- Increase the runner's memory limit when justified.
- Reduce memory consumption in test fixtures, split test suites, or clean up resources.
- Constrain task concurrency at the project level.
- Monitor real memory usage and increase heap only when the actual error is `Java heap space`.

**Do not use CPU core count alone to deduce a memory-safe parallel worker count.**

## 4. JVM Args: What Does `jvmArgs(...)` Do?

`jvmArgs(...)` passes extra **JVM options** when Gradle launches the **test worker JVM**.

Example:

~~~kotlin
tasks.named<Test>("test") {
    jvmArgs("-ea")
    jvmArgs("-Ddemo.jvm.flag=enabled")
}
~~~

- `-ea` enables Java assertions in the JVM (Gradle normally enables assertions for tests; this makes the intent explicit).
- `-Ddemo.jvm.flag=enabled` sets a JVM system property.
- `-XX:...` flags control GC, heap dumps, JIT, etc., depending on Java version and environment.

### 4.1. A Concrete, Review-Friendly Configuration

~~~kotlin
tasks.named<Test>("test") {
    minHeapSize = "128m"
    maxHeapSize = "512m"

    jvmArgs(
        "-ea",
        "-Ddemo.jvm.flag=enabled"
    )
}
~~~

If your only goal is passing a system property, `systemProperty("demo.jvm.flag", "enabled")` usually expresses the intent **more clearly** than a `-D` string inside `jvmArgs`.

### 4.2. `jvmArgs` Are Not Program Args

Java command:

~~~bash
java -Xmx512m -Ddemo.jvm.flag=enabled -cp out demo.HeapProbe one two
~~~

Here:

- `-Xmx512m` and `-Ddemo.jvm.flag=enabled` are **JVM options**, placed **before** the main class.
- `one two` are **program arguments** read by `main(String[] args)`.
- The `Test` task launches a test framework worker, not an arbitrary Java application; parameters for tests are passed via framework configuration, system properties, or fixtures rather than expecting `jvmArgs` to become `String[] args`.

In Gradle, `JavaExec`/`application:run` has `args(...)` for program arguments; `Test` is not a `JavaExec` task and has its own test launcher model.

### 4.3. Example Memory Diagnostic Flags

~~~kotlin
tasks.named<Test>("test") {
    jvmArgs(
        "-XX:+HeapDumpOnOutOfMemoryError"
    )
}
~~~

This HotSpot flag requests writing a heap dump upon eligible OOM errors. **Note:** heap dumps can be huge and contain sensitive data from test fixtures or credentials. In CI, specify a dedicated output path, access permissions, retention, and never publish dumps automatically.

To specify a path:

~~~kotlin
tasks.named<Test>("test") {
    jvmArgs(
        "-XX:+HeapDumpOnOutOfMemoryError",
        "-XX:HeapDumpPath=build/heapdumps"
    )
}
~~~

This is an illustrative configuration; ensure the output directory exists and is writable. With multiple concurrent workers, prevent processes from writing to the same filename; manage artifacts and paths per worker or CI conditions.

### 4.4. `--add-opens` and Java 17+

Some older libraries access JDK internals via reflection, causing `InaccessibleObjectException`. You may see workarounds like:

~~~kotlin
tasks.named<Test>("test") {
    jvmArgs(
        "--add-opens=java.base/java.lang=ALL-UNNAMED"
    )
}
~~~

This is **not** a default configuration to apply everywhere. It opens reflection access to a specific package, weakening encapsulation. Add it only when stack traces prove it is necessary, prefer upgrading dependencies/plugins to use public APIs, and keep it scoped to the affected test workers.

### 4.5. Warning About Obsolete JVM Flags

Never copy `-XX` flags from old blog posts without checking your JDK. For instance, `-XX:MaxPermSize` is obsolete and invalid on modern JVMs. Java 17 differs from Java 8 in GC defaults, metadata, and module access. An `Unrecognized VM option` prevents the test worker from **starting at all**, even if Java source and test code are completely valid.

## 5. `systemProperty` and `systemProperties`

A system property is a **key-value pair inside a JVM process**, readable via:

~~~java
String value = System.getProperty("demo.test.profile");
~~~

In Gradle Kotlin DSL:

~~~kotlin
tasks.named<Test>("test") {
    systemProperty("demo.test.profile", "ci")
}
~~~

Or multiple values:

~~~kotlin
tasks.named<Test>("test") {
    systemProperties(
        mapOf(
            "demo.test.profile" to "ci",
            "feature.alpha" to "on"
        )
    )
}
~~~

Groovy DSL:

~~~groovy
tasks.named('test', Test) {
    systemProperty 'demo.test.profile', 'ci'
    systemProperties([
        'feature.alpha': 'on',
        'feature.beta': 'off'
    ])
}
~~~

Setting properties on the `Test` task causes Gradle to pass them to the **forked test JVM**. This is how `System.getProperty(...)` reads them inside JUnit tests.

### 5.1. Distinguishing `-P` and `-D`

Two similar-looking CLI options with different namespaces:

~~~bash
./gradlew test -PtestProfile=ci
./gradlew test -Ddemo.test.profile=ci
~~~

- `-PtestProfile=ci` sets a **Gradle project property**, accessed via `providers.gradleProperty("testProfile")`.
- `-Ddemo.test.profile=ci` sets a **system property of the Gradle process**, accessed via `providers.systemProperty("demo.test.profile")` in Gradle build logic.
- **Do not assume by default** that `-D...` on the command line is automatically forwarded as a system property of the test worker JVM.
- Reliable approach: explicitly map the desired value from Gradle configuration into `Test.systemProperty(...)`.

Kotlin DSL example:

~~~kotlin
val testProfile = providers.gradleProperty("testProfile")
    .orElse("local")

tasks.named<Test>("test") {
    systemProperty("demo.test.profile", testProfile.get())
}
~~~

CLI:

~~~bash
./gradlew test -PtestProfile=ci
~~~

Test reads:

~~~java
System.getProperty("demo.test.profile") // "ci"
~~~

The comment above shows the **expected value**, not a complete program. `Provider.get()` during task configuration is tracked by Gradle as a configuration input when using appropriate APIs; for complex custom tasks or advanced Configuration Cache requirements, review dedicated task input/provider wiring.

### 5.2. If the Team Wants to Use `-D` on the CLI

You can forward it explicitly:

~~~kotlin
val profileFromGradleSystemProperty =
    providers.systemProperty("demo.test.profile").orElse("local")

tasks.named<Test>("test") {
    systemProperty(
        "demo.test.profile",
        profileFromGradleSystemProperty.get()
    )
}
~~~

When running:

~~~bash
./gradlew test -Ddemo.test.profile=ci
~~~

the JUnit test worker receives `demo.test.profile=ci`. Do not write two mechanisms forwarding both `-P` and `-D` for the same key and guess which takes precedence; if both must be supported, define an explicit **precedence policy** in build logic.

### 5.3. Environment Variables Are Not System Properties

~~~kotlin
val apiMode = providers.environmentVariable("TEST_MODE")
    .orElse("local")

tasks.named<Test>("test") {
    systemProperty("demo.test.profile", apiMode.get())
}
~~~

`TEST_MODE` is an environment variable; `demo.test.profile` is a Java system property. Gradle performs an **intentional mapping**. Application/test code can read env vars directly with `System.getenv("TEST_MODE")`, yet for reproducible, machine-independent tests, it is better to model configuration explicitly as task inputs/properties.

Never write secrets from environment variables into test logs or JUnit XML. Doing so can cause CI to expose passwords or tokens even if logs are filtered elsewhere.

### 5.4. System Properties Can Affect the JVM Before Code Runs

For example, `user.timezone` or `java.io.tmpdir` may be read early by the JVM or frameworks. If the goal is startup configuration, set it with `Test.systemProperty(...)` so it is present when the test worker JVM boots. Do not assume calling `System.setProperty(...)` midway through a test has the same effect as a JVM startup flag for every component.

### 5.5. Avoid Tests Modifying Shared System Properties Without Restoring Them

If one test runs:

~~~java
System.setProperty("demo.test.profile", "override");
~~~

another test in the same **worker JVM** can observe that state, causing flaky tests or order dependence. If modification is unavoidable:

- Save the previous value and restore it in `@AfterEach`/`finally`.
- Disable parallel execution within the same JVM when mutating global state.
- Prefer dependency injection of configuration into the class under test.
- Isolate into a separate fork when shared global state cannot be avoided.

Gradle's `systemProperty` is applied at test worker startup and does not automatically reset after each test method.

## 6. `testLogging`: Seeing the Right Level of Detail

Gradle has multiple log levels: `QUIET`, `WARNING`, `LIFECYCLE`, `INFO`, and `DEBUG`. `Test.testLogging` controls **test events** printed to the console; it differs from the overall **Gradle build log level**.

Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

tasks.named<Test>("test") {
    testLogging {
        events("passed", "skipped", "failed")
        showStandardStreams = true
        exceptionFormat = TestExceptionFormat.FULL
        showExceptions = true
        showCauses = true
        showStackTraces = true
    }
}
~~~

Effects:

- `passed`: logs test methods that passed.
- `skipped`: logs events for skipped/disabled tests.
- `failed`: logs test failures.
- `showStandardStreams = true`: displays stdout and stderr from the test JVM via test logging.
- `exceptionFormat = FULL`: prints fuller stack traces than `SHORT` when exceptions are logged.
- `showExceptions/showCauses/showStackTraces`: controls which parts of an exception are shown.

### 6.1. What Events Does `TestLogEvent` Offer?

Common events:

| Event | When? |
| --- | --- |
| `STARTED` | A test or suite begins |
| `PASSED` | A test completes successfully |
| `FAILED` | A test fails |
| `SKIPPED` | A test is skipped |
| `STANDARD_OUT` | A test writes to `System.out` |
| `STANDARD_ERROR` | A test writes to `System.err` |

You can use the enum instead of strings:

~~~kotlin
import org.gradle.api.tasks.testing.logging.TestLogEvent

tasks.named<Test>("test") {
    testLogging {
        events(
            TestLogEvent.PASSED,
            TestLogEvent.SKIPPED,
            TestLogEvent.FAILED
        )
        showStandardStreams = true
    }
}
~~~

Using the enum gives IDE autocomplete. For simple scripts, `events("passed", "skipped", "failed")` is supported by Gradle.

### 6.2. `showStandardStreams` Differs from `events("passed")`

A test containing:

~~~java
System.out.println("READY");
System.err.println("DIAGNOSTIC");
~~~

does not automatically force Gradle to print those two lines at every log level. With `showStandardStreams=true`, Gradle emits stdout/stderr from the test worker into event logging under headings for the test class/method.

**Do not confuse** output from the test JVM with `println(...)` inside the Gradle build script. They originate from two different processes and are governed by different logging filters.

### 6.3. `ExceptionFormat` and Stack Traces

Two primary formats:

- `TestExceptionFormat.SHORT`: concise output, suitable when CI logs are large.
- `TestExceptionFormat.FULL`: fuller stack traces for debugging.

Example switching to short format:

~~~kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

tasks.named<Test>("test") {
    testLogging {
        events("failed")
        exceptionFormat = TestExceptionFormat.SHORT
    }
}
~~~

When investigating an exception with nested causes, use `FULL` and `showCauses=true`. To see stack traces of a **Gradle build error** (rather than a test assertion failure), `--stacktrace` on the CLI is a separate tool; the two settings do not replace each other.

### 6.4. Defaults Depend on the Log Level

According to Gradle docs, default test events vary by build log level:

| Gradle log level | Test events typically logged by default |
| --- | --- |
| `QUIET`/`WARNING`/`ERROR` | Routine test events are not printed |
| `LIFECYCLE` | Test failures, usually with short stack traces |
| `INFO` | Failures, skipped, and standard output/error |
| `DEBUG` | More detailed events and full stack traces |

`testLogging` can customize the defaults, yet the **Gradle log level remains the overarching filter**. Do not run with `-q` and conclude `showStandardStreams` is “broken” simply because lifecycle-level lines are suppressed.

### 6.5. `--info`, `--debug`, and `--stacktrace` Differ

~~~bash
./gradlew test --info
./gradlew test --debug
./gradlew test --stacktrace
~~~

- `--info`: increases overall build verbosity and test logging per the `INFO` configuration.
- `--debug`: produces massive output (and easily leaks sensitive data); should not be enabled by default in CI.
- `--stacktrace`: adds stack traces for Gradle build failures; not a per-JUnit-assertion setting.
- `testLogging { exceptionFormat = FULL }`: formats exceptions **in test event logs**.

If you only want to see `System.out` of a specific test, prefer `showStandardStreams=true` combined with test filtering rather than global `--debug`.

### 6.6. Avoiding “Log Flooding” in CI

A team with tens of thousands of test methods may not want every `PASSED` event logged, especially with parallel tests. CI configuration can log only failures:

~~~kotlin
tasks.named<Test>("test") {
    testLogging {
        events("failed", "skipped")
        showStandardStreams = false
        exceptionFormat = TestExceptionFormat.FULL
    }
}
~~~

Still retain **JUnit XML/HTML reports** to trace pass counts and exceptions. Never silence logs by skipping tests or making the test task report `SUCCESS` when failures exist.

## 7. A Runnable Java 17 + JUnit Jupiter Project

This hands-on project demonstrates all four topics together:

- `Test.minHeapSize` and `Test.maxHeapSize` set memory for the forked JVM.
- `jvmArgs("-Ddemo.jvm.flag=enabled")` sets an illustrative JVM flag.
- `systemProperty("demo.test.profile", ...)` passes Gradle's `-PtestProfile` to tests.
- `testLogging.events(...)` and `showStandardStreams` display a test's stdout/stderr in the log.

JUnit versions are pinned for reproducibility. You need JDK 17, a compatible Gradle version, and network access or a Maven Central cache for initial dependency resolution.

### 7.1. Directory Tree

~~~text
gradle-test-config-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    ├── main/
    │   └── java/
    │       └── demo/
    │           ├── Calculator.java
    │           └── HeapProbe.java
    └── test/
        └── java/
            └── demo/
                └── CalculatorTest.java
~~~

The root project does not require an application entry point. The `java` plugin provides the `test` task. `HeapProbe` is a standalone Java class runnable with `javac`/`java` so you can observe JVM option behavior directly.

### 7.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-test-config-lab"
~~~

### 7.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat
import org.gradle.api.tasks.testing.logging.TestLogEvent

plugins {
    id("java")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // BOM aligns versions across JUnit 5 modules.
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val testProfile = providers.gradleProperty("testProfile")
    .orElse("local")

tasks.named<Test>("test") {
    useJUnitPlatform()

    // Heap of EACH test worker JVM, not the Gradle daemon.
    minHeapSize = "128m"
    maxHeapSize = "512m"

    // Use -D in jvmArgs to illustrate the JVM options mechanism.
    jvmArgs("-Ddemo.jvm.flag=enabled")

    // From Gradle project property to test worker system property.
    systemProperty("demo.test.profile", testProfile.get())

    testLogging {
        events(
            TestLogEvent.PASSED,
            TestLogEvent.SKIPPED,
            TestLogEvent.FAILED
        )
        showStandardStreams = true
        exceptionFormat = TestExceptionFormat.FULL
        showExceptions = true
        showCauses = true
        showStackTraces = true
    }
}
~~~

This is the **entire build script**, not a snippet needing extra plugins. Explanation:

1. `id("java")` creates compile/test tasks and the test source set.
2. `mavenCentral()` resolves JUnit artifacts; the project uses a Java 17 toolchain.
3. JUnit BOM `5.11.4` aligns JUnit Jupiter/Platform modules; `testRuntimeOnly("junit-platform-launcher")` declares the launcher explicitly.
4. `useJUnitPlatform()` tells Gradle to run JUnit Jupiter tests via JUnit Platform.
5. `minHeapSize`/`maxHeapSize` apply to forked test JVMs.
6. `jvmArgs("-Ddemo.jvm.flag=enabled")` sets a property in the test worker; in production prefer `systemProperty` when the intent is just a `-D` property.
7. `testProfile` reads `-PtestProfile` or falls back to `local`.
8. `testLogging` logs pass/fail/skip and test standard streams, with full exception traces on failure.
9. Do not use `org.gradle.jvmargs` to configure test heap; they are separate processes.
10. Do not call `tasks.register("test")` because the Java plugin already creates `test`.

**Dependency versions:** the example pins JUnit 5.11.4 for ease of learning; in real projects, select a verified BOM/launcher and update per project policy. Java 17 meets the baseline for this example set.

### 7.4. `Calculator.java`

Create `src/main/java/demo/Calculator.java`:

~~~java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return a + b;
    }
}
~~~

Valid Java 17 class with no external dependencies.

### 7.5. `HeapProbe.java`

Create `src/main/java/demo/HeapProbe.java`:

~~~java
package demo;

public final class HeapProbe {
    private HeapProbe() {
    }

    public static void main(String[] args) {
        System.out.println(
                "mode=" + System.getProperty("demo.test.profile", "missing"));
        System.out.println(
                "flag=" + System.getProperty("demo.jvm.flag", "missing"));
        System.out.println(
                "assertions=" + HeapProbe.class.desiredAssertionStatus());
    }
}
~~~

This class illustrates that JVM flags and properties are loaded **before `main` starts**, and that `-ea` controls assertion status. It does not participate in JUnit tests unless invoked intentionally.

### 7.6. `CalculatorTest.java`

Create `src/test/java/demo/CalculatorTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

public final class CalculatorTest {

    @Test
    void additionWorks() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void propertyAndJvmArgReachTestWorker() {
        String profile = System.getProperty("demo.test.profile");
        String flag = System.getProperty("demo.jvm.flag");

        assertNotNull(profile);
        assertFalse(profile.isBlank());
        assertEquals("enabled", flag);

        System.out.println("TEST_PROFILE=" + profile);
        System.err.println("JVM_FLAG=" + flag);
    }
}
~~~

Both test methods use valid **JUnit Jupiter 5** syntax and Java 17. `public` is optional for Jupiter test methods; JUnit Platform discovers `@Test`.

### 7.7. First Run with the Default Profile

From the `gradle-test-config-lab` root:

~~~bash
gradle clean test
~~~

If the project already has a Wrapper, replace `gradle` with `./gradlew` (macOS/Linux) or `gradlew.bat` (Windows). In a brand-new project **without a Wrapper**, `./gradlew` does not exist yet; a compatible local Gradle installation is needed to generate the Wrapper when desired.

**Expected behavior:**

- Gradle compiles `Calculator.java` and `HeapProbe.java`.
- Gradle compiles `CalculatorTest.java` with the JUnit Jupiter dependency.
- `Test` spawns a separate JVM with heap bounds, the JVM flag, and the system property.
- Both tests **pass**.
- Console displays headings/test method names per Gradle version, `PASSED` events, and stdout/stderr lines.

In the log, look for the **two lines emitted by the test method**:

~~~text
TEST_PROFILE=local
JVM_FLAG=enabled
~~~

These two lines are the **actual test stdout/stderr payload**, not a promise of the entire Gradle console output or test method execution order. `JVM_FLAG` is written via `System.err`, which Gradle may wrap under a `STANDARD_ERROR` event.

### 7.8. Changing the Profile with Gradle `-P`

~~~bash
gradle test --rerun-tasks -PtestProfile=ci
~~~

The test method emits:

~~~text
TEST_PROFILE=ci
JVM_FLAG=enabled
~~~

Meaning:

- `-PtestProfile=ci` is the project property read by the build script.
- `systemProperty("demo.test.profile", testProfile.get())` forwards it to the worker.
- `jvmArgs("-Ddemo.jvm.flag=enabled")` still sets `demo.jvm.flag`.
- `--rerun-tasks` forces the test to re-run even when Gradle would otherwise mark it `UP-TO-DATE`.

**Do not confuse:** the test log also includes `BUILD SUCCESSFUL`, test counts, task messages, and timing; those lines do not have a single fixed stdout format in this lesson.

### 7.9. Running Only One Test Method

~~~bash
gradle test --tests "demo.CalculatorTest.propertyAndJvmArgReachTestWorker" --rerun-tasks
~~~

Gradle filters the specified test method. With the default profile, the log payload remains:

~~~text
TEST_PROFILE=local
JVM_FLAG=enabled
~~~

If `--tests` reports “No tests found”, check the fully qualified class/method, `useJUnitPlatform()`, test runtime engine, and source path. Do not use test filtering to hide other failing tests in CI.

### 7.10. Reading Test Reports Even When Console Output Is Trimmed

After `gradle test`, the Java plugin typically produces:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-demo.CalculatorTest.xml
~~~

- **HTML:** open `build/reports/tests/test/index.html` to view suites, tests, outcomes, failures, and output per report design.
- **JUnit XML:** suited for CI reporters and test result parsers.
- **Console logging:** handy for quick terminal inspection, not a replacement for report files.

These paths apply to the Java plugin's default `test` task when reports are enabled and output locations are unchanged. Custom `Test` tasks have corresponding names and report locations.

## 8. Verifying JVM Flags Independently with `javac`/`java` (Without JUnit)

To isolate Gradle/JUnit issues from JVM flags, you can compile `HeapProbe` standalone.

### 8.1. macOS/Linux

~~~bash
mkdir -p out
javac -d out src/main/java/demo/HeapProbe.java
java -Xms128m -Xmx512m -ea \
  -Ddemo.test.profile=ci \
  -Ddemo.jvm.flag=enabled \
  -cp out demo.HeapProbe
~~~

**Exact stdout of the Java program:**

~~~text
mode=ci
flag=enabled
assertions=true
~~~

`assertions=true` comes from `-ea` enabling assertions for the class; `mode` and `flag` come from `-D`. The program **does not print the exact heap limit** because the value reported by the JVM can be adjusted/rounded by GC and flags.

### 8.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -d out src\main\java\demo\HeapProbe.java
java -Xms128m -Xmx512m -ea -Ddemo.test.profile=ci -Ddemo.jvm.flag=enabled -cp out demo.HeapProbe
~~~

Stdout matches Section 8.1. The PowerShell command above uses JVM flags without spaces; for values containing spaces, quote appropriately for the shell.

### 8.3. Do Not Pass JVM Args After the Class Name

Wrong:

~~~bash
java -cp out demo.HeapProbe -Ddemo.jvm.flag=enabled
~~~

`-Ddemo.jvm.flag=enabled` **after** the class name is a **program argument** inside `String[] args`, not a VM option. `HeapProbe` does not read `args`, so it prints `flag=missing` unless another source sets that property.

Right:

~~~bash
java -Ddemo.jvm.flag=enabled -cp out demo.HeapProbe
~~~

This experiment isolates Java command syntax from Gradle's `Test` API. It does not prove Gradle's launcher generates the right flags; run the JUnit lab in Section 7 to verify Gradle.

## 9. Gradle Daemon JVM vs. Test Worker JVM

Three configuration scopes are frequently mixed up:

### 9.1. `gradle.properties`: `org.gradle.jvmargs`

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

This targets the **Gradle JVM/daemon**, helpful when Gradle configuration, the task graph, or annotation processing faces memory pressure. It **does not** set `-Xmx2g` for test workers.

Never store passwords or tokens directly in a committed `gradle.properties`. Also note that `file.encoding` cannot replace explicitly specifying UTF-8 in code when serializing data.

### 9.2. `build.gradle.kts`: `Test.maxHeapSize`

~~~kotlin
tasks.named<Test>("test") {
    maxHeapSize = "768m"
}
~~~

Applies only to the `test` task, per forked worker JVM. If CI runs multiple workers or multiple Gradle projects concurrently, total memory can far exceed 768 MiB.

### 9.3. `java.toolchain`: JDK Used by the Test Launcher

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Selects the Java toolchain for supported JVM tasks. To specify a `Test` launcher explicitly:

~~~kotlin
tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
~~~

When tests are compiled targeting Java 21 yet executed on Java 17, the test worker JVM can fail with `UnsupportedClassVersionError`. Increasing heap **cannot fix** a bytecode mismatch; check the Java compiler target and runtime.

## 10. Parallel Forks, `forkEvery`, and Memory

### 10.1. `maxParallelForks`

~~~kotlin
tasks.named<Test>("test") {
    maxParallelForks = 2
    maxHeapSize = "512m"
}
~~~

Up to two parallel test worker processes can run **within this task**, depending on test count, Gradle worker resources, and build scheduling. Increasing `maxParallelForks` does not guarantee shorter runtimes because tests may contend over CPU, disk, ports, databases, or memory.

### 10.2. `forkEvery`

~~~kotlin
tasks.named<Test>("test") {
    forkEvery = 25
}
~~~

This instructs Gradle to restart a test process after a certain number of **test classes** processed (Gradle counts by class), helping limit state accumulation in long-lived workers. `0` is the default, meaning no forced fork at a class threshold.

**Do not confuse** `forkEvery = 1` with “one JVM per `@Test` method”. It corresponds to forking after each **test class**, which incurs heavy startup overhead and can slow down the test suite.

### 10.3. When Tests Leak State

If tests mutate `System.setProperty`, static caches, thread-locals, or global singletons without restoring them, running multiple test classes in one JVM causes flaky results. Preferred fixes:

1. Fix test setup/teardown and close resources.
2. Separate fixtures, test data, and file paths per worker.
3. Use `@TempDir` and test framework isolation.
4. As a last resort, try lowering `forkEvery` to bound state leakage.
5. Increase parallelism only after proving tests do not contend on shared state.

`forkEvery` is an **isolation/resource-reuse management lever**, not a root-cause fix for a test mutating shared global state.

### 10.4. Budgeting Memory for CI

Suppose a CI runner has 4 GiB RAM; the build consumes:

- Gradle daemon heap: 1 GiB (excluding native).
- Two test workers: up to 512 MiB heap each.
- Java compiler, Kotlin daemon (if present), Metaspace, and OS.
- Databases, Testcontainers, or Docker sidecars if used by integration tests.

The sum can hit the memory limit even though each individual `maxHeapSize` looks “small”. When seeing exit code 137 or killed processes, check **OOM killer / container memory events**, not just increasing Java heap.

## 11. Logging When Tests Fail, Skip, or Print Stdout/Stderr

### 11.1. Logging Pass Events

~~~kotlin
tasks.named<Test>("test") {
    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

Suitable when learning or for small test suites. With tens of thousands of tests, logging every pass makes output huge and harder to scan for failures.

### 11.2. Showing Only Failures + Full Exceptions

~~~kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

tasks.named<Test>("test") {
    testLogging {
        events("failed")
        exceptionFormat = TestExceptionFormat.FULL
        showExceptions = true
        showCauses = true
        showStackTraces = true
        showStandardStreams = false
    }
}
~~~

Suitable for normal CI; when investigating a tricky failure, enable streams or filter the specific test.

### 11.3. Console Logging vs. XML/HTML Reports

If `testLogging.events` does not print `PASSED` methods, **that does not mean they didn't run**. The `Test` task still collects results; HTML/XML reports contain the corresponding details. Conversely, enabling `showStandardStreams` does not automatically enable JUnit XML if reports were disabled elsewhere.

### 11.4. `testLogging.events` Is Not a Listener That Alters Outcomes

`testLogging` controls **presentation of test events**. It does not replace assertions, turn a failing test into passing, or decide framework discovery. To change test selection, use `--tests`, `filter`, or JUnit tags; to control execution, use the appropriate `Test`/JUnit APIs.

### 11.5. Test Logging Granularity

Gradle provides `minGranularity`, `maxGranularity`, and `displayGranularity` to adjust which suite/class/method level is printed. Levels may differ with parameterized or dynamic tests.

Illustrative example:

~~~kotlin
tasks.named<Test>("test") {
    testLogging {
        events("failed", "passed")
        minGranularity = 2
        maxGranularity = 3
        displayGranularity = 2
    }
}
~~~

Intent: prefer displaying test classes/methods rather than every synthetic suite wrapper. **Do not treat numbers 2 and 3 as immutable constants** when JUnit dynamic tests alter the hierarchy; verify against real output on your Gradle version.

### 11.6. Log Levels for Test Events vs. Plugin Logging

A plugin task has:

~~~kotlin
tasks.register("diagnose") {
    doLast {
        logger.lifecycle("Plugin/task diagnostic")
    }
}
~~~

`logger.lifecycle` belongs to Gradle's build logger; it is unrelated to `Test.testLogging.events("failed")`. Stdout/stderr from the test worker is captured separately by Gradle and associated with test descriptors where possible.

## 12. Intentional Local and CI Configuration Strategy

Instead of enabling every expensive flag on every run, you can create a CI profile controlled by a Gradle project property.

Kotlin DSL snippet (assuming the Java plugin is already applied):

~~~kotlin
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

val ciMode = providers.gradleProperty("ci")
    .map(String::toBoolean)
    .orElse(false)

tasks.named<Test>("test") {
    minHeapSize = "128m"
    maxHeapSize = if (ciMode.get()) "512m" else "768m"
    maxParallelForks = if (ciMode.get()) 1 else 2

    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
        showStandardStreams = !ciMode.get()
    }
}
~~~

Local run:

~~~bash
./gradlew test
~~~

CI run:

~~~bash
./gradlew test -Pci=true
~~~

This is a **configuration fragment**, not a standalone build script or mandatory setup for all projects. If parallelism needs to adapt to CI CPU/memory, use a provider or explicit CI policy instead of blindly reading `availableProcessors` and over-allocating forks.

When build logic calls `ciMode.get()` at configuration time, Gradle tracks the project property as a configuration input; however, advanced cacheable custom tasks still need explicit input declarations for anything affecting outputs. Never use an arbitrary `CI` variable as a secret backdoor for test results.

## 13. Complete Groovy DSL Equivalent for the Test Task

In `build.gradle` with the Java plugin:

~~~groovy
plugins {
    id 'java'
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
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

def testProfile = providers.gradleProperty('testProfile')
    .orElse('local')

tasks.named('test', Test) {
    useJUnitPlatform()

    minHeapSize = '128m'
    maxHeapSize = '512m'
    jvmArgs '-Ddemo.jvm.flag=enabled'
    systemProperty 'demo.test.profile', testProfile.get()

    testLogging {
        events 'passed', 'skipped', 'failed'
        showStandardStreams = true
        exceptionFormat = 'full'
        showExceptions = true
        showCauses = true
        showStackTraces = true
    }
}
~~~

With `settings.gradle`:

~~~groovy
rootProject.name = 'gradle-test-config-lab'
~~~

The three Java files from Section 7 remain unchanged. This is an **alternative Groovy DSL version** to the Kotlin DSL; do not keep both `build.gradle` and `build.gradle.kts` competing when you only want one script.

In Groovy, `events 'passed', 'skipped', 'failed'` and `exceptionFormat = 'full'` are Groovy DSL notation; Kotlin uses `events(...)` and the `TestExceptionFormat.FULL` enum for type safety.

## 14. When a Project Has Multiple Test Tasks

Many projects have unit tests, integration tests, functional tests, or suites from various plugins.

### 14.1. Common Configuration Across All `Test` Tasks

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"
    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
    }
}
~~~

`TestExceptionFormat` must be imported at the top of the script. With `configureEach`, `Test` tasks registered later also receive this configuration. It **does not create** an `integrationTest` source set or a new `Test` task.

### 14.2. Overriding `integrationTest` Separately

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxHeapSize = "1g"
    maxParallelForks = 1
    systemProperty("demo.test.profile", "integration")
}
~~~

This snippet is **valid only when a task named `integrationTest` has already been registered by a plugin or build logic**. In the sample project of Section 7 with only the Java plugin, `tasks.named<Test>("integrationTest")` will fail because no such task exists. Do not copy this snippet as a standalone runnable project.

### 14.3. Multi-Project Builds

`tasks.withType<Test>().configureEach` inside a single `build.gradle.kts` configures **only `Test` tasks belonging to that project**. If `:app` has `:app:test` and `:library` has `:library:test`, configuring `app` does not automatically alter `library`.

Share configuration via convention plugins or build logic applied by subprojects. Avoid arbitrary `allprojects { ... }` blocks when the team uses project isolation, Configuration Cache, and modern convention plugins.

## 15. Test Properties and Reproducibility of Results

### 15.1. Misconfiguration Can Cause a “False Pass”

Suppose a test reads:

~~~java
String mode = System.getProperty("demo.test.profile", "local");
~~~

If CI forgets to pass `-PtestProfile=ci`, the test silently runs under `local`. Therefore, in critical integration tests, **assert the expected mode** or require the property when no safe default exists.

Example explicit assertion when the environment must be CI:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

// Inside a @Test method in an existing test class:
assertEquals("ci", System.getProperty("demo.test.profile"));
~~~

This is an illustrative fragment, not a standalone Java program. Use it only when the pipeline fixes the input profile to `ci`.

### 15.2. Forwarding System Properties Too Broadly Causes Test Coupling

A configuration like:

~~~kotlin
tasks.named<Test>("test") {
    systemProperties(System.getProperties().mapKeys {
        it.key.toString()
    })
}
~~~

is an **anti-pattern**: it forwards every Gradle daemon property into the test worker, coupling tests to hidden state, risking secret leakage into the process, colliding with Java runtime properties, and hurting reproducibility.

Prefer **allowlisting specific keys**:

~~~kotlin
tasks.named<Test>("test") {
    systemProperty("demo.test.profile", "ci")
    systemProperty("feature.alpha", "on")
}
~~~

Do not forward the entire `System.getenv()` into `systemProperties(...)` in production CI for the same reason.

### 15.3. Never Print Secrets

If a token is passed via a property to test an external service, never do:

~~~java
System.out.println(System.getProperty("api.token"));
~~~

`showStandardStreams=true` and JUnit XML can persist that token inside CI artifacts. Check **presence/absence** instead, redact if needed, or use CI secret handling and isolated fixtures. System properties are not a secure secret store.

## 16. Test Logging Is Not Directly Tied to Java Language Assertions

Java has the `assert` statement:

~~~java
assert 2 + 2 == 4;
~~~

When `-ea` is enabled on the JVM, the assertion is checked; when disabled, the statement is skipped. **JUnit assertions** such as `assertEquals(4, 2 + 2)` are framework methods and execute whenever the test method runs, regardless of `-ea`.

Therefore:

- `jvmArgs("-ea")` controls **Java language assertions**.
- `useJUnitPlatform()` controls **JUnit test framework discovery/execution**.
- `testLogging.events(...)` controls **how test events are printed to the console**.
- `assertEquals(...)` actually checks logic inside tests.

Never use `jvmArgs("-ea")` as a substitute for JUnit dependencies or `useJUnitPlatform()`.

## 17. Verifying That JVM Configuration Actually Took Effect

### 17.1. Did the Test Worker Receive the `-D` Property?

In a JUnit test:

~~~java
assertEquals("enabled", System.getProperty("demo.jvm.flag"));
~~~

If this assertion passes, the property is present in the JVM running the test method. That is stronger real-world proof than merely reading a `jvmArgs` line.

### 17.2. Runtime `maxMemory` Does Not Necessarily Equal the Exact `Xmx` Number

~~~java
long maxBytes = Runtime.getRuntime().maxMemory();
System.out.println("MAX_HEAP_BYTES=" + maxBytes);
~~~

`maxBytes` depends on the JVM/GC and may not equal exactly 512 × 1024²; do not assert a fixed stdout value. If testing memory bounds, use a **reasonable range with tolerance**, inspect actual JVM flags, and monitor memory.

### 17.3. Using `jcmd` to Inspect Flags When Needed

If the JDK includes `jcmd` and policy permits attaching to the process:

~~~bash
jcmd
jcmd <PID> VM.flags
jcmd <PID> VM.system_properties
~~~

Here `<PID>` is a placeholder to replace with the actual process ID, **not** a literal to run. `jcmd` may require OS permissions and the same user; fast test workers may exit before you attach.

**Security:** `VM.system_properties` can contain secret values. Never paste the raw output into tickets or public logs without inspection. In CI, prefer verifying configuration via test assertions rather than process attach.

### 17.4. JVM Startup Failures Happen Before Any JUnit Logs

If an invalid flag is added:

~~~kotlin
tasks.named<Test>("test") {
    jvmArgs("-XX:NotARealFlag=1")
}
~~~

the test worker fails immediately at launch with `Unrecognized VM option`. In that case, `testLogging { events("failed") }` does not help because **no JUnit test methods ran**. Read the process startup output and Gradle stack trace, and remove the invalid flag.

This is an **intentionally broken configuration** to recognize the symptom; do not add it to the runnable project in Section 7.

## 18. Targeted Debugging of a Test Failure

### 18.1. Filter the Test and Increase Logging

~~~bash
./gradlew test \
  --tests "demo.CalculatorTest.propertyAndJvmArgReachTestWorker" \
  --rerun-tasks --info
~~~

In Windows Command Prompt, use a single line:

~~~bat
gradlew.bat test --tests "demo.CalculatorTest.propertyAndJvmArgReachTestWorker" --rerun-tasks --info
~~~

`--rerun-tasks` forces tasks to execute again instead of showing `UP-TO-DATE`. `--tests` filters the exact test method; `--info` shows detailed build and test logs.

### 18.2. Debugging the Test JVM with a Debugger

~~~bash
./gradlew test --debug-jvm
~~~

This typically launches the test worker in debug mode and **waits for a debugger to attach** on the port announced by Gradle (often 5005 for the worker). Without an attached debugger, the test run appears to “hang”.

- Do not use `--debug-jvm` in routine CI.
- Avoid exposing the debug port on public networks.
- Limit parallel forks while debugging to avoid port contention.
- This is **debugging the JVM process**, not the `--debug` logging flag.

### 18.3. Fail Fast

~~~kotlin
tasks.named<Test>("test") {
    failFast = true
}
~~~

When a failure occurs, Gradle attempts to stop executing remaining tests in the task as early as possible. Tests already running in parallel may still finish; do not assume `failFast` guarantees “exactly one failing test ran”.

In CI where collecting **all failures** is desired, keeping `failFast=false` is usually more helpful.

### 18.4. Dry Run Does Not Test Logic

~~~kotlin
tasks.named<Test>("test") {
    dryRun = true
}
~~~

This helps check framework discovery/selection, yet test bodies **do not execute**. Thus `BUILD SUCCESSFUL` in this mode does not prove code is tested. Never use `dryRun=true` to “fix” test failures.

## 19. Diagnosing Memory and Process Exit Errors

### 19.1. `OutOfMemoryError: Java heap space`

Symptom:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

If thrown from the **test JVM**, check:

1. Current `Test.maxHeapSize`.
2. Whether input data or test fixtures are unusually large.
3. Whether there is a memory leak or a collection retaining data too long.
4. Whether multiple test workers are running simultaneously and competing for RAM.
5. Whether test classes can be split, resources freed, or memory raised reasonably.

Raising heap from `256m` to `512m` helps workloads that genuinely need more memory, but cannot cure an unbounded memory leak.

### 19.2. Metaspace OOM

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Metaspace stores class metadata and is **separate from the Java heap**. Raising `maxHeapSize` is not guaranteed to fix it. Inspect classloading, dynamic proxies, test frameworks, and JVM Metaspace flags if limits are configured.

### 19.3. Unable to Create Native Thread

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

This can relate to OS thread/process limits, native memory, or too many workers/threads. Reduce `maxParallelForks` and thread pools, check container `ulimits` and real resources; simply increasing `-Xmx` can leave even less native memory available.

### 19.4. `Process finished with non-zero exit value 137`

Exit 137 often suggests the process received `SIGKILL` (e.g., container OOM-killer), though **that alone is not conclusive proof**. Check CI/container logs, `dmesg`/events where permitted, memory/CPU limits, and process trees. A test worker can be killed **before the JVM throws `OutOfMemoryError`**, leaving no JUnit stack trace.

### 19.5. Gradle Daemon OOM vs. Test Worker OOM

If the stack trace points to Gradle daemon heap, review `org.gradle.jvmargs` and build logic/tasks. If `Gradle Test Executor` or the test worker JVM hits OOM, adjust `Test.maxHeapSize`, forks, and test code. Never blindly change both.

### 19.6. Forking Too Many Workers Can Slow Tests Down

Suites with too few classes, disk/DB bottlenecks, or shared locks do not benefit from `maxParallelForks=8`. Benchmark on the same runner and examine wall time, peak RSS, CPU utilization, stability, and failure rate. Decide based on measurements.

## 20. Common Misconceptions

### Misconception 1: “`org.gradle.jvmargs=-Xmx2g` gives tests 2 GiB too”

False. The Gradle daemon JVM and test worker JVM are two separate layers.

### Misconception 2: “`maxHeapSize=512m` keeps the entire process under 512 MiB”

False. The JVM also uses Metaspace, stacks, code cache, native/direct memory, and multiple parallel workers may run.

### Misconception 3: “`maxParallelForks=4` shares a single 512m heap across four workers”

False. Each test worker is a separate JVM process with its own heap limit.

### Misconception 4: “`-PtestProfile=ci` automatically appears in `System.getProperty`”

False. `-P` is a Gradle project property; use `systemProperty(...)` to forward it.

### Misconception 5: “`-Dapp.profile=ci` passed to Gradle is guaranteed to forward to tests”

Do not assume it. Configure `Test.systemProperty(...)` explicitly.

### Misconception 6: “`System.getenv` and `System.getProperty` are the same”

False. Environment variables and Java system properties are two different namespaces.

### Misconception 7: “`jvmArgs` are program arguments”

False. JVM options precede the main class; program arguments are separate, and `Test` launches a framework worker.

### Misconception 8: “`showStandardStreams = true` prints every pass event”

False. Standard streams and `PASSED` events are different event types. You can enable streams while logging only failures for outcomes.

### Misconception 9: “`events('passed')` forces tests to re-run”

False. Gradle can still mark the task `UP-TO-DATE`; use `--rerun-tasks` or `clean test` to force re-execution.

### Misconception 10: “`--stacktrace` prints every full JUnit stack trace”

No. `--stacktrace` is for Gradle build failures; `TestExceptionFormat.FULL` is for test exceptions.

### Misconception 11: “Enabling `--debug` is the best way to see one `System.out`”

Unnecessary. `showStandardStreams=true` and `--tests` are targeted, far less noisy, and carry lower risk of leaking secrets.

### Misconception 12: “If `Test` succeeds, the HTML report automatically shows console streams”

Reports have their own structure and settings; inspect `build/reports/tests/test/index.html` and XML, without confusing reports with console output or version settings.

### Misconception 13: “`forkEvery=1` means a new process per test method”

No. The threshold counts **test classes**, unlike JUnit's per-method instance lifecycle.

### Misconception 14: “Java 17 plugin running on a Gradle JDK 21 daemon definitely runs tests on JDK 21”

No. The Java toolchain or `Test.javaLauncher` can specify a different JDK.

### Misconception 15: “A JUnit 5 test with `@Test` is enough for Gradle”

You need `useJUnitPlatform()` plus the JUnit Jupiter engine and launcher on the runtime classpath. Gradle 9 especially should not rely on JUnit libraries leaking from Gradle internals.

### Misconception 16: “Adding `-XX:HeapDumpOnOutOfMemoryError` is safe to auto-upload in CI”

Heap dumps can be massive and contain secrets; govern storage, retention, and access permissions.

### Misconception 17: “Always enable `failFast` to improve reliability”

Fail-fast saves time on the first failure, yet hides remaining failures in the run. Choose according to CI goals.

### Misconception 18: “Setting a system property in a test method does not affect other tests”

Within the same JVM, system properties are **process-global mutable state**. Tests become order-dependent unless reset.

## 21. Practical Configuration Selection Workflow

### Step 1. Confirm the Test Framework and Runtime

- Check that `plugins` applies `java`/`java-library`/`application` appropriately.
- Check `testImplementation` and `testRuntimeOnly`, JUnit Platform/Jupiter.
- Confirm the Java toolchain version, Gradle Wrapper, and Java compiler.
- Run a minimal test on the target JDK.

### Step 2. Classify the Error

| Symptom | What to Check |
| --- | --- |
| Java heap space | `Test.maxHeapSize`, test fixtures, leaks |
| Test executor killed | CI container limit, forks/native memory |
| Unrecognized JVM flag | Java version and `jvmArgs` |
| System property is null | `Test.systemProperty`, Gradle `-P`/`-D` mapping |
| Stdout does not appear | `showStandardStreams`, Gradle log level, did the task run? |
| Only short stack trace shown | `TestExceptionFormat`, `showStackTraces` |
| No tests found | `useJUnitPlatform`, engine/launcher, `--tests` filters |
| Flaky tests under parallelism | Shared files/ports/properties, `maxParallelForks`/JUnit concurrency |

### Step 3. Start with a Minimal Configuration

A relatively conservative baseline:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    maxHeapSize = "512m"
    maxParallelForks = 1

    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
    }
}
~~~

Import `Test`/`TestExceptionFormat` or rely on Kotlin DSL generated accessors from the plugin. This fragment is for a project that **already declares JUnit runtime dependencies**.

### Step 4. Observe and Measure

- Run tests on a real CI runner.
- Record test counts, wall time, memory usage/peak RSS, and OOM/killed logs.
- Verify properties reached the test JVM using assertions.
- Increase forks from 1 to 2 or 4 **only if** runners have enough RAM and tests are isolated.
- Tune heap based on evidence rather than guesswork.

### Step 5. Lock Down Logging Policy

- Developer debugging: printing passes/stdout can help on small suites.
- Routine CI: log failures/skips, retain JUnit XML and HTML reports.
- CI failure triage: temporarily enable full traces/streams and filter the failing test.
- Never print secrets; never expose public debug ports.
- Run real tests; never use `dryRun` to simulate passing verification.

## 22. Exercises with Answers

### Exercise 1. Which JVM Gets More Heap?

~~~kotlin
tasks.named<Test>("test") {
    maxHeapSize = "1024m"
}
~~~

**Answer:** Maximum heap of **each JVM test worker** in the `test` task, not the Gradle daemon's heap.

### Exercise 2. Total Cumulative Max Heap for 4 Workers?

`maxParallelForks=4` and `maxHeapSize="512m"`.

**Answer:** Up to roughly 2 GiB in **cumulative heap caps**, excluding daemon, native memory, and OS. Do not assume a 2 GiB container is enough.

### Exercise 3. Null System Property

The CLI passes `./gradlew test -PtestProfile=ci`, yet `System.getProperty("demo.test.profile")` is still null.

**Answer:** `-P` only creates a project property; add `Test.systemProperty("demo.test.profile", providers.gradleProperty("testProfile").get())` or an equivalent mapping.

### Exercise 4. The Difference with `-D`

You run `./gradlew test -Ddemo.mode=ci`. Can you assume by default that the test worker receives `demo.mode`?

**Answer:** No. Forward it with `providers.systemProperty("demo.mode")` and `Test.systemProperty("demo.mode", ...)`.

### Exercise 5. Configuring Stdout Printing

A JUnit test calls `System.out.println("hello")`, yet nothing appears in the console. What needs to be configured?

**Answer:** `testLogging.showStandardStreams = true` or events for `STANDARD_OUT`, while ensuring the task actually runs and the Gradle log level does not suppress the event.

### Exercise 6. Truncated Failure Stack Trace

A test fails, yet only a few frames appear. What should you adjust?

**Answer:** `testLogging.exceptionFormat = TestExceptionFormat.FULL`, along with `showStackTraces=true` and `showCauses=true`.

### Exercise 7. `--stacktrace` vs. `exceptionFormat`

Does `gradle test --stacktrace` automatically switch `TestExceptionFormat.SHORT` to `FULL`?

**Answer:** Not necessarily; they are two different mechanisms: build failures vs. test event exception formatting.

### Exercise 8. Command to Re-run a Specific Test

Tests are `UP-TO-DATE`, yet you need to observe one method.

**Answer:**

~~~bash
gradle test --tests "demo.CalculatorTest.propertyAndJvmArgReachTestWorker" --rerun-tasks
~~~

### Exercise 9. `jvmArgs` vs. `systemProperty`

The goal is setting `demo.mode=ci` so Java tests can read `System.getProperty`. Which is clearest?

**Answer:** `systemProperty("demo.mode", "ci")`. `jvmArgs("-Ddemo.mode=ci")` also sets the JVM option, but expresses intent less clearly when it is simply a property.

### Exercise 10. `maxHeapSize` and `-Xmx`

The same task sets `maxHeapSize="512m"` and `jvmArgs("-Xmx2g")`. Should you do this?

**Answer:** No. Controlling the same limit in two places makes precedence unpredictable and debugging harder. Use `maxHeapSize` consistently.

### Exercise 11. Mutating `System.setProperty` in a Test

Test A calls `System.setProperty("feature", "on")` and does not reset it. Can Test B see it?

**Answer:** Yes, if running in the same JVM. Use teardown cleanup or design tests without global mutable state.

### Exercise 12. `forkEvery=1`

Does this mean forking a new JVM for **each method**?

**Answer:** No. Gradle counts the number of **test classes** processed per worker. Setting a low threshold increases process startup overhead.

### Exercise 13. Standalone Java 17 Test

Command:

~~~bash
java -Xms128m -Xmx512m -ea -Ddemo.test.profile=ci -Ddemo.jvm.flag=enabled -cp out demo.HeapProbe
~~~

With `HeapProbe` from Section 7, what is the stdout?

**Answer:**

~~~text
mode=ci
flag=enabled
assertions=true
~~~

### Exercise 14. App Property from CLI

Run the lab project with `gradle test -PtestProfile=ci --rerun-tasks`. What is the stdout/stderr payload in logs?

**Answer:**

~~~text
TEST_PROFILE=ci
JVM_FLAG=enabled
~~~

These are the two lines printed by the test method, not the entire Gradle console output.

### Exercise 15. `OutOfMemoryError: Metaspace`

Does increasing `maxHeapSize` guarantee fixing this error?

**Answer:** No. Metaspace lives outside the Java heap; check classloading, Metaspace caps, and relevant memory configurations.

### Exercise 16. Exit 137 in CI

The test process is killed with exit code 137, without a Java `OutOfMemoryError`. What do you conclude?

**Answer:** Suspect OOM-killer/`SIGKILL` or an external kill, though check container/system events to confirm; inspect total memory, forks, daemon, and native overhead.

### Exercise 17. JUnit 5 Discovery Error

Tests have Jupiter `@Test`, yet Gradle runs zero tests. Which two groups of settings should you check?

**Answer:** `useJUnitPlatform()` on `Test` and the right JUnit Jupiter engine/Platform launcher on the test runtime classpath; also check source sets and `--tests` filters.

### Exercise 18. Does Changing Test Logging Make Tests Pass?

**Answer:** No. Test logging only changes console presentation. Test outcomes come from framework execution/assertions and Gradle reports.

## 23. Cheat Sheet

| Goal | Configuration / Command |
| --- | --- |
| Initial heap of test JVM | `minHeapSize = "128m"` |
| Maximum heap of test JVM | `maxHeapSize = "512m"` |
| Worker-specific JVM option | `jvmArgs("-ea")` |
| Explicit property for test JVM | `systemProperty("demo.test.profile", "ci")` |
| Multiple properties | `systemProperties(mapOf(...))` |
| Read Gradle project property | `providers.gradleProperty("testProfile")` |
| Read Gradle JVM system property | `providers.systemProperty("demo.mode")` |
| Read OS environment variable | `providers.environmentVariable("TEST_MODE")` |
| Run JUnit Jupiter | `useJUnitPlatform()` + proper dependencies |
| Log pass/skip/fail | `testLogging.events("passed", "skipped", "failed")` |
| Print test `System.out`/`err` | `testLogging.showStandardStreams = true` |
| Print full test exception stack traces | `exceptionFormat = TestExceptionFormat.FULL` |
| Run one method | `gradle test --tests "demo.CalculatorTest.propertyAndJvmArgReachTestWorker"` |
| Force re-run when `UP-TO-DATE` | `--rerun-tasks` |
| Increase build verbosity | `--info`, `--debug` (mind secrets) |
| Debug test worker | `gradle test --debug-jvm` |
| Limit parallel forks | `maxParallelForks = 2` |
| Restart fork after N test classes | `forkEvery = N` |
| Gradle daemon heap | `org.gradle.jvmargs`, **not** `Test.maxHeapSize` |
| HTML test report | `build/reports/tests/test/index.html` |
| JUnit XML test results | `build/test-results/test/TEST-*.xml` |

**Conclusion:** Configuring a Gradle test suite properly starts by recognizing the **separate JVM of the `Test` task**. Use `minHeapSize`/`maxHeapSize` for heap, `jvmArgs` for JVM flags, `systemProperty` for application settings read by tests, and `testLogging` for console events/stack traces. Then adjust `maxParallelForks` to fit your memory budget, keep reports for CI, and verify properties/outputs with real test runs. **Heap, JVM args, system properties, and logging are four separate responsibilities; adjusting the right layer speeds up debugging and prevents false-passing tests.**

## 24. Official References

- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html) — `Test` execution, forked JVMs, JUnit Platform, logging, reports, and filters.
- [Gradle — Test task API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.tasks.testing/-test/index.html) — `minHeapSize`, `maxHeapSize`, `jvmArgs`, `systemProperty`, `maxParallelForks`, `forkEvery`.
- [Gradle — TestLogging API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/logging/TestLogging.html) — events, exception format, stdout/stderr, and granularity.
- [Gradle — TestLoggingContainer](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.logging.TestLoggingContainer.html) — logging by level and event granularity.
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html) — `--info`, `--debug`, `--stacktrace`, and build log levels.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html) — Gradle JVM, project/system properties, and `org.gradle.jvmargs`.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — Java toolchains and `Test.javaLauncher`.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `test` source set, `testImplementation`, `testRuntimeOnly`, `test` task.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/) — Jupiter tests, lifecycle, assertions, and JUnit Platform.