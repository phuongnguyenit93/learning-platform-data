# Up-to-date Checks and the Input/Output Model in Gradle

## 1. Context: Why Doesn't Gradle Need to Re-run Every Task?

In the **Incremental Build** topic of **Build Tool Gradle**, a core optimization is avoiding redoing work that already has a valid result. When editing a single line of Java source, we want Gradle to run only affected tasks rather than unconditionally recompiling, re-running every tool, and regenerating every report. Gradle accomplishes this through its **model of inputs, outputs, and task implementation**.

For example, the `compileJava` task takes source files, classpath, and compiler options as inputs, and produces `.class` files as outputs. If the inputs and outputs recorded from a previous successful run still match, Gradle can **skip the task action** and mark the task `UP-TO-DATE`. This is the **up-to-date check**—part of the incremental build mechanism, active by default for tasks with appropriate metadata.

This lesson focuses on how to **properly declare task inputs/outputs, how Gradle determines up-to-date status, how to verify actual behavior, and why a task might re-run**. This model applies to Java compilation, resource processing, code generation, report generation, and custom tasks.

After this lesson, you will be able to:

1. Distinguish an **up-to-date** task from an executed task, `NO-SOURCE`, `SKIPPED`, and `FROM-CACHE`.
2. Explain task fingerprints and input/output history (input/output snapshots).
3. Declare `@Input`, `@InputFile`, `@InputFiles`, `@InputDirectory`, `@OutputFile`, `@OutputDirectory`, and related modifiers.
4. Use `Property<T>`, `RegularFileProperty`, `DirectoryProperty`, `ConfigurableFileCollection`, and Providers.
5. Deliberately choose `@PathSensitive(PathSensitivity.NONE/RELATIVE/NAME_ONLY/ABSOLUTE)`.
6. Write a Gradle Kotlin DSL custom task that generates a real file from a template, run it twice, and observe `UP-TO-DATE`.
7. Wire a file-producing task to a consuming task using `TaskProvider.flatMap` so Gradle infers the task dependency.
8. Experiment with modifying an input, changing a scalar property, deleting an output, forcing execution with `--rerun-tasks`, and comparing results.
9. Distinguish **up-to-date checks**, **Build Cache**, **Configuration Cache**, and **incremental task actions using `InputChanges`**.
10. Diagnose why a task always runs, misses the cache, or is falsely up-to-date; design output ownership and CI diagnostics.

**Key message:** Gradle does not guess all inputs/outputs for custom tasks. The task author must declare **every value and file that genuinely affects the output**. Missing an input can cause Gradle to skip a task when it should re-run—a correctness risk, not just a performance one.

## 2. Terms to Distinguish

| Term | Main Meaning | Example |
| --- | --- | --- |
| Task action | Code executing the work in the execution phase | `@TaskAction fun generate()` |
| Input property | Value affecting the output | Recipient name, compiler flags |
| Input file/directory | File content or tree affecting the output | Java sources, template |
| Output file/directory | Artifact the task is responsible for creating/modifying | `.class`, report, generated text |
| Input fingerprint | Normalized input fingerprint for comparison | Property value + file content/path |
| Output fingerprint | Output fingerprint from a successful task run | Report file bytes |
| Task history | State recorded from previous execution | Used to decide up-to-date |
| `UP-TO-DATE` | Task action skipped because the result is still valid per metadata | `:renderGreeting UP-TO-DATE` |
| `FROM-CACHE` | Task retrieves output from Build Cache instead of running action | Cache hit after `clean` |
| `NO-SOURCE` | Source-backed task finds no matching sources | `processResources NO-SOURCE` |
| `SKIPPED` | Task skipped due to condition/disabled or skip rule | `onlyIf { false }` |
| Incremental task action | Task runs but processes only file changes instead of all files | `InputChanges.getFileChanges()` |
| Build Cache | Mechanism to reuse task outputs by cache key | Local/remote build cache |
| Configuration Cache | Saves configuration/task graph state to reduce configuration phase | `--configuration-cache` |

**Not synonymous:** `UP-TO-DATE` ≠ `FROM-CACHE` ≠ `NO-SOURCE` task. All three can avoid running the task action for different reasons.

### 2.1. Up-to-date Means Skipping the **Entire Task Action**

If inputs, outputs, and related factors are sufficiently stable, Gradle no longer invokes `@TaskAction`/`doLast`. Therefore, a `println` inside the action **does not appear on an `UP-TO-DATE` run**; this is normal.

### 2.2. Incremental Action Means Running the Task but Doing Less Work

When **an input file changes**, the task is no longer up-to-date, but a custom task written to accept `InputChanges` can process only `ADDED`/`MODIFIED` files and delete outputs corresponding to `REMOVED` files. The task still shows as executed, only the workload is reduced. This is a higher-level optimization, though more complex.

## 3. Model and Basic Conditions of Up-to-date Checks

Suppose a task reads the file `template.txt` and property `person`, generating `greeting.txt`:

~~~text
Inputs:
  template.txt (content)
  person="Lan" (scalar)
  task implementation (relevant logic)
         |
         v
 Task renderGreeting
         |
         v
Output:
  build/generated/greeting.txt
~~~

First run:

1. Gradle determines that the task is in the task graph and needs to execute.
2. Gradle collects snapshots/fingerprints of the declared inputs.
3. The task action reads the template and property, and writes the output.
4. After the task completes successfully, Gradle records the output snapshot and task execution history.

Next run with the same configuration:

1. Gradle computes/compares fingerprints according to task metadata and file properties.
2. If the corresponding inputs have not changed, outputs are still valid, the task implementation is reusable, the task has sufficient history, and no condition forces execution, the task is marked `UP-TO-DATE`.
3. The task action does not re-run. Gradle may still execute the configuration phase if Configuration Cache is not used.

Components Gradle may consider include declared property values, file contents/normalized paths, task implementation code, and output contents. Do not oversimplify this to “if the file modification date hasn't changed, skip”; Gradle has its own snapshot/cache/fingerprint mechanics.

According to Gradle documentation, when a file's `lastModified` and `size` metadata remain unchanged, Gradle may reuse the previous fingerprint instead of re-hashing bytes; therefore, modifying a file and deliberately restoring both attributes can make content changes harder to detect. In real builds, avoid tools that manipulate file timestamps/sizes in a way that breaks change detection.

### 3.1. An Output Must Be Declared

A task with an action but **no declared outputs** normally gives Gradle no basis to reuse a previous output result as an up-to-date task; the action may run every time it is requested. Do not try to make a task with nondeterministic side effects (sending email, publishing a release, calling a mutating API) look like a deterministic output task just to get `UP-TO-DATE`.

### 3.2. Which Inputs Need to Be Declared?

An input must be declared when **changing it can make the output different**. For example:

- Source file/template bytes.
- `person`, `language`, `format`, `minify`, compiler options.
- Classpath/compiler/tool version if it affects the output.
- Environment values required for deterministic transformation when they truly affect the output.
- Pattern/encoding/line ending policy if it affects generated bytes.

Do not automatically turn everything into an input: max RAM allocated to the compiler may affect performance but does not necessarily affect `.class` bytes; fingerprinting irrelevant values causes unnecessary task re-runs.

### 3.3. Which Outputs Must Be Declared?

Every file/directory that the task **is responsible for creating/modifying and needs to reuse** must be modeled. If a task generates `report.html` without declaring it, Gradle may consider the work up-to-date even if the report file is deleted. If a task produces multiple outputs but declares only one file, Gradle cannot manage the remaining outputs properly.

## 4. Two Ways to Declare Inputs/Outputs

Gradle supports two approaches:

1. **Annotated task type**: write a class extending `DefaultTask`, annotating getters/properties with annotations. Recommended for reusable code, clear validation, and extensibility.
2. **Ad-hoc task inputs/outputs**: use `inputs.property(...)`, `inputs.file(...)`, `outputs.file(...)`, `outputs.dir(...)` in task configuration. Useful for small tasks, though metadata is easy to miss if logic grows complex.

Ad-hoc example (independent of the main lab):

~~~kotlin
val textProvider = providers.gradleProperty("sampleText")
    .orElse("Hello")

val outputProvider = layout.buildDirectory.file("demo/message.txt")

tasks.register("writeMessage") {
    inputs.property("text", textProvider)
    outputs.file(outputProvider)

    doLast {
        val target = outputProvider.get().asFile
        target.parentFile.mkdirs()
        target.writeText(textProvider.get() + "\n", Charsets.UTF_8)
    }
}
~~~

With this task, changing `-PsampleText=...` changes the input fingerprint. If `outputProvider` exists, the task action is deterministic, and there are no undeclared external factors, the next run can be `UP-TO-DATE`.

**Note:** This is a Kotlin DSL snippet placed directly in `build.gradle.kts`; it works for illustration, but for larger tasks, an annotated task type and Gradle managed properties are easier to validate and test. Do not use `inputs.property("x", someSecret)` and thereby write secrets into the Build Cache/logs if that data is unsafe to store.

## 5. Important Annotations: Reference Table

| Annotation | Applies To | Meaning |
| --- | --- | --- |
| `@Input` | Scalar/value/Provider property | Value affecting output |
| `@InputFile` | A single input file | Tracks file path/content per normalization |
| `@InputFiles` | A collection of files | Tracks collection and contents |
| `@InputDirectory` | An input directory | Tracks directory and contents beneath it |
| `@OutputFile` | A single output file | File created by the task |
| `@OutputFiles` | A collection of output files | Multiple files created by the task |
| `@OutputDirectory` | A single output directory | Task owns the contents of the directory |
| `@OutputDirectories` | A collection of output directories | Multiple output folders |
| `@Nested` | Bean with annotated properties inside | Recursively declares input metadata |
| `@Internal` | Internal-only property, excluded from fingerprint | Excluded from up-to-date inputs |
| `@Optional` | Modifier for non-required input/output | Property/file may be absent |
| `@PathSensitive` | Modifier for file inputs | Chooses which part of path participates in fingerprint |
| `@Classpath` | Classpath file inputs | Normalization suited for classpath/archive contents |
| `@CompileClasspath` | Compile classpath | Normalization optimized for compile semantics |
| `@SkipWhenEmpty` | Input files/dir modifier | Skips task when marked source is empty |
| `@IgnoreEmptyDirectories` | Input file/dir modifier | Does not treat empty directories as differences when valid |
| `@NormalizeLineEndings` | File input modifier | Normalizes LF/CRLF to reduce false changes in suitable use cases |
| `@Incremental` | Input file/dir modifier | Enables receiving per-file changes via `InputChanges` |
| `@LocalState` | Local mutable state file/dir | Not treated as portable cached output |
| `@Destroys` | File/dir deleted by task | Declares side effect so Gradle coordinates appropriately |
| `@Console` | Console-oriented property | Excluded from normal fingerprinting |

For Kotlin task sources, place the annotation on the **getter** using `@get:Input`, `@get:OutputFile`, etc. For Java task types, annotations are attached to the abstract getter `getX()`, not the setter.

### 5.1. Why Not Use `@Input` for a File Path?

If a property is a `RegularFileProperty` or `File` used to read contents, declare `@InputFile` (with path normalization). `@Input` is for scalar/value types, and Gradle task validation can warn or error when an inappropriate annotation is used on a file-type property. If you only care about a **path string as data** rather than reading bytes, that is a different model; do not conflate them.

### 5.2. Why Does `@Internal` Require Caution?

For example, a `logger` or intermediate calculation derived entirely from inputs can be internal. However, if a property actually affects generated output and is marked `@Internal`, Gradle will not track it; the task risks being **falsely up-to-date**.

### 5.3. Optional Input Does Not Mean Every Output May Be Missing

`@Optional` allows a property to be unprovided or a source to be absent when the task model permits. The task action **must handle that absence itself** (`orNull`, `isPresent`, null checks) and must not blindly call `.get()`. If an output is declared and the task succeeds, the disappearance or modification of the output normally makes the task no longer up-to-date; do not rely on `@Optional` to ignore required generated outputs.

## 6. Managed Properties and Providers

Recommended Gradle types:

- `Property<String>`: a scalar such as person name, mode, charset name.
- `RegularFileProperty`: a file whose location Gradle manages via `Provider<RegularFile>`.
- `DirectoryProperty`: a directory settable from `layout.projectDirectory.dir(...)` or `layout.buildDirectory.dir(...)`.
- `ConfigurableFileCollection`: multiple files or outputs from tasks/dependencies.
- `ListProperty<T>`/`MapProperty<K,V>`: collections of values when appropriate.

Use `abstract val` in a Kotlin DSL task class:

~~~kotlin
abstract class ExampleTask : DefaultTask() {
    @get:Input
    abstract val greetingName: Property<String>

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val templateFile: RegularFileProperty

    @get:OutputFile
    abstract val generatedFile: RegularFileProperty
}
~~~

This is a **properties illustration snippet** without `@TaskAction`, so it is not a standalone file-generating program. The lab in the next section adds the full action and registration.

### 6.1. Provider-based Wiring

Avoid calling `someProvider.get()` immediately during the configuration phase just to construct a path. Set the property from a provider instead:

~~~kotlin
generatedFile.set(
    layout.buildDirectory.file("generated/greeting.txt")
)
~~~

Because `layout.buildDirectory.file(...)` is a Provider, it tracks changes to the build directory before the provider is resolved.

For producer/consumer tasks, use `TaskProvider.flatMap` instead of reading the output file and calling `.get()` early. This carries **task dependency metadata** from the producer to the consumer's input property.

### 6.2. `convention` vs `set`

~~~kotlin
greetingName.convention("Lan")
~~~

sets a default that can be overridden by a module, whereas:

~~~kotlin
greetingName.set("Lan")
~~~

configures the value directly. When writing a shared plugin, `convention` is usually suitable for defaults, while a build script for a specific task can intentionally use `set`.

### 6.3. Paths Must Match the Right Type

`@InputFile` -> `RegularFileProperty` for a file. `@InputDirectory` -> `DirectoryProperty` for a directory. `@InputFiles` -> `ConfigurableFileCollection` or a file collection/provider understood by Gradle. Do not put `@InputDirectory` on a file or use `@OutputFile` on a directory.

## 7. Complete Example: Task Generating a Greeting from a Template

We write custom tasks in `build.gradle.kts` **without needing `buildSrc` or external plugins**, then create a Java 17 program to read the result. The example focuses on the inputs/outputs model rather than a complex `JavaExec` setup that would obscure the source of `UP-TO-DATE`.

### 7.1. Directory Structure

~~~text
gradle-incremental-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── templates/
│   └── greeting.txt
├── src/
│   └── main/
│       └── java/
│           └── demo/
│               └── GreetingReader.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

This assumes JDK 17, a trusted Gradle Wrapper, and a Gradle version that supports Kotlin DSL custom task types. `GreetingReader` uses JDK APIs so Maven Central is not required.

### 7.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-incremental-demo"
~~~

### 7.3. `templates/greeting.txt`

Create a UTF-8 file with **exact one-line content**:

~~~text
Xin chào, {{person}}!
~~~

You may end the file with LF (a single newline). The task strips any trailing newline from the template and appends a stable newline to the output.

### 7.4. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class RenderGreeting : DefaultTask() {

    @get:Input
    abstract val person: Property<String>

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val templateFile: RegularFileProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun render() {
        val template = templateFile.get().asFile
            .readText(Charsets.UTF_8)
            .trimEnd('\r', '\n')

        val greeting = template.replace(
            "{{person}}",
            person.get()
        )

        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(greeting + "\n", Charsets.UTF_8)

        logger.lifecycle("Rendered: ${target.name}")
    }
}

abstract class CopyGreeting : DefaultTask() {

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sourceFile: RegularFileProperty

    @get:OutputFile
    abstract val destinationFile: RegularFileProperty

    @TaskAction
    fun copyGreeting() {
        val source = sourceFile.get().asFile
        val target = destinationFile.get().asFile

        target.parentFile.mkdirs()
        source.copyTo(target, overwrite = true)

        logger.lifecycle("Copied: ${target.name}")
    }
}

val renderGreeting = tasks.register<RenderGreeting>(
    "renderGreeting"
) {
    group = "demo"
    description = "Tạo greeting.txt từ template và person."

    person.set(
        providers.gradleProperty("greetingPerson")
            .orElse("Lan")
    )

    templateFile.set(
        layout.projectDirectory.file("templates/greeting.txt")
    )

    outputFile.set(
        layout.buildDirectory.file("generated/greeting.txt")
    )
}

tasks.register<CopyGreeting>("copyGreeting") {
    group = "demo"
    description = "Sao chép greeting từ output của renderGreeting."

    // Provider carries dependency metadata from the producer task.
    sourceFile.set(
        renderGreeting.flatMap { it.outputFile }
    )

    destinationFile.set(
        layout.buildDirectory.file("reports/greeting-copy.txt")
    )
}
~~~

**This is a complete Kotlin DSL file** for two custom tasks. They do not need `plugins { java }`, because Gradle core already provides the `DefaultTask`/Providers/TaskAction APIs. `@get:` places annotations on Kotlin property getters as required by Gradle task-property validation.

Key takeaways:

1. `person` is a scalar `@Input`, affecting the output string.
2. `templateFile` is an `@InputFile` whose bytes are read; `PathSensitivity.NONE` states that **file location does not affect the result**, only content matters. This is accurate because the output does not print the template filename or location.
3. `outputFile` is `@OutputFile`, telling Gradle where the result file resides.
4. `@TaskAction` reads only declared inputs, creates the parent directory, and writes to the declared output.
5. Output content is stable: UTF-8 file, LF newline added by the task, independent of current time or randomness.
6. The task does not write into `src` or the template file; generated artifacts live under `layout.buildDirectory`.
7. `tasks.register` and `TaskProvider.flatMap` preserve lazy configuration.
8. `CopyGreeting` takes `RenderGreeting`'s output as input via a Provider, allowing Gradle to infer the task dependency.
9. `logger.lifecycle` helps confirm that the action actually ran. On an `UP-TO-DATE` run, the action message does not appear.
10. These tasks are **not yet marked `@CacheableTask`**: up-to-date checking and Build Cache are two independent decisions. Do not claim a custom task is always cached by the Build Cache merely because it has input/output annotations.

### 7.5. Why Doesn't the Copy Task Need an Explicit `dependsOn`?

The configuration:

~~~kotlin
sourceFile.set(
    renderGreeting.flatMap { it.outputFile }
)
~~~

carries producer task information via the provider. Gradle knows to run `renderGreeting` before `copyGreeting` consumes its output. `dependsOn(renderGreeting)` can be added explicitly when there is a reason, but in this case it is **unnecessary** if the Provider preserves task origin metadata.

Do not do the following:

~~~kotlin
sourceFile.set(
    layout.buildDirectory.file("generated/greeting.txt")
)
~~~

if you want Gradle to **infer the producer task** from the file path alone. A path matching another task's output does not by itself express origin and full task dependency. Wire through the producer's provider or use `dependsOn` intentionally.

## 8. Running the Task and Observing `UP-TO-DATE`

First run:

Linux/macOS:

~~~bash
./gradlew renderGreeting --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat renderGreeting --console=plain
~~~

If inputs are valid and there is no prior task history/output, the task action runs and prints:

~~~text
Rendered: greeting.txt
~~~

After running, `build/generated/greeting.txt` has the **exact content**:

~~~text
Xin chào, Lan!
~~~

Run a second time without modifying inputs or outputs:

~~~bash
./gradlew renderGreeting --console=plain
~~~

Expected task status line:

~~~text
> Task :renderGreeting UP-TO-DATE
~~~

The message `Rendered: greeting.txt` **does not appear because the action did not re-run**. `BUILD SUCCESSFUL in ...`, progress lines, and other logs vary by Gradle version, daemon/cache, and console mode; only the meaningful lines are shown here.

### 8.1. Running the Producer -> Consumer Chain

~~~bash
./gradlew copyGreeting --console=plain
~~~

If neither task has run yet, Gradle executes `renderGreeting` and then `copyGreeting` per the inferred dependency. The second output is located at:

~~~text
build/reports/greeting-copy.txt
~~~

and has the same bytes:

~~~text
Xin chào, Lan!
~~~

Run again:

~~~bash
./gradlew copyGreeting --console=plain
~~~

When inputs/outputs have not changed, both `renderGreeting` and `copyGreeting` are normally marked `UP-TO-DATE`.

### 8.2. Conditions to Observe `UP-TO-DATE`

Do not run `clean`, `--rerun-tasks`, or modify the template between the two invocations. Use the same compatible Gradle build/task history and do not let another program touch the output file. If the execution environment is ephemeral, history may not exist and the task will re-run or retrieve the result from the Build Cache if enabled.

## 9. Java 17 Reading the Task Output

To verify the generated file content with a runnable Java program, create:

**src/main/java/demo/GreetingReader.java**

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingReader {
    private GreetingReader() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Exactly one greeting file path is required"
            );
        }

        String greeting = Files.readString(
            Path.of(args[0]),
            StandardCharsets.UTF_8
        );

        System.out.print(greeting);
    }
}
~~~

From the project root, after running `renderGreeting`:

Linux/macOS:

~~~bash
mkdir -p out
javac -encoding UTF-8 --release 17 \
  -d out src/main/java/demo/GreetingReader.java
java -cp out demo.GreetingReader build/generated/greeting.txt
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 --release 17 -d out src\main\java\demo\GreetingReader.java
java -cp out demo.GreetingReader build\generated\greeting.txt
~~~

**Exact stdout** is one line, with the newline from the file:

~~~text
Xin chào, Lan!
~~~

This is standalone JDK 17 code without Maven dependencies. `javac` here proves the Java source and generated output are correct; **up-to-date behavior must be verified with Gradle invocations**, not inferred from the Java application stdout.

### 9.1. Why Not Make `JavaReader` a Task Output?

`GreetingReader.class` is produced externally by `javac` in `out/`, not as an output of `renderGreeting`. To model Java compilation through Gradle, apply the Java plugin (`compileJava`/`classes`) or create a task with declared inputs/outputs. Do not treat every file appearing on the filesystem as an artifact automatically tracked by Gradle.

## 10. Experimenting with Input/Output Changes and Observing Behavior

### 10.1. Changing a Scalar Property

Command:

~~~bash
./gradlew renderGreeting \
  -PgreetingPerson=Mai \
  --console=plain
~~~

Because `person` is `@Input`, `Lan -> Mai` changes the fingerprint, so the task needs to re-run. File after the task:

~~~text
Xin chào, Mai!
~~~

Running the exact same command with `-PgreetingPerson=Mai` again allows the task to be `UP-TO-DATE`.

**Important:** If you subsequently run **without** `-PgreetingPerson=Mai`, the property reverts to the default `Lan`, the fingerprint changes again, and the task may re-run. A task does not “remember” values from the previous command like an application state variable; it evaluates properties per build invocation.

### 10.2. Changing Input File Content

Edit `templates/greeting.txt` to:

~~~text
Kính chào {{person}}.
~~~

Then:

~~~bash
./gradlew renderGreeting --console=plain
~~~

With default person `Lan`, the output file is:

~~~text
Kính chào Lan.
~~~

This illustrates `@InputFile`: Gradle detects that the input content changed and does not retain the old result. With `-PgreetingPerson=Mai`, the output will be `Kính chào Mai.`.

### 10.3. Deleting the Output File

After a successful task run:

Linux/macOS:

~~~bash
rm build/generated/greeting.txt
./gradlew renderGreeting --console=plain
~~~

Windows PowerShell:

~~~powershell
Remove-Item build\generated\greeting.txt
.\gradlew.bat renderGreeting --console=plain
~~~

The output no longer matches the stored snapshot, so Gradle must regenerate it (or restore it from the Build Cache if the task is cacheable and the cache has an entry; in this example the custom task has not opted into the Build Cache, so the task action runs). Do not call this `UP-TO-DATE`.

### 10.4. Manually Editing the Output

If someone modifies `build/generated/greeting.txt` after the task has run, the output fingerprint may no longer match history. Gradle normally re-runs the task to restore the result owned by the task.

**However:** Detection is not guaranteed if a malicious tool deliberately alters contents while preserving file size/mtime under Gradle's file hashing optimization. Do not use output snapshots as a security-integrity check against attackers; they exist for build correctness and performance.

### 10.5. Deleting the Output Directory with `clean`

~~~bash
./gradlew clean renderGreeting --console=plain
~~~

The lab **does not apply the Java/Base plugin to provide a default `clean` task**, so the command above is **invalid with the minimal setup in Section 7**. If you want to practice `clean`, add the core `base` plugin to `build.gradle.kts`:

~~~kotlin
plugins {
    base
}
~~~

Then `clean` clears the build directory per conventions, and `renderGreeting` must recreate the output. If the task is marked cacheable and gets a cache hit, the status may be `FROM-CACHE` instead of running the action. In our example, custom tasks are not Build Cache cacheable by default.

**Rule learned:** Do not assume every Gradle project without plugins has `clean`. The `clean` task is provided by Base/Java and other plugins; it does not exist automatically in a completely minimal build.

### 10.6. Forcing Execution with `--rerun-tasks`

~~~bash
./gradlew renderGreeting --rerun-tasks --console=plain
~~~

`--rerun-tasks` forces tasks to re-execute regardless of up-to-date status and bypasses restoring outputs from the Build Cache during the forced rerun. Use it to diagnose stale output bugs, not routinely in CI if you want to benefit from incremental builds.

### 10.7. Disabling Build Cache While Keeping Up-to-date Checks

~~~bash
./gradlew renderGreeting --no-build-cache --console=plain
~~~

`--no-build-cache` disables **Build Cache reuse** for the invocation, yet the task can still be `UP-TO-DATE` based on local execution history. This test helps distinguish the two mechanisms.

## 11. `@PathSensitive` and Input Normalization

A file can keep the same bytes while changing location. Gradle needs to know **whether the file path affects the output**.

| PathSensitivity | Part of Path Participating in Fingerprint | Appropriate Usage |
| --- | --- | --- |
| `NONE` | Ignores path, considers file content | Single template whose filename is not printed in output |
| `RELATIVE` | Relative to the root of the declared input tree | Source tree, file collection needing structure preserved |
| `NAME_ONLY` | Filename only, ignoring parent dirs | When only the file name matters |
| `ABSOLUTE` | Full absolute path | Only when absolute path truly affects output; poorly relocatable |

For `RenderGreeting`, `@PathSensitive(PathSensitivity.NONE)` makes sense because the output uses neither the template's location nor filename. If `templates/greeting.txt` is moved to another path with identical bytes and the task property points to the new file, `NONE` lets Gradle treat the content as equivalent if other inputs are unchanged.

If a task processes an entire source tree by relative paths, `RELATIVE` is normally used because folder names and structure are needed to produce correct outputs. Avoid `ABSOLUTE` when unnecessary, especially when using a remote Build Cache across developer/CI machines with different root directories.

### 11.1. Path Sensitivity vs File Content Normalization

`@PathSensitive` governs the normalized path. `@NormalizeLineEndings` helps ignore CRLF/LF differences in text inputs when line-ending changes do not affect output semantics. However, if a task produces output **preserving raw bytes** from an input file, changing line endings **can affect the output**, so line endings should not be normalized in that case.

### 11.2. `@Classpath` and `@CompileClasspath`

A classpath contains JARs, classes directories, and specialized metadata. Use `@Classpath`/`@CompileClasspath` for file properties representing classpaths instead of mechanically using `@InputFiles @PathSensitive(ABSOLUTE)`.

- `@Classpath`: Gradle uses classpath-aware normalization, handling archive contents and classpath order according to proper semantics.
- `@CompileClasspath`: optimizes fingerprinting for compile-time semantics, potentially ignoring certain changes that do not affect the public ABI depending on the Gradle implementation.

Do not use `@CompileClasspath` for an input where the task actually needs **runtime implementation bytes** or arbitrary non-compile-classpath contents, as it could ignore changes that should affect the output.

### 11.3. Default `PathSensitivity` May Not Be Relocatable

If a file property does not declare path normalization, many use cases default to considering the absolute path, which can cause cache misses when workspace paths differ. Gradle task authors should choose an explicit normalization matching the output rather than relying on defaults and claiming the task always works with a remote cache.

## 12. `@InputFiles` and `@InputDirectory` for Source Sets

A task scanning multiple files can declare:

~~~kotlin
abstract class ScanSources : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:OutputFile
    abstract val reportFile: RegularFileProperty
}
~~~

This is a **task model** snippet without `@TaskAction`, so it cannot run alone to generate a report. `@InputFiles` is for collections; Gradle fingerprints the files according to the chosen normalization.

For an input directory:

~~~kotlin
abstract class RenderDirectory : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val inputDir: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty
}
~~~

`@InputDirectory` applies to a **directory tree**, while `@OutputDirectory` indicates the task owns the outputs inside that directory. If the task actually produces only one specific file, `@OutputFile` is usually better than an overly broad output directory.

### 12.1. Empty Directories

File trees can contain empty directories. In a task that does not care about empty directory presence, `@IgnoreEmptyDirectories` helps avoid unnecessary invalidation when only empty folder structure changes. However, if the output must recreate empty directories matching the input, **do not** ignore them.

### 12.2. `SkipWhenEmpty`

When a task has no source files and should do nothing, `@SkipWhenEmpty` is the appropriate modifier for an input file collection/directory. Gradle can mark the task `NO-SOURCE` and handle stale outputs according to that task's semantics.

Snippet example:

~~~kotlin
@get:InputFiles
@get:SkipWhenEmpty
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

`@SkipWhenEmpty` must be attached to the right file input property. If there are no sources yet the task still needs to create an empty manifest, do **not** use `SkipWhenEmpty`: an empty output is an intentional result, so the task must still run.

### 12.3. `Optional`

Example of an optional supplementary template input:

~~~kotlin
@get:Optional
@get:InputFile
@get:PathSensitive(PathSensitivity.NONE)
abstract val optionalHeader: RegularFileProperty
~~~

Task action:

~~~kotlin
val header = optionalHeader.orNull?.asFile
    ?.readText(Charsets.UTF_8)
    .orEmpty()
~~~

These are **two illustrative configuration fragments**; to run them, you need a full task class definition, output, and action. `@Optional` means the property may be absent—it does not magically prevent errors if the task calls `.get()` on an unset property.

## 13. Outputs Must Have Clear Ownership

A common anti-pattern is two tasks declaring or writing to `build/generated/` without separating ownership:

~~~text
generateA -> build/generated/data.txt
generateB -> build/generated/data.txt
~~~

When outputs overlap, Gradle struggles to guarantee snapshot/cache correctness and may warn about implicit dependencies or refuse to cache the tasks safely. If two tasks share an output file, redesign it: normally there should be **one producer** for a file, and consumers read that file via a provider.

Recommendations:

- Each task produces its own output file/directory.
- For multiple files produced by one task, use a dedicated output directory belonging solely to that task.
- Do not let a secondary task write into an output file owned by another task.
- Do not write generated files directly into `src/main/java` unless there is an extraordinarily well-controlled process.
- Do not use the entire `build/` directory as `@OutputDirectory` for multiple tasks.
- Use `@LocalState` for non-portable local state, and `@Destroys` when a task intentionally deletes outputs.
- When a task deletes a producer's output, the task graph plan must express that properly to avoid races/unsafe ordering.
- Do not turn log/report files written outside declared outputs into hidden side effects.

### 13.1. A Task Must Not Read Another Task's Output via a Bare Path

If `copyGreeting` uses:

~~~kotlin
sourceFile.set(
    layout.buildDirectory.file("generated/greeting.txt")
)
~~~

Gradle may know the file location but **does not know the producer is `renderGreeting`**. What you should do is:

~~~kotlin
sourceFile.set(
    renderGreeting.flatMap { it.outputFile }
)
~~~

so that task dependency metadata is carried along with the Provider. This helps ensure the input output is created before the consumer runs and avoids implicit dependency validation warnings.

### 13.2. `dependsOn` and `mustRunAfter` Are Not the Same

`dependsOn(renderGreeting)` requires a task dependency and brings the producer into the graph. `mustRunAfter(renderGreeting)` is only an ordering constraint when both are already in the graph; it **does not automatically add** the producer to the graph. For producer->consumer data flow, Provider wiring usually expresses the dependency more naturally; `mustRunAfter` cannot replace a source-file producer relationship.

## 14. Task Always Re-runs: Why?

If a custom task never reports `UP-TO-DATE`, check:

1. Does it have a declared **output**?
2. Is the output file actually created at the right location?
3. Is the output file being modified or deleted by another task between builds?
4. Does the task have unstable inputs such as `Instant.now()`, a random UUID, or a timestamp?
5. Does `@TaskAction` produce different results given the same declared inputs?
6. Does the task read an env var or undeclared file that silently changes the output?
7. Is `PathSensitivity` set to `ABSOLUTE` when the CI workspace changes?
8. Are `--rerun-tasks`, `clean`, `outputs.upToDateWhen { false }`, or a special `outputs.cacheIf` policy in use?
9. Did the task implementation code or plugin classpath change?
10. Does cache/task history persist from the previous invocation, or does every CI job start with a completely fresh workspace?
11. Does the task have `onlyIf` or skip conditions producing a different status?
12. Is the output/input a symbolic link, network filesystem, or path outside the project with special behavior?

To diagnose:

~~~bash
./gradlew renderGreeting --info --console=plain
~~~

Gradle can print reasons like `Task ':renderGreeting' is not up-to-date because: ...`. Exact wording/format varies by Gradle version; read the actual message instead of guessing.

### 14.1. `--info` and `--debug`

`--info` is usually sufficient to see execution reasons. `--debug` is very verbose and may leak many environment/log details into output; be cautious when publishing CI logs, especially when builds handle credentials.

### 14.2. Serious Bug: Missing Input Causes False Up-to-date

Suppose an action reads `System.getenv("GREETING_STYLE")` and changes the output, yet the task only declares template and person. If the environment variable changes, Gradle will not necessarily know the result differs; the task may be marked `UP-TO-DATE` **falsely**.

Solution: add `@Input val style: Property<String>` and configure it from `providers.environmentVariable("GREETING_STYLE").orElse("default")`. The task action uses only the modeled property, never reading the environment directly in a hidden way.

If the property is a secret, design dedicated security/caching handling and avoid storing plaintext secrets in logs or caches unnecessarily.

### 14.3. Input Not Affecting Output Causes Unnecessary Task Re-runs

A task that merely copies file contents but declares a random `sessionId` as `@Input` will have to re-run every time, hurting performance. Task authors must distinguish operational parameters (e.g., maximum heap) from semantic inputs that can alter the output.

## 15. Build Cache vs Up-to-date Check

**Up-to-date check:** compares against history/outputs already present in the current build workspace. The task has not run its action yet and outputs/fingerprints are still valid -> `UP-TO-DATE`.

**Build Cache:** stores an artifact/task output by cache key when the task is **cacheable** and caching is enabled. After `clean` or on another workspace, Gradle can download/restore the output from local/remote cache -> `FROM-CACHE`, without running the task action.

| Scenario | Possible Observation |
| --- | --- |
| Re-run task with unchanged inputs/outputs | `UP-TO-DATE` |
| Delete output, cacheable task, cache entry exists | `FROM-CACHE` |
| Delete output, non-cacheable task | Task action runs |
| New workspace, cacheable task with remote cache hit | `FROM-CACHE` |
| Task without outputs | Usually executes if action is requested |
| Change task input value | Not up-to-date; runs or hits cache for that key |
| `--rerun-tasks` | Bypasses up-to-date/cache reuse per forced rerun |
| `--no-build-cache` | Does not fetch output from Build Cache; can still be `UP-TO-DATE` |

### 15.1. Does a Custom Task Need `@CacheableTask`?

For task types you write yourself, caching **should not be assumed to be enabled automatically** just because input/output annotations exist. If the task is deterministic, declares all outputs, and has no uncacheable side effects, you can opt in with `@CacheableTask` or configure an appropriate caching policy.

Annotation example:

~~~kotlin
@CacheableTask
abstract class StableReportTask : DefaultTask() {
    @get:Input
    abstract val reportTitle: Property<String>

    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val f = reportFile.get().asFile
        f.parentFile.mkdirs()
        f.writeText(reportTitle.get() + "\n", Charsets.UTF_8)
    }
}
~~~

This is a **conceptually complete task class**, requiring Gradle API imports and separate registration when added to a build. Apply `@CacheableTask` only after verifying the task does not depend on undeclared inputs, does not write outside declared outputs, contains no current timestamps/randomness, and produces results safe to reuse in other environments.

### 15.2. Does `@CacheableTask` Automatically Create a Remote Cache?

No. It marks the task as eligible to cache its outputs under conditions; the Build Cache must still be enabled/configured and a matching cache entry must exist. A remote cache requires a backend, permissions, and a trust policy. `@CacheableTask` does not permit a side-effect task like mutating release publish/upload to be run or skipped arbitrarily.

### 15.3. Relocatability and Path Normalization

If the output depends only on file contents and relative paths, `PathSensitivity.NONE/RELATIVE` lets cached outputs be reused across `C:\work\repo` and `/home/ci/work/repo` when other conditions match. If a task embeds an absolute path into its output, `NONE` normalization can cause a **false cache hit**. Model the absolute path as an input when it truly affects the output.

## 16. Configuration Cache Differs from Both

Configuration Cache optimizes the **configuration phase**: it saves the task graph/configured task state and restores it when configuration inputs have not changed. It **does not determine** whether a task output is up-to-date and does not replace the Build Cache.

Example:

~~~bash
./gradlew renderGreeting --configuration-cache --console=plain
./gradlew renderGreeting --configuration-cache --console=plain
~~~

The second run can reuse the configuration cache entry while the task is still checked for up-to-date independently. You can simultaneously see configuration cache reused and `UP-TO-DATE` on the task. Conversely, a configuration cache miss does not mean the task must rerun if outputs are unchanged.

### 16.1. Why Shouldn't a Task Action Access `Project`?

Configuration Cache requires serializable task state and an execution phase separated from the live Gradle model. Avoid using `project.file(...)`, `project.findProperty(...)`, or `project.tasks...` inside `@TaskAction`. Instead use managed properties and Providers configured during the configuration phase.

The `RenderGreeting` task in Section 7 reads only `person`, `templateFile`, `outputFile`, and `logger` in its action without holding `Project`. This is a friendlier design for Configuration Cache.

### 16.2. If Configuration Cache Fails

Run:

~~~bash
./gradlew renderGreeting --configuration-cache --stacktrace
~~~

Read the configuration-cache problems report to see where `Project` or unsupported state is captured. Do not disable Configuration Cache and assume the up-to-date model is fixed—those are two independent concerns.

## 17. Incremental Task Action: When Per-file Processing Is Needed

An up-to-date task can skip all work if **nothing changed**. However, if only one file out of 1,000 changes, a normal task still runs its action and may rescan all 1,000 if its implementation works that way.

Gradle provides the `InputChanges` API, letting a task receive information about which files are:

- `ADDED`: newly present in the input set.
- `MODIFIED`: content/metadata affecting the fingerprint changed.
- `REMOVED`: file no longer in the input set.

When using an incremental task action, the task annotates its file input with `@Incremental` or `@SkipWhenEmpty`, and the action accepts an `InputChanges` parameter. **Do not equate** `UP-TO-DATE` with `InputChanges.isIncremental`: up-to-date means the task does not run; incremental is how the task runs efficiently when needed.

### 17.1. Example Task Type Processing an Input Directory

The snippet below is a **valid task class by API**, though it must be placed in `build.gradle.kts` with imports/registration and an actual file directory configuration:

~~~kotlin
abstract class MirrorTextFiles : DefaultTask() {
    @get:Incremental
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceDir: DirectoryProperty

    @get:OutputDirectory
    abstract val targetDir: DirectoryProperty

    @TaskAction
    fun mirror(changes: InputChanges) {
        val outRoot = targetDir.get().asFile.toPath()

        for (change in changes.getFileChanges(sourceDir)) {
            if (change.fileType == FileType.DIRECTORY) continue

            val target = outRoot.resolve(
                change.normalizedPath
            ).toFile()

            if (change.changeType == ChangeType.REMOVED) {
                target.delete()
            } else {
                target.parentFile.mkdirs()
                target.writeText(
                    change.file.readText(Charsets.UTF_8),
                    Charsets.UTF_8
                )
            }
        }
    }
}
~~~

The illustration **preserves text bytes as UTF-8 read/written**, though a real transformation tool would need to handle symlinks, file types, encoding, output cleanup, and errors. This is a pattern for `InputChanges`/file change handling, not a standalone runnable `build.gradle.kts` file since it lacks imports and registration.

### 17.2. When Is `isIncremental` False?

`changes.isIncremental` can be `false` if:

- There is no history from a previous execution.
- A non-incremental input property changed.
- The task implementation or Gradle version makes old state unusable.
- An output file was deleted or modified relative to history.
- `--rerun-tasks` was forced.
- `outputs.upToDateWhen` or a related condition forces non-incremental execution.

When non-incremental, Gradle can return all input files as `ADDED`; the task must be ready to reprocess everything and ensure stale outputs are handled properly.

### 17.3. Handling `REMOVED` Files

If an input file is deleted, an incremental task **must delete the corresponding output** (when the semantics are one input file -> one output file). Ignoring `REMOVED` leaves stale outputs behind, and consumers may read invalid results.

### 17.4. A Task Should Have Only One Incremental Action

Per Gradle docs, a task can have only one incremental task action accepting `InputChanges`. Do not split logic across multiple `@TaskAction` methods accepting `InputChanges` and expect Gradle to merge events automatically.

### 17.5. When Is `InputChanges` Unnecessary?

For a task generating **a single report file** from a single template, `@InputFile` + `@OutputFile` is sufficient: if unchanged, skip; if changed, regenerate the entire small file. Do not add complexity with `InputChanges` if it does not meaningfully reduce work.

## 18. Gradle Automatically Declares Inputs/Outputs for Built-in Tasks

Built-in Java plugin tasks such as `JavaCompile`, `ProcessResources`, `Jar`, and `Test` have their own metadata, so you do not need to annotate them yourself to get up-to-date checks.

Example (in a project with the Java plugin applied):

~~~bash
./gradlew compileJava --console=plain
./gradlew compileJava --console=plain
~~~

If sources/options/classpath/outputs have not changed and history is valid, Gradle normally displays:

~~~text
> Task :compileJava UP-TO-DATE
~~~

If there are no Java sources, `compileJava` can be `NO-SOURCE`; do not try to force it into `UP-TO-DATE`. If only `src/test/java` is edited, `compileJava` can remain up-to-date while `compileTestJava`/`test` need to run.

### 18.1. `JavaCompile` Inputs

For Java compilation, output bytes can depend on:

- Source files.
- Compile classpath and the ABI of dependency classes.
- Compiler implementation/JDK/toolchain and compiler flags.
- Annotation processors and options.
- Target/source compatibility/`--release`.
- Relevant generated sources/configs.

Do not create an ad-hoc wrapper task with just `inputs.files("src/main/java")` while ignoring classpath and flags and expect incremental compilation to work like built-in `JavaCompile`.

### 18.2. `Test` Inputs

The `Test` task tracks compiled test classes, runtime classpath, JVM arguments, framework configuration, and modeled properties. However, if tests **read external data** that is not declared (filesystem/network/current time), results can be nondeterministic; up-to-date/caching on `Test` does not substitute for designing reliable tests.

### 18.3. `Jar` Outputs

`Jar` is the producer of the `.jar` file typically consumed by `assemble`. Java classes/resources dependencies are wired through Gradle task provider/file collection metadata. That is why wiring with Providers and task outputs is more important than scattering `dependsOn` calls.

## 19. Task States: Reading Gradle Output Properly

State reference table:

| Gradle Console State | Interpretation | Task Action? |
| --- | --- | --- |
| `UP-TO-DATE` | Fingerprints/history valid | No |
| `FROM-CACHE` | Output restored from Build Cache | No |
| `NO-SOURCE` | Source-aware task has no matching sources | No |
| `SKIPPED` | Conditions/disabled/skip logic | No |
| No special suffix | Task may have executed normally | Usually yes |
| `FAILED` | Task errored | May have run partially |
| `:task` with `--dry-run` | Graph simulation only | No task action |

Do not treat every suffix as “cached”. When benchmarking, separate clearly:

1. **Configuration time**.
2. **Task execution time**.
3. **Cache restoration/download time**.
4. **Dependency resolution time**.
5. **I/O wait/network**.

`UP-TO-DATE` avoids running the action, yet Gradle still must evaluate task state; a task with millions of input files can still spend time snapshotting if the model is not optimized.

### 19.1. `--console=plain` Is Useful for CI

~~~bash
./gradlew renderGreeting --info --console=plain
~~~

It keeps logs more stable in CI compared to the rich terminal, though it does not guarantee completely identical output across Gradle versions.

### 19.2. `--offline` Is Something Else

`--offline` restricts network dependency resolution; it does not force Gradle tasks to be `UP-TO-DATE`. An offline build can still run task actions or fail if dependencies are not cached.

## 20. Design Mistake Patterns and Consequences

| Incorrect Design | Consequence | Fix |
| --- | --- | --- |
| Task reads template without `@InputFile` | Editing template can still give false `UP-TO-DATE` | Add file input with proper normalization |
| Task reads env var in action, undeclared | Env change fails to invalidate task | Configure `@Input Property<String>` from Provider |
| Task creates report without `@OutputFile` | Cannot properly up-to-date check against output | Declare output file |
| Task declares output but never creates file | Task may re-run or have abnormal validation/state | Write output to right path or adjust model |
| Two tasks write one output file | Output overlap, race/implicit dependency/cache issue | One producer per output |
| Overly broad output directory | Ambiguous ownership, caching disabled | Split output folders per task |
| Using `@Input` on a File to track bytes | Validation error/missed tracking | Use `@InputFile`/`@InputFiles` |
| Not setting `PathSensitivity` | Absolute-path cache misses across workspaces | Choose `NONE`/`RELATIVE` per semantics |
| Choosing `NONE` even though output contains filename | Wrong up-to-date/cache hit on rename | Use `RELATIVE`/`NAME_ONLY` appropriately |
| Choosing `NormalizeLineEndings` for raw copy | CRLF -> LF ignored despite differing output bytes | Do not normalize when byte changes matter |
| Using `@Internal` for semantic input | False `UP-TO-DATE` | Change to `@Input` or `@InputFile` |
| Using `now`/random as input every run | Task always runs | Remove nondeterminism or choose clear semantics |
| Using `@CacheableTask` on publish side-effect | Remote action wrongly skipped | Do not cache tasks with side effects |
| Calling `get()` early during configuration | Eager resolution, loses lazy wiring | Keep `Provider`/`flatMap` |
| Using `mustRunAfter` instead of dependency | Producer not guaranteed in graph | `dependsOn` or Provider origin |
| Forgetting `REMOVED` handling in incremental task | Stale generated files | Delete corresponding output |
| Treating config cache hit as up-to-date | Misunderstood state | Inspect task suffixes separately |
| Treating `--dry-run` as test pass | Actions never ran | Run real tests/tasks |
| `--rerun-tasks` in every CI build | Loses incremental/cache benefits | Use only for diagnostics |
| Build script writes files at configuration time | Outputs do not track task execution | Move I/O into `@TaskAction` |
| Reading output without producer dependency | Implicit dependency validation error | Wire `TaskProvider.flatMap` |

## 21. Debugging by Changing One Thing at a Time

A lab exercise can be executed sequentially:

1. **First run** `./gradlew renderGreeting`: task action runs, creates `greeting.txt`.
2. **Second run** with same inputs: look for `UP-TO-DATE`, action does not print `Rendered`.
3. **Change `-PgreetingPerson=Mai`**: scalar `@Input` changes, task runs, output `Xin chào, Mai!`.
4. **Re-run with the same property**: can be `UP-TO-DATE`.
5. **Change `templates/greeting.txt` content**: `@InputFile` changes, task runs.
6. **Delete `build/generated/greeting.txt`**: output missing, task recreates it.
7. **Run `copyGreeting`**: Gradle automatically runs render first if needed, copies output.
8. **Re-run `copyGreeting`**: both tasks can be `UP-TO-DATE`.
9. **Use `--rerun-tasks`**: action logs again even though inputs/outputs are unchanged.
10. **Run Java 17 `GreetingReader`**: read the new output, verify bytes/Unicode.
11. **Run `--configuration-cache`**: observe cache state independent of up-to-date.
12. **If adding `@CacheableTask`** and Build Cache, try `FROM-CACHE` after clean in an environment with a cached entry.

Record task status and file changes for each run. Do not simultaneously change template, property, output, and Gradle version when the goal is to isolate what caused a task to re-run.

### 21.1. Expected Behavior Table

| Action | Input Fingerprint | Output Fingerprint | Typical Result |
| --- | --- | --- | --- |
| First run | No history | None | Execute |
| Re-run unchanged | Unchanged | Unchanged | `UP-TO-DATE` |
| Change `person` | Changed | May be old | Execute or cache hit if cacheable |
| Change template content | Changed | May be old | Execute |
| Modify output bytes | Unchanged | Changed | Execute/restore |
| Delete output | Unchanged | Missing | Execute/restore |
| Delete build folder | Input may remain | Missing | Execute or `FROM-CACHE` |
| Change task code | Task implementation changed | Unknown | Execute or recompute cache key |
| Run only `--no-build-cache` | Unchanged | Unchanged | Can be `UP-TO-DATE` |
| Run `--rerun-tasks` | Unchanged | Unchanged | Execute |
| Empty `InputFiles` with `SkipWhenEmpty` | Empty | Depends on model | `NO-SOURCE` |
| Change unrelated settings only | Inputs/output unchanged | Unchanged | Can be `UP-TO-DATE` |

Do not treat this table as an absolute guarantee of output status: Gradle can perform additional task validation, history invalidation, or caching policy checks.

## 22. Tricky Cases: Timestamps, Symlinks, and Environment

### 22.1. Timestamps and File Size Are Not Enough as Source of Truth

Gradle uses contents and metadata to identify input/output files, yet to optimize fingerprinting it may reuse hashes when `lastModified` and size have not changed. If another script alters bytes and resets the same timestamp and size, Gradle might miss the change. That is why input snapshots should not be turned into a cryptographic monitoring or security mechanism.

### 22.2. Symbolic Links

Symlinks can cause path normalization and snapshotting to behave differently across platforms, and Gradle docs note constraints on symlink handling. If a task tracks files across symlinks, test on the real OS/filesystem and avoid assuming renaming a symlink always equals changing content.

### 22.3. Environment-specific Paths

If a task output writes an absolute workspace path into a file, `PathSensitivity.NONE` on the input file is **not enough** to ensure relocatability. Absolute paths must be modeled if they affect the output, or the output must be designed without embedding machine-specific data.

### 22.4. Encoding

`RenderGreeting` uses UTF-8 explicitly and writes LF newlines. If a real task takes encoding from user configuration, the encoding name is also a semantic input and needs fingerprinting. Do not rely on the default platform charset if you want reproducible outputs across Windows and Linux.

### 22.5. Timestamps in Generated Files

A generated report containing `LocalDateTime.now()` differs on every task run. If a timestamp is a business requirement, the task needs a modeled time/epoch input or caching/up-to-date disabled by policy instead of faking deterministic behavior.

### 22.6. Network and External APIs

A task calling an API for server-side data without declaring a snapshot/captured response struggles with up-to-date correctness. Separate download/input-resolution tasks into artifact files with explicit metadata, or define the task to always execute if side-effecting/time-sensitive; do not assume Gradle knows server contents from a URL string.

## 23. Optimizing Inputs/Outputs in Multi-project Builds

In a repository with `:core`, `:api`, and `:app`:

- `:core:compileJava` generates class files.
- `:api:compileJava` reads `:core` API/compile classpath.
- `:app:compileJava` reads declared API artifacts/dependencies.
- `:app:jar` needs outputs from the app's own compile/resources tasks.

If `:core`'s internal implementation changes while its public ABI stays the same, incremental compilation and compile-classpath normalization can help limit recompilation in consumers. However, do not claim every implementation change is skipped: annotation processors, constant inlining, Gradle/JDK settings, and dependency semantics can affect the result.

### 23.1. Kotlin DSL Provider Wiring

Pass the output provider from the producer task to the consumer input instead of calling `tasks.getByName(...).outputs.files.singleFile` early. The provider chain preserves producer task information and helps Gradle construct the task graph properly.

### 23.2. Do Not Use Identical File Paths as a Dependency Relationship

If module A generates `build/generated/data.json` and module B reads that exact path without declaring the origin task, Gradle cannot accurately infer the task dependency from the path name alone. This is especially prone to failure when `--parallel` is enabled.

### 23.3. Outputs and Remote Cache

For outputs to be cacheable across CI agents, you need stable inputs, appropriate path normalization, no embedded machine-specific data or secrets, and no duplicate outputs outside the task. Remote Build Caches should enforce clear trust/access policies and never download untrusted artifacts and execute them as code.

## 24. Frequently Asked Questions

### 24.1. Are Up-to-date Checks Enabled Automatically?

Yes, for tasks with sufficient metadata; Gradle enables incremental builds by default. There is no required flag like `--enable-up-to-date`, but the task author must declare inputs/outputs accurately.

### 24.2. Will Every Task Be `UP-TO-DATE` on the Second Run?

No. A task might have no outputs, side effects, dynamic inputs, modified/deleted outputs, `NO-SOURCE`, or conditions forcing re-execution. The outcome depends on task type and build history.

### 24.3. If a Task Uses `@InputFile`, Does It Still Need `@OutputFile`?

Yes, if the goal is to track/determine valid outputs for skipping. Inputs only identify data sources; Gradle also needs to know what the task produces and verify output state.

### 24.4. How Do `@InputFile` and `@InputFiles` Differ?

`@InputFile` is for a **single** file, typically with `RegularFileProperty`; `@InputFiles` is for a `ConfigurableFileCollection` or file tree. Both support path normalization.

### 24.5. Does `InputDirectory` Include Files Inside the Directory?

Gradle tracks the tree contents of a directory input according to snapshot semantics. However, if a task only cares about a subset, declaring a specific file collection is better than putting a huge entire directory into inputs unnecessarily.

### 24.6. Does `OutputDirectory` Automatically Create the Directory?

Do not rely on the annotation to create the directory. The task action must create directories/files as needed (such as `target.parentFile.mkdirs()`), or use a suitable task API with built-in output creation behavior.

### 24.7. Is `doLast` Automatically Tracked as Output?

Gradle may inspect task implementation/action code, but `doLast` does not automatically declare files read or written by the action. Ad-hoc tasks must still use `inputs.*` and `outputs.*` accurately.

### 24.8. Does Editing `build.gradle.kts` Always Re-run Every Task?

No. Configuration changes may force reconfiguration, yet tasks whose inputs, outputs, and implementation remain unchanged can still be up-to-date. If the task action itself or configuration affecting its fingerprint changes, the task may rerun.

### 24.9. Does an Up-to-date Task Mean the Code Is Correct?

No. It only reflects a conclusion based on **modeled inputs/outputs** and history. If metadata is missing, a task can skip falsely. Tests, validation, and security reviews are separate responsibilities.

### 24.10. Is `clean` Needed for Daily Builds?

Usually not. Running `clean` destroys output state in `build/`, losing up-to-date benefits (though Build Cache may still restore). Use `clean` when investigating stale outputs, before specific release policies, or to verify reproducibility.

### 24.11. Why Does `FROM-CACHE` Appear After `clean`?

Because a cacheable task has a matching output entry in the Build Cache. It is not a local output remaining on disk, and should not be confused with `UP-TO-DATE`.

### 24.12. If Configuration Cache Is Reused, Can a Task Still Run?

Yes. Configuration cache reuse only avoids the configuration phase. If a task input changed, the execution action can still run.

### 24.13. Should `@CacheableTask` Be Added to Every Task?

No. A task must be deterministic, side-effect free outside declared outputs, have complete inputs, and declare appropriate outputs. Publishing, deploying, sending notifications, or time-sensitive tasks should not be cached just for speed.

### 24.14. Why Can `@PathSensitive.NONE` Be Dangerous?

If the output depends on the input name/path yet normalization ignores the path, Gradle may treat two input locations as equivalent despite differing output semantics. Use `RELATIVE`/`NAME_ONLY`/`ABSOLUTE` according to the actual use case.

### 24.15. Do `@Optional` and `@SkipWhenEmpty` Have the Same Meaning?

No. Optional allows a property/file to be absent; SkipWhenEmpty says the task does not need to execute when the source file set is empty per semantics. Do not use them interchangeably.

### 24.16. Is `InputChanges` Required to See `UP-TO-DATE`?

No. `@Input`/`@Output` is enough for Gradle to skip the entire task when unchanged. `InputChanges` is only needed when you want to process a **subset** of input files instead of all of them when the task must run.

### 24.17. Can Gradle TestKit Be Used to Test Custom Tasks?

Yes. A functional test can run a fixture build twice, assert `SUCCESS` then `UP_TO_DATE`, change an input and assert re-execution, and delete an output and assert recomputation. This is more valuable than testing only helper methods.

## 25. Functional Testing Suggestions with Gradle TestKit

In a real Gradle plugin project (with `java-gradle-plugin`/TestKit on the classpath), you can write a Java 17/JUnit functional test like:

~~~java
BuildResult first = GradleRunner.create()
        .withProjectDir(projectDir.toFile())
        .withArguments("renderGreeting")
        .withPluginClasspath()
        .build();

BuildResult second = GradleRunner.create()
        .withProjectDir(projectDir.toFile())
        .withArguments("renderGreeting")
        .withPluginClasspath()
        .build();

assertEquals(
    TaskOutcome.UP_TO_DATE,
    second.task(":renderGreeting").getOutcome()
);
~~~

**This is a test fragment**, not a standalone compilable Java class: it requires imports, TestKit/Gradle plugin fixture setup, and task definition files in a temporary project. It illustrates asserting **behavior** rather than parsing logs; `TaskOutcome.UP_TO_DATE` is the appropriate enum status.

In a complete test suite, include cases for:

1. First run produces valid output.
2. Second run is `UP-TO-DATE`.
3. Changing scalar input -> task `SUCCESS`, output changes.
4. Changing file input -> task `SUCCESS`, output changes.
5. Deleting output -> task action runs or restores from cache per policy.
6. Verifying `copyGreeting` runs in the right order when requesting only the consumer task.
7. Testing on both Windows and Linux if path/line-ending handling matters.
8. Testing cacheability separately if the task is annotated `@CacheableTask`.

Do not test for the `BUILD SUCCESSFUL` text and assume the task was up-to-date: the task could have re-run and the build would still succeed.

## 26. Code Review Checklist for Custom Tasks

1. The task has a clear single purpose and clear output ownership.
2. Every property **affecting output** is declared with `@Input` or the corresponding file input annotation.
3. No excessive inputs that do not affect output are declared.
4. File inputs have `PathSensitivity` matching output semantics.
5. Classpaths use `@Classpath`/`@CompileClasspath` when appropriate.
6. Optional/empty file inputs are modeled accurately.
7. Output file/directory is declared and the action writes to the right location.
8. No output overlaps between tasks.
9. The task action does not read hidden `Project`/env/network directly; uses managed properties/Providers.
10. Configuration and execution phases are separated.
11. `tasks.register`/`tasks.named`/`configureEach` are used instead of eager APIs.
12. Producer outputs are wired to consumer inputs via `TaskProvider.flatMap`.
13. Outputs are deterministic for identical declared inputs; unmodeled randomness/timestamps are avoided.
14. If `@CacheableTask`, cache security/relocatability and absence of side effects are verified.
15. If `InputChanges`, `ADDED`/`MODIFIED`/`REMOVED` and non-incremental fallback are handled.
16. Output states are observed using `--info`, not inferred from build duration in seconds.
17. Second unchanged run, changed input, and deleted output are tested.
18. In unit/functional tests, `TaskOutcome.UP_TO_DATE` is asserted instead of just `BUILD SUCCESSFUL`.
19. Up-to-date checks are kept distinct from Build Cache and Configuration Cache.
20. `clean` is avoided on every run unless needed; incremental builds are leveraged.
21. When upgrading Gradle Wrapper, task validation, caching, and execution history behavior are checked.
22. Do not pretend a task mutating remote state is a pure output task.
23. Generated artifacts live under `layout.buildDirectory`, not inside the source tree.
24. Encoding, newlines, and path normalization are checked on target CI/OS.
25. Build cache/repository permissions and secrets are protected.

## 27. Practice Exercises and Answers

**Question 1.** A task reads `config.json` and generates a report, but only annotates the report with `@OutputFile`. What happens if `config.json` changes?

**Answer:** Gradle may falsely treat the task as `UP-TO-DATE` because the input was not declared. `@InputFile` is needed for the config file with appropriate path normalization.

**Question 2.** A task has `@InputFile` and `@OutputFile`; when run twice without changes, what is the second run typically like?

**Answer:** `UP-TO-DATE` if history is valid, the output still matches, and no other factor forces execution.

**Question 3.** How does `@Input` differ from `@InputFile`?

**Answer:** `@Input` is for property values, whereas `@InputFile` is for a file's content/location under file fingerprinting. Do not misuse `@Input` with `RegularFileProperty`.

**Question 4.** Why is `TaskProvider.flatMap { it.outputFile }` important?

**Answer:** It lets the consumer input reference the producer's output provider and carries metadata so Gradle automatically infers the task dependency.

**Question 5.** Does `mustRunAfter(producer)` ensure the producer executes when only the consumer task is invoked?

**Answer:** No, it only constrains ordering when the producer is already in the graph. Use `dependsOn` or Provider origin.

**Question 6.** Should two runs differing only in `-PgreetingPerson=Mai` invalidate the task?

**Answer:** Yes, if `person` is a declared `@Input` and its value changed.

**Question 7.** If the generated file is deleted while inputs remain unchanged, is the task still `UP-TO-DATE`?

**Answer:** Normally no; Gradle needs to recreate or restore the output, either by running the action or restoring from cache.

**Question 8.** How does `UP-TO-DATE` differ from `FROM-CACHE`?

**Answer:** `UP-TO-DATE` relies on outputs/history still valid in the workspace; `FROM-CACHE` retrieves outputs from the Build Cache when a task is cacheable.

**Question 9.** Does `--no-build-cache` disable up-to-date checks?

**Answer:** No, the two mechanisms are independent.

**Question 10.** If the Configuration Cache is reused, is the task action guaranteed to be skipped?

**Answer:** No. That cache only optimizes configuration; the task is still evaluated against its inputs/outputs.

**Question 11.** Is `@InputChanges` necessary for a single template -> single report task?

**Answer:** Usually no. You can regenerate the entire report when the template changes; when unchanged, up-to-date checks already skip it.

**Question 12.** When an incremental input file is deleted, what should the task do?

**Answer:** Handle `ChangeType.REMOVED` and delete the corresponding output to avoid stale outputs.

**Question 13.** When an input directory has 1,000 files, does `@InputDirectory` mean the task automatically processes only 1 modified file?

**Answer:** No. Gradle knows the task is invalidated, but for the task action to do less work, you must implement `InputChanges` yourself or optimize processing.

**Question 14.** When is `@PathSensitive(NONE)` appropriate?

**Answer:** When the input's location/filename does not affect the output, and only file content matters.

**Question 15.** Why shouldn't a task use `LocalDateTime.now()` in its output while still carrying `@CacheableTask`?

**Answer:** Identical declared inputs can produce different bytes over time; the task is nondeterministic, and caching/up-to-date can be wrong if time is not modeled.

**Question 16.** Can a task with no outputs be skipped as up-to-date by Gradle just like a file-producing task?

**Answer:** Usually no. A task needs outputs for Gradle to evaluate whether work can be reused via the up-to-date mechanism.

**Question 17.** Does using `outputs.upToDateWhen { false }` help a task achieve more cache hits?

**Answer:** No. It forces Gradle not to treat the output as up-to-date; it is not a caching-enhancement technique.

**Question 18.** What does Java 17 `GreetingReader` print when the file is generated with default person `Lan`?

**Answer:** One line: `Xin chào, Lan!`.

**Question 19.** If a task has a missing `@Optional` input, what happens if the action calls `.get()`?

**Answer:** It can still fail if the property is absent; the task action must check `orNull`/`isPresent`.

**Question 20.** How can Build Cache help on a fresh CI job if no task history exists?

**Answer:** For a cacheable task with a matching cache key/entry, Gradle can restore the output `FROM-CACHE` even though the workspace has no prior history.

## 28. Summary Diagram

~~~text
                 Configuration phase
  settings/build scripts + tasks/register/providers
                         |
                         v
                  Task graph ready
                         |
                         v
                    Execution phase
                         |
                   Task selected
                         |
                         v
         Declared input/output snapshots
                         |
                         v
              Are outputs up-to-date?
                   /           \
                YES             NO
                |                |
                v                v
           UP-TO-DATE        Is task cacheable,
            skip action      is Build Cache hit?
                                /     \
                              YES      NO
                               |        |
                               v        v
                          FROM-CACHE   Run @TaskAction
                          restore      (full or incremental
                          outputs       with InputChanges)
                                            |
                                            v
                                   Record new fingerprints
                                            |
                                            v
                                        Downstream
                                       consumer tasks
~~~

Looking at the diagram:

- Being marked `UP-TO-DATE` means the action does not run and no cache restore is needed.
- `FROM-CACHE` means outputs are restored from a cached result with the same key, without running the action.
- If the task action runs, it can be full or incremental depending on file changes and the task implementation.
- If a task has no outputs, do not expect the same cache/up-to-date diagram to apply as for a file-generating task.
- Configuration Cache, if enabled, sits in a separate optimization branch for the configuration phase.

## 29. Official Documentation and References

1. Gradle — Incremental build: https://docs.gradle.org/current/userguide/incremental_build.html
2. Gradle — Incremental builds and build caching basics: https://docs.gradle.org/current/userguide/gradle_optimizations.html
3. Gradle — Implementing Custom Tasks: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
4. Gradle — Advanced Tasks / Incremental tasks: https://docs.gradle.org/current/userguide/custom_tasks.html
5. Gradle — Best Practices for Tasks: https://docs.gradle.org/current/userguide/best_practices_tasks.html
6. Gradle — Creating and Registering Tasks: https://docs.gradle.org/current/userguide/writing_tasks.html
7. Gradle — Lazy Configuration: https://docs.gradle.org/current/userguide/lazy_configuration.html
8. Gradle — Build Cache Concepts: https://docs.gradle.org/current/userguide/build_cache_concepts.html
9. Gradle — Task Output Caching: https://docs.gradle.org/current/userguide/build_cache.html
10. Gradle — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
11. Gradle — Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
12. Gradle — Task Input/Output annotations API: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/package-summary.html
13. Gradle — PathSensitive annotation: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitive.html
14. Gradle — InputChanges API: https://docs.gradle.org/current/javadoc/org/gradle/work/InputChanges.html
15. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
16. Gradle — Gradle TestKit: https://docs.gradle.org/current/userguide/test_kit.html

**Version note:** `/current/` links reflect current Gradle documentation. For a specific repository, verify the **Gradle Wrapper** version, Java toolchain, and Gradle task/plugin APIs before copying examples. `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, and `SKIPPED` are conditional real states, not promises that every run will yield the exact same status.

**Conclusion:** An accurate input/output model is the **foundation of both correctness and incremental build performance**. A well-designed task declares all semantic inputs, owns only its own outputs, uses Providers to connect with producers, handles all reported changes, and verifies behavior across multiple builds. Only then can Gradle safely decide when to run an action and when results can be reused.
