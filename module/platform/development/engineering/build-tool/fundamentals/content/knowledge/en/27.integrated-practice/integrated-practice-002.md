# Designing Build Steps with Inputs, Outputs, and Dependencies

A reliable Gradle build needs to clearly describe three things: what data each step needs, what data it produces, and which steps it depends on. When these relationships are fully declared, Gradle can construct the correct task graph, run tasks in the required order, avoid executing unnecessary work, and safely reuse outputs.

Conversely, if a build relies solely on command order, manually concatenated file paths, or implicit machine state, it may succeed in one attempt but fail when run from a clean state, when invoking a task directly, when enabling parallel execution, or when moving to CI.

This lesson guides designing a build pipeline following the **input → task → output** model, how to wire steps using Providers, distinguishing data dependencies from ordering constraints, organizing lifecycle tasks, and applying that model to a multi-step project.

## 1. Basic Model: Input, Task, and Output

A task is a unit of work in Gradle. It takes inputs, performs an action, and can produce outputs.

~~~text
             Input
       source / config / tool
                 |
                 v
          +-------------+
          |    Task     |
          |  transform  |
          +-------------+
                 |
                 v
              Output
        file / directory / report
~~~

Examples in a Java project:

- Source files are inputs to the compilation task.
- Compile classpath is an additional input to the compiler.
- Class files are outputs of the compilation task.
- Class files and runtime dependencies are inputs to the packaging task.
- A JAR is the output of the packaging task.
- The JAR and test configuration are inputs to appropriate testing steps.

A build with multiple tasks forms a network of relationships:

~~~text
Java source -----------+
                       |
Compile classpath -----+----> compileJava ----> class files
                                                   |
                                                   v
Resources ------------------------------------> processResources
                                                   |
                                                   v
                                           classes output
                                                   |
                                                   v
                                              jar task
                                                   |
                                                   v
                                                app.jar
                                                   |
                                                   v
                                           integration test
~~~

The diagram is a conceptual model. Gradle plugins may create additional concrete tasks, outputs, and dependencies. The key point is that each task must accurately describe the data it needs and the data it owns.

### Three Questions When Designing Each Step

For each task, answer:

1. **Input:** Which files, values, dependencies, tools, or configurations affect the result?
2. **Output:** Which files/directories does the task create or update?
3. **Dependency:** Which tasks must provide data or complete before this task?

If one of the three questions cannot be answered, the task risks depending on hidden state or creating an incomplete build graph.

## 2. The Task Graph Is How Gradle Organizes Build Steps

Gradle does not simply execute lines in a build script from top to bottom. The build script primarily configures the project and registers tasks. When a user requests a task, Gradle determines the necessary tasks and builds a dependency graph.

Example:

~~~groovy
tasks.register('compileModel') {
    doLast {
        println 'Compile model'
    }
}

tasks.register('packageModel') {
    dependsOn tasks.named('compileModel')

    doLast {
        println 'Package model'
    }
}
~~~

When running:

~~~shell
./gradlew packageModel
~~~

Gradle puts `compileModel` into the graph because `packageModel` declares `dependsOn`. The `compileModel` task must run before `packageModel`.

~~~text
packageModel requested
        |
        v
   packageModel
        |
        | dependsOn
        v
   compileModel
        |
        v
   execution order
   compileModel
        |
        v
   packageModel
~~~

The task graph contains only the tasks required for the requested tasks and their dependencies. Declaring a task in the build script does not mean it will run in every build.

### Registering a Task Is Not Executing a Task

Example:

~~~groovy
tasks.register('generateIndex') {
    doLast {
        println 'Generate index'
    }
}
~~~

This snippet registers the task. The action only runs when the task is directly requested or added to the graph via a dependency.

This allows Gradle to configure builds lazily and execute only the necessary work.

## 3. Distinguishing Data Dependencies from Ordering Dependencies

A build often has multiple types of task relationships. Choose the right type so Gradle understands both the graph and the data.

| Mechanism | Meaning | Automatically adds producer task to graph? | Passes data? |
|---|---|---:|---:|
| Task output Provider wired to task input | Consumer needs output produced by producer | Can be inferred automatically | Yes |
| dependsOn | Consumer needs another task to execute | Yes | Does not pass data automatically |
| mustRunAfter | If both tasks are selected, this task runs after the other | No | No |
| shouldRunAfter | Ordering hint if it creates no conflict | No | No |
| finalizedBy | Runs finalizer after the finalized task | Can add finalizer to graph | No |
| builtBy on a file collection | File collection is produced by a specific task | Can be inferred when collection is used | Has file collection |

### dependsOn Is Used When Another Task Is Needed

For example, a release check task needs a metadata verification task to finish first:

~~~groovy
tasks.register('releaseGate') {
    dependsOn tasks.named('verifyMetadata')
}
~~~

Here `releaseGate` does not necessarily receive output files directly from `verifyMetadata`. It simply needs that task to execute.

### mustRunAfter Does Not Replace dependsOn

~~~groovy
tasks.named('packageApp') {
    mustRunAfter tasks.named('generateConfig')
}
~~~

This rule only takes effect if both `packageApp` and `generateConfig` are already selected into the graph. If a user runs `packageApp` alone, `mustRunAfter` does not automatically add `generateConfig`.

If `packageApp` needs a file produced by `generateConfig`, wire the output provider or declare `dependsOn` along with the appropriate input.

### shouldRunAfter Is an Ordering Hint

`shouldRunAfter` is useful when preferring an order without creating a hard dependency. Gradle may ignore the ordering rule if applying it causes issues with the graph or parallel execution.

Do not use `shouldRunAfter` to represent a mandatory data relationship.

### finalizedBy for Teardown/Post Steps

A task might need another task to run after completion, such as cleaning up temporary resources or collecting diagnostic data:

~~~groovy
tasks.named('integrationTest') {
    finalizedBy tasks.named('collectTestEvidence')
}
~~~

A finalizer is suitable for work that needs to run after a task even if the finalized task fails under conditions Gradle supports. It is not a replacement for dependencies between two steps producing and consuming outputs.

## 4. Declaring Inputs and Outputs So Gradle Understands the Task

Gradle needs task metadata to know when a task can be skipped, cached, or re-run. Custom tasks should use managed properties and appropriate annotations.

Common annotations:

| Annotation | Purpose |
|---|---|
| @Input | Scalar value affecting output |
| @InputFile | Single input file |
| @InputFiles | Collection of input files |
| @InputDirectory | Input directory |
| @Classpath | Classpath input |
| @CompileClasspath | Compile classpath with appropriate normalization |
| @OutputFile | Single output file |
| @OutputDirectory | Output directory |
| @Nested | Object containing declared properties |
| @Internal | Property not fingerprinted as input/output |
| @LocalState | Local task state, not shareable output |

For example, a task that takes an environment name and a configuration file and creates a report:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class CreateEnvironmentReport extends DefaultTask {
    @Input
    abstract Property<String> getEnvironmentName()

    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getConfigurationFile()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void createReport() {
        def config = configurationFile.get().asFile
        def report = reportFile.get().asFile

        report.parentFile.mkdirs()
        report.text = [
            "Environment: " + environmentName.get(),
            "Config file: " + config.name,
            "Config bytes: " + config.length()
        ].join(System.lineSeparator())
    }
}
~~~

Registering the task:

~~~groovy
tasks.register('createEnvironmentReport', CreateEnvironmentReport) {
    environmentName.set(
        providers.gradleProperty('environmentName').orElse('development')
    )

    configurationFile.set(
        layout.projectDirectory.file('config/app.properties')
    )

    reportFile.set(
        layout.buildDirectory.file('reports/environment.txt')
    )
}
~~~

In the example:

- `environmentName` is a scalar input.
- `configurationFile` is an input file.
- `reportFile` is an output file.
- The output path is inside the build directory managed by Gradle.

If the configuration file content changes, the task can be re-run. If the `environmentName` property changes, the task also recognizes a different input. If the report output remains valid and inputs have not changed, Gradle can mark the task `UP-TO-DATE`.

### All Data Affecting the Result Must Be an Input

If a task also reads an environment variable, template file, system property, or tool version without declaring it, Gradle cannot fully fingerprint the task.

Example to avoid:

~~~groovy
@TaskAction
void createReport() {
    def region = System.getenv('DEPLOY_REGION')
    // Output depends on region, but region is not declared.
}
~~~

You can model the environment value as an input property:

~~~groovy
@Input
abstract Property<String> getDeployRegion()
~~~

When configuring the task, pass the value in an environment-appropriate manner. This makes the relationship between data and output explicit.

Do not mark a property that genuinely affects output as `@Internal` just to stop Gradle from reporting input changes. Doing so can cause false up-to-date status or incorrect cache hits.

## 5. Outputs Must Be Clearly Owned by the Task

Each task should have well-defined outputs that do not conflict with other tasks.

Some principles:

- Write outputs into the build directory or designated output area.
- Do not overwrite developer-managed source files.
- Do not let two tasks write to the same file.
- Do not write into another project's build directory.
- Declare every output file/directory the task creates.
- Do not use another task's output as an uncontracted temporary directory.

Example:

~~~groovy
tasks.register('generateManifest') {
    def manifestFile = layout.buildDirectory.file('generated/manifest.txt')

    outputs.file(manifestFile)

    doLast {
        def output = manifestFile.get().asFile
        output.parentFile.mkdirs()
        output.text = 'manifest-version=1'
    }
}
~~~

This declaration style fits simple tasks or experiments. For long-lived build logic, create a dedicated task type with clear managed properties, annotations, and actions.

### A Task Can Have Multiple Outputs

~~~groovy
@OutputDirectory
abstract DirectoryProperty getGeneratedDirectory()
~~~

When a task produces multiple related files, an output directory can represent that output area. However, the task must ensure it only writes files it owns and handles stale files appropriately.

If outputs are split into multiple areas with distinct meanings, multiple separate output properties can be declared for a clearer contract.

## 6. Providers Are How Data Is Wired Between Tasks

A Gradle `Provider` represents a value that can be computed when needed. When a `Provider` comes from an output property of a `TaskProvider`, it can carry information about the producer task.

This is a key mechanism for wiring tasks without manually concatenating file paths.

Suppose task A creates a file:

~~~groovy
abstract class GenerateCatalogTask extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = 'catalog-generated'
    }
}
~~~

Register the producer task:

~~~groovy
def generateCatalog = tasks.register(
    'generateCatalog',
    GenerateCatalogTask
) {
    outputFile.set(
        layout.buildDirectory.file('generated/catalog.txt')
    )
}
~~~

Task B receives task A's output:

~~~groovy
abstract class VerifyCatalogTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getCatalogFile()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void verify() {
        def catalog = catalogFile.get().asFile
        def report = reportFile.get().asFile

        if (!catalog.exists() || catalog.length() == 0) {
            throw new GradleException('Catalog is missing or empty')
        }

        report.parentFile.mkdirs()
        report.text = 'Catalog verified: ' + catalog.name
    }
}
~~~

Wire the output provider:

~~~groovy
tasks.register('verifyCatalog', VerifyCatalogTask) {
    catalogFile.set(
        generateCatalog.flatMap { it.outputFile }
    )

    reportFile.set(
        layout.buildDirectory.file('reports/catalog-verification.txt')
    )
}
~~~

The data wiring line is:

~~~groovy
catalogFile.set(generateCatalog.flatMap { it.outputFile })
~~~

Gradle knows the `catalogFile` input comes from `generateCatalog`'s `outputFile`. Therefore, when `verifyCatalog` is requested, the producer can be added to the task graph and run before the consumer if the output needs to be created.

The consumer does not have to guess where the file resides.

### map and flatMap

A `TaskProvider` can be transformed to obtain a task property:

- `map` is used when the callback returns a value/provider in the appropriate nested type.
- `flatMap` is used when the callback returns a `Provider` and needs to flatten nested providers.

When obtaining a `RegularFileProperty` from a `TaskProvider`, `flatMap` is common:

~~~groovy
generateCatalog.flatMap { it.outputFile }
~~~

This preserves laziness and avoids realizing tasks prematurely during the configuration phase.

### A Path Provider Does Not Necessarily Know the Producer

Example:

~~~groovy
def catalogPath = layout.buildDirectory.file('generated/catalog.txt')
~~~

This provider represents a file location. It does not automatically state that the `generateCatalog` task produces that file.

If the consumer only receives `catalogPath`, Gradle may not know it needs to run the producer. Obtain the provider from the task's output property or attach the producer via `builtBy` when using an appropriate file collection.

## 7. Integrated Example: generate → verify → package

A small pipeline may consist of three steps:

1. `generateCatalog` creates a catalog file from a schema directory.
2. `verifyCatalog` reads the generated file and creates a verification report.
3. `packageCatalog` packages the catalog into a ZIP.

~~~text
Schema files
     |
     v
generateCatalog
     |
     +--------------------+
     |                    |
     v                    v
verifyCatalog        packageCatalog
     |                    |
     v                    v
verification report   catalog.zip
~~~

Each consumer receives the output provider from the producer. Because both `verifyCatalog` and `packageCatalog` need the catalog, Gradle can add `generateCatalog` to the graph once and execute it before both tasks.

### Defining the Producer

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.Internal
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input

abstract class GenerateCatalogTask extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSchemaDirectory()

    @Input
    abstract Property<String> getCatalogFormat()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def schemaRoot = schemaDirectory.get().asFile
        def output = outputFile.get().asFile

        def names = project.fileTree(schemaRoot) {
            include '**/*.yaml'
            include '**/*.yml'
        }.files.collect { file ->
            schemaRoot.toPath().relativize(file.toPath()).toString()
        }.sort()

        output.parentFile.mkdirs()
        output.text = (
            'format=' + catalogFormat.get() +
            System.lineSeparator() +
            names.join(System.lineSeparator())
        )
    }
}
~~~

The task receives a schema directory and format version. The output is a catalog file in the build directory.

### Defining the Verification Consumer

~~~groovy
abstract class VerifyCatalogTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getCatalogFile()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void verify() {
        def catalog = catalogFile.get().asFile
        def report = reportFile.get().asFile
        def lines = catalog.readLines('UTF-8')

        if (lines.size() < 2) {
            throw new GradleException('Catalog does not contain schema entries')
        }

        report.parentFile.mkdirs()
        report.text = 'Verified entries: ' + (lines.size() - 1)
    }
}
~~~

The task reads the generated file and produces a report. If the catalog lacks required data, the task throws `GradleException` and the build fails with a specific message.

### Registering Tasks and Wiring Providers

~~~groovy
plugins {
    id 'base'
}

def generateCatalog = tasks.register(
    'generateCatalog',
    GenerateCatalogTask
) {
    schemaDirectory.set(
        layout.projectDirectory.dir('src/main/schema')
    )
    catalogFormat.convention('v1')
    outputFile.set(
        layout.buildDirectory.file('generated/catalog/catalog.txt')
    )
}

def verifyCatalog = tasks.register(
    'verifyCatalog',
    VerifyCatalogTask
) {
    catalogFile.set(
        generateCatalog.flatMap { it.outputFile }
    )
    reportFile.set(
        layout.buildDirectory.file('reports/catalog/verification.txt')
    )
}

def packageCatalog = tasks.register('packageCatalog', Zip) {
    archiveBaseName.set('catalog')
    archiveVersion.set(project.version.toString())
    destinationDirectory.set(
        layout.buildDirectory.dir('distributions')
    )
    from(generateCatalog.flatMap { it.outputFile }) {
        rename { 'catalog.txt' }
    }
}

tasks.named('check') {
    dependsOn(verifyCatalog)
}

tasks.named('assemble') {
    dependsOn(packageCatalog)
}
~~~

This example assumes the task types are placed in build logic accessible to the build script, and the schema directory contains at least one YAML file. In an actual project, task types can be placed in `buildSrc` or a convention plugin for reuse.

The `verifyCatalog` and `packageCatalog` tasks receive providers for the producer's output. Gradle can infer data dependencies. The two tasks are attached to the `check` and `assemble` lifecycle tasks.

With the `base` plugin, `check` and `assemble` are lifecycle tasks. When running `build`, Gradle can execute both branches:

~~~text
build
  |
  +--> check
  |      |
  |      v
  |   verifyCatalog
  |      |
  |      v
  |   generateCatalog
  |
  +--> assemble
         |
         v
     packageCatalog
         |
         v
     generateCatalog
~~~

The `generateCatalog` task appears only once in the graph even with multiple consumers.

### Running Each Target

Generate catalog only:

~~~shell
./gradlew generateCatalog
~~~

Verify catalog only:

~~~shell
./gradlew verifyCatalog
~~~

Package only:

~~~shell
./gradlew packageCatalog
~~~

Run full lifecycle:

~~~shell
./gradlew build
~~~

When running `verifyCatalog` or `packageCatalog` directly, Gradle still knows it needs to generate the catalog first because the providers are properly wired.

## 8. When Is Explicit dependsOn Needed?

Provider wiring is a good choice when a consumer takes a producer's output. However, there are cases where a consumer needs a task to complete without directly consuming an output.

Examples:

- A license check task needs to run before a release task.
- An environment verification task must complete before a deployment operation.
- An aggregation task needs to wait for multiple verification tasks.
- A lifecycle task groups steps that have no shared output file.

In such cases, you can use:

~~~groovy
tasks.register('releaseCandidate') {
    dependsOn tasks.named('checkLicense')
    dependsOn tasks.named('verifyVersion')
    dependsOn tasks.named('assemble')
}
~~~

`releaseCandidate` is an aggregation task that does not necessarily do heavy work in an action. It brings the necessary tasks into the graph.

### dependsOn Does Not Describe Which Files Are Passed

If a consumer needs a specific file, it still must declare an input:

~~~groovy
tasks.register('consumeCatalog') {
    dependsOn tasks.named('generateCatalog')

    doLast {
        def file = layout.buildDirectory.file(
            'generated/catalog/catalog.txt'
        ).get().asFile

        println file.text
    }
}
~~~

This snippet has an execution dependency, but the consumer constructs the path manually. If the producer changes its output path, the consumer must be updated. It is better to use a task type with an input property and pass the output provider.

## 9. Using FileCollection and builtBy When a Set of Files Is Needed

A task can produce multiple files or a shared file collection. Gradle supports `ConfigurableFileCollection` and `builtBy` to describe the source that creates the files.

Example:

~~~groovy
def generatedFiles = files(
    layout.buildDirectory.file('generated/report.json'),
    layout.buildDirectory.file('generated/summary.txt')
).builtBy(tasks.named('generateReports'))

tasks.register('archiveReports', Zip) {
    from(generatedFiles)
    archiveFileName.set('reports.zip')
    destinationDirectory.set(layout.buildDirectory.dir('distributions'))
}
~~~

`builtBy` declares the task that creates the files in the collection. When `archiveReports` uses the collection, Gradle can add `generateReports` to the graph.

If the producer task has output properties, wiring properties/providers directly is usually clearer. `builtBy` is useful when a file collection is produced from multiple sources or when producer metadata needs to be attached to a collection.

### builtBy Does Not Create Files

`builtBy` only describes a build relationship. The `generateReports` task must still declare outputs and have an action that creates the exact files. If the files are not created, the archive task will still fail when reading inputs.

## 10. Organizing Lifecycle Tasks

Gradle plugins often provide lifecycle tasks to group multiple steps into easy-to-invoke targets.

With the Java plugin, common tasks include:

| Lifecycle/task | Role |
|---|---|
| classes | Prepares main classes and resources outputs |
| testClasses | Prepares test classes |
| test | Runs tests |
| check | Runs verification steps |
| jar | Creates JAR |
| assemble | Creates project artifacts |
| build | Combines verification and assemble |
| clean | Deletes project build outputs |

Lifecycle tasks typically contain no main work logic. They aggregate specialized tasks via dependencies.

Example of adding a verification step to `check`:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('verifyCatalog')
}
~~~

Adding a custom package to `assemble`:

~~~groovy
tasks.named('assemble') {
    dependsOn tasks.named('packageCatalog')
}
~~~

As a result, users can invoke standard targets:

~~~shell
./gradlew check
./gradlew assemble
./gradlew build
~~~

### Do Not Create One Monolithic Task for the Entire Build

A single task doing everything—generating, validating, compiling, packaging, and publishing—is usually hard to maintain. It hides inputs/outputs, makes running individual steps difficult, and makes reusing outputs hard.

Splitting into tasks with clear responsibilities helps:

- Run individual steps that need investigation.
- Let Gradle recognize step-by-step inputs/outputs.
- Make caching and up-to-date checking more accurate.
- Make parallel execution safer when tasks are independent.
- Let logs show which step failed.
- Make it easy to replace or add steps in the pipeline.

## 11. Independent Tasks Can Run in Parallel

If two tasks do not depend on each other's data and do not write to the same output, Gradle can execute them in parallel when parallel execution is enabled and conditions allow.

Example:

~~~text
          source files
           /       \
          v         v
    generateDocs  generateSchema
          |         |
          v         v
      docs.zip   schema.json
~~~

The two tasks have no dependency between them. They can run in parallel if there are no resource conflicts.

Then an aggregation task needs both outputs:

~~~text
generateDocs ----+
                 |
                 v
             assembleBundle
                 ^
                 |
generateSchema --+
~~~

The consumer can receive two output providers:

~~~groovy
tasks.register('assembleBundle', Zip) {
    from(generateDocs.flatMap { it.outputDirectory })
    from(generateSchema.flatMap { it.outputFile })
    archiveFileName.set('bundle.zip')
}
~~~

Gradle can infer dependencies from the task output providers fed into the `Zip` task's file collection.

### Avoiding Shared Mutable Outputs

If two tasks write to the same file, or one task reads a file while another modifies it, parallel execution can create race conditions.

Each output should have a clear single producer. If two tasks need the same data, let them read the producer's immutable output after the producer finishes.

## 12. Designing Lazy Tasks and Avoiding Eager Configuration

Gradle encourages task configuration avoidance so tasks are only configured when needed.

Prefer:

~~~groovy
def compileModel = tasks.register('compileModel') {
    doLast {
        println 'Compile model'
    }
}

tasks.named('packageModel') {
    dependsOn(compileModel)
}
~~~

Limit unnecessary eager access:

~~~groovy
tasks.create('compileModel') {
    doLast {
        println 'Compile model'
    }
}
~~~

`tasks.register` returns a `TaskProvider`. `tasks.named` references a registered task without forcing the task to be realized immediately.

### Avoiding afterEvaluate to Wire Dependencies

An older pattern you might encounter:

~~~groovy
afterEvaluate {
    tasks.named('packageModel') {
        dependsOn tasks.named('compileModel')
    }
}
~~~

If dependencies can be declared directly using providers and task registration, there is no need to defer configuration with `afterEvaluate`. `afterEvaluate` makes logic hard to trace, easily becomes dependent on evaluation order, and can create problems for configuration cache or project isolation.

### Avoiding Premature get() Calls

Example:

~~~groovy
def output = generateCatalog.get().outputFile.get().asFile
~~~

Reading file values during the configuration phase can force Gradle to realize tasks or compute properties earlier than needed. Pass providers to where they are used:

~~~groovy
generateCatalog.flatMap { it.outputFile }
~~~

Only call `get()` inside the task action when the task actually needs the file/value to execute.

## 13. Designing Tasks in Multi-Project Builds

A multi-project Gradle build can have a task graph spanning multiple projects.

Example:

~~~text
:contracts
    |
    v
:service
    |
    v
:application
~~~

If `:application` needs a library provided by `:service`, use a project dependency:

~~~groovy
// application/build.gradle
dependencies {
    implementation project(':service')
}
~~~

A project dependency describes the component needed. Gradle selects the variants and tasks needed to build the component.

If a consumer needs custom artifacts like schemas or reports, the producer can expose an outgoing configuration and the consumer resolves a project dependency to that configuration.

### Do Not Access Another Project's Tasks Just to Get Files

A tightly coupled pattern might look like:

~~~groovy
def producer = project(':contracts').tasks.named('generateSchema')
~~~

Accessing another project's tasks to orchestrate workflows usually makes the build depend on the producer's internal structure. For Java components, prefer project dependencies. For custom artifacts, prefer outgoing configurations/variants. For tasks within the same project, wire output providers directly.

### Project Dependencies vs. Task Dependencies

| Need | Mechanism to Consider |
|---|---|
| Application uses service library | Project dependency |
| Consumer receives schema artifact from contracts | Outgoing configuration and dependency |
| Task B receives file produced by task A in the same project | Output provider wired to input |
| A lifecycle task needs to run multiple verification tasks | dependsOn |
| Two tasks need ordering without data dependency | Appropriate ordering rule |

## 14. Task Inputs and Outputs Determine Up-to-Date Checking

Gradle can mark a task `UP-TO-DATE` when inputs have not changed and existing outputs remain valid.

Example:

~~~text
First run
schema + format version
        |
        v
 generateCatalog
        |
        v
 catalog.txt

Next run
same schema + same format
        |
        v
 output still valid
        |
        v
 UP-TO-DATE
~~~

If the schema changes, the task needs to re-execute. If the output is deleted, the task cannot rely solely on unchanged inputs to conclude up-to-date status.

### Output Providers Also Create Data Dependencies

When a consumer uses an output provider, Gradle understands the producer needs to run if the output does not exist or is no longer valid.

That is why wiring providers is better than manually concatenating paths. A provider carries both the file value and task dependency metadata.

### Without Declared Outputs, Tasks May Always Run

Tasks without outputs normally cannot be marked up-to-date in the usual way. This makes sense for tasks with side effects or those merely checking a condition without creating a report. However, if a task actually creates files, outputs must be declared for Gradle to manage them.

## 15. Build Cache Requires Deterministic Tasks from Inputs

If a task is designed to be cacheable, Gradle can store outputs by cache key. The cache key is based on the implementation and declared inputs along with appropriate normalization.

Example cacheable custom task:

~~~groovy
import org.gradle.api.tasks.CacheableTask

@CacheableTask
abstract class NormalizeCatalogTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getInputFile()

    @Input
    abstract Property<String> getLineEnding()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void normalize() {
        def source = inputFile.get().asFile.getText('UTF-8')
        def normalized = source.replace('\r\n', '\n')
        if (lineEnding.get() == 'CRLF') {
            normalized = normalized.replace('\n', '\r\n')
        }

        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.setText(normalized, 'UTF-8')
    }
}
~~~

The task has an input file, an input option, and an output file. Given the same implementation and inputs, Gradle can restore the output from the build cache.

Only mark `@CacheableTask` when the task can deterministically reproduce outputs from declared inputs. Do not cache tasks that publish, deploy, or send notifications just because the task has a secondary output file.

### Missing Inputs Are More Dangerous Than Cache Misses

If an input changes without being declared, Gradle may reuse an incorrect output. Prioritize correctness of the input/output contract before optimizing cache hits.

## 16. Incremental Execution Is a Separate Choice

A task can process only changed files instead of rerunning across all data.

For example, a task analyzing thousands of schema files can accept `InputChanges` and process only added, modified, or removed files. In that case the task still executes, but only does the necessary work.

~~~groovy
import org.gradle.work.InputChanges
import org.gradle.api.tasks.Incremental

@Incremental
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSchemaDirectory()

@TaskAction
void process(InputChanges changes) {
    changes.getFileChanges(schemaDirectory).each { change ->
        switch (change.changeType) {
            case ADDED:
            case MODIFIED:
                // Process changed file.
                break
            case REMOVED:
                // Remove derived output for removed file.
                break
        }
    }
}
~~~

The task must handle both deleted files and runs without suitable incremental history. If outputs are created per input file, there must be a rule to delete corresponding derived outputs.

Incremental execution differs from up-to-date checking and build caching:

- Up-to-date: the task does not need to run its action.
- From cache: outputs are restored.
- Incremental: the task action runs and processes the change set.
- Full execution: the task processes all inputs.

## 17. Do Not Turn Shell Command Order into a Build Model

An external pipeline might run:

~~~shell
./gradlew generateCatalog
./gradlew verifyCatalog
./gradlew packageCatalog
~~~

This sequence works in a shell, but if someone invokes directly:

~~~shell
./gradlew packageCatalog
~~~

then the producer might not run if the dependency relationship has not been declared.

It is better to model dependencies inside Gradle. Then a single command can request the final target:

~~~shell
./gradlew packageCatalog
~~~

Gradle automatically adds the required producer tasks.

### When Does a Shell Pipeline Still Need Multiple Commands?

CI might need multiple commands when there are boundaries between separate Gradle builds, different runners, or steps requiring separate approvals/credentials.

Example:

~~~text
Producer Gradle build
        |
        v
Publish to staging
        |
        v
CI artifact handoff
        |
        v
Independent consumer Gradle build
~~~

These are two independent builds. The producer's task graph does not pull tasks from the consumer build into the same graph. CI must describe the relationship between the two jobs and pass the required artifacts/repositories.

## 18. How to Observe the Task Graph and Dependencies

There are several useful commands when designing or diagnosing a build.

List tasks:

~~~shell
./gradlew tasks --all
~~~

View task information:

~~~shell
./gradlew help --task packageCatalog
~~~

Inspect the planned graph without executing task actions:

~~~shell
./gradlew packageCatalog --dry-run
~~~

Run with detailed logging:

~~~shell
./gradlew packageCatalog --info
~~~

In multi-project builds, use full task paths:

~~~shell
./gradlew :application:jar
~~~

Task paths help identify which project a task belongs to and narrow the build scope under investigation.

### Reading Task Outcomes

| Outcome | Meaning |
|---|---|
| SUCCESS | Task executed successfully |
| UP-TO-DATE | Existing outputs remain valid |
| FROM-CACHE | Outputs were restored from the build cache |
| NO-SOURCE | No matching sources to process |
| SKIPPED | Task was skipped due to a condition |
| FAILED | Task failed |

A task with no execution line is not necessarily broken. Read the outcome and skip reason.

### --dry-run Has Limitations

`--dry-run` helps observe the task graph and planned execution order. It does not run task actions, does not prove inputs exist, and does not verify that subprocesses can execute successfully.

Use it to verify graph relationships; then run the actual tasks to verify data and behavior.

## 19. Anti-Patterns When Designing Build Steps

| Anti-pattern | Consequence | Resolution |
|---|---|---|
| Consumer manually constructs output path | Unknown which producer creates the file | Wire output provider to input |
| Using only mustRunAfter for data dependencies | Producer might not be selected into the graph | Use appropriate provider or dependsOn |
| Task reads files without declaring inputs | Up-to-date/cache may be wrong | Declare input properties |
| Task creates files without declaring outputs | Hard for Gradle to manage outputs | Use @OutputFile/@OutputDirectory |
| Two tasks write to the same file | Race conditions and non-deterministic outputs | Single producer per output |
| Using afterEvaluate to wire tasks | Depends on configuration order, reduces laziness | Use TaskProvider and provider wiring |
| Calling get() prematurely | Realizes tasks or computes properties early | Pass provider, extract value in action |
| One monolithic task doing everything | Hard to run individually, cache, and investigate | Split tasks by responsibility |
| Running producer task manually in CI | Consumer does not declare its own dependencies | Put dependencies into the build model |
| Reading another project's tasks to grab files | Coupling between projects | Project dependency or outgoing variant |
| Task with side effects marked cacheable | Cache hits skip executing side effects | Keep task non-cacheable or separate side effects |
| Writing generated files into source tree | Pollutes sources and hard to reproduce | Write into build/generated |

## 20. Build Design Workflow from Requirements to Task Graph

When receiving a new build requirement, start from the data and desired results, and only then choose tasks.

### Step 1 — Identify Deliverables

Examples:

- Library JAR.
- ZIP distribution.
- Generated sources.
- Schema catalog.
- Test reports.
- Deployment bundle.

Each deliverable needs a clear producer and output location.

### Step 2 — Identify Inputs

List sources, resources, configs, toolchains, dependencies, versions, and properties affecting the output.

Do not rely on files pre-existing in the workspace if those files must be created by another task.

### Step 3 — Split Work into Tasks

Each task should have an easily describable responsibility:

- Generate.
- Validate.
- Compile.
- Test.
- Package.
- Publish.

Do not split just to increase the task count; split when there is a meaningful data boundary or responsibility.

### Step 4 — Declare Inputs/Outputs

Use managed properties and annotations. Ensure all data affecting the result is declared.

### Step 5 — Wire Dependencies

- Tasks in the same project: pass output providers to inputs.
- Tasks needing completion first without passing data: `dependsOn`.
- Project using another Java component: project dependency.
- Custom artifacts between projects: outgoing configuration/variant.
- Two separate builds: CI handoff or repository.

### Step 6 — Organize Lifecycle

Attach verification to `check`, packaging to `assemble`, or the appropriate lifecycle task. Keep specialized tasks runnable independently.

### Step 7 — Inspect the Graph

Use `--dry-run` and task paths to confirm producers are included when invoking consumers directly.

### Step 8 — Run from a Clean State

Delete outputs following the clean workflow and invoke the final target. The build must regenerate all needed outputs.

### Step 9 — Test Input Changes

Modify an input and confirm relevant tasks re-run. Tasks not depending on the changed data should remain up-to-date.

### Step 10 — Verify Cache and CI

Once the task model is sound, examine build cache, parallel execution, and CI handoff. Do not use caching to mask a missing dependency graph.

## 21. Example: Designing a Java Application Pipeline

Suppose an application has the steps:

1. Validate schemas.
2. Generate Java sources from schemas.
3. Compile sources.
4. Run unit tests.
5. Package JAR.
6. Verify archive.
7. Create distribution.

This can be represented as:

~~~text
Schema files
     |
     v
validateSchema
     |
     v
generateSources
     |
     v
compileJava <----- Java source files
     |
     v
classes <--------- resources
     |
     +-------------------+
     |                   |
     v                   v
    test                jar
     |                   |
     v                   v
 test reports        application.jar
                         |
                         v
                    verifyArchive
                         |
                         v
                    distZip
~~~

Some tasks are created by the Java plugin. Custom tasks only need to add steps that plugins do not provide.

Example of wiring generated sources into a source set:

~~~groovy
def generateSources = tasks.register(
    'generateSources',
    GenerateSourcesTask
) {
    schemaDirectory.set(
        layout.projectDirectory.dir('src/main/schema')
    )
    outputDirectory.set(
        layout.buildDirectory.dir('generated/sources/main')
    )
}

sourceSets {
    main {
        java.srcDir(
            generateSources.flatMap { it.outputDirectory }
        )
    }
}
~~~

The output directory provider tells Gradle that the source directory is created by the generator task. The compile task can thus be wired to the producer.

If the generator needs a validation task to run first, you can wire validation inputs/outputs or declare an appropriate `dependsOn`. Do not set only `mustRunAfter` if validation is a mandatory condition.

### Attaching Check Steps to Lifecycle

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('validateSchema')
    dependsOn tasks.named('verifyArchive')
}
~~~

In practice, `verifyArchive` can depend on the JAR output provider so Gradle knows the archive must be created before verification.

### Creating a Distribution from Artifacts

~~~groovy
tasks.register('distZip', Zip) {
    archiveBaseName.set('orders-service')
    from(tasks.named('jar'))
    from('config') {
        into 'config'
    }
    destinationDirectory.set(
        layout.buildDirectory.dir('distributions')
    )
}
~~~

For a `Zip` task, using the `jar` task output as input helps Gradle wire the appropriate dependency. Manifests, scripts, and runtime dependencies can be additionally configured according to the distribution's needs.

## 22. Relationship Between Build Logic and CI Pipelines

The Gradle task graph describes work inside a single Gradle build. A CI pipeline describes broader relationships across checkouts, jobs, runners, approvals, and artifact handoffs.

~~~text
CI workflow
    |
    v
Build job
    |
    +--> Gradle task graph
    |       generate
    |          |
    |       compile
    |          |
    |        test
    |          |
    |       package
    |
    v
Upload artifact
    |
    v
Independent verification job
    |
    v
Release/deploy job
~~~

Do not use CI job ordering to compensate for a missing task dependency within the same build. Conversely, Gradle task dependencies do not automatically transfer files to another runner. Each layer must describe relationships within its own scope.

### When to Split into Multiple CI Jobs?

Jobs can be split when:

- Jobs run on different runners or images.
- Separate approvals or access permissions exist.
- Matrices across OS/JDK/architecture are needed.
- The consumer is an independent build.
- Artifacts need to be uploaded/downloaded.
- Build, verification, and deployment responsibilities need separation.

If tasks are merely within the same Gradle build without environment/permission boundaries, they can usually stay in the same task graph.

## 23. Determinism and Reproducibility

A well-modeled task should produce deterministic outputs from declared inputs.

If the same inputs yield changing outputs due to timestamps, random values, filesystem order, or undeclared environment variables, the task is hard to keep up-to-date and hard to cache correctly.

Factors to control:

- Sort file lists if order affects output.
- Declare encoding.
- Declare toolchains and tool versions.
- Do not implicitly read the current working directory.
- Do not embed absolute workspace paths unnecessarily.
- Do not use the current timestamp unless it is an intentional input.
- Do not depend on unmodeled network responses.
- Use task-specific output directories.

### Do Not Use Stale Outputs as Hidden Inputs

If a task reads a file in the build directory created by a previous build without declaring the producer, results can depend on workspace history.

Ensure that file is produced by a task with an output property and the consumer receives the provider. When running a clean build, the graph must still generate all required data.

## 24. Testing the Task Graph Across Scenarios

A good build should be verified under different invocation patterns.

| Scenario | What to Confirm |
|---|---|
| Invoke final task directly | Producers are added to the graph |
| Run build from a clean state | Outputs are created in the right order |
| Run a second time with unchanged inputs | Tasks can be up-to-date or from-cache |
| Change one input | Related tasks re-run |
| Delete one output | Producer re-runs or output is restored from cache |
| Enable parallel execution | No race conditions on outputs |
| Run task in a consumer project | Project/artifact dependencies resolve |
| Run in a clean CI runner | No dependency on local files from developer machines |

Command to inspect the graph:

~~~shell
./gradlew packageCatalog --dry-run
~~~

Actual execution command:

~~~shell
./gradlew clean packageCatalog --info
~~~

Subsequent run:

~~~shell
./gradlew packageCatalog --info
~~~

If the task model and outputs are valid, the subsequent run should show tasks as up-to-date. Specific results depend on task inputs/outputs and cache configuration.

## 25. Common Misconceptions

| Easily Confused | Correct Understanding |
|---|---|
| Writing a task earlier in the build script means it runs first | Execution order is determined by the task graph |
| dependsOn automatically passes outputs | It adds the task to the graph; the consumer still needs inputs/providers to receive data |
| mustRunAfter ensures the producer runs | It only orders execution if both tasks are selected |
| A path provider automatically knows the task creating the file | Only providers tied to task outputs or `builtBy` file collections describe the producer |
| Every task needs explicit dependsOn | Output provider wiring can infer dependencies |
| A task without outputs still goes up-to-date normally | Tasks without outputs usually re-execute, barring other skip mechanisms |
| Task outputs can be shared arbitrarily | Each output needs a clear producer and ownership |
| CI running the producer first is enough | Invoking the consumer task directly still requires dependencies in Gradle |
| Project dependencies and task dependencies are the same | One links components between projects; one links work within the graph |
| afterEvaluate is always needed for cross-project tasks | Providers and plugin models usually allow lazy wiring |
| --dry-run proves the build succeeds | It only observes the graph, without running actions |
| A cache hit proves inputs are fully declared | Missing inputs can cause false cache hits |
| One big task is simpler than many small tasks | Splitting tasks by responsibility clarifies graphs, caching, and diagnostics |

## 26. Mechanism Selection Table by Need

| Need | Appropriate Mechanism |
|---|---|
| Task B needs a file produced by task A | Output Provider wired to input |
| Task B needs task A to finish without receiving files | dependsOn |
| Tasks A and B need ordering if both are selected | mustRunAfter or shouldRunAfter |
| Run cleanup/reporting after a task | finalizedBy |
| File collection produced by a specific task | builtBy |
| Java project uses another project's library | project dependency |
| Another project uses a custom artifact | Consumable configuration/variant |
| Multiple tasks grouped into a standard target | Lifecycle task and dependsOn |
| CI job needs files from another runner | CI artifact upload/download |
| Task needs to skip when inputs are unchanged | Accurate input/output declarations |
| Task needs to process only changed files | InputChanges and @Incremental |
| Task outputs reusable across builds | @CacheableTask and build cache |

## 27. Design Checklist for Every Task

Before introducing a task into the build, verify:

- [ ] Task name expresses a specific action.
- [ ] Task has one clear responsibility.
- [ ] Every input affecting output is declared.
- [ ] Output files/directories are declared and owned by the task.
- [ ] Outputs are placed in an appropriate location inside the build directory.
- [ ] Consumers receive outputs via providers or file collections with producer metadata.
- [ ] Ordering dependencies are expressed using the appropriate mechanism.
- [ ] Task does not depend on stale files or hidden machine state.
- [ ] Task can be run directly and still have all required dependencies.
- [ ] No two tasks write to the same output.
- [ ] Cacheability is enabled only when outputs are deterministic from inputs.
- [ ] Task action does not perform unnecessary configuration or data resolution work.
- [ ] The task graph can be observed using task paths and `--dry-run`.

This checklist is a design aid, not a reason to mechanically add annotations or dependencies. Every property and relationship should reflect the task's actual behavior.

## 28. Principles for Designing Maintainable Builds

An understandable build starts with a clear contract for every step. Producers expose outputs; consumers declare inputs; Gradle connects both sides and constructs the graph. Task dependencies are used when another piece of work must execute, while ordering rules are used solely for ordering.

When these relationships are modeled properly, users can invoke the final task directly, run from a clean state, enable parallel execution, and move the build to CI without remembering a sequence of manual commands. Gradle also has enough information to accurately perform up-to-date checking, build caching, and configuration avoidance.

Design every task around the data it consumes and produces. A sound task graph not only keeps the build running in the right order; it also makes outputs traceable, reusable, and verifiable across the entire build process.
