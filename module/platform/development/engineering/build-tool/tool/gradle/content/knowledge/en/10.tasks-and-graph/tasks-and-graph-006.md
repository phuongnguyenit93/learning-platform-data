# Implicit Dependencies Through Task Inputs, Outputs, and Providers in Gradle

## 1. Problem and Objectives

In Gradle, one task can **create a file** while another task **reads the newly created file**. For example: `generateGreeting` writes `build/generated/greeting.txt`, then `consumeGreeting` reads its content. This is a *producer -> consumer* data relationship. If the consumer runs before the producer creates the file, the build can fail; if it only happens to run in the right order on a developer machine, CI or parallel mode may expose the bug.

Gradle supports **implicit/inferred task dependencies**: when the consumer's input property is wired directly to the **producer's output property that still carries source-task metadata**, Gradle automatically adds an edge to the task graph. You do not have to type `dependsOn` manually for this data relationship.

After this lesson, you will be able to:

1. Distinguish **inter-task dependencies** from library dependencies and from pure ordering constraints.
2. Declare `@Input`, `@InputFile`, and `@OutputFile`, and use `RegularFileProperty` to model data.
3. Wire a producer's `TaskProvider` to a consumer's input with `flatMap` without calling `get()` early.
4. Use `map` to transform an output into another input value while preserving task provenance.
5. Explain why a matching output file path, a raw `File`, or `providers.provider { ... }` does not create a dependency automatically.
6. Inspect the graph with `--dry-run`, verify real runs, and distinguish `UP-TO-DATE` from a task not being in the graph.

**Scope:** main examples use **Gradle Groovy DSL** in `build.gradle`, modern task APIs, and the Gradle Wrapper. `build.gradle.kts` (Kotlin DSL) syntax differs. This lesson does not cover library declarations in `dependencies { implementation '...' }`: that is a different kind of relationship.

## 2. What Is an Implicit Task Dependency?

Suppose there are two tasks:

- **Producer:** `generateGreeting` writes a file that can vary by configuration.
- **Consumer:** `consumeGreeting` reads that file and prints its content.

Desired relationship:

```text
generateGreeting (@OutputFile)
         |
         | outputFile: RegularFileProperty
         v
producer.flatMap { it.outputFile }: Provider<RegularFile>
         |
         | inputFile.set(...)
         v
consumeGreeting (@InputFile)
```

When `consumeGreeting` is requested, Gradle has enough information to construct the graph:

```text
:generateGreeting  ──output data──>  :consumeGreeting
     runs before                         runs after
```

A task dependency **does not mean "the producer task will run its action every time"**. It means the producer belongs to the graph and Gradle ensures dependencies are processed in proper order. If inputs/outputs have not changed and the producer is confirmed `UP-TO-DATE` (or restored from cache when eligible), the producer's action can be skipped in that build. The consumer still has the input data to use.

This is part of Gradle's data model: input/output annotations enable **up-to-date checking**, while task provenance carried by the `Provider` establishes the **producer-consumer relationship**. Both sides are needed; merely writing the same file path does not ensure Gradle knows which task creates that file.

## 3. Distinguishing Relationships in the Task Graph

| Mechanism | What Does Gradle Do? | Automatically Adds Other Task to Graph? | When to Use |
| --- | --- | --- | --- |
| **Implicit dependency via output `Provider` -> input** | Infers the source task must complete before the consumer reads the result. | **Yes**, based on the provenance of the `Provider`/file collection. | A task genuinely consumes another task's output. |
| `dependsOn(taskProvider)` | Declares a task dependency by name/object. | **Yes**. | Orchestrating when a prerequisite task must run without explicit data wiring; common for lifecycle/aggregate tasks. |
| `mustRunAfter(taskProvider)` | Enforces order **if both** are already in the graph. | **No**. | Two tasks must avoid running out of order, yet the latter does not necessarily require the former. |
| `shouldRunAfter(taskProvider)` | Soft ordering hint; Gradle can ignore it if needed. | **No**. | Preferred ordering, not a data constraint. |
| `finalizedBy(taskProvider)` | Schedules a finalizer to run after the finalized task under Gradle's rules. | Used for cleanup/finalization. | Does not replace file input/output relationships. |

For example, if `verifyAll` is an aggregate task merely grouping steps, `dependsOn('test', 'check')` can make sense. If `consumer` **reads `producer`'s `outputFile`**, prefer wiring that output directly into the input. Merely calling `dependsOn(producer)` enforces order without telling Gradle **which file** the consumer actually needs.

**Do not confuse an "implicit dependency" with an accidental task order in logs.** The graph must be declared or inferred from data, never based on task registration order or code order in `build.gradle`.

## 4. Three Core Components: Output, `Provider`, Input

### 4.1. Producer Publishes Output with Annotations and Properly Typed Properties

A task that creates a file should declare its output property directly:

```groovy
abstract class GenerateGreeting extends DefaultTask {
    @Input
    abstract Property<String> getMessageText()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        File file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.setText(messageText.get() + '\n', 'UTF-8')
    }
}
```

Explanation:

- `@Input` on `Property<String>` tells Gradle the text is an input of the task.
- `@OutputFile` on the **abstract getter** `RegularFileProperty` describes the generated file so Gradle recognizes the output belongs to the producer.
- `@TaskAction` is the execution body; `outputFile.get()` and `messageText.get()` are called **inside the task action**, not resolved too early during configuration.
- Placing the file under `layout.buildDirectory` keeps outputs inside the Gradle-managed build directory. Creating parent directories with `mkdirs()` is intentional and executes when the action runs.

**Note:** `@OutputFile` must be placed on a property getter that Gradle can track. A getter merely returning a `Provider<RegularFile>` derived via `map` without a direct output property may lose dependency metadata in some cases; the simple and reliable pattern is an **explicitly annotated abstract `RegularFileProperty`**.

### 4.2. Consumer Declares Input with Annotations and Properly Typed Properties

```groovy
abstract class ConsumeGreeting extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void consume() {
        String text = inputFile.get().asFile.getText('UTF-8').trim()
        logger.quiet("consumer: ${text}")
    }
}
```

- `@InputFile` states the task requires an **existing file** when it runs, allowing Gradle to track file contents for input change detection.
- `@PathSensitive(PathSensitivity.NONE)` instructs Gradle to care about file content rather than absolute path in up-to-date decisions; suitable when file name/location does not alter input meaning. If relative names/paths matter, pick `RELATIVE` or another appropriate sensitivity.
- `inputFile.get()` is called inside `@TaskAction` after Gradle has processed graph dependencies; this is the right moment to read the file.
- The `@InputFile` annotation alone is **not enough** to infer the producer. The consumer must receive a value that retains producer provenance.

For multiple files, use `@InputFiles`/`ConfigurableFileCollection`; for directories, use `@InputDirectory`/`DirectoryProperty`. For Java classpaths, annotations like `@Classpath` and `@CompileClasspath` express additional classpath semantics.

### 4.3. `TaskProvider` and `flatMap` Preserve Provenance

`tasks.register('generateGreeting', GenerateGreeting)` returns `TaskProvider<GenerateGreeting>`, a lazy handle for configuring/referencing the task. You do not need to call `producer.get()` to fetch the task instance when wiring data.

Proper syntax:

```groovy
def producer = tasks.register('generateGreeting', GenerateGreeting) {
    messageText.set('Hello from Gradle')
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}

tasks.register('consumeGreeting', ConsumeGreeting) {
    inputFile.set(producer.flatMap { it.outputFile })
}
```

How to read the key line:

1. `producer` is the `TaskProvider` of the file-generating task.
2. `producer.flatMap { it.outputFile }` extracts the **output `Provider`** from the task while preserving provenance (*which task produces the file*).
3. `inputFile.set(...)` wires that `Provider<RegularFile>` to the consumer's input.
4. Gradle automatically infers the edge `generateGreeting -> consumeGreeting`; no `dependsOn` is needed for this data relationship.

**Distinguishing `map` and `flatMap`:** when the callback returns a **`Provider`**, use `flatMap` to avoid nested providers. When the callback returns a **plain value** (e.g., `String`, or `File` from a legacy output getter), use `map`. When wiring Gradle's `RegularFileProperty` output, `flatMap { it.outputFile }` is the right choice.

## 5. Complete Practical Example: Run Consumer, Gradle Runs Producer Automatically

Create a separate practice Gradle project with `gradlew`, `gradlew.bat`, and `settings.gradle`. Replace **`build.gradle`** with the code below. This is a **standalone Groovy DSL file** requiring no third-party libraries:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class GenerateGreeting extends DefaultTask {
    @Input
    abstract Property<String> getMessageText()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        File target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.setText(messageText.get() + '\n', 'UTF-8')
        logger.quiet('producer: wrote greeting.txt')
    }
}

abstract class ConsumeGreeting extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void consume() {
        String value = inputFile.get().asFile.getText('UTF-8').trim()
        logger.quiet("consumer: ${value}")
    }
}

def producer = tasks.register('generateGreeting', GenerateGreeting) {
    messageText.set('Hello from Gradle')
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}

tasks.register('consumeGreeting', ConsumeGreeting) {
    inputFile.set(producer.flatMap { it.outputFile })
}
```

**There is no `dependsOn` in the example.** The graph is inferred from the producer's `@OutputFile` wired into the consumer's `@InputFile`.

### 5.1. Previewing the Graph Before Running with `--dry-run`

Linux/macOS:

```bash
./gradlew consumeGreeting --dry-run --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat consumeGreeting --dry-run --console=plain
```

In the `--dry-run` output, you will see both tasks in the right order, typically similar to:

```text
:generateGreeting SKIPPED
:consumeGreeting SKIPPED
```

**`SKIPPED` here is due to dry-run mode**; no files are created or read. Other informational lines (daemon, task summary...) depend on the Gradle version; the two lines above illustrate only the graph-related portion. `--dry-run` helps confirm which tasks are included in the graph; it does not prove actions executed.

### 5.2. Running for Real on a Clean Build Directory

Linux/macOS:

```bash
./gradlew -q consumeGreeting --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat -q consumeGreeting --console=plain
```

With a fresh practice project that has no outputs yet and proper configuration, **the lines printed by the tasks themselves** will be:

```text
producer: wrote greeting.txt
consumer: Hello from Gradle
```

The file-creating task runs first, and the consumer reads the file afterward. The content of `build/generated/greeting.txt` is `Hello from Gradle` followed by a newline. On a second run with the same configuration, `generateGreeting` can be marked `UP-TO-DATE` and **not print the producer line**; `consumeGreeting` still executes because it declares no outputs. Therefore **do not use logger line counts to guess whether the producer is in the graph**.

To observe task statuses on the second run, omit `-q`:

```bash
./gradlew consumeGreeting --console=plain
```

Gradle can show `:generateGreeting UP-TO-DATE`, while the consumer runs and prints its message. That is up-to-date checking, not Gradle dropping the dependency relationship.

### 5.3. Changing the Producer's Input Value

In the `generateGreeting` block, change:

```groovy
messageText.set('Hello from Gradle')
```

to:

```groovy
messageText.set('Hello again')
```

Then run `./gradlew -q consumeGreeting --console=plain` again. Expect the producer to regenerate the file and the consumer to print `consumer: Hello again`. Thanks to `@Input` and `@OutputFile`, Gradle detects that the change affects the output; thanks to the `Provider` wired to the input, the consumer receives the updated file after it is generated.

## 6. `map`, `flatMap`, and `Provider`: Keeping Wiring Lazy

### 6.1. `flatMap` for a Task's Output Property

This is the commonly recommended pattern:

```groovy
def generated = tasks.named('generateGreeting', GenerateGreeting)
def generatedFile = generated.flatMap { it.outputFile }
// generatedFile: Provider<RegularFile>

tasks.named('consumeGreeting', ConsumeGreeting) {
    inputFile.set(generatedFile)
}
```

This snippet **illustrates replacing the wiring portion of the main example**; do not paste another block with the same task names if using section 5's file verbatim. It keeps the source-task connection without extracting the file early.

### 6.2. `map` Allows Transforming an Output into Another Value

Not every consumer wants a `RegularFileProperty`. A task might need the text content as an `@Input Property<String>`:

```groovy
abstract class PrintGreetingText extends DefaultTask {
    @Input
    abstract Property<String> getTextInput()

    @TaskAction
    void printText() {
        logger.quiet("text: ${textInput.get()}")
    }
}

tasks.register('printGreetingText', PrintGreetingText) {
    textInput.set(
        producer.flatMap { it.outputFile }
                .map { file -> file.asFile.getText('UTF-8').trim() }
    )
}
```

This snippet can be **appended to the end** of section 5's example file. When running `printGreetingText`, Gradle also knows to process `generateGreeting` first. The first-run task output is `text: Hello from Gradle`. This approach has two steps:

- `flatMap` fetches the output file `Provider` **carrying producer provenance**.
- `map` converts `RegularFile` into `String` by reading the file **when the value is requested**, preserving the `Provider` chain.

When working with output files, only use `map { it.asFile.text }` **after** the output-provider chain; never call `producer.get().outputFile.get()` and read the file during configuration. If values depend on a task-generated file, reading before the producer runs happens at the wrong time.

### 6.3. A Custom-Created `Provider` Is Not Equivalent to a Task Output `Provider`

The following example **does not** carry task provenance information:

```groovy
def rawFileProvider = providers.provider {
    layout.buildDirectory.file('generated/greeting.txt').get()
}
```

`providers.provider { ... }` is a self-constructed value source; by itself it carries no relationship to `generateGreeting`, even if the path inside happens to point to that same file. Likewise, `layout.buildDirectory.file('generated/greeting.txt')` is a `Provider` of a **file location**, yet does not automatically state which task produces it. Wiring only a path without attaching the task's output loses the critical link.

## 7. Why Using a Raw `File` or Matching Paths Is Not Enough

### 7.1. Wrong Example: Pointing Input Directly at the Output Path

Suppose in section 5's example file you replace the wiring with:

```groovy
// ANTI-PATTERN - do not run as a valid design:
tasks.register('brokenConsumer', ConsumeGreeting) {
    inputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}
```

`brokenConsumer` has `@InputFile` and points to the same path as `generateGreeting`'s output. However, this `Provider` was created by **layout**, not obtained from the producer's `@OutputFile`. Gradle **does not automatically infer a task edge merely from matching paths**. If the file does not exist yet, it may fail with a missing input; if a stale file is on disk, the consumer may read old data; Gradle may also detect and report **implicit dependency** validation problems when it sees a file belonging to another task's output with no actual dependency.

**Do not "fix" this by creating the file manually so it exists.** The proper fix is:

```groovy
inputFile.set(producer.flatMap { it.outputFile })
```

Now both the path and producer provenance are preserved.

### 7.2. Wrong Example: Fetching the `File` Too Early

```groovy
// ANTI-PATTERN - breaks lazy wiring and may read before the file exists:
def path = producer.get().outputFile.get().asFile
tasks.register('brokenConsumer', ConsumeGreeting) {
    inputFile.set(path)
}
```

`producer.get()` forces task realization; `outputFile.get()` resolves the value; `asFile` is a raw `File`, **carrying no information about which task creates it**. Even when the call succeeds, wiring a `File` detached from its source `Provider` does not guarantee a task dependency. Reading `path.text` here could execute before the file exists. Wire lazily as in sections 4/5 instead.

### 7.3. Wrong Example: Wrapping the File in an Unrelated Provider

```groovy
// ANTI-PATTERN - new provider is not linked to producer:
def disconnected = providers.provider {
    new File(layout.buildDirectory.get().asFile, 'generated/greeting.txt')
}
tasks.register('brokenConsumer', ConsumeGreeting) {
    inputFile.set(disconnected)
}
```

A custom-created provider does not automatically retain another task's dependency. In environments using the configuration cache, capturing `TaskProvider`, `Project`, or another task inside `doLast` can also violate serialization rules and make the build incompatible with the configuration cache.

**Intentional exception:** certain Gradle file collection APIs such as `files(task)` or `Copy.from(task)` can understand **a task's declared outputs** and carry the dependency. That is a special mechanism supported by those APIs, not proof that every `File` or matching path carries a task dependency. When using `Copy` and needing only one file, referencing that output `Provider` directly is still preferable.

## 8. Built-in Tasks: Wiring Outputs into `Copy`/`Sync` and Archive Tasks

For built-in Gradle tasks, you do not need to write a new task class if the API already supports `Provider` file notation.

The following **extension example** can be appended to the end of section 5's `build.gradle`:

```groovy
tasks.register('copyGreeting', Copy) {
    from(producer.flatMap { it.outputFile })
    into(layout.buildDirectory.dir('copied'))
}
```

Run:

```bash
./gradlew copyGreeting --console=plain
```

Gradle processes `generateGreeting` before `copyGreeting` because `Copy`'s source is the `Provider` obtained from the producer's output. The resulting file is `build/copied/greeting.txt`.

Example with the Java plugin's `jar` task (separate snippet, requires `plugins { id 'java' }`):

```groovy
tasks.register('copyJar', Copy) {
    from(tasks.named('jar', Jar).flatMap { it.archiveFile })
    into(layout.buildDirectory.dir('deliverables'))
}
```

`jar.archiveFile` is the archive output `Provider` of the `Jar` task. Do not replace it with a guessed path like `file('build/libs/app.jar')`, because the JAR name can vary by version, classifier, and plugin configuration, and a guessed path does not link to the JAR-producing task.

Configurations holding artifacts from project dependencies can also carry build dependencies through `FileCollection` when passed to task/file APIs properly; forcing a configuration into a list of raw files too early via `resolve()` can strip source-task relationships. This is why Gradle recommends passing file collections/`Provider`s directly into task inputs.

## 9. Inputs/Outputs, Task Graph, Up-to-Date, and Build Cache

Three concepts complement each other yet **are not identical**:

1. **Task graph:** Gradle determines which tasks must execute before and after one another. Output -> input `Provider` wiring can add implicit edges.
2. **Up-to-date checking:** Gradle compares inputs/outputs and execution history to decide whether a task's action must run again. `@Input`, `@InputFile`, and `@OutputFile` supply metadata for this.
3. **Build cache:** stores/reuses task outputs only when the task is eligible for caching and appropriately configured; **having `@OutputFile` alone does not automatically make a task served from local/remote build cache**.

Example:

- **First run:** `generateGreeting` creates the file, then `consumeGreeting` reads it.
- **Second run, inputs unchanged:** the producer remains a dependency yet can be `UP-TO-DATE`; the consumer in the example has no outputs so it still runs.
- **Change `messageText`:** the producer must update its output; the consumer must read the new file.
- **Delete the output file and run the consumer:** the producer is required to recreate the output.
- **Run `--dry-run`:** task actions do not execute, so that state cannot be used as proof the file has updated contents.

**Do not intentionally have two tasks write to the same output path.** Task outputs should be independent with a single clear owner. Overlapping outputs make up-to-date checks, caching, and implicit dependencies unreliable; Gradle can report validation problems or disable certain optimizations.

### 9.1. A Valid Graph Does Not Guarantee Valid Output

A producer can run in the right order yet fail to write the file to the declared location. In that case, the `@InputFile` consumer can report a missing file; adding `dependsOn` will not fix a misdeclared output. Make sure `@TaskAction` writes to the exact file returned by `outputFile.get().asFile` and updates it whenever inputs affecting the content change.

`@InputFile` requires the file to exist by default. If a file is genuinely optional, design the property type and skip/empty handling appropriately rather than silently swallowing exceptions to make the build look successful.

## 10. Common Errors and Fixes

| Symptom | Root Cause | Proper Fix |
| --- | --- | --- |
| Consumer reports input file does not exist | Only a path was declared; producer is not in the task graph. | Wire input from `producer.flatMap { it.outputFile }`. |
| Build succeeds only when invoking `generateGreeting consumeGreeting` manually in order | Consumer lacks dependency metadata. | Use output `Provider`; invoking `consumeGreeting` alone must work properly. |
| Gradle reports "implicit dependencies between tasks" | A task consumes another task's output without a declared/inferred dependency. | Use annotated task output + `Provider`; add an explicit task dependency if legacy APIs do not support wiring. |
| `@InputFile` added yet Gradle still does not run producer automatically | The annotation says the input is a file, not *who* creates it. | Switch from raw `File`/path to an output `Provider` with task provenance. |
| Calling `producer.get()` and extracting `File` at configuration | Realizes task / resolves value early, losing laziness and possibly provenance. | Wire `TaskProvider.flatMap` directly. |
| Using `providers.provider { file(...) }` expecting a task dependency | Independent new provider does not know the producer. | Obtain from the actual `@OutputFile` property. |
| Using `flatMap` with a getter returning `File` | `flatMap` callback must return a `Provider`. | For getters returning plain `File`, use `TaskProvider.map { it.file }` or modernize the output to `RegularFileProperty`. |
| Producer only has a `Provider<RegularFile>` getter computed via `map` | Gradle may not attach task origin to a derived output. | Prefer a directly annotated abstract `RegularFileProperty`. |
| Adding `mustRunAfter` yet producer does not run | Ordering rule does not add tasks to the graph. | Need an actual task dependency or output -> input wiring. |
| Added `dependsOn` yet consumer still reads stale file | Input not wired to the exact output property/file, or producer writes elsewhere. | Check paths and typed properties of both tasks. |
| Both tasks run yet output is wrong in parallel mode | Missing dependency edge or two tasks writing overlapping outputs. | Assign a single owner per output and wire the origin `Provider`. |
| Reading another task inside `doLast` fails configuration cache | Task action captures another task/project and lacks typed inputs. | Move data into `@InputFile`/`Property`, wired lazily during configuration. |

## 11. How to Inspect and Debug Implicit Dependencies

### 11.1. Inspecting the Task Graph

```bash
./gradlew consumeGreeting --dry-run --console=plain
```

Verify `generateGreeting` precedes `consumeGreeting`. If the producer is missing, inspect how `inputFile` and the output property are wired—do not just look at the file path. `--dry-run` does not verify outputs because actions are skipped.

### 11.2. First Run and Repeated Runs

```bash
./gradlew consumeGreeting --console=plain
./gradlew consumeGreeting --console=plain
```

On the first run, the producer must create the file. On the second run, the producer can be `UP-TO-DATE`. Seeing `generateGreeting UP-TO-DATE` means it is still a node in the graph. Use `--info` when you need up-to-date reasons or more detailed task execution diagnostics:

```bash
./gradlew consumeGreeting --info --console=plain
```

### 11.3. Changing Inputs and Observing

Change the producer's `messageText`; run the consumer again. The file must be regenerated and the consumer must read the new content. If it does not update, verify that every datum affecting the output is annotated with `@Input` or an appropriate input type and that the action writes to the exact `@OutputFile`.

### 11.4. When the Graph Has a Cycle

If `A` consumes `B`'s output while `B` also consumes `A`'s output, Gradle detects a **circular task dependency**. It cannot be fixed with `mustRunAfter` or by reordering task registrations. Redesign the data flow: separate independent outputs, split into stages, or remove unnecessary circular relationships.

## 12. Self-Check Exercises

**Exercise 1 — Predicting the Graph:** In section 5, run only `./gradlew consumeGreeting --dry-run`. Do you need to type `generateGreeting` on the command line? Why or why not?

**Exercise 2 — Anti-pattern:** Replace `inputFile.set(producer.flatMap { it.outputFile })` with `inputFile.set(layout.buildDirectory.file('generated/greeting.txt'))`. Predict what can happen on a fresh machine without the file yet and why matching paths are not enough.

**Exercise 3 — Rebuild:** Run the consumer once, run it a second time with no code edits, then a third time after changing `messageText`. Predict when the producer must execute its action and when it can be `UP-TO-DATE`. Distinguish a skipped action from a node absent from the graph.

**Exercise 4 — `map`/`flatMap`:** Fill in the blank to wire the output property properly:

```groovy
def producer = tasks.named('generateGreeting', GenerateGreeting)
def fileProvider = producer.________ { it.outputFile }
tasks.named('consumeGreeting', ConsumeGreeting) {
    inputFile.set(fileProvider)
}
```

Answer: `flatMap`, because `outputFile` is a `RegularFileProperty` (a `Provider`).

**Exercise 5 — Extension:** Add `copyGreeting` from section 8 and run only the copy task. Confirm Gradle automatically includes `generateGreeting` in the graph and creates the file in `build/copied`.

**Exercise 6 — Design:** One task generates JSON and another uploads JSON. Define `@OutputFile RegularFileProperty` on the producer, `@InputFile RegularFileProperty` on the consumer, and wire them via `Provider`. If the upload needs a secret, require the secret on the upload task without causing the JSON-generation task alone to fail when the secret is absent.

### Quick Questions

1. **Does `@InputFile` automatically infer the task that created the file from its path name?** No; origin metadata from an output `Provider`/file collection or another appropriate dependency declaration is required.
2. **Does `mustRunAfter` automatically add the producer to the graph?** No.
3. **Does `dependsOn` replace input/output metadata?** No; it primarily establishes a task relationship.
4. **When an output property is `RegularFileProperty`, should you use `map` or `flatMap` from `TaskProvider`?** Usually `flatMap`; `map` is for transforming plain values in a subsequent step.
5. **Why avoid calling `get()` on a `Provider` during configuration?** It can read values too early, realize tasks, and lose laziness/task provenance.
6. **Does a producer being `UP-TO-DATE` mean the consumer does not depend on the producer?** No; the producer can still be in the graph while its action is skipped.
7. **Does a task with an output automatically become build-cacheable?** Not necessarily; appropriate eligibility, annotations, and caching configuration/policy are required.

## 13. Official Documentation

- **Gradle — Configuring Tasks Lazily**, section *Working with task inputs and outputs*, implicit dependencies, `TaskProvider`/`flatMap`: https://docs.gradle.org/current/userguide/lazy_configuration.html
- **Gradle — Best Practices for Tasks**, especially *Avoid DependsOn*, *Wire lazy task outputs using map and flatMap*: https://docs.gradle.org/current/userguide/best_practices_tasks.html
- **Gradle — Implementing Custom Tasks**, annotated inputs/outputs, up-to-date checking: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- **Gradle — Configuration Cache Requirements**, wiring task inputs/outputs instead of reading another task in actions: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
- **Gradle — Incremental Build**, validation and up-to-date checking: https://docs.gradle.org/current/userguide/incremental_build.html
- **Gradle — Task Validation Problems**, *Implicit dependencies between tasks*: https://docs.gradle.org/current/userguide/validation_problems.html
- **Gradle — Controlling Task Execution**, distinguishing dependencies and ordering: https://docs.gradle.org/current/userguide/controlling_task_execution.html

**Key takeaway:** Implicit dependencies appear when Gradle **knows which task an output comes from** and the consumer **receives the `Provider`/file collection that retains that relationship**. Declare outputs/inputs using typed properties, wire `TaskProvider.flatMap`, and let Gradle build the task graph; do not rely on matching `File` paths or script declaration order.
