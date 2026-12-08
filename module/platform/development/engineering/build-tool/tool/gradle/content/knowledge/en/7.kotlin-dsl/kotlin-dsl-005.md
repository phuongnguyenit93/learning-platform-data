# Strings, Interpolation, Collections, and Nullable Values in Gradle Kotlin DSL

A `build.gradle.kts` file is **Kotlin code compiled and evaluated by Gradle to configure a build**. Therefore, when writing task names, dependency coordinates, paths, module lists, or values read from `gradle.properties`, you use Kotlin's exact rules for `String`, **string templates**, **collections**, and **null safety**. The tricky part is combining Kotlin syntax with the timing at which Gradle configures or executes tasks.

After this lesson, you will know how to write strings and interpolate variables properly; manipulate `List`/`Set`/`Map`; handle optional configurations that may be `null`; distinguish `String?` from `Provider<String>`; and apply those techniques in runnable build scripts.

## 1. Context: Kotlin DSL Is Kotlin, but Objects Come from Gradle

Gradle supports both Groovy DSL (`build.gradle`, `settings.gradle`) and Kotlin DSL (`build.gradle.kts`, `settings.gradle.kts`). In Kotlin DSL, expressions are statically type-checked, provide IDE completion, and use Kotlin syntax:

```kotlin
// build.gradle.kts
plugins {
    id("java")
}

val moduleLabel: String = "catalog"
val targets = listOf("dev", "qa")

tasks.register("printLabel") {
    val message = "Module $moduleLabel; targets: ${targets.joinToString(", ")}"
    doLast {
        println(message)
    }
}
```

This snippet is a standalone `build.gradle.kts` for registering the `printLabel` task, assuming it runs in a valid Gradle build. When running `./gradlew printLabel -q`, the task's action prints:

```text
Module catalog; targets: dev, qa
```

In the example, `val`, `listOf`, `joinToString`, and `"$moduleLabel"` are **Kotlin**. Meanwhile, `plugins`, `tasks.register`, and `doLast` are **Gradle API/Kotlin DSL**.

At the top of the build script, `val moduleLabel = ...` is evaluated when **Configuration** runs. Inside `doLast { ... }`, the `println` statement is a **task action** and only runs during **Execution** if the task is executed. The example stores a precomputed `message` string for the action so it does not have to access `project` directly inside the action, which is more compatible with the Configuration Cache.

### Key Differences Between Kotlin DSL and Groovy DSL That Cause Confusion

| Intent | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| Apply a plugin | `id 'java'` | `id("java")` |
| Function call | `include 'app'` | `include("app")` |
| Strings | `'hello'` or `"hello"` | `"hello"` |
| Variable declaration | `def name = 'app'` | `val name = "app"` or `var name = "app"` |
| Dependencies | `implementation 'g:a:v'` | `implementation("g:a:v")` when accessor is provided |
| Optional values | Groovy uses dynamic/null/truthy | Kotlin has `T?`, `?.`, and `?:` types |
| Collection literals | `['a', 'b']` | `listOf("a", "b")` |

**Remember:** Kotlin uses single quotes for **`Char`**, such as `'a'`; `'hello'` is not a valid Kotlin string. Change it to `"hello"`. Do not copy Groovy example syntax directly into `.gradle.kts` files.

## 2. `String`: Literals, Escapes, and Immutability

Kotlin `String` is an *immutable* string type. There are two common ways to write them.

### 2.1. Regular Strings: `"..."`

```kotlin
val module = "order-service"
val separator = ":"
val path = "src/main/java"
val message = "Line 1\nLine 2"
val quoted = "Dependency \"group:artifact:version\""
val literalDollar = "Amount: \$100"
```

- `\n` represents a newline.
- `\t` represents a tab.
- `\"` represents a double quote inside a string.
- `\\` represents a backslash.
- `\$` represents a **literal** dollar sign instead of starting interpolation.

For example, `"Amount: \$100"` produces the string `Amount: $100`, without looking for a Kotlin variable named `100`.

Kotlin `String` does not mutate in place. Calls such as `trim()`, `replace(...)`, `uppercase()`, and `lowercase()` return new strings:

```kotlin
val original = "  Gradle  "
val clean = original.trim()
val upper = clean.uppercase()

// original == "  Gradle  "
// clean    == "Gradle"
// upper    == "GRADLE"
```

`val` prevents **reassigning the variable**; it does not mean every object assigned to a `val` is immutable. For `String`, the string type itself is also immutable. For collections, see the distinction in Section 5.

### 2.2. Multi-Line Strings: `"""..."""`

Raw/triple-quoted strings are convenient for multi-line text, sample JSON, or blocks of lines:

```kotlin
val helpText = """
    Build options:
      -Pstage=dev
      -Pstage=qa
""".trimIndent()
```

`trimIndent()` removes common leading indentation, keeping Kotlin DSL files readable. `trimMargin()` is another option when you want to mark margins with `|`:

```kotlin
val instructions = """
    |Step 1: configure
    |Step 2: execute
""".trimMargin()
```

**Raw strings do not process escapes like `\n` or `\t`**: the two characters backslash and `n` are kept verbatim. However, **`$` interpolation still works inside raw strings**. Example:

```kotlin
val toolName = "Gradle"
val detail = """Build tool: $toolName"""
// detail == "Build tool: Gradle"
```

If you need a literal dollar sign inside a raw string, the common Kotlin-compatible approach is using a dollar character expression:

```kotlin
val shellHint = """HOME variable: ${'$'}HOME"""
// Result: HOME variable: $HOME
```

Do not assume that changing `"..."` to `"""..."""` automatically turns every `$variable` into literal text.

## 3. String Templates: `$name` and `${expression}`

*String interpolation* inserts values into text at the time the expression is evaluated:

```kotlin
val artifact = "payments"
val release = "1.2.0"

val label = "Building $artifact"
val coordinate = "com.example:$artifact:$release"
val taskName = "build${artifact.replaceFirstChar { it.uppercase() }}"
```

Corresponding values:

```text
Building payments
com.example:payments:1.2.0
buildPayments
```

Rules:

- `$name`: use for **simple variable or property names**.
- `${expression}`: use for **full expressions**, property accesses, function calls, or when marking identifier boundaries.
- `"deploy${moduleName}Now"`: wrap the variable name in `${...}` when immediately followed by characters that could form a Kotlin identifier, to avoid misreading it as `moduleNameNow`.
- `"\$CI_JOB_ID"`: represents the literal string `$CI_JOB_ID` inside a regular string.

Example with double quotes inside the expression:

```kotlin
val parts = listOf("api", "worker")
val formatted = "Modules: ${parts.joinToString(separator = ", ")}"
// Modules: api, worker
```

Kotlin allows the string `", "` inside `${...}` without escaping those quote marks as if writing directly in the outer text.

### Interpolation in Dependency Coordinates

This is an **illustrative excerpt** for use in a `build.gradle.kts` that has already applied the `java` plugin:

```kotlin
plugins {
    id("java")
}

val groupId = "org.slf4j"
val artifactId = "slf4j-api"
val libraryVersion = "2.0.17"

dependencies {
    implementation("$groupId:$artifactId:$libraryVersion")
}
```

After interpolation, Gradle receives the notation `org.slf4j:slf4j-api:2.0.17`. Interpolation **only builds a string**; it does not check if the version exists or download the dependency. Gradle handles resolution via repositories when the build requires the dependency. When using `gradle/libs.versions.toml`, prefer a version catalog with `libs...` accessors rather than manually assembling numerous coordinates and versions.

### Interpolation and Gradle Timing

```kotlin
val label = "Build started: ${project.name}"

tasks.register("showLabel") {
    doLast {
        println(label)
    }
}
```

The `label` variable is computed **when configuring the project**. The action prints that value when the task runs. If data must be read **at execution time**, capturing a string early may not serve the intended purpose; use Gradle `Provider`/`Property` as task inputs or appropriate execution APIs. Conversely, accessing `project.name` directly inside `doLast` usually violates Configuration Cache requirements.

## 4. Strings in Paths and Logs: When to Use Interpolation?

In build scripts, strings such as `"src/main/resources"`, `"reports"`, and `"myTask"` are just text. When used as paths, prefer **Gradle file/location APIs** instead of concatenating strings containing OS-specific separators.

Example:

```kotlin
val outputFile = layout.buildDirectory.file("reports/check.txt")
val inputDir = layout.projectDirectory.dir("src/main/resources")
```

The two values above are **Gradle providers/locations**, not absolute path `String`s. This API understands project layout and integrates better with the task input/output system.

If you only want to display a module name, you can use `"Project: ${project.name}"` during Configuration. However, avoid doing this:

```kotlin
// Not recommended: manually building machine-specific absolute paths
val platformPath = "C:\\users\\me\\work\\project\\build"
```

Paths hardcoded to one machine easily fail on CI or Linux/macOS. For file-producing tasks, declare an output property and supply `layout.buildDirectory.file(...)`.

## 5. Basic Collections: `List`, `Set`, `Map`

Kotlin distinguishes **read-only** collection types from **mutable** collection types. In build scripts, collections typically describe lists of flavors/environments, configuration lists, label maps, or multiple dependencies configured by a rule.

| Type | Initialization | When to Use | Key Notes |
| --- | --- | --- | --- |
| `List<T>` | `listOf("dev", "qa")` | **Ordered** data, iterable elements | Index access, `first()`, `map()`, `filter()` |
| `Set<T>` | `setOf("api", "web")` | Collection of **unique** elements | Useful for deduplication; do not arbitrarily rely on ordering |
| `Map<K,V>` | `mapOf("dev" to 8080)` | Key → value mapping | `map[key]` returns a **nullable** type `V?` |
| `MutableList<T>` | `mutableListOf("dev")` | Need to add/remove elements while preparing configuration | `add`, `remove`; minimize unnecessary mutation |
| `MutableMap<K,V>` | `mutableMapOf("dev" to 8080)` | Need intentional mapping updates | Avoid mutating state from task actions/multiple threads |

Pure Kotlin example that can be placed in configuration:

```kotlin
val modules: List<String> = listOf("api", "core", "api", "worker")
val uniqueModules: Set<String> = modules.toSet()
val publicModules = modules
    .distinct()
    .filter { it != "core" }
    .map { it.uppercase() }

val ports: Map<String, Int> = mapOf(
    "dev" to 8080,
    "qa" to 9090
)
```

Result:

```text
modules       = [api, core, api, worker]
uniqueModules = set containing api, core, worker
publicModules = [API, WORKER]
ports["dev"]  = 8080
ports["prod"] = null
```

`Set` represents a collection without duplicates; do not make the iteration order of a set part of a build contract unless your collection type/construction has an explicit ordering guarantee.

### Common Transformations

```kotlin
val names = listOf(" app ", "api", "app", "")
val cleaned = names
    .map { it.trim() }
    .filter { it.isNotEmpty() }
    .distinct()

val csv = cleaned.joinToString(", ")
// cleaned == ["app", "api"]
// csv == "app, api"
```

- `map`: transforms each element into a new value.
- `filter`: keeps only elements matching a condition.
- `distinct`: removes duplicate elements.
- `joinToString`: converts a collection into a string using a separator.
- `forEach`: iterates to perform side effects, such as registering tasks.

These operations generally return new collections and **do not mutate** the original collection in place.

### `val` and `mutableListOf` Do Not Conflict

```kotlin
val destinations = mutableListOf("dev")
destinations.add("qa")          // Valid: mutating the list contents
// destinations = mutableListOf("prod") // Invalid: reassigning val
```

When designing builds, prefer `listOf`/`mapOf` and pure transformations when mutation is unnecessary. This keeps configurations readable and prevents unpredictable dependencies between multiple plugins or tasks.

## 6. Applying Collections to Gradle Tasks

### 6.1. Registering Multiple Tasks from a `List`

This is a minimal, standalone `build.gradle.kts`:

```kotlin
val environments = listOf("dev", "qa", "prod")

environments.forEach { env ->
    val suffix = env.replaceFirstChar { it.uppercase() }
    tasks.register("describe$suffix") {
        val message = "Environment: $env"
        doLast {
            println(message)
        }
    }
}
```

Gradle registers three tasks: `describeDev`, `describeQa`, `describeProd`. Run:

```bash
./gradlew describeQa -q
```

Task action stdout:

```text
Environment: qa
```

**Why does it work?** `forEach` and `tasks.register` are invoked during **Configuration**. `doLast` stores an action that only prints when Gradle runs the corresponding task. `val message` is constructed when the task is configured, and the action only uses the prepared `String`.

If environment names come from user configuration, control allowed values, valid task names, and stable ordering; do not generate tasks from arbitrary or uncontrolled data.

### 6.2. Map for Keyed Configuration

```kotlin
val descriptions = mapOf(
    "dev" to "Local developer build",
    "qa" to "Quality assurance",
    "prod" to "Production build"
)

val selected = "qa"
val description = descriptions[selected] ?: "Unknown environment"
// description == "Quality assurance"
```

Because a key **might not exist**, `descriptions[selected]` has type `String?`, even though `descriptions` is declared as `Map<String, String>`.

If the key is **required**, `descriptions.getValue(selected)` throws an exception when missing; only use it when you intentionally want to fail on invalid configuration. If you want a clearer error message, use:

```kotlin
val description = requireNotNull(descriptions[selected]) {
    "Unsupported environment '$selected'. Allowed: ${descriptions.keys}"
}
```

This chooses to **fail fast** rather than silently falling back when an unlisted deployment environment is selected. In real projects, deployment misconfigurations must be caught early.

### 6.3. Collections Inside `dependencies`

This is a `build.gradle.kts` snippet with the Java plugin applied:

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

val libraries = listOf(
    "org.slf4j:slf4j-api:2.0.17",
    "org.apache.commons:commons-lang3:3.14.0"
)

dependencies {
    libraries.forEach { coordinate ->
        implementation(coordinate)
    }
}
```

Each `coordinate` is a `String`; `implementation(coordinate)` is the Gradle DSL call for the `implementation` dependency configuration. This accessor is available in the example because the Java plugin is applied. Grouping by map/version is possible when truly needed, but for long-lived projects, a **Version Catalog** or explicit dependency declarations are usually easier to control during upgrades.

Avoid thinking of `List<String>` as a Gradle `Configuration`. A plain collection only holds data; `dependencies { ... }` translates that data into Gradle's dependency model.

## 7. Nullability in Kotlin: `String` vs. `String?`

Kotlin encodes the potential absence of a value directly in the type:

```kotlin
val requiredName: String = "catalog"
val optionalName: String? = null

// val invalid: String = null // Compilation error
```

- `String` does not accept `null`.
- `String?` can hold a string or `null`.
- The compiler requires handling `null` before calling methods on a nullable value.

### 7.1. Safe Call `?.`

```kotlin
val raw: String? = null
val size: Int? = raw?.length
val normalized: String? = raw?.trim()?.uppercase()
// size == null; normalized == null
```

If `raw == null`, the chain using `?.` evaluates to `null` without throwing a `NullPointerException`.

### 7.2. Elvis Operator `?:`

```kotlin
val raw: String? = null
val module: String = raw ?: "app"
// module == "app"
```

The right-hand side of `?:` is only used when the left-hand side **is `null`**. A common mistake when coming from Groovy to Kotlin: **the empty string `""`, number `0`, and `false` do not trigger the fallback**.

```kotlin
val raw: String? = " "
val nameA = raw ?: "default"                              // " "
val nameB = raw?.trim()?.takeIf { it.isNotEmpty() }
    ?: "default"                                           // "default"
```

In Kotlin, `takeIf { predicate }` returns the receiver if the predicate is true, or `null` if false. Combining `?.trim()`, `takeIf`, and `?:` handles both **missing values** and **whitespace-only values**.

### 7.3. `let`, `isNullOrBlank`, `requireNotNull`, `!!`

```kotlin
val optionalLabel: String? = "release"
optionalLabel?.let { label ->
    println(label.uppercase())
}

val missing: String? = null
val label = if (missing.isNullOrBlank()) "local" else missing
// label == "local"
```

- `?.let { ... }`: executes the block **only when the value is non-null**; suitable for optional configuration.
- `isNullOrBlank()`: checks for `null`, empty strings, and whitespace-only strings.
- `requireNotNull(value) { "message" }`: enforces a required value, throwing `IllegalArgumentException` with a clear message when null.
- `!!`: asserts regardless of compiler checks that a value is non-null; if wrong, throws `NullPointerException`. **Avoid in build scripts**, because the error does not tell users which property is missing.

Kotlin also supports `as?` (safe cast), though you should not cast dynamic data needlessly when properties can be read via APIs returning a more accurately typed `Provider<String>`.

## 8. Gradle `Provider`: Absent Values vs. Nullable Values

In build scripts, configuration often comes from `-P...`, `gradle.properties`, environment variables, or outputs from other tasks. Gradle uses `Provider<T>` and `Property<T>` to supply data **lazily** with dependency tracking.

| Form | Meaning | When to Use |
| --- | --- | --- |
| `String` | Already-available string | Fixed values or values already resolved at Configuration |
| `String?` | Read string that may be null | Handling an optional choice immediately at configuration time |
| `Provider<String>` | Value supplied through Gradle, possibly absent or not yet computed | Lazy configuration and wiring into task properties |
| `Property<String>` | Configurable input/property (`set`/`convention`); also a provider | Especially suitable for custom task inputs |

Example declarations in `build.gradle.kts`:

```kotlin
val channelProvider = providers.gradleProperty("releaseChannel")
val channelWithDefault = channelProvider.orElse("local")

val channelNow: String = channelWithDefault.get()
val optionalNow: String? = channelProvider.orNull
```

Explanation:

- `providers.gradleProperty("releaseChannel")`: returns `Provider<String>`; if the property is absent, the provider has no value.
- `.orElse("local")`: creates a **new provider with a fallback**, remaining lazy.
- `.get()`: requests the value **at the moment of the call**. Calling it on an empty provider without a default throws an exception.
- `.orNull`: retrieves the current value or `null` if absent; **reads** the provider at call time.
- `.getOrElse("local")`: retrieves the value or fallback directly, returning `String`.

When a value needs to flow into a task, **prefer passing a `Provider` to the task's `Property`** instead of calling `.get()` eagerly at the top level. This helps Gradle preserve value tracking, dependencies, and the Configuration Cache.

### Values from `-P` and `gradle.properties`

Example in `gradle.properties`:

```properties
releaseChannel=qa
```

Or passed via CLI:

```bash
./gradlew showRelease -PreleaseChannel=prod
```

Corresponding script:

```kotlin
val release = providers.gradleProperty("releaseChannel")
    .orElse("dev")
```

`providers.gradleProperty` looks up **Gradle project properties from supported build sources**. It does not read arbitrary `extra` properties added dynamically via `extra["name"]` and does not automatically scan `gradle.properties` files in individual subproject directories. If you need `Project.findProperty(...)`, remember it is a different dynamic lookup mechanism returning `Any?`.

### Environment Variables and Secrets

```kotlin
val deployToken = providers.environmentVariable("DEPLOY_TOKEN")
val tokenAvailable = deployToken.isPresent
```

`environmentVariable` creates a provider reading an environment variable; if unset, the provider may be absent. **Do not print real tokens** in Gradle logs, task reports, or configuration errors. Sample docs should only use dummy values, while real secrets must be supplied via managed channels. `isPresent` indicates whether the variable has a value according to the provider API, and does not substitute for validating whether a token is actually valid.

## 9. Reading a List-Shaped Property, Handling Empty Values, and Validating Input

Suppose a user wants to select profiles via:

```bash
./gradlew listProfiles -Pprofiles=dev,qa,prod -q
```

In `build.gradle.kts`:

```kotlin
val rawProfiles: String? = providers.gradleProperty("profiles").orNull

val profiles: List<String> = rawProfiles
    ?.split(",")
    ?.map { it.trim() }
    ?.filter { it.isNotEmpty() }
    ?.distinct()
    ?.takeIf { it.isNotEmpty() }
    ?: listOf("dev")

tasks.register("listProfiles") {
    val text = profiles.joinToString(" | ")
    doLast {
        println("Profiles: $text")
    }
}
```

If `-Pprofiles=dev,qa,prod` is passed, the task prints:

```text
Profiles: dev | qa | prod
```

If `profiles` is omitted, or passed as an empty string or only commas and whitespace, `profiles` becomes `listOf("dev")`.

Step-by-step breakdown:

1. `orNull` turns the Gradle value into `String?`.
2. `?.split(",")` splits the string into `List<String>?`.
3. `?.map { it.trim() }` strips whitespace around each entry.
4. `?.filter { it.isNotEmpty() }` drops empty entries.
5. `?.distinct()` removes duplicates, preserving first-seen order in the resulting list.
6. `?.takeIf { it.isNotEmpty() } ?: listOf("dev")` falls back to the default configuration when no valid entries remain.

**Caution:** For security purposes or selecting production environments, do not silently coerce an invalid profile name into a default. Validate against allowed values and fail with a clear message:

```kotlin
val allowed = setOf("dev", "qa", "prod")
require(profiles.all { it in allowed }) {
    "Unsupported profiles. Allowed: ${allowed.joinToString(", ")}"
}
```

If adding this to the sample file above, place it after `profiles` is computed and before registering tasks that depend on it.

## 10. Complete Runnable Example: String Templates + List + Map + Nullable

Create a new Gradle project or use an existing Gradle project with a Wrapper, and put the following two files at the root. The example requires no Java source code or external dependencies; the tasks simply print data.

**File `settings.gradle.kts`:**

```kotlin
rootProject.name = "kotlin-values-demo"
```

**File `build.gradle.kts`:**

```kotlin
val environments: List<String> = listOf("dev", "qa", "prod")

val descriptionByEnv: Map<String, String> = mapOf(
    "dev" to "Local",
    "qa" to "Quality assurance",
    "prod" to "Production"
)

val suppliedEnv: String? = providers.gradleProperty("environment").orNull
val selectedEnv: String = suppliedEnv
    ?.trim()
    ?.takeIf { it.isNotEmpty() }
    ?: "dev"

val selectedDescription = descriptionByEnv[selectedEnv] ?: "Unknown"

val report = listOf(
    "Project: ${rootProject.name}",
    "Available: ${environments.joinToString(", ")}",
    "Selected: $selectedEnv",
    "Description: $selectedDescription",
    "Uppercase: ${selectedEnv.uppercase()}"
).joinToString("\n")

tasks.register("showConfiguration") {
    val message = report
    doLast {
        println(message)
    }
}

environments.forEach { env ->
    val suffix = env.replaceFirstChar { it.uppercase() }
    tasks.register("show$suffix") {
        val message = "Preset: $env"
        doLast {
            println(message)
        }
    }
}
```

**Linux/macOS commands:**

```bash
./gradlew showConfiguration --no-configuration-cache -Penvironment=qa -q
./gradlew showProd --no-configuration-cache -q
```

**Equivalent commands on Windows PowerShell:**

```powershell
.\gradlew.bat showConfiguration --no-configuration-cache -Penvironment=qa -q
.\gradlew.bat showProd --no-configuration-cache -q
```

Stdout from the **first command's task action**, when run successfully:

```text
Project: kotlin-values-demo
Available: dev, qa, prod
Selected: qa
Description: Quality assurance
Uppercase: QA
```

Stdout from the **second command's task action**:

```text
Preset: prod
```

Detailed explanation:

- `environments` is a `List<String>` preserving the dev → qa → prod order.
- `descriptionByEnv` is a `Map<String, String>`. Key lookup returns `String?`, so `?: "Unknown"` is used.
- `suppliedEnv` is `String?`, because the `environment` project property might not exist.
- `selectedEnv` becomes `String` after handling null/empty and fallback.
- `report` is a string joined from `List<String>`; `joinToString("\n")` ensures newline separation.
- `tasks.register("showConfiguration")` and the `forEach` loop register tasks during Configuration.
- Only the requested task's action runs during Execution. Registering `showDev` and `showQa` does not make them run when invoking `showProd`.
- `--no-configuration-cache` keeps the demonstration trace easy to observe; it is not required by the Kotlin syntax itself.

If you pass `-Penvironment=unknown`, the example prints `Description: Unknown`. This behavior was chosen to **demonstrate nullable map lookup**. When values govern releases or deployments, replace that fallback with `requireNotNull`/allowed-values validation to block misconfiguration.

## 11. A Better Example When Needing Lazy Inputs for a Task

Reading `Provider<String>` as `String?` at the top level can be appropriate when deciding **build structure**, such as registering tasks from a profile list. However, for data serving as **task input**, Gradle recommends declaring `Property<T>` and wiring the provider directly.

The following example is a **standalone** `build.gradle.kts` demonstrating a typed custom task:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintChannel : DefaultTask() {
    @get:Input
    abstract val channel: Property<String>

    @TaskAction
    fun printChannel() {
        println("Channel: ${channel.get()}")
    }
}

tasks.register<PrintChannel>("printChannel") {
    channel.convention(
        providers.gradleProperty("releaseChannel").orElse("local")
    )
}
```

Command:

```bash
./gradlew printChannel -PreleaseChannel=qa -q
```

Action stdout:

```text
Channel: qa
```

In this example:

- `channel` has type `Property<String>`: Gradle manages the task's typed input.
- `@get:Input` marks `channel` as a tracked input value.
- `channel.convention(provider)` supplies a default value if the task property has not been set; the provider itself reads `releaseChannel` or falls back to `local`.
- `channel.get()` is read inside `@TaskAction`, right when the task executes.
- Using `Property` gives the task a clearer API, better Configuration Cache support, and input validation compared to wrapping dynamic configuration reads inside `doLast`.

`@Input` lets Gradle track the value in the task model; declaring `@Input` alone **does not give the task outputs or cache results**. To build a task that actually produces incremental/cacheable artifacts, you also need to declare outputs and follow task implementation rules.

## 12. When to Use `Map`, `getValue`, `?:`, or `requireNotNull`?

These represent four distinct behaviors, chosen based on business semantics:

```kotlin
val endpoints = mapOf(
    "dev" to "https://dev.example.invalid",
    "qa" to "https://qa.example.invalid"
)

val selected = "prod"

val nullableEndpoint: String? = endpoints[selected]
val fallbackEndpoint: String = endpoints[selected] ?: "disabled"

// endpoints.getValue(selected)
// -> throws when key "prod" does not exist

// requireNotNull(endpoints[selected]) {
//     "Unsupported environment: $selected"
// }
// -> clear error when key "prod" does not exist
```

- **`endpoints[selected]`**: accepts a missing key; the caller handles `String?`.
- **`?: "disabled"`**: explicit fallback; suitable when the system has a genuinely safe default.
- **`getValue(selected)`**: requires the key to be present; default exception if missing.
- **`requireNotNull(...)`**: requires the key to be present and lets you provide a specific configuration error message.

The `.example.invalid` URLs in the example are illustrative addresses, not real endpoints. Do not embed URLs with tokens or sensitive internal details directly in committed sources.

## 13. Common Kotlin DSL Errors

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `Too many characters in a character literal` | Writing `'hello'` like in Groovy | Use `"hello"` for `String` |
| `Unresolved reference` when using `$moduleSuffix` | Interpolation accidentally reads a longer variable name | Use `${module}Suffix` |
| Wanting to print `$HOME` but Kotlin looks for variable `HOME` | `$` triggers string template interpolation | Use `"\$HOME"` or `"""${'$'}HOME"""` |
| Raw string displays `\n` literally | `"""..."""` does not process escapes | Use actual newlines or a regular string `"\n"` |
| `Only safe (?.) or non-null asserted (!!.) calls are allowed` | Calling a method on `String?` | Use `?.`, `?:`, `let`, or null checks |
| Using `?:` yet whitespace-only property is kept | Elvis only handles `null` | `trim()?.takeIf { it.isNotEmpty() } ?: default` with safe-call when nullable |
| `Map.get(...)` cannot be assigned to `String` | Lookup may miss a key, so it returns `String?` | Add a fallback or `requireNotNull` |
| Calling `provider.get()` on an undeclared property | Absent provider with no fallback | Use `orElse`, `getOrElse`, `orNull`, or a meaningful config error |
| Declared `val list` but `list.add(...)` does not exist | `listOf` creates a read-only `List` | Use `+`/transformations or `mutableListOf` when mutation is needed |
| Changing `listOf` to `setOf` drops duplicates | `Set` does not keep duplicate elements | Choose `List` if duplicates matter |
| Calling `implementation(...)` reports unresolved | Plugin/configuration creating the accessor is not applied or ready | Check `java`/`java-library` plugin, declaration timing, and API |
| Reading `project` inside `doLast` causes Configuration Cache issues | Task action retains forbidden configuration state reference | Use task `Property`/providers/inputs instead of accessing `Project` at execution |
| Using `System.getenv` directly in many places | Environment data read eagerly in configuration and hard to manage | Prefer `providers.environmentVariable(...)`; do not log secrets |
| Task created with invalid name from user input | Interpolating `$name` without sanitizing/validating | Normalize against a whitelist and design stable task names |

### A Dangerous Pitfall: Elvis in Kotlin Differs from Groovy "Truthiness"

```kotlin
val option: String? = ""
val chosen = option ?: "default"
// chosen == "", NOT "default"
```

To default when empty:

```kotlin
val chosen = option?.takeIf { it.isNotBlank() } ?: "default"
```

In Kotlin, `false` and `0` are also **valid non-null values**. Do not use `?:` as an `if value is falsy` check.

### A Real-World Build Pitfall: Reading the Same Configuration Source Repeatedly

```kotlin
// Less clear: querying the provider repeatedly across multiple configuration expressions
val a = providers.gradleProperty("stage").orNull
val b = providers.gradleProperty("stage").orNull
```

When multiple places need the same value, define `val stageProvider = providers.gradleProperty("stage")` and reuse that provider, or pass it into a task property. This clarifies configuration relationships and avoids duplicating fallback logic. If build structure must change based on the value, you can read it once during Configuration, while treating that as a deliberate choice.

## 14. Best Practices and Exercises

Several principles help keep Kotlin DSL clear and reliable:

1. Use `"..."` for strings, `$name` or `${expression}` for interpolation; use `"""..."""` and `trimIndent()` for multi-line text.
2. Use `listOf`, `setOf`, and `mapOf` to represent configuration data; prefer `map`/`filter`/`distinct` transformations over widespread mutation.
3. Remember **`Map.get` returns nullable** even when the value type is `String`.
4. For optional configurations, handle both **null** and **blank** if business rules require it.
5. Use `providers.gradleProperty` and `providers.environmentVariable` for environment data; prefer passing a `Provider` into a task's `Property`.
6. Place task selection/registration logic in Configuration; place actual task work inside actions. Avoid accessing `Project` from actions that need Configuration Cache support.
7. Critical configurations such as release environments should **validate and fail fast**; do not silently pick an arbitrary default.
8. Place shared text/lists in a version catalog or convention plugin when logic grows long, though only when it reduces duplication and keeps the source of truth clear.

### Exercise 1: Interpolation

Given:

```kotlin
val module = "inventory"
val version = "3"
val result = "${module}Api-v$version"
```

**Answer:** `inventoryApi-v3`. The braces tell Kotlin the variable name is `module`, while `Api` is literal trailing text.

### Exercise 2: List and Set

Given:

```kotlin
val names = listOf("api", "web", "api", "core")
val result = names.distinct().filter { it != "core" }
```

**Answer:** `["api", "web"]`. `distinct()` removes duplicates preserving first-seen order, then `filter` drops `core`.

### Exercise 3: Null and Blank

Given:

```kotlin
val raw: String? = "   "
val a = raw ?: "dev"
val b = raw?.trim()?.takeIf { it.isNotEmpty() } ?: "dev"
```

**Answer:** `a` keeps the three-space string; `b == "dev"`. Elvis only falls back when the left-hand side is `null`, whereas `trim` and `takeIf` produce `null` for strings with no meaningful characters.

### Exercise 4: Map Lookup

Given:

```kotlin
val ports = mapOf("dev" to 8080, "qa" to 9090)
val prodPort = ports["prod"] ?: 8080
```

**Answer:** `prodPort == 8080` with type `Int`. `ports["prod"]` has type `Int?` because the key does not exist. If this is a deployment configuration, consider failing instead of falling back to the dev port.

### Exercise 5: Lazy Provider

`providers.gradleProperty("profile")` is declared, but `-Pprofile` is not passed and no matching value exists. What happens with `.get()`, `.orNull`, and `.orElse("dev").get()`?

**Answer:** `.get()` on an absent provider can throw an error because no value exists; `.orNull` returns `null`; `.orElse("dev").get()` returns `"dev"`. The fact that `.get()` succeeds after a fallback does not make the read lazy: it still reads immediately at call time.

## Official Documentation

- [Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html) — script syntax, type-safe accessors, and Provider/Property.
- [Gradle Kotlin DSL Reference](https://docs.gradle.org/current/kotlin-dsl/index.html) — specific functions and types in Kotlin DSL/Gradle API.
- [Gradle Build File Basics](https://docs.gradle.org/current/userguide/build_file_basics.html) — build scripts and plugin/dependency structure.
- [Gradle Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — project properties, `providers.gradleProperty`, and environment providers.
- [Gradle Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html) — the Provider/Property model and wiring values.
- [Gradle Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html) — constraints when task actions access Project state.
- [Kotlin: Strings](https://kotlinlang.org/docs/strings.html) — escaped strings, raw strings, and templates.
- [Kotlin: Collections Overview](https://kotlinlang.org/docs/collections-overview.html) — List/Set/Map, read-only and mutable collections.
- [Kotlin: Null Safety](https://kotlinlang.org/docs/null-safety.html) — nullable types, safe call, Elvis, `let`, and `!!`.
