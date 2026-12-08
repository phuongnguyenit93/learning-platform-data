# Resolving Relative Paths by Project and Layout in Gradle

## 1. Why Does the Same Path Point to Different Files?

In Gradle, a string like `"src/main/resources/config.yml"` or `"data/input.txt"` carries no absolute location by itself. You must know **which Gradle object resolves the path** and **which base directory is used**. This is especially important in multi-project builds: a subproject usually has its own directory, distinct from the root project and distinct from the directory where the terminal happens to be open.

Key points to grasp:

- `Project.file("relative/path")` resolves paths **relative to the `projectDir` of the current Project**.
- `layout.projectDirectory.file(...)` and `.dir(...)` describe files/directories **belonging to the current Project** via the `ProjectLayout` API.
- `layout.buildDirectory.file(...)` / `.dir(...)` create Providers for **output paths under the build directory**, avoiding hardcoded `build/...`.
- `rootProject.file(...)` uses the project root as its base. `layout.settingsDirectory` (in supported Gradle versions) explicitly points to the settings root.
- `new File("...")` in Groovy or `File("...")` in Kotlin/Java is **not the same** as `Project.file("...")`: they rely on the JVM's CWD when handling relative paths.
- For outputs produced by another task, pass the **producer's output Provider** or declare a task dependency instead of guessing the filename.

Lesson goals: choose the right API for source and output files, read Groovy/Kotlin DSL scripts, explain file-not-found errors, and build a runnable multi-project example that does not depend on CWD.

## 2. Four Different “Path Roots” in Gradle

| Directory | How to reference | Meaning |
| --- | --- | --- |
| Current project | `project.projectDir` or `layout.projectDirectory` | Directory of `:app` when the script belongs to project `:app`. |
| Root project | `rootProject.projectDir` or `rootProject.layout.projectDirectory` | Directory of project `:` in the build. |
| Settings directory | `settingsDir` in Settings; `layout.settingsDirectory` if supported by the Gradle version | Location containing the settings script; usually matches the root directory in standard builds. |
| JVM/terminal CWD | `System.getProperty("user.dir")`, `File("relative")` used directly | Not guaranteed by Gradle to always be root or `projectDir`. |

Example:

```text
workspace/
└── my-build/
    ├── settings.gradle.kts
    ├── shared/
    │   └── config.txt
    ├── app/
    │   ├── build.gradle.kts
    │   └── data/
    │       └── input.txt
    └── lib/
        ├── build.gradle.kts
        └── data/
            └── input.txt
```

In `settings.gradle.kts`:

```kotlin
rootProject.name = "my-build"
include(":app", ":lib")
```

In `app/build.gradle.kts`, the following three calls resolve to **three different locations**:

```kotlin
val local = file("data/input.txt")                   // my-build/app/data/input.txt
val shared = rootProject.file("shared/config.txt")   // my-build/shared/config.txt
val wrong = file("shared/config.txt")                // my-build/app/shared/config.txt
```

The same string `"data/input.txt"` in `lib/build.gradle.kts` resolves to `my-build/lib/data/input.txt`. Therefore, determine the project path (`:`, `:app`, `:lib`) before fixing a path.

**Note:** a settings script runs in a `Settings` context, while a build script runs in a `Project` context. Do not assume an API like `project.file` exists and behaves identically in every script type.

## 3. `Project.file()`: Resolving a Single File Relative to a Project

`Project`'s `file(Object)` returns a resolved `java.io.File`. The argument can be a string, `File`, `Path`, or other forms supported by Gradle. Core rules:

- **Relative** path → resolved against `project.projectDir` of the project owning the call.
- **Absolute** path → keeps its absolute location according to the resolver's semantics.
- The API **does not create the file** just because you reference it. A `File` can represent a non-existent path.

### Groovy DSL — `build.gradle`

```groovy
def sourceFile = file('src/main/resources/app.properties')
def sourceDir = file('src/main/resources')
def rootConfig = rootProject.file('shared/config.txt')

println sourceFile.name
println sourceDir.isDirectory()
println rootConfig.absolutePath
```

### Kotlin DSL — `build.gradle.kts`

```kotlin
val sourceFile = file("src/main/resources/app.properties")
val sourceDir = file("src/main/resources")
val rootConfig = rootProject.file("shared/config.txt")

println(sourceFile.name)
println(sourceDir.isDirectory)
println(rootConfig.absolutePath)
```

These are **snippets illustrating how to obtain paths**, not a program requiring those files to exist. `sourceDir.isDirectory()` reads the filesystem state at the moment it is called; if placed at the script top level, that happens during the configuration phase. Do not use `exists()`/`isDirectory()` to create side effects or decide task dependencies without understanding execution timing.

### Why Does `new File("...")` Cause Bugs?

```groovy
// Discouraged way to locate a Project input:
def unsafe = new File('src/main/resources/app.properties')

// Using the Gradle resolver:
def safe = file('src/main/resources/app.properties')
```

```kotlin
// Discouraged for a Project input path:
val unsafe = java.io.File("src/main/resources/app.properties")

// Relative path resolved by Gradle against projectDir:
val safe = file("src/main/resources/app.properties")
```

The `unsafe` object remains a relative path resolved against CWD when you read it with Java APIs. CWD is not a stable convention in Gradle builds. Conversely, `safe` is resolved against `projectDir`. You can also pass a relative `File` *into* `Project.file(...)` for Gradle to resolve, but do not call `File("...").readText()` directly assuming CWD will always be right.

## 4. `Project.files()` and `FileCollection` for Multiple Sources

When you need multiple files, `files(...)` or `layout.files(...)` returns a `FileCollection`. Relative paths passed to these APIs are also resolved against the current project.

**Groovy:**

```groovy
def configs = files('config/app.yml', 'config/logger.yml')
```

**Kotlin:**

```kotlin
val configs = files("config/app.yml", "config/logger.yml")
```

`FileCollection` is useful when configuring `inputs.files(configs)` or passing a file set into a task. It represents a **collection of file locations**, not a guarantee that they exist.

For recursive patterns, use `fileTree(...)`:

**Groovy:**

```groovy
def documentation = fileTree('docs') {
    include '**/*.md'
    exclude '**/draft/**'
}
```

**Kotlin:**

```kotlin
val documentation = fileTree("docs") {
    include("**/*.md")
    exclude("**/draft/**")
}
```

`docs` is a directory in the current project. A `FileTree` differs from a single `File`: it can match multiple files using `include`/`exclude`. The actual matched files depend on the filesystem at the time Gradle traverses the tree.

## 5. `ProjectLayout`: `projectDirectory` and `buildDirectory`

`layout` in a build script is a `ProjectLayout`. It lets you describe common locations using Gradle objects and Providers instead of manually concatenating path strings.

**Kotlin:**

```kotlin
// Source paths inside the current project directory.
val input = layout.projectDirectory.file("data/input.txt")
val sourceFolder = layout.projectDirectory.dir("data")

// Output paths following the active build directory configuration.
val report = layout.buildDirectory.file("reports/summary.txt")
val reportFolder = layout.buildDirectory.dir("reports")
```

**Groovy:**

```groovy
def input = layout.projectDirectory.file('data/input.txt')
def sourceFolder = layout.projectDirectory.dir('data')

def report = layout.buildDirectory.file('reports/summary.txt')
def reportFolder = layout.buildDirectory.dir('reports')
```

### Return Types and What to Remember

| Expression | Type | Meaning |
| --- | --- | --- |
| `file("data/input.txt")` | `File` | File path resolved against `projectDir`. |
| `layout.projectDirectory` | `Directory` | Project directory location. |
| `layout.projectDirectory.file("data/input.txt")` | `RegularFile` | File location belonging to the project. |
| `layout.projectDirectory.dir("data")` | `Directory` | Directory location belonging to the project. |
| `layout.buildDirectory` | `DirectoryProperty` | Property configuring the build output location. |
| `layout.buildDirectory.file("reports/x.txt")` | `Provider<RegularFile>` | Output file based on the `buildDirectory` location. |
| `layout.buildDirectory.dir("reports")` | `Provider<Directory>` | Output directory based on the `buildDirectory` location. |

When you need a `File` object, `RegularFile.asFile` returns the Java file path; with `Provider<RegularFile>`, `provider.get().asFile` retrieves the value when requested. However, **if a Gradle API accepts a Provider, pass the Provider directly** instead of calling `get()` eagerly just to convert it to a `File`.

### A Location Does Not Mean the File Already Exists

`layout.projectDirectory.file("data/input.txt")` does not automatically create `data/input.txt`. Likewise, `layout.buildDirectory.file("reports/x.txt")` does not automatically generate a report. Either a real source file must exist or a producer task must generate the output for reading or copying to have contents.

## 6. Why Should Outputs Follow `layout.buildDirectory`?

Suppose `:app` has the default build directory `app/build`. These two expressions *may* point to the same location initially:

```kotlin
val hardcoded = file("build/reports/summary.txt")
val managed = layout.buildDirectory.file("reports/summary.txt")
```

However, if the build directory is changed to `app/out`, `hardcoded` still points to `app/build/reports/summary.txt`, while `managed` follows the configuration to `app/out/reports/summary.txt`.

In Kotlin DSL:

```kotlin
layout.buildDirectory.set(layout.projectDirectory.dir("out"))
val managed = layout.buildDirectory.file("reports/summary.txt")
```

In Groovy DSL:

```groovy
layout.buildDirectory.set(layout.projectDirectory.dir('out'))
def managed = layout.buildDirectory.file('reports/summary.txt')
```

Both use Gradle's `DirectoryProperty.set(...)`. If the producer task also writes to `layout.buildDirectory.dir("reports")`, a consumer using `managed` will find the same location when the build directory changes.

**Practical recommendation:** prefer *the output property of the file-producing task* (e.g. `RegularFileProperty`/`DirectoryProperty`) to determine output paths, because it can also carry producer → consumer relationship metadata. `layout.buildDirectory.file(...)` by itself only provides a **location**, not knowledge of which task will write that file.

## 7. Runnable Multi-Project Example: Root, Module, and Task Output

This example requires no external dependencies: it uses only Gradle's built-in `Copy` task. Choose **one DSL** per script: Groovy `*.gradle` or Kotlin `*.gradle.kts`. Use a compatible Gradle Wrapper/JDK.

### 7.1. Directory Structure

Create the following tree:

```text
path-layout-lab/
├── settings.gradle[.kts]
├── shared/
│   └── banner.txt
└── app/
    ├── build.gradle[.kts]
    └── data/
        └── message.txt
```

Create `shared/banner.txt` at the **root**, containing the exact line:

```text
Chào từ root!
```

Create `app/data/message.txt` in **module `:app`**, containing the exact line:

```text
Xin chào từ app!
```

Save as UTF-8; with or without a trailing newline is fine because the reading code uses `trim()`.

### 7.2. Groovy DSL — Two Build Scripts

**`settings.gradle`:**

```groovy
rootProject.name = 'path-layout-lab'
include 'app'
```

**`app/build.gradle`:**

```groovy
// Source inside project :app.
def sourceFile = layout.projectDirectory.file('data/message.txt')

// Source in root project, outside app.
def sharedFile = rootProject.layout.projectDirectory.file('shared/banner.txt')

// Provider pointing to an output location in project :app.
def copiedFile = layout.buildDirectory.file('staged/message.txt')

// Copy task using locations from ProjectLayout.
def stageMessage = tasks.register('stageMessage', Copy) {
    group = 'learning'
    from(sourceFile)
    into(layout.buildDirectory.dir('staged'))
}

// Reads two separate sources; this task produces no output.
tasks.register('readSources') {
    group = 'learning'
    inputs.files(sourceFile, sharedFile)

    doLast {
        println "local=${sourceFile.asFile.getText('UTF-8').trim()}"
        println "shared=${sharedFile.asFile.getText('UTF-8').trim()}"
    }
}

// Reads the file after the producer Copy task completes.
tasks.register('showStagedMessage') {
    group = 'learning'
    dependsOn(stageMessage)
    inputs.file(copiedFile)

    doLast {
        def content = copiedFile.get().asFile.getText('UTF-8').trim()
        println "copied=${content}"
    }
}
```

### 7.3. Kotlin DSL Equivalent

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "path-layout-lab"
include(":app")
```

**`app/build.gradle.kts`:**

```kotlin
val sourceFile = layout.projectDirectory.file("data/message.txt")
val sharedFile = rootProject.layout.projectDirectory.file("shared/banner.txt")
val copiedFile = layout.buildDirectory.file("staged/message.txt")

val stageMessage = tasks.register<Copy>("stageMessage") {
    group = "learning"
    from(sourceFile)
    into(layout.buildDirectory.dir("staged"))
}

tasks.register("readSources") {
    group = "learning"
    inputs.files(sourceFile, sharedFile)

    doLast {
        println("local=${sourceFile.asFile.readText(Charsets.UTF_8).trim()}")
        println("shared=${sharedFile.asFile.readText(Charsets.UTF_8).trim()}")
    }
}

tasks.register("showStagedMessage") {
    group = "learning"
    dependsOn(stageMessage)
    inputs.file(copiedFile)

    doLast {
        val content = copiedFile.get().asFile.readText(Charsets.UTF_8).trim()
        println("copied=$content")
    }
}
```

**Why is this example correct?**

1. `sourceFile` is rooted at `:app`'s `layout.projectDirectory` → `path-layout-lab/app/data/message.txt`.
2. `sharedFile` is obtained from `rootProject.layout.projectDirectory` → `path-layout-lab/shared/banner.txt`.
3. `copiedFile` is based on `:app`'s `layout.buildDirectory` → by default `path-layout-lab/app/build/staged/message.txt`.
4. `stageMessage` uses `Copy.from(sourceFile)` and `into(layout.buildDirectory.dir("staged"))`, so it writes to the exact location `showStagedMessage` reads.
5. `showStagedMessage` declares `dependsOn(stageMessage)` so Gradle executes the producer first, and declares `inputs.file(copiedFile)` to describe the input. A path `Provider` **does not automatically prove** a dependency relationship with the producer.

### 7.4. Running and Verifying Stdout

From the `path-layout-lab` root, with the Gradle Wrapper present:

```bash
./gradlew -q :app:readSources
./gradlew -q :app:showStagedMessage
```

On Windows, use `gradlew.bat`. If your learning directory does not yet have a Wrapper and you have Gradle installed, you can run `gradle wrapper` at the root to generate the wrapper before running the commands above.

**Stdout of `:app:readSources`:**

```text
local=Xin chào từ app!
shared=Chào từ root!
```

**Stdout of `:app:showStagedMessage`:**

```text
copied=Xin chào từ app!
```

The `Copy` task has no `println`, so with `-q` it produces no extra example stdout lines. If cache/task states differ, Gradle may display its own status details when you change log levels, but the content printed by the scripts must match the output above.

**Experimenting with changing the build directory:** in `app/build.gradle.kts`, you can add `layout.buildDirectory.set(layout.projectDirectory.dir("out"))` at the top of the script; in Groovy, use the corresponding line from section 6. Re-run `:app:showStagedMessage`: the file is copied to `app/out/staged/message.txt` and the consumer still reads it without needing to change the `staged/message.txt` path. After observing, remove that line to return to the default if desired.

## 8. Settings Location and How to Reference Shared Sources

In standard builds, the settings file is usually at the root. Still, **settings directory** and **root project directory** are two distinct concepts, especially with customized layouts and included builds.

If your Gradle Wrapper supports `ProjectLayout.settingsDirectory`, you can express paths relative to settings:

**Kotlin:**

```kotlin
val shared = layout.settingsDirectory.file("shared/banner.txt")
```

**Groovy:**

```groovy
def shared = layout.settingsDirectory.file('shared/banner.txt')
```

That way you do not need to rely on `"../shared/banner.txt"` from a module. However, do not copy APIs from recent Gradle documentation without checking your build's Wrapper version. If you go through `rootProject`, make sure the file actually belongs to the root project; with **Isolated Projects**, accessing another project's model may be restricted and need to be replaced with an appropriate API.

When a resource is produced by **another project**—for example, `:core` builds a JAR for `:app`—do not manually read `../core/build/libs/...`. Declare `implementation(project(":core"))` or the appropriate artifact/task output API so Gradle has full information about variants, the dependency graph, and producer tasks.

## 9. `Copy` and Child `CopySpec`: Not Every Relative String Has the Same Root

A `Copy` task has `from` to specify sources and a task-level `into` to specify the **root destination**:

```kotlin
tasks.register<Copy>("copyDocs") {
    from(layout.projectDirectory.dir("docs"))
    include("**/*.md")
    into(layout.buildDirectory.dir("copied-docs"))
}
```

Groovy equivalent:

```groovy
tasks.register('copyDocs', Copy) {
    from layout.projectDirectory.dir('docs')
    include '**/*.md'
    into layout.buildDirectory.dir('copied-docs')
}
```

Real files must exist under `docs` for the task to have contents to copy. Using `layout.buildDirectory` for the target keeps outputs aligned with the project configuration.

**However**, there is a subtle detail: `into("css")` inside a **child `CopySpec`** is relative to the **`Copy` task's root destination**, not `projectDir`.

```kotlin
tasks.register<Copy>("copyWebAssets") {
    from("src/web") {
        include("**/*.css")
        into("css")
    }
    into(layout.buildDirectory.dir("site"))
}
```

Here, `from("src/web")` points to a project source, while the nested `into("css")` creates a **`css` subdirectory under `site`**. Do not equate every string argument across Gradle APIs under one single rule; always read the **specific semantics of the method**.

### `Copy` vs. `Sync`

`Sync` is a synchronizing task: in addition to copying, it can **delete extra files** in the destination directory. When using `Sync`, target only an output directory dedicated exclusively to that task:

```kotlin
tasks.register<Sync>("syncAssets") {
    from(layout.projectDirectory.dir("assets"))
    into(layout.buildDirectory.dir("synced-assets"))
}
```

Do not use `Sync` into a source directory or a directory containing files not managed by the task, because synchronization can delete other files.

## 10. Providers and When Files Are Read

`layout.projectDirectory.file(...)` describes a source location; `layout.buildDirectory.file(...)` returns a `Provider` for an output location. Do not read an output file during Gradle's **configuration** phase:

```kotlin
// Avoid reading a build-generated output at the top level of the script:
val generated = layout.buildDirectory.file("generated/data.txt")
val text = generated.get().asFile.readText()
```

At that point, the producer task has not necessarily run; the file might be missing or contain stale data from a previous build. Furthermore, unnecessary filesystem reads during configuration make builds harder to optimize with the configuration cache.

Instead, configure the consumer task to accept the output Provider and depend on the producer task when needed. For typed custom tasks, prefer:

- `RegularFileProperty` with `@InputFile` / `@OutputFile` for a single file.
- `DirectoryProperty` with `@InputDirectory` / `@OutputDirectory` for a directory.
- `ConfigurableFileCollection` with `@InputFiles` for multiple sources.
- `Provider.map`/`flatMap` to transform/connect values without forcing `.get()` prematurely.

**Note:** simply constructing `layout.buildDirectory.file("x")` does not tell Gradle who creates `x`. A Provider coming from a **producer task's output property** can carry dependency information via task wiring, depending on how the API is used. Without that relationship, declare `dependsOn(producerTask)` explicitly as in the section 7 example.

## 11. CWD, Java `Path`, and Portability Across Machines

A Gradle task can be invoked from a terminal, IDE, CI, or daemon. Therefore:

- Do not use `System.getProperty("user.dir")` as the root path for project sources.
- `java.nio.file.Path.of("data/input.txt")` also creates a relative path if given a relative string. Obtain a `File` through Gradle first, then convert to NIO `Path` when needed.
- Avoid hardcoding machine-specific absolute paths, such as paths under a Windows user drive or a Linux home directory.
- You can use `/` in Gradle path literals such as `"src/main/java"`; Java and Gradle handle platform separators.
- Paths with spaces or Unicode characters should be handled via APIs rather than unquoted shell command concatenation.
- On Linux, filenames are generally case-sensitive; do not rely on Windows happening to find `Config.txt` when the real filename is `config.txt`.

Example converting a Gradle location to Java NIO:

```kotlin
val gradleFile = layout.projectDirectory.file("data/input.txt")
val nioPath = gradleFile.asFile.toPath()
```

`nioPath` now has the correct project root. The goal is to use Java/NIO filesystem APIs for the operations needed, not to replace Gradle's relative path resolution with Java APIs.

### Caution with `../` and Symlinks

`file("../shared/config.txt")` might happen to reach a root file when a module sits directly under the root. But if `projectDir` is relocated, nested deeper, used in included builds, or involves symlinks, `../` no longer means the same thing. `Project.file(...)` **does not sandbox the filesystem**: an absolute path, traversal, or symlink can still point outside the project directory.

If a path comes from untrusted input, validate its bounds and permissions before reading or writing. If a file is a task output, place it in `buildDirectory` or another clearly managed location to avoid overwriting sources.

## 12. Differences When Running from Root, Subproject, or CI

As long as Gradle identifies **the same Project `:app`**, `file("data/input.txt")` inside `:app`'s script continues to use **`:app.projectDir`**—it does not switch to root just because you ran `./gradlew :app:task` from the root.

Factors that can differ across environments:

- JVM CWD, which can cause direct `File("...")` calls to change.
- Selected project via settings, `-p`, and build reference paths.
- Repository checkout location, which changes absolute paths.
- Gradle Wrapper version/JDK/toolchain, plugins, and how the IDE/CI imports the project.
- Custom `projectDir` in settings: a project's logical path does not necessarily match the physical directory tree.

Therefore, when testing scripts, use the repository's Gradle Wrapper and explicit task paths:

```bash
./gradlew projects
./gradlew :app:tasks --all
./gradlew -q :app:readSources
./gradlew -q :app:showStagedMessage
./gradlew :app:stageMessage --info
```

`projects` shows project paths; `tasks --all` helps identify tasks; `--info` adds diagnostic logs. Do not compare literal absolute paths between two machines as a pass/fail build criterion.

## 13. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `FileNotFoundException` on CI | Used `new File("relative")`/`Path.of("relative")` based on CWD. | Use `project.file(...)` or `layout.projectDirectory.file(...)`. |
| Script in `:app` cannot find a root file | `file("shared/config.txt")` points to `app/shared`. | Use the appropriate root/settings API. |
| Changed `buildDirectory` to `out` but task still uses `build` | Hardcoded `file("build/...")`. | Use `layout.buildDirectory.file/dir(...)` or an output property. |
| Output read before producer runs | Read during configuration, missing dependency, or path-only reference. | Wire producer → consumer via output Provider or `dependsOn`. |
| `Copy` produces no files | `from` points to the wrong module, file doesn't exist, or include patterns exclude everything. | Check `projectDir`, actual sources, and patterns. |
| `Copy` output ends up in an unexpected directory | Confused root `into` with child CopySpec `into`. | Specify the root destination and nested relative branches properly. |
| `Sync` deletes unwanted files | Synced into a shared directory. | Use a dedicated output directory and never `Sync` into sources. |
| Path `../module/build` is brittle | Relies on directory layout / default output path of another module. | Use project dependencies, artifacts, or task output wiring. |
| Older Gradle version lacks `layout.settingsDirectory` | API not yet supported in the active Wrapper. | Check APIs for the exact Gradle version. |
| Build passes on Windows but fails on Linux | Wrong casing, path separator, or absolute path. | Check actual filenames, use project-relative paths and Gradle APIs. |
| Obtained a Provider yet still get missing-file error | Provider describes a location; it does not create the file or producer dependency automatically. | Declare producer outputs and task dependencies properly. |

## 14. Step-by-Step Checklist to Verify a Path

1. **Identify which Project is being configured**: root or `:app`? Which script contains the call?
2. **Identify where the file belongs**: project source, shared root/settings source, task-generated file, or external file?
3. **Choose the resolver**: `Project.file` for a single path; `layout.projectDirectory` for sources; `layout.buildDirectory` for outputs; root/settings APIs when needed.
4. **Determine when the file is created vs. when it is read**: does it already exist in the repository, or does a producer task generate it at execution time?
5. **Check task relationships**: if there is a producer, does the consumer receive its output Provider or have a proper `dependsOn`?
6. **Observe results in the right Project**: run explicit task paths, compare source/output, and test changing `buildDirectory` if needed.
7. **Verify portability**: Wrapper/CI, filenames, Unicode, separators, and zero dependence on CWD or personal machine absolute paths.

**Quick-reference formula:** `file("x")` → `projectDir/x`; `layout.projectDirectory.file("x")` → Project-rooted source file; `layout.buildDirectory.file("x")` → Provider for an output path under `buildDirectory`; `rootProject.file("x")` → root project base. Do not call `File("x")` directly in place of `file("x")` when referring to a file belonging to a Gradle Project.

## 15. Official Documentation

- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Project.file`, relative paths, `FileCollection`, `ProjectLayout`, `Copy`, and `Sync`.
- [Gradle — Project API](https://docs.gradle.org/current/dsl/org.gradle.api.Project.html): path resolution rules relative to `projectDir`.
- [Gradle — ProjectLayout API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/ProjectLayout.html): `projectDirectory`, `buildDirectory`, and version-appropriate layout APIs.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): `Provider`, `Property`, lazy evaluation, and task input/output wiring.
- [Gradle — Writing Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): task actions, inputs/outputs, and relationships.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project paths, settings, and modules.