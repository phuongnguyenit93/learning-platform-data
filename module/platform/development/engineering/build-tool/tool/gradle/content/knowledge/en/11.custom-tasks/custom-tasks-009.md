# Worker API, Isolation Modes, and Parallelizable Work in Gradle

## 1. Why does a custom task need the Worker API?

A Gradle task can involve heavy workloads split into many independent pieces: transforming hundreds of text files, optimizing images, validating metadata, analyzing individual source files, generating per-module reports, or processing individual artifacts. Writing a loop over all files inside a single `@TaskAction` usually runs them **sequentially within one task action**. The Gradle Worker API lets you break work into **work items** scheduled asynchronously and potentially executed **concurrently**.

Distinguish three layers:

- **Task**: node in the task graph, having inputs/outputs, dependencies, and outcomes like `UP-TO-DATE`, `FROM-CACHE`, or `EXECUTED`.
- **Work item**: a smaller unit of work submitted by a task; not an independent task and does not appear as a node in the task graph.
- **Worker**: Gradle-managed execution environment for work items — either a thread sharing a classloader, a thread with an isolated classloader, or a worker daemon in a separate JVM.

**Lesson objectives:** implement `WorkAction` and `WorkParameters`; inject `WorkerExecutor`; submit multiple items to `WorkQueue`; compare `noIsolation()`, `classLoaderIsolation()`, and `processIsolation()`; manage worker counts and concurrent failures; integrate properly with task inputs, outputs, up-to-date checking, and the configuration cache.

> **Scope:** uses Gradle Groovy DSL (`build.gradle`) for task registration and Java 17+ for custom task/worker classes inside `buildSrc`. Gradle must run on a JDK compatible with the chosen version. Newer Gradle versions may refine scheduling; actual concurrency and execution times always depend on machine resources.

## 2. Parallel thinking: splitting work into independent pieces

Suppose task `uppercaseFiles` reads files:

```text
samples/
  a.txt     -> "hello"
  b.txt     -> "gradle workers"
  c.txt     -> "parallel build"
```

Each file produces a separate output:

```text
build/uppercased/
  a.txt     -> "HELLO"
  b.txt     -> "GRADLE WORKERS"
  c.txt     -> "PARALLEL BUILD"
```

Task diagram:

```text
                  Gradle task: uppercaseFiles
                             |
                         WorkQueue
                     /       |       \
                    /        |        \
             WorkAction A   WorkAction B   WorkAction C
               a.txt         b.txt         c.txt
                  \           |           /
                    Results in build/uppercased/
```

Work items can run concurrently because **they do not overwrite each other's files**, need not read another item's state, share no mutable counters, and outputs are functions of their inputs. There is no guarantee that A starts or finishes before B. For tasks that must process files in strict sequential order, never force parallelism just because the API supports it.

**The Worker API does not automatically make every build faster.** For tiny files, overhead from submitting, initializing classloaders/JVMs, and managing threads can exceed actual processing time. Benchmark realistically and pick an appropriate work-item granularity: neither too fine-grained where overhead dominates, nor too coarse where only one item occupies CPU.

## 3. Core components of the Worker API

| Component | Role | Notes |
| --- | --- | --- |
| `WorkerExecutor` | Gradle service injected into custom tasks; creates queues per isolation mode. | Never instantiate via `new WorkerExecutor()`. |
| `WorkQueue` | Queue with a given isolation configuration; accepts multiple `submit(...)` calls. | Queue is not thread-safe: submit from the coordinating task thread in a controlled way. |
| `WorkParameters` | Interface declaring data for **each** work item. | Prefer Gradle managed properties; never pass `Project`/`Task`. |
| `WorkAction<P>` | Class executing one item via its `execute()` method. | Gradle implements `getParameters()`; do not write a manual getter. |
| `submit(ActionClass, action)` | Submits an item and configures its parameters. | `submit` can return control before the item completes. |
| `await()` | Waits for work in the queue to finish and surfaces any failures. | Can be called on `WorkQueue`, do not call after every single submit. |

Distinguish **`WorkAction`** from **`@TaskAction`**: `@TaskAction` is the task method in the Gradle graph; `WorkAction.execute()` is the work performed by a worker after submission. For instance, one task has one `@TaskAction` method yet submits dozens of `WorkAction`s.

### 3.1. Typical execution flow

1. Gradle configures the task: declares `@InputFiles` and `@OutputDirectory`, supplying data sources and destinations.
2. When the task needs to run, Gradle calls `@TaskAction`.
3. The task calls `getWorkerExecutor().noIsolation()` (or another mode) to obtain a queue.
4. The task loops over inputs and calls `queue.submit(UppercaseWorkAction.class, params -> { ... })`.
5. Gradle creates an isolated snapshot/copy of parameters and schedules execution; items may run concurrently within resource limits.
6. `queue.await()` (if invoked) waits for all items in the queue; when the task action finishes, Gradle also ensures work items belonging to that build operation finish before marking the task complete.
7. If a worker throws an exception, Gradle fails the task and propagates error details to the caller context.

**Never submit an item and assume its output file exists on the very next line.** If you need to read results from all items before the task action continues, call `await()` at the right point; if you do not need to inspect results inside the same action, let Gradle await completion at task end. Never call `await()` inside the loop after **each** submit, as that unintentionally serializes the batch.

## 4. Three isolation modes

`WorkerExecutor` exposes three APIs:

```java
getWorkerExecutor().noIsolation();
getWorkerExecutor().classLoaderIsolation();
getWorkerExecutor().processIsolation();
```

| Mode | Where does it run? | Isolation level | Overhead | When to use |
| --- | --- | --- | --- | --- |
| `noIsolation()` | Thread in Gradle JVM, sharing task-related classloader. | Low; risks interference via static state and shared libraries. | Lowest. | Pure, thread-safe code without library or JVM global state conflicts. |
| `classLoaderIsolation()` | Thread in the same JVM, isolated classloader per worker requirement. | Isolates classes/libraries; **does not** isolate whole JVM/process state. | Moderate. | Tools/plugins needing custom classpaths or avoiding library version conflicts. |
| `processIsolation()` | Worker daemon in a **separate JVM** from Gradle JVM. | Stronger isolation across heap, system properties, classloaders, and process environment. | Higher due to starting/managing JVM. | Tools using global state, native libraries, custom JDK/JVM options, or strong isolation needs. |

### 4.1. noIsolation: fast, yet requires thread safety

```java
WorkQueue queue = getWorkerExecutor().noIsolation();
```

This mode has the lowest overhead. Work items remain managed by Gradle and must not arbitrarily mutate `Project` models while the task runs. However, items can execute on different threads sharing classloader state, for example:

```java
// ANTI-PATTERN: multiple workers increment an unsynchronized static variable.
static int completedCount = 0;
completedCount++; // race condition, lost updates possible.
```

Never rely on static singletons, static mutable caches, or unsynchronized shared variables. Ideally each item receives independent inputs and writes distinct outputs; if a limited resource must be shared, design explicit synchronization or a Gradle shared Build Service considering `maxParallelUsages`.

### 4.2. classLoaderIsolation: library isolation, not process isolation

```java
WorkQueue queue = getWorkerExecutor().classLoaderIsolation();
```

Gradle uses a separate classloader for worker code and can add classpaths configured via `ClassLoaderWorkerSpec.getClasspath().from(...)`. Useful when a worker uses a tool version conflicting with libraries on the buildscript classpath.

If you need separate runtime dependencies, below is an **illustrative snippet inside a custom task declaring `@Classpath ConfigurableFileCollection getToolClasspath()`**:

```java
WorkQueue queue = getWorkerExecutor().classLoaderIsolation(spec -> {
    spec.getClasspath().from(getToolClasspath());
});
```

**Do not** treat classloader isolation as a security sandbox. Items still share the same JVM and resources like system properties, working directory, or native state. Items sharing the same classloader requirements must also avoid relying on static mutable state for coordination.

### 4.3. processIsolation: separate worker daemon

```java
WorkQueue queue = getWorkerExecutor().processIsolation(spec -> {
    spec.forkOptions(options -> options.setMaxHeapSize("256m"));
});
```

Work items run in a **worker daemon process**, separate from the Gradle JVM. Worker daemons can **be reused** across items matching classpath, JVM args, heap, system properties, and other criteria; do not assume "each submit spawns a new JVM". To run a tool requiring custom JVM options, configure `ProcessWorkerSpec.forkOptions(...)`; if the tool has separate runtime dependencies, configure its classpath via the spec API.

Process isolation helps with libraries holding unruly global state, yet incurs JVM startup cost, higher memory usage, and requires isolatable/serializable parameters. **It does not fix race conditions when two work items write to the same output path**, nor turn unsafe processing code completely safe. Design independent work items before selecting a mode.

## 5. Complete example: parallel multi-file processing with Java 17+ and Gradle

This example starts with `noIsolation()`, then lets you switch to the other two modes for experimentation. To keep worker classes on a stable classpath compatible with classloader/process isolation, place them in `buildSrc/src/main/java` rather than inline in a script. **No external libraries needed**, using only standard Java and Gradle APIs.

### 5.1. Project structure

```text
worker-api-demo/
├── settings.gradle
├── build.gradle
├── gradlew                     (project Wrapper)
├── gradlew.bat
├── gradle/wrapper/...
├── buildSrc/
│   ├── build.gradle
│   └── src/main/java/org/example/workers/
│       ├── UppercaseParameters.java
│       ├── UppercaseWorkAction.java
│       └── UppercaseFilesTask.java
└── samples/
    ├── a.txt
    ├── b.txt
    └── c.txt
```

`buildSrc` is an auxiliary build automatically built first by Gradle so build logic classes appear on the main script's classpath. You can migrate similar classes into a standalone/convention plugin as the system grows.

**File 1 — `settings.gradle`:**

```groovy
rootProject.name = 'worker-api-demo'
```

**File 2 — `buildSrc/build.gradle`:**

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation gradleApi()
}
```

`gradleApi()` provides `DefaultTask`, `WorkerExecutor`, `WorkAction`, managed file properties, etc. to Java classes in `buildSrc`. No external library repository declarations are required for this example.

### 5.2. File 3 — WorkParameters defining the data contract

**`buildSrc/src/main/java/org/example/workers/UppercaseParameters.java`:**

```java
package org.example.workers;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.workers.WorkParameters;

public interface UppercaseParameters extends WorkParameters {
    RegularFileProperty getInputFile();
    RegularFileProperty getOutputFile();
}
```

Declare only the interface and getters, **never write an implementation**. Gradle automatically generates the parameters object backed by managed properties. `RegularFileProperty` suits input and output files. If a work item also needs a mode, timeout, or optional flag, add `Property<String>`, `Property<Integer>`; for collections use `ListProperty<T>` or `ConfigurableFileCollection`.

### 5.3. File 4 — WorkAction processing exactly one file

**`buildSrc/src/main/java/org/example/workers/UppercaseWorkAction.java`:**

```java
package org.example.workers;

import org.gradle.workers.WorkAction;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public abstract class UppercaseWorkAction
        implements WorkAction<UppercaseParameters> {

    @Override
    public void execute() {
        Path input = getParameters().getInputFile()
                .get().getAsFile().toPath();
        Path output = getParameters().getOutputFile()
                .get().getAsFile().toPath();

        try {
            Files.createDirectories(output.getParent());
            String text = Files.readString(input, StandardCharsets.UTF_8);
            String upper = text.toUpperCase(Locale.ROOT);
            Files.writeString(output, upper, StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(
                    "Cannot process " + input.getFileName(), e);
        }
    }
}
```

Explanation:

1. `WorkAction<UppercaseParameters>` binds the action class to its parameter type.
2. Do not implement `getParameters()`: Gradle injects values from the corresponding `submit` call.
3. `execute()` reads only one file and writes one file; it never references `Project`, `Task`, task `Logger`, or shared mutable state.
4. `Files.readString` and `writeString` use explicit UTF-8 charset, fitting Java 17+.
5. `Locale.ROOT` keeps uppercasing independent of OS locale. This is a demo transformation; for special encodings/scripts or real data processing, select appropriate business rules.
6. On I/O errors, `UncheckedIOException` propagates to the Worker API, causing Gradle to fail the task; never silently skip failing files.

**Each item's output must be distinct.** In this example all sources live in one folder with unique filenames. For inputs spanning multiple subdirectories that might both contain `config.txt`, map outputs by relative path or assign unique names to prevent overwrites.

### 5.4. File 5 — Custom task creating queue and submitting items

**`buildSrc/src/main/java/org/example/workers/UppercaseFilesTask.java`:**

```java
package org.example.workers;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.ConfigurableFileCollection;
import org.gradle.api.file.DirectoryProperty;
import org.gradle.api.file.RegularFile;
import org.gradle.api.provider.Provider;
import org.gradle.api.tasks.InputFiles;
import org.gradle.api.tasks.OutputDirectory;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;
import org.gradle.workers.WorkQueue;
import org.gradle.workers.WorkerExecutor;

import javax.inject.Inject;
import java.io.File;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public abstract class UppercaseFilesTask extends DefaultTask {

    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract ConfigurableFileCollection getSourceFiles();

    @OutputDirectory
    public abstract DirectoryProperty getDestinationDir();

    @Inject
    public abstract WorkerExecutor getWorkerExecutor();

    @TaskAction
    public void uppercaseAll() {
        WorkQueue queue = getWorkerExecutor().noIsolation();

        List<File> sources = new ArrayList<>(getSourceFiles().getFiles());
        sources.sort(Comparator.comparing(File::getName));

        for (File input : sources) {
            Provider<RegularFile> output =
                    getDestinationDir().file(input.getName());

            queue.submit(UppercaseWorkAction.class, params -> {
                params.getInputFile().set(input);
                params.getOutputFile().set(output);
            });
        }

        queue.await();
    }
}
```

Key points in the code:

- `@InputFiles` + `@PathSensitive(RELATIVE)` declares input files; `@OutputDirectory` declares the output directory. Gradle uses this metadata for up-to-date checking and task correctness.
- `@Inject` on the abstract getter injects `WorkerExecutor` into the task. Never instantiate it with `new`.
- `noIsolation()` creates the WorkQueue. To try the other two modes, **change only this queue creation line** per section 8; work item logic remains unchanged.
- The `submit` loop enqueues **all items** before waiting; `sources.sort(...)` only makes submission order deterministic, **not execution or completion order**.
- Each item receives **two managed file properties**. Output paths derive from `getDestinationDir().file(input.getName())`; each input in the example has a distinct name.
- `queue.await()` waits for all items to finish and propagates errors if any item fails. It blocks the task action from continuing while items are still running; avoid unnecessary awaits that might restrict certain cross-task parallelism within the same project. **Never** call `await` inside the loop.
- `queue` is used from one coordinating thread; never share a `WorkQueue` across multiple threads calling `submit` since the interface is not thread-safe.

### 5.5. File 6 — Registering the task via Gradle Groovy DSL

**`build.gradle` at project root:**

```groovy
import org.example.workers.UppercaseFilesTask

tasks.register('uppercaseFiles', UppercaseFilesTask) {
    sourceFiles.from(fileTree('samples') {
        include '*.txt'
    })
    destinationDir.set(layout.buildDirectory.dir('uppercased'))
}
```

- `tasks.register` registers a task of type `UppercaseFilesTask` using Gradle lazy configuration.
- `fileTree('samples') { include '*.txt' }` selects only `*.txt` directly inside `samples/`, matching the unique-filename assumption.
- `layout.buildDirectory.dir('uppercased')` creates a Provider for the destination under `build/`, avoiding hardcoded absolute paths.

### 5.6. File 7 — Input data and run commands

Create the `samples` directory and three UTF-8 files.

On Linux/macOS (Bash):

```bash
mkdir -p samples
printf 'hello\n' > samples/a.txt
printf 'gradle workers\n' > samples/b.txt
printf 'parallel build\n' > samples/c.txt

./gradlew uppercaseFiles --max-workers=4 --console=plain
```

On Windows PowerShell 7:

```powershell
New-Item -ItemType Directory -Force samples | Out-Null
$utf8 = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText('samples\a.txt', "hello`n", $utf8)
[System.IO.File]::WriteAllText('samples\b.txt', "gradle workers`n", $utf8)
[System.IO.File]::WriteAllText('samples\c.txt', "parallel build`n", $utf8)

.\gradlew.bat uppercaseFiles --max-workers=4 --console=plain
```

Note that in PowerShell, `` `n `` inside double-quoted strings represents a newline. In the example above, UTF-8 without BOM is used for consistent byte/content comparison with Bash.

After a successful run, inspect the three files:

```text
build/uppercased/a.txt  -> HELLO
build/uppercased/b.txt  -> GRADLE WORKERS
build/uppercased/c.txt  -> PARALLEL BUILD
```

Each file has **one trailing newline** because sources end with a newline; this **describes file contents**, not Gradle stdout. The task calls neither `println` nor logger inside `WorkAction`; the console may show task outcomes like `> Task :uppercaseFiles` and `BUILD SUCCESSFUL`, though exact log text/length depends on the environment.

**To verify from shell:**

```bash
cat build/uppercased/a.txt
cat build/uppercased/b.txt
cat build/uppercased/c.txt
```

**PowerShell:**

```powershell
Get-Content build\uppercased\a.txt
Get-Content build\uppercased\b.txt
Get-Content build\uppercased\c.txt
```

Output of the three read commands (invoked sequentially):

```text
HELLO
GRADLE WORKERS
PARALLEL BUILD
```

Do not expect fixed run timings: three tiny text files finish so quickly that enabling four workers will not yield measurable speedup.

## 6. How does the Worker API differ from `--parallel` and task dependencies?

| Tool | What runs in parallel | Focus |
| --- | --- | --- |
| `Worker API` | Multiple **work items inside one custom task**. | Splits large work into independent items processed concurrently. |
| `--parallel` / `org.gradle.parallel=true` | Multiple eligible tasks from independent projects in a multi-project build. | Enables task/project-level parallelism where the task graph allows. |
| `--max-workers=N` / `org.gradle.workers.max=N` | Caps total workers available for Gradle-managed parallel work. | Prevents exceeding CPU/memory capacity. |
| `dependsOn(...)` / implicit task dependency | Dictates which task must execute before another. | Ensures data ordering, **does not** automatically spawn parallel work items. |
| `mustRunAfter(...)` | Ordering if both tasks are already in the graph. | Does not add dependencies or parallelize tasks. |

A task can use the Worker API even when **`--parallel` is off**. Because `--parallel` mainly changes how Gradle schedules eligible tasks across projects; the Worker API splits work inside a single task. Still, both share Gradle's worker pool and resource limits, so not every item necessarily runs simultaneously.

`--max-workers=1` is a useful experiment to compare against `--max-workers=4`:

```bash
./gradlew uppercaseFiles --rerun-tasks --max-workers=1 --console=plain
./gradlew uppercaseFiles --rerun-tasks --max-workers=4 --console=plain
```

`--rerun-tasks` forces the task action to re-execute (preventing `UP-TO-DATE` skips); never treat it as a performance flag in regular CI. Measure repeatedly on suitably large workloads on the same machine/JDK/Gradle, tracking both memory and CPU. Small I/O transforms can bottleneck on disk rather than CPU; higher parallelism can sometimes be **slower** due to contention.

Build-wide defaults can go in `gradle.properties`:

```properties
org.gradle.workers.max=4
# Enable task/project-level parallelism when appropriate:
org.gradle.parallel=true
```

When studying the Worker API, do not enable `org.gradle.parallel=true` and mistakenly infer that a single task ran multiple work items. Observe the two levels of parallelism separately.

## 7. Observing the task graph, work items, and up-to-date behavior

### 7.1. `--dry-run` does not show how items execute

```bash
./gradlew uppercaseFiles --dry-run --console=plain
```

`--dry-run` confirms `uppercaseFiles` is in the graph yet **never executes `@TaskAction`**, so no `WorkQueue` is created and no files are written. You typically see only `:uppercaseFiles SKIPPED`, **not three sub-tasks for a/b/c**. Worker items are not task graph nodes.

### 7.2. Rerunning and up-to-date checks

```bash
./gradlew uppercaseFiles --console=plain
./gradlew uppercaseFiles --console=plain
```

Because the task has `@InputFiles` and `@OutputDirectory`, if inputs, configuration, and outputs are unchanged and prior state is valid, Gradle **can** mark `:uppercaseFiles UP-TO-DATE`. Then `@TaskAction` does not run, meaning zero items are submitted. This is **not** a sign the Worker API is broken; that is incremental build behavior.

To test input changes:

```bash
printf 'worker api updated\n' > samples/b.txt
./gradlew uppercaseFiles --console=plain
cat build/uppercased/b.txt
```

New file content must be:

```text
WORKER API UPDATED
```

The current example reprocesses **all** source files whenever the task runs, because per-file incremental work APIs have not been implemented yet. To process only changed files, look into `InputChanges` and `@Incremental`, submitting only necessary items. The Worker API **does not automatically make task logic incremental per file**.

### 7.3. Build cache and Worker API are distinct

Declaring inputs/outputs enables Gradle's up-to-date checking. For a custom task to reuse outputs via the build cache, it must also satisfy caching rules and policies (e.g., `@CacheableTask` on deterministic transforms). The Worker API **does not automatically make tasks cacheable**.

For reproducible outputs, never embed timestamps, completion sequence numbers, or thread IDs into output contents unless modeled explicitly as inputs. Results must be independent of scheduling order.

## 8. Experimenting with switching isolation modes

Because the example places `UppercaseFilesTask`, `UppercaseWorkAction`, and `UppercaseParameters` as Java classes in `buildSrc`, you can experiment by swapping the queue creation line in `uppercaseAll()`.

**A. Lab default (no isolation):**

```java
WorkQueue queue = getWorkerExecutor().noIsolation();
```

**B. Classloader isolation (change just one line):**

```java
WorkQueue queue = getWorkerExecutor().classLoaderIsolation();
```

**C. Process isolation (change just one line):**

```java
WorkQueue queue = getWorkerExecutor().processIsolation();
```

To configure the worker JVM heap, **replace line C** with:

```java
WorkQueue queue = getWorkerExecutor().processIsolation(spec -> {
    spec.forkOptions(options -> options.setMaxHeapSize("256m"));
});
```

Use **only one** of these three variants per run; never create all three queues and submit the same files simultaneously, as items would overwrite each other's outputs. With standard Java code and no external runtime dependencies, output file contents **must be identical across all three modes**; isolation only changes execution mechanism, classloader/process boundaries, and overhead.

If using external libraries for work, classloader/process isolation also requires the worker classpath to include those libraries. Marking compile-only libraries as `compileOnly` avoids polluting the shared classpath; supply runtime dependencies via `spec.getClasspath().from(toolClasspath)` per Gradle guidelines. Missing JARs or version mismatches can cause `ClassNotFoundException` or `NoClassDefFoundError` inside workers.

Never assume `processIsolation()` allows accessing `Project` or mutable task state from an external process. Workers are designed to receive data via `WorkParameters`; separate processes make clean input packaging and serializability even more critical.

## 9. Designing WorkParameters safely for parallelism and isolation

### 9.1. Prefer Gradle managed property types

| Data | Type in WorkParameters |
| --- | --- |
| Strings, booleans, numbers | `Property<String>`, `Property<Boolean>`, `Property<Integer>` |
| Single input/output file | `RegularFileProperty` |
| Single directory | `DirectoryProperty` |
| File set | `ConfigurableFileCollection` |
| Plain data List/Set/Map | `ListProperty<T>`, `SetProperty<T>`, `MapProperty<K,V>` |

Java scalars like String, boolean, or File can work in many cases, yet managed properties provide clean wiring between task configuration and worker parameters while supporting lazy resolution. A `WorkParameters` interface is implemented dynamically by Gradle; Gradle isolates/snapshots parameter values upon submission. **Mutating parameters externally after `submit` is not a mechanism for updating submitted work items.**

### 9.2. Avoid passing Gradle model objects

Never pass `Project`, `Task`, `NamedDomainObjectContainer`, unsupported services, non-serializable objects, classloader-specific objects, or closures capturing the entire project into worker parameters. The Worker API operates on required **values**, not the full Gradle model. Under process isolation, Gradle must also transfer/serialize parameters across to the worker JVM.

**Anti-pattern:**

```java
// DESIGN FLAW: WorkAction should not read mutable Project/Task state.
// project.getProperties().get("token"); // No safe Project context exists.
```

**Alternative:** the task configures `Property<String>` or `RegularFileProperty`; when submitting, pass values/Providers into `WorkParameters`; the worker reads only `getParameters()`.

For build cache and configuration cache compatibility, bind result-affecting data to declared task inputs; `WorkParameters` **do not replace** task input metadata. `WorkAction` itself should also avoid logging secrets, making arbitrary network calls, or writing files outside declared outputs.

### 9.3. Avoiding race conditions and output overwrites

Every item should own a unique output path. Hazards include:

- Two files in different directories both named `config.txt` if mapped solely by basename.
- Two items writing to `build/result.txt`.
- Multiple items mutating a `static HashMap` or thread-unsafe singleton.
- One item reading a file another item is writing without dataflow ordering or a barrier.
- Relying on `submit` order to number results without synchronization.

Fixes typically involve organizing outputs by relative path, unique hashes/names, separating processing phases, or calling `await()` at required barriers. If work must produce one combined file, it is usually better for each worker to write its own file followed by **a final aggregation step** after all workers finish.

### 9.4. Not every task needs process isolation

Spawning separate JVMs consumes memory and adds startup latency. Pick the mode matching the problem to solve:

- Pure, thread-safe code performing independent CPU/I/O work: start with `noIsolation()`.
- Different runtime library versions or class conflict risks: try `classLoaderIsolation()`.
- Libraries using system properties/JVM global state, a different JDK, or needing separate JVM options: pick `processIsolation()`.

Test with representative file sets and measure multiple times. Never equate classloader/process isolation with running untrusted code in a security sandbox.

## 10. Worker errors, cancellation, timeouts, and debugging

### 10.1. When a worker fails

If an input file cannot be read, `UppercaseWorkAction.execute()` throws `UncheckedIOException`. When `queue.await()` runs, Gradle propagates the worker failure back to the task and fails the build. The right response is **fixing the root cause**, never catching and swallowing all worker exceptions to report false success.

Some errors arrive wrapped in `WorkerExecutionException`; use `--stacktrace` and `--info` to locate the underlying cause:

```bash
./gradlew uppercaseFiles --stacktrace --info --console=plain
```

For classpath/process isolation errors, inspect runtime JARs, Java versions, heap limits, and `ClassNotFoundException`, `NoClassDefFoundError`, or `OutOfMemoryError` messages.

### 10.2. Cancellation and timeouts

Workers can receive interrupt signals when a user aborts the build or a task times out. For long-running work, check interruption inside large loops, close streams with try-with-resources, and release resources cleanly. If writing `Thread.sleep(...)` in benchmarks, never swallow `InterruptedException` and keep running blindly.

### 10.3. Do not treat WorkQueue as thread-safe

`WorkQueue.submit()` should be called from the task action thread that created the queue. Spawning extra `Thread`s and calling `submit` concurrently on **the same** `WorkQueue` is not supported; the Gradle API explicitly states `WorkQueue` **is not thread-safe**. The Worker API already handles scheduling, so do not layer manual thread pools on top without careful analysis.

### 10.4. Diagnostic checklist

| Symptom | Common cause | Check/fix |
| --- | --- | --- |
| Only one output file exists | Items overwrite same basename, input fileTree pattern mismatch, or task missing files | Check `sourceFiles`, output paths, and per-item mapping |
| Output file intermittently corrupted | Shared output file/static mutable state, data race | Separate outputs, eliminate shared state, place barriers as needed |
| `--max-workers=4` is no faster than `=1` | Work items too small, I/O bottleneck, or high overhead | Increase workload meaningfully and benchmark multiple runs |
| `--dry-run` creates no files | Dry-run skips task actions | Run normally; never use dry-run to test file outputs |
| `--parallel` does not show 3 sub-tasks | Worker items are not task graph nodes | Use `WorkQueue.submit` to split work within a task |
| Second run shows no worker execution | Task is `UP-TO-DATE` or `FROM-CACHE` | Check task outcome; test modifying inputs or `--rerun-tasks` |
| Worker process starts slowly | Spawning new JVM, heavy heap/classpath setup | Use a lighter isolation mode if safe; measure before optimizing |
| `ClassNotFoundException` | Worker classpath missing library | Configure `spec.getClasspath().from(...)` in the right mode |
| Error isolating/serializing parameters | Passed `Project`, model containers, or incompatible objects | Use only managed types and simple serializable data |
| Build "succeeds" despite worker failure | Swallowed exceptions inside `execute()` | Let exceptions propagate to Gradle; catch only to add context |
| Task invalidates configuration cache | Action accesses Gradle model inside worker, unmodeled data | Pass values via managed `WorkParameters`/typed task inputs |

## 11. Practice exercises

**Exercise 1 — Moving from sequential to parallel.** In `UppercaseFilesTask`, explain the difference between (a) calling `Files.readString` inside the `for` loop and (b) calling `queue.submit` per file followed by `await()`. Why is completion order not guaranteed?

**Exercise 2 — Testing worker limits.** Using many sufficiently large files, rerun with `--max-workers=1` and `--max-workers=4` alongside `--rerun-tasks`. Record time, CPU, and memory. Never claim "4 is 4x faster" unless measured data supports it.

**Exercise 3 — Switching isolation.** Successively swap `noIsolation()` for `classLoaderIsolation()` and `processIsolation()`. Compare output contents, first-run timings, and resource usage. Explain when a custom classpath is needed vs when a separate JVM is needed.

**Exercise 4 — Finding race bugs.** If `samples/one/config.txt` and `samples/two/config.txt` both write to `build/uppercased/config.txt`, predict whether output is deterministic. Propose laying out outputs by relative path to avoid collisions.

**Exercise 5 — Input changes.** Run twice consecutively, then edit `samples/b.txt`. Distinguish `UP-TO-DATE` from WorkAction automatically performing per-file incremental processing.

**Exercise 6 — Simulating failure.** Make an input unreadable using appropriate permissions in a practice directory; observe `UncheckedIOException` and the Gradle stacktrace. Never test with secrets or critical system files.

**Exercise 7 — API design.** Sketch a `WorkParameters` interface for image processing with `RegularFileProperty inputImage`, `RegularFileProperty outputImage`, and `Property<Integer> quality`. Pick an isolation mode when wrapping a non-thread-safe native library and explain why.

### Quick questions and answers

1. **Is a `WorkAction` a Gradle task?** No; a `WorkAction` is a work item inside a task.
2. **Is `--parallel` required for multiple items of one task to run concurrently?** No; the Worker API manages its own scheduling.
3. **Can `WorkerExecutor` be instantiated with `new`?** No; use `@Inject` dependency injection.
4. **Why use `WorkParameters`?** To pass data cleanly, in isolation, compatible across execution modes.
5. **Does `classLoaderIsolation` spawn a separate OS process?** No.
6. **Does `processIsolation` spawn a brand-new JVM per item?** Not necessarily; Gradle can reuse compatible worker daemons.
7. **Can you submit all items and call `await()` once?** Yes, that is the right pattern shown in the example.
8. **Is `WorkQueue` thread-safe?** No; submit from the coordinating thread rather than sharing across threads.
9. **Why might 10 work items still execute in batches?** The scheduler is constrained by `--max-workers`, isolation requirements, and machine resources.
10. **Is a task with declared outputs automatically cacheable?** No; up-to-date checking and the build cache have distinct requirements.

## 12. Official documentation

- **Gradle — Developing Parallel Tasks (Worker API)**: https://docs.gradle.org/current/userguide/worker_api.html
- **Gradle — WorkerExecutor Javadoc** (injection, isolation, await): https://docs.gradle.org/current/javadoc/org/gradle/workers/WorkerExecutor.html
- **Gradle — WorkQueue Javadoc** (submit, await, thread-safety): https://docs.gradle.org/current/javadoc/org/gradle/workers/WorkQueue.html
- **Gradle — WorkAction Javadoc**: https://docs.gradle.org/current/javadoc/org/gradle/workers/WorkAction.html
- **Gradle — WorkParameters Javadoc**: https://docs.gradle.org/current/javadoc/org/gradle/workers/WorkParameters.html
- **Gradle — Implementing Custom Tasks** (typed inputs/outputs): https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- **Gradle — Configuring Builds for Performance** (worker concurrency and parallel execution): https://docs.gradle.org/current/userguide/performance.html
- **Gradle — Configuration Cache Requirements**: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html

**Remember:** The Worker API splits a custom task into multiple independent work items; `WorkerExecutor` provides the execution environment, `WorkQueue` accepts `submit` calls, `WorkParameters` encapsulates data, and `WorkAction.execute()` performs the work. Pick a safe isolation level, avoid shared mutable state and output collisions, and benchmark realistically before scaling worker counts.