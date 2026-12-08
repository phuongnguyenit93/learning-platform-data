# RegularFileProperty, DirectoryProperty, and Collection Properties in Gradle

In Gradle, a task needs to know more than just “which path” or “which list”; it needs to know **where that value comes from, when it is ready, whether it can change during configuration, and whether it belongs to the task's inputs or outputs**. That is why Gradle provides *managed properties* and `Provider`.

Three common groups in Gradle Kotlin DSL:

- `RegularFileProperty`: stores the **location of a regular file** such as `config.json`, `report.txt`, or a generated result file.
- `DirectoryProperty`: stores the **location of a directory** such as an input data folder or an output directory.
- `ListProperty<T>`, `SetProperty<T>`, `MapProperty<K, V>`: store **lists/sets/maps of values** under Gradle's lazy mechanism.

This lesson explains these types from first principles through declaration, configuration, wiring one task's output to another task's input, handling absent values, up-to-date checks, and real-world errors.

## 1. Why Not Just Use Kotlin's `File`, `List`, or `Map`?

Suppose you declare an output path directly in `build.gradle.kts`:

```kotlin
val path = file("build/reports/summary.txt")
```

`path` is a plain `java.io.File`. It identifies **a location** on the filesystem when the expression is evaluated; `File` itself carries no metadata about “which task creates this file.” If computed or used at the wrong time, build scripts easily end up wiring tasks with hardcoded paths, adding incomplete `dependsOn` declarations, and making it hard to relocate `buildDirectory` elsewhere.

Gradle can express the same intent with:

```kotlin
val reportLocation = layout.buildDirectory.file("reports/summary.txt")
```

Here `reportLocation` has type **`Provider<RegularFile>`**: a file location value computable relative to `layout.buildDirectory`. When set on a task's `RegularFileProperty` and annotated with `@OutputFile`, Gradle knows this is an output of the task. A task consuming that output via the producer task's provider allows Gradle to infer the appropriate dependency.

**Distinguish three layers:**

| Layer | Example Types | Meaning |
| --- | --- | --- |
| Plain values | `File`, `List<String>`, `Map<String,String>` | Existing data/paths; do not inherently carry laziness or task dependencies |
| Gradle-modeled location values | `RegularFile`, `Directory` | Describe file/directory locations; `.asFile` gives `java.io.File` when needed |
| Providers and managed properties | `Provider<RegularFile>`, `RegularFileProperty`, `DirectoryProperty`, `ListProperty<String>` | Ways to supply, mutate, or wire managed values during build configuration |

**A “file property” is not the file's contents.** It holds a file location. **A “directory property” is not an already-created directory.** It holds a directory location; whether the directory exists or changes depends on tasks and the filesystem.

## 2. `Provider<T>` and `Property<T>`: Shared Foundation

`Provider<T>` represents a value that may be computed later or might not be present yet. `Property<T>` both supplies a value via the provider interface and can be **configured** with `set(...)`, `convention(...)`, and Gradle-supported lifecycle controls.

In Kotlin DSL, a custom task can declare:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input

abstract class PrintMessage : DefaultTask() {
    @get:Input
    abstract val message: Property<String>
}
```

Gradle generates the implementation for the `abstract val` getter and provides a managed property; you do not construct `Property` manually. This style fits Gradle-managed custom tasks and extensions particularly well.

Common operations:

| Operation | Meaning | Notes |
| --- | --- | --- |
| `set(value)` | Assigns an explicit value to the property | Replaces any prior value |
| `set(provider)` | Connects the property to a provider-supplied value | Preserves lazy relationship instead of reading immediately |
| `convention(value/provider)` | Sets a default when no value has been set | Build scripts/users can override |
| `get()` | Reads the value and requires it to exist | May throw if absent; avoid early calls |
| `getOrNull()` / Kotlin `orNull` | Reads the value or returns `null` when absent | Still a retrieval operation |
| `isPresent` | Checks whether the provider has a value | Does not mean a file exists on disk |
| `map { ... }` | Transforms the provider's value | Suitable for pure transformations |
| `flatMap { ... }` | Selects another provider from the original value | Often used to get an output property from a task provider |
| `finalizeValue()` | Locks the value after resolving it | Apply only when configuration is intentionally complete |

**`convention` is not the same as `set`.** Example:

```kotlin
// Inside the configuration closure of a task having message: Property<String>
message.convention("hello")
message.set("hello from user")
```

The result of `message.get()` is `"hello from user"`. If `set` is omitted, the result is `"hello"`. Do not call `get()` while setting defaults just to turn a provider into a plain value: that can force early evaluation or drop dependency metadata.

This system ties into **Configuration** and **Execution**: task configuration wires providers when the build is configured; task actions read values at usage time. It is not a “background runner” or a real-time file watcher.

## 3. `RegularFileProperty`: A Lazily Configured File Location

The `org.gradle.api.file.RegularFileProperty` API is a managed property for the location of **a single file**, commonly paired with:

- `@InputFile`: the task needs to read a file.
- `@OutputFile`: the task produces a file.
- `@Optional` combined with an input annotation: the input file might not be configured.
- `@PathSensitive(...)`: tells Gradle which parts of the input path matter when tracking changes.

In a Kotlin custom task:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.OutputFile

abstract class WriteReport : DefaultTask() {
    @get:OutputFile
    abstract val reportFile: RegularFileProperty
}
```

This is only the **property declaration**, without a task action writing the file yet. When registering the task, you can configure:

```kotlin
tasks.register<WriteReport>("writeReport") {
    reportFile.set(layout.buildDirectory.file("reports/summary.txt"))
}
```

These statements are **illustrative fragments** to clarify declaration and configuration; a standalone example with `@TaskAction` is presented completely in section 8.

### Three Types Easily Confused in Expressions

```kotlin
val futureFile: Provider<RegularFile> =
    layout.buildDirectory.file("reports/summary.txt")

// Inside the configuration closure of a task with reportFile: RegularFileProperty
reportFile.set(futureFile)

// When actually needing to access the path via java.io.File:
val javaFile: File = reportFile.get().asFile
```

- `layout.buildDirectory` is a **`DirectoryProperty`** on `ProjectLayout`.
- `layout.buildDirectory.file("reports/summary.txt")` returns **`Provider<RegularFile>`**.
- `reportFile` is **`RegularFileProperty`** (both configurable and readable).
- `reportFile.get()` returns **`RegularFile`** (a location value).
- `reportFile.get().asFile` returns **`java.io.File`**. You can call `readText`/`writeText` inside a task action, though obtaining `File` does not guarantee the file currently exists.

You can also write `reportFile.asFile.get()` to obtain a `File`. The `asFile` view on the managed property returns a provider of `java.io.File` and preserves laziness until `get()` is called.

**Why use `layout.buildDirectory`?** Teams may reconfigure the build directory, and outputs will follow that configuration. Avoid hardcoding `"build/..."` paths in every task, especially in multi-project builds.

### A Missing File at Configuration Time Is Not an Error

```kotlin
val output = layout.buildDirectory.file("reports/output.txt")
```

You can configure `output` even though the file has not been created yet. The file only needs to exist **after the task that produces it**. If it is a task input, Gradle can validate the file at task execution time. For outputs, the task action is responsible for creating the file contents at the declared location.

## 4. `DirectoryProperty`: A Directory Location

The `org.gradle.api.file.DirectoryProperty` API represents the location of **a directory**. It is typically paired with:

| Annotation | Intent |
| --- | --- |
| `@InputDirectory` | The task reads contents from an input directory |
| `@OutputDirectory` | The task creates files/subdirectories under an output directory |
| `@Optional` + `@InputDirectory` | The input directory may be absent as an optional input; the task must handle absence itself |
| `@PathSensitive` + input annotation | Chooses how paths are normalized when tracking input changes |

Declaration example:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory

abstract class ProcessDirectory : DefaultTask() {
    @get:InputDirectory
    abstract val sourceDirectory: DirectoryProperty

    @get:OutputDirectory
    abstract val destinationDirectory: DirectoryProperty
}
```

This is the model definition; to run, the task needs an action processing the contents and both properties configured.

Configuration example **inside a registered task**:

```kotlin
sourceDirectory.set(layout.projectDirectory.dir("docs"))
destinationDirectory.set(layout.buildDirectory.dir("processed-docs"))
```

- `layout.projectDirectory` is a `Directory` representing the current project directory.
- `layout.projectDirectory.dir("docs")` is a child **`Directory`**, computed from the project path.
- `layout.buildDirectory.dir("processed-docs")` returns **`Provider<Directory>`** because the build directory is a configurable setting.
- `destinationDirectory.get().asFile` yields a `File` when the task action needs to create child files.

### Creating Child Locations from `DirectoryProperty`

```kotlin
// Inside configuration closure of a task having destinationDirectory: DirectoryProperty
val outputFileProvider: Provider<RegularFile> =
    destinationDirectory.file("summary.txt")

val outputSubDirProvider: Provider<Directory> =
    destinationDirectory.dir("assets")
```

Note that `destinationDirectory.file(...)` and `.dir(...)` return **providers of child locations**; they do not create files or directories on disk. You can wire that child file provider into another task's input/output if task relationships and annotations are clearly declared.

### Relative Paths and Project Boundaries

In a multi-project build, `layout.projectDirectory` belongs to **the current project**. If a task is declared in `:app`, `layout.projectDirectory.dir("src")` typically points to `app/src`, not root `src`. Avoid assuming the process current working directory is always the root project.

For fixed input paths relative to the project, use `layout.projectDirectory.file("...")` or `.dir("...")`. For build outputs, use `layout.buildDirectory.file("...")` or `.dir("...")`. Do not concatenate OS-specific absolute path strings or use `File("relative/path")` inside a task action without an explicit base.

## 5. Similarities and Differences Between the Two Filesystem Properties

| Criterion | RegularFileProperty | DirectoryProperty |
| --- | --- | --- |
| Value on `get()` | `RegularFile` | `Directory` |
| `set(...)` configuration | Accepts a suitable file/file provider | Accepts a suitable directory/directory provider |
| Input source example | `layout.projectDirectory.file("config/app.yml")` | `layout.projectDirectory.dir("src/main/resources")` |
| Output example | `layout.buildDirectory.file("reports/report.txt")` | `layout.buildDirectory.dir("generated")` |
| Input annotation | `@InputFile` | `@InputDirectory` |
| Output annotation | `@OutputFile` | `@OutputDirectory` |
| Java API access | `get().asFile` | `get().asFile` |
| Obtaining child paths | Not the responsibility of a single file | `file("child.txt")` or `dir("child")` |

An input file should not be annotated with `@Input` as a scalar string if it is actually a file path/content that needs tracking. `@InputFile` tells Gradle to fingerprint the file's data under the task input model. Likewise, `@OutputDirectory` indicates the set of outputs managed by the task resides under a directory.

**Merely declaring locations does not automatically make a task incremental or cacheable.** Gradle also requires accurate input/output classification, deterministic action logic, and—for build cache reuse—compliance with cacheability rules.

## 6. Collection Properties: `ListProperty`, `SetProperty`, `MapProperty`

Gradle provides specialized types rather than relying only on `Property<List<T>>` or `Property<Map<K,V>>`:

| Type | Value on `get()` | Suitable Use Case |
| --- | --- | --- |
| `ListProperty<T>` | `List<T>` | Ordered list, duplicate elements allowed |
| `SetProperty<T>` | `Set<T>` | Collection of unique elements; avoids arbitrary ordering reliance |
| `MapProperty<K,V>` | `Map<K,V>` | Key → value lookup table |

These properties allow multiple configuration layers to contribute individual elements without reading, modifying, and reassigning the entire collection. This is helpful across convention plugins, module build scripts, and supplementary plugins.

### Declaring in a Custom Task

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.ListProperty
import org.gradle.api.provider.MapProperty
import org.gradle.api.provider.SetProperty
import org.gradle.api.tasks.Input

abstract class ReportOptions : DefaultTask() {
    @get:Input
    abstract val modules: ListProperty<String>

    @get:Input
    abstract val tags: SetProperty<String>

    @get:Input
    abstract val labels: MapProperty<String, String>
}
```

When a task action uses these three properties, `@Input` lets Gradle track **these configuration values** when computing up-to-date status. For a collection of **files**, consider `ConfigurableFileCollection` and `@InputFiles` rather than `ListProperty<String>` holding paths.

### `set`, `convention`, and Incremental Additions

The following snippet assumes we are inside the configuration closure of a task with the three properties above:

```kotlin
modules.convention(listOf("api", "core"))
modules.add("web")
modules.addAll(listOf("worker", "batch"))

tags.convention(setOf("stable"))
tags.add("verified")
tags.add("stable")

labels.convention(mapOf("owner" to "platform"))
labels.put("language", "vi")
labels.put("stage", "qa")
```

Meaning:

- `modules`: a list preserving **ordering** of values, useful when module ordering matters.
- `tags`: a set keeping **only one** `"stable"` value even if added twice.
- `labels`: a map storing key-value pairs; `put` adds or replaces a single key.
- `convention` provides defaults; `add`/`addAll`/`put` contribute through the collection property mechanism rather than calling `get()` and mutating a Kotlin list/map.

These Gradle types are **not** Kotlin's `MutableList`/`MutableMap`. Calling `modules.get().add("x")` is the wrong approach; the returned value should not be mutated directly. Call `modules.add("x")` on the property during configuration.

### `set` vs. `add` and `put`

```kotlin
modules.set(listOf("cli", "server"))      // Replaces entire list
modules.add("desktop")                    // Appends one item
tags.set(setOf("release"))                // Replaces entire set
labels.put("owner", "docs")               // Replaces value for one key
labels.set(mapOf("mode" to "strict"))     // Replaces entire map
```

When a plugin sets a convention and a build script sets an explicit `set`, the explicit value takes precedence. When you need to **intentionally create an empty collection**, collection properties also provide an `empty()` method; do not confuse an **empty** value with an **absent** provider.

### Reading a Single Value from `MapProperty`

```kotlin
// Assuming labels: MapProperty<String, String>
val stageProvider = labels.getting("stage")
val stageOrDefault = stageProvider.orElse("dev")
```

`getting(key)` returns a **provider of the value for that key**, preserving laziness when accessing an individual entry. Unlike `labels.get()["stage"]`, which reads **the entire map** immediately and looks up the key, `labels.getting("stage")` can be passed along to another property. If the key has no value, the provider can be absent and `orElse` specifies a default.

## 7. Collection Properties Can Also Accept Providers

Instead of resolving inputs into strings during configuration, you can wire providers:

```kotlin
// Inside closure with modules: ListProperty<String>
modules.add(providers.gradleProperty("extraModule").orElse("docs"))
```

If CLI passes `-PextraModule=api`, the element contributed to the list is `api`. If omitted, `docs` is used. During configuration, Gradle receives a **provider**; the value is resolved when actually needed.

Value mapping example:

```kotlin
val raw = providers.gradleProperty("modules").orElse("app,lib")
val parsed = raw.map { csv ->
    csv.split(',')
        .map { it.trim() }
        .filter { it.isNotEmpty() }
}

modules.set(parsed)
```

Here `parsed` is a **`Provider<List<String>>`**, so `modules.set(parsed)` lazily sets the entire list. Distinguish:

- `modules.set(parsed)`: replaces the whole list with the list from the provider.
- `modules.add(providerOfOneString)`: adds **a single element**.
- `modules.addAll(providerOfList)`: adds **multiple elements** from a list provider.

For maps:

```kotlin
labels.put("branch", providers.gradleProperty("branch").orElse("local"))
```

If a provider only has a value depending on the environment, use `orElse`/`getOrElse` appropriately; do not call `get()` on a possibly absent provider and let it fail with an unhelpful error.

**Do not print or put real credentials into an `@Input MapProperty` and log them to outputs.** For necessary secrets, use appropriate credential providers and follow data-handling policies, because input fingerprints, task logs, and caches have specific security considerations.

## 8. Complete Example: Generating a Manifest and Processing Output via Provider

This example contains **two custom task types**. The first creates a `manifest.txt` file using `ListProperty`, `SetProperty`, `MapProperty`, and `RegularFileProperty`. The second receives that file via an input **`RegularFileProperty`** and creates an output `DirectoryProperty`.

In a Gradle Kotlin DSL project with a Wrapper, create `settings.gradle.kts`:

```kotlin
rootProject.name = "managed-properties-demo"
```

Create the **complete** `build.gradle.kts` file:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.ListProperty
import org.gradle.api.provider.MapProperty
import org.gradle.api.provider.SetProperty
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class GenerateManifest : DefaultTask() {
    @get:Input
    abstract val modules: ListProperty<String>

    @get:Input
    abstract val tags: SetProperty<String>

    @get:Input
    abstract val labels: MapProperty<String, String>

    @get:OutputFile
    abstract val manifestFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val destination = manifestFile.get().asFile
        destination.parentFile.mkdirs()

        val text = listOf(
            "modules=" + modules.get().joinToString(","),
            "tags=" + tags.get().sorted().joinToString(","),
            "labels=" + labels.get().toSortedMap().entries
                .joinToString(",") { "${it.key}:${it.value}" }
        ).joinToString("\n") + "\n"

        destination.writeText(text, Charsets.UTF_8)
        println("Created: ${destination.name}")
    }
}

abstract class CopyManifest : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFile: RegularFileProperty

    @get:OutputDirectory
    abstract val destinationDirectory: DirectoryProperty

    @TaskAction
    fun copy() {
        val source = sourceFile.get().asFile
        val targetDir = destinationDirectory.get().asFile
        targetDir.mkdirs()
        targetDir.resolve(source.name)
            .writeText(source.readText(Charsets.UTF_8), Charsets.UTF_8)

        val firstLine = source.useLines { it.first() }
        println("Copied: ${source.name}")
        println("First line: $firstLine")
    }
}

val generateManifest = tasks.register<GenerateManifest>("generateManifest") {
    modules.convention(listOf("api", "worker"))
    modules.add("web")

    tags.convention(setOf("stable"))
    tags.add("verified")

    labels.convention(mapOf("format" to "text"))
    labels.put("lang", "vi")

    manifestFile.set(layout.buildDirectory.file("generated/manifest.txt"))
}

tasks.register<CopyManifest>("copyManifest") {
    // No manual dependsOn needed: wire the producer task's output directly.
    sourceFile.set(generateManifest.flatMap { it.manifestFile })

    destinationDirectory.set(layout.buildDirectory.dir("processed"))
}
```

Run from the project root (Linux/macOS):

```bash
./gradlew copyManifest --no-configuration-cache --console=plain -q
```

Windows PowerShell equivalent:

```powershell
.\gradlew.bat copyManifest --no-configuration-cache --console=plain -q
```

On the **first run** when no outputs exist yet, no other build logic adds console output, and the tasks execute, the lines printed by the two task actions are:

```text
Created: manifest.txt
Copied: manifest.txt
First line: modules=api,worker,web
```

Gradle creates two outputs:

```text
build/
├── generated/
│   └── manifest.txt
└── processed/
    └── manifest.txt
```

Contents of both files:

```text
modules=api,worker,web
tags=stable,verified
labels=format:text,lang:vi
```

**Step-by-step analysis:**

1. `tasks.register<GenerateManifest>` registers the task using configuration avoidance. Inside the closure, `convention` sets defaults for the collections and `add`/`put` contribute extra values.
2. `manifestFile.set(layout.buildDirectory.file(...))` sets the output file using a `Provider<RegularFile>`.
3. `generateManifest` is a `TaskProvider<GenerateManifest>`, not yet a task forced to execute.
4. `generateManifest.flatMap { it.manifestFile }` returns a provider for the producer task's output file. Assigning this provider to `sourceFile` retains **producer task** metadata.
5. When requesting `copyManifest`, Gradle understands the input file is produced by `generateManifest`, so it schedules the producing task **before** the copy task. This is a meaningful **implicit task dependency**, removing the need to manually add `dependsOn("generateManifest")`.
6. `@Input` tracks the three collection values; `@OutputFile` records the manifest; `@InputFile` + `@PathSensitive` describes the consumed file; `@OutputDirectory` describes the directory holding the copy.
7. Only inside `@TaskAction` do we call `get().asFile` and use `writeText`/`readText`/directory creation APIs.
8. On a repeated run with unchanged inputs/outputs, Gradle may mark the tasks **UP-TO-DATE** and **not print** the task action lines. This is the right result, not missing output.

The example writes task types directly inside the build script for ease of learning. In larger builds, place task types in convention plugins or `build-logic`/`buildSrc` for easier testing and reuse.

### Why Not Point Both Tasks to the Same Path?

If `copyManifest` independently called `file("build/generated/manifest.txt")` and added `dependsOn`, Gradle would only see two disconnected pieces of information. If the output file is renamed or the build directory changes, the paths easily drift out of sync. Wiring via `generateManifest.flatMap { it.manifestFile }` uses **the producer task's output property as the single source of truth** and maintains the dependency relationship.

## 9. Reading an Input Directory from a Directory-Producing Task

Suppose one task generates an output directory exposed via `generatedDirectory: DirectoryProperty`, and the next task needs to read the entire directory. The pattern inside the consuming task's configuration closure is:

```kotlin
// producer: TaskProvider<Producer> with generatedDirectory: DirectoryProperty
// consumer: task with sourceDirectory: DirectoryProperty annotated with @InputDirectory
sourceDirectory.set(producer.flatMap { it.generatedDirectory })
```

This is an **illustrative code pattern**, not a standalone runnable file since the two task types are not defined here. It shows that `DirectoryProperty` participates in implicit task dependencies just like `RegularFileProperty`.

If only consuming **a single file** created by a producer inside a directory, it is best for the producer to declare an exact `@OutputFile` for that file. Only use `sourceDirectory.set(producer.flatMap { it.generatedDirectory })` when the consumer's purpose is genuinely processing **the whole directory**. Do not read a huge directory when the task only needs one file.

For multiple independent input files, prefer `ConfigurableFileCollection` with `@InputFiles` or `@Classpath` when it represents a classpath, so Gradle accurately tracks files and producer tasks.

## 10. Choosing Annotations with the Right Meaning

Managed properties are self-describing in terms of type, yet **Gradle still needs annotations** on custom tasks to classify inputs and outputs.

| Task Property | Common Annotation | Gradle Tracks |
| --- | --- | --- |
| `Property<String>` | `@Input` | A configuration value |
| `ListProperty<String>` | `@Input` | Contents of the list |
| `SetProperty<String>` | `@Input` | Values in the set |
| `MapProperty<String,String>` | `@Input` | Entries in the map |
| Input `RegularFileProperty` | `@InputFile` | Input file |
| Input `DirectoryProperty` | `@InputDirectory` | Input directory |
| Output `RegularFileProperty` | `@OutputFile` | File produced by task |
| Output `DirectoryProperty` | `@OutputDirectory` | Directory produced by task |
| Input `ConfigurableFileCollection` | `@InputFiles` or `@Classpath` | Multiple files/classpath |
| Possibly absent input | `@Optional` + input annotation | Allows optional value; task handles absence |

Kotlin uses **`@get:...`** on abstract property getters, such as `@get:InputFile`, `@get:OutputDirectory`.

With `@InputFile`/`@InputDirectory`, consider `@PathSensitive(PathSensitivity.RELATIVE)` or `NAME_ONLY`/`NONE` depending on semantics. `RELATIVE` is often appropriate when relative paths of inputs matter for detecting changes; `ABSOLUTE` can make builds less relocatable. Choosing the wrong path sensitivity can cause under- or over-invalidation in up-to-date checks.

**Output properties are not input properties.** Do not mark a write-only file as `@InputFile` before it exists; Gradle may validate the missing input and fail. Do not annotate a `MapProperty<String,String>` with `@OutputFiles`: those are configuration values, not a set of output files.

## 11. Optional Values: Absent, Empty, and Non-Existent Files

These three states are distinct:

| State | Example | Meaning |
| --- | --- | --- |
| **Absent** provider/property | Not `set`, no `convention`; `orNull` returns null | No configured value yet |
| **Empty but present** collection | `modules.empty()` or `modules.set(emptyList())` | Valid configured value representing an empty list |
| **Present file location whose file does not exist yet** | `outputFile.set(layout.buildDirectory.file("new.txt"))` | Location is known; content will be created by a task later |

This distinction is critical: `isPresent` on `RegularFileProperty` reports **whether the property has a configured location**, rather than checking `File.exists()`. For genuinely optional inputs, for example:

```kotlin
@get:Optional
@get:InputFile
abstract val optionalConfig: RegularFileProperty
```

In `@TaskAction`, handle it like this:

```kotlin
val config: File? = optionalConfig.orNull?.asFile
if (config != null) {
    // Read only if this is a configured and valid input
}
```

This is a **fragment inside a custom task**, not a standalone snippet. `@Optional` allows the property **to have no value**; it **does not treat a configured path that does not exist on disk as valid**. If you want a task to skip when input files are empty, `@SkipWhenEmpty` is a separate concept applicable to compatible file input types.

In Kotlin, `getOrNull()`, `orNull`, `isPresent`, and `getOrElse(default)` are ways to read providers; choose defaults based on domain logic rather than simply masking “missing required configuration” errors.

## 12. Up-to-Date, Build Cache, and Configuration Cache

The two cache mechanisms and up-to-date checks have different scopes:

- **Up-to-date checks**: rely on task inputs/outputs to decide whether the action needs to run in a given build.
- **Build Cache**: can store/reuse outputs of cacheable tasks. Having `@OutputFile` or `@OutputDirectory` alone **does not guarantee** a task is cached.
- **Configuration Cache**: stores configuration and the task graph to avoid re-evaluating settings/build scripts on subsequent compatible builds.

Managed properties help Gradle model inputs/outputs; they **do not** automatically make a task pure, deterministic, or cacheable. A custom task that caches reliably must still declare all inputs accurately, avoid hidden dependencies, and produce reproducible outputs.

### Avoid Using `Project` from Task Actions

Discouraged pattern:

```kotlin
tasks.register("badAction") {
    doLast {
        val output = project.file("build/report.txt")
        output.writeText("hello")
    }
}
```

This action accesses `Project` during Execution, which can violate Configuration Cache requirements. Furthermore, the output is not declared with `@OutputFile` or `outputs.file(...)`, so Gradle lacks a complete output model.

Better approach: define a task type with a `RegularFileProperty`, annotate it with `@OutputFile`, and configure it using `layout.buildDirectory.file(...)` as in section 8. When the action runs, it uses only managed properties.

### Do Not Read Providers Too Early

```kotlin
// Not recommended: forcing into a File during configuration
val outputPath = layout.buildDirectory.file("results/log.txt").get().asFile
```

This loses laziness at that call site and locks down the output location prematurely. When passing to a task, write:

```kotlin
// Inside closure having property outputFile: RegularFileProperty
outputFile.set(layout.buildDirectory.file("results/log.txt"))
```

Read `outputFile.get().asFile` **inside the task action** when you actually need to interact with the file.

### A Provider Does Not Automatically Make Gradle Run a Task

`layout.buildDirectory.file("results/log.txt")` is only a provider for a file **location**; Gradle cannot automatically know which task creates that file without a producer link. To infer the dependency, connect the consumer to the **output property provider on the producer task** (with appropriate input/output annotations), rather than merely passing two matching paths.

## 13. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `No value has been specified for property ...` | Required `Property` has neither `set` nor `convention` | Declare input/output when registering task; check for absent provider |
| `input file does not exist` | `@InputFile` used but file missing; producer not wired or source path wrong | Wire `producer.flatMap { it.outputFile }` properly; verify source file and annotation |
| Configured output path has `isPresent` true even though file does not exist | Confusing property state with filesystem state | Check output after the task runs; do not use `isPresent` to test disk existence |
| `get()` throws exception during Configuration | Read too early or provider has no value | Pass provider to another property; use `convention`/`orElse` when a default makes sense |
| Changing `buildDirectory` does not update task output | Hardcoded path concatenation or early `.get()` | Use `layout.buildDirectory.file/dir` and keep the provider |
| Consumer runs before producer or reports missing input | Used the same path without passing producer's output property | Use `producer.flatMap { it.outputFile }` to preserve the dependency |
| Multiple files needed, but `RegularFileProperty` used | Type represents **a single** file | Use `ConfigurableFileCollection`/`@InputFiles` |
| Adding items to list fails with `get().add(...)` | Mutating returned list rather than managed property | Use `ListProperty.add` or `addAll` |
| Duplicates vanish from `SetProperty` | Set keeps only unique elements | Choose `ListProperty` if duplicates matter |
| Reading map missing key via `get()` | Key provider is absent | Use `getting(key).orElse(default)` or fail deliberately |
| Replacing list with `set` wipes out plugin contributions | `set` replaces the entire collection | Use `convention`, `add`/`addAll` for composition as needed |
| Gradle skips task on second run | Inputs/outputs unchanged, task is `UP-TO-DATE` | Usually a valid optimization; change an input or inspect output |
| Output file written but build cache not used | Output annotation does not automatically make task cacheable | Review cacheability policy and check whether task is deterministic/relocatable |
| Configuration Cache fails when action accesses `project` | Task action captures unsupported objects at execution | Move needed data into managed task properties |
| `@OutputDirectory` and `@OutputFile` manage overlapping nested output trees | Overlapping output declarations cause ownership ambiguity | Design each task to own distinct outputs; avoid multiple tasks writing one location |
| Build differs on Windows vs. Linux | Hardcoded path separators or absolute paths | Use `layout.projectDirectory`, `layout.buildDirectory`, `RegularFile`/`Directory` |

## 14. Design Notes for Multi-Module Projects

In a multi-project Gradle build, `layout.buildDirectory` and `layout.projectDirectory` belong to **the Project where the script/task is configured**. When `:app` needs an output from `:library`, do not guess `"../library/build/..."`; use a provider produced by an appropriate task, a convention plugin, or a supported mechanism for sharing artifacts across projects.

Depending on context, outputs can be published via **outgoing configurations** and consumed as **project dependencies**. This is a better boundary between projects than directly reaching into another project's task internals. The internal example in section 8 only illustrates **a producer and consumer in the same project**, where wiring a TaskProvider to a task property is straightforward.

If a shared plugin needs to set a default output:

```kotlin
// Inside task configuration with outputDirectory: DirectoryProperty
outputDirectory.convention(layout.buildDirectory.dir("generated/my-plugin"))
```

A consuming build script can `set` a different location if the API allows it. When both plugins and build scripts should contribute multiple items, pick `ListProperty`/`SetProperty`/`MapProperty` over an opaque `Property<List<...>>`.

When a task generates multiple files under a single output directory, use `@OutputDirectory` if **the entire directory is output owned by that task**. When a task creates only one file, `@OutputFile` is more accurate; avoid marking a shared `build/` directory used by many tasks as the sole output of one task.

## 15. Self-Check Questions and Exercises

**Question 1.** Does `layout.buildDirectory.file("a.txt")` return a `RegularFileProperty` or a `Provider<RegularFile>`?

**Answer:** It returns `Provider<RegularFile>`. `layout.buildDirectory` itself is a `DirectoryProperty`. You can `set` this provider on a task's `RegularFileProperty`.

**Question 2.** If `RegularFileProperty.isPresent` returns `true`, does that guarantee the file is already on disk?

**Answer:** No. It reflects that a location is configured/present, not that the file exists.

**Question 3.** A task creates `report.txt`; another task reads that file. How can Gradle infer the dependency automatically?

**Answer:** The producer declares `@OutputFile abstract val reportFile: RegularFileProperty`, the consumer declares `@InputFile abstract val sourceFile: RegularFileProperty`, and configuration wires `sourceFile.set(producer.flatMap { it.reportFile })`.

**Question 4.** What is the difference between `ListProperty.add("x")` and `ListProperty.set(listOf("x"))`?

**Answer:** `add` contributes an item to the current set of values; `set` replaces the entire list with an explicit value. Use `convention` to supply an overridable default.

**Question 5.** Should you use `SetProperty<String>` or `ListProperty<String>` when iteration order and duplicate elements matter?

**Answer:** `ListProperty<String>`, because a set removes duplicates. Even if order is not part of the business contract, explicitly sorting before writing output keeps builds deterministic.

**Question 6.** How does `MapProperty<String,String>.getting("mode")` differ from `map.get()["mode"]`?

**Answer:** `getting("mode")` returns a `Provider<String>` for the key's value; `get()["mode"]` reads the map immediately, performs a lookup, and yields a nullable Kotlin result. You can wire `getting` into another managed property.

**Question 7.** A task only needs a single file `config.yml`. Should you use `@InputDirectory` on `config/` or `@InputFile` on the specific file?

**Answer:** If it truly only reads that file, use `@InputFile RegularFileProperty` with an appropriate path sensitivity so inputs stay accurate and avoid tracking the entire directory unnecessarily.

**Question 8.** Is having a task action write to `layout.buildDirectory.file("x.txt")` recommended?

**Answer:** Do not access `ProjectLayout` via `project` from an action. Configure an `@OutputFile RegularFileProperty` beforehand so the action only reads `outputFile.get().asFile`. This better supports Configuration Cache and declares outputs clearly.

**Question 9.** Does adding `@OutputDirectory` mean Gradle automatically guarantees build caching works?

**Answer:** No. The property only describes the output. Build caching has separate requirements around cacheability, inputs, reproducibility, and task implementation safety.

## 16. Official References

- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): managed properties, Provider/Property, and Gradle-managed value types.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task property types, `@InputFile`, `@InputDirectory`, `@OutputFile`, `@OutputDirectory`, and `@TaskAction`.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): input/output wiring, collection property types, and task design practices.
- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): file providers, project layout, paths, Copy/Sync, and output directories.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): wiring, transforming, and accessing providers.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): limitations when task actions access `Project` and unsupported data.
- [Gradle API — RegularFileProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/file/RegularFileProperty.html), [DirectoryProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/file/DirectoryProperty.html), [ListProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ListProperty.html), [SetProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/SetProperty.html), [MapProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/MapProperty.html): APIs and behavior of each type.
