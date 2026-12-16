# Lazy Configuration and Avoiding Side Effects During the Configuration Phase

A Gradle build script both describes the work to be done and is executed to construct the build model. If the script instantiates every task immediately, reads files, resolves dependencies, makes network calls, or spawns processes during configuration, a command meant to run a single small task can still trigger unrelated work. The build becomes slow, unpredictable, and hard to reuse configuration results for.

Gradle provides a lazy configuration model to defer creating and configuring tasks until they are actually needed. The Provider API lets you wire values, inputs, and outputs without reading them immediately. Task Configuration Avoidance helps a build realize only tasks relevant to the task graph. Combined with explicit input/output declarations, builds can avoid unintended side effects during configuration and support incremental builds, the build cache, and the configuration cache.

This article focuses on organizing builds declaratively: understanding Gradle phases, registering tasks lazily, passing data through `Provider` and `Property`, wiring tasks via dependency providers, deferring dependency resolution, and placing side-effecting operations in the proper execution phase. We will also distinguish the configuration cache from the build cache, identify patterns that break laziness, and test build logic behavior.

## 1. Configuration Phase vs. Execution Phase

Gradle generally works through three main phases:

1. **Initialization:** reads settings and determines the participating build and projects.
2. **Configuration:** evaluates build scripts and plugins, constructs the project model, registers tasks, sets up dependencies, and determines the task graph to run.
3. **Execution:** runs tasks in the graph according to declared dependencies and ordering.

~~~mermaid
flowchart TD
    A["Initialization"] --> B["Configuration"]
    B --> C["Select task graph"]
    C --> D["Execution"]
    D --> E["Task actions"]
~~~

A command like `./gradlew test` still requires Gradle to read configuration to know what the `test` task is and which tasks it depends on. In the standard model, project build scripts are evaluated to form the model; the configuration cache can skip re-running scripts when a previous configuration remains valid.

### 1.1. Configuration Is Not Execution

The following snippet writes a file immediately when the build script is evaluated:

~~~kotlin
val generated = file("$buildDir/generated/version.txt")
generated.parentFile.mkdirs()
generated.writeText("1.0.0")
~~~

If this sits at the top level of a build script, it can run even when the user only invokes `help`, `tasks`, or a task that does not need that file. Writing the file is a configuration-time side effect.

Instead, describe a task with an output file and let the task action create the file when the task is included in the graph and needs to run:

~~~kotlin
tasks.register("writeVersion") {
    val output = layout.buildDirectory.file("generated/version.txt")
    outputs.file(output)

    doLast {
        val target = output.get().asFile
        target.parentFile.mkdirs()
        target.writeText("1.0.0")
    }
}
~~~

The example above illustrates the basic boundary. In real builds, use a task type with an `@OutputFile` property rather than declaring outputs manually in a script; a task type helps Gradle understand the work contract and makes testing easier.

### 1.2. The Task Graph Determines What Work Runs

A task does not execute merely because it was declared. It must be requested directly or pulled into the graph via `dependsOn`, a finalizer, or another valid relationship.

Example:

~~~kotlin
tasks.register("verifyRelease") {
    dependsOn("test", "checkLicense")
}
~~~

When running `verifyRelease`, Gradle adds the dependency tasks to the graph. When running only `help`, `verifyRelease`, `test`, and `checkLicense` do not run automatically.

## 2. Why Is Lazy Configuration Needed?

A large build can contain hundreds or thousands of tasks created by plugins, source sets, subprojects, and code generators. Many commands use only a small slice of that model.

Lazy configuration helps:

- Avoid creating unnecessary task objects.
- Avoid running configuration logic for unused tasks.
- Reduce time and memory spent in the configuration phase.
- Keep the dependency graph predictable.
- Defer reading values or resolving files until needed.
- Support the configuration cache and Gradle optimizations.

It is important to distinguish two levels:

- **Lazy registration:** a task is registered without an instance existing yet.
- **Lazy value:** a value is described by a `Provider` and is computed or read only when a consumer needs it.

A task can be registered lazily while the build script still reads files or makes network calls at the top level. Merely calling `tasks.register` does not automatically make everything in a build script lazy.

## 3. Registering Tasks with `TaskProvider`

Gradle provides `TaskProvider<T>` to represent a task without immediately creating its instance.

### 3.1. The Eager Way

~~~kotlin
tasks.create("generateDocs") {
    group = "documentation"
    description = "Generate project documentation"
}
~~~

`create` constructs the task immediately when the line is evaluated. With many tasks, this can increase configuration work even for tasks not in the graph.

### 3.2. The Lazy Way

~~~kotlin
val generateDocs = tasks.register("generateDocs") {
    group = "documentation"
    description = "Generate project documentation"
}
~~~

`register` returns a `TaskProvider`. Gradle creates the task only when it needs to be realized, such as when requested or when an operation requires accessing the task instance.

### 3.3. Registering Typed Tasks

With a task type, the type is declared upfront:

~~~kotlin
val packageApp = tasks.register<Jar>("packageApp") {
    archiveClassifier.set("application")
}
~~~

`TaskProvider` preserves the `Jar` type, enabling IDE completion and type-safe property access without casting.

### 3.4. Comparing Common APIs

| API | Behavior | Recommendation |
|---|---|---|
| `tasks.create(name)` | Creates task immediately | Avoid in new build logic |
| `tasks.register(name)` | Registers task lazily | Prefer |
| `tasks.getByName(name)` | Retrieves instance and realizes task | Avoid if only wiring providers |
| `tasks.named(name)` | Retrieves `TaskProvider` for registered task | Prefer |
| `tasks.all { }` | Applies action and may realize all tasks | Avoid |
| `tasks.configureEach { }` | Lazily configures existing and future tasks | Prefer |
| `withType<T>().all { }` | May realize all tasks of that type | Avoid |
| `withType<T>().configureEach { }` | Lazily configures tasks of that type | Prefer |

API names may look similar while differing in realization timing. Choose APIs that preserve providers rather than fetching task objects prematurely.

## 4. Task Configuration Avoidance

Task Configuration Avoidance is the set of APIs and practices that help Gradle avoid realizing unnecessary tasks.

### 4.1. `tasks.register`

Register a task and receive a provider:

~~~kotlin
val verifySchema = tasks.register("verifySchema") {
    group = "verification"
    description = "Verify configuration schemas"
}
~~~

There is no need to call `get()` just to store the task in a variable. `verifySchema` is already a lazy handle.

### 4.2. `tasks.named`

When a task has already been registered by a plugin or another build script:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
~~~

`named` requires a task with that name to exist in the task container and returns a provider to configure it. No need to call `getByName` just to set a property.

### 4.3. `configureEach`

When applying configuration to all tasks of a given type:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

The action is applied as each matching task is realized. Unrelated tasks do not need to be instantiated merely because this rule exists.

### 4.4. Avoid `all`

~~~kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
~~~

`all` can force existing tasks of that type to be realized to apply the action. In large builds, this defeats task configuration avoidance.

### 4.5. Do Not Call `get()` Unless the Instance Is Needed

~~~kotlin
val jarTask = tasks.named<Jar>("jar")

// No need for jarTask.get() during the configuration phase.
tasks.register<Copy>("copyJar") {
    from(jarTask.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("distribution"))
}
~~~

`jarTask` remains a provider. `flatMap` connects the task provider to that task's output provider. When the output is consumed, Gradle preserves task relationship metadata to include the producer task in the graph.

## 5. Provider API: Describing Values Instead of Reading Immediately

The Provider API is the foundation of lazy configuration. `Provider<T>` describes a value that can be supplied in the future. The value may come from a property, environment variable, Gradle property, task output, or transformation of another provider.

### 5.1. `Provider` and `Property`

- `Provider<T>` is a read-only value source.
- `Property<T>` is a property that can receive a value or be wired to another provider.
- `DirectoryProperty` and `RegularFileProperty` describe directories and files.
- `ConfigurableFileCollection` describes a file collection that can be configured incrementally.

Example:

~~~kotlin
val appVersion: Provider<String> =
    providers.gradleProperty("appVersion").orElse("1.0.0")
~~~

This snippet describes reading `appVersion` from a Gradle property, falling back to `1.0.0` if absent. It does not need to resolve the value into a `String` immediately.

### 5.2. `map`: Transforming a Value

~~~kotlin
val normalizedVersion = appVersion.map { value ->
    value.trim()
}
~~~

`map` creates a new provider. The transformation runs when the source value is requested, rather than immediately at declaration time.

### 5.3. `flatMap`: Chaining Nested Providers

~~~kotlin
val outputDirectory = providers.gradleProperty("outputDir")
    .orElse("build/generated")
    .map { file(it) }

val markerFile = outputDirectory.map { directory ->
    directory.resolve("marker.txt")
}
~~~

In this example, each step creates a new provider from the previous provider. When the result is needed, Gradle follows the chain to compute the value.

If a transformation returns a `Provider<U>`, use `flatMap` to avoid creating `Provider<Provider<U>>`:

~~~kotlin
val archive = tasks.named<Jar>("jar")
    .flatMap { it.archiveFile }
~~~

### 5.4. Combining Multiple Providers

You can use `zip` or equivalent combinators to derive a value from multiple sources:

~~~kotlin
val versionLabel = appVersion.zip(
    providers.gradleProperty("releaseChannel").orElse("stable")
) { version, channel ->
    "$version-$channel"
}
~~~

`versionLabel` only describes how to combine the two values. There is no need to call `get()` during configuration.

### 5.5. `get()` Is an Explicit Read Point

~~~kotlin
val versionNow = appVersion.get()
~~~

`get()` demands the value immediately at the call site. If the provider depends on a task output or lazily computed data source, calling `get()` early can realize tasks or lose opportunities to defer work.

Not every `get()` is wrong. Inside a task action, when the task runs and needs the value to work, reading the property is appropriate. The issue is reading providers too early during the configuration phase.

## 6. Properties, Conventions, and Default Values

Task types should declare inputs and outputs using Gradle properties:

~~~kotlin
abstract class WriteVersion : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun write() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(version.get())
    }
}
~~~

In the task action, `get()` is called when the work actually runs. During configuration, we wire providers to properties:

~~~kotlin
val writeVersion = tasks.register<WriteVersion>("writeVersion") {
    version.set(appVersion)
    outputFile.set(layout.buildDirectory.file("generated/version.txt"))
}
~~~

### 6.1. `convention` and `set`

`convention` sets a default value:

~~~kotlin
version.convention("1.0.0")
~~~

Values set with `set` can override the convention:

~~~kotlin
version.set(providers.gradleProperty("appVersion"))
~~~

Useful rule:

- `convention` supplies a default.
- `set` supplies a specific configured value or binds another source.
- A property may lack a value; in that case, determine whether it is required or optional.

### 6.2. Do Not Confuse Defaults with Fallbacks Everywhere

`orElse` creates a fallback provider when a source lacks a value. `convention` is a `Property` default. They have different semantics and applicability; choose the expression matching your task API.

### 6.3. Finalizing Properties After Configuration Completes

Gradle provides APIs such as `finalizeValueOnRead()`, `finalizeValue()`, and `disallowChanges()` to control when a property is locked and prevent later mutations. Use these only when the property's lifecycle is clear; locking too early can prevent other plugins from supplying valid values.

## 7. Wiring a Task to Another Task's Output

A build declares relationships between tasks instead of calling tasks like functions.

~~~kotlin
val packageApp = tasks.named<Jar>("jar")

tasks.register<Copy>("stageArtifact") {
    dependsOn(packageApp)
    from(packageApp.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("staging"))
}
~~~

`stageArtifact` depends on the `jar` task. Its input comes from `jar`'s archive output. Gradle knows the relationship and can construct the execution graph.

### 7.1. Pass Providers Instead of Read Values

Avoid:

~~~kotlin
val archiveFile = tasks.getByName("jar")
    .let { (it as Jar).archiveFile.get().asFile }
~~~

This realizes the task and reads the output file during configuration. Use a provider instead:

~~~kotlin
val archiveFile = tasks.named<Jar>("jar")
    .flatMap { it.archiveFile }
~~~

When another task needs that file, pass the provider to the consuming task's property or file collection.

### 7.2. Distinguish `dependsOn` and `mustRunAfter`

- `dependsOn` pulls the dependency task into the graph when the consuming task is requested.
- `mustRunAfter` only specifies ordering if both tasks are already in the graph; it does not add the other task.
- `shouldRunAfter` is a soft ordering hint.
- `finalizedBy` declares a finalizer task to run after the finalized task in appropriate cases.

If task B needs an output produced by task A, declare a dependency and wire the output provider. Do not use `mustRunAfter` to simulate a data dependency.

## 8. Configuring Dependencies Without Resolving Them

Declaring dependencies and resolving dependencies are two distinct steps.

~~~kotlin
dependencies {
    implementation("org.example:parser:2.4.0")
    testImplementation("org.example:test-support:1.8.0")
}
~~~

This snippet adds dependency declarations to configurations. Gradle can defer version selection, artifact downloads, and classpath construction until a task or consumer needs those files.

### 8.1. A Configuration Is a Role-Specific Dependency Set

Common configurations in the Java plugin:

| Configuration | General role |
|---|---|
| `implementation` | Dependencies needed for compiling/running the module, not necessarily exposed in consumer APIs |
| `api` | Dependencies belonging to a library's public API |
| `compileOnly` | Needed at compile time but excluded from the runtime classpath |
| `runtimeOnly` | Needed only at runtime |
| `testImplementation` | Dependencies for the test source set |
| `runtimeClasspath` | File collection used at runtime |

Configurations can be linked via inheritance and are created by plugins. Use configurations with the right meaning rather than resolving all dependencies into one shared classpath.

### 8.2. Avoid Resolving During the Configuration Phase

Operations like:

~~~kotlin
val runtimeFiles = configurations
    .getByName("runtimeClasspath")
    .files
~~~

or calling `resolve()`, `singleFile`, or `resolvedConfiguration` can trigger dependency resolution while the build script is evaluated. This can access repositories, download metadata or artifacts, and make every Gradle command wait on the network even when the current task does not need the classpath.

### 8.3. Passing Configurations to Tasks as File Collections

For a custom task with `ConfigurableFileCollection`:

~~~kotlin
abstract class InspectRuntime : DefaultTask() {
    @get:Classpath
    abstract val classpath: ConfigurableFileCollection

    @TaskAction
    fun inspect() {
        classpath.files.forEach { file ->
            logger.lifecycle(file.name)
        }
    }
}

val inspectRuntime = tasks.register<InspectRuntime>("inspectRuntime") {
    classpath.from(configurations.named("runtimeClasspath"))
}
~~~

The task declares `classpath` as an input. Accessing `classpath.files` happens inside the task action, so files are requested when the task executes. In real build logic, consider `@Classpath` vs. `@CompileClasspath` depending on how the task uses the files so Gradle fingerprints accurately.

## 9. Side Effects in the Configuration Phase

The configuration phase should focus on building the model and wiring relationships. External side effects make builds hard to reproduce and may run even when tasks are not requested.

Common examples:

- Writing or deleting files.
- Calling HTTP APIs.
- Running processes or shell commands.
- Resolving dependencies or reading artifacts.
- Modifying files outside the build directory.
- Updating databases or remote services.
- Reading mutable machine state to decide configuration.
- Writing data into static variables or singletons shared across builds.

### 9.1. Writing Files

Do not write files at the top level of a build script or inside callbacks meant only to configure tasks. Declare outputs and write files inside `@TaskAction`, `doLast`, or an equivalent execution API.

### 9.2. Network Calls

Do not fetch versions, call registries, or query APIs from the top level of a build script when you can declare dependencies or inputs explicitly. If external data is a task input, fetch it during task execution, record it as an input, and handle errors with retry/timeout policies.

If a value is genuinely needed to shape the build model, consider a `ValueSource` or an appropriate provider and understand when it is read, how the configuration cache tracks it, and whether reading the source has side effects. Do not use a provider to hide a non-deterministic network operation.

### 9.3. Spawning Processes

Top-level `exec` calls can launch processes immediately during configuration. If the goal is producing an artifact or checking the environment, model it as a task with inputs/outputs. When running a process inside a custom task, use an injected Gradle execution API rather than holding arbitrary `Project` references in the task action.

### 9.4. Reading Environment and Files

Environment values can differ between developer machines and CI. Use `ProviderFactory`:

~~~kotlin
val ciMode = providers.environmentVariable("CI")
    .map { it.equals("true", ignoreCase = true) }
    .orElse(false)

val releaseChannel = providers.gradleProperty("releaseChannel")
    .orElse("stable")
~~~

Providers describe the value source and defer reading until needed. For tasks, assign the provider to an input property so Gradle knows the value affects the build result.

## 10. Putting Work Inside Task Actions

A task should have two clear parts:

- Configuration: declaring properties, inputs, outputs, dependencies, and options.
- Execution: reading inputs and producing outputs.

Example task generating a version file:

~~~kotlin
abstract class WriteVersion : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun writeVersion() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(version.get() + System.lineSeparator())
    }
}

val versionProvider = providers.gradleProperty("appVersion")
    .orElse("1.0.0")

tasks.register<WriteVersion>("writeVersion") {
    version.set(versionProvider)
    outputFile.set(layout.buildDirectory.file("generated/version.txt"))
}
~~~

Task types describe the contract with Gradle:

- `@Input` for values affecting the outcome.
- `@InputFile` or `@InputFiles` for input files.
- `@OutputFile` or `@OutputDirectory` for generated artifacts.
- `@Classpath` for classpaths used under corresponding semantics.
- `@Internal` for properties excluded from input/output fingerprinting.

Proper declarations help Gradle know when a task must re-run, when it can be marked up-to-date, or when outputs can be fetched from the build cache.

## 11. Lazy Configuration Does Not Automatically Enable Incremental Builds

Lazy task registration avoids realizing unnecessary tasks. However, for Gradle to skip a task when inputs have not changed, the task must accurately declare its inputs and outputs.

For example, a task whose `@TaskAction` writes a file without declaring `@OutputFile` fails to give Gradle enough metadata to check outputs as expected.

### 11.1. Up-to-Date Checking

Gradle compares a task's inputs and outputs against the previous run's state. If inputs have not changed and outputs remain valid, the task can be skipped with outcome `UP-TO-DATE`.

### 11.2. Build Cache

The build cache can reuse an equivalent task's outputs when input fingerprints match and the task is configured as cacheable, typically with `@CacheableTask` on custom tasks. This requires the task to be reproducible: the same declared inputs must produce the same outputs.

### 11.3. Undeclared Side Effects Break Correctness

If a task writes additional files outside declared outputs, sends requests, or mutates remote system state, Gradle cannot infer all effects from input/output metadata. The task might be skipped or served from cache while required side effects never occur.

Keep deterministic artifact-producing tasks separate from side-effecting publish/deploy tasks with explicit execution conditions.

## 12. Configuration Cache and Build Cache Are Different Mechanisms

These two caches address two different costs:

| Mechanism | What does it reuse? | Goal |
|---|---|---|
| Configuration cache | Configured build model / task graph | Avoid re-running build configuration |
| Build cache | Task outputs based on input fingerprint | Avoid re-executing reusable tasks |

The configuration cache does not replace the build cache. The build cache does not skip build script evaluation.

### 12.1. Enabling the Configuration Cache

~~~shell
./gradlew test --configuration-cache
~~~

On the first run, Gradle creates a cache entry; subsequent runs can reuse it if configuration inputs remain valid and build logic satisfies configuration cache requirements.

### 12.2. Patterns That Commonly Break the Configuration Cache

- Holding references to `Project`, `Gradle`, or `Script` objects inside task actions.
- Accessing global mutable state not managed by Gradle.
- Using APIs or callbacks incompatible with the configuration cache.
- Reading external data without declaring it or using an appropriate tracking mechanism.
- Relying on callback ordering or cross-invocation process state.

Tasks should receive data through declared properties and use Gradle-supported services when accessing shared resources.

### 12.3. The Configuration Cache Does Not Protect Against Side Effects in Configuration

If a script writes a file during configuration, it may still write the file on the first run. When the configuration cache is reused, the script may not re-run and that side effect will not repeat. Hence, configuration-time side effects are both unpredictable and incompatible with caching models.

## 13. Designing Plugins to Support Lazy Configuration

Plugins should register tasks via providers and configure other tasks through lazy APIs.

~~~kotlin
class DocumentationPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        val extension = project.extensions.create(
            "documentation",
            DocumentationExtension::class.java
        )

        project.tasks.register(
            "generateDocumentation",
            GenerateDocumentation::class.java
        ) { task ->
            task.sourceDirectory.set(extension.sourceDirectory)
            task.outputDirectory.set(extension.outputDirectory)
        }
    }
}
~~~

This condensed example illustrates a plugin creating an extension for user configuration and registering a task lazily. The task type should declare properties using abstract Gradle-managed properties such as `DirectoryProperty`, while the plugin wires extension properties to the task.

### 13.1. Extensions Describe Configuration; Tasks Perform Work

Extensions typically hold values users can customize:

- Source directory.
- Output directory.
- Tool version.
- Feature flags.
- Compiler options.

Tasks receive these values via properties and perform actions when executed. Extensions should not download files, run processes, or write outputs immediately when properties are set.

### 13.2. Avoid `afterEvaluate` for Wiring Tasks

An older pattern waits for all project evaluation to complete before looking up and configuring tasks:

~~~kotlin
afterEvaluate {
    tasks.getByName("compileJava") {
        // Late configuration.
    }
}
~~~

This often breaks laziness, introduces configuration-order dependencies, and can conflict with the configuration cache or other plugins.

Prefer:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.release.set(17)
}
~~~

Or use `configureEach` when applying to multiple tasks. When a plugin needs to react to another plugin, use appropriate plugin callbacks and the Provider API rather than waiting for the whole project to finish configuration.

## 14. Reading Configuration from External Sources

Builds often need to read:

- Gradle properties.
- Environment variables.
- System properties.
- Version catalogs.
- Configuration files.
- Secrets or credentials provided by CI.

### 14.1. Gradle Properties

~~~kotlin
val artifactVersion = providers.gradleProperty("artifactVersion")
    .orElse("0.1.0-SNAPSHOT")
~~~

Values can come from `gradle.properties`, the command line `-PartifactVersion=...`, or property sources supported by Gradle.

### 14.2. Environment Variables

~~~kotlin
val repositoryUrl = providers.environmentVariable("MAVEN_REPOSITORY_URL")
~~~

If a task needs this URL, assign the provider to an input property. If the URL contains credentials, do not log the value and do not expose secrets in output cache keys in a way that leaks sensitive information.

### 14.3. Input Files

~~~kotlin
val settingsFile = layout.projectDirectory.file("release.json")

tasks.register<SomeTask>("readReleaseSettings") {
    inputFile.set(settingsFile)
}
~~~

The task type should annotate the corresponding property with `@InputFile` and declare an appropriate path sensitivity. If the file might not exist, deciding between `@Optional` or failing belongs to the task contract.

### 14.4. Reading External Sources with `ValueSource`

Gradle's `ValueSource` can model a value obtained from an external source and integrate with the Provider API. This is an option when a value must be tracked by Gradle during configuration. Clearly define the `ValueSource`'s inputs, when it is requested, and its configuration cache compatibility.

Do not use `ValueSource` to execute side-effecting business actions such as publishing artifacts, provisioning cloud resources, or updating databases. Those actions belong in separate task executions.

## 15. Dependency Resolution and Repository Access

A dependency declaration does not mean artifacts are downloaded immediately. Gradle can defer resolution until a task needs that configuration.

Things to avoid during configuration:

- Reading `configuration.files`.
- Calling `configuration.resolve()`.
- Iterating `resolvedConfiguration`.
- Reading `singleFile` when the value is not needed immediately.
- Using legacy APIs that force resolution to read metadata in build scripts.

### 15.1. Why Does Early Resolution Cause Problems?

- Unrelated commands still require network access.
- Repository failures halt the entire build before tasks needing dependencies even run.
- The dependency graph is computed at an unnecessary time.
- The configuration cache struggles to track environment-dependent data.
- Build logic becomes harder to test offline.

### 15.2. Passing Classpaths to Tasks

When compile or test tasks need dependencies, use configurations created by plugins and assign them to task properties. The Java plugin already wires standard configurations to compile/test tasks; there is no need to resolve classpaths manually just to pass files to a task.

## 16. Task Ordering and Side Effects

Declaring task relationships helps Gradle construct the graph, rather than relying on incidental ordering.

### 16.1. `dependsOn` Expresses Data Relationships

If `publishDocs` needs files produced by `generateDocs`, declare `dependsOn` and pass the output provider. This expresses that the publish task requires the result of the generate task.

### 16.2. `mustRunAfter` Only Expresses Ordering

If two tasks are independent, yet when both are requested they must run in a certain order, `mustRunAfter` expresses that ordering constraint. It does not automatically cause the earlier task to run.

### 16.3. Avoid Using Ordering to Coordinate Hidden Side Effects

If task B only works when task A has written an undeclared file, the build graph cannot see the data relationship. Declare explicit outputs/inputs or dependencies so Gradle can manage them.

## 17. Lazy Configuration in Multi-Project Builds

In multi-project builds, lazy configuration avoids realizing tasks in unrelated modules.

~~~kotlin
subprojects {
    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
    }
}
~~~

This applies configuration to `Test` tasks across subprojects as they are realized. However, the `subprojects` callback is still part of project configuration and should not contain I/O or external service calls.

### 17.1. Use Providers When Referencing Other Projects

In multi-project builds, use appropriate Gradle APIs to reference tasks and outputs across projects. Avoid directly accessing task instances of another project just to read outputs. Early cross-project references can force other projects to configure or reduce project isolation capabilities.

### 17.2. Isolated Projects

Gradle continues developing project isolation so projects can be configured independently and more concurrently. Build logic that arbitrarily accesses mutable models of other projects may be incompatible with isolation modes. Providers and official plugin APIs express relationships more cleanly.

## 18. Verifying Whether a Build Is Truly Lazy

Do not merely observe that a build succeeds. Observe which tasks are realized and when side effects occur.

### 18.1. Dry Run

~~~shell
./gradlew verifyRelease --dry-run
~~~

Gradle displays the expected task graph without executing task actions. However, Gradle must still run or reuse configuration to build the graph. If a build script has configuration-time side effects, `--dry-run` does not shield against those side effects.

### 18.2. Info Logging and Build Scans

~~~shell
./gradlew test --info
~~~

Detailed logs help observe which tasks executed, were skipped, or were `UP-TO-DATE`. Build scans can provide further insight into configuration, dependency resolution, and task execution when permitted by the environment.

### 18.3. Configuration Cache Reports

~~~shell
./gradlew test --configuration-cache
~~~

Run a second time to verify whether Gradle reuses the configuration cache. When reuse fails, read the report to locate APIs or state accesses causing incompatibility.

### 18.4. Measuring Configuration Time

For large builds, track configuration time before and after applying task configuration avoidance. Do not draw conclusions from a single run: distinguish cold runs, cache hits, daemon warm-up, and dependency resolution.

## 19. Testing Build Logic

Build logic is code and requires testing.

### 19.1. Functional Tests with Gradle TestKit

TestKit lets you create temporary projects, write build scripts, and run Gradle to verify plugin/task behavior.

Cases to check:

- Task does not run when unrequested.
- Task dependencies are pulled into the graph correctly.
- Output providers are passed to consuming tasks.
- Input changes cause the task to re-run.
- Unchanged inputs and valid outputs yield `UP-TO-DATE`.
- Configuration cache is reused on subsequent runs.
- Dependency resolution does not occur when tasks do not need that configuration.

### 19.2. Checking for Side Effects During Configuration

Create a build fixture with a task that writes a marker file in its task action, then run a configuration-only command like `help`. The marker file should not appear if the task did not execute.

For network or process operations, use fake services/processes in tests and confirm they are invoked only when task execution requires them.

### 19.3. Checking Reproducibility

Run the task twice with identical inputs, comparing outputs and task outcomes. Vary one input at a time to confirm fingerprints reflect all data affecting outcomes.

## 20. Code Patterns That Break Laziness

| Pattern causing eager behavior | Impact | Replacement |
|---|---|---|
| `tasks.create(name)` | Instantiates task immediately | `tasks.register(name)` |
| `tasks.getByName(name)` | Realizes task | `tasks.named(name)` |
| `tasks.all { }` | May realize many tasks | `configureEach { }` |
| `withType<T>().all { }` | Realizes all tasks of that type | `withType<T>().configureEach { }` |
| `taskProvider.get()` during configuration | Fetches instance early | Keep provider and use `configure`/`flatMap` |
| `configuration.files` at top level | Resolves dependencies early | Pass configuration into task input |
| Writing files in build script | Configuration-time side effect | Task with output property |
| Running processes at top level | Process runs even if task is unneeded | Task execution |
| HTTP calls at top level | Network accessed during configuration | Task or `ValueSource` with explicit inputs |
| `afterEvaluate` to look up tasks | Late configuration, hard to coordinate | `named`, `configureEach`, providers |

Not every eager API is wrong in every context. The question is whether you are realizing or reading data earlier than necessary.

## 21. Comprehensive Example: Building Tasks with the Provider API

The goal is generating a manifest file containing a version and channel. Values come from Gradle properties, the task runs only when requested, and output resides in the build directory.

~~~kotlin
abstract class GenerateManifest : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:Input
    abstract val channel: Property<String>

    @get:OutputFile
    abstract val manifestFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = manifestFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            "version=" + version.get() + System.lineSeparator() +
            "channel=" + channel.get() + System.lineSeparator()
        )
    }
}

val versionProvider = providers.gradleProperty("appVersion")
    .orElse("1.0.0")

val channelProvider = providers.gradleProperty("releaseChannel")
    .orElse("stable")

tasks.register<GenerateManifest>("generateManifest") {
    version.set(versionProvider)
    channel.set(channelProvider)
    manifestFile.set(layout.buildDirectory.file("release/manifest.txt"))
}
~~~

During configuration, the build merely registers the task and wires providers to properties. The task action runs only if `generateManifest` is requested directly or via a dependency. Gradle knows `version` and `channel` are inputs and `manifestFile` is the output; changing an input causes the task to re-run.

If a publish task needs the manifest, wire the dependency and output:

~~~kotlin
val manifestTask = tasks.named<GenerateManifest>("generateManifest")

tasks.register<Copy>("stageManifest") {
    dependsOn(manifestTask)
    from(manifestTask.flatMap { it.manifestFile })
    into(layout.buildDirectory.dir("staging"))
}
~~~

The build graph expresses the relationship between the two tasks. There is no need to call `manifestTask.get()` or read the manifest file in the build script.

## 22. Lazy Configuration Design Checklist

Before finalizing build logic, ask yourself:

- Are tasks registered using `register`?
- Are other tasks referenced using `named` or `TaskProvider`?
- Is `get()` or `getByName()` called during configuration without real necessity?
- Is `configureEach` used instead of `all` when applying rules in bulk?
- Are providers chained via `map`/`flatMap` instead of read early?
- Are dependency configurations resolved at top level?
- Are files, processes, or network accessed during configuration?
- Do tasks declare complete inputs and outputs?
- Do task actions retain `Project` references or unmanaged state?
- Can the build run again with the configuration cache?
- Do tasks produce reproducible results to support incremental builds and the build cache?
- Do data relationships explicitly use `dependsOn` and output providers?

## 23. Self-Check Exercises

### Exercise 1: Eager or Lazy?

Classify `tasks.create`, `tasks.register`, `tasks.getByName`, `tasks.named`, `tasks.all`, and `tasks.configureEach`. Explain which APIs can force premature task realization.

### Exercise 2: Providers

Given a Gradle property `releaseVersion`, create a provider with a fallback, normalize whitespace using `map`, and assign it to a task's `Property<String>` without calling `get()` during configuration.

### Exercise 3: Task Dependencies

Task `packageApp` produces an archive and task `copyArchive` needs to copy that archive. Wire `TaskProvider`, output providers, and `dependsOn` so Gradle builds the exact graph.

### Exercise 4: Dependency Resolution

A build script reads `configurations.runtimeClasspath.files` at top level. Explain why this can access repositories even when a user runs `help`; propose how to pass the classpath as a task input.

### Exercise 5: Side Effects

A plugin makes an HTTP call to fetch the latest version as soon as `apply()` runs. Identify the problem and propose a design using a task or appropriately managed value source.

### Exercise 6: Configuration Cache and Build Cache

Distinguish the two caches by the type of result reused. Give an example of a task whose output can be cached while build configuration still has to re-run.

### Exercise 7: Testing

Design a Gradle TestKit test proving that running `help` does not execute a file-generating task, whereas running the corresponding task produces the output.

## 24. Key Takeaways

Lazy configuration enables builds to describe tasks and their relationships without instantiating every task or reading every value immediately. Keep `TaskProvider` and `Provider` until a consumer needs the instance or value; use `register`, `named`, `configureEach`, `map`, `flatMap`, and Gradle-managed properties to wire configuration.

The configuration phase should construct the model and task graph. Writing files, running processes, making network calls, resolving dependencies, or mutating systems belong to execution work with explicit inputs, outputs, and conditions. When tasks properly declare inputs/outputs and avoid hidden side effects, Gradle can perform up-to-date checks and reuse the build cache and configuration cache far more reliably.
