# Distinguishing `set`, `convention`, and Derived Values

**Topic:** Gradle Build Tool  
**Knowledge Group:** Providers and Lazy Configuration

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Property<T>** (configurable) from **Provider<T>** (read-only value source), as well as default values and explicitly assigned values.
2. Predict results when using **convention(value/provider)**, **set(value/provider)**, **unset()**, and **Provider.orElse(...)** according to precedence rules.
3. Create **derived values** from other sources via **map**, **flatMap**, and **zip**, and wire those sources into a Property rather than reading values prematurely.
4. Identify **present**, **absent**, and **finalized** value states.
5. Configure a custom task with **Property<String>** and **@Input**, and run Gradle commands to verify defaults, overrides, fallbacks, and propagation.
6. Avoid common plugin/task configuration mistakes: calling `get()` too early, thinking `convention` overrides `set`, confusing `Provider` with `Property`, or severing task dependencies.

**Core idea:** **convention** sets a *default*; **set** sets an *explicit value* (which can come from a Provider); and a **derived value** is a Provider created by transforming or combining other sources. A derived value **does not automatically beat** `convention` or `set`: which source wins depends on whether you connect that Provider using **set(...)**, **convention(...)**, or **orElse(...)**.

## 1. First, Understand `Property` and `Provider`

Gradle uses the Provider API to describe **data sources**, **transformation relationships**, and **consumption timing**. It supports lazy configuration: a build can wire configurations together before querying actual values.

| Concept | Typical Type | Can Source/Value Be Changed? | What Is It Used For? |
|---|---|---|---|
| **Provider<T>** | Provider<String> | Consumers cannot call `set` on a Provider | Reading a value from a source, transforming, or combining Providers |
| **Property<T>** | Property<String> | Supports `set`, `convention`, and lifecycle management | Input property of an extension/task holding an explicit value or default |
| **File-specific Property** | RegularFileProperty, DirectoryProperty | Yes | Pointing to a file/directory while supporting lazy wiring to task outputs |
| **Collection Property** | ListProperty<T>, SetProperty<T>, MapProperty<K,V> | Yes; also provides `add`/`put` | Storing collection config with element-wise contribution support |

**`Property<T>` extends `Provider<T>`.** Therefore a Property can be passed wherever a Provider is expected, whereas a plain Provider has no `set` method for users to modify it directly.

Groovy DSL example in `build.gradle`:

~~~groovy
def language = objects.property(String)
language.convention('Java')

def derived = language.map { value -> value + ' 17' }

tasks.register('showLanguage') {
    inputs.property('language', language)

    doLast {
        println 'language=' + language.get()
        println 'derived=' + derived.get()
    }
}
~~~

With only this snippet and no other configuration changing `language`, the lines printed by the action are:

~~~text
language=Java
derived=Java 17
~~~

**Mechanism:** `objects.property(String)` creates an unconfigured `Property<String>`; `convention('Java')` provides the default; `map` creates a **new `Provider<String>`**; when the task reads `derived.get()`, the Provider computes based on the current value of `language` in the Gradle lifecycle.

This is a short snippet to visualize the model; when writing serious tasks/plugins, wire derived values into a `@Input`-annotated task `Property` instead of capturing script variables inside `doLast`. The complete example in section 6 uses such a task type.

### 1.1. A Derived Value Is Not a Static Copy

Compare two approaches:

~~~groovy
def version = objects.property(String)
version.convention('1.0')

def lazyTag = version.map { value -> 'v' + value }
def eagerTag = 'v' + version.get()
~~~

- `lazyTag` is a **Provider** connected to `version`. When read at a valid time, Gradle queries the version from the current source.
- `eagerTag` is a **String** computed immediately on the declaration line; if `version` is later configured with a different value, `eagerTag` does not update automatically.
- Calling `get()` during the configuration phase can retrieve the value too early, reducing flexibility and affecting the configuration cache and task dependency tracking.

**Do not assume a Provider is recomputed infinitely:** Gradle applies query, input validation, and finalization rules across the build lifecycle. What to remember is that **the source link stays alive** until the value is finalized, and your code should not turn it into a static `String` mid-configuration.

## 2. `convention`: Setting an Overridable Default Value

`convention(value)` or `convention(provider)` means:

> If no explicit value has been set for this Property yet, use the declared default source.

~~~groovy
def greeting = objects.property(String)
greeting.convention('Xin chào')
~~~

With no `set(...)`, `greeting.get()` returns **Xin chào**.

If a plugin sets the convention first, plugin consumers can configure their own value using `set`:

~~~groovy
greeting.set('Chào bạn')
~~~

Now `greeting.get()` returns **Chào bạn**.

**Important:** `convention` is not an order to “always use this value.” It is designed for plugins to **set defaults** and let users **override** them. Thus, a plugin should write:

~~~groovy
// Inside plugin logic or shared configuration:
greeting.convention('Xin chào')
~~~

Then a user's build script can write:

~~~groovy
// In specific configuration:
greeting.set('Chào đội Java')
~~~

When data is non-sensitive and no override is needed, both approaches may yield the same initial value; however, **the API intent and user configuration rights differ**.

### 2.1. A Convention Can Come from a Provider

~~~groovy
def fallbackName = providers.gradleProperty('appName')
    .orElse('Gradle')

def displayName = objects.property(String)
displayName.convention(fallbackName)
~~~

- `providers.gradleProperty('appName')` reads a **project property** from Gradle's standard sources.
- `orElse('Gradle')` provides a fallback if the project property source has no value.
- `displayName.convention(fallbackName)` uses that Provider as a **default**, rather than an explicit assignment.
- If the `appName` project property is supplied, the default shows that name, unless `displayName` is explicitly `set`.

When using `-PappName=Demo`, the `appName` Provider can carry `Demo`; however, if the build script calls `displayName.set('Other Name')`, **Other Name** still wins because it is `displayName`'s explicit value.

### 2.2. `convention` Differs from `Provider.orElse`

These two lines belong to **two different configuration levels**:

~~~groovy
displayName.convention('Property Default')

def effectiveName = providers.gradleProperty('appName')
    .orElse('Provider Fallback')
~~~

- `convention(...)` attaches a default value to a **mutable Property**.
- `orElse(...)` creates a Provider with a fallback when **the source Provider has no value**. It does not modify the source and does not create a “global default” for arbitrary Properties.
- With `displayName.set(effectiveName)`, the Provider with fallback becomes the **explicit value** of `displayName`, because it was passed to `set`.
- With `displayName.convention(effectiveName)`, the Provider with fallback becomes the **default** of `displayName`.

Thus, although both expressions involve the word “default,” they cannot be treated as fully equivalent.

## 3. `set`: Assigning an Explicit Value and Replacing Existing Sources

### 3.1. `set` with a Concrete Value

~~~groovy
def label = objects.property(String)
label.convention('Default')
label.set('Explicit')
~~~

The result of `label.get()` is **Explicit**. `set(value)` replaces any prior explicit value and takes priority over `convention`.

You can call `set` multiple times **while the Property is still configurable**:

~~~groovy
label.set('A')
label.set('B')
~~~

If not yet finalized, the last assigned value is **B**. However, a clean build should configure intentionally; avoid scattering multiple `set` calls across plugins, subprojects, and tasks and relying on accidental ordering.

### 3.2. `set` with a Provider: The Cleanest Way to Keep Laziness

~~~groovy
def base = objects.property(String)
base.convention('service')

def source = base.map { value -> value + '-api' }

def result = objects.property(String)
result.convention('backup')
result.set(source)
~~~

`result.get()` receives **service-api**. Here `set(source)` does not immediately collapse the Provider into a String; the Property connects to the Provider as its explicit source. If `base` is configured before Gradle finalizes `result`, the derived source reflects the updated configuration.

**Benefit:** No need to call `source.get()` during the configuration phase. Gradle preserves source metadata, and can propagate task dependencies when the Provider is the output of a properly declared task.

### 3.3. Core Behavior Table

Suppose `p` is a newly created `Property<String>`. Each row in the table represents **an independent scenario**:

| Configuration | Effective Value When Queried | Why? |
|---|---|---|
| No `set`, no `convention` | **No value** | Property has not been configured |
| `p.convention('A')` | A | Has a default |
| `p.convention('A'); p.set('B')` | B | `set` beats `convention` |
| `p.set('B'); p.convention('A')` | B | New `convention` does not overwrite explicit value |
| `p.set('B'); p.set('C')` | C | Later `set` replaces earlier explicit value |
| `p.convention('A'); p.set(providerOfB)` | B if provider has B | Provider passed to `set` is the explicit source |
| `p.convention('A'); p.set(providerWithoutValue)` | **No value** | An explicit Provider with no value still shadows `convention` |
| `p.convention('A'); p.set('B'); p.unset()` | A | `unset` clears explicit value so `convention` applies |
| `p.convention('A'); p.unsetConvention()` | **No value** if not set | Removes default source |
| `p.convention('A'); p.set('B'); p.unsetConvention()` | B | B is still explicitly set |

**A very common pitfall:** When calling `set` with a **Provider that has no value**, Gradle **does not automatically fall back to `convention`**. Calling “`set` with a Provider” chooses an explicit source; if that Provider is not present, the Property can also be absent.

If you want a **fallback** before calling `set`, put the fallback on the source:

~~~groovy
def fromCli = providers.gradleProperty('optionalName')
def withFallback = fromCli.orElse('Default Name')

def p = objects.property(String)
p.convention('Property Default')
p.set(withFallback)
~~~

When `optionalName` is missing, `p.get()` is **Default Name** from **orElse**, not **Property Default**. Do not rely on `convention` to handle an absent explicit Provider.

### 3.4. `unset` and Removing a Convention

In modern Gradle versions supporting this API, you can call:

~~~groovy
def p = objects.property(String)
p.convention('A')
p.set('B')
p.unset()  // falls back to convention
~~~

Then `p.get()` is A. **`unset()`** removes the explicit choice, while **`unsetConvention()`** removes the default. The two operations are independent. Gradle has supported `SupportsConvention.unset()`/`unsetConvention()` since Gradle 8.7; on older versions, check JavaDoc/Gradle version and corresponding clearing mechanisms (such as `Property<T>.set(null)` where eligible).

**Note on `null`:** `Property.set(null)` can clear the explicit value so `convention` takes effect, but `null` can cause ambiguity with the `set(Provider)` overload in Groovy and is not the clearest expression of intent. In modern Gradle examples, `unset()` makes intent much more readable.

## 4. Derived Values and Transformations

A **derived Provider** is a new data source defined in terms of one or more preceding sources. It does not need to be materialized into a fixed `String` at declaration time.

### 4.1. `map`: Transforming a Value into a Plain Value

~~~groovy
def moduleName = providers.gradleProperty('moduleName')
    .orElse('catalog')

def artifactName = moduleName.map { name ->
    name + '-service'
}
~~~

`moduleName` is a `Provider<String>`; `artifactName` is also a `Provider<String>`. When `moduleName` has value `catalog`, `artifactName` yields `catalog-service`. Passing `-PmoduleName=payment` lets `artifactName` yield `payment-service`.

**`map`** is appropriate when the transformation takes a `T` and returns a plain `U`: adding prefixes, formatting, parsing numbers, building filenames, computing a setting.

~~~groovy
def count = providers.gradleProperty('threadCount')
    .orElse('4')
    .map { text -> Integer.parseInt(text) }
~~~

If `threadCount=8`, the new Provider holds the integer `8`. If `text` is not a valid number, the parsing error can surface when the Provider is read; `map` is not an auto-correcting validator. Provide clear configuration error messages when parsing fails.

### 4.2. `flatMap`: Selecting or Chaining Another Provider

When the transformation returns not a plain value but a **`Provider<U>`**, use **`flatMap`**:

~~~groovy
def mode = objects.property(String)
mode.convention('dev')

def devUrl = providers.provider { 'http://localhost:8080' }
def prodUrl = providers.provider { 'https://example.org' }

def selectedUrl = mode.flatMap { currentMode ->
    currentMode == 'prod' ? prodUrl : devUrl
}
~~~

- When `mode=dev`, `selectedUrl` draws from `devUrl`.
- When `mode` is set via `set('prod')` before finalization, `selectedUrl` draws from `prodUrl`.
- `flatMap` avoids nested `Provider<Provider<String>>` structures and preserves the link to the chosen source.
- In this example, the URL values are illustrative data; no HTTP requests are executed.

**Do not use `map` to return a `Provider` thinking you received a `String`.** If the closure returns a Provider, `map` creates a Provider of a Provider object; to connect directly to the value supplied by that inner Provider, use `flatMap`.

### 4.3. `zip`: Combining Two Sources

~~~groovy
def first = objects.property(String)
first.convention('Xin chào')

def second = objects.property(String)
second.convention('Gradle')

def sentence = first.zip(second) { a, b ->
    a + ', ' + b + '!'
}
~~~

Reading `sentence` yields **Xin chào, Gradle!**.

- `first` and `second` can have independent sources.
- `sentence` is a new Provider; `sentence` itself is **not** a Property you can call `set` on.
- If either input is absent, the combined result can be absent; to have a fallback, add `orElse` to the relevant source or the resulting Provider.
- There is no need to call `first.get()` or `second.get()` to join them during the configuration phase.

### 4.4. `orElse`: Provider Fallback, Not `set` or `convention`

~~~groovy
def region = providers.gradleProperty('region')
    .orElse('local')

def message = region.map { value -> 'region=' + value }
~~~

If `region` is not provided, `message` gets `region=local`. Running `-Pregion=ap-southeast-1` gives `message` `region=ap-southeast-1`. **`orElse` does not modify** `gradle.properties` and has no effect on other Properties unless you connect this Provider to them.

### 4.5. Diagram of a Value's Path

~~~text
gradle.properties or -PprojectProperty
            |
            v
providers.gradleProperty('recipient') --orElse('Gradle')--> Provider<String>
            |                                                     |
            |                                                     v
            |                                           Property<String> recipient
            |                                            convention(Provider)
            |                                                     |
Property<String> prefix --convention('Xin chào')------------------+
            |                                                     |
            +--------------------- zip ----------------------------+
                                    |
                                    v
                              Provider<String>
                             "Xin chào, Gradle!"
                                    |
                  +-----------------+-----------------+
                  |                                   |
          task.label.convention(...)          task.label.set(...)
             derived default                  derived explicit
                  |                                   |
         user can still set                   another convention
           an explicit value                    cannot beat it
~~~

A **derived** Provider has no independent “priority.” Which source wins depends on its position in the configuration model: inputs to `zip`/`map`/`flatMap`, `Provider.orElse`, and whether the consuming Property attaches the source via `set` or `convention`.

## 5. Choosing `set` or `convention` When Designing Plugins and Tasks

### 5.1. When You Are the Plugin Author

Plugins should typically set **reconfigurable defaults** using `convention`:

~~~groovy
abstract class PublishOptions {
    abstract Property<String> getChannel()
}

def options = extensions.create('publishOptions', PublishOptions)
options.channel.convention('preview')
~~~

This is a **snippet inside `build.gradle`** to illustrate the model (without a real publish task). Users can write:

~~~groovy
publishOptions {
    channel.set('release')
}
~~~

If a plugin uses `set('preview')` for a default value, it creates an **explicit value** and easily conflicts if another plugin also calls `set` on the Property. For public extension contracts, `convention` expresses overridability much more clearly.

### 5.2. When You Are the Extension Consumer

In a build script:

~~~groovy
publishOptions {
    channel.set('release')
}
~~~

This is an explicit override, so `set` should be used. If the value depends on the environment:

~~~groovy
publishOptions {
    channel.set(
        providers.gradleProperty('releaseChannel')
            .orElse('preview')
    )
}
~~~

This wires the Provider to preserve laziness. Readers can see which source determines `channel` and the fallback when absent.

### 5.3. When Configuring Tasks

A task type whose input is modeled by a managed Property:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintChannel extends DefaultTask {
    @Input
    abstract Property<String> getChannel()

    @TaskAction
    void show() {
        println('channel=' + channel.get())
    }
}
~~~

This is a **task type definition**; it cannot run standalone until placed in a `build.gradle` with a task registered. An input property annotated with `@Input` helps Gradle recognize the value used when deciding task execution/up-to-date status. It also lets Gradle perform required-value validation before execution.

When registering:

~~~groovy
tasks.register('printChannel', PrintChannel) {
    channel.convention(
        providers.gradleProperty('releaseChannel')
            .orElse('preview')
    )
}
~~~

A user can explicitly configure `channel` later via `named('printChannel')` if the plugin/task contract allows it. When designing a multi-module plugin, prefer a **plugin-level extension with `convention`** wired into **task inputs**, letting tasks consume that data rather than scattering hardcoded `set` calls across hundreds of tasks.

## 6. Complete Hands-On: Testing Every Branch with Java 17 and Gradle Groovy DSL

The following example is a **runnable project**, containing custom tasks illustrating Providers and a small Java 17 application verifying the toolchain. The Java `main` is independent of Gradle Property sources; the `show*` tasks demonstrate the `set`/`convention`/derived value rules.

### 6.1. Project Structure

~~~text
property-lab/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── demo/
                └── App.java
~~~

Generating the Wrapper adds `gradlew`, `gradlew.bat`, and `gradle/wrapper/`. Use a Gradle version compatible with the chosen JDK/toolchain. On a machine without a Gradle Wrapper yet, run **gradle wrapper** once using an installed Gradle and commit the Wrapper files to Git. Subsequent runs invoke `./gradlew` on Linux/macOS or `.\gradlew.bat` on Windows.

**settings.gradle**

~~~groovy
rootProject.name = 'property-lab'
~~~

**build.gradle** (complete single file, Groovy DSL):

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}

// Task type with Gradle-managed input.
abstract class PrintValue extends DefaultTask {
    @Input
    abstract Property<String> getValueToPrint()

    @TaskAction
    void printValue() {
        println 'value=' + valueToPrint.get()
    }
}

// Two source Properties and one derived Provider.
def prefix = objects.property(String)
prefix.convention('Xin chào')

def recipient = objects.property(String)
recipient.convention(
    providers.gradleProperty('recipient').orElse('Gradle')
)

def greeting = prefix.zip(recipient) { a, b ->
    a + ', ' + b + '!'
}

// Task 1: convention is a derived Provider.
tasks.register('showConvention', PrintValue) {
    group = 'verification'
    description = 'Derived default value'
    valueToPrint.convention(greeting)
}

// Task 2: explicit String via set beats convention.
tasks.register('showExplicit', PrintValue) {
    group = 'verification'
    description = 'Explicit value beats default'
    valueToPrint.convention(greeting)
    valueToPrint.set('Set via set')
}

// Task 3: setting a Provider is also an explicit assignment.
tasks.register('showFromProvider', PrintValue) {
    group = 'verification'
    description = 'Explicit source derived from Provider'
    valueToPrint.convention('task fallback')
    valueToPrint.set(greeting)
}

// Task 4: simple default, no set.
tasks.register('showLiteralDefault', PrintValue) {
    group = 'verification'
    description = 'Convention using a String'
    valueToPrint.convention('Direct default')
}

// run task provided by the application plugin.
tasks.named('run', JavaExec) {
    args 'Gradle'
}
~~~

**src/main/java/demo/App.java**

~~~java
package demo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Guest" : args[0];
        System.out.println("Java 17: " + name);
    }
}
~~~

### 6.2. Testing Four Configuration Styles

On Linux/macOS, run each task individually to observe exact stdout:

~~~bash
./gradlew -q showLiteralDefault
./gradlew -q showConvention
./gradlew -q showExplicit
./gradlew -q showFromProvider
~~~

On PowerShell, replace `./gradlew` with `.\gradlew.bat`:

~~~powershell
.\gradlew.bat -q showLiteralDefault
.\gradlew.bat -q showConvention
.\gradlew.bat -q showExplicit
.\gradlew.bat -q showFromProvider
~~~

When no `recipient` project property is supplied from CLI, environment, or `gradle.properties`, **each task's action output** is respectively:

**showLiteralDefault:**

~~~text
value=Direct default
~~~

**showConvention:**

~~~text
value=Xin chào, Gradle!
~~~

**showExplicit:**

~~~text
value=Set via set
~~~

**showFromProvider:**

~~~text
value=Xin chào, Gradle!
~~~

Explanation:

- `showLiteralDefault` takes the direct default String.
- `showConvention` uses the `greeting` Provider as a **default**.
- `showExplicit` has the same convention, but **set String** overrides it.
- `showFromProvider` also has a convention, yet **set Provider** takes its value from `greeting` even though the task's fallback is a different String.

These lines are stdout generated by `@TaskAction`, excluding other Gradle logs.

### 6.3. Changing Input Source Without Modifying `build.gradle`

Run:

~~~bash
./gradlew -q showConvention -Precipient=Mai
./gradlew -q showExplicit -Precipient=Mai
./gradlew -q showFromProvider -Precipient=Mai
~~~

Output of each command:

**showConvention:**

~~~text
value=Xin chào, Mai!
~~~

**showExplicit:**

~~~text
value=Set via set
~~~

**showFromProvider:**

~~~text
value=Xin chào, Mai!
~~~

You did not have to manually re-set `greeting`. `recipient` has a convention sourced from `providers.gradleProperty('recipient')`; when `-Precipient=Mai` is seen by Gradle, the Provider protocol switches the effective source and `zip` creates the new sentence.

However, `showExplicit` stays unchanged because **`set('Set via set')`** chose an explicit source, stronger than `convention(greeting)`.

### 6.4. Running the Java 17 Application

Linux/macOS:

~~~bash
./gradlew -q run
~~~

PowerShell:

~~~powershell
.\gradlew.bat -q run
~~~

The **Java main** output is:

~~~text
Java 17: Gradle
~~~

If a Java 17 toolchain is not available and auto-download is not configured, Gradle may fail to find a matching JDK; that is an environment issue unrelated to `set`/`convention`.

`App.java` **does not read Gradle Properties directly**. The project intentionally keeps the Java `main` simple to clarify that Provider/Property is a **build** configuration model, and passing values to the application JVM requires configuring `args`/`systemProperty` or an appropriate runtime mechanism. The `run` command above only passes `'Gradle'` as a fixed argument.

### 6.5. Reading Values in the Configuration Phase vs. Execution Phase

In `build.gradle`, this code:

~~~groovy
def early = greeting.get()
tasks.register('showEarly') {
    doLast {
        println 'early=' + early
    }
}
~~~

is an example **not to use as a default design**, because `greeting.get()` occurs **immediately when configuring the build script**, before all plugins and tasks finish configuring. If `prefix`/`recipient` is later modified elsewhere, `early` does not update automatically; for derived task outputs, it can also lose producer dependency metadata.

Instead, the `PrintValue` task in the main example wires `valueToPrint.convention(greeting)` or `valueToPrint.set(greeting)`. Gradle reads the value when the task needs its input; `@Input` clearly declares the data for up-to-date checking and caching under Gradle's rules.

## 7. Advanced Scenarios: Absent Providers and Genuine Fallbacks

### 7.1. A Provider with No Value

~~~groovy
def missing = providers.gradleProperty('optionalKey')

def p = objects.property(String)
p.convention('Default of p')
p.set(missing)
~~~

If `optionalKey` is absent from standard project property sources, `missing` is not present, and `p` also has **no value** when queried. `Default of p` cannot rescue it because `p` was explicitly set to a source. Calling `p.get()` can throw a missing-value error.

To check safely:

~~~groovy
println p.isPresent()
println p.getOrElse('Fallback on read')
~~~

These are two lines illustrating queries. When the value is missing, they print `false` and `Fallback on read` respectively. **`getOrElse`** only supplies a fallback for that single Provider read; it does not alter `p`'s state and is not equivalent to `p.convention(...)`.

### 7.2. Fixing with a Source Fallback or Clearing the Explicit Value

Two options depending on your goal:

~~~groovy
def optional = providers.gradleProperty('optionalKey')

def a = objects.property(String)
a.convention('Default of a')
a.set(optional.orElse('Source fallback'))

def b = objects.property(String)
b.convention('Default of b')
b.set('Temporary')
b.unset()
~~~

When `optionalKey` is missing:

- `a.get()` gets **Source fallback** because `a` was set to a Provider with `orElse`.
- `b.get()` gets **Default of b** because `unset` removed the explicit value.

If you want to preserve the rule “use the Property's convention when the user provides nothing,” either **avoid calling `set`** when absent, or design the Provider chain so the fallback sits where needed.

### 7.3. A Transformed Provider That Remains Absent

~~~groovy
def optional = providers.gradleProperty('nonexistent')
def upper = optional.map { value ->
    value.toUpperCase(java.util.Locale.ROOT)
}
~~~

If `optional` is not present, `upper` is also not present; the closure in `map` does not invent a value. To get a default:

~~~groovy
def safeUpper = optional
    .orElse('default')
    .map { value -> value.toUpperCase(java.util.Locale.ROOT) }
~~~

When `optional` is missing, `safeUpper` returns **DEFAULT**. This illustrates why **transformation** must be distinguished from **fallback**.

## 8. Property Lifecycle: When Can It Change?

A Property may be unconfigured, have a convention, have an explicit value/provider, or be finalized. When Gradle executes a task, task inputs are finalized by Gradle to prevent mid-execution changes.

### 8.1. `finalizeValue`

~~~groovy
def p = objects.property(String)
p.convention('A')
p.set('B')
p.finalizeValue()
~~~

After `finalizeValue()`, `p` has the fixed value **B**. If subsequent code calls `p.set('C')`, Gradle throws an error because the source/value may no longer be modified.

If `p` is backed by a Provider, `finalizeValue()` will **read the Provider and lock in the received value at the time of the call**, stopping further tracking of the Provider source for updates to `p`. Hence calling `finalizeValue` too early can lock in an unintended value.

### 8.2. `finalizeValueOnRead`

~~~groovy
def p = objects.property(String)
p.convention('A')
p.finalizeValueOnRead()
~~~

Gradle waits until **the next read of the value** before finalizing. Before that read, `p` can still be configured per its rules; after the read, subsequent mutations are rejected.

Use this when you want to finish configuration at value consumption time rather than locking immediately at declaration time.

### 8.3. `disallowChanges`

~~~groovy
def base = objects.property(String)
base.convention('A')

def p = objects.property(String)
p.set(base)
p.disallowChanges()
~~~

`disallowChanges()` **forbids direct changes to `p`'s source/value** via calls like `p.set(...)`. Unlike `finalizeValue()`, it **does not immediately query and freeze** the current Provider; if `base` can still legally change before `p` is finalized, the source value can continue to be tracked.

Comparison table:

| API | When Does It Read/Lock the Value? | When to Use? |
|---|---|---|
| **set(...)** | Assigns explicit value/source; does not necessarily query Provider | For users or build logic to set explicit configuration |
| **convention(...)** | Supplies default when no explicit source/value exists | For plugins to set overridable initial values |
| **finalizeValue()** | Queries value and locks immediately | When configuration is complete and must be frozen |
| **finalizeValueOnRead()** | Finalizes on the next read | When wanting to defer locking until actual read |
| **disallowChanges()** | Locks direct source changes without eagerly reading source | After source wiring is done while still needing lazy evaluation |
| **unset()** | Clears explicit source/value, letting convention take effect | When wanting to revert to default |
| **unsetConvention()** | Clears default source | When wanting the Property to have no convention |

**Do not use finalization as a fix for a missing Provider error.** A Provider lacking a value when finalized will still fail. Fix the source, fallback, and wiring order first.

## 9. Values Derived from Task Outputs: Preserving Automatic Dependencies

The Provider API is especially valuable when **one task creates a file** and **another task consumes it**. When outputs are declared properly, wiring Providers allows Gradle to determine which producer task needs to run.

This is **mechanism-illustrative code** placed in a `build.gradle` of a project with those task types. It is not a standalone program replacing the full example in section 6.

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.TaskAction
import org.gradle.api.provider.Property

abstract class ProduceText extends DefaultTask {
    @Input
    abstract Property<String> getContent()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void produce() {
        def f = outputFile.get().asFile
        f.parentFile.mkdirs()
        f.setText(content.get() + '\n', 'UTF-8')
    }
}

abstract class ReadText extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void read() {
        println inputFile.get().asFile.getText('UTF-8').trim()
    }
}

def producer = tasks.register('produceText', ProduceText) {
    content.convention('Hello from producer task')
    outputFile.set(layout.buildDirectory.file('generated/message.txt'))
}

tasks.register('readText', ReadText) {
    inputFile.set(producer.flatMap { task -> task.outputFile })
}
~~~

Meaning:

- `ProduceText` has **`@OutputFile RegularFileProperty`** declared directly on a managed task property.
- `ReadText` has **`@InputFile RegularFileProperty`** so Gradle tracks the file input.
- `producer` is a **`TaskProvider<ProduceText>`**, not an immediately instantiated task.
- `producer.flatMap { task -> task.outputFile }` retrieves the **Provider of the output file** and preserves the producer task relationship; when running `readText`, Gradle knows the producer needs to run if applicable.
- No manual `dependsOn` is required to connect this output file; the Provider carries the data-production dependency.
- `content.get()` and `inputFile.get()` appear **only inside `TaskAction`** during execution; the output file is never read before the producer creates it.

Run:

~~~bash
./gradlew -q readText
~~~

Output produced by the reading task is:

~~~text
Hello from producer task
~~~

**Note:** If you use an isolated Provider like `providers.provider { producer.get().outputFile.get().asFile }` to wrap a task output yourself, Gradle can lose track of the task dependency. Wire from `TaskProvider` to the annotated output `Property` via **`flatMap`**, then transform into other data with **`map`** when needed. Never grab the `File` and read text during build configuration.

## 10. Rules for Choosing an API by Intent

| You Want to... | Use | Avoid Confusing With... |
|---|---|---|
| Plugin sets an overridable default | `property.convention(value)` | `property.set(value)` when users need clear override rights |
| Plugin sets a default from another source | `property.convention(provider)` | `provider.get()` during configuration |
| User overrides with a literal | `property.set(value)` | `convention(value)` |
| User overrides with a dynamic source | `property.set(provider)` | `map` without wiring into a Property |
| Compute a new value from one source | `provider.map { ... }` | `get` followed by early String concatenation |
| Select another Provider based on state | `provider.flatMap { ... }` | `map` returning a nested Provider |
| Combine two sources | `first.zip(second) { a, b -> ... }` | calling `get` on each source too early |
| Provide fallback when source is absent | `provider.orElse(value/provider)` | expecting `convention` to rescue an explicit missing provider |
| Revert to default after `set` | `property.unset()` | changing the default via `set` |
| Block configuration changes after a point | `finalizeValue()`/`finalizeValueOnRead()`/`disallowChanges()` | assuming all three methods read at the same time |
| Access an output file created by another task | `taskProvider.flatMap { it.outputFile }` | grabbing `File` via `get` or custom provider dropping task dependency |

**Good habit:** In plugins, declare managed properties for inputs/outputs, apply `convention` for defaults, let build scripts `set` as needed, use Providers to derive values, and wire directly into tasks. Use `get()` primarily at valid consumption sites—especially `TaskAction`—when Gradle needs the actual value.

## 11. Common Mistakes and Fixes

### Mistake 1: User Called `set`, Plugin Later Calls `convention` Expecting to Override

**Symptom:** Plugin sets `convention('default')`, user calls `set('custom')`, yet task still uses `custom`.

**Explanation:** This is the expected behavior. `set` is an explicit choice; `convention` is a fallback. If a plugin must enforce an unchangeable value, it must design a clear contract and proper validation/finalization; do not repeatedly call `convention` trying to “force” a value.

### Mistake 2: Provider Has No Value, Yet Property Does Not Fall Back to `convention`

**Symptom:** `p.convention('A'); p.set(providers.gradleProperty('missing')); p.get()` reports missing value.

**Explanation:** You selected an explicit source that is an absent Provider. Use `provider.orElse('B')` before `set`, or clear the explicit source with `unset` if you truly want to revert to `convention`.

### Mistake 3: Calling `get()` Too Early

**Symptom:** Value is retrieved before other plugins finish configuring; tasks receive wrong outputs or configuration cache behaves poorly.

**Fix:** Replace the String variable captured from `provider.get()` with a Provider wired to the task's Property. Use `map`/`flatMap`/`zip`, letting Gradle decide when to read the value.

### Mistake 4: Confusing `map` and `flatMap`

**Symptom:** `map { ... }` returns a `Provider` instead of the expected `String`/`File`, causing nesting or type mismatches.

**Fix:** `map` is for transformations returning a **plain value**; `flatMap` is used when the transformation returns a **Provider**. For a task's output, prefer `taskProvider.flatMap` to preserve dependencies.

### Mistake 5: Wrong Property Type

**Symptom:** `Property<Integer>` receives an unparseable String, or `Property<RegularFile>` receives an inappropriate raw path.

**Fix:** Use `map` to convert types with clear rules, such as `Integer.parseInt`, and use `RegularFileProperty`/`DirectoryProperty` with the layout API for file paths. Do not force every setting into `Property<String>` when the data is actually a number, boolean, file, or collection.

### Mistake 6: Missing `@Input` or `@OutputFile`

**Symptom:** Task outputs are cached/up-to-date incorrectly, or Gradle does not know which task produced a consumer's input.

**Fix:** Create custom task types with managed Properties and corresponding annotations. Avoid ad-hoc file reading during configuration or task actions without describing inputs/outputs.

### Mistake 7: Trying to Change a Value After a Task Starts Running

**Symptom:** `set(...)` throws `IllegalStateException` because the Property is already finalized.

**Fix:** Configure values before execution; do not mutate inputs in use while a task action runs. Separate values generated during execution into task outputs or properly modeled providers.

### Mistake 8: Equating Property `convention` with CLI Precedence

**Symptom:** Thinking `-P` always “beats” `set` on a Property regardless of what the build script does.

**Explanation:** `-P` sets a **project property** within the source system of `providers.gradleProperty('key')`. If a Property already called `set('literal')` explicitly, changing the project property via `-P` only affects that Property if it is **actually wired** to that Provider. CLI/user/project precedence applies to project properties; `set`/`convention` applies to the Property being configured.

### Mistake 9: Assuming a Derived Provider Always Updates After Finalization

**Symptom:** Called `finalizeValue()` yet expected the Property to keep tracking later changes to the source Provider.

**Fix:** Defer finalization until the appropriate time and keep Provider wiring intact. Do not modify inputs after values have been finalized.

### Mistake 10: Creating an Arbitrary Provider and Expecting Gradle to Add a Task Dependency

**Symptom:** Consumer runs before producer or reports missing output file.

**Fix:** Use an output Property annotated with `@OutputFile`/`@OutputDirectory` and `taskProvider.flatMap`; avoid wrapping task references inside a detached `providers.provider { ... }`.

## 12. Self-Assessment Exercises

**Exercise 1 — `convention` and `set`.** On a new `Property<String>`, you call `p.convention('A')`, `p.set('B')`, `p.convention('C')`. What does `p.get()` return and why?

**Exercise 2 — Absent Provider.** `p.convention('A')` then `p.set(providers.gradleProperty('unknown'))`, where `unknown` is undeclared. Is `p.get()` guaranteed to return `A`? What are two ways to fix this?

**Exercise 3 — Derived value.** `base` has `convention('order')`, `derived = base.map { it + '-service' }`. Later `base.set('invoice')` is called before `derived` is queried. What value is `derived` expected to yield if not yet finalized?

**Exercise 4 — `map` and `flatMap`.** A closure selects an endpoint `Provider` based on `environment`. Should you use `map` or `flatMap`? Why?

**Exercise 5 — `zip`.** `prefix` defaults to `'Hi'`, `recipient` defaults to `'Alice'`, `sentence = prefix.zip(recipient) { a, b -> a + ' ' + b }`. When `recipient.set('Bob')` is validly configured before locking, what will `sentence` be?

**Exercise 6 — Fallback.** A user wants `local` when `-Pregion` is absent, and the CLI value when `-Pregion` is present. Should you use `providers.gradleProperty('region').orElse('local')` or hardcode `set('local')`?

**Exercise 7 — Finalization.** After `p.set(sourceProvider); p.finalizeValue()`, `sourceProvider` is changed. Does `p` automatically pick up the new value? How does this differ from `disallowChanges`?

**Exercise 8 — Task outputs.** You need to connect `outputFile` (`RegularFileProperty` with `@OutputFile`) of task `generate` to `inputFile` of task `consume`. Should you use `taskProvider.flatMap { it.outputFile }` or call `taskProvider.get().outputFile.get().asFile` during configuration?

**Exercise 9 — CLI and explicit `set`.** A build script has `output.set('manual')`, while `sourceProvider` comes from `-Pname=cli`. If `output` is not wired to `sourceProvider`, will `-P` automatically change `output` to `cli`?

**Exercise 10 — Task input.** Why is declaring `@Input Property<String>` on a custom task more reliable than letting a task read a plain `String`/global variable without an input annotation?

### Suggested Answers

1. **B**: explicit `set` wins over `convention`, even if `convention` is later changed to `C`.
2. **No**: an absent explicit Provider can shadow `convention`; fix with `provider.orElse('B')` before `set` or `unset` the explicit source to fall back to `A`.
3. **invoice-service**, provided the value is not yet finalized and the Provider chain remains properly connected.
4. **flatMap**, because the closure returns a `Provider` for the chosen endpoint.
5. **Hi Bob**.
6. Use `providers.gradleProperty('region').orElse('local')`, then wire the Provider into the consuming Property via appropriate `set` or `convention`.
7. **No**: `finalizeValue` locks the value and stops tracking the source; `disallowChanges` blocks direct changes to `p` without immediately computing/locking the source.
8. Use **`taskProvider.flatMap { it.outputFile }`** to preserve task dependency and lazy wiring.
9. **No**: `-P` only updates the project property source being read; `output` was explicitly set to a literal.
10. `@Input` lets Gradle know the input value for validation, finalization, and execution decisions; variables outside the input model can cause incorrect caching/up-to-date results.

## Official References

- [Gradle User Manual — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): Property, Provider, `map`/`flatMap`/`zip`/`orElse`, and managed properties.
- [Gradle JavaDoc — Property](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Property.html): detailed rules for `set`, `convention`, `set(Provider)`, `unset`, and finalization.
- [Gradle JavaDoc — SupportsConvention](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/SupportsConvention.html): `unset` and `unsetConvention`.
- [Gradle JavaDoc — HasConfigurableValue](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/HasConfigurableValue.html): `finalizeValue`, `finalizeValueOnRead`, `disallowChanges`.
- [Gradle User Manual — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): avoiding early `get()`, wiring task outputs via Provider, declaring inputs/outputs.
- [Gradle User Manual — Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task types, annotations, and lazy configuration.
- [Gradle User Manual — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): project property sources such as `-P`, environment, and `gradle.properties`.

**Remember:** **convention** is the default; **set** selects an explicit value/source; **map, flatMap, and zip** derive new Providers; **orElse** supplies a fallback when a Provider is absent. Wire Providers into input-annotated Properties and let Gradle query them at the right time instead of calling `get()` early. When values must be fixed, apply finalization deliberately according to the configuration lifecycle.
