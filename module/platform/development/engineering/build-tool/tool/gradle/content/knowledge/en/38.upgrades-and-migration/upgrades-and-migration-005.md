# Migrating from Eager Configuration APIs to Lazy Configuration in Gradle

## 1. Upgrade Problem: Why Is a Build Slow Before Running Any Task?

A Java project has dozens of modules and multiple Gradle plugins. A developer runs:

~~~bash
./gradlew help
~~~

The command only needs to print help, yet the project spends several seconds creating/configuring hundreds of tasks, reading configuration files, resolving dependencies, and computing paths for tasks nobody requested. Historically, build scripts often used:

~~~kotlin
tasks.create("generateReport") {
    // configures the task immediately when create is called
}

tasks.getByName("test") {
    // retrieves the task instance, forcing task creation/configuration
}

tasks.withType<JavaCompile>().all {
    // eager configuration action
}
~~~

When upgrading Gradle or modernizing build logic, migrate incrementally to:

~~~kotlin
val report = tasks.register("generateReport") {
    // runs configuration only when the task is actually realized
}

tasks.named("test") {
    // configures the task via provider without fetching the instance yet
}

tasks.withType<JavaCompile>().configureEach {
    // applies to each matching task when it is realized
}
~~~

**Lazy configuration does not mean “Gradle never configures tasks.”** It means Gradle **defers creating and configuring a task until that task is needed**. When you run `test`, tasks in `test`'s graph are still configured; unrelated tasks can remain merely registered.

This Knowledge lesson belongs to the **Upgrades and Migration** topic of **Build Tool Gradle**. It covers migrating **eager task APIs → configuration avoidance APIs**, then advancing to **lazy properties / the Provider API**. The two parts are related but distinct.

### 1.1. What Will You Learn?

After this lesson, you will be able to:

1. Distinguish **registered**, **realized/configured**, **executed**, and **skipped** task states.
2. Convert `tasks.create` to `tasks.register` where appropriate.
3. Replace `getByName`/`getAt`/`tasks["name"]` with `tasks.named` without calling `get()` prematurely.
4. Replace `tasks.all`/`withType(...).all` with `configureEach` and understand how it differs from `matching`.
5. Use `TaskProvider<T>` to declare `dependsOn`, `finalizedBy`, `mustRunAfter`, and `shouldRunAfter`.
6. Recognize when `TaskProvider.get()`, `tasks.getByName`, and iteration force task realization.
7. Use `Property<T>`, `Provider<T>`, `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection` to declare managed inputs/outputs.
8. Compare `set(...)`, `convention(...)`, `map(...)`, `flatMap(...)`, `orElse(...)`, and `zip(...)`.
9. Wire producer output → consumer input so Gradle infers **implicit task dependencies** instead of relying on hard-coded file paths.
10. Refactor away from `afterEvaluate`, `gradle.taskGraph.whenReady`, and order-dependent cross-project mutations.
11. Avoid resolving configurations, calling `Provider.get()`, or performing unnecessary I/O/network calls during configuration.
12. Distinguish configuration avoidance from **Configuration Cache**, **Build Cache**, **Daemon**, and **up-to-date checks**.
13. Write custom typed Gradle tasks for Java 17 runnable via `gradle`/Wrapper with exact verified output.
14. Measure tasks realized during `help`, verify correctness with tests, and compare cold/warm configuration times.
15. Spot migration traps that leave tasks unconfigured, omit outputs, or make build order depend on luck.

## 2. Four Task Lifecycle States

When reading Gradle logs, do not confuse “the task exists in the project” with “the task action ran.”

### 2.1. Registered — Task Name/Type/Provider Known

~~~kotlin
val exportDocs = tasks.register("exportDocs")
~~~

Gradle knows the name `exportDocs` and holds a `TaskProvider<Task>`. The task object may **not yet be instantiated** and its configuration action may **not yet have run**.

### 2.2. Realized/Configured — Task Object Created

When Gradle needs the task instance (because the task is in the execution graph or an eager API asks for it), it runs the registered configuration actions. Example:

~~~kotlin
val exportDocs = tasks.register("exportDocs") {
    println("EXPORT_CONFIGURED=YES")
}
~~~

`EXPORT_CONFIGURED=YES` runs when the task is realized/configured, **not** when the task action executes.

### 2.3. Executed — Task Actions Actually Run

~~~kotlin
val exportDocs = tasks.register("exportDocs") {
    println("EXPORT_CONFIGURED=YES")
    doLast {
        println("EXPORT_EXECUTED=YES")
    }
}
~~~

If the task is requested and not skipped, the `doLast` action runs. When invoking `./gradlew help`, `exportDocs` may stay unrealized and print neither line.

### 2.4. Skipped — Task Is in the Graph, Action Need Not Run

When a task declares inputs/outputs, Gradle may report:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources NO-SOURCE
> Task :compileTestJava FROM-CACHE
~~~

Those tasks were realized/configured to build the graph, yet their actions did not run due to skip/cache/source state. **Configuration avoidance** controls which tasks must be **created/configured**; **up-to-date/build-cache checks** control whether a task action needs to **execute**.

### 2.5. Terminology Matrix

| Term | Task Object Exists? | Configuration Action May Run? | Task Action Runs? |
| --- | --- | --- | --- |
| Registered only | Provider exists, object not necessarily | Possibly not yet | Not yet |
| Realized/configured | Yes | Yes | Not necessarily |
| Executed | Yes | Yes | Yes |
| `UP-TO-DATE`/`FROM-CACHE` | Yes, in graph | Yes | Task action skipped |
| Unrelated to build graph | May remain registered only | Possibly not | No |

This model clarifies behavior; Gradle's engine internals can vary across releases.

## 3. Why Are Eager Task APIs Expensive?

Suppose a plugin creates 500 tasks via:

~~~kotlin
for (index in 1..500) {
    tasks.create("report" + index) {
        // Looks declarative, but this is eager creation
        description = "Report number " + index
    }
}
~~~

During configuration, Gradle must instantiate and configure every task even if the developer only ran `help`. If each configuration action also reads files, scans disks, queries dependencies, or builds large models, startup cost grows linearly with task count.

With lazy registration:

~~~kotlin
for (index in 1..500) {
    tasks.register("report" + index) {
        description = "Report number " + index
    }
}
~~~

Gradle knows the 500 task names/providers without necessarily instantiating 500 task objects. Configuration overhead can drop substantially when most tasks are unneeded. **Do not promise a drop from 5 seconds to 0 seconds**, because settings/plugins/project configuration still run.

### 3.1. Task Registration Is Not Execution

`tasks.register` does not spawn threads, read files inside the action immediately, or execute `doLast`. The task instance is created only when requested or when an API forces realization.

### 3.2. Do Not Create One “Giant Task” to Dodge Overhead

Collapsing hundreds of tasks into one task action with a switch statement is not a good default: you lose fine-grained inputs/outputs, task parallelism, up-to-date checks, and diagnostics. Usually keep tasks well-scoped and **register them lazily**.

## 4. Eager API → Lazy API: Migration Table

| Legacy Pattern (Eager) | Preferred Pattern (Lazy) | Notes |
| --- | --- | --- |
| `tasks.create("x")` | `tasks.register("x")` | Returns `TaskProvider` instead of `Task` |
| `tasks.create("x", MyTask::class.java)` | `tasks.register<MyTask>("x")` | Type-safe Kotlin DSL |
| `tasks.getByName("x") { ... }` | `tasks.named("x") { ... }` | `named` avoids immediate realization |
| `tasks.getByName("x")` | `tasks.named("x")` | Keep `TaskProvider`; do not call `get()` right away |
| `tasks.withType(X::class.java).all { ... }` | `tasks.withType<X>().configureEach { ... }` | Avoid eager type-wide configuration |
| `tasks.all { ... }` | `tasks.configureEach { ... }` | Only when behavior applies to every task |
| `tasks.withType(X::class.java) { ... }` | `tasks.withType<X>().configureEach { ... }` | Action overload can be eager |
| `tasks["x"]` to mutate | `tasks.named("x") { ... }` | Avoid instant task lookup |
| `val t: Task = tasks.create("x")` | `val t: TaskProvider<Task> = tasks.register("x")` | Update types/call sites |
| `dependsOn(tasks.getByName("x"))` | `dependsOn(tasks.named("x"))` | `TaskProvider` is accepted |

**Never** replace `tasks.getByName("x")` with `tasks.named("x").get()` during configuration: it still forces task instantiation. Lazy APIs only help when you **keep the provider** until Gradle actually needs the value.

### 4.1. Not Every API Named “configure” Is Lazy

For example:

~~~kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
~~~

`all` can eagerly configure registered tasks. Migrate to:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

`configureEach` registers a configuration action to run on each matching task **when that task is realized**, including tasks registered later.

### 4.2. Task Names Must Actually Exist

~~~kotlin
tasks.named("test") {
    // ...
}
~~~

is valid only when `test` has already been registered by the Java plugin or another plugin. If you apply only `base` without `test`, `named("test")` will fail. Laziness does not bypass missing task names.

### 4.3. Do Not Blindly Replace Every `create` with `register`

In internal plugins, some code genuinely **needs a concrete task object immediately** to interact with a legacy API that does not accept providers. Migration requires updating call sites and checking semantics, not mere search-and-replace. Where immediate refactoring is impossible, keep a documented, tested eager boundary and migrate the rest to providers.

## 5. Proper Usage of `tasks.register`

### 5.1. A Task Created Only When Needed

~~~kotlin
val generateIndex = tasks.register("generateIndex") {
    group = "documentation"
    description = "Creates an index when requested"
    doLast {
        println("INDEX_GENERATED=YES")
    }
}
~~~

`generateIndex` is a `TaskProvider<Task>`. In a minimal project:

~~~bash
gradle help --quiet
~~~

does not request that task, so the `doLast` action never runs. When running:

~~~bash
gradle generateIndex --quiet
~~~

stdout from the task action:

~~~text
INDEX_GENERATED=YES
~~~

If a build has unrelated plugins/tasks logging output, stdout may include additional lines; this marker holds in the minimal sample project.

### 5.2. Type-Safe `TaskProvider`

~~~kotlin
val compile = tasks.named<JavaCompile>("compileJava")
~~~

This snippet assumes the Java plugin is applied and `JavaCompile` is imported. `compile` is a `TaskProvider<JavaCompile>`, not yet a task instance.

Configuration:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
    options.release.set(17)
}
~~~

On a Java 17 toolchain project, Gradle applies this configuration only when `compileJava` is realized. For `help`, there is no need to configure the compiler just to set encoding.

### 5.3. `TaskProvider.configure`

~~~kotlin
val compile = tasks.named<JavaCompile>("compileJava")

compile.configure {
    options.encoding = "UTF-8"
}
~~~

`configure { }` registers an action to configure the task when needed. Avoid writing:

~~~kotlin
compile.get().options.encoding = "UTF-8"
~~~

in a build script unless there is a concrete reason to instantiate the task immediately.

### 5.4. `TaskProvider` Is Not a `Future` for Async Programming

A Provider models a **lazy value or lazy task reference** in Gradle's model, not a JavaScript Promise, Java `Future`, or background executor. Calling `get()` triggers Gradle to **realize** the task or compute the value synchronously when needed; it does not run the task action asynchronously.

## 6. `tasks.named` Instead of `getByName`

### 6.1. Anti-Pattern

~~~kotlin
val testTask = tasks.getByName("test")
testTask.group = "verification"
~~~

This fetches the task object during configuration and can force realization.

### 6.2. Lazy Equivalent

~~~kotlin
tasks.named<Test>("test") {
    group = "verification"
}
~~~

This snippet assumes the Java plugin and `Test` type are present, not a complete project. The change preserves task configuration semantics while avoiding premature instantiation.

### 6.3. Do Not Call `named` Followed Immediately by `get`

~~~kotlin
val testProvider = tasks.named<Test>("test")

// Avoid when you only need to configure:
val taskNow = testProvider.get()
~~~

`get()` returns the concrete task instance and forces realization. `named` loses its benefit if immediately unwrapped.

### 6.4. When Can `get()` Be Valid?

- An external API accepts only a `Task` instance, not a `Provider`.
- Custom tooling/test code explicitly needs to inspect the concrete task after creation.
- At an intentional boundary, after measuring cost and verifying ordering.

Still, **never** use `get()` just to read an output path, declare `dependsOn`, or add a configuration action: Gradle offers lazy APIs for all three.

## 7. `configureEach` Instead of `all` and Eager `withType` Actions

### 7.1. Common Pitfall

~~~kotlin
tasks.withType<Test>().all {
    maxHeapSize = "512m"
}
~~~

This can cause eager configuration of matching tasks across the build.

### 7.2. Fix

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"
}
~~~

Gradle applies configuration as each `Test` task is realized. If a plugin registers additional test suites or custom `Test` tasks later, `configureEach` still applies cleanly to each.

### 7.3. Filtering with `matching`

~~~kotlin
tasks.withType<Test>()
    .matching { it.name.endsWith("IntegrationTest") }
    .configureEach {
        maxHeapSize = "1g"
    }
~~~

This illustrative snippet requires `Test` imports/Java plugin. The predicate runs when determining matching tasks; **never** perform database queries or network I/O inside predicates. Other container APIs/predicates can have distinct realization semantics, so consult Gradle docs before writing complex filters.

### 7.4. Never Mutate Another Task Inside `configureEach`

Anti-pattern:

~~~kotlin
val checkTask = tasks.named("check")
tasks.withType<Test>().configureEach {
    // Do not unwrap/mutate another task inside this action.
    checkTask.get().dependsOn(this)
}
~~~

A `Test` task's configuration action may run late, in a different order, or not at all. Mutating `check` here makes the task graph depend on realization order. Instead, configure **`check` itself**:

~~~kotlin
val tests = tasks.withType<Test>()

tasks.named("check") {
    dependsOn(tests)
}
~~~

This is a **fragment** for projects with `check` and `Test` tasks. `dependsOn` accepts a `TaskCollection`; note that wiring every `Test` task into `check` may not suit every project. For a single task, use a specific `TaskProvider`.

### 7.5. Keep Configuration Actions Scoped to the Target Object

Migration rule:

> An action configuring task X should mutate only X; to change task Y, write a separate `tasks.named("Y") { ... }`.

This keeps ordering clear, prevents cyclic realization, and supports parallel execution and Configuration Cache.

## 8. Task Graph Relationships and Providers

### 8.1. `dependsOn` with `TaskProvider`

~~~kotlin
val generate = tasks.register("generate") {
    doLast { println("GENERATE=YES") }
}

tasks.register("packageOutput") {
    dependsOn(generate)
    doLast { println("PACKAGE=YES") }
}
~~~

`dependsOn(generate)` retains a lazy reference. No `generate.get()` is needed.

Running:

~~~bash
gradle packageOutput --quiet
~~~

prints action stdout in dependency order:

~~~text
GENERATE=YES
PACKAGE=YES
~~~

This example illustrates graph ordering only; it declares no file outputs and is not a cacheable production task model.

### 8.2. `mustRunAfter` and `shouldRunAfter`

~~~kotlin
val lint = tasks.register("lint")
val test = tasks.register("myTest")

test.configure {
    mustRunAfter(lint)
}
~~~

`mustRunAfter` enforces ordering **only if both tasks are scheduled**; it does not pull `lint` into the task graph. `shouldRunAfter` is a soft ordering constraint that may be ignored in certain cases to avoid deadlocks or satisfy scheduling. `dependsOn` is a hard dependency ensuring the producer is scheduled whenever the consumer runs.

### 8.3. `finalizedBy`

~~~kotlin
val report = tasks.register("report")

tasks.register("verify") {
    finalizedBy(report)
}
~~~

`finalizedBy` attaches a finalizer so when `verify` is scheduled and reached, Gradle schedules `report` to run afterward per finalizer semantics. Do not use finalizers as a substitute for **file input→output dependencies**; Provider-based file wiring is safer.

### 8.4. Prefer `TaskProvider` Over String Paths When Available

~~~kotlin
val producer = tasks.register("producer")
tasks.register("consumer") {
    dependsOn(producer)
}
~~~

This is better than `dependsOn("producer")` when you already hold the provider: renaming tasks is easier to refactor and types are clearer. String paths remain valid in many scenarios, yet providers clarify identity and prevent eager instance lookups.

## 9. Lazy Task Registration vs Lazy Properties

There are **two layers of configuration avoidance**:

1. **Task Configuration Avoidance:** avoid instantiating/configuring unneeded tasks — `tasks.register`, `tasks.named`, `configureEach`.
2. **Lazy Properties/Providers:** avoid computing/reading input values until needed — `Property<T>`, `Provider<T>`, `DirectoryProperty`, `RegularFileProperty`.

If you convert everything to `tasks.register` yet your configuration actions still call `providers.gradleProperty("secret").get()` and read files as soon as a task is realized, the build still evaluates values eagerly, harming Configuration Cache or performance.

### 9.1. `Provider<T>`

`Provider<T>` is a read interface for a value that can be computed lazily:

~~~kotlin
val channel: Provider<String> =
    providers.gradleProperty("channel").orElse("stable")
~~~

`channel` does not need to be read immediately. When a consumer needs the value, Gradle evaluates the provider chain.

### 9.2. `Property<T>`

`Property<T>` accepts either a direct value or a `Provider`:

~~~kotlin
abstract val channel: Property<String>
~~~

Inside a typed Gradle task (annotated with `@Input`), Gradle knows to fingerprint it as an input.

### 9.3. `set` and `convention`

- `property.set("x")`: explicit value, typically overriding prior values.
- `property.set(provider)`: links the property to a lazy source.
- `property.convention("x")`: default fallback when no explicit `set` occurred.
- `property.convention(provider)`: default can also be lazy.
- `property.get()`: retrieves the current value, forcing evaluation.
- `property.orNull`: reads the value or `null`—**this is also an immediate read**, not automatically lazy.

Example fragment:

~~~kotlin
message.convention(
    providers.gradleProperty("message")
        .orElse("hello lazy gradle")
)
~~~

When the user passes `-Pmessage="custom"`, the provider returns the user's value; otherwise it falls back to the default. Using `convention` allows consumers/plugin users to call `set` explicitly later.

### 9.4. `map`: Transforming a `Provider`

~~~kotlin
val raw = providers.gradleProperty("mode").orElse("dev")
val upper: Provider<String> =
    raw.map { value -> value.uppercase() }
~~~

`upper` lazily evaluates `raw` and transforms it, avoiding `raw.get().uppercase()` during configuration.

### 9.5. `flatMap`: When the Return Value Is Another `Provider`

~~~kotlin
val generatedTask = tasks.named<GenerateMessage>("generateMessage")
val generatedFile: Provider<RegularFile> =
    generatedTask.flatMap { it.outputFile }
~~~

This is a **fragment** assuming `GenerateMessage` is defined with an `outputFile: RegularFileProperty`. `flatMap` preserves both the output provider and producer task provenance for downstream inputs.

Do not replace it with:

~~~kotlin
val output = generatedTask.get().outputFile.get().asFile
~~~

at the top level of a build script if you want to avoid task realization and eager output path resolution.

### 9.6. `zip` and Composition

~~~kotlin
val a = providers.gradleProperty("first").orElse("A")
val b = providers.gradleProperty("second").orElse("B")
val combined = a.zip(b) { x, y -> x + ":" + y }
~~~

`combined` depends on two providers and evaluates only when consumed. This is a Kotlin DSL fragment using Gradle's `Provider.zip`.

### 9.7. The Provider API Does Not Eliminate All Configuration Work

If applying a plugin itself takes 2 seconds or a settings script computes a huge dependency graph, merely using `Property<T>` will not skip all configuration. Optimize by profiling the true bottleneck.

## 10. File Inputs/Outputs Using the Property Model

A custom task should declare properties thoroughly:

~~~kotlin
@CacheableTask
abstract class GenerateMessage : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        // Use message.get() and outputFile.get() at execution time
    }
}
~~~

This is a **skeleton**; the complete runnable class appears in Section 13.

- `@Input`: input values.
- `@OutputFile`: Gradle-managed output artifact path.
- `@TaskAction`: execution logic.
- `@CacheableTask`: marks task outputs as cacheable when deterministic, inputs are properly declared, and build cache is enabled.
- `RegularFileProperty`: managed lazy output path; accepts providers from `layout.buildDirectory.file(...)`.
- `Property<String>`: input value that can originate from a Gradle property.

### 10.1. Output Providers Preserve Implicit Task Dependencies

~~~kotlin
consumer.inputFile.set(
    producer.flatMap { it.outputFile }
)
~~~

When a producer task's output is wired into a consumer `@InputFile`, Gradle has enough provenance to infer that **the producer must run before the consumer**. It also lets the output path shift through a provider chain while the consumer tracks the exact location.

### 10.2. Why Are Plain File Path Strings Error-Prone?

Anti-pattern:

~~~kotlin
tasks.register("consume") {
    doLast {
        val content = file("build/generated/message.txt").readText()
        println(content)
    }
}
~~~

This is an **anti-pattern**, not a production solution. The file read happens inside the task action, yet accessing `Project.file(...)` from an action violates Configuration Cache compatibility, declares no `@InputFile`, and infers no producer dependency. If `consume` runs before the producer, the file may not even exist.

### 10.3. The Right Approach

- Producer declares `@OutputFile`.
- Consumer declares `@InputFile` with appropriate path sensitivity.
- Consumer receives `producer.flatMap { it.outputFile }`.
- The task action reads only declared managed properties/files.
- Gradle builds the task graph and input fingerprints automatically.

## 11. Do Not Call `get()` Uncontrolled During Configuration

### 11.1. Calling `get()` on `TaskProvider`

~~~kotlin
val report = tasks.register("report")
// Eager boundary:
val concrete = report.get()
~~~

`get()` forces task creation/configuration. If you only need a dependency:

~~~kotlin
tasks.register("aggregate") {
    dependsOn(report)
}
~~~

### 11.2. Calling `get()` on `Provider`

~~~kotlin
val config = providers.gradleProperty("config").orElse("default")
// Avoid eager reads when merely wiring properties:
val chosen = config.get()
~~~

Replace with:

~~~kotlin
tasks.register<GenerateMessage>("generateMessage") {
    message.set(config)
}
~~~

Let the task action call `message.get()` at execution time; Gradle reads values when fingerprinting just prior to execution.

### 11.3. `get()` Inside `@TaskAction` Is Normally Right

~~~kotlin
@TaskAction
fun work() {
    val value = message.get()
    // Process declared task input
}
~~~

Declared managed inputs are needed at execution time, so reading them there is expected. Avoid reading undeclared external state, `Project` APIs, or mutable globals inside actions.

### 11.4. Missing Values Handling

`Provider.get()` throws if no value is present. Use `orElse(default)`, `orNull`, or `isPresent` per semantics, while properly marking inputs required or optional. **Never** supply dangerous dummy defaults for credentials or mandatory file paths just to keep builds from failing.

## 12. Avoid `afterEvaluate` and `taskGraph.whenReady` as “Migration Shortcuts”

### 12.1. Why Is `afterEvaluate` Often Abused?

Legacy code:

~~~kotlin
afterEvaluate {
    tasks.getByName("compileJava") {
        // Wait for plugin to create task before configuring
    }
}
~~~

This makes configuration depend on callback ordering, Gradle project evaluation state, and composite plugins, and can force task realization. Under Configuration Cache, lifecycle callbacks also face strict constraints.

### 12.2. When the Java Plugin Is Already Applied

~~~kotlin
plugins {
    java
}

tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
~~~

No `afterEvaluate` needed: the Java plugin already registered the task. Configuration is deferred via `named`.

### 12.3. When a Plugin May Be Applied Later

A plugin or convention script can use:

~~~kotlin
pluginManager.withPlugin("java") {
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

`withPlugin` registers a callback firing once that plugin ID is applied. Inside the callback, we only **register a `configureEach` action** for `JavaCompile` tasks rather than fetching task objects immediately. This Kotlin DSL fragment assumes `JavaCompile` is imported.

### 12.4. Avoid `taskGraph.whenReady`

`gradle.taskGraph.whenReady { ... }` is a historical pattern for tweaking tasks after graph assembly. It introduces lifecycle coupling and clashes with Configuration Cache models. Instead of waiting for `taskGraph.whenReady` to mutate properties:

- Declare properties on task types.
- Configure tasks via `named`/`configureEach`.
- Wire producers → consumers via providers.
- Use Gradle services / Build Services for execution coordination where needed.
- Use `TaskProvider` relationships for ordering.

Never use callbacks to mutate output paths after task inputs/outputs have been snapshotted.

### 12.5. Avoid Eager `Project` APIs Inside Task Actions

Gradle docs recommend avoiding `project` access inside `@TaskAction` because Configuration Cache task state must be serializable and isolated. If a task needs `project.version`, pass it during configuration into an `@Input Property<String>` via a Provider and read the property in the action.

## 13. Complete Lab: Java 17 + Two Typed Tasks + `lazyProbe`

This lab is designed to **observe three behaviors independently**:

1. `lazyProbe` is **registered** yet stays unconfigured when running only `help`.
2. `uppercaseMessage` receives input from `generateMessage` via `flatMap`; Gradle infers the producer dependency and executes them in order.
3. Java application `Main` reads the resource produced by `generateMessage` and copied by `processResources`, showing lazy wiring working end-to-end in a real Java 17 build.

### 13.1. Project Structure

~~~text
lazy-migration-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── lazy/
                    ├── Main.java
                    └── StandaloneCheck.java
~~~

Requirements: Java 17+, a Gradle version supporting that JDK for running Gradle and Java 17 toolchains. The lab uses only the **core `application` plugin** and the Java standard library—no Maven downloads needed. If your project has a Wrapper, run `./gradlew` (Windows `gradlew.bat`); otherwise use an installed `gradle` command.

### 13.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "lazy-migration-lab"
~~~

### 13.3. `build.gradle.kts` — Complete File

~~~kotlin
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.util.Locale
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
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

application {
    mainClass.set("demo.lazy.Main")
}

@CacheableTask
abstract class GenerateMessage : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = outputFile.get().asFile.toPath()
        Files.createDirectories(target.parent)
        Files.writeString(
            target,
            message.get() + "\n",
            StandardCharsets.UTF_8
        )
    }
}

@CacheableTask
abstract class UppercaseMessage : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val inputFile: RegularFileProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun convert() {
        val source = Files.readString(
            inputFile.get().asFile.toPath(),
            StandardCharsets.UTF_8
        ).trimEnd('\r', '\n')

        val result = source.uppercase(Locale.ROOT)
        val target = outputFile.get().asFile.toPath()
        Files.createDirectories(target.parent)
        Files.writeString(
            target,
            result + "\n",
            StandardCharsets.UTF_8
        )

        println("TRANSFORM_RESULT=" + result)
    }
}

// Registered only; task need not be realized right away.
val generator = tasks.register<GenerateMessage>("generateMessage") {
    group = "documentation"
    message.convention(
        providers.gradleProperty("message")
            .orElse("hello lazy gradle")
    )
    outputFile.convention(
        layout.buildDirectory.file("generated/messages/message.txt")
    )
}

tasks.register<UppercaseMessage>("uppercaseMessage") {
    group = "verification"
    inputFile.set(generator.flatMap { it.outputFile })
    outputFile.set(
        layout.buildDirectory.file("generated/messages/upper.txt")
    )
}

// Output provider serves as CopySpec source; Gradle tracks producer.
tasks.named<ProcessResources>("processResources") {
    from(generator.flatMap { it.outputFile }) {
        into("messages")
    }
}

// Dedicated task to clearly observe CONFIGURATION vs EXECUTION.
tasks.register("lazyProbe") {
    group = "verification"
    println("PROBE_CONFIGURATION=YES")
    doLast {
        println("PROBE_EXECUTION=YES")
    }
}
~~~

### 13.4. Why Is This Genuine Lazy Configuration?

- `tasks.register<GenerateMessage>` returns `TaskProvider<GenerateMessage>` instead of an instance.
- `message.convention(providers.gradleProperty(...).orElse(...))` keeps the value backed by a Provider with a default.
- `outputFile.convention(layout.buildDirectory.file(...))` keeps the output path lazy.
- `inputFile.set(generator.flatMap { it.outputFile })` creates a **dependency carrying producer identity**, eliminating manual `dependsOn(generator)`.
- `tasks.named<ProcessResources>("processResources")` configures an existing task from the Application/Java plugin without eager instantiation.
- `from(generator.flatMap { it.outputFile })` copies the generated file into `build/resources/main/messages/message.txt` while Gradle tracks producer identity.
- `@CacheableTask` is valid because outputs depend deterministically on declared inputs, explicit UTF-8 encoding, and no timestamps/randomness.
- `@PathSensitive(NONE)` on `UppercaseMessage` is right because transformation uses only the bytes of a single input file; the filename does not enter the output.
- `tasks.withType<JavaCompile>().configureEach` configures encoding/Java release only when compilation tasks are needed, without eagerly configuring every compiler task.
- `lazyProbe` prints one marker **inside the configuration action** and one **inside `doLast`**; these are educational instrumentation markers, not a pattern to log inside every production task.

### 13.5. `src/main/java/demo/lazy/Main.java`

~~~java
package demo.lazy;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream input = Main.class.getResourceAsStream(
                "/messages/message.txt")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing generated resource: messages/message.txt");
            }

            String content = new String(
                    input.readAllBytes(), StandardCharsets.UTF_8)
                    .stripTrailing();

            System.out.println("JAVA_APP=" + content);
        }
    }
}
~~~

When Gradle executes `run`, the Application plugin prepares `classes`/`processResources` and the runtime classpath; `message.txt` is copied into resources, so `getResourceAsStream` finds it. Java code never hard-codes `build/generated`; it reads a genuine classpath resource.

### 13.6. `src/main/java/demo/lazy/StandaloneCheck.java`

~~~java
package demo.lazy;

import java.util.Locale;

public final class StandaloneCheck {
    private StandaloneCheck() {
    }

    public static void main(String[] args) {
        String raw = "hello lazy gradle";
        System.out.println(
                "STANDALONE=" + raw.toUpperCase(Locale.ROOT)
        );
    }
}
~~~

This is a standalone Java 17 program needing neither Gradle nor generated resources. It enables quick `javac`/`java` verification with fixed stdout.

### 13.7. Experiment 1: `help` Does Not Need `lazyProbe`

From `lazy-migration-lab`:

~~~bash
gradle help --quiet
~~~

Gradle displays default help. In this minimal build, **neither line appears**:

~~~text
PROBE_CONFIGURATION=YES
PROBE_EXECUTION=YES
~~~

because `lazyProbe` is only registered, not required by the `help` graph. If another plugin actively realizes all tasks, you might still see the configuration marker—which signals something to investigate.

### 13.8. Experiment 2: Requesting `lazyProbe`

~~~bash
gradle lazyProbe --quiet
~~~

In this lab, both markers print **in order**:

~~~text
PROBE_CONFIGURATION=YES
PROBE_EXECUTION=YES
~~~

The first emits when the task is configured; the second when the `doLast` action runs. Under Configuration Cache on a cache hit, configuration does not re-run so the first marker may be absent; to observe the distinction clearly, disable Configuration Cache or pass `--no-configuration-cache`.

### 13.9. Experiment 3: Implicit Producer Dependency

~~~bash
gradle clean uppercaseMessage --quiet
~~~

When the task action runs, marker:

~~~text
TRANSFORM_RESULT=HELLO LAZY GRADLE
~~~

Gradle schedules `generateMessage` before `uppercaseMessage` because the consumer file property holds the producer's output provider. Output files:

~~~text
build/generated/messages/message.txt
build/generated/messages/upper.txt
~~~

Contents of `message.txt`:

~~~text
hello lazy gradle
~~~

Contents of `upper.txt`:

~~~text
HELLO LAZY GRADLE
~~~

Both files include a trailing newline. Without `clean`, running `uppercaseMessage` a second time can report `UP-TO-DATE` and omit printing the marker; that is **task output avoidance**, not broken `TaskProvider` wiring.

### 13.10. Experiment 4: Java Application Reading Generated Resource

~~~bash
gradle clean run --quiet
~~~

Deterministic stdout from Java main:

~~~text
JAVA_APP=hello lazy gradle
~~~

`run` receives its classpath from the Application plugin; `processResources` pulls in the output of `generateMessage`. If you manually run `java -cp build/classes/java/main demo.lazy.Main` without adding `build/resources/main` to the classpath, it fails due to the missing resource—which is a manual Java classpath mistake, not a Gradle lazy configuration bug.

### 13.11. Experiment 5: Passing Properties Lazily

~~~bash
gradle clean uppercaseMessage -Pmessage="welcome team" --quiet
~~~

When `GenerateMessage.message` receives the new property and runs, stdout:

~~~text
TRANSFORM_RESULT=WELCOME TEAM
~~~

The output file also updates to `WELCOME TEAM`. `-Pmessage` is a **Gradle project property**; because the producer uses `message.convention(providers.gradleProperty(...))`, Gradle detects the input change and adjusts up-to-date/build-cache keys accordingly.

### 13.12. Experiment 6: Inspecting the Task Graph Without Executing Actions

~~~bash
gradle uppercaseMessage --dry-run --console=plain
~~~

Gradle prints scheduled tasks such as `:generateMessage` and `:uppercaseMessage` without running actions or creating missing output files. `--dry-run` is helpful for inspecting implicit dependencies; it **does not prove output contents are correct**.

### 13.13. Experiment 7: Inspecting Task Outcomes

~~~bash
gradle uppercaseMessage --info --console=plain
~~~

Observe why a task was `UP-TO-DATE` or re-executed, along with the dependency graph and inputs/outputs. After a successful first build, subsequent runs may skip. Never treat `--info` log phrasing as an API contract, as wording changes across versions.

### 13.14. Experiment 8: Configuration Cache

~~~bash
gradle uppercaseMessage --configuration-cache --console=plain
gradle uppercaseMessage --configuration-cache --console=plain
~~~

The first run stores configuration/task graph; the second can reuse it if inputs/config are unchanged and build logic meets constraints. This is a **different mechanism from lazy registration**. If testing with `lazyProbe`, the configuration marker disappearing on the second run does not mean the task stayed unrealized; Configuration Cache simply reused stored state.

### 13.15. Running Standalone `javac`/`java` Without Gradle

Linux/macOS from project root:

~~~bash
mkdir -p manual-out
javac --release 17 -d manual-out \
    src/main/java/demo/lazy/StandaloneCheck.java
java -cp manual-out demo.lazy.StandaloneCheck
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force manual-out | Out-Null

javac --release 17 -d manual-out src\main\java\demo\lazy\StandaloneCheck.java

java -cp manual-out demo.lazy.StandaloneCheck
~~~

With Java 17, **exact** stdout:

~~~text
STANDALONE=HELLO LAZY GRADLE
~~~

This verifies standalone Java compilation and execution. It does **not** prove the Gradle task graph or Configuration Cache; Sections 13.7–13.14 are the Gradle experiments.

## 14. Before/After: Java Plugin in a Real Repo

### 14.1. Before Migration

~~~kotlin
plugins {
    java
}

val sourceJar = tasks.create("sourceArchive", Jar::class.java) {
    archiveClassifier.set("sources")
    from(sourceSets.main.get().allSource)
}

tasks.getByName("assemble").dependsOn(sourceJar)
~~~

Legacy snippet: `create` eagerly builds the task; `getByName` forces `assemble` realization; `sourceSets.main.get()` evaluates the source set object during configuration. Even `help` pays the cost of configuring `sourceArchive`.

### 14.2. After Migration

~~~kotlin
plugins {
    java
}

val sourceArchive = tasks.register<Jar>("sourceArchive") {
    archiveClassifier.set("sources")
    from(sourceSets.main.get().allSource)
}

tasks.named("assemble") {
    dependsOn(sourceArchive)
}
~~~

Even though `sourceSets.main.get()` appears, it sits **inside the deferred task configuration action**, not at top-level eager evaluation. Migrate further to Provider wiring whenever source data genuinely requires deeper laziness.

### 14.3. Using Built-In `sourcesJar` When Appropriate

With the modern Java plugin, you can often replace a custom task altogether:

~~~kotlin
java {
    withSourcesJar()
}
~~~

Gradle registers the standard sources task. In library publishing projects, this is typically preferred over hand-rolling a `Jar` task, though you should check published variants and artifact contracts. Migration does not require preserving every custom task when Gradle already provides a standard API.

### 14.4. When the Plugin Already Registers That Task Name

If a plugin/Gradle already registers `sourcesJar`, do not register a second task with the same name. Use `tasks.named<Jar>("sourcesJar") { ... }` to configure the existing task. Never resolve task name collisions by falling back to `getByName`.

## 15. Migrating Producer/Consumer from Eager File Paths

### 15.1. Before: Hard-Coded Files and Manual `dependsOn`

~~~kotlin
val generator = tasks.create("generateConfig") {
    doLast {
        file("build/generated/config.txt")
            .writeText("value=123")
    }
}

tasks.create("consumeConfig") {
    dependsOn(generator)
    doLast {
        println(
            file("build/generated/config.txt").readText()
        )
    }
}
~~~

This is an **illustrative anti-pattern**, not for production:

- Both tasks are created eagerly.
- Neither `@InputFile` nor `@OutputFile` is declared.
- The output path is hard-coded in two places.
- `Project.file` is called inside actions (Configuration Cache issue).
- Gradle lacks input fingerprints for proper skipping.
- Manual `dependsOn` maintenance is fragile if the output path changes.

### 15.2. After: Typed Tasks + Provider Wiring

~~~kotlin
val generator = tasks.register<GenerateMessage>("generateConfig") {
    message.convention("value=123")
    outputFile.convention(
        layout.buildDirectory.file("generated/config.txt")
    )
}

tasks.register<UppercaseMessage>("consumeConfig") {
    inputFile.set(generator.flatMap { it.outputFile })
    outputFile.set(
        layout.buildDirectory.file("generated/config-uppercase.txt")
    )
}
~~~

This is a **fragment using the lab's typed classes**, not a second standalone build script. Task properties declare inputs/outputs; file paths use `layout.buildDirectory`; task dependencies are inferred from the producer output provider.

### 15.3. Changing Build Directory Without Editing Every Task

When outputs are placed via `layout.buildDirectory.file("...")`, changing the project's build directory updates the provider chain automatically per contract. Hard-coded `file("build/...")` will not follow the new location.

### 15.4. Do Not Confuse `inputFile.set(File)` with a Producer Provider

If the consumer writes only:

~~~kotlin
inputFile.set(
    layout.buildDirectory.file("generated/config.txt")
)
~~~

it knows the file path yet **does not know which task creates the file**. With the producer output provider:

~~~kotlin
inputFile.set(
    generator.flatMap { it.outputFile }
)
~~~

Gradle retains provenance to infer the dependency. Dropping down to `File.absolutePath` or strings loses producer metadata.

### 15.5. `FileCollection` and Task Outputs

With multiple producer tasks, wire `ConfigurableFileCollection.from(taskProviders)` or individual output property providers depending on APIs and semantics. Avoid assembling raw file lists and compensating with manual `dependsOn`.

## 16. Lazy Task Configuration vs Task Dependencies: A Logic Check

Consider:

~~~kotlin
val a = tasks.register("a")
val b = tasks.register("b") {
    dependsOn(a)
}
~~~

When running only `help`:

- Gradle **knows** `a` and `b`.
- `b.dependsOn(a)` does not require realizing either immediately.
- Neither `a` nor `b` runs its task action since neither is scheduled.

When running `b`:

- `b` must be realized to build the graph.
- Strong dependency `a` must also be realized and scheduled.
- Task actions run in dependency order unless skipped/up-to-date/failed.

Contrast with:

~~~kotlin
val a = tasks.register("a")
tasks.register("b") {
    mustRunAfter(a)
}
~~~

`mustRunAfter` **does not schedule `a`** when running only `b`. It is an ordering constraint, not a dependency. Never replace `dependsOn` with `mustRunAfter` hoping for greater laziness if `b` actually requires `a`'s output.

## 17. Migrating Plugin `apply` Code

### 17.1. Legacy Eager Plugin Code

~~~kotlin
class BuildPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.tasks.create("verifyApi") {
            // eager
        }
    }
}
~~~

This is a **Kotlin source fragment** requiring Gradle API imports, not a standalone Java 17 program. Applying this across many modules eagerly creates `verifyApi` on every module even during `help`.

### 17.2. Lazy Plugin Registration

~~~kotlin
class BuildPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.tasks.register("verifyApi") {
            group = "verification"
            description = "Checks API when explicitly requested"
            doLast {
                println("VERIFY_API=YES")
            }
        }
    }
}
~~~

This improves task creation, yet to support Configuration Cache and production-grade outputs, take the next step: use a custom typed task with managed input/output properties without capturing `Project` inside the task action.

### 17.3. Plugin Extension with `Property`

A Kotlin/Java Gradle API extension:

~~~kotlin
abstract class ReportExtension {
    abstract val title: Property<String>
}
~~~

and task:

~~~kotlin
@CacheableTask
abstract class ReportTask : DefaultTask() {
    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun runReport() {
        val target = reportFile.get().asFile.toPath()
        Files.createDirectories(target.parent)
        Files.writeString(
            target,
            title.get() + "\n",
            StandardCharsets.UTF_8
        )
    }
}
~~~

These fragments require imports such as `DefaultTask`, `Property`, `Files`, `StandardCharsets`, and annotations. Do not treat them as standalone files without boilerplate.

Plugin `apply` wiring:

~~~kotlin
val ext = project.extensions.create(
    "reportConfig", ReportExtension::class.java
)
ext.title.convention("Summary")

project.tasks.register(
    "report", ReportTask::class.java
) {
    it.title.convention(ext.title)
    it.reportFile.convention(
        project.layout.buildDirectory.file("reports/summary.txt")
    )
}
~~~

This is a Kotlin **plugin class `apply`** snippet; referenced types must be defined in the plugin project. The task action reads only its properties without touching `project`. Consumers can override the extension `title` before the property is finalized.

### 17.4. Never Read Extension Values Immediately Inside `apply`

Anti-pattern:

~~~kotlin
val titleNow = ext.title.get()
project.tasks.register("report") {
    // titleNow is locked to the early value
}
~~~

If a build author later configures `reportConfig { title.set("Custom") }`, `titleNow` was already resolved before the override. Use `task.title.convention(ext.title)` or `set(ext.title)` per contract to preserve the provider chain.

### 17.5. `pluginManager.withPlugin` in the Right Place

To configure `JavaCompile` when the Java plugin is applied:

~~~kotlin
project.pluginManager.withPlugin("java") {
    project.tasks.withType(JavaCompile::class.java)
        .configureEach {
            it.options.encoding = "UTF-8"
        }
}
~~~

This is a plugin source fragment; accessing `Project` inside `apply`/configuration is normal. What causes problems is accessing `Project` inside `@TaskAction` or capturing model objects into serialized task state.

## 18. Configuration Cache: Related to, Yet Distinct from, Lazy Configuration

**Task configuration avoidance** reduces how many tasks are instantiated/configured during an invocation that configures the build.

**Configuration Cache** stores the configuration/task graph result so subsequent invocations can **skip reconfiguration** on a cache hit.

| Mechanism | What It Optimizes | Example |
| --- | --- | --- |
| Task configuration avoidance | Avoids realizing/configuring unneeded tasks | `register`, `named`, `configureEach` |
| Lazy properties | Avoids computing values before needed | `Property`, `Provider.map`/`flatMap` |
| Configuration Cache | Reuses configured graph across runs | `--configuration-cache` |
| Build Cache | Reuses task outputs | `--build-cache` |
| Up-to-date checks | Skips unchanged task actions | `UP-TO-DATE` |
| Daemon | Reuses JVM/JIT/in-memory caches | Gradle Daemon PID |

### 18.1. Lazy Does Not Automatically Mean Configuration Cache Compatible

A lazily registered task whose action calls:

~~~kotlin
tasks.register("badAction") {
    doLast {
        println(project.name)
    }
}
~~~

accesses `Project` inside the task action. Under Configuration Cache, this pattern is restricted. Fix it with a typed `@Input Property<String>` set during configuration and read by the action, or in simple snippets capture a serializable value cleanly (still verify task state).

### 18.2. Configuration Cache Does Not Replace Lazy Tasks

If a build eagerly creates thousands of tasks on a **cache miss**, that first run is still slow. Improving task configuration avoidance speeds up the miss path and reduces model work. Even though Configuration Cache hits skip configuration, migrating eager APIs remains valuable.

### 18.3. Diagnosing Configuration Cache

~~~bash
gradle uppercaseMessage --configuration-cache
gradle uppercaseMessage --configuration-cache
~~~

Observe “configuration cache stored/reused” in the corresponding Gradle version's output. For failures, read the report under `build/reports/configuration-cache` or the path Gradle prints; do not assume identical report paths across every version.

### 18.4. Do Not Mask Issues Indefinitely with Warning Modes

Some Gradle versions offer options to downgrade configuration-cache problems to warnings. Ignoring warnings merely to obtain a “cache hit” is not a complete migration. Fix plugins/tasks using `Provider`/managed state and verify correctness.

### 18.5. Updated Notes for Modern Gradle Releases

Modern Gradle docs highlight that Configuration Cache has specific behavior when serializing dependency configurations, and IDE sync does not automatically benefit from Configuration Cache, whereas task execution delegated by the IDE to Gradle can use it. Do not equate “fast IDE sync” with “Configuration Cache hit”; read docs for your exact Gradle Wrapper version.

## 19. Migration Must Never Trade Away Correctness

### 19.1. Configuration Actions May Never Execute

In an eager build, an author might have used a task configuration action for side effects:

~~~kotlin
tasks.create("collectOutputs") {
    allOutputs.add("build/reports/output.txt")
}
~~~

Migrated to `tasks.register`, the action may **not run** during `help` or any build not requesting that task. If other configuration logic relies on `allOutputs`, behavior breaks.

**Fix:** model shared state explicitly in extensions, providers, or task inputs rather than relying on task configuration side effects.

### 19.2. Never Assume Configuration Order

With lazy APIs, actions may run early, late, or not at all. Never rely on side effects inside `tasks.register("x") { ... }` assuming another task has already been configured.

### 19.3. A Configuration Action Should Mutate Only Its Own Task

Error-prone example:

~~~kotlin
val assembleTask = tasks.named("assemble")

tasks.register("docs") {
    assembleTask.get().dependsOn(this)
}
~~~

When `docs` configures, it forces realization of `assemble` and mutates cross-task state. Replace with:

~~~kotlin
val docs = tasks.register("docs")

tasks.named("assemble") {
    dependsOn(docs)
}
~~~

Also ask whether `assemble` truly ought to depend on `docs` at all. If not, do not wire unnecessary task edges merely to preserve pointless legacy behavior.

### 19.4. Providers Can Be Read Prematurely via String Interpolation

Anti-pattern:

~~~kotlin
val outputProvider =
    layout.buildDirectory.file("generated/output.txt")

println("Output is " + outputProvider.get().asFile)
~~~

Resolving a `Provider` just to log a path during configuration hurts performance/cache inputs and introduces evaluation-order coupling if backed by configuration-time providers. When logging is needed, do it inside a task action or purposeful Gradle APIs instead of regularly forcing values in build logic.

### 19.5. Lazy Does Not Automatically Mean Thread-Safe

If a custom plugin mutates shared collections/variables outside task instances, lazy configuration makes ordering even less predictable. Configuration Cache and parallel execution also impose isolation constraints. Prefer immutable provider chains, declarative task graphs, and shared Build Services when coordinating resources.

## 20. Multi-Project Builds and Configuration Avoidance

In a multi-project layout:

~~~text
root/
├── settings.gradle.kts
├── build-logic/
├── api/
├── service/
└── app/
~~~

A legacy root script:

~~~kotlin
subprojects {
    tasks.withType<JavaCompile>().all {
        options.encoding = "UTF-8"
    }
}
~~~

eagerly configures `JavaCompile` tasks across many modules. It also creates cross-project configuration coupling, working against Isolated Projects and configuration optimization.

### 20.1. Small Incremental Step

First step:

~~~kotlin
subprojects {
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

At least this stops eagerly realizing matching tasks via `all`. Still, root `subprojects` injection maintains cross-project coupling.

### 20.2. Convention Plugins Scale Better

Package rules into a **convention plugin** and apply it in modules needing Java compilation. Inside the plugin per project:

~~~kotlin
pluginManager.withPlugin("java") {
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

The root project no longer reaches into sibling projects' task objects. Depending on your build-logic design, use a precompiled script plugin or binary plugin, ensuring it is applied in the right modules.

### 20.3. Task Configuration Avoidance Is Not Configuration-on-Demand

Gradle also has **configure-on-demand** / Isolated Projects models. `tasks.register` alone does not tell Gradle to configure only `:app` and skip all other subprojects; it avoids eager **task object configuration** where possible. Address multi-project configuration separately with convention plugins, clean build structure, and Configuration Cache / Isolated Projects per your Gradle version.

### 20.4. Included Builds and Composite Builds

Included builds maintain their own settings, buildscripts, and task graphs. A dependency substituted by an included build can trigger tasks inside the included build whenever a consumer needs the artifact. Never assume an included build's tasks “don't run” merely because root `help` doesn't show them; inspect the real task graph.

## 21. Measuring Migration Results

### 21.1. Use `help` to Measure Configuration Work

Gradle documentation recommends `help` as a configuration baseline because it is lightweight and does not ask for application compilation or test tasks.

~~~bash
gradle help --console=plain
~~~

Compare before/after task created/configured counts (when profiling/Build Scan reports them), elapsed time, and logs. Without instrumentation, never invent task counts based solely on wall-clock timing.

### 21.2. Sample Multiple Runs

One measurement is noisy due to Daemon, JIT, Wrapper, and dependency caches. With a Wrapper:

~~~bash
./gradlew --stop

./gradlew help --console=plain
./gradlew help --console=plain
./gradlew help --console=plain
~~~

Observe both cold and warm behavior. To compare migrations, keep Gradle, JDK, and flags identical across repeated trials, and do not stop the Daemon between warm iterations.

### 21.3. Build Scan / Develocity

If authorized to use scans:

~~~bash
./gradlew help --scan
~~~

Gradle/Develocity reports configuration time, task configuration metrics, task graphs, and cache insights depending on tool version. Never upload build scans containing sensitive metadata to public servers without policy approval.

### 21.4. CLI Profiling

~~~bash
./gradlew help --profile
~~~

Gradle writes a profiling report breaking down configuration vs task execution costs. Do not read too much into single-run milliseconds if OS filesystem or network activity fluctuates.

### 21.5. Benchmark the Right Metrics

| Metric | Why It Matters |
| --- | --- |
| Configuration elapsed time | Did avoiding eager tasks reduce time? |
| Tasks created/configured | Did count drop for `help`/unrelated tasks? |
| Requested task graph | Were dependencies/task ordering preserved? |
| Task outcome | Are correctness/up-to-date/cache behaviors intact? |
| Output bytes | Do generated/compiled files satisfy contracts? |
| Configuration Cache reports | Do task actions capture `Project`/unsupported state? |
| Peak memory | Did lazy migration cut allocations/RSS? |
| IDE sync | Does model import see the right tasks/source roots? |
| CI | Do build/test/release artifacts match prior behavior? |

### 21.6. Migration Success Is Not Measured by “Fewest Tasks Run” Alone

Lazy configuration speeds up `help`, yet if `assemble` genuinely needs many tasks, those tasks still must be configured and executed. The goal is **eliminating wasted work**, not stripping out required tasks.

## 22. Phased Migration Approach

### Wave 1 — Snapshot Baseline

Record:

- Gradle Wrapper / JDK versions.
- `gradle help` configuration time.
- `gradle test` and `assemble` task outcomes.
- Artifacts/checksums under fixed inputs.
- Build Scan/profile (if permitted).
- Configuration Cache diagnostics.
- IDE sync and custom plugin behaviors to preserve.

### Wave 2 — Migrate Creation APIs

- `tasks.create` → `tasks.register`.
- Update variable types `Task` → `TaskProvider<Task>` or `TaskProvider<MyTask>`.
- Replace `getByName` → `named`, keeping the provider.
- Eliminate immediate `get()` calls during configuration.

### Wave 3 — Migrate Collection Actions

- `tasks.all` → `tasks.configureEach`.
- `tasks.withType<T>().all` → `tasks.withType<T>().configureEach`.
- Remove eager `withType(T::class.java, Action)` overloads where appropriate.
- Audit predicates and collection iterations for accidental realization.
- Eliminate cross-task mutation inside actions.

### Wave 4 — Move Inputs/Outputs to the Provider API

- Raw `File` fields → `RegularFileProperty` or `DirectoryProperty`.
- Runtime values → `Property<T>` with `@Input`.
- File outputs → `@OutputFile` / `@OutputDirectory`.
- File inputs → `@InputFile`/`@InputFiles` with appropriate `PathSensitivity`.
- Producer output → consumer via `TaskProvider.flatMap`.
- Move I/O and network calls out of configuration where possible.

### Wave 5 — Remove Lifecycle Hacks

- Remove `afterEvaluate` blocks waiting to grab plugin-created tasks.
- Replace `taskGraph.whenReady` mutations with task declarations/Providers.
- Use `pluginManager.withPlugin` for plugin-order-dependent wiring.
- Move root `allprojects`/`subprojects` configuration into convention plugins when scaling.

### Wave 6 — Verify Correctness and Performance

- Run `help` to verify unrelated tasks stay unconfigured.
- Run `test`/`assemble`/`run` and compare outputs.
- Run Gradle TestKit functional tests for reusable plugins.
- Test Configuration Cache.
- Read diagnostics/Build Scan and compare before vs after.
- Merge only when behavior has not drifted unintentionally.

## 23. Groovy DSL Migration

Identical API semantics apply in Gradle Groovy DSL.

### 23.1. Legacy Eager Groovy Sample

~~~groovy
tasks.create('hello') {
    doLast {
        println 'HELLO=YES'
    }
}

tasks.getByName('test') {
    maxHeapSize = '512m'
}

tasks.withType(JavaCompile).all {
    options.encoding = 'UTF-8'
}
~~~

This is a **snippet** for a Java-plugin project (where `test` exists), not a complete project.

### 23.2. Lazy Groovy Equivalent

~~~groovy
def hello = tasks.register('hello') {
    doLast {
        println 'HELLO=YES'
    }
}

tasks.named('test') {
    maxHeapSize = '512m'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

`tasks.register` returns a `TaskProvider`. `tasks.named` and `configureEach` avoid forcing matching tasks to realize immediately.

### 23.3. Groovy API for Typed Tasks

~~~groovy
def generator = tasks.register(
    'generateMessage', GenerateMessage
) {
    message.convention(
        providers.gradleProperty('message')
            .orElse('hello lazy gradle')
    )
    outputFile.convention(
        layout.buildDirectory.file('generated/messages/message.txt')
    )
}

tasks.register('uppercaseMessage', UppercaseMessage) {
    inputFile.set(
        generator.flatMap { it.outputFile }
    )
    outputFile.set(
        layout.buildDirectory.file('generated/messages/upper.txt')
    )
}
~~~

This **fragment** is valid only when typed task classes `GenerateMessage`/`UppercaseMessage` are defined in a plugin or `buildSrc` with the matching input/output property contract; it is **not** a standalone runnable Groovy build script.

### 23.4. Build Logic Is the Source of Truth, Not the IDE

If IDE Gradle import/reload succeeds after migration while CLI `test`/`jar` fails, the migration is not done. The IDE model may display task names even when task dependencies or input file wiring are broken. Always run full Gradle tasks and tests.

## 24. Common Mistakes When Migrating from Eager to Lazy

### Mistake 1. Replacing `create` with `register` Yet Immediately Calling `get`

~~~kotlin
val x = tasks.register("x")
x.get()
~~~

**Fix:** retain the `TaskProvider` and configure/depend through the provider.

### Mistake 2. Leaving `getByName` Inside Plugins

**Fix:** use `named("task")` and `configure { }` or `configureEach`. Unwrap only at justified boundaries.

### Mistake 3. `withType.all` Across Many Projects

**Fix:** `withType<T>().configureEach`; consider moving the rule into a convention plugin.

### Mistake 4. Putting Side Effects Inside Task Configuration

If the action does not run because the task was never realized, global mutable state misses data.

**Fix:** model data in extensions/Providers instead of mutating unrelated objects inside task configuration actions.

### Mistake 5. Mutating Another Task Inside a Task Configuration Action

Ordering becomes unpredictable and can force realization.

**Fix:** configure the target task separately via `tasks.named`.

### Mistake 6. Using `taskGraph.whenReady` to Configure Outputs

Can be too late and breaks Configuration Cache compatibility.

**Fix:** declare output providers at task registration/configuration time.

### Mistake 7. `afterEvaluate` Just to Wait for the Java Plugin

**Fix:** `plugins { java }` with `tasks.named`, or `pluginManager.withPlugin("java")`.

### Mistake 8. `tasks.named` on a Non-Existent Task

`named` requires the task to be registered already; it does not create tasks.

**Fix:** apply the right plugin or register the task before configuring its provider; use plugin callbacks when registration order varies.

### Mistake 9. Confusing Registered Tasks with Executed Tasks

Seeing a task in `gradle tasks` does not mean `doLast` ran.

**Fix:** verify task paths, outcomes, and action outputs.

### Mistake 10. Using `mustRunAfter` Instead of `dependsOn`

Ordering does not schedule the producer.

**Fix:** use `dependsOn` or output-provider wiring for real dependencies.

### Mistake 11. Consumer Reading a Hard-Coded Build Path

Fails to follow build-directory changes and lacks an implicit task dependency.

**Fix:** `inputFile.set(producer.flatMap { it.outputFile })`.

### Mistake 12. Properties Missing `@Input`/`@Output`

Gradle cannot track changed files/values, leading to wrong skips/cache hits.

**Fix:** declare managed properties with full annotations.

### Mistake 13. Calling `Property.get()` Too Early

Extension/provider values get read before build authors can override them.

**Fix:** use `convention(ext.value)`/`set(ext.value)` and avoid unnecessary top-level `get()`.

### Mistake 14. Treating `convention` as a Hard Override

`convention` only supplies a default; explicit `set` overrides it.

**Fix:** clarify the contract: defaults use `convention`; mandatory overrides use `set` and validation.

### Mistake 15. `@TaskAction` Reading `project.version` Directly

Violates isolation and Configuration Cache rules.

**Fix:** wire an `@Input Property<String>` during configuration.

### Mistake 16. Output Depends on Current Time/Network While Marked `@CacheableTask`

Causes false cache hits and non-reproducible outputs.

**Fix:** declare all inputs or disable caching for side effects/nondeterminism.

### Mistake 17. Forgetting to Copy Generated Resources into Java Runtime Classpath

`run` fails with “resource not found.”

**Fix:** `processResources.from(producer output provider)` and check `build/resources/main`.

### Mistake 18. Running `java -cp` with Only Classes and No Resources

**Fix:** use Gradle `run` or include both `build/classes/java/main` and `build/resources/main` on the classpath.

### Mistake 19. Observing Configuration Markers While Configuration Cache Is On

Missing configuration markers on a cache hit invite wrong conclusions.

**Fix:** disable Configuration Cache when testing task realization specifically, or inspect configuration cache logs.

### Mistake 20. Benchmarking Only One Cold Invocation

JIT, daemon startup, and dependency caches skew migration measurements.

**Fix:** measure multiple warm and cold iterations under identical conditions.

### Mistake 21. Using `--rerun-tasks` to Measure Configuration Time

`--rerun-tasks` forces task actions, mixing execution cost into configuration benchmarks.

**Fix:** use `help`/profiling and equivalent comparisons.

### Mistake 22. Using `--dry-run` to Prove Output Correctness

Dry-run does not execute actions.

**Fix:** run the real task and assert output bytes.

### Mistake 23. Switching to `register` While Still Eagerly Resolving Dependencies

~~~kotlin
val jars = configurations.runtimeClasspath.get().files
~~~

reading configuration files at the top level can force resolution.

**Fix:** pass `FileCollection`/`Provider` into annotated task inputs so resolution happens only when needed.

### Mistake 24. Build Logic Depending on Task Configuration Order

Task B configuring before A vs after A yields different output.

**Fix:** rely on dependencies and the Provider model rather than mutable global lists.

### Mistake 25. Using `tasks.configureEach` to Mutate Every Task Unconditionally

Though lazy, the action still runs whenever any task is realized, adding cost and skewing plugin tasks.

**Fix:** configure only matching types/tasks and avoid expensive per-task work.

### Mistake 26. Merging Everything into One Task to Reduce Configuration

Sacrifices incremental builds, caching, and diagnostics.

**Fix:** granular typed tasks + lazy registration.

### Mistake 27. Skipping Task Migration Because Configuration Cache Passes

Cache misses still incur configuration cost, and IDE import behaves separately.

**Fix:** improve both the lazy task model and Configuration Cache compatibility.

### Mistake 28. Confusing Build Cache with Configuration Cache

`FROM-CACHE` is output reuse; a configuration cache hit is graph reuse.

**Fix:** inspect the respective Gradle lifecycle/report.

### Mistake 29. Skipping Gradle Version Compatibility Checks

Older Gradle releases/plugins have different APIs and may use deprecated conventions.

**Fix:** pin the Wrapper, read the target's upgrade guide, migrate incrementally, and run TestKit.

### Mistake 30. Cross-Project Mutation in Root `subprojects`

Introduces evaluation-order coupling and blocks Isolated Projects performance.

**Fix:** apply convention plugins per module.

### Mistake 31. Assuming Every Task Must Log When Registered

If a task is unrealized, its configuration action does not execute.

**Fix:** instrument the right phase and use Build Scan/profiling.

### Mistake 32. Performing Network Calls Inside `Provider.map` Lambdas

Provider transforms should express pure value derivation without uncontrolled side effects.

**Fix:** use `ValueSource` or `TaskAction` with proper input modeling and security policy.

## 25. Practice Exercises with Answers

### Exercise 1. How do `create` and `register` differ?

**Answer:** `create` eagerly instantiates and configures the `Task`; `register` returns a `TaskProvider`, deferring task object creation until needed.

### Exercise 2. Does `named` return a task instance?

**Answer:** No. `tasks.named("x")` returns `TaskProvider<Task>`; calling `get()` retrieves the instance.

### Exercise 3. Why is `named().get()` during configuration still eager?

**Answer:** `get()` forces the task object to be created and configured immediately.

### Exercise 4. What replaces `withType.all`?

**Answer:** `tasks.withType<T>().configureEach { ... }`.

### Exercise 5. Does a registered task run `doLast` during `help`?

**Answer:** No, unless scheduled via special task relationships or plugin behavior.

### Exercise 6. How do you pass a producer `TaskProvider` to `dependsOn`?

**Answer:**

~~~kotlin
val producer = tasks.register("producer")
tasks.register("consumer") {
    dependsOn(producer)
}
~~~

No `producer.get()` is needed.

### Exercise 7. Does `mustRunAfter` automatically schedule the producer?

**Answer:** No; it only orders them if both tasks are already scheduled.

### Exercise 8. What markers does the lab print when invoking `lazyProbe`?

**Answer:**

~~~text
PROBE_CONFIGURATION=YES
PROBE_EXECUTION=YES
~~~

Both lines appear in order when the task is configured and executed.

### Exercise 9. Why doesn't `help` print `PROBE_CONFIGURATION`?

**Answer:** `lazyProbe` is only registered and does not need to be realized for `help` in this minimal lab.

### Exercise 10. Does `uppercaseMessage` require manual `dependsOn`?

**Answer:** No. `inputFile.set(generator.flatMap { it.outputFile })` lets Gradle infer the producer task dependency.

### Exercise 11. What file does `UppercaseMessage` write?

**Answer:** `build/generated/messages/upper.txt` containing `HELLO LAZY GRADLE` and a trailing newline.

### Exercise 12. Expected stdout from `gradle run --quiet`?

**Answer:**

~~~text
JAVA_APP=hello lazy gradle
~~~

### Exercise 13. Expected stdout from standalone Java 17?

**Answer:**

~~~text
STANDALONE=HELLO LAZY GRADLE
~~~

### Exercise 14. When should a `Provider` property be read?

**Answer:** As late as semantics allow; declare task inputs/outputs via providers and read inside the task action when needed.

### Exercise 15. How do `convention` and `set` differ?

**Answer:** `convention` provides a default; `set` assigns an explicit value/provider and overrides the convention.

### Exercise 16. `map` vs `flatMap`?

**Answer:** `map` transforms `T → U`; `flatMap` transforms `T → Provider<U>` and flattens the provider chain.

### Exercise 17. Does a plain file path string preserve producer identity?

**Answer:** Not reliably; a task output `Provider` carries task dependency provenance cleanly.

### Exercise 18. Is `afterEvaluate` required to configure `compileJava`?

**Answer:** No if the Java plugin already registered the task; use `tasks.named<JavaCompile>("compileJava")`.

### Exercise 19. What if the Java plugin is applied later?

**Answer:** Use `pluginManager.withPlugin("java")` combined with `configureEach`.

### Exercise 20. Is Configuration Cache the same as task configuration avoidance?

**Answer:** No. One caches the configured graph across invocations; the other avoids realizing unneeded tasks during configuration.

### Exercise 21. Is a lazy task guaranteed to be Configuration Cache compatible?

**Answer:** Not if its action still uses unsupported `Project` references or external mutable objects.

### Exercise 22. Is `Provider.get()` inside `@TaskAction` an error?

**Answer:** No, provided the property is a declared input read during execution; mistakes stem from reading too early or using hidden inputs.

### Exercise 23. Does `--dry-run` produce output files?

**Answer:** No task actions run; use it to inspect the graph, not output correctness.

### Exercise 24. Migrate root `subprojects` or adopt convention plugins?

**Answer:** `configureEach` is a quick first step; long-term, apply convention plugins to the right subprojects to reduce cross-project coupling.

### Exercise 25. How do you measure migration success?

**Answer:** Compare tasks realized/configured during `help`, configuration elapsed time, output correctness, requested task graph, TestKit/CI, Configuration Cache compatibility, and peak memory—never from a single run.

## 26. Code Review Checklist for Migration

| Question | Passing Criteria |
| --- | --- |
| Task creation | `tasks.register` replaces eager `create` wherever possible |
| Lookup by name | `tasks.named`; no unnecessary `get()` unwrapping |
| Collection actions | `configureEach` replaces `all`/eager `withType` actions |
| Task identity | `Provider` retained across call sites |
| Task relationships | `dependsOn`/`finalizedBy`/`mustRunAfter` use `Provider` with right semantics |
| Side effects | No mutating unrelated tasks/global state inside configuration actions |
| Values | `Provider`/`Property` chains, minimal eager `get()` |
| Inputs | `@Input`/`@InputFile`/`@InputFiles` complete |
| Outputs | `@OutputFile`/`@OutputDirectory` and managed output paths |
| File wiring | `producer.flatMap(outputProperty)` → `consumer.inputProperty` |
| Build directory | `layout.buildDirectory`, no hard-coded `build/...` inside actions |
| Plugin ordering | No `afterEvaluate` abuse; `withPlugin` when needed |
| Configuration Cache | Task actions capture no `Project`/unsupported state |
| Build Cache | Cacheable tasks are deterministic with declared inputs/outputs |
| Multi-project | Convention plugins replace root cross-project mutation at scale |
| Testing | `help`/`test`/`assemble`/`run` and correctness tests pass |
| Performance | Warm/cold comparisons, task realization counts, profiling |
| Java 17 | Toolchain/release target and runnable output verified |
| CI parity | Wrapper, JDK, artifacts, and task graph accurate |
| Upgrade safety | Read Gradle upgrade guide and plugin compatibility matrix |

**Conclusion:** Migrating from eager configuration APIs to **lazy configuration** is more than swapping `create` for `register`. Retain `TaskProvider`, avoid premature `getByName`/`Provider.get()` calls, replace `all` with `configureEach`, move values and files onto the **Provider/Property API**, and wire producer outputs to consumer inputs. This lets Gradle skip instantiating/configuring unneeded tasks while preserving task dependencies, incremental builds, and output correctness. Combine `help` measurements, functional tests, Configuration Cache diagnostics, and CI parity so the migration is both **fast** and **correct**.

## 27. Official References

- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — `register`, `named`, `configureEach`, eager→lazy table, migration pitfalls.
- [Gradle — Configuring Tasks Lazily](https://docs.gradle.org/current/userguide/lazy_configuration.html) — Provider/Property APIs, `map`/`flatMap`, task output wiring, implicit dependencies.
- [Gradle — Provider API](https://docs.gradle.org/current/userguide/properties_providers.html) — managed properties/Provider evaluation, `set`/`convention`/`map`.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — custom typed tasks, inputs/outputs/annotations.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html) — task properties, execution-time `Project` access, lazy task inputs.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html) — initialization/configuration/execution.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — task graph reuse, isolated task state, troubleshooting.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — output reuse, cacheability, and keys.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html) — convention plugins, multi-project best practices.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html) — functional testing for plugins/build logic.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — Java `run` task and classpath.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — Java 17 project compiler/runtime configuration.
- [Gradle Javadoc — TaskContainer](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskContainer.html) — `register`/`create`/`named`/`getByName` semantics.
- [Gradle Javadoc — TaskProvider](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskProvider.html) — lazy task reference.
- [Gradle Javadoc — Provider](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html) — `map`/`flatMap`/`zip`/`get`/`orElse`.
- [Oracle Java SE 17 — javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html) — `--release 17` and compilation.
