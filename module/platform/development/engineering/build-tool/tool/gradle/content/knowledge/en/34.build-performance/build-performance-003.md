# Configuration Avoidance and Eliminating Unnecessary Work in Gradle

## 1. Goal: Faster Builds by Not Doing Work You Don't Need

A Gradle build with hundreds of tasks does not have to be slow. The problem is rarely **how many tasks are defined**, but rather how many tasks are **created and configured prematurely**, unnecessary **dependency resolution** or I/O, and **task actions** that should have been skipped via up-to-date checking.

For instance, a developer only wants to run `./gradlew help`, yet the build script:

- Creates and configures 300 custom tasks immediately.
- Scans every source directory across all modules.
- Resolves the entire `runtimeClasspath` just to print JAR names.
- Reads a large JSON config even though no task needs it.
- Makes an HTTP request to check for a new version, even when only running `clean`.
- Configures every `Test`, `Javadoc`, and `Jar` task via eager APIs.
- Runs integration tests, packaging, and publishing when the developer only wants to compile.

That is **unnecessary work** that Gradle provides mechanisms to avoid, provided build logic is designed properly.

This lesson focuses on two layers:

1. **Configuration avoidance:** do not instantiate/configure a task until it is actually required for the execution graph.
2. **Work avoidance:** avoid executing unnecessary work through an accurate task graph, declared inputs/outputs, `UP-TO-DATE`, `NO-SOURCE`, build cache, selective task invocation, and configuration cache.

We will cover APIs such as `tasks.register`, `TaskProvider`, `tasks.named`, and `configureEach`; how to avoid `tasks.create`, `getByName`, and `all { }`; and walk through a **standalone Gradle Kotlin DSL + Java 17 demo** along with how to verify behavior from logs.

After this lesson, you will be able to:

- Distinguish **task registration**, **task realization/configuration**, and **task execution**.
- Explain why `register` alone is not enough if other code calls `get()` or `all { }`.
- Use `TaskProvider` to wire task dependencies and output Providers without forcing eager configuration.
- Configure existing tasks lazily with `named`/`configureEach`.
- Avoid resolving dependencies, reading files, or making HTTP calls during the configuration phase.
- Distinguish `onlyIf`, `enabled=false`, `NO-SOURCE`, and excluding a task from the task graph.
- Model inputs/outputs so Gradle automatically skips repeated work.
- Measure performance properly: separate configuration time, task execution time, and up-to-date/cache outcomes.
- State when configuration cache, build cache, configuration-on-demand, compile avoidance, and parallelism help.
- Verify with a baseline and single-variable changes rather than claiming speedups by intuition.

**Principle:** do not optimize by “blindly disabling important tasks”; build an **accurate task graph, lazy values, and complete inputs/outputs** so Gradle can skip work **without dropping required results**.

## 2. Three Gradle Phases and Four Places to Save Work

Gradle has three main phases:

```text
Initialization
    |
    v
Settings / project structure
    |
    v
Configuration phase
    |--- Apply plugins
    |--- Evaluate build scripts
    |--- Register tasks and lazy configuration actions
    |--- Realize tasks needed for the requested task graph
    |
    v
Execution phase
    |--- Decide task outcomes
    |--- Perform task actions only when necessary
    |--- Reuse or restore prior outputs if allowed
    |
    v
Results / artifacts / reports
```

In a large build, there are **at least four independent performance questions**:

| Question | Appropriate mechanism | Typical indicator |
| --- | --- | --- |
| Does this task need to be **configured**? | Configuration avoidance | Unrelated tasks are not realized |
| Does this build need to be **configured again**? | Configuration cache | Reused configuration cache entry |
| Does a selected task need to **execute its action**? | Up-to-date checking, `NO-SOURCE`, `onlyIf` | `UP-TO-DATE`, `NO-SOURCE`, `SKIPPED` |
| Can the task output come from a previous build? | Build cache | `FROM-CACHE` |

**Do not conflate:**

- A **registered** task is not necessarily **realized**.
- A **realized/configured** task is not necessarily **executed**.
- A task that **did not execute** could be `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED` — each has a distinct meaning.
- A task **not in the graph** is not a `SKIPPED` task. It simply was not requested, nor pulled in by any dependency.
- The configuration cache reuses the **configured graph**, not the binary artifacts of the build cache.
- `--parallel` can lower elapsed time, but it is not a **work elimination** mechanism, since the same amount of work runs concurrently.

An optimized build must still preserve task ordering and contracts: skipping `test` may cut runtime, but it is not a valid optimization if CI gates require tests.

## 3. Registering vs. Creating a Task

In Gradle Kotlin DSL, compare:

```kotlin
// Eager: the task is created/configured immediately when DSL reaches this line.
tasks.create("generateDocs") {
    group = "documentation"
    // Configuration action runs immediately during the configuration phase.
}
```

```kotlin
// Lazy: creates a registration and configures only when the task needs realization.
val docsTask = tasks.register("generateDocs") {
    group = "documentation"
    // Configuration action runs only when Gradle needs the task instance.
}
```

`tasks.register` returns a **`TaskProvider<Task>`**, not the `Task` instance itself. Gradle knows the task name and type and can reference the provider in task relationships without paying the full cost of instantiating/configuring it upfront.

**Key observation:** `./gradlew help` normally does not need a custom `generateDocs` task. If the task is registered lazily and nothing forces realization, its configuration action does not run. With `create`, the action runs even for `help`.

A task being **registered** does not mean code inside `tasks.register("...") { ... }` never runs. It runs when the task is needed in the graph, when an eager API requests the instance, or when another piece of logic forces realization.

### 3.1. Registration, realization, and execution are three distinct events

```text
BUILD SCRIPT:
tasks.register("generateDocs") { configAction }
       |
       | registration, does not call configAction immediately
       v
TaskProvider<...>
       |
       +--- ./gradlew help ----------> task instance not needed
       |
       +--- ./gradlew generateDocs --> realize task, run configAction
                                           |
                                           v
                                      execution graph
                                           |
                                           v
                                      doLast / @TaskAction
```

For a task with an action and output, even after being realized it can still be `UP-TO-DATE` and **skip executing** its action on the second run. `CONFIGURE ...` logs occur during configuration; `EXECUTE ...` logs occur inside the task action. Our demo prints both types of logs to make this boundary visible.

### 3.2. Gradle may realize a task even if it ends up doing no work

A task pulled into the graph (requested directly via CLI or as a dependency) usually must be realized/configured so Gradle knows its inputs, outputs, predicates, and task relationships. Afterward, the task can still finish as `NO-SOURCE` or `UP-TO-DATE`.

Thus **configuration avoidance does not mean tasks in the graph never need configuration**. It avoids the cost for **tasks not needed in the current invocation**.

## 4. API Reference: Lazy APIs to Use vs. Eager APIs to Avoid

| Purpose | Lazy API to use | Eager API or avoidance-breaking pattern |
| --- | --- | --- |
| Add a task | `tasks.register("name")` | `tasks.create("name")`, task shorthand |
| Add a typed task | `tasks.register<MyTask>("name")` | `tasks.create("name", MyTask::class.java)` |
| Configure a task by name | `tasks.named("test").configure { ... }` | `tasks.getByName("test").apply { ... }` |
| Configure all tasks of a type | `tasks.withType<Test>().configureEach { ... }` | `tasks.withType<Test>().all { ... }` |
| Configure all tasks as needed | `tasks.configureEach { ... }` | `tasks.all { ... }` |
| Reference a task in the graph | `TaskProvider` | `tasks.named("x").get()` during configuration |
| Wire outputs between tasks | `taskProvider.flatMap { it.outputFile }` | Hardcode file path and call `taskProvider.get()` |
| Create a derived value | `provider.map { ... }` | `provider.get()` directly inside `apply()`/build script |
| Configure a configuration by name | `configurations.named("runtimeClasspath")` | `configurations.getByName("runtimeClasspath")` when instance not needed |
| Configure multiple configurations | `configurations.configureEach { ... }` | `configurations.all { ... }` |

**Note 1:** `tasks.withType<Test>()` returns a **lazy collection view**, but calling `all { }` or the eager overload `withType(Test::class.java) { ... }` can realize existing tasks. The clearest pattern is `withType<Test>().configureEach { ... }`.

**Note 2:** `TaskProvider.get()` is not syntactically forbidden; it is a valid API when you genuinely need the instance. However, calling it unnecessarily during the **configuration phase** breaks lazy task configuration.

**Note 3:** Older versions/plugins may still use APIs that lack avoidance support. When refactoring shared build logic, prioritize migrating plugins/tasks one by one with performance evidence rather than rewriting everything without tests.

## 5. Standalone Java 17 + Gradle Kotlin DSL Demo

We will build a Gradle project containing:

- A custom task `generateMessage` using managed properties and declared inputs/outputs.
- A task `messageZip` needed only for packaging, consuming `generateMessage`'s output via `TaskProvider`.
- A Java 17 source file and `runApp` to verify compilation/`JavaExec`.
- `CONFIGURE ...` and `EXECUTE ...` logs to observe whether a task was realized or executed.
- Zero third-party dependencies; no Maven Central needed.

**Requirements:** JDK 17 and a Gradle Wrapper supporting Java 17. If starting from an empty directory without a Wrapper, temporarily use an installed Gradle to run `gradle wrapper`, then use the Wrapper for reproducible runs. Do not treat a missing Gradle Wrapper as a configuration-avoidance error.

### 5.1. Directory structure

```text
avoidance-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── data/
│   └── message.txt
├── src/main/java/demo/Main.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

Start in a **clean dedicated workspace** so IDEs, CI, formatting tools, or other processes do not modify files during experiments.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "avoidance-lab"
```

### 5.3. File `data/message.txt`

```text
hello gradle
```

The file may end with LF or CRLF. The demo task uses `trimEnd('\r', '\n')` to keep output text consistent, though **different file bytes can still invalidate the task**. That is expected because Gradle fingerprints file input bytes.

### 5.4. File `src/main/java/demo/Main.java`

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("JAVA_17_OK");
    }
}
```

You can compile and run it standalone with Java 17 (after creating the output directory):

Linux/macOS:

```bash
mkdir -p build/manual-classes
javac --release 17 -d build/manual-classes src/main/java/demo/Main.java
java -cp build/manual-classes demo.Main
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac --release 17 -d build\manual-classes src\main\java\demo\Main.java
java -cp build\manual-classes demo.Main
```

**Exact stdout of the Java program:**

```text
JAVA_17_OK
```

The `javac`/`java` commands prove the standalone Java source is valid; they do **not** verify that Gradle tasks are configured lazily.

### 5.5. Complete `build.gradle.kts`

```kotlin
import java.nio.charset.StandardCharsets
import java.util.Locale

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.JavaExec
import org.gradle.api.tasks.bundling.Zip

plugins {
    java
}

group = "org.example"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

// Class in the build script for demo purposes. Can be moved to build-logic
// if shared across multiple modules.
abstract class GenerateMessageTask : DefaultTask() {

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val inputText: RegularFileProperty

    @get:Input
    abstract val label: Property<String>

    @get:OutputFile
    abstract val outputText: RegularFileProperty

    @TaskAction
    fun generate() {
        val source = inputText.get().asFile
            .readText(StandardCharsets.UTF_8)
            .trimEnd('\r', '\n')

        val result =
            label.get() + ":" + source.uppercase(Locale.ROOT) + "\n"

        val file = outputText.get().asFile
        file.parentFile.mkdirs()
        file.writeText(result, StandardCharsets.UTF_8)

        logger.lifecycle("EXECUTE generateMessage")
    }
}

// 1) Task needed when the developer requests generating the text file.
val generated = tasks.register<GenerateMessageTask>("generateMessage") {
    group = "build"
    description = "Generate one reproducible text file"

    logger.lifecycle("CONFIGURE generateMessage")

    inputText.set(layout.projectDirectory.file("data/message.txt"))
    label.convention(
        providers.gradleProperty("messageLabel").orElse("MESSAGE")
    )
    outputText.set(
        layout.buildDirectory.file("generated/message.txt")
    )
}

// 2) Task for packaging only; not wired into the build lifecycle.
tasks.register<Zip>("messageZip") {
    group = "distribution"
    description = "Package generated text only when requested"

    logger.lifecycle("CONFIGURE messageZip")

    archiveBaseName.set("messages")
    archiveVersion.set("1.0")
    destinationDirectory.set(layout.buildDirectory.dir("bundles"))

    // Provider lazily wires the output source and producer task.
    from(generated.flatMap { it.outputText }) {
        into("payload")
    }
}

// 3) JavaExec only for running the Java app.
tasks.register<JavaExec>("runApp") {
    group = "application"
    description = "Run Java 17 application"

    logger.lifecycle("CONFIGURE runApp")

    mainClass.set("demo.Main")
    classpath = sourceSets.main.get().runtimeClasspath
}

// 4) Configure JavaCompile tasks by type without realizing everything.
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

**Explanation of details affecting performance:**

1. `plugins { java }` registers many Java-related tasks, with no reason to force all of them to realize when only `help` is invoked.
2. `GenerateMessageTask` uses `@InputFile`, `@Input`, and `@OutputFile` so Gradle tracks state. Annotating `@InputFile` alone does not make a task cacheable; it enables **up-to-date checking**, while build caching additionally requires cacheability.
3. `PathSensitivity.NONE` is appropriate because the output does not include the source filename/path, only its contents.
4. `label.convention(providers.gradleProperty(...).orElse("MESSAGE"))` sets up a lazy relationship; `get()` is not called inside the configuration block.
5. `logger.lifecycle("CONFIGURE ...")` sits inside the task's configuration action. With `tasks.register`, this block **does not necessarily run** in invocations that do not need the task.
6. `logger.lifecycle("EXECUTE ...")` sits inside `@TaskAction` and only appears if the action executes.
7. `generated` is a `TaskProvider<GenerateMessageTask>`; this reference **is not the task instance itself**.
8. `generated.flatMap { it.outputText }` describes the producer's output provider. `Zip.from(...)` consumes it as an input file; Gradle infers the task dependency automatically.
9. `messageZip` is **not** wired to `assemble` or `build` in the baseline. Developers invoke `messageZip` directly; thus `./gradlew compileJava` does not spend time packaging a custom ZIP.
10. `runApp` is realized only when invoked (or depended upon). It uses `sourceSets.main.runtimeClasspath` and does not resolve external dependencies during `help`.
11. `withType<JavaCompile>().configureEach` configures encoding when a `JavaCompile` task is realized, without forcing every `JavaCompile` task to configure immediately.
12. Calling `get()` inside `@TaskAction` is proper because that is when the action needs actual values; calling `get()` during build configuration to make arbitrary task decisions can break lazy wiring.
13. The Java plugin already provides `classes`, `jar`, `build`, `check`, and `clean`; no need to reinvent lifecycle tasks.
14. There are no `println` calls, file reads, or network requests at the root of the script aside from brief Gradle configurations.

**Important:** Kotlin DSL auto-imports common Gradle APIs, but the example includes explicit imports for task annotations/`Zip`/`JavaExec` to reduce reliance on implicit imports. No `mavenCentral()` is needed because the demo uses Gradle core plugins and the JDK.

## 6. Experiment 1: `help` Does Not Need Custom Tasks

In the `avoidance-lab` directory, Linux/macOS:

```bash
./gradlew help --no-configuration-cache --console=plain
```

PowerShell:

```powershell
.\gradlew.bat help --no-configuration-cache --console=plain
```

**Expected behavior with the baseline demo (no other plugins forcing task realization):**

- `:help` executes or receives an appropriate outcome.
- `CONFIGURE generateMessage` **does not appear**.
- `CONFIGURE messageZip` **does not appear**.
- `CONFIGURE runApp` **does not appear**.
- `EXECUTE generateMessage` **does not appear**.
- No new `build/generated/message.txt` **is created by the task**.
- No new `messages-1.0.zip` is created by the task.

If an old output file already exists in `build/`, do not treat it as proof that `help` just created it. Use a clean sandbox or inspect timestamps/task outcomes.

**Why pass `--no-configuration-cache`?** If the configuration cache is enabled, Gradle can skip the entire configuration phase on subsequent runs. To study **task configuration avoidance**, disable the configuration cache first so you do not confuse why configuration logs are absent.

**Do not use `./gradlew tasks --all` as a substitute measurement for `help`.** Task inventory/inspection may realize or configure additional tasks to display details; that is a different request. The goal here is observing a `help` invocation that does not need application tasks.

## 7. Experiment 2: Requesting Only `generateMessage`

Linux/macOS:

```bash
./gradlew generateMessage --no-configuration-cache \
  --no-build-cache --console=plain
cat build/generated/message.txt
```

PowerShell:

```powershell
.\gradlew.bat generateMessage --no-configuration-cache --no-build-cache --console=plain
Get-Content build\generated\message.txt
```

Expected lines in Gradle logs:

```text
CONFIGURE generateMessage
> Task :generateMessage
EXECUTE generateMessage
```

This is a **representative excerpt**, not a guarantee on the order of unrelated messages or the full console output. In particular, `compileJava`, `runApp`, or `messageZip` should not run for this request.

**Exact** contents of `build/generated/message.txt` (single line with trailing newline):

```text
MESSAGE:HELLO GRADLE
```

**What to observe:**

- `generateMessage` was realized/configured because it was directly requested.
- The task action read the input file and label property correctly.
- Gradle produced the declared output file.
- No Java dependency resolution or `Main.java` compilation was needed.
- `messageZip` was not needed, so it was neither configured nor executed.
- Task configuration stayed minimal while actual file I/O ran inside `@TaskAction`.

### 7.1. Running a second time with no changes

```bash
./gradlew generateMessage --no-configuration-cache \
  --no-build-cache --console=plain
```

Expected:

```text
CONFIGURE generateMessage
> Task :generateMessage UP-TO-DATE
```

On the second run, **the configuration action still runs** because we explicitly disabled the configuration cache and `generateMessage` was requested. However, **the task action does not run**, so **there is no** `EXECUTE generateMessage`. These are two different kinds of work avoided:

- Configuration avoidance skips configuring **unrelated** tasks.
- Up-to-date checking skips executing the action of a task **that is in the graph** but needs no re-processing.

If the task is not `UP-TO-DATE`, check `--info` to see why: changed input, missing output, changed task implementation, an IDE touching outputs, or missing execution history.

### 7.2. Changing a single input value

```bash
./gradlew generateMessage -PmessageLabel=NOTE \
  --no-configuration-cache --no-build-cache --console=plain
cat build/generated/message.txt
```

The file should be:

```text
NOTE:HELLO GRADLE
```

This is a controlled change of `@Input` without editing any source file. The task action must re-run when the label changes. Running again with the **same** `-PmessageLabel=NOTE` and unchanged files typically returns `UP-TO-DATE`.

Dropping `-PmessageLabel` reverts to the default `MESSAGE` and triggers the task again because the input value changed.

## 8. Experiment 3: `messageZip` Appears Only When Needed

Linux/macOS:

```bash
./gradlew messageZip --no-configuration-cache \
  --no-build-cache --console=plain
```

PowerShell:

```powershell
.\gradlew.bat messageZip --no-configuration-cache --no-build-cache --console=plain
```

Because `messageZip` declares:

```kotlin
from(generated.flatMap { it.outputText }) {
    into("payload")
}
```

Gradle knows the Zip's source file comes from `generateMessage`. When `messageZip` is selected, the producer task must be realized to build the dependency graph, and its output must exist before Zip packaging.

Result in a workspace with stable inputs:

- `CONFIGURE messageZip` appears.
- `CONFIGURE generateMessage` can also appear because the producer is needed for the graph.
- `generateMessage` is typically `UP-TO-DATE` if the output is already valid.
- `messageZip` builds `build/bundles/messages-1.0.zip` if missing or if contents/metadata changed.
- `runApp` is not needed.
- Source file inside the Zip: `payload/message.txt`.

Inspect the ZIP contents with an appropriate tool:

```bash
unzip -l build/bundles/messages-1.0.zip
```

Or if `unzip` is unavailable but you have a JDK:

```bash
jar tf build/bundles/messages-1.0.zip
```

**Expected:** the archive contains `payload/message.txt`. The archive filename follows `archiveBaseName=messages` and `archiveVersion=1.0`. The `Zip` contains only its configured contents; it is not an Application distribution with start scripts or runtime JARs.

### 8.1. Do not force the producer with `get()`

Avoid:

```kotlin
val generatedTask = tasks.named<GenerateMessageTask>("generateMessage").get()

tasks.register<Zip>("messageZip") {
    from(generatedTask.outputText)
}
```

Calling `get()` at top level forces the producer task to realize even when running `help`. The right solution is to **keep the `TaskProvider`**, derive its output provider via `flatMap`, and let Gradle infer the dependency.

### 8.2. Do not hardcode output paths when a Provider is available

```kotlin
tasks.register<Zip>("messageZip") {
    from("build/generated/message.txt")
}
```

This might find the file if the task already ran, but it carries no information about **which task produces the file**; `messageZip` may read a stale file, fail with missing file, or trigger implicit dependency validation errors. Using a Provider tied to the producer output is cleaner and survives changes to the build directory or output filename.

## 9. Experiment 4: Java Code Runs Without Building the ZIP

`src/main/java/demo/Main.java` is already in place. Run:

Linux/macOS:

```bash
./gradlew runApp --no-configuration-cache \
  --no-build-cache --console=plain
```

PowerShell:

```powershell
.\gradlew.bat runApp --no-configuration-cache --no-build-cache --console=plain
```

Expected program stdout:

```text
JAVA_17_OK
```

`runApp` is a `JavaExec` task using Java `runtimeClasspath`. Gradle may need `compileJava` and `processResources`/`classes` outputs, but **does not** need `generateMessage` or `messageZip`.

This illustrates **omitting unrelated tasks from the execution graph**: do not build custom reports or ZIPs if the Java application does not depend on them.

**Invoke only `./gradlew compileJava`** when you want to compile. Invoke `./gradlew build` when you want both assembly and verification. Avoid using a broad lifecycle task for every local loop when your current goal is running a single unit test or compiling one module.

## 10. Refactoring Legacy Eager Tasks: Test One Change at a Time

A legacy task might be written as:

```kotlin
// OLD STYLE: anti-pattern demo; do not place alongside tasks.register of the same name.
tasks.create("legacyReport") {
    logger.lifecycle("CONFIGURE legacyReport")
    doLast {
        logger.lifecycle("EXECUTE legacyReport")
    }
}
```

With `tasks.create`, task configuration runs when the build script is evaluated. Thus `./gradlew help --no-configuration-cache` can print:

```text
CONFIGURE legacyReport
```

without printing `EXECUTE legacyReport`, because the task was not requested.

**Proper fix** using `tasks.register`:

```kotlin
tasks.register("legacyReport") {
    logger.lifecycle("CONFIGURE legacyReport")
    doLast {
        logger.lifecycle("EXECUTE legacyReport")
    }
}
```

After the fix, `./gradlew help --no-configuration-cache` does not need to realize `legacyReport` and normally will not print that configuration message.

**Test accuracy:** test the two build script versions **in separate runs** without declaring two tasks with the same name simultaneously. Keep the configuration cache disabled so logs reflect current configuration, and check that no other code calls `getByName` or `all { }` on the task.

### 10.1. Why changing `create` to `register` may not be enough

Suppose a project switched to `register` but still contains:

```kotlin
tasks.all {
    logger.lifecycle("CONFIGURE TASK " + name)
}
```

`tasks.all { ... }` is an eager collection configuration action: it can cause many registered tasks to realize, negating the benefits of `register`. Switch to:

```kotlin
tasks.configureEach {
    logger.lifecycle("CONFIGURE TASK " + name)
}
```

**Do not put this logging in production**: it is purely sandbox instrumentation; in large systems, use appropriate build profiling/scans or tracing.

## 11. `tasks.named`: Configuring an Existing Task Without Fetching Its Instance Immediately

With the Java plugin, the `jar` task is already registered. Custom conventions should configure it via:

```kotlin
import org.gradle.jvm.tasks.Jar

tasks.named<Jar>("jar") {
    archiveClassifier.set("plain")
}
```

This is a **separate example**, not part of the baseline demo because changing the classifier changes the JAR filename. `named<Jar>` returns a provider and registers a lazy configuration action.

Avoid:

```kotlin
tasks.getByName("jar").apply {
    // Resolves the task instance immediately at configuration time.
}
```

The problem with `getByName` is **forcing task realization**, even when the user only runs `help`. In contrast, `tasks.named("jar").configure { ... }` defers the configuration action until the `Jar` task needs to be realized.

### 11.1. Configuring via TaskProvider after registration

```kotlin
val report = tasks.register("report") {
    group = "reporting"
}
report.configure {
    description = "Prepare report if requested"
}
```

`report.configure { ... }` remains lazy task configuration. However, scattering multiple configuration blocks can make code harder to follow; prefer placing configuration inside the registration block where practical.

### 11.2. `tasks.withType<JavaCompile>().configureEach`

A common convention:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

`configureEach` registers an action that runs only for `JavaCompile` tasks **that get realized**, whereas:

```kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
```

is eager and can cause many existing `JavaCompile` tasks to be created/configured. In a multi-project build with hundreds of tests/source sets, the difference can be substantial.

### 11.3. Do not misunderstand calling `withType` alone

`tasks.withType<JavaCompile>()` creates a collection view; by itself it is not equivalent to `all { }`. The issue arises when **iterating/eagerly querying** or attaching a callback with eager semantics. Read the exact Gradle API rather than assuming `withType` is automatically slow.

## 12. `TaskProvider` and Task Relationships: Not Every Relationship Pulls Work

Gradle has multiple ways to express relationships:

| Relationship | Meaning | Pulls the other task into the graph? |
| --- | --- | --- |
| `dependsOn(other)` | This task needs the other task to finish first | **Yes**, when this task is requested |
| `finalizedBy(other)` | Run finalizer after the main task | **Yes**, if the main task is in the graph per Gradle rules |
| `mustRunAfter(other)` | If both are in the graph, enforce ordering | **Does not add the other task** |
| `shouldRunAfter(other)` | If both are in the graph, prefer ordering | **Does not add the other task** |
| Provider-derived file dependency | Consumer needs the producer's output file | **Can automatically infer the producer task** |
| `onlyIf { false }` | Skip the selected task's action | **Does not remove the task from configuration/graph** |

**A costly mistake:** adding:

```kotlin
tasks.named("compileJava") {
    dependsOn("generateAllReports")
}
```

just to make sure reports stay fresh. This forces every compilation to pull in reporting, which can be slow and is not a true dependency of Java compilation. If a report is not a compile input, do not wire it into `compileJava`.

Conversely, when a task truly **consumes the output** of another task, a proper dependency/Provider is mandatory; dropping `dependsOn` to “optimize” can lead to stale outputs, missing files, or race conditions.

### 12.1. Choosing the task graph by workflow

| What the developer wants | Appropriate task | Usually unnecessary |
| --- | --- | --- |
| Check Java compilation | `compileJava` | `test`, `distZip`, integration tests |
| Run unit tests | `test` | Maven publish or deployment |
| Run one test class | `test --tests "...Test"` | All other test suites |
| Pre-merge quality checks | `check` | Publishing artifacts |
| Build a JAR | `jar` or `assemble` | Remote upload |
| Build a ZIP on demand | `messageZip` | `runApp` |
| Publish a Maven module | `publish...To...Repository` | Unrelated tasks not required by publishing |
| Read help | `help` | Compilation, packaging, tests, network calls |

Do not treat `-x test` as a permanent performance solution for `build`. It skips required verification. Create dedicated workflow/lifecycle tasks with clear scope or invoke the exact task needed.

## 13. `onlyIf`, `enabled`, and `NO-SOURCE`: Skipping Actions, Not Configuration

One way to conditionally skip a task action is:

```kotlin
val diagnosticsRequested =
    providers.gradleProperty("runDiagnostics")
        .map { it.equals("true", ignoreCase = true) }
        .orElse(false)

tasks.register("diagnostics") {
    group = "verification"

    onlyIf("runDiagnostics=true was supplied") {
        diagnosticsRequested.get()
    }

    doLast {
        logger.lifecycle("DIAGNOSTICS EXECUTED")
    }
}
```

This is an **optional snippet** you can test independently in a build script. When invoked:

```bash
./gradlew diagnostics --no-configuration-cache --console=plain
```

The task can report:

```text
> Task :diagnostics SKIPPED
```

When invoked with:

```bash
./gradlew diagnostics -PrunDiagnostics=true \
  --no-configuration-cache --console=plain
```

the task action is allowed to run and prints `DIAGNOSTICS EXECUTED`.

**Do not misunderstand:** `onlyIf` is evaluated right before execution. Gradle still needs task properties/dependencies and normally realizes/configures the selected task; its required dependencies may already have run before the task's predicate is checked. If the goal is **keeping an expensive task out of the graph**, consider conditional registration or appropriate lifecycle wiring instead of tacking `onlyIf` onto the end of the chain.

### 13.1. `enabled=false` has similar limitations

`tasks.named("diagnostics") { enabled = false }` prevents the action from running, typically resulting in `SKIPPED`. However, the task still exists and can be realized. It can also cause downstream failures if the task produces an output required by a consumer. Never use `enabled=false` to drop a producer from the graph when downstream tasks still need its output.

### 13.2. `NO-SOURCE` is a different mechanism

With the Java plugin, if a source set contains no Java files, `compileJava` can finish as `NO-SOURCE`. Gradle skips compiling because there are no sources. This is input-based skipping, not a result of `tasks.register`, nor does it mean a project with Java sources will always compile quickly.

Custom tasks using `@SkipWhenEmpty` on file inputs follow similar semantics where appropriate. However, if a task needs to remove stale outputs when its input set becomes empty, check the contract/Gradle behavior instead of applying `@SkipWhenEmpty` blindly.

### 13.3. When conditional registration makes sense

If a feature applies only to certain modules:

```kotlin
val needsApiDocs =
    providers.gradleProperty("publicApi").orNull == "true"

if (needsApiDocs) {
    tasks.register("generateApiDocs") {
        group = "documentation"
        doLast {
            logger.lifecycle("Generate API docs for this module")
        }
    }
}
```

This is merely an **API pattern deciding registration at configuration time**: reading one lightweight Gradle property is an intentional decision, unlike reading huge files/network or realizing hundreds of tasks. Because whether the task exists changes based on the property, CLI/CI must keep the contract clear. If developers expect `generateApiDocs` to always exist as a stable task name, register it unconditionally and use `onlyIf`, or design a convention plugin with a typed extension.

**Never use conditional registration to hide a mandatory check**: if CI forgets `-PpublicApi=true`, the task vanishes and a release gate could be bypassed. Mandatory policies must have a managed source of truth.

## 14. Lazy Value Resolution: `Provider` and `Property`

Task configuration avoidance addresses task objects. However, **task input values** can also be expensive to compute. Gradle's Provider API defers value computation:

```kotlin
val prefixProvider =
    providers.gradleProperty("messageLabel").orElse("MESSAGE")

tasks.register<GenerateMessageTask>("generateMessage") {
    label.convention(prefixProvider)
}
```

`Property<T>` is both a configurable holder and a `Provider`. It supports:

- `convention(default)`: default value when not overridden.
- `set(value)`: explicit value.
- `set(provider)`: preserves a lazy relationship.
- `map { ... }`: creates a derived `Provider`.
- `flatMap { ... }`: chains a `Provider` returning another `Provider`.
- `orElse(...)`: fallback value.
- `get()`: resolves the value at the moment of the call.

**Anti-pattern:**

```kotlin
val prefixValue =
    providers.gradleProperty("messageLabel")
        .orElse("MESSAGE").get()

tasks.register<GenerateMessageTask>("generateMessage") {
    label.set(prefixValue)
}
```

While not a functional bug for a cheap prefix example, it forces reading the property during build script evaluation even when `help` does not need the task. If the value came from JSON, remote metadata, or a filesystem scan, the cost becomes obvious. Passing the `Provider` through to task inputs lets Gradle decide when resolution is required.

### 14.1. Do not use Provider transformations for side effects

`Provider.map { ... }` should be used for pure data transformations. Do not hide inside it:

- HTTP requests to upload artifacts.
- Writing files into `build/`.
- Running `git` or `npm`.
- Deleting/copying directories.
- Logging secrets.
- Invoking external processes not modeled as tasks.

Gradle may evaluate a `Provider` multiple times or at different phases; side effects make the task graph unreliable and break configuration-cache assumptions. Put real work inside `@TaskAction`, exec/Worker APIs, or properly typed plugin tasks.

### 14.2. Use typed file properties

`RegularFileProperty` and `DirectoryProperty` give tasks Gradle-managed paths and, when derived from another task's output property, carry implicit producer dependency information.

```kotlin
// Proper pattern when producer declares @OutputFile.
from(generated.flatMap { it.outputText })
```

Do not flatten to a raw path string early and lose producer tracking:

```kotlin
// Anti-pattern: breaks down when Gradle needs the producer task dependency.
from(generated.get().outputText.get().asFile)
```

If the task output changes its filename or directory, the `Provider` approach adapts automatically; eager file `.get()` forces realization and loses flexibility.

## 15. Keeping Heavy Work Out of the Configuration Phase

Common culprits that slow down configuration:

### 15.1. Resolving dependencies during configuration

**Avoid:**

```kotlin
// Anti-pattern: resolution occurs when the build script is evaluated.
val runtimeFiles = configurations.getByName("runtimeClasspath").files
println("Found " + runtimeFiles.size + " runtime files")
```

Calling `.files`/`asPath`/`toList()`/`isEmpty()` on a Gradle `FileCollection`/`Configuration` can force dependency resolution, triggering repository lookups, metadata reads, downloads, and I/O even during `help`.

**Better approach:** have the task accept the Gradle file collection as a declared input, then perform the work only when the task runs:

```kotlin
// Example task printing dependency files for diagnostics.
// Simple snippet; not a cacheable production task.
tasks.register("printRuntimeFiles") {
    val runtimeFiles = configurations.named("runtimeClasspath")

    doLast {
        val files = runtimeFiles.get().files
        files.sortedBy { it.name }.forEach {
            logger.lifecycle(it.name)
        }
    }
}
```

**Limitation of this snippet:** `doLast` is indirectly accessing configuration/project model state at execution time; it is a quick debugging demo, **not** a configuration-cache-compatible production pattern. For a long-lived custom task, declare a `ConfigurableFileCollection` annotated with `@Classpath`/`@InputFiles` on the task class and wire `configurations.runtimeClasspath` during configuration; the task action then reads only task properties. That approach is both lazy and far more compatible.

### 15.2. Scanning all files during plugin application

```kotlin
// Anti-pattern: executes immediately at configuration time.
val documents = fileTree("docs").files
    .filter { it.extension == "md" }
    .map { it.readText() }
```

A module with thousands of files pays this cost even on `help`. If a task needs documents, pass the `FileTree` as `@InputFiles` and read bytes inside `@TaskAction`. If you only need to check a small manifest that affects **build configuration**, use the Provider API and Gradle's proper configuration-input tracking per policy rather than global side effects.

### 15.3. Calling HTTP, external processes, or databases in `apply()`

Bad practice:

```kotlin
// Anti-pattern: always performs a network call in the configuration phase.
val latestVersion = java.net.URL(
    "https://example.invalid/version.json"
).readText()
```

`example.invalid` is a documentation domain, not a live endpoint. For reproducible builds, pin versions and manage dependencies explicitly instead of querying “latest” on every invocation. If you genuinely need to fetch external metadata, use a dedicated task with inputs/outputs/caching and a credentials policy. Never make network calls just to decide tasks on a `help` command.

### 15.4. Top-level conditionals do not make I/O lazy

```kotlin
// Wrong if expensiveOperation() computes heavy data immediately:
val data = expensiveOperation()

tasks.register("report") {
    doLast {
        // data was already computed at configuration time, even if report isn't called.
    }
}
```

Move `expensiveOperation()` into the task action **and model every input affecting it**. Avoid hiding heavy work behind helper functions invoked during plugin application.

## 16. Task Execution Work Avoidance: Inputs/Outputs Govern Correctness

Even when a task is configured lazily, once it is in the graph Gradle must decide whether to execute it.

In the demo, `GenerateMessageTask` declares:

- `@InputFile`: source text file.
- `@Input`: message label.
- `@OutputFile`: generated result.
- `@TaskAction`: action producing the output.

**Minimal experiment:**

1. Run `./gradlew generateMessage --no-build-cache` the first time: action produces the output.
2. Run the exact same command without changes: task is `UP-TO-DATE`; action does not run.
3. Change only `data/message.txt` from `hello gradle` to `hello java`: action re-runs.
4. Output file must become `MESSAGE:HELLO JAVA`.
5. Run again unchanged: `UP-TO-DATE`.

Gradle skips execution via **task state tracking**, not because the provider wasn't realized.

### 16.1. Key outcomes

| Outcome | Meaning |
| --- | --- |
| No special suffix | Task action executed successfully |
| `UP-TO-DATE` | Inputs/outputs unchanged; action skipped |
| `FROM-CACHE` | Outputs restored from the build cache |
| `NO-SOURCE` | File inputs/sources are empty per task rules |
| `SKIPPED` | Task actions skipped by predicate/flag/logic |
| `FAILED` | Task failed; optimization cannot be considered successful |

**Do not use elapsed time as the sole oracle.** A slow task might stem from environment/daemon/JDK warm-up; a fast task might be returning stale outputs. Always inspect both task outcomes and output contents.

### 16.2. Build cache is not the same as configuration cache

| | Build cache | Configuration cache |
| --- | --- | --- |
| What does it store? | Task outputs / transform results | Configured task graph and state |
| What does it avoid? | Executing the task action on cache hit | Reconfiguring the build on cache hit |
| Visible indicator | `FROM-CACHE` | Configuration cache reused message |
| What does it depend on? | Declared inputs, implementation, cacheability | Build scripts, settings, configuration inputs, plugin compatibility |
| Replaces lazy task registration? | No | No |
| Can both be enabled together? | Yes | Yes |

Do not enable `--configuration-cache` during an experiment counting task configuration actions before understanding how it behaves; a cache hit suppresses all configuration action logs, creating the illusion that all tasks are lazy even if eager code remains.

## 17. Configuration Cache: Reducing Repeated Configuration Phases

When build logic supports it, run:

```bash
./gradlew generateMessage --configuration-cache \
  --no-build-cache --console=plain
./gradlew generateMessage --configuration-cache \
  --no-build-cache --console=plain
```

The first run stores a configuration cache entry; on the second run, if no configuration inputs changed, Gradle can **reuse** the entry. On a cache hit, configuration code does not re-run, so `CONFIGURE generateMessage` may not appear on the second run.

**Conditions/limitations:**

- Configuration cache differs from the task output cache.
- Buildscript/plugin code must be compatible; do not access `Project`/configuration models from task actions in unsupported ways.
- Environment/system properties, settings/build scripts, and configuration input tracking affect cache keys and invalidation.
- Plugins with global listeners, cross-project mutation, or side effects may require refactoring.
- IDE import/sync does not necessarily share identical configuration-cache behavior with CLI builds.
- Dynamic/changing versions can trigger invalidation when dependency metadata expires.
- Configuration cache does not guarantee correct task outputs if a task omits declared inputs.

**Do not rush to enable `--configuration-cache-problems=warn` and treat the build as compatible.** If problems appear, fix the plugin/task model and re-test per your Gradle version's requirements. Warning mode is strictly for controlled migration.

## 18. Multi-Project Builds: Avoiding Cross-Project Configuration Slowdowns

Suppose:

```text
root/
├── settings.gradle.kts
├── api/build.gradle.kts
├── service/build.gradle.kts
├── cli/build.gradle.kts
└── build-logic/
```

A common anti-pattern at the root:

```kotlin
subprojects {
    tasks.withType<Test>().all {
        // Eagerly configures every Test task across many modules.
    }
}
```

This combines **cross-project configuration** with **eager task configuration**. When a developer only wants `:api:compileJava`, Gradle may spend time touching unrelated projects and tasks.

A better approach for monorepos is placing **convention plugins** in an included `build-logic` build; modules apply only the plugins they need. Inside plugins, use `tasks.withType<Test>().configureEach`/`tasks.named` and Provider-based properties.

Example module:

```kotlin
plugins {
    id("company.java-library-conventions")
}
```

This is an **architectural illustration**, not a built-in Gradle plugin; to run it, you must define the plugin ID and implementation yourself. The goal is avoiding a root script that knows every detail of all subprojects.

**Be careful:** simply moving `subprojects { ... }` into a helper function that still mutates every project during configuration does not solve performance or coupling. You must change the **ownership model**: each project applies its plugins, configuration is created lazily, and cross-project data flows through declared dependencies/variants.

### 18.1. Configuration-on-demand is not configuration avoidance

Gradle has an incubating flag `--configure-on-demand` aimed at **configuring only relevant projects**, rather than only relevant task instances. It operates at a different granularity:

- Configuration avoidance: defers **task realization/configuration**.
- Configuration-on-demand: attempts to skip configuring **unrelated projects**.
- Configuration cache: reuses **task graph configuration** across invocations.
- Build cache/up-to-date: avoids **task action execution**.

Configuration-on-demand has limitations when projects are coupled via `allprojects`/`subprojects` or share cross-project mutable state. Do not turn it on blindly in a monorepo without testing; fix project decoupling and conventions first.

### 18.2. Composite builds and build-logic

An included `build-logic` build may be compiled/configured to supply plugins, but that does not mean all of its tasks must run every time. Avoid plugins whose `apply()` performs network scans or eager configuration resolution. Modules simply declare capabilities, while plugins use `tasks.register` and Provider wiring to create work only when requested.

## 19. Compile Avoidance, Incremental Compilation, and Test Selection

You do not need to recompile every module just because one module changed.

### 19.1. Java compile avoidance

When a Java library changes a **method body** while keeping its **public ABI** intact, Gradle can skip recompiling downstream modules via compile avoidance (subject to inputs, Java plugin/toolchain/annotation processors). This is a separate optimization from task registration.

Example:

```java
package example.api;

public final class Maths {
    private Maths() {}

    public static int add(int a, int b) {
        return a + b;
    }
}
```

Changing `return a + b` to `return Math.addExact(a, b)` keeps the method signature unchanged, so the consumer compile classpath ABI may remain effectively unchanged. Changing a public method signature or public class/interface forces downstream projects to recompile.

**Do not claim every method-body change is always skipped:** annotation processors, compiler options, constant inlining, inline/reified language semantics, ABI snapshots, and the dependency graph all affect outcomes. Inspect real task outcomes.

### 19.2. Java incremental compilation

When `compileJava` must run, Gradle can recompile only the affected classes rather than the entire source set. This is **incremental work inside a task**, distinct from `compileJava UP-TO-DATE` (where the task action does not run at all).

### 19.3. Test selection

When you need to run a single test class:

```bash
./gradlew test --tests "example.CalculatorTest" --console=plain
```

Runs only that class when the project actually contains `example.CalculatorTest` and a configured test framework. This is a CLI selection example, **not a runnable command for the avoidance-lab baseline** (which has no test sources or test engine).

Do not use `-x test` in release CI builds if quality gates require tests. Local development loops can call `test`/`compileJava`/`check` selectively as needed, while CI enforces full verification prior to merge/release.

## 20. Measure Task Configuration, Not Just Total Build Time

To prove an optimization works, separate:

1. **Configuration time**: script evaluation, plugin application, task realization.
2. **Task graph size**: which tasks are selected and their dependencies.
3. **Execution time**: how long task actions take.
4. **Cache/up-to-date outcomes**: how many tasks did not have to run.
5. **Dependency resolution time/network**: whether unnecessary I/O occurred.
6. **End-to-end time**: actual developer wait time, including JVM/Daemon/warm-up.

In the demo, the two log lines:

```text
CONFIGURE generateMessage
EXECUTE generateMessage
```

are **observational instrumentation**, not a precise profiler. In large projects, use profiles/Build Scans permitted by policy; Gradle docs explain how to inspect task realization/configuration counts, task execution, dependency downloads, and build performance.

### 20.1. Reasonable before/after measurement procedure

- Pin the Gradle Wrapper and Java toolchain.
- Pick a consistent command, e.g., `./gradlew help --no-configuration-cache` to measure configuration overhead.
- Pick a real task, e.g., `./gradlew :api:compileJava`, to measure developer workflows.
- Warm up the Daemon; run multiple iterations and record median/p95 as needed.
- Never mix two runs with completely different Gradle cache/network states.
- Record machine, OS, core count, disk, memory, and daemon settings when comparing environments.
- Count **realized/configured** tasks, not just registered tasks.
- Read task outcomes / Build Scan to distinguish execution from cached work.
- Change **one thing**: `create` → `register`, `all` → `configureEach`, eager resolution → `Provider`.
- Run tests and verify outputs after optimizing to confirm correctness.
- If no measurable improvement appears, re-examine your hypothesis and bottlenecks; do not keep pointless complexity.

**Do not** compare `./gradlew clean build --no-daemon` against `./gradlew help` and call the difference the benefit of task avoidance. Those two commands perform completely different work.

### 20.2. Using Gradle logging purposefully

```bash
./gradlew help --no-configuration-cache --console=plain
./gradlew generateMessage --no-configuration-cache --info --console=plain
./gradlew messageZip --no-configuration-cache --dry-run --console=plain
```

- `--info` gives details on why a task is not up to date and dependency resolution steps.
- `--dry-run` shows only the **planned task graph** without running actions; it still configures tasks needed to build the graph.
- `--console=plain` produces clean output for CI logs.
- `--scan` should only be used when build scan uploads are allowed by company policy; scans may include environment and build metadata.
- Profiles/scans should be compared for **the same task request and the same toolchain/environment**.

## 21. When `register` Alone Doesn't Improve Performance

Suppose a project uses `tasks.register` everywhere, yet `./gradlew help` is still slow. Check in order:

1. Are `tasks.all { ... }` / `tasks.withType<T> { ... }` realizing registered tasks?
2. Are there calls to `tasks.getByName(...)`, `TaskProvider.get()`, or full task iteration during configuration?
3. Is a plugin's `apply()` reading huge files, hitting the network, or spawning processes?
4. Is dependency resolution happening via `configuration.files`/`asPath` when the consuming task isn't running?
5. Is root `subprojects`/`allprojects` configuring the entire multi-project tree?
6. Is some tool generating thousands of tasks even though workflows only use a few?
7. Is an overly broad `dependsOn` pulling tests/docs/publishing into compilation tasks?
8. Are `afterEvaluate`/task callbacks causing side effects or eager transitive realization?
9. Are mandatory plugins incompatible with the configuration cache?
10. Is the bottleneck actually in Java compilation/test execution rather than configuration?
11. Is the Gradle Daemon disabled or downloading dependencies on every invocation?
12. Are dynamic/changing versions forcing metadata refreshes and cache invalidation?

**Do not fix everything at once.** Pick one bottleneck backed by evidence and apply a targeted refactor.

### 21.1. Eager task callbacks causing a cascade

Suppose:

```kotlin
val a = tasks.register("taskA")
val b = tasks.register("taskB")

tasks.all {
    dependsOn(a, b)
}
```

This pattern is flawed by design because it attaches broad dependencies everywhere and uses an eager collection callback. An unrelated task ends up pulling `taskA`/`taskB` or even creating cycles depending on the graph. Do not “fix” it by replacing `all` with `configureEach` while still attaching dependencies to every task: lazy configuration may reduce configuration cost, yet **the task graph remains wrong**.

**Separate two questions:** does the task need configuration, and does it actually depend on the work of those other tasks? Only add `dependsOn` when a real business/build dependency exists.

## 22. Task Lifecycles, `check`, and `assemble`: Choosing the Right Scope

Typical lifecycle tasks:

- `classes`: compiles/processes main sources/resources per the Java plugin.
- `jar`: packages the Java artifact.
- `assemble`: builds all required artifacts.
- `test`: runs unit tests.
- `check`: verification lifecycle, including tests and plugin checks.
- `build`: `assemble` + `check`.
- `publish`: publishes artifacts per publishing config; not usually needed during local iteration.

**A common mistake:** attaching an expensive static analysis task to `compileJava.dependsOn(...)` just to “ensure it runs”. Every compile then pays for static analysis, even though analysis output is not an input to Java compilation.

If analysis is a **quality gate**, attach it to `check`, letting developers run `compileJava` on its own. CI runs `check` or `build` according to policy.

If a code generator's output **truly is an input to the compiler**, wire the generator into the compile task using a `Provider`/generated source directory—do not drop the generator just to compile faster. **Correctness beats speed.**

### 22.1. `mustRunAfter` is not `dependsOn`

```kotlin
tasks.named("test") {
    mustRunAfter("compileJava")
}
```

An ordering rule like this does not pull `compileJava` into the graph; it only enforces order if both tasks are already present. In the Java plugin, `test` has its own producer dependencies; never replace a producer dependency with `mustRunAfter` to shrink the task count. When outputs are needed, use `dependsOn` or a proper input/output `Provider` relationship.

### 22.2. `finalizedBy` can also increase work

`finalizedBy(cleanupTask)` is useful for resource cleanup, but a finalizer is a strong relationship that adds the finalizer task to the graph whenever the primary task is selected. Do not attach an expensive reporting aggregation task as a finalizer on every compile task. Place cleanup/reporting tasks where semantics truly call for them.

## 23. CI and Shared Convention Plugins

In a monorepo, modules should ideally apply targeted **convention plugins**, for example:

```kotlin
// api/build.gradle.kts — example when an organization has built custom plugins.
plugins {
    id("company.java-library")
}
```

The `company.java-library` plugin can:

- Apply the Java Library plugin to appropriate modules.
- Set the Java toolchain convention.
- Configure `Test` and `JavaCompile` lazily with `configureEach`.
- Register optional reporting tasks using `TaskProvider`.
- Wire `check` and `assemble` tasks properly.
- Use a managed extension so modules declare needs rather than mutating task internals.
- Define cacheable task types with complete inputs/outputs.
- Avoid external service/network calls during plugin application.

**Compatibility:** `company.java-library` is a hypothetical organization plugin, not built into Gradle core. It must live in an included build, `buildSrc`, or a published plugin artifact.

A sound CI workflow:

```text
Pull request
   |
   +--- Gradle Wrapper / JDK setup
   |
   +--- Quick compile/test workflow
   |      (accurately scoped task graph)
   |
   +--- Full check / static analysis job
   |      (no skipped quality gates)
   |
   +--- Build cache + configuration cache where compatible
   |
   +--- Merge gate pass
   |
   +--- Release job: package / publish when authorized
```

Separate **fast feedback** from **release verification** by job/task scope, rather than letting `onlyIf` on quality-critical tasks be toggled arbitrarily. If CI requires security scans, adding `-x securityScan` in a script to save time violates policy.

## 24. Common Issues and Fixes

| Symptom | Possible cause | Diagnosis / fix |
| --- | --- | --- |
| `help` prints hundreds of `CONFIGURE ...` lines | `tasks.create`, `all { }`, `getByName` | Switch to `register`, `named`, `configureEach` |
| Already using `register` yet all tasks configure | Another plugin eagerly iterates/queries tasks | Audit `all`, `withType(...) { }`, `TaskProvider.get` |
| `:api:compileJava` pulls docs/ZIP | Overly broad/wrong `dependsOn` | Wire only actual inputs/producers; move reporting to `check` |
| `messageZip` fails to find source file | Hardcoded output path, missing producer dependency | Use `generated.flatMap { it.outputText }` |
| Generator task runs during `help` | File read/HTTP in root script or plugin `apply` | Move I/O into declared task action |
| `register` block logs nothing on `help` | Task was not realized | Expected configuration avoidance behavior |
| `register` block logs on task invocation | Task was realized because it is in the graph | Expected behavior |
| `generateMessage` action skips on 2nd run | `UP-TO-DATE` | Verify output file remains valid |
| `messageZip` runs after editing input | Generated output/archive bytes changed | Expected invalidation, not a failure |
| `generateMessage` runs every time | Missing inputs/outputs or external process alters file | Inspect `--info` and output fingerprints |
| `generateMessage FROM-CACHE` | Cache hit with cacheable task/output | Distinct from `UP-TO-DATE` |
| `onlyIf=false` still configures build | Predicate skips execution, not configuration | Do not use it in place of registration avoidance |
| `onlyIf=false` yet dependencies ran | Dependencies ran in graph before task predicate | Avoid pulling unnecessary dependencies into graph |
| `task.enabled=false` breaks consumer | Disabled a required producer | Do not disable producers needed downstream |
| `compileJava NO-SOURCE` | No Java files in the source set | Normal when module has no Java sources |
| `build` slow even with unchanged `test` | Test task action/inputs, test forks, or overhead | Inspect task outcomes and profile; check test policy |
| `runtimeClasspath.files` slows `help` | Configuration-phase dependency resolution | Keep configuration/`FileCollection` lazy; resolve in task |
| Premature `Provider.get()` | Forces value resolution/realization | Use `Provider` mapping and task properties |
| `afterEvaluate` mutates too late | Wrong lifecycle deferral | Use `pluginManager.withPlugin`, task providers |
| `subprojects` configures too many modules | Cross-project configuration/coupling | Convention plugins and module-local configuration |
| Configuration cache never reuses | Build scripts/env/config inputs change or incompatible plugin | Read Gradle problems report, fix hidden config inputs |
| Config cache reused yet task executes | Task inputs/outputs changed | Separate mechanisms, no contradiction |
| `--dry-run` shows few tasks yet still slow | Configuration logic/I/O still runs; dry-run skips execution | Inspect profile and configuration time |
| `--parallel` gives no speedup | CPU/I/O bottleneck, sequential dependency graph | Profile critical path, task parallel safety |
| Fast build skips tests | Using `-x test` or bypassing quality gates | Restore correctness and proper workflows |
| Cache hit from another machine gives wrong output | Hidden inputs, nondeterministic custom task | Fix `@Input`/`@Output`, disable caching until fixed |
| CI slower than local | Different daemon/cold cache/network/JDK | Compare identical environment, warm/cold states, workers |
| `jar` task still configures when running `jar` | Task was requested | Configuration avoidance does not skip needed tasks |
| Duplicate task registration error | Registered same name twice | Use `named` to configure an existing task |
| `messageZip` missing after `build` | Custom Zip not wired to lifecycle | Invoke directly or wire to `assemble` if release needs it |

## 25. Short Testing Playbook for a Real Build

Do not optimize just because “Gradle seems to have lots of tasks”. Proceed step by step:

**Step 1 — capture baseline:**

```bash
./gradlew --version
./gradlew help --no-configuration-cache --console=plain
./gradlew compileJava --no-configuration-cache --console=plain
```

Record Gradle/JDK versions, timings, and task outcomes. If policy permits Build Scans, note configuration time and task realization counts.

**Step 2 — locate eager APIs:**

Search build scripts and convention plugins for `tasks.create`, `tasks.all`, `getByName`, `TaskProvider.get`, `withType<T> { ... }`, and eager file-collection calls. A match is not automatically a bug; evaluate whether it actually forces realization/I/O in the slow workflow.

**Step 3 — make a small edit:**

```kotlin
// Before:
tasks.create("report") { /* config */ }

// After:
tasks.register("report") { /* config */ }
```

Verify no other line immediately calls `get()` on the task instance.

**Step 4 — test output correctness:**

Run the `report` task directly and verify its output/result. If it is a producer, confirm consumers still have proper implicit/explicit dependencies.

**Step 5 — compare results:**

Re-run `help` with configuration cache off and check whether `report`'s configuration action still runs. Then run `report` once and twice, verifying `UP-TO-DATE` and output contents.

**Step 6 — verify a controlled input change:**

Modify one input file/property, re-run, and confirm the output updates properly. Never optimize in a way that prevents tasks from running when inputs change.

**Step 7 — validate on CI:**

Run full tests, integration checks, and release packaging per policy. If local `help` got faster while release builds lost artifacts, the change is invalid.

**Step 8 — move to the next bottleneck:**

Only after establishing a solid baseline should you test configuration cache, dependency resolution, cross-project configuration, remote caches, Java compile avoidance, and test selection. Every optimization deserves an independent measurement.

## 26. Practice Exercises

### Exercise 1 — Separate config and execution logs

Run `help`, `generateMessage`, and `messageZip` with `--no-configuration-cache`. Record which tasks print `CONFIGURE`, which print `EXECUTE`, and why.

**Expected result:** `help` needs no custom tasks; `generateMessage` realizes/executes the producer; `messageZip` needs the producer's output but does not need `runApp`.

### Exercise 2 — Create an eager task and refactor it

Create `legacyReport` with `tasks.create`; verify `help` prints `CONFIGURE legacyReport`. Switch it to `tasks.register` and re-run `help`. Do not keep two definitions with the same name.

### Exercise 3 — Break avoidance with `all { }`

Temporarily add `tasks.all { logger.lifecycle("EAGER " + name) }`, run `help`, and observe the logs. Replace it with `tasks.configureEach { ... }`. Only do this in a sandbox, since logging all tasks inflates output and skews performance measurements.

### Exercise 4 — Misusing `get()`

Temporarily add `generated.get()` after `tasks.register` in the root script. Run `help` and observe that the generator realizes unnecessarily. Remove that line and keep the `TaskProvider`.

### Exercise 5 — Contrast `onlyIf` with configuration avoidance

Add the `diagnostics` snippet from section 13. Run without `runDiagnostics` and observe `SKIPPED`. Explain why the task still enters the graph and may be configured.

### Exercise 6 — Up-to-date and input changes

Run `generateMessage` twice with `--no-build-cache`; the second run is `UP-TO-DATE`. Edit `data/message.txt` to `hello java`; re-run and confirm `MESSAGE:HELLO JAVA`. Do not run `clean` between the two runs.

### Exercise 7 — Java task isolation

Run `runApp` and verify `JAVA_17_OK`. Observe that `EXECUTE generateMessage` does not run. Then run `messageZip` and check the generated ZIP. The lesson is choosing proper task scope rather than adding unnecessary dependencies.

### Exercise 8 — Scale to multi-project

Add `:api` and `:service`, and create a shared convention plugin instead of root `subprojects { tasks.all { ... } }`. Verify `:api:compileJava` does not realize unrelated `:service:test` when there is no real cross-project dependency.

### Exercise 9 — Before/after with configuration cache

After verifying lazy task behavior with `--no-configuration-cache`, run twice with `--configuration-cache`. Record cache reuse vs. configuration actions. If Gradle reports problems, fix them or qualify your claims; never treat a cache hit as a substitute for correctness tests.

### Exercise 10 — Spot dependency resolution cost

In a sandbox, add an anti-pattern reading `configurations.runtimeClasspath.files` at top level, and observe `help` slowing down or resolving dependencies. Refactor to a custom task declaring `ConfigurableFileCollection` so resolution happens only when the task is requested. Do not force real remote downloads if working in offline CI.

## 27. Self-Check Questions

1. **How does `tasks.register` differ from `tasks.create`?** `register` keeps the task lazy; `create` eagerly creates/configures it.
2. **Is `TaskProvider` already a task instance?** No. It is a handle to a registered task.
3. **What is the effect of calling `TaskProvider.get()` during configuration?** It can force realization, breaking avoidance.
4. **How does `tasks.named` differ from `getByName`?** `named` returns a lazy provider; `getByName` eagerly fetches the instance.
5. **How does `withType<T>().configureEach` differ from `withType<T>().all`?** `configureEach` defers the action until a task is realized; `all` has eager semantics.
6. **Can a task be configured even if it never executes?** Yes, when it is in the graph and ends up up-to-date or skipped.
7. **Does `onlyIf=false` remove a task from the graph?** No; it skips the action right before execution.
8. **Does `mustRunAfter` pull the other task into the graph?** No, it only controls ordering if both tasks are selected.
9. **Does `dependsOn` pull a task dependency into the graph?** Yes, when the dependent task is requested.
10. **Why use another task's output Provider?** It preserves lazy evaluation and an implicit producer dependency.
11. **What do `@InputFile`/`@OutputFile` enable?** They let Gradle track state, skip redundant actions, and ensure correctness.
12. **Is `UP-TO-DATE` the same as `FROM-CACHE`?** No; one uses existing workspace state, the other restores outputs from the cache.
13. **Does `configuration cache reused` prove tasks are `UP-TO-DATE`?** No; they are separate mechanisms.
14. **What does `NO-SOURCE` mean?** The task has no source files to process per the task's rules.
15. **What is wrong with reading `runtimeClasspath.files` during configuration?** It forces dependency resolution/I/O even when not needed.
16. **Is making HTTP calls in plugin `apply()` good for `help`?** No; that cost is paid on every invocation.
17. **Is adding `-x test` to release CI a valid optimization?** Not if CI requires tests.
18. **Should `runApp` depend on `messageZip`?** Not in the demo, because running the Java app does not need the ZIP.
19. **Does a Java method-body change always force downstream modules to recompile?** No; Gradle can apply compile avoidance when the ABI is unchanged.
20. **Why measure realized tasks rather than only registered tasks?** Registration is cheap; real cost comes from creation/configuration.
21. **Can `--dry-run` measure execution speed?** No; it does not run task actions.
22. **Is root `subprojects { ... }` always wrong?** Not every snippet is broken, but cross-project coupling and eager config hinder optimization; convention plugins are generally cleaner.
23. **If `help` doesn't print `CONFIGURE generateMessage`, does that prove the whole build is fast?** No, it only proves that task wasn't realized in that invocation.
24. **When does a task belong in `check` instead of `compileJava`?** When it is a quality/verification gate rather than a compile input.
25. **What defines a proper optimization?** Reducing actual work without compromising correctness or task/output contracts.

## 28. Pre-Sign-Off Build Performance Checklist

- [ ] Measured baseline with consistent Gradle/JDK versions and commands.
- [ ] Disabled `--configuration-cache` when isolating task configuration avoidance.
- [ ] Switched new task creation to `tasks.register`/`register<T>`.
- [ ] Configured existing tasks using `tasks.named`.
- [ ] Used `withType<T>().configureEach` instead of eager collection callbacks.
- [ ] Avoided calling `TaskProvider.get()` during configuration when unnecessary.
- [ ] Used `Provider`/`Property` to wire values and task outputs lazily.
- [ ] Consumed producer output files via Providers instead of hardcoded paths.
- [ ] Avoided resolving Gradle configurations at top level when tasks don't need them.
- [ ] Kept file scans, HTTP calls, and process spawning out of plugin `apply()`.
- [ ] Kept task actions in execution phase without hiding side effects in provider maps.
- [ ] Verified custom task inputs/outputs are complete so `UP-TO-DATE` works properly.
- [ ] Selected appropriate CLI tasks for each workflow instead of running `build` for everything.
- [ ] Avoided overly broad `dependsOn` pulling docs/tests/publishing into compilation.
- [ ] Did not use `onlyIf`/`enabled=false` to mask a broken dependency graph.
- [ ] Preserved all mandatory quality gates rather than trading them for pretty timings.
- [ ] Considered convention plugins instead of cross-project mutation in multi-project builds.
- [ ] Enabled configuration-on-demand only after verifying correctness and compatibility.
- [ ] Tested configuration cache separately with compatible plugins/tasks.
- [ ] Distinguished `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and executed outcomes.
- [ ] Tested controlled input changes and confirmed outputs update properly.
- [ ] Verified build artifacts, ABI, and test correctness after refactoring.
- [ ] Recorded performance gains on identical workloads/hosts rather than relying on intuition.
- [ ] Kept full verification/signing/publishing policies intact for CI release/deploy.
- [ ] Provided task graph and performance evidence so reviewers understand the change.

## 29. Key Takeaways

- **`tasks.register` and `TaskProvider` avoid creating/configuring unneeded tasks**, unlike `tasks.create` and `getByName`.
- **`tasks.named` and `configureEach` keep configuration lazy**, while `all { }` and eager iterations defeat avoidance.
- **`TaskProvider.get()` is not how you wire tasks**: pass providers directly into `dependsOn`/file inputs.
- **Configuration avoidance does not guarantee a task action is skipped**; a selected task may execute, report `UP-TO-DATE`, or restore `FROM-CACHE`.
- **`onlyIf` and `enabled=false` skip execution**, not task registration/configuration or upstream dependency work.
- **`Provider`/`Property` defer input values**, while `@Input`/`@Output` let Gradle skip redundant executions.
- **Keep expensive I/O out of the configuration phase** — especially dependency resolution, filesystem scans, HTTP calls, and process execution.
- **Do not add dependencies to the task graph without a true relationship**, and do not optimize by skipping mandatory tests.
- **Configuration cache, build cache, compile avoidance, and parallelism** target different bottlenecks; measure and verify each independently.
- **Correctness first, speed second**: every optimization must preserve output correctness, Gradle task contracts, and CI quality gates.

## Official Documentation

- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): registration, realization, `TaskProvider`, `named`, `configureEach`, lazy/eager APIs, migration pitfalls.
- [Gradle — Configuring Tasks Lazily](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Provider`, `Property`, `convention`, `map`/`flatMap`, task output wiring.
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): avoiding heavy work in the configuration phase, configuration cache.
- [Gradle — Improving Performance](https://docs.gradle.org/current/userguide/performance.html): profiling, caching, build scans, dependency resolution, compilation optimizations, Java projects.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): avoiding eager Gradle file-collection/dependency queries, accurate task inputs/outputs.
- [Gradle — Writing Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): task registration, task work, and lifecycle task distinctions.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, ordering rules, `finalizedBy`, `onlyIf`, disabled tasks, exclusions.
- [Gradle — Incremental Builds and Build Caching](https://docs.gradle.org/current/userguide/gradle_optimizations.html): `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED` outcomes.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration-model reuse, lifecycle, serialization, and task compatibility.
- [Gradle — Configuration-on-Demand](https://docs.gradle.org/current/userguide/configuration_on_demand.html): incubating multi-project selective configuration.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): convention plugins instead of cross-project configuration.
- [Gradle — CLI Performance Options](https://docs.gradle.org/current/userguide/command_line_interface.html): `--build-cache`, `--no-build-cache`, `--configuration-cache`, `--configure-on-demand`, `--dry-run`, `--info`.
