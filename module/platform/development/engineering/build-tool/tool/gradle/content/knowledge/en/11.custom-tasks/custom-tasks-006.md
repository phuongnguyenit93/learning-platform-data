# Path Normalization, Content Normalization, and Their Impact on Custom Task Reusability in Gradle

## 1. Objectives and core idea

When writing a Gradle custom task to generate documentation, produce source code, compile data, or package artifacts, there is an important question: **do two runs with identical input data produce the exact same result, even across different checkout locations, operating systems, or CI environments?**

Gradle does not merely compare file modification timestamps. For tasks declaring valid inputs/outputs, it can create a **fingerprint** from inputs, perform up-to-date checks, and, for cacheable tasks, reuse outputs from an earlier execution. However, absolute paths, line endings, encodings, file ordering, and undeclared environment data can reduce result reusability or cause incorrect cache hits.

This lesson focuses on three groups:

1. **Input path normalization**: using `@PathSensitive` and `PathSensitivity` to describe which part of a path actually affects output.
2. **Content normalization**: such as line endings, classpath normalization, and producing deterministic content/archives so two environments yield identical results.
3. **Correct reusability**: distinguishing up-to-date checks, local/remote build caches, relocatability, cache correctness, and reusing custom tasks across projects.

**Practical definition:** Two sets of declared inputs are *equivalent* if the custom task will produce the same logical/byte output for both, per the task contract. You may only ask Gradle to ignore input differences (via normalization) when this equivalence assumption **genuinely holds**.

### After this lesson you should be able to

- Explain why using absolute paths hurts caching when CI checks out code in two different directories.
- Accurately pick `ABSOLUTE`, `RELATIVE`, `NAME_ONLY`, or `NONE` based on task behavior.
- Use `@InputFile`, `@InputFiles`, `@Input`, `@OutputFile`, `@PathSensitive`, and `@NormalizeLineEndings` in custom tasks.
- Articulate the difference between **normalizing input fingerprints** and **actually normalizing output bytes**.
- Create a task with `@CacheableTask`, declaring inputs/outputs, producing reproducible results using UTF-8 and LF.
- Verify `UP-TO-DATE` vs `FROM-CACHE` using Gradle commands; recognize valid cache misses and risks of false cache hits.
- Design tasks reusable across directories and projects without implicitly reading wall-clock time, environment variables, or machine paths.

Examples use **Groovy DSL** (`build.gradle`), **Gradle Wrapper**, and JDK 17+ for Java code or custom task Java APIs. Linux/macOS commands start with `./gradlew`; on Windows PowerShell use `.\gradlew.bat`.

## 2. Inputs, outputs, and how Gradle decides whether to run a task

A simple task just prints a line:

~~~groovy
tasks.register('greet') {
    doLast {
        println 'Hello'
    }
}
~~~

It describes no artifacts saved on disk and lacks enough metadata to leverage up-to-date checks for artifacts.

Conversely, a file-generating task can declare:

- **`@Input`**: data values such as report name, mode, version, flags.
- **`@InputFile` / `@InputFiles` / `@InputDirectory`**: input files or directories; for file inputs, Gradle tracks contents and how paths are normalized.
- **`@OutputFile` / `@OutputDirectory`**: result files or directories.
- **`@TaskAction`**: code executed when the task runs.
- **`@CacheableTask`**: confirms the task type meets the caching contract, provided remaining conditions hold.

A general cycle:

~~~text
Declare task and properties
          |
          v
Task selected in task graph
          |
          v
Gradle reads input snapshot (values, contents, normalized paths)
          |
          +---- current output valid? ----> UP-TO-DATE
          |
          +---- build cache has matching entry? ----> FROM-CACHE (restore output)
          |
          v
      Execute @TaskAction
          |
          v
Produce/snapshot output -> store in cache if task is eligible
~~~

This is a conceptual diagram. Gradle's task execution engine also involves skip conditions, incremental APIs, task history, task validation, and reasons caching may be disabled.

### 2.1. Three properties that are not synonymous

| Property | Question it answers |
| --- | --- |
| **Correctness** | Are declared inputs and fingerprinting sufficient to avoid reusing the wrong result? |
| **Reproducibility** | Do identical logical inputs produce identical outputs (usually byte-for-byte) across equivalent runs/environments? |
| **Relocatability** | Does the task avoid depending on the absolute path of the project directory so cache entries can be reused after moving checkouts? |

A task can be **deterministic** yet non-relocatable: it always writes full absolute paths into its report. A task can be **relocatable** yet non-deterministic: it writes the current timestamp into the file. A task can produce deterministic output yet lack an input declaration, causing the cache to return stale results when implicit data changes.

**Do not fix bugs merely by enabling `--build-cache`**. The build cache is trustworthy only when the input/output contract and task behavior are sound.

## 3. Why do paths affect caching?

Suppose one machine has a source file at:

~~~text
/home/alice/work/demo/docs/source.txt
~~~

and a CI runner has a file with identical content at:

~~~text
/agent/work/42/demo/docs/source.txt
~~~

If the task only reads the **contents** of the file to generate a Markdown file, `/home/alice/work` and `/agent/work/42` carry no business meaning. Yet if the fingerprint includes absolute paths, those two runs can generate **different cache keys**, despite identical source bytes.

Conversely, a task generating a file listing with relative paths, such as `chapter/intro.md` and `guide/intro.md`, must distinguish those two files: considering only filename `intro.md` or contents while ignoring paths could generate an incorrect report or wrong ordering.

**Rule:** Choose path sensitivity based on whichever path portions **actually change the task's output**, not on a wish for "as many cache hits as possible".

### 3.1. `PathSensitivity`

| Value | What Gradle uses when fingerprinting paths? | When suitable |
| --- | --- | --- |
| `ABSOLUTE` | Absolute path | Output truly depends on absolute location; usually prevents reuse across checkouts |
| `RELATIVE` | Path relative to the root of the declared input file set | Output depends on directory structure/relative nesting, not checkout root location |
| `NAME_ONLY` | Only the filename/directory name at the end of the path; ignores parent directories | Output only cares about filename, not location or folder hierarchy |
| `NONE` | Ignores filenames/paths when fingerprinting | Output depends solely on **contents**, using neither basename nor relative path |

Gradle still tracks **file contents** under all options above; `NONE` **does not** mean "ignore content changes". Path sensitivity governs which part of the path enters the input fingerprint.

### 3.2. Choose based on output, not habit

**Example A — rendering content of one file without printing source name:** Reads `docs/source.txt` and outputs `notes.md` based solely on text. The name `source.txt` never appears in output. `@PathSensitive(PathSensitivity.NONE)` can be chosen.

**Example B — table of contents preserving folder structure:** With `docs/guide/start.md` and `docs/api/start.md`, output emits links `guide/start` and `api/start`. Choose `RELATIVE`. Do not choose `NAME_ONLY`, because both share `start.md`.

**Example C — processor switching behavior by basename:** If logic distinguishes `config.xml` from `settings.xml` while ignoring parent folders, `NAME_ONLY` can fit. Ensure there are no duplicate filenames that need distinguishing.

**Example D — task prints absolute paths into report:** `ABSOLUTE` accurately reflects path dependency. However, the task will struggle to reuse caches across checkouts. A better solution is usually **changing output format to relative paths** and using `RELATIVE`, rather than falsely declaring `NONE` to force cache hits.

### 3.3. Two dangerous mistakes

1. **Declaring `NONE` when output contains source filenames**. Renaming `report-a.txt` to `report-b.txt` with identical contents can make fingerprinting consider both inputs equivalent while output ought to change. That is a **false cache hit**.
2. **Declaring `NAME_ONLY` for directory trees whose relative paths matter**. Two files `a/readme.md` and `b/readme.md` sharing a basename may fail to reflect required differences; logic emitting folder-based links/manifests breaks. Choose `RELATIVE` to reflect actual data.

Do not "patch" around this by prepending `clean` to every build: broken snapshot logic remains broken, merely masked by forcing task reruns.

## 4. Configuring Path Sensitivity in custom tasks

### 4.1. Annotations in typed tasks

For a Java/Groovy custom task with one input file:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getSourceFile()
~~~

For a file collection:

~~~groovy
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getSourceFiles()
~~~

These two snippets are **not standalone runnable classes**: they require Gradle type/annotation imports, a class extending `DefaultTask`, a `@TaskAction`, and task registration. A full runnable lab is in section 7.

### 4.2. Runtime input declaration instead of annotations

When writing a task with `tasks.register` and needing to declare an input file directly:

~~~groovy
import org.gradle.api.tasks.PathSensitivity

tasks.register('inspectSource') {
    def selectedFile = layout.projectDirectory.file('docs/source.txt')

    inputs.file(selectedFile)
        .withPropertyName('sourceFile')
        .withPathSensitivity(PathSensitivity.RELATIVE)

    doLast {
        println 'source exists=' + selectedFile.get().asFile.isFile()
    }
}
~~~

This is a **build.gradle snippet** (not the whole lab). It assumes `docs/source.txt` exists. `withPropertyName` gives a readable input property name; `withPathSensitivity` specifies how paths are fingerprinted. The task only prints existence status; to cache artifacts, you must produce and declare outputs.

Annotations on typed tasks are preferable when logic is shared across projects, because inputs/outputs form the task's **typed contract**.

### 4.3. `RELATIVE` in file collections requiring structure

Suppose a build contains documentation:

~~~text
docs/
├── guide/intro.md
├── guide/install.md
└── api/intro.md
~~~

To generate a sitemap:

~~~text
api/intro.md
guide/install.md
guide/intro.md
~~~

You must preserve relative paths and sort deterministically. The filename `intro.md` alone cannot distinguish the two files. Nor should you put `C:\agent\work\demo\docs\guide\intro.md` into the output, because another machine would generate different bytes despite identical contents and structure.

## 5. Content normalization: line endings, encoding, and implicit data

**Path normalization** is only half the story. Two files looking identical in an editor can have different bytes:

- Linux/macOS usually use LF (`\n`), whereas Windows may use CRLF (`\r\n`).
- Files can use UTF-8, UTF-8 with BOM, or other encodings.
- Some tools embed creation timestamps, absolute paths, timezones, usernames, or random orderings into artifacts.
- When generating lists from file sets, filesystem traversal order can differ across OSes/machines.

If a task only cares about line-based text, CRLF and LF can be treated as equivalent. However, if a task **packages raw source bytes** into an artifact, CRLF and LF are **not** equivalent.

### 5.1. What does `@NormalizeLineEndings` do?

Gradle provides `@NormalizeLineEndings` on input file properties to **ignore line ending differences when fingerprinting file contents**, where applicable.

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.NONE)
@NormalizeLineEndings
abstract RegularFileProperty getSourceText()
~~~

A very common misconception: this annotation **does not modify files on disk, does not convert input bytes read by the task into LF, and does not automatically rewrite output bytes**. It only changes how Gradle **identifies equivalent inputs** for up-to-date checks and the build cache.

Consequently, if a task uses `@NormalizeLineEndings` yet copies raw source bytes straight to output, one CRLF input and one LF input produce different outputs while sharing the same fingerprint. That declaration is **incorrect**. The task must actually **normalize its output**, or drop the annotation if line ending bytes are part of the result.

### 5.2. Normalizing line endings consistently in code

When text is allowed to be normalized, e.g., processing Markdown source:

~~~groovy
String rawText = Files.readString(sourceFile.get().asFile.toPath(),
                                  StandardCharsets.UTF_8)
String normalizedText = rawText
    .replace("\r\n", "\n")
    .replace("\r", "\n")
~~~

- Read files using explicit UTF-8, never relying on the machine's default encoding.
- Convert CRLF and standalone CR to LF in the **data the task actually consumes**.
- When writing outputs, explicitly choose UTF-8 and LF; do not let the platform insert different separators.
- Only do this when business semantics permit ignoring line ending differences. For byte-for-byte tests or binary files, never treat line endings as interchangeable.

**Regarding Unicode normalization (NFC/NFD):** This is a different concept from line endings. Gradle does not by default treat Unicode strings with different composition forms as identical bytes. If your problem requires Unicode normalization, processing logic, output format, and input declarations must agree; **do not assume `@NormalizeLineEndings` handles NFC/NFD**.

### 5.3. Do not over-normalize

Stripping trailing whitespace, reordering lines, deleting comments, or lowercasing text can alter the **semantics** of code/configuration. If you truly intend to treat two inputs as equivalent after such transformations, design both the transformation logic and Gradle's input visibility under the same contract. Never alter output paths/formatting while leaving undeclared inputs ignored. For Java source processing tasks, whitespace/comment changes may leave bytecode unchanged, yet that does not mean every custom task producing docs, reports, or archives may ignore them.

## 6. Build cache, up-to-date, and relocatability

### 6.1. Two layers of result reuse

**Up-to-date check:** Within the same task history/workspace, Gradle inspects declared inputs/outputs and can skip the action when results remain valid. `UP-TO-DATE` log lines are normal behavior.

**Build cache:** Gradle can store outputs of eligible tasks keyed by fingerprints and task implementation, then **restore** them in another run. `FROM-CACHE` indicates outputs were fetched from cache rather than running the action.

Not every task with `@OutputFile` is automatically cacheable. The task type must be marked cacheable (e.g., `@CacheableTask` or properly enabled caching); in addition, inputs/outputs must be valid, nothing disables caching for the task, and the build cache must be enabled.

~~~properties
# gradle.properties
org.gradle.caching=true
~~~

Or run with `--build-cache`:

~~~bash
./gradlew renderNotes --build-cache
~~~

**Important:** Enabling the build cache **does not** guarantee `FROM-CACHE`. The task may already be up-to-date, non-cacheable, have changed inputs, lack a cache entry, or fail cache eligibility. When testing in a workspace, read task status logs instead of looking only at `BUILD SUCCESSFUL`.

### 6.2. Why do cache keys change?

Factors that can participate in determining results/cache keys:

- `@Input` values.
- Contents of input files/directories, along with path sensitivity and normalization.
- Task/action implementation and factors Gradle tracks to determine behavior.
- Identity/contents of relevant classpaths if the task invokes external tools.
- Other input properties affecting outputs.

Changing only checkout paths **can** leave the key unchanged if the task is designed to be relocatable with proper normalization; however, that will not help if the task still reads `System.getenv`, `Instant.now()`, `File.absolutePath`, or undeclared files.

A shared remote cache also carries **trust** concerns: only share caches with trusted sources/CI; cache entries must be produced by trusted builds with compatible versions/task implementations.

### 6.3. Relocatability vs reproducible output

Suppose a generated report contains:

~~~text
Source: /home/developer/work/demo/docs/source.txt
~~~

On CI, this line becomes:

~~~text
Source: /agent/workspace/demo/docs/source.txt
~~~

Even with identical input file contents, outputs differ. If you declare `@PathSensitive(NONE)`, Gradle considers inputs equivalent while outputs are not equivalent: **broken cache contract**.

Fixes:
- If source identification is required, write `docs/source.txt` (consistent relative path), while using `RELATIVE` or declaring the needed relative path as an input.
- If the report only needs content, omit the source path from output; `NONE` is then justified.
- Avoid putting absolute paths, user/host names, random IDs, or timestamps into outputs unless required as business data.
- If outputs must contain varying values, declare them as inputs; accept reduced reuse rather than pretending outputs are deterministic.

## 7. Complete lab: custom task normalizing text and supporting caching

This lab builds a **cacheable typed task**: reads `docs/source.txt` as UTF-8, normalizes line endings to LF, adds a heading, and writes `build/generated/notes.md`. The task **uses neither the name nor path of the source file** to construct output bytes, so `PathSensitivity.NONE` is appropriate for the single source file.

### 7.1. Structure

~~~text
normalized-task-lab/
├── settings.gradle
├── gradle.properties
├── build.gradle
├── docs/
│   └── source.txt
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

If lacking a Wrapper, have an installed Gradle run `gradle wrapper` once, then commit the Wrapper files. The example uses Java APIs inside the custom task, so Gradle's runtime environment needs a compatible JDK; Java 17+ fits modern Gradle versions supporting that JDK.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'normalized-task-lab'
~~~

**`gradle.properties`:**

~~~properties
org.gradle.caching=true
notesHeading=Ghi chú dự án
~~~

**`docs/source.txt`:**

~~~text
Dòng thứ nhất.
Dòng thứ hai.
~~~

Save contents in a text editor using UTF-8 encoding; test with LF or CRLF. The file should end with one trailing newline.

### 7.2. Complete `build.gradle`

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.NormalizeLineEndings
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

@CacheableTask
abstract class RenderNotes extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    @NormalizeLineEndings
    abstract RegularFileProperty getSourceFile()

    @Input
    abstract Property<String> getHeading()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void render() {
        String original = Files.readString(
            sourceFile.get().asFile.toPath(),
            StandardCharsets.UTF_8
        )

        String normalized = original
            .replace("\r\n", "\n")
            .replace("\r", "\n")

        if (!normalized.endsWith("\n")) {
            normalized += "\n"
        }

        String result = '# ' + heading.get() + '\n\n' + normalized

        File target = outputFile.get().asFile
        Files.createDirectories(target.toPath().getParent())
        Files.writeString(
            target.toPath(),
            result,
            StandardCharsets.UTF_8
        )

        println 'generated=' + target.name
    }
}

def renderNotes = tasks.register('renderNotes', RenderNotes) {
    group = 'documentation'
    description = 'Generate stable Markdown from text data'

    sourceFile.set(layout.projectDirectory.file('docs/source.txt'))
    heading.set(
        providers.gradleProperty('notesHeading').orElse('Ghi chú')
    )
    outputFile.set(layout.buildDirectory.file('generated/notes.md'))
}

tasks.named('assemble') {
    dependsOn renderNotes
}
~~~

**Technical checkpoints:**

1. `@CacheableTask` marks the task type as cacheable when its input/output contract is sound. It is not a guarantee every environment always hits cache.
2. `sourceFile` is `@InputFile`, has `@PathSensitive(NONE)` because the input name/path **is not** used to build output bytes, and has `@NormalizeLineEndings` because the task itself **already converts** line endings to LF.
3. `heading` is `@Input`: changing `notesHeading` changes output, so the cache key must change.
4. `outputFile` is `@OutputFile`, letting Gradle validate and store/restore the file from cache. Output path is supplied via `layout.buildDirectory`, not hardcoded to a user home directory.
5. `Files.readString`/`writeString` with `StandardCharsets.UTF_8` avoids depending on platform default charsets.
6. Code uses no timestamps, random IDs, machine names, absolute source paths, or hidden environment variables.
7. `tasks.register`/`TaskProvider` keeps configuration lazy, while `@TaskAction` executes only when Gradle runs the task.
8. `assemble` is a lifecycle task aggregating artifacts; it is wired to `renderNotes`. Do not attach file-writing actions directly to `assemble`.

### 7.3. Running and verifying output

~~~bash
./gradlew clean renderNotes --info
./gradlew renderNotes --info
./gradlew clean renderNotes --build-cache --info
~~~

Stdout line from the action when the task actually runs the first time:

~~~text
generated=notes.md
~~~

Expected contents of **`build/generated/notes.md`** (not Gradle console log):

~~~markdown
# Ghi chú dự án

Dòng thứ nhất.
Dòng thứ hai.
~~~

Task outcomes depend on cache state:
- First run in a clean environment without a cache entry: `renderNotes` executes the action and creates the output.
- Second run without input/output changes: Gradle can mark `UP-TO-DATE`; `generated=...` is not printed again.
- After `clean`, output is deleted. With cache enabled and a valid cache entry, Gradle can report `FROM-CACHE` and restore the file without running the action. Otherwise the task reruns; that is also valid behavior.
- `./gradlew assemble` also invokes `renderNotes` because `dependsOn` was declared. The Base plugin does not automatically create Markdown generation tasks unless you wire them.

To inspect an overview:
~~~bash
./gradlew tasks --all
./gradlew assemble --dry-run
./gradlew renderNotes --info
~~~

`--dry-run` only inspects the graph; it **does not** prove bytes are normalized or caching works, because actions do not execute.

### 7.4. Line ending change experiment

1. Save `docs/source.txt` with LF; run `./gradlew renderNotes --info` and save `notes.md`.
2. Change **only** line endings of the source to CRLF; keep character contents identical.
3. Rerun the exact same command, observe state, and compare `notes.md` bytes.

Because `@NormalizeLineEndings` and output-producing logic both treat LF/CRLF as equivalent, the task can stay up-to-date or hit cache after the line ending change (depending on state). Whenever the task does rerun, output remains LF by design. Do not misunderstand Gradle as editing `docs/source.txt`: the source **retains** whatever line endings the editor saved.

### 7.5. Filename or checkout relocation experiment

With the typed task above, you can change `sourceFile.set(...)` to reference another file with **identical contents** (without using the new filename in output). `NONE` lets Gradle ignore filename/path differences in fingerprints. However, if the other file has different contents, the input fingerprint still changes.

To test *true relocation*, create a second clean checkout at a different path; use the same task code, inputs, Gradle User Home/cache, and output-influencing conditions. With a shared cache holding the entry and proper input configuration, the task **has the opportunity** to reuse outputs. Simply copying a folder along with its old `.gradle` and `build` directories is not a good test of cross-checkout reuse because local task history/up-to-date state mixes in.

### 7.6. Meaningful input change experiment

~~~bash
./gradlew renderNotes -PnotesHeading=Phát hành --info
~~~

The heading value becomes `Phát hành`. Since `heading` is `@Input`, the cache key must differ from the `Ghi chú dự án` heading. The generated Markdown will start with:

~~~markdown
# Phát hành
~~~

If you change `docs/source.txt` content from `Dòng thứ hai.` to `Dòng khác.`, the task must also run or fetch **a cache entry corresponding to the new content**, never reusing old output.

## 8. Extended lab: multiple files and relative paths

The main lab has **a single input file**, so `NONE` fits. However, when generating a table of contents reflecting file hierarchy, `RELATIVE` is needed.

Suppose:
~~~text
docs/
├── api/intro.md
├── guide/intro.md
└── guide/setup.md
~~~

Desired output:

~~~text
api/intro.md
guide/intro.md
guide/setup.md
~~~

If a task relies only on contents while dropping paths, two files named `intro.md` collide ambiguously. With a custom task type, declare the input:

~~~groovy
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getSourceFiles()
~~~

In the task configuration script, supply data via:

~~~groovy
sourceFiles.from(fileTree('docs') {
    include '**/*.md'
})
~~~

**This is an illustrative configuration snippet, not a complete class**. The task must still use proper relative paths to build the manifest and ensure deterministic ordering:

- Convert paths to be relative to the logical root `docs/`.
- Normalize OS path separators to `/` in the output.
- **Sort** by relative path before writing.
- Use UTF-8 and LF.
- Never put absolute paths or arbitrary `FileTree` traversal orders into the report.

Example transformation in task Java/Groovy code (assuming valid `File` variables `rootDir` and `candidate` exist):

~~~groovy
String relativePath = rootDir.toPath()
    .relativize(candidate.toPath())
    .toString()
    .replace('\\', '/')
~~~

This is merely an **illustrative expression**; do not reference `rootDir`/`candidate` without declaring them. Ensure paths share the same filesystem root and files truly live under the docs tree. If outputs depend on filenames or ordering, reflect those factors in the input fingerprint; never attach `NONE` just to boost cache hits.

## 9. Classpath normalization: same libraries, different layout

For custom tasks running tools/compilers, file inputs may be a runtime or compile classpath. Gradle provides smarter fingerprinting than treating every JAR as an arbitrary file.

| Annotation | Idea | When to use |
| --- | --- | --- |
| `@Classpath` | Classpath normalization, examining ordering/classpath-relevant contents rather than absolute paths of each JAR | Task runs a tool, analyzer, or loads classes based on a runtime classpath |
| `@CompileClasspath` | Compile-classpath normalization, ignoring certain implementation details not affecting ABI/compilation | Task output depends only on compile-relevant dependency info |

Snippet inside a **custom task type** (not a standalone `build.gradle`):

~~~groovy
@Classpath
abstract ConfigurableFileCollection getToolClasspath()

@CompileClasspath
abstract ConfigurableFileCollection getJavaCompileClasspath()
~~~

**Do not confuse:** `@CompileClasspath` does not mean "ignore all JAR changes". It only fits when the task genuinely does not need implementation internals omitted by normalization. If a task inspects bytecode/private methods or scans entire JAR contents, use `@Classpath` or an appropriate file input/normalization instead of `@CompileClasspath`.

Classpath normalization differs from source tree path sensitivity. A Markdown-processing tool does not need `@Classpath` just because a project has Java dependencies.

## 10. Reproducible outputs: normalizing more than input paths

Even with sound input fingerprints, outputs can still contain unstable data.

### 10.1. Common sources of non-determinism

| Source | Consequence | Resolution |
| --- | --- | --- |
| `new Date()`, `Instant.now()`, build timestamps | Two runs with identical inputs yield different output bytes | Omit from output or declare timestamp as `@Input` if business-required |
| Unseeded Random/UUID | Varying outputs hard to debug/cache | Avoid random values in artifacts; if needed, declare an explicit seed |
| `File.absolutePath` | Cross-checkout caching unsafe or non-reusable | Convert to consistent relative path when semantics allow |
| `File.separator` or `System.lineSeparator()` written to file | Output differs across OSes | Use `/` for logical paths, `\n` for text when format permits |
| Platform default encoding | Bytes differ on machines with different charsets | Specify `UTF-8` explicitly when reading/writing |
| Unsorted filesystem/Set/Map iteration order | Lists/manifests shift ordering | Sort by key/relative path before writing |
| Default timezone/locale | Dates, numbers, case folding vary by environment | Specify `Locale`/`ZoneId` explicitly, declare inputs if values alter outputs |
| Reading undeclared env/system properties | False cache hits when CI changes configuration | Pass through Providers and corresponding `@Input` |
| Undeclared external tool/JDK differences | Same input file produces different tool output | Declare tool version/toolchain/classpath and flags |
| File permissions, packaging metadata | Archives differ byte-for-byte across machines or runs | Enable reproducible archive settings, normalize metadata |

Not every difference must be eliminated: for example, a timestamped digital signature may serve security goals. When outputs are **intentionally non-deterministic**, design against false caching (possibly leaving the task non-cacheable).

### 10.2. ZIP/JAR/TAR: file order and timestamps

For Gradle archive tasks, you can configure properties for reproducible archives:

~~~groovy
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

This is an **additional snippet for `build.gradle`** when archive tasks exist. It controls file timestamps and archive entry ordering. Still, many other factors remain, such as packaged file contents, toolchains, manifests, and dynamically generated data; these two flags alone do not guarantee byte-identical artifacts.

### 10.3. Relationship between normalization and correctness

Quick rule table:

| Input change | Should task output validly change? | Should fingerprint reflect it? |
| --- | --- | --- |
| Change absolute checkout root, logic only reads file content | No | Drop root/path (e.g., `NONE`) |
| Change relative path while task builds sitemap from paths | Yes | Use `RELATIVE` |
| Change basename used as section name | Yes | At least `NAME_ONLY` |
| Change LF to CRLF, task outputs LF | No | `@NormalizeLineEndings` appropriate |
| Change LF to CRLF, task copies raw bytes | Yes | Do not ignore line ending changes |
| Change heading text | Yes | Declare `@Input` for heading |
| Change compiler/tool version altering output | Possibly | Declare appropriate toolchain/version/classpath |
| Change `build/` output location, output bytes independent of path | No | Supply `@OutputFile` via Gradle property; do not embed absolute output path |

You can use this table as a checklist before adding `@CacheableTask`.

## 11. Configuration cache is not the build cache

These two features are often discussed together yet address two different costs:

- **Build cache:** stores/restores **task execution results**, depending on inputs/outputs and implementation.
- **Configuration cache:** stores the **task graph configuration model** so subsequent runs avoid reconfiguring unchanged projects.

A task can work well with the build cache yet fail configuration cache compatibility if its action retains/accesses unsupported state from `Project`, `Settings`, or build scripts.

Principles that help both:

1. Use task types with explicit properties, such as `Property<String>`, `RegularFileProperty`, `ConfigurableFileCollection`.
2. Use `providers.gradleProperty(...)`, `providers.environmentVariable(...)`, `layout.*` to supply values during configuration.
3. Do not hold references to `Project`/scripts/unsupported services inside `@TaskAction`.
4. Do not read files, network, user home, or timestamps implicitly in actions without declaring proper dependencies.
5. Use `tasks.register`, `tasks.named`, `configureEach` to avoid configuring unnecessary tasks.
6. Test with `--configuration-cache` and check actual reports; **a build-cache hit is not proof of configuration cache compatibility**.

Verification example:

~~~bash
./gradlew renderNotes --configuration-cache
./gradlew renderNotes --configuration-cache
~~~

On the second run, if no configuration inputs invalidated the cache and all tasks/logic are compatible, Gradle can reuse the configuration cache. Task execution can simultaneously be `UP-TO-DATE` or `FROM-CACHE` depending on state.

## 12. Reusable tasks across projects: contract before implementation

To make a custom task usable across multiple modules/repositories, design the task API first:

| Property | Recommended design |
| --- | --- |
| Input text/template | `@InputFile` + semantically accurate normalization; accept file via `RegularFileProperty` |
| Multiple source files | `@InputFiles` + `PathSensitivity.RELATIVE` if output needs structure |
| Flags, format, heading, tool version | `@Input` with `Property<T>` |
| Tool classpath | `@Classpath` or `@CompileClasspath` matching how the tool uses libraries |
| Output | `@OutputFile`/`@OutputDirectory`, supplied from `layout.buildDirectory` |
| Undescribable side effects | Avoid in cacheable tasks; if impossible, do not enable caching as if safe |
| Repo-/OS-specific paths | Try converting to relative logical paths |
| Credentials, tokens | Handle via secure mechanisms; never embed into outputs or logs |

Once logic stabilizes, you can move custom task types from inline `build.gradle` into **reusable build logic** (such as convention plugins or included builds). Each project simply registers/configures the task and supplies inputs via Providers. Reusing code across projects does not automatically guarantee output cache reuse: task implementation and inputs must still satisfy the same contract.

**Do not confuse directory structure with cache correctness:** A plugin applied to ten modules can create ten identically named tasks with different inputs and outputs. Gradle will not share module A's result with module B unless the cache key truly represents the exact same outcome and cache policy permits reuse.

## 13. Diagnosing when tasks fail to reuse results

### 13.1. Inspection commands

~~~bash
./gradlew renderNotes --info
./gradlew clean renderNotes --build-cache --info
./gradlew renderNotes --rerun-tasks --info
./gradlew renderNotes --no-build-cache --info
./gradlew renderNotes --configuration-cache --info
~~~

- `--info` reveals why tasks ran/failed up-to-date checks and cache behavior.
- `clean` deletes current outputs, **does not clear Gradle's build cache**.
- `--build-cache` enables cache usage for the invocation.
- `--rerun-tasks` forces tasks to run even when up-to-date; use to inspect execution behavior, **not** as a cache-hit test.
- `--no-build-cache` disables build cache for the invocation, useful for comparing freshly executed task outputs.
- `--configuration-cache` specifically tests storing/restoring configuration state.

### 13.2. Reading task states

| Task state | Interpretation |
| --- | --- |
| `UP-TO-DATE` | Existing outputs and input/output snapshots allow skipping the action in this run |
| `FROM-CACHE` | Output restored from a matching cache entry |
| `NO-SOURCE` | File-processing task had no matching sources; check input file collection |
| `SKIPPED` | Task skipped due to condition/mode; e.g., `--dry-run` |
| `FAILED` | Task execution errored; inspect task path and root cause |
| `BUILD SUCCESSFUL` | Requested graph completed; does not assert whether this task reran or hit cache |

### 13.3. Scenarios and root causes

**Scenario A: identical sources on CI yet rebuilds every time.**

Check:
- Is the task type cacheable and build cache enabled?
- Is `@PathSensitive` using `ABSOLUTE`, or does output embed paths?
- Different checkout roots, yet task reads `projectDir.absolutePath`?
- Different JDK/tool versions, or an input containing timestamps/UUIDs?
- Is a shared cache actually read, or does each CI job start with an empty cache?

**Scenario B: task reports `FROM-CACHE` yet output has the wrong filename.**

Likely cause: task used `PathSensitivity.NONE` or `NAME_ONLY` even though basename/relative path affects output; real input aspects were omitted. This is a **cache correctness** bug, not Gradle "reading the wrong cache".

**Scenario C: only LF/CRLF changed yet cache missed.**

Check whether `@NormalizeLineEndings` was placed on the right input property; did any other inputs change; did another tool write different metadata/encoding into the file? **Do not** add the annotation blindly if output consists of raw bytes.

**Scenario D: task reports `UP-TO-DATE` after editing an external tool script.**

Check whether the tool file/version is declared as an input or classpath. If a script is read/executed without appearing in the fingerprint, cache and up-to-date checks can be wrong.

**Scenario E: archive differs byte-for-byte between two runs.**

Check file ordering, timestamps, manifests, encodings, file permissions, absolute paths, tool versions, and implicit inputs. Enabling reproducible archive flags is only part of the fix; compare hashes and inspect individual entries to find changing data.

**Scenario F: task runs once yet still reports success after changing env.**

Check whether the task reads env directly without declaring it as an input. Bad example:

~~~groovy
tasks.register('wrongEnvTask') {
    doLast {
        println System.getenv('REPORT_MODE')
    }
}
~~~

This is a console-printing task without a cached artifact, yet it illustrates an implicit input. If output artifacts depend on `REPORT_MODE`, add a task property fed by `providers.environmentVariable('REPORT_MODE')` and mark it `@Input`.

## 14. Practice exercises with answers

### Exercise 1. Choosing PathSensitivity

A custom task reads `docs/a/readme.md`, uses only its content bytes to build `summary.txt`, and does not write the filename. Switch the input file to `docs/b/other.md` with identical contents. What can you choose?

**Answer:** `NONE` can be correct because output does not depend on name/path, provided the task truly never uses paths as data and has no implicit inputs.

### Exercise 2. The NAME_ONLY trap

A task scans `docs/api/intro.md` and `docs/guide/intro.md` to generate a sitemap containing relative paths. Can you choose `NAME_ONLY`?

**Answer:** No. Two files share a basename while their directories matter. Choose `RELATIVE` and emit/sort output by stable relative path.

### Exercise 3. Annotation does not rewrite outputs

A task has `@NormalizeLineEndings`, yet its action copies raw source bytes to output. With CRLF vs LF, where can caching go wrong?

**Answer:** Gradle treats inputs as equivalent while output bytes differ. Remove the normalization annotation or update the task so output is also normalized under the same semantics.

### Exercise 4. Reproducible and cacheable

A task generates a file with `@InputFile` and `@OutputFile` yet writes `Instant.now()` into content on every run. Why should it not be marked cacheable?

**Answer:** Undeclared time causes identical fingerprints to correspond to different outputs; results are non-deterministic. Remove the timestamp or turn time into an intentional input when appropriate.

### Exercise 5. Reading task statuses

You run `./gradlew renderNotes`, and on the second run get `UP-TO-DATE`. After `./gradlew clean renderNotes --build-cache`, you get `FROM-CACHE`. What do those two statuses prove?

**Answer:** On the second run, existing workspace output was accepted by Gradle; after clean, output was restored from a cache entry. No action execution was needed in either case.

### Exercise 6. Path-independent task output

A task writes output to `build/generated/notes.md`, yet file bytes contain `/home/user/project/docs/source.txt`. Is the task relocatable if marked `NONE`?

**Answer:** Contract violation: output still depends on the absolute input path. Remove the path or use relative paths with corresponding input declarations; `NONE` does not "erase" real dependencies.

### Exercise 7. Tool version

A custom task invokes an external compiler without declaring its version/tool path. Why is cache reuse risky?

**Answer:** Changing the compiler can alter output bytes even when declared inputs match. Include tool implementation/classpath/version and relevant config in task inputs using proper APIs, or disable caching when conditions cannot be guaranteed.

### Exercise 8. Proof by experiment

Using the project from section 7:
1. Run `renderNotes` for the first time and inspect output.
2. Run a second time, observing `UP-TO-DATE` if conditions stay unchanged.
3. Run `clean renderNotes --build-cache`, verifying `FROM-CACHE` when a matching entry is cached.
4. Change only line endings of `docs/source.txt` and verify LF output.
5. Change `-PnotesHeading=Khác`, observing output changes and Gradle detecting a different input.
6. Move sources to another clean checkout, configure shared cache, and observe restoration capability.

**Completion criteria:** You can explain "which path matters", understand `@NormalizeLineEndings` only alters fingerprints rather than files, design tasks producing deterministic outputs, verify up-to-date/caching, and distinguish code reuse from task output reuse.

## Official Gradle Documentation

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): input/output declarations and up-to-date checks.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): principles of reusing task outputs.
- [Gradle — Task Output Caching](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache keys, correctness, relocatability, and output caching.
- [Gradle — Runtime API: PathSensitivity](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitivity.html): options ABSOLUTE, RELATIVE, NAME_ONLY, NONE.
- [Gradle — Annotation: PathSensitive](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitive.html): path fingerprinting on file inputs.
- [Gradle — Annotation: NormalizeLineEndings](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/NormalizeLineEndings.html): normalizing line endings in fingerprints.
- [Gradle — Authoring Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): task types, properties, actions.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): differences from task output build cache.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): normalized file inputs and reproducible archives.