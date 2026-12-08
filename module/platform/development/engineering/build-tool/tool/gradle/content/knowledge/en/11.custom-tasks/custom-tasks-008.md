# Handling File Changes with `InputChanges` for Incremental Tasks in Gradle

## 1. Problem and objectives

Suppose a custom task must convert thousands of `.txt` files to uppercase, generate Java code from schemas, or process individual assets. On the first run, Gradle needs to process all inputs. When a user edits just **one** file, if the task always iterates and reprocesses every file, builds become slow even though very little actual work changed.

Gradle supports two distinct optimization layers:

1. **Up-to-date check (basic incremental build):** Gradle compares declared input/output states; if no valid changes exist, it **skips the entire task action**, potentially showing `UP-TO-DATE`.
2. **Incremental task action:** when the task **must run**, the action receives `org.gradle.work.InputChanges` to inspect **which specific files** have `ADDED`, `MODIFIED`, or `REMOVED` events, processing only what is needed.

This lesson focuses on the second layer. You will:

- Declare file/directory inputs and outputs using **typed Gradle properties** and annotations.
- Write a `@TaskAction` accepting the `InputChanges` parameter supplied by Gradle.
- Distinguish `inputChanges.incremental == true` vs `false` and handle both cleanly.
- Handle added, modified, and removed files accurately; preserve directory hierarchy via `normalizedPath`.
- Understand the impact of non-file inputs, modified/deleted outputs, `--rerun-tasks`, Gradle version changes, and missing history.
- Verify behavior with commands in Bash and PowerShell, distinguishing incremental execution, `UP-TO-DATE`, build cache, and configuration cache.
- Avoid bugs that make a task produce wrong results despite logging "BUILD SUCCESSFUL".

**Core idea:** an incremental task does not mean "just call `getFileChanges` and you are done". First declare **all inputs and outputs that affect results**; only then optimize change processing.

## 2. How Gradle's model operates

```text
Registered task
      |
      v
Gradle snapshots/tracks @Input, @InputFiles/@InputDirectory,
@OutputFile/@OutputDirectory, and history from prior execution
      |
      +-- Inputs/outputs unchanged, conditions valid?
      |         |
      |         +-- Yes --> Task UP-TO-DATE --> SKIP @TaskAction
      |         |
      |         +-- No --> must run task action
      |                         |
      |                         v
      |                Sufficient history and only incremental file inputs changed?
      |                         |
      |                +--------+--------+
      |                |                 |
      |               Yes                No
      |                |                 |
      |                v                 v
      |           isIncremental=true  isIncremental=false
      |           Report changed      All existing files
      |           files only:         reported as ADDED
      |           ADDED/MODIFIED/
      |           REMOVED
      |                |                 |
      |                +--------+--------+
      |                         v
      |               Create/update/delete outputs properly
      |                         |
      v                         v
 Gradle stores state needed for next run
```

The diagram above illustrates the logic; in builds with the build cache enabled, Gradle can also **restore outputs from cache without running the action**. Optimization precedence is decided by Gradle, so never assume every output change goes through `@TaskAction`.

**Clear distinction:**

| Mechanism | What is it for? | Calls `@TaskAction`? |
| --- | --- | --- |
| `UP-TO-DATE` | Task has valid inputs/outputs, no rework needed | No |
| Incremental execution | Task must run, yet only a subset of files changed | Yes, `InputChanges.isIncremental() == true` |
| Non-incremental execution | Task must reprocess all reported input files | Yes, `InputChanges.isIncremental() == false` |
| Build cache (`FROM-CACHE`) | Reuses stored task outputs matching fingerprints | Usually no |
| Configuration cache | Reuses **configuration/task graph** results, not outputs | Does not independently decide whether task action runs |

A task running in non-incremental mode is **not** broken; it is the valid fallback branch whenever Gradle lacks sufficient metadata to isolate changed files.

## 3. Essential APIs and annotations

| API / annotation | Role |
| --- | --- |
| `@TaskAction` on method accepting `InputChanges` | Marks an **incremental task action**; Gradle supplies the `InputChanges` instance when running the task |
| `@Incremental` | Marks an input file property eligible to be queried for change lists via `getFileChanges(...)` |
| `@InputDirectory` | `DirectoryProperty` acting as an input directory checked by Gradle |
| `@InputFiles` | `FileCollection`/collection of input files; used when sources are a file set rather than one directory |
| `@SkipWhenEmpty` | On `@InputFiles` or `@InputDirectory`, requests skipping when no sources exist; **already implies incremental** |
| `@PathSensitive(PathSensitivity.RELATIVE)` | Normalizes relative paths so fingerprints and `normalizedPath` avoid depending on absolute paths |
| `@OutputDirectory` | Declares the output directory owned by the task |
| `@Input` | Declares scalar/value inputs, such as prefix or mode options |
| `DirectoryProperty` | Typed provider for input/output directories, maintaining stable identity |
| `InputChanges.isIncremental()` | Indicates whether delta information against the previous run is available |
| `InputChanges.getFileChanges(inputDir)` | Returns `FileChange` entries for an input marked incremental |
| `FileChange.changeType` | `ADDED`, `MODIFIED`, or `REMOVED` |
| `FileChange.file` | The changed file; **may not exist** in the `REMOVED` case |
| `FileChange.normalizedPath` | Path normalized according to `PathSensitivity` |
| `FileChange.fileType` | File type; typically ignore `FileType.DIRECTORY` when processing only files |

For `InputChanges.getFileChanges(...)` to work, **the argument must be the exact input file property** annotated with `@Incremental` or `@SkipWhenEmpty`. Do not pass a newly created `files(...)` collection wrapping a similar path: the property needs a **stable identity** so Gradle matches it with collected metadata.

**Signature constraints:** there should be **only one incremental task action** per task; that method takes **one `InputChanges` parameter**. Never instantiate `InputChanges` yourself, retrieve `InputChanges` during configuration, or pass it arbitrarily into `doLast { ... }`. The API lives in `org.gradle.work`; do not confuse it with `org.gradle.api.tasks.incremental` from very old Gradle examples.

## 4. Standalone example: uppercasing `.txt` files incrementally

The example below uses **Gradle Groovy DSL**, requires no external plugins, and needs no application Java code. Task `uppercaseIncremental` reads files under `inputs/`, writes corresponding outputs under `build/uppercase/`, and handles changes including **file deletions**. Subdirectory structure is preserved for nested files.

### 4.1. Creating the structure

```text
inputchanges-demo/
├── settings.gradle
├── build.gradle
├── inputs/
│   └── first.txt
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

`settings.gradle`:

```groovy
rootProject.name = 'inputchanges-demo'
```

`inputs/first.txt`, saved as UTF-8 with content:

```text
hello gradle
```

A trailing newline may be present; it does not alter the example's meaning. If the repository already has a Gradle Wrapper, use the committed Wrapper. In a brand-new folder, temporarily install Gradle to run `gradle wrapper` once, then use `./gradlew` or `.\gradlew.bat` for subsequent commands. The example suits modern Gradle supporting `InputChanges` (introduced in Gradle 5.4); use a compatible Wrapper and JDK version.

### 4.2. Complete runnable `build.gradle`

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileType
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.Incremental
import org.gradle.work.InputChanges
import java.util.Locale

abstract class UppercaseIncrementalTask extends DefaultTask {

    @Incremental
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSourceDir()

    @OutputDirectory
    abstract DirectoryProperty getDestinationDir()

    @Input
    abstract Property<String> getPrefix()

    @TaskAction
    void transform(InputChanges inputChanges) {
        println(inputChanges.incremental
            ? 'MODE=INCREMENTAL'
            : 'MODE=FULL'
        )

        inputChanges.getFileChanges(sourceDir).each { change ->
            // Directory events are not text files to convert.
            if (change.fileType == FileType.DIRECTORY) {
                return
            }

            // Relative path produces stable output names matching inputDir.
            String relativePath = change.normalizedPath
            File target = destinationDir.file(relativePath).get().asFile

            switch (change.changeType) {
                case ChangeType.REMOVED:
                    // Input was deleted: do not try reading change.file!
                    if (target.exists() && !target.delete()) {
                        throw new GradleException(
                            "Cannot delete output: ${target}"
                        )
                    }
                    println("REMOVED: ${relativePath}")
                    break

                case ChangeType.ADDED:
                case ChangeType.MODIFIED:
                    // Input still exists: create/update exactly one output.
                    if (!target.parentFile.exists() &&
                            !target.parentFile.mkdirs()) {
                        throw new GradleException(
                            "Cannot create output directory: ${target.parent}"
                        )
                    }
                    String transformed = prefix.get() +
                        change.file.getText('UTF-8')
                            .toUpperCase(Locale.ROOT)
                    target.setText(transformed, 'UTF-8')
                    println("${change.changeType}: ${relativePath}")
                    break
            }
        }
    }
}

tasks.register('uppercaseIncremental', UppercaseIncrementalTask) {
    group = 'learning'
    description = 'Uppercase text files based on input changes'

    sourceDir.set(layout.projectDirectory.dir('inputs'))
    destinationDir.set(layout.buildDirectory.dir('uppercase'))
    prefix.set(providers.gradleProperty('prefix').orElse(''))
}
```

**Details you cannot overlook:**

1. `@Incremental` + `@InputDirectory` tells Gradle `sourceDir` is a **file input queried for changes**, not merely a directory walked manually by the task.
2. `@PathSensitive(PathSensitivity.RELATIVE)` uses paths relative to the input root. For instance, `inputs/nested/a.txt` maps to `build/uppercase/nested/a.txt`. Paths under the root are normalized by Gradle, avoiding developer-machine absolute paths leaking into output mappings.
3. `@OutputDirectory` lets Gradle track outputs. Never write files back into `inputs/`, as modifying inputs while processing them creates continuous update loops.
4. `@Input` on `prefix` ensures that when this option changes, Gradle knows conversion results can change **for every file**, rather than only recently edited files.
5. In `REMOVED`, use `normalizedPath` to locate and **delete stale outputs**; do not read `change.file.text` because the source file may no longer exist.
6. In `ADDED` and `MODIFIED`, the task only processes the affected file; use `UTF-8` and `Locale.ROOT` to avoid behavioral differences across machine locales and encodings.
7. `DirectoryProperty` maintains stable property identity; `getFileChanges(sourceDir)` receives the **exact annotated property**.
8. `tasks.register(...)` creates the task lazily without realizing it during build configuration.
9. Output files reside in `layout.buildDirectory`; treat `build/uppercase` as an output area **owned solely by this task**.

**Scope of the example:** only suitable for **UTF-8 text**. A binary file placed in `inputs/` should not be handled with `getText` and `setText`; in real builds use `FileTree` + input filtering or check extensions/types before converting, declaring that logic fully. Also define clear policies for symlinks, file permissions, and OS-illegal filenames if data comes from untrusted users.

## 5. Verification scenarios for `ADDED`, `MODIFIED`, and `REMOVED`

Results below assume only the stated file changes per step, using the same Gradle version/build path without external processes modifying outputs. `-q` suppresses most Gradle logs to highlight task lines.

### 5.1. First run: no history -> full run

```bash
./gradlew -q uppercaseIncremental
```

Lines printed by task:

```text
MODE=FULL
ADDED: first.txt
```

Read file:

```bash
cat build/uppercase/first.txt
```

Content:

```text
HELLO GRADLE
```

**Why `MODE=FULL`?** There is no prior execution history for Gradle to compare against, so `inputChanges.incremental == false`. In that case, `getFileChanges(sourceDir)` reports **every existing file** as `ADDED`, even though you did not "add" them in this invocation.

If the source file had a trailing newline, the output does too. Displayed outputs above show visible text without enforcing special newline representation.

### 5.2. Second run: unchanged -> task is `UP-TO-DATE`

```bash
./gradlew uppercaseIncremental --console=plain
```

Gradle may print a line like:

```text
> Task :uppercaseIncremental UP-TO-DATE
```

**Neither** `MODE=INCREMENTAL` nor `ADDED` appears: Gradle **skips the action**, so no `getFileChanges` list runs this time. `-q` may print nothing when the task is skipped; do not mistake "no output" for "task disappeared".

### 5.3. Editing a single file -> `MODIFIED`

On Linux/macOS with Bash/zsh:

```bash
printf 'changed data\n' > inputs/first.txt
./gradlew -q uppercaseIncremental
cat build/uppercase/first.txt
```

Lines from task (excluding `cat` output):

```text
MODE=INCREMENTAL
MODIFIED: first.txt
```

Output content:

```text
CHANGED DATA
```

Gradle reports only the file whose content changed; the task does not walk or reconvert unchanged files.

### 5.4. Adding a new file -> `ADDED`

```bash
printf 'second\n' > inputs/second.txt
./gradlew -q uppercaseIncremental
cat build/uppercase/second.txt
```

Lines from task:

```text
MODE=INCREMENTAL
ADDED: second.txt
```

New file content:

```text
SECOND
```

The task creates only `build/uppercase/second.txt`, leaving the valid `first.txt` output from earlier untouched.

### 5.5. Deleting a source file -> `REMOVED` and deleting matching output

```bash
rm inputs/second.txt
./gradlew -q uppercaseIncremental
test ! -e build/uppercase/second.txt && echo 'Output removed'
```

Lines printed by task:

```text
MODE=INCREMENTAL
REMOVED: second.txt
```

Last line printed by `test/echo`:

```text
Output removed
```

If you only handle `ADDED`/`MODIFIED` while ignoring `REMOVED`, the old `second.txt` remains inside outputs and risks getting packaged into artifacts by mistake. **This is a very common logic bug in custom incremental tasks**.

### 5.6. Changing a non-file input -> Gradle must reprocess everything

`prefix` is declared with `@Input` and affects every output. Run:

```bash
./gradlew -q uppercaseIncremental -Pprefix=CI-
cat build/uppercase/first.txt
```

Expected task stdout:

```text
MODE=FULL
ADDED: first.txt
```

File content:

```text
CI-CHANGED DATA
```

Even though `inputs/first.txt` did not change since the prior run, **the `prefix` value changed**, so Gradle cannot guarantee only a subset of files is affected. It reports all existing source files as `ADDED` in a **non-incremental execution**. Returning to the default by omitting `-Pprefix` will trigger another full pass because the scalar input changed back.

This is why declaring **non-file inputs** affecting outputs is mandatory, rather than reading `System.getenv` or `project.findProperty` directly inside the task action behind Gradle's back.

### 5.7. Deleting/modifying outputs or forcing a rerun -> non-incremental

```bash
./gradlew -q uppercaseIncremental --rerun-tasks
```

This run typically prints:

```text
MODE=FULL
ADDED: first.txt
```

Similarly, when task-managed output files are altered/deleted outside Gradle, the next run may have to **rebuild everything** because Gradle cannot map arbitrary output edits back to individual input files.

Per Gradle's incremental task contract, when falling back to non-incremental execution, Gradle handles cleaning up **stale task outputs** before the action regenerates results. The action in the example simply iterates all inputs reported as `ADDED`; **do not manually wipe all outputs on every incremental run**, as doing so destroys valid outputs belonging to unchanged inputs.

## 6. Practicing on Windows PowerShell

**Gradle task declarations do not change** between Linux, macOS, and Windows. Only shell syntax and path notation when manipulating files differ.

At the demo root directory:

```powershell
.\gradlew.bat -q uppercaseIncremental
Get-Content build\uppercase\first.txt
```

To edit a source file and rerun, you can write UTF-8 (without BOM) using .NET:

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'inputs\first.txt'),
    "updated on windows" + [Environment]::NewLine,
    (New-Object System.Text.UTF8Encoding($false))
)
.\gradlew.bat -q uppercaseIncremental
Get-Content build\uppercase\first.txt
```

Task log output when valid history exists:

```text
MODE=INCREMENTAL
MODIFIED: first.txt
```

Corresponding output content:

```text
UPDATED ON WINDOWS
```

Add files via `[IO.File]::WriteAllText(...)`; delete via `Remove-Item inputs\second.txt`. After each change, invoke `.\gradlew.bat -q uppercaseIncremental`. In Command Prompt, use `gradlew.bat` (without `.\` when inside the script directory). Do not paste Bash syntax like `printf`, `rm`, or `BUILD_ID=x command` verbatim into PowerShell.

**Line ending note:** Windows typically uses CRLF while Linux/macOS use LF. Because `getText`, `toUpperCase`, and `setText` **do not alter newlines**, outputs keep the source's newline style. Two files with identical visible text yet differing LF/CRLF bytes will still trigger `MODIFIED`. If your application treats LF and CRLF as equivalent, consider `@NormalizeLineEndings` or a documented output normalization step, rather than silently transforming data beyond requirements.

## 7. Why is `@Incremental` or `@SkipWhenEmpty` required?

Having `@InputDirectory` or `@InputFiles`, `@OutputDirectory`, and `@TaskAction` **is not enough** to query `getFileChanges(...)` per file in an incremental action. The property needs an annotation:

```groovy
@Incremental
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSourceDir()
```

`@Incremental` informs Gradle that this file input can be analyzed for deltas for the task action to consume. Without it, `getFileChanges(sourceDir)` may be invalid for that property. If you want to skip when no sources exist:

```groovy
@SkipWhenEmpty
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSourceDir()
```

`@SkipWhenEmpty` **implies `@Incremental`** per the API; you do not need both just to request change tracking. When all input file properties carrying `@SkipWhenEmpty` are empty, the task normally finishes with `NO-SOURCE` without running the action. The main example picks `@Incremental` so the empty-events branch can also be observed; for source-less pipelines, `@SkipWhenEmpty` is usually better.

**Do not use `@Input` on `DirectoryProperty` when intending to snapshot file contents:** `@Input` is for values; for file contents you must declare `@InputFile`/`@InputFiles`/`@InputDirectory` accordingly. Treating files merely as path strings does not ensure Gradle checks content changes.

### 7.1. When the input is `ConfigurableFileCollection`

A task can receive files from multiple sources:

```groovy
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.work.Incremental

abstract class MultiSourceTask extends DefaultTask {
    @Incremental
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSources()

    @TaskAction
    void process(InputChanges changes) {
        changes.getFileChanges(sources).each { change ->
            // Handle change.file, change.changeType, change.normalizedPath.
        }
    }
}
```

This is an **API explanation snippet**, not a complete production task: it still needs output declarations, mapping/output-deletion logic, and remaining imports inside the class. `InputChanges.getFileChanges(FileCollection)` supports `ConfigurableFileCollection` when the property is marked incremental. If files come from multiple roots with matching relative paths, resolve **output name collisions**; never assume every `normalizedPath` is unique across different roots/sensitivities.

### 7.2. Multiple input properties

You can have one `@InputFiles` holding Java files and another `@InputFiles` holding JSON schemas; each property must have proper annotations/scopes, and the action can call `getFileChanges` **for each property separately**. If a **non-incremental** input changes, Gradle can fall back the entire task to `isIncremental=false`, rather than giving you reliable change lists for the remaining inputs.

Avoid mixing two distinct kinds of files into one collection and guessing roles via `.endsWith(...)` if stability matters. Property names and output mappings should clearly express which data produces which files.

## 8. `PathSensitivity` and `normalizedPath` determine correctness

`normalizedPath` is a path constructed by Gradle from the input normalization strategy, **not simply `change.file.absolutePath`**.

| Strategy | Meaning | When to consider |
| --- | --- | --- |
| `PathSensitivity.RELATIVE` | Compares relative paths, stripping absolute roots | Usually fits nested input directory structures |
| `PathSensitivity.NAME_ONLY` | Cares only about filename, ignoring full directory tree | Only suitable when filenames suffice uniquely without collisions |
| `PathSensitivity.NONE` | Does not treat file path as a significant fingerprint component | When output is completely independent of input name/path |
| `PathSensitivity.ABSOLUTE` | Absolute path affects fingerprint | Only when exact path is part of result; low portability |

Suppose we have:

```text
inputs/a/info.txt
inputs/b/info.txt
```

If outputs must preserve branches `a` and `b`, use `RELATIVE`. Using `NAME_ONLY` and writing `outputDir.file(change.normalizedPath)` makes two distinct inputs map to the same `info.txt` output, causing overwrites or accidental deletions. `NONE` can report an edit as an `ADDED` + `REMOVED` pair instead of `MODIFIED` per `getFileChanges` semantics; thus file-handling logic must accept whatever valid event sequence Gradle emits.

**Do not treat `normalizedPath` as an absolute path or URL.** For artifact-producing tasks, use `DirectoryProperty.file(relativePath)` and ensure outputs stay inside the task-owned directory. In multi-root setups, ensure a stable, collision-free naming strategy. For untrusted inputs, validate path traversal and prevent writes outside the output root.

## 9. Handling `REMOVED` and file renames

Gradle provides **three change types**:

- `ChangeType.ADDED`: a file present in the new snapshot without a counterpart in the previous snapshot, or **all files** in a non-incremental run.
- `ChangeType.MODIFIED`: a file existing in both snapshots whose tracked metadata/contents changed per normalization.
- `ChangeType.REMOVED`: a file present in the previous snapshot and no longer present in the new snapshot.

**There is no `ChangeType.RENAMED`.** When a user renames `a.txt` to `b.txt`, Gradle typically reports `REMOVED: a.txt` and `ADDED: b.txt`. The task must **delete the stale output** and create the new output at the new path. If you mistakenly handle only `MODIFIED`, artifacts will accumulate junk files across renames.

A common mistake:

```groovy
// Wrong: change.file may already be deleted!
if (change.changeType == ChangeType.REMOVED) {
    println change.file.text
}
```

Fix:

```groovy
// Right direction: map old path -> old output, never read deleted input.
if (change.changeType == ChangeType.REMOVED) {
    File stale = destinationDir.file(change.normalizedPath).get().asFile
    if (stale.exists() && !stale.delete()) {
        throw new GradleException("Cannot delete ${stale}")
    }
}
```

The snippet above **requires the properties/imports and context from the full task in section 4**. After deleting a file, empty output directories may remain. You can prune empty directories **inside the output root** with custom logic, but never delete directories owned by another task or reflexively delete the entire build root.

## 10. Cases that cause `isIncremental == false`

A task action must handle states where **incremental analysis is unavailable**. Common causes:

| Situation | What Gradle may decide |
| --- | --- |
| First run, no execution history | `false`, all existing files reported as `ADDED` |
| Running with a different Gradle version than prior history | May not reuse task history, forces full run |
| `--rerun-tasks` | Bypasses up-to-date optimization, incremental action receives non-incremental info |
| Scalar `@Input` changed, e.g., `prefix` | Any output may be affected, must reprocess all |
| A file input **not** marked incremental changed | Insufficient basis to isolate safe deltas, usually full |
| Task-managed output files/directories modified or missing | Output state mismatches history; Gradle must regenerate |
| Custom `upToDateWhen` predicate returns `false` | Task forced to redo work without reliable incremental delta list |
| Deleted `build/`/clean, or moved checkout with incompatible history | Prior history/outputs missing, full |

When `isIncremental=false`, calling `getFileChanges(sourceDir)` **does not mean a list of "files newly added to the filesystem"**. It returns all current input files with `ChangeType.ADDED` so the task can perform a complete rebuild.

**Output cleanup:** Gradle's incremental task docs describe Gradle automatically removing stale outputs when a task runs non-incrementally. That is why the main example does not call `deleteRecursively()` on outputs on every run. If a task writes data outside `@OutputDirectory`, Gradle cannot protect or clean undeclared data; that signals a broken output model rather than a need for arbitrary delete calls.

## 11. Incremental execution does not replace managing task inputs/outputs

### 11.1. Never read hidden files outside declared properties

```groovy
// Anti-pattern: Gradle only sees sourceDir, yet task reads another file.
def extraRules = file('/home/alice/custom-rules.txt').text
```

If outputs depend on `custom-rules.txt` yet the task fails to declare it as an input, Gradle can wrongly mark the task `UP-TO-DATE` or run incrementally when a full rebuild is needed. Fix: place the rules file in an `@InputFile RegularFileProperty`, or put a deterministic checksum/content into `@Input`, depending on semantics. If the rules file affects **every file**, changing rules normally requires a **full rebuild**, not just reprocessing one source file.

### 11.2. Avoid reading from `Project` in task actions for configuration cache compatibility

Inside task actions, avoid reading `project.file(...)`, `project.findProperty(...)`, or traversing task/project models. Stick to **task input properties**. Configure file paths/Providers inside `tasks.register { ... }`; the task reads injected/wired properties at execution time. This also makes the task easier to test and compatible with the configuration cache.

### 11.3. Register all outputs and avoid arbitrary sharing

If two tasks both declare the same `@OutputDirectory` and write files into it, Gradle cannot determine output ownership, breaking incremental/build caching and risking races. Partition output directories by task, or design explicit producer/consumer wiring. Also never make a task both use `@InputDirectory` and write right back into that input directory, because producing outputs becomes an **input change to itself**.

### 11.4. Do not rely on `FileChange` iteration order

`InputChanges.getFileChanges(...)` provides an iterable of events; never treat enumeration order as a business contract, especially across many files or nested directories. If processing order affects combined contents, enforce deterministic sorting or switch from incremental updates to controlled aggregation.

In the demo, each input file produces one independent output, so processing order does not affect results. Sample stdout predictions only anticipate order when **a single file changes**.

## 12. When should and shouldn't you use `InputChanges`?

**Great fit:**

- Each `.proto`/schema generates one independent source file with a deterministic mapping.
- Each asset file produces one optimized asset preserving relative paths.
- Each Markdown document renders one corresponding HTML file that is easy to delete when the source is removed.
- Large file sets with non-trivial per-file processing cost where only a few files change between builds.

**Use caution or prefer full rebuilds when:**

- One changed file affects **all** outputs, e.g., a global index or a single bundle combining all sources.
- Processing depends on ordering, cross-file references, or outputs aggregated from N files.
- File count is tiny, making snapshot/mapping/cleanup overhead exceed simply reprocessing everything.
- Task invokes external tools with side effects, non-deterministic state, or indescribable outputs.
- Build depends on time, network, or environment variables that cannot be modeled as fingerprintable inputs.

For tasks aggregating one file from many sources, you may use `InputChanges` to detect whether anything changed while still **recomputing the entire output**; partial updates are only safe if the algorithm handles incremental mutations accurately. Never optimize prematurely before measuring time and mapping data dependencies.

## 13. Wiring output Providers to downstream tasks

In Gradle, a stronger pipeline than "task A runs before B" is **task B receives the provider of task A's output**. For instance, with a task producing a directory and a downstream consumer, wire file properties during configuration so Gradle infers the dependency:

```groovy
// Illustrative excerpt in the same build.gradle as the class in section 4.
def transform = tasks.named('uppercaseIncremental', UppercaseIncrementalTask)

tasks.register('listTransformedFiles') {
    // This is just an output-reading demo; production tasks should use typed inputs
    // to accurately declare consumed data and caching.
    dependsOn(transform)
    doLast {
        println "Output directory: ${transform.get().destinationDir.get().asFile}"
    }
}
```

This code is a **simple relationship illustration**, not recommended for production tasks because `doLast` accesses task provider/project model state. In real tasks, create a task type with `@InputDirectory DirectoryProperty` and wire:

```groovy
// Wiring concept: consumer has an "inputDir" property with @InputDirectory.
consumer.inputDir.set(transform.flatMap { it.destinationDir })
```

`flatMap` from `TaskProvider` to `DirectoryProperty` preserves producer metadata; Gradle infers the needed dependency whenever the consumer is selected. `consumer` here stands for a consumer object/task defined in your project's build logic; **not a standalone snippet**. Use the `listTransformedFiles` demo only to understand `dependsOn`, not as a template for configuration-cache task actions.

**Choice:** if a consumer needs output artifacts, prefer input/output Providers; if you need a prerequisite with side effects not modeled as files, explicit `dependsOn` still has its place.

## 14. Benchmarking, testing, and debugging

### 14.1. Diagnostic commands table

| Question | Command |
| --- | --- |
| Which Gradle version is running? | `./gradlew --version` |
| Is the task in the build? | `./gradlew tasks --all` |
| Is the task `UP-TO-DATE` on the second run? | `./gradlew uppercaseIncremental --console=plain` |
| Why did the task rerun? | `./gradlew uppercaseIncremental --info` |
| Want to intentionally force non-incremental? | `./gradlew uppercaseIncremental --rerun-tasks` |
| Can configuration be reused? | Run twice `./gradlew uppercaseIncremental --configuration-cache` |
| Want to preview the task graph without running actions? | `./gradlew uppercaseIncremental --dry-run` |

**Do not mix up these tools:** `--dry-run` does not execute actions so it **cannot test `InputChanges`**; `--rerun-tasks` forces non-incremental mode so **do not use it to verify per-file delta processing**; `--info` helps Gradle explain why a task was not up-to-date.

### 14.2. Minimum test scenarios for an incremental task

1. **Clean build:** create input files and run the task first time; `isIncremental=false`, all inputs processed.
2. **No change:** run a second time; task is skipped if metadata/outputs remain valid.
3. **Modify:** edit one file among many; only its output changes, other outputs stay untouched.
4. **Add:** add a new source; new output appears without rebuilding old outputs.
5. **Remove:** delete a source; matching output is deleted, no stale files remain.
6. **Rename:** rename a source; old output disappears, new output appears.
7. **Non-file property:** change `-Pprefix`; all sources reprocessed (full).
8. **Output corruption:** edit or delete output outside Gradle; rerun to confirm task rebuilds rather than keeping broken artifacts.
9. **Different OSes:** run the same repo on Windows/Linux/macOS to verify encoding, paths, case sensitivity, and permissions.
10. **Cache compatibility:** enable `--configuration-cache` and ensure task actions avoid illegal project state access; build cache is a separate check.

Focus on verifying **output contents and accurate deletion handling**, not just counting log lines. Use isolated test directories to avoid corrupting production sources.

### 14.3. Writing real unit/integration tests

For reusable tasks packaged in a **binary plugin** or convention plugin, write tests with **Gradle TestKit**: create a temporary project, run the task, edit/rename/delete files, rerun, and assert task outcomes and output file contents after each step. TestKit protects task behavior across Gradle/Java upgrades and catches "stale outputs" bugs that manual demos easily miss.

If per-file processing logic is complex, extract the algorithm out of Gradle APIs into plain Java/Kotlin classes and unit-test them separately; `@TaskAction` merely orchestrates `InputChanges` + file I/O. This keeps the build model readable and reduces testing cost.

## 15. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `getFileChanges` complains property is not incremental | Missing `@Incremental`/`@SkipWhenEmpty` or wrong property passed | Mark `@InputFiles`/`@InputDirectory` appropriately, pass the exact property |
| Task always prints `MODE=FULL` | Every run lacks history, scalar input changed, outputs modified, `--rerun-tasks`, or non-incremental input changed | Run with `--info` and verify output ownership, inputs, Gradle version |
| Task does not run when files are unchanged | Gradle marked it `UP-TO-DATE` | Expected optimization; never rely on task logs as sole test proof |
| Edited file contents yet task does not run | File not declared as input, or wrong task snapshot/normalization | Use proper `@InputDirectory`/`@InputFiles` and file properties |
| Deleted input yet output remains | Ignored `ChangeType.REMOVED` | Use `normalizedPath` to find and delete stale outputs |
| Task throws `FileNotFoundException` on remove | Read `change.file` during `REMOVED` | Never open deleted files; only use path to delete output |
| Renaming inputs accumulates old files | Missing remove/add handling | Verify mapping and output cleanup |
| Unchanged files lose their outputs | Task deletes entire outputDir during incremental runs | Update/delete only outputs reported by `getFileChanges`; rebuild fully when non-incremental |
| Two inputs in different folders overwrite one output | `PathSensitivity.NAME_ONLY` or non-unique mapping | Use `RELATIVE`, namespace each root distinctly |
| Saw remove/add instead of `MODIFIED` | Used `PathSensitivity.NONE` or normalization changed identity | Treat `getFileChanges` as change events, handle add/remove properly |
| Empty/missing source files | `@InputDirectory` points to missing directory, or no no-source branch | Check required input, consider `@SkipWhenEmpty` and `NO-SOURCE` |
| Task works locally yet differs on CI | Absolute paths, default charset, locale, filename casing, JDK/Gradle version differences | Use Gradle Wrapper, UTF-8, `Locale.ROOT`, relative paths, multi-OS CI |
| Task stays `UP-TO-DATE` even when output-affecting flag changes | Flag lacks `@Input` | Add typed Property + `@Input`, wire Provider from `-P`/Gradle properties |
| Build cache reuses incorrect output | Incomplete input/output or side effect modeling | Complete task contract, verify cacheability before enabling `@CacheableTask` |
| Configuration cache fails | Task action accesses `Project`/Gradle model or out-of-contract data | Switch to typed task inputs/outputs, fix per configuration cache report |

## 16. Acceptance checklist

- **Input file property** has `@InputFiles` or `@InputDirectory`, plus `@Incremental` or `@SkipWhenEmpty` and suitable path sensitivity.
- **Output property** has `@OutputFile`/`@OutputDirectory`, with the task owning its output paths exclusively.
- **Non-file inputs** affecting results carry `@Input`, never read implicitly in the action.
- **Action** accepts exactly one `InputChanges` parameter and calls `getFileChanges` on the declared property itself.
- **`ADDED`/`MODIFIED`:** creates or updates matching output; **`REMOVED`:** deletes stale output without reading the deleted file.
- **`isIncremental=false`:** can rebuild completely, never assuming every change arrives per file.
- **Path mapping** is deterministic, collision-free, and free of hardcoded absolute paths.
- **Encoding/locale** are machine-independent; compatible Gradle Wrapper/JDK used.
- **No hidden side effects** such as writing outside output dir, mutating inputs, or reading undeclared network/random/secrets.
- **Thoroughly tested**: first run, no change, modify, add, delete, rename, non-file input change, corrupted output, and clean CI build.
- **Clear understanding of cache layers**: `UP-TO-DATE`, incremental processing, build cache, and configuration cache are distinct.

## 17. Key takeaways

- `InputChanges` optimizes **inside an executing task**, without replacing up-to-date checks.
- `@Incremental`/`@SkipWhenEmpty` mark **file inputs** enabling change event inspection via `getFileChanges`.
- `isIncremental=true`: use `ADDED`/`MODIFIED`/`REMOVED` lists to update matching outputs. `false`: treat all input files as `ADDED` for a full rebuild.
- `REMOVED` must delete stale outputs; never read deleted files. Renames usually appear as remove + add.
- `@Input` values and `@OutputDirectory` determine whether Gradle detects changes accurately.
- `@PathSensitive(RELATIVE)` maps outputs following directory hierarchy, though collisions across multiple roots must still be avoided.
- Configure tasks via `tasks.register` and Providers; keep actions using only typed task properties for configuration cache compatibility.
- Start with **correctness**, measure performance, and then optimize incrementally.

## Official Documentation

- [Gradle — Advanced Tasks: Incremental tasks](https://docs.gradle.org/current/userguide/custom_tasks.html#incremental_tasks): `InputChanges` examples, `@Incremental`, causes of non-incremental runs, ADD/MODIFY/REMOVE scenarios.
- [Gradle — InputChanges API](https://docs.gradle.org/current/javadoc/org/gradle/work/InputChanges.html): `isIncremental` and `getFileChanges` contracts.
- [Gradle — FileChange API](https://docs.gradle.org/current/javadoc/org/gradle/work/FileChange.html): `changeType`, `normalizedPath`, `fileType`, and `file`.
- [Gradle — SkipWhenEmpty API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/SkipWhenEmpty.html): `NO-SOURCE`, usage conditions, and implicit incrementality.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task inputs/outputs and custom task design.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_builds.html): inputs, outputs, path normalization, up-to-date.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): caching task outputs and cacheability.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration/task graph caching and constraints on task actions.