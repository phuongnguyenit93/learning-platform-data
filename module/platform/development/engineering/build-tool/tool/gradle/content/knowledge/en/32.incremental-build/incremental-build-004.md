# Overlapping Outputs, Undeclared Tasks, and Causes of Losing Incrementality in Gradle

A fast Gradle build is not just due to a fast CPU or `--parallel`; the core factor is that Gradle **knows exactly which work depends on which data and which task owns which outputs**. If a task can prove its inputs, implementation, and outputs have not changed, Gradle can normally skip repeated work (`UP-TO-DATE`). If the task has opted in and is eligible for the build cache, Gradle can even restore outputs from the cache (`FROM-CACHE`) instead of running the action.

Incrementality breaks when a task writes into a directory owned by another task, forgets to declare a file or value affecting output, reads a producer's output via a raw path, executes side effects outside declared outputs, or uses unstable data like current time or network without modeling it. The consequences run in two seemingly opposite directions: **too many re-runs** (slow builds, cache misses) or **failing to re-run when needed** (stale results and broken builds).

This lesson belongs to the **Incremental Build** section of *Build Tool Gradle* and focuses specifically on **“Overlapping outputs, undeclared tasks, and causes of losing incrementality”**. You will learn about Gradle snapshots and task ownership, input/output annotations, overlapping outputs, implicit task dependencies, validation, a **runnable Gradle Kotlin DSL + Java 17 example**, how to reproduce `UP-TO-DATE` and fix bugs, the difference between incremental execution and Build Cache, and CI diagnostic workflows.

## 1. “Incremental Build” Encompasses Three Distinct Mechanisms

| Concept | What Gradle Does | Typical Sign | Key Condition |
| --- | --- | --- | --- |
| **Up-to-date checks** | Skips running task actions because inputs/outputs match last successful execution | `UP-TO-DATE` | Task has declared outputs; inputs/outputs state matches |
| **Build Cache** | Restores stored output from another execution with an equivalent cache key | `FROM-CACHE` | Cache enabled; cacheable task; matching inputs/implementation/output contract |
| **Incremental task action** | Task action still runs but processes only changed files | Usually `EXECUTED`; task-specific logs | Task supports `InputChanges`/incremental input API |

**Important:** up-to-date checks are not synonymous with Build Cache, and an `EXECUTED` task may still perform **incremental processing internally**. Conversely, Gradle may run `JavaCompile` yet the compiler compiles only the affected classes.

Common statuses:

- `UP-TO-DATE`: task action skipped, current outputs are considered valid in place.
- `FROM-CACHE`: outputs retrieved from cache, task action does not run.
- `EXECUTED`: task action ran (may have processed everything or only changes).
- `NO-SOURCE`: task skipped when modeled sources are empty.
- `SKIPPED`: task skipped by another condition, not equivalent to up-to-date.
- `FAILED`: task action or validation failed.

**Do not conclude “incremental build is broken” just because a task does not show `UP-TO-DATE`**: inspect whether the task has actions/outputs, whether `--rerun-tasks` is used, whether an input changed, and whether the task is designed to always run.

## 2. How Does Gradle Decide a Task Can Be Skipped?

A typical task has this model:

~~~text
Declared inputs
  - strings/booleans/numbers
  - files/directories + normalization
  - classpath / compile classpath
  - nested inputs
  - task implementation/logic
         |
         v
     Task action
         |
         v
Declared outputs
  - output file(s)
  - output directory/directories
~~~

Before running a task, Gradle takes **fingerprints** of inputs: contents, normalized paths, property values, and relevant implementation details. After the action completes successfully, Gradle records output state. On the next build, it compares fingerprints and output state. When there are no meaningful changes, the task can be **`UP-TO-DATE`**.

Example: Java source changes ⇒ `compileJava` must update classes; editing only an unrelated Markdown file that `compileJava` did not declare as an input gives that task no reason to re-run solely due to that file changing.

Two fundamental conditions:

1. **All data affecting the result must be in declared inputs**.
2. **All files/directories written as task products must be in declared outputs with clear ownership**.

If you omit (1), the task can return **wrong stale** outputs. If you violate (2), Gradle cannot manage caching, cleanup, and parallel execution reliably.

Official source: [Gradle Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html).

## 3. Why Does Gradle Need to Know Which Task Owns an Output?

Suppose task A produces:

~~~text
build/generated/api/model.json
~~~

Task B produces:

~~~text
build/generated/reports/summary.json
~~~

If A declares output directory **`build/generated`** and B also declares **`build/generated`**, both claim ownership of a shared directory tree. Then:

- Which files were created by A, and which by B?
- If A fetches outputs from the Build Cache, may Gradle delete B's files?
- If B creates a new file while A is snapshotting, does that change belong to A?
- If the two tasks run in parallel, can races or partial files occur?
- When A's input changes while B's does not, which part should cleanup delete?

Gradle cannot answer safely. **Overlapping outputs** can therefore cause **task output caching to be automatically disabled** for involved tasks and make cleanup and parallel execution risky. This is an **ownership and correctness** issue, not just a performance one.

Proper separation:

~~~text
build/generated/api/        <- owned exclusively by task A
build/generated/reports/    <- owned exclusively by task B
build/assembled/            <- Sync/Copy task acting as aggregator
~~~

Here an **aggregator task** receives outputs of A and B as inputs, then writes to a separate destination. Gradle can determine the owner of each output.

### A Nuance to Remember

Gradle Incremental Build docs note that for an `@OutputDirectory`, **some new files added to the directory after the previous run may be ignored during up-to-date checks**, allowing independent tasks to share a tree in legacy cases. Therefore, **do not claim “any overlap guarantees every task is always OUT-OF-DATE”**.

However, this does **not** make overlapping outputs good design. Build Cache docs warn that caching is disabled when output directories overlap, because Gradle cannot guarantee proper detection/restoration of stale outputs. **Up-to-date and Build Cache have different policies and limits.**

Source: [Gradle Build Cache Concepts – The Case Against Overlapping Outputs](https://docs.gradle.org/current/userguide/build_cache_concepts.html).

## 4. Three Common Output Overlap Cases

### Case A — Same File

~~~text
Task generateA -> build/generated/version.txt
Task generateB -> build/generated/version.txt
~~~

This is a direct conflict. If A and B have different inputs, which is the source of truth? Any task run order can overwrite values.

### Case B — Same Output Directory

~~~text
Task generateJava  -> @OutputDirectory build/generated
Task generateKotlin -> @OutputDirectory build/generated
~~~

Even if actual filenames differ, both tasks claim ownership of the directory. Snapshotting, cleanup, and caching can be unsafe. Separate them:

~~~text
build/generated/java/
build/generated/kotlin/
~~~

### Case C — One Directory Covers Another Task's Output File

~~~text
Task generateBundle -> @OutputDirectory build/generated
Task generateManifest -> @OutputFile build/generated/manifest.json
~~~

`generateManifest` writes under the output tree claimed by `generateBundle`. This is also an **overlap**; do not try to fix it by renaming the file while leaving the parent directory covering both.

**Rule:** each output root should have **one clear task owner**. If there are multiple producers, have each write to its own root and use an aggregator with proper dependencies to merge them.

## 5. Anti-pattern: Two `Copy` Tasks with the Same Destination

**Intentionally unsafe** Gradle Kotlin DSL snippet:

~~~kotlin
tasks.register<Copy>("copyA") {
    from("src/data/a")
    into(layout.buildDirectory.dir("generated/shared"))
}

tasks.register<Copy>("copyB") {
    from("src/data/b")
    into(layout.buildDirectory.dir("generated/shared"))
}
~~~

Two `Copy` tasks share the same destination. If B writes `settings.json` and A also writes `settings.json`, the last task wins. Even if they write distinct files, output directory ownership is still broken; do not expect Build Cache to support both as independent outputs.

Do not use `mustRunAfter("copyA")` as a root-cause fix: ordering only reduces one kind of race, **does not establish separate output ownership**, and `mustRunAfter` does not select task A when only B is run.

Fix:

~~~kotlin
val copyA = tasks.register<Sync>("copyA") {
    from("src/data/a")
    into(layout.buildDirectory.dir("generated/a"))
}

val copyB = tasks.register<Sync>("copyB") {
    from("src/data/b")
    into(layout.buildDirectory.dir("generated/b"))
}

tasks.register<Sync>("assembleData") {
    from(copyA)
    from(copyB)
    into(layout.buildDirectory.dir("assembled/data"))
}
~~~

This is a **buildscript snippet** requiring real source directories. `assembleData` has its own destination; `from(copyA)`/`from(copyB)` pass task outputs as inputs to the aggregator and preserve task dependencies.

If A and B have files with the **same relative path**, define an explicit policy when merging: duplicate strategy, renaming, or namespacing by source, never letting results depend on arbitrary ordering.

### How Does `Sync` Differ from `Copy`?

`Sync` keeps the destination mirroring the source file set: it can delete outputs no longer in the input set. It fits a final assembly directory with a single owner. However, **`Sync` is also unsafe if two `Sync` tasks share a destination**. Simply changing task type from `Copy` to `Sync` does not cure output overlap.

## 6. Task Without Declared Inputs: Failing via “Over-skipping”

A task reading a config file:

~~~kotlin
tasks.register("badGenerate") {
    val output = layout.buildDirectory.file("generated/result.txt")
    outputs.file(output)

    doLast {
        val source = file("config/greeting.txt")
        output.get().asFile.apply {
            parentFile.mkdirs()
            writeText(source.readText())
        }
    }
}
~~~

This is a **bug illustration snippet**, not for real builds. The task declared its output, yet **forgot the input `config/greeting.txt`**. If the source file changes on the second run while the task is still judged up-to-date from declared inputs, the output may **retain stale content**.

This is a **false `UP-TO-DATE`** bug: fast by numbers, wrong by output.

Minimal ad-hoc task fix:

~~~kotlin
tasks.register("generateFromFile") {
    val source = layout.projectDirectory.file("config/greeting.txt")
    val destination =
        layout.buildDirectory.file("generated/result.txt")

    inputs.file(source)
        .withPathSensitivity(PathSensitivity.NONE)
    outputs.file(destination)

    doLast {
        val file = destination.get().asFile
        file.parentFile.mkdirs()
        file.writeText(
            source.asFile.readText(Charsets.UTF_8),
            Charsets.UTF_8
        )
    }
}
~~~

This is a **configuration snippet** requiring an existing source file; to compile standalone, add the import:

~~~kotlin
import org.gradle.api.tasks.PathSensitivity
~~~

Declaring `inputs.file(...)` lets Gradle fingerprint file content. `PathSensitivity.NONE` is appropriate when only file **content** determines the result, regardless of basename or absolute path. For an input directory with a relative tree structure, `PathSensitivity.RELATIVE` is usually more accurate.

**Configuration Cache note:** in ad-hoc tasks, avoid calling `Project` APIs like `project.file(...)`, `project.layout`, or `project.providers` inside the **task action**. The safer production approach is a custom task class with typed properties whose action reads only properties (Section 10).

## 7. Task Without Declared Outputs: Failing via “Over-running”

Example:

~~~kotlin
tasks.register("badAlwaysWrite") {
    doLast {
        val file = layout.buildDirectory
            .file("generated/message.txt")
            .get()
            .asFile

        file.parentFile.mkdirs()
        file.writeText("hello")
    }
}
~~~

This is a **bug illustration snippet**. Gradle does not know which outputs the task owns. For a task with an action but no declared outputs or up-to-date predicate, Gradle normally must **re-run** because it has no proof current outputs are still valid.

**Do not infer from this that every output-less lifecycle task runs an action:** many lifecycle tasks like `build`/`check` have no own task actions and may report `UP-TO-DATE`/no-op; they merely coordinate dependencies. What we are discussing is a **task that actually creates files or side effects without declaring results**.

Fixing requires:

- A proper `@OutputFile` or `@OutputDirectory`.
- All `@Input`/`@InputFile` items affecting the output.
- The task action writing only to declared outputs.
- No overlapping writes with other tasks.

If a task has **side effects outside the filesystem** (sending email, deploying a server, publishing a release), do not attach a dummy output file just to get Gradle to show `UP-TO-DATE`. Side effects have different semantics and typically must run when requested, with dedicated idempotency and authorization.

## 8. Undeclared Dependency: Consumer Uses Another Task's File Without Gradle Knowing

A common bug pattern:

~~~text
Producer task -> build/generated/message.txt
Consumer task -> reads build/generated/message.txt
Gradle task graph -> NO edge consumer dependsOn producer
~~~

If the producer hasn't run, the consumer reads a nonexistent file. If they run in parallel, the consumer may read a half-written file or a file from a previous build.

**Intentionally broken** snippet:

~~~kotlin
val generateMessage = tasks.register("generateMessage") {
    // generates build/generated/message.txt
}

tasks.register<Copy>("badUseMessage") {
    from(layout.buildDirectory.file("generated/message.txt"))
    into(layout.buildDirectory.dir("copied"))
}
~~~

`badUseMessage` receives only a **path-based provider** without a producer task relationship. It can lack an inferred dependency. In modern Gradle versions, validation may report:

~~~text
Gradle detected a problem with the following location:
Task ':badUseMessage' uses this output of task ':generateMessage'
without declaring an explicit or implicit dependency.
~~~

This is an **illustrative message format**; exact log wording depends on version and task setup.

### Preferred Fix: Pass `TaskProvider` or Output `Provider` with Provenance

With a producer task having formal outputs:

~~~kotlin
val generateMessage = tasks.register<GenerateMessage>("generateMessage") {
    // destination: RegularFileProperty annotated @OutputFile
}

tasks.register<Copy>("useMessage") {
    from(generateMessage)
    into(layout.buildDirectory.dir("copied"))
}
~~~

`from(generateMessage)` accepts `TaskProvider` as a buildable `FileCollection` source, allowing Gradle to recognize that the **producer task must run first**. On custom task typed properties, you can also use `from(generateMessage.flatMap { it.destination })` to preserve task provenance.

If you extract a raw `File` from `archiveFile.get().asFile` too early and pass it to another task, you can **lose build dependency metadata**. Better to keep the Provider:

~~~kotlin
val builtJar = tasks.named<Jar>("jar")

tasks.register<Copy>("copyJarCorrectly") {
    from(builtJar.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("dist"))
}
~~~

This is a **snippet for a project with a Java `Jar` task**. Passing the `archiveFile` provider preserves the task dependency.

Gradle docs [Validating Plugins — Implicit dependencies](https://docs.gradle.org/current/userguide/validation_problems.html) prefer Providers and task outputs over raw paths.

## 9. Three Easily Confused Task Relationships

| Relationship | Gradle Behavior | Use When |
| --- | --- | --- |
| `dependsOn(task)` | When consumer is selected, producer also runs beforehand | Consumer needs producer's output/work |
| `mustRunAfter(task)` | Enforces ordering **only if both are selected** | Independent tasks that must not run concurrently |
| `shouldRunAfter(task)` | Soft ordering preference, can be ignored to avoid deadlocks | Desired order that is not mandatory |
| `finalizedBy(task)` | Executes finalizer after finalized task per Gradle semantics | Cleanup/teardown of a lifecycle operation |

If task B **needs data produced by task A**, `mustRunAfter(A)` is insufficient: when running only B, A is not automatically selected. Use `dependsOn`, or better, an **input `FileCollection`/`Provider` carrying producer dependency**.

Conversely, do not scatter `dependsOn` between two independent tasks just to force order: it destroys parallelism, adds unnecessary work, and hides architectural problems. Pick the semantically right relationship.

## 10. Runnable Example: Java 17 Using a Resource Generated by a Gradle Task

The example below shows **clear ownership, declared input/output, inferred task dependency**, and how to verify up-to-date behavior. The custom Gradle task class has a typed `Property<String>` + `RegularFileProperty`. The task produces `greeting.txt`, `processResources` copies it onto the Java classpath, and the Java 17 app reads the file and prints the greeting.

### 10.1. Directory Layout

~~~text
incremental-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/app/Main.java
~~~

You need a Gradle Wrapper working with a Java 17 JDK/toolchain. No dependencies from Maven Central are required. If a compatible Gradle runtime/Java 17 is not yet installed or auto-provisioned, prepare it beforehand.

### 10.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "incremental-demo"
~~~

### 10.3. `build.gradle.kts` — Complete File

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

@CacheableTask
abstract class GenerateGreeting : DefaultTask() {

    @get:Input
    abstract val recipient: Property<String>

    @get:OutputFile
    abstract val destination: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = destination.get().asFile
        output.parentFile.mkdirs()
        output.writeText(
            "Hello, " + recipient.get() + "!\n",
            Charsets.UTF_8
        )
    }
}

val generateGreeting =
    tasks.register<GenerateGreeting>("generateGreeting") {
        recipient.set(
            providers.gradleProperty("recipient")
                .orElse("Gradle")
        )

        destination.set(
            layout.buildDirectory.file(
                "generated/greeting/greeting.txt"
            )
        )
    }

tasks.named<ProcessResources>("processResources") {
    // Pass TaskProvider: task output + producer dependency.
    from(generateGreeting)
}
~~~

**Explanation:**

1. `application` provides the Java plugin, `processResources`, `classes`, and `run`.
2. `@CacheableTask` lets the custom task class **opt into the Build Cache**; not every custom task is cacheable by default.
3. `recipient` is `@Input Property<String>`: when `-Precipient` changes, Gradle knows the output must change.
4. `destination` is `@OutputFile RegularFileProperty`: one output file with a clear owner.
5. The task action reads typed inputs and writes solely to the declared output file under `build/generated/greeting/`.
6. `tasks.register` returns a `TaskProvider`, avoiding eager task realization.
7. `processResources.from(generateGreeting)` reads the producer's **formal output**, keeps the implicit dependency, and copies it into `build/resources/main/` — where `processResources` is the owner.
8. The `application` plugin's `run` task uses runtime classes/resources; it normally depends automatically on `classes`/`processResources` via the Java source set model, so you don't need to add `dependsOn("generateGreeting")` manually.

**Why are the two output locations different?**

~~~text
:generateGreeting
    owns build/generated/greeting/greeting.txt

:processResources
    owns build/resources/main/greeting.txt

:run
    consumes runtime classpath containing build/resources/main
~~~

No second task writes directly into `generateGreeting`'s output file. Copying into Java resources is a **consumer task** step with its own destination.

**Note:** `@CacheableTask` fits here only because the action is deterministic, depends solely on `recipient`, and creates a single file. If later the action uses current time, network responses, or undeclared env variables, **you must fix inputs or remove caching**. `@CacheableTask` does not magically “make a task correct.”

### 10.4. `src/main/java/demo/app/Main.java` — Complete File

~~~java
package demo.app;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        try (InputStream in = Main.class.getClassLoader()
                .getResourceAsStream("greeting.txt")) {

            if (in == null) {
                throw new IllegalStateException(
                    "Missing generated resource greeting.txt"
                );
            }

            String message = new String(
                in.readAllBytes(),
                StandardCharsets.UTF_8
            ).stripTrailing();

            System.out.println(message);
        }
    }
}
~~~

Java 17 code using `InputStream.readAllBytes()` and `String.stripTrailing()`, with no external libraries. `getResourceAsStream("greeting.txt")` reads the file from the **Java runtime classpath** after `processResources` copies it into the resources output.

### 10.5. First Run

Linux/macOS:

~~~bash
./gradlew clean run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean run --console=plain
~~~

**Java Stdout**:

~~~text
Hello, Gradle!
~~~

Gradle task logs may include:

~~~text
> Task :generateGreeting
> Task :processResources
> Task :compileJava
> Task :classes
> Task :run
~~~

These are **commonly seen task names**, not an absolute guarantee of print order or status since Gradle scheduling and task graphs can vary. The important relationship is that `generateGreeting` runs before `processResources`, which needs its output.

Expected files:

~~~text
build/generated/greeting/greeting.txt
build/resources/main/greeting.txt
~~~

Both contain:

~~~text
Hello, Gradle!
~~~

### 10.6. Second Run: Checking `UP-TO-DATE`

~~~bash
./gradlew run --console=plain
~~~

With unchanged inputs, outputs, Gradle version, and environment, `generateGreeting` and `processResources` are normally marked **`UP-TO-DATE`**. `compileJava` can also be up-to-date if Java sources have not changed.

The `run` task re-runs the Java application because it is a `JavaExec` task meant to actually execute the program; do not expect it to be `UP-TO-DATE` like a file-generating task.

To measure only the generator:

~~~bash
./gradlew generateGreeting --console=plain
./gradlew generateGreeting --console=plain
~~~

The first run may already be `UP-TO-DATE` if `run` built the output earlier; the second run is **normally `UP-TO-DATE`** if nothing touched files or inputs.

**A task being `UP-TO-DATE` does not prove it has no undeclared-input bugs.** If you forgot to declare a real input, Gradle can falsely conclude “unchanged”; review the contract before trusting the status.

### 10.7. Changing an Input Updates the Output

~~~bash
./gradlew run -Precipient=Team --console=plain
~~~

Java Stdout:

~~~text
Hello, Team!
~~~

Changing `recipient` from `Gradle` to `Team` changes the `@Input` fingerprint. Gradle re-runs `generateGreeting`, then `processResources` picks up the new content, and the application reads the updated resource.

Continue:

~~~bash
./gradlew run -Precipient=Team --console=plain
~~~

With the same `Team` input and intact outputs, the generator is normally `UP-TO-DATE`. Switch back:

~~~bash
./gradlew run -Precipient=Gradle --console=plain
~~~

Java stdout returns to:

~~~text
Hello, Gradle!
~~~

You have just observed **input → task output → downstream resources → runtime behavior** without hard-coding the producer task path in Java code.

### 10.8. Deleting an Output to Verify Missing-Output Detection

Deliberately delete **only the demo file**:

~~~bash
./gradlew clean run --console=plain
~~~

`clean` deletes the entire `build/`, so next time Gradle needs to recreate outputs; the build may pull from Build Cache if enabled and a compatible entry exists. This command does not prove the task is always **EXECUTED**, because `FROM-CACHE` can also happen.

To observe the effect of a missing output specifically, delete `build/generated/greeting/greeting.txt` using your OS tools in the exercise (only that demo file), then run `./gradlew generateGreeting --info`. Gradle will treat the output as no longer valid and **recreate** it unless the cache restores it.

**Never run a broad recursive delete on a real repository** just to test up-to-date checks. Only operate inside the demo or on a confirmed-safe output.

### 10.9. `--rerun-tasks` vs `--build-cache`

~~~bash
./gradlew generateGreeting --rerun-tasks --console=plain
~~~

`--rerun-tasks` requests re-executing task actions, bypassing normal up-to-date checks and build-cache reuse for rerun tasks. It is useful for comparing results of an actual execution, but **not a fix for broken build declarations**.

~~~bash
./gradlew generateGreeting --build-cache --console=plain
~~~

`--build-cache` enables cache usage; since `GenerateGreeting` is marked `@CacheableTask`, Gradle can store/restore outputs if cacheability conditions and fingerprints match. **Do not promise `FROM-CACHE` will appear**: if outputs are already up-to-date, Gradle may skip earlier; if the cache is empty or task class/inputs differ, the task still runs.

**Do not use `--rerun-tasks` to benchmark Build Cache hit rates**, because it intentionally produces results that do not reflect normal reuse.

## 11. Custom Task Code: Which Annotation Is Right?

Gradle task property annotations model the data used by an action:

| Annotation | Common Property Type | Meaning |
| --- | --- | --- |
| `@Input` | `Property<String>`, `Property<Boolean>`, number, enum... | Value affecting result |
| `@InputFile` | `RegularFileProperty` | Single input file; Gradle checks existence/type |
| `@InputFiles` | `ConfigurableFileCollection` | Multiple input files/directories |
| `@InputDirectory` | `DirectoryProperty` | Single input directory |
| `@OutputFile` | `RegularFileProperty` | Single output file owned by task |
| `@OutputDirectory` | `DirectoryProperty` | Single output directory owned by task |
| `@Classpath` | `FileCollection`/classpath | Runtime classpath, order is significant |
| `@CompileClasspath` | `FileCollection`/compile classpath | Normalization reducing rebuilds from private implementation changes |
| `@Nested` | Nested model | Scans annotated properties inside child object |
| `@Internal` | Untracked non-input/non-output property | Use only when truly internal |
| `@Optional` | Input/output property that may be absent | Disables value-required validation when appropriate |
| `@LocalState` | Local state file/directory | Not portable output; handled on cache restore |
| `@Destroys` | Deleted file/directory | Declares destructive work, not a task output in the same sense |

**Do not put `@Input` on a `RegularFileProperty` to “track a file”.** `@Input` treats the file as an opaque value/path and **does not fingerprint file content** as intended. Use `@InputFile` or `@InputFiles` with appropriate path normalization.

**Do not mark a property affecting output as `@Internal`** just to silence a validation warning; Gradle will lack information and can falsely report `UP-TO-DATE`.

With a Kotlin task type:

~~~kotlin
abstract class TransformConfig : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val source: RegularFileProperty

    @get:OutputFile
    abstract val destination: RegularFileProperty
}
~~~

This is a **class snippet**, needing imports for `DefaultTask`, `InputFile`, `OutputFile`, `PathSensitive`, `PathSensitivity`, `RegularFileProperty`, plus an action and registration to execute. Its purpose is to illustrate that **annotations must be attached to getters** in Kotlin (`@get:InputFile`), not placed arbitrarily on a backing field.

## 12. Path Sensitivity and Causes of False Rebuilds

When fingerprinting file inputs, Gradle needs to know **which part of the path affects the result**:

| `PathSensitivity` | When to Use | Note |
| --- | --- | --- |
| `NONE` | Only one file's content matters, location doesn't | Two files with identical contents but different names can be treated as equivalent |
| `RELATIVE` | Input directory tree whose relative paths matter | Suitable for resource directories, template trees |
| `NAME_ONLY` | Only basename and content matter | Less suitable when subdirectories contain identically named files |
| `ABSOLUTE` | Absolute path is genuinely an input to the output | Poor portability across machines/CI workspaces |

For example, a producer reads `src/templates/email/welcome.txt`; if the output depends on the relative path within the template tree, use `RELATIVE` for the directory input. If the producer merely reads a single config file's content, `NONE` reduces false misses when moving projects between workspaces.

For Java classpaths, use `@Classpath` or `@CompileClasspath` instead of plain `@InputFiles` when semantics fit. Gradle has specialized normalization for archives/class entries that can ignore timestamps or private ABI details Java compilation does not need.

**Do not choose `PathSensitivity.NONE` blindly**: if the output includes the source filename or relative directory, omitting the path from the fingerprint causes **false up-to-date** on file renames.

## 13. Missing File Inputs and Consumer/Producer Dependencies

A task declaring:

~~~kotlin
@get:InputFile
abstract val inputFile: RegularFileProperty
~~~

usually requires **a file that actually exists before the action runs**. If the file is created by another task, set the property using the **producer's output Provider**.

Setup snippet example:

~~~kotlin
val producer = tasks.named<GenerateGreeting>("generateGreeting")

tasks.register<SomeConsumer>("consumeGreeting") {
    sourceFile.set(producer.flatMap { it.destination })
}
~~~

This is an **illustrative snippet**; `SomeConsumer` must be a custom task type with `sourceFile: RegularFileProperty` annotated `@InputFile`. Crucially, `flatMap { it.destination }` preserves provenance so Gradle can infer the producer dependency.

Do not replace it with:

~~~kotlin
// Broken design:
sourceFile.set(
    layout.buildDirectory.file("generated/greeting/greeting.txt")
)
~~~

if Gradle does not know which task creates that file. It can report **implicit dependency** validation errors, **input file doesn't exist**, or silently read a stale file in an insufficiently validated build.

### `@Optional` Is Not a Way to Bypass a Broken Task Graph

If a file is **truly optional**, you can use `@Optional`/`@InputFiles` per the appropriate API. However, if a file is **required** and produced by a producer, marking it optional to stop the build from failing hides the missing producer dependency. Fix the graph.

## 14. `@CacheableTask`: Add Only Once Output Is Deterministic

Custom task types are **not cacheable by default**. `@CacheableTask` is an author's pledge that outputs are portable and determined solely by declared inputs, implementation, and Gradle-modeled factors.

When appropriate:

~~~kotlin
@CacheableTask
abstract class GenerateReport : DefaultTask() {
    @get:Input
    abstract val reportTitle: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(reportTitle.get(), Charsets.UTF_8)
    }
}
~~~

This is a **class snippet**; it lacks imports/registration to run standalone. The task reads only `reportTitle` and writes a single output file.

Do not make a task cacheable if it depends without modeling on:

- System time/current date.
- Undeclared random number seeds.
- Mutable external HTTP/DB responses.
- Machine-dependent absolute paths written into outputs.
- Untracked environment variables, locale/timezone/JDK, or tool versions affecting results.
- Files in shared directories arbitrarily modified by other tasks.
- Secrets/tokens embedded in artifacts at risk of being saved to a remote Build Cache.

If the purpose is only to log on every run or deploy/push a release, it may be a **side-effect task** needing different semantics; do not cache it via a fake marker file.

## 15. Overly Broad Output Directory: Unreliable Caching and Cleanup

Suppose a codegen task declares:

~~~kotlin
@get:OutputDirectory
abstract val outputRoot: DirectoryProperty
~~~

and sets:

~~~kotlin
outputRoot.set(layout.buildDirectory)
~~~

This is a **bad configuration** because the task claims ownership of the **entire `build/`** — where `JavaCompile`, `test`, `jar`, reports, and many other tasks also write outputs. Gradle cannot distinguish ownership safely.

Constrain it:

~~~kotlin
outputRoot.set(
    layout.buildDirectory.dir("generated/schema-codegen")
)
~~~

Each producer gets its own output namespace; consumer tasks declare file inputs/providers instead of reading a shared root.

Never use the project root or `src/main/java` as a codegen output root: those are source directories managed by developers and VCS. Gradle `clean`, generators, and IDEs can overwrite or delete real sources. For generated Java sources, use a path inside `build/generated/sources/...` and register the generated source directory using a `TaskProvider` so the compile task knows its producer dependency.

## 16. When Multiple Generated Files Need to Be Merged

A clean structure:

~~~text
:generateOpenApi
    output -> build/generated/openapi/

:generateProtobuf
    output -> build/generated/protobuf/

:assembleGenerated
    inputs <- both task outputs
    output -> build/assembled/generated/
~~~

Kotlin DSL snippet:

~~~kotlin
val openApi = tasks.register<Sync>("generateOpenApi") {
    from("src/spec/openapi")
    into(layout.buildDirectory.dir("generated/openapi"))
}

val protobuf = tasks.register<Sync>("generateProtobuf") {
    from("src/spec/protobuf")
    into(layout.buildDirectory.dir("generated/protobuf"))
}

tasks.register<Sync>("assembleGenerated") {
    from(openApi)
    from(protobuf)
    into(layout.buildDirectory.dir("assembled/generated"))
}
~~~

This snippet illustrates directory ownership and dependencies; it **does not actually run OpenAPI/Protobuf compilers**. If using real codegen plugins, let each plugin's compiler/codegen task write to its own output and pass typed output Providers to the aggregator.

Avoid colliding relative paths: add `into("openapi")`/`into("protobuf")` inside each `from(...)` `CopySpec` if namespacing is needed, or configure a duplicate policy. **Do not let one file type arbitrarily overwrite another.**

### Regarding “One Output Directory Has One Task Owner”

This is a **best practice and favorable condition for caching**, not a claim that Gradle always fails immediately when output directories overlap. Some legacy builds still run, yet Gradle Build Cache and cleanup cannot offer strong guarantees as with discrete outputs. Preserve correctness before enabling parallel/cache features.

## 17. Undeclared Tasks/Operations: Gradle Cannot Fingerprint What It Cannot See

The phrase “undeclared tasks/operations” in this lesson covers **two distinct error classes**:

1. **The task exists, yet its I/O is undeclared**: the action reads files, environment, or network, or writes outputs outside `@OutputFile`/`@OutputDirectory`. These are **undeclared inputs/outputs**.
2. **Task A creates a resource and Task B uses it, yet the build graph declares no dependency**. This is an **implicit/undeclared task dependency**.

Do not confuse this with a task not being registered in the build script at all. If you type `./gradlew nonexistent` and get “task not found,” that is a **task registration/selection error**, not an incremental-build modeling error.

### Side Effects Outside Outputs

Suppose a task action uses:

~~~kotlin
doLast {
    val token = System.getenv("BUILD_TOKEN")
    // Call an external API with the token.
}
~~~

This is an **illustrative snippet missing API logic**, not a full runnable example. If the task also generates an output file depending on the remote response yet the remote state is not a declared input, cached/up-to-date decisions can be wrong.

Do not place the token into `@Input` and let it be sent to a remote cache: secrets can leak via metadata, logs, cache keys, or artifacts depending on how the task works. For external deployment tasks, design an explicit side-effect task and choose cache/up-to-date markers properly rather than pretending it is deterministic.

## 18. Gradle Validation: Which Errors Disable Optimization?

Gradle validates property annotations and the task graph. Examples:

- `@Input` applied to a file property instead of `@InputFile`.
- Required input property has no value.
- Input path points to a directory yet is declared `@InputFile`.
- Consumer uses a producer's output without a task dependency.
- Task cannot write to an output path (unwritable file/directory).
- Task properties lack proper annotations in a custom task type.
- Task uses an annotation on the wrong type or places it on a setter/backing field instead of the getter.
- Unknown task implementation type / unsupported cacheable property.

Gradle may print **validation problems** in the console/report and fail the build. Not every validation warning fails the build immediately across all Gradle versions; however, Gradle docs state that tasks with validation problems may have **important optimizations disabled**: no up-to-date checks, no Build Cache, and no safe parallel/incremental execution.

For custom plugins/task types in a Gradle plugin build, run:

~~~bash
./gradlew validatePlugins
~~~

`validatePlugins` is provided by plugin development tooling. It is a **command for plugin projects applying `java-gradle-plugin`**; not every Java project has that task.

Source: [Gradle — Validating Plugins](https://docs.gradle.org/current/userguide/validation_problems.html).

## 19. Gradle Up-to-date Validation Does Not Replace Data Correctness Tests

Suppose a test checks only that a task has status `UP-TO-DATE` after two runs. That is **not enough** to prove the task is declared accurately.

You need at least four scenarios:

1. **Cold build**: task creates the right output.
2. **No-change build**: task is skipped properly, output stays right.
3. **Relevant input changed**: task re-runs and output reflects the new input.
4. **Relevant output deleted/tampered**: task recreates/restores output instead of continuing to use a bad file.

If using Build Cache:

5. **Restore from cache in a clean workspace**: restored output has equivalent content, with no absolute paths or machine-specific artifacts outside the contract.
6. **Parallel/concurrent runs**: no overlap or races with other tasks.
7. **Incremental input changes**: modify only necessary sources and check corresponding outputs.
8. **CI clean checkout**: no reliance on leftover files from a previous build.

Seeing `UP-TO-DATE` while the generated file holds wrong data **can be a worse bug than the task always running**.

## 20. Difference Between Content Snapshots and Timestamps

Gradle uses fingerprints accounting for file paths, file contents, and appropriate metadata. Depending on the filesystem watcher, cache state, and input type, Gradle may use metadata like `size`/`lastModified` to avoid re-hashing when reliable; real source changes must still be detected per Gradle's file snapshot mechanism.

Therefore, avoid:

- Changing file content and trying to “preserve size/timestamp” to test a case unrepresentative of normal workflows.
- Writing outputs via an external tool outside Gradle and assuming every up-to-date check is guaranteed to catch it.
- Attaching an overly broad source directory like the entire repository to every task's inputs, causing `README`/`.git` edits to trigger pointless regenerations.
- Relying manually on file modification times alone to judge build correctness.

**Input snapshots must reflect true semantic dependencies.** A task generating JSON from a schema and template needs only to declare the schema/template files and options, not the entire `projectDir`.

## 21. Gradle File System Watching and Continuous Build

Gradle Virtual File System (VFS) retention can reuse file snapshots across builds and watch changes to reduce I/O overhead. Continuous build:

~~~bash
./gradlew compileJava --continuous
~~~

lets Gradle watch for changes **within declared inputs** and re-run the task graph upon matching events. If a custom task **fails to declare a source file** that its action silently reads, VFS/continuous build has no contract to know that file should trigger work.

However, VFS watching is not synonymous with task output caching; and `--continuous` does not “fix” missing task dependencies or overlapping outputs. It responds well only when task models are already sound.

## 22. Cache Misses from Overly Broad Inputs/Implementation

Some tasks are **data-correct** yet constantly `OUT-OF-DATE` due to unreasonable input declarations:

~~~kotlin
// Anti-pattern snippet:
inputs.dir(layout.projectDirectory)
~~~

If a task needs only `src/templates` yet watches the whole root project, edits to `README.md`, `build.gradle.kts`, or generated directories change the fingerprint, even creating a feedback loop if the output sits inside the input tree.

Fix:

~~~kotlin
inputs.dir(layout.projectDirectory.dir("src/templates"))
    .withPathSensitivity(PathSensitivity.RELATIVE)
~~~

This is a **snippet for an ad-hoc task** reading a template directory without writing outputs into that same folder. If real inputs come from multiple sources, declare each separate source with the right type and normalization; never trim real inputs just to make cache hits look nice.

### Feedback Loop: Output Inside Input Directory

~~~text
Task input  -> project root
Task output -> project root/build/generated/data.json
~~~

Every time the task runs, it can alter the input snapshot for the next run. That is one reason a task never becomes up-to-date.

Prevent this by:
- Keeping inputs strictly to needed source files, e.g., `src/templates`.
- Writing outputs only into `build/generated/my-task`.
- Never placing generated outputs inside the task's own input tree.
- Never adding all Gradle output caches into task inputs.

## 23. Nondeterministic Outputs: Same Input, Different Result

A task generating output:

~~~kotlin
// Anti-pattern snippet:
val line = "Built at " + java.time.Instant.now().toString()
~~~

If the output genuinely contains build time, time **must be modeled as a changing input** or the task **must not be treated as deterministically cacheable/up-to-date**. The same applies to:

- `UUID.randomUUID()` per run.
- Absolute workspace path embedded in the file.
- Machine hostname/username.
- Unversioned/unhashed HTTP responses.
- Unstable file iteration order.
- ZIP/TAR timestamps/order not normalized properly for the Gradle version.
- Toolchain versions/locale affecting output without being tracked.

**Do not simply add `@CacheableTask` and expect Gradle to auto-detect output nondeterminism.** Build Cache assumes identical cache key ⇒ equivalent outputs. If the author breaks that contract, the cache can amplify bugs from one machine to another.

Gradle 9.x has better defaults for reproducible archives than older versions; for older Wrappers or custom archive tasks, check `isPreserveFileTimestamps`/`isReproducibleFileOrder` per docs and test actual bytes rather than guessing.

## 24. Build Cache and Remote Cache Do Not Fix a Broken Input/Output Model

When a task is cacheable, Gradle Build Cache can:
- Store outputs after execution.
- Restore outputs in another workspace if implementation/inputs match.
- Allow CI and developers to reuse identical artifacts.

However, if a task omits inputs, the cache key does not change when hidden inputs change; a **wrong** result can be reused across many machines. If tasks have overlapping outputs, Gradle may **refuse to cache** due to missing clear ownership.

**Right order:**
1. Correctness and deterministic outputs.
2. Fully declared inputs/outputs/dependency graph.
3. Passing up-to-date checks and changed-input tests.
4. Reviewing task type cacheability and opting in appropriately.
5. Local Build Cache.
6. Remote Build Cache / CI sharing.

Do not turn on a remote cache to “compensate” for a task that always runs; it only helps when the task is genuinely safe and cacheable.

## 25. Debugging with `--info` and Task Outcomes

Command:

~~~bash
./gradlew generateGreeting --info --console=plain
~~~

Gradle can provide reasons why a task is not up-to-date, e.g., along these lines:

~~~text
Task has not declared any outputs
Value of input property ... has changed
Output property ... file has been removed
Task output caching is disabled
~~~

These are **illustrative message shapes**, not guaranteed word-for-word across every version. Read the **reason** rather than just counting executed tasks.

Diagnostic questions:

- Are outputs declared yet?
- Which input/property changed?
- Which output was written/deleted by another task?
- Did the buildscript/plugin/task implementation change?
- Was `--rerun-tasks` or prior cleanup executed?
- Does the task meet `@CacheableTask` and `--build-cache` conditions?
- Are there overlapping output warnings or validation problems?
- Does the task take input from a raw file path instead of a producer Provider?
- Are there non-file side effects or nondeterministic data?

### Comparing Two Runs Under Identical Conditions

~~~bash
./gradlew clean generateGreeting --console=plain
./gradlew generateGreeting --console=plain
~~~

If the second run is still `EXECUTED`, use `--info` and inspect inputs/outputs. With Build Cache enabled, the first run may be `FROM-CACHE` if an entry exists; to measure only the up-to-date mechanism, disable cache during the experiment:

~~~bash
./gradlew generateGreeting --no-build-cache --console=plain
./gradlew generateGreeting --no-build-cache --console=plain
~~~

A task action that only logs or has no outputs may be designed to run every time; do not force every task to be `UP-TO-DATE`.

## 26. Reporting Build Cache Misses

Gradle has dedicated docs on [Build Cache Debugging](https://docs.gradle.org/current/userguide/build_cache_debugging.html) and [Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html). Inspect task input comparisons via Build Scan or Develocity when permitted by your project to distinguish:

- Task implementation hash changed.
- Classpath changed.
- Declared input value changed.
- Inadequate file path normalization.
- Output is overlapping.
- Task caching disabled by default or by reason.
- Non-relocatable outputs.
- Cache key differs between CI and local due to OS/JDK/tooling.
- Task validation failed.

**A non-cacheable task that is still `UP-TO-DATE` normally** is a valid scenario. Before trying to make a `Copy` task cacheable, remember that simple copying is often cheaper than I/O/caching overhead and Gradle's built-in tasks have type-specific cacheability policies.

## 27. Configuration Cache Is Not Build Cache

A common mistake is thinking:

~~~bash
./gradlew help --configuration-cache
~~~

will give every task cached outputs. **Configuration Cache** saves/reuses the **build's configuration result**, not task output files.

| Feature | What Does It Optimize? |
| --- | --- |
| **Configuration Cache** | Skips much of project configuration/Gradle task graph construction on later builds |
| **Build Cache** | Restores task output files when cache keys match |
| **Up-to-date checks** | Skips task action when local inputs/outputs remain valid |
| **Incremental processing** | Processes only file changes inside the task action |

A custom task can be **`UP-TO-DATE`** yet **incompatible with Configuration Cache**, e.g., if its action calls `project.file(...)` or reads the `Project` model at execution time. Conversely, a task can be Configuration Cache-compatible yet uncacheable or always executed because it is a side-effect task.

In the `GenerateGreeting` demo, the action reads only typed properties and writes the declared file without calling `Project` APIs; this design is far friendlier to Configuration Cache than ad-hoc `doLast { project.file(...) }`.

## 28. Parallelism and Output Overlap

In a multi-project build:

~~~bash
./gradlew build --parallel --max-workers=4
~~~

Gradle can run independent tasks concurrently. If they have overlapping output directories, filesystem races can cause:

- Files deleted while another task is reading them.
- Artifacts containing mismatched data from two tasks.
- Unstable/incomplete generated code.
- Flaky CI failures appearing only under multiple workers.
- Unpredictable runtime due to lock contention.

**Do not fix this by turning off parallelism permanently when outputs can be separated.** Reducing concurrency can temporarily help reproduce bugs or stabilize CI, yet the ownership issue still impairs caching and cleanup.

If a resource cannot be split and **is inherently not a task output** (an external DB, service, or device), you need a Build Service/task-level coordination or proper resource isolation; never pretend an output marker file is a resource lock.

## 29. Duplicate Outputs Within a Single Task Also Need a Policy

A `Copy`/`Sync` task can receive multiple sources sharing a relative path:

~~~text
sourceA/config.json
sourceB/config.json
=> destination/config.json
~~~

This is **not** overlapping outputs between two **tasks** (since only one task owns the destination), yet it is still an internal conflict during assembly. Gradle provides `duplicatesStrategy` and per-`CopySpec` configurations.

Options:
- Reject duplicates when they indicate a bug.
- Rename source files before copying.
- Place each source in its own subdirectory.
- Pick an explicit override policy when that is the desired product behavior.

**Do not assume merging two producers into one `Sync` task is enough if `Sync` itself overwrites identically named files without a policy.**

## 30. `@SkipWhenEmpty` and `@Incremental`

For a custom task processing a collection of files:

~~~kotlin
@get:InputFiles
@get:SkipWhenEmpty
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sources: ConfigurableFileCollection
~~~

This is a **Kotlin task property snippet** needing full imports/class declarations. `@SkipWhenEmpty` lets Gradle skip the task when all relevant source files are empty and provides corresponding incremental input semantics.

If a task needs to know each added/modified/removed file, design `@Incremental`/`@SkipWhenEmpty` with `InputChanges`:

~~~kotlin
@TaskAction
fun process(changes: InputChanges) {
    for (change in changes.getFileChanges(sources)) {
        // Handle ADDED / MODIFIED / REMOVED via FileChange.
    }
}
~~~

This is an **API illustration snippet**, not a runnable task without source property, imports, and output handling. Crucially, an **incremental task action** differs from `UP-TO-DATE`: a task can run while processing a subset smaller than the entire input set.

If a task writes outputs into the same directory serving as `sources`, tracking changed files easily turns into a self-triggering loop. Separate input and output roots.

## 31. `JavaCompile` and Annotation Processing Can Break Incrementality

For Java, `JavaCompile` is a specialized task with Gradle's incremental compilation mechanisms. Common reasons more classes recompile than expected:

- **Public ABI** changes affecting many downstream classes.
- Annotation processors or processor metadata not supporting incremental processing.
- Compiler options or Java toolchain changes.
- Misconfigured annotation processor classpath / mixing processor implementation with compile classpath.
- A generated source written/touched by multiple tasks.
- Overly broad buildscript or Java compile task inputs.

For generated code, plugins/processors should let Gradle understand generated sources and task dependencies, never letting two generators write into the same `build/generated/sources`. If combining is unavoidable, use dedicated output roots and an aggregation step.

**Do not claim “editing one Java source always compiles strictly one file.”** Java compilation must account for the dependency graph, ABI, and annotation processing semantics; Gradle may recompile more to ensure correctness.

## 32. Do Not Abuse `outputs.upToDateWhen`

Some tutorials show:

~~~kotlin
tasks.named("someTask") {
    outputs.upToDateWhen { false }
}
~~~

This snippet deliberately disables up-to-date reuse for the task. It can be helpful in a very narrow debugging session, yet it solves none of:

- Missing inputs.
- Missing output ownership.
- Implicit dependencies.
- Nondeterministic actions.
- Overlapping outputs.
- Cache safety.

If every task has `upToDateWhen { false }`, slow builds are guaranteed. Remove the hook once debugging finishes and return to a proper input/output model. Gradle docs also advise against using custom up-to-date logic as a substitute for accurate declarations.

## 33. Categorizing Causes by Symptom

| Symptom | Possible Cause | Verification |
| --- | --- | --- |
| Task always `EXECUTED` | No outputs / outputs change every run | `--info`, inspect annotations |
| Task `UP-TO-DATE` yet stale file | Missing input, task reads hidden source | Change a relevant input and compare output |
| `FROM-CACHE` returns wrong output | Cacheable task missing input or nondeterministic | Inspect cache key/task implementation/inputs |
| Cache disabled due to overlapping outputs | Two tasks claim same root/file | Audit output paths and separate |
| `No matching input file`/input missing | Consumer lacks producer dependency | Pass `TaskProvider`/output `Provider` |
| Implicit dependency validation error | Consumer reads raw output path of another task | `from(producerTask)` or `flatMap` output |
| Heavy task reruns on `README` edit | Input dir too broad | Narrow from project root to relevant source dir |
| Generator reruns right after itself | Output resides inside input tree | Separate roots |
| `Copy`/`Sync` flaky results | Multiple writers/duplicate relative paths | One owner per destination, duplicate policy |
| `--parallel` makes CI flaky | Output races/shared resources | Separate task outputs; limit concurrency if needed |
| Gradle plugin `validatePlugins` fails | Wrong annotations/types on task properties | Fix task class metadata |
| Changing Java version rebuilds many tasks | Toolchain/ABI/compiler inputs changed | Check `javaToolchains` and compile report |
| Build Cache empty | No cached entry yet or task uncacheable | `--build-cache`, task type/annotations |
| `run` always runs | `JavaExec` app is side-effecting/has no persistent output contract | Not necessarily a bug |
| `clean` prevents `UP-TO-DATE` | Outputs were just deleted | Do not run `clean` between reuse measurements |
| Remote CI cache misses | Differing fingerprints or caching policy | Gradle Build Cache debugging/input comparison |

**Symptoms are only initial hypotheses.** You must inspect actual task inputs/outputs and logs to diagnose the exact root cause.

## 34. Checklist for Reviewing a New Task in a Pull Request

1. **Read task implementation**: which values/files does the action read? Which files does it write?
2. **Cross-check annotations**: is all output-affecting data declared? Is any `@Internal` wrong?
3. **Check output ownership**: does another task declare a directory covering the same location?
4. **Check path sensitivity**: are absolute paths truly required?
5. **Trace producer dependencies**: which task creates each input file? Is there a `TaskProvider`/`Provider` link?
6. **Do not cache side effects**: deployment, remote mutations, or secrets need separate policies.
7. **Run clean build**: are output bytes/contents right?
8. **Re-run unchanged**: is it properly `UP-TO-DATE`?
9. **Change one relevant input**: does the task re-execute and update output properly?
10. **Change unrelated input**: does the task stay `UP-TO-DATE` when contract permits?
11. **Delete output**: does the task recreate/restore it properly?
12. **Test Build Cache**: only after confirming task is deterministic and cacheable.
13. **Test `--parallel`**: no races/shared output roots.
14. **Test Configuration Cache**: task actions do not touch `Project`/Gradle model in wrong phase.
15. **Run validation**: `validatePlugins` for plugin task types; inspect problem reports if Gradle raises them.
16. **Run in clean CI workspace**: no reliance on leftover local files.

### Checks to Include in Automated Tests

For custom Gradle plugins, use **Gradle TestKit** to run a fixture build, asserting `TaskOutcome.UP_TO_DATE` after an unchanged run, `SUCCESS` when an input changes, exact output bytes, and producer dependencies in the task graph. The **missing output + cache enabled** case can yield `FROM_CACHE`; fixture tests should distinguish expected outcomes per condition.

`GradleRunner`/TestKit turns these checks into regression tests, though the test fixture must be fully constructed (settings/build scripts, source files) rather than just asserting log text that varies by Gradle version.

## 35. Self-check Exercises

**Question 1.** A task has valid `@Input` and `@OutputFile`, and the second run shows `UP-TO-DATE`. Does that mean Build Cache worked?

**Answer:** No. Up-to-date is a local state, whereas Build Cache is a separate mechanism for storing/restoring outputs. A task can be up-to-date without being cacheable.

**Question 2.** Two tasks both declare `@OutputDirectory build/generated` yet create differently named files. Is this safe for remote caching?

**Answer:** No. Overlapping ownership can disable output caching and cause cleanup/parallelism problems. Separate output directories.

**Question 3.** A task reads `config/greeting.txt` without declaring it as an input. What can happen?

**Answer:** False `UP-TO-DATE` when the config changes without Gradle knowing; stale/wrong output.

**Question 4.** A task generates a file yet omits `@OutputFile`. What typically happens?

**Answer:** The task action lacks an output contract for up-to-date checks; it typically re-runs and cannot be cached as desired.

**Question 5.** Is `mustRunAfter` equivalent to `dependsOn`?

**Answer:** No. `mustRunAfter` only orders tasks when both are selected; `dependsOn` requires the producer to run whenever the consumer runs.

**Question 6.** Why is `from(taskProvider)` better than `from(file("build/generated/x.txt"))`?

**Answer:** It preserves output provenance so Gradle can infer the producer task dependency.

**Question 7.** If outputs overlap, is the task guaranteed to never be `UP-TO-DATE`?

**Answer:** No. Gradle has subtler rules for checking output directories. Still, output caching and ownership suffer severely, so it must be fixed.

**Question 8.** Does `--rerun-tasks` fix missing inputs?

**Answer:** No. It forces actions to run again, temporarily masking stale outputs for one run, while the build model remains broken.

**Question 9.** Why does `run` re-execute in the Java demo while `generateGreeting` is `UP-TO-DATE`?

**Answer:** `run` executes the application rather than producing a persistent output to skip like a generator. The two task types have different semantics.

**Question 10.** Is `@CacheableTask` enough to safely cache a task writing timestamps or HTTP responses?

**Answer:** No. You need all output-affecting inputs declared, deterministic behavior, and proper secrets/cache policies.

**Question 11.** If the project root is declared as an input directory while outputs live in `build/`, what is the risk?

**Answer:** Outputs sit inside the input tree, potentially causing self-invalidation or overly broad rebuilds when files change.

**Question 12.** Does applying `@Input` to a `RegularFileProperty` properly fingerprint file content?

**Answer:** No. Use `@InputFile`/`@InputFiles` and appropriate path sensitivity.

**Question 13.** Why doesn't `Sync` fix overlap if two `Sync` tasks share a destination?

**Answer:** Both tasks still share ownership of the output root. You need one `Sync` aggregator and separate producer destinations.

**Question 14.** How do Gradle Configuration Cache and Build Cache differ?

**Answer:** Configuration Cache reuses configuration/task graph; Build Cache reuses task outputs. Up-to-date checks are local skips.

**Question 15.** After editing custom task code, even if declared inputs haven't changed, can the task re-run?

**Answer:** Yes. Task implementation/action code participates in determining correctness/caching; implementation changes can invalidate it.

**Question 16.** If `processResources` needs a file generated by `generateGreeting`, must `dependsOn` be added manually?

**Answer:** Not when `from(generateGreeting)` properly uses `TaskProvider` outputs: Gradle preserves the inferred dependency. If only a raw path was used, fix the wiring to preserve provenance.

## 36. Checklist Before Enabling Build Cache/Parallel in CI

- [ ] Every output-producing task has a proper `@OutputFile`/`@OutputDirectory`.
- [ ] No two tasks declare overlapping output roots.
- [ ] Tasks do not write files outside declared outputs.
- [ ] All files/values altering outputs are declared inputs.
- [ ] File input annotations match types and path sensitivity matches semantics.
- [ ] No `Project` API access inside task actions breaking Configuration Cache.
- [ ] Consumer files link to producer `TaskProvider`/output `Provider`.
- [ ] `mustRunAfter` is not used in place of data dependencies.
- [ ] Producer tasks own separate output roots; aggregators have their own destinations.
- [ ] Duplicate relative paths have explicit policies when merging outputs.
- [ ] No output path resides inside an input tree.
- [ ] Outputs do not depend on time/randomness/network outside declared inputs.
- [ ] `@CacheableTask` is enabled only when outputs are deterministic and safe.
- [ ] Side-effect tasks (deploy/publish/email) do not fake cacheable markers.
- [ ] Cold/no-change/changed-input/missing-output tests are executed.
- [ ] `UP-TO-DATE`, `FROM-CACHE`, `EXECUTED`, and `NO-SOURCE` are distinguished.
- [ ] `--rerun-tasks` is only a diagnostic, not a “fix.”
- [ ] Build scans/`--info` do not leak secrets or internal artifacts when shared.
- [ ] Gradle plugin task types undergo validation.
- [ ] Clean CI workspaces and parallel runs do not contend over outputs.

## 37. Official References

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): input/output snapshots, annotations, up-to-date, inferred dependencies, output directory handling.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): overlapping outputs, task ownership, cache behavior, and relocation.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): overlapping outputs and nondeterministic task outputs.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheable task types, Build Cache operation, `@CacheableTask`.
- [Gradle — Build Cache Debugging](https://docs.gradle.org/current/userguide/build_cache_debugging.html): comparing task inputs, diagnosing cache misses.
- [Gradle — Validating Plugins](https://docs.gradle.org/current/userguide/validation_problems.html): incorrect input annotations, implicit task dependencies, runtime validation, missing inputs.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, `finalizedBy`, and task selection.
- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `TaskProvider`, lazy configuration.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): path sensitivity, typed properties, and task correctness.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): differences from Build Cache, task action constraints, and configuration reuse.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests of custom Gradle plugins/tasks.
