# Avoiding Unnecessary Tasks and Overly Broad Inputs

Gradle can build fast when it performs only necessary work and each task tracks only the data that actually affects its result. A slow build is not only caused by slow compilation or tests; it can also result from configuring too many projects, creating tasks eagerly, scanning thousands of unrelated files, passing an entire root directory as an input, or forcing a task to depend on an entire lifecycle task of another module.

Two key principles are **including only necessary work in the task graph** and **declaring inputs accurately without making them broader than needed**. When the task graph is lean and inputs/outputs are clear, Gradle can avoid creating unused tasks, skip unchanged tasks, process incrementally, and reuse the build cache more safely.

This lesson focuses on designing build scripts and custom tasks to eliminate redundant work while preserving accurate dependencies.

## 1. Build Performance Starts with Work Scope

A Gradle invocation typically proceeds through these phases:

1. Initializing the build and reading settings.
2. Configuring required projects and plugins.
3. Constructing the task graph from requested tasks and their dependencies.
4. Executing tasks according to prerequisite relationships and worker limits.

A build can waste time in several places:

- The configuration phase configures too many projects or runs heavy logic.
- The task graph pulls in tasks unnecessary for the current goal.
- Tasks execute even when inputs have not changed.
- Tasks scan large directories or process unrelated files.
- Custom tasks fail to declare inputs/outputs properly, preventing Gradle from skipping or reusing results.
- Tasks depend on lifecycle tasks such as `build` or `check` when they only need a small output file.

~~~mermaid
flowchart TD
    A[Gradle invocation] --> B[Configuration]
    B --> C[Task graph]
    C --> D[Task execution]
    D --> E[Outputs]
    B --> F[Unneeded project configuration]
    C --> G[Unneeded task dependencies]
    D --> H[Unnecessary file processing]
    D --> I[Task reruns caused by broad inputs]
~~~

To optimize, identify which phase generates unnecessary work. Merely increasing workers or enabling parallel execution will not fix an overly broad task graph or inaccurate inputs.

## 2. Registering Tasks Only When Needed: Configuration Avoidance

Gradle provides lazy APIs for registering and configuring tasks. A task is configured deeply only when Gradle needs to use it.

Prefer:

- `tasks.register(...)` instead of `tasks.create(...)`.
- `tasks.named(...)` to reference a known task.
- `tasks.withType(...).configureEach { }` to apply configuration lazily by task type.

Kotlin DSL example:

~~~kotlin
tasks.register("generateDocs") {
    group = "documentation"
    description = "Generates project documentation."
    doLast {
        println("Generating documentation")
    }
}
~~~

Groovy DSL example:

~~~groovy
tasks.register('generateDocs') {
    group = 'documentation'
    description = 'Generates project documentation'
    doLast {
        println 'Generating documentation'
    }
}
~~~

Eager APIs such as `tasks.create`, `tasks.getByName`, `tasks.all`, or immediate task lookups can cause tasks to be created/configured earlier than needed. In large builds, repeating eager behavior across many projects slows down the configuration phase.

Examples to avoid:

~~~kotlin
tasks.create("generateDocs") {
    // Task is created immediately when this configuration block runs.
}

tasks.getByName("test") {
    // Immediate task lookup can force the task to be realized.
}
~~~

Corresponding lazy approach:

~~~kotlin
tasks.register("generateDocs") {
    // Registers task; configuration is deferred.
}

tasks.named("test") {
    // Configures task by name via provider.
}
~~~

Registering a task does not mean the task will run. A task executes only when requested directly or brought into the graph by an appropriate dependency, finalizer, or ordering relationship.

## 3. Using `configureEach` Instead of Eager Bulk Configuration

When applying configuration to all tasks of a given type, use `configureEach`:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(21)
}
~~~

Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 21
}
~~~

`configureEach` registers a lazy configuration action for matching tasks. This suits plugins or convention plugins that need to apply consistent rules even to tasks registered later.

Avoid iterating all tasks to configure immediately:

~~~groovy
tasks.withType(JavaCompile).all {
    options.encoding = 'UTF-8'
}
~~~

In large builds, eager operations can realize numerous tasks just for a shared configuration snippet. Prefer lazy APIs and access tasks only when truly necessary.

## 4. Do Not Perform Heavy Work in the Configuration Phase

The configuration phase should describe the build: plugins, dependencies, tasks, inputs/outputs, and their relationships. It should not run work needed only by one specific task.

Bad example:

~~~groovy
def schemaText = new URL('https://example.com/schema.json').text

tasks.register('generateClient') {
    doLast {
        file("$buildDir/generated/Client.java").text = schemaText
    }
}
~~~

Merely configuring the build makes Gradle access the network. Even when the user runs an unrelated task, the request can still happen.

A better approach moves data retrieval into a dedicated task with explicit inputs/outputs, or prepares input files before the build:

~~~kotlin
abstract class GenerateClient : DefaultTask() {
    @get:InputFile
    abstract val schemaFile: RegularFileProperty

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun generate() {
        val schema = schemaFile.get().asFile
        val outputDir = outputDirectory.get().asFile
        outputDir.mkdirs()
        // Read schema and generate sources into outputDir.
    }
}

tasks.register<GenerateClient>("generateClient") {
    schemaFile.set(layout.projectDirectory.file("schema/api.json"))
    outputDirectory.set(layout.buildDirectory.dir("generated/client"))
}
~~~

The task runs the generator only when requested. The configuration phase does not need to download or process the schema.

Avoid heavy operations in `afterEvaluate`, root configuration blocks, or plugin application when unnecessary. `afterEvaluate` also makes logic harder to predict and can hinder configuration avoidance.

## 5. Task Graphs Should Contain Only True Prerequisites

The task graph is built from user-requested tasks and dependency relationships. If task A needs outputs from task B, declare an exact producer/consumer relationship.

Avoid depending on a broad lifecycle task when only a small output is needed.

Overly broad example:

~~~kotlin
tasks.register("collectApi") {
    dependsOn(":api:build")
}
~~~

`build` typically pulls in compilation, tests, checks, assembly, and other tasks. If the task only needs the JAR of the `api` module, depending on `build` runs unrelated work.

Depend on the specific output of the producer task instead:

~~~kotlin
val apiJar = project(":api").tasks.named<Jar>("jar")

tasks.register<Copy>("collectApi") {
    from(apiJar.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("collected-api"))
}
~~~

The output provider of the `Jar` task is wired as input to the `Copy` task. Gradle infers the producer/consumer relationship from that provider and schedules the JAR task before `Copy`.

If the task truly requires testing of the `api` module, declare a dependency on the appropriate `test` task. There is no need to pull in the entire `build` task just to ensure one specific step ran.

### Choosing Tasks by Goal

| Goal | Typical Suitable Task | Relationship to Use |
|---|---|---|
| Compile a module's Java | `compileJava` | Project dependency / compile classpath |
| Produce resource outputs | `processResources` | Source set resource inputs |
| Build a JAR | `jar` | Outputs of source set and resource tasks |
| Run unit tests | `test` | Test runtime/compile dependencies |
| Run lifecycle quality checks | `check` | Verification tasks attached to `check` |
| Build artifacts and related steps | `assemble` or `build` per goal | Lifecycle task when truly needed |

Do not replace a data dependency with an ordering rule. If a consumer needs a producer's output, use an input/output provider or an explicit dependency.

## 6. Distinguishing `dependsOn` from Ordering Rules

Task relationships have distinct meanings:

| Mechanism | Adds Prerequisite Task to Graph? | When to Use |
|---|---|---|
| `dependsOn` | Yes | Current task requires the other task to complete |
| `mustRunAfter` | No | Both tasks are already selected and strict ordering is needed |
| `shouldRunAfter` | No | Advises preferred ordering when possible |
| `finalizedBy` | Yes, via finalizer | Cleanup or data collection needed after a task |

Example:

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter(tasks.named("test"))
}
~~~

This configuration does not automatically run `test` when a user requests only `integrationTest`.

If integration tests require an environment setup task, declare a real dependency:

~~~kotlin
tasks.named("integrationTest") {
    dependsOn("startTestEnvironment")
    finalizedBy("stopTestEnvironment")
}
~~~

Do not add `dependsOn("build")` simply to enforce ordering. Identify the exact prerequisite task.

## 7. Avoid Scanning the Entire Project Directory as Input

A common mistake in custom tasks is passing the entire project directory as an input:

~~~kotlin
tasks.register("indexProject") {
    inputs.dir(projectDir)
}
~~~

Or:

~~~groovy
tasks.register('indexProject') {
    inputs.files(fileTree(projectDir))
}
~~~

The project directory can contain:

- `.git`
- `.gradle`
- `build`
- `out`
- `node_modules`
- IDE metadata
- logs and temporary files
- generated outputs
- documentation or assets unrelated to the task

Whenever any file changes, the task can be treated as out-of-date. Worse, if the task also reads its own outputs, it can create an input/output feedback loop or churn cache keys.

Instead, select the exact directory and patterns:

~~~kotlin
tasks.register("indexJavaSources") {
    inputs.files(
        fileTree("src/main/java") {
            include("**/*.java")
            exclude("**/generated/**")
        }
    )
}
~~~

If the task also needs resources:

~~~kotlin
val sourceInputs = files(
    fileTree("src/main/java") {
        include("**/*.java")
    },
    fileTree("src/main/resources") {
        include("**/*.yml", "**/*.properties", "**/*.xml")
    }
)
~~~

Include only the file types the task actually reads. A task processing Java sources should not become out-of-date just because a README or image in the docs directory changed.

## 8. Narrowing `fileTree` with `include` and `exclude`

`fileTree` lets you specify file sets by pattern. Use `include` to pick exact required data and `exclude` to drop unrelated files.

Example:

~~~kotlin
val schemaFiles = fileTree("src/main/schema") {
    include("**/*.json")
    include("**/*.yaml")
    exclude("**/draft/**")
    exclude("**/generated/**")
}
~~~

Groovy DSL:

~~~groovy
def schemaFiles = fileTree('src/main/schema') {
    include '**/*.json'
    include '**/*.yaml'
    exclude '**/draft/**'
    exclude '**/generated/**'
}
~~~

Do not rely solely on `exclude` on a broad root directory when you can select the narrowest source root from the start. Good inputs begin from the smallest directory containing the task's data.

If a task processes a single configuration file, use `InputFile` instead of `InputFiles` pointing at an entire directory tree.

If a task needs multiple files in a dedicated directory, use `InputFiles` or `InputDirectory` as appropriate. Choosing the right annotation helps Gradle identify the input type and track it properly.

## 9. Avoid Including Build Outputs in a Task's Own Inputs

An input directory should not contain the same task's output directory or unrelated outputs from other tasks.

Dangerous example:

~~~kotlin
tasks.register("scanEverything") {
    inputs.dir(projectDir)
    outputs.dir(layout.buildDirectory.dir("scan-result"))
}
~~~

When the task runs, outputs are written under `build/`, which sits inside `projectDir`. On the next run, the task can read its own previous outputs as inputs. Each subsequent run may generate additional data or alter the input snapshot.

Better design:

~~~kotlin
abstract class ScanSources : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val reportDirectory: DirectoryProperty

    @TaskAction
    fun scan() {
        val outputDir = reportDirectory.get().asFile
        outputDir.mkdirs()
        // Scan only sourceFiles and write reports into outputDir.
    }
}

tasks.register<ScanSources>("scanSources") {
    sourceFiles.from(fileTree("src/main/java") {
        include("**/*.java")
    })
    reportDirectory.set(layout.buildDirectory.dir("reports/source-scan"))
}
~~~

Inputs and outputs live in separate locations. The task does not re-read reports it generated itself.

## 10. Declaring Inputs by Data Type

Custom tasks should describe inputs using typed properties rather than global paths or ad-hoc file reads inside actions.

Common annotations:

| Annotation | Meaning |
|---|---|
| `Input` | Scalar value or property affecting output |
| `InputFile` | A single input file |
| `InputFiles` | A collection of input files |
| `InputDirectory` | An input directory |
| `OutputFile` | A single file created by the task |
| `OutputFiles` | A collection of output files |
| `OutputDirectory` | An output directory |
| `Classpath` | File collection treated with classpath semantics |
| `CompileClasspath` | Input classpath with snapshotting suited for compile classpaths |
| `Nested` | Object containing nested input/output properties |
| `Internal` | Property excluded from up-to-date/cache key checks |

Example task reading a config file:

~~~kotlin
abstract class GenerateCatalog : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val catalogFile: RegularFileProperty

    @get:Input
    abstract val includeDeprecated: Property<Boolean>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val input = catalogFile.get().asFile
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()

        val content = input.readText()
        val result = if (includeDeprecated.get()) {
            content
        } else {
            content.lineSequence()
                .filterNot { it.contains("deprecated: true") }
                .joinToString("\n")
        }
        output.writeText(result)
    }
}

tasks.register<GenerateCatalog>("generateCatalog") {
    catalogFile.set(layout.projectDirectory.file("catalog/catalog.yml"))
    includeDeprecated.set(false)
    outputFile.set(layout.buildDirectory.file("generated/catalog.yml"))
}
~~~

Gradle tracks both the config file and the boolean property. When an input changes, the task has a reason to re-run. When unchanged and outputs remain valid, the task can be skipped.

## 11. Path Sensitivity and Avoiding Absolute-Path Coupling

For file inputs, file paths can participate in determining task state. If contents match yet workspaces sit at different paths, absolute paths can cause unnecessary snapshot mismatches.

`PathSensitive(PathSensitivity.RELATIVE)` states that the task cares about relative paths within the input root rather than full machine absolute paths.

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

Path sensitivity options should reflect real behavior:

- `ABSOLUTE`: use when full absolute paths genuinely affect output.
- `RELATIVE`: suitable when relative file layout matters while workspace root does not.
- `NAME_ONLY`: only filenames affect output.
- `NONE`: file contents are tracked, while paths do not affect output.

Do not pick `NONE` or `NAME_ONLY` merely to increase cache hits if the task actually depends on paths or directory structure. Incorrect declarations can make Gradle reuse wrong outputs.

## 12. Using `SkipWhenEmpty` and `Incremental` Appropriately

A task processing a set of files may not need to run when the input set is empty. Gradle provides `SkipWhenEmpty` for certain file input properties.

Example:

~~~kotlin
abstract class ProcessSchemas : DefaultTask() {
    @get:InputFiles
    @get:SkipWhenEmpty
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val schemas: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun process() {
        // Process available schemas.
    }
}
~~~

When inputs are empty, the task can be marked `NO-SOURCE` and its action skipped. Use this annotation when zero inputs truly means zero work.

`Incremental` combined with `InputChanges` lets tasks process only added, modified, or removed inputs rather than reprocessing the entire file set:

~~~kotlin
abstract class IndexSources : DefaultTask() {
    @get:Incremental
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sources: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun index(changes: InputChanges) {
        val outputDir = outputDirectory.get().asFile
        outputDir.mkdirs()

        changes.getFileChanges(sources).forEach { change ->
            when (change.changeType) {
                ChangeType.ADDED,
                ChangeType.MODIFIED -> {
                    // Index change.file.
                }
                ChangeType.REMOVED -> {
                    // Remove index entry corresponding to deleted file.
                }
            }
        }
    }
}
~~~

An incremental task must handle `ADDED`, `MODIFIED`, and `REMOVED` completely. Handling only added/modified files while ignoring deleted files leaves stale outputs behind. In addition, incremental tasks need a strategy to rebuild outputs cleanly when Gradle cannot use incremental state and must perform a full re-run.

Do not add `Incremental` if the task cannot handle changes accurately. Processing all inputs may be slower yet simpler and right; optimize incrementally only when workload is significant and logic is properly designed.

## 13. Do Not Over-Declare Inputs "Just to Be Safe"

Adding extra files to inputs does not make a task more accurate if the task never reads them. Instead, overly broad inputs cause the task to re-run on unrelated edits.

For example, a task reading only an OpenAPI file yet declaring all of `src`:

~~~groovy
tasks.register('generateApi') {
    inputs.dir('src')
}
~~~

Editing an unrelated Java file can mark the task out-of-date.

Declare the exact file instead:

~~~groovy
tasks.register('generateApi') {
    inputs.file('api/openapi.yml')
}
~~~

In custom tasks, prefer typed properties such as `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection`. They clarify what the task consumes and help Gradle track data cleanly.

Similarly, do not declare an entire root directory as `InputDirectory` if the task only needs one subdirectory. Narrowing inputs reduces filesystem snapshotting, hashing work, and unnecessary re-runs.

## 14. Preventing Task Reruns from Unrelated File Changes

Suppose a task generates API docs from `api/openapi.yml`. If the input is the entire project directory, modifying READMEs, images, tests, or output JARs can re-trigger the task.

Good design:

~~~kotlin
abstract class GenerateApiDocs : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val specification: RegularFileProperty

    @get:OutputDirectory
    abstract val destination: DirectoryProperty

    @TaskAction
    fun generate() {
        // Generator reads specification and writes to destination.
    }
}

tasks.register<GenerateApiDocs>("generateApiDocs") {
    specification.set(layout.projectDirectory.file("api/openapi.yml"))
    destination.set(layout.buildDirectory.dir("generated/api-docs"))
}
~~~

The task only needs to re-run when the OpenAPI specification or other configured inputs change. An unrelated README edit will not invalidate the task.

If the generator also depends on a generator version or options, declare them as `Input` or a suitable tool classpath. Do not read a version from an executable on `PATH` without modeling that version in the build model.

## 15. Avoiding Dependencies on Entire Projects or Lifecycle Tasks

In multi-project builds, lifecycle tasks like `build`, `check`, and `assemble` aggregate multiple tasks. They are convenient for top-level goals yet overly broad for a specialized step.

Example to avoid if only compile outputs are needed:

~~~groovy
tasks.register('verifyGeneratedApi') {
    dependsOn(':api:build')
}
~~~

`build` can trigger tests, verification, and packaging. If the inspection task only needs source/class outputs, wire it to the specific producer output or compile task.

Example depending on compile task output:

~~~kotlin
val compileApi = project(":api").tasks.named<JavaCompile>("compileJava")

tasks.register("inspectApiClasses") {
    inputs.files(compileApi.map { it.destinationDirectory })
}
~~~

In real custom tasks, use typed properties to accept output directory/file providers. When a producer task is referenced via its output provider, Gradle infers the dependency without adding a broad `dependsOn`.

At the same time, avoid configuring root scripts so that every subproject applies every plugin or registers every task regardless of use. Let projects opt in via appropriate convention plugins.

## 16. Configure Only Necessary Projects

Large builds may have dozens or hundreds of projects. Certain root-level operations can force every project to configure even when an invocation targets one module.

Avoid accessing all projects eagerly just to look up a task:

~~~groovy
subprojects.each { subproject ->
    subproject.tasks.getByName('jar') {
        // Eagerly configures each project.
    }
}
~~~

Prefer convention plugins applied where needed or appropriate lazy APIs. For example, a library module applies the library convention plugin; a documentation module does not need Java compile tasks created.

Also avoid calling `evaluationDependsOn` merely to force project evaluation order. Configuration order is not task execution order and often hides an unclear dependency model.

When a build needs only `:app:compileJava`, unrelated modules should not be forced to run compile or test tasks.

## 17. Splitting Large Tasks by Responsibility

A single task doing too much usually ends up with broad inputs and poor cacheability:

- Reading Java sources.
- Reading schemas.
- Calling a remote service.
- Generating sources.
- Copying resources.
- Creating archives.
- Uploading artifacts to a server.

If all steps sit in one task, any single input change forces the whole pipeline to re-run. It becomes hard to tell which step could reuse prior results.

Split by responsibility:

~~~mermaid
flowchart LR
    A[Schema file] --> B[Generate sources]
    B --> C[Compile Java]
    D[Static assets] --> E[Copy resources]
    C --> F[Package JAR]
    E --> F
    F --> G[Publish artifact]
~~~

When the schema is unchanged while resources change, the generator task stays up-to-date; the resource task re-runs and the archive is rebuilt. When only publication metadata changes, neither generator nor compiler needs to re-run if the graph and inputs are accurately modeled.

Splitting tasks does not mean turning every line of code into its own task. A task should represent a step with meaningful inputs, outputs, and lifecycle.

## 18. Registering Tasks Lazily and Wiring Output Providers

The Provider API wires producer tasks to consumers without resolving output values prematurely.

Example task creating a report file:

~~~kotlin
abstract class GenerateReport : DefaultTask() {
    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("report")
    }
}

val reportTask = tasks.register<GenerateReport>("generateReport") {
    reportFile.set(layout.buildDirectory.file("reports/result.txt"))
}
~~~

Another task consuming that file:

~~~kotlin
tasks.register<Copy>("archiveReport") {
    from(reportTask.flatMap { it.reportFile })
    into(layout.buildDirectory.dir("archive"))
}
~~~

`flatMap` obtains the output file provider. Gradle knows the file is produced by `generateReport` and therefore brings the producer into the task graph ahead of `archiveReport`.

This is cleaner than hard-coding output paths and scattering `dependsOn("generateReport")` everywhere. When output providers are properly declared, producer/consumer links are expressed right where data flows.

Do not call `.get()` on a provider during the configuration phase unless its value is needed then. Eager access can force Gradle to resolve or realize data earlier than necessary.

## 19. Do Not Use `onlyIf` as a Substitute for an Accurate Task Graph

`onlyIf` conditionally skips a task's action:

~~~kotlin
tasks.register("publishDocs") {
    onlyIf {
        providers.gradleProperty("publishDocs").orNull == "true"
    }
    doLast {
        // Publish documentation.
    }
}
~~~

The task can still be registered and appear in the graph even when its action is skipped. If the task has prerequisites, those prerequisites can still enter the graph and execute.

Therefore, if work is completely unneeded in the current invocation, avoid requesting that task or adding dependencies to it. `onlyIf` fits when a task belongs in the graph yet its action should run only if a runtime condition holds.

Do not use `onlyIf` to mask an unnecessary broad dependency. For example, a skipped publish task that still depends on `build` can force compile/test to run even when nothing is published.

## 20. Up-to-Date Checks and Fully Declared Outputs

Gradle can skip a task when inputs have not changed and tracked outputs remain valid. This relies on task declarations.

A task declaring inputs without declaring outputs typically lacks enough information for Gradle to track what results to preserve and when the task can be `UP-TO-DATE`.

Example:

~~~kotlin
abstract class GenerateIndex : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:OutputFile
    abstract val indexFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = indexFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(
            sourceFiles.files.map { it.name }.sorted().joinToString("\n")
        )
    }
}

tasks.register<GenerateIndex>("generateIndex") {
    sourceFiles.from(fileTree("src/main/java") {
        include("**/*.java")
    })
    indexFile.set(layout.buildDirectory.file("indexes/java-sources.txt"))
}
~~~

When source files change, the task re-runs. When sources are unchanged and outputs remain valid, the task can be marked `UP-TO-DATE`.

Do not declare fake outputs just to force Gradle to skip a task. Outputs must be genuine products of the action and update accurately whenever inputs change.

## 21. Build Cache Requires Accurate Inputs

A task can be annotated with `CacheableTask` when its outputs can be safely reused from declared inputs and its action is deterministic.

~~~kotlin
@CacheableTask
abstract class NormalizeConfig : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFile: RegularFileProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun normalize() {
        val lines = sourceFile.get().asFile.readLines()
        val normalized = lines.map { it.trimEnd() }.joinToString("\n")
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(normalized)
    }
}
~~~

Do not mark a task cacheable if it depends on timestamps, randomness, machine state, network calls, or undeclared data. If outputs cannot be reused safely, leave caching disabled for that task.

Overly broad inputs also hurt cache hits: an unrelated file edit changes the cache key and forces a task rerun or cache miss. Overly narrow inputs are even more dangerous because Gradle may reuse stale outputs even though data affecting the result changed.

The goal is **complete and minimal** inputs: include everything affecting outputs, exclude everything unrelated.

## 22. File Collections Should Be Scoped Properly

Collections such as `sourceSets.main.allSource`, `sourceSets.main.output`, or `configurations.runtimeClasspath` are convenient, yet may be broader than a task needs.

For example, a task analyzing only Java sources does not need full outputs, resources, or the runtime classpath:

~~~kotlin
val mainJava = sourceSets.main.get().allJava

tasks.register("countJavaFiles") {
    inputs.files(mainJava)
}
~~~

`allJava` focuses on Java sources of the source set. If the task also needs resources, add them explicitly.

If a task needs only the API classpath for compilation or type analysis, use the appropriate classpath rather than the full runtime configuration when runtime-only dependencies are unneeded.

For instance, the Java Plugin's compile task already manages the compile classpath. A custom bytecode analysis task may need its own explicitly declared classpath; never feed the whole repository or every JAR in the cache as input.

Understand what each collection represents:

- `allSource`: source files of a source set, potentially spanning multiple languages/types.
- `allJava`: Java source files.
- `output`: compiled classes and resources of a source set.
- `compileClasspath`: dependencies needed for compilation.
- `runtimeClasspath`: dependencies needed at runtime.

Choose collections matching what the task actually reads.

## 23. Avoid Overly Broad `fileTree` in Inspection or Packaging Tasks

Some custom tasks scan all files to locate resources or package outputs. Without bounds, they can sweep temporary files, reports, or task-generated files into archives.

Restricted example:

~~~kotlin
tasks.register<Zip>("packageTemplates") {
    from(fileTree("src/main/templates") {
        include("**/*.html")
        include("**/*.css")
        exclude("**/draft/**")
    })
    archiveFileName.set("templates.zip")
    destinationDirectory.set(layout.buildDirectory.dir("distributions"))
}
~~~

Do not use `from(projectDir)` for an archive unless you truly intend to package the entire project. The project directory may contain build outputs, `.git`, IDE files, local secrets, and temporary files.

For copy/sync tasks, select dedicated source directories and separate output directories. When a destination must mirror exact inputs, `Sync` can delete extra files in the destination; ensure the task owns that directory before using it.

## 24. Do Not Create Tasks for Every Project When Only Some Projects Need Them

Shared plugins sometimes register tasks for every subproject even when only one project type needs that feature. This inflates task counts and configuration work.

Use per-project-type convention plugins for opt-in:

~~~kotlin
// In the build script of a module needing documentation
plugins {
    id("com.example.documentation-conventions")
}
~~~

Instead of a root script registering tasks on every project:

~~~groovy
subprojects {
    tasks.register('generateDocs') {
        // Every project gets this task even if unneeded.
    }
}
~~~

If a plugin must create tasks conditionally based on another plugin, react when that plugin is applied:

~~~kotlin
pluginManager.withPlugin("java") {
    tasks.register("analyzeJavaSources") {
        // Registered only when the Java Plugin is applied.
    }
}
~~~

This prevents non-Java modules from receiving Java analysis tasks. Also keep task registration lazy and avoid filesystem scanning inside configuration callbacks.

## 25. Measure Properly Before Optimizing

Not every task that runs is unnecessary. A build must compile changed sources, run required tests, and produce target artifacts. Evidence-based optimization avoids dropping essential checks.

Ways to observe:

~~~bash
./gradlew :app:build --profile
./gradlew :app:build --scan
./gradlew :app:tasks --all
./gradlew :app:build --dry-run
./gradlew help --info
~~~

- `--profile` creates a local build performance report.
- `--scan` creates a Build Scan if environment and policy permit.
- `tasks --all` lists available tasks.
- `--dry-run` prints the planned task graph without executing task actions.
- `--info` provides additional details on tasks executed or skipped.

When measuring, record the exact invocation, project path, requested tasks, and task outcomes. Compare before/after using the same environment, same commit, and same cache conditions.

Do not optimize merely because a task appears in the graph. Determine which dependency pulled it in and whether it is genuinely required for the result.

## 26. Workflow for Narrowing the Task Graph and Inputs

When a build is slow, proceed in order:

1. **Clarify the goal:** does the user need to compile a module, run tests, build a JAR, or run full verification?
2. **Inspect the task graph:** use `--dry-run` and full task paths to see which tasks are selected.
3. **Locate broad dependencies:** look for `dependsOn("build")`, root lifecycle tasks, and unneeded task dependencies.
4. **Check the configuration phase:** find eager tasks, project traversals, `afterEvaluate`, and heavy configuration work.
5. **Audit task inputs:** identify files, directories, classpaths, environment values, and properties that genuinely affect outputs.
6. **Narrow file collections:** use specific source roots, `include`, `exclude`, and proper path sensitivity.
7. **Declare outputs:** verify tasks have real outputs isolated from inputs.
8. **Leverage providers:** wire producer outputs to consumer inputs so Gradle infers accurate dependencies.
9. **Check up-to-date/caching:** determine why tasks re-run or cannot be cached.
10. **Re-measure:** compare task graphs, task outcomes, and timings after changes.

Change one group at a time so you can attribute improvements. Never drop required tests or verification just to shorten build time.

## 27. Comprehensive Example: Source Analysis Task with Minimal Inputs

Suppose a module needs to list Java sources for an inspection tool. The task does not need to read READMEs, resources, test outputs, or runtime dependencies.

~~~kotlin
abstract class ListJavaSources : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val javaSources: ConfigurableFileCollection

    @get:OutputFile
    abstract val listingFile: RegularFileProperty

    @TaskAction
    fun writeListing() {
        val files = javaSources.files
            .map { it.invariantSeparatorsPath }
            .sorted()

        val output = listingFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(files.joinToString("\n"))
    }
}

val mainJavaSources = sourceSets.named("main").map { it.allJava }

val listJavaSources = tasks.register<ListJavaSources>("listJavaSources") {
    javaSources.from(mainJavaSources)
    listingFile.set(layout.buildDirectory.file("reports/java-sources.txt"))
}
~~~

The task is registered lazily, accepts only Java sources from the `main` source set, uses relative paths for snapshotting, and writes one output file under `build/`.

If a downstream tool needs the listing file, wire the output provider:

~~~kotlin
tasks.register("consumeJavaSourceList") {
    inputs.file(listJavaSources.flatMap { it.listingFile })
    doLast {
        // Read listing file only when this task actually executes.
    }
}
~~~

Gradle infers that `listJavaSources` is the producer of the input file. There is no need to depend on `build` or scan the entire project.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Registering a task means the task will run | A task runs only when requested or brought into the graph by an appropriate relationship. |
| `tasks.register` automatically makes builds fast even with a broad task graph | Lazy registration avoids realizing unused tasks; the dependency graph must still be modeled properly. |
| `mustRunAfter` forces prerequisites to run | It only orders tasks already in the graph without adding tasks to the graph. |
| `dependsOn("build")` is a safe way to ensure outputs exist | It can pull in tests, checks, and unnecessary work; depend on specific outputs/tasks instead. |
| Passing the entire project directory as input makes tasks more accurate | It makes inputs overly broad, causing reruns and cache misses on unrelated edits. |
| Broader inputs make caching safer | Inputs should be complete yet minimal; unrelated data churns cache keys needlessly. |
| Tasks without declared outputs can still use up-to-date checks like standard tasks | Tasks must model real outputs so Gradle can track state and cache properly. |
| `onlyIf` removes a task from the task graph | The task can remain in the graph; its action is skipped while prerequisites may still run. |
| `--parallel` fixes an overly broad task graph | Parallelism only runs independent tasks concurrently; it does not eliminate redundant work. |
| `Incremental` works without handling deleted files | Incremental tasks must handle `ADDED`, `MODIFIED`, and `REMOVED`. |
| Disabling cache makes a task hermetic | Disabling cache does not remove hidden inputs or network access. |
| Using `fileTree` at the project root is always convenient and safe | It can accidentally scan `.git`, `build`, caches, IDE files, and the task's own outputs. |

## 29. Principles to Remember

Efficient builds require lean task graphs and accurate inputs/outputs. Use `register`, `named`, and `configureEach` to defer task creation/configuration; avoid heavy work during the configuration phase; never depend on broad lifecycle tasks when a specific output suffices; and wire producers to consumers with the Provider API.

For custom tasks, declare the exact files, directories, classpaths, and properties that affect outputs. Narrow `fileTree` with specific source roots, `include`/`exclude`, and appropriate path sensitivity; never read a task's own outputs as inputs; declare isolated outputs so Gradle supports up-to-date checks and build caching. Use incremental processing only when additions, edits, and deletions are all handled accurately.

Inspect the task graph and task outcomes before optimizing. The goal is not skipping necessary work, but letting Gradle run only the work required for the requested outcome and re-run only when data affecting that outcome truly changes.
