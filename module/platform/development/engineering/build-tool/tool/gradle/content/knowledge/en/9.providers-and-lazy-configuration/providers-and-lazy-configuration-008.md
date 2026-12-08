# Avoiding Early Provider Reads and Identifying Side Effects During Gradle Configuration

## 1. The Problem to Solve

Gradle uses the **Provider API** and **lazy configuration** to defer locating values, creating tasks, and performing work until genuinely needed. This is especially valuable in multi-module builds, builds with many plugins and optional tasks, or CI pipelines running focused commands such as `help`, `tasks`, or `:app:test`.

However, code can create a `Provider` and immediately call `get()`, read files, run OS commands, or write files while Gradle is still evaluating `build.gradle`. When that happens, both cost and side effects occur during the **configuration phase**, even though the related task may never be requested. The Configuration Cache may also have to reconfigure more often than necessary when values are read too early.

This lesson focuses on four skills:

1. Distinguishing **a reference to a value** from **demanding the value immediately**.
2. Spotting where `Provider.get()`, `TaskProvider.get()`, or eager APIs trigger work before the intended time.
3. Classifying **configuration-phase side effects**: console logging, file writes/deletes, network access, spawning external processes, resolving dependencies, and mutating global state.
4. Migrating build logic to **Providers/Properties wired directly into task inputs/outputs**, using appropriate task registration and task actions, and verifying via Configuration Cache and execution results.

Examples use **Gradle Groovy DSL**, `settings.gradle` and `build.gradle`, and the Gradle Wrapper (`./gradlew` on Linux/macOS or `.\gradlew.bat` in Windows PowerShell). No Java source code is needed for the demo exercises, though the machine still needs a Java/JDK compatible with the project's Gradle version; Java 17+ is a good choice when supported by the Gradle version in use.

## 2. Gradle's Three Phases and What “Early Read” Means

A typical build progresses through:

~~~text
INITIALIZATION
    Determine settings, participating projects, and build structure
            |
            v
CONFIGURATION
    Evaluate build.gradle, apply plugins, register/configure tasks,
    build the Provider/Property graph and required task graph
            |
            v
EXECUTION
    Execute selected tasks: read/write inputs-outputs,
    compile, run tests, produce artifacts, ...
~~~

When **Configuration Cache** is enabled and has a valid cache hit, Gradle can **skip reconfiguring projects**, restore the recorded task graph, and proceed to execution. Consequently, file writes or external API calls placed in configuration will execute at different frequencies on cache misses versus cache hits.

“Reading a Provider early” means **requesting its value during configuration when that concrete value is not yet needed to construct the model**. Example:

~~~groovy
// build.gradle — antipattern illustration
def targetEnv = providers.gradleProperty('targetEnv').orElse('dev')
def targetEnvNow = targetEnv.get()   // Forces immediate read when script is evaluated.

println('Configuring for: ' + targetEnvNow)
~~~

`providers.gradleProperty(...)` creates a description of a value source. `orElse('dev')` creates a Provider with a fallback. Yet `get()` forces Gradle to resolve the value at **configuration time**. If the value is only used by a task running later, forcing this read is unnecessary. `println` executes every time the script is evaluated, even for commands that do not use `targetEnv`.

**There is no absolute ban on calling `get()` during configuration.** Some APIs strictly require a concrete value to build configuration, or a value genuinely determines plugins, repositories, or the task graph; in those cases, reading early is intentional and must be treated as a **configuration input**. The problem is reading an unneeded value or causing side effects outside tasks.

## 3. Distinguishing `Provider<T>`, `Property<T>`, and `TaskProvider<T>`

| API | Represents | Recommended Practice |
| --- | --- | --- |
| `Provider<T>` | A value that can be computed/looked up later | Pass Provider to consumer; use `map`, `flatMap`, `orElse` to build chains |
| `Property<T>` | A configurable property that is also a Provider | Call `set(provider)` or `convention(provider)` to wire inputs without unwrapping values |
| `RegularFileProperty`/`DirectoryProperty` | A file/directory that can be supplied lazily | Attach `@InputFile`, `@OutputFile`, `@OutputDirectory`, etc. |
| `ListProperty<T>`/`MapProperty<K,V>` | Typed lazy configurable collections | Wire Providers into lists/maps instead of eager manual assembly |
| `TaskProvider<T>` | Reference to a task that may not be created/configured yet | Use `tasks.register`, `tasks.named`, and pass `TaskProvider` into `dependsOn` |
| `ProviderFactory` via `providers` | Creates Providers for Gradle properties, env, system properties, file contents... | Prefer explicitly tracked sources like `gradleProperty` and `environmentVariable` |

**Calling `Provider.get()`** demands the value. Depending on the Provider and timing, it may run suppliers/transformers, read files or environment variables, or pull values into the model. Gradle **does not promise a transformer runs strictly once**: it may be re-evaluated when needed.

**Calling `TaskProvider.get()`** carries a special consequence: it causes a task to be **realized**, meaning created and configured prematurely. Creating a `TaskProvider` with `tasks.register` does not mean the task object has been instantiated yet.

### 3.1. Value-Reading Calls to Audit

~~~groovy
def p = providers.gradleProperty('releaseTag')

// Each call below asks for p's value/status:
p.get()                    // Throws if absent.
p.getOrElse('snapshot')    // Demands value immediately; uses fallback if absent.
p.orNull                   // Reads value or returns null if absent.
p.isPresent()              // Checks presence; may have to query the source.

// Meanwhile, these create new Providers for later use:
def defaulted = p.orElse('snapshot')
def normalized = defaulted.map { tag -> tag.trim() }
~~~

In Groovy, `p.orNull` corresponds to `getOrNull()`; `p.isPresent()` is also a query that can force the provider to determine its state. Do not treat `isPresent` as an always-free check. `orElse('snapshot')` **differs** from `getOrElse('snapshot')`: the first returns a still-deferred Provider, while the second retrieves a value immediately at the call site.

`map` and `flatMap` **declare transformations**; chaining them does not mean the lambdas have executed yet. Nevertheless, when a consumer pulls the value, lambdas may run during configuration, while resolving task inputs, or at execution depending on the provider type and Gradle's mechanics. Therefore, lambdas must be **pure, fast, and predictable**, never relying on side effects or call counts.

### 3.2. A Provider “Having a Value” Does Not Mean It Is “Already Evaluated”

A `Provider<String>` may be created from `-P`/`gradle.properties`, or a `Property<String>` set to another Provider. That only means the model knows **how to find the value**. To verify proper timing, check where `get()` is called, whether consumer APIs demand concrete values, and which tasks Gradle actually requires.

Do not equate “lazy” with “runs strictly inside `@TaskAction`.” Gradle may read task inputs before the action to compute fingerprints/up-to-date status, or evaluate providers while storing the Configuration Cache. The primary purpose of lazy wiring is **avoiding premature reads forced by build scripts** and letting Gradle understand data dependencies.

## 4. Antipattern: Creating a Provider Only to Unwrap It Immediately

Suppose a script needs an environment name for a task to print:

~~~groovy
// build.gradle — avoid when only task reportEnv needs the value
def envProvider = providers.gradleProperty('environment').orElse('local')
def envName = envProvider.get()

tasks.register('reportEnv') {
    doLast {
        println('environment=' + envName)
    }
}
~~~

Problems:

- `envName` is evaluated even when running `./gradlew help` or an unrelated task.
- If the source were a file or external command, that cost would happen on every configuration.
- `envName` is a `String` captured early; selecting sources per execution/task input becomes obscure.
- If the task closure accidentally captures references to `Project`/`Script` or non-serializable objects, Configuration Cache can fail. Simply switching a variable to a Provider is insufficient if the task action still touches forbidden Gradle model objects.

A safer, more maintainable pattern is **declaring a task type with its own `Property`**, then wiring the Provider into that Property.

## 5. Complete Example: Wiring a Gradle Property into a Task Input

This is a standalone example, **runnable in a Gradle project with a Wrapper**. `build.gradle` defines a custom Groovy task and requires no external plugins.

### 5.1. Project Structure

~~~text
provider-lazy-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

The four Wrapper files come with the Gradle project; when reusing the example, run from the project root. No Java source files are needed under `src/`.

### 5.2. `settings.gradle`

~~~groovy
rootProject.name = 'provider-lazy-demo'
~~~

### 5.3. `build.gradle`

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class PrintGreeting extends DefaultTask {
    @Input
    abstract Property<String> getGreeting()

    @TaskAction
    void printGreeting() {
        println('greeting=' + greeting.get())
    }
}

// This is the Provider graph; no need to call get() in the build script.
def greetingProvider = providers.gradleProperty('greeting')
    .orElse('Xin chào')

tasks.register('showGreeting', PrintGreeting) {
    // Property.set(Provider) wires the source to the task input.
    greeting.set(greetingProvider)
}
~~~

Key points:

1. `@Input Property<String>` clearly states the input data influencing task behavior; it is typed and managed by Gradle.
2. `greeting.set(greetingProvider)` preserves the **Provider link**. Do not write `greeting.set(greetingProvider.get())` unless forced to compute immediately for a compelling reason.
3. `get()` inside `@TaskAction` reads only **the task's own property** when the task executes. The task never touches `project` or `ext` at execution time.
4. Gradle may query the input while preparing task execution or checking state before the action, yet the script does not force it during configuration.
5. `tasks.register` keeps the task unrealized until actually needed, instead of eagerly creating it via `tasks.create`.

### 5.4. Running and Results

Linux/macOS:

~~~bash
./gradlew -q showGreeting
./gradlew -q showGreeting -Pgreeting=Hello-Team
~~~

In a build without another configuration overriding `greeting`, stdout printed by `PrintGreeting` is respectively:

~~~text
greeting=Xin chào
~~~

and:

~~~text
greeting=Hello-Team
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q showGreeting
.\gradlew.bat -q showGreeting -Pgreeting=Hello-Team
~~~

`-P` passes a **Gradle project property**; `providers.gradleProperty('greeting')` reads that source. Without `-P` or a matching `gradle.properties` entry, `orElse` supplies the default. On CI or with special plugins, separate logs may appear alongside task stdout; `-q` reduces Gradle logs but does not suppress every environment warning.

### 5.5. Testing Configuration Cache

~~~bash
./gradlew showGreeting --configuration-cache
./gradlew showGreeting --configuration-cache
./gradlew showGreeting --configuration-cache -Pgreeting=Hello-Team
~~~

- The first run typically creates/stores the task graph configuration, depending on existing cache entries.
- The second run with **the same tasks and same configuration inputs** can reuse the Configuration Cache; Gradle logs indicate cache reuse.
- When changing `-Pgreeting`, task data must reflect the new value. Depending on the input model and how Gradle handles keys/caching, the run may reconfigure or apply appropriate invalidation. **Do not claim every `-P` change always forces a cache miss or always achieves a cache hit.**
- Because `PrintGreeting` declares no output file, this task demonstrates Provider/Configuration Cache behavior, **not Build Cache output reuse**.

To verify properly, inspect `--configuration-cache` logs rather than judging solely from the `greeting=...` line. If Gradle reports state-serialization errors or execution-time violations, fix them per the report before treating the build as compatible.

## 6. Consequences of `TaskProvider.get()`: Realizing the Task

Value Providers and Task Providers both expose `get()`, yet the consequences differ significantly. Consider:

~~~groovy
// build.gradle — illustrative, runnable in a test project
def report = tasks.register('report') {
    println('CONFIGURE: report')
    doLast {
        println('EXECUTE: report')
    }
}

// Antipattern: forces creation/configuration of report during script configuration.
def reportTask = report.get()
~~~

Even when running only `./gradlew help`, calling `report.get()` forces Gradle to realize `report` and execute its configuration closure. `CONFIGURE: report` is printed during configuration, whereas `EXECUTE: report` **is not printed** because `report` does not execute. This example illustrates timing; keeping `println` in configuration is not recommended.

If another task needs to depend on it, **pass the `TaskProvider`**:

~~~groovy
def report = tasks.register('report') {
    doLast {
        println('EXECUTE: report')
    }
}

tasks.register('allReports') {
    dependsOn(report)  // No need for report.get().
    doLast {
        println('EXECUTE: allReports')
    }
}
~~~

Running `./gradlew -q allReports` executes both tasks in dependency order. Task stdout in order:

~~~text
EXECUTE: report
EXECUTE: allReports
~~~

Gradle supports passing `TaskProvider` directly to `dependsOn`. When `allReports` is not run, that dependency does not force `report` to be created/configured prematurely. Comparison:

| API | Purpose | Eager Risk |
| --- | --- | --- |
| `tasks.register('name', Type)` | Register task lazily | Low |
| `tasks.named('name')` | Obtain `TaskProvider` of a registered task | Low; throws if task does not exist |
| `tasks.named('name') { ... }` | Add lazy task configuration action | Low |
| `tasks.withType(Type).configureEach { ... }` | Configure matching tasks only when needed | Low |
| `tasks.create('name')` | Create task immediately | High |
| `tasks.getByName('name')` | Obtain Task instance and realize | High |
| `taskProvider.get()` | Force task realization | High |
| `tasks.all { ... }` / `tasks.withType(Type) { ... }` | Eager collection actions | High with many tasks |

**Note:** `tasks.register` alone does not guarantee the entire build stays lazy. Another plugin might call `getByName`, iterate the whole task collection, or invoke `get()` on a `TaskProvider`, unintentionally realizing tasks.

## 7. Side Effects During Configuration: Spotting Them by Sight

**Side effects** are actions causing observable effects outside the returned value: writing files, sending network requests, modifying databases, emitting operational logs, spawning processes, or mutating system state. These are dangerous inside configuration-time scripts/transformers if authors assume they only happen when a task is selected.

| Clues in Build Logic | What Can Happen During Configuration | Proper Placement |
| --- | --- | --- |
| `println(...)`, `logger.lifecycle(...)` outside tasks | Logs even on `help`; skipped on cache hits | Diagnostic logging or proper task actions |
| `new File(...).text = ...`, `Files.write(...)` | Writes output when no task needed it | `@OutputFile`/`@OutputDirectory` and `@TaskAction` |
| `delete(...)`, `mkdir(...)` at top level | Mutates filesystem prior to task execution | Dedicated clean/output-owning tasks |
| `"git".execute()`, `ProcessBuilder.start()` | Spawns processes even if task is unrequested | `Exec` task or dedicated process Provider API |
| Direct HTTP client/requests | Performs network calls at configure time; slow and non-reproducible | Task with inputs/outputs, timeouts, and retries |
| `System.currentTimeMillis()`, `Math.random()` | Value changes across configures; hard to cache cleanly | Explicit build inputs; use a task if wall-clock time is required |
| `configuration.files`, `resolvedConfiguration` | Triggers eager dependency resolution | Pass `FileCollection`/Provider into task inputs |
| `tasks.create` / `tasks.getByName` / iterating task collections | Realizes unnecessary tasks | `register`, `named`, `configureEach` |
| `System.getenv(...)`, `System.getProperty(...)`, `file(...).text` | Reads input during configuration | Consider built-in Providers; not automatically a cache failure |

**That last point is vital:** In modern Gradle, directly reading **environment variables, system properties, files, or filesystem state** during configuration is often **tracked by the Configuration Cache as a configuration input**. Thus, do not claim every `System.getenv` call is “untracked.” The core problem with early reads is **turning a task-specific change into a reason to reconfigure the entire build**, or causing side effects unrelated to the selected tasks. For complex/custom sources, verify actual tracking behavior.

### 7.1. Dangerous Example: Writing a File Before a Task Runs

~~~groovy
// build.gradle — counterexample; do not run on a real repository.
def reportFile = layout.buildDirectory.file('reports/status.txt').get().asFile
reportFile.parentFile.mkdirs()
reportFile.text = 'Gradle configured'

tasks.register('writeStatus') {
    doLast {
        println('Task writeStatus executed')
    }
}
~~~

Because `mkdirs()` and assigning `text` execute **immediately while evaluating `build.gradle`**, even `./gradlew help` can create `build/reports/status.txt`. The file appearing **does not prove** `writeStatus` ever ran.

With Configuration Cache, a cache hit can skip configuration so subsequent runs **will not recreate** the file in the same way. If outputs are cleared in between, relying on configuration side effects leaves unpredictable state. Artifact-producing operations must belong to tasks with declared outputs.

### 7.2. Dangerous Example: Putting Side Effects Inside `map`

~~~groovy
// build.gradle — counterexample
def configProvider = providers.gradleProperty('stage').orElse('dev')

def transformed = configProvider.map { value ->
    println('CALL REMOTE SERVICE for ' + value)
    // No actual network call is made in this example.
    return value.toUpperCase()
}
~~~

The `map` block normally **does not run immediately** when declared. However, if this Provider is queried during configuration, while determining task inputs, or elsewhere, `println` runs **whenever Gradle asks for the value**. Never depend on the closure running once, in a fixed order, or only when a particular task runs.

Better: keep `map` purely for **value transformation**:

~~~groovy
def transformed = providers.gradleProperty('stage')
    .orElse('dev')
    .map { value -> value.toUpperCase(java.util.Locale.ROOT) }
~~~

If calling an external service is required, build a **dedicated task** with clear inputs, outputs, and error handling; never hide network calls or file writes inside transformers.

## 8. Provider Sources: Gradle Properties, Environment, System Properties, and Files

Gradle offers suitable sources to model configuration data without unwrapping values prematurely:

~~~groovy
// build.gradle — illustrative source lines, creates no tasks
def region = providers.gradleProperty('region').orElse('local')
def buildNumber = providers.environmentVariable('BUILD_NUMBER')
    .orElse('developer')
def platform = providers.systemProperty('os.name')
def banner = providers.fileContents(
    layout.projectDirectory.file('config/banner.txt')
).asText
~~~

| Source | Provider Creation | Key Notes |
| --- | --- | --- |
| `-Pfoo=bar` / `gradle.properties` | `providers.gradleProperty('foo')` | Fits project properties |
| Environment variable | `providers.environmentVariable('FOO')` | Do not print secrets; avoid eager reads if only a task needs it |
| Java system property | `providers.systemProperty('foo')` | Not automatically identical to `-Pfoo` project properties |
| File contents | `providers.fileContents(regularFile).asText` | Value depends on file contents; suitable for task wiring |
| Custom value | `providers.provider { ... }` | Supplier must be pure/controlled; mind input tracking and Configuration Cache |
| External command | `providers.exec { ... }.standardOutput.asText` | Use dedicated API when process output is needed; avoid running in config unless mandatory |

### 8.1. Early File Reads Broaden the Invalidation Scope

~~~groovy
// build.gradle — antipattern when the file is only for a single task
def readmeTextProvider = providers.fileContents(
    layout.projectDirectory.file('config/banner.txt')
).asText

def bannerNow = readmeTextProvider.get()
~~~

When `get()` is called during configuration, `config/banner.txt`'s content becomes an input used **to configure the build**. Gradle may have to invalidate the Configuration Cache and re-evaluate the build whenever the file changes, even if only one task uses it.

If only `createBanner` needs the value, wire the Provider/file property to that task's input so Gradle scopes changes to that task. File access should reside inside the task action or in Gradle-supported input providers/task fingerprints.

### 8.2. Early Environment Reads Can Still Be Tracked

~~~groovy
// build.gradle — illustrates eager read only
def stageNow = System.getenv('DEPLOY_STAGE') ?: 'local'
~~~

This is not automatically a Configuration Cache error. Gradle has mechanisms recording environment variables read during configuration; when values change, the cache can invalidate to keep configuration accurate. Still, if `DEPLOY_STAGE` affects only a single task, reading it early makes the entire configuration depend on it. Instead, wire:

~~~groovy
def stageProvider = providers.environmentVariable('DEPLOY_STAGE')
    .orElse('local')
~~~

into the task's own input property. **Never read secrets and write them to loggers or public text output files**. Gradle protects Configuration Cache storage, yet access permissions for cache directories and sensitive inputs must still be managed properly.

### 8.3. Providers for External Processes Have Limits

If a build genuinely needs a command's output as a build value:

~~~groovy
// Illustrates declaring a process-backed provider
def gitRevision = providers.exec {
    commandLine 'git', 'rev-parse', '--short', 'HEAD'
}.standardOutput.asText.map { value -> value.trim() }
~~~

Do not call `gitRevision.get()` during configuration if a separate task is the consumer. Note: the `git` binary must exist in the environment, the command must run in a valid Git repository, and output/caching behavior depends on Gradle and inputs tracked by the process provider. A process-backed Provider may execute when Gradle validates whether the Configuration Cache is still valid if its value became a **configuration input**, so **do not use expensive or side-effecting commands** as configuration Provider sources.

For stateful operations (updating external APIs, deploying, publishing), a **Task** with dedicated inputs/outputs and execution control remains far better than hiding side effects in a Provider. `providers.exec` is meant for **reading tool output**, not replacing a deployment task.

## 9. Complete File-Processing Example: Moving Side Effects into Task Actions

In a test project, suppose you want to read `config/message.txt`, convert its content to uppercase, and create `build/generated/message.txt`. The right way is modeling **file inputs and outputs**. This is a separate example, independent of `PrintGreeting` in section 5.

### 9.1. Files to Create

~~~text
file-task-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── config/
    └── message.txt
~~~

Contents of `settings.gradle`:

~~~groovy
rootProject.name = 'file-task-demo'
~~~

Contents of `config/message.txt` (one line with trailing newline):

~~~text
hello gradle
~~~

### 9.2. Complete `build.gradle`

~~~groovy
import java.util.Locale
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class NormalizeMessage extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getSourceFile()

    @OutputFile
    abstract RegularFileProperty getTargetFile()

    @TaskAction
    void normalize() {
        File input = sourceFile.get().asFile
        File output = targetFile.get().asFile

        output.parentFile.mkdirs()
        String content = input.getText('UTF-8')
        output.setText(content.toUpperCase(Locale.ROOT), 'UTF-8')
    }
}

tasks.register('normalizeMessage', NormalizeMessage) {
    sourceFile.set(layout.projectDirectory.file('config/message.txt'))
    targetFile.set(layout.buildDirectory.file('generated/message.txt'))
}
~~~

Role of each part:

- `@InputFile` declares the file read by the task; `@PathSensitive(PathSensitivity.RELATIVE)` clarifies how Gradle normalizes input paths during fingerprinting.
- `@OutputFile` declares the file created by the task; Gradle has what it needs to mark the task `UP-TO-DATE` when inputs and output match.
- `sourceFile.set(layout.projectDirectory.file(...))` passes the **file location via a Provider-compatible API** without reading contents.
- `targetFile.set(layout.buildDirectory.file(...))` locates the output under the build directory without creating the file eagerly.
- `get()` inside `@TaskAction` retrieves the task's own input/output files **when the task performs real work**.
- `mkdirs()` and `setText(...)` are side effects **during execution**, attached to the registered task instead of sitting at top level in the build script.

### 9.3. Running and Verifying

~~~bash
./gradlew normalizeMessage
cat build/generated/message.txt
./gradlew normalizeMessage
~~~

File content after the first run (not full Gradle logs):

~~~text
HELLO GRADLE
~~~

On the second run, if inputs/outputs have not changed, Gradle typically logs the task as `UP-TO-DATE`. Editing `config/message.txt` causes the task to rerun. This is **up-to-date checking**; the task does not automatically pull results from a remote Build Cache unless designed/annotated and configured for output caching.

On Windows PowerShell, run `.\gradlew.bat normalizeMessage` and use `Get-Content build\generated\message.txt` to inspect contents. OS path separators may vary, while the uppercase output content remains the same.

For production tasks, also consider encoding, newline policy, I/O error handling, and output determinism. In the example, uppercasing uses `Locale.ROOT` to prevent surprises across machine locales.

## 10. Distinguishing Three Mechanisms Often Lumped Together

| Mechanism | Primary Effect | What It Does Not Do |
| --- | --- | --- |
| **Provider API / Property API** | Represents and wires value sources, enabling lazy configuration | Does not make side-effecting functions pure; does not guarantee suppliers run only during task actions |
| **Task configuration avoidance** | Avoids creating/configuring tasks unneeded for the build | Does not stop top-level code in `build.gradle` from running during configuration |
| **Configuration Cache** | Saves/restores configuration results, potentially skipping configuration on hits | Does not cache task outputs like Build Cache; does not make incompatible logic safe |

**Build Cache** is a separate mechanism: it saves task outputs based on inputs, implementation, and outputs for reuse. A build can hit the Configuration Cache yet still run tasks; or a task can be `UP-TO-DATE`/`FROM-CACHE` while configuration still ran. Never judge all three mechanisms from a single log line.

### 10.1. Configuration Side Effects Easily Diverge from Tasks

~~~groovy
// Counterexample: do not use for generating real artifacts
println('CONFIGURATION: running build script')

tasks.register('printExecution') {
    doLast {
        println('EXECUTION: running task')
    }
}
~~~

Running `./gradlew -q help` prints `CONFIGURATION` without `EXECUTION` because the task does not run. Running `./gradlew -q printExecution` under normal configuration prints both. On a Configuration Cache hit, the configuration line may vanish because the script is not re-evaluated; the task action still runs when selected. **Never depend on configuration log/execution side effects to mark “completion” state.**

### 10.2. Using `afterEvaluate` to Force Order Does Not Fix the Root Cause

An older project might use:

~~~groovy
afterEvaluate {
    println('Performing late configuration work')
}
~~~

`afterEvaluate` only moves the callback to **the end of Project evaluation**; it does not push work into execution or make builds Configuration Cache–compatible. If the callback performs I/O, makes HTTP calls, accesses other tasks via `getByName`, or mutates other modules, the underlying bugs remain.

When waiting for a plugin to configure matching tasks:

~~~groovy
plugins.withId('java') {
    tasks.named('compileJava') {
        options.encoding = 'UTF-8'
    }
}
~~~

This is an **additional configuration snippet** for a project with the Java plugin. `plugins.withId` runs when plugin ID `java` is applied, and `tasks.named` uses configuration avoidance. There is no need for `afterEvaluate` just to wait for plugin-created tasks. If the build **does not apply** the Java plugin, the callback does not run, avoiding missing-task errors.

## 11. Identifying and Removing Eager Dependency Resolution

A common mistake is calling APIs that resolve all files immediately:

~~~groovy
// Counterexample, assuming project already created 'runtimeClasspath' configuration
def dependencyJars = configurations.runtimeClasspath.files
println('Runtime file count: ' + dependencyJars.size())
~~~

Placed at top level, this forces Gradle to resolve dependencies during configuration—including downloading required metadata/artifacts—even when the build only asks for `help`. Network/disk costs and resolution failures are no longer isolated to tasks that actually need those dependencies.

Better: let the task accept a **`FileCollection`** or appropriate Provider:

~~~groovy
// Configuration snippet for a project applying the 'java' plugin
tasks.register('listRuntimeFiles') {
    def runtimeFiles = configurations.named('runtimeClasspath')

    doLast {
        // Conceptual illustration only, not a recipe
        // for capturing Configuration inside production task actions.
        println('runtimeClasspath configuration was selected')
    }
}
~~~

To write a **task that genuinely uses a classpath**, declare `@Classpath ConfigurableFileCollection` in a typed task, then wire `sourceSets.main.runtimeClasspath` or a `FileCollection` into that property during configuration. Gradle can then handle dependency inference, fingerprinting, and execution properly.

Example illustrating a task input **without accessing `configurations` from the action**:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.tasks.Classpath
import org.gradle.api.tasks.TaskAction

plugins {
    id 'java'
}

abstract class CountRuntimeFiles extends DefaultTask {
    @Classpath
    abstract ConfigurableFileCollection getRuntimeFiles()

    @TaskAction
    void count() {
        println('runtime-file-count=' + runtimeFiles.files.size())
    }
}

tasks.register('countRuntimeFiles', CountRuntimeFiles) {
    runtimeFiles.from(sourceSets.main.runtimeClasspath)
}
~~~

This `build.gradle` is **standalone** and runnable in a valid Java project via `./gradlew -q countRuntimeFiles`, though the numeric file count depends on project dependencies and outputs so **there is no single fixed stdout number**. Reading `runtimeFiles.files` inside the task action acts on the task's own input, unlike calling `configurations.runtimeClasspath.files` at top level. With Configuration Cache, Gradle may resolve configurations prior to execution when serializing the task graph; that is a cache-mechanism detail, not a reason for build scripts to eagerly resolve them manually.

## 12. Practical Code Review Checks

When reviewing a `build.gradle`, Groovy/Java/Kotlin plugin, or build logic in `buildSrc`/`build-logic`, walk through this checklist:

1. **When does this code run?** Top level of script, `map` closure, task configuration action, `@TaskAction`, or forked process?
2. **Do we need the value right now?** If code only forwards input to a task, can `Property.set(provider)` replace `provider.get()`?
3. **Does it force task realization?** Are there `TaskProvider.get()`, `getByName`, `tasks.all`, `tasks.create`, or full-collection iterations?
4. **Are there side effects?** Any file/network/process operations, mutable global state, or operational logging?
5. **Are value sources tracked properly?** Is the value a Gradle property, env var, system property, file content, command output, or time/random value?
6. **Does the task declare inputs/outputs properly?** Are `@Input`, `@InputFile`, `@Classpath`, `@OutputFile`, and `PathSensitivity` appropriately applied?
7. **Does the task action capture `Project`/`Gradle`/`Settings`?** If so, pass needed data via Properties/Providers or compatible services before execution.
8. **Which input changes cause Configuration Cache misses vs. only rerunning tasks?** Verify via logs and reports instead of guessing.
9. **Is this genuinely required during configuration?** Some plugins must read versions or repository URLs to build the model; if so, declare the source clearly and keep reads fast and deterministic.
10. **Can side effects be removed from transformers?** `map`, `flatMap`, and `zip` should combine values; HTTP/deploy/upload belong in explicit tasks/operations.

### 12.1. Signs of “Lazy in Name Only”

Inspect lines like these closely:

~~~groovy
// 1. Creates a Provider then immediately unwraps it
def p = providers.gradleProperty('region').orElse('local')
def region = p.get()

// 2. Forces TaskProvider realization
def compileTask = tasks.named('compileJava').get()

// 3. Configures all tasks eagerly
tasks.all {
    println('Configuring ' + name)
}

// 4. Provider transformer with side effects
def uppercase = p.map {
    println('Transform ' + it)
    it.toUpperCase()
}

// 5. Filesystem access right inside configuration
def appConfig = file('config/app.txt').text

// 6. Spawning a command straight from the build script
def commitText = ['git', 'rev-parse', 'HEAD'].execute().text
~~~

These are **per-issue diagnostic snippets**, not a complete build script to paste together. Line 2 also requires `compileJava` to exist (typically via the Java plugin), line 5 requires the file to exist, and line 6 requires Git. Do not run these antipatterns in CI/production just to “test.”

Typical fixes: keep `p` as-is, use pure `map` and `Property.set(p)`; keep `TaskProvider` intact; switch to `tasks.withType(...).configureEach`; use `providers.fileContents(...)` for file data; configure typed tasks and keep execution inside actions.

## 13. Analyzing Common Errors

| Symptom | Common Cause | Diagnosis and Fix |
| --- | --- | --- |
| Running `./gradlew help` still fetches data/calls APIs | I/O or `get()` at top level or in configure callbacks | Locate call sites, move into task inputs + actions |
| Task did not run yet file was created | `Files.write`/`File.text` during configuration | Declare `@OutputFile`, write files only in task actions |
| Changing an env var reconfigures the whole build | Reading env in configuration makes it a configuration input | Use `providers.environmentVariable` wired to a task property |
| Calling one lightweight task configures many unrelated tasks | `tasks.create`, `getByName`, `TaskProvider.get()`, `all` | Use `register`, `named`, `configureEach`; locate eager plugins |
| `Provider.map` behaves inconsistently | Transformer performs I/O, side effects, or depends on clock | Make transformers pure; turn unstable data into task inputs |
| `Provider.get()` reports missing value | Property unprovided, supplier returns absent/null | Inspect source, use `orElse` when a default is valid; validate required inputs |
| Configuration Cache error about `Project` in task execution | Action/closure captures `project` or script instance | Use typed tasks with `@Input Property`, avoid `project`/`Gradle` in `@TaskAction` |
| Cache hit prevents file-generating callback from running | Side effect placed in configuration was skipped | Move file generation into a task with declared outputs |
| Build slow from resolving dependencies prematurely | `configurations.foo.files` during configuration | Pass classpath/`FileCollection` as task input |
| Task reruns even though inputs “did not change” | Incomplete input declarations, external state/clock/random, modified outputs | Inspect task inputs/outputs, up-to-date logs, and data sources |
| `--configuration-cache` reports problems on store | Task retains unserializable model objects or unsupported callbacks | Read report, fix logic and retest instead of merely suppressing warnings |
| Provider containing a password gets printed to logs | Logging `get()`, `println` in `map`, or credentials inside task state | Never log secrets; handle credentials via dedicated provider/credential APIs and restrict cache access |

### 13.1. Do Not “Fix” by Disabling All Caches

`--no-configuration-cache` can help **isolate** errors, yet never solves the root cause. If a task output is created during configuration, disabling caching makes it look like it “works” every time while still wrongly running when unrelated tasks are invoked. Moving responsibility into tasks and declaring inputs/outputs is the real fix.

Likewise, increasing `org.gradle.jvmargs` or `--max-workers` will not fix builds slowed down by HTTP calls during configuration. Measure precisely where time goes and place operations in the right lifecycle phase.

## 14. Step-by-Step Verification Workflow

### Step 1 — Establish a Baseline

Using `PrintGreeting` and/or `NormalizeMessage` in the demos:

~~~bash
./gradlew help --info
./gradlew showGreeting --info
~~~

Verify `help` does not need inputs/outputs of the demo tasks; if it still triggers HTTP calls, file writes, or data downloads for unrelated tasks, hunt down configuration-time side effects.

### Step 2 — Run Configuration Cache

~~~bash
./gradlew showGreeting --configuration-cache
./gradlew showGreeting --configuration-cache
~~~

Inspect cache store/reuse logs. For large plugins/scripts, read the **Configuration Cache report** if Gradle flags issues. One passing run does not prove every task or build configuration is compatible; test representative task paths.

### Step 3 — Deliberately Change an Input

~~~bash
./gradlew showGreeting --configuration-cache -Pgreeting=first
./gradlew showGreeting --configuration-cache -Pgreeting=second
~~~

Verify task outputs reflect each value. For the file task, edit `config/message.txt` and rerun `normalizeMessage`; output contents must update with the input, and Gradle must have a valid reason to re-execute.

### Step 4 — Distinguish Cache and Up-to-Date

~~~bash
./gradlew normalizeMessage
./gradlew normalizeMessage
./gradlew normalizeMessage --rerun-tasks
~~~

`--rerun-tasks` forces Gradle to re-execute tasks rather than skipping them as up-to-date; it does not replace input/output declarations. When using Configuration Cache simultaneously, inspect both sets of status messages to distinguish them.

### Step 5 — Locate Eager Behavior

- Search for `get()`/`getOrNull()`/`isPresent()` in top-level scripts, plugin `apply(...)`, task configuration actions, and provider transformers.
- Search for `tasks.create`, `tasks.getByName`, `tasks.all`, `withType(Type) { ... }`, and `TaskProvider.get()`.
- Search for `File.write`, `Files.write`, `delete`, `mkdir`, `ProcessBuilder`, `execute()`, HTTP clients, and static mutable state.
- Cross-check stack traces, `--info`, or Build Scan/profiling when identifying realized tasks and configuration cost.
- Inspect third-party plugin code if side effects occur outside `build.gradle`.

Never conclude every `get()` is bad from string matching alone; check **timing, caller, reason the value is needed, and the receiving API**.

## 15. Hands-On Exercises

**Exercise 1 — Early read or lazy wiring?** Given three statements:

~~~groovy
def source = providers.gradleProperty('branch').orElse('main')
def a = source.map { it.toUpperCase(java.util.Locale.ROOT) }
def b = a.get()
~~~

Identify which step creates a new Provider and which forces value lookup. Answer: `source` and `a` are Providers; `a.get()` reads the value and runs the transformer when needed.

**Exercise 2 — Spot the side effect.** In the `reportFile.text = '...'` counterexample in section 7, consider running `help`. Could the output file appear? Answer: yes, because the file write sits in configuration. Refactor into a task like `NormalizeMessage`.

**Exercise 3 — Realized task.** A plugin calls `tasks.named('report').get()` right after `register`. When running a different task, can `report`'s configuration action execute? Answer: yes. Remove `get()` and pass the `TaskProvider` where needed.

**Exercise 4 — Change the input file.** In `NormalizeMessage`, change `hello gradle` to `good morning` and rerun. Expected output content is `GOOD MORNING` (preserving trailing newline if present in the input file). Explain why Gradle detects the change thanks to `@InputFile`.

**Exercise 5 — Check caching.** Run a task twice with `--configuration-cache`, then change `-P`. Record cache hits/misses and actual task outputs. Explain the outcome based on whether the value is read during **configuration** or wired into a **task input**; do not assert one fixed outcome for every version/plugin.

**Exercise 6 — Pure transformer.** Replace a `Provider.map { ... }` containing `println` and an HTTP request with a function that only transforms a String. Move the HTTP request into a task with explicit inputs, timeouts, error handling, and clear outputs. Call only endpoints you are authorized to access, in a test environment.

## 16. Takeaways When Writing Build Logic

1. `Provider` is a **value source**; `Property.set(provider)` wires data without forcing reads during configuration.
2. `get()`, `getOrElse`, `orNull`, and `isPresent` can all trigger value lookup. Always check **call timing** and **purpose**.
3. `map`, `flatMap`, `zip`, and `orElse` build lazy chains. Transformers must be **pure, with no side effects**.
4. `TaskProvider.get()` can realize tasks; prefer `tasks.register`, `tasks.named`, and `configureEach`.
5. File writes, network requests, process spawning, deployment, and artifact generation belong in **task actions**, with clearly defined inputs, outputs, and errors.
6. Environment/file reads during configuration **can be tracked by Gradle**; early reads still broaden the invalidation scope. Never label them blindly as “untracked.”
7. **Configuration Cache**, **Build Cache**, and **task configuration avoidance** solve distinct problems; use proper logs and tests to evaluate them.
8. For production tasks, prefer **typed tasks, Provider/Property inputs, file outputs, and Gradle-managed state APIs**; avoid capturing `Project` or script instances inside task actions.
9. Reading a Provider during configuration is acceptable when an API truly needs the value to build the model, provided you understand the cost and cacheability of the source.
10. The goal is not “never call `get()`,” but **reading values at the right time, in the right responsible object, without doing extra work outside what the build requested**.

## Official References

- [Gradle User Manual — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): `Provider`, `Property`, `map`, `flatMap`, `orElse`, and lazy wiring.
- [Gradle User Manual — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `TaskProvider`, `register`, `named`, `configureEach`, and eager APIs to avoid.
- [Gradle User Manual — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): typed tasks, `@Input`, `Property`, `@TaskAction`, and inputs/outputs.
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): build lifecycle, cache hits/misses, configuration inputs, and differences from Build Cache.
- [Gradle User Manual — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): file/env reads during configuration, Provider inputs, `Project` access during execution.
- [Gradle User Manual — Enabling and Configuring Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html): enabling `--configuration-cache` and inspecting reports.
- [Gradle User Manual — Worker API](https://docs.gradle.org/current/userguide/worker_api.html): task/process execution model for advanced plugins and tasks.
