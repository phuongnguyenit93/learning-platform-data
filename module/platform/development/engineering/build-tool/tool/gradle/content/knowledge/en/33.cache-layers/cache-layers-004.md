# Enabling Configuration Cache and Reading Incompatibility Reports in Gradle

## 1. Goal and context

This is a Knowledge lesson in the **Cache layers** group under **Build Tool Gradle**. When a project has many modules, Gradle spends time not only compiling Java, running tests, or packaging JARs, but also configuring projects, plugins, tasks, dependencies, and the task graph. If build scripts and configuration inputs have not changed, repeating the entire configuration phase can be redundant work.

**Configuration Cache** lets Gradle store **the configuration result for a set of task requests** along with the configuration-phase inputs. On subsequent runs, if the entry is still valid, Gradle **restores the configured task graph** and executes the needed tasks instead of re-evaluating build scripts as before. This mechanism differs from **Build Cache** (which stores task outputs) and **up-to-date checks** (which check whether valid outputs already exist).

This lesson addresses two essential skills: **enabling Configuration Cache properly** and **reading the HTML problems report to fix incompatibilities**, rather than merely adding a flag and ignoring warnings.

After this lesson, you will know how to:

- Enable/disable the cache per invocation and enable it by default with `gradle.properties`.
- Observe `Configuration cache entry stored` on the first run and `Configuration cache entry reused` on the next run.
- Distinguish cache reuse from `UP-TO-DATE`, `FROM-CACHE`, and `NO-SOURCE`.
- Locate `.gradle/configuration-cache` and the `configuration-cache-report.html` report.
- Read the report via **Grouped by message**, **Grouped by task**, and **Inputs**.
- Understand why `Task.project`/`Project`/`Gradle`/`Settings` cannot be used arbitrarily inside task actions.
- Fix custom tasks using `Property<T>`, `RegularFileProperty`, Providers, lazy wiring, and typed task actions.
- Distinguish configuration inputs from task inputs; handle invalidation caused by Gradle properties, environment variables, and external processes.
- Understand `--configuration-cache-problems=warn`, `problems=fail`, and `notCompatibleWithConfigurationCache`.
- Adopt Configuration Cache step by step for Gradle Kotlin DSL + Java 17, internal plugins, multi-module builds, and CI.
- Audit risks around serialization, secrets, cache encryption, and third-party plugin bugs.

**Note:** A build showing `BUILD SUCCESSFUL` with Configuration Cache disabled does not mean it is compatible when the cache is enabled. Enabling the cache can expose pre-existing design flaws in build logic.

## 2. Distinguishing the cache layers

| Layer / mechanism | State or storage location | Effect |
| --- | --- | --- |
| Up-to-date checks | Local task execution history and output snapshots | Skips task action if inputs/outputs remain valid |
| Build Cache | Local/remote cached task outputs | Restores outputs matching the cache key |
| **Configuration Cache** | `.gradle/configuration-cache` | Reuses the configured task graph and task state |
| Dependency Cache | Gradle user home module cache | Reuses downloaded JAR/POM/dependency metadata |
| Gradle Daemon / JIT | JVM process and warm-up | Reduces startup time and optimizes JVM execution |

Commonly confused statuses:

- `UP-TO-DATE`: task did not run its action because input/output state is valid.
- `FROM-CACHE`: task outputs were retrieved from the Build Cache.
- `Configuration cache entry reused`: Gradle restored the configuration/task graph from cache.
- `NO-SOURCE`: source-processing task has no matching sources.
- `SKIPPED`: task was skipped due to a condition or dedicated skip rule.

**Do not infer:** Configuration Cache reused **does not** mean the `compileJava` task must be `UP-TO-DATE`. If Java source changes, the task runs normally on top of the restored task graph.

## 3. Where does Configuration Cache sit in the build lifecycle?

Gradle has these phases:

~~~text
Initialization
   - read Settings, module structure, and included builds
          |
          v
Configuration
   - apply plugins
   - evaluate build scripts
   - create/configure the task graph for the request
          |
          v
Execution
   - check task inputs/outputs
   - run tasks, using up-to-date / build cache as appropriate
~~~

When Configuration Cache is enabled:

~~~text
Run 1: No valid entry
  -> normal configuration
  -> serialize configured graph/state
  -> store entry and fingerprint configuration inputs
  -> run tasks

Run 2: Valid entry
  -> check configuration inputs
  -> deserialize configured graph/state
  -> run needed tasks, skipping most configuration work
~~~

Two main kinds of data:

1. **Cache entry**: the set of scheduled tasks and sufficient state to execute them, including reachable fields/Providers/file collections/build-service references.
2. **Configuration input fingerprint**: build scripts, Settings, applied plugin code, Gradle/system/environment properties, or files affecting configuration results via tracked APIs.

Task fields can still be serialized even when a property carries `@Internal`. The `@Internal` annotation of the task input/output model is **not** a directive meaning "do not serialize this field into Configuration Cache."

## 4. Enabling cache for a single command

At a project root with a trusted Gradle Wrapper:

Linux/macOS:

~~~bash
./gradlew help --configuration-cache --console=plain
./gradlew help --configuration-cache --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat help --configuration-cache --console=plain
.\gradlew.bat help --configuration-cache --console=plain
~~~

On the first run when no entry exists and code is compatible, you may see:

~~~text
Calculating task graph as no cached configuration is available for tasks: help
...
Configuration cache entry stored.
~~~

On the next run with the same task request, Gradle version, and configuration inputs:

~~~text
Reusing configuration cache.
...
Configuration cache entry reused.
~~~

These snippets are **representative messages**, not guaranteed verbatim console transcripts across every Gradle version. If incompatibilities exist, the build fails by default and the entry may be discarded.

### 4.1. Why start with help?

`help` has a small task graph. It helps catch basic plugin/build-script configuration errors before running heavy tasks. However, **`help` passing is not enough**: real tasks such as `test`, `check`, `assemble`, or `publish` may bring incompatible custom task types into the graph.

### 4.2. Enabling cache for a real task

~~~bash
./gradlew :library:test --configuration-cache --console=plain
./gradlew :library:test --configuration-cache --console=plain
~~~

Replace `:library` with a real module. Run the exact same request twice to verify **store** and then **reuse**; do not change flags, environment, or build scripts between the two runs.

### 4.3. Temporarily disabling cache

~~~bash
./gradlew :library:test --no-configuration-cache --console=plain
~~~

This command is useful for comparison or isolating errors, not as a fix for incompatible build logic.

## 5. Enabling by default with gradle.properties

In **root `gradle.properties`**:

~~~properties
org.gradle.configuration-cache=true
org.gradle.configuration-cache.problems=fail
~~~

Then:

~~~bash
./gradlew :library:test --console=plain
~~~

can use Configuration Cache without passing `--configuration-cache` on every command. `problems=fail` is the current Gradle default; writing it explicitly keeps teams from confusing it with older guides that left `warn` enabled permanently.

**Recommended rollout path:** Test the flag on a few workflows first, fix all incompatibilities, verify reuse and task results, and only then commit `org.gradle.configuration-cache=true` for the whole team.

### 5.1. CLI flag and project property do not mean Build Cache

~~~properties
org.gradle.configuration-cache=true
org.gradle.caching=true
~~~

These are **two different properties**. The first enables configuration caching; the second enables Build Cache. They can be enabled independently. Do not add `org.gradle.caching=true` expecting it to make Configuration Cache work.

### 5.2. When should you not enable it repo-wide immediately?

If a repository has legacy build logic with many incompatible tasks, enabling it for the entire team will hit developers with confusing failures. Adopt it per task graph/module with clear issue owners first, then turn on the default together with CI regression tests.

## 6. Lab: Gradle Kotlin DSL + Java 17, no external dependencies

This lab creates a task that writes a UTF-8 file, then uses Java 17 to read the exact output. It shows that **configuration cache reuse** and **task up-to-date** are two distinct events.

Structure:

~~~text
configuration-cache-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/demo/GreetingPrinter.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

Requires a valid Gradle Wrapper and JDK 17. If starting from an empty folder, initialize the Wrapper through a trusted workflow; never use a Wrapper JAR of unknown origin. The lab does not need to download JUnit or Commons Lang.

### 6.1. settings.gradle.kts

~~~kotlin
rootProject.name = "configuration-cache-demo"
~~~

### 6.2. Complete build.gradle.kts

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    base
}

abstract class GenerateGreeting : DefaultTask() {

    @get:Input
    abstract val person: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val message = "Xin chào, ${person.get()}!\n"

        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(message, Charsets.UTF_8)

        logger.lifecycle("Generated: ${file.name}")
    }
}

tasks.register<GenerateGreeting>("generateGreeting") {
    group = "demo"
    description = "Generates greeting from Gradle property person."

    person.set(
        providers.gradleProperty("person")
            .orElse("Lan")
    )

    outputFile.set(
        layout.buildDirectory.file("generated/greeting.txt")
    )
}
~~~

The code uses valid Gradle Kotlin DSL and a custom task type with managed properties. The task action:

- Reads configured `person` and `outputFile`.
- Does not call `project`, `gradle`, or `settings` at execution time.
- Does not hold `Project` or `Gradle` in task fields.
- Produces no side effects at configuration time.
- Writes a declared output file deterministically from `person`.
- Uses `tasks.register` for lazy task registration.
- Does not read randomness/time/environment directly inside the task action.

`@get:Input` and `@get:OutputFile` primarily serve the task up-to-date/snapshot model, while using managed properties and avoiding live models inside the action also benefits Configuration Cache.

`plugins { base }` provides the `clean` task and base conventions; it does not compile Java sources by itself. The focus of the lab is the custom Gradle task, while Java will be run via `javac/java` outside Gradle.

### 6.3. Standalone Java 17 source

**src/main/java/demo/GreetingPrinter.java**

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingPrinter {
    private GreetingPrinter() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Exactly one path to the greeting file is required"
            );
        }

        String result = Files.readString(
            Path.of(args[0]),
            StandardCharsets.UTF_8
        );

        System.out.print(result);
    }
}
~~~

The Java 17 program reads the exact UTF-8 text file produced by the task and prints it verbatim. `print`, not `println`, because the task already wrote an LF newline.

### 6.4. First Gradle run

~~~bash
./gradlew generateGreeting --configuration-cache --console=plain
~~~

Action line when the task executes:

~~~text
Generated: greeting.txt
~~~

File `build/generated/greeting.txt` contains:

~~~text
Xin chào, Lan!
~~~

If there are no issues, Gradle may report `Configuration cache entry stored.`.

### 6.5. Second run

~~~bash
./gradlew generateGreeting --configuration-cache --console=plain
~~~

If the entry is valid and task outputs are intact, statuses may look like:

~~~text
Reusing configuration cache.
> Task :generateGreeting UP-TO-DATE
Configuration cache entry reused.
~~~

This snippet illustrates **meaning** only, not a fixed guaranteed log order. `UP-TO-DATE` is the task snapshot status; `entry reused` is the configuration cache status. Because the task action does not re-run, `Generated: greeting.txt` will not appear on the second run when the task is up-to-date.

### 6.6. Using javac/java to verify

Linux/macOS:

~~~bash
mkdir -p out
javac -encoding UTF-8 --release 17 \
  -d out src/main/java/demo/GreetingPrinter.java
java -cp out demo.GreetingPrinter build/generated/greeting.txt
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 --release 17 -d out src\main\java\demo\GreetingPrinter.java
java -cp out demo.GreetingPrinter build\generated\greeting.txt
~~~

**Exact stdout:**

~~~text
Xin chào, Lan!
~~~

The Java program verifies output bytes/Unicode. To verify Configuration Cache, **you must read the Gradle logs**, not just look at Java stdout.

### 6.7. Changing a task input

~~~bash
./gradlew generateGreeting \
  -Pperson=Mai \
  --configuration-cache \
  --console=plain
~~~

The output file becomes:

~~~text
Xin chào, Mai!
~~~

`person` is a task `@Input`, so the output must update. Whether Configuration Cache reuses or invalidates when the value changes depends on Provider wiring/Gradle semantics; **do not infer it solely from the task re-executing**. In current Gradle, a lazy Provider wired into a task property allows changing the value without forcing reconfiguration of the entire task graph.

### 6.8. Testing clean

~~~bash
./gradlew clean generateGreeting --configuration-cache --console=plain
~~~

`clean` deletes generated outputs in the build directory, forcing `generateGreeting` to recreate them. Configuration Cache can reuse the task graph for the **`clean generateGreeting`** request if an entry for that exact task set already exists; that entry is distinct from a request for `generateGreeting` alone.

### 6.9. Testing --no-build-cache

~~~bash
./gradlew generateGreeting \
  --configuration-cache \
  --no-build-cache \
  --console=plain
~~~

Build Cache is disabled, yet Configuration Cache can still reuse and the task can still be `UP-TO-DATE`. This directly demonstrates that the two cache layers are independent.

## 7. Where is Configuration Cache stored?

Gradle stores project-local state at the root build:

~~~text
.gradle/configuration-cache/
~~~

Do not commit this directory to the repository; it can contain task state and configuration input fingerprints, including sensitive data if plugins/task state retained credentials.

Normally Gradle invalidates entries automatically when configuration inputs change; daily manual deletion is unnecessary.

### 7.1. Do not confuse with Build Cache and outputs

~~~text
.gradle/configuration-cache/          Configured task graph/state
build/generated/greeting.txt           Output of the custom task in the lab
GRADLE_USER_HOME/caches/...            Downloaded dependencies/cache state
build/reports/configuration-cache/...  HTML problems report when issues occur
~~~

`.gradle/configuration-cache` is not a place where users should write arbitrary output files. Task outputs should use `layout.buildDirectory`/declared output properties.

## 8. Intentional failure: `Task.project` in the execution phase

A legacy Gradle Kotlin DSL snippet:

~~~kotlin
tasks.register("badProjectAccess") {
    doLast {
        logger.lifecycle("Project: ${project.name}")
    }
}
~~~

This is **faulty code for practice**; do not leave it in the main lab when confirming a cache pass. `project` is accessed inside the task action at execution time. With Configuration Cache, Gradle forbids tasks from relying on the live `Project` model this way.

In a copy of the lab, add the task above to `build.gradle.kts` and run:

~~~bash
./gradlew badProjectAccess \
  --configuration-cache \
  --stacktrace \
  --console=plain
~~~

A message like this may appear:

~~~text
Invocation of 'Task.project' by task ':badProjectAccess'
at execution time is unsupported with the configuration cache.
~~~

**This is an illustrative message, not a verbatim console guarantee.** Gradle may report the problem at serialization or execution time depending on the version and action structure.

What to do: open the HTML report link printed by Gradle, inspect task `:badProjectAccess`, the corresponding message, and the stack trace. Do not try to fix it merely by putting `@Internal` on a `Project` reference.

## 9. Fixing the faulty task with a managed property

If the task needs `project.name`, capture the value during configuration and pass it via `Property<String>`:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintProjectName : DefaultTask() {
    @get:Input
    abstract val projectNameText: Property<String>

    @TaskAction
    fun printIt() {
        logger.lifecycle(
            "Project: ${projectNameText.get()}"
        )
    }
}

tasks.register<PrintProjectName>("printProjectName") {
    projectNameText.set(project.name)
}
~~~

This is **an extension snippet for `build.gradle.kts`** using the imports at the top of the file. You can add it to the lab in section 6, avoiding duplicate imports/classes and keeping `badProjectAccess` out of normal quality gates.

Run:

~~~bash
./gradlew printProjectName --configuration-cache --console=plain
~~~

Task log line:

~~~text
Project: configuration-cache-demo
~~~

Proper model:

- `project.name` is read **at configuration time**.
- The action reads only the managed `Property<String>`, never touching `Project`.
- The string input is explicitly declared.
- A console-logging task has no output file so it is **not up-to-date by default**, yet Configuration Cache **can still reuse the task graph**. That proves task output caching and configuration caching are independent.

### 9.1. A script local variable can be simpler

For a small `doLast` task, you can capture a local scalar inside the task configuration block:

~~~kotlin
tasks.register("printProjectNameSimple") {
    val stableProjectName = project.name

    doLast {
        logger.lifecycle(
            "Project: $stableProjectName"
        )
    }
}
~~~

It does not capture the live `Project` in the action, only a `String`. For complex logic, typed tasks and managed properties provide better validation and reuse.

### 9.2. Do not capture top-level Kotlin DSL script state

A subtler mistake:

~~~kotlin
val generatedFile = layout.buildDirectory.file("demo.txt")

tasks.register("badGeneratedTask") {
    outputs.file(generatedFile)
    doLast {
        generatedFile.get().asFile.writeText("Ready\n")
    }
}
~~~

In Kotlin DSL, a top-level `val` can become a property of the compiled script class; the closure inside `doLast` captures a non-serializable **script object**. The fix for an ad-hoc task is creating a local reference inside the task configuration block:

~~~kotlin
val generatedFile = layout.buildDirectory.file("demo.txt")

tasks.register("generateFileSafely") {
    val output = generatedFile
    outputs.file(output)

    doLast {
        val file = output.get().asFile
        file.parentFile.mkdirs()
        file.writeText("Ready\n", Charsets.UTF_8)
    }
}
~~~

This snippet illustrates avoiding script-object capture; a typed task with `RegularFileProperty` is even clearer and better suited when reusable.

## 10. Reading the `configuration-cache-report.html` report

When issues occur, Gradle usually prints a link:

~~~text
See the complete report at
file:///.../build/reports/configuration-cache/.../configuration-cache-report.html
~~~

The report path is usually under:

~~~text
build/reports/configuration-cache/<hash>/configuration-cache-report.html
~~~

Some Gradle releases add **extra hash/directory levels**. Therefore, **using the exact path printed in the console** is the most reliable approach; never hardcode directory depth/hashes and assume the file is missing.

### 10.1. Procedure for reading the report

1. Open the HTML link printed by Gradle on the machine that ran the build, or download the CI job artifact if run remotely.
2. Check the **total count of Configuration Cache problems** and whether the entry was `stored`, `reused`, or `discarded`.
3. Switch to **Grouped by message**: identical errors from multiple tasks/plugin classes are aggregated together.
4. Switch to **Grouped by task**: identify which task paths (`:app:bundle`, `:lib:test`, `:badProjectAccess`) are affected.
5. Expand the tree to see the **task type, field/property, nested object graph, and method** causing serialization or execution-time access issues.
6. Read the file path and line number/stack trace if included in the report.
7. Follow the link to **Configuration Cache requirements** for that problem.
8. Open the **Inputs** tab if present to see which configuration inputs were tracked.
9. Fix the root cause in plugin/build script source rather than manually editing serialized cache files.
10. Re-run the exact same task request and verify the entry is stored **with zero problems**.
11. Run a second time to verify cache reuse; test normal build/test results.

### 10.2. Grouped by message to find repeated errors

If 15 tasks all report `Task.project at execution time`, a shared convention plugin or base task class is usually the culprit. Fixing **one source** can eliminate many entries.

### 10.3. Grouped by task to find the owner

If only `:service:package` fails, drill into that task to inspect its source type, fields, and closures/actions. Avoid randomly editing `:core:compileJava` or the entire build.

### 10.4. The Inputs tab is not a list of task `@Input`s

Configuration inputs decide when the **task graph must be reconfigured**. Task `@Input`s decide when a **task action must re-run**. For example:

- Editing `settings.gradle.kts` can cause a configuration cache miss.
- Editing `src/main/java/Foo.java` can make `compileJava` execute while Configuration Cache reuses.
- Editing a file read by a custom script during the **configuration phase** can invalidate the entry.
- Changing a Provider task input read **at execution time** can re-run only the task without forcing build script re-evaluation.

Distinguishing these two input sets is the single most important skill when reviewing reports and task logs.

### 10.5. Do not confuse with the Problems API report

Gradle also has a general `build/reports/problems-report.html`. That report does not replace the **Configuration Cache HTML report**. When a problem involves cache serialization, prioritize the link with `configuration-cache-report.html`.

## 11. Console signals and how to interpret them

| Console line (illustrative) | Interpretation |
| --- | --- |
| `Calculating task graph as no cached configuration is available...` | No matching entry this time; configuration must run |
| `Configuration cache entry stored.` | Graph/state saved; does not prove reuse has happened yet |
| `Reusing configuration cache.` | Starting restoration of a valid entry |
| `Configuration cache entry reused.` | Graph/state was reused |
| `Configuration cache entry discarded with N problems.` | Entry was not kept due to compatibility issues |
| `cannot be reused because ... has changed` | A configuration input changed and the entry is no longer valid |
| `> Task :compileJava UP-TO-DATE` | Task action did not run; does not reflect Config Cache by itself |
| `> Task :compileJava FROM-CACHE` | Build Cache supplied the output; does not reflect Config Cache by itself |

Even if Gradle prints `BUILD SUCCESSFUL`, you must still inspect cache status to conclude whether the cache hit. A completely valid build may need to reconfigure because build scripts changed; a cache miss is not always a bug.

## 12. Common Configuration Cache problems

| Problem category | Faulty pattern | Fix |
| --- | --- | --- |
| Execution-time model access | `project.name`, `project.copy`, `project.file` inside `TaskAction` | Read data during configuration; pass into managed properties; use injected `FileSystemOperations` |
| Non-serializable fields | Task holds `Project`, `Gradle`, `Settings`, `Thread`, `ClassLoader` | Remove reference; use appropriate `Provider`/`BuildService` |
| Kotlin DSL script capture | `doLast` uses top-level script `val` directly | Capture local scalar/provider in task config or use a typed task |
| Task-to-task reference | Action grabs another task via `TaskProvider.get()` and reads state directly | Wire output `Provider` to input `Property` |
| External process in config | `ProcessBuilder`/`Runtime.exec` directly during configuration | `providers.exec`, `ValueSource`, or task execution |
| Configuration-time file writes | Top-level `writeText(...)` | Move to `TaskAction` and declare `@OutputFile` |
| Unstable config inputs | Time, PID, per-run env value used to construct graph | Stable properties/Providers; reduce configuration work |
| Unsupported listeners | Legacy build listener callbacks | Upgrade plugin; use supported `BuildService`/`BuildEventsListenerRegistry` |
| Plugin version incompatibility | Plugin touches `Project` at execution | Update plugin or fix source + TestKit |
| Secrets captured in state | Reading token eagerly, storing in field | Credentials API, lazy Provider, protect cache keys/storage |

Do not assume adding `@Input`/`@OutputFile` fixes everything: those annotations model **task snapshots**, whereas Configuration Cache imposes separate **serialization and execution-time isolation** constraints.

## 13. System properties and environment variables: the current right way

Directly reading environment/system properties during the **configuration phase** using Java/Groovy/Kotlin APIs is generally **tracked as a configuration input** by current Gradle via instrumentation. For example:

~~~kotlin
val region = System.getenv("DEPLOY_REGION") ?: "dev"
~~~

is an **eager** read: changing `DEPLOY_REGION` can invalidate the Configuration Cache entry and re-run configuration scripts. You should not call this "always untracked," since current Gradle supports tracking direct env reads.

A better approach when the value only serves task execution is a lazy Provider:

~~~kotlin
val regionProvider = providers.environmentVariable("DEPLOY_REGION")
    .orElse("dev")

val modeProvider = providers.systemProperty("demo.mode")
    .orElse("normal")
~~~

Then wire the Provider to a typed task's `Property<String>`:

~~~kotlin
tasks.register<RegionTask>("processRegion") {
    region.set(regionProvider)
    mode.set(modeProvider)
}
~~~

**This is an illustrative snippet**; `RegionTask`, `region`, and `mode` must be declared in a custom task type. The Provider value is read when needed; if it only serves as a task input, changing the value can re-run the task without forcing reconfiguration of the entire graph.

### 13.1. Provider API and phase matter

- Calling `.get()` at the top level can turn the value into a **configuration input**.
- Keeping the Provider lazy and wiring it to a task property can make it a **task input**.
- The task action reads from the managed property instead of querying `System.getenv`, avoiding outputs depending on undeclared inputs.
- For credentials/secrets, avoid resolving eagerly and logging the values.

Never expect a cache hit with wrong task output to count as a success: first priority is always **build correctness**.

### 13.2. File contents work similarly

Instead of:

~~~kotlin
val template = file("template.txt").readText()
~~~

during the configuration phase, you can use:

~~~kotlin
val templateText = providers.fileContents(
    layout.projectDirectory.file("template.txt")
).asText
~~~

and wire it into a task property. Direct file reads in the configuration phase can be instrumented and tracked by Gradle, yet they will invalidate **the entire configuration** when the file changes. Lazy Providers are useful when changing the file should only re-run the task.

## 14. External processes in the configuration phase

A classic anti-pattern:

~~~kotlin
val sha = ProcessBuilder(
    "git", "rev-parse", "--short", "HEAD"
).start().inputStream.bufferedReader().readText().trim()
~~~

If this runs in the configuration phase via unsupported APIs, Gradle may report a problem or fail to track the value properly across cache hits. Do not assume an external command's output is automatically a configuration input just because Gradle saw a string.

The proper way when needing a command-output Provider:

~~~kotlin
val gitSha = providers.exec {
    commandLine("git", "rev-parse", "--short", "HEAD")
}.standardOutput.asText.map { it.trim() }
~~~

This is a Provider snippet (it does not create a task by itself) requiring `git` on `PATH` and a Git repository. If the Provider is queried in the configuration phase, Gradle can run the external command on every run to check whether the input changed; if queried lazily inside a task property, tracking scope can differ.

In release use cases, you can pass an immutable CI SHA with:

~~~bash
./gradlew assemble -PgitSha=abc123
~~~

and use `providers.gradleProperty("gitSha")` to avoid overusing process calls in build scripts.

## 15. Do not write files at configuration time

It is wrong when a build script creates outputs directly:

~~~kotlin
val file = layout.buildDirectory.file("generated/status.txt")
    .get().asFile
file.parentFile.mkdirs()
file.writeText("READY\n")
~~~

On a Configuration Cache hit, the build script may **not run**, leaving the generated file un-updated even though the task graph is valid. File outputs must belong to a **task action**.

Typed task snippet with a declared output:

~~~kotlin
abstract class GenerateStatus : DefaultTask() {
    @get:OutputFile
    abstract val statusFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = statusFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText("READY\n", Charsets.UTF_8)
    }
}

tasks.register<GenerateStatus>("generateStatus") {
    statusFile.set(
        layout.buildDirectory.file("generated/status.txt")
    )
}
~~~

This is an extension snippet using imports from the lab, not a standalone complete Gradle file. With proper inputs/outputs, Gradle can also safely apply up-to-date checks.

## 16. `--configuration-cache-problems=warn` and risks

Default:

~~~text
--configuration-cache-problems=fail
~~~

Gradle reports incompatible state, fails the build, and discards the corresponding entry. For **temporary** investigation, you can run:

~~~bash
./gradlew help \
  --configuration-cache \
  --configuration-cache-problems=warn \
  --console=plain
~~~

Equivalent option in `gradle.properties`:

~~~properties
org.gradle.configuration-cache.problems=warn
~~~

**Do not keep `warn` long-term**. Per current Gradle documentation, warning mode can store cache entries even when problems occurred; upon reuse, serialized task state may be incomplete, causing wrong outputs or obscure failures. It also does not fix compilation/runtime failures.

If only one legacy task cannot be fixed yet, use a selective opt-out mechanism instead of enabling `warn` repo-wide.

## 17. Marking incompatible tasks in a controlled way

Example for an existing legacy task:

~~~kotlin
tasks.named("legacyCheck") {
    notCompatibleWithConfigurationCache(
        "Legacy task accesses Gradle model during execution phase"
    )
}
~~~

This is a **configuration snippet**, usable only when `legacyCheck` is already registered. It prevents Gradle from reusing a bad entry when an invocation includes an incompatible task. In current Gradle, if a task marked incompatible is in the graph, the invocation's cache entry can be **discarded** after the build.

Differences:

- **`problems=fail`**: blocks incompatibilities; default.
- **`problems=warn`**: allows warnings at the risk of storing/reusing unsafe state.
- **`notCompatibleWithConfigurationCache(...)`**: records the **specific task** needing migration and avoids reusing incompatible cache entries for invocations containing that task.

Do not use `notCompatible...` to disable all tasks merely to silence warnings. Record the reason, owner, tracking issue to fix, and plugin version upgrade needed.

### 17.1. Do publish tasks need to opt out?

Not by default. Upload/publish tasks have side effects so they are **unsuitable for Build Cache output caching** like pure transformation tasks, yet they **can still be Configuration Cache compatible** if written with proper Gradle APIs. Do not equate "not output-cacheable" with "not Configuration Cache compatible."

## 18. Continuous cache misses: reading Inputs and invalidation reasons

If running the same command prints:

~~~text
Calculating task graph as configuration cache cannot be reused because ...
~~~

every time, inspect which input changed:

1. `settings.gradle.kts`/`build.gradle.kts`/init script changed.
2. Convention plugin recompiled because sources/dependencies changed.
3. Configuration-time `System.getenv` reading a constantly changing PID/`BUILD_NUMBER`.
4. Build script reading Git state/time and feeding it into the task graph.
5. Configuration file regenerated on every invocation.
6. Different command-line task names, arguments, or settings.
7. CI runner not persisting `.gradle/configuration-cache`.
8. A plugin or task marked incompatible prevented the entry from being retained.

**How to investigate:**

~~~bash
./gradlew help --configuration-cache --info --console=plain
~~~

Read the cache invalidation line and the **Inputs** tab of the HTML report if generated. Pick one volatile input; check whether it truly determines the task graph or only task output content. In the latter case, switch to a lazy task input Provider. Never wildcard-ignore all inputs just to raise the hit rate.

## 19. Configuration Cache compatibility in multi-module builds

A root build has modules:

~~~text
:core
:api
:service
:integrationTest
~~~

`./gradlew help --configuration-cache` may pass, while `./gradlew :service:test --configuration-cache` pulls in the `Test` task, code generation, and plugins. A custom plugin holding `Project` in a task action is only discovered when that task enters the selected graph.

Workflow:

1. Pick developer hot paths (`:service:test`, `:service:run`).
2. Enable the cache specifically per request.
3. Run twice; verify stored/reused.
4. On failure, inspect the task path in the report.
5. Upgrade third-party plugins or fix internal tasks.
6. Retest with the same Gradle Wrapper/JDK.
7. Expand to `check`, `assemble`, and packaging/integration tests.
8. Enforce a CI gate using the default `problems=fail`.

Never run production deploy/release tasks solely to "test Configuration Cache"; use a sandbox/staging setup or test fixtures if tasks have side effects.

## 20. Third-party plugins and sources of error

If the report points to a task type from an external plugin:

- Check plugin ID/version, Gradle Wrapper version, and JDK requirements.
- Check release notes/changelog for Configuration Cache support.
- Update the plugin within the project's allowed compatibility range.
- If no fix exists yet, create a minimal reproducible build and report an issue to the maintainer.
- If it is an internal plugin in `build-logic`, fix `@TaskAction`, Providers, and `FileSystemOperations`/`ExecOperations` injection.
- Write a Gradle TestKit functional test to catch regressions after fixing.

**Note:** The latest plugin version is not always compatible with older Gradle Wrappers/JDKs. Avoid "upgrading everything to latest" without checking the compatibility matrix.

### 20.1. Using Gradle TestKit

A plugin test fixture can use:

~~~java
BuildResult first = GradleRunner.create()
        .withProjectDir(testProjectDir.toFile())
        .withArguments("generateGreeting", "--configuration-cache")
        .withPluginClasspath()
        .build();

BuildResult second = GradleRunner.create()
        .withProjectDir(testProjectDir.toFile())
        .withArguments("generateGreeting", "--configuration-cache")
        .withPluginClasspath()
        .build();
~~~

This is **only a Java test snippet**, not a standalone class: it needs imports, Gradle TestKit/JUnit dependencies, and a fixture containing the plugin implementation. Beyond checking build success, assert task outcomes and console/cache status appropriately. Functional tests are especially important because compatibility is a property of the real build graph, not just helper methods.

## 21. Secrets and Configuration Cache encryption

Configuration Cache serializes reachable task state. If a token/password is resolved eagerly and stored in a field, it **can end up inside the cache entry**, even if the task field is not annotated with `@Input`.

Current Gradle **encrypts Configuration Cache entries on disk** using a key typically managed under `GRADLE_USER_HOME`. Encryption lowers data exposure risk, yet does not mean you can share the cache publicly.

Recommendations:

1. Never hardcode access tokens in source files or Gradle scripts.
2. Use Gradle Credentials APIs when configuring Maven/HTTP repositories.
3. Use Gradle user-home `gradle.properties` with restricted permissions to store secrets per policy.
4. Use `providers.environmentVariable(...)` to wire runtime secrets lazily instead of calling `.get()` eagerly in build scripts.
5. Never log secrets or store them in public CI job artifacts.
6. Restrict filesystem permissions on both `.gradle/configuration-cache` and the encryption key in `GRADLE_USER_HOME`.
7. Never upload/share the cache directory to users or environments outside the same trust boundary.

### 21.1. `GRADLE_ENCRYPTION_KEY`

In CI/shared environments, Gradle can use `GRADLE_ENCRYPTION_KEY` holding a Base64 AES key to decrypt/reuse entries across agents. The key must be stable and protected in a proper secret store; if the key changes, old cache entries cannot be reused.

**Never print the key to terminal logs**, commit it to Git, or send it to untrusted builds.

### 21.2. Security vs. correctness

Encryption does not prove plugin code is safe; it does not replace dependency verification, signature checks, or security scanning. Configuration Cache focuses on build performance and task graph correctness, not malware defense.

## 22. Configuration Cache in CI and IDEs

### 22.1. Ephemeral CI

If each job starts on a fresh runner, `.gradle/configuration-cache` is not preserved, so **misses are normal**. CI is still valuable for catching incompatible tasks/plugin updates; cache hits occur only if cache persistence/restoration and the encryption key are securely configured.

Never enable `--configuration-cache-problems=warn` in CI just to keep a green status. CI should fail on compatibility regressions.

### 22.2. IDE task runs vs. project sync

IDEs can delegate task execution to Gradle and benefit from Configuration Cache when enabled. However, IDE project import/sync does not get the exact same benefit as running Gradle tasks. Do not use standalone project sync time to evaluate Configuration Cache effectiveness.

### 22.3. Benchmarking properly

Compare under identical Gradle Wrapper/JDK/daemon states, module/task requests, dependency cache, Build Cache, and workspace inputs. Record separately:

- Whether cache entry was stored or reused.
- Task outcomes (`UP-TO-DATE`/`FROM-CACHE`/executed).
- Configuration duration and total build duration.
- Identical build/cache warm-up state.
- Number of problems/cache invalidations.

Do not attribute the entire speedup from downloading Maven dependencies on run 1 to Configuration Cache on run 2.

## 23. Strict mode, read-only mode, and advanced options

Some current Gradle versions provide **strict preview**:

~~~kotlin
// settings.gradle.kts — only when supported by the Gradle Wrapper:
enableFeaturePreview("STABLE_CONFIGURATION_CACHE")
~~~

It increases validation/warnings for certain legacy APIs such as listeners to prepare for future behavior. **Do not enable it blindly on old Gradle Wrappers**.

Read-only mode may be supported:

~~~bash
./gradlew help \
  --configuration-cache \
  -Dorg.gradle.configuration-cache.read-only=true
~~~

Read-only should only be used with an explicit cache restore strategy, not for compatibility QA: on a cache miss it can skip serialization, leaving execution-time problems undetected.

Parallel storing option in some versions:

~~~bash
./gradlew help \
  --configuration-cache \
  -Dorg.gradle.configuration-cache.parallel=true
~~~

This is an incubating option; it can expose races in build logic that is not thread-safe. Try it only after standard mode runs cleanly.

You can cap the number of problems reported in a diagnostic session:

~~~bash
./gradlew help \
  --configuration-cache \
  --configuration-cache-problems=warn \
  -Dorg.gradle.configuration-cache.max-problems=5
~~~

This is not a policy for ignoring errors, only for collecting and triaging issues when needed.

## 24. When should Configuration Cache be deleted?

Normally Gradle invalidates entries automatically; **daily deletion is unnecessary**. Delete the cache only when suspecting corrupted state, debugging a cold run, or when required by release notes.

Target directory:

~~~text
<root-build>/.gradle/configuration-cache/
~~~

Linux/macOS, after verifying you are in the right project root:

~~~bash
rm -rf .gradle/configuration-cache
~~~

PowerShell:

~~~powershell
Remove-Item -LiteralPath .gradle\configuration-cache -Recurse -Force
~~~

Delete only the project-local Config Cache directory; do not delete the entire `~/.gradle`/`GRADLE_USER_HOME` indiscriminately. Deleting only resets state and **does not fix source code** causing incompatibility, so re-running may still fail.

## 25. Distinguishing related error types

| Situation | Where to look? | Action |
| --- | --- | --- |
| `Task.project at execution time` | Configuration Cache HTML report | Fix with typed task/Provider wiring |
| Cache entry discarded | Config Cache report/console | Fix incompatibilities |
| Cache entry misses repeatedly | Console invalidation reason + Inputs | Find unstable configuration input |
| Whether `compileJava` is `UP-TO-DATE` | Task status/`--info` | Inspect inputs/outputs |
| `FROM-CACHE` | Build Cache report/log | Check task cacheability/cache key |
| JUnit test failed | Test report | Fix logic/tests |
| Deprecated Gradle API warning | General Gradle log/Problems API | Plan API upgrade |
| `build/reports/problems-report.html` | Problems API report | Separate from Config Cache report |
| CI key/cache unavailable | Protected CI caches/secrets logs | Check cache persistence/encryption key |

`problems-report.html` is separate from `configuration-cache-report.html`. Do not blame Configuration Cache for every Gradle warning.

## 26. Adoption roadmap for a team

1. Pin Gradle Wrapper and JDK; establish baseline `help`, `test`, `check`.
2. Run `help --configuration-cache` on the relevant module/root.
3. Run a representative developer task, such as `:service:test`.
4. If it fails, open the HTML report and triage by Grouped by message/task.
5. Remove `Project`/Gradle model accesses inside task actions.
6. Replace task fields with managed Properties/Providers.
7. Migrate configuration-time file writes/process calls to supported APIs.
8. Fix untracked/unstable config inputs.
9. Upgrade third-party plugins or create minimal repro issues.
10. Temporarily opt out specific legacy tasks when unfixable immediately; never keep `warn` long-term.
11. Re-run the same request twice to verify stored/reused.
12. Verify output/task/test behavior after refactoring.
13. Add Gradle TestKit regression tests for internal plugins.
14. Only after passing, enable the project-wide property.
15. Run CI with default `problems=fail` and archive reports on failure.
16. Protect cache directories and encryption keys.
17. When upgrading Gradle, re-run the compatibility matrix/QA.
18. Track speed and cache hit/miss rates with real metrics, not guesses.

## 27. Exercises and answers

**Question 1.** How do you enable Configuration Cache for a single command?

**Answer:** `./gradlew test --configuration-cache`.

**Question 2.** Which property enables it by default?

**Answer:** `org.gradle.configuration-cache=true` in `gradle.properties`.

**Question 3.** Does `entry stored` mean a cache hit occurred?

**Answer:** No. It means the entry was saved; you must run the same task request again to potentially reuse it.

**Question 4.** Does `Configuration Cache reused` automatically make `compileJava` `UP-TO-DATE`?

**Answer:** No. Task inputs/outputs may have changed and the compiler still runs.

**Question 5.** What is the cache report filename?

**Answer:** `configuration-cache-report.html`; Gradle prints the exact path in the console, usually under `build/reports/configuration-cache/.../`.

**Question 6.** How does Grouped by message differ from Grouped by task?

**Answer:** Grouped by message aggregates identical errors; Grouped by task helps locate affected task paths/fields and error owners.

**Question 7.** Why is `doLast { logger.lifecycle(project.name) }` bad?

**Answer:** The task action accesses the live `Project` model at execution time, which is incompatible with Configuration Cache; pass a `String` via a task property or capture a local scalar during configuration.

**Question 8.** Does `@Input` automatically make a task CC-compatible?

**Answer:** No. Configuration Cache also serializes reachable task state and forbids using certain Gradle model objects in task actions.

**Question 9.** Does `@Internal` exclude a field from Configuration Cache serialization?

**Answer:** No; `@Internal` only governs task input/output fingerprinting, not excluding reachable state from serialization.

**Question 10.** Is direct `System.getenv` in configuration always untracked by Gradle?

**Answer:** No. Current Gradle tracks direct environment reads during configuration, yet it becomes an **eager configuration input** that invalidates the entry if the value changes; a lazy Provider task input is usually better.

**Question 11.** When should `notCompatibleWithConfigurationCache` be used?

**Answer:** For a specific legacy task needing time to migrate; it prevents reusing incompatible state and documents the reason.

**Question 12.** Why should `--configuration-cache-problems=warn` not be kept long-term?

**Answer:** Entries with problems can be stored/reused with incomplete state and cause wrong results or hard-to-diagnose failures.

**Question 13.** Does `--no-build-cache` disable Configuration Cache?

**Answer:** No. The two mechanisms are independent.

**Question 14.** Why does `clean generateGreeting` not share the same task request as `generateGreeting`?

**Answer:** The task graph differs because `clean` is included; cache entries can be stored separately.

**Question 15.** What does Java `GreetingPrinter` print with the default person `Lan`?

**Answer:** `Xin chào, Lan!` followed by a newline.

**Question 16.** Changing `-Pperson=Mai` produces what output?

**Answer:** File `build/generated/greeting.txt` containing `Xin chào, Mai!`.

**Question 17.** Does an ephemeral CI cache miss mean the plugin is broken?

**Answer:** No. Cache state or the encryption key might simply not be restored.

**Question 18.** Why should you not write a generated file at the top level of `build.gradle.kts`?

**Answer:** On a cache hit, the build script may not execute, leaving the file missing/stale; outputs must be produced inside a declared `TaskAction`.

**Question 19.** Does deleting `.gradle/configuration-cache` fix a `Project` reference error inside a task action?

**Answer:** No. It only deletes the entry; the source logic is still wrong and will fail again.

**Question 20.** What is `GRADLE_ENCRYPTION_KEY` used for?

**Answer:** Supplying the key for Configuration Cache encryption/reuse across shared environments per supported Gradle configuration; it must be kept secret and consistent.

**Question 21.** Does `providers.exec` always run strictly once?

**Answer:** No. A Provider queried in the configuration phase can be evaluated on subsequent builds as Gradle checks configuration inputs; do not assume external commands never run on cache hits.

**Question 22.** Does `help --configuration-cache` passing prove a plugin's publish task is compatible?

**Answer:** No. You must test representative task graphs; `help` does not necessarily pull custom tasks into the graph.

## 28. Short checklist when reading a new report

- Find `See the complete report at file:///.../configuration-cache-report.html`.
- Check whether the entry was `stored`, `reused`, or `discarded`, and check the problem count.
- Filter Grouped by message to find repeated errors.
- Filter Grouped by task to locate owners and task types.
- Expand the object graph/stack trace down to the offending field/method.
- Check the Inputs tab if the cache invalidates repeatedly.
- Determine whether the error stems from a task action, non-serializable field, plugin, external process, or untracked input.
- Fix the source and re-run **the exact same task request**.
- Verify the entry is stored/reused **with zero problems**.
- Verify task outputs and Java/test behavior remain unchanged.
- Do not use `warn` to hide errors.
- Do not mix up `UP-TO-DATE` with Config Cache reuse.
- Do not commit cache directories or secrets.

## 29. Official documentation

1. Gradle — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
2. Gradle — Enabling and Configuring: https://docs.gradle.org/current/userguide/configuration_cache_enabling.html
3. Gradle — Adopting the Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache_adoption.html
4. Gradle — Debugging and Troubleshooting: https://docs.gradle.org/current/userguide/configuration_cache_debugging.html
5. Gradle — Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
6. Gradle — Configuration Cache Status: https://docs.gradle.org/current/userguide/configuration_cache_status.html
7. Gradle — Build Cache: https://docs.gradle.org/current/userguide/build_cache.html
8. Gradle — Build Environment: https://docs.gradle.org/current/userguide/build_environment.html
9. Gradle — Directory Layout and Caches: https://docs.gradle.org/current/userguide/directory_layout.html
10. Gradle — Command-Line Interface: https://docs.gradle.org/current/userguide/command_line_interface.html
11. Gradle — Gradle TestKit: https://docs.gradle.org/current/userguide/test_kit.html
12. Gradle — Properties and Providers: https://docs.gradle.org/current/userguide/properties_providers.html
13. Gradle — Custom Task Development: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html

**Version note:** The `/current/` URLs reflect current Gradle documentation and do not guarantee every incubating/strict option exists on older Gradle Wrappers. Console snippets/HTML paths are illustrative and may vary. In real work, always evaluate compatibility using a **pinned Wrapper version, the real report link, and representative tasks**.

**Conclusion:** Enabling `--configuration-cache` is only the first step. What matters is **reading the report, eliminating live Gradle model accesses during task execution, modeling data via managed properties, and testing reuse alongside build correctness**. Configuration Cache speeds up the configuration phase, yet delivers lasting value only when build logic is safe and results remain accurate on cache hits.
