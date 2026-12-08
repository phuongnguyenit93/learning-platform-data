# Outputs Between Modules and Avoiding Manual File Paths

In a multi-module Gradle build, one module often produces data that another module needs to consume. For example, project **:domain** compiles into a library used by **:app**; project **:schema** generates Java sources for **:service** to compile; or one task produces a metadata file for another task to validate.

How modules are wired together matters greatly. If the consuming module manually constructs a path such as **../domain/build/libs/domain.jar**, the build becomes coupled to directory structure, filenames, and task execution timing. That approach breaks easily when changing build directories, renaming artifacts, running parallel builds, using build caching, or moving a project to a different directory.

Gradle provides mechanisms to describe relationships between a **producer** (the module creating an output) and a **consumer** (the module using that output): project dependencies, configurations/variants, task outputs, providers, and file collections. When relationships are declared properly, Gradle knows where outputs come from, which tasks must run first, and which files need to be passed to consumers.

## 1. Producer and Consumer in a Multi-Module Build

A module is a **producer** when it owns the work of creating an artifact or file. A module is a **consumer** when it declares a need to use that artifact or file.

For example:

~~~text
Gradle build
  |
  +--> :domain
  |      +--> compileJava
  |      +--> jar
  |              |
  |              +--> domain library artifact
  |
  +--> :app
         +--> compileJava
         +--> runtime
                 |
                 +--> uses :domain
~~~

In this example, **:domain** owns the source code and outputs of the domain library. **:app** needs that library to compile and run. The relationship between the two projects should be declared with a project dependency:

~~~groovy
// app/build.gradle
dependencies {
    implementation project(':domain')
}
~~~

Gradle knows **:app** needs the component provided by **:domain**. It can select the matching variant for compile or runtime while wiring the necessary work into the build graph.

The consumer does not need to know whether the JAR sits in `domain/build/libs`, what the archive filename is, or whether the project changed its output directory. Those details belong to the producer and Gradle.

### Two Types of Relationships Often Confused

Distinguish:

- **Dependency between projects/modules**: describes which component a consumer needs from a producer.
- **Dependency between tasks**: describes which task must run before another or needs another task's output.

Project dependencies typically create the necessary build relationships between projects. Task output providers create data relationships between tasks. Simply declaring task order does not necessarily transfer data; simply passing a path string does not necessarily tell Gradle which task creates that file.

## 2. Why Manual Paths Are Error-Prone

A common mistake is reading another project's output file by relative path:

~~~groovy
// app/build.gradle
dependencies {
    implementation files('../domain/build/libs/domain.jar')
}
~~~

Or inside a task:

~~~groovy
tasks.register('inspectDomain') {
    doLast {
        def file = file('../domain/build/libs/domain.jar')
        println file.absolutePath
    }
}
~~~

The snippets above tie the consumer to a specific filesystem location. They do not fully describe the producer-consumer relationship.

### Problems That Can Arise

| Problem | Why it happens |
|---|---|
| Renaming a project or directory | Relative paths no longer point to the old location |
| Renaming an archive or changing version | Consumer assumes a fixed filename |
| Changing build output directory | Path does not follow the actual output configuration |
| Running a task directly on the consumer | Gradle does not know it needs to run the producer task to create the file |
| Parallel builds | Consumer may read the file before the producer finishes if task dependencies are missing |
| Clean builds | Output file does not exist yet when the consumer starts |
| Build cache | Gradle lacks an explicit producer relationship to manage outputs properly |
| Switching to CI or a different checkout path | Path depends on machine layout or working directory |
| Changing artifact implementation | Consumer must be updated to match filenames or producer's internal layout |

A relative path may appear to work on a developer's machine because the output already exists from a previous build. That does not prove the build graph was declared correctly. When running from a clean state or invoking only the consumer task, failures appear.

### Paths Are Not Contracts Between Modules

A contract should describe **what component is provided and how the consumer uses it**. A file path is an implementation detail of the producer or of Gradle.

For example, **:domain** might switch from a JAR to another variant, change its output directory, or be supplied from an included build. If the consumer depends on a project component, Gradle handles those changes via metadata/variants. If the consumer depends on a hard-coded path string, any layout change can force edits to the consumer.

## 3. Setting Up a Multi-Project Build with settings.gradle

Before declaring project dependencies, projects must be included in the build via the settings file.

Example structure:

~~~text
shop/
  settings.gradle
  build.gradle
  domain/
    build.gradle
    src/main/java/...
  app/
    build.gradle
    src/main/java/...
~~~

The `settings.gradle` file:

~~~groovy
rootProject.name = 'shop'
include 'domain', 'app'
~~~

Then, in `app/build.gradle`:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation project(':domain')
}
~~~

The project path **:domain** is an identifier within the Gradle build. It is not a relative file path manually assembled by the consumer.

If the physical directory differs from the project name, map it in settings:

~~~groovy
include 'domain'
project(':domain').projectDir = file('modules/business-domain')
~~~

The consumer still declares:

~~~groovy
dependencies {
    implementation project(':domain')
}
~~~

Changing physical locations is managed in settings. Consumers continue using stable project paths.

### Project Paths and Filesystem Paths Have Different Roles

| Identifier | Role |
|---|---|
| **:domain** | Project identifier within the Gradle build |
| **modules/business-domain** | Directory location mapped by settings |
| **project(':domain')** | Reference to the project's component |
| **../domain/build/libs/domain.jar** | File path assumed manually by the consumer |

When repository layout changes, only the project mapping needs adjustment if the project path remains the same. Consumers do not have to recalculate paths.

## 4. Using Project Dependencies for Java Modules

For Java modules in the same Gradle build, a project dependency is usually the right way for one module to consume a library produced by another module.

For example:

~~~groovy
// domain/build.gradle
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:money-api:1.0'
    implementation 'org.example:domain-internal:1.0'
}
~~~

~~~groovy
// app/build.gradle
plugins {
    id 'java'
}

dependencies {
    implementation project(':domain')
}
~~~

When **:app** needs to compile or run, Gradle uses the component/variant provided by **:domain**. The Java Library plugin distinguishes API variants from runtime variants, allowing the consumer to receive dependencies suited to its usage.

Do not replace a project dependency by adding the generated JAR file inside `build/libs`. A project dependency gives Gradle information about the producer project, variants, artifacts, and required build relationships.

### Project Dependencies Do Not Require the Consumer to Know the JAR Name

The producer's archive name can change via configuration:

~~~groovy
tasks.named('jar', Jar) {
    archiveBaseName = 'business-domain'
    archiveVersion = '2.0'
}
~~~

The consumer can still use:

~~~groovy
dependencies {
    implementation project(':domain')
}
~~~

Gradle uses project dependency metadata to locate the matching artifact. The consumer does not need to update paths when archive names change.

### Choosing api or implementation in the Consumer

In a final application, direct dependencies are typically declared with **implementation**. If the consuming project is a library and types from the producer appear in the consumer's public API, consider **api** per Java Library plugin conventions.

For example:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':domain-api')
    implementation project(':domain-implementation')
}
~~~

**api** exposes the dependency to downstream consumers on their compile API. **implementation** keeps the dependency on the library's implementation side. This is a decision about dependency visibility, not a way of picking file paths.

## 5. Gradle Variants and Outgoing Artifacts

A project can provide multiple variants. A variant describes a component intended for a specific usage, complete with attributes and artifacts.

With the Java Library plugin, typical configurations include:

| Configuration | Role |
|---|---|
| **apiElements** | Variant used by consumers for the compile API |
| **runtimeElements** | Variant used by consumers for runtime |
| **implementation** | Where the producer declares internal dependencies |
| **api** | Where the producer declares public API dependencies |

Configurations like **apiElements** and **runtimeElements** are outgoing variants consumable by other projects. They carry attributes that help Gradle select the right variant.

Consumers usually do not need to reference `apiElements` or `runtimeElements` directly. Declaring a standard project dependency lets Gradle select the variant matching compile/runtime usage and other attributes automatically.

### Producer Publishes a Component, Consumer Declares a Need

~~~text
:domain
  |
  +--> apiElements
  |       +--> API artifact
  |       +--> API dependencies
  |
  +--> runtimeElements
          +--> Runtime artifact
          +--> Runtime dependencies
                 |
                 v
              :app
        requests compile/runtime usage
~~~

This organization decouples the producer's contract from file layout. The consumer describes its need; Gradle selects the compatible variant and artifact.

### Attributes Influence Variant Selection

Variants can be described by attributes such as:

- Usage: compile or runtime.
- Category: library, platform, or documentation.
- Library elements: component form such as JAR.
- Target JVM version: targeted JVM version.
- Attributes defined by plugins or the build itself.

If the producer has no variant compatible with the consumer's request, Gradle may report an error that no matching variant was found. In that case, inspect attributes and metadata rather than working around it by hard-coding a JAR path.

## 6. Wiring Task Outputs with Providers

Not every output is a Java library. A task can generate a schema file, metadata, a report, an archive, or a source directory. When another task needs that output, pass a provider of the output rather than manually constructing paths.

Gradle provides properties such as:

- **RegularFileProperty**: represents a single file.
- **DirectoryProperty**: represents a directory.
- **Property\<T\>**: represents a Gradle-managed value.
- **ConfigurableFileCollection**: represents a collection of files.
- **Provider\<T\>**: represents a value computed lazily when needed.

A provider obtained from a task output can carry information about the task that creates it. When that provider is wired into another task's input, Gradle can infer the dependency relationship between producer and consumer.

### Example Producer Task Creating a File

Suppose a `GenerateCatalog` task creates a JSON file:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateCatalog extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = '{"catalog":"generated"}'
    }
}

def generateCatalog = tasks.register('generateCatalog', GenerateCatalog) {
    outputFile.set(layout.buildDirectory.file('generated/catalog.json'))
}
~~~

The task declares its output via `RegularFileProperty` and `@OutputFile`. The producer derives the path from `layout.buildDirectory`, so it automatically follows the project's configured build directory.

### Example Consumer Task Receiving the Output Provider

A consumer task with an input file:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.TaskAction

abstract class InspectCatalog extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getCatalogFile()

    @TaskAction
    void inspect() {
        def input = catalogFile.get().asFile
        println "Reading: " + input.name
        println input.text
    }
}

tasks.register('inspectCatalog', InspectCatalog) {
    catalogFile.set(generateCatalog.flatMap { it.outputFile })
}
~~~

The key line is:

~~~groovy
catalogFile.set(generateCatalog.flatMap { it.outputFile })
~~~

The consumer obtains the output property from the task provider. Gradle recognizes that this file is produced by `generateCatalog` and adds the producer task to the graph whenever the consumer needs to run.

Run:

~~~shell
./gradlew inspectCatalog
~~~

Gradle runs the producer before the consumer whenever the output needs to be created. The consumer's author does not need to know the physical path `generated/catalog.json`.

### Why Use flatMap?

`generateCatalog` is a `TaskProvider` for `GenerateCatalog`. `outputFile` is a property on the task. `flatMap` extracts the property's provider from inside the task provider without forcing the task to be realized eagerly during configuration.

This preserves Gradle's laziness and keeps data wiring between tasks explicit.

### Providers Must Be Tied to a Task-Owned Output

If you only create a provider from a path string:

~~~groovy
def catalogFile = layout.buildDirectory.file('generated/catalog.json')
~~~

that provider represents a file location, but by itself it does not state which task produces the file. If a consumer only uses that path provider, Gradle may not know it needs to run the producer.

Pass the provider from a task output or declare `builtBy`/dependencies accordingly when using a file collection. Producer relationships must be described explicitly; they cannot be inferred merely from two tasks happening to reference the same path.

## 7. Using Task Dependencies and Output Providers for Their Intended Purpose

You can declare an explicit dependency:

~~~groovy
tasks.register('inspectCatalog') {
    dependsOn tasks.named('generateCatalog')

    doLast {
        def file = layout.buildDirectory.file('generated/catalog.json').get().asFile
        println file.text
    }
}
~~~

This tells Gradle that the producer must run before the consumer. However, the consumer still constructs the output path manually. If the producer changes its output location, the consumer must be updated to match.

Passing the output provider into the task input as shown earlier is better. That expresses both pieces of information:

1. Which file the consumer needs.
2. Which task produces that file.

| Wiring Approach | Task dependency | Output data |
|---|---|---|
| Hard-coded path only | Not inferred | Consumer locates file itself |
| `dependsOn(producer)` + hard-coded path | Yes | Consumer still locates file itself |
| Passing task output provider to task input | Can be inferred from provider | Data is wired directly |
| File collection with `builtBy(producer)` | Has producer metadata | Consumer receives file collection |

### When Is dependsOn Still Appropriate?

`dependsOn` is appropriate when the consumer needs the producer to finish without directly consuming an output property—for example, a task orchestrating a verification step or a lifecycle task.

If the consumer needs a specific file, prefer wiring the file into an input property. `dependsOn` only describes execution ordering/dependency; it does not replace declaring inputs.

### Do Not Use mustRunAfter Instead of a Data Dependency

`mustRunAfter` only constrains ordering when both tasks are already selected in the graph. It does not add the producer to the graph and does not pass outputs to the consumer.

If a consumer needs a file created by a producer, use a task output provider or an appropriate dependency. A pure ordering rule does not guarantee the file exists.

## 8. Sharing Outputs Across Projects

When an output is created in one project and consumed from another, choose the mechanism based on the output type.

### Case A: Output Is a Java Library

Use a project dependency:

~~~groovy
// app/build.gradle
dependencies {
    implementation project(':domain')
}
~~~

This is the standard approach when one project's source code uses classes from another Java project. Gradle handles compile/runtime variants and task dependencies automatically.

### Case B: Output Is a Custom Artifact

Suppose project `schema` creates a normalized schema file and project `service` needs to read it. You can expose the file via an outgoing configuration on the producer and resolve it from the consumer.

Producer `schema/build.gradle`:

~~~groovy
import org.gradle.api.attributes.Usage

def generateSchema = tasks.register('generateSchema', GenerateSchemaTask) {
    outputFile.set(layout.buildDirectory.file('generated/schema.json'))
}

configurations {
    schemaElements {
        canBeConsumed = true
        canBeResolved = false

        attributes {
            attribute(
                Usage.USAGE_ATTRIBUTE,
                objects.named(Usage, Usage.JAVA_RUNTIME)
            )
        }

        outgoing.artifact(generateSchema.flatMap { it.outputFile })
    }
}
~~~

This example assumes `GenerateSchemaTask` is a task type defined in build logic with an `outputFile` property of type `RegularFileProperty` annotated with `@OutputFile`.

Consumer `service/build.gradle`:

~~~groovy
import org.gradle.api.attributes.Usage

configurations {
    schemaInput {
        canBeConsumed = false
        canBeResolved = true

        attributes {
            attribute(
                Usage.USAGE_ATTRIBUTE,
                objects.named(Usage, Usage.JAVA_RUNTIME)
            )
        }
    }
}

dependencies {
    schemaInput project(
        path: ':schema',
        configuration: 'schemaElements'
    )
}

tasks.register('inspectSchema') {
    inputs.files(configurations.schemaInput)

    doLast {
        configurations.schemaInput.files.each { file ->
            println file.absolutePath
        }
    }
}
~~~

The producer exposes the file through `schemaElements`. The consumer declares a project dependency targeting that configuration. When resolving the configuration, Gradle obtains the artifact created by the producer task and tracks the task dependency via the outgoing artifact provider.

This illustrates a custom artifact contract. In a real system, design attributes suited to the data type and usage, and use dedicated types/attributes if the build supplies multiple kinds of artifacts. Do not reuse a single generic usage across artifacts with different meanings if that could cause Gradle to select the wrong variant.

### Case C: Output Is a File Set or Directory

If the producer provides multiple files or a directory, you can use `ConfigurableFileCollection`, `DirectoryProperty`, or a suitable directory artifact. Declare the producer of those files clearly.

Example within the same project:

~~~groovy
tasks.register('collectReports') {
    inputs.files(tasks.named('generateReports').map { it.outputDirectory })

    doLast {
        inputs.files.files.each { println it }
    }
}
~~~

In a real task type, declare inputs via dedicated properties rather than reading `inputs.files` directly if specific processing logic is needed. This example is meant to show the consumer receiving an output property from the producer instead of guessing a directory path.

## 9. Generated Sources Between Modules

A common scenario is a producer module generating Java code and a consumer module compiling that code.

If the generated code belongs to the same project, you can attach the generator task's output directory to the source set:

~~~groovy
def generateSources = tasks.register('generateSources', GenerateSourcesTask) {
    outputDirectory.set(layout.buildDirectory.dir('generated/sources/main'))
}

sourceSets {
    main {
        java.srcDir(generateSources.flatMap { it.outputDirectory })
    }
}
~~~

The output directory provider tells Gradle which task produces the source directory. The compile task is automatically wired to the producer so the generator runs before compilation.

For generated sources supplied by another project, expose an appropriate artifact/variant from the producer. The consumer declares a dependency on that variant and attaches the file/directory to its source set or task input.

### Avoid Generating Code into src/main/java

Do not write generated source code into version-controlled source directories by default. The `build/generated` directory is usually more suitable because:

- Outputs can be deleted and regenerated cleanly.
- Hand-written source code stays separated from generated code.
- Gradle can manage task outputs.
- Build caching and up-to-date checking work when inputs/outputs are declared properly.
- Multiple developers/CI jobs can generate outputs from the same source tree.

If generated output must be committed for a specific reason, that should be an explicit repository workflow decision. Do not let tasks overwrite source files casually.

## 10. File Collections and builtBy

Sometimes a producer supplies a file collection that does not come from a single property. Gradle supports `builtBy` to attach producer task information to a file collection.

For example:

~~~groovy
def generatedFiles = files(
    layout.buildDirectory.file('generated/report.json')
).builtBy(tasks.named('generateReport'))

tasks.register('consumeReport') {
    inputs.files(generatedFiles)

    doLast {
        generatedFiles.each { file ->
            println file.text
        }
    }
}
~~~

`builtBy` declares which task creates the files in the collection. When the collection is used as a consumer task's input, Gradle can pull the producer into the graph.

However, if a task already exposes a `RegularFileProperty` or `DirectoryProperty` as its output, passing the provider directly from the task is usually clearer. Use `builtBy` when you need to describe a producer for a file collection built from other files/paths.

### builtBy Does Not Create the File

`builtBy` only declares a build relationship. It does not perform file writing and does not replace the producer task's output property. The producer must still have an action that creates the expected file at the declared location.

If the producer task fails to create the promised file, the consumer can still fail when reading the input.

## 11. Organizing Artifact Contracts with Configurations

When a module needs to provide a non-Java-library output, a consumable configuration is a clean way to create a contract between producer and consumer.

A configuration typically has role attributes:

| Attribute | Meaning |
|---|---|
| `canBeConsumed` | Can other projects retrieve artifacts from this configuration? |
| `canBeResolved` | Can the configuration be resolved into files/a dependency graph? |
| `canBeDeclaredAgainst` | Can dependencies be declared directly against this configuration? |
| `attributes` | Describes the variant to select the matching producer/consumer |
| `outgoing.artifact(...)` | Exposes the artifact provided by the producer |
| `extendsFrom` | Inherits dependencies from another configuration |

For a configuration that only provides artifacts:

~~~groovy
configurations {
    reportsElements {
        canBeConsumed = true
        canBeResolved = false
    }
}
~~~

For a configuration that only resolves artifacts from other projects:

~~~groovy
configurations {
    reportsInput {
        canBeConsumed = false
        canBeResolved = true
    }
}
~~~

Do not use a single configuration to declare dependencies, resolve them, and publish artifacts for every purpose. Separating roles keeps the build model understandable and prevents accidentally resolving the wrong configuration.

### Attributes Distinguish Artifact Types

If a producer supplies multiple variants, the consumer must declare attributes reflecting its needs. For example, two variants might both be ZIP files, where one is a deployable distribution and the other is an archive of test fixtures. Relying solely on the `.zip` extension is not enough to choose correctly.

You can define a custom attribute for a dedicated artifact kind. Producer and consumer then use the same attribute name/type and compatible values. Variant selection will rely on metadata instead of filenames or directory locations.

### Do Not Expose Internal Configurations as Stable Consumer APIs

Configurations can be implementation details. Expose only configurations that other projects genuinely need to consume. Name them to describe their contents/contract clearly, specify attributes, and keep output semantics stable.

## 12. Relationship Between Project Dependencies and Task Dependencies

The two dependency types can connect to each other, yet they answer different questions.

| Question | Mechanism |
|---|---|
| `:app` needs the library provided by `:domain` | Project dependency |
| Which compile/runtime variant does `:domain` provide | Outgoing variants and attributes |
| Which outputs does `compileJava` need | Task inputs/classpath |
| Which file does `generateSchema` create | Task output property |
| `inspectSchema` needs the file generated by the generator | Output provider wired to task input |
| One task must run after another without consuming its output directly | `dependsOn` or appropriate ordering rule |

For example:

~~~groovy
dependencies {
    implementation project(':domain')
}
~~~

describes a component dependency. Whereas:

~~~groovy
tasks.register('packageDomain') {
    dependsOn project(':domain').tasks.named('jar')
}
~~~

describes an explicit task dependency. In most cases where you consume a Java library, you do not need to manually wire `jar` like in the second snippet; a project dependency already tells Gradle which component needs to be resolved and built.

Directly accessing another project's tasks to stitch workflows together increases coupling between projects. Prefer project dependencies and variants when the consumer needs a component; use task output providers when a specific output is needed; use direct task dependencies only for deliberate orchestration relationships.

## 13. Avoid Accessing Another Project's Tasks by Path and Cross-Configuration

Another anti-pattern is a consumer accessing a producer's task model during configuration:

~~~groovy
// Anti-pattern: avoid as a standard way to wire data
def producerTask = project(':domain').tasks.named('generateMetadata')
~~~

Accessing another project's tasks can make build configuration depend on project evaluation order, increase coupling, and hinder the configuration cache or project isolation.

When sharing outputs across project boundaries, expose artifacts via an outgoing configuration/variant and let consumers declare dependencies. The producer owns its tasks and outputs; the consumer interacts only with the published contract.

### Avoid afterEvaluate and evaluationDependsOn to Fix Wiring Errors

Workarounds such as `afterEvaluate` or `evaluationDependsOn` are sometimes added to force another project to configure first. They usually mask underlying issues in the dependency or provider model.

If a consumer needs an artifact from a producer, a project dependency or consumable configuration usually expresses the need properly. If one task needs another task's output, use an output provider. Only control evaluation order for special reasons when you understand the configuration impact.

## 14. Build Cache and Up-to-Date Checking Depend on Explicit Inputs/Outputs

Gradle can only determine whether a task needs to re-run when it knows which data affects the result and which outputs are produced.

A producer task should declare:

- Input files/directories/values affecting the result.
- Output files/directories produced.
- Toolchains or classpaths if they affect the result.
- Environment parameters affecting the output in an appropriate manner.

For example:

~~~groovy
abstract class GenerateIndex extends DefaultTask {
    @InputDirectory
    abstract DirectoryProperty getSourceDirectory()

    @OutputFile
    abstract RegularFileProperty getIndexFile()

    @TaskAction
    void generate() {
        def source = sourceDirectory.get().asFile
        def destination = indexFile.get().asFile

        destination.parentFile.mkdirs()
        def names = source.listFiles()
            .findAll { it.isFile() }
            .collect { it.name }
            .sort()

        destination.text = names.join(System.lineSeparator())
    }
}
~~~

The consumer receives `indexFile` via a provider. When `sourceDirectory` changes, Gradle knows the producer must re-run. When outputs remain valid, Gradle can mark the task `UP-TO-DATE` or restore outputs from the build cache if the task is cacheable and meets the relevant conditions.

If a consumer reads a hard-coded path without declaring the input, Gradle may not know that file affects the result. The task may be skipped incorrectly or cache unsafe outputs.

### Outputs Should Be Stable and Stay Within Owned Areas

A producer should write outputs into its own build directory unless there is an explicit reason to publish elsewhere. Do not write into another project's build directory or a consumer's source tree.

Clear ownership ensures:

- Producer `clean` manages outputs properly.
- Two projects never overwrite the same output.
- Tasks can run in parallel when there are no conflicts.
- Cache entries store/restore outputs cleanly per task.
- Consumers receive only data explicitly exposed by the producer.

## 15. Outputs Between Modules in CI

Local builds can accidentally succeed because stale outputs still sit on disk. Clean CI runners routinely expose dependencies on manual file paths.

A multi-module pipeline should be able to build from a clean checkout:

~~~text
CI checkout
    |
    v
Gradle Wrapper
    |
    v
Resolve project dependencies
    |
    v
Build producer outputs
    |
    v
Build consumer modules
    |
    v
Run tests
    |
    v
Package artifacts
~~~

Gradle can build the graph from project dependencies and task inputs/outputs. If producer outputs are declared properly, CI does not need to run an earlier manual command just to generate a file that a consumer looks up by path.

### Verifying by Running the Consumer from a Clean State

A useful check is deleting project outputs using the normal build workflow and then invoking the consumer task directly:

~~~shell
./gradlew clean
./gradlew :app:compileJava
~~~

If `:app` needs `:domain`, Gradle must build the required dependency. If a consumer reads a file generated from another project, the task graph must include the producer task via a project dependency or output provider/variant.

There is no need to run content QA while authoring; this is a technical procedure maintainers can use to verify wiring in a real repository.

### Do Not Rely on External CI Command Order When Dependencies Belong in the Build

A pipeline might write:

~~~shell
./gradlew :domain:generateMetadata
./gradlew :app:consumeMetadata
~~~

This may work, but it makes external orchestration responsible for preserving order. If someone invokes `:app:consumeMetadata` directly, the producer may not have run yet.

When a dependency is part of the build model, express it in Gradle. CI only needs to invoke the desired target; Gradle constructs the proper graph.

## 16. Included Builds and Artifacts from Other Builds

Project dependency `project(':domain')` applies to projects belonging to the same Gradle build. When code is organized into an included build or an independent build, consumption works differently.

### Included Builds

An included build is connected in settings:

~~~groovy
includeBuild('build-logic')
~~~

An included build remains a separate build with its own settings, project model, and lifecycle. Gradle can connect components across builds via composite build substitution or plugin management as configured.

Do not assume an included build's project paths always match the root build's project paths. Use Gradle's composite build mechanisms and dependency coordinates/variants.

### Independent Builds and Repository Artifacts

If producer and consumer are built independently, the producer can publish artifacts to a Maven/Ivy repository or an internal repository. The consumer declares a module dependency by coordinates:

~~~groovy
dependencies {
    implementation 'com.example:domain-library:2.0'
}
~~~

Gradle resolves artifacts and metadata from the repository. The consumer does not need to know the producer's checkout directory or where the producer ran its build.

This is the appropriate boundary when modules have independent release lifecycles or are consumed across multiple repositories.

## 17. End-to-End Example: Schema Producer and Service Consumer

Suppose a repository has two projects:

~~~text
platform/
  settings.gradle
  schema/
    build.gradle
    src/main/...
  service/
    build.gradle
    src/main/...
~~~

**:schema** creates a JSON schema file. **:service** needs that file to generate code or validate configuration.

### Producer Owns the Task

`schema/build.gradle`:

~~~groovy
def generateSchema = tasks.register('generateSchema', GenerateSchemaTask) {
    inputDirectory.set(layout.projectDirectory.dir('src/main/schema'))
    outputFile.set(layout.buildDirectory.file('generated/schema.json'))
}
~~~

Task type `GenerateSchemaTask` declares an input directory and output file using managed properties.

### Producer Exposes the Artifact

~~~groovy
configurations {
    schemaElements {
        canBeConsumed = true
        canBeResolved = false
        outgoing.artifact(generateSchema.flatMap { it.outputFile })
    }
}
~~~

If the build has multiple schema kinds or consumption purposes, add attributes to distinguish variants.

### Consumer Declares the Dependency

`service/build.gradle`:

~~~groovy
configurations {
    schemaInput {
        canBeConsumed = false
        canBeResolved = true
    }
}

dependencies {
    schemaInput project(
        path: ':schema',
        configuration: 'schemaElements'
    )
}
~~~

The consumer task uses the configuration as an input:

~~~groovy
tasks.register('validateSchema') {
    inputs.files(configurations.schemaInput)

    doLast {
        configurations.schemaInput.files.each { file ->
            println 'Validating ' + file.name
        }
    }
}
~~~

When `validateSchema` resolves `schemaInput`, Gradle retrieves the artifact from the producer and runs the task that generates the required output. The consumer does not need to know the file sits at `schema/build/generated/schema.json`.

This illustrates a custom artifact contract. If the schema is only used within the same project, you can wire the task output provider directly. If the schema is an API consumed by multiple projects, an outgoing configuration with attributes establishes a cleaner boundary.

## 18. Common Misconceptions

| Common misconception | Accurate understanding |
|---|---|
| A project dependency and a path to a JAR are the same | Project dependencies provide components, variants, and build relationships; a file path only points to a location |
| `dependsOn` automatically transfers output files | It establishes execution dependency; the consumer still needs to receive the file via an input/provider or file collection |
| `mustRunAfter` guarantees the producer runs | It only orders execution if both tasks are already selected |
| File existing locally proves the task graph is right | The file could be a stale output from an earlier build |
| Producer's JAR filename is the contract | The contract should be the project component or outgoing artifact/variant |
| `project(':domain')` depends on physical directories | Project paths are mapped to project directories by settings |
| `apiElements` and `runtimeElements` are tasks | They are outgoing configurations/variants |
| Every output must be a JAR | Outputs can be single files, directories, archives, generated sources, or metadata |
| A provider is just a shorter way to write a path | A provider can carry producer metadata and defer value computation |
| `builtBy` creates the output | It declares which task creates the file; the task action must still write the file |
| Reading another project's task is the best way to share outputs | Expose components/variants or wire task outputs via contracts |
| Running producer before consumer in CI replaces the dependency model | External sequential commands do not ensure the consumer builds properly when invoked alone |
| Build cache automatically knows every file read | Inputs/outputs must be declared explicitly |
| Gradle multi-project builds and JPMS modules are the same thing | A Gradle project is a build unit; a JPMS module is a Java module unit |

## 19. Workflow for Designing Outputs Between Modules

When one module needs outputs from another module, determine in order:

1. **Identify the producer**: which project/task owns the data and is responsible for generating the output?
2. **Identify the output type**: Java library, JAR, single file, directory, generated source, report, or distribution?
3. **Identify the consumer**: which project/task needs the output and uses it for compile, runtime, or a build step?
4. **Choose the contract**:
   - Java library in the same build: project dependency.
   - Task output in the same project: wire task output provider to task input.
   - Custom artifact across projects: outgoing configuration/variant and project dependency.
   - Artifact across independent builds: publish/consume via repository.
5. **Declare inputs/outputs**: producer marks outputs; consumer declares inputs with appropriate properties/file collections.
6. **Wire dependencies**: use providers with producer metadata, outgoing artifacts, or `builtBy` when appropriate.
7. **Avoid internal paths**: do not construct `../other/build/...` or producer archive filenames manually.
8. **Verify from a clean state**: invoke the consumer task directly and inspect the graph to confirm the producer is included.
9. **Account for caching and parallelism**: ensure outputs belong to the producer, inputs are declared, and no two tasks write to the same file.

A sound design lets the consumer state only **what kind of data it needs**. The producer decides **how and where that data is created**. Gradle connects the two sides via project dependencies, variants, or task output providers so the build remains valid even when directory layouts, artifact names, build directories, and execution environments change.
