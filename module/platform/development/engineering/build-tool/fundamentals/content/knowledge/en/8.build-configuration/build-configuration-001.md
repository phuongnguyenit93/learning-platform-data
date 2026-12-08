# Declarative Configuration and Imperative Configuration

When writing build configuration, we can describe **what we want the build to achieve** or write out **each operation to produce that result**. These two approaches are commonly called declarative configuration and imperative configuration.

In Gradle, both styles can appear in the same build script. The `plugins` block declares the plugins to use; the `dependencies` block describes the libraries the project needs; the task graph describes the relationships between units of work. On the other hand, the Groovy DSL and Kotlin DSL are languages capable of executing logic such as conditionals, loops, function calls, and creating task actions. A task can also contain specific commands in `doLast` or in a custom task class.

Understanding the difference between the two styles helps make build scripts easier to read, easier to maintain, and allows Gradle to manage work effectively. Most configuration should clearly describe the model, dependencies, and inputs/outputs. Operations that truly need step-by-step processing can be written as appropriate task actions.

## 1. What Is Declarative Configuration?

Declarative configuration focuses on describing the desired state, required components, or relationships to be maintained. The author declares goals and properties; the build tool uses that model to determine how to carry them out.

Examples outside Gradle:

- In SQL, a `SELECT` statement describes the data to query; the database chooses the execution plan.
- In a Kubernetes manifest, the operator describes the desired number of replicas and image; the Kubernetes controller continuously reconciles the actual state with the description.
- In Gradle's dependency configuration, the build declares the libraries and versions needed; Gradle resolves the dependency graph.

A declarative configuration typically has the following characteristics:

- States **what needs to exist** or **what relationships must hold**.
- Separates the goal from detailed execution steps.
- Reads like a model or a list of properties.
- Allows the tool to analyze relationships and choose an appropriate way to execute.
- Is often easier to inspect, compare, and reuse when the model is well designed.

Declarative does not mean there is no processing underneath. The tool still has to perform the work, but the configuration author does not need to manually control every step of the algorithm.

## 2. What Is Imperative Configuration?

Imperative configuration describes the operations to execute in a specific sequence or under specific conditions. Instead of only declaring the desired state, the author instructs the program on how to do the work.

For example, suppose a sequence of build operations needs to run in order. An imperative style can describe the steps directly:

```groovy
tasks.register('showBuildSteps') {
    doLast {
        def steps = [
            'Identify the application',
            'Collect the version',
            'Print the build information'
        ]

        steps.each { step ->
            println step
        }
    }
}
```

In the task action above, the program sequentially:

1. Creates a list of steps to perform.
2. Iterates over each element.
3. Prints each step in order.

The author directly controls the operations and their order. This approach is flexible, but if multiple tasks each handle files, dependencies, and state in their own ways, the build can become hard to understand and hard to optimize.

Imperative configuration is appropriate when a custom algorithm or operational workflow is genuinely needed. It becomes difficult to maintain when used to reimplement capabilities that Gradle already provides as built-in tasks or models.

## 3. Gradle Uses a Combination of Both Styles

Gradle is not a purely declarative configuration system. Build scripts written in Groovy DSL or Kotlin DSL are code evaluated by Gradle during configuration. The DSL provides blocks and APIs meaningful to a build, while still allowing programmatic logic inside.

Example of a build script:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.2.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

The parts above mainly declare:

- The Java plugin to apply.
- The project's group and version.
- The repository used to resolve dependencies.
- Which dependencies are needed in which configurations.
- That the test task uses JUnit Platform.

Gradle reads those declarations to construct the project model, configure classpaths, and prepare tasks. The author does not manually download each JAR, unpack it, assemble the classpath, or invoke JUnit with individual manual commands.

At the task level, we can also declare goals and relationships:

```groovy
tasks.register('releaseCandidate') {
    group = 'distribution'
    description = 'Verifies and assembles the release candidate.'
    dependsOn(tasks.named('check'))
    dependsOn(tasks.named('jar'))
}
```

This snippet describes a `releaseCandidate` goal that depends on `check` and `jar`. Gradle builds the task graph from that relationship. The lifecycle task does not need to write code to compile, test, or create a JAR itself.

When a custom operation is needed, a task can have an action:

```groovy
tasks.register('printReleaseMessage') {
    dependsOn(tasks.named('releaseCandidate'))

    doLast {
        println 'Release candidate is ready.'
    }
}
```

Here both styles are present:

- `dependsOn` declares the required relationship in the task graph.
- `doLast` contains the concrete action executed when the task runs.

This combination is normal. The important part is putting each piece in its proper role.

## 4. Comparing the Two Styles in Gradle

| Criterion | Declarative | Imperative |
|---|---|---|
| Focus | Describes the desired state, components, or relationships | Describes the steps that must be executed |
| Readability | Reads like a configuration model | Reads like a program or algorithm |
| Ordering control | Through dependencies and ordering in the task graph | Often controls order directly inside action code |
| Analyzability | Gradle understands the model, task dependencies, and declared inputs/outputs | Gradle only knows what tasks and actions describe; hidden logic can be hard to track |
| Reusability | Easy to share models, convention plugins, and common configuration | Reusable via functions, classes, or plugins, but requires managing logic |
| Common risks | Incomplete declarative model or conflicting configuration | Hidden side effects, implicit state, undeclared inputs/outputs |
| Examples | `dependencies`, `sourceSets`, `dependsOn`, task properties | `if`, `for`, writing files, invoking processes inside a task action |

There is no rule that declarative is always right or imperative is always wrong. A task that processes complex data may need imperative code. Conversely, dependencies and plugin configuration should be expressed using Gradle's model rather than implemented manually.

## 5. Distinguishing Build Configuration from Task Execution

An important point when reading Gradle DSL is distinguishing the **configuration phase** from the **execution phase**.

Gradle generally processes a build in three major phases:

1. **Initialization:** determines which builds and projects participate.
2. **Configuration:** evaluates settings and build scripts, applies plugins, configures projects and tasks, and constructs the required task graph.
3. **Execution:** executes task actions according to the task graph.

Example:

```groovy
tasks.register('showMessage') {
    println 'This line runs while the task is configured.'

    doLast {
        println 'This line runs when the task executes.'
    }
}
```

The `println` directly inside the task configuration closure runs during the configuration phase when the closure is evaluated. The content inside `doLast` is a task action and only runs when the task is executed.

If file reads, network calls, or directory creation are placed directly in configuration, those side effects may happen even when the user only wants to list tasks or run an unrelated task. They can also increase configuration time and hinder the configuration cache.

Typically, the configuration section should describe tasks, inputs, outputs, dependencies, and conditions. Actual work should be placed in a task action or delegated to an appropriate task type.

### Conditionals at Configuration Time vs. Execution Time

An `if` in a build script is evaluated when that code runs, usually during the configuration phase:

```groovy
if (project.hasProperty('includePreview')) {
    tasks.register('previewInfo') {
        doLast {
            println 'Preview task was registered.'
        }
    }
}
```

If the property is absent when configuring the build, the task might not be registered in that build invocation.

If you want a task to be registered but only execute when a condition holds, you can use `onlyIf`:

```groovy
def shouldPublishPreview = providers.gradleProperty('publishPreview')
    .map { it == 'true' }
    .orElse(false)

tasks.register('publishPreview') {
    onlyIf {
        shouldPublishPreview.get()
    }

    doLast {
        println 'Publishing preview artifact.'
    }
}
```

In this example, the task is registered during the configuration phase; the `onlyIf` condition is checked before the task action runs. If the condition is not met, the task is skipped.

Choosing the right evaluation time keeps the task graph predictable and avoids performing side effects during configuration.

## 6. Example: Declaring Dependencies Instead of Downloading Libraries Manually

Suppose an application needs Apache Commons Lang. The declarative way in Gradle:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

Gradle resolves the dependency graph, downloads the required artifacts, and builds the corresponding classpath. The build author does not need to write code to fetch URLs, unpack JARs, and manually add each path to the compiler.

An imperative way to perform those operations manually might involve:

1. Making an HTTP call to a Maven repository.
2. Downloading the JAR file.
3. Creating a storage directory.
4. Extracting or placing the file into the directory.
5. Manually updating the classpath.

A manual approach has to handle many error cases, checksum verification, transitive dependencies, caching, and versions. It also bypasses the dependency model Gradle already provides. Therefore, dependencies should be declared through `dependencies` and repositories.

This example illustrates a principle: if Gradle has a dedicated model for a type of information, use that model instead of writing low-level procedural code yourself.

## 7. Example: Using a Declarative Task Type Instead of Manually Copying Files

Suppose a sample configuration needs to be copied into a distribution directory. An imperative action can be written using direct file operations:

```groovy
abstract class CopyConfigTask extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getSourceFile()

    @OutputFile
    abstract RegularFileProperty getDestinationFile()

    @TaskAction
    void copyConfig() {
        def source = sourceFile.get().asFile
        def destination = destinationFile.get().asFile
        destination.parentFile.mkdirs()
        java.nio.file.Files.copy(
            source.toPath(),
            destination.toPath(),
            java.nio.file.StandardCopyOption.REPLACE_EXISTING
        )
    }
}

tasks.register('copyDefaultConfigImperatively', CopyConfigTask) {
    sourceFile.set(layout.projectDirectory.file('config/default.yml'))
    destinationFile.set(layout.buildDirectory.file('distribution/config/default.yml'))
}
```

In the task action, the code directly creates directories and calls file APIs to copy. However, the task still declares `@InputFile` and `@OutputFile`, so Gradle can track the source data and the result. Gradle also has the `Copy` task type, which clearly describes the source and destination through a dedicated configuration API:

```groovy
tasks.register('copyDefaultConfig', Copy) {
    from('config/default.yml')
    into(layout.buildDirectory.dir('distribution/config'))
}
```

With the `Copy` task type, source and destination are declared through the task API. Gradle can better understand the task's inputs/outputs and manage task state using the built-in implementation. This should be preferred for a standard copy operation.

When content filtering, file renaming, or custom data processing is needed, you can still configure additional properties on `Copy` or write a custom task. Start from built-in capabilities and only add imperative code when requirements genuinely call for it.

## 8. Example: Declarative Task Graph and Imperative Task Action

A small build pipeline can be organized as follows:

```groovy
plugins {
    id 'java'
}

tasks.register('verifyPackage') {
    group = 'verification'
    description = 'Runs checks and creates the Java archive.'

    dependsOn(tasks.named('check'))
    dependsOn(tasks.named('jar'))
}

tasks.register('announcePackageVerified') {
    group = 'distribution'
    description = 'Reports that package verification has completed.'

    dependsOn(tasks.named('verifyPackage'))

    doLast {
        println 'Package verification completed.'
    }
}
```

The declarative part describes:

- The Java plugin is applied.
- `verifyPackage` depends on `check` and `jar`.
- `announcePackageVerified` depends on `verifyPackage`.

The imperative part in `doLast` prints a message after prerequisites finish. This is a simple example to illustrate the two roles. In production builds, if a marker needs to be written as an output file accurately tracked by Gradle, you should define a task type with `@OutputFile` and corresponding inputs rather than writing a file inside a closure that does not fully describe metadata.

Conceptual task graph diagram:

```mermaid
flowchart TD
    A[compile / test] --> B[check]
    C[compile / resources] --> D[jar]
    B --> E[verifyPackage]
    D --> E
    E --> F[announcePackageVerified action]
```

The task graph represents units of work and relationships. Task actions contain how a specific unit of work is executed. Separating these two layers makes build scripts easier to understand.

## 9. When to Choose the Declarative Style?

Prefer the declarative style when configuration belongs to areas where Gradle already has a clear model:

- Plugins to apply via `plugins`.
- Dependencies and repositories via `dependencies` and `repositories`.
- Source sets, toolchains, and compiler options via their corresponding APIs.
- Relationships between tasks via `dependsOn`, `mustRunAfter`, `shouldRunAfter`, or `finalizedBy`.
- Task inputs/outputs via appropriate properties and annotations.
- Built-in task types such as `Copy`, `Zip`, `Jar`, `Test`, `JavaCompile`.

These declarations help readers understand what the build is describing. They also give Gradle the opportunity to analyze the model and manage tasks using its built-in mechanisms.

Declarative style is especially useful when multiple projects share rules. Repeated configuration can be placed into a convention plugin or internal plugin so modules apply the same model, instead of copying conditional logic snippets into each build script.

## 10. When Is the Imperative Style Needed?

The imperative style is suitable when the work is genuinely a sequence of operations or a custom algorithm that existing models cannot describe, for example:

- Reading a custom data format and transforming it.
- Generating an index or report from multiple data sources.
- Invoking an external tool with computed arguments.
- Performing a content validation step with custom logic.
- Coordinating an internal workflow with conditional branches.

In these cases, encapsulate the logic in a task type or task action with clear responsibilities. Declare inputs/outputs, dependencies, and execution conditions so Gradle understands the impact of the work.

Avoid the following practices:

- Reading and writing files directly during the configuration phase when it only needs to happen when the task runs.
- Manually downloading dependencies over HTTP instead of using dependency management.
- Invoking the compiler via shell when Gradle already provides `JavaCompile`.
- Using loops that alter the task graph based on undescribed local machine state.
- Putting all operations into one giant task, making it hard to reuse and diagnose failures.
- Reading environment variables or system time in an action without declaring those values as inputs when they affect outputs.

## 11. Impact on Incremental Builds and the Build Cache

A declarative style can help Gradle understand the work structure better, but simply writing in a declarative style does not automatically make a task incremental or cacheable. Gradle needs accurate input/output metadata, and the task action must satisfy the corresponding requirements.

Example of a custom task declaring inputs/outputs:

```groovy
abstract class GenerateVersionFile extends DefaultTask {
    @Input
    abstract Property<String> getVersionName()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = "version=${versionName.get()}\n"
    }
}

tasks.register('generateVersionFile', GenerateVersionFile) {
    versionName.set(project.version.toString())
    outputFile.set(layout.buildDirectory.file('generated/version.properties'))
}
```

This task explicitly declares:

- `versionName` as an input affecting the content.
- `outputFile` as the output produced by the task.
- `@TaskAction` performs the file write operation.

When the version has not changed and the output is valid, Gradle can mark the task `UP-TO-DATE`. If the version changes, the input changes and the task needs to run again. To use the build cache, the task also needs to meet cacheability requirements and produce deterministic outputs from the declared inputs.

Conversely, a `doLast` block that reads extra undeclared files or environment variables may produce different outputs without Gradle properly detecting it. Therefore, an imperative task action should be wrapped in a clearly declared input/output contract.

## 12. Imperative Configuration Is Not the Same as Arbitrary Dynamic Configuration

Some build scripts use `if`, `for`, or functions to avoid repetition. That does not automatically make a build bad. Programmatic code may be necessary to generate configuration systematically.

Example of iterating over modules to apply the same rule:

```groovy
subprojects {
    group = 'com.example.learning'
}
```

This is code executed during the configuration phase, but it applies an intentional configuration rule to subprojects. Evaluate its scope and impact rather than judging solely on the presence of a loop or closure.

What should be avoided is configuration logic that depends on arbitrary machine state or performs hard-to-control side effects. For example, making network calls to decide which tasks are registered, reading uncommitted personal files, or changing configuration based on the current timestamp can make builds hard to reproduce.

If configuration has many conditionals and is used across multiple projects, consider moving that logic into a convention plugin or internal build plugin. That creates a single place to manage rules, version-control them, and reuse them.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Gradle DSL is purely declarative | A build script is evaluated code; the DSL provides APIs and models meaningful to Gradle. |
| Having `doLast` means the build script is wrong | `doLast` is suitable for small task actions; inputs/outputs and task responsibilities must be managed. |
| `if` or loops must never be used | Logic can be necessary; what matters is evaluation timing, determinism, and impact on the build model. |
| Declaring dependencies is just listing libraries | Gradle uses dependency declarations to resolve the graph, versions, configurations, and classpaths. |
| `dependsOn` is a command to run a task first | It is a dependency relationship that brings a task into the graph and requires prerequisites to complete before the dependent task. |
| Writing a task action is enough for Gradle to optimize | A task must declare accurate inputs/outputs and satisfy incremental/cache conditions. |
| Declarative is always better than imperative | Use declarative models where available; use imperative code for custom algorithms or operations. |

## 14. Organizing a Build Script for Readability

A build script can be organized in an order that helps readers understand the model first, followed by custom operations:

1. Declare plugins and plugin versions.
2. Declare project information such as group and version.
3. Declare repositories and dependencies.
4. Configure source sets, toolchains, and compiler options.
5. Configure existing tasks using `tasks.named(...)`.
6. Register lifecycle tasks and declare dependency/ordering relationships.
7. Register custom task types or task actions for specialized work.
8. Centralize shared logic in convention plugins when multiple projects need the same rules.

For new tasks, prefer `tasks.register(...)` and lazy configuration instead of creating tasks eagerly when not yet needed. When referencing existing tasks, use `tasks.named(...)` to avoid forcing Gradle to configure the task immediately.

A build script should show which plugins, dependencies, and tasks the project needs and how tasks relate to one another. Readers should not have to mentally execute every snippet of script to uncover a hidden side effect before understanding the build model.

## 15. Conclusion

Declarative configuration describes the components, properties, and relationships a build requires. Imperative configuration describes specific operations or algorithms to produce a result. Gradle combines both: the DSL enables declaring plugins, dependencies, source sets, and the task graph; task actions perform work that requires code.

When writing builds, use built-in models and task types for common needs. Put custom logic into task actions or task types with clear inputs/outputs. Keep side effects in the execution phase, declare dependencies based on data needs, and avoid letting configuration depend on uncontrolled machine state. This organization keeps builds understandable, reproducible, and able to leverage Gradle's task management mechanisms.
