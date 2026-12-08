# Wiring Task Outputs to Another Task's Inputs to Infer Dependencies in Gradle

## 1. Lesson Objectives

In a Gradle build, a task that produces data (producer) is often wired to a task that uses that data (consumer). For example: generating source code then compiling it, generating documentation then packaging it, or building a JAR then copying it to a distribution directory.

Good practice is to **connect the producer's output directly to the consumer's input using Provider/Property**, so Gradle understands both *what data is used* and *which task must run first*. When the link carries producer metadata, Gradle can **infer the task dependency**; the consumer does not have to manually list `dependsOn(producer)` for every data source.

After this lesson, you will be able to:

1. Distinguish a raw file path from a Provider carrying **metadata of the file-producing task**.
2. Declare outputs with `@OutputFile`/`@OutputDirectory` and inputs with `@InputFile`/`@InputFiles`/`@InputDirectory`.
3. Wire `TaskProvider.flatMap { it.outputFile }` into `RegularFileProperty.set(...)`.
4. Observe `generateNote` automatically appearing when requesting only `readNote`.
5. Use `map` and `flatMap` with the right types, preserving laziness and avoiding early task realization.
6. Recognize cases where Gradle **does not infer dependencies** when using raw paths or breaking the Provider chain.
7. Understand impacts on the task graph, `--dry-run`, `UP-TO-DATE`, build cache, Configuration Cache, and parallel execution.
8. Know when `dependsOn`, `builtBy`, or another relationship is needed.

This lesson is about **Providers and lazy configuration** in Gradle. The goal is declaring data relationships accurately inside build logic rather than controlling execution order manually inside task actions.

## 2. The Nature of Inferred Task Dependencies

Suppose there are two tasks:

- `generateNote`: creates `build/generated/note.txt`.
- `readNote`: reads that same file to print its contents.

The needed work relationship is:

~~~text
Task generateNote
  @OutputFile outputFile
        |
        | Provider<RegularFile>, tied to producer generateNote
        v
Task readNote
  @InputFile inputFile
        |
        v
  @TaskAction reads the file
~~~

Gradle knows `readNote` needs the result produced by `generateNote`. When requesting only `readNote`, Gradle can automatically include `generateNote` in the task graph.

An **inferred dependency** is a dependency Gradle deduces from wiring **an output produced by another task** to **an input of a consuming task**, provided producer metadata is preserved in the Provider/FileCollection. It behaves like a mandatory work relationship: the producer is scheduled before the consumer.

For inference to work properly, three conditions must hold:

1. **Producer declares its output** with proper metadata (`@OutputFile`, `@OutputDirectory`, or `outputs.file/dir`).
2. **Consumer declares its corresponding input** (`@InputFile`, `@InputFiles`, `inputs.file/files`, etc.).
3. **The link preserves task origin**, e.g., consumer receives `TaskProvider.flatMap { it.outputFile }`, or a `ConfigurableFileCollection` receives a `TaskProvider`.

Merely having **two tasks mention the same file path** is insufficient to establish a reliable relationship: a string like `"build/generated/note.txt"` only states where the file lives, not *who creates it*.

### 2.1. Task Graph and Data Are Two Distinct Aspects

When writing:

~~~kotlin
tasks.named("readNote") {
    dependsOn("generateNote")
}
~~~

you say “run task `generateNote` before `readNote`.” Yet this statement alone **does not describe which file `readNote` consumes**. If the producer later changes its output location, the consumer may still read the old path.

When wiring the output Provider directly into the input Property, configuration explicitly states:

~~~text
consumer.inputFile = producer.outputFile
~~~

Gradle receives **data path, dependency, and input/output metadata** in a single relationship. This is the preferred style whenever a task consumes an artifact/file genuinely produced by another task.

### 2.2. Inferred Dependencies vs. `mustRunAfter`

`mustRunAfter(producer)` only constrains ordering **if both tasks are already in the graph**; running only the consumer does not automatically add the producer. `shouldRunAfter` is merely a soft preference. If the consumer requires the producer's data, use data wiring or `dependsOn`—never substitute ordering flags for a dependency.

## 3. Four Foundational API Types

| Component | Role | Example |
| --- | --- | --- |
| `Provider<T>` | Supplier of a value of type `T`, evaluated on demand | `providers.gradleProperty("message")` |
| `Property<T>` | Configurable Provider supporting assignment/`convention` | `message.set(provider)` |
| `RegularFileProperty` | Property referencing a single file via `RegularFile`; used for single-file input/output | `outputFile.set(layout.buildDirectory.file("..."))` |
| `DirectoryProperty` | Property referencing a directory | `outputDirectory.set(layout.buildDirectory.dir("..."))` |
| `ConfigurableFileCollection` | Collection of files/file trees accepting multiple sources, including tasks or Providers | `inputFiles.from(producer)` |
| `TaskProvider<T>` | Lazy reference to a task of type `T` | `tasks.register<GenerateNote>("generateNote")` |

`Provider` retains the **recipe for obtaining a value** and can carry task origin metadata. `Property.set(provider)` links the consumer to the source Provider instead of locking down a value too early.

`RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection` also help Gradle accurately fingerprint file inputs/outputs. They are not merely syntactic sugar for `java.io.File`.

### 3.1. `map` or `flatMap`?

- Use **`map`** when producing a plain value `U` from a value `T`. Example: `Provider<RegularFile>.map { it.asFile.name }` produces `Provider<String>`.
- Use **`flatMap`** when the lambda returns **another Provider**. Example: `TaskProvider<GenerateNote>.flatMap { it.outputFile }` produces `Provider<RegularFile>` while preserving the link to the task producing the file.

Correct example:

~~~kotlin
val producer: TaskProvider<GenerateNote> =
    tasks.register<GenerateNote>("generateNote")

val producedFile: Provider<RegularFile> =
    producer.flatMap { it.outputFile }
~~~

This is a **type-illustrative snippet**, not a standalone build script: task class `GenerateNote` must define the matching `outputFile`.

In real builds, you usually do not need a separate `producedFile` variable; you can write `inputFile.set(producer.flatMap { it.outputFile })` directly.

**Do not call `.get()` during configuration just to grab a path** if you can keep the Provider. `get()` forces immediate evaluation, can realize the task early, or can break the link Gradle uses to infer dependencies when converted into a raw `File`/string.

## 4. Runnable Example: Producer Writes File, Consumer Reads File

This is the core hands-on exercise. No Java sources or external plugins are needed. Use a valid Gradle Wrapper and Kotlin DSL on a Gradle version supporting the APIs below (Gradle 8.x/9.x).

Structure:

~~~text
task-wiring-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.properties
        └── gradle-wrapper.jar
~~~

If there is no Wrapper yet, generate it from a project-approved Gradle installation and commit the Wrapper files following standard practice.

### 4.1. `settings.gradle.kts`

~~~kotlin
rootProject.name = "task-wiring-demo"
~~~

### 4.2. `build.gradle.kts` — Complete Program

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    base
}

// Producer: accepts a string, writes to a file.
abstract class GenerateNote : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(message.get() + "\n", Charsets.UTF_8)
        println("GENERATE:" + file.name)
    }
}

// Consumer: reads the file created by the producer.
abstract class ReadNote : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val inputFile: RegularFileProperty

    @TaskAction
    fun read() {
        val text = inputFile.get().asFile
            .readText(Charsets.UTF_8)
            .trimEnd()
        println("CONSUME:" + text)
    }
}

// TaskProvider keeps the producer lazy.
val generateNote = tasks.register<GenerateNote>("generateNote") {
    message.set(
        providers.gradleProperty("noteText")
            .orElse("Xin chao Gradle")
    )
    outputFile.set(layout.buildDirectory.file("generated/note.txt"))
}

// No dependsOn declared.
// Consumer's input receives the Provider of the producer's output.
tasks.register<ReadNote>("readNote") {
    inputFile.set(generateNote.flatMap { it.outputFile })
}
~~~

**Line to read closely:** the final `inputFile.set(generateNote.flatMap { it.outputFile })` is the **producer → consumer wiring point**. It both supplies the file location and preserves the link to `generateNote`. From this, Gradle can add the producer to the plan when the user requests the consumer.

Across the two task classes:

- `@get:Input` declares `message` as an input affecting the generated file's content.
- `@get:OutputFile` declares the file produced by the producer via `RegularFileProperty`.
- `@get:InputFile` declares the file needed by the consumer via `RegularFileProperty`.
- `@get:PathSensitive(PathSensitivity.NONE)` states file processing cares only about content, not filename/path, when determining results.
- `@TaskAction` defines the task's actual work.
- `layout.buildDirectory.file(...)` creates a Provider for a file inside the build directory rather than concatenating path strings.
- `providers.gradleProperty("noteText").orElse(...)` is a lazy configuration source; overridable with `-PnoteText=...`.

Specifically: `file.writeText(...)` and `inputFile.get().asFile.readText(...)` are in **task actions**. By that time, Gradle has already scheduled the producer to run before the consumer. Calling `.get()` here is intentional because the tasks need concrete `File` instances to read/write.

### 4.3. First Run

macOS/Linux:

~~~bash
./gradlew -q clean readNote
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q clean readNote
~~~

The `base` plugin provides the `clean` task, clearing previous run outputs for demonstration. The two lines printed by the example tasks:

~~~text
GENERATE:note.txt
CONSUME:Xin chao Gradle
~~~

Gradle automatically executes `generateNote` **even though the CLI command only named `readNote`** (besides `clean`). Without the provider wiring in the consumer, relying solely on matching path names cannot guarantee the producer is in the graph.

### 4.4. Observing the Task Graph Without Running Task Actions

~~~bash
./gradlew readNote --dry-run --console=plain
~~~

Gradle's output normally includes lines equivalent to:

~~~text
:generateNote SKIPPED
:readNote SKIPPED
~~~

In `--dry-run`, actions do not actually run; `SKIPPED` in simulation does not mean a task failed or inputs were missing. The key point is that **`:generateNote` is in the graph and ordered before `:readNote`**, even though you never invoked `generateNote` on the CLI.

PowerShell command:

~~~powershell
.\gradlew.bat readNote --dry-run --console=plain
~~~

### 4.5. Changing Input, Observing the Producer Redo Work

~~~bash
./gradlew -q readNote -PnoteText="Hello build"
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q readNote '-PnoteText=Hello build'
~~~

Lines printed by the tasks when content changes compared to the most recent build:

~~~text
GENERATE:note.txt
CONSUME:Hello build
~~~

Because `message` is declared as `@Input`, Gradle detects the changed input and reruns the producer. Because the producer declares `@OutputFile`, Gradle can also verify the output on the next run and mark it `UP-TO-DATE` when appropriate.

On a second run **with the same `noteText`**, the producer may omit `GENERATE` because it is `UP-TO-DATE`; the consumer in this example declares no outputs, so its action still runs. That does not change the dependency in the graph.

## 5. Analyzing the Most Important Wiring Line

~~~kotlin
val generateNote = tasks.register<GenerateNote>("generateNote") {
    outputFile.set(layout.buildDirectory.file("generated/note.txt"))
}

tasks.register<ReadNote>("readNote") {
    inputFile.set(generateNote.flatMap { it.outputFile })
}
~~~

This snippet is **an excerpt from the full example in section 4** and cannot run standalone without the two task classes.

Step-by-step explanation:

1. `tasks.register<GenerateNote>` lazily registers the producer; the result is `TaskProvider<GenerateNote>`.
2. Producer has `outputFile: RegularFileProperty` annotated with `@OutputFile`, telling Gradle this is an official task output.
3. `generateNote.flatMap { it.outputFile }` creates a file Provider that **retains provenance** (information that it is produced by `generateNote`).
4. `ReadNote.inputFile.set(...)` wires that Provider to `@InputFile`.
5. When `readNote` is needed, Gradle sees the input requires a file from the producer and builds a graph placing `generateNote` before `readNote`.

Modeling it this way handles **both path and ordering**. If the output changes:

~~~kotlin
outputFile.set(layout.buildDirectory.file("reports/generated-note.txt"))
~~~

the consumer still receives the new file via the Provider without manually editing paths in two places.

### 5.1. Why Do `@OutputFile` and `@InputFile` Matter?

Annotations provide official metadata so Gradle can:

- Determine expected path kind (file vs. directory).
- Perform validation when inputs are missing or outputs have the wrong type.
- Track inputs/outputs to evaluate `UP-TO-DATE`.
- Support build caching when tasks/configurations are eligible.
- Inspect producer–consumer relationships and detect missing dependencies.

For a required input file, if the consumer's turn arrives and the file does not exist, Gradle can report a validation error before entering the task action. Do not treat this error like an ordinary `FileNotFoundException` and hide it with `try/catch`.

### 5.2. Why Avoid Reading Files During Configuration?

Conceptually broken snippet:

~~~kotlin
// Illustrating the error, not runnable in the demo project.
val noteTextNow = generateNote.get()
    .outputFile.get().asFile.readText()
~~~

At configuration time, the producer has not run yet. `readText()` can fail because the file does not exist; calling `.get()` also forces early task realization and value retrieval.

Similarly, if you extract a `File` from the producer and hand a bare path to the consumer, Gradle can lose metadata indicating which task must create the file. For task data, **keeping the Provider until the action actually needs the value** is far safer.

## 6. Incorrect Wiring Patterns and Real-World Impact

### 6.1. Wrong: Consumer Holds Only the Same Path

With `ReadNote` from section 4, writing:

~~~kotlin
tasks.register<ReadNote>("readNoteWithoutLink") {
    // Only a Provider for a file location,
    // not attached to the TaskProvider creating the file.
    inputFile.set(layout.buildDirectory.file("generated/note.txt"))
}
~~~

The consumer knows the path, yet this path does not tell Gradle that `generateNote` is the producer. When calling only `readNoteWithoutLink`, Gradle has no basis from that link to add `generateNote`; if the file has not been generated yet, `@InputFile` validation can report a missing file.

Even if the file happens to exist from an older build, `readNoteWithoutLink` still fails to represent the dependency for a fresh build. If two tasks run concurrently across branches without data relationships, the build can hit race conditions or Gradle can report an **implicit dependency** error.

**Fix:** pass `generateNote.flatMap { it.outputFile }` instead of creating an independent Provider from the same path string.

### 6.2. Wrong: Extracting `File` from Producer Too Early

A common pattern in legacy build logic:

~~~kotlin
// Illustrating what not to do:
val rawFile = generateNote.get().outputFile.get().asFile

tasks.register<ReadNote>("readRawFile") {
    inputFile.set(rawFile)
}
~~~

`rawFile` is a `java.io.File`: it keeps the path while dropping full `TaskProvider` metadata. Calling `generateNote.get()` also realizes the task during configuration and undermines configuration avoidance.

**Fix:** keep the lazy wiring:

~~~kotlin
tasks.register<ReadNote>("readViaProvider") {
    inputFile.set(generateNote.flatMap { it.outputFile })
}
~~~

### 6.3. Wrong: Wrapping Task Output in an Independent Provider

~~~kotlin
// Antipattern, for explanation only:
val disconnected = providers.provider {
    generateNote.get().outputFile.get()
}
~~~

`providers.provider { ... }` may defer value computation, but this Provider does not automatically carry metadata stating `generateNote` creates the file. Not every lazy Provider implies a task dependency.

**Fix:** obtain the Provider directly from the `TaskProvider` via `flatMap`, or via a `FileCollection` API carrying producer task metadata.

### 6.4. Wrong: Using `mustRunAfter` Instead of a Dependency

~~~kotlin
tasks.named("readNote") {
    mustRunAfter("generateNote")
}
~~~

If running only `readNote`, this constraint **does not cause `generateNote` to be selected**. When the consumer needs the file produced by the producer, this is not sufficient.

Once output→input wiring is in place, Gradle creates the dependency automatically and there is no need to add `mustRunAfter` for the same relationship.

## 7. Using `@OutputDirectory` and `@InputFiles` for Multiple Files

A task might generate an entire documentation directory while a consumer needs all files inside it. In that case:

- Producer declares `@OutputDirectory` with `DirectoryProperty`.
- Consumer declares `@InputFiles` with `ConfigurableFileCollection`, or `@InputDirectory` with `DirectoryProperty` if consuming an entire directory as one input.
- Producer/consumer are wired via a Provider or TaskProvider.

**Task class code sample** (supplemental illustrative fragment, not a standalone `build.gradle.kts`):

~~~kotlin
abstract class GenerateDocs : DefaultTask() {
    @get:OutputDirectory
    abstract val docsDir: DirectoryProperty

    @TaskAction
    fun run() {
        val folder = docsDir.get().asFile
        folder.mkdirs()
        folder.resolve("index.txt").writeText("Documentation\n")
    }
}

abstract class PackageDocs : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sources: ConfigurableFileCollection

    @TaskAction
    fun run() {
        println("Source files: " + sources.files.size)
    }
}

val generateDocs = tasks.register<GenerateDocs>("generateDocs") {
    docsDir.set(layout.buildDirectory.dir("generated/docs"))
}

tasks.register<PackageDocs>("packageDocs") {
    sources.from(generateDocs.flatMap { it.docsDir })
}
~~~

Types need imports from `org.gradle.api`, `org.gradle.api.file`, and `org.gradle.api.tasks`, similar to the main example. In a complete Kotlin DSL script, use these imports:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
~~~

With `sources.from(generateDocs.flatMap { it.docsDir })`, Gradle preserves producer metadata and schedules `generateDocs` into `packageDocs`'s graph.

**Problem accuracy note:** `PackageDocs` in the example only inspects file count without creating an archive. To produce a real artifact, use a `Zip` or `Copy` task with clear inputs/outputs instead of writing into an undeclared shared directory.

### 7.1. Using `TaskProvider` Directly with `Copy`/`Zip`

Many Gradle APIs such as `CopySpec.from(...)` can accept a task/task provider and convert it into a `FileCollection` based on **that task's outputs**.

Example in a project applying the Java plugin:

~~~kotlin
plugins {
    java
}

val jarProducer = tasks.named<Jar>("jar")

tasks.register<Copy>("stageJar") {
    from(jarProducer.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("distribution"))
}
~~~

When running `./gradlew stageJar`, Gradle can include `jar` in the graph because `from(...)` accepts the Jar output Provider. This continues to work if the JAR filename or `jar` destination directory changes in configuration.

A variant supported by many `FileCollection`/`CopySpec` APIs is `from(jarProducer)` to consume all task outputs. However, if a task has multiple outputs and the consumer needs only one artifact, prefer **the specific output Provider** (`archiveFile`) for clarity.

Command to inspect the graph:

~~~bash
./gradlew stageJar --dry-run --console=plain
~~~

Because the Java plugin can pull in `classes`, `compileJava`, and `processResources` into `jar`'s dependency path, the actual task graph can include more than just `jar` and `stageJar`. Do not assume all of them execute actions; tasks without sources may be `NO-SOURCE`.

### 7.2. Avoid Sharing One Output Directory Across Multiple Producers

Two independent tasks both writing into `build/generated` can conflict when Gradle fingerprints outputs, runs in parallel, or cleans the build. Assign each task a distinct output file/directory, such as `build/generated/generatorA` and `build/generated/generatorB`.

Separate output paths let Gradle know who owns what data and determine `UP-TO-DATE` status accurately. If a consumer needs results from multiple producers, add multiple Providers to a `ConfigurableFileCollection`.

## 8. Relationship with `map`, `flatMap`, and Derived Values

### 8.1. `map` Transforms Values While Staying Lazy

Example:

~~~kotlin
val producedName: Provider<String> =
    generateNote.flatMap { it.outputFile }
        .map { it.asFile.name }
~~~

`flatMap` obtains the output Provider from the task, and `map` converts `RegularFile` into a filename `String`. The Provider chain can still preserve dependency metadata when wired properly. However, **a String filename alone** is not a file input for Gradle to validate contents; to consume a file, prefer wiring directly to `RegularFileProperty`.

### 8.2. When Consumer Needs File Contents as `@Input`

In special cases, a consumer may declare a `Property<String>` input and receive content computed from the producer's file:

~~~kotlin
// Illustrative snippet: consumer has inputContent: Property<String>.
inputContent.set(
    generateNote.flatMap { it.outputFile }
        .map { file -> file.asFile.readText(Charsets.UTF_8) }
)
~~~

This wiring defers reading the file until the Provider is resolved and retains the producer dependency. Nonetheless, if you genuinely need to process a **file** rather than a pre-read string, `@InputFile RegularFileProperty` is a cleaner and easier-to-verify design.

Do not place `readText()` directly in configuration or inside a `TaskProvider.map { it.outputFile.get().asFile.readText() }` lambda; it can read prematurely before the producer has generated its output.

### 8.3. Directly Annotated Outputs Are Easier to Track

Gradle recommends tasks declare outputs via a **directly annotated abstract Property**:

~~~kotlin
@get:OutputFile
abstract val outputFile: RegularFileProperty
~~~

A getter merely returning a `Provider<RegularFile>` **created via `map` from another property** can lose task dependency metadata if misused. Do not equate an arbitrary derived Provider with an officially declared task output property.

For new task code, using `RegularFileProperty` or `DirectoryProperty` with explicit input/output annotations is far stronger than writing ad-hoc derived getters or wrapping outputs in standalone closures.

## 9. When Do You Need `dependsOn` or `builtBy`?

**Prefer output→input wiring** when the consumer truly consumes data produced by the producer. However, not every dependency is expressed via files:

- **Lifecycle/aggregate tasks**: `checkAll` runs multiple verification tasks without sharing a common input file. `dependsOn(...)` is appropriate.
- **Environment-setup tasks**: a task preparing execution preconditions outside output files may need an explicit dependency if no data provider exists.
- **Legacy APIs/plugins not exposing outputs via typed Providers**: may require explicit dependencies, or updating the plugin to expose proper task outputs.
- **A `FileCollection` built from specialized sources**: can use `builtBy(taskProvider)` to attach producer origin where appropriate.

Lifecycle task example:

~~~kotlin
val docs = tasks.register("verifyDocs") {
    doLast { println("docs checked") }
}
val tests = tasks.register("verifyTests") {
    doLast { println("tests checked") }
}

tasks.register("verifyAll") {
    dependsOn(docs, tests)
}
~~~

Here `verifyAll` simply aggregates work with no shared output file; `dependsOn` accurately expresses intent. The example makes no claim about ordering between `verifyDocs` and `verifyTests`, as they are independent dependencies.

### 9.1. `builtBy` Attaches a Producer to a `FileCollection`

In Gradle APIs, `ConfigurableFileCollection.builtBy(...)` can declare which task builds the collection. Conceptual example:

~~~kotlin
val generatedFiles = objects.fileCollection()
generatedFiles.from(layout.buildDirectory.file("generated/note.txt"))
generatedFiles.builtBy(generateNote)
~~~

This is an **additional configuration fragment**, assuming `generateNote` exists as in section 4. When a task uses `generatedFiles` as an input through a compatible API, the collection carries the producer's `builtBy` relationship.

Use this carefully because you are maintaining **the file path** and **the producing task** separately. Whenever possible, passing `generateNote.flatMap { it.outputFile }` directly is clearer and less prone to the two pieces drifting out of sync.

### 9.2. Do Not Confuse Producer Dependencies with Ordering

| Need | Suitable Tool | Adds Task to Graph? |
| --- | --- | --- |
| Consumer needs producer's output | Output Provider → input; inferred dependency | Yes |
| Aggregate task must run child tasks | `dependsOn` | Yes |
| Only need A before B if both are selected | `mustRunAfter` | No |
| Only prefer A before B when feasible | `shouldRunAfter` | No |
| Need cleanup to run after a task | `finalizedBy` | Yes, per finalizer rules |

Choose relationships based on **the nature of the work**; do not use soft ordering constraints to patch missing input/output dependencies.

## 10. Why Does This Wiring Help Incremental Builds and the Build Cache?

When Gradle knows a task's inputs and outputs, it can compute fingerprints and decide whether a task needs to run its action again.

In the `GenerateNote` example:

- `message: Property<String>` is `@Input`: changing `-PnoteText=...` can trigger the producer to re-run.
- `outputFile: RegularFileProperty` is `@OutputFile`: Gradle tracks the output file.
- If inputs and output are unchanged from the previous build, the producer can be **`UP-TO-DATE`**.
- If the output is deleted, Gradle can regenerate it when the producer is required as a consumer's dependency.
- If a project defines a cacheable task and configures a valid build cache, Gradle can even show **`FROM-CACHE`** when restoring outputs.

**Being in the graph does not mean the action will definitely execute.** A producer remains a required dependency even if its action does not need to run this time because its output is already valid.

Also distinguish:

- **UP-TO-DATE:** Gradle sees the task result in the current environment matches known inputs/outputs.
- **FROM-CACHE:** Gradle can restore the task output from the build cache if the task is cacheable and a valid cache entry exists.
- **NO-SOURCE:** a task with source-type inputs has no matching source files to process.
- **SKIPPED:** task action was skipped due to a condition or dry-run.

The two-task main example demonstrates **inferred dependencies and up-to-date checks**; do not assume a custom task is stored in the build cache merely by having input/output annotations. Cacheability can require `@CacheableTask` as well as meeting output determinism/reproducibility criteria.

## 11. Configuration Cache Compatibility

**Configuration Cache** stores configuration results so they can be reused across compatible runs. Providers and `TaskProvider`s help task declarations avoid premature project-state reads and prepare builds better for caching.

In the section 4 example:

~~~kotlin
tasks.register<ReadNote>("readNote") {
    inputFile.set(generateNote.flatMap { it.outputFile })
}
~~~

The consumer action reads only **its own** `inputFile`, without directly accessing `Project` or the producer's `TaskProvider` inside the action. This structure aligns with Gradle's guidance for writing Configuration Cache–compatible tasks.

Pattern to avoid:

~~~kotlin
// Antipattern: illustrative only, do not put in the example script.
tasks.register("unsafeConsumer") {
    doLast {
        val file = generateNote.get().outputFile.get().asFile
        println(file.readText())
    }
}
~~~

The action captures an external `TaskProvider` reference and reads another task's property at execution time. That access pattern is incompatible with Configuration Cache requirements and can prevent Gradle from serializing task state.

**Correct approach:** declare inputs on the consumer, wire Providers during configuration, and read only the consumer's own inputs inside the action.

You can test:

~~~bash
./gradlew readNote --configuration-cache
./gradlew readNote --configuration-cache
~~~

When the environment and build logic are compatible, the second run can **reuse the configuration cache**. However, two runs can still differ in task `UP-TO-DATE` status; do not infer cache behavior solely from whether an action prints output. Check the Configuration Cache status messages directly.

## 12. Multi-Project Builds and Plugin Tasks

In a multi-project build, producer and consumer may live in two different modules. The core principle stays the same: the consumer needs **a Provider of the output published by the producer**, not just a path string reaching into another module's build directory.

Conceptual example:

~~~text
:generator:generateSources
          |
          | @OutputDirectory / DirectoryProperty
          v
:app:compileGenerated
          |
          | @InputFiles
          v
       compile
~~~

Exact configuration depends on how plugins construct tasks/source sets and how projects exchange artifacts. Avoid relying on `project(":generator").buildDir` or concatenating `"../generator/build/..."` while hoping the task graph automatically figures out the producer.

For **cross-project** relationships—especially when one module supplies libraries/artifacts to another—Gradle provides **project dependencies**, configurations, and outgoing variants. These are usually more appropriate than directly reaching across to another project's task paths. For simple same-project cases, wiring a `TaskProvider` as in section 4 suffices.

## 13. Inspecting the Task Graph and Validating Errors

### 13.1. Which Commands to Run?

Run via the Gradle Wrapper in the right project:

~~~bash
./gradlew readNote --dry-run --console=plain
./gradlew readNote --info --console=plain
./gradlew help --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat readNote --dry-run --console=plain
.\gradlew.bat readNote --info --console=plain
.\gradlew.bat help --console=plain
~~~

- `--dry-run`: inspect scheduled tasks and constraint order without running task actions.
- `--info`: inspect extra details on why tasks ran, were skipped, or were `UP-TO-DATE`.
- `help`: verify scripts configure/compile cleanly, though it does not prove data wiring is correct.

Note that `--dry-run` may still execute required configuration logic. Do not put side effects in configuration assuming dry-run leaves the environment untouched.

### 13.2. A Diagnostic Checklist

1. Does the producer have an **official output definition** via annotations/runtime APIs?
2. Is the output a `RegularFileProperty`/`DirectoryProperty`, or just a raw string/path?
3. Does the consumer have a **matching input** with the right type?
4. Does the link use `producer.flatMap { it.outputProperty }` or a `FileCollection` with provenance?
5. Are `get()`, `asFile`, or `absolutePath` called too early, dropping task metadata?
6. Is a standalone `providers.provider { ... }` used without producer linkage?
7. Does the producer task appear in `--dry-run` when running **only the consumer**?
8. If the producer is in the graph yet its action did not run, was its state `UP-TO-DATE` or `FROM-CACHE`?
9. If the consumer reports a missing input file, is the producer output at the right path and actually created?
10. If parallel execution fails, are multiple tasks writing to a shared output path or is a wiring link broken?

### 13.3. Gradle Reports an Implicit Dependency Error

Typical scenario: a consumer reads a file actually generated by a producer, yet configuration only passes a `File` or path without producer metadata. Gradle may warn or fail validation with **implicit dependencies between tasks**, especially when both tasks appear in the graph without a proper relationship.

Fix steps:

1. Replace the raw path input with a directly annotated output Provider: `producer.flatMap { it.outputFile }`.
2. If the consumer API accepts a `TaskProvider`/`FileCollection`, pass the producer directly in a way supported by that API.
3. If an older task/plugin does not support output wiring, declare an explicit dependency and verify the consumer reads the right output; consider updating the plugin to expose proper output properties.

Do not merely add `mustRunAfter` and consider the error solved: it will not pull the producer into the graph when the consumer is requested alone.

## 14. Quick Comparison Table: Good, Poor, and Conditional Patterns

| Wiring Pattern | Carries Producer Metadata? | Recommendation |
| --- | --- | --- |
| `inputFile.set(producer.flatMap { it.outputFile })` | Yes, when output property is properly declared | **Preferred for a single file** |
| `sources.from(producer.flatMap { it.outputDir })` | Yes, with a proper output directory | **Preferred for multiple files** |
| `from(tasks.named<Jar>("jar").flatMap { it.archiveFile })` | Yes | Good for `Copy`/`Zip` tasks needing one artifact |
| `from(taskProvider)` in APIs supporting task outputs | Yes, per the API's `FileCollection` support | Good when wanting all outputs |
| `inputFile.set(layout.buildDirectory.file("..."))` | Does not know which task creates the file | Use only if the file is an independent input needing no producer |
| `inputFile.set(producer.get().outputFile.get().asFile)` | Risks losing dependency and causes early realization | Avoid |
| `providers.provider { producer.get().outputFile.get() }` | Does not carry producer provenance | Avoid for task wiring |
| `consumer.dependsOn(producer)` | Yes, as explicit work relationship | Use when not expressible via input/output or for lifecycle tasks |
| `consumer.mustRunAfter(producer)` | Does not add producer to graph | Use only when no need to pull task into graph |

**Design principle:** declare *data* first, let Gradle infer *order*. Write explicit dependencies when the work inherently has no modelable data output.

## 15. Self-Check Exercises

### Exercise 1: Run Only the Consumer

With the complete example in section 4, run:

~~~bash
./gradlew -q clean readNote
~~~

Question: do we need to add `dependsOn("generateNote")` inside `readNote`?

**Answer:** No. `inputFile.set(generateNote.flatMap { it.outputFile })` already connects the producer's output to the consumer's input; Gradle infers the dependency.

### Exercise 2: Break the Link

Change the wiring line in `readNote`:

~~~kotlin
inputFile.set(layout.buildDirectory.file("generated/note.txt"))
~~~

Question: is running only `readNote` guaranteed to generate a new `note.txt` when the file does not exist yet?

**Answer:** No. This Provider only describes a path. Since `generateNote` is not in the graph, the required input can fail validation because the file is missing.

### Exercise 3: `map` or `flatMap`?

A producer `TaskProvider` has an output `RegularFileProperty`, and you need a file Provider. What do you write?

**Answer:** `producer.flatMap { it.outputFile }`, because `it.outputFile` is already a Provider/Property. If you want the filename string from that file Provider, chain `.map { it.asFile.name }`.

### Exercise 4: Producer `UP-TO-DATE`

Run twice with the same input content. On the second run, `GENERATE` is not printed. Has the inferred dependency disappeared?

**Answer:** No. The producer can still be in the graph while its action is skipped as `UP-TO-DATE`. Use `--dry-run` or task logs to distinguish the graph from execution status.

### Exercise 5: Two Tasks Reading/Writing the Same Path Without Provider Wiring

A producer and consumer both use `"build/generated/data.txt"`; when run together they happen to succeed. Why is this still risky?

**Answer:** Matching paths do not declare a dependency. Running the consumer alone or changing parallel scheduling can catch the producer before it runs; Gradle may also flag **implicit dependency validation**. Wire the proper output Provider or declare a meaningful dependency.

### Exercise 6: When Is `dependsOn` Needed?

Task `verifyAll` simply groups `lint`, `unitTest`, and `integrationTest`, reading no files from them. What should you use?

**Answer:** `dependsOn(...)` is suitable for lifecycle/aggregate tasks. Do not invent fake input files just to avoid `dependsOn`.

## 16. Important Practices for Real Projects

- **Declare outputs accurately:** use `@OutputFile` for output files and `@OutputDirectory` for output directories; avoid multiple tasks sharing ownership of one large directory if separable.
- **Declare inputs accurately:** use `@InputFile`/`@InputFiles` for input files and `@Input` for configuration data affecting results.
- **Preserve Provider chains:** use `set`, `from`, `flatMap`, `map` with the right types; defer `.get()` until the task action performs I/O.
- **Do not read `Project` or another `TaskProvider` inside actions:** wire data during configuration so each task works only with its own inputs; this supports Configuration Cache.
- **Do not rely on accidental observed ordering:** unconstrained tasks can change order or execute in parallel.
- **Do not assume a task in the graph always runs its action:** account for `UP-TO-DATE`, `NO-SOURCE`, `FROM-CACHE`, and `SKIPPED`.
- **Do not hardcode paths to another task's outputs:** if a producer renames/moves its artifact, consumers should follow automatically via Providers.
- **Verify with the Wrapper and dry-run:** ensure the producer indeed appears when requesting only the consumer.
- **Never put secrets in demo outputs/logs:** when handling sensitive data, use appropriate secret mechanisms and avoid logging property values.

When designing a new task, a helpful question is: **“What data does this consumer genuinely need, and who owns that output?”** If expressible via producer and consumer Properties, Gradle gains richer information for scheduling, validation, and build optimization.

## 17. Official Documentation

1. Gradle – Incremental Build, *Inferred task dependencies* and *Input/Output validation*: https://docs.gradle.org/current/userguide/incremental_build.html
2. Gradle – Best Practices for Tasks, *Wire lazy task outputs using map and flatMap*: https://docs.gradle.org/current/userguide/best_practices_tasks.html
3. Gradle – Lazy Configuration, Provider API: https://docs.gradle.org/current/userguide/lazy_configuration.html
4. Gradle – Validation Problems, *Implicit dependencies between tasks*: https://docs.gradle.org/current/userguide/validation_problems.html
5. Gradle – Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
6. Gradle – Controlling Task Execution: https://docs.gradle.org/current/userguide/controlling_task_execution.html
7. Gradle Provider API: https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html

`current` pages always track the latest documentation release. When a repository uses a specific Gradle Wrapper version, cross-check the documentation matching the repository's Wrapper and plugins. The core rules of declaring inputs/outputs and preserving producer task metadata remain foundational for avoiding missing implicit dependencies.
