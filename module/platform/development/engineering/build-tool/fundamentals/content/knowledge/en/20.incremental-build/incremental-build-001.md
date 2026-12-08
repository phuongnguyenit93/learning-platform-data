# Full builds and incremental builds

Gradle avoids repeating work that has already been completed and still has valid results. When running a build command, Gradle constructs a task graph, inspects the inputs and outputs of each task, and then decides which tasks need to execute, which are already up-to-date, and which can have their results restored from the build cache.

A full build is usually a build from a clean state, commonly invoked with:

~~~bash
./gradlew clean build
~~~

An incremental build leverages previous build history and outputs:

~~~bash
./gradlew build
~~~

The two ways of running serve different purposes. A clean build helps verify the process of producing outputs from scratch; an incremental build makes the development feedback loop faster when only a portion of the inputs changes.

## 1. The build task and the task graph

The build task is a lifecycle task that aggregates the required work, typically including verification and packaging. It does not mean every task in the project must execute its action on every run.

Example of a simplified task graph:

~~~text
build
├── check
│   └── test
│       ├── compileTestJava
│       └── processTestResources
└── assemble
    └── jar
        └── classes
            ├── compileJava
            └── processResources
~~~

Gradle selects tasks from the requested invocation and dependency relationships. A task not included in the graph will not run, even if it is declared in the build script.

Inspect the execution plan without running task actions:

~~~bash
./gradlew build --dry-run --console=plain
~~~

In a dry run, tasks are listed with the SKIPPED status because actions are not executed in preview mode. This is not proof that a task will be UP-TO-DATE in an actual run.

## 2. Full builds

The command:

~~~bash
./gradlew clean build
~~~

runs the clean task before build. The clean task typically deletes the project's build directory, including compiled classes, processed resources, reports, and artifacts generated in the previous run.

Gradle then executes the necessary tasks to recreate the outputs. This approach is useful when:

- Verifying that the project builds from a state with no local outputs.
- Suspecting that stale outputs do not reflect the current source.
- Changing plugins or build configuration.
- Verifying the build process before a release.
- Investigating failures that only occur when regenerating artifacts.

A clean build does not delete every Gradle cache. Downloaded dependencies, Gradle User Home, the daemon, the configuration cache, and the build cache may still remain. If the build cache is enabled, Gradle can restore outputs from cache after clean.

Therefore, a clean build does not necessarily mean every task action runs again.

## 3. Incremental builds

Common command:

~~~bash
./gradlew build
~~~

Gradle checks the status of tasks based on inputs, outputs, and execution history. If a task has no relevant changes and its outputs are still valid, the task can be marked UP-TO-DATE.

Example:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources UP-TO-DATE
> Task :classes UP-TO-DATE
> Task :test UP-TO-DATE
> Task :jar UP-TO-DATE

BUILD SUCCESSFUL
~~~

The tasks are still part of the graph. Gradle inspected them and concluded their actions do not need to run.

If only a single Java file changes, compileJava may rerun and downstream tasks are evaluated based on the new outputs. The resource-processing task may remain UP-TO-DATE if resources did not change.

## 4. Up-to-date checking

Gradle tracks task inputs and outputs. When inputs have not changed and local outputs remain valid, the task can be skipped.

A Java compilation task may depend on:

- Source files in the source set.
- The compile classpath.
- Compiler options.
- The compiler or task implementation.
- Other properties that affect the result.

If the relevant factors have not changed, Gradle can reuse the existing outputs.

For this mechanism to be reliable, a task must fully declare the data it reads and produces. If a task reads a file without declaring it as an input, Gradle may fail to detect when the file changes. Conversely, if inputs are declared too broadly or unstably, the task may rerun even when changes do not affect the result.

A task without declared outputs typically cannot be considered up-to-date in the usual way. You should not declare dummy outputs just to make a task get skipped.

## 5. Declaring inputs and outputs for custom tasks

Gradle provides annotations to describe the data a task uses and produces.

| Annotation | Meaning |
|---|---|
| @Input | A single value such as a string, number, or boolean |
| @InputFile | A single input file |
| @InputFiles | A collection of input files |
| @InputDirectory | An input directory |
| @OutputFile | An output file |
| @OutputDirectory | An output directory |
| @Nested | A nested object whose properties are tracked |
| @Internal | A property not used for input/output fingerprinting |
| @LocalState | Local task state, not a shared output like the build cache |

Example of a task that generates a file from a value:

~~~kotlin
abstract class GenerateGreeting : DefaultTask() {
    @get:Input
    abstract val greeting: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(greeting.get())
        }
    }
}
~~~

Registering the task:

~~~kotlin
tasks.register<GenerateGreeting>("generateGreeting") {
    greeting.set("Hello Gradle")
    outputFile.set(layout.buildDirectory.file("generated/greeting.txt"))
}
~~~

Gradle knows the task reads the greeting property and produces the output file. If the value and output do not change, the task can be marked up-to-date.

Custom tasks in real-world projects should be placed in build logic or an appropriate convention plugin, rather than putting extensive logic directly in the build script.

## 6. Incremental tasks and InputChanges

Up-to-date checking can skip an entire task when nothing has changed. However, if a few inputs change, the task still needs to run. An **incremental task** can individually process only the added, modified, or removed files.

Suppose a task converts text files to uppercase files:

~~~text
src/text/
├── a.txt
├── b.txt
└── c.txt
~~~

Outputs:

~~~text
build/processed/
├── a.txt.upper
├── b.txt.upper
└── c.txt.upper
~~~

If only b.txt changes, the task can reprocess only that file. If c.txt is deleted, the task must delete the corresponding c.txt.upper output.

Gradle provides InputChanges. Input files or directories must be marked Incremental and given an appropriate path sensitivity.

Illustrative Kotlin task example, placed in build logic or a convention plugin:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Incremental
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.InputChanges

@CacheableTask
abstract class ProcessTextFiles : DefaultTask() {
    @get:InputDirectory
    @get:Incremental
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceDirectory: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun process(changes: InputChanges) {
        val outputRoot = outputDirectory.get().asFile

        if (!changes.isIncremental) {
            outputRoot.deleteRecursively()
        }

        val sourceTree = sourceDirectory.get().asFileTree

        changes.getFileChanges(sourceTree).forEach { change ->
            val output = outputRoot.resolve(change.normalizedPath + ".upper")

            when (change.changeType) {
                ChangeType.REMOVED -> output.delete()
                else -> {
                    output.parentFile.mkdirs()
                    output.writeText(change.file.readText().uppercase())
                }
            }
        }
    }
}
~~~

Registering the task:

~~~kotlin
tasks.register<ProcessTextFiles>("processTextFiles") {
    sourceDirectory.set(layout.projectDirectory.dir("src/text"))
    outputDirectory.set(layout.buildDirectory.dir("processed"))
}
~~~

In this example:

- @InputDirectory declares the source directory.
- @Incremental indicates that the task can receive a list of changes.
- @PathSensitive(PathSensitivity.RELATIVE) evaluates paths relative to the input root.
- @OutputDirectory declares the output directory.
- InputChanges provides the files that were added, modified, or removed.
- A deleted file must trigger deletion of its corresponding output.
- When there is no valid incremental history, the task deletes old outputs and reprocesses all current inputs.

This is an API illustration example. Real-world tasks need to handle I/O errors, encoding, output naming, conflicting file paths, and specific input types.

Change types:

| ChangeType | Meaning | Action typically required |
|---|---|---|
| ADDED | New file | Create the corresponding output |
| MODIFIED | Modified file | Update the corresponding output |
| REMOVED | Deleted file | Delete the corresponding old output |

If a task ignores REMOVED, stale outputs may remain and cause the artifact to contain data that no longer exists in source.

## 7. Incremental Java compilation

The Gradle Java plugin supports incremental compilation. When source changes, Gradle can analyze relationships between classes to limit the scope of recompilation.

Example:

~~~text
src/main/java/
├── com/example/model/Customer.java
├── com/example/service/CustomerService.java
└── com/example/app/Main.java
~~~

If only the body of a method in Customer changes without altering its public API, the compiler may only need to recompile the changed class.

If a public method or type that other classes depend on changes, the recompilation scope may expand to the affected sources.

Do not assume every single-file edit compiles strictly one file. Gradle may need to recompile multiple classes when changes affect the ABI or dependency analysis.

Some reasons compileJava reruns:

- Java source changes.
- Compile classpath changes.
- Compiler options or toolchain changes.
- Annotation processors or processor path changes.
- Other declared task inputs change.
- Outputs are deleted or become invalid.
- No suitable task history exists.

If only resources change, the resource-processing task may rerun while compileJava remains up-to-date.

## 8. Build cache

The build cache lets Gradle store task outputs keyed by inputs and task implementation. When another build has the same cache key and valid outputs, Gradle can restore the outputs instead of executing the action.

Example:

~~~text
> Task :compileJava FROM-CACHE
> Task :processResources UP-TO-DATE
> Task :jar
~~~

**FROM-CACHE** means Gradle restored the outputs from the build cache. **UP-TO-DATE** means local outputs are already valid. Both avoid running the task action, but the source of the result differs.

Enable the build cache via the command line:

~~~bash
./gradlew build --build-cache
~~~

Or in gradle.properties:

~~~properties
org.gradle.caching=true
~~~

The build cache can be local or remote. A local cache is useful across builds on the same machine. A remote cache lets developer machines and CI share outputs produced by compatible builds.

A task should only be cached when the same inputs and implementation always produce equivalent outputs. Do not cache tasks that depend on undeclared data such as the current time, untracked environment variables, remote service state, random values, or local machine information.

For custom tasks, @CacheableTask indicates the task can use the build cache. If a task has side effects or non-deterministic outputs, do not attach this annotation just to speed up builds.

## 9. Differences between up-to-date checking and the build cache

| Mechanism | Condition | Result |
|---|---|---|
| Up-to-date checking | Local outputs remain valid and inputs have not changed | Skips action, reuses existing outputs |
| Build cache | Cache has outputs for the corresponding key | Restores outputs from cache |
| Incremental task action | Task needs to run and supports InputChanges | Processes only the changed inputs |
| Non-incremental task | Task needs to run and does not support partial processing | Re-executes action per task logic |

Example:

1. On the first run, Gradle runs compileJava and may store outputs in the cache.
2. On the next run in the same workspace, if inputs/outputs have not changed, compileJava can be UP-TO-DATE.
3. If local outputs are deleted but the cache has matching results, the task can be FROM-CACHE.
4. If inputs change, the cache key changes; Gradle runs the task or looks up cached outputs matching the new inputs.
5. If the task is incremental, the action may process only the changed files.

## 10. Configuration cache

The configuration cache stores the build configuration result so subsequent runs can reduce configuration work.

Enable via the command line:

~~~bash
./gradlew build --configuration-cache
~~~

Or in gradle.properties:

~~~properties
org.gradle.configuration-cache=true
~~~

The configuration cache differs from the build cache:

| Mechanism | What does it store? | Optimized phase |
|---|---|---|
| Configuration cache | Build configuration result and compatible task model | Configuration phase |
| Build cache | Outputs of cacheable tasks | Execution phase |
| Up-to-date checking | Input/output state and task history | Avoids running task actions |
| Dependency cache | Resolved/downloaded metadata and artifacts | Dependency resolution |

When the configuration cache is reused, Gradle still needs to determine the task graph and check task statuses. The configuration cache does not mean every task is skipped.

A build can use the configuration cache without enabling the build cache, or enable the build cache while the configuration cache is not yet reused.

## 11. Gradle daemon, file system watching, and parallel execution

These mechanisms also speed up builds, though they are not incremental build itself.

The **Gradle daemon** is a background JVM process that reduces JVM startup overhead and reuses the environment across Gradle invocations. The daemon does not mean task actions are automatically skipped.

**File system watching** helps Gradle monitor filesystem changes and reduces file-scanning overhead in some builds. It does not replace input/output declarations and does not automatically make tasks incremental.

The parallel option:

~~~bash
./gradlew build --parallel
~~~

allows Gradle to execute independent projects in parallel when the graph and configuration allow it. Tasks with dependency relationships still follow a valid order. Tasks sharing resources or writing to the same outputs must be carefully designed to avoid race conditions.

## 12. Why does a task rerun even though sources did not change?

If a task repeatedly reruns, look for why inputs or outputs are changing.

Common cases:

- The task reads a file that has not been declared as an input.
- The task writes outputs outside its declared output directory.
- Outputs were deleted by another task or by the user.
- Inputs contain a timestamp or value that changes on every build.
- The classpath or compiler options changed.
- The plugin or task implementation changed.
- The task does not declare outputs.
- The task has side effects not described in its inputs/outputs.
- The task is configured to always rerun under its own condition.

Run with detailed logging:

~~~bash
./gradlew build --info --console=plain
~~~

For a specific task:

~~~bash
./gradlew :app:compileJava --info --console=plain
~~~

Logs help identify which input property changed, whether outputs are missing, or whether the task lacks history.

## 13. Why does a task not run even though a file changed?

This case usually indicates that inputs were not declared properly or the change lies outside the scope tracked by the task.

For example, a custom task reads a configuration file via a hard-coded path without declaring that file as an input. Gradle does not know the file's contents affect the result, so it may consider the task still up-to-date.

How to fix:

1. Identify every file, property, and environment value that affects the result.
2. Declare them as inputs using appropriate annotations or task APIs.
3. Ensure outputs are accurately declared.
4. Avoid reading files outside the project without describing the dependency.
5. Rerun the task and observe its status.

If a task needs to read an environment variable, expose that value as an input property instead of accessing it directly inside the task action. When the value changes, Gradle has the data needed to recompute task status.

## 14. Path sensitivity and cache reusability

For file inputs, Gradle needs to know whether paths are part of the result.

Some options:

- **ABSOLUTE:** considers the absolute path; two different workspaces can produce different fingerprints.
- **RELATIVE:** considers the path relative to the input root; suitable when structure is identical but checkout paths differ.
- **NAME_ONLY:** considers only the file name.
- **NONE:** ignores the path and considers only content according to the appropriate semantics.

Example:

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

Choose path sensitivity based on whether paths affect the result. Do not choose NONE just to increase cache hits if the task actually needs to distinguish file locations.

Appropriate path sensitivity can enable cached outputs to be reused across machines with different workspace paths, provided the remaining inputs and environment are compatible.

## 15. What changes can cause a task to rerun?

| Change | Tasks that may be affected |
|---|---|
| Editing a Java file | compileJava and tasks depending on compile outputs |
| Editing a resource file | processResources and packaging tasks |
| Editing a test file | compileTestJava, test |
| Changing a dependency version | Tasks using the relevant compile/runtime classpath |
| Changing compiler options | Corresponding compilation tasks |
| Changing a config file declared as an input | Tasks reading that config |
| Deleting build outputs | Tasks producing those outputs |
| Changing task implementation or plugin | Related tasks and cache keys |
| Editing a file not in a task's inputs | That task may not need to rerun |

Gradle does not necessarily rerun the entire build when one file changes. Only tasks with direct or indirect dependencies on the affected inputs need to be re-evaluated.

## 16. clean, rerun-tasks, and no-build-cache

These options have different effects.

**clean**:

~~~bash
./gradlew clean build
~~~

Deletes build outputs via the clean task, then runs the build. Caches in Gradle User Home are not necessarily deleted. If the build cache is enabled, Gradle can restore matching outputs.

**rerun-tasks**:

~~~bash
./gradlew build --rerun-tasks
~~~

Requests Gradle to re-execute tasks instead of relying on normal up-to-date status.

**no-build-cache**:

~~~bash
./gradlew build --no-build-cache
~~~

Disables using the build cache for this run.

If the goal is to delete project outputs, force tasks to rerun, and avoid pulling outputs from the build cache:

~~~bash
./gradlew clean build --rerun-tasks --no-build-cache
~~~

This command still does not delete the dependency cache or the entire Gradle User Home. Nor does it mean clearing the configuration cache. If you want to test build configuration from scratch, you can disable the configuration cache separately:

~~~bash
./gradlew clean build --rerun-tasks --no-build-cache --no-configuration-cache
~~~

Do not use these options for every daily build. They are useful for diagnosis or verification; normal incremental builds should leverage optimization mechanisms.

## 17. Dependency cache vs. build cache

Gradle can store downloaded dependency metadata and artifacts so it does not have to query repositories or re-download JARs every time.

This is the dependency cache, which differs from the build cache:

- The dependency cache holds metadata and artifacts from repositories.
- The build cache holds reusable task outputs.
- The configuration cache holds build configuration results.
- Task history and snapshots support up-to-date checking.

If you suspect dependency metadata is stale, you can use:

~~~bash
./gradlew build --refresh-dependencies
~~~

This option asks Gradle to recheck dependency information. It does not mean every artifact is guaranteed to be fully re-downloaded; Gradle can use metadata and checksums to determine whether artifacts are still valid.

Deleting the dependency cache is not the standard way to force tasks to rerun.

## 18. Best practices for reliable incremental builds

- Fully declare inputs and outputs of custom tasks.
- Keep tasks deterministic: identical inputs should produce equivalent outputs.
- Do not write files outside declared outputs.
- Use lazy configuration and tasks.register where appropriate.
- Mark tasks as cacheable only when it is safe to share outputs.
- Properly handle deleted files in incremental tasks.
- Do not rely on undeclared task ordering.
- Test both incremental builds and clean builds in CI.
- Avoid putting timestamps, random values, or local machine paths into outputs unless genuinely required.
- Isolate shared resources before enabling parallel execution.

Lazy task registration helps Gradle avoid configuring unnecessary tasks, but it does not automatically make task actions incremental.

Tasks with side effects such as sending emails or updating external systems should not be cached like pure file-generating tasks. When possible, separate deterministic artifact generation steps from side-effecting release steps.

## 19. Example of an incremental build lifecycle

Suppose a Java project has three main tasks:

- compileJava: compiles Java source.
- processResources: copies and processes resources.
- jar: packages main outputs.

### First run

~~~bash
./gradlew build
~~~

Gradle has no valid outputs or history yet, so the required tasks are executed:

~~~text
> Task :compileJava
> Task :processResources
> Task :classes
> Task :jar
> Task :test
> Task :check
> Task :build

BUILD SUCCESSFUL
~~~

### Second run, with no changes

~~~bash
./gradlew build
~~~

Tasks can be UP-TO-DATE:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources UP-TO-DATE
> Task :classes UP-TO-DATE
> Task :jar UP-TO-DATE
> Task :test UP-TO-DATE
> Task :check UP-TO-DATE
> Task :build

BUILD SUCCESSFUL
~~~

A lifecycle task like build may not have its own action, so output does not necessarily show the same status as file-producing tasks.

### Third run, modifying only one Java file

Gradle detects the source change. compileJava needs to run; downstream tasks such as classes, jar, or test are evaluated based on the new outputs.

~~~text
> Task :compileJava
> Task :processResources UP-TO-DATE
> Task :classes
> Task :jar
> Task :test
> Task :check
> Task :build

BUILD SUCCESSFUL
~~~

This is an illustrative example. Actual statuses depend on the type of change, dependencies, task implementation, cache, and output files.

### Fourth run, modifying only a resource

The compileJava task can remain UP-TO-DATE, while processResources and related packaging tasks rerun.

This shows that Gradle does not merely check a single global flag for the entire build. Each task has its own inputs/outputs and dependencies.

## 20. Reading task outcomes when investigating builds

| Outcome | Meaning |
|---|---|
| No special suffix | Task action was executed |
| **UP-TO-DATE** | Local inputs and outputs remain valid; no need to run action |
| **FROM-CACHE** | Outputs were restored from the build cache |
| **NO-SOURCE** | Task was selected but has no matching source files to process |
| **SKIPPED** | Task was selected but its action was skipped, e.g., an onlyIf condition was not met |
| **FAILED** | Task execution failed |

Distinguish tasks not selected from tasks selected whose actions did not run:

- If a task is not in the graph, Gradle did not require it for the current command.
- If a task is UP-TO-DATE, Gradle checked it and kept existing outputs.
- If a task is FROM-CACHE, Gradle retrieved matching outputs from the cache.
- If a task is SKIPPED, the task is in the graph but its action was not executed due to a condition.
- If a task is NO-SOURCE, the task has no matching source files.

When reading logs, identify the exact status rather than concluding that every task that did not execute an action was skipped for the same reason.

## 21. Workflow for diagnosing slow builds or broken incremental behavior

You can investigate in sequence:

1. Run only the slow task; avoid invoking the full build if unnecessary.
2. Use --info --console=plain to see which tasks rerun and why.
3. Inspect the task graph with --dry-run if it is unclear which tasks are selected.
4. Check task inputs/outputs and identify which files or properties changed.
5. Check whether custom tasks declare all inputs/outputs.
6. Check whether outputs are modified or deleted by another task or an external script outside Gradle.
7. Determine whether the task supports incremental actions or only up-to-date checking.
8. Check whether the build cache is enabled and whether the task is cacheable.
9. Check the configuration cache separately if configuration time dominates the build.
10. Compare incremental builds with clean builds to catch stale outputs or missing metadata.
11. Run tests in CI from a clean workspace when verifying reproducibility.

Useful commands:

~~~bash
# View selected tasks
./gradlew build --dry-run --console=plain

# View reasons tasks rerun
./gradlew build --info --console=plain

# Enable build cache
./gradlew build --build-cache

# View runtime dependencies
./gradlew dependencies --configuration runtimeClasspath

# Clean build, force rerun, and disable build cache
./gradlew clean build --rerun-tasks --no-build-cache
~~~

If a build is slow primarily in the configuration phase, examine the configuration cache and plugin setup. If it is slow in the execution phase, examine task inputs/outputs, the build cache, incremental task actions, and parallel execution potential.

## 22. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Every build reruns compileJava | Source, classpath, or compiler options changed; missing output; no history | Use --info and inspect inputs/outputs |
| Custom task reruns despite unchanged files | Missing input/output declarations or unstable inputs | Use appropriate annotations and properties |
| Deleted file still leaves output behind | Incremental task does not handle ChangeType.REMOVED | Delete corresponding output when receiving REMOVED change |
| Clean build still shows FROM-CACHE | Build cache is enabled and has matching outputs | Use --no-build-cache if real action execution is needed |
| Build cache has no effect | Task is not cacheable, inputs/outputs incomplete, or keys differ | Check cache configuration and task annotations |
| Task skipped even though it needed to run | Undeclared input or stale output treated as valid | Add missing inputs and check task history |
| Local incremental build passes but CI fails | Local workspace has stale outputs or CI lacks configuration | Run a clean build and check the CI environment |
| Configuration cache does not speed up compilation | Configuration cache reduces configuration time, not compilation/task execution | Inspect execution and build cache separately |
| Parallelization causes flaky failures | Tasks write to shared outputs or use shared resources | Declare dependencies and isolate resources and outputs |

## 23. Key principles to remember

- **build** is a lifecycle task; it does not mean every subtask must execute its action on every run.
- A **clean build** deletes project outputs and rebuilds, though the build cache can still restore outputs if enabled.
- **Incremental build** leverages task history, input/output snapshots, up-to-date checking, and caching to avoid unnecessary work.
- **UP-TO-DATE** means local outputs remain valid; **FROM-CACHE** means outputs were retrieved from the build cache.
- Incremental tasks use **InputChanges** to process added, modified, or removed files.
- Custom tasks must fully declare inputs/outputs and handle removed files for reliable results.
- Java compilation can recompile a subset of sources depending on class relationships and the kind of change.
- The build cache stores task outputs; the configuration cache stores configuration results; the dependency cache holds dependency metadata and artifacts.
- The Gradle daemon, file system watching, and parallel execution speed up builds in distinct ways.
- **--rerun-tasks**, **--no-build-cache**, **clean**, and **--no-configuration-cache** each have specific effects; use them only when diagnostic goals require them.
- Cacheable tasks must produce deterministic results from declared inputs.
- Test both incremental builds and clean builds in CI to detect stale outputs and missing dependency declarations.

Incremental builds are a key part of keeping the development loop fast in Gradle. When tasks accurately declare their inputs and outputs, Gradle can skip still-valid tasks, restore outputs from the cache, or process only changed files. Understanding these mechanisms helps teams both accelerate everyday builds and know how to regenerate all outputs when a clean build verification is required.
