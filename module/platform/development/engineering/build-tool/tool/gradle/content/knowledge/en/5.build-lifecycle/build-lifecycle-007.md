# Configuration-Phase Side Effects and How to Eliminate Them in Gradle

## 1. Lesson objectives

Gradle processes a build in three main phases: **initialization**, **configuration**, and **execution**. A common design mistake is placing work with external effects (writing files, sending HTTP requests, invoking OS processes, deleting directories, mutating data, etc.) directly inside configuration code. As a result, that work can run even when the user only wants to view help or list tasks, while behavior changes unpredictably when **Configuration Cache** is enabled.

After this lesson, you should be able to:

- Identify which lines belong to configuration and which belong to execution, even when using `tasks.register`.
- Distinguish modifying the Gradle model as **legitimate configuration** from **side effects that should not occur during configuration**.
- Find and move side effects into **task actions** with explicitly declared inputs/outputs.
- Use `Provider` and `Property` to defer reading values; understand when reading files/environment variables in configuration is tracked by Gradle yet yields no performance benefit.
- Verify using `help`, `tasks`, `--dry-run`, `--configuration-cache`, `UP-TO-DATE` task outcomes, and actual output files.

All primary examples use **Gradle Kotlin DSL** (`build.gradle.kts`) and Gradle Wrapper. Commands formatted as `./gradlew ...` are for Linux/macOS; on Windows PowerShell use `.\gradlew.bat ...` with the same arguments.

## 2. The three phases: what is each allowed to do?

| Phase | Gradle performs | Examples of appropriate activities |
| --- | --- | --- |
| **Initialization** | Reads `settings.gradle(.kts)`, identifies build projects, and creates the project model. | `include("app", "lib")`, setting `rootProject.name`. |
| **Configuration** | Applies plugins, evaluates build scripts, registers/configures tasks, sets up dependencies and properties, computes the task graph. | `tasks.register("generate")`, `tasks.named("test") { ... }`, wiring inputs/outputs with providers, declaring `dependsOn`. |
| **Execution** | Executes selected tasks and necessary dependencies; tasks may skip actions if `UP-TO-DATE`, `FROM-CACHE`, or `SKIPPED`. | Compiling Java, running tests, generating reports, writing outputs, invoking external tools via tasks. |

**Configuring does not mean "doing nothing"**: Gradle needs to build and modify the **build model** to decide what must run. Registering tasks, adding dependencies, and setting input values are normal configuration work. The side effects to eliminate here are **actions with observable effects outside the build model**, outside the responsibility of determining the task graph: modifying files, writing to databases, calling APIs, sending emails, executing deployment commands, creating actual artifacts, or calling services directly from build scripts.

These effects are dangerous because **configuration can run before many commands, regardless of whether the target task uses the result**. For instance, `./gradlew help` does not request building the application, yet still needs to prepare configuration (unless reused from Configuration Cache).

## 3. Practice distinguishing configuration and execution

Create or use a Gradle project with the Wrapper. If creating a new project, `settings.gradle.kts` contains:

~~~kotlin
rootProject.name = "lifecycle-side-effects"
~~~

In `build.gradle.kts`, place only the following code:

~~~kotlin
println("CONFIG: đánh giá build script")

tasks.register("demo") {
    println("CONFIG: cấu hình task demo")

    doLast {
        println("EXEC: chạy task demo")
    }
}

tasks.register("other") {
    doLast {
        println("EXEC: chạy task other")
    }
}
~~~

Try from the project root directory:

~~~bash
./gradlew -q demo --no-configuration-cache
~~~

The stdout produced by **the build logic above itself**, in a normal build without plugins/init scripts printing extra messages:

~~~text
CONFIG: đánh giá build script
CONFIG: cấu hình task demo
EXEC: chạy task demo
~~~

Explanation:

1. The top-level `println` in `build.gradle.kts` runs when the build script is evaluated during configuration.
2. `tasks.register("demo") { ... }` **registers the task lazily**. The task's configuration block runs when Gradle needs to realize/configure that task; in this example `demo` is requested, so `CONFIG: cấu hình task demo` appears. Placing `println` inside `tasks.register { ... }` **does not** turn it into a task action.
3. `doLast { ... }` adds a **task action**. Its body runs during execution if the task is scheduled and not skipped.
4. Task `other` is not selected, so action `EXEC: chạy task other` does not run.

Now invoke:

~~~bash
./gradlew -q help --no-configuration-cache
~~~

`CONFIG: đánh giá build script` still appears when the project is configured; the actions of `demo` and `other` do not run. Whether `demo`'s lazy configuration block runs depends on whether Gradle or a task forces that task to be realized; **do not rely on logs inside `tasks.register` to claim that execution occurred**.

Run the command twice:

~~~bash
./gradlew -q demo --configuration-cache
./gradlew -q demo --configuration-cache
~~~

On the first run (cache miss), Gradle configures and stores the result if the build is compatible. On the next run, **if Configuration Cache hits**, Gradle can skip configuration: the `CONFIG...` lines do not repeat, while the `EXEC: chạy task demo` action still runs because `demo` declares no outputs to be marked up-to-date. If configuration inputs change or the cache cannot be reused, configuration lines may reappear. **Do not use configuration-time `println` as a signal expected to emit on every run.**

## 4. Anti-pattern: writing files during configuration

The following example is **problematic code**, for observation only:

~~~kotlin
// build.gradle.kts — anti-pattern example
val marker = layout.buildDirectory.file("generated/marker.txt").get().asFile
marker.parentFile.mkdirs()
marker.writeText("Hello Gradle\n", Charsets.UTF_8)

tasks.register("demo") {
    doLast {
        println("Demo action")
    }
}
~~~

What happens?

- `marker.writeText(...)` runs when Gradle **evaluates the build script**, before determining whether task `demo` needs to run.
- `./gradlew help` or `./gradlew tasks` (on a run requiring configuration) can still create/overwrite `build/generated/marker.txt` even though generating the file was not requested.
- `./gradlew demo --dry-run` skips task actions yet **can still write the file**, because writing the file lives in configuration.
- The written file is **not a declared output of any task**: Gradle lacks input/output metadata to perform `UP-TO-DATE` checks, cache results, establish dependency order, or manage timely file creation.
- When Configuration Cache hits, Gradle can **skip re-running** the file-writing code. If the file was deleted while the task graph is reused, configuration does not guarantee recreating the file. Behavior between cache hits and misses will diverge.

This is a **wrong execution phase** bug, not merely a speed issue. Simply putting the file write inside `afterEvaluate { ... }`, `tasks.configureEach { ... }`, or a plugin callback still does not move it to execution; those are merely other moments within **configuration**.

## 5. Proper fix: move file writing into a task with inputs/outputs

Replace **the entire bad example in Section 4** with the standalone Kotlin DSL snippet below in `build.gradle.kts`. The example defines a dedicated task, accurately declaring input data and the output file:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class WriteMarker : DefaultTask() {

    @get:Input
    abstract val message: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun write() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(message.get() + "\n", Charsets.UTF_8)
        println("GENERATED: " + target.name)
    }
}

tasks.register<WriteMarker>("writeMarker") {
    message.set(providers.gradleProperty("message").orElse("Hello Gradle"))
    outputFile.set(layout.buildDirectory.file("generated/marker.txt"))
}
~~~

Role of each part:

- `tasks.register<WriteMarker>(...)` registers the task lazily; it only configures paths and connects providers, **without creating the file**.
- `Property<String>` is a value-carrying input; `RegularFileProperty` is a reference to the output file. Values are set during configuration, while writing the file waits until the action.
- `@Input` and `@OutputFile` declare inputs/outputs so Gradle knows when to re-run the task.
- `@TaskAction` marks code running during execution. Not accessing `Project`, `Gradle`, or `Settings` directly in the action keeps it Configuration Cache-compatible.
- `@CacheableTask` makes the task eligible for Gradle Build Cache when other conditions are met; it **does not** cause the task to run in configuration. Outputs are produced deterministically from inputs.
- `providers.gradleProperty("message").orElse("Hello Gradle")` obtains the value from a Gradle property via the provider model; no need to manually call `System.getenv` or read config files while creating the task.

Testing:

~~~bash
# Only configure and display info; must not create marker.txt
./gradlew help --no-configuration-cache

# Actually run the task
./gradlew -q writeMarker --no-configuration-cache

# Re-run with the same inputs: Gradle can mark it UP-TO-DATE
./gradlew writeMarker --no-configuration-cache

# Change input, forcing the task to recompute output
./gradlew -q writeMarker -Pmessage="Hello Team" --no-configuration-cache
~~~

The first time the task action runs, its `println` prints:

~~~text
GENERATED: marker.txt
~~~

And `build/generated/marker.txt` contains literally:

~~~text
Hello Gradle
~~~

After the command passing `-Pmessage="Hello Team"`, the file contains `Hello Team` followed by a newline. On a run with unchanged inputs/outputs, Gradle can mark the task `UP-TO-DATE` and **not print** `GENERATED: marker.txt` because the action is not invoked. If Build Cache is enabled and a matching entry exists, Gradle can also restore the output with `FROM-CACHE` without running the action.

**Practice prerequisite:** clean up any leftover `build/generated/marker.txt` from the bad example before testing `./gradlew help`; for instance, use a fresh project or delete only that test file. Do not delete real project data. Output outside the action's logs (such as Gradle info lines) may vary by version.

### Shorter form for simple tasks

If a task is very small and does not warrant a separate class, `doLast` can be used. The following is a **standalone alternative**—do not place it alongside the `WriteMarker` class task above:

~~~kotlin
tasks.register("writeMarker") {
    val targetFile = layout.buildDirectory.file("generated/marker.txt")

    inputs.property("message", "Hello Gradle")
    outputs.file(targetFile)

    doLast {
        val target = targetFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText("Hello Gradle\n", Charsets.UTF_8)
    }
}
~~~

This task declares inputs and outputs, and writes the file at execution. However, as logic grows complex, **a custom task type + `@TaskAction` + typed properties** clarifies the lifecycle, reduces the risk of accidentally capturing the `Project` model inside actions, and is easier to reuse/test. Do not call `project.file(...)` or reference `project` inside `doLast` when targeting Configuration Cache; compute/supply providers during configuration and use only valid task data inside the action.

## 6. Common side effects and their replacements

| Symptom in build logic | Risk | Resolution |
| --- | --- | --- |
| `File.writeText`, `mkdirs`, `copy`, deleting directories at top level or in configuration callbacks | Writes/deletes files even on `help`/`tasks`; outputs are untracked. | Move to `@TaskAction`, or appropriate `Copy`, `Sync`, `Delete` tasks; declare inputs/outputs for artifact-producing tasks. |
| Spawning processes via `ProcessBuilder`, `Runtime.exec` during configuration | External tools trigger even for unrelated commands; results may be unreproducible. | Use `Exec`/`JavaExec` tasks if the main goal is running a process, or a specific task type; manage arguments, data, and outputs. |
| Calling APIs/network or updating databases when applying plugins or evaluating build scripts | Side effects may happen repeatedly, or vanish on a Configuration Cache hit. | Move proactive deployment/data-fetching operations into on-demand tasks; do not execute spontaneously during configuration. |
| `println`, logging, emitting metrics in configuration expecting events on every build | Logs/metrics vanish on cache hits and do not reflect whether tasks ran. | Log in task actions if tied to task execution; for build-wide observation use Configuration Cache-compatible lifecycle mechanisms. |
| Calling `System.getenv(...)`, `System.getProperty(...)`, `file(...).readText()` heavily during configuration | Can increase configuration time and invalidate cache whenever inputs change frequently. | Prefer `Provider` and pass values into task inputs; evaluate during configuration only when the value actually determines the task graph. |
| Computing git commit by running `git` during configuration for every command | Spawns processes, may vary across runs, enlarges input fingerprint. | If the commit is only needed to produce an artifact, pass it to the task via an appropriate provider or `ValueSource`; consider `providers.exec` when process output truly is a configuration input. |
| `tasks.create`, realizing every task via `getByName`, `all { ... }` callbacks doing heavy work | Eager configuration, doing work for tasks that never run. | Prefer `tasks.register`, `tasks.named`, `configureEach`; **configuration blocks in these APIs are still configuration**, so only build the model. |
| Reading/writing a shared directory from multiple tasks without declared relationships | Tasks contend over outputs, non-deterministic, especially under parallel execution. | Give each task separate outputs; connect producer–consumer via providers/`dependsOn`; use a Build Service to coordinate shared resources when needed. |

Not **every** I/O operation in configuration is forbidden. For example, Gradle can directly track file reads, environment variables, system properties, or file existence checks during configuration and record them as **configuration inputs** to invalidate Configuration Cache appropriately. The question to evaluate is: **is that value actually needed to decide configuration**, or only when a task executes? If only a task uses it, move the read into the task so input changes do not force the entire build's configuration to recompute.

A valid exception: a value may need to be fetched early to decide plugins, projects, or the task graph. In that case, do not blindly "move everything into `doLast`"; use a mechanism providing **trackable configuration inputs** (such as an appropriate `ProviderFactory`/`ValueSource`) and keep the configuration step pure.

## 7. Lazy configuration does not automatically eliminate side effects

Many people confuse `tasks.register` with "code inside the block only runs at execution". These are two completely different sections:

~~~kotlin
tasks.register("example") {
    // This is task configuration, running when the task is realized.
    println("CONFIGURE example")

    doLast {
        // This is the task action, running during execution when needed.
        println("EXECUTE example")
    }
}
~~~

`tasks.register` makes **when the task is realized lazy**, yet still creates a **configuration block**. If code inside `tasks.register { ... }` calls a database, writes files, or spawns processes, that is still a side effect when **the task is configured**, not a task action. Running `./gradlew :example --dry-run` can trigger the configuration block to build the graph, even while skipping every `doLast`.

Similarly, `afterEvaluate` and configuration callbacks are not a fix for side effects. Moving a file write from top level into `afterEvaluate` merely delays it to a later point within configuration. If you want to generate an artifact, define a task with real outputs; if you need data during configuration, supply that data in a controlled manner and avoid writing outputs from there.

### Do not replace task data with global mutable state

Another anti-pattern is placing a mutable variable outside tasks and having multiple tasks read/write it:

~~~kotlin
// Design mistake illustration: sharing mutable state across tasks
var generatedName = "default"

tasks.register("setName") {
    doLast { generatedName = "custom" }
}

tasks.register("useName") {
    doLast { println(generatedName) }
}
~~~

The task graph has no declared dependency from `useName` to `setName`; action ordering is unguaranteed, and mutable state in build scripts breaks Configuration Cache/task isolation. For data generated by a task, it is better to write to **a file with `@OutputFile`** and have the consuming task declare **`@InputFile`** and depend on the output provider. If you truly need a shared resource (such as a connection pool or concurrency limit), look into **Shared Build Services** rather than relying on mutable script variables.

## 8. Reading files, environment variables, and Provider API at the right time

**Reading a file directly during configuration:**

~~~kotlin
// If config.txt changes often, this read becomes a configuration input.
val text = layout.projectDirectory.file("config.txt").asFile.readText()
~~~

This direct read **can be tracked by Gradle** when Configuration Cache is active; it should not be described as always illegal or always incompatible. However, if file content changes only affect one task, performing the read when the task runs with `@InputFile` scopes invalidation to that task instead of forcing the entire build's configuration to be re-evaluated.

**Obtaining providers instead of immediately reading values:**

~~~kotlin
val configText = providers.fileContents(
    layout.projectDirectory.file("config.txt")
).asText

val buildLabel = providers.gradleProperty("label").orElse("local")
val buildId = providers.environmentVariable("BUILD_ID")
~~~

These lines describe data sources without eagerly calling `get()` at top level. Pass the providers to `Property`/`RegularFileProperty` or inputs of the task needing the data. If you write `configText.get()` or `buildId.get()` directly during configuration, the read still happens early and can become a configuration input. With Configuration Cache, some provider chains may also be evaluated by Gradle before saving the task graph; thus **a deferred API does not guarantee every computation occurs strictly inside the action**. Verify based on the provider type, where the value is accessed, and the actual problem.

Rules for choosing APIs:

- Data is **an input to an output-producing task**: prefer `@InputFile`/`@Input` and read inside `@TaskAction`; task caching/up-to-date checks can determine changes accurately.
- Data **determines how the build is configured**: use providers/`ValueSource` or Gradle-supported mechanisms and let Gradle track it as a configuration input.
- Secrets (tokens/passwords): do not log them and do not commit them to files. Depending on purpose, use Gradle credentials APIs or providers from Gradle properties/environment; note that values accessed at configuration time may participate in cache fingerprinting/state.
- Do not call `get()` early just "to check for sure"; instead, bind providers to task properties and let Gradle manage evaluation timing whenever possible.

## 9. Distinguishing Configuration Cache, Build Cache, and correctness

| Mechanism | What does it store? | What problem do configuration side effects cause? |
| --- | --- | --- |
| **Configuration Cache** | Configuration results (task graph/task state and configuration dependencies) to skip configuration when configuration inputs are unchanged. | File creation/API calls in configuration **do not run on a cache hit**; relying on them is unreliable. |
| **Build Cache** | Outputs of tasks with declared inputs, outputs, and cache eligibility. | Files written during configuration are not task-managed outputs, so they are not cached properly. |
| **Up-to-date checks** | Compares task inputs/outputs against the previous run. | Cannot accurately determine whether a file needs regeneration if the file-creation code sits outside the action/task model. |

For example: if a build script writes `build/generated/marker.txt` on every configuration, and a compile task uses that file without declaring a dependency, caching and up-to-date checks may see inconsistent input sources. Removing the file write from configuration and assigning it to a `writeMarker` task with `@Input`/`@OutputFile` gives Gradle the information needed to schedule the task, check changes, and use caching.

**Important:** enabling Configuration Cache does not automatically fix side effects. It only exposes the divergence between cache misses and cache hits more clearly. A correct build must not rely on configuration-time side effects to complete task execution.

Also distinguish two ways execution is avoided:

- `--dry-run` builds the task graph and skips **task actions**; configuration can still run, so it does not protect against side effects placed in configuration.
- `--no-configuration-cache` forces running configuration instead of reusing cache; use it for experiments reproducing issues, **not as a design fix**. `--rerun-tasks` requests re-executing task actions (instead of using up-to-date state), yet does not mean forcing a Configuration Cache miss.

## 10. Process for detecting and eliminating side effects

Follow this sequence on an appropriate branch or test directory; for tasks with external effects, do not test against production environments until you understand their impact.

1. **Identify symptoms:** files written when calling `help`; deployment commands running when calling `tasks`; slow builds before tasks execute; configuration logs disappearing on the second build; different results between cache hit and miss.
2. **Locate the source:** audit top-level code in `settings.gradle(.kts)`/`build.gradle(.kts)`, plugin code, `buildSrc`/included build logic, `tasks.register { }`/`configureEach { }`/`afterEvaluate { }`. Look for I/O, process, network, mutable state, and `get()` calls on providers.
3. **Classify:** does this operation need to **determine the configuration model** or produce **execution-time artifacts/effects**? If the latter, move it into a task action.
4. **Design the task:** pick a built-in task (`Copy`, `Sync`, `Delete`, `Exec`, `JavaExec`) or a custom task type. Declare `@Input`, `@InputFile`, `@OutputFile`, `@OutputDirectory` matching behavior; output files should reside under `layout.buildDirectory`.
5. **Wire dependencies:** tasks needing the result must consume the producer task's output provider, or declare an explicit `dependsOn`. Do not rely on accidental ordering or configuration-step side effects.
6. **Test unrelated tasks:** run `./gradlew help --no-configuration-cache` and `./gradlew tasks --no-configuration-cache`, confirming unintended artifacts/task actions do **not** happen.
7. **Test the actual task:** run the output-producing task and verify file contents; re-run unchanged to observe `UP-TO-DATE`; change input to confirm the file updates.
8. **Test Configuration Cache:** run the same task set twice with `--configuration-cache`; inspect stored/reused cache messages or incompatibility issues; confirm build outputs and semantics do not change.
9. **Verify the task graph:** use `--dry-run` to confirm the producer task enters the graph when the consumer needs it. If side effects still appear during dry-run, search again for code executing during configuration.

Reference commands:

~~~bash
./gradlew help --no-configuration-cache
./gradlew tasks --no-configuration-cache
./gradlew writeMarker --dry-run --no-configuration-cache
./gradlew writeMarker --configuration-cache
./gradlew writeMarker --configuration-cache
./gradlew writeMarker -Pmessage="Updated" --configuration-cache
~~~

Gradle may create **internal** files such as caches/logs for the tool itself; the issue here is preventing **business artifacts, external operations, and undeclared mutations by build logic** while merely configuring. Do not conclude a build is broken simply because `.gradle` or daemon logs change.

## 11. Advanced notes: task graph, dependencies, and shared resources

Some configuration-time side effects arise from using configuration as a "manual orchestrator":

~~~kotlin
// Do not: generate data at configuration time expecting another task to use it implicitly.
val output = layout.buildDirectory.file("generated/data.txt").get().asFile
output.parentFile.mkdirs()
output.writeText("data")
~~~

Instead, have the **producer task** own `@OutputFile`, and the **consumer task** declare `@InputFile` pointing to the producer's output. A file property set from a task output provider can carry dependency metadata so Gradle orders execution; when it cannot be inferred automatically, establish an explicit `dependsOn`. This makes the task graph accurately reflect mandatory work and avoids accidental outcomes from configuration order.

When multiple tasks share a resource such as a network port, service, or connection pool, do not create connections in each build script or store global static/mutable variables relying on task order. **Shared Build Service** is the Gradle-supported mechanism for sharing and managing resources during execution, including limiting concurrent tasks when needed. Tasks must describe inputs/outputs and dependencies clearly enough for Gradle to run safely in parallel.

If you need to monitor task completion events, avoid relying on legacy lifecycle callbacks that do not re-run when Configuration Cache is reused. For plugins with this requirement, consult the Build Service mechanism with `OperationCompletionListener` in the official Configuration Cache documentation.

## 12. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "`tasks.register { }` is execution." | Only `doFirst`/`doLast` or `@TaskAction` are task actions. The configuration block of `tasks.register` still belongs to configuration when realized. |
| "Moving I/O into `afterEvaluate` eliminates side effects." | `afterEvaluate` is still configuration; artifact-generating work must move into a task. |
| "`./gradlew help` does nothing besides printing help." | When Configuration Cache is not reused, Gradle still evaluates build logic; side effects in configuration can appear. |
| "`--dry-run` stops all code from running on its own." | It skips task actions, yet configuration can still execute. |
| "Every file/env read in configuration is incompatible with Configuration Cache." | Gradle has mechanisms tracking many such configuration inputs; the primary impact is cost/invalidation and proper usage timing. |
| "Having `@TaskAction` makes Gradle automatically know all inputs/outputs." | You must declare `@Input`/`@InputFile`/`@OutputFile` or corresponding APIs; side effects outside declared outputs remain hard to cache. |
| "A cache hit re-runs the file-writing snippet in the build script." | A Configuration Cache hit skips evaluating build scripts, so you cannot rely on file writes during the configuration phase. |
| "A task running extra files in another module must be caused by configuration." | It may be due to the task dependency graph. Check `--dry-run` and input/output dependencies rather than guessing from isolated logs. |
| "Passing `--rerun-tasks` guarantees configuration re-runs." | `--rerun-tasks` primarily controls task execution; `--no-configuration-cache` is needed to exclude Configuration Cache reuse from an experiment. |

## 13. Checklist before finalizing changes

- [ ] The role of `settings.gradle(.kts)`/`build.gradle(.kts)` in configuration is setting up the **model**, not generating business artifacts directly.
- [ ] File writes, process invocations, API calls, and data mutations are placed in appropriate task actions.
- [ ] Output-producing tasks declare inputs and outputs and do not depend on mutable state in the build script.
- [ ] `tasks.register`/`configureEach` are used lazily, and configuration blocks contain no unexpected side effects.
- [ ] `Project`/`Settings`/`Gradle` are not used inside task actions when Configuration Cache compatibility is needed; data flows via typed properties/providers.
- [ ] Files and environment variables are read at the right time; if only one task needs them, make them task inputs.
- [ ] `help`, `tasks`, and `--dry-run` do not trigger creating/modifying business artifacts.
- [ ] First task run produces the expected result; re-running unchanged can be `UP-TO-DATE`; changing inputs regenerates outputs.
- [ ] Running the same tasks twice with Configuration Cache preserves build semantics; no reliance on configuration logs or side effects.
- [ ] Tasks reading/writing data have accurate dependencies and output paths, avoiding conflicts under parallel execution.

## 14. Self-check

1. Why is top-level `file("x.txt").writeText("...")` in `build.gradle.kts` dangerous? **Because it runs during configuration**, even when the target task does not need the file, and may not run on a Configuration Cache hit.
2. Is it safer to move that call into `tasks.register("x") { ... }` while keeping it outside `doLast`? **No**: when the task is configured, that call is still configuration.
3. Where should file writing be placed? **`@TaskAction` or `doLast`**, with declared inputs/outputs and the task running only when needed.
4. Why is `@OutputFile` important? It tells Gradle which outputs belong to the task, enabling up-to-date checks, caching, and dependency management.
5. Does `./gradlew help --dry-run` guarantee no configuration-time side effects occur? **No**: dry-run skips task actions, not configuration code.
6. Does reading an environment variable during configuration always make Configuration Cache fail? **No**: Gradle can track it as a configuration input; still prefer deferring if only a task uses it.
7. If file A must be generated before task B reads it, how should this be done? **Generate A in a producer task with declared output, declare the corresponding input on consumer B, and wire the task dependency**, instead of writing file A from the build script during configuration.
8. Why can a build succeed on a Configuration Cache miss yet fail on a hit? Because logic relied on **configuration side effects** that were not re-executed on the cache hit.

## Official Gradle documentation

- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution, task graph.
- [Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@TaskAction`, `doLast`, typed inputs/outputs, and incremental behavior.
- [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): skipping configuration on cache hits, configuration inputs, task isolation, limits, and optimizations.
- [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): reading files in configuration, providers, APIs inaccessible from task actions, and compatibility issues.
- [Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): lazy configuration, task optimization, and caching.
- [Lazy Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, and configuring tasks on demand.
