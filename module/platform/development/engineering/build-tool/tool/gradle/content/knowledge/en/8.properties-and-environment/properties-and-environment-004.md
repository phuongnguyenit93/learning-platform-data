# Reading Values with `providers.gradleProperty` and `providers.environmentVariable`

## 1. Problem: One Build, Multiple Environments

A Gradle project often needs different configuration between a developer's machine and CI: environment names, artifact names, log levels, SDK paths, test service endpoints, or authentication credentials. These values should not be hardcoded inside `build.gradle(.kts)`.

For example, a local machine might run a task with `audience=developers` and `APP_CHANNEL=local`, while CI passes `audience=ci-team` and `APP_CHANNEL=ci`. Gradle provides the **Provider API** to describe value sources, defer reading, and wire those values into task configuration:

~~~kotlin
// build.gradle.kts
val audience = providers.gradleProperty("audience").orElse("developers")
val channel = providers.environmentVariable("APP_CHANNEL").orElse("local")
~~~

Both variables above have type `Provider<String>`. They are **not** two `String` values eagerly read at declaration time.

Keep this fundamental difference in mind:

- `providers.gradleProperty("audience")` looks up the **Gradle project property** named `audience` from build-level sources supported by Gradle, such as `-Paudience=...` or `gradle.properties`.
- `providers.environmentVariable("APP_CHANNEL")` looks up an **environment variable of the Gradle process** named `APP_CHANNEL`. It does not automatically read `.env` files.
- Both return a `Provider<String>`, enabling data wiring to other tasks/properties. When no source exists, the provider **has no value**; the Provider object itself still exists.
- `orElse("...")` creates a provider with a fallback value when the source is absent; by contrast, an empty string is still treated as a **present** value.

This lesson focuses on reading those two sources, transforming and passing values into tasks properly, and avoiding common pitfalls with the configuration cache, CI, and sensitive information.

## 2. Distinguishing Four Easily Confused Concepts

| Concept | Example | Which Approach to Use? |
| --- | --- | --- |
| Gradle project property | `-Paudience=team`, `audience=team` line in `gradle.properties` | `providers.gradleProperty("audience")` |
| OS environment variable | `APP_CHANNEL=ci` passed from shell/CI | `providers.environmentVariable("APP_CHANNEL")` |
| JVM system property | `-Ddemo.mode=preview` | `providers.systemProperty("demo.mode")` |
| Extra property attached to Project | `extra["customLabel"] = "x"` | `extra`/`findProperty` APIs when genuinely needed; **do not** treat as a `providers.gradleProperty` source |

**Naming similarity creates no automatic conversion.** If you set `APP_CHANNEL=ci` in the shell, `providers.gradleProperty("APP_CHANNEL")` cannot read it simply because the names match. If you put `audience=team` in `gradle.properties`, `providers.environmentVariable("audience")` cannot read that line.

There is one **dedicated conversion convention**: an environment variable prefixed with `ORG_GRADLE_PROJECT_` can supply the corresponding **Gradle project property**. For example, `ORG_GRADLE_PROJECT_audience=team` lets `providers.gradleProperty("audience")` resolve `team`. This feature is specific to project properties; it does not mean every environment variable automatically becomes a project property.

Besides this lesson's two primary functions, `providers.systemProperty("demo.mode")` is useful when reading a JVM system property. Do not use `System.getenv(...)` to read a JVM system property or `System.getProperty(...)` to read an OS environment variable: they are two distinct namespaces.

## 3. Basic Syntax in Groovy DSL and Kotlin DSL

### 3.1. Kotlin DSL (`build.gradle.kts`)

~~~kotlin
val targetProvider = providers.gradleProperty("target")
val regionProvider = providers.environmentVariable("APP_REGION")

val targetWithFallback = targetProvider.orElse("dev")
val regionWithFallback = regionProvider.orElse("local")
~~~

`val` declares a Kotlin reference; it does not necessarily fetch the actual value. `providers` is Gradle's `ProviderFactory` in the build script context.

Type reference table:

| Expression | Type and Meaning |
| --- | --- |
| `providers.gradleProperty("target")` | `Provider<String>`; may have no value |
| `providers.environmentVariable("APP_REGION")` | `Provider<String>`; may have no value |
| `provider.orElse("dev")` | New `Provider<String>` with a fallback value |
| `provider.get()` | `String` if present; throws an error if absent |
| `provider.orNull` | `String?`; evaluates to `null` if absent |
| `provider.isPresent` | `Boolean` indicating whether the provider has a value when queried |
| `provider.getOrElse("dev")` | `String` resolved at the moment of invocation |
| `provider.map { ... }` | New Provider holding a lazily transformed value when the source exists |

In Kotlin DSL, to preserve laziness, **hold onto the Provider object** or wire it to a Gradle `Property<T>`. Calling `get()`/`orNull`/`getOrElse(...)` reads the value immediately at the call site; placing such calls at the script's top level demands the data during configuration.

### 3.2. Groovy DSL (`build.gradle`)

~~~groovy
def targetProvider = providers.gradleProperty('target')
def regionProvider = providers.environmentVariable('APP_REGION')

def targetWithFallback = targetProvider.orElse('dev')
def regionWithFallback = regionProvider.orElse('local')
~~~

Both DSLs share the same Provider API. Groovy uses `def` and allows single-quoted strings; Kotlin uses `val` and double-quoted strings. The names `gradleProperty`, `environmentVariable`, `orElse`, and their semantics are consistent.

### 3.3. Example Displaying Available Information

The following **illustrative snippet** can be placed into a valid `build.gradle.kts`:

~~~kotlin
val mode = providers.gradleProperty("buildMode").orElse("development")

tasks.register("printBuildMode") {
    doLast {
        println("mode=" + mode.get())
    }
}
~~~

Run:

~~~bash
gradle --quiet printBuildMode
gradle -PbuildMode=production --quiet printBuildMode
~~~

Assuming no `buildMode` exists from any other source, the stdout of the two runs is, respectively:

~~~text
mode=development
~~~

~~~text
mode=production
~~~

The example calls `get()` inside the task action so learners can see when the data is requested; for long-lived tasks and Configuration Cache compatibility, **the stricter pattern is wiring the Provider into an `@Input Property<String>` on the task**, as shown in the full example in Section 8. Never use `println` like this to expose tokens or passwords.

## 4. Where Does `providers.gradleProperty` Read Values From?

### 4.1. Sources Searched by Gradle

According to the Gradle `ProviderFactory` API, `providers.gradleProperty("key")` resolves a **build-level Gradle project property** from sources in precedence order:

| Precedence | Source | Example |
| --- | --- | --- |
| 1 — highest | CLI project property | `gradle -Ptarget=cli build` |
| 2 | JVM system property with prefix `org.gradle.project.` | `gradle -Dorg.gradle.project.target=jvm build` |
| 3 | Environment variable with prefix `ORG_GRADLE_PROJECT_` | `ORG_GRADLE_PROJECT_target=env` |
| 4 | `gradle.properties` in Gradle User Home | `~/.gradle/gradle.properties` |
| 5 | `gradle.properties` at the build root | `<root>/gradle.properties` |
| 6 | `gradle.properties` in the Gradle installation | Gradle distribution configuration file |

**A higher-precedence row wins** when the same key exists from multiple sources. For example, if the root file contains `target=root`, while the CLI passes `-Ptarget=cli`, the provider returns `cli`.

Note: `GRADLE_USER_HOME` can be configured to another directory; `~/.gradle` is simply the common default location. These sources and ordering are the rules of **`providers.gradleProperty`**; do not assume every Project property access API searches the exact same set of sources.

### 4.2. Declaring in `gradle.properties`

Example at build root:

~~~properties
# gradle.properties
target=developers
releaseChannel=preview
maxWorkersForDemo=4
~~~

Reading in `build.gradle.kts`:

~~~kotlin
val target = providers.gradleProperty("target")
val channel = providers.gradleProperty("releaseChannel").orElse("local")
val workerCount = providers.gradleProperty("maxWorkersForDemo")
    .map { it.toInt() }
    .orElse(2)
~~~

`gradle.properties` stores **text strings**. Thus `providers.gradleProperty("maxWorkersForDemo")` returns `Provider<String>`; to use it as an integer you must convert types via `map { it.toInt() }`, adding error checking if users may enter invalid input.

The values in the `gradle.properties` example are illustrative data, not global system defaults. Only keys recognized by Gradle as special properties (such as `org.gradle.jvmargs`) have built-in effects; an arbitrary key like `target` does not alter build behavior unless build logic uses it.

### 4.3. Passing from the CLI with `-P`

~~~bash
gradle -Ptarget=backend printBuildMode
~~~

`-Pkey=value` is the syntax to pass a **project property**. In the command above, if the task reads the key `buildMode`, then `-Ptarget` will **not** affect it; key names must match.

The right command for the task in Section 3.3 is:

~~~bash
gradle -PbuildMode=backend --quiet printBuildMode
~~~

Stdout:

~~~text
mode=backend
~~~

Multiple project properties can be passed using multiple `-P` flags:

~~~bash
gradle -PbuildMode=release -Ptarget=backend tasks
~~~

CLI `-P` is widely used in CI to pass ordinary values with clear precedence. For secrets, consider CI secret environments or Gradle's credentials API to avoid exposing values in shell history, command-line/process listings, and logs.

### 4.4. Gradle Properties via Prefixed Environment Variables

In bash:

~~~bash
export ORG_GRADLE_PROJECT_target=ci
gradle --quiet printTarget
~~~

`printTarget` above is just **a hypothetical task** reading `providers.gradleProperty("target")`; it does not exist by default in Gradle. You can run the complete `showConfig` task in Section 8 to test this mechanism.

If both `ORG_GRADLE_PROJECT_target=ci` and `-Ptarget=cli` are present, `gradleProperty("target")` uses `cli` because the `-P` flag has higher precedence.

**Watch out for names and casing:** `ORG_GRADLE_PROJECT_target` has the suffix `target`; do not casually change it to `ORG_GRADLE_PROJECT_TARGET` if the build reads `target` and the OS/Gradle treats keys as case-sensitive. Environment variable names may be handled differently with respect to case by different operating systems, so preserve the exact name documented in the configuration.

### 4.5. Not Every Project Property Is a Build-Level Gradle Property

`providers.gradleProperty("key")` **does not** include extra properties manually assigned with `extra["key"] = ...` or dynamic values attached to individual `Project` objects. This API also does not search arbitrary `gradle.properties` files inside subproject directories. It reads the **build-level** sources defined by Gradle.

If an older build uses `project.findProperty("key")` or `project.property("key")`, do not assume mechanically replacing it with `providers.gradleProperty("key")` covers every source. Verify whether the key currently comes from CLI/Gradle files or from a plugin/extra property inside a project.

## 5. Which Environment Does `providers.environmentVariable` Read?

### 5.1. Environment Variables of the Gradle Process

~~~kotlin
val channel = providers.environmentVariable("APP_CHANNEL").orElse("local")
~~~

This function looks up the variable named **APP_CHANNEL** in the environment of the process executing Gradle, such as variables passed by a terminal or CI runner when launching the build.

It **does not** look for an `APP_CHANNEL=...` line in `gradle.properties`, and Gradle **does not load** application `.env` files by default. To use `.env`, there must be an explicit external loader or a specifically configured plugin, though this is usually unnecessary when CI already provides environment variables directly.

### 5.2. Passing Values from Shells

**macOS/Linux (bash or similar shells):**

~~~bash
export APP_CHANNEL=ci
./gradlew --quiet showConfig
~~~

Or pass it for a single command only:

~~~bash
APP_CHANNEL=ci ./gradlew --quiet showConfig
~~~

**Windows PowerShell:**

~~~powershell
$env:APP_CHANNEL = "ci"
.\gradlew.bat --quiet showConfig
~~~

**Windows Command Prompt (cmd):**

~~~bat
set APP_CHANNEL=ci
gradlew.bat --quiet showConfig
~~~

These commands assume the project has a Gradle Wrapper and the `showConfig` task from the complete example in Section 8. If you have not generated a Wrapper yet, use a compatible installed `gradle` command. Commands that set environment variables in a shell can affect subsequent commands in the same session; unset or update them when switching environments.

### 5.3. What Happens When the Variable Does Not Exist?

~~~kotlin
val raw = providers.environmentVariable("APP_CHANNEL")
val safe = raw.orElse("local")
~~~

If `APP_CHANNEL` is absent:

- `raw.isPresent` is `false` when queried;
- `raw.orNull` is `null`;
- `raw.get()` throws a missing-value error;
- `safe.get()` returns `local`.

If `APP_CHANNEL` **is defined but empty**, the provider normally returns the empty string `""`; `orElse("local")` does not replace an empty string because a value was still provided. To treat blank/empty values as invalid or fall back on them, normalize in a `map` step (Section 7).

### 5.4. Environment Values in Gradle vs. the Java Application

Environment variables received by the Gradle process are typically also present in the environment passed to child processes unless altered, yet you should not confuse **reading a variable in a build script** with **dedicated runtime input configuration for the running application**.

In particular, `-PappMode=demo` only sets a Gradle project property; it **does not automatically create** an `APP_MODE` environment variable or an `appMode` JVM system property inside the Java application. To intentionally pass a value into a `JavaExec`/test process, configure that process's task with appropriate APIs such as `environment(...)`/`systemProperty(...)` and consider when the provider is read.

## 6. A Provider Is a Value Description, Not Just a String

The Provider API supports declarative programming, lazy configuration, and Gradle's input tracking.

### 6.1. Missing Values, Empty Values, and Default Values

~~~kotlin
val optionalLabel = providers.gradleProperty("artifactLabel")

// Read only when a concrete string is genuinely needed:
val fallbackNow: String = optionalLabel.getOrElse("sample")

// Keep as a Provider for a task:
val fallbackLater: Provider<String> = optionalLabel.orElse("sample")
~~~

In `build.gradle.kts`, Gradle makes the `Provider` type available via implicit imports; if you want it explicit:

~~~kotlin
import org.gradle.api.provider.Provider
~~~

Distinctions:

- `get()`: demands the current value; fails if missing.
- `orNull`: returns a nullable value when called.
- `isPresent`: reports current presence when called; does not replace business validation.
- `getOrElse(default)`: returns a **concrete value on the spot**.
- `orElse(default)`: returns a **new Provider**, usually better suited for wiring into task properties.

Calling `get()` at the script's top level can make an environment value a **configuration input**. That is not a syntax error, yet it can force the configuration cache to re-evaluate configuration whenever the value changes. If a task is the consumer, wiring the Provider into a task property and letting Gradle read it when the task executes is usually better.

### 6.2. Practice: Comparing Missing and Empty

Suppose:

~~~kotlin
val label = providers.gradleProperty("label").orElse("default-label")
~~~

| Invocation | `label.get()` | Why |
| --- | --- | --- |
| No `label` property in any source | `default-label` | Fallback value is used when missing |
| `-Plabel=blue` | `blue` | Provided value |
| `-Plabel=` | Empty string | Property is present, though empty |
| `gradle.properties` has `label=green`, CLI `-Plabel=blue` | `blue` | CLI has higher precedence than the file |

If you need to reject empty values or invalid characters, do not rely on `orElse` alone.

### 6.3. Type Conversion

Gradle properties and environment variables both supply **strings**. Example reading a boolean flag:

~~~kotlin
val enabled = providers.gradleProperty("featureEnabled")
    .map { raw -> raw.equals("true", ignoreCase = true) }
    .orElse(false)
~~~

`enabled` is a `Provider<Boolean>`. If the string is `"true"` or `"TRUE"`, the result is `true`; `"false"` or any other value becomes `false`. If you want to reject typos like `"tru"`, write strict validation instead of silently turning them into `false`.

An integer validation approach:

~~~kotlin
val retryCount = providers.gradleProperty("retryCount")
    .map { raw ->
        val parsed = raw.toIntOrNull()
            ?: error("retryCount must be an integer: '$raw'")
        require(parsed in 0..10) {
            "retryCount must be in 0..10"
        }
        parsed
    }
    .orElse(3)
~~~

This Provider throws an error only when the value is requested and the input is invalid. The snippet above is a **declarative fragment** for `build.gradle.kts`, not a standalone program. When wired into a typed task input, validation runs only when Gradle needs the value.

### 6.4. Separating Responsibilities: Transform Data in Providers, Do Work in Tasks

~~~kotlin
val audience = providers.gradleProperty("audience")
    .map { it.trim().ifEmpty { "developers" } }
    .orElse("developers")

val channel = providers.environmentVariable("APP_CHANNEL")
    .map { it.trim().lowercase() }
    .orElse("local")
~~~

`map { ... }` creates a **derived provider**. If the source has no value, the mapper is not invoked; `orElse` provides the fallback. If the source is empty or whitespace-only, the snippet above normalizes `audience` to `developers`. For `channel`, if you want an empty string to also become `local`, add `.ifEmpty { "local" }` after `trim()`.

Do not call `.get()` in the middle of a transformation chain just to get a `String` and construct another Provider. Doing so easily defeats the benefits of lazy configuration.

## 7. Transforming Providers: `map`, `flatMap`, `orElse`, and Source Selection

### 7.1. `map`: Transform Without Reading Immediately

~~~kotlin
val releaseName = providers.gradleProperty("releaseName")
    .map { raw -> raw.trim().uppercase() }
    .orElse("SNAPSHOT")
~~~

If `-PreleaseName=beta` is passed, the provider yields `BETA`; if the key is missing, it uses `SNAPSHOT`.

### 7.2. `flatMap`: Output Is Another Provider

`map` fits when the lambda returns an ordinary value. `flatMap` fits when the lambda returns **another Provider**, avoiding a nested `Provider<Provider<T>>`:

~~~kotlin
val source = providers.gradleProperty("channelSource")
    .orElse("APP_CHANNEL")

val selectedChannel = source.flatMap { envName ->
    providers.environmentVariable(envName)
}.orElse("local")
~~~

Example:

- Without `channelSource`: Gradle looks up `APP_CHANNEL`.
- With `-PchannelSource=ALT_CHANNEL`: Gradle looks up `ALT_CHANNEL`.
- If the chosen environment variable does not exist: `local` is used.

This syntax is an **illustrative snippet** for a project build script; it does not create a task on its own. `ProviderFactory.environmentVariable` also has an overload accepting a `Provider<String>` as the variable name, so `providers.environmentVariable(source)` can also be used when appropriate.

Keep source-selection logic easy to follow. Do not scan all environment variables when only one or a few specific names are needed.

### 7.3. `orElse` Picks a Fallback Source, Not Empty-String Replacement

Example picking between two sources in an order you define:

~~~kotlin
val publishChannel = providers.gradleProperty("publishChannel")
    .orElse(providers.environmentVariable("PUBLISH_CHANNEL"))
    .orElse("local")
~~~

Reading this: if the Gradle property `publishChannel` exists, take it; otherwise, check the `PUBLISH_CHANNEL` environment variable; if both are missing, take `local`. This is an **order defined by your script**, independent of `gradleProperty`'s internal source precedence.

If `-PpublishChannel=` (empty) is passed, the provider has an empty value and subsequent fallback sources will not be chosen. Normalize or validate if non-empty input is required.

### 7.4. Wiring into a Task's `Property<T>`

Common Gradle types include:

- `Property<String>`: a String value supplied directly or from a `Provider<String>`.
- `Property<Int>` / `Property<Boolean>`: typed values.
- `RegularFileProperty` and `DirectoryProperty`: file/directory locations managed by the Provider API.
- `ListProperty<T>`, `MapProperty<K,V>`: Gradle-managed collections.

Formal example:

~~~kotlin
// Inside the configuration block of a task that has a "channel" property:
channel.set(providers.environmentVariable("APP_CHANNEL").orElse("local"))
~~~

The line `channel.set(...)` is valid only if `channel` is actually a `Property<String>` on the corresponding receiver. You cannot place this line freely at the top level and expect Gradle to guess which task's property it belongs to.

## 8. Complete Runnable Project: Gradle Kotlin DSL + Java 17

This experiment is the main exercise. It uses **JDK 17** and a compatible Gradle version; no external plugins or dependency repositories are required to print the values. In real projects, prefer the Gradle Wrapper committed to the repository.

### 8.1. Directory Structure

~~~text
provider-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

### 8.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "provider-lab"
~~~

### 8.3. `build.gradle.kts`

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

// Task class with explicit inputs. Does not access Project inside @TaskAction.
abstract class ShowConfigTask : DefaultTask() {
    @get:Input
    abstract val audience: Property<String>

    @get:Input
    abstract val channel: Property<String>

    @TaskAction
    fun show() {
        println("Audience=" + audience.get())
        println("Channel=" + channel.get())
    }
}

// Two Providers holding values lazily.
val audienceSource = providers.gradleProperty("audience")
    .map { it.trim().ifEmpty { "developers" } }
    .orElse("developers")

val channelSource = providers.environmentVariable("APP_CHANNEL")
    .map { it.trim().ifEmpty { "local" } }
    .orElse("local")

tasks.register<ShowConfigTask>("showConfig") {
    group = "learning"
    description = "Read Gradle property and environment variable"
    audience.set(audienceSource)
    channel.set(channelSource)
}
~~~

**Important explanations:**

1. `providers.gradleProperty("audience")` holds the build-level property source as a `Provider<String>`. Defaults to `developers`.
2. `providers.environmentVariable("APP_CHANNEL")` holds the OS environment source. Defaults to `local`.
3. `map { ... }` handles empty/whitespace-only strings so the lesson does not confuse missing with empty.
4. `ShowConfigTask` declares two inputs via `@get:Input` and `Property<String>`. Gradle knows which values affect the task.
5. In the `tasks.register<ShowConfigTask>` block, `set(provider)` wires the input source **without fetching the string at configuration time**.
6. Inside `@TaskAction`, `get()` is called to use the values Gradle prepared. This keeps value resolution tied to task execution and works better with the Configuration Cache than calling `System.getenv(...)` at the top level and embedding the pre-read string into the task.

### 8.4. Java 17 File

`src/main/java/demo/Main.java`:

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Java 17 application is ready");
    }
}
~~~

This Java class is standalone and can be compiled and run with JDK 17. It does not depend on Gradle properties; its purpose is to show the same build using Kotlin DSL to control both custom tasks and a normal Java application.

### 8.5. Case A: No Property or Environment Variable Passed

From inside `provider-lab`, **assuming** `audience` is not present in any Gradle project property source and `APP_CHANNEL` is not in the environment:

~~~bash
gradle --quiet showConfig
~~~

Exact stdout produced by the task:

~~~text
Audience=developers
Channel=local
~~~

Because both sources are absent, Gradle uses the `orElse` values.

### 8.6. Case B: Passing Both Sources on macOS/Linux

~~~bash
APP_CHANNEL=ci gradle -Paudience=backend --quiet showConfig
~~~

Stdout produced by the task:

~~~text
Audience=backend
Channel=ci
~~~

If using Gradle Wrapper, replace `gradle` with `./gradlew`:

~~~bash
APP_CHANNEL=ci ./gradlew -Paudience=backend --quiet showConfig
~~~

In bash, assigning a variable before the command affects **only that invocation**, without modifying `gradle.properties`.

### 8.7. Case C: Running on Windows

PowerShell:

~~~powershell
$env:APP_CHANNEL = "ci"
.\gradlew.bat -Paudience=backend --quiet showConfig
~~~

Command Prompt:

~~~bat
set APP_CHANNEL=ci
gradlew.bat -Paudience=backend --quiet showConfig
~~~

Task stdout in both cases is:

~~~text
Audience=backend
Channel=ci
~~~

If there is no Wrapper, replace `gradlew.bat` with the installed `gradle` command. If the environment already has `audience` from a higher-precedence source or another `APP_CHANNEL`, inspect and identify the value's source before predicting stdout.

### 8.8. Case D: Providing a Property via `gradle.properties`

Create `provider-lab/gradle.properties` with the contents:

~~~properties
audience=course
~~~

When there is no higher-precedence `audience` source and `APP_CHANNEL` does not exist:

~~~bash
gradle --quiet showConfig
~~~

Stdout:

~~~text
Audience=course
Channel=local
~~~

If you then run `gradle -Paudience=backend --quiet showConfig`, `Audience=backend` appears because the CLI overrides the file.

### 8.9. Case E: Java App Runs Independently of Task Configuration

~~~bash
gradle --quiet run
~~~

Stdout of the **Java program**:

~~~text
Java 17 application is ready
~~~

The `run` command is provided by the `application` plugin. It does not execute `showConfig`, because the example **does not** declare a dependency between the two tasks. Passing `-Paudience` does not automatically become Java's `System.getProperty("audience")` or an `APP_CHANNEL` value inside the program.

To test the Java code alone without Gradle:

~~~bash
javac -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Stdout:

~~~text
Java 17 application is ready
~~~

The `javac`/`java` commands only verify the Java part, not the Gradle Kotlin DSL syntax.

### 8.10. Why Does the Example Use a Custom Task Type?

The simplified task below illustrates how to read a value, though it is not the best pattern for long-term maintenance:

~~~kotlin
val source = providers.environmentVariable("APP_CHANNEL").orElse("local")

tasks.register("quickPrint") {
    doLast {
        println(source.get())
    }
}
~~~

This is only an **alternative explanatory snippet**, not needed in the complete project. It does not declare the environment value as an explicit task input. For reusable tasks, caching, and the Configuration Cache, design a custom task type with `@Input Property<String>` like `ShowConfigTask`, and wire the Provider during configuration.

## 9. When Is the Real Value Read? Role of the Configuration Cache

### 9.1. Deferring Reads Instead of Forcing Them During Configuration

Compare:

~~~kotlin
// Eager: demands the value immediately when the script is evaluated.
val channelNow = providers.environmentVariable("APP_CHANNEL").orElse("local").get()

// Lazy: keeps the Provider to configure a task.
val channelLater = providers.environmentVariable("APP_CHANNEL").orElse("local")
~~~

If `channelNow` is evaluated during configuration, the environment variable becomes a **configuration input**. When it changes, Gradle may have to re-evaluate the cached configuration. With `channelLater`, if wired to a task's `Property<String>` and only requested at execution time, the environment variable can become a **task input**; only the task using it re-evaluates its work, without losing reuse of the rest of the task graph simply because that variable changed.

The same principle applies to project properties: what matters is **when it is read** and **where the value is wired**.

### 9.2. Is `System.getenv("NAME")` Always Wrong?

**No.** Gradle can track reads of a specific environment variable via standard APIs like `System.getenv("APP_CHANNEL")` during configuration and record it as a configuration input. However, reading directly during configuration resolves the value early, reducing the ability to pass a lazy provider to tasks. The `providers.environmentVariable("APP_CHANNEL")` pattern is usually clearer when data is consumed by a task.

Do not write:

~~~kotlin
// Easily creates configuration-time env dependencies and unintended logging.
val channel = System.getenv("APP_CHANNEL") ?: "local"
println("Channel: $channel")
~~~

as a habit at the top of every script. Especially, **never print sensitive values**.

Moreover, iterating over all of `System.getenv()` or arbitrarily filtering all variables can cause Gradle to treat **many** environment variables as configuration inputs. If you only need one key, read it by exact name. When you need a group with a common prefix, Gradle also offers `providers.environmentVariablesPrefixedBy("PREFIX_")`.

### 9.3. Configuration Cache vs. Build Cache

| Mechanism | What Is Cached? | What Happens When an Env Value Changes? |
| --- | --- | --- |
| Configuration Cache | Reusable configuration state / task graph | If the variable was read during configuration, the configuration cache may be invalidated |
| Up-to-date checks | Input/output state of executed tasks | Changing a task's input requires the task to check/rerun |
| Build Cache | Cacheable task outputs keyed by valid fingerprints | A task may run, be skipped, or reuse cached output depending on conditions |

The example's `ShowConfigTask` only prints to stdout and declares no outputs, so you **should not expect** it to become `UP-TO-DATE` simply because two runs share identical inputs. The goal here is clarifying how Gradle tracks inputs, not claiming that a logging task will be cached.

### 9.4. Do Not Capture `Project` in a Task Action

Avoid patterns like:

~~~kotlin
tasks.register("badPattern") {
    doLast {
        // Discouraged in a task action: accessing Project API at execution time.
        println(project.findProperty("audience"))
    }
}
~~~

Under the Configuration Cache, accessing `Project`/plugin extensions from a task action may be unsupported. Move the value into a task property during configuration and read that property inside the action. This is why a custom task with `@get:Input abstract val audience: Property<String>` is a valuable pattern to learn.

## 10. Information Security: Credentials Are Not Display Configuration

The `audience` and `APP_CHANNEL` examples hold no secrets; printing them to verify behavior is safe. **Do not apply that printing approach to tokens, passwords, API keys, or signing keys.**

Rules:

1. **Never hardcode secrets** in `build.gradle(.kts)`, Java code, or `gradle.properties` committed to Git.
2. **Never print tokens** using `println(provider.get())`, `logger.lifecycle(...)`, or `--info`.
3. Secrets can be supplied via CI secret environment variables or a protected `GRADLE_USER_HOME/gradle.properties`; choose the source based on purpose and organizational policy.
4. For repository authentication, prefer the **Gradle Credentials API** and Gradle-supported property-based credentials mechanisms to avoid accidentally handling and logging secrets.
5. For tasks needing a secret at runtime, keep the value lazy with `providers.environmentVariable(...)` and wire it into a task property. Do not resolve the secret eagerly during configuration and capture it in an action.
6. Restrict access to caches and logs. The Configuration Cache may hold serialized state; Gradle provides cache encryption, yet that does not make printing or embedding secrets safe.

Example illustrating only keeping a secret source lazy (no printing, no actual publishing):

~~~kotlin
val publishingToken = providers.environmentVariable("PUBLISH_TOKEN")
~~~

If a publish task genuinely needs a token, configure the task/plugin with the proper credential API. If the token is missing, the build should fail **only when running the task that requires it**, rather than blocking every `help` or `test` command.

Although `ORG_GRADLE_PROJECT_secretName` is accepted by Gradle as a project property, that does not automatically make a secret safer than an ordinary env var. Avoid passing secrets as `-Psecret=value` on the command line if the environment may record/display command lines.

## 11. Where to Use Providers: Build Scripts, Tasks, CI, and Plugins

### 11.1. Choosing the Right Scope

- **Build script:** use `providers.gradleProperty` to determine metadata, dependency/plugin configuration, or task inputs when values come from users/CI.
- **Tasks with explicit inputs:** wire Providers into `Property<T>`; let Gradle determine how values affect execution.
- **CI:** prefer passing parameters from job configuration; do not generate secret files just so scripts can read them.
- **Plugins / convention plugins:** use an injected `ProviderFactory` or Gradle-provided APIs in the plugin context, avoiding coupling to a specific project when reusable logic must work across multiple projects.

### 11.2. Do Not Read Everything During Configuration Just for Convenience

Some decisions must be resolved at configuration time, such as selecting a plugin or conditional dependency based on an input. In those cases, reading the value is valid, though you must recognize it as a **configuration input**.

Conversely, values used to generate files, run tests, package artifacts, or call services inside a task should be lazily wired into inputs whenever possible. The goal is not to ban calling `get()` everywhere; the goal is to call it at the right time and declare the inputs on which results depend.

### 11.3. Using Environment Variables in `JavaExec`/Test

Illustrative example of static configuration (not using a Provider), when setting an env var for running an application:

~~~kotlin
tasks.named<JavaExec>("run") {
    environment("APP_CHANNEL", "test")
}
~~~

This is an **additional snippet**, valid only when the project applies the `application` plugin so the `run` task exists; `JavaExec` belongs to Gradle's API. Such static configuration is suitable for illustrating the boundary between the **Gradle environment** and the **`JavaExec` process environment**.

When a value comes from a Provider and needs to stay lazy in complex setups, use task/plugin APIs or design a task type that supports Providers; do not call `.get()` at the top level merely to fill a string parameter. With third-party plugins, check their API before assuming an overload accepts a Provider.

## 12. Common Errors and Fixes

### Error 1. Confusing a Project Property with an Environment Variable

Wrong intent:

~~~kotlin
// CI only supplies APP_CHANNEL=ci, yet the script looks up a Gradle property.
val channel = providers.gradleProperty("APP_CHANNEL")
~~~

Correct when the source is an OS env var:

~~~kotlin
val channel = providers.environmentVariable("APP_CHANNEL").orElse("local")
~~~

If you want to use `gradleProperty("channel")`, pass `-Pchannel=ci` or `ORG_GRADLE_PROJECT_channel=ci`, or declare the key in `gradle.properties`.

### Error 2. Calling `get()` on a Missing Provider

~~~kotlin
val value = providers.gradleProperty("unconfiguredKey").get()
~~~

This fails if the key has not been provided. If optional, use `orElse(...)` or `getOrElse(...)`; if required, let the task needing it report a clear error when queried, and document how to provide the value.

### Error 3. Thinking an Empty String Means "Missing"

~~~kotlin
val label = providers.gradleProperty("label").orElse("default")
~~~

`-Plabel=` returns an empty string, not `default`. Use `map { it.trim().ifEmpty { "default" } }` if your business rule treats empty as default.

### Error 4. Forgetting Type Conversion

~~~kotlin
val port = providers.gradleProperty("serverPort")
// port is Provider<String>, not Provider<Int>.
~~~

If you need a number:

~~~kotlin
val portNumber = port.map { it.toInt() }.orElse(8080)
~~~

When handling untrusted input, use `toIntOrNull()` and `require(...)` with a clear error message to avoid cryptic `NumberFormatException` failures.

### Error 5. Misunderstanding Precedence Order

Root file sets `audience=local`, while CLI passes `-Paudience=ci`: the result is `ci`. Do not conclude Gradle "didn't read the file" when the file was simply overridden by a higher-precedence source.

### Error 6. Assuming `System.getenv("APP_CHANNEL")` and `providers.environmentVariable(...)` Read Different Contents

Both can read the same OS env var, yet they differ in how the API represents consumption timing and ability to wire values into the Gradle model. Direct reads during configuration can be tracked by Gradle; Providers are better suited for declaratively/lazily passing inputs into tasks.

### Error 7. Creating a `.env` File While the Provider Remains Missing

Gradle does not parse `.env` by default. Configure your shell/CI to export variables or use a dedicated plugin/loader when the project genuinely requires it. Never claim `providers.environmentVariable` automatically searches arbitrary files for variable names.

### Error 8. Misusing `Project.findProperty` Inside `doLast`

Accessing `Project` from a task action can cause problems with the Configuration Cache. Use typed task properties, declare `@Input`/`@OutputFile`, and wire Providers during configuration.

### Error 9. Evaluating the Entire Environment with `System.getenv()`

Iterating over all env vars or arbitrarily filtering names during configuration can make the cache depend on many unrelated variables. Use `providers.environmentVariable("KEY")` for a fixed key or the prefix API when a group is needed.

### Error 10. Putting Secrets in Outputs/Logs

Do not print credentials for "quick debugging". Check **source presence/absence** or non-sensitive key names, and use appropriate credentials APIs. Avoid exposing tokens even in failure messages or stacktraces produced by custom tasks.

## 13. Decision Table for Choosing an API

| Need | Appropriate API / Practice | Example |
| --- | --- | --- |
| User passes artifact name via CLI `-P` | `providers.gradleProperty` | `providers.gradleProperty("artifactName")` |
| Read configuration from root/user Gradle properties | `providers.gradleProperty` | `providers.gradleProperty("releaseChannel")` |
| CI passes deployment environment | `providers.environmentVariable` | `providers.environmentVariable("DEPLOY_ENV")` |
| Gradle plugin needs a JVM system property | `providers.systemProperty` | `providers.systemProperty("demo.mode")` |
| Want a default value if no source is present | `orElse(...)` | `provider.orElse("local")` |
| Want to normalize/validate input | `map { ... }` | `provider.map { it.trim() }` |
| Fallback source is another Provider | `orElse(provider)` / `flatMap` | `gradleProperty(...).orElse(environmentVariable(...))` |
| Task needs a frequently changing environment value | `Property<T>` + `@Input` wired from Provider | `channel.set(channelProvider)` |
| Need credentials to download artifacts | Credentials API / appropriate secret source | Never hardcode in build script |
| Need to read multiple env vars with the same prefix | `environmentVariablesPrefixedBy(...)` | `providers.environmentVariablesPrefixedBy("JDK_")` |

## 14. Self-Check Exercises with Answers

### Exercise 1. Predicting Value by Source

Root `gradle.properties` has `audience=root`. Shell has `ORG_GRADLE_PROJECT_audience=env`. Run:

~~~bash
gradle -Paudience=cli --quiet showConfig
~~~

What does `providers.gradleProperty("audience")` return?

**Answer:** `cli`, because `-P` has higher precedence than the specially prefixed environment variable and root `gradle.properties`. All of these sources can supply project properties; they are not arbitrary environment variables read by `environmentVariable("audience")`.

### Exercise 2. Distinguishing Two Namespaces

The shell contains `APP_CHANNEL=ci`; there is no Gradle property named `APP_CHANNEL`. Result of both providers?

~~~kotlin
val a = providers.gradleProperty("APP_CHANNEL")
val b = providers.environmentVariable("APP_CHANNEL")
~~~

**Answer:** `a` has no value from the ordinary environment variable; `b` has value `ci`. For an environment variable to become a project property, it must use the special `ORG_GRADLE_PROJECT_` prefix with the exact key name.

### Exercise 3. Fixing a Missing-Value Failure

This snippet fails when `audience` is absent:

~~~kotlin
val value = providers.gradleProperty("audience").get()
~~~

Fix it so it defaults to `developers` while remaining a Provider.

**Answer:**

~~~kotlin
val value = providers.gradleProperty("audience").orElse("developers")
~~~

`value` has type `Provider<String>`; to read it in a task action, you can call `value.get()` or better yet wire it into a task property and read it inside `@TaskAction`.

### Exercise 4. Recognizing Empty Strings

~~~kotlin
val label = providers.gradleProperty("label").orElse("default")
~~~

A user runs `-Plabel=`. Does `label.get()` equal `default`?

**Answer:** No. It is an empty string. You can use:

~~~kotlin
val label = providers.gradleProperty("label")
    .map { it.trim().ifEmpty { "default" } }
    .orElse("default")
~~~

### Exercise 5. Converting `Provider<String>` to `Provider<Int>`

To read `-PretryCount=5`, defaulting to 2 and rejecting negative numbers:

~~~kotlin
val retries = providers.gradleProperty("retryCount")
    .map { raw ->
        val n = raw.toIntOrNull()
            ?: error("retryCount must be an integer")
        require(n >= 0) { "retryCount must be >= 0" }
        n
    }
    .orElse(2)
~~~

**Answer:** `retries` has type `Provider<Int>`, returning `5` when requested. If the key is missing, it returns `2`; if the value is `-1` or `abc`, it throws an error when Gradle resolves the provider.

### Exercise 6. Why Is the Configuration Cache Re-evaluated?

A script calls `System.getenv("APP_CHANNEL")` at the top level to compute a string. CI changes `APP_CHANNEL` on the next build. Why might the configuration cache be invalidated?

**Answer:** Gradle tracks environment variable values read during configuration as configuration inputs. When the value changes, the configuration state no longer matches the previous one. If a task is the consumer, wire `providers.environmentVariable("APP_CHANNEL")` into a task `Property<String>` so the value can be read at execution time, avoiding re-evaluating the whole configuration merely because one task input changed.

### Exercise 7. Not Printing Secrets

You need a token for the `publish` task to work, yet you also want `gradle help` to succeed when a developer's machine does not have the token. What should you do?

**Answer:** Keep the token in an external source such as a CI secret environment variable or a properly permissioned Gradle user home; wire the provider into the appropriate credential API/task; require the value only when running `publish`; never print the token and never require every task to have the token during general configuration.

## 15. Practical Diagnostic Workflow

When a provider returns an unexpected value, check in order:

1. **Verify the exact key:** `audience` differs from `Audience`; `APP_CHANNEL` differs from `ORG_GRADLE_PROJECT_APP_CHANNEL`.
2. **Verify the source type:** Gradle property, OS env var, or JVM system property? Choose the matching factory method.
3. **Verify precedence order:** `-P` can override `gradle.properties`; `ORG_GRADLE_PROJECT_...` can override files.
4. **Check the Gradle process environment:** was the variable exported in the exact shell, terminal, IDE, or CI job running Gradle?
5. **Distinguish missing from empty:** `isPresent` and `orNull` help debug status, though never print sensitive values.
6. **Check read timing:** `.get()` during configuration vs. wiring the provider to a task input? This affects caching.
7. **Run Gradle with appropriate logs:** `--info` or `--stacktrace` help inspect task/plugin failures; do not enable logging that leaks credentials.
8. **Use the Wrapper** when the project provides one, keeping Gradle versions consistent across personal machines and CI.

Helpful commands:

~~~bash
# Verify script and tasks without running the app.
gradle --console=plain tasks

# Run example with a property from CLI.
gradle -Paudience=backend --quiet showConfig

# Check if errors occur, without logging secrets.
gradle --stacktrace showConfig

# Observe Configuration Cache when the build supports it.
gradle --configuration-cache showConfig
~~~

`--configuration-cache` only tells you whether Gradle can store/reuse configuration when build logic and tasks are compatible; it does not automatically certify that every variable used is safe or that every task has cacheable outputs.

## 16. Key Takeaways to Remember

- `providers.gradleProperty("key")` retrieves a build-level Gradle project property from sources such as `-P`, `org.gradle.project.*`, `ORG_GRADLE_PROJECT_*`, and `gradle.properties` in precedence order.
- `providers.environmentVariable("NAME")` retrieves an OS environment variable of the Gradle process. It does not automatically read Gradle properties or `.env` files.
- Both functions return `Provider<String>`; missing differs from empty. `orElse(...)` is a fallback for **missing**.
- Use `map` to convert types and validate, `flatMap` when nesting provider sources, and `orElse(provider)` for custom fallback ordering.
- Keep values as Providers and wire them into `@Input` `Property<T>` when a task consumes them. Read with `get()` when actually processing.
- Whether a value is read **at configuration or execution** affects the Configuration Cache. Direct reads via `System.getenv("NAME")` during configuration can be tracked by Gradle, though lazy wiring is usually preferable when the value serves a task.
- Never place secrets in scripts, console logs, command lines, or caches without proper controls. For repositories, prefer the Credentials API.

**Official Gradle Documentation**:

- [Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — sources and ordering of Gradle project properties.
- [ProviderFactory API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html) — `gradleProperty`, `environmentVariable`, and overloads.
- [Understanding Providers and Properties](https://docs.gradle.org/current/userguide/properties_providers.html) — Provider/Property model.
- [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html) — reading environment and system properties.
- [Configuration Cache Security Considerations](https://docs.gradle.org/current/userguide/configuration_cache.html) — handling credentials and cache.
