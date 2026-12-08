# Building Small Automation Steps with Explicit Inputs, Outputs, and Errors

Build tools do more than compile source code and run tests. You can also extend the build workflow with small automation steps, such as generating configuration files, validating resources, indexing documentation, transforming data, generating source code, or aggregating reports. A well-designed small step lets a team run repetitive work with the exact same command on local machines and CI.

The most important part of building an automation step is clearly defining its **inputs**, **outputs**, and **error reporting**. The build tool needs to know what data the job reads, what files it produces, and how it should fail when data is invalid. These details make the build step easy to use, easy to diagnose, safe to re-run, and eligible to participate in incremental builds when appropriate.

This lesson uses a running example: generating a Markdown index file from documents in `src/docs` and writing the result to `build/generated/docs/index.md`. The example focuses on a Gradle custom task because Gradle has an explicit input/output model. The end of the lesson relates the same organization to Maven plugin goals and Ant targets.

## 1. When Should You Create a Custom Automation Step?

Consider creating a build step when the work:

- repeats across many builds;
- must run under the same rules on developer machines and CI;
- produces files or data used by another build step;
- must validate conditions before packaging or publishing;
- can be described with deterministic inputs and outputs;
- is unsuitable to perform manually in an IDE or terminal every time.

Practical examples:

| Task | Inputs | Output or Result |
|---|---|---|
| Generate documentation index | Markdown files and title | One aggregated `index.md` file |
| Validate configuration files | `application.properties` and required rules | Reports build success or failure with a clear location |
| Generate source code | Schema, templates, and generator version | Directory of generated Java sources |
| Create manifest | Artifact list and release version | Packageable manifest file |
| License checking | Dependency graph and license policy | Report or error if disallowed dependencies are present |
| Prepare resources | Images, translation files, and configuration | Transformed resources in the build directory |

Not every utility command needs to become a build task. If a job is performed once or is unrelated to build outputs, a standalone script may be simpler. Once work becomes part of the standard workflow, must run repeatedly, and produces outputs consumed by other tasks, integrating it into the build tool is usually beneficial.

## 2. Design the Contract Before Writing Code

An automation step should have a concise contract that can be summarized in a table.

For the documentation index example:

| Element | Specification |
|---|---|
| Task name | `generateDocsIndex` |
| Purpose | Generate an index page from Markdown files |
| File inputs | `*.md` files in `src/docs` |
| Value inputs | Page title, e.g., `Project documentation` |
| Output | `build/generated/docs/index.md` |
| Format | UTF-8, documents ordered by relative path |
| Error conditions | Missing source directory, no Markdown files, blank title, or inability to read/write files |
| Success condition | Complete index file created at the expected location |

The contract answers three groups of questions:

1. **Input:** what must the task read, and which values can alter the result?
2. **Output:** which files does the task create or update, where, and in what format?
3. **Failure:** which conditions cause the task to fail, and what should the error message tell the user to fix?

In addition, define relationships with other steps. If the task generates a file that a packaging task will consume, the build graph must know the packaging task must wait for that output.

### 2.1. Inputs Must Be Complete

Inputs are not only files. They can include:

- files or directories;
- strings, numbers, booleans, and option lists;
- tool or schema versions;
- classpaths and dependencies;
- environment variables if they actually affect output;
- configurations and templates read during execution.

If the page title changes, the index content changes; thus, the title must be declared as an input. If a task uses a generator version to produce code, that version also affects the output and must be reflected in the contract.

Do not silently read data outside the contract, such as files in a user's home directory, undeclared environment variables, system time, or content fetched from an API. The build tool cannot accurately decide when stale outputs need regeneration if a factor affecting the output is hidden.

### 2.2. Outputs Need a Dedicated Location

Place generated files inside the build directory, for example:

```text
project/
├── src/
│   └── docs/
│       ├── intro.md
│       └── setup.md
└── build/
    └── generated/
        └── docs/
            └── index.md
```

The `build/` directory holds reproducible outputs. Running `clean` lets the tool delete outputs and regenerate them from sources. Avoid writing generated files alongside source files without a special reason, as stale generated files can be accidentally committed or mask missing generation steps.

Each output should have a single owning task. If two tasks write to the same file, the result can depend on execution order or get overwritten during parallel builds.

### 2.3. Errors Must Provide Actionable Fixes

A good error message should state:

- which task failed;
- which file or value has a problem;
- why the data is invalid or the operation could not complete;
- what the user should inspect or fix.

For example, `Build failed` is insufficiently informative. `Cannot generate docs index: source directory 'src/docs' does not exist. Create the directory and add at least one Markdown file.` tells the user exactly what to do.

Do not catch errors and silently ignore them. If a task fails to produce its output yet the build still reports success, downstream packaging steps may produce an incomplete artifact.

## 3. Choose the Appropriate Extension Point

Each build tool has its own extension mechanism.

| Tool | Common Extension Point | Role |
|---|---|---|
| Gradle | Custom tasks and plugins | Defines work, inputs/outputs, dependencies, and execution logic |
| Maven | Plugin goals (Mojos) | Adds work and binds it to a lifecycle phase or runs it directly |
| Ant | Targets and tasks | Composes operations into named workflows with declared ordering |

For small automation in a Gradle project, you can start with a custom task. If multiple projects need to reuse the same task and configuration, package it into a plugin or convention plugin. In Maven, work can be implemented as a plugin goal. In Ant, you typically start with targets using built-in tasks; if logic becomes complex or widely reused, you can write a custom Ant task.

## 4. Main Example: Generating a Markdown Index with Gradle

We will build the `generateDocsIndex` task with these rules:

- read all Markdown files in `src/docs`;
- sort files by relative path for deterministic output;
- write each document's heading and content into a single index file;
- use UTF-8;
- fail with an error if the directory does not exist, contains no Markdown files, or the title is blank;
- write output via a temporary file and replace the destination upon completion to reduce the risk of leaving a partial file.

### 4.1. Creating the Task Type

In a project using Kotlin DSL, place the task type in `buildSrc/src/main/kotlin/GenerateDocsIndex.kt`. `buildSrc` is build logic compiled by Gradle and placed onto the main build's classpath. For large projects or multiple builds sharing logic, you can move the task into a convention plugin inside an included build `build-logic`.

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import java.io.IOException
import java.nio.charset.StandardCharsets
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.StandardCopyOption

@CacheableTask
abstract class GenerateDocsIndex : DefaultTask() {

    @get:Internal
    abstract val projectDirectory: DirectoryProperty

    @get:Input
    abstract val sourceDirectory: Property<String>

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val markdownFiles: ConfigurableFileCollection

    @get:Input
    abstract val pageTitle: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val sourceRoot = projectDirectory.get()
            .dir(sourceDirectory.get())
            .asFile

        if (!sourceRoot.isDirectory) {
            throw GradleException(
                "Cannot generate docs index: source directory " +
                    "'${sourceRoot}' does not exist. Create it and add Markdown files."
            )
        }

        val title = pageTitle.get().trim()
        if (title.isEmpty()) {
            throw GradleException(
                "Cannot generate docs index: pageTitle must not be blank. " +
                    "Set the docsTitle Gradle property or configure pageTitle."
            )
        }

        val files = markdownFiles.files
            .filter { it.isFile && it.extension.equals("md", ignoreCase = true) }
            .sortedBy { it.relativeTo(sourceRoot).invariantSeparatorsPath }

        if (files.isEmpty()) {
            throw GradleException(
                "Cannot generate docs index: no Markdown files were found in " +
                    "'${sourceRoot}'. Add at least one .md file."
            )
        }

        val content = try {
            buildString {
                append("# ").append(title).append('\n')
                files.forEach { file ->
                    val relativePath = file.relativeTo(sourceRoot)
                        .invariantSeparatorsPath
                    append("\n## ").append(relativePath).append('\n')
                    append(Files.readString(file.toPath(), StandardCharsets.UTF_8))
                    append('\n')
                }
            }
        } catch (ex: IOException) {
            throw GradleException(
                "Cannot read a Markdown input while generating docs index: ${ex.message}",
                ex
            )
        }

        val destination = outputFile.get().asFile
        val parent = destination.parentFile
            ?: throw GradleException("Output file has no parent directory: $destination")

        try {
            Files.createDirectories(parent.toPath())
            val temporaryFile = Files.createTempFile(
                parent.toPath(),
                "${destination.name}.",
                ".tmp"
            )

            try {
                Files.writeString(temporaryFile, content, StandardCharsets.UTF_8)
                try {
                    Files.move(
                        temporaryFile,
                        destination.toPath(),
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING
                    )
                } catch (ex: AtomicMoveNotSupportedException) {
                    Files.move(
                        temporaryFile,
                        destination.toPath(),
                        StandardCopyOption.REPLACE_EXISTING
                    )
                }
            } finally {
                Files.deleteIfExists(temporaryFile)
            }
        } catch (ex: IOException) {
            throw GradleException(
                "Cannot write docs index to '${destination}': ${ex.message}",
                ex
            )
        }
    }
}
```

The code illustrates every part of the contract:

- `sourceDirectory` is the relative path to the source directory. It is annotated with `@Input` because the directory's location is used to compute relative paths in the output.
- `markdownFiles` is the input file collection. `@InputFiles` and `@PathSensitive(RELATIVE)` tell Gradle to track file contents along with their relative paths.
- `pageTitle` is a value input. Changing the title changes the output.
- `outputFile` is the file generated by the task. `@OutputFile` enables Gradle to track the existence and state of the output.
- `@CacheableTask` allows Gradle to use the build cache when the task is genuinely deterministic and every input affecting the output is declared.

The task sorts the file list before generating content so the result does not depend on the order returned by the filesystem. Files are read and written in UTF-8. If reading inputs or writing the output fails, the task throws `GradleException` with details to locate the cause.

Writing via a temporary file ensures the target output is replaced only after the content has been fully constructed and written. If the filesystem does not support atomic rename, the code falls back to a regular move. This mitigates the risk of partial files; it does not replace backups or storage-level error handling.

This example uses `Files.readString` and `Files.writeString`, so build logic must be compiled and executed on Java 11 or higher. The `projectDirectory` property is marked `@Internal` and assigned at task registration so the action does not access the `Project` object directly during execution. Both the relative path and actual file set are still declared separately as inputs.

### 4.2. Registering the Task in `build.gradle.kts`

In the project's `build.gradle.kts`:

```kotlin
val docsDirectory = layout.projectDirectory.dir("src/docs")

tasks.register<GenerateDocsIndex>("generateDocsIndex") {
    projectDirectory.set(layout.projectDirectory)
    sourceDirectory.set("src/docs")
    markdownFiles.from(
        fileTree(docsDirectory) {
            include("**/*.md")
        }
    )
    pageTitle.set(
        providers.gradleProperty("docsTitle")
            .orElse("Project documentation")
    )
    outputFile.set(
        layout.buildDirectory.file("generated/docs/index.md")
    )
}
```

Here:

- `fileTree` selects Markdown files inside `src/docs`;
- `docsTitle` can be passed from the command line or fall back to the default value;
- the output always lives under `build/generated/docs`;
- values are assigned via providers/properties so Gradle manages task configuration.

Because the task type resides in `buildSrc`, the main build can reference `GenerateDocsIndex` when registering the task. The `buildSrc` project must be configured to compile Kotlin DSL, typically using the `kotlin-dsl` plugin in `buildSrc/build.gradle.kts`:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

### 4.3. Running the Task

On macOS/Linux:

```bash
./gradlew generateDocsIndex
```

On Windows:

```powershell
.\gradlew.bat generateDocsIndex
```

To override the title:

```bash
./gradlew generateDocsIndex -PdocsTitle="Product documentation"
```

The output is written to:

```text
build/generated/docs/index.md
```

The task only generates the index file. If that file needs to be packaged into a JAR or another archive, wire the output to the consuming task or register it as an input resource to the packaging step.

## 5. Understanding How Tasks Report Errors

Tasks should distinguish input errors, data errors, and system errors.

| Error Type | Example | What the Message Should Provide |
|---|---|---|
| Missing input | `src/docs` does not exist | The missing path and how to create the directory |
| No data | No `.md` files found | The directory searched and required file extension |
| Invalid value | Blank title | Property name and how to pass a valid value |
| Unreadable data | Missing read permission or invalid encoding | File path and I/O cause |
| Unwritable output | Destination lacks write permission or disk error | Output path and system error |
| Logic/format error | File has unsupported structure | File and data location if identifiable |

### 5.1. Do Not Use Logs Instead of Failures

`logger.warn()` or `logger.error()` only records messages. If a task is required to produce an output and cannot do so, it must throw an exception so the build tool marks the task as failed. If it merely logs and exits normally, downstream tasks may continue with missing or stale files.

You can log informational messages upon completion, such as the count of processed files and the output path. However, failure state must be communicated via exceptions or the build tool's error mechanism.

### 5.2. Do Not Catch Overly Broad Exceptions and Swallow Them

Pattern to avoid:

```kotlin
try {
    generateIndex()
} catch (ex: Exception) {
    logger.warn("Could not generate index", ex)
}
```

This turns a failure into a warning and can cause the build to report success despite invalid output. Catch only exception types the task can genuinely handle, or add context and rethrow. For unrecoverable errors, stop the build.

### 5.3. Distinguish User Errors from Programmer Bugs

Errors such as a missing source directory or blank title are configuration/input errors that users can fix. Errors such as a `NullPointerException` from buggy task code are implementation bugs. Messages should preserve stack traces when needed so plugin developers can diagnose issues, without forcing users to read a stack trace just to figure out which input file is missing.

## 6. Ensuring the Task Re-Runs at the Right Time

Gradle tracks declared inputs and outputs to decide whether a task needs to execute. For our example task:

| Change | Expected Behavior |
|---|---|
| Edit a Markdown file's content | Task must re-run |
| Add a Markdown file | Task must re-run |
| Delete a Markdown file | Task must re-run to remove stale content |
| Change `docsTitle` | Task must re-run |
| Delete output file | Task must regenerate output |
| Edit an unrelated Java file | Task can usually be marked up-to-date |

You can use these commands to observe behavior:

```bash
# Run task and inspect detailed logs
./gradlew generateDocsIndex --info

# Force task execution for diagnostic purposes
./gradlew generateDocsIndex --rerun-tasks

# Preview planned task execution without executing actions
./gradlew generateDocsIndex --dry-run
```

`--rerun-tasks` is helpful when testing an implementation, but should not be used as a permanent workaround for a broken input/output contract. `--dry-run` inspects the task graph; it does not verify that generated output content is correct.

### 6.1. Why Must Tasks Be Deterministic?

Given the same inputs, a task should produce the same output. Avoid embedding current timestamps, unseeded random numbers, developer machine absolute paths, or live Internet downloads into outputs unless those factors are managed.

If output depends on an environment variable, declare that value as an input. If output depends on a formatter or generator version, that version must also be an input. If you cannot completely model all data affecting the output, do not enable caching for the task.

### 6.2. When Should Caching Not Be Enabled?

Not every task is suited for `@CacheableTask`. Think carefully when a task:

- sends requests or updates external systems;
- sends notifications or creates side effects expected on every invocation;
- reads changing data over the network without a managed snapshot;
- depends on machine state or undescribed secrets;
- produces non-deterministic outputs.

For pure file-producing tasks like this example, caching can fit well if the contract is complete and the implementation is deterministic. For tasks publishing artifacts to repositories, the publish action should usually be separated from the cacheable artifact-building task and managed independently.

## 7. Wiring Outputs to Downstream Build Steps

A task that creates a file is only useful when downstream steps know how to consume it. For example, to package the index into a ZIP archive:

```kotlin
val generateDocsIndex = tasks.named<GenerateDocsIndex>("generateDocsIndex")

tasks.register<Zip>("packageDocsIndex") {
    from(generateDocsIndex.flatMap { it.outputFile })
    archiveFileName.set("docs-index.zip")
    destinationDirectory.set(layout.buildDirectory.dir("distributions"))
}
```

`from(generateDocsIndex.flatMap { it.outputFile })` passes the output provider from the producer task to the packaging task. Gradle automatically infers that the producer task must run before the packaging task.

If you hardcode a file path inside `from(...)` without linking it to the producer task, Gradle may not know which task must create that file. The build might appear to work on a machine with stale files yet fail in a clean build or on CI.

For generated sources/resources, register the output directory with the appropriate source set or resource set. For final artifacts, wire the output into packaging or publishing tasks. Never assume a file sitting inside `build/` is packaged automatically.

## 8. The Equivalent Approach in Maven

In Maven, a custom automation step is typically implemented as a plugin goal (Mojo). A goal can receive parameters via `@Parameter`, use `MavenProject` to access project information, write files under `${project.build.directory}`, and throw `MojoExecutionException` when it cannot complete its work.

Example Mojo skeleton:

```java
@Mojo(
    name = "generate-index",
    defaultPhase = LifecyclePhase.GENERATE_RESOURCES,
    threadSafe = true
)
public class GenerateIndexMojo extends AbstractMojo {

    @Parameter(defaultValue = "${project.basedir}/src/docs", required = true)
    private File sourceDirectory;

    @Parameter(
        defaultValue = "${project.build.directory}/generated/docs/index.md",
        required = true
    )
    private File outputFile;

    @Parameter(defaultValue = "${project.name}", readonly = true)
    private String pageTitle;

    @Override
    public void execute() throws MojoExecutionException {
        if (!sourceDirectory.isDirectory()) {
            throw new MojoExecutionException(
                "Documentation directory does not exist: " + sourceDirectory
            );
        }

        // Read the declared inputs, generate the index, and write outputFile.
        // Wrap I/O failures in MojoExecutionException with the relevant path.
    }
}
```

This is a structural skeleton; reading files and generating content must be implemented according to the plugin's contract. `defaultPhase` specifies the default phase to which the goal can bind. It does not automatically describe complete inputs/outputs or guarantee the file gets packaged.

In the POM of a project using the plugin:

```xml
<plugin>
    <groupId>com.example.build</groupId>
    <artifactId>docs-index-maven-plugin</artifactId>
    <version>1.0.0</version>
    <executions>
        <execution>
            <id>generate-docs-index</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>generate-index</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <sourceDirectory>${project.basedir}/src/docs</sourceDirectory>
        <outputFile>${project.build.directory}/generated/docs/index.md</outputFile>
        <pageTitle>${project.name}</pageTitle>
    </configuration>
</plugin>
```

If the generated file is a resource that must be packaged, the plugin must register that resource directory with the Maven project or use an appropriate plugin mechanism so subsequent phases recognize it. Merely writing a file into `target/` does not automatically include it in the JAR/WAR.

Input or I/O errors should be converted into `MojoExecutionException` with concrete details. Do not merely log a warning and return normally if the output is required.

## 9. The Equivalent Approach in Ant

In Ant, you can start with targets using built-in tasks:

```xml
<project name="docs-build" default="generate-index">
    <property name="docs.src" location="src/docs" />
    <property name="docs.output.dir" location="build/generated/docs" />
    <property name="docs.output" location="${docs.output.dir}/index.md" />

    <target name="validate-docs-input">
        <available file="${docs.src}" type="dir" property="docs.dir.exists" />
        <fail unless="docs.dir.exists"
              message="Documentation directory is missing: ${docs.src}" />
    </target>

    <target name="generate-index" depends="validate-docs-input">
        <mkdir dir="${docs.output.dir}" />
        <concat destfile="${docs.output}" encoding="UTF-8">
            <header>Project documentation&#10;</header>
            <fileset dir="${docs.src}" includes="**/*.md" />
        </concat>
    </target>
</project>
```

The `validate-docs-input` target checks the source directory and uses the `fail` task to abort the build with a clear message if the directory is missing. The `generate-index` target depends on the validation target, creates the output directory, and concatenates the Markdown files.

This is a minimal example. For requirements needing deterministic output ordering, checking for zero Markdown files, strict encoding handling, or writing via a temporary file before replacing, a custom Ant task or dedicated script may be required. Ant target `depends` describes execution order; the build file author is responsible for defining inputs/outputs and staleness checks.

## 10. Comparing Error Reporting and Extensibility

| Tool | Common Error Reporting | How to Wire to Subsequent Steps |
|---|---|---|
| Gradle | Throw `GradleException` or suitable exception; task fails and build aborts | Task dependencies, provider inputs/outputs, source sets or resource sets |
| Maven | Throw `MojoExecutionException` for execution errors; use proper config errors for invalid parameters | Bind goal to a lifecycle phase, register generated sources/resources, or attach artifacts |
| Ant | `fail` task, exceptions from tasks, or script/task error return | Target `depends`, properties/paths, and outputs referenced by subsequent targets |

The common rule is that mandatory failures must propagate back to the build tool. If a task fails to produce its output yet the build continues as successful, the final artifact cannot be trusted.

## 11. Testing an Automation Step After Writing It

Even a small task should be tested under realistic conditions. Verify input, output, and error behavior case by case.

| Scenario | Expected Result |
|---|---|
| Source directory exists with valid Markdown | Task produces output at the expected path |
| Modify content of a source file | Task re-runs and output reflects new content |
| Add a Markdown file | New file appears in the index |
| Delete a Markdown file | Corresponding content disappears on next run |
| Source directory does not exist | Build fails with clear path and remediation instructions |
| No Markdown files present | Build fails according to chosen contract |
| Blank title | Build fails identifying the property to fix |
| Output lacks write permissions | Build fails identifying the output path |
| Run task a second time with no changes | Gradle marks it up-to-date or hits cache if conditions match |
| Run `clean` then run again | Output is regenerated from source |

Useful Gradle commands:

```bash
# Run the task
./gradlew generateDocsIndex

# Inspect detailed logs
./gradlew generateDocsIndex --info

# Re-run the task to test action execution
./gradlew generateDocsIndex --rerun-tasks

# Delete outputs and regenerate
./gradlew clean generateDocsIndex
```

Do not run the task with `--rerun-tasks` in every situation. Verify up-to-date status as well to confirm the input/output contract works as intended. When a task fails to re-run after changing data that affects the result, inspect input properties before forcing the task to execute.

## 12. Common Design Mistakes

### 12.1. Hidden Inputs

The task reads a configuration file from the user's home directory without declaring it. When the file changes, the build tool does not know outputs need regeneration.

**Fix:** declare the file or configuration value as an input. If it reflects personal machine state, consider removing the dependency or passing the value through managed configuration.

### 12.2. Overly Broad Inputs

The task only needs Markdown files yet watches the entire repository. Every Java source edit triggers the documentation task to re-run.

**Fix:** narrow the input file collection or directory to the exact data the task uses.

### 12.3. Outputs Placed Inside Source Directories

Generated files are written alongside developer-managed sources. Stale outputs can be committed accidentally and become hard to distinguish from source code.

**Fix:** place outputs under `build/` or `target/` and declare ownership explicitly.

### 12.4. Logging Errors and Continuing

The task fails to create a file yet only logs a warning. The build continues and packaging tasks may pick up a stale file.

**Fix:** throw an exception when mandatory work cannot complete. Reserve warnings only for situations genuinely safe to continue.

### 12.5. Partially Written Outputs on Failure

The task writes directly to the destination file and fails partway through. The destination file is left truncated or containing partial data.

**Fix:** assemble content first, write to a temporary file, and replace the destination only after writing finishes.

### 12.6. Two Tasks Writing the Same File

Parallel builds cause one task to overwrite another task's output.

**Fix:** each output must have a single owning task. If multiple transformations are needed, use separate intermediate outputs for each step.

### 12.7. Enabling Cache on Tasks with Side Effects

A publish or notification task is marked cacheable. Next time, the build tool reuses cached state and skips the action that needed to occur.

**Fix:** separate cacheable artifact generation from publish/deploy actions. Only cache tasks that produce deterministic outputs with no repeatable side effects.

## 13. Extracting Shared Logic into a Plugin

Placing a custom task directly in build logic works well when only one project needs it. When multiple modules or repositories need the same rule, package the logic into a plugin.

A plugin can:

- register tasks with clear names and types;
- provide extensions so users can configure inputs, outputs, and options;
- apply shared conventions across multiple projects;
- wire tasks into the appropriate lifecycle or task graph;
- manage versions and test build logic centrally.

For example, instead of each module writing:

```kotlin
tasks.register<GenerateDocsIndex>("generateDocsIndex") {
    sourceDirectory.set("src/docs")
    // Configure inputs and output.
}
```

you can create a convention plugin named `com.example.docs-index` to register the task and apply default conventions. Each module only configures differing values.

Do not create a plugin prematurely for a tiny script used only once. Start with a task that has a clear contract, then extract it into a plugin once reuse, version control, or cross-project sharing becomes necessary.

## 14. Step-by-Step Workflow for a Small Automation Task

When given an automation requirement, follow this sequence:

1. **Describe the goal:** what value does the task produce and which downstream step consumes the result?
2. **Identify inputs:** which files, directories, parameters, dependencies, and environment factors affect the result?
3. **Identify outputs:** which files or directories are created, who owns them, and can they be deleted and regenerated?
4. **Define failures:** required inputs, empty cases, read/write failures, and build-abort conditions.
5. **Select the extension point:** Gradle task, Maven plugin goal, or Ant target/task.
6. **Write the implementation:** process data in deterministic order and write outputs safely.
7. **Wire the build graph:** ensure tasks consuming the output wait for the producer task.
8. **Decide incremental/cache behavior:** enable only when inputs/outputs are complete and work can be safely reused.
9. **Test success and failure cases:** verify missing files, empty data, read/write permissions, and input changes.
10. **Test clean builds:** confirm all outputs regenerate cleanly from managed sources.

## 15. Self-Check Questions

1. When should a script become an automated build step?
2. Why should you define inputs and outputs before writing a task?
3. How can a configuration parameter such as a page title affect the output?
4. Why should generated files reside inside the build directory?
5. What information should a good error message provide?
6. Why should a task not simply log and finish when a required output has not been generated?
7. Which Gradle annotations declare input files and an output file?
8. What conditions does `@CacheableTask` require a task to satisfy?
9. Why write output via a temporary file when work might fail midway?
10. How do you wire a producer task's output provider into a packaging task?
11. How do Maven plugin goals differ from Gradle tasks in lifecycle integration and input/output declarations?
12. What does Ant target `depends` describe?
13. When should a custom task be extracted into a shared plugin?
14. Why should publish tasks usually be separated from cacheable artifact-building tasks?

Once you can answer these questions, you can start with a small automation step that has clear structure: declared inputs, owned outputs, errors propagated to the build tool, and tasks properly wired into the workflow. This is the foundation for scaling build logic while keeping builds understandable and reliable.
