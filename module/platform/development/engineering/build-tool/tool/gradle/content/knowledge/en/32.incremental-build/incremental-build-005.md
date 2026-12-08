# Input Normalization and `PathSensitivity` in Gradle

## 1. Problem: Why Does Gradle Still Re-run a Task Given Identical Data?

Suppose two developers check out the exact same project:

~~~text
/home/alice/work/demo/src/templates/email.txt
/opt/ci/build/demo/src/templates/email.txt
~~~

Both `email.txt` files have **identical byte contents**. Developer A runs a task that processes the template, and the output is stored in the Gradle build cache. Yet the CI machine still re-runs the task instead of pulling the output from the cache. One common reason: Gradle identifies an input file not only by **content**, but also potentially by **path**, and by default an input file without an explicit path sensitivity uses the absolute path.

The opposite problem is equally dangerous: a developer tries to optimize caching by telling Gradle to **ignore all paths**, while the task actually generates outputs based on directory structure. In that case, two distinct input sets may produce identical fingerprints, and Gradle risks skipping a necessary run or restoring the wrong output.

**Input normalization** and **`PathSensitivity`** help Gradle answer the question:

> “For this task, which part of an input's path or content actually affects the output?”

This lesson belongs to the **Incremental Build** topic of the **Build Tool Gradle** module. The focus is the relationship among input fingerprinting, up-to-date checks, build cache, file path normalization, classpath normalization, and correctness of custom tasks.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Explain task inputs/outputs and the snapshot/fingerprint mechanism Gradle uses.
2. Distinguish **`UP-TO-DATE`**, **`FROM-CACHE`**, **`NO-SOURCE`**, full execution, and Configuration Cache.
3. Master the exact four values: `PathSensitivity.ABSOLUTE`, `PathSensitivity.RELATIVE`, `PathSensitivity.NAME_ONLY`, `PathSensitivity.NONE`.
4. Choose path sensitivity from **task behavior**, not from a desire to boost cache hit counts.
5. Understand `@InputFile`, `@InputDirectory`, `@InputFiles`, `@PathSensitive`, `@OutputFile`, and `@CacheableTask`.
6. Know how `@Classpath`/`@CompileClasspath` differ from `@PathSensitive`.
7. Configure runtime classpath normalization, ignoring metadata that genuinely does not affect results.
8. Use `@NormalizeLineEndings`, `@IgnoreEmptyDirectories`, and recognize the risk of false cache hits.
9. Write typed tasks in Gradle Kotlin DSL running with Java 17 that yield deterministic results.
10. Test relocation, content changes, renames, file additions/deletions, and inspect task outcomes.
11. Diagnose cache misses using `--info`, build cache key inputs, and Gradle reports.
12. Distinguish cacheability, reproducibility, relocatability, and incremental execution.
13. Write a standalone Java 17 program simulating path comparison strategies.
14. Apply these principles to Java compile/runtime classpaths, CI, and multi-project builds.

## 2. Three Mechanisms to Distinguish From the Start

### 2.1. Up-to-date Checks

After a task runs successfully and Gradle knows its **inputs + outputs**, on the next run Gradle can check:

- Has the task implementation changed?
- Have input values or file fingerprints changed?
- Are outputs still in the expected location, state, and content?
- Have any other factors affecting task state changed?

If nothing changed, Gradle can skip execution and display:

~~~text
> Task :renderIndex UP-TO-DATE
~~~

This outcome is based on **local execution history and output state**. A task does not need `@CacheableTask` or a shared build cache enabled to achieve `UP-TO-DATE`.

### 2.2. Task Output Build Cache

If a task is **cacheable**, Gradle computes a cache key from the task implementation, input property names/values, normalized input files, and related factors. If outputs matching that key are found in the cache, the task can retrieve them instead of re-running:

~~~text
> Task :renderIndex FROM-CACHE
~~~

The build cache can be local or remote depending on configuration. It can be enabled with:

~~~bash
gradle --build-cache renderIndex
~~~

or `gradle.properties`:

~~~properties
org.gradle.caching=true
~~~

`@CacheableTask` indicates the task type is eligible for caching, yet **does not guarantee a cache hit**: the task must declare outputs, have compatible implementation/cache inputs, and the build cache must be enabled. A task with undeclared inputs, nondeterministic outputs, or external side effects should not be cached even if doing so seems faster.

### 2.3. Incremental Execution

Some tasks receive information about **which files changed** via `InputChanges`, then process only the affected subset. For example, Gradle's compiler can recompile only necessary classes instead of the entire codebase.

**Incremental execution ≠ up-to-date skip ≠ build cache reuse.**

- `UP-TO-DATE`: task action does not run.
- `FROM-CACHE`: outputs restored from cache, action does not run.
- Incremental execution: task action **does run**, processing a subset instead of everything.
- Full execution: task action runs to rebuild outputs.
- Configuration Cache: reuses **configuration/task graph results**, not output file caches.

Path normalization affects how Gradle detects input changes, yet **does not automatically turn a custom task into an incremental task**.

## 3. What Components Make Up an Input Fingerprint?

A simple task has:

~~~text
Input values:
  prefix = INDEX_V1

Input file tree:
  src/records/a.txt        content = apple
  src/records/sub/b.txt    content = banana

Task implementation:
  RenderIndex

Output:
  build/generated/index.txt
~~~

Gradle knows the properties declared via annotations or the runtime API. For file inputs, Gradle builds snapshots/fingerprints involving:

- **File content** or a normalized representation of content.
- **The portion of the path declared significant**: absolute, relative, final name, or path excluded.
- Properties of the input file tree, depending on annotations/options.
- For classpaths, **entry order and specialized normalization rules**.
- Other input values, task implementation/action classpath, and output property names.

**Not everything on the filesystem is an input.** If a task reads an environment variable, current time, network, system property, Git `HEAD`, or an undeclared file, Gradle may not notice changes. Correct normalization cannot fix **undeclared inputs**.

### 3.1. Input Paths and Output Paths Do Not Play the Same Role

`@PathSensitive` applies to **file input fingerprints**; it does not automatically change the output path or rename files when the task runs. `@OutputFile` and `@OutputDirectory` let Gradle manage output state. The task action still reads files at the real paths to which properties point.

For example, a task has `@PathSensitive(NONE)` yet its action uses `inputFile.get().asFile.name` to name the output. When the filename changes, Gradle may not recognize that as a significant input. That is a **semantic input declaration bug**, not a Gradle bug.

## 4. The Four Values of `PathSensitivity`

The `org.gradle.api.tasks.PathSensitivity` enum has four levels:

| Strategy | Path Portion Considered | Typical Use |
| --- | --- | --- |
| `ABSOLUTE` | Entire absolute path | When the absolute location itself affects output; rare for shared caches |
| `RELATIVE` | Path relative to hierarchy/input root | Template directories, resources, source trees |
| `NAME_ONLY` | Filename/dirname only, ignoring parent paths | When output genuinely cares only about basename |
| `NONE` | Path ignored; file content still considered | Single input file whose output depends solely on bytes |

If `@PathSensitive` is omitted on a file input, Gradle uses **`ABSOLUTE` by default**. Thus custom tasks easily become non-relocatable even though the code works properly.

### 4.1. `ABSOLUTE` — Considers Full Path

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.ABSOLUTE)
abstract val inputFile: RegularFileProperty
~~~

Example:

~~~text
/home/alice/project/input.txt
/agent/work/project/input.txt
~~~

Contents may match, yet **normalized paths differ**. Task output caches typically cannot be reused across two workspaces when depending on absolute input paths.

**When is it right?** When the task genuinely writes the full absolute path into the output or its behavior depends on the physical location. Even then, outputs depending on absolute paths should be reconsidered because they are hard to reproduce across CI machines. Before accepting `ABSOLUTE`, check whether the output can use a relative path or declare the path explicitly as `@Input`.

### 4.2. `RELATIVE` — Considers Path Within Input Hierarchy

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceDirectory: DirectoryProperty
~~~

Two trees:

~~~text
/home/alice/demo/src/templates/
├── mail/welcome.txt
└── web/index.html

/ci/work/demo/src/templates/
├── mail/welcome.txt
└── web/index.html
~~~

share identical normalized entry paths:

~~~text
mail/welcome.txt
web/index.html
~~~

if corresponding contents match. **Absolute root directory location has no effect**, whereas relative structure **does**.

If you move:

~~~text
mail/welcome.txt
~~~

to:

~~~text
archive/welcome.txt
~~~

Gradle sees that the normalized path changed; this makes sense if the task copies files, generates a path-based index, builds an asset manifest, or creates an archive preserving relative directories.

**Detail:** for a **file sitting directly at the root of an input file collection**, `RELATIVE` may use the filename as its normalized path; for an **input directory root**, the normalized root path is an empty string, while child files use paths relative to the root. Do not think `RELATIVE` just means “take the final filename.”

### 4.3. `NAME_ONLY` — Considers Basename Only

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.NAME_ONLY)
abstract val resources: ConfigurableFileCollection
~~~

Example:

~~~text
templates/email.txt
templates/archive/email.txt
~~~

Both entries end with `email.txt`. If the task only cares about basename and content, changing the parent directory may leave normalized inputs unchanged.

**Risk:** a task copying into the same folder structure, creating routing keys from parent directories, or processing filenames by relative path will produce different results when a file moves. In that case `NAME_ONLY` is too permissive, risking false cache hits.

In most directory-tree tasks, `RELATIVE` is safer and more useful than `NAME_ONLY`.

### 4.4. `NONE` — Drops Path from Fingerprint, Keeps Content

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val inputFile: RegularFileProperty
~~~

Files:

~~~text
/home/alice/demo/config.txt
/ci/build/demo/options.txt
~~~

If bytes match and the task output depends solely on bytes, Gradle can treat this input file portion as equivalent despite differing names/paths. **`NONE` does not mean “skip checking file changes”**: changing bytes must still alter the fingerprint.

Appropriate uses:

- Computing the SHA-256 of a file regardless of its name.
- Parsing a config file and emitting a result **containing neither path nor filename**.
- Transforming a single file's content into a fixed output format.

Inappropriate if:

- The output embeds `inputFile.name`.
- The task builds a mapping between paths and contents.
- The task processes multiple files with identical bytes whose identities must be distinguished in output.
- Logic depends on file location, such as relative imports/include resolution.

### 4.5. Which Level Is “Most Correct”?

The first question is **not** “which level is fastest,” but:

> If we keep bytes identical while changing the path in this manner, must the task output be 100% valid staying identical?

- Output differs by full location → consider `ABSOLUTE`.
- Output differs by relative hierarchy → `RELATIVE`.
- Output differs only by basename → `NAME_ONLY`.
- Output does not depend on path → `NONE`.

Each level is valid only if the **task implementation actually obeys** what was declared.

## 5. Visual Comparison: Moving the Same File

Suppose two inputs have identical bytes:

~~~text
Build A: /home/alice/app/templates/mail/notice.txt
Build B: /ci/jobs/app/templates/mail/notice.txt
~~~

Using input root `templates`.

| Mode | Do A and B Have the Same Normalized Path? | Why? |
| --- | --- | --- |
| `ABSOLUTE` | No | `/home/alice/...` differs from `/ci/jobs/...` |
| `RELATIVE` | Yes | Both are `mail/notice.txt` |
| `NAME_ONLY` | Yes | Both are `notice.txt` |
| `NONE` | Yes | Path is omitted from fingerprint |

If B alone changes to:

~~~text
/ci/jobs/app/templates/other/notice.txt
~~~

then:

- `ABSOLUTE` differs.
- `RELATIVE` differs: `mail/notice.txt` vs `other/notice.txt`.
- `NAME_ONLY` still shares `notice.txt`.
- `NONE` still ignores the path.

If bytes change, all four **still detect the content change** for normal file inputs, unless additional **content normalization** rules are configured to ignore that part of the content.

## 6. File Input Annotations to Know

### 6.1. `@InputFile`

A single file:

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val configFile: RegularFileProperty
~~~

`RegularFileProperty` is preferable to raw mutable `File` in typed Gradle tasks; it can be set with a producer task's Provider so Gradle infers the dependency.

### 6.2. `@InputDirectory`

A directory tree:

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val templates: DirectoryProperty
~~~

Gradle snapshots files in the directory, with normalized paths suited to `RELATIVE`. If the task reads outside the directory, declare those extra file inputs too.

### 6.3. `@InputFiles`

A collection of file/directory inputs:

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

`@InputFiles` accepts collections, yet watch **collection roots and relative semantics**. If paths come from multiple roots and the task needs to distinguish sources, declare separate properties or an explicit identity input.

### 6.4. `@Input` Value

~~~kotlin
@get:Input
abstract val outputPrefix: Property<String>
~~~

Part of the behavior depends on `outputPrefix`; it must be declared `@Input` so changing the value makes Gradle detect an input change. Do not misuse `PathSensitivity` to represent logical settings like encoding, locale, formatter mode, JVM target, or algorithm name.

### 6.5. `@OutputFile` and `@OutputDirectory`

~~~kotlin
@get:OutputFile
abstract val resultFile: RegularFileProperty
~~~

Only when a task has declared outputs does Gradle have a basis for managing up-to-date state and build cache outputs. **Never** let two cacheable tasks overwrite the same output file or overlap output directories uncontrollably.

### 6.6. `@CacheableTask`

~~~kotlin
@CacheableTask
abstract class HashInputs : DefaultTask() {
    // declare appropriate inputs, outputs, and @TaskAction
}
~~~

This is an **illustrative fragment**, not a standalone runnable class. `@CacheableTask` tells Gradle the task implementation is eligible for output caching, yet responsibility for correctness belongs to the task author.

### 6.7. `@IgnoreEmptyDirectories`, `@SkipWhenEmpty`, and `@Optional`

- `@IgnoreEmptyDirectories`: excludes differences caused solely by empty directories from input tracking when supported on appropriate file properties.
- `@SkipWhenEmpty`: when the file input collection has no matching sources, the task can be skipped with `NO-SOURCE`. It also carries lifecycle semantics for handling stale outputs.
- `@Optional`: an input property may be unprovided; **not synonymous** with ignoring content changes when the file is present.
- `@NormalizeLineEndings`: makes line-ending differences equivalent in fingerprints of annotated file inputs.

Do not mix annotations merely to “boost caching”; each annotation is an **assertion about input semantics**.

## 7. `@Classpath` and `@CompileClasspath` Are Not Forms of `PathSensitivity`

Gradle has specialized handling for Java/JVM classpaths. Two annotations:

~~~kotlin
@get:Classpath
abstract val runtimeClasspath: ConfigurableFileCollection
~~~

and:

~~~kotlin
@get:CompileClasspath
abstract val compileClasspath: ConfigurableFileCollection
~~~

provide deeper normalization than regular path handling.

### 7.1. `@Classpath`: Runtime Classpath Fingerprint

For a runtime classpath, Gradle understands:

- The name and absolute location of a JAR/directory **at the classpath entry level** normally do not matter.
- **Order of classpath entries matters**: the same class may be found in an earlier entry, affecting runtime.
- When inspecting a JAR/ZIP classpath, Gradle can ignore archive entry timestamps and the ordering of entries inside the archive.
- However, meaningful contents of classes/resources are still accounted for, unless further normalization is configured.

For example, the same JAR rebuilt with different ZIP timestamps yet identical class/resource bytes: `@Classpath` can treat them as equivalent. Conversely, changing `application.properties` read by tests can make the fingerprint differ.

**Do not** replace `@Classpath` with `@PathSensitive(NONE)` on a set of JAR files: you would lose classpath ordering semantics and specialized archive normalization.

### 7.2. `@CompileClasspath`: Evaluates API/ABI Significant for Compilation

`@CompileClasspath` applies normalization tailored for compile avoidance. Why?

If a dependency class changes the **implementation of private methods** without changing the public ABI used by consumer sources, consumer Java code does not need recompilation in many cases. Gradle can avoid unnecessary compilation tasks.

Typically, compile classpath normalization ignores:

- Resource files that do not affect the task's Java compilation.
- ZIP timestamps/entry order.
- Bytecode implementation details that do not alter the relevant ABI.

And focuses on:

- Class signatures/public/protected APIs and elements Gradle determines are significant for compilation.
- Constants/annotations/type metadata when they can affect compiled consumers.
- Classpath entry order due to resolution semantics.

**Limitation:** Do not infer “every method body change is always ignored” for every compiler, annotation processor, language, or bytecode feature. Compilers/plugins may read resources or implementation details; in such cases `@CompileClasspath` can be **too permissive**, requiring proper extra inputs or `@Classpath`. For built-in `JavaCompile`, Gradle has dedicated knowledge of incremental compilation and ABI.

### 7.3. When to Use Which Annotation?

| Actual Input | Typically Appropriate Annotation |
| --- | --- |
| Single config file, output independent of name/path | `@InputFile + @PathSensitive(NONE)` |
| Directory preserving hierarchy in output | `@InputDirectory + @PathSensitive(RELATIVE)` |
| Copied files where changing parent path is a real change | `@InputFiles + @PathSensitive(RELATIVE)` |
| Java runtime classpath used to run tests/tools | `@Classpath` |
| Java compile classpath where task cares only about compile API | `@CompileClasspath` |
| A value like `formatVersion`/`encoding`/`algorithm` | `@Input` |
| A JAR file whose raw ZIP bytes must be analyzed | `@InputFile + @PathSensitive(NONE)`, **not** `@Classpath` if ZIP metadata bytes matter |

### 7.4. Do Not Blindly Ignore Paths of Native Tools

Native compilers, code generators, Python/Ruby tasks, or custom processors may react to relative file paths/filenames differently from Java tooling. `@Classpath` is designed for JVM classpath semantics; do not apply it to arbitrary file sets just for cache hits.

## 8. Content Normalization: Not Just Paths

Path normalization answers “which paths matter”; content normalization answers “which parts of content matter for the output.”

### 8.1. Runtime Classpath Normalization

Suppose a JAR contains the file:

~~~text
build-info.properties
~~~

with volatile data:

~~~properties
ci.job.id=12345
build.timestamp=2026-11-09T09:00:00Z
~~~

If tests **neither read nor depend on** this file, every build regenerating the JAR could cause needless cache misses. Gradle lets you configure:

~~~kotlin
normalization {
    runtimeClasspath {
        ignore("build-info.properties")
    }
}
~~~

For runtime classpath inputs in the project, files matching the pattern are omitted from the **normalized fingerprint**. **The real file still remains inside the JAR** and runtime code can still read it. Normalization does not rewrite archives, delete resources, or alter the runtime dependency graph.

### 8.2. Patterns Can Match Multiple Archive Entries

Example:

~~~kotlin
normalization {
    runtimeClasspath {
        ignore("META-INF/build-info.properties")
        ignore("**/generated-build-id.txt")
    }
}
~~~

Patterns can target archive entries and resources under Gradle's runtime classpath normalization rules. Keep patterns narrow. If `**/generated-build-id.txt` accidentally matches a resource tests actually use, the cache will not be invalidated when that resource changes.

### 8.3. `META-INF` Normalization

Gradle supports selectively filtering metadata that does not affect results:

~~~kotlin
normalization {
    runtimeClasspath {
        metaInf {
            ignoreAttribute("Build-Time")
            ignoreProperty("ci.job.id")
        }
    }
}
~~~

`ignoreAttribute` handles named manifest attributes per normalization semantics; `ignoreProperty` handles matching property keys inside `META-INF`. These rules **do not mean all metadata is ignored**, and they do not modify the JAR file itself.

Use only after proving tests/processes do not read that metadata. If an application calls `Package.getImplementationVersion()`, the manifest `Implementation-Version` may matter. **Do not** ignore all manifests or `META-INF/**` just to boost cache hits; plugin descriptors, services, and security metadata can affect runtime.

### 8.4. Properties Normalization

Under classpath normalization, Gradle can parse `.properties` files and ignore differences in comments, whitespace, and property ordering in the normalized view, per current rules. You can also configure ignoring specific inconsequential keys; files that fail to parse validly may fall back to raw contents.

**Do not confuse** `runtimeClasspath`-normalized properties with a task reading a regular `@InputFile`. A task hashing raw bytes must see comment/whitespace edits; if you want semantic properties fingerprinting, declare and handle it with appropriate logic.

### 8.5. What Counts as “Irrelevant”?

A field is irrelevant only if **changing that field never changes observable task outputs** across every case the task commits to handle.

Examples that may be irrelevant:

- Audit-only build timestamps never read by tests.
- Comments in `.properties` when the runtime parser uses key-value semantics only.
- ZIP entry timestamps when runtime cares only about extracted bytes.

Important examples (NOT irrelevant):

- `META-INF/services/*`: service discovery depends on contents.
- `META-INF/MANIFEST.MF`: `Main-Class`, class-path, multi-release metadata can govern runtime behavior.
- `application.properties`: application runtime behavior.
- File paths inserted by a task into generated output.
- Content hashes in signature/checksum workflows.

Follow a **safety first, optimization second** policy.

## 9. `NormalizeLineEndings`: CRLF and LF

A text file may be checked out on Windows as CRLF and on Linux as LF. If a task produces **identical** output after normalizing line endings, you can declare:

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
@get:NormalizeLineEndings
abstract val sourceDirectory: DirectoryProperty
~~~

Gradle treats line-ending differences within the annotation's scope as equivalent in input fingerprints.

**Mandatory condition:** the task action must also process both input variants to produce **identical output**. If the action copies raw bytes, CRLF vs LF still changes the output, making `@NormalizeLineEndings` an incorrect declaration that can cause false cache hits.

In the lab in Section 12, the code intentionally normalizes CRLF/CR to LF before creating output.

### 9.1. `NormalizeLineEndings` Is Not General Whitespace Normalization

It does not ignore:

- Spaces inside content.
- Letter changes.
- Encoding changes.
- Filename changes.
- Adding/removing meaningful data lines.

Do not apply this annotation to binary resources that have no concept of text line endings in the task's format.

## 10. `@IgnoreEmptyDirectories` and `@SkipWhenEmpty`

A source directory may contain an empty folder:

~~~text
src/templates/
├── mail/
│   └── welcome.txt
└── unused/
    └── (empty)
~~~

If the task only lists/copies **files**, the empty directory does not affect output. `@IgnoreEmptyDirectories` stops Gradle from treating empty directory structure as a significant change.

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
@get:IgnoreEmptyDirectories
abstract val sourceDirectory: DirectoryProperty
~~~

If the task creates empty directories in the output, this annotation may be wrong. **Task action and declaration must agree.**

`@SkipWhenEmpty` is different. It expresses that if the source input is empty, the task can be skipped. If the task **must** create an empty file or header-only report even when the input directory is empty, do not apply skip-when-empty carelessly.

## 11. Runnable Mini-project: Two Cacheable Tasks, Two Path Semantics

This section provides **a complete Gradle Kotlin DSL project**, runnable with Gradle supporting JDK 17.

The first task `renderIndex` reads a directory tree and generates an index containing **relative paths** → uses `PathSensitivity.RELATIVE`.

The second task `hashInput` reads one file and computes the SHA-256 of **raw bytes**, writing neither name nor path to the result → uses `PathSensitivity.NONE`.

Both are typed tasks with `@CacheableTask` and declared inputs/outputs.

### 11.1. Project Structure

~~~text
normalization-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── records/
        ├── a.txt
        └── sub/
            └── b.txt
~~~

File `a.txt` contains:

~~~text
apple
~~~

File `sub/b.txt` contains:

~~~text
banana
~~~

In the code blocks above, editors typically append a trailing newline. `renderIndex` normalizes line endings and trims trailing newlines so the illustrative output is deterministic. If files contain different content, the output adjusts accordingly.

### 11.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "normalization-lab"
~~~

### 11.3. Complete `build.gradle.kts`

~~~kotlin
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.security.MessageDigest
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.IgnoreEmptyDirectories
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.NormalizeLineEndings
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id("base")
}

@CacheableTask
abstract class RenderIndex : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    @get:IgnoreEmptyDirectories
    @get:NormalizeLineEndings
    abstract val sourceDirectory: DirectoryProperty

    @get:Input
    abstract val prefix: Property<String>

    @get:OutputFile
    abstract val resultFile: RegularFileProperty

    @TaskAction
    fun render() {
        val root = sourceDirectory.get().asFile.toPath()
        val records = mutableListOf<String>()

        Files.walk(root).use { paths ->
            paths.filter { Files.isRegularFile(it) }
                .forEach { file ->
                    val relative = root.relativize(file)
                        .toString().replace('\\', '/')
                    val content = Files.readString(
                        file, StandardCharsets.UTF_8
                    )
                        .replace("\r\n", "\n")
                        .replace('\r', '\n')
                        .trimEnd('\n')
                        .replace("\\", "\\\\")
                        .replace("\n", "\\n")

                    records.add(relative + "=" + content)
                }
        }

        records.sort()
        val output = prefix.get() + "\n" +
            records.joinToString(separator = "\n", postfix = "\n")

        val target = resultFile.get().asFile.toPath()
        Files.createDirectories(target.parent)
        Files.writeString(target, output, StandardCharsets.UTF_8)
    }
}

@CacheableTask
abstract class HashInput : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val inputFile: RegularFileProperty

    @get:OutputFile
    abstract val digestFile: RegularFileProperty

    @TaskAction
    fun hash() {
        val bytes = Files.readAllBytes(inputFile.get().asFile.toPath())
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(bytes)
        val hex = digest.joinToString("") { byte ->
            "%02x".format(byte.toInt() and 0xff)
        }

        val target = digestFile.get().asFile.toPath()
        Files.createDirectories(target.parent)
        Files.writeString(
            target, hex + "\n", StandardCharsets.UTF_8
        )
    }
}

tasks.register<RenderIndex>("renderIndex") {
    group = "verification"
    description = "Generates an index using relative paths"

    sourceDirectory.set(
        layout.projectDirectory.dir("src/records")
    )
    prefix.set("INDEX_V1")
    resultFile.set(
        layout.buildDirectory.file("generated/index.txt")
    )
}

tasks.register<HashInput>("hashInput") {
    group = "verification"
    description = "Hashes one file ignoring its name and path"

    inputFile.set(
        layout.projectDirectory.file("src/records/a.txt")
    )
    digestFile.set(
        layout.buildDirectory.file("hash/a.sha256")
    )
}
~~~

**Note:** This is the complete `build.gradle.kts` file for the lab. No Java sources are required to execute the two Gradle tasks; the task types are written in Kotlin DSL build logic using the **JDK 17 standard library**. Section 14 provides an additional standalone Java 17 program with `javac`/`java`.

### 11.4. Why Does `renderIndex` Use `RELATIVE`?

The output contains:

~~~text
a.txt
sub/b.txt
~~~

If `sub/b.txt` changes to `archive/b.txt`, the output path must change. Hence `NAME_ONLY` or `NONE` is **wrong**. Moving the entire workspace from `/home/alice` to `/ci/agent` without changing relative files/contents must keep the output identical, so `ABSOLUTE` is unnecessary.

### 11.5. Why Does `hashInput` Use `NONE`?

The task hashes raw `bytes` and outputs only the digest string without writing the input filename. Two files:

~~~text
src/records/a.txt
src/renamed/input-data.txt
~~~

yield the same output hash if their bytes match. There is no need to include the path in the cache key. `PathSensitivity.NONE` is the exact semantic declaration **because the implementation adheres to it**.

If the task is modified to output `filename + ":" + hex`, you must change the path sensitivity or declare the filename as a separate `@Input`.

### 11.6. Why Did `renderIndex` Normalize Line Endings?

The task reads UTF-8 text:

~~~kotlin
.replace("\r\n", "\n")
.replace('\r', '\n')
~~~

before generating the output. Therefore CRLF vs LF does not alter the output when logical lines match. `@NormalizeLineEndings` aligns with that behavior.

`trimEnd('\n')` drops trailing newlines from each file's content in the index output. This **does not mean Gradle automatically ignores other newline differences**. Changing the number of trailing blank lines can still alter the fingerprint even if the action produces identical output; that is an unnecessary cache miss rather than a wrong output. When more complex normalization is desired, design an explicit input model/transform.

### 11.7. Deterministic Task Output

`records.sort()` ensures that `Files.walk`'s iteration order (which is not guaranteed to be stable) does not reorder outputs. `Files.writeString` writes UTF-8, and the header/records contain no current time, absolute paths, volatile env vars, or random numbers.

For `hashInput`, SHA-256 of bytes is deterministic. Neither task writes over the other's output path.

### 11.8. Demo Limitations

- Source files are assumed to be valid UTF-8 text.
- Directories do not use symlinks or complex permission behaviors.
- The example uses JDK 17+ and a Gradle version supporting the APIs.
- Cache relocation can additionally depend on task implementation classpath, toolchain, and Gradle version; correct path sensitivity **does not by itself guarantee** cache hits across every machine.
- This is an example for understanding input normalization, not a full production file indexing tool.

## 12. Running the Lab and Reading Exact Results

Inside `normalization-lab`, if a fresh project lacks a Gradle Wrapper, use an installed Gradle:

~~~bash
gradle --build-cache clean renderIndex hashInput
~~~

After succeeding, the file:

~~~text
build/generated/index.txt
~~~

has the **exact content** (with the sample files declared above):

~~~text
INDEX_V1
a.txt=apple
sub/b.txt=banana
~~~

This is **file content**, not full Gradle stdout. Hash output:

~~~text
build/hash/a.sha256
~~~

contains a SHA-256 hex string of the actual bytes in `src/records/a.txt` plus a newline. **No fake fixed hash is provided here** because whether the file has a trailing newline changes the bytes and the digest.

### 12.1. Reading Outputs

Linux/macOS:

~~~bash
cat build/generated/index.txt
cat build/hash/a.sha256
~~~

Windows PowerShell:

~~~powershell
Get-Content .\build\generated\index.txt
Get-Content .\build\hash\a.sha256
~~~

### 12.2. Second Run Without Changing Inputs

~~~bash
gradle --build-cache renderIndex hashInput
~~~

If nothing changed and output files remain intact, Gradle normally shows:

~~~text
> Task :renderIndex UP-TO-DATE
> Task :hashInput UP-TO-DATE
~~~

This outcome is not promised across every version/toolchain or if inputs/outputs were modified. Inspect the actual task outcomes in your environment.

### 12.3. Deleting Outputs and Testing Build Cache

~~~bash
gradle --build-cache clean renderIndex hashInput
~~~

If matching cache entries already exist, both tasks can display:

~~~text
> Task :renderIndex FROM-CACHE
> Task :hashInput FROM-CACHE
~~~

`clean` deletes build outputs yet does **not** delete the local build cache. If the cache hasn't been populated yet, tasks execute normally; `FROM-CACHE` is not guaranteed after a single run.

### 12.4. Enabling `--info` to Find Execution Reasons

~~~bash
gradle --build-cache renderIndex --info
~~~

Gradle may print why a task is not up-to-date, why cache wasn't used, or which input property changed. Exact messages vary by Gradle version and task implementation; do not treat a literal log line as an API contract.

### 12.5. A Handy Note to Prevent Confusion

**`UP-TO-DATE` does not prove the build cache works.**

**`FROM-CACHE` does not prove the task action just ran.**

**`EXECUTED` does not mean Gradle ignored normalization** — sometimes the input truly changed or no matching cache entry exists.

## 13. Experiments Changing File Paths and Bytes

Using the lab project exactly as in Section 11, the experiments below highlight the difference between `NONE` and `RELATIVE`. Run each experiment and **restore** the file/build script before trying the next step.

### 13.1. Changing Input Bytes

Change `src/records/a.txt` from:

~~~text
apple
~~~

to:

~~~text
orange
~~~

Run:

~~~bash
gradle --build-cache renderIndex hashInput
~~~

Both tasks must treat the input content as changed (unless the cache already has a matching output for the new content): `renderIndex` emits `a.txt=orange`, and `hashInput` produces a new SHA-256. This proves `NONE` **does not skip checking content**.

### 13.2. Changing Relative Hierarchy

Keep `b.txt`'s bytes yet move:

~~~text
src/records/sub/b.txt
~~~

to:

~~~text
src/records/archived/b.txt
~~~

`renderIndex` uses `RELATIVE`. Output content must change from:

~~~text
sub/b.txt=banana
~~~

to:

~~~text
archived/b.txt=banana
~~~

If `NONE`/`NAME_ONLY` were wrongly declared on a directory tree, Gradle might see normalized inputs as unchanged despite the output logic changing.

### 13.3. Changing Absolute Checkout Root

Copy the **entire project** to another directory with identical input files, build script, and Gradle toolchain. Because `renderIndex` uses `RELATIVE` and `hashInput` uses `NONE`, these two file-input properties themselves do not tie the cache key to the absolute checkout path.

However, to **actually achieve `FROM-CACHE`** you also need:

- Identical task implementation/cache key.
- Compatible Gradle/plugin versions.
- Identical other declared inputs.
- Output caching enabled and cache entry present.
- No absolute paths in other input properties or task implementation.
- Stable output bytes and no external side effects.

Do not conclude “copied project, didn't see `FROM-CACHE`” means `PathSensitivity` failed; read diagnostics first.

### 13.4. Renaming Input File While Keeping Bytes

Suppose `hashInput` is configured to use `src/copy/renamed.txt` with **identical bytes to `a.txt`**. Because the task computes only the raw SHA-256, `NONE` is right: a basename change does not alter the normalized file input fingerprint.

For `renderIndex`, renaming `a.txt` to `first.txt` changes the index output because the output preserves relative filenames. `RELATIVE` detects that.

### 13.5. Changing Line Endings

Convert `a.txt` from LF to CRLF without changing logical text. Because `renderIndex` declares `@NormalizeLineEndings` and its task action normalizes line endings, the logical output does not change. `hashInput` **reads raw bytes** and declares no line-ending normalization, so the SHA-256 of raw file bytes differs.

This demonstrates **two tasks consuming the same file with different input semantics**. There is no single “globally right normalization for every consumer.”

### 13.6. Adding an Empty Folder

Create an empty `src/records/unused/`. `renderIndex` does not read empty directories to generate records and has `@IgnoreEmptyDirectories`, so changing only an empty folder should not alter the task's output. If a task genuinely needs to reproduce empty directory layouts, do **not** use this annotation.

## 14. Standalone Java 17: Simulating Path Fingerprint Differences

`PathSensitivity` is a Gradle API, yet its meaning can be illustrated **with pure JDK Java 17**. The following program creates files in two distinct checkout roots, compares absolute/relative/base names and raw bytes, and prints deterministic output. It **does not call Gradle internals**; it merely illustrates comparison semantics.

### 14.1. `PathComparisonDemo.java`

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.Objects;
import java.util.stream.Stream;

public final class PathComparisonDemo {
    private PathComparisonDemo() {
    }

    public static void main(String[] args) throws IOException {
        Path workspace = Files.createTempDirectory("path-input-demo-");
        try {
            Path rootA = workspace.resolve("checkout-A");
            Path rootB = workspace.resolve("checkout-B");
            Path first = rootA.resolve("templates/mail/notice.txt");
            Path second = rootB.resolve("templates/mail/notice.txt");
            Path moved = rootB.resolve("templates/other/notice.txt");

            Files.createDirectories(first.getParent());
            Files.createDirectories(second.getParent());
            Files.createDirectories(moved.getParent());

            Files.writeString(first, "hello", StandardCharsets.UTF_8);
            Files.writeString(second, "hello", StandardCharsets.UTF_8);
            Files.writeString(moved, "hello", StandardCharsets.UTF_8);

            System.out.println("ABSOLUTE_EQUAL="
                    + first.toAbsolutePath().equals(second.toAbsolutePath()));
            System.out.println("RELATIVE_EQUAL="
                    + rootA.relativize(first).equals(rootB.relativize(second)));
            System.out.println("NAME_ONLY_EQUAL="
                    + first.getFileName().equals(second.getFileName()));
            System.out.println("CONTENT_EQUAL="
                    + Objects.deepEquals(
                            Files.readAllBytes(first),
                            Files.readAllBytes(second)
                    ));
            System.out.println("MOVED_RELATIVE_EQUAL="
                    + rootA.relativize(first).equals(rootB.relativize(moved)));
            System.out.println("MOVED_NAME_ONLY_EQUAL="
                    + first.getFileName().equals(moved.getFileName()));
        } finally {
            try (Stream<Path> paths = Files.walk(workspace)) {
                for (Path path : paths.sorted(Comparator.reverseOrder())
                                      .toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

**Java arrays note:** `Objects.deepEquals(byte[], byte[])` compares array contents via deep comparison, so it is valid for the example. `java.util.Arrays.equals(...)` can also be used for clarity. All files are written with identical raw bytes `hello`.

### 14.2. Compile and Run

Linux/macOS:

~~~bash
javac --release 17 PathComparisonDemo.java
java PathComparisonDemo
~~~

Windows PowerShell:

~~~powershell
javac --release 17 .\PathComparisonDemo.java
java PathComparisonDemo
~~~

**Exact stdout**:

~~~text
ABSOLUTE_EQUAL=false
RELATIVE_EQUAL=true
NAME_ONLY_EQUAL=true
CONTENT_EQUAL=true
MOVED_RELATIVE_EQUAL=false
MOVED_NAME_ONLY_EQUAL=true
~~~

Requires permission to create/delete the user's temporary directory. The program creates a random temp root yet **does not print the root path**, keeping stdout stable.

### 14.3. Why Doesn't the Java Demo Replace Task Tests?

`PathComparisonDemo` only compares paths/bytes directly using the JDK; it **does not** compute Gradle task fingerprints or build cache keys. To prove a task uses normalization properly, you must run Gradle tasks, change inputs per experiment, and check outputs/task outcomes. Factors such as task implementation classpath and normalized classpath order are not simulated by this program.

## 15. Runtime API Instead of Annotations

Besides typed task classes, Gradle lets you declare task inputs/outputs during registration:

~~~kotlin
import org.gradle.api.tasks.PathSensitivity

tasks.register("inspectTemplates") {
    inputs.files(fileTree("src/templates"))
        .withPropertyName("templates")
        .withPathSensitivity(PathSensitivity.RELATIVE)
        .ignoreEmptyDirectories()

    outputs.file(
        layout.buildDirectory.file("reports/templates.txt")
    )
}
~~~

**This is an input/output declaration fragment, not a complete task:** it lacks `@TaskAction`/`doLast` processing files and produces no output. It demonstrates the runtime API `inputs.files(...).withPathSensitivity(...)`.

When writing logic with richer behavior, prefer a typed task class with properties/annotations because:

- The input/output contract is clearly visible in one class.
- Task implementation is easier to test.
- Easier to reuse across convention/binary plugins.
- Better support for lazy configuration and task validation.
- No need to capture `Project` or mutable buildscript state in the task action.

### 15.1. Do Not Declare the Same Property Twice

If a task class already annotates `@get:InputFiles` and also registers a duplicate runtime input with the same name `sourceFiles`, Gradle may fail or snapshot unexpectedly. Pick one consistent declaration model for each input property.

### 15.2. When to Use the Runtime DSL?

Appropriate for adding an input to an existing task type or prototyping a small ad-hoc task. Maintainable dedicated tasks should consolidate their input/output contracts inside a class and avoid configuration-time side effects.

## 16. Groovy DSL: Identical Semantics

If a project uses `build.gradle` instead of `build.gradle.kts`, `@InputFile`/`@PathSensitive` annotations in Java/Groovy/Kotlin task types carry **the exact same meaning**. Groovy syntax for configuring the runtime API:

~~~groovy
import org.gradle.api.tasks.PathSensitivity

tasks.register('inspectTemplates') {
    inputs.files(fileTree('src/templates'))
        .withPropertyName('templates')
        .withPathSensitivity(PathSensitivity.RELATIVE)
        .ignoreEmptyDirectories()

    outputs.file(layout.buildDirectory.file('reports/templates.txt'))
}
~~~

This is the equivalent fragment to Section 15, also **without a task action**.

### 16.1. Declaring `runtimeClasspath` Normalization in Groovy DSL

~~~groovy
normalization {
    runtimeClasspath {
        ignore 'build-info.properties'
        metaInf {
            ignoreAttribute 'Build-Time'
        }
    }
}
~~~

Functionally equivalent to the Kotlin DSL version. It affects the **runtime classpath fingerprint** in the project where configured, without rewriting Java class files or JARs.

### 16.2. `PathSensitive` in a Java Task Type Works with Both DSLs

~~~java
package demo.gradle;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;

public abstract class ContentTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    public abstract RegularFileProperty getInputFile();
}
~~~

This is a **class skeleton**, lacking `@OutputFile` or `@TaskAction` so it is not a complete runnable task. It shows that annotations belong to the Gradle task type **independently of Groovy/Kotlin DSL** on the consumer side.

## 17. `RELATIVE` Has Limitations with Multiple Input Roots

If a task accepts two directories:

~~~text
src/main/resources/config.json
src/test/resources/config.json
~~~

and configures each root separately, the normalized path inside both can be `config.json`. If the output must distinguish main vs test, either:

- Declare two separate input properties, e.g., `mainResources` and `testResources`, or
- Use a common root so normalized paths include `main/resources/...` and `test/resources/...`, or
- Add an explicit scope/identity input in the task model.

**Do not** rely on unpredictable implementation details to distinguish inputs with identical basenames/relative paths when the task itself uses that identity.

### 17.1. `NAME_ONLY` and Collisions

If a collection contains:

~~~text
src/main/templates/index.txt
src/test/templates/index.txt
~~~

and the task output depends on **both path and content per group**, `NAME_ONLY` can lose parent hierarchy. This easily prevents Gradle from detecting an important path move.

To preserve semantics, use `RELATIVE` with proper roots or separate input properties.

### 17.2. `PathSensitivity.NONE` Does Not Deduplicate Files

`NONE` ignores paths; it does not instruct Gradle to **deduplicate input files** by content, shrink the file collection, or alter the task's algorithm. It governs only the path component in fingerprints. Do not use `NONE` expecting the task to process only one file from a set of many files sharing identical bytes.

## 18. `JavaCompile`, Tests, and Archive Tasks: Real-world Application

### 18.1. Java Compile Avoidance

Gradle `JavaCompile` uses intelligent compile classpath fingerprinting. For example, module `:api` has a class:

~~~java
package demo.api;

public final class MathApi {
    public static int doubleIt(int value) {
        return value * 2;
    }
}
~~~

Consumer `:app` compiles against `MathApi.doubleIt(int)`. If `:api` changes the method body from `return value * 2` to `return value + value` while preserving the public API signature, Gradle can avoid recompiling the consumer because the ABI did not change.

Yet `:app` runtime tests may still need to re-run, because dependency behavior changed. That is why `@CompileClasspath` and `@Classpath` **differ**.

### 18.2. Runtime Test Classpath

Gradle's `Test` task typically has a runtime classpath; if class bytes change, tests may need to re-run. If only JAR timestamps or entry ordering change while contained entries have identical semantic contents, runtime classpath normalization can avoid unnecessary reruns.

Never blanket-ignore resources like `META-INF/services/**` since `ServiceLoader`/framework discovery may depend on them.

### 18.3. Resource Processing/Copy/ZIP

A task copying resources whose output preserves directory hierarchy needs **`RELATIVE`** (on custom inputs). `jar`/`zip` tasks are implemented by Gradle/plugins with specialized input/output rules; you cannot alter all built-in fingerprints simply by attaching annotations from the build script.

If a task builds a ZIP where raw ZIP timestamps are desired output, design explicit reproducibility. Input normalization does not modify output ZIP timestamps.

### 18.4. Gradle Archive Reproducibility and Normalization Are Two Issues

- **Reproducible archive**: strives to make output ZIP/JAR bytes identical across builds with identical inputs.
- **Classpath normalization**: lets Gradle treat two JAR inputs as semantically equivalent despite different ZIP timestamps/order.

A JAR that is not byte-identical can still be normalized-equivalent for a **runtime classpath**, yet that does not prove the two files have the same SHA-256. For artifact signing/checksums, you must hash **raw bytes**.

## 19. Distinguishing Configuration Cache, Build Cache, and Fingerprints

| Feature | What Is Reused | How `PathSensitivity` Relates |
| --- | --- | --- |
| Up-to-date check | Skips task execution when local inputs/outputs match | Uses normalized input snapshots |
| Build Cache | Restores task output from cache key | Uses normalized inputs, determines relocatability |
| Incremental task | Processes only changed inputs | Path semantics govern file-change identification |
| Configuration Cache | Reuses configuration/task graph | Not an output file cache; has separate constraints |
| Dependency cache | Downloaded modules/artifacts | Not a task output build cache |
| Artifact transforms cache | Transformed dependencies | Has its own normalization/caching rules |

Do not see a faster Gradle command and conclude it worked thanks to `PathSensitivity`. It could be a warmed-up daemon, incremental compiler, dependency caches, or Configuration Cache.

### 19.1. Configuration Cache Is Enabled by a Different Flag

~~~bash
gradle renderIndex --configuration-cache
~~~

The second run can reuse configuration if scripts/tasks satisfy constraints. Yet the task itself may still `EXECUTE` if an input changed. Conversely, a task can be `UP-TO-DATE` even when Configuration Cache is off.

### 19.2. Build Cache Is Enabled Independently

~~~bash
gradle renderIndex --build-cache
~~~

They can be combined:

~~~bash
gradle renderIndex --build-cache --configuration-cache
~~~

They optimize **two different parts** of the build lifecycle.

## 20. False Cache Hits Are More Dangerous Than Cache Misses

### 20.1. False Miss

Task output doesn't change, yet Gradle considers the input different → re-runs.

Example: `ABSOLUTE` instead of `RELATIVE` makes workspace relocation cause a cache miss. The consequence is mainly **slower builds**.

### 20.2. False Hit

Output **ought to change**, yet Gradle considers normalized inputs identical → skips the task or restores stale output.

Example: A task builds an index containing relative paths, yet declares `@PathSensitive(NONE)` on the directory input. Moving `sub/b.txt` to `archived/b.txt` with identical bytes lets Gradle reuse the old cached result even though the index should change.

Possible consequences:

- Wrong binary/release artifact.
- Missing resources or resources packaged in the wrong folder.
- Codegen output from a stale template.
- Tests failing to re-run when relevant inputs changed.
- False passing builds.
- Hard-to-reproduce bugs appearing only once caches are warm.

**Rule:** if normalization hasn't been proven safe, pick the more conservative level first and then optimize under testing.

### 20.3. `ignore()` Rules Can Also Cause False Hits

If a test task reads `build-info.properties` to determine expected behavior while build logic configures:

~~~kotlin
normalization {
    runtimeClasspath {
        ignore("build-info.properties")
    }
}
~~~

then changes to that file may fail to invalidate the runtime classpath fingerprint. That is a build configuration bug.

**Never** ignore an input just because a file changes frequently; prove first that the file **does not affect outputs of the consumer task**.

### 20.4. Secrets and Network Inputs

A task reading a secret token or API response can produce different outputs even when normalized files haven't changed. Declare proper inputs and evaluate whether to **disable caching** for security, nondeterminism, or side effects. Never carelessly store secrets in build cache key logs or artifacts.

## 21. Diagnostic Workflow When a Task Unexpectedly Reruns

### Step 1. Identify the Task Outcome

~~~bash
gradle --build-cache renderIndex --info
~~~

Observe whether the actual outcome is `EXECUTED`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`.

### Step 2. Verify Task Has Proper Declared Inputs/Outputs

Check custom task type annotations:

~~~text
@Input / @InputFile / @InputDirectory / @InputFiles
@PathSensitive / @Classpath / @CompileClasspath
@OutputFile / @OutputDirectory
@CacheableTask or caching policy
~~~

If a task declares no outputs, up-to-date/caching behavior differs from tasks with outputs. Never slap `@CacheableTask` onto a task with unreplayable side effects.

### Step 3. Check Input Content vs Metadata

Is any file regenerated on every build?

- Generated timestamps/UUIDs.
- ZIP/JAR metadata even when Java classes are unchanged.
- Temporary absolute paths.
- Environment variables/Gradle properties.
- Plugin/toolchain versions.
- Nondeterministic file ordering.
- Untracked generated files.

### Step 4. Check Normalization Mode

For file inputs, see if `ABSOLUTE` causes relocation misses. For directory trees, `RELATIVE` usually fits. For raw-byte single-file transforms, `NONE` may apply.

### Step 5. Verify Output Does Not Depend on Ignored Data

Read `@TaskAction`/compiler/resource processing logic. If output embeds filename or relative path, do not ignore that part of the path.

### Step 6. Use Build Scan / Develocity When Available

Gradle build scans can provide cache key/task input comparisons and cache miss reasons. Use only services approved by your organization; scans/logs may contain paths, metadata, or sensitive data depending on configuration. Never upload internal diagnostics to public endpoints carelessly.

### Step 7. Write a Negative Test

Rename a path in a way that must change task output while keeping raw bytes identical. Verify Gradle detects the change. This catches **false hits** far better than measuring build duration alone.

## 22. Testing with Gradle TestKit

A reusable plugin/task type should have functional tests for caching and relocatability.

### 22.1. Essential Test Cases

1. **First execution**: task generates expected output.
2. **Second execution**: unchanged inputs → usually `UP-TO-DATE`.
3. **Input content change**: output and task state change accordingly.
4. **Relative path rename**: `RELATIVE` task detects the change.
5. **Absolute workspace relocation**: `RELATIVE`/`NONE` task can reuse cached outputs if all other cache key inputs match.
6. **Wrong path normalization negative test**: task output differs yet fingerprint doesn't → test must catch the bug.
7. **CRLF vs LF**: task with `@NormalizeLineEndings` must yield identical output.
8. **Classpath reorder**: `@Classpath` must reflect runtime search ordering.
9. **ABI-only change**: test compile avoidance if task uses `@CompileClasspath`.
10. **Declared output cleanup**: task does not overwrite/write outputs outside declared paths.

### 22.2. TestKit Approach (Pseudo-steps)

Create temporary directories A/B, each with identical build script and source inputs. Use `GradleRunner` to run:

~~~text
--build-cache renderIndex
--build-cache renderIndex
--build-cache clean renderIndex
~~~

Observe `TaskOutcome.SUCCESS`, `TaskOutcome.UP_TO_DATE`, or `TaskOutcome.FROM_CACHE` depending on cache state. For cross-workspace tests, configure **the same build cache location** for both fixtures or a shared cache backend; by default, temp dirs may use separate Gradle user homes, leading to false conclusions.

This is a **TestKit workflow**, not a standalone Java TestKit test; running it requires a plugin project and test framework setup. The focus here is ensuring semantic normalization tests are diagnostic rather than assuming a fixed outcome when the cache is cold.

### 22.3. Output Equality Matters More Than Task Outcome Alone

A task can report `FROM-CACHE` while returning **incorrect** output due to overly permissive normalization. In every test of a new task type, assert exact output content/bytes in addition to outcome. Use `Files.readString`/`Files.readAllBytes` in Java tests to compare.

## 23. Multi-project Builds and Normalization Policy

In multi-project Gradle builds, a custom plugin can declare reusable task types across multiple modules.

Example:

~~~text
root/
├── settings.gradle.kts
├── build-logic/
├── api/
└── app/
~~~

Each project uses a convention plugin to register `renderIndex` with local `src/records` and local `build/generated` output. If the task type has `@CacheableTask`, `RELATIVE` inputs, and a deterministic action, modules/workspaces can share cached outputs whenever cache keys genuinely match.

### 23.1. Keep Input Identity Clear

Do not let a convention plugin assume every module shares the same input tree if that is false. Let each module configure `sourceDirectory` and semantic inputs via managed properties.

### 23.2. Centralize Normalization Configuration Without Cross-project Mutation

For example, a convention plugin applied inside each target project:

~~~kotlin
normalization {
    runtimeClasspath {
        ignore("build-info.properties")
    }
}
~~~

Place this policy in a plugin **only if every consumer applying the plugin genuinely considers that file irrelevant**. Do not use `allprojects { }` from root to ignore metadata across modules with differing behavior.

### 23.3. Task Dependencies via Output Providers

If one task consumes another task's output:

~~~kotlin
someTask.inputFile.set(
    producerTask.flatMap { it.outputFile }
)
~~~

this is an **example fragment** using typed task properties/producer task providers declared elsewhere; it is not a standalone runnable line. Gradle infers the task dependency and snapshots the real output file. Avoid manually computing `file("other/build/...")` inside a task action without declaring the dependency/input.

## 24. Common Mistakes and Fixes

### Mistake 1. Omitting `@PathSensitive`

`@InputFile` defaults to `ABSOLUTE`, causing cache misses when workspace paths differ.

**Fix:** use `NONE` when output depends only on a single file's bytes, `RELATIVE` when relative path semantics are needed.

### Mistake 2. Defaulting Everything to `NONE` to Increase Cache Hits

A task preserving folder hierarchy in its output can get false hits when files move.

**Fix:** choose based on output behavior; directory trees typically use `RELATIVE`.

### Mistake 3. Confusing `NONE` with Skipping File Checks

**Fix:** content is still checked; `NONE` only ignores the path.

### Mistake 4. Choosing `NAME_ONLY` for a Template Hierarchy

`templates/admin/index.html` and `templates/user/index.html` share a basename; path hierarchy is meaningful.

**Fix:** use `RELATIVE`, or declare other metadata if only names truly matter.

### Mistake 5. Treating `ABSOLUTE` as “Safest” Forever

`ABSOLUTE` may be safe for correctness yet harms build cache relocatability.

**Fix:** check whether task output needs absolute paths; switch to a relative model when safe.

### Mistake 6. Putting `@Classpath` on Every ZIP/JAR Input

A task verifying raw JAR SHA-256/ZIP signatures fails because classpath normalization ignores ZIP timestamps/order.

**Fix:** use raw file input `@InputFile + @PathSensitive(NONE)`.

### Mistake 7. Using `@CompileClasspath` for Runtime Tests

Tests depend on method behavior/resources; compile ABI normalization can skip meaningful runtime changes.

**Fix:** use `@Classpath` for runtime classpaths.

### Mistake 8. Ignoring All of `META-INF`

May strip `META-INF/services` or runtime-affecting manifest metadata from fingerprints.

**Fix:** ignore only attributes/properties proven irrelevant.

### Mistake 9. Ignoring `build-info.properties` Even Though Tests Read It

**Fix:** stop ignoring the file, or isolate test policy so tests have an accurate input model.

### Mistake 10. `@NormalizeLineEndings` While Action Copies Raw Bytes

CRLF vs LF creates different output bytes even though Gradle treats inputs as equivalent.

**Fix:** normalize output in the action as well, or remove the annotation.

### Mistake 11. Not Declaring Encoding as `@Input`

Task behavior depends on `charset` yet reads an environment variable rather than a task property.

**Fix:** explicit `Property<String>` or encoding enum with `@Input`.

### Mistake 12. Output Contains `currentTimeMillis`

Identical normalized inputs yield different outputs every run, breaking reproducibility.

**Fix:** remove volatile data, generate deterministic outputs, or mark the task non-cacheable if genuinely time-dependent.

### Mistake 13. Two Tasks Writing to the Same Output Directory

Gradle cannot clearly assign task ownership, so output caching can be disabled.

**Fix:** use separate outputs; one task per output location contract.

### Mistake 14. Using `project.file(...)` Inside `TaskAction`

Fails to declare input path via managed property, risking Configuration Cache errors and hidden inputs.

**Fix:** inject `RegularFileProperty`/`DirectoryProperty`, annotate it, and read the property in the action.

### Mistake 15. File Collection with Colliding Relative Paths from Multiple Roots

The task needs to distinguish source categories, yet the fingerprint lacks identity.

**Fix:** use separate property names or full root paths, adding explicit identity.

### Mistake 16. Moving a File While Comparing File Bytes Only

Task output includes relative paths and therefore must change; hashing contents alone is insufficient.

**Fix:** `RELATIVE` instead of `NONE`.

### Mistake 17. Seeing `UP-TO-DATE` and Concluding Caching Is Healthy

Up-to-date uses local history and proves nothing about remote/shared cache reuse.

**Fix:** test `clean` + `--build-cache`, verify `FROM-CACHE`, and verify output correctness.

### Mistake 18. Seeing `FROM-CACHE` and Concluding Output Is Right

Misconfigured normalization can create false hits.

**Fix:** assert exact outputs after relocation, rename, and content changes.

### Mistake 19. Deleting `~/.gradle` to “Fix” Cache Misses

Wiping the cache slows builds down and does not alter normalized input semantics.

**Fix:** inspect declared inputs, task implementation, and fingerprint diagnostics first.

### Mistake 20. Ignoring Output File Paths

`@PathSensitive` is an annotation for input files, not a substitute for `@OutputFile`.

**Fix:** declare outputs explicitly, deterministically, and without overlaps.

### Mistake 21. Turning on `--configuration-cache` to Fix Build Cache

They are two distinct caches.

**Fix:** distinguish task output caching from configuration caching before optimizing.

### Mistake 22. Omitting `@CacheableTask` Yet Expecting `FROM-CACHE`

Custom tasks are not all cached by default; some are disabled by policy.

**Fix:** verify deterministic outputs and declared inputs/outputs, then add `@CacheableTask` when appropriate.

### Mistake 23. Reordering Runtime Classpath Yet Expecting Identical Fingerprint

Classpath lookup precedence can change behavior.

**Fix:** `@Classpath` considers entry order; do not normalize order away unconditionally.

### Mistake 24. Testing Only in the Local Workspace

The task hits cache misses or false hits when CI checkout paths differ.

**Fix:** functional tests across relocations with explicit shared cache setup.

## 25. Practice Exercises with Answers

### Exercise 1 — Choosing Level for Raw SHA-256

A task reads `config.txt` and outputs only the SHA-256 of its bytes.

**Answer:** `@InputFile + @PathSensitive(NONE)` because the output contains neither filename nor path.

### Exercise 2 — Choosing Level for an Asset Index

A task generates a list of `relative/path=file-content`.

**Answer:** `RELATIVE` because relative hierarchy appears in the output.

### Exercise 3 — Why Not `ABSOLUTE` for a Source Tree?

**Answer:** Full workspace paths differ between developer/CI machines, causing unnecessary fingerprint differences when output does not depend on absolute location.

### Exercise 4 — `NAME_ONLY` and Renaming a Parent Folder

`src/mail/a.txt` changes to `src/archive/a.txt` with identical bytes.

**Answer:** `NAME_ONLY` treats the normalized path as unchanged; valid only if output does not depend on parent directories.

### Exercise 5 — Does `NONE` Track Bytes?

**Answer:** Yes. `NONE` ignores paths, not file contents.

### Exercise 6 — Source Directory Relocation

Two workspaces contain the same `src/templates/sub/t.txt` with matching bytes.

**Answer:** `RELATIVE` fingerprints can match; `ABSOLUTE` fingerprints differ due to differing paths.

### Exercise 7 — Classpath Order

Two JARs A/B share a class name; classpath entry order is swapped.

**Answer:** Runtime classpath order matters and `@Classpath` considers order.

### Exercise 8 — Compile Avoidance

A dependency changes a private method body while preserving its public ABI.

**Answer:** `@CompileClasspath` can view the API as equivalent and skip consumer recompilation; runtime behavior/tests may still change.

### Exercise 9 — JAR Timestamps

Two JARs hold identical class/resource bytes yet different ZIP entry timestamps.

**Answer:** `@Classpath` can normalize timestamps; raw SHA-256 inputs must treat the bytes as different.

### Exercise 10 — Ignoring a Runtime Property

`build-info.properties` changes the CI job ID; tests neither read it nor depend on it for output.

**Answer:** You can configure `normalization.runtimeClasspath.ignore("build-info.properties")` after verifying safety.

### Exercise 11 — Tests Read `build-info.properties`

**Answer:** Do not ignore the file; ignoring it risks false cache hits.

### Exercise 12 — CRLF/LF

A task normalizes CRLF to LF before generating output.

**Answer:** `@NormalizeLineEndings` can be used if all output semantics remain consistent.

### Exercise 13 — Raw Copy Task

A task copies raw bytes verbatim, so CRLF vs LF produces different outputs.

**Answer:** Do not use `@NormalizeLineEndings` on that source.

### Exercise 14 — Empty Directories

A task reads only file contents; empty directories do not affect outputs.

**Answer:** `@IgnoreEmptyDirectories` may be appropriate.

### Exercise 15 — Second Outcome

The first run executes the task; on the second run inputs/outputs are unchanged.

**Answer:** Usually `UP-TO-DATE` via local execution history; `FROM-CACHE` is not needed.

### Exercise 16 — `clean` Then Run with `--build-cache`

**Answer:** If the task is cacheable and the key has an entry, it can be `FROM-CACHE`; if the cache is cold it executes normally.

### Exercise 17 — Cross-project Build Cache

A task runs on machines A and B with identical relative inputs and a shared cache, yet different plugin versions.

**Answer:** A cache miss can occur due to differing implementation classpath/version; correct `PathSensitivity` is necessary but not sufficient.

### Exercise 18 — `prefix` Changes

`renderIndex` changes `prefix` from `INDEX_V1` to `INDEX_V2`.

**Answer:** The `@Input` property changed, so Gradle must treat the task input as different and the output header must update.

### Exercise 19 — Reading an Undeclared Config

A task action reads a file outside the directory declared as input.

**Answer:** That is a hidden input; Gradle can falsely treat it as unchanged. Declare an extra file input property with proper path sensitivity.

### Exercise 20 — Task Output Contains an Absolute Path

A task report prints the absolute source path while declaring `RELATIVE`.

**Answer:** Wrong normalization. Design the report without absolute paths, or declare the absolute path as a real input and accept non-relocatable behavior.

### Exercise 21 — False Hit or False Miss?

Task output must change, yet Gradle reuses an old cache entry.

**Answer:** **False hit**, dangerous for correctness. A task re-running even though output didn't change is a **false miss**, mainly causing slowness.

### Exercise 22 — Expected Java Sample Output

Running `PathComparisonDemo.java` from Section 14, what is the `MOVED_RELATIVE_EQUAL` line?

**Answer:**

~~~text
MOVED_RELATIVE_EQUAL=false
~~~

Because the hierarchy differs (`templates/mail` vs `templates/other`).

## 26. Custom Gradle Task Review Checklist

| Question | When Is It Satisfied? |
| --- | --- |
| Task outputs declared? | `@OutputFile`/`@OutputDirectory` has right path/ownership |
| Task inputs fully declared? | No hidden reads of files/env/time/network without checking model |
| Single file path? | Uses `NONE` if output depends solely on raw contents |
| Directory hierarchy? | Uses `RELATIVE` if relative structure affects output |
| Is `ABSOLUTE` really needed? | Used only when absolute location is a semantic input |
| Is `NAME_ONLY` truly right? | Task cares solely about basename, not parent hierarchy |
| Classpath is a JVM classpath? | Uses `@Classpath`, proper order/ZIP normalization |
| Java compile ABI? | Uses `@CompileClasspath` only if compile API is the semantic input |
| Runtime ignore rules? | Ignores only metadata/resources proven irrelevant |
| Line endings? | `@NormalizeLineEndings` agrees with task output bytes |
| Empty dirs? | `@IgnoreEmptyDirectories` used only if task doesn't create/care about empty dirs |
| Cacheable? | `@CacheableTask` only when deterministic, replayable, with complete inputs/outputs |
| Stable output? | Sorted iteration, pinned encoding, no volatile timestamps/UUIDs |
| Multi-root inputs? | Clear input identity and path boundaries |
| Test correctness? | Verifies exact outputs after rename/move/content changes |
| Test cache? | Cases for `UP-TO-DATE`/`FROM-CACHE` and relocation where suitable |
| Configuration Cache? | No improper `Project` API usage inside task action |
| CI? | Shared cache enforces trust, pinned toolchains, and checked cache keys |

**Conclusion:** `PathSensitivity` is not a “trick to turn on caching,” but a **commitment regarding which parts of a file path genuinely affect the task output**. `ABSOLUTE` retains the full path, `RELATIVE` retains the relative hierarchy, `NAME_ONLY` retains the basename, and `NONE` drops the path while **still accounting for content**. For Java/JVM, `@Classpath` and `@CompileClasspath` supply deeper normalization; `normalization.runtimeClasspath` should only exclude metadata **proven meaningless**. Pick the level matching task behavior, declare inputs/outputs clearly, and verify both correctness and build-cache reuse—that is how incremental builds become both fast and reliable.

## 27. Official Documentation

- [Gradle — Important Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html) — input normalization, `PathSensitivity`, runtime/compile classpaths, and relocatability.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html) — recommending `NONE` for single input files, `RELATIVE` for directories, avoiding unnecessary `ABSOLUTE`.
- [Gradle — Incremental Build and Task Inputs](https://docs.gradle.org/current/userguide/incremental_build.html) — input/output annotations, caching/up-to-date, input normalization, and task dependency inference.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_builds.html) — `@Classpath`/`@CompileClasspath`, normalized classpaths, `TaskInputs` runtime API.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — cache keys, `@CacheableTask`, local/remote cache.
- [Gradle Javadoc — PathSensitivity](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitivity.html) — exact meanings of `ABSOLUTE`, `RELATIVE`, `NAME_ONLY`, `NONE`.
- [Gradle Javadoc — PathSensitive](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitive.html) — annotation for normalized file paths.
- [Gradle Javadoc — NormalizeLineEndings](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/NormalizeLineEndings.html) — line-ending normalization.
- [Gradle Javadoc — RuntimeClasspathNormalization](https://docs.gradle.org/current/javadoc/org/gradle/normalization/RuntimeClasspathNormalization.html) — ignore patterns/properties.
- [Gradle Javadoc — MetaInfNormalization](https://docs.gradle.org/current/javadoc/org/gradle/normalization/MetaInfNormalization.html) — `ignoreManifest`/`ignoreAttribute`/`ignoreProperty`.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — typed tasks, properties, annotations, and validation.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — differences from task output caching and requirements for custom tasks.
- [Gradle — Testing Gradle Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html) — Gradle TestKit and functional tests for build logic.
- [Oracle Java SE 17 — Files API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html) — `walk`/`readString`/`writeString` and filesystem operations.
