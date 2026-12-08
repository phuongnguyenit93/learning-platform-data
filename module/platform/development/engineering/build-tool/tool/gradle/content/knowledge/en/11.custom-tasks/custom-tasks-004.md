# Declaring Outputs with @OutputFile, @OutputFiles, and @OutputDirectory

**Topic:** Gradle Build Tool  
**Knowledge group:** Custom Tasks

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a custom task must declare its **outputs** rather than simply writing files inside `@TaskAction`.
2. Accurately distinguish **@OutputFile** for a single file, **@OutputFiles** for a collection of files, and **@OutputDirectory** for an output directory.
3. Choose the right **RegularFileProperty**, **ConfigurableFileCollection**, and **DirectoryProperty**, and know where to place annotations on task type getters.
4. Understand how Gradle uses **inputs + outputs** to decide UP-TO-DATE status, validate outputs, detect overlaps, and link task dependencies.
5. Write and run Groovy DSL custom tasks in a Java 17 project: generating one file, multiple pre-declared files, a directory tree, and a consumer task.
6. Troubleshoot common errors: writing to wrong locations, overlapping outputs, missing input declarations, using FileTree for @OutputFiles, assuming @Output... automatically enables the build cache, or reading outputs before the producer runs.

**Key takeaway:** Annotations describe the task's **output contract**. Gradle knows *which task owns which output*, but only if you declare it properly. Task code must still actually create the content; annotations do not generate data automatically.

## 1. What are task outputs?

A custom task typically transforms input data into one or more results on disk:

~~~text
              Inputs                          Outputs
   Property<String> title       +-----> build/generated/one/report.txt
   InputFile template ----------|-----> build/generated/many/a.txt
   Tool settings ---------------|-----> build/generated/many/b.txt
                                +-----> build/generated/site/
                                            index.txt
                                            assets/info.txt
~~~

For example, a report-generating task has input `title`. If `title` has not changed and the report file remains intact, Gradle can **skip** rerunning the task. If `title` changes or the output file is deleted/modified, Gradle has reason to re-execute.

Therefore, a well-designed task must describe both sides:

- **Inputs:** values/files that actually determine the output. For example, @Input for a title or @InputFile for a template.
- **Outputs:** files/directories the task actually creates and manages. For example, @OutputFile for a single report.

Without declaring outputs, Gradle lacks the metadata to perform standard UP-TO-DATE checking for the task. Declaring incorrect or incomplete outputs can cause the task to rerun unnecessarily, or worse, be skipped when content ought to change.

### 1.1. Primary annotation types

| Annotation | Meaning | Modern property type to use | When to choose? |
|---|---|---|---|
| **@OutputFile** | A single result file | RegularFileProperty | Generating one report, manifest, JSON, text, ZIP file... |
| **@OutputFiles** | One or more individual output files | ConfigurableFileCollection | List of files determinable before task execution |
| **@OutputDirectory** | One directory, including files/subdirectories managed by the task | DirectoryProperty | Generating a file tree, website, set of transformed classes/resources |
| **@OutputDirectories** | Multiple output directories | ConfigurableFileCollection | Less common, when a task truly owns multiple distinct directories |

**Do not confuse @OutputFiles with @OutputDirectory:** Three files can be described as a file collection if the list is known. Conversely, if a task generates a dynamic number/names of files inside a directory tree and cannot declare each path before running, @OutputDirectory usually expresses the contract better.

### 1.2. Why use the Property API instead of plain File?

Gradle accepts several output file declaration types, but in modern build logic managed properties should be preferred:

~~~groovy
@OutputFile
abstract RegularFileProperty getReportFile()

@OutputFiles
abstract ConfigurableFileCollection getResultFiles()

@OutputDirectory
abstract DirectoryProperty getDestinationDirectory()
~~~

- **RegularFileProperty** holds a reference to a single file and connects with Provider/TaskProvider.
- **ConfigurableFileCollection** holds a set of files, supporting `from(...)` to add sources and querying `files` during execution.
- **DirectoryProperty** describes a directory; layout APIs can specify subdirectories/child files without hardcoding absolute paths.
- **abstract getter** lets Gradle provide the proper property implementation instead of the task calling `new` manually.

Annotations should be placed on **property getters** in Java/Groovy task classes (and the corresponding property per language syntax). Attaching annotations only to a setter or a Java field may cause Gradle not to recognize them as expected.

## 2. @OutputFile: one explicit result file

### 2.1. Structure

~~~groovy
abstract class CreateSummary extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputFile
    abstract RegularFileProperty getSummaryFile()

    @TaskAction
    void createSummary() {
        File output = summaryFile.get().asFile
        output.parentFile.mkdirs()
        output.setText('title=' + title.get() + '\n', 'UTF-8')
    }
}
~~~

This is a **task type definition**, not a standalone runnable build script. The task type must be placed in `build.gradle` or a plugin and registered with values for `title` and `summaryFile`.

Explanation:

- `@Input` tells Gradle that **title** affects the result content.
- `@OutputFile` states that **summaryFile is a single file**, not a directory.
- `summaryFile.get().asFile` converts the Provider-supplied path into a `java.io.File` only when the action executes.
- `TaskAction` actually writes the content. Having only annotations without writing the file does not make Gradle create report contents for you.
- `output.parentFile.mkdirs()` ensures the parent directory exists. Gradle also creates parent directories for `@OutputFile` in suitable cases, though explicit checking in code remains clear and avoids assuming the directory already exists.

Register with `layout.buildDirectory` instead of fixed paths:

~~~groovy
tasks.register('createSummary', CreateSummary) {
    title.convention('Java 17')
    summaryFile.set(
        layout.buildDirectory.file('generated/summary/report.txt')
    )
}
~~~

The expected result file is **build/generated/summary/report.txt**. With the default title, content is:

~~~text
title=Java 17
~~~

The actual file ends with one newline character. If you pass `-Ptitle=...` without wiring the task title to a project property, content **does not change automatically**, because in this snippet `title` only has a literal convention.

### 2.2. Using Provider to wire configuration

Replace the title configuration with a Gradle source:

~~~groovy
tasks.register('createSummary', CreateSummary) {
    title.convention(
        providers.gradleProperty('reportTitle').orElse('Java 17')
    )
    summaryFile.set(
        layout.buildDirectory.file('generated/summary/report.txt')
    )
}
~~~

Now running `-PreportTitle=Kotlin` changes the `title` input and allows the task to re-execute. That happens because **the input was declared**, not because `@OutputFile` automatically reads `-P`.

**Do not call `title.get()` when registering the task** just to configure file paths or Strings if you can keep a Provider. Retrieving values inside `@TaskAction` or wiring Providers into other properties lets Gradle observe lazy relationships.

## 3. @OutputFiles: multiple output files with a known list

### 3.1. When needed

Suppose a task always generates two reports:

~~~text
build/generated/many/alpha.txt
build/generated/many/beta.txt
~~~

Both files are managed by the same task and are output results. For this list, using `@OutputFiles` on `ConfigurableFileCollection` makes sense:

~~~groovy
abstract class CreatePair extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputFiles
    abstract ConfigurableFileCollection getResultFiles()

    @TaskAction
    void generateFiles() {
        resultFiles.files.sort { a, b -> a.name <=> b.name }.each { File f ->
            f.parentFile.mkdirs()
            f.setText(f.name + '=' + title.get() + '\n', 'UTF-8')
        }
    }
}
~~~

This is an illustrative task type. Output configuration should happen prior to execution:

~~~groovy
tasks.register('createPair', CreatePair) {
    title.convention('Java 17')
    resultFiles.from(
        layout.buildDirectory.file('generated/many/alpha.txt'),
        layout.buildDirectory.file('generated/many/beta.txt')
    )
}
~~~

- **resultFiles** is a collection containing file paths recognized by Gradle.
- `from(...)` **adds** files to the collection.
- The task action iterates over the files and actually writes their contents.
- Changing the path list or output contents can cause Gradle to mark the task not UP-TO-DATE.
- In the sample code, sorting by name only ensures deterministic write order, not a requirement of `@OutputFiles`.

With `title=Java 17`, the two files contain:

**alpha.txt**

~~~text
alpha.txt=Java 17
~~~

**beta.txt**

~~~text
beta.txt=Java 17
~~~

Only use `@OutputFiles` when **the expected set of files can be described before running the action**, possibly using Providers. If the task only learns filenames after calling an API during execution or the number of output files varies with runtime content, do not silently create extra files outside the declared list.

### 3.2. Collection vs directory

`@OutputFiles` does not mean "every file in an arbitrary directory". It is a set of output paths. If you only declare `alpha.txt` yet the action also produces `beta.txt`, Gradle lacks a complete output contract.

Using a `FileTree` as `@OutputFiles` is not a safe trick to "automatically collect all outputs": **task output caching is disabled if the output set contains a file tree** according to `@OutputFiles` documentation. For a result tree genuinely owned by a task, consider `@OutputDirectory` with a dedicated directory.

Besides `ConfigurableFileCollection`, `@OutputFiles` can be applied to collection/map types supported by the Gradle API. For maps, keys must be **non-empty strings** and every value must resolve to a file. This lesson uses a managed file collection for clear, easy-to-follow examples.

## 4. @OutputDirectory: an output directory tree

### 4.1. Typical case

A task generates a documentation site with several child files:

~~~text
build/generated/site/
├── index.txt
└── details/
    └── notes.txt
~~~

Outputs belong to **a single root directory**. There is no need to declare two separate `@OutputFile` properties if the task truly owns and manages this entire tree.

~~~groovy
abstract class CreateSite extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputDirectory
    abstract DirectoryProperty getSiteDir()

    @TaskAction
    void createSite() {
        File root = siteDir.get().asFile
        root.mkdirs()

        File index = new File(root, 'index.txt')
        index.setText('index=' + title.get() + '\n', 'UTF-8')

        File notes = new File(root, 'details/notes.txt')
        notes.parentFile.mkdirs()
        notes.setText('details=' + title.get() + '\n', 'UTF-8')
    }
}
~~~

Registration:

~~~groovy
tasks.register('createSite', CreateSite) {
    title.convention('Java 17')
    siteDir.set(
        layout.buildDirectory.dir('generated/site')
    )
}
~~~

**Key difference:** `@OutputDirectory` describes a **directory**. Gradle can track the contents of files created by the task inside it and use them for UP-TO-DATE checks. Outputs can span multiple child files and nested directories without listing every name.

**However, a directory is not an arbitrary shared bucket:** Do not let other tasks write freely into the same output directory. When two tasks share ownership of a directory or output paths overlap, Gradle struggles to separate which task produced which file; the build cache may be disabled due to overlapping outputs, and parallel builds or stale output cleanup may become unsafe.

### 4.2. Choose a separate directory per task

Recommended:

~~~text
build/generated/createSite/
build/generated/createApiDocs/
build/generated/createClient/
~~~

Avoid letting multiple tasks mark **build/generated/** itself as their output directory and then write into subdirectories managed alongside others, for example:

~~~text
Task A @OutputDirectory -> build/generated/
Task B @OutputDirectory -> build/generated/
~~~

Even if task A writes `a.txt` and task B writes `b.txt`, Gradle cannot determine a single clear owner of the directory and may disable caching for the tasks due to output overlap. Separate output roots or declare genuinely disjoint `@OutputFile`s.

### 4.3. A counter-intuitive detail about manually added files in a directory

For an output directory, Gradle compares fingerprints of known outputs from the previous run. Some files **newly added manually by a user** inside the directory after the task ran may be ignored by Gradle when deciding whether the task is UP-TO-DATE, because those files were not outputs produced by the task previously. Do not rely on dropping an extra file into the directory as proof that Gradle must rerun.

If a task needs to guarantee the directory contains only valid files, design **controlled stale-file cleanup rules**, or generate a dedicated task-owned output directory; never delete another task's data.

## 5. Comparing the three annotations in one table

| Question | @OutputFile | @OutputFiles | @OutputDirectory |
|---|---|---|---|
| What is the output described as? | Exactly one file | A collection of files | One directory root and results inside |
| Typical managed property | RegularFileProperty | ConfigurableFileCollection | DirectoryProperty |
| Example | report.txt | first.txt, second.txt | docs/index.txt and docs/assets/... |
| Must filenames be known at configuration? | File path supplied by Property/Provider | Expected files determinable when Gradle evaluates outputs | No need to list each child file |
| What does Gradle track? | File path and content | Set of file paths and contents | Directory path and fingerprints of output files inside |
| Actual creation | Task action writes the file | Task action writes each file | Task action writes inside the directory |
| Is caching auto-enabled? | No | No | No |
| When to avoid? | Task actually generates an entire tree | File list only appears after action runs, or careless FileTree usage | Multiple tasks sharing one directory |
| Output overlaps another task? | Should not | Should not | Should not |

**API choice conclusion:** Describe **the exact unit of result ownership**: one file → `@OutputFile`; a predetermined list of files → `@OutputFiles`; a task-owned output tree → `@OutputDirectory`.

## 6. Complete hands-on lab — three output types in one Gradle project

This section is a **Gradle Groovy DSL + Java 17** project that runs standalone once a compatible Wrapper/JDK is prepared. Custom tasks are written in Groovy inside `build.gradle`; a small Java 17 class accompanies it to demonstrate a Java project build, though **Gradle annotations must go on task types**, not on application Java classes.

### 6.1. Project structure

~~~text
gradle-outputs-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/main/java/demo/Main.java
~~~

If a new project lacks a Wrapper, initially you only need `settings.gradle`, `build.gradle`, and `Main.java`; use a compatible installed Gradle to run **gradle wrapper** once and then use the generated Wrapper scripts. The environment needs a compatible JDK to run Gradle and a Java 17 toolchain installed or provisioned per current configuration.

**settings.gradle:**

~~~groovy
rootProject.name = 'gradle-outputs-lab'
~~~

**build.gradle — complete example:**

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.OutputFiles
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

// A single result file.
abstract class WriteOne extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void writeReport() {
        File output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.setText('title=' + title.get() + '\n', 'UTF-8')
        logger.quiet('one=' + output.name)
    }
}

// A predetermined list of result files.
abstract class WriteMany extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputFiles
    abstract ConfigurableFileCollection getReportFiles()

    @TaskAction
    void writeReports() {
        reportFiles.files.sort { a, b -> a.name <=> b.name }.each { File output ->
            output.parentFile.mkdirs()
            output.setText(
                output.name + '=' + title.get() + '\n', 'UTF-8'
            )
        }
        logger.quiet('many=' + reportFiles.files.size())
    }
}

// A result directory tree.
abstract class WriteFolder extends DefaultTask {
    @Input
    abstract Property<String> getTitle()

    @OutputDirectory
    abstract DirectoryProperty getReportDir()

    @TaskAction
    void writeFolder() {
        File root = reportDir.get().asFile
        root.mkdirs()

        new File(root, 'index.txt')
            .setText('index=' + title.get() + '\n', 'UTF-8')

        File notes = new File(root, 'details/notes.txt')
        notes.parentFile.mkdirs()
        notes.setText('details=' + title.get() + '\n', 'UTF-8')

        logger.quiet('directory=' + root.name)
    }
}

// Consumer: receives file from producer and has its input tracked by Gradle.
abstract class InspectOne extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void inspect() {
        logger.quiet('read=' + inputFile.get().asFile.getText('UTF-8').trim())
    }
}

// Shared source for input; can be overridden via -PreportTitle=...
def reportTitle = providers.gradleProperty('reportTitle')
    .orElse('Java 17')

def singleTask = tasks.register('writeOne', WriteOne) {
    title.set(reportTitle)
    reportFile.set(
        layout.buildDirectory.file('generated/one/report.txt')
    )
}

tasks.register('writeMany', WriteMany) {
    title.set(reportTitle)
    reportFiles.from(
        layout.buildDirectory.file('generated/many/alpha.txt'),
        layout.buildDirectory.file('generated/many/beta.txt')
    )
}

tasks.register('writeFolder', WriteFolder) {
    title.set(reportTitle)
    reportDir.set(
        layout.buildDirectory.dir('generated/folder')
    )
}

// flatMap wires the exact output and carries producer dependency metadata.
tasks.register('inspectOne', InspectOne) {
    inputFile.set(singleTask.flatMap { task -> task.reportFile })
}

// Aggregation task depending only on the three report-generating tasks.
tasks.register('allReports') {
    group = 'verification'
    description = 'Generate three types of outputs'
    dependsOn 'writeOne', 'writeMany', 'writeFolder'
}
~~~

**src/main/java/demo/Main.java:**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Java 17");
    }
}
~~~

**Checklist before running:**

- Imports include all annotations and managed properties.
- Each task type has one or more annotated output properties.
- Outputs have **non-overlapping paths**:
  - `build/generated/one/report.txt`;
  - `build/generated/many/alpha.txt` and `beta.txt`;
  - `build/generated/folder/` and its child files.
- All three file-generating tasks use the `title` input so changing `-PreportTitle` changes input data.
- Task `inspectOne` has **@InputFile** and is wired to `writeOne`'s **@OutputFile** via `TaskProvider.flatMap`.
- The Java project needs neither Maven Central nor external libraries to compile `Main`; it uses the built-in `application` plugin.

### 6.2. First run

Linux/macOS:

~~~bash
./gradlew -q allReports
./gradlew -q inspectOne
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q allReports
.\gradlew.bat -q inspectOne
.\gradlew.bat -q run
~~~

The `allReports` sub-tasks can execute in different orders since there is no ordering constraint among `writeOne`, `writeMany`, and `writeFolder`. **Three lines emitted by task actions** when running `allReports` are:

~~~text
one=report.txt
many=2
directory=folder
~~~

The order of these three lines can vary; do not write tests relying on that order.

When invoking `inspectOne`, the output file was already created by `writeOne` and the consumer prints:

~~~text
read=title=Java 17
~~~

In the example, `inspectOne` **does not** need a separate `dependsOn('writeOne')`: dependency metadata travels along `singleTask.flatMap { task -> task.reportFile }` and the `inputFile.set(...)` connection. Even if `inspectOne` is called from scratch when `report.txt` does not exist yet, Gradle will schedule the producer before the consumer.

Running `run`, the Java program prints:

~~~text
Hello from Java 17
~~~

This is stdout from Java main, not the result of Gradle output checking. Lines emitted by `logger.quiet` display when the corresponding task executes; Gradle may print additional errors/toolchain warnings depending on the environment.

### 6.3. Checking files on disk

After `allReports` runs, expected result:

~~~text
build/
└── generated/
    ├── one/
    │   └── report.txt
    ├── many/
    │   ├── alpha.txt
    │   └── beta.txt
    └── folder/
        ├── index.txt
        └── details/
            └── notes.txt
~~~

Contents:

| File | Content line (trailing newline omitted) |
|---|---|
| generated/one/report.txt | title=Java 17 |
| generated/many/alpha.txt | alpha.txt=Java 17 |
| generated/many/beta.txt | beta.txt=Java 17 |
| generated/folder/index.txt | index=Java 17 |
| generated/folder/details/notes.txt | details=Java 17 |

In code, every file is written in UTF-8 and ends with one trailing newline character. You can open the files with an editor or OS commands to verify.

### 6.4. Second run and observing UP-TO-DATE

~~~bash
./gradlew allReports --console=plain
~~~

If inputs, task code, Gradle version, output files, and influencing environment have not changed, the report-generating tasks typically report:

~~~text
> Task :writeOne UP-TO-DATE
> Task :writeMany UP-TO-DATE
> Task :writeFolder UP-TO-DATE
~~~

**Do not assume fixed ordering or exact count of log lines.** `allReports` is an aggregation task with no output-generating action; its status/logs may differ from the three file-creating tasks.

Why did Gradle skip them? Because input and output fingerprints from the previous run match the current state. **Declaring `@Output...` without declaring the `title` input** would prevent Gradle from knowing `title` changed and affects outputs.

### 6.5. Modifying input and rerunning

~~~bash
./gradlew -q allReports -PreportTitle=Gradle
./gradlew -q inspectOne -PreportTitle=Gradle
~~~

The three output-producing tasks execute again (barring special interference from environment/other caches) because `title` changed from `Java 17` to `Gradle`. Resulting files contain the respective lines:

~~~text
title=Gradle
alpha.txt=Gradle
beta.txt=Gradle
index=Gradle
details=Gradle
~~~

`inspectOne` prints:

~~~text
read=title=Gradle
~~~

The mechanism is **the `@Input` input**, not `-P` being magically understood by `@OutputFile`. The build script wired the `reportTitle` Provider to the `title` property via `title.set(reportTitle)`.

### 6.6. Deleting an output to verify

Example on Linux/macOS (only delete files inside the lab directory):

~~~bash
rm build/generated/one/report.txt
./gradlew writeOne --console=plain
~~~

Windows PowerShell:

~~~powershell
Remove-Item .\build\generated\one\report.txt
.\gradlew.bat writeOne --console=plain
~~~

`writeOne` must recreate `report.txt` because its declared output no longer exists. When an output tracked by Gradle is deleted or modified, Gradle has reason to rerun the task.

**Do not randomly delete `build` directories of other projects** and do not wipe Gradle User Home caches to test this behavior. This exercise only manipulates files created in the lab project.

### 6.7. --rerun-tasks and --build-cache

To **intentionally rerun** actions even when tasks are `UP-TO-DATE`:

~~~bash
./gradlew writeOne --rerun-tasks
~~~

This command bypasses UP-TO-DATE optimization and restoring task outputs from the build cache for forced tasks. It does not fix broken output declarations and is unnecessary in normal builds.

When enabling the build cache:

~~~bash
./gradlew writeOne --build-cache
~~~

**Do not conclude a task automatically gets `FROM-CACHE` just from `@OutputFile`.** A custom task must normally be designed by its author to be **cacheable** (e.g., `@CacheableTask` on the task type), meet Gradle's requirements, have accurate inputs/outputs, and avoid output overlaps or environment-dependent state.

The three annotations in this lesson help describe outputs; they **do not** automatically make tasks eligible for task output caching in every configuration. For this lab, the key is verifying accurate UP-TO-DATE behavior; caching is an additional design step afterward.

## 7. How does Gradle decide UP-TO-DATE?

Conceptually:

1. Before running, Gradle identifies the task's declared inputs, owned output paths, and relevant execution metadata.
2. After a successful execution, Gradle can store fingerprints of inputs and outputs.
3. Next run, Gradle compares current fingerprints against the previous run.
4. If conditions match, the task is marked **UP-TO-DATE** and the action is skipped.
5. If relevant inputs or outputs change, the task may need to re-execute.
6. If a task output cache exists and the task is eligible, Gradle can retrieve outputs from cache (**FROM-CACHE**) instead of running the action.

A task having **properly declared outputs** is a foundational requirement for UP-TO-DATE in normal cases; however, skipping also depends on task implementation, Gradle, `upToDateWhen` logic, other annotations, and actual data.

### 7.1. Declaring all inputs is as important as declaring outputs

Incorrect example:

~~~groovy
abstract class WrongReport extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        // Reads an environment variable without declaring @Input.
        String value = System.getenv('BUILD_LABEL') ?: 'unknown'
        File f = outputFile.get().asFile
        f.parentFile.mkdirs()
        f.setText(value + '\n', 'UTF-8')
    }
}
~~~

This snippet illustrates an **anti-pattern**, not a complete build. The result depends on `BUILD_LABEL`, yet no corresponding `@Input` property is declared. Gradle may treat the task as UP-TO-DATE even if `BUILD_LABEL` changes, depending on input detection mechanisms; never rely on Gradle guessing every value you read.

Fix by creating a `Property<String>` with `@Input`, wiring it from an environment Provider, and having the action read the property:

~~~groovy
abstract class BetterReport extends DefaultTask {
    @Input
    abstract Property<String> getBuildLabel()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        File f = outputFile.get().asFile
        f.parentFile.mkdirs()
        f.setText(buildLabel.get() + '\n', 'UTF-8')
    }
}

tasks.register('betterReport', BetterReport) {
    buildLabel.set(
        providers.environmentVariable('BUILD_LABEL').orElse('unknown')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/better/label.txt')
    )
}
~~~

This is a **task type + registration snippet** you can add to a Gradle project supporting the proper imports at the top of the file. The environment source flows through a Provider, then through `@Input`, so Gradle knows which value affects the result. If strict reproducibility is desired, also verify how the environment is controlled in CI.

### 7.2. Unstable outputs make caching unreliable

Do not generate a file containing a random timestamp or new UUID on every run while claiming the output depends only on a title value:

~~~groovy
// Anti-pattern: output varies with the clock, yet time is not described as an input.
outputFile.get().asFile.text = new Date().toString()
~~~

If identical inputs yield time-varying outputs, a cached output from a prior run may not match current expectations. Task design should be **deterministic** if caching is desired; if a timestamp is a mandatory business requirement, pass it as a controlled input or do not cache the task depending on goals.

## 8. Outputs can infer task dependencies

A major benefit of managed output properties is the ability to **wire producer → consumer** via Providers rather than manually scattering `dependsOn` everywhere.

In the complete example:

~~~groovy
def singleTask = tasks.register('writeOne', WriteOne) {
    reportFile.set(
        layout.buildDirectory.file('generated/one/report.txt')
    )
    title.convention('Java 17')
}

tasks.register('inspectOne', InspectOne) {
    inputFile.set(singleTask.flatMap { task -> task.reportFile })
}
~~~

- `singleTask` is a **TaskProvider<WriteOne>**.
- `task.reportFile` is a **RegularFileProperty with `@OutputFile`** on the task's getter.
- `flatMap` creates a Provider to the output file without calling `singleTask.get()` immediately.
- `inputFile.set(...)` wires that file to the consumer's **@InputFile**.
- Gradle can infer the execution relationship between consumer and producer: it will not read the file before the producing task creates it.

Do not replace this wiring with eager code:

~~~groovy
// Avoid: retrieving File and using it right in configuration phase.
def f = singleTask.get().reportFile.get().asFile
~~~

The snippet above forces early realization/querying, and if you then wrap the file in another Provider lacking dependency metadata, Gradle may lose the task relationship you expected. **Having the right path does not mean task dependencies were properly declared.**

### 8.1. When an output directory is used by a consumer as input

For `@OutputDirectory`, a consumer can use `@InputDirectory` with `DirectoryProperty`:

~~~groovy
abstract class ReadSiteIndex extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSourceDir()

    @TaskAction
    void readIndex() {
        File f = new File(sourceDir.get().asFile, 'index.txt')
        logger.quiet(f.getText('UTF-8').trim())
    }
}

def siteTask = tasks.named('writeFolder', WriteFolder)

tasks.register('readSiteIndex', ReadSiteIndex) {
    sourceDir.set(siteTask.flatMap { task -> task.reportDir })
}
~~~

This is an **additional snippet** for the lab's `build.gradle`; it requires importing `InputDirectory` at the top of the file. Because `TaskProvider` is wired to the producer's output directory, Gradle can infer the dependency. The consumer actually reads `index.txt` inside the directory declared by the producer.

If the consumer only needs a specific file inside an output directory, you can design a `RegularFileProperty` provider pointing to the child file via `directory.file(...)`, while preserving dependency metadata and input annotations. For multiple files, use `@InputFiles` and a file collection wired from the producer task per Gradle-supported mechanisms, avoiding calling `get()` on Files during configuration.

## 9. @OutputFiles vs @OutputDirectory in dynamic scenarios

For example, a task generates 10 config files whose names depend on a list of modules. If the module list is already supplied via a Provider during configuration, you **can** compute a list of paths describable through `@OutputFiles`.

If the task must run a tool that only reveals which files it generated **after execution**, you cannot accurately declare the `@OutputFiles` list statically before the action. In cases where the task manages an entire dedicated output directory, `@OutputDirectory` usually fits better.

**However, choosing a directory does not replace declaring inputs:** If the module list affects outputs, you must still declare it with `@Input`, `@InputFiles`, or equivalent input models. Gradle needs to know **what conditions alter the result**, regardless of how many files are produced.

### 9.1. Can one task have both a file output and a directory output?

A task can produce a separate manifest file and another data directory, provided they **do not overlap** and are both managed by the task:

~~~groovy
abstract class CompositeOutput extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getManifestFile()

    @OutputDirectory
    abstract DirectoryProperty getAssetsDir()
}
~~~

This is a **skeleton** illustrating property types, not a standalone runnable task because it lacks `@TaskAction` and path configuration. When implementing, keep `manifestFile` at its own path, such as `build/generated/composite/manifest.json`, and `assetsDir` at `build/generated/composite/assets`; avoid declaring a directory containing files simultaneously owned by another task.

If one task declares both files and directories **overlapping one another**, Gradle and output-cleaning tools struggle to distinguish resources; prefer choosing clear units of ownership rather than annotating every level of the same tree.

## 10. @OutputFiles and file trees: consequences for the build cache

In Gradle, a **FileTree** is a set of files traversed by directory and pattern. `FileTree` is very useful when reading input files, yet using it directly as part of `@OutputFiles` has drawbacks:

- Which files exist may depend on the task execution itself, making the output set hard to know beforehand.
- `@OutputFiles` documentation states that **task output caching is disabled when the output set contains a file tree**.
- This approach can also blur ownership/tracking if patterns scan into areas written by another task.

Unrecommended pattern:

~~~groovy
// Anti-pattern: using fileTree to scan a directory as an "output list".
// Not a complete task snippet.
resultFiles.from(fileTree('build/generated/shared'))
~~~

Instead:

- If you have **two known file paths**: use `resultFiles.from(fileAProvider, fileBProvider)` with `@OutputFiles`.
- If one task owns **an entire directory with a varying file tree**: use `@OutputDirectory` on `DirectoryProperty`.
- If multiple tasks must write results: separate output directories, or declare disjoint output files ensuring ownership does not overlap.

Do not choose `@OutputFiles` merely hoping to "enable cache": both `@OutputFiles` and `@OutputDirectory` are output declarations; cacheability still depends on multiple other conditions.

## 11. Overlapping outputs and parallel builds

A common misconfiguration:

~~~text
Task A -> @OutputFile build/generated/a.txt
Task B -> @OutputDirectory build/generated/
Task C -> @OutputFile build/generated/a.txt
~~~

- A and C declare the exact same file, directly colliding.
- B claims ownership over the entire directory containing `a.txt`, colliding with A/C's outputs.
- Under parallel execution, multiple tasks may write/delete the same file; output caching and stale output cleanup become unsafe.

Better configuration:

~~~text
Task A -> build/generated/taskA/a.txt
Task B -> build/generated/taskB/
Task C -> build/generated/taskC/a.txt
~~~

Each task has its own output path. When one task **needs to use** another task's output, declare it via an input provider or appropriate dependency; never let the consumer also declare the producer's output as its own output.

### 11.1. Do not confuse shared parent paths with ownership

A project can share `buildDirectory` across many tasks while placing distinct outputs underneath it. The existence of a shared `build/generated` folder **is not a problem** if each task registers exact non-overlapping files/directories.

The problem occurs when you annotate **all of `build/generated`** as one task's `@OutputDirectory` while another task also writes part of its content inside; Gradle then cannot tell which output belongs to whom and may disable caching.

### 11.2. Why avoid writing outputs into src/main?

`src/main/java` or `src/main/resources` typically hold **developer-managed sources**. Putting task-generated files there can leave untracked files, dirty Git status, and make it hard to guarantee tasks cleanly remove their own outputs.

Prefer directories under `layout.buildDirectory`, for example:

~~~groovy
reportDir.set(layout.buildDirectory.dir('generated/codegen'))
~~~

If a task generates Java sources for `compileJava`, declare the task's output directory and **wire the task output into the Java source set** via Gradle's API so Gradle infers dependencies instead of manually modifying `src/main/java`.

## 12. Output annotations and runtime API: two ways to describe the same metadata

You do not have to create a custom task class for every small job. For ad-hoc tasks, Gradle provides runtime APIs **outputs.file**, **outputs.files**, **outputs.dir**:

~~~groovy
tasks.register('adHocReport') {
    def target = layout.buildDirectory.file('generated/adhoc/report.txt')
    def label = providers.gradleProperty('adHocLabel').orElse('simple')

    inputs.property('label', label)
    outputs.file(target)

    doLast {
        File f = target.get().asFile
        f.parentFile.mkdirs()
        f.setText(label.get() + '\n', 'UTF-8')
    }
}
~~~

Can be run with:

~~~bash
./gradlew -q adHocReport
~~~

Without `-PadHocLabel`, `build/generated/adhoc/report.txt` contains the line:

~~~text
simple
~~~

Corresponding pairs:

| In a custom task type | In an ad-hoc task |
|---|---|
| @Input Property<String> | inputs.property('name', provider) |
| @OutputFile RegularFileProperty | outputs.file(providerOrFile) |
| @OutputFiles ConfigurableFileCollection | outputs.files(fileCollectionOrProviders) |
| @OutputDirectory DirectoryProperty | outputs.dir(directoryProviderOrFile) |

**Prefer custom task types when tasks are complex or reused across places:** annotations provide clear contracts, input/output validation, and clean integration with managed Properties. For short scripts, runtime APIs remain useful provided you declare both inputs and outputs completely.

**Do not accidentally declare outputs twice:** If a custom task property already has `@OutputFile`, there is no need to also call `outputs.file(...)` for the same path just to "make sure Gradle sees it". The two mechanisms are two ways of registering the same metadata; use them consistently to avoid confusion.

## 13. Understanding how build cache, UP-TO-DATE, and incremental execution differ

Three concepts are often mixed up:

1. **UP-TO-DATE:** Gradle compares recorded inputs/outputs and finds the task does not need to rerun.
2. **FROM-CACHE:** Gradle reuses cached outputs of an eligible task when the cache key matches, potentially skipping the action.
3. **Incremental execution:** When a task **must run**, a task type may process only input files that actually changed via `InputChanges` if designed with appropriate incremental input annotations.

**`@OutputFile`/`@OutputFiles`/`@OutputDirectory` do not automatically turn a task into an incremental task in the `InputChanges` sense.** They declare tracked results. To implement incremental processing, you need relevant `@InputFiles`/`@InputDirectory`, `@Incremental` or `@SkipWhenEmpty` if appropriate, and a `@TaskAction` accepting `InputChanges` to handle deltas.

Tool selection examples:

| Goal | Primary mechanism |
|---|---|
| Do not rerun task when inputs/outputs are unchanged | Declare inputs + outputs accurately |
| Fetch output from cache instead of running action | Cacheable task + accurate input/output declarations + cache enabled and conditions met |
| Only process changed input files inside a running task | Incremental task implementation using `InputChanges` |
| Force task rerun for diagnostics | `--rerun-tasks` |
| Clean build outputs managed by `clean` task | `clean` (not wiping dependency cache) |

Do not pass `--rerun-tasks` on every CI run because it discards UP-TO-DATE and task output cache benefits. If a task misbehaves due to missing annotations, fixing the input/output model is the sustainable solution.

## 14. Common errors and fixes

### Error 1: Task has @OutputFile yet always reruns

**Check:** Does the task have an `@Input` that constantly changes? Does code write timestamps/random values every time? Is the output file deleted/modified by another task? Is the output path configured stably? Did task implementation or Gradle version change? Is `--rerun-tasks` or `outputs.upToDateWhen { false }` in the build?

**Fix:** Narrow inputs accurately, produce deterministic outputs, isolate ownership, and remove unnecessary forced-rerun logic. Proper annotations are only part of UP-TO-DATE requirements.

### Error 2: Task stays UP-TO-DATE despite business inputs changing

**Cause:** Task reads environment variables, external files, or other properties without declaring them as inputs.

**Fix:** Use `@Input`, `@InputFile`, `@InputFiles`, or suitable annotations. When reading files, declare path sensitivity/normalization as needed; do not expect Gradle to automatically track every `System.getenv` or `File.text` call inside an action.

### Error 3: @OutputFile points to a directory or @OutputDirectory points to a file

**Cause:** Wrong output annotation type chosen.

**Fix:** `@OutputFile` uses `RegularFileProperty` for a file; `@OutputDirectory` uses `DirectoryProperty` for a directory. Check paths and whether an entry of the wrong type already exists there. Gradle performs output validation; do not ignore these errors.

### Error 4: @OutputFiles misses a file the task actually creates

**Cause:** Configured list is incomplete, or the task creates dynamic filenames after Gradle evaluates outputs.

**Fix:** Add all predeterminable files; if impossible and the task owns the whole tree, switch to a dedicated output directory with `@OutputDirectory`. Do not produce unowned files outside the task model.

### Error 5: Using @OutputFiles on a FileTree while expecting FROM-CACHE

**Cause:** A `FileTree` in the output set disables task output caching per the API.

**Fix:** Switch to an explicit file collection or a single `DirectoryProperty` for the entire output tree depending on the problem. Then evaluate the task's cacheability independently; do not assume the new annotation alone suffices.

### Error 6: Two tasks write into the same directory

**Cause:** Output overlap; tasks lack isolated result areas.

**Fix:** Use separate output paths under `layout.buildDirectory`, and pass files needed by consumers from producers via Providers. Never let two tasks share ownership of a file if one task actually only reads it.

### Error 7: Consumer runs before producer or misses the file

**Cause:** Passed raw String/File paths manually without wiring `TaskProvider` output to input. Using a custom Provider lacking task dependency metadata prevents Gradle from always inferring the producer relationship.

**Fix:** Use `taskProvider.flatMap { it.outputFile }` with `@OutputFile` directly on the getter, then `inputFile.set(...)` into `@InputFile`. Ensure the consumer task type has proper annotations and does not call `get()` to open files during configuration.

### Error 8: Build cache does not activate despite complete output annotations

**Cause:** Task has not opted in as cacheable; inputs/outputs unsuitable; `FileTree` in outputs, output overlap, or other Gradle conditions.

**Fix:** After verifying the task is deterministic and inputs/outputs are complete, evaluate `@CacheableTask` and caching constraints. Use `--info` to inspect why Gradle did not cache; avoid claiming caching works just because runs say UP-TO-DATE.

### Error 9: Task uses DirectoryProperty yet a manually created file does not trigger rerun

**Explanation:** Gradle may ignore extra files added to an output directory outside recorded outputs. This does not prove the annotation is broken; clarify which task is responsible for managing/cleaning that file.

**Fix:** Keep output directories isolated and handle file management inside the action per task contract; do not rely on stray external files.

### Error 10: Application Java code annotated with @OutputFile

**Cause:** Confusing **Gradle task implementation** annotations with data annotations inside Java application code.

**Fix:** Place `@OutputFile`/`@OutputFiles`/`@OutputDirectory` on properties of classes **extending DefaultTask** (Groovy/Java/Kotlin when building plugins), never on ordinary Java main classes. Gradle plugins must load task type classes before using them.

### Error 11: Output files generated inside Git-tracked source directories

**Cause:** Task writes to `src/main/resources` or source directories without exclusive ownership.

**Fix:** Generate files under `build/generated...`; configure consumers/source sets to consume from task outputs. Keeping the source tree clean makes builds reproducible and prevents unintended repository diffs.

## 15. Checklist for reviewing a custom task with outputs

Before putting a task into a shared plugin, ask yourself:

1. **Is the output a file, a set of files, or a directory?** Choose the corresponding annotation.
2. **Does the task actually produce the exact files/directories declared?** Verify paths, filenames, charsets, creation logic, and write permissions.
3. **Are all inputs affecting results declared?** Never silently read environment variables or external files.
4. **Do outputs belong exclusively to one task?** Check to avoid file/directory collisions with other tasks.
5. **Are paths placed under `layout.buildDirectory` when appropriate?** Avoid absolute paths or writing into source trees.
6. **Are Providers kept lazy?** Avoid calling `get()` during configuration unless necessary.
7. **Do consumers wire from output Providers?** Prefer inferred task dependencies.
8. **Has UP-TO-DATE been tested?** Run the task twice, modify input, delete output, and rerun.
9. **Have determinism/cacheability been evaluated?** Output annotations alone are not enough to enable the build cache.
10. **If producing multiple files, was `@OutputFiles` vs `@OutputDirectory` chosen properly?** Do not misuse `FileTree` for outputs.
11. **If a task fails mid-way, could it leave partial outputs?** Check safe file-writing action design, validation, and rerun safety.
12. **Are error messages clear when required inputs are missing?** Let Gradle catch unconfigured properties or throw contextual errors appropriately.

## 16. Self-check exercises

**Exercise 1.** A task always generates exactly one file `build/generated/report.json`. Choose `@OutputFile`, `@OutputFiles`, or `@OutputDirectory`? Which managed property should be used?

**Exercise 2.** A task generates three fixed files: `a.txt`, `b.txt`, `c.txt`. Filenames are known before execution. Which annotation and property express this most directly?

**Exercise 3.** A task runs a tool generating 5–50 files whose names depend on input contents and owns the entire `build/generated/docs` directory. If the file list cannot be declared before the action, what should be chosen?

**Exercise 4.** A task has `@OutputFile` for `report.txt` yet reads the project property `reportTitle` without declaring `@Input`. Next time only `reportTitle` changes — is Gradle guaranteed to know the task must rerun?

**Exercise 5.** Why is it risky for two different tasks to both declare `@OutputDirectory` pointing to `build/generated/`, even if their actions write two different files?

**Exercise 6.** A task has `@OutputFiles` returning a `FileTree` of `build/generated`. What happens to task output caching?

**Exercise 7.** A consumer has `@InputFile` and a producer has `@OutputFile RegularFileProperty`. How must `inputFile` be wired from the producer's `TaskProvider` so Gradle knows the dependency?

**Exercise 8.** A task ran once and inputs/outputs did not change. The second run reports `UP-TO-DATE`. Does this prove the task is cacheable and retrieved `FROM-CACHE`?

**Exercise 9.** Does `@OutputDirectory` automatically generate `index.html`, `style.css`, and `app.js`? Who must write the contents of those files?

**Exercise 10.** You edit an input, the task re-executes fully, yet you want to process only the input files that actually changed. Can that goal be achieved using `@OutputFiles` alone?

**Exercise 11.** In a Groovy DSL project, you plan to declare an output as `@OutputFile File outputFile = new File('build/a.txt')` right at the root level to write files. What is inferior compared to using `@OutputFile abstract RegularFileProperty getOutputFile()` in a custom task type and `layout.buildDirectory`?

**Exercise 12.** When running `./gradlew inspectOne` in the lab project while `report.txt` does not exist yet, why can Gradle automatically run `writeOne` first without an explicit `dependsOn` inside `inspectOne`?

### Suggested answers

1. **@OutputFile + RegularFileProperty**: exactly one file.
2. **@OutputFiles + ConfigurableFileCollection**: describes a list of three known output files.
3. **@OutputDirectory + DirectoryProperty**, with a directory dedicated solely to that task.
4. **No**. If `reportTitle` affects outputs, you must declare `@Input`/Provider or an equivalent model.
5. **Overlap**: Gradle struggles to distinguish output ownership, unsafe for parallel execution/caching/stale cleanup.
6. **Output caching is disabled** if `@OutputFiles` contains a `FileTree`.
7. For example, `inputFile.set(producer.flatMap { it.outputFile })` where `outputFile` is an `@OutputFile`-annotated getter.
8. **No**. `UP-TO-DATE` and `FROM-CACHE` differ; the task type must also meet caching requirements.
9. **No**. `@OutputDirectory` is only a declaration; `@TaskAction` or tools invoked by the task must write the files themselves.
10. **No**. That requires incremental input processing design via `InputChanges` and appropriate input annotations.
11. Managed properties support lazy configuration, task dependencies, and flexible paths; declare them on the task type and assign via `layout.buildDirectory`.
12. Because the Provider obtained from the producer's `TaskProvider` and `@OutputFile` carries dependency metadata into the consumer's `@InputFile`.

## Official Documentation for Further Reading

- [Gradle User Manual — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): input/output annotations, managed types, and task types.
- [Gradle User Manual — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): input/output fingerprinting, UP-TO-DATE, validation, and inferred dependencies.
- [Gradle User Manual — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): task actions, defining inputs and outputs, Groovy DSL examples.
- [Gradle JavaDoc — @OutputFile](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/OutputFile.html): single output file contract.
- [Gradle JavaDoc — @OutputFiles](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/OutputFiles.html): collection output contract, notes on FileTree and caching.
- [Gradle JavaDoc — @OutputDirectory](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/OutputDirectory.html): output directory contract.
- [Gradle User Manual — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): isolated outputs, producer/consumer, and lazy Providers.
- [Gradle User Manual — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): why to avoid output overlap and distinguishing caching from up-to-date.
- [Gradle User Manual — Custom Tasks](https://docs.gradle.org/current/userguide/custom_tasks.html): incremental tasks and `InputChanges` when processing individual changed input files.

**Remember:** Choose `@OutputFile` for **one file**, `@OutputFiles` for **a predetermined set of files**, and `@OutputDirectory` for **a directory tree**. Use `RegularFileProperty`/`ConfigurableFileCollection`/`DirectoryProperty`, declare all inputs, assign non-overlapping output paths, wire producer–consumer via Providers, and test UP-TO-DATE behavior. Output annotations tell Gradle **where the task's results live**; they do not generate results themselves or guarantee caching in every situation.