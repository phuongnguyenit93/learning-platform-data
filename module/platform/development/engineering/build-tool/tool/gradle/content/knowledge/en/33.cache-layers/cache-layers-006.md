# Using Provider, ValueSource, and Build Service for Their Intended Purposes in Gradle

In a large Gradle build, values used to configure work can come from `gradle.properties`, environment variables, configuration files, outputs of another task, system command results, or shared services such as HTTP clients/database connections. Reading everything eagerly inside `build.gradle.kts` with `System.getenv(...)`, `file(...).readText()`, and `project.tasks.getByName(...)` easily creates slow builds, breaks Configuration Cache reuse, drops task dependencies, or introduces unsafe state into task outputs.

Gradle provides three related tools that **do not substitute for one another**:

- **`Provider<T>` and `Property<T>`**: model **values computed/configured on demand**, capable of wiring one task's output to another task's input while avoiding eager reads.
- **`ValueSource<T, P>`**: models an **external information source** with fingerprinting rules for Configuration Cache; suited when built-in providers are insufficient, especially when external values must drive **build configuration**.
- **`BuildService<P>`**: an object **sharing resources/state within a single Gradle build**, with a Gradle-managed lifecycle and optional concurrency limits across tasks; not an output store across build invocations.

This lesson belongs to **Cache layers** in *Build Tool Gradle* and focuses on **"Using Provider, ValueSource, and Build Service for their intended purposes."** You will learn how they affect Configuration Cache, Build Cache, and up-to-date checks; understand why `get()` should not be called indiscriminately; write a **complete Gradle Kotlin DSL + Java 17 example** using all three APIs; experiment with changing Gradle properties and environment variables while observing cache hits/misses and task logs; design service concurrency; avoid leaking unstable data into caches; and test and diagnose errors.

## 1. Map of "cache layers" before choosing an API

Gradle has multiple mechanisms to avoid redoing work:

| Mechanism | What does it cache? | Real-world signal | Related APIs in this lesson |
| --- | --- | --- | --- |
| **Configuration Cache** | Configuration phase result: task graph, configured task state, and dependency info | `Configuration cache entry stored/reused` or invalidation reason | `Provider` lazy wiring, `ValueSource` config-input tracking, `BuildService` references/parameters |
| **Build Cache** | Outputs of cache-eligible tasks/artifact transforms | Task `FROM-CACHE` | `@Input`, `@OutputFile`, `@CacheableTask`, task output providers |
| **Up-to-date checks** | Local task input/output fingerprints from the previous build | Task `UP-TO-DATE` | Declared task inputs/outputs and dependency provenance |
| **Incremental task action** | Processes only changed parts instead of all inputs | Task may still be `EXECUTED` | `InputChanges` and incremental annotations |
| **Dependency resolution cache** | Metadata/artifacts or dependency resolution results per Gradle rules | Downloads/resolution reused | `Configuration`, repository/dependency metadata, not `BuildService` |

**A Provider is not a new cache. A ValueSource is not a remote Build Cache. A BuildService does not keep a Java object "alive forever" after a Gradle invocation finishes.**

They primarily help Gradle **obtain the right information so existing caches work safely**. Using the right API can yield Configuration Cache hits, yet does not guarantee every task will be `UP-TO-DATE` or `FROM-CACHE`.

Per Gradle 9.x documentation, Configuration Cache remains separate from Build Cache: configuration can be reused while a task action still runs because an input changed, or task outputs can be restored from Build Cache after configuration was not reused.

## 2. The 10-second selection rule

| Question | What to use? | Why? |
| --- | --- | --- |
| "Read `-Precipient=Team` and pass to a task" | `providers.gradleProperty("recipient")` + task `Property<String>` | Gradle already has a built-in provider; no `ValueSource` code needed |
| "Read an env var" | `providers.environmentVariable("CI")` | Built-in API exists; no need for `System.getenv` in scripts |
| "Read text configuration file content" | `providers.fileContents(...).asText` | Value has source semantics and wires lazily into tasks |
| "Feed task A's output file to task B" | `TaskProvider.flatMap { it.outputFile }` | Preserves **task dependency provenance** |
| "Decide task set from a CLI result/complex env parsing" | Custom `ValueSource`, calling `get()` during configuration when truly needed | Gradle tracks the external source value to decide Configuration Cache reuse |
| "Share a connection/client/cache across tasks in one build" | `BuildService` | Gradle-managed service with concurrency caps and lifecycle |
| "Run only one task against a license server at a time" | `BuildService` + `maxParallelUsages.set(1)` | Gradle scheduler caps **tasks declared as using the service** |
| "Cache generated files and share across CI machines" | `@CacheableTask` + Build Cache; accurate input/output declarations | `BuildService` state is not an output cache |
| "Observe every task completion with Configuration Cache on" | Build Service + `BuildEventsListenerRegistry.onTaskCompletion` | Traditional configuration build listeners may not re-run on cache hits |

## 3. Provider and Property: read on demand, not as early as possible

Gradle uses two interfaces:

- `Provider<T>`: represents a **read-only** value; can be queried via `get()`/`orNull`/`isPresent`, transformed via `map`, chained via `flatMap`, or defaulted via `orElse`.
- `Property<T>`: **configurable**; extends `Provider<T>`, adding `set(value)`, `set(provider)`, and `convention(value/provider)`.

Example:

~~~kotlin
val recipient: Provider<String> =
    providers.gradleProperty("recipient").orElse("Gradle")

val message: Provider<String> =
    recipient.map { name -> "Hello, " + name + "!" }
~~~

**This is a Kotlin DSL snippet**, usable inside a Gradle project, creating no task/output on its own. `recipient` describes where the value comes from; `message` is another provider derived from it.

`Property` typically appears inside a custom task:

~~~kotlin
abstract class PrintMessage : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @TaskAction
    fun printMessage() {
        println(message.get())
    }
}

tasks.register<PrintMessage>("printMessage") {
    message.set(
        providers.gradleProperty("recipient")
            .orElse("Gradle")
            .map { "Hello, " + it + "!" }
    )
}
~~~

This snippet needs imports for `DefaultTask`, `Property`, `Input`, and `TaskAction` (or corresponding Kotlin DSL default imports). This is how a provider is wired **to a task input property**. Inside the executing action, `message.get()` is normal because that is when the task consumes its declared input.

### `set` vs. `convention`

~~~kotlin
message.convention("Hello, World!")
message.set(providers.gradleProperty("message"))
~~~

- `convention` sets a default value, typically overridable by later configuration.
- `set` specifies an explicit value/provider, overriding the default convention.
- `finalizeValue()` locks the value immediately, `finalizeValueOnRead()` locks on first read, and `disallowChanges()` prevents subsequent modifications per the API contract.

**Do not call `finalizeValue()` early just to make a build "stable"**: it can force the provider to evaluate before another plugin finishes configuring it. Use finalization only when you understand property ownership and lifecycle.

## 4. `map`, `flatMap`, `zip`, and `orElse`

| Method | Input/output | Common scenario |
| --- | --- | --- |
| `map { transform }` | `Provider<A> -> Provider<B>` | Format name/version strings, parse text to numbers |
| `flatMap { providerB }` | `Provider<A> -> Provider<B>` when transform returns a **Provider** | Extract output property from a `TaskProvider` or model provider |
| `zip(other) { a, b -> ... }` | Combines two providers | Build a string/config depending on two sources |
| `orElse(value/provider)` | Provider with fallback when absent | Safe defaults for optional Gradle/env properties |
| `get()` | Forces retrieval of current value | Inside task actions or truly needed configuration decisions |
| `orNull`/`isPresent` | Checks absence | Only when branching is needed; reading at config time can still create a config input |

`map` example:

~~~kotlin
val rawVersion = providers.gradleProperty("libVersion")
    .orElse("1.0.0")

val majorVersion = rawVersion.map { it.substringBefore(".") }
~~~

`flatMap` fits task outputs:

~~~kotlin
// Project already has Java plugin and jar task.
val builtJar = tasks.named<Jar>("jar")

tasks.register<Copy>("copyJar") {
    from(builtJar.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("distribution"))
}
~~~

`archiveFile` is the `RegularFileProperty` of the `Jar` task. Wiring the `Provider` preserves **which task produces the file**, allowing Gradle to infer the task dependency. Unwrapping too early to `archiveFile.get().asFile` or hardcoding `"build/libs/foo.jar"` can lose provenance.

`zip` combines two providers; model syntax:

~~~kotlin
val first = providers.gradleProperty("first").orElse("Ada")
val last = providers.gradleProperty("last").orElse("Lovelace")

val fullName = first.zip(last) { f, l -> f + " " + l }
~~~

The key idea is **describing the computation chain** instead of reading both and constructing a `String` eagerly during configuration.

## 5. Common mistake: unconditionally calling `get()` in the configuration phase

Snippet to **avoid overusing**:

~~~kotlin
val endpoint = providers.environmentVariable("API_ENDPOINT")
    .orElse("http://localhost")
    .get()

tasks.register("someTask") {
    // Value was already read eagerly and frozen into a String.
}
~~~

Reading an env var at configuration time turns it into a **Configuration Cache input**. Changing `endpoint` forces Gradle to **reconfigure** even if only one task needs the value at runtime. Worse, an expensive file/process/network read at configuration time slows down every invocation, even when running tasks that do not need that source.

Better approach:

~~~kotlin
abstract class UseEndpoint : DefaultTask() {
    @get:Input
    abstract val endpoint: Property<String>

    @TaskAction
    fun use() {
        println("Endpoint: " + endpoint.get())
    }
}

tasks.register<UseEndpoint>("useEndpoint") {
    endpoint.set(
        providers.environmentVariable("API_ENDPOINT")
            .orElse("http://localhost")
    )
}
~~~

This is a **task type snippet**; running standalone requires the corresponding imports and project setup. The provider is passed into the task input; with Configuration Cache, Gradle can preserve the computation and evaluate it when the task needs it rather than reconfiguring the whole build whenever the value changes.

**Intentional exception:** if an env var **determines which tasks are registered, which plugins are applied, or which dependency repositories are selected**, you must know it during configuration. Calling `get()` can then be justified, provided you track the value with Gradle APIs and avoid overly expensive computations.

### "Provider = never evaluated during configuration" is false

Configuration Cache may **serialize a provider by value or by computation** depending on its source and usage. A provider can still be read when Gradle stores the task graph into Configuration Cache. Treat `Provider` as a **model for deferred values & dependencies**, not a promise that all computation is delayed strictly until `@TaskAction`.

Sources: [Gradle Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html), [Provider API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html).

## 6. Use built-in providers before writing a custom ValueSource

Gradle already provides APIs by data source:

~~~kotlin
val name = providers.gradleProperty("recipient")
    .orElse("Gradle")

val isCi = providers.environmentVariable("CI")
    .map { it.equals("true", ignoreCase = true) }
    .orElse(false)

val javaHome = providers.systemProperty("java.home")

val configText = providers.fileContents(
    layout.projectDirectory.file("config/channel.txt")
).asText
~~~

These four snippets are **illustrative fragments**; `config/channel.txt` does not exist unless created, and do not force `configText.get()` if the file is missing.

Common sources:

| API | What does it read? | Notes |
| --- | --- | --- |
| `providers.gradleProperty("x")` | Gradle project property `-Px=...` or other Gradle-managed sources | Prefer when the variable is an optional build policy |
| `providers.environmentVariable("X")` | A single env variable | Eliminates calling `System.getenv` in buildscripts |
| `providers.environmentVariablesPrefixedBy("CI_")` | Map of env vars matching prefix | Useful when key names vary |
| `providers.systemProperty("x")` | Java system property `-Dx=...` | Distinct from Gradle project property |
| `providers.systemPropertiesPrefixedBy("foo.")` | Map of system properties matching prefix | Tracks additions/removals matching prefix |
| `providers.fileContents(file).asText` | Text file content | Can chain `.map` to parse |
| `providers.exec { ... }` | Output of a command (when appropriate) | Weigh cost, output/exit semantics, and Configuration Cache |
| `providers.of(MyValueSource::class) { ... }` | Custom source | Use when source/normalization is more complex than built-in providers |

**Do not create a custom `ValueSource` for every `-Pfoo`**. That adds extra API classes and maintenance overhead. Start with built-in Providers and task properties.

### `providers.exec` vs. `ExecOperations`

When a task needs to run a command to generate outputs, use a **task action** with injected `ExecOperations` or a Gradle-supported task type, declaring inputs/outputs so task caching works properly. `providers.exec` or a `ValueSource` using `ExecOperations` is suited when you need a command's value as a **configuration input**, such as checking a Git revision/version. Never launch arbitrary shell commands during every configuration merely because a `ProcessBuilder` one-liner seems convenient.

## 7. What problem does ValueSource solve?

A `ValueSource<T, P>` is an abstraction for data originating outside the Gradle model. It is used when you need to:

- Read/normalize multiple env/system properties under custom rules.
- Invoke a fast CLI tool to retrieve a version/commit ID driving configuration decisions.
- Parse a custom-format file where `providers.fileContents(...).asText.map(...)` is awkward.
- Have **Configuration Cache track the processed value**, rather than necessarily every raw input to the computation.

Gradle treats the value **returned from `obtain()`** as the key element:

~~~text
External state
  - file / env / system property / short CLI
          |
          v
      ValueSource.obtain()
          |
          v
      normalized returned value
          |
   queried during configuration?
     yes                    no
      |                      |
      v                      v
Config Cache input         Provider can be wired
(recompute on builds)      to task input lazily
~~~

When a `ValueSource` is queried in the **configuration phase**, Gradle checks the **resulting value** on subsequent builds: `obtain()` is called again to verify whether the Configuration Cache entry remains valid. If the result matches, the entry can be reused even if raw external state changed; if it differs, the entry is invalidated. This **differs** from certain built-in environment/file providers used directly at configuration time.

**Keep `obtain()` fast, deterministic, and side-effect-free.** It may re-run on every invocation to validate the config cache, even invocations that do not run the task action. If `obtain()` calls a slow network service every time, you forfeit most Configuration Cache gains.

Source: [Configuration Cache Requirements — Value Sources](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html#config_cache:requirements:external_processes).

## 8. Proper ValueSource declaration template

Kotlin DSL:

~~~kotlin
import org.gradle.api.provider.ValueSource
import org.gradle.api.provider.ValueSourceParameters

abstract class NormalizedChannelSource :
    ValueSource<String, ValueSourceParameters.None> {

    override fun obtain(): String {
        val raw = System.getenv("DEMO_CHANNEL")
            ?.trim()
            ?.lowercase()

        return when (raw) {
            "prod", "production" -> "production"
            else -> "development"
        }
    }
}
~~~

This is a **complete class**, usable inside a Gradle Kotlin DSL script on a compatible Gradle version. `ValueSourceParameters.None` is used because no parameters from the Gradle model are needed; the source actively reads and normalizes an env var.

Registering the Provider:

~~~kotlin
val channelProvider =
    providers.of(NormalizedChannelSource::class) {}
~~~

Reading the value:

~~~kotlin
val selectedChannel = channelProvider.get()
~~~

When `get()` runs during buildscript configuration, Gradle tracks the **normalized value**. For example:

| Raw `DEMO_CHANNEL` | `obtain()` returns | Meaning for Configuration Cache |
| --- | --- | --- |
| Unset | `development` | Initial baseline |
| `dev` | `development` | Raw changed, yet normalized value unchanged |
| `prod` | `production` | Normalized value changed => configuration must recompute |
| `production` | `production` | Can reuse after `prod` if other config inputs are unchanged |
| `PROD` | `production` | Case normalized |

**Do not conclude "a ValueSource reading env directly is Configuration Cache unsafe."** Gradle explicitly documents calling `System.getenv` **inside `obtain()`**: raw env accesses are not tracked individually by automatic detection; the returned value serves as the config input when the source is queried at configuration time.

However, this is only safe when **the returned value genuinely reflects every external state change that could alter configuration**. If `obtain()` returns a constant while build policy silently changes with external state, cache reuse becomes wrong.

## 9. Parameterized ValueSource: receiving Gradle configuration in a managed way

When the source needs parameters:

~~~kotlin
import org.gradle.api.provider.Property
import org.gradle.api.provider.ValueSource
import org.gradle.api.provider.ValueSourceParameters

abstract class EnvValueSource :
    ValueSource<String, EnvValueSource.Parameters> {

    interface Parameters : ValueSourceParameters {
        val key: Property<String>
    }

    override fun obtain(): String {
        val keyName = parameters.key.get()
        return System.getenv(keyName)?.trim().orEmpty()
    }
}

val sourceProvider = providers.of(EnvValueSource::class) {
    parameters {
        key.set("DEMO_CHANNEL")
    }
}
~~~

**This is a complete snippet showing how to declare a parameterized ValueSource**, though it creates no task; if you only read one env var, `providers.environmentVariable("DEMO_CHANNEL")` is far simpler. Use the parameterized pattern when the source logic is complex or needs a reusable implementation.

API points:

- Parameters are typically managed `Property<T>`, `RegularFileProperty`, collections, or appropriate nested models.
- Parameters are isolated/snapshotted by Gradle before `obtain()` runs; never pass a reference to a mutable singleton into a `ValueSource`.
- **Never implement `getParameters()` manually**; Gradle generates the implementation.
- Values returned by `obtain()` should be effectively immutable and serializable/stable per requirements.
- Specify `ValueSourceParameters.None` when no parameters are needed.
- Per Gradle docs, Gradle synchronizes calls to `obtain()` on the same `ValueSource` instance; that does not promise every external global system is thread-safe.
- For process execution, `ExecOperations` can be injected into a `ValueSource` implementation via Gradle-supported service injection; do not arbitrarily inject arbitrary Gradle services into `ValueSource` parameters.

### Why not use ValueSource as a "disguised Task"?

`ValueSource` has no task input/output model or task outcome semantics like `DefaultTask`/`@OutputFile`. It is suited for computing **a value** guiding build configuration, not for building a ZIP/JAR/large generated source tree. Those outputs belong to **tasks** with inputs/outputs; `Provider` then delivers them to consumers.

## 10. What is a Build Service used for?

A `BuildService<P>` holds state or resources shared within **a single Gradle build invocation**:

- A network client/session reused across tasks.
- A database/test server that needs clean start and stop lifecycles.
- A counter or in-memory cache of data **that does not alter task outputs without modeled inputs**.
- A shared concurrency quota limiting tasks hitting a rate-limited/licensed API.
- A Configuration Cache-compatible listener receiving task completion events.

Gradle registers the service via:

~~~kotlin
val serviceProvider =
    gradle.sharedServices.registerIfAbsent(
        "mySharedService",
        MySharedService::class
    ) {
        maxParallelUsages.set(1)
    }
~~~

**This snippet requires `MySharedService` to be declared.** `registerIfAbsent` normally **only registers** the service without instantiating it immediately. The service is created when a task uses it. If no task uses it, the service may never be instantiated.

`maxParallelUsages.set(1)` limits **how many tasks declared as using the service Gradle schedules concurrently**. It does not order tasks by name, does not replace `dependsOn`, does not block processes outside Gradle, and does not guarantee thread safety if a single task spawns multiple threads calling the client simultaneously.

## 11. BuildService lifecycle and scope

Model:

~~~text
Gradle build start
      |
      v
BuildServiceRegistry.registerIfAbsent(...)
      | provider exists; service may not exist yet
      |
      v
Task first uses service
      | Gradle constructs service
      |
      v
Tasks use instance / concurrency guard
      |
      v
AutoCloseable.close() when instance discarded
      |
      v
End of invocation
~~~

**A service instance is not persistent cache data.** With Configuration Cache enabled:

- Gradle **serializes `BuildService` parameters**, not the live service instance itself for resumption on a later build.
- The service can be **recreated** at execution time or on a cache hit run.
- Per Gradle docs, a service obtained during configuration time can even be destroyed/recreated within the same invocation, so avoid relying on service instance identity or counter state as fixed configuration data.
- Gradle makes a special case for `OperationCompletionListener` registered via the build events listener API.
- `AutoCloseable.close()` releases resources; do not assume `close()` executes immediately at the exact instant the last task finishes.

`BuildService` is **scoped to a build, not machine-wide/global**. Separate Gradle invocations, composite included builds, or CI jobs cannot share one Java service instance as a mutual lock. If multiple builds hit a shared repository/database/file, use locking/transactions/leases at the external system or orchestrator level.

## 12. Two ways for a Task to use a BuildService

### Approach A — `@ServiceReference`, wired automatically by Gradle

Declare in the custom task class:

~~~kotlin
@get:ServiceReference("consoleAudit")
abstract val auditService: Property<ConsoleAuditService>
~~~

Gradle locates the matching service by **type** and the name `consoleAudit` when specified on the annotation. You do not need to manually set the provider or call `usesService` on each task when matching is unambiguous. This also informs Gradle that the task uses the service so `maxParallelUsages` applies.

**Do not annotate a service property with `@Input`**: a `BuildService` instance is **not** a portable task input value. Supported annotations for task services are `@ServiceReference` or `@Internal` per official guidance.

### Approach B — `@Internal`, wiring the provider and `usesService`

In the task class:

~~~kotlin
@get:Internal
abstract val auditService: Property<ConsoleAuditService>
~~~

When registering the task:

~~~kotlin
tasks.register<AuditTask>("auditOne") {
    auditService.set(serviceProvider)
    usesService(serviceProvider)
}
~~~

**Both** are required when using `@Internal`:

1. `auditService.set(serviceProvider)` so the task receives the instance at execution time.
2. `usesService(serviceProvider)` so the Gradle scheduler knows the task uses the service and enforces concurrency quotas.

If you forget `usesService`, the task can still resolve the service provider, yet `maxParallelUsages` is **not guaranteed to apply to that task**. If multiple services share the same type, an unnamed `@ServiceReference` can be ambiguous; specify the name or set the provider explicitly.

Source: [Gradle Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html).

## 13. Complete example: Provider + ValueSource + BuildService + Java 17

This example creates a small Gradle `application` with **two independent flows**:

1. **Build data flow**: Gradle project property `recipient` is read via a built-in Provider; `DEMO_CHANNEL` is normalized via a custom `ValueSource`. Both become `@Input`s of a cacheable task producing `greeting.txt`; `processResources` consumes the output via `TaskProvider`; Java 17 reads the resource from the classpath.
2. **Shared resource flow**: two audit tasks share a `BuildService` named `consoleAudit` to print console logs; the service has `maxParallelUsages=1`. Audit tasks produce no persistent artifacts so they are not given fake outputs/caching.

This lets you measure the difference: **Configuration Cache** stores configuration/`ValueSource` results, **Build Cache/up-to-date** optimizes generated files, and **BuildService** shares runtime state/concurrency during task execution.

### 13.1. Requirements

- Gradle Wrapper **9.x** or a version compatible with `ServiceReference`, `ValueSource`, Kotlin DSL, and Configuration Cache APIs.
- JDK 17 toolchain available or properly provisioned per Gradle setup.
- No third-party libraries, Maven Central, or credentials required.
- CLI/shell: Bash examples for Linux/macOS, PowerShell for Windows.

### 13.2. Directory tree

~~~text
provider-service-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/app/Main.java
~~~

The Gradle Wrapper must consist of valid wrapper files generated by an appropriate Gradle installation. Never copy or hand-craft `gradle-wrapper.jar`.

### 13.3. `settings.gradle.kts` — complete

~~~kotlin
rootProject.name = "provider-service-demo"
~~~

### 13.4. `build.gradle.kts` — complete file

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.provider.ValueSource
import org.gradle.api.provider.ValueSourceParameters
import org.gradle.api.services.BuildService
import org.gradle.api.services.BuildServiceParameters
import org.gradle.api.services.ServiceReference
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.language.jvm.tasks.ProcessResources

plugins {
    application
}

// A. Provider: task inputs lazily sourced from a Gradle property.
val recipientProvider =
    providers.gradleProperty("recipient").orElse("Gradle")

// B. ValueSource: normalized external state used at configuration time.
abstract class DemoChannelSource :
    ValueSource<String, ValueSourceParameters.None> {

    override fun obtain(): String {
        val raw = System.getenv("DEMO_CHANNEL")
            ?.trim()
            ?.lowercase()

        return when (raw) {
            "prod", "production" -> "production"
            else -> "development"
        }
    }
}

val channelProvider =
    providers.of(DemoChannelSource::class) {}

// Intentional: configuration needs the channel to configure the task.
// The ValueSource result becomes a Configuration Cache input.
val chosenChannel = channelProvider.get()

// C. Output-producing task: cacheable only because outputs are deterministic.
@CacheableTask
abstract class GenerateGreeting : DefaultTask() {

    @get:Input
    abstract val recipient: Property<String>

    @get:Input
    abstract val channel: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()

        file.writeText(
            "Hello, " + recipient.get() +
                "! [channel=" + channel.get() + "]\n",
            Charsets.UTF_8
        )
    }
}

val generateGreeting =
    tasks.register<GenerateGreeting>("generateGreeting") {
        recipient.set(recipientProvider)
        channel.set(chosenChannel)
        outputFile.set(
            layout.buildDirectory.file(
                "generated/greeting/greeting.txt"
            )
        )
    }

// ProcessResources consumes the formal output of GenerateGreeting.
// Gradle preserves the implicit task dependency.
tasks.named<ProcessResources>("processResources") {
    from(generateGreeting)
}

// D. BuildService: a shared logging resource within the build.
abstract class ConsoleAuditService :
    BuildService<BuildServiceParameters.None>,
    AutoCloseable {

    fun record(label: String) {
        println("Audit service: " + label)
    }

    override fun close() {
        // No external resources to release in this demo.
    }
}

gradle.sharedServices.registerIfAbsent(
    "consoleAudit",
    ConsoleAuditService::class
) {
    maxParallelUsages.set(1)
}

abstract class AuditTask : DefaultTask() {

    @get:Input
    abstract val label: Property<String>

    @get:ServiceReference("consoleAudit")
    abstract val auditService: Property<ConsoleAuditService>

    @TaskAction
    fun audit() {
        auditService.get().record(label.get())
    }
}

tasks.register<AuditTask>("auditOne") {
    label.set("one")
}

tasks.register<AuditTask>("auditTwo") {
    label.set("two")
}

tasks.register("auditBoth") {
    dependsOn("auditOne", "auditTwo")
}

// E. Java 17 application uses the generated classpath resource.
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}
~~~

This is a **complete Gradle Kotlin DSL file**, needing no extra `build-logic` or third-party plugins. Comments A–E simply document the data flow and do not affect runtime.

**Some intentional decisions:**

- `recipientProvider` is **passed** into `@Input Property`, without calling `get()` at configuration time. Task outcome depends on `recipient`.
- `DemoChannelSource` is **intentionally queried with `get()` during configuration**. This lets you observe `ValueSource`/Configuration Cache behavior when env changes. In a project needing `channel` only at task execution, you can wire `channel.set(channelProvider)` directly to minimize reconfiguration.
- `GenerateGreeting` has its own output file. The action writes only that file, based strictly on the two `@Input`s and UTF-8; `@CacheableTask` is semantically valid.
- `processResources.from(generateGreeting)` preserves the producer task relationship and does not overwrite the generator's output root.
- `ConsoleAuditService` is **not** marked as an input of `GenerateGreeting`; it does not affect bytes of the generated resource.
- `AuditTask` only prints logs, with no `@OutputFile` or `@CacheableTask`. It is a **side-effect task** and can run whenever requested; never attach fake outputs to force `UP-TO-DATE`.
- `@ServiceReference("consoleAudit")` lets Gradle auto-inject the service and track that the task uses it.
- `maxParallelUsages=1` applies to tasks sharing the service; execution order of `auditOne`/`auditTwo` is **not guaranteed** without separate ordering rules.

### 13.5. `src/main/java/demo/app/Main.java` — complete

~~~java
package demo.app;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        try (InputStream input = Main.class.getClassLoader()
                .getResourceAsStream("greeting.txt")) {

            if (input == null) {
                throw new IllegalStateException(
                    "Missing generated classpath resource greeting.txt"
                );
            }

            String message = new String(
                input.readAllBytes(),
                StandardCharsets.UTF_8
            ).stripTrailing();

            System.out.println(message);
        }
    }
}
~~~

Java 17 uses standard JDK APIs with no external library dependencies. When Gradle `processResources` copies the generated `greeting.txt` into `build/resources/main`, the Application plugin's `run` task sees the file on `runtimeClasspath`.

### 13.6. First run of the Java app

At the project root:

~~~bash
./gradlew clean run --configuration-cache --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean run --configuration-cache --console=plain
~~~

**Exact stdout printed by `Main.main`** (when `DEMO_CHANNEL` is unset and no `-Precipient` is passed):

~~~text
Hello, Gradle! [channel=development]
~~~

Gradle may print extra task/status lines; do not expect the entire terminal output to be a single line. Key tasks:

~~~text
:generateGreeting   -> build/generated/greeting/greeting.txt
:processResources   -> build/resources/main/greeting.txt
:run                -> Java reads classpath resource
~~~

`generateGreeting` creates the output with content:

~~~text
Hello, Gradle! [channel=development]
~~~

`processResources` consumes the output file via `TaskProvider`, so Gradle knows the generator must run whenever the resource is needed.

On the **first run**, Configuration Cache may print `Configuration cache entry stored` when build logic is compatible and no entry existed yet. This is an **expected status line**, not part of Java stdout.

### 13.7. Re-running unchanged

~~~bash
./gradlew run --configuration-cache --console=plain
~~~

When no files/scripts/system state changed and the requested task set matches:

- Configuration Cache can be **reused**; because `ValueSource` was queried at config time, Gradle may still call `obtain()` to verify the normalized channel.
- `generateGreeting` is usually `UP-TO-DATE`.
- `processResources` is usually `UP-TO-DATE`.
- `run` executes the Java application as requested; it does not need to be `UP-TO-DATE` to prove caching worked.

**Do not run `clean` between two up-to-date measurements** because `clean` deletes outputs. If Build Cache is pre-enabled in the environment, a task may report `FROM-CACHE`; distinguish that from local up-to-date.

### 13.8. Changing `-Precipient`: Provider affects task input

~~~bash
./gradlew run -Precipient=Team --configuration-cache --console=plain
~~~

Stdout:

~~~text
Hello, Team! [channel=development]
~~~

`recipientProvider` is a **task input provider**. When `-Precipient` changes, the generator's input fingerprint changes; the output must update. A compatible Gradle version/configuration can reuse Configuration Cache because the provider is lazily wired into the task rather than calling `recipientProvider.get()` to build the task graph during configuration.

Re-run with the same input:

~~~bash
./gradlew run -Precipient=Team --configuration-cache --console=plain
~~~

The generator is usually `UP-TO-DATE`.

### 13.9. Changing `DEMO_CHANNEL`: ValueSource config input

Linux/macOS Bash:

~~~bash
DEMO_CHANNEL=prod ./gradlew run -Precipient=Team \
    --configuration-cache --console=plain
~~~

PowerShell:

~~~powershell
$env:DEMO_CHANNEL = "prod"
.\gradlew.bat run -Precipient=Team --configuration-cache --console=plain
~~~

Java stdout:

~~~text
Hello, Team! [channel=production]
~~~

In the example, `DemoChannelSource.obtain()` returns `production`, differing from `development` in the previous entry. Because `channelProvider.get()` was called **during the configuration phase**, Gradle must recompute configuration when the existing config cache entry recorded the old value. Gradle must not blindly reuse a task graph carrying `development`.

Keep env `prod` and re-run: Configuration Cache can reuse.

Change env from `prod` to `production`: `ValueSource` **still returns `production`**. Per documented behavior, the raw env changed while the returned value did not, so Configuration Cache can continue reusing if other inputs are unchanged.

### 13.10. Returning to development

Linux/macOS:

~~~bash
DEMO_CHANNEL=dev ./gradlew run -Precipient=Team \
    --configuration-cache --console=plain
~~~

PowerShell:

~~~powershell
$env:DEMO_CHANNEL = "dev"
.\gradlew.bat run -Precipient=Team --configuration-cache --console=plain
~~~

Stdout:

~~~text
Hello, Team! [channel=development]
~~~

Remember: `DEMO_CHANNEL` is read inside **`ValueSource.obtain()`**, not directly inside the task action. The task receives only `@Input channel`, so output bytes still have an accurate fingerprint.

After the PowerShell exercise, if you want to remove the variable from the current shell session only:

~~~powershell
Remove-Item Env:\DEMO_CHANNEL
~~~

Note that some CLI/IDE/daemon environments have their own policies or caches; in exercises, rely on **values printed by the task and the Configuration Cache report** rather than guessing solely from shell commands.

### 13.11. Running BuildService audit tasks

~~~bash
./gradlew auditBoth --configuration-cache \
    --parallel --max-workers=4 --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat auditBoth --configuration-cache --parallel --max-workers=4 --console=plain
~~~

The two stdout lines printed by `ConsoleAuditService.record()` will be:

~~~text
Audit service: one
Audit service: two
~~~

**These two lines represent the expected set of contents, not a guaranteed order.** The Gradle scheduler may pick `auditTwo` before `auditOne`. Within the same build instance, the service is registered once under `consoleAudit`; Gradle limits **concurrent access to one task at a time** per `maxParallelUsages.set(1)`.

Because the actions just execute a fast `println`, logs alone do not visually prove the concurrency cap. To benchmark, add controlled instrumentation/timing in a separate test environment instead of treating console ordering as proof of mutual exclusion.

Re-run `auditBoth`: the audit tasks still execute because they have **no declared outputs** for up-to-date/caching. Configuration Cache can still reuse the task graph when appropriate. This is **not a cache failure**.

### 13.12. Running audit alone does not run the Java app

~~~bash
./gradlew auditOne --console=plain
~~~

Only task `auditOne` (and any dependencies) are requested—not `:run`, `:processResources`, or `JavaCompile` just because they share the same build. `BuildService` is instantiated only when a task actually uses the service. **A service is not a global listener that automatically triggers every task.**

## 14. Separate experiment: when should ValueSource be wired lazily?

In the example, we wrote:

~~~kotlin
val channelProvider = providers.of(DemoChannelSource::class) {}
val chosenChannel = channelProvider.get()

tasks.register<GenerateGreeting>("generateGreeting") {
    channel.set(chosenChannel)
}
~~~

That was an **intentional design to demonstrate `ValueSource` acting as a Configuration Cache input**. However, if `channel` does not affect plugin/task/repository selection and only affects the generator's output bytes, you can simplify:

~~~kotlin
val channelProvider = providers.of(DemoChannelSource::class) {}

tasks.register<GenerateGreeting>("generateGreeting") {
    channel.set(channelProvider)
}
~~~

**This is an alternative replacement for that fragment** in the demo; do not paste a duplicate registration alongside the old one. With this variant, Gradle can keep Configuration Cache reusable when the normalized channel changes, since the task resolves the input provider when needed and the task fingerprint still detects the new value. On specific Gradle versions, provider chains may be computed/serialized per policy; verify with `--configuration-cache` logs rather than assuming every variant is strictly lazy.

### Selection rules

- Need a value to **decide build configuration**: use `ValueSource` and query intentionally at configuration time; accept cache invalidation when the returned value changes.
- Need a value only as a **task input**: wire the `Provider` directly to a task property; do not call `get()` early.
- Source is just a single env/project property: prefer built-in providers over a custom `ValueSource`.
- Source is a **shared resource** like a DB/network client: use `BuildService`; never turn a client object into `Provider<String>` or a `ValueSource` result.

## 15. BuildService is not an `@Input`

In the demo:

~~~kotlin
@get:ServiceReference("consoleAudit")
abstract val auditService: Property<ConsoleAuditService>
~~~

The task action calls the service to **print logs**. `ConsoleAuditService` cannot be treated as an immutable value to fingerprint. Gradle docs state that task properties holding services must use `@ServiceReference` or `@Internal`, never `@Input`.

If a task generates outputs depending on remote database data fetched via a service, the output is **not deterministic from the client's identity**. You must model the response's **data version/snapshot/hash** as an input, or design the task as non-cacheable without relying on stale up-to-date outputs.

Anti-pattern example:

~~~kotlin
// Anti-pattern snippet:
// @get:Input
// abstract val databaseClient: Property<MyDatabaseService>
~~~

Never use `@Input` on a service object. A connection cannot serve as a cache key reflecting DB contents.

### Do not use a shared mutable counter to generate cacheable files

If a service increments a counter on every task run, an output file containing that counter depends on scheduling and service lifetime. `@CacheableTask` cannot make that counter a deterministic input. When a build re-runs or restores from cache, the service can be recreated with a reset counter.

Use service state in outputs only when you have a **deterministic, reproducible mapping from declared inputs**, or intentionally disable caching/up-to-date for the corresponding side-effect task. Printing audit logs in the demo does not corrupt Java output data.

## 16. `maxParallelUsages` is neither `dependsOn` nor a distributed lock

Suppose three tasks A/B/C share a server allowing at most two concurrent sessions:

~~~kotlin
val service = gradle.sharedServices.registerIfAbsent(
    "limitedClient",
    LimitedClientService::class
) {
    maxParallelUsages.set(2)
}
~~~

This is a **configuration snippet** without the `LimitedClientService` class, illustrating the scheduler rule: at most two tasks **declared as using `limitedClient`** run concurrently.

Three misconceptions:

1. **Task dependency:** A/B/C do not depend on one another. Concurrency limits create no input/output ordering; if B needs a file created by A, you still need `Provider`/`dependsOn`.
2. **Global quota:** three separate Gradle invocations/CI jobs each register their own service instance. If an external API allows only two clients cluster-wide, enforce quotas/leases/locks outside Gradle.
3. **Thread safety:** a single task might use the Worker API or multiple threads. The service implementation must still synchronize shared mutable state safely; capping task concurrency does not make individual methods thread-safe.

Never use `maxParallelUsages=1` as a permanent workaround for overlapping task outputs. Instead, separate output ownership and producer/consumer graphs; reserve service quotas for **external resource concurrency**.

## 17. BuildService Parameters and cleanup

A practical service has managed configuration:

~~~kotlin
abstract class ApiClientService :
    BuildService<ApiClientService.Parameters>,
    AutoCloseable {

    interface Parameters : BuildServiceParameters {
        val endpoint: Property<String>
    }

    fun endpoint(): String = parameters.endpoint.get()

    override fun close() {
        // Close HTTP connection pool / server handle if created.
    }
}

val client = gradle.sharedServices.registerIfAbsent(
    "apiClient",
    ApiClientService::class
) {
    parameters.endpoint.set(
        providers.gradleProperty("apiEndpoint")
            .orElse("https://example.invalid")
    )
    maxParallelUsages.set(2)
}
~~~

**This is a service configuration snippet** with no consumer task yet, and `example.invalid` is purely an example not pointing to a live API. It demonstrates:

- `Parameters` is a managed interface extending `BuildServiceParameters`.
- A `Provider` can be wired into a parameter to avoid reading properties too early.
- The service implements `AutoCloseable` for cleanup.
- Task consumers need `@ServiceReference` or `@Internal + usesService` as in section 12.
- Endpoint/config parameters are stored in Configuration Cache; **never place plaintext secret tokens into parameters/console** without strict security controls over cache data and Gradle logs.

With a real HTTP client, initialize lazily on the first request and release the connection pool in `close()`. Never open network sockets eagerly during the configuration phase via `client.get()` unnecessarily.

### Lifecycle on a Configuration Cache hit

Gradle serializes service **parameters**, not live client sockets. On a cache hit, the provider/registration is restored, and **the service instance is created fresh when needed**. That is why `BuildService` must never be used to store "previous build counts."

## 18. Tasks using `@Internal`: do not forget `usesService`

Without `@ServiceReference`, a custom task can be wired explicitly.

Snippet building on the demo's `ConsoleAuditService`:

~~~kotlin
abstract class ExplicitAuditTask : DefaultTask() {

    @get:Input
    abstract val label: Property<String>

    @get:Internal
    abstract val auditService: Property<ConsoleAuditService>

    @TaskAction
    fun audit() {
        auditService.get().record(label.get())
    }
}

val serviceProvider = gradle.sharedServices.registerIfAbsent(
    "explicitAudit",
    ConsoleAuditService::class
) {
    maxParallelUsages.set(1)
}

tasks.register<ExplicitAuditTask>("explicitAuditOne") {
    label.set("explicit")
    auditService.set(serviceProvider)
    usesService(serviceProvider)
}
~~~

This is a **supplementary snippet** requiring `import org.gradle.api.tasks.Internal` and the existing `ConsoleAuditService` class. Avoid duplicating demo task names. With `@Internal`, `usesService(serviceProvider)` is mandatory so Gradle knows the task uses the service and enforces the concurrency limit.

**Never mark `auditService` as `@Input`** merely to silence validation warnings. A service reference does not represent input data.

## 19. ValueSource and BuildService must not be used to bypass cache tracking

A subtle issue: per current Configuration Cache documentation, do not pass a `Provider<BuildService>` or a provider derived from it into `ValueSourceParameters`, then **query that `ValueSource` at configuration time** assuming Gradle will fingerprint service state automatically.

Anti-pattern example:

~~~kotlin
// Illustrates an API limitation only;
// not a runnable file, classes belong to a real project.
val client = gradle.sharedServices.registerIfAbsent(
    "client",
    MyClientService::class
) {}

val source = providers.of(MyValueSource::class) {
    parameters {
        input.set(client.map { it.liveValue() })
    }
}

// value.get() during configuration may not be supported
// by Configuration Cache as expected.
~~~

**Never use a `BuildService` instance as the source of Configuration Cache invalidation decisions.** A service lives per task invocation, not as a tracked external state fingerprint. If configuration must depend on an API version, use a `ValueSource` reading **a definable/immutable value** directly (accepting the query cost), or built-in providers/Gradle properties.

Gradle offers specific workarounds when combining service/`ValueSource` providers, yet they carry caveats around transient values; use them only after reading the docs and testing both cache misses and hits. Never adopt workarounds as a universal build policy.

Sources: [Configuration Cache Requirements — Build Services](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html), [Configuration Cache Status](https://docs.gradle.org/current/userguide/configuration_cache_status.html).

## 20. Providers and sensitive data: avoid eager capture

Credentials require separating **values used when a task runs** from **whole-build configuration**.

Avoid:

~~~kotlin
// Anti-pattern:
val password = System.getenv("REPO_PASSWORD")
println("Password: " + password)
~~~

This is a security flaw independent of caching; logs/Git/CI consoles are not places for secrets.

Prefer typed providers:

~~~kotlin
val repoPassword =
    providers.environmentVariable("REPO_PASSWORD")
~~~

and wire them into task/plugin credentials APIs designed for secret management. Never call `get()` eagerly or retain secrets in task `String` fields/closures unless strictly unavoidable.

**Configuration Cache can serialize task state**, including values reachable from scheduled tasks. Gradle encrypts cache data on disk, yet cache encryption is no excuse for printing secrets into logs or sharing the cache directory/keys. Build Cache can also store output files containing secrets if a task produces unsafe artifacts with caching enabled.

For upload/publish/deploy tasks, generally avoid treating the operation as a cacheable output task; authenticating credentials do not mean generated bytes depend on the password. Separate **auth context** from **deterministic artifact contents**.

## 21. Do not use `providers.provider { ... }` to bypass Input Tracking

Gradle provides:

~~~kotlin
val x = providers.provider {
    "value"
}
~~~

This is a generic provider factory. While convenient, lazy closures can **capture `Project`/Script objects**, read untracked external data, or fail Configuration Cache serialization.

Anti-pattern:

~~~kotlin
val configValue = providers.provider {
    project.file("config/env.txt").readText()
}
~~~

Problem: the closure binds to `project`/buildscript state; when included in a cached task graph, Gradle can report unsupported references or wrong input-reading semantics.

Better for text files:

~~~kotlin
val configText = providers.fileContents(
    layout.projectDirectory.file("config/env.txt")
).asText
~~~

and wire `configText` into `@Input Property<String>`, or use it inside a `ValueSource` if complex parsing affects configuration.

**Generic `provider { }` is not strictly wrong**, yet built-in sources and managed properties come first. When using a custom closure, capture only appropriate immutable/serializable state and understand how it is evaluated/fingerprinted.

## 22. Classic mistake: Project API inside a task action

Anti-pattern:

~~~kotlin
tasks.register("badTask") {
    doLast {
        val value = project.findProperty("recipient")
        val file = project.file("build/result.txt")
        file.writeText(value.toString())
    }
}
~~~

This violates Configuration Cache because the task action accesses the `Project` model (and fails to declare inputs/outputs properly), causing compatibility errors or untracked task outputs.

Fix using a task class:

~~~kotlin
abstract class GoodTask : DefaultTask() {
    @get:Input
    abstract val recipient: Property<String>

    @get:OutputFile
    abstract val destination: RegularFileProperty

    @TaskAction
    fun write() {
        val file = destination.get().asFile
        file.parentFile.mkdirs()
        file.writeText(recipient.get(), Charsets.UTF_8)
    }
}

tasks.register<GoodTask>("goodTask") {
    recipient.set(
        providers.gradleProperty("recipient").orElse("Gradle")
    )
    destination.set(
        layout.buildDirectory.file("results/recipient.txt")
    )
}
~~~

**This snippet requires** `Property`/`RegularFileProperty`/annotation imports, already shown fully in the demo. The task action reads only task properties and writes the declared output, aligning with Configuration Cache and Build Cache far better than accessing `project` in the action.

## 23. How can "ValueSource running every build" cause slowdowns?

When a `ValueSource` is queried during configuration:

~~~text
Build 1:
  ValueSource.obtain() -> v1
  configure graph
  store entry with v1

Build 2:
  ValueSource.obtain() -> v1
  reuse graph
  execute tasks

Build 3:
  ValueSource.obtain() -> v2
  invalidate entry
  configure graph
  store entry with v2
~~~

If `obtain()` runs a quick `git rev-parse HEAD`, the cost is usually acceptable when a commit ID is genuinely needed to decide version/task set. Calling a slow API taking several seconds imposes **network overhead on every single build** just to validate the cache entry — technically using Configuration Cache, yet failing to deliver the expected speedup.

Better alternatives:

- Move external data into a **CI/Gradle property** and wire a `Provider`.
- Pin inputs using a known commit ID/file hash.
- Perform network operations inside a task with an explicit input/output contract.
- Use a `BuildService` for client reuse at execution time when multiple tasks call the API.
- Query `ValueSource` during configuration only when configuration truly needs the value.

Never mask network failures by having `ValueSource` silently return a default that produces a wrong release version. For release logic, source values must be validated and fail explicitly when versions cannot be determined.

## 24. BuildService and Build Events Listener

Some legacy build logic registers callbacks like:

~~~kotlin
gradle.taskGraph.whenReady {
    // ...
}
~~~

or `BuildListener`/`TaskExecutionListener`, expecting them to run on every Gradle invocation. **A Configuration Cache hit can skip the configuration phase**, so callbacks registered during configuration are not re-invoked as expected; many listener APIs are also incompatible with Configuration Cache.

The official way to listen for task completions with Configuration Cache enabled is:

1. Have a `BuildService` implementation implement `OperationCompletionListener`.
2. Register it via `gradle.sharedServices.registerIfAbsent(...)`.
3. Call `BuildEventsListenerRegistry.onTaskCompletion(serviceProvider)` from a plugin with an injected registry.
4. Handle `TaskFinishEvent` without accessing the `Project` model from the out-of-lifecycle callback.

This is an **extended architecture**, outside the small demo, requiring a plugin/project build class to inject `BuildEventsListenerRegistry`. It suits metrics/loggers/CI reporting when observing execution events, **never replacing task dependencies or producer output wiring**.

Sources: [Gradle Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html), [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html).

## 25. Provider-backed task outputs and implicit dependencies

Suppose a task generates a manifest:

~~~kotlin
abstract class GenerateManifest : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val out = outputFile.get().asFile
        out.parentFile.mkdirs()
        out.writeText("manifest\n")
    }
}

val manifestTask = tasks.register<GenerateManifest>(
    "generateManifest"
) {
    outputFile.set(
        layout.buildDirectory.file("generated/manifest.txt")
    )
}

tasks.register<Copy>("packageManifest") {
    from(manifestTask.flatMap { it.outputFile })
    into(layout.buildDirectory.dir("package"))
}
~~~

This is a **task wiring snippet** needing imports, yet sufficient to show the logic: `manifestTask.flatMap { it.outputFile }` retains both the `Provider` and task provenance. Gradle automatically pulls `generateManifest` into the task graph whenever `packageManifest` needs its input.

An equivalent raw path text:

~~~kotlin
from(file("build/generated/manifest.txt"))
~~~

carries no task dependency metadata. If `packageManifest` does not declare a dependency on the producer, Gradle may report an implicit-dependency validation error or read a stale file. Use `Provider` instead of hardcoded file paths.

**A Provider does not automatically create a task dependency when its source is just an anonymous constant path.** Only task output providers with valid provenance let Gradle infer the producer. That is an important boundary; claiming "using `Provider` always creates `dependsOn`" is also inaccurate.

## 26. Configuring inputs/outputs for accurate Build Cache

A custom task needs:

~~~kotlin
@CacheableTask
abstract class DeterministicTask : DefaultTask() {
    @get:Input
    abstract val options: Property<String>

    @get:OutputFile
    abstract val destination: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = destination.get().asFile
        file.parentFile.mkdirs()
        file.writeText(options.get(), Charsets.UTF_8)
    }
}
~~~

This is a **class snippet** needing imports and task registration. `@CacheableTask` is a **promise** that outputs depend exclusively on declared inputs and implementation.

If the action reads:
- System time.
- Random numbers.
- Network responses.
- Undeclared environment variables.
- A mutable `BuildService` counter.
- Files outside task inputs.
- Unmodeled hostnames/JDKs/locales affecting outputs.

then the task can wrongly report `UP-TO-DATE` or `FROM-CACHE`. Fix by declaring the source as a task input (if stable) or not caching the task if it is inherently a side effect.

**Do not equate them:** a `ValueSource` can fingerprint **configuration**, yet if a task output uses another data source without `@Input`, Build Cache is still broken. Querying a `ValueSource` at configuration time **does not replace** task input declarations.

## 27. How to test each cache type

### 27.1. Configuration Cache

~~~bash
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

For a compatible build, the first run reports `Configuration cache entry stored`, and the second reports `Reusing configuration cache` when inputs are unchanged. If a `ValueSource` is queried during configuration of that task set, it can still be invoked to verify the source value.

### 27.2. Up-to-date checks

~~~bash
./gradlew generateGreeting --no-build-cache --console=plain
./gradlew generateGreeting --no-build-cache --console=plain
~~~

With the same `recipient`/channel and intact outputs, the generator is usually `UP-TO-DATE`. `--no-build-cache` isolates local up-to-date checks from Build Cache restoration.

### 27.3. Build Cache

~~~bash
./gradlew generateGreeting --build-cache --console=plain
~~~

A task with `@CacheableTask` can read/write Build Cache if caching policy allows. **Never guarantee an invocation will print `FROM-CACHE`**: if local outputs are already up-to-date, Gradle does not need to restore; if no entry exists yet, the task executes and stores one if applicable.

### 27.4. BuildService

~~~bash
./gradlew auditBoth --parallel --max-workers=4 \
    --configuration-cache --console=plain
~~~

Gradle instantiates the service and supplies it to the audit tasks, which have no persistent file outputs. The audit tasks re-running is **expected side-effect behavior**, not a Build Cache miss to fix.

### 27.5. Diagnostics

~~~bash
./gradlew run --configuration-cache --info --console=plain
~~~

Inspect Configuration Cache invalidation reasons and task up-to-date/caching decisions. Scrub secrets before sharing logs; never leave verbose/debug flags on where tokens or internal URLs could leak.

## 28. Common errors and fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Task input changes yet Configuration Cache invalidates whole build | Calling `get()` at configuration time | Wire `Provider` into task property if config does not need value |
| Env changes yet task output does not update | Task missing `@Input` or wrongly captured constant | Wire env `Provider`/`ValueSource` into declared task input |
| `ValueSource.obtain()` runs every invocation | `ValueSource` queried at configuration; Gradle verifies cache fingerprint | Keep `obtain()` fast; query only when config truly needs it |
| Config cache reuses despite raw env change | Normalized `ValueSource` result unchanged | Valid when config behavior depends solely on normalized result |
| Config cache reuses yet business result is wrong | `ValueSource` return value missed a hidden input | Fix normalization/tracking contract |
| Build Cache returns wrong output | Cacheable task uses undeclared input | Declare all inputs/ensure determinism or disable caching |
| Task always executes | Missing declared outputs / side-effect task | If creating files, add `@OutputFile`; if audit-only, normal |
| `Provider.get()` fails for absent value | Property/env missing with no fallback | Use `orElse`, validate required inputs, or use `orNull` properly |
| Raw `project.file(...)` in task action causes CC problem | Task action accesses `Project` model | Use typed properties and injected services |
| File consumer misses producer dependency | Used raw output path | `TaskProvider.flatMap { it.outputFile }` |
| `BuildService` counter resets between builds | Service instance lifecycle is per build | Never use as persistent cache; store state externally if needed |
| `maxParallelUsages=1` does not block two CI jobs | Limit applies only within one Gradle build | Enforce locks/leases/quotas in external system |
| `maxParallelUsages` ignored with `@Internal` property | Forgot `usesService(provider)` | Call `usesService` and set service `Provider` |
| `@ServiceReference` not injected | Service name/type mismatch | Match registry name, annotation name, and service class |
| Multiple services of same type cause ambiguity | Annotation omitted service name | Specify name or wire provider explicitly |
| `BuildService` created twice with CC | Obtained service during config phase and CC lifecycle recreated it | Avoid `get()` at config; never rely on instance identity |
| `@Input` on service property unsupported | Service object is not a task input | Use `@ServiceReference` or `@Internal` |
| Plugin metrics listener stops working on cache hit | Callback registered at configuration did not re-run | `BuildEventsListenerRegistry.onTaskCompletion` + service |
| `ValueSource` depends on `BuildService` at config time | Documented CC limitation | Separate external sources from services or check limited workarounds |
| Slow build due to provider/`ValueSource` network calls | Eager query or expensive `obtain()` | Move network work into a task and cache data intentionally |
| `providers.fileContents(...).asText` fails on missing file | File genuinely absent | Create file or use conditional provider matching semantics |
| Input file path changes cause cache misses | Wrong normalization/path sensitivity | Use `@InputFile` + matching `@PathSensitive` |
| Overlapping Gradle task outputs | Multiple tasks write to same directory | Separate output roots or use an aggregation task |
| Service connection never closes | Missing `AutoCloseable` or unmanaged external lifecycle | Implement clean `close()`/release logic |
| Plugin classloader/provider fails to serialize | Captured `Project`/`Gradle`/Script in task closure | Use isolated task types/managed properties |

## 29. Workflow for introducing a change to build logic

1. **Classify the data**: is it a value, an external source, or a stateful shared resource?
2. **Choose the simplest sufficient API**: built-in `Provider` first, custom `ValueSource` when needed, `BuildService` only when genuinely sharing state/resources.
3. **Determine lifecycle**: is the value needed at configuration time or execution time?
4. **Keep task inputs typed**: `Property<T>`/`RegularFileProperty` and annotations.
5. **Preserve output provenance**: pass task output `Provider`s into consumer tasks.
6. **Use `@CacheableTask` only when deterministic**; never cache deployment/audit side effects.
7. **Create services via `registerIfAbsent`**, never manually `new` into global singletons.
8. **Wire services properly**: `@ServiceReference` or `@Internal + usesService`.
9. **Cap concurrency when resources demand it**, never to mask overlapping file outputs.
10. **Never use a service instance as persisted state**; remember CC can recreate instances.
11. **Run clean / unchanged / changed-input tests**.
12. **Run `--configuration-cache` twice**, inspecting reuse and errors.
13. **Change external state behind normalization**, verifying invalidation behaves as intended.
14. **Run audit/resource tasks concurrently**, verifying shared resource access.
15. **Test Build Cache in a clean workspace** when the task is truly cacheable.
16. **Write Gradle TestKit regression tests** if logic lives in a custom Gradle plugin.

## 30. Practice exercises

### Exercise A — Provider with fallback

In the demo, run:

~~~bash
./gradlew run -Precipient=Alice --configuration-cache
~~~

Expected Java stdout when `DEMO_CHANNEL` is unset:

~~~text
Hello, Alice! [channel=development]
~~~

Try omitting `-Precipient` and re-running. Explain why the fallback `orElse("Gradle")` takes effect and why the generator needs declared `@Input recipient`.

### Exercise B — ValueSource normalization

Test three environments:

~~~bash
DEMO_CHANNEL=dev ./gradlew run --configuration-cache
DEMO_CHANNEL=prod ./gradlew run --configuration-cache
DEMO_CHANNEL=production ./gradlew run --configuration-cache
~~~

Describe how cache entries can be reused or invalidated based on the **normalized return value** rather than solely the raw env var. Compare this with using `providers.environmentVariable("DEMO_CHANNEL")` directly at configuration time (where raw values are tracked differently).

### Exercise C — Eager vs. lazy

Replace:

~~~kotlin
val chosenChannel = channelProvider.get()
channel.set(chosenChannel)
~~~

with:

~~~kotlin
channel.set(channelProvider)
~~~

inside the same task registration. Re-run twice with `--configuration-cache`. Explain why when a value is purely a task input, configuration does not need to know it to construct the task graph. Do not paste both blocks into two places creating duplicate task registrations.

### Exercise D — Misusing BuildService

Remove `usesService(provider)` from an `@Internal`-based service consumer; explain why the scheduler can no longer enforce the quota. Keep the demo's `@ServiceReference`-based task free of explicit `usesService`.

### Exercise E — Build Cache vs. Configuration Cache

Run:

~~~bash
./gradlew clean run --configuration-cache --build-cache
./gradlew run --configuration-cache --build-cache
~~~

Inspect **Configuration Cache entry status** and **`GenerateGreeting` task outcome** separately. Why does a Configuration Cache hit not mean `:run` is up-to-date? Why can a cacheable generator be `UP-TO-DATE` without showing `FROM-CACHE`?

## 31. Self-check questions

**Question 1.** How does `Provider` differ from `Property`?

**Answer:** `Provider<T>` is a queryable read-only value; `Property<T>` extends `Provider` and lets you `set`/`convention` a value or provider.

**Question 2.** When to use `map`, and when `flatMap`?

**Answer:** Use `map` when the transform returns a plain value; use `flatMap` when the transform returns a `Provider`, avoiding nested Providers and preserving dependency chains.

**Question 3.** Does `providers.gradleProperty("x")` need a custom `ValueSource`?

**Answer:** No. It is a built-in Provider; use it directly unless complex external computation is needed.

**Question 4.** A `ValueSource` calls `System.getenv` inside `obtain()` and is queried at configuration time. What is tracked for Config Cache?

**Answer:** The **returned value** of the `ValueSource`, not necessarily every raw `getenv` call inside it.

**Question 5.** Why must `ValueSource.obtain()` be fast?

**Answer:** When a `ValueSource` is a config input, Gradle may re-invoke it on every build to validate the entry; a slow operation makes even cache hits slow.

**Question 6.** Does a `BuildService` survive across two `./gradlew` invocations?

**Answer:** Do not assume so. A service is scoped to a single Gradle build and instances are created/recreated per lifecycle, including when Configuration Cache is reused.

**Question 7.** Is `maxParallelUsages=1` equivalent to a distributed mutex?

**Answer:** No. It caps tasks registered as using the service within one scheduler, not across multiple CI jobs/invocations.

**Question 8.** Why is `@ServiceReference("consoleAudit")` advantageous?

**Answer:** Gradle automatically binds the service by name/type, knows the task uses it, and enforces the concurrency cap without manual provider setting or `usesService`.

**Question 9.** What else does a task with `@Internal Property<BuildService>` need?

**Answer:** Set the service provider on the property and call `usesService(serviceProvider)` so Gradle enforces usage/concurrency.

**Question 10.** If a `BuildService` counter determines output content, is a cacheable task safe?

**Answer:** No, unless modeled into deterministic inputs; caching/up-to-date checks can produce wrong results.

**Question 11.** Why does a task output `Provider` let Gradle infer task dependencies?

**Answer:** A task output `Provider` carries provenance: Gradle knows the producer task, whereas a raw string path does not.

**Question 12.** Is calling `Provider.get()` at configuration time ever valid?

**Answer:** Yes, when configuration needs the value to decide the task graph, plugins, or repositories; accept it as a config input and use Gradle-managed source APIs. Never call `get` early when only the task action needs the value.

**Question 13.** Does a Configuration Cache hit guarantee `GenerateGreeting` will be `FROM-CACHE`?

**Answer:** No. Caching configuration and caching outputs are separate. The generator may be `UP-TO-DATE`, `FROM-CACHE`, or `EXECUTED` depending on inputs/outputs/caching.

**Question 14.** Should passwords be put into `@Input` for every remote publishing task?

**Answer:** Not mechanically. Secret management, task output semantics, and potential storage of sensitive info in Configuration/Build Cache must be evaluated separately.

**Question 15.** Between `ValueSource` and `BuildService`, which fits checking a Git commit hash for configuration?

**Answer:** `ValueSource` or a built-in provider for process output. `BuildService` is for resources/clients shared across tasks, not fingerprinting configuration from a long-lived instance.

**Question 16.** Why do the demo's audit tasks still run when Configuration Cache is reused?

**Answer:** Because auditing is a console side effect with no persistent output contract for up-to-date/caching, while Configuration Cache only avoids reconfiguring the build.

## 32. Pre-CI checklist

- [ ] Distinguished responsibilities of `Provider`/`Property`, `ValueSource`, and `BuildService`.
- [ ] No custom `ValueSource` for simple Gradle properties already covered by built-in providers.
- [ ] No eager `get()` on providers serving only as task inputs.
- [ ] Provider transformations use `map`/`flatMap`/`zip`/`orElse` with accurate semantics.
- [ ] Task outputs wired via `Provider` preserving producer provenance.
- [ ] Tasks declare complete `@Input`/`@OutputFile`/`@OutputDirectory`.
- [ ] `ValueSource` returns immutable/serializable values with zero side effects.
- [ ] `ValueSource` queried at configuration time kept fast to allow CC re-evaluation.
- [ ] `ValueSource` return values accurately reflect external state affecting build configuration.
- [ ] `BuildService` instances never used as config fingerprints or persistent caches.
- [ ] Service parameters passed via managed properties, not global mutable singletons.
- [ ] Tasks use `@ServiceReference` or `@Internal + usesService` properly.
- [ ] `maxParallelUsages` configured to match resource quotas and tested.
- [ ] Service quotas never treated as distributed locks or dependency graphs.
- [ ] Shared service instances clean up properly without leaking sockets after builds.
- [ ] No hidden shared counters or network responses driving cacheable outputs.
- [ ] No credentials/secrets leaked via logs, outputs, or caches.
- [ ] No `Project`/Gradle model access in task actions violating CC requirements.
- [ ] Configuration Cache tested on both misses/hits and external value changes.
- [ ] Build Cache/up-to-date tested independently of Configuration Cache.
- [ ] Never relying on audit log order to infer task execution order.
- [ ] Custom Gradle plugins/tasks covered by TestKit regression tests.
- [ ] Gradle Wrapper and project-matched JDK/toolchains used to avoid "works only on my machine."

## 33. Official Gradle documentation

- [Gradle — Configuring Tasks Lazily](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Provider`/`Property`, `map`/`flatMap`, lazy task outputs, and inferred task dependencies.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): chaining providers, managed properties, and fallbacks.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cached configuration, build lifecycle, serialization, security, and differences from Build Cache.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): `ValueSource`, environment/file/process values, `BuildService` caveats, unsafe `Project`/Gradle references in task actions.
- [Gradle — Debugging Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_debugging.html): invalidation reasons and converting eager env access into lazy providers.
- [Gradle — Using Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html): `BuildService`, `ServiceReference`, `Internal` + `usesService`, `maxParallelUsages`, `AutoCloseable`, and lifecycle.
- [Gradle — ValueSource API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.provider/-value-source/index.html): generic parameters, `obtain()`, and config-cache input semantics.
- [Gradle — Provider API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html): deferred values, transformations, and Configuration Cache representation.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): `@Input`/`@OutputFile`, local up-to-date, and tracking.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task output caching and `@CacheableTask`.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): task input/output ownership and lazy design.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests for custom Gradle plugins/tasks.
