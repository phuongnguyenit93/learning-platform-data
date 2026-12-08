# Declaring Inputs with @Input, @InputFile, @InputFiles, and @InputDirectory in Gradle

## 1. Lesson objectives

When writing a **custom task** in Gradle, putting code inside `@TaskAction` alone is not enough for Gradle to know **which data determines the outcome**. For example, a report-generating task may depend on a report name, a configuration file, a collection of content files, and an assets directory. Without declaring these four sources as **task inputs**, Gradle struggles to detect changes, validate inputs, reuse results, and infer dependencies with tasks that produce input data.

The four key annotations in this lesson are:

- `@Input`: a **value** affecting the result, such as a string, number, Boolean, or a suitably trackable data type.
- `@InputFile`: **a single input file**.
- `@InputFiles`: **a collection of input files/directories**.
- `@InputDirectory`: **a single input directory**.

After this lesson, you will be able to write a Kotlin DSL custom task using all four annotations, run it via the Gradle Wrapper, explain up-to-date checks, pick appropriate Property types, handle missing files/directories, understand `@PathSensitive`, `@Optional`, `@SkipWhenEmpty`, and avoid common mistakes when connecting one task's output to another task's input.

This lesson belongs to the **Custom Tasks** group in Gradle Build Tool. Examples prioritize Gradle Kotlin DSL on Gradle 8.x/9.x and writing tasks using the **Gradle Provider API**; the same principles apply to Java/Groovy task classes when annotations are placed on the corresponding getters.

## 2. What are task inputs and why declare them?

A task typically has this relationship:

~~~text
Configuration value ──┐
Single input file ────┤
File collection ──────┼──> @TaskAction ──> Output file/directory
Input directory ──────┘
~~~

Gradle uses **inputs** and **outputs** metadata to:

1. **Fingerprint** relevant data before the task runs.
2. Compare against the previous build to see whether the task can be marked `UP-TO-DATE`.
3. Validate that required inputs have values, the right file/directory types, and exist.
4. When an input is wired to an output produced by another task, **infer the task dependency**.
5. Support the build cache when the task satisfies reproducibility and caching requirements.
6. Monitor input files in continuous builds and certain build analysis tools.

**Declare completely** all inputs that actually affect outputs. If any are omitted, Gradle may mark the task `UP-TO-DATE` even though the result should change. If too much unrelated data is declared, the task may rerun unnecessarily.

A task that only declares inputs without **any Gradle-recognized outputs** is usually insufficient for standard up-to-date checking. When a task produces files/directories, declare `@OutputFile` or `@OutputDirectory` accordingly.

## 3. Comparison table of the four annotations

| Annotation | Data represented | Recommended Property type in Kotlin DSL | What Gradle checks/fingerprints |
| --- | --- | --- | --- |
| `@Input` | Values: String, Int, Boolean, enum, certain supported collection/value types | `Property<String>`, `Property<Boolean>`, `ListProperty<T>`, `MapProperty<K,V>` | Configuration values affecting results |
| `@InputFile` | A specific file | `RegularFileProperty` | Existence, file type, contents, and path per normalizer |
| `@InputFiles` | Multiple files or directories | `ConfigurableFileCollection` | File set and contents per file normalization |
| `@InputDirectory` | A single directory | `DirectoryProperty` | Directory existence and contents inside |

Types such as `Property`, `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection` are managed by Gradle to support **lazy configuration**. For Kotlin tasks, annotations are usually placed on the **getter** using `@get:Input`, `@get:InputFile`, etc.

Data types must also match their semantics:

- A `String` containing `"fixtures/config.txt"` remains a **string value** if marked `@Input`; it does not cause Gradle to fingerprint the contents of the file at that path.
- A `RegularFileProperty` must be marked `@InputFile` if it is an input file; do not use `@Input` to pretend a file is just a scalar value.
- `@InputDirectory` requires a **directory**; supplying a path pointing to a file causes a validation error.
- `@InputFiles` permits an empty collection if no extra skip rule is applied; to skip a task when no sources exist, see `@SkipWhenEmpty` later.

## 4. Kotlin DSL custom task declaration template

Skeleton following the Gradle API:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputFile

abstract class ExampleTask : DefaultTask() {
    @get:Input
    abstract val mode: Property<String>

    @get:InputFile
    abstract val configFile: RegularFileProperty

    @get:InputFiles
    abstract val sourceFiles: ConfigurableFileCollection

    @get:InputDirectory
    abstract val assetsDir: DirectoryProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty
}
~~~

This is a **skeleton describing Properties**, lacking `@TaskAction` or task registration, so it does not produce results on its own. `@OutputFile` appears to complete the inputs → output relationship; the lesson's focus remains the four input annotations.

In Kotlin, `@get:Input` places the annotation on the property's getter (where Gradle reads metadata). In Java/Groovy task classes, annotations are typically placed on the getter methods `getMode()`, `getConfigFile()`, etc.

## 5. Complete hands-on example: a task using all four input types

The following example creates a report file from four sources:

1. `title` is an `@Input` string.
2. `templateFile` is an `@InputFile` file.
3. `fragments` is an `@InputFiles` file collection.
4. `assetsDir` is an `@InputDirectory` directory.

The task writes **one output file** so changes and up-to-date checks can be observed.

### 5.1. Preparing directories and input files

Assume a Kotlin DSL project already containing the Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/...`). Create the structure:

~~~text
input-annotations-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── fixtures/
│   ├── template.txt
│   ├── snippets/
│   │   ├── a.txt
│   │   └── b.txt
│   └── assets/
│       └── icon.txt
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/...
~~~

Write the contents of each file as follows:

**fixtures/template.txt**

~~~text
Header
~~~

**fixtures/snippets/a.txt**

~~~text
Alpha
~~~

**fixtures/snippets/b.txt**

~~~text
Beta
~~~

**fixtures/assets/icon.txt**

~~~text
ICON
~~~

The file `fixtures/assets/icon.txt` here is a text file illustrating resource content; an actual image is not required. You can create the directories and files via an IDE/editor or suitable terminal tools. Keep `fixtures/assets` present, as it is a required `@InputDirectory`.

### 5.2. settings.gradle.kts

~~~kotlin
rootProject.name = "input-annotations-demo"
~~~

### 5.3. build.gradle.kts — complete program

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    base
}

abstract class BuildSampleReport : DefaultTask() {
    // Configuration value affecting the result.
    @get:Input
    abstract val title: Property<String>

    // Single file; only file content matters.
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val templateFile: RegularFileProperty

    // Multiple files in the snippets directory.
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val fragments: ConfigurableFileCollection

    // A single assets directory.
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val assetsDir: DirectoryProperty

    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun buildReport() {
        val templateText = templateFile.get().asFile
            .readText(Charsets.UTF_8).trim()

        // Sort for stable output, independent of
        // collection/filesystem traversal order.
        val fragmentText = fragments.files
            .sortedBy { it.name }
            .joinToString("|") { file ->
                "${file.name}:${file.readText(Charsets.UTF_8).trim()}"
            }

        val assetsRoot = assetsDir.get().asFile
        val assetText = assetsRoot.walkTopDown()
            .filter { it.isFile }
            .map { file ->
                val relativePath = file.relativeTo(assetsRoot)
                    .path.replace('\\', '/')
                "$relativePath:${file.readText(Charsets.UTF_8).trim()}"
            }
            .toList()
            .sorted()
            .joinToString("|")

        val report = listOf(
            "title=${title.get()}",
            "template=$templateText",
            "fragments=$fragmentText",
            "assets=$assetText"
        ).joinToString("\n", postfix = "\n")

        val target = reportFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(report, Charsets.UTF_8)
        println("Created demo-report.txt")
    }
}

tasks.register<BuildSampleReport>("buildReport") {
    title.convention(
        providers.gradleProperty("reportTitle").orElse("Demo")
    )
    templateFile.set(
        layout.projectDirectory.file("fixtures/template.txt")
    )
    fragments.from(
        fileTree("fixtures/snippets") {
            include("*.txt")
        }
    )
    assetsDir.set(
        layout.projectDirectory.dir("fixtures/assets")
    )
    reportFile.set(
        layout.buildDirectory.file("reports/demo-report.txt")
    )
}
~~~

**Why does the example use `.get()` inside `@TaskAction`?** Properties are configured lazily, and once the task action actually executes, retrieving values to read and write files is appropriate. Avoid calling `.get()` early during configuration just to convert to path strings/Files.

**Why include `@PathSensitive`?** Gradle needs to know which part of a file path affects the outcome. For example, reading the *contents* of a template without printing its name or path calls for `NONE`; resources whose names/relative paths appear in the report call for `RELATIVE`. Section 10 explains these levels.

**Why sort files?** `@InputFiles` does not treat collection element order as part of the fingerprint the way an ordered classpath does. If a task creates outputs that depend on arbitrary filesystem traversal order, the build may become non-reproducible. In the example, sorting elements and paths keeps outputs stable.

### 5.4. Running the task on macOS/Linux

~~~bash
./gradlew -q buildReport
cat build/reports/demo-report.txt
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q buildReport
Get-Content .\build\reports\demo-report.txt
~~~

**Line printed by the task when the action actually runs the first time:**

~~~text
Created demo-report.txt
~~~

**Exact contents of build/reports/demo-report.txt with the fixtures above:**

~~~text
title=Demo
template=Header
fragments=a.txt:Alpha|b.txt:Beta
assets=icon.txt:ICON
~~~

If you run the same task a second time without changing inputs/outputs, Gradle may mark it `UP-TO-DATE` and skip `@TaskAction`, so the line `Created demo-report.txt` does not appear. That is expected behavior, not an error.

### 5.5. Changing the @Input value

macOS/Linux:

~~~bash
./gradlew -q buildReport -PreportTitle=Release
~~~

PowerShell:

~~~powershell
.\gradlew.bat -q buildReport -PreportTitle=Release
~~~

The report file's first line becomes:

~~~text
title=Release
~~~

Subsequent lines remain unchanged if file/directory inputs did not change. Because `title` is `@Input`, Gradle detects the difference from the previous run and can rerun the task.

### 5.6. Changing file/directory inputs

Change `fixtures/template.txt` to `New Header`, and Gradle sees the **@InputFile** content changed. Edit `fixtures/snippets/a.txt`, and Gradle sees part of **@InputFiles** changed. Add/edit `fixtures/assets/new.txt`, and Gradle sees **@InputDirectory** contents changed.

Run:

~~~bash
./gradlew buildReport --info --console=plain
~~~

The `--info` log can explain why the task is no longer up-to-date. The output file reflects changes read by the task action. `--info` helps distinguish *inputs changed* from *task always runs due to missing outputs/misdeclared inputs*.

## 6. @Input: configuration values

`@Input` states that the **value** of the property affects the task result. Example:

~~~kotlin
@get:Input
abstract val title: Property<String>
~~~

Can be assigned:

~~~kotlin
title.set("Monthly report")
~~~

Or provided a default/CLI value:

~~~kotlin
title.convention(
    providers.gradleProperty("reportTitle").orElse("Demo")
)
~~~

`Property<T>` is useful because it can obtain values from a Provider without manually reading the environment inside the task action. For a required property that has not been assigned a value, Gradle reports a validation error or fails when querying the value at execution time.

Data suitable for `@Input` includes:

- Strings for names, processing modes, version codes, environment names.
- Counts/thresholds (`Property<Int>`), toggle flags (`Property<Boolean>`).
- Enums or structured values supported by Gradle for input snapshots.
- `ListProperty` or `MapProperty` with appropriately typed elements; consider whether element order/data affects the result.

**Do not use @Input for a `File` just because its path is a String.** Example:

~~~kotlin
// Anti-pattern: only snapshots the path string, does not track
// the contents of the file at that path.
@get:Input
abstract val configPath: Property<String>
~~~

If the action uses this string to open a file, changing the file contents without changing the path string may not be treated as an `@Input` change. Use `@InputFile RegularFileProperty` when the file contents themselves are an input.

### 6.1. The string "true" from -P is still a string

Example:

~~~kotlin
val enabled = providers.gradleProperty("reportEnabled")
    .map { it.toBooleanStrictOrNull() ?: false }
    .orElse(false)
~~~

This is a `Provider<Boolean>` that can serve as a source for `Property<Boolean>` (with the task class declaring `@Input`). If invalid values must raise an error rather than defaulting to false, validate separately.

Do not check Booleans merely by testing whether a string is empty. Both `"false"` and `"true"` are non-empty strings.

## 7. @InputFile: exactly one file

Declaration:

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val templateFile: RegularFileProperty
~~~

In configuration:

~~~kotlin
templateFile.set(
    layout.projectDirectory.file("fixtures/template.txt")
)
~~~

Meaning:

1. Gradle knows the task requires **a single file**.
2. The file must exist and be a file, not a directory (unless appropriate optional rules apply).
3. Contents and configured path aspects participate in the fingerprint.
4. If another task's output is wired directly to `templateFile`, Gradle can infer the producer → consumer dependency.

**Do not use `@InputDirectory`** if the path points to a file. Do not use `@Input` for a path String when content tracking is needed.

### 7.1. Path pointing to a non-existent file

If `templateFile` points to `fixtures/missing.txt`, Gradle typically reports **input file does not exist** before the action runs. This is a helpful validation error: the task says a file is required, yet none was provided.

If a file **can validly be absent**, see `@Optional` in section 10 and handle the missing-file branch inside the action. Do not use `try/catch` to mask missing required inputs.

## 8. @InputFiles: collection of files or directories

Declaration:

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val fragments: ConfigurableFileCollection
~~~

In configuration:

~~~kotlin
fragments.from(
    fileTree("fixtures/snippets") {
        include("*.txt")
    }
)
~~~

This collection contains `.txt` files directly inside `fixtures/snippets` per the example pattern. You can also write:

~~~kotlin
fragments.from(
    layout.projectDirectory.file("fixtures/a.txt"),
    layout.projectDirectory.file("fixtures/b.txt")
)
~~~

**These are alternative ways to assign inputs in the task from section 5**, not meant to be used simultaneously. `from(...)` can accept multiple sources, and Gradle merges them via FileCollection semantics.

`@InputFiles` differs from `@InputFile` by using a collection. Do not try to cram multiple paths into a `RegularFileProperty` or mark a collection as `@InputFile`.

### 8.1. What if the file collection is empty?

If `fragments` is empty with only `@InputFiles` and **no** `@SkipWhenEmpty`, Gradle can still run the task with an empty file set. In the example, `fragmentText` becomes an empty string and the output contains:

~~~text
fragments=
~~~

If the task's function only makes sense when source files exist, add **`@SkipWhenEmpty`** so Gradle can skip the task with `NO-SOURCE` status when relevant inputs are empty.

### 8.2. Collection ordering and task results

In Gradle, **the order of elements in `@InputFiles` is normally not treated as a change in the input snapshot**. Therefore, if the task's algorithm treats order as significant, declare an additional input representing the order, or pick an API/annotation matching the data's nature.

**Do not arbitrarily swap in `@Classpath` just to "have ordering"**: `@Classpath` has specialized normalization for Java classpaths. For ordinary text files, traversing and sorting files deterministically as in the example is clearer.

## 9. @InputDirectory: an entire input directory

Declaration:

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val assetsDir: DirectoryProperty
~~~

Assignment:

~~~kotlin
assetsDir.set(
    layout.projectDirectory.dir("fixtures/assets")
)
~~~

Gradle treats this directory as an input and fingerprints the contents inside. `@InputDirectory` requires it **must be a directory**; if the corresponding path is a regular file, a validation error is raised.

In the sample task, the action walks `assetsDir` and writes each file's relative path and contents. Because the output uses the **internal path structure of the directory**, choosing `PathSensitivity.RELATIVE` makes sense.

`@InputDirectory` represents **a single input directory**, unlike `@InputFiles`, which describes one or more paths/collections. To accept multiple input directories, consider `@InputFiles` with an appropriate FileCollection and set the right normalizer. Do not try to squeeze a list of directories into a single DirectoryProperty.

### 9.1. Do you need to list every child file with @InputFile?

No. `@InputDirectory` tells Gradle to track the entire content tree inside the directory. For tasks taking **a single root directory whose structure matters**, this is usually a clear model. If a task only processes a filtered subset by pattern, `@InputFiles` with a FileTree may fit better.

### 9.2. When you only want to ignore empty directory changes

Gradle also has `@IgnoreEmptyDirectories` for compatible file/directory inputs so differences caused solely by empty directories are not treated as meaningful changes. Only use it if the task result **does not depend** on the presence/names of empty directories.

Modifier example:

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
@get:IgnoreEmptyDirectories
abstract val assetsDir: DirectoryProperty
~~~

This is an **alternative declaration snippet** for the `assetsDir` property in the task class, requiring importing `org.gradle.api.tasks.IgnoreEmptyDirectories`.

## 10. PathSensitivity: which part of the path does Gradle compare?

Gradle fingerprints input files by **content** together with path information per the normalizer. For file-based inputs, choose an explicit path sensitivity level to avoid rerunning tasks just because a workspace moved, or conversely, missing meaningful path changes.

| Value | Path portion considered significant | Situation |
| --- | --- | --- |
| `PathSensitivity.ABSOLUTE` | Absolute path | Use only if it truly affects results; typically reduces cross-machine cache reuse |
| `PathSensitivity.RELATIVE` | Path relative to the input root | Good when directory structure/relative filenames matter |
| `PathSensitivity.NAME_ONLY` | Filename only | Rarely used, when filename matters but parent directories do not |
| `PathSensitivity.NONE` | Ignore path, evaluate contents | Good for a single input file whose name/location does not affect output |

Example:

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val configFile: RegularFileProperty
~~~

The task only reads config contents to generate output and does not embed the filename in the output. Thus moving the file to another location while keeping contents identical does not force a rerun just because the path changed.

For an input directory:

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourcesDir: DirectoryProperty
~~~

If the task generates output mirroring the subdirectory structure, renaming/moving relative paths can change the result; Gradle must detect that.

**Do not use `NONE` if the action reads or outputs filenames/paths.** For example, if code builds a report using `file.name`, the filename is part of the data's meaning; ignoring paths can cause false cache hits/up-to-date checks. In the main example, `fragments` outputs filenames and `assetsDir` outputs relative paths, so `RELATIVE` is used.

### 10.1. @Optional for inputs that may be absent

`@Optional` is a **modifier**, not a replacement for one of the four primary annotations. You can write:

~~~kotlin
@get:InputFile
@get:Optional
@get:PathSensitive(PathSensitivity.NONE)
abstract val optionalConfig: RegularFileProperty
~~~

If unset, the action must handle absence safely:

~~~kotlin
val optionalFile = optionalConfig.orNull?.asFile
if (optionalFile != null && optionalFile.isFile) {
    println(optionalFile.readText(Charsets.UTF_8))
}
~~~

The two snippets above are **supplementary declaration and handling fragments**, requiring importing `org.gradle.api.tasks.Optional` and placement inside an appropriate custom task class/action. They are not standalone scripts.

`@Optional` is used when the absence of an input is valid per business requirements. If the task truly needs the file to work, keep the input required and let Gradle fail clearly. For a file path that is configured yet does not exist, do not assume the action can read it just because `@Optional` is present; code must still check before reading.

### 10.2. @SkipWhenEmpty for source-processing tasks

When a task only has meaning if source files exist, you can combine:

~~~kotlin
@get:InputFiles
@get:SkipWhenEmpty
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

This modifier lets Gradle skip the action when inputs marked `@SkipWhenEmpty` have no sources to process; typically resulting in `NO-SOURCE`. If multiple inputs carry this modifier, Gradle evaluates the marked sources according to its rules. Do not use this modifier with a string `@Input` just to replace a Boolean check.

When using `@SkipWhenEmpty`, you can combine it with incremental file change processing (`@Incremental`, `InputChanges`) if the task supports per-file change handling. That is an advanced mechanism **distinct from simple UP-TO-DATE checking**; section 14 distinguishes them further.

### 10.3. @NormalizeLineEndings

When inputs are text files and operating systems may switch between `CRLF` ↔ `LF` without altering content meaning, Gradle supports `@NormalizeLineEndings` on supported input types such as `@InputFiles` and `@InputDirectory`. Only use it if the task genuinely treats both line ending styles as equivalent.

If your task copies raw bytes or needs to preserve line endings in the output, **do not normalize** those differences, because they affect the output.

## 11. Preserving Providers so Gradle infers producer task dependencies

The four annotations describe inputs of **one task**, yet many inputs are generated by another task. Instead of copying a producer's output path as a raw string, wire them through `TaskProvider` and `Property`.

Supplementary example, assuming the consumer task has:

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val templateFile: RegularFileProperty
~~~

A producer can declare:

~~~kotlin
abstract class GenerateTemplate : DefaultTask() {
    @get:OutputFile
    abstract val generatedFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = generatedFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("Generated Header\n", Charsets.UTF_8)
    }
}
~~~

Register the producer:

~~~kotlin
val generateTemplate = tasks.register<GenerateTemplate>(
    "generateTemplate"
) {
    generatedFile.set(
        layout.buildDirectory.file("generated/template.txt")
    )
}
~~~

And in the consumer configuration (`buildReport` task from the main example), **replace** the fixture assignment for `templateFile` with:

~~~kotlin
templateFile.set(
    generateTemplate.flatMap { it.generatedFile }
)
~~~

These example snippets belong in the same `build.gradle.kts` with `BuildSampleReport` defined in section 5, using only **one** assignment source for `templateFile`. Implemented this way, running `./gradlew buildReport` alone will automatically pull in `generateTemplate`: Gradle understands the producer's output is the consumer's input.

Here:

- `@OutputFile` on the producer marks the official result file.
- `generateTemplate` has type `TaskProvider<GenerateTemplate>`.
- `flatMap { it.generatedFile }` gets the output file Provider while **retaining metadata of the task that produces it**.
- `templateFile.set(...)` wires the output Provider to the input file.
- Gradle can infer the task dependency; no need to add `dependsOn("generateTemplate")` for this connection.

**Note:** Merely pointing to the same raw path is **not enough**:

~~~kotlin
// Does not carry metadata about who the producer is.
templateFile.set(
    layout.buildDirectory.file("generated/template.txt")
)
~~~

If the consumer runs before the producer has created the file, the input may be missing. If both tasks run without a proper dependency, Gradle may also report an **implicit dependency** error or fail during parallel execution.

### 11.1. Wiring multiple files

If the producer has `@OutputDirectory DirectoryProperty` and the consumer has `@InputFiles ConfigurableFileCollection`, you commonly write:

~~~kotlin
sourceFiles.from(
    generateSources.flatMap { it.outputDirectory }
)
~~~

This is an **API illustration snippet**: it assumes `generateSources` is a TaskProvider for a class with an `outputDirectory` property. You must declare the actual producer and corresponding output property before placing it in a build script.

With `ConfigurableFileCollection`, `from(...)` accepts multiple sources/Providers. It models a file set without calling `.get()` early.

## 12. Declaring inputs via runtime API instead of annotations

Not every task needs its own class. For an **ad-hoc task** registered in a build script, Gradle supports runtime APIs:

~~~kotlin
tasks.register("adHocReport") {
    val input = layout.projectDirectory.file("fixtures/template.txt")
    val output = layout.buildDirectory.file("reports/ad-hoc.txt")

    inputs.property("mode", "demo")
    inputs.file(input)
        .withPropertyName("template")
        .withPathSensitivity(PathSensitivity.NONE)
    outputs.file(output)

    doLast {
        val target = output.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            input.asFile.readText(Charsets.UTF_8),
            Charsets.UTF_8
        )
        println("Ad-hoc report created")
    }
}
~~~

This is an **additional task for the `build.gradle.kts` that already imported `PathSensitivity` in section 5** and uses the existing fixture `fixtures/template.txt`. On first run:

~~~bash
./gradlew -q adHocReport
~~~

Line printed by the task:

~~~text
Ad-hoc report created
~~~

Conceptual mapping:

- `inputs.property(...)` corresponds to `@Input`.
- `inputs.file(...)` corresponds to `@InputFile`.
- `inputs.files(...)` corresponds to `@InputFiles`.
- `inputs.dir(...)` corresponds to `@InputDirectory`.
- `outputs.file(...)` corresponds to `@OutputFile`.

When a task has many properties or is shared across projects, a **custom task class with annotations** is usually easier to maintain than an ad-hoc task. Avoid configuring inputs/outputs inside `doLast`: Gradle must know them **before deciding whether to execute the action**.

## 13. Up-to-date checks, build cache, and input changes

Suppose the first run of `buildReport` creates `build/reports/demo-report.txt`. Gradle can store snapshots of:

- `title` from `@Input`.
- Contents of `templateFile` from `@InputFile`.
- Files supplied by `fragments` from `@InputFiles`.
- Structure and contents of `assetsDir` from `@InputDirectory`.
- Output report declared by `@OutputFile`.

On the next run:

| Change | Expected result |
| --- | --- |
| No changes to inputs/outputs or task implementation | Can be `UP-TO-DATE`, action skipped |
| Change `-PreportTitle` | `@Input` changed, task needs to regenerate output |
| Edit `template.txt` content | `@InputFile` changed |
| Add/edit/delete files in snippets | `@InputFiles` snapshot changed |
| Add/edit/delete files in assets | `@InputDirectory` snapshot changed per normalization |
| Delete report output file | Output missing, Gradle needs to rerun |
| Move template location keeping contents, `PathSensitivity.NONE` | Path change may not alter input snapshot |
| Rename a file whose name the task writes to output, `PathSensitivity.RELATIVE` | Relative path changed, Gradle can detect it |

**Distinguishing two optimization types:**

- `UP-TO-DATE`: compares the current build's input/output state against workspace history.
- `FROM-CACHE`: restores results from the **build cache** if the task is marked cacheable and cache conditions are met.

A custom task with `@Input` and `@OutputFile` **does not automatically have its results cached across machines**. Tasks wishing to use the build cache must be designed deterministically, declare all inputs/outputs, and may need `@CacheableTask`/proper caching configuration. Do not add `@CacheableTask` to tasks whose outputs depend on current time, undeclared network calls, or uncontrolled randomness.

## 14. @InputFiles differs from incremental file processing

A common point of confusion: Gradle calls a task "incremental build" when it knows how to skip an unchanged task. However, **processing changed files incrementally one by one** is a more advanced mechanism.

With regular `@InputFiles`:

1. If any relevant file changes, the task may rerun.
2. The task itself may **reprocess the entire collection of files** again.
3. The annotation does not automatically supply a list of "which files were added/modified/removed" to the action.

If you want to process only changed files, a task can use `@Incremental` on supported file inputs and add `InputChanges` to `@TaskAction`. Gradle provides `getFileChanges(...)` to inspect processable changes, and may also report the run as **non-incremental** in certain situations.

API signature example (not a standalone runnable class):

~~~kotlin
@get:InputFiles
@get:Incremental
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection

@TaskAction
fun update(changes: InputChanges) {
    if (!changes.isIncremental) {
        // Regenerate entire output as needed.
    }
    for (change in changes.getFileChanges(sourceFiles)) {
        // Handle ADDED, MODIFIED, REMOVED.
    }
}
~~~

Requires importing `org.gradle.api.tasks.Incremental` and `org.gradle.work.InputChanges`. A complete implementation must also update or delete corresponding outputs and ensure correctness on full reruns. **Do not** paste the snippet above in place of the example task without designing a proper incremental algorithm.

## 15. Common errors and fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| File changes yet task stays `UP-TO-DATE` | File path was only marked `@Input` String or file was not declared | Use actual `@InputFile` or `@InputFiles` |
| `Input file ... does not exist` | Required property lacks a file, producer has not run, wrong path | Check path, producer task, and Provider dependency |
| `Expected an input file but found directory` | Used `@InputFile` for a directory | Switch to `@InputDirectory` or point to an actual file |
| `Expected an input directory but found file` | Used `@InputDirectory` for a file | Switch to `@InputFile` |
| File set is empty yet task still runs | `@InputFiles` does not skip when empty by default | Use `@SkipWhenEmpty` if semantically appropriate |
| Moving repository to another machine forces rebuild | Path normalization too sensitive, often `ABSOLUTE` | Use `NONE`/`RELATIVE` when absolute paths do not affect output |
| Renaming a file changes output yet Gradle misses it | Used `PathSensitivity.NONE` while action reads filename/path | Choose `RELATIVE` or `NAME_ONLY` matching the data |
| `Missing normalization annotation` | File input lacks normalizer required for caching/validation | Add `@PathSensitive` or appropriate classpath annotation |
| Passing file via `.get().asFile` early | Loses laziness and may lose producer metadata | Keep Provider until task action |
| Task A generates file, Task B reads it out of order | Used raw path, didn't wire output→input | Use `TaskProvider.flatMap` or proper `dependsOn` |
| Output varies with filesystem order | Action iterates file set non-deterministically | Sort inputs before producing output |
| Output changes without Gradle noticing | Task lacks proper output declaration or writes outside declared area | Declare `@OutputFile`/`@OutputDirectory` accurately |
| Configuration Cache fails in action | Task action accesses unsupported Project/Script state | Put data into Properties during configuration, action reads only its own inputs |
| Property reported missing annotation | Gradle sees unclassified task property getter | Add proper annotation or `@Internal` if not an input/output |
| Added annotation to Kotlin field yet Gradle misses it | Incorrect Kotlin annotation target used | Use `@get:Input`, `@get:InputFile`, ... on abstract property |
| Using @Input for secrets and printing in logs | Exposes sensitive configuration in CI/logs/build metadata | Use secret management mechanisms and avoid printing values |

**Debugging mindset:** first ask "does this data affect the output?", next ask "is it a value, single file, file collection, or directory?", and finally ask "does Gradle preserve origin metadata and suitable normalization?"

## 16. Checklist for designing a new custom task

1. List **configuration values** affecting outcomes and declare them with `@Input`.
2. List **single files** and declare them with `@InputFile RegularFileProperty`.
3. List **file collections** and declare them with `@InputFiles ConfigurableFileCollection`.
4. List **input directories** and declare them with `@InputDirectory DirectoryProperty`.
5. Choose `@PathSensitive` matching **how the action actually uses names/paths**.
6. If an input may validly be absent, consider `@Optional`; if an empty source set leaves the task with no work, consider `@SkipWhenEmpty`.
7. Declare outputs via `@OutputFile`/`@OutputDirectory` and keep outputs isolated per task when feasible.
8. Assign via `set(...)`, `convention(...)`, `from(...)` with Provider/TaskProvider; avoid calling `get()` during configuration.
9. Inside `@TaskAction`, read only the **task's own properties**, write outputs to the declared locations, and ensure deterministic results.
10. Run the task at least twice, then change one input type at a time to verify up-to-date/validation behavior.
11. Use `--info` when needing to explain why Gradle reran or skipped the task.
12. For inputs generated by other tasks, wire the output Provider properly so Gradle can infer dependencies.

## 17. Self-check exercises

**Question 1.** A task only takes `Property<String> environmentName`. Which annotation should be used?

**Answer:** `@Input`, because this is a configuration value.

**Question 2.** A task reads the contents of `config.yml`, yet the property is a String `"config.yml"` marked `@Input`. Is that enough?

**Answer:** No. Gradle only sees the path string; use `@InputFile RegularFileProperty` to track file contents.

**Question 3.** A task needs `.txt` files inside a `docs` directory. What should be used?

**Answer:** `@InputFiles` with `ConfigurableFileCollection` or a FileTree assigned via `from(...)`. If you want to track an entire directory as a single input, `@InputDirectory` may also fit depending on logic.

**Question 4.** A task receives `fixtures/assets` and needs to know child filenames. Should you set `@PathSensitive(NONE)`?

**Answer:** No. Filenames/relative paths affect the result; use `RELATIVE`.

**Question 5.** Running the task a second time produces no println line from the action — does that mean the custom task no longer exists?

**Answer:** No. Gradle may have marked the task `UP-TO-DATE` and skipped the action because inputs/outputs did not change.

**Question 6.** A producer has `outputFile` marked `@OutputFile`; a consumer has `inputFile` marked `@InputFile`. How do you wire them so Gradle automatically adds the producer to the graph?

**Answer:** Use `consumer.inputFile.set(producer.flatMap { it.outputFile })`, where producer is the appropriate TaskProvider.

**Question 7.** The source file collection is empty and you want the task to finish with `NO-SOURCE`. What needs to be added?

**Answer:** `@SkipWhenEmpty` with an appropriate file input annotation and proper task source definition.

**Question 8.** Does `@InputFiles` automatically make a task process only the individual files that just changed?

**Answer:** No. You need `@Incremental`/`InputChanges` and a proper output-updating algorithm.

## 18. Practical conclusion

The four annotations describe **four different kinds of data**:

~~~text
@Input          -> value
@InputFile      -> single file
@InputFiles     -> collection of files/directories
@InputDirectory -> single directory
~~~

Choose the annotation matching **the data the task actually uses**. For files and directories, `@PathSensitive` determines which path components affect snapshots; for sources that may be missing or empty, `@Optional` and `@SkipWhenEmpty` express exact run conditions. Combining Property/Provider and accurate output declarations enables Gradle to perform validation, compute up-to-date checks, support caching, and infer dependencies between tasks.

## 19. Official references

- Gradle – Implementing Custom Tasks: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- Gradle – Incremental Build (Task Inputs and Outputs): https://docs.gradle.org/current/userguide/incremental_build.html
- Gradle – Best Practices for Tasks: https://docs.gradle.org/current/userguide/best_practices_tasks.html
- Gradle – Lazy Configuration / Provider API: https://docs.gradle.org/current/userguide/lazy_configuration.html
- Gradle – Validation Problems: https://docs.gradle.org/current/userguide/validation_problems.html
- Gradle – Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
- Gradle – IncrementalTaskInputs / InputChanges concepts: https://docs.gradle.org/current/userguide/custom_tasks.html

The `current` URLs point to documentation for the latest Gradle release. When working in a real repository, verify against your **Gradle Wrapper version** and accompanying docs because APIs, validation warnings, and cache requirements can change across versions.