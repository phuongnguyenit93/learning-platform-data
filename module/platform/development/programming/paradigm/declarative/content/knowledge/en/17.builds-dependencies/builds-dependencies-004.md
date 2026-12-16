# Gradle DSL Combines Declarative Configuration with Imperative Code

A Gradle build script often looks like a configuration file: we declare plugins, repositories, dependencies, tasks, and relationships between tasks. Yet a build script is actually a program evaluated by Gradle to construct the build model. It can contain expressions, variables, functions, conditionals, loops, and blocks of code that execute when tasks run. Thus, the Gradle DSL combines describing desired outcomes with the ability to write imperative code when needed.

The declarative part lets readers describe what the build must contain and which relationships must hold. The Gradle engine analyzes that model, resolves dependencies, builds the task graph, and selects an execution order. The imperative part allows customizing how calculations are performed or carrying out a specific action. The key is placing code in the right phase: build configuration to describe the model, and task actions to perform work when tasks run.

## 1. What Is the Gradle DSL?

A DSL (Domain-Specific Language) is a language designed for a specific problem domain. Gradle provides a DSL to describe software builds: plugins, dependencies, source sets, tasks, artifacts, and relationships between steps.

Kotlin DSL example:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.example:core-library:1.2.3")
    testImplementation("org.example:test-library:1.2.3")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This script describes:

- The project uses the Java plugin.
- Dependencies are fetched from Maven Central.
- The core library belongs to the compile/runtime classpath of the main source set under the `implementation` configuration.
- The test library belongs only to the test classpath under `testImplementation`.
- The `test` task uses the JUnit Platform.

The author does not manually invoke `javac`, locate JAR files, construct classpaths, and run tests step by step. Plugins and the Gradle engine interpret the declarations and set up the necessary tasks and relationships.

Even so, this remains an executable build script. Kotlin DSL is Kotlin compiled and evaluated in Gradle's context; Groovy DSL is Groovy executed in Gradle's context. Calls like `plugins`, `dependencies`, and `tasks` are APIs/DSLs provided by Gradle, not pure declarative syntax like YAML.

## 2. How Do the Declarative and Imperative Parts Differ?

The **declarative part** describes the desired state or relationships:

- Which plugins are applied.
- Which dependencies belong to which configurations.
- Which tasks need to be registered.
- Which tasks depend on other tasks.
- What inputs and outputs a task has.
- Which conditions determine whether a component is configured.

The **imperative part** describes a concrete sequence of operations:

- Reading each file and processing its contents.
- Invoking an external process.
- Writing files using a custom algorithm.
- Iterating over data and computing results.
- Performing an action inside a task action.

Both approaches commonly appear together in a build:

~~~kotlin
tasks.register("reportBuild") {
    group = "reporting"
    description = "Print build information when the task runs"

    doLast {
        println("Build version: " + project.version)
    }
}
~~~

`group` and `description` declare task metadata. `doLast` registers an imperative action that will run in the execution phase when the task is selected. The `println` line does not run just because the task was registered; it runs when the task action executes.

The Gradle DSL does not force every build to be purely declarative or purely imperative. The goal is to declare what the engine can understand and optimize, and use imperative logic only where a concrete algorithm or action is needed.

## 3. Two Main DSLs: Groovy and Kotlin

Gradle provides two common ways to write build scripts:

| Feature | Groovy DSL | Kotlin DSL |
|---|---|---|
| Build file | `build.gradle` | `build.gradle.kts` |
| Underlying language | Groovy | Kotlin |
| Typing | Flexible, leaning toward dynamic typing. | Static typing, leveraging the compiler and IDE. |
| Syntax | Can be concise, with many closure conventions. | Parentheses and lambdas are usually more explicit. |
| Name/API errors | Some errors appear only when the script is evaluated. | Many errors are caught earlier when compiling the script. |
| IDE support | Has completion and navigation, depending on type inference. | Usually offers stronger type-based completion and navigation. |

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:core-library:1.2.3'
    testImplementation 'org.example:test-library:1.2.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Kotlin DSL:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.example:core-library:1.2.3")
    testImplementation("org.example:test-library:1.2.3")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

Both DSLs operate on the Gradle model. Choosing Kotlin does not turn a build into purely declarative configuration; choosing Groovy does not automatically make a build more imperative. The main differences lie in the language, type checking, syntax, and developer experience.

Do not mix Groovy syntax into Kotlin DSL files or vice versa. For instance, single-quoted strings and Groovy closure syntax are not equivalent in Kotlin.

## 4. The Gradle Build Lifecycle

Gradle processes a build in three general phases:

1. **Initialization:** identifies builds, reads settings, and discovers projects and included builds.
2. **Configuration:** evaluates build scripts, applies plugins, registers/configures tasks, and constructs the dependency model.
3. **Execution:** runs task actions of tasks belonging to the selected task graph.

~~~text
Initialization
  - read settings
  - identify root project and subprojects
  - discover included builds
          |
          v
Configuration
  - evaluate build scripts
  - apply plugins
  - declare dependencies and tasks
  - determine task graph
          |
          v
Execution
  - run task actions per graph
  - check up-to-date / build cache
  - produce outputs
~~~

A statement at the top level of a build script normally runs during the configuration phase. Therefore, if you put commands that read large files, make HTTP calls, or spawn processes at the top level, that work may run every time Gradle configures the project, even if the corresponding task does not run.

Conversely, content inside `doLast` or `@TaskAction` belongs to the execution phase. Distinguish registering an action from executing that action.

## 5. Applying Plugins and Configuring Projects

Plugins extend the Gradle model by adding tasks, configurations, extensions, conventions, or build rules.

~~~kotlin
plugins {
    java
    application
}

application {
    mainClass = "com.example.Main"
}
~~~

The Java plugin adds source sets, dependency configurations, and tasks such as `compileJava`, `processResources`, `classes`, `jar`, and `test`. The Application plugin adds the ability to run the application and package a distribution. Declaring plugins tells the engine which capabilities the project requires.

The `plugins` block at the top of a build script follows special rules and is processed early by Gradle to resolve plugins. Applied plugins can modify the model used by subsequent DSL blocks. In reusable build logic, prefer plugins with explicit names and versions, avoiding scripts that implicitly rely on hard-to-trace import orders.

### Plugins DSL vs. `apply(plugin = ...)`

For new projects, the `plugins` block is generally preferred:

~~~kotlin
plugins {
    id("org.example.quality") version "1.0"
}
~~~

Applying plugins via the imperative API still exists:

~~~kotlin
apply(plugin = "java")
~~~

The Plugins DSL supports plugin resolution and versioning via the `plugins` block mechanism, whereas `apply(plugin = ...)` only applies a plugin already on the classpath. The two approaches are not interchangeable in all situations; follow the guidance for the plugin and build structure in use.

## 6. Dependency Declarations vs. Task Dependency Declarations

The word "dependency" appears in two different contexts:

- **Library dependency:** libraries that source code or runtime needs.
- **Task dependency:** a task that must run before or provide inputs to another task.

Declaring libraries:

~~~kotlin
dependencies {
    implementation("org.example:core-library:1.2.3")
    runtimeOnly("org.example:database-driver:2.0.0")
    testImplementation("org.example:test-library:1.2.3")
}
~~~

Declaring task relationships:

~~~kotlin
val generateMetadata = tasks.register<Copy>("generateMetadata") {
    from("src/metadata")
    into(layout.buildDirectory.dir("metadata"))
}

tasks.register<Zip>("packageDistribution") {
    from(layout.buildDirectory.dir("metadata"))
    dependsOn(generateMetadata)
}
~~~

`implementation` does not mean a task named `implementation` must run beforehand. It is a dependency configuration used to construct classpaths and participate in dependency resolution. The Java plugin uses these configurations to configure the corresponding compile, test, and runtime tasks.

`dependsOn` expresses a relationship between tasks. When `packageDistribution` is selected, Gradle also places `generateMetadata` into the task graph and executes it before the dependent task per that relationship.

### Task Ordering Is Not the Same as Task Dependency

Common APIs:

- `dependsOn`: declares a task required for the current task to complete; the dependency task is pulled into the graph.
- `mustRunAfter`: if both tasks are in the graph, the current task must run after the specified task; it does not add the other task to the graph itself.
- `shouldRunAfter`: suggests an order when possible, but may be ignored to resolve conflicts or optimize scheduling.
- `finalizedBy`: registers a finalizer task to run after the finalized task under Gradle's rules.

Example:

~~~kotlin
val integrationTest = tasks.register("integrationTest")
val startTestServer = tasks.register("startTestServer")
val stopTestServer = tasks.register("stopTestServer")

integrationTest.configure {
    dependsOn(startTestServer)
    finalizedBy(stopTestServer)
}
~~~

Here `startTestServer` is a genuine dependency. `stopTestServer` is a finalizer attached to `integrationTest`. If only `mustRunAfter(stopTestServer)` were used, Gradle would not automatically add `stopTestServer` to the task graph.

## 7. Tasks Are Work Descriptions and Execution Actions

A task is the unit of work in Gradle. A task can declare:

- `group` and `description` for user discoverability.
- Input files, input properties, and output files.
- Dependencies on other tasks.
- Actions that perform work.
- Conditions or rules specifying whether the task should run.

Simple task example:

~~~kotlin
tasks.register("printEnvironment") {
    group = "help"
    description = "Print build environment"

    doLast {
        println("Gradle task is running")
        println("Java version: " + System.getProperty("java.version"))
    }
}
~~~

When running:

~~~bash
./gradlew printEnvironment
~~~

Gradle configures the project, builds a task graph containing `printEnvironment`, and executes the registered action.

A task can have multiple actions. `doFirst` and `doLast` append or prepend actions to the execution list. However, for work with clear inputs/outputs and reuse potential, create a task type instead of cramming extensive logic into a `doLast` closure.

## 8. Configuration Actions vs. Task Actions

This is an essential boundary when combining declarative and imperative styles:

~~~kotlin
tasks.register("buildReport") {
    // Configuration action: configures the task model
    group = "reporting"
    description = "Generate build report"

    // Execution action: runs when the task is executed
    doLast {
        println("Generating report")
    }
}
~~~

The block passed to `tasks.register` is a configuration action used to configure the task model when the task is realized. `doLast` is a task action executed during the execution phase.

Do not perform heavy work inside configuration actions:

~~~kotlin
// Avoid: reading files or spawning processes during build configuration
val generated = file("input.txt").readText()

tasks.register("processInput") {
    doLast {
        println(generated)
    }
}
~~~

If a project has many tasks and subprojects, top-level code like this can execute during every configuration, even when `processInput` is not selected. Moreover, the data is read prematurely and may not reflect the state at task execution time.

Move reading and processing into a task action or a custom task type, declaring that file as an input so Gradle tracks it.

## 9. Lazy Configuration and `TaskProvider`

Gradle supports lazy task registration so tasks are only created and configured when needed.

~~~kotlin
val verifyApi = tasks.register("verifyApi") {
    group = "verification"
    description = "Verify API contract"
    doLast {
        println("API contract verified")
    }
}
~~~

`tasks.register` returns a `TaskProvider`. Registration does not require creating the task immediately. Gradle can hold the provider and realize the task only when it is requested or when an API needs the actual instance.

Comparison:

~~~kotlin
// Prefer lazy registration
tasks.register("generateDocs")

// Can realize the task immediately when called
tasks.create("legacyDocs")
~~~

When configuring an already-registered task:

~~~kotlin
tasks.named("test") {
    // configure the test task if it exists
}
~~~

When applying configuration to all tasks of the same type while preserving lazy behavior:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

Avoid calling `get()` on a `TaskProvider` during the configuration phase unless needed. Fetching the object directly can force premature task realization and diminish the benefits of configuration avoidance.

Lazy configuration is not only a performance optimization. It also helps the build script express intent: registering tasks and their relationships, letting Gradle decide when to instantiate objects.

## 10. Provider API and Lazily Evaluated Values

The Gradle Provider API represents a value that can be provided later, potentially unknown during the configuration phase. Providers are commonly used for properties, directories, files, or values derived from other configuration.

~~~kotlin
val generatedDirectory = layout.buildDirectory.dir("generated")

tasks.register<Copy>("copyGeneratedDocs") {
    from("src/docs")
    into(generatedDirectory)
}
~~~

`generatedDirectory` is a `Provider<Directory>`. The `Copy` task accepts the provider as an input/destination instead of forcing the script to call `get()` early to obtain a concrete `File`/`Directory`.

Another example:

~~~kotlin
val releaseLabel = providers.gradleProperty("releaseLabel")
    .orElse("development")

tasks.register("printReleaseLabel") {
    doLast {
        println("Release: " + releaseLabel.get())
    }
}
~~~

A Gradle property can be passed via the command line:

~~~bash
./gradlew printReleaseLabel -PreleaseLabel=1.4.0
~~~

Providers let you wire data between components without reading values immediately during configuration. Prefer APIs accepting `Provider`/`Property` whenever Gradle offers them, especially for inputs/outputs and task configuration.

## 11. Declaring Inputs/Outputs Helps Gradle Understand Tasks

If a task only has `doLast` and declares no inputs or outputs, Gradle struggles to tell when previous results remain valid. A well-designed task type explicitly declares:

- `@Input` for scalars or configuration values affecting the result.
- `@InputFile` or `@InputFiles` for input files.
- `@OutputFile` or `@OutputDirectory` for generated artifacts.
- `@Internal` for properties that do not participate in task fingerprinting.
- `@TaskAction` for execution logic.

Example task type in Kotlin:

~~~kotlin
abstract class GenerateGreeting : DefaultTask() {
    @get:Input
    abstract val recipient: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("Hello, " + recipient.get() + "!")
    }
}

tasks.register<GenerateGreeting>("generateGreeting") {
    recipient.set("Gradle")
    outputFile.set(layout.buildDirectory.file("generated/greeting.txt"))
}
~~~

The task action uses values resolved at execution time. Gradle knows the output file and that `recipient` is an input, so it can determine whether the task is up-to-date and whether it is eligible for the build cache.

Task types in examples need the corresponding Gradle API imports if placed in plugin sources; Kotlin DSL build scripts have Gradle API types available on the script classpath.

### Why Declaring Inputs/Outputs Matters

- Up-to-date checking: if inputs and outputs have not changed, Gradle can skip the task action.
- Build cache: task results can be reused when fingerprints match and the task is configured as cacheable.
- Task graph: one task's output can be wired to another task's input.
- Incremental builds: Gradle can perform only the necessary work.
- Configuration cache: build logic must follow rules so configuration can be stored and reused.

Do not mark data with `@Internal` if it genuinely affects the result. If an input is omitted from fingerprinting, Gradle can reuse stale outputs even when the logical input changed.

## 12. When to Use `doLast` vs. Creating a Custom Task Type

`doLast` fits small, simple, build-script-local tasks such as printing a message or performing a minor helper action.

A custom task type is appropriate when:

- Logic can be reused across multiple projects.
- Inputs and outputs need Gradle tracking.
- Independent testing is needed.
- Configuration is complex or needs validation.
- You want to leverage the build cache or incremental execution.
- You want to package build logic as a plugin.

Do not place a large workflow across multiple `doLast` closures. Closures easily capture `Project` or external variables, making tasks hard to isolate and incompatible with the configuration cache.

With custom tasks, pass configuration through `Property`, `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection`. Keep the task action focused on execution work, avoiding arbitrary access to the `Project` model from the execution phase.

## 13. Conditionals and Imperative Logic in Build Scripts

The Gradle DSL allows conditionals to decide which configurations are added:

~~~kotlin
val includeDocs = providers.gradleProperty("includeDocs")
    .map { it.toBoolean() }
    .orElse(false)

if (includeDocs.get()) {
    tasks.register("generateDocs") {
        group = "documentation"
        doLast {
            println("Generating documentation")
        }
    }
}
~~~

This snippet reads the property during the configuration phase to decide whether to register the task. This is imperative logic used to construct the model. It is not a task action and does not run in the execution phase.

In some cases, you can register the task unconditionally and use `onlyIf` to decide whether the task action should run:

~~~kotlin
val publishDocsEnabled = providers.gradleProperty("publishDocs")
    .map { it == "true" }
    .orElse(false)

tasks.register("publishDocs") {
    onlyIf("Documentation is enabled") {
        publishDocsEnabled.get()
    }

    doLast {
        println("Publishing documentation")
    }
}
~~~

Difference:

- Conditional registration prevents the task from existing in the model when the condition is false.
- `onlyIf` keeps the task in the model and task graph but skips the task action when the predicate evaluates to false.

Choose the approach matching your intent. If the task is not part of the build under that configuration, conditional registration can be clearer. If the task exists conceptually but sometimes does not need to run, `onlyIf` is more appropriate.

## 14. The Task Graph and Parallel Execution

When a user requests a task, Gradle finds dependencies and constructs the task graph. Tasks that do not depend on each other can run in parallel if the build allows it and tasks/plugins create no resource conflicts.

~~~text
compileJava --------+
                    +----> classes ----> jar
processResources ---+
~~~

This is a conceptual example: `classes` requires compilation and resource processing outputs; `jar` packages the `classes` output. The task graph does not necessarily execute in the line order written in the build script. Gradle relies on dependencies and ordering constraints.

For tasks to run safely in parallel:

- Avoid having two tasks write to the same output file/directory.
- Declare inputs and outputs accurately.
- Do not use global mutable variables as a communication channel between tasks.
- Use files or providers as the input/output contract.
- Ensure plugins/tasks do not rely on implicit execution order.

Independent tasks can be scheduled concurrently by the engine; do not spawn threads manually inside build scripts to run tasks.

## 15. Dependency Resolution Is a Separate Graph from the Task Graph

Gradle handles at least two commonly confused graphs:

1. **Dependency graph:** describes libraries/modules needed by a configuration and their transitive dependencies.
2. **Task graph:** describes which tasks must run and the dependency/ordering relationships between them.

Example declaration:

~~~kotlin
dependencies {
    implementation("org.example:service-client:2.1.0")
}
~~~

Gradle resolves `service-client` and its transitive dependencies to build the classpath. The Java plugin wires the appropriate classpaths into `compileJava`, `test`, and runtime tasks per source set configuration.

Meanwhile:

~~~kotlin
tasks.named("check") {
    dependsOn("verifyApi")
}
~~~

This is a task dependency: when `check` runs, `verifyApi` is also pulled into the task graph.

A library dependency graph can influence the task graph via plugins and configurations, but library declarations are not direct syntax for creating arbitrary task dependencies.

## 16. Version Management and Reproducibility

A reliable build requires identical inputs to yield predictable results. Unstable sources such as dynamic versions, mutable repositories, uncontrolled environment variables, or unverified artifact downloads can produce different outcomes between developer machines and CI.

Mechanisms to consider:

- Gradle Wrapper to standardize the Gradle version used.
- Explicit plugin versions or a plugin version catalog.
- Dependency version catalogs to manage versions and aliases centrally.
- Dependency locking to pin resolved versions.
- Dependency verification to validate checksums/signatures per configuration.
- Explicitly declared repositories with trusted source policies.
- Avoiding reliance on undocumented local files or environment variables.

A version catalog can be declared in `libs.versions.toml`:

~~~toml
[versions]
serviceClient = "2.1.0"

[libraries]
service-client = { module = "org.example:service-client", version.ref = "serviceClient" }
~~~

Then used in the build script:

~~~kotlin
dependencies {
    implementation(libs.service.client)
}
~~~

Catalogs centralize naming and versions, though a catalog itself does not lock the resolved dependency graph. Dependency locking and verification address other aspects of reproducibility and integrity.

## 17. Build Cache, Up-to-Date Checks, and Configuration Cache

These three mechanisms have different purposes:

| Mechanism | What does it optimize? | General condition |
|---|---|---|
| Up-to-date checking | Skips tasks if inputs/outputs have not changed. | Task properly declares inputs/outputs and outputs remain valid. |
| Build cache | Reuses task outputs from local or remote cache. | Task is cacheable, input fingerprint matches, and outputs are reusable. |
| Configuration cache | Reuses build configuration results across runs. | Build logic meets configuration cache requirements and avoids unsupported state. |

The build cache is not the dependency download cache. The dependency cache stores downloaded artifacts/modules; the build cache stores outputs of reusable tasks.

The configuration cache is also not a task output cache. It stores the configuration model needed to skip re-running the configuration phase on eligible builds.

To support caching mechanisms:

- Do not read current time or undeclared environment variables as task inputs.
- Do not let tasks depend on external state that Gradle cannot fingerprint.
- Declare stable outputs and do not write files outside managed areas without reason.
- Avoid using `Project` or unsupported Gradle objects inside task actions.
- Use the Provider API and Gradle-supported services.
- Ensure task actions do not rely on implicit execution order.

## 18. Configuration Cache and Build Logic Boundaries

The configuration cache requires Gradle to serialize and restore configuration results. Some legacy patterns are incompatible, such as capturing `Project` inside task action closures, accessing configuration models from the execution phase, or reading mutable state unmanaged by Gradle.

For example, a task action should not directly access `Project`:

~~~kotlin
tasks.register("badTask") {
    doLast {
        // Avoid arbitrary access to the Project model from task actions
        println(project.name)
    }
}
~~~

Pass the needed information as a task property during the configuration phase:

~~~kotlin
abstract class PrintProjectName : DefaultTask() {
    @get:Input
    abstract val projectName: Property<String>

    @TaskAction
    fun printName() {
        logger.lifecycle("Project: " + projectName.get())
    }
}

tasks.register<PrintProjectName>("printProjectName") {
    projectName.set(project.name)
}
~~~

This example places needed data into a task property. In real plugins, check all task types, services, and providers for configuration cache compatibility; passing a single value does not guarantee the entire build is compatible.

You can test with:

~~~bash
./gradlew build --configuration-cache
~~~

Gradle will report detectable configuration cache problems. Fix the diagnostics rather than disabling the cache to hide build logic flaws.

## 19. Organizing Reusable Build Logic

When multiple projects repeat the same compiler, test, lint, packaging, or dependency policy configuration, do not copy-paste the same script blocks everywhere.

Common organization approaches:

- Convention plugins: encapsulate build conventions for an organization or project group.
- Precompiled script plugins: use a Gradle script as a plugin with an ID.
- Included builds for build logic: extract internal plugins into a separate build, commonly using a `build-logic` directory.
- Binary plugins: write plugins in Kotlin/Java/Groovy when more complex APIs, tests, and logic are needed.

Conceptual structure example:

~~~text
root/
  settings.gradle.kts
  build.gradle.kts
  build-logic/
    settings.gradle.kts
    build.gradle.kts
    src/main/kotlin/
      company.java-conventions.gradle.kts
  service-a/
    build.gradle.kts
  service-b/
    build.gradle.kts
~~~

In the root build's `settings.gradle.kts`, the included build containing plugins can be added to plugin resolution:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "example"
include("service-a", "service-b")
~~~

Subprojects can apply the same convention plugin:

~~~kotlin
plugins {
    id("company.java-conventions")
}
~~~

Convention plugins standardize rules while keeping individual project build scripts short and meaningful. They also provide a single place to test, version, and evolve build logic.

Minimize cross-project configuration like `allprojects`/`subprojects` when possible. Global configuration blocks can create implicit dependencies on the root build and complicate configuration caching or project isolation. Convention plugins with explicit contracts usually scale better.

## 20. Testing Build Logic

Build logic is software code and should be tested. Testing levels can include:

### Configuration Testing

- Run `tasks` or `help` to confirm scripts evaluate and tasks are registered.
- Run with different properties/profiles to test conditional registration.
- Use `--dry-run` to inspect the planned task graph without executing task actions.
- Inspect `dependencyInsight` when diagnosing why a library version was selected.

### Task Testing

- Create temporary inputs, run the task, and verify outputs.
- Modify inputs to verify the task re-runs.
- Run a second time with unchanged inputs to verify up-to-date behavior.
- Delete outputs to verify the task regenerates them.
- Verify failure paths and error messages.

### Gradle TestKit

Gradle TestKit lets you test plugins or build logic by creating a sample Gradle build, running `GradleRunner`, and asserting on the results:

~~~kotlin
val result = GradleRunner.create()
    .withProjectDir(testProjectDir.toFile())
    .withArguments("generateGreeting", "--stacktrace")
    .withPluginClasspath()
    .build()

assertThat(result.output)
    .contains("BUILD SUCCESSFUL")
~~~

TestKit is useful for verifying that a plugin works inside a realistic build, covering plugin application, task registration, configuration, and outputs. Pure task logic can still be unit-tested; not every test needs to spin up a Gradle build.

## 21. Common Mistakes When Combining DSL and Imperative Code

| Mistake | Consequence | Improvement |
|---|---|---|
| Making HTTP calls or reading large files at top level | Work may repeat during every configuration. | Move to task action and declare inputs. |
| Using `tasks.create` or realizing tasks early | Loses configuration avoidance benefits. | Use `tasks.register`, `named`, and `configureEach`. |
| Calling `TaskProvider.get()` too early | Task is realized during configuration phase. | Pass providers and use lazy APIs. |
| Not declaring task inputs/outputs | Up-to-date checks and cache may fail or behave wrongly. | Use `Property` and input/output annotations. |
| Using `doLast` for large logic | Hard to test, reuse, and manage dependencies. | Create a custom task type or plugin. |
| Confusing `implementation` with `dependsOn` | Misunderstands classpaths vs. task graphs. | Separate library dependencies from task dependencies. |
| Using `mustRunAfter` to pull tasks into the graph | Required tasks may not run. | Use `dependsOn` when another task is truly required. |
| Two tasks writing the same output | Race conditions during parallel execution. | Each task owns its own output or uses explicit synchronization. |
| Reading undeclared environment values | Build becomes hard to reproduce and cache is inaccurate. | Turn values into explicit inputs/properties. |
| Implicit global configuration | Projects become coupled in hard-to-understand ways. | Use convention plugins and explicit contracts. |

## 22. Process for Designing a Gradle Build

1. **Define outcomes:** which artifacts, test runs, quality checks, or publications must the build produce?
2. **Choose plugins:** use standard or internal plugins to provide tasks and models.
3. **Declare dependencies:** select appropriate configurations such as `implementation`, `api`, `runtimeOnly`, `testImplementation`; `api` is typically available when applying the Java Library plugin.
4. **Register tasks:** use `tasks.register` and appropriate task types.
5. **Declare relationships:** use `dependsOn`, input/output providers, and ordering rules with accurate semantics.
6. **Separate configuration from execution:** keep configuration actions lightweight; put actual work into task actions.
7. **Declare inputs/outputs:** enable Gradle up-to-date checking and caching.
8. **Keep builds reproducible:** pin plugins/dependencies, wrapper, locking, and verification as needed.
9. **Package shared logic:** create convention plugins or a dedicated `build-logic` build.
10. **Test:** verify the task graph, outputs, cache behavior, and configuration cache.

## Key Takeaways

The Gradle DSL is a declarative API embedded in an executable build script. The declarative part describes plugins, dependencies, tasks, inputs/outputs, and relationships; the Gradle engine uses them to build models, dependency graphs, and task graphs. Imperative code remains necessary for algorithms and specific actions, but must be placed at the right time: configuration actions to configure the model, and task actions to execute work. Using lazy registration, the Provider API, explicit inputs/outputs, and convention plugins makes builds readable, reproducible, testable, and cache-friendly.
