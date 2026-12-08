# Impact of File Content, Paths, and Properties on Task State in Gradle

## 1. Overview in the Incremental Build Topic

**Incremental build** is Gradle's ability to avoid recomputing results that are still valid. A single Gradle run can include executed tasks, `UP-TO-DATE` tasks, `FROM-CACHE` tasks, `NO-SOURCE` tasks, or `SKIPPED` tasks. What determines this is not whether “source code looks similar,” but the **inputs/outputs contract** and the execution information Gradle records.

When a custom task author declares inputs incorrectly, two error categories arise:
- **Unnecessary re-runs:** editing an unrelated file or moving the checkout root path causes the task to re-run.
- **False skips:** a file or flag affecting the output changed, yet the task stays `UP-TO-DATE`, producing stale artifacts.

This lesson explains the three biggest influences on task state:

1. **File content:** bytes of sources, templates, configs, resources, or JAR dependencies.
2. **Paths:** full path, relative path, file basename, or ignoring the path.
3. **Properties:** scalar values such as `mode`, `recipient`, `targetJavaVersion`, compiler options, charset, environment-derived settings, and tool versions.

Other factors also matter: **task implementation**, task actions, declared outputs, build cache, Gradle history, and `onlyIf` conditions.

### 1.1. Lesson Objectives

After studying, you will:
- Understand input/output fingerprints and predict up-to-date check outcomes.
- Properly use `@Input`, `@InputFile`, `@InputFiles`, `@InputDirectory`, `@OutputFile`, and `@OutputDirectory`.
- Choose properly among `PathSensitivity.ABSOLUTE`, `PathSensitivity.RELATIVE`, `PathSensitivity.NAME_ONLY`, and `PathSensitivity.NONE`.
- Distinguish file contents, file paths, and `Property<String>`; avoid undeclared inputs.
- Understand normalization of line endings, empty directories, and the Java classpath.
- Run a **Gradle Groovy DSL and Java 17** example with exact stdout results.
- Use `InputChanges` for per-file incremental execution, including adds/modifies/removals.
- Recognize `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and reasons tasks re-run.
- Debug with `--info`, `--rerun-tasks`, compare output contents, and test multiple scenarios.

This lesson uses a JDK 17-compatible Gradle Wrapper. On Linux/macOS run `./gradlew`; on Windows PowerShell run `.\gradlew.bat`.

## 2. Task Inputs and Outputs: Simple Model

A task typically transforms:

~~~text
Input files + input properties + implementation
                     |
                     v
                Task action
                     |
                     v
              Output file / dir
~~~

Example:

~~~text
inputs/template.txt          = "Hello, {name}!\n"
recipient                    = "Gradle"
prefix                       = "Result: "
task                         = renderMessage
build/generated/message.txt  = "Result: Hello, Gradle!\n"
~~~

Gradle records input fingerprints before running the task, then output snapshots after the task finishes successfully. Next time, Gradle compares:
- Input property names and values.
- Input files and whichever path/content components the normalization policy specifies.
- Task action/implementation fingerprint.
- Output properties and existing output states.
- Other execution conditions such as forced reruns, skip predicates, and cache.

If everything still matches, Gradle can skip running `TaskAction`:

~~~text
> Task :renderMessage UP-TO-DATE
~~~

**This is not a business-logic test.** Gradle trusts the contract you declare. If the task action reads something not declared as an input, snapshots cannot guarantee a correct result.

### 2.1. Task-level Incremental Builds Do Not Require Enabling the Build Cache

Gradle performs up-to-date checking by default. A custom task with valid input/output declarations can be `UP-TO-DATE` even if you do not pass `--build-cache`.

### 2.2. Tasks Without Declared Outputs

~~~groovy
tasks.register('printHello') {
    doLast {
        println 'Hello'
    }
}
~~~

This task only prints to the console and declares no output. Gradle has no output artifact to verify completion, so the task typically runs every time it is requested. Do not declare a “fake” output file just to force it `UP-TO-DATE`. If a real file is generated, declare that exact file.

### 2.3. Fingerprints Are Not Just File Hashes

Even when input bytes are unchanged, Gradle may see that the task implementation changed because you edited custom task source or build logic. If outputs are missing, altered outside Gradle, or a configuration property changes, the task also has reason to re-run.

### 2.4. Metadata-based Fingerprint Optimization

Gradle snapshots file contents yet can reuse old fingerprints when metadata such as `lastModified` and `size` indicate the file has not changed. If a tool edits bytes while deliberately preserving both mtime and size, Gradle might miss the change in some cases. **Never fake mtimes** to bypass Gradle file checks; doing so makes builds unreliable.

## 3. How Do File Contents Change?

Suppose `inputs/template.txt` initially contains:

~~~text
Hello, {name}!
~~~

Output:

~~~text
Result: Hello, Gradle!
~~~

After editing the file to:

~~~text
Welcome, {name}!
~~~

the task reading the new content must produce:

~~~text
Result: Welcome, Gradle!
~~~

If the input is declared `@InputFile`, Gradle detects the changed input file content and re-evaluates the task.

| Change | Typical Impact |
| --- | --- |
| Edit text, add/remove a line | File contents fingerprint differs, task must re-evaluate |
| Change charset bytes | Can cause fingerprint to differ |
| Change CRLF↔LF | Usually different contents, unless special normalization applies |
| Touch mtime only, identical bytes | Not necessarily out-of-date |
| Delete required input file | Input validation may fail |
| Edit file read by task action without declaring input | Gradle may falsely report `UP-TO-DATE` |
| Copy file to another path with same bytes | Depends on path sensitivity |
| Add file to file collection | Input set changes |
| Edit file outside declared input set | Does not automatically affect task |

### 3.1. `@InputFile` Is Not `@Input Property<String> path`

**Correct** when the action reads the template's bytes:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.NONE)
abstract RegularFileProperty getTemplateFile()
~~~

**Wrong** if tracking only a path string:

~~~groovy
@Input
abstract Property<String> getTemplatePath()
~~~

If `templatePath` remains `inputs/template.txt` while the bytes inside change, the `@Input` string value is identical. Gradle does not automatically snapshot file contents from a string input. An appropriate file-input property is required.

**Do not attach `@Input` directly to a `File` type** as a substitute for a file snapshot; use `@InputFile` or `@InputDirectory`/`@InputFiles`.

### 3.2. Common Annotations

| Annotation | Common Type | Meaning |
| --- | --- | --- |
| `@Input` | `Property<String>`/`Property<Boolean>`, number, enum | Scalar task input |
| `@InputFile` | `RegularFileProperty` | Single input file |
| `@InputFiles` | `ConfigurableFileCollection` | File collection |
| `@InputDirectory` | `DirectoryProperty` | Input tree |
| `@OutputFile` | `RegularFileProperty` | Output file |
| `@OutputDirectory` | `DirectoryProperty` | Output directory |
| `@Nested` | Nested annotated bean | Group of input properties |
| `@Internal` | Property not affecting output | Not fingerprinted |
| `@Optional` | Input/output modifier | Permits absence when valid |
| `@Incremental` | File input/dir | Supports `InputChanges` |
| `@SkipWhenEmpty` | File input/dir | `NO-SOURCE` if empty per rules |

Over-declaring inputs is also harmful: the task will re-run whenever things that do not affect the result change. Declare **what is sufficient and accurate**, not “as many inputs as possible.”

## 4. Paths and `PathSensitivity`

Gradle separates path normalization from content hashing. Each input file can have its path compared under one of four policies:

| Enum | Path Portion Considered | Appropriate Scenario |
| --- | --- | --- |
| `PathSensitivity.ABSOLUTE` | Entire absolute path | Very rare; output genuinely depends on absolute location |
| `PathSensitivity.RELATIVE` | Relative path from input root | Source/resources tree preserving hierarchy |
| `PathSensitivity.NAME_ONLY` | Basename only | Only when file/directory name suffices for identity |
| `PathSensitivity.NONE` | Path ignored, contents still checked | A template/config file whose path is unused |

### 4.1. `ABSOLUTE`: Makes Projects Hard to Relocate

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.ABSOLUTE)
abstract RegularFileProperty getConfig()
~~~

If identical bytes reside at:
- `/home/alice/work/config.json`.
- `/agent/project/config.json`.

then the full paths differ; the task can go out-of-date or the build cache key cannot be reused across workspace roots. The default path sensitivity when unannotated can be `ABSOLUTE`.

**Use `ABSOLUTE` only** when the output genuinely depends on the absolute location. It is usually better to **keep absolute paths out of outputs** so caches are relocatable and machine details aren't leaked.

### 4.2. `RELATIVE`: Meaningful Directory Structure

Input:

~~~text
inputs/pages/
├── docs/intro.txt
└── guide/intro.txt
~~~

Output:

~~~text
build/upper/
├── docs/intro.txt
└── guide/intro.txt
~~~

Even though both files share the basename `intro.txt`, the directory path distinguishes them. Moving `docs/intro.txt` to `archive/intro.txt` must also change the output mapping.

~~~groovy
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getInputDirectory()
~~~

From a different checkout root preserving the relative structure, normalized input paths can be equivalent.

### 4.3. `NAME_ONLY`: Don't Accidentally Drop Folder Identity

`PathSensitivity.NAME_ONLY` checks only file/directory names, ignoring full relative hierarchy. If the action creates output files based on relative paths, `NAME_ONLY` is wrong. It easily causes ambiguity when two files at `a/config.yml` and `b/config.yml` share a basename.

Choose `NAME_ONLY` only when the **bare name** truly provides enough information to determine output and the file set has no meaningful collisions.

### 4.4. `NONE`: Path-independent Tasks

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.NONE)
abstract RegularFileProperty getTemplateFile()
~~~

When a task only reads a file's bytes without using its name or path in the output, `NONE` is a good choice. Moving the file to another folder with identical bytes **is not** a meaningful input change.

However, **`NONE` does not ignore contents**: changing the file from `Hello` to `Welcome` still requires re-evaluation.

**Do not choose `NONE`** if:
- The task inserts the file name/path into a generated report.
- The output directory tree depends on the input relative path.
- The resource name is part of a key.
- Two files with identical contents but different identities produce different outputs.

### 4.5. Decision Rules

For **a single input file** whose content alone is used → usually `NONE`.

For a **directory tree** needing its relative layout preserved → usually `RELATIVE`.

For a **Java classpath** → use dedicated `@Classpath`/`@CompileClasspath`.

Use `ABSOLUTE`/`NAME_ONLY` only when the corresponding semantics truly apply. Path normalization is not a “speed-up switch”; it is part of the **result contract**.

## 5. Scalar Properties Changing Task State

A task may require configurations such as:

~~~text
recipient = "Gradle"
prefix    = "Result: "
mode      = "normal"
encoding  = "UTF-8"
~~~

A `Property<String>` affecting the output should be annotated:

~~~groovy
@Input
abstract Property<String> getRecipient()
~~~

With the Gradle Provider API:

~~~groovy
recipient.set(
    providers.gradleProperty('recipient').orElse('Gradle')
)
~~~

Passing `-Precipient=Lan` makes the input value differ from baseline. Gradle can re-run the task even when input template bytes and path remain unchanged.

### 5.1. Hidden Inputs from Environment

**Wrong in the input model:**

~~~groovy
doLast {
    def mode = System.getenv('BUILD_MODE')
    // mode affects output but is not declared as a task input.
}
~~~

**Better:** retrieve `mode` via `providers.environmentVariable('BUILD_MODE')` and assign it to an `@Input Property<String>` on a typed task. Providers keep lazy/configurable semantics; the primary rule is that **values affecting output are declared in the input model**.

### 5.2. Which Task Properties Are Not Inputs?

If `verbose` only alters logging verbosity without altering artifact bytes, declaring it `@Input` can cause pointless reruns. Use `@Internal`/`@Console` as appropriate. Conversely, marking an output-affecting `mode` as `@Internal` risks stale results.

### 5.3. Nested Properties and Completeness

If a task has many options (language, compress, includeHeaders), use a `@Nested` bean with annotated getters inside. Do not pass an arbitrary mutable object into `@Input` without a reliable serialization/fingerprint model.

### 5.4. Task Implementation Is Also Fingerprinted

Editing the class, task action, or implementation classpath can cause Gradle to treat the task logic as changed. That is why inspecting `--info` helps during debugging: task re-execution may stem from an implementation change rather than template content.

## 6. Complete Hands-on Lab: Groovy DSL and Java 17

The lab includes:
- A Gradle task generating a UTF-8 file from a template.
- An input file with `@PathSensitive(NONE)`.
- Two scalar `@Input` properties: `recipient` and `prefix`.
- An `@OutputFile`.
- A Java 17 program printing the exact output file.
- Controlled steps to vary contents, paths, and properties.

### 6.1. Structure

~~~text
incremental-lab/
├── settings.gradle
├── build.gradle
├── inputs/template.txt
├── src/main/java/demo/MessageViewer.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Requires a JDK 17-compatible Gradle Wrapper. If missing, run `gradle wrapper` using an installed Gradle CLI to generate the files and commit them. No external dependencies or plugins are needed.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'incremental-lab'
~~~

### 6.3. `inputs/template.txt`

~~~text
Hello, {name}!
~~~

Save as UTF-8 with a trailing newline.

### 6.4. `build.gradle` — Complete File

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class RenderMessageTask extends DefaultTask {

    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getTemplateFile()

    @Input
    abstract Property<String> getRecipient()

    @Input
    abstract Property<String> getPrefix()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void render() {
        Path input = getTemplateFile().get().asFile.toPath()
        String template = Files.readString(
            input,
            StandardCharsets.UTF_8
        ).stripTrailing()

        String result = getPrefix().get()
            + template.replace('{name}', getRecipient().get())
            + '\n'

        Path output = getOutputFile().get().asFile.toPath()
        Files.createDirectories(output.getParent())
        Files.writeString(
            output,
            result,
            StandardCharsets.UTF_8
        )
    }
}

tasks.register('renderMessage', RenderMessageTask) {
    group = 'documentation'
    description = 'Render a UTF-8 message'

    def path = providers.gradleProperty('templatePath')
        .orElse('inputs/template.txt')
        .get()

    templateFile.set(layout.projectDirectory.file(path))
    recipient.set(
        providers.gradleProperty('recipient').orElse('Gradle')
    )
    prefix.set(
        providers.gradleProperty('prefix').orElse('Result: ')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/message.txt')
    )
}
~~~

**Explanation:**

1. Core plugin `base` provides the `clean` task without downloading external dependencies.
2. `RenderMessageTask` is a custom typed task.
3. `@InputFile` makes Gradle snapshot template bytes.
4. `PathSensitivity.NONE` is valid because the action does not use the file path or name when computing the result.
5. `recipient` and `prefix` carry `@Input`; changing values must affect task state.
6. `outputFile` is an `@OutputFile` tracked by Gradle and created under `build/`.
7. `Files.readString/writeString(...UTF_8)` removes default charset dependence.
8. `String.stripTrailing()` is a Java 11+ API, running on JDK 17 and removing trailing whitespace from the template.
9. `TaskAction` appends exactly one `\n` at the end of the output.
10. `tasks.register` does not eagerly create the task.
11. `templatePath` selects the input file; the output does not embed the source path.
12. Does not write to the source tree. No hidden network/timestamp/random inputs.
13. Does not mark `@CacheableTask` just to chase cache hits; this part teaches up-to-date checking first.

### 6.5. `src/main/java/demo/MessageViewer.java`

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class MessageViewer {

    private MessageViewer() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Expected exactly one input file"
            );
        }

        String message = Files.readString(
            Path.of(args[0]),
            StandardCharsets.UTF_8
        );

        System.out.print(message);
    }
}
~~~

This is a Java 17 program independent of the Gradle API. It prints **the exact UTF-8 decoded bytes** from the output file (without adding a newline itself), helping verify results without guessing Gradle log formats.

### 6.6. First Run

~~~bash
./gradlew renderMessage --console=plain
javac --release 17 -encoding UTF-8 -d out src/main/java/demo/MessageViewer.java
java -cp out demo.MessageViewer build/generated/message.txt
~~~

**Exact stdout of the Java program**:

~~~text
Result: Hello, Gradle!
~~~

On the first run when the output does not exist yet, Gradle normally runs the task to create `build/generated/message.txt`. The file ends with LF.

### 6.7. Re-run with Same Inputs

~~~bash
./gradlew renderMessage --console=plain
~~~

If task history and output are valid, Gradle normally reports:

~~~text
> Task :renderMessage UP-TO-DATE
~~~

The task action does not run. This does not require the build cache.

### 6.8. Modify File Contents, Keep Path

Edit `inputs/template.txt` to:

~~~text
Welcome, {name}!
~~~

Run:

~~~bash
./gradlew renderMessage --info
java -cp out demo.MessageViewer build/generated/message.txt
~~~

**Java Stdout**:

~~~text
Result: Welcome, Gradle!
~~~

Because the input content changed, Gradle must re-evaluate the task.

### 6.9. Change `recipient` Property

Keeping template `Welcome, {name}!`:

~~~bash
./gradlew renderMessage -Precipient=Lan --info
java -cp out demo.MessageViewer build/generated/message.txt
~~~

**Java Stdout**:

~~~text
Result: Welcome, Lan!
~~~

Change `prefix`:

~~~bash
./gradlew renderMessage -Precipient=Lan -Pprefix=Note: --info
java -cp out demo.MessageViewer build/generated/message.txt
~~~

**Java Stdout**:

~~~text
Note: Welcome, Lan!
~~~

Input file bytes and path are unchanged; scalar `@Input` values changed so the output must be regenerated.

### 6.10. Change Input Path, Keep Bytes

Create `inputs/template-copy.txt` with identical bytes:

~~~bash
cp inputs/template.txt inputs/template-copy.txt
~~~

PowerShell:

~~~powershell
Copy-Item 'inputs/template.txt' 'inputs/template-copy.txt'
~~~

To ensure the comparison isolates only the path change, run once with default recipient/prefix and then select the copy:

~~~bash
./gradlew renderMessage --info
./gradlew renderMessage -PtemplatePath=inputs/template-copy.txt --info
~~~

The task has `@PathSensitive(NONE)`, the action does not print path/name into output, and both files have identical contents. Therefore, a path-only change **does not necessarily** run the task; with all other factors unchanged, the task can be `UP-TO-DATE`.

If you edit task code or delete outputs between the two commands, you introduced another variable and cannot draw conclusions about path sensitivity alone.

### 6.11. Delete Output

~~~bash
./gradlew clean renderMessage
~~~

Or delete `build/generated/message.txt` alone (when there is no user data to keep). Gradle must recreate the output, or restore it if the task is cache-eligible and has a hit. The lab task does not opt into caching, so it normally executes.

### 6.12. Lab Prediction Table

| Action | Meaningful Result |
| --- | --- |
| First run | File contains `Result: Hello, Gradle!` |
| Re-run unchanged | `UP-TO-DATE` if history is valid |
| Change template to Welcome | File contains `Result: Welcome, Gradle!` |
| `-Precipient=Lan` | File contains `Result: Welcome, Lan!` |
| `-Precipient=Lan -Pprefix=Note:` | File contains `Note: Welcome, Lan!` |
| `-PtemplatePath` choosing file with identical bytes | Can be `UP-TO-DATE` with `NONE` |
| Delete output | Task re-runs or restores from cache |
| `--rerun-tasks` | Task action is re-executed |

Do not assert the entire Gradle task log as fixed stdout. The strings above are **contents of the output file / Java `MessageViewer`**, not messages printed by Gradle itself.

## 7. File Collections and Input Directories

Tasks processing multiple files typically need `@InputFiles` or `@InputDirectory`. Suppose:

~~~text
inputs/pages/
├── docs/intro.txt
└── guides/setup.txt

build/upper/
├── docs/intro.txt
└── guides/setup.txt
~~~

Because outputs preserve relative paths, use:

~~~groovy
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSourceDirectory()

@OutputDirectory
abstract DirectoryProperty getDestinationDirectory()
~~~

**`@InputDirectory`** tracks directory contents; **`RELATIVE`** preserves the identity of nested files. Moving `docs/intro.txt` to `archive/intro.txt` is a meaningful change even if bytes match.

### 7.1. Empty Directories

If a task cares only about files, adding an empty directory does not affect output. You can use:

~~~groovy
@InputDirectory
@IgnoreEmptyDirectories
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSourceDirectory()
~~~

`@IgnoreEmptyDirectories` omits empty directory differences when snapshotting inputs. If the task must create empty output directories, using this annotation would be wrong.

### 7.2. No Source

~~~groovy
@InputFiles
@SkipWhenEmpty
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getSourceFiles()
~~~

With an empty file collection, the task can be skipped with `NO-SOURCE`. `@SkipWhenEmpty` also implies `@Incremental` behavior for that input. Do not use it when an empty output is still an artifact that must be generated.

### 7.3. File Collection and Classpath Ordering

`@InputFiles` generally does not carry order semantics like a Java classpath. If a task concatenates multiple files in order, you must control deterministic ordering and model input order appropriately. `@Classpath`, on the other hand, is **order-sensitive**, because Java resolves classes/resources based on entry order.

## 8. Java Classpath Normalization: `@Classpath` and `@CompileClasspath`

Do not use generic `@InputFiles` when the input is truly a Java classpath with distinct semantics.

| Annotation | Used With | Key Point |
| --- | --- | --- |
| `@InputFiles` | Generic file collection | Standard file inputs/path normalization |
| `@Classpath` | Runtime/test/tool classpath | Entry order matters; JAR names/ZIP timestamps can be ignored when semantically irrelevant |
| `@CompileClasspath` | Java compile classpath | Can ignore implementation-only changes that do not affect the ABI |

### 8.1. Runtime Classpath

Changing order from `a.jar:b.jar` to `b.jar:a.jar` can change which class or resource the JVM loads. `@Classpath` recognizes this as a meaningful change.

Gradle normalizes classpath archives so irrelevant ZIP timestamps or internal archive entry ordering cause fewer invalidations. Do not equate that with raw byte equivalence of the JAR.

### 8.2. Compile Avoidance and ABI

When a dependency changes only private implementation without changing its public ABI, Java consumers may not need to be recompiled. `@CompileClasspath` supports ABI-oriented fingerprinting, reducing pointless compile task invalidations.

However, runtime reflection/resources, annotation processors, and plugin-specific compiler behavior can have different requirements. Do not arbitrarily attach `@CompileClasspath` to a tool that reads full JAR contents.

## 9. Content Normalization

### 9.1. `@NormalizeLineEndings`

If a task parses text after normalizing CRLF/LF, you can declare:

~~~groovy
@InputFiles
@NormalizeLineEndings
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getTextFiles()
~~~

Gradle can treat CRLF and LF as the same input for fingerprinting. **Valid only when task output does not depend on the original line-ending bytes.** If a task copies raw bytes preserving CRLF/LF, using this annotation can produce stale outputs.

### 9.2. `@IgnoreEmptyDirectories`

Ignores empty directory nodes, without ignoring file contents or relative file paths. If the action generates outputs even for empty directories alone, do not ignore them.

### 9.3. Runtime Classpath Resource Normalization

Advanced snippet:

~~~groovy
normalization {
    runtimeClasspath {
        ignore 'build-info.properties'
    }
}
~~~

This fits if `build-info` is audit metadata that does not affect runtime test outcomes. **Do not use** if tests read `build-info` to govern behavior. Input normalization must reflect true semantics, not mask arbitrary changes just to raise cache hits.

## 10. Task-level Up-to-date vs Per-file Incremental Processing

A task with `@InputFile`/`@OutputFile` still behaves incrementally at the **task level**: between two unchanged builds, the action is skipped.

However, when one input file changes, that task still processes all files. With thousands of input files, processing only added/modified/removed files requires the **`InputChanges` API**.

Requirements:
- Mark the file input `@Incremental` or `@SkipWhenEmpty`.
- A `@TaskAction` accepts `InputChanges`.
- Call `inputChanges.getFileChanges(inputProperty)`.
- Handle `ADDED`, `MODIFIED`, `REMOVED`.
- When non-incremental, process all input files reported as `ADDED`.
- Have an output mapping and cleanup for removed files.

### 10.1. When Is Processing Non-incremental?

`InputChanges.isIncremental()` can be false when:
- No execution history exists yet.
- `--rerun-tasks` is used.
- Gradle version changed / history is incompatible.
- A scalar `@Input` changed.
- A non-incremental input changed.
- An output was deleted/edited or `upToDateWhen` forced execution.

When false, `getFileChanges` reports every current input file as `ADDED` so the task rebuilds outputs. With `PathSensitivity.NONE`, replacing a file may yield a `REMOVED` + `ADDED` pair instead of `MODIFIED` since path is not used as identity.

## 11. Advanced `InputChanges` Example: Per-file Directory Processing

This is an **extension** to the lab, adding imports at the top of `build.gradle` and the class/task after `plugins {}`. It does not replace `RenderMessageTask`.

### 11.1. Extended Imports

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.util.Locale
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileType
import org.gradle.api.tasks.Incremental
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.IgnoreEmptyDirectories
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.InputChanges
~~~

Imports already present in the main `build.gradle` do not need to be repeated.

### 11.2. Typed Task

~~~groovy
abstract class UppercaseDirectoryTask extends DefaultTask {

    @Incremental
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    @IgnoreEmptyDirectories
    abstract DirectoryProperty getSourceDirectory()

    @OutputDirectory
    abstract DirectoryProperty getDestinationDirectory()

    @TaskAction
    void process(InputChanges inputChanges) {
        Path root = getDestinationDirectory().get().asFile
            .toPath().toAbsolutePath().normalize()
        Files.createDirectories(root)

        inputChanges.getFileChanges(getSourceDirectory()).each { change ->
            if (change.fileType == FileType.DIRECTORY) {
                return
            }

            Path dest = root.resolve(change.normalizedPath).normalize()
            if (!dest.startsWith(root)) {
                throw new GradleException('Invalid output path')
            }

            if (change.changeType == ChangeType.REMOVED) {
                Files.deleteIfExists(dest)
            } else {
                Files.createDirectories(dest.parent)
                String source = Files.readString(
                    change.file.toPath(),
                    StandardCharsets.UTF_8
                )
                Files.writeString(
                    dest,
                    source.toUpperCase(Locale.ROOT),
                    StandardCharsets.UTF_8
                )
            }
        }
    }
}

tasks.register('uppercasePages', UppercaseDirectoryTask) {
    sourceDirectory.set(
        layout.projectDirectory.dir('inputs/pages')
    )
    destinationDirectory.set(
        layout.buildDirectory.dir('upper')
    )
}
~~~

### 11.3. How to Run

Create:

~~~text
inputs/pages/docs/intro.txt      (content hello)
inputs/pages/guides/setup.txt    (content gradle)
~~~

Run:

~~~bash
./gradlew uppercasePages
~~~

Outputs:

~~~text
build/upper/docs/intro.txt       (content HELLO)
build/upper/guides/setup.txt     (content GRADLE)
~~~

These describe file contents, not task stdout.

**Mechanism:**
- `getFileChanges(getSourceDirectory())` uses the managed property annotated `@Incremental`.
- `PathSensitivity.RELATIVE` preserves relative identity when computing `dest`.
- `FileType.DIRECTORY` is skipped because the task processes files only.
- `ChangeType.REMOVED` deletes the corresponding output file.
- `ADDED` and `MODIFIED` write uppercase text using UTF-8.
- `Locale.ROOT` is independent of default locale.
- `startsWith(root)` checks partially against path traversal, though it is not a security sandbox against symlinks/untrusted filesystems.

Try editing one input, adding another, then deleting a third. When Gradle has sufficient incremental history, the task processes only the changed subset rather than all files. If the output dir is deleted, Gradle must rebuild and may report all files as `ADDED`.

If you want to log each change, **put it inside the loop**:

~~~groovy
logger.lifecycle(
    'Changed: ' + change.changeType + ' ' + change.normalizedPath
)
~~~

Do not expect built-in event logs if you haven't added this log statement. When the task is `UP-TO-DATE`, `TaskAction` does not run, so no action event logs appear either.

## 12. Build Cache, Task Outcomes, and Configuration Cache

| Label | Meaning |
| --- | --- |
| `UP-TO-DATE` | Task action skipped via local execution history and unchanged inputs/outputs |
| `FROM-CACHE` | Task output restored from cache |
| `NO-SOURCE` | No source inputs to process |
| `SKIPPED` | Task skipped due to `onlyIf`/`enabled` condition or equivalent |
| `FAILED` | Task validation/action failed |
| No skip label | Task executed |

### 12.1. Build Cache

Run a build that has the `build` task with:

~~~bash
./gradlew build --build-cache
~~~

Gradle can restore outputs of eligible cacheable tasks on cache hits. Custom tasks **do not cache automatically** just by having `@Input`/`@OutputFile`; you must normally opt in with `@CacheableTask` after reviewing determinism, relocatability, side effects, and output ownership.

`FROM-CACHE` differs from `UP-TO-DATE`: cache restoration does not need valid local execution history in the current workspace. The task is reused from normalized inputs, implementation, and the matching cache key.

### 12.2. Relocatability and Path Sensitivity

When moving a project to another workspace root:
- `PathSensitivity.ABSOLUTE` can make input fingerprints differ.
- `RELATIVE`/`NONE` can make normalized fingerprints equivalent.
- However, the new workspace does not automatically have **local task history**, so you won't necessarily see `UP-TO-DATE` on the first run there.
- For cacheable tasks with a cache hit, you may see `FROM-CACHE`.

Do not treat “same file bytes” as a guarantee of cache reuse if task implementation, scalar inputs, or output policy differ.

### 12.3. Configuration Cache

Configuration cache reuses configuration/task graph state, completely separate from:
- Up-to-date checks.
- Build cache.
- File-level incremental `InputChanges`.

A Gradle run might reuse the configuration cache while a new `recipient` still causes `renderMessage` to re-run. Conversely, a configuration cache miss does not force the task action to run if inputs/outputs are still up-to-date.

### 12.4. `--rerun-tasks`

~~~bash
./gradlew renderMessage --rerun-tasks
~~~

Forces task execution without fixing missing input models. For `InputChanges` tasks, this can trigger non-incremental full processing.

### 12.5. `--dry-run`

~~~bash
./gradlew renderMessage --dry-run
~~~

Shows only the task graph, **does not execute actions and does not verify output contents**. It does not substitute for up-to-date experiments or the Java viewer.

## 13. Undeclared Inputs: Why Is a Task Falsely `UP-TO-DATE`?

Common hidden inputs:

| Hidden Input | Consequence | Proper Practice |
| --- | --- | --- |
| Config file read directly by action | File edited but Gradle unaware | `@InputFile` or runtime API `inputs.file` |
| `System.getenv("MODE")` | Env changes without task knowing | Env Provider → `@Input` |
| System property | Mode/tool option hidden | Appropriate Gradle provider/input property |
| External tool version | Tool changes output | Tool classpath/args/implementation tracked |
| Network response | Not reproducible | Explicit snapshot/versioned artifact input or non-cacheable |
| Clock/random | Unstable output | Avoid or design intentional execution semantics |
| Default charset | Output differs across OSes | Pin UTF-8/JDK/toolchain |
| Working directory | Relative paths shift by caller | `layout.projectDirectory` and file properties |
| Relative source file path | Output path depends on path yet fingerprint ignores it | Use `PathSensitivity.RELATIVE` |

Using `@Internal` to hide a missing annotation does not make a task correct. Increasing cache hits by under-declaring inputs can create **wrong outputs**, not optimizations.

## 14. Causes of Unnecessary Re-runs

### 14.1. Overly Broad Input Tree

A task only reads `config.json` yet declares the entire project root as `@InputDirectory`. Any unrelated source or `README` change can trigger invalidation. Narrow the input files.

### 14.2. Default `ABSOLUTE`

Identical sources in two different checkout paths. If the output does not contain absolute paths, use `NONE` or `RELATIVE` appropriately.

### 14.3. Property Changing Every Invocation

A task has `@Input buildTimestamp` while the output does not need a timestamp. When the timestamp changes, the task is always out-of-date. Remove the property if it does not affect outputs, or redesign audit metadata.

### 14.4. Nondeterministic Upstream Generator

A generated JSON file with `generatedAt` changing every run causes downstream file contents to change constantly. Do not teach downstream tasks to ignore content; first stabilize the generator or separate timestamps from build-meaningful artifacts.

### 14.5. Output Overwritten by Another Task

Task A owns `build/generated`, and task B also writes there, causing A to see changed/missing outputs. Fix ownership instead of forcing `upToDateWhen { true }`.

### 14.6. Implementation Changed

Custom plugin/task class changed → Gradle may fingerprint a different task implementation. This is not a file contents/path bug.

## 15. Input/Output Ownership and Producer-Consumer Dependencies

Another task can copy `renderMessage`'s output:

~~~groovy
tasks.register('copyMessage', Copy) {
    from(tasks.named('renderMessage')) {
        rename { 'message-copy.txt' }
    }
    into(layout.buildDirectory.dir('copies'))
}
~~~

`Copy.from(taskProvider)` helps Gradle locate task outputs and infer the producer-consumer dependency. The downstream task does not need to hard-code the input file path.

**Unsafe:**

~~~groovy
tasks.register('copyMessageBad', Copy) {
    from('build/generated/message.txt')
    into('build/copies')
}
~~~

No direct producer relation exists; the file might not exist yet or Gradle may report an implicit dependency problem. `mustRunAfter` does not replace a data dependency.

### 15.1. Do Not Overlap Outputs

One task declaring `@OutputDirectory build/generated` and another declaring `@OutputFile build/generated/message.txt` have overlapping outputs. `Sync`/`clean`/parallel execution/cache snapshots easily conflict. Each task should have its own output directory or file.

### 15.2. New Output Content Affects Downstream

If a producer re-runs yet produces identical bytes, the consumer can remain `UP-TO-DATE`. If producer output bytes differ, the downstream input snapshot changes and must be re-evaluated. This is the core of incremental builds across task chains.

## 16. Diagnosing Task State with Gradle Tools

~~~bash
./gradlew renderMessage --info
./gradlew renderMessage --console=verbose
./gradlew renderMessage --rerun-tasks
./gradlew clean renderMessage
./gradlew tasks --all
./gradlew help --configuration-cache
~~~

- `--info` typically shows why a task is out-of-date, which input property or file input changed, missing outputs, or implementation changes.
- `--console=verbose` helps view task outcomes.
- `--rerun-tasks` forces the task to run, useful when suspecting stale outputs without editing input declarations.
- `clean renderMessage` deletes outputs and recreates them.
- `tasks --all` checks task names.
- `--configuration-cache` tests configuration reuse without replacing up-to-date semantics.

Verify **file contents** with the Java viewer, `sha256sum`, or PowerShell `Get-FileHash`, rather than looking solely at file mtimes. Gradle `--debug` can print sensitive info; be careful when sharing logs or build scans.

### 16.1. Why Shouldn't You Always Run `clean`?

`clean build` is useful for verifying reproducibility or investigating bugs, but deleting local outputs deprives Gradle of many up-to-date opportunities. In CI, you can combine clean verification with the build cache if policy permits; avoid using `--rerun-tasks` on every run unnecessarily.

### 16.2. Output Directory with Newly Added Files

Gradle has a special rule: files added externally to an output directory do not always make a task out-of-date, to avoid unnecessary interference between tasks. This is **not a recommendation** to let multiple tasks share one output directory. Maintaining sole ownership is the safer policy.

## 17. Summary Table of Changes and Results

Assuming the task ran successfully previously, outputs remain valid, and no other cache restoration occurs:

| Change | Impact on Task |
| --- | --- |
| Re-run with nothing changed | `UP-TO-DATE` |
| Change template bytes | Task runs |
| Change `-Precipient` | Task runs |
| Change `-Pprefix` | Task runs |
| Change file path with identical bytes, `NONE` | Can be `UP-TO-DATE` |
| Change file path, `ABSOLUTE` | Task runs |
| Change relative path in input directory with `RELATIVE` | Task runs |
| Touch mtime only, unchanged contents | Usually `UP-TO-DATE` |
| Delete required input file | Validation fails |
| Delete output file | Task runs or restores from cache |
| `--rerun-tasks` | Forced task execution |
| Empty source collection with `@SkipWhenEmpty` | `NO-SOURCE` |
| `onlyIf { false }` | `SKIPPED` |
| Cacheable task with cache hit and missing local output | `FROM-CACHE` |
| Implementation code changed | Can re-run |

There is no single outcome across all machines if builds differ in Gradle version/history, caching enabled, dependencies, or task implementation.

## 18. Exercises and Answers

### Exercise 1 — File Content
**Question:** `template.txt` keeps its name, changing `Hello` to `Welcome`. Does Gradle have grounds to re-run?

**Answer:** Yes, `@InputFile` tracks contents.

### Exercise 2 — Timestamp
**Question:** Only `touch` the input file, leaving bytes identical. Will the task definitely re-run?

**Answer:** No, mtime may trigger a rehash, yet the normalized content fingerprint is unchanged.

### Exercise 3 — Property
**Question:** `recipient` changes `Gradle` → `Mai`, annotated with `@Input`. Result?

**Answer:** The task is deemed out-of-date because the scalar input value changed.

### Exercise 4 — `NONE`
**Question:** Task reads template without caring about name or path. Policy?

**Answer:** `PathSensitivity.NONE`.

### Exercise 5 — `RELATIVE`
**Question:** Task creates output folder structure matching relative input paths. Policy?

**Answer:** `PathSensitivity.RELATIVE`.

### Exercise 6 — `NAME_ONLY`
**Question:** There are `a/x.txt` and `b/x.txt`, and outputs preserve both folders. Should `NAME_ONLY` be used?

**Answer:** No, folder identity matters.

### Exercise 7 — `ABSOLUTE`
**Question:** Same file bytes, yet CI checkout root differs. How does `ABSOLUTE` policy affect it?

**Answer:** Different full paths can cause invalidation/cache misses.

### Exercise 8 — Missing Input
**Question:** Task reads env `MODE` without declaring it. Risk?

**Answer:** Task can falsely be `UP-TO-DATE`; declare Provider + `@Input`.

### Exercise 9 — Missing Output
**Question:** Inputs unchanged, output deleted. Does it stay `UP-TO-DATE`?

**Answer:** Not under normal history; task runs or restores from cache.

### Exercise 10 — Classpath
**Question:** Why does `@Classpath` care about entry order?

**Answer:** JVM class/resource lookup can depend on classpath order.

### Exercise 11 — Compile ABI
**Question:** Dependency changes private method body, preserving public ABI. Can `@CompileClasspath` avoid a rerun?

**Answer:** Yes, in valid compile-avoidance cases.

### Exercise 12 — Normalize Line Endings
**Question:** Task copies raw input bytes verbatim. Should CRLF/LF be ignored?

**Answer:** No, output byte content differs.

### Exercise 13 — `InputChanges`
**Question:** Task processes many files and needs to delete output when source is deleted. What to use?

**Answer:** `InputChanges.getFileChanges` and handle `ChangeType.REMOVED`.

### Exercise 14 — Non-incremental
**Question:** Scalar property changes in an incremental task. Is processing only changed files enough?

**Answer:** No. The task may need a full rebuild because a scalar change can affect every output.

### Exercise 15 — Build Cache
**Question:** Is `FROM-CACHE` an incremental `TaskAction`?

**Answer:** No. Gradle restores cached outputs, normally without running `TaskAction`.

### Exercise 16 — Configuration Cache
**Question:** Does reusing configuration cache imply tasks are `UP-TO-DATE`?

**Answer:** No. Configuration reuse and task input/output fingerprints are two separate concerns.

### Exercise 17 — `@SkipWhenEmpty`
**Question:** With no source files, what is the typical outcome?

**Answer:** `NO-SOURCE` when empty-source conditions hold.

### Exercise 18 — Practice
1. Build the complete Java 17 lab from Section 6.
2. Run the Gradle task twice; verify the second run is `UP-TO-DATE`.
3. Change file content; observe the Java 17 output change.
4. Change `recipient` and `prefix`; compare stdout.
5. Copy template to a new path with identical bytes; test `-PtemplatePath`.
6. Delete output and re-run.
7. Try the advanced `uppercasePages` with `ADDED`/`MODIFIED`/`REMOVED`.
8. Compare `@PathSensitive(NONE)` and `RELATIVE` in meaningful scenarios.
9. Check `--info` when a task reruns.
10. Explain differences between up-to-date, `FROM-CACHE`, configuration cache, and file-level incremental processing.

**Success criteria:** You can explain why each content/path/property change affects task state, pick the right annotations, and have a Java 17 example printing expected stdout.

## 19. Checklist Before Using a Task in a Real Project

- [ ] Input file contents are declared with `@InputFile`/`@InputFiles`/`@InputDirectory`.
- [ ] Scalar options affecting output are properly declared with `@Input`/nested input.
- [ ] Path sensitivity matches semantics: `NONE` for path-independent single files, `RELATIVE` for directory trees.
- [ ] File names/paths are not ignored if outputs depend on them.
- [ ] Default `ABSOLUTE` is not kept unnecessarily.
- [ ] `@Classpath`/`@CompileClasspath` are used for proper JVM classpath behavior.
- [ ] If normalizing CRLF/LF, output genuinely does not depend on original line endings.
- [ ] If ignoring empty dirs, the task does not need to generate empty output folders.
- [ ] If skipping when empty, no artifact needs to be generated on empty input.
- [ ] `InputChanges` tasks handle `ADDED`/`MODIFIED`/`REMOVED` and non-incremental rebuilds.
- [ ] Outputs are clearly declared and have a single owner.
- [ ] No undeclared env/network/time/file inputs exist.
- [ ] Inputs/outputs use Gradle Providers/task dependency wiring where appropriate.
- [ ] Tests cover changing content, path, properties, deleting output, and reruns.
- [ ] Task implementation, compiler/toolchain versions, and generator configs are managed.
- [ ] Cache hits are not treated as proof of business-logic correctness.
- [ ] Missing inputs are not masked with `@Internal` or `upToDateWhen { true }`.
- [ ] Logs/Build Scans do not expose secrets.
- [ ] Release/CI has clear artifact provenance and rebuild policies.

## 20. Official Gradle Documentation

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): input/output declarations, fingerprinting, path sensitivity, normalization.
- [Gradle — Advanced Tasks](https://docs.gradle.org/current/userguide/custom_tasks.html): `InputChanges`/`FileChange`.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache keys, relocatability, and content normalization.
- [Gradle — Incremental Builds and Build Caching Basic](https://docs.gradle.org/current/userguide/gradle_optimizations.html): `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): `NONE`/`RELATIVE` recommendations.
- [Gradle API — PathSensitivity](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitivity.html): `ABSOLUTE`/`RELATIVE`/`NAME_ONLY`/`NONE`.
- [Gradle API — InputChanges](https://docs.gradle.org/current/javadoc/org/gradle/work/InputChanges.html): incremental file event API.
- [Gradle API — SkipWhenEmpty](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/SkipWhenEmpty.html): no-source and incremental semantics.
- [Gradle API — IgnoreEmptyDirectories](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/IgnoreEmptyDirectories.html): ignoring empty directory changes.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): typed tasks/annotations.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): managed properties/Providers.
- [Gradle — Task Validation](https://docs.gradle.org/current/userguide/validation_problems.html): missing inputs/outputs and dependency diagnostics.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse.
