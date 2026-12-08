# Distinguishing Changes That Require a Full Re-run from Those Handled Incrementally in Gradle

## 1. Why Does This Problem Matter?

In a Java project, changing one file does not mean the entire repository must be rebuilt. If only a resource changes, Java might not need to be recompiled. If only a method implementation changes while preserving its public ABI, dependent modules might not need recompilation. For a task converting thousands of files, if only one file changes, we may want to **process only that file**.

However, there are also changes that **cannot be updated safely from just a small delta**. When the processing algorithm changes, a shared parameter changes, old outputs are deleted/edited, or Gradle lacks history from the previous run, the task may have to process **all inputs**. If generated data depends simultaneously on multiple files, processing individual files in isolation can even produce wrong output.

The key is distinguishing three levels:

1. **Does the task run at all?** Gradle checks inputs/outputs; if unchanged, it can skip the task (`UP-TO-DATE`).
2. **If the task runs, does it process everything or incrementally?** A custom task can accept `InputChanges`, processing only `ADDED`, `MODIFIED`, and `REMOVED` files if history is trustworthy.
3. **If a Java compile task runs, which classes need recompiling?** Gradle's Java incremental compiler and compile avoidance use their own mechanisms based on class dependencies and public ABI.

This lesson focuses on making the right decision: **“when is full reprocessing mandatory and when can only changed parts be processed?”**. “Full” here usually means **all inputs of a task**, not by default all modules, the entire Gradle build, or every test.

## 2. Four States to Identify First

| State/Concept | Does Task Action Execute? | Work Done on Inputs | Key Understanding |
| --- | --- | --- | --- |
| `UP-TO-DATE` | No | No processing | Inputs/outputs and history are deemed unchanged |
| `FROM-CACHE` | Task action does not run | Restores cached outputs | Valid cache result matches cache key |
| **Incremental execution** | Yes | Only changed inputs | Task has incremental action and valid comparison history |
| **Non-incremental/full execution** | Yes | Processes all relevant inputs | Cannot rely on delta/previous outputs |
| `NO-SOURCE` | No (depends on task) | No matching sources | E.g., `JavaCompile` with no sources |
| `SKIPPED` | No (conditional) | No processing | Due to `onlyIf`/skip mechanism; not synonymous with `UP-TO-DATE` |
| `FAILED` | May have run partially | Work incomplete | Build failed; post-failure state needs re-evaluation |

**Do not confuse:**

- `UP-TO-DATE` **differs from** “the task ran incrementally.” `UP-TO-DATE` means the action **did not run**.
- `FROM-CACHE` **differs from** incremental processing. Gradle retrieves existing outputs; the action **does not run**.
- “Non-incremental” **does not automatically mean** Gradle re-runs every task in the entire build. It may simply mean one task must reprocess all of its own input files.
- “Task executed” **is not enough** to infer whether it processed every file. You need to know if the task uses `InputChanges` and which `isIncremental` branch ran.
- `clean build` is **a command requesting output deletion followed by a build**, unlike Gradle's automatic input/output comparison mechanism.

### 2.1. A Decision Diagram

~~~text
Task requested in the task graph
                |
                v
Are input/output model, history/cache sufficient to check?
                |
                +-- No / outputs invalid --> task must execute
                |                                  |
                |                                  v
                |                         InputChanges.isIncremental?
                |                            |             |
                |                          false          true
                |                            |             |
                |                            v             v
                |                     Process all     Changed inputs only
                |
                +-- Yes
                    |
                    +-- Inputs+outputs unchanged --> UP-TO-DATE
                    |
                    +-- Cache key hit, restorable --> FROM-CACHE
                    |
                    +-- Changes exist --> task executes
                                         |
                                         +--> incremental if history & conditions hold
                                         +--> full otherwise
~~~

This is a conceptual diagram. Gradle enforces additional conditions such as task validation, cacheability, skip predicates, error states, file system snapshots, and build cache; actual decisions must be observed via `--info`/task reports.

## 3. Two Different Meanings of the Word “Incremental”

Gradle uses “incremental” in at least two contexts:

**A. Incremental build / up-to-date checking:** skipping the **entire task** when inputs and outputs have not changed. A task with complete `@Input`/`@OutputFile`, even without `InputChanges`, can still be `UP-TO-DATE` on the next run.

**B. Incremental task execution:** when a task **must run** yet only a few input files changed, the task action receives `InputChanges` and handles `ADDED`/`MODIFIED`/`REMOVED` events individually. To support this, a custom task must properly declare an incremental input file property and an action handling deltas.

Example:

~~~text
Run 1: A.txt, B.txt present
   -> task has no history yet
   -> FULL: processes A and B

Run 2: nothing modified
   -> UP-TO-DATE
   -> task action does not run

Run 3: edit A.txt
   -> INCREMENTAL: processes only A

Run 4: delete B.txt
   -> INCREMENTAL: deletes output corresponding to B

Run 5: change shared parameter 'prefix'
   -> FULL: processes A (and remaining files) with new algorithm

Run 6: nothing modified
   -> UP-TO-DATE
~~~

**C. Incremental Java compilation** is `JavaCompile`'s own optimization: it analyzes source/class relationships and ABI to decide which class files need recompiling. That does not mean editing one `.java` file always compiles strictly one file; classes affected by types, constants, or annotation processing may also need processing.

## 4. Decision Basis: Task Inputs, Outputs, and History

Gradle records **task inputs** (data affecting the result) and **task outputs** (generated results). This lets Gradle detect changes after successful runs.

| Type | Example | Modeling |
| --- | --- | --- |
| Scalar input | `prefix`, `format`, optimization flag | `@Input Property<String>` |
| Single file input | `schema.json`, `template.txt` | `@InputFile RegularFileProperty` |
| Directory input | Set of `*.txt` to convert | `@InputDirectory DirectoryProperty` |
| File collection input | sources, classpath | `@InputFiles ConfigurableFileCollection` |
| Output file | `generated.txt` | `@OutputFile RegularFileProperty` |
| Output directory | `build/normalized` | `@OutputDirectory DirectoryProperty` |
| Non-output resource | Presentational log level | `@Internal` or `@Console` when truly appropriate |
| Classpath | compiler/plugin libraries | `@Classpath`/`@CompileClasspath` per semantics |
| File normalization | relative path/content equivalence | `@PathSensitive(PathSensitivity.RELATIVE)` |

If a task builds output from `prefix` without declaring `prefix` as an input, Gradle may treat stale output as valid when `prefix` changes. Conversely, putting timestamps, randomness, or output-neutral log levels into `@Input` causes unnecessary task reruns.

**Principle:** every factor **that can change output content/meaning** must be declared, while things not affecting the result should not cause arbitrary invalidation.

### 4.1. Never Assume Gradle Reads Every File on the Machine

Gradle can compare only inputs declared by the **task/model**. A `@TaskAction` reading `System.getenv`, the Git working tree, network responses, or an undeclared external file creates a **hidden input**. When a hidden input changes, Gradle may still report `UP-TO-DATE` or return stale cache entries.

### 4.2. At Least One Output for Up-to-date Skipping

A task that only prints to the console, sends emails, or calls an external API without a reliable output artifact normally still runs when requested. Gradle can skip work safely only when outputs/state are properly modeled. Never create a fake “flag file” to mask side effects; that file does not prove the API succeeded or external state remains valid.

## 5. Cases Requiring Only Incremental Processing

For custom tasks transforming each input file into a corresponding output file, delta processing makes sense **if one file's result does not depend on other files**.

Examples:

- Edit `a.txt` while `b.txt` and `c.txt` are unchanged: rebuild only `a.txt`'s output.
- Add `d.txt`: generate only the output for `d.txt`.
- Delete `b.txt`: must delete the output previously generated from `b.txt` to avoid stale artifacts.
- Rename a file: typically appears as `REMOVED` old path + `ADDED` new path; mapping must update.
- Edit a file whose normalized content stayed identical yet input file fingerprint changed: the task may still run; that is the input semantics contract.
- Files changed in a subdirectory while keeping relative paths: the task processes only affected files if path normalization is right.

Safety conditions:

1. File input is declared `@Incremental` or `@SkipWhenEmpty` on the right property.
2. Action takes an `InputChanges` parameter and queries `getFileChanges(...)`.
3. Each input's output file can be derived from the input's relative path.
4. Upon receiving `REMOVED`, the task knows which output file to delete.
5. Other shared parameters stay unchanged (or the task has specialized logic designed to handle such changes accurately).
6. Previous outputs remain valid and Gradle has compatible history.
7. No hidden inputs or side effects invalidate incremental assumptions.

If an output is an **aggregated report across all input files**, processing only `a.txt` may be insufficient: you must update/recompute the affected aggregate portion, or do a full recompute if you do not maintain a state structure enabling safe incremental updates.

## 6. Cases Requiring Full Reprocessing of Task Inputs

Gradle documentation describes common situations making `InputChanges.isIncremental` `false`:

| Situation | Why Delta Cannot Be Trusted? | Typical Behavior |
| --- | --- | --- |
| First run, no history yet | No comparison baseline | Reports all files as `ADDED` |
| Gradle version changed, execution history unusable | State format/semantics differ | Full task processing |
| Run with `--rerun-tasks` | User requested bypassing up-to-date | Full; all file inputs reported `ADDED` |
| Scalar `@Input` changed | Unknown which file outputs the scalar affects | Full, even if files didn't change |
| Non-`@Incremental` file input changed | Cannot request delta for that property | Full |
| Output file deleted/edited outside Gradle | Previous outputs no longer trustworthy | Full |
| `upToDateWhen` condition returns `false` | Task forced out-of-date | Full per Gradle incremental semantics |
| Task implementation/action/version changed | Old logic may not match new output | Task invalidation, normally full reprocessing |
| `clean` deleted relevant outputs/history | No outputs left to update incrementally | Next run is normally full |
| Prior task failed or state invalid | No trustworthy complete baseline | Full/recovery per Gradle engine |

**“Full” here does not mean** unrelated projects must recompile or other tests must run. A generator task can run full over 100 files while `JavaCompile` in another module stays `UP-TO-DATE`.

### 6.1. When Full, What Does `getFileChanges` Return?

When `isIncremental == false`, Gradle reports **every input file of the incremental property** as `ChangeType.ADDED` to the task action. This lets the same code path regenerate full outputs. Gradle also handles cleaning up previous outputs before non-incremental task actions run per documented behavior.

Therefore, **do not** assume “FULL” returns `MODIFIED` for every file, or emits `REMOVED` for every old file. In Gradle's input change API, non-incremental processing presents all current inputs as `ADDED`.

### 6.2. Do Not Delete the Output Directory on Every Run

If a task action always deletes the entire output directory even when `isIncremental == true`, unchanged files lose their outputs without being regenerated because the task receives only changed files. That is a very dangerous bug.

In the incremental branch:

- `ADDED`/`MODIFIED` → write/recreate corresponding output.
- `REMOVED` → delete corresponding output.
- Unchanged → keep existing output.

In the full branch, Gradle already handles invalidation/cleanup; the task can regenerate all outputs. Never apply blanket cleanup that destroys incremental state.

## 7. Runnable Demo: Java 17 + Custom Gradle Task Processing `*.txt` Incrementally

We build a small project:

- `inputs/a.txt` and `inputs/b.txt` are two input files.
- Custom task `normalizeTexts` uppercases text using `Locale.ROOT` and prepends `prefix`.
- Each input `name.txt` maps to `build/normalized/name.txt`.
- `@Incremental` + `InputChanges` distinguish full from incremental execution.
- Java app `demo.Main` reads `build/normalized/a.txt` and prints the result.
- `application` plugin creates `run`; task `run` depends on `normalizeTexts` so the output exists first.

**No randomness, system time, or external services are used.** Hence verification is exact.

### 7.1. Prerequisites

- JDK **17+** or a Java 17 toolchain provisionable per project policy.
- Gradle Wrapper compatible with JDK/Gradle version, located at root alongside `settings.gradle.kts`.
- A project directory able to write outputs into `build/`.
- No Docker, database, Plugin Portal, or Maven Central needed to build the main source (`application` plugin is bundled with Gradle).
- Uses Kotlin DSL `build.gradle.kts`; do not mix Groovy `build.gradle` into the same demo.

### 7.2. Structure

~~~text
incremental-text-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── inputs/
│   ├── a.txt
│   └── b.txt
├── src/main/java/demo/Main.java
└── build/                      (created by Gradle)
    └── normalized/
        ├── a.txt
        └── b.txt
~~~

Wrapper scripts/JAR are real Gradle Wrapper files; do not fabricate dummy files. `build/` should not be committed. Input directory `inputs/` must exist because the task uses a required `@InputDirectory`.

### 7.3. `settings.gradle.kts`

~~~kotlin
rootProject.name = "incremental-text-demo"
~~~

### 7.4. Create Two Input Files

**File `inputs/a.txt`:**

~~~text
one
~~~

**File `inputs/b.txt`:**

~~~text
two
~~~

In the demo, both files are saved as UTF-8, each containing one line of lowercase ASCII text. A trailing newline is fine; the Java app below calls `stripTrailing()` for stable stdout. Do not confuse text file contents with Markdown syntax.

### 7.5. Complete `build.gradle.kts`

~~~kotlin
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.util.Locale

import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Incremental
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.FileType
import org.gradle.work.InputChanges

plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

@CacheableTask
abstract class NormalizeTextTask : DefaultTask() {
    @get:Incremental
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val inputDir: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @get:Input
    abstract val prefix: Property<String>

    @TaskAction
    fun normalize(changes: InputChanges) {
        val root = outputDir.get().asFile.toPath()
            .toAbsolutePath().normalize()
        val marker = prefix.get()

        // On a full run, Gradle reports all input files as ADDED.
        logger.lifecycle(
            "MODE: " +
                if (changes.isIncremental) "INCREMENTAL" else "FULL"
        )

        Files.createDirectories(root)

        for (change in changes.getFileChanges(inputDir)) {
            if (change.fileType == FileType.DIRECTORY) {
                continue
            }

            val relative = change.normalizedPath
            val target = root.resolve(relative).normalize()
            require(target.startsWith(root)) {
                "Input path escapes output directory: " + relative
            }

            when (change.changeType) {
                ChangeType.REMOVED -> {
                    Files.deleteIfExists(target)
                    logger.lifecycle("REMOVED: " + relative)
                }
                ChangeType.ADDED, ChangeType.MODIFIED -> {
                    Files.createDirectories(target.parent)

                    val text = Files.readString(
                        change.file.toPath(),
                        StandardCharsets.UTF_8
                    )
                    val output = marker + text.uppercase(Locale.ROOT)

                    Files.writeString(
                        target,
                        output,
                        StandardCharsets.UTF_8
                    )
                    logger.lifecycle(
                        change.changeType.name + ": " + relative
                    )
                }
            }
        }
    }
}

val normalizeTexts = tasks.register<NormalizeTextTask>(
    "normalizeTexts"
) {
    group = "generation"
    description = "Normalize only changed input text files"

    inputDir.set(layout.projectDirectory.dir("inputs"))
    outputDir.set(layout.buildDirectory.dir("normalized"))
    prefix.convention(
        providers.gradleProperty("normalizePrefix").orElse("NORM: ")
    )
}

// Application 'run' executes Java Main, which reads generated output.
// Main does not import the task type; prerequisite must be declared in the build graph.
tasks.named("run") {
    dependsOn(normalizeTexts)
}
~~~

**Syntax notes:** This is a standalone Kotlin DSL file. Annotations sit on **getters** via `@get:...`. `InputChanges` must come from `org.gradle.work`; `ChangeType`/`FileType` come from that package too. `@CacheableTask` belongs to `org.gradle.api.tasks`. `application` provides `run` and `clean` via the Application/Base/Java plugins.

### 7.6. Java Source `Main.java`

**File `src/main/java/demo/Main.java`:**

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Path path = args.length == 0
                ? Path.of("build", "normalized", "a.txt")
                : Path.of(args[0]);

        String result = Files.readString(
                path, StandardCharsets.UTF_8
        ).stripTrailing();

        System.out.println(result);
    }
}
~~~

Java 17 `Files.readString` and `stripTrailing` are supported. `Main` only reads the output file; it does not build it. When run via Gradle `run`, the task dependency ensures `normalizeTexts` runs/restores output first; when running `javac`/`java` directly, you must ensure the file already exists.

**Exact stdout for original `a.txt` with default prefix:**

~~~text
NORM: ONE
~~~

This is **Java `Main`'s stdout**, not the entire Gradle console including task statuses.

### 7.7. Running Gradle and Observing Both Output Files

Linux/macOS:

~~~bash
./gradlew normalizeTexts --no-build-cache --console=plain
./gradlew -q run --no-build-cache
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat normalizeTexts --no-build-cache --console=plain
.\gradlew.bat -q run --no-build-cache
~~~

After a first full run, expected contents:

**`build/normalized/a.txt`:**

~~~text
NORM: ONE
~~~

**`build/normalized/b.txt`:**

~~~text
NORM: TWO
~~~

**Java `Main` prints:**

~~~text
NORM: ONE
~~~

Task logs on the first full run include `MODE: FULL`, `ADDED: a.txt`, `ADDED: b.txt`, though **event ordering is not an immutable contract**. If the task already had history from a previous build it may not be `FULL`; use `clean` to reproduce a first run in the demo workspace.

### 7.8. Running Java 17 Directly with `javac`/`java`

First run `normalizeTexts` so outputs exist. Then from root:

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\Main.java
java -cp out demo.Main
~~~

**Exact stdout when input files are unchanged:**

~~~text
NORM: ONE
~~~

The `javac`/`java` commands only verify the Java app and existing output file. They **do not run the custom Gradle task, do not measure `InputChanges`, and do not trigger incremental builds**. `out/` is local compilation output created by `javac`.

## 8. Detailed Explanation of the Kotlin DSL Task

### 8.1. `@InputDirectory` + `@Incremental`

~~~kotlin
@get:Incremental
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val inputDir: DirectoryProperty
~~~

`@InputDirectory` tells Gradle the directory contains input files. `@Incremental` enables querying deltas on that property via `getFileChanges(inputDir)`. `PathSensitivity.RELATIVE` treats the relative path within the input root as identity — `sub/a.txt` differs from `a.txt` — without requiring identical absolute directory paths across workspaces.

Do not use `PathSensitivity.NONE` when filename/relative path determines the output path, as file renames and file identities become hard to model accurately. With `NONE`, Gradle may represent a change as `ADDED` + `REMOVED` instead of `MODIFIED`.

### 8.2. `@OutputDirectory`

~~~kotlin
@get:OutputDirectory
abstract val outputDir: DirectoryProperty
~~~

This is the directory owned by the task. It should live under `layout.buildDirectory` so Gradle manages outputs and avoids writing into the source tree. No second task should overwrite the same directory if you want incremental/cache behavior to stay valid.

### 8.3. Scalar `@Input`

~~~kotlin
@get:Input
abstract val prefix: Property<String>
~~~

`prefix` affects **every output file**. When `prefix` changes, Gradle cannot determine that only specific files are affected, so it invokes non-incremental mode. All current input files are presented as `ADDED` so the task regenerates complete outputs.

### 8.4. `@TaskAction` `InputChanges`

~~~kotlin
@TaskAction
fun normalize(changes: InputChanges) {
    // ...
}
~~~

The task has an action accepting `InputChanges`; Gradle supplies the instance at execution time. To query deltas, **at least one file input property** must be annotated `@Incremental` or `@SkipWhenEmpty`. A task with only scalar `@Input` and no incremental file input cannot validly query file changes.

### 8.5. `isIncremental`

~~~kotlin
if (changes.isIncremental) {
    logger.lifecycle("Incremental file processing is possible")
} else {
    logger.lifecycle("Must process all current files")
}
~~~

`isIncremental` does **not** indicate whether task output is right or wrong; it merely reports whether Gradle has enough information to identify the changed subset of input files. The task author is responsible for handling events properly.

### 8.6. `getFileChanges(inputDir)`

In the demo:

~~~kotlin
for (change in changes.getFileChanges(inputDir)) {
    val relative = change.normalizedPath
    // change.changeType is ADDED/MODIFIED/REMOVED
}
~~~

`FileChange` provides `file`, `changeType`, `fileType`, and `normalizedPath`. Directory events are skipped when the task transforms only file contents. For `REMOVED`, `change.file` may no longer exist so **never read its content**; use `normalizedPath` to locate the old output.

### 8.7. Safety of `normalizedPath`

The task maps input relative paths to the same relative path under output. `target.startsWith(root)` after `normalize` is a defensive check preventing a path from escaping the output root. In the demo, Gradle's `normalizedPath` follows `PathSensitivity.RELATIVE` semantics, yet for custom tasks operating on untrusted inputs, always be explicit about paths, symlinks, and filesystem security.

### 8.8. Why Use `Locale.ROOT` and UTF-8?

`text.uppercase(Locale.ROOT)` prevents results from varying with the machine's default `Locale`; `Files.readString/writeString(..., UTF_8)` avoids default charsets. Thus the output is a deterministic function of declared file bytes + `prefix` within the demo's scope. If processing binary files or different encodings, the task must model input encoding as a separate `@Input`.

## 9. Experiment 1: First Run Must Process Everything

In a fresh checkout with no history/outputs:

~~~bash
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

Key expected lines:

~~~text
MODE: FULL
ADDED: a.txt
ADDED: b.txt
~~~

If `b.txt` and `a.txt` appear in reversed order, that is not a bug: the API returns an `Iterable` per engine mechanics without promising ordering for business semantics. If you already ran the demo earlier, you might see `UP-TO-DATE`; to reproduce a full run in the demo environment:

~~~bash
./gradlew clean normalizeTexts --no-build-cache --console=plain
~~~

`clean` deletes the build directory via the Base plugin, requiring outputs to be recreated. Running `clean` is an **experimental choice**, not a recommendation to run `clean` before every build.

### 9.1. “FULL” Does Not Mean Scanning Every File on the Machine

Gradle reports only current files within the task's declared `inputDir`. It does not reprocess all of `src/main/java`, re-download all dependencies, or run root `test` if not requested by the task graph.

## 10. Experiment 2: With Nothing Changed, Task Is `UP-TO-DATE`

Run consecutively:

~~~bash
./gradlew normalizeTexts --no-build-cache --console=plain
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

If inputs/outputs remain intact with no external invalidation, the second run can show:

~~~text
> Task :normalizeTexts UP-TO-DATE
~~~

Notice **neither** `MODE: INCREMENTAL` nor `MODE: FULL` appears because the task action was not called. This optimization avoids running the task entirely, rather than performing incremental file processing.

If `normalizeTexts` still executes despite nothing changing, inspect the input/output model, hidden inputs, validation, file timestamps/contents, output directory edits by another task, or environment/plugin versions. Do not immediately blame or turn off build cache: `--no-build-cache` **does not disable up-to-date checks**.

## 11. Experiment 3: Editing One File Processes Only That File

Leave `b.txt` untouched and edit `inputs/a.txt` from `one` to `one updated`. On Linux/macOS:

~~~bash
printf "one updated\n" > inputs/a.txt
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

On Windows PowerShell, edit the file in an editor or write UTF-8 text without BOM:

~~~powershell
[System.IO.File]::WriteAllText(
    "inputs/a.txt",
    "one updated" + [Environment]::NewLine,
    (New-Object System.Text.UTF8Encoding($false))
)
.\gradlew.bat normalizeTexts --no-build-cache --console=plain
~~~

**Key expected log lines:**

~~~text
MODE: INCREMENTAL
MODIFIED: a.txt
~~~

`b.txt` did not change, so `build/normalized/b.txt` does not need to be rewritten. Output for `a` becomes:

~~~text
NORM: ONE UPDATED
~~~

This is **incremental execution**, not `UP-TO-DATE`, because the action actually ran. If Gradle lacks valid prior history or outputs were altered externally, it enters `FULL` instead of `INCREMENTAL` — verify history before concluding the plugin/task is broken.

### 11.1. A File Changed, Yet Java Might Not Need Recompiling

`normalizeTexts` has its own inputs; editing `inputs/a.txt` does not re-run `compileJava` because `JavaCompile`'s source path is `src/main/java` in the demo. Only when a task or compile source set is configured to depend on generated outputs and that input is modeled as a dependency does a downstream task have reason to do extra work.

## 12. Experiment 4: Adding a New File

Create `inputs/c.txt` containing `three`, keeping `a` and `b`:

Linux/macOS:

~~~bash
printf "three\n" > inputs/c.txt
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

Windows PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
    "inputs/c.txt",
    "three" + [Environment]::NewLine,
    (New-Object System.Text.UTF8Encoding($false))
)
.\gradlew.bat normalizeTexts --no-build-cache --console=plain
~~~

**Key lines:**

~~~text
MODE: INCREMENTAL
ADDED: c.txt
~~~

Expected new output:

~~~text
build/normalized/c.txt -> NORM: THREE
~~~

Outputs of `a` and `b` are preserved. Even if a stale output for `c` accidentally existed from another run, the task writes fresh content for `c`; nevertheless, multiple tasks owning the same output directory is an anti-pattern to eliminate.

## 13. Experiment 5: Deleting an Input Must Delete Its Corresponding Output

Suppose `b` exists and already has output `build/normalized/b.txt`. Delete `inputs/b.txt`:

Linux/macOS:

~~~bash
rm inputs/b.txt
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

Windows PowerShell:

~~~powershell
Remove-Item -LiteralPath "inputs/b.txt"
.\gradlew.bat normalizeTexts --no-build-cache --console=plain
~~~

**Key expected lines:**

~~~text
MODE: INCREMENTAL
REMOVED: b.txt
~~~

The task calls `Files.deleteIfExists` on `build/normalized/b.txt`; thus `b`'s output file is gone, preventing downstream consumers from reading a stale artifact.

### 13.1. Common Bug: Handling Only `ADDED` and `MODIFIED`

A task action written as:

~~~kotlin
if (change.changeType != ChangeType.REMOVED) {
    // regenerate output
}
~~~

yet **lacking a branch to delete output** leaves files whose sources were deleted lingering in the build directory. That is a correctness bug, even if Gradle reports the task succeeded and incremental logs look clean.

### 13.2. Rename Usually Appears as Remove + Add

Renaming `a.txt` to `renamed.txt` can appear as a `REMOVED` `a.txt` and `ADDED` `renamed.txt` pair. Code must delete the old output and create the new output. With `PathSensitivity.RELATIVE`, relative paths govern output locations, so renames are meaningful changes.

## 14. Experiment 6: Changing a Scalar Input Must Reprocess Everything

In the demo, `prefix` is `@Input Property<String>`. Suppose after the experiments above, current files are `a` and `c`. Run:

~~~bash
./gradlew normalizeTexts \
    -PnormalizePrefix=ALT: \
    --no-build-cache --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat normalizeTexts -PnormalizePrefix=ALT: --no-build-cache --console=plain
~~~

`-PnormalizePrefix=ALT:` is a CLI project property supplied to `prefix.convention(...)` when the user has not set `prefix` directly elsewhere.

**Notable result:**

~~~text
MODE: FULL
ADDED: a.txt
ADDED: c.txt
~~~

Every output must be regenerated with the new prefix, e.g., `ALT:ONE UPDATED` and `ALT:THREE` (no space after `:` because the exact CLI value was `ALT:`). Previously deleted `b.txt` must not reappear.

### 14.1. Why Not Incremental Even Though File Bytes Didn't Change?

Gradle does not know which files a changed scalar `@Input` affects. In our demo task, it affects **every output file**. Processing only file deltas would produce wrong results. Hence Gradle chooses non-incremental mode. This is a safe choice: **never try to “save time” by bypassing non-file input invalidation**.

### 14.2. Can a Task Author Optimize Further?

A very complex custom task can design its own mapping/state to partially update outputs for non-file inputs, provided it **proves correctness** and declares all inputs/outputs to Gradle. Never fake `isIncremental=true` manually or tamper with Gradle history. For small problems, a full rebuild is the reliable option.

## 15. Experiment 7: Deleted or Tampered Outputs Require Rebuilding

After a successful run, **in the demo workspace only**, try deleting:

~~~bash
rm build/normalized/a.txt
./gradlew normalizeTexts --no-build-cache --console=plain
~~~

On Windows:

~~~powershell
Remove-Item -LiteralPath "build/normalized/a.txt"
.\gradlew.bat normalizeTexts --no-build-cache --console=plain
~~~

When an output file is missing, Gradle cannot treat prior outputs as a trustworthy baseline, so it can select full mode:

~~~text
MODE: FULL
ADDED: a.txt
ADDED: c.txt
~~~

If Build Cache is enabled and a matching cache key exists, Gradle can **restore outputs from cache** instead of running the action; the lesson passes `--no-build-cache` so full execution is easier to observe.

**Never run this experiment on a production or shared output directory.** A task output directory needs a single owner. If another task overwrites `build/normalized/a.txt`, the two tasks have overlapping outputs and caching/incrementality cannot be trusted.

## 16. Experiment 8: `--rerun-tasks` Forces Full Processing

Run:

~~~bash
./gradlew normalizeTexts --rerun-tasks --no-build-cache --console=plain
~~~

Even when input files are unchanged, `--rerun-tasks` tells Gradle to bypass up-to-date checks. For custom incremental tasks, Gradle docs state this is a **non-incremental** case, so `InputChanges.isIncremental` is `false` and every current input file is reported as `ADDED`.

Do not confuse:

- `--rerun-tasks` = forces task execution; does **not** mean “process only changed files.”
- `--refresh-dependencies` = refreshes dependency resolution metadata/artifacts; not a switch for incremental input changes.
- `--no-build-cache` = skips reading/pushing task outputs via Build Cache; does **not** disable up-to-date checks or incremental task logic.
- `--configuration-cache` = caches configuration phase results; does not decide which task files are processed.
- `clean` = deletes task-managed build outputs; may leave the next run without a baseline.
- `--continue` = continues eligible tasks after a failure; does not automatically retry changed files.

### 16.1. If You Want to Refresh Only One Task

Invoke the fully qualified task path:

~~~bash
./gradlew :normalizeTexts --rerun-tasks --no-build-cache
~~~

in the single-project demo. In a multi-project build, `--rerun-tasks` applies to tasks scheduled by the invocation's task graph, not just one file or method. For complex tasks, invoke the specific module/task and keep the graph small to limit scope.

## 17. Summary Decision Table

| Change Since Last Successful Run | Task Action Runs? | Demo Expectation with Cache Off |
| --- | --- | --- |
| No changes | No | `UP-TO-DATE` |
| Only `inputs/a.txt` content changed | Yes | `INCREMENTAL`, `MODIFIED a.txt` |
| Added `inputs/c.txt` | Yes | `INCREMENTAL`, `ADDED c.txt` |
| Deleted `inputs/b.txt` | Yes | `INCREMENTAL`, `REMOVED b.txt` |
| Renamed `a.txt` → `new.txt` | Yes | `INCREMENTAL`, usually `REMOVED` + `ADDED` |
| Changed `normalizePrefix` | Yes | `FULL`, all current inputs `ADDED` |
| Deleted/modified file under `build/normalized` | Yes | `FULL` (unless cache restores) |
| First run on clean checkout | Yes | `FULL`, all input files `ADDED` |
| Run with `--rerun-tasks` | Yes | `FULL` |
| Switched Gradle version making history unusable | Yes | Usually `FULL` |
| Edited Java source `Main.java` while `inputs/*.txt` unchanged | Not needed for `normalizeTexts` | `normalizeTexts` can be `UP-TO-DATE`; `compileJava` runs on Java inputs |
| Undeclared hidden input changed | Cannot predict safely | Task may falsely skip/cache — modeling bug |
| Using Build Cache with hit | No | `FROM-CACHE`, files restored |

**Table preconditions:** valid baseline exists, single task owner for outputs, `--no-build-cache` when observing file events, and no other project/Gradle version/configuration changes. These are expected semantics, not a substitute for actual environment logs.

## 18. Incremental Java Compilation: Not Simply “One File Changed, One File Compiled”

Gradle's Java plugin enables incremental Java compilation by default. It analyzes class/type relationships and changes that can affect downstream code.

Suppose there are three files:

~~~text
src/main/java/demo/
├── Money.java
├── Invoice.java
└── Main.java
~~~

`Invoice` uses type `Money`, and `Main` uses `Invoice`. If only `Money`'s method body changes without altering its public ABI, the compiler may skip recompiling other classes. If a public type or method signature changes, dependent classes may be affected.

### 18.1. Java 17 Example on ABI vs Implementation

**`Money.java`:**

~~~java
package demo;

public final class Money {
    public static int add(int a, int b) {
        return a + b;
    }
}
~~~

**`Invoice.java`:**

~~~java
package demo;

public final class Invoice {
    public static int amount() {
        return Money.add(2, 3);
    }
}
~~~

**`Main.java` for this standalone experiment:**

~~~java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Amount=" + Invoice.amount());
    }
}
~~~

**These three files are a standalone experiment replacing the text-converting Java `Main` from Section 7.6**—do not copy them over into the same project expecting both demos to run together. Run with JDK 17:

~~~bash
mkdir -p out-abi
javac --release 17 -encoding UTF-8 \
    -d out-abi \
    src/main/java/demo/Money.java \
    src/main/java/demo/Invoice.java \
    src/main/java/demo/Main.java
java -cp out-abi demo.Main
~~~

Exact stdout line:

~~~text
Amount=5
~~~

### 18.2. Changing Implementation

Change `Money.add`'s body from:

~~~java
return a + b;
~~~

to:

~~~java
return Math.addExact(a, b);
~~~

For inputs 2 and 3, behavior is still 5; the public method signature did not change. Gradle can recompile only the affected class, leaving consumers un-recompiled when the ABI is unchanged. Note that overflow behavior changed, so **tests remain essential**: compile avoidance does not prove semantic equivalence.

### 18.3. Changing Public API

Changing:

~~~java
public static int add(int a, int b)
~~~

to:

~~~java
public static long add(long a, long b)
~~~

can affect source/binary signatures of consumers. Classes referencing this API may need recompilation, and code may fail to compile if assigning `long` into `int`. This is an example of **needing to widen the set of affected classes**, as it cannot be treated as a purely internal change.

### 18.4. When `JavaCompile` Must Recompile More Broadly

Gradle may have to recompile many classes or the entire source set when:

- Public ABI changes have wide downstream impact.
- An annotation processor does not support incremental processing.
- Certain annotation retention or generated code semantics affect multiple classes.
- Non-source compiler inputs/resources, classpath, or processor path change in ways requiring invalidation.
- Source structure or processor behavior is not fully modeled.
- Constant inlining or compiler-plugin behavior widens dependency analysis.
- A prior compile failure leaves incremental history untrustworthy.
- Custom `executable`/`javaHome`/compiler settings disable certain optimizations.

**Never conclude “every method body edit = strictly one class compiled” across all toolchains.** The compiler decides the set of impacted classes from analysis data, not from the count of files Git reports changed.

## 19. Compilation Avoidance and Multi-project Builds

Consider:

~~~text
:app ---> :library
~~~

`:app` declares:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

If only `:library`'s private implementation changes while keeping its public ABI, Gradle can determine `:app:compileJava` remains `UP-TO-DATE`, because the compile classpath ABI `:app` cares about hasn't changed. However, `:app:test` may still need to run for runtime changes since test dependencies/inputs changed.

If `:library` edits a public method signature/class/interface, downstream compilation may need to re-run. This is **compilation avoidance**, distinct from the demo's custom `InputChanges` task.

### 19.1. `java-library` `api` vs `implementation`

In a library module:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    implementation("org.example:internal-engine:1.0")
    api("org.example:public-contract:1.0")
}
~~~

This is a **structural snippet**; `org.example:*` coordinates are purely illustrative, not guaranteed real libraries. `api` dependencies leak onto consumers' compile APIs; `implementation` stays internal without bloating consumers' compile classpaths needlessly.

Do not use `api` on every dependency “just to be safe,” as it increases coupling and weakens compile avoidance. However, if a public method exposes types from another library, `api` is required for consumers.

### 19.2. What Changes at Runtime Differs from What Changes at Compile Time

A library implementation change can preserve ABI yet alter runtime behavior. Thus:

- `:app:compileJava` may skip.
- `:app:test` may need to run if test runtime classpath changed.
- Organizations must still run appropriate integration/contract tests.
- For critical security fixes, never see compile tasks `UP-TO-DATE` and skip tests.

## 20. Annotation Processing: Isolating and Aggregating

Annotation processors can generate code during `JavaCompile`. Gradle distinguishes two models:

**Isolating processor:** output ties to a single annotated input element with contract-bounded dependencies. When one element changes, its corresponding output can be regenerated.

**Aggregating processor:** an output can depend on a **set of annotated elements**, e.g., a combined registry/index. When one element changes, the processor may need to re-evaluate broadly and regenerate the aggregate output.

**Non-incremental processor:** if a processor declares no incremental contract or violates boundaries, Gradle may have to recompile all involved classes.

Gradle supports the descriptor:

~~~text
META-INF/gradle/incremental.annotation.processors
~~~

with example entries:

~~~text
org.example.IsolatingProcessor,isolating
org.example.RegistryProcessor,aggregating
~~~

These class names **only illustrate the format**, not built-in processors in the demo. Real processors must obey Gradle's incremental annotation processing contract; merely writing the descriptor does not make a processor incrementally safe.

### 20.1. Important Limitations

- Processors should use `Filer` to generate source/resource files so Gradle knows provenance.
- Output files must not be written to arbitrary locations outside the compiler model.
- Processors reading extra config files/resources must declare those inputs to the compile task.
- Certain annotation retention policies can disable incremental processing.
- Compiler tool options/classpath must be modeled accurately.
- Use `--info` to detect which processor triggers full recompilation.

### 20.2. When Aggregate Outputs Make Per-file Updates Wrong

Suppose a task generates `registry.txt` listing all `*.txt` files. Adding or deleting an input alters the aggregate result. Writing only the new input's output without updating the registry leaves an invalid artifact. Either rebuild the registry from current inputs or maintain a safely updatable incremental index. **The decision boundary is the input–output relationship, not merely how many files changed.**

## 21. Differences Among `@Incremental`, `@SkipWhenEmpty`, and `@PathSensitive`

| Annotation | Role | Notes |
| --- | --- | --- |
| `@Incremental` | Marks a file input property as delta-capable | Enables `getFileChanges` |
| `@SkipWhenEmpty` | Empty input file collection/directory can skip task | Also supports querying file changes in incremental tasks |
| `@InputDirectory` | Task has a directory input | Requires appropriate typed property |
| `@InputFiles` | Task has multiple file inputs | Not automatically incremental without delta declaration |
| `@PathSensitive(RELATIVE)` | Compares paths by relative path | Fits when relative path determines output |
| `@PathSensitive(NAME_ONLY)` | Only file name matters | Risk of collisions if two directories share filenames |
| `@PathSensitive(NONE)` | Only content matters | Wrong if rename/path affects output |
| `@PathSensitive(ABSOLUTE)` | Absolute path is significant | Hurts relocation/cache reuse across machines |
| `@Classpath` | File collection under classpath semantics | Fits when entry order/library metadata matter |
| `@CompileClasspath` | Sensitivity by compile ABI | Do not use for arbitrary text files |
| `@OutputDirectory` | Directory actually generated by task | Does not itself provide incremental logic |

**Important:** `@Incremental` **does not write the incremental algorithm for you**. The task action must properly handle `ADDED`/`MODIFIED`/`REMOVED`, non-incremental fallback, and output cleanup.

### 21.1. When to Use `@SkipWhenEmpty`

A task transforming an input folder might not need to run when no files exist. Combining `@SkipWhenEmpty` with the file input property lets Gradle skip appropriately and usually report `NO-SOURCE`. However, verify stale-output semantics when sources become empty: your task must not leave stale artifacts that downstream tasks still consume.

The demo chooses `@Incremental` so file transformations are demonstrated consistently; adding `@SkipWhenEmpty` is unnecessary when the goal is observing the task action handle an empty directory.

## 22. Build Cache: On a Cache Hit, No Incremental Action Runs

A task can carry `@CacheableTask` if:

- Its result is a deterministic function of declared inputs and tool implementation/classpath.
- Outputs are completely declared.
- No hidden side effects must run on every invocation.
- No secrets are written into outputs/cache or read from undeclared environment variables.
- Input normalization/caching works across workspaces.

In the demo, `NormalizeTextTask` is deterministic with `prefix`, input files, UTF-8, and `Locale.ROOT`, so it has `@CacheableTask`.

### 22.1. Scenario with Build Cache

~~~bash
./gradlew normalizeTexts --build-cache --console=plain
./gradlew clean normalizeTexts --build-cache --console=plain
~~~

If the build cache has a result matching the cache key, the second run can display `FROM-CACHE` instead of executing `FULL`. Hits are not guaranteed in every environment: cache state, Gradle version, task implementation, metadata, relocatability, and prior build history all matter.

**Do not misunderstand:** `FROM-CACHE` means the task action does not run; Gradle restores precomputed outputs. It will not print `MODE: INCREMENTAL` or `MODE: FULL` from the action.

### 22.2. `--no-build-cache` When You Want to Observe Changes Directly

If your goal is studying `InputChanges`, passing `--no-build-cache` avoids a cache hit skipping the entire action. However, this flag **does not disable up-to-date checks**. To ensure the action runs even when unchanged, pass `--rerun-tasks`; in that case the task normally runs non-incrementally.

### 22.3. Do Not Use Build Cache to Mask Input Modeling Bugs

If a plugin reads an untracked file and serves stale output from cache, the bug is in the task contract, not “broken Gradle caching” by default. Add annotations for files/parameters and clarify output ownership before recommending clearing global caches.

## 23. Configuration Cache and Dependency Cache Are Completely Different

Three optimizations often conflated:

| Mechanism | What Does It Cache? | Does It Decide Full File Processing? |
| --- | --- | --- |
| Configuration Cache | Task graph / build configuration | Not directly; reduces configuration work |
| Build Cache | Task outputs based on input fingerprints | On cache hit, action does not run |
| Dependency Cache | Libraries/metadata from repositories | Avoids network/re-downloads; does not select file deltas |

Command:

~~~bash
./gradlew normalizeTexts --configuration-cache --no-build-cache
~~~

can use the Configuration Cache while the task itself is still evaluated as `UP-TO-DATE`, `INCREMENTAL`, or `FULL` based on inputs/outputs/history. Configuration Cache-compatible tasks should use typed properties and avoid execution-time `Project` access. The demo task action never calls `project`.

**If a task action directly queries `Project`/`extensions` in the execution phase**, it can break Configuration Cache or fail to track inputs properly. Wire `Provider` into task properties during configuration, then read task property values in the action.

## 24. Task Graph: Don't Run the Whole Repository If Only One Task Is Out-of-date

A Gradle build is a DAG of tasks. Gradle selects tasks based on the command and dependencies. When one task's input changes, Gradle does not need to run every unrelated task.

Suppose:

~~~text
:lib:compileJava ---> :app:compileJava ---> :app:test
        |
        +---> :lib:test
:docs:renderDocs    (unrelated)
~~~

Editing source in `:docs` does not automatically re-run `:app:compileJava` or `:lib:test` if graphs/inputs are independent. Yet when invoking root `build` where many modules are selected, Gradle still evaluates tasks in the requested graph; unaffected ones can be `UP-TO-DATE`/`FROM-CACHE`.

Specifically:

- `dependsOn` lets Gradle schedule producer tasks without meaning producer actions always run.
- Even if a producer is `UP-TO-DATE`, a consumer can still run due to another input.
- When a task changes its output, downstream consumers may be invalidated per fingerprints/caching behavior.
- `mustRunAfter` only orders tasks if both are in the graph; it does not schedule missing tasks.
- `--dry-run` shows the task graph without computing post-execution output contents; do not use it to prove incremental processing.

### 24.1. Task Dependencies Should Follow Data Flow

If a compile task consumes generated sources, wire the generator's output via `TaskProvider`/`SourceDirectorySet` instead of hardcoding `build/generated/...`. That way Gradle knows which producer must run and which output files are inputs. Merely copying a `String` path and adding `mustRunAfter` can cause stale outputs or clean-build failures.

## 25. Anti-patterns That Break Incremental Builds

### Anti-pattern 1 — Omitting Important Inputs

~~~kotlin
tasks.register("bad") {
    outputs.file(layout.buildDirectory.file("result.txt"))
    doLast {
        // Reads a file 'config.txt' not declared as an input.
    }
}
~~~

This is an **anti-pattern snippet**, not a complete runnable task. If `config.txt` changes without Gradle knowing, the task can skip falsely.

### Anti-pattern 2 — Always Deleting Outputs in an Incremental Action

~~~kotlin
// WRONG if run every time, including incremental runs:
outputDir.get().asFile.deleteRecursively()
~~~

If Gradle reports only input `a` changed, outputs for `b`/`c` vanish and aren't regenerated. Never delete all outputs in the incremental branch.

### Anti-pattern 3 — Ignoring `REMOVED`

If input `b` is deleted, output `b` remains forever; Gradle may still report build success while artifacts are wrong. Use `change.normalizedPath` to identify the output to delete.

### Anti-pattern 4 — Using `File.lastModified` or Timestamp Checks Only

Relying manually on modification times fails when timestamp resolution differs, sources are checked out/copied with altered metadata, or input bytes change while timestamps remain unchanged. Gradle file snapshotting/normalization already compares properly; use `InputChanges` instead of rolling a brittle detector.

### Anti-pattern 5 — `@CacheableTask` on Nondeterministic Work

A task using `Instant.now()`, randomness, or HTTP responses without declaring those sources as inputs can serve invalid cache entries. If results are genuinely nondeterministic, do not falsely mark them cacheable or `UP-TO-DATE`.

### Anti-pattern 6 — Two Tasks Writing to the Same Output Directory

Overlapping outputs make ownership ambiguous; parallel execution, invalidation, and caching all risk breaking. Dedicate a separate output directory to each task or use one aggregator producer with a clear contract.

### Anti-pattern 7 — Running Clean Builds Every Time as a “Solution”

`./gradlew clean build` forces many outputs to rebuild, losing incremental/cache benefits. Clean only when you need a fresh state, diagnostics, or explicit CI policy—not by default to avoid understanding task inputs.

### Anti-pattern 8 — Using `--rerun-tasks` to Test Incrementality

`--rerun-tasks` sets `InputChanges.isIncremental` to `false` in the example, preventing observation of delta handling. To observe incrementality, run the task successfully once, then **edit only one file** and run the task normally (optionally with `--no-build-cache`).

### Anti-pattern 9 — Running `gradle -q` and Thinking the Task Didn't Run

`--quiet`/`-q` hides log visibility rather than disabling work. In the demo, `logger.lifecycle` is suppressed at `QUIET` level; to see `MODE` and `ADDED`/`MODIFIED`/`REMOVED`, use `--console=plain` without `-q`.

### Anti-pattern 10 — Using `@PathSensitive.NONE` When Output Depends on Filename

If `a.txt` and `b.txt` produce distinct outputs by relative path, path is an important input. `NONE` causes improper normalization/rename semantics; use `RELATIVE`.

### Anti-pattern 11 — Passing the Wrong File Input Property to `getFileChanges`

`InputChanges.getFileChanges(...)` requires the exact file input property annotated `@Incremental`/`@SkipWhenEmpty`. Do not create a new file collection every time a getter is invoked or query a property untracked by Gradle.

### Anti-pattern 12 — Ignoring Task Input Validation Errors

Wrong task property annotations, missing `@Input`/`@Output`, unsupported annotations, or overlapping outputs can disable `UP-TO-DATE`, Build Cache, and incremental optimizations. Read Gradle task validation messages instead of blindly adding `--rerun-tasks`.

## 26. Symptom-by-Symptom Troubleshooting

| Symptom | Common Cause | Action to Take |
| --- | --- | --- |
| Unchanged task still runs | Incomplete input/output model, modified output, validation issue | `--info`, inspect properties and files |
| Second run doesn't print `MODE` | Task is `UP-TO-DATE` or `FROM-CACHE` | Check task outcome; that is expected behavior |
| Edited one file yet `MODE: FULL` | Scalar input changed, output tampered, history lost | Check `prefix`, outputs, Gradle version, and flags |
| Edited a file yet no event | Input outside declared dir, different path, build cache hit | Check `inputDir`/cache outcome |
| Deleted input yet stale output remains | Task lacks `REMOVED` cleanup | Add mapped output deletion logic |
| Gradle reports missing input directory | `inputs/` not created or wrong path | Create directory/file at right path |
| Changing `-PnormalizePrefix` has no effect | Explicit `set` overrides `convention` or input unwired | Check `prefix.convention` and input model |
| Java `Main` throws `NoSuchFileException` | `normalize` not run, wrong working dir, output deleted | Run Gradle `run` or producer first |
| `run` prints old `NORM` | `normalizeTexts` missing as dependency or stale output | `tasks.named("run").dependsOn(normalizeTexts)` |
| `--rerun-tasks` always `FULL` | Expected semantics | Use delta file changes to test incrementality |
| `clean build` takes too long | Outputs/history deleted | Use regular `build` when `clean` isn't needed |
| `FROM-CACHE` even after output deleted | Build Cache has valid cache hit | Pass `--no-build-cache` if you want to see action |
| `compileJava` recompiles too much | API change, annotation processor, inputs/classpath changed | `--info`, check ABI/processors |
| Dependent project doesn't recompile | ABI unchanged, compilation avoidance | Valid if API kept; tests still needed |
| Tests don't run yet CI is green | `NO-SOURCE`, `SKIPPED`, or tests unscheduled | Check task outcome and test reports |
| Incremental output missing files | Action wiped whole dir or overlapping outputs | Fix ownership/incremental logic |
| Task mangles Unicode/Vietnamese text | Default charset/locale or wrong normalization | Explicitly set UTF-8 and `Locale` |
| Cross-machine cache miss | `ABSOLUTE` path sensitivity, differing toolchain/classpath | Check path normalization and cache keys |
| Configuration Cache errors | Execution-time `Project` access or captured state | Use providers/typed properties |
| False `UP-TO-DATE` after config file edit | Undeclared hidden input | Declare `@InputFile`/`@Input` properly |

### 26.1. Seven-step Debugging Workflow

1. Identify which task is **actually out-of-date**; don't just read “BUILD FAILED.”
2. Run the task with `--info --console=plain`, reading why the task ran or skipped.
3. Pass `--no-build-cache` when inspecting the task action, without deleting all caches by default.
4. Inspect task inputs: file collections/directories, scalar properties, classpaths, normalization.
5. Inspect outputs: file paths, ownership, whether other tasks/processes touch them.
6. For custom incremental tasks, log `isIncremental` and changed files in a test environment.
7. Fix the input/output contract first; re-run a clean baseline, then mutate one variable at a time to verify deltas.

## 27. Java Compilation, Tests, and Generated Code: Dependency-Based Decisions

### 27.1. Editing a Java Method Body

An ABI-preserving implementation edit may let only the owning module recompile affected classes while consumer modules skip compilation. Yet tests must verify behavior and may still re-run because runtime classpath changed.

### 27.2. Changing a Public Signature

Classes using that API must recompile; if signatures are incompatible, `javac` fails. Never use `--rerun-tasks` as a fix for compile errors; fix sources/dependencies.

### 27.3. Editing a Resource File

`processResources` can redo the needed resources; `compileJava` is not automatically invalidated merely because a resource changed (not a compiler input). However, `test`/packaging tasks consuming resources may be affected.

### 27.4. Generated Java Source

If a task generates Java sources, declare its output directory and wire it via `sourceSets.main.java.srcDir(taskProvider)` or an equivalent provider mechanism. Gradle learns the producer must run before compile; copying a `String` path can cause stale outputs.

### 27.5. Tests

Gradle's `Test` task also uses the task-level up-to-date/cache model; if code, classpath, or test config changes, the test task can re-run. Not every framework automatically runs **only changed test methods** simply because the build is incremental. Test execution scope depends on the Gradle `Test` task, test engine, filtering, test distribution, and plugins.

### 27.6. Annotation Processors

If a processor is aggregating or non-incremental, editing one source file can affect many generated files and cause full recompilation. Never remove a processor just to “speed up” builds at the expense of correctness. Use processors supporting incremental contracts, declare resource inputs, and inspect logs.

## 28. When Should You Choose an Incremental Algorithm for a Custom Task?

Not every task needs `InputChanges`. Evaluate:

| Question | If Yes | Design Direction |
| --- | --- | --- |
| Does each input file produce an independent output? | Yes | 1:1 incremental transformer fits well |
| Does deleting an input map clearly to an output? | Yes | `REMOVED` → delete matching output |
| Is output an aggregate of all files? | Yes | Full recompute or proven incremental index/state |
| Does a scalar config affect every output? | Yes | Full run when config changes |
| Does task run an external tool lacking changed-file support? | Yes | Full tool invocation or contracted tool adapter |
| Are inputs/outputs nondeterministic? | Yes | Prioritize correctness, don't cache carelessly |
| Is change detection costlier than the task work? | Yes | Incremental algorithm may not pay off |
| Is risk of stale outputs high? | Yes | Focus on validation and clean baseline tests |
| Does task only copy files? | Yes | Prefer built-in Gradle `Copy`/`Sync` over custom code |
| Does task compile Java? | Yes | Use built-in `JavaCompile`/toolchain; never roll your own |
| Are input files few and task very fast? | Yes | Full recompute may be simpler and more reliable |

**Optimize in the right place:** prefer existing Gradle tasks/plugins with built-in incremental support, writing custom `InputChanges` tasks only when backed by clear performance evidence and output correctness.

## 29. Properly Testing a Custom Incremental Task

A test running a task once and checking outputs is **not enough**. Test the **state sequence**:

1. Clean workspace → `FULL`, all current files produce outputs.
2. Unchanged → `UP-TO-DATE`.
3. Edit one file → `INCREMENTAL`, only corresponding output updates.
4. Add a file → `INCREMENTAL` `ADDED`.
5. Delete a file → `INCREMENTAL` `REMOVED`, old output vanishes.
6. Rename a file → old output vanishes, new-named output appears.
7. Change scalar input → `FULL`, all outputs reflect new parameter.
8. Externally delete/edit an output → `FULL` or cache restore, output accurate.
9. Force `--rerun-tasks` → `FULL`.
10. With Build Cache on/off → identical artifact contents.
11. Run in another clean checkout → equivalent results (if task designed relocatable).
12. Unicode / nested input folders → correct encoding/paths.
13. Task called from shared pipeline → no output conflicts with other tasks.
14. Configuration Cache → no execution-time `project` access.
15. No inputs/sources → handled per policy without leaving stale outputs.

### 29.1. TestKit When Building a Plugin

If a custom task belongs to a binary plugin, Gradle TestKit `GradleRunner` can run a sample build in a temp directory, modifying one file per step and asserting task outcomes, file contents, and deletions. Don't rely solely on console text; file contents + task outcomes are far more reliable.

**Note:** TestKit tests run real Gradle builds, requiring a Gradle distribution, proper plugin classpath, JDK, and valid temp project. To assert exact event counts/orders, design stable logs or write a dedicated contracted test-visible trace; do not assume `FileChange` event order is immutable.

## 30. Practice Exercises and Answers

**Question 1.** Does `UP-TO-DATE` mean the task ran and processed only a few files?  
**Answer:** no. The task action did not run.

**Question 2.** Does `FROM-CACHE` invoke `@TaskAction`?  
**Answer:** no. Gradle restores cached outputs.

**Question 3.** Only `inputs/a.txt` was edited, with valid history/outputs; which mode runs in the demo?  
**Answer:** `INCREMENTAL`, `MODIFIED` event for `a`.

**Question 4.** Input `b` was deleted yet output `b` remains. What is the task missing?  
**Answer:** a `REMOVED` branch deleting the corresponding output.

**Question 5.** File `c` is added; do `a` and `b` need reprocessing?  
**Answer:** no in an independent 1:1 transformer with valid history; only `c`.

**Question 6.** `prefix` is edited while file bytes stay unchanged. Which mode?  
**Answer:** `FULL`, because scalar `@Input` can affect every output.

**Question 7.** If `InputChanges.isIncremental` is false, what type does `getFileChanges` report for current files?  
**Answer:** `ADDED`.

**Question 8.** Gradle version changed making history unusable; can it run incrementally?  
**Answer:** no if Gradle lacks a valid baseline; full.

**Question 9.** Delete `build/normalized/a.txt` and run the task normally; what happens?  
**Answer:** Gradle sees invalid output; full run or cache restore on a hit.

**Question 10.** Does `--rerun-tasks` help run only modified files?  
**Answer:** no. It forces the task to rerun non-incrementally.

**Question 11.** Does `--no-build-cache` disable `UP-TO-DATE`?  
**Answer:** no, it disables only the Build Cache.

**Question 12.** Does `--configuration-cache` replace incremental processing?  
**Answer:** no, it caches configuration/task graph.

**Question 13.** Is `@Incremental` suitable on a `String`?  
**Answer:** no; it is for properly typed file input properties—use `@Input` for scalars.

**Question 14.** Why did the demo use `PathSensitivity.RELATIVE`?  
**Answer:** relative paths govern output mapping, while absolute workspace paths need not be inputs.

**Question 15.** Why mustn't you delete all of `outputDir` in the incremental branch?  
**Answer:** because unchanged inputs do not emit events to be regenerated.

**Question 16.** Can a task with `@OutputDirectory` but without `InputChanges` be `UP-TO-DATE`?  
**Answer:** yes, if inputs/outputs are properly declared and Gradle has history.

**Question 17.** Can a task that only logs stdout without producing outputs use `@CacheableTask` like a file producer?  
**Answer:** usually no; console side effects are not cacheable output artifacts.

**Question 18.** What does the original Java `Main` demo print when `a.txt` is `one` and prefix is `NORM`?  
**Answer:** `NORM: ONE`.

**Question 19.** Do the pure Java 17 commands in the demo execute the custom Gradle task?  
**Answer:** no; they read the already generated output.

**Question 20.** Does changing `Money.add`'s body while keeping its public signature force all consumers to recompile?  
**Answer:** not necessarily; compile avoidance may skip, though tests are still needed.

**Question 21.** Does changing a library method's public return type affect downstream compilation?  
**Answer:** potentially yes; the ABI changed and consumers are affected.

**Question 22.** Does changing a resource file automatically force all Java sources to recompile?  
**Answer:** not by default; depends on task inputs and compiler/processor configuration.

**Question 23.** Can a non-incremental annotation processor cause `JavaCompile` to recompile more broadly?  
**Answer:** yes.

**Question 24.** An aggregating processor generates a single registry for all annotated classes; changing one class may require updating what?  
**Answer:** the aggregate registry output and involved element set, not just one class's file.

**Question 25.** Input file `config.txt` is read by the task without annotation; why is this dangerous?  
**Answer:** Gradle does not know it affects outputs and may falsely skip/cache.

**Question 26.** A task suddenly runs `FULL` even though only one file changed. What check first?  
**Answer:** `--info`, scalar inputs, output tampering, history, Gradle version, and flags.

**Question 27.** Can `--dry-run` prove the task will process `MODIFIED a.txt`?  
**Answer:** no; it neither executes task actions nor produces outputs.

**Question 28.** For transforming very few files very quickly, must you write a custom incremental task?  
**Answer:** no; deterministic full processing or built-in `Copy`/`Sync` can be simpler.

**Question 29.** What is the problem with two tasks writing to the same output directory?  
**Answer:** overlapping outputs, which can break caching/up-to-date/incremental correctness.

**Question 30.** Is `PathSensitivity.NONE` always suitable when renaming source files?  
**Answer:** no if path/name affects output identity; choose normalization per semantics.

**Question 31.** Is `@SkipWhenEmpty` completely identical to `@Incremental`?  
**Answer:** no; it adds empty-input skip semantics, though both support `getFileChanges`.

**Question 32.** Delete an output file with `--build-cache` enabled—are you guaranteed to see `MODE: FULL`?  
**Answer:** no; Gradle can restore `FROM-CACHE`.

**Question 33.** With `-PnormalizePrefix=ALT:`, what will Java `Main` print if `a.txt` is `one updated`?  
**Answer:** `ALT:ONE UPDATED`.

**Question 34.** Changing `a.txt` from `one` to `one updated` while `b` is unchanged: should `b`'s output be rewritten?  
**Answer:** no in a valid incremental run.

**Question 35.** Can a task generating a summary of all inputs update only a single file's individual output?  
**Answer:** no if the aggregate summary depends on the full file set; update the aggregate or do a full recompute.

**Question 36.** Does compilation avoidance mean the Java test suite definitely doesn't need to run?  
**Answer:** no; implementation/runtime behavior can change even when ABI stays unchanged.

## 31. Checklist Before Trusting an Incremental Build

- [ ] Distinguished `UP-TO-DATE`, `FROM-CACHE`, `INCREMENTAL`, and `FULL`?
- [ ] Clarified whether “full” refers to one task or the entire project graph?
- [ ] Scalar inputs, file/directory inputs, classpaths, and outputs fully declared?
- [ ] No hidden config/environment/network inputs affecting results?
- [ ] Custom task has `@Incremental`/`@SkipWhenEmpty` on the right file property?
- [ ] `@TaskAction` accepts `InputChanges` and calls `getFileChanges` on the right property?
- [ ] Task handles `ADDED`, `MODIFIED`, and `REMOVED` completely?
- [ ] Non-incremental branch regenerates all current outputs?
- [ ] Incremental branch does not delete outputs of unchanged inputs?
- [ ] `PathSensitivity` fits filename/path semantics?
- [ ] Outputs have a single task owner without overlapping?
- [ ] `prefix`/format/tool versions declared as proper scalar inputs?
- [ ] Nondeterministic tasks not carelessly marked `@CacheableTask`?
- [ ] Understood that `--no-build-cache` does not disable `UP-TO-DATE`?
- [ ] Not using `--rerun-tasks` to test incremental deltas?
- [ ] Tested baseline → unchanged → edit one file → add/remove/rename?
- [ ] Tested changing scalar input and deleting/editing output to verify full fallback?
- [ ] Distinguished `JavaCompile` incrementality from generic custom tasks?
- [ ] Accounted for public ABI, annotation processors, and runtime behavior?
- [ ] Test/check tasks still properly scheduled as quality gates even when compile is skipped?
- [ ] Task graph and data flow declare producer/consumer dependencies?
- [ ] Incremental output contents asserted rather than merely checking build success?
- [ ] Checked task validation warnings and `--info`?
- [ ] Avoided wiping the entire Gradle User Home just because one task reran?
- [ ] Checked clean workspace/CI, JDK/Gradle Wrapper compatibility?
- [ ] Tests prove incremental outputs remain accurate after deletions and parameter changes?

## 32. Official Documentation

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs, outputs, up-to-date checking, annotations, and validation.
- [Gradle — Advanced Tasks / Incremental Tasks](https://docs.gradle.org/current/userguide/custom_tasks.html): `InputChanges`, `@Incremental`, full fallback, and `ADDED`/`MODIFIED`/`REMOVED`.
- [Gradle — InputChanges API](https://docs.gradle.org/current/javadoc/org/gradle/work/InputChanges.html): `isIncremental`, `getFileChanges`, and semantics.
- [Gradle — Incremental Annotation](https://docs.gradle.org/current/javadoc/org/gradle/work/Incremental.html): declaring incremental file inputs.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task types, annotated inputs/outputs, `@TaskAction`.
- [Gradle — Optimizing Builds](https://docs.gradle.org/current/userguide/gradle_optimizations.html): `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, and incremental builds.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): incremental Java compilation, compilation avoidance, and annotation processing.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): ABI and `api`/`implementation` scopes.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cache keys and task outputs.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration phase optimization, distinct from task execution.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register` and lazy task references.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): file input/output properties, built-in `Copy`/`Sync` tasks.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): task input/output model and avoiding hidden/overlapping outputs.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--rerun-tasks`, `--no-build-cache`, and diagnostic flags.
- [Gradle — Performance](https://docs.gradle.org/current/userguide/performance.html): build optimization strategies and incremental compilation.

**Conclusion:** To decide between partial and full processing, first determine **whether the task runs at all**. If nothing changed, Gradle can skip the task (`UP-TO-DATE`) or retrieve outputs from cache (`FROM-CACHE`). When execution is required, a custom task with `@Incremental` + `InputChanges` can process **only `ADDED`/`MODIFIED`/`REMOVED` files** while history and outputs remain trustworthy. Yet when no baseline exists, a scalar `@Input` changes, an output is tampered with, `--rerun-tasks` is passed, or other invalidation conditions occur, the task must **process all current inputs**. For `JavaCompile`, Gradle additionally applies class dependency/ABI analysis to narrow recompilation scope. **The best optimization is one that never compromises correctness:** declare inputs/outputs accurately, delete stale outputs when inputs are removed, always support full fallback, and test both change scenarios and cache states.
