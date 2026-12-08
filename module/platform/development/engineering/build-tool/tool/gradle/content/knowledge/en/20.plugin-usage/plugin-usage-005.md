# Distinguishing `plugins { }`, `apply plugin`, and `buildscript classpath` in Gradle

In Gradle, a **plugin** is a package of logic that extends a build: it can register tasks, create extensions for configuration, add configurations, set conventions, and connect tasks such as compiling Java, running tests, building JARs, or publishing artifacts. All three of the following syntaxes commonly appear in Java projects:

```kotlin
plugins {
    id("java")
}
```

```kotlin
apply(plugin = "java")
```

```kotlin
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("org.barfuin.gradle.taskinfo:org.barfuin.gradle.taskinfo.gradle.plugin:3.1.0")
    }
}
apply(plugin = "org.barfuin.gradle.taskinfo")
```

They **are not equivalent in how Gradle finds plugins, when the plugin classpath is provided, how Kotlin DSL generates type-safe accessors, and how versions are managed**. In particular, `buildscript { dependencies { classpath(...) } }` only **puts build logic code on the build script's classpath**; it **does not automatically apply a plugin**.

This lesson belongs to the **Plugin Usage** section of *Build Tool Gradle*. It covers plugin resolution and application mechanics, a detailed Kotlin/Groovy DSL comparison, runnable Java 17+ examples, Plugin Portal and plugin markers, `pluginManagement`, `apply false`, version catalogs, script plugins, custom/convention plugins, legacy cases to retain, common errors, and self-check exercises.

## 1. Separating Three Distinct Actions

For an external plugin to affect a project, three things normally need to happen:

1. **Identify the plugin to use**: via a plugin ID such as `org.barfuin.gradle.taskinfo`, or via a class implementing `Plugin<Project>`.
2. **Make the implementation code available**: Gradle core plugins are bundled in the Gradle distribution; third-party plugins must be resolved from the Plugin Portal/repository, an included plugin build, or an existing classpath.
3. **Apply the plugin to the right target object**: Gradle invokes the plugin's `apply(...)` logic to add tasks/extensions/conventions to `Project`, `Settings`, or `Gradle`, depending on the plugin type.

`plugins { }` typically combines **request + resolution + application** declaratively. `apply(plugin = "...")` performs the **application** step, assuming the plugin implementation is **already available** in the appropriate environment. `buildscript.classpath` supplies code to the **build script**, which may be helper libraries or plugin implementations, but **does not execute `Plugin.apply` merely because a dependency was added**.

Diagram:

```text
plugins { id("some.plugin") version "1.0" }
    │
    ├─ Request plugin ID / version
    ├─ Plugin resolution (repo, marker, implementation)
    └─ Apply plugin to target
            └─ tasks / extensions / configurations / conventions

buildscript {
    dependencies { classpath("group:artifact:1.0") }
}
    │
    └─ Load artifact onto buildscript classpath
            └─ Does not necessarily apply any plugin yet

apply(plugin = "some.plugin")
    │
    └─ Look up already-available plugin by ID and apply to target
```

**The word "classpath" here refers to the buildscript/plugin classpath**, not the application's Java `compileClasspath`, `runtimeClasspath`, or `annotationProcessor`.

## 2. Quick Comparison Table

| Criterion | `plugins { }` | `apply(plugin = "...")` | `buildscript { dependencies { classpath(...) } }` |
| --- | --- | --- | --- |
| Primary role | Declares, resolves, and by default **applies** plugin | **Applies** a plugin already on classpath/Gradle core | Adds artifacts for **the build script's own code** |
| Commonly used for | Core plugins, community plugins, convention plugins | Legacy builds, suitable conditional/dynamic logic, cases where plugin DSL cannot be used | Legacy third-party plugins, buildscript libraries, plugin implementations needing manual loading |
| How plugin is specified | `id("java")`, `id("g.plugin") version "x"` | `apply(plugin = "java")` | `classpath("group:artifact:version")` |
| Automatically applies plugin? | **Yes**, except with `apply false` | **Yes** | **No** |
| Automatically downloads third-party plugins? | Yes, via plugin repositories/marker rules | Not from an ID alone; implementation must already be present | Can download declared artifacts via `buildscript.repositories` |
| External plugin version | In request, `pluginManagement`, alias, or convention | No equivalent `version` parameter in `apply(plugin=...)` | Usually specified in Maven coordinates of `classpath` |
| Type-safe Kotlin DSL accessors | Best when plugin is applied in the project script's `plugins` block | Accessors for plugin extensions may **not be generated** in time for script compilation | Only puts classes on classpath; generates no model accessors since plugin is not applied |
| Repository | `pluginManagement.repositories`/Plugin Portal | Depends on how plugin was loaded | `buildscript.repositories` |
| Gradle recommendation for new builds | **Preferred** | Maintain when practically justified | Avoid using solely to apply a plugin that supports the Plugin DSL |

**Quick mnemonic:** `plugins` **declares which plugins to use**, `apply` **activates a plugin**, and `buildscript classpath` **supplies code to the build script**. The three can work together in a build, but must not be treated as three ways to invoke the same statement.

## 3. What Does a Gradle Plugin Actually Do?

Most binary plugins implement a Gradle interface:

```kotlin
import org.gradle.api.Plugin
import org.gradle.api.Project

class ExamplePlugin : Plugin<Project> {
    override fun apply(target: Project) {
        target.tasks.register("exampleTask") {
            doLast {
                println("Example task executed")
            }
        }
    }
}
```

This is an **illustrative plugin class**, not a standalone build script: to publish/apply it by ID, you need Gradle plugin development/descriptor configuration or to place the class inside properly loaded build logic.

When the plugin is applied to `Project`, the `apply(target)` method can register `exampleTask`, configure extensions, dependencies, and related tasks. **Applying a plugin does not mean all of its tasks execute immediately.** Most tasks are **registered/configured** during Configuration; task actions only actually run when the graph selects the task during Execution.

For example, the `java` plugin can add to a project:

- Source sets `main` and `test`.
- Configurations such as `implementation`, `runtimeOnly`, and `testImplementation`.
- Tasks such as `compileJava`, `processResources`, `classes`, `jar`, `test`, and `build`.
- The `java` extension to configure toolchain, compatibility, and Java settings.

This is why adding `implementation(...)` before applying the Java plugin fails: the `implementation` configuration is created by the plugin, not a Kotlin keyword always present in every Gradle project.

## 4. `plugins { }`: The Preferred Declarative Approach

In Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
plugins {
    id("java")
}
```

or the Kotlin DSL shorthand for core plugins:

```kotlin
plugins {
    java
}
```

Using the `plugins` block lets Gradle recognize plugin requests early to resolve plugin dependencies, build a stable extension/configuration model, and generate **type-safe accessors** for Kotlin DSL. Gradle can optimize downloading, share classloaders, and give better IDE autocomplete compared to dynamic apply.

With a community plugin:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0"
}
```

The plugin above is a real example on the Gradle Plugin Portal; version `3.1.0` was published on October 10, 2026. In real usage, **verify plugin compatibility with your active Gradle Wrapper** before upgrading or using it in production.

### Do Not Confuse Plugin Version with Java Library Version

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0"
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

This snippet is **not yet a standalone project** without applying the Java plugin or another plugin that creates `implementation`; `java`/`application` is needed for a Java demo. Meaning:

- `version "3.1.0"` belongs to the **Gradle plugin**.
- `implementation(...:3.17.0)` belongs to the **Java code's dependency**.
- The plugin is resolved using plugin repositories, while Commons Lang is resolved via **project repositories**.
- `mavenCentral()` under project `repositories` does not by default replace plugin repo configuration in `pluginManagement`.

A plugin ID is an **identifier string**, not necessarily matching the Maven coordinates of the implementation artifact.

## 5. Runnable Java 17 Example with `plugins { }`

The first example **uses only core Gradle plugins**, so it needs neither Maven Central nor external plugins; it can run offline once the Gradle Wrapper/JDK are available.

### 5.1. File Tree

```text
plugin-dsl-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/Main.java
```

If the project already has a Wrapper, keep a Wrapper version compatible with Java 17. If not, generate the Wrapper from a compatible Gradle installation following official instructions. Do not fabricate Wrapper files manually.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "plugin-dsl-demo"
```

### 5.3. Complete `build.gradle.kts`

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
    mainClass.set("demo.Main")
}

// Read plugin state during Configuration, passing only Booleans into the task action.
val hasJava = plugins.hasPlugin("java")
val hasApplication = plugins.hasPlugin("application")

tasks.register("showPluginState") {
    doLast {
        println("java=" + hasJava + "; application=" + hasApplication)
    }
}
```

`application` is a core plugin. It automatically applies the Java plugin, so both the `java` extension and the `application` extension exist in the script. The fact that `java { }` and `application { }` accessors work is a clear benefit of declarative plugin application in Kotlin DSL.

### 5.4. `src/main/java/demo/Main.java`

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Gradle plugins DSL");
    }
}
```

### 5.5. Running

Linux/macOS:

```bash
./gradlew showPluginState --quiet
./gradlew run --quiet
```

Windows PowerShell:

```powershell
.\gradlew.bat showPluginState --quiet
.\gradlew.bat run --quiet
```

**Stdout of task `showPluginState`:**

```text
java=true; application=true
```

**Stdout from Java `Main`:**

```text
Hello from Gradle plugins DSL
```

These are **two separate commands**; each stdout block corresponds to its command. Gradle may print its own logs/warnings depending on the environment, but the program's `System.out.println` produces the output above. Notably, Gradle **applied** both plugins during build configuration; only the selected task `showPluginState` or `run` executed its corresponding task action.

## 6. `apply(plugin = "...")`: Imperative/Legacy Application

In Kotlin DSL:

```kotlin
apply(plugin = "java")
```

Groovy DSL equivalent in `build.gradle`:

```groovy
apply plugin: 'java'
```

This syntax instructs Gradle to **apply the plugin at the exact point where the statement executes**. For core `java`, the implementation code is always in the Gradle distribution so no `buildscript.classpath` declaration is needed.

A Kotlin DSL example:

```kotlin
apply(plugin = "java")

tasks.register("printPluginInfo") {
    val active = plugins.hasPlugin("java")
    doLast {
        println("Java plugin active: " + active)
    }
}
```

Running `./gradlew printPluginInfo --quiet`, task stdout:

```text
Java plugin active: true
```

In a build script like this, `apply` is imperative and is not analyzed early the same way as the `plugins` DSL to generate Kotlin type-safe accessors. You **should not assume** you can use `java { }` or an extension's accessor in the same script as you would with `plugins { java }`.

### `apply` Does Not Carry an External Plugin Version

Semantically invalid:

```kotlin
// There is no apply(plugin = ..., version = ...) equivalent:
apply(plugin = "com.example.some-plugin")
```

If it is a non-core plugin and its implementation is not already on the buildscript/plugin classpath, Gradle cannot locate it by ID alone as it does with `plugins { id(...) version "..." }`. You must first make the plugin available via an accepted build logic mechanism or `buildscript { classpath(...) }`, and only then apply it.

If the plugin implementation class is already on the classpath and you want to apply it by class, Gradle also supports syntax like `apply<MyPlugin>()` when the `MyPlugin` type is visible in the build script, though this is not the preferred approach for new builds.

## 7. Second Complete Example: Using `apply` While Still Running a Java Application

For a fair comparison with the `plugins { application }` example in Section 5, **replace the entire** `build.gradle.kts` of the same project with:

```kotlin
import org.gradle.api.plugins.JavaApplication
import org.gradle.api.plugins.JavaPluginExtension

apply(plugin = "application")

// Because the plugin is not applied in this script's plugins {},
// access extensions by class instead of the application { } accessor.
extensions.configure<JavaApplication> {
    mainClass.set("demo.Main")
}

extensions.configure<JavaPluginExtension> {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

val hasJava = plugins.hasPlugin("java")
val hasApplication = plugins.hasPlugin("application")

tasks.register("showPluginState") {
    doLast {
        println("java=" + hasJava + "; application=" + hasApplication)
    }
}
```

**Keep** `settings.gradle.kts` and `src/main/java/demo/Main.java` identical to Section 5. This is an independent `build.gradle.kts`; **do not combine both examples from Sections 5 and 7 in the same file**.

Run:

```bash
./gradlew showPluginState --quiet
./gradlew run --quiet
```

Corresponding task outputs:

```text
java=true; application=true
```

And Java stdout:

```text
Hello from Gradle plugins DSL
```

The final text still contains `plugins DSL` because that string is **printed by the Java source itself**, not named by Gradle based on how the plugin was applied. To change the text, edit `Main.java`, not dependency configurations.

### Comparing Requirements

| `plugins` Version | `apply` Version |
| --- | --- |
| `plugins { application }` | `apply(plugin = "application")` |
| `application { mainClass.set(...) }` | `extensions.configure<JavaApplication> { mainClass.set(...) }` |
| `java { toolchain { ... } }` | `extensions.configure<JavaPluginExtension> { toolchain { ... } }` |
| Gradle receives plugin request early and generates accessors | Plugin is applied imperatively; use type/name APIs to configure |
| Readable, recommended by Gradle | Useful for legacy/dynamic needs, less ergonomic in Kotlin DSL |

The `apply` version **adds no new Java features**. It merely illustrates enabling a core plugin imperatively and configuring extensions when Kotlin DSL lacks generated accessors.

## 8. `buildscript { dependencies { classpath(...) } }`: Loads Code, Does Not Auto-Apply

This is the most common conceptual mistake:

```kotlin
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("org.barfuin.gradle.taskinfo:org.barfuin.gradle.taskinfo.gradle.plugin:3.1.0")
    }
}
```

This snippet tells Gradle **which artifact to fetch so the build script can use it**. It does not yet instruct Gradle to invoke the plugin's logic. To apply the plugin:

```kotlin
apply(plugin = "org.barfuin.gradle.taskinfo")
```

When **both parts** are present in one `build.gradle.kts`:

```kotlin
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("org.barfuin.gradle.taskinfo:org.barfuin.gradle.taskinfo.gradle.plugin:3.1.0")
    }
}

apply(plugin = "org.barfuin.gradle.taskinfo")
```

This is a legacy example that can resolve the plugin published on the Plugin Portal (the plugin marker path documented by the plugin). It **requires network/Gradle cache** and a plugin version compatible with the Gradle Wrapper. `./gradlew tasks --all` can be used to verify its effect and the tasks added by the plugin. Do not rely on a specific task name without checking that plugin version's documentation.

Same plugin using the preferred syntax:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0"
}
```

No manual `buildscript.classpath` or `apply(plugin=...)` is needed with this approach.

**Do not mix both loading/applying approaches in the same build file "just to be safe".** That can cause duplicate plugin requests, version conflicts, classloader ambiguity, or errors stating the plugin is already on the classpath with an unknown version. Choose one consistent approach based on what the plugin supports.

## 9. `buildscript` `classpath` Differs from Java Project `implementation`

Consider two similar-looking declaration blocks:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("org.yaml:snakeyaml:2.2")
    }
}

plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

This example is a **framework illustrating classpath roles**, and does not require you to use SnakeYAML in build logic. It highlights:

- `buildscript.classpath("org.yaml:snakeyaml:...")`: makes SnakeYAML available to **Kotlin/Groovy build script code** during configuration logic, if the script imports/calls its classes.
- `implementation("org.apache.commons:commons-lang3:...")`: provides Commons Lang to **Java sources under `src/main/java`** at compile and runtime.
- Adding SnakeYAML to buildscript classpath **does not let the Java app import `org.yaml.snakeyaml.Yaml`**.
- Adding Commons Lang to `implementation` **does not automatically make its classes available to code running in `build.gradle.kts`**.

A diagram:

```text
Gradle Daemon / Gradle build logic
    └─ buildscript classpath / plugin classloader
          ├─ custom plugin JAR
          └─ build logic helper libraries

JavaCompile / application runtime
    └─ compileClasspath / runtimeClasspath
          ├─ application classes
          └─ implementation / runtimeOnly dependencies
```

These are **two distinct classloading worlds**. Do not try to fix `package org.example does not exist` in `src/main/java` by placing the artifact into `buildscript.dependencies.classpath`.

Conversely, if `build.gradle.kts` imports `org.yaml.snakeyaml.Yaml` for build-time metadata processing, adding SnakeYAML to `implementation` will not fix the build script's compilation error.

### Security Note

Plugin code and buildscript libraries execute during the **build process**; they can access the filesystem, environment, and CI data under the Gradle process's permissions. Only use plugins/artifacts from trusted sources, check versions and checksum/dependency verification per policy, and avoid logging secrets.

## 10. Three Different Kinds of Repositories

Gradle does not use a single `repositories { }` block for every kind of dependency.

| Block | Where Placed | Used to Resolve |
| --- | --- | --- |
| `pluginManagement { repositories { ... } }` | `settings.gradle.kts` | Plugin requests from `plugins { }` |
| `buildscript { repositories { ... } }` | `build.gradle.kts`/build logic | Dependencies in `buildscript.dependencies.classpath` |
| `repositories { ... }` or `dependencyResolutionManagement.repositories` | Project build script or settings | **Project dependencies** such as `implementation`, `testImplementation` |

Example of a settings file clearly configuring plugin repositories and app repositories:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "repository-boundaries"
```

Note that this is an illustrative configuration for when you actually need Maven Central during plugin resolution. For most community plugins on the Portal, `gradlePluginPortal()` is the appropriate default. A private Maven repository may contain the plugin implementation yet **lack the plugin marker artifact**, causing `plugins { id(...) version ... }` to report the plugin as not found.

**Do not try to fix a missing plugin error by merely adding `mavenCentral()` in project `repositories`.** Inspect `pluginManagement.repositories` or `buildscript.repositories` depending on the declaration style you use.

### `pluginManagement` Must Be at the Top of the Settings Script

Correct example:

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
rootProject.name = "demo"
include("app")
```

Do not put `include("app")` or root project logic before `pluginManagement` and expect Gradle to treat it like a normal configuration block. It is a special block processed early.

## 11. Plugin ID, Version, Implementation Artifact, and Marker Artifact

With the plugins DSL:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0"
}
```

Gradle needs to get from **ID + version** to the executable artifact. A common mechanism is the **plugin marker artifact** with coordinates:

```text
<plugin-id>:<plugin-id>.gradle.plugin:<plugin-version>
```

Example:

```text
org.barfuin.gradle.taskinfo:
org.barfuin.gradle.taskinfo.gradle.plugin:
3.1.0
```

Those are the three parts of **one Maven GAV**, split across lines only for explanation:

```text
org.barfuin.gradle.taskinfo:org.barfuin.gradle.taskinfo.gradle.plugin:3.1.0
```

The marker normally points to the **plugin implementation artifact**, which does not necessarily share the same group/name as the ID. That is why:

```kotlin
id("com.example.some-plugin") version "1.0"
```

does not automatically translate into:

```kotlin
classpath("com.example:some-plugin:1.0")
```

in every case. You must know the exact Maven coordinates of the implementation/marker, or configure `pluginManagement.resolutionStrategy` to map the ID to the real module.

### Minimal Plugin Metadata of a Binary Plugin

A plugin JAR normally provides a descriptor at:

```text
META-INF/gradle-plugins/<plugin-id>.properties
```

For example:

```properties
implementation-class=com.example.build.MyPlugin
```

This is an **illustrative format**, not a sufficient file to distribute a plugin. The descriptor lets Gradle map the plugin ID to its implementation class once the artifact is loaded. With `java-gradle-plugin`, Gradle can generate plugin descriptors and marker publications according to standard plugin development configuration.

The error `Plugin with id '...' not found` is usually caused by **the ID missing from plugin descriptors on the active classpath**, not by missing Java source files in the project.

## 12. `pluginManagement` Centralizes Versions and Resolution Rules

A team can manage plugin repositories and default versions in `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
    plugins {
        id("org.barfuin.gradle.taskinfo") version "3.1.0"
    }
}

rootProject.name = "managed-plugin-demo"
```

And use in `build.gradle.kts`:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo")
}
```

The build script does not have to repeat the version because settings provided the **default version** for that plugin request. This is a **declarative plugin DSL** approach, not a way of loading plugins into `buildscript.classpath`.

### When the Plugin Portal Does Not Provide the Mapping

Example rule so an organization-managed plugin ID uses a custom implementation artifact:

```kotlin
// settings.gradle.kts — illustrative snippet, hypothetical coordinates.
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "org.example.company-quality") {
                useModule("org.example.build:quality-gradle-plugin:1.0")
            }
        }
    }
}
```

The URL and artifact above are **architectural placeholders**, not verified existing repositories or modules. Replace them with real configuration and verify access rights. `useModule(...)` replaces the default plugin marker lookup with the organization-defined implementation coordinates.

Only use resolution rules to address specific plugin requests; do not override all plugins randomly. Complex rules should be reviewed because they affect **which code executes during the build**.

## 13. Syntax and Placement Constraints of `plugins { }`

`plugins { }` is not an arbitrary Kotlin `if` block. Gradle processes it early and requires declarations that can be **statically** analyzed, especially for plugin IDs/versions in project build scripts.

Invalid example violating constrained syntax:

```kotlin
// INVALID: the plugins block cannot be placed inside an if.
if (project.hasProperty("usePlugin")) {
    plugins {
        id("org.barfuin.gradle.taskinfo") version "3.1.0"
    }
}
```

Also avoid passing an expression computed arbitrarily from `project.version` into `version` inside a build script's `plugins { }`, because Gradle needs to know plugin requests before regular project configuration.

Rules:

- A project script's `plugins { }` must be a **top-level block** in `build.gradle(.kts)`.
- It must appear **before most other build configuration blocks and statements**; `buildscript { }` and imports have placement/syntax exceptions where needed.
- Plugin IDs and versions in a project's `plugins` DSL follow literal/alias forms supported by Gradle, not arbitrary Kotlin expressions.
- `plugins { }` is normally used in project/settings scripts; script plugins applied via `apply(from = ...)` are not handled like project plugins declarations (precompiled script plugins are a specialized build-logic case with their own rules).
- `plugins { }` by default **applies immediately**, unless `apply false` is used.

If you truly need dynamic conditional plugin selection, consider configuring in **settings.pluginManagement**, a convention plugin, or `apply(plugin = ...)` when the plugin implementation is already present. Do not put arbitrary `if` blocks inside `plugins`.

## 14. `apply false`: Resolve/Declare Early Without Applying to the Current Project

In a multi-project build, root often wants to keep plugin versions centralized while only specific subprojects need the plugin.

```text
root/
├── settings.gradle.kts
├── build.gradle.kts
├── app/build.gradle.kts
└── library/build.gradle.kts
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "multi-plugin-demo"
include("app", "library")
```

**Root `build.gradle.kts`:**

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0" apply false
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    application
    id("org.barfuin.gradle.taskinfo")
}
```

**`library/build.gradle.kts`:**

```kotlin
plugins {
    `java-library`
}
```

In this example:

- Root **does not apply** the taskinfo plugin just because `apply false` is present.
- `:app` actively requests the plugin and does not need to repeat the version if the plugin is already managed on the classpath in the same build under this pattern.
- `:library` does not apply the taskinfo plugin; it only uses core `java-library`.
- `apply false` does not mean "download nothing": Gradle still processes the plugin request and may need to resolve the plugin artifact.

**Architectural note:** Root `apply false` for community plugins is a documented Gradle pattern. For large builds, **convention plugins** in an included build/`buildSrc` and version catalogs are generally easier to govern than root pushing plugins onto subprojects.

Do not use `subprojects { apply(plugin = "...") }` by default as a module organization pattern without considering cross-project configuration, reusability, and modes such as isolated projects.

## 15. Version Catalog Aliases for Plugins

If many subprojects share a plugin version, it can be stored in `gradle/libs.versions.toml`:

```toml
[versions]
taskinfo = "3.1.0"

[plugins]
taskinfo = { id = "org.barfuin.gradle.taskinfo", version.ref = "taskinfo" }
```

Then in `build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.taskinfo)
}
```

This keeps versions centrally managed and reduces copy-paste errors. `libs.plugins.taskinfo` is a **type-safe alias** generated from the version catalog. An alias in the `plugins` block is still processed by Gradle via the plugin request mechanism, and **does not turn into `implementation(...)` or `buildscript.classpath(...)`**.

Some cases of precompiled script plugins/convention plugin builds have specific rules for plugin aliases/versions; check how to place plugin dependencies onto the **build logic implementation** classpath rather than assuming every catalog accessor works inside every `plugins { }` block in every script type.

**Plugin version catalogs and dependency catalogs** can coexist in the same TOML file but appear in two different sections:

```toml
[plugins]
taskinfo = { id = "org.barfuin.gradle.taskinfo", version = "3.1.0" }

[libraries]
commons-lang = { module = "org.apache.commons:commons-lang3", version = "3.17.0" }
```

`alias(libs.plugins.taskinfo)` is a **plugin request**, whereas `implementation(libs.commons.lang)` (after applying the Java plugin) is a **project source dependency**.

## 16. `apply(from = "...")` Is Not `apply(plugin = "...")`

Two legacy forms in Kotlin DSL:

```kotlin
apply(plugin = "java")
```

```kotlin
apply(from = "shared.gradle.kts")
```

Completely different:

- `apply(plugin = "...")`: applies a **plugin by ID** already present on the classpath.
- `apply(from = "...")`: executes and applies a **script plugin** from a `.gradle.kts` or `.gradle` file.

Example **`shared.gradle.kts`** file:

```kotlin
tasks.register("helloFromScript") {
    doLast {
        println("Hello from applied script")
    }
}
```

File **`build.gradle.kts`**:

```kotlin
apply(from = "shared.gradle.kts")
```

Run:

```bash
./gradlew helloFromScript --quiet
```

Task action prints:

```text
Hello from applied script
```

This is a complete script plugin example if settings/Wrapper files are valid. However, for build logic reused across many places, Gradle currently **discourages ad-hoc script plugins** as a long-term architectural solution: they are often hard to test, lack type-safe Kotlin DSL accessors, and easily introduce cross-project coupling.

**Do not treat `apply(from = "shared.gradle.kts")` as equivalent to `plugins { id("shared") }`.** A local script file does not automatically become a binary plugin with a registered ID and marker artifact.

## 17. When to Use Convention Plugins Instead of Script Plugins

If multiple modules require the same Java 17 toolchain, test conventions, and compiler flags, copying `plugins { java }`, `java { ... }` into every `build.gradle.kts` becomes hard to maintain. **Convention plugins** turn shared logic into a real plugin.

Common build logic sources:

- **`buildSrc`**: Gradle builds it automatically and places the logic onto the build scripts of the corresponding build; simple at medium scale.
- **Included build** (e.g., `build-logic`) via `pluginManagement.includeBuild("build-logic")`: cleanly separates build logic, easy to reuse/test independently.
- **Published binary plugin** via `java-gradle-plugin`: suitable when shared across multiple repositories/teams.

Example structure:

```text
repo/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/acme.java-conventions.gradle.kts
└── app/
    └── build.gradle.kts
```

**`repo/settings.gradle.kts`**:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "convention-demo"
include("app")
```

**`build-logic/build.gradle.kts`**:

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

**`build-logic/src/main/kotlin/acme.java-conventions.gradle.kts`**:

```kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**`app/build.gradle.kts`**:

```kotlin
plugins {
    id("acme.java-conventions")
}
```

This example illustrates the **core structure of a precompiled script convention plugin**. To run in a specific environment, `build-logic` may need valid plugin repositories/Gradle Kotlin DSL provisioning and matching build/test conventions; missing files such as the Wrapper must still be generated per project setup. Using only the core Java plugin, the example does not require the external taskinfo plugin.

Inside a precompiled script plugin, `plugins { }` is used to **apply plugins needed by the convention plugin**, unlike ad-hoc `apply(from = ...)`. The plugin ID is derived from the filename `acme.java-conventions.gradle.kts` when there is no package declaration.

### Why Are Convention Plugins a Better Long-Term Choice?

- Single standardized configuration point for Java toolchain/test/dependency conventions.
- Compiled, testable, and better understood by IDEs compared to standalone script plugins.
- Reduces cross-project configuration and unnecessary plugin application on unrelated modules.
- Fits better when builds use the Configuration Cache and isolated projects, provided the implementation follows the corresponding rules.

Not every `.gradle.kts` file is a precompiled script plugin; the difference lies in the **build logic project/Gradle Kotlin DSL plugin** generating a plugin ID, compiling it, and publishing/placing it on the plugin classpath.

## 18. Settings Plugins Differ from Project Plugins

Gradle has multiple objects that can be plugin targets:

| Plugin Target | Typical Application Location | Purpose |
| --- | --- | --- |
| `Plugin<Project>` | Root/subproject `build.gradle.kts` | Creates tasks, extensions, configurations for a project |
| `Plugin<Settings>` | `settings.gradle.kts` | Adds/adjusts build structure, project inclusion, plugin management |
| `Plugin<Gradle>` / init plugin | Appropriate initialization scripts | Operates at Gradle initialization/builds scope via init mechanisms |

A plugin that only implements `Plugin<Project>` **does not become validly applicable to `Settings`** just because you put its ID into `settings.gradle.kts`. Check the plugin's documentation for its target and where it should be applied.

Similarly, `pluginManagement { }` **configures how plugins are resolved**, rather than auto-applying every plugin listed inside it. For example:

```kotlin
// settings.gradle.kts
pluginManagement {
    plugins {
        id("org.barfuin.gradle.taskinfo") version "3.1.0"
    }
}
```

only sets a default version for requests; **it does not mean the plugin is already running** in every project. A project needs:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo")
}
```

if it actually wants the taskinfo plugin applied to that project.

## 19. Build Lifecycle: When Are Plugins Processed?

Gradle generally considers three phases:

1. **Initialization**: locates settings/builds, determines projects, configures plugin management and initial structures.
2. **Configuration**: evaluates settings/project build logic as needed, processes plugin requests, applies plugins, registers/configures tasks/extensions/dependencies, builds the task graph.
3. **Execution**: executes selected task actions after Gradle determines what must run.

`plugins { }` has an **early processing mechanism**, so Gradle resolves/applies plugins into the appropriate model before most of the project build script body. `apply(plugin = ...)` executes **in script order**; if you try to configure an extension before the plugin is applied, that extension may not exist yet.

Example with wrong ordering:

```kotlin
// INCORRECTLY ORDERED SNIPPET
// JavaPluginExtension does not exist yet because Java plugin is not applied.
extensions.configure<org.gradle.api.plugins.JavaPluginExtension> {
    sourceCompatibility = JavaVersion.VERSION_17
}

apply(plugin = "java")
```

Apply the plugin before configuring extensions it provides, or prefer `plugins { java }` so Gradle establishes the model and Kotlin DSL accessors properly.

**A plugin applied during Configuration may register 100 tasks without running any of those 100 tasks.** Running `./gradlew help` can configure the plugin without executing `compileJava` or `test`. Therefore, distinguish plugin application logs from task execution logs.

## 20. Plugins and the Configuration Cache

Different concepts:

- **Plugin application**: adds build structure, tasks, and conventions.
- **Task graph**: list of selected tasks and their dependency relationships.
- **Configuration Cache**: can reuse configuration results on subsequent compatible runs, avoiding re-evaluating all build logic.

Do not conclude a plugin "did not apply" just because a configuration-time `println` does not appear on a cache-hit run. When the Configuration Cache is reused, Gradle may skip re-evaluating configuration according to cache rules.

In learning examples, when you want to observe configuration from scratch, you can run:

```bash
./gradlew help --no-configuration-cache --console=plain
```

However, this is a diagnostic tool, **not a permanent fix** for all plugin errors. If a plugin does not support the Configuration Cache, upgrade the plugin, fix custom build logic, or adhere to Gradle's task isolation requirements.

New builds should avoid plugins causing unintended side effects during configuration, such as writing deployment files or making arbitrary network calls when merely running `help`.

## 21. Diagnosing: Plugin "not found"

A message like:

```text
Plugin [id: 'org.example.my-plugin', version: '1.2.3'] was not found
```

normally comes from **plugin DSL resolution**. Investigation order:

1. Is the plugin ID spelled correctly? Distinguish plugin IDs from Maven `group:name`.
2. Does the version exist and is it compatible with your Gradle version/JDK?
3. Does `pluginManagement.repositories` include the Plugin Portal or the repository hosting the marker/implementation?
4. If using a self-hosted Maven repo, was the **plugin marker** published? If not, is `pluginManagement.resolutionStrategy.eachPlugin { useModule(...) }` needed?
5. Do network/proxy/certificates/credentials allow Gradle to download metadata/artifacts?
6. When the plugin is already on the buildscript classpath, is a version being specified again in the `plugins` DSL causing a classpath/version conflict?
7. If it is a local plugin in an included build, did settings properly declare `pluginManagement.includeBuild(...)`?

**Do not try to fix this by adding the plugin JAR to Java `implementation`**. Doing so makes application code depend on the plugin without loading the plugin implementation onto Gradle's plugin classpath.

## 22. Diagnosing: `Plugin with id ... not found` When Using `apply`

With:

```kotlin
apply(plugin = "com.example.my-plugin")
```

if the plugin implementation is unavailable, Gradle cannot find the ID. Unlike `plugins { id(...) version ... }`, `apply` does not carry a version/repository to resolve third-party plugins on its own.

Check:

- Was the **right implementation/marker artifact** declared in `buildscript.dependencies.classpath`?
- Does `buildscript.repositories` include the appropriate repository?
- Does the plugin JAR have `META-INF/gradle-plugins/<plugin-id>.properties` or the appropriate plugin class?
- Is the wrong plugin target (`Project` vs `Settings`) being applied?
- Was Groovy `apply plugin:` accidentally mixed into a `.gradle.kts` file, or Kotlin `apply(plugin = ...)` into a Groovy file?

**Specifically:** if `buildscript { dependencies { classpath(...) } }` resolved cleanly yet `apply(plugin=...)` still reports not found, the error is likely that the artifact **does not supply the plugin ID you requested**, rather than a network failure.

## 23. Diagnosing: Missing Kotlin Type-Safe Accessor After `apply`

Example:

```kotlin
apply(plugin = "application")

application {
    mainClass.set("demo.Main")
}
```

In a regular `build.gradle.kts`, `application { }` contributed by the plugin may **not be generated as a Kotlin type-safe accessor**, because the plugin was applied imperatively **after the phase where Gradle identifies plugin requests for the static schema**.

Fix using one of two approaches:

**Approach A — Preferred:**

```kotlin
plugins {
    application
}

application {
    mainClass.set("demo.Main")
}
```

**Approach B — If legacy apply must remain:**

```kotlin
import org.gradle.api.plugins.JavaApplication

apply(plugin = "application")

extensions.configure<JavaApplication> {
    mainClass.set("demo.Main")
}
```

Not every extension shares the same name/type in Gradle; consult the API of the corresponding plugin. Some plugins provide named extensions, task types, or special conventions. `configure<T>()` requires the type to **be on the build logic classpath** and the target extension to already exist.

## 24. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Unresolved reference: implementation` | Java/Java Library plugin not applied or script schema lacks accessor | Use `plugins { java }`/`application`/convention plugin; check task model |
| `Unresolved reference: application` despite `apply(plugin = "application")` | No generated Kotlin accessor | Use `plugins { application }` or `extensions.configure<JavaApplication>` |
| Plugin ID not found in `plugins` DSL | Wrong ID/version, missing plugin repo, missing marker | Check `pluginManagement` and Plugin Portal |
| Plugin ID not found in `apply` | Implementation missing from classpath or wrong descriptor | Check `buildscript.classpath`/included build and plugin ID |
| Declared `classpath` yet plugin tasks are missing | Only downloaded artifact, did not apply | Add `apply(plugin = "...")` or switch to `plugins` |
| Added `repositories { mavenCentral() }` yet plugin still not found | Changed project dependency repo instead of plugin repo | Fix `pluginManagement.repositories` or `buildscript.repositories` |
| Added plugin to `implementation` yet build ignores plugin | Confused app dependencies with buildscript/plugin dependencies | Use Plugin DSL or buildscript classpath |
| `plugins` block inside `if` or mid-script | Violates constrained/top-level syntax | Move block to top; use settings/conventions for dynamic logic |
| `pluginManagement` placed after `include` | Wrong position for early-processed block | Move `pluginManagement` to top of settings |
| Plugin already on classpath yet plugin DSL requests another version | Classloader/version ambiguity | Manage version in one place, avoid duplicate declarations |
| Root uses `apply false` yet plugin missing from root tasks | Expected behavior: not applied to root | Apply in subprojects that need it |
| Core plugin `java` needs no download | Core plugins are bundled with Gradle | Do not add buildscript classpath or version for core Java |
| `apply(from = ...)` mistaken for applying a plugin ID | Script plugin differs from binary plugin | Use `apply(plugin=...)` or a convention plugin |
| Convention plugin not found | Build logic not included or plugin ID not created properly | Check `pluginManagement.includeBuild`, filename/descriptor |
| Gradle task appears yet does not execute | Task only registered, not selected, or UP-TO-DATE | Check `--dry-run`, task graph, and task status |
| Plugin does not support Configuration Cache | Plugin holds state or accesses Project from task action | Upgrade plugin, fix plugin/task code; do not treat caching as a syntax error |
| Newer plugin needs newer JDK/Gradle version | Binary compatibility mismatch | Check plugin compatibility matrix and Wrapper/JVM version |
| CI fails to download plugin while local works | Different proxy, credentials, offline/cache | Verify plugin repos and CI network policy |

## 25. Useful Gradle Commands for Debugging

From the root of a project with a Gradle Wrapper:

```bash
./gradlew --version
./gradlew help --stacktrace
./gradlew tasks --all
./gradlew help --info
./gradlew buildEnvironment
```

- `--version`: Gradle version and JVM running Gradle.
- `help --stacktrace`: inspect call stack when plugin resolution/application/configuration fails.
- `tasks --all`: inspect tasks added to the **current project** by plugins, though it does not necessarily indicate which plugin created each task.
- `help --info`: extra information about plugin resolution/build configuration, though logs can be verbose.
- `buildEnvironment`: displays **buildscript classpath dependencies**, unlike `dependencies --configuration runtimeClasspath` of a Java project.

For subproject `:app`, run:

```bash
./gradlew :app:tasks --all
./gradlew :app:buildEnvironment
```

If you suspect a plugin was not applied, check for the extensions/tasks the plugin's documentation promises. Do not rely solely on seeing a JAR in the Gradle cache: a downloaded artifact does not mean the plugin was applied to the project.

When unsure whether a build will publish/deploy, use `--dry-run` to inspect task scheduling first:

```bash
./gradlew :app:build --dry-run --console=plain
```

**Limitation:** dry-run skips task actions but still runs configuration, so plugins with configuration-time side effects may still take effect. Do not use dry-run as a security sandbox.

## 26. Comparing Groovy DSL and Kotlin DSL to Avoid Copy-Paste Errors

| Purpose | `build.gradle.kts` (Kotlin) | `build.gradle` (Groovy) |
| --- | --- | --- |
| Declarative core plugin | `plugins { id("java") }` | `plugins { id 'java' }` |
| Declarative third-party plugin | `plugins { id("x.y") version "1.0" }` | `plugins { id 'x.y' version '1.0' }` |
| Imperative apply | `apply(plugin = "java")` | `apply plugin: 'java'` |
| Script plugin apply | `apply(from = "extra.gradle.kts")` | `apply from: 'extra.gradle'` |
| Buildscript dep | `classpath("group:artifact:1.0")` | `classpath 'group:artifact:1.0'` |
| Plugin version alias | `alias(libs.plugins.some)` | `alias(libs.plugins.some)` |
| Plugin management | `pluginManagement { ... }` in Kotlin settings | `pluginManagement { ... }` in Groovy settings |

Copying `apply plugin: 'java'` verbatim **is invalid** in `build.gradle.kts`; conversely, `apply(plugin = "java")` is Kotlin DSL and should not be copied into a Groovy file as standard Groovy syntax.

Likewise, backtick syntax `plugins { `java-library` }` belongs to Kotlin DSL; Groovy normally uses `plugins { id 'java-library' }`.

## 27. Which Approach Should You Choose When Designing a Repository?

| Scenario | Preferred Choice |
| --- | --- |
| New Java project, core plugins | `plugins { java }` or `plugins { `java-library` }` |
| Gradle community plugin with ID/version from Plugin Portal | `plugins { id("...") version "..." }` |
| Multiple subprojects sharing a plugin version | Version catalog/`pluginManagement`; optionally root `apply false` |
| Multiple subprojects sharing real conventions | Precompiled/binary convention plugin in included build or `buildSrc` |
| Organization-published private plugin with valid markers | `pluginManagement.repositories` + `plugins` |
| Private plugin without conventional marker | `pluginManagement.resolutionStrategy.useModule` or consider legacy buildscript if required |
| Legacy script loading plugin artifacts manually | `buildscript.classpath` + `apply(plugin=...)`, plan migration |
| Library used only by **build script code** | `buildscript.classpath` or convention plugin dependency, depending on architecture |
| Java application code needs a library | `dependencies { implementation(...) }`, not `buildscript.classpath` |
| Just need a few local task registrations | Tasks in `build.gradle.kts` or precompiled convention plugin if reused |
| Legacy script plugin file `extra.gradle.kts` | `apply(from=...)` can be maintained, but migrate once logic grows and is widely shared |

**Design recommendation:** for new builds, apply plugins via `plugins { }` first, then configure them via typed DSL. Only use `buildscript` + `apply` when required by something the Plugin DSL cannot address or when maintaining a legacy build scheduled for migration.

## 28. Procedure for Migrating from Legacy `buildscript` to `plugins`

Suppose an older build has:

```kotlin
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("org.barfuin.gradle.taskinfo:org.barfuin.gradle.taskinfo.gradle.plugin:3.1.0")
    }
}

apply(plugin = "org.barfuin.gradle.taskinfo")
```

Migration option when the plugin supports the Plugin DSL:

```kotlin
plugins {
    id("org.barfuin.gradle.taskinfo") version "3.1.0"
}
```

Follow this sequence:

1. **Record the environment**: Gradle Wrapper/JDK versions, plugin version, tasks/configurations created by the plugin, and how CI invokes them.
2. **Verify plugin ID and source**: Plugin Portal/official docs; the artifact on `classpath` may be an implementation JAR distinct from the marker ID.
3. **Configure `pluginManagement.repositories`** if using a private repo or a plugin not hosted on the default Plugin Portal.
4. **Move the request into `plugins { }`** with the right version; remove the `buildscript.classpath` and `apply` serving this plugin alone, while keeping other buildscript libraries that are still genuinely used.
5. **Update Kotlin DSL accesses**: switch from `extensions.configure<T>()` to typed accessors where appropriate.
6. **Run key tasks** and compare project outputs, check CI, Configuration Cache, and dependency/classpath diagnostics if differences appear.
7. **Review version management**: across multiple modules, move versions into `pluginManagement` or a catalog; avoid defining them in multiple places.
8. **Preserve rollback capability** in case plugin versions/Gradle compatibility differ from legacy behavior.

Do not blindly delete `buildscript` if it still contains libraries imported directly by the script, or the build script may fail to compile even though the plugin migration was right.

## 29. Knowledge Self-Check

**Question 1.** Does `buildscript { dependencies { classpath("g:a:v") } }` apply the plugin inside the artifact?

**Answer:** Not automatically. It only puts the artifact onto the build script's classpath. You need `apply(plugin = "...")` or to use the Plugin DSL if the plugin supports it.

**Question 2.** Why does `plugins { application }` normally let you write `application { mainClass.set(...) }`, whereas `apply(plugin = "application")` might not?

**Answer:** `plugins` is processed early by Gradle to generate type-safe Kotlin DSL accessors. `apply` is imperative; you may need `extensions.configure<JavaApplication>`.

**Question 3.** Does `apply(plugin = "java")` require `buildscript.classpath`?

**Answer:** No. The core Java plugin is provided by the Gradle distribution.

**Question 4.** Using `plugins { id("org.example.plugin") version "1.0" }` and Gradle reports plugin not found. Is adding `mavenCentral()` to project repositories enough?

**Answer:** No. Plugin DSL resolution uses plugin repositories, primarily configured via `pluginManagement.repositories`, and may require plugin markers/`resolutionStrategy`.

**Question 5.** In `build.gradle.kts`, do `apply(plugin = "java")` and `apply(from = "java.gradle.kts")` mean the same thing?

**Answer:** No. The `plugin` form uses a plugin ID; the `from` form applies a script file.

**Question 6.** Does `plugins { id("some.plugin") version "1.0" apply false }` add the plugin's tasks to the current project?

**Answer:** No. The plugin request is declared/resolved, **not applied** to the current project. Any project wanting to use the plugin must apply it separately.

**Question 7.** Does adding SnakeYAML to `buildscript.classpath` allow `src/main/java` to import `org.yaml.snakeyaml.Yaml`?

**Answer:** No. The buildscript classpath serves Gradle build logic; Java application compileClasspath is a separate set of dependencies.

**Question 8.** Does declaring a plugin version in `pluginManagement.plugins` mean the plugin runs in every subproject?

**Answer:** No. It only sets the default version for plugin requests; each project must have an appropriate request/apply.

**Question 9.** When should you choose a convention plugin instead of a `shared.gradle.kts` file applied from multiple projects?

**Answer:** When logic needs reuse, testing, clear dependency/plugin version management, type-safe accessors, and better maintainability/Configuration Cache support.

**Question 10.** Do `gradlew buildEnvironment` and `gradlew dependencies --configuration runtimeClasspath` serve the same purpose?

**Answer:** No. `buildEnvironment` reports buildscript classpath dependencies, whereas `dependencies` on `runtimeClasspath` reports dependencies used for Java/app runtime.

**Question 11.** Can a plugin that only supports `Plugin<Settings>` be applied in `:app/build.gradle.kts` as a `Plugin<Project>`?

**Answer:** No. Their plugin target types differ; read the plugin documentation and use the proper settings scope.

**Question 12.** Copying `apply plugin: 'java'` from a Groovy blog into `build.gradle.kts` fails. How should it be written?

**Answer:** Use `apply(plugin = "java")`, or better yet `plugins { java }` for a new build.

## 30. Checklist Before Concluding a Plugin Setup Is Correct

- [ ] Identified whether the plugin is **core**, community, custom, or a convention plugin.
- [ ] Used `plugins { }` where possible, with the right ID/version or version catalog alias.
- [ ] Did not confuse plugin IDs with implementation artifact coordinates.
- [ ] Clearly distinguished plugin repositories, buildscript repositories, and project dependency repositories.
- [ ] Did not treat `buildscript.classpath` as auto-applying a plugin.
- [ ] When legacy-applying non-core plugins, ensured implementation and plugin descriptor are on the classpath.
- [ ] In Kotlin DSL, checked whether the plugin is applied from `plugins` or imperatively so accessors or `extensions.configure<T>` are used properly.
- [ ] `pluginManagement` is placed properly at the top of the settings script.
- [ ] Root `apply false` is not assumed to have applied the plugin to every module.
- [ ] Avoided overusing `subprojects { apply(...) }` where a convention plugin fits.
- [ ] Verified Plugin Portal/Gradle Wrapper/JDK compatibility before updating third-party plugins.
- [ ] Ran `./gradlew tasks --all`, `help`, actual tasks, and `buildEnvironment` on the target project when debugging.
- [ ] Did not read configuration-time stdout on a Configuration Cache hit and conclude the plugin failed to apply.
- [ ] Did not place a plugin JAR into Java `implementation` unless the application genuinely uses that artifact as a runtime library.

## 31. Official Gradle Documentation

- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `plugins` DSL, legacy `apply`, `buildscript`, `apply false`, `pluginManagement`, marker artifacts, version catalogs.
- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): core/community/custom, script/precompiled/binary plugins, and Project/Settings/Gradle scopes.
- [Gradle — Plugin Basics](https://docs.gradle.org/current/userguide/plugin_basics.html): plugin application, tasks, extensions, lifecycle.
- [Gradle — Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): preferring `plugins { }` over legacy `apply`.
- [Gradle — Plugin Development](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): plugin implementation options.
- [Gradle — Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): separating plugin repositories from dependency repositories.
- [Gradle — Migrating Groovy to Kotlin DSL](https://docs.gradle.org/current/userguide/migrating_from_groovy_to_kotlin_dsl.html): differences in `apply` and generated type-safe accessors.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): how `application` applies the Java plugin and runs Java main.
- [Gradle — Kotlin DSL API: JavaApplication](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.plugins/-java-application/index.html): configuring extensions by type.
- [Gradle Plugin Portal — org.barfuin.gradle.taskinfo](https://plugins.gradle.org/plugin/org.barfuin.gradle.taskinfo): plugin ID/version and usage with Plugin DSL or legacy `buildscript.classpath`.
