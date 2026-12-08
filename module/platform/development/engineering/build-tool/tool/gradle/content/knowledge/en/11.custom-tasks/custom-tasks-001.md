# When to Use Built-in Tasks and When to Create a Custom Task Type in Gradle

## 1. The core question: reuse or build your own?

Gradle uses a **task** to describe a unit of work during the build: compiling, testing, copying files, packaging, generating source code, checking quality, or publishing artifacts. When needing to add a job, beginners often immediately write:

~~~kotlin
tasks.register("viecMoi") {
    doLast {
        // Custom work
    }
}
~~~

This approach is valid for very small operations, but **it is not always the best choice**. Gradle already has many **task types** and plugins specialized for handling common jobs. When reusing them, we get input/output APIs, execution rules, integration capabilities, and pre-designed optimizations. You should only create a **custom task type** when the business logic truly does not match any existing task, or when you need a build component with a clear contract and long-term reusability.

This lesson helps you choose among four options:

1. **Configure a task already created by a plugin**: for example `test`, `compileJava`, `jar`.
2. **Register another instance of a built-in task type**: `Copy`, `Sync`, `Zip`, `Delete`, `JavaExec`, etc.
3. **Register a simple task with `doLast` or `doFirst`**: suitable when the job is small, local, and does not have a complex input/output model.
4. **Write a custom task type** extending `DefaultTask`, declaring properties and `@TaskAction`: suitable for specific logic requiring contract validation, laziness, reusability, and build optimization.

**Short selection rule:** prioritize existing plugins/tasks; if only a new run case is missing, register another **instance** of that type; only when the work is genuinely different in nature and needs its own model should you write a **task type**.

## 2. How do task, task type, and task instance differ?

Three concepts need to be separated:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Task** | `test`, `jar`, `copyDocs` | Named unit of work in the build graph |
| **Task type** | `Test`, `Jar`, `Copy`, `DefaultTask`, `UppercaseTextTask` | Object type defining the API and behavior of a task |
| **Task instance** | Task named `copyDocs` of type `Copy` | A specific task registered/configured from a type |
| **Task action** | `doLast { ... }` or a method with `@TaskAction` | The work Gradle runs when executing the task |
| **TaskProvider<T>** | Return value from `tasks.register<Copy>(...)` | Handle used to configure/retrieve a task lazily |

One type can be used for multiple instances:

~~~kotlin
tasks.register<Copy>("copyGuides") {
    from("docs/guides")
    into(layout.buildDirectory.dir("guides"))
}

tasks.register<Copy>("copySamples") {
    from("docs/samples")
    into(layout.buildDirectory.dir("samples"))
}
~~~

Both tasks above belong to the **same type `Copy`**, but have different names, sources, and destinations. You do not need to write two custom task classes to perform two copy operations. When running `copyGuides`, Gradle does not automatically run `copySamples`, unless the dependency graph has a relationship requiring it.

Each task can belong to a plugin: for example, the `java` plugin typically creates tasks related to compiling/testing/packaging JARs. **Configuring an existing task** differs from **registering a new task**, and both differ from **defining a new task type class**.

## 3. Decision table: which approach for which job?

| Need | Preferred approach | Why? |
| --- | --- | --- |
| Running unit tests on JUnit Platform | Configure the `Test` task created by the Java plugin | `Test` already knows how to run tests, reporting, classpath, test filters |
| Changing Java compilation encoding | Configure `JavaCompile` | Avoids rewriting the compiler integration |
| Copying resources from directory A to B | `Copy` | Already has `from`, `into`, filters, copy specs |
| Synchronizing destination directory with source, removing extra files | `Sync` | Has synchronization semantics, no need to delete files manually |
| Creating a ZIP archive | `Zip` | Has archive, filename, and destination APIs |
| Deleting temporary outputs with a defined scope | `Delete` | Has delete API; requires careful path handling |
| Running a Java main class | `JavaExec` or the `application` plugin | Has classpath/JVM args/main class APIs |
| Just printing local usage instructions | Plain task with `doLast` | Minimal code, no need to create a class |
| Generating files from a proprietary data format | Custom task type if no suitable plugin exists | Needs dedicated inputs/outputs and action |
| Validating an organization's custom schema across hundreds of modules | Task type + shared plugin | Provides a typed contract and reusability |
| Uploading, deploying, calling APIs with side effects | Prefer dedicated plugin or task without arbitrary caching | Needs retries, authentication, permissions, side effects |
| Creating multiple tasks with the same logic but different sources/destinations | One task type + multiple instances | Avoids duplicating logic |

### 5-question decision process

1. **Does Gradle or an official plugin already have a task that does this job?** If yes, configure it.
2. **Does a built-in task type fit completely, just needing another run case?** Create another instance via `tasks.register<Type>`.
3. **Is the work small, one-off, and without a need for an input/output contract or reuse?** `doLast` may be enough.
4. **Is there custom logic, input/output files, multiple parameters, or sharing across modules?** Create a task type class with properties and `@TaskAction`.
5. **Is there a third-party plugin that already solves the problem better?** Evaluate the plugin's reliability, maintenance, version compatibility, permissions, and necessity; do not reimplement a complex system just because you have not explored existing plugins.

The goal is not to minimize line count at all costs, but to have a **clear, predictable, and maintainable build model**.

## 4. Use built-in tasks when you only need to configure behavior

A Java project usually does not need custom tasks to compile, test, and create a JAR. Gradle plugins already provide them.

Example **`build.gradle.kts`**:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

- `plugins { java }` applies the Java plugin, creating the source sets model and required tasks.
- `tasks.withType<JavaCompile>().configureEach` configures Java compilation tasks without replacing Gradle's compilation logic.
- `tasks.withType<Test>().configureEach` only configures how tests are run. It **does not automatically add** JUnit 5 dependencies: for tests to actually run, the project must still declare the appropriate test dependencies.
- `configureEach` configures lazily, applying to tasks of the target type without forcing all instances to be realized eagerly.

If you only want to configure the task named `test`:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

The difference: `named<Test>("test")` targets only the task named `test`; `withType<Test>().configureEach` targets all tasks of type `Test`.

**When not to create a custom task type?** When the requirement is simply changing `options.encoding`, adding compiler arguments, adjusting test filtering, or configuring a JAR manifest. These already reside in the built-in task APIs.

## 5. Registering a new instance of a built-in type: Copy, Zip, Sync

Suppose you have a `docs` directory and want to bring the documentation into the build directory, then create an archive. No custom task type is needed.

**Standalone `build.gradle.kts` file:**

~~~kotlin
import org.gradle.api.tasks.Copy
import org.gradle.api.tasks.bundling.Zip

tasks.register<Copy>("copyDocs") {
    group = "documentation"
    description = "Copy the docs directory into build/docs-copy"
    from("docs")
    into(layout.buildDirectory.dir("docs-copy"))
}

tasks.register<Zip>("zipDocs") {
    group = "documentation"
    description = "Package docs as a ZIP file"
    from("docs")
    archiveFileName.set("docs.zip")
    destinationDirectory.set(layout.buildDirectory.dir("archives"))
}
~~~

Create the file `docs/hello.txt` beforehand using an editor, with content `Hello Gradle`, then run:

~~~bash
# Linux/macOS
./gradlew copyDocs
./gradlew zipDocs
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat copyDocs
.\gradlew.bat zipDocs
~~~

When the input contains the file and the build directory remains at its default, the typical outputs are:

~~~text
build/docs-copy/hello.txt
build/archives/docs.zip
~~~

These are **output paths**, not fixed stdout from Gradle. Depending on project/Gradle configuration, the console will also show `> Task :...` lines, up-to-date notices, or warnings.

Analysis:

- `Copy` already knows how to copy; `from` and `into` are task **configuration code**, not executing the copy immediately when the build script is evaluated.
- `Zip` already knows how to package; `archiveFileName` and `destinationDirectory` are output configuration properties.
- `layout.buildDirectory.dir(...)` is a provider pointing to a path inside the build directory managed by Gradle, which is better than hardcoding full absolute paths.
- `copyDocs` and `zipDocs` are independent. One task does not automatically run after the other unless there is a `dependsOn` or appropriate model relationship.

### 5.1. Sync is not the same as Copy

`Sync` is like a copy operation with added semantics to **synchronize the destination with the source content set**; files no longer present in the source may be removed from the destination. Use it when the destination directory is a staging area **exclusively owned by the task**:

~~~kotlin
import org.gradle.api.tasks.Sync

tasks.register<Sync>("stageDocs") {
    from("docs")
    into(layout.buildDirectory.dir("staged-docs"))
}
~~~

**Warning:** do not point `Sync` at a directory containing user data or a shared directory. It may delete extra files in the destination area so the result matches the source. If you only need to copy additional files without managing the entire destination area, `Copy` is more appropriate.

### 5.2. Delete needs a restricted scope

~~~kotlin
import org.gradle.api.tasks.Delete

tasks.register<Delete>("removeGeneratedScratch") {
    delete(layout.buildDirectory.dir("scratch"))
}
~~~

This is an example using a built-in type for deletion. Only delete output directories managed by the build; avoid paths based on unvalidated inputs or untrusted environment variables. In real projects, prefer the `clean` task provided by plugins when wanting to clean normal build outputs.

## 6. When is a plain task with doLast appropriate?

Not every small job needs a class. For pure Gradle learning exercises, printing a message, or a short orchestration task, `tasks.register` combined with `doLast` is enough.

**Runnable `build.gradle.kts` file:**

~~~kotlin
tasks.register("helloBuild") {
    group = "help"
    description = "Print a short build greeting"

    doLast {
        println("Hello from Gradle")
    }
}
~~~

Run:

~~~bash
./gradlew -q helloBuild
~~~

On PowerShell:

~~~powershell
.\gradlew.bat -q helloBuild
~~~

Stdout line printed by the task:

~~~text
Hello from Gradle
~~~

A `doLast { ... }` block is an **action registered** on the task; code inside it does not run merely because Gradle configures the build. `group` and `description` belong to **task configuration code**; they help make the task easy to find in `./gradlew tasks`.

Using a plain task makes sense when:

- The work is very small and specific to the current project.
- There is no need to validate many inputs/parameters.
- There is no need for an output model, incremental build, or Build Cache.
- There is no need to reuse the logic across multiple modules.

**Do not stretch this style** to read many files, process complex data, make network calls, or write multiple outputs without declaring inputs/outputs. A `doLast` task without outputs is normally considered by Gradle as needing to run whenever requested; having logic inside `doLast` does not automatically provide up-to-date or caching mechanisms.

### 6.1. Anti-pattern: doing work in the configuration phase

The following snippet **should not be used** in real builds:

~~~kotlin
tasks.register("generateReport") {
    // DO NOT: perform IO immediately when the task is realized.
    val data = file("data/input.txt").readText()

    doLast {
        println(data.length)
    }
}
~~~

Reading the file sits right inside the **task configuration code**, not the action, causing Gradle to read it early even when only planning or when some tool realizes the task. The data is also captured in the closure; this makes reasoning about the Configuration Cache harder.

To handle files properly: put **I/O in execution**, expose inputs/outputs to Gradle, and do not access `Project`/script objects inside the action if incompatible with the Configuration Cache; the sustainable approach is a typed custom task type.

## 7. When do you need a custom task type?

Create a custom task type when the work has a **distinct nature**, is not adequately supported by built-in task types, and needs one or more characteristics:

1. **Typed contract:** input files, output files, processing modes, options, flags, or multiple properties with clear validation.
2. **Incremental/up-to-date:** Gradle needs to know which inputs affect which outputs to skip unchanged work.
3. **Build Cache:** clear cache conditions are needed when the task is genuinely deterministic and results can be reused.
4. **Reusability:** multiple modules register the same task type with different inputs/outputs.
5. **Testing build logic:** separating a class, task action, and configuration for easier maintenance, independent testing, or packaging into a plugin.
6. **Configuration Cache:** avoiding actions that capture non-serializable objects, using managed properties/providers according to Gradle's mechanism.
7. **Separation of concerns:** the task type defines **how to do it**, while the build script specifies **what data to do it with**.

Reasonable example: an organization's tool needs to read a text file, transform its contents according to internal rules into an output file, and be used across multiple subprojects. If no suitable plugin exists, a custom `UppercaseTextTask` helps clearly define inputs/outputs and the action.

Examples **not worth** creating a separate class for: just adding a file copy via `Copy`, changing a ZIP format via `Zip`, or configuring the `Test` task already created by the Java plugin.

## 8. Complete example: custom task type with InputFile, OutputFile, and TaskAction

This example takes a UTF-8 file, converts all letters to uppercase, and writes to another UTF-8 file. The logic is small enough to understand while demonstrating the structure of a real custom task type.

### 8.1. Declaring the type in build.gradle.kts

**`build.gradle.kts` file (standalone):**

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class UppercaseTextTask : DefaultTask() {

    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFile: RegularFileProperty

    @get:OutputFile
    abstract val destinationFile: RegularFileProperty

    @TaskAction
    fun convert() {
        val original = sourceFile.get().asFile.readText(Charsets.UTF_8)
        val output = destinationFile.get().asFile

        output.parentFile.mkdirs()
        output.writeText(original.uppercase(), Charsets.UTF_8)
    }
}

tasks.register<UppercaseTextTask>("uppercaseMessage") {
    group = "generation"
    description = "Convert a UTF-8 text file to uppercase"

    sourceFile.set(layout.projectDirectory.file("data/message.txt"))
    destinationFile.set(
        layout.buildDirectory.file("generated/message-uppercase.txt")
    )
}
~~~

**Inside the `UppercaseTextTask` class:**

- `DefaultTask` is the base class for custom tasks.
- `@get:InputFile` declares `sourceFile` as an input file that Gradle needs to track.
- `@get:PathSensitive(PathSensitivity.RELATIVE)` describes how Gradle considers the path portion of the input file; a relative path avoids locking the cache completely to the workspace's absolute path when semantics permit.
- `@get:OutputFile` declares the result file.
- `RegularFileProperty` is a managed property for files; Gradle supports laziness and property validation.
- `@TaskAction` marks the method Gradle invokes when the task actually executes.
- `@CacheableTask` declares that the task type can use the Build Cache. **Only mark this when the output is a deterministic function of the declared inputs**. In this example, the input is file contents and the output is an uppercase string via Kotlin API; it does not depend on network or clock.

**Instance registration:**

- `tasks.register<UppercaseTextTask>("uppercaseMessage")` creates a task provider of the new type.
- `sourceFile.set(...)` and `destinationFile.set(...)` configure the data to read/write; they do not convert the file at configuration time.
- `layout.projectDirectory.file(...)` points to an input in the project; `layout.buildDirectory.file(...)` is a provider for output inside the build directory.

### 8.2. Preparing input and testing

Manually create the UTF-8 file **`data/message.txt`** (UTF-8 without BOM) in the project, with exact content:

~~~text
hello gradle
~~~

Then run:

~~~bash
# Linux/macOS
./gradlew uppercaseMessage --console=plain
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat uppercaseMessage --console=plain
~~~

Read the output file `build/generated/message-uppercase.txt`. Exact content:

~~~text
HELLO GRADLE
~~~

This line is **file content**, not stdout printed by the task; the task does not use `println`. On the console, Gradle displays task names/statuses depending on the build run and version, such as actually executing, `UP-TO-DATE`, or `FROM-CACHE`.

On subsequent runs, if inputs/outputs have not changed and Gradle has the necessary state, the task can be marked `UP-TO-DATE`. To test the Build Cache mechanism, you can run:

~~~bash
./gradlew uppercaseMessage --build-cache
~~~

The `--build-cache` flag enables using the Build Cache for the invocation; it **does not guarantee** a cache hit every time. The task may need to run to create a cache entry on the first run, or if the build has input/implementation changes.

### 8.3. Trying multiple instances of the same type

If you have two different input files, you just register another task, **without copying the entire convert method**:

~~~kotlin
tasks.register<UppercaseTextTask>("uppercaseNotes") {
    sourceFile.set(layout.projectDirectory.file("data/notes.txt"))
    destinationFile.set(
        layout.buildDirectory.file("generated/notes-uppercase.txt")
    )
}
~~~

This is an **additional snippet** for the file in section 8.1 (since it uses the already-declared `UppercaseTextTask` type). Each instance has its own input/output, but shares the same implementation. When adding instances, ensure that outputs are not written to the same path by two different tasks; overlapping outputs make results and caching unpredictable.

## 9. Why must inputs/outputs be declared?

Gradle cannot know what custom code does if you merely read and write files using Java/Kotlin APIs without declaring them. Annotations help Gradle know:

- Which inputs can cause the result to change.
- Which outputs belong to the task.
- Whether the task can be skipped as `UP-TO-DATE` or needs to rerun.
- Whether results can be stored/restored in the Build Cache.
- Whether the task is properly validated before running.

Some annotations to recognize:

| Annotation / type | Purpose | Example |
| --- | --- | --- |
| `@Input` | Data value, flag, or option | `Property<String>`, `Property<Boolean>` |
| `@InputFile` | A single input file | `RegularFileProperty` |
| `@InputFiles` | Multiple input files | `ConfigurableFileCollection` |
| `@InputDirectory` | Input directory | `DirectoryProperty` |
| `@Classpath` | A classpath; applies appropriate normalization | Task dependency classpath |
| `@PathSensitive` | Specifies how paths contribute to the fingerprint | `PathSensitivity.RELATIVE` |
| `@OutputFile` | Output file | `RegularFileProperty` |
| `@OutputDirectory` | Output directory | `DirectoryProperty` |
| `@Nested` | Complex object containing properties further analyzed by Gradle | Typed option group |
| `@Internal` | Does not participate in the input/output model | Property for internal use only, does not determine output |
| `@Optional` | Input is valid when absent | Only use with properties allowed to be absent by contract |
| `@TaskAction` | Method performing the task's work | `fun convert()` |

Do not mark a property that truly affects the output as `@Internal` just to avoid validation errors; that can lead to stale results being wrongly reused.

**Inputs with sensitive content:** do not arbitrarily put secrets into outputs, task logs, or caches; for sensitive data, review cache policies and CI isolation. Do not treat `@Input` as a secret vault.

### 9.1. @CacheableTask is not a "quick toggle" for everything

Only mark a task type as cacheable when:

1. The output can be completely reproduced from the declared inputs, implementation version, and modeled influencing environment.
2. It does not rely on wall-clock time, uncontrolled random numbers, network state, or undeclared external data.
3. It produces no side effects outside the declared outputs.
4. Reusing outputs on another machine is valid and safe.

Tasks that publish artifacts, send emails, deploy, modify server state, or perform external transactions are usually **not suitable** for caching outputs like a file transformation. Use dedicated plugins or custom tasks with clear semantics for idempotency, credentials, retries, and failures; do not attach `@CacheableTask` just to speed things up.

## 10. Where to place task types: build.gradle.kts, buildSrc, or a separate plugin?

Placing the class in the build script as in section 8 helps you learn quickly, but when build logic grows you should separate the code:

| Placement | Suitable when | Notes |
| --- | --- | --- |
| `build.gradle.kts` | Demos, a single small task, and only one project | Hard to reuse broadly; scripts bloat if there are many classes |
| `buildSrc/src/main/kotlin/` | Logic used within the same multi-project build | `buildSrc` is a separate build; changes can impact configuration across projects |
| Included build/convention plugins like `build-logic` | Multiple modules need shared rules | Can be tested, versioned, and keeps clear boundaries |
| Standalone Gradle plugin | Logic needs to be shared across repositories or organizations | Requires maintaining APIs, tests, distribution, and compatibility |

**Example structure when separating build logic:**

~~~text
my-project/
├── settings.gradle.kts
├── build.gradle.kts
├── data/
│   └── message.txt
└── buildSrc/
    ├── build.gradle.kts
    └── src/main/kotlin/
        └── UppercaseTextTask.kt
~~~

Here, the class sits in `UppercaseTextTask.kt` and the build script only registers the task/configures properties. This is an **illustrative diagram**, not a complete buildSrc setup: when actually separating code, buildSrc needs appropriate Gradle plugins/dependencies, class declarations, packages, and corresponding imports. Across multiple repositories, convention plugins or dedicated plugins are usually easier to control than copy/pasted script snippets.

The choice of placement depends on the scope of reuse. **Creating a custom type** does not automatically require **publishing a separate plugin** from the start.

## 11. Comparing Kotlin DSL and Groovy DSL for task types

If only using built-in tasks, the two DSLs differ mainly in syntax.

**Kotlin DSL:**

~~~kotlin
import org.gradle.api.tasks.Copy

tasks.register<Copy>("copyDocs") {
    from("docs")
    into(layout.buildDirectory.dir("docs-copy"))
}
~~~

**Groovy DSL:**

~~~groovy
tasks.register('copyDocs', Copy) {
    from 'docs'
    into layout.buildDirectory.dir('docs-copy')
}
~~~

For custom task types, Kotlin commonly uses abstract properties and getter annotations:

~~~kotlin
@get:InputFile
abstract val sourceFile: RegularFileProperty

@TaskAction
fun convert() {
    // Perform the work
}
~~~

In Groovy, an equivalent type can declare abstract getters/properties and Gradle annotations; the syntax differs, but **Gradle's contract regarding inputs/outputs/actions does not change**. Do not use Groovy method call syntax in `.gradle.kts` files; Kotlin DSL enforces API types and overloads.

Consult the exact documentation for the task type rather than assuming that because both have `{ ... }` braces the syntax inside is completely identical.

## 12. Lazy configuration: register, named, and configureEach

Custom task types should be combined with **Task Configuration Avoidance** to avoid creating/configuring every task too early.

~~~kotlin
val docsCopy = tasks.register<Copy>("docsCopy") {
    from("docs")
    into(layout.buildDirectory.dir("docs-copy"))
}

tasks.register("prepareDocs") {
    dependsOn(docsCopy)
}
~~~

This is a snippet using `Copy` and `Task` in a build script, illustrating the use of **`TaskProvider`** in a dependency relationship. `dependsOn(docsCopy)` tells Gradle that when running `prepareDocs`, `docsCopy` must be executed first if needed. An unselected task still will not run its action automatically.

Common APIs:

- `tasks.register<Type>("name") { ... }`: registers a new task lazily.
- `tasks.named<Type>("name") { ... }`: configures an already-registered task by type and name.
- `tasks.withType<Type>().configureEach { ... }`: configures tasks of a type lazily.
- `tasks.getByName("name")` and some `create(...)` APIs: can realize tasks early; avoid using them merely to access properties configurable via providers.

**Important distinction:** code inside `register`/`named` blocks is used for **configuration** when the task is realized; `doLast` or `@TaskAction` does work when the task **executes**, and may not run if the task is already `UP-TO-DATE`, restored `FROM-CACHE`, skipped, or not in the task graph.

## 13. Configuration Cache and custom task types

The **Configuration Cache** stores part of the build configuration model for reuse in subsequent runs. For custom task types:

- Declare inputs/outputs as managed properties and providers.
- Avoid reading files, opening network connections, writing outputs, or performing heavy computation during configuration.
- Do not arbitrarily access `project`, `Task.project`, or script instances inside `@TaskAction`; such accesses are forbidden when running with the Configuration Cache.
- Use `layout.projectDirectory` and `layout.buildDirectory` during configuration to assign providers; the action uses configured property values rather than querying `Project` again.
- Avoid capturing objects/services that do not support serialization inside actions.
- Test plugins/tasks with `--configuration-cache` enabled and resolve any violation reports; do not assume a custom task is compatible simply by having `@TaskAction`.

The example in section 8 deliberately passes input/output files via `RegularFileProperty` and keeps `convert()` using only task properties. This is a more suitable model than having the action call `project.file(...)` or read `Project` properties.

**Configuration Cache differs from Build Cache:** the first reduces **build configuration** cost; the second reuses **task outputs**. A task type can be Configuration Cache compliant without being cacheable, or cacheable while surrounding build logic still has issues with the Configuration Cache.

## 14. Common mistakes when deciding and implementing

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Writing a verbose file-copy function using `doLast` | Not leveraging the `Copy` task type | Replace with `tasks.register<Copy>` with `from`/`into` |
| Custom task reruns every time even when inputs are unchanged | Inputs/outputs not declared, or unstable outputs | Use properties and annotations matching the contract |
| Custom task errors saying input file was not provided | `@InputFile` lacks a value/valid file | Configure `sourceFile.set(...)`; ensure file exists or adjust contract properly |
| Task does not reuse outputs from Build Cache | Not marked cacheable, cache not enabled, or cache miss | Only use `@CacheableTask` when deterministic; test with `--build-cache` |
| Same output written by two tasks | Overlapping output paths | Separate each task's outputs or design clear ownership |
| Using `Sync` causes destination files to be deleted | Not understanding `Sync` manages the entire destination | Use a dedicated staging directory or switch to `Copy` |
| Using `Delete` accidentally deletes data | Path too broad or unvalidated | Only delete well-known outputs, never use paths from untrusted inputs |
| `Unresolved reference: from` | Registered a plain task instead of `Copy` | Specify the type `register<Copy>` |
| `@TaskAction` uses `project.file` and Configuration Cache fails | Action accesses Project at execution time | Pass `RegularFileProperty` from configuration, use only properties in action |
| Multiple subprojects copy/paste task logic | Not extracted into a shared type/plugin | Move type into shared build logic, register distinct instances |
| Using `@Internal` to bypass task validation | Gradle is unaware of real inputs | Declare `@Input...`/`@Output...` properly, do not hide data affecting outputs |
| Deploy task annotated with `@CacheableTask` | Side effects outside Gradle outputs are not cache-safe | Remove cacheability, use an appropriate plugin or task type |
| Build script is slow due to file reading during configuration | I/O placed in the wrong phase | Move into `@TaskAction`, declare inputs, use providers |

### 14.1. Step-by-step diagnosis

If a task seems slow or reruns unexpectedly:

~~~bash
# Observe why the task executed or was skipped
./gradlew uppercaseMessage --info --console=plain

# Check Build Cache behavior when the task type meets requirements
./gradlew uppercaseMessage --build-cache --info --console=plain

# Check Configuration Cache
./gradlew uppercaseMessage --configuration-cache --console=plain

# Rerun the task, bypassing up-to-date checks via Gradle's mechanism
./gradlew uppercaseMessage --rerun-tasks --console=plain
~~~

Use these commands when the project has the `uppercaseMessage` task from section 8. These flags serve different purposes:

- `--info` adds diagnostic details; do not share logs without checking for secrets.
- `--build-cache` requests using the Build Cache for cacheable tasks, without guaranteeing `FROM-CACHE`.
- `--configuration-cache` attempts to store/reuse configuration if the build logic meets requirements.
- `--rerun-tasks` bypasses normal up-to-date checks to force task re-execution; it still does not turn a disabled task or one missing inputs into a successful run.

Also inspect the actual output location and task graph, rather than relying solely on a single log line.

## 15. Scenario exercises: choosing the right solution

**Exercise 1.** You need to merge documentation directories from two modules into one staging directory. Should you write a custom `MergeDocsTask`?  
**Hint:** first try `Copy` or `Sync`, declaring multiple `from`s and an `into`. If you just need to collect files, built-in types may suffice. Watch for filename collisions and destination ownership.

**Exercise 2.** The team wants to change `testLogging` or use JUnit Platform for all test tasks. Should you create a subclass of `Test`?  
**Answer:** usually no; configure `tasks.withType<Test>().configureEach { ... }`. `Test` already has the test execution and reporting mechanisms.

**Exercise 3.** You need to parse an internal format, validate a schema, generate Java source files following enterprise rules, and use it across many modules. Which option?  
**Answer:** if no suitable plugin exists yet, a custom task type with `@InputFile`/`@OutputDirectory` or appropriate properties, `@TaskAction`, and declared relationships with compilation; place it in a convention/plugin for reuse.

**Exercise 4.** A task only prints `Welcome developers` when run manually. Do you need to create a type?  
**Answer:** no; a plain task with `doLast` is sufficient.

**Exercise 5.** Two tasks both generate `build/result.txt` and you want to cache both outputs. Is that fine?  
**Answer:** no; overlapping outputs make ownership and tracking/caching unreliable. Each task should have its own output or redesign the pipeline.

**Exercise 6.** Need to sync a directory automatically without deleting files added by users in the destination. Choose `Sync` or `Copy`?  
**Answer:** usually choose `Copy`, because `Sync` has semantics that delete files in the destination not present in the source.

**Exercise 7.** A custom task already has `@TaskAction` yet still never becomes `UP-TO-DATE`. Why?  
**Answer:** `@TaskAction` only marks the execution method and does not define inputs/outputs; you need to declare properties accurately and check the task outcome.

**Exercise 8.** A task calls a network API to publish a release. Should you mark it `@CacheableTask` so the second run does not send requests?  
**Answer:** do not use the Build Cache as a substitute for publish operation semantics. Prefer dedicated plugins and control idempotency/credentials/failure; external side effects should not be modeled as ordinary output caches.

**Exercise 9.** You use `tasks.register<Copy>("copyDocs")` across multiple projects, differing only in source and destination. Do you need to clone the Copy class?  
**Answer:** no; register instances of `Copy`, or put shared registration rules in a convention plugin when the number of modules grows.

**Exercise 10.** A task author called `project.file(...)` inside `@TaskAction`, and enabling Configuration Cache raises an error. How to fix?  
**Answer:** move file resolution to task configuration, pass it via `RegularFileProperty`/`DirectoryProperty`, and have the action only use the provided property; avoid accessing Project at execution time.

## 16. Checklist when designing a new Gradle task

Before writing a custom task type, ask yourself:

- [ ] Is there already a task type/plugin handling this logic?
- [ ] Do I only need to configure a plugin-created task, or register a new task instance?
- [ ] If writing `doLast`, is the job truly small and free of complex input/output contracts?
- [ ] If creating a custom task type, are inputs/outputs properly declared and validatable?
- [ ] Does the task action avoid performing I/O during the configuration phase?
- [ ] Are outputs exclusively owned by the task and non-overlapping with other tasks?
- [ ] Is the task deterministic, free of side effects, and genuinely suitable for `@CacheableTask`?
- [ ] Are `TaskProvider` and `register`/`named`/`configureEach` used to keep configuration lazy?
- [ ] Have Configuration Cache, secret handling, and related plugins been considered?
- [ ] Should the logic live only in the project or be extracted into shared build logic/plugins?
- [ ] Have task outcomes and actual outputs been verified rather than inferred from task names?

## 17. Official references

- [Gradle — Working with Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task types, task actions, and configuration.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): developing task classes, properties, and `@TaskAction`.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): declaring inputs/outputs and up-to-date checks.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheability and output reuse.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `configureEach`, `TaskProvider`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): conditions for reusing configuration state.
- [Gradle — Authoring Maintainable Builds](https://docs.gradle.org/current/userguide/organizing_gradle_projects.html): organizing build logic and modules.
- [Gradle Kotlin DSL API](https://docs.gradle.org/current/kotlin-dsl/): exact signatures of `Copy`, `Sync`, `Zip`, `DefaultTask`, and task APIs.

**Conclusion:** do not write a custom task type just because you want to add a task with a new name. **Reuse existing tasks/plugins first**, configure or register instances as needed; `doLast` is for small jobs; custom task types are for specialized logic requiring clear input/output contracts, testing, cacheability, and reusability.