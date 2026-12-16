# Data Dependencies Differ from Ordering Requirements Between Tasks

In a build, two tasks may need to run in a certain order for different reasons. Sometimes the later task needs **data produced by the earlier task**; other times they merely need to avoid running concurrently because they share a resource or have an operational constraint. These two cases are not the same.

A *data dependency* describes a producer-consumer relationship: task B consumes an output produced by task A. The build engine needs to know both what that output is and which task owns it in order to plan accurately. An *ordering constraint* only states that one task must run before or after another when both are included in the execution plan.

Distinguishing these two concepts keeps builds accurate during parallel execution, single-target invocations, incremental builds, and caching. Relying on accidental order risks running the consuming task before data is ready or reading a stale file without knowing it is outdated.

## 1. A Data Dependency Is a Producer-Consumer Relationship

Suppose a project has two tasks:

- `generateSchema` reads a model file and creates `build/generated/schema.json`.
- `validateSchema` reads `schema.json` and validates its contents.

The validation task needs the exact file produced by the generation task. The actual relationship is:

```text
model.yaml
    |
    v
generateSchema
    |
    | creates schema.json
    v
schema.json
    |
    v
validateSchema
    |
    v
validation-report.txt
```

This is a data dependency. If `validateSchema` is invoked, the build engine needs to know that `generateSchema` is the producer of the input `validateSchema` consumes. Then the engine can pull the producer into the graph and guarantee the output is ready before the consumer runs.

### 1.1. Modeling All Three Parts

A reliable producer-consumer relationship needs to specify:

1. **Producer task:** the task creating the data.
2. **Output:** the generated file, directory, artifact, or value.
3. **Consumer input:** the input property receiving that data.

Knowing only two task names does not describe which data is passed. Knowing only a file path does not necessarily tell the engine which task creates that file.

### 1.2. Intermediate Outputs Are Also Artifacts

An output does not have to be a final deliverable like a JAR. It can be:

- Java sources generated from a schema.
- Configuration files generated from templates.
- Processed resource sets.
- Reports or metadata.
- An index file used in a packaging step.
- A module artifact consumed by another module.

If a downstream task reads an intermediate output, that output is part of the contract between the two tasks and must be declared explicitly.

## 2. Data Dependencies vs. Ordering Constraints

Compare two cases.

**Case A — data dependency:** `packageApp` needs the manifest file created by `generateManifest`. Without that file, packaging cannot complete accurately.

**Case B — ordering only:** `stopLocalServer` must run before `startLocalServer` because both tasks use the same port. The second task does not consume the first task's output; they merely need to avoid resource contention.

| Aspect | Data dependency | Ordering constraint |
| --- | --- | --- |
| Primary relationship | B needs output produced by A | A and B need an order when running together |
| Ideal declaration | Wire producer output to consumer input | Declare an ordering rule or appropriate serialization mechanism |
| Pulls producer into graph automatically? | Yes, when the build tool recognizes task dependency | Usually no; ordering rules do not necessarily add the other task |
| Incremental builds | Input/output changes can trigger consumer re-runs | Does not by itself describe which data changed |
| Examples | Compilation needs generated sources; packaging needs classes | Cleaning resources after tests; starting a server after stopping the old one |

### 2.1. `dependsOn` Does Not Specify Which Output Is Consumed

In Gradle, you can write:

```kotlin
tasks.named("validateSchema") {
    dependsOn("generateSchema")
}
```

This declaration ensures `generateSchema` is added to the graph before the target task as a dependency. However, it does not express which file `validateSchema` reads, how that file is declared as an input, or which path sensitivity applies.

If a consumer truly reads a generated file, declare an input property and wire it to the producer's output property. The build model then captures both ordering and data relationships.

### 2.2. Ordering Rules Do Not Replace Dependencies

Gradle provides `mustRunAfter` and `shouldRunAfter`:

```kotlin
tasks.named("validateSchema") {
    mustRunAfter("generateSchema")
}
```

`mustRunAfter` constrains order only if both tasks are already in the execution graph. It does not automatically add `generateSchema` to the graph when a user invokes `validateSchema` alone.

`shouldRunAfter` is an ordering hint that can be ignored in some situations to resolve graph conflicts or avoid deadlocks. It is not a guarantee that the producer ran.

If a consumer needs a producer's output, declare a data dependency. If only a shared resource requires serialization, an ordering constraint may be the right tool.

## 3. Declaring Data Dependencies in Gradle Using `Provider`

Gradle supports describing outputs and inputs via task properties. When wiring a producer's output provider to a consumer's input property, Gradle can infer the task dependency from that provider.

The examples below use Kotlin DSL and custom task types. Gradle API imports are omitted to focus on data relationships.

### 3.1. Producer Declares Output

```kotlin
abstract class GenerateSchema : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val modelFile: RegularFileProperty

    @get:OutputFile
    abstract val schemaFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val model = modelFile.get().asFile.readText()
        val output = schemaFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(convertModelToSchema(model))
    }
}
```

The producer declares `modelFile` as an input and `schemaFile` as an output. Gradle can track these properties when determining task status.

### 3.2. Consumer Declares Input

```kotlin
abstract class ValidateSchema : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val schemaFile: RegularFileProperty

    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun validate() {
        val schema = schemaFile.get().asFile.readText()
        val report = validateSchemaContent(schema)
        val output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(report)
    }
}
```

The consumer declares the schema file as an input and the report as an output. `PathSensitivity.NONE` fits this example if file content alone determines the result and file location has no effect. If the path matters for validation, choose a different sensitivity.

### 3.3. Wiring the Output Provider to the Input Property

```kotlin
val generateSchema = tasks.register<GenerateSchema>("generateSchema") {
    modelFile.set(layout.projectDirectory.file("model/model.yaml"))
    schemaFile.set(layout.buildDirectory.file("generated/schema.json"))
}

tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(generateSchema.flatMap { it.schemaFile })
    reportFile.set(layout.buildDirectory.file("reports/schema-validation.txt"))
}
```

The key wiring line is:

```kotlin
schemaFile.set(generateSchema.flatMap { it.schemaFile })
```

`generateSchema` is a `TaskProvider`; `flatMap` extracts the output property from that task as a provider. When a task's output provider is wired into a consumer's input, Gradle recognizes the producer and automatically adds the corresponding task dependency. Thus, invoking `validateSchema` also brings `generateSchema` into the graph.

This is a richer declaration than writing a file path and remembering to add `dependsOn` separately elsewhere.

### 3.4. What If Only a Static Path Is Passed?

Example:

```kotlin
tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(layout.buildDirectory.file("generated/schema.json"))
}
```

The consumer knows which path to read, yet the build model does not know which task creates that file. Without another dependency, invoking `validateSchema` can run before the producer or fail because the file does not exist yet.

You could add `dependsOn(generateSchema)` to fix ordering, but wiring providers remains preferable whenever possible because it expresses output provenance directly on the input.

## 4. `FileCollection` and `builtBy`

For a collection of files produced by a task, Gradle can use `FileCollection` or `ConfigurableFileCollection`. `builtBy` declares which task is responsible for creating files in the collection.

```kotlin
val generatedReports = files(
    layout.buildDirectory.file("reports/a.txt"),
    layout.buildDirectory.file("reports/b.txt")
).builtBy("generateReports")
```

When another task uses this collection as an input, `builtBy` metadata tells Gradle which task produces that data. However, when possible, using typed task properties and output providers is usually more readable, type-safe, and convenient.

Do not use `builtBy` to attach a task that does not actually produce those files. Metadata must reflect genuine producer-consumer relationships.

## 5. Data Dependencies for Generated Sources

A common example is generating Java sources from a schema and then compiling those sources.

```text
api-schema.yaml
       |
       v
generateApiSources
       |
       v
build/generated/sources/api/*.java
       |
       v
compileJava
       |
       v
build/classes/java/main/*.class
       |
       v
jar
```

If generated sources are compilation inputs, the compile task must depend on the producer. Gradle plugins or source sets may provide dedicated wiring mechanisms; when configuring manually, pass the generator task's output provider into the source collection consumed by `compileJava`.

Conceptual example:

```kotlin
val generateApiSources = tasks.register<GenerateApiSources>("generateApiSources") {
    schemaFile.set(layout.projectDirectory.file("api/api-schema.yaml"))
    outputDirectory.set(layout.buildDirectory.dir("generated/sources/api"))
}

sourceSets.named("main") {
    java.srcDir(generateApiSources.flatMap { it.outputDirectory })
}
```

When the source directory is supplied via a task output provider, Gradle can track the producer task. Avoid merely adding a hardcoded path `build/generated/sources/api` when the build model is unaware of the source-generating task.

## 6. Data Dependencies Enable Parallel Scheduling by the Engine

The build engine needs to know which tasks genuinely wait for one another's outputs. Tasks without dependency relationships or resource contention can run in parallel.

```mermaid
flowchart TD
    A[model.yaml] --> G[Generate schema]
    G --> V[Validate schema]
    G --> C[Generate client]
    V --> R[Package validation report]
    C --> P[Compile client]
    P --> J[Build JAR]
```

After `Generate schema`, `Validate schema` and `Generate client` can run in parallel if they only read that output and own separate outputs. `Compile client` waits for generated sources; `Build JAR` waits for compiled classes.

Declaring an unnecessary sequential dependency chain costs the build engine opportunities for parallelism. Omitting a genuine dependency can cause incorrect or flaky builds when parallel execution is enabled.

### 6.1. Graphs Must Reflect Data Flow, Not Script Line Order

Line order in `build.gradle.kts` is configuration order, not a contract that tasks will execute line by line. The build engine builds a graph from dependencies and ordering rules and selects a valid execution schedule.

### 6.2. Do Not Create Dependencies Merely to "Be Sure It Runs First"

Adding `dependsOn` between two tasks with no data relationship can slow down builds and clutter the graph. If you only need to avoid concurrent execution, choose appropriate ordering or resource coordination and document why.

Conversely, if task B genuinely reads task A's output, do not rely solely on `mustRunAfter`: that relationship does not guarantee the producer enters the graph when only the consumer is invoked.

## 7. How Do Data Changes Propagate Through the Graph?

Data dependencies allow the engine to determine the impact of changes.

Suppose:

```text
model.yaml -> generateSchema -> schema.json -> validateSchema -> report.txt
```

- If `model.yaml` changes, `generateSchema` needs to re-run.
- If `schema.json` changes, `validateSchema` needs to re-run.
- If the producer's inputs have not changed and outputs remain valid, the producer can be marked up-to-date or restored from the build cache.
- If the output content does not change, the consumer may remain up-to-date depending on how Gradle fingerprints inputs and task metadata.

The build engine does not automatically re-run every downstream task merely because an upstream task ran. It compares inputs/outputs and task states to decide which work must execute.

### 7.1. Missing Inputs Break Incremental Builds

If `validateSchema` also reads `rules.json` without declaring that file as an input, rule changes may fail to re-trigger the task. The report output can then become stale.

Rule: declare every piece of data that can affect the task's outcome. This includes files, parameters, toolchains, or other data per the task contract.

### 7.2. Unstable Outputs Destroy Reusability

If a producer writes current timestamps or random file ordering into outputs, outputs can change even when logical data has not changed. This forces consumers to re-run and degrades build cache efficiency.

If timestamps or environment genuinely affect results, declare them. Otherwise, keep outputs deterministic and stable.

## 8. Data Dependencies Between Modules

Producer-consumer relationships also appear at the module level. Module `web` can consume the JAR artifact produced by module `domain`.

### 8.1. Gradle Project Dependencies

```kotlin
// settings.gradle.kts
include(":domain", ":web")
```

In module `web`:

```kotlin
dependencies {
    implementation(project(":domain"))
}
```

A project dependency states that `web` consumes an artifact/variant provided by project `domain`. Gradle can select the matching variant and connect `domain`'s artifact-producing tasks with `web`'s consuming tasks.

This is a module- and artifact-level data dependency, not merely an instruction to "run `domain` first." It also carries metadata about variants, attributes, capabilities, and transitive dependencies.

### 8.2. Maven Reactor Dependencies

In multi-module Maven builds, `web` declares a dependency on `domain` using its coordinates:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>domain</artifactId>
    <version>${project.version}</version>
</dependency>
```

When both modules belong to the same reactor, Maven uses dependency relationships to order module builds appropriately. Passing `-am` (*also make*) when selecting a project instructs Maven to also build the reactor projects that the selected project depends on.

Declaring a module in `<modules>` only includes it in the reactor; a dependency expresses that the consuming module uses the producing module's artifact. Do not confuse these two concepts.

## 9. Library Dependencies vs. Task Dependencies

A library declaration such as `implementation("org.example:json:2.0")` states that the project needs that artifact on the corresponding configuration. The build tool resolves the artifact and can wire any tasks needed to download, unpack, or consume it.

Task dependencies, by contrast, describe which unit of work must finish before another unit of work. These two relationships are connected but sit at different levels:

| Type | Example | Question answered |
| --- | --- | --- |
| Library dependency | `implementation("org.example:json:2.0")` | Which library/variant does the project need? |
| Project dependency | `implementation(project(":domain"))` | Which module's artifact does this module consume? |
| Task dependency | `dependsOn(generateSchema)` | Which task must enter the graph before the target task? |
| Data wiring | `input.set(producer.flatMap { it.output })` | Which producer supplies this specific input? |
| Ordering constraint | `mustRunAfter(cleanTemp)` | If both tasks run, which order must be respected? |

A solid model prefers data wiring to express real inputs/outputs, uses task dependencies when explicit task prerequisites are required, and uses ordering constraints only when the issue is strictly execution order.

## 10. Common Mistakes When Describing Dependencies

### 10.1. Consumer Uses a File Without a Producer Dependency

Symptom: running the consumer alone fails with file not found; running the full build succeeds because another task happens to create the file first.

Cause: the file path is hard-coded, yet the producer is not wired into the graph.

Fix: declare an input property and wire the output provider; if impossible, declare an explicit producer dependency alongside the input file.

### 10.2. Using Only Ordering Rules for Data Dependencies

Symptom: the consumer task runs when the producer is absent from the graph.

Cause: `mustRunAfter` or `shouldRunAfter` does not automatically add the producer.

Fix: use `dependsOn` or data wiring via providers.

### 10.3. Undeclared Producer Outputs

Symptom: a task creates files, yet consumers do not recognize their provenance; up-to-date checking and caching behave wrongly.

Cause: the task action writes files ad hoc without declaring `@OutputFile`/`@OutputDirectory` or equivalent output APIs.

Fix: declare outputs on the task type and connect them to consumer inputs.

### 10.4. Undeclared Consumer Inputs

Symptom: editing a file read by the consumer does not cause the task to re-run.

Cause: the file is read directly inside `@TaskAction` without a corresponding input property.

Fix: declare `@InputFile`, `@InputFiles`, or an appropriate property.

### 10.5. Two Producers Writing the Same Output

Symptom: output files vary unpredictably, especially under parallel execution.

Cause: multiple tasks share ownership of a single output path.

Fix: separate outputs and use an aggregation task, or design a single producer responsible for writing that file.

### 10.6. Creating Circular Dependencies

Symptom: the build tool reports a circular dependency or cannot schedule tasks.

Cause: task A needs B's output while B needs A's output.

Fix: split steps, identify intermediate artifacts, or adjust module boundaries so the graph becomes a DAG.

## 11. Inspecting Graphs and Diagnosing with Tools

When you suspect dependencies are misdescribed, inspect the execution plan and test invoking the consumer task alone.

With Gradle, you can use:

```bash
./gradlew validateSchema --dry-run
./gradlew validateSchema --info
```

`--dry-run` lets you observe planned tasks without running task actions. `--info` provides additional execution details. Depending on Gradle version, build scans or helper plugins can show finer-grained task graph details.

With Maven, you can inspect a module's dependency tree and build a reactor project along with its dependencies:

```bash
mvn -pl :web -am verify
mvn -pl :web dependency:tree
```

The first command builds project `web` along with the reactor projects it depends on; the second displays the module's dependency tree. Exact syntax and output depend on reactor layout and plugins.

### 11.1. Verification Checks to Run

- Delete generated outputs and invoke only the consumer: is the producer pulled into the graph?
- Run the build a second time with unchanged inputs: which tasks are marked up-to-date or restored from cache?
- Edit a producer input: do the producer and necessary consumers re-run?
- Run with parallel execution: are there missing-file errors or overwritten outputs?
- Invoke a target task in a single module: are dependencies from other modules resolved?
- Construct a test graph with a cycle: do diagnostics pinpoint the closed dependency path?

## 12. When to Use Dependencies vs. Ordering

Choose based on the real relationship:

**Use data dependencies when:**

- Task B reads files or artifacts produced by A.
- Task B compiles sources generated by A.
- A consuming module needs an artifact from a producing module.
- Changes to A's output can affect B's result.

**Use task dependencies when:**

- B must require A to run first as part of the task contract, even when output/input cannot be wired directly or an explicit prerequisite is required.
- An aggregation task must pull multiple verification tasks into the graph.

**Use ordering constraints when:**

- Two tasks pass no data yet must avoid running concurrently.
- One task must run after another if both were requested.
- Operational rules or resource lifecycles require a specific sequence.

When unsure, ask: "Does B need specific data produced by A, or does A merely need to run before B for operational reasons?" The answer selects the right abstraction.

## 13. Connection to Declarative Programming

In sequential build scripting, the author commands each step: run generator, then compiler, then packager. In a declarative model, the author describes producers, outputs, consumer inputs, and dependencies. The build engine builds the graph and chooses an appropriate execution schedule.

The dependency graph is part of the build specification. It tells the engine where data comes from and which constraints must be preserved. When input/output metadata is complete, the engine can:

- Run tasks in a valid order.
- Run independent branches in parallel.
- Execute only the graph slice needed for the target task.
- Detect cycles.
- Determine which tasks must re-run when inputs change.
- Reuse outputs from caches when task contracts permit.

If dependencies exist only implicitly in task code or incidental execution order, the engine cannot plan reliably. Build authors must make data relationships explicit in the build model.

## 14. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| `mustRunAfter` is equivalent to `dependsOn`. | Ordering rules do not pull the other task into the graph; dependencies pull producers into the graph. |
| Having the file path in the consumer is enough. | The build engine also needs to know which producer creates the file and track it as an input. |
| `dependsOn` completely describes data passed between tasks. | It describes a task dependency; wiring an output provider to an input expresses concrete data flow. |
| If a task runs first, its output is definitely fresh. | Inputs/outputs must be declared and incremental/cache behavior verified. |
| All tasks should run sequentially to be safe. | Only branches with dependencies or resource contention need constraints; independent branches can run in parallel. |
| A file-generating task can place outputs anywhere. | Outputs must be declared and have a clear owner for the engine to manage. |
| Project inclusion automatically creates dependencies between modules. | Inclusion brings modules into the build; project dependencies express that a consumer uses a producer's artifact. |
| One successful build proves the graph is right. | You must test invoking the consumer alone, parallel builds, changing inputs, and incremental runs. |

## 15. Producer-Consumer Modeling Workflow

When adding a new build step, follow this sequence:

1. **Identify the artifact to consume:** which file, directory, artifact, or value?
2. **Identify the producer:** which task or module is responsible for producing it?
3. **Declare the output:** use task output properties or appropriate artifact publications.
4. **Declare the consumer input:** annotate the right input type and path sensitivity.
5. **Wire the provider or artifact:** let the build tool infer the data dependency.
6. **Separate ordering-only constraints:** use them only when there is a data-independent ordering reason.
7. **Verify the graph:** invoke only the consumer and confirm the producer is included.
8. **Verify incremental behavior:** edit each input and confirm necessary tasks re-run.
9. **Verify parallelism:** ensure outputs are not contended by multiple writers.
10. **Check cycles and module boundaries:** keep the graph schedulable and aligned with architecture.

## Conclusion

Data dependencies describe a task consuming outputs produced by another task. This is a producer-consumer relationship and should be expressed using input/output properties, providers, or artifact dependencies so the build engine knows both data provenance and required order. Ordering constraints only govern relative order among tasks already present in the graph; they do not prove data was produced or pull producers into the graph.

Distinguishing these two relationship types enables builds to parallelize independent branches, pull in producers automatically when invoking consumers, detect missing or cyclic dependencies, and decide more accurately when to re-run or reuse results. Modeling data flow accurately is foundational for fast, reliable, and reproducible builds.
