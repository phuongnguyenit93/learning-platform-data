# Reading Stacktraces from Root Cause Instead of Generic Failure Messages in Gradle

## 1. The Problem: The "BUILD FAILED" Line Is Not the Root Cause

When a Gradle build fails, the console usually ends with lines like:

```text
FAILURE: Build failed with an exception.

* What went wrong:
Execution failed for task ':app:compileJava'.

BUILD FAILED in 4s
```

Reading only `BUILD FAILED` or `Execution failed for task` tells us **what did not finish**, not **why it happened**. The cause could be a wrong Java import, an undownloadable dependency, an incompatible plugin, a JVM error, a failing test, custom task code throwing an exception, or an external service refusing a connection.

A Gradle invocation can involve multiple layers of error:

1. **Gradle build-level message**: build failed, error during configuration or execution.
2. **Task/plugin wrapper**: e.g., `TaskExecutionException` or `GradleException` thrown or wrapped by Gradle/plugin.
3. **Domain-specific exception**: e.g., `IllegalArgumentException` with a plugin-provided message.
4. **Underlying cause**: e.g., `NumberFormatException` because a port setting is non-numeric.
5. **Origin point in your code**: the actual file, method, and line that triggered the failure.
6. **Supporting evidence**: compiler diagnostics, test XML/HTML, dependency graphs, JVM/daemon logs.

**Lesson goal:** read failure reports across these layers, trace meaningful `Caused by` chains, distinguish root causes from symptoms, create a minimal reproduction, and then fix **the exact right location**. Do not "fix" failures with flags that skip tasks or hide exceptions.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish `Where`, `What went wrong`, `Try`, and `Exception is` in a Gradle failure report.
- Properly use `--stacktrace`/`-s`, `--full-stacktrace`/`-S`, `--info`, and `--scan`.
- Read `Caused by:`, `Suppressed:`, and `... N more` layers in a Java stacktrace.
- Identify the failing task path, phase, file, line, plugin, or external tool.
- Avoid confusing `JavaExec`/JUnit/`javac` errors with internal Gradle bugs.
- Reproduce and resolve dependency, plugin, JDK, daemon, and configuration cache failures.
- Write bug reports containing enough data for teammates to reproduce issues without exposing credentials.

## 2. Official Structure of a Gradle Failure Report

A Gradle failure report may contain the following sections; **not every failure displays all four**.

| Section | Read to Answer | Note |
| --- | --- | --- |
| `* Where:` | Which file/script and line relate to the failure? | May be omitted, especially for runtime/task errors |
| `* What went wrong:` | Which task/plugin/build operation failed, and what message was reported? | Usually contains a wrapper message, possibly with underlying reasons indented via `>` |
| `* Try:` | Which diagnostic steps does Gradle/the plugin suggest? | General or category-based hints; does not prove the cause by itself |
| `* Exception is:` | What are the exception chain and stack frames? | Typically shown when using `--stacktrace` |

Per current Gradle documentation, `Execution failed for task` indicates the error occurred **during task execution**, rather than during build configuration. If an error occurs during configuration, you may see `A problem occurred configuring project`, `Could not compile build file`, or other messages depending on the case.

### 2.1. Read Top-Down to Locate, Then Drill Into the Cause

A controlled simulated error report:

```text
FAILURE: Build failed with an exception.

* What went wrong:
Execution failed for task ':validatePort'.
> demoPort must be an integer: not-a-number

* Try:
> Run with --stacktrace option to get the stack trace.

BUILD FAILED in 2s
```

The message `Execution failed for task ':validatePort'` tells you **which task** ran into trouble; `demoPort must be an integer` provides the **domain-level clue**. Re-running with `--stacktrace` reveals the frames and underlying exceptions. That is how you learn whether the error comes from an input string, a `Provider` mapping, or Gradle plugin code.

The lines in the block above are **structural illustrations**, not guaranteed character-for-character transcripts on every Gradle version.

### 2.2. Do Not Mistake `Try` for the Fix

Gradle may suggest:

```text
> Run with --stacktrace option to get the stack trace.
> Run with --info or --debug option to get more log output.
> Run with --scan to get full insights from a Build Scan.
```

These options **increase observability**. They do not supply missing dependencies, make compiler code valid, upgrade the JVM, or fix test assertions.

### 2.3. A Build With Multiple Failures

If `--continue` is used, Gradle attempts to continue independent tasks that can still run and may report:

```text
Build completed with 2 failures.
```

In that case, analyze **each failure individually** and spot failures that cascade from another via task dependencies. Do not examine only the final stacktrace. Note, however, that `--continue` does not make Gradle run tasks that depend on a failed task as if it had succeeded.

## 3. Java Stacktraces: Wrappers, Causes, and Call Frames

An exception may be thrown, caught, and re-wrapped multiple times:

```text
Gradle task wrapper
   |
   v
GradleException("demoPort must be an integer")
   |
   +-- caused by NumberFormatException(
           "For input string: not-a-number"
       )
           |
           +-- first relevant parser/config line
```

In Java:

```java
try {
    int port = Integer.parseInt(raw);
} catch (NumberFormatException cause) {
    throw new IllegalArgumentException(
            "Invalid port configuration: " + raw,
            cause
    );
}
```

This is a **code fragment**, not a complete Java file. The outer exception conveys the context the application wants to report; the inner exception preserves the specific technical reason. Any tool can wrap additional exceptions without losing the inner cause in `cause`.

### 3.1. What Does `Caused by` Mean?

An abbreviated illustrative stacktrace:

```text
java.lang.IllegalArgumentException: Invalid port configuration: abc
    at demo.PortParser.parse(PortParser.java:17)
    at demo.Main.main(Main.java:8)
Caused by: java.lang.NumberFormatException: For input string: "abc"
    at java.base/java.lang.Integer.parseInt(Integer.java:...)
    at demo.PortParser.parse(PortParser.java:12)
    ... 1 more
```

How to read it:

1. The outer exception is `IllegalArgumentException`: the API's interpretation of the failure for its caller.
2. `Caused by` points to `NumberFormatException`: Java could not parse `abc` into an integer.
3. Frame `PortParser.java:12` identifies **where the input was parsed**.
4. Frame `Main.java:8` shows the call path leading to the parser.
5. `... 1 more` is Java's way of **abbreviating frames shared with the enclosing exception**; it does not mean another error was hidden.

**Do not always treat the deepest exception as the "sole culprit".** The deepest exception is usually the immediate trigger, yet the fix depends on upper context. For instance, `UnknownHostException` may be the technical bottom error, while the wrapper points to a **misconfigured repository URL**, which is what actually needs fixing.

### 3.2. First Useful Frame Matters More Than Dozens of `org.gradle` Frames

In long stacktraces, packages like:

```text
org.gradle.api.internal.*
org.gradle.execution.*
org.gradle.internal.*
java.base/*
jdk.internal.*
org.codehaus.groovy.*
```

frequently appear because Gradle orchestrates tasks, Java reflection, or the Groovy/Kotlin DSL runtime. They are useful for seeing the call path, but are **not necessarily where you need to make a fix**.

Look for the first meaningful frame belonging to:

- `dev.company.buildlogic.*` — custom Gradle plugin.
- `build.gradle.kts` or `settings.gradle.kts` — DSL script.
- `demo.PortParser.*` — Java application logic.
- `org.junit.jupiter.*`/test class source — executing tests.
- Package of a third-party plugin you are applying.
- `javax.net.ssl.*`, `java.net.*` — TLS/network indicators.
- `org.gradle.api.artifacts.*` — dependency resolution context.

A Gradle frame is merely the **detection or wrapping point**; pinning down the cause requires combining the message with the frames from the relevant code.

### 3.3. `Suppressed` Differs from `Caused by`

In Java:

- `Caused by:` represents the primary cause chain via `Throwable.getCause()`.
- `Suppressed:` represents an additional exception, commonly from `try-with-resources` when closing a resource fails while another exception is already active.
- `... N more` elides repeated frames, not a new error.

Example:

```text
java.io.IOException: Failed while processing input
    at demo.Processor.run(Processor.java:...)
    Suppressed: java.io.IOException: Closing stream failed
        at demo.Processor.close(Processor.java:...)
Caused by: java.nio.file.NoSuchFileException: config/input.json
    at java.base/...
```

This is an **illustrative diagram**, not a lab run log. While the stream-closing failure is notable, `NoSuchFileException` is usually the first point to inspect in this scenario.

### 3.4. When There Is No `Caused by`

Some root errors are thrown directly without wrapping, such as a standalone `IllegalArgumentException`. If a stacktrace has no `Caused by`, check the message, the first frames in the code under change, and the actual input. Do not hunt for a `Caused by` that isn't there.

## 4. Choosing Log Verbosity According to Need

| Option | What Extra Detail It Shows | When to Use |
| --- | --- | --- |
| `--stacktrace` / `-s` | Truncated stacktrace for exceptions | **First choice** when the failure is unclear |
| `--full-stacktrace` / `-S` | Very long full stacktrace | When truncation hides classloader/plugin relationships |
| `--info` / `-i` | More detailed lifecycle/resolution/task events | When you need to see what Gradle did **before the error** |
| `--debug` / `-d` | Extremely detailed logging | Only when needed; may expose sensitive data |
| `--console=plain` | Logs without rich progress redraws | Readable CI/ticket/log output |
| `--warning-mode all` | Shows all deprecation warnings | Checking plugin/script compatibility |
| `--scan` | Build Scan/timeline/env/test/failures | When security policy permits |
| `--continue` | Attempts independent tasks after an error | Gathering multiple failures in one invocation |
| `--rerun-tasks` | Ignores task up-to-date status | Reproducing an error on a task being skipped |
| `--no-build-cache` | Does not restore outputs from Build Cache | Distinguishing stale cache from task execution |
| `--no-configuration-cache` | Does not reuse configuration state | Isolating configuration cache issues |

Minimal command to try on a known task:

```bash
./gradlew :app:compileJava --stacktrace --console=plain
```

If there is no `:app` subproject, use the proper task path in your build, e.g., `./gradlew compileJava ...`.

### 4.1. `--stacktrace` vs. `--full-stacktrace`

Per the Gradle Logging Guide, `--stacktrace` already prints a stacktrace detailed enough for most cases while trimming repetitive frames; `--full-stacktrace` prints huge numbers of Groovy/reflection/Gradle internal frames. Avoid using the full trace by default just because long logs look "more thorough".

### 4.2. `--info` Adds Context Before the Error; It Does Not Replace `--stacktrace`

Example:

```bash
./gradlew :app:compileJava --info --stacktrace --console=plain
```

Additional output can reveal `javac` command/options, compile inputs, repository requests, or task execution status. For network or dependency resolution failures, the logs right before the exception can matter more than hundreds of stack frames.

### 4.3. Warnings When Enabling `--debug` and `--scan`

- `--debug` can record URLs, environment variables, task inputs, or sensitive data; never share raw CI logs containing secrets.
- Build Scans can include console logs, build environment, dependency versions, and source paths. Create/share them only if your organization permits.
- Never paste access tokens, private repo credentials, or customer data into public issues.
- Redact via a controlled process without stripping the lines needed to diagnose the root cause.

### 4.4. Gradle Properties for Stacktraces

You can configure a default:

```properties
org.gradle.logging.stacktrace=all
```

per the Logging Guide, though teams should avoid enabling verbose logs on every job if they bloat logs or risk exposing data. During targeted troubleshooting, CLI `--stacktrace` is clearer and easily omitted afterward.

## 5. Eight-Step Root Cause Analysis Workflow

**Step 1 — Preserve the exact command that failed.** For example `./gradlew :app:test --stacktrace`. A screenshot of just `BUILD FAILED` is usually insufficient.

**Step 2 — Pick the first meaningful failure block.** With `--continue`, multiple blocks appear. Separate primary failures from cascading failures.

**Step 3 — Record the task path/phase.** `:compileJava` is compilation, `:test` is testing, `:run` is JavaExec, `:jar` is packaging, and `:help`/settings failures are configuration or plugin resolution. Do not edit Java classes if Gradle has not even reached compilation.

**Step 4 — Read `What went wrong` and `Where`.** If a file/line is given, inspect that exact file. If only a generic wrapper appears, enable `--stacktrace`.

**Step 5 — Trace the `Caused by` chain and key diagnostics.** Look for concrete causes such as `NumberFormatException`, `cannot find symbol`, `SSLHandshakeException`, or `No matching toolchains found`. Read messages in context; a deep frame does not replace the outer task message.

**Step 6 — Identify the responsible layer.** Build script, plugin, Java compiler, test framework, Gradle JVM, external repository, cache, IDE, or CI environment?

**Step 7 — Reproduce minimally and change one thing at a time.** Hold the Gradle Wrapper, JDK, task command, and inputs steady; avoid deleting caches, bumping plugin versions, and editing source code simultaneously. For test failures, re-run the specific test after fixing.

**Step 8 — Verify the fix with a full build.** After proving the fix on a targeted task, run the quality gate such as `./gradlew clean check`. Never use `-x test`, `ignoreFailures=true`, or `--continue` to mask failures.

### 5.1. Quick Decision Tree

```text
Build failed
   |
   +-- Before tasks run?
   |      |
   |      +-- settings/plugins DSL → plugin ID/version/repositories
   |      +-- build script compilation → file/line/DSL syntax
   |      +-- project configuration → extension/property/provider
   |
   +-- Task execution failed?
   |      |
   |      +-- compileJava → first javac error / compileClasspath
   |      +-- test → test report + assertion exception
   |      +-- run/JavaExec → spawned JVM stderr + exit code
   |      +-- custom task → plugin/task exception and @TaskAction
   |      +-- dependency resolve → module/repository/auth/SSL
   |      +-- packaging → output paths / duplicate resources
   |
   +-- Daemon disconnected?
          |
          +-- daemon log, JVM crash, OOM, runner termination
```

There is no single "root cause" template for every failure. Choose your evidence source based on **the phase and executing tool**.

## 6. Java 17 Lab: Seeing the Wrapper and the Deep Cause

This hands-on lab provides two deliberate failure paths:

1. A **custom Gradle task** `validatePort` taking `-PdemoPort=...`, wrapping `NumberFormatException` in `GradleException`.
2. A **Java application** parsing a port that can fail inside the child JVM started by Gradle `run`; Gradle sees `JavaExec` exit code 1, while Java stderr prints the application's exception.

It also includes valid JUnit 5 tests to practice distinguishing Gradle test wrappers from assertion failures.

### 6.1. Directory Structure

```text
gradle-root-cause-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew                       (generated via Gradle Wrapper if missing)
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/
    │   ├── PortParser.java
    │   └── Main.java
    └── test/java/demo/
        └── PortParserTest.java
```

Requires JDK 17 and a compatible Gradle Wrapper version. JUnit libraries need to be downloaded from Maven Central or an appropriate cache. No Docker, database, or network APIs beyond JUnit dependencies are needed.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-root-cause-lab"
```

### 6.3. `build.gradle.kts`: Custom Task with a `Caused by` Chain

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

plugins {
    application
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

tasks.test {
    useJUnitPlatform()
}

abstract class ValidatePort : DefaultTask() {
    @get:Input
    abstract val portText: Property<String>

    @TaskAction
    fun validate() {
        val raw = portText.get()

        val port = try {
            raw.toInt()
        } catch (cause: NumberFormatException) {
            throw GradleException(
                "demoPort must be an integer: " + raw,
                cause
            )
        }

        if (port !in 1..65535) {
            throw GradleException(
                "demoPort must be between 1 and 65535: " + port
            )
        }

        logger.lifecycle("validated demoPort=" + port)
    }
}

tasks.register<ValidatePort>("validatePort") {
    portText.set(
        providers.gradleProperty("demoPort")
            .orElse("not-a-number")
    )
}
```

**Reading the error points:**

- `providers.gradleProperty("demoPort")` fetches a String Gradle project property.
- The default `not-a-number` intentionally fails `Int` conversion, causing the task to fail.
- `catch (NumberFormatException)` preserves the root exception as `cause`.
- `GradleException` adds a meaningful message for the learner/build.
- `@get:Input` declares the input; the task only logs, declares no output file, and is not cacheable.
- With a valid port 1–65535, the task logs one lifecycle line and succeeds.
- The error occurs **while the task action runs**, so the `Execution failed for task ':validatePort'` wrapper is expected.

**Why not catch `Exception` broadly?** Broad catches easily hide real bugs. Only catch exceptions where your code adds useful context; for `GradleException` in the range-validation branch, provide an explicit message.

### 6.4. `PortParser.java`: Java Source with Its Own Context

**File `src/main/java/demo/PortParser.java`:**

```java
package demo;

public final class PortParser {
    private PortParser() {
    }

    public static int parse(String raw) {
        final int port;

        try {
            port = Integer.parseInt(raw);
        } catch (NumberFormatException cause) {
            throw new IllegalArgumentException(
                    "Port must be a decimal integer: " + raw,
                    cause
            );
        }

        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "Port must be between 1 and 65535: " + port
            );
        }

        return port;
    }
}
```

This method performs two separate checks:

1. **Format check**: cannot parse as an integer → throws `IllegalArgumentException` with `NumberFormatException` as its cause.
2. **Range check**: number outside 1..65535 → throws `IllegalArgumentException` directly, with no underlying `NumberFormatException`.

This illustrates that not every failure has a nested cause. If the port is `70000`, the failure stems from business validation rather than integer parsing.

### 6.5. `Main.java`: Java 17 Entrypoint

**File `src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String raw = args.length == 0 ? "8080" : args[0];
        int port = PortParser.parse(raw);

        System.out.println("ready on port " + port);
    }
}
```

With a valid argument, exact stdout:

```text
ready on port 8080
```

Gradle `JavaExec` is not strictly required just to produce this stdout; the Java program can run standalone via `javac` and `java` as shown below.

### 6.6. `PortParserTest.java`: Valid JUnit 5 Tests

**File `src/test/java/demo/PortParserTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class PortParserTest {
    @Test
    void acceptsValidPort() {
        assertEquals(8080, PortParser.parse("8080"));
    }

    @Test
    void preservesRootCauseForInvalidInteger() {
        IllegalArgumentException failure = assertThrows(
                IllegalArgumentException.class,
                () -> PortParser.parse("abc")
        );

        assertInstanceOf(
                NumberFormatException.class,
                failure.getCause()
        );
    }

    @Test
    void rejectsOutOfRangePortWithoutNumberFormatCause() {
        IllegalArgumentException failure = assertThrows(
                IllegalArgumentException.class,
                () -> PortParser.parse("70000")
        );

        assertEquals(
                "Port must be between 1 and 65535: 70000",
                failure.getMessage()
        );
    }
}
```

All three tests **are intended to pass**; there is no need to alter code or delete tests to make CI green. The second test asserts `getCause()` retains `NumberFormatException` — a useful contract in applications requiring quality error reporting.

### 6.7. Gradle Wrapper

If the repository does not yet have a Wrapper, run a compatible installed Gradle once at the root:

```bash
gradle wrapper
```

Then use `./gradlew` (Linux/macOS) or `.\gradlew.bat` (PowerShell/Windows). Do not download a Wrapper JAR from random sources or omit `gradle-wrapper.jar` from the repo while expecting `./gradlew` to work.

### 6.8. Running the Passing Baseline

From the lab root on Linux/macOS:

```bash
./gradlew clean test classes --console=plain
./gradlew validatePort -PdemoPort=8080 --console=plain
./gradlew run --quiet
```

Windows PowerShell:

```powershell
.\gradlew.bat clean test classes --console=plain
.\gradlew.bat validatePort -PdemoPort=8080 --console=plain
.\gradlew.bat run --quiet
```

Line printed by the custom task:

```text
validated demoPort=8080
```

Stdout of `Main.main` when running `run --quiet`:

```text
ready on port 8080
```

Gradle may also print task names, `BUILD SUCCESSFUL`, and status lines. The blocks above show only **the exact lines from the demo code**, not the full Gradle transcript.

### 6.9. Running Java Standalone with `javac`/`java`

Independent of JUnit and the Gradle application task:

Linux/macOS:

```bash
mkdir -p build/manual-classes
javac -d build/manual-classes src/main/java/demo/PortParser.java src/main/java/demo/Main.java
java -cp build/manual-classes demo.Main 8080
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -d build\manual-classes src\main\java\demo\PortParser.java src\main\java\demo\Main.java
java -cp build\manual-classes demo.Main 8080
```

Stdout:

```text
ready on port 8080
```

This proves the Java sources are valid for the happy path. Errors in the custom Gradle task `validatePort` and errors in the Java application's port parser **are not the same exception object**, even though both stem from the concept of an "invalid port".

## 7. Deliberate Experiment: Gradle Task Fails Due to a Nested Cause

### 7.1. Triggering the Failure

From root:

```bash
./gradlew validatePort --stacktrace --console=plain
```

Because `demoPort` is not provided, the Provider yields `not-a-number`. The task calls `String.toInt()` and throws `NumberFormatException`; `GradleException` wraps it with a message explaining the exact configuration issue.

In the log, look for **these key parts**:

```text
* What went wrong:
Execution failed for task ':validatePort'.
> demoPort must be an integer: not-a-number

* Exception is:
...
Caused by: org.gradle.api.GradleException:
  demoPort must be an integer: not-a-number
...
Caused by: java.lang.NumberFormatException:
  For input string: "not-a-number"
...
```

This is an **abbreviated illustration**; the count of `Caused by` entries, frames, and indentation can vary by Gradle/JDK version. Do not rely on an exact character match in transcripts; recognize the **exception types**, the message you wrote, and the `cause` chain.

### 7.2. Analyzing the Error Layers

1. `Execution failed for task ':validatePort'` is the **Gradle task wrapper**.
2. `demoPort must be an integer` is the **domain message** of the custom task.
3. `NumberFormatException` is the **technical parsing root cause**.
4. `ValidatePort.validate()` (with its line number) is the **first useful code frame**.
5. `providers.gradleProperty("demoPort")` reveals the **input source** is a Gradle property.
6. The fix: pass a valid integer or fix the configuration source — **no need to change JDK or delete Gradle caches**.

### 7.3. Fixing It Properly

```bash
./gradlew validatePort -PdemoPort=8080 --console=plain
```

Exact line printed by the Gradle task:

```text
validated demoPort=8080
```

You can also try:

```bash
./gradlew validatePort -PdemoPort=70000 --stacktrace
```

Here there is **no `NumberFormatException`** because `70000` parses as an `Int`. The task throws `GradleException` during range validation; message:

```text
demoPort must be between 1 and 65535: 70000
```

This demonstrates root-cause reading: the same task produces **errors at different layers** depending on the input.

### 7.4. Avoid Overfitting to One Stacktrace

If the environment already sets a default `demoPort` in `gradle.properties` or on the command line, the lab may not fail when the input is omitted. To reliably trigger the deliberate failure:

```bash
./gradlew validatePort -PdemoPort=abc --stacktrace --console=plain
```

Perform experiments in the lab or a copy of the project; do not modify production properties to force errors.

## 8. `JavaExec` Errors Differ from Gradle Task Code Errors

The custom task `validatePort` runs inside a Gradle task action. By contrast, `run` from the Application plugin is a `JavaExec` task: it spawns **a child JVM** to execute `demo.Main`.

### 8.1. Triggering the Java App Error

In the lab, `run` accepts CLI arguments:

```bash
./gradlew run --args="abc" --stacktrace --console=plain
```

PowerShell:

```powershell
.\gradlew.bat run --args="abc" --stacktrace --console=plain
```

`Main` receives `abc`, calls `PortParser.parse`, and exits due to an uncaught `IllegalArgumentException`.

The console shows **two distinct clusters**:

**The child JVM prints stderr representing the application cause:**

```text
Exception in thread "main" java.lang.IllegalArgumentException:
  Port must be a decimal integer: abc
    at demo.PortParser.parse(PortParser.java:...)
    at demo.Main.main(Main.java:...)
Caused by: java.lang.NumberFormatException:
  For input string: "abc"
    at java.base/java.lang.Integer.parseInt(Integer.java:...)
    at demo.PortParser.parse(PortParser.java:...)
```

**Gradle reports the `JavaExec` task failure at the outer layer:**

```text
* What went wrong:
Execution failed for task ':run'.
> Process 'command ...java...' finished with non-zero exit value 1
```

The blocks above are **abbreviated and paraphrased**, not a full verbatim transcript. Paths, JDKs, and line numbers depend on your environment.

### 8.2. Why Doesn't the Root Cause Always Sit at the End of Gradle `Exception is`?

Gradle sees the `java` process exit with code 1 and throws an `ExecException`/`ProcessExecutionException`. **The Java application exception is written to stderr by the child JVM**, not thrown as a `Throwable` that Gradle can traverse via `getCause()`.

Consequently, scrolling straight to the bottom of Gradle `--full-stacktrace` can miss the real error from `PortParser.parse` printed **earlier** in the child process output.

**Rule:** for `JavaExec`, `Exec`, Docker, Maven, or any subprocess tool, read **the child process's stderr/stdout before the generic process exit wrapper**.

### 8.3. Reproducing Independently Without Gradle `run`

After `./gradlew classes`:

```bash
java -cp build/classes/java/main demo.Main abc
```

This is a standalone Java process; the terminal shows `IllegalArgumentException` and `NumberFormatException` without any Gradle task wrapper. The command returns a non-zero exit code due to the uncaught exception.

Fix:

```bash
java -cp build/classes/java/main demo.Main 8080
```

Exact stdout:

```text
ready on port 8080
```

This technique is useful when separating an **app runtime bug** from **Gradle task orchestration**.

## 9. JUnit Experiment: Generic `test` Failure vs. Root Assertion

JUnit failures are a common case where developers only see:

```text
Execution failed for task ':test'.
> There were failing tests. See the report at: ...
```

That is a valid wrapper. The root cause normally resides in the **test report or test JVM output**, not in the Gradle Test task stack frames.

### 9.1. Creating a Deliberate Test Failure

On **a copy of the lab**, add the following **method fragment to `PortParserTest`**:

```java
@Test
void intentionallyFailsForDiagnosisOnly() {
    assertEquals(9000, PortParser.parse("8080"));
}
```

This is a **code fragment placed inside a class that already has imports**, not a standalone Java source file. It intentionally asserts 9000 while the parser returns 8080.

Run:

```bash
./gradlew test --tests "demo.PortParserTest.intentionallyFailsForDiagnosisOnly" --rerun-tasks --stacktrace --console=plain
```

`--rerun-tasks` is used here to ensure the test task re-executes in the lab; it is not a fix for a wrong assertion.

### 9.2. Finding the Cause in the Test Report

After the failure, inspect:

```text
build/reports/tests/test/index.html
build/test-results/test/TEST-demo.PortParserTest.xml
```

The JUnit assertion usually indicates something like:

```text
org.opentest4j.AssertionFailedError:
expected: <9000> but was: <8080>
```

Formatting characters may vary by JUnit version, but the **expected 9000 vs. actual 8080 mismatch** is what needs fixing or explaining.

Gradle's `--stacktrace` primarily explains why the Gradle Test task failed. To find the test method and assertion line, **JUnit's test report/stacktrace** is usually the better source.

### 9.3. Configuring More Detailed Test Logging

Optional fragment to add to the lab's `build.gradle.kts`:

```kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

tasks.test {
    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
        showCauses = true
        showStackTraces = true
    }
}
```

**Do not** treat this snippet as mandatory for Gradle tests to pass. It increases log output on test failures; on public CI, consider whether test exception messages could expose sensitive data.

### 9.4. Ensuring Test Failures Stay Failures

Do not "fix" failures via:

```kotlin
tasks.test {
    ignoreFailures = true
}
```

or:

```bash
./gradlew build -x test
```

These approaches merely **skip or mask the failure signal** rather than fixing expected vs. actual behavior. After the experiment, **remove the intentionally failing method**, then re-run:

```bash
./gradlew clean check --console=plain
```

The three original valid tests must pass. If `test` reports `NO-SOURCE` despite having test sources, investigate the source set / test engine instead of treating it as success.

## 10. Kotlin DSL / Groovy DSL Configuration Failures vs. Task Execution

Not every Gradle failure waits until a task action runs.

### 10.1. Kotlin DSL Syntax and Unresolved Reference

Example of a deliberately broken snippet in `build.gradle.kts`:

```kotlin
tasks.register("badConfig") {
    unknownMethodName()
}
```

When Gradle compiles the Kotlin DSL script, you may see the diagnostic:

```text
e: .../build.gradle.kts:...: Unresolved reference: unknownMethodName
```

This is a **deliberately invalid code fragment and illustrative diagnostic**—do not add it to a normal runnable lab. The failure occurs in **Kotlin script compilation**, not because task `badConfig` ran and failed.

Fix the identifier, import, or API per the Gradle Kotlin DSL. `--stacktrace` adds compiler/runtime call frames, yet **the diagnostic line with `file:line` and `Unresolved reference`** usually pinpoints the error more directly.

### 10.2. Missing Plugin in the `plugins` DSL

Illustrative example:

```kotlin
plugins {
    id("dev.example.plugin-that-does-not-exist") version "1.0.0"
}
```

If the plugin is unpublished, the plugin repo lacks the marker, or the ID/version is wrong, Gradle fails during plugin resolution before project tasks run. Check:

- `settings.gradle.kts` → `pluginManagement.repositories`.
- Plugin ID and version.
- Plugin marker artifact / implementation repository.
- Authentication, VPN/proxy/offline mode.
- The plugin-producing included build if the plugin is developed locally.

**Do not** try to fix this by adding the plugin implementation module to `app.dependencies.implementation`. Application project dependencies do not govern `plugins` DSL resolution.

### 10.3. Groovy DSL Property Errors

In Groovy DSL, a nonexistent property or method can trigger:

```text
Could not get unknown property 'someProperty' for project ...
```

or:

```text
Could not find method someMethod() for arguments ...
```

Inspect `Where` and the first DSL script frame. Seeing many Groovy meta-class frames in the stacktrace is normal; **do not try to debug Groovy internals** when the bug is a misspelled property in your build script.

### 10.4. Configuration vs. Execution

| Signal | Suspected Phase | How to Check |
| --- | --- | --- |
| `Could not compile build file` | Script compilation | File + line, Kotlin/Groovy DSL API |
| `A problem occurred configuring project` | Configuration | `plugins`, extensions, task configuration |
| `Plugin [id: ...] was not found` | Plugin resolution | Settings plugin repositories |
| `Execution failed for task ':x'` | Task execution | Task action, tool output, inputs |
| `Process ... finished with non-zero exit value 1` | External/Java process | Child stderr/stdout |
| `There were failing tests` | Test execution/reporting | JUnit XML/HTML and test frames |
| `Gradle build daemon disappeared unexpectedly` | Daemon/process | Daemon logs, memory/crash |

The phase determines where to debug: a Gradle Kotlin DSL compiler error is not solved by editing Java sources under `src/main/java`, and an assertion failure is not solved by changing repositories.

## 11. Compilation Errors: Find the `javac` Error Line, Not Just the Task Wrapper

Suppose you edit `Main.java` to reference an unimported class or a class missing from the compile classpath:

```java
package demo;

public final class BrokenMain {
    public static void main(String[] args) {
        UnknownHelper.call();
    }
}
```

This is an **illustrative Java file that intentionally fails to compile**; do not add it to the lab if you want a passing clean build.

`javac` normally reports:

```text
.../BrokenMain.java:5: error: cannot find symbol
        UnknownHelper.call();
        ^
  symbol:   variable UnknownHelper
  location: class BrokenMain
```

Gradle only wraps it with:

```text
Execution failed for task ':compileJava'.
> Compilation failed; see the compiler output ...
```

**The root cause to fix sits inside the compiler diagnostic**, not in an internal frame of Gradle `JavaCompile`.

### 11.1. If a Library Is Missing

If code imports `org.apache.commons.lang3.StringUtils` but the project has not declared the dependency, inspect:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration compileClasspath
```

The second command is only useful if the module appears in the resolved dependency graph; if the project does not request the module, check `dependencies { implementation(...) }` and repositories in the proper project.

### 11.2. Bytecode / JDK Errors

If you encounter:

```text
UnsupportedClassVersionError:
  ... has been compiled by a more recent version of the Java Runtime
```

then a class was compiled for a newer Java version than the JVM loading it. Determine **which JVM**:

- Gradle daemon JVM loading plugins/build logic?
- Java compiler/toolchain?
- Test JVM?
- `JavaExec` child process?
- Production runtime?

Run:

```bash
./gradlew --version
./gradlew javaToolchains
java -version
```

The Gradle JVM and Java toolchain are not identical. Do not arbitrarily change the app's `java.toolchain` when the error actually occurs in Gradle plugin code loaded on the daemon JVM.

## 12. Dependency Resolution: Reading Coordinates, Repositories, and Network Causes

For an error like:

```text
Could not resolve all files for configuration ':runtimeClasspath'
> Could not find org.example:missing-library:1.0.0.
```

these are **illustrative coordinates**, not claiming the artifact exists. Ask:

1. Is `group:artifact:version` exact?
2. Is the repository configured in the right scope?
3. Is this a project dependency repository or a plugin repository?
4. Are credentials/tokens properly configured?
5. Did the server return 404, 401, 403, or a timeout/SSL error?
6. Is `--offline` enabled while the cache lacks the artifact?
7. Are dependency constraints, version catalogs, or locks requesting a nonexistent version?
8. Is a proxy/mirror stripping POM/module metadata or blocked by the network?

### 12.1. Distinguishing Wrapper Messages from Causes

Example:

```text
Could not resolve all files for configuration ':compileClasspath'
  > Could not resolve com.example:library:2.0.0
    > Could not GET 'https://repo.example.org/...'
      > PKIX path building failed
```

The technical root cause here is likely the **TLS trust chain**/certificate, not a missing `implementation` declaration. A 401/403 indicates access permissions; a 404 means the artifact/path is absent at the queried repository.

This is an **illustrative diagnostic sample**; do not use `example.org` as a real repository. Never disable SSL verification or print credentials to "verify" an error.

### 12.2. Diagnostic Commands on the Right Graph

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency library --configuration runtimeClasspath
./gradlew help --stacktrace --info
```

Choose the configuration and project matching the error. If the failure is in `:app:compileClasspath`, running on root `runtimeClasspath` may yield a different graph or fail to find the configuration.

### 12.3. `--refresh-dependencies` Does Not Fix Wrong Coordinates

```bash
./gradlew build --refresh-dependencies --stacktrace
```

only helps when metadata/cache state is suspect; Gradle rechecks dependencies per policy. It will not materialize a nonexistent module in a repository or fix rejected credentials.

Do not start by wiping all of `~/.gradle`, as that discards caches, impacts other projects, and obscures the root cause.

## 13. Plugin and Classpath Errors: Locating Where the Plugin Executes

Gradle plugins are code running **inside the build process**, not Java application runtime libraries. When you see:

```text
java.lang.NoSuchMethodError: ...
java.lang.NoClassDefFoundError: ...
java.lang.ClassCastException: ...
```

look for:

- Which class or method is missing or incompatible.
- The exact plugin name and applied version.
- Which Gradle/JDK version the plugin was compiled against.
- Conflicts between plugin classpaths, `buildscript`, and included build `build-logic`.
- Transitive dependency versions on the plugin classpath.
- The most recent Gradle Wrapper version change.
- The first frame inside the plugin's implementation package.

### 13.1. `NoSuchMethodError` Can Stem from Binary Incompatibility

A plugin compiled against an API/library version where a method existed, then executed against a version lacking the same signature, throws `NoSuchMethodError`. The bug is not necessarily in the application's Java source code.

Check the plugin changelog/compatibility matrix, the Gradle runtime version, and the dependency tree of the **build logic**, rather than randomly adding libraries to `app:implementation`.

### 13.2. `NoClassDefFoundError` Is Not Always a Missing Direct Dependency

A class might be missing from the runtime classpath, wrongly excluded, compiled for an incompatible JVM, or have failed static initialization earlier. Read the full exception message, `Caused by` chain, and surrounding frames.

For class initialization failures, exceptions like `ExceptionInInitializerError` or `NoClassDefFoundError: Could not initialize class...` point to an earlier static initializer failure. Find the **first failure in the same process**, not just the secondary symptom when the class is referenced again later.

### 13.3. Errors in Included Build `build-logic`

If the stacktrace points to `:build-logic:compileJava` or a build-logic task/plugin, inspect the dependencies of that included build rather than only the app project. For an included build with its own settings, you can inspect:

```bash
./gradlew -p build-logic dependencies --configuration runtimeClasspath
```

This command applies only if the repository actually contains a standalone `build-logic` Gradle build. It is **not** a command for the `gradle-root-cause-lab` (which has no included build).

## 14. Test Task Failures: Distinguishing Assertions, Test Engines, and Worker Processes

A `:test` failure can fall into different categories.

| Signal | Suggested Cause | Proper Evidence |
| --- | --- | --- |
| `expected X but was Y` | Failed assertion | JUnit XML/HTML and test method |
| `No tests found for given includes` | `--tests` filter did not match | Test class/method/package and test engine |
| `Test worker failed to start` | JVM/process args, paths, environment | Test worker stderr, JDK, Gradle test logs |
| `ClassNotFoundException` in test JVM | Missing test runtime dependency | `testRuntimeClasspath` |
| `NO-SOURCE` | No test sources per Gradle model | Source sets and test discovery |
| `OutOfMemoryError` | Insufficient test worker heap or test leak | Worker JVM args / heap dumps |
| `Test task failed` yet report has 0 tests | Misconfigured test engine/dependencies | Test framework/dependencies, JUnit Platform |

The Gradle Java Test task has its own `testClassesDirs` and `classpath`. When troubleshooting JUnit errors, check the **test runtime classpath**, not main runtime.

### 14.1. Running a Specific Test or Method

```bash
./gradlew test --tests "demo.PortParserTest"
./gradlew test --tests "demo.PortParserTest.acceptsValidPort"
```

If a failure involves timing or concurrency, running one test alone can make it vanish due to changed isolation. In that case, reproduce within the full suite and inspect shared state or ordering dependencies rather than declaring the bug gone.

### 14.2. Read the XML Before Tweaking `--stacktrace` a Fifth Time

```text
build/test-results/test/TEST-demo.PortParserTest.xml
build/reports/tests/test/index.html
```

These files contain test names, assertions, stacktraces, and outputs per Gradle/JUnit reporting. The Gradle wrapper `There were failing tests` only summarizes the outcome.

If a project defines multiple custom `Test` tasks, report paths can use those task names; do not assume everything lives under `test`.

## 15. Gradle Daemon Disappeared: The Stacktrace May Lack the Cause

A special case:

```text
Gradle build daemon disappeared unexpectedly
```

This means the Gradle client lost communication with the daemon. If the process was killed by the OS due to memory pressure, a JVM crash, or CI runner termination, the daemon may not have been able to write a normal Java stacktrace to the console.

Sources to check:

- Daemon logs in `GRADLE_USER_HOME/daemon/<gradle-version>/daemon-<pid>.out.log`.
- OS/CI OOM kill events and resource charts.
- JVM crash logs `hs_err_pid*.log` or heap dumps if generated.
- Gradle JVM flags, `org.gradle.jvmargs`, and worker count.
- Antivirus/security tools or filesystem permissions.
- Runner timeouts, container memory limits, or full disks.

### 15.1. Minimal-Change Diagnostic Experiment

```bash
./gradlew --version
./gradlew help --stacktrace --info --console=plain
./gradlew check --max-workers=1 --stacktrace --console=plain
```

`--max-workers=1` is a **concurrency-reduction experiment** to isolate resource/race issues; it is not a general fix. If it passes with one worker yet fails with four, investigate memory and parallel state. Do not leave worker-limiting flags in place permanently without understanding the performance impact.

### 15.2. `--no-daemon` Does Not Strictly Mean "Never Fork a JVM"

Gradle may still launch a **single-use daemon** even with `--no-daemon` under certain mismatched JVM args conditions. So when debugging JDK/daemon issues, check the actual Gradle runtime JVM and daemon logs rather than relying solely on the CLI flag.

## 16. Configuration Cache and Plugin State Errors

The Gradle Configuration Cache reuses configuration state. If a custom task or plugin retains a `Project` reference or uses services at the wrong time, Gradle may fail when storing or reusing the cache.

Try:

```bash
./gradlew check --configuration-cache --stacktrace --console=plain
```

On failure, besides `--stacktrace`, check the Configuration Cache problems report whose path Gradle prints in the log (typically under `build/reports/configuration-cache/` or per Gradle's layout). It highlights **the task property, object reference, and reason it cannot be serialized**.

Control test to isolate:

```bash
./gradlew check --no-configuration-cache --stacktrace --console=plain
```

If disabling the cache removes the error, that is **directional evidence** pointing to a compatibility/state problem—not a reason to disable caching permanently without investigating.

### 16.1. A Task Action Anti-Pattern

Illustrative snippet in `build.gradle.kts`:

```kotlin
tasks.register("badTask") {
    doLast {
        // Reading the Project model during execution phase makes the task
        // incompatible with the Configuration Cache.
        println(project.name)
    }
}
```

This is an **illustrative fragment**, not part of the runnable lab. In real tasks, pass values from the configuration phase via `Property`/`Provider` into a typed task, avoiding capturing `Project` inside task actions. Read the problems report and fix the offending code/path.

### 16.2. Do Not Treat `problems=warn` as a "Fix"

```bash
./gradlew check --configuration-cache --configuration-cache-problems=warn
```

Warning mode can help during migration, but it does not make a plugin compatible. For releases and quality gates, resolve actual violations before relying on cache reuse.

## 17. IDE: Diagnosing Through the Actual Gradle Invocation

When IntelliJ IDEA, Android Studio, or VS Code displays a banner like "Gradle sync failed", the UI may collapse the exception chain. Inspect the Gradle Build/Sync output window or run the equivalent command via the Wrapper to obtain full failure blocks.

### 17.1. IDE Factors That Easily Differ from the Terminal

| Difference | Symptom |
| --- | --- |
| IDE Gradle JVM differs from terminal `JAVA_HOME` | `UnsupportedClassVersionError`, incompatible Gradle |
| IDE runs `idea`/sync tasks instead of `build` | Configuration/plugin errors surface early |
| IDE toggles Configuration Cache differently than CLI | State serialization/reuse errors |
| IDE uses Offline Work | Dependencies/plugins fail to download |
| IDE imports composite/included builds differently | Plugin/`build-logic` resolution mismatches |
| IDE injects VM options/properties | Behavior differs from shell |
| IDE uses its own test runner | Different test output and filtering |
| IDE cache/index is stale | Unresolved symbols in IDE even though CLI compiles |

### 17.2. Structured Environment Comparison

Run from a terminal at root:

```bash
./gradlew --version
./gradlew help --stacktrace --console=plain
./gradlew tasks --all --console=plain
```

Then compare the IDE Gradle JVM setting, Gradle distribution/Wrapper setting, environment/properties, and task targets. Do not wipe IDE caches as a first reflex when logs already show a clear missing dependency or JDK error.

### 17.3. When CLI Passes but IDE Fails

Determine **which exact command and JVM** the IDE is invoking. Gradle sync may execute additional model queries or apply init scripts. Passing CLI `build` does not automatically prove all IDE tooling APIs are healthy, but it provides strong evidence for narrowing down differences.

### 17.4. When CLI Fails but IDE Run Passes

The IDE may be running compiled classes via its own build system or using cached build outputs. Do not treat a working Run button as proof that `./gradlew clean check` will pass. For CI, the Wrapper build is the verified standard.

## 18. CI: Logging Enough to Reproduce Without Exposing Secrets

A useful CI failure report should record:

- Exact Gradle command, task targets, and flags.
- Commit SHA and branch/ref (not just "latest").
- Gradle Wrapper version, Gradle runtime JVM, and Java toolchain.
- OS/runner image and architecture.
- Redacted `What went wrong`, `Where`, and stacktrace output.
- Properly permission-scoped links/attachments to test reports.
- Relevant dependency/plugin ID and version if implicated.
- Task outcomes and whether caches were enabled or disabled.
- Minimal reproduction steps and post-fix status.

### 18.1. Sample CI Diagnostic Commands

On a trusted runner with properly secured log storage:

```bash
./gradlew --version
./gradlew check --stacktrace --info --console=plain
```

In GitHub Actions, GitLab, or Jenkins, the CI system captures exit status and logs. Ensure the pipeline fails when Gradle returns non-zero; never add unconditional `|| true` to keep jobs green.

### 18.2. Do Not Print Credentials or Token-Bearing URLs

**Anti-pattern:**

```kotlin
println(System.getenv("INTERNAL_MAVEN_TOKEN"))
```

Never do this. When investigating auth issues, inspect only the identity/role, secret-free endpoint, and HTTP error status—never print actual tokens into issues or Build Scans.

### 18.3. Unredacted Logs Should Not Be Posted to Public Trackers

- Strip passwords, bearer tokens, client secrets, and non-public private endpoints.
- Keep exception types, tasks, and paths, replacing sensitive values with placeholders in **bug reports**, without altering raw logs in production environments.
- If a full stacktrace is required, send it over a protected internal channel.
- Review Build Scan terms/policies before generating `--scan`.
- Never attach the entire Gradle User Home or cache directory; it may contain credentials or internal artifacts.

## 19. Groovy DSL Equivalent for the Lab Task

If the project uses Groovy `build.gradle`, here is the **alternative** to the Kotlin DSL `validatePort`. The Java sources and JUnit tests in Section 6 remain unchanged.

**File `build.gradle`:**

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

application {
    mainClass = 'demo.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

abstract class ValidatePort extends DefaultTask {
    @Input
    abstract Property<String> getPortText()

    @TaskAction
    void validate() {
        String raw = portText.get()
        int port

        try {
            port = Integer.parseInt(raw)
        } catch (NumberFormatException cause) {
            throw new GradleException(
                    'demoPort must be an integer: ' + raw,
                    cause
            )
        }

        if (port < 1 || port > 65535) {
            throw new GradleException(
                    'demoPort must be between 1 and 65535: ' + port
            )
        }

        logger.lifecycle('validated demoPort=' + port)
    }
}

tasks.register('validatePort', ValidatePort) {
    portText.set(
            providers.gradleProperty('demoPort')
                    .orElse('not-a-number')
    )
}
```

**File `settings.gradle`:**

```groovy
rootProject.name = 'gradle-root-cause-lab'
```

Pick **one DSL** for the project; do not place both `build.gradle` and `build.gradle.kts` together expecting Gradle to merge the two scripts.

### 19.1. Preserves the Nested Exception

Java `Integer.parseInt` throws `NumberFormatException`, and the Groovy task catches and wraps it in `GradleException`. Therefore, running:

```bash
./gradlew validatePort -PdemoPort=abc --stacktrace
```

still exhibits the same cause hierarchy as Kotlin DSL. Source lines and stack frames will differ due to the different DSL.

## 20. Diagnostic Bad Habits to Avoid

**Mistake 1 — Reading only the last `BUILD FAILED` line.** Unfounded conclusions because you don't know which task or exception failed.

**Mistake 2 — Looking only at `Execution failed for task`.** That is the wrapper layer; inspect the cause and compiler/test/subprocess diagnostics.

**Mistake 3 — Always fixing the deepest exception without checking context.** `UnknownHostException` may come from a misconfigured URL; `NumberFormatException` may come from a bad CI property.

**Mistake 4 — Assuming every `org.gradle.internal` frame is a Gradle bug.** Usually Gradle is just orchestrating and wrapping an error from a custom plugin or application.

**Mistake 5 — Enabling `--debug` unconditionally and pasting logs onto public issues.** Can expose internal secrets and metadata.

**Mistake 6 — Disabling tests because `:test` failed.** Hides the failure instead of fixing it.

**Mistake 7 — Wiping all Gradle caches before reading the error.** Destroys evidence and wastes time when the bug is a bad API or config.

**Mistake 8 — Confusing child JVM stderr with the Gradle exception chain.** For `JavaExec`, the app error often sits outside `Exception is`.

**Mistake 9 — Editing app runtime dependencies when the failure is on the plugin classpath.** Target the right project and configuration.

**Mistake 10 — Changing Gradle, JDK, and plugin versions all at once.** You won't know which change actually fixed the problem.

**Mistake 11 — Treating `--continue` as a solution.** It can collect additional failures, but never eliminates the root cause.

**Mistake 12 — Using `ignoreFailures=true` or `-x test` to turn the build green.** No longer the same quality gate.

**Mistake 13 — Thinking the longest `--full-stacktrace` is always better.** Numerous internal frames bury the important frame.

**Mistake 14 — Reading only the IDE Gradle banner while ignoring Build/Sync output.** The summary UI often hides the actual cause.

**Mistake 15 — Assuming a vanished daemon is an "app Java code bug".** It can be an OOM, JVM crash, or terminated CI runner.

**Mistake 16 — Permanently turning off Configuration Cache when it fails without checking the code.** Read the problems report and fix the plugin/task state.

## 21. Diagnostic Lookup Table by Common Message

| Main Message | Do Not Jump to Conclusion | Where to Find Root Cause |
| --- | --- | --- |
| `BUILD FAILED` | Does not say what broke | `What went wrong`/`Exception is` |
| `Execution failed for task ':x'` | Does not mean a Gradle core bug | Task action / tool diagnostics |
| `Process ... non-zero exit value 1` | Does not mean JVM config is wrong | Child process stderr and exit reason |
| `Compilation failed` | Not necessarily a missing dependency | First `javac` / Kotlin compiler diagnostic |
| `There were failing tests` | Not necessarily a `Test` task implementation bug | JUnit HTML/XML/test method |
| `Plugin not found` | Do not fix via app `implementation` | Settings `pluginManagement`/marker/versions |
| `Could not resolve ...` | Do not assume the artifact does not exist | Repository/auth/metadata/SSL/offline |
| `Could not compile build file` | Do not edit Java `src/main` | DSL script line and compile errors |
| `Unknown property/method` | Do not tweak Gradle internals | Build script/extension/task API |
| `NoClassDefFoundError` | Do not assume JVM is too old | Runtime classpath/class initialization |
| `NoSuchMethodError` | Do not assume source compile failed | Plugin/library binary compatibility |
| `UnsupportedClassVersionError` | Do not fix via cache wipe | JVM loading class vs. compiled bytecode |
| `SSLHandshakeException` | Do not disable TLS verification | Certificate/truststore/proxy |
| `Connection refused` | Do not assume a Gradle bug | Host/port/server/network |
| `Gradle daemon disappeared` | Cannot always demand a Java stacktrace | Daemon/OS/CI crash logs |
| `Configuration cache problems` | Do not stop at `problems=warn` | Cache problems report and plugin state |
| `NO-SOURCE` on `test` | Does not mean tests pass | Source sets / test discovery |
| `UP-TO-DATE` despite changed input | Do not assume everything is right | Task declared inputs/outputs |
| `FROM-CACHE` with wrong output | Do not assume a compiler bug | Cache key / input tracking / trust |

## 22. Writing a Reproducible Bug Report

A high-quality bug report does not simply attach "Build failed". Template:

```text
Title:
  validatePort fails when demoPort contains non-numeric text

Environment:
  Gradle Wrapper: [actual version from ./gradlew --version]
  Gradle JVM: [actual JDK vendor/version]
  OS: [actual OS]
  Source commit: [actual commit SHA]

Exact command:
  ./gradlew validatePort -PdemoPort=abc --stacktrace --console=plain

Observed:
  Execution failed for task ':validatePort'.
  demoPort must be an integer: abc
  Caused by: NumberFormatException from string parsing

Expected:
  Task should accept only integer demoPort values
  or report an actionable validation error

Suspected root cause:
  Invalid Gradle project property demoPort supplied by invoker

Evidence:
  Redacted What went wrong + relevant Exception is frames
  Build script/task line
  Exit code and relevant logs
  No credentials or private paths in public report

Fix and verification:
  Supply -PdemoPort=8080 or fix environment property source
  Re-run same task; then ./gradlew clean check
```

Brackets indicate fields to fill with **real environment data**, never guessing learner versions or commits. For complex failures, attach a minimal reproducer repo or redacted logs so others can verify.

### 22.1. Identifying Correlation with Recent Changes

If an error appears after upgrading a plugin, Gradle, or JDK, compare:

- Last known-good commit/version.
- First failing commit/version.
- Any changes in dependency locks or verification metadata?
- Any new source files or generated task inputs?
- Are IDE Gradle JVM and CI JDK still what they were before?
- Was there a remote repository or cache outage at the time of failure?

Bisecting helps, provided the test is reproducible. If the failure is intermittent, multiple runs and environmental diagnostics may be needed to avoid false conclusions.

### 22.2. When to File a Bug Against Gradle vs. a Third-Party Plugin

Suspect a Gradle core bug only with a minimal reproduction, plugin/application code reasonably ruled out, and version compatibility verified. If the stacktrace lies primarily inside a third-party plugin, check that plugin's documentation/issues and compatibility matrix first. Report to Gradle when there is evidence of a bug in Gradle's public behavior; include version, reproducer, and sanitized stacktrace.

## 23. Practice Exercises

**Exercise A — Identify the wrapper.** A log shows `Execution failed for task ':validatePort'` and `NumberFormatException`. Write three sentences: which task failed, what the error context is, and which input was wrong.

**Exercise B — Build the lab.** Create `gradle-root-cause-lab` per Section 6, run `clean test classes`, `validatePort -PdemoPort=8080`, and `run --quiet`. Confirm stdout `ready on port 8080`.

**Exercise C — Nested cause.** Run `validatePort -PdemoPort=abc --stacktrace`. Locate `GradleException` and `NumberFormatException` in the output, and note the first frame belonging to the custom task.

**Exercise D — Direct validation.** Run `validatePort -PdemoPort=70000 --stacktrace`. Why does the range error have no nested `NumberFormatException`?

**Exercise E — Child JVM.** Run `run --args=abc --stacktrace`. Distinguish `demo.Main`'s stderr from Gradle's `JavaExec` exit-code wrapper.

**Exercise F — Standalone Java.** Compile `PortParser` and `Main` with `javac`, and run `java ... demo.Main abc` and `java ... demo.Main 8080`. Why does the first command contain no Gradle task wrapper?

**Exercise G — JUnit.** Add `intentionallyFailsForDiagnosisOnly` in a copy, run the test filter, inspect `build/test-results/test`, and identify expected vs. actual.

**Exercise H — Kotlin DSL compilation.** Introduce an invalid identifier `unknownMethodName` in a copy of the build script. Locate the file/line of `Unresolved reference`. Why is a long stacktrace less helpful than the compiler diagnostic?

**Exercise I — Missing plugin.** Use a nonexistent plugin ID in a copy, and compare `pluginManagement.repositories` with project `repositories`. Where does the proper fix belong?

**Exercise J — Dependency failure.** Simulate a nonexistent library using test coordinates, and find `Could not find ...` in the failure report. Why won't wiping the cache create the artifact?

**Exercise K — 401/403/SSL.** Against an authorized test private repository, classify authentication, authorization, certificate trust, and network failures; never print credentials.

**Exercise L — JDK compatibility.** Compare `./gradlew --version`, `java -version`, and `javaToolchains`. State where a Java 21 plugin running on a Java 17 daemon will fail.

**Exercise M — IDE vs. CLI.** When IDE sync fails while Wrapper `help` passes, record differing tasks, Gradle JVM, and settings. Point out what evidence suggests an IDE integration bug.

**Exercise N — Daemon crash.** Locate daemon logs when the daemon disappears; list three reasons why a Java stacktrace may not appear in the console.

**Exercise O — Configuration Cache.** Write a custom task attempting to read `project.name` during execution in a copy, enable Configuration Cache, read the problems report, and propose a typed task input.

**Exercise P — Full stacktrace.** Compare `--stacktrace` and `--full-stacktrace` output on the same error. Why should the first `org.gradle.internal` frame not be treated as the root cause?

**Exercise Q — Independent failures.** Use `--continue` on a project with two independent tasks designed to fail. Analyze each failure block without merging their causes.

**Exercise R — Log security.** Draft a bug report from CI logs containing a private URL and dummy token. Redact sensitive info while preserving useful exception class/task/file:line details.

**Exercise S — Do not mask errors.** Someone "fixed" a `:test` failure with `ignoreFailures=true`. Explain why the fix is invalid and restore the test gate.

**Exercise T — Regression testing.** After fixing the `demoPort` property, run the single task and `clean check`. When is an integration test for configuration from CI still needed?

### Self-Check Questions

1. Why is `BUILD FAILED` not the root cause?
2. What questions do `Where` and `What went wrong` answer?
3. When does `Exception is` appear?
4. How does `--stacktrace` differ from `--full-stacktrace`?
5. How does `--info` help alongside `--stacktrace`?
6. Why can `--debug` be dangerous in CI?
7. What does `Caused by` describe in a Java `Throwable`?
8. How does `Suppressed` differ from `Caused by`?
9. Does `... N more` indicate N new exceptions?
10. Why shouldn't you always fix the deepest cause while ignoring context?
11. Where does task path `:compileJava` suggest reading information?
12. Is a Kotlin DSL unresolved reference error configuration or task execution?
13. Why check `pluginManagement` for plugin not found?
14. Where should you read stderr for a `JavaExec` failure?
15. Does process exit code 1 prove a Gradle bug?
16. When `:test` fails, how do test HTML/XML reports help?
17. How does `--tests` help narrow down failures?
18. Why does `NO-SOURCE` not prove tests pass?
19. Which two JVM/bytecode contexts does `UnsupportedClassVersionError` relate to?
20. What can cause `NoSuchMethodError`?
21. Why shouldn't an SSL dependency failure be fixed by disabling TLS?
22. Does `--refresh-dependencies` create an unpublished module?
23. When the daemon disappears, which logs beyond the console should you read?
24. Where does the Configuration Cache problems report point for root cause?
25. Why can deleting caches immediately destroy diagnostic evidence?
26. Does `--continue` fix an active error?
27. When IDE differs from CLI, which environment variables/settings should be compared?
28. Why does a bug report need the exact Gradle command, commit, and JDK?
29. When should you rerun a task instead of trusting `UP-TO-DATE`?
30. What indicates a faulty fix: a single task passing while release gates still fail?
31. Why shouldn't full internal Build Scans be posted to public trackers?
32. When should you suspect a Gradle core bug rather than plugin/build logic?

## 24. Official Documentation

- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html)
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Gradle Command-Line Interface](https://docs.gradle.org/current/userguide/gradle_command_line.html)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html)
- [Gradle — Build Scans](https://docs.gradle.org/current/userguide/inspect.html)
- [Oracle Java — Throwable API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html)

**Remember:** A Gradle failure report can wrap multiple layers of error. Use `Where`/`What went wrong` to pinpoint the phase and task, `--stacktrace` to trace exceptions and causes, `--info` to inspect pre-failure context, and compiler/test/subprocess reports to locate **the cause in the exact executing tool**. `Caused by` and frames belonging to your own code are usually more informative than a generic `BUILD FAILED`, though do not overlook the contextual wrapper. Fix an evidence-backed root cause, reproduce, and re-run the quality gate; never mask failures by skipping tasks, wiping caches, or cranking up verbosity blindly.