# Configuring Plugin-Provided Extensions in Gradle

When applying a Gradle plugin, you often see DSL blocks such as `java { ... }`, `application { ... }`, `jacoco { ... }`, `publishing { ... }`, `checkstyle { ... }`, or blocks from an internal plugin like `salutation { ... }`. These blocks are not random Groovy or Kotlin syntax: most of them are **configuration points registered by a plugin with the Gradle model**, usually via an **extension object**.

Understanding extensions properly lets you answer questions like: Why does `application { mainClass = 'example.Main' }` only work after applying the Application plugin? How does `mainClass` differ from `tasks.named('run')`? How do you set default values while letting individual modules or CI override them? Why does Kotlin DSL sometimes report `Unresolved reference: application` even though you called `apply(plugin = "application")`? And how does a plugin affect tasks without waiting for `afterEvaluate`?

This lesson belongs to **Plugin Usage** in **Build Tool Gradle**, focusing on **configuring plugin-provided extensions** from the plugin user's perspective, while explaining enough internal mechanics to use plugins properly.

After this lesson, you will be able to:

1. Distinguish **plugin ID**, **Project extension**, **task**, **configuration**, **extra property**, and **dependency**.
2. Read a plugin's DSL documentation to find its **extension name**, **type**, properties, default values, and lifecycle.
3. Configure extensions in **Groovy DSL** and **Kotlin DSL** via DSL blocks or `ExtensionContainer`.
4. Use `Property<T>`, `Provider<T>`, `convention(...)`, and `set(...)` with proper lazy semantics.
5. Run a **Java 17** example using the `java` and `application` extensions with the Gradle Wrapper.
6. Run a **custom plugin example in `buildSrc`** to see an extension created, configured, and wired to a task by a plugin.
7. Troubleshoot errors caused by unapplied plugins, wrong scope configuration, wrong property names, missing Kotlin type-safe accessors, and reading values too early.

## 1. What Is an Extension?

A **Gradle extension** is a configuration object registered into the `ExtensionContainer` of an extension-aware Gradle object (usually `Project`). A plugin creates an extension to expose a **named configuration API**, instead of forcing users to directly modify the plugin's internal tasks or details.

Example:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.Main'
    applicationDefaultJvmArgs = ['-Dexample.mode=learning']
}
```

Breakdown:

- `id 'application'` **applies** the Application plugin to the current project.
- The plugin registers an **extension named `application`**, of type `JavaApplication`.
- `application { ... }` **configures the extension object**, without directly running the application.
- `mainClass` specifies the Java class containing `public static void main(String[] args)` so the plugin can configure the `run` task, start scripts, and distribution.
- `applicationDefaultJvmArgs` provides default JVM arguments; the plugin uses them when configuring `run` and distribution launch scripts.
- `./gradlew run` is what actually **executes the task** to run the program.

In short: **plugins provide capabilities; extensions let users tune those capabilities; tasks do the work**.

### Relationship Diagram

```mermaid
flowchart TD
    P["plugins { id 'application' }"] --> A["ApplicationPlugin.apply(Project)"]
    A --> E["Project.extensions: application / JavaApplication"]
    A --> T["Tasks: run, startScripts, distZip, installDist..."]
    U["application { mainClass; JVM args }"] --> E
    E --> T
    C["./gradlew run"] --> T
    T --> J["JVM runs example.Main"]
```

This is a conceptual diagram: the plugin may use Providers to wire the extension to tasks at configuration time. **Modifying an extension does not execute task actions immediately.**

## 2. How Extensions Differ from Other Objects

| Component | Example | Role | How to Interact |
| --- | --- | --- | --- |
| **Plugin** | `id 'application'`, `id 'java'` | Adds capabilities/model to a project | `plugins {}`, `pluginManager.apply(...)` |
| **Extension** | `application`, `java`, `jacoco` | Configuration object exposed by a plugin | `application { ... }`, `extensions.configure(...)` |
| **Task** | `run`, `compileJava`, `test` | Work executed along the task graph | `tasks.named('run') { ... }`, `./gradlew run` |
| **Configuration** | `implementation`, `runtimeClasspath` | Declares/resolves dependencies by role | `dependencies {}`, `configurations.named(...)` |
| **Extra property** | `ext.releaseChannel = 'beta'` | Dynamic data attached to a Project | `project.ext`, `extensions.extraProperties` |
| **Project property** | `-PreleaseChannel=beta` | Input parameter to the build | `providers.gradleProperty('releaseChannel')` |
| **Repository** | `mavenCentral()` | Source for downloading dependencies/plugins by scope | `repositories {}`, `pluginManagement.repositories {}` |

Names may look similar while having different scopes. For example, `java { ... }` is the `JavaPluginExtension` **extension**, while `tasks.named('compileJava')` is a **TaskProvider** for a task of type `JavaCompile`. You typically configure the toolchain on the extension and fine-tune specific options on the task:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('compileJava', JavaCompile) {
    options.encoding = 'UTF-8'
}
```

The two configurations serve two levels:

- **Extension `java`:** overall policy of the Java plugin in the project.
- **Task `compileJava`:** specific properties of the compilation task, usually inheriting conventions from the extension.

Do not create an extra property named `java` or `application` to mimic an extension, as it can cause dynamic lookup collisions in Groovy DSL.

## 3. When Does a Plugin Create an Extension?

When a plugin is **applied**, Gradle runs the plugin's `Plugin.apply(...)` logic. A plugin can create an extension using an API like:

```groovy
// Code snippet inside a Plugin<Project> (not a standalone build.gradle).
def extension = project.extensions.create(
    'salutation',
    SalutationExtension
)
```

From that point on, the Project has an extension named `salutation`. In Groovy DSL, the extension can be configured through a correspondingly named block:

```groovy
salutation {
    recipient.set('Gradle')
}
```

**Condition:** the plugin must actually have registered the extension with the exact name, on the exact Project, at the right time. If `salutation` does not exist yet, Gradle cannot guess its type or create it merely because you wrote a block with that name.

### `plugins {}` Makes Ordering Clear

Good example:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.Main'
}
```

`plugins {}` is the declarative plugin mechanism processed by Gradle at the right stage before the script body. That ensures Gradle knows the extensions, configurations, and tasks created by the plugin.

Error-prone example:

```groovy
// Error illustration: plugin has not been applied yet.
application {
    mainClass = 'example.Main'
}
```

In a project where no other plugin created an `application` extension, Gradle may report that method/property `application` cannot be found. **Fix by applying the plugin**, not by creating `def application = [:]` to work around the error.

### Does `apply plugin:` Work?

Groovy DSL supports:

```groovy
apply plugin: 'application'

application {
    mainClass = 'example.Main'
}
```

When the two lines execute sequentially, the Application plugin has already been applied before the extension is configured. However, **prefer `plugins {}`** for modern builds because it is clearer, manages plugin versions easily, and works cleanly with IDEs and Kotlin type-safe accessors.

In Kotlin DSL, this difference is especially critical; see Section 8.

## 4. Read Plugin Documentation Before Configuring

A plugin can register one or more extensions. **The plugin ID does not have to match the extension name.**

Core plugin examples:

| Plugin ID | Typical Extension | Meaningful Settings |
| --- | --- | --- |
| `java` | `java` | `toolchain.languageVersion`, source/target compatibility, source/javadoc jar. |
| `application` | `application` | `mainClass`, `mainModule`, `applicationDefaultJvmArgs`, `executableDir`. |
| `jacoco` | `jacoco` | `toolVersion`, report paths for JaCoCo. |
| `checkstyle` | `checkstyle` | `toolVersion`, `configDirectory`, reports/task policies per API. |
| `maven-publish` | `publishing` | `publications`, `repositories` used when publishing. |

Property/API names can change across Gradle/plugin versions. Do not blindly paste an `android {}`, `kotlin {}`, or `spotless {}` block from an old tutorial into a project with a newer plugin version without checking its DSL documentation.

Correct approach:

1. Identify the **plugin ID**, plugin version, and Gradle Wrapper version.
2. Check **which extension name** and **type** the plugin provides.
3. Check whether properties are `Property<T>`, `DirectoryProperty`, `ListProperty<T>`, or traditional JavaBean getters/setters.
4. Read **defaults/conventions** and required values.
5. Check which **tasks**, **configurations**, and **phase** the property affects.
6. Write the configuration block and run a small task to verify instead of guessing from property names.

For instance, `application.mainClass` is a `Property<String>` in current Gradle; `applicationDefaultJvmArgs` is a list/Iterable exposed via traditional getter/setter. **Do not assume every extension property has `.set(...)`** just because many newer APIs use Providers.

## 5. Runnable Example 1: `application` and `java` Extensions with Java 17

This is a complete example using **core plugins**, needing no external repositories or libraries. The goal is to observe **an extension block changing the behavior of the `run` task**, while the Java code remains a standard program that can be compiled/run with `javac` and `java`.

### 5.1. Structure

```text
gradle-extension-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── example/
                └── Main.java
```

You need JDK 17 to compile/run Java 17. Use Gradle Wrapper 8.10.2 or a Gradle version compatible with Java 17. If the project does not have a Wrapper yet and a compatible Gradle is installed locally, you can generate it once:

```bash
gradle wrapper --gradle-version 8.10.2
```

Then use `./gradlew` on Linux/macOS or `gradlew.bat` on Windows. Wrapper files must be generated legitimately by Gradle; never create a fake `gradle-wrapper.jar`.

### 5.2. `settings.gradle`

```groovy
rootProject.name = 'gradle-extension-lab'
```

### 5.3. Complete `build.gradle`, Groovy DSL

```groovy
plugins {
    id 'application'
}

// The application plugin automatically applies the java plugin.
// This block configures the project's JavaPluginExtension.
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

// This block configures the JavaApplication extension.
application {
    mainClass = 'example.Main'
    applicationDefaultJvmArgs = ['-Dexample.mode=from-extension']
}
```

You do not need to call `tasks.register('run')`: the Application plugin already provides the `run` task (type `JavaExec`). **The `application` extension is where you declare the main class and JVM arguments**, and the plugin configures the related tasks.

### 5.4. `src/main/java/example/Main.java`

```java
package example;

import java.util.Locale;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String mode = System.getProperty("example.mode", "missing");
        System.out.println("Mode=" + mode);
        System.out.println("Uppercase=" + "Gradle".toUpperCase(Locale.ROOT));
    }
}
```

The code uses standard Java APIs and imports no Gradle classes. The extension only affects **how Gradle compiles and launches** the application; it does not turn `Main.java` into Gradle code.

### 5.5. Running via the Wrapper

```bash
./gradlew -q run
```

If the project is set up properly and a Java toolchain is available, the stdout **printed by the Java application** is:

```text
Mode=from-extension
Uppercase=GRADLE
```

Explanation:

- `java.toolchain.languageVersion=17` instructs Gradle to select Java toolchain 17 for applicable Java tasks.
- `application.mainClass` tells `run` which class to execute.
- `applicationDefaultJvmArgs` passes `-Dexample.mode=from-extension` to the application JVM.
- `Main.main` reads the system property via `System.getProperty` and prints it.
- If you change the extension to `applicationDefaultJvmArgs = ['-Dexample.mode=changed']`, the next run (when configuration applies) will print `Mode=changed`.

This is **configuration behavior of the Application plugin**, not proof that any `-D` passed to `gradlew` automatically forwards to the application. `run` starts a JVM for the program; system properties of the Gradle JVM and the application JVM live in separate scopes.

### 5.6. Running Java 17 Without Gradle

From root on Linux/macOS, if JDK 17 is installed:

```bash
mkdir -p manual-classes
javac -d manual-classes src/main/java/example/Main.java
java -Dexample.mode=manual -cp manual-classes example.Main
```

Exact stdout:

```text
Mode=manual
Uppercase=GRADLE
```

In this `java` command, you **manually pass** the `-Dexample.mode=manual` system property. If you omit it:

```bash
java -cp manual-classes example.Main
```

then:

```text
Mode=missing
Uppercase=GRADLE
```

No Application plugin is running in the direct `java` invocation, so **the extension does not automatically supply JVM arguments to manual Java commands**.

On Windows, run `gradlew.bat -q run`; the equivalent `javac`/`java` commands with a single output directory are still valid. For multi-entry classpaths, the separator on Windows is `;`, while on Unix it is normally `:`.

### 5.7. Trying to Remove an Extension Setting

Omitting `application { mainClass = 'example.Main' }` without providing a main class via another mechanism and then running `run` can fail because the Application plugin does not know the program entry point. Simply having `compileJava` or a `Main.java` file does not guarantee Gradle will guess the right main class.

Omitting `applicationDefaultJvmArgs` while keeping the main class still allows the program to run, but outputs `Mode=missing`, because the JVM does not receive the default argument expected by the application.

## 6. A Project Can Have Multiple Extensions Simultaneously

The Application plugin also applies the Java plugin and Distribution plugin, so a project can have extensions such as `java`, `application`, `distributions`, and `sourceSets`. Each extension describes **one configuration domain**; not all properties live inside `application`.

Example:

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'example.Main'
}

sourceSets {
    main {
        java.srcDir 'src/generated/java'
    }
}
```

This is an **additional configuration snippet**, requiring real sources when the build compiles. `sourceSets` is an extension holding the source sets exposed by the Java plugin; `sourceSets.main` is **an element inside the container**, not a new Project extension named `main`.

**Distinguishing root extensions from nested configuration:**

```text
Project
├── extensions["java"]           -> JavaPluginExtension
│   └── toolchain                 -> JavaToolchainSpec
├── extensions["application"]    -> JavaApplication
│   └── mainClass                 -> Property<String>
├── extensions["sourceSets"]     -> SourceSetContainer
│   └── main                      -> SourceSet
└── tasks["run"]                  -> JavaExec Task
```

You need to know **which object owns a property** to configure it properly. Do not write `java { mainClass = ... }`, because mainClass belongs to the Application extension. Do not write `application { toolchain { ... } }` in current Java plugin APIs, because toolchain belongs to the Java extension.

## 7. Configuring via DSL Blocks or `ExtensionContainer`

Groovy blocks such as:

```groovy
application {
    mainClass = 'example.Main'
}
```

are the easiest to read when supported by the plugin. However, Gradle also provides explicit APIs on `Project.extensions`.

### 7.1. Lookup by Name

```groovy
// build.gradle snippet: only use after applying the application plugin.
def appExt = extensions.getByName('application')
appExt.mainClass.set('example.Main')
```

- `getByName('application')` returns the extension if present, **throws an error** if missing.
- `findByName('application')` returns `null` if it does not exist.
- Lookup by name is useful when writing generic logic or checking for an extension that might not exist.

Do not write `extensions.getByName('run')` to find a task: `run` lives in the **TaskContainer**, not the ExtensionContainer.

### 7.2. Lookup by Type

```groovy
import org.gradle.api.plugins.JavaApplication

plugins {
    id 'application'
}

def appExt = extensions.getByType(JavaApplication)
appExt.mainClass.set('example.Main')
```

This is an **alternative** to the `application { ... }` block; do not write both just to set the same mainClass. Lookup by type works well when DSL names vary across plugins/versions while the public API type is known.

Common methods:

| Method | When Present | When Absent |
| --- | --- | --- |
| `extensions.getByName('application')` | Returns extension object | Throws not-found error. |
| `extensions.findByName('application')` | Returns extension object | `null`. |
| `extensions.getByType(JavaApplication)` | Returns typed extension | Throws error if missing. |
| `extensions.findByType(JavaApplication)` | Returns typed extension | `null`. |
| `extensions.configure('application') { ... }` | Configures extension by name | Throws error if missing. |
| `extensions.configure(JavaApplication) { ... }` | Configures by type | Throws error if missing. |

**Note:** do not create an extension via `extensions.create('application', ...)` when the Application plugin already creates it. Registering duplicate names can throw errors and/or cause conflicting plugin models. Plugin **consumers** normally only **configure**, never recreate plugin extensions.

### 7.3. Configuring by Type

```groovy
import org.gradle.api.plugins.JavaPluginExtension

plugins {
    id 'java'
}

extensions.configure(JavaPluginExtension) { ext ->
    ext.toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

This is an explicit form equivalent to:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Pick one consistent style for your project. When a plugin API lacks a natural block name or inside plugin/convention code lacking type-safe accessors, `extensions.configure(Type, Action)` is usually the clearest option.

## 8. Groovy DSL vs. Kotlin DSL: Same API, Different Access Mechanisms

### 8.1. Kotlin DSL with Plugins in `plugins {}`

With the same Java 17 example:

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.Main")
    applicationDefaultJvmArgs = listOf("-Dexample.mode=from-extension")
}
```

Here `application` and `java` are **type-safe model accessors** generated by Gradle because the corresponding extensions are already present after `plugins {}`.

`mainClass.set(...)` configures `Property<String>`. `applicationDefaultJvmArgs = listOf(...)` is a list setter; the two APIs have different types, both valid under the JavaApplication DSL.

In newer Kotlin DSL versions, lazy assignment with `=` is also supported for many properties, though using `.set(...)` while learning and in code needing broad compatibility helps readers recognize a **Gradle Property** rather than a regular Kotlin variable.

### 8.2. Why Doesn't `apply(plugin = "application")` Always Create the `application {}` Accessor?

Error-prone Kotlin DSL example:

```kotlin
// Snippet illustrating the type-safe accessors issue.
apply(plugin = "application")

application {
    mainClass.set("example.Main")
}
```

Type-safe accessors in Kotlin DSL are generated from the model known **immediately after `plugins {}`**, before the script body runs. A plugin applied dynamically in the script body may create extensions **too late for accessor generation**. Thus `application {}` may fail to compile even though the plugin is applied in the same script.

Best approach:

```kotlin
plugins {
    application
}

application {
    mainClass.set("example.Main")
}
```

If you cannot change how the plugin is applied, use the typed API:

```kotlin
import org.gradle.api.plugins.JavaApplication

apply(plugin = "application")

configure<JavaApplication> {
    mainClass.set("example.Main")
}
```

`configure<JavaApplication>` uses the type via Kotlin DSL/ExtensionContainer, without needing a generated accessor for the name `application`. Similarly, for the Java plugin you can use `configure<JavaPluginExtension> { ... }` after the plugin is applied.

### 8.3. Inspecting the Type-Safe Accessors Report

When Kotlin DSL reports `Unresolved reference` for an extension name provided by a plugin:

```bash
./gradlew kotlinDslAccessorsReport
```

This command (in Gradle versions supporting the task) lists the accessors generated for the model. You can also read plugin docs, inspect types in Javadoc/Kotlin APIs, or check plugin sources when truly needed.

**Do not fix `Unresolved reference` by adding `val application = ...` arbitrarily**: that can create a Kotlin variable shadowing the extension without properly configuring the plugin.

## 9. `Property<T>`, `Provider<T>`, and Default Values in Extensions

Many modern plugins expose extensions via **Gradle-managed properties**:

- `Property<String>`: a configurable `String` value.
- `Property<Boolean>`: a `Boolean` value retrievable lazily.
- `RegularFileProperty`: a typed file path.
- `DirectoryProperty`: a typed directory path.
- `ListProperty<T>`, `SetProperty<T>`, `MapProperty<K,V>`: lazily configurable collections.
- `Provider<T>`: supplies/transforms values only, without `set` capability like `Property`.

Mental model:

```text
Provider/Project property/Environment
                 │
                 ▼
   Extension Property<T> (set/convention)
                 │
                 ▼
       Task Property<T> @Input
                 │
                 ▼
        @TaskAction when value is needed
```

### `set(...)` vs. `convention(...)`

```groovy
// Code snippet inside plugin, after obtaining SalutationExtension.
extension.recipient.convention('Gradle')
extension.prefix.convention('Hello')
```

`convention` sets a **default** when the user has not supplied a value. Consumers can override it:

```groovy
salutation {
    recipient.set('Team')
    prefix.set('Xin chào')
}
```

An explicit value via `set` takes precedence over a convention. **Setting a convention does not lock the property**; users can still configure it further per the plugin's contract.

The following example reads from a Gradle project property:

```groovy
// In Plugin<Project>, after creating the extension.
extension.recipient.convention(
    project.providers.gradleProperty('salutationRecipient').orElse('Gradle')
)
```

When running `./gradlew sayHello -PsalutationRecipient=CI`, if the user has not called `recipient.set(...)` in the build script, the extension can receive `CI` via the Provider. If the user **did explicitly set** recipient, the explicit value normally overrides the convention.

### Why Avoid `.get()` During Configuration?

```groovy
// Discouraged in a plugin when simply wiring data.
task.recipient.set(extension.recipient.get())
```

This reads the extension's value **right when the configuration action runs**, which may be too early while the user still intends to configure the extension. It also loses the benefits of lazy provider wiring.

Prefer:

```groovy
task.recipient.set(extension.recipient)
```

Now the Task property holds the **extension's Provider**, instead of capturing an eagerly resolved string. With custom tasks annotated with `@Input`, Gradle also gets enough information to fingerprint inputs and evaluate up-to-date status appropriately.

**`.get()` is not always wrong.** Inside `@TaskAction` or when an API strictly requires a finalized value, `.get()` is appropriate. The mistake is reading the value before it is genuinely needed, especially inside plugin `apply(...)` or top-level build scripts.

## 10. Runnable Example 2: `buildSrc` Plugin Providing the `salutation` Extension

This example goes deeper into plugin usage: we **create a small plugin**, let it expose an extension and wire it to a typed task, and then **use the plugin just like any other plugin**. It helps you see why `salutation { ... }` works.

This example can be built **inside the same `gradle-extension-lab` from Section 5**, because `buildSrc` is build logic loaded by Gradle for the root project. No online plugin publishing is needed.

### 10.1. Expanding the Directory Tree

```text
gradle-extension-lab/
├── settings.gradle
├── build.gradle
├── src/main/java/example/Main.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── buildSrc/
    ├── build.gradle
    └── src/main/groovy/example/gradle/
        ├── SalutationExtension.groovy
        ├── SalutationTask.groovy
        └── SalutationPlugin.groovy
```

`buildSrc` is built by Gradle before the main script and placed on the buildscript classpath. The example's plugin ID is `example.salutation`. Its classes live in package `example.gradle`; do not confuse them with the Java application package `example`.

### 10.2. `buildSrc/build.gradle`

```groovy
plugins {
    id 'groovy'
    id 'java-gradle-plugin'
}

gradlePlugin {
    plugins {
        salutation {
            id = 'example.salutation'
            implementationClass = 'example.gradle.SalutationPlugin'
        }
    }
}
```

- `groovy` compiles plugin classes written in Groovy.
- `java-gradle-plugin` registers the plugin ID and generates the necessary metadata/descriptor.
- `implementationClass` points to the class implementing `Plugin<Project>`.
- This is a **`buildSrc` file**, not a block to add to the app's `build.gradle`.
- Since it uses Gradle API/Groovy bundled with the build tool, the example needs no external repositories just to fetch libraries for the plugin itself.

### 10.3. `SalutationExtension.groovy`

```groovy
package example.gradle

import org.gradle.api.provider.Property

abstract class SalutationExtension {
    abstract Property<String> getRecipient()
    abstract Property<String> getPrefix()
}
```

This is an **extension type** with two Gradle properties. Gradle generates an implementation for the managed abstract class and initializes the `Property<String>` instances without requiring manual mutable fields and setters.

In a production plugin, you can use an interface or abstract type with a clear contract, validation for empty values, and domain-specific rules. In the lab, two simple Strings suffice.

### 10.4. `SalutationTask.groovy`

```groovy
package example.gradle

import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class SalutationTask extends DefaultTask {

    @Input
    abstract Property<String> getRecipient()

    @Input
    abstract Property<String> getPrefix()

    @TaskAction
    void sayHello() {
        println(prefix.get() + ', ' + recipient.get() + '!')
    }
}
```

Important:

- Both task properties have `@Input` because they affect the action's output.
- `@TaskAction` runs **when the task executes**, not when the plugin is applied.
- The task only prints to console and declares no output file. That fits the demo, though it does not automatically make outputs cacheable; production tasks producing files need `@OutputFile`/`@OutputDirectory`.
- `prefix.get()` and `recipient.get()` sit **inside the task action**, once the required values have already been configured.

### 10.5. `SalutationPlugin.groovy`

```groovy
package example.gradle

import org.gradle.api.Plugin
import org.gradle.api.Project

class SalutationPlugin implements Plugin<Project> {

    @Override
    void apply(Project project) {
        // Create the extension belonging to the project where the plugin is applied.
        def extension = project.extensions.create(
            'salutation',
            SalutationExtension
        )

        // Defaults that users can override.
        extension.recipient.convention('Gradle')
        extension.prefix.convention('Hello')

        // Task is registered lazily.
        project.tasks.register('sayHello', SalutationTask) { task ->
            task.group = 'learning'
            task.description = 'Print a configurable greeting'

            // Wire Providers instead of calling extension.get() prematurely.
            task.recipient.set(extension.recipient)
            task.prefix.set(extension.prefix)
        }
    }
}
```

Note three distinct actions in `apply`:

1. `extensions.create('salutation', ...)`: **creates the extension object** with the name the DSL will use.
2. `.convention(...)`: **sets default values**, without forcing users to configure every field.
3. `tasks.register('sayHello', SalutationTask)`: **registers a TaskProvider** for the task; configures task properties from extension providers, avoiding forcing task realization just to fetch values.

`sayHello` is not invoked when the plugin is applied. This logic ensures **the `sayHello` task uses the latest appropriate values** supplied through the extension before the task runs.

### 10.6. Root `build.gradle` After Adding the Plugin (Complete)

Replace `build.gradle` from Section 5 with:

```groovy
plugins {
    id 'application'
    id 'example.salutation'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'example.Main'
    applicationDefaultJvmArgs = ['-Dexample.mode=from-extension']
}

// The user configures the extension provided by the internal plugin.
salutation {
    prefix.set('Xin chào')
    recipient.set('Gradle')
}
```

This is a **complete file**; do not keep two `plugins {}` configurations in the same file and declare plugins twice. Java source `Main.java` and `settings.gradle` stay unchanged.

### 10.7. Running and Comparing Both Tasks

```bash
./gradlew -q sayHello
```

Exact stdout of `SalutationTask`:

```text
Xin chào, Gradle!
```

Run the Java Application:

```bash
./gradlew -q run
```

Stdout:

```text
Mode=from-extension
Uppercase=GRADLE
```

**Two independent extensions:** `salutation` controls the internal plugin's `sayHello` task; `application` controls the Application plugin's `run` task. Configuring `salutation.prefix` does not automatically alter `applicationDefaultJvmArgs`, unless a plugin explicitly wires the two together.

### 10.8. Testing Defaults with `convention`

If you remove the entire `salutation { ... }` block while keeping the plugin applied, `sayHello` uses the conventions:

```text
Hello, Gradle!
```

If you only configure `recipient.set('Team')` and keep the default prefix:

```text
Hello, Team!
```

If you want to pass it from the command line without explicitly writing `recipient.set` in the script, the plugin can change the convention as shown in Section 9:

```groovy
extension.recipient.convention(
    project.providers.gradleProperty('salutationRecipient').orElse('Gradle')
)
```

Then:

```bash
./gradlew -q sayHello -PsalutationRecipient=CI
```

prints `Hello, CI!` if you did not override prefix and recipient elsewhere. This is a **plugin code modification**, not the default behavior of the plugin version in Section 10.5 — the original version intentionally does not read `-P`.

## 11. Why Is How a Plugin Wires Extensions to Tasks Important?

A plugin should not force users to configure each task individually when tasks share a common policy. Typical design:

```text
User:
    salutation { prefix.set('Xin chào') }

Plugin:
    extension.prefix: Property<String>
         │
         └── task.prefix.set(extension.prefix)

Task:
    @Input Property<String> prefix
         │
         └── @TaskAction: println(prefix.get())
```

When an extension value is a Provider or Property, passing the Provider directly to the task property preserves **lazy value wiring**. This is also the foundation allowing Gradle to track task inputs instead of a plugin secretly reading global variables inside an action.

### Do Not Read Properties Right When Applying the Plugin

Anti-pattern:

```groovy
void apply(Project project) {
    def ext = project.extensions.create('salutation', SalutationExtension)
    def prefixNow = ext.prefix.get()  // May not be assigned yet.

    project.tasks.register('sayHello') {
        doLast { println prefixNow }
    }
}
```

This is an **intentionally wrong snippet**, not the plugin version to run. `prefix` may not be set yet so `.get()` throws a "no value specified" error; or `prefix` may have a convention while the user still intends to change it in `build.gradle` after the plugin is applied. Reading early like this can capture the wrong value.

The right way is to **set conventions**, **pass providers**, and **read inside the task action** or the consuming API that actually needs the value.

### Is `afterEvaluate` the Cure?

Historically, some plugins called:

```groovy
project.afterEvaluate {
    // Read extension after build.gradle has been evaluated.
}
```

However, this is **not a good default** for new plugins: it depends on callback order, composes poorly across multiple plugins, and can make build logic incompatible with the configuration cache and lazy configuration models. If the goal is merely waiting for user extension configuration, wiring `Property`/Provider to tasks is simpler and safer.

Only use `afterEvaluate` when an API strictly forces it and you understand its limitations; do not use it to "patch" errors caused by premature `.get()` calls.

## 12. Configuring an Extension When Its Plugin May Be Applied by Another Plugin

In build logic or convention plugins, you may want to configure the Java extension **only if the Java plugin appears**, regardless of apply order. Do not call `extensions.getByType(JavaPluginExtension)` before the plugin is applied and hope it shows up later.

In a Groovy plugin or build script:

```groovy
import org.gradle.api.plugins.JavaPluginExtension

pluginManager.withPlugin('java') {
    extensions.configure(JavaPluginExtension) { javaExt ->
        javaExt.toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

`pluginManager.withPlugin('java')` registers an action **that runs after the Java plugin is applied**; if the Java plugin is already applied, the action can run immediately. It coordinates plugins without needing `afterEvaluate`.

**This is a configuration snippet:** if the Java plugin is never applied in that project, the action will not run and the Java extension will not be created automatically. If the goal is to require the Java plugin, you can explicitly call `pluginManager.apply('java')` in the plugin or declare `plugins { id 'java' }` in the project.

Kotlin DSL equivalent in plugins/build logic:

```kotlin
pluginManager.withPlugin("java") {
    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

This is a **snippet** requiring `import org.gradle.api.plugins.JavaPluginExtension` and a Kotlin DSL context providing the `configure<T>()` extension. In a binary Kotlin plugin written against the plain Gradle API, you can use `project.extensions.configure(JavaPluginExtension::class.java) { ... }`.

### Multiple Plugins Configuring the Same Extension

Suppose one plugin sets `java.toolchain.languageVersion` convention to 17, while a module requires Java 21. A good policy:

- Convention plugins set **default values** via `convention` when appropriate.
- Modules set **explicit values** via `set` if permitted.
- If the organization mandates an unchangeable target, model the policy and validation explicitly instead of calling `set` multiple times relying on accidental ordering.
- Avoid calling `finalizeValue()` too early; finalized properties can no longer be modified, causing confusing errors when another plugin tries to configure them.

Do not rely on "plugin A applies first so A's properties win over B" as a general rule: **each property's semantics** (`convention`, `set`, `finalize`, container mutation) determine the outcome.

## 13. Extension Scope in Multi-Project Builds

Each **Project** has its own `ExtensionContainer`. Applying the `application` plugin at root does not mean every subproject `:api`, `:lib`, `:app` automatically gets the `application` extension.

Example:

```text
root/
├── settings.gradle
├── build.gradle
├── lib/build.gradle
└── app/build.gradle
```

```groovy
// root/build.gradle — merely declares the plugin available for modules.
plugins {
    id 'application' apply false
}
```

In `app/build.gradle`:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.app.Main'
}
```

In `:lib`, if only `java-library` is applied, the `application` extension **does not exist**; you should configure `java {}` and extensions belonging to `java-library`.

**Note:** for core Gradle plugins, you do not even need `id 'application' apply false` at root just so a subproject can use it; this snippet illustrates plugin application scope management, not a mandatory requirement. In practice, put the right plugin in the module that needs it and keep root minimal.

### Avoid Blindly Writing `subprojects { application { ... } }`

```groovy
subprojects {
    application {
        mainClass = 'example.Main'
    }
}
```

This snippet fails on modules that do not apply the Application plugin. Moreover, a single main class is not suitable for every project.

Better solutions:

- Use a **convention plugin** for projects sharing the same role.
- Have plugins check and configure extensions by type or via `pluginManager.withPlugin`.
- Each module configures its own specific properties such as `application.mainClass`.
- Avoid cross-project configuration from root when unnecessary; it increases coupling and hinders certain Gradle optimizations.

With the internal plugin in Section 10, `salutation` is likewise created **on each Project that applies `example.salutation`**. `:app` can have `salutation.prefix='Hello'` while `:lib` has `salutation.prefix='Hi'` without conflict when the plugin is applied to both projects.

## 14. Configuring an Extension Does Not Configure Every Task Provided by the Plugin

A plugin can provide an extension alongside multiple tasks. An extension block typically sets **general defaults/policies**, though you may still need to configure individual tasks.

Java plugin example:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

- `java.toolchain`: selects the Java toolchain for applicable tasks of the plugin.
- `tasks.withType(JavaCompile).configureEach`: sets encoding on Tasks of type JavaCompile.
- `configureEach` is a **lazy task configuration** API, well-suited for builds with many modules/tasks.

This is better than `tasks.all { ... }` or `tasks.getByName(...)` just to configure tasks that may never need to be realized.

With the Application plugin, `applicationDefaultJvmArgs` sets defaults for `run` and generated start scripts. If you want to add a system property **only for the `run` task**:

```groovy
tasks.named('run', JavaExec) {
    systemProperty 'example.onlyRun', 'true'
}
```

This is an **additional configuration snippet** after applying the Application plugin; it does not mean changing `applicationDefaultJvmArgs` on the extension, as generated distribution scripts have their own semantics.

**Do not use `project.extensions.getByName('run')` to configure a task**; use TaskContainer.

## 15. Extensions with Nested Containers

Some extensions not only hold simple values, but also expose **named containers** or nested DSLs. Examples include `sourceSets` (of the Java plugin), `publishing.publications` (of the Maven Publish plugin), and `distributions`.

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java.srcDir 'src/custom/java'
        resources.srcDir 'src/custom/resources'
    }
}
```

`sourceSets` is an extension holding named `SourceSet` elements; `main` is not a new Project extension. If you only need to **configure an already-known element**, you can write:

```groovy
sourceSets.named('main') {
    java.srcDir 'src/custom/java'
}
```

This assumes the Java plugin already created the `main` source set, and the actual source directory should exist when tasks use it.

With `maven-publish`:

```groovy
plugins {
    id 'maven-publish'
}

publishing {
    publications {
        // Only the location to configure publications; real components/artifacts are needed.
    }
    repositories {
        // Only the location to declare the publishing destination.
    }
}
```

This **is not a build ready to publish immediately**; it only shows that the `publishing` extension contains collections/blocks. In practice, you must define valid publications, coordinates, artifacts, and repositories. **Do not confuse `publishing.repositories` with the library resolution repositories of `dependencies`.**

A plugin may use a `NamedDomainObjectContainer<T>` so you can configure multiple profiles/targets like `environments { development { ... }; production { ... } }`. In that case, read the documentation on **create/register/named** for that container instead of assuming every nested object already exists.

## 16. Distinguishing Extensions from `ext` and Project Properties

There is a special `ext` extension named **ExtraPropertiesExtension**, allowing flexible key-value assignment:

```groovy
ext.releaseChannel = 'beta'
```

This is not the same kind of thing as an extension provided by a plugin:

```groovy
application {
    mainClass = 'example.Main'
}
```

Comparison:

| Statement | Source/Level | Effect |
| --- | --- | --- |
| `ext.releaseChannel = 'beta'` | Project ExtraPropertiesExtension | Creates a dynamic value on the Project, with no automatic plugin contract. |
| `-PreleaseChannel=stable` | Input Gradle project property | Readable via `providers.gradleProperty('releaseChannel')`. |
| `application.mainClass.set('example.Main')` | JavaApplication extension of Application plugin | Consumed by the plugin to drive `run` task / start script behavior. |
| `tasks.named('run') { ... }` | TaskContainer | Configures an already-registered Task. |

A plugin **can intentionally read** a Gradle property and wire it into an extension. However, there is no automatic rule that `-PmainClass=example.Main` changes `application.mainClass`. That only happens if the plugin/build script **explicitly writes that mapping**.

Intentional mapping example:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = providers.gradleProperty('entryPoint')
        .orElse('example.Main')
}
```

This is a **configuration snippet** for Gradle/Groovy versions supporting Provider assignment to `Property<String>`; the more explicit form is:

```groovy
application {
    mainClass.set(
        providers.gradleProperty('entryPoint').orElse('example.Main')
    )
}
```

If you run `./gradlew run -PentryPoint=example.Other`, Gradle attempts to run `example.Other`; that class must exist and have a valid `main`, or the task fails. Do not use input project properties to bypass validation and pick arbitrary classes missing from source.

## 17. Configuration Order, `convention`, and `finalize`: Common Pitfalls

### 17.1. `set` After `convention`

```groovy
extension.recipient.convention('Gradle')
extension.recipient.set('Team')
```

The final consumed value is normally `Team`. `convention` provides the default, while `set` defines an explicit value.

### 17.2. Two Places Calling `set` on the Same Property

If a module and a convention plugin both call `.set(...)` on the same mutable property, the later value may overwrite the earlier one depending on actual execution order. This is **not a stable governance policy**; document clearly who owns the decision and use conventions/validation instead of relying on accidental order.

### 17.3. Finalized Properties

Gradle has APIs such as `finalizeValue()`, `finalizeValueOnRead()`, and `disallowChanges()`. Once a property no longer allows modifications, calling `set` again throws an error.

A good plugin finalizes only at a sensible time; users must configure the extension **before the value is locked**. Do not call `get()` or finalize APIs too early in one plugin and expect another plugin to modify it afterward.

### 17.4. Calling `get()` When No Value Exists

```groovy
// Error illustration: Property has neither convention nor explicit value.
println extension.recipient.get()
```

This can throw an error stating the property has no value. In production plugins, set sensible conventions or use `orElse`/validation to provide clear messages. **Avoid unsafe default values** for required secrets/paths just to suppress errors: those values must be verified and provided securely.

### 17.5. `orElse` vs. `convention`

`providers.gradleProperty('foo').orElse('bar')` creates a **Provider** with a fallback when the source is absent.

`extension.foo.convention(provider)` attaches that Provider as the **Property's default**. Users can **override** the extension with `.set(...)` per contract.

`extension.foo.set(provider)` instead attaches the Provider as the **explicit value** for the property. The two have different consequences if a module later wants to alter the property.

## 18. Configuring External Plugins and API Changes Across Versions

Core plugins (`java`, `application`) have documentation matching the Gradle Wrapper version. External plugins have **their own release lifecycles**; a DSL block may change fields/methods across major releases.

Distinction pattern:

```groovy
plugins {
    id 'java'
    id 'com.example.quality' version '1.0.0'
}

// Illustration only: extension name quality and version/plugin here are hypothetical.
quality {
    // Types, properties, and nested blocks must follow the real plugin's docs.
}
```

**This is a hypothetical template, not runnable code**: plugin `com.example.quality:1.0.0` and extension `quality` are only used to explain the principle. An external plugin can only be configured according to the **actual extension name/API it publishes**, never guessed from the plugin ID.

### Where Are Plugins Downloaded From?

- Plugins requested via `plugins { id ... version ... }` are normally resolved through `pluginManagement.repositories` in `settings.gradle(.kts)`.
- A Project's `repositories { mavenCentral() }` serves **project dependencies**, not the default plugin DSL repositories.
- Do not fix a missing extension error by adding `implementation 'plugin:...'` to the Java application classpath.
- For internal plugins in `buildSrc`, plugins whose IDs are registered by buildSrc can be used from the main build script without publishing to the Gradle Plugin Portal.

If the plugin reports `Plugin ... was not found`, it has not even reached the extension configuration stage. If the plugin resolves/applies cleanly yet reports `Could not find method ...`, focus on **extension name, property, scope, ordering, and DSL** instead of always blaming the repository.

## 19. Configuring External Plugin Extensions in Multi-Module Builds

A root build template:

```groovy
// root/build.gradle — external plugin illustration, not a standalone runnable project.
plugins {
    id 'com.example.quality' version '1.0.0' apply false
}
```

A module:

```groovy
// module/build.gradle — hypothetical template
plugins {
    id 'com.example.quality'
}

// Only use actual blocks documented by the plugin.
```

`apply false` allows declaring the plugin/version at root **without applying the plugin to the root Project**; hence root **does not automatically have the extension created by that plugin**. Whichever module needs to apply the plugin gets the extension **on that module**, and the configuration block must live in that scope.

Common error sequence:

1. Root declares the plugin `apply false`.
2. Root writes the extension configuration block as if the plugin were already applied.
3. Gradle reports missing method/extension.
4. The author adds `ext.foo = [:]` to dodge the error.
5. The build silently skips the intended plugin policy.

The fix is to determine **which project actually applies the plugin** and configure it in that project, or use a convention plugin that applies and configures it for the corresponding modules.

## 20. Extensions and the Configuration Cache

The **Configuration Cache** can reuse configuration state across runs. To stay compatible, plugins/tasks should:

- Configure tasks from `Property`/Providers instead of eagerly extracting values.
- Avoid calling `project`, `extensions`, and `configurations` from `@TaskAction` when Gradle requires separating configuration from execution.
- Declare task inputs/outputs explicitly.
- Avoid using `afterEvaluate` as a synchronization mechanism for all plugins.
- Avoid filesystem I/O, network calls, and logging secrets inside configuration blocks unless necessary.
- Verify with `./gradlew <task> --configuration-cache` on a compatible Gradle version.

The plugin example in Section 10 **separates the extension from the task**: the task only reads its own two `@Input Property<String>` fields inside `@TaskAction`, without calling `project.extensions.getByName('salutation')`. This is a much cleaner design than directly accessing the Project model inside a task action.

### Do Not Imitate This Anti-Pattern Inside `@TaskAction`

```groovy
// Wrong illustration: inside a custom Task action.
void doWork() {
    def ext = project.extensions.getByName('salutation')
    println ext.recipient.get()
}
```

This mixes the **Project configuration model** into **execution logic**. It can cause configuration cache warnings/errors or tight coupling between the task and script. Instead, use an `@Input Property<String> recipient` wired from the extension during configuration and read only that property in the action.

**One note:** using `Property` does not automatically make every task cacheable. A console-printing task like `sayHello` has no declared output file; up-to-date checks and build caching have other requirements. If a task genuinely produces a report, declare a `RegularFileProperty` with `@OutputFile` and complete inputs.

## 21. How to Verify an Extension Exists and Configuration Takes Effect

Useful commands:

```bash
# Check which Gradle/JVM version is running.
./gradlew --version

# Inspect tasks created by plugins/application.
./gradlew tasks --all

# Inspect details of the run task.
./gradlew help --task run

# Kotlin DSL: inspect type-safe accessors.
./gradlew kotlinDslAccessorsReport

# Run task from the internal plugin.
./gradlew -q sayHello

# Run the Java application.
./gradlew -q run
```

There is no single simple core Gradle command that safely prints **all extension values** of every plugin. `./gradlew properties` may show some Project/dynamic properties, but should not be treated as complete proof of plugin configuration and **must never be logged if it contains secrets**.

To inspect an extension in a targeted way, you can add a diagnostic task **only in the lab**:

```groovy
import org.gradle.api.plugins.JavaApplication

tasks.register('checkAppExtension') {
    def mainClassValue = extensions.getByType(JavaApplication).mainClass

    doLast {
        println 'configuredMain=' + mainClassValue.get()
    }
}
```

This is an **optional snippet** added to `build.gradle` where the Application plugin is already applied. `mainClassValue` is a `Property<String>` captured while the task is being configured; the action only reads the value without looking up Project/extensions from the task action. In the Section 5 lab, `./gradlew -q checkAppExtension` prints:

```text
configuredMain=example.Main
```

In production plugins, it is better to have a **typed task with explicit `@Input`** so Gradle knows which data affects the action. Do not use diagnostic tasks to print tokens/passwords or URLs containing credentials.

## 22. Common Errors and Resolutions Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Could not find method application()` | Application plugin not applied or configured in wrong Project | Apply `plugins { id 'application' }` in the right module. |
| Kotlin `Unresolved reference: application` | Plugin applied via `apply(plugin=...)` after accessors were generated | Use `plugins {}` or `configure<JavaApplication> { ... }`. |
| `UnknownDomainObjectException` in `extensions.getByName` | Extension not registered or wrong name | Check plugin ID, extension name, apply order, API docs. |
| Configuration at root does not affect `:app` | Each Project has its own ExtensionContainer | Apply/configure plugin in `:app`, or use a properly scoped convention plugin. |
| `java { mainClass = ... }` fails | `mainClass` belongs to `application`, not `java` | Configure the right extension. |
| Set `application.mainClass` yet `Main` does not run | Wrong class/package, code did not compile, or Java toolchain missing | Check `src/main/java` path, package, `main`, JDK 17, and `run` task. |
| `No value has been specified` for a Property | Required property has neither `set` nor `convention` | Provide a value or sensible validation/default. |
| `Cannot change the value ...` | Property was finalized or changes were disallowed | Configure before lock point; avoid plugins finalizing too early. |
| `-Pfoo=bar` does not change extension | Plugin does not auto-map project property `foo` to extension | Use `providers.gradleProperty('foo')` to wire explicitly. |
| Task uses default value despite build script override | Plugin called `.get()` and froze the string prematurely | Wire `Property`/Provider to the task property instead of reading early. |
| `salutation {}` reported unknown | Internal plugin not applied, wrong ID, or buildSrc failed to build | Check `buildSrc`, `gradlePlugin` registration, plugin ID, compilation errors. |
| Task `sayHello` does not exist | Plugin not applied or registration error | Check `plugins {}`, `./gradlew tasks --all`, `buildSrc` output. |
| `mainClass` type error in Kotlin DSL | Used Groovy syntax or wrong property API | Use `mainClass.set("example.Main")` or valid assignment for your Gradle version. |
| External plugin config reports missing property | Plugin/version changed DSL | Check exact plugin version, extension type, migration guide. |
| Configuring extension does not run task | Confusing configuration with execution | Run the task via Wrapper or wire appropriate task graph. |
| Configuration cache warns on reading Project at execution | Task action accesses `project.extensions` | Pass values into task `@Input Property<T>` during configuration. |

### Systematic Diagnosis

If you hit an extension error, check in order:

1. **Was the plugin applied successfully?** Do not confuse `apply false` with actual application.
2. **Are you in the right project?** Root and subprojects do not share extensions automatically.
3. **Are extension name/type correct?** A plugin ID does not promise the block name.
4. **Is the ordering right?** Avoid accessing before `pluginManager.withPlugin`.
5. **Is the DSL syntax right?** Groovy dynamic lookup and Kotlin type-safe accessors differ.
6. **Is the property type right?** `Property<T>` uses `.set`; JavaBeans/lists have different APIs.
7. **Is there a default/convention?** `.get()` fails if a value is missing.
8. **Did another plugin override/finalize it?** Check configuration ownership and decision order.
9. **Does a task actually consume the extension?** Sometimes a plugin only reads the value in one specific task.
10. **Did you test it for real?** Run a small task and compare stdout/outputs with configured values.

**Do not try to solve it by copy/pasting `afterEvaluate` or deleting the Gradle cache** without evidence of timing or cache corruption. Many extension errors are purely DSL/scope mistakes, unrelated to downloads.

## 23. Design Rules When Multiple Plugins Work Together

In a real project, the Java plugin, Application plugin, testing/reporting plugins, and convention plugins may coexist. Good design:

- **Each plugin has a clear responsibility.** The extension is that responsibility's configuration API.
- **Set defaults with `convention`.** Allow modules to override if policy permits.
- **Use the Provider API for env/Gradle-property-dependent data.** Avoid untracked volatility.
- **Apply plugins at their actual scope.** Never assume root extensions cascade to subprojects.
- **Let tasks consume values through typed properties.** This supports lazy configuration and task input tracking.
- **Configure tasks via `tasks.named` / `configureEach`** instead of eager lookups.
- **Avoid extension name collisions.** Never register duplicate names on the same Project.
- **Never hide secrets in logged extensions.** Credentials must come from secure sources and flow straight to appropriate consumers.
- **Prefer public APIs, not internal Gradle classes.** External plugins may change internals across versions.
- **Write build logic tests.** For custom plugins, use Gradle TestKit to verify defaults, overrides, and task outputs across supported Gradle versions.

If multiple modules need the same Java 17 toolchain or compiler rules, a **convention plugin** can apply the Java plugin (or react via `withPlugin`), configure the Java extension, and register necessary tasks. Each module keeps its build script concise, declaring only module-specific options.

## 24. Self-Check Exercises and Answers

**Question 1.** Does `plugins { id 'application' }` mean `application { ... }` is a task?

**Answer:** No. `application` is a Project extension; `run` is a task provided by the plugin to run the program.

**Question 2.** In a Java build, what object is `java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` configuring?

**Answer:** The project's `JavaPluginExtension`, without directly invoking `javac` or running a task.

**Question 3.** Does `application { mainClass = 'example.Main' }` automatically execute `Main.main`?

**Answer:** No. It only configures. The `run` task or launch scripts can execute `Main` afterward.

**Question 4.** Why might `application {}` be missing in Kotlin DSL when the plugin is applied via `apply(plugin = "application")` in the script body?

**Answer:** Type-safe accessors are generated before the script body, right after `plugins {}`; dynamic plugin application happens too late for accessor generation. Use `plugins { application }` or `configure<JavaApplication> { ... }`.

**Question 5.** How does `extensions.getByName('application')` differ from `extensions.findByName('application')`?

**Answer:** `getByName` throws an error if the extension is missing; `findByName` returns `null`.

**Question 6.** What do you use to look up the JavaApplication extension by type instead of name?

**Answer:** `extensions.getByType(JavaApplication)`, after the plugin has been applied.

**Question 7.** Why cannot `project.ext.application = [:]` replace the Application plugin?

**Answer:** `ext` only creates an extra property; it does not register a properly typed JavaApplication extension, the `run` task, or Application plugin logic.

**Question 8.** A plugin sets `extension.prefix.convention('Hello')`, and the user calls `prefix.set('Hi')`. What does the task receive if wired with `task.prefix.set(extension.prefix)`?

**Answer:** `Hi`, because explicit `set` overrides `convention` and the task reads the Provider from the extension.

**Question 9.** Why is `task.prefix.set(extension.prefix.get())` usually worse than `task.prefix.set(extension.prefix)`?

**Answer:** The former fetches/freezes the value too early; the latter wires a Provider, letting the extension be configured without immediate evaluation.

**Question 10.** Which API created the `sayHello` task in the Section 10 internal plugin example?

**Answer:** `tasks.register('sayHello', SalutationTask)`. It registers the task lazily and passes extension properties into task inputs.

**Question 11.** Without a `salutation {}` block, what will the plugin example print when running `sayHello`?

**Answer:** `Hello, Gradle!` because `convention` supplies default values.

**Question 12.** With `salutation { prefix.set('Xin chào'); recipient.set('Gradle') }`, what is the stdout?

**Answer:** `Xin chào, Gradle!`.

**Question 13.** Does `pluginManager.withPlugin('java')` automatically apply the Java plugin?

**Answer:** No. It registers an action to run once the Java plugin appears; if the plugin is never applied, the callback never runs.

**Question 14.** If root has `id 'application' apply false`, does root have a JavaApplication extension yet?

**Answer:** Not from that line alone. `apply false` does not apply the plugin to the root Project.

**Question 15.** Should you set `applicationDefaultJvmArgs` or `tasks.named('run') { systemProperty ... }` if you want default JVM arguments in start scripts as well?

**Answer:** Use `applicationDefaultJvmArgs` on the Application extension; configuring the `run` task alone does not modify generated start scripts.

**Question 16.** Is it safe to call `.get()` during plugin apply on a `Property<String>` that has no value yet?

**Answer:** No. It can fail with a missing-value error or read too early; set a convention and wire the Provider so the task reads it when needed.

**Question 17.** Why shouldn't you register an extension named `application` when the Application plugin already provides it?

**Answer:** Duplicate names in ExtensionContainer can cause errors/model conflicts, and you do not create a new one just to edit configuration. Use `configure` or the DSL block.

**Question 18.** Why doesn't an extension name have to match the plugin ID?

**Answer:** A plugin may register one or more extensions with their own names/types; names and APIs must be read from plugin documentation.

**Question 19.** If a task action needs a value from a plugin extension, should you call `project.extensions.getByName` inside `@TaskAction`?

**Answer:** No. Wire the value into an `@Input Property<T>` on the task during configuration and read that property inside the action to separate execution from the Project model cleanly.

**Question 20.** Which command helps inspect the Kotlin type-safe accessors generated by Gradle?

**Answer:** `./gradlew kotlinDslAccessorsReport` in supported Gradle environments.

## 25. Essential Primary Documentation

- [Gradle User Manual — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): applying plugins, plugin IDs, `plugins {}`, and configuring plugins.
- [Gradle User Manual — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `application` extension, `mainClass`, `applicationDefaultJvmArgs`, and the `run` task.
- [Gradle API — JavaApplication](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/JavaApplication.html): extension type and property types of the Application plugin.
- [Gradle API — ExtensionContainer](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/ExtensionContainer.html): `create`, `getByName`, `getByType`, `configure`.
- [Gradle User Manual — Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): type-safe accessors, accessor generation timing, `configure<T>()`.
- [Gradle User Manual — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): lazy properties, Provider, `set`, `convention`.
- [Gradle User Manual — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): plugin extensions, conventions, and wiring properties to tasks.
- [Gradle User Manual — Part 2: Add an Extension](https://docs.gradle.org/current/userguide/part2_add_extension.html): creating extensions inside plugins.
- [Gradle User Manual — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): using plugins to share policies across projects.
- [Gradle User Manual — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): separating Project extensions from task execution.
- [Gradle User Manual — Using Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): configuring the Java toolchain via the Java extension.
- [Gradle API — PluginManager](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/PluginManager.html): `withPlugin` and plugin application timing.

**Remember:** When applied, a plugin can create **extension objects** that users configure via DSL blocks such as `application {}`, `java {}`, or `salutation {}`. Configuring an extension does not run tasks automatically; plugins typically pass extension values via **Providers/Properties** to applicable tasks. In Groovy DSL you can use dynamic block names; in Kotlin DSL, type-safe accessors depend on **when the plugin is applied**. Once you understand extension names, types, scopes, defaults/conventions, and how tasks consume values, you can control plugins accurately without blindly overriding tasks, calling `.get()` prematurely, or relying on `afterEvaluate`.
