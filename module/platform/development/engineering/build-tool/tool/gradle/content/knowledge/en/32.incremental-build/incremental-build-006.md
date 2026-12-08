# Designing Cacheable Tasks with `@CacheableTask` in Gradle

## Lesson Objectives

A Gradle build can run faster thanks to **up-to-date checks** and the **build cache**, yet these two mechanisms are not the same. When developing a custom task that generates code, transforms content, analyzes documents, or produces artifacts, merely having a **`@TaskAction`** method is not enough for Gradle to reuse results safely. You must declare **all inputs and outputs**, ensure results are **deterministic** (identical inputs produce identical bytes), **relocatable** (changing workspace paths does not alter results), and mark the task type as cacheable with **`@CacheableTask`**.

Conceptual example:

~~~java
@CacheableTask
public abstract class GenerateIndex extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract DirectoryProperty getInputDirectory();

    @Input
    public abstract Property<String> getHeading();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();
}
~~~

These annotations describe part of the **contract with Gradle**. The rest lies in the **`@TaskAction`** code: do not read hidden inputs, do not write outside declared outputs, do not embed timestamps, absolute paths, or random values, and do not rely on unstable file traversal order.

After this lesson, you will be able to:

1. Distinguish **UP-TO-DATE**, **FROM-CACHE**, **EXECUTED**, **NO-SOURCE**, and **SKIPPED**.
2. Explain that a build cache key includes task implementation/actions, input property names/values, output property names, and normalized file snapshots.
3. Know why **`@CacheableTask`** is only a pledge that “this task type can be cached,” while **--build-cache** or **org.gradle.caching=true** enables caching for an invocation.
4. Properly use **`@Input`**, **`@InputFile`**, **`@InputFiles`**, **`@InputDirectory`**, **`@OutputFile`**, **`@OutputDirectory`**, **`@Nested`**, **`@Internal`**, and supporting annotations.
5. Design file input path normalization with **`@PathSensitive(PathSensitivity.RELATIVE)`** so caches can be reused across workspaces.
6. Understand **`@Classpath`**, **`@CompileClasspath`**, **`@IgnoreEmptyDirectories`**, **`@NormalizeLineEndings`**, **`@SkipWhenEmpty`**, and **`@Incremental`** when applicable.
7. Write a custom Gradle task in **Java 17** using **Gradle-managed properties** and completely deterministic transformation code.
8. Run a standalone lab using the Gradle Wrapper and verify outputs from real source files.
9. Compile/run the pure Java algorithm using **`javac`/`java`** with exact stdout, without needing the Gradle API for that step.
10. Demonstrate cache hits via first run, `UP-TO-DATE`, `clean` + `FROM-CACHE`, input modification, and testing in another directory.
11. Understand why overlapping outputs, hidden inputs, environment dependence, or writing outside output directories make caches unreliable.
12. Design TestKit/integration tests for cacheable tasks to verify reproducibility and relocatability.
13. Distinguish the **build cache** from the **configuration cache** and task incremental processing.
14. Decide when **not** to cache, including `Copy`/`Sync` tasks, network calls, releases/uploads, or side-effecting operations.
15. Diagnose disabled task caching, cache misses, or false cache hits using Gradle tools.

The main example uses **Groovy DSL + Java 17**, with a Kotlin DSL section. Requires a **Gradle Wrapper** supporting JDK 17 and core Gradle plugins. The lab needs no Maven Central downloads to compile the app itself because **`buildSrc`** uses **`gradleApi()`** bundled with the Gradle distribution; if the Wrapper distribution isn't on disk yet, network access may still be needed to download Gradle.

---

## 1. Why Design Cacheable Tasks?

Consider the pipeline:

~~~text
src/notes/guide.txt  \
src/notes/intro.txt   ---> GenerateIndex ---> build/generated/index.txt
heading="CACHE DEMO"  /
~~~

Suppose each task run takes 30 seconds, and identical inputs always produce the same `index.txt`. Within the same workspace, after the first run, Gradle can skip subsequent runs if inputs/outputs are unchanged (**UP-TO-DATE**). However, when deleting `build/` or checking out the repository in a fresh workspace, previous local results are gone; with the **build cache** enabled, Gradle can retrieve outputs from a previously cached run (**FROM-CACHE**) instead of re-running.

### 1.1. Three Related Yet Distinct Mechanisms

| Mechanism | What Does It Check? | Typical Indicator | Scope |
| --- | --- | --- | --- |
| **Up-to-date check** | Inputs and outputs against state stored by Gradle in the current workspace | **UP-TO-DATE** | Current workspace/build state |
| **Build cache** | Whether output artifacts exist for the matching cache key | **FROM-CACHE** | Local/remote cache, across workspaces/machines |
| **Incremental task execution** | Which `InputChanges` were added/modified/removed since last run | Task executes processing a subset | Requires `InputChanges` support; not synonymous with cache hit |

**`@CacheableTask`** enables build caching; it **does not automatically make a task run incrementally**. A cacheable task may always re-read all inputs when it executes; that is valid.

### 1.2. Practical Conditions for Reusing Results

A properly cached task typically requires:

- **Task type opt-in** via `@CacheableTask` (or suitable runtime API).
- **Build cache enabled**.
- **All inputs affecting output declared**.
- **All outputs owned by the task declared**.
- **Deterministic output**, free of undeclared randomness/time/environment sources.
- **Inputs properly normalized** so equivalent workspaces share keys.
- **Outputs not overwritten by other tasks**.
- **No Gradle validation problems or cache-disabling conditions**.
- **A cache entry matching the key** for `FROM-CACHE` to occur; on a miss, the task still runs and stores the result.

Therefore **“annotated with `@CacheableTask`” does not guarantee `FROM-CACHE` will appear**.

### 1.3. Non-cacheable Tasks Can Still Be `UP-TO-DATE`

A custom task with valid `@Input`/`@OutputFile` yet without `@CacheableTask` can still be treated as `UP-TO-DATE` by Gradle in the current workspace. After **`clean`**, it must re-execute because the output was deleted; it does not automatically restore from the build cache.

One of the most common misconceptions is seeing **`UP-TO-DATE`** and assuming the build cache worked.

### 1.4. Caching Does Not Prove Code Correctness

If a task has buggy logic and generates an invalid file, the cache can store and repeat **that exact invalid file**. Build cache optimizes reusing declared outputs; it **does not verify correctness** of transformations. Dedicated tests are needed for algorithms and task wiring.

---

## 2. How Is a Build Cache Key Computed?

According to Gradle documentation, a task's cache key depends on components such as:

- **Task implementation** and implementation classpath.
- **Implementations of task actions**.
- **Output property names**.
- **Input property names and values**.
- **Fingerprints/normalized paths/contents of input files**.
- Other relevant build logic/classpath parts affecting execution.

Conceptual representation:

~~~text
cacheKey = H(
    taskTypeImplementation,
    taskActionsImplementation,
    outputPropertyNames,
    inputPropertyNames,
    inputValues,
    normalizedInputFileSnapshots,
    relevantImplementationClasspath
)
~~~

This is an **explanatory model**, not a public hashing API or guaranteed hashing algorithm committed by Gradle. Do not build your own key by hashing only source files and assuming it is safe.

### 2.1. Things Not Necessarily Part of the Cache Key

Gradle can share outputs between **two tasks with different names**, or even different project paths, when task implementations, input/output property contracts, and input fingerprints are compatible. **Task path** is not inherently part of the cache key.

For example, if tasks in **:app** and **:service** both generate a deterministic index with identical inputs, Gradle can reuse the cache entry when conditions match.

**Do not put the task path into the output** if you want identical inputs to yield identical results across projects while task path isn't declared as `@Input`. If the output genuinely needs to vary by module name, declare **moduleName** as an explicit `@Input`.

### 2.2. Output Location Is Usually Not an Input

**Output property names** participate in the cache key, whereas the **absolute output path** is usually not treated as a semantic input. This lets Gradle restore identical bytes to **build/generated/index.txt** in another workspace.

Wrong:

~~~java
content.append(getOutputFile().get().getAsFile().getAbsolutePath());
~~~

if the output is cached without declaring the output path as a meaningful input. It produces different bytes between machine A and machine B even though Gradle believes task inputs match.

**Rule:** the output path is the **destination address for the result**, not content data of the result, unless the API truly requires it and you model it as an appropriate input.

### 2.3. Hidden Inputs Cause False Cache Hits

Example:

~~~java
String locale = Locale.getDefault().toString();
String output = text.toUpperCase();
~~~

If environments have different locales yet Gradle does not know locale is an input, a cache entry can be wrongly reused. Fix with **Locale.ROOT** when business semantics do not depend on locale, or declare locale as `@Input` if it is genuinely an intentional choice.

The same holds for **System.getenv**, **System.getProperty**, **git rev-parse**, **currentTimeMillis**, **Random**, external service responses, current working directory, process command flags, and compiler/tool versions.

### 2.4. Constantly Changing Inputs Cause Constant Cache Misses

If a task accepts **System.currentTimeMillis()** as an input on every run, the key differs every time. That preserves correctness yet destroys caching value. If a timestamp is not a business-level part of the product, **removing the timestamp from the output** is usually better than turning it into `@Input`.

### 2.5. `@CacheableTask` Is Not Automatically Inherited

Per Gradle Build Cache docs, **`@CacheableTask` is not automatically inherited by subclasses** under the annotation's semantics. When defining a custom subclass of a cacheable task class, review its contract and explicitly opt in; never assume every subclass is automatically safe to cache.

---

## 3. Input/Output Annotations to Know

| Annotation | Appropriate Property Type | Effect |
| --- | --- | --- |
| **@Input** | `Property<String>`, `Property<Boolean>`, serializable values | Configuration value affecting output |
| **@InputFile** | `RegularFileProperty`/`File` | Single input file |
| **@InputFiles** | `ConfigurableFileCollection`/`Iterable` files | Multiple input files/directories |
| **@InputDirectory** | `DirectoryProperty`/directory | Single input directory |
| **@OutputFile** | `RegularFileProperty`/file | Single file created and owned by task |
| **@OutputDirectory** | `DirectoryProperty`/directory | Output directory owned by task |
| **@Nested** | Objects/beans containing annotated properties | Gradle deeply fingerprints nested inputs |
| **@Internal** | Task property that is not an input/output | Excluded from fingerprints |
| **@Optional** | Input property that may be absent | Adjusts validation for optional inputs |
| **@LocalState** | Local workspace state | Scratch/state used by task, not cacheable output |
| **@Destroys** | Deleted file/directory | Describes paths deleted by task, aiding scheduling safety |

**Never use `@Internal` on data affecting outputs** just to avoid cache misses. That hides an input from Gradle and can cause wrong cache hits.

### 3.1. Example of a Task with All Essential Data

~~~java
@CacheableTask
public abstract class GenerateIndex extends DefaultTask {

    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract DirectoryProperty getInputDirectory();

    @Input
    public abstract Property<String> getHeading();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();
}
~~~

Getters must be properly annotated; do not attach `@Input` to an arbitrary setter and expect Gradle to recognize it. Gradle validation also checks property types and invalid annotations before the task runs.

### 3.2. Gradle-managed Properties and Lazy Configuration

Prefer:

~~~java
public abstract Property<String> getHeading();
public abstract DirectoryProperty getInputDirectory();
public abstract RegularFileProperty getOutputFile();
~~~

inside an **abstract `DefaultTask` subclass**, letting Gradle generate implementations of managed properties. During task configuration, use **set(...)** with `Provider`/`Directory`/`RegularFile` abstractions, avoiding early path checks or file reads.

### 3.3. File Input Path Sensitivity

File paths can be fingerprinted via:

| PathSensitivity | Meaning | When Appropriate |
| --- | --- | --- |
| **ABSOLUTE** | Entire absolute path treated as input | Only when path truly affects outputs; reduces relocatability |
| **RELATIVE** | Relative path inside input root/collection matters | Source trees, directory inputs where relative layout is meaningful |
| **NAME_ONLY** | Only filename matters | Rare transformations; prone to collisions |
| **NONE** | Path ignored, content only | Independent input file when filename does not affect output |

Gradle best practices generally recommend **`NONE` for standalone files not needing paths** and **`RELATIVE` for input directories/trees**. Do not pick `NONE` for a directory tree where relative paths determine output.

### 3.4. `@PathSensitive(RELATIVE)` Does Not Automatically Make Outputs Relocatable

If input paths are fingerprinted relatively yet the task action still writes **`root.toAbsolutePath()`** into the result file, cache keys match across workspaces while output bytes differ. Therefore **normalization and implementation must match**.

### 3.5. `@Classpath` vs `@InputFiles`

When a task consumes a Java runtime classpath, use:

~~~java
@Classpath
public abstract ConfigurableFileCollection getRuntimeClasspath();
~~~

**`@Classpath`** understands JARs/class directories using Java classpath rules, including classpath ordering and normalizing changes that do not affect semantics. **`@CompileClasspath`** is for tasks whose results depend solely on dependency ABIs, such as compilation avoiding recompiles when a library's implementation changes while its public ABI stays intact.

Do not arbitrarily attach `@CompileClasspath` to a bytecode transformer/runner that needs method bodies: it could ignore significant implementation changes.

### 3.6. `@IgnoreEmptyDirectories`

For an input directory:

~~~java
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
@IgnoreEmptyDirectories
public abstract DirectoryProperty getInputDirectory();
~~~

This annotation prevents fingerprints from being invalidated solely by adding/removing **empty directories** when the task ignores them too. If the output actually lists empty directories, do not ignore them.

### 3.7. `@NormalizeLineEndings`

For text input files, Gradle provides **`@NormalizeLineEndings`** to treat CRLF/LF as equivalent during fingerprinting. **Use only if task output is also independent of the input's line-ending style.** If the task copies raw bytes so output differs when source has CRLF, normalizing fingerprints without normalizing output causes false cache hits.

### 3.8. `@SkipWhenEmpty` and `NO-SOURCE`

FileCollection:

~~~java
@InputFiles
@SkipWhenEmpty
@PathSensitive(PathSensitivity.RELATIVE)
public abstract ConfigurableFileCollection getSourceFiles();
~~~

Can cause the task to be skipped with **`NO-SOURCE`** when no source files match the contract. This suits compilers/transformers that need no output when inputs are absent, yet **does not suit** tasks that must still emit an empty header file when input is empty.

The lab uses **`@InputDirectory`** **without `@SkipWhenEmpty`** because even if the directory has no files, the task still creates an index header. That is a semantic choice, not a missed optimization.

### 3.9. `@Incremental` and `InputChanges`

A task processing files individually can use **`@Incremental`** on file inputs alongside **`InputChanges`** in `@TaskAction` to handle only added/modified/removed files while maintaining output state. That is independent of `@CacheableTask`. A task must ensure a full rebuild when **`InputChanges.isIncremental() == false`**.

---

## 4. Designing Cacheable Tasks: Correctness Criteria

### 4.1. Deterministic Output

Given identical inputs, the task must produce **identical bytes**:

~~~text
Input set A, implementation V1 ---> output bytes X
Input set A, implementation V1 ---> output bytes X
~~~

Never include:
- Current timestamp.
- Random UUIDs.
- Workspace absolute paths.
- Undeclared task path or project name.
- Username/hostname/environment unless controlled as an input.
- Nondeterministic filesystem traversal order.
- Machine-default encoding or locale.

### 4.2. Relocatable Output

A developer checking out at:

~~~text
/home/dev/work/cache-lab
~~~

and CI checking out at:

~~~text
C:\agent\work\cache-lab
~~~

must produce **identical output content** when source bytes and semantic inputs match. Sorting files by **relative path** and using **`/`** for path separators keeps outputs OS-independent.

### 4.3. Complete Input Declaration

If the result reads:
- Text files.
- Config values.
- External templates.
- Tool/version.
- Environment selector.
- Classpath.

each item capable of altering the output must be modeled as an appropriate input. Never read a second file outside `getInputDirectory` without declaring it; never execute scripts over the network if responses lack provenance/versioning.

### 4.4. Complete Output Declaration

If a task generates:
- `index.txt`;
- `metadata.json`;
- `archive.zip`;

declare all three outputs or own a dedicated **`OutputDirectory`** containing them. Never write arbitrarily into source directories, another project's temp folders, or directories overlapping other tasks' outputs.

### 4.5. Output Ownership and Overlapping Outputs

Two tasks writing **`build/generated/index.txt`** or sharing ownership of one output directory prevent Gradle from knowing which file belongs to which task. Gradle can disable caching for tasks with overlapping outputs to prevent wrong cache restoration.

Better:

~~~text
build/generated/indexMain/index.txt
build/generated/indexDocs/index.txt
~~~

with each task owning its own output property. If two tasks need results combined, create a **third aggregation task** consuming both tasks' outputs via the Provider API.

### 4.6. Do Not Rely on Stale Outputs

The task action should write complete outputs **from current inputs**. If an input file disappears, the output must not retain old entries. With `@OutputDirectory`, delete stale files or maintain a dedicated output directory properly managed on full rebuilds. Build cache restores output snapshots, so clear ownership is mandatory.

---

## 5. Complete Java 17 Lab: `@CacheableTask` + Deterministic Index

The lab uses **`buildSrc`** to compile a Java custom task type with the Gradle API. Index generation logic resides in pure Java class **`IndexBuilder`**, allowing independent testing without Gradle via **`javac`/`java`**.

### 5.1. Directory Structure

~~~text
cacheable-task-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/notes/
│   ├── guide.txt
│   └── intro.txt
└── buildSrc/
    ├── build.gradle
    └── src/main/java/demo/cache/
        ├── IndexBuilder.java
        └── GenerateIndex.java
~~~

The **Gradle Wrapper** should be generated via Gradle or taken from a trusted project—never craft the JAR manually. Keep the exact package directories and filenames as shown. **`buildSrc`** is a build-logic project handled automatically by Gradle; code in `buildSrc` serves as task types in the root `build.gradle`.

### 5.2. `settings.gradle`

~~~groovy
rootProject.name = 'cacheable-task-lab'
~~~

### 5.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}

tasks.register('generateIndex', demo.cache.GenerateIndex) {
    group = 'documentation'
    description = 'Generate a deterministic notes index'

    inputDirectory.set(
        layout.projectDirectory.dir('src/notes')
    )
    heading.set('CACHE DEMO')
    outputFile.set(
        layout.buildDirectory.file('generated/index.txt')
    )
}
~~~

The **`base`** plugin provides the **`clean`** task. **`tasks.register`** performs lazy task registration. Gradle loads the typed custom task class from **`buildSrc`** and wires three managed properties.

Property getter names in the task class must be **`getInputDirectory`**, **`getHeading`**, and **`getOutputFile`** so Gradle introspection recognizes them and the Groovy DSL exposes the right accessors.

### 5.4. `buildSrc/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation gradleApi()
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}
~~~

**`gradleApi()`** provides types like `DefaultTask`, `CacheableTask`, `DirectoryProperty`, and `@TaskAction`. It comes from the Gradle distribution and requires no separate external Maven module download.

**`options.release = 17`** requires a compiler supporting Java 17; if the Gradle daemon runs on JDK 17+, this works out of the box. If your team runs Gradle on a newer JDK, you can add a Java toolchain to `buildSrc` to guarantee a compatible compiler.

### 5.5. `src/notes/guide.txt`

Create a UTF-8 file containing:

~~~text
gradle
~~~

### 5.6. `src/notes/intro.txt`

Create a UTF-8 file containing:

~~~text
hello
~~~

Whether the file ends with a newline or not is handled consistently by **`strip()`**. Do not place extra files in `src/notes` if you want to compare outputs exactly against the example.

### 5.7. `buildSrc/src/main/java/demo/cache/IndexBuilder.java`

~~~java
package demo.cache;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

public final class IndexBuilder {
    private IndexBuilder() {
    }

    public static String render(Path root, String heading)
            throws IOException {

        List<Path> files;

        try (Stream<Path> walk = Files.walk(root)) {
            files = walk
                    .filter(Files::isRegularFile)
                    .sorted(Comparator.comparing(path ->
                            root.relativize(path)
                                    .toString()
                                    .replace('\\', '/')
                    ))
                    .toList();
        }

        StringBuilder output = new StringBuilder()
                .append("# ")
                .append(heading)
                .append('\n');

        for (Path file : files) {
            String relativePath = root.relativize(file)
                    .toString()
                    .replace('\\', '/');

            String text = Files.readString(
                    file,
                    StandardCharsets.UTF_8
            ).strip().toUpperCase(Locale.ROOT);

            output.append(relativePath)
                    .append(" = ")
                    .append(text)
                    .append('\n');
        }

        return output.toString();
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: IndexBuilder <notes-directory>"
            );
        }

        System.out.print(
                render(Path.of(args[0]), "CACHE DEMO")
        );
    }
}
~~~

**This is a standalone Java 17 class**, importing no Gradle APIs. Algorithm:

1. Uses **`Files.walk`** to collect files in the input directory.
2. Selects regular files only; empty directories do not appear in output.
3. Sorts by slash-normalized **relative paths**.
4. Reads UTF-8, calls **`strip()`** on leading/trailing whitespace, and **`toUpperCase(Locale.ROOT)`** to avoid OS default locale dependence.
5. Uses fixed **`'\n'`** newlines.
6. Writes no absolute paths, timestamps, random IDs, or current dates into the result.

**Correctness point:** the Gradle task input property marks the **entire directory** as an input; the algorithm reads every regular file inside that directory. No file outside the directory is silently read. Adding a new file updates both the input snapshot and the index.

### 5.8. `buildSrc/src/main/java/demo/cache/GenerateIndex.java`

~~~java
package demo.cache;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.DirectoryProperty;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.IgnoreEmptyDirectories;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.InputDirectory;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateIndex extends DefaultTask {

    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    @IgnoreEmptyDirectories
    public abstract DirectoryProperty getInputDirectory();

    @Input
    public abstract Property<String> getHeading();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void generate() throws IOException {
        Path input = getInputDirectory()
                .get().getAsFile().toPath();

        String content = IndexBuilder.render(
                input,
                getHeading().get()
        );

        Path output = getOutputFile()
                .get().getAsFile().toPath();

        Files.createDirectories(output.getParent());
        Files.writeString(
                output,
                content,
                StandardCharsets.UTF_8
        );

        getLogger().lifecycle(
                "Generated {}",
                output.getFileName()
        );
    }
}
~~~

**Factors enabling cacheability**:

- **`@CacheableTask`** on the **task type**: opts into Gradle output caching.
- **`@InputDirectory`**: every file under the input root is snapshotted; changing any file can change the key.
- **`@PathSensitive(RELATIVE)`**: avoids putting the absolute source root into fingerprints.
- **`@IgnoreEmptyDirectories`**: avoids invalidation on empty folder additions/deletions because `IndexBuilder` omits empty folders from output.
- **`@Input Property<String>`**: changing `heading` changes content, so it must be fingerprinted.
- **`@OutputFile`**: tells Gradle where the artifact lives so it can snapshot/restore it.
- **`@TaskAction`**: runs in the execution phase, never during configuration.
- **Gradle-managed Property APIs**: support lazy configuration and task validation.
- Does not access `Project` inside the task action and writes nothing outside the output property.

**Do not make a Gradle task by putting `@CacheableTask` onto `IndexBuilder`.** `IndexBuilder` is a pure Java utility; only **`GenerateIndex extends DefaultTask`** is the task class.

### 5.9. Running the Lab for the First Time

Linux/macOS:

~~~bash
./gradlew generateIndex --build-cache
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat generateIndex --build-cache
~~~

If sources/outputs have not run yet and no cache entry exists for the key, Gradle **executes** the task. Line printed by the task action:

~~~text
Generated index.txt
~~~

Result file:

~~~text
build/generated/index.txt
~~~

File content (not full Gradle stdout):

~~~text
# CACHE DEMO
guide.txt = GRADLE
intro.txt = HELLO
~~~

Gradle may also print task names and `BUILD SUCCESSFUL`. Do not compare console transcripts verbatim since log levels, daemon state, and caching differ.

### 5.10. Re-running Without Changing Inputs/Outputs

~~~bash
./gradlew generateIndex --build-cache
~~~

Gradle normally reports:

~~~text
> Task :generateIndex UP-TO-DATE
~~~

Because the output still exists and fingerprints have not changed, the task action does not run; **there is no new `Generated index.txt` line** from `@TaskAction`. This is an **up-to-date check**, not `FROM-CACHE`.

### 5.11. Running `clean` and Requesting the Same Output Again

~~~bash
./gradlew clean generateIndex --build-cache --info
~~~

Since **`clean`** deletes `build/`, the local output is gone, yet if the prior run's cache entry was stored and remains valid, Gradle normally reports:

~~~text
> Task :generateIndex FROM-CACHE
~~~

**`build/generated/index.txt`** is restored with the exact same content as before. The task action does not run, so **`Generated index.txt`** is not printed on a `FROM-CACHE` run.

**If you see `EXECUTED`** instead of `FROM-CACHE`, do not immediately mark the task broken: the cache entry might not exist yet, caching might be disabled, implementation classpath or input fingerprints changed, task validation/caching conditions differed, the cache entry was evicted, or a different Gradle User Home/cache is in use. Check **`--info`** for the reason.

### 5.12. Changing the `@Input` Value `heading`

In root `build.gradle`:

~~~groovy
heading.set('DOCS INDEX')
~~~

Keeping everything else unchanged, run:

~~~bash
./gradlew generateIndex --build-cache
~~~

The key differs because **`heading`** is `@Input`. If no cache entry exists for the new key, the task executes and the file updates to:

~~~text
# DOCS INDEX
guide.txt = GRADLE
intro.txt = HELLO
~~~

Changing `heading` back to `CACHE DEMO` afterward can restore the earlier entry; exact outcome depends on Gradle state, up-to-date status, and cache availability.

### 5.13. Changing Input File Content

Keeping heading `CACHE DEMO`, change **`src/notes/intro.txt`** from `hello` to `welcome`, then run:

~~~bash
./gradlew generateIndex --build-cache
~~~

If no entry exists for the new inputs, output:

~~~text
# CACHE DEMO
guide.txt = GRADLE
intro.txt = WELCOME
~~~

**`InputDirectory`** is declared, so Gradle detects the changed input content. If the task stayed `UP-TO-DATE` despite real file changes and properly updated timestamp/hash state, investigate file paths, fingerprints, and the task execution graph.

### 5.14. Adding a File to a Subdirectory

For instance, create:

~~~text
src/notes/advanced/cache.txt
~~~

content:

~~~text
reuse
~~~

When rendered, the output sorts by relative path:

~~~text
# CACHE DEMO
advanced/cache.txt = REUSE
guide.txt = GRADLE
intro.txt = HELLO
~~~

This is the output assuming heading `CACHE DEMO`, `intro.txt` reverted to `hello`, and only `advanced/cache.txt` added. Slashes are normalized so output is identical across Windows and Unix.

### 5.15. Testing Output Tampering

After a successful build, edit **`build/generated/index.txt`** directly. Re-run `generateIndex` with caching enabled. Gradle will see that the output fingerprint no longer matches the prior state and must not treat the task as `UP-TO-DATE`; if a cache entry matching the key exists, it can restore the clean output `FROM-CACHE`, otherwise the task executes.

**Never use manual output edits as a document update policy.** The task owns the output, so the source of truth must stay in inputs **`src/notes`** and **`heading`**.

---

## 6. Java 17: Compiling the Algorithm with `javac`/`java`

Because **`IndexBuilder.java` uses no Gradle APIs**, you can verify the algorithm separately. This is a useful sanity check for deterministic output.

### 6.1. Linux/macOS

From the lab root:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 -d out \
    buildSrc/src/main/java/demo/cache/IndexBuilder.java

java -cp out demo.cache.IndexBuilder src/notes
~~~

With the two original input files, **exact** stdout is:

~~~text
# CACHE DEMO
guide.txt = GRADLE
intro.txt = HELLO
~~~

### 6.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out buildSrc\src\main\java\demo\cache\IndexBuilder.java

java -cp out demo.cache.IndexBuilder src\notes
~~~

Stdout matches Linux/macOS when source bytes are identical.

### 6.3. Cannot Compile `GenerateIndex.java` with Plain `javac` Alone

**`GenerateIndex`** imports Gradle API types like **`DefaultTask`**, **`Property`**, and **`@CacheableTask`**. Invoking **`javac GenerateIndex.java`** without supplying the Gradle API classpath fails with missing `org.gradle.api` packages. That is not a bug in the task: the **`buildSrc` Gradle build** declares **`implementation gradleApi()`** to supply that classpath.

You have cleanly separated:
- **`IndexBuilder`**: pure Java logic, easy to unit-test independently.
- **`GenerateIndex`**: Gradle adapter task responsible for input/output declarations, execution, and caching.

This architecture makes unit/functional testing clean and limits Gradle API leakage into business transformations.

---

## 7. Equivalent Kotlin DSL for the Task

Keep the two Java classes in `buildSrc` unchanged. Replace **`settings.gradle`** with **`settings.gradle.kts`**:

~~~kotlin
rootProject.name = "cacheable-task-lab"
~~~

Root **`build.gradle.kts`**:

~~~kotlin
plugins {
    base
}

tasks.register<demo.cache.GenerateIndex>("generateIndex") {
    group = "documentation"
    description = "Generate a deterministic notes index"

    inputDirectory.set(
        layout.projectDirectory.dir("src/notes")
    )
    heading.set("CACHE DEMO")
    outputFile.set(
        layout.buildDirectory.file("generated/index.txt")
    )
}
~~~

`buildSrc` **`build.gradle.kts`**:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation(gradleApi())
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}
~~~

**Do not leave both `settings.gradle`/`settings.gradle.kts` or `build.gradle`/`build.gradle.kts` with conflicting logic** when switching the lab. Gradle Java task annotations, cache keys, output files, and Java sources do not change merely because build scripts switch from Groovy to Kotlin.

---

## 8. Observing Task States and Diagnostic Commands

### 8.1. State Table

| Outcome | Meaning | Runs `@TaskAction`? |
| --- | --- | --- |
| **EXECUTED** (no state suffix) | Task ran | Usually yes |
| **UP-TO-DATE** | Inputs/outputs match workspace history | No |
| **FROM-CACHE** | Output restored from build cache | No |
| **NO-SOURCE** | Task skipped because input sources are empty per task semantics | No |
| **SKIPPED** | Task hit a skip condition, e.g., `onlyIf` false | No |
| **FAILED** | Task execution/validation failed | May fail before or inside action |

Note: **`NO-SOURCE`** does not mean our custom task generated an output header; with an empty input directory our lab task still generates the index header because we omitted `@SkipWhenEmpty`.

### 8.2. Key Commands

~~~bash
./gradlew generateIndex --build-cache --info
./gradlew clean generateIndex --build-cache --info
./gradlew generateIndex --no-build-cache --info
./gradlew generateIndex --rerun-tasks --info
./gradlew help --task generateIndex
./gradlew tasks --all
~~~

Meanings:

- **`--build-cache`**: enables task output caching for this invocation.
- **`--no-build-cache`**: disables caching for the invocation; does not automatically disable up-to-date checks.
- **`--rerun-tasks`**: forces tasks to re-run rather than reusing `UP-TO-DATE`/`FROM-CACHE` normally; used to investigate output correctness.
- **`--info`**: shows why tasks executed, caching was disabled, or cache keys/inputs changed at Gradle's info log level.
- **`help --task`**: inspects task type, description/options.
- **`tasks --all`**: verifies task registration.

### 8.3. Distinguishing Cache Enabled vs Cacheable

Two separate questions:

1. Is the build cache enabled via **`--build-cache`** or **`org.gradle.caching=true`**?
2. Is the task type permitted to cache via **`@CacheableTask`** or runtime API **`outputs.cacheIf`**?

Having only one of the two does not guarantee the task will be cached. Other conditions such as validation failures and overlapping outputs can also disable caching.

### 8.4. Inspecting Reasons Why Caching Was Disabled

With **`--info`**, Gradle often prints messages like:

~~~text
Caching disabled for task ':someTask' because: ...
~~~

The **`...`** here is a conceptual placeholder, not a fixed log string; Gradle may say the task is not cacheable by default, has overlapping outputs, has validation issues, has no outputs, or failed a custom cache condition.

Never look only at **`BUILD SUCCESSFUL`**; check individual task outcomes when evaluating caching benefits.

### 8.5. When a Cache Miss Occurs, What Should You Inspect?

Check in order:
1. Did the task implementation/classpath change?
2. Did input values like `heading`/version/flags change?
3. Did file input content/relative path change?
4. Was `PathSensitivity` accidentally left at `ABSOLUTE`?
5. Were hostname/time/environment included in inputs or outputs?
6. Is another task overwriting the outputs?
7. Does a cache entry exist in the configured local/remote cache?
8. Did Gradle actually store an entry during the prior run?
9. Are Java/JDK/Gradle/plugin versions compatible?
10. Did a task validation warning disable optimization?

Never fix a miss by “removing `@Input`” if the omitted value genuinely affects output.

---

## 9. Designing a Relocatable Cache Across Two Workspaces

### 9.1. Why Does `RELATIVE` Matter?

Two developers have projects at:

~~~text
/home/alice/work/cacheable-task-lab
/home/bob/sandbox/cacheable-task-lab
~~~

Contents:

~~~text
src/notes/guide.txt = "gradle"
src/notes/intro.txt = "hello"
~~~

are identical. If the task fingerprints each file absolutely, the two workspaces produce different keys solely due to differing root paths. **`@PathSensitive(RELATIVE)`** omits the absolute input root from fingerprints and uses only the meaningful relative file paths.

### 9.2. The Algorithm Must Also Use Relative Paths

Code in `IndexBuilder`:

~~~java
root.relativize(file).toString().replace('\\', '/')
~~~

This is the right choice. Replacing it with:

~~~java
file.toAbsolutePath().toString()
~~~

would make output bytes differ across workspaces even though `RELATIVE` input fingerprints match. That creates a **false cache-hit risk** if `@Input` does not model the output-affecting absolute path, so it must not be done.

### 9.3. Relocation Test Procedure

1. Run the lab in workspace A with **`--build-cache`** to seed the cache.
2. Copy **source files, Gradle scripts, `buildSrc` source, and Wrapper** to workspace B at a different path (no need to copy `build/` outputs).
3. Use the same Gradle user home/build cache store or a properly configured shared remote cache.
4. Run **`generateIndex --build-cache --info`** in B.
5. Verify output bytes/counts by reading the file.
6. Observe **`FROM-CACHE`** if all cache key components match and the entry is accessible. On a miss, investigate implementation classpath/`buildSrc` differences, Gradle/JDK versions, and file fingerprints before blaming `RELATIVE`.
7. Regardless of cache hit or miss, **output content must be accurate and free of absolute paths**.

Gradle docs recommend **functional tests for relocatability**, rather than just asserting “annotated `RELATIVE`, done.”

### 9.4. Verifying Bytes on Unix and Windows

Linux/macOS:

~~~bash
sha256sum build/generated/index.txt
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\build\generated\index.txt
~~~

Hashes of **identical file bytes** must match despite differing locations. Specific hash values are not hardcoded in the lesson since newline/data edits change them; compare outputs across two runs or two controlled workspaces.

---

## 10. Advanced Input Annotations and Common Mistakes

### 10.1. `@InputFile` for a Specific Config

~~~java
@InputFile
@PathSensitive(PathSensitivity.NONE)
public abstract RegularFileProperty getConfigFile();
~~~

Suited when output cares solely about **file content**, not the config file's name or path. If the filename affects output naming, `NONE` path sensitivity is no longer accurate; declare the name/output relationship properly.

### 10.2. `@InputFiles` with `fileTree`

~~~java
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
public abstract ConfigurableFileCollection getTemplates();
~~~

In the build script:

~~~groovy
tasks.named('renderTemplates') {
    templates.from(fileTree('src/templates') {
        include '**/*.tmpl'
    })
}
~~~

This is a **fragment**; it runs only when a `renderTemplates` task type has a `templates` property and is registered. It illustrates narrowing inputs to the files that truly affect output. Avoid fingerprinting all of **`src/`** when the task reads only **`src/templates/`**.

### 10.3. `FileTree` Ordering

Gradle file collection order should not be implicitly assumed deterministic. In the task action, if the output lists files, **sort explicitly by stable relative keys**, as `IndexBuilder` does. `@InputFiles` alone without sorting does not guarantee identical list ordering across OSes.

### 10.4. `@Classpath` and `@CompileClasspath`

- **`@Classpath`**: when classpath lookup order or implementation bytes can affect output.
- **`@CompileClasspath`**: when the task depends solely on the public ABI of classes.
- **`@InputFiles`**: when file bytes/paths are processed as ordinary data.

Never use `@CompileClasspath` to cache a task that executes code from a dependency JAR and writes results to a file: if code implementation changes while ABI stays unchanged, task output can still change, whereas compile classpath normalization might ignore the change.

### 10.5. Optional Input

~~~java
@Optional
@InputFile
@PathSensitive(PathSensitivity.NONE)
public abstract RegularFileProperty getOptionalConfig();
~~~

If an absent config is valid, the action must handle absence consistently via Provider APIs like **`isPresent()`**. Never call **`get()`** unconditionally when an optional property lacks a value.

### 10.6. `@Internal` Is Not a Way to Disable Fingerprints Indiscriminately

**`@Internal`** is valid when a property exists solely for logging/diagnostics without affecting outputs, or when a path is already fully represented by another property. If task output uses the property's value yet you mark it `@Internal`, caching can reuse stale results.

### 10.7. `@Nested` and Complex Models

When a task has a nested options object holding properties, use **`@Nested`** so Gradle inspects annotated inputs inside the nested type. For `Map`/`List`, ensure serializable/stable ordering and appropriate APIs.

If a plugin stores everything in a custom mutable non-serializable Java object and marks it `@Input`, Gradle validation may report an unsupported type. Use Gradle-managed `Property`/`MapProperty`/`ListProperty`/`Nested` types and test validation.

### 10.8. Default Task Properties vs Output Flags

A task property controlling only log verbosity without altering output content can be marked **`@Internal`**, avoiding unnecessary misses. Yet if verbosity makes the task emit more or fewer artifacts into `outputDirectory`, then it is `@Input`.

### 10.9. Putting `@CacheableTask` on a Task Type Without Outputs

A task that only logs:

~~~java
@TaskAction
public void announce() {
    System.out.println("Hello");
}
~~~

has no meaningful file output to restore, so caching task outputs brings little benefit. Never add `@CacheableTask` just to make reports look nice. For verification tasks with side effects (pushing notifications, sending HTTP requests), a cache hit would skip the side effect, requiring a different design.

---

## 11. `@CacheableTask` vs `@DisableCachingByDefault` and Runtime API

### 11.1. When to Use `@CacheableTask`

Use for tasks that:
- Generate stable sources/documentation from inputs.
- Deterministically compile/transform code.
- Run expensive analyzers producing reports into an output file/dir with all inputs captured.
- Create stable resource bundles with reproducible bytes.

**`@CacheableTask`** enables caching **by default on the task type** when global caching is enabled and not vetoed at runtime.

### 11.2. When Not to Cache

Tasks like **`Copy`**, **`Sync`**, and certain I/O-only tasks can produce outputs faster than downloading a cache entry. Tasks pushing releases to servers, making network calls, deploying, publishing, or sending email have side effects and should not be modeled merely as reusable file outputs.

Gradle puts **`@DisableCachingByDefault`** on certain built-in task types to state why they aren't cached automatically, though build logic can still toggle caching via the runtime API when justified.

### 11.3. `outputs.cacheIf` and `outputs.doNotCacheIf`

If you cannot edit the task type, Gradle supports the runtime API:

~~~groovy
tasks.named('someTask') {
    outputs.cacheIf('outputs are deterministic') {
        true
    }
}
~~~

This is a **fragment**: you must ensure `someTask` has outputs, properly declared inputs, no side effects, and is genuinely safe. **`outputs.cacheIf`** does not add inputs or outputs by itself.

When specific conditions prevent caching:

~~~groovy
tasks.named('someTask') {
    outputs.doNotCacheIf('external service involved') {
        true
    }
}
~~~

Conditions and the `TaskOutputs` API are evaluated alongside annotations by Gradle. Never set `cacheIf` to true just to “turn a task green” without understanding hidden inputs.

### 11.4. `@CacheableTask` Is a Long-term Maintenance Pledge

Once a plugin publishes a cacheable task, users may have cache entries from previous versions across environments. Changing implementation/task actions or input/output declarations alters Gradle keys via metadata; however, changing semantic behavior without declaring all dependencies still carries risk.

Maintaining tests that guarantee determinism and relocatability is the plugin author's responsibility.

---

## 12. Distinguishing Build Cache and Configuration Cache

Two similarly named mechanisms store completely different things:

| Aspect | Build Cache | Configuration Cache |
| --- | --- | --- |
| Purpose | Reuses **task outputs** | Reuses **configuration phase** results |
| Indicator | **FROM-CACHE** | `Reusing configuration cache` |
| Main Conditions | Cacheable task, declared inputs/outputs, deterministic outputs | Build logic compatible with configuration cache |
| Stored Result | Generated outputs/artifacts | Work graph / configuration model |
| Core APIs | `@CacheableTask`, `TaskOutputs`, `buildCache` settings | Provider API, task action isolation, `@Input`/`@Output`, configuration-cache requirements |
| Usable Independently | Yes | Yes |

### 12.1. `@CacheableTask` Does Not Automatically Make a Task Configuration-Cache Compatible

A task with `@CacheableTask` can still break the configuration cache if `@TaskAction` retains references to **`Project`**, mutable **`Gradle`** models, or accesses unsupported non-serializable objects.

The lab uses a custom `DefaultTask` with managed `Property` fields and a pure Java utility to avoid those pitfalls, yet you should still run configuration-cache checks separately.

### 12.2. Testing Both Features Independently

~~~bash
./gradlew generateIndex --build-cache
./gradlew generateIndex --configuration-cache
./gradlew clean generateIndex --build-cache --configuration-cache
~~~

On supported Gradle versions, inspect both states. A task can be `FROM-CACHE` in an invocation while Gradle still runs configuration because the configuration cache was invalidated; the two outcomes do not contradict each other.

### 12.3. Do Not Capture `Project` Inside `@TaskAction`

Anti-pattern:

~~~groovy
tasks.register('badTask') {
    doLast {
        println project.projectDir
    }
}
~~~

This is merely a **counter-example**; the task action closure reads the mutable `Project` model, risking incompatibility with configuration cache. For cacheable custom tasks, resolve needed values at configuration time and pass them into annotated **`Property`** fields, like `heading` in the lab.

### 12.4. Configuration Cache Does Not Fix Hidden Inputs

Even when Gradle reuses configuration, if `@TaskAction` reads `System.getenv` without modeling it, task output caching can still be wrong. Both mechanisms must be tested separately.

---

## 13. Incremental Task Execution Alongside Build Cache

### 13.1. A Cacheable Task Need Not Be Incremental

The lab's **`GenerateIndex`** always scans all of `src/notes` when it executes. This is a **deterministic full-rebuild** design, accurate and sufficient for small datasets.

`@CacheableTask` enables output reuse when a cache entry exists. If an input changes slightly and misses the cache, the task reprocesses all files; that is not a cache bug.

### 13.2. When Is `InputChanges` Needed?

For a task processing tens of thousands of files and creating a separate output per input, Gradle's **`InputChanges`** avoids reprocessing unchanged files. Design:

~~~java
@Incremental
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
public abstract ConfigurableFileCollection getSources();

@TaskAction
public void transform(InputChanges changes) {
    if (!changes.isIncremental()) {
        // Rebuild full output from current sources.
    } else {
        // Process ADDED/MODIFIED, delete outputs for REMOVED.
    }
}
~~~

This is a **conceptual fragment**, lacking a full class and output mapping. Do not paste it into the `GenerateIndex` lab unless you redesign for per-file outputs.

### 13.3. `FROM-CACHE` and `InputChanges`

When a task output is restored `FROM-CACHE`, `@TaskAction` does not run, so `InputChanges` has nothing to process. If the cache misses and the task must run without valid incremental history, the action must perform a full rebuild.

An incremental task must never assume **`changes.isIncremental()` is always `true`**.

### 13.4. Stale Outputs When Files Are Deleted

If source **`a.txt`** is deleted, an incremental task must delete generated **`a.out`** or rebuild the output directory per policy. Otherwise stale files remain in cache snapshots and break downstream tasks.

Our lab produces **one `index.txt` from the entire input tree**, so a full render automatically omits entries for deleted source files without needing per-input output deletion.

---

## 14. Functional Testing and Gradle TestKit

### 14.1. Why Isn't Testing `IndexBuilder` Alone Enough?

Unit testing `IndexBuilder` proves outputs are right for specific inputs, yet does not prove:
- `@InputDirectory` is fingerprinted properly by Gradle.
- `@Input heading` changes the cache key.
- `@OutputFile` is snapshotted/restored by Gradle.
- The task type is actually cacheable.
- `@PathSensitive(RELATIVE)` enables cache relocation.
- No overlapping outputs or task validation errors exist.

You need a **functional test** executing a real Gradle build, or at minimum a command-based integration test from a clean checkout.

### 14.2. Minimum Test Matrix

| Test | Steps | Expected |
| --- | --- | --- |
| First execution | clean/empty cache, `generateIndex --build-cache` | Correct output, task executes |
| Up-to-date | Re-run with unchanged inputs | `UP-TO-DATE` |
| Cache restore | `clean` then `generateIndex --build-cache` | `FROM-CACHE` if entry available; exact bytes |
| Changed `@Input` | Change `heading` | Task executes / new cache key or hits matching entry |
| Changed file content | Edit `intro.txt` | Output updates accordingly |
| Added file | Add `advanced/cache.txt` | Index includes new entry properly |
| Removed file | Delete a source file | Index drops old entry |
| Output tampering | Modify `index.txt` | Restores/re-executes, content accurate |
| Relocation | Copy project to different root, share cache | Identical output, can be `FROM-CACHE` |
| Negative task contract | Omit output property / misconfigure | Meaningful Gradle validation failure |

### 14.3. TestKit with `GradleRunner`

Gradle TestKit supports **`GradleRunner`** executing a fixture project in a temp directory, asserting `TaskOutcome`:

~~~java
BuildResult result = GradleRunner.create()
        .withProjectDir(fixtureDirectory)
        .withArguments("generateIndex", "--build-cache")
        .build();

assertEquals(
        TaskOutcome.SUCCESS,
        result.task(":generateIndex").getOutcome()
);
~~~

This is a **JUnit/TestKit fragment**, not a standalone class: `fixtureDirectory` must be a complete project with settings/`buildSrc`/task, imports, and JUnit dependencies. When testing cache restore, assert **`TaskOutcome.FROM_CACHE`** if fixtures share the cache and an entry exists; when testing local history, assert **`TaskOutcome.UP_TO_DATE`**. Do not hardcode `TaskOutcome.FROM_CACHE` on the first run when another prior test might have seeded the cache.

### 14.4. Avoiding Accidental Cache Sharing Between Tests

Functional tests verifying first execution should use an isolated Gradle User Home/cache or unique inputs so they don't unexpectedly get `FROM-CACHE` from another test. To test cross-workspace reuse, intentionally share the cache while separating project build directories.

### 14.5. Testing Relocatability and Reproducibility

A good test:
1. Creates fixture A at a different path from fixture B.
2. Places identical source bytes and task configuration in both.
3. Runs A to seed the cache.
4. Runs B using the same cache.
5. Asserts B's output bytes are exact; if using `GradleRunner` with controlled cache state, verifies `FROM-CACHE`.
6. Modifies an input in B; asserts the updated output matches.
7. Verifies no absolute path from A or B leaks into the output.

**Never assert only the cache hit while skipping content verification.** A bad cache hit still produces `TaskOutcome.FROM_CACHE` while returning a corrupted artifact.

### 14.6. Plugin Code Version in Tests

If `buildSrc` source changes, the task's implementation classpath changes and the key differs. In relocation tests, ensure both fixtures use **identical implementation source/binary** so you test the Gradle build cache rather than two different code versions.

---

## 15. CI and Local/Remote Cache

### 15.1. Enabling Cache via CLI

~~~bash
./gradlew generateIndex --build-cache
~~~

Enables caching for the current invocation, useful when testing before modifying repository config.

### 15.2. Enabling in `gradle.properties`

~~~properties
org.gradle.caching=true
~~~

Builds now attempt to use the cache as configured unless **`--no-build-cache`** or another condition applies. **Do not treat `org.gradle.caching=true` as a task input file**; it is a Gradle invocation setting.

### 15.3. Local Cache

Gradle maintains a local build cache typically under **Gradle User Home**. It can hold task outputs from multiple workspaces on the same machine. If a developer uses a different **`GRADLE_USER_HOME`** or clears the cache, an expected `FROM-CACHE` can become a full execution.

### 15.4. Remote Cache

Organizations can configure a remote build cache service to share outputs across CI agents and developers. Benefits:
- CI builds can seed caches for developers.
- CI jobs on other machines can reuse expensive compilations/report generation.
- Cache keys and normalized inputs avoid dependence on absolute workspace paths.

Policies needed:
- Authentication, TLS, access controls.
- Trusted writers and cache poisoning protection.
- Never cache sensitive secrets inside outputs.
- Push permissions (typically only trusted CI may push).
- Data retention/eviction.
- Network latency vs task execution cost.

**`@CacheableTask` does not configure remote cache URLs or credentials.** Those belong in separate `buildCache` settings/CI config.

### 15.5. More Caching Is Not Always Faster

A `Copy`/`Sync` task producing a few KB in 10 ms can spend more time fingerprinting, archiving, and downloading cache entries. Prioritize expensive deterministic tasks and measure timings with build scans or profilers.

### 15.6. Build Cache Is Not the Dependency Cache

Gradle's dependency cache stores downloaded artifacts and metadata for external modules. The build cache stores **task outputs** keyed by cache keys. Clearing the dependency cache, local build cache, and `build/` directory are three distinct actions with different effects.

### 15.7. CI Must Not Rely on `UP-TO-DATE` from Developer Machines

A clean CI workspace has no local task history yet can still use a remote build cache; tasks become `FROM-CACHE` when valid entries exist, or execute and populate the cache. Pipelines still need to **run tests, validation, and quality checks** even when build artifacts are cached, and must not treat restored build outputs as proof that tests passed unless the verification tasks themselves run or are properly accounted for in the graph.

---

## 16. Common Mistakes That Break or Disable Caching

| Symptom | Possible Reason | Fix |
| --- | --- | --- |
| Has `@CacheableTask` yet no `FROM-CACHE` | `--build-cache`/`org.gradle.caching` not enabled | Enable cache, seed, then clean/restore |
| Task always `EXECUTED` | Volatile input, modified/missing output, cache miss | Run `--info`, check input/output fingerprints |
| Task only shows `UP-TO-DATE` | Output still exists in workspace | Run `clean` + `--build-cache` to test restore |
| `FROM-CACHE` yet wrong content on machine B | Hidden absolute path/time/env input | Make deterministic, declare all semantic inputs |
| Not reused across workspaces | `ABSOLUTE` path sensitivity or differing impl classpath | Use `RELATIVE`/`NONE`, check rebuild/tool versions |
| Adding empty dir causes rerun | Fingerprinting empty dirs | `@IgnoreEmptyDirectories` if output ignores empty dirs |
| `@NormalizeLineEndings` yet copying raw bytes | Fingerprint treats CRLF/LF equal while output differs | Remove annotation or normalize in action |
| Task missing `@OutputFile`/`@OutputDirectory` | Gradle doesn't know which outputs to snapshot | Declare clear output ownership |
| Task has overlapping outputs | Two tasks write to the same path | Separate output locations or add aggregation task |
| Caching disabled by validation problem | Missing property getter annotation or invalid type | Fix annotations and run validation |
| Task uses undeclared `System.getenv` | Hidden input | Pass value via `Property @Input` or drop dependency |
| Task writes `currentTimeMillis` to output | Nondeterministic result | Remove timestamp or disable caching if required |
| Task performs HTTP requests | Unmodeled external state | Use versioned artifacts/input file or skip caching |
| `FileTree` order varies across OS | Nondeterministic output order | Sort by relative paths |
| Editing `buildSrc` loses cache hits | Task implementation/classpath changed | Keep build logic versions stable |
| Cache key changes on every commit | Commit hash is `@Input` | Include hash only if it actually appears in output |
| `@InputFile` does not exist | Gradle input validation fails | Create file at path or use `@Optional` properly |
| `@Internal` property affects output | False cache hit | Change to `@Input` or file input annotation |
| Log-only task annotated `@CacheableTask` | No material output | Do not cache side-effect tasks |
| Result varies by locale | `Locale.getDefault` in action | Use `Locale.ROOT` or `@Input` locale |
| Result varies by OS newline | `System.lineSeparator()` | Use fixed `'\n'` or model platform |
| Output written outside declared dir | Gradle fails to snapshot all files | Declare all outputs, use `layout.buildDirectory` |
| Wrong `@CompileClasspath` usage | Implementation changes ignored | Use `@Classpath`/`@InputFiles` when action depends on bytecode |
| Caching blocked by `doNotCacheIf` | Custom condition | Check reason, adjust condition if appropriate |
| `UP-TO-DATE` with wrong output from another task's write | Unclear output ownership | Separate outputs, never share directories |
| `@SkipWhenEmpty` drops header report | Task becomes `NO-SOURCE` | Omit skip if empty input must still emit a file |
| Incremental task keeps old files | `REMOVED` inputs unhandled | Delete stale outputs, support full rebuild fallback |
| Configuration cache fails despite build cache hit | Task action retains mutable `Project` model | Use managed Properties and task isolation |
| Remote cache hit from untrusted source | Cache poisoning / misconfigured trust | Restrict writers, verify artifacts and policies |

### 16.1. Short Debug Checklist

1. Check when the task is selected and when the task action actually runs.
2. Check **`@CacheableTask`** is placed on the actual task class.
3. Check **`--build-cache`** or `gradle.properties`.
4. Inspect `@Input`/`@Output` properties and normalizations.
5. Run **`generateIndex --build-cache --info`** first.
6. Run a second time unchanged and observe **`UP-TO-DATE`**.
7. Run **`clean generateIndex --build-cache --info`** and observe **`FROM-CACHE`** if a cache entry exists.
8. Inspect report bytes before/after, not just task status.
9. Edit `heading` and one input file; confirm output updates.
10. Verify the task reads no network/time/locale/absolute paths.
11. Verify there are no overlapping outputs or validation problems.
12. Test caching in a new workspace; distinguish valid cache misses from broken task contracts.

---

## 17. Exercises with Answers

### Exercise 1 — Is `@CacheableTask` Enough?

**Answer:** no. You need build cache enabled, accurate declared inputs/outputs, deterministic/relocatable outputs, and a cache entry matching the key; it will still execute on a miss.

### Exercise 2 — How Do `UP-TO-DATE` and `FROM-CACHE` Differ?

**Answer:** `UP-TO-DATE` relies on task history/outputs already present in the workspace. `FROM-CACHE` restores outputs from the build cache by key when local outputs are not reusable.

### Exercise 3 — Undeclared Output File

A task generates `build/generated/index.txt` without `@OutputFile`.

**Answer:** Gradle lacks a complete output contract to snapshot/cache properly; add `RegularFileProperty` `@OutputFile`.

### Exercise 4 — `heading` Affects Output

`heading` is set on the task, yet its getter is `@Internal`.

**Answer:** wrong. Because `heading` alters output bytes, it must be marked `@Input`; `@Internal` risks false cache hits.

### Exercise 5 — `@PathSensitive(ABSOLUTE)` Across Two Workspaces

**Answer:** differing absolute paths produce different input fingerprints, blocking cross-workspace reuse. Use `RELATIVE` for source trees when relative paths govern output.

### Exercise 6 — Using `RELATIVE` While Action Writes Absolute Path

**Answer:** unsafe. Gradle may consider inputs identical while outputs differ; emit relative paths in output or model the absolute path as an input if truly required semantically.

### Exercise 7 — Unsorted Directory Traversal

**Answer:** filesystem traversal order is not a contract. Sort by stable relative paths before writing output.

### Exercise 8 — Is `@NormalizeLineEndings` Always Good?

**Answer:** no. Use only when task output does not depend on input CRLF/LF; raw copies must preserve differences or normalize bytes inside the action.

### Exercise 9 — A Task Printing Only `"Done"`

**Answer:** has no meaningful output file to cache; `@CacheableTask` does not turn side effects/logs into reusable artifacts.

### Exercise 10 — Two Tasks Writing to the Same Output Directory

**Answer:** Gradle can disable caching due to overlapping outputs. Separate directories and add an aggregation task if merging is needed.

### Exercise 11 — Can Results Be Cached After `clean`?

**Answer:** yes when build cache is enabled and an entry matching the key still exists. Output is restored `FROM-CACHE` without running `@TaskAction`.

### Exercise 12 — Does `--no-build-cache` Disable Up-to-date Checks?

**Answer:** not automatically. Up-to-date is a separate mechanism; the task can still be `UP-TO-DATE`.

### Exercise 13 — When to Use `--rerun-tasks`?

**Answer:** to force task re-execution when investigating output correctness or ruling out up-to-date/cache reuse, not as a permanent CI optimization setting.

### Exercise 14 — Does `FileTree` Guarantee Order?

**Answer:** never rely on filesystem traversal order. The index-building algorithm must sort explicitly.

### Exercise 15 — How Does Gradle `@Classpath` Differ from `@InputFiles`?

**Answer:** `@Classpath` applies Java runtime classpath normalization, including lookup order and JAR semantics; `@InputFiles` uses file snapshots and path sensitivity. Choose based on how the task consumes dependency files.

### Exercise 16 — When Is `@CompileClasspath` Dangerous?

**Answer:** if task output depends on class/JAR implementations, since compile classpath normalization can ignore implementation-only changes. Use `@Classpath` or appropriate file inputs instead.

### Exercise 17 — `@SkipWhenEmpty` Task and Empty Source Folder?

**Answer:** the task can become `NO-SOURCE`. If it must still produce a header report, do not use `@SkipWhenEmpty` (just as in the lab).

### Exercise 18 — Does `InputChanges` Replace `@CacheableTask`?

**Answer:** no. `@Incremental`/`InputChanges` provides delta processing; `@CacheableTask` provides output reuse. The two features are independent and can work together.

### Exercise 19 — Task Class with Time-based Output

**Answer:** not deterministic; do not cache unless time data is a valid semantic input, captured explicitly, and you have reason to accept cache misses. Removing unnecessary timestamps is better.

### Exercise 20 — Which Pure Java Class in the Lab Runs with `javac`?

**Answer:** `IndexBuilder.java`; `GenerateIndex.java` requires the Gradle API classpath and is compiled by `buildSrc`.

### Exercise 21 — What Is the Stdout from `IndexBuilder`?

With `guide.txt=gradle` and `intro.txt=hello`:

~~~text
# CACHE DEMO
guide.txt = GRADLE
intro.txt = HELLO
~~~

### Exercise 22 — Why Use `Locale.ROOT`?

**Answer:** so uppercasing does not vary with the machine's default locale, yielding deterministic output and avoiding a hidden environment input.

### Exercise 23 — Do `@InputDirectory` and `@IgnoreEmptyDirectories` Work Together?

**Answer:** yes, when the task processes only regular files and produces no output from empty folder presence. If the output must list empty folders, do not ignore them.

### Exercise 24 — Does the File Cache Key Use Output Absolute Path?

**Answer:** the output property name is an important key component, whereas output location is usually not treated as a semantic input. Never embed output absolute paths into bytes if you want relocatability without modeling it.

### Exercise 25 — Does a Cacheable Task Automatically Use a Remote Cache?

**Answer:** no. You need a configured remote build cache, network/auth/push policies, and a cache entry; local caching works independently.

### Exercise 26 — Using `@Internal` for an Option Changing Output?

**Answer:** wrong. That property must be `@Input` or an appropriate annotated input type.

### Exercise 27 — Task Using a Secret to Sign an Artifact

**Answer:** consider not caching public/shared outputs containing sensitive data or keys/nonces; signing usually involves secrets, security, and nondeterminism. Handle credentials separately, possibly disabling caching and using a post-processing task.

### Exercise 28 — Cache Miss After Upgrading `buildSrc` Source?

**Answer:** the task implementation/classpath may have changed, producing a new key. Do not treat this as a bug when updating implementation.

### Exercise 29 — Are Build Cache and Configuration Cache the Same?

**Answer:** no. Build cache stores task outputs; configuration cache stores configuration phase results. Enabling one does not mean the other is compatible or enabled.

### Exercise 30 — What Must a Relocation Test Assert?

**Answer:** identical output bytes across both workspaces, proper input snapshots, no absolute path leakage, and `FROM-CACHE` once seeded with a shared cache and matching key.

---

## 18. Checklist Before Releasing a Cacheable Task/Plugin

- [ ] Is there a clear performance reason to cache this task?
- [ ] Is the concrete task type annotated `@CacheableTask` in the right place?
- [ ] Is caching enabled only when task output is deterministic and relocatable?
- [ ] Are all semantic config inputs annotated `@Input` or `@Nested` appropriately?
- [ ] Are input files/dirs declared with the right `File`/`DirectoryProperty` types?
- [ ] Does `PathSensitivity` reflect how the task uses paths?
- [ ] Do source trees use `RELATIVE` and independent single files use `NONE` when suitable?
- [ ] Does the task action avoid writing absolute paths, current time, default locale, or random values into outputs?
- [ ] Are Java `Charset`/`Locale` pinned if they affect output?
- [ ] Is iteration over `Files`/`Maps`/archives stable or explicitly sorted?
- [ ] Is `@NormalizeLineEndings` omitted if output still varies between CRLF and LF?
- [ ] Are all outputs declared with `@OutputFile`/`@OutputDirectory`?
- [ ] Are there no two tasks writing to or sharing an uncontrolled output directory?
- [ ] Are no outputs written outside declared locations?
- [ ] Are input/output values configured via the Provider API during configuration?
- [ ] Does the task action avoid reading mutable `Project` model/configuration state?
- [ ] Are there no untracked external network/system environment dependencies?
- [ ] Does the task avoid notifications/deploys/publishes as cached side effects?
- [ ] Is there a functional test verifying output correctness from a fresh checkout?
- [ ] Is there a test verifying `UP-TO-DATE` on the second run?
- [ ] Is there a test verifying `clean` + `FROM-CACHE` when a cache entry is ready?
- [ ] Are changed `@Input`, changed file, and deleted file tested?
- [ ] Is external modification of output files tested?
- [ ] Is relocatability tested across two workspace roots?
- [ ] Were Gradle validation and `--info` cache reasons checked?
- [ ] Are build cache and configuration cache tested separately?
- [ ] Are cache trust/remote write policies in place if using remote cache?
- [ ] Do Java/Gradle/plugin versions support the task implementation?
- [ ] Are cached outputs never confused with correctness/security/quality gates?
- [ ] Does documentation clearly state when the task runs, skips, or restores outputs?

## Official Gradle Documentation

- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): enabling build cache, `@CacheableTask`, `cacheIf`/`doNotCacheIf`, inputs/outputs, and debugging.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache keys, repeatable outputs, stable inputs, normalization, relocatability, overlapping outputs, and task reuse.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): annotations, task validation, input/output snapshots, and up-to-date checks.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_builds.html): `@InputFiles`, `@Classpath`, `@CompileClasspath`, `@SkipWhenEmpty`, `InputChanges`.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): `PathSensitivity.NONE`/`RELATIVE`, lazy registration, modeling task inputs/outputs.
- [Gradle — CacheableTask Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/CacheableTask.html): annotation contract, reproducible/relocatable outputs.
- [Gradle — Task Output Caching](https://docs.gradle.org/current/userguide/build_cache.html#sec:task_output_caching): `@CacheableTask` and cache keys.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): distinguishing configuration graph reuse and task output reuse.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner`, functional testing, task outcomes.
- [Gradle — Writing Gradle Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html): custom task types, plugin architecture.
- [Gradle — Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle Wrapper, Java daemon, and toolchain versions.

**Conclusion:** Designing a genuinely cacheable task is not as simple as adding **`@CacheableTask`**. You must accurately declare **every input and output**, write **deterministic** algorithms, normalize paths and file semantics for **relocatability**, isolate uncacheable side effects, and verify everything with real builds. **`UP-TO-DATE`** means a task can be skipped thanks to existing workspace outputs; **`FROM-CACHE`** means Gradle actually restored outputs from a cache entry matching the key. Only when **correctness, relocatability, and task contracts** are all verified is the build cache both fast and trustworthy.
