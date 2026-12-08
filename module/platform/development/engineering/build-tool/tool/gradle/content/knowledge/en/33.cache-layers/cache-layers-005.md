# Avoiding Access to Project, Global State, and Untracked Data at Execution Time in Gradle

## 1. Lesson goal and context

Gradle does not simply execute commands sequentially in `build.gradle`. It builds a **configuration model**, selects the required tasks, and then checks inputs/outputs to decide whether a task needs to execute or can reuse existing results. When **Configuration Cache** is enabled, Gradle can also persist configuration state for reuse in subsequent runs. When **Build Cache** is enabled, Gradle can restore outputs of a cacheable task from an earlier build, even from a different workspace.

These three mechanisms are only safe when tasks **do not rely on hidden state**. A task may work on the first run yet fail on the second if inside `@TaskAction` or `doLast` it:

- Accesses `Project` to read `project.version`, `project.file(...)`, `project.configurations`, `project.rootDir`, or calls `project.copy`/`project.exec`.
- Reads or mutates `static` fields, singleton mutable maps/counters, global variables, or state inside the Gradle Daemon.
- Calls `System.getenv`, `System.getProperty`, `Instant.now`, `Random`, filesystem/API/network without turning output-affecting data into **task inputs**.
- Creates files outside `@OutputFile`/`@OutputDirectory`, or reads files without declaring `@InputFile`/`@InputDirectory`.
- Depends on an unmodeled working directory, absolute path, locale, timezone, or tool version.
- Launches a subprocess whose result affects outputs without declaring the full executable, arguments, input files, environment, and expected outputs.
- Hides symptoms by disabling caching or forcing `outputs.upToDateWhen { false }` instead of fixing task contracts.

This lesson belongs to **Cache layers** under **Build Tool Gradle**, titled **"Avoiding access to Project, global state, and untracked data at execution time."** Rather than just showing Gradle syntax, it explains **why** errors occur, **which APIs replace them**, **how the cache layers differ**, **how to verify with commands and tests**, and **when a task truly should not be cached**.

### Learning outcomes

After this lesson, learners can:

1. Distinguish the configuration and execution phases, and know when using `Project` is valid.
2. Understand why accessing `Project` inside a task action violates Configuration Cache requirements.
3. Declare task data dependencies using `@Input`, `@InputFile`, `@InputDirectory`, `@Classpath`, `@OutputFile`, `@OutputDirectory`, and `@PathSensitive` where appropriate.
4. Use `Property<T>`, `RegularFileProperty`, `DirectoryProperty`, and `ProviderFactory` to pass values from configuration to task execution.
5. Avoid mutable static/global state and share resources via **Gradle Build Services** when genuinely needed.
6. Distinguish **task up-to-date checks**, **Build Cache**, **Configuration Cache**, and **dependency cache**.
7. Build a Java 17 + Groovy DSL example with a `@CacheableTask` generating a UTF-8 file from an input file and environment provider without touching `Project` in `@TaskAction`.
8. Test input changes, cache hits, missing outputs, and Configuration Cache reuse without guessing results.
9. Diagnose unsafe caching using `--configuration-cache`, `--build-cache`, `--info`, task validation, and TestKit.
10. Recognize operations with side effects, secrets, or real-time behavior whose outputs should **not** be cached like pure transforms.

**Practice environment:** A valid Gradle Wrapper, a Java 17-compatible Gradle version, JDK 17, and Maven Central when downloading JUnit. Unix commands use `./gradlew`; Windows PowerShell uses `.\gradlew.bat`. Examples use Gradle Groovy DSL; a brief Kotlin DSL comparison appears later.

## 2. Four cache/work-avoidance layers: do not mix them up

| Mechanism | What does it reuse? | Key condition | Observable result |
| --- | --- | --- | --- |
| **Configuration Cache** | Configuration result: task graph/configured task state | Valid build scripts, plugin code, configuration inputs, and compatibility | Configuration cache reuse message |
| **Task up-to-date checks** | Outputs already present in the **same workspace** | Matching inputs/outputs and local execution history | `UP-TO-DATE` |
| **Build Cache** | Task outputs stored by cache key | Cacheable task, complete inputs, and identical content/implementation | `FROM-CACHE` |
| **Dependency cache** | Downloaded external modules/JARs/metadata | Repository resolution/caching policies | Avoids repeated dependency downloads; not task output reuse |

The four mechanisms are related yet serve different purposes:

~~~text
Gradle invocation
       |
       v
Configuration Cache?
       |    cache hit -> restore configured task graph
       |    cache miss -> run configuration and store graph if valid
       v
Task graph
       |
       +--> Task A: UP-TO-DATE? ------> skip action
       |
       +--> Task B: Build Cache hit? -> FROM-CACHE, restore outputs
       |
       +--> Task C: must run ---------> @TaskAction / doLast
       |
       v
Artifact dependencies use the dependency cache when resolution is needed
~~~

**Do not equate these signals:**

- `UP-TO-DATE` reflects local history and existing outputs, not `FROM-CACHE`.
- `FROM-CACHE` indicates outputs were retrieved from Build Cache, not proving a Configuration Cache hit.
- A Configuration Cache hit **does not guarantee** tasks are up-to-date: changing a task input can make a task run even when configuration state is reused.
- A task with no outputs can still be configuration-cache friendly, yet **has no useful artifact for Build Cache reuse**.
- The dependency cache can avoid re-downloading JUnit, yet proves nothing about whether `test` or custom tasks passed.

**Key safety point:** Configuration Cache cares about **storing and reconstructing the configuration model**; Build Cache/up-to-date checks care about **completeness and determinism of the input -> output relationship**. A task can be Configuration Cache compatible yet **broken for Build Cache** if it has a hidden input.

## 3. Two phases and the boundary of the Project API

Gradle has two commonly discussed phases:

1. **Configuration phase:** evaluates `settings.gradle`/`build.gradle`, applies plugins, registers/configures tasks, and wires providers and task dependencies.
2. **Execution phase:** runs the actions of selected tasks, possibly in parallel and possibly skipped on up-to-date/cache hits.

Task classes are instantiated and configured in build scripts. During configuration, **accessing `Project` is valid and often necessary** to determine:

- `project.version`, `project.group`, or project directories.
- `project.layout`, `project.providers`, and extensions.
- `tasks.register` or `tasks.named`.
- Java toolchains, configurations, and dependency declarations.
- Input providers wired into task properties.

**Critical boundary:** do not access the `Project` object from **`@TaskAction`**, `doFirst`, `doLast`, or task properties serialized into Configuration Cache. Tasks should receive **modeled values** and Gradle-injected services rather than reaching back into `Project` at runtime.

### 3.1. Anti-pattern: reading Project.version from a task action

~~~groovy
tasks.register('badVersionReport') {
    doLast {
        // DO NOT DO THIS: Project is accessed during execution.
        def currentVersion = project.version
        def destination = project.file("$buildDir/version.txt")
        destination.parentFile.mkdirs()
        destination.text = currentVersion.toString()
    }
}
~~~

Why is this wrong?

1. `project.version` accesses the mutable `Project` model while the task runs, violating Configuration Cache requirements.
2. `project.file` and `buildDir` couple the task action to `Project`/build script state.
3. Version is **not declared as a task input**, so up-to-date/Build Cache may treat two builds with different versions as identical.
4. The output file is **not declared as `@OutputFile`**, so Gradle does not know which output to check/restore.
5. The task uses a closure capturing the Gradle model inside `doLast`, easily causing serialization errors when Configuration Cache is enabled.

Even if the task creates the right file today, that does not prove it is reliable under caching, parallel execution, or CI.

### 3.2. The right way: turn values into declared inputs

Typed task version:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class WriteVersionTask extends DefaultTask {
    @Input
    abstract Property<String> getReleaseVersion()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void writeVersion() {
        def path = destination.get().asFile.toPath()
        java.nio.file.Files.createDirectories(path.parent)
        java.nio.file.Files.writeString(
            path,
            releaseVersion.get() + '\n',
            java.nio.charset.StandardCharsets.UTF_8
        )
    }
}

tasks.register('writeVersion', WriteVersionTask) {
    // Access project.version during CONFIGURATION to wire @Input.
    releaseVersion.set(project.version.toString())
    destination.set(layout.buildDirectory.file('version.txt'))
}
~~~

This is a **task type excerpt** for a Groovy `build.gradle`, not part of the main demo in section 8. Key transformations:

- `Project` is read during **configuration** to wire `releaseVersion`.
- The task action reads only `releaseVersion.get()` and `destination.get()` from the **task itself**.
- `@Input` includes the version in the input snapshot.
- `@OutputFile` declares the generated artifact.
- `Files.writeString` performs I/O against the configured output path.

**Nuance:** reading certain Gradle project properties or files/environment variables directly at configuration time can become **configuration inputs** tracked by Gradle. However, task outputs still need **explicit task inputs** so up-to-date/Build Cache know which values determine the output. Do not rely on Configuration Cache auto-tracking to replace task input declarations.

### 3.3. Project.getLogger vs. Task.getLogger

There is no need for `project.logger` inside a task action. `DefaultTask` already provides `logger`:

~~~groovy
@TaskAction
void run() {
    logger.lifecycle('Task action is running')
}
~~~

This is an illustrative method inside a task type. Similarly, instead of `project.file('...')`, pass a `RegularFileProperty`/`DirectoryProperty` from configuration. Instead of `project.exec`, inject `ExecOperations` when a subprocess is genuinely needed.

## 4. Symptoms of Project-at-execution errors

| Code in task action | Problem | Alternative design |
| --- | --- | --- |
| `project.version` | Reads mutable Gradle `Project` model | `@Input Property<String>` wired at configuration |
| `project.file('config.txt')` | Resolves path via `Project` at execution | `@InputFile RegularFileProperty` |
| `project.buildDir` | Relies on mutable `Project`/`buildDir` state | `@OutputFile` or `@OutputDirectory` from `layout.buildDirectory` |
| `project.configurations.runtimeClasspath` | Accesses dependency model in wrong phase | `@Classpath ConfigurableFileCollection` wired beforehand |
| `project.copy { }` | File operation via `Project` | Injected `FileSystemOperations.copy` service |
| `project.exec { }` | External process via `Project` | `ExecOperations.exec` or `Exec` task |
| `project.rootProject` | Touches another project's mutable model | Inputs/file locations wired by consumers; no cross-project lookup |
| `tasks.getByName(...)` in action | Pulls task model at execution | Declare task output/provider dependency during configuration |
| `afterEvaluate` stashing `Project` in static map | Both mutable state and fragile lifecycle | Typed provider/task input, convention plugin |
| `doLast` closure capturing `Project`/another `Task` | Hard to serialize, Configuration Cache violation | Custom typed task; capture only immutable/serializable values if needed |

Not every `Task` access is forbidden inside a task action: using **the task itself** via `logger`, task input/output getters, and supported injected services is normal. The boundary is the **Project model and live mutable state that cannot be reconstructed cleanly from the cached task graph**, plus Gradle APIs disallowed at execution time.

### 4.1. Why "capturing Project into a local variable" is still wrong

Example:

~~~groovy
def p = project
tasks.register('stillWrong') {
    doLast {
        logger.quiet(p.version.toString())
    }
}
~~~

Renaming `project` to `p` only changes the variable name. The closure still holds a reference to the **`Project` object**, making the task action incompatible with Configuration Cache. You must capture a **detached value**, and if the output depends on that value, declare it as an input.

One fix is reading `project.version.toString()` at configuration time and passing that string into a task property. Never merely capture a string into `doLast` without declaring `@Input`: the task would lack a complete contract for the data it uses.

## 5. Global state: why static/singletons are not a task's source of truth

The Gradle Daemon can persist across multiple invocations. Tasks can execute in parallel; Configuration Cache can restore the task graph in a different JVM lifecycle; Build Cache can transfer outputs across CI agents. Therefore, **mutable static state** or singletons holding information from earlier tasks are not reliable sources for determining outputs.

Anti-pattern:

~~~groovy
class GlobalBuildCounter {
    static int count = 0
}

tasks.register('badCounter') {
    doLast {
        GlobalBuildCounter.count++
        logger.lifecycle('count=' + GlobalBuildCounter.count)
    }
}
~~~

The first run may print `1`, and a subsequent run in the same Daemon may print another value; yet if Gradle spawns a new classloader, uses another daemon, or reuses Configuration Cache differently, the value can reset to `1`. **There is no contract guaranteeing** static counters persist across builds.

If a cacheable task uses that counter to generate a file without declaring an input representing it, the same cache key can produce different outputs. This is a **determinism violation**; adding `@CacheableTask` will not fix it.

### 5.1. Other dangerous sources of global state

- Mutable singleton maps, arrays, or caches shared across tasks.
- `System.setProperty` used to communicate between tasks.
- Mutating `user.dir`, global locale, or process timezone.
- Static variables holding an HTTP/database/socket connection.
- Java `ThreadLocal` assuming a task always runs on a fixed thread.
- Unseeded `Random`, `UUID.randomUUID()`, and current wall-clock time when outputs must be reproducible.
- Hostnames, PIDs, temporary directories, or absolute workspace paths that vary by machine.
- Reading mutable service state on which task outputs depend without declaring tracked inputs.

Not every static **constant** is wrong: an immutable `static final String SUFFIX = '!'` can be safe. The problem is **mutable state affecting outputs outside the input contract**, especially across multiple tasks and Gradle invocations.

### 5.2. When resources must be shared: use Gradle Build Services

If multiple tasks must share **a runtime resource** (rate limiter, connection-limited HTTP client, expensive scanner, coordination lock), Gradle provides **shared build services**:

1. Write a class implementing `BuildService<Parameters>`.
2. Register it via `gradle.sharedServices.registerIfAbsent(...)` during configuration.
3. Connect the service provider to tasks via a supported property, typically `@ServiceReference` or `@Internal`.
4. Optionally configure `maxParallelUsages` to cap concurrent tasks.
5. Let Gradle manage the lifecycle and recreate the service when needed, including on Configuration Cache hits.

A Build Service is **not** a substitute for task inputs. If a service reads data affecting outputs (such as a database schema version), the task still needs a **tracked input value**. A service used purely for sharing a connection or synchronization may not need to be a task input, whereas any data it returns that changes artifacts must be modeled according to cache rules.

### 5.3. Example Build Service with concurrency limit

Illustrative architecture snippet, not part of the full runnable demo:

~~~groovy
import org.gradle.api.services.BuildService
import org.gradle.api.services.BuildServiceParameters
import org.gradle.api.services.ServiceReference
import org.gradle.api.provider.Property

abstract class ApiPermitService
        implements BuildService<BuildServiceParameters.None>, AutoCloseable {
    @Override
    void close() {
        // Close external resource if opened, independent of task ordering.
    }
}

def permit = gradle.sharedServices.registerIfAbsent(
    'apiPermit', ApiPermitService
) {
    maxParallelUsages = 1
}
~~~

Consumer tasks need a property annotated with `@ServiceReference` or `@Internal` per the API; wiring the provider and creating the HTTP client depend on your implementation. **Do not** grab a static `ApiPermitService.INSTANCE` as a shared "cache." If a service performs network side effects, tasks calling that API are generally **unsuitable for Build Cache** unless proven pure with complete inputs/outputs.

## 6. Untracked data: a correctness bug, not just a performance bug

A cacheable task can be modeled as:

~~~text
Output = f(
    task implementation,
    declared scalar inputs,
    declared input files,
    normalized classpaths,
    tool/runtime versions,
    declared environment influences
)
~~~

If the task actually reads extra data `hiddenInput`:

~~~text
Output = f(declaredInputs, hiddenInput)
~~~

while the cache key hashes only `declaredInputs`, **two runs share the same cache key yet have different outputs**. When Gradle restores the old result from Build Cache or marks the task `UP-TO-DATE`, the artifact can be wrong with no exception raised.

### 6.1. Anti-pattern: reading an environment variable directly inside an action

~~~groovy
tasks.register('badEnvReport') {
    outputs.file(layout.buildDirectory.file('env.txt'))

    doLast {
        // Not declared as a task input.
        def value = System.getenv('REPORT_LABEL') ?: 'local'
        def result = layout.buildDirectory.file('env.txt').get().asFile
        result.parentFile.mkdirs()
        result.text = value
    }
}
~~~

This is an **anti-pattern** because it may capture Project `layout` in the action and read `REPORT_LABEL` without declaring it as an input. When the env var changes while source files do not, up-to-date checks may decide the task does not need to run.

**The right way:** wire the value via `providers.environmentVariable('REPORT_LABEL').orElse('local')` during **configuration** into a task's `@Input Property<String>`. The task action only calls `label.get()`. When the label changes, the input snapshot changes, causing the task to re-run or use a different cache key.

### 6.2. Reading environment variables at configuration time is not always forbidden

A common misconception: Gradle Configuration Cache can track **reads of environment variables and system properties at configuration time**, even via certain Java/Groovy APIs, through instrumentation. When the value changes, the configuration cache can be invalidated.

However, that approach is **often suboptimal** when an environment variable only affects one task's output:

~~~groovy
// Eager, may turn env into a configuration input:
def label = System.getenv('REPORT_LABEL') ?: 'local'
~~~

Better:

~~~groovy
// Lazy provider wired to the task's @Input:
def labelProvider = providers.environmentVariable('REPORT_LABEL')
    .orElse('local')
~~~

When the provider is wired and **read only at execution time**, changing the env var can change only the task input **without invalidating the entire Configuration Cache**. Gradle's tracking of configuration-time reads does not replace task input declarations.

### 6.3. Anti-pattern: reading files outside input files

~~~groovy
@TaskAction
void generate() {
    def config = new File('/tmp/custom-tool/config.txt').text
    // Output file depends on config, yet config is not declared as an input.
}
~~~

This illustrates a method snippet, not standalone code. If the external file changes, Gradle does not know the output needs regeneration. Solution: declare `@InputFile` with `RegularFileProperty` or `@InputDirectory`/`ConfigurableFileCollection` for every influencing file. For optional files, use `@Optional` with proper semantics and explicitly handle missing files.

### 6.4. Anti-pattern: timestamps/randomness in reproducible artifacts

~~~groovy
@TaskAction
void generate() {
    def id = java.util.UUID.randomUUID()
    // Uses id to write output without declaring an input.
}
~~~

Task output differs every run despite identical declared inputs. If reproducible artifacts are truly required, promote the seed/identifier to `@Input` and use a deterministic algorithm. If the output is intentionally a non-cacheable timestamp/session ID, **do not annotate `@CacheableTask`** and do not assume up-to-date reuse.

### 6.5. Subprocesses and network

Using the `ExecOperations` service to launch external commands is far more Gradle-API-friendly than `project.exec` inside a task action. However, **`ExecOperations` does not automatically track external data**:

- Executable path/version must be clearly identified.
- Arguments/environment variables affecting output must be declared `@Input`.
- Input files/directories need `@InputFiles`/`@InputDirectory`.
- Output artifacts need `@OutputFile`/`@OutputDirectory`.
- Reading unstable network state is hard to cache safely; consider making the task non-cacheable or snapshotting external data into a versioned input artifact.

A task calling a service that returns fresh data every invocation yet treating the result as cacheable under the same key will be wrong, even if the code never touches `Project`.

## 7. Task contract: input/output properties and annotations

A custom Gradle task should provide an **explicit declaration** of what it consumes and produces. Common annotations:

| Annotation | Meaning | Example |
| --- | --- | --- |
| `@Input` | Scalar/serializable value output depends on | `Property<String>` version, mode, flags |
| `@InputFile` | A single source file | YAML/JSON config, template |
| `@InputFiles` | A collection of files | Source files, templates, dependency files |
| `@InputDirectory` | Input directory | Assets tree |
| `@Classpath` | File collection normalized with classpath semantics | Tool/library classpath |
| `@CompileClasspath` | Classpath input normalized by Java compile ABI where appropriate | Java compiler-related classpath |
| `@OutputFile` | A single generated file | `build/generated/result.txt` |
| `@OutputDirectory` | An output directory | `build/generated/pages` |
| `@Optional` | Input property allowed to have no value | Optional config file |
| `@PathSensitive` | How paths affect input identity | `RELATIVE`, `NAME_ONLY`, `NONE`, `ABSOLUTE` |
| `@IgnoreEmptyDirectories` | Ignore empty directories when fingerprinting file sets | File trees |
| `@SkipWhenEmpty` | Skip task if input collection has no matching source files | Source-processing tasks |
| `@Internal` | Property is neither task input nor output | Injected service/implementation detail |
| `@LocalState` | Local file/directory state, not a portable output | Local working cache |
| `@Destroys` | Location deleted by the task | Clean-like task |

**Warning about `@Internal`:** if a value **genuinely determines the output**, marking it `@Internal` breaks the contract. `@Internal` is not a trick to hide inputs from Gradle "for less tracking" while expecting correct caching.

### 7.1. File path normalization affects remote Build Cache

An input file at:

~~~text
/home/alice/work/demo/src/message/name.txt
~~~

and an equivalent file at:

~~~text
C:\ci\agent\demo\src\message\name.txt
~~~

have identical contents yet different absolute paths. If the task cache key depends on the absolute path, two builds cannot share cache entries despite identical semantics.

For an input file inside the project where only content/relative location matters, typically use:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getNameFile()
~~~

When the relative path in the input snapshot stays stable, Build Cache has a chance to reuse across workspaces. However, **`RELATIVE` is not always right**: if the absolute location itself is part of the required output, re-evaluate relocatability rather than "hiding" path info that genuinely affects output.

### 7.2. Why does @Classpath have special semantics?

Classpath JAR files contain ZIP metadata, filenames, and ordering that affect Java linkage differently from arbitrary input files. `@Classpath` applies corresponding normalization, filtering out certain changes irrelevant to semantics. `@CompileClasspath` is designed for ABI-sensitive classpath inputs where appropriate.

Do not attach `@Classpath` to arbitrary folders: if a task reads a JSON template, use explicit `@InputFile`/`@PathSensitive`. Only use `@Classpath` when the task consumes tool JARs or actual Java classpaths.

### 7.3. Do not declare overlapping outputs

If two tasks both write to:

~~~text
build/generated/result.txt
~~~

Gradle struggles to tell which task owns the output, and up-to-date/caching states can become wrong or disabled. Give each task its own outputs:

~~~text
build/generated/taskA/result.txt
build/generated/taskB/result.txt
~~~

If task B needs task A's output, wire **the `Provider` of task A's output** as B's input instead of hardcoding paths and guessing execution order.

### 7.4. Default does not mean tracking

A `DefaultTask` can run an action without declaring inputs/outputs. It does not automatically become cacheable. `@CacheableTask` is an **opt-in** for custom task types, used only when outputs are fully determined by declared inputs and task implementation.

Applying `@CacheableTask` when inputs are missing is usually worse than omitting it: Gradle can restore **the wrong output "successfully."** Some built-in tasks are non-cacheable by default due to side effects/cost profiles. `@DisableCachingByDefault` or an intentionally non-cacheable task can be the right choice.

## 8. Hands-on demo: Java 17 + Groovy DSL + cacheable custom task

We build **a runnable Gradle project** whose custom task generates a greeting file from:

- Input file `src/message/name.txt`.
- Environment variable `GREETING_SUFFIX` (defaults to `!` if absent).
- Output file `build/generated/greeting.txt`.

The task action **does not access `Project`**, uses no static state, and does not read env vars directly. Sources affecting output are declared via `@InputFile`/`@Input`, and the output via `@OutputFile`. A separate Java 17 class reads the result file and prints to stdout. A JUnit test verifies the file-reading function, while Gradle commands verify cache behavior.

### 8.1. Project structure

~~~text
cache-safe-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── message/
│   │   └── name.txt
│   ├── main/
│   │   └── java/demo/ReadGreeting.java
│   └── test/
│       └── java/demo/ReadGreetingTest.java
└── build/             (created by Gradle; do not commit)
~~~

**Gradle Wrapper** must be properly generated by Gradle; `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties` must not be replaced by empty files. Choose a Gradle distribution compatible with Java 17 and an available JDK 17 toolchain.

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'cache-safe-lab'
~~~

### 8.3. Complete `build.gradle`

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

@CacheableTask
abstract class GenerateGreeting extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getNameFile()

    @Input
    abstract Property<String> getSuffix()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def source = nameFile.get().asFile.toPath()
        def destination = outputFile.get().asFile.toPath()

        String name = Files.readString(
            source,
            StandardCharsets.UTF_8
        ).strip()

        if (name.isEmpty()) {
            name = 'bạn'
        }

        String result = 'Xin chào, ' + name + suffix.get() + '\n'

        Files.createDirectories(destination.parent)
        Files.writeString(
            destination,
            result,
            StandardCharsets.UTF_8
        )
    }
}

tasks.register('generateGreeting', GenerateGreeting) {
    nameFile.set(
        layout.projectDirectory.file('src/message/name.txt')
    )

    suffix.set(
        providers.environmentVariable('GREETING_SUFFIX')
            .orElse('!')
    )

    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
~~~

**Key points in this file:**

1. `plugins { id 'java' }` provides the Java compile/test lifecycle for the Java 17 reader/test. Custom tasks do not have to be Java compilation tasks.
2. `@CacheableTask` marks the task type eligible to store/restore outputs via Build Cache if all contracts hold.
3. `@InputFile` identifies the source file; `@PathSensitive(RELATIVE)` avoids putting the absolute workspace root into input identity when only the relative path matters.
4. `@Input Property<String> suffix` declares the environment variable that genuinely affects output.
5. `@OutputFile RegularFileProperty outputFile` declares the generated file.
6. `@TaskAction` uses `nameFile.get()`, `suffix.get()`, and `outputFile.get()` — **task properties only**, never calling `project.file` or `project.layout`.
7. `Files.readString`/`Files.writeString` use explicit UTF-8; output uses a fixed `\n` character for cross-OS consistency.
8. `layout.projectDirectory`/`layout.buildDirectory`/`providers.environmentVariable` are used inside the **configuration action** of `tasks.register` to wire input/output providers, never accessed inside the task action.
9. `orElse('!')` ensures deterministic results when `GREETING_SUFFIX` is absent.
10. No network, timestamp, randomness, or global mutable state affects the output.

**Limitation:** The demo processes a single input file. In real work, if a task also reads template files, plugin configuration files, or tool executables, **each of those sources must also be declared**. Never assume a task is always cache-correct merely because its class has three annotations.

### 8.4. `src/message/name.txt`

~~~text
Linh
~~~

The file may end with a standard newline. `String.strip()` strips leading/trailing whitespace, so both `Linh` and `Linh\n` yield the name `Linh`.

### 8.5. `src/main/java/demo/ReadGreeting.java`

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadGreeting {
    private ReadGreeting() {
    }

    public static String read(Path file) throws IOException {
        return Files.readString(file, StandardCharsets.UTF_8)
            .stripTrailing();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Provide the generated greeting file path"
            );
        }

        System.out.println(read(Path.of(args[0])));
    }
}
~~~

`ReadGreeting` uses the Java 17 standard library, reads the output file, and strips the trailing newline before printing. It is **not a custom Gradle task**, so there is no `Project` or Gradle API in the Java source. Passing the file path as a CLI argument proves the task output actually exists.

### 8.6. `src/test/java/demo/ReadGreetingTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReadGreetingTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void readsUtf8Greeting() throws IOException {
        Path input = temporaryDirectory.resolve("greeting.txt");
        Files.writeString(
            input,
            "Xin chào, Linh!\n",
            StandardCharsets.UTF_8
        );

        assertEquals(
            "Xin chào, Linh!",
            ReadGreeting.read(input)
        );
    }
}
~~~

This is a JUnit Jupiter test checking the Java UTF-8 reading function, **not** a Gradle TestKit test. Passing `test` does not prove `GenerateGreeting` declares all inputs properly or supports Configuration Cache reuse; later sections add those checks.

### 8.7. Running the project for the first time

When the `GREETING_SUFFIX` environment variable is unset:

~~~bash
./gradlew clean classes test generateGreeting \
    --configuration-cache --build-cache --info
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean classes test generateGreeting --configuration-cache --build-cache --info
~~~

The first command runs multiple tasks (`clean`, `compileJava`, `test`, `generateGreeting`). `generateGreeting` reads `src/message/name.txt` and creates:

~~~text
build/generated/greeting.txt
~~~

**Exact** file content:

~~~text
Xin chào, Linh!
~~~

Because the task code appends `\n`, the file ends with one line feed character. On Linux/macOS terminals you can inspect the file with `cat build/generated/greeting.txt`; on PowerShell use `Get-Content build/generated/greeting.txt`.

### 8.8. Running the Java 17 reader to verify the artifact

~~~bash
java -cp build/classes/java/main demo.ReadGreeting \
    build/generated/greeting.txt
~~~

Java main stdout:

~~~text
Xin chào, Linh!
~~~

The `java` command only runs the reader class compiled by `./gradlew classes`; it **does not invoke `generateGreeting`**. If the output does not exist yet, Java throws `IOException`; run the generating task beforehand.

### 8.9. Checking Java independently with `javac`/`java`

If you want to verify the Java source itself without Gradle `JavaCompile`:

~~~bash
mkdir -p manual-classes

javac -encoding UTF-8 -d manual-classes \
    src/main/java/demo/ReadGreeting.java

java -cp manual-classes demo.ReadGreeting \
    build/generated/greeting.txt
~~~

Stdout remains:

~~~text
Xin chào, Linh!
~~~

**Note:** `javac`/`java` do not run custom tasks. This only verifies the Java 17 reader. Output `build/generated/greeting.txt` still must be generated by the Gradle task first. On Windows PowerShell, adjust line continuations and use Windows paths if desired; this Java command has only one classpath entry so no multi-entry separator adjustments are needed.

### 8.10. Toggling suffix to test tracked inputs

On Linux/macOS:

~~~bash
GREETING_SUFFIX='!!!' ./gradlew generateGreeting \
    --configuration-cache --build-cache --info
~~~

Task output when `GREETING_SUFFIX=!!!`:

~~~text
Xin chào, Linh!!!
~~~

On Windows PowerShell:

~~~powershell
$env:GREETING_SUFFIX = "!!!"
.\gradlew.bat generateGreeting --configuration-cache --build-cache --info
Get-Content build/generated/greeting.txt
Remove-Item Env:GREETING_SUFFIX
~~~

When `suffix` changes from `!` to `!!!`, `@Input suffix` changes, so the task does not share the same input snapshot. Gradle re-runs or restores the cached output for **the new suffix key** if already present. Configuration Cache does not have to invalidate just because an execution-time provider value changed.

After removing the env var, run:

~~~bash
./gradlew generateGreeting --configuration-cache --build-cache --info
~~~

Output returns to `Xin chào, Linh!` whether Gradle executes or restores the matching key. **Never promise the task action definitely re-runs**: if Build Cache already stored the output for suffix `!`, Gradle can restore it quickly and still be right.

### 8.11. Changing the input file to prove no data is missed

Edit `src/message/name.txt` to:

~~~text
Mai
~~~

Then run:

~~~bash
./gradlew generateGreeting --configuration-cache --build-cache --info
~~~

With suffix absent, expected content:

~~~text
Xin chào, Mai!
~~~

Because `@InputFile` snapshots the changed file contents, the task cannot reuse `Linh`'s output unless there is a cache key for `Mai`. If a cache entry for `Mai` already existed, `FROM-CACHE` can still appear, yet the file must correctly say `Mai`.

### 8.12. Distinguishing `UP-TO-DATE` and `FROM-CACHE` in this demo

First time an input configuration has no existing output/history:

~~~bash
./gradlew generateGreeting --build-cache --info
~~~

The task normally executes its action, writes the file, and may store a cache entry.

Run **again with identical inputs** in the same workspace:

~~~bash
./gradlew generateGreeting --build-cache --info
~~~

The result is usually `UP-TO-DATE` because outputs already exist and inputs have not changed.

If you delete **only the generated output** or run `clean`, then run again with the same inputs:

~~~bash
./gradlew clean generateGreeting --build-cache --info
~~~

Gradle can retrieve outputs via Build Cache and report `FROM-CACHE`, provided the task is truly cacheable, caching is enabled, the cache entry exists, and nothing changed the cache key. On a miss, the task action runs. Do not assume `clean` forces Configuration Cache to hit or miss; changing command-line targets can select a different configuration cache entry.

**Takeaway:** `UP-TO-DATE` and `FROM-CACHE` are both ways to **avoid running the action**, yet rely on two different mechanisms. Verify correctness by **output contents**, not just status labels.

## 9. Wrong and right examples for environment, files, and outputs

### 9.1. Wrong way: works on the first run, yet has hidden inputs

~~~groovy
tasks.register('badGreeting') {
    outputs.file(layout.buildDirectory.file('bad/greeting.txt'))

    doLast {
        // Wrong: reading environment directly at execution time.
        String suffix = System.getenv('GREETING_SUFFIX') ?: '!'

        // Wrong: reading a source file without declaring inputs.file.
        String name = new File('src/message/name.txt').text.strip()

        // Wrong: using project/buildDir at execution time.
        def output = project.file("$buildDir/bad/greeting.txt")
        output.parentFile.mkdirs()
        output.text = 'Xin chào, ' + name + suffix
    }
}
~~~

Even though `outputs.file` declares the output, Gradle **does not know** that changing `name.txt` or `GREETING_SUFFIX` affects the output because they were not declared as inputs. Using `Project` inside `doLast` is also incompatible with Configuration Cache.

### 9.2. Right way: pure task action driven by inputs/outputs

In `GenerateGreeting`:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getNameFile()

@Input
abstract Property<String> getSuffix()

@OutputFile
abstract RegularFileProperty getOutputFile()
~~~

and:

~~~groovy
tasks.register('generateGreeting', GenerateGreeting) {
    nameFile.set(layout.projectDirectory.file('src/message/name.txt'))
    suffix.set(providers.environmentVariable('GREETING_SUFFIX').orElse('!'))
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}
~~~

The task action reads only typed properties. Every piece of data affecting output in the demo has been declared. If you later add a template or CLI flag, you must add an input property for it.

### 9.3. Is reading a config file at configuration time always wrong?

Modern Gradle uses instrumentation to track many **configuration-time file reads**. For example:

~~~groovy
def flags = file('tool.conf').text
~~~

if placed in configuration, can be recorded as a **configuration input**, invalidating Configuration Cache when the file changes. This differs from secretly reading a file inside a task action without declaring an input. However, reading a frequently changing config file during configuration can trigger unnecessary reconfiguration.

For a simple text file, use:

~~~groovy
def contentProvider = providers.fileContents(
    layout.projectDirectory.file('tool.conf')
).asText
~~~

If the provider is wired into a task's `@Input Property<String>` and read only at execution time, changing the file can affect only that task without reconfiguring the whole build. Still, determine the proper file type, encoding, and whether the input should be `@InputFile` (preserving file identity/path/content) or `@Input` (holding the text value) according to real semantics.

## 10. Mutable external state: hard-to-spot causes of wrong cache hits

Not all data read by a task comes from a static file. The following sources are often overlooked:

| Source | Risk | Right approach |
| --- | --- | --- |
| `System.getenv('MODE')` in action | Env changes while input key stays unchanged | `providers.environmentVariable` -> `@Input` |
| `System.getProperty('region')` | Daemon JVM property unstable across environments | `providers.systemProperty` -> `@Input` |
| `Instant.now()` | New timestamp every run | Intentional build-time input or non-cacheable task |
| `UUID.randomUUID()` | Non-deterministic output | Declared seed/ID or do not cache |
| `Locale.getDefault()` | Formatting differs between CI and dev machines | Use `Locale.ROOT` or declare locale as `@Input` |
| `ZoneId.systemDefault()` | Date/time differs across timezones | Fix zone or declare zone input |
| OS line separator | Output bytes differ between Windows and Linux | Explicit `\n` if artifact needs identical bytes |
| Absolute project dir | Build Cache not relocatable | `PathSensitivity.RELATIVE` and avoid writing absolute paths |
| Network response | Remote data changes outside Gradle | Versioned input snapshot or non-cacheable fetch |
| External CLI tool | Executable/version/output can vary | Declare executable/version/args/files/env; verify reproducibility |
| Working directory | Task depends on where shell ran | Resolve inputs/outputs from `ProjectLayout` at configuration |
| File existence check | Input file tree changes untracked | Declare file collection/dir input with matching semantics |
| System temp files | Other tasks/OS can alter data | Use task-owned temporary dirs/local state |
| Shared mutable map | Parallel tasks race on writes | Typed task properties/dedicated `BuildService` |

### 10.1. Environment data in task outputs can be sensitive

Never put tokens/passwords into task outputs, logs, or a shared Build Cache. Even though `providers.environmentVariable('TOKEN')` provides lazy reading, if wired as `@Input` on a **cacheable task**, sensitive data can still enter input fingerprinting, reports/cache metadata, and execution outputs. That does not guarantee information security.

For publish/deploy tasks calling services with credentials:

- Keep secrets in a CI secret store or appropriate Gradle credentials APIs.
- Avoid printing, serializing, or storing tokens inside generated artifacts.
- Trigger side effects only when selected; do not cache "published" outputs as pure transforms.
- Never treat `@CacheableTask` as the default for upload/release/network mutation tasks.
- Separate task inputs used to compute artifacts from runtime credentials used to deliver artifacts.

### 10.2. Never use a `static` variable to pass data between two tasks

Task A writing to a static map and task B reading from it creates hidden coupling:

~~~groovy
class Holder {
    static Map<String, String> state = [:]
}
~~~

If Gradle runs task B without running A because A was `UP-TO-DATE`/`FROM-CACHE`, the map can be empty. Under parallel execution, tasks can race. On Configuration Cache restoration, static maps do not represent cached task outputs.

Instead, have A produce `@OutputFile` and B consume `@InputFile` from A's output provider. Gradle infers the proper task dependency and inspects files to fingerprint inputs. When sharing connections, `BuildService` serves a different purpose and must manage concurrency/lifecycles.

## 11. Task dependencies via file providers instead of Project lookup

Suppose task `generateGreeting` produces an output file and `verifyGreeting` needs it. Do not write:

~~~groovy
tasks.register('badVerify') {
    doLast {
        // Wrong: accessing Project/tasks during execution.
        def producer = project.tasks.getByName('generateGreeting')
        // Wrong: hardcoded path and missing automatic dependency wiring.
        logger.quiet(new File('build/generated/greeting.txt').text)
    }
}
~~~

Instead of looking up the task object at execution time, define a consumer task with `@InputFile` and wire the output provider during configuration:

~~~groovy
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class PrintGreetingTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getGreetingFile()

    @TaskAction
    void printFile() {
        logger.quiet(
            java.nio.file.Files.readString(
                greetingFile.get().asFile.toPath(),
                java.nio.charset.StandardCharsets.UTF_8
            ).stripTrailing()
        )
    }
}

def generated = tasks.named('generateGreeting', GenerateGreeting)

tasks.register('printGreeting', PrintGreetingTask) {
    greetingFile.set(generated.flatMap { it.outputFile })
}
~~~

**This is an extension snippet** that can be added to the demo `build.gradle` where `GenerateGreeting` is already defined. It wires the producer's output file provider as the consumer's input. Because the producer's output provider is wired properly, Gradle infers the task dependency and checks dataflow without manually calling `dependsOn('generateGreeting')` once this model is in place.

Key point: `PrintGreetingTask` reads only its declared `@InputFile`; it never calls `project.tasks` inside `@TaskAction`. It is **not** marked cacheable because it creates no output artifact, only printing to stdout.

With this extension applied, you can run:

~~~bash
./gradlew -q printGreeting
~~~

With input `Linh` and the default suffix, the task prints:

~~~text
Xin chào, Linh!
~~~

The producer task may be `UP-TO-DATE`, `FROM-CACHE`, or executed; the consumer still receives the right file via provider wiring.

## 12. When file operations or external commands are required

### 12.1. Avoid `project.copy` inside a task action

Anti-pattern:

~~~groovy
@TaskAction
void copyFiles() {
    project.copy {
        from 'src/assets'
        into 'build/export'
    }
}
~~~

Even though copying works when invoked in configuration/build scripts, accessing `Project` inside a task action is incompatible with Configuration Cache and omits task input/output declarations.

An alternative is a standard `Copy`/`Sync` task type configured directly:

~~~groovy
tasks.register('copyAssets', Copy) {
    from(layout.projectDirectory.dir('src/assets'))
    into(layout.buildDirectory.dir('export'))
}
~~~

This is a **separate sample**: it runs only when the source directory exists or missing sources are handled by `Copy` task semantics. The `Copy` task has its own file-operation semantics and is not automatically a cacheable transform; simple copying usually does not need remote Build Cache.

If a custom task truly needs to copy/sync during execution, inject `FileSystemOperations` instead of using `Project.copy`:

~~~groovy
import javax.inject.Inject
import org.gradle.api.file.FileSystemOperations

abstract class MyFileTask extends DefaultTask {
    @Inject
    abstract FileSystemOperations getFileSystemOperations()

    @TaskAction
    void act() {
        // Use fileSystemOperations.copy { ... }
        // with paths from declared @InputFiles/@OutputDirectory.
    }
}
~~~

This is a **code skeleton**: to run, it needs complete typed input/output properties and matching copy logic. Service injection does not replace the tracking contract.

### 12.2. Avoid `project.exec` inside a task action

Anti-pattern:

~~~groovy
@TaskAction
void runExternalTool() {
    project.exec {
        commandLine 'some-tool', '--flag'
    }
}
~~~

Better approach for a custom task:

~~~groovy
import javax.inject.Inject
import org.gradle.process.ExecOperations

abstract class MyExecTask extends DefaultTask {
    @Inject
    abstract ExecOperations getExecOperations()

    @TaskAction
    void act() {
        // execOperations.exec { commandLine(...) }
        // Use @Input for executable/version/args/env and
        // @InputFiles/@OutputFile for involved files.
    }
}
~~~

**Do not treat this skeleton as a complete custom task** without providing inputs/outputs. `ExecOperations` invokes external processes through the proper service API inside a task action, yet arbitrary processes can still be non-deterministic or have side effects. When the sole goal is running an executable in the Gradle lifecycle, use the built-in `Exec`/`JavaExec` task when appropriate.

### 12.3. Processes run in configuration vs. execution

With Configuration Cache, Gradle advises **against directly calling** `ProcessBuilder`, `Runtime.exec`, Groovy `execute()`, or `ExecOperations.exec` at configuration time to compute configuration state. Those APIs may not provide proper input tracking.

When you need stdout from a fast command like `git rev-parse` to decide configuration, consider `providers.exec(...)` or a `ValueSource`. If a value is read at configuration time, Gradle treats it as a configuration input and must re-evaluate it on subsequent builds to verify cache validity. Never run a slow process to read a version if a file property or CI-provided property can be used instead.

**Distinction:** `ExecOperations.exec` inside a **task action** with declared inputs/outputs is the pattern for doing task work; `providers.exec`/`ValueSource` solves **configuration-time computed values**. They do not serve the same purpose.

## 13. Configuration Cache: stores the task graph, not Project objects

Configuration Cache persists the configuration result so Gradle can skip re-running configuration on compatible invocations. To serialize/restore the graph cleanly:

- Task actions must not access unsupported Gradle model objects at execution time such as `Project` or `Settings`.
- Task fields should not hold live JVM resources like `Thread`, `Socket`, `ClassLoader`, `OutputStream`, locks, or mutable process state.
- External configuration sources must be tracked as **configuration inputs**.
- Build logic should avoid listeners/callbacks or patterns unsupported by Configuration Cache.
- Task actions must depend solely on typed task properties, providers, and appropriate injected services.

### 13.1. "Configuration Cache enabled" does not guarantee a hit

Running:

~~~bash
./gradlew generateGreeting --configuration-cache --info
~~~

can store a cache entry on the first run, yet subsequent runs hit only if build logic, configuration inputs, task selection, and environment match. Changes that can invalidate it include:

- `settings.gradle`/`build.gradle` or included build plugin code.
- Gradle init scripts, `gradle.properties`, or relevant version catalogs/dependency verification configs.
- Files/environment/system properties read during configuration.
- Gradle distribution/Daemon JVM or certain environment factors.
- Task selection or CLI options altering the configuration to be stored.

If the second run misses, it is not automatically a bug in `GenerateGreeting`: check the configuration cache report to see why.

### 13.2. Configuration Cache itself detects some file/env reads

Do not claim "Gradle never knows if you read `System.getenv` or `new File(...).text` during configuration." Modern Gradle instruments many of these reads and lists them as configuration inputs. However:

1. Tracking has limits and depends on how the read occurs; arbitrary commands/processes can escape tracking.
2. Eager configuration reads can invalidate the entire configuration when only a single task needed the change.
3. Task outputs still require separate **declared task inputs/outputs**.
4. Watch security: cached state can contain sensitive data read during configuration.

For simple text files, `providers.fileContents(...).asText` is a lazy option. For env vars, use `providers.environmentVariable(...)`; for system properties, `providers.systemProperty(...)`. For complex reads/processes, `ValueSource` can be the right choice.

### 13.3. Do not rely on accidental serialization of Groovy closures

A `doLast` closure capturing `Project`, another `Task`, an arbitrary classloader, or a static singleton can fail when Gradle stores the task graph. Even if a build script happens to pass today, a newer Gradle version or parallel execution can expose the bug.

Better practice is **dedicated plugin task classes** with Gradle-managed properties. In the demo, `GenerateGreeting` lives in `build.gradle` so beginners can copy and run it easily; when caching policies matter across multiple modules, move task types into a **`build-logic` plugin project** and test them separately instead of mixing long code into the main script.

## 14. Cacheable is not always right: identifying purity and side effects

Consider `@CacheableTask` when:

1. There is **at least one useful declared output artifact**.
2. Given the same inputs, task implementation, and toolchain dependencies, outputs are **repeatable**.
3. No side effects must occur on every invocation.
4. Machine-varying factors (paths, locale, env, OS/tool versions) are normalized or declared as inputs.
5. The task writes nothing outside declared outputs.
6. Restoring outputs from Build Cache completely replaces running the task action.

### 14.1. Tasks that usually should not be cached like pure transforms

- Publishing/releasing/uploading artifacts to a remote repository.
- Deploying applications to servers, restarting services, or sending emails.
- Database migration tasks.
- Tasks with side effects mutating external systems that cannot be restored from output files alone.
- Tasks measuring live metrics/time or generating random UUIDs as session identifiers.
- Tasks that only print logs or perform cleanup.
- Tasks using tokens/credentials or network state without complete input snapshots.

Do not wrap them in `@CacheableTask` just to make CI "faster." If a Build Cache hit skips the action, essential side effects **will not happen**. A clearly documented non-cacheable task is the better design.

### 14.2. Up-to-date checking may also need intentional disabling

An upload task may have no Gradle-managed outputs; never assume a local `uploaded.txt` marker file proves remote state is valid forever. Some tasks must always run when selected or explicitly check remote state via an API.

However, `outputs.upToDateWhen { false }` / `@UntrackedTask` should never become a "fix" for tasks that simply forgot to declare inputs. They disable optimizations and hide correctness bugs. Use them only for genuine side effects or data that cannot be reliably modeled, and document why.

## 15. Optimizing caching without sacrificing correctness

### 15.1. Relocatable builds

A task can be cacheable yet not **relocatable** if its output contains:

~~~text
/home/worker-01/repo
~~~

on machine A, while machine B needs:

~~~text
D:\ci\repo
~~~

In `GenerateGreeting`, output depends only on file contents and suffix, **containing no absolute paths**. `@PathSensitive(RELATIVE)` gives the input file workspace-relative semantics. If an absolute path must be printed into output, that path becomes semantic data and must be declared, or accept that the task is not remote-cache friendly.

### 15.2. Cross-platform newlines/encoding

If a task uses `System.lineSeparator()`, identical inputs can produce CRLF on Windows and LF on Linux. When sharing a Build Cache across OSes, differing artifact bytes can cause bugs or cache misses.

In the demo:

~~~groovy
String result = 'Xin chào, ' + name + suffix.get() + '\n'
Files.writeString(destination, result, StandardCharsets.UTF_8)
~~~

explicitly selects LF/UTF-8, keeping bytes stable for this content. Never rely on `File.text` with system-default encoding when artifacts must be reproducible across CI/developer environments.

### 15.3. Toolchains and external libraries

If a task invokes a compiler/analyzer whose version differs between dev and CI, identical source files may not yield identical outputs. Gradle-managed tools can have dedicated tracking/toolchain integration. For custom tasks, model the appropriate version/executable flags as inputs. If a dependency is merely stored in a static "current tool version" map, Build Cache will not detect changes.

### 15.4. Output directories and local state

Declaring `build/generated` as a shared output across multiple tasks invites overlap. If a tool maintains non-portable local temporary cache state, declare it with `@LocalState` instead of treating it as a published output. Gradle cleans local state when restoring cached outputs. Never read such temporary files as hidden inputs if they alter generated artifacts.

## 16. Testing: prove tasks stay accurate on reuse, not just on the first pass

### 16.1. CLI verification suite

| Goal | How to test | Expected result |
| --- | --- | --- |
| First run correct | `generateGreeting` | UTF-8 output with correct name/suffix |
| Unchanged inputs | Re-run same command | Usually `UP-TO-DATE` |
| Restore build output | `clean generateGreeting --build-cache` | Can be `FROM-CACHE` if valid entry exists |
| Input file changed | Edit `src/message/name.txt` | Output reflects new name |
| Env var changed | Set `GREETING_SUFFIX=!!!` | Output reflects new suffix |
| No Project at execution | `--configuration-cache` | No corresponding configuration-cache problems |
| Configuration Cache reuse | Run same goal twice | Can reuse if build compatibility holds |
| Portable output | Run in copied/moved workspace | Identical content for identical inputs |
| Output ownership | Delete generated file, re-run | Gradle recreates or restores exact file |
| Cache disabling | `--no-build-cache` | Output remains accurate when action executes |
| Test suite | `./gradlew test` | JUnit tests pass, independent of generated file if unused by tests |

### 16.2. Detailed observation

~~~bash
./gradlew generateGreeting \
    --configuration-cache --build-cache --info --stacktrace
~~~

Inspect:

- Configuration Cache store/reuse messages.
- Task execution history and reasons a task was not up-to-date.
- `UP-TO-DATE` or `FROM-CACHE` if present.
- Task validation warnings/errors.
- HTML report when Configuration Cache problems occur.
- Whether the actual output file contains the right content.

`--info` helps find causes, yet **do not parse log text as a stable API**: Gradle versions may change wording. For automated regression tests, Gradle TestKit `TaskOutcome` is the proper API for checking task states.

### 16.3. TestKit for testing caching behavior

A Gradle plugin or custom task shared across modules should have **functional tests**. A TestKit strategy:

1. Create a fixture build in `@TempDir`.
2. Apply the plugin providing the task type under test.
3. Create input files and run the task with `GradleRunner`.
4. Assert output file bytes and task outcome after the first run.
5. Re-run with unchanged inputs, asserting `TaskOutcome.UP_TO_DATE` where applicable.
6. Delete outputs, re-run with `--build-cache`, assert correctness and check `FROM-CACHE` if cache is enabled and entry was stored in the fixture.
7. Change input file/env and re-run, asserting outputs update properly.
8. Move the fixture to another root path to verify relocatable caching.
9. Test `--configuration-cache` twice with zero compatibility problems.

**Java 17 TestKit** snippet illustrating core assertions (placed inside a plugin test project with `gradleTestKit()` and JUnit Jupiter; requires fixture files setting up plugin/task and inputs):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;

import java.io.File;

class ExampleTestKitAssertion {
    static TaskOutcome runTask(File fixtureDir) {
        BuildResult result = GradleRunner.create()
            .withProjectDir(fixtureDir)
            .withArguments(
                "generateGreeting",
                "--build-cache",
                "--stacktrace"
            )
            .build();

        return result.task(":generateGreeting").getOutcome();
    }

    static void assertSecondRunUpToDate(File fixtureDir) {
        runTask(fixtureDir);
        assertEquals(
            TaskOutcome.UP_TO_DATE,
            runTask(fixtureDir)
        );
    }
}
~~~

**The snippet above is an illustrative helper, not a standalone JUnit test class**: you must create valid fixture files, supply the task/plugin implementation, provide JDK 17, and invoke supported commands. `TaskOutcome.FROM_CACHE` can be used in tests after deleting outputs with a valid cache entry, though do not assert it without explicitly setting up cache store/restore.

### 16.4. Do not assert task outcome alone

A buggy task can report `UP-TO-DATE` even when the output file holds stale content because inputs were missing. Therefore, TestKit tests must also assert **file contents** after changing inputs. For instance, set suffix `!!!`, read `build/generated/greeting.txt`, and verify `Xin chào, Linh!!!` rather than trusting `SUCCESS` alone.

### 16.5. Avoiding flaky tests with environment/daemon

When TestKit tests environment variables, use fixture/process environment configuration supported by your `GradleRunner` version instead of mutating process-wide `System.getenv` or relying on uncontrolled host environments. When using a shared Build Cache in CI, isolate test cache namespaces/fixtures so tests do not accidentally pull an artifact with the same key from another run and break execution-count assertions.

## 17. Common errors and fixes

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| Configuration Cache reports `invocation of Task.project at execution time` | Task action reads `Project` | Pass values into typed `@Input` at configuration time |
| `Project` captured in `doLast` | Closure holds Gradle model reference | Use custom task type with managed properties |
| `project.file`/`project.copy` in `@TaskAction` | Calling `Project` API at execution | `RegularFileProperty`/`FileSystemOperations` |
| `project.exec` in action | Invalid `Project` API at execution | `ExecOperations` or built-in `Exec` |
| Task `UP-TO-DATE` despite env change | Env not declared as task input | `providers.environmentVariable` -> `@Input` |
| Task skips re-running when template file changes | Missing `@InputFile`/`@InputFiles` | Declare files and path normalization |
| Build Cache restores "someone else's" output | Cache key missing inputs/non-deterministic implementation | Fix contract; disable caching until safe |
| Static counter differs across invocations | Unstable JVM/classloader/Daemon lifecycle | Never use static state as output input |
| Parallel tasks race on global map | Unsynchronized/unmodeled shared state | `BuildService` for resources; file producer/consumer providers for data |
| Output differs between Windows and Linux | Encoding/line endings/locale/timezone | Pin or declare environmental inputs |
| Remote cache misses frequently | Absolute path in input fingerprint | `@PathSensitive(RELATIVE)` when semantically valid |
| Task produces outputs yet Gradle never restores | Missing `@CacheableTask`, cache disabled, or cache miss | Check annotations, `--build-cache --info` |
| Task not cacheable despite annotation | Input validation failure/overlapping outputs or cache disabled | Fix task properties/outputs and warnings |
| `@Input` on file path string yet contents untracked | Declared only scalar path | Use `@InputFile`/`@InputDirectory` |
| `@Internal` hides critical data | Output-determining property excluded from key | Change back to `@Input` or proper file annotation |
| Configuration Cache misses frequently | Changing eager config input or build logic | Use lazy providers; inspect configuration inputs report |
| Build logic runs external command at config time | Untracked process APIs | `providers.exec` or `ValueSource` where appropriate |
| Task action writes files outside declared outputs | Undeclared output/side effects | Declare proper `@OutputFile`/`@OutputDirectory` or mark non-cacheable |
| Publish task skipped due to cache | Side-effect task wrongly marked cacheable | Do not use Build Cache for deploy/upload semantics |
| Task needs JDK 17 yet Gradle uses another JVM | Toolchain/Daemon/CLI Java mismatch | Check Gradle `--version`, Java toolchains, and task runtime |
| TestKit reports plugin/task not found | Fixture missing plugin source/ID | Configure plugin-under-test classpath and files properly |
| Configuration Cache fails only when flag enabled | Pre-existing violation previously unchecked | Inspect problems report and fix build logic |
| Files deleted yet local marker remains | "Manual success flag" is not a real output | Declare real outputs; never replace Gradle tracking with sentinels |

### 17.1. A debugging flow you can apply immediately

~~~text
Task produces unexpected output?
             |
             v
Does the task action access Project/Settings/other Tasks?
             |
      +------+------+
      |             |
     Yes            No
      |             |
      v             v
Switch to        Compare real data sources:
typed inputs     files/env/system props/time/CLI/tool/network
      |             |
      +------+------+
             |
             v
Are all output-determining sources @Input/@InputFile/...?
             |
             v
Do all created files have @OutputFile/@OutputDirectory?
             |
             v
Is the task deterministic, relocatable, side-effect-free?
             |
             v
Run --configuration-cache --build-cache --info
             |
             v
Change each input and assert output contents, then TestKit
~~~

### 17.2. Things NOT to do to "fix" caching

- Do not disable Configuration Cache globally just because one `doLast` reads `project.version` — fix the task action.
- Do not repeatedly delete `~/.gradle`: it slows down builds and does not fix missing input declarations.
- Do not attach `@CacheableTask` to upload/deploy tasks just to see `FROM-CACHE`.
- Do not slap `@Internal` onto every property just to pass task validation.
- Do not add `outputs.upToDateWhen { false }` to every task and declare the problem solved.
- Do not use `afterEvaluate` to fix an **execution-time** violation.
- Do not mutate another task's build outputs; use task/provider wiring.
- Do not treat a `BUILD SUCCESSFUL` log as proof that outputs were produced from the right inputs.

## 18. Practice exercises with answers

### Exercise 1 — When is the Project API allowed?

**Question:** Can you write `tasks.register('x') { outputFile.set(layout.buildDirectory.file('x.txt')) }`?

**Answer:** Yes. During configuration, using `ProjectLayout` to wire task outputs is proper. Avoid calling `project.layout` inside `@TaskAction` to locate outputs.

### Exercise 2 — Why can `project.version` in `doLast` fail?

It accesses the Gradle `Project` model at execution time, which violates Configuration Cache. Moreover, if the output depends on the version without declaring `@Input`, the cache key is wrong. Turn version into an `@Input Property<String>` wired during configuration.

### Exercise 3 — Is a static counter reliable after a cache hit?

No. Mutable static state is neither a Gradle task output nor a persisted contract. A task may skip running on `UP-TO-DATE`/`FROM-CACHE`, and the Daemon/classloader can also change.

### Exercise 4 — Environment changes yet task is `UP-TO-DATE`?

That signals a missed input if the env var actually affects the output. Use `providers.environmentVariable('GREETING_SUFFIX')` and `@Input Property<String>`.

### Exercise 5 — Why is `PathSensitivity.RELATIVE` needed?

If input identity depends only on relative location/content, differing absolute paths on dev/CI machines should not yield different cache keys. `RELATIVE` enables cache reuse across workspaces when task outputs are genuinely relocatable.

### Exercise 6 — Can `@Internal` be used to "disable tracking" on a file a task needs?

Not if the file affects the output. `@Internal` removes the property from the task input/output model, breaking caching/up-to-date checks.

### Exercise 7 — Does a Configuration Cache hit guarantee tasks will not run?

No. It only reuses configuration. Tasks still execute or restore outputs based on input/output snapshots, task history, and Build Cache.

### Exercise 8 — How does a Build Cache hit differ from `UP-TO-DATE`?

`UP-TO-DATE` reuses local outputs/history in the workspace; `FROM-CACHE` restores cached outputs by key. Both avoid running the action, yet mean different things.

### Exercise 9 — Task uses `Instant.now()` to write an artifact?

If the timestamp must change on every invocation, output is not deterministic from static inputs; do not cache it. If the timestamp is a fixed build version, declare it as `@Input` and review reproducibility policies.

### Exercise 10 — When should Gradle `BuildService` be used?

When multiple tasks must share a resource/session/permit, especially with concurrency limits. Any returned state that changes outputs must still be declared as a tracked input; never use a service to hide dependencies.

### Exercise 11 — Does using `ExecOperations` automatically declare inputs?

No. It is a service for running external processes; it does not infer which executable version, args, env, or files determine outputs. Declare them explicitly or avoid caching if they cannot be modeled completely.

### Exercise 12 — Why must output files be declared?

Gradle must know which files belong to a task for up-to-date checks, cleaning/restoring outputs, and detecting ownership/overlap. Writing `build/generated/x.txt` without `@OutputFile` leaves tracking incomplete.

### Exercise 13 — What must TestKit assert?

Not just task outcomes. Verify output file contents when sources/env change, `UP_TO_DATE` when inputs are unchanged, cache restoration if configured, and run with `--configuration-cache` to catch unsupported Gradle model references.

### Exercise 14 — Should secrets go into cacheable `@Input`s?

Be careful. Lazy providers avoid serializing raw values during configuration, yet tasks can still expose sensitive data in input fingerprints/logs/outputs. Upload/deploy tasks using secrets are generally not pure cacheable transforms; protect tokens and use proper credential mechanisms.

### Exercise 15 — Is a custom task reading a config file at configuration time strictly forbidden?

No. Gradle can track configuration-time file reads, though doing so can invalidate the entire Configuration Cache. For data needed only by one task, wire a lazy input provider or `@InputFile` so changes affect only that task.

### Exercise 16 — Running `clean` and not seeing `FROM-CACHE` is an error?

Not necessarily. Caching may be disabled, no entry exists yet, task implementation/input keys changed, the entry was evicted, or the task is not cacheable. Check `--info` and verify output files are accurate.

### Exercise 17 — Why use fixed UTF-8 and LF?

So identical inputs yield identical output bytes across Windows and Linux, enabling reproducibility and cache sharing. If outputs must vary by locale/OS, declare the influencing variable as an input.

### Exercise 18 — Should a task that only prints `logger.quiet` have `@CacheableTask`?

There is no useful artifact output to restore; caching an action that only prints stdout would drop the log on a cache hit. Keep such tasks appropriately non-cacheable and do not fabricate fake outputs.

### Exercise 19 — Can a consumer use `Project.tasks.getByName` inside an action to find its producer?

Do not do this. Wire the producer's output provider into the consumer's input **at configuration time**, avoiding `Project` lookup at execution and informing Gradle of task dependencies/dataflow.

### Exercise 20 — Configuration Cache reports `Project` access; should you use `afterEvaluate`?

No. `afterEvaluate` is a configuration lifecycle hook and does not fix an **execution-time** `Project` read inside a task action. Move the data into typed task properties/services.

## 19. QA checklist for a Gradle task before enabling Build Cache

1. Does the task clearly specify its **inputs, outputs, and side effects**?
2. Do all task actions read only task properties/injected services without accessing `Project`?
3. Are there zero `doLast`/`doFirst` closures capturing `Project`/`Settings`/unsupported Gradle models?
4. Are scalar configs/versions/modes declared with `@Input`?
5. Are input files/directories declared with `@InputFile`/`@InputFiles`/`@InputDirectory`?
6. Are classpaths normalized with `@Classpath`/`@CompileClasspath` where appropriate?
7. Are file/directory outputs declared with `@OutputFile`/`@OutputDirectory`?
8. Is task input path sensitivity chosen properly for relocatability?
9. Are output-affecting env/system properties wired via Providers/`@Input`?
10. Are time/randomness/locale/host/network state never read as hidden inputs?
11. Is mutable static state avoided for passing data between tasks?
12. If a shared resource is needed, is a `BuildService` used with an appropriate concurrency limit?
13. Does the custom task avoid writing files outside declared outputs, using `@LocalState` for local state when needed?
14. Are there zero overlapping output directories/files across tasks?
15. If external tools are invoked, are executable/version/flags/files/env modeled?
16. Do identical inputs in two clean workspaces produce byte-identical outputs?
17. Is the task genuinely worth caching (not deploy/publish/email/cleanup)?
18. Have you run `--configuration-cache` and inspected any reports?
19. Have you run `--build-cache --info` and verified `UP-TO-DATE`/`FROM-CACHE` where applicable?
20. Have you changed each input and asserted **output contents**, not just success status?
21. If a shared CI cache is used, have you verified no secrets/unsafe artifacts leak?
22. Are there functional TestKit tests to prevent regressions when build logic changes?

## 20. Official Gradle documentation sources

- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): avoiding `Project` access during task execution, turning `Project` values into typed inputs.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): restricted Gradle model types, live JVM state, and external process operations; tracking environment/file/system properties; Providers/`ValueSource`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration inputs, cache invalidation, serialization, and reports.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cache keys, `@CacheableTask`, output reuse, and cacheability conditions.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): repeatable outputs, relocatable inputs, cache misses/hits.
- [Gradle — Common Build Cache Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): undeclared inputs, environment, line endings, timezone, overlapping outputs, and non-repeatable results.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task classes, annotations, Inputs/Outputs APIs.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): up-to-date checking, declared input/output semantics.
- [Gradle — Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html): sharing resources across tasks, lifecycle, and `@ServiceReference`.
- [Gradle — Services and Service Injection](https://docs.gradle.org/current/userguide/service_injection.html): `ExecOperations`, `FileSystemOperations`, `ProviderFactory`, and supported services.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Property<T>`, `Provider<T>`, typed task properties, and provider wiring.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, and configuration avoidance.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests, `GradleRunner`/`TaskOutcome`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): JDK selection for Java 17 tasks.
