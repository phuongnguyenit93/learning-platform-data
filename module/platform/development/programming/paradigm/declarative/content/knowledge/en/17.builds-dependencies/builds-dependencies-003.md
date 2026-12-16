# At Which Stage Does Build Configuration Differ from Task Execution?

## Objectives

After this lesson, you will be able to:

- Distinguish the three main phases of Gradle: initialization, configuration, and execution.
- Explain why a build script can run during configuration even when a task has not been executed.
- Distinguish task registration, task configuration, and task actions.
- Understand how Gradle constructs the task graph from dependency relationships and execution requests.
- Use lazy task registration APIs to avoid creating and configuring unnecessary tasks.
- Use `Provider` and `Property` to pass data without forcing premature value evaluation.
- Distinguish `dependsOn` from task-ordering-only rules.
- Understand task inputs/outputs, incremental builds, up-to-date checks, the build cache, and the configuration cache.
- Identify side effects placed in the wrong phase and causes that make builds hard to reproduce.
- Observe, test, and optimize builds according to the exact phase in which work occurs.

## 1. Core Question: How Does Configuration Differ from Execution?

A build script describes the work a build system can perform: compiling source code, running tests, packaging artifacts, generating documentation, or publishing products.

However, when reading a build script, you need to distinguish at least three kinds of activity:

1. **Declaration and configuration**: describing tasks, plugins, dependencies, inputs, outputs, and relationships between tasks.
2. **Planning**: determining which tasks need to run and a valid dependency order.
3. **Execution**: running actions that actually perform work such as compiling, copying files, or running tests.

In Gradle, these activities are organized into three main phases:

~~~text
Initialization
     |
     v
Configuration
     |
     v
Task graph is ready
     |
     v
Execution
~~~

A statement inside a build script is not automatically task work. The body of a build script is typically evaluated during the configuration phase. A task action only runs during execution when the task is included in the graph and is not skipped.

This is the key distinction between **describing how a build is structured** and **performing the work of the build**.

## 2. The Three Phases of the Gradle Build Lifecycle

### 2.1. Initialization

Initialization determines which builds and projects participate in the current invocation.

Gradle reads the settings script and identifies the root project, subprojects, and included builds as configured. For multi-project builds, this phase establishes the project structure for subsequent phases to process.

Example `settings.gradle.kts`:

~~~kotlin
rootProject.name = "shop-platform"

include("catalog")
include("orders")
include("web")
~~~

The result is a build with a root project and three subprojects. Gradle does not run compilation or tests merely because the projects have been declared.

Initialization is also involved in determining the required build logic and plugins. Details of plugin loading and included builds depend on the build structure, but the primary meaning of this phase is defining the scope of the build.

### 2.2. Configuration

Configuration evaluates the build scripts of participating projects, registers and configures tasks, reads required settings, and builds the task graph for the current request.

Example `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0"

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.register("hello") {
    group = "help"
    description = "Print a greeting when the task runs"

    doLast {
        println("Hello from task execution")
    }
}
~~~

During configuration:

- The Java plugin is applied.
- Project group and version are set.
- Repositories and dependencies are declared.
- The `hello` task is registered.
- Task properties are configured when the task is realized.

The task action inside `doLast` does not run merely because the build script was evaluated. It runs during execution if the `hello` task is in the task graph.

Note also that certain configuration operations can force Gradle to resolve dependencies or read data immediately during configuration. Declaring dependencies does not mean all artifacts are downloaded immediately; resolution usually occurs when a configuration is consumed, though build logic can explicitly force early resolution.

### 2.3. Execution

Execution runs the tasks in the graph according to dependency relationships and scheduling rules.

For example, if the `hello` task is requested:

~~~text
gradle hello
~~~

Gradle performs these high-level steps:

1. Initialization determines the projects.
2. Configuration evaluates build logic and builds the task graph.
3. Execution runs the `hello` task if the task is selected and not skipped.

For a task with actions, its actions run in the order registered by the task. Other tasks in the graph are coordinated according to dependencies and scheduling policies.

Not every task declared in the build runs. Only tasks requested directly or brought into the graph via dependencies, finalizers, and applicable relationships are considered for execution.

## 3. Build Scripts Run During Configuration; Task Actions Run During Execution

Example:

~~~kotlin
println("Evaluating build script")

tasks.register("report") {
    println("Configuring report task")

    doFirst {
        println("First execution action")
    }

    doLast {
        println("Generating report")
    }
}
~~~

We can classify each part:

| Line or block | Phase | Meaning |
|---|---|---|
| `println` at build-script level | Configuration | Runs when the build script is evaluated |
| `tasks.register` | Configuration | Registers a task provider |
| Task configuration block | When the task is realized during configuration | Sets properties and actions |
| `doFirst` | Execution | Action that runs before other actions of the task |
| `doLast` | Execution | Action that runs after previously registered actions |

An important detail: `tasks.register` uses a lazy mechanism. A task is registered without necessarily being created and configured immediately. The configuration block attached to `TaskProvider` is applied when the task is realized. For a task that needs to execute, Gradle typically realizes the task while preparing the graph, before running actions.

Therefore, do not assume every line inside a `register` block runs immediately when `register` is called. Distinguish registering a provider from the moment the task is realized.

### 3.1. Verifying by Running Another Task

Suppose a build has two tasks:

~~~kotlin
tasks.register("alpha") {
    println("Configure alpha")
    doLast {
        println("Execute alpha")
    }
}

tasks.register("beta") {
    println("Configure beta")
    doLast {
        println("Execute beta")
    }
}
~~~

When running only `alpha`, Gradle may not need to realize `beta`. Therefore, the `beta` configuration message may not appear with proper lazy configuration.

This prevents large builds from creating and configuring every task just to run a small target.

## 4. The Task Graph: The Build System Plans Before Running

The task graph is a directed graph representing the tasks that need to run and the relationships between them in the current build.

Example:

~~~text
compileJava
       \
        +--> classes --> jar --> assemble
       /
processResources
~~~

A real graph can have multiple branches:

~~~text
compileJava --------\
                     +--> classes --> jar --> assemble
processResources ---/

classes ------------------\
compileTestJava -----------+--> testClasses --> test --> check
processTestResources -----/
~~~

The task graph is constructed based on the execution request and relationships between tasks. It is not a copy of line order in the build script.

### 4.1. Task Dependencies

A task can declare a dependency on another task:

~~~kotlin
tasks.register("preparePackage") {
    dependsOn("compileJava")
}
~~~

If `preparePackage` runs, Gradle includes `compileJava` in the graph and ensures the dependency executes before the dependent task according to task dependency rules.

In practice, prefer using task providers or output providers when possible so relationships are expressed via data while preserving laziness.

### 4.2. `dependsOn` Differs from Declaration Order

Placing task A before task B in the file does not automatically create a dependency of A before B.

~~~kotlin
tasks.register("first")
tasks.register("second")
~~~

These two lines merely register tasks. Without a dependency or ordering rule, there is no contract that `first` must run before `second`.

If `second` needs `first`'s output, express the dependency and corresponding output data.

### 4.3. Ordering Rules Do Not Pull Tasks into the Graph

Gradle provides ordering mechanisms such as:

- `mustRunAfter`: if both tasks are already in the graph, requires the current task to run after the specified task.
- `shouldRunAfter`: suggests an order, though Gradle may ignore it if needed to avoid cycles or for scheduling.
- `finalizedBy`: specifies a finalizer task to run after the finalized task according to Gradle semantics.

Ordering rules are not the same as `dependsOn`. For instance, `mustRunAfter` does not mean the referenced task will be automatically added to the graph.

Use `dependsOn` when a task genuinely requires another task to run. Use an ordering rule when both are already selected but need a relative order.

### 4.4. Finalizer Tasks

A task can declare a task to clean up or collect results after it runs:

~~~kotlin
val cleanup = tasks.register("cleanupTemp") {
    doLast {
        println("Remove temporary resources")
    }
}

tasks.register("integrationTest") {
    finalizedBy(cleanup)
    doLast {
        println("Run integration tests")
    }
}
~~~

Finalizers are often useful for cleaning temporary resources, collecting reports, or releasing a test environment. Ensure cleanup is safe when the main task fails or is canceled under execution policies.

## 5. Eager vs. Lazy Task Registration

Gradle provides task registration APIs in two general styles.

### 5.1. Eager Task Creation

~~~kotlin
tasks.create("generateDocs") {
    group = "documentation"
}
~~~

Eager creation constructs the task immediately when that build logic snippet executes. If a build has many plugins and tasks, creating all tasks early can slow down configuration.

Certain eager APIs like `getByName` or `all` can also force early task realization.

### 5.2. Lazy Task Registration

~~~kotlin
tasks.register("generateDocs") {
    group = "documentation"
}
~~~

`register` returns a `TaskProvider`. The task may remain uncreated until needed.

Benefits:

- Unselected tasks may never need to be realized.
- Plugins can register tasks without forcing the project to instantiate every task.
- Gradle has more opportunities to optimize configuration.
- Large builds can reduce configuration time and memory usage.

### 5.3. Finding Tasks Lazily

Use `named` to obtain a provider:

~~~kotlin
val compileTask = tasks.named("compileJava")
~~~

Use `configureEach` to configure tasks of the same type as they are realized:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

Avoid calling `get` or `getByName` when you do not need the instance immediately, as doing so can force premature task realization.

### 5.4. Task Avoidance

Task avoidance is the principle of avoiding creating or configuring unnecessary tasks.

For example, plugins should register tasks with `register` rather than eagerly creating all tasks. When another task needs an output, wire the provider instead of calling `get` to read the value during configuration.

Task avoidance does not mean skipping necessary configuration of tasks that actually run. It simply defers creation and configuration until there is a real reason to need them.

## 6. `Provider` and `Property`: Keeping Data Lazy

Gradle provides the Provider API to describe values that can be computed or fetched from another source at the appropriate time.

A `Provider` represents a value that may not yet be determined immediately. A `Property` is a configurable provider that can receive a value or be wired from another provider.

Example:

~~~kotlin
val appVersion = providers.gradleProperty("appVersion")
    .orElse("dev")

tasks.register("printVersion") {
    inputs.property("appVersion", appVersion)

    doLast {
        println("Version: " + appVersion.get())
    }
}
~~~

The value is declared as a provider. The task action reads the value at execution time. It does not need to be resolved when the build script is evaluated.

### 6.1. Avoid Calling `get` Too Early

~~~kotlin
val versionValue = providers.gradleProperty("appVersion").get()
~~~

Calling `get` during configuration forces Gradle to resolve the value at that moment. This can break laziness, force early reading of configuration sources, and affect configuration cache compatibility.

Not every `get` call is wrong. Call it when the value is genuinely needed, typically inside a task action or at an API point requiring a resolved value.

### 6.2. Wiring One Task's Output to Another Task's Input

Suppose `GenerateManifest` creates a file and `PublishManifest` needs that file.

~~~kotlin
abstract class GenerateManifest : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("manifest-version=1")
    }
}

abstract class PublishManifest : DefaultTask() {
    @get:InputFile
    abstract val manifestFile: RegularFileProperty

    @TaskAction
    fun publish() {
        val file = manifestFile.get().asFile
        println("Publishing " + file.name)
    }
}

val generateManifest = tasks.register<GenerateManifest>("generateManifest") {
    outputFile.set(layout.buildDirectory.file("generated/manifest.txt"))
}

tasks.register<PublishManifest>("publishManifest") {
    manifestFile.set(generateManifest.flatMap { it.outputFile })
}
~~~

The output provider from the manifest-generating task is wired to the input property of the publish task. Gradle can infer the producer dependency from the output provider passed to the input, while also knowing which files are inputs and outputs of each task.

This is cleaner than manually assembling paths and invoking other tasks via manual logic.

## 7. Task Actions Are Where Work Happens

A task can have one or more actions. Actions run during execution when the task is actually executed.

~~~kotlin
tasks.register("packageInfo") {
    doFirst {
        println("Prepare package")
    }

    doLast {
        println("Write package metadata")
    }
}
~~~

A task action can:

- Read declared inputs.
- Transform data.
- Write declared outputs.
- Invoke a compiler or external tool.
- Generate reports.
- Perform a deployment operation if that is the task's responsibility.

Keep task configuration declarative and move actual work into task actions or appropriate services.

### 7.1. Do Not Perform Heavy Work During Configuration

Poor example:

~~~kotlin
val sourceText = file("src/main/resources/data.json").readText()
val remoteVersion = URL("https://example.invalid/version").readText()

tasks.register("generate") {
    doLast {
        println(sourceText)
        println(remoteVersion)
    }
}
~~~

File reads and network calls at the build-script top level run during configuration. That can force every build invocation to perform I/O, even when the `generate` task is not requested.

A better structure is to make files and parameters task inputs, then read them inside the task action. If data from an external service is needed, handle it inside a task or dedicated plugin/service with clear timeout, retry, and caching policies.

### 7.2. Configuration Is Not the Place for Arbitrary Side Effects

Avoid:

- Calling external APIs merely while configuring the project.
- Provisioning cloud resources during build script evaluation.
- Writing output files into source directories.
- Mutating databases or sending notifications.
- Reading unstable data without declaring an input.
- Performing work contingent on which task was selected.

Configuration should define the build model. Execution performs the work requested by the graph.

## 8. Inputs and Outputs Make Tasks Evaluable

Gradle needs to know what a task reads and produces in order to decide whether the task must re-run, can be skipped, or can fetch results from a cache.

For custom tasks, you can declare:

- Input properties with `@Input`.
- Input files with `@InputFile` or `@InputFiles`.
- Output files with `@OutputFile`.
- Output directories with `@OutputDirectory`.
- Input directories with `@InputDirectory`.
- Other annotations depending on data types and semantics.

Example:

~~~kotlin
@CacheableTask
abstract class RenderTemplate : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val templateFile: RegularFileProperty

    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun render() {
        val template = templateFile.get().asFile.readText()
        val result = template.replace("{{title}}", title.get())

        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(result)
    }
}
~~~

Input and output properties help Gradle understand what data the task depends on and what results it produces.

### 8.1. Why Is Complete Declaration Necessary?

If a task reads a file without declaring it as an input, Gradle may fail to detect that its content changed.

If a task writes a file without declaring an output, Gradle cannot manage that output as expected for incremental builds or the build cache.

A task with incomplete input/output declarations can be falsely marked `UP-TO-DATE` or return stale cached outputs.

### 8.2. Tasks Must Be Determinable from Inputs

For a task to be safely cacheable, its result should be determined by:

- The task implementation.
- Declared inputs.
- Managed toolchains or tool dependencies.
- Explicitly described environment parameters if they affect the outcome.

If a task reads environment variables, the current time, files outside the project, or network data without corresponding declarations, results can vary even when Gradle believes inputs are unchanged.

## 9. Incremental Builds and Task Outcomes

Gradle can avoid re-executing a task when inputs and outputs have not changed according to the task model.

Common outcomes:

| Outcome | General meaning |
|---|---|
| EXECUTED | The task action ran |
| UP-TO-DATE | Inputs/outputs have not changed per Gradle's checks, so re-running is unnecessary |
| FROM-CACHE | Outputs were retrieved from the build cache |
| NO-SOURCE | No matching source inputs to process |
| SKIPPED | Task was skipped due to a condition or configuration |
| FAILED | Task executed and failed |

Displayed outcome names can depend on version and reporting mode. The important point is that a task does not always run its action in every build.

### 9.1. Up-to-Date Checks

Gradle compares known input and output snapshots with the current state. If a task has declared inputs/outputs and no changes require processing, the task can be marked `UP-TO-DATE`.

This differs from a task not being in the graph. An unrequested task does not participate in execution; an `UP-TO-DATE` task is in the graph but does not need to run its action.

### 9.2. Incremental Tasks

A task can support incremental inputs to process only changed portions. This requires appropriate task APIs and logic; it does not happen automatically just by using `@InputFiles`.

For tasks processing large file sets, incremental input APIs can report added, modified, or removed files. However, the task must properly handle deletions and inter-file relationships.

## 10. Build Cache and Configuration Cache Are Two Different Things

These two caching mechanisms are frequently confused.

### 10.1. Build Cache

The build cache stores outputs of cacheable tasks keyed by a hash computed from the implementation and relevant inputs.

When a task has inputs equivalent to a previous run and its outputs are reusable, Gradle can fetch outputs from the local or remote build cache.

~~~text
Task implementation + declared inputs
                |
                v
            Cache key
                |
        +-------+-------+
        |               |
        v               v
   Cache hit         Cache miss
        |               |
        v               v
 Restore outputs    Execute task
                        |
                        v
                    Store outputs
~~~

Not every task is automatically cached. A task needs a suitable contract and is typically annotated with `@CacheableTask` when its implementation can safely reuse outputs.

### 10.2. Configuration Cache

The configuration cache stores the build configuration result so subsequent runs can reuse the configuration model and avoid re-evaluating build scripts when relevant conditions have not changed.

You can try enabling it with:

~~~text
gradle build --configuration-cache
~~~

The configuration cache targets configuration overhead. It is not a store for task compilation or test outputs.

Tasks and plugins must follow configuration cache compatibility requirements. For instance, do not hold or arbitrarily access the Gradle `Project` model from a task action; pass needed data as task properties or use supported service APIs.

### 10.3. Comparing the Two Caches

| Criterion | Build cache | Configuration cache |
|---|---|---|
| Reuses | Task outputs | Configuration results and task graph |
| Reduces cost of | Task execution | Build script evaluation and configuration |
| Key requirement | Deterministic inputs/outputs and task implementation | Compatible build logic and plugins |
| When task inputs change | May cause a cache miss | May still reuse configuration if the change does not affect configuration |
| When build logic changes | May affect task cache keys | Usually invalidates the configuration cache entry |

A build can benefit from both mechanisms, as they solve two different kinds of overhead.

## 11. Configuration Cache Changes How Build Logic Is Written

When the configuration cache is enabled, Gradle must store and restore configuration state. Therefore, build logic must explicitly describe needed data and avoid unsupported interactions with the Gradle model.

Good practices:

- Register tasks using lazy APIs.
- Use `Property` and `Provider` for configuration values.
- Put inputs/outputs into task properties.
- Do not access `Project` or unsupported model objects from task actions.
- Avoid holding mutable global state across projects.
- Use supported Gradle services instead of ad-hoc access.
- Check configuration cache warnings in builds.

For example, instead of a task action reading the project directory via a closure capturing `Project`:

~~~kotlin
tasks.register("showBuildDir") {
    doLast {
        println(layout.buildDirectory.get().asFile)
    }
}
~~~

pass the needed value as a task property when designing custom tasks. Then the task action depends on explicit data and is easier for Gradle to manage.

Simple example syntax does not cover every compatibility rule. For real plugins, use APIs supported by Gradle for your target version and resolve diagnostics emitted by the configuration cache.

## 12. Dependency Declaration vs. Dependency Resolution

Dependency management also distinguishes between description and fetching actual artifacts.

Example:

~~~kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

This adds dependencies to configurations. It does not necessarily download all artifacts right at the declaration line.

When a task needs a compile classpath or test runtime classpath, Gradle resolves the corresponding configuration. Resolution may occur during configuration if build logic demands the value immediately, or later when a task consumes the configuration.

### 12.1. What Is a Configuration?

In Gradle dependency management, a configuration is a set of dependencies with a specific purpose and attributes.

Examples:

- `implementation`: dependencies required to compile and run the module under Java plugin semantics.
- `compileOnly`: dependencies required at compile time but not placed on the standard runtime classpath.
- `runtimeOnly`: dependencies required only at runtime.
- `testImplementation`: dependencies for compiling and running test code.
- `annotationProcessor`: dependencies dedicated to annotation processors.

Configurations can have declarable, resolvable, or consumable roles depending on usage. Do not treat every configuration as an arbitrary dependency list that can be resolved freely.

### 12.2. Dependency Graph

Gradle resolves dependencies into a graph of modules and versions:

~~~text
application
    |
    +--> library-a:2.1
    |       |
    |       +--> common:1.4
    |
    +--> library-b:3.0
            |
            +--> common:2.0
~~~

If two branches request different versions, Gradle applies conflict resolution along with constraint, platform, or resolution strategy rules to select the appropriate version per the configured model.

The dependency graph is an artifact/module graph. The task graph is a build work graph. The two graphs are related but not identical.

### 12.3. Do Not Resolve Dependencies Arbitrarily During Configuration

Operations that force early resolution can slow down configuration and reduce configuration cache effectiveness.

Let tasks declare the configurations or file collections they need, allowing Gradle to resolve at the appropriate time. Avoid reading entire dependency file collections at the build-script level merely to print or inspect a value.

## 13. Maven and Gradle: Two Different Ways to Organize Lifecycles

Maven is typically described through build lifecycles and phases. For example, the default lifecycle has phases such as:

The diagram below lists only representative phases and omits intermediate ones.

~~~text
validate
   |
   v
compile
   |
   v
test
   |
   v
package
   |
   v
verify
   |
   v
install
   |
   v
deploy
~~~

When invoking a phase such as `package`, Maven executes preceding phases in the same lifecycle and runs plugin goals bound to the corresponding phases.

Gradle has an initialization, configuration, and execution model in which the task graph is built from requested tasks and dependency/ordering rules.

| Aspect | Maven | Gradle |
|---|---|---|
| Unit of work | Plugin goal bound to a lifecycle phase | Task with actions and dependencies |
| Planning model | Lifecycle phases and goal binding | Task graph |
| Configuration | POM, plugin configuration, profiles | Build scripts, plugins, properties, providers |
| Ordering | By lifecycle and goal configuration | By dependency graph and ordering rules |
| Lazy task optimization | Not the same task-avoidance model as Gradle | `register`, `TaskProvider`, `configureEach` |
| Caching | Own mechanisms per plugin/build ecosystem | Build cache and configuration cache |

Do not apply Maven phase names directly to describe Gradle's configuration/execution phases. Both are declarative build systems to some degree, but their planning and execution models differ.

## 14. Which Operations Belong in Which Phase

| Operation | Appropriate phase | Reason |
|---|---|---|
| Setting project group/version | Configuration | Part of the build model |
| Declaring plugins and repositories | Initialization/configuration depending on type | Defines build logic and dependency sources |
| Registering tasks | Configuration | Creates work descriptions |
| Configuring task inputs/outputs | Configuration when the task is realized | Describes the task contract |
| Building the task graph | End of configuration | Plans dependencies |
| Reading sources to compile | Execution | Work of the compile task |
| Running tests | Execution | Task action |
| Writing a JAR | Execution | Produces task output |
| Reading input files inside a task action | Execution | Uses runtime execution data |
| Calling a deploy API | Execution of the deploy task | Side effect tied to requested work |
| Reading a provider value | Where the value is actually needed | Avoids unnecessary early resolution |

Activities such as plugin resolution or dependency resolution may appear earlier than expected depending on how build logic uses them. The key is not to mechanically assign every I/O or network activity to execution without nuance.

## 15. Common Mistakes When Confusing Configuration and Execution

### 15.1. An Unrequested Task Still Performs Work

If you read files, make network calls, or write outputs at the build-script level, those operations can occur even when the relevant task is not in the graph.

Fix: move the work into a task action and declare inputs/outputs.

### 15.2. Tasks Are Configured Prematurely

Using `create`, `getByName`, or eager APIs in plugins can cause many tasks to be realized even when they do not need to run.

Fix: use `register`, `named`, and `configureEach` where appropriate.

### 15.3. Dependencies Are Missing from the Graph

If task B needs task A's output but build logic merely assumes A ran earlier, Gradle may schedule incorrectly or omit A from the graph.

Fix: wire the output provider to the input property or declare explicit dependencies.

### 15.4. Using Ordering Rules Instead of Dependencies

`mustRunAfter` does not add a task to the graph. If B strictly requires A, use `dependsOn` or appropriate producer/consumer wiring.

### 15.5. Build Is Not Up-to-Date Despite Unchanged Inputs

Causes can include undeclared outputs, tasks always writing new files, or hidden inputs not properly modeled.

Fix: declare full inputs/outputs and make the task deterministic with respect to its inputs.

### 15.6. Cache Returns Stale or Wrong Results

If a task reads environment variables or external files without declaring them, Gradle cannot tell that the result depends on that data.

Fix: turn all factors affecting results into inputs or disable caching for tasks with side effects that cannot be safely reused.

### 15.7. Configuration Cache Cannot Be Stored

Plugins or build scripts may hold references to the Gradle model, access files, or touch state in incompatible ways.

Fix: read diagnostics, use providers/properties and supported APIs, and separate configuration data from task actions.

## 16. Observing and Diagnosing by Phase

When a build is slow or behaves unexpectedly, determine which phase consumes time.

Useful tools:

~~~text
gradle help --profile
gradle build --info
gradle build --scan
gradle build --dry-run
gradle build --configuration-cache
~~~

General meanings:

- `help` can be used to observe configuration cost without requesting heavy build tasks.
- `--profile` generates a build timing report according to the Gradle version's capabilities.
- `--info` increases log verbosity to observe tasks and dependency resolution.
- `--scan` creates a build scan if the environment and policy permit.
- `--dry-run` shows expected tasks without executing task actions like a normal build.
- `--configuration-cache` tests or uses the configuration cache.

Build scans may contain environment, project, and dependency details. Only publish or share them according to your organization's security policies.

### 16.1. Distinguishing Three Types of Time

- **Initialization time**: time spent identifying the build and projects.
- **Configuration time**: time spent evaluating build logic, registering/realizing tasks, and building the graph.
- **Execution time**: time spent running task actions, including compile, test, package, or deploy.

If no tasks run yet the build is still slow, inspect configuration. If tasks re-run despite unchanged inputs, inspect inputs/outputs and caching. If tasks wait on dependencies or providers, inspect the graph and dependency resolution.

### 16.2. Dry Run Does Not Verify All Behavior

A dry run is useful to inspect the task graph and expected order. It does not prove task actions will succeed, outputs are correct, or side effects are safe.

Combine it with tests, real builds in appropriate environments, and task outcome inspection.

## 17. Reproducibility and Build Safety

Declarative builds can only yield reliable results when inputs are controlled.

A build can depend on:

- Gradle Wrapper version.
- JDK and toolchain versions.
- Plugin versions.
- Dependency modules and artifacts.
- Allowed repositories.
- Build properties and environment variables.
- Input file contents.
- Operating system or architecture if tasks have platform dependencies.

### 17.1. Locking Toolchains and Dependencies

You should:

- Commit the Gradle Wrapper and use the wrapper to run builds.
- Declare appropriate Java toolchains.
- Lock key plugin and dependency versions.
- Use dependency locking when resolved versions must be pinned.
- Use dependency verification to validate checksums or signatures per policy.
- Restrict dynamic versions like `1.+` in builds requiring reproducibility.
- Manage repositories explicitly.

Dependency locking and dependency verification solve different problems: locking records selected versions; verification checks artifact integrity or authenticity against configured metadata.

### 17.2. Task Actions Should Be Safely Repeatable

A task may re-run due to input changes, cache misses, retries, or explicit rerun requests.

Tasks should:

- Write outputs into a build directory owned by the task.
- Avoid modifying source files outside their contract.
- Handle stale output files cleanly.
- Avoid depending on arbitrary execution order.
- Avoid creating duplicate side effects on retries.
- Avoid using timestamps or random values unless declared and necessary.

For deploy or publish tasks, treat them as operations with external side effects and design for idempotency, access control, and execution conditions.

## 18. Testing Build Logic

Testing build logic should verify both configuration and task behavior.

### 18.1. Testing the Task Graph

Create a small fixture with two dependent tasks. Verify that requesting the consumer task includes the producer in the graph and runs it first.

Also verify that unrelated tasks are not unexpectedly pulled into the graph.

### 18.2. Testing Task Inputs and Outputs

Vary inputs and check:

- First run executes the task.
- Second run with unchanged inputs can be `UP-TO-DATE`.
- Changing an input causes the task to re-run.
- Deleting or modifying outputs is handled properly by Gradle.
- Cache hits restore the right outputs if the task is cacheable.

### 18.3. Testing Configuration Avoidance

For a plugin with multiple tasks, request only one task and observe whether unrelated tasks are realized. Avoid side effects inside task configuration so this check is meaningful.

### 18.4. Testing the Configuration Cache

Run the build once with the configuration cache, then run the same request again and verify whether Gradle reuses the entry or reports compatibility issues.

Modify relevant configuration inputs and verify the entry is invalidated when necessary.

### 18.5. TestKit

Gradle TestKit supports testing plugins and build logic by creating build fixtures, running Gradle, and inspecting outputs and task outcomes. This is the right way to verify that plugins work in a real build rather than merely unit-testing isolated functions.

## 19. Common Misconceptions

**"Writing a task in a build script means the task runs immediately."** Incorrect. Task registration and configuration differ from running task actions.

**"Every line in `tasks.register` runs immediately when `register` is called."** Incorrect. `TaskProvider` supports lazy realization; task configuration is applied when the task is realized.

**"A task written earlier runs earlier."** No such guarantee exists. The dependency graph and ordering rules determine execution relationships.

**"`mustRunAfter` automatically runs the referenced task."** Incorrect. Ordering rules do not replace `dependsOn`.

**"Declaring a dependency downloads artifacts immediately."** Not necessarily. Dependency declarations add requirements to a configuration; resolution happens when the configuration is consumed or forced to resolve.

**"Configuration cache and build cache are the same."** Incorrect. One reuses configuration results; the other reuses task outputs.

**"A task with `@Input` is automatically incremental."** Incorrect. Annotations declare contracts; incremental processing requires appropriate logic and APIs.

**"`UP-TO-DATE` means the task is not in the graph."** Incorrect. A task can be in the graph while its action does not need to run because inputs/outputs are unchanged.

**"Task actions can read anything from `Project`."** Avoid this. It makes tasks hard to test and breaks configuration cache compatibility. Pass data via properties and appropriate services.

**"A build succeeding on a personal machine is reproducible."** Not sufficient. You must control the wrapper, toolchain, plugins, dependencies, repositories, and environment inputs.

## 20. Workflow for Reading and Designing Build Scripts

When reading or writing build logic, follow this sequence:

1. **Identify build structure**: root project, subprojects, and included builds.
2. **Read plugins and project configuration**: identify metadata set during configuration.
3. **Locate task registrations**: distinguish `create` from `register` and eager from lazy.
4. **Locate task actions**: identify which code only runs during execution.
5. **Trace the task graph**: follow `dependsOn`, output/input providers, finalizers, and ordering rules.
6. **Check `Provider`/`Property` usage**: avoid resolving values prematurely.
7. **Check inputs/outputs**: verify tasks have enough metadata for safe up-to-date checks and caching.
8. **Classify side effects**: move I/O and external operations into appropriate tasks or services.
9. **Observe each phase**: measure initialization, configuration, and execution separately.
10. **Test the task graph and outcomes**: verify which tasks run, their order, and skip conditions.
11. **Verify caching**: distinguish configuration cache from build cache.
12. **Lock build inputs**: wrapper, toolchain, plugins, dependencies, and repositories to improve reproducibility.

## Conclusion

In Gradle, initialization determines the build and participating projects; configuration evaluates build logic, registers and configures tasks, and constructs the task graph; execution runs actions of selected tasks. Declaring a task does not mean its action runs immediately, and line order in a build script does not replace the dependency graph.

Lazy APIs like `register`, `named`, `configureEach`, `Provider`, and `Property` defer task creation and value resolution until needed. The task graph expresses dependencies and ordering; the input/output contract enables Gradle's up-to-date checks, incremental builds, and build cache. The configuration cache optimizes reusing configuration results, while the build cache reuses task outputs.

To keep builds predictable, place descriptions and wiring in configuration, put actual work inside task actions, declare inputs and outputs completely, and control every data source affecting outcomes. When phases are properly separated, a build script becomes a declarative model that can be planned, optimized, tested, and reproduced.
