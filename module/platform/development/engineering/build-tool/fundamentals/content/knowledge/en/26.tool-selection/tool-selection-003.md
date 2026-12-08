# Gradle: Task Model, Plugins, and Configuration DSL

Gradle organizes the build process around **tasks**, **plugins**, and **build scripts**. A task represents a unit of work such as compiling source code, running tests, packaging a JAR, or generating documentation. Plugins add convention-based build capabilities, such as Java Library, Application, or Maven Publish. The Groovy and Kotlin DSLs let you declare projects, dependencies, plugins, tasks, and configuration rules in readable code.

To work effectively with Gradle, you need to understand three main phases: build initialization, project/task configuration, and task graph execution. A task can be registered, configured, and executed at different times. Registering tasks lazily, declaring accurate dependency relationships, and using the Provider API make builds faster, easier to maintain, and compatible with the Configuration Cache.

This lesson explains Gradle's task model, how plugins extend builds, the differences between Groovy DSL and Kotlin DSL, and how to combine them to create clean configurations.

## 1. What components make up a Gradle build?

A Gradle project typically consists of:

| Component | Role |
| --- | --- |
| Gradle Wrapper | Pins the Gradle version used by the project |
| Settings script | Declares build name, subprojects, plugin repositories, and build-level rules |
| Build script | Configures a project: plugins, dependencies, tasks, and properties |
| Project | A unit in the build, either the root project or a subproject |
| Plugin | Adds tasks, extensions, configurations, and conventions |
| Task | A unit of work that can be placed into the task graph |
| Dependency configuration | Groups dependencies by purpose such as compile, runtime, or test |
| Extension | A named configuration object, typically created by a plugin |

A typical layout:

    sample-app/
      gradlew
      gradlew.bat
      settings.gradle
      build.gradle
      gradle/
        wrapper/
          gradle-wrapper.jar
          gradle-wrapper.properties
      src/
        main/
          java/
        test/
          java/

With Kotlin DSL, script files typically use the `.gradle.kts` extension:

    settings.gradle.kts
    build.gradle.kts

The Gradle Wrapper is the recommended way to run builds because it ensures every team member and CI run uses the same declared Gradle version.

## 2. What is a task?

A task is a unit of work managed by Gradle. For example:

- `compileJava` compiles main Java source code.
- `processResources` copies and processes resources.
- `test` runs tests.
- `jar` builds a JAR from a source set's output.
- `javadoc` generates API documentation.
- `publish` publishes artifacts to a repository.

A task typically has:

- **Inputs:** data the task reads, such as source files, dependency classpath, configuration, or data files.
- **Outputs:** data the task produces, such as class files, JARs, or reports.
- **Actions:** operations executed when the task runs.
- **Dependencies:** tasks that must complete before the current task.
- **Properties:** task configuration values and declared inputs/outputs.

For example, `compileJava` reads source files and the classpath, then generates class files. The `jar` task requires outputs from `compileJava` and `processResources` to package the application.

A task does not necessarily correspond to a shell command or a separate OS process. A task may run code in the Gradle daemon, use worker processes, or invoke external tools depending on the plugin and implementation.

## 3. Three phases of a Gradle build

Gradle executes a build across three conceptual phases:

    Initialization
         |
         v
    Configuration
         |
         v
    Execution

### Initialization

Gradle reads the settings script to determine which projects belong to the build, what the root project is, and how subprojects are connected. During this phase, Gradle constructs the build model and identifies participating projects.

For a multi-project build, `settings.gradle` may declare:

    rootProject.name = 'shop'
    include 'domain', 'application', 'web'

Gradle then knows there is a root project and three subprojects.

### Configuration

Gradle evaluates build scripts and configures projects, plugins, extensions, dependency configurations, and tasks. Gradle also determines the relationships needed to build the task graph for the current build request.

For example, applying the Java Plugin registers tasks like `compileJava`, `processResources`, `classes`, `test`, and `jar` along with their corresponding relationships.

### Execution

Gradle executes tasks present in the task graph in dependency order. Independent tasks can run in parallel if the build and configuration allow it.

A task not included in the current run's task graph will not execute, even though it was registered in the build script.

## 4. What is the task graph?

The task graph is a directed graph describing the tasks to run and their ordering relationships. If task B depends on task A, A must finish before B runs.

Example:

    compileJava ------+
                      |
    processResources -+--> classes --> jar

A command:

    ./gradlew jar

can cause Gradle to put `compileJava`, `processResources`, `classes`, and `jar` into the task graph based on dependency relationships defined by the Java plugin.

A command:

    ./gradlew test

selects the `test` task and the tasks needed to compile tests, compile main code, and prepare resources. The actual task graph depends on plugins, projects, and build configuration.

### The task graph is not the library dependency graph

Two types of graphs must be distinguished:

- The dependency graph describes libraries/modules a project needs and the resolved versions/variants.
- The task graph describes build work to run and ordering between tasks.

The dependency graph affects the classpath of compile/test tasks. The task graph decides when those tasks run. Changing a dependency can alter task inputs and cause a task to re-execute.

## 5. Task selectors and task dependencies

A task selector is the task name requested by the user on the command line:

    ./gradlew build

Gradle locates the matching `build` task in the selected project. If that task depends on other tasks, Gradle adds the necessary tasks to the graph.

You can invoke tasks on a specific project:

    ./gradlew :app:test
    ./gradlew :domain:build

Colons represent task paths in a multi-project build. Task `:app:test` is the `test` task of project `app`.

### dependsOn

A task can declare another task as a dependency:

    tasks.register('packageApp') {
        dependsOn tasks.named('jar')
    }

With Kotlin DSL:

    tasks.register("packageApp") {
        dependsOn(tasks.named("jar"))
    }

When `packageApp` is requested, `jar` must finish first.

`dependsOn` expresses a prerequisite relationship for building the task graph. Do not use it merely to force two tasks to run in sequence if the second task does not actually need the first task's output or side effects.

## 6. dependsOn, mustRunAfter, and shouldRunAfter

These three mechanisms have distinct meanings:

| Mechanism | Adds task to graph? | Meaning |
| --- | --- | --- |
| `dependsOn` | Yes | The current task requires the target task to execute |
| `mustRunAfter` | No | If both tasks are already in the graph, the current task must run after the specified task |
| `shouldRunAfter` | No | Ordering hint if possible, but can be ignored |

Example:

    tasks.register('verifyPackage') {
        dependsOn tasks.named('jar')
    }

    tasks.named('integrationTest') {
        mustRunAfter tasks.named('test')
    }

`mustRunAfter` does not run `test` by itself. If you only invoke `integrationTest`, the `test` task is not automatically added to the graph just because an ordering rule exists.

If the true requirement is that `integrationTest` needs `test` to run first, use `dependsOn` or an appropriate lifecycle task. Choose relationships based on the semantics of the work, not merely desired order.

## 7. finalizedBy and finalizer tasks

`finalizedBy` attaches a finalizer task to run after the specified task, even when the main task fails in cases where Gradle supports finalizer execution.

Example:

    tasks.register('cleanupTemp') {
        doLast {
            println 'Cleaning temporary data'
        }
    }

    tasks.named('integrationTest') {
        finalizedBy tasks.named('cleanupTemp')
    }

When `integrationTest` is added to the graph, `cleanupTemp` is attached as its finalizer.

Finalizers are useful for cleaning up resources or completing related operations. However, a finalizer task should not replace a test framework's `finally`/teardown mechanism or transaction handling when stronger guarantees are required.

## 8. Registering tasks: eager vs. lazy

Gradle provides two common ways to create tasks:

    tasks.create('hello') {
        doLast {
            println 'Hello Gradle'
        }
    }

and:

    tasks.register('hello') {
        doLast {
            println 'Hello Gradle'
        }
    }

`tasks.create` creates and configures the task immediately when the code is evaluated. `tasks.register` registers the task lazily; Gradle defers full task creation and configuration until the task is actually needed.

For large builds, lazy registration reduces configuration work for unused tasks and supports configuration avoidance.

### TaskProvider

`tasks.register` returns a `TaskProvider`. You can use this provider to configure or link other tasks without immediately materializing the `Task` instance:

    def reportTask = tasks.register('generateReport') {
        group = 'Reporting'
        description = 'Generates a build report.'
    }

    tasks.register('verifyReport') {
        dependsOn reportTask
    }

With Kotlin DSL:

    val reportTask = tasks.register("generateReport") {
        group = "Reporting"
        description = "Generates a build report."
    }

    tasks.register("verifyReport") {
        dependsOn(reportTask)
    }

### tasks.named

When a task has already been registered by a plugin or another build script, use `tasks.named` to obtain its provider and configure it:

    tasks.named('test') {
        useJUnitPlatform()
    }

Kotlin DSL:

    tasks.named<Test>("test") {
        useJUnitPlatform()
    }

`tasks.named` does not create a new task. It references an already-registered task by name and can configure it lazily.

## 9. Configuration avoidance

Configuration avoidance is the practice of writing build scripts so unnecessary tasks are not created or configured.

Prefer:

    tasks.register('generateDocs') {
        // Task configuration
    }

    tasks.named('test') {
        // Configure existing task
    }

Avoid eager lookups:

    tasks.getByName('test') {
        // Eager lookup/configuration
    }

and avoid:

    tasks.all {
        // Can cause many tasks to be configured eagerly
    }

Eager APIs are not always incorrect, but in large builds prefer `register`, `named`, `configureEach`, and the Provider API.

### configureEach

You can lazily configure all tasks of a given type:

    tasks.withType(Test).configureEach {
        maxHeapSize = '1g'
    }

Kotlin DSL:

    tasks.withType<Test>().configureEach {
        maxHeapSize = "1g"
    }

Gradle applies the configuration only when matching tasks are created/configured. This is typically more efficient than eagerly iterating over and configuring all existing tasks immediately.

## 10. Task actions and doFirst/doLast

A task action is the work executed when a task runs. For quick inline tasks in a build script, actions can be added with `doFirst` and `doLast`:

    tasks.register('hello') {
        doFirst {
            println 'Starting hello task'
        }
        doLast {
            println 'Hello from Gradle'
        }
    }

`doFirst` prepends an action to the action list; `doLast` appends to the end. Actions execute in their registered order.

This is convenient for small tasks or examples. For complex build logic, create a custom task type with clear inputs/outputs rather than packing lots of logic into build script closures.

Do not perform heavy work directly inside task configuration blocks. Configuration blocks are evaluated when Gradle builds the build model. Actual work should reside inside task actions or tools invoked by the task.

## 11. Task inputs and outputs

Gradle needs to know what a task reads and produces to support up-to-date checking and the Build Cache.

Custom task example:

    abstract class GenerateGreeting extends DefaultTask {
        @Input
        abstract Property<String> getName()

        @OutputFile
        abstract RegularFileProperty getOutputFile()

        @TaskAction
        void generate() {
            File output = outputFile.get().asFile
            output.parentFile.mkdirs()
            output.text = "Hello, " + name.get()
        }
    }

    tasks.register('generateGreeting', GenerateGreeting) {
        name.set('Gradle')
        outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
    }

The `name` input is data affecting the result. `outputFile` is the file the task produces. If `name` changes, Gradle knows the task must rerun or look up a matching cache entry.

### Common input/output annotations

| Annotation | Meaning |
| --- | --- |
| `@Input` | Simple input value |
| `@InputFile` | Single input file |
| `@InputFiles` | Collection of input files |
| `@InputDirectory` | Input directory |
| `@OutputFile` | Single output file |
| `@OutputFiles` | Collection of output files |
| `@OutputDirectory` | Output directory |
| `@Classpath` | Classpath input with appropriate fingerprinting rules |
| `@Nested` | Nested group of properties |
| `@Internal` | Property not participating in input/output fingerprinting |

Annotations must accurately reflect the task's work. If a task reads a file without declaring it as an input, Gradle may misjudge up-to-date status or cache hits. If a task writes files without declaring outputs, Gradle cannot manage those outputs properly.

## 12. @CacheableTask and determinism

A custom task can be annotated with `@CacheableTask` if its output is a deterministic function of its declared inputs and reusing the output is safe.

Example:

    @CacheableTask
    abstract class GenerateGreeting extends DefaultTask {
        @Input
        abstract Property<String> getName()

        @OutputFile
        abstract RegularFileProperty getOutputFile()

        @TaskAction
        void generate() {
            File output = outputFile.get().asFile
            output.parentFile.mkdirs()
            output.text = "Hello, " + name.get()
        }
    }

A task should not be cacheable if:

- It sends emails or calls external APIs.
- It deploys to a server.
- It writes data to a database.
- It depends on the current time without declaring an input.
- It reads changing network data without declaring it.
- It has side effects that must execute on every build.

If a task is cached, Gradle may skip executing its action when a cache entry is found. Therefore, only tasks that produce reusable outputs should be cacheable.

## 13. What is a plugin?

A plugin is an extension component for Gradle. A plugin can:

- Register tasks.
- Create extensions for configuration.
- Create dependency configurations.
- Set up source sets.
- Configure compilers, testing, and packaging.
- Apply conventions to a project.
- Wire tasks into the lifecycle.
- Add rules or capabilities for dependency resolution.

For example, the Java Plugin adds `compileJava`, `processResources`, `classes`, `jar`, `test`, and `javadoc`. Users do not have to write these tasks from scratch.

Plugins package conventions so many projects can share them consistently.

## 14. Core, community, and custom plugins

Plugins can be grouped into categories:

### Core plugins

Provided by Gradle and can be applied without declaring a version from the plugin portal:

    plugins {
        id 'java'
        id 'application'
    }

Examples:

- `java`: supports basic Java builds.
- `java-library`: supports building Java libraries and API/implementation separation.
- `application`: configures an application with a main class and `run` task.
- `base`: provides basic lifecycle tasks.
- `maven-publish`: publishes publications to Maven repositories.

### Community plugins

Developed by the Gradle community or third parties, typically distributed via the Gradle Plugin Portal or another plugin repository.

Configuration example:

    plugins {
        id 'com.example.quality' version '1.2.0'
    }

Plugin versions should be pinned so builds are reproducible and avoid unintended behavior changes.

### Custom plugins

Organizations can write internal plugins to standardize Java configuration, tests, compilers, quality gates, or publication across multiple projects.

Custom plugins fit when configuration logic is repeated and conventions are stable. Avoid creating a plugin just to wrap a few simple configuration lines before reuse is actually needed.

## 15. Applying plugins with the plugins DSL

Modern preferred syntax:

    plugins {
        id 'java'
        id 'application'
    }

Kotlin DSL:

    plugins {
        java
        application
    }

For external plugins:

    plugins {
        id 'org.springframework.boot' version '3.3.2'
    }

Kotlin DSL:

    plugins {
        id("org.springframework.boot") version "3.3.2"
    }

The `plugins` DSL declares plugins at the top of the build script and lets Gradle handle plugin resolution under clear rules.

### apply false

In the root project, you can declare a plugin version without applying it yet:

    plugins {
        id 'org.springframework.boot' version '3.3.2' apply false
    }

Then only the subprojects needing the plugin apply it:

    plugins {
        id 'org.springframework.boot'
    }

This is useful in multi-project builds for centrally managing plugin versions without applying the plugin to every project.

## 16. Plugins DSL vs. legacy apply plugin

Legacy approach:

    apply plugin: 'java'

Modern approach:

    plugins {
        id 'java'
    }

The `plugins` DSL offers clearer plugin declarations, better version resolution, and stronger IDE support. Certain plugins or special cases may still require `apply plugin` or applying script plugins, but prefer the `plugins` DSL whenever possible.

Do not arbitrarily mix multiple ways of applying the same plugin. Duplicate application can cause confusing configuration or make build scripts hard to maintain.

## 17. Plugin repositories and dependency repositories

Plugin resolution and dependency resolution can use different repositories.

Plugin repositories are configured in `settings.gradle`:

    pluginManagement {
        repositories {
            gradlePluginPortal()
            mavenCentral()
        }
    }

Dependency repositories are typically configured in the project:

    repositories {
        mavenCentral()
    }

The `plugins` DSL looks up plugin marker/artifacts using plugin resolution rules. Dependency repositories supply libraries used by the application. A single repository can serve both roles if configured properly, but do not confuse the two configurations.

With Kotlin DSL:

    pluginManagement {
        repositories {
            gradlePluginPortal()
            mavenCentral()
        }
    }

    dependencyResolutionManagement {
        repositories {
            mavenCentral()
        }
    }

Settings can manage repositories at the build level to apply a consistent policy across many projects.

## 18. Plugins create extensions

An extension is a named configuration object that a plugin adds to a project. Users interact with extensions through the DSL.

For example, the Java Plugin creates the `java` extension:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(21)
        }
    }

The Application Plugin provides the `application` extension:

    application {
        mainClass = 'com.example.Main'
    }

Extensions usually describe plugin-level or feature-group configuration. Tasks usually describe specific units of work.

For example:

- The `java` extension configures the toolchain and source compatibility.
- The `application` extension configures the main class and application distribution.
- The `publishing` extension configures publications and repositories.
- `tasks.register` registers a specific build task.

Do not confuse extensions with tasks. Configuring an extension often influences how a plugin creates or configures multiple tasks.

## 19. Dependency configurations and task configuration

Gradle uses the word "configuration" in two contexts:

1. The configuration phase of the build.
2. Dependency configurations such as `implementation`, `runtimeOnly`, or `testImplementation`.

These are two different concepts.

A dependency configuration is a set of dependencies resolved for a specific purpose:

    dependencies {
        implementation 'org.slf4j:slf4j-api:2.0.16'
        testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    }

Task configuration refers to properties and behavior of a task:

    tasks.named('test') {
        useJUnitPlatform()
        maxHeapSize = '1g'
    }

Build configuration is the process where Gradle evaluates build scripts and constructs the build model.

Distinguishing these three usages accurately makes reading build scripts and logs much clearer.

## 20. The Java Plugin and the tasks it creates

When applying:

    plugins {
        id 'java'
    }

Gradle creates source sets and common tasks.

| Task | Role |
| --- | --- |
| `compileJava` | Compiles main Java sources |
| `processResources` | Processes/copies main resources |
| `classes` | Aggregates main code outputs |
| `compileTestJava` | Compiles test sources |
| `processTestResources` | Processes test resources |
| `testClasses` | Prepares test outputs |
| `test` | Runs tests |
| `jar` | Builds the JAR |
| `javadoc` | Generates Javadoc |
| `assemble` | Builds artifacts |
| `check` | Runs verification checks |
| `build` | Aggregates `assemble` and `check` |

Task names and configurations can be extended by other plugins. Run:

    ./gradlew tasks

to list invokable tasks in the project.

For task details:

    ./gradlew help --task test

Gradle displays information about the task if it exists in the build.

## 21. The Application Plugin

The Application Plugin suits projects that have an entry point for running a Java application.

Example:

    plugins {
        id 'application'
    }

    application {
        mainClass = 'com.example.Main'
    }

The `run` task launches the application with the runtime classpath configured by the plugin:

    ./gradlew run

The Application Plugin also supports building distributions containing the application and runtime dependencies:

    ./gradlew installDist
    ./gradlew distZip

These tasks build a structured runnable package and startup scripts. If running manually with `java -jar`, understand how the artifact is packaged and how the classpath is set up.

## 22. The Java Library Plugin and API/implementation

Java Library Plugin:

    plugins {
        id 'java-library'
    }

This plugin provides `api` and `implementation` configurations to express whether a dependency is exposed through the library's public API or used only internally.

Example:

    dependencies {
        api 'com.example:public-contract:1.0.0'
        implementation 'com.example:internal-helper:2.0.0'
    }

`api` is used when types from the dependency appear in the public API that consumers need on their compile classpath. `implementation` is used for internal dependencies of the library.

Separating `api` and `implementation` reduces leaked dependencies, avoids unnecessary consumer recompilation, and clarifies the library contract.

When using only the plain `java` plugin, `implementation` is still the standard configuration. The `api` configuration applies when using the `java-library` plugin.

## 23. The Maven Publish Plugin

The `maven-publish` plugin provides tasks for publishing publications:

    plugins {
        id 'java-library'
        id 'maven-publish'
    }

    group = 'com.example'
    version = '1.0.0'

    publishing {
        publications {
            mavenJava(MavenPublication) {
                from components.java
            }
        }
        repositories {
            maven {
                url = uri(layout.buildDirectory.dir('repo'))
            }
        }
    }

With this setup, Gradle creates a publication from the Java component and can publish it to the configured repository. In real environments, credentials must come from secrets or protected properties.

Publish tasks created by the plugin are typically named after the publication and repository. Run:

    ./gradlew tasks --all

to inspect specific publish tasks.

## 24. Custom task types

When build logic needs to be reused, create a custom task type instead of duplicating closures across multiple build scripts.

Groovy example:

    abstract class GenerateVersionFile extends DefaultTask {
        @Input
        abstract Property<String> getVersionName()

        @OutputFile
        abstract RegularFileProperty getOutputFile()

        @TaskAction
        void generate() {
            File file = outputFile.get().asFile
            file.parentFile.mkdirs()
            file.text = versionName.get()
        }
    }

    tasks.register('generateVersionFile', GenerateVersionFile) {
        versionName.set(project.version.toString())
        outputFile.set(layout.buildDirectory.file('generated/version.txt'))
    }

Custom task types can live in:

- A build script for small, local logic.
- `buildSrc` for build logic shared within a single build.
- An included build or convention plugin build for cleaner reuse.
- A dedicated plugin project to publish or share across multiple repositories.

For complex logic, place task types in testable source code rather than letting build scripts grow endlessly.

## 25. Custom plugins and the Plugin interface

A Gradle plugin typically implements `Plugin<Project>`:

    class GreetingPlugin implements Plugin<Project> {
        void apply(Project project) {
            project.tasks.register('greet') {
                group = 'Example'
                description = 'Prints a greeting.'
                doLast {
                    println 'Hello from custom plugin'
                }
            }
        }
    }

    apply plugin: GreetingPlugin

This example illustrates how a plugin receives `Project` and registers tasks. For plugins distributed in practice, use a plugin ID, plugin marker, and proper project structure so consumers can apply it via the `plugins` DSL.

Plugins should:

- Create extensions for user configuration.
- Register tasks lazily.
- Use the Provider API and task properties.
- Avoid reading undeclared environment state or external files.
- Avoid accessing `Project` from task actions.
- Name tasks and extensions clearly.
- Avoid imposing configuration outside the plugin's scope of responsibility.

## 26. Extensions in custom plugins

A plugin can create an extension for user configuration:

    class GreetingExtension {
        final Property<String> message

        GreetingExtension(ObjectFactory objects) {
            message = objects.property(String)
            message.convention('Hello')
        }
    }

    class GreetingPlugin implements Plugin<Project> {
        void apply(Project project) {
            def extension = project.extensions.create(
                'greeting',
                GreetingExtension,
                project.objects
            )

            project.tasks.register('greet') {
                doLast {
                    println extension.message.get()
                }
            }
        }
    }

Users can configure it:

    greeting {
        message = 'Welcome'
    }

In real plugins, tasks should receive values from extensions via declared task properties rather than holding arbitrary references to extensions/`Project` inside actions. That makes tasks cacheable and compatible with the Configuration Cache.

## 27. Groovy DSL vs. Kotlin DSL

Gradle supports two primary DSLs:

- Groovy DSL uses Groovy and typically uses `.gradle` files.
- Kotlin DSL uses Kotlin and `.gradle.kts` files.

Both DSLs configure the exact same Gradle model. Differences lie in syntax, typing, code completion, and IDE assistance.

| Criterion | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| Files | `build.gradle` | `build.gradle.kts` |
| Syntax | Dynamic/flexible, Groovy-based | Statically typed, Kotlin-based |
| IDE completion | Available, depends on support level | Often stronger due to static typing |
| Parentheses | Optional in many cases | Generally explicit parentheses |
| Strings | Single or double quotes | Double quotes standard |
| Lambdas | Closures | Kotlin lambdas |
| Using Java APIs | Often fewer explicit imports needed | May require explicit imports or typed receivers |

Neither DSL alters the nature of the task graph. A project can standardize on one DSL; during migration, convert build scripts carefully one by one while preserving equivalent configuration.

## 28. Plugin configuration example in Groovy DSL

`build.gradle`:

    plugins {
        id 'java'
        id 'application'
    }

    group = 'com.example'
    version = '1.0.0'

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(21)
        }
    }

    application {
        mainClass = 'com.example.Main'
    }

    repositories {
        mavenCentral()
    }

    dependencies {
        implementation 'org.slf4j:slf4j-api:2.0.16'
        testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    }

    tasks.named('test') {
        useJUnitPlatform()
    }

The example above:

- Applies the Java and Application Plugins.
- Sets `group` and `version`.
- Selects a JDK 21 toolchain.
- Configures the main class.
- Declares the repository.
- Declares production and test dependencies.
- Configures the `test` task to use JUnit Platform.

## 29. Plugin configuration example in Kotlin DSL

`build.gradle.kts`:

    plugins {
        java
        application
    }

    group = "com.example"
    version = "1.0.0"

    java {
        toolchain {
            languageVersion.set(JavaLanguageVersion.of(21))
        }
    }

    application {
        mainClass.set("com.example.Main")
    }

    repositories {
        mavenCentral()
    }

    dependencies {
        implementation("org.slf4j:slf4j-api:2.0.16")
        testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    }

    tasks.test {
        useJUnitPlatform()
    }

Kotlin DSL uses type-safe accessors generated from applied plugins and extensions. If an accessor is unavailable due to ordering or dynamic plugin application, use `tasks.named` or `extensions.configure` with explicit types.

## 30. Provider API and Property

The Provider API lets you describe values that can be computed or fetched later, and pass data across parts of the build without reading values prematurely.

Common types:

- `Property<T>`: a configurable value.
- `RegularFileProperty`: path to a regular file.
- `DirectoryProperty`: path to a directory.
- `Provider<T>`: a source providing a value.
- `ListProperty<T>` and `SetProperty<T>`: collections of values.

Example:

    abstract class GenerateReport extends DefaultTask {
        @Input
        abstract Property<String> getTitle()

        @OutputFile
        abstract RegularFileProperty getReportFile()

        @TaskAction
        void generate() {
            File file = reportFile.get().asFile
            file.parentFile.mkdirs()
            file.text = title.get()
        }
    }

    tasks.register('generateReport', GenerateReport) {
        title.set('Build report')
        reportFile.set(layout.buildDirectory.file('reports/build.txt'))
    }

Providers defer value evaluation and preserve data-flow wiring between tasks. They support configuration avoidance and the Configuration Cache.

Avoid calling `get()` prematurely during configuration unless necessary. Pass providers directly when APIs support them so Gradle evaluates values at the right time.

## 31. Avoid accessing Project inside task actions

Task actions should rely on properties declared on the task itself. Poor example:

    tasks.register('printInfo') {
        doLast {
            println project.version
            println project.layout.projectDirectory
        }
    }

Actions accessing `Project` cause issues with the Configuration Cache and create hidden dependencies on project state.

A better approach is passing values through task properties:

    abstract class PrintInfo extends DefaultTask {
        @Input
        abstract Property<String> getVersionText()

        @TaskAction
        void printInfo() {
            println versionText.get()
        }
    }

    tasks.register('printInfo', PrintInfo) {
        versionText.set(project.version.toString())
    }

Turning data into properties informs Gradle of task inputs and makes tasks easier to test. For tasks needing files, use `RegularFileProperty` or `DirectoryProperty` instead of manually constructing paths inside the action.

## 32. Plugins and lifecycle tasks

Plugins often create lifecycle tasks to group work:

- `assemble`: builds artifacts.
- `check`: runs verification checks.
- `build`: typically depends on `assemble` and `check`.

Java Plugin example:

    ./gradlew assemble
    ./gradlew check
    ./gradlew build

`assemble` focuses on artifacts; `check` focuses on verification; `build` combines both. Additional plugins can attach their tasks to `check` or `build`.

For example, a quality check task can be wired into `check`:

    tasks.named('check') {
        dependsOn tasks.named('verifyFormatting')
    }

Do not attach heavy tasks or tasks with side effects to common lifecycle tasks if not every build needs them. Identify the task's purpose and appropriate task selector.

## 33. Task ordering does not replace data dependencies

If task B needs a file produced by task A, declare a dependency relationship or wire the output provider rather than using only `mustRunAfter`.

Example:

    def generatedFile = layout.buildDirectory.file('generated/info.txt')

    def generateInfo = tasks.register('generateInfo') {
        outputs.file(generatedFile)
        doLast {
            generatedFile.get().asFile.text = 'ready'
        }
    }

    tasks.register('consumeInfo') {
        dependsOn(generateInfo)
        doLast {
            println generatedFile.get().asFile.text
        }
    }

This is a simple example. In custom task types, declare an output property on the producer task and an input property on the consumer task so Gradle can wire providers and track inputs/outputs accurately.

`mustRunAfter` only orders tasks if both are already in the graph. It does not guarantee that input files exist.

## 34. The task graph and parallelism

Gradle can execute independent tasks in parallel when configured:

    ./gradlew build --parallel

or:

    org.gradle.parallel=true

The task graph must accurately express dependencies. If one task reads another task's output without declaring the relationship, the build can run in the wrong order or hit race conditions under parallel execution.

Do not use shared mutable files or a shared output directory across multiple parallel tasks without clear synchronization and ownership.

Each task should have dedicated outputs and accurately declared inputs/outputs. This supports parallel execution, incremental builds, and caching.

## 35. Organizing shared build logic

When multiple projects share configuration, logic can be shared via:

- Script plugins.
- `buildSrc`.
- Included builds.
- Convention plugins.
- Separate plugin projects.

### Script plugins

A script file can be applied from another build script. This fits small logic, but as scripts grow, managing classpaths and APIs becomes difficult.

### buildSrc

The `buildSrc` directory can hold build logic code compiled and placed on the build's classpath. It is convenient for logic shared within a single repository.

### Included builds

Included builds separate build logic into a standalone build connected to the main build. This is a common approach for developing convention plugins.

### Convention plugins

Convention plugins encapsulate conventions such as Java toolchains, test frameworks, compiler flags, linting, and repository policies. Projects apply the plugin instead of duplicating configuration.

Internal plugin example:

    plugins {
        id 'com.example.java-library-conventions'
    }

A convention plugin should focus on one project type or one coherent set of rules.

## 36. Managing plugin versions

Plugin versions are critical build inputs. Without pinned versions, build behavior can change unexpectedly when plugins update.

Example:

    plugins {
        id 'com.example.quality' version '1.4.0'
    }

In a multi-project build, versions can be managed at the root with `apply false`:

    plugins {
        id 'com.example.quality' version '1.4.0' apply false
    }

Subproject:

    plugins {
        id 'com.example.quality'
    }

Version catalogs can also manage plugin aliases:

    [plugins]
    quality = { id = "com.example.quality", version = "1.4.0" }

In the build script:

    plugins {
        alias(libs.plugins.quality)
    }

Check version catalog syntax against your project's `libs.versions.toml` format and avoid declaring the same plugin version with different values in multiple places.

## 37. Plugin resolution and plugin markers

With the `plugins` DSL, Gradle typically resolves plugin IDs through plugin marker artifacts and repositories declared in `pluginManagement`.

Settings:

    pluginManagement {
        repositories {
            gradlePluginPortal()
            maven {
                url = uri('https://repo.example.com/gradle-plugins/')
            }
        }
    }

If a plugin is not found:

- Check the plugin ID.
- Check the version.
- Check `pluginManagement` repositories.
- Check network/proxy/credentials.
- Check whether the plugin marker has been published.
- Check `resolutionStrategy` if the organization maps plugin IDs to other modules.

Plugin repositories are not automatically the same as dependency repositories. A dependency might resolve from `mavenCentral` while a plugin ID still fails to resolve if plugin repositories are not configured properly.

## 38. Debugging the task graph and task execution

Useful commands:

    ./gradlew tasks
    ./gradlew tasks --all
    ./gradlew help --task test
    ./gradlew build --dry-run
    ./gradlew build --info
    ./gradlew build --stacktrace

- `tasks` lists public tasks.
- `tasks --all` includes secondary/internal tasks.
- `help --task` describes a task.
- `--dry-run` shows planned tasks without executing actions.
- `--info` provides additional logging.
- `--stacktrace` prints stack traces on error.

Dry-run does not prove tasks actually ran or outputs were produced. It only shows the task plan to the extent supported by dry-run mode.

Build scans or profile reports can analyze configuration time, task execution time, and cache behavior. Use tools approved by your organization and keep in mind that build scan data may contain environment details.

## 39. Common task configuration errors

### Task does not run

Causes may include the task not being in the graph, an incorrect project path in the command, or having only an ordering rule without a dependency.

Check the task selector, `dependsOn`, and the task graph.

### Task runs before input files are created

The consuming task has not declared a dependency or input provider. Declare outputs/inputs and the relationship between tasks.

### Task always reruns

Inputs/outputs are not declared properly, outputs were deleted, inputs changed, or the task behaves non-deterministically. Check up-to-date logs and task properties.

### Configuration Cache is not reused

The build script or a plugin accesses incompatible APIs, reads untracked configuration data, or configuration inputs changed. Inspect the Configuration Cache report and use the Provider API.

### Plugin not found

Wrong plugin repository, plugin ID, or version. Check `pluginManagement` and plugin markers.

### Dependency exists but task cannot see it

The dependency was declared in the wrong configuration or the task does not use the corresponding classpath. Check `compileClasspath`/`runtimeClasspath` and task properties.

### Build script is too long and hard to maintain

Shared logic is duplicated or complex tasks are written using many inline closures. Extract into convention plugins or custom task types with clean APIs.

## 40. Rules for choosing Groovy DSL vs. Kotlin DSL

Choose a DSL based on these criteria:

### Groovy DSL fits when

- The existing repository already uses Groovy DSL.
- The team is familiar with Groovy and needs only small changes.
- Many build scripts or internal plugins rely on Groovy closures.
- You want to follow the existing structure without migrating.

### Kotlin DSL fits when

- The team uses Kotlin regularly.
- You want type-safe accessors and strong IDE completion.
- A new project wants a statically typed DSL.
- Build logic needs refactoring supported by compiler/IDE checks.

Kotlin DSL can incur initial script compilation and IDE indexing overhead; Groovy DSL is more dynamic, though some errors appear only at build runtime. Both can produce fast, clear builds when Gradle APIs are used properly.

Do not switch DSLs solely for trends. If migrating, preserve equivalent build behavior and migrate file by file or project by project.

## 41. Multi-project example with plugins and tasks

`settings.gradle`:

    rootProject.name = 'shop'
    include 'domain', 'application'

Root `build.gradle`:

    plugins {
        id 'base'
    }

    subprojects {
        repositories {
            mavenCentral()
        }
    }

`domain/build.gradle`:

    plugins {
        id 'java-library'
    }

    group = 'com.example.shop'
    version = '1.0.0'

`application/build.gradle`:

    plugins {
        id 'application'
    }

    dependencies {
        implementation project(':domain')
    }

    application {
        mainClass = 'com.example.shop.Main'
    }

Run:

    ./gradlew projects
    ./gradlew :domain:build
    ./gradlew :application:run
    ./gradlew build

Each project's plugins create the corresponding tasks and extensions. The `project(':domain')` dependency tells Gradle to order the build so `application` uses `domain`'s outputs.

## 42. Principles for designing good tasks

- A task should have a clear responsibility and an action-oriented name.
- Use custom task types when logic needs to be reused.
- Register tasks with `tasks.register`.
- Configure existing tasks with `tasks.named` or `configureEach`.
- Declare complete inputs and outputs.
- Use `Property`, `Provider`, `RegularFileProperty`, and `DirectoryProperty`.
- Do not perform heavy work during the configuration phase.
- Avoid accessing `Project` from task actions.
- Do not cache tasks with side effects or non-deterministic inputs.
- Declare `dependsOn` when a task genuinely needs another task's outputs.
- Do not use `mustRunAfter` to replace data dependencies.
- Use dedicated outputs to support parallel execution.
- Keep the task lifecycle clean and predictable.

## 43. Principles for designing good plugins

- A plugin should have a clear purpose or coherent set of conventions.
- Use extensions for user configuration instead of hard-coding values.
- Register tasks lazily and avoid creating unnecessary tasks.
- Do not arbitrarily override consumer configuration without reason.
- Separate plugin resolution configuration from dependency resolution configuration.
- Pin plugin versions.
- Use the Provider API to wire data.
- Write task types with clear inputs/outputs.
- Maintain Configuration Cache compatibility where possible.
- Document tasks, extensions, and default values.
- Test plugins with sample projects or TestKit.

## 44. Summary

Gradle constructs builds from a task graph. Tasks describe work, inputs/outputs, and dependencies; plugins add tasks, extensions, dependency configurations, and conventions; Groovy DSL or Kotlin DSL declares that model in build scripts.

Understanding the three phases—initialization, configuration, and execution—clarifies which code runs when the build is initialized, tasks are configured, and task actions execute. Using `tasks.register`, `tasks.named`, `configureEach`, and the Provider API defers unnecessary work and supports the Configuration Cache. Accurately declaring inputs/outputs enables up-to-date checking and the Build Cache to operate safely.

Plugins should package reusable conventions and capabilities. Extensions provide the configuration surface; task types hold execution logic; plugin repositories resolve plugins, while dependency repositories resolve application libraries. Groovy DSL and Kotlin DSL configure the same Gradle model, so the choice depends on maintainability and team skills. When tasks, plugins, and DSLs are designed clearly, builds become easier to read, easier to extend, faster, and more reliable.
