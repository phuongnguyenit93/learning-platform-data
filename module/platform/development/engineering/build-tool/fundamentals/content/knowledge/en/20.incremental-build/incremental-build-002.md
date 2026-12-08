# Checking inputs and outputs to skip unnecessary tasks

A Java build may execute hundreds of tasks: compiling source code, processing resources, generating code, running tests, packaging, and generating reports. If every Gradle invocation re-executed all work, builds would be slow and resource-intensive. Gradle has a task state checking mechanism (up-to-date checking) to skip a task when its inputs have not changed and its previous outputs remain valid.

This mechanism is reliable only when a task fully describes the data it reads and the results it produces. Gradle needs to know **which inputs affect the result, which outputs belong to the task, and which changes force the task to rerun**. If an input is omitted or outputs are undeclared, Gradle may retain stale results that are no longer correct. If declared improperly, a task may run redundantly or be skipped when it ought to run.

## 1. How does up-to-date checking work?

Gradle stores a task's execution state, including information about the task implementation, declared inputs, and declared outputs. When the task is requested in a subsequent build, Gradle compares the current state against the snapshot saved from the previous run.

A task can be marked `UP-TO-DATE` when:

- The task already has suitable execution history.
- Declared inputs have not changed in a way that affects the task.
- Declared outputs still exist and have the content/state Gradle expects.
- The task implementation and related factors do not invalidate the previous result.

When the required conditions no longer hold, Gradle executes the task action to regenerate outputs. Comparisons are based on snapshots/fingerprints of inputs and outputs, not merely on whether a file has a newer timestamp. Gradle may use filesystem information and snapshot caches to optimize change detection, but content and declared properties are the basis for correctness.

For example, the `compileJava` task depends on source code, the compile classpath, and compiler options. If these inputs do not change and class outputs remain valid, Gradle can skip compilation. If a Java file changes, a dependency on the compile classpath changes, or output classes are deleted, the task must re-execute or perform incremental compilation according to the task's capability.

```mermaid
flowchart TD
    A[Task is requested] --> B[Read input/output declarations and history]
    B --> C{Inputs and outputs still valid?}
    C -->|Yes| D[UP-TO-DATE: skip action]
    C -->|No| E[Execute task action]
    E --> F[Write outputs and save new state]
```

`UP-TO-DATE` means Gradle does not need to rerun the task in the current build. It does not mean Gradle just ran the tests or just recompiled the source code.

## 2. Inputs and outputs are the task's contract

Task inputs are any data that can change the task's result. Task outputs are the files or directories created and maintained by the task.

Example of a task that normalizes a text file:

```text
src/data/input.txt
       |
       v
  normalizeText
       |
       v
build/generated/normalized.txt
```

In this example:

- `src/data/input.txt` is an input.
- A configuration value such as normalization mode is an input if it affects the output content.
- `build/generated/normalized.txt` is an output.

If the task also reads a configuration file or environment variable without declaring it, Gradle does not know that changes to it can alter the output. Conversely, declaring a file that is not actually used as an input may cause the task to rerun unnecessarily when that file changes.

### 2.1. Common input types

| Input type | Examples | Common declaration style |
|---|---|---|
| Single required file | Schema file, config file, single source file. | `@InputFile` or `inputs.file(...)`. |
| Multiple files | Source list, template files, libraries. | `@InputFiles` or `inputs.files(...)`. |
| Single directory | Source file tree or resource directory. | `@InputDirectory` or `inputs.dir(...)`. |
| Scalar value | Mode, schema version, profile name. | `@Input` or `inputs.property(...)`. |
| Dependency classpath | JARs and classes needed for compilation/runtime. | `@Classpath`, `@CompileClasspath`, or appropriate file collection. |
| Structured property group | An object containing multiple input properties. | `@Nested` combined with input annotations on child properties. |

### 2.2. Common output types

| Output type | Examples | Common declaration style |
|---|---|---|
| Single file | JAR, JSON report, transformed file. | `@OutputFile` or `outputs.file(...)`. |
| Single directory | Class files, generated sources, processed resources. | `@OutputDirectory` or `outputs.dir(...)`. |
| Multiple individually identified files | A group of artifacts with fixed names. | Multiple output file properties or `outputs.files(...)`. |

Gradle needs to know which outputs are owned by a task to determine whether those outputs still exist and remain valid. A task that writes files into an arbitrary directory without declaring outputs may rerun every time or fail to be managed as expected.

## 3. Declaring inputs/outputs using the task API

For custom tasks, inputs and outputs can be declared via annotations on properties. This is a clean approach when reusing a task type across multiple projects.

Example of a task converting content to lowercase:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

import java.util.Locale

@CacheableTask
abstract class NormalizeTextTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getSourceFile()

    @Input
    abstract Property<String> getMode()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void normalize() {
        File source = sourceFile.get().asFile
        File target = outputFile.get().asFile
        target.parentFile.mkdirs()

        String text = source.getText('UTF-8')
        if (mode.get() == 'trim-lowercase') {
            text = text.trim().toLowerCase(Locale.ROOT)
        }

        target.setText(text, 'UTF-8')
    }
}

tasks.register('normalizeText', NormalizeTextTask) {
    sourceFile.set(layout.projectDirectory.file('src/data/input.txt'))
    mode.set('trim-lowercase')
    outputFile.set(layout.buildDirectory.file('generated/normalized.txt'))
}
```

The annotations describe the contract:

- `@InputFile` states that the task requires a mandatory input file.
- `@PathSensitive(PathSensitivity.RELATIVE)` specifies how paths are evaluated when Gradle snapshots the file.
- `@Input` states that the `mode` value affects the result.
- `@OutputFile` states that the task owns the resulting file.
- `@CacheableTask` allows the task to participate in the build cache if the task can genuinely reproduce outputs from declared inputs and has no hidden side effects.

If the contents of `input.txt` or `mode` change, Gradle detects a different input fingerprint and reruns the task. If inputs do not change but the output is deleted or modified, the task must also rerun to restore the correct output.

### 3.1. Declaring via `inputs` and `outputs` during task registration

For simple tasks, declarations can be made directly in the build script:

```groovy
def sourceFile = layout.projectDirectory.file('src/data/input.txt')
def resultFile = layout.buildDirectory.file('generated/normalized.txt')
def mode = providers.gradleProperty('normalizeMode').orElse('standard')

tasks.register('normalizeData') {
    inputs.file(sourceFile)
        .withPropertyName('sourceFile')
        .withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.property('mode', mode)
    outputs.file(resultFile)

    doLast {
        File source = sourceFile.asFile
        File target = resultFile.get().asFile
        target.parentFile.mkdirs()

        String content = source.getText('UTF-8')
        if (mode.get() == 'trim-lowercase') {
            content = content.trim().toLowerCase(Locale.ROOT)
        }
        target.setText(content, 'UTF-8')
    }
}
```

`inputs.file`, `inputs.property`, and `outputs.file` tell Gradle which data to track. Gradle's `Provider` allows retrieving configuration values lazily; the task only needs to read the value when the action executes.

When using a file or directory produced by another task, pass the producer's output provider into the consumer's input so Gradle both tracks the data and infers the task dependency relationship when the provider carries producer metadata.

## 4. Fully declare every factor affecting the result

A key principle is: if changing a value can alter the output, that value must be modeled as an input or handled by an appropriate tracking mechanism.

Example of a task reading a configuration file:

```groovy
def source = layout.projectDirectory.file('src/data/input.json')
def config = layout.projectDirectory.file('config/transform.properties')
def output = layout.buildDirectory.file('generated/output.json')

tasks.register('transformJson') {
    inputs.file(source)
    inputs.file(config)
    outputs.file(output)

    doLast {
        // Read both source and config to produce output.
    }
}
```

If the task reads `config/transform.properties` but only declares `source`, Gradle may still mark the task `UP-TO-DATE` when config changes. That is an input declaration bug.

Factors commonly missed:

- Config files, templates, or schemas read from outside the source directory.
- Properties passed via the command line or Gradle properties.
- Environment variables such as profile, locale, or endpoint if they alter output content.
- Version of an external tool invoked by the task.
- Compiler options, encoding, target release, or annotation processors.
- Contents of dependencies/classpath used to generate outputs.
- Files generated by another task or an external preparation step outside the build.

Not every environment variable needs to be declared. Only values that genuinely affect the output or the modeled behavior of the task need to be inputs. If a task reads an environment variable, consider converting it to a `Provider` and declaring it via `inputs.property`.

Example:

```groovy
def buildProfile = providers.environmentVariable('BUILD_PROFILE').orElse('dev')

tasks.register('generateProfileConfig') {
    inputs.property('buildProfile', buildProfile)
    outputs.file(layout.buildDirectory.file('generated/profile.txt'))

    doLast {
        def target = layout.buildDirectory.file('generated/profile.txt').get().asFile
        target.parentFile.mkdirs()
        target.setText(buildProfile.get(), 'UTF-8')
    }
}
```

When `BUILD_PROFILE` changes from `dev` to `prod`, the input property changes and the task must re-execute.

## 5. Path sensitivity: is a file path an input?

For file inputs, Gradle needs to know not only the contents, but also whether the path is meaningful to the task. `PathSensitivity` determines how much of the path participates in the fingerprint.

| Path sensitivity | What does Gradle take into account? | When to use? |
|---|---|---|
| `ABSOLUTE` | Absolute path of the file. | When the absolute location genuinely affects the result. |
| `RELATIVE` | Relative path inside the input root. | When directory structure matters, but workspaces may reside in different locations. |
| `NAME_ONLY` | File name only, discarding full directory structure. | When the task only cares about file names. |
| `NONE` | Ignores paths; evaluates only file contents with appropriate normalization. | When outputs depend solely on content and not on names or locations. |

For example, a task packaging a resource tree needs to preserve relative structure, so `RELATIVE` is usually appropriate. A task that only computes content checksums may not need paths. Choosing the wrong sensitivity can cause redundant task reruns or cause Gradle to skip when a meaningful path has changed.

For classpaths, use `@Classpath` or `@CompileClasspath` rather than declaring them as a regular file collection. These annotations apply normalization rules tailored to dependency classpaths, preventing different JAR installation paths across machines from unnecessarily breaking reusability.

## 6. Optional inputs, file collections, and nested properties

Not every input is required to be present. An optional property can be declared with `@Optional` combined with an appropriate input annotation.

Example:

```groovy
abstract class OptionalConfigTask extends DefaultTask {
    @InputFile
    @Optional
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getConfigFile()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void runTask() {
        // Handle the case where configFile is not provided.
    }
}
```

`@Optional` tells Gradle that the input may not be set. The task action must handle that case; the annotation does not automatically provide a default value.

For multiple files, use `@InputFiles`. If the task requires an existing directory, use `@InputDirectory`. If the file set can be empty and you want the task skipped when there are no sources, consider `@SkipWhenEmpty`.

Example of declaring multiple files:

```groovy
abstract class MergeReportsTask extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getReportFiles()

    @OutputFile
    abstract RegularFileProperty getMergedReport()
}
```

For structured input groups, `@Nested` allows Gradle to snapshot the input properties inside an object. This is useful when a task accepts a complex configuration containing multiple values, though each child property still needs to be annotated with its proper input type.

## 7. Outputs must be declared and owned by the task

Gradle uses outputs to determine whether a task can be skipped or needs to regenerate data. If a task creates a file without declaring it as an output, Gradle has no explicit contract to verify whether that file is still valid.

A task with inputs but no declared outputs generally cannot be marked up-to-date based on output state; the task will re-execute when requested (barring other skip conditions). Therefore, tasks that write files should declare the corresponding output file/directory.

### 7.1. Deleted or modified outputs

Suppose on the previous run a task created `build/generated/result.json`. Before the next build:

- If the file is deleted, Gradle sees the output is missing and runs the task to recreate it.
- If the file is manually edited, the output snapshot differs and the task reruns.
- If inputs change, the task reruns even if the output still exists.
- If both inputs and outputs are unchanged, the task can be `UP-TO-DATE`.

This holds true only when outputs are accurately declared and the task genuinely owns them.

### 7.2. Do not let multiple tasks own the same output

If two tasks write to the same file or declare the same output directory, Gradle cannot easily determine ownership and correctness of each result. Builds may experience race conditions, overwritten outputs, or unreliable up-to-date checking.

Every output should have one clear producer. If multiple tasks need to update a shared artifact, organize them into a pipeline: an earlier task produces its own intermediate file, and a later task aggregates them into the final output.

### 7.3. Output directories and stale files

When a task creates multiple files in an output directory, you must explicitly decide how to handle files that are no longer produced in a new run. A task that only copies new files without removing old ones can leave stale artifacts behind. For tasks processing incrementally, you must handle `REMOVED` file changes as well or clean outputs when a full rebuild is needed.

## 8. Task outcomes: `UP-TO-DATE`, `FROM-CACHE`, and other statuses

Common task statuses shown in the terminal have distinct meanings:

| Status | Meaning |
|---|---|
| `SUCCESS` | The task executed and completed successfully. |
| `UP-TO-DATE` | Gradle determined inputs did not change and previous outputs remain valid, so it skipped the action. |
| `FROM-CACHE` | Gradle retrieved matching outputs from the build cache instead of executing the task action. |
| `NO-SOURCE` | The task had no matching source/input files to process under its configuration. |
| `SKIPPED` | The task was skipped due to a condition or configuration, such as an unsatisfied `onlyIf`. |
| `FAILED` | Task execution or validation failed. |

Both `UP-TO-DATE` and `FROM-CACHE` can avoid executing the task action, but their mechanisms differ:

- `UP-TO-DATE` uses local task history and snapshots to determine that existing outputs are already correct.
- `FROM-CACHE` restores outputs from the build cache when the cache key matches, even if the current workspace does not yet have those outputs.

A task can be `UP-TO-DATE` without enabling the build cache. Conversely, a cacheable task can be restored from cache in a fresh workspace.

`NO-SOURCE` does not mean tests passed or all outputs were generated. It only says the task had no matching sources to process. Nor does `SKIPPED` prove that the task performed verification. When reading CI logs, inspect task outcomes rather than looking solely at the `BUILD SUCCESSFUL` line.

## 9. Distinguishing up-to-date checking from incremental execution

Up-to-date checking answers the question: "Does the task need to run this time?". If all inputs/outputs remain valid, Gradle skips the task action.

Incremental execution answers a different question: "If the task must run, can it process only the changed inputs?". An incremental task still executes, but receives the list of added, modified, or removed files to process only the delta.

Example:

- No files changed: the task can be `UP-TO-DATE`; the action does not run.
- One file in the source directory changed: the incremental task runs and processes only that file.
- Task runs for the first time or lacks state history: the task performs full processing.
- Output is deleted or the task implementation changes: the task may have to perform a full rebuild.

Gradle does not automatically make every task incremental just because inputs/outputs are declared. The task type must support incremental execution and handle file changes properly.

## 10. Writing incremental tasks with `InputChanges`

For tasks processing many files, Gradle provides `InputChanges` so the task knows which files were added, modified, or removed. Input files must be marked `@Incremental` alongside `@InputDirectory` or `@InputFiles` as appropriate.

Example of a task syncing a source file tree to an output directory:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileType
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Incremental
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.InputChanges

import java.nio.file.Files
import java.nio.file.StandardCopyOption

@CacheableTask
abstract class SyncSourceFilesTask extends DefaultTask {
    @Incremental
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSourceDirectory()

    @OutputDirectory
    abstract DirectoryProperty getDestinationDirectory()

    @TaskAction
    void sync(InputChanges changes) {
        File sourceRoot = sourceDirectory.get().asFile
        File destinationRoot = destinationDirectory.get().asFile

        if (!changes.incremental) {
            destinationRoot.deleteDir()
        }
        destinationRoot.mkdirs()

        changes.getFileChanges(sourceDirectory).each { change ->
            if (change.fileType != FileType.FILE) {
                return
            }

            File target = new File(destinationRoot, change.normalizedPath)

            if (change.changeType == ChangeType.REMOVED) {
                Files.deleteIfExists(target.toPath())
            } else {
                File source = new File(sourceRoot, change.normalizedPath)
                target.parentFile.mkdirs()
                Files.copy(
                    source.toPath(),
                    target.toPath(),
                    StandardCopyOption.REPLACE_EXISTING
                )
            }
        }
    }
}

tasks.register('syncSourceFiles', SyncSourceFilesTask) {
    sourceDirectory.set(layout.projectDirectory.dir('src/data'))
    destinationDirectory.set(layout.buildDirectory.dir('synced/data'))
}
```

The example demonstrates the core principles:

1. `@Incremental` marks the directory input as capable of providing file changes.
2. `@PathSensitive(RELATIVE)` preserves the relative structure of files in the source tree.
3. `@OutputDirectory` defines where the task owns the synchronized files.
4. When `changes.incremental` is `false`, the task cleans the output and reprocesses all inputs.
5. When changes occur, the task handles `ADDED`, `MODIFIED`, and `REMOVED` accordingly.

In a non-incremental run, Gradle may provide the current files as files needing reprocessing. Because the output has been cleaned, the task can regenerate all content. In an incremental run, the task must delete corresponding outputs when inputs are removed so stale files are not left behind.

The example uses `File.deleteDir()` to make output deletion clear inside the task action without needing to access `Project` during the execution phase. For long-lived task types, continue preferring appropriate filesystem APIs/services and avoid storing or accessing unnecessary project state during the execution phase.

## 11. `@SkipWhenEmpty` and tasks with no sources

Some tasks only make sense when input files exist. You can annotate an input file collection or input directory with `@SkipWhenEmpty` so Gradle skips the task when there are no matching files.

Example:

```groovy
abstract class GenerateDocsTask extends DefaultTask {
    @SkipWhenEmpty
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

    @OutputDirectory
    abstract DirectoryProperty getOutputDirectory()
}
```

When the collection is empty, the task can be marked `NO-SOURCE`. This is useful for compilation or generation tasks when a source set has no matching files.

`@SkipWhenEmpty` differs from `onlyIf`:

- `@SkipWhenEmpty` is based on whether the input file set has content to process.
- `onlyIf` skips a task based on an arbitrary logical condition.

Do not use `onlyIf` to hide an undeclared input. If an environment variable or property affects whether the task needs to run, model the condition and inputs explicitly.

## 12. `@Internal`, `@LocalState`, and data excluded from fingerprinting

Task properties must be classified properly:

- `@Input`/`@InputFile`/`@InputFiles`/... participate in determining input state.
- `@OutputFile`/`@OutputDirectory`/... define outputs produced by the task.
- `@Internal` indicates that a property is not an input/output tracked by Gradle.
- `@LocalState` describes local state data that the task may use, but which is not a cacheable output shareable via the build cache.

If a value is annotated with `@Internal` yet actually affects the output, Gradle will exclude it from the fingerprint. The task may be marked `UP-TO-DATE` even when the result needs to change. Use `@Internal` only for information that does not affect modeled results.

`@LocalState` is appropriate for intermediate data or local state that helps a task run more efficiently but can be regenerated when needed. Do not use local state as a final product that downstream consumers need to read; that product must be declared as an output.

## 13. Side-effecting tasks must not be skipped improperly

A task might send HTTP requests, upload artifacts, update a database, or deploy an application. If Gradle only sees an unchanged marker output file, the task might become `UP-TO-DATE` even though the external system's state has changed.

For example, a publish task might write a `published.txt` file after uploading. Next time, Gradle sees that file intact and skips the task, while the artifact on the server may have been deleted or needs to be republished.

For side-effecting tasks:

- Do not declare fake outputs to make the task appear up-to-date.
- Do not mark the task cacheable if restoring outputs does not reproduce the side effect.
- Model external state as inputs when it can be deterministically identified and controlled.
- If the task must execute on every invocation, you can use an appropriate up-to-date condition, such as `outputs.upToDateWhen { false }`.
- Design external operations with idempotency, retries, and proper logging.

Example forcing a task to always run:

```groovy
tasks.register('publishExternalArtifact') {
    outputs.upToDateWhen { false }

    doLast {
        // Perform publish to the external system.
    }
}
```

This is an intentional choice for tasks that must run every time. Do not use `outputs.upToDateWhen { false }` as a generic fix for tasks with broken input/output declarations; it forfeits the benefits of up-to-date checking and masks modeling errors.

## 14. Build cache vs. up-to-date checking

Both mechanisms reduce work, but they address different scenarios.

| Mechanism | Typical condition | Result |
|---|---|---|
| Up-to-date checking | The task already ran in the workspace and current inputs/outputs match the previous state. | Skips task action, keeps existing outputs. |
| Build cache | Task is cacheable, cache key matches, and outputs exist in the cache. | Restores outputs from cache. |
| Incremental execution | Task supports `InputChanges` and only part of the input files changed. | Runs task action, processing only the changed portion. |

A cacheable task requires deterministic outputs reproducible from its declared inputs. `@CacheableTask` is the annotation used for cacheable custom task types. Not every task should be cached; tasks depending on the current time, random values, machine state, or external systems without full declarations will produce unreliable results.

You can enable the build cache at runtime:

```bash
./gradlew build --build-cache
```

Or configure it in `gradle.properties`:

```properties
org.gradle.caching=true
```

The build cache does not replace input/output declarations. Cache keys are trustworthy only when the task fully describes all factors affecting the result.

## 15. Observing task outcomes and verifying declarations

When you want to understand why a task ran or was skipped, use logs and task outcomes.

Run a task with detailed logging:

```bash
./gradlew normalizeText --info
```

Gradle generally explains whether the task executed or was `UP-TO-DATE`, and in many cases indicates which input/output caused the task to rerun.

Force a task to rerun even if its previous state is still valid:

```bash
./gradlew normalizeText --rerun-tasks
```

`--rerun-tasks` is useful for comparing against a fresh execution, but it does not fix broken input/output declarations. Nor does it automatically pull producers into the task graph that are not wired by dependencies.

Inspect the task graph without executing actions:

```bash
./gradlew build --dry-run
```

`--dry-run` shows which tasks are scheduled to run; it does not verify file contents or actual up-to-date outcomes.

Questions to ask when investigating:

- Does the task declare every file, property, and classpath affecting the result?
- Are outputs declared and do they match the exact location the task writes to?
- Does the task read environment variables or external files that Gradle does not know about?
- Does path sensitivity match how the task uses files?
- Were any outputs modified or deleted after the previous run?
- Is another task writing to the same outputs?
- Does the task have external side effects that up-to-date checking cannot observe?
- If it is an incremental task, does it handle both removed files and full rebuild cases?

## 16. Common modeling mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not declaring a configuration file that is read | Task can be `UP-TO-DATE` even when config changes. | Declare config as an input file. |
| Not declaring mode/profile values | Property changes do not make the task rerun. | Expose the value via `inputs.property` or `@Input`. |
| Not declaring an output file | Gradle has no output to verify validity. | Declare `outputs.file` or `@OutputFile`. |
| Declaring outputs at the wrong path | Task writes files elsewhere than where Gradle tracks. | Use the same provider for output declaration and task action. |
| Using `@Internal` for a value affecting outputs | Value changes do not change the fingerprint. | Use an appropriate input annotation. |
| Inappropriate path sensitivity | Build reruns unnecessarily or skips when meaningful paths change. | Choose `ABSOLUTE`, `RELATIVE`, `NAME_ONLY`, or `NONE` by semantics. |
| Multiple tasks writing the same output | Race conditions and unclear up-to-date state. | Each output must have one owning producer. |
| Incremental task not handling `REMOVED` | Files removed from inputs remain in outputs. | Delete corresponding outputs or do a full rebuild. |
| Publish task using a fake marker output | Gradle may skip publish even when external systems changed. | Separate side effects or force execution via explicit policy. |
| Confusing `UP-TO-DATE` with `FROM-CACHE` | Misreading why a task action did not run. | Check task outcomes and build cache configuration. |

## 17. Workflow for designing a safely skippable task

When writing a new task or improving an existing one, you can follow this sequence:

1. List all data the task reads: files, directories, properties, classpaths, and environment values.
2. Determine which data actually alters the outputs.
3. Declare inputs using appropriate properties/APIs and choose the right path sensitivity.
4. Identify the files or directories owned by the task and declare outputs.
5. Ensure the task action writes only to declared outputs and that multiple tasks do not contend over the same output.
6. If processing many files, consider incremental execution with `InputChanges` and handle `ADDED`, `MODIFIED`, and `REMOVED`.
7. If there are no sources, use `@SkipWhenEmpty` where appropriate; if there are side effects, design an explicit execution policy.
8. Mark the task cacheable only when results are reproducible from the complete set of inputs.
9. Run the task twice to observe execution on the first run and `UP-TO-DATE` on the second.
10. Change each input and output one by one to confirm the task re-executes at the right times.

## 18. Example of verifying up-to-date behavior

With the `normalizeText` task from earlier, you can observe these cases:

| Action | Expected result |
|---|---|
| First run | Task executes and creates outputs. |
| Rerun with no changes | Task can be `UP-TO-DATE`. |
| Edit contents of `src/data/input.txt` | Task re-executes. |
| Change property `normalizeMode` | Task re-executes. |
| Delete output `build/generated/normalized.txt` | Task re-executes to create output. |
| Manually edit output | Task re-executes to restore output from inputs. |
| Run in a fresh workspace with a matching cache | Task can be `FROM-CACHE` if marked cacheable and cache hits. |

To observe:

```bash
./gradlew normalizeText --info
./gradlew normalizeText --info
```

After the first run, the second run with unchanged inputs/outputs normally shows `UP-TO-DATE`. If the task always runs, check whether outputs are declared, whether any input changes on every run, whether the task is configured with `outputs.upToDateWhen { false }`, and whether the task has side effects preventing skipping.

## 19. Principles to remember

- Up-to-date checking is accurate only when a task fully declares its inputs and outputs.
- Inputs include files, directories, properties, classpaths, and any value affecting the result.
- Outputs must be genuine products owned by the task, written to the exact declared location.
- Gradle compares snapshots/fingerprints of task state; it does not rely solely on timestamps.
- `UP-TO-DATE` differs from `FROM-CACHE`, `NO-SOURCE`, and `SKIPPED`.
- Incremental execution differs from up-to-date checking: an incremental task still runs, but processes only changed files.
- Incremental tasks must handle added, modified, and removed files as well as full rebuilds.
- `@Internal` must not be used for values that affect outputs.
- External side effects require their own policy; do not let fake outputs cause Gradle to skip necessary operations.
- Enable build caching only for tasks with deterministic results from fully declared inputs.

Gradle can safely skip a task when it knows what data determines the result and can verify that previous outputs remain valid. Input/output declarations are the contract between the task and the build engine: complete inputs enable change detection, and clear outputs verify that existing results are still usable. When partial processing of changed files is needed, `InputChanges` adds incremental execution capability. Properly distinguishing up-to-date checking, incremental execution, and the build cache keeps builds fast while preserving reliable results.
