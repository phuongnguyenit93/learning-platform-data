# Implicit Dependencies via Output Files and the Risks of Missing Declarations

In Gradle, one task often produces a file that another task needs to read. For example, the first task generates a normalized configuration file, while the second task packages that file into an artifact. The two tasks have a data dependency: the reading task can only run properly after the file-producing task finishes.

Gradle can automatically infer this relationship when the output of the earlier task is passed into the input of the later task via a provider that retains producer information. This is an **implicit task dependency**. This mechanism lets the task graph reflect data flow without manually declaring `dependsOn` everywhere.

If only a plain file path is passed, Gradle may know which file the later task reads without knowing which task produces that file. When the producer declaration is missing, the task graph may omit the file-producing task, execution order may be wrong, or Gradle may use a stale leftover file. Therefore, you need to understand the difference between a file path, a task output, and a provider carrying dependency metadata.

## 1. What Is a Task Dependency?

A task dependency describes that one task needs another task to finish before it can execute. If the `packageData` task needs a file produced by `generateData`, the task graph must express:

```mermaid
flowchart LR
    A[generateData] --> B[packageData]
```

When a user requests running `packageData`, Gradle must place `generateData` in the task graph and run it first. If only `packageData` is in the graph, the input file may not exist yet or may be data from an old build.

Gradle can recognize dependencies in two common ways:

- **Explicit declaration:** using `dependsOn` to state that this task depends on another task.
- **Implicit declaration via data:** passing the output provider of the data-producing task into the input of the data-consuming task. Gradle recognizes which task produces that provider and automatically adds the corresponding dependency.

Both ways can establish a before-and-after relationship in the task graph. Declaring via data also describes which file flows from producer to consumer, making build logic clearer.

## 2. Distinguishing a File Path from a Task Output

A path like `build/generated/data.json` only indicates a file location. By itself, the path does not say which task creates that file, when it is created, or which data determines its contents.

In Gradle, task outputs are published through output properties such as `@OutputFile`, `@OutputDirectory`, `outputs.file(...)`, or `outputs.dir(...)`. When another task receives a provider of that output property as an input, Gradle can preserve the producer-consumer relationship.

Examples of concepts:

| Value | What Gradle knows |
|---|---|
| `file('build/generated/data.json')` | A file location. Does not by itself identify which task creates the file. |
| `layout.buildDirectory.file('generated/data.json')` | A provider describing a file location under the build directory. It does not by itself identify the producer task. |
| `producer.flatMap { it.outputFile }` | A provider obtained from the producer task's output property; producer dependency metadata is preserved so the consumer can inherit it. |
| `inputs.file(provider)` or `@InputFile` | Declares a file as an input of the consumer. If the provider carries producer metadata, Gradle can infer the task dependency. |

The key point is that **pointing to the same file does not mean two tasks are wired together**. Gradle needs to know both which task's input/output the file belongs to and that the connection is expressed using an appropriate provider or dependency.

## 3. Example: Wiring an Output Provider to Another Task's Input

A clean approach is defining task types with input/output properties. The example below uses Groovy DSL with illustrative task types directly in the build script. For shared builds, task types can be placed in a convention plugin or separate build logic.

```groovy
abstract class GenerateGreetingTask extends DefaultTask {
    @Input
    abstract Property<String> getGreeting()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.setText(greeting.get(), 'UTF-8')
    }
}

abstract class ReadGreetingTask extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void readGreeting() {
        def source = inputFile.get().asFile
        logger.lifecycle(source.getText('UTF-8'))
    }
}

def generator = tasks.register('generateGreeting', GenerateGreetingTask) {
    greeting.set('Hello from Gradle')
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}

tasks.register('readGreeting', ReadGreetingTask) {
    inputFile.set(generator.flatMap { it.outputFile })
}
```

In this example:

1. `GenerateGreetingTask` declares `outputFile` as `@OutputFile`.
2. `ReadGreetingTask` declares `inputFile` as `@InputFile`.
3. `generator` is the `TaskProvider` of the `generateGreeting` task.
4. `generator.flatMap { it.outputFile }` retrieves the output property from the producer task while preserving the provider relationship.
5. `inputFile.set(...)` wires that output provider to the consumer's input.

When running:

```bash
./gradlew readGreeting
```

Gradle recognizes that `readGreeting` needs the output of `generateGreeting`, so it automatically brings the producer into the task graph and executes the producer before the consumer. There is no need to add `dependsOn('generateGreeting')` for this data relationship.

```mermaid
flowchart TD
    A[generateGreeting task] -->|outputFile provider| B[readGreeting inputFile]
    B --> C[read generated text]
```

This is a major advantage of task providers and property providers: they describe not only the location of data, but also the source that produces the data.

## 4. Risks of Passing Only a File Path

Consider a simpler example where two tasks share the same path:

```groovy
def generatedFile = layout.buildDirectory.file('generated/message.txt')

tasks.register('generateMessage') {
    outputs.file(generatedFile)

    doLast {
        def target = generatedFile.get().asFile
        target.parentFile.mkdirs()
        target.setText('generated content', 'UTF-8')
    }
}

tasks.register('consumeMessage') {
    inputs.file(generatedFile)

    doLast {
        def source = generatedFile.get().asFile
        logger.lifecycle(source.getText('UTF-8'))
    }
}
```

Both tasks declare the same file location, yet `generatedFile` is merely a location provider created by `layout.buildDirectory.file(...)`. It is not an output property provider obtained from `generateMessage`. Therefore, Gradle has no implicit producer-consumer relationship merely from two declarations referencing the same path.

If a user runs alone:

```bash
./gradlew consumeMessage
```

the `generateMessage` task may not be included in the task graph. On a machine that has previously run the generator, the old file may still exist so the consumer still runs and gives the illusion of a working build. On clean CI or after `clean`, the file does not exist and the consumer fails.

This is a hard-to-detect bug because results depend on leftover workspace state. A build succeeding on a personal machine does not prove the task graph has declared all dependencies.

## 5. How to Fix When Using Plain File Paths

If you cannot wire an output provider directly yet, declare an explicit dependency while still declaring the consumer's input file:

```groovy
def generatedFile = layout.buildDirectory.file('generated/message.txt')

def generator = tasks.register('generateMessage') {
    outputs.file(generatedFile)

    doLast {
        def target = generatedFile.get().asFile
        target.parentFile.mkdirs()
        target.setText('generated content', 'UTF-8')
    }
}

tasks.register('consumeMessage') {
    dependsOn(generator)
    inputs.file(generatedFile)

    doLast {
        logger.lifecycle(generatedFile.get().asFile.getText('UTF-8'))
    }
}
```

Here the two declarations serve separate roles:

- `dependsOn(generator)` ensures the file-generating task is placed in the task graph and runs before the consumer.
- `inputs.file(generatedFile)` tells Gradle which file affects the consumer's results, supporting up-to-date checking and incremental mechanisms.

With only `dependsOn`, Gradle knows the task order, yet may not know which file's contents the consumer depends on. With only `inputs.file` using a plain path, Gradle knows the data being read, yet does not automatically know which task creates it. Using an output provider from the producer connects both pieces of information more naturally.

## 6. Do Not Confuse Dependencies with Execution Ordering

Gradle has several APIs controlling execution order. They do not have the same meaning.

| API | Meaning | Automatically brings the other task into the task graph? |
|---|---|---|
| `dependsOn(task)` | The current task depends on the other task. | Yes. |
| Output provider passed into input | The consumer depends on the data producer. | Yes, when the provider retains producer metadata. |
| `mustRunAfter(task)` | If both tasks are in the graph, the current task must run after the other task. | No. |
| `shouldRunAfter(task)` | When possible, prefers running after the other task; this is a soft ordering constraint. | No. |
| `finalizedBy(task)` | Registers a task to run after the finalized task, commonly used for cleanup or reporting. | Includes the finalizer when the task runs according to finalizer rules. |

Example:

```groovy
tasks.named('consumeMessage') {
    mustRunAfter('generateMessage')
}
```

If you only run `consumeMessage`, Gradle will not automatically run `generateMessage` because of `mustRunAfter`. This constraint only orders the two tasks when both are already in the task graph.

To create a real dependency relationship, use `dependsOn` or wire the producer's output provider to the consumer's input. Do not use `mustRunAfter` as a substitute for a data dependency.

## 7. How Providers Preserve Producer Metadata

Gradle encourages declaring tasks lazily. `tasks.register(...)` returns a `TaskProvider`, while properties like `RegularFileProperty` and `DirectoryProperty` provide values through the provider mechanism.

When a task has an output property, Gradle knows that property belongs to the producer task. Calling `flatMap` on a `TaskProvider` lets you obtain the property from the task without realizing the task instance during the configuration phase.

Example:

```groovy
def producer = tasks.register('produceIndex', GenerateGreetingTask) {
    greeting.set('index')
    outputFile.set(layout.buildDirectory.file('generated/index.txt'))
}

def indexOutput = producer.flatMap { it.outputFile }

tasks.register('inspectIndex', ReadGreetingTask) {
    inputFile.set(indexOutput)
}
```

`indexOutput` is a provider obtained from the task's output property. The consumer receives that provider, so Gradle can infer the producer dependency.

Conversely, if you retrieve the value immediately during configuration:

```groovy
def plainFile = producer.get().outputFile.get().asFile
```

then the build forces Gradle to realize the producer task and turns the provider into a plain `File`. When passing `plainFile` to another task, producer metadata is no longer attached to that file value. This also loses part of the benefit of lazy configuration. Keep providers intact throughout task wiring; only extract the `File` when a task action needs to operate on the filesystem.

Note that not every provider contains task producer information. For example, `layout.buildDirectory.file('generated/index.txt')` is a location provider supplied by project layout. To get an implicit dependency, the provider must originate from a task's output property or a file collection with a corresponding `builtBy` declaration.

## 8. Declaring Dependencies for File Collections and Artifacts

When a consumer needs multiple files produced by one or more tasks, you can use `ConfigurableFileCollection` or an output directory provider. A file collection can retain information about the task producing the files via `builtBy`.

Example of explicitly declaring a collection and producer:

```groovy
def generatedDirectory = layout.buildDirectory.dir('generated/reports')

def generateReports = tasks.register('generateReports') {
    outputs.dir(generatedDirectory)

    doLast {
        def directory = generatedDirectory.get().asFile
        directory.mkdirs()
        new File(directory, 'summary.txt').setText('summary', 'UTF-8')
        new File(directory, 'details.txt').setText('details', 'UTF-8')
    }
}

def reportFiles = files(generatedDirectory).builtBy(generateReports)

tasks.register('archiveReports', Zip) {
    from(reportFiles)
    archiveFileName = 'reports.zip'
    destinationDirectory = layout.buildDirectory.dir('archives')
}
```

`builtBy(generateReports)` attaches the producer to the file collection. When the `archiveReports` task consumes that collection, Gradle knows it needs to run `generateReports` first. In large projects, you can also use artifacts/configurations to publish an output from one project to another; artifact mechanisms typically package both the files and the build dependency cleanly.

When declaring `outputs.dir(...)`, the producer task is responsible for creating the contents of the output directory. Consumers should read the producer's collection or output provider rather than reconstructing the path manually and assuming someone already created the directory.

## 9. Common Bugs When Dependencies Are Missing

### 9.1. Consumer runs before producer

If both producer and consumer are requested by another task yet lack the right dependency or ordering relationship, Gradle may execute them in an unintended order. When parallel execution is enabled, race conditions appear even more easily.

### 9.2. Works on a personal machine but fails on CI

Personal workspaces may still contain outputs from previous builds. CI typically starts with a fresh workspace or runs `clean`, exposing missing producer dependencies clearly.

### 9.3. Using stale outputs by mistake

A consumer reads a file with the same name produced by another run, another source code version, or an unrelated task. The result may be syntactically valid yet wrong in content.

### 9.4. Gradle fails to detect that inputs changed

If the consumer does not declare the file as an input, Gradle cannot include changes to that file's contents in the consumer's up-to-date checks. The task may be marked `UP-TO-DATE` even though actual data needed by the logic has changed.

### 9.5. Build cache stores invalid results

The cache is only trustworthy when a task models all of its inputs and outputs. If a task reads a file outside its input set or uses a producer's output without declaring the relationship, the cache key may fail to represent the actual data. Gradle may then reuse results produced from a different state.

### 9.6. Files disappear when running `clean`

A consumer task may accidentally rely on a file created manually or left behind in `build/`. When `clean` deletes the build directory, the consumer no longer has a file to read. This is a sign the build depends on state outside the task graph.

## 10. Gradle Validation and Implicit Dependency Messages

Gradle can detect some cases where a task reads a file produced by another task without a declared dependency relationship. When it identifies the producer, Gradle may report a validation problem with a message similar to "uses this output of task ... without declaring an explicit or implicit dependency".

This message indicates that the consuming task uses the producer's output, yet the task graph does not express the needed relationship. The fix is usually to:

1. Use the producer's output property provider as an input for the consumer.
2. If a provider cannot be wired, declare an explicit `dependsOn`.
3. Declare that file or directory as an input of the consumer.
4. If the data comes from a file collection or artifact, attach the producer with `builtBy` or an appropriate artifact mechanism.

Not every missing dependency case is detected by Gradle. If producer metadata was lost by converting a provider into a `File`, or if a task reads external data unknown to Gradle, the build may emit no validation message even though the task graph is still wrong. Therefore, seeing no warning does not mean every data relationship has been declared completely.

## 11. How to Investigate the Task Graph and File Dependencies

When a consumer reads a missing file or tasks run in the wrong order, start from the task graph and input/output declarations.

Print the planned task graph without executing actions:

```bash
./gradlew consumeMessage --dry-run
```

If the producer task does not appear, inspect provider wiring or `dependsOn`. Note that `--dry-run` only shows tasks that will be placed in the graph; it does not verify whether files exist or whether contents are valid.

Run the task with detailed logging:

```bash
./gradlew consumeMessage --info
```

Check the following questions:

- Does the producer appear in the task graph?
- Has the consumer properly declared the file or directory as an input?
- Has the producer properly declared the output and does it write to the exact location?
- Does the provider passed to the consumer originate from an output property of the producer?
- Is there any code calling `.get()` and converting a provider to a `File` during the configuration phase?
- Is the task reading an old file outside the declared output path?
- Is another task also writing to the same output?
- Does the result change after `clean` or when building on a fresh workspace?

You can re-run with `--rerun-tasks` to force tasks in scope to re-execute, but this option does not fix an invalid task graph and does not supply missing inputs/outputs. If the producer is not in the graph, `--rerun-tasks` will not automatically put the producer in the graph either.

## 12. Principles for Designing Reliable Producer-Consumer Relationships

- **Producer publishes outputs:** use `@OutputFile`, `@OutputDirectory`, `outputs.file`, or `outputs.dir` for artifacts owned by the task.
- **Consumer declares inputs:** use `@InputFile`, `@InputDirectory`, `inputs.file`, or `inputs.dir` for data actually read.
- **Preserve provider metadata:** pass the producer's output provider directly into the consumer's input property.
- **Use `dependsOn` appropriately:** add an explicit dependency when a producer output provider cannot be passed, while still declaring input files.
- **Do not replace dependencies with ordering:** `mustRunAfter` and `shouldRunAfter` only order tasks already in the graph.
- **Do not unwrap providers too early:** avoid calling `TaskProvider.get()` or converting output providers to `File` during configuration just to wire tasks.
- **Each output has a clear owner:** avoid multiple producers writing to the same file or owning the same output directory.
- **Verify on a clean workspace:** confirm consumer tasks work after `clean` and in a fresh CI workspace.
- **Declare all inputs:** every file, property, and piece of data affecting results must participate in the input model.
- **Treat caching as a consequence of a sound model:** only enable caching when a task can reproduce outputs from its fully declared input set.

Implicit dependencies via output files are how Gradle wires data flow into the task graph. The producer publishes an output, the consumer accepts that provider as an input, and Gradle automatically infers execution order. When replacing a provider with a plain file path, information about the file-producing task can disappear; in that case, the build needs an explicit dependency. Properly designing inputs, outputs, and dependencies prevents bugs that only appear on CI, after `clean`, during parallel execution, or when Gradle reuses results from the build cache.
