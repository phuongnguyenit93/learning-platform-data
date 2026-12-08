# When `get()`, `finalizeValue()`, and `disallowChanges()` Matter in Gradle

## 1. Goal: Lazy Configuration with Consistent Values

Gradle uses the **Provider API** to represent data that does not need immediate computation and to pass data among extensions, tasks, the environment, and outputs of other tasks. In Kotlin DSL (`build.gradle.kts`), three operations are very easy to confuse:

- `get()`: **reads the current value** from a `Provider<T>` or `Property<T>`. Reading may force the data source to compute; a regular `get()` **does not lock** a `Property`.
- `finalizeValue()`: **computes the final value right now**, severs tracking of upstream `Provider` sources, and **disallows further edits** to the property.
- `disallowChanges()`: **forbids direct edits to the property from now on**, yet **does not compute** the value immediately; an upstream `Provider` source can still yield updated values until the property is actually finalized.

Two related methods must be understood to pick the right timing:

- `finalizeValueOnRead()`: marks that **the next value read** will compute and lock the value; before that read, it remains configurable unless blocked by `disallowChanges()`.
- `disallowUnsafeRead()`: blocks reading while the value is still unsafe during configuration, letting plugins finish configuring; when validly read afterward, the value is finalized as well.

The central exercise is: **where in the Gradle lifecycle should these calls live so we do not force values too early, do not lock out other plugins before configuration finishes, and do not let two consumers observe two different values?**

This lesson uses Kotlin DSL, the Gradle Wrapper, and runnable examples on modern Gradle. Each standalone illustrative program can be placed in `build.gradle.kts` of a test project alongside a minimal `settings.gradle.kts`:

~~~kotlin
rootProject.name = "provider-lifecycle-lab"
~~~

Run from the root with `./gradlew` (Linux/macOS) or `.\gradlew.bat` (Windows). Top-level `println` statements in build scripts are solely to **illustrate configuration timing**; do not expect them as operational logging in every build when Configuration Cache is enabled.

## 2. Distinguishing `Provider<T>` and `Property<T>`

`Provider<T>` is an interface for **querying** a value of type `T`. It can represent a static value, data from an environment variable or Gradle property, `map`/`flatMap` transformations, a task output, or a chain depending on other providers. A Provider need not have a value at declaration time; it may remain unknown until a task executes.

`Property<T>` extends `Provider<T>` and allows **configuring the value source** via `set(...)`, `convention(...)`, or related APIs. Configurable properties expose lifecycle controls `finalizeValue`, `finalizeValueOnRead`, and `disallowChanges` through `HasConfigurableValue`. A plain `Provider<T>` is meant for reading/transforming and does not expose `set` or finalization methods by default.

Example:

~~~kotlin
val source = objects.property(String::class.java)
source.convention("development")

val selected: org.gradle.api.provider.Provider<String> =
    source.map { it.uppercase() }

tasks.register("explainProvider") {
    doLast {
        println("VALUE=" + selected.get())
    }
}
~~~

In this example:

- `source` is a `Property<String>`, which can be changed via `source.set("production")` during configuration.
- `selected` is a `Provider<String>` created via `map`, depending on `source`. Simply declaring the provider **does not trigger** the transformation immediately.
- `selected.get()` inside `doLast` reads the value when the action runs; if `source` was not modified, the output line is `VALUE=DEVELOPMENT`.
- This snippet only illustrates the model; for Configuration Cache–compatible tasks in real projects, use **annotated task input properties** instead of capturing build script variables, as shown in the complete example in section 8.

### Conventions and Explicit Values

`convention(value)` is a **default value**, typically set by a plugin beforehand so users can override it. `set(value)` or `set(provider)` assigns an explicit source/value to the property and takes priority over conventions. When no explicit value exists, the convention is used; when `set` updates the source, subsequent queries can reflect the new value if not yet finalized.

~~~kotlin
val mode = objects.property(String::class.java)
mode.convention("dev")
println(mode.get())      // dev

mode.set("prod")
println(mode.get())      // prod
~~~

Both top-level `println` calls run during **configuration** whenever the build script is evaluated. For study examples, you can run `./gradlew -q help --no-configuration-cache` to force configuration re-evaluation; beyond the script's own output, Gradle may print other notices.

## 3. Comparison Table of Five Key Operations

| Operation | Computes/Queries Source Immediately? | Locks `set`/`convention`? | Continues Tracking Upstream `Provider`? |
| --- | --- | --- | --- |
| `property.get()` | **Yes**, at read time, if needed. | **No**, for normal properties without another locking mechanism. | **Potentially** on subsequent reads; do not assume `get` snapshots an immutable value. |
| `property.finalizeValue()` | **Yes**, immediately upon calling. | **Yes**, from the moment of calling. | **No**; source is replaced with the computed value. |
| `property.disallowChanges()` | **No**, not merely from calling this method. | **Yes**, forbids direct edits to the property. | **Yes**, until the property is finalized. |
| `property.finalizeValueOnRead()` | **Not yet**, waits for the next value read. | **After the finalizing read**; configurable beforehand unless locked separately. | **Yes before the read**, **no after finalization**. |
| `property.disallowUnsafeRead()` | **Not yet**, blocks unsafe early reads. | Valid reads after configuration finalize the value. | Does not rely on early reads to lock source; protects configuration completion. |

This table describes **Property/HasConfigurableValue** behavior per Gradle's API. Do not generalize that every Java/Kotlin object or custom `Provider` supports locking methods. Nor does `finalizeValue` “deep-freeze” arbitrary objects: if the value is **a mutable object**, the property reference is fixed, yet contents of that object could still be mutated elsewhere.

Crucial takeaway: **`get()` is a read, `disallowChanges()` locks the write door, and `finalizeValue()` both snapshots the value and locks the write door.** Mastering these three meanings prevents most premature-locking bugs.

## 4. `get()`: Read When You Actually Need the Value

`get()` queries a provider's value at **the time the call executes**. If the provider has no value, `get()` throws `IllegalStateException`; it never invents a default value. If the source is a lazy computation (`map`, `flatMap`), reading can trigger that computation. Whether a provider caches/memoizes results depends on its implementation and Configuration Cache behavior; do not assume every `get()` hits file/network I/O once, or always recomputes.

**Example showing `get()` does not auto-finalize** — the snippet below is a standalone `build.gradle.kts`:

~~~kotlin
val upstream = objects.property(String::class.java)
upstream.set("version-1")

val downstream = objects.property(String::class.java)
downstream.set(upstream)

println("A=" + downstream.get())

upstream.set("version-2")
println("B=" + downstream.get())

downstream.set("manual")
println("C=" + downstream.get())
~~~

Run:

~~~bash
./gradlew -q help --no-configuration-cache
~~~

Lines printed by the script:

~~~text
A=version-1
B=version-2
C=manual
~~~

Explanation: `downstream.set(upstream)` establishes a source link. Reading `downstream.get()` at A does not lock `downstream`; when `upstream.set(...)` changes to `version-2`, read B reflects the updated source. After `downstream.set("manual")`, the upstream source is replaced with a direct value; C reads `manual`. For providers backed by computations or external sources, exact evaluation timing may vary, yet the core principle—**`get` is not `finalizeValue`**—holds.

**Why avoid calling `get()` too early during configuration?**

~~~kotlin
val selectedMode: String =
    providers.gradleProperty("mode").orElse("dev").get()
~~~

This line fetches `mode` **as soon as the script is configured**. If only one task needs `mode`, reading early can:

- Force a data source/provider pipeline to compute even when that task does not run.
- Turn task-only data into a **configuration input**, contributing to Configuration Cache invalidation whenever the value changes.
- Fail when the source can only supply a value at execution time, such as depending on another task's output.
- Snapshot into a script `String` variable that no longer tracks upstream updates occurring later in configuration.

Instead, keep the provider:

~~~kotlin
val selectedMode = providers.gradleProperty("mode").orElse("dev")
~~~

Then wire that provider into a `Property<String>` on the task that needs it. Inside the task action, read the declared input. This optimizes both **correctness** and **performance**; `get()` itself is not wrong—the mistake is **reading before it is actually needed**.

## 5. `finalizeValue()`: Lock Value Immediately and Cut Source Tracking

`finalizeValue()` performs two actions at the exact same moment:

1. **Queries** the property's current value (including upstream providers if the property is backed by one).
2. **Retains that value as final**; upstream providers are no longer tracked, and any direct modification calls such as `set(...)`/`convention(...)` are rejected.

Standalone example:

~~~kotlin
val upstream = objects.property(String::class.java)
upstream.set("v1")

val frozen = objects.property(String::class.java)
frozen.set(upstream)

upstream.set("v2")
frozen.finalizeValue()

println("BEFORE=" + frozen.get())

upstream.set("v3")
println("AFTER=" + frozen.get())
~~~

When running `./gradlew -q help --no-configuration-cache`, script output:

~~~text
BEFORE=v2
AFTER=v2
~~~

At `frozen.finalizeValue()`, `frozen` reads `v2` and **stops tracking `upstream`**. Calling `upstream.set("v3")` afterward still succeeds because `upstream` is unlocked, yet does not change `frozen`.

Try adding a line **after finalization**:

~~~kotlin
frozen.set("v4") // IllegalStateException: property is already locked.
~~~

This is an **intentionally failing snippet**—do not keep it in a build meant to pass. Gradle throws at configuration time because the property is already final. When debugging, identify **who finalized early** and which `set`/`convention` call ran afterward.

### When Is `finalizeValue()` Actually Needed?

- A plugin has received all configuration and must guarantee every downstream consumer observes **one consistent snapshot**, preventing drift between input/output calculation and action execution.
- A value/path will be used to structure tasks or outputs and cannot tolerate source changes beyond that point.
- In a plugin API, the author defines a **clear boundary**: after this step, further configuration is disallowed.

However, **do not finalize inside a plugin's `apply` block or right when creating an extension** if users or other plugins still need to configure it. Finalizing too early leads to `Cannot change value of a finalized property`. For task input properties, Gradle **automatically finalizes when task execution starts** under normal rules; in many cases, build authors do not need to call `finalizeValue` manually.

### Final Does Not Mean Deeply Immutable

Suppose `Property<MutableList<String>>` holds a mutable list: `finalizeValue()` locks **the property's value reference**, yet does not necessarily prevent other code from mutating **elements inside that list**. For a sound, cacheable Gradle model, prefer `ListProperty<String>`, `SetProperty<String>`, and `MapProperty<K,V>` with element-level APIs and semantically immutable inputs rather than sharing untracked mutable objects.

## 6. `disallowChanges()`: Stop Direct Edits While Keeping Providers Lazy

`disallowChanges()` **does not call upstream to evaluate the value** and **does not sever links to providers**. It only locks the direct mutation API on **the target property**. The upstream provider source can continue yielding updated values until the property is finalized.

Standalone example:

~~~kotlin
val upstream = objects.property(String::class.java)
upstream.set("alpha")

val downstream = objects.property(String::class.java)
downstream.set(upstream)
downstream.disallowChanges()

println("A=" + downstream.get())

upstream.set("beta")
println("B=" + downstream.get())

downstream.finalizeValue()
upstream.set("gamma")
println("C=" + downstream.get())
~~~

When running `./gradlew -q help --no-configuration-cache`, script output:

~~~text
A=alpha
B=beta
C=beta
~~~

Explanation:

- `downstream.disallowChanges()` blocks `downstream.set("...")` immediately upon calling, whereas `upstream` is **a separate property**, still unlocked.
- Line B observes `beta` because `downstream` still tracks `upstream`.
- Only at `downstream.finalizeValue()` does it snapshot `beta`. Line C retains `beta` even after `upstream` becomes `gamma`.

If you insert the following **after `disallowChanges()`**:

~~~kotlin
downstream.set("other") // IllegalStateException; illustrates an invalid call.
~~~

the call is rejected. The fact that `upstream` can still change is **not a loophole** to bypass locks and tweak `downstream` with `set`; it is a property of provider dataflow. Do not abuse mutable upstreams if the build requires a fixed value: finalize at the right time with `finalizeValue` or `finalizeValueOnRead`.

**When to use `disallowChanges()`?** When a plugin has finished selecting **the data source** (e.g., an output file provider, environment variable, or another task's result) and wants to prevent callers from swapping in another source, without wanting or being able to compute the value immediately. This is also useful for sources that are expensive to compute or only available later.

## 7. `finalizeValueOnRead()`: Finalize on the First Read

`finalizeValueOnRead()` enables **“finalize-on-read” mode**. Unlike `finalizeValue()`, it **does not compute the value when called**. Before the first read, the property keeps tracking its source and remains configurable unless locked separately; upon reading, Gradle snapshots and locks the value.

Standalone example:

~~~kotlin
val upstream = objects.property(String::class.java)
upstream.set("one")

val target = objects.property(String::class.java)
target.set(upstream)
target.finalizeValueOnRead()

upstream.set("two")
println("FIRST=" + target.get())

upstream.set("three")
println("SECOND=" + target.get())
~~~

Script output when running `./gradlew -q help --no-configuration-cache`:

~~~text
FIRST=two
SECOND=two
~~~

Because reading `target.get()` at `FIRST` finalized `two`, changing `upstream` afterward does not alter `SECOND`. Calling `target.set("other")` after that read throws an error because the property is final.

A helpful combination in plugins:

~~~kotlin
someProperty.disallowChanges()
someProperty.finalizeValueOnRead()
~~~

This is a **snippet meant for a context where `someProperty` is already declared**. It expresses: the final **source** has been chosen and source replacement is forbidden right now, yet the **value** itself is computed only when a consumer actually needs it. This is a clean alternative to `finalizeValue()` when values are expensive or only ready at task execution.

**Timing warning:** if after calling `finalizeValueOnRead()` you accidentally call `get()` during configuration, you trigger finalization **right then**. The “OnRead” flag does not automatically push reads to execution. Similarly, a consumer calling `getOrNull()` or Gradle internals querying the value may force evaluation; avoid casual test reads when trying to keep a source lazy.

## 8. Complete Task Example: Putting `get()` Inside `@TaskAction`

The standard pattern is defining a task with **input properties**, wiring providers during configuration, and reading values inside the task action. Below is a **complete standalone `build.gradle.kts`** on Gradle with Kotlin DSL:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintMode : DefaultTask() {
    @get:Input
    abstract val mode: Property<String>

    @TaskAction
    fun printMode() {
        println("MODE=" + mode.get())
    }
}

tasks.register<PrintMode>("printMode") {
    mode.convention(
        providers.gradleProperty("mode").orElse("dev")
    )
}
~~~

Run:

~~~bash
./gradlew -q printMode --no-configuration-cache
./gradlew -q printMode -Pmode=production --no-configuration-cache
~~~

The two lines printed by the task action are respectively:

~~~text
MODE=dev
MODE=production
~~~

Explanation:

1. `providers.gradleProperty("mode")` supplies the value from `-Pmode=...` without calling `get()` inside `tasks.register`.
2. `orElse("dev")` maintains a **fallback provider** if the user does not supply `mode`.
3. `mode.convention(provider)` specifies the default value. Other scripts/plugins can override via `mode.set(...)` before Gradle finalizes it.
4. `@get:Input` declares `mode` as task input data so Gradle knows when the value changes.
5. `@TaskAction` reads `mode.get()` only when the task executes. During task execution setup, Gradle typically already locks input properties so consumers cannot see inconsistent values.

Here we do not force `mode.finalizeValue()` inside `tasks.register`. Doing so would prematurely lock the property if another plugin or the user still wants to customize the task. For tasks producing files, also declare `@OutputFile`/`@OutputDirectory` when appropriate; a console-printing task like this example has no outputs for up-to-date checks, so its action runs on every requested invocation. Run `./gradlew -q printMode --configuration-cache` twice to observe Configuration Cache reuse without capturing `project` inside the action.

This is the **standard pattern for data used at execution time**. Certain data must decide the task graph during configuration; in those cases, reading early intentionally is fine as long as Gradle tracks the input source. Do not mechanically apply a rule that “every `get()` must sit inside a task action.”

## 9. Why `get()` Inside `tasks.register { }` Is Still an Early Read

~~~kotlin
tasks.register<PrintMode>("printMode") {
    val chosen = providers.gradleProperty("mode").orElse("dev").get()
    mode.set(chosen)
}
~~~

This is a **suboptimal variant**, assuming `PrintMode` is defined as in section 8. The `tasks.register { ... }` block is a **task configuration action** executed when Gradle configures the task, **not** task execution. Calling `get()` here computes the value when configuring the task instead of keeping the provider. If `mode` is set later by another plugin or produced by another task, reading here happens earlier than intended.

Write instead:

~~~kotlin
tasks.register<PrintMode>("printMode") {
    mode.set(providers.gradleProperty("mode").orElse("dev"))
}
~~~

Do not place both fragments simultaneously in the same file if both register `printMode`. `tasks.register` **defers task realization/configuration**; inside that configuration action, still only wire the model rather than calling `get()` when the value is not genuinely needed to build the model. Likewise, moving `get()` from top-level into `afterEvaluate` does not turn it into an execution-time read.

### Wiring Values from File-Producing Tasks

For task A's output, do not write `val file = producerTask.get().outputFile.get().asFile` during configuration just to pass it to task B. That realizes the task and resolves the value early, potentially reading outputs before creation.

Use the provider from task A as an **input** of task B (appropriate `RegularFileProperty` or `ConfigurableFileCollection`). Gradle can propagate task dependency metadata through the provider to order producer before consumer. If an API cannot infer the dependency, use `dependsOn` deliberately. Access the file only inside `@TaskAction` once the task graph is built. This differs from locking early with `finalizeValue()`: finalizing neither creates files, runs the producer task, nor replaces task dependencies.

## 10. `disallowUnsafeRead()`: When Reading During Configuration Is Too Early

`disallowUnsafeRead()` is meant for properties whose value **should not be read before project configuration completes**, giving other plugins a chance to finish configuring. After that phase, a valid query finalizes the value on read. Plugins can use this API to guard extensions configured across multiple plugins.

**Illustrative plugin snippet**, not a complete build script:

~~~kotlin
val configuredPath = objects.property(String::class.java)
configuredPath.convention("default")
configuredPath.disallowUnsafeRead()
~~~

If `configuredPath.get()` is added right away while **the project is still configuring**, Gradle can throw an unsafe-read error. This call does not guarantee the value is readable across every configuration callback; callers should wire the provider to a task input instead of reading it there.

Distinction:
- `disallowChanges`: **forbids direct source edits**, without actively blocking reads during configuration.
- `disallowUnsafeRead`: **forbids reads while values may still be unstable during configuration**, and finalizes upon a valid read.
- `finalizeValueOnRead`: marks that **the first read finalizes**, without targeting early-read prevention the way `disallowUnsafeRead` does.
- `finalizeValue`: locks immediately, potentially too early if users or other plugins are still configuring.

Most standard plugins only need `Property`, `convention`, and task inputs; not every extension requires calling `disallowUnsafeRead()` manually.

## 11. Build Lifecycle Timing: Before and After Configuration

| Stage | Typically Reasonable Action | Action Requiring Caution |
| --- | --- | --- |
| Plugin applied | Create extension; set `convention(provider)` for defaults. | Calling `get()` for unneeded data; `finalizeValue()` preventing user overrides. |
| `build.gradle.kts` configuring tasks | `tasks.register`, `mode.set(provider)`, wire outputs/inputs. | Calling `get()` on task outputs or `finalizeValue()` inside callbacks while other plugins participate. |
| After all participants chose sources | Optional `disallowChanges()` if plugin API forbids changing sources. | Finalizing immediately if upstream lacks a value or computation is still expensive. |
| When consumer genuinely needs value | Read provider; use `finalizeValueOnRead()` if a stable snapshot after first read is needed. | Assuming `get` auto-freezes properties or repeated source calls always match. |
| Task about to start/starting execution | Gradle manages task property finalization; task action calls `get()` on inputs. | Modifying inputs in task actions after Gradle already fingerprinted/cached inputs. |

Important point: Gradle's configuration/execution boundary does not always coincide exactly with finalization of **every** property you create. An extension property can live past configuration and be held by a plugin until needed; task input properties are managed more strictly by Gradle when execution starts.

When multiple plugins configure the same extension, order matters. For example, plugin A sets a default, plugin B overrides it, and the user's build script customizes it last; if plugin A calls `finalizeValue()` immediately on apply, both B and the user can fail even with valid configuration. Design public extensions to **allow configuration first, lock near usage**, or rely on natural task input finalization.

## 12. Reading Absent Values: `getOrNull`, `getOrElse`, `isPresent`

`get()` requires the provider to have a value:

~~~kotlin
val missing = objects.property(String::class.java)
println(missing.get()) // Can throw IllegalStateException because no value is set.
~~~

This is an **intentionally failing snippet**, not to be combined with runnable success examples. For optional sources, Gradle offers:

~~~kotlin
val optional = providers.gradleProperty("optionalLabel")

val valueOrNull: String? = optional.orNull
val valueOrDefault: String = optional.getOrElse("unknown")
val present: Boolean = optional.isPresent

val lazyFallback: org.gradle.api.provider.Provider<String> =
    optional.orElse("unknown")
~~~

In Kotlin DSL, `orNull` is property-style access for `getOrNull()`. `getOrElse("unknown")` **reads immediately** to return a `String`, whereas `orElse("unknown")` returns **a new Provider** with a fallback to pass onward into task inputs. `isPresent` checks whether a value exists, yet for some providers this check may still evaluate the source: do not treat it as a zero-cost “peek” that never affects laziness.

If a `Property` has `finalizeValueOnRead()` set, queries inspecting or retrieving its value can participate in finalization depending on API and source, so avoid “test reads” before you intend to lock. If a required property is missing, it is better to fail clearly at usage time or declare an appropriate convention rather than masking it with `getOrNull() ?: ""` and silently producing an invalid empty configuration.

## 13. Configuration Cache and Build Cache: Consequences of Early Reads

### Configuration Cache

Configuration Cache can store the configuration model so subsequent runs **skip configuration** when relevant inputs do not change. Gradle can store providers by **value** or by **computation**, depending on source and context; certain environment/file providers are tracked as configuration inputs.

- `get()` during configuration can force early source computation, do unnecessary work for unrequested tasks, or pull source values into configuration inputs.
- `finalizeValue()` during configuration snapshots a value at that point. If only task execution needs it, that is usually too early.
- `disallowChanges()` locks source assignment **without** evaluating upstream; helps preserve a lazy model once a plugin settles on a source.
- `finalizeValueOnRead()` keeps computation lazy until a consumer reads it. Watch out for any consumer accidentally querying during configuration.
- When sources come from `providers.gradleProperty`/`environmentVariable` or Gradle-supported APIs, Gradle can track changes accurately. Do not read `System.getenv` inside an arbitrary `providers.provider { ... }` assuming it is always Configuration Cache–friendly; the provider kind and captured state determine behavior.

### Build Cache and Up-to-Date Checks

Build Cache stores outputs of eligible tasks with declared inputs and outputs. An `@Input` backed by `Property<String>` feeds directly into Gradle's input fingerprint. If a task action runs `mode.set("new")` and then `mode.get()`, it can both fail because the input is already final and diverge from the data Gradle used to compute the cache key. **Do not modify inputs inside task actions**; compute outputs from finalized inputs.

Conversely, calling `get()` on a task input inside its action is completely normal and expected. Do not think you must manually call `finalizeValue()` before every `get()`. Properly declaring inputs/outputs and wiring providers matters far more than premature property-locking tricks.

## 14. Plugin Example: Convention, Override, Lock

Suppose a plugin creates a `releaseSettings` extension and users want to override a value:

~~~kotlin
// Configuration logic example, not a standalone build file.
val channel = objects.property(String::class.java)
channel.convention("snapshot")

// User or another plugin can still override:
channel.set("release")

// Only once agreed not to allow replacing the source:
channel.disallowChanges()

// If a snapshot is needed later:
channel.finalizeValueOnRead()
~~~

In this example, `channel` is not computed when `disallowChanges()` is called. If upstream is a provider rather than a literal string, it continues evaluating on demand until the finalizing read. If `channel.finalizeValue()` replaced the last line, the snapshot would happen **immediately at configuration**, and a provider available only at execution might not be ready yet.

**Do not add locking calls by default to every `Property`.** Public extension APIs need user customization; plugins should lock inputs at actual usage boundaries. For task inputs, Gradle handles that automatically when task execution begins. In a plugin where multiple tasks consume the same extension, wire `mode.set(extension.channel)` so each task receives the value via provider rather than copying `extension.channel.get()` during configuration.

## 15. Effect on `ListProperty`, `MapProperty`, and File Properties

The `finalizeValue`/`finalizeValueOnRead`/`disallowChanges` trio is not limited to `Property<String>`. It is also available on configurable properties such as `ListProperty<T>`, `SetProperty<T>`, `MapProperty<K,V>`, `RegularFileProperty`, and `DirectoryProperty`.

List example:

~~~kotlin
val flags = objects.listProperty(String::class.java)
flags.add("a")
flags.add("b")
flags.disallowChanges()

// flags.add("c") will be rejected because flags has disallowChanges().
println(flags.get()) // [a, b]
~~~

Notes:
- `disallowChanges` locks property/collection mutation methods such as `add`, `addAll`, `put`... (depending on type); however, if the source is a collection provider, that upstream source can still change prior to finalization.
- `finalizeValue` on `ListProperty` queries attached element providers and stops tracking them; it does not necessarily make mutable elements themselves immutable.
- `RegularFileProperty.get()` returns a file location object; **reading a file property is not reading file contents** and does not create the file. Keep path providers, file-content providers, and task outputs distinct.
- If a file is produced by task A, pass the output provider to task B; **do not** call `finalizeValue()` on a path expecting Gradle to automatically run A or guarantee the file exists.

## 16. Common Errors and Fixes

| Error / Symptom | Cause | Resolution |
| --- | --- | --- |
| `Cannot change value of a finalized property` | `finalizeValue` or `finalizeValueOnRead` followed by a locking read occurred before `set` ran. | Locate the first finalization/read; reorder configuration and lock only at usage boundaries. |
| `The value for this property is final and cannot be changed` | Task input was finalized by Gradle before execution or locked early by a plugin. | Do not mutate inputs inside `@TaskAction`; configure via providers before execution. |
| `Cannot change the value of a property that has been disallowed changes` | `disallowChanges` was called prior to `set`/`convention`. | Finish configuring sources before locking; if other plugins need to override, do not lock yet. |
| `get()` throws when provider has no value | No `set`/`convention`, missing env var, or output not ready. | Set defaults with `convention` or `orElse`; for task outputs, wire providers and dependencies properly. |
| Upstream value changed yet downstream stayed the same | Downstream already called `finalizeValue` or finalized on its first read. | Inspect locking timing; avoid locking early if updates before execution must propagate. |
| `disallowChanges()` called yet downstream still changed | It locks only direct edits, **not** an upstream snapshot. | If an unchanging value is needed, use `finalizeValue` or `finalizeValueOnRead` appropriately. |
| `finalizeValueOnRead()` still evaluates during configuration | Something called `get()`/queried the value prior to execution. | Remove early reads; wire provider to task input or use lifecycle-safe APIs. |
| `get()` inside `tasks.register { }` slows down the build | Action in `register` is still task configuration and can realize providers early. | Replace `mode.set(provider.get())` with `mode.set(provider)`. |
| Task action uses `project` to look up properties | Accessing Project model at execution can break Configuration Cache compatibility. | Pass configuration data via `@Input Property<T>`, then call `get` in the action. |
| Cache hit/miss causes configuration logs to differ | Configuration Cache skips script evaluation on cache hits. | Do not rely on `println` in configuration as mandatory task signals; log inside task actions. |
| Output created before task runs due to `get`/configuration code | Side effect placed in provider transformer or configuration code. | Keep transformers pure; avoid file/network writes outside task actions with declared inputs/outputs. |
| Called `finalizeValue()` yet mutable object still mutated | Finalization locks the property reference, not deep-freezing objects. | Avoid sharing mutable objects; use typed collection properties and immutable data models. |

Exact error message strings vary by Gradle version and context; focus on identifying **which lock ran before which edit**, along with when the provider was read.

## 17. Step-by-Step Debugging Workflow for Value-Locking Timing

1. **Identify the failing property**: extension/task input name, `Property`/`RegularFileProperty` type, and where it is created.
2. **Find all configuration sources**: `convention`, `set`, `value`, `add`/`put`, and other plugins/build scripts touching the same property.
3. **Find all read sites**: `get`, `getOrNull`, `getOrElse`, `isPresent`, `map` transformations queried indirectly, or Gradle reading task inputs.
4. **Find all lock sites**: `finalizeValue`, `finalizeValueOnRead`, `disallowChanges`, `disallowUnsafeRead`, and when task execution starts.
5. **Lay out the timeline**: “set source → other plugins override → `disallowChanges` if needed → consumer reads/finalizes.” Avoid locking before valid overrides.
6. **Test each example standalone** via `./gradlew -q help --no-configuration-cache` when verifying script-level code; isolate intentionally failing snippets so you know exactly which error triggers.
7. **Test a real task** via `./gradlew printMode -Pmode=production --configuration-cache` twice, confirming the action reads the expected input and Gradle reports no compatibility issues.
8. **Check necessity**: if Gradle already finalizes task inputs automatically, do you truly need manual lock calls in the plugin? If only preventing **source** changes while keeping data lazy, use `disallowChanges`.
9. **Avoid sloppy workarounds**: do not replace `get` with `getOrNull` just to hide missing data, do not remove `@Input` to dodge errors, and do not toggle Configuration Cache off as a fix for lifecycle bugs.

Verification commands:

~~~bash
./gradlew -q help --no-configuration-cache
./gradlew -q printMode --no-configuration-cache
./gradlew -q printMode -Pmode=production --no-configuration-cache
./gradlew printMode -Pmode=production --configuration-cache
./gradlew printMode -Pmode=production --configuration-cache
~~~

In the `PrintMode` example, both commands with `-Pmode=production` are expected to print `MODE=production` when the action executes. Whether Configuration Cache reports reused or invalidated depends on the build and environment; do not assume identical task output guarantees a cache hit.

## 18. Code Review Checklist

- [ ] Property has the exact right type and sensible `convention`; users/other plugins still have a chance to override before locking.
- [ ] `get()` is used only when the value is genuinely needed; for task inputs, providers are wired at configuration and read in task actions.
- [ ] `get` is not equated with finalization; `disallowChanges` is not equated with snapshotting.
- [ ] `finalizeValue()` is called only after all valid configuration has finished and the value must be locked **immediately**.
- [ ] `finalizeValueOnRead()` is used when locking **at read time** is desired, with unexpected early reads guarded against.
- [ ] `disallowChanges()` is used when **the source** must be locked while allowing upstream providers to continue functioning.
- [ ] Task inputs are not manually locked too early; Gradle normally auto-finalizes them when task execution begins.
- [ ] `@Input`, `@InputFile`, `@OutputFile`, etc. accurately reflect data used/generated by the task.
- [ ] Task outputs are never queried before the producer runs, and finalization is not used as a substitute for task dependencies.
- [ ] Shared mutable objects are not sent through providers expecting finalization to deep-freeze them.
- [ ] Tested cache hits/misses, absent sources, and changed inputs rather than only running once with defaults.

## 19. Self-Check Questions

1. **Does `p.get()` automatically forbid subsequent `p.set(...)` calls?** No, if `p` is a normal property without another finalization/locking mechanism. `get` reads the value at call time.
2. **Does `p.finalizeValue()` keep tracking its provider source?** No. It snapshots the value, drops the source, and forbids modifying the property.
3. **Does `p.disallowChanges()` eagerly evaluate an expensive provider?** No. It blocks direct mutations while letting upstream supply the value when needed.
4. **When `p` has `disallowChanges` and the upstream source changes, can `p.get()` reflect the change?** Yes, prior to finalization and if the source provider actually yields a new value.
5. **Does `p.finalizeValueOnRead()` guarantee no finalization happens during configuration?** No. If something reads during configuration, that read can lock the value immediately.
6. **What does `get()` on an absent provider do?** Throws an exception; for defaults, use `orElse`/`convention` as appropriate.
7. **Is calling `get()` inside `tasks.register { }` execution or configuration?** It happens when the task is configured/realized, not inside `@TaskAction`/`doLast`.
8. **Should a task input property be modified inside `@TaskAction` after Gradle computes cache fingerprints?** No. Task actions read declared inputs and produce outputs without mutating inputs.
9. **Does `finalizeValue()` turn any mutable object into an immutable one?** No. It locks the property reference without deep-freezing inner objects.
10. **To lock the source immediately while deferring value computation until needed, what should you use?** `disallowChanges()`; optionally combined with `finalizeValueOnRead()` if you want to snapshot on the first read.

## Official Documentation

- [Gradle — Configuring Tasks Lazily / Provider API](https://docs.gradle.org/current/userguide/lazy_configuration.html): `Property`, `Provider`, `set`, `convention`, lazy evaluation, and value locking.
- [Gradle Java API — Provider](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html): `get`, `getOrNull`, `getOrElse`, `isPresent`, `map`, `flatMap`, and semantics.
- [Gradle Java API — Property](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Property.html): `set`, `convention`, `finalizeValue`.
- [Gradle Java API — HasConfigurableValue](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/HasConfigurableValue.html): `finalizeValue`, `finalizeValueOnRead`, `disallowChanges`, `disallowUnsafeRead`, and execution-time locking rationale.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): stored/reused configuration, inputs, and build logic compatibility.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@TaskAction`, input/output annotations, task caching.
